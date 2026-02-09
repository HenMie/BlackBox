from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.embedding import validate_and_lock_embedding_dim
from app.services.llm.gateway import ModelPolicy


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
    resp = await adapter.embed(text)
    vector = resp.vector

    await validate_and_lock_embedding_dim(
        db,
        character_id,
        embedding_dim=len(vector),
        embedding_model=adapter.model,
    )

    return vector


async def embed_texts(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    texts: list[str],
) -> list[list[float]]:
    """Embed multiple texts, validating dimension on first result."""
    if not texts:
        return []

    adapter = await ModelPolicy.resolve(db, user_id, "embedding")
    vectors: list[list[float]] = []

    for i, text in enumerate(texts):
        resp = await adapter.embed(text)
        if i == 0:
            await validate_and_lock_embedding_dim(
                db,
                character_id,
                embedding_dim=len(resp.vector),
                embedding_model=adapter.model,
            )
        vectors.append(resp.vector)

    return vectors
