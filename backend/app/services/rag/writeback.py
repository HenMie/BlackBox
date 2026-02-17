from __future__ import annotations

import json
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

    async with async_session() as db:
        # Skip writeback if a memory rebuild is in progress for this character
        if await _is_rebuild_in_progress(db, cid):
            logger.info("Skipping writeback: rebuild in progress for character %s", cid)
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
            return {"status": "no_messages"}

        # Chunk the messages
        chunks = chunk_by_turns(messages)
        if not chunks:
            return {"status": "no_chunks"}

        # Embed all chunk texts
        texts = [c.text for c in chunks]
        try:
            vectors = await embed_texts(db, uid, cid, texts)
        except Exception as e:
            logger.error("Embedding failed in writeback: %s", e)
            return {"status": "embedding_error", "error": str(e)}

        # Store vectors in chat_memory_vectors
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

        # Run rolling compression on memory tables
        try:
            compression_result = await run_compression(db, uid, cid)
        except Exception as e:
            logger.warning("Compression failed (non-fatal): %s", e)
            compression_result = {"error": str(e)}

        # Auto table fill (if configured)
        fill_result = None
        try:
            from app.services.table_fill import auto_fill_if_due
            fill_result = await auto_fill_if_due(
                db, uid, cid, conv_id,
                source_message_ids=message_ids,
            )
        except Exception as e:
            logger.warning("Auto fill failed (non-fatal): %s", e)

        # Generate chat summary if enough turns have passed
        summary_result = None
        try:
            from app.services.rag.summarizer import generate_summary_if_due

            summary_result = await generate_summary_if_due(
                db, uid, cid, conv_id, message_ids,
            )
        except Exception as e:
            logger.warning("Summary generation failed (non-fatal): %s", e)

        return {
            "status": "ok",
            "chunks_stored": stored,
            "compression": compression_result,
            "auto_fill": fill_result,
            "summary": summary_result,
        }
