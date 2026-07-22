"""Unit tests for app.services.memory_rebuild."""

import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from sqlalchemy.dialects import postgresql

from app.constants import JobStatus
from app.services.message_branch import effective_active_character_message_ids_query
from app.services.memory_rebuild import (
    _begin_rebuild_job,
    _complete_rebuild_job,
    _rebuild_result_status,
    get_rebuild_estimate,
    _build_table_fill_batches,
    _plan_table_fill_batches,
    _table_fill_batch_source_message_ids,
    _load_all_messages,
    _check_cancelled,
    _update_progress,
    rebuild_vectors,
    rebuild_table_fill,
    memory_rebuild_task,
)
from tests.conftest import USER_ID, CHAR_ID


# ---------------------------------------------------------------------------
# get_rebuild_estimate
# ---------------------------------------------------------------------------


def test_rebuild_result_status_exposes_partial_failures():
    assert _rebuild_result_status() == "ok"
    assert _rebuild_result_status(failed_count=1) == "partial_error"
    assert (
        _rebuild_result_status(compression={"error": "provider unavailable"})
        == "partial_error"
    )
    assert _rebuild_result_status(compression={"error": ""}) == "partial_error"


def test_effective_active_character_message_ids_query_scopes_recursive_chain():
    query = effective_active_character_message_ids_query(USER_ID, CHAR_ID)
    sql = str(
        query.select().compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )

    assert "WITH RECURSIVE effective_active_messages" in sql
    assert f"conversations.user_id = '{USER_ID}'" in sql
    assert f"conversations.character_id = '{CHAR_ID}'" in sql
    assert "conversations.status = 'active'" in sql
    assert "messages.parent_id IS NULL" in sql
    assert "messages.is_active = true" in sql
    assert "messages.is_deleted = false" in sql
    assert "messages_1.parent_id = effective_active_messages.id" in sql
    assert (
        "messages_1.conversation_id = effective_active_messages.conversation_id"
        in sql
    )
    assert "messages_1.is_active = true" in sql
    assert "messages_1.is_deleted = false" in sql


class TestGetRebuildEstimate:
    @pytest.mark.asyncio
    async def test_returns_counts(self, mock_db):
        """Returns correct conversation and message counts."""
        conv_result = MagicMock()
        conv_result.scalar.return_value = 3

        msg_result = MagicMock()
        msg_result.scalar.return_value = 42

        config_result = MagicMock()
        config_result.scalar_one_or_none.return_value = None

        mock_db.execute = AsyncMock(side_effect=[conv_result, msg_result, config_result])

        result = await get_rebuild_estimate(mock_db, USER_ID, CHAR_ID)

        assert result["conversation_count"] == 3
        assert result["message_count"] == 42
        assert result["context_depth"] == 3
        assert result["update_frequency"] == 1
        assert result["table_fill_batches"] == 21
        assert mock_db.execute.await_count == 3
        message_count_query = mock_db.execute.await_args_list[1].args[0]
        message_count_sql = str(
            message_count_query.compile(dialect=postgresql.dialect())
        )
        assert "count(effective_active_messages.id)" in message_count_sql


class TestMemoryRebuildTaskMissingJob:
    @pytest.mark.asyncio
    async def test_vectors_worker_disabled_skips_without_database(self):
        mock_async_session = MagicMock(
            side_effect=AssertionError("async_session should not run")
        )
        mock_rebuild_vectors = AsyncMock(
            side_effect=AssertionError("rebuild_vectors should not run")
        )

        with (
            patch(
                "app.services.memory_rebuild.get_settings",
                return_value=MagicMock(
                    PYTHON_MEMORY_REBUILD_VECTORS_WORKER_ENABLED=False,
                    PYTHON_MEMORY_REBUILD_WORKER_ENABLED=True,
                ),
            ),
            patch("app.services.memory_rebuild.async_session", mock_async_session),
            patch("app.services.memory_rebuild.rebuild_vectors", mock_rebuild_vectors),
        ):
            result = await memory_rebuild_task(
                str(USER_ID),
                str(CHAR_ID),
                str(uuid.uuid4()),
                "vectors",
            )

        assert result == {
            "status": "skipped",
            "reason": "python_memory_rebuild_vectors_worker_disabled",
        }
        mock_async_session.assert_not_called()
        mock_rebuild_vectors.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_table_fill_worker_disabled_skips_without_database(self):
        mock_async_session = MagicMock(
            side_effect=AssertionError("async_session should not run")
        )
        mock_rebuild_table_fill = AsyncMock(
            side_effect=AssertionError("rebuild_table_fill should not run")
        )

        with (
            patch(
                "app.services.memory_rebuild.get_settings",
                return_value=MagicMock(
                    PYTHON_MEMORY_REBUILD_VECTORS_WORKER_ENABLED=False,
                    PYTHON_MEMORY_REBUILD_WORKER_ENABLED=False,
                ),
            ),
            patch("app.services.memory_rebuild.async_session", mock_async_session),
            patch(
                "app.services.memory_rebuild.rebuild_table_fill",
                mock_rebuild_table_fill,
            ),
        ):
            result = await memory_rebuild_task(
                str(USER_ID),
                str(CHAR_ID),
                str(uuid.uuid4()),
                "table_fill",
            )

        assert result == {
            "status": "skipped",
            "reason": "python_memory_rebuild_worker_disabled",
        }
        mock_async_session.assert_not_called()
        mock_rebuild_table_fill.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_returns_public_not_found_error_when_job_missing(self):
        mock_session = AsyncMock()
        mock_session.commit = AsyncMock()
        mock_session.rollback = AsyncMock()
        begin_result = MagicMock(rowcount=0)
        state_result = MagicMock()
        state_result.one_or_none.return_value = None
        mock_session.execute = AsyncMock(side_effect=[begin_result, state_result])

        with patch("app.services.memory_rebuild.async_session") as mock_async_session:
            mock_async_session.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_async_session.return_value.__aexit__ = AsyncMock(return_value=False)

            with patch(
                "app.services.memory_rebuild.get_settings",
                return_value=MagicMock(
                    PYTHON_MEMORY_REBUILD_VECTORS_WORKER_ENABLED=True,
                    PYTHON_MEMORY_REBUILD_WORKER_ENABLED=True,
                ),
            ):
                result = await memory_rebuild_task(
                    str(USER_ID),
                    str(CHAR_ID),
                    str(uuid.uuid4()),
                    "vectors",
                )

        assert result == {"status": "error", "error": "Job not found"}
        mock_session.commit.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_final_cancelled_state_wins_over_completed_result(self):
        mock_session = AsyncMock()
        mock_session.commit = AsyncMock()
        mock_session.rollback = AsyncMock()

        begin_result = MagicMock(rowcount=1)
        complete_result = MagicMock(rowcount=0)
        cancelled_row = MagicMock()
        cancelled_row.status = JobStatus.CANCELLED
        cancelled_row.payload = {}
        state_result = MagicMock()
        state_result.one_or_none.return_value = cancelled_row
        persist_result = MagicMock(rowcount=1)
        mock_session.execute = AsyncMock(
            side_effect=[
                begin_result,
                complete_result,
                state_result,
                persist_result,
            ]
        )

        with (
            patch("app.services.memory_rebuild.async_session") as mock_async_session,
            patch(
                "app.services.memory_rebuild.get_settings",
                return_value=MagicMock(
                    PYTHON_MEMORY_REBUILD_VECTORS_WORKER_ENABLED=True,
                    PYTHON_MEMORY_REBUILD_WORKER_ENABLED=True,
                ),
            ),
            patch(
                "app.services.memory_rebuild.rebuild_vectors",
                new_callable=AsyncMock,
                return_value={"status": "ok", "vector_count": 2},
            ),
        ):
            mock_async_session.return_value.__aenter__ = AsyncMock(
                return_value=mock_session
            )
            mock_async_session.return_value.__aexit__ = AsyncMock(return_value=False)

            result = await memory_rebuild_task(
                str(USER_ID),
                str(CHAR_ID),
                str(uuid.uuid4()),
                "vectors",
            )

        assert result == {
            "status": "cancelled",
            "vector_count": 2,
            "cancelled": True,
            "discarded": False,
        }


class TestBuildTableFillBatches:
    def test_includes_warmup_prefix_batches(self):
        """Warm-up batches should include (0,2) and (0,4) before full window fills."""
        batches = _build_table_fill_batches(total_messages=16, window=6, step=2)

        assert batches == [
            (0, 2),
            (0, 4),
            (0, 6),
            (2, 8),
            (4, 10),
            (6, 12),
            (8, 14),
            (10, 16),
        ]

    def test_ignores_tail_below_trigger_threshold(self):
        """If remaining tail is smaller than step, no extra trigger should be added."""
        batches = _build_table_fill_batches(total_messages=15, window=6, step=2)

        assert batches[-1] == (8, 14)
        assert len(batches) == 7

    @pytest.mark.asyncio
    async def test_candidate_write_batch_plan_uses_rust_when_payload_matches_python(self):
        with (
            patch("app.services.memory_rebuild.rust_candidate_write_enabled", return_value=True),
            patch(
                "app.services.memory_rebuild.plan_candidate_memory_table_fill_batches",
                new_callable=AsyncMock,
            ) as mock_plan,
        ):
            mock_plan.return_value = {
                "batches": [
                    {"start": 0, "end": 2},
                    {"start": 0, "end": 4},
                    {"start": 0, "end": 6},
                    {"start": 2, "end": 8},
                ],
                "total_batches": 4,
                "stop_line": "candidate planning only",
            }

            batches = await _plan_table_fill_batches(8, 6, 2)

        assert batches == [(0, 2), (0, 4), (0, 6), (2, 8)]
        mock_plan.assert_awaited_once_with(total_messages=8, window=6, step=2)

    @pytest.mark.asyncio
    async def test_candidate_write_batch_plan_falls_back_on_malformed_payload(self):
        with (
            patch("app.services.memory_rebuild.rust_candidate_write_enabled", return_value=True),
            patch(
                "app.services.memory_rebuild.plan_candidate_memory_table_fill_batches",
                new_callable=AsyncMock,
            ) as mock_plan,
        ):
            mock_plan.return_value = {
                "batches": [{"start": 99, "end": 100}],
                "total_batches": 1,
            }

            batches = await _plan_table_fill_batches(8, 6, 2)

        assert batches == _build_table_fill_batches(8, 6, 2)


class TestTableFillBatchSourceMessageIds:
    def test_returns_message_ids_for_single_conversation_batch(self):
        conv_id = uuid.uuid4()
        messages = []
        for _ in range(2):
            msg = MagicMock()
            msg.id = uuid.uuid4()
            msg.conversation_id = conv_id
            messages.append(msg)

        assert _table_fill_batch_source_message_ids(messages) == [
            str(messages[0].id),
            str(messages[1].id),
        ]

    def test_withholds_source_ids_for_mixed_conversation_batch(self):
        messages = []
        for _ in range(2):
            msg = MagicMock()
            msg.id = uuid.uuid4()
            msg.conversation_id = uuid.uuid4()
            messages.append(msg)

        assert _table_fill_batch_source_message_ids(messages) == []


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
        query = mock_db.execute.await_args.args[0]
        sql = str(query.compile(dialect=postgresql.dialect()))
        assert "messages.id = effective_active_messages.id" in sql
        assert (
            "messages.conversation_id = effective_active_messages.conversation_id"
            in sql
        )
        assert "ORDER BY conversations.created_at, messages.created_at" in sql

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


class TestRebuildJobTransitions:
    @pytest.mark.asyncio
    async def test_begin_only_claims_pending_job(self, mock_db):
        result_mock = MagicMock(rowcount=1)
        mock_db.execute = AsyncMock(return_value=result_mock)

        assert await _begin_rebuild_job(mock_db, uuid.uuid4()) is True

        query = mock_db.execute.await_args.args[0]
        compiled = query.compile(dialect=postgresql.dialect())
        sql = str(compiled)
        assert "async_jobs.status =" in sql
        assert compiled.params["status_1"] == JobStatus.PENDING
        assert compiled.params["status"] == JobStatus.RUNNING
        mock_db.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_complete_only_transitions_running_job(self, mock_db):
        result_mock = MagicMock(rowcount=0)
        mock_db.execute = AsyncMock(return_value=result_mock)

        assert (
            await _complete_rebuild_job(
                mock_db,
                uuid.uuid4(),
                {"status": "ok"},
            )
            is False
        )

        query = mock_db.execute.await_args.args[0]
        compiled = query.compile(dialect=postgresql.dialect())
        assert compiled.params["status_1"] == JobStatus.RUNNING
        assert compiled.params["status"] == JobStatus.COMPLETED
        mock_db.rollback.assert_awaited_once()
        mock_db.commit.assert_not_awaited()


class TestUpdateProgress:
    @pytest.mark.asyncio
    async def test_updates_job_result(self, mock_db):
        """Updates AsyncJob.result with progress data."""
        result_mock = MagicMock(rowcount=1)
        mock_db.execute = AsyncMock(return_value=result_mock)

        job_id = uuid.uuid4()
        await _update_progress(mock_db, job_id, "vectorizing", 5, 10)

        query = mock_db.execute.await_args.args[0]
        compiled = query.compile(dialect=postgresql.dialect())
        assert "async_jobs.status =" in str(compiled)
        assert compiled.params["status_1"] == JobStatus.RUNNING
        mock_db.commit.assert_awaited_once()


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
        assert result["status"] == "ok"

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
        assert result["status"] == "cancelled"

    @pytest.mark.asyncio
    async def test_embedding_count_mismatch_stops_before_current_conversation_store(self, mock_db):
        conv_id = uuid.uuid4()
        message = MagicMock(conversation_id=conv_id)
        chunks = [
            MagicMock(text="first"),
            MagicMock(text="second"),
        ]

        with (
            patch(
                "app.services.memory_rebuild.clear_character_vectors",
                new_callable=AsyncMock,
                return_value=3,
            ),
            patch(
                "app.services.memory_rebuild._load_all_messages",
                new_callable=AsyncMock,
                return_value=[(conv_id, [message])],
            ),
            patch(
                "app.services.memory_rebuild._load_conversation_profile_map",
                new_callable=AsyncMock,
                return_value={},
            ),
            patch(
                "app.services.memory_rebuild._load_profile_username_map",
                new_callable=AsyncMock,
                return_value={},
            ),
            patch(
                "app.services.memory_rebuild._load_character_name",
                new_callable=AsyncMock,
                return_value="Ava",
            ),
            patch(
                "app.services.memory_rebuild._check_cancelled",
                new_callable=AsyncMock,
                return_value=False,
            ),
            patch(
                "app.services.memory_rebuild.chunk_by_turns",
                return_value=chunks,
            ),
            patch(
                "app.services.memory_rebuild.embed_texts",
                new_callable=AsyncMock,
                return_value=[[0.1]],
            ),
            pytest.raises(
                ValueError,
                match=r"embedding_vector_count_mismatch: expected=2 actual=1",
            ),
        ):
            await rebuild_vectors(mock_db, USER_ID, CHAR_ID, uuid.uuid4())

        mock_db.add.assert_not_called()


# ---------------------------------------------------------------------------
# rebuild_vectors (partial / start_from)
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# rebuild_table_fill (batched)
# ---------------------------------------------------------------------------


class TestBatchedRebuildTableFill:
    """Tests for the batched table-fill rebuild logic."""

    @staticmethod
    def _make_messages(count: int) -> list:
        """Create mock messages with sequential timestamps."""
        from datetime import datetime, timezone

        msgs = []
        for i in range(count):
            msg = MagicMock()
            msg.id = uuid.uuid4()
            msg.role = "user" if i % 2 == 0 else "assistant"
            msg.content = f"message-{i}"
            msg.created_at = datetime(2026, 1, 1, 0, i, tzinfo=timezone.utc)
            msg.conversation_id = uuid.UUID("00000000-0000-0000-0000-000000000003")
            msgs.append(msg)
        return msgs

    @staticmethod
    def _make_config(context_depth: int = 3, update_frequency: int = 1):
        """Create a mock AutoFillConfig."""
        config = MagicMock()
        config.context_depth = context_depth
        config.update_frequency = update_frequency
        config.scheme_id = None
        config.table_scheme_id = None
        return config

    @staticmethod
    def _mock_fill_response(instruction_count: int = 0):
        """Create a mock FillResponse with given instruction count."""
        resp = MagicMock()
        resp.instructions = [MagicMock() for _ in range(instruction_count)]
        return resp

    @staticmethod
    def _mock_apply_result(applied: int = 0, failed: int = 0):
        """Create a mock ApplyResult."""
        result = MagicMock()
        results = []
        for _ in range(applied):
            r = MagicMock()
            r.success = True
            results.append(r)
        for _ in range(failed):
            r = MagicMock()
            r.success = False
            results.append(r)
        result.results = results
        return result

    @pytest.mark.asyncio
    async def test_batch_calculation_rounds_conversion(self, mock_db):
        """Given 16 messages, verify warm-up batches and final count match real trigger cadence."""
        messages = self._make_messages(16)
        config = self._make_config(context_depth=3, update_frequency=1)
        fill_resp = self._mock_fill_response(1)
        apply_res = self._mock_apply_result(applied=1)

        config_result = MagicMock()
        config_result.scalar_one_or_none.return_value = config

        with (
            patch(
                "app.services.memory_rebuild._load_all_messages",
                new_callable=AsyncMock,
            ) as mock_load,
            patch(
                "app.services.memory_rebuild._check_cancelled",
                new_callable=AsyncMock,
            ) as mock_cancel,
            patch(
                "app.services.memory_rebuild._update_progress",
                new_callable=AsyncMock,
            ),
            patch("app.services.memory_rebuild.rust_candidate_write_enabled", return_value=True),
            patch(
                "app.services.memory_rebuild.plan_candidate_memory_table_fill_batches",
                new_callable=AsyncMock,
            ) as mock_plan,
            patch(
                "app.services.memory_rebuild.delete_all_character_memory",
                new_callable=AsyncMock,
            ) as mock_delete,
            patch(
                "app.services.memory_rebuild.run_compression",
                new_callable=AsyncMock,
            ) as mock_compress,
            patch(
                "app.services.table_fill.generate_fill_instructions",
                new_callable=AsyncMock,
            ) as mock_gen,
            patch(
                "app.services.table_fill.apply_fill_instructions",
                new_callable=AsyncMock,
            ) as mock_apply,
        ):
            mock_db.execute = AsyncMock(return_value=config_result)
            conv_id = uuid.UUID("00000000-0000-0000-0000-000000000003")
            mock_load.return_value = [(conv_id, messages)]
            mock_cancel.return_value = False
            mock_gen.return_value = fill_resp
            mock_apply.return_value = apply_res
            mock_delete.return_value = 5
            mock_compress.return_value = {}
            mock_plan.return_value = {
                "batches": [
                    {"start": 0, "end": 2},
                    {"start": 0, "end": 4},
                    {"start": 0, "end": 6},
                    {"start": 2, "end": 8},
                    {"start": 4, "end": 10},
                    {"start": 6, "end": 12},
                    {"start": 8, "end": 14},
                    {"start": 10, "end": 16},
                ],
                "total_batches": 8,
            }

            job_id = uuid.uuid4()
            result = await rebuild_table_fill(mock_db, USER_ID, CHAR_ID, job_id)

        expected_batches = 8
        assert result["batches_total"] == expected_batches
        assert result["batches_processed"] == expected_batches
        assert mock_gen.await_count == expected_batches
        assert mock_apply.await_count == expected_batches

        observed_ranges = []
        for call in mock_gen.await_args_list:
            batch = call.kwargs["messages_override"]
            start_idx = int(batch[0]["content"].split("-")[1])
            end_idx = int(batch[-1]["content"].split("-")[1]) + 1
            observed_ranges.append((start_idx, end_idx))

        assert observed_ranges[:2] == [(0, 2), (0, 4)]
        assert observed_ranges[-1] == (10, 16)
        assert mock_apply.await_args_list[0].kwargs["source_message_ids"] == [
            str(messages[0].id),
            str(messages[1].id),
        ]

    @pytest.mark.asyncio
    async def test_warmup_batches_when_few_messages(self, mock_db):
        """Given 4 messages, warm-up should trigger (0,2) and (0,4)."""
        messages = self._make_messages(4)
        config = self._make_config(context_depth=3, update_frequency=1)
        fill_resp = self._mock_fill_response(0)

        config_result = MagicMock()
        config_result.scalar_one_or_none.return_value = config

        with (
            patch(
                "app.services.memory_rebuild._load_all_messages",
                new_callable=AsyncMock,
            ) as mock_load,
            patch(
                "app.services.memory_rebuild._check_cancelled",
                new_callable=AsyncMock,
            ) as mock_cancel,
            patch(
                "app.services.memory_rebuild._update_progress",
                new_callable=AsyncMock,
            ),
            patch(
                "app.services.memory_rebuild.delete_all_character_memory",
                new_callable=AsyncMock,
            ) as mock_delete,
            patch(
                "app.services.memory_rebuild.run_compression",
                new_callable=AsyncMock,
            ) as mock_compress,
            patch(
                "app.services.table_fill.generate_fill_instructions",
                new_callable=AsyncMock,
            ) as mock_gen,
            patch(
                "app.services.table_fill.apply_fill_instructions",
                new_callable=AsyncMock,
            ),
        ):
            mock_db.execute = AsyncMock(return_value=config_result)
            conv_id = uuid.UUID("00000000-0000-0000-0000-000000000003")
            mock_load.return_value = [(conv_id, messages)]
            mock_cancel.return_value = False
            mock_gen.return_value = fill_resp
            mock_delete.return_value = 0
            mock_compress.return_value = {}

            job_id = uuid.uuid4()
            result = await rebuild_table_fill(mock_db, USER_ID, CHAR_ID, job_id)

        assert result["batches_total"] == 2
        assert result["batches_processed"] == 2
        assert mock_gen.await_count == 2

    @pytest.mark.asyncio
    async def test_source_ids_not_forwarded_when_candidate_write_disabled(self, mock_db):
        """Default Python rebuild should not change source attribution semantics."""
        messages = self._make_messages(2)
        config = self._make_config(context_depth=3, update_frequency=1)
        fill_resp = self._mock_fill_response(1)
        apply_res = self._mock_apply_result(applied=1)

        config_result = MagicMock()
        config_result.scalar_one_or_none.return_value = config

        with (
            patch(
                "app.services.memory_rebuild._load_all_messages",
                new_callable=AsyncMock,
            ) as mock_load,
            patch(
                "app.services.memory_rebuild._check_cancelled",
                new_callable=AsyncMock,
            ) as mock_cancel,
            patch(
                "app.services.memory_rebuild._update_progress",
                new_callable=AsyncMock,
            ),
            patch("app.services.memory_rebuild.rust_candidate_write_enabled", return_value=False),
            patch(
                "app.services.memory_rebuild.delete_all_character_memory",
                new_callable=AsyncMock,
            ) as mock_delete,
            patch(
                "app.services.memory_rebuild.run_compression",
                new_callable=AsyncMock,
            ) as mock_compress,
            patch(
                "app.services.table_fill.generate_fill_instructions",
                new_callable=AsyncMock,
            ) as mock_gen,
            patch(
                "app.services.table_fill.apply_fill_instructions",
                new_callable=AsyncMock,
            ) as mock_apply,
        ):
            mock_db.execute = AsyncMock(return_value=config_result)
            conv_id = uuid.UUID("00000000-0000-0000-0000-000000000003")
            mock_load.return_value = [(conv_id, messages)]
            mock_cancel.return_value = False
            mock_gen.return_value = fill_resp
            mock_apply.return_value = apply_res
            mock_delete.return_value = 0
            mock_compress.return_value = {}

            job_id = uuid.uuid4()
            result = await rebuild_table_fill(mock_db, USER_ID, CHAR_ID, job_id)

        assert result["batches_total"] == 1
        assert mock_apply.await_args.kwargs["source_message_ids"] is None

    @pytest.mark.asyncio
    async def test_zero_messages_early_return(self, mock_db):
        """Given 0 messages, verify function returns early with batches_total=0."""
        config = self._make_config()

        config_result = MagicMock()
        config_result.scalar_one_or_none.return_value = config

        with (
            patch(
                "app.services.memory_rebuild._load_all_messages",
                new_callable=AsyncMock,
            ) as mock_load,
            patch(
                "app.services.memory_rebuild._check_cancelled",
                new_callable=AsyncMock,
            ) as mock_cancel,
            patch(
                "app.services.memory_rebuild._update_progress",
                new_callable=AsyncMock,
            ),
            patch(
                "app.services.memory_rebuild.delete_all_character_memory",
                new_callable=AsyncMock,
            ) as mock_delete,
        ):
            mock_db.execute = AsyncMock(return_value=config_result)
            mock_load.return_value = []
            mock_cancel.return_value = False
            mock_delete.return_value = 0

            job_id = uuid.uuid4()
            result = await rebuild_table_fill(mock_db, USER_ID, CHAR_ID, job_id)

        assert result["batches_total"] == 0
        assert result["batches_processed"] == 0
        assert result["instructions_applied"] == 0

    @pytest.mark.asyncio
    async def test_cancel_between_batches(self, mock_db):
        """Set job status to CANCELLED after 2 batches. Verify loop stops,
        result has cancelled=True, batches_processed=2."""
        messages = self._make_messages(20)
        config = self._make_config(context_depth=3, update_frequency=1)
        fill_resp = self._mock_fill_response(0)

        config_result = MagicMock()
        config_result.scalar_one_or_none.return_value = config

        cancel_call_count = 0

        async def _cancel_after_2(*args, **kwargs):
            nonlocal cancel_call_count
            cancel_call_count += 1
            # Cancel is checked once after clearing + once before each batch
            # Call 1: after clearing (False), Call 2: before batch 0 (False),
            # Call 3: before batch 1 (False), Call 4: before batch 2 (True)
            return cancel_call_count >= 4

        with (
            patch(
                "app.services.memory_rebuild._load_all_messages",
                new_callable=AsyncMock,
            ) as mock_load,
            patch(
                "app.services.memory_rebuild._check_cancelled",
                new_callable=AsyncMock,
                side_effect=_cancel_after_2,
            ),
            patch(
                "app.services.memory_rebuild._update_progress",
                new_callable=AsyncMock,
            ),
            patch(
                "app.services.memory_rebuild.delete_all_character_memory",
                new_callable=AsyncMock,
            ) as mock_delete,
            patch(
                "app.services.table_fill.generate_fill_instructions",
                new_callable=AsyncMock,
            ) as mock_gen,
            patch(
                "app.services.table_fill.apply_fill_instructions",
                new_callable=AsyncMock,
            ),
        ):
            mock_db.execute = AsyncMock(return_value=config_result)
            conv_id = uuid.UUID("00000000-0000-0000-0000-000000000003")
            mock_load.return_value = [(conv_id, messages)]
            mock_gen.return_value = fill_resp
            mock_delete.return_value = 0

            job_id = uuid.uuid4()
            result = await rebuild_table_fill(mock_db, USER_ID, CHAR_ID, job_id)

        assert result["cancelled"] is True
        assert result["batches_processed"] == 2

    @pytest.mark.asyncio
    async def test_discard_cancel(self, mock_db):
        """After cancellation, set cancel_discard=True in job payload.
        Verify delete_all_character_memory is called in memory_rebuild_task."""
        # We need to mock the entire session context manager
        mock_session = AsyncMock()
        mock_session.commit = AsyncMock()
        mock_session.rollback = AsyncMock()

        call_count = 0

        async def _mock_execute(stmt):
            nonlocal call_count
            call_count += 1
            r = MagicMock()
            if call_count == 1:
                r.rowcount = 1
            elif call_count == 2:
                cancelled_row = MagicMock()
                cancelled_row.status = JobStatus.CANCELLED
                cancelled_row.payload = {
                    "cancel_discard": True,
                    "mode": "table_fill",
                }
                r.one_or_none.return_value = cancelled_row
            elif call_count == 3:
                r.rowcount = 1
            else:
                raise AssertionError("unexpected database query")
            return r

        mock_session.execute = AsyncMock(side_effect=_mock_execute)

        # Mock rebuild_table_fill to return cancelled result
        cancelled_result = {"cancelled": True, "batches_total": 5, "batches_processed": 2}

        with (
            patch(
                "app.services.memory_rebuild.async_session",
            ) as mock_async_session,
            patch(
                "app.services.memory_rebuild.rebuild_table_fill",
                new_callable=AsyncMock,
            ) as mock_rebuild,
            patch(
                "app.services.memory_rebuild.delete_all_character_memory",
                new_callable=AsyncMock,
            ) as mock_delete_mem,
            patch(
                "app.services.memory_rebuild.get_settings",
                return_value=MagicMock(
                    PYTHON_MEMORY_REBUILD_VECTORS_WORKER_ENABLED=True,
                    PYTHON_MEMORY_REBUILD_WORKER_ENABLED=True,
                ),
            ),
        ):
            # Setup async context manager
            mock_async_session.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_async_session.return_value.__aexit__ = AsyncMock(return_value=False)

            mock_rebuild.return_value = cancelled_result
            mock_delete_mem.return_value = 10

            result = await memory_rebuild_task(
                str(USER_ID), str(CHAR_ID), str(uuid.uuid4()), "table_fill",
            )

        assert result.get("discarded") is True
        mock_delete_mem.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_start_from_with_batching(self, mock_db):
        """Verify start_from=10 slices messages before batch calculation,
        so batch count is based on remaining messages."""
        messages = self._make_messages(20)
        config = self._make_config(context_depth=3, update_frequency=1)
        fill_resp = self._mock_fill_response(0)

        config_result = MagicMock()
        config_result.scalar_one_or_none.return_value = config

        with (
            patch(
                "app.services.memory_rebuild._load_all_messages",
                new_callable=AsyncMock,
            ) as mock_load,
            patch(
                "app.services.memory_rebuild._check_cancelled",
                new_callable=AsyncMock,
            ) as mock_cancel,
            patch(
                "app.services.memory_rebuild._update_progress",
                new_callable=AsyncMock,
            ),
            patch(
                "app.services.memory_rebuild.delete_all_character_memory",
                new_callable=AsyncMock,
            ),
            patch(
                "app.services.memory_rebuild.run_compression",
                new_callable=AsyncMock,
            ) as mock_compress,
            patch(
                "app.services.table_fill.generate_fill_instructions",
                new_callable=AsyncMock,
            ) as mock_gen,
            patch(
                "app.services.table_fill.apply_fill_instructions",
                new_callable=AsyncMock,
            ),
        ):
            mock_db.execute = AsyncMock(return_value=config_result)
            conv_id = uuid.UUID("00000000-0000-0000-0000-000000000003")
            mock_load.return_value = [(conv_id, messages)]
            mock_cancel.return_value = False
            mock_gen.return_value = fill_resp
            mock_compress.return_value = {}

            job_id = uuid.uuid4()
            # start_from=10 means only 10 messages remain (index 10..19)
            result = await rebuild_table_fill(mock_db, USER_ID, CHAR_ID, job_id, start_from=10)

        # 10 remaining messages trigger at 2,4,6,8,10 => 5 batches
        assert result["batches_total"] == 5

    @pytest.mark.asyncio
    async def test_division_by_zero_guard(self, mock_db):
        """If update_frequency=0, verify step defaults to max(2, 0*2)=2
        and no ZeroDivisionError."""
        messages = self._make_messages(10)
        config = self._make_config(context_depth=0, update_frequency=0)
        fill_resp = self._mock_fill_response(0)

        config_result = MagicMock()
        config_result.scalar_one_or_none.return_value = config

        with (
            patch(
                "app.services.memory_rebuild._load_all_messages",
                new_callable=AsyncMock,
            ) as mock_load,
            patch(
                "app.services.memory_rebuild._check_cancelled",
                new_callable=AsyncMock,
            ) as mock_cancel,
            patch(
                "app.services.memory_rebuild._update_progress",
                new_callable=AsyncMock,
            ),
            patch(
                "app.services.memory_rebuild.delete_all_character_memory",
                new_callable=AsyncMock,
            ) as mock_delete,
            patch(
                "app.services.memory_rebuild.run_compression",
                new_callable=AsyncMock,
            ) as mock_compress,
            patch(
                "app.services.table_fill.generate_fill_instructions",
                new_callable=AsyncMock,
            ) as mock_gen,
            patch(
                "app.services.table_fill.apply_fill_instructions",
                new_callable=AsyncMock,
            ),
        ):
            mock_db.execute = AsyncMock(return_value=config_result)
            conv_id = uuid.UUID("00000000-0000-0000-0000-000000000003")
            mock_load.return_value = [(conv_id, messages)]
            mock_cancel.return_value = False
            mock_gen.return_value = fill_resp
            mock_delete.return_value = 0
            mock_compress.return_value = {}

            job_id = uuid.uuid4()
            # Should not raise ZeroDivisionError
            result = await rebuild_table_fill(mock_db, USER_ID, CHAR_ID, job_id)

        # window = max(2, 0*2) = 2, step = max(2, 0*2) = 2
        # 10 messages, ceil((10-2)/2) + 1 = 5
        assert result["batches_total"] == 5
        assert result["batches_processed"] == 5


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
