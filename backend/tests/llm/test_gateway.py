"""Tests for app.services.llm.gateway – ModelPolicy.resolve adapter resolution."""

import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest
from unittest.mock import patch

from app.exceptions import ValidationError
from app.services.llm.gateway import ModelPolicy
from app.services.llm.openai_adapter import OpenAIAdapter
from tests.conftest import USER_ID


def _make_profile(task_type: str, model_preset_id: uuid.UUID):
    """Build a mock UserModelProfile."""
    p = MagicMock()
    p.task_type = task_type
    p.model_preset_id = model_preset_id
    return p


def _make_preset(**overrides):
    preset = MagicMock()
    preset.id = uuid.uuid4()
    preset.provider = "openai"
    preset.model_name = "gpt-4o"
    preset.base_url = "https://api.openai.com/v1"
    preset.encrypted_key = "enc-key-123"
    preset.input_price_per_million = 1.2
    preset.cache_write_input_price_per_million = 0.2
    preset.cache_read_input_price_per_million = 0.0
    preset.output_price_per_million = 4.8
    for key, value in overrides.items():
        setattr(preset, key, value)
    return preset


def _make_admin_default(preset_id: uuid.UUID):
    item = MagicMock()
    item.model_preset_id = preset_id
    return item


class TestModelPolicyResolve:
    @pytest.mark.asyncio
    async def test_resolve_rejects_unknown_task_before_database_lookup(self):
        db = AsyncMock()

        with pytest.raises(ValidationError, match="Unsupported task_type: unknown_task"):
            await ModelPolicy.resolve(db, USER_ID, "unknown_task", decrypt_fn=lambda x: x)

        db.execute.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_missing_profile_raises(self):
        """ValueError when no UserModelProfile exists for the task_type."""
        db = AsyncMock()
        result = MagicMock()
        result.scalar_one_or_none.return_value = None
        db.execute = AsyncMock(side_effect=[result, result])

        with pytest.raises(ValueError, match="No model configured"):
            await ModelPolicy.resolve(db, USER_ID, "main_chat", decrypt_fn=lambda x: x)

    @pytest.mark.asyncio
    async def test_resolve_from_preset_injects_pricing(self):
        preset = _make_preset()
        db = AsyncMock()
        result = MagicMock()
        result.scalar_one_or_none.return_value = preset
        db.execute = AsyncMock(return_value=result)

        with patch("app.services.crypto.decrypt_api_key", return_value="sk-test"):
            adapter = await ModelPolicy.resolve_from_preset(
                db,
                preset.id,
                user_id=USER_ID,
            )

        assert isinstance(adapter, OpenAIAdapter)
        assert adapter.pricing.model_preset_id == preset.id
        assert adapter.pricing.input_price_per_million == 1.2
        assert adapter.pricing.cache_write_input_price_per_million == 0.2
        assert adapter.pricing.cache_read_input_price_per_million == 0.0
        assert adapter.pricing.output_price_per_million == 4.8

    @pytest.mark.asyncio
    async def test_resolve_from_preset_rejects_inaccessible_preset_before_decrypt(self):
        preset_id = uuid.uuid4()
        db = AsyncMock()
        result = MagicMock()
        result.scalar_one_or_none.return_value = None
        db.execute = AsyncMock(return_value=result)

        with patch("app.services.crypto.decrypt_api_key") as decrypt:
            with pytest.raises(ValueError, match=rf"ModelPreset not found: {preset_id}"):
                await ModelPolicy.resolve_from_preset(
                    db,
                    preset_id,
                    user_id=USER_ID,
                )

        decrypt.assert_not_called()

        statement = str(db.execute.await_args.args[0])
        assert "model_presets.user_id IS NULL" in statement
        assert "model_presets.user_id =" in statement

    @pytest.mark.asyncio
    async def test_resolve_from_preset_missing_preset_raises_when_candidate_write_disabled(self):
        missing_preset_id = uuid.uuid4()
        db = AsyncMock()
        result = MagicMock()
        result.scalar_one_or_none.return_value = None
        db.execute = AsyncMock(return_value=result)

        with patch("app.services.llm.gateway.rust_candidate_write_enabled", return_value=False):
            with pytest.raises(ValueError, match=rf"ModelPreset not found: {missing_preset_id}"):
                await ModelPolicy.resolve_from_preset(
                    db,
                    missing_preset_id,
                    user_id=USER_ID,
                )

    @pytest.mark.asyncio
    async def test_resolve_uses_admin_default_when_user_profile_missing(self):
        preset = _make_preset(
            model_name="gpt-4o-mini",
            preset_type="text",
        )
        no_profile = MagicMock()
        no_profile.scalar_one_or_none.return_value = None
        admin_default_result = MagicMock()
        admin_default_result.scalar_one_or_none.return_value = _make_admin_default(preset.id)
        preset_result = MagicMock()
        preset_result.scalar_one_or_none.return_value = preset
        db = AsyncMock()
        db.execute = AsyncMock(side_effect=[no_profile, admin_default_result, preset_result])

        with patch("app.services.crypto.decrypt_api_key", return_value="sk-test"):
            adapter = await ModelPolicy.resolve(db, USER_ID, "main_chat")

        assert isinstance(adapter, OpenAIAdapter)
        assert adapter.model == preset.model_name
        preset_statement = str(db.execute.await_args_list[2].args[0])
        assert "model_presets.user_id IS NULL" in preset_statement
        assert "model_presets.user_id =" not in preset_statement

    @pytest.mark.asyncio
    async def test_resolve_missing_profile_and_admin_default_raises_explicitly(self):
        no_profile = MagicMock()
        no_profile.scalar_one_or_none.return_value = None
        no_default = MagicMock()
        no_default.scalar_one_or_none.return_value = None
        db = AsyncMock()
        db.execute = AsyncMock(side_effect=[no_profile, no_default])

        with pytest.raises(ValueError, match="Admin default is not configured"):
            await ModelPolicy.resolve(db, USER_ID, "main_chat")

    @pytest.mark.asyncio
    async def test_resolve_rejects_mismatched_admin_default_preset(self):
        preset = _make_preset(
            model_name="gpt-4o-mini",
            preset_type="text",
        )
        no_profile = MagicMock()
        no_profile.scalar_one_or_none.return_value = None
        admin_default_result = MagicMock()
        admin_default_result.scalar_one_or_none.return_value = _make_admin_default(preset.id)
        preset_result = MagicMock()
        preset_result.scalar_one_or_none.return_value = preset
        db = AsyncMock()
        db.execute = AsyncMock(side_effect=[no_profile, admin_default_result, preset_result])

        with pytest.raises(ValidationError, match="requires a image_generation preset"):
            await ModelPolicy.resolve(db, USER_ID, "image_generation")

    @pytest.mark.asyncio
    async def test_resolve_rejects_mismatched_profile_preset(self):
        preset_id = uuid.uuid4()
        profile = _make_profile("image_generation", preset_id)
        preset = _make_preset(
            id=preset_id,
            model_name="gpt-4o-mini",
            preset_type="text",
        )
        db = AsyncMock()
        profile_result = MagicMock()
        profile_result.scalar_one_or_none.return_value = profile
        preset_result = MagicMock()
        preset_result.scalar_one_or_none.return_value = preset
        db.execute = AsyncMock(side_effect=[profile_result, preset_result])

        with pytest.raises(ValidationError, match="requires a image_generation preset"):
            await ModelPolicy.resolve(db, USER_ID, "image_generation")

    @pytest.mark.asyncio
    async def test_resolve_does_not_fallback_when_profile_preset_is_missing(self):
        preset_id = uuid.uuid4()
        profile = _make_profile("main_chat", preset_id)
        profile_result = MagicMock()
        profile_result.scalar_one_or_none.return_value = profile
        missing_preset_result = MagicMock()
        missing_preset_result.scalar_one_or_none.return_value = None
        db = AsyncMock()
        db.execute = AsyncMock(
            side_effect=[profile_result, missing_preset_result]
        )

        with patch(
            "app.services.llm.gateway.rust_candidate_write_enabled",
            return_value=False,
        ):
            with pytest.raises(ValueError, match=rf"ModelPreset not found: {preset_id}"):
                await ModelPolicy.resolve(db, USER_ID, "main_chat")

        assert db.execute.await_count == 2
