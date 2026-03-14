from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.llm.base import LLMMessage
from app.services.llm.claude_adapter import ClaudeAdapter


@pytest.fixture
def adapter():
    return ClaudeAdapter(api_key="test-key", model="claude-sonnet-4-20250514")


@pytest.fixture
def adapter_claude_opus_46():
    return ClaudeAdapter(api_key="test-key", model="claude-opus-4-6")


@pytest.fixture
def adapter_claude_sonnet_46():
    return ClaudeAdapter(api_key="test-key", model="claude-sonnet-4-6")


def _usage(**overrides):
    data = {
        "input_tokens": 0,
        "output_tokens": 0,
        "cache_creation_input_tokens": 0,
        "cache_read_input_tokens": 0,
    }
    data.update(overrides)
    return SimpleNamespace(model_dump=lambda: data)


def _event(event_type: str, **kwargs):
    return SimpleNamespace(type=event_type, model_dump=lambda: {"type": event_type, **kwargs}, **kwargs)


class _StreamContext:
    def __init__(self, events):
        self._events = events

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    def __aiter__(self):
        return self._iterate()

    async def _iterate(self):
        for event in self._events:
            yield event


class TestStreamWithThinking:
    @pytest.mark.asyncio
    @patch("app.services.llm.claude_adapter.AsyncAnthropic")
    async def test_thinking_and_content_chunks(self, MockClient, adapter):
        client = MockClient.return_value
        client.close = AsyncMock()
        client.messages.stream = MagicMock(return_value=_StreamContext([
            _event("content_block_delta", delta={"type": "thinking_delta", "thinking": "Let me think..."}),
            _event("content_block_delta", delta={"type": "thinking_delta", "thinking": " about this."}),
            _event("content_block_delta", delta={"type": "text_delta", "text": "The answer"}),
            _event("content_block_delta", delta={"type": "text_delta", "text": " is 42."}),
        ]))

        chunks = []
        async for event in adapter.stream_with_thinking([LLMMessage(role="user", content="What is the answer?")], thinking=True):
            chunks.append((event.type, event.text))

        assert chunks == [
            ("thinking", "Let me think..."),
            ("thinking", " about this."),
            ("content", "The answer"),
            ("content", " is 42."),
        ]
        client.close.assert_awaited_once()

    @pytest.mark.asyncio
    @patch("app.services.llm.claude_adapter.AsyncAnthropic")
    async def test_no_thinking_deltas_yields_only_content(self, MockClient, adapter):
        client = MockClient.return_value
        client.close = AsyncMock()
        client.messages.stream = MagicMock(return_value=_StreamContext([
            _event("content_block_delta", delta={"type": "text_delta", "text": "Hello"}),
        ]))

        chunks = []
        async for event in adapter.stream_with_thinking([LLMMessage(role="user", content="Hi")], thinking=False):
            chunks.append((event.type, event.text))

        assert chunks == [("content", "Hello")]

    @pytest.mark.asyncio
    @patch("app.services.llm.claude_adapter.AsyncAnthropic")
    async def test_thinking_enabled_sets_payload(self, MockClient, adapter):
        client = MockClient.return_value
        client.close = AsyncMock()
        client.messages.stream = MagicMock(return_value=_StreamContext([]))

        async for _ in adapter.stream_with_thinking([LLMMessage(role="user", content="Think")], thinking=True, max_tokens=1024):
            pass

        kwargs = client.messages.stream.call_args.kwargs
        assert kwargs["thinking"] == {"type": "enabled", "budget_tokens": 1024}
        assert kwargs["temperature"] == 1.0

    @pytest.mark.asyncio
    @patch("app.services.llm.claude_adapter.AsyncAnthropic")
    async def test_reasoning_effort_maps_to_budget_tokens(self, MockClient, adapter):
        client = MockClient.return_value
        client.close = AsyncMock()
        client.messages.stream = MagicMock(return_value=_StreamContext([]))

        async for _ in adapter.stream_with_thinking(
            [LLMMessage(role="user", content="Think")],
            thinking=True,
            reasoning_effort="medium",
            max_tokens=4096,
        ):
            pass

        kwargs = client.messages.stream.call_args.kwargs
        assert kwargs["thinking"] == {"type": "enabled", "budget_tokens": 2048}

    @pytest.mark.asyncio
    @patch("app.services.llm.claude_adapter.AsyncAnthropic")
    async def test_thinking_adds_claude4_interleaved_beta_header(self, MockClient, adapter):
        client = MockClient.return_value
        client.close = AsyncMock()
        client.messages.stream = MagicMock(return_value=_StreamContext([]))

        async for _ in adapter.stream_with_thinking([LLMMessage(role="user", content="Think")], thinking=True):
            pass

        kwargs = client.messages.stream.call_args.kwargs
        assert kwargs["extra_headers"]["anthropic-beta"] == "interleaved-thinking-2025-05-14"

    @pytest.mark.asyncio
    @patch("app.services.llm.claude_adapter.AsyncAnthropic")
    async def test_content_block_start_and_signature_delta_handling(self, MockClient, adapter):
        client = MockClient.return_value
        client.close = AsyncMock()
        client.messages.stream = MagicMock(return_value=_StreamContext([
            _event("content_block_start", content_block={"type": "thinking", "thinking": "Plan:"}),
            _event("content_block_delta", delta={"type": "signature_delta", "signature": "abc"}),
            _event("content_block_start", content_block={"type": "text", "text": "Answer"}),
            _event("content_block_delta", delta={"type": "text_delta", "text": " done"}),
        ]))

        chunks = []
        async for event in adapter.stream_with_thinking([LLMMessage(role="user", content="Go")], thinking=True):
            chunks.append((event.type, event.text))

        assert chunks == [
            ("thinking", "Plan:"),
            ("content", "Answer"),
            ("content", " done"),
        ]

    @pytest.mark.asyncio
    @patch("app.services.llm.claude_adapter.AsyncAnthropic")
    async def test_stream_emits_usage_event(self, MockClient, adapter):
        client = MockClient.return_value
        client.close = AsyncMock()
        client.messages.stream = MagicMock(return_value=_StreamContext([
            _event(
                "message_start",
                message=SimpleNamespace(usage=_usage(input_tokens=100, output_tokens=50)),
            ),
            _event("message_stop"),
        ]))

        events = []
        async for event in adapter.stream([LLMMessage(role="user", content="Go")], thinking=False):
            events.append(event)

        usage = [event.usage for event in events if event.type == "usage"][0]
        assert usage.prompt_tokens == 100
        assert usage.completion_tokens == 50


class TestGenerateAndNormalizeUsage:
    @pytest.mark.asyncio
    @patch("app.services.llm.claude_adapter.AsyncAnthropic")
    async def test_generate_uses_sdk_response(self, MockClient, adapter):
        client = MockClient.return_value
        client.close = AsyncMock()
        client.messages.create = AsyncMock(return_value=SimpleNamespace(
            content=[SimpleNamespace(type="text", text="Hello"), SimpleNamespace(type="tool_use", text="")],
            usage=_usage(input_tokens=100, output_tokens=20),
            stop_reason="end_turn",
        ))

        response = await adapter.generate([LLMMessage(role="user", content="Hi")])

        assert response.content == "Hello"
        assert response.finish_reason == "end_turn"
        assert response.usage.prompt_tokens == 100
        client.close.assert_awaited_once()

    def test_tracks_cache_write_and_read_tokens_separately(self):
        usage = ClaudeAdapter(api_key="test-key", model="claude-sonnet-4-20250514").normalize_usage({
            "input_tokens": 100,
            "cache_creation_input_tokens": 30,
            "cache_read_input_tokens": 20,
            "output_tokens": 50,
        })

        assert usage.prompt_tokens == 150
        assert usage.cache_write_prompt_tokens == 30
        assert usage.cache_read_prompt_tokens == 20
        assert usage.total_tokens == 200

    @pytest.mark.asyncio
    @patch("app.services.llm.claude_adapter.AsyncAnthropic")
    async def test_claude_opus_46_adds_interleaved_beta_header(self, MockClient, adapter_claude_opus_46):
        client = MockClient.return_value
        client.close = AsyncMock()
        client.messages.stream = MagicMock(return_value=_StreamContext([]))

        async for _ in adapter_claude_opus_46.stream_with_thinking([LLMMessage(role="user", content="Think")], thinking=True):
            pass

        kwargs = client.messages.stream.call_args.kwargs
        assert kwargs["extra_headers"]["anthropic-beta"] == "interleaved-thinking-2025-05-14"

    @pytest.mark.asyncio
    @patch("app.services.llm.claude_adapter.AsyncAnthropic")
    async def test_claude_sonnet_46_adds_interleaved_beta_header(self, MockClient, adapter_claude_sonnet_46):
        client = MockClient.return_value
        client.close = AsyncMock()
        client.messages.stream = MagicMock(return_value=_StreamContext([]))

        async for _ in adapter_claude_sonnet_46.stream_with_thinking([LLMMessage(role="user", content="Think")], thinking=True):
            pass

        kwargs = client.messages.stream.call_args.kwargs
        assert kwargs["extra_headers"]["anthropic-beta"] == "interleaved-thinking-2025-05-14"
