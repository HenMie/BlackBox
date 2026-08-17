from __future__ import annotations

import json as _json
import logging
import uuid

from sqlalchemy import select

from app.config import get_settings
from app.db import async_session
from app.models.ai_character import AICharacter
from app.models.conversation import Conversation, ChatMessage
from app.models.vector import ChatMemoryVector
from app.services.rag.chunker import chunk_by_turns
from app.services.rag.embedding import embed_texts
from app.services.rag.compressor import run_compression
from app.services.rag.writeback_source import load_effective_writeback_messages
from app.services.rag.writeback_validation import validate_embedding_vector_count
from app.services.rust_candidate_write import (
    execute_candidate_memory_writeback,
    plan_candidate_memory_table_fill_finalize,
    rust_candidate_write_enabled,
    write_candidate_memory_writeback_progress,
)
from app.services.user_profile import load_user_profile_context
from app.taskiq_broker import broker

logger = logging.getLogger(__name__)


def _map_execute_status_to_done_status(status: str) -> str:
    return "error" if status in {"partial_error", "embedding_error", "error"} else "completed"


async def _set_progress(
    user_id: str, message_id: str, step: str, status: str, detail: dict | None = None,
) -> None:
    """Write writeback progress to Redis key + publish to Pub/Sub channel.

    The key is used as a fallback snapshot (e.g. if the SSE subscriber
    connects after a step completes). The Pub/Sub channel drives real-time
    SSE push so the frontend never needs to poll.
    """
    if rust_candidate_write_enabled():
        try:
            user_uuid = uuid.UUID(user_id)
            message_uuid = uuid.UUID(message_id)
        except (ValueError, TypeError):
            user_uuid = None
            message_uuid = None
        if user_uuid is not None and message_uuid is not None:
            try:
                await write_candidate_memory_writeback_progress(
                    user_id=user_uuid,
                    message_id=message_uuid,
                    step=step,
                    status=status,
                    detail=detail,
                )
                return
            except Exception as exc:
                logger.warning(
                    "Rust writeback progress tracking failed (non-fatal): %s",
                    exc,
                )
                return

    payload = _json.dumps({"step": step, "status": status, "detail": detail or {}})
    try:
        from app.redis import redis_client
        key = f"memory_writeback:{user_id}:{message_id}"
        await redis_client.setex(key, 120, payload)
        channel = f"writeback_progress:{user_id}:{message_id}"
        await redis_client.publish(channel, payload)
    except Exception:
        pass  # Non-fatal: progress tracking is best-effort


async def _finish_progress(
    user_id: str,
    message_id: str,
    status: str,
    detail: dict | None = None,
) -> None:
    await _set_progress(user_id, message_id, "done", status, detail)


async def _is_rebuild_in_progress(db, character_id: uuid.UUID) -> bool:
    """Check if a memory rebuild job is active for this character."""
    from app.models.token_usage import AsyncJob
    from sqlalchemy import text as _text
    result = await db.execute(
        select(AsyncJob.id)
        .where(
            AsyncJob.job_type == "memory_rebuild",
            AsyncJob.status.in_(["pending", "running"]),
            _text("payload->>'character_id' = :cid").bindparams(cid=str(character_id)),
        )
        .limit(1)
    )
    return result.scalar_one_or_none() is not None


def _parse_optional_uuid(raw_id: str | None) -> uuid.UUID | None:
    if not raw_id:
        return None
    try:
        return uuid.UUID(raw_id)
    except (ValueError, TypeError):
        return None


def _fallback_table_fill_finalize_plan(
    *,
    execute_status: str,
    chunks_stored: int,
    error: str | None,
    auto_fill_updated: bool,
    auto_fill_error: bool,
) -> dict:
    auto_fill_step_status = (
        "error" if auto_fill_error else "completed" if auto_fill_updated else "skipped"
    )
    auto_fill_detail = {"updated": auto_fill_updated}
    if auto_fill_error:
        auto_fill_detail["error"] = "auto_fill_failed"

    has_error = auto_fill_error or execute_status in {
        "partial_error",
        "embedding_error",
        "error",
    }
    if error:
        has_error = True

    done_detail = {"chunks_stored": chunks_stored}
    if error:
        done_detail["error"] = error

    return {
        "auto_fill_step_status": auto_fill_step_status,
        "done_status": "error" if has_error else _map_execute_status_to_done_status(execute_status),
        "result_status": "partial_error" if has_error else "ok",
        "auto_fill_detail": auto_fill_detail,
        "done_detail": done_detail,
    }


async def _plan_table_fill_finalize_progress(
    *,
    execute_status: str,
    chunks_stored: int,
    error: str | None,
    auto_fill_updated: bool,
    auto_fill_error: bool,
    progress_message_id: str | None,
) -> dict:
    fallback = _fallback_table_fill_finalize_plan(
        execute_status=execute_status,
        chunks_stored=chunks_stored,
        error=error,
        auto_fill_updated=auto_fill_updated,
        auto_fill_error=auto_fill_error,
    )
    if not rust_candidate_write_enabled():
        return fallback

    try:
        payload = await plan_candidate_memory_table_fill_finalize(
            execute_status=execute_status,
            chunks_stored=chunks_stored,
            error=error,
            auto_fill_updated=auto_fill_updated,
            auto_fill_error=auto_fill_error,
            progress_message_id=_parse_optional_uuid(progress_message_id),
        )
    except Exception as exc:
        logger.warning("Rust table-fill finalize plan failed (non-fatal): %s", exc)
        return fallback

    required = {
        "auto_fill_step_status",
        "done_status",
        "result_status",
        "auto_fill_detail",
        "done_detail",
    }
    if (
        not isinstance(payload, dict)
        or not required.issubset(payload)
        or not isinstance(payload["auto_fill_detail"], dict)
        or not isinstance(payload["done_detail"], dict)
    ):
        logger.warning("Rust table-fill finalize plan returned malformed payload (non-fatal)")
        return fallback
    return payload


async def _resolve_profile_id(
    db,
    conv_id: uuid.UUID,
    profile_id: uuid.UUID | None,
) -> uuid.UUID | None:
    if profile_id is not None:
        return profile_id
    result = await db.execute(
        select(Conversation.user_profile_id).where(Conversation.id == conv_id)
    )
    value = result.scalar_one_or_none()
    return value if isinstance(value, uuid.UUID) else None


async def _build_speaker_labels(
    db,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    profile_id: uuid.UUID | None,
) -> dict[str, str]:
    labels: dict[str, str] = {}
    user_ctx = await load_user_profile_context(db, user_id, profile_id)
    username_raw = user_ctx.get("username")
    username = username_raw.strip() if isinstance(username_raw, str) else ""
    if username:
        labels["user"] = username

    result = await db.execute(
        select(AICharacter.name).where(
            AICharacter.id == character_id,
            AICharacter.user_id == user_id,
        )
    )
    name_raw = result.scalar_one_or_none()
    character_name = name_raw.strip() if isinstance(name_raw, str) else ""
    if character_name:
        labels["assistant"] = character_name
    return labels


@broker.task
async def memory_writeback_task(
    user_id: str,
    character_id: str,
    conversation_id: str,
    message_ids: list[str],
    user_profile_id: str | None = None,
) -> dict:
    """Async task: chunk recent messages → embed → store vectors → compress rolling fields.

    Called after a chat response completes with write=true.
    """
    settings = get_settings()
    if not settings.PYTHON_MEMORY_WRITEBACK_WORKER_ENABLED:
        return {
            "status": "skipped",
            "reason": "python_memory_writeback_worker_disabled",
        }

    uid = uuid.UUID(user_id)
    cid = uuid.UUID(character_id)
    conv_id = uuid.UUID(conversation_id)
    profile_id = _parse_optional_uuid(user_profile_id)
    progress_msg_id = message_ids[-1] if message_ids else ""

    async with async_session() as db:
        candidate_write_active = rust_candidate_write_enabled()

        if candidate_write_active:
            execute_result = await execute_candidate_memory_writeback(
                user_id=uid,
                character_id=cid,
                conversation_id=conv_id,
                message_ids=[uuid.UUID(mid) for mid in message_ids],
                user_profile_id=profile_id,
            )
            prepared_progress_message_id = _parse_optional_uuid(
                execute_result.get("progress_message_id")
            )
            if prepared_progress_message_id is not None:
                progress_msg_id = str(prepared_progress_message_id)

            status = str(execute_result.get("status") or "error")
            if status in {"skipped_rebuild_in_progress", "no_messages", "no_chunks"}:
                return {"status": status}

            return {
                "status": status,
                "chunks_stored": int(execute_result.get("chunks_stored", 0)),
                "compression": execute_result.get("compression"),
                "auto_fill": None,
                **({"error": execute_result["error"]} if execute_result.get("error") else {}),
            }
        else:
            # Skip writeback if a memory rebuild is in progress for this character
            if await _is_rebuild_in_progress(db, cid):
                logger.info("Skipping writeback: rebuild in progress for character %s", cid)
                await _finish_progress(
                    user_id,
                    progress_msg_id,
                    "skipped",
                    {"reason": "rebuild_in_progress"},
                )
                return {"status": "skipped_rebuild_in_progress"}
            messages = await load_effective_writeback_messages(
                db,
                user_id=uid,
                character_id=cid,
                conversation_id=conv_id,
                message_ids=[uuid.UUID(mid) for mid in message_ids],
            )

            if not messages:
                await _finish_progress(
                    user_id,
                    progress_msg_id,
                    "skipped",
                    {"reason": "no_messages"},
                )
                return {"status": "no_messages"}

            progress_msg_id = str(messages[-1].id)

            active_profile_id = await _resolve_profile_id(db, conv_id, profile_id)
            speaker_labels = await _build_speaker_labels(db, uid, cid, active_profile_id)

        # The remaining path below is Python-owned fallback execution.
        # Candidate-write mode returns early after Rust execute materialization.
        await _set_progress(user_id, progress_msg_id, "chunking", "running")
        chunks = chunk_by_turns(messages, speaker_labels=speaker_labels)
        effective_source_message_ids = [str(message.id) for message in messages]
        chunk_count = len(chunks)

        if chunk_count == 0:
            await _set_progress(
                user_id,
                progress_msg_id,
                "chunking",
                "skipped",
                {"reason": "no_chunks"},
            )
            await _finish_progress(
                user_id,
                progress_msg_id,
                "skipped",
                {"reason": "no_chunks"},
            )
            return {"status": "no_chunks"}
        await _set_progress(
            user_id,
            progress_msg_id,
            "chunking",
            "completed",
            {"chunk_count": chunk_count},
        )

        # Embed all chunk texts
        texts = [chunk.text for chunk in chunks]
        await _set_progress(user_id, progress_msg_id, "embedding", "running")
        try:
            vectors = await embed_texts(db, uid, cid, texts)
            validate_embedding_vector_count(
                expected=len(chunks),
                actual=len(vectors),
            )
        except Exception as e:
            logger.error("Embedding failed in writeback: %s", e)
            await _set_progress(
                user_id,
                progress_msg_id,
                "embedding",
                "error",
                {"error": type(e).__name__},
            )
            await _finish_progress(
                user_id,
                progress_msg_id,
                "error",
                {"reason": "embedding_error", "error": type(e).__name__},
            )
            return {"status": "embedding_error", "error": str(e)}
        await _set_progress(user_id, progress_msg_id, "embedding", "completed", {"vector_count": len(vectors)})

        # Store vectors in chat_memory_vectors
        await _set_progress(user_id, progress_msg_id, "storing", "running")
        stored = 0
        for chunk, vector in zip(chunks, vectors):
            # Extract source message IDs from chunk metadata
            chunk_source_ids = chunk.metadata.get("message_ids")
            if active_profile_id:
                chunk.metadata["user_profile_id"] = str(active_profile_id)
            record = ChatMemoryVector(
                user_id=uid,
                character_id=cid,
                user_profile_id=active_profile_id,
                content=chunk.text,
                embedding=vector,
                source_type="chat",
                chunk_metadata=chunk.metadata_json(),
                source_message_ids=chunk_source_ids,
            )
            db.add(record)
            stored += 1

        await db.commit()
        await _set_progress(user_id, progress_msg_id, "storing", "completed", {"stored_count": stored})

        has_error = False

        # Run rolling compression on memory tables
        await _set_progress(user_id, progress_msg_id, "compressing", "running")
        try:
            compression_result = await run_compression(db, uid, cid)
            await _set_progress(
                user_id,
                progress_msg_id,
                "compressing",
                "completed",
            )
        except Exception as e:
            logger.warning("Compression failed (non-fatal): %s", e)
            compression_result = {"error": str(e)}
            has_error = True
            await _set_progress(
                user_id,
                progress_msg_id,
                "compressing",
                "error",
                {"error": type(e).__name__},
            )

        # Auto table fill (if configured)
        await _set_progress(user_id, progress_msg_id, "auto_filling", "running")
        fill_result = None
        auto_fill_status = "skipped"
        try:
            from app.services.table_fill import auto_fill_if_due
            fill_result = await auto_fill_if_due(
                db, uid, cid, conv_id,
                source_message_ids=effective_source_message_ids,
            )
            auto_fill_status = "completed" if fill_result else "skipped"
        except Exception as e:
            logger.warning("Auto fill failed (non-fatal): %s", e)
            auto_fill_status = "error"
            has_error = True
        auto_fill_detail = {"updated": bool(fill_result)}
        if auto_fill_status == "error":
            auto_fill_detail["error"] = "auto_fill_failed"
        await _set_progress(user_id, progress_msg_id, "auto_filling", auto_fill_status, auto_fill_detail)

        done_status = "error" if has_error else "completed"
        await _finish_progress(
            user_id,
            progress_msg_id,
            done_status,
            {"chunks_stored": stored},
        )

        return {
            "status": "ok" if not has_error else "partial_error",
            "chunks_stored": stored,
            "compression": compression_result,
            "auto_fill": fill_result,
        }


@broker.task
async def memory_writeback_finalize_task(
    user_id: str,
    character_id: str,
    conversation_id: str,
    message_ids: list[str],
    execute_result: dict,
    user_profile_id: str | None = None,
) -> dict:
    """Opt-in rollback compatibility after Rust consumer execution.

    Rust owns the default dequeue + execute + due auto-fill finalize path.
    This Python TaskIQ task is kept for explicit rollback/manual legacy payload
    compatibility when PYTHON_MEMORY_WRITEBACK_FINALIZE_WORKER_ENABLED=true.
    """
    settings = get_settings()
    if not settings.PYTHON_MEMORY_WRITEBACK_FINALIZE_WORKER_ENABLED:
        return {
            "status": "skipped",
            "reason": "python_memory_writeback_finalize_worker_disabled",
        }

    uid = uuid.UUID(user_id)
    cid = uuid.UUID(character_id)
    conv_id = uuid.UUID(conversation_id)
    progress_msg_id = message_ids[-1] if message_ids else ""
    status = str(execute_result.get("status") or "error")
    chunks_stored = int(execute_result.get("chunks_stored", 0))
    compression = execute_result.get("compression")
    error = execute_result.get("error")

    prepared_progress_message_id = _parse_optional_uuid(
        execute_result.get("progress_message_id")
    )
    if prepared_progress_message_id is not None:
        progress_msg_id = str(prepared_progress_message_id)

    if status in {"skipped_rebuild_in_progress", "no_messages", "no_chunks"}:
        done_status = "skipped"
        await _finish_progress(
            user_id,
            progress_msg_id,
            done_status,
            {"reason": status},
        )
        return {"status": status}

    if status in {"embedding_error", "error"}:
        await _finish_progress(
            user_id,
            progress_msg_id,
            "error",
            {
                "chunks_stored": chunks_stored,
                **({"error": error} if error else {}),
            },
        )
        return {
            "status": status,
            "chunks_stored": chunks_stored,
            "compression": compression,
            "auto_fill": None,
            **({"error": error} if error else {}),
        }

    async with async_session() as db:
        await _set_progress(user_id, progress_msg_id, "auto_filling", "running")
        fill_result = None
        auto_fill_status = "skipped"
        try:
            from app.services.table_fill import auto_fill_if_due

            fill_result = await auto_fill_if_due(
                db,
                uid,
                cid,
                conv_id,
                source_message_ids=message_ids,
            )
            auto_fill_status = "completed" if fill_result else "skipped"
        except Exception as exc:
            logger.warning("Auto fill failed (non-fatal): %s", exc)
            auto_fill_status = "error"

        plan = await _plan_table_fill_finalize_progress(
            execute_status=status,
            chunks_stored=chunks_stored,
            error=error,
            auto_fill_updated=bool(fill_result),
            auto_fill_error=auto_fill_status == "error",
            progress_message_id=progress_msg_id,
        )
        await _set_progress(
            user_id,
            progress_msg_id,
            "auto_filling",
            str(plan["auto_fill_step_status"]),
            plan["auto_fill_detail"],
        )

        await _finish_progress(
            user_id,
            progress_msg_id,
            str(plan["done_status"]),
            plan["done_detail"],
        )

        return {
            "status": str(plan["result_status"]),
            "chunks_stored": chunks_stored,
            "compression": compression,
            "auto_fill": fill_result,
            **({"error": error} if error else {}),
        }
