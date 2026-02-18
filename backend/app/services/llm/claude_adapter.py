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

_DEFAULT_BASE_URL = "https://api.anthropic.com"
_API_VERSION = "2023-06-01"


class ClaudeAdapter(LLMAdapter):
    """Adapter for Anthropic Claude native API."""

    provider = "claude"

    def __init__(
        self,
        api_key: str,
        model: str = "claude-sonnet-4-20250514",
        base_url: str | None = None,
    ):
        super().__init__(api_key, model, base_url or _DEFAULT_BASE_URL)

    def _headers(self) -> dict[str, str]:
        return {
            "x-api-key": self.api_key,
            "anthropic-version": _API_VERSION,
            "content-type": "application/json",
        }

    def _build_messages(self, messages: list[LLMMessage]) -> tuple[list[dict], str | None]:
        """Extract system prompt and convert to Claude message format."""
        system = None
        converted = []
        for m in messages:
            if m.role == "system":
                system = m.content
                continue
            if m.images:
                content: list[dict] = [{"type": "text", "text": m.content}]
                for img in m.images:
                    if img.startswith("http"):
                        content.append({
                            "type": "image",
                            "source": {"type": "url", "url": img},
                        })
                    else:
                        content.append({
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": "image/png",
                                "data": img,
                            },
                        })
                converted.append({"role": m.role, "content": content})
            else:
                converted.append({"role": m.role, "content": m.content})
        return converted, system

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
        converted, system = self._build_messages(messages)
        if thinking:
            temperature = 1.0
        payload: dict = {
            "model": self.model,
            "messages": converted,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "top_p": top_p,
        }
        if thinking:
            payload["thinking"] = {"type": "enabled", "budget_tokens": max_tokens}
        if system:
            payload["system"] = system

        async with httpx.AsyncClient(timeout=120) as client:
            resp = await client.post(
                f"{self.base_url}/v1/messages",
                headers=self._headers(),
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()

        text = "".join(
            block["text"] for block in data["content"] if block["type"] == "text"
        )
        usage = self.normalize_usage(data.get("usage", {}))
        return LLMResponse(
            content=text,
            usage=usage,
            finish_reason=data.get("stop_reason"),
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
        converted, system = self._build_messages(messages)
        if thinking:
            temperature = 1.0
        payload: dict = {
            "model": self.model,
            "messages": converted,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "top_p": top_p,
            "stream": True,
        }
        if thinking:
            payload["thinking"] = {"type": "enabled", "budget_tokens": max_tokens}
        if system:
            payload["system"] = system

        async with httpx.AsyncClient(timeout=120) as client:
            async with client.stream(
                "POST",
                f"{self.base_url}/v1/messages",
                headers=self._headers(),
                json=payload,
            ) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if not line.startswith("data: "):
                        continue
                    event = json.loads(line[6:])
                    if event["type"] == "content_block_delta":
                        delta = event.get("delta", {})
                        if delta.get("type") == "text_delta":
                            yield delta["text"]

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
        converted, system = self._build_messages(messages)
        if thinking:
            temperature = 1.0
        payload: dict = {
            "model": self.model,
            "messages": converted,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "top_p": top_p,
            "stream": True,
        }
        if thinking:
            payload["thinking"] = {"type": "enabled", "budget_tokens": max_tokens}
        if system:
            payload["system"] = system

        async with httpx.AsyncClient(timeout=120) as client:
            async with client.stream(
                "POST",
                f"{self.base_url}/v1/messages",
                headers=self._headers(),
                json=payload,
            ) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if not line.startswith("data: "):
                        continue
                    try:
                        event = json.loads(line[6:])
                    except json.JSONDecodeError:
                        continue
                    if event["type"] == "content_block_delta":
                        delta = event.get("delta", {})
                        delta_type = delta.get("type", "")
                        if delta_type == "thinking_delta":
                            yield ("thinking", delta.get("thinking", ""))
                        elif delta_type == "text_delta":
                            yield ("content", delta.get("text", ""))

    async def embed(self, text: str, **kwargs) -> EmbeddingResponse:
        raise NotImplementedError("Claude does not provide an embedding API")

    def normalize_usage(self, raw_usage: dict) -> UsageInfo:
        input_tokens = raw_usage.get("input_tokens", 0)
        output_tokens = raw_usage.get("output_tokens", 0)
        return UsageInfo(
            provider=self.provider,
            model=self.model,
            task_type="",
            prompt_tokens=input_tokens,
            completion_tokens=output_tokens,
            total_tokens=input_tokens + output_tokens,
        )
