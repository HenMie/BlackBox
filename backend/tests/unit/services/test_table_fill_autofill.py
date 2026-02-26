from __future__ import annotations

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.schemas.table_fill import TableFillInstruction
from app.services import table_fill as table_fill_module
from tests.conftest import CHAR_ID, CONV_ID, USER_ID, make_message


def _make_scalars_result(values):
    result = MagicMock()
    result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=values)))
    return result


def _make_scalar_result(value):
    result = MagicMock()
    result.scalar = MagicMock(return_value=value)
    return result


def test_normalize_chat_summaries_config_forces_enabled():
    config = {
        "chat_summaries": {"enabled": False, "context_depth": 5},
        "tasks": {"enabled": False},
    }

    normalized = table_fill_module._normalize_chat_summaries_config(config)

    assert normalized is not None
    assert normalized["chat_summaries"]["enabled"] is True
    assert normalized["chat_summaries"]["context_depth"] == 5
    assert normalized["tasks"]["enabled"] is False


@pytest.mark.asyncio
async def test_auto_fill_if_due_enforces_chat_summaries_enabled(monkeypatch, mock_db):
    config = MagicMock()
    config.enabled = True
    config.scheme_id = uuid.uuid4()
    config.table_scheme_id = None
    config.context_depth = 3
    config.update_frequency = 10
    config.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    config.table_configs = {
        "chat_summaries": {"enabled": False},
        "tasks": {"enabled": False},
    }

    async def _fake_get_auto_fill_config(*args, **kwargs):
        return config

    async def _fake_count_messages_since(*args, **kwargs):
        return 0

    monkeypatch.setattr(table_fill_module, "get_auto_fill_config", _fake_get_auto_fill_config)
    monkeypatch.setattr(table_fill_module, "_count_messages_since", _fake_count_messages_since)

    result = await table_fill_module.auto_fill_if_due(
        mock_db,
        USER_ID,
        CHAR_ID,
        CONV_ID,
        source_message_ids=None,
    )

    assert result is None
    assert config.table_configs["chat_summaries"]["enabled"] is True
    mock_db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_apply_fill_instructions_chat_summary_injects_metadata(monkeypatch, mock_db):
    msg_start = make_message(
        id=uuid.uuid4(),
        conversation_id=CONV_ID,
        role="user",
        created_at=datetime(2026, 1, 1, 10, 0, tzinfo=timezone.utc),
    )
    msg_end = make_message(
        id=uuid.uuid4(),
        conversation_id=CONV_ID,
        role="assistant",
        created_at=datetime(2026, 1, 1, 10, 1, tzinfo=timezone.utc),
    )

    mock_db.execute = AsyncMock(side_effect=[
        _make_scalars_result([msg_start, msg_end]),
        _make_scalar_result(3),
        _make_scalar_result(4),
    ])

    captured_typed_fields: dict = {}

    async def _fake_create_record(
        db,
        model_cls,
        user_id,
        character_id,
        content,
        table_name,
        *,
        typed_fields=None,
        source_message_ids=None,
    ):
        captured_typed_fields.update(typed_fields or {})
        record = MagicMock()
        record.id = uuid.uuid4()
        return record

    monkeypatch.setattr(table_fill_module, "get_model_class", lambda *_args, **_kwargs: object)
    monkeypatch.setattr(table_fill_module, "create_record", _fake_create_record)
    monkeypatch.setattr(table_fill_module, "_write_audit_log", AsyncMock(return_value=None))

    result = await table_fill_module.apply_fill_instructions(
        mock_db,
        USER_ID,
        CHAR_ID,
        [
            TableFillInstruction(
                op="insert",
                table="chat_summaries",
                data={"content": {"summary": "聊天摘要"}},
            )
        ],
        source_message_ids=[str(msg_start.id), str(msg_end.id)],
    )

    assert len(result.results) == 1
    assert result.results[0].success is True

    assert captured_typed_fields["conversation_id"] == CONV_ID
    assert captured_typed_fields["message_id_start"] == msg_start.id
    assert captured_typed_fields["message_id_end"] == msg_end.id
    assert captured_typed_fields["turn_start"] == 2
    assert captured_typed_fields["turn_end"] == 2
    assert captured_typed_fields["source_date"] == msg_end.created_at
