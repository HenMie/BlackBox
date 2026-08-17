from __future__ import annotations

import logging
import uuid
from collections import defaultdict

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.constants import JobStatus, MemoryRebuildMode
from app.db import async_session
from app.models.ai_character import AICharacter
from app.models.auto_fill_config import AutoFillConfig
from app.models.conversation import Conversation, ChatMessage
from app.models.token_usage import AsyncJob
from app.models.user_profile import UserProfile
from app.models.vector import ChatMemoryVector
from app.services.memory import clear_character_vectors, delete_all_character_memory
from app.services.message_branch import effective_active_character_message_ids_query
from app.services.rag.chunker import chunk_by_turns
from app.services.rag.compressor import run_compression
from app.services.rag.embedding import embed_texts
from app.services.rag.writeback_validation import validate_embedding_vector_count
from app.services.rust_candidate_write import (
    plan_candidate_memory_table_fill_batches,
    rust_candidate_write_enabled,
)
from app.taskiq_broker import broker

logger = logging.getLogger(__name__)

REBUILD_EMBED_BATCH_SIZE = 20


# ---------------------------------------------------------------------------
# Helper functions
# ---------------------------------------------------------------------------


async def _load_all_messages(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
) -> list[tuple[uuid.UUID, list[ChatMessage]]]:
    """Load all active messages for a character, grouped by conversation.

    Only includes the effective active chain from active conversations.
    Returns list of (conversation_id, messages) ordered by conversation
    creation time, messages ordered by created_at within each group.
    """
    effective_active_message_ids = effective_active_character_message_ids_query(
        user_id,
        character_id,
    )
    stmt = (
        select(ChatMessage)
        .join(
            effective_active_message_ids,
            (ChatMessage.id == effective_active_message_ids.c.id)
            & (
                ChatMessage.conversation_id
                == effective_active_message_ids.c.conversation_id
            ),
        )
        .join(Conversation, ChatMessage.conversation_id == Conversation.id)
        .order_by(Conversation.created_at, ChatMessage.created_at)
    )
    result = await db.execute(stmt)
    messages = list(result.scalars().all())

    if not messages:
        return []

    # Group by conversation_id preserving order
    groups_map: dict[uuid.UUID, list[ChatMessage]] = defaultdict(list)
    ordered_conv_ids: list[uuid.UUID] = []
    for msg in messages:
        if msg.conversation_id not in groups_map:
            ordered_conv_ids.append(msg.conversation_id)
        groups_map[msg.conversation_id].append(msg)

    return [(cid, groups_map[cid]) for cid in ordered_conv_ids]


async def _load_conversation_profile_map(
    db: AsyncSession,
    conversation_ids: list[uuid.UUID],
) -> dict[uuid.UUID, uuid.UUID]:
    if not conversation_ids:
        return {}
    result = await db.execute(
        select(Conversation.id, Conversation.user_profile_id).where(
            Conversation.id.in_(conversation_ids)
        )
    )
    rows = list(result.all())
    profile_map: dict[uuid.UUID, uuid.UUID] = {}
    for row in rows:
        conv_id, profile_id = row[0], row[1]
        if conv_id is not None and profile_id is not None:
            profile_map[conv_id] = profile_id
    return profile_map


async def _load_profile_username_map(
    db: AsyncSession,
    user_id: uuid.UUID,
    profile_ids: set[uuid.UUID],
) -> dict[uuid.UUID, str]:
    if not profile_ids:
        return {}
    result = await db.execute(
        select(UserProfile.id, UserProfile.username).where(
            UserProfile.user_id == user_id,
            UserProfile.id.in_(list(profile_ids)),
        )
    )
    rows = list(result.all())
    username_map: dict[uuid.UUID, str] = {}
    for row in rows:
        profile_id, username = row[0], row[1]
        if profile_id is not None and isinstance(username, str) and username:
            username_map[profile_id] = username
    return username_map


async def _load_character_name(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
) -> str:
    result = await db.execute(
        select(AICharacter.name).where(
            AICharacter.id == character_id,
            AICharacter.user_id == user_id,
        )
    )
    name_raw = result.scalar_one_or_none()
    return name_raw.strip() if isinstance(name_raw, str) else ""


def _build_speaker_labels(username: str, character_name: str) -> dict[str, str]:
    labels: dict[str, str] = {}
    if username:
        labels["user"] = username
    if character_name:
        labels["assistant"] = character_name
    return labels


async def _update_progress(
    db: AsyncSession,
    job_id: uuid.UUID,
    stage: str,
    processed: int,
    total: int,
) -> None:
    """Update AsyncJob.result JSONB with current progress."""
    result = await db.execute(
        update(AsyncJob)
        .where(
            AsyncJob.id == job_id,
            AsyncJob.status == JobStatus.RUNNING,
        )
        .values(result={"stage": stage, "processed": processed, "total": total})
    )
    if result.rowcount == 1:
        await db.commit()


async def _check_cancelled(db: AsyncSession, job_id: uuid.UUID) -> bool:
    """Check if the job has been cancelled by the user."""
    result = await db.execute(
        select(AsyncJob.status).where(AsyncJob.id == job_id)
    )
    status = result.scalar_one_or_none()
    return status == JobStatus.CANCELLED


def _build_table_fill_batches(
    total_messages: int,
    window: int,
    step: int,
) -> list[tuple[int, int]]:
    """Build batch slices that mimic real auto-fill trigger cadence.

    Auto-fill triggers every ``step`` messages (``update_frequency`` rounds).
    Before enough history exists to fill ``window``, warm-up batches still run
    against the available prefix (e.g. (0, 2), (0, 4), ...).
    """
    if total_messages <= 0:
        return []

    trigger_count = total_messages // step
    if trigger_count <= 0:
        return []

    batches: list[tuple[int, int]] = []
    for trigger_idx in range(1, trigger_count + 1):
        end = trigger_idx * step
        start = max(0, end - window)
        batches.append((start, end))
    return batches


def _candidate_table_fill_batch_ranges_from_payload(
    payload: dict,
) -> list[tuple[int, int]] | None:
    raw_batches = payload.get("batches") if isinstance(payload, dict) else None
    if not isinstance(raw_batches, list):
        return None

    ranges: list[tuple[int, int]] = []
    for item in raw_batches:
        if not isinstance(item, dict):
            return None
        start = item.get("start")
        end = item.get("end")
        if (
            not isinstance(start, int)
            or isinstance(start, bool)
            or not isinstance(end, int)
            or isinstance(end, bool)
            or start < 0
            or end < start
        ):
            return None
        ranges.append((start, end))

    total_batches = payload.get("total_batches")
    if (
        total_batches is not None
        and (
            not isinstance(total_batches, int)
            or isinstance(total_batches, bool)
            or total_batches != len(ranges)
        )
    ):
        return None

    return ranges


async def _plan_table_fill_batches(
    total_messages: int,
    window: int,
    step: int,
) -> list[tuple[int, int]]:
    """Plan table-fill rebuild batches, using Rust candidate parity only when safe.

    The local Python batch builder remains the source of fallback semantics. In
    candidate_write mode, Rust may mirror the cadence as an internal primitive,
    but malformed or drifted payloads fall back to Python so the production
    table_fill/all owner boundary does not change silently.
    """
    fallback = _build_table_fill_batches(total_messages, window, step)
    if not rust_candidate_write_enabled():
        return fallback

    try:
        payload = await plan_candidate_memory_table_fill_batches(
            total_messages=total_messages,
            window=window,
            step=step,
        )
    except Exception as exc:
        logger.warning("Rust table-fill batch plan failed (non-fatal): %s", exc)
        return fallback

    candidate_batches = _candidate_table_fill_batch_ranges_from_payload(payload)
    if candidate_batches is None:
        logger.warning("Rust table-fill batch plan returned malformed payload (non-fatal)")
        return fallback
    if candidate_batches != fallback:
        logger.warning("Rust table-fill batch plan drifted from Python cadence (non-fatal)")
        return fallback
    return candidate_batches


def _table_fill_batch_source_message_ids(messages: list[ChatMessage]) -> list[str]:
    """Return source message ids only when a table-fill batch has one owner conversation.

    Candidate Rust table-fill apply can run vectorized row embedding side effects only
    with unambiguous conversation attribution. Keep mixed-conversation rebuild
    windows on the existing Python fallback by withholding source ids.
    """
    conversation_id: uuid.UUID | None = None
    source_message_ids: list[str] = []

    for message in messages:
        raw_message_id = getattr(message, "id", None)
        raw_conversation_id = getattr(message, "conversation_id", None)
        try:
            message_id = uuid.UUID(str(raw_message_id))
            message_conversation_id = uuid.UUID(str(raw_conversation_id))
        except (TypeError, ValueError, AttributeError):
            return []

        if conversation_id is None:
            conversation_id = message_conversation_id
        elif message_conversation_id != conversation_id:
            return []

        source_message_ids.append(str(message_id))

    return source_message_ids


# ---------------------------------------------------------------------------
# Rebuild: vectors
# ---------------------------------------------------------------------------


def _rebuild_result_status(
    *,
    failed_count: int = 0,
    compression: dict | None = None,
) -> str:
    if failed_count > 0 or (compression is not None and "error" in compression):
        return "partial_error"
    return "ok"


async def _load_rebuild_job_state(
    db: AsyncSession,
    job_id: uuid.UUID,
) -> tuple[str, dict | None] | None:
    result = await db.execute(
        select(AsyncJob.status, AsyncJob.payload).where(AsyncJob.id == job_id)
    )
    row = result.one_or_none()
    if row is None:
        return None
    return row.status, row.payload


async def _begin_rebuild_job(db: AsyncSession, job_id: uuid.UUID) -> bool:
    result = await db.execute(
        update(AsyncJob)
        .where(
            AsyncJob.id == job_id,
            AsyncJob.status == JobStatus.PENDING,
        )
        .values(
            status=JobStatus.RUNNING,
            attempts=AsyncJob.attempts + 1,
        )
    )
    if result.rowcount != 1:
        await db.rollback()
        return False
    await db.commit()
    return True


async def _persist_cancelled_rebuild_result(
    db: AsyncSession,
    job_id: uuid.UUID,
    result: dict,
) -> bool:
    update_result = await db.execute(
        update(AsyncJob)
        .where(
            AsyncJob.id == job_id,
            AsyncJob.status == JobStatus.CANCELLED,
        )
        .values(result=result)
    )
    if update_result.rowcount != 1:
        await db.rollback()
        return False
    await db.commit()
    return True


async def _complete_rebuild_job(
    db: AsyncSession,
    job_id: uuid.UUID,
    result: dict,
) -> bool:
    update_result = await db.execute(
        update(AsyncJob)
        .where(
            AsyncJob.id == job_id,
            AsyncJob.status == JobStatus.RUNNING,
        )
        .values(status=JobStatus.COMPLETED, result=result)
    )
    if update_result.rowcount != 1:
        await db.rollback()
        return False
    await db.commit()
    return True


async def _finalize_cancelled_rebuild(
    db: AsyncSession,
    job_id: uuid.UUID,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    result: dict,
) -> dict | None:
    state = await _load_rebuild_job_state(db, job_id)
    if state is None or state[0] != JobStatus.CANCELLED:
        await db.rollback()
        return None

    payload = state[1] or {}
    cancelled_result = {
        **result,
        "status": "cancelled",
        "cancelled": True,
        "discarded": False,
    }
    if payload.get("cancel_discard"):
        await delete_all_character_memory(db, user_id, character_id)
        cancelled_result = {**cancelled_result, "discarded": True}

    update_result = await db.execute(
        update(AsyncJob)
        .where(
            AsyncJob.id == job_id,
            AsyncJob.status == JobStatus.CANCELLED,
        )
        .values(result=cancelled_result)
    )
    if update_result.rowcount != 1:
        await db.rollback()
        return None
    await db.commit()
    return cancelled_result


async def rebuild_vectors(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    job_id: uuid.UUID,
    start_from: int = 0,
) -> dict:
    """Rebuild all chat memory vectors from conversation history.

    1. Clear existing vectors and reset embedding lock (skipped when start_from > 0).
    2. Load all active messages grouped by conversation.
    3. For each conversation: chunk -> batch embed -> score -> store.
    4. Run rolling compression after all conversations are processed.

    When start_from > 0, performs an incremental rebuild: existing vectors are
    kept and only messages from the given chronological offset onward are processed.
    """
    is_partial = start_from > 0

    # 1. Conditionally clear existing vectors + reset embedding lock
    if not is_partial:
        deleted = await clear_character_vectors(db, user_id, character_id)
        logger.info("Cleared %d vectors for character %s", deleted, character_id)
    else:
        deleted = 0
        logger.info("Partial rebuild from message %d for character %s", start_from, character_id)

    # 2. Load all messages grouped by conversation
    conv_messages = await _load_all_messages(db, user_id, character_id)
    if not conv_messages:
        logger.info("No messages found for character %s, skipping vector rebuild", character_id)
        return {
            "status": "ok",
            "vectors_deleted": deleted,
            "conversations_processed": 0,
            "chunks_stored": 0,
        }

    # 2b. Apply start_from offset if partial
    if is_partial:
        all_msgs: list[ChatMessage] = []
        for _cid, msgs in conv_messages:
            all_msgs.extend(msgs)
        all_msgs.sort(key=lambda m: m.created_at)
        all_msgs = all_msgs[start_from:]

        if not all_msgs:
            logger.info("No messages after offset %d for character %s", start_from, character_id)
            return {
                "status": "ok",
                "vectors_deleted": 0,
                "conversations_processed": 0,
                "chunks_stored": 0,
            }

        # Re-group by conversation_id
        groups_map: dict[uuid.UUID, list[ChatMessage]] = defaultdict(list)
        ordered_conv_ids: list[uuid.UUID] = []
        for msg in all_msgs:
            if msg.conversation_id not in groups_map:
                ordered_conv_ids.append(msg.conversation_id)
            groups_map[msg.conversation_id].append(msg)
        conv_messages = [(cid, groups_map[cid]) for cid in ordered_conv_ids]

    conversation_ids = [conv_id for conv_id, _ in conv_messages]
    conversation_profiles = await _load_conversation_profile_map(db, conversation_ids)
    profile_usernames = await _load_profile_username_map(
        db,
        user_id,
        set(conversation_profiles.values()),
    )
    character_name = await _load_character_name(db, user_id, character_id)

    total_convs = len(conv_messages)
    total_stored = 0

    # 3. Process each conversation
    for idx, (conv_id, messages) in enumerate(conv_messages):
        # Check cancellation between conversations
        if await _check_cancelled(db, job_id):
            logger.info("Rebuild cancelled at conversation %d/%d", idx, total_convs)
            return {
                "status": "cancelled",
                "vectors_deleted": deleted,
                "conversations_processed": idx,
                "chunks_stored": total_stored,
                "cancelled": True,
            }

        # Chunk messages into text chunks
        profile_id = conversation_profiles.get(conv_id)
        username = profile_usernames.get(profile_id, "")
        speaker_labels = _build_speaker_labels(username, character_name)
        chunks = chunk_by_turns(messages, speaker_labels=speaker_labels)
        if not chunks:
            await _update_progress(db, job_id, "vectorizing", idx + 1, total_convs)
            continue

        # Batch embed in groups of REBUILD_EMBED_BATCH_SIZE
        texts = [c.text for c in chunks]
        vectors: list[list[float]] = []
        for batch_start in range(0, len(texts), REBUILD_EMBED_BATCH_SIZE):
            batch = texts[batch_start : batch_start + REBUILD_EMBED_BATCH_SIZE]
            batch_vectors = await embed_texts(db, user_id, character_id, batch)
            validate_embedding_vector_count(
                expected=len(batch),
                actual=len(batch_vectors),
            )
            vectors.extend(batch_vectors)

        # Store vectors
        for chunk, vector in zip(chunks, vectors):
            chunk_source_ids = chunk.metadata.get("message_ids")
            if profile_id:
                chunk.metadata["user_profile_id"] = str(profile_id)
            record = ChatMemoryVector(
                user_id=user_id,
                character_id=character_id,
                user_profile_id=profile_id,
                content=chunk.text,
                embedding=vector,
                source_type="chat",
                chunk_metadata=chunk.metadata_json(),
                source_message_ids=chunk_source_ids,
            )
            db.add(record)
            total_stored += 1

        await db.commit()
        await _update_progress(db, job_id, "vectorizing", idx + 1, total_convs)
        logger.debug(
            "Rebuild: conversation %s done (%d/%d), %d chunks stored",
            conv_id, idx + 1, total_convs, len(chunks),
        )

    # 4. Run rolling compression
    await _update_progress(db, job_id, "compressing", total_convs, total_convs)
    try:
        compression = await run_compression(db, user_id, character_id)
    except Exception as e:
        logger.warning("Compression failed during rebuild (non-fatal): %s", e)
        compression = {"error": str(e)}

    return {
        "status": _rebuild_result_status(compression=compression),
        "vectors_deleted": deleted,
        "conversations_processed": total_convs,
        "chunks_stored": total_stored,
        "compression": compression,
    }


# ---------------------------------------------------------------------------
# Rebuild: table fill
# ---------------------------------------------------------------------------


async def rebuild_table_fill(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    job_id: uuid.UUID,
    start_from: int = 0,
) -> dict:
    """Rebuild all memory tables from conversation history using batched LLM calls.

    Simulates the normal incremental table-fill flow: steps through all messages
    in batches using the character's AutoFillConfig context_depth (window) and
    update_frequency (step). Each batch makes one LLM call and applies instructions
    so that subsequent batches see accumulated memory state.

    When start_from > 0, performs an incremental rebuild: existing memory
    records are kept and only messages from the given chronological offset
    onward are considered.
    """
    # Lazy imports to avoid circular dependencies
    from app.services.table_fill import apply_fill_instructions, generate_fill_instructions

    # 1. Load AutoFillConfig for scheme_id / table_scheme_id / batch params
    scheme_id = None
    table_scheme_id = None
    config_result = await db.execute(
        select(AutoFillConfig).where(
            AutoFillConfig.user_id == user_id,
            AutoFillConfig.character_id == character_id,
        )
    )
    config = config_result.scalar_one_or_none()
    if config:
        scheme_id = config.scheme_id
        table_scheme_id = config.table_scheme_id

    # Convert rounds to messages (1 round = 2 messages)
    window = max(2, (config.context_depth if config else 3) * 2)
    step = max(2, (config.update_frequency if config else 1) * 2)

    is_partial = start_from > 0

    # 2. Conditionally clear all memory table records
    if not is_partial:
        await _update_progress(db, job_id, "clearing_tables", 0, 1)
        tables_deleted = await delete_all_character_memory(db, user_id, character_id)
        logger.info("Cleared %d memory records for character %s", tables_deleted, character_id)
    else:
        tables_deleted = 0
        logger.info("Partial table fill rebuild from message %d for character %s", start_from, character_id)

    # Check cancellation after clearing
    if await _check_cancelled(db, job_id):
        return {
            "status": "cancelled",
            "tables_deleted": tables_deleted,
            "instructions_count": 0,
            "instructions_applied": 0,
            "instructions_failed": 0,
            "batches_total": 0,
            "batches_processed": 0,
            "cancelled": True,
        }

    # 3. Load all messages sorted by time
    conv_messages = await _load_all_messages(db, user_id, character_id)
    if not conv_messages:
        logger.info("No messages found for character %s, skipping table fill rebuild", character_id)
        return {
            "status": "ok",
            "tables_deleted": tables_deleted,
            "instructions_count": 0,
            "instructions_applied": 0,
            "instructions_failed": 0,
            "batches_total": 0,
            "batches_processed": 0,
        }

    # Flatten and sort all messages by created_at
    all_messages: list[ChatMessage] = []
    for _conv_id, msgs in conv_messages:
        all_messages.extend(msgs)
    all_messages.sort(key=lambda m: m.created_at)

    if is_partial:
        all_messages = all_messages[start_from:]

    if not all_messages:
        return {
            "status": "ok",
            "tables_deleted": tables_deleted,
            "instructions_count": 0,
            "instructions_applied": 0,
            "instructions_failed": 0,
            "batches_total": 0,
            "batches_processed": 0,
        }

    # 4. Calculate batches using the same cadence as auto_fill_if_due.
    N = len(all_messages)
    batches = await _plan_table_fill_batches(N, window, step)

    total_batches = len(batches)
    applied_count = 0
    failed_count = 0
    instructions_count = 0
    batches_processed = 0

    # 5. Loop over batches
    for batch_idx, (batch_start, batch_end) in enumerate(batches):
        # Check cancellation between every batch
        if await _check_cancelled(db, job_id):
            logger.info("Table fill rebuild cancelled at batch %d/%d", batch_idx, total_batches)
            return {
                "status": "cancelled",
                "tables_deleted": tables_deleted,
                "instructions_count": instructions_count,
                "instructions_applied": applied_count,
                "instructions_failed": failed_count,
                "batches_total": total_batches,
                "batches_processed": batches_processed,
                "cancelled": True,
            }

        # Build messages for this batch
        batch_messages = all_messages[batch_start:batch_end]
        messages_for_fill = [
            {"role": m.role, "content": m.content or ""}
            for m in batch_messages
        ]
        batch_source_message_ids = (
            _table_fill_batch_source_message_ids(batch_messages)
            if rust_candidate_write_enabled()
            else []
        )

        await _update_progress(db, job_id, "table_filling", batch_idx, total_batches)

        # Generate fill instructions (one LLM call per batch)
        fill_response = await generate_fill_instructions(
            db,
            user_id,
            character_id,
            context_depth=len(messages_for_fill),
            scheme_id=scheme_id,
            table_scheme_id=table_scheme_id,
            messages_override=messages_for_fill,
        )

        batch_instructions = fill_response.instructions
        instructions_count += len(batch_instructions)

        # Apply instructions for this batch
        if batch_instructions:
            apply_result = await apply_fill_instructions(
                db,
                user_id,
                character_id,
                batch_instructions,
                source_message_ids=batch_source_message_ids or None,
            )
            for r in apply_result.results:
                if r.success:
                    applied_count += 1
                else:
                    failed_count += 1

        batches_processed += 1
        await _update_progress(db, job_id, "table_filling", batch_idx + 1, total_batches)
        logger.debug(
            "Table fill rebuild: batch %d/%d done, %d instructions",
            batch_idx + 1, total_batches, len(batch_instructions),
        )

    # 6. Run rolling compression once at the end
    await _update_progress(db, job_id, "compressing", total_batches, total_batches)
    try:
        compression = await run_compression(db, user_id, character_id)
    except Exception as e:
        logger.warning("Compression failed during table fill rebuild (non-fatal): %s", e)
        compression = {"error": str(e)}

    return {
        "status": _rebuild_result_status(
            failed_count=failed_count,
            compression=compression,
        ),
        "tables_deleted": tables_deleted,
        "instructions_count": instructions_count,
        "instructions_applied": applied_count,
        "instructions_failed": failed_count,
        "batches_total": total_batches,
        "batches_processed": batches_processed,
        "compression": compression,
    }


# ---------------------------------------------------------------------------
# Rebuild: all (vectors + table fill)
# ---------------------------------------------------------------------------


async def rebuild_all(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    job_id: uuid.UUID,
    start_from: int = 0,
) -> dict:
    """Full rebuild: vectors first, then table fill.

    When start_from > 0, both sub-rebuilds run in incremental mode.
    """
    result_vectors = await rebuild_vectors(db, user_id, character_id, job_id, start_from=start_from)
    if result_vectors.get("cancelled"):
        return {
            "status": "cancelled",
            "vectors": result_vectors,
            "cancelled": True,
        }

    result_table = await rebuild_table_fill(db, user_id, character_id, job_id, start_from=start_from)
    if result_table.get("cancelled"):
        return {
            "status": "cancelled",
            "vectors": result_vectors,
            "table_fill": result_table,
            "cancelled": True,
        }

    return {
        "status": (
            "partial_error"
            if "partial_error" in {result_vectors.get("status"), result_table.get("status")}
            else "ok"
        ),
        "vectors": result_vectors,
        "table_fill": result_table,
    }


# ---------------------------------------------------------------------------
# Estimate
# ---------------------------------------------------------------------------


async def get_rebuild_estimate(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
) -> dict:
    """Return rebuild cost estimate: conversation count, message count, and batch info.

    Only counts active conversations with non-deleted, active-branch messages.
    Also loads AutoFillConfig to calculate table_fill_batches using the same
    batch formula as rebuild_table_fill (with rounds-to-messages conversion).
    """
    conv_count_result = await db.execute(
        select(func.count(Conversation.id)).where(
            Conversation.user_id == user_id,
            Conversation.character_id == character_id,
            Conversation.status == "active",
        )
    )

    effective_active_message_ids = effective_active_character_message_ids_query(
        user_id,
        character_id,
    )
    msg_count_result = await db.execute(
        select(func.count(effective_active_message_ids.c.id))
    )

    # Load AutoFillConfig for batch calculation
    config_result = await db.execute(
        select(AutoFillConfig).where(
            AutoFillConfig.user_id == user_id,
            AutoFillConfig.character_id == character_id,
        )
    )
    config = config_result.scalar_one_or_none()
    context_depth = config.context_depth if config else 3
    update_frequency = config.update_frequency if config else 1

    # Convert rounds to messages for batch calculation
    window = max(2, context_depth * 2)
    step = max(2, update_frequency * 2)

    msg_count = msg_count_result.scalar() or 0
    table_fill_batches = len(await _plan_table_fill_batches(msg_count, window, step))

    return {
        "conversation_count": conv_count_result.scalar() or 0,
        "message_count": msg_count,
        "context_depth": context_depth,
        "update_frequency": update_frequency,
        "table_fill_batches": table_fill_batches,
    }


# ---------------------------------------------------------------------------
# TaskIQ entry point
# ---------------------------------------------------------------------------


@broker.task
async def memory_rebuild_task(
    user_id: str,
    character_id: str,
    job_id: str,
    mode: str,
    start_from: int = 0,
) -> dict:
    """Background task entry point for memory rebuild.

    Receives string IDs (TaskIQ serialization), converts to UUIDs,
    and dispatches to the appropriate rebuild function based on mode.
    When start_from > 0, runs in incremental mode without clearing existing data.
    """
    settings = get_settings()
    if (
        mode == MemoryRebuildMode.VECTORS
        and not settings.PYTHON_MEMORY_REBUILD_VECTORS_WORKER_ENABLED
    ):
        return {
            "status": "skipped",
            "reason": "python_memory_rebuild_vectors_worker_disabled",
        }
    if mode in (MemoryRebuildMode.TABLE_FILL, MemoryRebuildMode.ALL) and not (
        settings.PYTHON_MEMORY_REBUILD_WORKER_ENABLED
    ):
        return {
            "status": "skipped",
            "reason": "python_memory_rebuild_worker_disabled",
        }

    uid = uuid.UUID(user_id)
    cid = uuid.UUID(character_id)
    jid = uuid.UUID(job_id)

    async with async_session() as db:
        if not await _begin_rebuild_job(db, jid):
            state = await _load_rebuild_job_state(db, jid)
            if state is None:
                logger.error("Rebuild job %s not found", jid)
                return {"status": "error", "error": "Job not found"}
            if state[0] == JobStatus.CANCELLED:
                result = {
                    "status": "cancelled",
                    "cancelled": True,
                    "discarded": False,
                }
                if not await _persist_cancelled_rebuild_result(db, jid, result):
                    raise RuntimeError(
                        f"Rebuild job {jid} changed state while recording cancellation"
                    )
                return result
            logger.error(
                "Rebuild job %s cannot start from status %s",
                jid,
                state[0],
            )
            return {
                "status": "error",
                "error": f"Job is not pending (status: {state[0]})",
            }

        try:
            if mode == MemoryRebuildMode.VECTORS:
                result = await rebuild_vectors(db, uid, cid, jid, start_from=start_from)
            elif mode == MemoryRebuildMode.TABLE_FILL:
                result = await rebuild_table_fill(db, uid, cid, jid, start_from=start_from)
            elif mode == MemoryRebuildMode.ALL:
                result = await rebuild_all(db, uid, cid, jid, start_from=start_from)
            else:
                raise ValueError(f"Unknown rebuild mode: {mode}")

            # If cancelled mid-execution, the status is already set by the user;
            # just persist the partial result. Check for discard-cancel.
            if result.get("cancelled"):
                cancelled_result = await _finalize_cancelled_rebuild(
                    db,
                    jid,
                    uid,
                    cid,
                    result,
                )
                if cancelled_result is None:
                    raise RuntimeError(
                        f"Rebuild job {jid} returned cancellation without cancelled state"
                    )
                logger.info("Rebuild job %s cancelled with partial result", jid)
                return cancelled_result

            if not await _complete_rebuild_job(db, jid, result):
                cancelled_result = await _finalize_cancelled_rebuild(
                    db,
                    jid,
                    uid,
                    cid,
                    result,
                )
                if cancelled_result is None:
                    raise RuntimeError(
                        f"Rebuild job {jid} changed state before completion"
                    )
                logger.info("Rebuild job %s was cancelled during final phase", jid)
                return cancelled_result

            logger.info("Rebuild job %s completed: %s", jid, result)
            return result

        except Exception as e:
            logger.exception("Rebuild task failed for job %s", jid)
            try:
                await db.rollback()
                update_result = await db.execute(
                    update(AsyncJob)
                    .where(
                        AsyncJob.id == jid,
                        AsyncJob.status.in_([JobStatus.PENDING, JobStatus.RUNNING]),
                    )
                    .values(
                        status=JobStatus.FAILED,
                        error_message=str(e)[:500],
                    )
                )
                if update_result.rowcount == 1:
                    await db.commit()
                else:
                    await db.rollback()
            except Exception:
                logger.exception("Failed to update job %s status to failed", jid)
            return {"status": "error", "error": str(e)}
