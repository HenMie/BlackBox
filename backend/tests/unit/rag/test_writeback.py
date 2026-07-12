from __future__ import annotations

import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy.dialects import postgresql

from tests.conftest import CONV_ID, USER_ID, CHAR_ID, make_message


class _SessionCtx:
    def __init__(self, db):
        self._db = db

    async def __aenter__(self):
        return self._db

    async def __aexit__(self, exc_type, exc, tb):
        return False


class _Chunk:
    def __init__(self, text: str, message_ids: list[str]):
        self.text = text
        self.metadata = {"message_ids": message_ids}

    def metadata_json(self) -> str:
        return "{}"


@pytest.mark.asyncio
async def test_load_effective_writeback_messages_scopes_owned_active_branch():
    from app.services.rag.writeback_source import load_effective_writeback_messages

    source_message_id = uuid.uuid4()
    message = make_message(id=source_message_id, conversation_id=CONV_ID)
    db = AsyncMock()
    result = MagicMock()
    result.scalars.return_value.all.return_value = [message]
    db.execute.return_value = result

    loaded = await load_effective_writeback_messages(
        db,
        user_id=USER_ID,
        character_id=CHAR_ID,
        conversation_id=CONV_ID,
        message_ids=[source_message_id],
    )

    assert loaded == [message]
    statement = db.execute.await_args.args[0]
    sql = str(statement.compile(dialect=postgresql.dialect()))
    assert "WITH RECURSIVE effective_active_messages" in sql
    assert "messages.parent_id IS NULL" in sql
    assert "messages.is_active = true" in sql
    assert "messages.is_deleted = false" in sql
    assert "messages_1.parent_id = effective_active_messages.id" in sql
    assert "messages_1.is_active = true" in sql
    assert "messages_1.is_deleted = false" in sql
    assert "JOIN effective_active_messages ON messages.id = effective_active_messages.id" in sql
    assert "JOIN conversations ON messages.conversation_id = conversations.id" in sql
    assert "conversations.id =" in sql
    assert "conversations.user_id =" in sql
    assert "conversations.character_id =" in sql
    assert "messages.role IN" in sql
    assert "conversations.status" not in sql
    assert "ORDER BY messages.created_at, messages.id" in sql


@pytest.mark.asyncio
async def test_memory_writeback_uses_only_effective_sources_for_chunks_and_auto_fill(monkeypatch):
    from app.services.rag import writeback as writeback_module

    effective_message_id = uuid.uuid4()
    inactive_message_id = uuid.uuid4()
    effective_message = make_message(
        id=effective_message_id,
        role="user",
        conversation_id=CONV_ID,
    )
    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    load_messages = AsyncMock(return_value=[effective_message])
    chunk_by_turns = MagicMock(
        return_value=[_Chunk("hello", [str(effective_message_id)])]
    )
    auto_fill = AsyncMock(return_value=None)

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_is_rebuild_in_progress", AsyncMock(return_value=False))
    monkeypatch.setattr(writeback_module, "load_effective_writeback_messages", load_messages)
    monkeypatch.setattr(writeback_module, "_resolve_profile_id", AsyncMock(return_value=None))
    monkeypatch.setattr(writeback_module, "_build_speaker_labels", AsyncMock(return_value={}))
    set_progress = AsyncMock()
    monkeypatch.setattr(writeback_module, "_set_progress", set_progress)
    monkeypatch.setattr(writeback_module, "chunk_by_turns", chunk_by_turns)
    monkeypatch.setattr(writeback_module, "embed_texts", AsyncMock(return_value=[[0.1, 0.2]]))
    monkeypatch.setattr(writeback_module, "run_compression", AsyncMock(return_value={"ok": True}))
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result = await writeback_module.memory_writeback_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[str(effective_message_id), str(inactive_message_id)],
    )

    assert result["status"] == "ok"
    load_messages.assert_awaited_once_with(
        db,
        user_id=USER_ID,
        character_id=CHAR_ID,
        conversation_id=CONV_ID,
        message_ids=[effective_message_id, inactive_message_id],
    )
    chunk_by_turns.assert_called_once_with([effective_message], speaker_labels={})
    auto_fill.assert_awaited_once_with(
        db,
        USER_ID,
        CHAR_ID,
        CONV_ID,
        source_message_ids=[str(effective_message_id)],
    )
    assert db.add.call_args.args[0].source_message_ids == [str(effective_message_id)]
    assert set_progress.await_count > 0
    assert all(
        call.args[1] == str(effective_message_id)
        for call in set_progress.await_args_list
    )


@pytest.fixture(autouse=True)
def _enable_python_writeback_fallback_gates(monkeypatch):
    """Most unit cases exercise the explicit Python rollback/fallback path."""
    from app.services.rag import writeback as writeback_module

    monkeypatch.setattr(
        writeback_module,
        "get_settings",
        lambda: MagicMock(
            PYTHON_MEMORY_WRITEBACK_WORKER_ENABLED=True,
            PYTHON_MEMORY_WRITEBACK_FINALIZE_WORKER_ENABLED=True,
        ),
    )


@pytest.mark.asyncio
async def test_memory_writeback_worker_disabled_skips_without_database(monkeypatch):
    from app.services.rag import writeback as writeback_module

    db = AsyncMock(side_effect=AssertionError("async_session should not run"))
    execute_writeback = AsyncMock(
        side_effect=AssertionError("Rust candidate execute should not run")
    )
    rebuild_check = AsyncMock(
        side_effect=AssertionError("_is_rebuild_in_progress should not run")
    )
    set_progress = AsyncMock(side_effect=AssertionError("_set_progress should not run"))

    monkeypatch.setattr(writeback_module, "get_settings", lambda: MagicMock(
        PYTHON_MEMORY_WRITEBACK_WORKER_ENABLED=False
    ))
    monkeypatch.setattr(writeback_module, "async_session", db)
    monkeypatch.setattr(writeback_module, "rust_candidate_write_enabled", lambda: True)
    monkeypatch.setattr(
        writeback_module,
        "execute_candidate_memory_writeback",
        execute_writeback,
    )
    monkeypatch.setattr(writeback_module, "_is_rebuild_in_progress", rebuild_check)
    monkeypatch.setattr(writeback_module, "_set_progress", set_progress)

    result = await writeback_module.memory_writeback_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[str(uuid.uuid4())],
    )

    assert result == {
        "status": "skipped",
        "reason": "python_memory_writeback_worker_disabled",
    }
    db.assert_not_called()
    execute_writeback.assert_not_awaited()
    rebuild_check.assert_not_awaited()
    set_progress.assert_not_awaited()


@pytest.mark.asyncio
async def test_memory_writeback_finalize_worker_disabled_skips_without_database(monkeypatch):
    from app.services.rag import writeback as writeback_module

    db = AsyncMock(side_effect=AssertionError("async_session should not run"))
    set_progress = AsyncMock(side_effect=AssertionError("_set_progress should not run"))
    finish_progress = AsyncMock(side_effect=AssertionError("_finish_progress should not run"))

    monkeypatch.setattr(writeback_module, "get_settings", lambda: MagicMock(
        PYTHON_MEMORY_WRITEBACK_WORKER_ENABLED=True,
        PYTHON_MEMORY_WRITEBACK_FINALIZE_WORKER_ENABLED=False,
    ))
    monkeypatch.setattr(writeback_module, "async_session", db)
    monkeypatch.setattr(writeback_module, "_set_progress", set_progress)
    monkeypatch.setattr(writeback_module, "_finish_progress", finish_progress)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[str(uuid.uuid4())],
        execute_result={"status": "ok", "chunks_stored": 1, "error": None},
    )

    assert result == {
        "status": "skipped",
        "reason": "python_memory_writeback_finalize_worker_disabled",
    }
    db.assert_not_called()
    set_progress.assert_not_awaited()
    finish_progress.assert_not_awaited()


@pytest.mark.asyncio
async def test_memory_writeback_execute_gate_disabled_does_not_disable_finalize_gate(monkeypatch):
    from app.services.rag import writeback as writeback_module

    source_msg_id = str(uuid.uuid4())
    progress_msg_id = str(uuid.uuid4())
    db = AsyncMock()
    set_progress = AsyncMock()
    finish_progress = AsyncMock()
    auto_fill = AsyncMock(return_value=None)

    monkeypatch.setattr(writeback_module, "get_settings", lambda: MagicMock(
        PYTHON_MEMORY_WRITEBACK_WORKER_ENABLED=False,
        PYTHON_MEMORY_WRITEBACK_FINALIZE_WORKER_ENABLED=True,
    ))
    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_set_progress", set_progress)
    monkeypatch.setattr(writeback_module, "_finish_progress", finish_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[source_msg_id],
        execute_result={
            "progress_message_id": progress_msg_id,
            "status": "ok",
            "chunks_stored": 1,
            "compression": None,
            "error": None,
        },
    )

    assert result == {
        "status": "ok",
        "chunks_stored": 1,
        "compression": None,
        "auto_fill": None,
    }
    auto_fill.assert_awaited_once_with(
        db,
        USER_ID,
        CHAR_ID,
        CONV_ID,
        source_message_ids=[source_msg_id],
    )
    set_progress.assert_any_await(str(USER_ID), progress_msg_id, "auto_filling", "running")
    finish_progress.assert_awaited_once_with(
        str(USER_ID),
        progress_msg_id,
        "completed",
        {"chunks_stored": 1},
    )


@pytest.mark.asyncio
async def test_memory_writeback_progress_uses_assistant_message_id(monkeypatch):
    from app.services.rag import writeback as writeback_module

    user_msg_id = str(uuid.uuid4())
    assistant_msg_id = str(uuid.uuid4())

    user_msg = make_message(id=uuid.UUID(user_msg_id), role="user", conversation_id=CONV_ID)
    assistant_msg = make_message(id=uuid.UUID(assistant_msg_id), role="assistant", conversation_id=CONV_ID)

    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    result = MagicMock()
    result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=[user_msg, assistant_msg])))
    db.execute = AsyncMock(return_value=result)

    progress_calls: list[tuple[str, str, str, dict | None]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status, detail))

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_is_rebuild_in_progress", AsyncMock(return_value=False))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr(
        writeback_module,
        "chunk_by_turns",
        lambda msgs, **kwargs: [_Chunk("hello", [user_msg_id, assistant_msg_id])],
    )
    monkeypatch.setattr(writeback_module, "embed_texts", AsyncMock(return_value=[[0.1, 0.2]]))
    monkeypatch.setattr(writeback_module, "run_compression", AsyncMock(return_value={"ok": True}))

    auto_fill = AsyncMock(return_value=None)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result_data = await writeback_module.memory_writeback_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[user_msg_id, assistant_msg_id],
    )

    assert result_data == {
        "status": "ok",
        "chunks_stored": 1,
        "compression": {"ok": True},
        "auto_fill": None,
    }
    assert progress_calls
    assert all(message_id == assistant_msg_id for message_id, _, _, _ in progress_calls)
    assert all(step != "summarizing" for _, step, _, _ in progress_calls)
    assert (assistant_msg_id, "auto_filling", "running", None) in progress_calls
    assert (
        assistant_msg_id,
        "auto_filling",
        "skipped",
        {"updated": False},
    ) in progress_calls
    assert (
        assistant_msg_id,
        "done",
        "completed",
        {"chunks_stored": 1},
    ) in progress_calls
    auto_fill.assert_awaited_once_with(
        db, USER_ID, CHAR_ID, CONV_ID, source_message_ids=[user_msg_id, assistant_msg_id]
    )


@pytest.mark.asyncio
async def test_memory_writeback_success_marks_auto_fill_completed_when_updated(monkeypatch):
    from app.services.rag import writeback as writeback_module

    user_msg_id = str(uuid.uuid4())
    assistant_msg_id = str(uuid.uuid4())

    user_msg = make_message(id=uuid.UUID(user_msg_id), role="user", conversation_id=CONV_ID)
    assistant_msg = make_message(id=uuid.UUID(assistant_msg_id), role="assistant", conversation_id=CONV_ID)

    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    result = MagicMock()
    result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=[user_msg, assistant_msg])))
    db.execute = AsyncMock(return_value=result)

    progress_calls: list[tuple[str, str, str, dict | None]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status, detail))

    auto_fill = AsyncMock(return_value={"thought": "done", "applied": 1})

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_is_rebuild_in_progress", AsyncMock(return_value=False))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr(
        writeback_module,
        "chunk_by_turns",
        lambda msgs, **kwargs: [_Chunk("hello", [user_msg_id, assistant_msg_id])],
    )
    monkeypatch.setattr(writeback_module, "embed_texts", AsyncMock(return_value=[[0.1, 0.2]]))
    monkeypatch.setattr(writeback_module, "run_compression", AsyncMock(return_value={"ok": True}))
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result_data = await writeback_module.memory_writeback_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[user_msg_id, assistant_msg_id],
    )

    assert result_data == {
        "status": "ok",
        "chunks_stored": 1,
        "compression": {"ok": True},
        "auto_fill": {"thought": "done", "applied": 1},
    }
    assert all(message_id == assistant_msg_id for message_id, _, _, _ in progress_calls)
    assert all(step != "summarizing" for _, step, _, _ in progress_calls)
    assert (assistant_msg_id, "auto_filling", "running", None) in progress_calls
    assert (
        assistant_msg_id,
        "auto_filling",
        "completed",
        {"updated": True},
    ) in progress_calls
    assert (
        assistant_msg_id,
        "done",
        "completed",
        {"chunks_stored": 1},
    ) in progress_calls
    auto_fill.assert_awaited_once_with(
        db, USER_ID, CHAR_ID, CONV_ID, source_message_ids=[user_msg_id, assistant_msg_id]
    )


@pytest.mark.asyncio
async def test_memory_writeback_embedding_error_sets_done_error(monkeypatch):
    from app.services.rag import writeback as writeback_module

    user_msg_id = str(uuid.uuid4())
    assistant_msg_id = str(uuid.uuid4())

    user_msg = make_message(id=uuid.UUID(user_msg_id), role="user", conversation_id=CONV_ID)
    assistant_msg = make_message(id=uuid.UUID(assistant_msg_id), role="assistant", conversation_id=CONV_ID)

    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    result = MagicMock()
    result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=[user_msg, assistant_msg])))
    db.execute = AsyncMock(return_value=result)

    progress_calls: list[tuple[str, str, str]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status))

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_is_rebuild_in_progress", AsyncMock(return_value=False))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr(
        writeback_module,
        "chunk_by_turns",
        lambda msgs, **kwargs: [_Chunk("hello", [user_msg_id, assistant_msg_id])],
    )
    monkeypatch.setattr(writeback_module, "embed_texts", AsyncMock(side_effect=RuntimeError("boom")))

    result_data = await writeback_module.memory_writeback_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[user_msg_id, assistant_msg_id],
    )

    assert result_data["status"] == "embedding_error"
    assert (assistant_msg_id, "embedding", "error") in progress_calls
    assert (assistant_msg_id, "done", "error") in progress_calls


@pytest.mark.asyncio
@pytest.mark.parametrize("actual_count", [1, 3])
async def test_memory_writeback_vector_count_mismatch_stops_before_storage(
    monkeypatch,
    actual_count: int,
):
    from app.services.rag import writeback as writeback_module

    message_id = uuid.uuid4()
    message = make_message(id=message_id, role="user", conversation_id=CONV_ID)
    db = AsyncMock()
    db.add = MagicMock()
    load_messages = AsyncMock(return_value=[message])
    chunks = [
        _Chunk("first", [str(message_id)]),
        _Chunk("second", [str(message_id)]),
    ]
    set_progress = AsyncMock()
    compression = AsyncMock(side_effect=AssertionError("compression should not run"))
    auto_fill = AsyncMock(side_effect=AssertionError("auto-fill should not run"))

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "rust_candidate_write_enabled", lambda: False)
    monkeypatch.setattr(writeback_module, "_is_rebuild_in_progress", AsyncMock(return_value=False))
    monkeypatch.setattr(writeback_module, "load_effective_writeback_messages", load_messages)
    monkeypatch.setattr(writeback_module, "_resolve_profile_id", AsyncMock(return_value=None))
    monkeypatch.setattr(writeback_module, "_build_speaker_labels", AsyncMock(return_value={}))
    monkeypatch.setattr(writeback_module, "_set_progress", set_progress)
    monkeypatch.setattr(writeback_module, "chunk_by_turns", lambda *_args, **_kwargs: chunks)
    monkeypatch.setattr(
        writeback_module,
        "embed_texts",
        AsyncMock(return_value=[[0.1, 0.2]] * actual_count),
    )
    monkeypatch.setattr(writeback_module, "run_compression", compression)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result = await writeback_module.memory_writeback_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[str(message_id)],
    )

    assert result == {
        "status": "embedding_error",
        "error": f"embedding_vector_count_mismatch: expected=2 actual={actual_count}",
    }
    db.add.assert_not_called()
    db.commit.assert_not_awaited()
    compression.assert_not_awaited()
    auto_fill.assert_not_awaited()
    progress_steps = [(call.args[2], call.args[3]) for call in set_progress.await_args_list]
    assert ("embedding", "error") in progress_steps
    assert ("done", "error") in progress_steps
    assert not any(step in {"storing", "compressing", "auto_filling"} for step, _ in progress_steps)


@pytest.mark.asyncio
async def test_memory_writeback_skips_loading_messages_when_rebuild_is_in_progress(monkeypatch):
    from app.services.rag import writeback as writeback_module

    assistant_msg_id = str(uuid.uuid4())

    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock(side_effect=AssertionError("message query should not run"))

    finish_progress = AsyncMock()
    set_progress = AsyncMock(side_effect=AssertionError("_set_progress should not run"))
    chunker = MagicMock(side_effect=AssertionError("chunk_by_turns should not run"))
    embed_texts = AsyncMock(side_effect=AssertionError("embed_texts should not run"))
    run_compression = AsyncMock(side_effect=AssertionError("run_compression should not run"))

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_is_rebuild_in_progress", AsyncMock(return_value=True))
    monkeypatch.setattr(writeback_module, "_finish_progress", finish_progress)
    monkeypatch.setattr(writeback_module, "_set_progress", set_progress)
    monkeypatch.setattr(writeback_module, "chunk_by_turns", chunker)
    monkeypatch.setattr(writeback_module, "embed_texts", embed_texts)
    monkeypatch.setattr(writeback_module, "run_compression", run_compression)

    result_data = await writeback_module.memory_writeback_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[assistant_msg_id],
    )

    assert result_data == {"status": "skipped_rebuild_in_progress"}
    finish_progress.assert_awaited_once_with(
        str(USER_ID),
        assistant_msg_id,
        "skipped",
        {"reason": "rebuild_in_progress"},
    )
    set_progress.assert_not_awaited()
    chunker.assert_not_called()
    embed_texts.assert_not_awaited()
    run_compression.assert_not_awaited()
    db.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_memory_writeback_skips_without_chunking_when_no_messages(monkeypatch):
    from app.services.rag import writeback as writeback_module

    user_msg_id = str(uuid.uuid4())
    assistant_msg_id = str(uuid.uuid4())

    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    result = MagicMock()
    result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=[])))
    db.execute = AsyncMock(return_value=result)

    finish_progress = AsyncMock()
    set_progress = AsyncMock(side_effect=AssertionError("_set_progress should not run"))
    chunker = MagicMock(side_effect=AssertionError("chunk_by_turns should not run"))
    embed_texts = AsyncMock(side_effect=AssertionError("embed_texts should not run"))
    run_compression = AsyncMock(side_effect=AssertionError("run_compression should not run"))

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_is_rebuild_in_progress", AsyncMock(return_value=False))
    monkeypatch.setattr(writeback_module, "_finish_progress", finish_progress)
    monkeypatch.setattr(writeback_module, "_set_progress", set_progress)
    monkeypatch.setattr(writeback_module, "chunk_by_turns", chunker)
    monkeypatch.setattr(writeback_module, "embed_texts", embed_texts)
    monkeypatch.setattr(writeback_module, "run_compression", run_compression)

    result_data = await writeback_module.memory_writeback_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[user_msg_id, assistant_msg_id],
    )

    assert result_data == {"status": "no_messages"}
    finish_progress.assert_awaited_once_with(
        str(USER_ID),
        assistant_msg_id,
        "skipped",
        {"reason": "no_messages"},
    )
    set_progress.assert_not_awaited()
    chunker.assert_not_called()
    embed_texts.assert_not_awaited()
    run_compression.assert_not_awaited()


@pytest.mark.asyncio
async def test_memory_writeback_skips_embedding_when_chunker_returns_no_chunks(monkeypatch):
    from app.services.rag import writeback as writeback_module

    user_msg_id = str(uuid.uuid4())
    assistant_msg_id = str(uuid.uuid4())

    user_msg = make_message(id=uuid.UUID(user_msg_id), role="user", conversation_id=CONV_ID)
    assistant_msg = make_message(id=uuid.UUID(assistant_msg_id), role="assistant", conversation_id=CONV_ID)

    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    result = MagicMock()
    result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=[user_msg, assistant_msg])))
    db.execute = AsyncMock(return_value=result)

    progress_calls: list[tuple[str, str, str, dict | None]] = []
    finish_progress = AsyncMock()
    embed_texts = AsyncMock(side_effect=AssertionError("embed_texts should not run"))
    run_compression = AsyncMock(side_effect=AssertionError("run_compression should not run"))

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status, detail))

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_is_rebuild_in_progress", AsyncMock(return_value=False))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr(writeback_module, "_finish_progress", finish_progress)
    monkeypatch.setattr(writeback_module, "_resolve_profile_id", AsyncMock(return_value=None))
    monkeypatch.setattr(writeback_module, "_build_speaker_labels", AsyncMock(return_value={}))
    monkeypatch.setattr(writeback_module, "chunk_by_turns", lambda msgs, **kwargs: [])
    monkeypatch.setattr(writeback_module, "embed_texts", embed_texts)
    monkeypatch.setattr(writeback_module, "run_compression", run_compression)

    result_data = await writeback_module.memory_writeback_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[user_msg_id, assistant_msg_id],
    )

    assert result_data == {"status": "no_chunks"}
    assert (assistant_msg_id, "chunking", "running", None) in progress_calls
    assert (
        assistant_msg_id,
        "chunking",
        "skipped",
        {"reason": "no_chunks"},
    ) in progress_calls
    finish_progress.assert_awaited_once_with(
        str(USER_ID),
        assistant_msg_id,
        "skipped",
        {"reason": "no_chunks"},
    )
    embed_texts.assert_not_awaited()
    run_compression.assert_not_awaited()


@pytest.mark.asyncio
async def test_memory_writeback_candidate_write_uses_rust_chunk_plan(monkeypatch):
    from app.services.rag import writeback as writeback_module

    user_msg_id = str(uuid.uuid4())
    assistant_msg_id = str(uuid.uuid4())
    profile_id = uuid.uuid4()

    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock()
    execute_writeback = AsyncMock(
        return_value={
            "progress_message_id": assistant_msg_id,
            "user_profile_id": str(profile_id),
            "status": "ok",
            "chunks_stored": 1,
            "compression": {
                "world_anchor_compressed": False,
                "character_dynamics_compressed": 0,
            },
            "error": None,
        }
    )
    embed_texts = AsyncMock(side_effect=AssertionError("embed_texts should not run"))
    python_chunker = MagicMock(side_effect=AssertionError("Python chunker should not run"))
    resolve_profile = AsyncMock(side_effect=AssertionError("_resolve_profile_id should not run"))
    build_labels = AsyncMock(side_effect=AssertionError("_build_speaker_labels should not run"))
    finish_progress = AsyncMock(side_effect=AssertionError("_finish_progress should not run in candidate_write mode"))
    set_progress = AsyncMock(side_effect=AssertionError("_set_progress should not run in candidate_write mode"))
    rebuild_check = AsyncMock(
        side_effect=AssertionError("_is_rebuild_in_progress should not run in candidate_write mode")
    )

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_is_rebuild_in_progress", rebuild_check)
    monkeypatch.setattr(writeback_module, "_set_progress", set_progress)
    monkeypatch.setattr(writeback_module, "_finish_progress", finish_progress)
    monkeypatch.setattr(writeback_module, "rust_candidate_write_enabled", lambda: True)
    monkeypatch.setattr(
        writeback_module,
        "execute_candidate_memory_writeback",
        execute_writeback,
    )
    monkeypatch.setattr(writeback_module, "_resolve_profile_id", resolve_profile)
    monkeypatch.setattr(writeback_module, "_build_speaker_labels", build_labels)
    monkeypatch.setattr(writeback_module, "chunk_by_turns", python_chunker)
    monkeypatch.setattr(writeback_module, "embed_texts", embed_texts)
    python_compress = AsyncMock(
        side_effect=AssertionError("run_compression should not run in candidate_write mode")
    )
    monkeypatch.setattr(writeback_module, "run_compression", python_compress)

    auto_fill = AsyncMock(
        side_effect=AssertionError("auto_fill_if_due should not run in candidate_write mode")
    )
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result_data = await writeback_module.memory_writeback_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[user_msg_id, assistant_msg_id],
    )

    assert result_data["status"] == "ok"
    assert result_data["chunks_stored"] == 1
    assert result_data["compression"] == {
        "world_anchor_compressed": False,
        "character_dynamics_compressed": 0,
    }
    assert result_data["auto_fill"] is None

    execute_writeback.assert_awaited_once_with(
        user_id=USER_ID,
        character_id=CHAR_ID,
        conversation_id=CONV_ID,
        message_ids=[uuid.UUID(user_msg_id), uuid.UUID(assistant_msg_id)],
        user_profile_id=None,
    )
    python_chunker.assert_not_called()
    rebuild_check.assert_not_awaited()
    set_progress.assert_not_awaited()
    finish_progress.assert_not_awaited()
    resolve_profile.assert_not_awaited()
    build_labels.assert_not_awaited()
    embed_texts.assert_not_awaited()
    python_compress.assert_not_awaited()
    auto_fill.assert_not_awaited()
    db.execute.assert_not_awaited()
    assert db.add.call_count == 0


@pytest.mark.asyncio
async def test_memory_writeback_candidate_write_skips_when_rust_prepare_reports_rebuild(monkeypatch):
    from app.services.rag import writeback as writeback_module

    assistant_msg_id = str(uuid.uuid4())

    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock()

    execute_writeback = AsyncMock(
        return_value={
            "progress_message_id": assistant_msg_id,
            "user_profile_id": None,
            "status": "skipped_rebuild_in_progress",
            "chunks_stored": 0,
            "compression": None,
            "error": None,
        }
    )
    embed_texts = AsyncMock(side_effect=AssertionError("embed_texts should not run"))
    set_progress = AsyncMock(side_effect=AssertionError("_set_progress should not run in candidate_write mode"))
    finish_progress = AsyncMock(side_effect=AssertionError("_finish_progress should not run in candidate_write mode"))
    python_compress = AsyncMock(side_effect=AssertionError("run_compression should not run in candidate_write mode"))
    auto_fill = AsyncMock(side_effect=AssertionError("auto_fill_if_due should not run in candidate_write mode"))
    rebuild_check = AsyncMock(
        side_effect=AssertionError("_is_rebuild_in_progress should not run in candidate_write mode")
    )

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_is_rebuild_in_progress", rebuild_check)
    monkeypatch.setattr(writeback_module, "_set_progress", set_progress)
    monkeypatch.setattr(writeback_module, "_finish_progress", finish_progress)
    monkeypatch.setattr(writeback_module, "rust_candidate_write_enabled", lambda: True)
    monkeypatch.setattr(
        writeback_module,
        "execute_candidate_memory_writeback",
        execute_writeback,
    )
    monkeypatch.setattr(writeback_module, "embed_texts", embed_texts)
    monkeypatch.setattr(writeback_module, "run_compression", python_compress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result_data = await writeback_module.memory_writeback_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[assistant_msg_id],
    )

    assert result_data["status"] == "skipped_rebuild_in_progress"
    execute_writeback.assert_awaited_once_with(
        user_id=USER_ID,
        character_id=CHAR_ID,
        conversation_id=CONV_ID,
        message_ids=[uuid.UUID(assistant_msg_id)],
        user_profile_id=None,
    )
    rebuild_check.assert_not_awaited()
    set_progress.assert_not_awaited()
    finish_progress.assert_not_awaited()
    embed_texts.assert_not_awaited()
    python_compress.assert_not_awaited()
    auto_fill.assert_not_awaited()
    db.execute.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("skipped_status", ["no_messages", "no_chunks"])
async def test_memory_writeback_candidate_write_skipped_statuses_do_not_enter_python_path(
    monkeypatch,
    skipped_status: str,
):
    from app.services.rag import writeback as writeback_module

    assistant_msg_id = str(uuid.uuid4())

    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock()

    execute_writeback = AsyncMock(
        return_value={
            "progress_message_id": assistant_msg_id,
            "user_profile_id": None,
            "status": skipped_status,
            "chunks_stored": 0,
            "compression": None,
            "error": None,
        }
    )
    embed_texts = AsyncMock(side_effect=AssertionError("embed_texts should not run"))
    python_compress = AsyncMock(side_effect=AssertionError("run_compression should not run"))
    rebuild_check = AsyncMock(
        side_effect=AssertionError("_is_rebuild_in_progress should not run in candidate_write mode")
    )
    set_progress = AsyncMock(side_effect=AssertionError("_set_progress should not run in candidate_write mode"))
    finish_progress = AsyncMock(side_effect=AssertionError("_finish_progress should not run in candidate_write mode"))
    auto_fill = AsyncMock(side_effect=AssertionError("auto_fill_if_due should not run in candidate_write mode"))

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_is_rebuild_in_progress", rebuild_check)
    monkeypatch.setattr(writeback_module, "_set_progress", set_progress)
    monkeypatch.setattr(writeback_module, "_finish_progress", finish_progress)
    monkeypatch.setattr(writeback_module, "rust_candidate_write_enabled", lambda: True)
    monkeypatch.setattr(
        writeback_module,
        "execute_candidate_memory_writeback",
        execute_writeback,
    )
    monkeypatch.setattr(writeback_module, "embed_texts", embed_texts)
    monkeypatch.setattr(writeback_module, "run_compression", python_compress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result_data = await writeback_module.memory_writeback_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[assistant_msg_id],
    )

    assert result_data == {"status": skipped_status}
    execute_writeback.assert_awaited_once_with(
        user_id=USER_ID,
        character_id=CHAR_ID,
        conversation_id=CONV_ID,
        message_ids=[uuid.UUID(assistant_msg_id)],
        user_profile_id=None,
    )
    rebuild_check.assert_not_awaited()
    set_progress.assert_not_awaited()
    finish_progress.assert_not_awaited()
    embed_texts.assert_not_awaited()
    python_compress.assert_not_awaited()
    auto_fill.assert_not_awaited()
    db.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_memory_writeback_candidate_write_uses_rust_compression(monkeypatch):
    from app.services.rag import writeback as writeback_module

    user_msg_id = str(uuid.uuid4())
    assistant_msg_id = str(uuid.uuid4())

    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock()

    execute_writeback = AsyncMock(
        return_value={
            "progress_message_id": assistant_msg_id,
            "user_profile_id": None,
            "status": "ok",
            "chunks_stored": 1,
            "compression": {
                "world_anchor_compressed": True,
                "character_dynamics_compressed": 1,
            },
            "error": None,
        }
    )
    python_compress = AsyncMock(
        side_effect=AssertionError("run_compression should not run in candidate_write mode")
    )
    auto_fill = AsyncMock(side_effect=AssertionError("auto_fill_if_due should not run in candidate_write mode"))
    finish_progress = AsyncMock(side_effect=AssertionError("_finish_progress should not run in candidate_write mode"))
    set_progress = AsyncMock(side_effect=AssertionError("_set_progress should not run in candidate_write mode"))
    rebuild_check = AsyncMock(
        side_effect=AssertionError("_is_rebuild_in_progress should not run in candidate_write mode")
    )

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "rust_candidate_write_enabled", lambda: True)
    monkeypatch.setattr(writeback_module, "_is_rebuild_in_progress", rebuild_check)
    monkeypatch.setattr(writeback_module, "_set_progress", set_progress)
    monkeypatch.setattr(writeback_module, "_finish_progress", finish_progress)
    monkeypatch.setattr(
        writeback_module,
        "execute_candidate_memory_writeback",
        execute_writeback,
    )
    monkeypatch.setattr(writeback_module, "run_compression", python_compress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result_data = await writeback_module.memory_writeback_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[user_msg_id, assistant_msg_id],
    )

    assert result_data["status"] == "ok"
    execute_writeback.assert_awaited_once_with(
        user_id=USER_ID,
        character_id=CHAR_ID,
        conversation_id=CONV_ID,
        message_ids=[uuid.UUID(user_msg_id), uuid.UUID(assistant_msg_id)],
        user_profile_id=None,
    )
    rebuild_check.assert_not_awaited()
    set_progress.assert_not_awaited()
    finish_progress.assert_not_awaited()
    python_compress.assert_not_awaited()
    auto_fill.assert_not_awaited()
    db.execute.assert_not_awaited()
    assert result_data["compression"] == {
        "world_anchor_compressed": True,
        "character_dynamics_compressed": 1,
    }


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status", "compression", "error"),
    [
        ("partial_error", {"error": "compress_failed"}, "compress_failed"),
        ("error", None, "writeback_failed"),
    ],
)
async def test_memory_writeback_candidate_write_error_family_stays_out_of_python_path(
    monkeypatch,
    status: str,
    compression,
    error: str,
):
    from app.services.rag import writeback as writeback_module

    assistant_msg_id = str(uuid.uuid4())

    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock()

    execute_writeback = AsyncMock(
        return_value={
            "progress_message_id": assistant_msg_id,
            "user_profile_id": None,
            "status": status,
            "chunks_stored": 1,
            "compression": compression,
            "error": error,
        }
    )
    rebuild_check = AsyncMock(
        side_effect=AssertionError("_is_rebuild_in_progress should not run in candidate_write mode")
    )
    set_progress = AsyncMock(side_effect=AssertionError("_set_progress should not run in candidate_write mode"))
    embed_texts = AsyncMock(side_effect=AssertionError("embed_texts should not run"))
    python_compress = AsyncMock(side_effect=AssertionError("run_compression should not run in candidate_write mode"))
    finish_progress = AsyncMock(side_effect=AssertionError("_finish_progress should not run in candidate_write mode"))
    auto_fill = AsyncMock(side_effect=AssertionError("auto_fill_if_due should not run in candidate_write mode"))

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_is_rebuild_in_progress", rebuild_check)
    monkeypatch.setattr(writeback_module, "_set_progress", set_progress)
    monkeypatch.setattr(writeback_module, "_finish_progress", finish_progress)
    monkeypatch.setattr(writeback_module, "rust_candidate_write_enabled", lambda: True)
    monkeypatch.setattr(
        writeback_module,
        "execute_candidate_memory_writeback",
        execute_writeback,
    )
    monkeypatch.setattr(writeback_module, "embed_texts", embed_texts)
    monkeypatch.setattr(writeback_module, "run_compression", python_compress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result_data = await writeback_module.memory_writeback_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[assistant_msg_id],
    )

    assert result_data == {
        "status": status,
        "chunks_stored": 1,
        "compression": compression,
        "auto_fill": None,
        "error": error,
    }
    execute_writeback.assert_awaited_once_with(
        user_id=USER_ID,
        character_id=CHAR_ID,
        conversation_id=CONV_ID,
        message_ids=[uuid.UUID(assistant_msg_id)],
        user_profile_id=None,
    )
    rebuild_check.assert_not_awaited()
    set_progress.assert_not_awaited()
    finish_progress.assert_not_awaited()
    embed_texts.assert_not_awaited()
    python_compress.assert_not_awaited()
    auto_fill.assert_not_awaited()
    db.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_memory_writeback_python_compression_error_preserves_partial_error_and_auto_fill(monkeypatch):
    from app.services.rag import writeback as writeback_module

    user_msg_id = str(uuid.uuid4())
    assistant_msg_id = str(uuid.uuid4())

    user_msg = make_message(id=uuid.UUID(user_msg_id), role="user", conversation_id=CONV_ID)
    assistant_msg = make_message(id=uuid.UUID(assistant_msg_id), role="assistant", conversation_id=CONV_ID)

    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    result = MagicMock()
    result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=[user_msg, assistant_msg])))
    db.execute = AsyncMock(return_value=result)

    progress_calls: list[tuple[str, str, str, dict | None]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status, detail))

    auto_fill = AsyncMock(return_value={"thought": "done", "applied": 1})

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_is_rebuild_in_progress", AsyncMock(return_value=False))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr(
        writeback_module,
        "chunk_by_turns",
        lambda msgs, **kwargs: [_Chunk("hello", [user_msg_id, assistant_msg_id])],
    )
    monkeypatch.setattr(writeback_module, "embed_texts", AsyncMock(return_value=[[0.1, 0.2]]))
    monkeypatch.setattr(writeback_module, "run_compression", AsyncMock(side_effect=RuntimeError("compress boom")))
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result_data = await writeback_module.memory_writeback_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[user_msg_id, assistant_msg_id],
    )

    assert result_data == {
        "status": "partial_error",
        "chunks_stored": 1,
        "compression": {"error": "compress boom"},
        "auto_fill": {"thought": "done", "applied": 1},
    }
    assert (
        assistant_msg_id,
        "compressing",
        "error",
        {"error": "RuntimeError"},
    ) in progress_calls
    assert (assistant_msg_id, "auto_filling", "running", None) in progress_calls
    assert (
        assistant_msg_id,
        "auto_filling",
        "completed",
        {"updated": True},
    ) in progress_calls
    assert (
        assistant_msg_id,
        "done",
        "error",
        {"chunks_stored": 1},
    ) in progress_calls


@pytest.mark.asyncio
async def test_memory_writeback_python_auto_fill_failure_preserves_partial_error(monkeypatch):
    from app.services.rag import writeback as writeback_module

    user_msg_id = str(uuid.uuid4())
    assistant_msg_id = str(uuid.uuid4())

    user_msg = make_message(id=uuid.UUID(user_msg_id), role="user", conversation_id=CONV_ID)
    assistant_msg = make_message(id=uuid.UUID(assistant_msg_id), role="assistant", conversation_id=CONV_ID)

    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    result = MagicMock()
    result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=[user_msg, assistant_msg])))
    db.execute = AsyncMock(return_value=result)

    progress_calls: list[tuple[str, str, str, dict | None]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status, detail))

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_is_rebuild_in_progress", AsyncMock(return_value=False))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr(
        writeback_module,
        "chunk_by_turns",
        lambda msgs, **kwargs: [_Chunk("hello", [user_msg_id, assistant_msg_id])],
    )
    monkeypatch.setattr(writeback_module, "embed_texts", AsyncMock(return_value=[[0.1, 0.2]]))
    monkeypatch.setattr(
        writeback_module,
        "run_compression",
        AsyncMock(return_value={"world_anchor_compressed": True, "character_dynamics_compressed": 0}),
    )
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", AsyncMock(side_effect=RuntimeError("fill boom")))

    result_data = await writeback_module.memory_writeback_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[user_msg_id, assistant_msg_id],
    )

    assert result_data == {
        "status": "partial_error",
        "chunks_stored": 1,
        "compression": {"world_anchor_compressed": True, "character_dynamics_compressed": 0},
        "auto_fill": None,
    }
    assert (
        assistant_msg_id,
        "compressing",
        "completed",
        None,
    ) in progress_calls
    assert (assistant_msg_id, "auto_filling", "running", None) in progress_calls
    assert (
        assistant_msg_id,
        "auto_filling",
        "error",
        {"updated": False, "error": "auto_fill_failed"},
    ) in progress_calls
    assert (
        assistant_msg_id,
        "done",
        "error",
        {"chunks_stored": 1},
    ) in progress_calls


@pytest.mark.asyncio
async def test_set_progress_uses_rust_progress_writer_in_candidate_write_mode(monkeypatch):
    from app.services.rag import writeback as writeback_module

    rust_progress = AsyncMock(
        return_value={
            "message_id": str(uuid.uuid4()),
            "step": "embedding",
            "status": "running",
        }
    )

    publish = AsyncMock(side_effect=AssertionError("redis publish should not run"))
    setex = AsyncMock(side_effect=AssertionError("redis setex should not run"))

    monkeypatch.setattr(writeback_module, "rust_candidate_write_enabled", lambda: True)
    monkeypatch.setattr(
        writeback_module,
        "write_candidate_memory_writeback_progress",
        rust_progress,
    )
    monkeypatch.setattr("app.redis.redis_client.publish", publish)
    monkeypatch.setattr("app.redis.redis_client.setex", setex)

    user_id = str(USER_ID)
    message_id = str(uuid.uuid4())
    detail = {"vector_count": 2}

    await writeback_module._set_progress(
        user_id,
        message_id,
        "embedding",
        "running",
        detail,
    )

    rust_progress.assert_awaited_once_with(
        user_id=USER_ID,
        message_id=uuid.UUID(message_id),
        step="embedding",
        status="running",
        detail=detail,
    )
    publish.assert_not_awaited()
    setex.assert_not_awaited()


@pytest.mark.asyncio
async def test_set_progress_uses_redis_snapshot_and_pubsub_when_candidate_write_disabled(
    monkeypatch,
):
    from app.services.rag import writeback as writeback_module

    rust_progress = AsyncMock(side_effect=AssertionError("rust progress writer should not run"))
    publish = AsyncMock()
    setex = AsyncMock()

    monkeypatch.setattr(writeback_module, "rust_candidate_write_enabled", lambda: False)
    monkeypatch.setattr(
        writeback_module,
        "write_candidate_memory_writeback_progress",
        rust_progress,
    )
    monkeypatch.setattr("app.redis.redis_client.publish", publish)
    monkeypatch.setattr("app.redis.redis_client.setex", setex)

    user_id = str(USER_ID)
    message_id = str(uuid.uuid4())
    detail = {"vector_count": 2}

    await writeback_module._set_progress(
        user_id,
        message_id,
        "embedding",
        "running",
        detail,
    )

    rust_progress.assert_not_awaited()
    payload = '{"step": "embedding", "status": "running", "detail": {"vector_count": 2}}'
    setex.assert_awaited_once_with(
        f"memory_writeback:{user_id}:{message_id}",
        120,
        payload,
    )
    publish.assert_awaited_once_with(
        f"writeback_progress:{user_id}:{message_id}",
        payload,
    )


@pytest.mark.asyncio
async def test_set_progress_falls_back_to_redis_when_candidate_write_ids_are_invalid(
    monkeypatch,
):
    from app.services.rag import writeback as writeback_module

    rust_progress = AsyncMock(side_effect=AssertionError("rust progress writer should not run"))
    publish = AsyncMock()
    setex = AsyncMock()

    monkeypatch.setattr(writeback_module, "rust_candidate_write_enabled", lambda: True)
    monkeypatch.setattr(
        writeback_module,
        "write_candidate_memory_writeback_progress",
        rust_progress,
    )
    monkeypatch.setattr("app.redis.redis_client.publish", publish)
    monkeypatch.setattr("app.redis.redis_client.setex", setex)

    await writeback_module._set_progress(
        str(USER_ID),
        "not-a-uuid",
        "embedding",
        "running",
        {"vector_count": 2},
    )

    rust_progress.assert_not_awaited()
    payload = '{"step": "embedding", "status": "running", "detail": {"vector_count": 2}}'
    setex.assert_awaited_once_with(
        f"memory_writeback:{USER_ID}:not-a-uuid",
        120,
        payload,
    )
    publish.assert_awaited_once_with(
        f"writeback_progress:{USER_ID}:not-a-uuid",
        payload,
    )


@pytest.mark.asyncio
async def test_set_progress_keeps_best_effort_semantics_when_rust_progress_writer_fails(monkeypatch):
    from app.services.rag import writeback as writeback_module

    rust_progress = AsyncMock(side_effect=RuntimeError("rust progress down"))
    publish = AsyncMock(side_effect=AssertionError("redis publish should not run"))
    setex = AsyncMock(side_effect=AssertionError("redis setex should not run"))
    warning = MagicMock()

    monkeypatch.setattr(writeback_module, "rust_candidate_write_enabled", lambda: True)
    monkeypatch.setattr(
        writeback_module,
        "write_candidate_memory_writeback_progress",
        rust_progress,
    )
    monkeypatch.setattr("app.redis.redis_client.publish", publish)
    monkeypatch.setattr("app.redis.redis_client.setex", setex)
    monkeypatch.setattr(writeback_module.logger, "warning", warning)

    await writeback_module._set_progress(
        str(USER_ID),
        str(uuid.uuid4()),
        "embedding",
        "running",
        {"vector_count": 2},
    )

    rust_progress.assert_awaited_once()
    publish.assert_not_awaited()
    setex.assert_not_awaited()
    warning.assert_called_once()


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_runs_python_auto_fill_after_rust_execute(monkeypatch):
    from app.services.rag import writeback as writeback_module

    source_msg_id = str(uuid.uuid4())
    progress_msg_id = str(uuid.uuid4())
    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock()
    rust_finalize_plan = AsyncMock(
        return_value={
            "auto_fill_step_status": "completed",
            "done_status": "completed",
            "result_status": "ok",
            "auto_fill_detail": {"updated": True},
            "done_detail": {"chunks_stored": 3},
            "stop_line": "candidate finalize plan only",
        }
    )

    progress_calls: list[tuple[str, str, str, dict | None]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status, detail))

    auto_fill = AsyncMock(return_value={"thought": "done", "applied": 2})

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr(writeback_module, "rust_candidate_write_enabled", lambda: True)
    monkeypatch.setattr(
        writeback_module,
        "plan_candidate_memory_table_fill_finalize",
        rust_finalize_plan,
    )
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[source_msg_id],
        execute_result={
            "progress_message_id": progress_msg_id,
            "status": "ok",
            "chunks_stored": 3,
            "compression": {
                "world_anchor_compressed": True,
                "character_dynamics_compressed": 1,
            },
            "error": None,
        },
    )

    auto_fill.assert_awaited_once_with(
        db,
        USER_ID,
        CHAR_ID,
        CONV_ID,
        source_message_ids=[source_msg_id],
    )
    rust_finalize_plan.assert_awaited_once_with(
        execute_status="ok",
        chunks_stored=3,
        error=None,
        auto_fill_updated=True,
        auto_fill_error=False,
        progress_message_id=uuid.UUID(progress_msg_id),
    )
    assert result == {
        "status": "ok",
        "chunks_stored": 3,
        "compression": {
            "world_anchor_compressed": True,
            "character_dynamics_compressed": 1,
        },
        "auto_fill": {"thought": "done", "applied": 2},
    }
    assert (progress_msg_id, "auto_filling", "running", None) in progress_calls
    assert (
        progress_msg_id,
        "auto_filling",
        "completed",
        {"updated": True},
    ) in progress_calls
    assert (
        progress_msg_id,
        "done",
        "completed",
        {"chunks_stored": 3},
    ) in progress_calls
    assert all(message_id == progress_msg_id for message_id, _, _, _ in progress_calls)


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_runs_python_auto_fill_after_rust_execute_with_dual_source_messages(
    monkeypatch,
):
    from app.services.rag import writeback as writeback_module

    first_msg_id = str(uuid.uuid4())
    last_msg_id = str(uuid.uuid4())
    progress_msg_id = str(uuid.uuid4())
    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock()

    progress_calls: list[tuple[str, str, str, dict | None]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status, detail))

    auto_fill = AsyncMock(return_value={"thought": "done", "applied": 2})

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[first_msg_id, last_msg_id],
        execute_result={
            "progress_message_id": progress_msg_id,
            "status": "ok",
            "chunks_stored": 3,
            "compression": {
                "world_anchor_compressed": True,
                "character_dynamics_compressed": 1,
            },
            "error": None,
        },
    )

    auto_fill.assert_awaited_once_with(
        db,
        USER_ID,
        CHAR_ID,
        CONV_ID,
        source_message_ids=[first_msg_id, last_msg_id],
    )
    assert result == {
        "status": "ok",
        "chunks_stored": 3,
        "compression": {
            "world_anchor_compressed": True,
            "character_dynamics_compressed": 1,
        },
        "auto_fill": {"thought": "done", "applied": 2},
    }
    assert (progress_msg_id, "auto_filling", "running", None) in progress_calls
    assert (
        progress_msg_id,
        "auto_filling",
        "completed",
        {"updated": True},
    ) in progress_calls
    assert (
        progress_msg_id,
        "done",
        "completed",
        {"chunks_stored": 3},
    ) in progress_calls
    assert all(message_id == progress_msg_id for message_id, _, _, _ in progress_calls)


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_auto_fill_success_uses_source_message_when_progress_id_missing(
    monkeypatch,
):
    from app.services.rag import writeback as writeback_module

    source_msg_id = str(uuid.uuid4())
    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock()

    progress_calls: list[tuple[str, str, str, dict | None]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status, detail))

    auto_fill = AsyncMock(return_value={"thought": "done", "applied": 2})

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[source_msg_id],
        execute_result={
            "status": "ok",
            "chunks_stored": 3,
            "compression": {
                "world_anchor_compressed": True,
                "character_dynamics_compressed": 1,
            },
            "error": None,
        },
    )

    auto_fill.assert_awaited_once_with(
        db,
        USER_ID,
        CHAR_ID,
        CONV_ID,
        source_message_ids=[source_msg_id],
    )
    assert result == {
        "status": "ok",
        "chunks_stored": 3,
        "compression": {
            "world_anchor_compressed": True,
            "character_dynamics_compressed": 1,
        },
        "auto_fill": {"thought": "done", "applied": 2},
    }
    assert (source_msg_id, "auto_filling", "running", None) in progress_calls
    assert (
        source_msg_id,
        "auto_filling",
        "completed",
        {"updated": True},
    ) in progress_calls
    assert (
        source_msg_id,
        "done",
        "completed",
        {"chunks_stored": 3},
    ) in progress_calls
    assert all(message_id == source_msg_id for message_id, _, _, _ in progress_calls)


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_auto_fill_success_uses_last_source_message_when_progress_id_missing(
    monkeypatch,
):
    from app.services.rag import writeback as writeback_module

    first_msg_id = str(uuid.uuid4())
    last_msg_id = str(uuid.uuid4())
    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock()

    progress_calls: list[tuple[str, str, str, dict | None]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status, detail))

    auto_fill = AsyncMock(return_value={"thought": "done", "applied": 2})

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[first_msg_id, last_msg_id],
        execute_result={
            "status": "ok",
            "chunks_stored": 3,
            "compression": {
                "world_anchor_compressed": True,
                "character_dynamics_compressed": 1,
            },
            "error": None,
        },
    )

    auto_fill.assert_awaited_once_with(
        db,
        USER_ID,
        CHAR_ID,
        CONV_ID,
        source_message_ids=[first_msg_id, last_msg_id],
    )
    assert result == {
        "status": "ok",
        "chunks_stored": 3,
        "compression": {
            "world_anchor_compressed": True,
            "character_dynamics_compressed": 1,
        },
        "auto_fill": {"thought": "done", "applied": 2},
    }
    assert (last_msg_id, "auto_filling", "running", None) in progress_calls
    assert (
        last_msg_id,
        "auto_filling",
        "completed",
        {"updated": True},
    ) in progress_calls
    assert (
        last_msg_id,
        "done",
        "completed",
        {"chunks_stored": 3},
    ) in progress_calls
    assert all(message_id == last_msg_id for message_id, _, _, _ in progress_calls)


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_auto_fill_success_uses_last_source_message_when_progress_id_invalid(
    monkeypatch,
):
    from app.services.rag import writeback as writeback_module

    first_msg_id = str(uuid.uuid4())
    last_msg_id = str(uuid.uuid4())
    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock()

    progress_calls: list[tuple[str, str, str, dict | None]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status, detail))

    auto_fill = AsyncMock(return_value={"thought": "done", "applied": 2})

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[first_msg_id, last_msg_id],
        execute_result={
            "progress_message_id": "not-a-uuid",
            "status": "ok",
            "chunks_stored": 3,
            "compression": {
                "world_anchor_compressed": True,
                "character_dynamics_compressed": 1,
            },
            "error": None,
        },
    )

    auto_fill.assert_awaited_once_with(
        db,
        USER_ID,
        CHAR_ID,
        CONV_ID,
        source_message_ids=[first_msg_id, last_msg_id],
    )
    assert result == {
        "status": "ok",
        "chunks_stored": 3,
        "compression": {
            "world_anchor_compressed": True,
            "character_dynamics_compressed": 1,
        },
        "auto_fill": {"thought": "done", "applied": 2},
    }
    assert (last_msg_id, "auto_filling", "running", None) in progress_calls
    assert (
        last_msg_id,
        "auto_filling",
        "completed",
        {"updated": True},
    ) in progress_calls
    assert (
        last_msg_id,
        "done",
        "completed",
        {"chunks_stored": 3},
    ) in progress_calls
    assert all(message_id == last_msg_id for message_id, _, _, _ in progress_calls)


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_auto_fill_success_falls_back_when_progress_message_id_is_invalid(
    monkeypatch,
):
    from app.services.rag import writeback as writeback_module

    source_msg_id = str(uuid.uuid4())
    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock()

    progress_calls: list[tuple[str, str, str, dict | None]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status, detail))

    auto_fill = AsyncMock(return_value={"thought": "done", "applied": 2})

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[source_msg_id],
        execute_result={
            "progress_message_id": "not-a-uuid",
            "status": "ok",
            "chunks_stored": 3,
            "compression": {
                "world_anchor_compressed": True,
                "character_dynamics_compressed": 1,
            },
            "error": None,
        },
    )

    auto_fill.assert_awaited_once_with(
        db,
        USER_ID,
        CHAR_ID,
        CONV_ID,
        source_message_ids=[source_msg_id],
    )
    assert result == {
        "status": "ok",
        "chunks_stored": 3,
        "compression": {
            "world_anchor_compressed": True,
            "character_dynamics_compressed": 1,
        },
        "auto_fill": {"thought": "done", "applied": 2},
    }
    assert (source_msg_id, "auto_filling", "running", None) in progress_calls
    assert (
        source_msg_id,
        "auto_filling",
        "completed",
        {"updated": True},
    ) in progress_calls
    assert (
        source_msg_id,
        "done",
        "completed",
        {"chunks_stored": 3},
    ) in progress_calls
    assert all(message_id == source_msg_id for message_id, _, _, _ in progress_calls)


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_marks_auto_fill_skipped_when_none(monkeypatch):
    from app.services.rag import writeback as writeback_module

    source_msg_id = str(uuid.uuid4())
    progress_msg_id = str(uuid.uuid4())
    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock()

    progress_calls: list[tuple[str, str, str, dict | None]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status, detail))

    auto_fill = AsyncMock(return_value=None)

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[source_msg_id],
        execute_result={
            "progress_message_id": progress_msg_id,
            "status": "ok",
            "chunks_stored": 1,
            "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 0},
            "error": None,
        },
    )

    auto_fill.assert_awaited_once_with(
        db,
        USER_ID,
        CHAR_ID,
        CONV_ID,
        source_message_ids=[source_msg_id],
    )
    assert result == {
        "status": "ok",
        "chunks_stored": 1,
        "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 0},
        "auto_fill": None,
    }
    assert (progress_msg_id, "auto_filling", "running", None) in progress_calls
    assert (
        progress_msg_id,
        "auto_filling",
        "skipped",
        {"updated": False},
    ) in progress_calls
    assert (
        progress_msg_id,
        "done",
        "completed",
        {"chunks_stored": 1},
    ) in progress_calls
    assert all(message_id == progress_msg_id for message_id, _, _, _ in progress_calls)


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_uses_execute_progress_message_id(monkeypatch):
    from app.services.rag import writeback as writeback_module

    source_msg_id = str(uuid.uuid4())
    progress_msg_id = str(uuid.uuid4())
    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock()

    progress_calls: list[tuple[str, str, str, dict | None]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status, detail))

    auto_fill = AsyncMock(return_value=None)

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[source_msg_id],
        execute_result={
            "progress_message_id": progress_msg_id,
            "status": "ok",
            "chunks_stored": 1,
            "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 0},
            "error": None,
        },
    )

    assert result == {
        "status": "ok",
        "chunks_stored": 1,
        "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 0},
        "auto_fill": None,
    }
    assert progress_calls
    assert all(message_id == progress_msg_id for message_id, _, _, _ in progress_calls)
    auto_fill.assert_awaited_once_with(
        db,
        USER_ID,
        CHAR_ID,
        CONV_ID,
        source_message_ids=[source_msg_id],
    )


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_uses_execute_progress_message_id_with_dual_source_messages(
    monkeypatch,
):
    from app.services.rag import writeback as writeback_module

    first_msg_id = str(uuid.uuid4())
    last_msg_id = str(uuid.uuid4())
    progress_msg_id = str(uuid.uuid4())
    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock()

    progress_calls: list[tuple[str, str, str, dict | None]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status, detail))

    auto_fill = AsyncMock(return_value=None)

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[first_msg_id, last_msg_id],
        execute_result={
            "progress_message_id": progress_msg_id,
            "status": "ok",
            "chunks_stored": 1,
            "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 0},
            "error": None,
        },
    )

    assert result == {
        "status": "ok",
        "chunks_stored": 1,
        "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 0},
        "auto_fill": None,
    }
    assert progress_calls
    assert all(message_id == progress_msg_id for message_id, _, _, _ in progress_calls)
    auto_fill.assert_awaited_once_with(
        db,
        USER_ID,
        CHAR_ID,
        CONV_ID,
        source_message_ids=[first_msg_id, last_msg_id],
    )


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_uses_source_message_when_progress_id_missing(
    monkeypatch,
):
    from app.services.rag import writeback as writeback_module

    source_msg_id = str(uuid.uuid4())
    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock()

    progress_calls: list[tuple[str, str, str, dict | None]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status, detail))

    auto_fill = AsyncMock(return_value=None)

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[source_msg_id],
        execute_result={
            "status": "ok",
            "chunks_stored": 1,
            "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 0},
            "error": None,
        },
    )

    assert result == {
        "status": "ok",
        "chunks_stored": 1,
        "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 0},
        "auto_fill": None,
    }
    assert progress_calls
    assert all(message_id == source_msg_id for message_id, _, _, _ in progress_calls)
    auto_fill.assert_awaited_once_with(
        db,
        USER_ID,
        CHAR_ID,
        CONV_ID,
        source_message_ids=[source_msg_id],
    )


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_falls_back_when_progress_message_id_is_invalid(
    monkeypatch,
):
    from app.services.rag import writeback as writeback_module

    source_msg_id = str(uuid.uuid4())
    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock()

    progress_calls: list[tuple[str, str, str, dict | None]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status, detail))

    auto_fill = AsyncMock(return_value=None)

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[source_msg_id],
        execute_result={
            "progress_message_id": "not-a-uuid",
            "status": "ok",
            "chunks_stored": 1,
            "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 0},
            "error": None,
        },
    )

    assert result == {
        "status": "ok",
        "chunks_stored": 1,
        "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 0},
        "auto_fill": None,
    }
    assert progress_calls
    assert all(message_id == source_msg_id for message_id, _, _, _ in progress_calls)
    auto_fill.assert_awaited_once_with(
        db,
        USER_ID,
        CHAR_ID,
        CONV_ID,
        source_message_ids=[source_msg_id],
    )


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_uses_last_source_message_when_progress_id_is_invalid(
    monkeypatch,
):
    from app.services.rag import writeback as writeback_module

    first_msg_id = str(uuid.uuid4())
    last_msg_id = str(uuid.uuid4())
    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock()

    progress_calls: list[tuple[str, str, str, dict | None]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status, detail))

    auto_fill = AsyncMock(return_value=None)

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[first_msg_id, last_msg_id],
        execute_result={
            "progress_message_id": "not-a-uuid",
            "status": "ok",
            "chunks_stored": 1,
            "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 0},
            "error": None,
        },
    )

    assert result == {
        "status": "ok",
        "chunks_stored": 1,
        "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 0},
        "auto_fill": None,
    }
    assert progress_calls
    assert all(message_id == last_msg_id for message_id, _, _, _ in progress_calls)
    auto_fill.assert_awaited_once_with(
        db,
        USER_ID,
        CHAR_ID,
        CONV_ID,
        source_message_ids=[first_msg_id, last_msg_id],
    )


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_uses_last_source_message_when_progress_id_missing(
    monkeypatch,
):
    from app.services.rag import writeback as writeback_module

    first_msg_id = str(uuid.uuid4())
    last_msg_id = str(uuid.uuid4())
    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock()

    progress_calls: list[tuple[str, str, str, dict | None]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status, detail))

    auto_fill = AsyncMock(return_value=None)

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[first_msg_id, last_msg_id],
        execute_result={
            "status": "ok",
            "chunks_stored": 1,
            "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 0},
            "error": None,
        },
    )

    assert result == {
        "status": "ok",
        "chunks_stored": 1,
        "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 0},
        "auto_fill": None,
    }
    assert progress_calls
    assert all(message_id == last_msg_id for message_id, _, _, _ in progress_calls)
    auto_fill.assert_awaited_once_with(
        db,
        USER_ID,
        CHAR_ID,
        CONV_ID,
        source_message_ids=[first_msg_id, last_msg_id],
    )


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_marks_done_error_when_auto_fill_fails(monkeypatch):
    from app.services.rag import writeback as writeback_module

    source_msg_id = str(uuid.uuid4())
    progress_msg_id = str(uuid.uuid4())
    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock()

    progress_calls: list[tuple[str, str, str, dict | None]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status, detail))

    auto_fill = AsyncMock(side_effect=RuntimeError("autofill boom"))

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[source_msg_id],
        execute_result={
            "progress_message_id": progress_msg_id,
            "status": "ok",
            "chunks_stored": 1,
            "compression": None,
            "error": None,
        },
    )

    assert result["status"] == "partial_error"
    assert result["auto_fill"] is None
    assert (
        progress_msg_id,
        "auto_filling",
        "error",
        {"updated": False, "error": "auto_fill_failed"},
    ) in progress_calls
    assert (
        progress_msg_id,
        "done",
        "error",
        {"chunks_stored": 1},
    ) in progress_calls
    assert all(message_id == progress_msg_id for message_id, _, _, _ in progress_calls)


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_auto_fill_failure_uses_execute_progress_message_id(
    monkeypatch,
):
    from app.services.rag import writeback as writeback_module

    source_msg_id = str(uuid.uuid4())
    progress_msg_id = str(uuid.uuid4())
    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock()

    progress_calls: list[tuple[str, str, str, dict | None]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status, detail))

    auto_fill = AsyncMock(side_effect=RuntimeError("autofill boom"))

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[source_msg_id],
        execute_result={
            "progress_message_id": progress_msg_id,
            "status": "ok",
            "chunks_stored": 1,
            "compression": None,
            "error": None,
        },
    )

    assert result["status"] == "partial_error"
    assert result["auto_fill"] is None
    auto_fill.assert_awaited_once_with(
        db,
        USER_ID,
        CHAR_ID,
        CONV_ID,
        source_message_ids=[source_msg_id],
    )
    assert (progress_msg_id, "auto_filling", "running", None) in progress_calls
    assert (
        progress_msg_id,
        "auto_filling",
        "error",
        {"updated": False, "error": "auto_fill_failed"},
    ) in progress_calls
    assert (
        progress_msg_id,
        "done",
        "error",
        {"chunks_stored": 1},
    ) in progress_calls
    assert all(message_id == progress_msg_id for message_id, _, _, _ in progress_calls)


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_auto_fill_failure_uses_execute_progress_message_id_with_dual_source_messages(
    monkeypatch,
):
    from app.services.rag import writeback as writeback_module

    first_msg_id = str(uuid.uuid4())
    last_msg_id = str(uuid.uuid4())
    progress_msg_id = str(uuid.uuid4())
    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock()

    progress_calls: list[tuple[str, str, str, dict | None]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status, detail))

    auto_fill = AsyncMock(side_effect=RuntimeError("autofill boom"))

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[first_msg_id, last_msg_id],
        execute_result={
            "progress_message_id": progress_msg_id,
            "status": "ok",
            "chunks_stored": 1,
            "compression": None,
            "error": None,
        },
    )

    assert result["status"] == "partial_error"
    assert result["auto_fill"] is None
    auto_fill.assert_awaited_once_with(
        db,
        USER_ID,
        CHAR_ID,
        CONV_ID,
        source_message_ids=[first_msg_id, last_msg_id],
    )
    assert (progress_msg_id, "auto_filling", "running", None) in progress_calls
    assert (
        progress_msg_id,
        "auto_filling",
        "error",
        {"updated": False, "error": "auto_fill_failed"},
    ) in progress_calls
    assert (
        progress_msg_id,
        "done",
        "error",
        {"chunks_stored": 1},
    ) in progress_calls
    assert all(message_id == progress_msg_id for message_id, _, _, _ in progress_calls)


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_auto_fill_failure_uses_source_message_when_progress_id_missing(
    monkeypatch,
):
    from app.services.rag import writeback as writeback_module

    source_msg_id = str(uuid.uuid4())
    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock()

    progress_calls: list[tuple[str, str, str, dict | None]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status, detail))

    auto_fill = AsyncMock(side_effect=RuntimeError("autofill boom"))

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[source_msg_id],
        execute_result={
            "status": "ok",
            "chunks_stored": 1,
            "compression": None,
            "error": None,
        },
    )

    assert result["status"] == "partial_error"
    assert result["auto_fill"] is None
    auto_fill.assert_awaited_once_with(
        db,
        USER_ID,
        CHAR_ID,
        CONV_ID,
        source_message_ids=[source_msg_id],
    )
    assert (source_msg_id, "auto_filling", "running", None) in progress_calls
    assert (
        source_msg_id,
        "auto_filling",
        "error",
        {"updated": False, "error": "auto_fill_failed"},
    ) in progress_calls
    assert (
        source_msg_id,
        "done",
        "error",
        {"chunks_stored": 1},
    ) in progress_calls
    assert all(message_id == source_msg_id for message_id, _, _, _ in progress_calls)


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_auto_fill_failure_uses_last_source_message_when_progress_id_missing(
    monkeypatch,
):
    from app.services.rag import writeback as writeback_module

    first_msg_id = str(uuid.uuid4())
    last_msg_id = str(uuid.uuid4())
    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock()

    progress_calls: list[tuple[str, str, str, dict | None]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status, detail))

    auto_fill = AsyncMock(side_effect=RuntimeError("autofill boom"))

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[first_msg_id, last_msg_id],
        execute_result={
            "status": "ok",
            "chunks_stored": 1,
            "compression": None,
            "error": None,
        },
    )

    assert result["status"] == "partial_error"
    assert result["auto_fill"] is None
    auto_fill.assert_awaited_once_with(
        db,
        USER_ID,
        CHAR_ID,
        CONV_ID,
        source_message_ids=[first_msg_id, last_msg_id],
    )
    assert (last_msg_id, "auto_filling", "running", None) in progress_calls
    assert (
        last_msg_id,
        "auto_filling",
        "error",
        {"updated": False, "error": "auto_fill_failed"},
    ) in progress_calls
    assert (
        last_msg_id,
        "done",
        "error",
        {"chunks_stored": 1},
    ) in progress_calls
    assert all(message_id == last_msg_id for message_id, _, _, _ in progress_calls)


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_auto_fill_failure_uses_last_source_message_when_progress_id_invalid(
    monkeypatch,
):
    from app.services.rag import writeback as writeback_module

    first_msg_id = str(uuid.uuid4())
    last_msg_id = str(uuid.uuid4())
    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock()

    progress_calls: list[tuple[str, str, str, dict | None]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status, detail))

    auto_fill = AsyncMock(side_effect=RuntimeError("autofill boom"))

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[first_msg_id, last_msg_id],
        execute_result={
            "progress_message_id": "not-a-uuid",
            "status": "ok",
            "chunks_stored": 1,
            "compression": None,
            "error": None,
        },
    )

    assert result["status"] == "partial_error"
    assert result["auto_fill"] is None
    auto_fill.assert_awaited_once_with(
        db,
        USER_ID,
        CHAR_ID,
        CONV_ID,
        source_message_ids=[first_msg_id, last_msg_id],
    )
    assert (last_msg_id, "auto_filling", "running", None) in progress_calls
    assert (
        last_msg_id,
        "auto_filling",
        "error",
        {"updated": False, "error": "auto_fill_failed"},
    ) in progress_calls
    assert (
        last_msg_id,
        "done",
        "error",
        {"chunks_stored": 1},
    ) in progress_calls
    assert all(message_id == last_msg_id for message_id, _, _, _ in progress_calls)


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_auto_fill_failure_falls_back_when_progress_id_invalid(
    monkeypatch,
):
    from app.services.rag import writeback as writeback_module

    source_msg_id = str(uuid.uuid4())
    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock()

    progress_calls: list[tuple[str, str, str, dict | None]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status, detail))

    auto_fill = AsyncMock(side_effect=RuntimeError("autofill boom"))

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[source_msg_id],
        execute_result={
            "progress_message_id": "not-a-uuid",
            "status": "ok",
            "chunks_stored": 1,
            "compression": None,
            "error": None,
        },
    )

    assert result["status"] == "partial_error"
    assert result["auto_fill"] is None
    auto_fill.assert_awaited_once_with(
        db,
        USER_ID,
        CHAR_ID,
        CONV_ID,
        source_message_ids=[source_msg_id],
    )
    assert (source_msg_id, "auto_filling", "running", None) in progress_calls
    assert (
        source_msg_id,
        "auto_filling",
        "error",
        {"updated": False, "error": "auto_fill_failed"},
    ) in progress_calls
    assert (
        source_msg_id,
        "done",
        "error",
        {"chunks_stored": 1},
    ) in progress_calls
    assert all(message_id == source_msg_id for message_id, _, _, _ in progress_calls)


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_preserves_partial_error_when_auto_fill_succeeds(monkeypatch):
    from app.services.rag import writeback as writeback_module

    source_msg_id = str(uuid.uuid4())
    progress_msg_id = str(uuid.uuid4())
    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock()

    progress_calls: list[tuple[str, str, str, dict | None]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status, detail))

    auto_fill = AsyncMock(return_value={"thought": "done", "applied": 1})

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[source_msg_id],
        execute_result={
            "progress_message_id": progress_msg_id,
            "status": "partial_error",
            "chunks_stored": 2,
            "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 1},
            "error": "compress_failed",
        },
    )

    auto_fill.assert_awaited_once_with(
        db,
        USER_ID,
        CHAR_ID,
        CONV_ID,
        source_message_ids=[source_msg_id],
    )
    assert result == {
        "status": "partial_error",
        "chunks_stored": 2,
        "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 1},
        "auto_fill": {"thought": "done", "applied": 1},
        "error": "compress_failed",
    }
    assert (progress_msg_id, "auto_filling", "running", None) in progress_calls
    assert (
        progress_msg_id,
        "auto_filling",
        "completed",
        {"updated": True},
    ) in progress_calls
    assert (
        progress_msg_id,
        "done",
        "error",
        {"chunks_stored": 2, "error": "compress_failed"},
    ) in progress_calls
    assert all(message_id == progress_msg_id for message_id, _, _, _ in progress_calls)


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_preserves_partial_error_when_auto_fill_succeeds_with_dual_source_messages(
    monkeypatch,
):
    from app.services.rag import writeback as writeback_module

    first_msg_id = str(uuid.uuid4())
    last_msg_id = str(uuid.uuid4())
    progress_msg_id = str(uuid.uuid4())
    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock()

    progress_calls: list[tuple[str, str, str, dict | None]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status, detail))

    auto_fill = AsyncMock(return_value={"thought": "done", "applied": 1})

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[first_msg_id, last_msg_id],
        execute_result={
            "progress_message_id": progress_msg_id,
            "status": "partial_error",
            "chunks_stored": 2,
            "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 1},
            "error": "compress_failed",
        },
    )

    auto_fill.assert_awaited_once_with(
        db,
        USER_ID,
        CHAR_ID,
        CONV_ID,
        source_message_ids=[first_msg_id, last_msg_id],
    )
    assert result == {
        "status": "partial_error",
        "chunks_stored": 2,
        "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 1},
        "auto_fill": {"thought": "done", "applied": 1},
        "error": "compress_failed",
    }
    assert (progress_msg_id, "auto_filling", "running", None) in progress_calls
    assert (
        progress_msg_id,
        "auto_filling",
        "completed",
        {"updated": True},
    ) in progress_calls
    assert (
        progress_msg_id,
        "done",
        "error",
        {"chunks_stored": 2, "error": "compress_failed"},
    ) in progress_calls
    assert all(message_id == progress_msg_id for message_id, _, _, _ in progress_calls)


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_partial_error_auto_fill_success_uses_source_message_when_progress_id_missing(
    monkeypatch,
):
    from app.services.rag import writeback as writeback_module

    source_msg_id = str(uuid.uuid4())
    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock()

    progress_calls: list[tuple[str, str, str, dict | None]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status, detail))

    auto_fill = AsyncMock(return_value={"thought": "done", "applied": 1})

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[source_msg_id],
        execute_result={
            "status": "partial_error",
            "chunks_stored": 2,
            "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 1},
            "error": "compress_failed",
        },
    )

    auto_fill.assert_awaited_once_with(
        db,
        USER_ID,
        CHAR_ID,
        CONV_ID,
        source_message_ids=[source_msg_id],
    )
    assert result == {
        "status": "partial_error",
        "chunks_stored": 2,
        "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 1},
        "auto_fill": {"thought": "done", "applied": 1},
        "error": "compress_failed",
    }
    assert (source_msg_id, "auto_filling", "running", None) in progress_calls
    assert (
        source_msg_id,
        "auto_filling",
        "completed",
        {"updated": True},
    ) in progress_calls
    assert (
        source_msg_id,
        "done",
        "error",
        {"chunks_stored": 2, "error": "compress_failed"},
    ) in progress_calls
    assert all(message_id == source_msg_id for message_id, _, _, _ in progress_calls)


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_partial_error_auto_fill_success_uses_last_source_message_when_progress_id_missing(
    monkeypatch,
):
    from app.services.rag import writeback as writeback_module

    first_msg_id = str(uuid.uuid4())
    last_msg_id = str(uuid.uuid4())
    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock()

    progress_calls: list[tuple[str, str, str, dict | None]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status, detail))

    auto_fill = AsyncMock(return_value={"thought": "done", "applied": 1})

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[first_msg_id, last_msg_id],
        execute_result={
            "status": "partial_error",
            "chunks_stored": 2,
            "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 1},
            "error": "compress_failed",
        },
    )

    auto_fill.assert_awaited_once_with(
        db,
        USER_ID,
        CHAR_ID,
        CONV_ID,
        source_message_ids=[first_msg_id, last_msg_id],
    )
    assert result == {
        "status": "partial_error",
        "chunks_stored": 2,
        "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 1},
        "auto_fill": {"thought": "done", "applied": 1},
        "error": "compress_failed",
    }
    assert (last_msg_id, "auto_filling", "running", None) in progress_calls
    assert (
        last_msg_id,
        "auto_filling",
        "completed",
        {"updated": True},
    ) in progress_calls
    assert (
        last_msg_id,
        "done",
        "error",
        {"chunks_stored": 2, "error": "compress_failed"},
    ) in progress_calls
    assert all(message_id == last_msg_id for message_id, _, _, _ in progress_calls)


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_partial_error_auto_fill_success_uses_last_source_message_when_progress_id_invalid(
    monkeypatch,
):
    from app.services.rag import writeback as writeback_module

    first_msg_id = str(uuid.uuid4())
    last_msg_id = str(uuid.uuid4())
    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock()

    progress_calls: list[tuple[str, str, str, dict | None]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status, detail))

    auto_fill = AsyncMock(return_value={"thought": "done", "applied": 1})

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[first_msg_id, last_msg_id],
        execute_result={
            "progress_message_id": "not-a-uuid",
            "status": "partial_error",
            "chunks_stored": 2,
            "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 1},
            "error": "compress_failed",
        },
    )

    auto_fill.assert_awaited_once_with(
        db,
        USER_ID,
        CHAR_ID,
        CONV_ID,
        source_message_ids=[first_msg_id, last_msg_id],
    )
    assert result == {
        "status": "partial_error",
        "chunks_stored": 2,
        "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 1},
        "auto_fill": {"thought": "done", "applied": 1},
        "error": "compress_failed",
    }
    assert (last_msg_id, "auto_filling", "running", None) in progress_calls
    assert (
        last_msg_id,
        "auto_filling",
        "completed",
        {"updated": True},
    ) in progress_calls
    assert (
        last_msg_id,
        "done",
        "error",
        {"chunks_stored": 2, "error": "compress_failed"},
    ) in progress_calls
    assert all(message_id == last_msg_id for message_id, _, _, _ in progress_calls)


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_partial_error_auto_fill_success_falls_back_when_progress_id_invalid(
    monkeypatch,
):
    from app.services.rag import writeback as writeback_module

    source_msg_id = str(uuid.uuid4())
    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock()

    progress_calls: list[tuple[str, str, str, dict | None]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status, detail))

    auto_fill = AsyncMock(return_value={"thought": "done", "applied": 1})

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[source_msg_id],
        execute_result={
            "progress_message_id": "not-a-uuid",
            "status": "partial_error",
            "chunks_stored": 2,
            "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 1},
            "error": "compress_failed",
        },
    )

    auto_fill.assert_awaited_once_with(
        db,
        USER_ID,
        CHAR_ID,
        CONV_ID,
        source_message_ids=[source_msg_id],
    )
    assert result == {
        "status": "partial_error",
        "chunks_stored": 2,
        "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 1},
        "auto_fill": {"thought": "done", "applied": 1},
        "error": "compress_failed",
    }
    assert (source_msg_id, "auto_filling", "running", None) in progress_calls
    assert (
        source_msg_id,
        "auto_filling",
        "completed",
        {"updated": True},
    ) in progress_calls
    assert (
        source_msg_id,
        "done",
        "error",
        {"chunks_stored": 2, "error": "compress_failed"},
    ) in progress_calls
    assert all(message_id == source_msg_id for message_id, _, _, _ in progress_calls)


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_preserves_partial_error_when_auto_fill_skips(monkeypatch):
    from app.services.rag import writeback as writeback_module

    source_msg_id = str(uuid.uuid4())
    progress_msg_id = str(uuid.uuid4())
    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock()

    progress_calls: list[tuple[str, str, str, dict | None]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status, detail))

    auto_fill = AsyncMock(return_value=None)

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[source_msg_id],
        execute_result={
            "progress_message_id": progress_msg_id,
            "status": "partial_error",
            "chunks_stored": 2,
            "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 1},
            "error": "compress_failed",
        },
    )

    auto_fill.assert_awaited_once_with(
        db,
        USER_ID,
        CHAR_ID,
        CONV_ID,
        source_message_ids=[source_msg_id],
    )
    assert result == {
        "status": "partial_error",
        "chunks_stored": 2,
        "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 1},
        "auto_fill": None,
        "error": "compress_failed",
    }
    assert (progress_msg_id, "auto_filling", "running", None) in progress_calls
    assert (
        progress_msg_id,
        "auto_filling",
        "skipped",
        {"updated": False},
    ) in progress_calls
    assert (
        progress_msg_id,
        "done",
        "error",
        {"chunks_stored": 2, "error": "compress_failed"},
    ) in progress_calls
    assert all(message_id == progress_msg_id for message_id, _, _, _ in progress_calls)


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_partial_error_uses_execute_progress_message_id(
    monkeypatch,
):
    from app.services.rag import writeback as writeback_module

    source_msg_id = str(uuid.uuid4())
    progress_msg_id = str(uuid.uuid4())
    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock()

    progress_calls: list[tuple[str, str, str, dict | None]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status, detail))

    auto_fill = AsyncMock(return_value=None)

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[source_msg_id],
        execute_result={
            "progress_message_id": progress_msg_id,
            "status": "partial_error",
            "chunks_stored": 2,
            "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 1},
            "error": "compress_failed",
        },
    )

    auto_fill.assert_awaited_once_with(
        db,
        USER_ID,
        CHAR_ID,
        CONV_ID,
        source_message_ids=[source_msg_id],
    )
    assert result == {
        "status": "partial_error",
        "chunks_stored": 2,
        "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 1},
        "auto_fill": None,
        "error": "compress_failed",
    }
    assert (progress_msg_id, "auto_filling", "running", None) in progress_calls
    assert (
        progress_msg_id,
        "auto_filling",
        "skipped",
        {"updated": False},
    ) in progress_calls
    assert (
        progress_msg_id,
        "done",
        "error",
        {"chunks_stored": 2, "error": "compress_failed"},
    ) in progress_calls
    assert all(message_id == progress_msg_id for message_id, _, _, _ in progress_calls)


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_partial_error_uses_execute_progress_message_id_with_dual_source_messages(
    monkeypatch,
):
    from app.services.rag import writeback as writeback_module

    first_msg_id = str(uuid.uuid4())
    last_msg_id = str(uuid.uuid4())
    progress_msg_id = str(uuid.uuid4())
    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock()

    progress_calls: list[tuple[str, str, str, dict | None]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status, detail))

    auto_fill = AsyncMock(return_value=None)

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[first_msg_id, last_msg_id],
        execute_result={
            "progress_message_id": progress_msg_id,
            "status": "partial_error",
            "chunks_stored": 2,
            "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 1},
            "error": "compress_failed",
        },
    )

    auto_fill.assert_awaited_once_with(
        db,
        USER_ID,
        CHAR_ID,
        CONV_ID,
        source_message_ids=[first_msg_id, last_msg_id],
    )
    assert result == {
        "status": "partial_error",
        "chunks_stored": 2,
        "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 1},
        "auto_fill": None,
        "error": "compress_failed",
    }
    assert (progress_msg_id, "auto_filling", "running", None) in progress_calls
    assert (
        progress_msg_id,
        "auto_filling",
        "skipped",
        {"updated": False},
    ) in progress_calls
    assert (
        progress_msg_id,
        "done",
        "error",
        {"chunks_stored": 2, "error": "compress_failed"},
    ) in progress_calls
    assert all(message_id == progress_msg_id for message_id, _, _, _ in progress_calls)


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_preserves_partial_error_when_auto_fill_fails(
    monkeypatch,
):
    from app.services.rag import writeback as writeback_module

    source_msg_id = str(uuid.uuid4())
    progress_msg_id = str(uuid.uuid4())
    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock()

    progress_calls: list[tuple[str, str, str, dict | None]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status, detail))

    auto_fill = AsyncMock(side_effect=RuntimeError("autofill boom"))

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[source_msg_id],
        execute_result={
            "progress_message_id": progress_msg_id,
            "status": "partial_error",
            "chunks_stored": 2,
            "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 1},
            "error": "compress_failed",
        },
    )

    assert result == {
        "status": "partial_error",
        "chunks_stored": 2,
        "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 1},
        "auto_fill": None,
        "error": "compress_failed",
    }
    assert (progress_msg_id, "auto_filling", "running", None) in progress_calls
    assert (
        progress_msg_id,
        "auto_filling",
        "error",
        {"updated": False, "error": "auto_fill_failed"},
    ) in progress_calls
    assert (
        progress_msg_id,
        "done",
        "error",
        {"chunks_stored": 2, "error": "compress_failed"},
    ) in progress_calls
    assert all(message_id == progress_msg_id for message_id, _, _, _ in progress_calls)


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_preserves_partial_error_when_auto_fill_fails_with_dual_source_messages(
    monkeypatch,
):
    from app.services.rag import writeback as writeback_module

    first_msg_id = str(uuid.uuid4())
    last_msg_id = str(uuid.uuid4())
    progress_msg_id = str(uuid.uuid4())
    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock()

    progress_calls: list[tuple[str, str, str, dict | None]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status, detail))

    auto_fill = AsyncMock(side_effect=RuntimeError("autofill boom"))

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[first_msg_id, last_msg_id],
        execute_result={
            "progress_message_id": progress_msg_id,
            "status": "partial_error",
            "chunks_stored": 2,
            "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 1},
            "error": "compress_failed",
        },
    )

    assert result == {
        "status": "partial_error",
        "chunks_stored": 2,
        "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 1},
        "auto_fill": None,
        "error": "compress_failed",
    }
    auto_fill.assert_awaited_once_with(
        db,
        USER_ID,
        CHAR_ID,
        CONV_ID,
        source_message_ids=[first_msg_id, last_msg_id],
    )
    assert (progress_msg_id, "auto_filling", "running", None) in progress_calls
    assert (
        progress_msg_id,
        "auto_filling",
        "error",
        {"updated": False, "error": "auto_fill_failed"},
    ) in progress_calls
    assert (
        progress_msg_id,
        "done",
        "error",
        {"chunks_stored": 2, "error": "compress_failed"},
    ) in progress_calls
    assert all(message_id == progress_msg_id for message_id, _, _, _ in progress_calls)


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_partial_error_auto_fill_failure_uses_source_message_when_progress_id_missing(
    monkeypatch,
):
    from app.services.rag import writeback as writeback_module

    source_msg_id = str(uuid.uuid4())
    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock()

    progress_calls: list[tuple[str, str, str, dict | None]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status, detail))

    auto_fill = AsyncMock(side_effect=RuntimeError("autofill boom"))

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[source_msg_id],
        execute_result={
            "status": "partial_error",
            "chunks_stored": 2,
            "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 1},
            "error": "compress_failed",
        },
    )

    assert result == {
        "status": "partial_error",
        "chunks_stored": 2,
        "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 1},
        "auto_fill": None,
        "error": "compress_failed",
    }
    assert (source_msg_id, "auto_filling", "running", None) in progress_calls
    assert (
        source_msg_id,
        "auto_filling",
        "error",
        {"updated": False, "error": "auto_fill_failed"},
    ) in progress_calls
    assert (
        source_msg_id,
        "done",
        "error",
        {"chunks_stored": 2, "error": "compress_failed"},
    ) in progress_calls
    assert all(message_id == source_msg_id for message_id, _, _, _ in progress_calls)


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_partial_error_auto_fill_failure_uses_last_source_message_when_progress_id_missing(
    monkeypatch,
):
    from app.services.rag import writeback as writeback_module

    first_msg_id = str(uuid.uuid4())
    last_msg_id = str(uuid.uuid4())
    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock()

    progress_calls: list[tuple[str, str, str, dict | None]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status, detail))

    auto_fill = AsyncMock(side_effect=RuntimeError("autofill boom"))

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[first_msg_id, last_msg_id],
        execute_result={
            "status": "partial_error",
            "chunks_stored": 2,
            "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 1},
            "error": "compress_failed",
        },
    )

    assert result == {
        "status": "partial_error",
        "chunks_stored": 2,
        "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 1},
        "auto_fill": None,
        "error": "compress_failed",
    }
    auto_fill.assert_awaited_once_with(
        db,
        USER_ID,
        CHAR_ID,
        CONV_ID,
        source_message_ids=[first_msg_id, last_msg_id],
    )
    assert (last_msg_id, "auto_filling", "running", None) in progress_calls
    assert (
        last_msg_id,
        "auto_filling",
        "error",
        {"updated": False, "error": "auto_fill_failed"},
    ) in progress_calls
    assert (
        last_msg_id,
        "done",
        "error",
        {"chunks_stored": 2, "error": "compress_failed"},
    ) in progress_calls
    assert all(message_id == last_msg_id for message_id, _, _, _ in progress_calls)


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_partial_error_auto_fill_failure_uses_last_source_message_when_progress_id_invalid(
    monkeypatch,
):
    from app.services.rag import writeback as writeback_module

    first_msg_id = str(uuid.uuid4())
    last_msg_id = str(uuid.uuid4())
    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock()

    progress_calls: list[tuple[str, str, str, dict | None]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status, detail))

    auto_fill = AsyncMock(side_effect=RuntimeError("autofill boom"))

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[first_msg_id, last_msg_id],
        execute_result={
            "progress_message_id": "not-a-uuid",
            "status": "partial_error",
            "chunks_stored": 2,
            "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 1},
            "error": "compress_failed",
        },
    )

    assert result == {
        "status": "partial_error",
        "chunks_stored": 2,
        "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 1},
        "auto_fill": None,
        "error": "compress_failed",
    }
    auto_fill.assert_awaited_once_with(
        db,
        USER_ID,
        CHAR_ID,
        CONV_ID,
        source_message_ids=[first_msg_id, last_msg_id],
    )
    assert (last_msg_id, "auto_filling", "running", None) in progress_calls
    assert (
        last_msg_id,
        "auto_filling",
        "error",
        {"updated": False, "error": "auto_fill_failed"},
    ) in progress_calls
    assert (
        last_msg_id,
        "done",
        "error",
        {"chunks_stored": 2, "error": "compress_failed"},
    ) in progress_calls
    assert all(message_id == last_msg_id for message_id, _, _, _ in progress_calls)


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_partial_error_uses_source_message_when_progress_id_missing(
    monkeypatch,
):
    from app.services.rag import writeback as writeback_module

    source_msg_id = str(uuid.uuid4())
    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock()

    progress_calls: list[tuple[str, str, str, dict | None]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status, detail))

    auto_fill = AsyncMock(return_value=None)

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[source_msg_id],
        execute_result={
            "status": "partial_error",
            "chunks_stored": 2,
            "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 1},
            "error": "compress_failed",
        },
    )

    auto_fill.assert_awaited_once_with(
        db,
        USER_ID,
        CHAR_ID,
        CONV_ID,
        source_message_ids=[source_msg_id],
    )
    assert result == {
        "status": "partial_error",
        "chunks_stored": 2,
        "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 1},
        "auto_fill": None,
        "error": "compress_failed",
    }
    assert (source_msg_id, "auto_filling", "running", None) in progress_calls
    assert (
        source_msg_id,
        "auto_filling",
        "skipped",
        {"updated": False},
    ) in progress_calls
    assert (
        source_msg_id,
        "done",
        "error",
        {"chunks_stored": 2, "error": "compress_failed"},
    ) in progress_calls


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_partial_error_uses_last_source_message_when_progress_id_missing(
    monkeypatch,
):
    from app.services.rag import writeback as writeback_module

    first_msg_id = str(uuid.uuid4())
    last_msg_id = str(uuid.uuid4())
    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock()

    progress_calls: list[tuple[str, str, str, dict | None]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status, detail))

    auto_fill = AsyncMock(return_value=None)

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[first_msg_id, last_msg_id],
        execute_result={
            "status": "partial_error",
            "chunks_stored": 2,
            "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 1},
            "error": "compress_failed",
        },
    )

    auto_fill.assert_awaited_once_with(
        db,
        USER_ID,
        CHAR_ID,
        CONV_ID,
        source_message_ids=[first_msg_id, last_msg_id],
    )
    assert result == {
        "status": "partial_error",
        "chunks_stored": 2,
        "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 1},
        "auto_fill": None,
        "error": "compress_failed",
    }
    assert (last_msg_id, "auto_filling", "running", None) in progress_calls
    assert (
        last_msg_id,
        "auto_filling",
        "skipped",
        {"updated": False},
    ) in progress_calls
    assert (
        last_msg_id,
        "done",
        "error",
        {"chunks_stored": 2, "error": "compress_failed"},
    ) in progress_calls
    assert all(message_id == last_msg_id for message_id, _, _, _ in progress_calls)


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_partial_error_uses_last_source_message_when_progress_id_invalid(
    monkeypatch,
):
    from app.services.rag import writeback as writeback_module

    first_msg_id = str(uuid.uuid4())
    last_msg_id = str(uuid.uuid4())
    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock()

    progress_calls: list[tuple[str, str, str, dict | None]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status, detail))

    auto_fill = AsyncMock(return_value=None)

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[first_msg_id, last_msg_id],
        execute_result={
            "progress_message_id": "not-a-uuid",
            "status": "partial_error",
            "chunks_stored": 2,
            "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 1},
            "error": "compress_failed",
        },
    )

    auto_fill.assert_awaited_once_with(
        db,
        USER_ID,
        CHAR_ID,
        CONV_ID,
        source_message_ids=[first_msg_id, last_msg_id],
    )
    assert result == {
        "status": "partial_error",
        "chunks_stored": 2,
        "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 1},
        "auto_fill": None,
        "error": "compress_failed",
    }
    assert (last_msg_id, "auto_filling", "running", None) in progress_calls
    assert (
        last_msg_id,
        "auto_filling",
        "skipped",
        {"updated": False},
    ) in progress_calls
    assert (
        last_msg_id,
        "done",
        "error",
        {"chunks_stored": 2, "error": "compress_failed"},
    ) in progress_calls
    assert all(message_id == last_msg_id for message_id, _, _, _ in progress_calls)


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_partial_error_auto_fill_failure_falls_back_when_progress_id_invalid(
    monkeypatch,
):
    from app.services.rag import writeback as writeback_module

    source_msg_id = str(uuid.uuid4())
    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock()

    progress_calls: list[tuple[str, str, str, dict | None]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status, detail))

    auto_fill = AsyncMock(side_effect=RuntimeError("autofill boom"))

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[source_msg_id],
        execute_result={
            "progress_message_id": "not-a-uuid",
            "status": "partial_error",
            "chunks_stored": 2,
            "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 1},
            "error": "compress_failed",
        },
    )

    assert result == {
        "status": "partial_error",
        "chunks_stored": 2,
        "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 1},
        "auto_fill": None,
        "error": "compress_failed",
    }
    assert (source_msg_id, "auto_filling", "running", None) in progress_calls
    assert (
        source_msg_id,
        "auto_filling",
        "error",
        {"updated": False, "error": "auto_fill_failed"},
    ) in progress_calls
    assert (
        source_msg_id,
        "done",
        "error",
        {"chunks_stored": 2, "error": "compress_failed"},
    ) in progress_calls
    assert all(message_id == source_msg_id for message_id, _, _, _ in progress_calls)


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_partial_error_falls_back_when_progress_id_invalid(
    monkeypatch,
):
    from app.services.rag import writeback as writeback_module

    source_msg_id = str(uuid.uuid4())
    db = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    db.execute = AsyncMock()

    progress_calls: list[tuple[str, str, str, dict | None]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status, detail))

    auto_fill = AsyncMock(return_value=None)

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[source_msg_id],
        execute_result={
            "progress_message_id": "not-a-uuid",
            "status": "partial_error",
            "chunks_stored": 2,
            "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 1},
            "error": "compress_failed",
        },
    )

    auto_fill.assert_awaited_once_with(
        db,
        USER_ID,
        CHAR_ID,
        CONV_ID,
        source_message_ids=[source_msg_id],
    )
    assert result == {
        "status": "partial_error",
        "chunks_stored": 2,
        "compression": {"world_anchor_compressed": False, "character_dynamics_compressed": 1},
        "auto_fill": None,
        "error": "compress_failed",
    }
    assert (source_msg_id, "auto_filling", "running", None) in progress_calls
    assert (
        source_msg_id,
        "auto_filling",
        "skipped",
        {"updated": False},
    ) in progress_calls
    assert (
        source_msg_id,
        "done",
        "error",
        {"chunks_stored": 2, "error": "compress_failed"},
    ) in progress_calls


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_skipped_status_writes_done_skipped(monkeypatch):
    from app.services.rag import writeback as writeback_module

    source_msg_id = str(uuid.uuid4())
    progress_msg_id = str(uuid.uuid4())
    finish_progress = AsyncMock()
    set_progress = AsyncMock(side_effect=AssertionError("_set_progress should not run"))
    auto_fill = AsyncMock(side_effect=AssertionError("auto_fill_if_due should not run"))
    async_session = MagicMock(side_effect=AssertionError("async_session should not run"))

    monkeypatch.setattr(writeback_module, "_finish_progress", finish_progress)
    monkeypatch.setattr(writeback_module, "_set_progress", set_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)
    monkeypatch.setattr(writeback_module, "async_session", async_session)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[source_msg_id],
        execute_result={
            "progress_message_id": progress_msg_id,
            "status": "skipped_rebuild_in_progress",
            "chunks_stored": 0,
            "compression": None,
            "error": None,
        },
    )

    assert result == {"status": "skipped_rebuild_in_progress"}
    finish_progress.assert_awaited_once_with(
        str(USER_ID),
        progress_msg_id,
        "skipped",
        {"reason": "skipped_rebuild_in_progress"},
    )
    async_session.assert_not_called()
    auto_fill.assert_not_awaited()
    set_progress.assert_not_awaited()


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_skipped_status_writes_done_skipped_with_dual_source_messages(
    monkeypatch,
):
    from app.services.rag import writeback as writeback_module

    first_msg_id = str(uuid.uuid4())
    last_msg_id = str(uuid.uuid4())
    progress_msg_id = str(uuid.uuid4())
    finish_progress = AsyncMock()
    set_progress = AsyncMock(side_effect=AssertionError("_set_progress should not run"))
    auto_fill = AsyncMock(side_effect=AssertionError("auto_fill_if_due should not run"))
    async_session = MagicMock(side_effect=AssertionError("async_session should not run"))

    monkeypatch.setattr(writeback_module, "_finish_progress", finish_progress)
    monkeypatch.setattr(writeback_module, "_set_progress", set_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)
    monkeypatch.setattr(writeback_module, "async_session", async_session)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[first_msg_id, last_msg_id],
        execute_result={
            "progress_message_id": progress_msg_id,
            "status": "skipped_rebuild_in_progress",
            "chunks_stored": 0,
            "compression": None,
            "error": None,
        },
    )

    assert result == {"status": "skipped_rebuild_in_progress"}
    finish_progress.assert_awaited_once_with(
        str(USER_ID),
        progress_msg_id,
        "skipped",
        {"reason": "skipped_rebuild_in_progress"},
    )
    async_session.assert_not_called()
    auto_fill.assert_not_awaited()
    set_progress.assert_not_awaited()


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_skipped_status_falls_back_when_progress_id_invalid(
    monkeypatch,
):
    from app.services.rag import writeback as writeback_module

    source_msg_id = str(uuid.uuid4())
    finish_progress = AsyncMock()
    set_progress = AsyncMock(side_effect=AssertionError("_set_progress should not run"))
    auto_fill = AsyncMock(side_effect=AssertionError("auto_fill_if_due should not run"))
    async_session = MagicMock(side_effect=AssertionError("async_session should not run"))

    monkeypatch.setattr(writeback_module, "_finish_progress", finish_progress)
    monkeypatch.setattr(writeback_module, "_set_progress", set_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)
    monkeypatch.setattr(writeback_module, "async_session", async_session)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[source_msg_id],
        execute_result={
            "progress_message_id": "not-a-uuid",
            "status": "skipped_rebuild_in_progress",
            "chunks_stored": 0,
            "compression": None,
            "error": None,
        },
    )

    assert result == {"status": "skipped_rebuild_in_progress"}
    finish_progress.assert_awaited_once_with(
        str(USER_ID),
        source_msg_id,
        "skipped",
        {"reason": "skipped_rebuild_in_progress"},
    )
    async_session.assert_not_called()
    auto_fill.assert_not_awaited()
    set_progress.assert_not_awaited()


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_skipped_status_uses_source_message_when_progress_id_missing(
    monkeypatch,
):
    from app.services.rag import writeback as writeback_module

    source_msg_id = str(uuid.uuid4())
    finish_progress = AsyncMock()
    set_progress = AsyncMock(side_effect=AssertionError("_set_progress should not run"))
    auto_fill = AsyncMock(side_effect=AssertionError("auto_fill_if_due should not run"))
    async_session = MagicMock(side_effect=AssertionError("async_session should not run"))

    monkeypatch.setattr(writeback_module, "_finish_progress", finish_progress)
    monkeypatch.setattr(writeback_module, "_set_progress", set_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)
    monkeypatch.setattr(writeback_module, "async_session", async_session)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[source_msg_id],
        execute_result={
            "status": "skipped_rebuild_in_progress",
            "chunks_stored": 0,
            "compression": None,
            "error": None,
        },
    )

    assert result == {"status": "skipped_rebuild_in_progress"}
    finish_progress.assert_awaited_once_with(
        str(USER_ID),
        source_msg_id,
        "skipped",
        {"reason": "skipped_rebuild_in_progress"},
    )
    async_session.assert_not_called()
    auto_fill.assert_not_awaited()
    set_progress.assert_not_awaited()


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_skipped_status_uses_last_source_message_when_progress_id_missing(
    monkeypatch,
):
    from app.services.rag import writeback as writeback_module

    first_msg_id = str(uuid.uuid4())
    last_msg_id = str(uuid.uuid4())
    finish_progress = AsyncMock()
    set_progress = AsyncMock(side_effect=AssertionError("_set_progress should not run"))
    auto_fill = AsyncMock(side_effect=AssertionError("auto_fill_if_due should not run"))
    async_session = MagicMock(side_effect=AssertionError("async_session should not run"))

    monkeypatch.setattr(writeback_module, "_finish_progress", finish_progress)
    monkeypatch.setattr(writeback_module, "_set_progress", set_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)
    monkeypatch.setattr(writeback_module, "async_session", async_session)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[first_msg_id, last_msg_id],
        execute_result={
            "status": "skipped_rebuild_in_progress",
            "chunks_stored": 0,
            "compression": None,
            "error": None,
        },
    )

    assert result == {"status": "skipped_rebuild_in_progress"}
    finish_progress.assert_awaited_once_with(
        str(USER_ID),
        last_msg_id,
        "skipped",
        {"reason": "skipped_rebuild_in_progress"},
    )
    async_session.assert_not_called()
    auto_fill.assert_not_awaited()
    set_progress.assert_not_awaited()


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_skipped_status_uses_last_source_message_when_progress_id_invalid(
    monkeypatch,
):
    from app.services.rag import writeback as writeback_module

    first_msg_id = str(uuid.uuid4())
    last_msg_id = str(uuid.uuid4())
    finish_progress = AsyncMock()
    set_progress = AsyncMock(side_effect=AssertionError("_set_progress should not run"))
    auto_fill = AsyncMock(side_effect=AssertionError("auto_fill_if_due should not run"))
    async_session = MagicMock(side_effect=AssertionError("async_session should not run"))

    monkeypatch.setattr(writeback_module, "_finish_progress", finish_progress)
    monkeypatch.setattr(writeback_module, "_set_progress", set_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)
    monkeypatch.setattr(writeback_module, "async_session", async_session)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[first_msg_id, last_msg_id],
        execute_result={
            "progress_message_id": "not-a-uuid",
            "status": "skipped_rebuild_in_progress",
            "chunks_stored": 0,
            "compression": None,
            "error": None,
        },
    )

    assert result == {"status": "skipped_rebuild_in_progress"}
    finish_progress.assert_awaited_once_with(
        str(USER_ID),
        last_msg_id,
        "skipped",
        {"reason": "skipped_rebuild_in_progress"},
    )
    async_session.assert_not_called()
    auto_fill.assert_not_awaited()
    set_progress.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("skipped_status", ["no_messages", "no_chunks"])
async def test_memory_writeback_finalize_task_other_skipped_statuses_bypass_auto_fill(
    monkeypatch,
    skipped_status: str,
):
    from app.services.rag import writeback as writeback_module

    source_msg_id = str(uuid.uuid4())
    progress_msg_id = str(uuid.uuid4())
    finish_progress = AsyncMock()
    set_progress = AsyncMock(side_effect=AssertionError("_set_progress should not run"))
    auto_fill = AsyncMock(side_effect=AssertionError("auto_fill_if_due should not run"))
    async_session = MagicMock(side_effect=AssertionError("async_session should not run"))

    monkeypatch.setattr(writeback_module, "_finish_progress", finish_progress)
    monkeypatch.setattr(writeback_module, "_set_progress", set_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)
    monkeypatch.setattr(writeback_module, "async_session", async_session)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[source_msg_id],
        execute_result={
            "progress_message_id": progress_msg_id,
            "status": skipped_status,
            "chunks_stored": 0,
            "compression": None,
            "error": None,
        },
    )

    assert result == {"status": skipped_status}
    finish_progress.assert_awaited_once_with(
        str(USER_ID),
        progress_msg_id,
        "skipped",
        {"reason": skipped_status},
    )
    async_session.assert_not_called()
    set_progress.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("skipped_status", ["no_messages", "no_chunks"])
async def test_memory_writeback_finalize_task_other_skipped_statuses_bypass_auto_fill_with_dual_source_messages(
    monkeypatch,
    skipped_status: str,
):
    from app.services.rag import writeback as writeback_module

    first_msg_id = str(uuid.uuid4())
    last_msg_id = str(uuid.uuid4())
    progress_msg_id = str(uuid.uuid4())
    finish_progress = AsyncMock()
    set_progress = AsyncMock(side_effect=AssertionError("_set_progress should not run"))
    auto_fill = AsyncMock(side_effect=AssertionError("auto_fill_if_due should not run"))
    async_session = MagicMock(side_effect=AssertionError("async_session should not run"))

    monkeypatch.setattr(writeback_module, "_finish_progress", finish_progress)
    monkeypatch.setattr(writeback_module, "_set_progress", set_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)
    monkeypatch.setattr(writeback_module, "async_session", async_session)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[first_msg_id, last_msg_id],
        execute_result={
            "progress_message_id": progress_msg_id,
            "status": skipped_status,
            "chunks_stored": 0,
            "compression": None,
            "error": None,
        },
    )

    assert result == {"status": skipped_status}
    finish_progress.assert_awaited_once_with(
        str(USER_ID),
        progress_msg_id,
        "skipped",
        {"reason": skipped_status},
    )
    async_session.assert_not_called()
    set_progress.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("skipped_status", ["no_messages", "no_chunks"])
async def test_memory_writeback_finalize_task_other_skipped_statuses_fall_back_when_progress_id_invalid(
    monkeypatch,
    skipped_status: str,
):
    from app.services.rag import writeback as writeback_module

    source_msg_id = str(uuid.uuid4())
    finish_progress = AsyncMock()
    set_progress = AsyncMock(side_effect=AssertionError("_set_progress should not run"))
    auto_fill = AsyncMock(side_effect=AssertionError("auto_fill_if_due should not run"))
    async_session = MagicMock(side_effect=AssertionError("async_session should not run"))

    monkeypatch.setattr(writeback_module, "_finish_progress", finish_progress)
    monkeypatch.setattr(writeback_module, "_set_progress", set_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)
    monkeypatch.setattr(writeback_module, "async_session", async_session)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[source_msg_id],
        execute_result={
            "progress_message_id": "not-a-uuid",
            "status": skipped_status,
            "chunks_stored": 0,
            "compression": None,
            "error": None,
        },
    )

    assert result == {"status": skipped_status}
    finish_progress.assert_awaited_once_with(
        str(USER_ID),
        source_msg_id,
        "skipped",
        {"reason": skipped_status},
    )
    async_session.assert_not_called()
    auto_fill.assert_not_awaited()
    set_progress.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("skipped_status", ["no_messages", "no_chunks"])
async def test_memory_writeback_finalize_task_other_skipped_statuses_use_source_message_when_progress_id_missing(
    monkeypatch,
    skipped_status: str,
):
    from app.services.rag import writeback as writeback_module

    source_msg_id = str(uuid.uuid4())
    finish_progress = AsyncMock()
    set_progress = AsyncMock(side_effect=AssertionError("_set_progress should not run"))
    auto_fill = AsyncMock(side_effect=AssertionError("auto_fill_if_due should not run"))
    async_session = MagicMock(side_effect=AssertionError("async_session should not run"))

    monkeypatch.setattr(writeback_module, "_finish_progress", finish_progress)
    monkeypatch.setattr(writeback_module, "_set_progress", set_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)
    monkeypatch.setattr(writeback_module, "async_session", async_session)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[source_msg_id],
        execute_result={
            "status": skipped_status,
            "chunks_stored": 0,
            "compression": None,
            "error": None,
        },
    )

    assert result == {"status": skipped_status}
    finish_progress.assert_awaited_once_with(
        str(USER_ID),
        source_msg_id,
        "skipped",
        {"reason": skipped_status},
    )
    async_session.assert_not_called()
    auto_fill.assert_not_awaited()
    set_progress.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("skipped_status", ["no_messages", "no_chunks"])
async def test_memory_writeback_finalize_task_other_skipped_statuses_use_last_source_message_when_progress_id_invalid(
    monkeypatch,
    skipped_status: str,
):
    from app.services.rag import writeback as writeback_module

    first_msg_id = str(uuid.uuid4())
    last_msg_id = str(uuid.uuid4())
    finish_progress = AsyncMock()
    set_progress = AsyncMock(side_effect=AssertionError("_set_progress should not run"))
    auto_fill = AsyncMock(side_effect=AssertionError("auto_fill_if_due should not run"))
    async_session = MagicMock(side_effect=AssertionError("async_session should not run"))

    monkeypatch.setattr(writeback_module, "_finish_progress", finish_progress)
    monkeypatch.setattr(writeback_module, "_set_progress", set_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)
    monkeypatch.setattr(writeback_module, "async_session", async_session)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[first_msg_id, last_msg_id],
        execute_result={
            "progress_message_id": "not-a-uuid",
            "status": skipped_status,
            "chunks_stored": 0,
            "compression": None,
            "error": None,
        },
    )

    assert result == {"status": skipped_status}
    finish_progress.assert_awaited_once_with(
        str(USER_ID),
        last_msg_id,
        "skipped",
        {"reason": skipped_status},
    )
    async_session.assert_not_called()
    auto_fill.assert_not_awaited()
    set_progress.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("skipped_status", ["no_messages", "no_chunks"])
async def test_memory_writeback_finalize_task_other_skipped_statuses_use_last_source_message_when_progress_id_missing(
    monkeypatch,
    skipped_status: str,
):
    from app.services.rag import writeback as writeback_module

    first_msg_id = str(uuid.uuid4())
    last_msg_id = str(uuid.uuid4())
    finish_progress = AsyncMock()
    set_progress = AsyncMock(side_effect=AssertionError("_set_progress should not run"))
    auto_fill = AsyncMock(side_effect=AssertionError("auto_fill_if_due should not run"))
    async_session = MagicMock(side_effect=AssertionError("async_session should not run"))

    monkeypatch.setattr(writeback_module, "_finish_progress", finish_progress)
    monkeypatch.setattr(writeback_module, "_set_progress", set_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)
    monkeypatch.setattr(writeback_module, "async_session", async_session)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[first_msg_id, last_msg_id],
        execute_result={
            "status": skipped_status,
            "chunks_stored": 0,
            "compression": None,
            "error": None,
        },
    )

    assert result == {"status": skipped_status}
    finish_progress.assert_awaited_once_with(
        str(USER_ID),
        last_msg_id,
        "skipped",
        {"reason": skipped_status},
    )
    async_session.assert_not_called()
    auto_fill.assert_not_awaited()
    set_progress.assert_not_awaited()


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_embedding_error_skips_auto_fill(monkeypatch):
    from app.services.rag import writeback as writeback_module

    source_msg_id = str(uuid.uuid4())
    progress_msg_id = str(uuid.uuid4())
    finish_progress = AsyncMock()
    set_progress = AsyncMock(side_effect=AssertionError("_set_progress should not run"))
    auto_fill = AsyncMock(side_effect=AssertionError("auto_fill_if_due should not run"))
    async_session = MagicMock(side_effect=AssertionError("async_session should not run"))

    monkeypatch.setattr(writeback_module, "_finish_progress", finish_progress)
    monkeypatch.setattr(writeback_module, "_set_progress", set_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)
    monkeypatch.setattr(writeback_module, "async_session", async_session)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[source_msg_id],
        execute_result={
            "progress_message_id": progress_msg_id,
            "status": "embedding_error",
            "chunks_stored": 0,
            "compression": None,
            "error": "boom",
        },
    )

    assert result == {
        "status": "embedding_error",
        "chunks_stored": 0,
        "compression": None,
        "auto_fill": None,
        "error": "boom",
    }
    finish_progress.assert_awaited_once_with(
        str(USER_ID),
        progress_msg_id,
        "error",
        {"chunks_stored": 0, "error": "boom"},
    )
    async_session.assert_not_called()
    set_progress.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status", "error_text"),
    [("embedding_error", "boom"), ("error", "writeback_failed")],
)
async def test_memory_writeback_finalize_task_error_status_uses_execute_progress_message_id_with_dual_source_messages(
    monkeypatch,
    status: str,
    error_text: str,
):
    from app.services.rag import writeback as writeback_module

    first_msg_id = str(uuid.uuid4())
    last_msg_id = str(uuid.uuid4())
    progress_msg_id = str(uuid.uuid4())
    finish_progress = AsyncMock()
    set_progress = AsyncMock(side_effect=AssertionError("_set_progress should not run"))
    auto_fill = AsyncMock(side_effect=AssertionError("auto_fill_if_due should not run"))
    async_session = MagicMock(side_effect=AssertionError("async_session should not run"))

    monkeypatch.setattr(writeback_module, "_finish_progress", finish_progress)
    monkeypatch.setattr(writeback_module, "_set_progress", set_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)
    monkeypatch.setattr(writeback_module, "async_session", async_session)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[first_msg_id, last_msg_id],
        execute_result={
            "progress_message_id": progress_msg_id,
            "status": status,
            "chunks_stored": 0,
            "compression": None,
            "error": error_text,
        },
    )

    assert result == {
        "status": status,
        "chunks_stored": 0,
        "compression": None,
        "auto_fill": None,
        "error": error_text,
    }
    finish_progress.assert_awaited_once_with(
        str(USER_ID),
        progress_msg_id,
        "error",
        {"chunks_stored": 0, "error": error_text},
    )
    async_session.assert_not_called()
    set_progress.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status", "error_text"),
    [("embedding_error", "boom"), ("error", "writeback_failed")],
)
async def test_memory_writeback_finalize_task_error_status_uses_last_source_message_when_progress_id_invalid(
    monkeypatch,
    status: str,
    error_text: str,
):
    from app.services.rag import writeback as writeback_module

    first_msg_id = str(uuid.uuid4())
    last_msg_id = str(uuid.uuid4())
    finish_progress = AsyncMock()
    set_progress = AsyncMock(side_effect=AssertionError("_set_progress should not run"))
    auto_fill = AsyncMock(side_effect=AssertionError("auto_fill_if_due should not run"))
    async_session = MagicMock(side_effect=AssertionError("async_session should not run"))

    monkeypatch.setattr(writeback_module, "_finish_progress", finish_progress)
    monkeypatch.setattr(writeback_module, "_set_progress", set_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)
    monkeypatch.setattr(writeback_module, "async_session", async_session)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[first_msg_id, last_msg_id],
        execute_result={
            "progress_message_id": "not-a-uuid",
            "status": status,
            "chunks_stored": 0,
            "compression": None,
            "error": error_text,
        },
    )

    assert result == {
        "status": status,
        "chunks_stored": 0,
        "compression": None,
        "auto_fill": None,
        "error": error_text,
    }
    finish_progress.assert_awaited_once_with(
        str(USER_ID),
        last_msg_id,
        "error",
        {"chunks_stored": 0, "error": error_text},
    )
    async_session.assert_not_called()
    auto_fill.assert_not_awaited()
    set_progress.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status", "error_text"),
    [("embedding_error", "boom"), ("error", "writeback_failed")],
)
async def test_memory_writeback_finalize_task_error_status_falls_back_when_progress_id_invalid(
    monkeypatch,
    status: str,
    error_text: str,
):
    from app.services.rag import writeback as writeback_module

    source_msg_id = str(uuid.uuid4())
    finish_progress = AsyncMock()
    set_progress = AsyncMock(side_effect=AssertionError("_set_progress should not run"))
    auto_fill = AsyncMock(side_effect=AssertionError("auto_fill_if_due should not run"))
    async_session = MagicMock(side_effect=AssertionError("async_session should not run"))

    monkeypatch.setattr(writeback_module, "_finish_progress", finish_progress)
    monkeypatch.setattr(writeback_module, "_set_progress", set_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)
    monkeypatch.setattr(writeback_module, "async_session", async_session)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[source_msg_id],
        execute_result={
            "progress_message_id": "not-a-uuid",
            "status": status,
            "chunks_stored": 0,
            "compression": None,
            "error": error_text,
        },
    )

    assert result == {
        "status": status,
        "chunks_stored": 0,
        "compression": None,
        "auto_fill": None,
        "error": error_text,
    }
    finish_progress.assert_awaited_once_with(
        str(USER_ID),
        source_msg_id,
        "error",
        {"chunks_stored": 0, "error": error_text},
    )
    async_session.assert_not_called()
    auto_fill.assert_not_awaited()
    set_progress.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status", "error_text"),
    [("embedding_error", "boom"), ("error", "writeback_failed")],
)
async def test_memory_writeback_finalize_task_error_status_uses_source_message_when_progress_id_missing(
    monkeypatch,
    status: str,
    error_text: str,
):
    from app.services.rag import writeback as writeback_module

    source_msg_id = str(uuid.uuid4())
    finish_progress = AsyncMock()
    set_progress = AsyncMock(side_effect=AssertionError("_set_progress should not run"))
    auto_fill = AsyncMock(side_effect=AssertionError("auto_fill_if_due should not run"))
    async_session = MagicMock(side_effect=AssertionError("async_session should not run"))

    monkeypatch.setattr(writeback_module, "_finish_progress", finish_progress)
    monkeypatch.setattr(writeback_module, "_set_progress", set_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)
    monkeypatch.setattr(writeback_module, "async_session", async_session)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[source_msg_id],
        execute_result={
            "status": status,
            "chunks_stored": 0,
            "compression": None,
            "error": error_text,
        },
    )

    assert result == {
        "status": status,
        "chunks_stored": 0,
        "compression": None,
        "auto_fill": None,
        "error": error_text,
    }
    finish_progress.assert_awaited_once_with(
        str(USER_ID),
        source_msg_id,
        "error",
        {"chunks_stored": 0, "error": error_text},
    )
    async_session.assert_not_called()
    auto_fill.assert_not_awaited()
    set_progress.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status", "error_text"),
    [("embedding_error", "boom"), ("error", "writeback_failed")],
)
async def test_memory_writeback_finalize_task_error_status_uses_last_source_message_when_progress_id_missing(
    monkeypatch,
    status: str,
    error_text: str,
):
    from app.services.rag import writeback as writeback_module

    first_msg_id = str(uuid.uuid4())
    last_msg_id = str(uuid.uuid4())
    finish_progress = AsyncMock()
    set_progress = AsyncMock(side_effect=AssertionError("_set_progress should not run"))
    auto_fill = AsyncMock(side_effect=AssertionError("auto_fill_if_due should not run"))
    async_session = MagicMock(side_effect=AssertionError("async_session should not run"))

    monkeypatch.setattr(writeback_module, "_finish_progress", finish_progress)
    monkeypatch.setattr(writeback_module, "_set_progress", set_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)
    monkeypatch.setattr(writeback_module, "async_session", async_session)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[first_msg_id, last_msg_id],
        execute_result={
            "status": status,
            "chunks_stored": 0,
            "compression": None,
            "error": error_text,
        },
    )

    assert result == {
        "status": status,
        "chunks_stored": 0,
        "compression": None,
        "auto_fill": None,
        "error": error_text,
    }
    finish_progress.assert_awaited_once_with(
        str(USER_ID),
        last_msg_id,
        "error",
        {"chunks_stored": 0, "error": error_text},
    )
    async_session.assert_not_called()
    auto_fill.assert_not_awaited()
    set_progress.assert_not_awaited()


@pytest.mark.asyncio
async def test_memory_writeback_finalize_task_generic_error_skips_auto_fill(monkeypatch):
    from app.services.rag import writeback as writeback_module

    source_msg_id = str(uuid.uuid4())
    progress_msg_id = str(uuid.uuid4())
    finish_progress = AsyncMock()
    set_progress = AsyncMock(side_effect=AssertionError("_set_progress should not run"))
    auto_fill = AsyncMock(side_effect=AssertionError("auto_fill_if_due should not run"))
    async_session = MagicMock(side_effect=AssertionError("async_session should not run"))

    monkeypatch.setattr(writeback_module, "_finish_progress", finish_progress)
    monkeypatch.setattr(writeback_module, "_set_progress", set_progress)
    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", auto_fill)
    monkeypatch.setattr(writeback_module, "async_session", async_session)

    result = await writeback_module.memory_writeback_finalize_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[source_msg_id],
        execute_result={
            "progress_message_id": progress_msg_id,
            "status": "error",
            "chunks_stored": 0,
            "compression": None,
            "error": "writeback_failed",
        },
    )

    assert result == {
        "status": "error",
        "chunks_stored": 0,
        "compression": None,
        "auto_fill": None,
        "error": "writeback_failed",
    }
    finish_progress.assert_awaited_once_with(
        str(USER_ID),
        progress_msg_id,
        "error",
        {"chunks_stored": 0, "error": "writeback_failed"},
    )
    async_session.assert_not_called()
    set_progress.assert_not_awaited()
