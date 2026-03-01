import hashlib
import io
import os
import re
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

import aiofiles
import aiofiles.os

# python-magic-bin installs libmagic.dll into magic/libmagic/ but python-magic's
# loader.py doesn't search that directory. Add it to DLL search paths on Windows.
if sys.platform in ("win32", "cygwin"):
    import importlib.util as _ilu
    _spec = _ilu.find_spec("magic")
    if _spec and _spec.submodule_search_locations:
        _dll_dir = os.path.join(_spec.submodule_search_locations[0], "libmagic")
        if os.path.isdir(_dll_dir):
            os.add_dll_directory(_dll_dir)
            os.environ["PATH"] = _dll_dir + os.pathsep + os.environ.get("PATH", "")

import magic  # noqa: E402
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


def validate_mime_type(file_bytes: bytes, filename: str) -> str:
    """Detect MIME type from file content (magic bytes) and validate."""
    detected = magic.from_buffer(file_bytes[:8192], mime=True)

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
