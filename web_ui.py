# -*- coding: utf-8 -*-
"""纯离线响应式 Web 前端界面（零外部依赖，兼容电脑与手机浏览器）。"""

INDEX_HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>局域网双向文件互传</title>
<style>
  :root {
    --bg: #f3f6fb;
    --card: #ffffff;
    --text: #1e293b;
    --muted: #64748b;
    --border: #e2e8f0;
    --primary: #2563eb;
    --primary-hover: #1d4ed8;
    --primary-soft: #eff6ff;
    --success: #16a34a;
    --danger: #dc2626;
    --danger-soft: #fef2f2;
    --shadow: 0 4px 18px rgba(15, 23, 42, 0.06);
    --radius: 12px;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Microsoft YaHei", "PingFang SC", sans-serif;
    background: var(--bg);
    color: var(--text);
    line-height: 1.5;
  }
  .container {
    max-width: 1080px;
    margin: 0 auto;
    padding: 16px;
  }
  .topbar {
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 14px 18px;
    box-shadow: var(--shadow);
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 14px;
  }
  .brand {
    display: flex;
    align-items: center;
    gap: 10px;
    min-width: 0;
  }
  .brand-icon {
    width: 38px;
    height: 38px;
    border-radius: 10px;
    background: var(--primary-soft);
    color: var(--primary);
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 20px;
    flex-shrink: 0;
  }
  .brand-title {
    font-size: 17px;
    font-weight: 700;
    margin: 0;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .brand-sub {
    font-size: 12px;
    color: var(--muted);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .actions {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
  }
  .btn {
    border: 1px solid var(--border);
    background: #fff;
    color: var(--text);
    padding: 7px 13px;
    border-radius: 8px;
    font-size: 13px;
    font-weight: 500;
    cursor: pointer;
    display: inline-flex;
    align-items: center;
    gap: 6px;
    transition: all 0.15s ease;
    text-decoration: none;
  }
  .btn:hover { background: #f8fafc; border-color: #cbd5e1; }
  .btn:disabled { opacity: 0.5; cursor: not-allowed; }
  .btn-primary {
    background: var(--primary);
    border-color: var(--primary);
    color: #fff;
  }
  .btn-primary:hover { background: var(--primary-hover); border-color: var(--primary-hover); }
  .btn-danger {
    color: var(--danger);
    border-color: #fecaca;
    background: #fff;
  }
  .btn-danger:hover { background: var(--danger-soft); }
  .btn-sm { padding: 4px 10px; font-size: 12px; border-radius: 6px; }

  .card {
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    box-shadow: var(--shadow);
    margin-bottom: 14px;
    overflow: hidden;
  }
  .card-header {
    padding: 12px 16px;
    border-bottom: 1px solid var(--border);
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    background: #fafcff;
  }
  .card-body { padding: 14px 16px; }

  .upload-zone {
    border: 2px dashed #93c5fd;
    background: #f8fbff;
    border-radius: 10px;
    padding: 20px 16px;
    text-align: center;
    transition: all 0.15s ease;
  }
  .upload-zone.dragover {
    border-color: var(--primary);
    background: #eff6ff;
    transform: scale(1.005);
  }
  .upload-hint { font-size: 14px; color: var(--text); margin-bottom: 10px; }
  .upload-sub { font-size: 12px; color: var(--muted); margin-top: 8px; }
  .upload-btns { display: flex; flex-wrap: wrap; justify-content: center; gap: 10px; }
  .queue-list { margin-top: 12px; display: flex; flex-direction: column; gap: 8px; }
  .queue-item {
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 8px 12px;
    background: #fff;
    font-size: 13px;
  }
  .queue-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
    margin-bottom: 6px;
  }
  .queue-name {
    font-weight: 500;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .queue-meta { color: var(--muted); font-size: 12px; flex-shrink: 0; }
  .progress-track {
    height: 7px;
    background: #e2e8f0;
    border-radius: 999px;
    overflow: hidden;
  }
  .progress-bar {
    height: 100%;
    width: 0%;
    background: var(--primary);
    transition: width 0.12s linear;
  }
  .progress-bar.done { background: var(--success); }
  .progress-bar.err { background: var(--danger); }

  .breadcrumb {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px;
    font-size: 13px;
  }
  .crumb {
    color: var(--primary);
    cursor: pointer;
    padding: 2px 6px;
    border-radius: 6px;
  }
  .crumb:hover { background: var(--primary-soft); }
  .crumb.current { color: var(--text); font-weight: 600; cursor: default; }
  .crumb.current:hover { background: transparent; }

  .toolbar {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
  }
  .input, select {
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 6px 10px;
    font-size: 13px;
    outline: none;
    background: #fff;
    color: var(--text);
  }
  .input:focus, select:focus { border-color: var(--primary); }

  .table-wrap { width: 100%; overflow-x: auto; }
  table { width: 100%; border-collapse: collapse; font-size: 13.5px; }
  th, td {
    padding: 10px 14px;
    border-bottom: 1px solid var(--border);
    text-align: left;
    vertical-align: middle;
  }
  th {
    font-size: 12px;
    color: var(--muted);
    font-weight: 600;
    background: #fcfdff;
    user-select: none;
  }
  tr:hover td { background: #f8fafc; }
  .file-link {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    color: var(--text);
    font-weight: 500;
    cursor: pointer;
    word-break: break-all;
  }
  .file-link:hover { color: var(--primary); }
  .col-size { white-space: nowrap; color: var(--muted); width: 105px; }
  .col-time { white-space: nowrap; color: var(--muted); width: 150px; }
  .col-ops { white-space: nowrap; text-align: right; width: 220px; }
  .ops-wrap { display: inline-flex; gap: 6px; flex-wrap: wrap; justify-content: flex-end; }
  .empty-box {
    padding: 36px 16px;
    text-align: center;
    color: var(--muted);
    font-size: 14px;
  }

  .notes-panel { display: none; }
  .notes-panel.open { display: block; }
  .notes-compose {
    display: flex;
    gap: 8px;
    flex-direction: column;
  }
  .notes-compose textarea {
    width: 100%;
    min-height: 72px;
    resize: vertical;
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 10px;
    font-family: inherit;
    font-size: 13.5px;
    outline: none;
  }
  .notes-compose textarea:focus { border-color: var(--primary); }
  .notes-list { margin-top: 12px; display: flex; flex-direction: column; gap: 8px; max-height: 320px; overflow-y: auto; }
  .note-item {
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 10px 12px;
    background: #fbfdff;
  }
  .note-head {
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 12px;
    color: var(--muted);
    margin-bottom: 6px;
  }
  .note-text {
    white-space: pre-wrap;
    word-break: break-word;
    font-size: 13.5px;
    margin: 0;
  }

  .modal-mask {
    position: fixed;
    inset: 0;
    background: rgba(15, 23, 42, 0.5);
    display: none;
    align-items: center;
    justify-content: center;
    padding: 16px;
    z-index: 1000;
  }
  .modal-mask.open { display: flex; }
  .modal {
    width: 100%;
    max-width: 380px;
    background: #fff;
    border-radius: 14px;
    padding: 22px;
    box-shadow: 0 20px 45px rgba(15, 23, 42, 0.25);
  }
  .modal h3 { margin: 0 0 8px; font-size: 18px; }
  .modal p { margin: 0 0 14px; font-size: 13px; color: var(--muted); }
  .modal .input { width: 100%; padding: 10px 12px; margin-bottom: 12px; font-size: 14px; }
  .err-msg { color: var(--danger); font-size: 12.5px; min-height: 18px; margin-bottom: 8px; }

  .toast {
    position: fixed;
    bottom: 20px;
    left: 50%;
    transform: translateX(-50%);
    background: #0f172a;
    color: #fff;
    padding: 9px 16px;
    border-radius: 999px;
    font-size: 13px;
    opacity: 0;
    pointer-events: none;
    transition: opacity 0.2s ease;
    z-index: 1100;
  }
  .toast.show { opacity: 0.94; }

  @media (max-width: 720px) {
    .col-time { display: none; }
    th, td { padding: 9px 10px; }
    .col-ops { width: auto; }
  }
</style>
</head>
<body>
<div class="container">
  <header class="topbar">
    <div class="brand">
      <div class="brand-icon">📂</div>
      <div style="min-width:0">
        <div class="brand-title" id="rootTitle">局域网双向文件共享</div>
        <div class="brand-sub" id="modeSubtitle">正在连接服务端...</div>
      </div>
    </div>
    <div class="actions">
      <button class="btn" id="btnUp" title="返回上级目录">⬆️ 上级</button>
      <button class="btn" id="btnRefresh" title="刷新列表">🔄 刷新</button>
      <button class="btn" id="btnMkdir" title="新建文件夹">📁 新建文件夹</button>
      <button class="btn" id="btnToggleNotes">💬 文字互传</button>
      <button class="btn btn-danger" id="btnLogout" style="display:none">退出登录</button>
    </div>
  </header>

  <section class="card notes-panel" id="notesPanel">
    <div class="card-header">
      <strong>💬 局域网文字 / 链接互传板</strong>
      <button class="btn btn-sm" id="btnRefreshNotes">刷新消息</button>
    </div>
    <div class="card-body">
      <div class="notes-compose">
        <textarea id="noteInput" placeholder="输入要发送到局域网其他设备的文字、账号或链接..."></textarea>
        <div style="display:flex;justify-content:flex-end">
          <button class="btn btn-primary" id="btnSendNote">发送文字</button>
        </div>
      </div>
      <div class="notes-list" id="notesList"></div>
    </div>
  </section>

  <section class="card" id="uploadCard">
    <div class="card-body">
      <div class="upload-zone" id="dropZone">
        <div class="upload-hint">📤 将文件或文件夹拖拽到这里上传，或点击下方按钮选择</div>
        <div class="upload-btns">
          <button class="btn btn-primary" id="btnPickFiles">选择文件（可多选）</button>
          <button class="btn" id="btnPickFolder">选择文件夹上传</button>
        </div>
        <div class="upload-sub">支持大文件流式传输；若文件名重复将自动追加编号保存，不会覆盖原文件</div>
        <input type="file" id="fileInput" multiple style="display:none" />
        <input type="file" id="folderInput" webkitdirectory directory multiple style="display:none" />
      </div>
      <div class="queue-list" id="uploadQueue"></div>
    </div>
  </section>

  <section class="card">
    <div class="card-header">
      <div class="breadcrumb" id="breadcrumb"></div>
      <div class="toolbar">
        <input class="input" id="searchInput" type="search" placeholder="搜索当前目录..." />
        <select id="sortSelect" title="排序方式">
          <option value="name-asc">名称 ↑</option>
          <option value="name-desc">名称 ↓</option>
          <option value="size-desc">大小 ↓</option>
          <option value="size-asc">大小 ↑</option>
          <option value="time-desc">修改时间 ↓</option>
          <option value="time-asc">修改时间 ↑</option>
        </select>
        <a class="btn btn-primary" id="btnZipCur" href="#">📦 打包下载当前目录</a>
      </div>
    </div>
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>名称</th>
            <th class="col-size">大小</th>
            <th class="col-time">修改时间</th>
            <th class="col-ops">操作</th>
          </tr>
        </thead>
        <tbody id="fileTbody"></tbody>
      </table>
      <div class="empty-box" id="emptyBox" style="display:none">当前文件夹为空</div>
    </div>
  </section>
</div>

<div class="modal-mask" id="loginMask">
  <form class="modal" id="loginForm">
    <h3>🔐 需要访问密码</h3>
    <p>共享端已启用访问保护，请输入访问密码继续。</p>
    <input class="input" id="loginPwd" type="password" placeholder="请输入访问密码" autocomplete="current-password" />
    <div class="err-msg" id="loginErr"></div>
    <button class="btn btn-primary" type="submit" style="width:100%;justify-content:center">验证并进入</button>
  </form>
</div>

<div class="toast" id="toast"></div>

<script>
(function() {
  const state = {
    currentPath: "",
    rootName: "共享文件夹",
    allowUpload: true,
    allowDelete: false,
    requiresPassword: false,
    items: [],
    uploading: false,
    queue: []
  };

  const $ = (id) => document.getElementById(id);
  const el = {
    rootTitle: $("rootTitle"),
    modeSubtitle: $("modeSubtitle"),
    btnUp: $("btnUp"),
    btnRefresh: $("btnRefresh"),
    btnMkdir: $("btnMkdir"),
    btnToggleNotes: $("btnToggleNotes"),
    btnLogout: $("btnLogout"),
    notesPanel: $("notesPanel"),
    btnRefreshNotes: $("btnRefreshNotes"),
    noteInput: $("noteInput"),
    btnSendNote: $("btnSendNote"),
    notesList: $("notesList"),
    uploadCard: $("uploadCard"),
    dropZone: $("dropZone"),
    btnPickFiles: $("btnPickFiles"),
    btnPickFolder: $("btnPickFolder"),
    fileInput: $("fileInput"),
    folderInput: $("folderInput"),
    uploadQueue: $("uploadQueue"),
    breadcrumb: $("breadcrumb"),
    searchInput: $("searchInput"),
    sortSelect: $("sortSelect"),
    btnZipCur: $("btnZipCur"),
    fileTbody: $("fileTbody"),
    emptyBox: $("emptyBox"),
    loginMask: $("loginMask"),
    loginForm: $("loginForm"),
    loginPwd: $("loginPwd"),
    loginErr: $("loginErr"),
    toast: $("toast")
  };

  let toastTimer = null;
  function showToast(msg) {
    el.toast.textContent = msg;
    el.toast.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.toast.classList.remove("show"), 2400);
  }

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function formatBytes(bytes) {
    if (!bytes) return "0 B";
    const units = ["B", "KB", "MB", "GB", "TB"];
    let idx = 0;
    let val = bytes;
    while (val >= 1024 && idx < units.length - 1) {
      val /= 1024;
      idx++;
    }
    return idx === 0 ? `${Math.round(val)} B` : `${val.toFixed(2)} ${units[idx]}`;
  }

  function formatTime(ts) {
    if (!ts) return "-";
    const d = new Date(ts * 1000);
    const pad = (n) => String(n).padStart(2, "0");
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
  }

  function isPreviewable(mime, name) {
    if (!mime) return false;
    if (mime.startsWith("image/") || mime.startsWith("text/") || mime.startsWith("video/") || mime.startsWith("audio/")) {
      return true;
    }
    if (mime === "application/pdf" || mime.includes("json")) return true;
    const lower = name.toLowerCase();
    return /\.(txt|md|log|csv|json|xml|yaml|yml|py|js|html|css|pdf|png|jpg|jpeg|gif|webp|svg|mp4|webm|mp3|wav)$/i.test(lower);
  }

  function getFileIcon(item) {
    if (item.is_dir) return "📁";
    const name = item.name.toLowerCase();
    if (/\.(png|jpg|jpeg|gif|webp|bmp|svg)$/.test(name)) return "🖼️";
    if (/\.(mp4|mkv|avi|mov|webm)$/.test(name)) return "🎬";
    if (/\.(mp3|wav|flac|aac|ogg)$/.test(name)) return "🎵";
    if (/\.(zip|rar|7z|tar|gz)$/.test(name)) return "🗜️";
    if (/\.(pdf|doc|docx|xls|xlsx|ppt|pptx)$/.test(name)) return "📑";
    return "📄";
  }

  function copyTextCompat(text) {
    if (navigator.clipboard && window.isSecureContext) {
      return navigator.clipboard.writeText(text).then(() => true).catch(() => fallbackCopy(text));
    }
    return Promise.resolve(fallbackCopy(text));
  }

  function fallbackCopy(text) {
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.style.position = "fixed";
    ta.style.left = "-9999px";
    document.body.appendChild(ta);
    ta.select();
    let ok = false;
    try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
    document.body.removeChild(ta);
    return ok;
  }

  async function apiFetch(url, options = {}) {
    const res = await fetch(url, options);
    const data = await res.json().catch(() => ({ ok: false, error: "响应解析失败" }));
    if (res.status === 401) {
      openLoginModal();
      throw new Error(data.error || "需要密码验证");
    }
    if (!res.ok || data.ok === false) {
      throw new Error(data.error || `请求失败 (${res.status})`);
    }
    return data;
  }

  function openLoginModal() {
    el.loginMask.classList.add("open");
    el.loginErr.textContent = "";
    setTimeout(() => el.loginPwd.focus(), 50);
  }

  function closeLoginModal() {
    el.loginMask.classList.remove("open");
    el.loginPwd.value = "";
    el.loginErr.textContent = "";
  }

  function updatePermissionUI() {
    el.rootTitle.textContent = `📂 ${state.rootName}`;
    const perms = [state.allowUpload ? "双向传文件（可下载 + 可上传）" : "只读模式（仅可下载）"];
    if (state.allowDelete) perms.push("允许删除");
    el.modeSubtitle.textContent = perms.join(" · ");
    el.uploadCard.style.display = state.allowUpload ? "block" : "none";
    el.btnMkdir.style.display = state.allowUpload ? "inline-flex" : "none";
    el.btnLogout.style.display = state.requiresPassword ? "inline-flex" : "none";
  }

  async function checkAuthAndInit() {
    try {
      const info = await apiFetch("/api/auth/status");
      state.rootName = info.root_name || "共享文件夹";
      state.allowUpload = !!info.allow_upload;
      state.allowDelete = !!info.allow_delete;
      state.requiresPassword = !!info.requires_password;
      updatePermissionUI();
      if (info.requires_password && !info.authenticated) {
        openLoginModal();
      } else {
        closeLoginModal();
        await Promise.all([loadDir(""), loadNotes()]);
      }
    } catch (err) {
      showToast(err.message);
    }
  }

  async function loadDir(relPath) {
    try {
      const data = await apiFetch(`/api/list?path=${encodeURIComponent(relPath)}`);
      state.currentPath = data.path || "";
      state.rootName = data.root_name || state.rootName;
      state.allowUpload = !!data.allow_upload;
      state.allowDelete = !!data.allow_delete;
      state.items = data.items || [];
      updatePermissionUI();
      renderBreadcrumb();
      renderTable();
      el.btnZipCur.href = `/api/zip?path=${encodeURIComponent(state.currentPath)}`;
      el.btnUp.disabled = !state.currentPath;
    } catch (err) {
      showToast(err.message);
    }
  }

  function renderBreadcrumb() {
    const parts = state.currentPath ? state.currentPath.split("/").filter(Boolean) : [];
    const html = [];
    const isRoot = parts.length === 0;
    html.push(`<span class="crumb ${isRoot ? "current" : ""}" data-path="">🏠 ${escapeHtml(state.rootName)}</span>`);
    let acc = "";
    parts.forEach((seg, idx) => {
      acc = acc ? `${acc}/${seg}` : seg;
      const isLast = idx === parts.length - 1;
      html.push(`<span style="color:#94a3b8">/</span>`);
      html.push(`<span class="crumb ${isLast ? "current" : ""}" data-path="${escapeHtml(acc)}">${escapeHtml(seg)}</span>`);
    });
    el.breadcrumb.innerHTML = html.join("");
    el.breadcrumb.querySelectorAll(".crumb:not(.current)").forEach((node) => {
      node.addEventListener("click", () => loadDir(node.dataset.path || ""));
    });
  }

  function getFilteredSortedItems() {
    const keyword = el.searchInput.value.trim().toLowerCase();
    const sortVal = el.sortSelect.value;
    const filtered = keyword
      ? state.items.filter((it) => it.name.toLowerCase().includes(keyword))
      : state.items.slice();

    filtered.sort((a, b) => {
      if (a.is_dir !== b.is_dir) return a.is_dir ? -1 : 1;
      switch (sortVal) {
        case "name-desc":
          return b.name.localeCompare(a.name, "zh-CN");
        case "size-desc":
          return b.size - a.size || a.name.localeCompare(b.name, "zh-CN");
        case "size-asc":
          return a.size - b.size || a.name.localeCompare(b.name, "zh-CN");
        case "time-desc":
          return b.mtime - a.mtime;
        case "time-asc":
          return a.mtime - b.mtime;
        default:
          return a.name.localeCompare(b.name, "zh-CN");
      }
    });
    return filtered;
  }

  function renderTable() {
    const list = getFilteredSortedItems();
    if (!list.length) {
      el.fileTbody.innerHTML = "";
      el.emptyBox.style.display = "block";
      return;
    }
    el.emptyBox.style.display = "none";

    el.fileTbody.innerHTML = list.map((item) => {
      const icon = getFileIcon(item);
      const sizeText = item.is_dir ? "文件夹" : formatBytes(item.size);
      const timeText = formatTime(item.mtime);
      const encPath = encodeURIComponent(item.path);
      const ops = [];
      if (item.is_dir) {
        ops.push(`<button class="btn btn-sm" data-open="${escapeHtml(item.path)}">打开</button>`);
        ops.push(`<a class="btn btn-sm" href="/api/zip?path=${encPath}">打包ZIP</a>`);
      } else {
        if (isPreviewable(item.mime, item.name)) {
          ops.push(`<a class="btn btn-sm" target="_blank" rel="noopener" href="/api/download?path=${encPath}&inline=1">预览</a>`);
        }
        ops.push(`<a class="btn btn-sm btn-primary" href="/api/download?path=${encPath}">下载</a>`);
      }
      if (state.allowDelete) {
        ops.push(`<button class="btn btn-sm btn-danger" data-del="${escapeHtml(item.path)}" data-name="${escapeHtml(item.name)}">删除</button>`);
      }

      const nameHtml = item.is_dir
        ? `<span class="file-link" data-open="${escapeHtml(item.path)}">${icon} <span>${escapeHtml(item.name)}</span></span>`
        : `<a class="file-link" style="text-decoration:none" href="/api/download?path=${encPath}">${icon} <span>${escapeHtml(item.name)}</span></a>`;

      return `
        <tr>
          <td>${nameHtml}</td>
          <td class="col-size">${sizeText}</td>
          <td class="col-time">${timeText}</td>
          <td class="col-ops"><div class="ops-wrap">${ops.join("")}</div></td>
        </tr>
      `;
    }).join("");

    el.fileTbody.querySelectorAll("[data-open]").forEach((node) => {
      node.addEventListener("click", () => loadDir(node.dataset.open || ""));
    });
    el.fileTbody.querySelectorAll("[data-del]").forEach((node) => {
      node.addEventListener("click", () => deleteItem(node.dataset.del, node.dataset.name));
    });
  }

  async function deleteItem(relPath, name) {
    if (!confirm(`确定要删除 "${name}" 吗？此操作不可恢复。`)) return;
    try {
      await apiFetch("/api/delete", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ path: relPath })
      });
      showToast(`已删除: ${name}`);
      await loadDir(state.currentPath);
    } catch (err) {
      showToast(err.message);
    }
  }

  function enqueueUploads(fileEntries) {
    if (!state.allowUpload) {
      showToast("当前为只读模式，不允许上传");
      return;
    }
    if (!fileEntries.length) return;
    for (const item of fileEntries) {
      const id = `${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;
      const rel = item.relPath || item.file.webkitRelativePath || item.file.name;
      state.queue.push({
        id,
        file: item.file,
        relPath: rel,
        targetDir: state.currentPath,
        status: "waiting",
        loaded: 0,
        speed: 0,
        error: "",
        xhr: null
      });
    }
    renderQueue();
    processQueue();
  }

  function renderQueue() {
    if (!state.queue.length) {
      el.uploadQueue.innerHTML = "";
      return;
    }
    el.uploadQueue.innerHTML = state.queue.map((task) => {
      const pct = task.file.size > 0
        ? Math.min(100, Math.round((task.loaded / task.file.size) * 100))
        : (task.status === "done" ? 100 : 0);
      let statusLabel = "等待上传";
      let barCls = "";
      if (task.status === "uploading") {
        statusLabel = `${pct}% · ${formatBytes(task.speed)}/s`;
      } else if (task.status === "done") {
        statusLabel = "已完成";
        barCls = "done";
      } else if (task.status === "error") {
        statusLabel = `失败: ${task.error}`;
        barCls = "err";
      } else if (task.status === "canceled") {
        statusLabel = "已取消";
        barCls = "err";
      }
      const cancelBtn = (task.status === "waiting" || task.status === "uploading")
        ? `<button class="btn btn-sm btn-danger" data-cancel="${task.id}">取消</button>`
        : "";
      return `
        <div class="queue-item">
          <div class="queue-row">
            <span class="queue-name" title="${escapeHtml(task.relPath)}">📤 ${escapeHtml(task.relPath)} (${formatBytes(task.file.size)})</span>
            <span class="queue-meta">${escapeHtml(statusLabel)} ${cancelBtn}</span>
          </div>
          <div class="progress-track">
            <div class="progress-bar ${barCls}" style="width:${pct}%"></div>
          </div>
        </div>
      `;
    }).join("");

    el.uploadQueue.querySelectorAll("[data-cancel]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const task = state.queue.find((t) => t.id === btn.dataset.cancel);
        if (!task) return;
        if (task.xhr) {
          task.status = "canceled";
          task.xhr.abort();
        } else {
          task.status = "canceled";
        }
        renderQueue();
      });
    });
  }

  async function processQueue() {
    if (state.uploading) return;
    state.uploading = true;
    let uploadedAny = false;
    try {
      while (true) {
        const next = state.queue.find((t) => t.status === "waiting");
        if (!next) break;
        await uploadSingle(next);
        if (next.status === "done") uploadedAny = true;
      }
    } finally {
      state.uploading = false;
      if (uploadedAny) {
        await loadDir(state.currentPath);
      }
    }
  }

  function uploadSingle(task) {
    return new Promise((resolve) => {
      task.status = "uploading";
      const startTime = Date.now();
      let lastTime = startTime;
      let lastLoaded = 0;

      const xhr = new XMLHttpRequest();
      task.xhr = xhr;
      const url = `/api/upload?dir=${encodeURIComponent(task.targetDir)}&relpath=${encodeURIComponent(task.relPath)}`;
      xhr.open("POST", url, true);
      xhr.setRequestHeader("Content-Type", "application/octet-stream");

      xhr.upload.onprogress = (ev) => {
        if (!ev.lengthComputable) return;
        task.loaded = ev.loaded;
        const now = Date.now();
        const dt = (now - lastTime) / 1000;
        if (dt >= 0.25) {
          task.speed = Math.max(0, (ev.loaded - lastLoaded) / dt);
          lastTime = now;
          lastLoaded = ev.loaded;
        }
        renderQueue();
      };

      xhr.onload = () => {
        task.xhr = null;
        let resp = {};
        try { resp = JSON.parse(xhr.responseText || "{}"); } catch (e) {}
        if (xhr.status === 401) {
          task.status = "error";
          task.error = "请先验证密码";
          openLoginModal();
        } else if (xhr.status >= 200 && xhr.status < 300 && resp.ok) {
          task.status = "done";
          task.loaded = task.file.size;
        } else {
          task.status = "error";
          task.error = resp.error || `HTTP ${xhr.status}`;
        }
        renderQueue();
        resolve();
      };

      xhr.onerror = () => {
        task.xhr = null;
        task.status = "error";
        task.error = "网络断开";
        renderQueue();
        resolve();
      };

      xhr.onabort = () => {
        task.xhr = null;
        if (task.status !== "canceled") task.status = "canceled";
        renderQueue();
        resolve();
      };

      renderQueue();
      xhr.send(task.file);
    });
  }

  async function collectDroppedEntries(dataTransfer) {
    const items = dataTransfer.items;
    if (items && items.length && typeof items[0].webkitGetAsEntry === "function") {
      const results = [];
      async function walkEntry(entry, prefix) {
        if (!entry) return;
        if (entry.isFile) {
          const file = await new Promise((res, rej) => entry.file(res, rej));
          results.push({ file, relPath: prefix ? `${prefix}/${file.name}` : file.name });
        } else if (entry.isDirectory) {
          const reader = entry.createReader();
          const nextPrefix = prefix ? `${prefix}/${entry.name}` : entry.name;
          while (true) {
            const batch = await new Promise((res, rej) => reader.readEntries(res, rej));
            if (!batch || !batch.length) break;
            for (const child of batch) {
              await walkEntry(child, nextPrefix);
            }
          }
        }
      }
      const entries = [];
      for (let i = 0; i < items.length; i++) {
        const entry = items[i].webkitGetAsEntry();
        if (entry) entries.push(entry);
      }
      for (const entry of entries) {
        await walkEntry(entry, "");
      }
      return results;
    }
    return Array.from(dataTransfer.files || []).map((f) => ({ file: f, relPath: f.name }));
  }

  async function loadNotes() {
    try {
      const data = await apiFetch("/api/notes");
      renderNotes(data.notes || []);
    } catch (err) {
      // 忽略未登录初始化时的错误
    }
  }

  function renderNotes(notes) {
    if (!notes.length) {
      el.notesList.innerHTML = `<div style="color:#64748b;font-size:13px;text-align:center;padding:12px">暂无共享文字消息</div>`;
      return;
    }
    el.notesList.innerHTML = notes.map((n) => `
      <div class="note-item">
        <div class="note-head">
          <span>来自 ${escapeHtml(n.sender_ip)} · ${escapeHtml(n.time)}</span>
          <button class="btn btn-sm" data-copy="${escapeHtml(n.id)}">复制</button>
        </div>
        <pre class="note-text">${escapeHtml(n.text)}</pre>
      </div>
    `).join("");

    el.notesList.querySelectorAll("[data-copy]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const found = notes.find((x) => x.id === btn.dataset.copy);
        if (!found) return;
        const ok = await copyTextCompat(found.text);
        showToast(ok ? "已复制到剪贴板" : "复制失败，请手动选中复制");
      });
    });
  }

  // 事件绑定
  el.btnUp.addEventListener("click", () => {
    if (!state.currentPath) return;
    const parts = state.currentPath.split("/").filter(Boolean);
    parts.pop();
    loadDir(parts.join("/"));
  });

  el.btnRefresh.addEventListener("click", () => loadDir(state.currentPath));

  el.btnMkdir.addEventListener("click", async () => {
    const name = prompt("请输入新文件夹名称：");
    if (!name || !name.trim()) return;
    try {
      await apiFetch("/api/mkdir", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ dir: state.currentPath, name: name.trim() })
      });
      showToast("文件夹创建成功");
      await loadDir(state.currentPath);
    } catch (err) {
      showToast(err.message);
    }
  });

  el.btnToggleNotes.addEventListener("click", () => {
    el.notesPanel.classList.toggle("open");
    if (el.notesPanel.classList.contains("open")) loadNotes();
  });
  el.btnRefreshNotes.addEventListener("click", loadNotes);

  el.btnSendNote.addEventListener("click", async () => {
    const text = el.noteInput.value.trim();
    if (!text) return showToast("请输入要发送的文字");
    try {
      const data = await apiFetch("/api/notes", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text })
      });
      el.noteInput.value = "";
      renderNotes(data.notes || []);
      showToast("已发送到局域网文字板");
    } catch (err) {
      showToast(err.message);
    }
  });

  el.btnPickFiles.addEventListener("click", () => el.fileInput.click());
  el.btnPickFolder.addEventListener("click", () => el.folderInput.click());

  el.fileInput.addEventListener("change", () => {
    const list = Array.from(el.fileInput.files || []).map((f) => ({ file: f, relPath: f.name }));
    enqueueUploads(list);
    el.fileInput.value = "";
  });

  el.folderInput.addEventListener("change", () => {
    const list = Array.from(el.folderInput.files || []).map((f) => ({
      file: f,
      relPath: f.webkitRelativePath || f.name
    }));
    enqueueUploads(list);
    el.folderInput.value = "";
  });

  ["dragenter", "dragover"].forEach((evt) => {
    el.dropZone.addEventListener(evt, (e) => {
      e.preventDefault();
      e.stopPropagation();
      el.dropZone.classList.add("dragover");
    });
  });
  ["dragleave", "drop"].forEach((evt) => {
    el.dropZone.addEventListener(evt, (e) => {
      e.preventDefault();
      e.stopPropagation();
      el.dropZone.classList.remove("dragover");
    });
  });
  el.dropZone.addEventListener("drop", async (e) => {
    if (!e.dataTransfer) return;
    const entries = await collectDroppedEntries(e.dataTransfer);
    enqueueUploads(entries);
  });

  el.searchInput.addEventListener("input", renderTable);
  el.sortSelect.addEventListener("change", renderTable);

  el.loginForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    el.loginErr.textContent = "";
    try {
      await apiFetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ password: el.loginPwd.value })
      });
      closeLoginModal();
      await Promise.all([loadDir(""), loadNotes()]);
    } catch (err) {
      el.loginErr.textContent = err.message;
    }
  });

  el.btnLogout.addEventListener("click", async () => {
    await fetch("/api/auth/logout", { method: "POST" }).catch(() => {});
    openLoginModal();
  });

  checkAuthAndInit();
})();
</script>
</body>
</html>
"""
