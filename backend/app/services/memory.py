import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import delete, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.memory import (
    MemoryWorldAnchor,
    MemoryMentalState,
    MemoryCharacter,
    MemoryTask,
    MemoryChatSummary,
    MemoryEvent,
    MemoryGeneric,
)
from app.models.memory_config import MemoryAuditLog
from app.models.vector import ChatMemoryVector
from app.models.ai_character import AICharacter

logger = logging.getLogger(__name__)

BUILTIN_TABLE_MAP = {
    "world_anchor": MemoryWorldAnchor,
    "mental_state": MemoryMentalState,
    "characters": MemoryCharacter,
    "tasks": MemoryTask,
    "chat_summaries": MemoryChatSummary,
    "events": MemoryEvent,
}

BUILTIN_TABLE_NAMES = set(BUILTIN_TABLE_MAP.keys())

# Backward-compatible alias used by code that doesn't pass a scheme.
VALID_TABLE_NAMES = BUILTIN_TABLE_NAMES

# Single-row tables: only one record per (user_id, character_id)
SINGLE_ROW_TABLES = {"world_anchor", "mental_state"}

TABLE_TYPED_FIELDS = {
    "world_anchor": ["recent_life_track"],
    "mental_state": [],
    "characters": ["name", "relationship", "description", "recent_dynamics"],
    "tasks": ["title", "status"],
    "chat_summaries": ["summary", "source_date"],
    "events": ["title", "event_date", "description"],
}

# Typed fields that require datetime coercion from strings
_DATETIME_TYPED_FIELDS: set[tuple[str, str]] = {
    ("events", "event_date"),
    ("chat_summaries", "source_date"),
}


def _coerce_typed_value(key: str, value, table_name: str):
    """Coerce string values to proper Python types for typed DB columns."""
    if value is None:
        return value
    if (table_name, key) in _DATETIME_TYPED_FIELDS and isinstance(value, str):
        try:
            dt = datetime.fromisoformat(value)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt
        except (ValueError, TypeError):
            return None
    return value


SEARCH_FIELDS = {
    "characters": ["name", "description"],
    "tasks": ["title"],
    "chat_summaries": ["summary"],
    "events": ["title", "description"],
}


def get_valid_table_names(table_scheme_tables: dict | None = None) -> set[str]:
    """Return all valid table names: builtin + custom scheme tables."""
    names = set(BUILTIN_TABLE_NAMES)
    if table_scheme_tables:
        names.update(table_scheme_tables.keys())
    return names


def get_model_class(table_name: str):
    """Return builtin ORM class, or MemoryGeneric for custom tables."""
    return BUILTIN_TABLE_MAP.get(table_name, MemoryGeneric)


def is_builtin_table(table_name: str) -> bool:
    return table_name in BUILTIN_TABLE_MAP


async def list_records(
    db: AsyncSession, model_cls, user_id: uuid.UUID, character_id: uuid.UUID,
    table_name: str | None = None,
):
    stmt = (
        select(model_cls)
        .where(model_cls.user_id == user_id, model_cls.character_id == character_id)
    )
    if model_cls is MemoryGeneric:
        if not table_name:
            logger.warning("list_records called for MemoryGeneric without table_name, returning empty")
            return []
        stmt = stmt.where(MemoryGeneric.table_name == table_name)
    stmt = stmt.order_by(model_cls.created_at)
    result = await db.execute(stmt)
    return result.scalars().all()


async def get_record(
    db: AsyncSession, model_cls, record_id: uuid.UUID, user_id: uuid.UUID
):
    result = await db.execute(
        select(model_cls).where(
            model_cls.id == record_id, model_cls.user_id == user_id
        )
    )
    return result.scalar_one_or_none()


async def create_record(
    db: AsyncSession,
    model_cls,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    content: dict,
    table_name: str,
    typed_fields: dict | None = None,
):
    # For MemoryGeneric, handle single_row via table_name lookup
    is_single_row = table_name in SINGLE_ROW_TABLES
    if model_cls is MemoryGeneric:
        # Custom tables: check single_row from caller context is not applicable
        # (single_row only applies to builtin tables)
        is_single_row = False

    # Single-row tables: upsert (update if exists, create if not)
    if is_single_row:
        result = await db.execute(
            select(model_cls).where(
                model_cls.user_id == user_id,
                model_cls.character_id == character_id,
            )
        )
        existing = result.scalar_one_or_none()
        if existing:
            existing.content = content
            if typed_fields:
                allowed = TABLE_TYPED_FIELDS.get(table_name, [])
                for key, value in typed_fields.items():
                    if key in allowed:
                        setattr(existing, key, _coerce_typed_value(key, value, table_name))
            existing.version += 1
            await db.commit()
            await db.refresh(existing)
            return existing

    if model_cls is MemoryGeneric:
        record = MemoryGeneric(
            user_id=user_id,
            character_id=character_id,
            table_name=table_name,
            content=content,
        )
    else:
        record = model_cls(
            user_id=user_id,
            character_id=character_id,
            content=content,
        )
        if typed_fields:
            allowed = TABLE_TYPED_FIELDS.get(table_name, [])
            for key, value in typed_fields.items():
                if key in allowed:
                    setattr(record, key, _coerce_typed_value(key, value, table_name))

    db.add(record)
    await db.commit()
    await db.refresh(record)
    return record


async def user_update_record(
    db: AsyncSession,
    model_cls,
    record_id: uuid.UUID,
    user_id: uuid.UUID,
    content: dict,
    table_name: str,
    typed_fields: dict | None = None,
):
    """用户手动编辑：直接写入, version+1"""
    record = await get_record(db, model_cls, record_id, user_id)
    if not record:
        return None

    old_content = record.content
    record.content = content
    if typed_fields:
        allowed = TABLE_TYPED_FIELDS.get(table_name, [])
        for key, value in typed_fields.items():
            if key in allowed:
                setattr(record, key, _coerce_typed_value(key, value, table_name))
    record.version += 1
    await db.commit()
    await db.refresh(record)

    await _write_audit_log(
        db, user_id, record.character_id, table_name, record_id,
        source="user_manual",
        change_patch={"old": old_content, "new": content},
    )

    return record


async def ai_cas_update_record(
    db: AsyncSession,
    model_cls,
    record_id: uuid.UUID,
    user_id: uuid.UUID,
    content: dict,
    expected_version: int,
    table_name: str,
) -> tuple[bool, object | None]:
    """AI CAS 写入：检查版本匹配，失败则丢弃"""
    # Fetch record first to get authoritative character_id for audit
    record = await get_record(db, model_cls, record_id, user_id)
    if not record:
        return False, None
    character_id = record.character_id

    stmt = (
        update(model_cls)
        .where(
            model_cls.id == record_id,
            model_cls.user_id == user_id,
            model_cls.version == expected_version,
        )
        .values(content=content, version=expected_version + 1)
        .returning(model_cls.id)
    )
    result = await db.execute(stmt)
    row = result.first()

    if row is None:
        # CAS 失败：版本不匹配
        await _write_audit_log(
            db, user_id, character_id, table_name, record_id,
            source="ai_auto_discarded",
            change_patch={"attempted": content, "expected_version": expected_version},
        )
        await db.commit()
        return False, None

    await db.commit()

    await _write_audit_log(
        db, user_id, character_id, table_name, record_id,
        source="ai_auto",
        change_patch={"new": content, "version": expected_version + 1},
    )

    record = await get_record(db, model_cls, record_id, user_id)
    return True, record


async def delete_record(
    db: AsyncSession, model_cls, record_id: uuid.UUID, user_id: uuid.UUID
):
    record = await get_record(db, model_cls, record_id, user_id)
    if not record:
        return False
    await db.delete(record)
    await db.commit()
    return True


async def _write_audit_log(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    table_name: str,
    record_id: uuid.UUID,
    source: str,
    change_patch: dict,
):
    log = MemoryAuditLog(
        user_id=user_id,
        character_id=character_id,
        table_name=table_name,
        record_id=record_id,
        source=source,
        change_patch=change_patch,
    )
    db.add(log)
    await db.commit()


async def list_audit_logs(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    table_name: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list:
    stmt = select(MemoryAuditLog).where(
        MemoryAuditLog.user_id == user_id,
        MemoryAuditLog.character_id == character_id,
    )
    if table_name:
        stmt = stmt.where(MemoryAuditLog.table_name == table_name)
    stmt = stmt.order_by(MemoryAuditLog.created_at.desc()).limit(limit).offset(offset)
    result = await db.execute(stmt)
    return result.scalars().all()


async def clear_character_vectors(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
) -> int:
    """Delete all ChatMemoryVector rows for a character and reset embedding lock."""
    result = await db.execute(
        delete(ChatMemoryVector).where(
            ChatMemoryVector.user_id == user_id,
            ChatMemoryVector.character_id == character_id,
        )
    )
    deleted_count = result.rowcount

    # Reset embedding lock on the character
    await db.execute(
        update(AICharacter)
        .where(AICharacter.id == character_id, AICharacter.user_id == user_id)
        .values(embedding_model=None, embedding_dim=4096)
    )

    await db.commit()

    await _write_audit_log(
        db, user_id, character_id, "chat_memory_vectors", character_id,
        source="user_vector_clear",
        change_patch={"deleted_count": deleted_count},
    )

    return deleted_count


async def list_character_vectors(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    limit: int = 50,
    offset: int = 0,
) -> list:
    """List chat memory vectors for a character (excluding embedding data)."""
    stmt = (
        select(ChatMemoryVector)
        .where(
            ChatMemoryVector.user_id == user_id,
            ChatMemoryVector.character_id == character_id,
        )
        .order_by(ChatMemoryVector.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    result = await db.execute(stmt)
    return result.scalars().all()


async def search_records(
    db: AsyncSession,
    model_cls,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    keyword: str,
    table_name: str,
):
    # Builtin tables: search typed fields
    fields = SEARCH_FIELDS.get(table_name, [])
    if fields:
        pattern = f"%{keyword}%"
        conditions = [getattr(model_cls, f).ilike(pattern) for f in fields]
        stmt = (
            select(model_cls)
            .where(model_cls.user_id == user_id, model_cls.character_id == character_id)
            .where(or_(*conditions))
            .order_by(model_cls.created_at)
        )
        result = await db.execute(stmt)
        return result.scalars().all()

    # Custom tables (MemoryGeneric): search JSONB content as text
    if model_cls is MemoryGeneric:
        from sqlalchemy import cast, String
        pattern = f"%{keyword}%"
        stmt = (
            select(model_cls)
            .where(
                model_cls.user_id == user_id,
                model_cls.character_id == character_id,
                MemoryGeneric.table_name == table_name,
                cast(MemoryGeneric.content, String).ilike(pattern),
            )
            .order_by(model_cls.created_at)
        )
        result = await db.execute(stmt)
        return result.scalars().all()

    return []
