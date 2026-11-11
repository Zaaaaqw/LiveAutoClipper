# -*- coding: utf-8 -*-
import importlib.util
import tempfile
import unittest
from pathlib import Path


def load_check_release():
    module_path = Path(__file__).resolve().parent.parent / "scripts" / "check_release.py"
    spec = importlib.util.spec_from_file_location("check_release", module_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check_release = load_check_release()


def build_clean_release(root):
    config_dir = root / "DouyinLiveRecorder" / "config"
    config_dir.mkdir(parents=True)
    (config_dir / "config.ini").write_text(
        "[Cookie]\n抖音cookie = \n[录制设置]\n视频分段时间(秒) = 1800\n",
        encoding="utf-8",
    )
    (config_dir / "URL_config.ini").write_text("\n", encoding="utf-8")
    for relative in check_release.REQUIRED_RUNTIME_FILES:
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"runtime")
    (root / "scripts" / "start_record.ps1").write_text(
        '$ffmpegDir = "tools\\ffmpeg"\n'
        '$nodeDir = "tools\\node"\n'
        '$env:PYTHONIOENCODING = "utf-8"\n'
        '[Environment]::SetEnvironmentVariable("PATH", $null, "Process")\n',
        encoding="utf-8-sig",
    )
    (root / "scripts" / "setup_environment.ps1").write_text(
        '$node = "tools\\node\\node.exe"\n'
        '"recorder runtime imports passed"\n'
        '& $python -m pip check\n',
        encoding="utf-8-sig",
    )
    logger = root / "DouyinLiveRecorder" / "src" / "logger.py"
    logger.write_text("colorize=False\n", encoding="utf-8")
    for name in ("records", "transcripts", "clips", "merged", "subtitled", "logs"):
        (root / name).mkdir()


class ReleaseCheckTests(unittest.TestCase):
    def test_clean_release_passes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            build_clean_release(root)
            self.assertEqual(check_release.check_release_dir(root), [])

    def test_detects_filled_credential(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            build_clean_release(root)
            config = root / "DouyinLiveRecorder" / "config" / "config.ini"
            config.write_text("[Cookie]\n抖音cookie = sessionid=abc123\n", encoding="utf-8")
            problems = check_release.check_release_dir(root)
            self.assertTrue(any("抖音cookie" in item for item in problems))

    def test_detects_forbidden_files_and_dirs(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            build_clean_release(root)
            (root / "credentials.dat").write_bytes(b"LAC1secret")
            (root / "recorder.pid").write_text("123", encoding="utf-8")
            (root / "records" / "old.ts").write_text("data", encoding="utf-8")
            venv = root / "FunClip" / ".venv"
            venv.mkdir(parents=True)
            problems = "\n".join(check_release.check_release_dir(root))
            self.assertIn("credentials.dat", problems)
            self.assertIn("recorder.pid", problems)
            self.assertIn("records", problems)
            self.assertIn(".venv", problems)

    def test_detects_room_url(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            build_clean_release(root)
            url_config = root / "DouyinLiveRecorder" / "config" / "URL_config.ini"
            url_config.write_text("https://live.douyin.com/123456\n", encoding="utf-8")
            problems = check_release.check_release_dir(root)
            self.assertTrue(any("URL_config" in item for item in problems))

    def test_missing_dir_reported(self):
        problems = check_release.check_release_dir(Path("Z:/definitely-missing-dir"))
        self.assertTrue(problems)

    def test_detects_missing_bundled_node(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            build_clean_release(root)
            (root / "tools" / "node" / "node.exe").unlink()
            problems = check_release.check_release_dir(root)
            self.assertTrue(any("tools/node/node.exe" in item for item in problems))

    def test_detects_missing_runtime_hardening(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            build_clean_release(root)
            (root / "scripts" / "start_record.ps1").write_text(
                "Write-Host start\n",
                encoding="utf-8",
            )
            problems = "\n".join(check_release.check_release_dir(root))
            self.assertIn("UTF-8 BOM", problems)
            self.assertIn("tools\\ffmpeg", problems)

    def test_version_consistency_uses_real_project(self):
        project_dir = Path(__file__).resolve().parent.parent
        self.assertEqual(check_release.check_version_consistency(project_dir), [])


if __name__ == "__main__":
    unittest.main()
