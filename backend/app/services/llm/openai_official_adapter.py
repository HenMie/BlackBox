from __future__ import annotations

from collections.abc import Callable
from typing import Any, AsyncIterator

from openai import AsyncOpenAI

from app.services.llm.base import EmbeddingResponse, LLMMessage, LLMResponse, LLMStreamEvent
from app.services.llm.openai_adapter import OpenAIAdapter
from app.services.llm.openai_reasoning import extract_content_chunks, extract_reasoning_chunks


class OfficialOpenAIAdapter(OpenAIAdapter):
    """Official OpenAI lane adapter backed by the OpenAI SDK."""

    def __init__(
        self,
        api_key: str,
        model: str = "gpt-4o",
        base_url: str | None = None,
        *,
        pricing=None,
        client_factory: Callable[..., AsyncOpenAI] | None = None,
    ):
        super().__init__(api_key, model, base_url, pricing=pricing)
        self._client_factory = client_factory or AsyncOpenAI

    def uses_official_openai_api(self) -> bool:
        return True

    def _client(self) -> AsyncOpenAI:
        return self._client_factory(api_key=self.api_key, base_url=self.base_url)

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
        client = self._client()
        try:
            response = await client.chat.completions.create(**payload)
        finally:
            await client.close()
        choice = response.choices[0]
        delta = {"content": getattr(choice.message, "content", None)}
        usage = response.usage.model_dump() if response.usage else {}
        return LLMResponse(
            content="".join(extract_content_chunks(delta)),
            usage=self.normalize_usage(usage),
            finish_reason=choice.finish_reason,
        )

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
        client = self._client()
        try:
            stream = await client.chat.completions.create(**payload)
            async for chunk in stream:
                chunk_dict = chunk.model_dump()
                usage_event = self._stream_usage_event(chunk_dict)
                if usage_event is not None:
                    yield usage_event
                choices = chunk_dict.get("choices", [])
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
        finally:
            await client.close()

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
        model = kwargs.get("embedding_model", self.model)
        client = self._client()
        try:
            response = await client.embeddings.create(model=model, input=text)
        finally:
            await client.close()
        usage = response.usage.model_dump() if response.usage else {}
        return EmbeddingResponse(
            vector=response.data[0].embedding,
            usage=self._build_usage(
                task_type="embedding",
                model=model,
                prompt_tokens=usage.get("prompt_tokens", 0),
                completion_tokens=0,
                total_tokens=usage.get("total_tokens", 0),
                cache_read_prompt_tokens=self._cache_read_prompt_tokens(usage),
            ),
        )
