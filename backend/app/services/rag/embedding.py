from __future__ import annotations

import asyncio
import logging
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.embedding import validate_and_lock_embedding_dim
from app.services.llm.gateway import ModelPolicy
from app.services.token_usage_runtime import merge_usage_infos, safe_record_usage

logger = logging.getLogger(__name__)

EMBED_MAX_RETRIES = 3
EMBED_RETRY_BASE_DELAY = 2.0


async def _embed_with_retry(adapter, text: str, max_retries: int = EMBED_MAX_RETRIES):
    """Call adapter.embed with exponential backoff retry for transient errors."""
    last_exc: Exception | None = None
    for attempt in range(max_retries):
        try:
            return await adapter.embed(text)
        except Exception as e:
            last_exc = e
            err_msg = str(e).lower()
            is_transient = any(kw in err_msg for kw in (
                "connection", "timeout", "temporarily", "503", "429",
                "rate limit", "retry", "unreachable",
            ))
            if not is_transient or attempt == max_retries - 1:
                raise
            delay = EMBED_RETRY_BASE_DELAY * (2 ** attempt)
            logger.warning(
                "Embedding attempt %d/%d failed (%s), retrying in %.1fs",
                attempt + 1, max_retries, e, delay,
            )
            await asyncio.sleep(delay)
    raise last_exc  # unreachable, but keeps type checker happy


async def embed_text(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    text: str,
) -> list[float]:
    """Embed a text string using the user's configured embedding provider.

    On first call for a character, locks the embedding dimension.
    Subsequent calls validate dimension consistency.
    """
    adapter = await ModelPolicy.resolve(db, user_id, "embedding")
    resp = await _embed_with_retry(adapter, text)
    vector = resp.vector

    await validate_and_lock_embedding_dim(
        db,
        character_id,
        embedding_dim=len(vector),
        embedding_model=adapter.model,
    )
    await safe_record_usage(
        db,
        user_id,
        resp.usage,
        task_type="embedding",
    )

    return vector


async def embed_texts(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    texts: list[str],
) -> list[list[float]]:
    """Embed multiple texts concurrently, validating dimension on first result."""
    if not texts:
        return []

    adapter = await ModelPolicy.resolve(db, user_id, "embedding")

    # Concurrently embed all texts with retry
    results = await asyncio.gather(
        *(_embed_with_retry(adapter, text) for text in texts)
    )

    # Validate dimension using the first result
    await validate_and_lock_embedding_dim(
        db,
        character_id,
        embedding_dim=len(results[0].vector),
        embedding_model=adapter.model,
    )
    await safe_record_usage(
        db,
        user_id,
        merge_usage_infos((result.usage for result in results), task_type="embedding"),
        task_type="embedding",
    )

    return [r.vector for r in results]
