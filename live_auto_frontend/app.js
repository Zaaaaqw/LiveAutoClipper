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
const progressFill = document.querySelector("#progress-fill");
const progressLabel = document.querySelector("#progress-label");
const progressPercent = document.querySelector("#progress-percent");
const pipelineBadge = document.querySelector("#pipeline-badge");
const steps = [...document.querySelectorAll(".step")];

let toastTimer;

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

function setProgress(percent, label) {
  progressFill.style.width = `${percent}%`;
  progressPercent.textContent = `${percent}%`;
  progressLabel.textContent = label;
  pipelineBadge.textContent = percent === 100 ? "完成" : percent > 0 ? "运行中" : "待命";
  steps.forEach((step, index) => {
    step.classList.toggle("active", index <= Math.floor(percent / 25));
  });
}

function cleanDouyinUrl(url) {
  try {
    const parsed = new URL(url.trim());
    if (parsed.hostname.endsWith("douyin.com")) {
      const roomId = parsed.pathname.split("/").filter(Boolean)[0];
      return roomId ? `${parsed.protocol}//${parsed.hostname}/${roomId}` : url.trim();
    }
  } catch {
    return url.trim();
  }
  return url.trim();
}

function saveRoomUrl() {
  const cleaned = cleanDouyinUrl(roomInput.value);
  if (!cleaned) {
    appendLog("直播间为空，请先输入链接。");
    showToast("请输入直播间链接");
    return "";
  }
  roomInput.value = cleaned;
  currentRoom.textContent = cleaned.replace("https://live.douyin.com/", "抖音 / ");
  roomBadge.textContent = "已保存";
  roomBadge.className = "badge green";
  setProgress(25, "直播间已导入");
  appendLog(`已导入直播间：${cleaned}`);
  showToast("直播间已导入");
  return cleaned;
}

function startRecording() {
  const cleaned = saveRoomUrl();
  if (!cleaned) return;
  statusCard.classList.add("is-recording");
  recordState.textContent = "录制中";
  recordDesc.textContent = "正在写入 records 目录";
  setProgress(50, "正在录制");
  appendLog("准备启动录制任务。");
  appendLog("powershell -ExecutionPolicy Bypass -File G:\\LiveAutoClipper\\scripts\\start_record.ps1");
  showToast("录制任务已启动");
}

saveRoom?.addEventListener("click", saveRoomUrl);
startRecord?.addEventListener("click", startRecording);
topStart?.addEventListener("click", startRecording);

stopRecord?.addEventListener("click", () => {
  statusCard.classList.remove("is-recording");
  recordState.textContent = "已停止";
  recordDesc.textContent = "录制进程已停止，可进入转写";
  setProgress(60, "录制已停止");
  appendLog("准备停止录制任务。");
  appendLog("powershell -ExecutionPolicy Bypass -File G:\\LiveAutoClipper\\scripts\\stop_record.ps1");
  showToast("录制已停止");
});

fullTranscribe?.addEventListener("click", () => {
  transcriptState.textContent = "转写中";
  transcriptDesc.textContent = "正在识别最新录制视频";
  setProgress(72, "完整转写中");
  appendLog("powershell -ExecutionPolicy Bypass -File G:\\LiveAutoClipper\\scripts\\transcribe_latest.ps1");
  showToast("完整转写已加入任务");
});

partTranscribe?.addEventListener("click", () => {
  transcriptState.textContent = "分段转写中";
  transcriptDesc.textContent = "正在逐段处理录制文件";
  setProgress(72, "分段转写中");
  appendLog("powershell -ExecutionPolicy Bypass -File G:\\LiveAutoClipper\\scripts\\transcribe_latest_parts.ps1");
  showToast("分段转写已加入任务");
});

mergeBtn?.addEventListener("click", () => {
  transcriptState.textContent = "合并转写中";
  transcriptDesc.textContent = "正在生成 latest_timed_text.md";
  setProgress(82, "合并转写中");
  appendLog("开始合并当前日期的直播分段。");
  appendLog("powershell -ExecutionPolicy Bypass -File G:\\LiveAutoClipper\\scripts\\merge_transcribe_by_date.ps1");
  showToast("合并转写已加入任务");
  setTimeout(() => {
    transcriptState.textContent = "已生成";
    transcriptDesc.textContent = "latest_timed_text.md 已更新";
    setProgress(90, "文稿已生成");
    appendLog("转写文稿已更新：G:\\LiveAutoClipper\\transcripts\\latest_timed_text.md");
  }, 900);
});

clipBtn?.addEventListener("click", () => {
  setProgress(100, "剪辑完成");
  appendLog("剪辑片段已导出：G:\\LiveAutoClipper\\clips\\clip_demo.mp4");
  showToast("片段已导出");
});

refreshBtn?.addEventListener("click", () => {
  appendLog("刷新本机服务状态：就绪。");
  showToast("状态已刷新");
});

clearLog?.addEventListener("click", () => {
  logOutput.textContent = "> 等待操作\n系统状态：就绪\n程序目录：G:\\LiveAutoClipper";
  showToast("日志已清空");
});
