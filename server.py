# -*- coding: utf-8 -*-
"""局域网双向文件共享核心 HTTP 服务模块（零第三方依赖）。"""

from __future__ import annotations

import datetime
import hmac
import http.cookies
import http.server
import ipaddress
import json
import mimetypes
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import threading
import urllib.parse
import uuid
import zipfile
from typing import Callable, Optional

CHUNK_SIZE = 256 * 1024  # 256 KB 分块流式传输，避免大文件占用过多内存
MAX_JSON_BODY = 1 * 1024 * 1024  # JSON 接口请求体上限 1 MB
MAX_NOTE_LENGTH = 20000
MAX_NOTES_COUNT = 50
TEMP_UPLOAD_PREFIX = ".uploading_"
TEMP_UPLOAD_SUFFIX = ".part"

_INVALID_WIN_CHARS_RE = re.compile(r'[<>:"\\|?*\x00-\x1f]')

# 常见 MIME 补充，确保 Windows 下浏览器内联预览正常
mimetypes.init()
for _ext, _mime in (
    (".md", "text/plain; charset=utf-8"),
    (".txt", "text/plain; charset=utf-8"),
    (".log", "text/plain; charset=utf-8"),
    (".json", "application/json; charset=utf-8"),
    (".webp", "image/webp"),
    (".mp4", "video/mp4"),
    (".webm", "video/webm"),
    (".mp3", "audio/mpeg"),
    (".wav", "audio/wav"),
    (".pdf", "application/pdf"),
):
    mimetypes.add_type(_mime, _ext)


def _is_private_ipv4(ip_str: str) -> bool:
    """判断是否为私有局域网 IPv4 地址。"""
    try:
        addr = ipaddress.IPv4Address(ip_str)
        return addr.is_private and not addr.is_loopback and not addr.is_link_local
    except ValueError:
        return False


def _is_usable_ipv4(ip_str: str) -> bool:
    """判断是否为可用的非回环、非链路本地 IPv4 地址。"""
    try:
        addr = ipaddress.IPv4Address(ip_str)
        return not addr.is_loopback and not addr.is_link_local and not addr.is_unspecified
    except ValueError:
        return False


def get_lan_ips() -> list[str]:
    """探测本机局域网 IPv4 地址列表，主出口私有地址优先，无结果时回退 127.0.0.1。"""
    primary_ips: list[str] = []
    other_ips: list[str] = []
    seen: set[str] = set()

    def _add(ip_str: str, is_primary: bool = False) -> None:
        ip_str = ip_str.strip()
        if not ip_str or ip_str in seen or not _is_usable_ipv4(ip_str):
            return
        seen.add(ip_str)
        if is_primary:
            primary_ips.append(ip_str)
        else:
            other_ips.append(ip_str)

    # 1. 通过 UDP connect 探测默认路由出口局域网 IP（不发送真实数据包）
    for target in (("8.8.8.8", 80), ("192.168.1.1", 80), ("10.0.0.1", 80)):
        sock = None
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.settimeout(0.3)
            sock.connect(target)
            _add(sock.getsockname()[0], is_primary=True)
        except OSError:
            pass
        finally:
            if sock is not None:
                try:
                    sock.close()
                except OSError:
                    pass

    # 2. 通过主机名解析所有绑定的 IPv4
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            _add(info[4][0])
    except OSError:
        pass

    # 3. Windows 下解析 ipconfig 输出作为多网卡/虚拟网卡补充兜底
    if sys.platform.startswith("win"):
        try:
            kwargs: dict = {
                "capture_output": True,
                "timeout": 2,
            }
            if hasattr(subprocess, "CREATE_NO_WINDOW"):
                kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
            proc = subprocess.run(["ipconfig"], **kwargs)
            raw = proc.stdout or b""
            text = ""
            for enc in ("utf-8", "gbk", "cp936", "latin-1"):
                try:
                    text = raw.decode(enc)
                    break
                except UnicodeDecodeError:
                    continue
            for line in text.splitlines():
                if "IPv4" in line:
                    match = re.search(r":\s*((?:\d{1,3}\.){3}\d{1,3})", line)
                    if match:
                        _add(match.group(1))
        except (OSError, subprocess.SubprocessError):
            pass

    # 将私有网段（192.168.x.x / 10.x.x.x / 172.16-31.x.x）排在公网/虚拟网段之前
    private_others = [ip for ip in other_ips if _is_private_ipv4(ip)]
    non_private_others = [ip for ip in other_ips if not _is_private_ipv4(ip)]
    result = primary_ips + private_others + non_private_others
    return result if result else ["127.0.0.1"]


def sanitize_segment(name: str) -> str:
    """清洗单个文件或文件夹名称，拒绝空名、'.'、'..'，替换 Windows 非法字符。"""
    cleaned = name.strip()
    if not cleaned or cleaned in (".", ".."):
        raise ValueError("名称不能为空或为 '.' / '..'")
    cleaned = _INVALID_WIN_CHARS_RE.sub("_", cleaned)
    cleaned = cleaned.rstrip(" .")
    if not cleaned or cleaned in (".", ".."):
        raise ValueError("名称不合法")
    return cleaned


def resolve_safe_path(root_dir: str, rel_path: str) -> str:
    """将客户端传入的相对路径安全解析到 root_dir 内部，严防路径穿越。"""
    real_root = os.path.realpath(root_dir)
    if not rel_path:
        return real_root

    normalized = rel_path.replace("\\", "/").strip()
    if normalized.startswith("/") or "\x00" in normalized:
        raise ValueError("不允许绝对路径或空字符")
    # 拦截 Windows 盘符路径（例如 C: 或 C:/foo）
    if len(normalized) >= 2 and normalized[1] == ":" and normalized[0].isalpha():
        raise ValueError("不允许包含盘符的路径")

    parts = [p for p in normalized.split("/") if p and p != "."]
    for part in parts:
        if part == "..":
            raise ValueError("不允许路径穿越 '..'")

    target = os.path.join(real_root, *parts) if parts else real_root
    real_target = os.path.realpath(target)
    try:
        common = os.path.commonpath([real_root, real_target])
    except ValueError as exc:
        raise ValueError("路径跨驱动器或非法") from exc

    if common != real_root:
        raise ValueError("路径越界，已拒绝访问")
    return real_target


def unique_filepath(path: str) -> str:
    """若目标文件已存在，自动追加 ' (1)'、' (2)'... 以避免覆盖原文件。"""
    if not os.path.exists(path):
        return path
    parent = os.path.dirname(path)
    filename = os.path.basename(path)
    stem, ext = os.path.splitext(filename)
    index = 1
    while True:
        candidate = os.path.join(parent, f"{stem} ({index}){ext}")
        if not os.path.exists(candidate):
            return candidate
        index += 1


def format_size(num_bytes: int) -> str:
    """格式化字节数为可读大小。"""
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{int(size)} B" if unit == "B" else f"{size:.2f} {unit}"
        size /= 1024.0
    return f"{num_bytes} B"


class _CountingWriteStream:
    """包装只写 HTTP 输出流以兼容 zipfile.ZipFile 流式写入（零磁盘占用）。"""

    def __init__(self, raw_stream) -> None:
        self._raw = raw_stream
        self._pos = 0

    def write(self, data: bytes) -> int:
        if not data:
            return 0
        self._raw.write(data)
        n = len(data)
        self._pos += n
        return n

    def tell(self) -> int:
        return self._pos

    def flush(self) -> None:
        self._raw.flush()

    def seekable(self) -> bool:
        return False

    def writable(self) -> bool:
        return True


class ShareState:
    """线程安全的共享服务状态容器。"""

    def __init__(
        self,
        root_dir: str,
        password: str = "",
        allow_upload: bool = True,
        allow_delete: bool = False,
        on_log: Optional[Callable[[str], None]] = None,
    ) -> None:
        abs_root = os.path.realpath(root_dir)
        if not os.path.isdir(abs_root):
            raise ValueError(f"共享目录不存在: {root_dir}")
        self._lock = threading.RLock()
        self.root_dir = abs_root
        self.password = password or ""
        self.allow_upload = bool(allow_upload)
        self.allow_delete = bool(allow_delete)
        self.tokens: set[str] = set()
        self.notes: list[dict] = []
        self.on_log = on_log

    def snapshot(self) -> tuple[str, str, bool, bool]:
        with self._lock:
            return self.root_dir, self.password, self.allow_upload, self.allow_delete

    def set_root_dir(self, new_dir: str) -> str:
        abs_root = os.path.realpath(new_dir)
        if not os.path.isdir(abs_root):
            raise ValueError(f"共享目录不存在: {new_dir}")
        with self._lock:
            self.root_dir = abs_root
        self.log(f"已切换共享文件夹: {abs_root}")
        return abs_root

    def set_password(self, new_password: str) -> None:
        new_pwd = new_password or ""
        with self._lock:
            if new_pwd != self.password:
                self.password = new_pwd
                self.tokens.clear()
        self.log("已启用访问密码（已重置在线会话）" if new_pwd else "已取消访问密码（免密访问）")

    def set_allow_upload(self, allow: bool) -> None:
        with self._lock:
            self.allow_upload = bool(allow)
        self.log(f"对方上传权限已{'开启' if allow else '关闭'}")

    def set_allow_delete(self, allow: bool) -> None:
        with self._lock:
            self.allow_delete = bool(allow)
        self.log(f"对方删除权限已{'开启' if allow else '关闭'}")

    def create_token(self) -> str:
        token = secrets.token_urlsafe(32)
        with self._lock:
            self.tokens.add(token)
        return token

    def validate_token(self, token: Optional[str]) -> bool:
        if not token:
            return False
        with self._lock:
            return token in self.tokens

    def revoke_token(self, token: Optional[str]) -> None:
        if not token:
            return
        with self._lock:
            self.tokens.discard(token)

    def add_note(self, text: str, sender_ip: str) -> dict:
        cleaned = text.strip()
        if not cleaned:
            raise ValueError("消息内容不能为空")
        if len(cleaned) > MAX_NOTE_LENGTH:
            cleaned = cleaned[:MAX_NOTE_LENGTH]
        note = {
            "id": uuid.uuid4().hex[:10],
            "text": cleaned,
            "sender_ip": sender_ip,
            "time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
        with self._lock:
            self.notes.insert(0, note)
            if len(self.notes) > MAX_NOTES_COUNT:
                del self.notes[MAX_NOTES_COUNT:]
        preview = cleaned.replace("\n", " ")[:40]
        self.log(f"[{sender_ip}] 发送文字消息: {preview}")
        return note

    def get_notes(self) -> list[dict]:
        with self._lock:
            return list(self.notes)

    def log(self, message: str) -> None:
        timestamp = datetime.datetime.now().strftime("%H:%M:%S")
        line = f"[{timestamp}] {message}"
        cb = self.on_log
        if cb is not None:
            try:
                cb(line)
            except Exception:
                pass


class ShareHTTPServer(http.server.ThreadingHTTPServer):
    """多线程 HTTP 文件共享服务器。"""

    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, server_address: tuple[str, int], state: ShareState) -> None:
        self.state = state
        super().__init__(server_address, ShareRequestHandler)


class ShareRequestHandler(http.server.BaseHTTPRequestHandler):
    """处理局域网文件浏览、流式上传、断点续传下载、流式 ZIP 与文字互传。"""

    protocol_version = "HTTP/1.0"

    @property
    def state(self) -> ShareState:
        return self.server.state  # type: ignore[attr-defined]

    def log_message(self, format: str, *args) -> None:
        # 抑制标准库默认 stderr 输出，由业务日志统一记录
        return

    def _client_ip(self) -> str:
        return self.client_address[0] if self.client_address else "unknown"

    def _get_cookie_token(self) -> Optional[str]:
        raw_cookie = self.headers.get("Cookie", "")
        if not raw_cookie:
            return None
        cookie = http.cookies.SimpleCookie()
        try:
            cookie.load(raw_cookie)
        except http.cookies.CookieError:
            return None
        morsel = cookie.get("lan_share_token")
        return morsel.value if morsel else None

    def _is_authenticated(self) -> bool:
        _, password, _, _ = self.state.snapshot()
        if not password:
            return True
        return self.state.validate_token(self._get_cookie_token())

    def _require_auth(self) -> bool:
        if self._is_authenticated():
            return True
        self._send_json(401, {"ok": False, "error": "需要访问密码，请先登录"})
        return False

    def _send_json(
        self,
        status: int,
        payload: dict,
        extra_headers: Optional[list[tuple[str, str]]] = None,
    ) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        try:
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            if extra_headers:
                for key, val in extra_headers:
                    self.send_header(key, val)
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            pass

    def _send_html(self, html_text: str) -> None:
        body = html_text.encode("utf-8")
        try:
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            pass

    def _read_json_body(self) -> dict:
        raw_len = self.headers.get("Content-Length")
        if raw_len is None:
            raise ValueError("缺少 Content-Length")
        try:
            length = int(raw_len)
        except ValueError as exc:
            raise ValueError("Content-Length 格式错误") from exc
        if length < 0 or length > MAX_JSON_BODY:
            raise ValueError("请求体大小超出限制")
        data = self.rfile.read(length) if length > 0 else b"{}"
        try:
            parsed = json.loads(data.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("无效的 JSON 请求体") from exc
        if not isinstance(parsed, dict):
            raise ValueError("JSON 请求体必须是对象")
        return parsed

    @staticmethod
    def _build_content_disposition(disposition_type: str, filename: str) -> str:
        """构造兼容 ASCII 回退与 UTF-8 文件名的 Content-Disposition 头。"""
        ascii_fallback = "".join(
            ch if 32 <= ord(ch) < 127 and ch not in ('"', "\\", ";") else "_"
            for ch in filename
        ).strip() or "download"
        utf8_encoded = urllib.parse.quote(filename, safe="")
        return f"{disposition_type}; filename=\"{ascii_fallback}\"; filename*=UTF-8''{utf8_encoded}"

    def do_GET(self) -> None:
        parsed = urllib.parse.urlsplit(self.path)
        route = parsed.path
        query = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)

        if route == "/":
            import web_ui

            self._send_html(web_ui.INDEX_HTML)
            return

        if route == "/api/auth/status":
            self._handle_auth_status()
            return

        if not self._require_auth():
            return

        if route == "/api/list":
            self._handle_list(query)
        elif route == "/api/download":
            self._handle_download(query)
        elif route == "/api/zip":
            self._handle_zip(query)
        elif route == "/api/notes":
            self._send_json(200, {"ok": True, "notes": self.state.get_notes()})
        else:
            self._send_json(404, {"ok": False, "error": "接口不存在"})

    def do_POST(self) -> None:
        parsed = urllib.parse.urlsplit(self.path)
        route = parsed.path
        query = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)

        if route == "/api/auth/login":
            self._handle_login()
            return

        if route == "/api/auth/logout":
            self._handle_logout()
            return

        if not self._require_auth():
            return

        if route == "/api/upload":
            self._handle_upload(query)
        elif route == "/api/mkdir":
            self._handle_mkdir()
        elif route == "/api/delete":
            self._handle_delete()
        elif route == "/api/notes":
            self._handle_add_note()
        else:
            self._send_json(404, {"ok": False, "error": "接口不存在"})

    def _handle_auth_status(self) -> None:
        root_dir, password, allow_upload, allow_delete = self.state.snapshot()
        root_name = os.path.basename(root_dir.rstrip("\\/")) or root_dir
        self._send_json(
            200,
            {
                "ok": True,
                "requires_password": bool(password),
                "authenticated": self._is_authenticated(),
                "allow_upload": allow_upload,
                "allow_delete": allow_delete,
                "root_name": root_name,
            },
        )

    def _handle_login(self) -> None:
        try:
            data = self._read_json_body()
        except ValueError as exc:
            self._send_json(400, {"ok": False, "error": str(exc)})
            return

        _, password, _, _ = self.state.snapshot()
        if not password:
            self._send_json(200, {"ok": True, "authenticated": True})
            return

        submitted = str(data.get("password", ""))
        if not hmac.compare_digest(submitted, password):
            self.state.log(f"[{self._client_ip()}] 登录密码错误")
            self._send_json(401, {"ok": False, "error": "访问密码错误"})
            return

        token = self.state.create_token()
        self.state.log(f"[{self._client_ip()}] 验证密码成功并接入会话")
        self._send_json(
            200,
            {"ok": True, "authenticated": True},
            extra_headers=[
                ("Set-Cookie", f"lan_share_token={token}; Path=/; HttpOnly; SameSite=Lax")
            ],
        )

    def _handle_logout(self) -> None:
        token = self._get_cookie_token()
        self.state.revoke_token(token)
        self._send_json(
            200,
            {"ok": True},
            extra_headers=[
                ("Set-Cookie", "lan_share_token=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax")
            ],
        )

    def _handle_list(self, query: dict[str, list[str]]) -> None:
        root_dir, _, allow_upload, allow_delete = self.state.snapshot()
        rel_path = query.get("path", [""])[0]
        try:
            target_dir = resolve_safe_path(root_dir, rel_path)
        except ValueError as exc:
            self._send_json(400, {"ok": False, "error": str(exc)})
            return

        if not os.path.isdir(target_dir):
            self._send_json(404, {"ok": False, "error": "目录不存在"})
            return

        entries: list[dict] = []
        try:
            with os.scandir(target_dir) as it:
                for entry in it:
                    name = entry.name
                    if name.startswith(TEMP_UPLOAD_PREFIX) and name.endswith(TEMP_UPLOAD_SUFFIX):
                        continue
                    try:
                        stat = entry.stat()
                        is_dir = entry.is_dir()
                    except OSError:
                        continue
                    rel_item = os.path.relpath(entry.path, root_dir).replace("\\", "/")
                    mime = ""
                    if not is_dir:
                        guessed, _ = mimetypes.guess_type(name)
                        mime = guessed or "application/octet-stream"
                    entries.append(
                        {
                            "name": name,
                            "path": rel_item,
                            "is_dir": is_dir,
                            "size": 0 if is_dir else stat.st_size,
                            "mtime": int(stat.st_mtime),
                            "mime": mime,
                        }
                    )
        except PermissionError:
            self._send_json(403, {"ok": False, "error": "没有权限读取该目录"})
            return

        entries.sort(key=lambda item: (not item["is_dir"], item["name"].lower()))
        norm_rel = os.path.relpath(target_dir, root_dir).replace("\\", "/")
        if norm_rel == ".":
            norm_rel = ""
        root_name = os.path.basename(root_dir.rstrip("\\/")) or root_dir

        self._send_json(
            200,
            {
                "ok": True,
                "root_name": root_name,
                "path": norm_rel,
                "allow_upload": allow_upload,
                "allow_delete": allow_delete,
                "items": entries,
            },
        )

    def _handle_download(self, query: dict[str, list[str]]) -> None:
        root_dir, _, _, _ = self.state.snapshot()
        rel_path = query.get("path", [""])[0]
        inline = query.get("inline", ["0"])[0] == "1"
        try:
            target_file = resolve_safe_path(root_dir, rel_path)
        except ValueError as exc:
            self._send_json(400, {"ok": False, "error": str(exc)})
            return

        if not os.path.isfile(target_file):
            self._send_json(404, {"ok": False, "error": "文件不存在"})
            return

        try:
            file_size = os.path.getsize(target_file)
        except OSError as exc:
            self._send_json(500, {"ok": False, "error": f"读取文件失败: {exc}"})
            return

        filename = os.path.basename(target_file)
        mime, _ = mimetypes.guess_type(filename)
        content_type = mime or "application/octet-stream"
        disposition = self._build_content_disposition(
            "inline" if inline else "attachment", filename
        )

        start = 0
        end = file_size - 1
        is_range = False
        range_header = self.headers.get("Range")
        if range_header and file_size > 0:
            match = re.match(r"^\s*bytes=(\d*)-(\d*)\s*$", range_header)
            if not match:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{file_size}")
                self.end_headers()
                return
            start_str, end_str = match.group(1), match.group(2)
            if start_str == "" and end_str == "":
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{file_size}")
                self.end_headers()
                return
            if start_str == "":
                suffix_len = int(end_str)
                if suffix_len <= 0:
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{file_size}")
                    self.end_headers()
                    return
                start = max(0, file_size - suffix_len)
                end = file_size - 1
            else:
                start = int(start_str)
                end = int(end_str) if end_str else file_size - 1
                end = min(end, file_size - 1)
            if start >= file_size or start > end:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{file_size}")
                self.end_headers()
                return
            is_range = True

        content_length = (end - start + 1) if file_size > 0 else 0

        try:
            with open(target_file, "rb") as fp:
                if is_range:
                    fp.seek(start)
                    self.send_response(206)
                    self.send_header("Content-Range", f"bytes {start}-{end}/{file_size}")
                else:
                    self.send_response(200)

                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(content_length))
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Disposition", disposition)
                self.end_headers()

                remaining = content_length
                while remaining > 0:
                    chunk = fp.read(min(CHUNK_SIZE, remaining))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    remaining -= len(chunk)
                self.wfile.flush()

            if not inline and start == 0:
                self.state.log(
                    f"[{self._client_ip()}] 下载文件: {rel_path} ({format_size(file_size)})"
                )
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass
        except OSError as exc:
            self.state.log(f"[{self._client_ip()}] 下载文件异常 {rel_path}: {exc}")

    def _handle_zip(self, query: dict[str, list[str]]) -> None:
        root_dir, _, _, _ = self.state.snapshot()
        rel_path = query.get("path", [""])[0]
        try:
            target_dir = resolve_safe_path(root_dir, rel_path)
        except ValueError as exc:
            self._send_json(400, {"ok": False, "error": str(exc)})
            return

        if not os.path.isdir(target_dir):
            self._send_json(404, {"ok": False, "error": "目录不存在"})
            return

        folder_name = os.path.basename(target_dir.rstrip("\\/")) or "shared"
        zip_name = f"{folder_name}.zip"
        disposition = self._build_content_disposition("attachment", zip_name)

        try:
            self.send_response(200)
            self.send_header("Content-Type", "application/zip")
            self.send_header("Content-Disposition", disposition)
            self.end_headers()

            stream = _CountingWriteStream(self.wfile)
            file_count = 0
            with zipfile.ZipFile(stream, mode="w", compression=zipfile.ZIP_STORED) as zf:
                for dirpath, dirnames, filenames in os.walk(target_dir):
                    # 跳过上传临时文件，避免打入未完成的碎片
                    rel_root = os.path.relpath(dirpath, target_dir)
                    if not dirnames and not filenames and rel_root != ".":
                        arc_dir = rel_root.replace("\\", "/").rstrip("/") + "/"
                        zf.writestr(arc_dir, b"")
                    for fname in filenames:
                        if fname.startswith(TEMP_UPLOAD_PREFIX) and fname.endswith(TEMP_UPLOAD_SUFFIX):
                            continue
                        full_path = os.path.join(dirpath, fname)
                        arc_name = (
                            fname
                            if rel_root == "."
                            else os.path.join(rel_root, fname).replace("\\", "/")
                        )
                        try:
                            zf.write(full_path, arcname=arc_name)
                            file_count += 1
                        except OSError:
                            continue
            self.wfile.flush()
            self.state.log(
                f"[{self._client_ip()}] 打包下载目录: {rel_path or '/'} "
                f"({file_count} 个文件, {format_size(stream.tell())})"
            )
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass
        except OSError as exc:
            self.state.log(f"[{self._client_ip()}] 打包下载失败 {rel_path or '/'}: {exc}")

    def _handle_upload(self, query: dict[str, list[str]]) -> None:
        root_dir, _, allow_upload, _ = self.state.snapshot()
        if not allow_upload:
            self._send_json(403, {"ok": False, "error": "当前为只读模式，禁止上传"})
            return

        base_rel_dir = query.get("dir", [""])[0]
        raw_relpath = query.get("relpath", [""])[0]
        if not raw_relpath:
            self._send_json(400, {"ok": False, "error": "缺少上传文件名 relpath"})
            return

        try:
            base_dir = resolve_safe_path(root_dir, base_rel_dir)
        except ValueError as exc:
            self._send_json(400, {"ok": False, "error": str(exc)})
            return

        if not os.path.isdir(base_dir):
            self._send_json(404, {"ok": False, "error": "目标上传目录不存在"})
            return

        norm_relpath = raw_relpath.replace("\\", "/").strip()
        if norm_relpath.startswith("/") or "\x00" in norm_relpath:
            self._send_json(400, {"ok": False, "error": "非法上传路径"})
            return
        if len(norm_relpath) >= 2 and norm_relpath[1] == ":" and norm_relpath[0].isalpha():
            self._send_json(400, {"ok": False, "error": "不允许包含盘符的路径"})

        raw_parts = [p for p in norm_relpath.split("/") if p and p != "."]
        if not raw_parts or any(p == ".." for p in raw_parts):
            self._send_json(400, {"ok": False, "error": "非法上传路径或包含 '..'"})
            return

        try:
            clean_parts = [sanitize_segment(p) for p in raw_parts]
        except ValueError as exc:
            self._send_json(400, {"ok": False, "error": str(exc)})
            return

        raw_len = self.headers.get("Content-Length")
        if raw_len is None:
            self._send_json(411, {"ok": False, "error": "缺少 Content-Length"})
            return
        try:
            total_size = int(raw_len)
        except ValueError:
            self._send_json(400, {"ok": False, "error": "Content-Length 格式非法"})
            return
        if total_size < 0:
            self._send_json(400, {"ok": False, "error": "Content-Length 不能为负数"})
            return

        sub_dirs = clean_parts[:-1]
        filename = clean_parts[-1]
        dest_dir = os.path.join(base_dir, *sub_dirs) if sub_dirs else base_dir
        try:
            os.makedirs(dest_dir, exist_ok=True)
            real_root = os.path.realpath(root_dir)
            real_dest_dir = os.path.realpath(dest_dir)
            if os.path.commonpath([real_root, real_dest_dir]) != real_root:
                self._send_json(400, {"ok": False, "error": "目标目录越界"})
                return
        except OSError as exc:
            self._send_json(500, {"ok": False, "error": f"创建目录失败: {exc}"})
            return

        temp_path = os.path.join(
            real_dest_dir, f"{TEMP_UPLOAD_PREFIX}{uuid.uuid4().hex}{TEMP_UPLOAD_SUFFIX}"
        )
        received = 0
        completed = False
        try:
            with open(temp_path, "wb") as fp:
                remaining = total_size
                while remaining > 0:
                    chunk = self.rfile.read(min(CHUNK_SIZE, remaining))
                    if not chunk:
                        break
                    fp.write(chunk)
                    received += len(chunk)
                    remaining -= len(chunk)

            if received != total_size:
                self._send_json(400, {"ok": False, "error": "上传连接中断，数据不完整"})
                return

            final_path = unique_filepath(os.path.join(real_dest_dir, filename))
            os.replace(temp_path, final_path)
            completed = True

            saved_rel = os.path.relpath(final_path, root_dir).replace("\\", "/")
            self.state.log(
                f"[{self._client_ip()}] 上传文件: {saved_rel} ({format_size(received)})"
            )
            self._send_json(
                200,
                {
                    "ok": True,
                    "saved_name": os.path.basename(final_path),
                    "rel_path": saved_rel,
                    "size": received,
                },
            )
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass
        except OSError as exc:
            self._send_json(500, {"ok": False, "error": f"保存文件失败: {exc}"})
        finally:
            if not completed and os.path.exists(temp_path):
                try:
                    os.remove(temp_path)
                except OSError:
                    pass

    def _handle_mkdir(self) -> None:
        root_dir, _, allow_upload, _ = self.state.snapshot()
        if not allow_upload:
            self._send_json(403, {"ok": False, "error": "当前为只读模式，禁止新建文件夹"})
            return

        try:
            data = self._read_json_body()
            base_dir = resolve_safe_path(root_dir, str(data.get("dir", "")))
            folder_name = sanitize_segment(str(data.get("name", "")))
        except ValueError as exc:
            self._send_json(400, {"ok": False, "error": str(exc)})
            return

        if not os.path.isdir(base_dir):
            self._send_json(404, {"ok": False, "error": "父目录不存在"})
            return

        target = os.path.join(base_dir, folder_name)
        if os.path.exists(target):
            self._send_json(409, {"ok": False, "error": "同名文件或文件夹已存在"})
            return

        try:
            os.makedirs(target, exist_ok=False)
            rel = os.path.relpath(target, root_dir).replace("\\", "/")
            self.state.log(f"[{self._client_ip()}] 新建文件夹: {rel}")
            self._send_json(200, {"ok": True, "path": rel})
        except OSError as exc:
            self._send_json(500, {"ok": False, "error": f"创建文件夹失败: {exc}"})

    def _handle_delete(self) -> None:
        root_dir, _, _, allow_delete = self.state.snapshot()
        if not allow_delete:
            self._send_json(403, {"ok": False, "error": "未开启删除权限"})
            return

        try:
            data = self._read_json_body()
            rel_path = str(data.get("path", "")).strip()
            if not rel_path:
                raise ValueError("不能删除共享根目录")
            target = resolve_safe_path(root_dir, rel_path)
        except ValueError as exc:
            self._send_json(400, {"ok": False, "error": str(exc)})
            return

        if os.path.realpath(target) == os.path.realpath(root_dir):
            self._send_json(400, {"ok": False, "error": "不能删除共享根目录"})
            return

        if not os.path.exists(target):
            self._send_json(404, {"ok": False, "error": "目标不存在"})
            return

        try:
            if os.path.isdir(target):
                shutil.rmtree(target)
            else:
                os.remove(target)
            self.state.log(f"[{self._client_ip()}] 删除项目: {rel_path}")
            self._send_json(200, {"ok": True})
        except OSError as exc:
            self._send_json(500, {"ok": False, "error": f"删除失败: {exc}"})

    def _handle_add_note(self) -> None:
        try:
            data = self._read_json_body()
            note = self.state.add_note(str(data.get("text", "")), self._client_ip())
            self._send_json(200, {"ok": True, "note": note, "notes": self.state.get_notes()})
        except ValueError as exc:
            self._send_json(400, {"ok": False, "error": str(exc)})
