from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.constants import AssignmentMode, PresetType, TaskType
from app.exceptions import NotFoundError, ValidationError
from app.models.model_task_default import AdminModelTaskDefault
from app.models.provider import ModelPreset, UserModelProfile
from app.schemas.provider import GenerationConfig, ModelProfileResponse
from app.services.rust_candidate_write import (
    CandidateWriteClientError,
    materialize_candidate_model_preset_not_found_detail,
    materialize_candidate_settings_model_preset_validation,
    rust_candidate_write_enabled,
)

TASK_PRESET_TYPE_MAP: dict[str, str] = {
    TaskType.MAIN_CHAT: PresetType.TEXT,
    TaskType.DIARY: PresetType.TEXT,
    TaskType.MOMENT: PresetType.TEXT,
    TaskType.IMAGE_GENERATION: PresetType.IMAGE_GENERATION,
    TaskType.VISION: PresetType.TEXT,
}
TASK_TYPE_ORDER = (TaskType.MAIN_CHAT, TaskType.DIARY, TaskType.MOMENT)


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
        actual_type = preset.preset_type
        required_type = expected_preset_type(task_type)
        if actual_type != required_type:
            raise ValidationError(
                f"Task {task_type} requires a {required_type} preset, got {actual_type}",
            )
        return

    body = await materialize_candidate_settings_model_preset_validation(
        task_type=task_type,
        preset_type=preset.preset_type,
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


async def get_accessible_model_preset(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    preset_id: uuid.UUID,
) -> ModelPreset:
    result = await db.execute(
        select(ModelPreset).where(
            ModelPreset.id == preset_id,
            ModelPreset.user_id.is_(None),
            ModelPreset.is_enabled.is_(True),
            ModelPreset.is_valid.is_(True),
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
        if profile.model_preset_id is not None:
            preset_ids.add(profile.model_preset_id)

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
    admin_preset = (
        presets_by_id.get(admin_default.model_preset_id)
        if admin_default is not None
        else None
    )
    default_config = GenerationConfig(
        max_tokens=min(admin_preset.max_output_tokens or 65535, 65535)
        if admin_preset
        else 65535,
    )
    if profile is None:
        return ModelProfileResponse(
            task_type=task_type,
            assignment_mode=AssignmentMode.FOLLOW_ADMIN,
            provider=admin_preset.provider if admin_preset else None,
            model=admin_preset.model_name if admin_preset else None,
            effective_preset_id=admin_preset.id if admin_preset else None,
            effective_preset_name=admin_preset.name if admin_preset else None,
            admin_preset_id=admin_preset.id if admin_preset else None,
            admin_preset_name=admin_preset.name if admin_preset else None,
            is_admin_default_configured=admin_preset is not None,
            generation_config=default_config,
        )

    profile_config = GenerationConfig(
        temperature=profile.temperature,
        top_p=profile.top_p,
        max_tokens=profile.max_tokens,
        reasoning_effort=profile.reasoning_effort,
        thinking_mode=profile.thinking_mode,
    )
    if profile.selection_invalidated_at is not None:
        return ModelProfileResponse(
            id=profile.id,
            task_type=task_type,
            assignment_mode=AssignmentMode.CUSTOM,
            admin_preset_id=admin_preset.id if admin_preset else None,
            admin_preset_name=admin_preset.name if admin_preset else None,
            is_admin_default_configured=admin_preset is not None,
            created_at=profile.created_at,
            updated_at=profile.updated_at,
            warning="Previously selected model is no longer available",
            generation_config=profile_config,
        )

    profile_preset = (
        presets_by_id.get(profile.model_preset_id)
        if profile.model_preset_id is not None
        else admin_preset
    )
    assignment_mode = (
        AssignmentMode.CUSTOM
        if profile.model_preset_id is not None
        else AssignmentMode.FOLLOW_ADMIN
    )
    return ModelProfileResponse(
        id=profile.id,
        task_type=task_type,
        assignment_mode=assignment_mode,
        provider=profile_preset.provider if profile_preset else None,
        model=profile_preset.model_name if profile_preset else None,
        effective_preset_id=profile_preset.id if profile_preset else None,
        effective_preset_name=profile_preset.name if profile_preset else None,
        admin_preset_id=admin_preset.id if admin_preset else None,
        admin_preset_name=admin_preset.name if admin_preset else None,
        is_admin_default_configured=admin_preset is not None,
        created_at=profile.created_at,
        updated_at=profile.updated_at,
        generation_config=profile_config,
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
    preset: ModelPreset | None,
    generation_config: GenerationConfig | None = None,
) -> UserModelProfile:
    if generation_config is None:
        generation_config = GenerationConfig(
            max_tokens=min(preset.max_output_tokens or 65535, 65535)
            if preset is not None
            else 65535,
        )
    profile = await get_user_model_profile_record(
        db,
        user_id=user_id,
        task_type=task_type,
    )
    if profile is None:
        profile = UserModelProfile(
            user_id=user_id,
            task_type=task_type,
            model_preset_id=preset.id if preset else None,
            temperature=generation_config.temperature,
            top_p=generation_config.top_p,
            max_tokens=generation_config.max_tokens,
            reasoning_effort=generation_config.reasoning_effort,
            thinking_mode=generation_config.thinking_mode,
        )
        db.add(profile)
        return profile

    profile.model_preset_id = preset.id if preset else None
    profile.temperature = generation_config.temperature
    profile.top_p = generation_config.top_p
    profile.max_tokens = generation_config.max_tokens
    profile.reasoning_effort = generation_config.reasoning_effort
    profile.thinking_mode = generation_config.thinking_mode
    profile.selection_invalidated_at = None
    return profile


def validate_generation_config(
    *,
    preset: ModelPreset,
    generation_config: GenerationConfig,
) -> None:
    if generation_config.max_tokens > preset.max_output_tokens:
        raise ValidationError(
            f"max_tokens exceeds model output limit of {preset.max_output_tokens}"
        )
    capabilities = preset.capabilities or {}
    if generation_config.temperature is not None and not capabilities.get("temperature", False):
        raise ValidationError("Selected model does not support temperature overrides")
    if generation_config.top_p is not None and not capabilities.get("top_p", False):
        raise ValidationError("Selected model does not support top_p overrides")
    if generation_config.reasoning_effort is not None:
        if not capabilities.get("reasoning", False):
            raise ValidationError("Selected model does not support reasoning effort")
        efforts = capabilities.get("reasoning_efforts") or []
        if efforts and generation_config.reasoning_effort not in efforts:
            raise ValidationError(
                "reasoning_effort is not supported by the selected model"
            )
    if (
        generation_config.thinking_mode != "auto"
        and not capabilities.get("thinking", False)
    ):
        raise ValidationError("Selected model does not support thinking mode overrides")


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
