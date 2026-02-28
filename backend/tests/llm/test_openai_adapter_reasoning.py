"""Additional tests for OpenAIAdapter thinking/reasoning compatibility."""

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.llm.base import LLMMessage
from app.services.llm.openai_adapter import OpenAIAdapter


class TestGenerateReasoningCompat:
    @pytest.mark.asyncio
    @patch("app.services.llm.openai_adapter.httpx.AsyncClient")
    async def test_generate_uses_max_completion_tokens_on_official_openai(self, MockAsyncClient):
        """Official OpenAI endpoint should use max_completion_tokens."""
        mock_resp = MagicMock()
        mock_resp.json.return_value = {
            "choices": [{"message": {"content": "ok"}, "finish_reason": "stop"}],
            "usage": {},
        }
        mock_resp.raise_for_status = MagicMock()

        mock_client = AsyncMock()
        mock_client.post = AsyncMock(return_value=mock_resp)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        MockAsyncClient.return_value = mock_client

        adapter = OpenAIAdapter(api_key="sk-test", model="gpt-5.1")
        msgs = [LLMMessage(role="user", content="Ping")]
        await adapter.generate(msgs, max_tokens=321)

        call_args = mock_client.post.call_args
        payload = call_args[1].get("json") or call_args.kwargs.get("json", {})
        assert payload.get("max_completion_tokens") == 321
        assert "max_tokens" not in payload

    @pytest.mark.asyncio
    @patch("app.services.llm.openai_adapter.httpx.AsyncClient")
    async def test_generate_handles_array_content(self, MockAsyncClient):
        """Array-style message content should be merged into text output."""
        mock_resp = MagicMock()
        mock_resp.json.return_value = {
            "choices": [{
                "message": {"content": [
                    {"type": "reasoning", "text": "internal"},
                    {"type": "text", "text": "Hello"},
                    {"type": "output_text", "content": " world"},
                ]},
                "finish_reason": "stop",
            }],
            "usage": {},
        }
        mock_resp.raise_for_status = MagicMock()

        mock_client = AsyncMock()
        mock_client.post = AsyncMock(return_value=mock_resp)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        MockAsyncClient.return_value = mock_client

        adapter = OpenAIAdapter(api_key="sk-test", model="gpt-4o")
        msgs = [LLMMessage(role="user", content="Hi")]
        result = await adapter.generate(msgs)
        assert result.content == "Hello world"


class TestStreamReasoningCompat:
    @pytest.mark.asyncio
    @patch("app.services.llm.openai_adapter.httpx.AsyncClient")
    async def test_structured_reasoning_and_content_parts(self, MockAsyncClient):
        """Supports structured reasoning/content chunks from newer models."""
        adapter = OpenAIAdapter(api_key="test-key", model="gpt-5.1")
        sse_lines = [
            "data: "
            + json.dumps({
                "choices": [{
                    "delta": {
                        "reasoning": {"summary": [{"text": "step A"}]},
                        "content": [
                            {"type": "reasoning", "text": "step B"},
                            {"type": "text", "text": "Answer"},
                        ],
                    }
                }]
            }),
            'data: {"choices": [{"delta": {"content": " done"}}]}',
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

        messages = [LLMMessage(role="user", content="Think")]
        chunks = []
        async for chunk_type, text in adapter.stream_with_thinking(messages, thinking=True):
            chunks.append((chunk_type, text))

        assert chunks == [
            ("thinking", "step A"),
            ("thinking", "step B"),
            ("content", "Answer"),
            ("content", " done"),
        ]

    @pytest.mark.asyncio
    @patch("app.services.llm.openai_adapter.httpx.AsyncClient")
    async def test_thinking_defaults_reasoning_effort_for_gpt51(self, MockAsyncClient):
        """When thinking=True and effort omitted, gpt-5.1 defaults to medium."""
        adapter = OpenAIAdapter(api_key="test-key", model="gpt-5.1")

        async def _aiter_lines():
            return
            yield  # make it async generator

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
        payload = call_args[1].get("json") or call_args.kwargs.get("json", {})
        assert payload.get("reasoning_effort") == "medium"

    @pytest.mark.asyncio
    @patch("app.services.llm.openai_adapter.httpx.AsyncClient")
    async def test_thinking_defaults_reasoning_effort_for_gpt52(self, MockAsyncClient):
        """gpt-5.2 should default to medium effort when thinking=True."""
        adapter = OpenAIAdapter(api_key="test-key", model="gpt-5.2")

        async def _aiter_lines():
            return
            yield  # make it async generator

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
        payload = call_args[1].get("json") or call_args.kwargs.get("json", {})
        assert payload.get("reasoning_effort") == "medium"

    @pytest.mark.asyncio
    @patch("app.services.llm.openai_adapter.httpx.AsyncClient")
    async def test_thinking_defaults_reasoning_effort_for_gpt5pro(self, MockAsyncClient):
        """gpt-5-pro should default to high effort when thinking=True."""
        adapter = OpenAIAdapter(api_key="test-key", model="gpt-5-pro")

        async def _aiter_lines():
            return
            yield  # make it async generator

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
        payload = call_args[1].get("json") or call_args.kwargs.get("json", {})
        assert payload.get("reasoning_effort") == "high"
