from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import TYPE_CHECKING, Any, Mapping

import httpx

from app.config import get_settings
from app.constants import MemoryRebuildMode

if TYPE_CHECKING:
    from app.services.llm.base import UsageInfo

_REQUEST_TIMEOUT_SECONDS = 15
BLACKBOX_INTERNAL_SERVICE_TOKEN_HEADER = "X-BlackBox-Internal-Token"
_MIN_INTERNAL_SERVICE_TOKEN_LENGTH = 32
_CANDIDATE_WRITE_PATH = "/_internal/candidate-write"
_CHAT_CANDIDATE_WRITE_PATHS = {
    "/_internal/candidate-write/message-start",
    "/_internal/candidate-write/chat-finalize",
    "/_internal/candidate-write/message-content",
    "/_internal/candidate-write/message-cancel",
}
_TOKEN_USAGE_CANDIDATE_WRITE_PATHS = {
    "/_internal/candidate-write/token-usage",
}
_MEMORY_WRITEBACK_CANDIDATE_WRITE_PATHS = {
    "/_internal/candidate-write/memory-writeback",
    "/_internal/candidate-write/memory-rebuild-runtime/start",
    "/_internal/candidate-write/memory-rebuild-runtime/cancel",
    "/_internal/candidate-write/memory-rebuild-runtime/start-gate",
    "/_internal/candidate-write/backup-restore/vector-rebuilds/enqueue",
    "/_internal/candidate-write/memory-writeback-prepare",
    "/_internal/candidate-write/memory-writeback-store",
    "/_internal/candidate-write/memory-writeback-embed",
    "/_internal/candidate-write/text-generate",
    "/_internal/candidate-write/memory-writeback-progress",
    "/_internal/candidate-write/memory-writeback-compress",
    "/_internal/candidate-write/memory-writeback-execute",
    "/_internal/candidate-write/memory-table-fill-parse",
    "/_internal/candidate-write/memory-table-fill-apply",
    "/_internal/candidate-write/memory-table-fill-embedding",
    "/_internal/candidate-write/memory-table-fill-batch-plan",
    "/_internal/candidate-write/memory-table-fill-finalize-plan",
    "/_internal/candidate-write/memory-rebuild/table-fill-handoff/evaluate",
}
_BACKUP_CONTROL_PLANE_PATHS = {
    "/_internal/backup/job-status/lookup",
    "/_internal/backup/export-history/lookup",
    "/_internal/backup/list/lookup",
    "/_internal/backup/job-status/materialize",
    "/_internal/backup/job-status/error/not-found/materialize",
    "/_internal/backup/export-history/materialize",
    "/_internal/backup/list/materialize",
    "/_internal/backup/backup-start/materialize",
    "/_internal/backup/export-start/materialize",
    "/_internal/backup/restore-start/materialize",
    "/_internal/candidate-write/cleanup/retention-preview",
    "/_internal/candidate-write/cleanup/retention-execute",
    "/_internal/candidate-write/cleanup/handoff/evaluate",
    "/_internal/backup/import-success/materialize",
    "/_internal/backup/export-download/not-ready/materialize",
    "/_internal/backup/export-download/missing-file/materialize",
    "/_internal/backup/import-error/invalid-archive/materialize",
    "/_internal/backup/import-error/archive-too-large/materialize",
    "/_internal/backup/restore-error/backup-not-found/materialize",
}
_MEDIA_CONTROL_PLANE_PATHS = {
    "/_internal/media/storage-path/materialize",
    "/_internal/media/file/write",
    "/_internal/media/file/delete",
    "/_internal/media/file/visibility",
    "/_internal/media/asset/create",
    "/_internal/media/asset/delete",
    "/_internal/media/asset/list",
    "/_internal/media/asset/lookup",
    "/_internal/media/upload/public-route-candidate/validate",
    "/_internal/media/upload/create",
    "/_internal/media/upload/delete",
    "/_internal/message-media/owner-gate",
    "/_internal/message-media/link",
}
_ADMIN_CANDIDATE_WRITE_PATHS = {
    "/api/v1/admin/error-logs/cleanup",
}


class CandidateWriteClientError(RuntimeError):
    """Raised when the Rust candidate-write lane cannot be reached or rejects a write."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        body: Any | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.body = body


_RESTORE_CLOSEOUT_PLAN_VALIDATION_ERROR = (
    "Rust restore closeout plan response validation failed"
)
_RESTORE_ARCHIVE_PREFLIGHT_VALIDATION_ERROR = (
    "Rust restore archive preflight response validation failed"
)
_RESTORE_UPLOAD_STAGE_VALIDATION_ERROR = (
    "Rust restore upload stage response validation failed"
)
_MEDIA_STORAGE_PATH_VALIDATION_ERROR = (
    "Rust media storage-path response validation failed"
)
_MEDIA_FILE_WRITE_VALIDATION_ERROR = "Rust media file write response validation failed"
_MEDIA_FILE_DELETE_VALIDATION_ERROR = (
    "Rust media file delete response validation failed"
)
_MEDIA_FILE_VISIBILITY_VALIDATION_ERROR = (
    "Rust media file visibility response validation failed"
)
_MEDIA_ASSET_CREATE_VALIDATION_ERROR = (
    "Rust media asset create response validation failed"
)
_MEDIA_ASSET_DELETE_VALIDATION_ERROR = (
    "Rust media asset delete response validation failed"
)
_MEDIA_ASSET_LIST_VALIDATION_ERROR = "Rust media asset list response validation failed"
_MEDIA_ASSET_LOOKUP_VALIDATION_ERROR = (
    "Rust media asset lookup response validation failed"
)
_MEDIA_UPLOAD_PUBLIC_ROUTE_CANDIDATE_VALIDATION_ERROR = (
    "Rust media upload public-route candidate validation response validation failed"
)
_MEDIA_UPLOAD_CREATE_VALIDATION_ERROR = (
    "Rust media upload create response validation failed"
)
_MEDIA_UPLOAD_DELETE_VALIDATION_ERROR = (
    "Rust media upload delete response validation failed"
)
_MESSAGE_MEDIA_OWNER_GATE_VALIDATION_ERROR = (
    "Rust message media owner-gate response validation failed"
)
_MESSAGE_MEDIA_LINK_VALIDATION_ERROR = (
    "Rust message media link response validation failed"
)
_BACKUP_START_VALIDATION_ERROR = "Rust backup start response validation failed"
_EXPORT_START_VALIDATION_ERROR = "Rust export start response validation failed"
_RESTORE_START_VALIDATION_ERROR = "Rust restore start response validation failed"
_BACKUP_START_MATERIALIZE_VALIDATION_ERROR = (
    "Rust backup start materialize response validation failed"
)
_EXPORT_START_MATERIALIZE_VALIDATION_ERROR = (
    "Rust export start materialize response validation failed"
)
_RESTORE_START_MATERIALIZE_VALIDATION_ERROR = (
    "Rust restore start materialize response validation failed"
)
_BACKUP_LIST_VALIDATION_ERROR = "Rust backup list response validation failed"
_EXPORT_HISTORY_VALIDATION_ERROR = "Rust export history response validation failed"
_BACKUP_JOB_STATUS_VALIDATION_ERROR = (
    "Rust backup job-status response validation failed"
)
_IMPORT_SUCCESS_VALIDATION_ERROR = "Rust import success response validation failed"
_BACKUP_ERROR_DETAIL_VALIDATION_ERROR = (
    "Rust backup error detail response validation failed"
)
_CLEANUP_RETENTION_PREVIEW_VALIDATION_ERROR = (
    "Rust cleanup retention preview response validation failed"
)
_CLEANUP_HANDOFF_EVIDENCE_VALIDATION_ERROR = (
    "Rust cleanup handoff evidence response validation failed"
)
_ERROR_LOG_CLEANUP_TRIGGER_VALIDATION_ERROR = (
    "Rust error-log cleanup trigger response validation failed"
)
_CLEANUP_HANDOFF_ARTIFACT_CLASSES = [
    "backup_artifact",
    "export_artifact",
    "restore_artifact",
    "upload_media_generated_image",
]


def rust_candidate_write_enabled() -> bool:
    settings = get_settings()
    return settings.RUST_RUNTIME_MODE == "candidate_write"


def _normalize_candidate_write_base_url(raw: str | None) -> str:
    value = (raw or "").strip()
    if not value:
        return ""
    if value.startswith(("http://", "https://")):
        return value.rstrip("/")
    return f"http://{value.rstrip('/')}"


def _candidate_write_base_url() -> str:
    settings = get_settings()
    normalized = _normalize_candidate_write_base_url(settings.RUST_CANDIDATE_WRITE_BASE_URL)
    if not normalized:
        raise CandidateWriteClientError(
            "RUST_CANDIDATE_WRITE_BASE_URL is required when RUST_RUNTIME_MODE=candidate_write",
        )
    return normalized


def _candidate_write_base_url_for_path(path: str) -> str:
    settings = get_settings()
    raw: str | None = None
    if path in _CHAT_CANDIDATE_WRITE_PATHS:
        raw = settings.CHAT_API_UPSTREAM
    elif path in _TOKEN_USAGE_CANDIDATE_WRITE_PATHS:
        raw = settings.TOKEN_USAGE_API_UPSTREAM
    elif path in _MEMORY_WRITEBACK_CANDIDATE_WRITE_PATHS:
        raw = settings.MEMORY_WRITEBACK_API_UPSTREAM
    elif path in _BACKUP_CONTROL_PLANE_PATHS:
        raw = settings.BACKUP_READ_API_UPSTREAM
    elif path in _MEDIA_CONTROL_PLANE_PATHS:
        raw = settings.RUST_CANDIDATE_WRITE_BASE_URL
    elif path in _ADMIN_CANDIDATE_WRITE_PATHS:
        raw = settings.RUST_CANDIDATE_WRITE_BASE_URL

    normalized = _normalize_candidate_write_base_url(raw)
    if normalized:
        return normalized
    return _candidate_write_base_url()


def _candidate_write_url(path: str) -> str:
    return f"{_candidate_write_base_url_for_path(path)}{path}"


def _internal_service_token() -> str:
    raw = get_settings().BLACKBOX_INTERNAL_SERVICE_TOKEN
    if raw is None or not raw.strip():
        raise CandidateWriteClientError(
            "BLACKBOX_INTERNAL_SERVICE_TOKEN is required for Rust control-plane requests",
        )
    if raw != raw.strip():
        raise CandidateWriteClientError(
            "BLACKBOX_INTERNAL_SERVICE_TOKEN must not include surrounding whitespace",
        )
    if not raw.isascii():
        raise CandidateWriteClientError(
            "BLACKBOX_INTERNAL_SERVICE_TOKEN must contain only ASCII characters",
        )
    if len(raw) < _MIN_INTERNAL_SERVICE_TOKEN_LENGTH:
        raise CandidateWriteClientError(
            "BLACKBOX_INTERNAL_SERVICE_TOKEN must contain at least 32 characters",
        )
    return raw


async def _request_api_shell(
    method: str,
    path: str,
    payload: Any | None = None,
    *,
    headers: Mapping[str, str] | None = None,
) -> Any:
    url = _candidate_write_url(path)
    request_kwargs: dict[str, Any] = {}
    if headers:
        if any(
            name.lower() == BLACKBOX_INTERNAL_SERVICE_TOKEN_HEADER.lower()
            for name in headers
        ):
            raise CandidateWriteClientError(
                f"{BLACKBOX_INTERNAL_SERVICE_TOKEN_HEADER} is managed by the internal client",
            )
        request_kwargs["headers"] = dict(headers)
    client_kwargs: dict[str, Any] = {
        "timeout": _REQUEST_TIMEOUT_SECONDS,
        "follow_redirects": False,
    }
    if path == _CANDIDATE_WRITE_PATH or path.startswith(f"{_CANDIDATE_WRITE_PATH}/"):
        client_kwargs["headers"] = {
            BLACKBOX_INTERNAL_SERVICE_TOKEN_HEADER: _internal_service_token(),
        }
    try:
        async with httpx.AsyncClient(**client_kwargs) as client:
            if method == "GET":
                response = await client.get(url, **request_kwargs)
            else:
                response = await client.post(url, json=payload, **request_kwargs)
    except httpx.TimeoutException as exc:
        raise CandidateWriteClientError(
            f"Rust candidate-write endpoint {path} timed out",
            status_code=504,
            body={"error": "Rust control-plane request timed out"},
        ) from exc
    except httpx.RequestError as exc:
        raise CandidateWriteClientError(
            f"Rust candidate-write endpoint {path} request failed: {exc}",
            status_code=502,
            body={"error": "Rust control-plane request failed"},
        ) from exc

    try:
        body = response.json()
    except ValueError:
        body = {"raw_text": response.text}

    if response.is_success:
        return body

    raise CandidateWriteClientError(
        f"Rust candidate-write endpoint {path} failed with HTTP {response.status_code}: {body}",
        status_code=response.status_code,
        body=body,
    )


async def _post_api_shell(
    path: str,
    payload: Any,
    *,
    headers: Mapping[str, str] | None = None,
) -> Any:
    return await _request_api_shell("POST", path, payload, headers=headers)


async def _get_api_shell(path: str) -> Any:
    return await _request_api_shell("GET", path)


async def _post_candidate_write(path: str, payload: Any) -> dict[str, Any]:
    return _require_object_response(
        await _post_api_shell(path, payload),
        f"Rust candidate-write endpoint returned non-object JSON for {path}",
    )


def _require_object_response(body: Any, error_message: str) -> dict[str, Any]:
    if not isinstance(body, dict):
        raise CandidateWriteClientError(
            error_message,
            body=body,
        )
    return body


async def _post_internal_object_response(
    path: str,
    payload: Any,
    error_message: str,
) -> dict[str, Any]:
    return _require_object_response(
        await _post_api_shell(path, payload),
        error_message,
    )


async def _post_internal_object_or_null_response(
    path: str,
    payload: Any,
    error_message: str,
) -> dict[str, Any] | None:
    body = await _post_api_shell(path, payload)
    if body is None or isinstance(body, dict):
        return body
    raise CandidateWriteClientError(
        error_message,
        body=body,
    )


async def _get_internal_object_response(
    path: str,
    error_message: str,
) -> dict[str, Any]:
    return _require_object_response(
        await _get_api_shell(path),
        error_message,
    )


async def get_candidate_memory_rebuild_estimate(
    *,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
) -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/memory-rebuild/control-plane/estimate",
        {
            "user_id": str(user_id),
            "character_id": str(character_id),
        },
        "Rust memory rebuild estimate endpoint returned non-object JSON",
    )


async def get_candidate_memory_rebuild_active(
    *,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
) -> dict[str, Any] | None:
    body = await _post_api_shell(
        "/_internal/memory-rebuild/control-plane/active",
        {
            "user_id": str(user_id),
            "character_id": str(character_id),
        },
    )
    if body is None or isinstance(body, dict):
        return body
    raise CandidateWriteClientError(
        "Rust memory rebuild active endpoint returned unexpected JSON",
        body=body,
    )


async def get_candidate_memory_rebuild_status(
    *,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    job_id: uuid.UUID,
) -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/memory-rebuild/control-plane/status",
        {
            "user_id": str(user_id),
            "character_id": str(character_id),
            "job_id": str(job_id),
        },
        "Rust memory rebuild status endpoint returned non-object JSON",
    )


async def get_candidate_backup_job_status(
    *,
    user_id: uuid.UUID,
    job_id: uuid.UUID,
) -> dict[str, Any]:
    return _validate_candidate_backup_job_status_response(
        await _post_internal_object_response(
            "/_internal/backup/job-status/lookup",
            {
                "user_id": str(user_id),
                "job_id": str(job_id),
            },
            "Rust backup job-status endpoint returned non-object JSON",
        )
    )


async def get_candidate_export_history(
    *,
    user_id: uuid.UUID,
) -> dict[str, Any]:
    return _validate_candidate_export_history_response(
        await _post_internal_object_response(
            "/_internal/backup/export-history/lookup",
            {
                "user_id": str(user_id),
            },
            "Rust export history endpoint returned non-object JSON",
        )
    )


async def get_candidate_backup_list(
    *,
    user_id: uuid.UUID,
) -> dict[str, Any]:
    return _validate_candidate_backup_list_response(
        await _post_internal_object_response(
            "/_internal/backup/list/lookup",
            {
                "user_id": str(user_id),
            },
            "Rust backup list endpoint returned non-object JSON",
        )
    )


async def materialize_candidate_backup_job_status(
    *,
    job: dict[str, Any],
) -> dict[str, Any]:
    return _validate_candidate_backup_job_status_response(
        await _post_internal_object_response(
            "/_internal/backup/job-status/materialize",
            {
                "job": job,
            },
            "Rust backup job-status materialize endpoint returned non-object JSON",
        )
    )


async def materialize_candidate_backup_job_status_not_found_detail() -> dict[str, Any]:
    return _validate_candidate_backup_error_detail_response(
        await _post_internal_object_response(
            "/_internal/backup/job-status/error/not-found/materialize",
            {},
            "Rust backup job-status not-found endpoint returned non-object JSON",
        )
    )


async def materialize_candidate_export_history_response(
    *,
    exports: list[dict[str, Any]],
) -> dict[str, Any]:
    return _validate_candidate_export_history_response(
        await _post_internal_object_response(
            "/_internal/backup/export-history/materialize",
            {
                "exports": exports,
            },
            "Rust export history materialize endpoint returned non-object JSON",
        )
    )


async def materialize_candidate_backup_list_response(
    *,
    backups: list[dict[str, Any]],
) -> dict[str, Any]:
    return _validate_candidate_backup_list_response(
        await _post_internal_object_response(
            "/_internal/backup/list/materialize",
            {
                "backups": backups,
            },
            "Rust backup list materialize endpoint returned non-object JSON",
        )
    )


async def materialize_candidate_backup_start_response(
    *,
    job_id: str,
    target_date: str,
) -> dict[str, Any]:
    return _validate_candidate_backup_start_materialize_response(
        await _post_internal_object_response(
            "/_internal/backup/backup-start/materialize",
            {
                "job_id": job_id,
                "target_date": target_date,
            },
            "Rust backup start materialize endpoint returned non-object JSON",
        )
    )


async def materialize_candidate_export_start_response(
    *,
    job_id: str,
) -> dict[str, Any]:
    return _validate_candidate_export_start_materialize_response(
        await _post_internal_object_response(
            "/_internal/backup/export-start/materialize",
            {
                "job_id": job_id,
            },
            "Rust export start materialize endpoint returned non-object JSON",
        )
    )


async def materialize_candidate_restore_start_response(
    *,
    job_id: str,
) -> dict[str, Any]:
    return _validate_candidate_restore_start_materialize_response(
        await _post_internal_object_response(
            "/_internal/backup/restore-start/materialize",
            {
                "job_id": job_id,
            },
            "Rust restore start materialize endpoint returned non-object JSON",
        )
    )


async def materialize_candidate_import_success_response(
    *,
    job_id: str,
    message: str,
    warnings: list[str] | None,
) -> dict[str, Any]:
    return _validate_candidate_import_success_response(
        await _post_internal_object_response(
            "/_internal/backup/import-success/materialize",
            {
                "job_id": job_id,
                "message": message,
                "warnings": warnings,
            },
            "Rust import success materialize endpoint returned non-object JSON",
        )
    )


async def materialize_candidate_export_download_not_ready_detail(
    *,
    status: str,
) -> dict[str, Any]:
    return _validate_candidate_backup_error_detail_response(
        await _post_internal_object_response(
            "/_internal/backup/export-download/not-ready/materialize",
            {
                "status": status,
            },
            "Rust export download not-ready endpoint returned non-object JSON",
        )
    )


async def materialize_candidate_export_download_missing_file_detail() -> dict[str, Any]:
    return _validate_candidate_backup_error_detail_response(
        await _post_internal_object_response(
            "/_internal/backup/export-download/missing-file/materialize",
            {},
            "Rust export download missing-file endpoint returned non-object JSON",
        )
    )


async def materialize_candidate_import_invalid_archive_detail() -> dict[str, Any]:
    return _validate_candidate_backup_error_detail_response(
        await _post_internal_object_response(
            "/_internal/backup/import-error/invalid-archive/materialize",
            {},
            "Rust import invalid-archive endpoint returned non-object JSON",
        )
    )


async def materialize_candidate_import_archive_too_large_detail() -> dict[str, Any]:
    return _validate_candidate_backup_error_detail_response(
        await _post_internal_object_response(
            "/_internal/backup/import-error/archive-too-large/materialize",
            {},
            "Rust import archive-too-large endpoint returned non-object JSON",
        )
    )


async def materialize_candidate_restore_backup_not_found_detail() -> dict[str, Any]:
    return _validate_candidate_backup_error_detail_response(
        await _post_internal_object_response(
            "/_internal/backup/restore-error/backup-not-found/materialize",
            {},
            "Rust restore backup-not-found endpoint returned non-object JSON",
        )
    )


def _validate_candidate_media_storage_path_response(
    payload: dict[str, object],
) -> dict[str, object]:
    if not isinstance(payload, dict) or set(payload.keys()) != {"storage_path"}:
        raise CandidateWriteClientError(
            _MEDIA_STORAGE_PATH_VALIDATION_ERROR,
            status_code=502,
            body={"error": _MEDIA_STORAGE_PATH_VALIDATION_ERROR},
        )
    if not isinstance(payload["storage_path"], str):
        raise CandidateWriteClientError(
            _MEDIA_STORAGE_PATH_VALIDATION_ERROR,
            status_code=502,
            body={"error": _MEDIA_STORAGE_PATH_VALIDATION_ERROR},
        )
    return payload


def _validate_candidate_media_file_write_response(
    payload: dict[str, object],
) -> dict[str, object]:
    if not isinstance(payload, dict) or set(payload.keys()) != {
        "storage_path",
        "bytes_written",
    }:
        raise CandidateWriteClientError(
            _MEDIA_FILE_WRITE_VALIDATION_ERROR,
            status_code=502,
            body={"error": _MEDIA_FILE_WRITE_VALIDATION_ERROR},
        )
    if not isinstance(payload["storage_path"], str) or not _is_strict_int(
        payload["bytes_written"]
    ):
        raise CandidateWriteClientError(
            _MEDIA_FILE_WRITE_VALIDATION_ERROR,
            status_code=502,
            body={"error": _MEDIA_FILE_WRITE_VALIDATION_ERROR},
        )
    if payload["bytes_written"] < 0:
        raise CandidateWriteClientError(
            _MEDIA_FILE_WRITE_VALIDATION_ERROR,
            status_code=502,
            body={"error": _MEDIA_FILE_WRITE_VALIDATION_ERROR},
        )
    return payload


def _validate_candidate_media_file_delete_response(
    payload: dict[str, object],
) -> dict[str, object]:
    if not isinstance(payload, dict) or set(payload.keys()) != {
        "storage_path",
        "deleted",
    }:
        raise CandidateWriteClientError(
            _MEDIA_FILE_DELETE_VALIDATION_ERROR,
            status_code=502,
            body={"error": _MEDIA_FILE_DELETE_VALIDATION_ERROR},
        )
    if not isinstance(payload["storage_path"], str) or not isinstance(
        payload["deleted"], bool
    ):
        raise CandidateWriteClientError(
            _MEDIA_FILE_DELETE_VALIDATION_ERROR,
            status_code=502,
            body={"error": _MEDIA_FILE_DELETE_VALIDATION_ERROR},
        )
    return payload


def _validate_candidate_media_file_visibility_response(
    payload: dict[str, object],
) -> dict[str, object]:
    if not isinstance(payload, dict) or set(payload.keys()) != {
        "storage_path",
        "exists",
        "is_file",
        "byte_size",
    }:
        raise CandidateWriteClientError(
            _MEDIA_FILE_VISIBILITY_VALIDATION_ERROR,
            status_code=502,
            body={"error": _MEDIA_FILE_VISIBILITY_VALIDATION_ERROR},
        )
    if not isinstance(payload["storage_path"], str):
        raise CandidateWriteClientError(
            _MEDIA_FILE_VISIBILITY_VALIDATION_ERROR,
            status_code=502,
            body={"error": _MEDIA_FILE_VISIBILITY_VALIDATION_ERROR},
        )
    if not isinstance(payload["exists"], bool) or not isinstance(payload["is_file"], bool):
        raise CandidateWriteClientError(
            _MEDIA_FILE_VISIBILITY_VALIDATION_ERROR,
            status_code=502,
            body={"error": _MEDIA_FILE_VISIBILITY_VALIDATION_ERROR},
        )
    byte_size = payload["byte_size"]
    if byte_size is not None and (
        not _is_strict_int(byte_size) or byte_size < 0
    ):
        raise CandidateWriteClientError(
            _MEDIA_FILE_VISIBILITY_VALIDATION_ERROR,
            status_code=502,
            body={"error": _MEDIA_FILE_VISIBILITY_VALIDATION_ERROR},
        )
    return payload


def _validate_candidate_media_asset_contract(
    payload: dict[str, object],
    *,
    error_message: str,
) -> dict[str, object]:
    def invalid_payload() -> CandidateWriteClientError:
        return CandidateWriteClientError(
            error_message,
            status_code=502,
            body={"error": error_message},
        )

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
    if not isinstance(payload, dict) or set(payload.keys()) != expected_keys:
        raise invalid_payload()
    for key in ("id", "user_id"):
        try:
            uuid.UUID(str(payload[key]))
        except ValueError:
            raise invalid_payload() from None
    if not isinstance(payload["filename"], str):
        raise invalid_payload()
    if not isinstance(payload["storage_path"], str):
        raise invalid_payload()
    if not isinstance(payload["mime_type"], str):
        raise invalid_payload()
    if not _is_strict_int(payload["file_size"]) or payload["file_size"] < 0:
        raise invalid_payload()
    if not isinstance(payload["checksum"], str):
        raise invalid_payload()
    if payload["width"] is not None and (
        not _is_strict_int(payload["width"]) or payload["width"] < 0
    ):
        raise invalid_payload()
    if payload["height"] is not None and (
        not _is_strict_int(payload["height"]) or payload["height"] < 0
    ):
        raise invalid_payload()
    if not isinstance(payload["created_at"], str):
        raise invalid_payload()
    return payload


def _validate_candidate_media_asset_create_response(
    payload: dict[str, object],
) -> dict[str, object]:
    return _validate_candidate_media_asset_contract(
        payload,
        error_message=_MEDIA_ASSET_CREATE_VALIDATION_ERROR,
    )


def _validate_candidate_media_asset_delete_response(
    payload: dict[str, object],
) -> dict[str, object]:
    if not isinstance(payload, dict) or set(payload.keys()) != {
        "asset_id",
        "storage_path",
        "asset_deleted",
    }:
        raise CandidateWriteClientError(
            _MEDIA_ASSET_DELETE_VALIDATION_ERROR,
            status_code=502,
            body={"error": _MEDIA_ASSET_DELETE_VALIDATION_ERROR},
        )
    try:
        uuid.UUID(str(payload["asset_id"]))
    except ValueError:
        raise CandidateWriteClientError(
            _MEDIA_ASSET_DELETE_VALIDATION_ERROR,
            status_code=502,
            body={"error": _MEDIA_ASSET_DELETE_VALIDATION_ERROR},
        ) from None
    if not isinstance(payload["storage_path"], str) or not isinstance(
        payload["asset_deleted"], bool
    ):
        raise CandidateWriteClientError(
            _MEDIA_ASSET_DELETE_VALIDATION_ERROR,
            status_code=502,
            body={"error": _MEDIA_ASSET_DELETE_VALIDATION_ERROR},
        )
    return payload


def _validate_candidate_media_asset_list_response(
    payload: dict[str, object],
) -> dict[str, object]:
    if not isinstance(payload, dict) or set(payload.keys()) != {"assets"}:
        raise CandidateWriteClientError(
            _MEDIA_ASSET_LIST_VALIDATION_ERROR,
            status_code=502,
            body={"error": _MEDIA_ASSET_LIST_VALIDATION_ERROR},
        )
    assets = payload["assets"]
    if not isinstance(assets, list):
        raise CandidateWriteClientError(
            _MEDIA_ASSET_LIST_VALIDATION_ERROR,
            status_code=502,
            body={"error": _MEDIA_ASSET_LIST_VALIDATION_ERROR},
        )
    for asset in assets:
        if not isinstance(asset, dict):
            raise CandidateWriteClientError(
                _MEDIA_ASSET_LIST_VALIDATION_ERROR,
                status_code=502,
                body={"error": _MEDIA_ASSET_LIST_VALIDATION_ERROR},
            )
        _validate_candidate_media_asset_contract(
            asset,
            error_message=_MEDIA_ASSET_LIST_VALIDATION_ERROR,
        )
    return payload


def _validate_candidate_media_asset_lookup_response(
    payload: dict[str, object],
) -> dict[str, object]:
    return _validate_candidate_media_asset_contract(
        payload,
        error_message=_MEDIA_ASSET_LOOKUP_VALIDATION_ERROR,
    )


def _validate_candidate_media_upload_public_route_candidate_response(
    payload: dict[str, object],
) -> dict[str, object]:
    if not isinstance(payload, dict) or set(payload.keys()) != {
        "user_id",
        "storage_path",
        "mime_type",
        "public_route_candidate_valid",
    }:
        raise CandidateWriteClientError(
            _MEDIA_UPLOAD_PUBLIC_ROUTE_CANDIDATE_VALIDATION_ERROR,
            status_code=502,
            body={"error": _MEDIA_UPLOAD_PUBLIC_ROUTE_CANDIDATE_VALIDATION_ERROR},
        )
    try:
        uuid.UUID(str(payload["user_id"]))
    except ValueError:
        raise CandidateWriteClientError(
            _MEDIA_UPLOAD_PUBLIC_ROUTE_CANDIDATE_VALIDATION_ERROR,
            status_code=502,
            body={"error": _MEDIA_UPLOAD_PUBLIC_ROUTE_CANDIDATE_VALIDATION_ERROR},
        ) from None
    if not isinstance(payload["storage_path"], str) or not isinstance(
        payload["mime_type"], str
    ) or not isinstance(payload["public_route_candidate_valid"], bool):
        raise CandidateWriteClientError(
            _MEDIA_UPLOAD_PUBLIC_ROUTE_CANDIDATE_VALIDATION_ERROR,
            status_code=502,
            body={"error": _MEDIA_UPLOAD_PUBLIC_ROUTE_CANDIDATE_VALIDATION_ERROR},
        )
    return payload


def _validate_candidate_media_upload_create_response(
    payload: dict[str, object],
) -> dict[str, object]:
    if not isinstance(payload, dict) or set(payload.keys()) != {
        "asset",
        "bytes_written",
        "rollback_on_db_failure",
    }:
        raise CandidateWriteClientError(
            _MEDIA_UPLOAD_CREATE_VALIDATION_ERROR,
            status_code=502,
            body={"error": _MEDIA_UPLOAD_CREATE_VALIDATION_ERROR},
        )
    asset = payload["asset"]
    if not isinstance(asset, dict):
        raise CandidateWriteClientError(
            _MEDIA_UPLOAD_CREATE_VALIDATION_ERROR,
            status_code=502,
            body={"error": _MEDIA_UPLOAD_CREATE_VALIDATION_ERROR},
        )
    _validate_candidate_media_asset_contract(
        asset,
        error_message=_MEDIA_UPLOAD_CREATE_VALIDATION_ERROR,
    )
    if not _is_strict_int(payload["bytes_written"]) or payload["bytes_written"] < 0:
        raise CandidateWriteClientError(
            _MEDIA_UPLOAD_CREATE_VALIDATION_ERROR,
            status_code=502,
            body={"error": _MEDIA_UPLOAD_CREATE_VALIDATION_ERROR},
        )
    if not isinstance(payload["rollback_on_db_failure"], bool):
        raise CandidateWriteClientError(
            _MEDIA_UPLOAD_CREATE_VALIDATION_ERROR,
            status_code=502,
            body={"error": _MEDIA_UPLOAD_CREATE_VALIDATION_ERROR},
        )
    return payload


def _validate_candidate_media_upload_delete_response(
    payload: dict[str, object],
) -> dict[str, object]:
    if not isinstance(payload, dict) or set(payload.keys()) != {"asset", "file_deleted"}:
        raise CandidateWriteClientError(
            _MEDIA_UPLOAD_DELETE_VALIDATION_ERROR,
            status_code=502,
            body={"error": _MEDIA_UPLOAD_DELETE_VALIDATION_ERROR},
        )
    asset = payload["asset"]
    if not isinstance(asset, dict):
        raise CandidateWriteClientError(
            _MEDIA_UPLOAD_DELETE_VALIDATION_ERROR,
            status_code=502,
            body={"error": _MEDIA_UPLOAD_DELETE_VALIDATION_ERROR},
        )
    _validate_candidate_media_asset_delete_response(asset)
    if not isinstance(payload["file_deleted"], bool):
        raise CandidateWriteClientError(
            _MEDIA_UPLOAD_DELETE_VALIDATION_ERROR,
            status_code=502,
            body={"error": _MEDIA_UPLOAD_DELETE_VALIDATION_ERROR},
        )
    return payload


def _validate_candidate_message_media_owner_gate_response(
    payload: dict[str, object],
) -> dict[str, object]:
    if not isinstance(payload, dict) or set(payload.keys()) != {
        "user_id",
        "message_id",
        "media_asset_id",
        "same_user_owner",
    }:
        raise CandidateWriteClientError(
            _MESSAGE_MEDIA_OWNER_GATE_VALIDATION_ERROR,
            status_code=502,
            body={"error": _MESSAGE_MEDIA_OWNER_GATE_VALIDATION_ERROR},
        )
    for key in ("user_id", "message_id", "media_asset_id"):
        try:
            uuid.UUID(str(payload[key]))
        except ValueError:
            raise CandidateWriteClientError(
                _MESSAGE_MEDIA_OWNER_GATE_VALIDATION_ERROR,
                status_code=502,
                body={"error": _MESSAGE_MEDIA_OWNER_GATE_VALIDATION_ERROR},
            ) from None
    if not isinstance(payload["same_user_owner"], bool):
        raise CandidateWriteClientError(
            _MESSAGE_MEDIA_OWNER_GATE_VALIDATION_ERROR,
            status_code=502,
            body={"error": _MESSAGE_MEDIA_OWNER_GATE_VALIDATION_ERROR},
        )
    return payload


def _validate_candidate_message_media_link_response(
    payload: dict[str, object],
) -> dict[str, object]:
    if not isinstance(payload, dict) or set(payload.keys()) != {
        "id",
        "message_id",
        "media_asset_id",
        "display_order",
        "created_at",
    }:
        raise CandidateWriteClientError(
            _MESSAGE_MEDIA_LINK_VALIDATION_ERROR,
            status_code=502,
            body={"error": _MESSAGE_MEDIA_LINK_VALIDATION_ERROR},
        )
    for key in ("id", "message_id", "media_asset_id"):
        try:
            uuid.UUID(str(payload[key]))
        except ValueError:
            raise CandidateWriteClientError(
                _MESSAGE_MEDIA_LINK_VALIDATION_ERROR,
                status_code=502,
                body={"error": _MESSAGE_MEDIA_LINK_VALIDATION_ERROR},
            ) from None
    if not _is_strict_int(payload["display_order"]) or payload["display_order"] < 0:
        raise CandidateWriteClientError(
            _MESSAGE_MEDIA_LINK_VALIDATION_ERROR,
            status_code=502,
            body={"error": _MESSAGE_MEDIA_LINK_VALIDATION_ERROR},
        )
    if not isinstance(payload["created_at"], str):
        raise CandidateWriteClientError(
            _MESSAGE_MEDIA_LINK_VALIDATION_ERROR,
            status_code=502,
            body={"error": _MESSAGE_MEDIA_LINK_VALIDATION_ERROR},
        )
    return payload


async def materialize_candidate_media_storage_path(
    *,
    user_id: uuid.UUID,
    filename: str,
    detected_mime_type: str | None = None,
    allowed_mime_prefixes: list[str] | None = None,
) -> dict[str, Any]:
    return _validate_candidate_media_storage_path_response(
        await _post_internal_object_response(
            "/_internal/media/storage-path/materialize",
            {
                "user_id": str(user_id),
                "filename": filename,
                "detected_mime_type": detected_mime_type,
                "allowed_mime_prefixes": allowed_mime_prefixes or [],
            },
            "Rust media storage-path materialize endpoint returned non-object JSON",
        )
    )


async def write_candidate_media_file(
    *,
    storage_path: str,
    content_bytes: list[int],
) -> dict[str, Any]:
    return _validate_candidate_media_file_write_response(
        await _post_internal_object_response(
            "/_internal/media/file/write",
            {
                "storage_path": storage_path,
                "content_bytes": content_bytes,
            },
            "Rust media file write endpoint returned non-object JSON",
        )
    )


async def delete_candidate_media_file(
    *,
    storage_path: str,
) -> dict[str, Any]:
    return _validate_candidate_media_file_delete_response(
        await _post_internal_object_response(
            "/_internal/media/file/delete",
            {
                "storage_path": storage_path,
            },
            "Rust media file delete endpoint returned non-object JSON",
        )
    )


async def probe_candidate_media_file_visibility(
    *,
    storage_path: str,
) -> dict[str, Any]:
    return _validate_candidate_media_file_visibility_response(
        await _post_internal_object_response(
            "/_internal/media/file/visibility",
            {
                "storage_path": storage_path,
            },
            "Rust media file visibility endpoint returned non-object JSON",
        )
    )


async def create_candidate_media_asset(
    *,
    user_id: uuid.UUID,
    filename: str,
    storage_path: str,
    mime_type: str,
    file_size: int,
    checksum: str,
    width: int | None = None,
    height: int | None = None,
) -> dict[str, Any]:
    return _validate_candidate_media_asset_create_response(
        await _post_internal_object_response(
            "/_internal/media/asset/create",
            {
                "user_id": str(user_id),
                "filename": filename,
                "storage_path": storage_path,
                "mime_type": mime_type,
                "file_size": file_size,
                "checksum": checksum,
                "width": width,
                "height": height,
            },
            "Rust media asset create endpoint returned non-object JSON",
        )
    )


async def delete_candidate_media_asset(
    *,
    user_id: uuid.UUID,
    asset_id: uuid.UUID,
    storage_path: str,
) -> dict[str, Any]:
    return _validate_candidate_media_asset_delete_response(
        await _post_internal_object_response(
            "/_internal/media/asset/delete",
            {
                "user_id": str(user_id),
                "asset_id": str(asset_id),
                "storage_path": storage_path,
            },
            "Rust media asset delete endpoint returned non-object JSON",
        )
    )


async def list_candidate_media_assets(
    *,
    user_id: uuid.UUID,
) -> dict[str, Any]:
    return _validate_candidate_media_asset_list_response(
        await _post_internal_object_response(
            "/_internal/media/asset/list",
            {
                "user_id": str(user_id),
            },
            "Rust media asset list endpoint returned non-object JSON",
        )
    )


async def lookup_candidate_media_asset(
    *,
    asset_id: uuid.UUID,
) -> dict[str, Any] | None:
    body = await _post_internal_object_or_null_response(
        "/_internal/media/asset/lookup",
        {
            "asset_id": str(asset_id),
        },
        "Rust media asset lookup endpoint returned unexpected JSON",
    )
    if body is None:
        return None
    return _validate_candidate_media_asset_lookup_response(body)


async def validate_candidate_media_upload_public_route_candidate(
    *,
    user_id: uuid.UUID,
    filename: str,
    storage_path: str,
    mime_type: str,
    file_size: int,
    checksum: str,
    content_bytes: list[int],
    allowed_mime_prefixes: list[str] | None = None,
    width: int | None = None,
    height: int | None = None,
) -> dict[str, Any]:
    return _validate_candidate_media_upload_public_route_candidate_response(
        await _post_internal_object_response(
            "/_internal/media/upload/public-route-candidate/validate",
            {
                "user_id": str(user_id),
                "filename": filename,
                "storage_path": storage_path,
                "mime_type": mime_type,
                "allowed_mime_prefixes": allowed_mime_prefixes or [],
                "file_size": file_size,
                "checksum": checksum,
                "width": width,
                "height": height,
                "content_bytes": content_bytes,
            },
            "Rust media upload public-route candidate validator returned non-object JSON",
        )
    )


async def create_candidate_media_upload(
    *,
    user_id: uuid.UUID,
    filename: str,
    storage_path: str,
    mime_type: str,
    file_size: int,
    checksum: str,
    content_bytes: list[int],
    allowed_mime_prefixes: list[str] | None = None,
    width: int | None = None,
    height: int | None = None,
) -> dict[str, Any]:
    return _validate_candidate_media_upload_create_response(
        await _post_internal_object_response(
            "/_internal/media/upload/create",
            {
                "user_id": str(user_id),
                "filename": filename,
                "storage_path": storage_path,
                "mime_type": mime_type,
                "allowed_mime_prefixes": allowed_mime_prefixes or [],
                "file_size": file_size,
                "checksum": checksum,
                "width": width,
                "height": height,
                "content_bytes": content_bytes,
            },
            "Rust media upload create endpoint returned non-object JSON",
        )
    )


async def delete_candidate_media_upload(
    *,
    user_id: uuid.UUID,
    asset_id: uuid.UUID,
    storage_path: str,
) -> dict[str, Any]:
    return _validate_candidate_media_upload_delete_response(
        await _post_internal_object_response(
            "/_internal/media/upload/delete",
            {
                "user_id": str(user_id),
                "asset_id": str(asset_id),
                "storage_path": storage_path,
            },
            "Rust media upload delete endpoint returned non-object JSON",
        )
    )


async def validate_candidate_message_media_owner_gate(
    *,
    user_id: uuid.UUID,
    message_id: uuid.UUID,
    media_asset_id: uuid.UUID,
) -> dict[str, Any]:
    return _validate_candidate_message_media_owner_gate_response(
        await _post_internal_object_response(
            "/_internal/message-media/owner-gate",
            {
                "user_id": str(user_id),
                "message_id": str(message_id),
                "media_asset_id": str(media_asset_id),
            },
            "Rust message media owner-gate endpoint returned non-object JSON",
        )
    )


async def link_candidate_message_media(
    *,
    user_id: uuid.UUID,
    message_id: uuid.UUID,
    media_asset_id: uuid.UUID,
    display_order: int = 0,
) -> dict[str, Any]:
    return _validate_candidate_message_media_link_response(
        await _post_internal_object_response(
            "/_internal/message-media/link",
            {
                "user_id": str(user_id),
                "message_id": str(message_id),
                "media_asset_id": str(media_asset_id),
                "display_order": display_order,
            },
            "Rust message media link endpoint returned non-object JSON",
        )
    )


async def materialize_candidate_memory_rebuild_start_conflict_error() -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/memory-rebuild/control-plane/error/start-conflict/materialize",
        {},
        "Rust memory rebuild start-conflict endpoint returned non-object JSON",
    )


async def materialize_candidate_memory_rebuild_status_not_found_error() -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/memory-rebuild/control-plane/error/status-not-found/materialize",
        {},
        "Rust memory rebuild status-not-found endpoint returned non-object JSON",
    )


async def materialize_candidate_memory_rebuild_cancel_not_found_error() -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/memory-rebuild/control-plane/error/cancel-not-found/materialize",
        {},
        "Rust memory rebuild cancel-not-found endpoint returned non-object JSON",
    )


async def materialize_candidate_memory_rebuild_start_enqueue_failure_error() -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/memory-rebuild/control-plane/error/start-enqueue-failure/materialize",
        {},
        "Rust memory rebuild start-enqueue-failure endpoint returned non-object JSON",
    )


async def materialize_candidate_memory_table_fill_scheme_not_found_detail() -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/memory/table-fill/error/scheme-not-found/materialize",
        {},
        "Rust memory table-fill scheme not-found endpoint returned non-object JSON",
    )


async def materialize_candidate_memory_table_fill_block_not_found_detail() -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/memory/table-fill/error/block-not-found/materialize",
        {},
        "Rust memory table-fill block not-found endpoint returned non-object JSON",
    )


async def preflight_candidate_memory_vector_clear(
    *,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
) -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/memory/vectors/clear-boundary/preflight",
        {
            "user_id": str(user_id),
            "character_id": str(character_id),
        },
        "Rust memory vector clear preflight endpoint returned non-object JSON",
    )


async def preflight_candidate_memory_table_scheme_create(
    *,
    user_id: uuid.UUID,
    name: str,
    description: str | None,
    tables: dict[str, Any],
) -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/memory/table-schemes/create-boundary/preflight",
        {
            "user_id": str(user_id),
            "name": name,
            "description": description,
            "tables": _candidate_json_safe(tables),
        },
        "Rust memory table-scheme create preflight endpoint returned non-object JSON",
    )


async def preflight_candidate_memory_table_scheme_update(
    *,
    user_id: uuid.UUID,
    scheme_id: uuid.UUID,
    update_fields: list[str],
    name: str | None = None,
    description: str | None = None,
    tables: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/memory/table-schemes/update-boundary/preflight",
        {
            "user_id": str(user_id),
            "scheme_id": str(scheme_id),
            "update_fields": update_fields,
            "name": name,
            "description": description,
            "tables": _candidate_json_safe(tables) if tables is not None else None,
        },
        "Rust memory table-scheme update preflight endpoint returned non-object JSON",
    )


async def preflight_candidate_memory_table_scheme_delete(
    *,
    user_id: uuid.UUID,
    scheme_id: uuid.UUID,
) -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/memory/table-schemes/delete-boundary/preflight",
        {
            "user_id": str(user_id),
            "scheme_id": str(scheme_id),
        },
        "Rust memory table-scheme delete preflight endpoint returned non-object JSON",
    )


async def preflight_candidate_memory_table_scheme_duplicate(
    *,
    user_id: uuid.UUID,
    scheme_id: uuid.UUID,
) -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/memory/table-schemes/duplicate-boundary/preflight",
        {
            "user_id": str(user_id),
            "scheme_id": str(scheme_id),
        },
        "Rust memory table-scheme duplicate preflight endpoint returned non-object JSON",
    )


async def preflight_candidate_memory_table_fill_scheme_create(
    *,
    user_id: uuid.UUID,
    name: str,
    prompt_text: str,
    temperature: float,
    blocks: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    block_payload = _candidate_json_safe(blocks or [])
    return await _post_internal_object_response(
        "/_internal/memory/table-fill/schemes/create-boundary/preflight",
        {
            "user_id": str(user_id),
            "name": name,
            "prompt_text": prompt_text,
            "temperature": temperature,
            "block_count": len(blocks or []),
            "blocks": block_payload,
        },
        "Rust memory table-fill scheme create preflight endpoint returned non-object JSON",
    )


async def preflight_candidate_memory_table_fill_scheme_update(
    *,
    user_id: uuid.UUID,
    scheme_id: uuid.UUID,
    update_fields: list[str],
) -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/memory/table-fill/schemes/update-boundary/preflight",
        {
            "user_id": str(user_id),
            "scheme_id": str(scheme_id),
            "update_fields": update_fields,
        },
        "Rust memory table-fill scheme update preflight endpoint returned non-object JSON",
    )


async def preflight_candidate_memory_table_fill_auto_config_upsert(
    *,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    enabled: bool,
    scheme_id: uuid.UUID | None,
    table_scheme_id: uuid.UUID | None,
    context_depth: int,
    update_frequency: int,
    table_configs: dict[str, Any],
) -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/memory/table-fill/auto-config/upsert-boundary/preflight",
        {
            "user_id": str(user_id),
            "character_id": str(character_id),
            "enabled": enabled,
            "scheme_id": str(scheme_id) if scheme_id is not None else None,
            "table_scheme_id": str(table_scheme_id) if table_scheme_id is not None else None,
            "context_depth": context_depth,
            "update_frequency": update_frequency,
            "table_configs": _candidate_json_safe(table_configs),
        },
        "Rust memory table-fill auto-config upsert preflight endpoint returned non-object JSON",
    )


async def preflight_candidate_memory_table_fill_scheme_block_create(
    *,
    user_id: uuid.UUID,
    scheme_id: uuid.UUID,
    role: str,
    title: str,
    content: str,
    enabled: bool,
    order_no: int,
) -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/memory/table-fill/schemes/blocks/create-boundary/preflight",
        {
            "user_id": str(user_id),
            "scheme_id": str(scheme_id),
            "role": role,
            "title": title,
            "content": content,
            "enabled": enabled,
            "order_no": order_no,
        },
        "Rust memory table-fill scheme block create preflight endpoint returned non-object JSON",
    )


async def preflight_candidate_memory_table_fill_scheme_block_update(
    *,
    user_id: uuid.UUID,
    block_id: uuid.UUID,
    update_fields: list[str],
    role: str | None = None,
    title: str | None = None,
    content: str | None = None,
    enabled: bool | None = None,
    order_no: int | None = None,
) -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/memory/table-fill/schemes/blocks/update-boundary/preflight",
        {
            "user_id": str(user_id),
            "block_id": str(block_id),
            "update_fields": update_fields,
            "role": role,
            "title": title,
            "content": content,
            "enabled": enabled,
            "order_no": order_no,
        },
        "Rust memory table-fill scheme block update preflight endpoint returned non-object JSON",
    )


async def preflight_candidate_memory_table_fill_scheme_block_delete(
    *,
    user_id: uuid.UUID,
    block_id: uuid.UUID,
) -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/memory/table-fill/schemes/blocks/delete-boundary/preflight",
        {
            "user_id": str(user_id),
            "block_id": str(block_id),
        },
        "Rust memory table-fill scheme block delete preflight endpoint returned non-object JSON",
    )


async def preflight_candidate_memory_table_fill_scheme_block_reorder(
    *,
    user_id: uuid.UUID,
    scheme_id: uuid.UUID,
    block_ids: list[uuid.UUID],
) -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/memory/table-fill/schemes/blocks/reorder-boundary/preflight",
        {
            "user_id": str(user_id),
            "scheme_id": str(scheme_id),
            "block_ids": [str(block_id) for block_id in block_ids],
        },
        "Rust memory table-fill scheme block reorder preflight endpoint returned non-object JSON",
    )


async def materialize_candidate_provider_validation_plan(
    *,
    provider: str,
    base_url: str | None,
) -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/provider-validation/plan",
        {
            "provider": provider,
            "base_url": base_url,
        },
        "Rust provider validation plan endpoint returned non-object JSON",
    )


async def materialize_candidate_provider_validation_result(
    *,
    status_code: int,
) -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/provider-validation/result",
        status_code,
        "Rust provider validation result endpoint returned non-object JSON",
    )


async def materialize_candidate_model_preset_request_filter(
    *,
    preset_type: str,
) -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/model-presets/request-filter",
        {
            "preset_type": preset_type,
        },
        "Rust model preset request-filter endpoint returned non-object JSON",
    )


async def materialize_candidate_model_preset_canonical_type(
    *,
    preset_type: str | None,
    provider: str,
    model_name: str,
) -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/model-presets/canonical-type",
        {
            "preset_type": preset_type,
            "provider": provider,
            "model_name": model_name,
        },
        "Rust model preset canonical-type endpoint returned non-object JSON",
    )


async def materialize_candidate_model_preset_not_found_detail() -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/model-presets/error/not-found/materialize",
        {},
        "Rust model preset not-found endpoint returned non-object JSON",
    )


async def materialize_candidate_provider_credential_not_found_detail() -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/providers/credentials/error/not-found/materialize",
        {},
        "Rust provider credential not-found endpoint returned non-object JSON",
    )


async def materialize_candidate_conversation_not_found_detail() -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/conversations/error/not-found/materialize",
        {},
        "Rust conversation not-found endpoint returned non-object JSON",
    )


async def materialize_candidate_message_not_found_detail() -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/conversations/error/message-not-found/materialize",
        {},
        "Rust conversation message-not-found endpoint returned non-object JSON",
    )


async def materialize_candidate_settings_model_preset_validation(
    *,
    task_type: str,
    preset_type: str | None,
    provider: str,
    model_name: str,
) -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/settings-models/validate-preset",
        {
            "task_type": task_type,
            "preset_type": preset_type,
            "provider": provider,
            "model_name": model_name,
        },
        "Rust settings-model validate-preset endpoint returned non-object JSON",
    )


async def materialize_candidate_provider_model_policy_lookup(
    *,
    provider: str,
    base_url: str | None,
    openai_compat_litellm_enabled: bool,
    task_type: str | None,
) -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/provider-model-policy/lookup",
        {
            "provider": provider,
            "base_url": base_url,
            "openai_compat_litellm_enabled": openai_compat_litellm_enabled,
            "task_type": task_type,
        },
        "Rust provider-model-policy lookup endpoint returned non-object JSON",
    )


async def get_candidate_prompt_variable_catalog() -> dict[str, Any]:
    return await _get_internal_object_response(
        "/_internal/prompts/variable-catalog",
        "Rust prompt variable catalog endpoint returned non-object JSON",
    )


async def get_candidate_prompt_default_scaffolding() -> dict[str, Any]:
    return await _get_internal_object_response(
        "/_internal/prompts/default-scaffolding",
        "Rust prompt default scaffolding endpoint returned non-object JSON",
    )


async def materialize_candidate_prompt_block_not_found_detail() -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/prompts/error/block-not-found/materialize",
        {},
        "Rust prompt block not-found endpoint returned non-object JSON",
    )


async def materialize_candidate_prompt_template_not_found_detail() -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/prompts/error/template-not-found/materialize",
        {},
        "Rust prompt template not-found endpoint returned non-object JSON",
    )


async def materialize_candidate_prompt_scheme_not_found_detail() -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/prompts/error/scheme-not-found/materialize",
        {},
        "Rust prompt scheme not-found endpoint returned non-object JSON",
    )


async def build_candidate_character_memory_recall_create_payload(
    *,
    memory_recall_config: dict[str, Any] | None,
) -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/character-memory/recall/create-payload",
        {
            "memory_recall_config": memory_recall_config,
        },
        "Rust character memory recall create endpoint returned non-object JSON",
    )


async def build_candidate_character_write_create_defaults_payload(
    *,
    request_payload: dict[str, Any],
) -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/characters/write-defaults/create-payload",
        request_payload,
        "Rust character write create defaults endpoint returned non-object JSON",
    )


async def build_candidate_character_write_update_defaults_payload(
    *,
    request_payload: dict[str, Any],
) -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/characters/write-defaults/update-payload",
        request_payload,
        "Rust character write update defaults endpoint returned non-object JSON",
    )


async def preflight_candidate_character_create(
    *,
    user_id: uuid.UUID,
    create_fields: list[str],
) -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/characters/create-boundary/preflight",
        {
            "user_id": str(user_id),
            "create_fields": create_fields,
        },
        "Rust character create preflight endpoint returned non-object JSON",
    )


async def build_candidate_character_memory_recall_update_payload(
    *,
    request_payload: dict[str, Any],
) -> dict[str, Any] | None:
    return await _post_internal_object_or_null_response(
        "/_internal/character-memory/recall/update-payload",
        request_payload,
        "Rust character memory recall update endpoint returned unexpected JSON",
    )


async def build_candidate_character_memory_recall_response_payload(
    *,
    stored_memory_recall_config: dict[str, Any] | None,
) -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/character-memory/recall/response-payload",
        {
            "stored_memory_recall_config": stored_memory_recall_config,
        },
        "Rust character memory recall response endpoint returned non-object JSON",
    )


async def apply_candidate_character_memory_toggle_patch(
    *,
    current_state: dict[str, bool],
    patch: dict[str, Any],
) -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/character-memory/toggles/apply",
        {
            "current_state": current_state,
            "patch": patch,
        },
        "Rust character memory toggle endpoint returned non-object JSON",
    )


async def preflight_candidate_character_delete(
    *,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
) -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/characters/delete-boundary/preflight",
        {
            "user_id": str(user_id),
            "character_id": str(character_id),
        },
        "Rust character delete preflight endpoint returned non-object JSON",
    )


async def preflight_candidate_conversation_delete(
    *,
    user_id: uuid.UUID,
    conversation_id: uuid.UUID,
) -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/conversations/delete-boundary/preflight",
        {
            "user_id": str(user_id),
            "conversation_id": str(conversation_id),
        },
        "Rust conversation delete preflight endpoint returned non-object JSON",
    )


async def preflight_candidate_conversation_create(
    *,
    user_id: uuid.UUID,
    create_fields: list[str],
) -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/conversations/create-boundary/preflight",
        {
            "user_id": str(user_id),
            "create_fields": create_fields,
        },
        "Rust conversation create preflight endpoint returned non-object JSON",
    )


async def preflight_candidate_conversation_update(
    *,
    user_id: uuid.UUID,
    conversation_id: uuid.UUID,
    update_fields: list[str],
) -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/conversations/update-boundary/preflight",
        {
            "user_id": str(user_id),
            "conversation_id": str(conversation_id),
            "update_fields": update_fields,
        },
        "Rust conversation update preflight endpoint returned non-object JSON",
    )


async def preflight_candidate_conversation_branch_switch(
    *,
    user_id: uuid.UUID,
    conversation_id: uuid.UUID,
    message_id: uuid.UUID,
) -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/conversations/branch-switch-boundary/preflight",
        {
            "user_id": str(user_id),
            "conversation_id": str(conversation_id),
            "message_id": str(message_id),
        },
        "Rust conversation branch-switch preflight endpoint returned non-object JSON",
    )


async def preflight_candidate_conversation_message_edit(
    *,
    user_id: uuid.UUID,
    message_id: uuid.UUID,
    update_fields: list[str],
) -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/conversations/message-edit-boundary/preflight",
        {
            "user_id": str(user_id),
            "message_id": str(message_id),
            "update_fields": update_fields,
        },
        "Rust conversation message-edit preflight endpoint returned non-object JSON",
    )


async def preflight_candidate_conversation_message_delete(
    *,
    user_id: uuid.UUID,
    conversation_id: uuid.UUID,
    message_id: uuid.UUID,
) -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/conversations/message-delete-boundary/preflight",
        {
            "user_id": str(user_id),
            "conversation_id": str(conversation_id),
            "message_id": str(message_id),
        },
        "Rust conversation message-delete preflight endpoint returned non-object JSON",
    )


async def preflight_candidate_conversation_message_regenerate(
    *,
    user_id: uuid.UUID,
    message_id: uuid.UUID,
) -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/conversations/message-regenerate-boundary/preflight",
        {
            "user_id": str(user_id),
            "message_id": str(message_id),
        },
        "Rust conversation message-regenerate preflight endpoint returned non-object JSON",
    )


async def preflight_candidate_conversation_message_send(
    *,
    user_id: uuid.UUID,
    conversation_id: uuid.UUID,
    parent_id: uuid.UUID | None,
    has_content: bool,
    sticker_id: uuid.UUID | None,
    media_asset_ids: list[uuid.UUID] | None,
) -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/conversations/message-send-boundary/preflight",
        {
            "user_id": str(user_id),
            "conversation_id": str(conversation_id),
            "parent_id": str(parent_id) if parent_id else None,
            "has_content": has_content,
            "sticker_id": str(sticker_id) if sticker_id else None,
            "media_asset_ids": [str(item) for item in (media_asset_ids or [])],
        },
        "Rust conversation message-send preflight endpoint returned non-object JSON",
    )


async def preflight_candidate_conversation_chat_import(
    *,
    user_id: uuid.UUID,
    conversation_id: uuid.UUID,
    import_format: str,
    filename: str,
    file_size_bytes: int,
) -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/conversations/chat-import-boundary/preflight",
        {
            "user_id": str(user_id),
            "conversation_id": str(conversation_id),
            "import_format": import_format,
            "filename": filename,
            "file_size_bytes": file_size_bytes,
        },
        "Rust conversation chat-import preflight endpoint returned non-object JSON",
    )


async def preflight_candidate_conversation_message_batch_delete(
    *,
    user_id: uuid.UUID,
    conversation_id: uuid.UUID,
    anchor_message_id: uuid.UUID,
) -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/conversations/message-batch-delete-boundary/preflight",
        {
            "user_id": str(user_id),
            "conversation_id": str(conversation_id),
            "anchor_message_id": str(anchor_message_id),
        },
        "Rust conversation message batch-delete preflight endpoint returned non-object JSON",
    )


async def preflight_candidate_character_update(
    *,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    update_fields: list[str],
) -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/characters/update-boundary/preflight",
        {
            "user_id": str(user_id),
            "character_id": str(character_id),
            "update_fields": update_fields,
        },
        "Rust character update preflight endpoint returned non-object JSON",
    )


async def materialize_candidate_character_not_found_detail() -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/characters/error/not-found/materialize",
        {},
        "Rust character not-found endpoint returned non-object JSON",
    )


async def orchestrate_candidate_memory_rebuild_start(
    *,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    mode: str,
    start_from: int | None,
) -> dict[str, Any]:
    if mode in (
        MemoryRebuildMode.VECTORS,
        MemoryRebuildMode.TABLE_FILL,
        MemoryRebuildMode.ALL,
    ):
        return await _post_internal_object_response(
            "/_internal/candidate-write/memory-rebuild-runtime/start",
            {
                "user_id": str(user_id),
                "character_id": str(character_id),
                "mode": mode,
                "start_from": start_from,
            },
            "Rust memory rebuild runtime start endpoint returned non-object JSON",
        )
    return await _post_internal_object_response(
        "/_internal/memory-rebuild/control-plane/start-orchestration",
        {
            "user_id": str(user_id),
            "character_id": str(character_id),
            "mode": mode,
            "start_from": start_from,
        },
        "Rust memory rebuild start-orchestration endpoint returned non-object JSON",
    )


async def materialize_candidate_memory_rebuild_runtime_start_gate(
    *,
    mode: str,
) -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/candidate-write/memory-rebuild-runtime/start-gate",
        {"mode": mode},
        "Rust memory rebuild runtime start gate endpoint returned non-object JSON",
    )


async def orchestrate_candidate_memory_rebuild_cancel(
    *,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    job_id: uuid.UUID,
    discard: bool,
) -> dict[str, Any]:
    try:
        return await _post_internal_object_response(
            "/_internal/candidate-write/memory-rebuild-runtime/cancel",
            {
                "user_id": str(user_id),
                "character_id": str(character_id),
                "job_id": str(job_id),
                "discard": discard,
            },
            "Rust memory rebuild runtime cancel endpoint returned non-object JSON",
        )
    except CandidateWriteClientError as err:
        if err.status_code not in (404, 422):
            raise
    return await _post_internal_object_response(
        "/_internal/memory-rebuild/control-plane/cancel-orchestration",
        {
            "user_id": str(user_id),
            "character_id": str(character_id),
            "job_id": str(job_id),
            "discard": discard,
        },
        "Rust memory rebuild cancel-orchestration endpoint returned non-object JSON",
    )


async def enqueue_candidate_backup_restore_vector_rebuilds(
    *,
    user_id: uuid.UUID,
    character_ids: list[uuid.UUID],
) -> dict[str, Any]:
    return await _post_internal_object_response(
        "/_internal/candidate-write/backup-restore/vector-rebuilds/enqueue",
        {
            "user_id": str(user_id),
            "character_ids": [str(character_id) for character_id in character_ids],
        },
        "Rust backup restore vector rebuild enqueue endpoint returned non-object JSON",
    )


async def create_candidate_message_start(
    *,
    conversation_id: uuid.UUID,
    parent_id: uuid.UUID,
    regen_group_id: uuid.UUID | None = None,
    message_id: uuid.UUID | None = None,
) -> dict[str, Any]:
    return await _post_candidate_write(
        "/_internal/candidate-write/message-start",
        {
            "conversation_id": str(conversation_id),
            "parent_id": str(parent_id),
            "regen_group_id": str(regen_group_id) if regen_group_id else None,
            "message_id": str(message_id) if message_id else None,
        },
    )


async def create_candidate_export_start(
    *,
    user_id: uuid.UUID,
) -> dict[str, Any]:
    return _validate_candidate_export_start_response(
        await _post_candidate_write(
            "/_internal/candidate-write/export/start",
            {
                "user_id": str(user_id),
            },
        )
    )


async def create_candidate_backup_start(
    *,
    user_id: uuid.UUID,
    target_date: str,
) -> dict[str, Any]:
    return _validate_candidate_backup_start_response(
        await _post_candidate_write(
            "/_internal/candidate-write/backup/start",
            {
                "user_id": str(user_id),
                "target_date": target_date,
            },
        )
    )


async def create_candidate_restore_start(
    *,
    user_id: uuid.UUID,
    filename: str,
) -> dict[str, Any]:
    return _validate_candidate_restore_start_response(
        await _post_candidate_write(
            "/_internal/candidate-write/restore/start",
            {
                "user_id": str(user_id),
                "filename": filename,
            },
        )
    )


def _validate_candidate_error_log_cleanup_trigger_response(
    payload: dict[str, object],
    *,
    expected_retention_days: int,
) -> dict[str, object]:
    if not isinstance(payload, dict) or set(payload.keys()) != {
        "status",
        "retention_days",
    }:
        raise CandidateWriteClientError(
            _ERROR_LOG_CLEANUP_TRIGGER_VALIDATION_ERROR,
            status_code=502,
            body={"error": _ERROR_LOG_CLEANUP_TRIGGER_VALIDATION_ERROR},
        )
    if payload["status"] != "cleanup_scheduled":
        raise CandidateWriteClientError(
            _ERROR_LOG_CLEANUP_TRIGGER_VALIDATION_ERROR,
            status_code=502,
            body={"error": _ERROR_LOG_CLEANUP_TRIGGER_VALIDATION_ERROR},
        )
    retention_days = payload["retention_days"]
    if (
        not _is_strict_int(retention_days)
        or retention_days != expected_retention_days
    ):
        raise CandidateWriteClientError(
            _ERROR_LOG_CLEANUP_TRIGGER_VALIDATION_ERROR,
            status_code=502,
            body={"error": _ERROR_LOG_CLEANUP_TRIGGER_VALIDATION_ERROR},
        )
    return payload


async def trigger_candidate_error_log_cleanup(
    *,
    retention_days: int,
    authorization: str | None = None,
) -> dict[str, Any]:
    headers = {"Authorization": authorization} if authorization else None
    return _validate_candidate_error_log_cleanup_trigger_response(
        await _post_api_shell(
            "/api/v1/admin/error-logs/cleanup",
            {"retention_days": retention_days},
            headers=headers,
        ),
        expected_retention_days=retention_days,
    )


def _validate_candidate_backup_start_response(
    payload: dict[str, object],
) -> dict[str, object]:
    if not isinstance(payload, dict) or set(payload.keys()) != {
        "job_id",
        "status",
        "target_date",
    }:
        raise CandidateWriteClientError(
            _BACKUP_START_VALIDATION_ERROR,
            status_code=502,
            body={"error": _BACKUP_START_VALIDATION_ERROR},
        )
    if not isinstance(payload["job_id"], str) or not isinstance(payload["status"], str):
        raise CandidateWriteClientError(
            _BACKUP_START_VALIDATION_ERROR,
            status_code=502,
            body={"error": _BACKUP_START_VALIDATION_ERROR},
        )
    if not isinstance(payload["target_date"], str):
        raise CandidateWriteClientError(
            _BACKUP_START_VALIDATION_ERROR,
            status_code=502,
            body={"error": _BACKUP_START_VALIDATION_ERROR},
        )
    return payload


def _validate_candidate_export_start_response(
    payload: dict[str, object],
) -> dict[str, object]:
    if not isinstance(payload, dict) or set(payload.keys()) != {
        "job_id",
        "status",
        "message",
    }:
        raise CandidateWriteClientError(
            _EXPORT_START_VALIDATION_ERROR,
            status_code=502,
            body={"error": _EXPORT_START_VALIDATION_ERROR},
        )
    if not isinstance(payload["job_id"], str) or not isinstance(payload["status"], str):
        raise CandidateWriteClientError(
            _EXPORT_START_VALIDATION_ERROR,
            status_code=502,
            body={"error": _EXPORT_START_VALIDATION_ERROR},
        )
    if not isinstance(payload["message"], str):
        raise CandidateWriteClientError(
            _EXPORT_START_VALIDATION_ERROR,
            status_code=502,
            body={"error": _EXPORT_START_VALIDATION_ERROR},
        )
    return payload


def _validate_candidate_restore_start_response(
    payload: dict[str, object],
) -> dict[str, object]:
    if not isinstance(payload, dict) or set(payload.keys()) != {
        "job_id",
        "status",
        "message",
    }:
        raise CandidateWriteClientError(
            _RESTORE_START_VALIDATION_ERROR,
            status_code=502,
            body={"error": _RESTORE_START_VALIDATION_ERROR},
        )
    if not isinstance(payload["job_id"], str) or not isinstance(payload["status"], str):
        raise CandidateWriteClientError(
            _RESTORE_START_VALIDATION_ERROR,
            status_code=502,
            body={"error": _RESTORE_START_VALIDATION_ERROR},
        )
    if not isinstance(payload["message"], str):
        raise CandidateWriteClientError(
            _RESTORE_START_VALIDATION_ERROR,
            status_code=502,
            body={"error": _RESTORE_START_VALIDATION_ERROR},
        )
    return payload


def _validate_candidate_backup_start_materialize_response(
    payload: dict[str, object],
) -> dict[str, object]:
    if not isinstance(payload, dict) or set(payload.keys()) != {
        "job_id",
        "status",
        "message",
        "target_date",
    }:
        raise CandidateWriteClientError(
            _BACKUP_START_MATERIALIZE_VALIDATION_ERROR,
            status_code=502,
            body={"error": _BACKUP_START_MATERIALIZE_VALIDATION_ERROR},
        )
    for key in ("job_id", "status", "message", "target_date"):
        if not isinstance(payload[key], str):
            raise CandidateWriteClientError(
                _BACKUP_START_MATERIALIZE_VALIDATION_ERROR,
                status_code=502,
                body={"error": _BACKUP_START_MATERIALIZE_VALIDATION_ERROR},
            )
    return payload


def _validate_candidate_export_start_materialize_response(
    payload: dict[str, object],
) -> dict[str, object]:
    if not isinstance(payload, dict) or set(payload.keys()) != {
        "job_id",
        "status",
        "message",
    }:
        raise CandidateWriteClientError(
            _EXPORT_START_MATERIALIZE_VALIDATION_ERROR,
            status_code=502,
            body={"error": _EXPORT_START_MATERIALIZE_VALIDATION_ERROR},
        )
    for key in ("job_id", "status", "message"):
        if not isinstance(payload[key], str):
            raise CandidateWriteClientError(
                _EXPORT_START_MATERIALIZE_VALIDATION_ERROR,
                status_code=502,
                body={"error": _EXPORT_START_MATERIALIZE_VALIDATION_ERROR},
            )
    return payload


def _validate_candidate_restore_start_materialize_response(
    payload: dict[str, object],
) -> dict[str, object]:
    if not isinstance(payload, dict) or set(payload.keys()) != {
        "job_id",
        "status",
        "message",
        "warnings",
    }:
        raise CandidateWriteClientError(
            _RESTORE_START_MATERIALIZE_VALIDATION_ERROR,
            status_code=502,
            body={"error": _RESTORE_START_MATERIALIZE_VALIDATION_ERROR},
        )
    for key in ("job_id", "status", "message"):
        if not isinstance(payload[key], str):
            raise CandidateWriteClientError(
                _RESTORE_START_MATERIALIZE_VALIDATION_ERROR,
                status_code=502,
                body={"error": _RESTORE_START_MATERIALIZE_VALIDATION_ERROR},
            )
    warnings = payload["warnings"]
    if warnings is not None and (
        not isinstance(warnings, list) or not all(isinstance(item, str) for item in warnings)
    ):
        raise CandidateWriteClientError(
            _RESTORE_START_MATERIALIZE_VALIDATION_ERROR,
            status_code=502,
            body={"error": _RESTORE_START_MATERIALIZE_VALIDATION_ERROR},
        )
    return payload


def _backup_validation_error(message: str) -> CandidateWriteClientError:
    return CandidateWriteClientError(
        message,
        status_code=502,
        body={"error": message},
    )


def _validate_candidate_backup_job_status_response(
    payload: dict[str, object],
) -> dict[str, object]:
    if not isinstance(payload, dict) or set(payload.keys()) != {
        "id",
        "job_type",
        "status",
        "result",
        "error_message",
        "created_at",
        "updated_at",
    }:
        raise _backup_validation_error(_BACKUP_JOB_STATUS_VALIDATION_ERROR)

    try:
        uuid.UUID(str(payload["id"]))
    except ValueError:
        raise _backup_validation_error(_BACKUP_JOB_STATUS_VALIDATION_ERROR) from None

    for key in ("job_type", "status", "created_at", "updated_at"):
        if not isinstance(payload[key], str):
            raise _backup_validation_error(_BACKUP_JOB_STATUS_VALIDATION_ERROR)

    result = payload["result"]
    if result is not None and not isinstance(result, dict):
        raise _backup_validation_error(_BACKUP_JOB_STATUS_VALIDATION_ERROR)

    error_message = payload["error_message"]
    if error_message is not None and not isinstance(error_message, str):
        raise _backup_validation_error(_BACKUP_JOB_STATUS_VALIDATION_ERROR)

    if payload["job_type"] == "export" and isinstance(result, dict):
        allowed_export_result_keys = {"download_ready", "filename", "size_bytes"}
        if not set(result.keys()).issubset(allowed_export_result_keys):
            raise _backup_validation_error(_BACKUP_JOB_STATUS_VALIDATION_ERROR)
        if "download_ready" not in result or not isinstance(
            result["download_ready"], bool
        ):
            raise _backup_validation_error(_BACKUP_JOB_STATUS_VALIDATION_ERROR)
        if "filename" in result and not isinstance(result["filename"], str):
            raise _backup_validation_error(_BACKUP_JOB_STATUS_VALIDATION_ERROR)
        if "size_bytes" in result and (
            not _is_strict_int(result["size_bytes"]) or result["size_bytes"] < 0
        ):
            raise _backup_validation_error(_BACKUP_JOB_STATUS_VALIDATION_ERROR)

    return payload


def _validate_candidate_backup_list_response(
    payload: dict[str, object],
) -> dict[str, object]:
    if not isinstance(payload, dict) or set(payload.keys()) != {"backups"}:
        raise _backup_validation_error(_BACKUP_LIST_VALIDATION_ERROR)

    backups = payload["backups"]
    if not isinstance(backups, list):
        raise _backup_validation_error(_BACKUP_LIST_VALIDATION_ERROR)

    for backup in backups:
        if not isinstance(backup, dict) or set(backup.keys()) != {
            "filename",
            "date",
            "size_bytes",
            "size_human",
        }:
            raise _backup_validation_error(_BACKUP_LIST_VALIDATION_ERROR)
        if not isinstance(backup["filename"], str):
            raise _backup_validation_error(_BACKUP_LIST_VALIDATION_ERROR)
        if not isinstance(backup["date"], str):
            raise _backup_validation_error(_BACKUP_LIST_VALIDATION_ERROR)
        if not isinstance(backup["size_human"], str):
            raise _backup_validation_error(_BACKUP_LIST_VALIDATION_ERROR)
        if not _is_strict_int(backup["size_bytes"]) or backup["size_bytes"] < 0:
            raise _backup_validation_error(_BACKUP_LIST_VALIDATION_ERROR)

    return payload


def _validate_candidate_export_history_response(
    payload: dict[str, object],
) -> dict[str, object]:
    if not isinstance(payload, dict) or set(payload.keys()) != {"exports"}:
        raise _backup_validation_error(_EXPORT_HISTORY_VALIDATION_ERROR)

    exports = payload["exports"]
    if not isinstance(exports, list):
        raise _backup_validation_error(_EXPORT_HISTORY_VALIDATION_ERROR)

    expected_export_keys = {
        "job_id",
        "status",
        "filename",
        "size_bytes",
        "created_at",
        "updated_at",
        "error_message",
        "download_ready",
    }
    for export in exports:
        if not isinstance(export, dict) or set(export.keys()) != expected_export_keys:
            raise _backup_validation_error(_EXPORT_HISTORY_VALIDATION_ERROR)
        for key in ("job_id", "status", "created_at", "updated_at"):
            if not isinstance(export[key], str):
                raise _backup_validation_error(_EXPORT_HISTORY_VALIDATION_ERROR)
        if export["filename"] is not None and not isinstance(export["filename"], str):
            raise _backup_validation_error(_EXPORT_HISTORY_VALIDATION_ERROR)
        if export["size_bytes"] is not None and (
            not _is_strict_int(export["size_bytes"]) or export["size_bytes"] < 0
        ):
            raise _backup_validation_error(_EXPORT_HISTORY_VALIDATION_ERROR)
        if export["error_message"] is not None and not isinstance(
            export["error_message"], str
        ):
            raise _backup_validation_error(_EXPORT_HISTORY_VALIDATION_ERROR)
        if not isinstance(export["download_ready"], bool):
            raise _backup_validation_error(_EXPORT_HISTORY_VALIDATION_ERROR)

    return payload


def _validate_candidate_import_success_response(
    payload: dict[str, object],
) -> dict[str, object]:
    if not isinstance(payload, dict) or set(payload.keys()) != {
        "job_id",
        "status",
        "message",
        "warnings",
    }:
        raise _backup_validation_error(_IMPORT_SUCCESS_VALIDATION_ERROR)

    for key in ("job_id", "status", "message"):
        if not isinstance(payload[key], str):
            raise _backup_validation_error(_IMPORT_SUCCESS_VALIDATION_ERROR)

    warnings = payload["warnings"]
    if warnings is not None and (
        not isinstance(warnings, list)
        or not all(isinstance(item, str) for item in warnings)
    ):
        raise _backup_validation_error(_IMPORT_SUCCESS_VALIDATION_ERROR)

    return payload


def _validate_candidate_backup_error_detail_response(
    payload: dict[str, object],
) -> dict[str, object]:
    if not isinstance(payload, dict) or set(payload.keys()) != {"status_code", "detail"}:
        raise _backup_validation_error(_BACKUP_ERROR_DETAIL_VALIDATION_ERROR)
    if (
        not _is_strict_int(payload["status_code"])
        or payload["status_code"] < 100
        or payload["status_code"] > 599
    ):
        raise _backup_validation_error(_BACKUP_ERROR_DETAIL_VALIDATION_ERROR)
    if not isinstance(payload["detail"], str):
        raise _backup_validation_error(_BACKUP_ERROR_DETAIL_VALIDATION_ERROR)
    return payload


def _validate_candidate_cleanup_retention_preview_response(
    payload: dict[str, object],
    *,
    expected_artifact_class: str,
    expected_keep: int | None,
) -> dict[str, object]:
    expected_keys = {
        "artifact_class",
        "owner_user_id",
        "directory",
        "directory_exists",
        "keep",
        "retained_count",
        "removal_count",
        "ignored_non_archive_count",
        "retained_candidates",
        "removal_candidates",
        "preview_only",
        "stop_line",
    }
    if set(payload.keys()) != expected_keys:
        raise CandidateWriteClientError(
            _CLEANUP_RETENTION_PREVIEW_VALIDATION_ERROR,
            status_code=502,
            body={"error": _CLEANUP_RETENTION_PREVIEW_VALIDATION_ERROR},
        )
    if payload["artifact_class"] != expected_artifact_class or not isinstance(
        payload["directory"], str
    ):
        raise CandidateWriteClientError(
            _CLEANUP_RETENTION_PREVIEW_VALIDATION_ERROR,
            status_code=502,
            body={"error": _CLEANUP_RETENTION_PREVIEW_VALIDATION_ERROR},
        )
    if payload["owner_user_id"] is not None:
        try:
            owner_user_id = uuid.UUID(str(payload["owner_user_id"]))
        except ValueError:
            raise CandidateWriteClientError(
                _CLEANUP_RETENTION_PREVIEW_VALIDATION_ERROR,
                status_code=502,
                body={"error": _CLEANUP_RETENTION_PREVIEW_VALIDATION_ERROR},
            ) from None
        if owner_user_id.int == 0:
            raise CandidateWriteClientError(
                _CLEANUP_RETENTION_PREVIEW_VALIDATION_ERROR,
                status_code=502,
                body={"error": _CLEANUP_RETENTION_PREVIEW_VALIDATION_ERROR},
            )
    if not isinstance(payload["directory_exists"], bool):
        raise CandidateWriteClientError(
            _CLEANUP_RETENTION_PREVIEW_VALIDATION_ERROR,
            status_code=502,
            body={"error": _CLEANUP_RETENTION_PREVIEW_VALIDATION_ERROR},
        )
    if not _is_strict_int(payload["keep"]) or payload["keep"] < 0:
        raise CandidateWriteClientError(
            _CLEANUP_RETENTION_PREVIEW_VALIDATION_ERROR,
            status_code=502,
            body={"error": _CLEANUP_RETENTION_PREVIEW_VALIDATION_ERROR},
        )
    if expected_keep is not None and payload["keep"] != expected_keep:
        raise CandidateWriteClientError(
            _CLEANUP_RETENTION_PREVIEW_VALIDATION_ERROR,
            status_code=502,
            body={"error": _CLEANUP_RETENTION_PREVIEW_VALIDATION_ERROR},
        )
    for key in ("retained_count", "removal_count", "ignored_non_archive_count"):
        if not _is_strict_int(payload[key]) or payload[key] < 0:
            raise CandidateWriteClientError(
                _CLEANUP_RETENTION_PREVIEW_VALIDATION_ERROR,
                status_code=502,
                body={"error": _CLEANUP_RETENTION_PREVIEW_VALIDATION_ERROR},
            )
    for key in ("retained_candidates", "removal_candidates"):
        value = payload[key]
        if not isinstance(value, list):
            raise CandidateWriteClientError(
                _CLEANUP_RETENTION_PREVIEW_VALIDATION_ERROR,
                status_code=502,
                body={"error": _CLEANUP_RETENTION_PREVIEW_VALIDATION_ERROR},
            )
        for item in value:
            if not isinstance(item, dict):
                raise CandidateWriteClientError(
                    _CLEANUP_RETENTION_PREVIEW_VALIDATION_ERROR,
                    status_code=502,
                    body={"error": _CLEANUP_RETENTION_PREVIEW_VALIDATION_ERROR},
                )
            _validate_candidate_cleanup_retention_candidate(item)
    if not isinstance(payload["preview_only"], bool) or payload["preview_only"] is not True:
        raise CandidateWriteClientError(
            _CLEANUP_RETENTION_PREVIEW_VALIDATION_ERROR,
            status_code=502,
            body={"error": _CLEANUP_RETENTION_PREVIEW_VALIDATION_ERROR},
        )
    if not isinstance(payload["stop_line"], str):
        raise CandidateWriteClientError(
            _CLEANUP_RETENTION_PREVIEW_VALIDATION_ERROR,
            status_code=502,
            body={"error": _CLEANUP_RETENTION_PREVIEW_VALIDATION_ERROR},
        )
    return payload


async def preview_candidate_cleanup_retention(
    *,
    user_id: uuid.UUID,
    artifact_class: str,
    keep: int | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "user_id": str(user_id),
        "artifact_class": artifact_class,
    }
    if keep is not None:
        payload["keep"] = keep
    return _validate_candidate_cleanup_retention_preview_response(
        await _post_candidate_write(
            "/_internal/candidate-write/cleanup/retention-preview",
            payload,
        ),
        expected_artifact_class=artifact_class,
        expected_keep=keep,
    )


async def execute_candidate_cleanup_retention(
    *,
    user_id: uuid.UUID,
    artifact_class: str,
    keep: int | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "user_id": str(user_id),
        "artifact_class": artifact_class,
    }
    if keep is not None:
        payload["keep"] = keep
    return _validate_candidate_cleanup_retention_execute(
        await _post_candidate_write(
            "/_internal/candidate-write/cleanup/retention-execute",
            payload,
        ),
        expected_artifact_class=artifact_class,
        expected_keep=keep,
    )


def _is_strict_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _validate_candidate_cleanup_retention_candidate(
    payload: dict[str, object],
) -> dict[str, object]:
    if set(payload.keys()) != {"filename", "path"}:
        raise CandidateWriteClientError(
            "Rust cleanup retention execute response validation failed",
            status_code=502,
            body={"error": "Rust cleanup retention execute response validation failed"},
        )
    if not isinstance(payload["filename"], str) or not isinstance(payload["path"], str):
        raise CandidateWriteClientError(
            "Rust cleanup retention execute response validation failed",
            status_code=502,
            body={"error": "Rust cleanup retention execute response validation failed"},
        )
    return payload


def _validate_candidate_cleanup_retention_skipped_candidate(
    payload: dict[str, object],
) -> dict[str, object]:
    if set(payload.keys()) != {"candidate", "reason"}:
        raise CandidateWriteClientError(
            "Rust cleanup retention execute response validation failed",
            status_code=502,
            body={"error": "Rust cleanup retention execute response validation failed"},
        )
    candidate = payload["candidate"]
    if not isinstance(candidate, dict) or not isinstance(payload["reason"], str):
        raise CandidateWriteClientError(
            "Rust cleanup retention execute response validation failed",
            status_code=502,
            body={"error": "Rust cleanup retention execute response validation failed"},
        )
    _validate_candidate_cleanup_retention_candidate(candidate)
    return payload


def _validate_candidate_cleanup_retention_execute_cleanup_safety(
    payload: dict[str, object],
) -> dict[str, object]:
    expected_keys = {
        "duplicate_deletion_observed",
        "visibility_orphan_observed",
        "removed_candidate_paths_unique",
        "removed_candidates_confined_to_scope",
        "owner_scope_enforced",
        "outside_scope_skip_count",
        "orphan_metadata_check_status",
        "observation",
    }
    if set(payload.keys()) != expected_keys:
        raise CandidateWriteClientError(
            "Rust cleanup retention execute response validation failed",
            status_code=502,
            body={"error": "Rust cleanup retention execute response validation failed"},
        )
    if (
        not isinstance(payload["duplicate_deletion_observed"], bool)
        or not isinstance(payload["visibility_orphan_observed"], bool)
        or not isinstance(payload["removed_candidate_paths_unique"], bool)
        or not isinstance(payload["removed_candidates_confined_to_scope"], bool)
        or not isinstance(payload["owner_scope_enforced"], bool)
        or not _is_strict_int(payload["outside_scope_skip_count"])
        or payload["outside_scope_skip_count"] < 0
        or not isinstance(payload["orphan_metadata_check_status"], str)
        or not isinstance(payload["observation"], str)
        or not payload["orphan_metadata_check_status"]
        or "does not prove" not in payload["observation"]
        or "same-user scope evidence" not in payload["observation"]
    ):
        raise CandidateWriteClientError(
            "Rust cleanup retention execute response validation failed",
            status_code=502,
            body={"error": "Rust cleanup retention execute response validation failed"},
        )
    return payload


def _validate_candidate_cleanup_retention_execute_cleanup(
    payload: dict[str, object],
) -> dict[str, object]:
    if set(payload.keys()) != {"removed_count", "skipped_count", "skipped", "safety"}:
        raise CandidateWriteClientError(
            "Rust cleanup retention execute response validation failed",
            status_code=502,
            body={"error": "Rust cleanup retention execute response validation failed"},
        )
    removed_count = payload["removed_count"]
    skipped_count = payload["skipped_count"]
    skipped = payload["skipped"]
    safety = payload["safety"]
    if (
        not _is_strict_int(removed_count)
        or removed_count < 0
        or not _is_strict_int(skipped_count)
        or skipped_count < 0
        or not isinstance(skipped, list)
        or not isinstance(safety, dict)
    ):
        raise CandidateWriteClientError(
            "Rust cleanup retention execute response validation failed",
            status_code=502,
            body={"error": "Rust cleanup retention execute response validation failed"},
        )
    for item in skipped:
        if not isinstance(item, dict):
            raise CandidateWriteClientError(
                "Rust cleanup retention execute response validation failed",
                status_code=502,
                body={"error": "Rust cleanup retention execute response validation failed"},
            )
        _validate_candidate_cleanup_retention_skipped_candidate(item)
    _validate_candidate_cleanup_retention_execute_cleanup_safety(safety)
    return payload


def _validate_candidate_cleanup_retention_execute(
    payload: dict[str, object],
    *,
    expected_artifact_class: str,
    expected_keep: int | None,
) -> dict[str, object]:
    expected_keys = {
        "artifact_class",
        "owner_user_id",
        "directory",
        "keep",
        "removed_count",
        "skipped_count",
        "ignored_non_archive_count",
        "retained_count",
        "retained_candidates",
        "removed_candidates",
        "skipped_candidates",
        "skipped_candidate_reasons",
        "cleanup",
        "executed",
        "stop_line",
    }
    if set(payload.keys()) != expected_keys:
        raise CandidateWriteClientError(
            "Rust cleanup retention execute response validation failed",
            status_code=502,
            body={"error": "Rust cleanup retention execute response validation failed"},
        )
    if payload["artifact_class"] != expected_artifact_class or not isinstance(
        payload["directory"], str
    ):
        raise CandidateWriteClientError(
            "Rust cleanup retention execute response validation failed",
            status_code=502,
            body={"error": "Rust cleanup retention execute response validation failed"},
        )
    if payload["owner_user_id"] is not None:
        try:
            owner_user_id = uuid.UUID(str(payload["owner_user_id"]))
        except ValueError:
            raise CandidateWriteClientError(
                "Rust cleanup retention execute response validation failed",
                status_code=502,
                body={"error": "Rust cleanup retention execute response validation failed"},
            ) from None
        if owner_user_id.int == 0:
            raise CandidateWriteClientError(
                "Rust cleanup retention execute response validation failed",
                status_code=502,
                body={"error": "Rust cleanup retention execute response validation failed"},
            )
    if not _is_strict_int(payload["keep"]) or payload["keep"] < 0:
        raise CandidateWriteClientError(
            "Rust cleanup retention execute response validation failed",
            status_code=502,
            body={"error": "Rust cleanup retention execute response validation failed"},
        )
    if expected_keep is not None and payload["keep"] != expected_keep:
        raise CandidateWriteClientError(
            "Rust cleanup retention execute response validation failed",
            status_code=502,
            body={"error": "Rust cleanup retention execute response validation failed"},
        )
    for key in ("removed_count", "skipped_count", "ignored_non_archive_count", "retained_count"):
        if not _is_strict_int(payload[key]) or payload[key] < 0:
            raise CandidateWriteClientError(
                "Rust cleanup retention execute response validation failed",
                status_code=502,
                body={"error": "Rust cleanup retention execute response validation failed"},
            )
    for key in ("retained_candidates", "removed_candidates", "skipped_candidates"):
        value = payload[key]
        if not isinstance(value, list):
            raise CandidateWriteClientError(
                "Rust cleanup retention execute response validation failed",
                status_code=502,
                body={"error": "Rust cleanup retention execute response validation failed"},
            )
        for item in value:
            if not isinstance(item, dict):
                raise CandidateWriteClientError(
                    "Rust cleanup retention execute response validation failed",
                    status_code=502,
                    body={"error": "Rust cleanup retention execute response validation failed"},
                )
            _validate_candidate_cleanup_retention_candidate(item)
    skipped_candidate_reasons = payload["skipped_candidate_reasons"]
    if not isinstance(skipped_candidate_reasons, list):
        raise CandidateWriteClientError(
            "Rust cleanup retention execute response validation failed",
            status_code=502,
            body={"error": "Rust cleanup retention execute response validation failed"},
        )
    for item in skipped_candidate_reasons:
        if not isinstance(item, dict):
            raise CandidateWriteClientError(
                "Rust cleanup retention execute response validation failed",
                status_code=502,
                body={"error": "Rust cleanup retention execute response validation failed"},
            )
        _validate_candidate_cleanup_retention_skipped_candidate(item)
    cleanup = payload["cleanup"]
    if not isinstance(cleanup, dict):
        raise CandidateWriteClientError(
            "Rust cleanup retention execute response validation failed",
            status_code=502,
            body={"error": "Rust cleanup retention execute response validation failed"},
        )
    _validate_candidate_cleanup_retention_execute_cleanup(cleanup)
    if payload["executed"] is not True or not isinstance(payload["stop_line"], str):
        raise CandidateWriteClientError(
            "Rust cleanup retention execute response validation failed",
            status_code=502,
            body={"error": "Rust cleanup retention execute response validation failed"},
        )
    return payload


def _cleanup_handoff_validation_error() -> CandidateWriteClientError:
    return CandidateWriteClientError(
        _CLEANUP_HANDOFF_EVIDENCE_VALIDATION_ERROR,
        status_code=502,
        body={"error": _CLEANUP_HANDOFF_EVIDENCE_VALIDATION_ERROR},
    )


def _validate_candidate_cleanup_handoff_artifact_status(
    payload: dict[str, object],
) -> dict[str, object]:
    expected_keys = {
        "artifact_class",
        "rust_write_ready",
        "rust_discover_or_serve_ready",
        "old_owner_stop_writing_ready",
        "old_cleanup_path_disabled_ready",
        "no_duplicate_deletion_or_orphan_ready",
        "artifact_class_cleanup_handoff_ready",
    }
    if set(payload.keys()) != expected_keys:
        raise _cleanup_handoff_validation_error()

    artifact_class = payload["artifact_class"]
    if not isinstance(artifact_class, str) or artifact_class not in _CLEANUP_HANDOFF_ARTIFACT_CLASSES:
        raise _cleanup_handoff_validation_error()

    readiness_keys = [
        "rust_write_ready",
        "rust_discover_or_serve_ready",
        "old_owner_stop_writing_ready",
        "old_cleanup_path_disabled_ready",
        "no_duplicate_deletion_or_orphan_ready",
    ]
    if not all(isinstance(payload[key], bool) for key in readiness_keys):
        raise _cleanup_handoff_validation_error()
    if not isinstance(payload["artifact_class_cleanup_handoff_ready"], bool):
        raise _cleanup_handoff_validation_error()

    expected_ready = all(bool(payload[key]) for key in readiness_keys)
    if payload["artifact_class_cleanup_handoff_ready"] is not expected_ready:
        raise _cleanup_handoff_validation_error()
    return payload


def _validate_candidate_cleanup_handoff_evidence_response(
    payload: dict[str, object],
    *,
    expected_domain: str | None,
) -> dict[str, object]:
    expected_keys = {
        "domain",
        "cleanup_handoff_evidence_ready",
        "missing_evidence",
        "required_artifact_classes",
        "artifact_class_evidence",
        "current_owner",
        "required_rollback_policy",
        "stop_line",
    }
    if not isinstance(payload, dict) or set(payload.keys()) != expected_keys:
        raise _cleanup_handoff_validation_error()

    domain = payload["domain"]
    if not isinstance(domain, str) or (expected_domain is not None and domain != expected_domain):
        raise _cleanup_handoff_validation_error()
    if not isinstance(payload["cleanup_handoff_evidence_ready"], bool):
        raise _cleanup_handoff_validation_error()

    missing_evidence = payload["missing_evidence"]
    if not isinstance(missing_evidence, list) or not all(
        isinstance(item, str) for item in missing_evidence
    ):
        raise _cleanup_handoff_validation_error()

    required_artifact_classes = payload["required_artifact_classes"]
    if required_artifact_classes != _CLEANUP_HANDOFF_ARTIFACT_CLASSES:
        raise _cleanup_handoff_validation_error()

    artifact_statuses = payload["artifact_class_evidence"]
    if not isinstance(artifact_statuses, list) or len(artifact_statuses) != len(
        _CLEANUP_HANDOFF_ARTIFACT_CLASSES
    ):
        raise _cleanup_handoff_validation_error()
    seen_classes: list[str] = []
    for item in artifact_statuses:
        if not isinstance(item, dict):
            raise _cleanup_handoff_validation_error()
        status = _validate_candidate_cleanup_handoff_artifact_status(item)
        seen_classes.append(str(status["artifact_class"]))
    if seen_classes != _CLEANUP_HANDOFF_ARTIFACT_CLASSES:
        raise _cleanup_handoff_validation_error()

    current_owner = payload["current_owner"]
    rollback_policy = payload["required_rollback_policy"]
    stop_line = payload["stop_line"]
    if (
        not isinstance(current_owner, str)
        or "Python" not in current_owner
        or not isinstance(rollback_policy, str)
        or "Python rollback" not in rollback_policy
        or not isinstance(stop_line, str)
        or "Phase 3 decision evidence only" not in stop_line
        or "does not delete files" not in stop_line
        or "disable Python cleanup" not in stop_line
        or "complete storage/artifact handoff" not in stop_line
        or "retire Python" not in stop_line
    ):
        raise _cleanup_handoff_validation_error()

    all_artifact_classes_ready = all(
        bool(item["artifact_class_cleanup_handoff_ready"]) for item in artifact_statuses
    )
    if payload["cleanup_handoff_evidence_ready"]:
        if missing_evidence or not all_artifact_classes_ready:
            raise _cleanup_handoff_validation_error()
    elif not missing_evidence:
        raise _cleanup_handoff_validation_error()
    return payload


async def plan_candidate_restore_archive_preflight(
    *,
    user_id: uuid.UUID,
    filename: str,
) -> dict[str, Any]:
    return _validate_candidate_restore_archive_preflight_response(
        await _post_candidate_write(
            "/_internal/candidate-write/restore/archive-preflight",
            {
                "user_id": str(user_id),
                "filename": filename,
            },
        ),
        user_id=user_id,
        filename=filename,
    )


async def plan_candidate_import_archive_preflight(
    *,
    user_id: uuid.UUID,
    filename: str,
) -> dict[str, Any]:
    return _validate_candidate_restore_archive_preflight_response(
        await _post_candidate_write(
            "/_internal/candidate-write/restore/import-archive-preflight",
            {
                "user_id": str(user_id),
                "filename": filename,
            },
        ),
        user_id=user_id,
        filename=filename,
    )


async def stage_candidate_restore_upload_files(
    *,
    user_id: uuid.UUID,
    filename: str,
) -> dict[str, Any]:
    return _validate_candidate_restore_upload_stage_response(
        await _post_candidate_write(
            "/_internal/candidate-write/restore/upload-stage",
            {
                "user_id": str(user_id),
                "filename": filename,
            },
        ),
        user_id=user_id,
        filename=filename,
    )


async def stage_candidate_import_upload_files(
    *,
    user_id: uuid.UUID,
    filename: str,
) -> dict[str, Any]:
    return _validate_candidate_restore_upload_stage_response(
        await _post_candidate_write(
            "/_internal/candidate-write/restore/import-upload-stage",
            {
                "user_id": str(user_id),
                "filename": filename,
            },
        ),
        user_id=user_id,
        filename=filename,
    )


async def plan_candidate_restore_closeout(
    *,
    user_id: uuid.UUID,
    job_id: uuid.UUID,
    result: dict[str, Any],
) -> dict[str, Any]:
    return _validate_candidate_restore_closeout_plan_response(
        await _post_candidate_write(
            "/_internal/candidate-write/restore/closeout-plan",
            {
                "user_id": str(user_id),
                "job_id": str(job_id),
                "result": result,
            },
        ),
        user_id=user_id,
        job_id=job_id,
        result=result,
    )


def _restore_error_message(result: dict[str, Any]) -> str:
    error = result.get("error", "")
    if not isinstance(error, str):
        return ""
    return error[:500]


def _validate_candidate_restore_archive_row(payload: dict[str, object]) -> dict[str, object]:
    if set(payload.keys()) != {"table_name", "row_count"}:
        raise CandidateWriteClientError(
            _RESTORE_ARCHIVE_PREFLIGHT_VALIDATION_ERROR,
            status_code=502,
            body={"error": _RESTORE_ARCHIVE_PREFLIGHT_VALIDATION_ERROR},
        )
    if not isinstance(payload["table_name"], str) or not _is_strict_int(payload["row_count"]):
        raise CandidateWriteClientError(
            _RESTORE_ARCHIVE_PREFLIGHT_VALIDATION_ERROR,
            status_code=502,
            body={"error": _RESTORE_ARCHIVE_PREFLIGHT_VALIDATION_ERROR},
        )
    if payload["row_count"] < 0:
        raise CandidateWriteClientError(
            _RESTORE_ARCHIVE_PREFLIGHT_VALIDATION_ERROR,
            status_code=502,
            body={"error": _RESTORE_ARCHIVE_PREFLIGHT_VALIDATION_ERROR},
        )
    return payload


def _validate_candidate_restore_tag_migration(
    payload: dict[str, object],
) -> dict[str, object]:
    if set(payload.keys()) != {"row_id", "planned_tags"}:
        raise CandidateWriteClientError(
            _RESTORE_ARCHIVE_PREFLIGHT_VALIDATION_ERROR,
            status_code=502,
            body={"error": _RESTORE_ARCHIVE_PREFLIGHT_VALIDATION_ERROR},
        )
    row_id = payload["row_id"]
    if row_id is not None and not isinstance(row_id, str):
        raise CandidateWriteClientError(
            _RESTORE_ARCHIVE_PREFLIGHT_VALIDATION_ERROR,
            status_code=502,
            body={"error": _RESTORE_ARCHIVE_PREFLIGHT_VALIDATION_ERROR},
        )
    if not isinstance(payload["planned_tags"], str):
        raise CandidateWriteClientError(
            _RESTORE_ARCHIVE_PREFLIGHT_VALIDATION_ERROR,
            status_code=502,
            body={"error": _RESTORE_ARCHIVE_PREFLIGHT_VALIDATION_ERROR},
        )
    return payload


def _validate_candidate_restore_archive_preflight_response(
    payload: dict[str, object],
    *,
    user_id: uuid.UUID,
    filename: str,
) -> dict[str, object]:
    def invalid_payload() -> CandidateWriteClientError:
        return CandidateWriteClientError(
            _RESTORE_ARCHIVE_PREFLIGHT_VALIDATION_ERROR,
            status_code=502,
            body={"error": _RESTORE_ARCHIVE_PREFLIGHT_VALIDATION_ERROR},
        )

    expected_keys = {
        "user_id",
        "filename",
        "data_json_tables",
        "upload_file_entries",
        "import_table_rows",
        "rebuild_character_ids",
        "has_user_metadata",
        "has_user_profiles",
        "keep_existing_user_profiles",
        "normalization",
        "upload_stage_would_replace_existing",
    }
    normalization_keys = {
        "restorable_user_metadata_fields",
        "sticker_legacy_field_cleanup_rows",
        "sticker_tag_migrations",
        "ai_character_profile_fields_to_clear",
        "conversation_rows_needing_default_profile",
    }

    if not isinstance(payload, dict) or set(payload.keys()) != expected_keys:
        raise invalid_payload()
    if payload["user_id"] != str(user_id) or payload["filename"] != filename:
        raise invalid_payload()

    for key in ("data_json_tables", "upload_file_entries", "rebuild_character_ids"):
        if not isinstance(payload[key], list):
            raise invalid_payload()
    if not isinstance(payload["has_user_metadata"], bool) or not isinstance(
        payload["has_user_profiles"], bool
    ) or not isinstance(payload["keep_existing_user_profiles"], bool):
        raise invalid_payload()
    if not isinstance(payload["upload_stage_would_replace_existing"], bool):
        raise invalid_payload()

    if not all(isinstance(item, str) for item in payload["data_json_tables"]):
        raise invalid_payload()
    if not all(isinstance(item, str) for item in payload["upload_file_entries"]):
        raise invalid_payload()

    for item in payload["rebuild_character_ids"]:
        try:
            rebuild_character_id = uuid.UUID(str(item))
        except ValueError:
            raise invalid_payload() from None
        if rebuild_character_id.int == 0:
            raise invalid_payload()

    import_table_rows = payload["import_table_rows"]
    if not isinstance(import_table_rows, list):
        raise invalid_payload()
    for item in import_table_rows:
        if not isinstance(item, dict):
            raise invalid_payload()
        _validate_candidate_restore_archive_row(item)

    normalization = payload["normalization"]
    if not isinstance(normalization, dict) or set(normalization.keys()) != normalization_keys:
        raise invalid_payload()
    if not isinstance(normalization["restorable_user_metadata_fields"], list):
        raise invalid_payload()
    if not all(
        isinstance(item, str) for item in normalization["restorable_user_metadata_fields"]
    ):
        raise invalid_payload()
    if not _is_strict_int(normalization["sticker_legacy_field_cleanup_rows"]):
        raise invalid_payload()
    if normalization["sticker_legacy_field_cleanup_rows"] < 0:
        raise invalid_payload()
    if not isinstance(normalization["sticker_tag_migrations"], list):
        raise invalid_payload()
    for item in normalization["sticker_tag_migrations"]:
        if not isinstance(item, dict):
            raise invalid_payload()
        _validate_candidate_restore_tag_migration(item)
    if not _is_strict_int(normalization["ai_character_profile_fields_to_clear"]):
        raise invalid_payload()
    if normalization["ai_character_profile_fields_to_clear"] < 0:
        raise invalid_payload()
    if not _is_strict_int(normalization["conversation_rows_needing_default_profile"]):
        raise invalid_payload()
    if normalization["conversation_rows_needing_default_profile"] < 0:
        raise invalid_payload()

    return payload


def _validate_candidate_restore_upload_stage_response(
    payload: dict[str, object],
    *,
    user_id: uuid.UUID,
    filename: str,
) -> dict[str, object]:
    expected_keys = {"user_id", "filename", "staged_files", "replaced_existing_uploads"}
    if not isinstance(payload, dict) or set(payload.keys()) != expected_keys:
        raise CandidateWriteClientError(
            _RESTORE_UPLOAD_STAGE_VALIDATION_ERROR,
            status_code=502,
            body={"error": _RESTORE_UPLOAD_STAGE_VALIDATION_ERROR},
        )
    if payload["user_id"] != str(user_id) or payload["filename"] != filename:
        raise CandidateWriteClientError(
            _RESTORE_UPLOAD_STAGE_VALIDATION_ERROR,
            status_code=502,
            body={"error": _RESTORE_UPLOAD_STAGE_VALIDATION_ERROR},
        )
    if not isinstance(payload["staged_files"], list) or not all(
        isinstance(item, str) for item in payload["staged_files"]
    ):
        raise CandidateWriteClientError(
            _RESTORE_UPLOAD_STAGE_VALIDATION_ERROR,
            status_code=502,
            body={"error": _RESTORE_UPLOAD_STAGE_VALIDATION_ERROR},
        )
    if not isinstance(payload["replaced_existing_uploads"], bool):
        raise CandidateWriteClientError(
            _RESTORE_UPLOAD_STAGE_VALIDATION_ERROR,
            status_code=502,
            body={"error": _RESTORE_UPLOAD_STAGE_VALIDATION_ERROR},
        )
    return payload


def _validate_candidate_restore_closeout_plan_response(
    payload: dict[str, object],
    *,
    user_id: uuid.UUID,
    job_id: uuid.UUID,
    result: dict[str, Any],
) -> dict[str, object]:
    def invalid_payload() -> CandidateWriteClientError:
        return CandidateWriteClientError(
            _RESTORE_CLOSEOUT_PLAN_VALIDATION_ERROR,
            status_code=502,
            body={"error": _RESTORE_CLOSEOUT_PLAN_VALIDATION_ERROR},
        )

    if not isinstance(payload, dict):
        raise invalid_payload()
    if set(payload.keys()) != {
        "user_id",
        "job_id",
        "user_status_during_execution",
        "user_status_after_closeout",
        "job_closeout",
    }:
        raise invalid_payload()
    if payload["user_id"] != str(user_id) or payload["job_id"] != str(job_id):
        raise invalid_payload()
    if payload["user_status_during_execution"] != "restoring":
        raise invalid_payload()
    if payload["user_status_after_closeout"] != "active":
        raise invalid_payload()

    job_closeout = payload["job_closeout"]
    if not isinstance(job_closeout, dict):
        raise invalid_payload()
    if set(job_closeout.keys()) != {"job_status", "job_result", "error_message"}:
        raise invalid_payload()

    if result.get("status") == "ok":
        if job_closeout["job_status"] != "completed":
            raise invalid_payload()
        if job_closeout["job_result"] != result:
            raise invalid_payload()
        if job_closeout["error_message"] is not None:
            raise invalid_payload()
    else:
        if job_closeout["job_status"] != "failed":
            raise invalid_payload()
        if job_closeout["job_result"] is not None:
            raise invalid_payload()
        if job_closeout["error_message"] != _restore_error_message(result):
            raise invalid_payload()

    return payload


async def persist_candidate_message_content(
    *,
    assistant_message_id: uuid.UUID,
    final_content: str,
    thinking: str | None = None,
    metadata: dict[str, Any] | None = None,
    finalize: bool = True,
) -> dict[str, Any]:
    return await _post_candidate_write(
        "/_internal/candidate-write/message-content",
        {
            "assistant_message_id": str(assistant_message_id),
            "final_content": final_content,
            "thinking": thinking,
            "metadata": metadata,
            "finalize": finalize,
        },
    )


async def cancel_candidate_message_stream(
    *,
    assistant_message_id: uuid.UUID,
    conversation_id: uuid.UUID,
    parent_message_id: uuid.UUID,
    partial_content: str,
    thinking: str | None = None,
    restore_message_id: uuid.UUID | None = None,
) -> dict[str, Any]:
    return await _post_candidate_write(
        "/_internal/candidate-write/message-cancel",
        {
            "assistant_message_id": str(assistant_message_id),
            "conversation_id": str(conversation_id),
            "parent_message_id": str(parent_message_id),
            "partial_content": partial_content,
            "thinking": thinking,
            "restore_message_id": (
                str(restore_message_id) if restore_message_id else None
            ),
        },
    )


def _token_usage_plan_payload(
    *,
    assistant_message_id: uuid.UUID,
    user_id: uuid.UUID,
    conversation_id: uuid.UUID,
    usage: UsageInfo,
) -> dict[str, Any]:
    return {
        "assistant_message_id": str(assistant_message_id),
        "token_usage": {
            "user_id": str(user_id),
            "conversation_id": str(conversation_id),
            "model_preset_id": (
                str(usage.model_preset_id) if usage.model_preset_id else None
            ),
            "provider": usage.provider,
            "model": usage.model,
            "task_type": usage.task_type or "unknown",
            "prompt_tokens": usage.prompt_tokens,
            "cache_write_prompt_tokens": usage.cache_write_prompt_tokens,
            "cache_read_prompt_tokens": usage.cache_read_prompt_tokens,
            "completion_tokens": usage.completion_tokens,
            "total_tokens": usage.total_tokens,
            "estimated_cost": usage.estimated_cost,
        },
        "memory_writeback": None,
    }


async def record_candidate_token_usage(
    *,
    assistant_message_id: uuid.UUID,
    user_id: uuid.UUID,
    conversation_id: uuid.UUID,
    usage: UsageInfo,
) -> dict[str, Any]:
    return await _post_candidate_write(
        "/_internal/candidate-write/token-usage",
        _token_usage_plan_payload(
            assistant_message_id=assistant_message_id,
            user_id=user_id,
            conversation_id=conversation_id,
            usage=usage,
        ),
    )


async def enqueue_candidate_memory_writeback(
    *,
    message_id: uuid.UUID,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    conversation_id: uuid.UUID,
    user_profile_id: uuid.UUID | None,
    message_ids: list[uuid.UUID],
) -> dict[str, Any]:
    return await _post_candidate_write(
        "/_internal/candidate-write/memory-writeback",
        {
            "message_id": str(message_id),
            "command": {
                "user_id": str(user_id),
                "character_id": str(character_id),
                "conversation_id": str(conversation_id),
                "user_profile_id": (
                    str(user_profile_id) if user_profile_id else None
                ),
                "message_ids": [str(item) for item in message_ids],
            },
        },
    )


async def prepare_candidate_memory_writeback(
    *,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    conversation_id: uuid.UUID,
    message_ids: list[uuid.UUID],
    user_profile_id: uuid.UUID | None = None,
    max_chunk_chars: int = 2000,
) -> dict[str, Any]:
    return await _post_candidate_write(
        "/_internal/candidate-write/memory-writeback-prepare",
        {
            "user_id": str(user_id),
            "character_id": str(character_id),
            "conversation_id": str(conversation_id),
            "message_ids": [str(item) for item in message_ids],
            "user_profile_id": str(user_profile_id) if user_profile_id else None,
            "max_chunk_chars": max_chunk_chars,
        },
    )


async def store_candidate_memory_vectors(
    *,
    records: list[dict[str, Any]],
) -> dict[str, Any]:
    return await _post_candidate_write(
        "/_internal/candidate-write/memory-writeback-store",
        {
            "records": records,
        },
    )


async def embed_candidate_memory_texts(
    *,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    conversation_id: uuid.UUID,
    texts: list[str],
) -> dict[str, Any]:
    return await _post_candidate_write(
        "/_internal/candidate-write/memory-writeback-embed",
        {
            "user_id": str(user_id),
            "character_id": str(character_id),
            "conversation_id": str(conversation_id),
            "texts": texts,
        },
    )


async def apply_candidate_memory_table_fill_embeddings(
    *,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    candidates: list[dict[str, Any]],
    conversation_id: uuid.UUID | None = None,
) -> dict[str, Any]:
    return await _post_candidate_write(
        "/_internal/candidate-write/memory-table-fill-embedding",
        {
            "user_id": str(user_id),
            "character_id": str(character_id),
            "conversation_id": str(conversation_id) if conversation_id else None,
            "candidates": _candidate_json_safe(candidates),
        },
    )


async def plan_candidate_memory_table_fill_batches(
    *,
    total_messages: int,
    window: int,
    step: int,
) -> dict[str, Any]:
    return await _post_candidate_write(
        "/_internal/candidate-write/memory-table-fill-batch-plan",
        {
            "total_messages": total_messages,
            "window": window,
            "step": step,
        },
    )


async def plan_candidate_memory_table_fill_finalize(
    *,
    execute_status: str,
    chunks_stored: int,
    auto_fill_updated: bool,
    auto_fill_error: bool,
    error: str | None = None,
    progress_message_id: uuid.UUID | None = None,
) -> dict[str, Any]:
    return await _post_candidate_write(
        "/_internal/candidate-write/memory-table-fill-finalize-plan",
        {
            "execute_status": execute_status,
            "chunks_stored": chunks_stored,
            "error": error,
            "auto_fill_updated": auto_fill_updated,
            "auto_fill_error": auto_fill_error,
            "progress_message_id": str(progress_message_id) if progress_message_id else None,
        },
    )


async def evaluate_candidate_memory_rebuild_table_fill_handoff_evidence(
    payload: dict[str, Any],
) -> dict[str, Any]:
    return await _post_candidate_write(
        "/_internal/candidate-write/memory-rebuild/table-fill-handoff/evaluate",
        _candidate_json_safe(payload),
    )


async def evaluate_candidate_scheduler_handoff_evidence(
    payload: dict[str, Any],
) -> dict[str, Any]:
    return await _post_candidate_write(
        "/_internal/candidate-write/scheduler/handoff/evaluate",
        _candidate_json_safe(payload),
    )


async def evaluate_candidate_worker_handoff_evidence(
    payload: dict[str, Any],
) -> dict[str, Any]:
    return await _post_candidate_write(
        "/_internal/candidate-write/worker/handoff/evaluate",
        _candidate_json_safe(payload),
    )


async def evaluate_candidate_cleanup_handoff_evidence(
    payload: dict[str, Any],
) -> dict[str, Any]:
    safe_payload = _candidate_json_safe(payload)
    expected_domain = safe_payload.get("domain") if isinstance(safe_payload, dict) else None
    return _validate_candidate_cleanup_handoff_evidence_response(
        await _post_candidate_write(
            "/_internal/candidate-write/cleanup/handoff/evaluate",
            safe_payload,
        ),
        expected_domain=expected_domain if isinstance(expected_domain, str) else None,
    )


async def generate_candidate_text(
    *,
    user_id: uuid.UUID,
    task_type: str,
    prompt: str,
    max_tokens: int,
    temperature: float,
    conversation_id: uuid.UUID | None = None,
) -> dict[str, Any]:
    return await _post_candidate_write(
        "/_internal/candidate-write/text-generate",
        {
            "user_id": str(user_id),
            "conversation_id": str(conversation_id) if conversation_id else None,
            "task_type": task_type,
            "prompt": prompt,
            "max_tokens": max_tokens,
            "temperature": temperature,
        },
    )


async def parse_candidate_memory_table_fill_response(
    *,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    content: str,
    context: dict[str, Any] | None = None,
    source_message_ids: list[uuid.UUID] | None = None,
    chat_summary_metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return await _post_candidate_write(
        "/_internal/candidate-write/memory-table-fill-parse",
        {
            "user_id": str(user_id),
            "character_id": str(character_id),
            "content": content,
            "context": context or {},
            "source_message_ids": [str(message_id) for message_id in (source_message_ids or [])],
            "chat_summary_metadata": chat_summary_metadata or {},
        },
    )


def _candidate_json_safe(value: Any) -> Any:
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, datetime | date):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(key): _candidate_json_safe(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_candidate_json_safe(item) for item in value]
    return value


async def apply_candidate_memory_table_fill_instructions(
    *,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    instructions: list[dict[str, Any]],
    source_message_ids: list[uuid.UUID] | None = None,
    chat_summary_metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return await _post_candidate_write(
        "/_internal/candidate-write/memory-table-fill-apply",
        {
            "user_id": str(user_id),
            "character_id": str(character_id),
            "instructions": _candidate_json_safe(instructions),
            "source_message_ids": [str(message_id) for message_id in (source_message_ids or [])],
            "chat_summary_metadata": _candidate_json_safe(chat_summary_metadata or {}),
        },
    )


async def write_candidate_memory_writeback_progress(
    *,
    user_id: uuid.UUID,
    message_id: uuid.UUID,
    step: str,
    status: str,
    detail: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return await _post_candidate_write(
        "/_internal/candidate-write/memory-writeback-progress",
        {
            "user_id": str(user_id),
            "message_id": str(message_id),
            "step": step,
            "status": status,
            "detail": detail,
        },
    )


async def compress_candidate_memory_tables(
    *,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
) -> dict[str, Any]:
    return await _post_candidate_write(
        "/_internal/candidate-write/memory-writeback-compress",
        {
            "user_id": str(user_id),
            "character_id": str(character_id),
        },
    )


async def execute_candidate_memory_writeback(
    *,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    conversation_id: uuid.UUID,
    message_ids: list[uuid.UUID],
    user_profile_id: uuid.UUID | None = None,
    max_chunk_chars: int = 2000,
) -> dict[str, Any]:
    return await _post_candidate_write(
        "/_internal/candidate-write/memory-writeback-execute",
        {
            "user_id": str(user_id),
            "character_id": str(character_id),
            "conversation_id": str(conversation_id),
            "message_ids": [str(item) for item in message_ids],
            "user_profile_id": str(user_profile_id) if user_profile_id else None,
            "max_chunk_chars": max_chunk_chars,
        },
    )
