"""User backup service.

Handles automatic daily backup, 7-day rolling cleanup, manual restore,
and data export/import via tar.gz archives.

Backup structure:
  storage/backups/{user_id}/YYYY-MM-DD.tar.gz
    data.json          -- all user data as JSON
    uploads/           -- user's uploaded files
"""
from __future__ import annotations

import io
import json
import logging
import shutil
import tarfile
import uuid
from datetime import date, datetime
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db import async_session
from app.models.ai_character import AICharacter
from app.models.conversation import Conversation, Message, MessageMedia
from app.models.media import MediaAsset, StickerPack, Sticker
from app.models.memory import (
    MemoryWorldAnchor,
    MemoryMentalState,
    MemoryCharacter,
    MemoryTask,
    MemoryChatSummary,
    MemoryEvent,
)
from app.models.memory_config import MemoryVisibilityConfig, MemoryAuditLog
from app.models.prompt import PromptTemplate, PromptBlock
from app.models.provider import UserProviderCredential, UserModelProfile, ExternalDataSource
from app.models.social import AIDiaryEntry, AIMoment, AIMomentMedia, AIMomentInteraction
from app.models.token_usage import TokenUsageLedger, TokenUsageDaily, AsyncJob
from app.models.user import User
from app.models.user_profile import UserProfile
from app.models.vector import ChatMemoryVector
from app.taskiq_broker import broker

logger = logging.getLogger(__name__)
settings = get_settings()

BACKUP_RETENTION_DAYS = 7

# Tables to export, ordered by dependency (parents before children).
# Each entry: (model_class, filter_column, has_user_id)
# filter_column is the column to filter by user_id (directly or via parent).
_USER_TABLES = [
    AICharacter,
    Conversation,
    Message,
    MessageMedia,
    MediaAsset,
    StickerPack,
    Sticker,
    MemoryWorldAnchor,
    MemoryMentalState,
    MemoryCharacter,
    MemoryTask,
    MemoryChatSummary,
    MemoryEvent,
    MemoryVisibilityConfig,
    MemoryAuditLog,
    AIDiaryEntry,
    AIMoment,
    AIMomentMedia,
    AIMomentInteraction,
    PromptTemplate,
    PromptBlock,
    TokenUsageLedger,
    TokenUsageDaily,
    UserProviderCredential,
    UserModelProfile,
    ExternalDataSource,
]

# Tables with direct user_id column
_DIRECT_USER_ID_TABLES = {
    AICharacter, Conversation, MediaAsset, StickerPack,
    MemoryWorldAnchor, MemoryMentalState, MemoryCharacter,
    MemoryTask, MemoryChatSummary, MemoryEvent,
    MemoryVisibilityConfig, MemoryAuditLog,
    AIDiaryEntry, AIMoment, AIMomentInteraction,
    PromptTemplate, TokenUsageLedger, TokenUsageDaily,
    UserProviderCredential, UserModelProfile, ExternalDataSource,
}

# Tables that need join-based filtering
_INDIRECT_TABLES = {
    Message: ("conversation_id", Conversation, "id"),
    MessageMedia: ("message_id", Message, "id"),
    Sticker: ("pack_id", StickerPack, "id"),
    PromptBlock: ("template_id", PromptTemplate, "id"),
    AIMomentMedia: ("moment_id", AIMoment, "id"),
}


# Import order: (model_class, table_name) -- parents before children.
# Single source of truth for both restore and import operations.
_IMPORT_ORDER = [
    (AICharacter, "ai_characters"),
    (Conversation, "conversations"),
    (MediaAsset, "media_assets"),
    (StickerPack, "sticker_packs"),
    (PromptTemplate, "prompt_templates"),
    (AIMoment, "ai_moments"),
    (Message, "messages"),
    (MessageMedia, "message_media"),
    (Sticker, "stickers"),
    (PromptBlock, "prompt_blocks"),
    (AIMomentMedia, "ai_moment_media"),
    (AIMomentInteraction, "ai_moment_interactions"),
    (MemoryWorldAnchor, "memory_world_anchor"),
    (MemoryMentalState, "memory_mental_state"),
    (MemoryCharacter, "memory_characters"),
    (MemoryTask, "memory_tasks"),
    (MemoryChatSummary, "memory_chat_summaries"),
    (MemoryEvent, "memory_events"),
    (MemoryVisibilityConfig, "memory_visibility_config"),
    (MemoryAuditLog, "memory_audit_logs"),
    (AIDiaryEntry, "ai_diary_entries"),
    (TokenUsageLedger, "token_usage_ledger"),
    (TokenUsageDaily, "token_usage_daily"),
    (UserProviderCredential, "user_provider_credentials"),
    (UserModelProfile, "user_model_profiles"),
    (ExternalDataSource, "external_data_sources"),
]


def _backup_dir(user_id: uuid.UUID) -> Path:
    return Path(settings.STORAGE_PATH) / "backups" / str(user_id)


def _uploads_dir(user_id: uuid.UUID) -> Path:
    return Path(settings.STORAGE_PATH) / "uploads" / str(user_id)


def _serialize_value(v):
    """Convert a value to JSON-serializable form."""
    if isinstance(v, uuid.UUID):
        return str(v)
    if isinstance(v, (datetime,)):
        return v.isoformat()
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, bytes):
        return None  # skip binary (vectors)
    if isinstance(v, list) and v and isinstance(v[0], float):
        return None  # skip embedding vectors
    return v


def _row_to_dict(row) -> dict:
    """Convert a SQLAlchemy model instance to a dict."""
    d = {}
    for col in row.__table__.columns:
        val = getattr(row, col.key, None)
        d[col.key] = _serialize_value(val)
    return d


async def _export_user_data(db: AsyncSession, user_id: uuid.UUID) -> dict:
    """Export all user data as a JSON-serializable dict."""
    data = {}

    # Export user record itself
    user_result = await db.execute(select(User).where(User.id == user_id))
    user = user_result.scalar_one_or_none()
    if user:
        user_dict = _row_to_dict(user)
        user_dict.pop("password_hash", None)  # exclude sensitive data
        data["user"] = user_dict

    for model in _USER_TABLES:
        table_name = model.__tablename__

        if model in _DIRECT_USER_ID_TABLES:
            stmt = select(model).where(model.user_id == user_id)
        elif model in _INDIRECT_TABLES:
            fk_col_name, parent_model, parent_pk = _INDIRECT_TABLES[model]
            parent_ids = select(getattr(parent_model, parent_pk)).where(
                parent_model.user_id == user_id
            )
            stmt = select(model).where(
                getattr(model, fk_col_name).in_(parent_ids)
            )
        else:
            continue

        result = await db.execute(stmt)
        rows = list(result.scalars().all())
        data[table_name] = [_row_to_dict(r) for r in rows]

    # Handle ChatMemoryVector separately (has embedding column to skip)
    vec_result = await db.execute(
        select(ChatMemoryVector).where(ChatMemoryVector.user_id == user_id)
    )
    vec_rows = list(vec_result.scalars().all())
    vec_data = []
    for r in vec_rows:
        d = _row_to_dict(r)
        d.pop("embedding", None)  # skip vector data (will be re-embedded on restore)
        vec_data.append(d)
    data["chat_memory_vectors"] = vec_data

    return data


async def create_backup(db: AsyncSession, user_id: uuid.UUID, target_date: date) -> Path:
    """Create a tar.gz backup for the user.

    Returns the path to the created backup file.
    """
    backup_dir = _backup_dir(user_id)
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup_path = backup_dir / f"{target_date.isoformat()}.tar.gz"

    # Export user data
    user_data = await _export_user_data(db, user_id)
    json_bytes = json.dumps(user_data, ensure_ascii=False, indent=2).encode("utf-8")

    uploads_dir = _uploads_dir(user_id)

    with tarfile.open(str(backup_path), "w:gz") as tar:
        # Add data.json
        info = tarfile.TarInfo(name="data.json")
        info.size = len(json_bytes)
        tar.addfile(info, io.BytesIO(json_bytes))

        # Add uploaded files
        if uploads_dir.exists():
            for file_path in uploads_dir.rglob("*"):
                if file_path.is_file():
                    arcname = "uploads/" + str(file_path.relative_to(uploads_dir))
                    tar.add(str(file_path), arcname=arcname)

    logger.info("Backup created: %s (%.2f MB)", backup_path, backup_path.stat().st_size / 1024 / 1024)
    return backup_path


def cleanup_old_backups(user_id: uuid.UUID, keep: int = BACKUP_RETENTION_DAYS) -> int:
    """Delete backups older than `keep` days. Returns count of deleted files."""
    backup_dir = _backup_dir(user_id)
    if not backup_dir.exists():
        return 0

    files = sorted(backup_dir.glob("*.tar.gz"))
    if len(files) <= keep:
        return 0

    to_delete = files[:-keep]
    for f in to_delete:
        f.unlink()
        logger.info("Deleted old backup: %s", f)

    return len(to_delete)


def list_backups(user_id: uuid.UUID) -> list[dict]:
    """List available backups for a user."""
    backup_dir = _backup_dir(user_id)
    if not backup_dir.exists():
        return []

    result = []
    for f in sorted(backup_dir.glob("*.tar.gz"), reverse=True):
        stat = f.stat()
        size = stat.st_size
        # Extract date from filename
        date_str = f.stem  # e.g. "2026-02-09"
        if size > 1024 * 1024:
            size_human = f"{size / 1024 / 1024:.1f} MB"
        elif size > 1024:
            size_human = f"{size / 1024:.1f} KB"
        else:
            size_human = f"{size} B"

        result.append({
            "filename": f.name,
            "date": date_str,
            "size_bytes": size,
            "size_human": size_human,
        })

    return result


async def _delete_user_data(db: AsyncSession, user_id: uuid.UUID):
    """Delete all user data (except the user record itself) in correct FK order."""
    # Delete in reverse dependency order (children first)
    # Vector data
    await db.execute(delete(ChatMemoryVector).where(ChatMemoryVector.user_id == user_id))

    # Indirect children first
    # AIMomentMedia (via AIMoment)
    moment_ids = select(AIMoment.id).where(AIMoment.user_id == user_id)
    await db.execute(delete(AIMomentMedia).where(AIMomentMedia.moment_id.in_(moment_ids)))
    await db.execute(delete(AIMomentInteraction).where(AIMomentInteraction.moment_id.in_(moment_ids)))

    # MessageMedia (via Message via Conversation)
    conv_ids = select(Conversation.id).where(Conversation.user_id == user_id)
    msg_ids = select(Message.id).where(Message.conversation_id.in_(conv_ids))
    await db.execute(delete(MessageMedia).where(MessageMedia.message_id.in_(msg_ids)))

    # Messages
    await db.execute(delete(Message).where(Message.conversation_id.in_(conv_ids)))

    # PromptBlock (via PromptTemplate)
    tmpl_ids = select(PromptTemplate.id).where(PromptTemplate.user_id == user_id)
    await db.execute(delete(PromptBlock).where(PromptBlock.template_id.in_(tmpl_ids)))

    # Sticker (via StickerPack)
    pack_ids = select(StickerPack.id).where(StickerPack.user_id == user_id)
    await db.execute(delete(Sticker).where(Sticker.pack_id.in_(pack_ids)))

    # Direct user_id tables (children before parents)
    direct_delete_order = [
        AIMoment, AIDiaryEntry,
        MemoryAuditLog, MemoryVisibilityConfig,
        MemoryEvent, MemoryChatSummary, MemoryTask,
        MemoryCharacter, MemoryMentalState, MemoryWorldAnchor,
        TokenUsageLedger, TokenUsageDaily,
        StickerPack, MediaAsset,
        PromptTemplate,
        Conversation,
        UserProviderCredential, UserModelProfile, ExternalDataSource,
        AICharacter,
    ]
    for model in direct_delete_order:
        await db.execute(delete(model).where(model.user_id == user_id))

    # Delete async jobs for this user
    await db.execute(delete(AsyncJob).where(AsyncJob.user_id == user_id))

    await db.flush()


def _parse_value(col, val):
    """Convert JSON value back to Python type for a column."""
    if val is None:
        return None
    col_type = str(col.type)
    if "UUID" in col_type:
        return uuid.UUID(val)
    if "DATETIME" in col_type or "TIMESTAMP" in col_type:
        return datetime.fromisoformat(val)
    if col_type == "DATE":
        return date.fromisoformat(val)
    return val


async def _import_table_data(db: AsyncSession, model, rows: list[dict]):
    """Import rows into a table."""
    for row_dict in rows:
        obj = model()
        for col in model.__table__.columns:
            if col.key in row_dict:
                val = _parse_value(col, row_dict[col.key])
                setattr(obj, col.key, val)
        db.add(obj)
    await db.flush()


def _extract_upload_files(tar: tarfile.TarFile, uploads_dir: Path):
    """Extract upload files from a tar archive to the uploads directory."""
    members = [m for m in tar.getmembers() if m.name.replace("\\", "/").startswith("uploads/")]
    if not members:
        return

    parent_dir = uploads_dir.parent
    stage_dir = parent_dir / f".restore-stage-{uuid.uuid4().hex}"
    backup_dir = parent_dir / f".restore-backup-{uuid.uuid4().hex}"
    stage_root = stage_dir.resolve()
    stage_dir.mkdir(parents=True, exist_ok=True)

    def _member_target(member_name: str) -> Path:
        normalized = member_name.replace("\\", "/")
        rel_path = normalized[len("uploads/"):].lstrip("/")
        if not rel_path:
            raise ValueError("Invalid upload archive entry")
        target = (stage_root / rel_path).resolve()
        if not target.is_relative_to(stage_root):
            raise ValueError(f"Unsafe upload archive path: {member_name}")
        return target

    try:
        for member in members:
            if not member.isfile():
                continue
            target = _member_target(member.name)
            target.parent.mkdir(parents=True, exist_ok=True)
            f = tar.extractfile(member)
            if not f:
                continue
            try:
                target.write_bytes(f.read())
            finally:
                f.close()

        if uploads_dir.exists():
            uploads_dir.replace(backup_dir)
        stage_dir.replace(uploads_dir)
        if backup_dir.exists():
            shutil.rmtree(str(backup_dir))
    except Exception:
        if stage_dir.exists():
            shutil.rmtree(str(stage_dir), ignore_errors=True)
        if backup_dir.exists():
            if uploads_dir.exists():
                shutil.rmtree(str(uploads_dir), ignore_errors=True)
            backup_dir.replace(uploads_dir)
        raise


def _migrate_old_sticker_rows(rows: list[dict]) -> list[dict]:
    """Convert old sticker format (label/trigger_keywords/emotion_tags) to new tags format."""
    for row in rows:
        if "label" in row and "tags" not in row:
            parts = list(filter(None, [
                row.pop("label", None),
                row.pop("trigger_keywords", None),
                row.pop("emotion_tags", None),
            ]))
            row["tags"] = ", ".join(parts) or ""
        # Remove old keys even if tags already exists
        for old_key in ("label", "trigger_keywords", "emotion_tags"):
            row.pop(old_key, None)
    return rows


async def _wipe_and_import(
    db: AsyncSession,
    user_id: uuid.UUID,
    backup_data: dict,
    tar_opener,
):
    """Shared logic: delete existing data, import from backup, restore files.

    Args:
        tar_opener: callable that returns a context manager yielding a TarFile
                    (used to re-open the archive for file extraction).
    """
    await _delete_user_data(db, user_id)

    profile_result = await db.execute(
        select(UserProfile.id).where(
            UserProfile.user_id == user_id,
            UserProfile.is_default == True,  # noqa: E712
        )
    )
    default_profile_id = profile_result.scalar_one_or_none()
    if default_profile_id is None:
        fallback_result = await db.execute(
            select(UserProfile.id)
            .where(UserProfile.user_id == user_id)
            .order_by(UserProfile.created_at.asc())
            .limit(1)
        )
        default_profile_id = fallback_result.scalar_one_or_none()
    if default_profile_id is None:
        raise ValueError("At least one user profile is required to restore backup")

    for model, table_name in _IMPORT_ORDER:
        rows = backup_data.get(table_name, [])
        if rows:
            if model is Sticker:
                rows = _migrate_old_sticker_rows(rows)
            if model is AICharacter:
                for row in rows:
                    # Compat: old backups have user_profile_id on characters, just discard it
                    row.pop("user_profile_id", None)
                    row.pop("diary_profile_id", None)
            if model is Conversation:
                for row in rows:
                    # Compat: old backups may lack user_profile_id on conversations.
                    row["user_profile_id"] = row.get("user_profile_id") or str(default_profile_id)
            await _import_table_data(db, model, rows)

    uploads_dir = _uploads_dir(user_id)
    with tar_opener() as tar:
        _extract_upload_files(tar, uploads_dir)


async def restore_from_backup(
    db: AsyncSession, user_id: uuid.UUID, filename: str
) -> dict:
    """Restore user data from a backup file.

    1. Set user status to 'restoring'
    2. Delete all existing user data
    3. Import data from backup
    4. Restore uploaded files
    5. Set user status back to 'active'
    """
    backup_path = _backup_dir(user_id) / filename
    if not backup_path.exists():
        return {"status": "error", "error": "Backup file not found"}

    # Set user to restoring state
    user_result = await db.execute(select(User).where(User.id == user_id))
    user = user_result.scalar_one_or_none()
    if not user:
        return {"status": "error", "error": "User not found"}

    user.status = "restoring"
    await db.commit()

    try:
        # Extract data.json from backup
        with tarfile.open(str(backup_path), "r:gz") as tar:
            data_file = tar.extractfile("data.json")
            if not data_file:
                raise ValueError("Backup missing data.json")
            try:
                backup_data = json.loads(data_file.read().decode("utf-8"))
            finally:
                data_file.close()

        def tar_opener():
            return tarfile.open(str(backup_path), "r:gz")

        await _wipe_and_import(db, user_id, backup_data, tar_opener)

        # Restore user status
        user.status = "active"
        await db.commit()

        return {"status": "ok", "message": "Restore completed successfully"}

    except Exception as e:
        logger.error("Restore failed for user %s: %s", user_id, e)
        await db.rollback()
        # Try to restore user status
        try:
            user.status = "active"
            await db.commit()
        except Exception:
            pass
        return {"status": "error", "error": str(e)}


# ── TaskIQ Tasks ─────────────────────────────────────────────────────


@broker.task
async def backup_user_task(user_id: str, target_date: str) -> dict:
    """Create a backup for a specific user."""
    uid = uuid.UUID(user_id)
    d = date.fromisoformat(target_date)

    async with async_session() as db:
        try:
            path = await create_backup(db, uid, d)
            cleaned = cleanup_old_backups(uid)
            return {
                "status": "ok",
                "path": str(path),
                "size_bytes": path.stat().st_size,
                "old_backups_cleaned": cleaned,
            }
        except Exception as e:
            logger.error("Backup failed for user %s: %s", user_id, e)
            return {"status": "error", "error": str(e)}


@broker.task
async def backup_cron_task() -> dict:
    """Daily cron: create backups for all active users."""
    results = []
    async with async_session() as db:
        stmt = select(User).where(User.status == "active")
        user_result = await db.execute(stmt)
        users = list(user_result.scalars().all())

    today = date.today()
    for user in users:
        try:
            async with async_session() as db:
                path = await create_backup(db, user.id, today)
                cleaned = cleanup_old_backups(user.id)
                results.append({
                    "user_id": str(user.id),
                    "status": "ok",
                    "size_bytes": path.stat().st_size,
                    "old_backups_cleaned": cleaned,
                })
        except Exception as e:
            logger.error("Backup cron failed for user %s: %s", user.id, e)
            results.append({
                "user_id": str(user.id),
                "status": "error",
                "error": str(e),
            })

    return {"total": len(results), "results": results}


@broker.task
async def restore_user_task(user_id: str, filename: str) -> dict:
    """Restore a user's data from a backup file."""
    uid = uuid.UUID(user_id)
    async with async_session() as db:
        return await restore_from_backup(db, uid, filename)


@broker.task
async def export_user_task(user_id: str, job_id: str) -> dict:
    """Export user data as a downloadable tar.gz.

    Stores the export in storage/exports/{user_id}/{job_id}.tar.gz
    and updates the AsyncJob record with the result.
    """
    uid = uuid.UUID(user_id)
    jid = uuid.UUID(job_id)

    async with async_session() as db:
        # Update job status
        job_result = await db.execute(select(AsyncJob).where(AsyncJob.id == jid))
        job = job_result.scalar_one_or_none()
        if job:
            job.status = "running"
            job.attempts += 1
            await db.commit()

        try:
            export_dir = Path(settings.STORAGE_PATH) / "exports" / str(uid)
            export_dir.mkdir(parents=True, exist_ok=True)
            export_path = export_dir / f"{jid}.tar.gz"

            user_data = await _export_user_data(db, uid)
            json_bytes = json.dumps(user_data, ensure_ascii=False, indent=2).encode("utf-8")

            uploads_dir = _uploads_dir(uid)

            with tarfile.open(str(export_path), "w:gz") as tar:
                info = tarfile.TarInfo(name="data.json")
                info.size = len(json_bytes)
                tar.addfile(info, io.BytesIO(json_bytes))

                if uploads_dir.exists():
                    for file_path in uploads_dir.rglob("*"):
                        if file_path.is_file():
                            arcname = "uploads/" + str(file_path.relative_to(uploads_dir))
                            tar.add(str(file_path), arcname=arcname)

            size = export_path.stat().st_size

            if job:
                job.status = "completed"
                job.result = {
                    "path": str(export_path),
                    "size_bytes": size,
                    "filename": f"{jid}.tar.gz",
                }
                await db.commit()

            return {"status": "ok", "path": str(export_path), "size_bytes": size}

        except Exception as e:
            logger.error("Export failed for user %s: %s", uid, e)
            if job:
                job.status = "failed"
                job.error_message = str(e)[:500]
                await db.commit()
            return {"status": "error", "error": str(e)}


async def import_user_data(
    db: AsyncSession, user_id: uuid.UUID, archive_path: str, mode: str = "replace"
) -> dict:
    """Import user data from an archive file on disk.

    Args:
        archive_path: path to the uploaded .tar.gz file on disk
        mode: "replace" = delete existing + import
    """
    try:
        with tarfile.open(archive_path, "r:gz") as tar:
            data_file = tar.extractfile("data.json")
            if not data_file:
                return {"status": "error", "error": "Archive missing data.json"}
            try:
                import_data = json.loads(data_file.read().decode("utf-8"))
            finally:
                data_file.close()

        if mode == "replace":
            user_result = await db.execute(select(User).where(User.id == user_id))
            user = user_result.scalar_one()
            user.status = "restoring"
            await db.commit()

            try:
                def tar_opener():
                    return tarfile.open(archive_path, "r:gz")

                await _wipe_and_import(db, user_id, import_data, tar_opener)

                user.status = "active"
                await db.commit()
                return {"status": "ok", "message": "Import (replace) completed"}

            except Exception:
                await db.rollback()
                user.status = "active"
                await db.commit()
                raise

        else:
            return {"status": "error", "error": f"Unsupported import mode: {mode}"}

    except Exception as e:
        logger.error("Import failed for user %s: %s", user_id, e)
        return {"status": "error", "error": str(e)}
