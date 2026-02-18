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
        async for chunk_type, text in adapter.stream_with_thinking(messages, thinking=True):
            chunks.append((chunk_type, text))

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
        async for chunk_type, text in adapter.stream_with_thinking(messages, thinking=False):
            chunks.append((chunk_type, text))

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
