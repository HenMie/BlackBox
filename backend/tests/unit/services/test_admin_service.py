import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.exceptions import NotFoundError
from app.models.provider import ModelPreset
from app.services.admin import get_model_preset
from app.services.rust_candidate_write import CandidateWriteClientError

PRESET_ID = uuid.UUID("00000000-0000-0000-0000-0000000000f1")


def _make_preset(**overrides) -> ModelPreset:
    preset = ModelPreset()
    preset.id = overrides.get("id", PRESET_ID)
    preset.user_id = overrides.get("user_id")
    preset.provider = overrides.get("provider", "openai")
    preset.model_name = overrides.get("model_name", "gpt-4o-mini")
    preset.preset_type = overrides.get("preset_type", "text")
    return preset


@pytest.mark.asyncio
async def test_get_model_preset_found_canonicalizes_preset_type(mock_db):
    preset = _make_preset(preset_type="embed", model_name="text-embedding-3-large")
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=preset)
    mock_db.execute = AsyncMock(return_value=result)

    with pytest.MonkeyPatch.context() as mp:
        mock_canonicalize = AsyncMock(return_value="embedding")
        mp.setattr("app.services.admin.canonicalize_stored_preset_type", mock_canonicalize)

        returned = await get_model_preset(mock_db, PRESET_ID)

    assert returned is preset
    assert returned.preset_type == "embedding"
    mock_canonicalize.assert_awaited_once_with(
        "embed",
        "openai",
        "text-embedding-3-large",
    )


@pytest.mark.asyncio
async def test_get_model_preset_missing_keeps_legacy_detail_when_candidate_write_disabled(mock_db):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("app.services.admin.rust_candidate_write_enabled", lambda: False)
        with pytest.raises(NotFoundError, match="Model preset not found"):
            await get_model_preset(mock_db, PRESET_ID)


@pytest.mark.asyncio
async def test_get_model_preset_missing_uses_rust_detail_when_candidate_write_enabled(mock_db):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("app.services.admin.rust_candidate_write_enabled", lambda: True)
        mock_materialize = AsyncMock(
            return_value={"status_code": 404, "detail": "Model Preset not found"}
        )
        mp.setattr(
            "app.services.admin.materialize_candidate_model_preset_not_found_detail",
            mock_materialize,
        )
        with pytest.raises(NotFoundError, match="Model Preset not found"):
            await get_model_preset(mock_db, PRESET_ID)

    mock_materialize.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_get_model_preset_missing_rejects_invalid_rust_payload(mock_db):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("app.services.admin.rust_candidate_write_enabled", lambda: True)
        mp.setattr(
            "app.services.admin.materialize_candidate_model_preset_not_found_detail",
            AsyncMock(return_value={"status_code": "404", "detail": None}),
        )
        with pytest.raises(
            CandidateWriteClientError,
            match="Rust model preset not-found response validation failed",
        ):
            await get_model_preset(mock_db, PRESET_ID)
