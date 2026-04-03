from __future__ import annotations

import uuid

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.constants import AssignmentMode, PresetType, TaskType
from app.exceptions import NotFoundError, ValidationError
from app.models.model_task_default import AdminModelTaskDefault
from app.models.provider import ModelPreset, UserModelProfile
from app.schemas.provider import ModelProfileResponse
from app.services.model_preset import canonicalize_stored_preset_type
from app.services.rust_candidate_write import (
    CandidateWriteClientError,
    materialize_candidate_model_preset_not_found_detail,
    materialize_candidate_settings_model_preset_validation,
    rust_candidate_write_enabled,
)

TASK_PRESET_TYPE_MAP: dict[str, str] = {
    TaskType.MAIN_CHAT: PresetType.TEXT,
    TaskType.EMBEDDING: PresetType.EMBEDDING,
    TaskType.MEMORY_QUERY: PresetType.TEXT,
    TaskType.MEMORY_RERANK: PresetType.RERANK,
    TaskType.IMAGE_GENERATION: PresetType.IMAGE_GENERATION,
    TaskType.VISION: PresetType.TEXT,
    TaskType.TABLE_FILL: PresetType.TEXT,
}
TASK_TYPE_ORDER = tuple(str(task_type) for task_type in TaskType)


def expected_preset_type(task_type: str) -> str:
    try:
        return TASK_PRESET_TYPE_MAP[task_type]
    except KeyError as exc:
        raise ValidationError(f"Unsupported task_type: {task_type}") from exc


def _validate_model_preset_http_error_detail(
    payload: dict[str, object],
    *,
    error_message: str,
) -> str:
    status_code = payload.get("status_code")
    detail = payload.get("detail")
    if not isinstance(status_code, int) or not isinstance(detail, str):
        raise CandidateWriteClientError(
            error_message,
            status_code=502,
            body={"error": error_message},
        )
    return detail


async def _materialize_model_preset_not_found_detail() -> str:
    payload = await materialize_candidate_model_preset_not_found_detail()
    return _validate_model_preset_http_error_detail(
        payload,
        error_message="Rust model preset not-found response validation failed",
    )


async def validate_preset_matches_task(task_type: str, preset: ModelPreset) -> None:
    if not rust_candidate_write_enabled():
        actual_type = await canonicalize_stored_preset_type(
            preset.preset_type,
            preset.provider,
            preset.model_name,
        )
        required_type = expected_preset_type(task_type)
        if actual_type != required_type:
            raise ValidationError(
                f"Task {task_type} requires a {required_type} preset, got {actual_type}",
            )
        return

    body = await materialize_candidate_settings_model_preset_validation(
        task_type=task_type,
        preset_type=preset.preset_type,
        provider=preset.provider,
        model_name=preset.model_name,
    )
    compatible = body.get("compatible")
    if not isinstance(compatible, bool):
        raise CandidateWriteClientError(
            "Rust settings-model validate-preset endpoint returned invalid compatible flag",
            body=body,
        )
    if compatible:
        return

    error = body.get("error")
    if not isinstance(error, str) or not error:
        raise CandidateWriteClientError(
            "Rust settings-model validate-preset endpoint returned invalid error payload",
            body=body,
        )
    raise ValidationError(error)


def _extract_profile_preset_id(profile: UserModelProfile | None) -> uuid.UUID | None:
    if profile is None or not profile.config:
        return None
    raw_id = profile.config.get("model_preset_id")
    if not raw_id:
        return None
    try:
        return uuid.UUID(str(raw_id))
    except (TypeError, ValueError):
        return None


async def get_accessible_model_preset(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    preset_id: uuid.UUID,
) -> ModelPreset:
    result = await db.execute(
        select(ModelPreset).where(
            ModelPreset.id == preset_id,
            or_(
                ModelPreset.user_id.is_(None),
                ModelPreset.user_id == user_id,
            ),
        )
    )
    preset = result.scalar_one_or_none()
    if not preset:
        if rust_candidate_write_enabled():
            detail = await _materialize_model_preset_not_found_detail()
            raise NotFoundError(detail)
        raise NotFoundError("Model Preset not found")
    return preset


async def get_global_model_preset(
    db: AsyncSession,
    *,
    preset_id: uuid.UUID,
) -> ModelPreset:
    result = await db.execute(
        select(ModelPreset).where(
            ModelPreset.id == preset_id,
            ModelPreset.user_id.is_(None),
        )
    )
    preset = result.scalar_one_or_none()
    if not preset:
        if rust_candidate_write_enabled():
            detail = await _materialize_model_preset_not_found_detail()
            raise NotFoundError(detail)
        raise NotFoundError("Global model preset not found")
    return preset


async def get_admin_model_task_default_record(
    db: AsyncSession,
    *,
    task_type: str,
) -> AdminModelTaskDefault | None:
    result = await db.execute(
        select(AdminModelTaskDefault).where(
            AdminModelTaskDefault.task_type == task_type,
        )
    )
    return result.scalar_one_or_none()


async def _load_context(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
) -> tuple[dict[str, UserModelProfile], dict[str, AdminModelTaskDefault], dict[uuid.UUID, ModelPreset]]:
    profile_result = await db.execute(
        select(UserModelProfile).where(UserModelProfile.user_id == user_id)
    )
    profiles = list(profile_result.scalars().all())

    default_result = await db.execute(select(AdminModelTaskDefault))
    admin_defaults = list(default_result.scalars().all())

    preset_ids: set[uuid.UUID] = {
        default.model_preset_id for default in admin_defaults
    }
    for profile in profiles:
        preset_id = _extract_profile_preset_id(profile)
        if preset_id:
            preset_ids.add(preset_id)

    presets_by_id: dict[uuid.UUID, ModelPreset] = {}
    if preset_ids:
        preset_result = await db.execute(
            select(ModelPreset).where(ModelPreset.id.in_(preset_ids))
        )
        presets = list(preset_result.scalars().all())
        presets_by_id = {preset.id: preset for preset in presets}

    return (
        {profile.task_type: profile for profile in profiles},
        {default.task_type: default for default in admin_defaults},
        presets_by_id,
    )


def _build_response(
    *,
    task_type: str,
    profile: UserModelProfile | None,
    admin_default: AdminModelTaskDefault | None,
    presets_by_id: dict[uuid.UUID, ModelPreset],
) -> ModelProfileResponse:
    admin_preset = None
    if admin_default is not None:
        admin_preset = presets_by_id.get(admin_default.model_preset_id)

    if profile is None:
        return ModelProfileResponse(
            task_type=task_type,
            assignment_mode=AssignmentMode.FOLLOW_ADMIN,
            provider=admin_preset.provider if admin_preset else None,
            model=admin_preset.model_name if admin_preset else None,
            config=None,
            effective_preset_id=admin_preset.id if admin_preset else None,
            effective_preset_name=admin_preset.name if admin_preset else None,
            admin_preset_id=admin_preset.id if admin_preset else None,
            admin_preset_name=admin_preset.name if admin_preset else None,
            is_admin_default_configured=admin_preset is not None,
        )

    profile_preset_id = _extract_profile_preset_id(profile)
    profile_preset = presets_by_id.get(profile_preset_id) if profile_preset_id else None
    return ModelProfileResponse(
        id=profile.id,
        task_type=task_type,
        assignment_mode=AssignmentMode.CUSTOM,
        provider=profile_preset.provider if profile_preset else profile.provider,
        model=profile_preset.model_name if profile_preset else profile.model,
        config=profile.config,
        effective_preset_id=profile_preset.id if profile_preset else None,
        effective_preset_name=profile_preset.name if profile_preset else None,
        admin_preset_id=admin_preset.id if admin_preset else None,
        admin_preset_name=admin_preset.name if admin_preset else None,
        is_admin_default_configured=admin_preset is not None,
        is_legacy_custom_config=profile_preset is None,
        created_at=profile.created_at,
        updated_at=profile.updated_at,
    )


async def list_effective_model_profiles(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
) -> list[ModelProfileResponse]:
    profiles_by_task, admin_defaults_by_task, presets_by_id = await _load_context(
        db,
        user_id=user_id,
    )
    return [
        _build_response(
            task_type=task_type,
            profile=profiles_by_task.get(task_type),
            admin_default=admin_defaults_by_task.get(task_type),
            presets_by_id=presets_by_id,
        )
        for task_type in TASK_TYPE_ORDER
    ]


async def get_effective_model_profile(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    task_type: str,
) -> ModelProfileResponse:
    responses = await list_effective_model_profiles(db, user_id=user_id)
    for response in responses:
        if response.task_type == task_type:
            return response
    raise ValidationError(f"Unsupported task_type: {task_type}")


async def get_user_model_profile_record(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    task_type: str,
) -> UserModelProfile | None:
    result = await db.execute(
        select(UserModelProfile).where(
            UserModelProfile.user_id == user_id,
            UserModelProfile.task_type == task_type,
        )
    )
    return result.scalar_one_or_none()


async def set_custom_model_profile(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    task_type: str,
    preset: ModelPreset,
) -> UserModelProfile:
    profile = await get_user_model_profile_record(
        db,
        user_id=user_id,
        task_type=task_type,
    )
    config = {"model_preset_id": str(preset.id)}

    if profile is None:
        profile = UserModelProfile(
            user_id=user_id,
            task_type=task_type,
            provider=preset.provider,
            model=preset.model_name,
            config=config,
        )
        db.add(profile)
        return profile

    profile.provider = preset.provider
    profile.model = preset.model_name
    profile.config = config
    return profile


async def clear_custom_model_profile(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    task_type: str,
) -> None:
    profile = await get_user_model_profile_record(
        db,
        user_id=user_id,
        task_type=task_type,
    )
    if profile is not None:
        await db.delete(profile)
