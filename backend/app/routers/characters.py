import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import get_current_user
from app.models.ai_character import AICharacter
from app.models.user import User
from app.schemas.character import (
    CharacterCreate,
    CharacterResponse,
    CharacterUpdate,
    DEFAULT_DIARY_AUTO_RULE,
    DEFAULT_MOMENT_AUTO_RULE,
    MEMORY_RECALL_CONFIG_DEFAULTS,
)
from app.schemas.memory import MemoryToggleUpdate
from app.services.rust_candidate_write import (
    CandidateWriteClientError,
    apply_candidate_character_memory_toggle_patch,
    build_candidate_character_memory_recall_create_payload,
    build_candidate_character_memory_recall_response_payload,
    build_candidate_character_memory_recall_update_payload,
    build_candidate_character_write_create_defaults_payload,
    build_candidate_character_write_update_defaults_payload,
    materialize_candidate_character_not_found_detail,
    preflight_candidate_character_create,
    preflight_candidate_character_delete,
    preflight_candidate_character_update,
    rust_candidate_write_enabled,
)
from app.services.character import (
    validate_template_bindings,
    validate_scheme_bindings,
    fill_default_scheme_ids,
)
from app.services.prompt_defaults import (
    ensure_default_prompt_templates,
    ensure_default_prompt_schemes,
)
from app.services.table_fill import ensure_default_fill_scheme, upsert_auto_fill_config
from app.services.table_scheme import ensure_default_scheme

router = APIRouter(prefix="/api/v1/characters", tags=["characters"])
logger = logging.getLogger(__name__)


def _raise_character_control_plane_error(err: CandidateWriteClientError) -> None:
    detail = None
    if isinstance(err.body, dict):
        detail = err.body.get("error") or err.body.get("detail")
    raise HTTPException(
        status_code=err.status_code or status.HTTP_502_BAD_GATEWAY,
        detail=detail or str(err),
    )


def _validate_character_http_error_detail(
    payload: dict[str, object],
    *,
    error_message: str,
) -> tuple[int, str]:
    status_code = payload.get("status_code")
    detail = payload.get("detail")
    if not isinstance(status_code, int) or not isinstance(detail, str):
        raise CandidateWriteClientError(
            error_message,
            status_code=502,
            body={"error": error_message},
        )
    return status_code, detail


async def _materialize_character_not_found_detail() -> tuple[int, str]:
    payload = await materialize_candidate_character_not_found_detail()
    return _validate_character_http_error_detail(
        payload,
        error_message="Rust character not-found response validation failed",
    )


async def _raise_character_not_found() -> None:
    if rust_candidate_write_enabled():
        try:
            status_code, detail = await _materialize_character_not_found_detail()
        except CandidateWriteClientError as err:
            _raise_character_control_plane_error(err)
        raise HTTPException(status_code=status_code, detail=detail)
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Ai Character not found",
    )


async def _load_owned_character_or_404(
    *,
    db: AsyncSession,
    character_id: uuid.UUID,
    user_id: uuid.UUID,
) -> AICharacter:
    result = await db.execute(
        select(AICharacter).where(AICharacter.id == character_id, AICharacter.user_id == user_id)
    )
    character = result.scalar_one_or_none()
    if character is None:
        await _raise_character_not_found()
    return character


def _build_character_response(
    character: AICharacter,
    *,
    memory_recall_config: dict | None = None,
) -> CharacterResponse:
    response = CharacterResponse.model_validate(character)
    if memory_recall_config is None:
        return response
    return CharacterResponse.model_validate(
        {
            **response.model_dump(),
            "memory_recall_config": memory_recall_config,
        }
    )


@router.post("", response_model=CharacterResponse, status_code=status.HTTP_201_CREATED)
async def create_character(
    body: CharacterCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Ensure default schemes exist, then auto-fill missing scheme IDs
    try:
        await ensure_default_prompt_templates(db, user.id)
        await ensure_default_prompt_schemes(db, user.id)
    except CandidateWriteClientError as err:
        _raise_character_control_plane_error(err)

    create_data = body.model_dump()
    if rust_candidate_write_enabled():
        try:
            create_data.update(
                await build_candidate_character_write_create_defaults_payload(
                    request_payload=create_data,
                )
            )
            create_data["memory_recall_config"] = await build_candidate_character_memory_recall_create_payload(
                memory_recall_config=create_data.get("memory_recall_config"),
            )
            await preflight_candidate_character_create(
                user_id=user.id,
                create_fields=list(create_data.keys()),
            )
        except CandidateWriteClientError as err:
            _raise_character_control_plane_error(err)
    else:
        if create_data.get("diary_auto_rule") is None:
            create_data["diary_auto_rule"] = DEFAULT_DIARY_AUTO_RULE
        if create_data.get("moment_auto_rule") is None:
            create_data["moment_auto_rule"] = DEFAULT_MOMENT_AUTO_RULE
        if create_data.get("memory_recall_config") is None:
            create_data["memory_recall_config"] = {**MEMORY_RECALL_CONFIG_DEFAULTS}
    await fill_default_scheme_ids(db, user.id, create_data)
    await validate_template_bindings(db, user.id, create_data)
    await validate_scheme_bindings(db, user.id, create_data)

    character = AICharacter(
        user_id=user.id,
        name=create_data["name"],
        avatar_url=create_data.get("avatar_url"),
        embedding_model=create_data.get("embedding_model"),
        embedding_dim=create_data.get("embedding_dim", 4096),
        prompt_template_id=create_data.get("prompt_template_id"),
        diary_template_id=create_data.get("diary_template_id"),
        moment_template_id=create_data.get("moment_template_id"),
        chat_scheme_id=create_data.get("chat_scheme_id"),
        diary_scheme_id=create_data.get("diary_scheme_id"),
        moment_scheme_id=create_data.get("moment_scheme_id"),
        diary_enabled=create_data.get("diary_enabled", True),
        diary_auto_rule=create_data.get("diary_auto_rule", DEFAULT_DIARY_AUTO_RULE),
        moment_enabled=create_data.get("moment_enabled", True),
        moment_auto_rule=create_data.get("moment_auto_rule", DEFAULT_MOMENT_AUTO_RULE),
        memory_recall_config=create_data.get("memory_recall_config", MEMORY_RECALL_CONFIG_DEFAULTS),
    )
    db.add(character)
    await db.commit()
    await db.refresh(character)

    # Auto-create AutoFillConfig with default fill scheme and table scheme
    try:
        fill_scheme = await ensure_default_fill_scheme(db, user.id)
        table_scheme = await ensure_default_scheme(db, user.id)
        await upsert_auto_fill_config(
            db, user.id, character.id,
            enabled=True,
            scheme_id=fill_scheme.id,
            table_scheme_id=table_scheme.id,
        )
    except Exception:
        logger.warning("Failed to auto-create fill config for character %s", character.id)

    return _build_character_response(character)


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
    character = await _load_owned_character_or_404(
        db=db,
        character_id=character_id,
        user_id=user.id,
    )
    if rust_candidate_write_enabled():
        try:
            memory_recall_config = await build_candidate_character_memory_recall_response_payload(
                stored_memory_recall_config=character.memory_recall_config,
            )
        except CandidateWriteClientError as err:
            _raise_character_control_plane_error(err)
        return _build_character_response(
            character,
            memory_recall_config=memory_recall_config,
        )
    return character


@router.patch("/{character_id}", response_model=CharacterResponse)
async def update_character(
    character_id: uuid.UUID,
    body: CharacterUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    character = await _load_owned_character_or_404(
        db=db,
        character_id=character_id,
        user_id=user.id,
    )

    update_data = body.model_dump(exclude_unset=True)
    if rust_candidate_write_enabled():
        try:
            update_data.update(
                await build_candidate_character_write_update_defaults_payload(
                    request_payload=body.model_dump(exclude_unset=True),
                )
            )
            recall_payload = await build_candidate_character_memory_recall_update_payload(
                request_payload=body.model_dump(exclude_unset=True),
            )
            await preflight_candidate_character_update(
                user_id=user.id,
                character_id=character_id,
                update_fields=list(update_data.keys()),
            )
        except CandidateWriteClientError as err:
            _raise_character_control_plane_error(err)
        if "memory_recall_config" in update_data:
            if recall_payload is None:
                update_data.pop("memory_recall_config", None)
            else:
                update_data["memory_recall_config"] = recall_payload
    else:
        if "diary_auto_rule" in update_data and update_data["diary_auto_rule"] is None:
            update_data["diary_auto_rule"] = DEFAULT_DIARY_AUTO_RULE
        if "moment_auto_rule" in update_data and update_data["moment_auto_rule"] is None:
            update_data["moment_auto_rule"] = DEFAULT_MOMENT_AUTO_RULE
        if "memory_recall_config" in update_data and update_data["memory_recall_config"] is None:
            update_data["memory_recall_config"] = {**MEMORY_RECALL_CONFIG_DEFAULTS}
    await validate_template_bindings(db, user.id, update_data)
    await validate_scheme_bindings(db, user.id, update_data)

    for key, value in update_data.items():
        setattr(character, key, value)

    await db.commit()
    await db.refresh(character)
    if rust_candidate_write_enabled():
        try:
            memory_recall_config = await build_candidate_character_memory_recall_response_payload(
                stored_memory_recall_config=character.memory_recall_config,
            )
        except CandidateWriteClientError as err:
            _raise_character_control_plane_error(err)
        return _build_character_response(
            character,
            memory_recall_config=memory_recall_config,
        )
    return character


@router.delete("/{character_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_character(
    character_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    character = await _load_owned_character_or_404(
        db=db,
        character_id=character_id,
        user_id=user.id,
    )
    if rust_candidate_write_enabled():
        try:
            await preflight_candidate_character_delete(
                user_id=user.id,
                character_id=character_id,
            )
        except CandidateWriteClientError as err:
            _raise_character_control_plane_error(err)
    await db.delete(character)
    await db.commit()


@router.patch("/{character_id}/memory-toggles", response_model=CharacterResponse)
async def update_memory_toggles(
    character_id: uuid.UUID,
    body: MemoryToggleUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    character = await _load_owned_character_or_404(
        db=db,
        character_id=character_id,
        user_id=user.id,
    )
    if rust_candidate_write_enabled():
        try:
            toggle_state = await apply_candidate_character_memory_toggle_patch(
                current_state={
                    "memory_recall_enabled": character.memory_recall_enabled,
                    "memory_write_enabled": character.memory_write_enabled,
                    "memory_recall_visible_in_chat": character.memory_recall_visible_in_chat,
                    "memory_write_visible_in_chat": character.memory_write_visible_in_chat,
                },
                patch=body.model_dump(exclude_unset=True),
            )
        except CandidateWriteClientError as err:
            _raise_character_control_plane_error(err)

        character.memory_recall_enabled = toggle_state["memory_recall_enabled"]
        character.memory_write_enabled = toggle_state["memory_write_enabled"]
        character.memory_recall_visible_in_chat = toggle_state["memory_recall_visible_in_chat"]
        character.memory_write_visible_in_chat = toggle_state["memory_write_visible_in_chat"]
    else:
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
