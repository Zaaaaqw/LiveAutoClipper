import tempfile
import unittest
from pathlib import Path

from app import LiveAutoApi, SETUP_VERSION


class EnvironmentStateTests(unittest.TestCase):
    def test_reserved_task_is_running_before_process_is_created(self):
        api = LiveAutoApi.__new__(LiveAutoApi)
        api.task_running = True
        api.current_process = None

        self.assertTrue(api.is_running())

    def test_components_require_completed_setup_markers(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            required = [
                root / "runtime" / "python" / "python.exe",
                root / "tools" / "ffmpeg" / "ffmpeg.exe",
                root / "tools" / "ffmpeg" / "ffprobe.exe",
                root / "tools" / "node" / "node.exe",
                root / "DouyinLiveRecorder" / ".venv" / "Scripts" / "python.exe",
                root / "FunClip" / ".venv" / "Scripts" / "python.exe",
            ]
            for path in required:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()

            api = LiveAutoApi.__new__(LiveAutoApi)
            api.root = root
            incomplete = api.get_environment_status()
            self.assertFalse(incomplete["components"]["recorder"])
            self.assertFalse(incomplete["components"]["funclip"])
            self.assertFalse(incomplete["ready"])

            markers = [
                root / "DouyinLiveRecorder" / ".setup_complete",
                root / "FunClip" / ".setup_complete",
                root / "runtime" / "environment.ready",
            ]
            for marker in markers:
                marker.parent.mkdir(parents=True, exist_ok=True)
                marker.write_text(SETUP_VERSION, encoding="utf-8")

            complete = api.get_environment_status()
            self.assertTrue(complete["components"]["recorder"])
            self.assertTrue(complete["components"]["funclip"])
            self.assertTrue(complete["ready"])


if __name__ == "__main__":
    unittest.main()
