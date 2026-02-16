"""Unit tests for app.services.memory_rebuild."""

import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.memory_rebuild import (
    get_rebuild_estimate,
    _load_all_messages,
    _check_cancelled,
    _update_progress,
    rebuild_vectors,
)
from tests.conftest import USER_ID, CHAR_ID


# ---------------------------------------------------------------------------
# get_rebuild_estimate
# ---------------------------------------------------------------------------


class TestGetRebuildEstimate:
    @pytest.mark.asyncio
    async def test_returns_counts(self, mock_db):
        """Returns correct conversation and message counts."""
        conv_result = MagicMock()
        conv_result.scalar.return_value = 3

        msg_result = MagicMock()
        msg_result.scalar.return_value = 42

        mock_db.execute = AsyncMock(side_effect=[conv_result, msg_result])

        result = await get_rebuild_estimate(mock_db, USER_ID, CHAR_ID)

        assert result["conversation_count"] == 3
        assert result["message_count"] == 42
        assert mock_db.execute.await_count == 2


# ---------------------------------------------------------------------------
# _load_all_messages
# ---------------------------------------------------------------------------


class TestLoadAllMessages:
    @pytest.mark.asyncio
    async def test_empty_when_no_conversations(self, mock_db):
        """Returns empty list when no messages found."""
        scalars = MagicMock()
        scalars.all.return_value = []
        result_mock = MagicMock()
        result_mock.scalars.return_value = scalars
        mock_db.execute = AsyncMock(return_value=result_mock)

        result = await _load_all_messages(mock_db, USER_ID, CHAR_ID)

        assert result == []

    @pytest.mark.asyncio
    async def test_groups_by_conversation(self, mock_db):
        """Groups messages by conversation_id preserving order."""
        conv_a = uuid.uuid4()
        conv_b = uuid.uuid4()

        msg1 = MagicMock()
        msg1.conversation_id = conv_a
        msg2 = MagicMock()
        msg2.conversation_id = conv_a
        msg3 = MagicMock()
        msg3.conversation_id = conv_b

        scalars = MagicMock()
        scalars.all.return_value = [msg1, msg2, msg3]
        result_mock = MagicMock()
        result_mock.scalars.return_value = scalars
        mock_db.execute = AsyncMock(return_value=result_mock)

        result = await _load_all_messages(mock_db, USER_ID, CHAR_ID)

        assert len(result) == 2
        assert result[0] == (conv_a, [msg1, msg2])
        assert result[1] == (conv_b, [msg3])


# ---------------------------------------------------------------------------
# _check_cancelled
# ---------------------------------------------------------------------------


class TestCheckCancelled:
    @pytest.mark.asyncio
    async def test_returns_true_when_cancelled(self, mock_db):
        """Returns True when job status is 'cancelled'."""
        result_mock = MagicMock()
        result_mock.scalar_one_or_none.return_value = "cancelled"
        mock_db.execute = AsyncMock(return_value=result_mock)

        job_id = uuid.uuid4()
        result = await _check_cancelled(mock_db, job_id)

        assert result is True

    @pytest.mark.asyncio
    async def test_returns_false_when_running(self, mock_db):
        """Returns False when job status is 'running'."""
        result_mock = MagicMock()
        result_mock.scalar_one_or_none.return_value = "running"
        mock_db.execute = AsyncMock(return_value=result_mock)

        job_id = uuid.uuid4()
        result = await _check_cancelled(mock_db, job_id)

        assert result is False


# ---------------------------------------------------------------------------
# _update_progress
# ---------------------------------------------------------------------------


class TestUpdateProgress:
    @pytest.mark.asyncio
    async def test_updates_job_result(self, mock_db):
        """Updates AsyncJob.result with progress data."""
        job = MagicMock()
        job.result = None

        result_mock = MagicMock()
        result_mock.scalar_one_or_none.return_value = job
        mock_db.execute = AsyncMock(return_value=result_mock)

        job_id = uuid.uuid4()
        await _update_progress(mock_db, job_id, "vectorizing", 5, 10)

        assert job.result == {"stage": "vectorizing", "processed": 5, "total": 10}
        mock_db.commit.assert_awaited()


# ---------------------------------------------------------------------------
# rebuild_vectors
# ---------------------------------------------------------------------------


class TestRebuildVectors:
    @pytest.mark.asyncio
    async def test_no_messages_returns_early(self, mock_db):
        """Returns early with zero counts when no messages found."""
        with (
            patch(
                "app.services.memory_rebuild.clear_character_vectors",
                new_callable=AsyncMock,
            ) as mock_clear,
            patch(
                "app.services.memory_rebuild._load_all_messages",
                new_callable=AsyncMock,
            ) as mock_load,
        ):
            mock_clear.return_value = 5
            mock_load.return_value = []

            job_id = uuid.uuid4()
            result = await rebuild_vectors(mock_db, USER_ID, CHAR_ID, job_id)

        assert result["vectors_deleted"] == 5
        assert result["conversations_processed"] == 0
        assert result["chunks_stored"] == 0

    @pytest.mark.asyncio
    async def test_cancelled_stops_early(self, mock_db):
        """Detects cancellation and stops processing before first conversation."""
        conv_id = uuid.uuid4()
        msg = MagicMock()

        with (
            patch(
                "app.services.memory_rebuild.clear_character_vectors",
                new_callable=AsyncMock,
            ) as mock_clear,
            patch(
                "app.services.memory_rebuild._load_all_messages",
                new_callable=AsyncMock,
            ) as mock_load,
            patch(
                "app.services.memory_rebuild._check_cancelled",
                new_callable=AsyncMock,
            ) as mock_cancel,
        ):
            mock_clear.return_value = 2
            mock_load.return_value = [(conv_id, [msg])]
            mock_cancel.return_value = True

            job_id = uuid.uuid4()
            result = await rebuild_vectors(mock_db, USER_ID, CHAR_ID, job_id)

        assert result["cancelled"] is True
        assert result["conversations_processed"] == 0
        assert result["chunks_stored"] == 0


# ---------------------------------------------------------------------------
# rebuild_vectors (partial / start_from)
# ---------------------------------------------------------------------------


class TestRebuildVectorsPartial:
    @pytest.mark.asyncio
    async def test_partial_skips_clear(self, mock_db):
        """When start_from > 0, does not clear existing vectors."""
        from datetime import datetime, timezone

        conv_id = uuid.uuid4()
        # Create 5 mock messages with timestamps
        messages = []
        for i in range(5):
            msg = MagicMock()
            msg.conversation_id = conv_id
            msg.created_at = datetime(2026, 1, 1, 0, i, tzinfo=timezone.utc)
            messages.append(msg)

        with (
            patch(
                "app.services.memory_rebuild.clear_character_vectors",
                new_callable=AsyncMock,
            ) as mock_clear,
            patch(
                "app.services.memory_rebuild._load_all_messages",
                new_callable=AsyncMock,
            ) as mock_load,
            patch(
                "app.services.memory_rebuild._check_cancelled",
                new_callable=AsyncMock,
            ) as mock_cancel,
            patch(
                "app.services.memory_rebuild.chunk_by_turns",
            ) as mock_chunk,
            patch(
                "app.services.memory_rebuild._update_progress",
                new_callable=AsyncMock,
            ),
            patch(
                "app.services.memory_rebuild.run_compression",
                new_callable=AsyncMock,
            ) as mock_compress,
        ):
            mock_load.return_value = [(conv_id, messages)]
            mock_cancel.return_value = False
            mock_chunk.return_value = []  # No chunks to simplify test
            mock_compress.return_value = {}

            job_id = uuid.uuid4()
            result = await rebuild_vectors(mock_db, USER_ID, CHAR_ID, job_id, start_from=3)

        # clear_character_vectors should NOT be called in partial mode
        mock_clear.assert_not_awaited()
        assert result["vectors_deleted"] == 0
        # Only 2 messages after offset 3 (indices 3,4 from 5 messages)
        assert result["conversations_processed"] == 1

    @pytest.mark.asyncio
    async def test_partial_empty_after_offset(self, mock_db):
        """When start_from exceeds message count, returns early."""
        from datetime import datetime, timezone

        conv_id = uuid.uuid4()
        msg = MagicMock()
        msg.conversation_id = conv_id
        msg.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)

        with (
            patch(
                "app.services.memory_rebuild.clear_character_vectors",
                new_callable=AsyncMock,
            ) as mock_clear,
            patch(
                "app.services.memory_rebuild._load_all_messages",
                new_callable=AsyncMock,
            ) as mock_load,
        ):
            mock_load.return_value = [(conv_id, [msg])]

            job_id = uuid.uuid4()
            result = await rebuild_vectors(mock_db, USER_ID, CHAR_ID, job_id, start_from=100)

        mock_clear.assert_not_awaited()
        assert result["vectors_deleted"] == 0
        assert result["conversations_processed"] == 0
        assert result["chunks_stored"] == 0
