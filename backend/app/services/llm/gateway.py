from __future__ import annotations

import uuid
from collections.abc import Callable

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.provider import UserModelProfile, UserProviderCredential
from app.services.llm.base import LLMAdapter
from app.services.llm.openai_adapter import OpenAIAdapter
from app.services.llm.gemini_adapter import GeminiAdapter
from app.services.llm.claude_adapter import ClaudeAdapter
from app.services.llm.novelai_adapter import NovelAIAdapter

_ADAPTER_MAP: dict[str, type[LLMAdapter]] = {
    "openai": OpenAIAdapter,
    "deepseek": OpenAIAdapter,
    "gemini": GeminiAdapter,
    "claude": ClaudeAdapter,
    "novelai": NovelAIAdapter,
}

_PROVIDER_BASE_URLS: dict[str, str] = {
    "deepseek": "https://api.deepseek.com/v1",
}

# Providers that only support image generation (not text tasks)
_IMAGE_ONLY_PROVIDERS = {"novelai"}

# Providers that do not support embedding
_NO_EMBED_PROVIDERS = {"claude", "novelai"}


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
            raise ValueError(f"No model configured for task_type={task_type}")

        provider = profile.provider
        model = profile.model

        # 2. Validate provider capability for task_type
        if provider in _IMAGE_ONLY_PROVIDERS and task_type != "image_generation":
            raise ValueError(f"Provider '{provider}' only supports image_generation, not {task_type}")
        if provider in _NO_EMBED_PROVIDERS and task_type == "embedding":
            raise ValueError(f"Provider '{provider}' does not support embedding")

        # 3. Find the user's credential for this provider
        result = await db.execute(
            select(UserProviderCredential).where(
                UserProviderCredential.user_id == user_id,
                UserProviderCredential.provider == provider,
                UserProviderCredential.is_valid == True,  # noqa: E712
            )
        )
        credential = result.scalar_one_or_none()
        if not credential:
            raise ValueError(f"No valid API key for provider={provider}")

        # 4. Decrypt the API key
        if decrypt_fn is None:
            from app.services.crypto import decrypt_api_key
            decrypt_fn = decrypt_api_key
        api_key = decrypt_fn(credential.encrypted_key)

        # 5. Build adapter
        adapter_cls = _ADAPTER_MAP.get(provider)
        if not adapter_cls:
            raise ValueError(f"Unsupported provider: {provider}")

        base_url = _PROVIDER_BASE_URLS.get(provider)
        config = profile.config or {}
        if custom_base_url := config.get("base_url"):
            base_url = custom_base_url

        return adapter_cls(api_key=api_key, model=model, base_url=base_url)
