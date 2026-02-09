"""Token usage tracking service.

Handles:
- 16.1 Auto-record token usage in ledger after each LLM call
- 16.2 Daily aggregation from ledger to token_usage_daily
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.token_usage import TokenUsageDaily, TokenUsageLedger
from app.services.llm.base import UsageInfo


async def record_usage(
    db: AsyncSession,
    user_id: uuid.UUID,
    usage: UsageInfo,
    *,
    conversation_id: uuid.UUID | None = None,
) -> TokenUsageLedger:
    """Record a single LLM call's token usage into the ledger."""
    entry = TokenUsageLedger(
        user_id=user_id,
        conversation_id=conversation_id,
        provider=usage.provider,
        model=usage.model,
        task_type=usage.task_type or "unknown",
        prompt_tokens=usage.prompt_tokens,
        completion_tokens=usage.completion_tokens,
        total_tokens=usage.total_tokens,
        estimated_cost=usage.estimated_cost,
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
    limit: int = 100,
    offset: int = 0,
) -> list[TokenUsageLedger]:
    """Retrieve paginated token usage ledger entries."""
    q = select(TokenUsageLedger).where(
        TokenUsageLedger.user_id == user_id,
    ).order_by(TokenUsageLedger.created_at.desc())

    if from_date:
        q = q.where(TokenUsageLedger.created_at >= datetime.combine(from_date, datetime.min.time(), tzinfo=timezone.utc))
    if to_date:
        next_day = datetime.combine(to_date, datetime.min.time(), tzinfo=timezone.utc).replace(
            hour=23, minute=59, second=59,
        )
        q = q.where(TokenUsageLedger.created_at <= next_day)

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

    Returns daily summaries. Tries token_usage_daily first (pre-aggregated),
    falls back to ledger aggregation for recent/un-aggregated data.
    """
    q = select(TokenUsageDaily).where(
        TokenUsageDaily.user_id == user_id,
    ).order_by(TokenUsageDaily.usage_date.desc())

    if from_date:
        q = q.where(TokenUsageDaily.usage_date >= from_date)
    if to_date:
        q = q.where(TokenUsageDaily.usage_date <= to_date)

    result = await db.execute(q)
    daily_rows = list(result.scalars().all())

    if daily_rows:
        return [
            {
                "date": str(row.usage_date),
                "task_type": row.task_type,
                "prompt_tokens": row.total_prompt_tokens,
                "completion_tokens": row.total_completion_tokens,
                "total_tokens": row.total_tokens,
                "estimated_cost": row.total_cost,
            }
            for row in daily_rows
        ]

    # Fallback: aggregate from ledger directly
    return await _aggregate_from_ledger(db, user_id, from_date, to_date)


async def _aggregate_from_ledger(
    db: AsyncSession,
    user_id: uuid.UUID,
    from_date: date | None,
    to_date: date | None,
) -> list[dict]:
    """Aggregate token usage directly from ledger (when daily table is empty)."""
    date_col = func.date(TokenUsageLedger.created_at).label("usage_date")
    q = (
        select(
            date_col,
            TokenUsageLedger.task_type,
            func.sum(TokenUsageLedger.prompt_tokens).label("prompt_tokens"),
            func.sum(TokenUsageLedger.completion_tokens).label("completion_tokens"),
            func.sum(TokenUsageLedger.total_tokens).label("total_tokens"),
            func.sum(TokenUsageLedger.estimated_cost).label("estimated_cost"),
        )
        .where(TokenUsageLedger.user_id == user_id)
        .group_by(date_col, TokenUsageLedger.task_type)
        .order_by(date_col.desc())
    )

    if from_date:
        q = q.where(TokenUsageLedger.created_at >= datetime.combine(from_date, datetime.min.time(), tzinfo=timezone.utc))
    if to_date:
        next_day = datetime.combine(to_date, datetime.min.time(), tzinfo=timezone.utc).replace(
            hour=23, minute=59, second=59,
        )
        q = q.where(TokenUsageLedger.created_at <= next_day)

    result = await db.execute(q)
    return [
        {
            "date": str(row.usage_date),
            "task_type": row.task_type,
            "prompt_tokens": row.prompt_tokens or 0,
            "completion_tokens": row.completion_tokens or 0,
            "total_tokens": row.total_tokens or 0,
            "estimated_cost": float(row.estimated_cost or 0),
        }
        for row in result.all()
    ]


async def aggregate_daily(
    db: AsyncSession,
    target_date: date | None = None,
) -> int:
    """Aggregate ledger entries into token_usage_daily for a given date.

    If target_date is None, aggregates yesterday's data.
    Returns the number of daily rows upserted.
    """
    if target_date is None:
        target_date = date.today()

    start = datetime.combine(target_date, datetime.min.time(), tzinfo=timezone.utc)
    end = start.replace(hour=23, minute=59, second=59)

    # Aggregate from ledger
    date_col = func.date(TokenUsageLedger.created_at).label("usage_date")
    q = (
        select(
            TokenUsageLedger.user_id,
            date_col,
            TokenUsageLedger.task_type,
            func.sum(TokenUsageLedger.prompt_tokens).label("prompt_tokens"),
            func.sum(TokenUsageLedger.completion_tokens).label("completion_tokens"),
            func.sum(TokenUsageLedger.total_tokens).label("total_tokens"),
            func.sum(TokenUsageLedger.estimated_cost).label("estimated_cost"),
        )
        .where(
            TokenUsageLedger.created_at >= start,
            TokenUsageLedger.created_at <= end,
        )
        .group_by(TokenUsageLedger.user_id, date_col, TokenUsageLedger.task_type)
    )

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
            daily.total_completion_tokens = row.completion_tokens or 0
            daily.total_tokens = row.total_tokens or 0
            daily.total_cost = float(row.estimated_cost or 0)
        else:
            db.add(TokenUsageDaily(
                user_id=row.user_id,
                usage_date=target_date,
                task_type=row.task_type,
                total_prompt_tokens=row.prompt_tokens or 0,
                total_completion_tokens=row.completion_tokens or 0,
                total_tokens=row.total_tokens or 0,
                total_cost=float(row.estimated_cost or 0),
            ))
        count += 1

    await db.commit()
    return count
