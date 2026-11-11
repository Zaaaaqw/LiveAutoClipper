import unittest
from pathlib import Path


PROJECT = Path(__file__).resolve().parent.parent
CANONICAL_STAGE = PROJECT / "work" / "release_2.2" / "LiveAutoClipper"
LOCAL_BUILD_STAGE = PROJECT.parent / "release_226_build" / "LiveAutoClipper"
STAGE = CANONICAL_STAGE if CANONICAL_STAGE.is_dir() else LOCAL_BUILD_STAGE


class RuntimeHardeningTests(unittest.TestCase):
    def test_bundled_tools_are_present(self):
        required = [
            STAGE / "runtime" / "python" / "python.exe",
            STAGE / "tools" / "ffmpeg" / "ffmpeg.exe",
            STAGE / "tools" / "ffmpeg" / "ffprobe.exe",
            STAGE / "tools" / "node" / "node.exe",
        ]
        for path in required:
            with self.subTest(path=path):
                self.assertTrue(path.is_file(), path)
                self.assertGreater(path.stat().st_size, 0, path)

    def test_start_script_has_utf8_bom_and_runtime_path(self):
        path = STAGE / "scripts" / "start_record.ps1"
        raw = path.read_bytes()
        self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))
        text = raw.decode("utf-8-sig")
        for token in (
            "tools\\ffmpeg",
            "tools\\node",
            "PYTHONIOENCODING",
            'SetEnvironmentVariable("PATH", $null, "Process")',
            "Residual process scan skipped:",
        ):
            with self.subTest(token=token):
                self.assertIn(token, text)

    def test_setup_validates_full_recorder_chain(self):
        path = STAGE / "scripts" / "setup_environment.ps1"
        raw = path.read_bytes()
        self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))
        text = raw.decode("utf-8-sig")
        self.assertIn('$SetupVersion = "4"', text)
        self.assertIn("tools\\node\\node.exe", text)
        self.assertIn("recorder runtime imports passed", text)
        self.assertIn("-m pip check", text)

    def test_recorder_uses_bundled_tools_without_download_fallback(self):
        init_text = (STAGE / "DouyinLiveRecorder" / "src" / "__init__.py").read_text(
            encoding="utf-8-sig"
        )
        ffmpeg_text = (STAGE / "DouyinLiveRecorder" / "ffmpeg_install.py").read_text(
            encoding="utf-8-sig"
        )
        logger_text = (STAGE / "DouyinLiveRecorder" / "src" / "logger.py").read_text(
            encoding="utf-8-sig"
        )
        self.assertIn("bundled_node_dir", init_text)
        self.assertIn("bundled_ffmpeg_path", ffmpeg_text)
        self.assertIn("colorize=False", logger_text)


if __name__ == "__main__":
    unittest.main()
