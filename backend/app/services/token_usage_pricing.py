from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.provider import ModelPreset
from app.models.token_usage import TokenUsageLedger
from app.services.llm.pricing import calculate_estimated_cost
from app.services.token_usage import aggregate_daily


def _estimate_ledger_cost(entry: TokenUsageLedger, preset: ModelPreset) -> float:
    return calculate_estimated_cost(
        prompt_tokens=entry.prompt_tokens or 0,
        cache_write_prompt_tokens=entry.cache_write_prompt_tokens or 0,
        cache_read_prompt_tokens=entry.cache_read_prompt_tokens or 0,
        completion_tokens=entry.completion_tokens or 0,
        input_price_per_million=preset.input_price_per_million,
        cache_write_input_price_per_million=preset.cache_write_input_price_per_million,
        cache_read_input_price_per_million=preset.cache_read_input_price_per_million,
        output_price_per_million=preset.output_price_per_million,
    )


async def _rebuild_daily_rows(
    db: AsyncSession,
    affected_days: set[tuple[uuid.UUID, date]],
) -> None:
    for user_id, usage_date in affected_days:
        await aggregate_daily(
            db,
            target_date=usage_date,
            user_id=user_id,
            commit=False,
            replace_existing=True,
        )


async def reprice_model_preset_usage(
    db: AsyncSession,
    preset: ModelPreset,
) -> None:
    affected_days: set[tuple[uuid.UUID, date]] = set()

    linked_result = await db.execute(
        select(TokenUsageLedger).where(
            TokenUsageLedger.model_preset_id == preset.id,
        )
    )
    for entry in linked_result.scalars().all():
        entry.estimated_cost = _estimate_ledger_cost(entry, preset)
        affected_days.add((entry.user_id, entry.created_at.date()))

    await _rebuild_daily_rows(db, affected_days)
