"""Tests for ClaudeAdapter.stream_with_thinking()."""
from __future__ import annotations

import json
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


def _make_sse_lines(events: list[dict]) -> list[str]:
    """Build SSE data lines from event dicts."""
    lines = []
    for evt in events:
        lines.append(f"data: {json.dumps(evt)}")
    return lines


class TestStreamWithThinking:
    @pytest.mark.asyncio
    @patch("app.services.llm.claude_adapter.httpx.AsyncClient")
    async def test_thinking_and_content_chunks(self, MockAsyncClient, adapter):
        """Verify thinking_delta yields ('thinking', ...) and text_delta yields ('content', ...)."""
        sse_events = [
            {"type": "content_block_delta", "delta": {"type": "thinking_delta", "thinking": "Let me think..."}},
            {"type": "content_block_delta", "delta": {"type": "thinking_delta", "thinking": " about this."}},
            {"type": "content_block_delta", "delta": {"type": "text_delta", "text": "The answer"}},
            {"type": "content_block_delta", "delta": {"type": "text_delta", "text": " is 42."}},
        ]
        lines = _make_sse_lines(sse_events)

        async def _aiter_lines():
            for line in lines:
                yield line

        mock_stream_resp = MagicMock()
        mock_stream_resp.raise_for_status = MagicMock()
        mock_stream_resp.aiter_lines = _aiter_lines
        mock_stream_resp.__aenter__ = AsyncMock(return_value=mock_stream_resp)
        mock_stream_resp.__aexit__ = AsyncMock(return_value=False)

        mock_client = AsyncMock()
        mock_client.stream = MagicMock(return_value=mock_stream_resp)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        MockAsyncClient.return_value = mock_client

        messages = [LLMMessage(role="user", content="What is the answer?")]
        chunks = []
        async for event in adapter.stream_with_thinking(messages, thinking=True):
            chunks.append((event.type, event.text))

        assert chunks == [
            ("thinking", "Let me think..."),
            ("thinking", " about this."),
            ("content", "The answer"),
            ("content", " is 42."),
        ]

    @pytest.mark.asyncio
    @patch("app.services.llm.claude_adapter.httpx.AsyncClient")
    async def test_no_thinking_deltas_yields_only_content(self, MockAsyncClient, adapter):
        """When API returns no thinking_delta, all output is content."""
        sse_events = [
            {"type": "content_block_delta", "delta": {"type": "text_delta", "text": "Hello"}},
        ]
        lines = _make_sse_lines(sse_events)

        async def _aiter_lines():
            for line in lines:
                yield line

        mock_stream_resp = MagicMock()
        mock_stream_resp.raise_for_status = MagicMock()
        mock_stream_resp.aiter_lines = _aiter_lines
        mock_stream_resp.__aenter__ = AsyncMock(return_value=mock_stream_resp)
        mock_stream_resp.__aexit__ = AsyncMock(return_value=False)

        mock_client = AsyncMock()
        mock_client.stream = MagicMock(return_value=mock_stream_resp)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        MockAsyncClient.return_value = mock_client

        messages = [LLMMessage(role="user", content="Hi")]
        chunks = []
        async for event in adapter.stream_with_thinking(messages, thinking=False):
            chunks.append((event.type, event.text))

        assert chunks == [("content", "Hello")]

    @pytest.mark.asyncio
    @patch("app.services.llm.claude_adapter.httpx.AsyncClient")
    async def test_thinking_enabled_sets_payload(self, MockAsyncClient, adapter):
        """Verify thinking=True sends thinking config in payload."""
        async def _aiter_lines():
            return
            yield  # make it an async generator

        mock_stream_resp = MagicMock()
        mock_stream_resp.raise_for_status = MagicMock()
        mock_stream_resp.aiter_lines = _aiter_lines
        mock_stream_resp.__aenter__ = AsyncMock(return_value=mock_stream_resp)
        mock_stream_resp.__aexit__ = AsyncMock(return_value=False)

        mock_client = AsyncMock()
        mock_client.stream = MagicMock(return_value=mock_stream_resp)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        MockAsyncClient.return_value = mock_client

        messages = [LLMMessage(role="user", content="Think")]
        async for _ in adapter.stream_with_thinking(messages, thinking=True, max_tokens=1024):
            pass

        call_args = mock_client.stream.call_args
        payload = call_args[1].get("json") or call_args.kwargs.get("json", {})
        assert payload.get("thinking") == {"type": "enabled", "budget_tokens": 1024}
        assert payload.get("temperature") == 1.0  # forced to 1.0 for thinking

    @pytest.mark.asyncio
    @patch("app.services.llm.claude_adapter.httpx.AsyncClient")
    async def test_reasoning_effort_maps_to_budget_tokens(self, MockAsyncClient, adapter):
        """reasoning_effort should map to thinking budget ratio."""
        async def _aiter_lines():
            return
            yield  # make it an async generator

        mock_stream_resp = MagicMock()
        mock_stream_resp.raise_for_status = MagicMock()
        mock_stream_resp.aiter_lines = _aiter_lines
        mock_stream_resp.__aenter__ = AsyncMock(return_value=mock_stream_resp)
        mock_stream_resp.__aexit__ = AsyncMock(return_value=False)

        mock_client = AsyncMock()
        mock_client.stream = MagicMock(return_value=mock_stream_resp)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        MockAsyncClient.return_value = mock_client

        messages = [LLMMessage(role="user", content="Think")]
        async for _ in adapter.stream_with_thinking(
            messages,
            thinking=True,
            reasoning_effort="medium",
            max_tokens=4096,
        ):
            pass

        call_args = mock_client.stream.call_args
        payload = call_args[1].get("json") or call_args.kwargs.get("json", {})
        assert payload.get("thinking") == {"type": "enabled", "budget_tokens": 2048}

    @pytest.mark.asyncio
    @patch("app.services.llm.claude_adapter.httpx.AsyncClient")
    async def test_thinking_adds_claude4_interleaved_beta_header(self, MockAsyncClient, adapter):
        """Claude 4 thinking requests should include interleaved-thinking beta header."""
        async def _aiter_lines():
            return
            yield  # make it an async generator

        mock_stream_resp = MagicMock()
        mock_stream_resp.raise_for_status = MagicMock()
        mock_stream_resp.aiter_lines = _aiter_lines
        mock_stream_resp.__aenter__ = AsyncMock(return_value=mock_stream_resp)
        mock_stream_resp.__aexit__ = AsyncMock(return_value=False)

        mock_client = AsyncMock()
        mock_client.stream = MagicMock(return_value=mock_stream_resp)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        MockAsyncClient.return_value = mock_client

        messages = [LLMMessage(role="user", content="Think")]
        async for _ in adapter.stream_with_thinking(messages, thinking=True):
            pass

        call_args = mock_client.stream.call_args
        headers = call_args[1].get("headers") or call_args.kwargs.get("headers", {})
        assert headers.get("anthropic-beta") == "interleaved-thinking-2025-05-14"

    @pytest.mark.asyncio
    @patch("app.services.llm.claude_adapter.httpx.AsyncClient")
    async def test_content_block_start_and_signature_delta_handling(self, MockAsyncClient, adapter):
        """content_block_start should emit chunks, signature_delta should be ignored."""
        sse_events = [
            {"type": "content_block_start", "content_block": {"type": "thinking", "thinking": "Plan:"}},
            {"type": "content_block_delta", "delta": {"type": "signature_delta", "signature": "abc"}},
            {"type": "content_block_start", "content_block": {"type": "text", "text": "Answer"}},
            {"type": "content_block_delta", "delta": {"type": "text_delta", "text": " done"}},
        ]
        lines = _make_sse_lines(sse_events)

        async def _aiter_lines():
            for line in lines:
                yield line

        mock_stream_resp = MagicMock()
        mock_stream_resp.raise_for_status = MagicMock()
        mock_stream_resp.aiter_lines = _aiter_lines
        mock_stream_resp.__aenter__ = AsyncMock(return_value=mock_stream_resp)
        mock_stream_resp.__aexit__ = AsyncMock(return_value=False)

        mock_client = AsyncMock()
        mock_client.stream = MagicMock(return_value=mock_stream_resp)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        MockAsyncClient.return_value = mock_client

        messages = [LLMMessage(role="user", content="Go")]
        chunks = []
        async for event in adapter.stream_with_thinking(messages, thinking=True):
            chunks.append((event.type, event.text))

        assert chunks == [
            ("thinking", "Plan:"),
            ("content", "Answer"),
            ("content", " done"),
        ]


class TestNormalizeUsage:
    def test_tracks_cache_write_and_read_tokens_separately(self):
        adapter = ClaudeAdapter(api_key="test-key", model="claude-sonnet-4-20250514")

        usage = adapter.normalize_usage({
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
    @patch("app.services.llm.claude_adapter.httpx.AsyncClient")
    async def test_claude_opus_46_adds_interleaved_beta_header(
        self,
        MockAsyncClient,
        adapter_claude_opus_46,
    ):
        """claude-opus-4-6 should use interleaved-thinking beta header."""
        async def _aiter_lines():
            return
            yield  # make it an async generator

        mock_stream_resp = MagicMock()
        mock_stream_resp.raise_for_status = MagicMock()
        mock_stream_resp.aiter_lines = _aiter_lines
        mock_stream_resp.__aenter__ = AsyncMock(return_value=mock_stream_resp)
        mock_stream_resp.__aexit__ = AsyncMock(return_value=False)

        mock_client = AsyncMock()
        mock_client.stream = MagicMock(return_value=mock_stream_resp)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        MockAsyncClient.return_value = mock_client

        messages = [LLMMessage(role="user", content="Think")]
        async for _ in adapter_claude_opus_46.stream_with_thinking(messages, thinking=True):
            pass

        call_args = mock_client.stream.call_args
        headers = call_args[1].get("headers") or call_args.kwargs.get("headers", {})
        assert headers.get("anthropic-beta") == "interleaved-thinking-2025-05-14"

    @pytest.mark.asyncio
    @patch("app.services.llm.claude_adapter.httpx.AsyncClient")
    async def test_claude_sonnet_46_adds_interleaved_beta_header(
        self,
        MockAsyncClient,
        adapter_claude_sonnet_46,
    ):
        """claude-sonnet-4-6 should use interleaved-thinking beta header."""
        async def _aiter_lines():
            return
            yield  # make it an async generator

        mock_stream_resp = MagicMock()
        mock_stream_resp.raise_for_status = MagicMock()
        mock_stream_resp.aiter_lines = _aiter_lines
        mock_stream_resp.__aenter__ = AsyncMock(return_value=mock_stream_resp)
        mock_stream_resp.__aexit__ = AsyncMock(return_value=False)

        mock_client = AsyncMock()
        mock_client.stream = MagicMock(return_value=mock_stream_resp)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        MockAsyncClient.return_value = mock_client

        messages = [LLMMessage(role="user", content="Think")]
        async for _ in adapter_claude_sonnet_46.stream_with_thinking(messages, thinking=True):
            pass

        call_args = mock_client.stream.call_args
        headers = call_args[1].get("headers") or call_args.kwargs.get("headers", {})
        assert headers.get("anthropic-beta") == "interleaved-thinking-2025-05-14"
