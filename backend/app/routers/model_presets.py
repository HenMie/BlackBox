import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.constants import PresetType
from app.db import get_db
from app.deps import get_current_user
from app.models.prompt import PromptTemplate
from app.models.provider import ModelPreset
from app.models.user import User
from app.schemas.model_preset import (
    ModelPresetCreate,
    ModelPresetDecryptResponse,
    ModelPresetResponse,
    ModelPresetUpdate,
    ModelPresetValidateResponse,
)
from app.shortcuts import get_or_404
from app.services.crypto import decrypt_api_key, encrypt_api_key, make_key_hint
from app.services.provider_validation import validate_api_key

VALID_PRESET_TYPES = set(PresetType)
EMBEDDING_TYPE_ALIASES = {
    "embed",
    "embeddings",
}
IMAGE_TYPE_ALIASES = {
    "image",
    "images",
    "img",
    "image_gen",
    "imagegen",
    "image_generation",
    "image-generation",
}
TEXT_TYPE_ALIASES = {
    "chat",
    "llm",
    "main_chat",
    "text",
}
RERANK_TYPE_ALIASES = {
    "rerank",
    "reranker",
    "memory_rerank",
}
IMAGE_MODEL_HINTS = (
    "dall-e",
    "dalle",
    "diffusion",
    "stable-diffusion",
    "sdxl",
    "flux",
)

router = APIRouter(prefix="/api/v1/model-presets", tags=["model-presets"])


def _canonicalize_type_label(raw: str | None) -> str | None:
    normalized = (raw or "").strip().lower().replace("-", "_")
    if normalized in VALID_PRESET_TYPES:
        return normalized
    if normalized in EMBEDDING_TYPE_ALIASES:
        return PresetType.EMBEDDING
    if normalized in IMAGE_TYPE_ALIASES:
        return PresetType.IMAGE_GENERATION
    if normalized in TEXT_TYPE_ALIASES:
        return PresetType.TEXT
    if normalized in RERANK_TYPE_ALIASES:
        return PresetType.RERANK
    return None


def _infer_type_from_provider_model(provider: str, model_name: str) -> str:
    provider_key = (provider or "").strip().lower()
    model_key = (model_name or "").strip().lower()

    # 历史上部分 NovelAI 生图预设被写成了 text
    if provider_key == "novelai":
        return PresetType.IMAGE_GENERATION
    if "embedding" in model_key or model_key.startswith("text-embedding"):
        return PresetType.EMBEDDING
    if any(hint in model_key for hint in IMAGE_MODEL_HINTS):
        return PresetType.IMAGE_GENERATION
    return PresetType.TEXT


def _resolve_request_preset_type(raw: str | None) -> str:
    canonical = _canonicalize_type_label(raw)
    if canonical is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid preset_type. Must be one of: {sorted(VALID_PRESET_TYPES)}",
        )
    return canonical


def _canonicalize_stored_preset_type(raw: str | None, provider: str, model_name: str) -> str:
    normalized = (raw or "").strip().lower().replace("-", "_")
    canonical = _canonicalize_type_label(raw)
    if canonical and normalized != PresetType.TEXT:
        return canonical
    return _infer_type_from_provider_model(provider, model_name)


@router.post("", response_model=ModelPresetResponse, status_code=status.HTTP_201_CREATED)
async def create_preset(
    body: ModelPresetCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    preset = ModelPreset(
        user_id=user.id,
        name=body.name,
        provider=body.provider,
        base_url=body.base_url,
        encrypted_key=encrypt_api_key(body.api_key),
        key_hint=make_key_hint(body.api_key),
        model_name=body.model_name,
        preset_type=_resolve_request_preset_type(body.preset_type),
    )
    db.add(preset)
    await db.commit()
    await db.refresh(preset)
    return preset


@router.get("", response_model=list[ModelPresetResponse])
async def list_presets(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    preset_type: str | None = None,
):
    canonical_filter = _resolve_request_preset_type(preset_type) if preset_type is not None else None

    base_stmt = select(ModelPreset).where(ModelPreset.user_id == user.id)
    result = await db.execute(base_stmt.order_by(ModelPreset.created_at))
    presets = result.scalars().all()

    changed = False
    filtered_presets: list[ModelPreset] = []

    for preset in presets:
        canonical_type = _canonicalize_stored_preset_type(
            preset.preset_type,
            preset.provider,
            preset.model_name,
        )
        if preset.preset_type != canonical_type:
            preset.preset_type = canonical_type
            changed = True
        if canonical_filter is None or canonical_type == canonical_filter:
            filtered_presets.append(preset)

    if changed:
        await db.commit()

        refreshed_stmt = base_stmt
        if canonical_filter is not None:
            refreshed_stmt = refreshed_stmt.where(ModelPreset.preset_type == canonical_filter)
        refreshed_result = await db.execute(refreshed_stmt.order_by(ModelPreset.created_at))
        return refreshed_result.scalars().all()

    return filtered_presets


@router.get("/{preset_id}", response_model=ModelPresetResponse)
async def get_preset(
    preset_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    preset = await get_or_404(db, ModelPreset, id=preset_id, user_id=user.id)
    return preset


@router.patch("/{preset_id}", response_model=ModelPresetResponse)
async def update_preset(
    preset_id: uuid.UUID,
    body: ModelPresetUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    preset = await get_or_404(db, ModelPreset, id=preset_id, user_id=user.id)

    if body.name is not None:
        preset.name = body.name
    if body.provider is not None:
        preset.provider = body.provider
    if body.base_url is not None:
        preset.base_url = body.base_url
    if body.api_key is not None:
        preset.encrypted_key = encrypt_api_key(body.api_key)
        preset.key_hint = make_key_hint(body.api_key)
    if body.model_name is not None:
        preset.model_name = body.model_name
    if body.preset_type is not None:
        preset.preset_type = _resolve_request_preset_type(body.preset_type)

    await db.commit()
    await db.refresh(preset)
    return preset


@router.delete("/{preset_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_preset(
    preset_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    preset = await get_or_404(db, ModelPreset, id=preset_id, user_id=user.id)

    # Check if any PromptTemplate references this preset
    ref_result = await db.execute(
        select(PromptTemplate.id).where(
            PromptTemplate.model_preset_id == preset_id,
        ).limit(1)
    )
    if ref_result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Preset is referenced by one or more prompt templates",
        )

    await db.delete(preset)
    await db.commit()


@router.post("/{preset_id}/decrypt", response_model=ModelPresetDecryptResponse)
async def decrypt_preset_key(
    preset_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    preset = await get_or_404(db, ModelPreset, id=preset_id, user_id=user.id)

    api_key = decrypt_api_key(preset.encrypted_key)
    return ModelPresetDecryptResponse(id=preset.id, api_key=api_key)


@router.post("/{preset_id}/validate", response_model=ModelPresetValidateResponse)
async def validate_preset(
    preset_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    preset = await get_or_404(db, ModelPreset, id=preset_id, user_id=user.id)

    api_key = decrypt_api_key(preset.encrypted_key)
    is_valid, message = await validate_api_key(
        preset.provider,
        api_key,
        base_url=preset.base_url,
    )

    preset.is_valid = is_valid
    await db.commit()

    return ModelPresetValidateResponse(
        id=preset.id, is_valid=is_valid, message=message,
    )
