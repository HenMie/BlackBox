from __future__ import annotations

import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest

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

    progress_calls: list[tuple[str, str, str]] = []

    async def _capture_progress(user_id: str, message_id: str, step: str, status: str, detail=None):
        progress_calls.append((message_id, step, status))

    monkeypatch.setattr(writeback_module, "async_session", lambda: _SessionCtx(db))
    monkeypatch.setattr(writeback_module, "_is_rebuild_in_progress", AsyncMock(return_value=False))
    monkeypatch.setattr(writeback_module, "_set_progress", _capture_progress)
    monkeypatch.setattr(writeback_module, "chunk_by_turns", lambda msgs: [_Chunk("hello", [user_msg_id, assistant_msg_id])])
    monkeypatch.setattr(writeback_module, "embed_texts", AsyncMock(return_value=[[0.1, 0.2]]))
    monkeypatch.setattr(writeback_module, "score_importance", lambda text: 0.8)
    monkeypatch.setattr(writeback_module, "run_compression", AsyncMock(return_value={"ok": True}))

    async def _auto_fill(*args, **kwargs):
        return None

    async def _summary(*args, **kwargs):
        return None

    monkeypatch.setattr("app.services.table_fill.auto_fill_if_due", _auto_fill)
    monkeypatch.setattr("app.services.rag.summarizer.generate_summary_if_due", _summary)

    result_data = await writeback_module.memory_writeback_task(
        user_id=str(USER_ID),
        character_id=str(CHAR_ID),
        conversation_id=str(CONV_ID),
        message_ids=[user_msg_id, assistant_msg_id],
    )

    assert result_data["status"] == "ok"
    assert progress_calls
    assert all(message_id == assistant_msg_id for message_id, _, _ in progress_calls)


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
    monkeypatch.setattr(writeback_module, "chunk_by_turns", lambda msgs: [_Chunk("hello", [user_msg_id, assistant_msg_id])])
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
