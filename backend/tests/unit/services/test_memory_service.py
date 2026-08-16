"""Unit tests for app.services.memory -- memory CRUD, CAS, audit logging."""

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from sqlalchemy.dialects import postgresql

from app.models.memory import (
    MemoryWorldAnchor,
    MemoryMentalState,
    MemoryCharacter,
    MemoryTask,
    MemoryChatSummary,
    MemoryEvent,
)
from app.models.memory import MemoryGeneric
from app.models.memory_config import MemoryAuditLog
from app.services.memory import (
    BUILTIN_TABLE_MAP,
    BUILTIN_TABLE_NAMES,
    SINGLE_ROW_TABLES,
    VALID_TABLE_NAMES,
    ai_cas_update_record,
    clear_character_vectors,
    cleanup_table_memory_by_message_ids,
    create_record,
    delete_record,
    delete_vectors_by_message_ids,
    get_model_class,
    get_record,
    list_audit_logs,
    list_character_vectors,
    list_character_vectors_page,
    list_records,
    user_update_record,
)
from app.services.memory_health import (
    MEMORY_HEALTH_AGGREGATE_TABLES,
    MEMORY_HEALTH_REBUILD_CLEAR_SOURCE,
    MEMORY_HEALTH_STALE_SOURCE,
    _emit_rebuild_clear_events_if_needed,
    _load_latest_memory_health_events,
    _rebuild_clears_table_health,
    get_memory_health_summary,
    mark_memory_health_stale,
)

from tests.conftest import USER_ID, CHAR_ID


@pytest.mark.asyncio
async def test_audit_log_list_uses_id_as_a_stable_timestamp_tiebreaker(mock_db):
    page_result = MagicMock()
    page_result.scalars.return_value.all.return_value = []
    mock_db.execute = AsyncMock(return_value=page_result)

    await list_audit_logs(mock_db, USER_ID, CHAR_ID)

    page_query = mock_db.execute.await_args.args[0]
    page_sql = str(page_query.compile(dialect=postgresql.dialect()))
    assert (
        "ORDER BY memory_audit_log.created_at DESC, memory_audit_log.id DESC"
        in page_sql
    )


@pytest.mark.asyncio
async def test_vector_list_uses_id_as_a_stable_timestamp_tiebreaker(mock_db):
    page_result = MagicMock()
    page_result.scalars.return_value.all.return_value = []
    mock_db.execute = AsyncMock(return_value=page_result)

    await list_character_vectors(mock_db, USER_ID, CHAR_ID)

    page_query = mock_db.execute.await_args.args[0]
    page_sql = str(page_query.compile(dialect=postgresql.dialect()))
    assert (
        "ORDER BY chat_memory_vectors.created_at DESC, chat_memory_vectors.id DESC"
        in page_sql
    )


@pytest.mark.parametrize(
    ("order", "expected_order"),
    [
        ("asc", "ORDER BY chat_memory_vectors.created_at ASC, chat_memory_vectors.id ASC"),
        ("desc", "ORDER BY chat_memory_vectors.created_at DESC, chat_memory_vectors.id DESC"),
    ],
)
@pytest.mark.asyncio
async def test_vector_page_uses_stable_timestamp_and_id_order(mock_db, order, expected_order):
    count_result = MagicMock()
    count_result.scalar.return_value = 0
    page_result = MagicMock()
    page_result.scalars.return_value.all.return_value = []
    mock_db.execute = AsyncMock(side_effect=[count_result, page_result])

    await list_character_vectors_page(
        mock_db,
        USER_ID,
        CHAR_ID,
        limit=50,
        offset=0,
        order=order,
    )

    page_query = mock_db.execute.await_args_list[1].args[0]
    page_sql = str(page_query.compile(dialect=postgresql.dialect()))
    assert expected_order in page_sql


# ---------------------------------------------------------------------------
# MEMORY_TABLE_MAP keys
# ---------------------------------------------------------------------------

class TestTableMap:
    def test_all_expected_keys_present(self):
        expected_keys = {
            "world_anchor", "mental_state", "characters",
            "tasks", "chat_summaries", "events",
        }
        assert set(BUILTIN_TABLE_MAP.keys()) == expected_keys

    def test_valid_table_names_matches_map(self):
        assert VALID_TABLE_NAMES == BUILTIN_TABLE_NAMES

    def test_single_row_tables_are_subset(self):
        assert SINGLE_ROW_TABLES.issubset(VALID_TABLE_NAMES)

    def test_single_row_tables_content(self):
        assert SINGLE_ROW_TABLES == {"world_anchor", "mental_state"}

    def test_get_model_class_valid(self):
        assert get_model_class("world_anchor") is MemoryWorldAnchor
        assert get_model_class("mental_state") is MemoryMentalState
        assert get_model_class("characters") is MemoryCharacter
        assert get_model_class("tasks") is MemoryTask
        assert get_model_class("chat_summaries") is MemoryChatSummary
        assert get_model_class("events") is MemoryEvent

    def test_get_model_class_custom_returns_generic(self):
        assert get_model_class("nonexistent") is MemoryGeneric
        assert get_model_class("custom_table") is MemoryGeneric


# ---------------------------------------------------------------------------
# create_record -- single-row (upsert) vs multi-row
# ---------------------------------------------------------------------------

class TestCreateRecord:
    @pytest.mark.asyncio
    async def test_create_multi_row_record(self, mock_db):
        """Multi-row tables always create a new record."""
        content = {"title": "Buy milk"}
        mock_db.execute = AsyncMock(return_value=MagicMock(
            scalar_one_or_none=MagicMock(return_value=None),
        ))

        result = await create_record(
            mock_db, MemoryTask, USER_ID, CHAR_ID, content, "tasks"
        )

        assert isinstance(mock_db.add.call_args_list[0].args[0], MemoryTask)
        audit = mock_db.add.call_args_list[1].args[0]
        assert isinstance(audit, MemoryAuditLog)
        assert audit.source == "user_manual_create"
        mock_db.commit.assert_awaited()
        mock_db.refresh.assert_awaited()

    @pytest.mark.asyncio
    async def test_create_single_row_creates_when_no_existing(self, mock_db):
        """Single-row table creates new record when none exists."""
        content = {"setting": "modern city"}
        mock_db.execute = AsyncMock(return_value=MagicMock(
            scalar_one_or_none=MagicMock(return_value=None),
        ))

        result = await create_record(
            mock_db, MemoryWorldAnchor, USER_ID, CHAR_ID, content, "world_anchor"
        )

        assert isinstance(mock_db.add.call_args_list[0].args[0], MemoryWorldAnchor)
        audit = mock_db.add.call_args_list[1].args[0]
        assert isinstance(audit, MemoryAuditLog)
        assert audit.source == "user_manual_create"
        mock_db.commit.assert_awaited()

    @pytest.mark.asyncio
    async def test_create_single_row_upserts_when_existing(self, mock_db):
        """Single-row table updates the existing record (version+1) instead of creating new."""
        existing = MagicMock()
        existing.id = uuid.uuid4()
        existing.character_id = CHAR_ID
        existing.content = {"old": "data"}
        existing.version = 3

        mock_db.execute = AsyncMock(return_value=MagicMock(
            scalar_one_or_none=MagicMock(return_value=existing),
        ))

        new_content = {"new": "data"}
        result = await create_record(
            mock_db, MemoryWorldAnchor, USER_ID, CHAR_ID, new_content, "world_anchor"
        )

        # Reuses the existing record while appending a manual audit entry.
        audit = mock_db.add.call_args.args[0]
        assert isinstance(audit, MemoryAuditLog)
        assert audit.source == "user_manual"
        assert existing.content == new_content
        assert existing.version == 4
        mock_db.commit.assert_awaited()
        mock_db.refresh.assert_awaited_once_with(existing)
        assert result is existing


# ---------------------------------------------------------------------------
# user_update_record
# ---------------------------------------------------------------------------

class TestUserUpdateRecord:
    @pytest.mark.asyncio
    async def test_update_existing_record(self, mock_db):
        """User manual update: sets content, bumps version, writes audit log."""
        record = MagicMock()
        record.content = {"old": "stuff"}
        record.version = 2
        record.character_id = CHAR_ID
        record.user_id = USER_ID
        record.name = "Alice"
        record.relationship = "friend"
        record.description = "A test character"
        record.recent_dynamics = None
        record_id = uuid.uuid4()

        # get_record returns our mock record
        mock_db.execute = AsyncMock(return_value=MagicMock(
            scalar_one_or_none=MagicMock(return_value=record),
        ))

        new_content = {"new": "stuff"}
        with patch(
            "app.services.memory._embed_record_text",
            new_callable=AsyncMock,
            return_value=None,
        ):
            result = await user_update_record(
                mock_db, MemoryCharacter, record_id, USER_ID, new_content, "characters"
            )

        assert result is record
        assert record.content == new_content
        assert record.version == 3
        mock_db.commit.assert_awaited_once()
        audit = mock_db.add.call_args.args[0]
        assert isinstance(audit, MemoryAuditLog)
        assert audit.source == "user_manual"
        assert audit.change_patch == {"old": {"old": "stuff"}, "new": new_content}

    @pytest.mark.asyncio
    async def test_update_accepts_explicit_audit_provenance(self, mock_db):
        record = MagicMock()
        record.content = {"old": "stuff"}
        record.version = 2
        record.character_id = CHAR_ID
        record.user_id = USER_ID
        record_id = uuid.uuid4()
        source_message_ids = [str(uuid.uuid4())]
        mock_db.execute = AsyncMock(return_value=MagicMock(
            scalar_one_or_none=MagicMock(return_value=record),
        ))

        with patch(
            "app.services.memory._embed_record_text",
            new_callable=AsyncMock,
            return_value=None,
        ):
            result = await user_update_record(
                mock_db,
                MemoryTask,
                record_id,
                USER_ID,
                {"new": "stuff"},
                "tasks",
                audit_source="ai_table_fill",
                source_message_ids=source_message_ids,
            )

        assert result is record
        mock_db.commit.assert_awaited_once()
        audit = mock_db.add.call_args.args[0]
        assert isinstance(audit, MemoryAuditLog)
        assert audit.source == "ai_table_fill"
        assert audit.source_message_ids == source_message_ids

    @pytest.mark.asyncio
    async def test_update_nonexistent_record_returns_none(self, mock_db):
        """Updating a record that does not exist returns None."""
        mock_db.execute = AsyncMock(return_value=MagicMock(
            scalar_one_or_none=MagicMock(return_value=None),
        ))

        result = await user_update_record(
            mock_db, MemoryCharacter, uuid.uuid4(), USER_ID, {}, "characters"
        )

        assert result is None


# ---------------------------------------------------------------------------
# ai_cas_update_record -- success & conflict
# ---------------------------------------------------------------------------

class TestAiCasUpdate:
    @pytest.mark.asyncio
    async def test_cas_success(self, mock_db):
        """CAS update succeeds when version matches."""
        record_id = uuid.uuid4()
        record = MagicMock()
        record.character_id = CHAR_ID
        record.version = 5

        # First execute: get_record returns record
        # Second execute: UPDATE...RETURNING returns a row
        # Third execute: get_record again for returning
        first_result = MagicMock(scalar_one_or_none=MagicMock(return_value=record))
        cas_result = MagicMock(first=MagicMock(return_value=(record_id,)))
        final_result = MagicMock(scalar_one_or_none=MagicMock(return_value=record))

        mock_db.execute = AsyncMock(side_effect=[first_result, cas_result, final_result])

        success, updated = await ai_cas_update_record(
            mock_db, MemoryWorldAnchor, record_id, USER_ID,
            {"new": "content"}, expected_version=5, table_name="world_anchor"
        )

        assert success is True
        assert updated is record
        mock_db.commit.assert_awaited_once()
        audit = mock_db.add.call_args.args[0]
        assert isinstance(audit, MemoryAuditLog)
        assert audit.source == "ai_auto"

    @pytest.mark.asyncio
    async def test_cas_conflict(self, mock_db):
        """CAS update fails when version does not match (row returns None)."""
        record_id = uuid.uuid4()
        record = MagicMock()
        record.character_id = CHAR_ID

        # get_record returns record, but CAS UPDATE returns None (version mismatch)
        first_result = MagicMock(scalar_one_or_none=MagicMock(return_value=record))
        cas_result = MagicMock(first=MagicMock(return_value=None))

        mock_db.execute = AsyncMock(side_effect=[first_result, cas_result])

        success, updated = await ai_cas_update_record(
            mock_db, MemoryWorldAnchor, record_id, USER_ID,
            {"new": "content"}, expected_version=3, table_name="world_anchor"
        )

        assert success is False
        assert updated is None
        mock_db.commit.assert_awaited_once()
        audit = mock_db.add.call_args.args[0]
        assert isinstance(audit, MemoryAuditLog)
        assert audit.source == "ai_auto_discarded"

    @pytest.mark.asyncio
    async def test_cas_record_not_found(self, mock_db):
        """CAS update returns False when record does not exist at all."""
        mock_db.execute = AsyncMock(return_value=MagicMock(
            scalar_one_or_none=MagicMock(return_value=None),
        ))

        success, updated = await ai_cas_update_record(
            mock_db, MemoryWorldAnchor, uuid.uuid4(), USER_ID,
            {"data": "x"}, expected_version=1, table_name="world_anchor"
        )

        assert success is False
        assert updated is None


# ---------------------------------------------------------------------------
# delete_record
# ---------------------------------------------------------------------------

class TestDeleteRecord:
    @pytest.mark.asyncio
    async def test_delete_existing_record(self, mock_db):
        record = MagicMock()
        record.character_id = CHAR_ID
        record.content = {"title": "Old event"}
        mock_db.execute = AsyncMock(return_value=MagicMock(
            scalar_one_or_none=MagicMock(return_value=record),
        ))

        result = await delete_record(
            mock_db, MemoryEvent, uuid.uuid4(), USER_ID, "events"
        )

        assert result is True
        mock_db.delete.assert_awaited_once_with(record)
        audit = mock_db.add.call_args.args[0]
        assert isinstance(audit, MemoryAuditLog)
        assert audit.source == "user_manual_delete"
        mock_db.commit.assert_awaited()

    @pytest.mark.asyncio
    async def test_delete_nonexistent_record(self, mock_db):
        mock_db.execute = AsyncMock(return_value=MagicMock(
            scalar_one_or_none=MagicMock(return_value=None),
        ))

        result = await delete_record(
            mock_db, MemoryEvent, uuid.uuid4(), USER_ID, "events"
        )

        assert result is False
        mock_db.delete.assert_not_awaited()


# ---------------------------------------------------------------------------
# clear_character_vectors
# ---------------------------------------------------------------------------

class TestClearCharacterVectors:
    @pytest.mark.asyncio
    async def test_clear_stages_audit_and_commits_once(self, mock_db):
        delete_result = MagicMock(rowcount=4)
        mock_db.execute = AsyncMock(
            side_effect=[delete_result, MagicMock(), MagicMock(), MagicMock(), MagicMock()]
        )

        deleted = await clear_character_vectors(mock_db, USER_ID, CHAR_ID)

        assert deleted == 4
        assert mock_db.execute.await_count == 5
        mock_db.commit.assert_awaited_once()
        audit = mock_db.add.call_args.args[0]
        assert isinstance(audit, MemoryAuditLog)
        assert audit.source == "user_vector_clear"
        assert audit.table_name == "chat_memory_vectors"
        assert audit.change_patch == {"deleted_count": 4}


# ---------------------------------------------------------------------------
# list_records
# ---------------------------------------------------------------------------

class TestListRecords:
    @pytest.mark.asyncio
    async def test_list_records_calls_execute(self, mock_db):
        mock_scalars = MagicMock()
        mock_scalars.all.return_value = ["r1", "r2"]
        mock_db.execute = AsyncMock(return_value=MagicMock(
            scalars=MagicMock(return_value=mock_scalars),
        ))

        result = await list_records(mock_db, MemoryTask, USER_ID, CHAR_ID)

        assert result == ["r1", "r2"]
        mock_db.execute.assert_awaited_once()


# ---------------------------------------------------------------------------
# delete_vectors_by_message_ids
# ---------------------------------------------------------------------------

class TestDeleteVectorsByMessageIds:
    @pytest.mark.asyncio
    async def test_empty_message_ids_returns_zero(self, mock_db):
        """No-op when message_ids list is empty."""
        result = await delete_vectors_by_message_ids(mock_db, USER_ID, [])
        assert result == 0
        mock_db.execute.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_deletes_matching_vectors(self, mock_db):
        """Executes DELETE query and returns rowcount."""
        mid1 = uuid.uuid4()
        mid2 = uuid.uuid4()
        delete_result = MagicMock()
        delete_result.rowcount = 3
        mock_db.execute = AsyncMock(return_value=delete_result)

        result = await delete_vectors_by_message_ids(mock_db, USER_ID, [mid1, mid2])

        assert result == 3
        mock_db.execute.assert_awaited_once()
        mock_db.commit.assert_awaited_once()


# ---------------------------------------------------------------------------
# cleanup_table_memory_by_message_ids
# ---------------------------------------------------------------------------

class TestCleanupTableMemoryByMessageIds:
    @pytest.mark.asyncio
    async def test_empty_message_ids_returns_empty(self, mock_db):
        """No-op when message_ids list is empty."""
        result = await cleanup_table_memory_by_message_ids(
            mock_db, USER_ID, CHAR_ID, []
        )
        assert result == {}

    @pytest.mark.asyncio
    async def test_deletes_records_with_all_sources_deleted(self, mock_db):
        """Records whose all source_message_ids are in the deleted set get deleted."""
        mid1 = uuid.uuid4()
        mid2 = uuid.uuid4()

        # Create mock records: one with all sources deleted, one with partial
        record_all_deleted = MagicMock()
        record_all_deleted.source_message_ids = [str(mid1), str(mid2)]
        record_all_deleted.__tablename__ = "memory_characters"

        record_partial = MagicMock()
        record_partial.source_message_ids = [str(mid1), "other-id-not-deleted"]
        record_partial.__tablename__ = "memory_characters"

        # Each model iteration calls db.execute once; mock returns records for
        # first model (MemoryCharacter), empty for all others
        scalars_with_records = MagicMock()
        scalars_with_records.all.return_value = [record_all_deleted, record_partial]
        result_with_records = MagicMock()
        result_with_records.scalars = MagicMock(return_value=scalars_with_records)

        scalars_empty = MagicMock()
        scalars_empty.all.return_value = []
        result_empty = MagicMock()
        result_empty.scalars = MagicMock(return_value=scalars_empty)

        # 5 models: first returns records, rest return empty
        mock_db.execute = AsyncMock(
            side_effect=[result_with_records] + [result_empty] * 4
        )

        summary = await cleanup_table_memory_by_message_ids(
            mock_db, USER_ID, CHAR_ID, [mid1, mid2]
        )

        # record_all_deleted should be deleted
        mock_db.delete.assert_awaited_once_with(record_all_deleted)
        # record_partial should have its source_message_ids trimmed
        assert record_partial.source_message_ids == ["other-id-not-deleted"]

    @pytest.mark.asyncio
    async def test_no_matching_records_returns_empty(self, mock_db):
        """When no records overlap, returns empty summary."""
        mid = uuid.uuid4()

        scalars_empty = MagicMock()
        scalars_empty.all.return_value = []
        result_empty = MagicMock()
        result_empty.scalars = MagicMock(return_value=scalars_empty)

        mock_db.execute = AsyncMock(return_value=result_empty)

        summary = await cleanup_table_memory_by_message_ids(
            mock_db, USER_ID, CHAR_ID, [mid]
        )

        assert summary == {}
        mock_db.delete.assert_not_awaited()


# ---------------------------------------------------------------------------
# create_record with source_message_ids
# ---------------------------------------------------------------------------

class TestCreateRecordSourceMessageIds:
    @pytest.mark.asyncio
    async def test_multi_row_record_stores_source_message_ids(self, mock_db):
        """Multi-row record creation passes source_message_ids."""
        content = {"title": "Buy milk"}
        source_ids = ["msg-id-1", "msg-id-2"]
        mock_db.execute = AsyncMock(return_value=MagicMock(
            scalar_one_or_none=MagicMock(return_value=None),
        ))

        result = await create_record(
            mock_db, MemoryTask, USER_ID, CHAR_ID, content, "tasks",
            source_message_ids=source_ids,
        )

        assert isinstance(mock_db.add.call_args_list[0].args[0], MemoryTask)
        assert isinstance(mock_db.add.call_args_list[1].args[0], MemoryAuditLog)
        added_obj = mock_db.add.call_args[0][0]
        assert added_obj.source_message_ids == source_ids


class TestMemoryHealth:
    @pytest.mark.asyncio
    async def test_latest_events_use_id_as_timestamp_tiebreaker(self, mock_db):
        result = MagicMock()
        result.scalars.return_value.all.return_value = []
        mock_db.execute = AsyncMock(return_value=result)

        await _load_latest_memory_health_events(mock_db, USER_ID, CHAR_ID)

        query = mock_db.execute.await_args.args[0]
        sql = str(query.compile(dialect=postgresql.dialect()))
        assert (
            "ORDER BY memory_audit_log.created_at DESC, memory_audit_log.id DESC"
            in sql
        )

    @pytest.mark.parametrize(
        ("mode", "result", "expected"),
        [
            ("table_fill", {"status": "ok"}, True),
            ("table_fill", {"status": "partial_error"}, False),
            ("table_fill", {"status": "cancelled"}, False),
            ("table_fill", {"status": "ok", "cancelled": True}, False),
            ("table_fill", {}, False),
            (
                "all",
                {
                    "status": "partial_error",
                    "vectors": {"status": "partial_error"},
                    "table_fill": {"status": "ok"},
                },
                True,
            ),
            (
                "all",
                {
                    "status": "partial_error",
                    "vectors": {"status": "ok"},
                    "table_fill": {"status": "partial_error"},
                },
                False,
            ),
            ("vectors", {"status": "ok"}, False),
        ],
    )
    def test_rebuild_clear_requires_explicit_table_fill_success(
        self,
        mode,
        result,
        expected,
    ):
        assert _rebuild_clears_table_health(mode, result) is expected

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ("result_status", "expected"),
        [("ok", True), ("partial_error", False)],
    )
    async def test_rebuild_clear_event_respects_result_status(
        self,
        mock_db,
        result_status,
        expected,
    ):
        stale_log = MagicMock()
        stale_log.source = MEMORY_HEALTH_STALE_SOURCE
        stale_log.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)

        rebuild_job = MagicMock()
        rebuild_job.id = uuid.uuid4()
        rebuild_job.payload = {"mode": "table_fill"}
        rebuild_job.result = {"status": result_status}
        rebuild_job.updated_at = datetime(2026, 1, 2, tzinfo=timezone.utc)
        query_result = MagicMock()
        query_result.scalar_one_or_none.return_value = rebuild_job
        mock_db.execute = AsyncMock(return_value=query_result)

        cleared = await _emit_rebuild_clear_events_if_needed(
            mock_db,
            USER_ID,
            CHAR_ID,
            {"world_anchor": stale_log},
        )

        assert cleared is expected
        assert mock_db.add.call_count == int(expected)
        assert mock_db.commit.await_count == int(expected)
        if expected:
            audit = mock_db.add.call_args.args[0]
            assert isinstance(audit, MemoryAuditLog)
            assert audit.source == MEMORY_HEALTH_REBUILD_CLEAR_SOURCE

    @pytest.mark.asyncio
    async def test_mark_memory_health_stale_writes_aggregate_logs(self, mock_db):
        message_ids = [uuid.uuid4(), uuid.uuid4()]

        updated_tables = await mark_memory_health_stale(
            mock_db, USER_ID, CHAR_ID, message_ids,
        )

        assert updated_tables == list(MEMORY_HEALTH_AGGREGATE_TABLES)
        assert mock_db.add.call_count == len(MEMORY_HEALTH_AGGREGATE_TABLES)
        mock_db.commit.assert_awaited_once()
        logs = [call.args[0] for call in mock_db.add.call_args_list]
        assert all(isinstance(log, MemoryAuditLog) for log in logs)
        assert [log.table_name for log in logs] == list(MEMORY_HEALTH_AGGREGATE_TABLES)
        assert all(log.source == MEMORY_HEALTH_STALE_SOURCE for log in logs)
        assert all(
            log.source_message_ids == [str(message_id) for message_id in message_ids]
            for log in logs
        )

    @pytest.mark.asyncio
    async def test_get_memory_health_summary_uses_latest_events(self, mock_db):
        stale_log = MagicMock()
        stale_log.table_name = "world_anchor"
        stale_log.source = MEMORY_HEALTH_STALE_SOURCE
        stale_log.change_patch = {"reason": "message_deleted"}
        stale_log.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)

        healthy_log = MagicMock()
        healthy_log.table_name = "mental_state"
        healthy_log.source = MEMORY_HEALTH_REBUILD_CLEAR_SOURCE
        healthy_log.change_patch = {"reason": "rebuild_completed"}
        healthy_log.created_at = datetime(2026, 1, 2, tzinfo=timezone.utc)

        with (
            patch(
                "app.services.memory_health._load_latest_memory_health_events",
                new_callable=AsyncMock,
                return_value={
                    "world_anchor": stale_log,
                    "mental_state": healthy_log,
                },
            ),
            patch(
                "app.services.memory_health._emit_rebuild_clear_events_if_needed",
                new_callable=AsyncMock,
                return_value=False,
            ),
        ):
            result = await get_memory_health_summary(mock_db, USER_ID, CHAR_ID)

        assert result["character_id"] == CHAR_ID
        assert result["is_stale"] is True
        assert result["stale_tables"] == ["world_anchor"]
        assert result["tables"][0]["status"] == "stale"
        assert result["tables"][1]["status"] == "healthy"
        assert "source_message_ids" not in result["tables"][0]

    @pytest.mark.asyncio
    async def test_get_memory_health_summary_reloads_after_clear_event(self, mock_db):
        stale_log = MagicMock()
        stale_log.table_name = "world_anchor"
        stale_log.source = MEMORY_HEALTH_STALE_SOURCE
        stale_log.change_patch = {"reason": "message_deleted"}
        stale_log.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)

        healthy_log = MagicMock()
        healthy_log.table_name = "world_anchor"
        healthy_log.source = MEMORY_HEALTH_REBUILD_CLEAR_SOURCE
        healthy_log.change_patch = {"reason": "rebuild_completed"}
        healthy_log.created_at = datetime(2026, 1, 3, tzinfo=timezone.utc)

        with (
            patch(
                "app.services.memory_health._load_latest_memory_health_events",
                new_callable=AsyncMock,
                side_effect=[
                    {"world_anchor": stale_log},
                    {"world_anchor": healthy_log},
                ],
            ) as mock_load,
            patch(
                "app.services.memory_health._emit_rebuild_clear_events_if_needed",
                new_callable=AsyncMock,
                return_value=True,
            ),
        ):
            result = await get_memory_health_summary(mock_db, USER_ID, CHAR_ID)

        assert mock_load.await_count == 2
        assert result["is_stale"] is False
        assert result["stale_tables"] == []
        assert result["tables"][0]["status"] == "healthy"
