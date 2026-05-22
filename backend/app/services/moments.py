"""AI moments service.

Handles moment publication (random/event-triggered), LLM content generation,
vectorization into memory, and AI comment replies.
"""
from __future__ import annotations

import logging
import random
import uuid
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import ValidationError
from sqlalchemy import select, func as sa_func
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import async_session
from app.models.ai_character import AICharacter
from app.models.conversation import Conversation, Message
from app.models.social import AIMoment, AIMomentInteraction
from app.models.user import User
from app.models.vector import ChatMemoryVector
from app.config import get_settings
from app.redis import redis_client
from app.schemas.character import DEFAULT_MOMENT_AUTO_RULE, MomentAutoRule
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

logger = logging.getLogger(__name__)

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


def _parse_time_to_minutes(value: str) -> int:
    hour, minute = value.split(":")
    return int(hour) * 60 + int(minute)


def _safe_timezone(value: str | None) -> ZoneInfo:
    try:
        return ZoneInfo(value or "UTC")
    except ZoneInfoNotFoundError:
        return ZoneInfo("UTC")


def _load_auto_rule(raw_rule: dict | None) -> MomentAutoRule:
    candidate = raw_rule if raw_rule is not None else DEFAULT_MOMENT_AUTO_RULE
    return MomentAutoRule.model_validate(candidate)


def _is_probability_window_hit(local_now: datetime, interval_minutes: int) -> bool:
    current_minutes = local_now.hour * 60 + local_now.minute
    return current_minutes % interval_minutes == 0


def _build_random_window_slots(
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    local_now: datetime,
    start_time: str,
    end_time: str,
    posts_per_day: int,
) -> set[int]:
    start_minute = _parse_time_to_minutes(start_time)
    end_minute = _parse_time_to_minutes(end_time)
    total = max(0, end_minute - start_minute)
    if total == 0:
        return set()
    post_count = min(posts_per_day, total)
    seed = f"{user_id}:{character_id}:{local_now.date().isoformat()}:moment-window"
    rng = random.Random(seed)
    picks = rng.sample(range(start_minute, end_minute), post_count)
    return set(picks)


def _should_publish_now(
    rule: MomentAutoRule,
    local_now: datetime,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
) -> tuple[bool, str]:
    current_minute = local_now.hour * 60 + local_now.minute
    if rule.mode == "fixed_time":
        target_minute = _parse_time_to_minutes(rule.fixed_time.time)
        return (current_minute == target_minute, "fixed_time_miss")
    if rule.mode == "probability":
        if not _is_probability_window_hit(local_now, rule.probability.interval_minutes):
            return (False, "probability_interval_miss")
        if random.random() > rule.probability.probability:
            return (False, "probability_roll_miss")
        return (True, "probability_hit")

    slots = _build_random_window_slots(
        user_id=user_id,
        character_id=character_id,
        local_now=local_now,
        start_time=rule.random_window.start_time,
        end_time=rule.random_window.end_time,
        posts_per_day=rule.random_window.posts_per_day,
    )
    return (current_minute in slots, "random_window_miss")


def _local_day_bounds(local_now: datetime) -> tuple[datetime, datetime]:
    start = local_now.replace(hour=0, minute=0, second=0, microsecond=0)
    end = start + timedelta(days=1)
    return (start.astimezone(timezone.utc), end.astimezone(timezone.utc))


async def _count_published_today(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    day_start_utc: datetime,
    day_end_utc: datetime,
) -> int:
    result = await db.execute(
        select(sa_func.count(AIMoment.id)).where(
            AIMoment.user_id == user_id,
            AIMoment.character_id == character_id,
            AIMoment.published_at >= day_start_utc,
            AIMoment.published_at < day_end_utc,
        )
    )
    return int(result.scalar() or 0)


async def _acquire_minute_publish_lock(
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    local_now: datetime,
) -> bool:
    lock_key = (
        f"moment:auto:{user_id}:{character_id}:"
        f"{local_now.strftime('%Y%m%d%H%M')}"
    )
    locked = await redis_client.set(lock_key, "1", ex=120, nx=True)
    return bool(locked)


def _skip_tick_result(user_id: uuid.UUID, character_id: uuid.UUID, reason: str) -> dict:
    return {
        "user_id": str(user_id),
        "character_id": str(character_id),
        "status": "skipped",
        "reason": reason,
    }


def _error_tick_result(user_id: uuid.UUID, character_id: uuid.UUID, error: Exception) -> dict:
    return {
        "user_id": str(user_id),
        "character_id": str(character_id),
        "status": "error",
        "error": str(error),
    }


async def _publish_tick_moment(
    db: AsyncSession,
    user: User,
    char: AICharacter,
) -> dict:
    try:
        result = await publish_moment(
            db,
            user.id,
            char.id,
            "random",
            user_timezone=user.timezone,
        )
        return {"user_id": str(user.id), "character_id": str(char.id), **result}
    except Exception as e:
        logger.error("Moment cron failed for user=%s char=%s: %s", user.id, char.id, e)
        return _error_tick_result(user.id, char.id, e)


async def generate_moment_content(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    user_timezone: str | None = None,
) -> str:
    """Generate moment content using LLM with memory context and templates."""
    blocks = await load_bound_template_blocks(db, user_id, character_id, scope="moment")
    tmpl_params = collect_template_params(blocks) if blocks else {}
    recent_msg_count = get_int_param(
        tmpl_params, "chat.recent_messages", "count", 10, min_val=1, max_val=100,
    )

    memory_ctx = await load_memory_context(
        db, user_id, character_id,
        user_message="发一条朋友圈动态",
    )
    memory_text = memory_ctx.to_prompt_text()

    user_prompt = f"记忆上下文：\n{memory_text}" if memory_text else "（没有特别的记忆记录，发一条日常的朋友圈）"

    tmpl_config = await load_template_config(db, user_id, character_id, scope="moment")
    adapter = await ModelPolicy.resolve(db, user_id, "main_chat")
    if tmpl_config.get("model_preset_id"):
        adapter = await ModelPolicy.resolve_from_preset(db, tmpl_config["model_preset_id"])

    system_prompt = _DEFAULT_MOMENT_PROMPT
    if blocks:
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
            scope="moment",
            user_timezone=user_timezone,
            adapter=adapter,
            structured_hits_text=memory_text,
            recent_messages_text=recent_text if needs_recent_context else None,
            recent_summary_text=recent_text if needs_recent_context else None,
        )
        rendered = assemble_prompt(blocks, context)
        rendered_system_prompt = rendered_blocks_to_text(rendered).strip()
        if rendered_system_prompt:
            system_prompt = rendered_system_prompt

    resp = await adapter.generate(
        [
            LLMMessage(role="system", content=system_prompt),
            LLMMessage(role="user", content=user_prompt),
        ],
        temperature=tmpl_config.get("temperature", 0.9),
        max_tokens=tmpl_config.get("max_tokens", 512),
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
        record = ChatMemoryVector(
            user_id=user_id,
            character_id=character_id,
            content=f"[moment:{moment_id}] {chunk_text}",
            embedding=vector,
            source_type="moment",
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
    user_timezone: str | None = None,
) -> dict:
    """Full moment publication pipeline.

    1. Generate content via LLM
    2. Store moment
    3. Vectorize into memory
    """
    if user_timezone is None:
        user_timezone = await _load_user_timezone(db, user_id)
    content = await generate_moment_content(
        db,
        user_id,
        character_id,
        user_timezone=user_timezone,
    )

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
    await safe_record_usage(
        db,
        user_id,
        resp.usage,
        task_type="main_chat",
    )
    return resp.content


@broker.task
async def moment_publish_task(user_id: str, character_id: str, trigger_type: str = "random") -> dict:
    """TaskIQ task: publish a moment for a specific user-character pair."""
    settings = get_settings()
    if not settings.PYTHON_MOMENTS_WORKER_ENABLED:
        return {
            "status": "skipped",
            "reason": "python_moments_worker_disabled",
        }

    uid = uuid.UUID(user_id)
    cid = uuid.UUID(character_id)

    async with async_session() as db:
        try:
            user_timezone = await _load_user_timezone(db, uid)
            result = await publish_moment(
                db,
                uid,
                cid,
                trigger_type,
                user_timezone=user_timezone,
            )
            logger.info("Moment published for user=%s char=%s: %s", user_id, character_id, result)
            return result
        except Exception as e:
            logger.error("Moment publish failed for user=%s char=%s: %s", user_id, character_id, e)
            return {"status": "error", "error": str(e)}


async def _evaluate_character_tick(
    db: AsyncSession,
    user: User,
    char: AICharacter,
    now_utc: datetime,
) -> dict:
    if not char.moment_enabled:
        return _skip_tick_result(user.id, char.id, "moment_disabled")

    tz = _safe_timezone(user.timezone)
    local_now = now_utc.astimezone(tz)
    day_start_utc, day_end_utc = _local_day_bounds(local_now)
    try:
        rule = _load_auto_rule(char.moment_auto_rule)
    except ValidationError as error:
        logger.error(
            "Invalid moment_auto_rule for user=%s char=%s: %s",
            user.id,
            char.id,
            error,
        )
        return _error_tick_result(user.id, char.id, error)

    published_today = await _count_published_today(
        db, user.id, char.id, day_start_utc, day_end_utc
    )
    if published_today >= rule.daily_max_posts:
        return _skip_tick_result(user.id, char.id, "daily_limit_reached")

    should_publish, reason = _should_publish_now(rule, local_now, user.id, char.id)
    if not should_publish:
        return _skip_tick_result(user.id, char.id, reason)

    if not await _acquire_minute_publish_lock(user.id, char.id, local_now):
        return _skip_tick_result(user.id, char.id, "minute_lock_not_acquired")
    return await _publish_tick_moment(db, user, char)


@broker.task(schedule=[{"cron": "* * * * *"}])
async def moment_cron_task() -> dict:
    """TaskIQ scheduled task: evaluate and publish moments every minute."""
    settings = get_settings()
    if not settings.PYTHON_MOMENTS_CRON_ENABLED:
        return {
            "status": "skipped",
            "reason": "python_moments_cron_disabled",
            "total": 0,
            "published": 0,
            "skipped": 0,
            "errors": 0,
            "results": [],
        }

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
                results.append(await _evaluate_character_tick(db, user, char, now_utc))

    published = sum(1 for item in results if item.get("status") == "ok")
    skipped = sum(1 for item in results if item.get("status") == "skipped")
    errors = sum(1 for item in results if item.get("status") == "error")
    return {
        "total": len(results),
        "published": published,
        "skipped": skipped,
        "errors": errors,
        "results": results,
    }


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
    settings = get_settings()
    if not settings.PYTHON_MOMENTS_WORKER_ENABLED:
        return {
            "status": "skipped",
            "reason": "python_moments_worker_disabled",
        }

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
