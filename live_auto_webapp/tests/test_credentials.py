import json
import tempfile
import unittest
from pathlib import Path

from app import LiveAutoApi
from credential_store import CredentialStore


class CredentialTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        config_dir = self.root / "DouyinLiveRecorder" / "config"
        config_dir.mkdir(parents=True)
        (config_dir / "config.ini").write_text(
            "[录制设置]\n视频分段时间(秒) = 1800\n[Cookie]\n[账号密码]\n",
            encoding="utf-8",
        )
        self.api = LiveAutoApi()
        self.api.root = self.root
        self.api.credential_store = CredentialStore(self.root / "credentials.dat")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_missing_douyin_field_is_restored(self):
        fields = self.api.get_credential_fields()
        self.assertEqual(fields[0]["name"], "抖音cookie")
        self.assertFalse(fields[0]["configured"])
        config = self.api.recorder_config_path().read_text(encoding="utf-8")
        self.assertIn("[Cookie]\n抖音cookie = ", config)

    def test_cookie_header_is_normalized_and_saved_without_echo(self):
        result = self.api.save_douyin_cookie("Cookie: sessionid=abc123456789; sid_tt=xyz987654321")
        self.assertTrue(result["ok"])
        self.assertNotIn("abc123456789", json.dumps(result, ensure_ascii=False))
        config = self.api.recorder_config_path().read_text(encoding="utf-8")
        self.assertIn("抖音cookie = \n", config)
        self.assertEqual(
            self.api.credential_store.load()["抖音cookie"],
            "sessionid=abc123456789; sid_tt=xyz987654321",
        )
        self.assertNotIn(b"abc123456789", (self.root / "credentials.dat").read_bytes())

    def test_json_import_filters_non_douyin_domains(self):
        content = json.dumps([
            {"domain": ".douyin.com", "name": "sessionid", "value": "douyin-value"},
            {"domain": ".example.com", "name": "foreign", "value": "ignore-me"},
        ])
        result = self.api.import_douyin_cookie("cookies.json", content)
        self.assertTrue(result["ok"])
        stored = self.api.credential_store.load()["抖音cookie"]
        self.assertIn("sessionid=douyin-value", stored)
        self.assertNotIn("foreign=ignore-me", stored)

    def test_netscape_import(self):
        content = ".douyin.com\tTRUE\t/\tTRUE\t0\tsessionid\tnetscape-cookie-value\n"
        result = self.api.import_douyin_cookie("cookies.txt", content)
        self.assertTrue(result["ok"])
        stored = self.api.credential_store.load()["抖音cookie"]
        self.assertIn("sessionid=netscape-cookie-value", stored)

    def test_credentials_are_only_materialized_temporarily(self):
        self.api.save_douyin_cookie("sessionid=temporary-secret-value")
        result = self.api.materialize_secure_credentials()
        self.assertTrue(result["ok"])
        config = self.api.recorder_config_path().read_text(encoding="utf-8")
        self.assertIn("抖音cookie = sessionid=temporary-secret-value", config)
        self.assertTrue(self.api.clear_plaintext_credentials())
        config = self.api.recorder_config_path().read_text(encoding="utf-8")
        self.assertNotIn("temporary-secret-value", config)


if __name__ == "__main__":
    unittest.main()
