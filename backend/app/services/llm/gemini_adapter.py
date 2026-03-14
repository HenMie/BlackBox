from __future__ import annotations

import base64
from typing import Any, AsyncIterator

from google import genai
from google.genai import types

from app.services.llm.base import (
    EmbeddingResponse,
    ImageResponse,
    LLMAdapter,
    LLMMessage,
    LLMResponse,
    LLMRuntimePricing,
    LLMStreamEvent,
    UsageInfo,
)

_GENERATE_URL = "https://generativelanguage.googleapis.com"
_REASONING_TO_THINKING_LEVEL = {
    "low": "LOW",
    "medium": "MEDIUM",
    "high": "HIGH",
}
_REQUEST_TIMEOUT_SECONDS = 120000
_IMAGE_TIMEOUT_SECONDS = 180000


class GeminiAdapter(LLMAdapter):
    """Adapter for Google Gemini native API."""

    provider = "gemini"

    def __init__(
        self,
        api_key: str,
        model: str = "gemini-2.0-flash",
        base_url: str | None = None,
        *,
        pricing: LLMRuntimePricing | None = None,
    ):
        super().__init__(
            api_key,
            model,
            base_url or _GENERATE_URL,
            pricing=pricing,
        )

    def _build_contents(self, messages: list[LLMMessage]) -> tuple[list[types.Content], str | None]:
        system_instruction = None
        contents: list[types.Content] = []
        for message in messages:
            if message.role == "system":
                system_instruction = message.content
                continue
            role = "model" if message.role == "assistant" else "user"
            parts = [types.Part.from_text(text=message.content)]
            for image in message.images:
                if image.startswith("http"):
                    parts.append(types.Part.from_uri(file_uri=image, mime_type="image/png"))
                    continue
                parts.append(types.Part.from_bytes(data=base64.b64decode(image), mime_type="image/png"))
            contents.append(types.Content(role=role, parts=parts))
        return contents, system_instruction

    def _supports_thinking_level(self) -> bool:
        if not self.model.startswith("gemini-"):
            return False
        version = self.model.removeprefix("gemini-").split("-")[0]
        major = version.split(".")[0]
        return major.isdigit() and int(major) >= 3

    def _normalize_thinking_level(self, level: str) -> str:
        model = self.model.lower()
        if level == "MEDIUM" and "gemini-3-pro" in model and "gemini-3.1-pro" not in model:
            return "HIGH"
        return level

    def _build_thinking_config(
        self,
        *,
        thinking: bool,
        max_tokens: int,
        reasoning_effort: str | None,
        include_thoughts: bool,
    ) -> types.ThinkingConfig | None:
        if not thinking:
            return None
        config: dict[str, Any] = {"thinking_budget": max_tokens}
        if include_thoughts:
            config["include_thoughts"] = True
        if self._supports_thinking_level() and reasoning_effort:
            level = _REASONING_TO_THINKING_LEVEL.get(reasoning_effort.lower())
            if level:
                config["thinking_level"] = self._normalize_thinking_level(level)
        return types.ThinkingConfig(**config)

    def _build_config(
        self,
        *,
        system_instruction: str | None,
        temperature: float,
        max_tokens: int,
        top_p: float,
        reasoning_effort: str | None,
        thinking: bool,
        include_thoughts: bool = False,
    ) -> types.GenerateContentConfig:
        config: dict[str, Any] = {
            "temperature": temperature,
            "max_output_tokens": max_tokens,
            "top_p": top_p,
        }
        thinking_config = self._build_thinking_config(
            thinking=thinking,
            max_tokens=max_tokens,
            reasoning_effort=reasoning_effort,
            include_thoughts=include_thoughts,
        )
        if thinking_config:
            config["thinking_config"] = thinking_config
        if system_instruction:
            config["system_instruction"] = system_instruction
        return types.GenerateContentConfig(**config)

    def _client(self, *, timeout_ms: int = _REQUEST_TIMEOUT_SECONDS) -> genai.Client:
        return genai.Client(
            api_key=self.api_key,
            http_options=types.HttpOptions(base_url=self.base_url, timeout=timeout_ms),
        )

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
        contents, system_instruction = self._build_contents(messages)
        config = self._build_config(
            system_instruction=system_instruction,
            temperature=temperature,
            max_tokens=max_tokens,
            top_p=top_p,
            reasoning_effort=reasoning_effort,
            thinking=thinking,
        )
        client = self._client()
        try:
            data = await client.aio.models.generate_content(
                model=self.model,
                contents=contents,
                config=config,
            )
        finally:
            await client.aio.aclose()

        text = data.text or ""
        usage = self.normalize_usage(data.usage_metadata.model_dump() if data.usage_metadata else {})
        return LLMResponse(content=text, usage=usage, finish_reason=data.candidates[0].finish_reason if data.candidates else None)

    def _cache_read_prompt_tokens(self, raw_usage: dict) -> int:
        return int(raw_usage.get("cached_content_token_count", raw_usage.get("cachedContentTokenCount", 0)) or 0)

    async def _stream_events(
        self,
        messages: list[LLMMessage],
        *,
        include_thinking: bool,
        temperature: float,
        max_tokens: int,
        top_p: float,
        reasoning_effort: str | None,
        thinking: bool,
        **kwargs,
    ) -> AsyncIterator[LLMStreamEvent]:
        contents, system_instruction = self._build_contents(messages)
        config = self._build_config(
            system_instruction=system_instruction,
            temperature=temperature,
            max_tokens=max_tokens,
            top_p=top_p,
            reasoning_effort=reasoning_effort,
            thinking=thinking,
            include_thoughts=include_thinking and thinking,
        )
        raw_usage: dict[str, Any] | None = None
        client = self._client()
        try:
            async for chunk in client.aio.models.generate_content_stream(
                model=self.model,
                contents=contents,
                config=config,
            ):
                if chunk.usage_metadata is not None:
                    raw_usage = chunk.usage_metadata.model_dump()
                for candidate in chunk.candidates or []:
                    content = getattr(candidate, "content", None)
                    parts = getattr(content, "parts", None) or []
                    for part in parts:
                        text = getattr(part, "text", None)
                        if not isinstance(text, str) or not text:
                            continue
                        if getattr(part, "thought", False) is True:
                            if include_thinking:
                                yield LLMStreamEvent(type="thinking", text=text)
                            continue
                        yield LLMStreamEvent(type="content", text=text)
        finally:
            await client.aio.aclose()
        if raw_usage is not None:
            yield LLMStreamEvent(type="usage", usage=self.normalize_usage(raw_usage))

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
        async for event in self._stream_events(
            messages,
            include_thinking=False,
            temperature=temperature,
            max_tokens=max_tokens,
            top_p=top_p,
            reasoning_effort=reasoning_effort,
            thinking=thinking,
            **kwargs,
        ):
            yield event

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
        async for event in self._stream_events(
            messages,
            include_thinking=True,
            temperature=temperature,
            max_tokens=max_tokens,
            top_p=top_p,
            reasoning_effort=reasoning_effort,
            thinking=thinking,
            **kwargs,
        ):
            yield event

    async def embed(self, text: str, **kwargs) -> EmbeddingResponse:
        embed_model = kwargs.get("embedding_model", "text-embedding-004")
        client = self._client(timeout_ms=60000)
        try:
            data = await client.aio.models.embed_content(model=embed_model, contents=text)
        finally:
            await client.aio.aclose()
        vector = data.embeddings[0].values
        usage = self._build_usage(task_type="embedding", model=embed_model)
        return EmbeddingResponse(vector=vector, usage=usage)

    def normalize_usage(self, raw_usage: dict) -> UsageInfo:
        prompt_tokens = raw_usage.get("prompt_token_count", raw_usage.get("promptTokenCount", 0))
        completion_tokens = raw_usage.get("candidates_token_count", raw_usage.get("candidatesTokenCount", 0))
        total_tokens = raw_usage.get("total_token_count", raw_usage.get("totalTokenCount", 0))
        return self._build_usage(
            task_type="",
            prompt_tokens=prompt_tokens,
            cache_read_prompt_tokens=self._cache_read_prompt_tokens(raw_usage),
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
        )

    async def generate_image(
        self,
        prompt: str,
        *,
        negative_prompt: str = "",
        width: int = 1024,
        height: int = 1024,
        **kwargs,
    ) -> ImageResponse:
        image_model = kwargs.get("image_model", "imagen-3.0-generate-002")
        image_config = types.ImageConfig(aspect_ratio=_aspect_ratio(width, height))
        client = self._client(timeout_ms=_IMAGE_TIMEOUT_SECONDS)
        try:
            data = await client.aio.models.generate_images(
                model=image_model,
                prompt=prompt,
                config=types.GenerateImagesConfig(
                    number_of_images=1,
                    negative_prompt=negative_prompt or None,
                    image_size="IMAGE_SIZE_UNSPECIFIED",
                    aspect_ratio=image_config.aspect_ratio,
                ),
            )
        finally:
            await client.aio.aclose()
        generated = data.generated_images or []
        if not generated:
            raise ValueError("Gemini image generation returned no predictions")
        image = generated[0].image
        image_bytes = image.image_bytes if image is not None else None
        if not image_bytes:
            raise ValueError("Gemini image generation returned no image bytes")
        return ImageResponse(
            image_data=image_bytes,
            content_type="image/png",
            usage=UsageInfo(
                provider=self.provider,
                model=image_model,
                task_type="image_generation",
            ),
        )


def _aspect_ratio(width: int, height: int) -> str:
    ratio = width / height
    if ratio >= 1.7:
        return "16:9"
    if ratio >= 1.4:
        return "3:2"
    if ratio >= 1.2:
        return "4:3"
    if ratio >= 0.9:
        return "1:1"
    if ratio >= 0.7:
        return "3:4"
    if ratio >= 0.55:
        return "2:3"
    return "9:16"
