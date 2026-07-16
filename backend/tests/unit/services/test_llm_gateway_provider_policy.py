import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.llm.gateway import (
    _resolve_provider_model_policy,
    ModelPolicy,
)
from app.services.llm.openai_compat_litellm_adapter import OpenAICompatLiteLLMAdapter
from app.services.llm.openai_official_adapter import OfficialOpenAIAdapter
from app.services.rust_candidate_write import CandidateWriteClientError


@pytest.mark.asyncio
async def test_resolve_provider_model_policy_uses_rust_lookup(monkeypatch):
    monkeypatch.setattr("app.services.llm.gateway.rust_candidate_write_enabled", lambda: True)
    monkeypatch.setattr(
        "app.services.llm.gateway.get_settings",
        lambda: SimpleNamespace(OPENAI_COMPAT_LITELLM_ENABLED=True),
    )
    materialize = AsyncMock(
        return_value={
            "provider": "openai",
            "normalized_base_url": "https://api.deepseek.com/v1",
            "adapter_kind": "openai_compat_litellm",
            "adapter_error": None,
            "capability_allowed": True,
            "capability_error": None,
        }
    )
    monkeypatch.setattr(
        "app.services.llm.gateway.materialize_candidate_provider_model_policy_lookup",
        materialize,
    )

    base_url, adapter_cls = await _resolve_provider_model_policy(
        provider="openai",
        base_url="https://api.deepseek.com",
        task_type="main_chat",
    )

    assert base_url == "https://api.deepseek.com/v1"
    assert adapter_cls is OpenAICompatLiteLLMAdapter
    materialize.assert_awaited_once_with(
        provider="openai",
        base_url="https://api.deepseek.com",
        openai_compat_litellm_enabled=True,
        task_type="main_chat",
    )


@pytest.mark.asyncio
async def test_resolve_provider_model_policy_raises_value_error_from_rust_capability(monkeypatch):
    monkeypatch.setattr("app.services.llm.gateway.rust_candidate_write_enabled", lambda: True)
    monkeypatch.setattr(
        "app.services.llm.gateway.get_settings",
        lambda: SimpleNamespace(OPENAI_COMPAT_LITELLM_ENABLED=False),
    )
    monkeypatch.setattr(
        "app.services.llm.gateway.materialize_candidate_provider_model_policy_lookup",
        AsyncMock(
            return_value={
                "provider": "claude",
                "normalized_base_url": None,
                "adapter_kind": "claude",
                "adapter_error": None,
                "capability_allowed": False,
                "capability_error": "invalid input: Provider 'claude' does not support embedding",
            }
        ),
    )

    with pytest.raises(ValueError, match="does not support embedding"):
        await _resolve_provider_model_policy(
            provider="claude",
            base_url=None,
            task_type="embedding",
        )


@pytest.mark.asyncio
async def test_resolve_provider_model_policy_rejects_invalid_rust_payload(monkeypatch):
    monkeypatch.setattr("app.services.llm.gateway.rust_candidate_write_enabled", lambda: True)
    monkeypatch.setattr(
        "app.services.llm.gateway.get_settings",
        lambda: SimpleNamespace(OPENAI_COMPAT_LITELLM_ENABLED=False),
    )
    monkeypatch.setattr(
        "app.services.llm.gateway.materialize_candidate_provider_model_policy_lookup",
        AsyncMock(
            return_value={
                "provider": "openai",
                "normalized_base_url": "https://api.openai.com/v1",
                "adapter_kind": None,
                "adapter_error": None,
                "capability_allowed": True,
                "capability_error": None,
            }
        ),
    )

    with pytest.raises(CandidateWriteClientError, match="invalid adapter_error"):
        await _resolve_provider_model_policy(
            provider="openai",
            base_url=None,
            task_type="main_chat",
        )


@pytest.mark.asyncio
async def test_model_policy_resolve_from_preset_uses_rust_provider_policy(monkeypatch):
    preset = MagicMock()
    preset.id = "00000000-0000-0000-0000-0000000000c1"
    preset.provider = "openai"
    preset.model_name = "gpt-4o"
    preset.base_url = None
    preset.encrypted_key = "enc"
    preset.input_price_per_million = 1.0
    preset.cache_write_input_price_per_million = 0.1
    preset.cache_read_input_price_per_million = 0.0
    preset.output_price_per_million = 2.0

    db = AsyncMock()
    result = MagicMock()
    result.scalar_one_or_none.return_value = preset
    db.execute = AsyncMock(return_value=result)

    monkeypatch.setattr("app.services.llm.gateway.rust_candidate_write_enabled", lambda: True)
    materialize = AsyncMock(
        return_value={
            "provider": "openai",
            "normalized_base_url": None,
            "adapter_kind": "official_openai",
            "adapter_error": None,
            "capability_allowed": True,
            "capability_error": None,
        }
    )
    monkeypatch.setattr(
        "app.services.llm.gateway.get_settings",
        lambda: SimpleNamespace(OPENAI_COMPAT_LITELLM_ENABLED=False),
    )
    monkeypatch.setattr(
        "app.services.llm.gateway.materialize_candidate_provider_model_policy_lookup",
        materialize,
    )
    monkeypatch.setattr(
        "app.services.model_config.validate_preset_matches_task",
        AsyncMock(),
    )

    with patch("app.services.crypto.decrypt_api_key", return_value="sk-test"):
        adapter = await ModelPolicy.resolve_from_preset(
            db,
            preset.id,
            user_id=uuid.uuid4(),
            task_type="main_chat",
        )

    assert isinstance(adapter, OfficialOpenAIAdapter)
    assert adapter.model == "gpt-4o"
    assert adapter.base_url == "https://api.openai.com/v1"
    materialize.assert_awaited_once_with(
        provider="openai",
        base_url=None,
        openai_compat_litellm_enabled=False,
        task_type="main_chat",
    )


@pytest.mark.asyncio
async def test_model_policy_resolve_from_preset_uses_rust_missing_preset_detail(monkeypatch):
    preset_id = "00000000-0000-0000-0000-0000000000d4"
    db = AsyncMock()
    result = MagicMock()
    result.scalar_one_or_none.return_value = None
    db.execute = AsyncMock(return_value=result)

    monkeypatch.setattr("app.services.llm.gateway.rust_candidate_write_enabled", lambda: True)
    materialize = AsyncMock(return_value={"status_code": 404, "detail": "Model Preset not found"})
    monkeypatch.setattr(
        "app.services.llm.gateway.materialize_candidate_model_preset_not_found_detail",
        materialize,
    )

    with pytest.raises(ValueError, match="Model Preset not found"):
        await ModelPolicy.resolve_from_preset(
            db,
            preset_id,
            user_id=uuid.uuid4(),
            task_type="main_chat",
        )

    materialize.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_model_policy_resolve_from_preset_rejects_invalid_rust_missing_preset_payload(monkeypatch):
    preset_id = "00000000-0000-0000-0000-0000000000d5"
    db = AsyncMock()
    result = MagicMock()
    result.scalar_one_or_none.return_value = None
    db.execute = AsyncMock(return_value=result)

    monkeypatch.setattr("app.services.llm.gateway.rust_candidate_write_enabled", lambda: True)
    monkeypatch.setattr(
        "app.services.llm.gateway.materialize_candidate_model_preset_not_found_detail",
        AsyncMock(return_value={"status_code": "404", "detail": None}),
    )

    with pytest.raises(CandidateWriteClientError, match="Rust model preset not-found response validation failed"):
        await ModelPolicy.resolve_from_preset(
            db,
            preset_id,
            user_id=uuid.uuid4(),
            task_type="main_chat",
        )


@pytest.mark.asyncio
async def test_model_policy_resolve_uses_rust_missing_provider_credential_detail(monkeypatch):
    profile = MagicMock()
    profile.provider = "openai"
    profile.model = "gpt-4o"
    profile.config = {}

    profile_result = MagicMock()
    profile_result.scalar_one_or_none.return_value = profile
    missing_credential_result = MagicMock()
    missing_credential_result.scalar_one_or_none.return_value = None
    missing_preset_result = MagicMock()
    missing_preset_result.scalar_one_or_none.return_value = None

    db = AsyncMock()
    db.execute = AsyncMock(
        side_effect=[profile_result, missing_credential_result, missing_preset_result]
    )

    monkeypatch.setattr("app.services.llm.gateway.rust_candidate_write_enabled", lambda: True)
    materialize = AsyncMock(
        return_value={"status_code": 404, "detail": "User Provider Credential not found"}
    )
    monkeypatch.setattr(
        "app.services.llm.gateway.materialize_candidate_provider_credential_not_found_detail",
        materialize,
    )

    with pytest.raises(ValueError, match="User Provider Credential not found"):
        await ModelPolicy.resolve(
            db,
            user_id="00000000-0000-0000-0000-0000000000e1",
            task_type="main_chat",
            decrypt_fn=lambda value: value,
        )

    materialize.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_model_policy_resolve_rejects_invalid_rust_missing_provider_credential_payload(monkeypatch):
    profile = MagicMock()
    profile.provider = "openai"
    profile.model = "gpt-4o"
    profile.config = {}

    profile_result = MagicMock()
    profile_result.scalar_one_or_none.return_value = profile
    missing_credential_result = MagicMock()
    missing_credential_result.scalar_one_or_none.return_value = None
    missing_preset_result = MagicMock()
    missing_preset_result.scalar_one_or_none.return_value = None

    db = AsyncMock()
    db.execute = AsyncMock(
        side_effect=[profile_result, missing_credential_result, missing_preset_result]
    )

    monkeypatch.setattr("app.services.llm.gateway.rust_candidate_write_enabled", lambda: True)
    monkeypatch.setattr(
        "app.services.llm.gateway.materialize_candidate_provider_credential_not_found_detail",
        AsyncMock(return_value={"status_code": None, "detail": 404}),
    )

    with pytest.raises(CandidateWriteClientError, match="Rust provider credential not-found response validation failed"):
        await ModelPolicy.resolve(
            db,
            user_id="00000000-0000-0000-0000-0000000000e2",
            task_type="main_chat",
            decrypt_fn=lambda value: value,
        )
