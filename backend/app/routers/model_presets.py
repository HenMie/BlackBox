import uuid

import httpx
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
from app.services.crypto import decrypt_api_key, encrypt_api_key

router = APIRouter(prefix="/api/v1/model-presets", tags=["model-presets"])

_VALIDATION_ENDPOINTS: dict[str, dict] = {
    "openai": {"url": "https://api.openai.com/v1/models", "header": "Authorization", "prefix": "Bearer "},
    "claude": {"url": "https://api.anthropic.com/v1/models", "header": "x-api-key", "prefix": "", "extra_headers": {"anthropic-version": "2023-06-01"}},
    "gemini": {"url": "https://generativelanguage.googleapis.com/v1beta/models?key={key}", "header": None, "prefix": ""},
    "novelai": {"url": "https://api.novelai.net/user/information", "header": "Authorization", "prefix": "Bearer "},
}


def _make_key_hint(api_key: str) -> str:
    if len(api_key) <= 8:
        return "****"
    return f"{api_key[:4]}...{api_key[-4:]}"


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
        key_hint=_make_key_hint(body.api_key),
        model_name=body.model_name,
    )
    db.add(preset)
    await db.commit()
    await db.refresh(preset)
    return preset


@router.get("", response_model=list[ModelPresetResponse])
async def list_presets(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(ModelPreset)
        .where(ModelPreset.user_id == user.id)
        .order_by(ModelPreset.created_at)
    )
    return result.scalars().all()


@router.get("/{preset_id}", response_model=ModelPresetResponse)
async def get_preset(
    preset_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(ModelPreset).where(
            ModelPreset.id == preset_id,
            ModelPreset.user_id == user.id,
        )
    )
    preset = result.scalar_one_or_none()
    if not preset:
        raise HTTPException(status_code=404, detail="Preset not found")
    return preset


@router.patch("/{preset_id}", response_model=ModelPresetResponse)
async def update_preset(
    preset_id: uuid.UUID,
    body: ModelPresetUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(ModelPreset).where(
            ModelPreset.id == preset_id,
            ModelPreset.user_id == user.id,
        )
    )
    preset = result.scalar_one_or_none()
    if not preset:
        raise HTTPException(status_code=404, detail="Preset not found")

    if body.name is not None:
        preset.name = body.name
    if body.provider is not None:
        preset.provider = body.provider
    if body.base_url is not None:
        preset.base_url = body.base_url
    if body.api_key is not None:
        preset.encrypted_key = encrypt_api_key(body.api_key)
        preset.key_hint = _make_key_hint(body.api_key)
    if body.model_name is not None:
        preset.model_name = body.model_name

    await db.commit()
    await db.refresh(preset)
    return preset


@router.delete("/{preset_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_preset(
    preset_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(ModelPreset).where(
            ModelPreset.id == preset_id,
            ModelPreset.user_id == user.id,
        )
    )
    preset = result.scalar_one_or_none()
    if not preset:
        raise HTTPException(status_code=404, detail="Preset not found")

    # Check if any PromptTemplate references this preset
    ref_result = await db.execute(
        select(PromptTemplate.id).where(
            PromptTemplate.model_preset_id == preset_id,
        ).limit(1)
    )
    if ref_result.scalar_one_or_none():
        raise HTTPException(
            status_code=409,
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
    result = await db.execute(
        select(ModelPreset).where(
            ModelPreset.id == preset_id,
            ModelPreset.user_id == user.id,
        )
    )
    preset = result.scalar_one_or_none()
    if not preset:
        raise HTTPException(status_code=404, detail="Preset not found")

    api_key = decrypt_api_key(preset.encrypted_key)
    return ModelPresetDecryptResponse(id=preset.id, api_key=api_key)


@router.post("/{preset_id}/validate", response_model=ModelPresetValidateResponse)
async def validate_preset(
    preset_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(ModelPreset).where(
            ModelPreset.id == preset_id,
            ModelPreset.user_id == user.id,
        )
    )
    preset = result.scalar_one_or_none()
    if not preset:
        raise HTTPException(status_code=404, detail="Preset not found")

    api_key = decrypt_api_key(preset.encrypted_key)
    config = _VALIDATION_ENDPOINTS.get(preset.provider)

    if not config:
        return ModelPresetValidateResponse(
            id=preset.id, is_valid=True, message="Validation not supported for this provider",
        )

    try:
        async with httpx.AsyncClient(timeout=15) as client:
            url = config["url"].format(key=api_key)
            headers = {}
            if config.get("header"):
                headers[config["header"]] = f"{config['prefix']}{api_key}"
            if extra := config.get("extra_headers"):
                headers.update(extra)
            method = config.get("method", "GET")
            resp = await client.request(method, url, headers=headers)

        if resp.status_code < 400:
            preset.is_valid = True
            await db.commit()
            return ModelPresetValidateResponse(
                id=preset.id, is_valid=True, message="API key is valid",
            )
        else:
            preset.is_valid = False
            await db.commit()
            return ModelPresetValidateResponse(
                id=preset.id, is_valid=False, message=f"Validation failed: HTTP {resp.status_code}",
            )
    except httpx.HTTPError as e:
        return ModelPresetValidateResponse(
            id=preset.id, is_valid=False, message=f"Connection error: {e}",
        )
