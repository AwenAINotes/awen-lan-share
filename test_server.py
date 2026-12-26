# -*- coding: utf-8 -*-
"""局域网双向文件共享服务自动化测试。"""

from __future__ import annotations

import hashlib
import http.cookiejar
import io
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from server import ShareHTTPServer, ShareState  # noqa: E402


class LanShareServerTests(unittest.TestCase):
    """覆盖路由、流式上传下载、断点续传、流式 ZIP、安全与鉴权的完整测试。"""

    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.root_dir = self.tmpdir.name

        # 准备初始测试目录与中文文件
        os.makedirs(os.path.join(self.root_dir, "子目录"), exist_ok=True)
        os.makedirs(os.path.join(self.root_dir, "空目录"), exist_ok=True)
        self.sample_bytes = b"0123456789ABCDEF" * 64 + "你好局域网分享".encode("utf-8")
        with open(os.path.join(self.root_dir, "hello.txt"), "wb") as f:
            f.write(self.sample_bytes)
        with open(os.path.join(self.root_dir, "子目录", "文档测试.txt"), "wb") as f:
            f.write("子目录内容-UTF8".encode("utf-8"))

        self.logs: list[str] = []
        self.state = ShareState(
            root_dir=self.root_dir,
            password="",
            allow_upload=True,
            allow_delete=False,
            on_log=self.logs.append,
        )
        self.server = ShareHTTPServer(("127.0.0.1", 0), self.state)
        self.port = self.server.server_address[1]
        self.base_url = f"http://127.0.0.1:{self.port}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

        self.cookie_jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.cookie_jar)
        )

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)
        self.tmpdir.cleanup()

    def _request(
        self,
        path: str,
        method: str = "GET",
        body: bytes | None = None,
        headers: dict[str, str] | None = None,
    ) -> tuple[int, dict[str, str], bytes]:
        req = urllib.request.Request(
            f"{self.base_url}{path}",
            data=body,
            method=method,
            headers=headers or {},
        )
        try:
            with self.opener.open(req, timeout=5) as resp:
                resp_headers = {k.lower(): v for k, v in resp.headers.items()}
                return resp.status, resp_headers, resp.read()
        except urllib.error.HTTPError as err:
            resp_headers = {k.lower(): v for k, v in err.headers.items()}
            data = err.read()
            err.close()
            return err.code, resp_headers, data

    def _json(self, path: str, method: str = "GET", payload: dict | None = None) -> tuple[int, dict]:
        body = None
        headers = {}
        if payload is not None:
            body = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        status, _, raw = self._request(path, method=method, body=body, headers=headers)
        return status, json.loads(raw.decode("utf-8"))

    def test_01_index_html(self) -> None:
        status, headers, raw = self._request("/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", headers.get("content-type", ""))
        html = raw.decode("utf-8")
        self.assertIn("局域网双向文件互传", html)
        self.assertIn("/api/upload", html)

    def test_02_list_directory_and_chinese_names(self) -> None:
        status, data = self._json("/api/list?path=")
        self.assertEqual(status, 200)
        self.assertTrue(data["ok"])
        names = [item["name"] for item in data["items"]]
        self.assertIn("子目录", names)
        self.assertIn("hello.txt", names)
        # 文件夹应排在文件前面
        dir_indices = [i for i, it in enumerate(data["items"]) if it["is_dir"]]
        file_indices = [i for i, it in enumerate(data["items"]) if not it["is_dir"]]
        self.assertTrue(max(dir_indices) < min(file_indices))

        sub_q = urllib.parse.quote("子目录")
        status, sub_data = self._json(f"/api/list?path={sub_q}")
        self.assertEqual(status, 200)
        self.assertEqual([it["name"] for it in sub_data["items"]], ["文档测试.txt"])

    def test_03_path_traversal_blocked(self) -> None:
        bad_paths = [
            "../outside",
            "..\\outside",
            "/etc/passwd",
            "C:\\Windows\\System32",
            "子目录/../../outside",
        ]
        # 验证单次 URL 编码的 '..' 路径穿越同样被拦截
        for raw_route in (
            "/api/list?path=%2e%2e%2Foutside",
            "/api/download?path=%2e%2e%2Foutside",
            "/api/zip?path=%2e%2e%2Foutside",
        ):
            status, data = self._json(raw_route)
            self.assertIn(status, (400, 403), f"route={raw_route} status={status}")
            self.assertFalse(data["ok"])

        for bad in bad_paths:
            q = urllib.parse.quote(bad, safe="")
            for route in (f"/api/list?path={q}", f"/api/download?path={q}", f"/api/zip?path={q}"):
                status, data = self._json(route)
                self.assertIn(status, (400, 403), f"route={route} bad={bad} status={status}")
                self.assertFalse(data["ok"])

            status, data = self._request(
                f"/api/upload?dir=&relpath={q}",
                method="POST",
                body=b"abc",
                headers={"Content-Length": "3"},
            )[0:3:2]
            parsed = json.loads(data.decode("utf-8"))
            self.assertIn(status, (400, 403))
            self.assertFalse(parsed["ok"])

            status, mk_data = self._json("/api/mkdir", method="POST", payload={"dir": bad, "name": "x"})
            self.assertIn(status, (400, 403))
            self.assertFalse(mk_data["ok"])

            self.state.set_allow_delete(True)
            status, del_data = self._json("/api/delete", method="POST", payload={"path": bad})
            self.assertIn(status, (400, 403))
            self.assertFalse(del_data["ok"])
            self.state.set_allow_delete(False)

    def test_04_upload_streaming_dedup_subfolder_and_readonly(self) -> None:
        # 1. 普通与中文文件名上传
        payload = ("测试上传内容-" * 5000).encode("utf-8")
        rel = urllib.parse.quote("中文文件.txt")
        status, _, raw = self._request(
            f"/api/upload?dir=&relpath={rel}",
            method="POST",
            body=payload,
            headers={"Content-Length": str(len(payload))},
        )
        self.assertEqual(status, 200)
        res = json.loads(raw.decode("utf-8"))
        self.assertEqual(res["saved_name"], "中文文件.txt")

        # 2. 同名上传自动重命名
        status2, _, raw2 = self._request(
            f"/api/upload?dir=&relpath={rel}",
            method="POST",
            body=b"second",
            headers={"Content-Length": "6"},
        )
        self.assertEqual(status2, 200)
        res2 = json.loads(raw2.decode("utf-8"))
        self.assertEqual(res2["saved_name"], "中文文件 (1).txt")

        # 3. 保留子目录结构的文件夹上传
        sub_rel = urllib.parse.quote("sub1/sub2/a.txt")
        status3, _, raw3 = self._request(
            f"/api/upload?dir=&relpath={sub_rel}",
            method="POST",
            body=b"nested-ok",
            headers={"Content-Length": "9"},
        )
        self.assertEqual(status3, 200)
        res3 = json.loads(raw3.decode("utf-8"))
        self.assertEqual(res3["rel_path"], "sub1/sub2/a.txt")
        with open(os.path.join(self.root_dir, "sub1", "sub2", "a.txt"), "rb") as f:
            self.assertEqual(f.read(), b"nested-ok")

        # 4. 只读模式禁止上传
        self.state.set_allow_upload(False)
        status4, _, raw4 = self._request(
            "/api/upload?dir=&relpath=blocked.txt",
            method="POST",
            body=b"no",
            headers={"Content-Length": "2"},
        )
        self.assertEqual(status4, 403)
        self.assertFalse(json.loads(raw4.decode("utf-8"))["ok"])

    def test_05_download_full_chinese_and_range(self) -> None:
        # 完整下载校验 SHA256
        status, headers, raw = self._request("/api/download?path=hello.txt")
        self.assertEqual(status, 200)
        self.assertEqual(headers.get("accept-ranges"), "bytes")
        self.assertEqual(
            hashlib.sha256(raw).hexdigest(),
            hashlib.sha256(self.sample_bytes).hexdigest(),
        )

        # 中文文件下载与 Content-Disposition 校验
        cn_path = urllib.parse.quote("子目录/文档测试.txt")
        status_cn, headers_cn, raw_cn = self._request(f"/api/download?path={cn_path}")
        self.assertEqual(status_cn, 200)
        self.assertEqual(raw_cn.decode("utf-8"), "子目录内容-UTF8")
        self.assertIn("filename*=UTF-8''", headers_cn.get("content-disposition", ""))

        # Range 断点续传校验
        status_r, headers_r, raw_r = self._request(
            "/api/download?path=hello.txt",
            headers={"Range": "bytes=0-9"},
        )
        self.assertEqual(status_r, 206)
        self.assertEqual(raw_r, self.sample_bytes[:10])
        self.assertEqual(
            headers_r.get("content-range"),
            f"bytes 0-9/{len(self.sample_bytes)}",
        )

    def test_06_streaming_zip_download(self) -> None:
        status, headers, raw = self._request("/api/zip?path=")
        self.assertEqual(status, 200)
        self.assertIn("application/zip", headers.get("content-type", ""))
        with zipfile.ZipFile(io.BytesIO(raw), "r") as zf:
            names = zf.namelist()
            self.assertIn("hello.txt", names)
            self.assertIn("子目录/文档测试.txt", names)
            self.assertEqual(zf.read("hello.txt"), self.sample_bytes)
            self.assertEqual(zf.read("子目录/文档测试.txt").decode("utf-8"), "子目录内容-UTF8")

    def test_07_mkdir_and_delete_permissions(self) -> None:
        # 新建文件夹
        status, res = self._json(
            "/api/mkdir",
            method="POST",
            payload={"dir": "子目录", "name": "新建文件夹"},
        )
        self.assertEqual(status, 200)
        self.assertTrue(os.path.isdir(os.path.join(self.root_dir, "子目录", "新建文件夹")))

        # 默认 allow_delete=False 应拒绝删除
        status_forbid, res_forbid = self._json(
            "/api/delete",
            method="POST",
            payload={"path": "hello.txt"},
        )
        self.assertEqual(status_forbid, 403)
        self.assertFalse(res_forbid["ok"])
        self.assertTrue(os.path.exists(os.path.join(self.root_dir, "hello.txt")))

        # 开启 allow_delete 后可删除文件/目录，但拒绝删除根目录
        self.state.set_allow_delete(True)
        status_root, _ = self._json("/api/delete", method="POST", payload={"path": ""})
        self.assertEqual(status_root, 400)

        status_del_file, _ = self._json(
            "/api/delete", method="POST", payload={"path": "hello.txt"}
        )
        self.assertEqual(status_del_file, 200)
        self.assertFalse(os.path.exists(os.path.join(self.root_dir, "hello.txt")))

        status_del_dir, _ = self._json(
            "/api/delete", method="POST", payload={"path": "子目录"}
        )
        self.assertEqual(status_del_dir, 200)
        self.assertFalse(os.path.exists(os.path.join(self.root_dir, "子目录")))

    def test_08_password_auth_flow(self) -> None:
        self.state.set_password("secret123")

        # 状态接口应表明需要密码且未登录
        status, info = self._json("/api/auth/status")
        self.assertEqual(status, 200)
        self.assertTrue(info["requires_password"])
        self.assertFalse(info["authenticated"])

        # 未登录禁止访问列表/下载/上传
        s_list, _ = self._json("/api/list?path=")
        self.assertEqual(s_list, 401)
        s_dl, _, _ = self._request("/api/download?path=hello.txt")
        self.assertEqual(s_dl, 401)

        # 错密码拒绝
        s_bad, _ = self._json("/api/auth/login", method="POST", payload={"password": "wrong"})
        self.assertEqual(s_bad, 401)

        # 正确密码登录获取 Cookie
        s_ok, login_res = self._json(
            "/api/auth/login", method="POST", payload={"password": "secret123"}
        )
        self.assertEqual(s_ok, 200)
        self.assertTrue(login_res["authenticated"])

        # 携带 Cookie 后正常访问
        s_list2, list_res2 = self._json("/api/list?path=")
        self.assertEqual(s_list2, 200)
        self.assertTrue(list_res2["ok"])

        s_up, _, _ = self._request(
            "/api/upload?dir=&relpath=authed.txt",
            method="POST",
            body=b"ok",
            headers={"Content-Length": "2"},
        )
        self.assertEqual(s_up, 200)

        s_dl2, _, dl_bytes = self._request("/api/download?path=authed.txt")
        self.assertEqual(s_dl2, 200)
        self.assertEqual(dl_bytes, b"ok")

        # 登出后会话失效
        s_out, _ = self._json("/api/auth/logout", method="POST", payload={})
        self.assertEqual(s_out, 200)
        s_list3, _ = self._json("/api/list?path=")
        self.assertEqual(s_list3, 401)

    def test_09_notes_board(self) -> None:
        status, res = self._json(
            "/api/notes",
            method="POST",
            payload={"text": "测试消息：http://192.168.1.10:8080"},
        )
        self.assertEqual(status, 200)
        self.assertTrue(res["ok"])

        status2, res2 = self._json("/api/notes")
        self.assertEqual(status2, 200)
        self.assertEqual(len(res2["notes"]), 1)
        self.assertIn("192.168.1.10", res2["notes"][0]["text"])

    def test_10_dynamic_switch_root_dir(self) -> None:
        with tempfile.TemporaryDirectory() as other_dir:
            with open(os.path.join(other_dir, "new_folder_file.txt"), "wb") as f:
                f.write(b"switched")
            self.state.set_root_dir(other_dir)
            status, data = self._json("/api/list?path=")
            self.assertEqual(status, 200)
            names = [it["name"] for it in data["items"]]
            self.assertEqual(names, ["new_folder_file.txt"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
