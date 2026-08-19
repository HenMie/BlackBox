from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.exceptions import NotFoundError, ValidationError
from app.models.model_task_default import AdminModelTaskDefault
from app.models.provider import ModelPreset, UserModelProfile
from app.services.model_config import (
    clear_custom_model_profile,
    get_accessible_model_preset,
    get_global_model_preset,
    list_effective_model_profiles,
    set_custom_model_profile,
    validate_preset_matches_task,
)
from app.services.rust_candidate_write import CandidateWriteClientError
from tests.conftest import USER_ID


def _make_scalars_result(values):
    result = MagicMock()
    result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=values)))
    return result


def _make_profile(**overrides) -> UserModelProfile:
    profile = UserModelProfile()
    profile.id = overrides.get("id")
    profile.user_id = USER_ID
    profile.task_type = overrides.get("task_type", "diary")
    profile.model_preset_id = overrides.get("model_preset_id")
    profile.temperature = overrides.get("temperature")
    profile.top_p = overrides.get("top_p")
    profile.max_tokens = overrides.get("max_tokens", 65535)
    profile.reasoning_effort = overrides.get("reasoning_effort")
    profile.thinking_mode = overrides.get("thinking_mode", "auto")
    profile.selection_invalidated_at = overrides.get("selection_invalidated_at")
    profile.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    profile.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    return profile


def _make_admin_default(preset_id, *, task_type: str = "main_chat") -> AdminModelTaskDefault:
    item = AdminModelTaskDefault()
    item.id = None
    item.task_type = task_type
    item.model_preset_id = preset_id
    item.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    item.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    return item


def _make_preset(preset_id, **overrides) -> ModelPreset:
    preset = ModelPreset()
    preset.id = preset_id
    preset.user_id = overrides.get("user_id")
    preset.name = overrides.get("name", "Default Preset")
    preset.provider = overrides.get("provider", "openai")
    preset.base_url = overrides.get("base_url", "https://api.openai.com/v1")
    preset.encrypted_key = overrides.get("encrypted_key", "encrypted")
    preset.key_hint = overrides.get("key_hint", "sk-...abcd")
    preset.model_name = overrides.get("model_name", "gpt-4o-mini")
    preset.preset_type = overrides.get("preset_type", "text")
    preset.input_price_per_million = 0.0
    preset.cache_write_input_price_per_million = 0.0
    preset.cache_read_input_price_per_million = 0.0
    preset.output_price_per_million = 0.0
    preset.is_valid = True
    preset.is_enabled = True
    preset.max_output_tokens = overrides.get("max_output_tokens", 65535)
    preset.capabilities = overrides.get(
        "capabilities",
        {"temperature": True, "top_p": True, "reasoning": True, "thinking": True},
    )
    return preset


@pytest.mark.asyncio
async def test_list_effective_model_profiles_follows_admin_default(mock_db):
    preset_id = "00000000-0000-0000-0000-000000000097"
    preset = _make_preset(
        preset_id,
        name="Chat Default",
        model_name="gpt-4o-mini",
        preset_type="text",
    )
    admin_default = _make_admin_default(preset_id, task_type="main_chat")
    mock_db.execute = AsyncMock(side_effect=[
        _make_scalars_result([]),
        _make_scalars_result([admin_default]),
        _make_scalars_result([preset]),
    ])

    responses = await list_effective_model_profiles(mock_db, user_id=USER_ID)

    main_chat = next(item for item in responses if item.task_type == "main_chat")
    diary = next(item for item in responses if item.task_type == "diary")
    assert main_chat.assignment_mode == "follow_admin"
    assert main_chat.provider == "openai"
    assert main_chat.model == "gpt-4o-mini"
    assert diary.is_admin_default_configured is False


@pytest.mark.asyncio
async def test_set_custom_model_profile_updates_existing_record(mock_db):
    profile = _make_profile()
    preset = _make_preset(
        "00000000-0000-0000-0000-000000000099",
        provider="gemini",
        model_name="gemini-2.5-flash",
    )
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=profile)
    mock_db.execute = AsyncMock(return_value=result)

    returned = await set_custom_model_profile(
        mock_db,
        user_id=USER_ID,
        task_type="vision",
        preset=preset,
    )

    assert returned is profile
    assert profile.model_preset_id == preset.id
    mock_db.add.assert_not_called()


@pytest.mark.asyncio
async def test_clear_custom_model_profile_deletes_existing_record(mock_db):
    profile = _make_profile()
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=profile)
    mock_db.execute = AsyncMock(return_value=result)

    await clear_custom_model_profile(
        mock_db,
        user_id=USER_ID,
        task_type="vision",
    )

    mock_db.delete.assert_awaited_once_with(profile)


@pytest.mark.asyncio
async def test_validate_preset_matches_task_rejects_mismatched_type():
    preset = _make_preset(
        "00000000-0000-0000-0000-000000000098",
        preset_type="text",
    )

    with pytest.raises(ValidationError, match="requires a image_generation preset"):
        await validate_preset_matches_task("image_generation", preset)


@pytest.mark.asyncio
async def test_validate_preset_matches_task_uses_rust_control_plane_when_candidate_write_enabled():
    preset = _make_preset(
        "00000000-0000-0000-0000-000000000098",
        preset_type="text",
        model_name="gpt-4o-mini",
    )

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("app.services.model_config.rust_candidate_write_enabled", lambda: True)
        mock_materialize = AsyncMock(
            return_value={
                "task_type": "main_chat",
                "required_preset_type": "text",
                "actual_preset_type": "text",
                "compatible": True,
                "error": None,
            }
        )
        mp.setattr(
            "app.services.model_config.materialize_candidate_settings_model_preset_validation",
            mock_materialize,
        )
        await validate_preset_matches_task("main_chat", preset)

    mock_materialize.assert_awaited_once_with(
        task_type="main_chat",
        preset_type="text",
    )


@pytest.mark.asyncio
async def test_validate_preset_matches_task_raises_validation_error_from_rust_contract():
    preset = _make_preset(
        "00000000-0000-0000-0000-000000000098",
        preset_type="text",
        model_name="gpt-4o-mini",
    )

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("app.services.model_config.rust_candidate_write_enabled", lambda: True)
        mp.setattr(
            "app.services.model_config.materialize_candidate_settings_model_preset_validation",
            AsyncMock(
                return_value={
                    "task_type": "image_generation",
                    "required_preset_type": "image_generation",
                    "actual_preset_type": "text",
                    "compatible": False,
                    "error": "Task image_generation requires a image_generation preset, got text",
                }
            ),
        )
        with pytest.raises(ValidationError, match="requires a image_generation preset"):
            await validate_preset_matches_task("image_generation", preset)


@pytest.mark.asyncio
async def test_get_accessible_model_preset_missing_keeps_legacy_detail_when_candidate_write_disabled(mock_db):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("app.services.model_config.rust_candidate_write_enabled", lambda: False)
        with pytest.raises(NotFoundError, match="Model Preset not found"):
            await get_accessible_model_preset(
                mock_db,
                user_id=USER_ID,
                preset_id="00000000-0000-0000-0000-0000000000aa",
            )


@pytest.mark.asyncio
async def test_get_accessible_model_preset_missing_uses_rust_detail_when_candidate_write_enabled(mock_db):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("app.services.model_config.rust_candidate_write_enabled", lambda: True)
        mock_materialize = AsyncMock(return_value={"status_code": 404, "detail": "Model Preset not found"})
        mp.setattr(
            "app.services.model_config.materialize_candidate_model_preset_not_found_detail",
            mock_materialize,
        )
        with pytest.raises(NotFoundError, match="Model Preset not found"):
            await get_accessible_model_preset(
                mock_db,
                user_id=USER_ID,
                preset_id="00000000-0000-0000-0000-0000000000ab",
            )

    mock_materialize.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_get_global_model_preset_missing_keeps_legacy_detail_when_candidate_write_disabled(mock_db):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("app.services.model_config.rust_candidate_write_enabled", lambda: False)
        with pytest.raises(NotFoundError, match="Global model preset not found"):
            await get_global_model_preset(
                mock_db,
                preset_id="00000000-0000-0000-0000-0000000000ac",
            )


@pytest.mark.asyncio
async def test_get_global_model_preset_missing_uses_rust_detail_when_candidate_write_enabled(mock_db):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("app.services.model_config.rust_candidate_write_enabled", lambda: True)
        mock_materialize = AsyncMock(return_value={"status_code": 404, "detail": "Model Preset not found"})
        mp.setattr(
            "app.services.model_config.materialize_candidate_model_preset_not_found_detail",
            mock_materialize,
        )
        with pytest.raises(NotFoundError, match="Model Preset not found"):
            await get_global_model_preset(
                mock_db,
                preset_id="00000000-0000-0000-0000-0000000000ad",
            )

    mock_materialize.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_get_global_model_preset_missing_rejects_invalid_rust_payload(mock_db):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("app.services.model_config.rust_candidate_write_enabled", lambda: True)
        mp.setattr(
            "app.services.model_config.materialize_candidate_model_preset_not_found_detail",
            AsyncMock(return_value={"status_code": None, "detail": 404}),
        )
        with pytest.raises(CandidateWriteClientError, match="Rust model preset not-found response validation failed"):
            await get_global_model_preset(
                mock_db,
                preset_id="00000000-0000-0000-0000-0000000000ae",
            )


@pytest.mark.asyncio
async def test_get_accessible_model_preset_missing_rejects_invalid_rust_payload(mock_db):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("app.services.model_config.rust_candidate_write_enabled", lambda: True)
        mp.setattr(
            "app.services.model_config.materialize_candidate_model_preset_not_found_detail",
            AsyncMock(return_value={"status_code": "404", "detail": None}),
        )
        with pytest.raises(CandidateWriteClientError, match="Rust model preset not-found response validation failed"):
            await get_accessible_model_preset(
                mock_db,
                user_id=USER_ID,
                preset_id="00000000-0000-0000-0000-0000000000ad",
            )
