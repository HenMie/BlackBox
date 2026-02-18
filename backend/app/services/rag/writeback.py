from __future__ import annotations

import json
import json as _json
import logging
import uuid

from sqlalchemy import select

from app.db import async_session
from app.models.conversation import Message
from app.models.vector import ChatMemoryVector
from app.services.rag.chunker import chunk_by_turns
from app.services.rag.embedding import embed_texts
from app.services.rag.scorer import score_importance
from app.services.rag.compressor import run_compression
from app.taskiq_broker import broker

logger = logging.getLogger(__name__)


async def _set_progress(
    user_id: str, message_id: str, step: str, status: str, detail: dict | None = None,
) -> None:
    """Write writeback progress to Redis. Silently fails if Redis is unavailable."""
    try:
        from app.redis import redis_client
        key = f"memory_writeback:{user_id}:{message_id}"
        value = _json.dumps({"step": step, "status": status, "detail": detail or {}})
        await redis_client.setex(key, 120, value)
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


@broker.task
async def memory_writeback_task(
    user_id: str,
    character_id: str,
    conversation_id: str,
    message_ids: list[str],
) -> dict:
    """Async task: chunk recent messages → embed → store vectors → compress rolling fields.

    Called after a chat response completes with write=true.
    """
    uid = uuid.UUID(user_id)
    cid = uuid.UUID(character_id)
    conv_id = uuid.UUID(conversation_id)
    progress_msg_id = message_ids[-1] if message_ids else ""

    async with async_session() as db:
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
        # Load the specified messages (skip soft-deleted ones to prevent
        # creating memory records for messages deleted before writeback runs)
        stmt = (
            select(Message)
            .where(
                Message.id.in_([uuid.UUID(mid) for mid in message_ids]),
                Message.is_deleted == False,  # noqa: E712
            )
            .order_by(Message.created_at)
        )
        result = await db.execute(stmt)
        messages = list(result.scalars().all())

        if not messages:
            await _finish_progress(
                user_id,
                progress_msg_id,
                "skipped",
                {"reason": "no_messages"},
            )
            return {"status": "no_messages"}

        if not progress_msg_id:
            progress_msg_id = str(messages[-1].id)

        # Chunk the messages
        await _set_progress(user_id, progress_msg_id, "chunking", "running")
        chunks = chunk_by_turns(messages)
        if not chunks:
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
        await _set_progress(user_id, progress_msg_id, "chunking", "completed", {"chunk_count": len(chunks)})

        # Embed all chunk texts
        texts = [c.text for c in chunks]
        await _set_progress(user_id, progress_msg_id, "embedding", "running")
        try:
            vectors = await embed_texts(db, uid, cid, texts)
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
            importance = score_importance(chunk.text)
            # Extract source message IDs from chunk metadata
            chunk_source_ids = chunk.metadata.get("message_ids")
            record = ChatMemoryVector(
                user_id=uid,
                character_id=cid,
                content=chunk.text,
                embedding=vector,
                source_type="chat",
                importance=importance,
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
                source_message_ids=message_ids,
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

        # Generate chat summary if enough turns have passed
        await _set_progress(user_id, progress_msg_id, "summarizing", "running")
        summary_result = None
        summary_status = "skipped"
        try:
            from app.services.rag.summarizer import generate_summary_if_due

            summary_result = await generate_summary_if_due(
                db, uid, cid, conv_id, message_ids,
            )
            summary_status = "completed" if summary_result else "skipped"
        except Exception as e:
            logger.warning("Summary generation failed (non-fatal): %s", e)
            summary_status = "error"
            has_error = True
        summary_detail = {"updated": bool(summary_result)}
        if summary_status == "error":
            summary_detail["error"] = "summary_failed"
        await _set_progress(user_id, progress_msg_id, "summarizing", summary_status, summary_detail)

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
            "summary": summary_result,
        }
