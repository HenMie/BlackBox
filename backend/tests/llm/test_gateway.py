"""Tests for app.services.llm.gateway – ModelPolicy.resolve adapter resolution."""

import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest
from unittest.mock import patch

from app.exceptions import ValidationError
from app.services.llm.gateway import ModelPolicy
from app.services.llm.openai_adapter import OpenAIAdapter
from app.services.llm.openai_compat_adapter import OpenAICompatAdapter
from app.services.llm.openai_compat_litellm_adapter import OpenAICompatLiteLLMAdapter
from app.services.llm.openai_official_adapter import OfficialOpenAIAdapter
from app.services.llm.gemini_adapter import GeminiAdapter
from tests.conftest import USER_ID


def _make_profile(provider: str, model: str, task_type: str, config: dict | None = None):
    """Build a mock UserModelProfile."""
    p = MagicMock()
    p.provider = provider
    p.model = model
    p.task_type = task_type
    p.config = config
    return p


def _make_credential(provider: str, encrypted_key: str = "enc-key-123"):
    """Build a mock UserProviderCredential."""
    c = MagicMock()
    c.provider = provider
    c.encrypted_key = encrypted_key
    c.is_valid = True
    return c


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


def _build_db(profile, credential):
    """Build a mock db whose execute() returns profile then credential."""
    db = AsyncMock()
    call_count = 0

    async def _execute(stmt):
        nonlocal call_count
        call_count += 1
        result = MagicMock()
        if call_count == 1:
            result.scalar_one_or_none.return_value = profile
        else:
            result.scalar_one_or_none.return_value = credential
        return result

    db.execute = AsyncMock(side_effect=_execute)
    return db


def _make_admin_default(preset_id: uuid.UUID):
    item = MagicMock()
    item.model_preset_id = preset_id
    return item


class TestModelPolicyResolve:
    @pytest.mark.asyncio
    async def test_resolve_openai_adapter(self):
        """Resolves an OpenAI profile to an OpenAIAdapter with correct model and key."""
        profile = _make_profile("openai", "gpt-4o", "main_chat")
        credential = _make_credential("openai")
        db = _build_db(profile, credential)

        def decrypt_fn(value: str) -> str:
            return f"decrypted-{value}"

        adapter = await ModelPolicy.resolve(db, USER_ID, "main_chat", decrypt_fn=decrypt_fn)

        assert isinstance(adapter, OpenAIAdapter)
        assert adapter.model == "gpt-4o"
        assert adapter.api_key == "decrypted-enc-key-123"

    @pytest.mark.asyncio
    async def test_resolve_deepseek_via_openai_custom_base_url(self):
        """DeepSeek is used via OpenAI adapter with custom base_url config."""
        profile = _make_profile(
            "openai", "deepseek-chat", "main_chat",
            config={"base_url": "https://api.deepseek.com"},
        )
        credential = _make_credential("openai")
        db = _build_db(profile, credential)

        with patch(
            "app.services.llm.gateway.get_settings",
            return_value=MagicMock(OPENAI_COMPAT_LITELLM_ENABLED=False),
        ):
            adapter = await ModelPolicy.resolve(
                db,
                USER_ID,
                "main_chat",
                decrypt_fn=lambda x: x,
            )

        assert isinstance(adapter, OpenAICompatAdapter)
        assert isinstance(adapter, OpenAIAdapter)
        assert adapter.model == "deepseek-chat"
        assert adapter.base_url == "https://api.deepseek.com/v1"

    @pytest.mark.asyncio
    async def test_resolve_custom_base_url_routes_to_litellm_when_flag_enabled(self):
        profile = _make_profile(
            "openai",
            "deepseek-chat",
            "main_chat",
            config={"base_url": "https://api.deepseek.com"},
        )
        credential = _make_credential("openai")
        db = _build_db(profile, credential)

        with patch(
            "app.services.llm.gateway.get_settings",
            return_value=MagicMock(OPENAI_COMPAT_LITELLM_ENABLED=True),
        ):
            adapter = await ModelPolicy.resolve(
                db,
                USER_ID,
                "main_chat",
                decrypt_fn=lambda x: x,
            )

        assert isinstance(adapter, OpenAICompatLiteLLMAdapter)
        assert isinstance(adapter, OpenAIAdapter)
        assert adapter.base_url == "https://api.deepseek.com/v1"

    @pytest.mark.asyncio
    async def test_resolve_official_openai_routes_to_official_adapter(self):
        profile = _make_profile("openai", "gpt-4o", "main_chat")
        credential = _make_credential("openai")
        db = _build_db(profile, credential)

        with patch(
            "app.services.llm.gateway.get_settings",
            return_value=MagicMock(OPENAI_COMPAT_LITELLM_ENABLED=True),
        ):
            adapter = await ModelPolicy.resolve(
                db,
                USER_ID,
                "main_chat",
                decrypt_fn=lambda x: x,
            )

        assert isinstance(adapter, OfficialOpenAIAdapter)
        assert isinstance(adapter, OpenAIAdapter)

    @pytest.mark.asyncio
    async def test_resolve_official_openai_base_url_routes_to_official_adapter(self):
        profile = _make_profile(
            "openai",
            "gpt-4o",
            "main_chat",
            config={"base_url": "https://api.openai.com"},
        )
        credential = _make_credential("openai")
        db = _build_db(profile, credential)

        with patch(
            "app.services.llm.gateway.get_settings",
            return_value=MagicMock(OPENAI_COMPAT_LITELLM_ENABLED=True),
        ):
            adapter = await ModelPolicy.resolve(
                db,
                USER_ID,
                "main_chat",
                decrypt_fn=lambda x: x,
            )

        assert isinstance(adapter, OfficialOpenAIAdapter)
        assert adapter.base_url == "https://api.openai.com/v1"

    @pytest.mark.asyncio
    async def test_resolve_gemini_adapter(self):
        """Resolves a Gemini profile to a GeminiAdapter."""
        profile = _make_profile("gemini", "gemini-pro", "main_chat")
        credential = _make_credential("gemini")
        db = _build_db(profile, credential)

        adapter = await ModelPolicy.resolve(db, USER_ID, "main_chat", decrypt_fn=lambda x: x)

        assert isinstance(adapter, GeminiAdapter)

    @pytest.mark.asyncio
    async def test_image_only_provider_rejects_non_image_task(self):
        """NovelAI (image-only) raises ValueError for non-image_generation tasks."""
        profile = _make_profile("novelai", "nai-v3", "main_chat")
        credential = _make_credential("novelai")
        db = _build_db(profile, credential)

        with pytest.raises(ValueError, match="only supports image_generation"):
            await ModelPolicy.resolve(db, USER_ID, "main_chat", decrypt_fn=lambda x: x)

    @pytest.mark.asyncio
    async def test_no_embed_provider_rejects_embedding(self):
        """Claude raises ValueError for embedding task_type."""
        profile = _make_profile("claude", "claude-3-opus", "embedding")
        credential = _make_credential("claude")
        db = _build_db(profile, credential)

        with pytest.raises(ValueError, match="does not support embedding"):
            await ModelPolicy.resolve(db, USER_ID, "embedding", decrypt_fn=lambda x: x)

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
    async def test_missing_credential_raises(self):
        """ValueError when no valid API key exists for the provider."""
        profile = _make_profile("openai", "gpt-4o", "main_chat")
        db = AsyncMock()
        call_count = 0

        async def _execute(stmt):
            nonlocal call_count
            call_count += 1
            result = MagicMock()
            if call_count == 1:
                result.scalar_one_or_none.return_value = profile
            else:
                result.scalar_one_or_none.return_value = None  # no credential
            return result

        db.execute = AsyncMock(side_effect=_execute)

        with pytest.raises(ValueError, match="No valid API key"):
            await ModelPolicy.resolve(db, USER_ID, "main_chat", decrypt_fn=lambda x: x)

    @pytest.mark.asyncio
    async def test_missing_credential_keeps_legacy_detail_when_candidate_write_disabled(self):
        profile = _make_profile("openai", "gpt-4o", "main_chat")
        db = AsyncMock()
        call_count = 0

        async def _execute(stmt):
            nonlocal call_count
            call_count += 1
            result = MagicMock()
            if call_count == 1:
                result.scalar_one_or_none.return_value = profile
            else:
                result.scalar_one_or_none.return_value = None
            return result

        db.execute = AsyncMock(side_effect=_execute)

        with patch("app.services.llm.gateway.rust_candidate_write_enabled", return_value=False):
            with pytest.raises(ValueError, match="No valid API key for provider=openai"):
                await ModelPolicy.resolve(db, USER_ID, "main_chat", decrypt_fn=lambda x: x)

    @pytest.mark.asyncio
    async def test_custom_base_url_from_config(self):
        """Custom base_url in profile.config overrides the default."""
        profile = _make_profile(
            "openai", "gpt-4o", "main_chat",
            config={"base_url": "https://custom.api.com/v1"},
        )
        credential = _make_credential("openai")
        db = _build_db(profile, credential)

        adapter = await ModelPolicy.resolve(db, USER_ID, "main_chat", decrypt_fn=lambda x: x)

        assert adapter.base_url == "https://custom.api.com/v1"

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
    async def test_resolve_from_preset_missing_preset_keeps_legacy_detail_when_candidate_write_disabled(self):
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
            model_name="text-embedding-3-large",
            preset_type="embedding",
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
            adapter = await ModelPolicy.resolve(db, USER_ID, "embedding")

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
            await ModelPolicy.resolve(db, USER_ID, "embedding")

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

        with pytest.raises(ValidationError, match="requires a embedding preset"):
            await ModelPolicy.resolve(db, USER_ID, "embedding")

    @pytest.mark.asyncio
    async def test_resolve_rejects_mismatched_profile_preset(self):
        preset_id = uuid.uuid4()
        profile = _make_profile(
            "openai",
            "text-embedding-3-large",
            "embedding",
            config={"model_preset_id": str(preset_id)},
        )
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

        with pytest.raises(ValidationError, match="requires a embedding preset"):
            await ModelPolicy.resolve(db, USER_ID, "embedding")

    @pytest.mark.asyncio
    async def test_resolve_does_not_fallback_when_profile_preset_is_missing(self):
        preset_id = uuid.uuid4()
        profile = _make_profile(
            "openai",
            "gpt-4o",
            "main_chat",
            config={"model_preset_id": str(preset_id)},
        )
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
