from __future__ import annotations

import io
import json
import logging
import tarfile
import uuid
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.constants import JobStatus, JobType
from app.models.ai_character import AICharacter
from app.models.auto_fill_config import AutoFillConfig
from app.models.calendar import FestivalPreference
from app.models.conversation import Conversation, ChatMessage, ChatMessageAsset
from app.models.media import MediaAsset, Sticker, StickerPack
from app.models.memory import (
    MemoryCharacter,
    MemoryChatSummary,
    MemoryEvent,
    MemoryGeneric,
    MemoryMentalState,
    MemoryTask,
    MemoryWorldAnchor,
)
from app.models.memory_config import MemoryAuditLog, MemoryVisibilityConfig
from app.models.prompt import PromptBlock, PromptTemplate
from app.models.prompt_scheme import PromptScheme
from app.models.provider import (
    ExternalDataSource,
    UserModelProfile,
    UserProviderCredential,
)
from app.models.social import AIDiaryEntry, AIMoment, AIMomentInteraction, AIMomentMedia
from app.models.table_fill_scheme import TableFillScheme, TableFillSchemeBlock
from app.models.table_scheme import TableScheme
from app.models.token_usage import AsyncJob, TokenUsageDaily, TokenUsageLedger
from app.models.user import User
from app.models.user_profile import UserProfile

logger = logging.getLogger(__name__)
settings = get_settings()

CHAT_BACKUP_FORMAT_VERSION = 1
BACKUP_RETENTION_DAYS = 7
EXPORT_RETENTION_COUNT = 10
RESTORABLE_USER_FIELDS = {"username", "timezone"}
EXPORT_FAILURE_MESSAGE = (
    "Export failed. Please try again. If the problem persists, contact support."
)


@dataclass(slots=True)
class ExportRecord:
    job_id: uuid.UUID
    status: str
    filename: str | None
    size_bytes: int | None
    created_at: datetime
    updated_at: datetime
    error_message: str | None
    download_ready: bool


def _is_strict_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


_USER_TABLES = [
    UserProfile,
    PromptTemplate,
    PromptBlock,
    PromptScheme,
    TableScheme,
    TableFillScheme,
    TableFillSchemeBlock,
    AutoFillConfig,
    AICharacter,
    Conversation,
    ChatMessage,
    ChatMessageAsset,
    MediaAsset,
    StickerPack,
    Sticker,
    MemoryWorldAnchor,
    MemoryMentalState,
    MemoryCharacter,
    MemoryTask,
    MemoryChatSummary,
    MemoryEvent,
    MemoryGeneric,
    MemoryVisibilityConfig,
    MemoryAuditLog,
    AIDiaryEntry,
    AIMoment,
    AIMomentMedia,
    AIMomentInteraction,
    FestivalPreference,
    TokenUsageLedger,
    TokenUsageDaily,
    UserProviderCredential,
    UserModelProfile,
    ExternalDataSource,
]

_DIRECT_USER_ID_TABLES = {
    UserProfile,
    PromptTemplate,
    PromptScheme,
    TableScheme,
    TableFillScheme,
    AutoFillConfig,
    AICharacter,
    Conversation,
    MediaAsset,
    StickerPack,
    MemoryWorldAnchor,
    MemoryMentalState,
    MemoryCharacter,
    MemoryTask,
    MemoryChatSummary,
    MemoryEvent,
    MemoryGeneric,
    MemoryVisibilityConfig,
    MemoryAuditLog,
    AIDiaryEntry,
    AIMoment,
    AIMomentInteraction,
    FestivalPreference,
    TokenUsageLedger,
    TokenUsageDaily,
    UserProviderCredential,
    UserModelProfile,
    ExternalDataSource,
}

_INDIRECT_TABLES = {
    PromptBlock: ("template_id", PromptTemplate, "id"),
    TableFillSchemeBlock: ("scheme_id", TableFillScheme, "id"),
    ChatMessage: ("conversation_id", Conversation, "id"),
    ChatMessageAsset: ("message_id", ChatMessage, "id"),
    Sticker: ("pack_id", StickerPack, "id"),
    AIMomentMedia: ("moment_id", AIMoment, "id"),
}


def _backup_dir(user_id: uuid.UUID) -> Path:
    return Path(settings.STORAGE_PATH) / "backups" / str(user_id)


def _uploads_dir(user_id: uuid.UUID) -> Path:
    return Path(settings.STORAGE_PATH) / "uploads" / str(user_id)


def _exports_dir(user_id: uuid.UUID) -> Path:
    return Path(settings.STORAGE_PATH) / "exports" / str(user_id)


def export_file_path(user_id: uuid.UUID, job_id: uuid.UUID) -> Path:
    return _exports_dir(user_id) / f"{job_id}.tar.gz"


def backup_date_from_filename(filename: str) -> str:
    if filename.endswith(".tar.gz"):
        return filename[:-7]
    return Path(filename).stem


def _humanize_size(size: int) -> str:
    if size > 1024 * 1024:
        return f"{size / 1024 / 1024:.1f} MB"
    if size > 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size} B"


def _serialize_value(value):
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, bytes):
        return None
    if isinstance(value, list) and value and isinstance(value[0], float):
        return None
    return value


def _row_to_dict(row) -> dict:
    return {
        column.key: _serialize_value(getattr(row, column.key, None))
        for column in row.__table__.columns
    }


def _owned_ids_subquery(model, user_id: uuid.UUID):
    if model in _DIRECT_USER_ID_TABLES:
        return select(model.id).where(model.user_id == user_id)

    fk_col_name, parent_model, _ = _INDIRECT_TABLES[model]
    parent_ids = _owned_ids_subquery(parent_model, user_id)
    return select(model.id).where(getattr(model, fk_col_name).in_(parent_ids))


async def _export_user_data(db: AsyncSession, user_id: uuid.UUID) -> dict:
    data: dict[str, object] = {"chat_format_version": CHAT_BACKUP_FORMAT_VERSION}

    user_result = await db.execute(select(User).where(User.id == user_id))
    user = user_result.scalar_one_or_none()
    if user:
        user_dict = _row_to_dict(user)
        user_dict.pop("password_hash", None)
        data["user"] = user_dict

    for model in _USER_TABLES:
        table_name = model.__tablename__
        if model in _DIRECT_USER_ID_TABLES:
            stmt = select(model).where(model.user_id == user_id)
        else:
            stmt = select(model).where(model.id.in_(_owned_ids_subquery(model, user_id)))

        result = await db.execute(stmt)
        data[table_name] = [_row_to_dict(row) for row in result.scalars().all()]

    return data


async def _write_archive(
    archive_path: Path,
    payload: dict,
    uploads_dir: Path,
) -> int:
    archive_path.parent.mkdir(parents=True, exist_ok=True)
    json_bytes = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
    with tarfile.open(str(archive_path), "w:gz") as tar:
        info = tarfile.TarInfo(name="data.json")
        info.size = len(json_bytes)
        tar.addfile(info, io.BytesIO(json_bytes))
        if uploads_dir.exists():
            for file_path in uploads_dir.rglob("*"):
                if file_path.is_file():
                    arcname = "uploads/" + str(file_path.relative_to(uploads_dir))
                    tar.add(str(file_path), arcname=arcname)
    return archive_path.stat().st_size


async def create_backup(db: AsyncSession, user_id: uuid.UUID, target_date: date) -> Path:
    backup_path = _backup_dir(user_id) / f"{target_date.isoformat()}.tar.gz"
    user_data = await _export_user_data(db, user_id)
    await _write_archive(backup_path, user_data, _uploads_dir(user_id))
    logger.info("Backup created: %s", backup_path)
    return backup_path


def cleanup_old_backups(user_id: uuid.UUID, keep: int = BACKUP_RETENTION_DAYS) -> int:
    backup_dir = _backup_dir(user_id)
    if not backup_dir.exists():
        return 0
    files = sorted(backup_dir.glob("*.tar.gz"))
    if len(files) <= keep:
        return 0
    for file_path in files[:-keep]:
        file_path.unlink()
        logger.info("Deleted old backup: %s", file_path)
    return len(files) - keep


def cleanup_old_exports(user_id: uuid.UUID, keep: int = EXPORT_RETENTION_COUNT) -> int:
    export_dir = _exports_dir(user_id)
    if not export_dir.exists():
        return 0
    files = sorted(
        export_dir.glob("*.tar.gz"),
        key=lambda item: item.stat().st_mtime,
        reverse=True,
    )
    if len(files) <= keep:
        return 0
    for file_path in files[keep:]:
        file_path.unlink(missing_ok=True)
        logger.info("Deleted old export: %s", file_path)
    return len(files) - keep


def list_backups(user_id: uuid.UUID) -> list[dict]:
    backup_dir = _backup_dir(user_id)
    if not backup_dir.exists():
        return []
    return [
        {
            "filename": file_path.name,
            "date": backup_date_from_filename(file_path.name),
            "size_bytes": file_path.stat().st_size,
            "size_human": _humanize_size(file_path.stat().st_size),
        }
        for file_path in sorted(backup_dir.glob("*.tar.gz"), reverse=True)
    ]


def export_record_from_job(job: AsyncJob) -> ExportRecord:
    result = job.result if isinstance(job.result, dict) else {}
    filename = result.get("filename") if isinstance(result.get("filename"), str) else None
    size_bytes = result.get("size_bytes") if _is_strict_int(result.get("size_bytes")) else None
    file_exists = export_file_path(job.user_id, job.id).exists() if filename else False
    return ExportRecord(
        job_id=job.id,
        status=job.status,
        filename=filename,
        size_bytes=size_bytes,
        created_at=job.created_at,
        updated_at=job.updated_at,
        error_message=public_job_error_message(job),
        download_ready=job.status == JobStatus.COMPLETED and file_exists,
    )


async def list_export_records(
    db: AsyncSession,
    user_id: uuid.UUID,
    limit: int = EXPORT_RETENTION_COUNT,
) -> list[ExportRecord]:
    result = await db.execute(
        select(AsyncJob)
        .where(AsyncJob.user_id == user_id, AsyncJob.job_type == JobType.EXPORT)
        .order_by(AsyncJob.created_at.desc())
        .limit(limit)
    )
    return [export_record_from_job(job) for job in result.scalars().all()]


def public_job_result(job: AsyncJob) -> dict | None:
    if not isinstance(job.result, dict):
        return None
    if job.job_type != JobType.EXPORT:
        return job.result
    file_exists = export_file_path(job.user_id, job.id).exists()
    result: dict[str, object] = {
        "download_ready": job.status == JobStatus.COMPLETED and file_exists,
    }
    filename = job.result.get("filename")
    size_bytes = job.result.get("size_bytes")
    if isinstance(filename, str):
        result["filename"] = filename
    if _is_strict_int(size_bytes):
        result["size_bytes"] = size_bytes
    return result


def public_job_error_message(job: AsyncJob) -> str | None:
    if not job.error_message:
        return None
    if job.job_type == JobType.EXPORT:
        return EXPORT_FAILURE_MESSAGE
    return job.error_message
