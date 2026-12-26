<div align="right">
  <strong>English</strong> | <a href="./README_CN.md">简体中文</a>
</div>

<div align="center">

# Awen LAN Share

**Zero-dependency, bidirectional LAN file & folder sharing tool built purely with Python 3 Standard Library.**

No client app required — open a browser on any PC, Mac, Linux, Android, or iOS device on the same Wi-Fi/LAN to transfer files, folders, streaming ZIPs, and clipboard notes at full LAN speed.

[![CI](https://github.com/AwenAINotes/awen-lan-share/actions/workflows/ci.yml/badge.svg)](https://github.com/AwenAINotes/awen-lan-share/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-2563EB?style=flat-square)](./LICENSE)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Dependencies](https://img.shields.io/badge/Dependencies-Zero%20(Stdlib%20Only)-16A34A?style=flat-square)](#key-features)
[![Author](https://img.shields.io/badge/X-@AwenAINotes-111111?style=flat-square&logo=x&logoColor=white)](https://x.com/AwenAINotes)

</div>

---

## Web UI Preview

![Awen LAN Share Web UI](./assets/web_ui_preview.png)

---

## Key Features

- **Zero Third-Party Dependencies**: Runs out of the box on Python 3 Standard Library — no `pip install`, no external CDNs, 100% offline.
- **No Client App Needed**: Responsive web UI built right into `web_ui.py`, working seamlessly across Windows, macOS, Linux, Android, and iOS browsers.
- **Desktop GUI + Headless CLI**:
  - **Tkinter Desktop Control Panel** (`lan_share.py` or double-click `启动局域网分享.bat` on Windows): pick or hot-swap shared folders while running, toggle permissions live, copy/open detected LAN URLs, and monitor real-time transfer logs.
  - **Headless CLI Mode** (`--nogui`): great for servers, NAS boxes, or terminal workflows.
- **High-Speed Streaming Transfer**:
  - **256 KB chunked streaming** for uploads and downloads (handles multi-GB files with minimal memory footprint).
  - **Drag-and-drop multi-file & full-folder upload** preserving nested directory structures; automatic name de-duplication (`file (1).ext`) prevents accidental overwrites.
  - **HTTP `Range` resume & inline preview** for images, text/code, PDFs, audio, and video.
  - **Zero-temp-disk streaming ZIP download**: pack any folder on the fly directly into the HTTP response stream without writing temporary `.zip` files to disk.
- **Built-In LAN Clipboard / Notes Board**: Quickly send text snippets or URLs between PC and phone with one-click copy.
- **Practical Security Controls**:
  - Optional password protection (`hmac.compare_digest` + `HttpOnly; SameSite=Lax` session cookie).
  - Read-only / bidirectional mode toggle and remote deletion disabled by default.
  - Strict path traversal protection (blocks `..`, encoded traversal, drive letters, and symlink escapes via `os.path.realpath` + `os.path.commonpath`).

---

## Architecture Overview

```mermaid
flowchart LR
    A["Host PC<br/>Tkinter GUI / CLI<br/>(lan_share.py)"] --> B["Multi-Threaded HTTP Server<br/>Zero-Dependency Stdlib<br/>(server.py)"]
    B --> C["Embedded Offline Web UI<br/>Responsive HTML/JS<br/>(web_ui.py)"]
    C <-->|"Upload / Download / Range /<br/>Streaming ZIP / Notes"| D["Any Browser on Same LAN<br/>PC · Mac · Phone · Tablet"]
```

---

## Quick Start

### Option 1: Desktop GUI (Recommended)

```bash
git clone https://github.com/AwenAINotes/awen-lan-share.git
cd awen-lan-share
python lan_share.py
```

On Windows, you can also simply double-click **`启动局域网分享.bat`** to launch the desktop control panel directly.

1. Click **"选择文件夹..."** to pick the folder you want to share (can be hot-swapped anytime while running).
2. Configure port (default `8080`), optional password, and upload/delete permissions.
3. Click **"▶ 启动共享服务"** and open the displayed LAN URL (e.g. `http://192.168.1.100:8080`) on any device connected to the same Wi-Fi/LAN.

### Option 2: Headless CLI Mode

```bash
python lan_share.py --nogui --dir ./shared --port 8080
```

| Flag | Default | Description |
| :--- | :--- | :--- |
| `--nogui` | `false` | Run in headless terminal mode without launching Tkinter GUI |
| `--dir <path>` | Desktop / Home | Initial directory to share |
| `--port <int>` | `8080` | Listening TCP port (`1–65535`) |
| `--password <str>` | `""` (no password) | Optional access password |
| `--readonly` | `false` | Disable remote file uploads and folder creation |
| `--allow-delete` | `false` | Allow remote clients to delete files/folders inside the shared root |

---

## Running Tests

The repository includes an automated test suite (`test_server.py`) covering routing, Unicode/Chinese filenames, path-traversal defense, streaming upload/dedup/subfolder upload, HTTP `Range` downloads, streaming ZIPs, password authentication, clipboard notes, and live root-directory hot-swapping:

```bash
python -m unittest test_server.py -v
```

---

## Repository Structure

```text
awen-lan-share/
├── lan_share.py           # Entry point: Tkinter desktop control panel & --nogui CLI
├── server.py              # Core multi-threaded HTTP server, streaming I/O, auth & security
├── web_ui.py              # Self-contained offline responsive Web UI
├── test_server.py         # Automated unittest suite (10 end-to-end test cases)
├── 启动局域网分享.bat      # One-click Windows launcher
├── .github/workflows/
│   └── ci.yml             # Cross-platform CI (Ubuntu & Windows, Python 3.10–3.12)
├── README.md              # English documentation
├── README_CN.md           # Simplified Chinese documentation
└── LICENSE                # MIT License
```

---

## License

Released under the [MIT License](./LICENSE). Created by **Awen** ([@AwenAINotes](https://x.com/AwenAINotes)).
