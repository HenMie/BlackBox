from __future__ import annotations

from typing import Any, AsyncIterator

from app.config import get_settings
from app.services.llm.base import EmbeddingResponse, LLMResponse, LLMStreamEvent, UsageInfo
from app.services.llm.openai_compat_adapter import OpenAICompatAdapter
from app.services.llm.openai_reasoning import extract_content_chunks, extract_reasoning_chunks


class OpenAICompatLiteLLMAdapter(OpenAICompatAdapter):
    """LiteLLM-backed compat lane. No silent fallback to handwritten adapter."""

    def _ensure_enabled(self) -> None:
        settings = get_settings()
        if not settings.OPENAI_COMPAT_LITELLM_ENABLED:
            raise RuntimeError("LiteLLM compat adapter is disabled by OPENAI_COMPAT_LITELLM_ENABLED")

    def _load_litellm(self) -> tuple[Any, Any]:
        self._ensure_enabled()
        try:
            from litellm import acompletion, aembedding
        except ImportError as exc:
            raise RuntimeError(
                "LiteLLM compat adapter requires the 'litellm' package to be installed"
            ) from exc
        return acompletion, aembedding

    def _completion_options(self, **kwargs: Any) -> dict[str, Any]:
        return {
            "model": self.model,
            "api_key": self.api_key,
            "api_base": self.base_url,
            **kwargs,
        }

    def _to_dict(self, payload: Any) -> dict[str, Any]:
        if payload is None:
            return {}
        if isinstance(payload, dict):
            return payload
        if hasattr(payload, "model_dump"):
            return payload.model_dump()
        if hasattr(payload, "dict"):
            return payload.dict()
        raise TypeError(f"Unsupported LiteLLM payload type: {type(payload)!r}")

    async def generate(
        self,
        messages,
        *,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        top_p: float = 1.0,
        reasoning_effort: str | None = None,
        thinking: bool = False,
        **kwargs,
    ) -> LLMResponse:
        acompletion, _ = self._load_litellm()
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
        response = await acompletion(**self._completion_options(**payload))
        data = self._to_dict(response)
        choice = data["choices"][0]
        delta = {"content": choice.get("message", {}).get("content")}
        return LLMResponse(
            content="".join(extract_content_chunks(delta)),
            usage=self.normalize_usage(data.get("usage", {})),
            finish_reason=choice.get("finish_reason"),
        )

    async def _stream_events(
        self,
        messages,
        *,
        include_thinking: bool,
        temperature: float,
        max_tokens: int,
        top_p: float,
        reasoning_effort: str | None,
        thinking: bool,
        **kwargs,
    ) -> AsyncIterator[LLMStreamEvent]:
        acompletion, _ = self._load_litellm()
        payload = self._build_payload(
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            top_p=top_p,
            reasoning_effort=reasoning_effort,
            thinking=thinking,
            stream=True,
            stream_options={"include_usage": True},
            **kwargs,
        )
        stream = await acompletion(**self._completion_options(**payload))
        async for chunk in stream:
            chunk_dict = self._to_dict(chunk)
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

    async def stream(
        self,
        messages,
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
        messages,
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
        _, aembedding = self._load_litellm()
        model = kwargs.get("embedding_model", self.model)
        response = await aembedding(
            model=model,
            input=text,
            api_key=self.api_key,
            api_base=self.base_url,
        )
        data = self._to_dict(response)
        raw_usage = data.get("usage", {})
        return EmbeddingResponse(
            vector=data["data"][0]["embedding"],
            usage=self._build_usage(
                task_type="embedding",
                model=model,
                prompt_tokens=int(raw_usage.get("prompt_tokens", 0) or 0),
                completion_tokens=0,
                total_tokens=int(raw_usage.get("total_tokens", 0) or 0),
                cache_read_prompt_tokens=self._cache_read_prompt_tokens(raw_usage),
            ),
        )

    def normalize_usage(self, raw_usage: dict[str, Any]) -> UsageInfo:
        return self._build_usage(
            task_type="",
            prompt_tokens=int(raw_usage.get("prompt_tokens", 0) or 0),
            completion_tokens=int(raw_usage.get("completion_tokens", 0) or 0),
            total_tokens=int(raw_usage.get("total_tokens", 0) or 0),
            cache_read_prompt_tokens=self._cache_read_prompt_tokens(raw_usage),
        )
