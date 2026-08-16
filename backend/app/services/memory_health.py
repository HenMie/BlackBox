import uuid

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.constants import JobStatus, MemoryRebuildMode
from app.models.memory_config import MemoryAuditLog
from app.models.token_usage import AsyncJob
from app.services.memory import stage_audit_log

MEMORY_HEALTH_AGGREGATE_TABLES = (
    "world_anchor",
    "mental_state",
    "chat_summaries",
)
MEMORY_HEALTH_STALE_SOURCE = "message_delete_stale"
MEMORY_HEALTH_REBUILD_CLEAR_SOURCE = "rebuild_clear"
_MEMORY_HEALTH_RELEVANT_SOURCES = {
    MEMORY_HEALTH_STALE_SOURCE,
    MEMORY_HEALTH_REBUILD_CLEAR_SOURCE,
}
_MEMORY_HEALTH_CLEAR_MODES = {
    MemoryRebuildMode.TABLE_FILL,
    MemoryRebuildMode.ALL,
}
_MEMORY_REBUILD_JOB_TYPE = "memory_rebuild"


def _rebuild_clears_table_health(mode: str | None, result: dict | None) -> bool:
    if (
        not isinstance(result, dict)
        or result.get("status") == "cancelled"
        or result.get("cancelled") is True
    ):
        return False
    if mode == MemoryRebuildMode.TABLE_FILL:
        return result.get("status") == "ok"
    if mode == MemoryRebuildMode.ALL:
        table_fill = result.get("table_fill")
        return (
            isinstance(table_fill, dict)
            and table_fill.get("status") == "ok"
            and not table_fill.get("cancelled")
        )
    return False


async def mark_memory_health_stale(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    message_ids: list[uuid.UUID],
) -> list[str]:
    if not message_ids:
        return []

    source_message_ids = [str(message_id) for message_id in message_ids]
    for table_name in MEMORY_HEALTH_AGGREGATE_TABLES:
        stage_audit_log(
            db,
            user_id,
            character_id,
            table_name,
            character_id,
            source=MEMORY_HEALTH_STALE_SOURCE,
            change_patch={
                "status": "stale",
                "reason": "message_deleted",
                "message_count": len(source_message_ids),
            },
            source_message_ids=source_message_ids,
        )
    await db.commit()

    return list(MEMORY_HEALTH_AGGREGATE_TABLES)


async def get_memory_health_summary(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
) -> dict:
    latest_events = await _load_latest_memory_health_events(
        db,
        user_id,
        character_id,
    )
    if await _emit_rebuild_clear_events_if_needed(
        db,
        user_id,
        character_id,
        latest_events,
    ):
        latest_events = await _load_latest_memory_health_events(
            db,
            user_id,
            character_id,
        )

    tables = []
    stale_tables: list[str] = []
    for table_name in MEMORY_HEALTH_AGGREGATE_TABLES:
        event = latest_events.get(table_name)
        if not event:
            continue
        status = (
            "stale"
            if event.source == MEMORY_HEALTH_STALE_SOURCE
            else "healthy"
        )
        if status == "stale":
            stale_tables.append(table_name)
        tables.append(
            {
                "table_name": table_name,
                "status": status,
                "reason": (event.change_patch or {}).get("reason"),
                "updated_at": event.created_at,
                "source": event.source,
            }
        )

    return {
        "character_id": character_id,
        "is_stale": bool(stale_tables),
        "stale_tables": stale_tables,
        "tables": tables,
    }


async def _load_latest_memory_health_events(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
) -> dict[str, MemoryAuditLog]:
    stmt = (
        select(MemoryAuditLog)
        .where(
            MemoryAuditLog.user_id == user_id,
            MemoryAuditLog.character_id == character_id,
            MemoryAuditLog.table_name.in_(MEMORY_HEALTH_AGGREGATE_TABLES),
            MemoryAuditLog.source.in_(_MEMORY_HEALTH_RELEVANT_SOURCES),
        )
        .order_by(MemoryAuditLog.created_at.desc(), MemoryAuditLog.id.desc())
    )
    result = await db.execute(stmt)
    latest: dict[str, MemoryAuditLog] = {}
    for log in result.scalars().all():
        if log.table_name not in latest:
            latest[log.table_name] = log
    return latest


async def _emit_rebuild_clear_events_if_needed(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    latest_events: dict[str, MemoryAuditLog],
) -> bool:
    stale_tables = [
        table_name
        for table_name, log in latest_events.items()
        if log.source == MEMORY_HEALTH_STALE_SOURCE
    ]
    if not stale_tables:
        return False

    rebuild_stmt = (
        select(AsyncJob)
        .where(
            AsyncJob.user_id == user_id,
            AsyncJob.job_type == _MEMORY_REBUILD_JOB_TYPE,
            AsyncJob.status == JobStatus.COMPLETED,
            text("payload->>'character_id' = :cid").bindparams(
                cid=str(character_id),
            ),
        )
        .order_by(AsyncJob.updated_at.desc(), AsyncJob.created_at.desc())
        .limit(1)
    )
    rebuild_job = (await db.execute(rebuild_stmt)).scalar_one_or_none()
    if not rebuild_job:
        return False

    mode = (rebuild_job.payload or {}).get("mode")
    if mode not in _MEMORY_HEALTH_CLEAR_MODES:
        return False
    if not _rebuild_clears_table_health(mode, rebuild_job.result):
        return False

    cleared_any = False
    for table_name in stale_tables:
        stale_log = latest_events[table_name]
        if (
            rebuild_job.updated_at is None
            or stale_log.created_at > rebuild_job.updated_at
        ):
            continue
        stage_audit_log(
            db,
            user_id,
            character_id,
            table_name,
            character_id,
            source=MEMORY_HEALTH_REBUILD_CLEAR_SOURCE,
            change_patch={
                "status": "healthy",
                "reason": "rebuild_completed",
                "job_id": str(rebuild_job.id),
                "mode": mode,
            },
        )
        cleared_any = True

    if cleared_any:
        await db.commit()
    return cleared_any
