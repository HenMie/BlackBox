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
from app.services.llm.openai_reasoning import (
    extract_content_chunks,
    extract_reasoning_chunks,
    resolve_reasoning_effort,
)

_DEFAULT_BASE_URL = "https://api.openai.com/v1"


class OpenAIHTTPXAdapter(LLMAdapter):
    provider = "openai"

    def __init__(
        self,
        api_key: str,
        model: str = "gpt-4o",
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

    def uses_official_openai_api(self) -> bool:
        raise NotImplementedError

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    def _build_payload(
        self,
        *,
        messages: list[LLMMessage],
        temperature: float,
        max_tokens: int,
        top_p: float,
        reasoning_effort: str | None,
        thinking: bool,
        stream: bool,
        **kwargs,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": self._build_messages(messages),
            "temperature": temperature,
            "top_p": top_p,
            **kwargs,
        }
        if self.uses_official_openai_api():
            payload["max_completion_tokens"] = max_tokens
        else:
            payload["max_tokens"] = max_tokens
        if stream:
            payload["stream"] = True
            if self.uses_official_openai_api():
                payload["stream_options"] = {"include_usage": True}
        resolved_effort = resolve_reasoning_effort(
            model=self.model,
            reasoning_effort=reasoning_effort,
            thinking=thinking,
        )
        if resolved_effort is not None:
            payload["reasoning_effort"] = resolved_effort
        return payload

    def _build_messages(self, messages: list[LLMMessage]) -> list[dict[str, Any]]:
        result = []
        for message in messages:
            if message.images:
                content: list[dict[str, Any]] = [{"type": "text", "text": message.content}]
                for image in message.images:
                    if image.startswith("http"):
                        content.append({"type": "image_url", "image_url": {"url": image}})
                    else:
                        content.append({
                            "type": "image_url",
                            "image_url": {"url": f"data:image/png;base64,{image}"},
                        })
                result.append({"role": message.role, "content": content})
                continue
            result.append({"role": message.role, "content": message.content})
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
        payload = self._build_payload(
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            top_p=top_p,
            reasoning_effort=reasoning_effort,
            thinking=thinking,
            stream=False,
            **kwargs,
        )
        async with httpx.AsyncClient(timeout=120) as client:
            response = await client.post(
                f"{self.base_url}/chat/completions",
                headers=self._headers(),
                json=payload,
            )
            response.raise_for_status()
            data = response.json()

        choice = data["choices"][0]
        delta = {"content": choice.get("message", {}).get("content")}
        content_chunks = extract_content_chunks(delta)
        usage = self.normalize_usage(data.get("usage", {}))
        return LLMResponse(
            content="".join(content_chunks),
            usage=usage,
            finish_reason=choice.get("finish_reason"),
        )

    def _cache_read_prompt_tokens(self, raw_usage: dict[str, Any]) -> int:
        details = raw_usage.get("prompt_tokens_details")
        if not isinstance(details, dict):
            return 0
        return int(details.get("cached_tokens", 0) or 0)

    def _stream_usage_event(self, chunk: dict[str, Any]) -> LLMStreamEvent | None:
        raw_usage = chunk.get("usage")
        if not isinstance(raw_usage, dict):
            return None
        return LLMStreamEvent(type="usage", usage=self.normalize_usage(raw_usage))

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
        payload = self._build_payload(
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            top_p=top_p,
            reasoning_effort=reasoning_effort,
            thinking=thinking,
            stream=True,
            **kwargs,
        )
        async with httpx.AsyncClient(timeout=120) as client:
            async with client.stream(
                "POST",
                f"{self.base_url}/chat/completions",
                headers=self._headers(),
                json=payload,
            ) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    stripped_line = line.strip()
                    if not stripped_line.startswith("data:"):
                        continue
                    data_str = stripped_line[5:].lstrip()
                    if data_str == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data_str)
                    except json.JSONDecodeError:
                        continue
                    usage_event = self._stream_usage_event(chunk)
                    if usage_event is not None:
                        yield usage_event
                    choices = chunk.get("choices", [])
                    if not choices:
                        continue
                    delta = choices[0].get("delta", {})
                    if not isinstance(delta, dict):
                        continue
                    if include_thinking:
                        for reasoning in extract_reasoning_chunks(delta):
                            yield LLMStreamEvent(type="thinking", text=reasoning)
                    for content in extract_content_chunks(delta):
                        yield LLMStreamEvent(type="content", text=content)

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
        payload = {
            "model": kwargs.get("embedding_model", self.model),
            "input": text,
        }
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(
                f"{self.base_url}/embeddings",
                headers=self._headers(),
                json=payload,
            )
            response.raise_for_status()
            data = response.json()

        vector = data["data"][0]["embedding"]
        raw_usage = data.get("usage", {})
        usage = self._build_usage(
            task_type="embedding",
            model=payload["model"],
            prompt_tokens=raw_usage.get("prompt_tokens", 0),
            completion_tokens=0,
            total_tokens=raw_usage.get("total_tokens", 0),
            cache_read_prompt_tokens=self._cache_read_prompt_tokens(raw_usage),
        )
        return EmbeddingResponse(vector=vector, usage=usage)

    def normalize_usage(self, raw_usage: dict[str, Any]) -> UsageInfo:
        return self._build_usage(
            task_type="",
            prompt_tokens=raw_usage.get("prompt_tokens", 0),
            completion_tokens=raw_usage.get("completion_tokens", 0),
            total_tokens=raw_usage.get("total_tokens", 0),
            cache_read_prompt_tokens=self._cache_read_prompt_tokens(raw_usage),
        )
