"""Private document storage: files live under opaque keys on disk and are only reachable through the API (no public path)."""

import hashlib
import os
import uuid

from .audit import Refusal
from .config import settings

ALLOWED = {
    ".pdf": ("application/pdf", lambda b: b.startswith(b"%PDF")),
    ".docx": ("application/vnd.openxmlformats-officedocument.wordprocessingml.document", lambda b: b.startswith(b"PK")),
}


def validate(file_name: str, data: bytes) -> str:
    ext = os.path.splitext(file_name.lower())[1]
    if ext not in ALLOWED:
        raise Refusal(422, "VALIDATION_ERROR", "Unsupported file type: only PDF and DOCX are accepted")
    if not data:
        raise Refusal(422, "VALIDATION_ERROR", "The file is empty")
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise Refusal(422, "VALIDATION_ERROR", f"The file is larger than {settings.max_upload_mb} MB")
    mime, magic = ALLOWED[ext]
    if not magic(data):
        raise Refusal(422, "VALIDATION_ERROR", "The file content does not match its type")
    return mime


def save(data: bytes) -> tuple[str, str]:
    os.makedirs(settings.storage_dir, exist_ok=True)
    key = uuid.uuid4().hex
    path = os.path.join(settings.storage_dir, key)
    with open(path, "xb") as f:
        f.write(data)
    return key, hashlib.sha256(data).hexdigest()


def read(key: str) -> bytes:
    if not key.isalnum():
        raise Refusal(404, "NOT_FOUND", "File not found")
    try:
        with open(os.path.join(settings.storage_dir, key), "rb") as f:
            return f.read()
    except FileNotFoundError:
        raise Refusal(404, "NOT_FOUND", "File not found") from None
