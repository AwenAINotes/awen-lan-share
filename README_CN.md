<div align="right">
  <a href="./README.md">English</a> | <strong>简体中文</strong>
</div>

<div align="center">

# Awen LAN Share（局域网双向文件共享工具）

**零第三方依赖，基于 Python 3 标准库与桌面控制面板打造的局域网高速双向互传工具。**

对方电脑或手机无需安装任何软件，同一局域网 / Wi-Fi 下打开浏览器即可互传文件、上传整个文件夹、零临时盘打包下载 ZIP 以及跨设备文字互传。

[![CI](https://github.com/AwenAINotes/awen-lan-share/actions/workflows/ci.yml/badge.svg)](https://github.com/AwenAINotes/awen-lan-share/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-2563EB?style=flat-square)](./LICENSE)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Dependencies](https://img.shields.io/badge/Dependencies-Zero%20(Stdlib%20Only)-16A34A?style=flat-square)](#核心特性)
[![Author](https://img.shields.io/badge/X-@AwenAINotes-111111?style=flat-square&logo=x&logoColor=white)](https://x.com/AwenAINotes)

</div>

---

## 网页端界面预览

![Awen LAN Share 网页端界面](./assets/web_ui_preview.png)

---

## 核心特性

- **零第三方依赖**：纯 Python 3 标准库实现，无需 `pip install`，前端纯离线无任何外部 CDN 依赖。
- **对方免安装**：内嵌响应式网页界面，兼容 Windows / macOS / Linux / Android / iOS 浏览器。
- **桌面控制面板 + 命令行双模式**：
  - **Tkinter 桌面控制面板**：支持运行期间随时热切换共享文件夹、实时调整上传/删除权限与密码、一键复制/打开局域网链接、查看实时传输日志。
  - **无界面命令行模式（`--nogui`）**：适合服务器、NAS 或终端环境直接运行。
- **高速流式传输**：
  - **256 KB 分块流式读写**：大文件不爆内存，跑满局域网带宽。
  - **拖拽多文件 & 整个文件夹上传**：完整保留嵌套子目录结构；上传重名自动重命名（如 `文件 (1).txt`），绝不覆盖原文件。
  - **单文件 HTTP `Range` 断点续传与在线预览**：支持图片、文本、代码、PDF、音视频直接在浏览器预览。
  - **文件夹零临时盘流式打包 ZIP**：边打包边流式发送，不占用本机额外磁盘空间。
- **内置局域网文字 / 链接互传板**：电脑与手机之间快速发送文字、链接并一键复制。
- **完善的安全控制**：
  - 可选访问密码保护（`hmac.compare_digest` 恒定时间比对 + `HttpOnly; SameSite=Lax` Cookie 会话）。
  - 支持只读 / 双向切换，默认禁止远程删除。
  - 严格防路径穿越校验（拦截 `..`、编码穿越、盘符路径与符号链接越界）。

---

## 架构简图

```mermaid
flowchart LR
    A["主机端<br/>Tkinter 控制面板 / CLI<br/>(lan_share.py)"] --> B["多线程 HTTP 服务<br/>纯标准库零依赖<br/>(server.py)"]
    B --> C["内置纯离线 Web 界面<br/>响应式 HTML/JS<br/>(web_ui.py)"]
    C <-->|"上传 / 下载 / Range 续传 /<br/>流式 ZIP / 文字互传"| D["局域网内任意浏览器<br/>电脑 · 手机 · 平板"]
```

---

## 快速使用

### 方式一：桌面控制面板（推荐）

```bash
git clone https://github.com/AwenAINotes/awen-lan-share.git
cd awen-lan-share
python lan_share.py
```

Windows 用户也可直接双击 **`启动局域网分享.bat`** 启动图形界面：

1. 点击 **“选择文件夹...”**，挑选你要分享的文件夹（运行中也可随时切换，立即生效）。
2. 按需设置端口（默认 `8080`）、可选访问密码以及是否允许上传或删除。
3. 点击 **“▶ 启动共享服务”**，将界面显示的局域网地址（例如 `http://192.168.1.100:8080`）发给同一 Wi-Fi / 局域网下的其他电脑或手机，浏览器打开即可使用。

### 方式二：命令行（无界面）模式

```bash
python lan_share.py --nogui --dir "D:\ShareFolder" --port 8080
```

| 参数 | 默认值 | 说明 |
| :--- | :--- | :--- |
| `--nogui` | 关闭 | 以纯命令行模式运行，不启动桌面窗口 |
| `--dir <路径>` | 桌面 / 主目录 | 指定初始共享文件夹路径 |
| `--port <端口>` | `8080` | 监听端口（`1–65535`） |
| `--password <密码>` | 空（免密） | 设置访问密码 |
| `--readonly` | 关闭 | 只读模式，禁止对方上传和新建文件夹 |
| `--allow-delete` | 关闭 | 允许对方删除共享目录内的文件 |

---

## 运行自动化测试

项目内置 10 项端到端自动化单元测试（`test_server.py`），涵盖中文目录、防路径穿越、流式上传与重名去重、断点续传、流式 ZIP、密码鉴权、文字互传板及动态切换共享目录：

```bash
python -m unittest test_server.py -v
```

---

## 常见问题

**其他电脑或手机打不开网页怎么办？**
1. 确认双方连接在同一个路由器/局域网下（而非访客 Wi-Fi 或开启了 AP 隔离）。
2. Windows 首次启动服务时可能会弹出“Windows 安全中心防火墙提示”，请勾选 **“专用网络”** 并点击 **“允许访问”**；若此前误点取消，可在防火墙中放行 Python 入站连接或更换端口重试。
3. 若本机存在多个虚拟网卡（如 VPN、WSL、虚拟机），请在控制面板地址列表中换用 `192.168.x.x` 或 `10.x.x.x` 开头的真实局域网 IP。

---

## 开源协议

本项目基于 [MIT License](./LICENSE) 开源，由 **Awen**（[@AwenAINotes](https://x.com/AwenAINotes)）维护。
