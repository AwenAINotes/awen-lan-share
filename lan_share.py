# -*- coding: utf-8 -*-
"""局域网双向文件共享工具主入口（支持 Tkinter 桌面控制面板与 --nogui 命令行模式）。"""

from __future__ import annotations

import argparse
import ctypes
import os
import queue
import signal
import sys
import threading
import traceback
import webbrowser
from typing import Optional

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

from server import ShareHTTPServer, ShareState, get_lan_ips


def _enable_high_dpi() -> None:
    """在 Windows 上开启高 DPI 清晰显示支持。"""
    if not sys.platform.startswith("win"):
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def _default_share_dir() -> str:
    """选择默认共享目录（优先用户桌面，其次用户主目录）。"""
    desktop = os.path.join(os.path.expanduser("~"), "Desktop")
    if os.path.isdir(desktop):
        return desktop
    return os.path.expanduser("~")


def run_cli(args: argparse.Namespace) -> int:
    """命令行无界面运行模式。"""
    root_dir = os.path.realpath(args.dir)
    if not os.path.isdir(root_dir):
        print(f"[错误] 共享目录不存在: {root_dir}", file=sys.stderr)
        return 1

    if not (1 <= args.port <= 65535):
        print(f"[错误] 端口号必须在 1-65535 之间: {args.port}", file=sys.stderr)
        return 1

    state = ShareState(
        root_dir=root_dir,
        password=args.password,
        allow_upload=not args.readonly,
        allow_delete=args.allow_delete,
        on_log=lambda msg: print(msg, flush=True),
    )

    try:
        httpd = ShareHTTPServer(("0.0.0.0", args.port), state)
    except OSError as exc:
        print(f"[错误] 无法监听端口 {args.port}: {exc}", file=sys.stderr)
        return 1

    ips = get_lan_ips()
    print("=" * 56)
    print("局域网双向文件共享服务已启动（命令行模式）")
    print(f"共享文件夹 : {root_dir}")
    print(f"传输权限   : {'只读（仅下载）' if args.readonly else '双向传输（下载 + 上传）'}"
          f"{' + 允许删除' if args.allow_delete else ''}")
    print(f"访问密码   : {'已设置' if args.password else '无（免密访问）'}")
    print("局域网其他电脑/手机浏览器打开以下任意地址：")
    for ip in ips:
        print(f"  -> http://{ip}:{args.port}")
    print("提示：如其他设备无法连接，请检查 Windows 防火墙或尝试更换端口。")
    print("按 Ctrl+C 停止服务。")
    print("=" * 56, flush=True)

    def _stop_handler(_signum, _frame) -> None:
        threading.Thread(target=httpd.shutdown, daemon=True).start()

    try:
        signal.signal(signal.SIGINT, _stop_handler)
        if hasattr(signal, "SIGTERM"):
            signal.signal(signal.SIGTERM, _stop_handler)
    except ValueError:
        pass

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
        print("\n服务已停止。")
    return 0


def run_gui(args: argparse.Namespace) -> int:
    """启动 Tkinter 桌面控制面板。"""
    _enable_high_dpi()
    import tkinter as tk
    from tkinter import filedialog, messagebox, scrolledtext, ttk

    class LanShareApp:
        """局域网文件共享桌面控制面板。"""

        def __init__(self, root: tk.Tk) -> None:
            self.root = root
            self.root.title("局域网双向文件共享")
            self.root.geometry("760x640")
            self.root.minsize(680, 560)

            self.log_queue: queue.Queue[str] = queue.Queue()
            self.server: Optional[ShareHTTPServer] = None
            self.server_thread: Optional[threading.Thread] = None
            self.state: Optional[ShareState] = None

            init_dir = os.path.realpath(args.dir)
            if not os.path.isdir(init_dir):
                init_dir = _default_share_dir()

            self.dir_var = tk.StringVar(value=init_dir)
            self.port_var = tk.StringVar(value=str(args.port))
            self.password_var = tk.StringVar(value=args.password or "")
            self.allow_upload_var = tk.BooleanVar(value=not args.readonly)
            self.allow_delete_var = tk.BooleanVar(value=bool(args.allow_delete))
            self.status_var = tk.StringVar(value="未启动")

            self._build_ui()
            self.root.protocol("WM_DELETE_WINDOW", self._on_close)
            self.root.after(150, self._drain_logs)

        def _build_ui(self) -> None:
            main = ttk.Frame(self.root, padding=14)
            main.pack(fill=tk.BOTH, expand=True)

            # 1. 共享文件夹选择区
            dir_frame = ttk.LabelFrame(main, text="1. 选择要分享的文件夹", padding=10)
            dir_frame.pack(fill=tk.X, pady=(0, 10))

            dir_row = ttk.Frame(dir_frame)
            dir_row.pack(fill=tk.X)
            self.dir_entry = ttk.Entry(dir_row, textvariable=self.dir_var)
            self.dir_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8))
            ttk.Button(dir_row, text="选择文件夹...", command=self._choose_dir).pack(side=tk.LEFT)
            ttk.Label(
                dir_frame,
                text="支持在服务运行期间随时更换文件夹，更换后立即生效。",
                foreground="#555555",
            ).pack(anchor=tk.W, pady=(6, 0))

            # 2. 服务设置区
            cfg_frame = ttk.LabelFrame(main, text="2. 传输与安全设置", padding=10)
            cfg_frame.pack(fill=tk.X, pady=(0, 10))

            row1 = ttk.Frame(cfg_frame)
            row1.pack(fill=tk.X, pady=(0, 8))
            ttk.Label(row1, text="端口:").pack(side=tk.LEFT)
            self.port_entry = ttk.Entry(row1, textvariable=self.port_var, width=8)
            self.port_entry.pack(side=tk.LEFT, padx=(6, 18))

            ttk.Label(row1, text="访问密码 (留空免密):").pack(side=tk.LEFT)
            self.pwd_entry = ttk.Entry(row1, textvariable=self.password_var, width=20)
            self.pwd_entry.pack(side=tk.LEFT, padx=(6, 8))
            self.btn_apply_pwd = ttk.Button(
                row1, text="应用密码", command=self._apply_password, state=tk.DISABLED
            )
            self.btn_apply_pwd.pack(side=tk.LEFT)

            row2 = ttk.Frame(cfg_frame)
            row2.pack(fill=tk.X)
            ttk.Checkbutton(
                row2,
                text="允许对方上传文件/文件夹（双向传输）",
                variable=self.allow_upload_var,
                command=self._sync_permissions,
            ).pack(side=tk.LEFT, padx=(0, 18))
            ttk.Checkbutton(
                row2,
                text="允许对方删除文件",
                variable=self.allow_delete_var,
                command=self._sync_permissions,
            ).pack(side=tk.LEFT)

            # 3. 启动控制与访问地址区
            ctrl_frame = ttk.LabelFrame(main, text="3. 服务状态与局域网访问地址", padding=10)
            ctrl_frame.pack(fill=tk.X, pady=(0, 10))

            btn_row = ttk.Frame(ctrl_frame)
            btn_row.pack(fill=tk.X, pady=(0, 8))
            self.btn_toggle = ttk.Button(btn_row, text="▶ 启动共享服务", command=self._toggle_server)
            self.btn_toggle.pack(side=tk.LEFT, padx=(0, 12))
            ttk.Label(btn_row, text="状态:").pack(side=tk.LEFT)
            ttk.Label(btn_row, textvariable=self.status_var, font=("Microsoft YaHei", 9, "bold")).pack(
                side=tk.LEFT, padx=(4, 0)
            )

            addr_row = ttk.Frame(ctrl_frame)
            addr_row.pack(fill=tk.X)
            self.url_listbox = tk.Listbox(addr_row, height=3, exportselection=False)
            self.url_listbox.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8))

            url_btns = ttk.Frame(addr_row)
            url_btns.pack(side=tk.LEFT, fill=tk.Y)
            self.btn_copy_url = ttk.Button(
                url_btns, text="复制选中链接", command=self._copy_selected_url, state=tk.DISABLED
            )
            self.btn_copy_url.pack(fill=tk.X, pady=(0, 4))
            self.btn_open_url = ttk.Button(
                url_btns, text="在浏览器打开", command=self._open_selected_url, state=tk.DISABLED
            )
            self.btn_open_url.pack(fill=tk.X)

            ttk.Label(
                ctrl_frame,
                text="对方电脑或手机连接同一 Wi-Fi / 局域网后，在浏览器输入上方地址即可互传（若连不上请放行 Windows 防火墙或换端口）。",
                foreground="#555555",
                wraplength=690,
            ).pack(anchor=tk.W, pady=(6, 0))

            # 4. 实时日志区
            log_frame = ttk.LabelFrame(main, text="4. 实时传输日志", padding=10)
            log_frame.pack(fill=tk.BOTH, expand=True)

            self.log_text = scrolledtext.ScrolledText(log_frame, height=10, state=tk.DISABLED, wrap=tk.WORD)
            self.log_text.pack(fill=tk.BOTH, expand=True)

            log_bar = ttk.Frame(log_frame)
            log_bar.pack(fill=tk.X, pady=(6, 0))
            ttk.Button(log_bar, text="清空日志", command=self._clear_logs).pack(side=tk.RIGHT)

        def _append_log(self, line: str) -> None:
            self.log_queue.put(line)

        def _drain_logs(self) -> None:
            items: list[str] = []
            while True:
                try:
                    items.append(self.log_queue.get_nowait())
                except queue.Empty:
                    break
            if items:
                self.log_text.configure(state=tk.NORMAL)
                for line in items:
                    self.log_text.insert(tk.END, line + "\n")
                self.log_text.see(tk.END)
                self.log_text.configure(state=tk.DISABLED)
            self.root.after(150, self._drain_logs)

        def _clear_logs(self) -> None:
            self.log_text.configure(state=tk.NORMAL)
            self.log_text.delete("1.0", tk.END)
            self.log_text.configure(state=tk.DISABLED)

        def _choose_dir(self) -> None:
            current = self.dir_var.get().strip()
            initial = current if os.path.isdir(current) else _default_share_dir()
            chosen = filedialog.askdirectory(initialdir=initial, title="选择要分享的文件夹")
            if not chosen:
                return
            chosen = os.path.realpath(chosen)
            self.dir_var.set(chosen)
            if self.state is not None:
                try:
                    self.state.set_root_dir(chosen)
                except ValueError as exc:
                    messagebox.showerror("目录无效", str(exc))

        def _apply_password(self) -> None:
            if self.state is not None:
                self.state.set_password(self.password_var.get())

        def _sync_permissions(self) -> None:
            if self.state is not None:
                self.state.set_allow_upload(self.allow_upload_var.get())
                self.state.set_allow_delete(self.allow_delete_var.get())

        def _toggle_server(self) -> None:
            if self.server is None:
                self._start_server()
            else:
                self._stop_server()

        def _start_server(self) -> None:
            folder = self.dir_var.get().strip()
            if not folder or not os.path.isdir(folder):
                messagebox.showerror("文件夹无效", "请先选择一个存在的共享文件夹。")
                return

            try:
                port = int(self.port_var.get().strip())
                if not (1 <= port <= 65535):
                    raise ValueError
            except ValueError:
                messagebox.showerror("端口无效", "请输入 1 到 65535 之间的整数端口号。")
                return

            state = ShareState(
                root_dir=folder,
                password=self.password_var.get(),
                allow_upload=self.allow_upload_var.get(),
                allow_delete=self.allow_delete_var.get(),
                on_log=self._append_log,
            )
            try:
                httpd = ShareHTTPServer(("0.0.0.0", port), state)
            except OSError as exc:
                messagebox.showerror(
                    "端口被占用或无权限",
                    f"无法启动在端口 {port}：\n{exc}\n\n请尝试更换其他端口（如 8081、9000）。",
                )
                return

            self.state = state
            self.server = httpd
            self.server_thread = threading.Thread(target=httpd.serve_forever, daemon=True)
            self.server_thread.start()

            ips = get_lan_ips()
            self.url_listbox.delete(0, tk.END)
            for ip in ips:
                self.url_listbox.insert(tk.END, f"http://{ip}:{port}")
            if self.url_listbox.size() > 0:
                self.url_listbox.selection_set(0)

            self.port_entry.configure(state=tk.DISABLED)
            self.btn_apply_pwd.configure(state=tk.NORMAL)
            self.btn_copy_url.configure(state=tk.NORMAL)
            self.btn_open_url.configure(state=tk.NORMAL)
            self.btn_toggle.configure(text="■ 停止共享服务")
            self.status_var.set(f"运行中（端口 {port}）")
            state.log(f"服务已启动，共享目录: {os.path.realpath(folder)}")
            state.log(f"局域网访问地址: http://{ips[0]}:{port}")

        def _stop_server(self) -> None:
            httpd = self.server
            self.server = None
            if httpd is not None:
                try:
                    httpd.shutdown()
                    httpd.server_close()
                except Exception:
                    pass
            if self.state is not None:
                self.state.log("共享服务已停止")
            self.state = None
            self.server_thread = None

            self.url_listbox.delete(0, tk.END)
            self.port_entry.configure(state=tk.NORMAL)
            self.btn_apply_pwd.configure(state=tk.DISABLED)
            self.btn_copy_url.configure(state=tk.DISABLED)
            self.btn_open_url.configure(state=tk.DISABLED)
            self.btn_toggle.configure(text="▶ 启动共享服务")
            self.status_var.set("未启动")

        def _get_selected_url(self) -> Optional[str]:
            if self.url_listbox.size() == 0:
                return None
            sel = self.url_listbox.curselection()
            idx = sel[0] if sel else 0
            return str(self.url_listbox.get(idx))

        def _copy_selected_url(self) -> None:
            url = self._get_selected_url()
            if not url:
                return
            self.root.clipboard_clear()
            self.root.clipboard_append(url)
            self.root.update()
            if self.state is not None:
                self.state.log(f"已复制访问链接: {url}")

        def _open_selected_url(self) -> None:
            url = self._get_selected_url()
            if url:
                webbrowser.open(url)

        def _on_close(self) -> None:
            if self.server is not None:
                self._stop_server()
            self.root.destroy()

    root = tk.Tk()
    LanShareApp(root)
    root.mainloop()
    return 0


def parse_args(argv: Optional[list[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="局域网双向文件共享工具（对方免安装，浏览器直接互传文件/文件夹）"
    )
    parser.add_argument("--nogui", action="store_true", help="以纯命令行模式运行（不启动桌面窗口）")
    parser.add_argument("--dir", default=_default_share_dir(), help="初始要分享的文件夹路径")
    parser.add_argument("--port", type=int, default=8080, help="监听端口号（默认 8080）")
    parser.add_argument("--password", default="", help="可选访问密码（默认空，即免密）")
    parser.add_argument("--readonly", action="store_true", help="只读模式（禁止对方上传与新建文件夹）")
    parser.add_argument("--allow-delete", action="store_true", help="允许对方删除共享目录内的文件")
    return parser.parse_args(argv)


def main(argv: Optional[list[str]] = None) -> int:
    args = parse_args(argv)
    if args.nogui:
        return run_cli(args)
    return run_gui(args)


def _report_fatal_error(exc_text: str) -> None:
    """记录启动致命错误并在桌面模式下弹窗提示，避免 pythonw 静默闪退。"""
    log_path = os.path.join(_SCRIPT_DIR, "startup_error.log")
    try:
        with open(log_path, "w", encoding="utf-8") as fp:
            fp.write(exc_text)
    except OSError:
        pass

    if "--nogui" in sys.argv:
        print(exc_text, file=sys.stderr)
        return

    if sys.platform.startswith("win"):
        try:
            ctypes.windll.user32.MessageBoxW(
                None,
                f"程序启动失败，详细日志已保存至：\n{log_path}\n\n{exc_text[-600:]}",
                "局域网双向文件共享 - 启动错误",
                0x10,
            )
            return
        except Exception:
            pass
    print(exc_text, file=sys.stderr)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception:
        _report_fatal_error(traceback.format_exc())
        sys.exit(1)
