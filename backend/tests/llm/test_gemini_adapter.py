"""Tests for GeminiAdapter official SDK integration."""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.llm.base import LLMMessage
from app.services.llm.gemini_adapter import GeminiAdapter


@pytest.fixture
def adapter():
    return GeminiAdapter(api_key="test-key", model="gemini-2.0-flash")


@pytest.fixture
def adapter_gemini3():
    return GeminiAdapter(api_key="test-key", model="gemini-3-pro-preview")


@pytest.fixture
def adapter_gemini3_flash():
    return GeminiAdapter(api_key="test-key", model="gemini-3-flash-preview")


@pytest.fixture
def adapter_gemini31_pro():
    return GeminiAdapter(api_key="test-key", model="gemini-3.1-pro-preview")


def _usage(**overrides):
    data = {
        "prompt_token_count": 0,
        "cached_content_token_count": 0,
        "candidates_token_count": 0,
        "total_token_count": 0,
    }
    data.update(overrides)
    return SimpleNamespace(model_dump=lambda: data)


def _part(text: str, thought: bool | None = None):
    return SimpleNamespace(text=text, thought=thought)


def _candidate(parts, finish_reason=None):
    return SimpleNamespace(content=SimpleNamespace(parts=parts), finish_reason=finish_reason)


class _AsyncStream:
    def __init__(self, chunks):
        self._chunks = chunks

    def __aiter__(self):
        return self._iterate()

    async def _iterate(self):
        for chunk in self._chunks:
            yield chunk


class TestStreamWithThinking:
    @pytest.mark.asyncio
    @patch("app.services.llm.gemini_adapter.genai.Client")
    async def test_thought_parts_yield_thinking(self, MockClient, adapter):
        client = MockClient.return_value
        client.aio.aclose = AsyncMock()
        client.aio.models.generate_content_stream = MagicMock(return_value=_AsyncStream([
            SimpleNamespace(candidates=[_candidate([_part("Analyzing...", True)])], usage_metadata=None),
            SimpleNamespace(candidates=[_candidate([_part("The result is:", False)])], usage_metadata=None),
        ]))

        chunks = []
        async for event in adapter.stream_with_thinking([LLMMessage(role="user", content="Analyze this")], thinking=True):
            chunks.append((event.type, event.text))

        assert chunks == [("thinking", "Analyzing..."), ("content", "The result is:")]
        client.aio.aclose.assert_awaited_once()

    @pytest.mark.asyncio
    @patch("app.services.llm.gemini_adapter.genai.Client")
    async def test_no_thought_field_yields_content(self, MockClient, adapter):
        client = MockClient.return_value
        client.aio.aclose = AsyncMock()
        client.aio.models.generate_content_stream = MagicMock(return_value=_AsyncStream([
            SimpleNamespace(candidates=[_candidate([_part("Hello")])], usage_metadata=None),
        ]))

        chunks = []
        async for event in adapter.stream_with_thinking([LLMMessage(role="user", content="Hi")]):
            chunks.append((event.type, event.text))

        assert chunks == [("content", "Hello")]

    @pytest.mark.asyncio
    @patch("app.services.llm.gemini_adapter.genai.Client")
    async def test_stream_emits_usage_event(self, MockClient, adapter):
        client = MockClient.return_value
        client.aio.aclose = AsyncMock()
        client.aio.models.generate_content_stream = MagicMock(return_value=_AsyncStream([
            SimpleNamespace(candidates=[_candidate([_part("Hello")])], usage_metadata=_usage(prompt_token_count=90, candidates_token_count=10, total_token_count=100)),
        ]))

        events = []
        async for event in adapter.stream([LLMMessage(role="user", content="Hi")]):
            events.append(event)

        usage = [event.usage for event in events if event.type == "usage"][0]
        assert usage.prompt_tokens == 90
        assert usage.completion_tokens == 10
        assert usage.total_tokens == 100


class TestGenerateAndConfig:
    def test_reads_cached_content_tokens(self):
        usage = GeminiAdapter(api_key="test-key", model="gemini-2.0-flash").normalize_usage({
            "promptTokenCount": 90,
            "cachedContentTokenCount": 25,
            "candidatesTokenCount": 10,
            "totalTokenCount": 100,
        })

        assert usage.prompt_tokens == 90
        assert usage.cache_write_prompt_tokens == 0
        assert usage.cache_read_prompt_tokens == 25
        assert usage.total_tokens == 100

    @pytest.mark.asyncio
    @patch("app.services.llm.gemini_adapter.genai.Client")
    async def test_thinking_config_in_payload(self, MockClient, adapter):
        client = MockClient.return_value
        client.aio.aclose = AsyncMock()
        client.aio.models.generate_content_stream = MagicMock(return_value=_AsyncStream([]))

        async for _ in adapter.stream_with_thinking([LLMMessage(role="user", content="Think")], thinking=True, max_tokens=2048):
            pass

        config = client.aio.models.generate_content_stream.call_args.kwargs["config"].model_dump(exclude_none=True)
        assert config["thinking_config"] == {"thinking_budget": 2048, "include_thoughts": True}

    @pytest.mark.asyncio
    @patch("app.services.llm.gemini_adapter.genai.Client")
    async def test_reasoning_effort_maps_to_thinking_level_for_gemini3(self, MockClient, adapter_gemini3):
        client = MockClient.return_value
        client.aio.aclose = AsyncMock()
        client.aio.models.generate_content_stream = MagicMock(return_value=_AsyncStream([]))

        async for _ in adapter_gemini3.stream_with_thinking(
            [LLMMessage(role="user", content="Think harder")],
            thinking=True,
            reasoning_effort="high",
            max_tokens=1024,
        ):
            pass

        config = client.aio.models.generate_content_stream.call_args.kwargs["config"].model_dump(exclude_none=True)
        assert config["thinking_config"] == {
            "thinking_budget": 1024,
            "include_thoughts": True,
            "thinking_level": "HIGH",
        }

    @pytest.mark.asyncio
    @patch("app.services.llm.gemini_adapter.genai.Client")
    async def test_gemini3_pro_medium_effort_downgrades_to_high(self, MockClient, adapter_gemini3):
        client = MockClient.return_value
        client.aio.aclose = AsyncMock()
        client.aio.models.generate_content_stream = MagicMock(return_value=_AsyncStream([]))

        async for _ in adapter_gemini3.stream_with_thinking(
            [LLMMessage(role="user", content="Think medium")],
            thinking=True,
            reasoning_effort="medium",
        ):
            pass

        config = client.aio.models.generate_content_stream.call_args.kwargs["config"].model_dump(exclude_none=True)
        assert config["thinking_config"]["thinking_level"] == "HIGH"

    @pytest.mark.asyncio
    @patch("app.services.llm.gemini_adapter.genai.Client")
    async def test_gemini3_flash_keeps_medium_level(self, MockClient, adapter_gemini3_flash):
        client = MockClient.return_value
        client.aio.aclose = AsyncMock()
        client.aio.models.generate_content_stream = MagicMock(return_value=_AsyncStream([]))

        async for _ in adapter_gemini3_flash.stream_with_thinking(
            [LLMMessage(role="user", content="Think medium")],
            thinking=True,
            reasoning_effort="medium",
        ):
            pass

        config = client.aio.models.generate_content_stream.call_args.kwargs["config"].model_dump(exclude_none=True)
        assert config["thinking_config"]["thinking_level"] == "MEDIUM"

    @pytest.mark.asyncio
    @patch("app.services.llm.gemini_adapter.genai.Client")
    async def test_gemini31_pro_keeps_medium_level(self, MockClient, adapter_gemini31_pro):
        client = MockClient.return_value
        client.aio.aclose = AsyncMock()
        client.aio.models.generate_content_stream = MagicMock(return_value=_AsyncStream([]))

        async for _ in adapter_gemini31_pro.stream_with_thinking(
            [LLMMessage(role="user", content="Think medium")],
            thinking=True,
            reasoning_effort="medium",
        ):
            pass

        config = client.aio.models.generate_content_stream.call_args.kwargs["config"].model_dump(exclude_none=True)
        assert config["thinking_config"]["thinking_level"] == "MEDIUM"

    @pytest.mark.asyncio
    @patch("app.services.llm.gemini_adapter.genai.Client")
    async def test_generate_uses_sdk_response(self, MockClient, adapter):
        client = MockClient.return_value
        client.aio.aclose = AsyncMock()
        client.aio.models.generate_content = AsyncMock(return_value=SimpleNamespace(
            text="Hello",
            usage_metadata=_usage(prompt_token_count=10, candidates_token_count=5, total_token_count=15),
            candidates=[_candidate([], finish_reason="STOP")],
        ))

        response = await adapter.generate([LLMMessage(role="user", content="Hi")])

        assert response.content == "Hello"
        assert response.finish_reason == "STOP"
        assert response.usage.total_tokens == 15
        client.aio.aclose.assert_awaited_once()

    @pytest.mark.asyncio
    @patch("app.services.llm.gemini_adapter.genai.Client")
    async def test_embed_uses_sdk_response(self, MockClient, adapter):
        client = MockClient.return_value
        client.aio.aclose = AsyncMock()
        client.aio.models.embed_content = AsyncMock(return_value=SimpleNamespace(
            embeddings=[SimpleNamespace(values=[0.1, 0.2])],
        ))

        response = await adapter.embed("hello")

        assert response.vector == [0.1, 0.2]
        client.aio.aclose.assert_awaited_once()
