import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db import async_session
from app.models.error_log import ErrorLog
from app.services.rust_candidate_write import rust_candidate_write_enabled
from app.taskiq_broker import broker

logger = logging.getLogger(__name__)


async def report_error(
    db: AsyncSession,
    *,
    level: str,
    source: str,
    message: str,
    stack_trace: str | None = None,
    request_id: str | None = None,
    path: str | None = None,
    method: str | None = None,
    status_code: int | None = None,
    user_id=None,
    ip_address: str | None = None,
    user_agent: str | None = None,
    context: dict | None = None,
) -> ErrorLog:
    entry = ErrorLog(
        level=level,
        source=source,
        message=message[:2000],
        stack_trace=stack_trace[:10000] if stack_trace else None,
        request_id=request_id,
        path=path[:500] if path else None,
        method=method,
        status_code=status_code,
        user_id=user_id,
        ip_address=ip_address,
        user_agent=user_agent[:500] if user_agent else None,
        context=context,
    )
    db.add(entry)
    await db.commit()
    await db.refresh(entry)
    return entry


async def list_error_logs(
    db: AsyncSession,
    *,
    page: int = 1,
    per_page: int = 20,
    level: str | None = None,
    source: str | None = None,
    path: str | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
) -> tuple[list[ErrorLog], int]:
    q = select(ErrorLog)
    count_q = select(func.count(ErrorLog.id))

    if level:
        q = q.where(ErrorLog.level == level)
        count_q = count_q.where(ErrorLog.level == level)
    if source:
        q = q.where(ErrorLog.source == source)
        count_q = count_q.where(ErrorLog.source == source)
    if path:
        q = q.where(ErrorLog.path.ilike(f"%{path}%"))
        count_q = count_q.where(ErrorLog.path.ilike(f"%{path}%"))
    if start_date:
        q = q.where(ErrorLog.created_at >= start_date)
        count_q = count_q.where(ErrorLog.created_at >= start_date)
    if end_date:
        q = q.where(ErrorLog.created_at <= end_date)
        count_q = count_q.where(ErrorLog.created_at <= end_date)

    total = (await db.execute(count_q)).scalar() or 0
    items = (
        await db.execute(
            q.order_by(ErrorLog.created_at.desc())
            .offset((page - 1) * per_page)
            .limit(per_page)
        )
    ).scalars().all()
    return list(items), total


async def get_error_log(db: AsyncSession, error_id) -> ErrorLog | None:
    result = await db.execute(select(ErrorLog).where(ErrorLog.id == error_id))
    return result.scalar_one_or_none()


async def delete_error_logs(
    db: AsyncSession,
    *,
    before_date: datetime | None = None,
    ids: list | None = None,
) -> int:
    if ids:
        stmt = delete(ErrorLog).where(ErrorLog.id.in_(ids))
    elif before_date:
        stmt = delete(ErrorLog).where(ErrorLog.created_at < before_date)
    else:
        return 0
    result = await db.execute(stmt)
    await db.commit()
    return result.rowcount


async def get_error_stats(db: AsyncSession) -> dict:
    total = (await db.execute(select(func.count(ErrorLog.id)))).scalar() or 0

    level_counts_rows = (
        await db.execute(
            select(ErrorLog.level, func.count(ErrorLog.id))
            .group_by(ErrorLog.level)
        )
    ).all()
    by_level = {row[0]: row[1] for row in level_counts_rows}

    cutoff = datetime.now(timezone.utc) - timedelta(hours=24)
    last_24h = (
        await db.execute(
            select(func.count(ErrorLog.id)).where(ErrorLog.created_at >= cutoff)
        )
    ).scalar() or 0

    return {"total": total, "by_level": by_level, "last_24h": last_24h}


async def cleanup_old_error_logs(
    db: AsyncSession, *, retention_days: int = 30
) -> int:
    cutoff = datetime.now(timezone.utc) - timedelta(days=retention_days)
    result = await db.execute(
        delete(ErrorLog).where(ErrorLog.created_at < cutoff)
    )
    await db.commit()
    return result.rowcount


@broker.task
async def cleanup_error_logs_task(retention_days: int = 30):
    if rust_candidate_write_enabled():
        return {
            "status": "skipped",
            "reason": "rust_candidate_write_enabled",
            "deleted_count": 0,
        }

    settings = get_settings()
    if not settings.PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED:
        return {
            "status": "skipped",
            "reason": "python_error_log_cleanup_worker_disabled",
            "deleted_count": 0,
        }

    async with async_session() as db:
        deleted_count = await cleanup_old_error_logs(db, retention_days=retention_days)
        logger.info("Cleanup: deleted %d error logs older than %d days", deleted_count, retention_days)
        return deleted_count
