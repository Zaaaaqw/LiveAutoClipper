import hashlib
import json
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


STATE_VERSION = 1
DEFAULT_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"
DEFAULT_MODEL = "qwen-plus"
DEFAULT_CHUNK_CHARS = 12000


def atomic_write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)


def parse_json_content(content):
    text = str(content or "").strip()
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*```$", "", text)
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("AI 未返回有效 JSON")
    data = json.loads(text[start:end + 1])
    if not isinstance(data, dict):
        raise ValueError("AI 返回内容不是 JSON 对象")
    return data


def seconds_from_time(value):
    value = str(value or "").strip().replace(",", ".")
    parts = value.split(":")
    try:
        if len(parts) == 3:
            return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
        if len(parts) == 2:
            return int(parts[0]) * 60 + float(parts[1])
        return float(value)
    except (TypeError, ValueError):
        return None


def format_time(seconds):
    seconds = max(0, int(round(float(seconds))))
    hours, remainder = divmod(seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def valid_range(start, end, minimum, maximum):
    start_seconds = seconds_from_time(start)
    end_seconds = seconds_from_time(end)
    if start_seconds is None or end_seconds is None:
        return None
    start_seconds = max(minimum, min(maximum, start_seconds))
    end_seconds = max(minimum, min(maximum, end_seconds))
    if end_seconds <= start_seconds:
        return None
    return format_time(start_seconds), format_time(end_seconds)


def normalize_list(value):
    return value if isinstance(value, list) else []


def normalize_timed_items(items, minimum, maximum, kind="summary"):
    normalized = []
    for item in normalize_list(items):
        if not isinstance(item, dict):
            continue
        checked = valid_range(item.get("start"), item.get("end"), minimum, maximum)
        if not checked:
            continue
        normalized.append({
            "title": str(item.get("title") or "未命名片段").strip(),
            "start": checked[0],
            "end": checked[1],
            "summary": str(item.get("summary") or item.get("content") or "").strip(),
            "reason": str(item.get("reason") or item.get("highlight_reason") or "").strip(),
            "kind": kind,
        })
    return normalized


def normalize_chunk_result(data, chunk):
    minimum = seconds_from_time(chunk["start"]) or 0
    maximum = seconds_from_time(chunk["end"]) or minimum
    return {
        "summary": str(data.get("summary") or "").strip(),
        "topics": normalize_timed_items(data.get("topics"), minimum, maximum, "topic"),
        "cases": normalize_timed_items(data.get("cases"), minimum, maximum, "case"),
        "clip_suggestions": normalize_timed_items(data.get("clip_suggestions"), minimum, maximum, "clip"),
        "title_suggestions": [str(item).strip() for item in normalize_list(data.get("title_suggestions")) if str(item).strip()][:12],
    }


def normalize_final_result(data, minimum, maximum):
    titles = [str(item).strip() for item in normalize_list(data.get("title_suggestions")) if str(item).strip()]
    return {
        "overall_summary": str(data.get("overall_summary") or data.get("summary") or "").strip(),
        "topics": normalize_timed_items(data.get("topics"), minimum, maximum, "topic"),
        "cases": normalize_timed_items(data.get("cases"), minimum, maximum, "case"),
        "clip_suggestions": normalize_timed_items(data.get("clip_suggestions"), minimum, maximum, "clip"),
        "title_suggestions": titles[:20],
    }


def transcript_signature(segments):
    payload = json.dumps(
        [[item.get("start"), item.get("end"), item.get("text")] for item in segments],
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def build_chunks(segments, target_chars=DEFAULT_CHUNK_CHARS):
    chunks = []
    current = []
    current_chars = 0
    for segment in segments:
        line = f"[{segment['start']} - {segment['end']}] {segment['text']}"
        if current and current_chars + len(line) > target_chars:
            chunks.append({
                "index": len(chunks) + 1,
                "start": current[0]["start"],
                "end": current[-1]["end"],
                "text": "\n".join(item["line"] for item in current),
                "segment_count": len(current),
            })
            current = []
            current_chars = 0
        current.append({**segment, "line": line})
        current_chars += len(line) + 1
    if current:
        chunks.append({
            "index": len(chunks) + 1,
            "start": current[0]["start"],
            "end": current[-1]["end"],
            "text": "\n".join(item["line"] for item in current),
            "segment_count": len(current),
        })
    return chunks


class OpenAICompatibleClient:
    def __init__(self, base_url, model, api_key, timeout=180):
        self.base_url = str(base_url or "").rstrip("/")
        self.model = str(model or "").strip()
        self.api_key = str(api_key or "").strip()
        self.timeout = timeout

    @property
    def endpoint(self):
        if self.base_url.endswith("/chat/completions"):
            return self.base_url
        return self.base_url + "/chat/completions"

    def complete_json(self, system_prompt, user_prompt, temperature=0.2):
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
        }
        request = urllib.request.Request(
            self.endpoint,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "User-Agent": "LiveAutoClipper/2.2",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                body = response.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as exc:
            detail = exc.read(1000).decode("utf-8", errors="replace")
            raise RuntimeError(f"AI 接口返回 HTTP {exc.code}：{detail}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"无法连接 AI 接口：{exc.reason}") from exc
        data = json.loads(body)
        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise RuntimeError("AI 接口返回格式不正确") from exc
        return parse_json_content(content)

    def test(self):
        result = self.complete_json(
            "你是接口连通性检查助手，只返回 JSON。",
            '请返回 {"ok": true, "message": "连接成功"}。',
            temperature=0,
        )
        return bool(result.get("ok")), str(result.get("message") or "连接成功")


def chunk_prompt(chunk):
    return f"""分块编号：{chunk['index']}
时间范围：{chunk['start']} - {chunk['end']}

请分析下面带时间戳的直播文稿。时间必须从文稿现有时间中选择，不得编造。
只返回一个 JSON 对象，结构如下：
{{
  "summary": "本段摘要",
  "topics": [{{"title":"主题", "start":"HH:MM:SS", "end":"HH:MM:SS", "summary":"内容"}}],
  "cases": [{{"title":"案例", "start":"HH:MM:SS", "end":"HH:MM:SS", "summary":"案例内容", "reason":"精彩原因"}}],
  "clip_suggestions": [{{"title":"剪辑标题", "start":"HH:MM:SS", "end":"HH:MM:SS", "summary":"片段内容", "reason":"推荐原因"}}],
  "title_suggestions": ["标题建议"]
}}

文稿：
{chunk['text']}"""


def final_prompt(chunk_results, start, end):
    compact = []
    for item in chunk_results:
        compact.append({
            "chunk": item["index"],
            "start": item["start"],
            "end": item["end"],
            "result": item["result"],
        })
    source = json.dumps(compact, ensure_ascii=False, separators=(",", ":"))
    return f"""整场直播时间范围：{start} - {end}
下面是各时间分块已经校验过的分析结果。请合并去重，时间只能使用输入中已有的时间范围。
只返回一个 JSON 对象，结构如下：
{{
  "overall_summary": "全文总结",
  "topics": [{{"title":"主题", "start":"HH:MM:SS", "end":"HH:MM:SS", "summary":"内容"}}],
  "cases": [{{"title":"精彩案例", "start":"HH:MM:SS", "end":"HH:MM:SS", "summary":"内容", "reason":"精彩原因"}}],
  "title_suggestions": ["适合发布的视频标题"],
  "clip_suggestions": [{{"title":"剪辑标题", "start":"HH:MM:SS", "end":"HH:MM:SS", "summary":"片段内容", "reason":"推荐原因"}}]
}}

分块结果：
{source}"""


def markdown_escape(value):
    return str(value or "").replace("|", "\\|").replace("\n", " ")


def build_markdown(result, video_path, root):
    final = result["final"]
    lines = [
        "# AI 文稿总结",
        "",
        f"- 视频：`{video_path}`",
        f"- 模型：`{result['model']}`",
        f"- 生成时间：`{result['generated_at']}`",
        "",
        "## 全文总结",
        "",
        final.get("overall_summary") or "暂无总结。",
        "",
        "## 主题时间段",
        "",
        "| 时间 | 主题 | 内容 |",
        "| --- | --- | --- |",
    ]
    for item in final.get("topics", []):
        lines.append(f"| {item['start']} - {item['end']} | {markdown_escape(item['title'])} | {markdown_escape(item['summary'])} |")
    lines.extend(["", "## 精彩案例", ""])
    for index, item in enumerate(final.get("cases", []), 1):
        lines.append(f"### {index}. {item['title']}")
        lines.append("")
        lines.append(f"- 时间：`{item['start']} - {item['end']}`")
        lines.append(f"- 内容：{item['summary']}")
        if item.get("reason"):
            lines.append(f"- 推荐理由：{item['reason']}")
        lines.append("")
    lines.extend(["## 标题建议", ""])
    for title in final.get("title_suggestions", []):
        lines.append(f"- {title}")
    lines.extend(["", "## 建议剪辑片段", ""])
    script = Path(root) / "scripts" / "cut_clip.ps1"
    for index, item in enumerate(final.get("clip_suggestions", []), 1):
        lines.append(f"### {index}. {item['title']}")
        lines.append("")
        lines.append(f"- 时间：`{item['start']} - {item['end']}`")
        lines.append(f"- 内容：{item['summary']}")
        if item.get("reason"):
            lines.append(f"- 推荐理由：{item['reason']}")
        lines.append("")
        lines.append("```powershell")
        lines.append(f'powershell -ExecutionPolicy Bypass -File "{script}" -Start {item["start"]} -End {item["end"]}')
        lines.append("```")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


class SummaryEngine:
    def __init__(self, client, root, chunk_chars=DEFAULT_CHUNK_CHARS):
        self.client = client
        self.root = Path(root)
        self.chunk_chars = max(3000, min(30000, int(chunk_chars)))

    def run(self, segments, output_dir, video_path, settings, retry_index=None, progress=None):
        output_dir = Path(output_dir)
        state_path = output_dir / "ai_summary.progress.json"
        chunks = build_chunks(segments, self.chunk_chars)
        signature = transcript_signature(segments)
        state = self._load_or_create_state(state_path, chunks, signature, settings, video_path)

        for chunk, item in zip(chunks, state["chunks"]):
            if retry_index is not None and chunk["index"] != retry_index:
                continue
            if retry_index is None and item["status"] == "completed":
                continue
            item["status"] = "running"
            item["error"] = ""
            item["attempts"] = int(item.get("attempts") or 0) + 1
            state["status"] = "running"
            self._save_state(state_path, state)
            self._notify(progress, state, f"正在总结分块 {chunk['index']}/{len(chunks)}")
            try:
                raw = self.client.complete_json(
                    "你是直播文稿编辑，擅长从带时间戳的中文口语文稿中提炼主题、案例和可剪辑片段。只返回 JSON。",
                    chunk_prompt(chunk),
                )
                item["result"] = normalize_chunk_result(raw, chunk)
                item["status"] = "completed"
            except Exception as exc:
                item["status"] = "failed"
                item["error"] = str(exc)[:1000]
            self._refresh_counts(state)
            self._save_state(state_path, state)
            self._notify(progress, state, f"分块 {chunk['index']} {item['status']}")

        self._refresh_counts(state)
        if state["failed_chunks"]:
            state["status"] = "partial"
            state["message"] = f"有 {state['failed_chunks']} 个分块失败，可单独重试。"
            self._save_state(state_path, state)
            self._notify(progress, state, state["message"])
            return state

        if state["completed_chunks"] != state["total_chunks"]:
            state["status"] = "paused"
            self._save_state(state_path, state)
            return state

        state["status"] = "merging"
        self._save_state(state_path, state)
        self._notify(progress, state, "正在生成全文总结")
        chunk_results = [
            {"index": item["index"], "start": item["start"], "end": item["end"], "result": item["result"]}
            for item in state["chunks"]
        ]
        raw_final = self.client.complete_json(
            "你是资深直播内容主编，负责合并分块结果并生成可执行的剪辑方案。只返回 JSON。",
            final_prompt(chunk_results, segments[0]["start"], segments[-1]["end"]),
        )
        minimum = seconds_from_time(segments[0]["start"]) or 0
        maximum = seconds_from_time(segments[-1]["end"]) or minimum
        final = normalize_final_result(raw_final, minimum, maximum)
        result = {
            "version": STATE_VERSION,
            "video": str(video_path),
            "model": settings["model"],
            "base_url": settings["base_url"],
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "transcript_signature": signature,
            "final": final,
            "chunks": chunk_results,
        }
        atomic_write_json(output_dir / "ai_summary.json", result)
        (output_dir / "ai_summary.md").write_text(
            build_markdown(result, video_path, self.root),
            encoding="utf-8",
        )
        state["status"] = "completed"
        state["message"] = "AI 总结已完成。"
        state["result_json"] = str(output_dir / "ai_summary.json")
        state["result_markdown"] = str(output_dir / "ai_summary.md")
        self._save_state(state_path, state)
        self._notify(progress, state, state["message"])
        return state

    def _load_or_create_state(self, path, chunks, signature, settings, video_path):
        state = None
        if path.exists():
            try:
                candidate = json.loads(path.read_text(encoding="utf-8"))
                compatible = (
                    candidate.get("version") == STATE_VERSION
                    and candidate.get("transcript_signature") == signature
                    and candidate.get("model") == settings["model"]
                    and candidate.get("base_url") == settings["base_url"]
                    and len(candidate.get("chunks") or []) == len(chunks)
                )
                if compatible:
                    state = candidate
            except (OSError, ValueError, json.JSONDecodeError):
                state = None
        if state is None:
            state = {
                "version": STATE_VERSION,
                "video": str(video_path),
                "model": settings["model"],
                "base_url": settings["base_url"],
                "transcript_signature": signature,
                "status": "pending",
                "message": "等待开始",
                "total_chunks": len(chunks),
                "completed_chunks": 0,
                "failed_chunks": 0,
                "chunks": [
                    {
                        "index": chunk["index"],
                        "start": chunk["start"],
                        "end": chunk["end"],
                        "segment_count": chunk["segment_count"],
                        "status": "pending",
                        "attempts": 0,
                        "error": "",
                        "result": None,
                    }
                    for chunk in chunks
                ],
            }
            self._save_state(path, state)
        return state

    def _refresh_counts(self, state):
        state["completed_chunks"] = sum(item.get("status") == "completed" for item in state["chunks"])
        state["failed_chunks"] = sum(item.get("status") == "failed" for item in state["chunks"])

    def _save_state(self, path, state):
        state["updated_at"] = datetime.now(timezone.utc).isoformat()
        atomic_write_json(path, state)

    def _notify(self, callback, state, message):
        state["message"] = message
        if callback:
            callback({
                "status": state["status"],
                "message": message,
                "totalChunks": state["total_chunks"],
                "completedChunks": state["completed_chunks"],
                "failedChunks": state["failed_chunks"],
            })
