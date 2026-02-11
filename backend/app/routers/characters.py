import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import get_current_user
from app.models.ai_character import AICharacter
from app.models.prompt import PromptTemplate
from app.models.prompt_scheme import PromptScheme
from app.models.user import User
from app.schemas.character import CharacterCreate, CharacterResponse, CharacterUpdate
from app.schemas.memory import MemoryToggleUpdate

router = APIRouter(prefix="/api/v1/characters", tags=["characters"])

_TEMPLATE_SCOPE_MAP = {
    "prompt_template_id": "chat",
    "diary_template_id": "diary",
    "moment_template_id": "moment",
}

_SCHEME_SCOPE_MAP = {
    "chat_scheme_id": "chat",
    "diary_scheme_id": "diary",
    "moment_scheme_id": "moment",
}


async def _validate_template_bindings(
    db: AsyncSession, user_id: uuid.UUID, data: dict,
) -> None:
    """Validate that template IDs exist, belong to user, and match expected scope."""
    for field, expected_scope in _TEMPLATE_SCOPE_MAP.items():
        tid = data.get(field)
        if tid is not None:
            result = await db.execute(
                select(PromptTemplate).where(
                    PromptTemplate.id == tid,
                    PromptTemplate.user_id == user_id,
                    PromptTemplate.scope == expected_scope,
                )
            )
            if not result.scalar_one_or_none():
                raise HTTPException(400, f"Invalid {expected_scope} prompt template")


async def _validate_scheme_bindings(
    db: AsyncSession, user_id: uuid.UUID, data: dict,
) -> None:
    for field, expected_scope in _SCHEME_SCOPE_MAP.items():
        sid = data.get(field)
        if sid is not None:
            result = await db.execute(
                select(PromptScheme).where(
                    PromptScheme.id == sid,
                    PromptScheme.user_id == user_id,
                    PromptScheme.scope == expected_scope,
                )
            )
            if not result.scalar_one_or_none():
                raise HTTPException(400, f"Invalid {expected_scope} prompt scheme")


@router.post("", response_model=CharacterResponse, status_code=status.HTTP_201_CREATED)
async def create_character(
    body: CharacterCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    create_data = body.model_dump()
    await _validate_template_bindings(db, user.id, create_data)
    await _validate_scheme_bindings(db, user.id, create_data)

    character = AICharacter(
        user_id=user.id,
        name=body.name,
        avatar_url=body.avatar_url,
        persona=body.persona,
        embedding_model=body.embedding_model,
        embedding_dim=body.embedding_dim,
        prompt_template_id=body.prompt_template_id,
        diary_template_id=body.diary_template_id,
        moment_template_id=body.moment_template_id,
        chat_scheme_id=body.chat_scheme_id,
        diary_scheme_id=body.diary_scheme_id,
        moment_scheme_id=body.moment_scheme_id,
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
    await _validate_template_bindings(db, user.id, update_data)
    await _validate_scheme_bindings(db, user.id, update_data)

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
    if body.memory_recall_visible_in_chat is not None:
        character.memory_recall_visible_in_chat = body.memory_recall_visible_in_chat
    if body.memory_write_visible_in_chat is not None:
        character.memory_write_visible_in_chat = body.memory_write_visible_in_chat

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
