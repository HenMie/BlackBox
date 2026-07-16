from __future__ import annotations

import uuid
from collections.abc import Callable

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.model_task_default import AdminModelTaskDefault
from app.models.provider import ModelPreset, UserModelProfile, UserProviderCredential
from app.services.model_config import validate_preset_matches_task
from app.services.llm.base import LLMAdapter, LLMRuntimePricing
from app.services.llm.openai_adapter import OpenAIAdapter
from app.services.llm.openai_compat_adapter import OpenAICompatAdapter
from app.services.llm.openai_compat_litellm_adapter import OpenAICompatLiteLLMAdapter
from app.services.llm.openai_official_adapter import OfficialOpenAIAdapter
from app.services.llm.gemini_adapter import GeminiAdapter
from app.services.llm.claude_adapter import ClaudeAdapter
from app.services.llm.novelai_adapter import NovelAIAdapter
from app.services.rust_candidate_write import (
    CandidateWriteClientError,
    materialize_candidate_model_preset_not_found_detail,
    materialize_candidate_provider_credential_not_found_detail,
    materialize_candidate_provider_model_policy_lookup,
    rust_candidate_write_enabled,
)

_ADAPTER_MAP: dict[str, type[LLMAdapter]] = {
    "openai": OpenAIAdapter,
    "gemini": GeminiAdapter,
    "claude": ClaudeAdapter,
    "novelai": NovelAIAdapter,
}


def _resolve_openai_adapter(base_url: str | None) -> type[LLMAdapter]:
    if not base_url:
        return OfficialOpenAIAdapter
    if "api.openai.com" in base_url.lower():
        return OfficialOpenAIAdapter
    settings = get_settings()
    if settings.OPENAI_COMPAT_LITELLM_ENABLED:
        return OpenAICompatLiteLLMAdapter
    return OpenAICompatAdapter


def _resolve_adapter(provider: str, base_url: str | None) -> type[LLMAdapter] | None:
    if provider == "openai":
        return _resolve_openai_adapter(base_url)
    return _ADAPTER_MAP.get(provider)

_IMAGE_ONLY_PROVIDERS = {"novelai"}
_NO_EMBED_PROVIDERS = {"claude", "novelai"}
_PROVIDER_URL_SUFFIXES: dict[str, str] = {
    "openai": "/v1",
    "gemini": "/v1beta/models",
}


def _normalize_base_url(provider: str, raw_url: str | None) -> str | None:
    if not raw_url:
        return None
    url = raw_url.rstrip("/")
    suffix = _PROVIDER_URL_SUFFIXES.get(provider)
    if suffix and not url.endswith(suffix):
        url += suffix
    return url


async def _resolve_provider_model_policy(
    *,
    provider: str,
    base_url: str | None,
    task_type: str | None,
) -> tuple[str | None, type[LLMAdapter] | None]:
    normalized_base_url = _normalize_base_url(provider, base_url)
    if not rust_candidate_write_enabled():
        if task_type is not None:
            if provider in _IMAGE_ONLY_PROVIDERS and task_type != "image_generation":
                raise ValueError(f"Provider '{provider}' only supports image_generation, not {task_type}")
            if provider in _NO_EMBED_PROVIDERS and task_type == "embedding":
                raise ValueError(f"Provider '{provider}' does not support embedding")
        adapter_cls = _resolve_adapter(provider, normalized_base_url)
        return normalized_base_url, adapter_cls

    settings = get_settings()
    body = await materialize_candidate_provider_model_policy_lookup(
        provider=provider,
        base_url=base_url,
        openai_compat_litellm_enabled=settings.OPENAI_COMPAT_LITELLM_ENABLED,
        task_type=task_type,
    )

    capability_allowed = body.get("capability_allowed")
    if not isinstance(capability_allowed, bool):
        raise CandidateWriteClientError(
            "Rust provider-model-policy lookup returned invalid capability_allowed",
            body=body,
        )
    if not capability_allowed:
        capability_error = body.get("capability_error")
        if not isinstance(capability_error, str) or not capability_error:
            raise CandidateWriteClientError(
                "Rust provider-model-policy lookup returned invalid capability_error",
                body=body,
            )
        raise ValueError(capability_error)

    normalized = body.get("normalized_base_url")
    if normalized is not None and not isinstance(normalized, str):
        raise CandidateWriteClientError(
            "Rust provider-model-policy lookup returned invalid normalized_base_url",
            body=body,
        )

    adapter_kind = body.get("adapter_kind")
    if adapter_kind is None:
        adapter_error = body.get("adapter_error")
        if not isinstance(adapter_error, str) or not adapter_error:
            raise CandidateWriteClientError(
                "Rust provider-model-policy lookup returned invalid adapter_error",
                body=body,
            )
        raise ValueError(adapter_error)
    if not isinstance(adapter_kind, str):
        raise CandidateWriteClientError(
            "Rust provider-model-policy lookup returned invalid adapter_kind",
            body=body,
        )

    adapter_map: dict[str, type[LLMAdapter]] = {
        "official_openai": OfficialOpenAIAdapter,
        "openai_compat": OpenAICompatAdapter,
        "openai_compat_litellm": OpenAICompatLiteLLMAdapter,
        "gemini": GeminiAdapter,
        "claude": ClaudeAdapter,
        "novelai": NovelAIAdapter,
    }
    adapter_cls = adapter_map.get(adapter_kind)
    if adapter_cls is None:
        raise CandidateWriteClientError(
            "Rust provider-model-policy lookup returned unknown adapter_kind",
            body=body,
        )
    return normalized, adapter_cls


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


def _validate_provider_credential_http_error_detail(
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


async def _materialize_provider_credential_not_found_detail() -> str:
    payload = await materialize_candidate_provider_credential_not_found_detail()
    return _validate_provider_credential_http_error_detail(
        payload,
        error_message="Rust provider credential not-found response validation failed",
    )


def _build_pricing(
    preset: ModelPreset,
    *,
    include_pricing: bool,
) -> LLMRuntimePricing:
    if not include_pricing:
        return LLMRuntimePricing()
    return LLMRuntimePricing(
        model_preset_id=preset.id,
        input_price_per_million=preset.input_price_per_million,
        cache_write_input_price_per_million=preset.cache_write_input_price_per_million,
        cache_read_input_price_per_million=preset.cache_read_input_price_per_million,
        output_price_per_million=preset.output_price_per_million,
    )


class ModelPolicy:
    """Resolves a (user_id, task_type) pair to a configured LLMAdapter instance."""

    @staticmethod
    async def resolve(
        db: AsyncSession,
        user_id: uuid.UUID,
        task_type: str,
        decrypt_fn: Callable[[str], str] | None = None,
    ) -> LLMAdapter:
        result = await db.execute(
            select(UserModelProfile).where(
                UserModelProfile.user_id == user_id,
                UserModelProfile.task_type == task_type,
            )
        )
        profile = result.scalar_one_or_none()
        if not profile:
            admin_default_result = await db.execute(
                select(AdminModelTaskDefault).where(
                    AdminModelTaskDefault.task_type == task_type,
                )
            )
            admin_default = admin_default_result.scalar_one_or_none()
            if admin_default:
                return await ModelPolicy.resolve_from_preset(
                    db,
                    admin_default.model_preset_id,
                    user_id=None,
                    task_type=task_type,
                )
            raise ValueError(
                f"No model configured for task_type={task_type}. "
                "Admin default is not configured.",
            )

        provider = profile.provider
        model = profile.model

        config = profile.config or {}
        preset_id = config.get("model_preset_id")
        if preset_id:
            return await ModelPolicy.resolve_from_preset(
                db,
                uuid.UUID(str(preset_id)),
                user_id=user_id,
                task_type=task_type,
            )

        result = await db.execute(
            select(UserProviderCredential).where(
                UserProviderCredential.user_id == user_id,
                UserProviderCredential.provider == provider,
                UserProviderCredential.is_valid,
            )
        )
        credential = result.scalar_one_or_none()
        if not credential:
            result = await db.execute(
                select(ModelPreset).where(
                    or_(
                        ModelPreset.user_id.is_(None),
                        ModelPreset.user_id == user_id,
                    ),
                    ModelPreset.provider == provider,
                ).limit(1)
            )
            preset = result.scalar_one_or_none()
            if preset:
                return await ModelPolicy.resolve_from_preset(
                    db,
                    preset.id,
                    user_id=user_id,
                    include_pricing=False,
                )
            if rust_candidate_write_enabled():
                detail = await _materialize_provider_credential_not_found_detail()
                raise ValueError(detail)
            raise ValueError(f"No valid API key for provider={provider}")

        if decrypt_fn is None:
            from app.services.crypto import decrypt_api_key
            decrypt_fn = decrypt_api_key
        api_key = decrypt_fn(credential.encrypted_key)

        base_url, adapter_cls = await _resolve_provider_model_policy(
            provider=provider,
            base_url=config.get("base_url"),
            task_type=task_type,
        )
        if not adapter_cls:
            raise ValueError(f"Unsupported provider: {provider}")

        return adapter_cls(api_key=api_key, model=model, base_url=base_url)

    @staticmethod
    async def resolve_from_preset(
        db: AsyncSession,
        preset_id: uuid.UUID,
        *,
        user_id: uuid.UUID | None,
        include_pricing: bool = True,
        task_type: str | None = None,
    ) -> LLMAdapter:
        ownership_clause = ModelPreset.user_id.is_(None)
        if user_id is not None:
            ownership_clause = or_(
                ModelPreset.user_id.is_(None),
                ModelPreset.user_id == user_id,
            )
        result = await db.execute(
            select(ModelPreset).where(
                ModelPreset.id == preset_id,
                ownership_clause,
            )
        )
        preset = result.scalar_one_or_none()
        if not preset:
            if rust_candidate_write_enabled():
                detail = await _materialize_model_preset_not_found_detail()
                raise ValueError(detail)
            raise ValueError(f"ModelPreset not found: {preset_id}")
        if task_type is not None:
            await validate_preset_matches_task(task_type, preset)

        from app.services.crypto import decrypt_api_key
        api_key = decrypt_api_key(preset.encrypted_key)

        base_url, adapter_cls = await _resolve_provider_model_policy(
            provider=preset.provider,
            base_url=preset.base_url,
            task_type=task_type,
        )
        if not adapter_cls:
            raise ValueError(f"Unsupported provider: {preset.provider}")
        return adapter_cls(
            api_key=api_key,
            model=preset.model_name,
            base_url=base_url,
            pricing=_build_pricing(preset, include_pricing=include_pricing),
        )
