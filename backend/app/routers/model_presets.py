import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import get_current_user
from app.models.provider import ModelPreset
from app.models.user import User
from app.schemas.model_preset import ModelPresetResponse, ModelPresetValidateResponse
from app.services.crypto import decrypt_api_key
from app.services.model_preset import (
    _canonicalize_stored_preset_type,
    _resolve_request_preset_type,
)
from app.services.provider_validation import validate_api_key

router = APIRouter(prefix="/api/v1/model-presets", tags=["model-presets"])


def _accessible_presets_stmt(user_id: uuid.UUID):
    return select(ModelPreset).where(
        or_(
            ModelPreset.user_id.is_(None),
            ModelPreset.user_id == user_id,
        )
    )


async def _get_accessible_preset_or_404(
    db: AsyncSession,
    *,
    preset_id: uuid.UUID,
    user_id: uuid.UUID,
) -> ModelPreset:
    result = await db.execute(
        _accessible_presets_stmt(user_id).where(ModelPreset.id == preset_id)
    )
    preset = result.scalar_one_or_none()
    if not preset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Model Preset not found",
        )
    preset.preset_type = _canonicalize_stored_preset_type(
        preset.preset_type,
        preset.provider,
        preset.model_name,
    )
    return preset


@router.get("", response_model=list[ModelPresetResponse])
async def list_presets(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    preset_type: str | None = None,
):
    canonical_filter = _resolve_request_preset_type(preset_type) if preset_type is not None else None

    result = await db.execute(
        _accessible_presets_stmt(user.id).order_by(ModelPreset.created_at)
    )
    presets = result.scalars().all()

    filtered_presets: list[ModelPreset] = []
    for preset in presets:
        canonical_type = _canonicalize_stored_preset_type(
            preset.preset_type,
            preset.provider,
            preset.model_name,
        )
        if canonical_filter is None or canonical_type == canonical_filter:
            preset.preset_type = canonical_type
            filtered_presets.append(preset)

    return filtered_presets


@router.get("/{preset_id}", response_model=ModelPresetResponse)
async def get_preset(
    preset_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await _get_accessible_preset_or_404(db, preset_id=preset_id, user_id=user.id)


@router.post("/{preset_id}/validate", response_model=ModelPresetValidateResponse)
async def validate_preset(
    preset_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    preset = await _get_accessible_preset_or_404(db, preset_id=preset_id, user_id=user.id)

    api_key = decrypt_api_key(preset.encrypted_key)
    is_valid, message = await validate_api_key(
        preset.provider,
        api_key,
        base_url=preset.base_url,
    )

    return ModelPresetValidateResponse(
        id=preset.id,
        is_valid=is_valid,
        message=message,
    )
