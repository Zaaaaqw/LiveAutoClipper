import json
import re
import tempfile
import unittest
from pathlib import Path

from ai_summary import SummaryEngine, build_chunks


class FakeClient:
    def __init__(self, fail_chunk=None):
        self.fail_chunk = fail_chunk
        self.calls = []

    def complete_json(self, system_prompt, user_prompt, temperature=0.2):
        self.calls.append(user_prompt)
        match = re.search(r"分块编号：(\d+)", user_prompt)
        if match:
            index = int(match.group(1))
            if self.fail_chunk == index:
                raise RuntimeError("模拟网络失败")
            time_match = re.search(r"时间范围：([^ ]+) - ([^\n]+)", user_prompt)
            start, end = time_match.group(1), time_match.group(2)
            return {
                "summary": f"第 {index} 段摘要",
                "topics": [{"title": f"主题 {index}", "start": start, "end": end, "summary": "主题内容"}],
                "cases": [{"title": f"案例 {index}", "start": start, "end": end, "summary": "案例内容", "reason": "信息完整"}],
                "clip_suggestions": [{"title": f"片段 {index}", "start": start, "end": end, "summary": "片段内容", "reason": "适合剪辑"}],
                "title_suggestions": [f"标题 {index}"],
            }
        return {
            "overall_summary": "整场直播总结",
            "topics": [{"title": "总主题", "start": "00:00:00", "end": "02:00:00", "summary": "总体内容"}],
            "cases": [{"title": "精彩案例", "start": "00:10:00", "end": "00:12:00", "summary": "案例", "reason": "精彩"}],
            "title_suggestions": ["直播精华标题"],
            "clip_suggestions": [{"title": "推荐片段", "start": "00:10:00", "end": "00:12:00", "summary": "片段", "reason": "适合发布"}],
        }


def sample_segments():
    segments = []
    for index in range(12):
        start_seconds = index * 600
        end_seconds = (index + 1) * 600
        start = f"{start_seconds // 3600:02d}:{(start_seconds % 3600) // 60:02d}:00"
        end = f"{end_seconds // 3600:02d}:{(end_seconds % 3600) // 60:02d}:00"
        segments.append({"start": start, "end": end, "text": (f"第 {index + 1} 段直播内容。" * 220)})
    return segments


class AiSummaryTests(unittest.TestCase):
    def test_two_hour_transcript_is_split_into_multiple_timed_chunks(self):
        chunks = build_chunks(sample_segments(), 4000)
        self.assertGreater(len(chunks), 2)
        self.assertEqual(chunks[0]["start"], "00:00:00")
        self.assertEqual(chunks[-1]["end"], "02:00:00")

    def test_failed_chunk_can_resume_and_produce_files(self):
        segments = sample_segments()
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            first_client = FakeClient(fail_chunk=2)
            engine = SummaryEngine(first_client, output, chunk_chars=4000)
            state = engine.run(
                segments,
                output,
                output / "video.ts",
                {"base_url": "https://example.test/v1", "model": "test-model"},
            )
            self.assertEqual(state["status"], "partial")
            self.assertEqual(state["failed_chunks"], 1)
            self.assertFalse((output / "ai_summary.json").exists())

            retry_client = FakeClient()
            retry_engine = SummaryEngine(retry_client, output, chunk_chars=4000)
            state = retry_engine.run(
                segments,
                output,
                output / "video.ts",
                {"base_url": "https://example.test/v1", "model": "test-model"},
                retry_index=2,
            )
            self.assertEqual(state["status"], "completed")
            result = json.loads((output / "ai_summary.json").read_text(encoding="utf-8"))
            markdown = (output / "ai_summary.md").read_text(encoding="utf-8")
            self.assertEqual(result["final"]["overall_summary"], "整场直播总结")
            self.assertIn("powershell -ExecutionPolicy Bypass", markdown)
            self.assertIn("00:10:00", markdown)
            chunk_calls = [call for call in retry_client.calls if "分块编号" in call]
            self.assertEqual(len(chunk_calls), 1)


if __name__ == "__main__":
    unittest.main()
