from __future__ import annotations

import json
from typing import Any, AsyncIterator

import httpx

from app.services.llm.base import (
    EmbeddingResponse,
    LLMAdapter,
    LLMMessage,
    LLMResponse,
    LLMRuntimePricing,
    LLMStreamEvent,
    UsageInfo,
)
from app.services.llm.claude_thinking import (
    INTERLEAVED_THINKING_BETA,
    extract_stream_chunks,
    resolve_thinking_budget,
    should_use_interleaved_beta,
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
        *,
        pricing: LLMRuntimePricing | None = None,
    ):
        super().__init__(
            api_key,
            model,
            base_url or _DEFAULT_BASE_URL,
            pricing=pricing,
        )

    def _headers(self, *, thinking: bool = False) -> dict[str, str]:
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": _API_VERSION,
            "content-type": "application/json",
        }
        if should_use_interleaved_beta(self.base_url, self.model, thinking):
            headers["anthropic-beta"] = INTERLEAVED_THINKING_BETA
        return headers

    def _build_payload(
        self,
        *,
        converted: list[dict],
        system: str | None,
        temperature: float,
        max_tokens: int,
        top_p: float,
        reasoning_effort: str | None,
        thinking: bool,
        stream: bool,
    ) -> dict[str, Any]:
        if thinking:
            temperature = 1.0
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": converted,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "top_p": top_p,
        }
        if stream:
            payload["stream"] = True
        if thinking:
            payload["thinking"] = {
                "type": "enabled",
                "budget_tokens": resolve_thinking_budget(max_tokens, reasoning_effort),
            }
        if system:
            payload["system"] = system
        return payload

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
        payload = self._build_payload(
            converted=converted,
            system=system,
            temperature=temperature,
            max_tokens=max_tokens,
            top_p=top_p,
            reasoning_effort=reasoning_effort,
            thinking=thinking,
            stream=False,
        )

        async with httpx.AsyncClient(timeout=120) as client:
            resp = await client.post(
                f"{self.base_url}/v1/messages",
                headers=self._headers(thinking=thinking),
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

    def _merge_stream_usage(
        self,
        usage_totals: dict[str, int],
        raw_usage: dict[str, Any] | None,
    ) -> None:
        if not isinstance(raw_usage, dict):
            return
        for key in (
            "input_tokens",
            "output_tokens",
            "cache_creation_input_tokens",
            "cache_read_input_tokens",
        ):
            usage_totals[key] = max(usage_totals.get(key, 0), int(raw_usage.get(key, 0) or 0))

    def _extract_stream_usage(self, event: dict[str, Any]) -> dict[str, Any] | None:
        event_type = event.get("type")
        if event_type == "message_start":
            message = event.get("message")
            if isinstance(message, dict):
                return message.get("usage")
        return event.get("usage")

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
    ) -> AsyncIterator[LLMStreamEvent]:
        converted, system = self._build_messages(messages)
        payload = self._build_payload(
            converted=converted,
            system=system,
            temperature=temperature,
            max_tokens=max_tokens,
            top_p=top_p,
            reasoning_effort=reasoning_effort,
            thinking=thinking,
            stream=True,
        )
        usage_totals: dict[str, int] = {}
        async with httpx.AsyncClient(timeout=120) as client:
            async with client.stream(
                "POST",
                f"{self.base_url}/v1/messages",
                headers=self._headers(thinking=thinking),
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
                    self._merge_stream_usage(
                        usage_totals,
                        self._extract_stream_usage(event),
                    )
                    if event.get("type") == "message_stop" and usage_totals:
                        yield LLMStreamEvent(
                            type="usage",
                            usage=self.normalize_usage(usage_totals),
                        )
                    for chunk_type, text in extract_stream_chunks(event):
                        if chunk_type == "thinking" and not include_thinking:
                            continue
                        yield LLMStreamEvent(type=chunk_type, text=text)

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
        ):
            yield event

    async def embed(self, text: str, **kwargs) -> EmbeddingResponse:
        raise NotImplementedError("Claude does not provide an embedding API")

    def normalize_usage(self, raw_usage: dict) -> UsageInfo:
        input_tokens = raw_usage.get("input_tokens", 0)
        cache_creation_tokens = raw_usage.get("cache_creation_input_tokens", 0)
        cache_read_tokens = raw_usage.get("cache_read_input_tokens", 0)
        output_tokens = raw_usage.get("output_tokens", 0)
        prompt_tokens = input_tokens + cache_creation_tokens + cache_read_tokens
        return self._build_usage(
            task_type="",
            prompt_tokens=prompt_tokens,
            cache_write_prompt_tokens=cache_creation_tokens,
            cache_read_prompt_tokens=cache_read_tokens,
            completion_tokens=output_tokens,
            total_tokens=prompt_tokens + output_tokens,
        )
