const logOutput = document.querySelector("#log-output");
const roomInput = document.querySelector("#room-url");
const saveRoom = document.querySelector("#save-room");
const startRecord = document.querySelector("#start-record");
const topStart = document.querySelector("#top-start");
const stopRecord = document.querySelector("#stop-record");
const clearLog = document.querySelector("#clear-log");
const recordState = document.querySelector("#record-state");
const recordDesc = document.querySelector("#record-desc");
const statusCard = document.querySelector("#status-card");
const currentRoom = document.querySelector("#current-room");
const roomBadge = document.querySelector("#room-badge");
const transcriptState = document.querySelector("#transcript-state");
const transcriptDesc = document.querySelector("#transcript-desc");
const mergeBtn = document.querySelector("#merge-btn");
const clipBtn = document.querySelector("#clip-btn");
const fullTranscribe = document.querySelector("#full-transcribe");
const partTranscribe = document.querySelector("#part-transcribe");
const refreshBtn = document.querySelector("#refresh-btn");
const toast = document.querySelector("#toast");
const licenseModal = document.querySelector("#license-modal");
const licenseKeyInput = document.querySelector("#license-key-input");
const licenseActivateBtn = document.querySelector("#license-activate-btn");
const licenseCancelBtn = document.querySelector("#license-cancel-btn");
const licenseMessage = document.querySelector("#license-message");
const environmentModal = document.querySelector("#environment-modal");
const environmentProgressFill = document.querySelector("#environment-progress-fill");
const environmentPercent = document.querySelector("#environment-percent");
const environmentLabel = document.querySelector("#environment-label");
const environmentState = document.querySelector("#environment-state");
const environmentComponents = document.querySelector("#environment-components");
const environmentLog = document.querySelector("#environment-log");
const environmentRetry = document.querySelector("#environment-retry");
const environmentLater = document.querySelector("#environment-later");
const progressFill = document.querySelector("#progress-fill");
const progressLabel = document.querySelector("#progress-label");
const progressPercent = document.querySelector("#progress-percent");
const pipelineBadge = document.querySelector("#pipeline-badge");
const mergeDate = document.querySelector("#merge-date");
const mergeKeyword = document.querySelector("#merge-keyword");
const clipStart = document.querySelector("#clip-start");
const clipEnd = document.querySelector("#clip-end");
const clipVideoSelect = document.querySelector("#clip-video-select");
const refreshClipVideos = document.querySelector("#refresh-clip-videos");
const subtitleVideoSelect = document.querySelector("#subtitle-video-select");
const subtitleFontSize = document.querySelector("#subtitle-font-size");
const subtitlePosition = document.querySelector("#subtitle-position");
const subtitleColor = document.querySelector("#subtitle-color");
const burnSubtitlesButton = document.querySelector("#burn-subtitles-btn");
const refreshSubtitleVideos = document.querySelector("#refresh-subtitle-videos");
const settingQuality = document.querySelector("#setting-quality");
const settingFormat = document.querySelector("#setting-format");
const settingSegment = document.querySelector("#setting-segment");
const settingThreads = document.querySelector("#setting-threads");
const saveRecordSettings = document.querySelector("#save-record-settings");
const douyinCookieValue = document.querySelector("#douyin-cookie-value");
const saveDouyinCookieButton = document.querySelector("#save-douyin-cookie");
const importDouyinCookieButton = document.querySelector("#import-douyin-cookie");
const douyinCookieFile = document.querySelector("#douyin-cookie-file");
const douyinCookieHint = document.querySelector("#douyin-cookie-hint");
const credentialField = document.querySelector("#credential-field");
const credentialValue = document.querySelector("#credential-value");
const saveCredentialButton = document.querySelector("#save-credential");
const clearCredentialButton = document.querySelector("#clear-credential");
const openRecorderConfig = document.querySelector("#open-recorder-config");
const credentialStatus = document.querySelector("#credential-status");
const credentialHint = document.querySelector("#credential-hint");
const streamerName = document.querySelector("#streamer-name");
const streamerUrl = document.querySelector("#streamer-url");
const saveStreamer = document.querySelector("#save-streamer");
const streamerList = document.querySelector("#streamer-list");
const streamerCount = document.querySelector("#streamer-count");
const recordingsList = document.querySelector("#recordings-list");
const refreshRecordings = document.querySelector("#refresh-recordings");
const transcriptList = document.querySelector("#transcript-list");
const transcriptVideoSelect = document.querySelector("#transcript-video-select");
const refreshTranscript = document.querySelector("#refresh-transcript");
const useSelectedSegments = document.querySelector("#use-selected-segments");
const clearSegments = document.querySelector("#clear-segments");
const selectedSegmentInfo = document.querySelector("#selected-segment-info");
const aiSummaryBadge = document.querySelector("#ai-summary-badge");
const aiSettingsPanel = document.querySelector("#ai-settings");
const aiBaseUrl = document.querySelector("#ai-base-url");
const aiModel = document.querySelector("#ai-model");
const aiApiKey = document.querySelector("#ai-api-key");
const aiChunkChars = document.querySelector("#ai-chunk-chars");
const saveAiSettingsButton = document.querySelector("#save-ai-settings");
const testAiConnectionButton = document.querySelector("#test-ai-connection");
const clearAiKeyButton = document.querySelector("#clear-ai-key");
const aiSettingsHint = document.querySelector("#ai-settings-hint");
const startAiSummaryButton = document.querySelector("#start-ai-summary");
const retryFailedAiButton = document.querySelector("#retry-failed-ai");
const aiSummaryProgressText = document.querySelector("#ai-summary-progress-text");
const aiSummaryProgress = document.querySelector("#ai-summary-progress");
const aiChunkList = document.querySelector("#ai-chunk-list");
const aiSummaryResult = document.querySelector("#ai-summary-result");
const rootPath = document.querySelector("#root-path");
const appVersion = document.querySelector("#app-version");
const folderButtons = [...document.querySelectorAll("[data-folder]")];
const navButtons = [...document.querySelectorAll("[data-nav]")];
const steps = [...document.querySelectorAll(".step")];

let toastTimer;
let pollTimer;
let transcriptSegments = [];
let recordingFiles = [];
let currentClipVideo = "";
let currentTranscriptVideo = "";
let currentSubtitleVideo = "";
let licenseResolve = null;
let credentialFields = [];
let environmentPollTimer = null;
let environmentRunToken = 0;
let currentRoot = "";
let appInitialized = false;
let aiPollTimer = null;
let aiApiKeyConfigured = false;
let recordStartPending = false;

function hasBackend() {
  return Boolean(window.pywebview?.api);
}

function appendLog(message) {
  const time = new Date().toLocaleTimeString("zh-CN", { hour12: false });
  logOutput.textContent += `\n[${time}] ${message}`;
  logOutput.scrollTop = logOutput.scrollHeight;
}

function showToast(message) {
  toast.textContent = message;
  toast.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove("show"), 1800);
}

function setLicenseMessage(message, type = "") {
  licenseMessage.textContent = message;
  licenseMessage.classList.toggle("error", type === "error");
  licenseMessage.classList.toggle("success", type === "success");
}

function openLicenseDialog() {
  licenseModal.classList.remove("hidden");
  licenseKeyInput.value = "";
  setLicenseMessage("请输入授权密钥。");
  setTimeout(() => licenseKeyInput.focus(), 50);
  return new Promise((resolve) => {
    licenseResolve = resolve;
  });
}

function closeLicenseDialog(ok) {
  licenseModal.classList.add("hidden");
  if (licenseResolve) {
    licenseResolve(ok);
    licenseResolve = null;
  }
}

async function activateFromDialog() {
  const key = licenseKeyInput.value.trim();
  if (!key) {
    setLicenseMessage("请输入授权密钥。", "error");
    return;
  }
  if (!hasBackend()) {
    setLicenseMessage("静态预览模式无法激活。", "error");
    return;
  }
  licenseActivateBtn.disabled = true;
  setLicenseMessage("正在验证密钥...");
  const result = await window.pywebview.api.activate(key);
  appendLog(result.message);
  showToast(result.ok ? "激活成功" : "激活失败");
  licenseActivateBtn.disabled = false;
  if (!result.ok) {
    setLicenseMessage(result.message, "error");
    return;
  }
  setLicenseMessage("激活成功。", "success");
  setTimeout(() => closeLicenseDialog(true), 350);
}

function renderCredentialFields(fields = []) {
  credentialFields = fields;
  const previous = credentialField.value;
  credentialField.replaceChildren();
  if (!fields.length) {
    const option = document.createElement("option");
    option.value = "";
    option.textContent = "未找到可配置字段";
    credentialField.append(option);
    credentialStatus.textContent = "不可用";
    credentialStatus.className = "badge neutral";
    douyinCookieHint.textContent = `未找到录制器配置。请确认发布包已完整解压，不要只复制 EXE。配置应位于：${currentRoot}\\DouyinLiveRecorder\\config\\config.ini`;
    return;
  }
  const groups = new Map();
  fields.forEach((item) => {
    if (!groups.has(item.category)) {
      const group = document.createElement("optgroup");
      group.label = item.category;
      groups.set(item.category, group);
      credentialField.append(group);
    }
    const option = document.createElement("option");
    option.value = item.name;
    option.textContent = `${item.configured ? "已配置" : "未配置"} · ${item.name}`;
    groups.get(item.category).append(option);
  });
  credentialField.value = fields.some((item) => item.name === previous) ? previous : fields[0].name;
  const douyin = fields.find((item) => item.name === "抖音cookie");
  credentialStatus.textContent = douyin?.configured ? "抖音已配置" : "等待 Cookie";
  credentialStatus.className = `badge ${douyin?.configured ? "green" : "neutral"}`;
  douyinCookieHint.textContent = douyin?.configured
    ? "抖音 Cookie 已由 Windows 当前账户加密保存。输入新内容并保存可覆盖旧值，软件不会回显原值。"
    : "支持直接粘贴、Netscape cookies.txt、浏览器 Cookie JSON；保存后使用 Windows DPAPI 加密。";
  updateCredentialHint();
}

function updateCredentialHint() {
  const item = credentialFields.find((entry) => entry.name === credentialField.value);
  if (!item) return;
  credentialHint.textContent = `${item.name}：${item.configured ? "当前已配置；输入新内容可覆盖，点击清除可删除。" : "当前未配置；输入内容后点击保存。"}`;
}

async function saveCredential(clear = false) {
  if (!hasBackend()) {
    showToast("静态预览模式无法保存凭据");
    return;
  }
  const field = credentialField.value;
  if (!field) {
    showToast("请选择凭据字段");
    return;
  }
  const value = clear ? "" : credentialValue.value.trim();
  if (!clear && !value) {
    showToast("请输入凭据内容");
    return;
  }
  const result = await window.pywebview.api.save_credential(field, value);
  appendLog(result.message);
  showToast(result.message);
  if (result.ok) {
    credentialValue.value = "";
    renderCredentialFields(result.fields || []);
  }
}

async function saveDouyinCookie() {
  if (!hasBackend()) {
    showToast("静态预览模式无法保存 Cookie");
    return;
  }
  const value = douyinCookieValue.value.trim();
  if (!value) {
    showToast("请粘贴完整 Cookie");
    return;
  }
  saveDouyinCookieButton.disabled = true;
  const result = await window.pywebview.api.save_douyin_cookie(value);
  appendLog(result.message);
  showToast(result.message);
  saveDouyinCookieButton.disabled = false;
  if (result.ok) {
    douyinCookieValue.value = "";
    renderCredentialFields(result.fields || []);
  }
}

async function importDouyinCookieFile(file) {
  if (!file || !hasBackend()) return;
  try {
    const content = await file.text();
    const result = await window.pywebview.api.import_douyin_cookie(file.name, content);
    appendLog(result.message);
    showToast(result.message);
    if (result.ok) renderCredentialFields(result.fields || []);
  } catch (error) {
    const message = `Cookie 文件读取失败：${error}`;
    appendLog(message);
    showToast(message);
  } finally {
    douyinCookieFile.value = "";
  }
}

function applyRoot(root) {
  currentRoot = root || currentRoot || "程序目录";
  if (rootPath) rootPath.textContent = currentRoot;
}

function renderEnvironmentComponents(environment = {}) {
  const components = environment.components || {};
  const labels = [
    ["python", "Python 3.9"],
    ["ffmpeg", "FFmpeg"],
    ["node", "Node.js"],
    ["recorder", "录制器"],
    ["funclip", "FunClip"],
  ];
  environmentComponents.replaceChildren();
  labels.forEach(([key, label]) => {
    const item = document.createElement("div");
    item.className = `environment-component ${components[key] ? "ready" : ""}`;
    item.textContent = `${components[key] ? "已就绪" : "待安装"} · ${label}`;
    environmentComponents.append(item);
  });
}

function appendEnvironmentLog(lines = []) {
  if (!lines.length) return;
  environmentLog.textContent += `\n${lines.join("\n")}`;
  if (environmentLog.textContent.length > 14000) {
    environmentLog.textContent = environmentLog.textContent.slice(-12000);
  }
  environmentLog.scrollTop = environmentLog.scrollHeight;
}

function updateEnvironmentProgress(percent, label) {
  const value = Math.max(0, Math.min(100, Number(percent) || 0));
  environmentProgressFill.style.width = `${value}%`;
  environmentPercent.textContent = `${value}%`;
  environmentLabel.textContent = label || "正在准备运行环境";
}

function openEnvironmentDialog(environment = {}) {
  environmentModal.classList.remove("hidden");
  renderEnvironmentComponents(environment);
  if (environment.ready) {
    updateEnvironmentProgress(100, "运行环境已安装完成");
    environmentState.textContent = "已就绪";
    environmentRetry.textContent = "关闭";
    environmentRetry.disabled = false;
  } else {
    environmentState.textContent = "需要安装";
    environmentRetry.textContent = "开始安装";
    environmentRetry.disabled = false;
  }
}

async function startEnvironmentInstall() {
  if (!hasBackend()) return;
  const runToken = ++environmentRunToken;
  clearInterval(environmentPollTimer);
  environmentPollTimer = null;
  environmentModal.classList.remove("hidden");
  environmentRetry.disabled = true;
  environmentRetry.textContent = "安装中...";
  environmentState.textContent = "正在联网安装";
  environmentLog.textContent = "正在检查内置 Python 3.9、FFmpeg 与 Node.js...";
  updateEnvironmentProgress(1, "正在启动安装程序");
  const result = await window.pywebview.api.run_action("setup_environment", {});
  if (runToken !== environmentRunToken) return;
  appendLog(result.message);
  if (!result.ok) {
    environmentState.textContent = "启动失败";
    environmentRetry.disabled = false;
    environmentRetry.textContent = "重试安装";
    appendEnvironmentLog([result.message]);
    return;
  }

  const taskId = result.taskId;
  environmentPollTimer = setInterval(async () => {
    let status;
    try {
      status = await window.pywebview.api.get_status();
    } catch (error) {
      appendEnvironmentLog([`读取安装状态失败：${error}`]);
      return;
    }
    if (runToken !== environmentRunToken || status.taskId !== taskId) return;
    status.logs.forEach(appendLog);
    appendEnvironmentLog(status.logs || []);
    updateEnvironmentProgress(status.setupProgress, status.setupLabel);
    renderEnvironmentComponents(status.environment || {});
    if (status.running || status.lastExitCode === null) return;

    clearInterval(environmentPollTimer);
    environmentPollTimer = null;
    if (status.lastExitCode === 0 && status.environment?.ready) {
      updateEnvironmentProgress(100, "运行环境安装完成");
      environmentState.textContent = "安装完成";
      environmentRetry.disabled = false;
      environmentRetry.textContent = "完成";
      showToast("运行环境安装完成");
    } else {
      environmentState.textContent = "安装失败";
      environmentRetry.disabled = false;
      environmentRetry.textContent = "重试安装";
      if (status.lastError) {
        appendEnvironmentLog(["", "安装失败详情：", status.lastError]);
        environmentLog.scrollTop = environmentLog.scrollHeight;
      }
      showToast("环境安装失败，可点击重试");
    }
  }, 800);
}

async function ensureEnvironment(environment = {}) {
  if (environment.ready) return;
  openEnvironmentDialog(environment);
  await startEnvironmentInstall();
}

function applyVersion(version) {
  if (appVersion && version) appVersion.textContent = `v${version}`;
}

async function checkForUpdates(attempt = 0) {
  if (!hasBackend() || typeof window.pywebview.api.get_update_info !== "function") return;
  let info;
  try {
    info = await window.pywebview.api.get_update_info();
  } catch {
    return;
  }
  applyVersion(info.version);
  if (!info.checked) {
    if (attempt < 5) setTimeout(() => checkForUpdates(attempt + 1), 4000);
    return;
  }
  if (info.available) {
    appendLog(`发现新版本 ${info.latest}（当前 v${info.version}）。${info.url ? `下载地址：${info.url}` : ""}`);
    showToast(`发现新版本 ${info.latest}`);
    if (appVersion) {
      appVersion.textContent = `v${info.version} → ${info.latest}`;
      appVersion.classList.add("update-available");
      appVersion.title = info.url ? `新版本下载：${info.url}` : "发现新版本";
    }
  }
}

async function initializeAppState(state) {
  applyRoot(state.root);
  applyVersion(state.version);
  if (state.roomUrl) markRoomSaved(state.roomUrl);
  applyRecordSettings(state.recordSettings || {});
  applyAiSettings(state.aiSettings || {});
  renderCredentialFields(state.credentialFields || []);
  renderStreamers(state.streamers || []);
  if (!appInitialized) {
    await loadRecordings();
    await loadTranscript();
    appendLog("WebApp 后端已连接。");
    appInitialized = true;
    setTimeout(() => checkForUpdates(), 3000);
  }
  await ensureEnvironment(state.environment || {});
}

function setProgress(percent, label) {
  progressFill.style.width = `${percent}%`;
  progressPercent.textContent = `${percent}%`;
  progressLabel.textContent = label;
  pipelineBadge.textContent = percent === 100 ? "完成" : percent > 0 ? "运行中" : "待命";
  steps.forEach((step, index) => {
    step.classList.toggle("active", index <= Math.floor(percent / 25));
  });
}

function finishAction(action, exitCode) {
  if (exitCode !== 0) return;
  if (action === "start_record") {
    statusCard.classList.add("is-recording");
    recordState.textContent = "录制器运行中";
    recordDesc.textContent = "直播中将写入 records；未开播时会持续等待";
    setProgress(50, "监测直播中");
  }
  if (action === "cut_clip") {
    setProgress(100, "剪辑完成");
    appendLog("剪辑完成，文件已输出到 clips 目录。");
  }
  if (action === "burn_subtitles") {
    setProgress(100, "字幕视频已导出");
    appendLog("字幕视频已输出到 subtitled 目录。");
  }
  if (action === "merge_transcribe") {
    transcriptState.textContent = "已生成";
    transcriptDesc.textContent = "latest_timed_text.md 已更新";
    setProgress(90, "文稿已生成");
  }
}

function setActiveNav(button) {
  navButtons.forEach((item) => item.classList.toggle("active", item === button));
}

function scrollToPanel(selector) {
  const panel = document.querySelector(selector);
  if (!panel) return;
  panel.scrollIntoView({ behavior: "smooth", block: "center" });
  panel.classList.add("attention");
  setTimeout(() => panel.classList.remove("attention"), 1100);
}

function cleanDouyinUrl(url) {
  try {
    const parsed = new URL(url.trim());
    if (parsed.hostname.endsWith("douyin.com")) {
      const roomId = parsed.pathname.match(/\/(\d{5,})/)?.[1];
      return roomId ? `${parsed.protocol}//${parsed.hostname}/${roomId}` : url.trim();
    }
  } catch {
    return url.trim();
  }
  return url.trim();
}

function markRoomSaved(url) {
  roomInput.value = url;
  currentRoom.textContent = url.replace("https://live.douyin.com/", "抖音 / ");
  roomBadge.textContent = "已保存";
  roomBadge.className = "badge green";
  setProgress(25, "直播间已导入");
}

function applyRecordSettings(settings = {}) {
  if (settings.quality) settingQuality.value = settings.quality;
  if (settings.format) settingFormat.value = settings.format;
  if (settings.segmentSeconds) settingSegment.value = settings.segmentSeconds;
  if (settings.threads) settingThreads.value = settings.threads;
}

function applyAiSettings(settings = {}) {
  if (settings.baseUrl) aiBaseUrl.value = settings.baseUrl;
  if (settings.model) aiModel.value = settings.model;
  if (settings.chunkChars) aiChunkChars.value = settings.chunkChars;
  aiApiKeyConfigured = Boolean(settings.apiKeyConfigured);
  aiApiKey.value = "";
  aiSettingsHint.textContent = aiApiKeyConfigured
    ? "API Key 已由 Windows 当前账户加密保存。总结时只发送所选文稿文字，不发送视频或 Cookie。"
    : "尚未配置 API Key。可填写阿里云百炼或其他 OpenAI 兼容接口；密钥会使用 Windows DPAPI 加密。";
}

async function saveAiSettings(clearApiKey = false) {
  if (!hasBackend()) {
    showToast("静态预览模式无法保存 AI 设置");
    return false;
  }
  const payload = {
    baseUrl: aiBaseUrl.value.trim(),
    model: aiModel.value.trim(),
    chunkChars: aiChunkChars.value,
    apiKey: clearApiKey ? "" : aiApiKey.value.trim(),
    clearApiKey,
  };
  const result = await window.pywebview.api.save_ai_settings(payload);
  appendLog(result.message);
  showToast(result.message);
  if (result.ok) applyAiSettings(result.settings || {});
  return Boolean(result.ok);
}

async function testAiConnection() {
  if (!hasBackend()) return;
  testAiConnectionButton.disabled = true;
  testAiConnectionButton.textContent = "测试中...";
  const result = await window.pywebview.api.test_ai_connection();
  appendLog(result.message);
  showToast(result.ok ? "AI 接口连接成功" : result.message);
  testAiConnectionButton.disabled = false;
  testAiConnectionButton.textContent = "测试连接";
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function setEmpty(container, text) {
  container.innerHTML = `<div class="empty-state">${escapeHtml(text)}</div>`;
}

function renderStreamers(items = []) {
  streamerCount.textContent = `${items.length} 个`;
  if (!items.length) {
    setEmpty(streamerList, "还没有保存主播。");
    return;
  }
  streamerList.innerHTML = items.map((item) => `
    <div class="streamer-item">
      <div class="streamer-meta">
        <strong>${escapeHtml(item.name)}</strong>
        <small>${escapeHtml(item.url)}</small>
      </div>
      <div class="streamer-actions">
        <button class="tiny-button" type="button" data-use-streamer="${escapeHtml(item.url)}">套用</button>
        <button class="tiny-button danger" type="button" data-delete-streamer="${escapeHtml(item.name)}">删除</button>
      </div>
    </div>
  `).join("");
}

function renderRecordings(files = []) {
  recordingFiles = files;
  renderClipVideoOptions(files);
  renderTranscriptVideoOptions(files);
  renderSubtitleVideoOptions(files);
  if (!files.length) {
    setEmpty(recordingsList, "还没有找到录制文件。");
    return;
  }
  recordingsList.innerHTML = files.map((file) => `
    <div class="record-item">
      <div class="record-meta">
        <strong>${escapeHtml(file.name)}</strong>
        <small>${escapeHtml(file.streamer)} · ${escapeHtml(file.sizeText)} · ${escapeHtml(file.modifiedText)} · ${file.hasTranscript ? "有文稿" : "未转写"}</small>
      </div>
      <div class="record-actions">
        <button class="tiny-button" type="button" data-select-video="${escapeHtml(file.path)}">设为当前</button>
      </div>
    </div>
  `).join("");
}

function renderClipVideoOptions(files = []) {
  if (!clipVideoSelect) return;
  if (!files.length) {
    clipVideoSelect.innerHTML = '<option value="">没有可选择的视频</option>';
    return;
  }
  clipVideoSelect.innerHTML = [
    '<option value="">请选择要剪辑的直播文件</option>',
    ...files.map((file) => (
      `<option value="${escapeHtml(file.path)}">${escapeHtml(file.streamer)} · ${escapeHtml(file.name)}</option>`
    )),
  ].join("");
  if (currentClipVideo && files.some((file) => file.path === currentClipVideo)) {
    clipVideoSelect.value = currentClipVideo;
  }
}

function renderTranscriptVideoOptions(files = []) {
  if (!transcriptVideoSelect) return;
  if (!files.length) {
    transcriptVideoSelect.innerHTML = '<option value="">没有可选择的视频</option>';
    return;
  }
  if (!currentTranscriptVideo) {
    const firstWithTranscript = files.find((file) => file.hasTranscript);
    currentTranscriptVideo = firstWithTranscript?.path || "";
  }
  transcriptVideoSelect.innerHTML = [
    '<option value="">请选择文稿对应的直播文件</option>',
    ...files.map((file) => {
      const state = file.hasTranscript ? "有文稿" : "未转写";
      return `<option value="${escapeHtml(file.path)}">${escapeHtml(file.streamer)} · ${escapeHtml(file.name)} · ${state}</option>`;
    }),
  ].join("");
  if (currentTranscriptVideo && files.some((file) => file.path === currentTranscriptVideo)) {
    transcriptVideoSelect.value = currentTranscriptVideo;
  }
}

function renderSubtitleVideoOptions(files = []) {
  if (!subtitleVideoSelect) return;
  if (!files.length) {
    subtitleVideoSelect.innerHTML = '<option value="">没有可选择的视频</option>';
    return;
  }
  if (!currentSubtitleVideo) {
    currentSubtitleVideo = files.find((file) => file.hasTranscript)?.path || "";
  }
  subtitleVideoSelect.innerHTML = [
    '<option value="">请选择已完成转写的视频</option>',
    ...files.map((file) => {
      const state = file.hasTranscript ? "有文稿" : "未转写";
      return `<option value="${escapeHtml(file.path)}">${escapeHtml(file.streamer)} · ${escapeHtml(file.name)} · ${state}</option>`;
    }),
  ].join("");
  if (currentSubtitleVideo && files.some((file) => file.path === currentSubtitleVideo)) {
    subtitleVideoSelect.value = currentSubtitleVideo;
  }
}

function renderTranscript(segments = [], source = "") {
  transcriptSegments = segments;
  updateSelectedSegmentInfo();
  if (!segments.length) {
    setEmpty(transcriptList, "这个视频还没有可勾选的分段文稿。请先选择有文稿的视频，或先转写当前视频。");
    return;
  }
  transcriptList.innerHTML = segments.map((seg) => `
    <label class="segment-item">
      <input type="checkbox" data-segment-index="${seg.index - 1}" />
      <div class="segment-meta">
        <span class="segment-time"><span>${escapeHtml(seg.start)}</span><span>→</span><span>${escapeHtml(seg.end)}</span></span>
        <strong>${escapeHtml(seg.text)}</strong>
      </div>
    </label>
  `).join("");
  if (source) appendLog(`文稿来源：${source}`);
}

function aiStatusLabel(status) {
  return {
    idle: "未开始",
    starting: "准备中",
    running: "总结中",
    merging: "汇总中",
    paused: "等待重试",
    partial: "部分失败",
    failed: "失败",
    completed: "已完成",
    pending: "等待",
  }[status] || status || "未开始";
}

function renderAiChunks(chunks = []) {
  if (!chunks.length) {
    aiChunkList.innerHTML = "";
    retryFailedAiButton.hidden = true;
    return;
  }
  const hasFailed = chunks.some((chunk) => chunk.status === "failed");
  retryFailedAiButton.hidden = !hasFailed;
  aiChunkList.innerHTML = chunks.map((chunk) => {
    const status = chunk.status || "pending";
    const error = chunk.error ? `<small>${escapeHtml(chunk.error)}</small>` : "";
    const retry = status === "failed"
      ? `<button class="tiny-button" type="button" data-retry-ai-chunk="${Number(chunk.index)}">单独重试</button>`
      : "";
    return `
      <div class="ai-chunk-item ${escapeHtml(status)}">
        <div>
          <strong>分块 ${Number(chunk.index)}</strong>
          <span class="ai-time">${escapeHtml(chunk.start)} - ${escapeHtml(chunk.end)}</span>
          ${error}
        </div>
        <div class="ai-chunk-state">
          <span>${escapeHtml(aiStatusLabel(status))}</span>
          ${retry}
        </div>
      </div>
    `;
  }).join("");
}

function renderTimedAiItems(items = [], type = "item") {
  if (!items.length) return '<div class="empty-state">暂无内容</div>';
  return `<div class="ai-result-list">${items.map((item) => {
    const clipAction = type === "clip"
      ? `<button class="tiny-button" type="button" data-ai-clip-start="${escapeHtml(item.start)}" data-ai-clip-end="${escapeHtml(item.end)}">填入剪辑</button>`
      : "";
    return `
      <div class="ai-clip-item">
        <div>
          <span class="ai-time">${escapeHtml(item.start)} - ${escapeHtml(item.end)}</span>
          <strong>${escapeHtml(item.title)}</strong>
          <p>${escapeHtml(item.summary)}</p>
          ${item.reason ? `<small>${escapeHtml(item.reason)}</small>` : ""}
        </div>
        ${clipAction}
      </div>
    `;
  }).join("")}</div>`;
}

function renderAiSummaryResult(result) {
  const final = result?.final;
  if (!final) {
    setEmpty(aiSummaryResult, "还没有 AI 总结结果。");
    return;
  }
  const titles = (final.title_suggestions || []).length
    ? `<ol>${final.title_suggestions.map((title) => `<li>${escapeHtml(title)}</li>`).join("")}</ol>`
    : '<div class="empty-state">暂无标题建议</div>';
  aiSummaryResult.innerHTML = `
    <section class="ai-result-section">
      <h4>全文摘要</h4>
      <p>${escapeHtml(final.overall_summary || "暂无摘要")}</p>
    </section>
    <section class="ai-result-section">
      <h4>主题时间段</h4>
      ${renderTimedAiItems(final.topics || [])}
    </section>
    <section class="ai-result-section">
      <h4>精彩案例</h4>
      ${renderTimedAiItems(final.cases || [])}
    </section>
    <section class="ai-result-section">
      <h4>标题建议</h4>
      ${titles}
    </section>
    <section class="ai-result-section">
      <h4>可直接剪辑的片段</h4>
      ${renderTimedAiItems(final.clip_suggestions || [], "clip")}
    </section>
  `;
}

function renderAiSummaryStatus(payload = {}) {
  const runtime = payload.runtime || {};
  const total = Number(runtime.totalChunks) || (payload.chunks || []).length;
  const completed = Number(runtime.completedChunks) || 0;
  const failed = Number(runtime.failedChunks) || 0;
  const status = runtime.status || "idle";
  const percent = total ? Math.round((completed / total) * 100) : (status === "completed" ? 100 : 0);
  aiSummaryBadge.textContent = aiStatusLabel(status);
  aiSummaryBadge.className = `badge ${status === "completed" ? "green" : "neutral"}`;
  aiSummaryProgress.style.width = `${Math.max(0, Math.min(100, percent))}%`;
  aiSummaryProgressText.textContent = total
    ? `${runtime.message || aiStatusLabel(status)} · ${completed}/${total} 块完成${failed ? `，${failed} 块失败` : ""}`
    : (runtime.message || "选择有文稿的视频后开始");
  startAiSummaryButton.disabled = Boolean(runtime.running);
  startAiSummaryButton.textContent = runtime.running ? "总结中..." : "AI 总结";
  renderAiChunks(payload.chunks || []);
  renderAiSummaryResult(payload.result);
}

async function loadAiSummary(videoPath = "") {
  if (!hasBackend() || !videoPath) {
    renderAiSummaryStatus({ runtime: { status: "idle", message: "选择有文稿的视频后开始" } });
    return;
  }
  const result = await window.pywebview.api.get_ai_summary_status(videoPath);
  renderAiSummaryStatus(result);
}

function startAiPolling(videoPath) {
  clearInterval(aiPollTimer);
  aiPollTimer = setInterval(async () => {
    if (!hasBackend()) return;
    const status = await window.pywebview.api.get_ai_summary_status(videoPath);
    renderAiSummaryStatus(status);
    if (!status.runtime?.running) {
      clearInterval(aiPollTimer);
      aiPollTimer = null;
      appendLog(status.runtime?.message || "AI 总结任务结束。");
      showToast(status.runtime?.status === "completed" ? "AI 总结已完成" : "AI 总结已暂停，可重试失败分块");
    }
  }, 1000);
}

async function startAiSummary(retryIndex = null) {
  const videoPath = transcriptVideoSelect?.value || currentTranscriptVideo;
  if (!videoPath) {
    showToast("请先选择文稿对应的视频");
    return;
  }
  if (!aiApiKeyConfigured) {
    aiSettingsPanel.open = true;
    aiApiKey.focus();
    showToast("请先保存 AI API Key");
    return;
  }
  const result = retryIndex === null
    ? await window.pywebview.api.start_ai_summary(videoPath)
    : await window.pywebview.api.retry_ai_summary_chunk(videoPath, retryIndex);
  appendLog(result.message);
  showToast(result.message);
  if (!result.ok) return;
  await loadAiSummary(videoPath);
  startAiPolling(videoPath);
}

function getSelectedSegments() {
  return [...document.querySelectorAll("[data-segment-index]:checked")]
    .map((checkbox) => transcriptSegments[Number(checkbox.dataset.segmentIndex)])
    .filter(Boolean);
}

function updateSelectedSegmentInfo() {
  const selected = getSelectedSegments();
  if (!selected.length) {
    selectedSegmentInfo.textContent = "未选择文稿";
    return;
  }
  selectedSegmentInfo.textContent = `已选择 ${selected.length} 段：${selected[0].start} → ${selected[selected.length - 1].end}`;
}

function useSelectedTimeRange() {
  const selected = getSelectedSegments();
  if (!selected.length) {
    showToast("请先勾选文稿");
    return;
  }
  clipStart.value = selected[0].start;
  clipEnd.value = selected[selected.length - 1].end;
  scrollToPanel("#clip-panel");
  showToast("已填入剪辑时间");
}

async function setClipVideo(path) {
  if (!path) {
    currentClipVideo = "";
    return false;
  }
  currentClipVideo = path;
  if (hasBackend()) {
    const result = await window.pywebview.api.select_video(path);
    appendLog(result.message);
    showToast(result.ok ? "已选择剪辑视频" : result.message);
    return result.ok;
  }
  showToast("已选择剪辑视频");
  return true;
}

async function setTranscriptVideo(path, shouldLoad = true) {
  currentTranscriptVideo = path || "";
  if (transcriptVideoSelect) transcriptVideoSelect.value = currentTranscriptVideo;
  if (path) {
    currentSubtitleVideo = path;
    if (subtitleVideoSelect) subtitleVideoSelect.value = path;
    currentClipVideo = path;
    if (clipVideoSelect) clipVideoSelect.value = path;
    await setClipVideo(path);
  }
  if (shouldLoad) await loadTranscript();
}

async function saveRoomUrl() {
  const cleaned = cleanDouyinUrl(roomInput.value);
  if (!cleaned) {
    appendLog("直播间为空，请先输入链接。");
    showToast("请输入直播间链接");
    return "";
  }
  if (hasBackend()) {
    const result = await window.pywebview.api.save_room_url(cleaned);
    if (!result.ok) {
      appendLog(result.message);
      showToast(result.message);
      return "";
    }
    markRoomSaved(result.url);
  } else {
    markRoomSaved(cleaned);
  }
  appendLog(`已导入直播间：${cleaned}`);
  showToast("直播间已导入");
  return cleaned;
}

async function runAction(action, payload = {}, visual = {}) {
  if (hasBackend()) {
    const result = await window.pywebview.api.run_action(action, payload);
    appendLog(result.message);
    showToast(result.message);
    if (!result.ok) {
      if (result.message.includes("运行环境")) {
        const state = await window.pywebview.api.get_initial_state();
        openEnvironmentDialog(state.environment || {});
      }
      return false;
    }
    startPolling();
  } else {
    appendLog(visual.mockLog || `模拟执行：${action}`);
    showToast(visual.toast || "任务已模拟启动");
  }
  return true;
}

function setRecordStartPending(pending) {
  recordStartPending = pending;
  startRecord.disabled = pending;
  topStart.disabled = pending;
}

async function startRecording() {
  if (recordStartPending) {
    showToast("录制器正在启动，请稍候");
    return;
  }
  const cleaned = cleanDouyinUrl(roomInput.value);
  if (!cleaned) {
    appendLog("直播间为空，请先输入链接。");
    showToast("请输入直播间链接");
    return;
  }
  setRecordStartPending(true);
  recordState.textContent = "正在启动";
  recordDesc.textContent = "正在检查录制器进程和启动日志";
  setProgress(20, "启动录制器");
  try {
    const ok = await runAction(
      "start_record",
      { roomUrl: cleaned },
      { mockLog: "powershell -ExecutionPolicy Bypass -File G:\\LiveAutoClipper\\scripts\\start_record.ps1", toast: "录制器正在启动" }
    );
    if (!ok) {
      recordState.textContent = "启动失败";
      recordDesc.textContent = "请查看任务日志中的错误详情";
      setProgress(0, "启动失败");
      setRecordStartPending(false);
      return;
    }
    markRoomSaved(cleaned);
  } catch (error) {
    setRecordStartPending(false);
    recordState.textContent = "启动失败";
    recordDesc.textContent = "无法提交录制任务，请查看任务日志";
    setProgress(0, "启动失败");
    appendLog(`启动错误：${error}`);
    showToast("录制任务提交失败");
  }
}

async function stopRecording() {
  await runAction(
    "stop_record",
    {},
    { mockLog: "powershell -ExecutionPolicy Bypass -File G:\\LiveAutoClipper\\scripts\\stop_record.ps1", toast: "录制已停止" }
  );
  statusCard.classList.remove("is-recording");
  recordState.textContent = "已停止";
  recordDesc.textContent = "录制进程已停止，可进入转写";
  setProgress(60, "录制已停止");
}

async function startPolling() {
  clearInterval(pollTimer);
  pollTimer = setInterval(async () => {
    if (!hasBackend()) return;
    const status = await window.pywebview.api.get_status();
    status.logs.forEach(appendLog);
    if (!status.running) {
      clearInterval(pollTimer);
      if (status.action === "start_record") setRecordStartPending(false);
      if (status.lastExitCode === 0) {
        finishAction(status.action, status.lastExitCode);
        showToast("任务完成");
      } else if (status.lastExitCode !== null) {
        if (status.action === "start_record") {
          statusCard.classList.remove("is-recording");
          recordState.textContent = "启动失败";
          recordDesc.textContent = "录制器未能持续运行，请查看下方日志";
          setProgress(0, "录制启动失败");
          if (status.lastError) appendLog(`启动错误：\n${status.lastError}`);
        }
        showToast(`任务失败：${status.lastExitCode}`);
      }
    }
  }, 700);
}

saveRoom?.addEventListener("click", saveRoomUrl);
startRecord?.addEventListener("click", startRecording);
topStart?.addEventListener("click", startRecording);
stopRecord?.addEventListener("click", stopRecording);

fullTranscribe?.addEventListener("click", async () => {
  transcriptState.textContent = "转写中";
  transcriptDesc.textContent = "正在识别最新录制视频";
  setProgress(72, "完整转写中");
  await runAction("transcribe_latest", {}, { mockLog: "执行完整转写", toast: "完整转写已加入任务" });
});

partTranscribe?.addEventListener("click", async () => {
  transcriptState.textContent = "分段转写中";
  transcriptDesc.textContent = "正在逐段处理录制文件";
  setProgress(72, "分段转写中");
  await runAction("transcribe_latest_parts", {}, { mockLog: "执行分段转写", toast: "分段转写已加入任务" });
});

mergeBtn?.addEventListener("click", async () => {
  transcriptState.textContent = "合并转写中";
  transcriptDesc.textContent = "正在生成 latest_timed_text.md";
  setProgress(82, "合并转写中");
  const ok = await runAction(
    "merge_transcribe",
    { date: mergeDate.value, keyword: mergeKeyword.value },
    { mockLog: "执行合并并转写", toast: "合并转写已加入任务" }
  );
  if (!ok) return;
});

clipBtn?.addEventListener("click", async () => {
  if (!clipVideoSelect.value) {
    showToast("请先选择要剪辑的视频");
    scrollToPanel("#clip-panel");
    return;
  }
  const selected = await setClipVideo(clipVideoSelect.value);
  if (!selected) return;
  const ok = await runAction(
    "cut_clip",
    { start: clipStart.value, end: clipEnd.value, video: clipVideoSelect.value },
    { mockLog: "执行剪辑导出", toast: "片段已导出" }
  );
  if (ok) setProgress(92, "剪辑处理中");
});

clipVideoSelect?.addEventListener("change", async () => {
  if (clipVideoSelect.value) await setClipVideo(clipVideoSelect.value);
});

refreshClipVideos?.addEventListener("click", loadRecordings);

burnSubtitlesButton?.addEventListener("click", async () => {
  const video = subtitleVideoSelect?.value || "";
  if (!video) {
    showToast("请先选择已完成转写的视频");
    scrollToPanel("#subtitle-panel");
    return;
  }
  const selectedFile = recordingFiles.find((file) => file.path === video);
  if (selectedFile && !selectedFile.hasTranscript) {
    showToast("这个视频还没有时间轴文稿，请先转写");
    return;
  }
  currentSubtitleVideo = video;
  const ok = await runAction(
    "burn_subtitles",
    {
      video,
      fontSize: Number(subtitleFontSize?.value || 26),
      position: subtitlePosition?.value || "bottom",
      color: subtitleColor?.value || "white",
    },
    { mockLog: "执行字幕烧录", toast: "字幕视频已导出" }
  );
  if (ok) setProgress(88, "字幕烧录中");
});

subtitleVideoSelect?.addEventListener("change", () => {
  currentSubtitleVideo = subtitleVideoSelect.value;
});

refreshSubtitleVideos?.addEventListener("click", loadRecordings);

folderButtons.forEach((button) => {
  button.addEventListener("click", async () => {
    if (button.classList.contains("nav-item")) return;
    const folder = button.dataset.folder;
    if (hasBackend()) {
      const result = await window.pywebview.api.open_folder(folder);
      showToast(result.ok ? "目录已打开" : result.message);
    } else {
      showToast(`打开目录：${folder}`);
    }
  });
});

async function loadStreamers() {
  if (!hasBackend()) {
    renderStreamers([]);
    return;
  }
  const state = await window.pywebview.api.get_initial_state();
  renderStreamers(state.streamers || []);
}

async function loadRecordings() {
  if (!hasBackend()) {
    setEmpty(recordingsList, "静态预览模式无法读取本机录制文件。");
    return;
  }
  const result = await window.pywebview.api.list_recordings();
  renderRecordings(result.files || []);
  if (!currentTranscriptVideo) {
    const firstWithTranscript = (result.files || []).find((file) => file.hasTranscript);
    if (firstWithTranscript) currentTranscriptVideo = firstWithTranscript.path;
    renderTranscriptVideoOptions(result.files || []);
  }
  showToast("录制文件已刷新");
}

async function loadTranscript() {
  if (!hasBackend()) {
    setEmpty(transcriptList, "静态预览模式无法读取本机文稿。");
    return;
  }
  const selectedVideo = transcriptVideoSelect?.value || currentTranscriptVideo || "";
  if (!selectedVideo) {
    setEmpty(transcriptList, "请先在上方选择文稿对应的视频。");
    await loadAiSummary("");
    showToast("请选择文稿视频");
    return;
  }
  currentTranscriptVideo = selectedVideo;
  const result = await window.pywebview.api.get_transcript(selectedVideo);
  renderTranscript(result.segments || [], result.source || "");
  await loadAiSummary(selectedVideo);
  appendLog(result.message);
  showToast(result.message);
}

saveStreamer?.addEventListener("click", async () => {
  const name = streamerName.value.trim();
  const url = streamerUrl.value.trim() || roomInput.value.trim();
  if (!hasBackend()) {
    showToast("静态预览模式无法保存主播");
    return;
  }
  const result = await window.pywebview.api.save_streamer(name, url);
  showToast(result.message);
  if (result.ok) {
    renderStreamers(result.streamers || []);
    streamerName.value = "";
    streamerUrl.value = "";
  }
});

streamerList?.addEventListener("click", async (event) => {
  const useButton = event.target.closest("[data-use-streamer]");
  const deleteButton = event.target.closest("[data-delete-streamer]");
  if (useButton) {
    const url = useButton.dataset.useStreamer;
    roomInput.value = url;
    markRoomSaved(url);
    showToast("已套用主播直播间");
  }
  if (deleteButton && hasBackend()) {
    const result = await window.pywebview.api.delete_streamer(deleteButton.dataset.deleteStreamer);
    showToast(result.message);
    renderStreamers(result.streamers || []);
  }
});

recordingsList?.addEventListener("click", async (event) => {
  const button = event.target.closest("[data-select-video]");
  if (!button || !hasBackend()) return;
  const result = await window.pywebview.api.select_video(button.dataset.selectVideo);
  appendLog(result.message);
  showToast(result.message);
  if (result.ok) {
    currentClipVideo = button.dataset.selectVideo;
    currentTranscriptVideo = button.dataset.selectVideo;
    currentSubtitleVideo = button.dataset.selectVideo;
    renderClipVideoOptions(recordingFiles);
    renderTranscriptVideoOptions(recordingFiles);
    renderSubtitleVideoOptions(recordingFiles);
    scrollToPanel("#clip-panel");
  }
});

transcriptList?.addEventListener("change", updateSelectedSegmentInfo);
refreshRecordings?.addEventListener("click", loadRecordings);
refreshTranscript?.addEventListener("click", loadTranscript);
transcriptVideoSelect?.addEventListener("change", async () => {
  await setTranscriptVideo(transcriptVideoSelect.value);
});
useSelectedSegments?.addEventListener("click", useSelectedTimeRange);
clearSegments?.addEventListener("click", () => {
  document.querySelectorAll("[data-segment-index]:checked").forEach((item) => {
    item.checked = false;
  });
  updateSelectedSegmentInfo();
});

saveAiSettingsButton?.addEventListener("click", () => saveAiSettings(false));
clearAiKeyButton?.addEventListener("click", () => saveAiSettings(true));
testAiConnectionButton?.addEventListener("click", testAiConnection);
startAiSummaryButton?.addEventListener("click", () => startAiSummary());
retryFailedAiButton?.addEventListener("click", () => startAiSummary());
aiChunkList?.addEventListener("click", (event) => {
  const button = event.target.closest("[data-retry-ai-chunk]");
  if (!button) return;
  startAiSummary(Number(button.dataset.retryAiChunk));
});
aiSummaryResult?.addEventListener("click", async (event) => {
  const button = event.target.closest("[data-ai-clip-start]");
  if (!button) return;
  const videoPath = transcriptVideoSelect?.value || currentTranscriptVideo;
  if (videoPath) {
    await setClipVideo(videoPath);
    if (clipVideoSelect) clipVideoSelect.value = videoPath;
  }
  clipStart.value = button.dataset.aiClipStart;
  clipEnd.value = button.dataset.aiClipEnd;
  scrollToPanel("#clip-panel");
  showToast("已填入 AI 建议的剪辑时间");
});

saveRecordSettings?.addEventListener("click", async () => {
  const settings = {
    quality: settingQuality.value,
    format: settingFormat.value,
    segmentSeconds: settingSegment.value,
    threads: settingThreads.value,
  };
  if (!hasBackend()) {
    showToast("静态预览模式无法保存设置");
    return;
  }
  const result = await window.pywebview.api.save_record_settings(settings);
  showToast(result.message);
  appendLog(result.message);
  if (result.ok) applyRecordSettings(result.settings);
});

credentialField?.addEventListener("change", updateCredentialHint);
saveDouyinCookieButton?.addEventListener("click", saveDouyinCookie);
douyinCookieValue?.addEventListener("keydown", (event) => {
  if (event.key === "Enter") saveDouyinCookie();
});
importDouyinCookieButton?.addEventListener("click", () => douyinCookieFile?.click());
douyinCookieFile?.addEventListener("change", () => importDouyinCookieFile(douyinCookieFile.files?.[0]));
saveCredentialButton?.addEventListener("click", () => saveCredential(false));
clearCredentialButton?.addEventListener("click", () => saveCredential(true));
openRecorderConfig?.addEventListener("click", async () => {
  if (!hasBackend()) {
    showToast("静态预览模式无法打开配置");
    return;
  }
  const result = await window.pywebview.api.open_recorder_config();
  showToast(result.message);
  appendLog(result.message);
});

navButtons.forEach((button) => {
  button.addEventListener("click", async () => {
    setActiveNav(button);
    const nav = button.dataset.nav;
    if (nav === "dashboard") {
      window.scrollTo({ top: 0, behavior: "smooth" });
      showToast("已回到控制台");
      return;
    }
    if (nav === "streamers") {
      await loadStreamers();
      scrollToPanel("#streamer-panel");
      showToast("已定位到主播管理");
      return;
    }
    if (nav === "credentials") {
      if (hasBackend()) {
        const state = await window.pywebview.api.get_initial_state();
        renderCredentialFields(state.credentialFields || []);
      }
      scrollToPanel("#credential-panel");
      showToast("已定位到凭据配置");
      return;
    }
    if (nav === "environment") {
      if (hasBackend()) {
        const state = await window.pywebview.api.get_initial_state();
        openEnvironmentDialog(state.environment || {});
      }
      return;
    }
    if (nav === "records" || nav === "transcripts") {
      if (nav === "records") {
        await loadRecordings();
        scrollToPanel("#records-panel");
      } else {
        await loadTranscript();
        scrollToPanel("#transcript-panel");
      }
      return;
    }
    if (nav === "clips") {
      scrollToPanel("#clip-panel");
      showToast("已定位到剪辑区域");
      return;
    }
    if (nav === "license") {
      if (hasBackend()) {
        const state = await window.pywebview.api.get_initial_state();
        if (state.activated) {
          showToast("当前设备已激活");
          appendLog("授权状态：已激活。");
        } else {
          appendLog("授权状态：未激活，已打开密钥输入入口。");
          const activated = await openLicenseDialog();
          if (activated) {
            const nextState = await window.pywebview.api.get_initial_state();
            await initializeAppState(nextState);
          }
        }
      } else {
        showToast("授权状态：静态预览模式");
      }
      return;
    }
  });
});

refreshBtn?.addEventListener("click", async () => {
  if (hasBackend()) {
    const state = await window.pywebview.api.get_initial_state();
    applyRoot(state.root);
    if (state.roomUrl) markRoomSaved(state.roomUrl);
    applyRecordSettings(state.recordSettings || {});
    applyAiSettings(state.aiSettings || {});
    renderCredentialFields(state.credentialFields || []);
    renderEnvironmentComponents(state.environment || {});
    appendLog(`刷新状态：${state.running ? "任务运行中" : "就绪"}`);
  } else {
    appendLog("刷新本机服务状态：就绪。");
  }
  showToast("状态已刷新");
});

clearLog?.addEventListener("click", () => {
  logOutput.textContent = `> 等待操作\n系统状态：就绪\n程序目录：${currentRoot || "自动识别"}`;
  showToast("日志已清空");
});

licenseActivateBtn?.addEventListener("click", activateFromDialog);
licenseCancelBtn?.addEventListener("click", () => closeLicenseDialog(false));
licenseKeyInput?.addEventListener("keydown", (event) => {
  if (event.key === "Enter") activateFromDialog();
});

environmentRetry?.addEventListener("click", async () => {
  if (!hasBackend()) return;
  const state = await window.pywebview.api.get_initial_state();
  if (state.environment?.ready) {
    environmentModal.classList.add("hidden");
    return;
  }
  await startEnvironmentInstall();
});

environmentLater?.addEventListener("click", () => {
  environmentModal.classList.add("hidden");
  showToast("录制、转写和剪辑前仍需完成环境安装");
});

window.addEventListener("pywebviewready", async () => {
  let state = await window.pywebview.api.get_initial_state();
  if (!state.activated) {
    const activated = await openLicenseDialog();
    if (!activated) {
      appendLog("未输入授权密钥。");
      return;
    }
    state = await window.pywebview.api.get_initial_state();
  }
  await initializeAppState(state);
});
