import ctypes
import json
import os
from ctypes import wintypes
from pathlib import Path


APP_NAME = "LiveAutoClipper"
FILE_HEADER = b"LAC1"
CRYPTPROTECT_UI_FORBIDDEN = 0x01


class DataBlob(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_byte))]


def _blob_from_bytes(value):
    buffer = ctypes.create_string_buffer(value)
    blob = DataBlob(len(value), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_byte)))
    return blob, buffer


def _crypt_protect(value):
    if os.name != "nt":
        raise OSError("Windows DPAPI is required")
    input_blob, input_buffer = _blob_from_bytes(value)
    output_blob = DataBlob()
    description = "LiveAutoClipper credentials"
    success = ctypes.windll.crypt32.CryptProtectData(
        ctypes.byref(input_blob),
        description,
        None,
        None,
        None,
        CRYPTPROTECT_UI_FORBIDDEN,
        ctypes.byref(output_blob),
    )
    if not success:
        raise ctypes.WinError()
    try:
        return ctypes.string_at(output_blob.pbData, output_blob.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(output_blob.pbData)
        del input_buffer


def _crypt_unprotect(value):
    if os.name != "nt":
        raise OSError("Windows DPAPI is required")
    input_blob, input_buffer = _blob_from_bytes(value)
    output_blob = DataBlob()
    success = ctypes.windll.crypt32.CryptUnprotectData(
        ctypes.byref(input_blob),
        None,
        None,
        None,
        None,
        CRYPTPROTECT_UI_FORBIDDEN,
        ctypes.byref(output_blob),
    )
    if not success:
        raise ctypes.WinError()
    try:
        return ctypes.string_at(output_blob.pbData, output_blob.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(output_blob.pbData)
        del input_buffer


def default_store_path():
    base = Path(os.environ.get("APPDATA", str(Path.home())))
    return base / APP_NAME / "credentials.dat"


class CredentialStore:
    def __init__(self, path=None):
        self.path = Path(path) if path else default_store_path()

    def load(self):
        if not self.path.exists():
            return {}
        payload = self.path.read_bytes()
        if not payload.startswith(FILE_HEADER):
            raise ValueError("Credential store format is invalid")
        decrypted = _crypt_unprotect(payload[len(FILE_HEADER):])
        data = json.loads(decrypted.decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError("Credential store content is invalid")
        return {str(key): str(value) for key, value in data.items() if value is not None}

    def save(self, values):
        cleaned = {str(key): str(value) for key, value in values.items() if str(value)}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        plaintext = json.dumps(cleaned, ensure_ascii=False, sort_keys=True).encode("utf-8")
        payload = FILE_HEADER + _crypt_protect(plaintext)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_bytes(payload)
        temporary.replace(self.path)

    def set(self, field, value):
        values = self.load()
        if value:
            values[field] = value
        else:
            values.pop(field, None)
        self.save(values)

