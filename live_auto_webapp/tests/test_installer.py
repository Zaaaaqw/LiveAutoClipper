import tempfile
import unittest
import zipfile
from pathlib import Path

from installer.setup_launcher import extract_bundle, normalized_member_name


class InstallerTests(unittest.TestCase):
    def test_extracts_program_and_preserves_user_data(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            bundle = root / "bundle.zip"
            target = root / "install"
            (target / "records").mkdir(parents=True)
            (target / "records" / "existing.ts").write_text("user-video", encoding="utf-8")
            (target / "subtitled").mkdir(parents=True)
            (target / "subtitled" / "existing.mp4").write_text("user-subtitle-video", encoding="utf-8")
            (target / "app.txt").write_text("old", encoding="utf-8")
            with zipfile.ZipFile(bundle, "w") as archive:
                archive.writestr("LiveAutoClipper/app.txt", "new")
                archive.writestr("LiveAutoClipper/records/sample.ts", "package-data")
                archive.writestr("LiveAutoClipper/subtitled/sample.mp4", "package-data")
            extract_bundle(bundle, target)
            self.assertEqual((target / "app.txt").read_text(encoding="utf-8"), "new")
            self.assertEqual((target / "records" / "existing.ts").read_text(encoding="utf-8"), "user-video")
            self.assertFalse((target / "records" / "sample.ts").exists())
            self.assertEqual((target / "subtitled" / "existing.mp4").read_text(encoding="utf-8"), "user-subtitle-video")
            self.assertFalse((target / "subtitled" / "sample.mp4").exists())

    def test_rejects_parent_path(self):
        with self.assertRaises(ValueError):
            normalized_member_name("LiveAutoClipper/../outside.txt")


if __name__ == "__main__":
    unittest.main()
