from __future__ import annotations

import logging
import uuid
from dataclasses import replace
from typing import Iterable

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.llm.base import UsageInfo
from app.services.token_usage import record_usage

logger = logging.getLogger(__name__)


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
