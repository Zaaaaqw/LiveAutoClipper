import base64
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey


APP_NAME = "LiveAutoClipper"
LICENSE_VERSION = "v3"
# Ed25519 public key (raw, base64). Clients can only verify keys; signing requires the private key,
# which lives solely next to the administrator's key generator and is never committed or shipped.
LICENSE_PUBLIC_KEY = "mszX0gOE+geJTwTEsrEgp+E6dS4xU9B4zplrtrrsQRw="
PRIVATE_KEY_ENV = "LIVEAUTO_LICENSE_PRIVATE_KEY_FILE"
PRIVATE_KEY_FILENAME = "license_private_key.pem"


def _storage_dir():
    base = Path(os.environ.get("APPDATA", str(Path.home())))
    return base / APP_NAME


def activation_path():
    return _storage_dir() / "activation.json"


def used_keys_path():
    return _storage_dir() / "used_keys.json"


def _key_hash(key):
    return hashlib.sha256(key.strip().encode("utf-8")).hexdigest()


def _b64encode(data):
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _b64decode(text):
    text = text.strip()
    return base64.urlsafe_b64decode((text + "=" * (-len(text) % 4)).encode("ascii"))


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _public_key():
    return Ed25519PublicKey.from_public_bytes(base64.b64decode(LICENSE_PUBLIC_KEY))


def private_key_path():
    configured = os.environ.get(PRIVATE_KEY_ENV, "").strip()
    if configured:
        return Path(configured)
    base = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
    return base / PRIVATE_KEY_FILENAME


def _load_private_key():
    path = private_key_path()
    if not path.is_file():
        raise RuntimeError(f"找不到授权私钥文件：{path}")
    key = serialization.load_pem_private_key(path.read_bytes(), password=None)
    if not isinstance(key, Ed25519PrivateKey):
        raise RuntimeError("授权私钥类型错误，需要 Ed25519 私钥")
    return key


def create_key_pair(path):
    """Write a new Ed25519 private key to *path* and return the base64 public key to embed."""
    path = Path(path)
    if path.exists():
        raise FileExistsError(f"私钥文件已存在，拒绝覆盖：{path}")
    key = Ed25519PrivateKey.generate()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    raw = key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return base64.b64encode(raw).decode("ascii")


def generate_license_key(expires="never", note="", private_key=None):
    payload = {
        "app": APP_NAME,
        "version": LICENSE_VERSION,
        "license_id": uuid4().hex,
        "issued_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "expires": expires,
        "note": note,
    }
    signature = (private_key or _load_private_key()).sign(_canonical(payload))
    return _b64encode(_canonical({"payload": payload, "signature": _b64encode(signature)}))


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
        token = json.loads(_b64decode(key).decode("utf-8"))
        payload = token["payload"]
        encoded_signature = token["signature"]
        if not isinstance(payload, dict) or not isinstance(encoded_signature, str):
            raise ValueError
    except Exception:
        return False, "密钥格式不正确"

    if payload.get("app") != APP_NAME or payload.get("version") != LICENSE_VERSION:
        return False, "密钥不属于当前软件版本，请联系管理员获取新版密钥"
    try:
        _public_key().verify(_b64decode(encoded_signature), _canonical(payload))
    except (InvalidSignature, ValueError):
        return False, "密钥签名无效"

    expires = payload.get("expires", "never")
    if expires != "never":
        try:
            end = datetime.fromisoformat(expires)
        except Exception:
            return False, "密钥到期时间格式错误"
        if end.tzinfo is None:
            end = end.replace(tzinfo=timezone.utc)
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
    if not isinstance(data, dict) or data.get("activated") is not True:
        return False
    key = data.get("license_key")
    if not isinstance(key, str):
        return False
    ok, _ = validate_license_key(key, check_used=False)
    return ok


def save_activation(key):
    key = key.strip()
    path = activation_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    consume_key(key)
    path.write_text(
        json.dumps(
            {
                "activated": True,
                "license_key": key,
                "license_hash": _key_hash(key),
                "activated_at": datetime.now(timezone.utc).isoformat(),
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
