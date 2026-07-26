import base64
import hashlib
import hmac
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


APP_NAME = "LiveAutoClipper"
LICENSE_VERSION = "v2"
LICENSE_SECRET = b"live-auto-clipper-2026-change-this-secret"


def _storage_dir():
    base = Path(os.environ.get("APPDATA", str(Path.home())))
    return base / APP_NAME


def activation_path():
    return _storage_dir() / "activation.json"


def used_keys_path():
    return _storage_dir() / "used_keys.json"


def _key_hash(key):
    return hashlib.sha256(key.strip().encode("utf-8")).hexdigest()


def _sign(payload):
    message = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hmac.new(LICENSE_SECRET, message, hashlib.sha256).hexdigest()


def generate_license_key(expires="never", note=""):
    payload = {
        "app": APP_NAME,
        "version": LICENSE_VERSION,
        "license_id": uuid4().hex,
        "expires": expires,
        "note": note,
    }
    token = {
        "payload": payload,
        "signature": _sign(payload),
    }
    data = json.dumps(token, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _decode_license_key(key):
    padded = key.strip() + "=" * (-len(key.strip()) % 4)
    data = base64.urlsafe_b64decode(padded.encode("ascii"))
    return json.loads(data.decode("utf-8"))


def _read_used_hashes():
    path = used_keys_path()
    if not path.exists():
        return set()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return set()
    return set(data.get("used_key_hashes", []))


def _write_used_hashes(hashes):
    path = used_keys_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps({"used_key_hashes": sorted(hashes)}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def validate_license_key(key, check_used=True):
    if not key or not key.strip():
        return False, "请输入密钥"
    key = key.strip()
    try:
        token = _decode_license_key(key)
        payload = token["payload"]
        signature = token["signature"]
    except Exception:
        return False, "密钥格式不正确"

    if not hmac.compare_digest(signature, _sign(payload)):
        return False, "密钥签名无效"
    if payload.get("app") != APP_NAME or payload.get("version") != LICENSE_VERSION:
        return False, "密钥不属于当前软件"

    expires = payload.get("expires", "never")
    if expires != "never":
        try:
            end = datetime.fromisoformat(expires).replace(tzinfo=timezone.utc)
        except Exception:
            return False, "密钥到期时间格式错误"
        if datetime.now(timezone.utc) > end:
            return False, "密钥已过期"

    if check_used and _key_hash(key) in _read_used_hashes():
        return False, "这个密钥已经在本机使用过"

    return True, "授权有效"


def consume_key(key):
    hashes = _read_used_hashes()
    hashes.add(_key_hash(key))
    _write_used_hashes(hashes)


def has_activation():
    path = activation_path()
    if not path.exists():
        return False
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return False
    return data.get("activated") is True


def save_activation(key):
    path = activation_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    consume_key(key)
    path.write_text(
        json.dumps(
            {
                "activated": True,
                "license_hash": _key_hash(key),
                "activated_at": datetime.now(timezone.utc).isoformat(),
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
