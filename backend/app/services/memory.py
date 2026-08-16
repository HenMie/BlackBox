import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import delete, func, or_, select, update, text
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
USER_CREATE_AUDIT_SOURCE = "user_manual_create"
USER_DELETE_AUDIT_SOURCE = "user_manual_delete"

# Single-row tables: only one record per (user_id, character_id)
SINGLE_ROW_TABLES = {"world_anchor", "mental_state"}

TABLE_TYPED_FIELDS = {
    "world_anchor": ["recent_life_track"],
    "mental_state": [],
    "characters": ["name", "relationship", "description", "recent_dynamics"],
    "tasks": ["title", "status"],
    "chat_summaries": ["summary", "source_date", "conversation_id",
                       "message_id_start", "message_id_end", "turn_start", "turn_end"],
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

# Tables that support vector embedding for semantic search
VECTORIZED_TABLES = {"characters", "events", "tasks"}

# Fields used to build embedding text for each vectorized table
_EMBED_TEXT_BUILDERS: dict[str, callable] = {
    "characters": lambda r: " ".join(filter(None, [
        getattr(r, "name", None),
        getattr(r, "relationship", None),
        getattr(r, "description", None),
        getattr(r, "recent_dynamics", None),
    ])),
    "events": lambda r: " ".join(filter(None, [
        getattr(r, "title", None),
        getattr(r, "description", None),
        str(getattr(r, "event_date", None) or ""),
    ])),
    "tasks": lambda r: " ".join(filter(None, [
        getattr(r, "title", None),
        getattr(r, "status", None),
    ])),
}


async def _embed_record_text(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    table_name: str,
    record,
) -> list[float] | None:
    """Generate embedding vector for a structured memory record."""
    builder = _EMBED_TEXT_BUILDERS.get(table_name)
    if not builder:
        return None

    text = builder(record).strip()
    if not text:
        return None

    try:
        from app.services.rag.embedding import embed_text
        return await embed_text(db, user_id, character_id, text)
    except Exception as e:
        logger.warning("Auto-embed failed for %s (non-fatal): %s", table_name, e)
        return None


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
    limit: int | None = None,
    offset: int = 0,
):
    base = select(model_cls).where(
        model_cls.user_id == user_id, model_cls.character_id == character_id
    )
    if model_cls is MemoryGeneric:
        if not table_name:
            logger.warning("list_records called for MemoryGeneric without table_name, returning empty")
            return [] if limit is None else ([], 0)
        base = base.where(MemoryGeneric.table_name == table_name)

    # Unpaginated path (backward-compatible)
    if limit is None:
        stmt = base.order_by(model_cls.created_at)
        result = await db.execute(stmt)
        return result.scalars().all()

    # Count total
    count_stmt = select(func.count()).select_from(base.subquery())
    total = (await db.execute(count_stmt)).scalar() or 0

    # Fetch page
    stmt = base.order_by(model_cls.created_at).offset(offset).limit(limit)
    result = await db.execute(stmt)
    return result.scalars().all(), total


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
    source_message_ids: list[str] | None = None,
    *,
    audit_source: str | None = None,
    audit_change_patch: dict | None = None,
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
            old_content = existing.content
            existing.content = content
            if typed_fields:
                allowed = TABLE_TYPED_FIELDS.get(table_name, [])
                for key, value in typed_fields.items():
                    if key in allowed:
                        setattr(existing, key, _coerce_typed_value(key, value, table_name))
            existing.version += 1
            stage_audit_log(
                db,
                user_id,
                character_id,
                table_name,
                existing.id,
                source=audit_source or "user_manual",
                change_patch={
                    **(audit_change_patch or {}),
                    "old": old_content,
                    "new": content,
                },
                source_message_ids=source_message_ids,
            )
            await db.commit()
            await db.refresh(existing)
            return existing

    if model_cls is MemoryGeneric:
        record = MemoryGeneric(
            id=uuid.uuid4(),
            user_id=user_id,
            character_id=character_id,
            table_name=table_name,
            content=content,
            source_message_ids=source_message_ids,
        )
    else:
        record = model_cls(
            id=uuid.uuid4(),
            user_id=user_id,
            character_id=character_id,
            content=content,
        )
        # Set source_message_ids if the model supports it (multi-row tables)
        if source_message_ids and hasattr(model_cls, 'source_message_ids'):
            record.source_message_ids = source_message_ids
        if typed_fields:
            allowed = TABLE_TYPED_FIELDS.get(table_name, [])
            for key, value in typed_fields.items():
                if key in allowed:
                    setattr(record, key, _coerce_typed_value(key, value, table_name))

    db.add(record)
    # Auto-embed for vectorized multi-row tables
    if table_name in VECTORIZED_TABLES and hasattr(record, 'embedding'):
        vec = await _embed_record_text(db, user_id, character_id, table_name, record)
        if vec is not None:
            record.embedding = vec
    stage_audit_log(
        db,
        user_id,
        character_id,
        table_name,
        record.id,
        source=audit_source or USER_CREATE_AUDIT_SOURCE,
        change_patch={
            **(audit_change_patch or {}),
            "new": content,
        },
        source_message_ids=source_message_ids,
    )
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
    *,
    audit_source: str = "user_manual",
    source_message_ids: list[str] | None = None,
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
    # Re-embed if this is a vectorized table
    if table_name in VECTORIZED_TABLES and hasattr(record, 'embedding'):
        vec = await _embed_record_text(db, record.user_id, record.character_id, table_name, record)
        if vec is not None:
            record.embedding = vec
    stage_audit_log(
        db,
        user_id,
        record.character_id,
        table_name,
        record_id,
        source=audit_source,
        change_patch={"old": old_content, "new": content},
        source_message_ids=source_message_ids,
    )
    await db.commit()
    await db.refresh(record)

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
        stage_audit_log(
            db,
            user_id,
            character_id,
            table_name,
            record_id,
            source="ai_auto_discarded",
            change_patch={"attempted": content, "expected_version": expected_version},
        )
        await db.commit()
        return False, None

    stage_audit_log(
        db,
        user_id,
        character_id,
        table_name,
        record_id,
        source="ai_auto",
        change_patch={"new": content, "version": expected_version + 1},
    )

    record = await get_record(db, model_cls, record_id, user_id)
    # Re-embed after successful CAS update
    if record and table_name in VECTORIZED_TABLES and hasattr(record, 'embedding'):
        vec = await _embed_record_text(db, user_id, character_id, table_name, record)
        if vec is not None:
            record.embedding = vec
    await db.commit()
    if record:
        await db.refresh(record)
    return True, record


async def delete_record(
    db: AsyncSession,
    model_cls,
    record_id: uuid.UUID,
    user_id: uuid.UUID,
    table_name: str,
    *,
    audit_source: str = USER_DELETE_AUDIT_SOURCE,
    audit_change_patch: dict | None = None,
    source_message_ids: list[str] | None = None,
):
    record = await get_record(db, model_cls, record_id, user_id)
    if not record:
        return False
    stage_audit_log(
        db,
        user_id,
        record.character_id,
        table_name,
        record_id,
        source=audit_source,
        change_patch={
            **(audit_change_patch or {}),
            "old": record.content,
        },
        source_message_ids=source_message_ids,
    )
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
    source_message_ids: list[str] | None = None,
):
    stage_audit_log(
        db,
        user_id,
        character_id,
        table_name,
        record_id,
        source,
        change_patch,
        source_message_ids,
    )
    await db.commit()


def stage_audit_log(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    table_name: str,
    record_id: uuid.UUID,
    source: str,
    change_patch: dict,
    source_message_ids: list[str] | None = None,
):
    """Add an audit event to the caller's current transaction."""
    log = MemoryAuditLog(
        user_id=user_id,
        character_id=character_id,
        table_name=table_name,
        record_id=record_id,
        source=source,
        change_patch=change_patch,
        source_message_ids=source_message_ids,
    )
    db.add(log)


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
    stmt = stmt.order_by(
        MemoryAuditLog.created_at.desc(),
        MemoryAuditLog.id.desc(),
    ).limit(limit).offset(offset)
    result = await db.execute(stmt)
    return result.scalars().all()


async def clear_character_vectors(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
) -> int:
    """Delete all ChatMemoryVector rows for a character, clear structured table
    embeddings, and reset embedding lock."""
    result = await db.execute(
        delete(ChatMemoryVector).where(
            ChatMemoryVector.user_id == user_id,
            ChatMemoryVector.character_id == character_id,
        )
    )
    deleted_count = result.rowcount

    # Clear embeddings on structured multi-row tables (M5 fix)
    for model_cls in [MemoryCharacter, MemoryEvent, MemoryTask]:
        await db.execute(
            update(model_cls)
            .where(
                model_cls.user_id == user_id,
                model_cls.character_id == character_id,
                model_cls.embedding.isnot(None),
            )
            .values(embedding=None)
        )

    # Reset embedding lock on the character
    await db.execute(
        update(AICharacter)
        .where(AICharacter.id == character_id, AICharacter.user_id == user_id)
        .values(embedding_model=None, embedding_dim=4096)
    )

    stage_audit_log(
        db,
        user_id,
        character_id,
        "chat_memory_vectors",
        character_id,
        source="user_vector_clear",
        change_patch={"deleted_count": deleted_count},
    )
    await db.commit()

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
        .order_by(ChatMemoryVector.created_at.desc(), ChatMemoryVector.id.desc())
        .limit(limit)
        .offset(offset)
    )
    result = await db.execute(stmt)
    return result.scalars().all()


async def list_character_vectors_page(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    *,
    limit: int,
    offset: int,
    source_type: str | None = None,
    keyword: str | None = None,
    order: str = "desc",
) -> tuple[list, int]:
    """List chat memory vectors for a character with filters and total count."""
    base = select(ChatMemoryVector).where(
        ChatMemoryVector.user_id == user_id,
        ChatMemoryVector.character_id == character_id,
    )
    if source_type:
        base = base.where(ChatMemoryVector.source_type == source_type)

    normalized_keyword = (keyword or "").strip()
    if normalized_keyword:
        pattern = f"%{normalized_keyword}%"
        base = base.where(ChatMemoryVector.content.ilike(pattern))

    count_stmt = select(func.count()).select_from(base.subquery())
    total = (await db.execute(count_stmt)).scalar() or 0

    order_by = (
        (ChatMemoryVector.created_at.asc(), ChatMemoryVector.id.asc())
        if order == "asc"
        else (ChatMemoryVector.created_at.desc(), ChatMemoryVector.id.desc())
    )
    stmt = base.order_by(*order_by).limit(limit).offset(offset)
    result = await db.execute(stmt)
    return list(result.scalars().all()), total


async def delete_all_character_memory(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    table_names: list[str] | None = None,
) -> int:
    """Delete all memory table records for a character.

    If *table_names* is provided, only those tables are cleared.
    Handles both builtin tables and custom tables (MemoryGeneric).
    Returns total number of deleted records.
    """
    total = 0

    # Builtin tables
    for name, model_cls in BUILTIN_TABLE_MAP.items():
        if table_names and name not in table_names:
            continue
        result = await db.execute(
            delete(model_cls).where(
                model_cls.user_id == user_id,
                model_cls.character_id == character_id,
            )
        )
        total += result.rowcount

    # Custom tables (MemoryGeneric)
    if table_names:
        custom_names = [n for n in table_names if n not in BUILTIN_TABLE_NAMES]
        if custom_names:
            result = await db.execute(
                delete(MemoryGeneric).where(
                    MemoryGeneric.user_id == user_id,
                    MemoryGeneric.character_id == character_id,
                    MemoryGeneric.table_name.in_(custom_names),
                )
            )
            total += result.rowcount
    else:
        # Clear all custom tables for this character
        result = await db.execute(
            delete(MemoryGeneric).where(
                MemoryGeneric.user_id == user_id,
                MemoryGeneric.character_id == character_id,
            )
        )
        total += result.rowcount

    await db.commit()
    logger.info(
        "Cleared %d memory records for character %s (tables=%s)",
        total, character_id, table_names or "all",
    )
    return total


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


# ---------------------------------------------------------------------------
# Memory cleanup on message deletion
# ---------------------------------------------------------------------------

# Multi-row table models that support source_message_ids tracking
_MULTI_ROW_MODELS = [
    MemoryCharacter,
    MemoryTask,
    MemoryChatSummary,
    MemoryEvent,
    MemoryGeneric,
]


async def delete_vectors_by_message_ids(
    db: AsyncSession,
    user_id: uuid.UUID,
    message_ids: list[uuid.UUID],
) -> int:
    """Delete all ChatMemoryVector records whose source_message_ids overlap
    with the given message IDs.  Uses the JSONB ``?|`` operator for
    efficient GIN-indexed lookup.

    Returns the number of deleted vectors.
    """
    if not message_ids:
        return 0
    id_strings = [str(mid) for mid in message_ids]
    result = await db.execute(
        delete(ChatMemoryVector).where(
            ChatMemoryVector.user_id == user_id,
            ChatMemoryVector.source_message_ids.isnot(None),
            text("source_message_ids ?| :ids").bindparams(
                ids=id_strings,
            ),
        )
    )
    await db.commit()
    return result.rowcount


async def cleanup_table_memory_by_message_ids(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    message_ids: list[uuid.UUID],
) -> dict:
    """Clean up table memory records affected by deleted messages.

    For each multi-row memory model:
    - Records whose *all* source_message_ids are in the deleted set -> delete
    - Records with *some* overlap -> remove the deleted IDs from source_message_ids

    Returns summary dict with counts per table.
    """
    if not message_ids:
        return {}

    deleted_id_set = {str(mid) for mid in message_ids}
    id_strings = list(deleted_id_set)
    summary: dict[str, dict] = {}

    for model_cls in _MULTI_ROW_MODELS:
        table_name = model_cls.__tablename__
        deleted_count = 0
        updated_count = 0

        # Build query: find records with source_message_ids overlapping deleted IDs
        stmt = (
            select(model_cls)
            .where(
                model_cls.user_id == user_id,
                model_cls.character_id == character_id,
                model_cls.source_message_ids.isnot(None),
                text("source_message_ids ?| :ids").bindparams(ids=id_strings),
            )
        )
        result = await db.execute(stmt)
        records = list(result.scalars().all())

        for record in records:
            current_ids = record.source_message_ids or []
            remaining = [mid for mid in current_ids if mid not in deleted_id_set]

            if not remaining:
                # All source messages deleted -> delete the record
                await db.delete(record)
                deleted_count += 1
            else:
                # Some source messages remain -> update source_message_ids
                record.source_message_ids = remaining
                updated_count += 1

        if deleted_count > 0 or updated_count > 0:
            await db.commit()
            summary[table_name] = {
                "deleted": deleted_count,
                "updated": updated_count,
            }

    return summary
