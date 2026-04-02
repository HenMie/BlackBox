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
    canonicalize_stored_preset_type,
    resolve_request_preset_type,
)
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

router = APIRouter(prefix="/api/v1/model-presets", tags=["model-presets"])


def _raise_model_preset_control_plane_error(err: CandidateWriteClientError) -> None:
    detail = None
    if isinstance(err.body, dict):
        detail = err.body.get("error") or err.body.get("detail")
    raise HTTPException(
        status_code=err.status_code or status.HTTP_502_BAD_GATEWAY,
        detail=detail or str(err),
    )


def _accessible_presets_stmt(user_id: uuid.UUID):
    return select(ModelPreset).where(
        or_(
            ModelPreset.user_id.is_(None),
            ModelPreset.user_id == user_id,
        )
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
        if rust_candidate_write_enabled():
            status_code, detail = await _materialize_model_preset_not_found_detail()
            raise HTTPException(status_code=status_code, detail=detail)
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Model Preset not found",
        )
    preset.preset_type = await canonicalize_stored_preset_type(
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
    try:
        canonical_filter = await resolve_request_preset_type(preset_type) if preset_type is not None else None

        result = await db.execute(
            _accessible_presets_stmt(user.id).order_by(ModelPreset.created_at)
        )
        presets = result.scalars().all()

        filtered_presets: list[ModelPreset] = []
        for preset in presets:
            canonical_type = await canonicalize_stored_preset_type(
                preset.preset_type,
                preset.provider,
                preset.model_name,
            )
            if canonical_filter is None or canonical_type == canonical_filter:
                preset.preset_type = canonical_type
                filtered_presets.append(preset)

        return filtered_presets
    except CandidateWriteClientError as err:
        _raise_model_preset_control_plane_error(err)


@router.get("/{preset_id}", response_model=ModelPresetResponse)
async def get_preset(
    preset_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await _get_accessible_preset_or_404(db, preset_id=preset_id, user_id=user.id)
    except CandidateWriteClientError as err:
        _raise_model_preset_control_plane_error(err)


@router.post("/{preset_id}/validate", response_model=ModelPresetValidateResponse)
async def validate_preset(
    preset_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        preset = await _get_accessible_preset_or_404(db, preset_id=preset_id, user_id=user.id)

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
        _raise_model_preset_control_plane_error(err)

    return ModelPresetValidateResponse(
        id=preset.id,
        is_valid=is_valid,
        message=message,
    )
