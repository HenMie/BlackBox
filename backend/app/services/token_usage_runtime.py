from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from dataclasses import replace
from typing import Iterable

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.llm.base import LLMAdapter, LLMRuntimePricing, UsageInfo
from app.services.llm.pricing import calculate_estimated_cost
from app.services.token_estimation import PromptTokenCountService
from app.services.token_usage import record_usage

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class RuntimeUsageResult:
    usage: UsageInfo
    mode: str
    source: str
    reason: str | None = None


def _resolve_runtime_pricing(adapter: LLMAdapter) -> LLMRuntimePricing:
    pricing = getattr(adapter, "pricing", None)
    return pricing if isinstance(pricing, LLMRuntimePricing) else LLMRuntimePricing()


class RuntimeUsageService:
    @staticmethod
    def merge_usage_infos(
        usages: Iterable[UsageInfo],
        *,
        task_type: str,
    ) -> UsageInfo | None:
        usage_list = list(usages)
        if not usage_list:
            return None
        first = usage_list[0]
        return UsageInfo(
            provider=first.provider,
            model=first.model,
            task_type=task_type,
            model_preset_id=first.model_preset_id,
            prompt_tokens=sum(item.prompt_tokens for item in usage_list),
            cache_write_prompt_tokens=sum(item.cache_write_prompt_tokens for item in usage_list),
            cache_read_prompt_tokens=sum(item.cache_read_prompt_tokens for item in usage_list),
            completion_tokens=sum(item.completion_tokens for item in usage_list),
            total_tokens=sum(item.total_tokens for item in usage_list),
            estimated_cost=sum(item.estimated_cost for item in usage_list),
        )

    @staticmethod
    def finalize_stream_usage(
        adapter: LLMAdapter,
        usage: UsageInfo | None,
        *,
        content: str,
        task_type: str,
    ) -> RuntimeUsageResult:
        if usage is not None:
            return RuntimeUsageResult(
                usage=replace(usage, task_type=task_type),
                mode="exact_provider",
                source="provider_usage",
            )

        token_count = PromptTokenCountService.count_text(
            content,
            provider=adapter.provider,
            model=adapter.model,
            base_url=adapter.base_url,
        )
        pricing = _resolve_runtime_pricing(adapter)
        estimated_cost = calculate_estimated_cost(
            prompt_tokens=0,
            cache_write_prompt_tokens=0,
            cache_read_prompt_tokens=0,
            completion_tokens=token_count.count,
            input_price_per_million=0.0,
            cache_write_input_price_per_million=0.0,
            cache_read_input_price_per_million=0.0,
            output_price_per_million=pricing.output_price_per_million,
        )
        estimated_usage = UsageInfo(
            provider=adapter.provider,
            model=adapter.model,
            task_type=task_type,
            model_preset_id=pricing.model_preset_id,
            cache_write_prompt_tokens=0,
            cache_read_prompt_tokens=0,
            completion_tokens=token_count.count,
            total_tokens=token_count.count,
            estimated_cost=estimated_cost,
        )
        logger.warning(
            "Stream provider %s/%s returned no usage; recording estimated completion "
            "tokens=%s",
            adapter.provider,
            adapter.model,
            estimated_usage.completion_tokens,
        )
        return RuntimeUsageResult(
            usage=estimated_usage,
            mode="estimated_fallback",
            source=token_count.source,
            reason="stream_missing_usage",
        )

    @staticmethod
    async def safe_record_usage(
        db: AsyncSession,
        user_id: uuid.UUID,
        usage: UsageInfo | None,
        *,
        task_type: str,
        conversation_id: uuid.UUID | None = None,
    ) -> None:
        if usage is None:
            return
        try:
            tracked_usage = replace(usage, task_type=task_type)
            await record_usage(
                db,
                user_id,
                tracked_usage,
                conversation_id=conversation_id,
            )
            await db.commit()
        except Exception as exc:
            await db.rollback()
            logger.warning(
                "Token usage recording failed for %s: %s",
                task_type,
                exc,
            )


def merge_usage_infos(
    usages: Iterable[UsageInfo],
    *,
    task_type: str,
) -> UsageInfo | None:
    return RuntimeUsageService.merge_usage_infos(usages, task_type=task_type)


async def safe_record_usage(
    db: AsyncSession,
    user_id: uuid.UUID,
    usage: UsageInfo | None,
    *,
    task_type: str,
    conversation_id: uuid.UUID | None = None,
) -> None:
    await RuntimeUsageService.safe_record_usage(
        db,
        user_id,
        usage,
        task_type=task_type,
        conversation_id=conversation_id,
    )
