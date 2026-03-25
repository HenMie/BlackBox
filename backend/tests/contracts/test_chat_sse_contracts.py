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
from app.services.llm.base import LLMRuntimePricing, LLMStreamEvent, UsageInfo
from tests.conftest import CONV_ID, USER_ID, make_message

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
CHAT_FIXTURE = json.loads((FIXTURES_DIR / "chat_sse_contracts.json").read_text())


def _catalog_by_event() -> dict[str, dict]:
    return {entry["event"]: entry for entry in CHAT_FIXTURE["catalog"]}


def _payload_contract(name: str) -> dict:
    return CHAT_FIXTURE["payload_contracts"][name]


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
async def test_chat_sse_catalog_matches_source_literals():
    source = inspect.getsource(chat_module.stream_chat_response)
    source_events = re.findall(r'"event"\s*:\s*"([a-z_]+)"', source)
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

    events = []
    async for payload in chat_module.stream_chat_response(mock_db, USER_ID, conversation, parent_message):
        event_name = payload["event"]
        data = json.loads(payload["data"])
        events.append((event_name, data))
        required = set(_catalog_by_event()[event_name]["required_keys"])
        assert required.issubset(_payload_keys(event_name, data))

    transcript = [name for name, _ in events]
    assert transcript == CHAT_FIXTURE["golden_transcripts"]["basic_text_reply"]
    start_payload = _event_payloads(events, "message_start")[0]
    _assert_subset(start_payload, _payload_contract("message_start")["subset"])


@pytest.mark.asyncio
async def test_chat_sse_message_start_regeneration_matches_fixture(monkeypatch, mock_db):
    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()

    parent_message = make_message(id=uuid.uuid4(), conversation_id=CONV_ID, content="hello")
    regen_group_id = uuid.uuid4()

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

    events = []
    async for payload in chat_module.stream_chat_response(
        mock_db,
        USER_ID,
        conversation,
        parent_message,
        regen_group_id=regen_group_id,
    ):
        events.append((payload["event"], json.loads(payload["data"])))

    start_payload = _event_payloads(events, "message_start")[0]
    _assert_subset(start_payload, _payload_contract("message_start_regeneration")["subset"])
    assert start_payload["regen_group_id"] == str(regen_group_id)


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


@pytest.mark.asyncio
async def test_chat_sse_memory_trigger_payload_matches_fixture_contract(monkeypatch, mock_db):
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
        world_anchor_life_track = None
        mental_state = {"mood": "ok"}
        characters = [{"name": "Alice"}]
        chat_summaries = [{"summary": "S"}]
        events = [{"title": "E"}]
        tasks = [{"title": "T", "status": "pending"}]

        def to_prompt_text(self):
            return "ctx"

    async def _fake_load_memory_context(*args, **kwargs):
        return _MemCtx()

    async def _fake_embed_text(*args, **kwargs):
        return [0.1]

    class _Retrieved:
        content = "x"

    async def _fake_retrieve(*args, **kwargs):
        return [_Retrieved(), _Retrieved(), _Retrieved()]

    async def _fake_load_bound_template_blocks(*args, **kwargs):
        block = MagicMock()
        block.id = uuid.uuid4()
        block.role = "user"
        block.title = "User"
        block.content = "{{chat.current_input}}"
        block.enabled = True
        block.order_no = 0
        return [block]

    from app.services.rag.query_rewriter import RewrittenQuery

    async def _fake_rewrite_query(*args, **kwargs):
        return RewrittenQuery(queries=["remember"], tables_hint=["characters", "events", "tasks"])

    async def _fake_load_recent_summaries(*args, **kwargs):
        return [{"summary": "S", "turn_start": 1, "turn_end": 5}]

    import app.services.rag.embedding as embedding_module

    async def _fake_embed_texts(*args, **kwargs):
        return [[0.1]]

    monkeypatch.setattr(embedding_module, "embed_texts", _fake_embed_texts)

    character = AICharacter()
    character.id = conversation.character_id
    character.memory_recall_enabled = True
    character.memory_write_enabled = True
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
    monkeypatch.setattr(chat_module, "embed_text", _fake_embed_text)
    monkeypatch.setattr(chat_module, "retrieve", _fake_retrieve)
    monkeypatch.setattr(chat_module, "rewrite_query", _fake_rewrite_query)
    monkeypatch.setattr(chat_module, "load_recent_summaries", _fake_load_recent_summaries)
    monkeypatch.setattr(chat_module, "load_template_config", _fake_load_template_config)
    monkeypatch.setattr(chat_module, "load_bound_template_blocks", _fake_load_bound_template_blocks)
    monkeypatch.setattr(chat_module, "load_user_profile_context", _fake_load_user_profile_context)
    monkeypatch.setattr(chat_module, "resolve_sticker_markers", _fake_resolve_sticker_markers)
    monkeypatch.setattr(chat_module.RuntimeUsageService, "safe_record_usage", _fake_record_usage)

    memory_trigger_payload = None
    async for payload in chat_module.stream_chat_response(mock_db, USER_ID, conversation, parent_message):
        if payload["event"] == "memory_trigger":
            memory_trigger_payload = json.loads(payload["data"])
            break

    assert memory_trigger_payload is not None
    contract = _payload_contract("memory_trigger")
    _assert_subset(memory_trigger_payload, contract["subset"])
    assert set(contract["loaded_tables_all_of"]).issubset(set(memory_trigger_payload["loaded_tables"]))


@pytest.mark.asyncio
async def test_chat_sse_prompt_inspect_openai_matches_fixture_contract(monkeypatch, mock_db):
    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()

    older_user = make_message(id=uuid.uuid4(), role="user", content="old user message")
    older_assistant = make_message(id=uuid.uuid4(), role="assistant", content="old assistant reply")
    parent_message = make_message(
        id=uuid.uuid4(),
        conversation_id=CONV_ID,
        role="user",
        content="current question",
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

    character = AICharacter()
    character.id = conversation.character_id
    character.name = "Test Character"
    character.memory_recall_enabled = False
    character.memory_write_enabled = False
    character.memory_recall_visible_in_chat = False
    character.memory_write_visible_in_chat = False

    mock_db.execute = AsyncMock(side_effect=[
        _make_scalars_result([]),
        _make_scalars_result([older_user, older_assistant, parent_message]),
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

    events = []
    async for payload in chat_module.stream_chat_response(mock_db, USER_ID, conversation, parent_message):
        events.append((payload["event"], json.loads(payload["data"])))

    prompt_inspect = _event_payloads(events, "prompt_inspect")[0]
    contract = _payload_contract("prompt_inspect_openai")
    _assert_subset(prompt_inspect, contract["subset"])
    section_keys = [section["key"] for section in prompt_inspect["sections"]]
    assert set(contract["section_keys_all_of"]).issubset(set(section_keys))
    assert not (set(contract["section_keys_none_of"]) & set(section_keys))
    for item in contract["message_index_expectations"]:
        _assert_subset(prompt_inspect["messages"][item["index"]], item["subset"], path=f"messages[{item['index']}]")


@pytest.mark.asyncio
async def test_chat_sse_prompt_inspect_openai_compat_matches_fixture_contract(monkeypatch, mock_db):
    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()

    parent_message = make_message(
        id=uuid.uuid4(),
        conversation_id=CONV_ID,
        role="user",
        content="这是一段中文文本，用来测试 token 估算是否偏差很大。",
    )

    async def _fake_resolve(db, user_id, task_type):
        adapter = MagicMock()
        adapter.provider = "openai"
        adapter.model = "gpt-4o"
        adapter.base_url = "https://compat.example/v1"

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

    character = AICharacter()
    character.id = conversation.character_id
    character.name = "Test Character"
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

    events = []
    async for payload in chat_module.stream_chat_response(mock_db, USER_ID, conversation, parent_message):
        events.append((payload["event"], json.loads(payload["data"])))

    prompt_inspect = _event_payloads(events, "prompt_inspect")[0]
    _assert_subset(prompt_inspect, _payload_contract("prompt_inspect_openai_compat")["subset"])


@pytest.mark.asyncio
async def test_chat_sse_exact_token_usage_matches_fixture_contract(monkeypatch, mock_db):
    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()

    parent_message = make_message(id=uuid.uuid4(), conversation_id=CONV_ID, content="think")

    async def _fake_resolve(db, user_id, task_type):
        adapter = MagicMock()
        adapter.provider = "fake"
        adapter.model = "fake-model"

        async def _stream(*args, **kwargs):
            yield LLMStreamEvent(type="thinking", text="step 1")
            yield LLMStreamEvent(type="content", text="final")
            yield LLMStreamEvent(
                type="usage",
                usage=UsageInfo(
                    provider="fake",
                    model="fake-model",
                    task_type=None,
                    prompt_tokens=12,
                    completion_tokens=6,
                    total_tokens=18,
                ),
            )

        adapter.stream = _stream
        return adapter

    async def _fake_load_template_config(*args, **kwargs):
        return {"enable_thinking": True}

    character = AICharacter()
    character.id = conversation.character_id
    character.name = "Test Character"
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

    events = []
    async for payload in chat_module.stream_chat_response(mock_db, USER_ID, conversation, parent_message):
        events.append((payload["event"], json.loads(payload["data"])))

    token_usage = _event_payloads(events, "token_usage")[0]
    _assert_subset(token_usage, _payload_contract("token_usage_exact_provider")["subset"])


@pytest.mark.asyncio
async def test_chat_sse_estimated_token_usage_matches_fixture_contract(monkeypatch, mock_db):
    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()

    parent_message = make_message(id=uuid.uuid4(), conversation_id=CONV_ID, content="estimate")

    async def _fake_resolve(db, user_id, task_type):
        adapter = MagicMock()
        adapter.provider = "fake"
        adapter.model = "fake-model"
        adapter.pricing = LLMRuntimePricing()

        async def _stream(*args, **kwargs):
            yield LLMStreamEvent(type="content", text="123456789012")

        adapter.stream = _stream
        return adapter

    character = AICharacter()
    character.id = conversation.character_id
    character.name = "Test Character"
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

    events = []
    async for payload in chat_module.stream_chat_response(mock_db, USER_ID, conversation, parent_message):
        events.append((payload["event"], json.loads(payload["data"])))

    token_usage = _event_payloads(events, "token_usage")[0]
    _assert_subset(token_usage, _payload_contract("token_usage_estimated_fallback")["subset"])


@pytest.mark.asyncio
async def test_chat_sse_error_golden_transcript_matches_fixture(monkeypatch, mock_db):
    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()

    parent_message = make_message(id=uuid.uuid4(), conversation_id=CONV_ID, role="user", content="hello")

    stream_called = False

    async def _fake_resolve(db, user_id, task_type):
        adapter = MagicMock()
        adapter.provider = "fake"
        adapter.model = "fake-model"

        async def _stream(*args, **kwargs):
            nonlocal stream_called
            stream_called = True
            yield LLMStreamEvent(type="content", text="should-not-run")

        adapter.stream = _stream
        return adapter

    async def _fake_load_bound_template_blocks(*args, **kwargs):
        block = MagicMock()
        block.id = uuid.uuid4()
        block.role = "system"
        block.title = "System"
        block.content = "only system"
        block.enabled = True
        block.order_no = 0
        return [block]

    character = AICharacter()
    character.id = conversation.character_id
    character.name = "Test Character"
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

    events = []
    async for payload in chat_module.stream_chat_response(mock_db, USER_ID, conversation, parent_message):
        events.append((payload["event"], json.loads(payload["data"])))

    assert [name for name, _ in events] == CHAT_FIXTURE["golden_transcripts"]["error_reply"]
    assert stream_called is False
    error_payload = _event_payloads(events, "error")[0]
    assert _payload_contract("error_payload")["error_contains"] in error_payload["error"]


@pytest.mark.asyncio
async def test_chat_sse_image_job_golden_transcript_matches_fixture(monkeypatch, mock_db):
    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()

    parent_message = make_message(id=uuid.uuid4(), conversation_id=CONV_ID, content="draw")

    async def _fake_resolve(db, user_id, task_type):
        adapter = MagicMock()
        adapter.provider = "fake"
        adapter.model = "fake-model"

        async def _stream(*args, **kwargs):
            yield LLMStreamEvent(type="content", text="Look image###(sunset)###")

        adapter.stream = _stream
        return adapter

    async def _fake_process_image_tags(db, user_id, message_id, conversation_id, content):
        job = MagicMock()
        job.id = uuid.uuid4()
        job.status = "pending"
        job.result = {"asset_id": "asset-1", "image_url": "/storage/asset-1.png"}
        return f"Look [generating_image:{job.id}]", [job]

    async def _fake_execute_image_job(db, job):
        completed = MagicMock()
        completed.id = job.id
        completed.status = "completed"
        completed.result = {"asset_id": "asset-1", "image_url": "/storage/asset-1.png"}
        return completed

    character = AICharacter()
    character.id = conversation.character_id
    character.name = "Test Character"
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
    monkeypatch.setattr(chat_module, "process_image_tags", _fake_process_image_tags)
    monkeypatch.setattr(chat_module, "execute_image_job", _fake_execute_image_job)

    events = []
    async for payload in chat_module.stream_chat_response(mock_db, USER_ID, conversation, parent_message):
        events.append((payload["event"], json.loads(payload["data"])))

    assert [name for name, _ in events] == CHAT_FIXTURE["golden_transcripts"]["image_job_reply"]
    image_jobs = _event_payloads(events, "image_job")
    assert [payload["status"] for payload in image_jobs] == _payload_contract("image_job")["statuses"]


@pytest.mark.asyncio
async def test_chat_sse_memory_update_golden_transcript_matches_fixture(monkeypatch, mock_db):
    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()

    parent_message = make_message(id=uuid.uuid4(), conversation_id=CONV_ID, content="remember me")

    async def _fake_resolve(db, user_id, task_type):
        adapter = MagicMock()
        adapter.provider = "fake"
        adapter.model = "fake-model"

        async def _stream(*args, **kwargs):
            yield LLMStreamEvent(type="content", text="hello")

        adapter.stream = _stream
        return adapter

    character = AICharacter()
    character.id = conversation.character_id
    character.memory_recall_enabled = True
    character.memory_write_enabled = True
    character.memory_recall_visible_in_chat = False
    character.memory_write_visible_in_chat = True

    mock_db.execute = AsyncMock(side_effect=[
        _make_scalars_result([]),
        _make_scalars_result([parent_message]),
        _make_scalar_result(character),
    ])
    mock_db.refresh = AsyncMock()
    mock_db.commit = AsyncMock()
    mock_db.add = MagicMock()

    mock_formatter_result = MagicMock()
    mock_formatter_result.labels = {}
    mock_formatter_result.message = b"fake-task-message"

    mock_broker = MagicMock()
    mock_broker.queue_name = "taskiq"
    mock_broker.formatter.dumps.return_value = mock_formatter_result
    mock_broker.connection_pool = MagicMock()

    mock_redis_conn = AsyncMock()
    mock_redis_conn.lpush = AsyncMock(return_value=1)

    mock_redis_cls = MagicMock()
    mock_redis_cls.return_value.__aenter__ = AsyncMock(return_value=mock_redis_conn)
    mock_redis_cls.return_value.__aexit__ = AsyncMock(return_value=False)

    monkeypatch.setattr(chat_module.ModelPolicy, "resolve", _fake_resolve)
    monkeypatch.setattr(chat_module, "load_template_config", _fake_load_template_config)
    monkeypatch.setattr(chat_module, "load_bound_template_blocks", _fake_load_bound_template_blocks)
    monkeypatch.setattr(chat_module, "load_user_profile_context", _fake_load_user_profile_context)
    monkeypatch.setattr(chat_module, "resolve_sticker_markers", _fake_resolve_sticker_markers)
    monkeypatch.setattr(chat_module.RuntimeUsageService, "safe_record_usage", _fake_record_usage)
    monkeypatch.setattr("app.taskiq_broker.broker", mock_broker)
    monkeypatch.setattr("redis.asyncio.Redis", mock_redis_cls)

    events = []
    async for payload in chat_module.stream_chat_response(mock_db, USER_ID, conversation, parent_message):
        events.append((payload["event"], json.loads(payload["data"])))

    assert [name for name, _ in events] == CHAT_FIXTURE["golden_transcripts"]["memory_update_reply"]
    memory_update = _event_payloads(events, "memory_update")[0]
    _assert_subset(memory_update, _payload_contract("memory_update")["subset"])


@pytest.mark.asyncio
async def test_chat_sse_thinking_golden_transcript_matches_fixture(monkeypatch, mock_db):
    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()

    parent_message = make_message(id=uuid.uuid4(), conversation_id=CONV_ID, content="think")

    async def _fake_resolve(db, user_id, task_type):
        adapter = MagicMock()
        adapter.provider = "fake"
        adapter.model = "fake-model"

        async def _stream(*args, **kwargs):
            yield LLMStreamEvent(type="thinking", text="step 1")
            yield LLMStreamEvent(type="content", text="final")
            yield LLMStreamEvent(
                type="usage",
                usage=UsageInfo(
                    provider="fake",
                    model="fake-model",
                    task_type=None,
                    prompt_tokens=12,
                    completion_tokens=6,
                    total_tokens=18,
                ),
            )

        adapter.stream = _stream
        return adapter

    async def _fake_load_template_config(*args, **kwargs):
        return {"enable_thinking": True}

    character = AICharacter()
    character.id = conversation.character_id
    character.name = "Test Character"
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

    events = []
    async for payload in chat_module.stream_chat_response(mock_db, USER_ID, conversation, parent_message):
        events.append((payload["event"], json.loads(payload["data"])))

    assert [name for name, _ in events] == CHAT_FIXTURE["golden_transcripts"]["thinking_reply"]
    thinking_payload = _event_payloads(events, "thinking_chunk")[0]
    _assert_subset(thinking_payload, _payload_contract("thinking_chunk")["subset"])


@pytest.mark.asyncio
async def test_chat_sse_multi_content_transcript_matches_fixture(monkeypatch, mock_db):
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
            yield LLMStreamEvent(type="content", text="hello ")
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

    events = []
    async for payload in chat_module.stream_chat_response(mock_db, USER_ID, conversation, parent_message):
        events.append((payload["event"], json.loads(payload["data"])))

    assert [name for name, _ in events] == CHAT_FIXTURE["golden_transcripts"]["multi_content_reply"]
    content_chunks = [payload["content"] for payload in _event_payloads(events, "content_chunk")]
    assert content_chunks == _payload_contract("multi_content_chunks")["content_sequence"]


@pytest.mark.asyncio
async def test_chat_sse_table_edit_transcript_matches_fixture(monkeypatch, mock_db):
    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()

    parent_message = make_message(id=uuid.uuid4(), conversation_id=CONV_ID, content="edit")

    async def _fake_resolve(db, user_id, task_type):
        adapter = MagicMock()
        adapter.provider = "fake"
        adapter.model = "fake-model"

        async def _stream(*args, **kwargs):
            yield LLMStreamEvent(
                type="content",
                text='Done<tableEdit>{"instructions":[{"op":"insert_row","table":"events","values":{"title":"Tea"}}]}</tableEdit>',
            )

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

    events = []
    async for payload in chat_module.stream_chat_response(mock_db, USER_ID, conversation, parent_message):
        events.append((payload["event"], json.loads(payload["data"])))

    assert [name for name, _ in events] == CHAT_FIXTURE["golden_transcripts"]["table_edit_reply"]
    suggestion = _event_payloads(events, "table_edit_suggestion")[0]
    _assert_subset(suggestion, _payload_contract("table_edit_suggestion")["subset"])


@pytest.mark.asyncio
async def test_chat_sse_image_job_failed_transcript_matches_fixture(monkeypatch, mock_db):
    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()

    parent_message = make_message(id=uuid.uuid4(), conversation_id=CONV_ID, content="draw")

    async def _fake_resolve(db, user_id, task_type):
        adapter = MagicMock()
        adapter.provider = "fake"
        adapter.model = "fake-model"

        async def _stream(*args, **kwargs):
            yield LLMStreamEvent(type="content", text="Look image###(storm)###")

        adapter.stream = _stream
        return adapter

    async def _fake_process_image_tags(db, user_id, message_id, conversation_id, content):
        job = MagicMock()
        job.id = uuid.uuid4()
        job.status = "pending"
        job.result = None
        return f"Look [generating_image:{job.id}]", [job]

    async def _fake_execute_image_job(db, job):
        raise RuntimeError("provider down")

    character = AICharacter()
    character.id = conversation.character_id
    character.name = "Test Character"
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
    monkeypatch.setattr(chat_module, "process_image_tags", _fake_process_image_tags)
    monkeypatch.setattr(chat_module, "execute_image_job", _fake_execute_image_job)

    events = []
    async for payload in chat_module.stream_chat_response(mock_db, USER_ID, conversation, parent_message):
        events.append((payload["event"], json.loads(payload["data"])))

    assert [name for name, _ in events] == CHAT_FIXTURE["golden_transcripts"]["image_job_failed_reply"]
    image_jobs = _event_payloads(events, "image_job")
    assert [payload["status"] for payload in image_jobs] == _payload_contract("image_job_failed")["statuses"]
    _assert_subset(image_jobs[-1], _payload_contract("image_job_failed")["subset"])


@pytest.mark.asyncio
async def test_chat_sse_memory_recall_progress_error_details_match_fixture(monkeypatch, mock_db):
    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()

    parent_message = make_message(id=uuid.uuid4(), conversation_id=CONV_ID, content="recall")

    async def _fake_resolve(db, user_id, task_type):
        adapter = MagicMock()
        adapter.provider = "fake"
        adapter.model = "fake-model"

        async def _stream(*args, **kwargs):
            yield LLMStreamEvent(type="content", text="hello")

        adapter.stream = _stream
        return adapter

    async def _fake_raise_rewrite(*args, **kwargs):
        raise RuntimeError("rewrite failed")

    async def _fake_raise_embed(*args, **kwargs):
        raise RuntimeError("embed failed")

    async def _fake_raise_memory_context(*args, **kwargs):
        raise RuntimeError("memory context failed")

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
    monkeypatch.setattr(chat_module, "load_template_config", _fake_load_template_config)
    monkeypatch.setattr(chat_module, "load_bound_template_blocks", _fake_load_bound_template_blocks)
    monkeypatch.setattr(chat_module, "load_user_profile_context", _fake_load_user_profile_context)
    monkeypatch.setattr(chat_module, "resolve_sticker_markers", _fake_resolve_sticker_markers)
    monkeypatch.setattr(chat_module.RuntimeUsageService, "safe_record_usage", _fake_record_usage)
    monkeypatch.setattr(chat_module, "rewrite_query", _fake_raise_rewrite)
    monkeypatch.setattr(chat_module, "load_memory_context", _fake_raise_memory_context)

    import app.services.rag.embedding as embedding_module

    monkeypatch.setattr(embedding_module, "embed_texts", _fake_raise_embed)

    recall_events = []
    async for payload in chat_module.stream_chat_response(mock_db, USER_ID, conversation, parent_message):
        if payload["event"] == "memory_recall_progress":
            recall_events.append(json.loads(payload["data"]))

    by_step = {event["step"]: event for event in recall_events}
    for item in _payload_contract("memory_recall_progress_errors")["step_expectations"]:
        actual = {"status": by_step[item["step"]]["status"], "detail": by_step[item["step"]]["detail"]}
        _assert_subset(actual, item["subset"], path=f"memory_recall_progress[{item['step']}]")

    done_event = by_step["done"]
    _assert_subset(done_event, _payload_contract("memory_recall_progress_done_error")["subset"], path="memory_recall_progress[done]")


@pytest.mark.asyncio
async def test_chat_sse_memory_recall_progress_success_details_match_fixture(monkeypatch, mock_db):
    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()

    parent_message = make_message(id=uuid.uuid4(), conversation_id=CONV_ID, content="recall")

    async def _fake_resolve(db, user_id, task_type):
        adapter = MagicMock()
        adapter.provider = "fake"
        adapter.model = "fake-model"

        async def _stream(*args, **kwargs):
            yield LLMStreamEvent(type="content", text="hello")

        adapter.stream = _stream
        return adapter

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
    monkeypatch.setattr(reranker_module, "rerank_structured_candidates", _fake_rerank_structured_candidates)
    monkeypatch.setattr(reranker_module, "rerank_chat_candidates", _fake_rerank_chat_candidates)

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
    monkeypatch.setattr(chat_module, "load_summaries_for_vector_hits", _fake_load_summaries_for_vector_hits)
    monkeypatch.setattr(chat_module, "load_recent_summaries", _fake_load_recent_summaries)
    monkeypatch.setattr(chat_module, "load_template_config", _fake_load_template_config)
    monkeypatch.setattr(chat_module, "load_bound_template_blocks", _fake_load_bound_template_blocks)
    monkeypatch.setattr(chat_module, "load_user_profile_context", _fake_load_user_profile_context)
    monkeypatch.setattr(chat_module, "resolve_sticker_markers", _fake_resolve_sticker_markers)
    monkeypatch.setattr(chat_module.RuntimeUsageService, "safe_record_usage", _fake_record_usage)

    recall_events = []
    async for payload in chat_module.stream_chat_response(mock_db, USER_ID, conversation, parent_message):
        if payload["event"] == "memory_recall_progress":
            recall_events.append(json.loads(payload["data"]))

    by_step = {event["step"]: event for event in recall_events}
    for item in _payload_contract("memory_recall_progress_success_details")["step_expectations"]:
        actual = {"status": by_step[item["step"]]["status"], "detail": by_step[item["step"]]["detail"]}
        _assert_subset(actual, item["subset"], path=f"memory_recall_progress[{item['step']}]")

    done_event = by_step["done"]
    _assert_subset(done_event, _payload_contract("memory_recall_progress_done_success")["subset"], path="memory_recall_progress[done]")


@pytest.mark.asyncio
async def test_chat_sse_prompt_inspect_template_section_metadata_matches_fixture(monkeypatch, mock_db):
    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()

    older_user = make_message(id=uuid.uuid4(), role="user", content="old user message")
    older_assistant = make_message(id=uuid.uuid4(), role="assistant", content="old assistant reply")
    parent_message = make_message(
        id=uuid.uuid4(),
        conversation_id=CONV_ID,
        role="user",
        content="current question",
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

    character = AICharacter()
    character.id = conversation.character_id
    character.name = "Test Character"
    character.memory_recall_enabled = False
    character.memory_write_enabled = False
    character.memory_recall_visible_in_chat = False
    character.memory_write_visible_in_chat = False

    mock_db.execute = AsyncMock(side_effect=[
        _make_scalars_result([]),
        _make_scalars_result([older_user, older_assistant, parent_message]),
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

    events = []
    async for payload in chat_module.stream_chat_response(mock_db, USER_ID, conversation, parent_message):
        events.append((payload["event"], json.loads(payload["data"])))

    prompt_inspect = _event_payloads(events, "prompt_inspect")[0]
    sections_by_key = {section["key"]: section for section in prompt_inspect["sections"]}
    for item in _payload_contract("prompt_inspect_openai_template_section")["section_expectations"]:
        _assert_subset(sections_by_key[item["key"]], item["subset"], path=f"prompt_inspect.sections[{item['key']}]")


@pytest.mark.asyncio
async def test_chat_sse_prompt_inspect_openai_token_metadata_matches_fixture(monkeypatch, mock_db):
    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()

    older_user = make_message(id=uuid.uuid4(), role="user", content="old user message")
    older_assistant = make_message(id=uuid.uuid4(), role="assistant", content="old assistant reply")
    parent_message = make_message(
        id=uuid.uuid4(),
        conversation_id=CONV_ID,
        role="user",
        content="current question",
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

    character = AICharacter()
    character.id = conversation.character_id
    character.name = "Test Character"
    character.memory_recall_enabled = False
    character.memory_write_enabled = False
    character.memory_recall_visible_in_chat = False
    character.memory_write_visible_in_chat = False

    mock_db.execute = AsyncMock(side_effect=[
        _make_scalars_result([]),
        _make_scalars_result([older_user, older_assistant, parent_message]),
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

    events = []
    async for payload in chat_module.stream_chat_response(mock_db, USER_ID, conversation, parent_message):
        events.append((payload["event"], json.loads(payload["data"])))

    prompt_inspect = _event_payloads(events, "prompt_inspect")[0]
    contract = _payload_contract("prompt_inspect_openai_token_metadata")
    _assert_subset(prompt_inspect, contract["subset"])

    sections_by_key = {section["key"]: section for section in prompt_inspect["sections"]}
    for item in contract["section_expectations"]:
        _assert_subset(sections_by_key[item["key"]], item["subset"], path=f"prompt_inspect.sections[{item['key']}]")

    for item in contract["message_index_expectations"]:
        _assert_subset(prompt_inspect["messages"][item["index"]], item["subset"], path=f"prompt_inspect.messages[{item['index']}]")


@pytest.mark.asyncio
async def test_chat_sse_prompt_inspect_memory_sections_match_fixture(monkeypatch, mock_db):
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
    monkeypatch.setattr(chat_module, "load_summaries_for_vector_hits", _fake_load_summaries_for_vector_hits)
    monkeypatch.setattr(chat_module, "load_recent_summaries", _fake_load_recent_summaries)
    monkeypatch.setattr(chat_module, "rewrite_query", _fake_rewrite_query)
    monkeypatch.setattr(chat_module, "load_template_config", _fake_load_template_config)
    monkeypatch.setattr(chat_module, "load_bound_template_blocks", _fake_load_bound_template_blocks)
    monkeypatch.setattr(chat_module, "load_user_profile_context", _fake_load_user_profile_context)
    monkeypatch.setattr(chat_module, "resolve_sticker_markers", _fake_resolve_sticker_markers)
    monkeypatch.setattr(chat_module.RuntimeUsageService, "safe_record_usage", _fake_record_usage)

    events = []
    async for payload in chat_module.stream_chat_response(mock_db, USER_ID, conversation, parent_message):
        events.append((payload["event"], json.loads(payload["data"])))

    prompt_inspect = _event_payloads(events, "prompt_inspect")[0]
    contract = _payload_contract("prompt_inspect_memory_sections")
    section_keys = [section["key"] for section in prompt_inspect["sections"]]
    assert set(contract["section_keys_all_of"]).issubset(set(section_keys))

    sections_by_key = {section["key"]: section for section in prompt_inspect["sections"]}
    for item in contract["section_expectations"]:
        _assert_subset(sections_by_key[item["key"]], item["subset"], path=f"prompt_inspect.sections[{item['key']}]")


@pytest.mark.asyncio
async def test_chat_sse_image_job_success_payload_matches_fixture(monkeypatch, mock_db):
    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()

    parent_message = make_message(id=uuid.uuid4(), conversation_id=CONV_ID, content="draw")

    async def _fake_resolve(db, user_id, task_type):
        adapter = MagicMock()
        adapter.provider = "fake"
        adapter.model = "fake-model"

        async def _stream(*args, **kwargs):
            yield LLMStreamEvent(type="content", text="Look image###(sunset)###")

        adapter.stream = _stream
        return adapter

    async def _fake_process_image_tags(db, user_id, message_id, conversation_id, content):
        job = MagicMock()
        job.id = uuid.uuid4()
        job.status = "pending"
        job.result = {"asset_id": "asset-1", "image_url": "/storage/asset-1.png"}
        return f"Look [generating_image:{job.id}]", [job]

    async def _fake_execute_image_job(db, job):
        completed = MagicMock()
        completed.id = job.id
        completed.status = "completed"
        completed.result = {"asset_id": "asset-1", "image_url": "/storage/asset-1.png"}
        return completed

    character = AICharacter()
    character.id = conversation.character_id
    character.name = "Test Character"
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
    monkeypatch.setattr(chat_module, "process_image_tags", _fake_process_image_tags)
    monkeypatch.setattr(chat_module, "execute_image_job", _fake_execute_image_job)

    events = []
    async for payload in chat_module.stream_chat_response(mock_db, USER_ID, conversation, parent_message):
        events.append((payload["event"], json.loads(payload["data"])))

    image_jobs = _event_payloads(events, "image_job")
    _assert_subset(image_jobs[-1], _payload_contract("image_job_success")["subset"], path="image_job[completed]")
