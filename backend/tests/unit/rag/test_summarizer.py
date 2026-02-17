"""Tests for app.services.rag.summarizer – chat summary generation."""

import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.rag.summarizer import generate_summary_if_due, SUMMARY_INTERVAL_TURNS
from tests.conftest import USER_ID, CHAR_ID

CONV_ID = uuid.UUID("00000000-0000-0000-0000-000000000003")


# ── generate_summary_if_due ─────────────────────────────────────────────


class TestGenerateSummaryIfDue:
    @pytest.mark.asyncio
    async def test_returns_none_when_not_due(self):
        """When unsummarized turns < SUMMARY_INTERVAL_TURNS, return None."""
        db = AsyncMock()
        call_count = 0

        async def _execute(stmt):
            nonlocal call_count
            call_count += 1
            result = MagicMock()
            if call_count == 1:
                # last summary query – no existing summary
                result.scalar_one_or_none.return_value = None
            elif call_count == 2:
                # message count query – 10 messages = 5 turns, unsummarized=5 < 10
                result.scalar.return_value = 10
            return result

        db.execute = AsyncMock(side_effect=_execute)

        result = await generate_summary_if_due(db, USER_ID, CHAR_ID, CONV_ID, ["msg1"])
        assert result is None

    @pytest.mark.asyncio
    async def test_generates_summary_when_due(self):
        """When unsummarized turns >= SUMMARY_INTERVAL_TURNS, generate and store summary."""
        db = AsyncMock()
        call_count = 0

        async def _execute(stmt):
            nonlocal call_count
            call_count += 1
            result = MagicMock()
            if call_count == 1:
                # last summary query – no existing summary
                result.scalar_one_or_none.return_value = None
            elif call_count == 2:
                # message count query – 24 messages = 12 turns, unsummarized=12 >= 10
                result.scalar.return_value = 24
            elif call_count == 3:
                # message loading query
                msg1 = MagicMock()
                msg1.id = uuid.uuid4()
                msg1.role = "user"
                msg1.content = "hello"
                msg2 = MagicMock()
                msg2.id = uuid.uuid4()
                msg2.role = "assistant"
                msg2.content = "hi there"
                scalars = MagicMock()
                scalars.all.return_value = [msg1, msg2]
                result.scalars.return_value = scalars
            return result

        db.execute = AsyncMock(side_effect=_execute)
        db.add = MagicMock()
        db.commit = AsyncMock()

        with patch(
            "app.services.rag.summarizer._generate_summary_text",
            new_callable=AsyncMock,
        ) as mock_gen:
            mock_gen.return_value = "Summary text here"
            result = await generate_summary_if_due(
                db, USER_ID, CHAR_ID, CONV_ID, ["msg1"]
            )

        assert result is not None
        assert result["turn_start"] == 1
        assert result["turn_end"] == 12
        assert result["summary_length"] == len("Summary text here")
        assert result["conversation_id"] == str(CONV_ID)
        db.add.assert_called_once()
        db.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_respects_last_summary_turn(self):
        """When an existing summary ends at turn 5, unsummarized = current_turn - 5."""
        db = AsyncMock()
        call_count = 0

        async def _execute(stmt):
            nonlocal call_count
            call_count += 1
            result = MagicMock()
            if call_count == 1:
                # last summary query – existing summary with turn_end=5
                existing_summary = MagicMock()
                existing_summary.turn_end = 5
                result.scalar_one_or_none.return_value = existing_summary
            elif call_count == 2:
                # message count query – 40 messages = 20 turns, unsummarized=15 >= 10
                result.scalar.return_value = 40
            elif call_count == 3:
                # message loading query
                msg1 = MagicMock()
                msg1.id = uuid.uuid4()
                msg1.role = "user"
                msg1.content = "some message"
                msg2 = MagicMock()
                msg2.id = uuid.uuid4()
                msg2.role = "assistant"
                msg2.content = "some reply"
                scalars = MagicMock()
                scalars.all.return_value = [msg1, msg2]
                result.scalars.return_value = scalars
            return result

        db.execute = AsyncMock(side_effect=_execute)
        db.add = MagicMock()
        db.commit = AsyncMock()

        with patch(
            "app.services.rag.summarizer._generate_summary_text",
            new_callable=AsyncMock,
        ) as mock_gen:
            mock_gen.return_value = "Continuation summary"
            result = await generate_summary_if_due(
                db, USER_ID, CHAR_ID, CONV_ID, ["msg1"]
            )

        assert result is not None
        assert result["turn_start"] == 6
        assert result["turn_end"] == 20
        db.add.assert_called_once()

    @pytest.mark.asyncio
    async def test_returns_none_when_no_messages_loaded(self):
        """When due condition met but message query returns empty list, return None."""
        db = AsyncMock()
        call_count = 0

        async def _execute(stmt):
            nonlocal call_count
            call_count += 1
            result = MagicMock()
            if call_count == 1:
                # last summary query – no existing summary
                result.scalar_one_or_none.return_value = None
            elif call_count == 2:
                # message count query – 24 messages = 12 turns, due
                result.scalar.return_value = 24
            elif call_count == 3:
                # message loading query – empty
                scalars = MagicMock()
                scalars.all.return_value = []
                result.scalars.return_value = scalars
            return result

        db.execute = AsyncMock(side_effect=_execute)

        result = await generate_summary_if_due(db, USER_ID, CHAR_ID, CONV_ID, ["msg1"])
        assert result is None

    @pytest.mark.asyncio
    async def test_returns_none_on_llm_failure(self):
        """When _generate_summary_text raises, return None gracefully."""
        db = AsyncMock()
        call_count = 0

        async def _execute(stmt):
            nonlocal call_count
            call_count += 1
            result = MagicMock()
            if call_count == 1:
                # last summary query – no existing summary
                result.scalar_one_or_none.return_value = None
            elif call_count == 2:
                # message count query – due
                result.scalar.return_value = 24
            elif call_count == 3:
                # message loading query
                msg1 = MagicMock()
                msg1.id = uuid.uuid4()
                msg1.role = "user"
                msg1.content = "hello"
                msg2 = MagicMock()
                msg2.id = uuid.uuid4()
                msg2.role = "assistant"
                msg2.content = "hi"
                scalars = MagicMock()
                scalars.all.return_value = [msg1, msg2]
                result.scalars.return_value = scalars
            return result

        db.execute = AsyncMock(side_effect=_execute)

        with patch(
            "app.services.rag.summarizer._generate_summary_text",
            new_callable=AsyncMock,
        ) as mock_gen:
            mock_gen.side_effect = Exception("LLM unavailable")
            result = await generate_summary_if_due(
                db, USER_ID, CHAR_ID, CONV_ID, ["msg1"]
            )

        assert result is None
