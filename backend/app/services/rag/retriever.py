from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.vector import ChatMemoryVector


async def retrieve(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    query_vector: list[float],
    *,
    top_k: int = 5,
    max_distance: float = 0.85,
    source_type: str | None = None,
    user_profile_id: uuid.UUID | None = None,
) -> list[ChatMemoryVector]:
    """Retrieve the most relevant memory chunks via cosine similarity.

    Filters by user_id + character_id (uses idx_cmv_user_char index).
    Optionally filters by user_profile_id for multi-profile isolation.
    Optionally filters by max_distance (cosine distance threshold, default 0.85)
    and source_type.
    Returns up to top_k results ordered by similarity (ascending distance).
    """
    distance = ChatMemoryVector.embedding.cosine_distance(query_vector)

    stmt = (
        select(ChatMemoryVector)
        .where(
            ChatMemoryVector.user_id == user_id,
            ChatMemoryVector.character_id == character_id,
        )
        .order_by(distance)
        .limit(top_k)
    )

    if max_distance < 1.0:
        stmt = stmt.where(distance <= max_distance)

    if source_type:
        stmt = stmt.where(ChatMemoryVector.source_type == source_type)
    if user_profile_id is not None:
        stmt = stmt.where(ChatMemoryVector.user_profile_id == user_profile_id)

    result = await db.execute(stmt)
    return list(result.scalars().all())


def format_retrieved_context(chunks: list[ChatMemoryVector]) -> str:
    """Format retrieved chunks into a text block for prompt injection."""
    if not chunks:
        return ""
    lines = []
    for chunk in chunks:
        lines.append(f"- {chunk.content}")
    return "\n".join(lines)
