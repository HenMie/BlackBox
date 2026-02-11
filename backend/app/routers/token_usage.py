from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import get_current_user
from app.models.user import User
from app.schemas.token_usage import AggregateResult, TokenUsageEntry, TokenUsageSummary
from app.services.token_usage import aggregate_daily, get_usage_history, get_usage_summary

router = APIRouter(prefix="/api/v1/usage/tokens", tags=["token-usage"])


@router.get("/history", response_model=list[TokenUsageEntry])
async def token_history(
    from_date: date | None = Query(None),
    to_date: date | None = Query(None),
    task_type: str | None = Query(None),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get paginated token usage ledger entries for the current user."""
    entries = await get_usage_history(
        db, user.id, from_date=from_date, to_date=to_date, task_type=task_type, limit=limit, offset=offset,
    )
    return entries


@router.get("/summary", response_model=list[TokenUsageSummary])
async def token_summary(
    from_date: date | None = Query(None),
    to_date: date | None = Query(None),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get aggregated daily token usage summary."""
    return await get_usage_summary(db, user.id, from_date=from_date, to_date=to_date)


@router.post("/aggregate", response_model=AggregateResult)
async def trigger_aggregate(
    target_date: date | None = Query(None),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Manually trigger daily aggregation for the current user."""
    count = await aggregate_daily(db, target_date=target_date, user_id=user.id)
    return AggregateResult(rows_aggregated=count)
