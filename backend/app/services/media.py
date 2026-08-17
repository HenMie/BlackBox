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
from app.models.media import MediaAsset
from app.services.rust_candidate_write import (
    CandidateWriteClientError,
    create_candidate_media_asset,
    create_candidate_media_upload,
    delete_candidate_media_asset,
    delete_candidate_media_file,
    delete_candidate_media_upload,
    link_candidate_message_media,
    list_candidate_media_assets,
    lookup_candidate_media_asset,
    materialize_candidate_media_storage_path,
    probe_candidate_media_file_visibility,
    rust_candidate_write_enabled,
    validate_candidate_media_upload_public_route_candidate,
    validate_candidate_message_media_owner_gate,
    write_candidate_media_file,
)

settings = get_settings()

Image.MAX_IMAGE_PIXELS = 178_956_970  # ~13400x13400, Pillow default

DANGEROUS_EXTENSIONS = {".exe", ".bat", ".cmd", ".com", ".scr", ".pif", ".msi", ".dll", ".sys"}

_SAFE_FILENAME_RE = re.compile(r"[^\w\.\-]", re.ASCII)


def _mime_type_allowed(mime_type: str, allowed_mime_prefixes: list[str]) -> bool:
    return any(mime_type.startswith(prefix) for prefix in allowed_mime_prefixes)


def _reject_dangerous_extension(filename: str) -> None:
    suffix = Path(_sanitize_filename(filename)).suffix.lower()
    if suffix in DANGEROUS_EXTENSIONS:
        raise ValueError(f"File type not allowed: {suffix}")


def _validate_detected_mime_type(
    detected_mime_type: str,
    allowed_mime_prefixes: list[str],
) -> None:
    if not _mime_type_allowed(detected_mime_type, allowed_mime_prefixes):
        raise ValueError(f"File type not allowed: {detected_mime_type}")


def validate_media_metadata(
    *,
    filename: str,
    detected_mime_type: str,
    allowed_mime_prefixes: list[str] | None = None,
) -> None:
    """Validate upload filename and detected MIME metadata shared with Rust prep."""
    prefixes = (
        list(settings.ALLOWED_MIME_PREFIXES)
        if allowed_mime_prefixes is None
        else allowed_mime_prefixes
    )
    _reject_dangerous_extension(filename)
    _validate_detected_mime_type(detected_mime_type, prefixes)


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
    validate_media_metadata(filename=filename, detected_mime_type=detected)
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


def _raise_candidate_storage_path_response_error() -> None:
    raise CandidateWriteClientError(
        "Rust media storage-path response validation failed",
        status_code=502,
        body={"error": "Rust media storage-path response validation failed"},
    )


def _candidate_storage_path_matches_user(
    storage_path: str,
    expected_user_id: uuid.UUID,
    expected_filename: str,
) -> bool:
    parts = storage_path.split("/")
    path = PurePosixPath(storage_path)
    if path.is_absolute() or len(parts) != 5:
        return False
    if parts[0] != "uploads" or parts[1] != str(expected_user_id):
        return False
    year, month, filename = parts[2], parts[3], parts[4]
    if not re.fullmatch(r"\d{4}", year) or not re.fullmatch(r"\d{2}", month):
        return False
    if not 1 <= int(month) <= 12:
        return False
    expected_safe_name = _sanitize_filename(expected_filename)
    expected_filename_pattern = rf"[0-9a-f]{{8}}_{re.escape(expected_safe_name)}"
    return re.fullmatch(expected_filename_pattern, filename) is not None


def _validate_candidate_storage_path(
    payload: dict[str, object],
    *,
    expected_user_id: uuid.UUID,
    expected_filename: str,
) -> str:
    if set(payload.keys()) != {"storage_path"}:
        _raise_candidate_storage_path_response_error()
    storage_path = payload["storage_path"]
    if (
        not isinstance(storage_path, str)
        or not storage_path
        or not _candidate_storage_path_matches_user(
            storage_path,
            expected_user_id,
            expected_filename,
        )
    ):
        _raise_candidate_storage_path_response_error()
    return storage_path


def _candidate_media_file_response_error(operation: str) -> CandidateWriteClientError:
    message = f"Rust media file {operation} response validation failed"
    return CandidateWriteClientError(
        message,
        status_code=502,
        body={"error": message},
    )


def _is_strict_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_non_nil_uuid(value: uuid.UUID) -> bool:
    return value.int != 0


def _validate_candidate_media_file_write(
    payload: dict[str, object],
    *,
    expected_storage_path: str,
    expected_bytes_written: int,
) -> int:
    if set(payload.keys()) != {"storage_path", "bytes_written"}:
        raise _candidate_media_file_response_error("write")
    if payload["storage_path"] != expected_storage_path:
        raise _candidate_media_file_response_error("write")
    bytes_written = payload["bytes_written"]
    if (
        not _is_strict_int(bytes_written)
        or bytes_written < 0
        or bytes_written != expected_bytes_written
    ):
        raise _candidate_media_file_response_error("write")
    return bytes_written


def _validate_candidate_media_file_delete(
    payload: dict[str, object],
    *,
    expected_storage_path: str,
) -> bool:
    if set(payload.keys()) != {"storage_path", "deleted"}:
        raise _candidate_media_file_response_error("delete")
    if payload["storage_path"] != expected_storage_path:
        raise _candidate_media_file_response_error("delete")
    deleted = payload["deleted"]
    if not isinstance(deleted, bool):
        raise _candidate_media_file_response_error("delete")
    return deleted


def _validate_candidate_media_file_visibility(
    payload: dict[str, object],
    *,
    expected_storage_path: str,
) -> dict[str, object]:
    expected_keys = {"storage_path", "exists", "is_file", "byte_size"}
    if set(payload.keys()) != expected_keys:
        raise _candidate_media_file_response_error("visibility")
    if not isinstance(payload["storage_path"], str) or not isinstance(payload["exists"], bool):
        raise _candidate_media_file_response_error("visibility")
    if payload["storage_path"] != expected_storage_path:
        raise _candidate_media_file_response_error("visibility")
    if not isinstance(payload["is_file"], bool):
        raise _candidate_media_file_response_error("visibility")
    byte_size = payload["byte_size"]
    if payload["exists"] and payload["is_file"] and byte_size is None:
        raise _candidate_media_file_response_error("visibility")
    if byte_size is not None and (not _is_strict_int(byte_size) or byte_size < 0):
        raise _candidate_media_file_response_error("visibility")
    if not payload["is_file"] and byte_size is not None:
        raise _candidate_media_file_response_error("visibility")
    return payload


def _validate_candidate_media_asset_payload(payload: dict[str, object]) -> dict[str, object]:
    expected_keys = {
        "id",
        "user_id",
        "filename",
        "storage_path",
        "mime_type",
        "file_size",
        "checksum",
        "width",
        "height",
        "created_at",
    }
    if set(payload.keys()) != expected_keys:
        raise CandidateWriteClientError(
            "Rust media asset response validation failed",
            status_code=502,
            body={"error": "Rust media asset response validation failed"},
        )
    if not isinstance(payload["id"], str):
        raise CandidateWriteClientError(
            "Rust media asset response validation failed",
            status_code=502,
            body={"error": "Rust media asset response validation failed"},
        )
    if not isinstance(payload["user_id"], str):
        raise CandidateWriteClientError(
            "Rust media asset response validation failed",
            status_code=502,
            body={"error": "Rust media asset response validation failed"},
        )
    if not all(
        isinstance(payload[key], str)
        for key in ("filename", "storage_path", "mime_type", "checksum", "created_at")
    ):
        raise CandidateWriteClientError(
            "Rust media asset response validation failed",
            status_code=502,
            body={"error": "Rust media asset response validation failed"},
        )
    if not _is_strict_int(payload["file_size"]) or payload["file_size"] < 0:
        raise CandidateWriteClientError(
            "Rust media asset response validation failed",
            status_code=502,
            body={"error": "Rust media asset response validation failed"},
        )
    for dimension in ("width", "height"):
        value = payload[dimension]
        if value is not None and (not _is_strict_int(value) or value < 0):
            raise CandidateWriteClientError(
                "Rust media asset response validation failed",
                status_code=502,
                body={"error": "Rust media asset response validation failed"},
            )
    try:
        asset_id = uuid.UUID(payload["id"])
        user_id = uuid.UUID(payload["user_id"])
        datetime.fromisoformat(payload["created_at"].replace("Z", "+00:00"))
    except ValueError:
        raise CandidateWriteClientError(
            "Rust media asset response validation failed",
            status_code=502,
            body={"error": "Rust media asset response validation failed"},
        ) from None
    if not _is_non_nil_uuid(asset_id) or not _is_non_nil_uuid(user_id):
        raise CandidateWriteClientError(
            "Rust media asset response validation failed",
            status_code=502,
            body={"error": "Rust media asset response validation failed"},
        )
    return payload


def _candidate_media_asset_matches_expected(
    payload: dict[str, object],
    *,
    expected_user_id: uuid.UUID,
    expected_filename: str,
    expected_storage_path: str,
    expected_mime_type: str,
    expected_file_size: int,
    expected_checksum: str,
    expected_width: int | None,
    expected_height: int | None,
) -> bool:
    return (
        uuid.UUID(str(payload["user_id"])) == expected_user_id
        and payload["filename"] == expected_filename
        and payload["storage_path"] == expected_storage_path
        and payload["mime_type"] == expected_mime_type
        and payload["file_size"] == expected_file_size
        and payload["checksum"] == expected_checksum
        and payload["width"] == expected_width
        and payload["height"] == expected_height
    )


def _validate_candidate_media_asset_create(
    payload: dict[str, object],
    *,
    expected_user_id: uuid.UUID,
    expected_filename: str,
    expected_storage_path: str,
    expected_mime_type: str,
    expected_file_size: int,
    expected_checksum: str,
    expected_width: int | None,
    expected_height: int | None,
) -> uuid.UUID:
    try:
        asset = _validate_candidate_media_asset_payload(payload)
        if not _candidate_media_asset_matches_expected(
            asset,
            expected_user_id=expected_user_id,
            expected_filename=expected_filename,
            expected_storage_path=expected_storage_path,
            expected_mime_type=expected_mime_type,
            expected_file_size=expected_file_size,
            expected_checksum=expected_checksum,
            expected_width=expected_width,
            expected_height=expected_height,
        ):
            raise CandidateWriteClientError(
                "Rust media asset response validation failed",
                status_code=502,
                body={"error": "Rust media asset response validation failed"},
            )
        return uuid.UUID(asset["id"])
    except CandidateWriteClientError as exc:
        raise CandidateWriteClientError(
            "Rust media asset create response validation failed",
            status_code=502,
            body={"error": "Rust media asset create response validation failed"},
        ) from exc


def _validate_candidate_media_asset_delete(
    payload: dict[str, object],
    *,
    expected_asset_id: uuid.UUID,
    expected_storage_path: str,
) -> bool:
    if set(payload.keys()) != {"asset_id", "storage_path", "asset_deleted"}:
        raise CandidateWriteClientError(
            "Rust media asset delete response validation failed",
            status_code=502,
            body={"error": "Rust media asset delete response validation failed"},
        )
    if not isinstance(payload["asset_id"], str) or not isinstance(payload["storage_path"], str):
        raise CandidateWriteClientError(
            "Rust media asset delete response validation failed",
            status_code=502,
            body={"error": "Rust media asset delete response validation failed"},
        )
    if not isinstance(payload["asset_deleted"], bool):
        raise CandidateWriteClientError(
            "Rust media asset delete response validation failed",
            status_code=502,
            body={"error": "Rust media asset delete response validation failed"},
        )
    try:
        asset_id = uuid.UUID(payload["asset_id"])
    except ValueError:
        raise CandidateWriteClientError(
            "Rust media asset delete response validation failed",
            status_code=502,
            body={"error": "Rust media asset delete response validation failed"},
        ) from None
    if (
        not _is_non_nil_uuid(asset_id)
        or not _is_non_nil_uuid(expected_asset_id)
        or asset_id != expected_asset_id
        or payload["storage_path"] != expected_storage_path
    ):
        raise CandidateWriteClientError(
            "Rust media asset delete response validation failed",
            status_code=502,
            body={"error": "Rust media asset delete response validation failed"},
        )
    return payload["asset_deleted"]


def _validate_candidate_media_asset_list(
    payload: dict[str, object],
    *,
    expected_user_id: uuid.UUID,
) -> list[dict[str, object]]:
    if set(payload.keys()) != {"assets"}:
        raise CandidateWriteClientError(
            "Rust media asset list response validation failed",
            status_code=502,
            body={"error": "Rust media asset list response validation failed"},
        )
    assets = payload["assets"]
    if not isinstance(assets, list):
        raise CandidateWriteClientError(
            "Rust media asset list response validation failed",
            status_code=502,
            body={"error": "Rust media asset list response validation failed"},
        )
    validated: list[dict[str, object]] = []
    for asset in assets:
        if not isinstance(asset, dict):
            raise CandidateWriteClientError(
                "Rust media asset list response validation failed",
                status_code=502,
                body={"error": "Rust media asset list response validation failed"},
            )
        try:
            validated_asset = _validate_candidate_media_asset_payload(asset)
        except CandidateWriteClientError as exc:
            raise CandidateWriteClientError(
                "Rust media asset list response validation failed",
                status_code=502,
                body={"error": "Rust media asset list response validation failed"},
            ) from exc
        if uuid.UUID(str(validated_asset["user_id"])) != expected_user_id:
            raise CandidateWriteClientError(
                "Rust media list returned asset owner mismatch",
                status_code=502,
                body={"error": "Rust media list returned asset owner mismatch"},
            )
        validated.append(validated_asset)
    return validated


def _validate_candidate_media_asset_lookup(
    payload: dict[str, object] | None,
    *,
    expected_asset_id: uuid.UUID,
) -> dict[str, object] | None:
    if payload is None:
        return None
    try:
        asset = _validate_candidate_media_asset_payload(payload)
        if uuid.UUID(str(asset["id"])) != expected_asset_id:
            raise CandidateWriteClientError(
                "Rust media asset response validation failed",
                status_code=502,
                body={"error": "Rust media asset response validation failed"},
            )
        return asset
    except CandidateWriteClientError as exc:
        raise CandidateWriteClientError(
            "Rust media asset lookup response validation failed",
            status_code=502,
            body={"error": "Rust media asset lookup response validation failed"},
        ) from exc


def _media_asset_from_candidate_payload(payload: dict[str, object]) -> MediaAsset:
    asset = MediaAsset()
    asset.id = uuid.UUID(str(payload["id"]))
    asset.user_id = uuid.UUID(str(payload["user_id"]))
    asset.filename = str(payload["filename"])
    asset.storage_path = str(payload["storage_path"])
    asset.mime_type = str(payload["mime_type"])
    asset.file_size = int(payload["file_size"])
    asset.checksum = str(payload["checksum"])
    asset.width = payload["width"] if payload["width"] is None else int(payload["width"])
    asset.height = payload["height"] if payload["height"] is None else int(payload["height"])
    created_at = str(payload["created_at"])
    asset.created_at = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
    return asset


def _validate_candidate_media_upload_public_route_candidate(
    payload: dict[str, object],
    *,
    expected_user_id: uuid.UUID,
    expected_storage_path: str,
    expected_mime_type: str,
) -> bool:
    expected_keys = {"user_id", "storage_path", "mime_type", "public_route_candidate_valid"}
    if set(payload.keys()) != expected_keys:
        raise CandidateWriteClientError(
            "Rust media upload public-route candidate validation response failed",
            status_code=502,
            body={"error": "Rust media upload public-route candidate validation response failed"},
        )
    if not isinstance(payload["user_id"], str):
        raise CandidateWriteClientError(
            "Rust media upload public-route candidate validation response failed",
            status_code=502,
            body={"error": "Rust media upload public-route candidate validation response failed"},
        )
    if not isinstance(payload["storage_path"], str) or not isinstance(payload["mime_type"], str):
        raise CandidateWriteClientError(
            "Rust media upload public-route candidate validation response failed",
            status_code=502,
            body={"error": "Rust media upload public-route candidate validation response failed"},
        )
    if not isinstance(payload["public_route_candidate_valid"], bool):
        raise CandidateWriteClientError(
            "Rust media upload public-route candidate validation response failed",
            status_code=502,
            body={"error": "Rust media upload public-route candidate validation response failed"},
        )
    try:
        user_id = uuid.UUID(payload["user_id"])
    except ValueError:
        raise CandidateWriteClientError(
            "Rust media upload public-route candidate validation response failed",
            status_code=502,
            body={"error": "Rust media upload public-route candidate validation response failed"},
        ) from None
    if (
        user_id != expected_user_id
        or payload["storage_path"] != expected_storage_path
        or payload["mime_type"] != expected_mime_type
    ):
        raise CandidateWriteClientError(
            "Rust media upload public-route candidate validation response failed",
            status_code=502,
            body={"error": "Rust media upload public-route candidate validation response failed"},
        )
    return payload["public_route_candidate_valid"]


def _validate_candidate_media_upload_create(
    payload: dict[str, object],
    *,
    expected_user_id: uuid.UUID,
    expected_filename: str,
    expected_storage_path: str,
    expected_mime_type: str,
    expected_file_size: int,
    expected_checksum: str,
    expected_width: int | None,
    expected_height: int | None,
) -> dict[str, object]:
    if set(payload.keys()) != {"asset", "bytes_written", "rollback_on_db_failure"}:
        raise CandidateWriteClientError(
            "Rust media upload create response validation failed",
            status_code=502,
            body={"error": "Rust media upload create response validation failed"},
        )
    asset = payload["asset"]
    bytes_written = payload["bytes_written"]
    rollback = payload["rollback_on_db_failure"]
    if (
        not isinstance(asset, dict)
        or not _is_strict_int(bytes_written)
        or bytes_written < 0
        or bytes_written != expected_file_size
        or rollback is not True
    ):
        raise CandidateWriteClientError(
            "Rust media upload create response validation failed",
            status_code=502,
            body={"error": "Rust media upload create response validation failed"},
        )
    try:
        validated_asset = _validate_candidate_media_asset_payload(asset)
        if not _candidate_media_asset_matches_expected(
            validated_asset,
            expected_user_id=expected_user_id,
            expected_filename=expected_filename,
            expected_storage_path=expected_storage_path,
            expected_mime_type=expected_mime_type,
            expected_file_size=expected_file_size,
            expected_checksum=expected_checksum,
            expected_width=expected_width,
            expected_height=expected_height,
        ):
            raise CandidateWriteClientError(
                "Rust media asset response validation failed",
                status_code=502,
                body={"error": "Rust media asset response validation failed"},
            )
        return validated_asset
    except CandidateWriteClientError as exc:
        raise CandidateWriteClientError(
            "Rust media upload create response validation failed",
            status_code=502,
            body={"error": "Rust media upload create response validation failed"},
        ) from exc


def _validate_candidate_media_upload_delete(
    payload: dict[str, object],
    *,
    expected_asset_id: uuid.UUID,
    expected_storage_path: str,
) -> bool:
    if set(payload.keys()) != {"asset", "file_deleted"}:
        raise CandidateWriteClientError(
            "Rust media upload delete response validation failed",
            status_code=502,
            body={"error": "Rust media upload delete response validation failed"},
        )
    asset = payload["asset"]
    file_deleted = payload["file_deleted"]
    if not isinstance(asset, dict) or not isinstance(file_deleted, bool):
        raise CandidateWriteClientError(
            "Rust media upload delete response validation failed",
            status_code=502,
            body={"error": "Rust media upload delete response validation failed"},
        )
    if set(asset.keys()) != {"asset_id", "storage_path", "asset_deleted"}:
        raise CandidateWriteClientError(
            "Rust media upload delete response validation failed",
            status_code=502,
            body={"error": "Rust media upload delete response validation failed"},
        )
    if not isinstance(asset["asset_id"], str) or not isinstance(asset["storage_path"], str):
        raise CandidateWriteClientError(
            "Rust media upload delete response validation failed",
            status_code=502,
            body={"error": "Rust media upload delete response validation failed"},
        )
    asset_deleted = asset["asset_deleted"]
    if not isinstance(asset_deleted, bool):
        raise CandidateWriteClientError(
            "Rust media upload delete response validation failed",
            status_code=502,
            body={"error": "Rust media upload delete response validation failed"},
        )
    try:
        asset_id = uuid.UUID(asset["asset_id"])
    except ValueError:
        raise CandidateWriteClientError(
            "Rust media upload delete response validation failed",
            status_code=502,
            body={"error": "Rust media upload delete response validation failed"},
        ) from None
    if (
        not _is_non_nil_uuid(asset_id)
        or not _is_non_nil_uuid(expected_asset_id)
        or asset_id != expected_asset_id
        or asset["storage_path"] != expected_storage_path
    ):
        raise CandidateWriteClientError(
            "Rust media upload delete response validation failed",
            status_code=502,
            body={"error": "Rust media upload delete response validation failed"},
        )
    return asset_deleted and file_deleted


def _validate_candidate_message_media_owner_gate(
    payload: dict[str, object],
    *,
    expected_user_id: uuid.UUID,
    expected_message_id: uuid.UUID,
    expected_media_asset_id: uuid.UUID,
) -> bool:
    if set(payload.keys()) != {"user_id", "message_id", "media_asset_id", "same_user_owner"}:
        raise CandidateWriteClientError(
            "Rust message media owner-gate response validation failed",
            status_code=502,
            body={"error": "Rust message media owner-gate response validation failed"},
        )
    if not all(isinstance(payload[key], str) for key in ("user_id", "message_id", "media_asset_id")):
        raise CandidateWriteClientError(
            "Rust message media owner-gate response validation failed",
            status_code=502,
            body={"error": "Rust message media owner-gate response validation failed"},
        )
    if not isinstance(payload["same_user_owner"], bool):
        raise CandidateWriteClientError(
            "Rust message media owner-gate response validation failed",
            status_code=502,
            body={"error": "Rust message media owner-gate response validation failed"},
        )
    try:
        user_id = uuid.UUID(payload["user_id"])
        message_id = uuid.UUID(payload["message_id"])
        media_asset_id = uuid.UUID(payload["media_asset_id"])
    except ValueError:
        raise CandidateWriteClientError(
            "Rust message media owner-gate response validation failed",
            status_code=502,
            body={"error": "Rust message media owner-gate response validation failed"},
        ) from None
    if (
        not _is_non_nil_uuid(user_id)
        or not _is_non_nil_uuid(expected_user_id)
        or not _is_non_nil_uuid(message_id)
        or not _is_non_nil_uuid(expected_message_id)
        or not _is_non_nil_uuid(media_asset_id)
        or not _is_non_nil_uuid(expected_media_asset_id)
        or user_id != expected_user_id
        or message_id != expected_message_id
        or media_asset_id != expected_media_asset_id
    ):
        raise CandidateWriteClientError(
            "Rust message media owner-gate response validation failed",
            status_code=502,
            body={"error": "Rust message media owner-gate response validation failed"},
        )
    return payload["same_user_owner"]


def _validate_candidate_message_media_link(
    payload: dict[str, object],
    *,
    expected_message_id: uuid.UUID,
    expected_media_asset_id: uuid.UUID,
    expected_display_order: int,
) -> uuid.UUID:
    expected_keys = {
        "id",
        "message_id",
        "media_asset_id",
        "display_order",
        "created_at",
    }
    if set(payload.keys()) != expected_keys:
        raise CandidateWriteClientError(
            "Rust message media link response validation failed",
            status_code=502,
            body={"error": "Rust message media link response validation failed"},
        )
    link_id = payload["id"]
    if (
        not isinstance(link_id, str)
        or not isinstance(payload["message_id"], str)
        or not isinstance(payload["media_asset_id"], str)
        or not _is_strict_int(payload["display_order"])
        or not isinstance(payload["created_at"], str)
    ):
        raise CandidateWriteClientError(
            "Rust message media link response validation failed",
            status_code=502,
            body={"error": "Rust message media link response validation failed"},
        )
    try:
        created_id = uuid.UUID(link_id)
        message_id = uuid.UUID(payload["message_id"])
        media_asset_id = uuid.UUID(payload["media_asset_id"])
        datetime.fromisoformat(payload["created_at"].replace("Z", "+00:00"))
    except ValueError:
        raise CandidateWriteClientError(
            "Rust message media link response validation failed",
            status_code=502,
            body={"error": "Rust message media link response validation failed"},
        ) from None
    if (
        not _is_non_nil_uuid(created_id)
        or not _is_non_nil_uuid(message_id)
        or not _is_non_nil_uuid(media_asset_id)
    ):
        raise CandidateWriteClientError(
            "Rust message media link response validation failed",
            status_code=502,
            body={"error": "Rust message media link response validation failed"},
        )
    if (
        message_id != expected_message_id
        or media_asset_id != expected_media_asset_id
        or payload["display_order"] != expected_display_order
    ):
        raise CandidateWriteClientError(
            "Rust message media link response validation failed",
            status_code=502,
            body={"error": "Rust message media link response validation failed"},
        )
    return created_id


async def build_storage_path_for_runtime(
    user_id: uuid.UUID,
    filename: str,
    detected_mime_type: str | None = None,
) -> str:
    """Build upload/media storage path, delegating only path materialization to Rust when enabled."""
    if not rust_candidate_write_enabled():
        return build_storage_path(user_id, filename)
    if detected_mime_type is None:
        raise CandidateWriteClientError(
            "Rust media storage-path request missing detected mime type",
            status_code=502,
            body={"error": "Rust media storage-path request missing detected mime type"},
        )
    payload = await materialize_candidate_media_storage_path(
        user_id=user_id,
        filename=filename,
        detected_mime_type=detected_mime_type,
        allowed_mime_prefixes=list(settings.ALLOWED_MIME_PREFIXES),
    )
    return _validate_candidate_storage_path(
        payload,
        expected_user_id=user_id,
        expected_filename=filename,
    )


async def write_file_for_candidate_runtime(relative_path: str, data: bytes) -> int:
    """Exercise the Rust media file-write primitive without changing public media ownership."""
    payload = await write_candidate_media_file(
        storage_path=relative_path,
        content_bytes=list(data),
    )
    return _validate_candidate_media_file_write(
        payload,
        expected_storage_path=relative_path,
        expected_bytes_written=len(data),
    )


async def delete_file_for_candidate_runtime(relative_path: str) -> bool:
    """Exercise the Rust media file-delete primitive without changing public media ownership."""
    payload = await delete_candidate_media_file(storage_path=relative_path)
    return _validate_candidate_media_file_delete(
        payload,
        expected_storage_path=relative_path,
    )


async def probe_file_visibility_for_candidate_runtime(relative_path: str) -> dict[str, object]:
    """Exercise the Rust media file visibility probe without reading Python storage directly."""
    payload = await probe_candidate_media_file_visibility(storage_path=relative_path)
    return _validate_candidate_media_file_visibility(
        payload,
        expected_storage_path=relative_path,
    )


async def create_media_asset_for_candidate_runtime(
    *,
    user_id: uuid.UUID,
    filename: str,
    storage_path: str,
    mime_type: str,
    file_size: int,
    checksum: str,
    width: int | None = None,
    height: int | None = None,
) -> uuid.UUID:
    """Exercise the Rust media DB-create primitive without changing public media ownership."""
    payload = await create_candidate_media_asset(
        user_id=user_id,
        filename=filename,
        storage_path=storage_path,
        mime_type=mime_type,
        file_size=file_size,
        checksum=checksum,
        width=width,
        height=height,
    )
    return _validate_candidate_media_asset_create(
        payload,
        expected_user_id=user_id,
        expected_filename=filename,
        expected_storage_path=storage_path,
        expected_mime_type=mime_type,
        expected_file_size=file_size,
        expected_checksum=checksum,
        expected_width=width,
        expected_height=height,
    )


async def delete_media_asset_for_candidate_runtime(
    *,
    user_id: uuid.UUID,
    asset_id: uuid.UUID,
    storage_path: str,
) -> bool:
    """Exercise the Rust media DB-delete primitive without changing public media ownership."""
    payload = await delete_candidate_media_asset(
        user_id=user_id,
        asset_id=asset_id,
        storage_path=storage_path,
    )
    return _validate_candidate_media_asset_delete(
        payload,
        expected_asset_id=asset_id,
        expected_storage_path=storage_path,
    )


async def list_media_assets_for_candidate_runtime(
    *,
    user_id: uuid.UUID,
) -> list[dict[str, object]]:
    """Exercise the Rust media asset list primitive without flipping media list ownership."""
    payload = await list_candidate_media_assets(user_id=user_id)
    return _validate_candidate_media_asset_list(payload, expected_user_id=user_id)


async def lookup_media_asset_for_candidate_runtime(
    *,
    asset_id: uuid.UUID,
) -> dict[str, object] | None:
    """Read Rust media asset metadata for candidate-write serve/delete ownership gates."""
    payload = await lookup_candidate_media_asset(asset_id=asset_id)
    return _validate_candidate_media_asset_lookup(payload, expected_asset_id=asset_id)


async def validate_media_upload_public_route_candidate_for_candidate_runtime(
    *,
    user_id: uuid.UUID,
    filename: str,
    storage_path: str,
    mime_type: str,
    file_size: int,
    checksum: str,
    data: bytes,
    width: int | None = None,
    height: int | None = None,
) -> bool:
    """Exercise the Rust public-route upload candidate gate without writing files or DB rows."""
    payload = await validate_candidate_media_upload_public_route_candidate(
        user_id=user_id,
        filename=filename,
        storage_path=storage_path,
        mime_type=mime_type,
        allowed_mime_prefixes=list(settings.ALLOWED_MIME_PREFIXES),
        file_size=file_size,
        checksum=checksum,
        width=width,
        height=height,
        content_bytes=list(data),
    )
    return _validate_candidate_media_upload_public_route_candidate(
        payload,
        expected_user_id=user_id,
        expected_storage_path=storage_path,
        expected_mime_type=mime_type,
    )


async def create_media_upload_for_candidate_runtime(
    *,
    user_id: uuid.UUID,
    filename: str,
    storage_path: str,
    mime_type: str,
    file_size: int,
    checksum: str,
    data: bytes,
    width: int | None = None,
    height: int | None = None,
) -> MediaAsset:
    """Return Rust-created MediaAsset metadata for candidate-write upload gates."""
    payload = await create_candidate_media_upload(
        user_id=user_id,
        filename=filename,
        storage_path=storage_path,
        mime_type=mime_type,
        allowed_mime_prefixes=list(settings.ALLOWED_MIME_PREFIXES),
        file_size=file_size,
        checksum=checksum,
        width=width,
        height=height,
        content_bytes=list(data),
    )
    return _media_asset_from_candidate_payload(
        _validate_candidate_media_upload_create(
            payload,
            expected_user_id=user_id,
            expected_filename=filename,
            expected_storage_path=storage_path,
            expected_mime_type=mime_type,
            expected_file_size=file_size,
            expected_checksum=checksum,
            expected_width=width,
            expected_height=height,
        )
    )


async def delete_media_upload_for_candidate_runtime(
    *,
    user_id: uuid.UUID,
    asset_id: uuid.UUID,
    storage_path: str,
) -> bool:
    """Exercise Rust file+MediaAsset delete prep without flipping media route-family ownership."""
    payload = await delete_candidate_media_upload(
        user_id=user_id,
        asset_id=asset_id,
        storage_path=storage_path,
    )
    return _validate_candidate_media_upload_delete(
        payload,
        expected_asset_id=asset_id,
        expected_storage_path=storage_path,
    )


async def validate_message_media_owner_gate_for_candidate_runtime(
    *,
    user_id: uuid.UUID,
    message_id: uuid.UUID,
    media_asset_id: uuid.UUID,
) -> bool:
    """Exercise the Rust chat-message asset owner gate without inserting a link row."""
    payload = await validate_candidate_message_media_owner_gate(
        user_id=user_id,
        message_id=message_id,
        media_asset_id=media_asset_id,
    )
    return _validate_candidate_message_media_owner_gate(
        payload,
        expected_user_id=user_id,
        expected_message_id=message_id,
        expected_media_asset_id=media_asset_id,
    )


async def link_message_media_for_candidate_runtime(
    *,
    user_id: uuid.UUID,
    message_id: uuid.UUID,
    media_asset_id: uuid.UUID,
    display_order: int = 0,
) -> uuid.UUID:
    """Exercise the Rust message-media link primitive without changing public ownership."""
    payload = await link_candidate_message_media(
        user_id=user_id,
        message_id=message_id,
        media_asset_id=media_asset_id,
        display_order=display_order,
    )
    return _validate_candidate_message_media_link(
        payload,
        expected_message_id=message_id,
        expected_media_asset_id=media_asset_id,
        expected_display_order=display_order,
    )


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
