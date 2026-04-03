import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import get_admin_user
from app.exceptions import ConflictError, NotFoundError
from app.models.model_task_default import AdminModelTaskDefault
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
from app.services.model_preset import resolve_request_preset_type
from app.services.provider_validation import (
    extract_validation_status_code,
    validate_api_key,
)
from app.services.rust_candidate_write import (
    CandidateWriteClientError,
    materialize_candidate_model_preset_not_found_detail,
    materialize_candidate_provider_validation_plan,
    materialize_candidate_provider_validation_result,
    rust_candidate_write_enabled,
)

router = APIRouter(
    prefix="/api/v1/admin/model-presets",
    tags=["admin-model-presets"],
    dependencies=[Depends(get_admin_user)],
)


def _raise_admin_model_preset_control_plane_error(err: CandidateWriteClientError) -> None:
    detail = None
    if isinstance(err.body, dict):
        detail = err.body.get("error") or err.body.get("detail")
    raise HTTPException(
        status_code=err.status_code or status.HTTP_502_BAD_GATEWAY,
        detail=detail or str(err),
    )


def _validate_model_preset_http_error_detail(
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


async def _materialize_model_preset_not_found_detail() -> tuple[int, str]:
    payload = await materialize_candidate_model_preset_not_found_detail()
    return _validate_model_preset_http_error_detail(
        payload,
        error_message="Rust model preset not-found response validation failed",
    )


async def _get_model_preset_or_404(
    db: AsyncSession,
    preset_id: uuid.UUID,
):
    try:
        return await admin_service.get_model_preset(db, preset_id)
    except NotFoundError as err:
        if not rust_candidate_write_enabled():
            raise
        try:
            status_code, detail = await _materialize_model_preset_not_found_detail()
        except CandidateWriteClientError as control_plane_err:
            _raise_admin_model_preset_control_plane_error(control_plane_err)
        raise HTTPException(status_code=status_code, detail=detail) from err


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
    try:
        return await admin_service.create_model_preset(
            db,
            body=body,
            admin_id=user.id,
            ip_address=_client_ip(request),
        )
    except CandidateWriteClientError as err:
        _raise_admin_model_preset_control_plane_error(err)


@router.get("", response_model=list[ModelPresetResponse])
async def list_model_presets(
    preset_type: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await admin_service.list_model_presets(db, preset_type=preset_type)
    except CandidateWriteClientError as err:
        _raise_admin_model_preset_control_plane_error(err)


@router.get("/{preset_id}", response_model=ModelPresetResponse)
async def get_model_preset(
    preset_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    try:
        return await _get_model_preset_or_404(db, preset_id)
    except CandidateWriteClientError as err:
        _raise_admin_model_preset_control_plane_error(err)


@router.patch("/{preset_id}", response_model=ModelPresetResponse)
async def update_model_preset(
    preset_id: uuid.UUID,
    body: ModelPresetUpdate,
    request: Request,
    user: User = Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        preset = await _get_model_preset_or_404(db, preset_id)
        final_provider = body.provider if body.provider is not None else preset.provider
        final_model_name = body.model_name if body.model_name is not None else preset.model_name
        final_preset_type = (
            await resolve_request_preset_type(body.preset_type)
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
    except CandidateWriteClientError as err:
        _raise_admin_model_preset_control_plane_error(err)


@router.delete("/{preset_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_model_preset(
    preset_id: uuid.UUID,
    request: Request,
    user: User = Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        await _get_model_preset_or_404(db, preset_id)

        task_default_result = await db.execute(
            select(AdminModelTaskDefault.task_type)
            .where(AdminModelTaskDefault.model_preset_id == preset_id)
            .limit(1)
        )
        if task_default_result.scalar_one_or_none():
            raise ConflictError("Preset is referenced by one or more admin task defaults")

        await admin_service.delete_model_preset(
            db,
            preset_id=preset_id,
            admin_id=user.id,
            ip_address=_client_ip(request),
        )
    except CandidateWriteClientError as err:
        _raise_admin_model_preset_control_plane_error(err)


@router.post("/{preset_id}/validate", response_model=ModelPresetValidateResponse)
async def validate_model_preset(
    preset_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    try:
        preset = await _get_model_preset_or_404(db, preset_id)

        api_key = decrypt_api_key(preset.encrypted_key)
        if rust_candidate_write_enabled():
            plan = await materialize_candidate_provider_validation_plan(
                provider=preset.provider,
                base_url=preset.base_url,
            )
            if plan.get("validation_error"):
                is_valid = False
                message = plan["validation_error"]
            elif unsupported := plan.get("unsupported_provider_result"):
                is_valid = bool(unsupported["ok"])
                message = unsupported["message"]
            else:
                is_valid, message = await validate_api_key(
                    preset.provider,
                    api_key,
                    base_url=preset.base_url,
                )
                status_code = extract_validation_status_code(message)
                if status_code is not None:
                    result = await materialize_candidate_provider_validation_result(
                        status_code=status_code,
                    )
                    is_valid = bool(result["ok"])
                    message = result["message"]
        else:
            is_valid, message = await validate_api_key(
                preset.provider,
                api_key,
                base_url=preset.base_url,
            )
    except CandidateWriteClientError as err:
        _raise_admin_model_preset_control_plane_error(err)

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
    try:
        preset = await _get_model_preset_or_404(db, preset_id)
        return ModelPresetDecryptResponse(
            id=preset.id,
            api_key=decrypt_api_key(preset.encrypted_key),
        )
    except CandidateWriteClientError as err:
        _raise_admin_model_preset_control_plane_error(err)
