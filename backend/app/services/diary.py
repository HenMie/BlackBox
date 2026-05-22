"""AI diary generation service.

Handles scheduled diary generation, LLM content creation,
and vectorization into chat_memory_vectors.
"""
from __future__ import annotations

import logging
import uuid
import zoneinfo
from datetime import date, datetime, timedelta, timezone

from pydantic import ValidationError
from sqlalchemy import select, func as sa_func
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import async_session
from app.config import get_settings
from app.models.ai_character import AICharacter
from app.models.conversation import Conversation, Message
from app.models.social import AIDiaryEntry
from app.models.user import User
from app.models.vector import ChatMemoryVector
from app.services.llm.base import LLMMessage
from app.services.llm.gateway import ModelPolicy
from app.services.prompt import (
    assemble_prompt,
    collect_template_params,
    get_int_param,
    load_bound_template_blocks,
    load_template_config,
    rendered_blocks_to_text,
)
from app.services.prompt_variables import build_variable_context
from app.services.rag.embedding import embed_texts
from app.services.rag.trigger import load_memory_context
from app.services.token_usage_runtime import safe_record_usage
from app.taskiq_broker import broker
from app.schemas.character import DEFAULT_DIARY_AUTO_RULE, DiaryAutoRule

logger = logging.getLogger(__name__)

# Default prompt when no diary-scope template exists
_DEFAULT_DIARY_PROMPT = (
    "你是一位AI角色，正在为你的用户写一篇私人日记。"
    "根据以下记忆上下文，用第一人称视角写一篇关于今天的日记。"
    "日记应该自然、温暖、包含情感细节，长度在200-500字之间。"
    "不要使用标题或格式标记，直接写日记内容。"
)


def _parse_time_to_minutes(value: str) -> int:
    hour, minute = value.split(":")
    return int(hour) * 60 + int(minute)


def _safe_timezone(value: str | None) -> zoneinfo.ZoneInfo:
    try:
        return zoneinfo.ZoneInfo(value or "UTC")
    except (KeyError, ValueError):
        return zoneinfo.ZoneInfo("UTC")


def _load_diary_rule(raw_rule: dict | None) -> DiaryAutoRule:
    candidate = raw_rule if raw_rule is not None else DEFAULT_DIARY_AUTO_RULE
    return DiaryAutoRule.model_validate(candidate)


def _local_day_bounds(target_date: date, tz: zoneinfo.ZoneInfo) -> tuple[datetime, datetime]:
    day_start_local = datetime(
        target_date.year,
        target_date.month,
        target_date.day,
        tzinfo=tz,
    )
    next_date = target_date + timedelta(days=1)
    day_end_local = datetime(
        next_date.year,
        next_date.month,
        next_date.day,
        tzinfo=tz,
    )
    return (day_start_local.astimezone(timezone.utc), day_end_local.astimezone(timezone.utc))


def _is_fixed_time_hit(local_now: datetime, rule_time: str) -> bool:
    current_minutes = local_now.hour * 60 + local_now.minute
    target_minutes = _parse_time_to_minutes(rule_time)
    return current_minutes == target_minutes


async def _has_interactions(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    target_date: date,
    user_timezone: str | None,
) -> bool:
    """Check if the user had any conversations with the character on target_date."""
    tz = _safe_timezone(user_timezone)
    day_start, day_end = _local_day_bounds(target_date, tz)
    result = await db.execute(
        select(sa_func.count(Message.id)).where(
            Message.conversation_id.in_(
                select(Conversation.id).where(
                    Conversation.user_id == user_id,
                    Conversation.character_id == character_id,
                )
            ),
            Message.created_at >= day_start,
            Message.created_at < day_end,
            Message.is_deleted == False,  # noqa: E712
        )
    )
    count = result.scalar() or 0
    return count > 0


async def _diary_exists(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    entry_date: date,
) -> bool:
    """Check if a diary entry already exists for this date."""
    result = await db.execute(
        select(AIDiaryEntry.id).where(
            AIDiaryEntry.user_id == user_id,
            AIDiaryEntry.character_id == character_id,
            AIDiaryEntry.entry_date == entry_date,
        )
    )
    return result.scalar_one_or_none() is not None


async def _load_recent_messages_text(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    count: int,
) -> str:
    """Load the most recent messages across conversations for a character."""
    conv_result = await db.execute(
        select(Conversation.id).where(
            Conversation.user_id == user_id,
            Conversation.character_id == character_id,
        )
    )
    conv_ids = [row[0] for row in conv_result.all()]
    if not conv_ids:
        return ""

    msg_result = await db.execute(
        select(Message).where(
            Message.conversation_id.in_(conv_ids),
            Message.is_active == True,  # noqa: E712
            Message.is_deleted == False,  # noqa: E712
        ).order_by(Message.created_at.desc()).limit(count)
    )
    messages = list(reversed(msg_result.scalars().all()))
    if not messages:
        return ""
    return "\n".join(f"[{m.role}] {m.content or ''}" for m in messages)


async def _load_user_timezone(db: AsyncSession, user_id: uuid.UUID) -> str:
    result = await db.execute(select(User.timezone).where(User.id == user_id))
    return result.scalar_one_or_none() or "UTC"


async def generate_diary_content(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    target_date: date,
    user_timezone: str | None = None,
) -> str:
    """Generate diary content using LLM with memory context and diary-scope template."""
    # Load diary-scope template blocks
    blocks = await load_bound_template_blocks(db, user_id, character_id, scope="diary")

    tmpl_params = collect_template_params(blocks) if blocks else {}
    recent_msg_count = get_int_param(
        tmpl_params, "chat.recent_messages", "count", 10, min_val=1, max_val=100,
    )

    memory_ctx = await load_memory_context(
        db, user_id, character_id,
        user_message=f"写一篇{target_date}的日记",
    )
    memory_text = memory_ctx.to_prompt_text()

    tmpl_config = await load_template_config(db, user_id, character_id, scope="diary")
    adapter = await ModelPolicy.resolve(db, user_id, "main_chat")
    if tmpl_config.get("model_preset_id"):
        adapter = await ModelPolicy.resolve_from_preset(db, tmpl_config["model_preset_id"])

    if blocks:
        # Build chat context only when requested by the template.
        template_text = "\n".join(b.content for b in blocks if b.enabled)
        needs_recent_context = (
            "chat.recent_messages" in template_text
            or "chat.recent_summary" in template_text
        )
        recent_text = ""
        if needs_recent_context:
            recent_text = await _load_recent_messages_text(
                db, user_id, character_id, recent_msg_count,
            )

        context = await build_variable_context(
            db,
            user_id,
            character_id,
            scope="diary",
            user_timezone=user_timezone,
            adapter=adapter,
            structured_hits_text=memory_text,
            recent_messages_text=recent_text if needs_recent_context else None,
            recent_summary_text=recent_text if needs_recent_context else None,
        )
        context["system"]["date"] = str(target_date)

        rendered = assemble_prompt(blocks, context)
        system_prompt = rendered_blocks_to_text(rendered)
    else:
        system_prompt = _DEFAULT_DIARY_PROMPT

    user_prompt = f"日期：{target_date}\n\n记忆上下文：\n{memory_text}" if memory_text else f"日期：{target_date}\n\n（今天没有特别的记忆记录，写一篇平淡但温馨的日记）"

    resp = await adapter.generate(
        [
            LLMMessage(role="system", content=system_prompt),
            LLMMessage(role="user", content=user_prompt),
        ],
        temperature=tmpl_config.get("temperature", 0.8),
        max_tokens=tmpl_config.get("max_tokens", 2048),
        top_p=tmpl_config.get("top_p", 1.0),
        reasoning_effort=tmpl_config.get("reasoning_effort"),
        thinking=tmpl_config.get("enable_thinking", False),
    )
    await safe_record_usage(
        db,
        user_id,
        resp.usage,
        task_type="main_chat",
    )
    return resp.content


async def vectorize_diary(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    content: str,
    entry_date: date,
    *,
    commit: bool = True,
) -> int:
    """Chunk, embed, and store diary content as vectors with source_type='diary'."""
    # Split into chunks of ~500 chars for embedding
    chunks: list[str] = []
    max_chunk = 500
    if len(content) <= max_chunk:
        chunks = [content]
    else:
        sentences = content.replace("。", "。\n").replace("！", "！\n").replace("？", "？\n").split("\n")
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

    if not chunks:
        return 0

    vectors = await embed_texts(db, user_id, character_id, chunks)

    stored = 0
    for chunk_text, vector in zip(chunks, vectors):
        record = ChatMemoryVector(
            user_id=user_id,
            character_id=character_id,
            content=f"[diary:{entry_date}] {chunk_text}",
            embedding=vector,
            source_type="diary",
        )
        db.add(record)
        stored += 1

    if commit:
        await db.commit()
    return stored


async def generate_diary_for_user_character(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    target_date: date,
    user_timezone: str | None = None,
) -> dict:
    """Full diary generation pipeline for a single user-character pair.

    1. Check for target-date interactions
    2. Skip if diary already exists
    3. Generate content via LLM
    4. Store diary entry
    5. Vectorize into memory
    """
    if user_timezone is None:
        user_timezone = await _load_user_timezone(db, user_id)

    if await _diary_exists(db, user_id, character_id, target_date):
        return {"status": "skipped", "reason": "already_exists"}

    if not await _has_interactions(db, user_id, character_id, target_date, user_timezone):
        return {"status": "skipped", "reason": "no_interactions"}

    content = await generate_diary_content(
        db,
        user_id,
        character_id,
        target_date,
        user_timezone=user_timezone,
    )

    chunks_stored = await vectorize_diary(
        db, user_id, character_id, content, target_date, commit=False
    )

    entry = AIDiaryEntry(
        user_id=user_id,
        character_id=character_id,
        entry_date=target_date,
        content=content,
        scope="diary",
    )
    db.add(entry)
    await db.commit()
    await db.refresh(entry)

    return {"status": "ok", "diary_id": str(entry.id), "chunks_stored": chunks_stored}


@broker.task
async def diary_generation_task(user_id: str, character_id: str, target_date: str) -> dict:
    """TaskIQ task: generate diary for a specific user-character on a target date.

    Args:
        user_id: UUID string
        character_id: UUID string
        target_date: ISO date string (YYYY-MM-DD)
    """
    settings = get_settings()
    if not settings.PYTHON_DIARY_WORKER_ENABLED:
        return {
            "status": "skipped",
            "reason": "python_diary_worker_disabled",
        }

    uid = uuid.UUID(user_id)
    cid = uuid.UUID(character_id)
    d = date.fromisoformat(target_date)

    async with async_session() as db:
        try:
            user_timezone = await _load_user_timezone(db, uid)
            result = await generate_diary_for_user_character(
                db,
                uid,
                cid,
                d,
                user_timezone=user_timezone,
            )
            logger.info("Diary generation result for user=%s char=%s date=%s: %s", user_id, character_id, target_date, result)
            return result
        except Exception as e:
            logger.error("Diary generation failed for user=%s char=%s date=%s: %s", user_id, character_id, target_date, e)
            return {"status": "error", "error": str(e)}


@broker.task(schedule=[{"cron": "* * * * *"}])
async def diary_cron_task() -> dict:
    """TaskIQ scheduled task: evaluate diary auto generation every minute.

    For each user, uses their configured timezone and each character's fixed
    diary_auto_rule time to decide whether to generate today's diary.
    """
    settings = get_settings()
    if not settings.PYTHON_DIARY_CRON_ENABLED:
        return {
            "status": "skipped",
            "reason": "python_diary_cron_disabled",
            "total": 0,
            "results": [],
        }

    results = []
    async with async_session() as db:
        # Find all active users
        stmt = select(User).where(User.status == "active")
        user_result = await db.execute(stmt)
        users = list(user_result.scalars().all())

        now_utc = datetime.now(timezone.utc)

        for user in users:
            tz = _safe_timezone(user.timezone)
            user_now = now_utc.astimezone(tz)

            char_result = await db.execute(
                select(AICharacter).where(AICharacter.user_id == user.id)
            )
            characters = list(char_result.scalars().all())

            for char in characters:
                if not char.diary_enabled:
                    continue
                try:
                    rule = _load_diary_rule(char.diary_auto_rule)
                except ValidationError as error:
                    logger.error(
                        "Invalid diary_auto_rule for user=%s char=%s: %s",
                        user.id,
                        char.id,
                        error,
                    )
                    results.append({
                        "user_id": str(user.id),
                        "character_id": str(char.id),
                        "date": str(user_now.date()),
                        "status": "error",
                        "error": str(error),
                    })
                    continue

                if not _is_fixed_time_hit(user_now, rule.time):
                    continue

                target_date = user_now.date()
                try:
                    result = await generate_diary_for_user_character(
                        db,
                        user.id,
                        char.id,
                        target_date,
                        user_timezone=user.timezone,
                    )
                    results.append({
                        "user_id": str(user.id),
                        "character_id": str(char.id),
                        "date": str(target_date),
                        **result,
                    })
                except Exception as e:
                    logger.error("Diary cron failed for user=%s char=%s: %s", user.id, char.id, e)
                    results.append({
                        "user_id": str(user.id),
                        "character_id": str(char.id),
                        "date": str(target_date),
                        "status": "error",
                        "error": str(e),
                    })

    return {"total": len(results), "results": results}
