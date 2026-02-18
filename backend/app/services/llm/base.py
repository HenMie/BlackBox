from __future__ import annotations

import abc
from dataclasses import dataclass, field
from typing import AsyncIterator


@dataclass
class LLMMessage:
    role: str  # "system" | "user" | "assistant"
    content: str
    images: list[str] = field(default_factory=list)  # base64 or URLs for vision


@dataclass
class UsageInfo:
    provider: str
    model: str
    task_type: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    estimated_cost: float = 0.0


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

    def __init__(self, api_key: str, model: str, base_url: str | None = None):
        self.api_key = api_key
        self.model = model
        self.base_url = base_url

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
    ) -> AsyncIterator[str]:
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
    ) -> AsyncIterator[tuple[str, str]]:
        """Stream with thinking support. Yields (chunk_type, text) tuples.

        chunk_type is "thinking" or "content".
        Default implementation wraps stream() — all chunks are "content".
        """
        async for chunk in self.stream(
            messages,
            temperature=temperature,
            max_tokens=max_tokens,
            top_p=top_p,
            reasoning_effort=reasoning_effort,
            thinking=thinking,
            **kwargs,
        ):
            yield ("content", chunk)

    @abc.abstractmethod
    async def embed(self, text: str, **kwargs) -> EmbeddingResponse:
        ...

    async def generate_image(self, prompt: str, **kwargs) -> ImageResponse:
        raise NotImplementedError(f"{self.provider} does not support image generation")

    @abc.abstractmethod
    def normalize_usage(self, raw_usage: dict) -> UsageInfo:
        ...
