import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ai_character import AICharacter


async def validate_and_lock_embedding_dim(
    db: AsyncSession,
    character_id: uuid.UUID,
    embedding_dim: int,
    embedding_model: str | None = None,
) -> None:
    """首次 embedding 时锁定维度，后续调用校验一致性。"""
    result = await db.execute(
        select(AICharacter).where(AICharacter.id == character_id)
    )
    character = result.scalar_one_or_none()
    if not character:
        raise HTTPException(status_code=404, detail="Character not found")

    if character.embedding_model is None:
        # 首次：锁定 embedding 模型和维度
        character.embedding_model = embedding_model
        character.embedding_dim = embedding_dim
        await db.commit()
    elif character.embedding_dim != embedding_dim:
        raise HTTPException(
            status_code=422,
            detail=(
                f"Embedding dimension mismatch: character locked to {character.embedding_dim}, got {embedding_dim}. "
                f"Clear vectors first via DELETE /api/v1/memory/vectors/{character_id}"
            ),
        )
