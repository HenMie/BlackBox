import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import get_admin_user
from app.exceptions import ConflictError
from app.models.model_task_default import AdminModelTaskDefault
from app.models.prompt import PromptTemplate
from app.models.prompt_scheme import PromptScheme
from app.models.user import User
from app.schemas.model_preset import (
    ModelPresetCreate,
    ModelPresetDecryptResponse,
    ModelPresetResponse,
    ModelPresetUpdate,
    ModelPresetValidateResponse,
)
from app.services import admin as admin_service
from app.services.admin_model_task_default import (
    ensure_model_preset_update_compatible_with_task_defaults,
)
from app.services.crypto import decrypt_api_key
from app.services.model_preset import _resolve_request_preset_type
from app.services.provider_validation import validate_api_key

router = APIRouter(
    prefix="/api/v1/admin/model-presets",
    tags=["admin-model-presets"],
    dependencies=[Depends(get_admin_user)],
)


def _client_ip(request: Request) -> str | None:
    if request.client:
        return request.client.host
    return None


@router.post("", response_model=ModelPresetResponse, status_code=status.HTTP_201_CREATED)
async def create_model_preset(
    body: ModelPresetCreate,
    request: Request,
    user: User = Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    return await admin_service.create_model_preset(
        db,
        body=body,
        admin_id=user.id,
        ip_address=_client_ip(request),
    )


@router.get("", response_model=list[ModelPresetResponse])
async def list_model_presets(
    preset_type: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    return await admin_service.list_model_presets(db, preset_type=preset_type)


@router.get("/{preset_id}", response_model=ModelPresetResponse)
async def get_model_preset(
    preset_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    return await admin_service.get_model_preset(db, preset_id)


@router.patch("/{preset_id}", response_model=ModelPresetResponse)
async def update_model_preset(
    preset_id: uuid.UUID,
    body: ModelPresetUpdate,
    request: Request,
    user: User = Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    preset = await admin_service.get_model_preset(db, preset_id)
    final_provider = body.provider if body.provider is not None else preset.provider
    final_model_name = body.model_name if body.model_name is not None else preset.model_name
    final_preset_type = (
        _resolve_request_preset_type(body.preset_type)
        if body.preset_type is not None
        else preset.preset_type
    )
    await ensure_model_preset_update_compatible_with_task_defaults(
        db,
        preset_id=preset_id,
        provider=final_provider,
        model_name=final_model_name,
        preset_type=final_preset_type,
    )
    return await admin_service.update_model_preset(
        db,
        preset_id=preset_id,
        body=body,
        admin_id=user.id,
        ip_address=_client_ip(request),
    )


@router.delete("/{preset_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_model_preset(
    preset_id: uuid.UUID,
    request: Request,
    user: User = Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    await admin_service.get_model_preset(db, preset_id)

    task_default_result = await db.execute(
        select(AdminModelTaskDefault.task_type)
        .where(AdminModelTaskDefault.model_preset_id == preset_id)
        .limit(1)
    )
    if task_default_result.scalar_one_or_none():
        raise ConflictError("Preset is referenced by one or more admin task defaults")

    template_ref_result = await db.execute(
        select(PromptTemplate.id)
        .where(PromptTemplate.model_preset_id == preset_id)
        .limit(1)
    )
    if template_ref_result.scalar_one_or_none():
        raise ConflictError("Preset is referenced by one or more prompt templates")

    scheme_ref_result = await db.execute(
        select(PromptScheme.id)
        .where(PromptScheme.model_preset_id == preset_id)
        .limit(1)
    )
    if scheme_ref_result.scalar_one_or_none():
        raise ConflictError("Preset is referenced by one or more prompt schemes")

    await admin_service.delete_model_preset(
        db,
        preset_id=preset_id,
        admin_id=user.id,
        ip_address=_client_ip(request),
    )


@router.post("/{preset_id}/validate", response_model=ModelPresetValidateResponse)
async def validate_model_preset(
    preset_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    preset = await admin_service.get_model_preset(db, preset_id)

    api_key = decrypt_api_key(preset.encrypted_key)
    is_valid, message = await validate_api_key(
        preset.provider,
        api_key,
        base_url=preset.base_url,
    )

    preset.is_valid = is_valid
    await db.commit()
    await db.refresh(preset)

    return ModelPresetValidateResponse(
        id=preset.id,
        is_valid=is_valid,
        message=message,
    )


@router.post("/{preset_id}/decrypt", response_model=ModelPresetDecryptResponse)
async def decrypt_model_preset_key(
    preset_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    preset = await admin_service.get_model_preset(db, preset_id)
    return ModelPresetDecryptResponse(
        id=preset.id,
        api_key=decrypt_api_key(preset.encrypted_key),
    )
