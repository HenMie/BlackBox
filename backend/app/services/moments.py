"""AI moments service.

Handles moment publication (random/event-triggered), LLM content generation,
vectorization into memory, and AI comment replies.
"""
from __future__ import annotations

import logging
import random
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, func as sa_func
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import async_session
from app.models.ai_character import AICharacter
from app.models.social import AIMoment, AIMomentInteraction
from app.models.user import User
from app.models.vector import ChatMemoryVector
from app.services.llm.base import LLMMessage
from app.services.llm.gateway import ModelPolicy
from app.services.prompt import load_template_config
from app.services.rag.embedding import embed_texts
from app.services.rag.scorer import score_importance
from app.services.rag.trigger import load_memory_context
from app.taskiq_broker import broker

logger = logging.getLogger(__name__)

MOMENT_PROBABILITY = 0.30  # 30% chance per check

_DEFAULT_MOMENT_PROMPT = (
    "你是一位AI角色，正在发一条朋友圈动态。"
    "根据以下记忆上下文，用第一人称写一条自然的朋友圈内容。"
    "内容应简短有趣（50-200字），可以包含情感、日常生活或想法。"
    "不要使用标题或格式标记。"
)

_DEFAULT_REPLY_PROMPT = (
    "你是一位AI角色，用户在你的朋友圈动态下发了评论。"
    "请用简短自然的语气回复这条评论（10-80字）。"
)


async def generate_moment_content(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
) -> str:
    """Generate moment content using LLM with memory context."""
    memory_ctx = await load_memory_context(
        db, user_id, character_id,
        user_message="发一条朋友圈动态",
        token_budget=2000,
    )
    memory_text = memory_ctx.to_prompt_text()

    user_prompt = f"记忆上下文：\n{memory_text}" if memory_text else "（没有特别的记忆记录，发一条日常的朋友圈）"

    adapter = await ModelPolicy.resolve(db, user_id, "main_chat")

    tmpl_config = await load_template_config(db, user_id, character_id, scope="moment")
    if tmpl_config.get("model_preset_id"):
        adapter = await ModelPolicy.resolve_from_preset(db, tmpl_config["model_preset_id"])

    resp = await adapter.generate(
        [
            LLMMessage(role="system", content=_DEFAULT_MOMENT_PROMPT),
            LLMMessage(role="user", content=user_prompt),
        ],
        temperature=tmpl_config.get("temperature", 0.9),
        max_tokens=tmpl_config.get("max_tokens", 512),
        top_p=tmpl_config.get("top_p", 1.0),
        reasoning_effort=tmpl_config.get("reasoning_effort"),
        thinking=tmpl_config.get("enable_thinking", False),
    )
    return resp.content


async def vectorize_moment(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    content: str,
    moment_id: uuid.UUID,
) -> int:
    """Embed and store moment content as vectors with source_type='moment'."""
    chunks = [content] if len(content) <= 500 else _split_text(content)
    if not chunks:
        return 0

    vectors = await embed_texts(db, user_id, character_id, chunks)

    stored = 0
    for chunk_text, vector in zip(chunks, vectors):
        importance = max(score_importance(chunk_text), 0.5)
        record = ChatMemoryVector(
            user_id=user_id,
            character_id=character_id,
            content=f"[moment:{moment_id}] {chunk_text}",
            embedding=vector,
            source_type="moment",
            importance=importance,
        )
        db.add(record)
        stored += 1

    await db.commit()
    return stored


def _split_text(text: str, max_chunk: int = 500) -> list[str]:
    """Split text into chunks at sentence boundaries."""
    sentences = text.replace("。", "。\n").replace("！", "！\n").replace("？", "？\n").split("\n")
    chunks: list[str] = []
    current = ""
    for s in sentences:
        s = s.strip()
        if not s:
            continue
        if len(current) + len(s) > max_chunk and current:
            chunks.append(current)
            current = s
        else:
            current += s
    if current:
        chunks.append(current)
    return chunks


async def publish_moment(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    trigger_type: str = "random",
) -> dict:
    """Full moment publication pipeline.

    1. Generate content via LLM
    2. Store moment
    3. Vectorize into memory
    """
    content = await generate_moment_content(db, user_id, character_id)

    moment = AIMoment(
        user_id=user_id,
        character_id=character_id,
        content=content,
        trigger_type=trigger_type,
    )
    db.add(moment)
    await db.commit()
    await db.refresh(moment)

    chunks_stored = await vectorize_moment(db, user_id, character_id, content, moment.id)

    return {"status": "ok", "moment_id": str(moment.id), "chunks_stored": chunks_stored}


async def generate_ai_reply(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    moment_content: str,
    user_comment: str,
) -> str:
    """Generate AI reply to a user comment on a moment."""
    adapter = await ModelPolicy.resolve(db, user_id, "main_chat")

    tmpl_config = await load_template_config(db, user_id, character_id, scope="moment")
    if tmpl_config.get("model_preset_id"):
        adapter = await ModelPolicy.resolve_from_preset(db, tmpl_config["model_preset_id"])

    resp = await adapter.generate(
        [
            LLMMessage(role="system", content=_DEFAULT_REPLY_PROMPT),
            LLMMessage(
                role="user",
                content=f"你的朋友圈内容：{moment_content}\n\n用户的评论：{user_comment}",
            ),
        ],
        temperature=tmpl_config.get("temperature", 0.8),
        max_tokens=tmpl_config.get("max_tokens", 256),
        top_p=tmpl_config.get("top_p", 1.0),
        reasoning_effort=tmpl_config.get("reasoning_effort"),
        thinking=tmpl_config.get("enable_thinking", False),
    )
    return resp.content


@broker.task
async def moment_publish_task(user_id: str, character_id: str, trigger_type: str = "random") -> dict:
    """TaskIQ task: publish a moment for a specific user-character pair."""
    uid = uuid.UUID(user_id)
    cid = uuid.UUID(character_id)

    async with async_session() as db:
        try:
            result = await publish_moment(db, uid, cid, trigger_type)
            logger.info("Moment published for user=%s char=%s: %s", user_id, character_id, result)
            return result
        except Exception as e:
            logger.error("Moment publish failed for user=%s char=%s: %s", user_id, character_id, e)
            return {"status": "error", "error": str(e)}


@broker.task
async def moment_cron_task() -> dict:
    """TaskIQ scheduled task: periodically check and publish moments.

    For each active user-character pair, roll random probability.
    If triggered, generate and publish a moment.
    """
    results = []
    async with async_session() as db:
        stmt = select(User).where(User.status == "active")
        user_result = await db.execute(stmt)
        users = list(user_result.scalars().all())

        now_utc = datetime.now(timezone.utc)

        for user in users:
            char_result = await db.execute(
                select(AICharacter).where(AICharacter.user_id == user.id)
            )
            characters = list(char_result.scalars().all())

            for char in characters:
                if not char.moment_enabled:
                    continue
                # Check if already posted today
                today_start = now_utc.replace(hour=0, minute=0, second=0, microsecond=0)
                existing = await db.execute(
                    select(sa_func.count(AIMoment.id)).where(
                        AIMoment.user_id == user.id,
                        AIMoment.character_id == char.id,
                        AIMoment.published_at >= today_start,
                    )
                )
                if (existing.scalar() or 0) > 0:
                    continue

                # Random probability check
                if random.random() > MOMENT_PROBABILITY:
                    results.append({
                        "user_id": str(user.id),
                        "character_id": str(char.id),
                        "status": "skipped",
                        "reason": "probability",
                    })
                    continue

                try:
                    result = await publish_moment(db, user.id, char.id, "random")
                    results.append({
                        "user_id": str(user.id),
                        "character_id": str(char.id),
                        **result,
                    })
                except Exception as e:
                    logger.error("Moment cron failed for user=%s char=%s: %s", user.id, char.id, e)
                    results.append({
                        "user_id": str(user.id),
                        "character_id": str(char.id),
                        "status": "error",
                        "error": str(e),
                    })

    return {"total": len(results), "results": results}


@broker.task
async def moment_ai_reply_task(
    user_id: str,
    character_id: str,
    moment_id: str,
    interaction_id: str,
    moment_content: str,
    user_comment: str,
) -> dict:
    """TaskIQ task: generate AI reply to a user comment."""
    uid = uuid.UUID(user_id)
    cid = uuid.UUID(character_id)
    mid = uuid.UUID(moment_id)

    async with async_session() as db:
        try:
            reply = await generate_ai_reply(db, uid, cid, moment_content, user_comment)

            ai_interaction = AIMomentInteraction(
                moment_id=mid,
                user_id=uid,
                interaction_type="comment",
                content=reply,
                actor_type="ai",
            )
            db.add(ai_interaction)
            await db.commit()

            return {"status": "ok", "reply_id": str(ai_interaction.id)}
        except Exception as e:
            logger.error("AI reply failed for moment=%s: %s", moment_id, e)
            return {"status": "error", "error": str(e)}
