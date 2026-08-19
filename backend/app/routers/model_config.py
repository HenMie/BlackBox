from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.constants import TaskType
from app.db import get_db
from app.deps import get_current_user
from app.exceptions import NotFoundError, ValidationError
from app.models.user import User
from app.schemas.provider import ModelProfileAssignmentUpdate, ModelProfileResponse
from app.services.model_config import (
    get_accessible_model_preset,
    get_admin_model_task_default_record,
    get_effective_model_profile,
    list_effective_model_profiles,
    set_custom_model_profile,
    validate_generation_config,
    validate_preset_matches_task,
)
from app.services.rust_candidate_write import (
    CandidateWriteClientError,
    materialize_candidate_model_preset_not_found_detail,
    rust_candidate_write_enabled,
)

router = APIRouter(prefix="/api/v1/settings/models", tags=["model-config"])

VALID_TASK_TYPES = {TaskType.MAIN_CHAT, TaskType.DIARY, TaskType.MOMENT}


def _raise_model_config_control_plane_error(err: CandidateWriteClientError) -> None:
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


@router.get("", response_model=list[ModelProfileResponse])
async def list_model_profiles(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await list_effective_model_profiles(db, user_id=user.id)


@router.get("/{task_type}", response_model=ModelProfileResponse)
async def get_model_profile(
    task_type: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if task_type not in VALID_TASK_TYPES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid task_type. Must be one of: {VALID_TASK_TYPES}")

    return await get_effective_model_profile(db, user_id=user.id, task_type=task_type)


@router.patch("/{task_type}", response_model=ModelProfileResponse)
async def upsert_model_profile(
    task_type: str,
    body: ModelProfileAssignmentUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if task_type not in VALID_TASK_TYPES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid task_type. Must be one of: {VALID_TASK_TYPES}")

    if body.assignment_mode == "custom":
        try:
            try:
                preset = await get_accessible_model_preset(
                    db,
                    user_id=user.id,
                    preset_id=body.model_preset_id,
                )
            except NotFoundError as err:
                if not rust_candidate_write_enabled():
                    raise
                try:
                    status_code, detail = await _materialize_model_preset_not_found_detail()
                except CandidateWriteClientError as control_plane_err:
                    _raise_model_config_control_plane_error(control_plane_err)
                raise HTTPException(status_code=status_code, detail=detail) from err
            await validate_preset_matches_task(task_type, preset)
            validate_generation_config(
                preset=preset,
                generation_config=body.generation_config,
            )
            profile = await set_custom_model_profile(
                db,
                user_id=user.id,
                task_type=task_type,
                preset=preset,
                generation_config=body.generation_config,
            )
            await db.commit()
            await db.refresh(profile)
        except CandidateWriteClientError as err:
            _raise_model_config_control_plane_error(err)
    else:
        admin_default = await get_admin_model_task_default_record(
            db,
            task_type=task_type,
        )
        if admin_default is None:
            raise ValidationError("Admin default is not configured for this task")
        preset = await get_accessible_model_preset(
            db,
            user_id=user.id,
            preset_id=admin_default.model_preset_id,
        )
        validate_generation_config(
            preset=preset,
            generation_config=body.generation_config,
        )
        profile = await set_custom_model_profile(
            db,
            user_id=user.id,
            task_type=task_type,
            preset=None,
            generation_config=body.generation_config,
        )
        await db.commit()
        await db.refresh(profile)

    return await get_effective_model_profile(db, user_id=user.id, task_type=task_type)
