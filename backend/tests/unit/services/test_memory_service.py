"""Unit tests for app.services.memory -- memory CRUD, CAS, audit logging."""

import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.models.memory import (
    MemoryWorldAnchor,
    MemoryMentalState,
    MemoryCharacter,
    MemoryTask,
    MemoryChatSummary,
    MemoryEvent,
)
from app.models.memory import MemoryGeneric
from app.services.memory import (
    BUILTIN_TABLE_MAP,
    BUILTIN_TABLE_NAMES,
    SINGLE_ROW_TABLES,
    VALID_TABLE_NAMES,
    get_model_class,
    create_record,
    user_update_record,
    ai_cas_update_record,
    delete_record,
    list_records,
    get_record,
)

from tests.conftest import USER_ID, CHAR_ID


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

        mock_db.add.assert_called_once()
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

        mock_db.add.assert_called_once()
        mock_db.commit.assert_awaited()

    @pytest.mark.asyncio
    async def test_create_single_row_upserts_when_existing(self, mock_db):
        """Single-row table updates the existing record (version+1) instead of creating new."""
        existing = MagicMock()
        existing.content = {"old": "data"}
        existing.version = 3

        mock_db.execute = AsyncMock(return_value=MagicMock(
            scalar_one_or_none=MagicMock(return_value=existing),
        ))

        new_content = {"new": "data"}
        result = await create_record(
            mock_db, MemoryWorldAnchor, USER_ID, CHAR_ID, new_content, "world_anchor"
        )

        # Should NOT call add (reusing existing record)
        mock_db.add.assert_not_called()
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
        record_id = uuid.uuid4()

        # get_record returns our mock record
        mock_db.execute = AsyncMock(return_value=MagicMock(
            scalar_one_or_none=MagicMock(return_value=record),
        ))

        new_content = {"new": "stuff"}
        with patch("app.services.memory._write_audit_log", new_callable=AsyncMock) as audit:
            result = await user_update_record(
                mock_db, MemoryCharacter, record_id, USER_ID, new_content, "characters"
            )

        assert result is record
        assert record.content == new_content
        assert record.version == 3
        mock_db.commit.assert_awaited()
        audit.assert_awaited_once()
        # Verify audit log source
        audit_kwargs = audit.call_args
        assert audit_kwargs[1].get("source", audit_kwargs[0][4] if len(audit_kwargs[0]) > 4 else None) == "user_manual" or "user_manual" in str(audit.call_args)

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

        with patch("app.services.memory._write_audit_log", new_callable=AsyncMock):
            success, updated = await ai_cas_update_record(
                mock_db, MemoryWorldAnchor, record_id, USER_ID,
                {"new": "content"}, expected_version=5, table_name="world_anchor"
            )

        assert success is True
        assert updated is record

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

        with patch("app.services.memory._write_audit_log", new_callable=AsyncMock) as audit:
            success, updated = await ai_cas_update_record(
                mock_db, MemoryWorldAnchor, record_id, USER_ID,
                {"new": "content"}, expected_version=3, table_name="world_anchor"
            )

        assert success is False
        assert updated is None
        # Should log discarded audit entry
        audit.assert_awaited_once()
        assert "ai_auto_discarded" in str(audit.call_args)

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
        mock_db.execute = AsyncMock(return_value=MagicMock(
            scalar_one_or_none=MagicMock(return_value=record),
        ))

        result = await delete_record(mock_db, MemoryEvent, uuid.uuid4(), USER_ID)

        assert result is True
        mock_db.delete.assert_awaited_once_with(record)
        mock_db.commit.assert_awaited()

    @pytest.mark.asyncio
    async def test_delete_nonexistent_record(self, mock_db):
        mock_db.execute = AsyncMock(return_value=MagicMock(
            scalar_one_or_none=MagicMock(return_value=None),
        ))

        result = await delete_record(mock_db, MemoryEvent, uuid.uuid4(), USER_ID)

        assert result is False
        mock_db.delete.assert_not_awaited()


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
