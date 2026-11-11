import os
import queue
import csv
import json
import logging
import re
import subprocess
import sys
import threading
import traceback
import ctypes
import urllib.error
import urllib.request
from collections import deque
from logging.handlers import RotatingFileHandler
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import webview

from ai_summary import (
    DEFAULT_BASE_URL,
    DEFAULT_CHUNK_CHARS,
    DEFAULT_MODEL,
    OpenAICompatibleClient,
    SummaryEngine,
    atomic_write_json,
    transcript_signature,
)
from credential_store import CredentialStore
from license_core import has_activation, save_activation, validate_license_key


APP_TITLE = "直播录制切片助手"
APP_VERSION = "2.4.0"
# 微软官方 WebView2 运行时安装器（Evergreen Bootstrapper）下载地址
WEBVIEW2_DOWNLOAD_URL = "https://go.microsoft.com/fwlink/p/?LinkId=2124703"
# 发布新版本时，把包含 {"version": "...", "url": "...", "notes": "..."} 的 JSON
# 清单放到任意可公网访问的静态地址（OSS/CDN/GitHub 等），并把地址填到这里。
# 留空表示跳过在线更新检查。
UPDATE_MANIFEST_URL = ""
DEFAULT_ROOT = r"G:\LiveAutoClipper"
BASE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
WEB_DIR = BASE_DIR / "web"
CREDENTIAL_FIELD_PATTERN = re.compile(
    r"cookie|token|account|password|passwd|username|authorization|账号|密码|授权码",
    re.IGNORECASE,
)
AI_API_KEY_FIELD = "__ai_api_key__"
SETUP_VERSION = "4"


def resolve_app_root():
    override = os.environ.get("LIVE_AUTO_ROOT", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    default = Path(DEFAULT_ROOT)
    return default if default.exists() else Path(__file__).resolve().parent


def local_data_dir():
    return Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "LiveAutoClipper"


LOGGER = logging.getLogger("live_auto_clipper")
LOGGER.addHandler(logging.NullHandler())


def setup_file_logging():
    """把运行日志写入本机滚动文件，便于用户报障时收集。"""
    if any(isinstance(handler, RotatingFileHandler) for handler in LOGGER.handlers):
        return
    LOGGER.setLevel(logging.INFO)
    try:
        log_dir = local_data_dir() / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        handler = RotatingFileHandler(
            log_dir / "app.log",
            maxBytes=1024 * 1024,
            backupCount=3,
            encoding="utf-8",
        )
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        LOGGER.addHandler(handler)
        LOGGER.info("---- %s v%s 启动 ----", APP_TITLE, APP_VERSION)
    except OSError:
        pass


def webview2_available():
    """检测 Microsoft Edge WebView2 运行时是否已安装。

    缺失时 pywebview 会静默降级到 IE 内核（MSHTML），界面完全无法使用，
    所以必须在启动前检测并给出明确指引。
    """
    if os.name != "nt":
        return True
    import winreg

    client_key = r"\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
    locations = [
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node" + client_key),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE" + client_key),
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE" + client_key),
    ]
    for root, path in locations:
        try:
            with winreg.OpenKey(root, path) as key:
                version, _ = winreg.QueryValueEx(key, "pv")
                if version and version != "0.0.0.0":
                    return True
        except OSError:
            continue
    return False


def parse_version(text):
    parts = [int(piece) for piece in re.findall(r"\d+", str(text or ""))]
    return tuple(parts) if parts else (0,)


def decode_console_line(raw):
    """PowerShell 5.1 的重定向输出可能是 UTF-8 或 GBK，按序尝试解码避免乱码。"""
    if isinstance(raw, str):
        return raw
    for encoding in ("utf-8", "gbk"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


class LiveAutoApi:
    def __init__(self):
        self.root = resolve_app_root()
        self.log_queue = queue.Queue()
        self.current_process = None
        self.current_action = ""
        self.task_running = False
        self.task_id = 0
        self.last_exit_code = None
        self.last_error = ""
        self.task_log_tail = deque(maxlen=20)
        self.setup_progress = 0
        self.setup_label = "等待安装"
        self.credential_store = CredentialStore()
        self.credentials_materialized = False
        self.update_info = {
            "checked": False,
            "available": False,
            "latest": "",
            "url": "",
            "notes": "",
        }
        self.ai_thread = None
        self.ai_runtime = {
            "running": False,
            "video": "",
            "status": "idle",
            "message": "等待 AI 总结",
            "totalChunks": 0,
            "completedChunks": 0,
            "failedChunks": 0,
        }

    def get_initial_state(self):
        return {
            "activated": has_activation(),
            "version": APP_VERSION,
            "root": str(self.root),
            "roomUrl": self.read_room_url(),
            "running": self.is_running(),
            "lastExitCode": self.last_exit_code,
            "streamers": self.list_streamers(),
            "recordSettings": self.get_record_settings(),
            "credentialFields": self.get_credential_fields(),
            "environment": self.get_environment_status(),
            "aiSettings": self.get_ai_settings(),
        }

    def activate(self, key):
        ok, message = validate_license_key((key or "").strip())
        if ok:
            save_activation(key.strip())
        return {"ok": ok, "message": message}

    def start_update_check(self):
        if not UPDATE_MANIFEST_URL:
            self.update_info = {**self.update_info, "checked": True}
            return
        threading.Thread(target=self._update_check_worker, daemon=True).start()

    def _update_check_worker(self):
        try:
            request = urllib.request.Request(
                UPDATE_MANIFEST_URL,
                headers={"User-Agent": f"LiveAutoClipper/{APP_VERSION}"},
            )
            with urllib.request.urlopen(request, timeout=10) as response:
                data = json.loads(response.read().decode("utf-8"))
            latest = str(data.get("version") or "").strip()
            available = bool(latest) and parse_version(latest) > parse_version(APP_VERSION)
            self.update_info = {
                "checked": True,
                "available": available,
                "latest": latest,
                "url": str(data.get("url") or "").strip(),
                "notes": str(data.get("notes") or "").strip(),
            }
            if available:
                self.push_log(f"发现新版本 {latest}（当前 {APP_VERSION}），请前往下载页更新。")
        except Exception as exc:
            LOGGER.info("更新检查失败：%s", exc)
            self.update_info = {**self.update_info, "checked": True}

    def get_update_info(self):
        return {"ok": True, "version": APP_VERSION, **self.update_info}

    def read_room_url(self):
        config = self.url_config_path()
        if not config.exists():
            return ""
        return config.read_text(encoding="utf-8", errors="ignore").strip()

    def save_room_url(self, url):
        cleaned = self.normalize_room_url(url or "")
        if not cleaned:
            return {"ok": False, "message": "直播间链接为空。"}
        if not (cleaned.startswith("http://") or cleaned.startswith("https://")):
            return {"ok": False, "message": "直播间链接需要以 http:// 或 https:// 开头。"}

        config = self.url_config_path()
        config.parent.mkdir(parents=True, exist_ok=True)
        config.write_text(cleaned + "\n", encoding="utf-8")
        self.push_log(f"已导入直播间：{cleaned}")
        self.push_log(f"写入配置：{config}")
        return {"ok": True, "url": cleaned, "message": "直播间已导入。"}

    def run_action(self, action, payload=None):
        payload = payload or {}
        scripts = {
            "setup_environment": ("setup_environment.ps1", []),
            "start_record": ("start_record.ps1", []),
            "stop_record": ("stop_record.ps1", []),
            "transcribe_latest": ("transcribe_latest.ps1", []),
            "transcribe_latest_parts": ("transcribe_latest_parts.ps1", []),
            "merge_transcribe": (
                "merge_transcribe_by_date.ps1",
                self.merge_args(payload),
            ),
            "cut_clip": (
                "cut_clip.ps1",
                ["-Start", payload.get("start", "00:00:00"), "-End", payload.get("end", "00:01:00")],
            ),
            "burn_subtitles": ("burn_subtitles.ps1", []),
        }
        if action not in scripts:
            return {"ok": False, "message": f"未知操作：{action}"}
        if self.is_running():
            return {"ok": False, "message": "已有任务正在运行，请等待结束。"}
        if action != "setup_environment" and not self.get_environment_status()["ready"]:
            return {"ok": False, "message": "运行环境尚未安装，请先完成环境初始化。"}

        script_name, args = scripts[action]
        script = self.scripts_dir() / script_name
        if not script.exists():
            return {"ok": False, "message": f"找不到脚本：{script}"}

        if action == "start_record":
            room = self.save_room_url(payload.get("roomUrl", ""))
            if not room["ok"]:
                return room
            prepared = self.materialize_secure_credentials()
            if not prepared["ok"]:
                return prepared
        if action == "cut_clip" and payload.get("video"):
            selected = self.select_video(payload.get("video"))
            if not selected["ok"]:
                return selected
        if action == "burn_subtitles":
            prepared = self.prepare_subtitle_export(payload)
            if not prepared["ok"]:
                return prepared
            args = prepared["args"]

        command = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script), *args]
        self.current_action = action
        self.task_id += 1
        task_id = self.task_id
        self.task_running = True
        self.last_exit_code = None
        self.last_error = ""
        self.task_log_tail.clear()
        if action == "setup_environment":
            self.setup_progress = 0
            self.setup_label = "正在启动环境安装"
        self.push_log("> " + " ".join(command))
        thread = threading.Thread(target=self.worker, args=(command, action), daemon=True)
        try:
            thread.start()
        except Exception:
            self.task_running = False
            raise
        return {"ok": True, "message": "任务已启动。", "action": action, "taskId": task_id}

    def get_status(self):
        logs = []
        while True:
            try:
                logs.append(self.log_queue.get_nowait())
            except queue.Empty:
                break
        return {
            "running": self.is_running(),
            "action": self.current_action,
            "taskId": self.task_id,
            "logs": logs,
            "lastExitCode": self.last_exit_code,
            "lastError": self.last_error,
            "setupProgress": self.setup_progress,
            "setupLabel": self.setup_label,
            "environment": self.get_environment_status(),
        }

    def open_folder(self, name):
        allowed = {
            "root": self.root,
            "records": self.root / "records",
            "transcripts": self.root / "transcripts",
            "merged": self.root / "merged",
            "clips": self.root / "clips",
            "subtitled": self.root / "subtitled",
        }
        path = allowed.get(name)
        if not path:
            return {"ok": False, "message": "未知目录。"}
        path.mkdir(parents=True, exist_ok=True)
        os.startfile(path)
        return {"ok": True, "path": str(path)}

    def open_recorder_config(self):
        path = self.recorder_config_path()
        if not path.exists():
            return {"ok": False, "message": f"找不到配置文件：{path}"}
        os.startfile(path)
        return {
            "ok": True,
            "message": "已打开录制器配置文件。敏感凭据由 Windows 加密保存，不会长期显示在此文件中。",
            "path": str(path),
        }

    def list_recordings(self):
        records = self.root / "records"
        merged = self.root / "merged"
        files = []
        for base in (records, merged):
            if not base.exists():
                continue
            for path in base.rglob("*"):
                if path.suffix.lower() not in {".mp4", ".ts", ".flv", ".mkv"} or not path.is_file():
                    continue
                stat = path.stat()
                transcript = self.find_transcript_source(path)
                files.append({
                    "path": str(path),
                    "name": path.name,
                    "streamer": path.parent.name,
                    "size": stat.st_size,
                    "sizeText": self.format_size(stat.st_size),
                    "modified": stat.st_mtime,
                    "modifiedText": self.format_time(stat.st_mtime),
                    "hasTranscript": transcript is not None,
                    "transcriptPath": str(transcript["dir"]) if transcript else "",
                })
        files.sort(key=lambda item: item["modified"], reverse=True)
        return {"ok": True, "files": files[:200]}

    def select_video(self, path):
        valid, result = self.validate_video_path(path)
        if not valid:
            return result
        video = result
        (self.root / "latest_video.txt").write_text(str(video), encoding="utf-8-sig")
        self.push_log(f"已选择当前视频：{video}")
        return {"ok": True, "message": "已设为当前视频。", "path": str(video)}

    def validate_video_path(self, path):
        video = Path(path)
        if not video.exists() or video.suffix.lower() not in {".mp4", ".ts", ".flv", ".mkv"}:
            return False, {"ok": False, "message": "视频文件不存在。"}
        allowed = [self.root / "records", self.root / "merged", self.root / "clips", self.root / "subtitled"]
        try:
            resolved = video.resolve()
            if not any(resolved.is_relative_to(base.resolve()) for base in allowed):
                return False, {"ok": False, "message": "只能选择程序目录内的视频。"}
        except Exception:
            return False, {"ok": False, "message": "视频路径校验失败。"}
        return True, video

    def get_transcript(self, video_path=""):
        transcripts = self.root / "transcripts"
        source = None
        video_path = (video_path or "").strip()
        if video_path:
            valid, result = self.validate_video_path(video_path)
            if not valid:
                return result
            source = self.find_transcript_source(result)
            if source is None:
                return {
                    "ok": True,
                    "segments": [],
                    "raw": "",
                    "source": "",
                    "video": str(result),
                    "message": "这个视频还没有绑定文稿，请先对它转写或合并转写。",
                }
            self.select_video(str(result))
        else:
            source = self.transcript_source_from_dir(transcripts)

        if source is None:
            return {
                "ok": True,
                "segments": [],
                "raw": "",
                "source": "",
                "video": video_path,
                "message": "还没有可预览的文稿。",
            }

        csv_path = source["csv"]
        md_path = source["dir"] / "latest_timed_text.md"
        txt_path = source["dir"] / "latest_text.txt"
        segments = self.read_transcript_segments(source)
        raw = ""
        for path in (md_path, txt_path):
            if path.exists():
                raw = path.read_text(encoding="utf-8", errors="ignore")
                break
        return {
            "ok": True,
            "segments": segments[:1000],
            "raw": raw[:120000],
            "source": str(source["dir"]),
            "video": video_path,
            "message": f"文稿已加载：{source['dir'].name}" if segments or raw else "还没有可预览的文稿。",
        }

    def read_transcript_segments(self, source):
        csv_path = source["csv"] if isinstance(source, dict) else Path(source)
        segments = []
        if not csv_path.exists():
            return segments
        with csv_path.open("r", encoding="utf-8-sig", errors="ignore", newline="") as handle:
            reader = csv.DictReader(handle)
            for row in reader:
                text = (row.get("text") or "").strip()
                start = self.normalize_time(row.get("start") or "")
                end = self.normalize_time(row.get("end") or "")
                if text and start and end:
                    segments.append({
                        "index": len(segments) + 1,
                        "start": start,
                        "end": end,
                        "text": text,
                    })
        return segments

    def prepare_subtitle_export(self, payload):
        """Bind a selected video to its timed transcript and prepare FFmpeg arguments."""
        payload = payload or {}
        valid, result = self.validate_video_path(str(payload.get("video") or "").strip())
        if not valid:
            return result
        video = result
        source = self.find_transcript_source(video)
        if source is None:
            return {"ok": False, "message": "这个视频还没有绑定时间轴文稿，请先完成转写。"}
        segments = self.read_transcript_segments(source)
        if not segments:
            return {"ok": False, "message": "绑定文稿中没有有效的时间段，暂时不能生成字幕视频。"}

        try:
            font_size = int(payload.get("fontSize") or 26)
        except (TypeError, ValueError):
            return {"ok": False, "message": "字幕字号必须是数字。"}
        font_size = max(16, min(64, font_size))
        position = str(payload.get("position") or "bottom").strip().lower()
        color = str(payload.get("color") or "white").strip().lower()
        if position not in {"bottom", "top"}:
            return {"ok": False, "message": "字幕位置仅支持顶部或底部。"}
        if color not in {"white", "yellow"}:
            return {"ok": False, "message": "字幕颜色仅支持白色或黄色。"}

        srt_path = source["dir"] / f"{video.stem}_subtitles.srt"
        self.write_srt(segments, srt_path)
        self.select_video(str(video))
        self.push_log(f"已生成字幕时间轴：{srt_path}")
        return {
            "ok": True,
            "srt": str(srt_path),
            "args": [
                "-Video", str(video),
                "-Subtitle", str(srt_path),
                "-FontSize", str(font_size),
                "-Position", position,
                "-Color", color,
            ],
        }

    def write_srt(self, segments, output_path):
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        blocks = []
        for index, segment in enumerate(segments, 1):
            text = re.sub(r"[\r\n]+", " ", str(segment.get("text") or "")).strip()
            if not text:
                continue
            start = self.srt_timestamp(segment.get("start"))
            end = self.srt_timestamp(segment.get("end"))
            if not start or not end:
                continue
            blocks.append(f"{len(blocks) + 1}\n{start} --> {end}\n{text}")
        if not blocks:
            raise ValueError("文稿中没有可写入的字幕段。")
        output_path.write_text("\n\n".join(blocks) + "\n", encoding="utf-8")
        return output_path

    def srt_timestamp(self, value):
        value = str(value or "").strip().replace(",", ".")
        if not value:
            return ""
        try:
            parts = value.split(":")
            if len(parts) == 3:
                total_seconds = float(parts[0]) * 3600 + float(parts[1]) * 60 + float(parts[2])
            elif len(parts) == 2:
                total_seconds = float(parts[0]) * 60 + float(parts[1])
            else:
                total_seconds = float(value)
            total_ms = max(0, int(round(total_seconds * 1000)))
            hours, remainder = divmod(total_ms, 3_600_000)
            minutes, remainder = divmod(remainder, 60_000)
            seconds, milliseconds = divmod(remainder, 1000)
            return f"{hours:02d}:{minutes:02d}:{seconds:02d},{milliseconds:03d}"
        except ValueError:
            return ""

    def ai_settings_path(self):
        base = Path(os.environ.get("APPDATA", str(Path.home())))
        return base / "LiveAutoClipper" / "ai_settings.json"

    def get_ai_settings(self):
        settings = {
            "base_url": DEFAULT_BASE_URL,
            "model": DEFAULT_MODEL,
            "chunk_chars": DEFAULT_CHUNK_CHARS,
        }
        path = self.ai_settings_path()
        if path.exists():
            try:
                loaded = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    settings.update({key: loaded[key] for key in settings if key in loaded})
            except (OSError, ValueError, json.JSONDecodeError):
                pass
        secure = self.load_secure_credentials()
        return {
            "baseUrl": str(settings["base_url"]),
            "model": str(settings["model"]),
            "chunkChars": int(settings["chunk_chars"]),
            "apiKeyConfigured": bool(secure.get(AI_API_KEY_FIELD)),
        }

    def save_ai_settings(self, settings):
        settings = settings or {}
        base_url = str(settings.get("baseUrl") or "").strip().rstrip("/")
        model = str(settings.get("model") or "").strip()
        if not base_url.startswith(("https://", "http://")):
            return {"ok": False, "message": "AI API 地址必须以 http:// 或 https:// 开头。"}
        if not model:
            return {"ok": False, "message": "AI 模型名称不能为空。"}
        try:
            chunk_chars = int(settings.get("chunkChars") or DEFAULT_CHUNK_CHARS)
        except (TypeError, ValueError):
            return {"ok": False, "message": "分块字符数必须是数字。"}
        chunk_chars = max(3000, min(30000, chunk_chars))
        api_key = str(settings.get("apiKey") or "").strip()
        try:
            if settings.get("clearApiKey"):
                self.credential_store.set(AI_API_KEY_FIELD, "")
            elif api_key:
                self.credential_store.set(AI_API_KEY_FIELD, api_key)
            path = self.ai_settings_path()
            atomic_write_json(path, {
                "base_url": base_url,
                "model": model,
                "chunk_chars": chunk_chars,
            })
        except Exception as exc:
            self.push_log(f"AI 配置保存失败：{type(exc).__name__}")
            return {"ok": False, "message": "AI 配置保存失败。"}
        self.push_log(f"AI 配置已保存：{model}")
        return {"ok": True, "message": "AI 配置已保存，API Key 已由 Windows 加密。", "settings": self.get_ai_settings()}

    def ai_client(self):
        settings = self.get_ai_settings()
        api_key = self.load_secure_credentials().get(AI_API_KEY_FIELD, "")
        if not api_key:
            raise ValueError("请先填写并保存 AI API Key。")
        return OpenAICompatibleClient(settings["baseUrl"], settings["model"], api_key), settings

    def test_ai_connection(self):
        try:
            client, _ = self.ai_client()
            ok, message = client.test()
            return {"ok": ok, "message": message if ok else "AI 接口测试失败。"}
        except Exception as exc:
            return {"ok": False, "message": str(exc)[:1000]}

    def start_ai_summary(self, video_path):
        return self._start_ai_summary(video_path, None)

    def retry_ai_summary_chunk(self, video_path, chunk_index):
        try:
            index = int(chunk_index)
        except (TypeError, ValueError):
            return {"ok": False, "message": "分块编号不正确。"}
        if index < 1:
            return {"ok": False, "message": "分块编号不正确。"}
        return self._start_ai_summary(video_path, index)

    def _start_ai_summary(self, video_path, retry_index):
        if self.ai_thread and self.ai_thread.is_alive():
            return {"ok": False, "message": "已有 AI 总结任务正在运行。"}
        valid, result = self.validate_video_path(video_path)
        if not valid:
            return result
        source = self.find_transcript_source(result)
        if source is None:
            return {"ok": False, "message": "这个视频还没有绑定文稿。"}
        segments = self.read_transcript_segments(source)
        if not segments:
            return {"ok": False, "message": "文稿中没有可总结的时间分段。"}
        try:
            client, settings = self.ai_client()
        except Exception as exc:
            return {"ok": False, "message": str(exc)}
        self.ai_runtime = {
            "running": True,
            "video": str(result),
            "status": "starting",
            "message": "正在准备 AI 总结",
            "totalChunks": 0,
            "completedChunks": 0,
            "failedChunks": 0,
        }
        self.ai_thread = threading.Thread(
            target=self.ai_summary_worker,
            args=(result, source, segments, client, settings, retry_index),
            daemon=True,
        )
        self.ai_thread.start()
        action = f"重试分块 {retry_index}" if retry_index else "AI 总结"
        self.push_log(f"{action}已启动：{result.name}")
        return {"ok": True, "message": f"{action}已启动。"}

    def ai_summary_worker(self, video, source, segments, client, settings, retry_index):
        state_path = source["dir"] / "ai_summary.progress.json"

        def progress(update):
            self.ai_runtime.update(update)
            self.ai_runtime["running"] = True
            self.ai_runtime["video"] = str(video)

        try:
            engine = SummaryEngine(client, self.root, settings["chunkChars"])
            state = engine.run(
                segments,
                source["dir"],
                video,
                {"base_url": settings["baseUrl"], "model": settings["model"]},
                retry_index=retry_index,
                progress=progress,
            )
            self.ai_runtime.update({
                "running": False,
                "status": state.get("status", "completed"),
                "message": state.get("message", "AI 总结任务结束。"),
                "totalChunks": state.get("total_chunks", 0),
                "completedChunks": state.get("completed_chunks", 0),
                "failedChunks": state.get("failed_chunks", 0),
            })
            self.push_log(self.ai_runtime["message"])
        except Exception as exc:
            message = str(exc)[:1000]
            self.ai_runtime.update({"running": False, "status": "failed", "message": message})
            try:
                state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
                state.update({"status": "failed", "message": message})
                atomic_write_json(state_path, state)
            except Exception:
                pass
            self.push_log(f"AI 总结失败：{message}")

    def get_ai_summary_status(self, video_path=""):
        video_path = str(video_path or "").strip()
        runtime = dict(self.ai_runtime)
        if video_path and runtime.get("video") != video_path:
            runtime = {
                "running": False,
                "video": video_path,
                "status": "idle",
                "message": "选择有文稿的视频后开始",
                "totalChunks": 0,
                "completedChunks": 0,
                "failedChunks": 0,
            }
        state = None
        result_data = None
        markdown = ""
        source = None
        if video_path:
            valid, video = self.validate_video_path(video_path)
            if valid:
                source = self.find_transcript_source(video)
        if source:
            state_path = source["dir"] / "ai_summary.progress.json"
            result_path = source["dir"] / "ai_summary.json"
            markdown_path = source["dir"] / "ai_summary.md"
            try:
                if state_path.exists():
                    state = json.loads(state_path.read_text(encoding="utf-8"))
                if result_path.exists():
                    result_data = json.loads(result_path.read_text(encoding="utf-8"))
                if markdown_path.exists():
                    markdown = markdown_path.read_text(encoding="utf-8", errors="ignore")[:200000]
            except (OSError, ValueError, json.JSONDecodeError):
                pass
            current_signature = transcript_signature(self.read_transcript_segments(source))
            if state and state.get("transcript_signature") != current_signature:
                state = None
                result_data = None
                markdown = ""
            elif result_data and result_data.get("transcript_signature") != current_signature:
                result_data = None
                markdown = ""
        if state and not (runtime.get("running") and runtime.get("video") == video_path):
            runtime.update({
                "status": state.get("status", "idle"),
                "message": state.get("message", ""),
                "totalChunks": state.get("total_chunks", 0),
                "completedChunks": state.get("completed_chunks", 0),
                "failedChunks": state.get("failed_chunks", 0),
            })
        return {
            "ok": True,
            "runtime": runtime,
            "chunks": (state or {}).get("chunks", []),
            "result": result_data,
            "markdown": markdown,
            "source": str(source["dir"]) if source else "",
        }

    def find_transcript_source(self, video):
        transcripts = self.root / "transcripts"
        stem = video.stem
        base_stem = re.sub(r"_\d{3}$", "", stem)
        candidates = [
            transcripts / stem,
            transcripts / base_stem / stem,
            transcripts / base_stem,
        ]
        for directory in candidates:
            source = self.transcript_source_from_dir(directory)
            if source:
                return source
        if transcripts.exists():
            for directory in sorted(transcripts.rglob(stem), key=lambda item: item.stat().st_mtime, reverse=True):
                source = self.transcript_source_from_dir(directory)
                if source:
                    return source
        return None

    def transcript_source_from_dir(self, directory):
        if not directory.exists() or not directory.is_dir():
            return None
        csv_path = directory / "latest_segments.csv"
        if not csv_path.exists():
            return None
        return {"dir": directory, "csv": csv_path}

    def list_streamers(self):
        path = self.streamers_path()
        if not path.exists():
            return []
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return []
        return data if isinstance(data, list) else []

    def save_streamer(self, name, url):
        name = (name or "").strip()
        cleaned = self.normalize_room_url(url or "")
        if not name:
            return {"ok": False, "message": "主播名称不能为空。"}
        if not cleaned:
            return {"ok": False, "message": "直播间链接不能为空。"}
        items = [item for item in self.list_streamers() if item.get("name") != name]
        items.insert(0, {"name": name, "url": cleaned})
        self.write_streamers(items[:100])
        return {"ok": True, "message": "主播已保存。", "streamers": items[:100]}

    def delete_streamer(self, name):
        items = [item for item in self.list_streamers() if item.get("name") != name]
        self.write_streamers(items)
        return {"ok": True, "message": "主播已删除。", "streamers": items}

    def get_record_settings(self):
        values = self.read_config_values()
        return {
            "quality": values.get("原画|超清|高清|标清|流畅", "原画"),
            "format": values.get("视频保存格式ts|mkv|flv|mp4|mp3音频|m4a音频", "ts"),
            "segmentSeconds": values.get("视频分段时间(秒)", "1800"),
            "threads": values.get("同一时间访问网络的线程数", "3"),
        }

    def save_record_settings(self, settings):
        quality = (settings.get("quality") or "原画").strip()
        fmt = (settings.get("format") or "ts").strip()
        segment = str(settings.get("segmentSeconds") or "1800").strip()
        threads = str(settings.get("threads") or "3").strip()
        if quality not in {"原画", "超清", "高清", "标清", "流畅"}:
            return {"ok": False, "message": "录制质量不正确。"}
        if fmt not in {"ts", "mkv", "flv", "mp4", "mp3音频", "m4a音频"}:
            return {"ok": False, "message": "视频格式不正确。"}
        try:
            segment_int = int(segment)
            threads_int = int(threads)
        except ValueError:
            return {"ok": False, "message": "分段时间和线程数必须是数字。"}
        if segment_int < 60:
            return {"ok": False, "message": "分段时间建议不少于 60 秒。"}
        if threads_int < 1 or threads_int > 20:
            return {"ok": False, "message": "线程数建议设置为 1-20。"}

        updates = {
            "原画|超清|高清|标清|流畅": quality,
            "视频保存格式ts|mkv|flv|mp4|mp3音频|m4a音频": fmt,
            "视频分段时间(秒)": str(segment_int),
            "同一时间访问网络的线程数": str(threads_int),
        }
        ok, message = self.update_config_values(updates)
        if ok:
            self.push_log(f"录制设置已更新：质量={quality} 格式={fmt} 分段={segment_int}秒 线程={threads_int}")
        return {"ok": ok, "message": message, "settings": self.get_record_settings()}

    def get_credential_fields(self):
        self.ensure_recorder_credential_fields()
        if not self.credentials_materialized:
            self.migrate_plaintext_credentials()
        values = self.read_config_values()
        secure_values = self.load_secure_credentials()
        fields = []
        for name, value in values.items():
            if not CREDENTIAL_FIELD_PATTERN.search(name):
                continue
            lowered = name.lower()
            if "cookie" in lowered:
                category = "Cookie"
            elif "token" in lowered or "authorization" in lowered or "授权码" in name:
                category = "Token"
            elif "password" in lowered or "passwd" in lowered or "密码" in name:
                category = "密码"
            else:
                category = "账号"
            fields.append({
                "name": name,
                "category": category,
                "configured": bool(secure_values.get(name) or value.strip()),
            })
        fields.sort(key=lambda item: (0 if item["name"] == "抖音cookie" else 1, item["category"], item["name"]))
        return fields

    def ensure_recorder_credential_fields(self):
        """Restore required empty keys if a sanitized package removed the values and keys."""
        path = self.recorder_config_path()
        if not path.exists():
            return False
        lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
        existing = {
            line.split("=", 1)[0].strip()
            for line in lines
            if "=" in line and not line.lstrip().startswith(("#", ";"))
        }
        if "抖音cookie" in existing:
            return True

        insert_at = None
        for index, line in enumerate(lines):
            if line.strip().lower() == "[cookie]":
                insert_at = index + 1
                break
        if insert_at is None:
            if lines and lines[-1].strip():
                lines.append("")
            lines.extend(["[Cookie]", "抖音cookie = "])
        else:
            lines.insert(insert_at, "抖音cookie = ")
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        self.push_log("已自动补全抖音 Cookie 配置字段。")
        return True

    def normalize_douyin_cookie(self, content):
        raw = str(content or "").lstrip("\ufeff").strip()
        if not raw:
            return "", "Cookie 内容为空。"

        try:
            parsed = json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            parsed = None
        if isinstance(parsed, dict):
            parsed = parsed.get("cookies") or parsed.get("data") or []
        if isinstance(parsed, list):
            pairs = []
            for item in parsed:
                if not isinstance(item, dict):
                    continue
                domain = str(item.get("domain") or "").lower()
                if domain and "douyin.com" not in domain:
                    continue
                name = str(item.get("name") or "").strip()
                value = str(item.get("value") or "").strip()
                if name:
                    pairs.append(f"{name}={value}")
            if pairs:
                return "; ".join(pairs), ""

        netscape_pairs = []
        for line in raw.splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            parts = stripped.split("\t")
            if len(parts) >= 7 and "douyin.com" in parts[0].lower():
                netscape_pairs.append(f"{parts[5]}={parts[6]}")
        if netscape_pairs:
            return "; ".join(netscape_pairs), ""

        header_match = re.search(r"(?im)^\s*cookie\s*:\s*(.+)$", raw)
        if header_match:
            raw = header_match.group(1).strip()
        elif raw.lower().startswith("cookie:"):
            raw = raw.split(":", 1)[1].strip()

        cookie = " ".join(raw.splitlines()).strip().strip('"').strip("'")
        if "=" not in cookie:
            return "", "没有识别到 name=value 格式的 Cookie。"
        if len(cookie) < 20:
            return "", "Cookie 内容过短，请粘贴浏览器中的完整 Cookie。"
        return cookie, ""

    def save_douyin_cookie(self, value):
        if not self.ensure_recorder_credential_fields():
            return {"ok": False, "message": f"找不到录制器配置：{self.recorder_config_path()}"}
        normalized, error = self.normalize_douyin_cookie(value)
        if error:
            return {"ok": False, "message": error}
        return self.save_credential("抖音cookie", normalized)

    def import_douyin_cookie(self, filename, content):
        normalized, error = self.normalize_douyin_cookie(content)
        if error:
            return {"ok": False, "message": f"{filename or 'Cookie 文件'}：{error}"}
        result = self.save_douyin_cookie(normalized)
        if result.get("ok"):
            pair_count = len([part for part in normalized.split(";") if "=" in part])
            result["message"] = f"已从 {filename or 'Cookie 文件'} 导入 {pair_count} 个 Cookie 项。"
        return result

    def save_credential(self, field, value):
        field = (field or "").strip()
        if not field or not CREDENTIAL_FIELD_PATTERN.search(field):
            return {"ok": False, "message": "请选择有效的凭据字段。"}
        values = self.read_config_values()
        if field not in values:
            return {"ok": False, "message": "配置文件中不存在这个字段。"}
        cleaned = str(value or "").strip()
        try:
            self.credential_store.set(field, cleaned)
        except Exception as exc:
            self.push_log(f"凭据加密失败：{type(exc).__name__}")
            return {"ok": False, "message": "Windows 凭据加密失败，未保存明文。"}
        ok, _ = self.update_config_values({field: ""})
        if not ok:
            return {"ok": False, "message": "凭据已加密，但清理录制器配置失败。"}
        configured = bool(cleaned)
        action = "已保存" if configured else "已清除"
        self.push_log(f"凭据字段{action}：{field}")
        return {
            "ok": True,
            "message": f"{field} {action}并由 Windows 加密保护，重新开始录制后生效。",
            "fields": self.get_credential_fields(),
        }

    def load_secure_credentials(self):
        try:
            return self.credential_store.load()
        except Exception as exc:
            self.push_log(f"加密凭据读取失败：{type(exc).__name__}")
            return {}

    def migrate_plaintext_credentials(self):
        values = self.read_config_values()
        plaintext = {
            name: value
            for name, value in values.items()
            if value and CREDENTIAL_FIELD_PATTERN.search(name)
        }
        if not plaintext:
            return True
        try:
            secure_values = self.credential_store.load()
            secure_values.update(plaintext)
            self.credential_store.save(secure_values)
        except Exception as exc:
            self.push_log(f"旧凭据迁移失败：{type(exc).__name__}")
            return False
        ok, _ = self.update_config_values({name: "" for name in plaintext})
        if ok:
            self.push_log(f"已将 {len(plaintext)} 项旧凭据迁移到 Windows 加密存储。")
        return ok

    def materialize_secure_credentials(self):
        self.ensure_recorder_credential_fields()
        if not self.migrate_plaintext_credentials():
            return {"ok": False, "message": "旧凭据加密迁移失败，已停止启动录制。"}
        secure_values = self.load_secure_credentials()
        config_values = self.read_config_values()
        updates = {
            name: value
            for name, value in secure_values.items()
            if name in config_values and CREDENTIAL_FIELD_PATTERN.search(name)
        }
        if not updates:
            return {"ok": True, "message": "没有需要注入的凭据。"}
        ok, message = self.update_config_values(updates)
        if ok:
            self.credentials_materialized = True
            self.push_log(f"已临时注入 {len(updates)} 项加密凭据供录制器启动。")
            return {"ok": True, "message": "凭据已临时注入。"}
        return {"ok": False, "message": message}

    def clear_plaintext_credentials(self):
        values = self.read_config_values()
        updates = {
            name: ""
            for name, value in values.items()
            if value and CREDENTIAL_FIELD_PATTERN.search(name)
        }
        if not updates:
            self.credentials_materialized = False
            return True
        ok, _ = self.update_config_values(updates)
        if ok:
            self.credentials_materialized = False
            self.push_log("录制器配置中的临时明文凭据已清除。")
        return ok

    def scripts_dir(self):
        return self.root / "scripts"

    def get_environment_status(self):
        runtime_python = self.root / "runtime" / "python" / "python.exe"
        ffmpeg = self.root / "tools" / "ffmpeg" / "ffmpeg.exe"
        ffprobe = self.root / "tools" / "ffmpeg" / "ffprobe.exe"
        node = self.root / "tools" / "node" / "node.exe"
        recorder_python = self.root / "DouyinLiveRecorder" / ".venv" / "Scripts" / "python.exe"
        funclip_python = self.root / "FunClip" / ".venv" / "Scripts" / "python.exe"
        marker = self.root / "runtime" / "environment.ready"
        recorder_marker = self.root / "DouyinLiveRecorder" / ".setup_complete"
        funclip_marker = self.root / "FunClip" / ".setup_complete"

        def marker_ready(path):
            try:
                return path.read_text(encoding="utf-8").strip() == SETUP_VERSION
            except (OSError, UnicodeError):
                return False

        components = {
            "python": runtime_python.exists(),
            "ffmpeg": ffmpeg.exists() and ffprobe.exists(),
            "node": node.exists(),
            "recorder": recorder_python.exists() and marker_ready(recorder_marker),
            "funclip": funclip_python.exists() and marker_ready(funclip_marker),
        }
        return {
            "ready": marker_ready(marker) and all(components.values()),
            "components": components,
            "marker": str(marker),
        }

    def streamers_path(self):
        return self.root / "config" / "streamers.json"

    def write_streamers(self, items):
        path = self.streamers_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")

    def url_config_path(self):
        return self.root / "DouyinLiveRecorder" / "config" / "URL_config.ini"

    def recorder_config_path(self):
        return self.root / "DouyinLiveRecorder" / "config" / "config.ini"

    def read_config_values(self):
        path = self.recorder_config_path()
        if not path.exists():
            return {}
        values = {}
        for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
            if "=" not in line or line.lstrip().startswith("#"):
                continue
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip()
        return values

    def update_config_values(self, updates):
        path = self.recorder_config_path()
        if not path.exists():
            return False, f"找不到配置文件：{path}"
        lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
        found = set()
        new_lines = []
        for line in lines:
            if "=" in line and not line.lstrip().startswith("#"):
                key, _ = line.split("=", 1)
                stripped = key.strip()
                if stripped in updates:
                    new_lines.append(f"{stripped} = {updates[stripped]}")
                    found.add(stripped)
                    continue
            new_lines.append(line)
        missing = [key for key in updates if key not in found]
        if missing:
            return False, "配置文件缺少字段：" + "、".join(missing)
        path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
        return True, "录制设置已保存。重新开始录制后生效。"

    def merge_args(self, payload):
        args = ["-Date", payload.get("date", "")]
        keyword = (payload.get("keyword") or "").strip()
        if keyword:
            args.extend(["-Keyword", keyword])
        return args

    def normalize_room_url(self, url):
        url = url.strip()
        if not url:
            return ""
        parsed = urlsplit(url)
        if parsed.netloc.endswith("douyin.com") and parsed.path.startswith("/"):
            parts = [part for part in parsed.path.split("/") if part]
            if parts:
                return urlunsplit((parsed.scheme, parsed.netloc, "/" + parts[0], "", ""))
        return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, "", ""))

    def normalize_time(self, value):
        value = str(value).strip()
        if not value:
            return ""
        value = value.replace(",", ".")
        parts = value.split(":")
        try:
            if len(parts) == 3:
                hours = int(float(parts[0]))
                minutes = int(float(parts[1]))
                seconds = float(parts[2])
            elif len(parts) == 2:
                hours = 0
                minutes = int(float(parts[0]))
                seconds = float(parts[1])
            else:
                total = float(value)
                hours = int(total // 3600)
                minutes = int((total % 3600) // 60)
                seconds = total % 60
            return f"{hours:02d}:{minutes:02d}:{seconds:05.2f}"
        except ValueError:
            return ""

    def format_size(self, size):
        units = ["B", "KB", "MB", "GB"]
        value = float(size)
        for unit in units:
            if value < 1024 or unit == units[-1]:
                return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} B"
            value /= 1024

    def format_time(self, timestamp):
        from datetime import datetime
        return datetime.fromtimestamp(timestamp).strftime("%Y-%m-%d %H:%M")

    def worker(self, command, action):
        try:
            self.current_process = subprocess.Popen(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                cwd=str(self.root),
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            for line in self.current_process.stdout:
                cleaned = decode_console_line(line).rstrip()
                self.task_log_tail.append(cleaned)
                progress = re.match(r"^PROGRESS:(\d+):(.*)$", cleaned)
                if progress:
                    self.setup_progress = max(0, min(100, int(progress.group(1))))
                    self.setup_label = progress.group(2).strip()
                self.push_log(cleaned)
            self.last_exit_code = self.current_process.wait()
            if self.last_exit_code != 0:
                self.last_error = "\n".join(line for line in self.task_log_tail if line.strip())
            if action == "start_record":
                if self.last_exit_code == 0:
                    threading.Event().wait(8)
                self.clear_plaintext_credentials()
            elif action == "stop_record":
                self.clear_plaintext_credentials()
            if self.current_action == "setup_environment" and self.last_exit_code != 0:
                self.setup_label = "环境安装失败，可以重试"
            self.push_log(f"任务结束，退出码：{self.last_exit_code}")
        except Exception as exc:
            self.last_exit_code = -1
            self.last_error = str(exc)
            if action == "start_record":
                self.clear_plaintext_credentials()
            if self.current_action == "setup_environment":
                self.setup_label = "环境安装失败，可以重试"
            self.push_log(f"运行失败：{exc}")
        finally:
            self.current_process = None
            self.task_running = False

    def is_running(self):
        return self.task_running or (
            self.current_process is not None and self.current_process.poll() is None
        )

    def push_log(self, message):
        LOGGER.info("%s", message)
        self.log_queue.put(message)


def main():
    if "--self-test" in sys.argv:
        from webview.platforms import winforms  # noqa: F401
        if not WEB_DIR.joinpath("index.html").exists():
            raise FileNotFoundError("Web UI assets are missing")
        return

    setup_file_logging()
    if not webview2_available():
        LOGGER.warning("未检测到 WebView2 运行时，提示用户安装。")
        message = (
            "缺少微软 WebView2 运行时组件，软件界面无法正常显示。\n\n"
            "点击“确定”后会自动打开微软官方下载页，下载后一路点“下一步”\n"
            "安装完成，再重新打开本软件即可。\n\n"
            f"如果没有自动打开，请手动访问：\n{WEBVIEW2_DOWNLOAD_URL}"
        )
        try:
            ctypes.windll.user32.MessageBoxW(None, message, APP_TITLE, 0x30)
        except Exception:
            pass
        try:
            import webbrowser

            webbrowser.open(WEBVIEW2_DOWNLOAD_URL)
        except Exception:
            LOGGER.exception("打开 WebView2 下载页失败")
        return
    api = LiveAutoApi()
    try:
        # 兜底：上次录制中途崩溃时，把 config.ini 残留的明文凭据重新加密并清除。
        api.migrate_plaintext_credentials()
    except Exception:
        LOGGER.exception("启动时凭据迁移失败")
    api.start_update_check()
    index = WEB_DIR / "index.html"
    window = webview.create_window(
        APP_TITLE,
        url=index.as_uri(),
        js_api=api,
        width=1180,
        height=780,
        min_size=(980, 680),
    )
    try:
        # 强制使用 WebView2（Chromium）内核，禁止静默降级到 IE 内核导致界面损坏
        webview.start(gui="edgechromium", debug=False)
    except Exception:
        details = traceback.format_exc()
        log_dir = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "LiveAutoClipper"
        log_dir.mkdir(parents=True, exist_ok=True)
        log_path = log_dir / "startup_error.log"
        log_path.write_text(details, encoding="utf-8")
        message = (
            "程序窗口组件启动失败。\n\n"
            f"请先安装微软 WebView2 运行时后重试：\n{WEBVIEW2_DOWNLOAD_URL}\n\n"
            "若仍然失败，请把下面的日志文件发送给开发者：\n"
            f"{log_path}"
        )
        try:
            ctypes.windll.user32.MessageBoxW(None, message, APP_TITLE, 0x10)
        except Exception:
            pass
        raise


if __name__ == "__main__":
    main()
