import inspect
import json
import re
import uuid
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.models.ai_character import AICharacter
from app.models.conversation import Conversation
from app.services import chat as chat_module
from app.services.llm.base import LLMStreamEvent
from tests.conftest import CONV_ID, USER_ID, make_message

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
CHAT_FIXTURE = json.loads((FIXTURES_DIR / "chat_sse_contracts.json").read_text())


def _catalog_by_event() -> dict[str, dict]:
    return {entry["event"]: entry for entry in CHAT_FIXTURE["catalog"]}


def _make_scalar_result(value):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=value)
    return result


def _make_scalars_result(values):
    result = MagicMock()
    result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=values)))
    return result


async def _fake_load_user_profile_context(*args, **kwargs):
    return {"username": "Tester", "persona": "", "signature": "", "birthday": ""}


async def _fake_load_template_config(*args, **kwargs):
    return {}


async def _fake_load_bound_template_blocks(*args, **kwargs):
    block = MagicMock()
    block.id = uuid.uuid4()
    block.role = "user"
    block.title = "User"
    block.content = "{{chat.current_input}}"
    block.enabled = True
    block.order_no = 0
    return [block]


async def _fake_resolve_sticker_markers(db, user_id, content):
    return content, []


async def _fake_record_usage(*args, **kwargs):
    return None


def _payload_keys(event_name: str, payload: dict) -> set[str]:
    return set(payload.keys())


@pytest.mark.asyncio
async def test_chat_sse_catalog_matches_source_literals():
    source = inspect.getsource(chat_module.stream_chat_response)
    source_events = re.findall(r'yield \{"event": "([a-z_]+)"', source)
    assert set(source_events) == set(_catalog_by_event())


@pytest.mark.asyncio
async def test_chat_sse_basic_golden_transcript_matches_fixture(monkeypatch, mock_db):
    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()

    parent_message = make_message(id=uuid.uuid4(), conversation_id=CONV_ID, content="hello")

    async def _fake_resolve(db, user_id, task_type):
        adapter = MagicMock()
        adapter.provider = "fake"
        adapter.model = "fake-model"

        async def _stream(*args, **kwargs):
            yield LLMStreamEvent(type="content", text="world")

        adapter.stream = _stream
        return adapter

    character = AICharacter()
    character.id = conversation.character_id
    character.memory_recall_enabled = False
    character.memory_write_enabled = False
    character.memory_recall_visible_in_chat = False
    character.memory_write_visible_in_chat = False

    mock_db.execute = AsyncMock(side_effect=[
        _make_scalars_result([]),
        _make_scalars_result([parent_message]),
        _make_scalar_result(character),
    ])
    mock_db.refresh = AsyncMock()
    mock_db.commit = AsyncMock()
    mock_db.add = MagicMock()

    monkeypatch.setattr(chat_module.ModelPolicy, "resolve", _fake_resolve)
    monkeypatch.setattr(chat_module, "load_template_config", _fake_load_template_config)
    monkeypatch.setattr(chat_module, "load_bound_template_blocks", _fake_load_bound_template_blocks)
    monkeypatch.setattr(chat_module, "load_user_profile_context", _fake_load_user_profile_context)
    monkeypatch.setattr(chat_module, "resolve_sticker_markers", _fake_resolve_sticker_markers)
    monkeypatch.setattr(chat_module.RuntimeUsageService, "safe_record_usage", _fake_record_usage)

    transcript = []
    async for payload in chat_module.stream_chat_response(mock_db, USER_ID, conversation, parent_message):
        event_name = payload["event"]
        data = json.loads(payload["data"])
        transcript.append(event_name)
        required = set(_catalog_by_event()[event_name]["required_keys"])
        assert required.issubset(_payload_keys(event_name, data))

    assert transcript == CHAT_FIXTURE["golden_transcripts"]["basic_text_reply"]


@pytest.mark.asyncio
async def test_chat_sse_memory_recall_step_sequence_matches_fixture(monkeypatch, mock_db):
    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()

    parent_message = make_message(id=uuid.uuid4(), conversation_id=CONV_ID, content="remember")

    async def _fake_resolve(db, user_id, task_type):
        adapter = MagicMock()
        adapter.provider = "fake"
        adapter.model = "fake-model"

        async def _stream(*args, **kwargs):
            yield LLMStreamEvent(type="content", text="ok")

        adapter.stream = _stream
        return adapter

    class _MemCtx:
        world_anchor = {"a": 1}
        mental_state = {"mood": "ok"}
        characters = [{"name": "Alice"}]
        chat_summaries = []
        events = []
        tasks = []

        def to_prompt_text(self):
            return "memory context"

    async def _fake_load_memory_context(*args, **kwargs):
        return _MemCtx()

    async def _fake_retrieve(*args, **kwargs):
        retrieved = MagicMock()
        retrieved.content = "rag chunk"
        return [retrieved]

    from app.services.rag.query_rewriter import RewrittenQuery

    async def _fake_rewrite_query(*args, **kwargs):
        return RewrittenQuery(queries=["remember"], tables_hint=["characters", "events", "tasks"])

    async def _fake_load_recent_summaries(*args, **kwargs):
        return []

    import app.services.rag.embedding as embedding_module

    async def _fake_embed_texts(*args, **kwargs):
        return [[0.1]]

    monkeypatch.setattr(embedding_module, "embed_texts", _fake_embed_texts)

    character = AICharacter()
    character.id = conversation.character_id
    character.memory_recall_enabled = True
    character.memory_write_enabled = False
    character.memory_recall_visible_in_chat = True
    character.memory_write_visible_in_chat = False

    mock_db.execute = AsyncMock(side_effect=[
        _make_scalars_result([]),
        _make_scalars_result([parent_message]),
        _make_scalar_result(character),
    ])
    mock_db.refresh = AsyncMock()
    mock_db.commit = AsyncMock()
    mock_db.add = MagicMock()

    monkeypatch.setattr(chat_module.ModelPolicy, "resolve", _fake_resolve)
    monkeypatch.setattr(chat_module, "load_memory_context", _fake_load_memory_context)
    monkeypatch.setattr(chat_module, "retrieve", _fake_retrieve)
    monkeypatch.setattr(chat_module, "rewrite_query", _fake_rewrite_query)
    monkeypatch.setattr(chat_module, "load_recent_summaries", _fake_load_recent_summaries)
    monkeypatch.setattr(chat_module, "load_template_config", _fake_load_template_config)
    monkeypatch.setattr(chat_module, "load_bound_template_blocks", _fake_load_bound_template_blocks)
    monkeypatch.setattr(chat_module, "load_user_profile_context", _fake_load_user_profile_context)
    monkeypatch.setattr(chat_module, "resolve_sticker_markers", _fake_resolve_sticker_markers)
    monkeypatch.setattr(chat_module.RuntimeUsageService, "safe_record_usage", _fake_record_usage)

    recall_steps = []
    async for payload in chat_module.stream_chat_response(mock_db, USER_ID, conversation, parent_message):
        if payload["event"] != "memory_recall_progress":
            continue
        data = json.loads(payload["data"])
        required = set(_catalog_by_event()["memory_recall_progress"]["required_keys"])
        assert required.issubset(set(data.keys()))
        recall_steps.append(data["step"])

    assert recall_steps == CHAT_FIXTURE["golden_transcripts"]["memory_recall_steps"]
