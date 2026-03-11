from __future__ import annotations

import uuid
from collections.abc import Callable

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.model_task_default import AdminModelTaskDefault
from app.models.provider import ModelPreset, UserModelProfile, UserProviderCredential
from app.services.model_config import validate_preset_matches_task
from app.services.llm.base import LLMAdapter, LLMRuntimePricing
from app.services.llm.openai_adapter import OpenAIAdapter
from app.services.llm.gemini_adapter import GeminiAdapter
from app.services.llm.claude_adapter import ClaudeAdapter
from app.services.llm.novelai_adapter import NovelAIAdapter

_ADAPTER_MAP: dict[str, type[LLMAdapter]] = {
    "openai": OpenAIAdapter,
    "gemini": GeminiAdapter,
    "claude": ClaudeAdapter,
    "novelai": NovelAIAdapter,
}

# Providers that only support image generation (not text tasks)
_IMAGE_ONLY_PROVIDERS = {"novelai"}

# Providers that do not support embedding
_NO_EMBED_PROVIDERS = {"claude", "novelai"}

# Auto-appended path suffixes for custom base URLs
_PROVIDER_URL_SUFFIXES: dict[str, str] = {
    "openai": "/v1",
    "gemini": "/v1beta/models",
}


def _normalize_base_url(provider: str, raw_url: str | None) -> str | None:
    """Append provider-specific path suffix to a custom base URL if missing."""
    if not raw_url:
        return None
    url = raw_url.rstrip("/")
    suffix = _PROVIDER_URL_SUFFIXES.get(provider)
    if suffix and not url.endswith(suffix):
        url += suffix
    return url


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
        # 1. Find user's model profile for this task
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
                    task_type=task_type,
                )
            raise ValueError(
                f"No model configured for task_type={task_type}. "
                "Admin default is not configured.",
            )

        provider = profile.provider
        model = profile.model

        # 2. Validate provider capability for task_type
        if provider in _IMAGE_ONLY_PROVIDERS and task_type != "image_generation":
            raise ValueError(f"Provider '{provider}' only supports image_generation, not {task_type}")
        if provider in _NO_EMBED_PROVIDERS and task_type == "embedding":
            raise ValueError(f"Provider '{provider}' does not support embedding")

        # 3. If config references a model preset, resolve via preset
        config = profile.config or {}
        preset_id = config.get("model_preset_id")
        if preset_id:
            try:
                return await ModelPolicy.resolve_from_preset(
                    db,
                    uuid.UUID(str(preset_id)),
                    task_type=task_type,
                )
            except ValueError:
                pass  # Fall through to credential-based lookup

        # 4. Find the user's credential for this provider (legacy path)
        result = await db.execute(
            select(UserProviderCredential).where(
                UserProviderCredential.user_id == user_id,
                UserProviderCredential.provider == provider,
                UserProviderCredential.is_valid == True,  # noqa: E712
            )
        )
        credential = result.scalar_one_or_none()
        if not credential:
            # 5. Fall back: find any model preset with matching provider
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
                    include_pricing=False,
                )
            raise ValueError(f"No valid API key for provider={provider}")

        # 6. Decrypt the API key
        if decrypt_fn is None:
            from app.services.crypto import decrypt_api_key
            decrypt_fn = decrypt_api_key
        api_key = decrypt_fn(credential.encrypted_key)

        # 7. Build adapter
        adapter_cls = _ADAPTER_MAP.get(provider)
        if not adapter_cls:
            raise ValueError(f"Unsupported provider: {provider}")

        base_url = _normalize_base_url(provider, config.get("base_url"))

        return adapter_cls(api_key=api_key, model=model, base_url=base_url)

    @staticmethod
    async def resolve_from_preset(
        db: AsyncSession,
        preset_id: uuid.UUID,
        *,
        include_pricing: bool = True,
        task_type: str | None = None,
    ) -> LLMAdapter:
        """Resolve an LLMAdapter from a ModelPreset record."""
        result = await db.execute(
            select(ModelPreset).where(ModelPreset.id == preset_id)
        )
        preset = result.scalar_one_or_none()
        if not preset:
            raise ValueError(f"ModelPreset not found: {preset_id}")
        if task_type is not None:
            validate_preset_matches_task(task_type, preset)

        from app.services.crypto import decrypt_api_key
        api_key = decrypt_api_key(preset.encrypted_key)

        adapter_cls = _ADAPTER_MAP.get(preset.provider)
        if not adapter_cls:
            raise ValueError(f"Unsupported provider: {preset.provider}")

        base_url = _normalize_base_url(preset.provider, preset.base_url)
        return adapter_cls(
            api_key=api_key,
            model=preset.model_name,
            base_url=base_url,
            pricing=_build_pricing(preset, include_pricing=include_pricing),
        )
