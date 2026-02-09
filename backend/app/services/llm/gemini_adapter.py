from __future__ import annotations

import json
from typing import AsyncIterator

import httpx

from app.services.llm.base import (
    EmbeddingResponse,
    LLMAdapter,
    LLMMessage,
    LLMResponse,
    UsageInfo,
)

_GENERATE_URL = "https://generativelanguage.googleapis.com/v1beta/models"


class GeminiAdapter(LLMAdapter):
    """Adapter for Google Gemini native API."""

    provider = "gemini"

    def __init__(
        self,
        api_key: str,
        model: str = "gemini-2.0-flash",
        base_url: str | None = None,
    ):
        super().__init__(api_key, model, base_url or _GENERATE_URL)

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

    async def generate(
        self,
        messages: list[LLMMessage],
        *,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        **kwargs,
    ) -> LLMResponse:
        contents, system_instruction = self._build_contents(messages)
        payload: dict = {
            "contents": contents,
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": max_tokens,
            },
        }
        if system_instruction:
            payload["systemInstruction"] = {"parts": [{"text": system_instruction}]}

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

    async def stream(
        self,
        messages: list[LLMMessage],
        *,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        **kwargs,
    ) -> AsyncIterator[str]:
        contents, system_instruction = self._build_contents(messages)
        payload: dict = {
            "contents": contents,
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": max_tokens,
            },
        }
        if system_instruction:
            payload["systemInstruction"] = {"parts": [{"text": system_instruction}]}

        url = f"{self.base_url}/{self.model}:streamGenerateContent?alt=sse&key={self.api_key}"
        async with httpx.AsyncClient(timeout=120) as client:
            async with client.stream("POST", url, json=payload) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if not line.startswith("data: "):
                        continue
                    chunk = json.loads(line[6:])
                    candidates = chunk.get("candidates", [])
                    if candidates:
                        parts = candidates[0].get("content", {}).get("parts", [])
                        for part in parts:
                            if text := part.get("text"):
                                yield text

    async def embed(self, text: str, **kwargs) -> EmbeddingResponse:
        embed_model = kwargs.get("embedding_model", "text-embedding-004")
        url = f"{self.base_url}/{embed_model}:embedContent?key={self.api_key}"
        payload = {"model": f"models/{embed_model}", "content": {"parts": [{"text": text}]}}
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()

        vector = data["embedding"]["values"]
        usage = UsageInfo(
            provider=self.provider,
            model=embed_model,
            task_type="embedding",
        )
        return EmbeddingResponse(vector=vector, usage=usage)

    def normalize_usage(self, raw_usage: dict) -> UsageInfo:
        return UsageInfo(
            provider=self.provider,
            model=self.model,
            task_type="",
            prompt_tokens=raw_usage.get("promptTokenCount", 0),
            completion_tokens=raw_usage.get("candidatesTokenCount", 0),
            total_tokens=raw_usage.get("totalTokenCount", 0),
        )
