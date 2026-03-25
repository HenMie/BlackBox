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
HIDDEN_RECALL_FIXTURE = json.loads(
    (FIXTURES_DIR / "chat_hidden_memory_recall_contracts.json").read_text()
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


def _event_payloads(events: list[tuple[str, dict]], event_name: str) -> list[dict]:
    return [data for name, data in events if name == event_name]


@pytest.mark.asyncio
async def test_chat_hidden_memory_recall_contract(monkeypatch, mock_db):
    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()

    parent_message = make_message(
        id=uuid.uuid4(),
        conversation_id=CONV_ID,
        role="user",
        content="remember",
    )

    async def _fake_resolve(db, user_id, task_type):
        adapter = MagicMock()
        adapter.provider = "openai"
        adapter.model = "gpt-4o"
        adapter.base_url = "https://api.openai.com/v1"

        async def _stream(messages, **kwargs):
            yield LLMStreamEvent(type="content", text="ok")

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
        world_anchor = None
        world_anchor_life_track = None
        mental_state = None
        characters = []
        events = []
        tasks = []

        def to_prompt_text(self):
            return "structured context"

    class _Retrieved:
        def __init__(self, content):
            self.content = content

    async def _fake_load_memory_context(*args, **kwargs):
        return _MemCtx()

    async def _fake_retrieve(*args, **kwargs):
        return [_Retrieved("chunk 1"), _Retrieved("chunk 2")]

    async def _fake_load_summaries_for_vector_hits(*args, **kwargs):
        return []

    async def _fake_load_recent_summaries(*args, **kwargs):
        return [{"summary": "recent summary", "turn_start": 1, "turn_end": 2}]

    from app.services.rag.query_rewriter import RewrittenQuery

    async def _fake_rewrite_query(*args, **kwargs):
        return RewrittenQuery(queries=["remember"], tables_hint=[])

    import app.services.rag.embedding as embedding_module
    import app.services.rag.reranker as reranker_module

    async def _fake_embed_texts(*args, **kwargs):
        return [[0.1]]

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
    monkeypatch.setattr(reranker_module, "rerank_chat_candidates", _fake_rerank_chat_candidates)

    character = AICharacter()
    character.id = conversation.character_id
    character.name = "Test Character"
    character.memory_recall_enabled = True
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
    monkeypatch.setattr(chat_module, "load_user_profile_context", _fake_load_user_profile_context)
    monkeypatch.setattr(chat_module, "resolve_sticker_markers", _fake_resolve_sticker_markers)
    monkeypatch.setattr(chat_module.RuntimeUsageService, "safe_record_usage", _fake_record_usage)

    events = []
    async for payload in chat_module.stream_chat_response(
        mock_db, USER_ID, conversation, parent_message
    ):
        events.append((payload["event"], json.loads(payload["data"])))

    assert [name for name, _ in events] == HIDDEN_RECALL_FIXTURE["hidden_memory_recall_reply"]
    prompt_inspect = _event_payloads(events, "prompt_inspect")[0]
    contract = HIDDEN_RECALL_FIXTURE["prompt_inspect_memory_sections"]
    section_keys = [section["key"] for section in prompt_inspect["sections"]]
    assert set(contract["section_keys_all_of"]).issubset(set(section_keys))

    sections_by_key = {section["key"]: section for section in prompt_inspect["sections"]}
    for item in contract["section_expectations"]:
        _assert_subset(
            sections_by_key[item["key"]],
            item["subset"],
            path=f"prompt_inspect.sections[{item['key']}]",
        )

    for event_name in HIDDEN_RECALL_FIXTURE["forbidden_events"]:
        assert _event_payloads(events, event_name) == []
