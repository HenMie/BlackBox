"""Prompt template & block CRUD + preview API."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, or_, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import get_current_user
from app.models.ai_character import AICharacter
from app.models.prompt import PromptBlock, PromptTemplate
from app.models.user import User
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
)
from app.services.prompt import (
    assemble_prompt,
    estimate_tokens,
)

router = APIRouter(prefix="/api/v1/prompts", tags=["prompts"])


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _get_user_template(
    db: AsyncSession, user_id: uuid.UUID, template_id: uuid.UUID,
) -> PromptTemplate:
    result = await db.execute(
        select(PromptTemplate).where(
            PromptTemplate.id == template_id,
            PromptTemplate.user_id == user_id,
        )
    )
    tpl = result.scalar_one_or_none()
    if not tpl:
        raise HTTPException(status_code=404, detail="Template not found")
    return tpl


async def _get_block(
    db: AsyncSession, user_id: uuid.UUID, block_id: uuid.UUID,
) -> PromptBlock:
    result = await db.execute(
        select(PromptBlock)
        .join(PromptTemplate, PromptBlock.template_id == PromptTemplate.id)
        .where(PromptBlock.id == block_id, PromptTemplate.user_id == user_id)
    )
    block = result.scalar_one_or_none()
    if not block:
        raise HTTPException(status_code=404, detail="Block not found")
    return block


async def _load_blocks(db: AsyncSession, template_id: uuid.UUID) -> list[PromptBlock]:
    result = await db.execute(
        select(PromptBlock)
        .where(PromptBlock.template_id == template_id)
        .order_by(PromptBlock.order_no)
    )
    return list(result.scalars().all())


# ---------------------------------------------------------------------------
# 9.1 Template CRUD
# ---------------------------------------------------------------------------

@router.post("/templates", response_model=TemplateResponse, status_code=status.HTTP_201_CREATED)
async def create_template(
    body: TemplateCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # If activating, deactivate other templates in the same scope+character
    if body.is_active:
        await _deactivate_scope(db, user.id, body.scope, body.character_id)

    tpl = PromptTemplate(
        user_id=user.id,
        character_id=body.character_id,
        name=body.name,
        scope=body.scope,
        is_active=body.is_active,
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
    result = await db.execute(stmt)
    templates = result.scalars().all()

    # Compute bound_character_count for each template
    if templates:
        bind_stmt = select(
            AICharacter.prompt_template_id,
            AICharacter.diary_template_id,
            AICharacter.moment_template_id,
        ).where(AICharacter.user_id == user.id)
        bind_result = await db.execute(bind_stmt)
        bind_rows = bind_result.all()

        count_map: dict[uuid.UUID, int] = {}
        for row in bind_rows:
            for tid in row:
                if tid is not None:
                    count_map[tid] = count_map.get(tid, 0) + 1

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
    tpl = await _get_user_template(db, user.id, template_id)
    blocks = await _load_blocks(db, tpl.id)

    # Count bound characters
    bind_count_result = await db.execute(
        select(func.count(AICharacter.id)).where(
            AICharacter.user_id == user.id,
            or_(
                AICharacter.prompt_template_id == tpl.id,
                AICharacter.diary_template_id == tpl.id,
                AICharacter.moment_template_id == tpl.id,
            ),
        )
    )
    bound_count = bind_count_result.scalar() or 0

    resp = TemplateWithBlocksResponse(
        **{k: getattr(tpl, k) for k in TemplateResponse.model_fields if k != "bound_character_count"},
        bound_character_count=bound_count,
        blocks=[BlockResponse.model_validate(b) for b in blocks],
    )
    return resp


@router.patch("/templates/{template_id}", response_model=TemplateResponse)
async def update_template(
    template_id: uuid.UUID,
    body: TemplateUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    tpl = await _get_user_template(db, user.id, template_id)
    update_data = body.model_dump(exclude_unset=True)

    # Handle is_active: deactivate others in same scope+character
    if update_data.get("is_active"):
        scope = update_data.get("scope", tpl.scope)
        char_id = update_data.get("character_id", tpl.character_id)
        await _deactivate_scope(db, user.id, scope, char_id, exclude_id=tpl.id)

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
    tpl = await _get_user_template(db, user.id, template_id)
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
    src = await _get_user_template(db, user.id, template_id)
    src_blocks = await _load_blocks(db, src.id)

    new_tpl = PromptTemplate(
        user_id=user.id,
        character_id=None,
        name=f"{src.name} (副本)",
        scope=src.scope,
        is_active=False,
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
            priority=b.priority,
        )
        db.add(nb)
        new_blocks.append(nb)

    await db.commit()
    await db.refresh(new_tpl)
    for nb in new_blocks:
        await db.refresh(nb)

    return TemplateWithBlocksResponse(
        **{k: getattr(new_tpl, k) for k in TemplateResponse.model_fields if k != "bound_character_count"},
        bound_character_count=0,
        blocks=[BlockResponse.model_validate(nb) for nb in new_blocks],
    )


async def _deactivate_scope(
    db: AsyncSession,
    user_id: uuid.UUID,
    scope: str,
    character_id: uuid.UUID | None,
    exclude_id: uuid.UUID | None = None,
) -> None:
    """Ensure only one active template per scope+character."""
    stmt = select(PromptTemplate).where(
        PromptTemplate.user_id == user_id,
        PromptTemplate.scope == scope,
        PromptTemplate.is_active == True,  # noqa: E712
    )
    if character_id:
        stmt = stmt.where(PromptTemplate.character_id == character_id)
    else:
        stmt = stmt.where(PromptTemplate.character_id.is_(None))
    if exclude_id:
        stmt = stmt.where(PromptTemplate.id != exclude_id)
    result = await db.execute(stmt)
    for t in result.scalars().all():
        t.is_active = False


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
    await _get_user_template(db, user.id, template_id)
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
    return result.scalars().all()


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
    await _get_user_template(db, user.id, template_id)
    block = PromptBlock(
        template_id=template_id,
        role=body.role,
        title=body.title,
        content=body.content,
        enabled=body.enabled,
        order_no=body.order_no,
        priority=body.priority,
    )
    db.add(block)
    await db.commit()
    await db.refresh(block)
    return block


@router.get("/templates/{template_id}/blocks", response_model=list[BlockResponse])
async def list_blocks(
    template_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _get_user_template(db, user.id, template_id)
    return await _load_blocks(db, template_id)


@router.patch("/blocks/{block_id}", response_model=BlockResponse)
async def update_block(
    block_id: uuid.UUID,
    body: BlockUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    block = await _get_block(db, user.id, block_id)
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
    block = await _get_block(db, user.id, block_id)
    await db.delete(block)
    await db.commit()


@router.post("/templates/{template_id}/blocks/reorder", response_model=list[BlockResponse])
async def reorder_blocks(
    template_id: uuid.UUID,
    body: BlockReorder,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _get_user_template(db, user.id, template_id)
    blocks = await _load_blocks(db, template_id)
    block_map = {b.id: b for b in blocks}

    for order, bid in enumerate(body.block_ids):
        if bid not in block_map:
            raise HTTPException(
                status_code=400,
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
    tpl = await _get_user_template(db, user.id, body.template_id)
    blocks = await _load_blocks(db, tpl.id)

    # Build variable context from user-provided variables
    context: dict[str, dict[str, str]] = {}
    for key, value in body.variables.items():
        parts = key.split(".", 1)
        if len(parts) == 2:
            ns, k = parts
            context.setdefault(ns, {})[k] = value

    rendered = assemble_prompt(blocks, context=context, max_tokens=body.max_tokens)
    total_chars = sum(len(b.content) for b in rendered)
    est_tokens = sum(estimate_tokens(b.content) for b in rendered)
    any_trimmed = any(b.trimmed for b in rendered)

    return RenderPreviewResponse(
        rendered_blocks=[
            RenderedBlockSchema(
                block_id=b.block_id,
                role=b.role,
                title=b.title,
                content=b.content,
                priority=b.priority,
                trimmed=b.trimmed,
            )
            for b in rendered
        ],
        total_chars=total_chars,
        estimated_tokens=est_tokens,
        trimmed=any_trimmed,
    )
