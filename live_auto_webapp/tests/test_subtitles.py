import csv
import queue
import tempfile
import unittest
from pathlib import Path

from app import LiveAutoApi


class SubtitleTests(unittest.TestCase):
    def make_api(self, root):
        api = LiveAutoApi.__new__(LiveAutoApi)
        api.root = root
        api.log_queue = queue.Queue()
        return api

    def make_bound_video(self, root):
        video = root / "records" / "主播" / "示例_2026-08-02_20-00-00_000.ts"
        video.parent.mkdir(parents=True)
        video.write_bytes(b"video")
        transcript_dir = root / "transcripts" / video.stem
        transcript_dir.mkdir(parents=True)
        with (transcript_dir / "latest_segments.csv").open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=["start", "end", "text"])
            writer.writeheader()
            writer.writerow({"start": "00:00:01.25", "end": "00:00:03.5", "text": "第一句字幕"})
            writer.writerow({"start": "00:00:03.5", "end": "00:00:06", "text": "第二句字幕"})
        return video

    def test_prepares_bound_srt_and_ffmpeg_arguments(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            api = self.make_api(root)
            video = self.make_bound_video(root)
            result = api.prepare_subtitle_export({
                "video": str(video),
                "fontSize": 30,
                "position": "top",
                "color": "yellow",
            })
            self.assertTrue(result["ok"])
            content = Path(result["srt"]).read_text(encoding="utf-8")
            self.assertIn("00:00:01,250 --> 00:00:03,500", content)
            self.assertIn("第一句字幕", content)
            self.assertEqual(result["args"][-6:], ["-FontSize", "30", "-Position", "top", "-Color", "yellow"])

    def test_rejects_video_without_bound_transcript(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            api = self.make_api(root)
            video = root / "records" / "主播" / "missing.ts"
            video.parent.mkdir(parents=True)
            video.write_bytes(b"video")
            result = api.prepare_subtitle_export({"video": str(video)})
            self.assertFalse(result["ok"])
            self.assertIn("时间轴文稿", result["message"])

    def test_timestamp_rounding_carries_into_next_minute(self):
        api = LiveAutoApi.__new__(LiveAutoApi)
        self.assertEqual(api.srt_timestamp("00:00:59.9996"), "00:01:00,000")


if __name__ == "__main__":
    unittest.main()
