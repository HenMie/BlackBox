import json
import logging
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Query, status
from fastapi.responses import FileResponse
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.constants import JobStatus, JobType
from app.db import get_db
from app.deps import get_current_user
from app.models.token_usage import AsyncJob
from app.models.user import User
from app.schemas.backup import (
    BackupCreateRequest,
    BackupCreateResponse,
    BackupListResponse,
    ExportHistoryItem,
    ExportHistoryResponse,
    ExportResponse,
    ImportResponse,
    JobStatusResponse,
    RestoreRequest,
    RestoreResponse,
)
from app.services.backup import (
    backup_user_task,
    export_file_path,
    list_export_records,
    import_user_data,
    list_backups,
    public_job_error_message,
    public_job_result,
    restore_user_task,
    export_user_task,
)
from app.services.rust_candidate_write import (
    CandidateWriteClientError,
    get_candidate_backup_list,
    get_candidate_backup_job_status,
    create_candidate_export_start,
    create_candidate_backup_start,
    create_candidate_restore_start,
    get_candidate_export_history,
    materialize_candidate_backup_job_status_not_found_detail,
    materialize_candidate_backup_start_response,
    materialize_candidate_export_download_missing_file_detail,
    materialize_candidate_export_download_not_ready_detail,
    materialize_candidate_export_start_response,
    materialize_candidate_import_archive_too_large_detail,
    materialize_candidate_import_invalid_archive_detail,
    materialize_candidate_import_success_response,
    materialize_candidate_backup_job_status,
    materialize_candidate_backup_list_response,
    materialize_candidate_export_history_response,
    materialize_candidate_restore_backup_not_found_detail,
    materialize_candidate_restore_start_response,
    rust_candidate_write_enabled,
)

router = APIRouter(prefix="/api/v1/data", tags=["backup"])
settings = get_settings()
MAX_IMPORT_SIZE_BYTES = 500 * 1024 * 1024
_SHADOW_COMPARE_JOB_TYPES = {
    JobType.BACKUP.value,
    JobType.EXPORT.value,
    JobType.RESTORE.value,
    JobType.IMPORT.value,
}
_MAX_SHADOW_VALIDATION_ERRORS = 8
_MAX_SHADOW_MISMATCH_FIELDS = 8
_MAX_SHADOW_VALUE_CHARS = 160
_SHADOW_EVENT_NAME = "backup_job_status_shadow_compare_failed"
_SHADOW_EVENT_SCHEMA_VERSION = 1
_EXPORT_HISTORY_SHADOW_EVENT_NAME = "export_history_shadow_compare_failed"
_EXPORT_HISTORY_SHADOW_EVENT_SCHEMA_VERSION = 1
_BACKUP_LIST_SHADOW_EVENT_NAME = "backup_list_shadow_compare_failed"
_BACKUP_LIST_SHADOW_EVENT_SCHEMA_VERSION = 1
logger = logging.getLogger(__name__)


def _export_not_ready_detail(status_value: str) -> str:
    return f"Export not ready, status: {status_value}"


def _import_too_large_detail() -> str:
    return "Archive too large (max 500MB)"


def _import_failed_detail(result: dict) -> str:
    return result.get("error", "Import failed")


def _build_job_status_response(job: AsyncJob) -> JobStatusResponse:
    return JobStatusResponse(
        id=job.id,
        job_type=job.job_type,
        status=job.status,
        result=public_job_result(job),
        error_message=public_job_error_message(job),
        created_at=job.created_at,
        updated_at=job.updated_at,
    )


def _build_export_history_response(exports) -> ExportHistoryResponse:
    return ExportHistoryResponse(
        exports=[
            ExportHistoryItem(
                job_id=item.job_id,
                status=item.status,
                filename=item.filename,
                size_bytes=item.size_bytes,
                created_at=item.created_at,
                updated_at=item.updated_at,
                error_message=item.error_message,
                download_ready=item.download_ready,
            )
            for item in exports
        ]
    )


def _build_backup_list_response(backups: list[dict]) -> BackupListResponse:
    return BackupListResponse(backups=backups)


def _raise_backup_control_plane_error(err: CandidateWriteClientError) -> None:
    detail = None
    if isinstance(err.body, dict):
        detail = err.body.get("error") or err.body.get("detail")
    raise HTTPException(
        status_code=err.status_code or status.HTTP_502_BAD_GATEWAY,
        detail=detail or str(err),
    )


def _raise_backup_export_restore_emitter_disabled() -> None:
    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Python backup/export/restore emitter disabled",
    )


def _validate_candidate_start_status(
    payload: dict[str, object],
    *,
    error_detail: str,
) -> None:
    if _candidate_start_string(payload, "status", error_detail=error_detail) != "pending":
        raise ValueError(error_detail)


def _validate_candidate_start_message(
    payload: dict[str, object],
    *,
    expected_message: str,
    error_detail: str,
) -> None:
    if _candidate_start_string(payload, "message", error_detail=error_detail) != expected_message:
        raise ValueError(error_detail)


def _validate_candidate_start_keys(
    payload: object,
    *,
    expected_keys: set[str],
    error_detail: str,
) -> None:
    if not isinstance(payload, dict) or set(payload.keys()) != expected_keys:
        raise ValueError(error_detail)


def _candidate_start_string(
    payload: dict[str, object],
    key: str,
    *,
    error_detail: str,
) -> str:
    value = payload[key]
    if not isinstance(value, str):
        raise ValueError(error_detail)
    return value


def _parse_candidate_start_job_id(
    payload: dict[str, object],
    *,
    error_detail: str,
) -> uuid.UUID:
    job_id = uuid.UUID(
        _candidate_start_string(payload, "job_id", error_detail=error_detail)
    )
    if job_id.int == 0:
        raise ValueError(error_detail)
    return job_id


def _validate_candidate_backup_start_payload(
    payload: dict[str, object],
    *,
    target_date: str,
) -> uuid.UUID:
    error_detail = "Rust backup start response validation failed"
    _validate_candidate_start_keys(
        payload,
        expected_keys={"job_id", "status", "target_date"},
        error_detail=error_detail,
    )
    job_id = _parse_candidate_start_job_id(payload, error_detail=error_detail)
    _validate_candidate_start_status(
        payload,
        error_detail=error_detail,
    )
    rust_target_date = _candidate_start_string(
        payload,
        "target_date",
        error_detail=error_detail,
    )
    if rust_target_date != target_date:
        raise ValueError(error_detail)
    return job_id


def _validate_candidate_export_start_payload(payload: dict[str, object]) -> uuid.UUID:
    error_detail = "Rust export start response validation failed"
    _validate_candidate_start_keys(
        payload,
        expected_keys={"job_id", "status", "message"},
        error_detail=error_detail,
    )
    job_id = _parse_candidate_start_job_id(payload, error_detail=error_detail)
    _validate_candidate_start_status(
        payload,
        error_detail=error_detail,
    )
    _validate_candidate_start_message(
        payload,
        expected_message="Export job started. Check status with GET /api/v1/data/jobs/{job_id}.",
        error_detail=error_detail,
    )
    return job_id


def _validate_candidate_restore_start_payload(payload: dict[str, object]) -> uuid.UUID:
    error_detail = "Rust restore start response validation failed"
    _validate_candidate_start_keys(
        payload,
        expected_keys={"job_id", "status", "message"},
        error_detail=error_detail,
    )
    job_id = _parse_candidate_start_job_id(payload, error_detail=error_detail)
    _validate_candidate_start_status(
        payload,
        error_detail=error_detail,
    )
    _validate_candidate_start_message(
        payload,
        expected_message="Restore job started. Your data will be read-only during restore.",
        error_detail=error_detail,
    )
    return job_id


async def _validate_candidate_start_job_identity(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    job_id: uuid.UUID,
    expected_job_type: JobType,
    expected_payload: dict | None,
    error_detail: str,
) -> None:
    result = await db.execute(select(AsyncJob).where(AsyncJob.id == job_id))
    job = result.scalar_one_or_none()
    if job is None:
        raise ValueError(error_detail)
    if job.user_id != user_id:
        raise ValueError(error_detail)
    if job.job_type != expected_job_type:
        raise ValueError(error_detail)
    if job.status != JobStatus.PENDING:
        raise ValueError(error_detail)
    if job.payload != expected_payload:
        raise ValueError(error_detail)


def _json_datetime(value) -> str:
    return value.isoformat().replace("+00:00", "Z")


async def _materialize_backup_job_status_response(job: AsyncJob) -> JobStatusResponse:
    public_result = public_job_result(job)
    payload = await materialize_candidate_backup_job_status(
        job={
            "id": str(job.id),
            "job_type": job.job_type,
            "status": job.status,
            "result": job.result,
            "error_message": job.error_message,
            "created_at": _json_datetime(job.created_at),
            "updated_at": _json_datetime(job.updated_at),
            "export_file_exists": (
                bool(public_result and public_result.get("download_ready"))
                if job.job_type == JobType.EXPORT
                else False
            ),
        }
    )
    try:
        response = JobStatusResponse.model_validate(payload)
        expected_response = _build_job_status_response(job)
        if response.model_dump(mode="json") != expected_response.model_dump(mode="json"):
            raise ValueError("Rust materialized job-status response did not match Python truth")
        return response
    except (ValidationError, ValueError) as exc:
        raise CandidateWriteClientError(
            "Rust backup job-status materialize response validation failed",
            status_code=502,
            body={"error": "Rust backup job-status materialize response validation failed"},
        ) from exc


async def _materialize_backup_job_status_not_found_public_detail() -> tuple[int, str]:
    payload = await materialize_candidate_backup_job_status_not_found_detail()
    return _validate_export_download_materialized_detail(
        payload,
        error_message="Rust backup job-status not-found response validation failed",
        expected_status_code=404,
        expected_detail="Async Job not found",
    )


async def _materialize_export_history_response(exports) -> ExportHistoryResponse:
    payload = await materialize_candidate_export_history_response(
        exports=[
            {
                "job_id": str(item.job_id),
                "status": item.status,
                "filename": item.filename,
                "size_bytes": item.size_bytes,
                "created_at": _json_datetime(item.created_at),
                "updated_at": _json_datetime(item.updated_at),
                "error_message": item.error_message,
                "export_file_exists": item.download_ready,
            }
            for item in exports
        ]
    )
    try:
        response = ExportHistoryResponse.model_validate(payload)
        expected_response = _build_export_history_response(exports)
        if response.model_dump(mode="json") != expected_response.model_dump(mode="json"):
            raise ValueError("Rust materialized export-history response did not match Python truth")
        return response
    except (ValidationError, ValueError) as exc:
        raise CandidateWriteClientError(
            "Rust export history materialize response validation failed",
            status_code=502,
            body={"error": "Rust export history materialize response validation failed"},
        ) from exc


async def _materialize_backup_list_response(backups: list[dict]) -> BackupListResponse:
    payload = await materialize_candidate_backup_list_response(
        backups=[
            {
                "filename": item["filename"],
                "size_bytes": item["size_bytes"],
            }
            for item in backups
        ]
    )
    try:
        response = BackupListResponse.model_validate(payload)
        expected_response = _build_backup_list_response(backups)
        if response.model_dump(mode="json") != expected_response.model_dump(mode="json"):
            raise ValueError("Rust materialized backup-list response did not match Python truth")
        return response
    except (ValidationError, ValueError) as exc:
        raise CandidateWriteClientError(
            "Rust backup list materialize response validation failed",
            status_code=502,
            body={"error": "Rust backup list materialize response validation failed"},
        ) from exc


async def _materialize_backup_start_public_response(
    *,
    job_id: uuid.UUID,
    target_date: str,
) -> BackupCreateResponse:
    payload = _require_exact_materialized_public_contract(
        await materialize_candidate_backup_start_response(
            job_id=str(job_id),
            target_date=target_date,
        ),
        expected_payload={
            "job_id": str(job_id),
            "status": "pending",
            "message": "Backup job started. Check status with GET /api/v1/data/jobs/{job_id}.",
            "target_date": target_date,
        },
        error_message="Rust backup start materialize response validation failed",
    )
    try:
        return BackupCreateResponse.model_validate(payload)
    except ValidationError as exc:
        raise CandidateWriteClientError(
            "Rust backup start materialize response validation failed",
            status_code=502,
            body={"error": "Rust backup start materialize response validation failed"},
        ) from exc


def _require_exact_materialized_public_contract(
    payload: object,
    *,
    expected_payload: dict[str, object],
    error_message: str,
) -> dict[str, object]:
    if not isinstance(payload, dict) or payload != expected_payload:
        raise CandidateWriteClientError(
            error_message,
            status_code=502,
            body={"error": error_message},
        )
    return payload


async def _materialize_export_start_public_response(job_id: uuid.UUID) -> ExportResponse:
    payload = _require_exact_materialized_public_contract(
        await materialize_candidate_export_start_response(job_id=str(job_id)),
        expected_payload={
            "job_id": str(job_id),
            "status": "pending",
            "message": "Export job started. Check status with GET /api/v1/data/jobs/{job_id}.",
        },
        error_message="Rust export start materialize response validation failed",
    )
    try:
        return ExportResponse.model_validate(payload)
    except ValidationError as exc:
        raise CandidateWriteClientError(
            "Rust export start materialize response validation failed",
            status_code=502,
            body={"error": "Rust export start materialize response validation failed"},
        ) from exc


async def _materialize_restore_start_public_response(job_id: uuid.UUID) -> RestoreResponse:
    payload = _require_exact_materialized_public_contract(
        await materialize_candidate_restore_start_response(job_id=str(job_id)),
        expected_payload={
            "job_id": str(job_id),
            "status": "pending",
            "message": "Restore job started. Your data will be read-only during restore.",
            "warnings": None,
        },
        error_message="Rust restore start materialize response validation failed",
    )
    try:
        return RestoreResponse.model_validate(payload)
    except ValidationError as exc:
        raise CandidateWriteClientError(
            "Rust restore start materialize response validation failed",
            status_code=502,
            body={"error": "Rust restore start materialize response validation failed"},
        ) from exc


async def _materialize_import_success_public_response(
    *,
    job_id: uuid.UUID,
    message: str,
    warnings: list[str] | None,
) -> ImportResponse:
    payload = _require_exact_materialized_public_contract(
        await materialize_candidate_import_success_response(
            job_id=str(job_id),
            message=message,
            warnings=warnings,
        ),
        expected_payload={
            "job_id": str(job_id),
            "status": "completed",
            "message": message,
            "warnings": warnings,
        },
        error_message="Rust import success materialize response validation failed",
    )
    try:
        return ImportResponse.model_validate(payload)
    except ValidationError as exc:
        raise CandidateWriteClientError(
            "Rust import success materialize response validation failed",
            status_code=502,
            body={"error": "Rust import success materialize response validation failed"},
        ) from exc


async def _load_backup_job_with_candidate_shadow(
    *,
    user_id: uuid.UUID,
    job_id: uuid.UUID,
    db: AsyncSession,
    expected_job_type: str | None = None,
) -> tuple[AsyncJob, JobStatusResponse]:
    result = await db.execute(
        select(AsyncJob).where(AsyncJob.id == job_id, AsyncJob.user_id == user_id)
    )
    job = result.scalar_one_or_none()
    if job is None:
        if rust_candidate_write_enabled():
            try:
                status_code, detail = await _materialize_backup_job_status_not_found_public_detail()
            except CandidateWriteClientError as err:
                _raise_backup_control_plane_error(err)
            raise HTTPException(status_code=status_code, detail=detail)
        raise HTTPException(status_code=404, detail="Async Job not found")

    if expected_job_type is not None and job.job_type != expected_job_type:
        raise HTTPException(status_code=404, detail="Async Job not found")

    response = _build_job_status_response(job)
    if rust_candidate_write_enabled() and job.job_type in _SHADOW_COMPARE_JOB_TYPES:
        shadow_context = _build_backup_job_status_shadow_context(
            user_id=user_id,
            job_id=job.id,
            job_type=job.job_type,
        )
        try:
            rust_payload = await get_candidate_backup_job_status(
                user_id=user_id,
                job_id=job_id,
            )
        except CandidateWriteClientError as err:
            _raise_backup_job_status_shadow_read_error(
                err,
                shadow_context=shadow_context,
            )
        _assert_backup_job_status_shadow_matches(
            shadow_context=shadow_context,
            expected=response,
            rust_payload=rust_payload,
        )

    return job, response


def _validate_export_download_materialized_detail(
    payload: object,
    *,
    error_message: str,
    expected_status_code: int,
    expected_detail: str,
) -> tuple[int, str]:
    try:
        if not isinstance(payload, dict):
            raise TypeError("payload must be an object")
        if set(payload.keys()) != {"status_code", "detail"}:
            raise ValueError("payload must contain exactly status_code and detail")
        status_code = payload["status_code"]
        if type(status_code) is not int:
            raise TypeError("status_code must be an integer")
        if not 400 <= status_code <= 599:
            raise ValueError("status_code must be a valid error HTTP status code")
        if status_code != expected_status_code:
            raise ValueError(f"status_code must equal {expected_status_code}")
        detail = payload["detail"]
        if not isinstance(detail, str):
            raise TypeError("detail must be a string")
        if detail != expected_detail:
            raise ValueError("detail must match the expected public error contract")
    except (KeyError, TypeError, ValueError) as exc:
        raise CandidateWriteClientError(
            error_message,
            status_code=502,
            body={"error": error_message},
        ) from exc
    return status_code, detail


async def _materialize_export_download_not_ready_public_detail(status_value: str) -> tuple[int, str]:
    payload = await materialize_candidate_export_download_not_ready_detail(status=status_value)
    return _validate_export_download_materialized_detail(
        payload,
        error_message="Rust export download not-ready response validation failed",
        expected_status_code=400,
        expected_detail=_export_not_ready_detail(status_value),
    )


async def _materialize_export_download_missing_file_public_detail() -> tuple[int, str]:
    payload = await materialize_candidate_export_download_missing_file_detail()
    return _validate_export_download_materialized_detail(
        payload,
        error_message="Rust export download missing-file response validation failed",
        expected_status_code=404,
        expected_detail="Export file not found on disk",
    )


async def _materialize_import_invalid_archive_public_detail() -> tuple[int, str]:
    payload = await materialize_candidate_import_invalid_archive_detail()
    return _validate_export_download_materialized_detail(
        payload,
        error_message="Rust import invalid-archive response validation failed",
        expected_status_code=400,
        expected_detail="File must be a .tar.gz archive",
    )


async def _materialize_import_archive_too_large_public_detail() -> tuple[int, str]:
    payload = await materialize_candidate_import_archive_too_large_detail()
    return _validate_export_download_materialized_detail(
        payload,
        error_message="Rust import archive-too-large response validation failed",
        expected_status_code=400,
        expected_detail=_import_too_large_detail(),
    )


async def _materialize_restore_backup_not_found_public_detail() -> tuple[int, str]:
    payload = await materialize_candidate_restore_backup_not_found_detail()
    return _validate_export_download_materialized_detail(
        payload,
        error_message="Rust restore backup-not-found response validation failed",
        expected_status_code=404,
        expected_detail="Backup not found",
    )


def _backup_job_status_shadow_error_detail(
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


def _log_backup_job_status_shadow_failure(detail: dict) -> None:
    logger.warning(
        "Rust backup job-status shadow compare failed",
        extra={"shadow_event": detail},
    )


def _build_backup_job_status_shadow_context(
    *,
    user_id: uuid.UUID,
    job_id: uuid.UUID,
    job_type: str,
) -> dict[str, str]:
    return {
        "user_id": str(user_id),
        "job_id": str(job_id),
        "job_type": job_type,
    }


def _build_backup_job_status_shadow_event(
    *,
    shadow_context: dict[str, str],
    reason_code: str,
    public_detail: dict,
    internal_detail: dict,
) -> dict:
    return {
        "event_name": _SHADOW_EVENT_NAME,
        "schema_version": _SHADOW_EVENT_SCHEMA_VERSION,
        **shadow_context,
        "reason_code": reason_code,
        "public_detail": public_detail,
        "internal_detail": internal_detail,
    }


def _raise_backup_job_status_shadow_failure(
    *,
    shadow_context: dict[str, str],
    reason_code: str,
    message: str,
    public_evidence: dict | None = None,
    internal_evidence: dict | None = None,
    cause: Exception | None = None,
) -> None:
    public_detail = _backup_job_status_shadow_error_detail(
        reason_code=reason_code,
        message=message,
        **(public_evidence or {}),
    )
    log_detail = _backup_job_status_shadow_error_detail(
        reason_code=reason_code,
        message=message,
        **(internal_evidence or public_evidence or {}),
    )
    _log_backup_job_status_shadow_failure(
        _build_backup_job_status_shadow_event(
            shadow_context=shadow_context,
            reason_code=reason_code,
            public_detail=public_detail,
            internal_detail=log_detail,
        )
    )
    shadow_error = HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail=public_detail,
    )
    if cause is not None:
        raise shadow_error from cause
    raise shadow_error


def _truncate_shadow_compare_text(
    text: str,
    *,
    max_chars: int = _MAX_SHADOW_VALUE_CHARS,
) -> str:
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 1].rstrip() + "…"


def _raise_backup_job_status_shadow_read_error(
    err: CandidateWriteClientError,
    *,
    shadow_context: dict[str, str],
) -> None:
    detail = None
    if isinstance(err.body, dict):
        detail = err.body.get("error") or err.body.get("detail")
    _raise_backup_job_status_shadow_failure(
        shadow_context=shadow_context,
        reason_code="rust_shadow_transport_error",
        message="Rust backup job-status shadow read failed",
        internal_evidence={
            "rust_status_code": err.status_code,
            "rust_error": _truncate_shadow_compare_text(str(detail or str(err))),
        },
    )


def _format_shadow_compare_path(prefix: str, part: str) -> str:
    if not prefix:
        return part
    if part.startswith("["):
        return f"{prefix}{part}"
    return f"{prefix}.{part}"


def _normalize_shadow_compare_value(value):
    if value is _MISSING:
        return "<missing>"
    if isinstance(value, str):
        return _truncate_shadow_compare_text(value)
    if isinstance(value, (bool, int, float)) or value is None:
        return value
    try:
        serialized = json.dumps(value, ensure_ascii=False, sort_keys=True)
    except TypeError:
        serialized = repr(value)
    return _truncate_shadow_compare_text(serialized)


def _cap_shadow_compare_entries(entries: list[dict], max_items: int) -> tuple[list[dict], bool]:
    if len(entries) <= max_items:
        return entries, False
    return entries[:max_items], True


def _build_shadow_validation_error_evidence(exc: ValidationError) -> dict:
    validation_errors = _summarize_shadow_validation_errors(exc)
    reported_errors, truncated = _cap_shadow_compare_entries(
        validation_errors,
        _MAX_SHADOW_VALIDATION_ERRORS,
    )
    return {
        "validation_error_count": len(validation_errors),
        "validation_errors_truncated": truncated,
        "validation_errors": reported_errors,
    }


def _public_shadow_validation_error_evidence(internal_evidence: dict) -> dict:
    return {
        "validation_error_count": internal_evidence["validation_error_count"],
        "validation_errors_truncated": internal_evidence["validation_errors_truncated"],
    }


def _build_shadow_mismatch_evidence(
    expected_payload: dict,
    rust_response_payload: dict,
) -> dict:
    mismatched_fields = _collect_shadow_compare_differences(
        expected_payload,
        rust_response_payload,
    )
    reported_fields, truncated = _cap_shadow_compare_entries(
        mismatched_fields,
        _MAX_SHADOW_MISMATCH_FIELDS,
    )
    return {
        "mismatch_count": len(mismatched_fields),
        "mismatched_fields_truncated": truncated,
        "mismatched_fields": reported_fields,
    }


def _public_shadow_mismatch_evidence(internal_evidence: dict) -> dict:
    return {
        "mismatch_count": internal_evidence["mismatch_count"],
        "mismatched_fields_truncated": internal_evidence["mismatched_fields_truncated"],
    }


_MISSING = object()


def _collect_shadow_compare_differences(
    expected,
    actual,
    *,
    path: str = "",
) -> list[dict]:
    if isinstance(expected, dict) and isinstance(actual, dict):
        differences: list[dict] = []
        for key in sorted(set(expected) | set(actual)):
            differences.extend(
                _collect_shadow_compare_differences(
                    expected.get(key, _MISSING),
                    actual.get(key, _MISSING),
                    path=_format_shadow_compare_path(path, key),
                )
            )
        return differences

    if isinstance(expected, list) and isinstance(actual, list):
        differences: list[dict] = []
        max_len = max(len(expected), len(actual))
        for index in range(max_len):
            differences.extend(
                _collect_shadow_compare_differences(
                    expected[index] if index < len(expected) else _MISSING,
                    actual[index] if index < len(actual) else _MISSING,
                    path=_format_shadow_compare_path(path, f"[{index}]"),
                )
            )
        return differences

    if expected == actual:
        return []

    return [
        {
            "path": path or "$",
            "python": _normalize_shadow_compare_value(expected),
            "rust": _normalize_shadow_compare_value(actual),
        }
    ]


def _summarize_shadow_validation_errors(exc: ValidationError) -> list[dict[str, str]]:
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


def _assert_backup_job_status_shadow_matches(
    *,
    shadow_context: dict[str, str],
    expected: JobStatusResponse,
    rust_payload: dict,
) -> None:
    try:
        rust_response = JobStatusResponse.model_validate(rust_payload)
    except ValidationError as exc:
        internal_evidence = _build_shadow_validation_error_evidence(exc)
        _raise_backup_job_status_shadow_failure(
            shadow_context=shadow_context,
            reason_code="rust_shadow_validation_error",
            message="Rust backup job-status shadow response validation failed",
            public_evidence=_public_shadow_validation_error_evidence(internal_evidence),
            internal_evidence=internal_evidence,
            cause=exc,
        )

    expected_payload = expected.model_dump(mode="json")
    rust_response_payload = rust_response.model_dump(mode="json")
    if rust_response_payload != expected_payload:
        mismatch_evidence = _build_shadow_mismatch_evidence(
            expected_payload,
            rust_response_payload,
        )
        _raise_backup_job_status_shadow_failure(
            shadow_context=shadow_context,
            reason_code="rust_shadow_mismatch",
            message="Rust backup job-status shadow mismatch",
            public_evidence=_public_shadow_mismatch_evidence(mismatch_evidence),
            internal_evidence=mismatch_evidence,
        )


def _log_export_history_shadow_failure(detail: dict) -> None:
    logger.warning(
        "Rust export history shadow compare failed",
        extra={"shadow_event": detail},
    )


def _build_export_history_shadow_context(
    *,
    user_id: uuid.UUID,
) -> dict[str, str]:
    return {
        "user_id": str(user_id),
    }


def _build_export_history_shadow_event(
    *,
    shadow_context: dict[str, str],
    reason_code: str,
    public_detail: dict,
    internal_detail: dict,
) -> dict:
    return {
        "event_name": _EXPORT_HISTORY_SHADOW_EVENT_NAME,
        "schema_version": _EXPORT_HISTORY_SHADOW_EVENT_SCHEMA_VERSION,
        **shadow_context,
        "reason_code": reason_code,
        "public_detail": public_detail,
        "internal_detail": internal_detail,
    }


def _raise_export_history_shadow_failure(
    *,
    shadow_context: dict[str, str],
    reason_code: str,
    message: str,
    public_evidence: dict | None = None,
    internal_evidence: dict | None = None,
    cause: Exception | None = None,
) -> None:
    public_detail = _backup_job_status_shadow_error_detail(
        reason_code=reason_code,
        message=message,
        **(public_evidence or {}),
    )
    log_detail = _backup_job_status_shadow_error_detail(
        reason_code=reason_code,
        message=message,
        **(internal_evidence or public_evidence or {}),
    )
    _log_export_history_shadow_failure(
        _build_export_history_shadow_event(
            shadow_context=shadow_context,
            reason_code=reason_code,
            public_detail=public_detail,
            internal_detail=log_detail,
        )
    )
    shadow_error = HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail=public_detail,
    )
    if cause is not None:
        raise shadow_error from cause
    raise shadow_error


def _raise_export_history_shadow_read_error(
    err: CandidateWriteClientError,
    *,
    shadow_context: dict[str, str],
) -> None:
    detail = None
    if isinstance(err.body, dict):
        detail = err.body.get("error") or err.body.get("detail")
    _raise_export_history_shadow_failure(
        shadow_context=shadow_context,
        reason_code="rust_shadow_transport_error",
        message="Rust export history shadow read failed",
        internal_evidence={
            "rust_status_code": err.status_code,
            "rust_error": _truncate_shadow_compare_text(str(detail or str(err))),
        },
    )


def _assert_export_history_shadow_matches(
    *,
    shadow_context: dict[str, str],
    expected: ExportHistoryResponse,
    rust_payload: dict,
) -> None:
    try:
        rust_response = ExportHistoryResponse.model_validate(rust_payload)
    except ValidationError as exc:
        internal_evidence = _build_shadow_validation_error_evidence(exc)
        _raise_export_history_shadow_failure(
            shadow_context=shadow_context,
            reason_code="rust_shadow_validation_error",
            message="Rust export history shadow response validation failed",
            public_evidence=_public_shadow_validation_error_evidence(internal_evidence),
            internal_evidence=internal_evidence,
            cause=exc,
        )

    expected_payload = expected.model_dump(mode="json")
    rust_response_payload = rust_response.model_dump(mode="json")
    if rust_response_payload != expected_payload:
        mismatch_evidence = _build_shadow_mismatch_evidence(
            expected_payload,
            rust_response_payload,
        )
        _raise_export_history_shadow_failure(
            shadow_context=shadow_context,
            reason_code="rust_shadow_mismatch",
            message="Rust export history shadow mismatch",
            public_evidence=_public_shadow_mismatch_evidence(mismatch_evidence),
            internal_evidence=mismatch_evidence,
        )


def _build_backup_list_shadow_context(
    *,
    user_id: uuid.UUID,
) -> dict[str, str]:
    return {
        "user_id": str(user_id),
    }


def _build_backup_list_shadow_event(
    *,
    shadow_context: dict[str, str],
    reason_code: str,
    public_detail: dict,
    internal_detail: dict,
) -> dict:
    return {
        "event_name": _BACKUP_LIST_SHADOW_EVENT_NAME,
        "schema_version": _BACKUP_LIST_SHADOW_EVENT_SCHEMA_VERSION,
        **shadow_context,
        "reason_code": reason_code,
        "public_detail": public_detail,
        "internal_detail": internal_detail,
    }


def _log_backup_list_shadow_failure(detail: dict) -> None:
    logger.warning(
        "Rust backup list shadow compare failed",
        extra={"shadow_event": detail},
    )


def _raise_backup_list_shadow_failure(
    *,
    shadow_context: dict[str, str],
    reason_code: str,
    message: str,
    public_evidence: dict | None = None,
    internal_evidence: dict | None = None,
    cause: Exception | None = None,
) -> None:
    public_detail = _backup_job_status_shadow_error_detail(
        reason_code=reason_code,
        message=message,
        **(public_evidence or {}),
    )
    log_detail = _backup_job_status_shadow_error_detail(
        reason_code=reason_code,
        message=message,
        **(internal_evidence or public_evidence or {}),
    )
    _log_backup_list_shadow_failure(
        _build_backup_list_shadow_event(
            shadow_context=shadow_context,
            reason_code=reason_code,
            public_detail=public_detail,
            internal_detail=log_detail,
        )
    )
    shadow_error = HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail=public_detail,
    )
    if cause is not None:
        raise shadow_error from cause
    raise shadow_error


def _raise_backup_list_shadow_read_error(
    err: CandidateWriteClientError,
    *,
    shadow_context: dict[str, str],
) -> None:
    detail = None
    if isinstance(err.body, dict):
        detail = err.body.get("error") or err.body.get("detail")
    _raise_backup_list_shadow_failure(
        shadow_context=shadow_context,
        reason_code="rust_shadow_transport_error",
        message="Rust backup list shadow read failed",
        internal_evidence={
            "rust_status_code": err.status_code,
            "rust_error": _truncate_shadow_compare_text(str(detail or str(err))),
        },
    )


def _assert_backup_list_shadow_matches(
    *,
    shadow_context: dict[str, str],
    expected: BackupListResponse,
    rust_payload: dict,
) -> None:
    try:
        rust_response = BackupListResponse.model_validate(rust_payload)
    except ValidationError as exc:
        internal_evidence = _build_shadow_validation_error_evidence(exc)
        _raise_backup_list_shadow_failure(
            shadow_context=shadow_context,
            reason_code="rust_shadow_validation_error",
            message="Rust backup list shadow response validation failed",
            public_evidence=_public_shadow_validation_error_evidence(internal_evidence),
            internal_evidence=internal_evidence,
            cause=exc,
        )

    expected_payload = expected.model_dump(mode="json")
    rust_response_payload = rust_response.model_dump(mode="json")
    if rust_response_payload != expected_payload:
        mismatch_evidence = _build_shadow_mismatch_evidence(
            expected_payload,
            rust_response_payload,
        )
        _raise_backup_list_shadow_failure(
            shadow_context=shadow_context,
            reason_code="rust_shadow_mismatch",
            message="Rust backup list shadow mismatch",
            public_evidence=_public_shadow_mismatch_evidence(mismatch_evidence),
            internal_evidence=mismatch_evidence,
        )


async def _load_backup_list_with_candidate_shadow(
    *,
    user_id: uuid.UUID,
) -> tuple[list[dict], BackupListResponse]:
    backups = list_backups(user_id)
    response = _build_backup_list_response(backups)
    if rust_candidate_write_enabled():
        shadow_context = _build_backup_list_shadow_context(user_id=user_id)
        try:
            rust_payload = await get_candidate_backup_list(user_id=user_id)
        except CandidateWriteClientError as err:
            _raise_backup_list_shadow_read_error(
                err,
                shadow_context=shadow_context,
            )
        _assert_backup_list_shadow_matches(
            shadow_context=shadow_context,
            expected=response,
            rust_payload=rust_payload,
        )
    return backups, response


@router.get("/backups", response_model=BackupListResponse)
async def get_backup_list(
    user: User = Depends(get_current_user),
):
    """List available backups for the current user."""
    backups, response = await _load_backup_list_with_candidate_shadow(user_id=user.id)
    if rust_candidate_write_enabled():
        try:
            return await _materialize_backup_list_response(backups)
        except CandidateWriteClientError as err:
            _raise_backup_control_plane_error(err)
    return response


@router.post("/backup", response_model=BackupCreateResponse)
async def trigger_backup(
    body: BackupCreateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Start async backup creation. Returns a job ID to poll for status."""
    target_date = body.target_date.isoformat()

    if rust_candidate_write_enabled():
        try:
            rust_payload = await create_candidate_backup_start(
                user_id=user.id,
                target_date=target_date,
            )
            job_id = _validate_candidate_backup_start_payload(
                rust_payload,
                target_date=target_date,
            )
            await _validate_candidate_start_job_identity(
                db,
                user_id=user.id,
                job_id=job_id,
                expected_job_type=JobType.BACKUP,
                expected_payload={"target_date": target_date},
                error_detail="Rust backup start response validation failed",
            )
            return await _materialize_backup_start_public_response(
                job_id=job_id,
                target_date=target_date,
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Rust backup start response validation failed",
            ) from exc
        except CandidateWriteClientError as err:
            _raise_backup_control_plane_error(err)

    if not get_settings().PYTHON_BACKUP_EXPORT_RESTORE_EMITTER_ENABLED:
        _raise_backup_export_restore_emitter_disabled()

    job = AsyncJob(
        user_id=user.id,
        job_type=JobType.BACKUP,
        status=JobStatus.PENDING,
        payload={"target_date": target_date},
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)

    await backup_user_task.kiq(str(user.id), target_date)

    return BackupCreateResponse(
        job_id=job.id,
        status="pending",
        message="Backup job started. Check status with GET /api/v1/data/jobs/{job_id}.",
        target_date=target_date,
    )


@router.post("/restore", response_model=RestoreResponse)
async def trigger_restore(
    body: RestoreRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Restore user data from a backup. Creates an async job."""
    # Validate backup exists
    backups, _ = await _load_backup_list_with_candidate_shadow(user_id=user.id)
    if not any(b["filename"] == body.filename for b in backups):
        if rust_candidate_write_enabled():
            try:
                status_code, detail = await _materialize_restore_backup_not_found_public_detail()
            except CandidateWriteClientError as err:
                _raise_backup_control_plane_error(err)
            raise HTTPException(status_code=status_code, detail=detail)
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Backup not found")

    if rust_candidate_write_enabled():
        try:
            rust_payload = await create_candidate_restore_start(
                user_id=user.id,
                filename=body.filename,
            )
            job_id = _validate_candidate_restore_start_payload(rust_payload)
            await _validate_candidate_start_job_identity(
                db,
                user_id=user.id,
                job_id=job_id,
                expected_job_type=JobType.RESTORE,
                expected_payload={"filename": body.filename},
                error_detail="Rust restore start response validation failed",
            )
            return await _materialize_restore_start_public_response(job_id)
        except (TypeError, ValueError) as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Rust restore start response validation failed",
            ) from exc
        except CandidateWriteClientError as err:
            _raise_backup_control_plane_error(err)

    if not get_settings().PYTHON_BACKUP_EXPORT_RESTORE_EMITTER_ENABLED:
        _raise_backup_export_restore_emitter_disabled()

    # Create async job
    job = AsyncJob(
        user_id=user.id,
        job_type=JobType.RESTORE,
        status=JobStatus.PENDING,
        payload={"filename": body.filename},
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)

    # Kick off task
    await restore_user_task.kiq(str(user.id), body.filename)

    response = RestoreResponse(
        job_id=job.id,
        status="pending",
        message="Restore job started. Your data will be read-only during restore.",
    )
    return response


@router.post("/export", response_model=ExportResponse)
async def trigger_export(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Start async data export. Returns a job ID to poll for status."""
    if rust_candidate_write_enabled():
        try:
            rust_payload = await create_candidate_export_start(user_id=user.id)
            job_id = _validate_candidate_export_start_payload(rust_payload)
            await _validate_candidate_start_job_identity(
                db,
                user_id=user.id,
                job_id=job_id,
                expected_job_type=JobType.EXPORT,
                expected_payload=None,
                error_detail="Rust export start response validation failed",
            )
            return await _materialize_export_start_public_response(job_id)
        except (TypeError, ValueError) as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Rust export start response validation failed",
            ) from exc
        except CandidateWriteClientError as err:
            _raise_backup_control_plane_error(err)

    if not get_settings().PYTHON_BACKUP_EXPORT_RESTORE_EMITTER_ENABLED:
        _raise_backup_export_restore_emitter_disabled()

    job = AsyncJob(
        user_id=user.id,
        job_type=JobType.EXPORT,
        status=JobStatus.PENDING,
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)

    await export_user_task.kiq(str(user.id), str(job.id))

    response = ExportResponse(
        job_id=job.id,
        status="pending",
        message="Export job started. Check status with GET /api/v1/data/jobs/{job_id}.",
    )
    return response


@router.get("/exports", response_model=ExportHistoryResponse)
async def get_export_history(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List recent manual export jobs for the current user."""
    exports = await list_export_records(db, user.id)
    response = _build_export_history_response(exports)
    if rust_candidate_write_enabled():
        shadow_context = _build_export_history_shadow_context(user_id=user.id)
        try:
            rust_payload = await get_candidate_export_history(user_id=user.id)
        except CandidateWriteClientError as err:
            _raise_export_history_shadow_read_error(
                err,
                shadow_context=shadow_context,
            )
        _assert_export_history_shadow_matches(
            shadow_context=shadow_context,
            expected=response,
            rust_payload=rust_payload,
        )
        try:
            return await _materialize_export_history_response(exports)
        except CandidateWriteClientError as err:
            _raise_backup_control_plane_error(err)

    return response


@router.get("/export/{job_id}/download")
async def download_export(
    job_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Download a completed export file."""
    job, _ = await _load_backup_job_with_candidate_shadow(
        user_id=user.id,
        job_id=job_id,
        db=db,
        expected_job_type=JobType.EXPORT,
    )
    if job.status != JobStatus.COMPLETED:
        if rust_candidate_write_enabled():
            try:
                status_code, detail = await _materialize_export_download_not_ready_public_detail(
                    job.status
                )
            except CandidateWriteClientError as err:
                _raise_backup_control_plane_error(err)
            raise HTTPException(status_code=status_code, detail=detail)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=_export_not_ready_detail(job.status),
        )

    file_path = export_file_path(user.id, job_id)
    if not file_path.exists():
        if rust_candidate_write_enabled():
            try:
                status_code, detail = await _materialize_export_download_missing_file_public_detail()
            except CandidateWriteClientError as err:
                _raise_backup_control_plane_error(err)
            raise HTTPException(status_code=status_code, detail=detail)
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Export file not found on disk")

    return FileResponse(
        path=str(file_path),
        media_type="application/gzip",
        filename=file_path.name,
    )


@router.post("/import", response_model=ImportResponse)
async def trigger_import(
    file: UploadFile = File(...),
    mode: str = Query("replace", regex="^(replace)$"),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Import user data from an uploaded archive. Mode: replace."""
    if not file.filename or not file.filename.endswith((".tar.gz", ".tgz")):
        if rust_candidate_write_enabled():
            try:
                status_code, detail = await _materialize_import_invalid_archive_public_detail()
            except CandidateWriteClientError as err:
                _raise_backup_control_plane_error(err)
            raise HTTPException(status_code=status_code, detail=detail)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="File must be a .tar.gz archive")

    # Stream upload to a temp file to avoid loading 500MB into RAM
    tmp_dir = Path(settings.STORAGE_PATH) / "tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    tmp_path = tmp_dir / f"import-{user.id}-{uuid.uuid4()}.tar.gz"

    try:
        total_size = 0
        with open(str(tmp_path), "wb") as f:
            while chunk := await file.read(1024 * 1024):
                total_size += len(chunk)
                if total_size > MAX_IMPORT_SIZE_BYTES:
                    if rust_candidate_write_enabled():
                        try:
                            status_code, detail = await _materialize_import_archive_too_large_public_detail()
                        except CandidateWriteClientError as err:
                            _raise_backup_control_plane_error(err)
                        raise HTTPException(status_code=status_code, detail=detail)
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=_import_too_large_detail(),
                    )
                f.write(chunk)

        # Create async job for tracking
        job = AsyncJob(
            user_id=user.id,
            job_type=JobType.IMPORT,
            status=JobStatus.RUNNING,
            payload={"mode": mode, "filename": file.filename},
        )
        db.add(job)
        await db.commit()
        await db.refresh(job)

        # Run import synchronously (in the request) since it modifies user state
        result = await import_user_data(db, user.id, str(tmp_path), mode=mode)

        # Update job
        job_result = await db.execute(select(AsyncJob).where(AsyncJob.id == job.id))
        job = job_result.scalar_one()
        if result["status"] == "ok":
            job.status = JobStatus.COMPLETED
            job.result = result
        else:
            job.status = JobStatus.FAILED
            job.error_message = result.get("error", "")[:500]
        await db.commit()

        if result["status"] != "ok":
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=_import_failed_detail(result),
            )

        response = ImportResponse(
            job_id=job.id,
            status="completed",
            message=result.get("message", "Import completed"),
            warnings=result.get("warnings"),
        )
        if rust_candidate_write_enabled():
            try:
                return await _materialize_import_success_public_response(
                    job_id=job.id,
                    message=response.message,
                    warnings=response.warnings,
                )
            except CandidateWriteClientError as err:
                _raise_backup_control_plane_error(err)
        return response

    finally:
        if tmp_path.exists():
            tmp_path.unlink()


@router.get("/jobs/{job_id}", response_model=JobStatusResponse)
async def get_job_status(
    job_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Check the status of a backup/export/import job."""
    candidate_write_enabled = rust_candidate_write_enabled()
    job, response = await _load_backup_job_with_candidate_shadow(
        user_id=user.id,
        job_id=job_id,
        db=db,
    )
    if candidate_write_enabled and job.job_type in _SHADOW_COMPARE_JOB_TYPES:
        try:
            return await _materialize_backup_job_status_response(job)
        except CandidateWriteClientError as err:
            _raise_backup_control_plane_error(err)

    return response
