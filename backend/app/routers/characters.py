import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import get_current_user
from app.models.ai_character import AICharacter
from app.models.user import User
from app.schemas.character import CharacterCreate, CharacterResponse, CharacterUpdate
from app.schemas.memory import MemoryToggleUpdate

router = APIRouter(prefix="/api/v1/characters", tags=["characters"])


@router.post("", response_model=CharacterResponse, status_code=status.HTTP_201_CREATED)
async def create_character(
    body: CharacterCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    character = AICharacter(
        user_id=user.id,
        name=body.name,
        avatar_url=body.avatar_url,
        persona=body.persona,
        embedding_model=body.embedding_model,
        embedding_dim=body.embedding_dim,
    )
    db.add(character)
    await db.commit()
    await db.refresh(character)
    return character


@router.get("", response_model=list[CharacterResponse])
async def list_characters(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(AICharacter)
        .where(AICharacter.user_id == user.id)
        .order_by(AICharacter.created_at)
    )
    return result.scalars().all()


@router.get("/{character_id}", response_model=CharacterResponse)
async def get_character(
    character_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    character = await _get_user_character(db, user.id, character_id)
    return character


@router.patch("/{character_id}", response_model=CharacterResponse)
async def update_character(
    character_id: uuid.UUID,
    body: CharacterUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    character = await _get_user_character(db, user.id, character_id)

    update_data = body.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(character, key, value)

    await db.commit()
    await db.refresh(character)
    return character


@router.delete("/{character_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_character(
    character_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    character = await _get_user_character(db, user.id, character_id)
    await db.delete(character)
    await db.commit()


@router.patch("/{character_id}/memory-toggles", response_model=CharacterResponse)
async def update_memory_toggles(
    character_id: uuid.UUID,
    body: MemoryToggleUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    character = await _get_user_character(db, user.id, character_id)

    if body.memory_recall_enabled is not None:
        character.memory_recall_enabled = body.memory_recall_enabled
    if body.memory_write_enabled is not None:
        character.memory_write_enabled = body.memory_write_enabled

    await db.commit()
    await db.refresh(character)
    return character


async def _get_user_character(
    db: AsyncSession, user_id: uuid.UUID, character_id: uuid.UUID
) -> AICharacter:
    result = await db.execute(
        select(AICharacter).where(
            AICharacter.id == character_id,
            AICharacter.user_id == user_id,
        )
    )
    character = result.scalar_one_or_none()
    if not character:
        raise HTTPException(status_code=404, detail="Character not found")
    return character
