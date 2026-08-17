from __future__ import annotations

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy.dialects import postgresql

from app.exceptions import NotFoundError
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


def _make_scalar_one_or_none_result(value):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=value)
    return result


@pytest.mark.asyncio
async def test_table_fill_context_uses_recent_effective_branch_messages(mock_db):
    newest = make_message(role="assistant", content="Newest")
    oldest = make_message(role="user", content="Oldest")
    mock_db.execute = AsyncMock(return_value=_make_scalars_result([newest, oldest]))

    messages = await table_fill_module._load_effective_table_fill_messages(
        mock_db,
        USER_ID,
        CONV_ID,
        3,
    )

    assert messages == [
        {"role": "user", "content": "Oldest"},
        {"role": "assistant", "content": "Newest"},
    ]
    query = mock_db.execute.await_args.args[0]
    sql = str(query.compile(dialect=postgresql.dialect()))
    assert "WITH RECURSIVE effective_active_messages" in sql
    assert "conversations.active_message_id = chat_messages.id" in sql
    assert "(chat_messages.deleted_at IS NOT NULL) = false" in sql
    assert "chat_messages_1.id = effective_active_messages.parent_id" in sql
    assert "chat_messages_1.conversation_id = %(conversation_id_" in sql
    assert "chat_messages.id = effective_active_messages.id" in sql
    assert "conversations.user_id = %(user_id_1)s::UUID" in sql
    assert "conversations.status" not in sql
    assert "ORDER BY chat_messages.created_at DESC" in sql
    assert "LIMIT %(param_1)s" in sql


@pytest.mark.asyncio
async def test_auto_fill_count_uses_effective_branch_before_timestamp_filter(mock_db):
    mock_db.execute = AsyncMock(return_value=_make_scalar_result(2))
    since = datetime(2026, 1, 2, tzinfo=timezone.utc)

    count = await table_fill_module._count_messages_since(
        mock_db,
        USER_ID,
        CONV_ID,
        since,
    )

    assert count == 2
    query = mock_db.execute.await_args.args[0]
    sql = str(query.compile(dialect=postgresql.dialect()))
    assert "WITH RECURSIVE effective_active_messages" in sql
    assert "conversations.active_message_id = chat_messages.id" in sql
    assert "(chat_messages.deleted_at IS NOT NULL) = false" in sql
    assert "chat_messages_1.id = effective_active_messages.parent_id" in sql
    assert "chat_messages.id = effective_active_messages.id" in sql
    assert "conversations.user_id = %(user_id_1)s::UUID" in sql
    cte_sql, count_sql = sql.split("SELECT count(*)", maxsplit=1)
    assert "chat_messages.created_at" not in cte_sql
    assert "chat_messages.created_at >" in count_sql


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
async def test_upsert_auto_fill_config_accepts_unset_scheme_references(mock_db):
    config = MagicMock()
    mock_db.execute = AsyncMock(
        side_effect=[MagicMock(), _make_scalar_one_or_none_result(config)]
    )

    result = await table_fill_module.upsert_auto_fill_config(
        mock_db,
        USER_ID,
        CHAR_ID,
        scheme_id=None,
        table_scheme_id=None,
    )

    assert result is config
    assert mock_db.execute.await_count == 2
    mock_db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_upsert_auto_fill_config_accepts_owned_scheme_references(mock_db):
    scheme_id = uuid.uuid4()
    table_scheme_id = uuid.uuid4()
    config = MagicMock()
    mock_db.execute = AsyncMock(
        side_effect=[
            _make_scalar_one_or_none_result(MagicMock()),
            _make_scalar_one_or_none_result(MagicMock()),
            MagicMock(),
            _make_scalar_one_or_none_result(config),
        ]
    )

    result = await table_fill_module.upsert_auto_fill_config(
        mock_db,
        USER_ID,
        CHAR_ID,
        scheme_id=scheme_id,
        table_scheme_id=table_scheme_id,
    )

    assert result is config
    assert mock_db.execute.await_count == 4
    fill_scheme_query = mock_db.execute.await_args_list[0].args[0].compile(
        dialect=postgresql.dialect()
    )
    table_scheme_query = mock_db.execute.await_args_list[1].args[0].compile(
        dialect=postgresql.dialect()
    )
    fill_scheme_sql = str(fill_scheme_query)
    table_scheme_sql = str(table_scheme_query)
    assert "table_fill_schemes.id" in fill_scheme_sql
    assert "table_fill_schemes.user_id" in fill_scheme_sql
    assert "table_schemes.id" in table_scheme_sql
    assert "table_schemes.user_id" in table_scheme_sql
    assert scheme_id in fill_scheme_query.params.values()
    assert USER_ID in fill_scheme_query.params.values()
    assert table_scheme_id in table_scheme_query.params.values()
    assert USER_ID in table_scheme_query.params.values()
    mock_db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_upsert_auto_fill_config_rejects_unowned_fill_scheme_before_write(mock_db):
    mock_db.execute = AsyncMock(return_value=_make_scalar_one_or_none_result(None))

    with pytest.raises(NotFoundError, match="Scheme not found"):
        await table_fill_module.upsert_auto_fill_config(
            mock_db,
            USER_ID,
            CHAR_ID,
            scheme_id=uuid.uuid4(),
            table_scheme_id=uuid.uuid4(),
        )

    assert mock_db.execute.await_count == 1
    query_sql = str(
        mock_db.execute.await_args.args[0].compile(dialect=postgresql.dialect())
    )
    assert "table_fill_schemes.id" in query_sql
    assert "table_fill_schemes.user_id" in query_sql
    assert "INSERT INTO auto_fill_configs" not in query_sql
    mock_db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_upsert_auto_fill_config_rejects_unowned_table_scheme_before_write(mock_db):
    mock_db.execute = AsyncMock(
        side_effect=[
            _make_scalar_one_or_none_result(MagicMock()),
            _make_scalar_one_or_none_result(None),
        ]
    )

    with pytest.raises(NotFoundError, match="Table scheme not found"):
        await table_fill_module.upsert_auto_fill_config(
            mock_db,
            USER_ID,
            CHAR_ID,
            scheme_id=uuid.uuid4(),
            table_scheme_id=uuid.uuid4(),
        )

    assert mock_db.execute.await_count == 2
    query_sql = str(
        mock_db.execute.await_args_list[1].args[0].compile(
            dialect=postgresql.dialect()
        )
    )
    assert "table_schemes.id" in query_sql
    assert "table_schemes.user_id" in query_sql
    assert all(
        "INSERT INTO auto_fill_configs"
        not in str(call.args[0].compile(dialect=postgresql.dialect()))
        for call in mock_db.execute.await_args_list
    )
    mock_db.commit.assert_not_awaited()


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
    captured_source_message_ids: list[str] | None = None
    captured_audit_source: str | None = None
    captured_audit_change_patch: dict | None = None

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
        audit_source=None,
        audit_change_patch=None,
    ):
        nonlocal captured_source_message_ids, captured_audit_source
        nonlocal captured_audit_change_patch
        captured_typed_fields.update(typed_fields or {})
        captured_source_message_ids = source_message_ids
        captured_audit_source = audit_source
        captured_audit_change_patch = audit_change_patch
        record = MagicMock()
        record.id = uuid.uuid4()
        return record

    monkeypatch.setattr(table_fill_module, "get_model_class", lambda *_args, **_kwargs: object)
    monkeypatch.setattr(table_fill_module, "create_record", _fake_create_record)
    monkeypatch.setattr(table_fill_module, "rust_candidate_write_enabled", lambda: False)
    rust_apply = AsyncMock(
        side_effect=AssertionError("Rust apply should not run outside candidate_write mode")
    )
    monkeypatch.setattr(table_fill_module, "apply_candidate_memory_table_fill_instructions", rust_apply)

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
    assert captured_source_message_ids == [str(msg_start.id), str(msg_end.id)]
    assert captured_audit_source == "ai_table_fill"
    assert captured_audit_change_patch == {
        "op": "insert",
        "data": {"content": {"summary": "聊天摘要"}},
    }
    source_query, first_position_query, last_position_query = [
        call.args[0] for call in mock_db.execute.await_args_list
    ]
    source_sql = str(source_query.compile(dialect=postgresql.dialect()))
    assert "WITH RECURSIVE effective_active_messages" in source_sql
    assert "conversations.user_id" in source_sql
    assert "conversations.character_id" in source_sql
    assert "conversations.status" not in source_sql
    assert "chat_messages.id = effective_active_messages.id" in source_sql
    assert "chat_messages.conversation_id = effective_active_messages.conversation_id" in source_sql
    assert "ORDER BY chat_messages.created_at, chat_messages.id" in source_sql
    assert "LIMIT" not in source_sql
    for position_query in (first_position_query, last_position_query):
        position_sql = str(position_query.compile(dialect=postgresql.dialect()))
        assert "WITH RECURSIVE effective_active_messages" in position_sql
        assert "chat_messages_1.id = effective_active_messages.parent_id" in position_sql
        cte_sql, count_sql = position_sql.split("SELECT count(chat_messages.id)", maxsplit=1)
        assert "chat_messages.created_at" not in cte_sql
        assert "(chat_messages.created_at, chat_messages.id) <=" in count_sql
    rust_apply.assert_not_awaited()


@pytest.mark.asyncio
async def test_chat_summary_source_context_rejects_mixed_effective_conversations(mock_db):
    first = make_message(
        id=uuid.uuid4(),
        conversation_id=CONV_ID,
        created_at=datetime(2026, 1, 1, 10, 0, tzinfo=timezone.utc),
    )
    second = make_message(
        id=uuid.uuid4(),
        conversation_id=uuid.uuid4(),
        created_at=datetime(2026, 1, 1, 10, 1, tzinfo=timezone.utc),
    )
    mock_db.execute = AsyncMock(return_value=_make_scalars_result([first, second]))

    with pytest.raises(
        ValueError,
        match="source_message_ids must belong to one effective conversation",
    ):
        await table_fill_module._build_chat_summary_source_context(
            mock_db,
            USER_ID,
            CHAR_ID,
            [str(first.id), str(second.id)],
        )

    assert mock_db.execute.await_count == 1


@pytest.mark.asyncio
async def test_chat_summary_source_context_drops_ineffective_sources(mock_db):
    mock_db.execute = AsyncMock(return_value=_make_scalars_result([]))

    source_ids, metadata = await table_fill_module._build_chat_summary_source_context(
        mock_db,
        USER_ID,
        CHAR_ID,
        [str(uuid.uuid4())],
        CONV_ID,
    )

    assert source_ids == []
    assert metadata == {}
    assert mock_db.execute.await_count == 1


@pytest.mark.asyncio
async def test_apply_fill_update_forwards_effective_audit_provenance(monkeypatch, mock_db):
    source_message_id = uuid.uuid4()
    record_id = uuid.uuid4()
    existing = MagicMock()
    existing.content = {"title": "Old"}
    existing.source_message_ids = [str(uuid.uuid4())]
    updated = MagicMock()
    updated.id = record_id
    normalize_context = AsyncMock(
        return_value=([str(source_message_id)], {})
    )
    update_record = AsyncMock(return_value=updated)

    monkeypatch.setattr(
        table_fill_module,
        "_build_chat_summary_source_context",
        normalize_context,
    )
    monkeypatch.setattr(table_fill_module, "rust_candidate_write_enabled", lambda: False)
    monkeypatch.setattr(table_fill_module, "get_model_class", lambda *_args: object)
    monkeypatch.setattr(table_fill_module, "get_record", AsyncMock(return_value=existing))
    monkeypatch.setattr(table_fill_module, "user_update_record", update_record)

    result = await table_fill_module.apply_fill_instructions(
        mock_db,
        USER_ID,
        CHAR_ID,
        [
            TableFillInstruction(
                op="update",
                table="tasks",
                record_id=record_id,
                data={"content": {"title": "New"}},
            )
        ],
        source_message_ids=[str(source_message_id)],
        conversation_id=CONV_ID,
    )

    assert result.results[0].success is True
    assert existing.source_message_ids[-1] == str(source_message_id)
    assert update_record.await_args.kwargs["audit_source"] == "ai_table_fill"
    assert update_record.await_args.kwargs["source_message_ids"] == [
        str(source_message_id)
    ]


@pytest.mark.asyncio
async def test_apply_fill_delete_forwards_effective_audit_provenance(monkeypatch, mock_db):
    source_message_id = uuid.uuid4()
    record_id = uuid.uuid4()
    normalize_context = AsyncMock(return_value=([str(source_message_id)], {}))
    delete_record = AsyncMock(return_value=True)

    monkeypatch.setattr(
        table_fill_module,
        "_build_chat_summary_source_context",
        normalize_context,
    )
    monkeypatch.setattr(table_fill_module, "rust_candidate_write_enabled", lambda: False)
    monkeypatch.setattr(table_fill_module, "get_model_class", lambda *_args: object)
    monkeypatch.setattr(table_fill_module, "delete_record", delete_record)

    result = await table_fill_module.apply_fill_instructions(
        mock_db,
        USER_ID,
        CHAR_ID,
        [
            TableFillInstruction(
                op="delete",
                table="tasks",
                record_id=record_id,
            )
        ],
        source_message_ids=[str(source_message_id)],
        conversation_id=CONV_ID,
    )

    assert result.results[0].success is True
    assert delete_record.await_args.args == (
        mock_db,
        object,
        record_id,
        USER_ID,
        "tasks",
    )
    assert delete_record.await_args.kwargs == {
        "audit_source": "ai_table_fill",
        "audit_change_patch": {"op": "delete"},
        "source_message_ids": [str(source_message_id)],
    }


@pytest.mark.asyncio
async def test_apply_fill_instructions_candidate_write_uses_rust_apply_primitive(
    monkeypatch, mock_db
):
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
    created_record_id = uuid.uuid4()

    mock_db.execute = AsyncMock(side_effect=[
        _make_scalars_result([msg_start, msg_end]),
        _make_scalar_result(3),
        _make_scalar_result(4),
    ])
    rust_apply = AsyncMock(
        return_value={
            "results": [
                {
                    "index": 0,
                    "success": True,
                    "record_id": str(created_record_id),
                    "error": None,
                }
            ],
            "runtime_owner": "rust candidate primitive only",
            "stop_line": "production owner remains Python",
        }
    )

    monkeypatch.setattr(table_fill_module, "rust_candidate_write_enabled", lambda: True)
    monkeypatch.setattr(table_fill_module, "apply_candidate_memory_table_fill_instructions", rust_apply)
    monkeypatch.setattr(
        table_fill_module,
        "create_record",
        AsyncMock(side_effect=AssertionError("Python create_record should not run in candidate mode")),
    )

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

    rust_apply.assert_awaited_once()
    rust_call = rust_apply.await_args.kwargs
    assert rust_call["user_id"] == USER_ID
    assert rust_call["character_id"] == CHAR_ID
    assert rust_call["source_message_ids"] == [msg_start.id, msg_end.id]
    assert rust_call["chat_summary_metadata"]["conversation_id"] == CONV_ID
    assert rust_call["chat_summary_metadata"]["message_id_start"] == msg_start.id
    assert rust_call["chat_summary_metadata"]["message_id_end"] == msg_end.id
    assert rust_call["chat_summary_metadata"]["turn_start"] == 2
    assert rust_call["chat_summary_metadata"]["turn_end"] == 2
    assert rust_call["chat_summary_metadata"]["source_date"] == msg_end.created_at
    assert rust_call["instructions"] == [
        {
            "op": "insert",
            "table": "chat_summaries",
            "record_id": None,
            "data": {"content": {"summary": "聊天摘要"}},
        }
    ]
    assert len(result.results) == 1
    assert result.results[0].success is True
    assert result.results[0].record_id == created_record_id


@pytest.mark.asyncio
async def test_apply_fill_instructions_candidate_write_rejects_malformed_rust_apply_result(
    monkeypatch, mock_db
):
    rust_apply = AsyncMock(
        return_value={
            "runtime_owner": "rust candidate primitive only",
            "stop_line": "production owner remains Python",
        }
    )

    monkeypatch.setattr(table_fill_module, "rust_candidate_write_enabled", lambda: True)
    monkeypatch.setattr(table_fill_module, "apply_candidate_memory_table_fill_instructions", rust_apply)

    with pytest.raises(
        table_fill_module.CandidateWriteClientError,
        match="Rust table-fill apply endpoint returned invalid results",
    ):
        await table_fill_module.apply_fill_instructions(
            mock_db,
            USER_ID,
            CHAR_ID,
            [
                TableFillInstruction(
                    op="insert",
                    table="custom_notes",
                    data={"content": {"title": "Call Alice"}},
                )
            ],
            source_message_ids=None,
        )

    rust_apply.assert_awaited_once()


@pytest.mark.asyncio
async def test_apply_fill_instructions_candidate_write_runs_rust_embedding_for_vectorized_tables(
    monkeypatch, mock_db
):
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
    record_id = uuid.uuid4()
    mock_db.execute = AsyncMock(side_effect=[
        _make_scalars_result([msg_start, msg_end]),
        _make_scalar_result(3),
        _make_scalar_result(4),
    ])
    rust_apply = AsyncMock(
        return_value={
            "results": [
                {
                    "index": 0,
                    "success": True,
                    "record_id": str(record_id),
                    "error": None,
                    "typed_fields": {"title": "Call Alice", "status": "done"},
                }
            ],
            "runtime_owner": "rust candidate primitive only",
            "stop_line": "production owner remains Python",
        }
    )
    rust_embedding = AsyncMock(
        return_value={
            "results": [
                {
                    "index": 0,
                    "table": "tasks",
                    "record_id": str(record_id),
                    "status": "embedded",
                    "embedding_dim": 2,
                    "token_usage_recorded": True,
                    "embedding_written": True,
                    "error": None,
                    "warnings": [],
                }
            ],
            "runtime_owner": "rust candidate primitive only",
            "stop_line": "production owner remains Python",
        }
    )

    monkeypatch.setattr(table_fill_module, "rust_candidate_write_enabled", lambda: True)
    monkeypatch.setattr(table_fill_module, "apply_candidate_memory_table_fill_instructions", rust_apply)
    monkeypatch.setattr(table_fill_module, "apply_candidate_memory_table_fill_embeddings", rust_embedding)
    monkeypatch.setattr(
        table_fill_module,
        "create_record",
        AsyncMock(side_effect=AssertionError("Python create_record should not run in candidate mode")),
    )

    result = await table_fill_module.apply_fill_instructions(
        mock_db,
        USER_ID,
        CHAR_ID,
        [
            TableFillInstruction(
                op="insert",
                table="tasks",
                data={"content": {"task_code": "Call Alice", "status": "done"}},
            )
        ],
        source_message_ids=[str(msg_start.id), str(msg_end.id)],
    )

    rust_apply.assert_awaited_once()
    rust_embedding.assert_awaited_once_with(
        user_id=USER_ID,
        character_id=CHAR_ID,
        conversation_id=CONV_ID,
        candidates=[
            {
                "index": 0,
                "op": "insert",
                "table": "tasks",
                "record_id": record_id,
                "typed_fields": {"title": "Call Alice", "status": "done"},
            }
        ],
    )
    assert result.results[0].success is True
    assert result.results[0].record_id == record_id


@pytest.mark.asyncio
async def test_apply_fill_instructions_candidate_write_keeps_vectorized_tables_on_python_without_embedding_context(
    monkeypatch, mock_db
):
    record_id = uuid.uuid4()
    created_record = MagicMock()
    created_record.id = record_id
    create_record = AsyncMock(return_value=created_record)
    rust_apply = AsyncMock(
        side_effect=AssertionError("Rust apply should wait for embedding attribution context")
    )
    rust_embedding = AsyncMock(
        side_effect=AssertionError("Rust embedding should wait for embedding attribution context")
    )

    monkeypatch.setattr(table_fill_module, "rust_candidate_write_enabled", lambda: True)
    monkeypatch.setattr(table_fill_module, "apply_candidate_memory_table_fill_instructions", rust_apply)
    monkeypatch.setattr(table_fill_module, "apply_candidate_memory_table_fill_embeddings", rust_embedding)
    monkeypatch.setattr(table_fill_module, "get_model_class", lambda *_args, **_kwargs: object)
    monkeypatch.setattr(table_fill_module, "create_record", create_record)
    monkeypatch.setattr(table_fill_module, "_write_audit_log", AsyncMock(return_value=None))

    result = await table_fill_module.apply_fill_instructions(
        mock_db,
        USER_ID,
        CHAR_ID,
        [
            TableFillInstruction(
                op="insert",
                table="tasks",
                data={"content": {"task_code": "Call Alice", "status": "done"}},
            )
        ],
        source_message_ids=None,
    )

    rust_apply.assert_not_awaited()
    rust_embedding.assert_not_awaited()
    create_record.assert_awaited_once()
    assert result.results[0].success is True
    assert result.results[0].record_id == record_id


@pytest.mark.asyncio
async def test_generate_fill_instructions_candidate_write_uses_rust_text_generate(
    monkeypatch, mock_db
):
    character = make_message()
    character.name = "Ava"

    scheme_record = MagicMock()
    scheme_record.tables = {
        "tasks": {
            "columns": [
                {"key": "title", "typed_field": "title"},
                {"key": "status", "typed_field": "status"},
            ]
        }
    }
    scheme_record.id = uuid.uuid4()

    async def _fake_ensure_default_scheme(*args, **kwargs):
        return scheme_record

    async def _fake_list_records(*args, **kwargs):
        return []

    async def _fake_load_user_profile_context(*args, **kwargs):
        return None

    resolve_model = AsyncMock(
        side_effect=AssertionError("ModelPolicy.resolve should not run in candidate_write mode")
    )
    rust_generate = AsyncMock(
        return_value={
            "provider": "openai",
            "model": "gpt-5-mini",
            "content": '<tableEdit>insertRow(0, {"0":"补记事项","1":"todo"})</tableEdit>',
            "prompt_tokens": 10,
            "cache_write_prompt_tokens": 0,
            "cache_read_prompt_tokens": 0,
            "completion_tokens": 12,
            "total_tokens": 22,
            "estimated_cost": 0.0,
        }
    )
    rust_parse = AsyncMock(
        return_value={
            "parsed": {
                "thought": "sync",
                "response_format": "coat",
                "instructions": [
                    {
                        "op": "insert",
                        "table": "tasks",
                        "record_id": None,
                        "data": {
                            "title": "补记事项",
                            "status": "todo",
                            "content": {},
                        },
                    }
                ],
                "skipped": [],
                "stop_line": "parser stop-line",
            },
            "apply_request": {"instructions": []},
            "runtime_owner": "rust parser/assembler only; Python production owner remains",
            "stop_line": "candidate parse stop-line",
        }
    )
    safe_record_usage = AsyncMock(
        side_effect=AssertionError(
            "Rust text-generate records table_fill token usage in candidate_write mode"
        )
    )

    mock_db.execute = AsyncMock(
        side_effect=[
            _make_scalar_one_or_none_result(None),  # conversation user_profile_id lookup
            _make_scalar_one_or_none_result(character),  # character lookup
        ]
    )

    monkeypatch.setattr(table_fill_module, "ensure_default_scheme", _fake_ensure_default_scheme)
    monkeypatch.setattr(table_fill_module, "list_records", _fake_list_records)
    monkeypatch.setattr(
        table_fill_module,
        "load_user_profile_context",
        _fake_load_user_profile_context,
    )
    monkeypatch.setattr(table_fill_module, "rust_candidate_write_enabled", lambda: True)
    monkeypatch.setattr(table_fill_module, "generate_candidate_text", rust_generate)
    monkeypatch.setattr(table_fill_module, "parse_candidate_memory_table_fill_response", rust_parse)
    monkeypatch.setattr(table_fill_module, "safe_record_usage", safe_record_usage)
    monkeypatch.setattr(table_fill_module.ModelPolicy, "resolve", resolve_model)

    result = await table_fill_module.generate_fill_instructions(
        mock_db,
        USER_ID,
        CHAR_ID,
        conversation_id=CONV_ID,
        table_names=["tasks"],
        messages_override=[{"role": "user", "content": "帮我把待办补齐"}],
    )

    resolve_model.assert_not_awaited()
    rust_generate.assert_awaited_once()
    rust_call = rust_generate.await_args.kwargs
    assert rust_call["user_id"] == USER_ID
    assert rust_call["conversation_id"] == CONV_ID
    assert rust_call["task_type"] == "table_fill"
    assert rust_call["temperature"] == table_fill_module.DEFAULT_SCHEME_TEMPERATURE
    assert rust_call["max_tokens"] == table_fill_module.DEFAULT_TABLE_FILL_MAX_TOKENS
    assert "[system]" in rust_call["prompt"]
    assert "[user]" in rust_call["prompt"]

    rust_parse.assert_awaited_once()
    parse_call = rust_parse.await_args.kwargs
    assert parse_call["user_id"] == USER_ID
    assert parse_call["character_id"] == CHAR_ID
    assert parse_call["content"] == rust_generate.return_value["content"]
    assert "tasks" in parse_call["context"]["valid_tables"]
    assert "events" in parse_call["context"]["valid_tables"]
    assert parse_call["context"]["table_index_map"] == {"0": "tasks"}
    assert parse_call["context"]["column_maps"]["tasks"] == [
        {"key": "title", "typed_field": "title"},
        {"key": "status", "typed_field": "status"},
    ]

    safe_record_usage.assert_not_awaited()
    assert result.thought == "sync"
    assert len(result.instructions) == 1
    assert result.instructions[0].table == "tasks"
    assert result.instructions[0].op == "insert"


@pytest.mark.asyncio
async def test_generate_fill_instructions_missing_character_keeps_legacy_detail_when_candidate_write_disabled(
    monkeypatch, mock_db
):
    scheme_record = MagicMock()
    scheme_record.tables = {"tasks": {"columns": []}}
    scheme_record.id = uuid.uuid4()

    async def _fake_ensure_default_scheme(*args, **kwargs):
        return scheme_record

    async def _fake_list_records(*args, **kwargs):
        return []

    mock_db.execute = AsyncMock(
        side_effect=[
            _make_scalar_one_or_none_result(None),  # conversation user_profile_id lookup
            _make_scalar_one_or_none_result(None),  # character lookup
        ]
    )

    monkeypatch.setattr(table_fill_module, "ensure_default_scheme", _fake_ensure_default_scheme)
    monkeypatch.setattr(table_fill_module, "list_records", _fake_list_records)
    monkeypatch.setattr(table_fill_module, "rust_candidate_write_enabled", lambda: False)

    with pytest.raises(ValueError, match="Ai Character not found"):
        await table_fill_module.generate_fill_instructions(
            mock_db,
            USER_ID,
            CHAR_ID,
            conversation_id=CONV_ID,
            table_names=["tasks"],
            messages_override=[{"role": "user", "content": "帮我填表"}],
        )


@pytest.mark.asyncio
async def test_generate_fill_instructions_missing_character_uses_rust_detail_when_candidate_write_enabled(
    monkeypatch, mock_db
):
    scheme_record = MagicMock()
    scheme_record.tables = {"tasks": {"columns": []}}
    scheme_record.id = uuid.uuid4()

    async def _fake_ensure_default_scheme(*args, **kwargs):
        return scheme_record

    async def _fake_list_records(*args, **kwargs):
        return []

    materialize = AsyncMock(return_value={"status_code": 404, "detail": "Ai Character not found"})
    mock_db.execute = AsyncMock(
        side_effect=[
            _make_scalar_one_or_none_result(None),  # conversation user_profile_id lookup
            _make_scalar_one_or_none_result(None),  # character lookup
        ]
    )

    monkeypatch.setattr(table_fill_module, "ensure_default_scheme", _fake_ensure_default_scheme)
    monkeypatch.setattr(table_fill_module, "list_records", _fake_list_records)
    monkeypatch.setattr(table_fill_module, "rust_candidate_write_enabled", lambda: True)
    monkeypatch.setattr(
        table_fill_module,
        "materialize_candidate_character_not_found_detail",
        materialize,
    )

    with pytest.raises(ValueError, match="Ai Character not found"):
        await table_fill_module.generate_fill_instructions(
            mock_db,
            USER_ID,
            CHAR_ID,
            conversation_id=CONV_ID,
            table_names=["tasks"],
            messages_override=[{"role": "user", "content": "帮我填表"}],
        )

    materialize.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_generate_fill_instructions_missing_character_rejects_invalid_rust_payload(
    monkeypatch, mock_db
):
    scheme_record = MagicMock()
    scheme_record.tables = {"tasks": {"columns": []}}
    scheme_record.id = uuid.uuid4()

    async def _fake_ensure_default_scheme(*args, **kwargs):
        return scheme_record

    async def _fake_list_records(*args, **kwargs):
        return []

    mock_db.execute = AsyncMock(
        side_effect=[
            _make_scalar_one_or_none_result(None),  # conversation user_profile_id lookup
            _make_scalar_one_or_none_result(None),  # character lookup
        ]
    )

    monkeypatch.setattr(table_fill_module, "ensure_default_scheme", _fake_ensure_default_scheme)
    monkeypatch.setattr(table_fill_module, "list_records", _fake_list_records)
    monkeypatch.setattr(table_fill_module, "rust_candidate_write_enabled", lambda: True)
    monkeypatch.setattr(
        table_fill_module,
        "materialize_candidate_character_not_found_detail",
        AsyncMock(return_value={"status_code": None, "detail": 404}),
    )

    with pytest.raises(
        table_fill_module.CandidateWriteClientError,
        match="Rust character not-found response validation failed",
    ):
        await table_fill_module.generate_fill_instructions(
            mock_db,
            USER_ID,
            CHAR_ID,
            conversation_id=CONV_ID,
            table_names=["tasks"],
            messages_override=[{"role": "user", "content": "帮我填表"}],
        )


@pytest.mark.asyncio
async def test_generate_fill_instructions_missing_scheme_keeps_legacy_detail_when_candidate_write_disabled(
    monkeypatch, mock_db
):
    character = make_message()
    character.name = "Ava"
    missing_scheme_id = uuid.uuid4()
    scheme_record = MagicMock()
    scheme_record.tables = {"tasks": {"columns": []}}
    scheme_record.id = uuid.uuid4()

    async def _fake_ensure_default_scheme(*args, **kwargs):
        return scheme_record

    async def _fake_list_records(*args, **kwargs):
        return []

    async def _fake_get_table_fill_scheme(*args, **kwargs):
        return None

    mock_db.execute = AsyncMock(
        side_effect=[
            _make_scalar_one_or_none_result(None),  # conversation user_profile_id lookup
            _make_scalar_one_or_none_result(character),  # character lookup
        ]
    )

    monkeypatch.setattr(table_fill_module, "ensure_default_scheme", _fake_ensure_default_scheme)
    monkeypatch.setattr(table_fill_module, "list_records", _fake_list_records)
    monkeypatch.setattr(table_fill_module, "get_table_fill_scheme", _fake_get_table_fill_scheme)
    monkeypatch.setattr(table_fill_module, "rust_candidate_write_enabled", lambda: False)

    with pytest.raises(ValueError, match="Scheme not found"):
        await table_fill_module.generate_fill_instructions(
            mock_db,
            USER_ID,
            CHAR_ID,
            conversation_id=CONV_ID,
            table_names=["tasks"],
            scheme_id=missing_scheme_id,
            messages_override=[{"role": "user", "content": "帮我填表"}],
        )


@pytest.mark.asyncio
async def test_generate_fill_instructions_missing_scheme_uses_rust_detail_when_candidate_write_enabled(
    monkeypatch, mock_db
):
    character = make_message()
    character.name = "Ava"
    missing_scheme_id = uuid.uuid4()
    scheme_record = MagicMock()
    scheme_record.tables = {"tasks": {"columns": []}}
    scheme_record.id = uuid.uuid4()

    async def _fake_ensure_default_scheme(*args, **kwargs):
        return scheme_record

    async def _fake_list_records(*args, **kwargs):
        return []

    async def _fake_get_table_fill_scheme(*args, **kwargs):
        return None

    materialize = AsyncMock(return_value={"status_code": 404, "detail": "Scheme not found"})
    mock_db.execute = AsyncMock(
        side_effect=[
            _make_scalar_one_or_none_result(None),  # conversation user_profile_id lookup
            _make_scalar_one_or_none_result(character),  # character lookup
        ]
    )

    monkeypatch.setattr(table_fill_module, "ensure_default_scheme", _fake_ensure_default_scheme)
    monkeypatch.setattr(table_fill_module, "list_records", _fake_list_records)
    monkeypatch.setattr(table_fill_module, "get_table_fill_scheme", _fake_get_table_fill_scheme)
    monkeypatch.setattr(table_fill_module, "rust_candidate_write_enabled", lambda: True)
    monkeypatch.setattr(
        table_fill_module,
        "materialize_candidate_memory_table_fill_scheme_not_found_detail",
        materialize,
    )

    with pytest.raises(ValueError, match="Scheme not found"):
        await table_fill_module.generate_fill_instructions(
            mock_db,
            USER_ID,
            CHAR_ID,
            conversation_id=CONV_ID,
            table_names=["tasks"],
            scheme_id=missing_scheme_id,
            messages_override=[{"role": "user", "content": "帮我填表"}],
        )

    materialize.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_generate_fill_instructions_missing_scheme_rejects_invalid_rust_payload(
    monkeypatch, mock_db
):
    character = make_message()
    character.name = "Ava"
    missing_scheme_id = uuid.uuid4()
    scheme_record = MagicMock()
    scheme_record.tables = {"tasks": {"columns": []}}
    scheme_record.id = uuid.uuid4()

    async def _fake_ensure_default_scheme(*args, **kwargs):
        return scheme_record

    async def _fake_list_records(*args, **kwargs):
        return []

    async def _fake_get_table_fill_scheme(*args, **kwargs):
        return None

    mock_db.execute = AsyncMock(
        side_effect=[
            _make_scalar_one_or_none_result(None),  # conversation user_profile_id lookup
            _make_scalar_one_or_none_result(character),  # character lookup
        ]
    )

    monkeypatch.setattr(table_fill_module, "ensure_default_scheme", _fake_ensure_default_scheme)
    monkeypatch.setattr(table_fill_module, "list_records", _fake_list_records)
    monkeypatch.setattr(table_fill_module, "get_table_fill_scheme", _fake_get_table_fill_scheme)
    monkeypatch.setattr(table_fill_module, "rust_candidate_write_enabled", lambda: True)
    monkeypatch.setattr(
        table_fill_module,
        "materialize_candidate_memory_table_fill_scheme_not_found_detail",
        AsyncMock(return_value={"status_code": "404", "detail": None}),
    )

    with pytest.raises(
        table_fill_module.CandidateWriteClientError,
        match="Rust table-fill scheme not-found response validation failed",
    ):
        await table_fill_module.generate_fill_instructions(
            mock_db,
            USER_ID,
            CHAR_ID,
            conversation_id=CONV_ID,
            table_names=["tasks"],
            scheme_id=missing_scheme_id,
            messages_override=[{"role": "user", "content": "帮我填表"}],
        )
