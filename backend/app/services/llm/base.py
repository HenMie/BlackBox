from __future__ import annotations

import abc
import uuid
from dataclasses import dataclass, field
from typing import AsyncIterator

from app.services.llm.pricing import (
    calculate_estimated_cost,
    normalize_cache_prompt_tokens,
)


@dataclass
class LLMMessage:
    role: str  # "system" | "user" | "assistant"
    content: str
    images: list[str] = field(default_factory=list)  # base64 or URLs for vision


@dataclass
class UsageInfo:
    provider: str
    model: str
    task_type: str | None
    model_preset_id: uuid.UUID | None = None
    prompt_tokens: int = 0
    cache_write_prompt_tokens: int = 0
    cache_read_prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    estimated_cost: float = 0.0


@dataclass(frozen=True)
class LLMRuntimePricing:
    model_preset_id: uuid.UUID | None = None
    input_price_per_million: float = 0.0
    cache_write_input_price_per_million: float = 0.0
    cache_read_input_price_per_million: float = 0.0
    output_price_per_million: float = 0.0


@dataclass
class LLMStreamEvent:
    type: str
    text: str = ""
    usage: UsageInfo | None = None


@dataclass
class LLMResponse:
    content: str
    usage: UsageInfo
    finish_reason: str | None = None


@dataclass
class EmbeddingResponse:
    vector: list[float]
    usage: UsageInfo


@dataclass
class ImageResponse:
    image_data: bytes
    content_type: str = "image/png"
    usage: UsageInfo | None = None


class LLMAdapter(abc.ABC):
    """Abstract base class for all LLM provider adapters."""

    provider: str

    def __init__(
        self,
        api_key: str,
        model: str,
        base_url: str | None = None,
        *,
        pricing: LLMRuntimePricing | None = None,
    ):
        self.api_key = api_key
        self.model = model
        self.base_url = base_url
        self.pricing = pricing or LLMRuntimePricing()

    def _build_usage(
        self,
        *,
        task_type: str | None,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        total_tokens: int = 0,
        cache_write_prompt_tokens: int = 0,
        cache_read_prompt_tokens: int = 0,
        model: str | None = None,
    ) -> UsageInfo:
        normalized_total = total_tokens or (prompt_tokens + completion_tokens)
        normalized_write, normalized_read = normalize_cache_prompt_tokens(
            prompt_tokens,
            cache_write_prompt_tokens,
            cache_read_prompt_tokens,
        )
        estimated_cost = 0.0
        if self.pricing.model_preset_id is not None:
            estimated_cost = calculate_estimated_cost(
                prompt_tokens=prompt_tokens,
                cache_write_prompt_tokens=normalized_write,
                cache_read_prompt_tokens=normalized_read,
                completion_tokens=completion_tokens,
                input_price_per_million=self.pricing.input_price_per_million,
                cache_write_input_price_per_million=self.pricing.cache_write_input_price_per_million,
                cache_read_input_price_per_million=self.pricing.cache_read_input_price_per_million,
                output_price_per_million=self.pricing.output_price_per_million,
            )
        return UsageInfo(
            provider=self.provider,
            model=model or self.model,
            task_type=task_type,
            model_preset_id=self.pricing.model_preset_id,
            prompt_tokens=prompt_tokens,
            cache_write_prompt_tokens=normalized_write,
            cache_read_prompt_tokens=normalized_read,
            completion_tokens=completion_tokens,
            total_tokens=normalized_total,
            estimated_cost=estimated_cost,
        )

    @abc.abstractmethod
    async def generate(
        self,
        messages: list[LLMMessage],
        *,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        top_p: float = 1.0,
        reasoning_effort: str | None = None,
        thinking: bool = False,
        **kwargs,
    ) -> LLMResponse:
        ...

    @abc.abstractmethod
    async def stream(
        self,
        messages: list[LLMMessage],
        *,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        top_p: float = 1.0,
        reasoning_effort: str | None = None,
        thinking: bool = False,
        **kwargs,
    ) -> AsyncIterator[LLMStreamEvent]:
        ...

    async def stream_with_thinking(
        self,
        messages: list[LLMMessage],
        *,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        top_p: float = 1.0,
        reasoning_effort: str | None = None,
        thinking: bool = False,
        **kwargs,
    ) -> AsyncIterator[LLMStreamEvent]:
        async for chunk in self.stream(
            messages,
            temperature=temperature,
            max_tokens=max_tokens,
            top_p=top_p,
            reasoning_effort=reasoning_effort,
            thinking=thinking,
            **kwargs,
        ):
            yield chunk

    @abc.abstractmethod
    async def embed(self, text: str, **kwargs) -> EmbeddingResponse:
        ...

    async def generate_image(self, prompt: str, **kwargs) -> ImageResponse:
        raise NotImplementedError(f"{self.provider} does not support image generation")

    @abc.abstractmethod
    def normalize_usage(self, raw_usage: dict) -> UsageInfo:
        ...
