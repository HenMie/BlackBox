import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.constants import PromptScope
from app.db import get_db
from app.deps import get_current_user
from app.models.ai_character import AICharacter
from app.models.prompt import PromptTemplate
from app.models.prompt_scheme import PromptScheme
from app.models.user import User
from app.shortcuts import get_or_404
from app.schemas.character import CharacterResponse
from app.schemas.prompt_scheme import (
    PromptSchemeCreate,
    PromptSchemeResponse,
    PromptSchemeUpdate,
)
from app.services.model_config import get_accessible_model_preset
from app.services.prompt_defaults import (
    check_scheme_not_default,
    ensure_default_prompt_schemes,
    ensure_default_prompt_templates,
)
from app.services.rust_candidate_write import (
    CandidateWriteClientError,
    materialize_candidate_prompt_scheme_not_found_detail,
    rust_candidate_write_enabled,
)

router = APIRouter(prefix="/api/v1/prompt-schemes", tags=["prompt-schemes"])


def _raise_prompt_scheme_control_plane_error(err: CandidateWriteClientError) -> None:
    detail = None
    if isinstance(err.body, dict):
        detail = err.body.get("error") or err.body.get("detail")
    raise HTTPException(
        status_code=err.status_code or status.HTTP_502_BAD_GATEWAY,
        detail=detail or str(err),
    )


def _validate_prompt_scheme_http_error_detail(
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


async def _materialize_prompt_scheme_not_found_detail() -> tuple[int, str]:
    payload = await materialize_candidate_prompt_scheme_not_found_detail()
    return _validate_prompt_scheme_http_error_detail(
        payload,
        error_message="Rust prompt scheme not-found response validation failed",
    )


async def _get_owned_prompt_scheme_or_404(
    db: AsyncSession,
    *,
    scheme_id: uuid.UUID,
    user_id: uuid.UUID,
) -> PromptScheme:
    try:
        return await get_or_404(db, PromptScheme, id=scheme_id, user_id=user_id)
    except HTTPException as err:
        if err.status_code != status.HTTP_404_NOT_FOUND or not rust_candidate_write_enabled():
            raise
        try:
            status_code, detail = await _materialize_prompt_scheme_not_found_detail()
        except CandidateWriteClientError as control_plane_err:
            _raise_prompt_scheme_control_plane_error(control_plane_err)
        raise HTTPException(status_code=status_code, detail=detail) from err


_SCOPE_SCHEME_FIELD_MAP = {
    PromptScope.CHAT: "chat_scheme_id",
    PromptScope.DIARY: "diary_scheme_id",
    PromptScope.MOMENT: "moment_scheme_id",
}


async def _validate_template_scope(
    db: AsyncSession,
    user_id: uuid.UUID,
    scope: str,
    template_id: uuid.UUID | None,
) -> None:
    if template_id is None:
        return
    result = await db.execute(
        select(PromptTemplate).where(
            PromptTemplate.id == template_id,
            PromptTemplate.user_id == user_id,
            PromptTemplate.scope == scope,
        )
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid {scope} prompt template")


async def _build_scheme_response(
    db: AsyncSession,
    user_id: uuid.UUID,
    scheme: PromptScheme,
) -> PromptSchemeResponse:
    scheme_field = _SCOPE_SCHEME_FIELD_MAP[scheme.scope]
    bind_count_result = await db.execute(
        select(func.count(AICharacter.id)).where(
            AICharacter.user_id == user_id,
            getattr(AICharacter, scheme_field) == scheme.id,
        )
    )
    bound_count = bind_count_result.scalar() or 0
    data = PromptSchemeResponse.model_validate(scheme)
    data.bound_character_count = bound_count
    return data


@router.post("", response_model=PromptSchemeResponse, status_code=status.HTTP_201_CREATED)
async def create_prompt_scheme(
    body: PromptSchemeCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _validate_template_scope(db, user.id, body.scope, body.template_id)
    if body.model_preset_id is not None:
        await get_accessible_model_preset(
            db,
            user_id=user.id,
            preset_id=body.model_preset_id,
        )
    scheme = PromptScheme(
        user_id=user.id,
        name=body.name,
        scope=body.scope,
        template_id=body.template_id,
        model_preset_id=body.model_preset_id,
        temperature=body.temperature,
        top_p=body.top_p,
        max_tokens=body.max_tokens,
        reasoning_effort=body.reasoning_effort,
        enable_thinking=body.enable_thinking,
        is_default=False,
    )
    db.add(scheme)
    await db.commit()
    await db.refresh(scheme)
    return await _build_scheme_response(db, user.id, scheme)


@router.get("", response_model=list[PromptSchemeResponse])
async def list_prompt_schemes(
    scope: str | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Auto-create default templates first (schemes depend on them)
    try:
        await ensure_default_prompt_templates(db, user.id)
        await ensure_default_prompt_schemes(db, user.id)
    except CandidateWriteClientError as err:
        _raise_prompt_scheme_control_plane_error(err)

    stmt = select(PromptScheme).where(PromptScheme.user_id == user.id)
    if scope:
        stmt = stmt.where(PromptScheme.scope == scope)
    stmt = stmt.order_by(PromptScheme.created_at)
    result = await db.execute(stmt)
    schemes = list(result.scalars().all())

    if not schemes:
        return []

    responses: list[PromptSchemeResponse] = []
    for scheme in schemes:
        responses.append(await _build_scheme_response(db, user.id, scheme))
    return responses


@router.get("/{scheme_id}", response_model=PromptSchemeResponse)
async def get_prompt_scheme(
    scheme_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    scheme = await _get_owned_prompt_scheme_or_404(db, scheme_id=scheme_id, user_id=user.id)
    return await _build_scheme_response(db, user.id, scheme)


@router.patch("/{scheme_id}", response_model=PromptSchemeResponse)
async def update_prompt_scheme(
    scheme_id: uuid.UUID,
    body: PromptSchemeUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    scheme = await _get_owned_prompt_scheme_or_404(db, scheme_id=scheme_id, user_id=user.id)
    try:
        check_scheme_not_default(scheme)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot modify default scheme")

    update_data = body.model_dump(exclude_unset=True)
    next_scope = update_data.get("scope", scheme.scope)
    next_model_preset_id = update_data.get(
        "model_preset_id",
        scheme.model_preset_id,
    )
    if next_model_preset_id is not None:
        await get_accessible_model_preset(
            db,
            user_id=user.id,
            preset_id=next_model_preset_id,
        )

    if "template_id" in update_data:
        await _validate_template_scope(db, user.id, next_scope, update_data["template_id"])

    if "scope" in update_data and "template_id" not in update_data and scheme.template_id is not None:
        await _validate_template_scope(db, user.id, next_scope, scheme.template_id)

    for key, value in update_data.items():
        setattr(scheme, key, value)

    await db.commit()
    await db.refresh(scheme)
    return await _build_scheme_response(db, user.id, scheme)


@router.delete("/{scheme_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_prompt_scheme(
    scheme_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    scheme = await _get_owned_prompt_scheme_or_404(db, scheme_id=scheme_id, user_id=user.id)
    try:
        check_scheme_not_default(scheme)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot delete default scheme")

    usage_stmt = select(AICharacter.id).where(
        AICharacter.user_id == user.id,
        or_(
            AICharacter.chat_scheme_id == scheme_id,
            AICharacter.diary_scheme_id == scheme_id,
            AICharacter.moment_scheme_id == scheme_id,
        ),
    ).limit(1)
    usage_result = await db.execute(usage_stmt)
    if usage_result.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Prompt scheme is bound by one or more characters",
        )

    await db.delete(scheme)
    await db.commit()


@router.get("/{scheme_id}/bound-characters", response_model=list[CharacterResponse])
async def get_bound_characters(
    scheme_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    scheme = await _get_owned_prompt_scheme_or_404(db, scheme_id=scheme_id, user_id=user.id)
    scheme_field = _SCOPE_SCHEME_FIELD_MAP[scheme.scope]
    result = await db.execute(
        select(AICharacter).where(
            AICharacter.user_id == user.id,
            getattr(AICharacter, scheme_field) == scheme_id,
        )
    )
    return result.scalars().all()
