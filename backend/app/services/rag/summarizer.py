"""Chat summary generation service.

Generates compressed summaries of conversation turns and stores them
in MemoryChatSummary with turn range metadata for time-indexed retrieval.
"""
from __future__ import annotations

import logging
import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation import ChatMessage
from app.models.memory import MemoryChatSummary
from app.services.token_usage_runtime import safe_record_usage

logger = logging.getLogger(__name__)

# Generate a summary every N turns
SUMMARY_INTERVAL_TURNS = 10


async def generate_summary_if_due(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    conversation_id: uuid.UUID,
    message_ids: list[str],
    *,
    summary_interval: int | None = None,
) -> dict | None:
    """Check if enough turns have passed since the last summary,
    and generate a new one if due.

    Args:
        summary_interval: Override SUMMARY_INTERVAL_TURNS. When None, uses the default.

    Returns summary metadata dict on success, None if not due or failed.
    """
    interval = summary_interval if summary_interval is not None else SUMMARY_INTERVAL_TURNS
    # Find the latest summary for this conversation to get the last summarized turn
    last_summary_result = await db.execute(
        select(MemoryChatSummary)
        .where(
            MemoryChatSummary.user_id == user_id,
            MemoryChatSummary.character_id == character_id,
            MemoryChatSummary.conversation_id == conversation_id,
            MemoryChatSummary.turn_end.isnot(None),
        )
        .order_by(MemoryChatSummary.turn_end.desc())
        .limit(1)
    )
    last_summary = last_summary_result.scalar_one_or_none()
    last_turn = last_summary.turn_end if last_summary else 0

    # Count messages since the last summarized turn
    msg_count_result = await db.execute(
        select(func.count(ChatMessage.id))
        .where(
            ChatMessage.conversation_id == conversation_id,
            ChatMessage.is_deleted == False,  # noqa: E712
        )
    )
    total_messages = msg_count_result.scalar() or 0

    # Approximate turns (user+assistant = 2 messages per turn)
    current_turn = total_messages // 2
    unsummarized_turns = current_turn - last_turn

    if unsummarized_turns < interval:
        return None

    # Load messages for the unsummarized range
    turn_start = last_turn + 1
    turn_end = current_turn
    # Load messages: skip first (last_turn*2) messages, take up to (unsummarized_turns*2)
    stmt = (
        select(ChatMessage)
        .where(
            ChatMessage.conversation_id == conversation_id,
            ChatMessage.is_deleted == False,  # noqa: E712
        )
        .order_by(ChatMessage.created_at)
        .offset(last_turn * 2)
        .limit(unsummarized_turns * 2)
    )
    result = await db.execute(stmt)
    messages = list(result.scalars().all())

    if not messages:
        return None

    # Build conversation text for summarization
    conv_text = "\n".join(
        f"{m.role}: {m.content}"
        for m in messages
        if m.content
    )

    if not conv_text.strip():
        return None

    # Call LLM to generate summary
    try:
        summary_text = await _generate_summary_text(db, user_id, conv_text)
    except Exception as e:
        logger.warning("Summary generation failed (non-fatal): %s", e)
        return None

    if not summary_text:
        return None

    # Store the summary with turn range metadata
    first_msg_id = messages[0].id if messages else None
    last_msg_id = messages[-1].id if messages else None

    record = MemoryChatSummary(
        user_id=user_id,
        character_id=character_id,
        summary=summary_text,
        conversation_id=conversation_id,
        message_id_start=first_msg_id,
        message_id_end=last_msg_id,
        turn_start=turn_start,
        turn_end=turn_end,
    )
    db.add(record)
    await db.commit()

    logger.info(
        "Generated summary for conversation %s, turns %d-%d",
        conversation_id, turn_start, turn_end,
    )
    return {
        "conversation_id": str(conversation_id),
        "turn_start": turn_start,
        "turn_end": turn_end,
        "summary_length": len(summary_text),
    }


async def _generate_summary_text(
    db: AsyncSession,
    user_id: uuid.UUID,
    conversation_text: str,
) -> str | None:
    """Call LLM to generate a concise summary of conversation text."""
    from app.services.llm.gateway import ModelPolicy
    from app.services.llm.base import LLMMessage

    try:
        adapter = await ModelPolicy.resolve(db, user_id, "memory_query")
    except Exception:
        try:
            adapter = await ModelPolicy.resolve(db, user_id, "main_chat")
        except Exception:
            return None

    prompt = f"""\
请将以下对话压缩为简洁的摘要，保留关键事实、决定和情感变化。
摘要应该：
1. 用第三人称叙述
2. 保留重要的人名、地名、日期
3. 保留情感基调和关系变化
4. 控制在 200 字以内

对话内容：
{conversation_text[:3000]}"""

    messages = [LLMMessage(role="user", content=prompt)]
    response = await adapter.generate(messages, temperature=0.3, max_tokens=300)
    await safe_record_usage(
        db,
        user_id,
        response.usage,
        task_type="memory_query",
    )
    return response.content.strip() if response.content else None
