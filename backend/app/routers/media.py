import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import get_current_user
from app.models.media import MediaAsset
from app.models.user import User
from app.schemas.media import MediaAssetResponse
from app.shortcuts import get_or_404
from app.services.rust_candidate_write import CandidateWriteClientError, rust_candidate_write_enabled
from app.services.media import (
    build_storage_path_for_runtime,
    compute_checksum,
    create_media_upload_for_candidate_runtime,
    delete_file,
    delete_media_upload_for_candidate_runtime,
    list_media_assets_for_candidate_runtime,
    lookup_media_asset_for_candidate_runtime,
    get_image_dimensions,
    read_upload,
    resolve_storage_path,
    save_file,
    validate_mime_type,
)

router = APIRouter(prefix="/api/v1/media", tags=["media"])
logger = logging.getLogger(__name__)

_MEDIA_LIST_SHADOW_EVENT_NAME = "media_list_shadow_compare_failed"
_MEDIA_LOOKUP_SHADOW_EVENT_NAME = "media_lookup_shadow_compare_failed"
_MEDIA_SHADOW_EVENT_SCHEMA_VERSION = 1
_MAX_MEDIA_SHADOW_VALUE_CHARS = 200
_MAX_MEDIA_SHADOW_MISMATCH_FIELDS = 10
_MAX_MEDIA_SHADOW_VALIDATION_ERRORS = 10
_MISSING = object()


def _raise_media_control_plane_error(err: CandidateWriteClientError) -> None:
    detail = None
    if isinstance(err.body, dict):
        detail = err.body.get("error") or err.body.get("detail")
    raise HTTPException(
        status_code=err.status_code or status.HTTP_502_BAD_GATEWAY,
        detail=detail or str(err),
    )


def _media_shadow_error_detail(
    *,
    reason_code: str,
    message: str,
    **evidence,
) -> dict:
    detail = {
        "message": message,
        "reason_code": reason_code,
    }
    detail.update(evidence)
    return detail


def _raise_media_shadow_failure(
    *,
    event_name: str,
    shadow_context: dict[str, str],
    reason_code: str,
    message: str,
    public_evidence: dict | None = None,
    internal_evidence: dict | None = None,
    cause: Exception | None = None,
) -> None:
    public_detail = _media_shadow_error_detail(
        reason_code=reason_code,
        message=message,
        **(public_evidence or {}),
    )
    internal_detail = _media_shadow_error_detail(
        reason_code=reason_code,
        message=message,
        **(internal_evidence or public_evidence or {}),
    )
    logger.warning(
        "Rust media shadow compare failed",
        extra={
            "shadow_event": {
                "event_name": event_name,
                "schema_version": _MEDIA_SHADOW_EVENT_SCHEMA_VERSION,
                **shadow_context,
                "reason_code": reason_code,
                "public_detail": public_detail,
                "internal_detail": internal_detail,
            }
        },
    )
    shadow_error = HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail=public_detail,
    )
    if cause is not None:
        raise shadow_error from cause
    raise shadow_error


def _truncate_media_shadow_value(value: object) -> object:
    if value is _MISSING:
        return "<missing>"
    if isinstance(value, str):
        if len(value) <= _MAX_MEDIA_SHADOW_VALUE_CHARS:
            return value
        return value[: _MAX_MEDIA_SHADOW_VALUE_CHARS - 1].rstrip() + "…"
    if isinstance(value, (bool, int, float)) or value is None:
        return value
    return _truncate_media_shadow_value(str(value))


def _format_media_shadow_path(prefix: str, part: str) -> str:
    if not prefix:
        return part
    if part.startswith("["):
        return f"{prefix}{part}"
    return f"{prefix}.{part}"


def _collect_media_shadow_differences(
    expected,
    actual,
    *,
    path: str = "",
) -> list[dict]:
    if isinstance(expected, dict) and isinstance(actual, dict):
        differences: list[dict] = []
        for key in sorted(set(expected) | set(actual)):
            differences.extend(
                _collect_media_shadow_differences(
                    expected.get(key, _MISSING),
                    actual.get(key, _MISSING),
                    path=_format_media_shadow_path(path, key),
                )
            )
        return differences

    if isinstance(expected, list) and isinstance(actual, list):
        differences: list[dict] = []
        max_len = max(len(expected), len(actual))
        for index in range(max_len):
            differences.extend(
                _collect_media_shadow_differences(
                    expected[index] if index < len(expected) else _MISSING,
                    actual[index] if index < len(actual) else _MISSING,
                    path=_format_media_shadow_path(path, f"[{index}]"),
                )
            )
        return differences

    if expected == actual:
        return []

    return [
        {
            "path": path or "$",
            "python": _truncate_media_shadow_value(expected),
            "rust": _truncate_media_shadow_value(actual),
        }
    ]


def _summarize_media_shadow_validation_errors(exc: ValidationError) -> list[dict[str, str]]:
    validation_errors: list[dict[str, str]] = []
    for error in exc.errors(include_url=False):
        loc = ".".join(str(part) for part in error.get("loc", ())) or "$"
        validation_errors.append(
            {
                "path": loc,
                "message": error.get("msg", "Validation error"),
                "type": error.get("type", "unknown"),
            }
        )
    return validation_errors


def _cap_media_shadow_entries(entries: list[dict], max_items: int) -> tuple[list[dict], bool]:
    if len(entries) <= max_items:
        return entries, False
    return entries[:max_items], True


def _serialize_media_shadow_created_at(value: object) -> object:
    if hasattr(value, "isoformat"):
        return value.isoformat().replace("+00:00", "Z")
    return value


def _media_asset_shadow_payload(asset: object) -> dict:
    if isinstance(asset, dict):
        source = asset
        getter = source.__getitem__
    else:
        def getter(key: str) -> object:
            return getattr(asset, key)

    return {
        "id": str(getter("id")),
        "user_id": str(getter("user_id")),
        "filename": getter("filename"),
        "storage_path": getter("storage_path"),
        "mime_type": getter("mime_type"),
        "file_size": getter("file_size"),
        "checksum": getter("checksum"),
        "width": getter("width"),
        "height": getter("height"),
        "created_at": _serialize_media_shadow_created_at(getter("created_at")),
    }


def _build_media_shadow_validation_evidence(exc: ValidationError) -> dict:
    validation_errors = _summarize_media_shadow_validation_errors(exc)
    reported_errors, truncated = _cap_media_shadow_entries(
        validation_errors,
        _MAX_MEDIA_SHADOW_VALIDATION_ERRORS,
    )
    return {
        "validation_error_count": len(validation_errors),
        "validation_errors_truncated": truncated,
        "validation_errors": reported_errors,
    }


def _public_media_shadow_validation_evidence(internal_evidence: dict) -> dict:
    return {
        "validation_error_count": internal_evidence["validation_error_count"],
        "validation_errors_truncated": internal_evidence["validation_errors_truncated"],
    }


def _build_media_shadow_mismatch_evidence(
    expected_payload,
    rust_payload,
) -> dict:
    mismatched_fields = _collect_media_shadow_differences(expected_payload, rust_payload)
    reported_fields, truncated = _cap_media_shadow_entries(
        mismatched_fields,
        _MAX_MEDIA_SHADOW_MISMATCH_FIELDS,
    )
    return {
        "mismatch_count": len(mismatched_fields),
        "mismatched_fields_truncated": truncated,
        "mismatched_fields": reported_fields,
    }


def _public_media_shadow_mismatch_evidence(internal_evidence: dict) -> dict:
    return {
        "mismatch_count": internal_evidence["mismatch_count"],
        "mismatched_fields_truncated": internal_evidence["mismatched_fields_truncated"],
    }


def _media_shadow_read_error_evidence(err: CandidateWriteClientError) -> dict:
    detail = None
    if isinstance(err.body, dict):
        detail = err.body.get("error") or err.body.get("detail")
    return {
        "rust_status_code": err.status_code,
        "rust_error": _truncate_media_shadow_value(str(detail or str(err))),
    }


async def _assert_media_list_shadow_matches(
    *,
    user_id: uuid.UUID,
    expected_assets: list[MediaAsset],
) -> None:
    shadow_context = {"user_id": str(user_id)}
    try:
        rust_assets = await list_media_assets_for_candidate_runtime(user_id=user_id)
    except CandidateWriteClientError as err:
        _raise_media_shadow_failure(
            event_name=_MEDIA_LIST_SHADOW_EVENT_NAME,
            shadow_context=shadow_context,
            reason_code="rust_shadow_read_error",
            message="Rust media list shadow read failed",
            internal_evidence=_media_shadow_read_error_evidence(err),
            cause=err,
        )

    try:
        expected_payload = [_media_asset_shadow_payload(asset) for asset in expected_assets]
        rust_payload = [_media_asset_shadow_payload(asset) for asset in rust_assets]
    except ValidationError as exc:
        internal_evidence = _build_media_shadow_validation_evidence(exc)
        _raise_media_shadow_failure(
            event_name=_MEDIA_LIST_SHADOW_EVENT_NAME,
            shadow_context=shadow_context,
            reason_code="rust_shadow_validation_error",
            message="Rust media list shadow response validation failed",
            public_evidence=_public_media_shadow_validation_evidence(internal_evidence),
            internal_evidence=internal_evidence,
            cause=exc,
        )

    if rust_payload != expected_payload:
        internal_evidence = _build_media_shadow_mismatch_evidence(
            expected_payload,
            rust_payload,
        )
        _raise_media_shadow_failure(
            event_name=_MEDIA_LIST_SHADOW_EVENT_NAME,
            shadow_context=shadow_context,
            reason_code="rust_shadow_mismatch",
            message="Rust media list shadow mismatch",
            public_evidence=_public_media_shadow_mismatch_evidence(internal_evidence),
            internal_evidence=internal_evidence,
        )


async def _assert_media_lookup_shadow_matches(
    *,
    media_id: uuid.UUID,
    expected_asset: MediaAsset | None,
) -> None:
    shadow_context = {"media_id": str(media_id)}
    try:
        rust_asset = await lookup_media_asset_for_candidate_runtime(asset_id=media_id)
    except CandidateWriteClientError as err:
        _raise_media_shadow_failure(
            event_name=_MEDIA_LOOKUP_SHADOW_EVENT_NAME,
            shadow_context=shadow_context,
            reason_code="rust_shadow_read_error",
            message="Rust media lookup shadow read failed",
            internal_evidence=_media_shadow_read_error_evidence(err),
            cause=err,
        )

    try:
        expected_payload = (
            _media_asset_shadow_payload(expected_asset) if expected_asset is not None else None
        )
        rust_payload = _media_asset_shadow_payload(rust_asset) if rust_asset is not None else None
    except ValidationError as exc:
        internal_evidence = _build_media_shadow_validation_evidence(exc)
        _raise_media_shadow_failure(
            event_name=_MEDIA_LOOKUP_SHADOW_EVENT_NAME,
            shadow_context=shadow_context,
            reason_code="rust_shadow_validation_error",
            message="Rust media lookup shadow response validation failed",
            public_evidence=_public_media_shadow_validation_evidence(internal_evidence),
            internal_evidence=internal_evidence,
            cause=exc,
        )

    if rust_payload != expected_payload:
        internal_evidence = _build_media_shadow_mismatch_evidence(
            expected_payload,
            rust_payload,
        )
        _raise_media_shadow_failure(
            event_name=_MEDIA_LOOKUP_SHADOW_EVENT_NAME,
            shadow_context=shadow_context,
            reason_code="rust_shadow_mismatch",
            message="Rust media lookup shadow mismatch",
            public_evidence=_public_media_shadow_mismatch_evidence(internal_evidence),
            internal_evidence=internal_evidence,
        )


@router.post("/upload", response_model=MediaAssetResponse, status_code=status.HTTP_201_CREATED)
async def upload_file(
    file: UploadFile,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not file.filename:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Filename is required")

    try:
        data = await read_upload(file)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail=str(e))

    if not data:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Empty file")

    try:
        mime_type = validate_mime_type(data, file.filename)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))

    checksum = compute_checksum(data)
    width, height = get_image_dimensions(data, mime_type)
    try:
        relative_path = await build_storage_path_for_runtime(user.id, file.filename, mime_type)
    except CandidateWriteClientError as err:
        _raise_media_control_plane_error(err)

    if rust_candidate_write_enabled():
        try:
            asset_id = await create_media_upload_for_candidate_runtime(
                user_id=user.id,
                filename=file.filename,
                storage_path=relative_path,
                mime_type=mime_type,
                file_size=len(data),
                checksum=checksum,
                width=width,
                height=height,
                data=data,
            )
        except CandidateWriteClientError as err:
            _raise_media_control_plane_error(err)

        result = await db.execute(
            select(MediaAsset).where(MediaAsset.id == asset_id, MediaAsset.user_id == user.id)
        )
        asset = result.scalar_one_or_none()
        if asset is None:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Rust media upload created asset was not visible to Python",
            )
        return asset

    await save_file(relative_path, data)

    try:
        asset = MediaAsset(
            user_id=user.id,
            filename=file.filename,
            storage_path=relative_path,
            mime_type=mime_type,
            file_size=len(data),
            checksum=checksum,
            width=width,
            height=height,
        )
        db.add(asset)
        await db.commit()
        await db.refresh(asset)
    except Exception:
        await delete_file(relative_path)
        raise

    return asset


@router.get("", response_model=list[MediaAssetResponse])
async def list_media(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(MediaAsset)
        .where(MediaAsset.user_id == user.id)
        .order_by(MediaAsset.created_at.desc())
    )
    assets = result.scalars().all()
    if rust_candidate_write_enabled():
        await _assert_media_list_shadow_matches(user_id=user.id, expected_assets=assets)
    return assets


@router.get("/{media_id}")
async def serve_media(
    media_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    """Serve media file by ID.

    No authentication required — media IDs are UUIDs (unguessable) and
    this endpoint must be reachable from ``<img src>`` / ``<audio src>``
    tags which cannot attach Bearer tokens.
    """
    result = await db.execute(select(MediaAsset).where(MediaAsset.id == media_id))
    asset = result.scalar_one_or_none()
    if not asset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media asset not found")

    if rust_candidate_write_enabled():
        await _assert_media_lookup_shadow_matches(media_id=media_id, expected_asset=asset)

    try:
        file_path = resolve_storage_path(asset.storage_path)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found on disk")

    if not file_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found on disk")

    return FileResponse(
        path=str(file_path),
        media_type=asset.mime_type,
        filename=asset.filename,
    )


@router.delete("/{media_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_media(
    media_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    asset = await get_or_404(db, MediaAsset, id=media_id, user_id=user.id)
    if rust_candidate_write_enabled():
        try:
            asset_deleted = await delete_media_upload_for_candidate_runtime(
                user_id=user.id,
                asset_id=asset.id,
                storage_path=asset.storage_path,
            )
        except CandidateWriteClientError as err:
            _raise_media_control_plane_error(err)
        if not asset_deleted:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Rust media upload delete did not delete visible asset",
            )
        return

    await delete_file(asset.storage_path)
    await db.delete(asset)
    await db.commit()
