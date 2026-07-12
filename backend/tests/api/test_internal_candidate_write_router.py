from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.rust_candidate_write import CandidateWriteClientError


def _scalar_result(value):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=value)
    return result


def _scalars_result(values):
    result = MagicMock()
    result.scalars.return_value.all.return_value = values
    return result


class _FakeChunk:
    def __init__(self, text: str, metadata: dict):
        self.text = text
        self.metadata = metadata

    def metadata_json(self) -> str:
        return json.dumps(self.metadata, ensure_ascii=False)


@pytest.mark.asyncio
async def test_internal_candidate_message_start_creates_assistant_message(
    client,
    mock_db,
):
    created_id = uuid.uuid4()
    conversation_id = uuid.uuid4()
    parent_id = uuid.uuid4()
    regen_group_id = uuid.uuid4()

    sibling = SimpleNamespace(is_active=True)
    mock_db.execute = AsyncMock(
        side_effect=[
            _scalar_result(conversation_id),
            _scalar_result(True),
            _scalars_result([sibling]),
        ]
    )

    with patch("app.services.message_branch.uuid.uuid4", return_value=created_id):
        resp = await client.post(
            "/_internal/candidate-write/message-start",
            json={
                "conversation_id": str(conversation_id),
                "parent_id": str(parent_id),
                "regen_group_id": str(regen_group_id),
            },
        )

    assert resp.status_code == 200
    assert resp.json() == {
        "message_id": str(created_id),
        "conversation_id": str(conversation_id),
        "role": "assistant",
        "regen_group_id": str(regen_group_id),
    }
    mock_db.add.assert_called_once()
    mock_db.flush.assert_awaited_once()
    mock_db.commit.assert_awaited_once()
    mock_db.refresh.assert_awaited_once()
    assert mock_db.execute.await_count == 3
    assert sibling.is_active is False


@pytest.mark.asyncio
async def test_internal_candidate_message_start_rejects_inactive_parent(
    client,
    mock_db,
):
    conversation_id = uuid.uuid4()
    parent_id = uuid.uuid4()
    mock_db.execute = AsyncMock(
        side_effect=[
            _scalar_result(conversation_id),
            _scalar_result(False),
        ]
    )

    resp = await client.post(
        "/_internal/candidate-write/message-start",
        json={
            "conversation_id": str(conversation_id),
            "parent_id": str(parent_id),
            "regen_group_id": None,
        },
    )

    assert resp.status_code == 409
    assert resp.json() == {"detail": "Parent message is no longer active"}
    mock_db.add.assert_not_called()
    mock_db.flush.assert_not_awaited()
    mock_db.commit.assert_not_awaited()
    mock_db.rollback.assert_awaited_once()


@pytest.mark.asyncio
async def test_internal_candidate_message_content_updates_existing_message(
    client,
    mock_db,
):
    message_id = uuid.uuid4()
    message = MagicMock()
    message.id = message_id
    message.content = ""
    message.thinking = None
    message.metadata_ = None
    mock_db.execute = AsyncMock(return_value=_scalar_result(message))

    resp = await client.post(
        "/_internal/candidate-write/message-content",
        json={
            "assistant_message_id": str(message_id),
            "final_content": "updated content",
            "thinking": "step 1",
            "metadata": {"prompt_inspect": {"total_token_estimate": 3}},
        },
    )

    assert resp.status_code == 200
    assert resp.json() == {"assistant_message_id": str(message_id)}
    assert message.content == "updated content"
    assert message.thinking == "step 1"
    assert message.metadata_ == {
        "prompt_inspect": {"total_token_estimate": 3},
        "_stream_lifecycle": "finalized",
    }
    mock_db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_internal_candidate_message_content_can_persist_draft_metadata(
    client,
    mock_db,
):
    message_id = uuid.uuid4()
    message = MagicMock()
    message.id = message_id
    message.content = ""
    message.thinking = None
    message.metadata_ = None
    mock_db.execute = AsyncMock(return_value=_scalar_result(message))

    resp = await client.post(
        "/_internal/candidate-write/message-content",
        json={
            "assistant_message_id": str(message_id),
            "final_content": "",
            "metadata": {"prompt_inspect": {"total_token_estimate": 3}},
            "finalize": False,
        },
    )

    assert resp.status_code == 200
    assert message.metadata_ == {"prompt_inspect": {"total_token_estimate": 3}}
    mock_db.commit.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize("lifecycle", ["cancelled_partial", "cancelled_empty", "finalized"])
async def test_internal_candidate_message_content_rejects_non_writable_draft(
    client,
    mock_db,
    lifecycle,
):
    message_id = uuid.uuid4()
    message = MagicMock()
    message.id = message_id
    message.metadata_ = {"_stream_lifecycle": lifecycle}
    mock_db.execute = AsyncMock(return_value=_scalar_result(message))

    resp = await client.post(
        "/_internal/candidate-write/message-content",
        json={
            "assistant_message_id": str(message_id),
            "final_content": "stale draft",
            "finalize": False,
        },
    )

    assert resp.status_code == 409
    assert resp.json() == {"detail": "Assistant message is no longer writable"}
    mock_db.rollback.assert_awaited_once()
    mock_db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_internal_candidate_message_content_materializes_rust_message_not_found_when_candidate_write_enabled(
    client,
    mock_db,
):
    message_id = uuid.uuid4()
    mock_db.execute = AsyncMock(return_value=_scalar_result(None))

    with (
        patch("app.routers.internal_candidate_write.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.internal_candidate_write.materialize_candidate_message_not_found_detail",
            new=AsyncMock(return_value={"status_code": 404, "detail": "Message not found"}),
        ),
    ):
        resp = await client.post(
            "/_internal/candidate-write/message-content",
            json={
                "assistant_message_id": str(message_id),
                "final_content": "updated content",
            },
        )

    assert resp.status_code == 404
    assert resp.json() == {"detail": "Message not found"}
    mock_db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_internal_candidate_message_content_maps_rust_control_plane_error_when_candidate_write_enabled(
    client,
    mock_db,
):
    message_id = uuid.uuid4()
    mock_db.execute = AsyncMock(return_value=_scalar_result(None))

    with (
        patch("app.routers.internal_candidate_write.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.internal_candidate_write.materialize_candidate_message_not_found_detail",
            new=AsyncMock(
                side_effect=CandidateWriteClientError(
                    "gateway timeout",
                    status_code=502,
                    body={"error": "gateway timeout"},
                )
            ),
        ),
    ):
        resp = await client.post(
            "/_internal/candidate-write/message-content",
            json={
                "assistant_message_id": str(message_id),
                "final_content": "updated content",
            },
        )

    assert resp.status_code == 502
    assert resp.json() == {"detail": "gateway timeout"}
    mock_db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_internal_candidate_token_usage_records_ledger_entry(
    client,
    mock_db,
):
    assistant_message_id = uuid.uuid4()
    conversation_id = uuid.uuid4()
    user_id = uuid.uuid4()

    ledger_id = uuid.uuid4()
    ledger = MagicMock()
    ledger.id = ledger_id
    ledger.conversation_id = conversation_id
    ledger.provider = "fake"
    ledger.model = "fake-model"
    ledger.task_type = "main_chat"
    ledger.prompt_tokens = 12
    ledger.cache_write_prompt_tokens = 1
    ledger.cache_read_prompt_tokens = 2
    ledger.completion_tokens = 6
    ledger.total_tokens = 21
    ledger.has_split_cache_tokens = True

    with patch(
        "app.routers.internal_candidate_write.record_usage",
        new_callable=AsyncMock,
        return_value=ledger,
    ) as mock_record_usage:
        resp = await client.post(
            "/_internal/candidate-write/token-usage",
            json={
                "assistant_message_id": str(assistant_message_id),
                "token_usage": {
                    "user_id": str(user_id),
                    "conversation_id": str(conversation_id),
                    "model_preset_id": None,
                    "provider": "fake",
                    "model": "fake-model",
                    "task_type": "main_chat",
                    "prompt_tokens": 12,
                    "cache_write_prompt_tokens": 1,
                    "cache_read_prompt_tokens": 2,
                    "completion_tokens": 6,
                    "total_tokens": 21,
                    "estimated_cost": 0.42,
                },
                "memory_writeback": None,
            },
        )

    assert resp.status_code == 200
    assert resp.json() == {
        "id": str(ledger_id),
        "conversation_id": str(conversation_id),
        "provider": "fake",
        "model": "fake-model",
        "task_type": "main_chat",
        "prompt_tokens": 12,
        "cache_write_prompt_tokens": 1,
        "cache_read_prompt_tokens": 2,
        "completion_tokens": 6,
        "total_tokens": 21,
        "has_split_cache_tokens": True,
    }
    mock_record_usage.assert_awaited_once()
    mock_db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_internal_candidate_memory_writeback_enqueues_command(
    client,
):
    message_id = uuid.uuid4()
    user_id = uuid.uuid4()
    character_id = uuid.uuid4()
    conversation_id = uuid.uuid4()
    profile_id = uuid.uuid4()
    source_message_id = uuid.uuid4()

    with patch(
        "app.routers.internal_candidate_write._enqueue_memory_writeback",
        new_callable=AsyncMock,
    ) as mock_enqueue:
        resp = await client.post(
            "/_internal/candidate-write/memory-writeback",
            json={
                "message_id": str(message_id),
                "command": {
                    "user_id": str(user_id),
                    "character_id": str(character_id),
                    "conversation_id": str(conversation_id),
                    "user_profile_id": str(profile_id),
                    "message_ids": [str(source_message_id), str(message_id)],
                },
            },
        )

    assert resp.status_code == 200
    assert resp.json() == {
        "message_id": str(message_id),
        "status": "enqueued",
    }
    mock_enqueue.assert_awaited_once()
    enqueued_command = mock_enqueue.await_args.args[0]
    assert enqueued_command.user_id == user_id
    assert enqueued_command.character_id == character_id
    assert enqueued_command.conversation_id == conversation_id
    assert enqueued_command.user_profile_id == profile_id
    assert enqueued_command.message_ids == [source_message_id, message_id]


@pytest.mark.asyncio
async def test_internal_candidate_memory_writeback_prepare_builds_record_plans(
    client,
    mock_db,
):
    user_id = uuid.uuid4()
    character_id = uuid.uuid4()
    conversation_id = uuid.uuid4()
    profile_id = uuid.uuid4()
    first_message_id = uuid.uuid4()
    second_message_id = uuid.uuid4()
    first_message = MagicMock()
    first_message.id = first_message_id
    first_message.role = "user"
    first_message.content = "hello"
    first_message.created_at = datetime(2026, 1, 1, 10, 0, tzinfo=timezone.utc)
    second_message = MagicMock()
    second_message.id = second_message_id
    second_message.role = "assistant"
    second_message.content = "world"
    second_message.created_at = datetime(2026, 1, 1, 10, 1, tzinfo=timezone.utc)

    execute_result = MagicMock()
    execute_result.scalars = MagicMock(
        return_value=MagicMock(all=MagicMock(return_value=[first_message, second_message]))
    )
    mock_db.execute = AsyncMock(return_value=execute_result)

    with (
        patch(
            "app.routers.internal_candidate_write._is_rebuild_in_progress",
            new_callable=AsyncMock,
            return_value=False,
        ),
        patch(
            "app.routers.internal_candidate_write._resolve_profile_id",
            new_callable=AsyncMock,
            return_value=profile_id,
        ),
        patch(
            "app.routers.internal_candidate_write._build_speaker_labels",
            new_callable=AsyncMock,
            return_value={"user": "小林", "assistant": "Ava"},
        ),
    ):
        resp = await client.post(
            "/_internal/candidate-write/memory-writeback-prepare",
            json={
                "user_id": str(user_id),
                "character_id": str(character_id),
                "conversation_id": str(conversation_id),
                "message_ids": [str(first_message_id), str(second_message_id)],
                "user_profile_id": str(profile_id),
                "max_chunk_chars": 2000,
            },
        )

    assert resp.status_code == 200
    assert resp.json() == {
        "progress_message_id": str(second_message_id),
        "user_profile_id": str(profile_id),
        "message_count": 2,
        "skip_reason": None,
        "record_plans": [
            {
                "content": "小林: hello\nAva: world",
                "chunk_metadata_json": (
                    "{\"speakers\": [\"Ava\", \"小林\"], \"turn_count\": 2, "
                    "\"message_ids\": [\"%s\", \"%s\"], \"date\": \"2026-01-01\", "
                    "\"time_start\": \"10:00\", \"time_end\": \"10:01\"}"
                )
                % (str(first_message_id), str(second_message_id)),
                "source_message_ids": [str(first_message_id), str(second_message_id)],
                "user_profile_id": str(profile_id),
            }
        ],
    }


@pytest.mark.asyncio
async def test_internal_candidate_memory_writeback_prepare_short_circuits_on_rebuild(
    client,
):
    assistant_message_id = uuid.uuid4()
    profile_id = uuid.uuid4()

    with patch(
        "app.routers.internal_candidate_write._is_rebuild_in_progress",
        new_callable=AsyncMock,
        return_value=True,
    ):
        resp = await client.post(
            "/_internal/candidate-write/memory-writeback-prepare",
            json={
                "user_id": str(uuid.uuid4()),
                "character_id": str(uuid.uuid4()),
                "conversation_id": str(uuid.uuid4()),
                "message_ids": [str(assistant_message_id)],
                "user_profile_id": str(profile_id),
                "max_chunk_chars": 2000,
            },
        )

    assert resp.status_code == 200
    assert resp.json() == {
        "progress_message_id": str(assistant_message_id),
        "user_profile_id": str(profile_id),
        "message_count": 0,
        "skip_reason": "rebuild_in_progress",
        "record_plans": [],
    }


@pytest.mark.asyncio
async def test_internal_candidate_memory_writeback_embed_rejects_empty_texts(
    client,
):
    resp = await client.post(
        "/_internal/candidate-write/memory-writeback-embed",
        json={
            "user_id": str(uuid.uuid4()),
            "character_id": str(uuid.uuid4()),
            "conversation_id": str(uuid.uuid4()),
            "texts": [],
        },
    )

    assert resp.status_code == 422
    assert resp.json() == {
        "error": "invalid input: memory writeback embedding texts cannot be empty",
    }


@pytest.mark.asyncio
async def test_internal_candidate_memory_writeback_embed_returns_vectors_and_usage(
    client,
    mock_db,
):
    user_id = uuid.uuid4()
    character_id = uuid.uuid4()
    conversation_id = uuid.uuid4()
    usage_one = SimpleNamespace(
        provider="openai",
        model="text-embedding-3-small",
        task_type="embedding",
        model_preset_id=None,
        prompt_tokens=12,
        cache_write_prompt_tokens=0,
        cache_read_prompt_tokens=2,
        completion_tokens=0,
        total_tokens=12,
        estimated_cost=0.0012,
    )
    usage_two = SimpleNamespace(
        provider="openai",
        model="text-embedding-3-small",
        task_type="embedding",
        model_preset_id=None,
        prompt_tokens=8,
        cache_write_prompt_tokens=0,
        cache_read_prompt_tokens=1,
        completion_tokens=0,
        total_tokens=8,
        estimated_cost=0.0008,
    )
    fake_adapter = SimpleNamespace(
        embed=AsyncMock(
            side_effect=[
                SimpleNamespace(vector=[0.1, 0.2], usage=usage_one),
                SimpleNamespace(vector=[0.3, 0.4], usage=usage_two),
            ]
        )
    )

    with (
        patch(
            "app.routers.internal_candidate_write.ModelPolicy.resolve",
            new_callable=AsyncMock,
            return_value=fake_adapter,
        ) as mock_resolve,
        patch(
            "app.routers.internal_candidate_write.validate_and_lock_embedding_dim",
            new_callable=AsyncMock,
        ) as mock_lock_dim,
        patch(
            "app.routers.internal_candidate_write.safe_record_usage",
            new_callable=AsyncMock,
        ) as mock_safe_record_usage,
    ):
        resp = await client.post(
            "/_internal/candidate-write/memory-writeback-embed",
            json={
                "user_id": str(user_id),
                "character_id": str(character_id),
                "conversation_id": str(conversation_id),
                "texts": ["hello", "world"],
            },
        )

    assert resp.status_code == 200
    assert resp.json() == {
        "provider": "openai",
        "model": "text-embedding-3-small",
        "vectors": [[0.1, 0.2], [0.3, 0.4]],
        "prompt_tokens": 20,
        "cache_write_prompt_tokens": 0,
        "cache_read_prompt_tokens": 3,
        "completion_tokens": 0,
        "total_tokens": 20,
        "estimated_cost": 0.002,
    }
    mock_resolve.assert_awaited_once_with(mock_db, user_id, "embedding")
    assert fake_adapter.embed.await_count == 2
    mock_lock_dim.assert_awaited_once_with(
        mock_db,
        character_id,
        embedding_dim=2,
        embedding_model="text-embedding-3-small",
    )
    mock_safe_record_usage.assert_awaited_once()
    _, called_user_id, called_usage = mock_safe_record_usage.await_args.args
    assert called_user_id == user_id
    assert called_usage.prompt_tokens == 20
    assert called_usage.cache_read_prompt_tokens == 3
    assert called_usage.total_tokens == 20
    assert called_usage.estimated_cost == 0.002
    assert mock_safe_record_usage.await_args.kwargs == {
        "task_type": "embedding",
        "conversation_id": conversation_id,
    }


@pytest.mark.asyncio
async def test_internal_candidate_memory_writeback_embed_surfaces_configuration_error(
    client,
    mock_db,
):
    user_id = uuid.uuid4()
    character_id = uuid.uuid4()
    conversation_id = uuid.uuid4()

    with patch(
        "app.routers.internal_candidate_write.ModelPolicy.resolve",
        new_callable=AsyncMock,
        side_effect=ValueError("No model configured for task_type=embedding. Admin default is not configured."),
    ):
        resp = await client.post(
            "/_internal/candidate-write/memory-writeback-embed",
            json={
                "user_id": str(user_id),
                "character_id": str(character_id),
                "conversation_id": str(conversation_id),
                "texts": ["hello"],
            },
        )

    assert resp.status_code == 500
    assert resp.json() == {
        "error": "No model configured for task_type=embedding. Admin default is not configured.",
    }


@pytest.mark.asyncio
async def test_internal_candidate_memory_writeback_store_persists_records(
    client,
    mock_db,
):
    user_id = uuid.uuid4()
    character_id = uuid.uuid4()
    profile_id = uuid.uuid4()
    source_message_id = str(uuid.uuid4())

    resp = await client.post(
        "/_internal/candidate-write/memory-writeback-store",
        json={
            "records": [
                {
                    "user_id": str(user_id),
                    "character_id": str(character_id),
                    "user_profile_id": str(profile_id),
                    "content": "小林: hello",
                    "embedding": [0.1, 0.2, 0.3],
                    "source_type": "chat",
                    "chunk_metadata_json": "{\"turn_count\":1}",
                    "source_message_ids": [source_message_id],
                }
            ]
        },
    )

    assert resp.status_code == 200
    assert resp.json() == {"stored_count": 1}
    mock_db.commit.assert_awaited_once()
    stored_record = mock_db.add.call_args.args[0]
    assert stored_record.user_id == user_id
    assert stored_record.character_id == character_id
    assert stored_record.user_profile_id == profile_id
    assert stored_record.content == "小林: hello"
    assert stored_record.embedding == [0.1, 0.2, 0.3]
    assert stored_record.source_type == "chat"
    assert stored_record.chunk_metadata == "{\"turn_count\":1}"
    assert stored_record.source_message_ids == [source_message_id]


@pytest.mark.asyncio
async def test_internal_candidate_memory_writeback_progress_writes_snapshot_and_event(
    client,
):
    user_id = uuid.uuid4()
    message_id = uuid.uuid4()
    setex = AsyncMock()
    publish = AsyncMock()

    with (
        patch(
            "app.routers.internal_candidate_write.redis_client.setex",
            new=setex,
        ),
        patch(
            "app.routers.internal_candidate_write.redis_client.publish",
            new=publish,
        ),
    ):
        resp = await client.post(
            "/_internal/candidate-write/memory-writeback-progress",
            json={
                "user_id": str(user_id),
                "message_id": str(message_id),
                "step": "embedding",
                "status": "running",
                "detail": {"vector_count": 2},
            },
        )

    assert resp.status_code == 200
    assert resp.json() == {
        "message_id": str(message_id),
        "step": "embedding",
        "status": "running",
    }
    payload = json.dumps(
        {
            "step": "embedding",
            "status": "running",
            "detail": {"vector_count": 2},
        }
    )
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
async def test_internal_candidate_memory_writeback_compress_returns_summary(
    client,
    mock_db,
):
    user_id = uuid.uuid4()
    character_id = uuid.uuid4()

    with patch(
        "app.routers.internal_candidate_write.run_compression",
        new_callable=AsyncMock,
        return_value={
            "world_anchor_compressed": True,
            "character_dynamics_compressed": 2,
        },
    ) as mock_compress:
        resp = await client.post(
            "/_internal/candidate-write/memory-writeback-compress",
            json={
                "user_id": str(user_id),
                "character_id": str(character_id),
            },
        )

    assert resp.status_code == 200
    assert resp.json() == {
        "world_anchor_compressed": True,
        "character_dynamics_compressed": 2,
    }
    mock_compress.assert_awaited_once_with(mock_db, user_id, character_id)


@pytest.mark.asyncio
async def test_internal_candidate_memory_writeback_execute_short_circuits_on_rebuild(
    client,
):
    assistant_message_id = uuid.uuid4()
    profile_id = uuid.uuid4()

    with patch(
        "app.routers.internal_candidate_write._prepare_memory_writeback_context",
        new_callable=AsyncMock,
        return_value=SimpleNamespace(
            progress_message_id=assistant_message_id,
            user_profile_id=profile_id,
            messages=[],
            chunks=[],
            skip_reason="rebuild_in_progress",
        ),
    ):
        resp = await client.post(
            "/_internal/candidate-write/memory-writeback-execute",
            json={
                "user_id": str(uuid.uuid4()),
                "character_id": str(uuid.uuid4()),
                "conversation_id": str(uuid.uuid4()),
                "message_ids": [str(assistant_message_id)],
                "user_profile_id": str(profile_id),
                "max_chunk_chars": 2000,
            },
        )

    assert resp.status_code == 200
    assert resp.json() == {
        "progress_message_id": str(assistant_message_id),
        "user_profile_id": str(profile_id),
        "status": "skipped_rebuild_in_progress",
        "chunks_stored": 0,
        "compression": None,
        "error": None,
    }


@pytest.mark.asyncio
async def test_prepare_memory_writeback_context_scopes_effective_message_load(mock_db):
    from app.routers import internal_candidate_write as candidate_write_module

    user_id = uuid.uuid4()
    character_id = uuid.uuid4()
    conversation_id = uuid.uuid4()
    effective_message_id = uuid.uuid4()
    inactive_message_id = uuid.uuid4()
    profile_id = uuid.uuid4()
    message = MagicMock(id=effective_message_id)
    load_messages = AsyncMock(return_value=[message])
    chunk = MagicMock()

    with (
        patch.object(
            candidate_write_module,
            "_is_rebuild_in_progress",
            new=AsyncMock(return_value=False),
        ),
        patch.object(
            candidate_write_module,
            "load_effective_writeback_messages",
            new=load_messages,
        ),
        patch.object(
            candidate_write_module,
            "_resolve_profile_id",
            new=AsyncMock(return_value=profile_id),
        ),
        patch.object(
            candidate_write_module,
            "_build_speaker_labels",
            new=AsyncMock(return_value={"user": "小林"}),
        ),
        patch.object(
            candidate_write_module,
            "chunk_by_turns",
            return_value=[chunk],
        ) as chunk_messages,
    ):
        prepared = await candidate_write_module._prepare_memory_writeback_context(
            mock_db,
            user_id=user_id,
            character_id=character_id,
            conversation_id=conversation_id,
            message_ids=[effective_message_id, inactive_message_id],
            user_profile_id=None,
            max_chunk_chars=2000,
        )

    load_messages.assert_awaited_once_with(
        mock_db,
        user_id=user_id,
        character_id=character_id,
        conversation_id=conversation_id,
        message_ids=[effective_message_id, inactive_message_id],
    )
    chunk_messages.assert_called_once_with(
        [message],
        max_chunk_chars=2000,
        speaker_labels={"user": "小林"},
    )
    assert prepared.progress_message_id == effective_message_id
    assert prepared.messages == [message]
    assert prepared.chunks == [chunk]


@pytest.mark.asyncio
async def test_internal_candidate_memory_writeback_execute_returns_no_messages(
    client,
):
    progress_message_id = uuid.uuid4()
    profile_id = uuid.uuid4()

    with patch(
        "app.routers.internal_candidate_write._prepare_memory_writeback_context",
        new_callable=AsyncMock,
        return_value=SimpleNamespace(
            progress_message_id=progress_message_id,
            user_profile_id=profile_id,
            messages=[],
            chunks=[],
            skip_reason=None,
        ),
    ):
        resp = await client.post(
            "/_internal/candidate-write/memory-writeback-execute",
            json={
                "user_id": str(uuid.uuid4()),
                "character_id": str(uuid.uuid4()),
                "conversation_id": str(uuid.uuid4()),
                "message_ids": [str(progress_message_id)],
                "user_profile_id": str(profile_id),
                "max_chunk_chars": 2000,
            },
        )

    assert resp.status_code == 200
    assert resp.json() == {
        "progress_message_id": str(progress_message_id),
        "user_profile_id": str(profile_id),
        "status": "no_messages",
        "chunks_stored": 0,
        "compression": None,
        "error": None,
    }


@pytest.mark.asyncio
async def test_internal_candidate_memory_writeback_execute_returns_no_chunks(
    client,
):
    progress_message_id = uuid.uuid4()
    profile_id = uuid.uuid4()

    with patch(
        "app.routers.internal_candidate_write._prepare_memory_writeback_context",
        new_callable=AsyncMock,
        return_value=SimpleNamespace(
            progress_message_id=progress_message_id,
            user_profile_id=profile_id,
            messages=[MagicMock(id=progress_message_id)],
            chunks=[],
            skip_reason=None,
        ),
    ):
        resp = await client.post(
            "/_internal/candidate-write/memory-writeback-execute",
            json={
                "user_id": str(uuid.uuid4()),
                "character_id": str(uuid.uuid4()),
                "conversation_id": str(uuid.uuid4()),
                "message_ids": [str(progress_message_id)],
                "user_profile_id": str(profile_id),
                "max_chunk_chars": 2000,
            },
        )

    assert resp.status_code == 200
    assert resp.json() == {
        "progress_message_id": str(progress_message_id),
        "user_profile_id": str(profile_id),
        "status": "no_chunks",
        "chunks_stored": 0,
        "compression": None,
        "error": None,
    }


@pytest.mark.asyncio
async def test_internal_candidate_memory_writeback_execute_returns_embedding_error(
    client,
    mock_db,
):
    user_id = uuid.uuid4()
    character_id = uuid.uuid4()
    conversation_id = uuid.uuid4()
    progress_message_id = uuid.uuid4()
    profile_id = uuid.uuid4()
    chunk = _FakeChunk(
        text="小林: hello\nAva: world",
        metadata={"message_ids": [str(progress_message_id)]},
    )

    with (
        patch(
            "app.routers.internal_candidate_write._prepare_memory_writeback_context",
            new_callable=AsyncMock,
            return_value=SimpleNamespace(
                progress_message_id=progress_message_id,
                user_profile_id=profile_id,
                messages=[MagicMock(id=progress_message_id)],
                chunks=[chunk],
                skip_reason=None,
            ),
        ),
        patch(
            "app.routers.internal_candidate_write.embed_texts",
            new_callable=AsyncMock,
            side_effect=RuntimeError("embedding boom"),
        ),
    ):
        resp = await client.post(
            "/_internal/candidate-write/memory-writeback-execute",
            json={
                "user_id": str(user_id),
                "character_id": str(character_id),
                "conversation_id": str(conversation_id),
                "message_ids": [str(progress_message_id)],
                "user_profile_id": str(profile_id),
                "max_chunk_chars": 2000,
            },
        )

    assert resp.status_code == 200
    assert resp.json() == {
        "progress_message_id": str(progress_message_id),
        "user_profile_id": str(profile_id),
        "status": "embedding_error",
        "chunks_stored": 0,
        "compression": None,
        "error": "embedding boom",
    }
    mock_db.add.assert_not_called()
    mock_db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_internal_candidate_memory_writeback_execute_rejects_vector_count_mismatch(
    client,
    mock_db,
):
    user_id = uuid.uuid4()
    character_id = uuid.uuid4()
    conversation_id = uuid.uuid4()
    progress_message_id = uuid.uuid4()
    chunks = [
        _FakeChunk(text="first", metadata={"message_ids": [str(progress_message_id)]}),
        _FakeChunk(text="second", metadata={"message_ids": [str(progress_message_id)]}),
    ]
    compression = AsyncMock(side_effect=AssertionError("compression should not run"))

    with (
        patch(
            "app.routers.internal_candidate_write._prepare_memory_writeback_context",
            new_callable=AsyncMock,
            return_value=SimpleNamespace(
                progress_message_id=progress_message_id,
                user_profile_id=None,
                messages=[MagicMock(id=progress_message_id)],
                chunks=chunks,
                skip_reason=None,
            ),
        ),
        patch(
            "app.routers.internal_candidate_write.embed_texts",
            new_callable=AsyncMock,
            return_value=[[0.1, 0.2]],
        ),
        patch(
            "app.routers.internal_candidate_write.run_compression",
            new=compression,
        ),
    ):
        resp = await client.post(
            "/_internal/candidate-write/memory-writeback-execute",
            json={
                "user_id": str(user_id),
                "character_id": str(character_id),
                "conversation_id": str(conversation_id),
                "message_ids": [str(progress_message_id)],
                "max_chunk_chars": 2000,
            },
        )

    assert resp.status_code == 200
    assert resp.json() == {
        "progress_message_id": str(progress_message_id),
        "user_profile_id": None,
        "status": "embedding_error",
        "chunks_stored": 0,
        "compression": None,
        "error": "embedding_vector_count_mismatch: expected=2 actual=1",
    }
    mock_db.add.assert_not_called()
    mock_db.commit.assert_not_awaited()
    compression.assert_not_awaited()


@pytest.mark.asyncio
async def test_internal_candidate_memory_writeback_execute_stores_vectors_and_compresses(
    client,
    mock_db,
):
    user_id = uuid.uuid4()
    character_id = uuid.uuid4()
    conversation_id = uuid.uuid4()
    progress_message_id = uuid.uuid4()
    profile_id = uuid.uuid4()
    source_message_ids = [str(uuid.uuid4()), str(progress_message_id)]
    chunk = _FakeChunk(
        text="小林: hello\nAva: world",
        metadata={"message_ids": source_message_ids, "turn_count": 2},
    )

    with (
        patch(
            "app.routers.internal_candidate_write._prepare_memory_writeback_context",
            new_callable=AsyncMock,
            return_value=SimpleNamespace(
                progress_message_id=progress_message_id,
                user_profile_id=profile_id,
                messages=[MagicMock(id=progress_message_id)],
                chunks=[chunk],
                skip_reason=None,
            ),
        ),
        patch(
            "app.routers.internal_candidate_write.embed_texts",
            new_callable=AsyncMock,
            return_value=[[0.1, 0.2, 0.3]],
        ) as mock_embed,
        patch(
            "app.routers.internal_candidate_write.run_compression",
            new_callable=AsyncMock,
            return_value={
                "world_anchor_compressed": True,
                "character_dynamics_compressed": 2,
            },
        ) as mock_compress,
    ):
        resp = await client.post(
            "/_internal/candidate-write/memory-writeback-execute",
            json={
                "user_id": str(user_id),
                "character_id": str(character_id),
                "conversation_id": str(conversation_id),
                "message_ids": source_message_ids,
                "user_profile_id": str(profile_id),
                "max_chunk_chars": 2000,
            },
        )

    assert resp.status_code == 200
    assert resp.json() == {
        "progress_message_id": str(progress_message_id),
        "user_profile_id": str(profile_id),
        "status": "ok",
        "chunks_stored": 1,
        "compression": {
            "world_anchor_compressed": True,
            "character_dynamics_compressed": 2,
        },
        "error": None,
    }
    mock_embed.assert_awaited_once_with(
        mock_db,
        user_id,
        character_id,
        [chunk.text],
    )
    mock_compress.assert_awaited_once_with(mock_db, user_id, character_id)
    mock_db.commit.assert_awaited_once()
    stored_record = mock_db.add.call_args.args[0]
    assert stored_record.user_id == user_id
    assert stored_record.character_id == character_id
    assert stored_record.user_profile_id == profile_id
    assert stored_record.content == chunk.text
    assert stored_record.embedding == [0.1, 0.2, 0.3]
    assert stored_record.source_type == "chat"
    assert stored_record.source_message_ids == source_message_ids
    assert json.loads(stored_record.chunk_metadata)["user_profile_id"] == str(profile_id)


@pytest.mark.asyncio
async def test_internal_candidate_memory_writeback_execute_returns_partial_error_on_compression_failure(
    client,
    mock_db,
):
    user_id = uuid.uuid4()
    character_id = uuid.uuid4()
    conversation_id = uuid.uuid4()
    progress_message_id = uuid.uuid4()
    profile_id = uuid.uuid4()
    source_message_ids = [str(uuid.uuid4()), str(progress_message_id)]
    chunk = _FakeChunk(
        text="小林: hello\nAva: world",
        metadata={"message_ids": source_message_ids, "turn_count": 2},
    )

    with (
        patch(
            "app.routers.internal_candidate_write._prepare_memory_writeback_context",
            new_callable=AsyncMock,
            return_value=SimpleNamespace(
                progress_message_id=progress_message_id,
                user_profile_id=profile_id,
                messages=[MagicMock(id=progress_message_id)],
                chunks=[chunk],
                skip_reason=None,
            ),
        ),
        patch(
            "app.routers.internal_candidate_write.embed_texts",
            new_callable=AsyncMock,
            return_value=[[0.1, 0.2, 0.3]],
        ),
        patch(
            "app.routers.internal_candidate_write.run_compression",
            new_callable=AsyncMock,
            side_effect=RuntimeError("compression boom"),
        ),
    ):
        resp = await client.post(
            "/_internal/candidate-write/memory-writeback-execute",
            json={
                "user_id": str(user_id),
                "character_id": str(character_id),
                "conversation_id": str(conversation_id),
                "message_ids": source_message_ids,
                "user_profile_id": str(profile_id),
                "max_chunk_chars": 2000,
            },
        )

    assert resp.status_code == 200
    assert resp.json() == {
        "progress_message_id": str(progress_message_id),
        "user_profile_id": str(profile_id),
        "status": "partial_error",
        "chunks_stored": 1,
        "compression": None,
        "error": "compression boom",
    }
    mock_db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_internal_candidate_chat_finalize_updates_message_and_usage(
    client,
    mock_db,
):
    message_id = uuid.uuid4()
    conversation_id = uuid.uuid4()
    user_id = uuid.uuid4()
    character_id = uuid.uuid4()
    profile_id = uuid.uuid4()
    source_message_id = uuid.uuid4()

    message = MagicMock()
    message.id = message_id
    message.content = ""
    message.thinking = None
    message.metadata_ = None
    mock_db.execute = AsyncMock(return_value=_scalar_result(message))

    ledger = MagicMock()
    ledger.provider = "fake"
    ledger.model = "fake-model"
    ledger.prompt_tokens = 12
    ledger.cache_write_prompt_tokens = 1
    ledger.cache_read_prompt_tokens = 2
    ledger.completion_tokens = 6
    ledger.total_tokens = 21

    with (
        patch(
            "app.routers.internal_candidate_write.record_usage",
            new_callable=AsyncMock,
            return_value=ledger,
        ) as mock_record_usage,
        patch(
            "app.routers.internal_candidate_write._enqueue_memory_writeback",
            new_callable=AsyncMock,
        ) as mock_enqueue,
    ):
        resp = await client.post(
            "/_internal/candidate-write/chat-finalize",
            json={
                "assistant_message_id": str(message_id),
                "final_content": "final answer",
                "thinking": "step 2",
                "metadata": {"source": "python-rollback"},
                "plan": {
                    "assistant_message_id": str(message_id),
                    "token_usage": {
                        "user_id": str(user_id),
                        "conversation_id": str(conversation_id),
                        "model_preset_id": None,
                        "provider": "fake",
                        "model": "fake-model",
                        "task_type": "main_chat",
                        "prompt_tokens": 12,
                        "cache_write_prompt_tokens": 1,
                        "cache_read_prompt_tokens": 2,
                        "completion_tokens": 6,
                        "total_tokens": 21,
                        "estimated_cost": 0.42,
                    },
                    "memory_writeback": {
                        "user_id": str(user_id),
                        "character_id": str(character_id),
                        "conversation_id": str(conversation_id),
                        "user_profile_id": str(profile_id),
                        "message_ids": [str(source_message_id), str(message_id)],
                    },
                },
            },
        )

    assert resp.status_code == 200
    assert resp.json() == {
        "assistant_message_id": str(message_id),
        "token_usage_event": {
            "provider": "fake",
            "model": "fake-model",
            "prompt_tokens": 12,
            "cache_write_prompt_tokens": 1,
            "cache_read_prompt_tokens": 2,
            "completion_tokens": 6,
            "total_tokens": 21,
            "estimated_cost": 0.42,
        },
        "memory_update_event": {
            "message_id": str(message_id),
            "status": "enqueued",
        },
    }
    assert message.content == "final answer"
    assert message.thinking == "step 2"
    assert message.metadata_ == {"source": "python-rollback"}
    mock_record_usage.assert_awaited_once()
    mock_enqueue.assert_awaited_once()
    mock_db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_internal_candidate_chat_finalize_materializes_rust_message_not_found_when_candidate_write_enabled(
    client,
    mock_db,
):
    message_id = uuid.uuid4()
    mock_db.execute = AsyncMock(return_value=_scalar_result(None))

    with (
        patch("app.routers.internal_candidate_write.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.internal_candidate_write.materialize_candidate_message_not_found_detail",
            new=AsyncMock(return_value={"status_code": 404, "detail": "Message not found"}),
        ),
    ):
        resp = await client.post(
            "/_internal/candidate-write/chat-finalize",
            json={
                "assistant_message_id": str(message_id),
                "final_content": "final answer",
                "thinking": None,
                "metadata": None,
                "plan": {
                    "assistant_message_id": str(message_id),
                    "token_usage": {
                        "user_id": str(uuid.uuid4()),
                        "conversation_id": str(uuid.uuid4()),
                        "model_preset_id": None,
                        "provider": "fake",
                        "model": "fake-model",
                        "task_type": "main_chat",
                        "prompt_tokens": 12,
                        "cache_write_prompt_tokens": 1,
                        "cache_read_prompt_tokens": 2,
                        "completion_tokens": 6,
                        "total_tokens": 21,
                        "estimated_cost": 0.42,
                    },
                    "memory_writeback": None,
                },
            },
        )

    assert resp.status_code == 404
    assert resp.json() == {"detail": "Message not found"}
    mock_db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_internal_candidate_chat_finalize_maps_rust_control_plane_error_when_candidate_write_enabled(
    client,
    mock_db,
):
    message_id = uuid.uuid4()
    mock_db.execute = AsyncMock(return_value=_scalar_result(None))

    with (
        patch("app.routers.internal_candidate_write.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.internal_candidate_write.materialize_candidate_message_not_found_detail",
            new=AsyncMock(
                side_effect=CandidateWriteClientError(
                    "gateway timeout",
                    status_code=502,
                    body={"error": "gateway timeout"},
                )
            ),
        ),
    ):
        resp = await client.post(
            "/_internal/candidate-write/chat-finalize",
            json={
                "assistant_message_id": str(message_id),
                "final_content": "final answer",
                "thinking": None,
                "metadata": None,
                "plan": {
                    "assistant_message_id": str(message_id),
                    "token_usage": {
                        "user_id": str(uuid.uuid4()),
                        "conversation_id": str(uuid.uuid4()),
                        "model_preset_id": None,
                        "provider": "fake",
                        "model": "fake-model",
                        "task_type": "main_chat",
                        "prompt_tokens": 12,
                        "cache_write_prompt_tokens": 1,
                        "cache_read_prompt_tokens": 2,
                        "completion_tokens": 6,
                        "total_tokens": 21,
                        "estimated_cost": 0.42,
                    },
                    "memory_writeback": None,
                },
            },
        )

    assert resp.status_code == 502
    assert resp.json() == {"detail": "gateway timeout"}
    mock_db.commit.assert_not_awaited()
