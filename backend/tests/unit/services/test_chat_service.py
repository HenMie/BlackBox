"""Unit tests for app.services.chat -- deactivate_siblings, load_conversation_messages, build_llm_messages."""

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.services.chat import (
    deactivate_siblings,
    load_conversation_messages,
    build_llm_messages,
    _sse_event,
)
from app.services.llm.base import LLMMessage

from tests.conftest import USER_ID, CONV_ID, MSG_ID, make_message


# ---------------------------------------------------------------------------
# deactivate_siblings
# ---------------------------------------------------------------------------

class TestDeactivateSiblings:
    @pytest.mark.asyncio
    async def test_deactivates_other_siblings(self, mock_db):
        """All active siblings except keep_active_id should be set to is_active=False."""
        sibling1 = MagicMock()
        sibling1.is_active = True
        sibling2 = MagicMock()
        sibling2.is_active = True

        scalars_mock = MagicMock()
        scalars_mock.all.return_value = [sibling1, sibling2]
        mock_db.execute = AsyncMock(return_value=MagicMock(
            scalars=MagicMock(return_value=scalars_mock),
        ))

        keep_id = uuid.uuid4()
        parent_id = uuid.uuid4()
        await deactivate_siblings(mock_db, parent_id, CONV_ID, keep_id)

        assert sibling1.is_active is False
        assert sibling2.is_active is False

    @pytest.mark.asyncio
    async def test_no_siblings_does_nothing(self, mock_db):
        scalars_mock = MagicMock()
        scalars_mock.all.return_value = []
        mock_db.execute = AsyncMock(return_value=MagicMock(
            scalars=MagicMock(return_value=scalars_mock),
        ))

        await deactivate_siblings(mock_db, uuid.uuid4(), CONV_ID, uuid.uuid4())
        # No errors, nothing to deactivate

    @pytest.mark.asyncio
    async def test_none_parent_id(self, mock_db):
        """Root-level messages have parent_id=None; should still work."""
        scalars_mock = MagicMock()
        scalars_mock.all.return_value = []
        mock_db.execute = AsyncMock(return_value=MagicMock(
            scalars=MagicMock(return_value=scalars_mock),
        ))

        await deactivate_siblings(mock_db, None, CONV_ID, uuid.uuid4())
        mock_db.execute.assert_awaited_once()


# ---------------------------------------------------------------------------
# load_conversation_messages
# ---------------------------------------------------------------------------

class TestLoadConversationMessages:
    @pytest.mark.asyncio
    async def test_returns_active_messages(self, mock_db):
        msg1 = make_message(content="Hello")
        msg2 = make_message(id=uuid.uuid4(), content="World")

        scalars_mock = MagicMock()
        scalars_mock.all.return_value = [msg1, msg2]
        mock_db.execute = AsyncMock(return_value=MagicMock(
            scalars=MagicMock(return_value=scalars_mock),
        ))

        result = await load_conversation_messages(mock_db, CONV_ID)

        assert len(result) == 2
        assert result[0].content == "Hello"
        assert result[1].content == "World"

    @pytest.mark.asyncio
    async def test_empty_conversation(self, mock_db):
        scalars_mock = MagicMock()
        scalars_mock.all.return_value = []
        mock_db.execute = AsyncMock(return_value=MagicMock(
            scalars=MagicMock(return_value=scalars_mock),
        ))

        result = await load_conversation_messages(mock_db, CONV_ID)
        assert result == []


# ---------------------------------------------------------------------------
# build_llm_messages
# ---------------------------------------------------------------------------

class TestBuildLlmMessages:
    def test_basic_messages(self):
        msgs = [
            make_message(role="user", content="Hi"),
            make_message(id=uuid.uuid4(), role="assistant", content="Hello!"),
        ]

        llm_msgs = build_llm_messages(msgs)

        assert len(llm_msgs) == 2
        assert llm_msgs[0].role == "user"
        assert llm_msgs[0].content == "Hi"
        assert llm_msgs[1].role == "assistant"
        assert llm_msgs[1].content == "Hello!"

    def test_with_system_prompt(self):
        msgs = [make_message(role="user", content="Hi")]

        llm_msgs = build_llm_messages(msgs, system_prompt="You are helpful.")

        assert len(llm_msgs) == 2
        assert llm_msgs[0].role == "system"
        assert llm_msgs[0].content == "You are helpful."
        assert llm_msgs[1].role == "user"

    def test_no_system_prompt(self):
        msgs = [make_message(role="user", content="Hi")]

        llm_msgs = build_llm_messages(msgs, system_prompt=None)

        assert len(llm_msgs) == 1
        assert llm_msgs[0].role == "user"

    def test_empty_content_skipped(self):
        msgs = [
            make_message(role="user", content=""),
            make_message(id=uuid.uuid4(), role="assistant", content="Reply"),
        ]

        llm_msgs = build_llm_messages(msgs)

        # Empty content message should be skipped
        assert len(llm_msgs) == 1
        assert llm_msgs[0].content == "Reply"

    def test_none_content_skipped(self):
        msgs = [make_message(role="user", content=None)]

        llm_msgs = build_llm_messages(msgs)
        assert len(llm_msgs) == 0

    def test_sticker_metadata_injected(self):
        """Messages with sticker_label metadata should have context injected."""
        msg = make_message(
            role="user",
            content="",
            metadata_={"sticker_label": "Happy", "sticker_emotions": "joy"},
        )

        llm_msgs = build_llm_messages([msg])

        assert len(llm_msgs) == 1
        assert "Happy" in llm_msgs[0].content
        assert "joy" in llm_msgs[0].content
        assert llm_msgs[0].content.startswith("[User sent sticker:")

    def test_sticker_metadata_with_existing_content(self):
        """Sticker context should be prepended to existing content."""
        msg = make_message(
            role="user",
            content="Some text",
            metadata_={"sticker_label": "Wink"},
        )

        llm_msgs = build_llm_messages([msg])

        assert len(llm_msgs) == 1
        assert "[User sent sticker: Wink]" in llm_msgs[0].content
        assert "Some text" in llm_msgs[0].content
        # Context should come before content
        idx_sticker = llm_msgs[0].content.index("[User sent sticker:")
        idx_text = llm_msgs[0].content.index("Some text")
        assert idx_sticker < idx_text

    def test_no_metadata_no_injection(self):
        msg = make_message(role="user", content="Plain text", metadata_=None)

        llm_msgs = build_llm_messages([msg])

        assert llm_msgs[0].content == "Plain text"

    def test_empty_messages_list(self):
        llm_msgs = build_llm_messages([])
        assert llm_msgs == []

    def test_empty_messages_with_system_prompt(self):
        llm_msgs = build_llm_messages([], system_prompt="System")
        assert len(llm_msgs) == 1
        assert llm_msgs[0].role == "system"


# ---------------------------------------------------------------------------
# _sse_event formatting
# ---------------------------------------------------------------------------

class TestSseEvent:
    def test_basic_event(self):
        result = _sse_event("content_chunk", {"content": "hello"})
        assert "event: content_chunk" in result
        assert '"content": "hello"' in result or '"content":"hello"' in result

    def test_with_event_id(self):
        result = _sse_event("done", {"ok": True}, event_id="42")
        assert "id: 42" in result

    def test_without_event_id(self):
        result = _sse_event("done", {"ok": True})
        assert "id:" not in result

    def test_ends_with_double_newline(self):
        result = _sse_event("done", {})
        assert result.endswith("\n\n")
