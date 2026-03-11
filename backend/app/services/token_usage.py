"""Token usage tracking service.

Handles:
- 16.1 Auto-record token usage in ledger after each LLM call
- 16.2 Daily aggregation from ledger to token_usage_daily
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.token_usage import TokenUsageDaily, TokenUsageLedger
from app.services.llm.base import UsageInfo


def _day_start(d: date) -> datetime:
    """Return midnight UTC for a given date."""
    return datetime.combine(d, datetime.min.time(), tzinfo=timezone.utc)


def _day_end_exclusive(d: date) -> datetime:
    """Return midnight UTC of the next day (exclusive upper bound)."""
    return _day_start(d + timedelta(days=1))


async def record_usage(
    db: AsyncSession,
    user_id: uuid.UUID,
    usage: UsageInfo,
    *,
    conversation_id: uuid.UUID | None = None,
) -> TokenUsageLedger:
    """Record a single LLM call's token usage into the ledger."""
    total = usage.total_tokens or (usage.prompt_tokens + usage.completion_tokens)
    entry = TokenUsageLedger(
        user_id=user_id,
        conversation_id=conversation_id,
        model_preset_id=usage.model_preset_id,
        provider=usage.provider,
        model=usage.model,
        task_type=usage.task_type or "unknown",
        prompt_tokens=usage.prompt_tokens,
        cache_write_prompt_tokens=usage.cache_write_prompt_tokens,
        cache_read_prompt_tokens=usage.cache_read_prompt_tokens,
        completion_tokens=usage.completion_tokens,
        total_tokens=total,
        estimated_cost=usage.estimated_cost,
        has_split_cache_tokens=True,
    )
    db.add(entry)
    await db.flush()
    return entry


async def get_usage_history(
    db: AsyncSession,
    user_id: uuid.UUID,
    *,
    from_date: date | None = None,
    to_date: date | None = None,
    task_type: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[TokenUsageLedger]:
    """Retrieve paginated token usage ledger entries."""
    q = select(TokenUsageLedger).where(
        TokenUsageLedger.user_id == user_id,
    ).order_by(TokenUsageLedger.created_at.desc())

    if from_date:
        q = q.where(TokenUsageLedger.created_at >= _day_start(from_date))
    if to_date:
        q = q.where(TokenUsageLedger.created_at < _day_end_exclusive(to_date))
    if task_type:
        q = q.where(TokenUsageLedger.task_type == task_type)

    q = q.offset(offset).limit(limit)
    result = await db.execute(q)
    return list(result.scalars().all())


async def get_usage_summary(
    db: AsyncSession,
    user_id: uuid.UUID,
    *,
    from_date: date | None = None,
    to_date: date | None = None,
) -> list[dict]:
    """Get aggregated usage summary grouped by date and task_type.

    Merges pre-aggregated daily rows with un-aggregated ledger entries
    to ensure recent data is never silently omitted.
    """
    # Collect dates covered by daily table
    daily_q = select(TokenUsageDaily).where(
        TokenUsageDaily.user_id == user_id,
    ).order_by(TokenUsageDaily.usage_date.desc())

    if from_date:
        daily_q = daily_q.where(TokenUsageDaily.usage_date >= from_date)
    if to_date:
        daily_q = daily_q.where(TokenUsageDaily.usage_date <= to_date)

    result = await db.execute(daily_q)
    daily_rows = list(result.scalars().all())

    # Build result from daily rows, track which dates are covered
    covered_dates: set[date] = set()
    rows_out: list[dict] = []
    for row in daily_rows:
        covered_dates.add(row.usage_date)
        rows_out.append({
            "date": str(row.usage_date),
            "task_type": row.task_type,
            "prompt_tokens": row.total_prompt_tokens,
            "cache_write_prompt_tokens": row.total_cache_write_prompt_tokens,
            "cache_read_prompt_tokens": row.total_cache_read_prompt_tokens,
            "completion_tokens": row.total_completion_tokens,
            "total_tokens": row.total_tokens,
            "estimated_cost": row.total_cost,
        })

    # Supplement with ledger aggregation for dates NOT in daily table
    ledger_rows = await _aggregate_from_ledger(db, user_id, from_date, to_date)
    for lr in ledger_rows:
        lr_date = date.fromisoformat(lr["date"]) if isinstance(lr["date"], str) else lr["date"]
        if lr_date not in covered_dates:
            rows_out.append(lr)

    # Sort by date descending
    rows_out.sort(key=lambda r: r["date"], reverse=True)
    return rows_out


async def _aggregate_from_ledger(
    db: AsyncSession,
    user_id: uuid.UUID,
    from_date: date | None,
    to_date: date | None,
) -> list[dict]:
    """Aggregate token usage directly from ledger."""
    date_col = func.date(TokenUsageLedger.created_at).label("usage_date")
    q = (
        select(
            date_col,
            TokenUsageLedger.task_type,
            func.sum(TokenUsageLedger.prompt_tokens).label("prompt_tokens"),
            func.sum(TokenUsageLedger.cache_write_prompt_tokens).label("cache_write_prompt_tokens"),
            func.sum(TokenUsageLedger.cache_read_prompt_tokens).label("cache_read_prompt_tokens"),
            func.sum(TokenUsageLedger.completion_tokens).label("completion_tokens"),
            func.sum(TokenUsageLedger.total_tokens).label("total_tokens"),
            func.sum(TokenUsageLedger.estimated_cost).label("estimated_cost"),
        )
        .where(TokenUsageLedger.user_id == user_id)
        .group_by(date_col, TokenUsageLedger.task_type)
        .order_by(date_col.desc())
    )

    if from_date:
        q = q.where(TokenUsageLedger.created_at >= _day_start(from_date))
    if to_date:
        q = q.where(TokenUsageLedger.created_at < _day_end_exclusive(to_date))

    result = await db.execute(q)
    return [
        {
            "date": str(row.usage_date),
            "task_type": row.task_type,
            "prompt_tokens": row.prompt_tokens or 0,
            "cache_write_prompt_tokens": row.cache_write_prompt_tokens or 0,
            "cache_read_prompt_tokens": row.cache_read_prompt_tokens or 0,
            "completion_tokens": row.completion_tokens or 0,
            "total_tokens": row.total_tokens or 0,
            "estimated_cost": float(row.estimated_cost or 0),
        }
        for row in result.all()
    ]


async def aggregate_daily(
    db: AsyncSession,
    target_date: date | None = None,
    *,
    user_id: uuid.UUID | None = None,
    commit: bool = True,
    replace_existing: bool = False,
) -> int:
    """Aggregate ledger entries into token_usage_daily for a given date.

    If target_date is None, aggregates yesterday's data.
    If user_id is provided, only aggregates that user's entries.
    Returns the number of daily rows upserted.
    """
    if target_date is None:
        target_date = date.today() - timedelta(days=1)

    start = _day_start(target_date)
    end = _day_end_exclusive(target_date)

    if replace_existing:
        delete_stmt = delete(TokenUsageDaily).where(
            TokenUsageDaily.usage_date == target_date,
        )
        if user_id is not None:
            delete_stmt = delete_stmt.where(TokenUsageDaily.user_id == user_id)
        await db.execute(delete_stmt)

    # Aggregate from ledger
    date_col = func.date(TokenUsageLedger.created_at).label("usage_date")
    q = (
        select(
            TokenUsageLedger.user_id,
            date_col,
            TokenUsageLedger.task_type,
            func.sum(TokenUsageLedger.prompt_tokens).label("prompt_tokens"),
            func.sum(TokenUsageLedger.cache_write_prompt_tokens).label("cache_write_prompt_tokens"),
            func.sum(TokenUsageLedger.cache_read_prompt_tokens).label("cache_read_prompt_tokens"),
            func.sum(TokenUsageLedger.completion_tokens).label("completion_tokens"),
            func.sum(TokenUsageLedger.total_tokens).label("total_tokens"),
            func.sum(TokenUsageLedger.estimated_cost).label("estimated_cost"),
        )
        .where(
            TokenUsageLedger.created_at >= start,
            TokenUsageLedger.created_at < end,
        )
        .group_by(TokenUsageLedger.user_id, date_col, TokenUsageLedger.task_type)
    )

    if user_id is not None:
        q = q.where(TokenUsageLedger.user_id == user_id)

    result = await db.execute(q)
    rows = result.all()
    count = 0

    for row in rows:
        # Check if daily entry already exists
        existing = await db.execute(
            select(TokenUsageDaily).where(
                TokenUsageDaily.user_id == row.user_id,
                TokenUsageDaily.usage_date == target_date,
                TokenUsageDaily.task_type == row.task_type,
            )
        )
        daily = existing.scalar_one_or_none()

        if daily:
            daily.total_prompt_tokens = row.prompt_tokens or 0
            daily.total_cache_write_prompt_tokens = row.cache_write_prompt_tokens or 0
            daily.total_cache_read_prompt_tokens = row.cache_read_prompt_tokens or 0
            daily.total_completion_tokens = row.completion_tokens or 0
            daily.total_tokens = row.total_tokens or 0
            daily.total_cost = float(row.estimated_cost or 0)
        else:
            db.add(TokenUsageDaily(
                user_id=row.user_id,
                usage_date=target_date,
                task_type=row.task_type,
                total_prompt_tokens=row.prompt_tokens or 0,
                total_cache_write_prompt_tokens=row.cache_write_prompt_tokens or 0,
                total_cache_read_prompt_tokens=row.cache_read_prompt_tokens or 0,
                total_completion_tokens=row.completion_tokens or 0,
                total_tokens=row.total_tokens or 0,
                total_cost=float(row.estimated_cost or 0),
            ))
        count += 1

    if commit:
        await db.commit()
    return count
