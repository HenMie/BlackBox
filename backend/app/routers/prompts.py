"""Prompt template & block CRUD + preview API."""
from __future__ import annotations

import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, or_
from sqlalchemy.exc import IntegrityError, ProgrammingError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import get_current_user
from app.models.ai_character import AICharacter
from app.models.prompt import PromptBlock, PromptTemplate
from app.models.prompt_scheme import PromptScheme
from app.models.user import User
from app.shortcuts import get_or_404
from app.schemas.character import CharacterResponse
from app.schemas.prompt import (
    BlockCreate,
    BlockReorder,
    BlockResponse,
    BlockUpdate,
    RenderPreviewRequest,
    RenderPreviewResponse,
    RenderedBlock as RenderedBlockSchema,
    TemplateCreate,
    TemplateResponse,
    TemplateUpdate,
    TemplateWithBlocksResponse,
    VariableCatalogResponse,
    VariableNamespaceResponse,
    VariableParameterResponse,
    VariableResponse,
)
from app.services.prompt import (
    assemble_prompt_with_segments,
)
from app.services.model_config import get_accessible_model_preset
from app.services.rust_candidate_write import (
    CandidateWriteClientError,
    get_candidate_prompt_variable_catalog,
    materialize_candidate_prompt_block_not_found_detail,
    materialize_candidate_prompt_template_not_found_detail,
    rust_candidate_write_enabled,
)
from app.services.prompt_defaults import (
    check_template_not_default,
    ensure_default_prompt_templates,
    patch_default_template_blocks,
)
from app.services.prompt_metrics import summarize_text_metrics
from app.services.prompt_variables import build_system_time_context, get_variable_definitions
from app.services.user_profile import load_user_profile_context

router = APIRouter(prefix="/api/v1/prompts", tags=["prompts"])
logger = logging.getLogger(__name__)


def _raise_prompts_control_plane_error(err: CandidateWriteClientError) -> None:
    detail = None
    if isinstance(err.body, dict):
        detail = err.body.get("error") or err.body.get("detail")
    raise HTTPException(
        status_code=err.status_code or status.HTTP_502_BAD_GATEWAY,
        detail=detail or str(err),
    )


def _validate_prompt_http_error_detail(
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


async def _materialize_prompt_block_not_found_detail() -> tuple[int, str]:
    payload = await materialize_candidate_prompt_block_not_found_detail()
    return _validate_prompt_http_error_detail(
        payload,
        error_message="Rust prompt block not-found response validation failed",
    )


async def _materialize_prompt_template_not_found_detail() -> tuple[int, str]:
    payload = await materialize_candidate_prompt_template_not_found_detail()
    return _validate_prompt_http_error_detail(
        payload,
        error_message="Rust prompt template not-found response validation failed",
    )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _get_owned_template_or_404(
    db: AsyncSession,
    *,
    template_id: uuid.UUID,
    user_id: uuid.UUID,
) -> PromptTemplate:
    try:
        return await get_or_404(db, PromptTemplate, id=template_id, user_id=user_id)
    except HTTPException as err:
        if err.status_code != status.HTTP_404_NOT_FOUND or not rust_candidate_write_enabled():
            raise
        try:
            status_code, detail = await _materialize_prompt_template_not_found_detail()
        except CandidateWriteClientError as control_plane_err:
            _raise_prompts_control_plane_error(control_plane_err)
        raise HTTPException(status_code=status_code, detail=detail) from err

async def _get_block(
    db: AsyncSession, user_id: uuid.UUID, block_id: uuid.UUID,
) -> tuple[PromptBlock, bool]:
    """Return (block, is_default) where is_default comes from the parent template."""
    result = await db.execute(
        select(PromptBlock, PromptTemplate.is_default)
        .join(PromptTemplate, PromptBlock.template_id == PromptTemplate.id)
        .where(PromptBlock.id == block_id, PromptTemplate.user_id == user_id)
    )
    row = result.one_or_none()
    if not row:
        if rust_candidate_write_enabled():
            try:
                status_code, detail = await _materialize_prompt_block_not_found_detail()
            except CandidateWriteClientError as err:
                _raise_prompts_control_plane_error(err)
            raise HTTPException(status_code=status_code, detail=detail)
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Block not found")
    return row[0], row[1]


async def _load_blocks(db: AsyncSession, template_id: uuid.UUID) -> list[PromptBlock]:
    result = await db.execute(
        select(PromptBlock)
        .where(PromptBlock.template_id == template_id)
        .order_by(PromptBlock.order_no)
    )
    return list(result.scalars().all())


async def _count_template_bindings(
    db: AsyncSession,
    user_id: uuid.UUID,
) -> dict[uuid.UUID, int]:
    """按作用域统计模板绑定次数（scheme 优先，legacy 兜底）。"""
    scheme_map_result = await db.execute(
        select(PromptScheme.id, PromptScheme.template_id).where(
            PromptScheme.user_id == user_id
        )
    )
    scheme_to_template: dict[uuid.UUID, uuid.UUID] = {
        sid: tid
        for sid, tid in scheme_map_result.all()
        if sid is not None and tid is not None
    }

    bind_result = await db.execute(
        select(
            AICharacter.prompt_template_id,
            AICharacter.diary_template_id,
            AICharacter.moment_template_id,
            AICharacter.chat_scheme_id,
            AICharacter.diary_scheme_id,
            AICharacter.moment_scheme_id,
        ).where(AICharacter.user_id == user_id)
    )

    count_map: dict[uuid.UUID, int] = {}
    for row in bind_result.all():
        legacy_tids = row[:3]
        scheme_ids = row[3:]

        for idx in range(3):
            scheme_id = scheme_ids[idx]
            if scheme_id is not None:
                tid = scheme_to_template.get(scheme_id)
                if tid is not None:
                    count_map[tid] = count_map.get(tid, 0) + 1
                continue

            legacy_tid = legacy_tids[idx]
            if legacy_tid is not None:
                count_map[legacy_tid] = count_map.get(legacy_tid, 0) + 1

    return count_map


async def _build_preview_context(
    db: AsyncSession,
    user: User,
    template: PromptTemplate,
    request_character_id: uuid.UUID | None,
) -> dict[str, dict[str, str]]:
    """Build a preview-only context with values that can be fetched immediately."""
    context: dict[str, dict[str, str]] = {
        "system": build_system_time_context(user.timezone),
    }
    system = context["system"]

    effective_character_id = request_character_id or template.character_id
    if effective_character_id:
        result = await db.execute(
            select(AICharacter).where(
                AICharacter.id == effective_character_id,
                AICharacter.user_id == user.id,
            )
        )
        character = result.scalar_one_or_none()
        if character:
            system["character_name"] = character.name

    # user.*
    user_ctx = await load_user_profile_context(db, user.id)
    context["user"] = {
        "username": user_ctx.get("username", ""),
        "persona": user_ctx.get("persona", ""),
        "signature": user_ctx.get("signature", ""),
        "birthday": user_ctx.get("birthday", ""),
    }
    return context


def _merge_preview_variables(
    context: dict[str, dict[str, str]],
    input_variables: dict[str, str],
) -> None:
    """Merge manually provided preview variables into nested context mapping."""
    for key, value in input_variables.items():
        namespace, sep, var_key = key.partition(".")
        if not sep or not namespace or not var_key:
            continue
        context.setdefault(namespace, {})[var_key] = value


async def _resolve_preview_token_context(
    db: AsyncSession,
    user_id: uuid.UUID,
    template: PromptTemplate,
) -> dict[str, str | None]:
    if template.model_preset_id is None:
        return {}

    preset = await get_accessible_model_preset(
        db,
        user_id=user_id,
        preset_id=template.model_preset_id,
    )
    return {
        "provider": preset.provider,
        "model": preset.model_name,
        "base_url": preset.base_url,
    }


# ---------------------------------------------------------------------------
# 9.1 Template CRUD
# ---------------------------------------------------------------------------

@router.post("/templates", response_model=TemplateResponse, status_code=status.HTTP_201_CREATED)
async def create_template(
    body: TemplateCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if body.character_id is not None:
        await get_or_404(
            db,
            AICharacter,
            id=body.character_id,
            user_id=user.id,
        )
    if body.model_preset_id is not None:
        await get_accessible_model_preset(
            db,
            user_id=user.id,
            preset_id=body.model_preset_id,
        )

    tpl = PromptTemplate(
        user_id=user.id,
        character_id=body.character_id,
        name=body.name,
        scope=body.scope,
        model_preset_id=body.model_preset_id,
        temperature=body.temperature,
        top_p=body.top_p,
        max_tokens=body.max_tokens,
        reasoning_effort=body.reasoning_effort,
        enable_thinking=body.enable_thinking,
    )
    db.add(tpl)
    await db.commit()
    await db.refresh(tpl)
    return tpl


@router.get("/templates", response_model=list[TemplateResponse])
async def list_templates(
    scope: str | None = None,
    character_id: uuid.UUID | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(PromptTemplate).where(PromptTemplate.user_id == user.id)
    if scope:
        stmt = stmt.where(PromptTemplate.scope == scope)
    if character_id:
        stmt = stmt.where(PromptTemplate.character_id == character_id)
    stmt = stmt.order_by(PromptTemplate.created_at)

    # Always ensure defaults exist (cheap: only checks existence, no blocks repair)
    try:
        await ensure_default_prompt_templates(db, user.id)
    except CandidateWriteClientError as err:
        _raise_prompts_control_plane_error(err)

    result = await db.execute(stmt)
    templates = result.scalars().all()

    # Compute bound_character_count for each template
    if templates:
        count_map = await _count_template_bindings(db, user.id)

        response = []
        for t in templates:
            data = TemplateResponse.model_validate(t)
            data.bound_character_count = count_map.get(t.id, 0)
            response.append(data)
        return response

    return templates


@router.get("/templates/{template_id}", response_model=TemplateWithBlocksResponse)
async def get_template(
    template_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    tpl = await _get_owned_template_or_404(db, template_id=template_id, user_id=user.id)

    # Self-heal: repair drifted blocks on default templates
    try:
        await patch_default_template_blocks(db, tpl)
    except CandidateWriteClientError as err:
        _raise_prompts_control_plane_error(err)

    blocks = await _load_blocks(db, tpl.id)

    count_map = await _count_template_bindings(db, user.id)
    bound_count = count_map.get(tpl.id, 0)

    resp = TemplateWithBlocksResponse.model_validate(tpl)
    resp.bound_character_count = bound_count
    resp.blocks = [BlockResponse.model_validate(b) for b in blocks]
    return resp


_DEFAULT_TEMPLATE_ALLOWED_FIELDS = {
    "model_preset_id", "temperature", "top_p", "max_tokens",
    "reasoning_effort", "enable_thinking",
}


@router.patch("/templates/{template_id}", response_model=TemplateResponse)
async def update_template(
    template_id: uuid.UUID,
    body: TemplateUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    tpl = await _get_owned_template_or_404(db, template_id=template_id, user_id=user.id)
    update_data = body.model_dump(exclude_unset=True)

    if tpl.is_default:
        blocked = set(update_data) - _DEFAULT_TEMPLATE_ALLOWED_FIELDS
        if blocked:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Cannot modify default template fields: {', '.join(sorted(blocked))}",
            )

    next_character_id = update_data.get(
        "character_id",
        tpl.character_id,
    )
    if next_character_id is not None:
        await get_or_404(
            db,
            AICharacter,
            id=next_character_id,
            user_id=user.id,
        )

    next_model_preset_id = update_data.get(
        "model_preset_id",
        tpl.model_preset_id,
    )
    if next_model_preset_id is not None:
        await get_accessible_model_preset(
            db,
            user_id=user.id,
            preset_id=next_model_preset_id,
        )

    for key, value in update_data.items():
        setattr(tpl, key, value)

    await db.commit()
    await db.refresh(tpl)
    return tpl


@router.delete("/templates/{template_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_template(
    template_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    tpl = await _get_owned_template_or_404(db, template_id=template_id, user_id=user.id)
    try:
        check_template_not_default(tpl)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot delete default template")
    await db.delete(tpl)
    await db.commit()


@router.post(
    "/templates/{template_id}/duplicate",
    response_model=TemplateWithBlocksResponse,
    status_code=status.HTTP_201_CREATED,
)
async def duplicate_template(
    template_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Deep-copy a template and all its blocks."""
    src = await _get_owned_template_or_404(db, template_id=template_id, user_id=user.id)
    if src.model_preset_id is not None:
        await get_accessible_model_preset(
            db,
            user_id=user.id,
            preset_id=src.model_preset_id,
        )
    src_blocks = await _load_blocks(db, src.id)

    new_tpl = PromptTemplate(
        user_id=user.id,
        character_id=None,
        name=f"{src.name} (副本)",
        scope=src.scope,
        model_preset_id=src.model_preset_id,
        temperature=src.temperature,
        top_p=src.top_p,
        max_tokens=src.max_tokens,
        reasoning_effort=src.reasoning_effort,
        enable_thinking=src.enable_thinking,
    )
    db.add(new_tpl)
    await db.flush()

    new_blocks = []
    for b in src_blocks:
        nb = PromptBlock(
            template_id=new_tpl.id,
            role=b.role,
            title=b.title,
            content=b.content,
            enabled=b.enabled,
            order_no=b.order_no,
        )
        db.add(nb)
        new_blocks.append(nb)

    await db.commit()
    await db.refresh(new_tpl)
    for nb in new_blocks:
        await db.refresh(nb)

    resp = TemplateWithBlocksResponse.model_validate(new_tpl)
    resp.bound_character_count = 0
    resp.blocks = [BlockResponse.model_validate(nb) for nb in new_blocks]
    return resp


# ---------------------------------------------------------------------------
# Bound characters query
# ---------------------------------------------------------------------------

@router.get(
    "/templates/{template_id}/bound-characters",
    response_model=list[CharacterResponse],
)
async def get_bound_characters(
    template_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Return all characters that have this template bound (any scope FK)."""
    await _get_owned_template_or_404(db, template_id=template_id, user_id=user.id)
    result = await db.execute(
        select(AICharacter).where(
            AICharacter.user_id == user.id,
            or_(
                AICharacter.prompt_template_id == template_id,
                AICharacter.diary_template_id == template_id,
                AICharacter.moment_template_id == template_id,
            ),
        )
    )
    bound = list(result.scalars().all())

    scheme_result = await db.execute(
        select(AICharacter)
        .join(
            PromptScheme,
            or_(
                AICharacter.chat_scheme_id == PromptScheme.id,
                AICharacter.diary_scheme_id == PromptScheme.id,
                AICharacter.moment_scheme_id == PromptScheme.id,
            ),
        )
        .where(
            AICharacter.user_id == user.id,
            PromptScheme.template_id == template_id,
        )
    )
    for c in scheme_result.scalars().all():
        if all(existing.id != c.id for existing in bound):
            bound.append(c)

    return bound


# ---------------------------------------------------------------------------
# 9.2 Block CRUD + Reorder
# ---------------------------------------------------------------------------

@router.post(
    "/templates/{template_id}/blocks",
    response_model=BlockResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_block(
    template_id: uuid.UUID,
    body: BlockCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    tpl = await _get_owned_template_or_404(db, template_id=template_id, user_id=user.id)
    try:
        check_template_not_default(tpl)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot modify default template")
    block = PromptBlock(
        template_id=template_id,
        role=body.role,
        title=body.title,
        content=body.content,
        enabled=body.enabled,
        order_no=body.order_no,
        priority=0,
    )
    db.add(block)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid block payload",
        )
    except ProgrammingError:
        await db.rollback()
        logger.exception("Failed to create prompt block because schema is out of date")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database schema is outdated, please run migrations",
        )
    except SQLAlchemyError:
        await db.rollback()
        logger.exception("Failed to create prompt block")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create block",
        )
    await db.refresh(block)
    return block


@router.get("/templates/{template_id}/blocks", response_model=list[BlockResponse])
async def list_blocks(
    template_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _get_owned_template_or_404(db, template_id=template_id, user_id=user.id)
    return await _load_blocks(db, template_id)


@router.patch("/blocks/{block_id}", response_model=BlockResponse)
async def update_block(
    block_id: uuid.UUID,
    body: BlockUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    block, is_default = await _get_block(db, user.id, block_id)
    if is_default:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot modify default template")
    for key, value in body.model_dump(exclude_unset=True).items():
        setattr(block, key, value)
    await db.commit()
    await db.refresh(block)
    return block


@router.delete("/blocks/{block_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_block(
    block_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    block, is_default = await _get_block(db, user.id, block_id)
    if is_default:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot modify default template")
    await db.delete(block)
    await db.commit()


@router.post("/templates/{template_id}/blocks/reorder", response_model=list[BlockResponse])
async def reorder_blocks(
    template_id: uuid.UUID,
    body: BlockReorder,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    tpl = await _get_owned_template_or_404(db, template_id=template_id, user_id=user.id)
    try:
        check_template_not_default(tpl)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot modify default template")
    blocks = await _load_blocks(db, template_id)
    block_map = {b.id: b for b in blocks}

    for order, bid in enumerate(body.block_ids):
        if bid not in block_map:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Block {bid} does not belong to this template",
            )
        block_map[bid].order_no = order

    await db.commit()
    return await _load_blocks(db, template_id)


# ---------------------------------------------------------------------------
# 9.6 Preview API
# ---------------------------------------------------------------------------

@router.post("/render-preview", response_model=RenderPreviewResponse)
async def render_preview(
    body: RenderPreviewRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    tpl = await _get_owned_template_or_404(db, template_id=body.template_id, user_id=user.id)
    token_context = await _resolve_preview_token_context(db, user.id, tpl)
    blocks = await _load_blocks(db, tpl.id)
    context = await _build_preview_context(
        db=db,
        user=user,
        template=tpl,
        request_character_id=body.character_id,
    )
    _merge_preview_variables(context, body.variables)

    rendered = assemble_prompt_with_segments(blocks, context=context)
    metrics = summarize_text_metrics(
        (b.content for b in rendered),
        provider=token_context.get("provider"),
        model=token_context.get("model"),
        base_url=token_context.get("base_url"),
    )

    return RenderPreviewResponse(
        rendered_blocks=[
            RenderedBlockSchema(
                block_id=b.block_id,
                role=b.role,
                title=b.title,
                content=b.content,
                segments=[
                    {
                        "text": segment.text,
                        "kind": segment.kind,
                        "full_key": segment.full_key,
                    }
                    for segment in (b.segments or [])
                ],
            )
            for b in rendered
        ],
        total_chars=metrics.char_count,
        total_token_estimate=metrics.token_estimate,
    )


# ---------------------------------------------------------------------------
# Variable catalog API
# ---------------------------------------------------------------------------

# Namespace description i18n keys
_NS_DESCRIPTION_KEYS: dict[str, str] = {
    "system": "variables.ns.system",
    "user": "variables.ns.user",
    "api": "variables.ns.api",
    "memory": "variables.ns.memory",
    "chat": "variables.ns.chat",
}


@router.get("/variables", response_model=VariableCatalogResponse)
async def list_variables(
    scope: str | None = None,
    _user: User = Depends(get_current_user),
):
    """Return the variable catalog for the frontend variable picker."""
    if rust_candidate_write_enabled():
        try:
            return await get_candidate_prompt_variable_catalog()
        except CandidateWriteClientError as err:
            _raise_prompts_control_plane_error(err)

    definitions = get_variable_definitions(scope)

    # Group by namespace
    ns_map: dict[str, list[VariableResponse]] = {}
    for vd in definitions:
        var_resp = VariableResponse(
            key=vd.key,
            full_key=vd.full_key,
            description_key=vd.description_key,
            scopes=list(vd.scopes),
            parameters=[
                VariableParameterResponse(
                    name=p.name,
                    type=p.type,
                    default=p.default,
                    description_key=p.description_key,
                    min_value=p.min_value,
                    max_value=p.max_value,
                )
                for p in vd.parameters
            ] if vd.parameters else None,
        )
        ns_map.setdefault(vd.namespace, []).append(var_resp)

    namespaces = [
        VariableNamespaceResponse(
            namespace=ns,
            description_key=_NS_DESCRIPTION_KEYS.get(ns, f"variables.ns.{ns}"),
            variables=variables,
        )
        for ns, variables in ns_map.items()
    ]

    return VariableCatalogResponse(namespaces=namespaces)
