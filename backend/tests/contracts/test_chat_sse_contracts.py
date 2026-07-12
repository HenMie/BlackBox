import inspect
import json
import re
import uuid
from pathlib import Path
from unittest.mock import ANY, AsyncMock, MagicMock, call

import pytest

from app.models.ai_character import AICharacter
from app.models.conversation import Conversation
from app.services import chat as chat_module
from app.services.llm.base import LLMStreamEvent
from tests.contracts.chat_contract_test_support import (
    assert_subset as _assert_subset,
    collect_memory_update_events,
    collect_error_payload_events,
    collect_image_job_failed_events,
    collect_image_job_success_events,
    collect_message_start_regeneration_events,
    collect_multi_content_reply_events,
    collect_prompt_inspect_openai_events,
    collect_table_edit_suggestion_events,
    collect_token_usage_estimated_fallback_events,
    collect_token_usage_exact_provider_events,
    collect_thinking_reply_events,
    collect_visible_memory_recall_progress_error_events,
    collect_visible_memory_recall_progress_success_events,
    collect_visible_memory_trigger_events,
    event_payloads as _event_payloads,
    fake_load_bound_template_blocks as _fake_load_bound_template_blocks,
    fake_load_template_config as _fake_load_template_config,
    fake_load_user_profile_context as _fake_load_user_profile_context,
    fake_record_usage as _fake_record_usage,
    fake_resolve_sticker_markers as _fake_resolve_sticker_markers,
    make_scalar_result as _make_scalar_result,
    make_scalars_result as _make_scalars_result,
)
from tests.conftest import CONV_ID, USER_ID, make_message

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
CHAT_FIXTURE = json.loads((FIXTURES_DIR / "chat_sse_contracts.json").read_text())
THINKING_REPLY_FIXTURE = json.loads(
    (FIXTURES_DIR / "chat_thinking_reply_contracts.json").read_text()
)
MULTI_CONTENT_REPLY_FIXTURE = json.loads(
    (FIXTURES_DIR / "chat_multi_content_reply_contracts.json").read_text()
)
IMAGE_JOB_FIXTURE = json.loads(
    (FIXTURES_DIR / "chat_image_job_contracts.json").read_text()
)
ERROR_PAYLOAD_FIXTURE = json.loads(
    (FIXTURES_DIR / "chat_error_payload_contracts.json").read_text()
)
MESSAGE_START_REGEN_FIXTURE = json.loads(
    (FIXTURES_DIR / "chat_message_start_regeneration_contracts.json").read_text()
)
TABLE_EDIT_FIXTURE = json.loads(
    (FIXTURES_DIR / "chat_table_edit_suggestion_contracts.json").read_text()
)
MEMORY_UPDATE_FIXTURE = json.loads(
    (FIXTURES_DIR / "chat_memory_update_contracts.json").read_text()
)
PROMPT_INSPECT_OPENAI_FIXTURE = json.loads(
    (FIXTURES_DIR / "chat_prompt_inspect_openai_contracts.json").read_text()
)
TOKEN_USAGE_FIXTURE = json.loads(
    (FIXTURES_DIR / "chat_token_usage_contracts.json").read_text()
)
VISIBLE_MEMORY_TRIGGER_FIXTURE = json.loads(
    (FIXTURES_DIR / "chat_visible_memory_trigger_contracts.json").read_text()
)
VISIBLE_MEMORY_RECALL_PROGRESS_ERROR_FIXTURE = json.loads(
    (
        FIXTURES_DIR / "chat_visible_memory_recall_progress_error_contracts.json"
    ).read_text()
)
VISIBLE_MEMORY_RECALL_PROGRESS_SUCCESS_FIXTURE = json.loads(
    (
        FIXTURES_DIR / "chat_visible_memory_recall_progress_success_contracts.json"
    ).read_text()
)
BASIC_REPLY_FIXTURE = json.loads(
    (FIXTURES_DIR / "chat_basic_text_reply_contracts.json").read_text()
)


@pytest.fixture(autouse=True)
def _isolate_sse_contracts_from_branch_locking(monkeypatch):
    async def _create_active_assistant_message(
        db,
        *,
        conversation_id,
        parent_id,
        regen_group_id,
    ):
        await db.execute(MagicMock())
        message = make_message(
            id=uuid.uuid4(),
            conversation_id=conversation_id,
            parent_id=parent_id,
            regen_group_id=regen_group_id,
            role="assistant",
            content="",
        )
        db.add(message)
        await db.flush()
        return message

    monkeypatch.setattr(
        chat_module,
        "create_active_assistant_message",
        _create_active_assistant_message,
    )


def _candidate_loader(*messages):
    queue = list(messages)

    async def _load(*args, **kwargs):
        if not queue:
            raise AssertionError("candidate message loader exhausted")
        return queue.pop(0)

    return _load


def _catalog_by_event() -> dict[str, dict]:
    return {entry["event"]: entry for entry in CHAT_FIXTURE["catalog"]}


def _payload_contract(name: str) -> dict:
    return CHAT_FIXTURE["payload_contracts"][name]


def _payload_keys(event_name: str, payload: dict) -> set[str]:
    return set(payload.keys())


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
    assert transcript == BASIC_REPLY_FIXTURE["basic_text_reply"]
@pytest.mark.asyncio
async def test_chat_sse_message_start_regeneration_matches_fixture(monkeypatch, mock_db):
    regen_group_id = uuid.UUID(MESSAGE_START_REGEN_FIXTURE["subset"]["regen_group_id"])
    events = await collect_message_start_regeneration_events(
        monkeypatch,
        mock_db,
        regen_group_id=regen_group_id,
    )
    start_payload = _event_payloads(events, "message_start")[0]
    _assert_subset(start_payload, MESSAGE_START_REGEN_FIXTURE["subset"])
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
    events = await collect_visible_memory_trigger_events(monkeypatch, mock_db)
    memory_trigger = _event_payloads(events, "memory_trigger")[0]
    contract = VISIBLE_MEMORY_TRIGGER_FIXTURE["memory_trigger"]
    _assert_subset(memory_trigger, contract["subset"])
    assert set(contract["loaded_tables_all_of"]).issubset(
        set(memory_trigger["loaded_tables"])
    )


@pytest.mark.asyncio
async def test_chat_sse_prompt_inspect_openai_matches_fixture_contract(monkeypatch, mock_db):
    events = await collect_prompt_inspect_openai_events(monkeypatch, mock_db)
    prompt_inspect = _event_payloads(events, "prompt_inspect")[0]
    contract = PROMPT_INSPECT_OPENAI_FIXTURE
    _assert_subset(prompt_inspect, contract["subset"])
    section_keys = [section["key"] for section in prompt_inspect["sections"]]
    assert set(contract["section_keys_all_of"]).issubset(set(section_keys))
    assert not (set(contract["section_keys_none_of"]) & set(section_keys))
    for item in contract["message_index_expectations"]:
        _assert_subset(prompt_inspect["messages"][item["index"]], item["subset"], path=f"messages[{item['index']}]")


@pytest.mark.asyncio
async def test_chat_sse_exact_token_usage_matches_fixture_contract(monkeypatch, mock_db):
    events = await collect_token_usage_exact_provider_events(monkeypatch, mock_db)
    token_usage = _event_payloads(events, "token_usage")[0]
    _assert_subset(
        token_usage,
        TOKEN_USAGE_FIXTURE["token_usage_exact_provider"]["subset"],
    )


@pytest.mark.asyncio
async def test_chat_sse_estimated_token_usage_matches_fixture_contract(monkeypatch, mock_db):
    events = await collect_token_usage_estimated_fallback_events(
        monkeypatch, mock_db
    )
    token_usage = _event_payloads(events, "token_usage")[0]
    _assert_subset(
        token_usage,
        TOKEN_USAGE_FIXTURE["token_usage_estimated_fallback"]["subset"],
    )


@pytest.mark.asyncio
async def test_chat_sse_error_golden_transcript_matches_fixture(monkeypatch, mock_db):
    events, stream_called = await collect_error_payload_events(monkeypatch, mock_db)
    assert [name for name, _ in events] == ERROR_PAYLOAD_FIXTURE["error_reply"]
    assert stream_called is False
    error_payload = _event_payloads(events, "error")[0]
    assert ERROR_PAYLOAD_FIXTURE["error_payload"]["error_contains"] in error_payload["error"]


@pytest.mark.asyncio
async def test_chat_sse_image_job_golden_transcript_matches_fixture(monkeypatch, mock_db):
    events = await collect_image_job_success_events(monkeypatch, mock_db)
    assert [name for name, _ in events] == IMAGE_JOB_FIXTURE["image_job_reply"]
    image_jobs = _event_payloads(events, "image_job")
    assert [payload["status"] for payload in image_jobs] == IMAGE_JOB_FIXTURE["image_job"]["statuses"]


@pytest.mark.asyncio
async def test_chat_sse_memory_update_golden_transcript_matches_fixture(monkeypatch, mock_db):
    events = await collect_memory_update_events(monkeypatch, mock_db)
    assert [name for name, _ in events] == MEMORY_UPDATE_FIXTURE["memory_update_reply"]
    memory_update = _event_payloads(events, "memory_update")[0]
    _assert_subset(memory_update, MEMORY_UPDATE_FIXTURE["memory_update"]["subset"])


@pytest.mark.asyncio
async def test_chat_sse_basic_transcript_matches_fixture_under_candidate_write(monkeypatch, mock_db):
    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()

    parent_message = make_message(id=uuid.uuid4(), conversation_id=CONV_ID, content="hello")
    assistant_initial = make_message(
        id=uuid.uuid4(),
        conversation_id=CONV_ID,
        parent_id=parent_message.id,
        role="assistant",
        content="",
    )
    assistant_persisted = make_message(
        id=assistant_initial.id,
        conversation_id=CONV_ID,
        parent_id=parent_message.id,
        role="assistant",
        content="world",
    )
    assistant_prompt_inspect = make_message(
        id=assistant_initial.id,
        conversation_id=CONV_ID,
        parent_id=parent_message.id,
        role="assistant",
        content="",
    )
    assistant_prompt_inspect.metadata_ = {"prompt_inspect": {"total_token_estimate": 3}}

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
        _make_scalar_result(character),
    ])
    mock_db.refresh = AsyncMock()
    mock_db.commit = AsyncMock()
    mock_db.rollback = AsyncMock()
    mock_db.add = MagicMock()

    create_start = AsyncMock(return_value={
        "message_id": str(assistant_initial.id),
        "conversation_id": str(conversation.id),
        "role": "assistant",
        "regen_group_id": None,
    })
    persist_content = AsyncMock(return_value={
        "assistant_message_id": str(assistant_initial.id),
    })
    record_usage = AsyncMock(return_value={"status": "ok"})

    monkeypatch.setattr(chat_module.ModelPolicy, "resolve", _fake_resolve)
    monkeypatch.setattr(chat_module, "load_template_config", _fake_load_template_config)
    monkeypatch.setattr(chat_module, "load_bound_template_blocks", _fake_load_bound_template_blocks)
    monkeypatch.setattr(chat_module, "load_user_profile_context", _fake_load_user_profile_context)
    monkeypatch.setattr(chat_module, "resolve_sticker_markers", _fake_resolve_sticker_markers)
    monkeypatch.setattr(chat_module, "rust_candidate_write_enabled", lambda: True)
    monkeypatch.setattr(chat_module, "create_candidate_message_start", create_start)
    monkeypatch.setattr(chat_module, "persist_candidate_message_content", persist_content)
    monkeypatch.setattr(chat_module, "record_candidate_token_usage", record_usage)
    monkeypatch.setattr(
        chat_module,
        "load_message_by_id",
        _candidate_loader(
            assistant_initial,
            assistant_prompt_inspect,
            assistant_persisted,
        ),
    )
    safe_record_usage = AsyncMock()
    monkeypatch.setattr(chat_module.RuntimeUsageService, "safe_record_usage", safe_record_usage)

    events = []
    async for payload in chat_module.stream_chat_response(mock_db, USER_ID, conversation, parent_message):
        event_name = payload["event"]
        data = json.loads(payload["data"])
        events.append((event_name, data))
        required = set(_catalog_by_event()[event_name]["required_keys"])
        assert required.issubset(_payload_keys(event_name, data))

    assert [name for name, _ in events] == BASIC_REPLY_FIXTURE["basic_text_reply"]
    create_start.assert_awaited_once()
    persist_content.assert_has_awaits(
        [
            call(
                assistant_message_id=assistant_initial.id,
                final_content="",
                thinking=None,
                metadata=ANY,
                finalize=False,
            ),
            call(
                assistant_message_id=assistant_initial.id,
                final_content="world",
                thinking=None,
                metadata=ANY,
            ),
        ]
    )
    record_usage.assert_awaited_once()
    safe_record_usage.assert_not_awaited()
    assert mock_db.rollback.await_count == 2


@pytest.mark.asyncio
async def test_chat_sse_memory_update_uses_candidate_write_lane(monkeypatch, mock_db):
    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()

    parent_message = make_message(id=uuid.uuid4(), conversation_id=CONV_ID, content="remember me")
    assistant_initial = make_message(
        id=uuid.uuid4(),
        conversation_id=CONV_ID,
        parent_id=parent_message.id,
        role="assistant",
        content="",
    )
    assistant_persisted = make_message(
        id=assistant_initial.id,
        conversation_id=CONV_ID,
        parent_id=parent_message.id,
        role="assistant",
        content="hello",
    )
    assistant_prompt_inspect = make_message(
        id=assistant_initial.id,
        conversation_id=CONV_ID,
        parent_id=parent_message.id,
        role="assistant",
        content="",
    )
    assistant_prompt_inspect.metadata_ = {"prompt_inspect": {"total_token_estimate": 3}}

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
        _make_scalar_result(character),
    ])
    mock_db.refresh = AsyncMock()
    mock_db.commit = AsyncMock()
    mock_db.rollback = AsyncMock()
    mock_db.add = MagicMock()

    create_start = AsyncMock(return_value={
        "message_id": str(assistant_initial.id),
        "conversation_id": str(conversation.id),
        "role": "assistant",
        "regen_group_id": None,
    })
    persist_content = AsyncMock(return_value={
        "assistant_message_id": str(assistant_initial.id),
    })
    record_usage = AsyncMock(return_value={"status": "ok"})
    enqueue_writeback = AsyncMock(return_value={
        "message_id": str(assistant_initial.id),
        "status": "enqueued",
    })

    monkeypatch.setattr(chat_module.ModelPolicy, "resolve", _fake_resolve)
    monkeypatch.setattr(chat_module, "load_template_config", _fake_load_template_config)
    monkeypatch.setattr(chat_module, "load_bound_template_blocks", _fake_load_bound_template_blocks)
    monkeypatch.setattr(chat_module, "load_user_profile_context", _fake_load_user_profile_context)
    monkeypatch.setattr(chat_module, "resolve_sticker_markers", _fake_resolve_sticker_markers)
    monkeypatch.setattr(chat_module, "rust_candidate_write_enabled", lambda: True)
    monkeypatch.setattr(chat_module, "create_candidate_message_start", create_start)
    monkeypatch.setattr(chat_module, "persist_candidate_message_content", persist_content)
    monkeypatch.setattr(chat_module, "record_candidate_token_usage", record_usage)
    monkeypatch.setattr(chat_module, "enqueue_candidate_memory_writeback", enqueue_writeback)
    monkeypatch.setattr(
        chat_module,
        "load_message_by_id",
        _candidate_loader(
            assistant_initial,
            assistant_prompt_inspect,
            assistant_persisted,
        ),
    )
    safe_record_usage = AsyncMock()
    monkeypatch.setattr(chat_module.RuntimeUsageService, "safe_record_usage", safe_record_usage)

    events = []
    async for payload in chat_module.stream_chat_response(mock_db, USER_ID, conversation, parent_message):
        events.append((payload["event"], json.loads(payload["data"])))

    assert [name for name, _ in events] == MEMORY_UPDATE_FIXTURE["memory_update_reply"]
    persist_content.assert_has_awaits(
        [
            call(
                assistant_message_id=assistant_initial.id,
                final_content="",
                thinking=None,
                metadata=ANY,
                finalize=False,
            ),
            call(
                assistant_message_id=assistant_initial.id,
                final_content="hello",
                thinking=None,
                metadata=ANY,
            ),
        ]
    )
    enqueue_writeback.assert_awaited_once_with(
        message_id=assistant_initial.id,
        user_id=USER_ID,
        character_id=conversation.character_id,
        conversation_id=conversation.id,
        user_profile_id=conversation.user_profile_id,
        message_ids=[parent_message.id, assistant_initial.id],
    )
    record_usage.assert_awaited_once()
    safe_record_usage.assert_not_awaited()
    assert mock_db.rollback.await_count == 2


@pytest.mark.asyncio
async def test_chat_sse_thinking_golden_transcript_matches_fixture(monkeypatch, mock_db):
    events = await collect_thinking_reply_events(monkeypatch, mock_db)
    assert [name for name, _ in events] == THINKING_REPLY_FIXTURE["thinking_reply"]
    thinking_payload = _event_payloads(events, "thinking_chunk")[0]
    _assert_subset(thinking_payload, THINKING_REPLY_FIXTURE["thinking_chunk"]["subset"])


@pytest.mark.asyncio
async def test_chat_sse_multi_content_transcript_matches_fixture(monkeypatch, mock_db):
    events = await collect_multi_content_reply_events(monkeypatch, mock_db)
    assert [name for name, _ in events] == MULTI_CONTENT_REPLY_FIXTURE["multi_content_reply"]
    content_chunks = [payload["content"] for payload in _event_payloads(events, "content_chunk")]
    assert content_chunks == MULTI_CONTENT_REPLY_FIXTURE["multi_content_chunks"]["content_sequence"]


@pytest.mark.asyncio
async def test_chat_sse_table_edit_transcript_matches_fixture(monkeypatch, mock_db):
    events = await collect_table_edit_suggestion_events(monkeypatch, mock_db)
    assert [name for name, _ in events] == TABLE_EDIT_FIXTURE["table_edit_reply"]
    suggestion = _event_payloads(events, "table_edit_suggestion")[0]
    _assert_subset(suggestion, TABLE_EDIT_FIXTURE["table_edit_suggestion"]["subset"])


@pytest.mark.asyncio
async def test_chat_sse_image_job_failed_transcript_matches_fixture(monkeypatch, mock_db):
    events = await collect_image_job_failed_events(monkeypatch, mock_db)
    assert [name for name, _ in events] == IMAGE_JOB_FIXTURE["image_job_failed_reply"]
    image_jobs = _event_payloads(events, "image_job")
    assert [payload["status"] for payload in image_jobs] == IMAGE_JOB_FIXTURE["image_job_failed"]["statuses"]
    _assert_subset(image_jobs[-1], IMAGE_JOB_FIXTURE["image_job_failed"]["subset"])


@pytest.mark.asyncio
async def test_chat_sse_image_job_candidate_write_stop_line_matches_fixture(monkeypatch, mock_db):
    contract = IMAGE_JOB_FIXTURE["candidate_write_stop_line"]

    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()

    parent_message = make_message(id=uuid.uuid4(), conversation_id=CONV_ID, content="draw this")
    assistant_initial = make_message(
        id=uuid.uuid4(),
        conversation_id=CONV_ID,
        parent_id=parent_message.id,
        role="assistant",
        content="",
    )
    assistant_prompt_inspect = make_message(
        id=assistant_initial.id,
        conversation_id=CONV_ID,
        parent_id=parent_message.id,
        role="assistant",
        content="",
    )
    assistant_prompt_inspect.metadata_ = {"prompt_inspect": {"total_token_estimate": 3}}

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
        job.result = IMAGE_JOB_FIXTURE["image_job_success"]["subset"]
        return f"Look [generating_image:{job.id}]", [job]

    async def _fake_execute_image_job(db, job):
        completed = MagicMock()
        completed.id = job.id
        completed.status = "completed"
        completed.result = IMAGE_JOB_FIXTURE["image_job_success"]["subset"]
        return completed

    character = AICharacter()
    character.id = conversation.character_id
    character.memory_recall_enabled = False
    character.memory_write_enabled = False
    character.memory_recall_visible_in_chat = False
    character.memory_write_visible_in_chat = False

    mock_db.execute = AsyncMock(side_effect=[
        _make_scalars_result([]),
        _make_scalar_result(character),
    ])
    mock_db.refresh = AsyncMock()
    mock_db.commit = AsyncMock()
    mock_db.rollback = AsyncMock()
    mock_db.add = MagicMock()

    create_start = AsyncMock(return_value={
        "message_id": str(assistant_initial.id),
        "conversation_id": str(conversation.id),
        "role": "assistant",
        "regen_group_id": None,
    })
    persist_content = AsyncMock(return_value={
        "assistant_message_id": str(assistant_initial.id),
    })
    record_usage = AsyncMock(return_value={"status": "ok"})
    safe_record_usage = AsyncMock()

    monkeypatch.setattr(chat_module.ModelPolicy, "resolve", _fake_resolve)
    monkeypatch.setattr(chat_module, "load_template_config", _fake_load_template_config)
    monkeypatch.setattr(chat_module, "load_bound_template_blocks", _fake_load_bound_template_blocks)
    monkeypatch.setattr(chat_module, "load_user_profile_context", _fake_load_user_profile_context)
    monkeypatch.setattr(chat_module, "resolve_sticker_markers", _fake_resolve_sticker_markers)
    monkeypatch.setattr(chat_module, "rust_candidate_write_enabled", lambda: True)
    monkeypatch.setattr(chat_module, "create_candidate_message_start", create_start)
    monkeypatch.setattr(chat_module, "persist_candidate_message_content", persist_content)
    monkeypatch.setattr(chat_module, "record_candidate_token_usage", record_usage)
    monkeypatch.setattr(
        chat_module,
        "load_message_by_id",
        _candidate_loader(
            assistant_initial,
            assistant_prompt_inspect,
        ),
    )
    monkeypatch.setattr(chat_module, "process_image_tags", _fake_process_image_tags)
    monkeypatch.setattr(chat_module, "execute_image_job", _fake_execute_image_job)
    monkeypatch.setattr(chat_module.RuntimeUsageService, "safe_record_usage", safe_record_usage)

    events = []
    async for payload in chat_module.stream_chat_response(mock_db, USER_ID, conversation, parent_message):
        event_name = payload["event"]
        data = json.loads(payload["data"])
        events.append((event_name, data))
        required = set(_catalog_by_event()[event_name]["required_keys"])
        assert required.issubset(_payload_keys(event_name, data))

    assert [name for name, _ in events] == contract["transcript"]
    image_jobs = _event_payloads(events, "image_job")
    assert [payload["status"] for payload in image_jobs] == contract["image_job_statuses"]
    _assert_subset(
        image_jobs[-1],
        IMAGE_JOB_FIXTURE["image_job_success"]["subset"],
        path="image_job[completed]",
    )

    create_start.assert_awaited_once()
    assert create_start.await_count == contract["candidate_message_start_calls"]
    persist_content.assert_has_awaits(
        [
            call(
                assistant_message_id=assistant_initial.id,
                final_content=contract["persisted_final_contents"][0],
                thinking=None,
                metadata=ANY,
                finalize=False,
            ),
        ]
    )
    assert persist_content.await_count == contract["persist_call_count"]
    assert mock_db.rollback.await_count == contract["rollback_count"]
    record_usage.assert_awaited_once()
    assert record_usage.await_count == contract["record_candidate_token_usage_calls"]
    safe_record_usage.assert_not_awaited()


@pytest.mark.asyncio
async def test_chat_sse_memory_recall_progress_error_details_match_fixture(monkeypatch, mock_db):
    recall_events = await collect_visible_memory_recall_progress_error_events(
        monkeypatch, mock_db
    )
    by_step = {event["step"]: event for event in recall_events}
    for item in VISIBLE_MEMORY_RECALL_PROGRESS_ERROR_FIXTURE["step_expectations"]:
        actual = {"status": by_step[item["step"]]["status"], "detail": by_step[item["step"]]["detail"]}
        _assert_subset(actual, item["subset"], path=f"memory_recall_progress[{item['step']}]")

    done_event = by_step["done"]
    _assert_subset(
        done_event,
        VISIBLE_MEMORY_RECALL_PROGRESS_ERROR_FIXTURE["done_subset"],
        path="memory_recall_progress[done]",
    )


@pytest.mark.asyncio
async def test_chat_sse_memory_recall_progress_success_details_match_fixture(monkeypatch, mock_db):
    recall_events = await collect_visible_memory_recall_progress_success_events(
        monkeypatch, mock_db
    )
    by_step = {event["step"]: event for event in recall_events}
    for item in VISIBLE_MEMORY_RECALL_PROGRESS_SUCCESS_FIXTURE["step_expectations"]:
        actual = {"status": by_step[item["step"]]["status"], "detail": by_step[item["step"]]["detail"]}
        _assert_subset(actual, item["subset"], path=f"memory_recall_progress[{item['step']}]")

    done_event = by_step["done"]
    _assert_subset(
        done_event,
        VISIBLE_MEMORY_RECALL_PROGRESS_SUCCESS_FIXTURE["done_subset"],
        path="memory_recall_progress[done]",
    )


@pytest.mark.asyncio
async def test_chat_sse_image_job_success_payload_matches_fixture(monkeypatch, mock_db):
    events = await collect_image_job_success_events(monkeypatch, mock_db)
    image_jobs = _event_payloads(events, "image_job")
    _assert_subset(
        image_jobs[-1],
        IMAGE_JOB_FIXTURE["image_job_success"]["subset"],
        path="image_job[completed]",
    )
