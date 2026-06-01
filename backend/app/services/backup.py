"""User backup service entrypoints."""

from __future__ import annotations

import logging
import uuid
from datetime import date
from typing import Any

from sqlalchemy import select

from app.config import get_settings
from app.db import async_session
from app.models.token_usage import AsyncJob
from app.models.user import User
from app.taskiq_broker import broker
from app.services.rust_candidate_write import (
    CandidateWriteClientError,
    create_candidate_backup_start,
    plan_candidate_restore_closeout,
    rust_candidate_write_enabled,
)

from . import backup_catalog as _backup_catalog
from . import backup_restore as _backup_restore

logger = logging.getLogger(__name__)

_RESTORE_CLOSEOUT_PLAN_VALIDATION_ERROR = (
    "Rust restore closeout plan response validation failed"
)

BACKUP_RETENTION_DAYS = _backup_catalog.BACKUP_RETENTION_DAYS
EXPORT_FAILURE_MESSAGE = _backup_catalog.EXPORT_FAILURE_MESSAGE
EXPORT_RETENTION_COUNT = _backup_catalog.EXPORT_RETENTION_COUNT
_DIRECT_USER_ID_TABLES = _backup_catalog._DIRECT_USER_ID_TABLES
_backup_dir = _backup_catalog._backup_dir
_INDIRECT_TABLES = _backup_catalog._INDIRECT_TABLES
_USER_TABLES = _backup_catalog._USER_TABLES
_export_user_data = _backup_catalog._export_user_data
_row_to_dict = _backup_catalog._row_to_dict
_serialize_value = _backup_catalog._serialize_value
_uploads_dir = _backup_catalog._uploads_dir
_write_archive = _backup_catalog._write_archive
cleanup_old_backups = _backup_catalog.cleanup_old_backups
cleanup_old_exports = _backup_catalog.cleanup_old_exports
create_backup = _backup_catalog.create_backup
export_file_path = _backup_catalog.export_file_path
export_record_from_job = _backup_catalog.export_record_from_job
list_backups = _backup_catalog.list_backups
list_export_records = _backup_catalog.list_export_records
public_job_error_message = _backup_catalog.public_job_error_message
public_job_result = _backup_catalog.public_job_result
backup_date_from_filename = _backup_catalog.backup_date_from_filename

_IMPORT_ORDER = _backup_restore._IMPORT_ORDER
_delete_user_data = _backup_restore._delete_user_data
_extract_upload_files = _backup_restore._extract_upload_files
_migrate_old_sticker_rows = _backup_restore._migrate_old_sticker_rows
_wipe_and_import = _backup_restore._wipe_and_import
enqueue_vector_rebuilds = _backup_restore.enqueue_vector_rebuilds
import_user_data = _backup_restore.import_user_data
restore_from_backup = _backup_restore.restore_from_backup

__all__ = [
    "BACKUP_RETENTION_DAYS",
    "EXPORT_FAILURE_MESSAGE",
    "EXPORT_RETENTION_COUNT",
    "_DIRECT_USER_ID_TABLES",
    "_backup_dir",
    "_INDIRECT_TABLES",
    "_IMPORT_ORDER",
    "_USER_TABLES",
    "_delete_user_data",
    "_export_user_data",
    "_extract_upload_files",
    "_migrate_old_sticker_rows",
    "_row_to_dict",
    "_serialize_value",
    "_uploads_dir",
    "_wipe_and_import",
    "_write_archive",
    "backup_cron_task",
    "backup_date_from_filename",
    "backup_user_task",
    "cleanup_old_backups",
    "cleanup_old_backups_if_enabled",
    "cleanup_old_exports",
    "cleanup_old_exports_if_enabled",
    "create_backup",
    "enqueue_vector_rebuilds",
    "export_file_path",
    "export_record_from_job",
    "export_user_task",
    "import_user_data",
    "list_backups",
    "list_export_records",
    "python_storage_cleanup_enabled",
    "public_job_error_message",
    "public_job_result",
    "restore_from_backup",
    "restore_user_task",
    "rust_restore_executor_enabled",
    "rust_storage_cleanup_owner_enabled",
]


def python_storage_cleanup_enabled() -> bool:
    return get_settings().PYTHON_STORAGE_CLEANUP_ENABLED


def rust_storage_cleanup_owner_enabled() -> bool:
    settings = get_settings()
    return (
        settings.RUST_STORAGE_CLEANUP_OWNER_ENABLED
        and settings.RUST_RUNTIME_MODE == "candidate_write"
    )


def _rust_restore_executor_enabled_for_settings(settings: Any) -> bool:
    return (
        getattr(settings, "RUST_RESTORE_EXECUTOR_ENABLED", False) is True
        and getattr(settings, "RUST_RUNTIME_MODE", "shadow") == "candidate_write"
    )


def rust_restore_executor_enabled() -> bool:
    return _rust_restore_executor_enabled_for_settings(get_settings())


def cleanup_old_backups_if_enabled(
    user_id: uuid.UUID,
    keep: int = BACKUP_RETENTION_DAYS,
) -> int:
    if rust_storage_cleanup_owner_enabled():
        logger.info(
            "Skipping Python backup cleanup for user %s because Rust storage cleanup owner is enabled",
            user_id,
        )
        return 0
    if not python_storage_cleanup_enabled():
        logger.info(
            "Skipping Python backup cleanup for user %s because Python storage cleanup is disabled",
            user_id,
        )
        return 0
    return cleanup_old_backups(user_id, keep=keep)


def cleanup_old_exports_if_enabled(
    user_id: uuid.UUID,
    keep: int = EXPORT_RETENTION_COUNT,
) -> int:
    if rust_storage_cleanup_owner_enabled():
        logger.info(
            "Skipping Python export cleanup for user %s because Rust storage cleanup owner is enabled",
            user_id,
        )
        return 0
    if not python_storage_cleanup_enabled():
        logger.info(
            "Skipping Python export cleanup for user %s because Python storage cleanup is disabled",
            user_id,
        )
        return 0
    return cleanup_old_exports(user_id, keep=keep)


def _validate_candidate_backup_cron_start_payload(
    payload: dict[str, object],
    *,
    target_date: str,
) -> dict[str, str]:
    error_message = "Rust backup start response validation failed"
    if not isinstance(payload, dict):
        raise ValueError(error_message)
    if set(payload.keys()) != {"job_id", "status", "target_date"}:
        raise ValueError(error_message)
    if not all(isinstance(payload[key], str) for key in ("job_id", "status", "target_date")):
        raise ValueError(error_message)
    try:
        job_id = uuid.UUID(payload["job_id"])
    except ValueError as exc:
        raise ValueError(error_message) from exc
    if job_id.int == 0:
        raise ValueError(error_message)
    if payload["status"] != "pending":
        raise ValueError(error_message)
    if payload["target_date"] != target_date:
        raise ValueError(error_message)
    return {
        "status": "pending",
        "job_id": str(job_id),
        "target_date": target_date,
    }


def _restore_error_message(result: dict[str, Any]) -> str:
    error = result.get("error", "")
    if not isinstance(error, str):
        return ""
    return error[:500]


def _validate_candidate_restore_closeout_plan(
    payload: dict[str, object],
    *,
    user_id: uuid.UUID,
    job_id: uuid.UUID,
    result: dict[str, Any],
) -> dict[str, object]:
    def invalid_payload() -> ValueError:
        return ValueError(_RESTORE_CLOSEOUT_PLAN_VALIDATION_ERROR)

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

    return job_closeout


async def _candidate_restore_closeout_plan_or_none(
    *,
    user_id: uuid.UUID,
    job_id: uuid.UUID,
    result: dict[str, Any],
) -> dict[str, object] | None:
    if not rust_candidate_write_enabled():
        return None

    try:
        plan = await plan_candidate_restore_closeout(
            user_id=user_id,
            job_id=job_id,
            result=result,
        )
        return _validate_candidate_restore_closeout_plan(
            plan,
            user_id=user_id,
            job_id=job_id,
            result=result,
        )
    except (CandidateWriteClientError, ValueError) as exc:
        logger.warning(
            "Rust restore closeout plan failed; falling back to Python restore closeout: %s",
            exc,
        )
        return None


def _apply_restore_job_closeout(
    job: AsyncJob,
    result: dict[str, Any],
    *,
    closeout_plan: dict[str, object] | None = None,
) -> None:
    if closeout_plan is None:
        if result.get("status") == "ok":
            job.status = "completed"
            job.result = result
            job.error_message = None
        else:
            job.status = "failed"
            job.error_message = _restore_error_message(result)
        return

    job.status = str(closeout_plan["job_status"])
    job_result = closeout_plan["job_result"]
    job.result = job_result if isinstance(job_result, dict) else None
    error_message = closeout_plan["error_message"]
    job.error_message = error_message if isinstance(error_message, str) else None


@broker.task
async def backup_user_task(user_id: str, target_date: str) -> dict:
    if rust_candidate_write_enabled():
        return {
            "status": "skipped",
            "reason": "rust_candidate_write_enabled",
        }

    settings = get_settings()
    if not settings.PYTHON_BACKUP_WORKER_ENABLED:
        return {
            "status": "skipped",
            "reason": "python_backup_worker_disabled",
        }

    uid = uuid.UUID(user_id)
    target = date.fromisoformat(target_date)

    async with async_session() as db:
        try:
            path = await create_backup(db, uid, target)
            cleaned = cleanup_old_backups_if_enabled(uid)
            return {
                "status": "ok",
                "path": str(path),
                "size_bytes": path.stat().st_size,
                "old_backups_cleaned": cleaned,
            }
        except Exception as exc:
            logger.error("Backup failed for user %s: %s", user_id, exc)
            return {"status": "error", "error": str(exc)}


@broker.task
async def backup_cron_task() -> dict:
    settings = get_settings()
    if not settings.PYTHON_BACKUP_CRON_ENABLED:
        return {
            "status": "skipped",
            "reason": "python_backup_cron_disabled",
            "total": 0,
            "results": [],
        }

    results = []
    async with async_session() as db:
        stmt = select(User).where(User.status == "active")
        user_result = await db.execute(stmt)
        users = list(user_result.scalars().all())

    today = date.today()
    target_date = today.isoformat()
    candidate_write_active = rust_candidate_write_enabled()
    for user in users:
        try:
            if candidate_write_active:
                rust_job = await create_candidate_backup_start(
                    user_id=user.id,
                    target_date=target_date,
                )
                validated_job = _validate_candidate_backup_cron_start_payload(
                    rust_job,
                    target_date=target_date,
                )
                results.append(
                    {
                        "user_id": str(user.id),
                        **validated_job,
                    }
                )
                continue

            async with async_session() as db:
                path = await create_backup(db, user.id, today)
                cleaned = cleanup_old_backups_if_enabled(user.id)
                results.append(
                    {
                        "user_id": str(user.id),
                        "status": "ok",
                        "size_bytes": path.stat().st_size,
                        "old_backups_cleaned": cleaned,
                    }
                )
        except Exception as exc:
            logger.error("Backup cron failed for user %s: %s", user.id, exc)
            results.append(
                {
                    "user_id": str(user.id),
                    "status": "error",
                    "error": str(exc),
                }
            )

    return {"total": len(results), "results": results}


@broker.task
async def restore_user_task(user_id: str, filename: str) -> dict:
    settings = get_settings()
    if not settings.PYTHON_RESTORE_WORKER_ENABLED:
        return {
            "status": "skipped",
            "reason": "python_restore_worker_disabled",
        }
    if _rust_restore_executor_enabled_for_settings(settings):
        return {
            "status": "skipped",
            "reason": "rust_restore_executor_enabled",
        }

    uid = uuid.UUID(user_id)
    async with async_session() as db:
        job_result = await db.execute(
            select(AsyncJob).where(
                AsyncJob.user_id == uid,
                AsyncJob.job_type == "restore",
                AsyncJob.status.in_(["pending", "running"]),
                AsyncJob.payload["filename"].astext == filename,
            ).order_by(AsyncJob.created_at.desc())
        )
        job = job_result.scalars().first()
        if job is not None:
            job.status = "running"
            job.attempts += 1
            await db.commit()

        result = await restore_from_backup(db, uid, filename)
        if job is None:
            return result

        closeout_plan = await _candidate_restore_closeout_plan_or_none(
            user_id=uid,
            job_id=job.id,
            result=result,
        )
        _apply_restore_job_closeout(job, result, closeout_plan=closeout_plan)
        await db.commit()
        return result


@broker.task
async def export_user_task(user_id: str, job_id: str) -> dict:
    if rust_candidate_write_enabled():
        return {
            "status": "skipped",
            "reason": "rust_candidate_write_enabled",
        }

    settings = get_settings()
    if not settings.PYTHON_EXPORT_WORKER_ENABLED:
        return {
            "status": "skipped",
            "reason": "python_export_worker_disabled",
        }

    uid = uuid.UUID(user_id)
    jid = uuid.UUID(job_id)

    async with async_session() as db:
        job_result = await db.execute(select(AsyncJob).where(AsyncJob.id == jid))
        job = job_result.scalar_one_or_none()
        if job is not None:
            job.status = "running"
            job.attempts += 1
            await db.commit()

        try:
            archive_path = export_file_path(uid, jid)
            payload = await _export_user_data(db, uid)
            size = await _write_archive(archive_path, payload, _uploads_dir(uid))
            cleaned = cleanup_old_exports_if_enabled(uid)

            if job is not None:
                job.status = "completed"
                job.result = {
                    "filename": archive_path.name,
                    "size_bytes": size,
                    "cleaned_exports": cleaned,
                }
                await db.commit()

            return {
                "status": "ok",
                "filename": archive_path.name,
                "size_bytes": size,
                "cleaned_exports": cleaned,
            }
        except Exception as exc:
            logger.error("Export failed for user %s: %s", uid, exc)
            if job is not None:
                job.status = "failed"
                job.error_message = str(exc)[:500]
                await db.commit()
            return {"status": "error", "error": str(exc)}
