"""Tests for app.services.llm.openai_adapter – message building, generate, stream."""

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.llm.openai_adapter import OpenAIAdapter
from app.services.llm.base import LLMMessage


# ── _build_messages ──────────────────────────────────────────────────────


class TestBuildMessages:
    def setup_method(self):
        self.adapter = OpenAIAdapter(api_key="test-key", model="gpt-4o")

    def test_plain_text_message(self):
        """Plain messages are formatted as {role, content} dicts."""
        msgs = [LLMMessage(role="user", content="Hello")]
        result = self.adapter._build_messages(msgs)
        assert result == [{"role": "user", "content": "Hello"}]

    def test_system_and_user_messages(self):
        """Multiple messages preserve role and content order."""
        msgs = [
            LLMMessage(role="system", content="You are helpful."),
            LLMMessage(role="user", content="Hi"),
        ]
        result = self.adapter._build_messages(msgs)
        assert len(result) == 2
        assert result[0]["role"] == "system"
        assert result[1]["role"] == "user"

    def test_message_with_url_image(self):
        """Messages with HTTP image URLs use image_url content blocks."""
        msgs = [LLMMessage(role="user", content="Describe this", images=["https://example.com/img.png"])]
        result = self.adapter._build_messages(msgs)
        assert len(result) == 1
        content = result[0]["content"]
        assert isinstance(content, list)
        assert content[0] == {"type": "text", "text": "Describe this"}
        assert content[1]["type"] == "image_url"
        assert content[1]["image_url"]["url"] == "https://example.com/img.png"

    def test_message_with_base64_image(self):
        """Non-HTTP image strings are treated as base64 data."""
        msgs = [LLMMessage(role="user", content="What's this?", images=["iVBOR...base64data"])]
        result = self.adapter._build_messages(msgs)
        content = result[0]["content"]
        assert content[1]["image_url"]["url"].startswith("data:image/png;base64,")

    def test_message_with_multiple_images(self):
        """Multiple images produce multiple image_url blocks."""
        msgs = [LLMMessage(
            role="user",
            content="Compare",
            images=["https://a.com/1.png", "https://b.com/2.png"],
        )]
        result = self.adapter._build_messages(msgs)
        content = result[0]["content"]
        assert len(content) == 3  # 1 text + 2 images


# ── generate ─────────────────────────────────────────────────────────────


class TestGenerate:
    @pytest.mark.asyncio
    @patch("app.services.llm.openai_adapter.httpx.AsyncClient")
    async def test_generate_returns_response(self, MockAsyncClient):
        """generate() POSTs to /chat/completions and returns LLMResponse."""
        mock_resp = MagicMock()
        mock_resp.json.return_value = {
            "choices": [
                {
                    "message": {"content": "Hello from GPT!"},
                    "finish_reason": "stop",
                }
            ],
            "usage": {
                "prompt_tokens": 10,
                "completion_tokens": 5,
                "total_tokens": 15,
            },
        }
        mock_resp.raise_for_status = MagicMock()

        mock_client = AsyncMock()
        mock_client.post = AsyncMock(return_value=mock_resp)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        MockAsyncClient.return_value = mock_client

        adapter = OpenAIAdapter(api_key="sk-test", model="gpt-4o")
        msgs = [LLMMessage(role="user", content="Say hello")]

        result = await adapter.generate(msgs, temperature=0.5, max_tokens=100)

        assert result.content == "Hello from GPT!"
        assert result.finish_reason == "stop"
        assert result.usage.prompt_tokens == 10
        assert result.usage.completion_tokens == 5
        assert result.usage.total_tokens == 15

        # Verify POST was called with correct URL
        mock_client.post.assert_awaited_once()
        call_args = mock_client.post.call_args
        assert "/chat/completions" in call_args[0][0]



# ── stream ───────────────────────────────────────────────────────────────


class TestStream:
    @pytest.mark.asyncio
    @patch("app.services.llm.openai_adapter.httpx.AsyncClient")
    async def test_stream_yields_content_chunks(self, MockAsyncClient):
        """stream() yields content strings from SSE delta chunks."""
        # Build SSE lines
        sse_lines = [
            'data: {"choices":[{"delta":{"content":"Hello"}}]}',
            'data: {"choices":[{"delta":{"content":" world"}}]}',
            'data: {"choices":[{"delta":{}}]}',
            "data: [DONE]",
        ]

        # Create an async iterator for aiter_lines
        async def _aiter_lines():
            for line in sse_lines:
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

        adapter = OpenAIAdapter(api_key="sk-test", model="gpt-4o")
        msgs = [LLMMessage(role="user", content="Stream test")]

        collected = []
        async for event in adapter.stream(msgs):
            collected.append((event.type, event.text))

        assert collected == [
            ("content", "Hello"),
            ("content", " world"),
        ]

    @pytest.mark.asyncio
    @patch("app.services.llm.openai_adapter.httpx.AsyncClient")
    async def test_stream_skips_non_data_lines(self, MockAsyncClient):
        """stream() ignores lines that don't start with 'data: '."""
        sse_lines = [
            ": keepalive",
            "",
            'data: {"choices":[{"delta":{"content":"ok"}}]}',
            "data: [DONE]",
        ]

        async def _aiter_lines():
            for line in sse_lines:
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

        adapter = OpenAIAdapter(api_key="sk-test", model="gpt-4o")
        msgs = [LLMMessage(role="user", content="Test")]

        collected = []
        async for event in adapter.stream(msgs):
            collected.append((event.type, event.text))

        assert collected == [("content", "ok")]

    @pytest.mark.asyncio
    @patch("app.services.llm.openai_adapter.httpx.AsyncClient")
    async def test_stream_emits_usage_event(self, MockAsyncClient):
        sse_lines = [
            'data: {"choices":[{"delta":{"content":"Hello"}}]}',
            'data: {"choices":[],"usage":{"prompt_tokens":12,"completion_tokens":4,"total_tokens":16,"prompt_tokens_details":{"cached_tokens":3}}}',
            "data: [DONE]",
        ]

        async def _aiter_lines():
            for line in sse_lines:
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

        adapter = OpenAIAdapter(api_key="sk-test", model="gpt-4o")
        events = []
        async for event in adapter.stream([LLMMessage(role="user", content="Hi")]):
            events.append(event)

        assert [event.type for event in events] == ["content", "usage"]
        assert events[1].usage is not None
        assert events[1].usage.cache_read_prompt_tokens == 3
        assert events[1].usage.cache_write_prompt_tokens == 0


# ── stream_with_thinking ─────────────────────────────────────────────


class TestStreamWithThinking:
    @pytest.mark.asyncio
    @patch("app.services.llm.openai_adapter.httpx.AsyncClient")
    async def test_reasoning_content_yields_thinking(self, MockAsyncClient):
        """Verify delta.reasoning_content yields ('thinking', ...)."""
        adapter = OpenAIAdapter(api_key="test-key", model="o1")
        sse_lines = [
            'data: {"choices": [{"delta": {"reasoning_content": "Reasoning step 1"}}]}',
            'data: {"choices": [{"delta": {"content": "Final answer"}}]}',
            'data: [DONE]',
        ]

        async def _aiter_lines():
            for line in sse_lines:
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

        messages = [LLMMessage(role="user", content="Think hard")]
        chunks = []
        async for event in adapter.stream_with_thinking(messages, thinking=True):
            chunks.append((event.type, event.text))

        assert chunks == [
            ("thinking", "Reasoning step 1"),
            ("content", "Final answer"),
        ]


class TestNormalizeUsage:
    def test_reads_cache_read_prompt_tokens(self):
        adapter = OpenAIAdapter(api_key="test-key", model="gpt-4o")

        usage = adapter.normalize_usage({
            "prompt_tokens": 100,
            "completion_tokens": 20,
            "total_tokens": 120,
            "prompt_tokens_details": {"cached_tokens": 40},
        })

        assert usage.prompt_tokens == 100
        assert usage.cache_write_prompt_tokens == 0
        assert usage.cache_read_prompt_tokens == 40
        assert usage.completion_tokens == 20
