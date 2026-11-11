import base64
import hashlib
import hmac
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

import license_core


def _public_b64(private_key):
    raw = private_key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return base64.b64encode(raw).decode("ascii")


def _encode(token):
    data = json.dumps(token, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _decode(key):
    return json.loads(base64.urlsafe_b64decode(key + "=" * (-len(key) % 4)))


class LicenseTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.private_key = Ed25519PrivateKey.generate()
        for patcher in (
            patch.dict(os.environ, {"APPDATA": self.temp_dir.name}),
            patch.object(license_core, "LICENSE_PUBLIC_KEY", _public_b64(self.private_key)),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def key(self, **kwargs):
        return license_core.generate_license_key(private_key=self.private_key, **kwargs)

    def test_valid_key_activates_and_persists(self):
        key = self.key(note="客户A")
        self.assertEqual(license_core.validate_license_key(key), (True, "授权有效"))
        license_core.save_activation(key)
        self.assertTrue(license_core.has_activation())
        self.assertEqual(license_core.validate_license_key(key)[1], "这个密钥已经在本机使用过")

    def test_tampered_payload_is_rejected(self):
        token = _decode(self.key(expires="2000-01-01T00:00:00"))
        token["payload"]["expires"] = "never"
        self.assertEqual(license_core.validate_license_key(_encode(token)), (False, "密钥签名无效"))

    def test_key_signed_by_other_private_key_is_rejected(self):
        forged = license_core.generate_license_key(private_key=Ed25519PrivateKey.generate())
        self.assertEqual(license_core.validate_license_key(forged), (False, "密钥签名无效"))

    def test_legacy_v2_hmac_key_is_rejected(self):
        payload = {"app": "LiveAutoClipper", "version": "v2", "license_id": "x", "expires": "never", "note": ""}
        message = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        signature = hmac.new(b"live-auto-clipper-2026-change-this-secret", message, hashlib.sha256).hexdigest()
        ok, message = license_core.validate_license_key(_encode({"payload": payload, "signature": signature}))
        self.assertFalse(ok)
        self.assertIn("新版密钥", message)

    def test_no_shared_secret_remains_in_module(self):
        self.assertFalse(hasattr(license_core, "LICENSE_SECRET"))
        source = Path(license_core.__file__).read_text(encoding="utf-8")
        self.assertNotIn("change-this-secret", source)
        self.assertNotIn("PRIVATE KEY", source)

    def test_expired_key_is_rejected(self):
        self.assertEqual(
            license_core.validate_license_key(self.key(expires="2000-01-01T00:00:00")),
            (False, "密钥已过期"),
        )

    def test_legacy_or_forged_activation_file_requires_reactivation(self):
        path = license_core.activation_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        forged_key = license_core.generate_license_key(private_key=Ed25519PrivateKey.generate())
        expired_key = self.key(expires="2000-01-01T00:00:00")
        for data in (
            {"activated": True, "license_hash": "abc", "activated_at": "2026-07-01T00:00:00+00:00"},
            {"activated": True, "license_key": forged_key},
            {"activated": True, "license_key": expired_key},
            {"activated": False, "license_key": self.key()},
            ["activated"],
        ):
            with self.subTest(data=data):
                path.write_text(json.dumps(data), encoding="utf-8")
                self.assertFalse(license_core.has_activation())

    def test_missing_private_key_raises_clear_error(self):
        missing = Path(self.temp_dir.name) / "missing.pem"
        with patch.dict(os.environ, {license_core.PRIVATE_KEY_ENV: str(missing)}):
            with self.assertRaisesRegex(RuntimeError, "找不到授权私钥"):
                license_core.generate_license_key()

    def test_key_pair_file_round_trip_and_no_overwrite(self):
        path = Path(self.temp_dir.name) / "admin" / "license_private_key.pem"
        public_key = license_core.create_key_pair(path)
        with self.assertRaises(FileExistsError):
            license_core.create_key_pair(path)
        with patch.dict(os.environ, {license_core.PRIVATE_KEY_ENV: str(path)}), patch.object(
            license_core, "LICENSE_PUBLIC_KEY", public_key
        ):
            self.assertTrue(license_core.validate_license_key(license_core.generate_license_key())[0])

    def test_embedded_public_key_is_valid_ed25519(self):
        source = Path(license_core.__file__).read_text(encoding="utf-8")
        embedded = source.split('LICENSE_PUBLIC_KEY = "', 1)[1].split('"', 1)[0]
        self.assertEqual(len(base64.b64decode(embedded)), 32)


if __name__ == "__main__":
    unittest.main()
