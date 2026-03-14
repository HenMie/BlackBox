from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from app.config import get_settings
from app.services.llm.base import LLMMessage
from app.services.llm.openai_compat_litellm_adapter import OpenAICompatLiteLLMAdapter


class _FakeUsage:
    def __init__(self, payload: dict):
        self._payload = payload

    def model_dump(self) -> dict:
        return self._payload


class _FakeChunk:
    def __init__(self, payload: dict):
        self._payload = payload

    def model_dump(self) -> dict:
        return self._payload


class _FakeStream:
    def __init__(self, chunks: list[_FakeChunk]):
        self._chunks = chunks

    def __aiter__(self):
        return self._iterate()

    async def _iterate(self):
        for chunk in self._chunks:
            yield chunk


@pytest.mark.asyncio
async def test_generate_uses_litellm_completion():
    mock_acompletion = AsyncMock()
    mock_acompletion.return_value = {
        "choices": [{"message": {"content": "hello from litellm"}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 7, "completion_tokens": 3, "total_tokens": 10},
    }
    adapter = OpenAICompatLiteLLMAdapter(
        api_key="sk-test",
        model="deepseek-chat",
        base_url="https://api.deepseek.com/v1",
    )

    with patch.object(
        adapter,
        "_load_litellm",
        return_value=(mock_acompletion, AsyncMock()),
    ):
        result = await adapter.generate(
            [LLMMessage(role="user", content="Hi")],
            max_tokens=12,
        )

    assert result.content == "hello from litellm"
    assert result.usage.total_tokens == 10
    payload = mock_acompletion.await_args.kwargs
    assert payload["api_base"] == "https://api.deepseek.com/v1"
    assert payload["max_tokens"] == 12
    assert "max_completion_tokens" not in payload


@pytest.mark.asyncio
async def test_stream_uses_litellm_stream_usage_contract():
    mock_acompletion = AsyncMock()
    mock_acompletion.return_value = _FakeStream(
        [
            _FakeChunk({"choices": [{"delta": {"content": "Hello"}}]}),
            _FakeChunk(
                {
                    "choices": [],
                    "usage": {
                        "prompt_tokens": 5,
                        "completion_tokens": 1,
                        "total_tokens": 6,
                    },
                }
            ),
        ]
    )
    adapter = OpenAICompatLiteLLMAdapter(
        api_key="sk-test",
        model="deepseek-chat",
        base_url="https://api.deepseek.com/v1",
    )

    with patch.object(
        adapter,
        "_load_litellm",
        return_value=(mock_acompletion, AsyncMock()),
    ):
        events = []
        async for event in adapter.stream([LLMMessage(role="user", content="Hi")]):
            events.append(event)

    assert [event.type for event in events] == ["content", "usage"]
    assert events[0].text == "Hello"
    assert events[1].usage is not None
    assert events[1].usage.total_tokens == 6
    payload = mock_acompletion.await_args.kwargs
    assert payload["stream"] is True
    assert payload["stream_options"] == {"include_usage": True}


@pytest.mark.asyncio
async def test_embed_uses_litellm_embedding():
    mock_aembedding = AsyncMock()
    mock_aembedding.return_value = SimpleNamespace(
        model_dump=lambda: {
            "data": [{"embedding": [0.1, 0.2]}],
            "usage": {"prompt_tokens": 4, "total_tokens": 4},
        }
    )
    adapter = OpenAICompatLiteLLMAdapter(
        api_key="sk-test",
        model="text-embedding-3-small",
        base_url="https://api.deepseek.com/v1",
    )

    with patch.object(
        adapter,
        "_load_litellm",
        return_value=(AsyncMock(), mock_aembedding),
    ):
        result = await adapter.embed("embed me")

    assert result.vector == [0.1, 0.2]
    assert result.usage.prompt_tokens == 4
    payload = mock_aembedding.await_args.kwargs
    assert payload["api_base"] == "https://api.deepseek.com/v1"


def test_load_litellm_import_smoke_when_enabled(monkeypatch):
    monkeypatch.setenv("OPENAI_COMPAT_LITELLM_ENABLED", "true")
    get_settings.cache_clear()
    try:
        adapter = OpenAICompatLiteLLMAdapter(
            api_key="sk-test",
            model="deepseek-chat",
            base_url="https://api.deepseek.com/v1",
        )
        acompletion, aembedding = adapter._load_litellm()
        assert callable(acompletion)
        assert callable(aembedding)
    finally:
        get_settings.cache_clear()
