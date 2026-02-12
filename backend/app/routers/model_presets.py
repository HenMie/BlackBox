import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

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
from app.constants import PresetType
from app.shortcuts import get_or_404
from app.services.crypto import decrypt_api_key, encrypt_api_key, make_key_hint
from app.services.provider_validation import validate_api_key

VALID_PRESET_TYPES = set(PresetType)

router = APIRouter(prefix="/api/v1/model-presets", tags=["model-presets"])


@router.post("", response_model=ModelPresetResponse, status_code=status.HTTP_201_CREATED)
async def create_preset(
    body: ModelPresetCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if body.preset_type not in VALID_PRESET_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid preset_type. Must be one of: {sorted(VALID_PRESET_TYPES)}",
        )
    preset = ModelPreset(
        user_id=user.id,
        name=body.name,
        provider=body.provider,
        base_url=body.base_url,
        encrypted_key=encrypt_api_key(body.api_key),
        key_hint=make_key_hint(body.api_key),
        model_name=body.model_name,
        preset_type=body.preset_type,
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
    stmt = (
        select(ModelPreset)
        .where(ModelPreset.user_id == user.id)
    )
    if preset_type is not None:
        stmt = stmt.where(ModelPreset.preset_type == preset_type)
    result = await db.execute(stmt.order_by(ModelPreset.created_at))
    return result.scalars().all()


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
        if body.preset_type not in VALID_PRESET_TYPES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid preset_type. Must be one of: {sorted(VALID_PRESET_TYPES)}",
            )
        preset.preset_type = body.preset_type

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
