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
    profile.task_type = overrides.get("task_type", "table_fill")
    profile.provider = overrides.get("provider", "openai")
    profile.model = overrides.get("model", "gpt-4o-mini")
    profile.config = overrides.get("config")
    profile.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    profile.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    return profile


def _make_admin_default(preset_id, *, task_type: str = "embedding") -> AdminModelTaskDefault:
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
    return preset


@pytest.mark.asyncio
async def test_list_effective_model_profiles_follows_admin_default(mock_db):
    preset_id = "00000000-0000-0000-0000-000000000097"
    preset = _make_preset(
        preset_id,
        name="Embedding Default",
        model_name="text-embedding-3-large",
        preset_type="embedding",
    )
    admin_default = _make_admin_default(preset_id, task_type="embedding")
    mock_db.execute = AsyncMock(side_effect=[
        _make_scalars_result([]),
        _make_scalars_result([admin_default]),
        _make_scalars_result([preset]),
    ])

    responses = await list_effective_model_profiles(mock_db, user_id=USER_ID)

    embedding = next(item for item in responses if item.task_type == "embedding")
    table_fill = next(item for item in responses if item.task_type == "table_fill")
    assert embedding.assignment_mode == "follow_admin"
    assert embedding.provider == "openai"
    assert embedding.model == "text-embedding-3-large"
    assert table_fill.is_admin_default_configured is False


@pytest.mark.asyncio
async def test_list_effective_model_profiles_marks_legacy_custom(mock_db):
    profile = _make_profile(config=None)
    mock_db.execute = AsyncMock(side_effect=[
        _make_scalars_result([profile]),
        _make_scalars_result([]),
    ])

    responses = await list_effective_model_profiles(mock_db, user_id=USER_ID)

    table_fill = next(item for item in responses if item.task_type == "table_fill")
    assert table_fill.assignment_mode == "custom"
    assert table_fill.is_legacy_custom_config is True
    assert table_fill.provider == "openai"


@pytest.mark.asyncio
async def test_set_custom_model_profile_updates_existing_record(mock_db):
    profile = _make_profile(config=None)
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
        task_type="table_fill",
        preset=preset,
    )

    assert returned is profile
    assert profile.provider == "gemini"
    assert profile.model == "gemini-2.5-flash"
    assert profile.config == {"model_preset_id": str(preset.id)}
    mock_db.add.assert_not_called()


@pytest.mark.asyncio
async def test_clear_custom_model_profile_deletes_existing_record(mock_db):
    profile = _make_profile(config=None)
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=profile)
    mock_db.execute = AsyncMock(return_value=result)

    await clear_custom_model_profile(
        mock_db,
        user_id=USER_ID,
        task_type="table_fill",
    )

    mock_db.delete.assert_awaited_once_with(profile)


@pytest.mark.asyncio
async def test_validate_preset_matches_task_rejects_mismatched_type():
    preset = _make_preset(
        "00000000-0000-0000-0000-000000000098",
        preset_type="text",
    )

    with pytest.raises(ValidationError, match="requires a embedding preset"):
        await validate_preset_matches_task("embedding", preset)


@pytest.mark.asyncio
async def test_validate_preset_matches_task_uses_rust_control_plane_when_candidate_write_enabled():
    preset = _make_preset(
        "00000000-0000-0000-0000-000000000098",
        preset_type="embed",
        model_name="text-embedding-3-large",
    )

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("app.services.model_config.rust_candidate_write_enabled", lambda: True)
        mock_materialize = AsyncMock(
            return_value={
                "task_type": "embedding",
                "required_preset_type": "embedding",
                "actual_preset_type": "embedding",
                "compatible": True,
                "error": None,
            }
        )
        mp.setattr(
            "app.services.model_config.materialize_candidate_settings_model_preset_validation",
            mock_materialize,
        )
        await validate_preset_matches_task("embedding", preset)

    mock_materialize.assert_awaited_once_with(
        task_type="embedding",
        preset_type="embed",
        provider="openai",
        model_name="text-embedding-3-large",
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
                    "task_type": "embedding",
                    "required_preset_type": "embedding",
                    "actual_preset_type": "text",
                    "compatible": False,
                    "error": "Task embedding requires a embedding preset, got text",
                }
            ),
        )
        with pytest.raises(ValidationError, match="requires a embedding preset"):
            await validate_preset_matches_task("embedding", preset)


@pytest.mark.asyncio
async def test_get_accessible_model_preset_missing_keeps_legacy_detail_when_candidate_write_disabled(mock_db):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("app.services.model_config.rust_candidate_write_enabled", lambda: False)
        with pytest.raises(NotFoundError, match="Model preset not found"):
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
