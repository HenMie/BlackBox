from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.memory import MemoryCharacter, MemoryWorldAnchor
from app.services.llm.base import LLMMessage
from app.services.llm.gateway import ModelPolicy
from app.services.memory import ai_cas_update_record, get_model_class
from app.services.rust_candidate_write import (
    generate_candidate_text,
    rust_candidate_write_enabled,
)
from app.services.token_usage_runtime import safe_record_usage


async def _summarize(
    db: AsyncSession,
    user_id: uuid.UUID,
    text: str,
    max_chars: int,
) -> str:
    """Use the main_chat LLM to compress text within a character limit."""
    prompt = (
        f"请将以下内容压缩到{max_chars}字以内，保留关键信息，直接输出压缩结果：\n\n{text}"
    )
    if rust_candidate_write_enabled():
        response = await generate_candidate_text(
            user_id=user_id,
            task_type="main_chat",
            prompt=prompt,
            max_tokens=max_chars,
            temperature=0.3,
        )
        return str(response["content"])[:max_chars]

    adapter = await ModelPolicy.resolve(db, user_id, "main_chat")
    resp = await adapter.generate(
        [LLMMessage(role="user", content=prompt)],
        temperature=0.3,
        max_tokens=max_chars,
    )
    await safe_record_usage(
        db,
        user_id,
        resp.usage,
        task_type="main_chat",
    )
    return resp.content[:max_chars]


async def compress_world_anchor(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    *,
    max_life_track_chars: int = 500,
) -> bool:
    """Compress recent_life_track on MemoryWorldAnchor if it exceeds the limit.

    Returns True if compression was performed.
    """
    result = await db.execute(
        select(MemoryWorldAnchor).where(
            MemoryWorldAnchor.user_id == user_id,
            MemoryWorldAnchor.character_id == character_id,
        )
    )
    record = result.scalar_one_or_none()
    if not record or not record.recent_life_track:
        return False

    if len(record.recent_life_track) <= max_life_track_chars:
        return False

    compressed = await _summarize(db, user_id, record.recent_life_track, max_life_track_chars)
    record.recent_life_track = compressed
    record.version += 1
    await db.commit()
    return True


async def compress_character_dynamics(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    *,
    max_dynamics_chars: int = 300,
) -> int:
    """Compress recent_dynamics on all MemoryCharacter records exceeding the limit.

    Returns the number of records compressed.
    """
    result = await db.execute(
        select(MemoryCharacter).where(
            MemoryCharacter.user_id == user_id,
            MemoryCharacter.character_id == character_id,
        )
    )
    count = 0
    for record in result.scalars().all():
        if not record.recent_dynamics or len(record.recent_dynamics) <= max_dynamics_chars:
            continue
        compressed = await _summarize(db, user_id, record.recent_dynamics, max_dynamics_chars)
        record.recent_dynamics = compressed
        record.version += 1
        count += 1

    if count > 0:
        await db.commit()
    return count


async def run_compression(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
) -> dict:
    """Run all rolling compression checks for a user-character pair."""
    wa_compressed = await compress_world_anchor(db, user_id, character_id)
    char_count = await compress_character_dynamics(db, user_id, character_id)
    return {
        "world_anchor_compressed": wa_compressed,
        "character_dynamics_compressed": char_count,
    }
