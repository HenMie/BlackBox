import hashlib
import importlib
import importlib.util
import io
import os
import re
import sys
import uuid
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path, PurePosixPath

import aiofiles
import aiofiles.os
from fastapi import UploadFile
from PIL import Image

from app.config import get_settings

settings = get_settings()

Image.MAX_IMAGE_PIXELS = 178_956_970  # ~13400x13400, Pillow default

DANGEROUS_EXTENSIONS = {".exe", ".bat", ".cmd", ".com", ".scr", ".pif", ".msi", ".dll", ".sys"}

_SAFE_FILENAME_RE = re.compile(r"[^\w\.\-]", re.ASCII)


def _sanitize_filename(filename: str) -> str:
    """Strip path components and replace unsafe characters."""
    name = PurePosixPath(filename).name
    name = Path(name).name
    name = _SAFE_FILENAME_RE.sub("_", name)
    return name or "unnamed"


def _configure_windows_magic_path() -> None:
    if sys.platform not in ("win32", "cygwin"):
        return
    spec = importlib.util.find_spec("magic")
    if not spec or not spec.submodule_search_locations:
        return
    dll_dir = os.path.join(spec.submodule_search_locations[0], "libmagic")
    if not os.path.isdir(dll_dir):
        return
    os.add_dll_directory(dll_dir)
    os.environ["PATH"] = dll_dir + os.pathsep + os.environ.get("PATH", "")


@lru_cache
def _load_magic_module():
    _configure_windows_magic_path()
    try:
        return importlib.import_module("magic")
    except ImportError as exc:
        raise RuntimeError(
            "libmagic is required for media MIME detection. "
            "Install the system libmagic package before using media upload features."
        ) from exc


def _detect_mime_type(file_bytes: bytes) -> str:
    magic_module = _load_magic_module()
    return magic_module.from_buffer(file_bytes[:8192], mime=True)


def validate_mime_type(file_bytes: bytes, filename: str) -> str:
    """Detect MIME type from file content (magic bytes) and validate."""
    detected = _detect_mime_type(file_bytes)

    suffix = Path(_sanitize_filename(filename)).suffix.lower()
    if suffix in DANGEROUS_EXTENSIONS:
        raise ValueError(f"File type not allowed: {suffix}")

    allowed = any(detected.startswith(prefix) for prefix in settings.ALLOWED_MIME_PREFIXES)
    if not allowed:
        raise ValueError(f"File type not allowed: {detected}")

    return detected


def compute_checksum(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def get_image_dimensions(data: bytes, mime_type: str) -> tuple[int | None, int | None]:
    if not mime_type.startswith("image/"):
        return None, None
    try:
        img = Image.open(io.BytesIO(data))
        img.verify()
        return img.size
    except Exception:
        return None, None


def build_storage_path(user_id: uuid.UUID, filename: str) -> str:
    """Build relative storage path: uploads/{user_id}/{year}/{month}/{filename}"""
    now = datetime.now(timezone.utc)
    safe_name = f"{uuid.uuid4().hex[:8]}_{_sanitize_filename(filename)}"
    return f"uploads/{user_id}/{now.year}/{now.month:02d}/{safe_name}"


def resolve_storage_path(relative_path: str) -> Path:
    """Resolve a relative storage path and enforce STORAGE_PATH boundary."""
    storage_root = Path(settings.STORAGE_PATH).resolve()
    resolved = (storage_root / relative_path).resolve()
    if not resolved.is_relative_to(storage_root):
        raise ValueError("Invalid storage path")
    return resolved


async def save_file(relative_path: str, data: bytes) -> Path:
    """Save file data to local storage, return the absolute path."""
    full_path = resolve_storage_path(relative_path)

    full_path.parent.mkdir(parents=True, exist_ok=True)

    async with aiofiles.open(full_path, "wb") as f:
        await f.write(data)

    return full_path


async def delete_file(relative_path: str) -> None:
    full_path = resolve_storage_path(relative_path)
    try:
        await aiofiles.os.remove(str(full_path))
    except FileNotFoundError:
        pass


async def read_upload(upload: UploadFile) -> bytes:
    """Read upload file with size limit enforcement."""
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    data = await upload.read()
    if len(data) > max_bytes:
        raise ValueError(f"File exceeds maximum size of {settings.MAX_UPLOAD_SIZE_MB}MB")
    return data
