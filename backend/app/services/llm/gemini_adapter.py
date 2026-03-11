from __future__ import annotations

import json
from typing import AsyncIterator

import httpx

import base64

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

_GENERATE_URL = "https://generativelanguage.googleapis.com/v1beta/models"
_REASONING_TO_THINKING_LEVEL = {
    "low": "LOW",
    "medium": "MEDIUM",
    "high": "HIGH",
}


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

    def _build_contents(self, messages: list[LLMMessage]) -> tuple[list[dict], str | None]:
        """Convert messages to Gemini contents format. Returns (contents, system_instruction)."""
        system_instruction = None
        contents = []
        for m in messages:
            if m.role == "system":
                system_instruction = m.content
                continue
            role = "model" if m.role == "assistant" else "user"
            parts: list[dict] = [{"text": m.content}]
            for img in m.images:
                if img.startswith("http"):
                    parts.append({"file_data": {"file_uri": img}})
                else:
                    parts.append({
                        "inline_data": {"mime_type": "image/png", "data": img},
                    })
            contents.append({"role": role, "parts": parts})
        return contents, system_instruction

    def _supports_thinking_level(self) -> bool:
        """thinkingLevel is supported on Gemini 3+ models."""
        if not self.model.startswith("gemini-"):
            return False
        version = self.model.removeprefix("gemini-").split("-")[0]
        major = version.split(".")[0]
        return major.isdigit() and int(major) >= 3

    def _normalize_thinking_level(self, level: str) -> str:
        """Normalize unsupported level combinations for specific model families."""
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
    ) -> dict | None:
        if not thinking:
            return None
        config: dict = {"thinkingBudget": max_tokens}
        if include_thoughts:
            config["includeThoughts"] = True
        if self._supports_thinking_level() and reasoning_effort:
            level = _REASONING_TO_THINKING_LEVEL.get(reasoning_effort.lower())
            if level:
                config["thinkingLevel"] = self._normalize_thinking_level(level)
        return config

    def _build_payload(
        self,
        *,
        contents: list[dict],
        system_instruction: str | None,
        temperature: float,
        max_tokens: int,
        top_p: float,
        reasoning_effort: str | None,
        thinking: bool,
        include_thoughts: bool = False,
    ) -> dict:
        gen_config: dict = {
            "temperature": temperature,
            "maxOutputTokens": max_tokens,
            "topP": top_p,
        }
        thinking_config = self._build_thinking_config(
            thinking=thinking,
            max_tokens=max_tokens,
            reasoning_effort=reasoning_effort,
            include_thoughts=include_thoughts,
        )
        if thinking_config:
            gen_config["thinkingConfig"] = thinking_config

        payload: dict = {
            "contents": contents,
            "generationConfig": gen_config,
        }
        if system_instruction:
            payload["systemInstruction"] = {"parts": [{"text": system_instruction}]}
        return payload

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
        payload = self._build_payload(
            contents=contents,
            system_instruction=system_instruction,
            temperature=temperature,
            max_tokens=max_tokens,
            top_p=top_p,
            reasoning_effort=reasoning_effort,
            thinking=thinking,
        )

        url = f"{self.base_url}/{self.model}:generateContent?key={self.api_key}"
        async with httpx.AsyncClient(timeout=120) as client:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()

        candidate = data["candidates"][0]
        text = candidate["content"]["parts"][0]["text"]
        usage = self.normalize_usage(data.get("usageMetadata", {}))
        return LLMResponse(
            content=text,
            usage=usage,
            finish_reason=candidate.get("finishReason"),
        )

    def _cache_read_prompt_tokens(self, raw_usage: dict) -> int:
        return int(raw_usage.get("cachedContentTokenCount", 0) or 0)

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
        payload = self._build_payload(
            contents=contents,
            system_instruction=system_instruction,
            temperature=temperature,
            max_tokens=max_tokens,
            top_p=top_p,
            reasoning_effort=reasoning_effort,
            thinking=thinking,
            include_thoughts=include_thinking and thinking,
        )
        raw_usage: dict | None = None
        url = f"{self.base_url}/{self.model}:streamGenerateContent?alt=sse&key={self.api_key}"
        async with httpx.AsyncClient(timeout=120) as client:
            async with client.stream("POST", url, json=payload) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if not line.startswith("data: "):
                        continue
                    try:
                        chunk = json.loads(line[6:])
                    except json.JSONDecodeError:
                        continue
                    if isinstance(chunk.get("usageMetadata"), dict):
                        raw_usage = chunk["usageMetadata"]
                    candidates = chunk.get("candidates", [])
                    if not candidates:
                        continue
                    parts = candidates[0].get("content", {}).get("parts", [])
                    for part in parts:
                        text = part.get("text")
                        if not isinstance(text, str) or not text:
                            continue
                        if part.get("thought") is True:
                            if include_thinking:
                                yield LLMStreamEvent(type="thinking", text=text)
                            continue
                        yield LLMStreamEvent(type="content", text=text)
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
        url = f"{self.base_url}/{embed_model}:embedContent?key={self.api_key}"
        payload = {"model": f"models/{embed_model}", "content": {"parts": [{"text": text}]}}
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()

        vector = data["embedding"]["values"]
        usage = self._build_usage(
            task_type="embedding",
            model=embed_model,
        )
        return EmbeddingResponse(vector=vector, usage=usage)

    def normalize_usage(self, raw_usage: dict) -> UsageInfo:
        return self._build_usage(
            task_type="",
            prompt_tokens=raw_usage.get("promptTokenCount", 0),
            cache_read_prompt_tokens=self._cache_read_prompt_tokens(raw_usage),
            completion_tokens=raw_usage.get("candidatesTokenCount", 0),
            total_tokens=raw_usage.get("totalTokenCount", 0),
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
        """Generate an image using Gemini's native image generation (Nano Banana).

        Uses the Imagen model via Gemini API with natural language prompts.
        """
        image_model = kwargs.get("image_model", "imagen-3.0-generate-002")
        url = f"{self.base_url}/{image_model}:predict?key={self.api_key}"

        payload = {
            "instances": [{"prompt": prompt}],
            "parameters": {
                "sampleCount": 1,
                "aspectRatio": _aspect_ratio(width, height),
            },
        }
        if negative_prompt:
            payload["parameters"]["negativePrompt"] = negative_prompt

        async with httpx.AsyncClient(timeout=180) as client:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()

        predictions = data.get("predictions", [])
        if not predictions:
            raise ValueError("Gemini image generation returned no predictions")

        image_b64 = predictions[0].get("bytesBase64Encoded", "")
        mime_type = predictions[0].get("mimeType", "image/png")
        image_bytes = base64.b64decode(image_b64)

        return ImageResponse(
            image_data=image_bytes,
            content_type=mime_type,
            usage=UsageInfo(
                provider=self.provider,
                model=image_model,
                task_type="image_generation",
            ),
        )


def _aspect_ratio(width: int, height: int) -> str:
    """Map width/height to the closest supported Imagen aspect ratio."""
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
