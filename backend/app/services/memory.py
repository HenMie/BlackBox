import uuid

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.memory import (
    MemoryWorldAnchor,
    MemoryMentalState,
    MemoryCharacter,
    MemoryTask,
    MemoryChatSummary,
    MemoryEvent,
)
from app.models.memory_config import MemoryAuditLog

MEMORY_TABLE_MAP = {
    "world_anchor": MemoryWorldAnchor,
    "mental_state": MemoryMentalState,
    "characters": MemoryCharacter,
    "tasks": MemoryTask,
    "chat_summaries": MemoryChatSummary,
    "events": MemoryEvent,
}

VALID_TABLE_NAMES = set(MEMORY_TABLE_MAP.keys())

# Single-row tables: only one record per (user_id, character_id)
SINGLE_ROW_TABLES = {"world_anchor", "mental_state"}


def get_model_class(table_name: str):
    cls = MEMORY_TABLE_MAP.get(table_name)
    if not cls:
        return None
    return cls


async def list_records(
    db: AsyncSession, model_cls, user_id: uuid.UUID, character_id: uuid.UUID
):
    result = await db.execute(
        select(model_cls)
        .where(model_cls.user_id == user_id, model_cls.character_id == character_id)
        .order_by(model_cls.created_at)
    )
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
):
    # Single-row tables: upsert (update if exists, create if not)
    if table_name in SINGLE_ROW_TABLES:
        result = await db.execute(
            select(model_cls).where(
                model_cls.user_id == user_id,
                model_cls.character_id == character_id,
            )
        )
        existing = result.scalar_one_or_none()
        if existing:
            existing.content = content
            existing.version += 1
            await db.commit()
            await db.refresh(existing)
            return existing

    record = model_cls(
        user_id=user_id,
        character_id=character_id,
        content=content,
    )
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
):
    """用户手动编辑：直接写入, version+1"""
    record = await get_record(db, model_cls, record_id, user_id)
    if not record:
        return None

    old_content = record.content
    record.content = content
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
