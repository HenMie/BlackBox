import json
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
SUCCESS_FIXTURE = json.loads(
    (FIXTURES_DIR / "chat_visible_memory_recall_progress_success_contracts.json").read_text()
)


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


async def _fake_resolve_sticker_markers(db, user_id, content):
    return content, []


async def _fake_record_usage(*args, **kwargs):
    return None


def _assert_subset(actual, expected, *, path: str = "payload"):
    if isinstance(expected, dict):
        assert isinstance(actual, dict), f"{path} should be dict"
        for key, value in expected.items():
            assert key in actual, f"{path}.{key} should exist"
            _assert_subset(actual[key], value, path=f"{path}.{key}")
        return
    assert actual == expected, f"{path} expected {expected!r}, got {actual!r}"


@pytest.mark.asyncio
async def test_chat_visible_memory_recall_progress_success_contract(
    monkeypatch,
    mock_db,
):
    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()

    parent_message = make_message(
        id=uuid.uuid4(),
        conversation_id=CONV_ID,
        role="user",
        content="recall",
    )

    async def _fake_resolve(db, user_id, task_type):
        adapter = MagicMock()
        adapter.provider = "openai"
        adapter.model = "gpt-4o"
        adapter.base_url = "https://api.openai.com/v1"

        async def _stream(messages, **kwargs):
            yield LLMStreamEvent(type="content", text="hello")

        adapter.stream = _stream
        return adapter

    async def _fake_load_bound_template_blocks(*args, **kwargs):
        blocks = []
        for role, content, order_no in [
            ("system", "persona", 0),
            ("user", "{{chat.current_input}}", 1),
        ]:
            block = MagicMock()
            block.id = uuid.uuid4()
            block.role = role
            block.title = role.title()
            block.content = content
            block.enabled = True
            block.order_no = order_no
            blocks.append(block)
        return blocks

    class _MemCtx:
        world_anchor = {"anchor": "yes"}
        world_anchor_life_track = None
        mental_state = {"mood": "ok"}
        characters = [{"name": "Alice"}, {"name": "Bob"}]
        events = [{"title": "Tea"}]
        tasks = [{"title": "Task", "status": "pending"}]

        def to_prompt_text(self):
            return "structured context"

    class _Retrieved:
        def __init__(self, content):
            self.content = content

    async def _fake_load_memory_context(*args, **kwargs):
        return _MemCtx()

    async def _fake_retrieve(*args, **kwargs):
        return [_Retrieved("chunk 1"), _Retrieved("chunk 2"), _Retrieved("chunk 3")]

    async def _fake_load_summaries_for_vector_hits(*args, **kwargs):
        return [
            {"chunk_index": 0, "position": "before", "summary": "before context"},
            {"chunk_index": 1, "position": "after", "summary": "after context"},
        ]

    async def _fake_load_recent_summaries(*args, **kwargs):
        return [
            {"summary": "recent one", "turn_start": 1, "turn_end": 2},
            {"summary": "recent two", "turn_start": 3, "turn_end": 4},
        ]

    from app.services.rag.query_rewriter import RewrittenQuery

    async def _fake_rewrite_query(*args, **kwargs):
        return RewrittenQuery(
            queries=["recall rewritten"],
            tables_hint=["characters", "events", "tasks"],
        )

    import app.services.rag.embedding as embedding_module
    import app.services.rag.reranker as reranker_module

    async def _fake_embed_texts(*args, **kwargs):
        return [[0.1, 0.2], [0.3, 0.4]]

    async def _fake_rerank_structured_candidates(
        db,
        user_id,
        character_id,
        query,
        candidates,
        *,
        keep_by_source,
    ):
        return candidates

    async def _fake_rerank_chat_candidates(
        db,
        user_id,
        character_id,
        query,
        candidates,
        *,
        keep_k,
    ):
        return candidates

    monkeypatch.setattr(embedding_module, "embed_texts", _fake_embed_texts)
    monkeypatch.setattr(
        reranker_module,
        "rerank_structured_candidates",
        _fake_rerank_structured_candidates,
    )
    monkeypatch.setattr(
        reranker_module,
        "rerank_chat_candidates",
        _fake_rerank_chat_candidates,
    )

    character = AICharacter()
    character.id = conversation.character_id
    character.name = "Test Character"
    character.memory_recall_enabled = True
    character.memory_write_enabled = False
    character.memory_recall_visible_in_chat = True
    character.memory_write_visible_in_chat = False

    mock_db.execute = AsyncMock(
        side_effect=[
            _make_scalars_result([]),
            _make_scalars_result([parent_message]),
            _make_scalar_result(character),
        ]
    )
    mock_db.refresh = AsyncMock()
    mock_db.commit = AsyncMock()
    mock_db.add = MagicMock()

    monkeypatch.setattr(chat_module.ModelPolicy, "resolve", _fake_resolve)
    monkeypatch.setattr(chat_module, "load_memory_context", _fake_load_memory_context)
    monkeypatch.setattr(chat_module, "retrieve", _fake_retrieve)
    monkeypatch.setattr(
        chat_module,
        "load_summaries_for_vector_hits",
        _fake_load_summaries_for_vector_hits,
    )
    monkeypatch.setattr(chat_module, "load_recent_summaries", _fake_load_recent_summaries)
    monkeypatch.setattr(chat_module, "rewrite_query", _fake_rewrite_query)
    monkeypatch.setattr(chat_module, "load_template_config", _fake_load_template_config)
    monkeypatch.setattr(
        chat_module,
        "load_bound_template_blocks",
        _fake_load_bound_template_blocks,
    )
    monkeypatch.setattr(
        chat_module,
        "load_user_profile_context",
        _fake_load_user_profile_context,
    )
    monkeypatch.setattr(
        chat_module,
        "resolve_sticker_markers",
        _fake_resolve_sticker_markers,
    )
    monkeypatch.setattr(
        chat_module.RuntimeUsageService,
        "safe_record_usage",
        _fake_record_usage,
    )

    recall_events = []
    async for payload in chat_module.stream_chat_response(
        mock_db, USER_ID, conversation, parent_message
    ):
        if payload["event"] == "memory_recall_progress":
            recall_events.append(json.loads(payload["data"]))

    step_order = [event["step"] for event in recall_events]
    assert step_order == SUCCESS_FIXTURE["memory_recall_steps"]

    by_step = {event["step"]: event for event in recall_events}

    for item in SUCCESS_FIXTURE["step_expectations"]:
        actual = {
            "status": by_step[item["step"]]["status"],
            "detail": by_step[item["step"]]["detail"],
        }
        _assert_subset(
            actual,
            item["subset"],
            path=f"memory_recall_progress[{item['step']}]",
        )

    _assert_subset(
        by_step["done"],
        SUCCESS_FIXTURE["done_subset"],
        path="memory_recall_progress[done]",
    )
