"""Tests for chat history import — parsers, merge logic, and API route."""

import json
import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.rust_candidate_write import CandidateWriteClientError
from tests.conftest import USER_ID, CONV_ID, make_conversation, make_message


def make_scalar_result(value):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=value)
    return result


def make_messages_result(messages):
    result = MagicMock()
    result.scalars = MagicMock(
        return_value=MagicMock(all=MagicMock(return_value=messages))
    )
    return result


# ── Parser unit tests ────────────────────────────────────────────


class TestParseSillyTavern:
    def test_basic_parsing(self):
        from app.services.chat_import import parse_sillytavern

        meta_line = json.dumps({"chat_metadata": {}, "user_name": "User", "character_name": "Bot"})
        msg1 = json.dumps({
            "name": "User", "is_user": True, "is_system": False,
            "send_date": "2026-02-07T01:46:45.200Z",
            "mes": "Hello there",
            "extra": {"reasoning": "", "model": ""},
        })
        msg2 = json.dumps({
            "name": "Bot", "is_user": False, "is_system": False,
            "send_date": "2026-02-07T01:47:00.000Z",
            "mes": "Hi! How can I help?",
            "extra": {"reasoning": "thinking...", "model": "claude-opus-4-5-20251101"},
        })
        raw = (meta_line + "\n" + msg1 + "\n" + msg2).encode("utf-8")

        messages, skipped = parse_sillytavern(raw)

        assert len(messages) == 2
        assert skipped == 0
        assert messages[0].role == "user"
        assert messages[0].content == "Hello there"
        assert messages[1].role == "assistant"
        assert messages[1].content == "Hi! How can I help?"
        assert messages[1].thinking == "thinking..."
        assert messages[1].metadata_["model"] == "claude-opus-4-5-20251101"
        assert messages[1].metadata_["source"] == "sillytavern"

    def test_skip_system_messages(self):
        from app.services.chat_import import parse_sillytavern

        meta_line = json.dumps({"chat_metadata": {}})
        sys_msg = json.dumps({
            "name": "System", "is_user": False, "is_system": True,
            "send_date": "2026-02-07T01:00:00.000Z",
            "mes": "System prompt",
        })
        user_msg = json.dumps({
            "name": "User", "is_user": True, "is_system": False,
            "send_date": "2026-02-07T01:01:00.000Z",
            "mes": "Hello",
        })
        raw = (meta_line + "\n" + sys_msg + "\n" + user_msg).encode("utf-8")

        messages, skipped = parse_sillytavern(raw)

        assert len(messages) == 1
        assert skipped == 1
        assert messages[0].role == "user"

    def test_swipes_mapping(self):
        from app.services.chat_import import parse_sillytavern

        meta_line = json.dumps({"chat_metadata": {}})
        msg = json.dumps({
            "name": "Bot", "is_user": False, "is_system": False,
            "send_date": "2026-02-07T01:47:00.000Z",
            "mes": "Active response",
            "extra": {},
            "swipes": ["Active response", "Alt response 1", "Alt response 2"],
            "swipe_id": 0,
        })
        raw = (meta_line + "\n" + msg).encode("utf-8")

        messages, skipped = parse_sillytavern(raw)

        assert len(messages) == 1
        assert messages[0].content == "Active response"
        assert messages[0].swipe_alternatives == ["Alt response 1", "Alt response 2"]

    def test_empty_content_skipped(self):
        from app.services.chat_import import parse_sillytavern

        meta_line = json.dumps({"chat_metadata": {}})
        msg = json.dumps({
            "name": "User", "is_user": True, "is_system": False,
            "send_date": "2026-02-07T01:00:00.000Z",
            "mes": "",
        })
        raw = (meta_line + "\n" + msg).encode("utf-8")

        messages, skipped = parse_sillytavern(raw)

        assert len(messages) == 0
        assert skipped == 1

    def test_empty_file_raises(self):
        from app.services.chat_import import parse_sillytavern
        from app.exceptions import ValidationError

        with pytest.raises(ValidationError, match="Empty JSONL"):
            parse_sillytavern(b"")


class TestParseLobeHub:
    def test_basic_parsing(self):
        from app.services.chat_import import parse_lobehub

        data = {
            "version": "2.0",
            "title": "Test Chat",
            "messages": [
                {"id": "sys", "role": "system", "content": "You are helpful",
                 "createdAt": "2026-02-26T15:00:00.000Z"},
                {"id": "u1", "role": "user", "content": "What is nanobot?",
                 "createdAt": "2026-02-26T15:09:27.583Z"},
                {"id": "a1", "role": "assistant", "content": "Nanobot is a lightweight AI agent.",
                 "createdAt": "2026-02-26T15:09:48.000Z",
                 "model": "claude-sonnet-4-5-20250929", "provider": "anthropic",
                 "reasoning": {"content": "The user asked about nanobot.", "duration": 1000}},
            ],
        }
        raw = json.dumps(data).encode("utf-8")

        messages, skipped = parse_lobehub(raw)

        assert len(messages) == 2
        assert skipped == 1  # system message skipped
        assert messages[0].role == "user"
        assert messages[0].content == "What is nanobot?"
        assert messages[1].role == "assistant"
        assert messages[1].thinking == "The user asked about nanobot."
        assert messages[1].metadata_["model"] == "claude-sonnet-4-5-20250929"
        assert messages[1].metadata_["provider"] == "anthropic"

    def test_skip_tool_messages(self):
        from app.services.chat_import import parse_lobehub

        data = {
            "version": "2.0",
            "title": "Test",
            "messages": [
                {"id": "u1", "role": "user", "content": "Search for nanobot",
                 "createdAt": "2026-02-26T15:00:00.000Z"},
                {"id": "a1", "role": "assistant", "content": "",
                 "createdAt": "2026-02-26T15:00:01.000Z",
                 "tools": [{"id": "t1", "type": "builtin", "apiName": "search"}]},
                {"id": "t1", "role": "tool", "content": "<searchResults>...</searchResults>",
                 "createdAt": "2026-02-26T15:00:02.000Z"},
                {"id": "a2", "role": "assistant", "content": "Here are the results.",
                 "createdAt": "2026-02-26T15:00:03.000Z"},
            ],
        }
        raw = json.dumps(data).encode("utf-8")

        messages, skipped = parse_lobehub(raw)

        assert len(messages) == 2
        assert skipped == 2  # tool msg + empty assistant with tools
        assert messages[0].content == "Search for nanobot"
        assert messages[1].content == "Here are the results."

    def test_wrong_version_raises(self):
        from app.services.chat_import import parse_lobehub
        from app.exceptions import ValidationError

        data = {"version": "1.0", "messages": []}
        raw = json.dumps(data).encode("utf-8")

        with pytest.raises(ValidationError, match="v2.0"):
            parse_lobehub(raw)

    def test_reasoning_as_string(self):
        from app.services.chat_import import parse_lobehub

        data = {
            "version": "2.0",
            "title": "Test",
            "messages": [
                {"id": "a1", "role": "assistant", "content": "Response",
                 "createdAt": "2026-02-26T15:00:00.000Z",
                 "reasoning": "Direct string reasoning"},
            ],
        }
        raw = json.dumps(data).encode("utf-8")

        messages, _ = parse_lobehub(raw)

        assert messages[0].thinking == "Direct string reasoning"

    def test_invalid_json_raises(self):
        from app.services.chat_import import parse_lobehub
        from app.exceptions import ValidationError

        with pytest.raises(ValidationError, match="Invalid JSON"):
            parse_lobehub(b"not json at all")


# ── Merge logic tests ───────────────────────────────────────────


class TestMergeIntoConversation:
    @pytest.mark.asyncio
    async def test_merge_empty_imported(self):
        from app.services.chat_import import merge_into_conversation

        db = AsyncMock()
        db.execute = AsyncMock(return_value=make_scalar_result(CONV_ID))
        result = await merge_into_conversation(db, CONV_ID, USER_ID, [])

        assert result["imported_count"] == 0
        assert result["skipped_count"] == 0
        db.execute.assert_awaited_once()
        db.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_merge_rejects_non_owner_before_reading_messages(self):
        from app.exceptions import NotFoundError
        from app.services.chat_import import merge_into_conversation, ImportedMessage

        db = AsyncMock()
        db.execute = AsyncMock(return_value=make_scalar_result(None))
        imported = [
            ImportedMessage(
                role="user",
                content="Must not be written",
                created_at=datetime(2026, 2, 7, tzinfo=timezone.utc),
            )
        ]

        with pytest.raises(NotFoundError, match="Conversation not found"):
            await merge_into_conversation(db, CONV_ID, USER_ID, imported)

        db.execute.assert_awaited_once()
        db.add.assert_not_called()
        db.commit.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_merge_deduplicates_by_content_and_time(self):
        from app.services.chat_import import merge_into_conversation, ImportedMessage

        ts = datetime(2026, 2, 7, 1, 46, 45, tzinfo=timezone.utc)

        existing_msg = make_message(
            content="Hello",
            created_at=ts,
        )

        # First execute: load existing messages
        existing_result = make_messages_result([existing_msg])

        db = AsyncMock()
        db.add = MagicMock()
        db.commit = AsyncMock()
        db.execute = AsyncMock(
            side_effect=[make_scalar_result(CONV_ID), existing_result]
        )

        imported = [
            ImportedMessage(
                role="user", content="Hello", created_at=ts,
            ),
        ]

        result = await merge_into_conversation(db, CONV_ID, USER_ID, imported)

        assert result["imported_count"] == 0
        assert result["skipped_count"] == 1

    @pytest.mark.asyncio
    async def test_merge_rebuilds_parent_chain(self):
        from app.services.chat_import import merge_into_conversation, ImportedMessage

        ts1 = datetime(2026, 2, 7, 1, 0, 0, tzinfo=timezone.utc)
        ts3 = datetime(2026, 2, 7, 3, 0, 0, tzinfo=timezone.utc)

        existing_msg = make_message(
            id=uuid.UUID("aaaa0000-0000-0000-0000-000000000001"),
            content="Existing msg",
            created_at=ts1,
            parent_id=None,
        )

        # Existing messages query
        existing_result = make_messages_result([existing_msg])

        db = AsyncMock()
        db.add = MagicMock()
        db.commit = AsyncMock()
        db.execute = AsyncMock(
            side_effect=[make_scalar_result(CONV_ID), existing_result]
        )

        imported = [
            ImportedMessage(
                role="assistant", content="Imported after existing",
                created_at=ts3,
            ),
        ]

        result = await merge_into_conversation(db, CONV_ID, USER_ID, imported)

        assert result["imported_count"] == 1
        # The new message should have been added
        assert db.add.call_count == 1
        added_msg = db.add.call_args_list[0][0][0]
        # Its parent should be the existing message
        assert added_msg.parent_id == existing_msg.id

    @pytest.mark.asyncio
    async def test_merge_preserves_descendants_of_inactive_branch(self):
        from app.services.chat_import import ImportedMessage, merge_into_conversation

        root_id = uuid.UUID("aaaa0000-0000-0000-0000-000000000010")
        active_id = uuid.UUID("aaaa0000-0000-0000-0000-000000000011")
        active_child_id = uuid.UUID("aaaa0000-0000-0000-0000-000000000012")
        inactive_id = uuid.UUID("aaaa0000-0000-0000-0000-000000000013")
        inactive_child_id = uuid.UUID("aaaa0000-0000-0000-0000-000000000014")
        regen_group_id = uuid.UUID("aaaa0000-0000-0000-0000-000000000015")
        ts_root = datetime(2026, 2, 7, 1, 0, tzinfo=timezone.utc)
        ts_import = datetime(2026, 2, 7, 2, 0, tzinfo=timezone.utc)
        ts_active = datetime(2026, 2, 7, 3, 0, tzinfo=timezone.utc)
        ts_child = datetime(2026, 2, 7, 4, 0, tzinfo=timezone.utc)

        root = make_message(id=root_id, created_at=ts_root)
        active = make_message(
            id=active_id,
            parent_id=root_id,
            regen_group_id=regen_group_id,
            created_at=ts_active,
        )
        active_child = make_message(
            id=active_child_id,
            parent_id=active_id,
            created_at=ts_child,
        )
        inactive = make_message(
            id=inactive_id,
            parent_id=root_id,
            regen_group_id=regen_group_id,
            is_active=False,
            created_at=ts_active,
        )
        inactive_child = make_message(
            id=inactive_child_id,
            parent_id=inactive_id,
            is_active=True,
            created_at=ts_child,
        )

        db = AsyncMock()
        db.add = MagicMock()
        db.commit = AsyncMock()
        db.execute = AsyncMock(
            side_effect=[
                make_scalar_result(CONV_ID),
                make_messages_result([root, active, active_child]),
                make_messages_result([inactive]),
            ]
        )

        result = await merge_into_conversation(
            db,
            CONV_ID,
            USER_ID,
            [ImportedMessage(role="user", content="Inserted", created_at=ts_import)],
        )

        imported = db.add.call_args_list[0][0][0]
        assert result == {"imported_count": 1, "skipped_count": 0}
        assert imported.id is not None
        assert imported.parent_id == root_id
        assert active.parent_id == imported.id
        assert active_child.parent_id == active_id
        assert inactive.parent_id == imported.id
        assert inactive.is_active is False
        assert inactive_child.parent_id == inactive_id
        assert inactive_child.is_active is True

        lock_sql = str(db.execute.await_args_list[0].args[0])
        active_sql = str(db.execute.await_args_list[1].args[0])
        sibling_sql = str(db.execute.await_args_list[2].args[0])
        assert "FOR UPDATE" in lock_sql
        assert "conversations.user_id" in lock_sql
        assert "WITH RECURSIVE effective_active_messages" in active_sql
        assert ".parent_id = effective_active_messages.id" in active_sql
        assert "ORDER BY messages.created_at, messages.id" in active_sql
        assert "FOR UPDATE" in active_sql
        assert "ORDER BY messages.id" in sibling_sql
        assert "FOR UPDATE" in sibling_sql


# ── API route tests ──────────────────────────────────────────────


class TestImportRoute:
    @pytest.mark.asyncio
    async def test_import_sillytavern_basic(self, client, mock_db):
        """POST /conversations/{id}/import with SillyTavern JSONL returns success."""
        conv = make_conversation()
        conv_result = MagicMock()
        conv_result.scalar_one_or_none = MagicMock(return_value=conv)

        # Existing messages query (empty conversation)
        empty_result = MagicMock()
        empty_result.scalars = MagicMock(
            return_value=MagicMock(all=MagicMock(return_value=[]))
        )

        mock_db.execute = AsyncMock(
            side_effect=[conv_result, make_scalar_result(CONV_ID), empty_result]
        )

        meta_line = json.dumps({"chat_metadata": {}})
        msg_line = json.dumps({
            "name": "User", "is_user": True, "is_system": False,
            "send_date": "2026-02-07T01:46:45.200Z",
            "mes": "Hello from SillyTavern",
            "extra": {},
        })
        content = (meta_line + "\n" + msg_line).encode("utf-8")

        resp = await client.post(
            f"/api/v1/conversations/{CONV_ID}/import?format=sillytavern",
            files={"file": ("chat.jsonl", content, "application/octet-stream")},
        )

        assert resp.status_code == 200
        data = resp.json()
        assert data["source_format"] == "sillytavern"
        assert data["imported_count"] == 1

    @pytest.mark.asyncio
    async def test_import_lobehub_basic(self, client, mock_db):
        """POST /conversations/{id}/import with LobeHub JSON returns success."""
        conv = make_conversation()
        conv_result = MagicMock()
        conv_result.scalar_one_or_none = MagicMock(return_value=conv)

        empty_result = MagicMock()
        empty_result.scalars = MagicMock(
            return_value=MagicMock(all=MagicMock(return_value=[]))
        )

        mock_db.execute = AsyncMock(
            side_effect=[conv_result, make_scalar_result(CONV_ID), empty_result]
        )

        data = {
            "version": "2.0",
            "title": "Test",
            "messages": [
                {"id": "u1", "role": "user", "content": "Hello from LobeHub",
                 "createdAt": "2026-02-26T15:00:00.000Z"},
            ],
        }
        content = json.dumps(data).encode("utf-8")

        resp = await client.post(
            f"/api/v1/conversations/{CONV_ID}/import?format=lobehub",
            files={"file": ("chat.json", content, "application/json")},
        )

        assert resp.status_code == 200
        data = resp.json()
        assert data["source_format"] == "lobehub"
        assert data["imported_count"] == 1

    @pytest.mark.asyncio
    async def test_import_wrong_extension(self, client, mock_db):
        """Import with wrong file extension returns 400."""
        conv = make_conversation()
        conv_result = MagicMock()
        conv_result.scalar_one_or_none = MagicMock(return_value=conv)
        mock_db.execute = AsyncMock(return_value=conv_result)

        resp = await client.post(
            f"/api/v1/conversations/{CONV_ID}/import?format=sillytavern",
            files={"file": ("chat.json", b"{}", "application/json")},
        )

        assert resp.status_code == 400

    @pytest.mark.asyncio
    async def test_import_wrong_conversation(self, client, mock_db):
        """Import to non-existent conversation returns 404."""
        result = MagicMock()
        result.scalar_one_or_none = MagicMock(return_value=None)
        mock_db.execute = AsyncMock(return_value=result)

        fake_id = uuid.uuid4()
        resp = await client.post(
            f"/api/v1/conversations/{fake_id}/import?format=sillytavern",
            files={"file": ("chat.jsonl", b"meta\nmsg", "application/octet-stream")},
        )

        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_import_invalid_format(self, client, mock_db):
        """Import with invalid format query param returns 422."""
        resp = await client.post(
            f"/api/v1/conversations/{CONV_ID}/import?format=unknown",
            files={"file": ("chat.jsonl", b"data", "application/octet-stream")},
        )

        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_import_candidate_write_preflights_before_python_parse_and_merge(
        self,
        client,
        mock_db,
    ):
        """Candidate-write mode preflights import boundary before Python parser/merge."""
        conv = make_conversation()
        conv_result = MagicMock()
        conv_result.scalar_one_or_none = MagicMock(return_value=conv)

        empty_result = MagicMock()
        empty_result.scalars = MagicMock(
            return_value=MagicMock(all=MagicMock(return_value=[]))
        )

        events: list[str] = []

        async def _execute_side_effect(*_args, **_kwargs):
            events.append("execute")
            return conv_result

        async def _preflight_side_effect(
            *,
            user_id,
            conversation_id,
            import_format,
            filename,
            file_size_bytes,
        ):
            events.append("preflight")
            assert user_id == USER_ID
            assert conversation_id == CONV_ID
            assert import_format == "sillytavern"
            assert filename == "chat.jsonl"
            assert file_size_bytes > 0
            return {
                "owned_conversation_exists": True,
                "import_allowed": True,
                "non_mutating": True,
            }

        def _parse_side_effect(raw: bytes):
            events.append("parse")
            from app.services.chat_import import parse_sillytavern

            return parse_sillytavern(raw)

        async def _merge_side_effect(*_args, **_kwargs):
            events.append("merge")
            return {"imported_count": 1, "skipped_count": 0}

        mock_db.execute = AsyncMock(side_effect=_execute_side_effect)

        meta_line = json.dumps({"chat_metadata": {}})
        msg_line = json.dumps({
            "name": "User", "is_user": True, "is_system": False,
            "send_date": "2026-02-07T01:46:45.200Z",
            "mes": "Hello from candidate preflight",
            "extra": {},
        })
        content = (meta_line + "\n" + msg_line).encode("utf-8")

        with (
            patch("app.routers.chat_import.rust_candidate_write_enabled", return_value=True),
            patch(
                "app.routers.chat_import.preflight_candidate_conversation_chat_import",
                new=AsyncMock(side_effect=_preflight_side_effect),
            ) as mock_preflight,
            patch(
                "app.routers.chat_import.parse_sillytavern",
                side_effect=_parse_side_effect,
            ),
            patch(
                "app.routers.chat_import.merge_into_conversation",
                new=AsyncMock(side_effect=_merge_side_effect),
            ),
        ):
            resp = await client.post(
                f"/api/v1/conversations/{CONV_ID}/import?format=sillytavern",
                files={"file": ("chat.jsonl", content, "application/octet-stream")},
            )

        assert resp.status_code == 200
        assert events == ["execute", "preflight", "parse", "merge"]
        mock_preflight.assert_awaited_once_with(
            user_id=USER_ID,
            conversation_id=CONV_ID,
            import_format="sillytavern",
            filename="chat.jsonl",
            file_size_bytes=len(content),
        )
        assert empty_result is not None  # keeps the old empty-result fixture intentionally unused

    @pytest.mark.asyncio
    async def test_import_maps_candidate_preflight_error_before_python_parse_and_merge(
        self,
        client,
        mock_db,
    ):
        """Candidate-write failures stop before Python parser/merge mutates messages."""
        conv = make_conversation()
        conv_result = MagicMock()
        conv_result.scalar_one_or_none = MagicMock(return_value=conv)
        mock_db.execute = AsyncMock(return_value=conv_result)

        content = b'{"chat_metadata": {}}\n{"name":"User","is_user":true,"mes":"hello"}'

        with (
            patch("app.routers.chat_import.rust_candidate_write_enabled", return_value=True),
            patch(
                "app.routers.chat_import.preflight_candidate_conversation_chat_import",
                new=AsyncMock(
                    side_effect=CandidateWriteClientError(
                        "transport failed",
                        status_code=502,
                        body={"error": "Rust control-plane request failed"},
                    )
                ),
            ) as mock_preflight,
            patch("app.routers.chat_import.parse_sillytavern") as mock_parse,
            patch("app.routers.chat_import.merge_into_conversation") as mock_merge,
        ):
            resp = await client.post(
                f"/api/v1/conversations/{CONV_ID}/import?format=sillytavern",
                files={"file": ("chat.jsonl", content, "application/octet-stream")},
            )

        assert resp.status_code == 502
        assert resp.json()["detail"] == "Rust control-plane request failed"
        mock_preflight.assert_awaited_once_with(
            user_id=USER_ID,
            conversation_id=CONV_ID,
            import_format="sillytavern",
            filename="chat.jsonl",
            file_size_bytes=len(content),
        )
        mock_parse.assert_not_called()
        mock_merge.assert_not_called()


# ── _parse_datetime tests ────────────────────────────────────────


class TestParseDatetime:
    def test_numeric_unix_ms_timestamp(self):
        from app.services.chat_import import _parse_datetime

        # 1738885605200 ms → 2025-02-06T23:46:45.200 UTC
        dt = _parse_datetime("1738885605200")
        assert dt.tzinfo is not None
        assert dt.year == 2025
        assert dt.month == 2
        assert dt.day == 6
        assert dt.hour == 23

    def test_iso8601_with_z_suffix(self):
        from app.services.chat_import import _parse_datetime

        dt = _parse_datetime("2026-02-07T01:46:45.200Z")
        assert dt.year == 2026
        assert dt.tzinfo is not None

    def test_iso8601_without_tz(self):
        from app.services.chat_import import _parse_datetime

        dt = _parse_datetime("2026-02-07T01:46:45")
        assert dt.tzinfo is not None  # Should default to UTC

    def test_invalid_timestamp_raises(self):
        from app.services.chat_import import _parse_datetime
        from app.exceptions import ValidationError

        with pytest.raises(ValidationError, match="Invalid datetime"):
            _parse_datetime("not-a-date")


class TestSillyTavernNumericTimestamp:
    def test_numeric_send_date(self):
        """SillyTavern messages with numeric Unix-ms send_date are parsed."""
        from app.services.chat_import import parse_sillytavern

        meta_line = json.dumps({"chat_metadata": {}})
        msg = json.dumps({
            "name": "User", "is_user": True, "is_system": False,
            "send_date": "1738885605200",
            "mes": "Hello with numeric timestamp",
            "extra": {},
        })
        raw = (meta_line + "\n" + msg).encode("utf-8")

        messages, skipped = parse_sillytavern(raw)

        assert len(messages) == 1
        assert messages[0].content == "Hello with numeric timestamp"
        assert messages[0].created_at.year == 2025


# ── Timestamp collision resolution tests ─────────────────────────


class TestTimestampCollision:
    @pytest.mark.asyncio
    async def test_collision_offsets_are_deterministic(self):
        """Multiple imported messages at the same timestamp get microsecond offsets."""
        from app.services.chat_import import merge_into_conversation, ImportedMessage

        ts = datetime(2026, 2, 7, 1, 0, 0, tzinfo=timezone.utc)

        # Existing message at the same timestamp
        existing_msg = make_message(
            id=uuid.UUID("aaaa0000-0000-0000-0000-000000000001"),
            content="Existing",
            created_at=ts,
            parent_id=None,
        )

        existing_result = make_messages_result([existing_msg])

        db = AsyncMock()
        db.add = MagicMock()
        db.commit = AsyncMock()
        db.execute = AsyncMock(
            side_effect=[make_scalar_result(CONV_ID), existing_result]
        )

        imported = [
            ImportedMessage(role="user", content="Imp1", created_at=ts),
            ImportedMessage(role="assistant", content="Imp2", created_at=ts),
            ImportedMessage(role="user", content="Imp3", created_at=ts),
        ]

        result = await merge_into_conversation(db, CONV_ID, USER_ID, imported)

        assert result["imported_count"] == 3

        # Collect added messages and verify timestamps are unique
        added = [call[0][0] for call in db.add.call_args_list]
        timestamps = [m.created_at for m in added]
        assert len(set(timestamps)) == len(timestamps), "All timestamps must be unique"

        # Verify offsets are positive microsecond increments from base
        for m in added:
            assert m.created_at >= ts, "Offset timestamps must not precede base"


# ── Message count cap tests ──────────────────────────────────────


class TestMessageCap:
    def test_sillytavern_respects_max_import(self):
        """parse_sillytavern stops at MAX_IMPORT_MESSAGES."""
        from app.services.chat_import import parse_sillytavern, MAX_IMPORT_MESSAGES

        meta_line = json.dumps({"chat_metadata": {}})
        lines = [meta_line]
        # Generate MAX_IMPORT_MESSAGES + 100 messages
        count = MAX_IMPORT_MESSAGES + 100
        for i in range(count):
            lines.append(json.dumps({
                "name": "User", "is_user": True, "is_system": False,
                "send_date": f"2026-02-07T{i // 3600:02d}:{(i % 3600) // 60:02d}:{i % 60:02d}.000Z",
                "mes": f"Message {i}",
                "extra": {},
            }))
        raw = "\n".join(lines).encode("utf-8")

        messages, skipped = parse_sillytavern(raw)

        assert len(messages) == MAX_IMPORT_MESSAGES

    def test_lobehub_respects_max_import(self):
        """parse_lobehub stops at MAX_IMPORT_MESSAGES."""
        from app.services.chat_import import parse_lobehub, MAX_IMPORT_MESSAGES

        count = MAX_IMPORT_MESSAGES + 100
        raw_messages = []
        for i in range(count):
            raw_messages.append({
                "id": f"m{i}",
                "role": "user" if i % 2 == 0 else "assistant",
                "content": f"Message {i}",
                "createdAt": f"2026-02-07T{i // 3600:02d}:{(i % 3600) // 60:02d}:{i % 60:02d}.000Z",
            })
        data = {"version": "2.0", "title": "Test", "messages": raw_messages}
        raw = json.dumps(data).encode("utf-8")

        messages, skipped = parse_lobehub(raw)

        assert len(messages) == MAX_IMPORT_MESSAGES


# ── Swipe / regen_group merge tests ──────────────────────────────


class TestSwipeMerge:
    @pytest.mark.asyncio
    async def test_swipes_create_regen_group(self):
        """Imported swipes produce active + inactive messages with shared regen_group_id."""
        from app.services.chat_import import merge_into_conversation, ImportedMessage

        ts = datetime(2026, 2, 7, 2, 0, 0, tzinfo=timezone.utc)

        # Empty conversation
        empty_result = make_messages_result([])

        db = AsyncMock()
        db.add = MagicMock()
        db.commit = AsyncMock()
        db.execute = AsyncMock(
            side_effect=[make_scalar_result(CONV_ID), empty_result]
        )

        imported = [
            ImportedMessage(
                role="assistant",
                content="Active response",
                created_at=ts,
                swipe_alternatives=["Alt 1", "Alt 2"],
            ),
        ]

        result = await merge_into_conversation(db, CONV_ID, USER_ID, imported)

        # 1 active + 2 alternatives = 3
        assert result["imported_count"] == 3

        added = [call[0][0] for call in db.add.call_args_list]
        assert len(added) == 3

        # Active message
        active = [m for m in added if m.is_active]
        inactive = [m for m in added if not m.is_active]

        assert len(active) == 1
        assert len(inactive) == 2
        assert active[0].content == "Active response"
        assert {m.content for m in inactive} == {"Alt 1", "Alt 2"}

        # All share the same regen_group_id
        group_ids = {m.regen_group_id for m in added}
        assert len(group_ids) == 1
        assert None not in group_ids

        # Inactive messages share parent_id with active
        for m in inactive:
            assert m.parent_id == active[0].parent_id
