import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ai_character import AICharacter


def _validate_character_http_error_detail(
    payload: dict[str, object],
    *,
    error_message: str,
) -> str:
    from app.services.rust_candidate_write import CandidateWriteClientError

    status_code = payload.get("status_code")
    detail = payload.get("detail")
    if not isinstance(status_code, int) or not isinstance(detail, str):
        raise CandidateWriteClientError(
            error_message,
            status_code=502,
            body={"error": error_message},
        )
    return detail


def _candidate_write_enabled() -> bool:
    from app.services.rust_candidate_write import rust_candidate_write_enabled

    return rust_candidate_write_enabled()


async def _materialize_character_not_found_detail() -> str:
    from app.services.rust_candidate_write import materialize_candidate_character_not_found_detail

    payload = await materialize_candidate_character_not_found_detail()
    return _validate_character_http_error_detail(
        payload,
        error_message="Rust character not-found response validation failed",
    )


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
        if _candidate_write_enabled():
            detail = await _materialize_character_not_found_detail()
            raise HTTPException(status_code=404, detail=detail)
        raise HTTPException(status_code=404, detail="Ai Character not found")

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
