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

_DEFAULT_BASE_URL = "https://api.openai.com/v1"


class OpenAIAdapter(LLMAdapter):
    """Adapter for OpenAI and any OpenAI-compatible API."""

    provider = "openai"

    def __init__(
        self,
        api_key: str,
        model: str = "gpt-4o",
        base_url: str | None = None,
    ):
        super().__init__(api_key, model, base_url or _DEFAULT_BASE_URL)

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    def _build_messages(self, messages: list[LLMMessage]) -> list[dict]:
        result = []
        for m in messages:
            if m.images:
                content: list[dict] = [{"type": "text", "text": m.content}]
                for img in m.images:
                    if img.startswith("http"):
                        content.append({"type": "image_url", "image_url": {"url": img}})
                    else:
                        content.append({
                            "type": "image_url",
                            "image_url": {"url": f"data:image/png;base64,{img}"},
                        })
                result.append({"role": m.role, "content": content})
            else:
                result.append({"role": m.role, "content": m.content})
        return result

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
        payload = {
            "model": self.model,
            "messages": self._build_messages(messages),
            "temperature": temperature,
            "max_tokens": max_tokens,
            "top_p": top_p,
            **kwargs,
        }
        if reasoning_effort is not None:
            payload["reasoning_effort"] = reasoning_effort
        async with httpx.AsyncClient(timeout=120) as client:
            resp = await client.post(
                f"{self.base_url}/chat/completions",
                headers=self._headers(),
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()

        choice = data["choices"][0]
        usage = self.normalize_usage(data.get("usage", {}))
        return LLMResponse(
            content=choice["message"]["content"],
            usage=usage,
            finish_reason=choice.get("finish_reason"),
        )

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
        payload = {
            "model": self.model,
            "messages": self._build_messages(messages),
            "temperature": temperature,
            "max_tokens": max_tokens,
            "top_p": top_p,
            "stream": True,
            **kwargs,
        }
        if reasoning_effort is not None:
            payload["reasoning_effort"] = reasoning_effort
        async with httpx.AsyncClient(timeout=120) as client:
            async with client.stream(
                "POST",
                f"{self.base_url}/chat/completions",
                headers=self._headers(),
                json=payload,
            ) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    line = line.strip()
                    if not line.startswith("data:"):
                        continue
                    data_str = line[5:].lstrip()
                    if data_str == "[DONE]":
                        break
                    chunk = json.loads(data_str)
                    delta = chunk["choices"][0].get("delta", {})
                    if content := delta.get("content"):
                        yield content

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
        payload = {
            "model": self.model,
            "messages": self._build_messages(messages),
            "temperature": temperature,
            "max_tokens": max_tokens,
            "top_p": top_p,
            "stream": True,
            **kwargs,
        }
        if reasoning_effort is not None:
            payload["reasoning_effort"] = reasoning_effort
        async with httpx.AsyncClient(timeout=120) as client:
            async with client.stream(
                "POST",
                f"{self.base_url}/chat/completions",
                headers=self._headers(),
                json=payload,
            ) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    line = line.strip()
                    if not line.startswith("data:"):
                        continue
                    data_str = line[5:].lstrip()
                    if data_str == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data_str)
                    except json.JSONDecodeError:
                        continue
                    delta = chunk["choices"][0].get("delta", {})
                    if reasoning := delta.get("reasoning_content"):
                        yield ("thinking", reasoning)
                    if content := delta.get("content"):
                        yield ("content", content)

    async def embed(self, text: str, **kwargs) -> EmbeddingResponse:
        payload = {
            "model": kwargs.get("embedding_model", self.model),
            "input": text,
        }
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(
                f"{self.base_url}/embeddings",
                headers=self._headers(),
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()

        vector = data["data"][0]["embedding"]
        raw_usage = data.get("usage", {})
        usage = UsageInfo(
            provider=self.provider,
            model=payload["model"],
            task_type="embedding",
            prompt_tokens=raw_usage.get("prompt_tokens", 0),
            total_tokens=raw_usage.get("total_tokens", 0),
        )
        return EmbeddingResponse(vector=vector, usage=usage)

    def normalize_usage(self, raw_usage: dict) -> UsageInfo:
        return UsageInfo(
            provider=self.provider,
            model=self.model,
            task_type="",
            prompt_tokens=raw_usage.get("prompt_tokens", 0),
            completion_tokens=raw_usage.get("completion_tokens", 0),
            total_tokens=raw_usage.get("total_tokens", 0),
        )
