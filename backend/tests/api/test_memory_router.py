"""Tests for the memory router."""

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.exceptions import NotFoundError
from app.services.rust_candidate_write import CandidateWriteClientError
from tests.conftest import USER_ID, CHAR_ID


def _make_mock_vector(content: str = "example vector content"):
    record = MagicMock()
    record.id = uuid.uuid4()
    record.content = content
    record.source_type = "chat"
    record.chunk_metadata = '{"message_ids":["m1"]}'
    record.user_profile_id = None
    record.source_message_ids = ["m1"]
    record.created_at = datetime(2026, 3, 4, 12, 0, tzinfo=timezone.utc)
    return record


@pytest.mark.asyncio
async def test_list_memory_records(client, mock_db):
    """GET /api/v1/memory/{table}/{character_id} returns paginated records."""
    with patch("app.routers.memory.list_records", new_callable=AsyncMock) as mock_list:
        mock_list.return_value = ([], 0)

        resp = await client.get(f"/api/v1/memory/world_anchor/{CHAR_ID}")

        assert resp.status_code == 200
        data = resp.json()
        assert data["items"] == []
        assert data["total"] == 0
        assert data["limit"] == 20
        assert data["offset"] == 0


@pytest.mark.asyncio
async def test_list_memory_records_custom_table(client, mock_db):
    """GET /api/v1/memory/{custom_table}/{character_id} returns 200 (uses MemoryGeneric)."""
    with patch("app.routers.memory.list_records", new_callable=AsyncMock) as mock_list:
        mock_list.return_value = ([], 0)

        resp = await client.get(f"/api/v1/memory/custom_table/{CHAR_ID}")

        assert resp.status_code == 200
        data = resp.json()
        assert data["items"] == []
        assert data["total"] == 0


@pytest.mark.asyncio
async def test_create_memory_record(client, mock_db):
    """POST /api/v1/memory/{table}/{character_id} creates a record."""
    from datetime import datetime, timezone

    mock_record = MagicMock()
    mock_record.id = uuid.uuid4()
    mock_record.user_id = USER_ID
    mock_record.character_id = CHAR_ID
    mock_record.content = {"mood": "happy"}
    mock_record.version = 1
    mock_record.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    mock_record.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    # Typed fields must be explicitly None so Pydantic doesn't see MagicMock
    mock_record.name = None
    mock_record.relationship = None
    mock_record.description = None
    mock_record.recent_dynamics = None
    mock_record.title = None
    mock_record.status = None
    mock_record.summary = None
    mock_record.source_date = None
    mock_record.event_date = None
    mock_record.recent_life_track = None
    mock_record.conversation_id = None
    mock_record.turn_start = None
    mock_record.turn_end = None

    with patch("app.routers.memory.create_record", new_callable=AsyncMock) as mock_create:
        mock_create.return_value = mock_record

        resp = await client.post(
            f"/api/v1/memory/mental_state/{CHAR_ID}",
            json={"content": {"mood": "happy"}},
        )

        assert resp.status_code == 201


@pytest.mark.asyncio
async def test_update_memory_record_not_found(client, mock_db):
    """PATCH /api/v1/memory/{table}/{record_id} returns 404 if not found."""
    record_id = uuid.uuid4()

    with patch("app.routers.memory.user_update_record", new_callable=AsyncMock) as mock_update:
        mock_update.return_value = None

        resp = await client.patch(
            f"/api/v1/memory/world_anchor/{record_id}",
            json={"content": {"setting": "forest"}},
        )

        assert resp.status_code == 404
        assert resp.json()["detail"] == "Record not found"


@pytest.mark.asyncio
async def test_delete_memory_record(client, mock_db):
    """DELETE /api/v1/memory/{table}/{record_id} returns 204."""
    record_id = uuid.uuid4()

    with patch("app.routers.memory.delete_record", new_callable=AsyncMock) as mock_delete:
        mock_delete.return_value = True

        resp = await client.delete(f"/api/v1/memory/characters/{record_id}")

        assert resp.status_code == 204


@pytest.mark.asyncio
async def test_delete_memory_record_not_found(client, mock_db):
    """DELETE /api/v1/memory/{table}/{record_id} returns 404 if not found."""
    record_id = uuid.uuid4()

    with patch("app.routers.memory.delete_record", new_callable=AsyncMock) as mock_delete:
        mock_delete.return_value = False

        resp = await client.delete(f"/api/v1/memory/characters/{record_id}")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Record not found"


@pytest.mark.asyncio
async def test_list_vectors_returns_serialized_records(client, mock_db):
    with (
        patch("app.routers.memory.get_or_404", new_callable=AsyncMock) as mock_get,
        patch("app.routers.memory.list_character_vectors", new_callable=AsyncMock) as mock_list,
    ):
        mock_get.return_value = MagicMock()
        mock_list.return_value = [_make_mock_vector()]

        resp = await client.get(f"/api/v1/memory/vectors/{CHAR_ID}?limit=20&offset=0")

    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["source_type"] == "chat"
    assert data[0]["source_message_ids"] == ["m1"]
    assert data[0]["content_preview"] == "example vector content"


@pytest.mark.asyncio
async def test_list_vectors_page_passes_filters(client, mock_db):
    with (
        patch("app.routers.memory.get_or_404", new_callable=AsyncMock) as mock_get,
        patch("app.routers.memory.list_character_vectors_page", new_callable=AsyncMock) as mock_list,
    ):
        mock_get.return_value = MagicMock()
        mock_list.return_value = ([_make_mock_vector("chat memory")], 1)

        resp = await client.get(
            f"/api/v1/memory/vectors/{CHAR_ID}/page?limit=10&offset=0&source_type=chat&q=memory&order=asc"
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 1
    assert data["limit"] == 10
    assert data["offset"] == 0
    assert len(data["items"]) == 1
    _, kwargs = mock_list.await_args
    assert kwargs["limit"] == 10
    assert kwargs["offset"] == 0
    assert kwargs["source_type"] == "chat"
    assert kwargs["keyword"] == "memory"
    assert kwargs["order"] == "asc"


@pytest.mark.asyncio
async def test_get_memory_health_returns_summary(client, mock_db):
    summary = {
        "character_id": CHAR_ID,
        "is_stale": True,
        "stale_tables": ["world_anchor"],
        "tables": [
            {
                "table_name": "world_anchor",
                "status": "stale",
                "reason": "message_deleted",
                "updated_at": "2026-01-01T00:00:00Z",
                "source": "message_delete_stale",
            }
        ],
    }

    with (
        patch("app.routers.memory.get_or_404", new_callable=AsyncMock) as mock_get,
        patch("app.routers.memory.get_memory_health_summary", new_callable=AsyncMock) as mock_health,
    ):
        mock_get.return_value = MagicMock()
        mock_health.return_value = summary

        resp = await client.get(f"/api/v1/memory/health/{CHAR_ID}")

    assert resp.status_code == 200
    data = resp.json()
    assert data["is_stale"] is True
    assert data["stale_tables"] == ["world_anchor"]
    assert data["tables"][0]["source"] == "message_delete_stale"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("method", "path", "payload", "service_patch"),
    [
        ("get", f"/api/v1/memory/vectors/{CHAR_ID}?limit=20&offset=0", None, "app.routers.memory.list_character_vectors"),
        ("get", f"/api/v1/memory/vectors/{CHAR_ID}/page?limit=10&offset=0", None, "app.routers.memory.list_character_vectors_page"),
        ("delete", f"/api/v1/memory/vectors/{CHAR_ID}", None, "app.routers.memory.clear_character_vectors"),
        ("get", f"/api/v1/memory/table-fill/auto-config/{CHAR_ID}", None, "app.routers.memory.get_auto_fill_config"),
        (
            "put",
            f"/api/v1/memory/table-fill/auto-config/{CHAR_ID}",
            {"enabled": True, "context_depth": 3, "update_frequency": 1},
            "app.routers.memory.upsert_auto_fill_config",
        ),
        ("get", f"/api/v1/memory/health/{CHAR_ID}", None, "app.routers.memory.get_memory_health_summary"),
    ],
)
async def test_memory_character_guard_materializes_rust_helper_when_candidate_write_enabled(
    client,
    mock_db,
    method,
    path,
    payload,
    service_patch,
):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    request = getattr(client, method)
    kwargs = {"json": payload} if payload is not None else {}
    with (
        patch("app.routers.memory.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.memory.materialize_candidate_character_not_found_detail",
            new=AsyncMock(return_value={"status_code": 404, "detail": "Ai Character not found"}),
        ) as mock_materialize,
        patch(service_patch, new_callable=AsyncMock) as mock_service,
    ):
        resp = await request(path, **kwargs)

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Ai Character not found"
    mock_materialize.assert_awaited_once_with()
    mock_service.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("method", "path", "payload", "service_patch"),
    [
        ("get", f"/api/v1/memory/vectors/{CHAR_ID}?limit=20&offset=0", None, "app.routers.memory.list_character_vectors"),
        ("get", f"/api/v1/memory/vectors/{CHAR_ID}/page?limit=10&offset=0", None, "app.routers.memory.list_character_vectors_page"),
        ("delete", f"/api/v1/memory/vectors/{CHAR_ID}", None, "app.routers.memory.clear_character_vectors"),
        ("get", f"/api/v1/memory/table-fill/auto-config/{CHAR_ID}", None, "app.routers.memory.get_auto_fill_config"),
        (
            "put",
            f"/api/v1/memory/table-fill/auto-config/{CHAR_ID}",
            {"enabled": True, "context_depth": 3, "update_frequency": 1},
            "app.routers.memory.upsert_auto_fill_config",
        ),
        ("get", f"/api/v1/memory/health/{CHAR_ID}", None, "app.routers.memory.get_memory_health_summary"),
    ],
)
async def test_memory_character_guard_maps_rust_control_plane_error_when_candidate_write_enabled(
    client,
    mock_db,
    method,
    path,
    payload,
    service_patch,
):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    request = getattr(client, method)
    kwargs = {"json": payload} if payload is not None else {}
    with (
        patch("app.routers.memory.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.memory.materialize_candidate_character_not_found_detail",
            new=AsyncMock(
                side_effect=CandidateWriteClientError(
                    "transport failed",
                    status_code=502,
                    body={"error": "Rust control-plane request failed"},
                )
            ),
        ),
        patch(service_patch, new_callable=AsyncMock) as mock_service,
    ):
        resp = await request(path, **kwargs)

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust control-plane request failed"
    mock_service.assert_not_awaited()


@pytest.mark.asyncio
async def test_generate_table_fill_passes_scheme_and_prompt(client, mock_db):
    """POST /api/v1/memory/table-fill/generate passes scheme_id and prompt_text."""
    with patch("app.routers.memory.generate_fill_instructions", new_callable=AsyncMock) as mock_generate:
        mock_generate.return_value = {"thought": None, "instructions": []}
        scheme_id = str(uuid.uuid4())

        resp = await client.post(
            "/api/v1/memory/table-fill/generate",
            json={
                "character_id": str(CHAR_ID),
                "scheme_id": scheme_id,
                "prompt_text": "custom prompt",
            },
        )

        assert resp.status_code == 200
        assert mock_generate.await_count == 1
        _, kwargs = mock_generate.await_args
        assert kwargs["scheme_id"] == uuid.UUID(scheme_id)
        assert kwargs["prompt_text"] == "custom prompt"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("error_detail", "materialize_patch", "expected_detail"),
    [
        (
            "Character not found",
            "app.routers.memory._materialize_character_not_found_detail",
            "Ai Character not found",
        ),
        (
            "Ai Character not found",
            "app.routers.memory._materialize_character_not_found_detail",
            "Ai Character not found",
        ),
        (
            "Scheme not found",
            "app.routers.memory._materialize_memory_table_fill_scheme_not_found_detail",
            "Scheme not found",
        ),
    ],
)
async def test_generate_table_fill_materializes_rust_not_found_detail_when_candidate_write_enabled(
    client,
    mock_db,
    error_detail,
    materialize_patch,
    expected_detail,
):
    with (
        patch("app.routers.memory.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.memory.generate_fill_instructions",
            new=AsyncMock(side_effect=ValueError(error_detail)),
        ),
        patch(
            materialize_patch,
            new=AsyncMock(return_value=(404, expected_detail)),
        ) as mock_materialize,
    ):
        resp = await client.post(
            "/api/v1/memory/table-fill/generate",
            json={"character_id": str(CHAR_ID)},
        )

    assert resp.status_code == 404
    assert resp.json()["detail"] == expected_detail
    mock_materialize.assert_awaited_once_with()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("error_detail", "materialize_patch"),
    [
        (
            "Character not found",
            "app.routers.memory._materialize_character_not_found_detail",
        ),
        (
            "Ai Character not found",
            "app.routers.memory._materialize_character_not_found_detail",
        ),
        (
            "Scheme not found",
            "app.routers.memory._materialize_memory_table_fill_scheme_not_found_detail",
        ),
    ],
)
async def test_generate_table_fill_maps_rust_control_plane_error_for_not_found_materializer(
    client,
    mock_db,
    error_detail,
    materialize_patch,
):
    with (
        patch("app.routers.memory.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.memory.generate_fill_instructions",
            new=AsyncMock(side_effect=ValueError(error_detail)),
        ),
        patch(
            materialize_patch,
            new=AsyncMock(
                side_effect=CandidateWriteClientError(
                    "transport failed",
                    status_code=502,
                    body={"error": "Rust control-plane request failed"},
                )
            ),
        ),
    ):
        resp = await client.post(
            "/api/v1/memory/table-fill/generate",
            json={"character_id": str(CHAR_ID)},
        )

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust control-plane request failed"


@pytest.mark.asyncio
async def test_list_table_fill_schemes(client, mock_db):
    """GET /api/v1/memory/table-fill/schemes returns scheme list."""
    with patch("app.routers.memory.list_table_fill_schemes", new_callable=AsyncMock) as mock_list:
        scheme_id = uuid.uuid4()
        item = MagicMock()
        item.id = scheme_id
        item.user_id = USER_ID
        item.name = "Default"
        item.prompt_text = "prompt"
        item.is_default = True
        item.temperature = 0.3
        item.blocks = []
        from datetime import datetime, timezone
        item.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        item.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        mock_list.return_value = [item]

        resp = await client.get("/api/v1/memory/table-fill/schemes")

        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert data[0]["id"] == str(scheme_id)
        assert data[0]["name"] == "Default"
        _, kwargs = mock_list.await_args
        assert kwargs["locale"] is None



@pytest.mark.asyncio
async def test_list_table_fill_schemes_with_blocks(client, mock_db):
    """GET /api/v1/memory/table-fill/schemes serializes nested blocks correctly."""
    with patch("app.routers.memory.list_table_fill_schemes", new_callable=AsyncMock) as mock_list:
        scheme_id = uuid.uuid4()
        block_id = uuid.uuid4()

        block = MagicMock()
        block.id = block_id
        block.scheme_id = scheme_id
        block.role = "system"
        block.title = "默认填表参考"
        block.content = "content"
        block.enabled = True
        block.order_no = 0
        from datetime import datetime, timezone
        block.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        block.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)

        item = MagicMock()
        item.id = scheme_id
        item.user_id = USER_ID
        item.name = "默认填表方案"
        item.prompt_text = ""
        item.is_default = True
        item.temperature = 0.3
        item.blocks = [block]
        item.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        item.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)

        mock_list.return_value = [item]

        resp = await client.get("/api/v1/memory/table-fill/schemes")

        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert len(data[0]["blocks"]) == 1
        assert data[0]["blocks"][0]["id"] == str(block_id)
        assert data[0]["blocks"][0]["scheme_id"] == str(scheme_id)

@pytest.mark.asyncio
async def test_list_table_fill_schemes_with_locale(client, mock_db):
    """GET /api/v1/memory/table-fill/schemes passes locale to service."""
    with patch("app.routers.memory.list_table_fill_schemes", new_callable=AsyncMock) as mock_list:
        mock_list.return_value = []

        resp = await client.get("/api/v1/memory/table-fill/schemes?locale=en-US")

        assert resp.status_code == 200
        _, kwargs = mock_list.await_args
        assert kwargs["locale"] == "en-US"


@pytest.mark.asyncio
async def test_get_writeback_status_new_path(client, mock_db, monkeypatch):
    """GET /api/v1/memory/writeback-status/{message_id} returns Redis progress."""
    redis_mock = AsyncMock()
    redis_mock.get = AsyncMock(return_value='{"step":"chunking","status":"running","detail":{"chunk_count":2}}')
    monkeypatch.setattr("app.redis.redis_client", redis_mock)

    resp = await client.get("/api/v1/memory/writeback-status/msg-1")

    assert resp.status_code == 200
    assert resp.json() == {
        "step": "chunking",
        "status": "running",
        "detail": {"chunk_count": 2},
    }
    redis_mock.get.assert_awaited_once_with(f"memory_writeback:{USER_ID}:msg-1")


@pytest.mark.asyncio
async def test_get_writeback_status_compat_path(client, mock_db, monkeypatch):
    """Deprecated character-scoped endpoint stays compatible."""
    redis_mock = AsyncMock()
    redis_mock.get = AsyncMock(return_value='{"step":"done","status":"completed","detail":{"chunks_stored":4}}')
    monkeypatch.setattr("app.redis.redis_client", redis_mock)

    resp = await client.get(f"/api/v1/memory/{CHAR_ID}/writeback-status/msg-2")

    assert resp.status_code == 200
    assert resp.json()["step"] == "done"
    assert resp.json()["status"] == "completed"
    redis_mock.get.assert_awaited_once_with(f"memory_writeback:{USER_ID}:msg-2")


@pytest.mark.asyncio
async def test_get_writeback_status_redis_failure_returns_404(client, mock_db, monkeypatch):
    """Redis failures are downgraded to 404 for polling fallback behavior."""
    redis_mock = AsyncMock()
    redis_mock.get = AsyncMock(side_effect=RuntimeError("redis unavailable"))
    monkeypatch.setattr("app.redis.redis_client", redis_mock)

    resp = await client.get("/api/v1/memory/writeback-status/msg-err")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "No writeback status found"


@pytest.mark.asyncio
async def test_duplicate_table_fill_scheme(client, mock_db):
    """POST /api/v1/memory/table-fill/schemes/{id}/duplicate returns duplicated scheme."""
    with patch("app.routers.memory.duplicate_table_fill_scheme", new_callable=AsyncMock) as mock_duplicate:
        scheme_id = uuid.uuid4()
        item = MagicMock()
        item.id = scheme_id
        item.user_id = USER_ID
        item.name = "Default (副本)"
        item.prompt_text = "prompt"
        item.is_default = False
        item.temperature = 0.3
        item.blocks = []
        from datetime import datetime, timezone
        item.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        item.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        mock_duplicate.return_value = item

        resp = await client.post(f"/api/v1/memory/table-fill/schemes/{uuid.uuid4()}/duplicate")

        assert resp.status_code == 201
        assert resp.json()["id"] == str(scheme_id)
        assert resp.json()["name"] == "Default (副本)"


@pytest.mark.asyncio
async def test_duplicate_table_fill_scheme_not_found(client, mock_db):
    """POST /api/v1/memory/table-fill/schemes/{id}/duplicate returns 404 when missing."""
    with patch("app.routers.memory.duplicate_table_fill_scheme", new_callable=AsyncMock) as mock_duplicate:
        mock_duplicate.return_value = None
        resp = await client.post(f"/api/v1/memory/table-fill/schemes/{uuid.uuid4()}/duplicate")

        assert resp.status_code == 404
        assert resp.json()["detail"] == "Scheme not found"


@pytest.mark.asyncio
async def test_clear_vectors_preflights_rust_boundary_when_candidate_write_enabled(client, mock_db):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=MagicMock())
    mock_db.execute = AsyncMock(return_value=result)

    with (
        patch("app.routers.memory.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.memory.preflight_candidate_memory_vector_clear",
            new_callable=AsyncMock,
        ) as mock_preflight,
        patch("app.routers.memory.clear_character_vectors", new_callable=AsyncMock) as mock_clear,
    ):
        resp = await client.delete(f"/api/v1/memory/vectors/{CHAR_ID}")

    assert resp.status_code == 204
    mock_preflight.assert_awaited_once_with(user_id=USER_ID, character_id=CHAR_ID)
    mock_clear.assert_awaited_once_with(mock_db, USER_ID, CHAR_ID)


@pytest.mark.asyncio
async def test_create_table_scheme_preflights_rust_boundary_when_candidate_write_enabled(
    client,
    mock_db,
):
    tables = {
        "tasks": {
            "display_name": "Tasks",
            "description": "",
            "single_row": False,
            "columns": [
                {
                    "key": "title",
                    "name": "Title",
                    "description": "",
                    "examples": [],
                    "typed_field": None,
                    "ui_type": "text",
                    "ui_options": [],
                    "ui_placeholder": None,
                }
            ],
            "rules": {"init": "", "insert": "", "update": "", "delete": ""},
            "checks": "",
        }
    }
    with (
        patch("app.routers.memory.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.memory.preflight_candidate_memory_table_scheme_create",
            new_callable=AsyncMock,
        ) as mock_preflight,
        patch("app.routers.memory.create_table_scheme_svc", new_callable=AsyncMock) as mock_create,
    ):
        scheme_id = uuid.uuid4()
        item = MagicMock()
        item.id = scheme_id
        item.user_id = USER_ID
        item.name = "My Scheme"
        item.description = "description"
        item.is_system = False
        item.tables = tables
        item.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        item.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        mock_create.return_value = item

        resp = await client.post(
            "/api/v1/memory/table-schemes",
            json={"name": "My Scheme", "description": "description", "tables": tables},
        )

    assert resp.status_code == 201
    mock_preflight.assert_awaited_once_with(
        user_id=USER_ID,
        name="My Scheme",
        description="description",
        tables=tables,
    )
    mock_create.assert_awaited_once()


@pytest.mark.asyncio
async def test_update_table_scheme_preflights_rust_boundary_when_candidate_write_enabled(
    client,
    mock_db,
):
    scheme_id = uuid.uuid4()
    tables = {
        "tasks": {
            "display_name": "Tasks",
            "description": "",
            "single_row": False,
            "columns": [],
            "rules": {"init": "", "insert": "", "update": "", "delete": ""},
            "checks": "",
        }
    }
    with (
        patch("app.routers.memory.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.memory.preflight_candidate_memory_table_scheme_update",
            new_callable=AsyncMock,
        ) as mock_preflight,
        patch("app.routers.memory.update_table_scheme_svc", new_callable=AsyncMock) as mock_update,
    ):
        item = MagicMock()
        item.id = scheme_id
        item.user_id = USER_ID
        item.name = "Updated Scheme"
        item.description = "updated"
        item.is_system = False
        item.tables = tables
        item.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        item.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        mock_update.return_value = item

        resp = await client.patch(
            f"/api/v1/memory/table-schemes/{scheme_id}",
            json={"name": "Updated Scheme", "description": "updated", "tables": tables},
        )

    assert resp.status_code == 200
    mock_preflight.assert_awaited_once_with(
        user_id=USER_ID,
        scheme_id=scheme_id,
        update_fields=["name", "description", "tables"],
        name="Updated Scheme",
        description="updated",
        tables=tables,
    )
    mock_update.assert_awaited_once()


@pytest.mark.asyncio
async def test_delete_table_scheme_preflights_rust_boundary_when_candidate_write_enabled(
    client,
    mock_db,
):
    scheme_id = uuid.uuid4()
    with (
        patch("app.routers.memory.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.memory.preflight_candidate_memory_table_scheme_delete",
            new_callable=AsyncMock,
        ) as mock_preflight,
        patch("app.routers.memory.delete_table_scheme_svc", new_callable=AsyncMock) as mock_delete,
    ):
        resp = await client.delete(f"/api/v1/memory/table-schemes/{scheme_id}")

    assert resp.status_code == 204
    mock_preflight.assert_awaited_once_with(user_id=USER_ID, scheme_id=scheme_id)
    mock_delete.assert_awaited_once_with(mock_db, USER_ID, scheme_id)


@pytest.mark.asyncio
async def test_duplicate_table_scheme_preflights_rust_boundary_when_candidate_write_enabled(
    client,
    mock_db,
):
    scheme_id = uuid.uuid4()
    tables = {
        "tasks": {
            "display_name": "Tasks",
            "description": "",
            "single_row": False,
            "columns": [],
            "rules": {"init": "", "insert": "", "update": "", "delete": ""},
            "checks": "",
        }
    }
    with (
        patch("app.routers.memory.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.memory.preflight_candidate_memory_table_scheme_duplicate",
            new_callable=AsyncMock,
        ) as mock_preflight,
        patch(
            "app.routers.memory.duplicate_table_scheme_svc",
            new_callable=AsyncMock,
        ) as mock_duplicate,
    ):
        item = MagicMock()
        item.id = uuid.uuid4()
        item.user_id = USER_ID
        item.name = "Duplicated Scheme"
        item.description = "duplicated"
        item.is_system = False
        item.tables = tables
        item.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        item.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        mock_duplicate.return_value = item

        resp = await client.post(f"/api/v1/memory/table-schemes/{scheme_id}/duplicate")

    assert resp.status_code == 201
    mock_preflight.assert_awaited_once_with(user_id=USER_ID, scheme_id=scheme_id)
    mock_duplicate.assert_awaited_once_with(mock_db, USER_ID, scheme_id)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("method", "path", "payload", "service_patch", "materialize_patch", "expected_detail"),
    [
        (
            "patch",
            f"/api/v1/memory/table-fill/schemes/{uuid.uuid4()}",
            {"name": "updated"},
            "app.routers.memory.update_table_fill_scheme",
            "app.routers.memory.materialize_candidate_memory_table_fill_scheme_not_found_detail",
            "Scheme not found",
        ),
        (
            "delete",
            f"/api/v1/memory/table-fill/schemes/{uuid.uuid4()}",
            None,
            "app.routers.memory.delete_table_fill_scheme",
            "app.routers.memory.materialize_candidate_memory_table_fill_scheme_not_found_detail",
            "Scheme not found",
        ),
        (
            "post",
            f"/api/v1/memory/table-fill/schemes/{uuid.uuid4()}/duplicate",
            None,
            "app.routers.memory.duplicate_table_fill_scheme",
            "app.routers.memory.materialize_candidate_memory_table_fill_scheme_not_found_detail",
            "Scheme not found",
        ),
        (
            "post",
            f"/api/v1/memory/table-fill/schemes/{uuid.uuid4()}/blocks",
            {"title": "Block Title"},
            "app.routers.memory.create_block",
            "app.routers.memory.materialize_candidate_memory_table_fill_scheme_not_found_detail",
            "Scheme not found",
        ),
        (
            "post",
            f"/api/v1/memory/table-fill/schemes/{uuid.uuid4()}/blocks/reorder",
            {"block_ids": [str(uuid.uuid4())]},
            "app.routers.memory.reorder_blocks",
            "app.routers.memory.materialize_candidate_memory_table_fill_scheme_not_found_detail",
            "Scheme not found",
        ),
        (
            "patch",
            f"/api/v1/memory/table-fill/schemes/blocks/{uuid.uuid4()}",
            {"title": "Updated Block"},
            "app.routers.memory.update_block",
            "app.routers.memory.materialize_candidate_memory_table_fill_block_not_found_detail",
            "Block not found",
        ),
        (
            "delete",
            f"/api/v1/memory/table-fill/schemes/blocks/{uuid.uuid4()}",
            None,
            "app.routers.memory.delete_block",
            "app.routers.memory.materialize_candidate_memory_table_fill_block_not_found_detail",
            "Block not found",
        ),
    ],
)
async def test_memory_table_fill_missing_resource_materializes_rust_helper_when_candidate_write_enabled(
    client,
    mock_db,
    method,
    path,
    payload,
    service_patch,
    materialize_patch,
    expected_detail,
):
    request = getattr(client, method)
    kwargs = {"json": payload} if payload is not None else {}
    with (
        patch("app.routers.memory.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.memory.preflight_candidate_memory_table_fill_scheme_update",
            new_callable=AsyncMock,
        ),
        patch(
            "app.routers.memory.preflight_candidate_memory_table_fill_scheme_block_create",
            new_callable=AsyncMock,
        ),
        patch(
            "app.routers.memory.preflight_candidate_memory_table_fill_scheme_block_update",
            new_callable=AsyncMock,
        ),
        patch(
            "app.routers.memory.preflight_candidate_memory_table_fill_scheme_block_delete",
            new_callable=AsyncMock,
        ),
        patch(
            "app.routers.memory.preflight_candidate_memory_table_fill_scheme_block_reorder",
            new_callable=AsyncMock,
        ),
        patch(
            materialize_patch,
            new=AsyncMock(return_value={"status_code": 404, "detail": expected_detail}),
        ) as mock_materialize,
        patch(service_patch, new_callable=AsyncMock) as mock_service,
    ):
        if "update_table_fill_scheme" in service_patch or "update_block" in service_patch:
            mock_service.return_value = None
        elif "delete_table_fill_scheme" in service_patch or "delete_block" in service_patch:
            mock_service.return_value = False
        elif "duplicate_table_fill_scheme" in service_patch:
            mock_service.return_value = None
        elif "reorder_blocks" in service_patch:
            mock_service.return_value = False
        else:
            mock_service.return_value = None

        resp = await request(path, **kwargs)

    assert resp.status_code == 404
    assert resp.json()["detail"] == expected_detail
    mock_materialize.assert_awaited_once_with()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("method", "path", "payload", "service_patch", "materialize_patch"),
    [
        (
            "patch",
            f"/api/v1/memory/table-fill/schemes/{uuid.uuid4()}",
            {"name": "updated"},
            "app.routers.memory.update_table_fill_scheme",
            "app.routers.memory.materialize_candidate_memory_table_fill_scheme_not_found_detail",
        ),
        (
            "patch",
            f"/api/v1/memory/table-fill/schemes/blocks/{uuid.uuid4()}",
            {"title": "Updated Block"},
            "app.routers.memory.update_block",
            "app.routers.memory.materialize_candidate_memory_table_fill_block_not_found_detail",
        ),
    ],
)
async def test_memory_table_fill_missing_resource_maps_rust_control_plane_error_when_candidate_write_enabled(
    client,
    mock_db,
    method,
    path,
    payload,
    service_patch,
    materialize_patch,
):
    request = getattr(client, method)
    kwargs = {"json": payload} if payload is not None else {}
    with (
        patch("app.routers.memory.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.memory.preflight_candidate_memory_table_fill_scheme_update",
            new_callable=AsyncMock,
        ),
        patch(
            "app.routers.memory.preflight_candidate_memory_table_fill_scheme_block_update",
            new_callable=AsyncMock,
        ),
        patch(
            materialize_patch,
            new=AsyncMock(
                side_effect=CandidateWriteClientError(
                    "transport failed",
                    status_code=502,
                    body={"error": "Rust control-plane request failed"},
                )
            ),
        ),
        patch(service_patch, new_callable=AsyncMock) as mock_service,
    ):
        mock_service.return_value = None
        resp = await request(path, **kwargs)

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust control-plane request failed"
    mock_service.assert_awaited_once()


@pytest.mark.asyncio
async def test_create_table_fill_scheme(client, mock_db):
    """POST /api/v1/memory/table-fill/schemes creates a scheme."""
    with patch("app.routers.memory.create_table_fill_scheme", new_callable=AsyncMock) as mock_create:
        scheme_id = uuid.uuid4()
        item = MagicMock()
        item.id = scheme_id
        item.user_id = USER_ID
        item.name = "My Scheme"
        item.prompt_text = "prompt"
        item.is_default = False
        item.temperature = 0.3
        item.blocks = []
        from datetime import datetime, timezone
        item.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        item.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        mock_create.return_value = item

        resp = await client.post(
            "/api/v1/memory/table-fill/schemes",
            json={"name": "My Scheme", "prompt_text": "prompt"},
        )

        assert resp.status_code == 201
        assert resp.json()["id"] == str(scheme_id)


@pytest.mark.asyncio
async def test_create_table_fill_scheme_preflights_rust_boundary_when_candidate_write_enabled(
    client,
    mock_db,
):
    with (
        patch("app.routers.memory.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.memory.preflight_candidate_memory_table_fill_scheme_create",
            new_callable=AsyncMock,
        ) as mock_preflight,
        patch("app.routers.memory.create_table_fill_scheme", new_callable=AsyncMock) as mock_create,
    ):
        scheme_id = uuid.uuid4()
        item = MagicMock()
        item.id = scheme_id
        item.user_id = USER_ID
        item.name = "My Scheme"
        item.prompt_text = "prompt"
        item.is_default = False
        item.temperature = 0.3
        item.blocks = []
        item.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        item.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        mock_create.return_value = item

        resp = await client.post(
            "/api/v1/memory/table-fill/schemes",
            json={
                "name": "My Scheme",
                "prompt_text": "prompt",
                "temperature": 0.3,
                "blocks": [{"role": "system", "title": "Main", "content": "prompt"}],
            },
        )

    assert resp.status_code == 201
    mock_preflight.assert_awaited_once_with(
        user_id=USER_ID,
        name="My Scheme",
        prompt_text="prompt",
        temperature=0.3,
        blocks=[
            {
                "role": "system",
                "title": "Main",
                "content": "prompt",
                "enabled": True,
                "order_no": 0,
            }
        ],
    )
    mock_create.assert_awaited_once()


@pytest.mark.asyncio
async def test_update_table_fill_scheme_not_found(client, mock_db):
    """PATCH /api/v1/memory/table-fill/schemes/{id} returns 404 when missing."""
    with patch("app.routers.memory.update_table_fill_scheme", new_callable=AsyncMock) as mock_update:
        mock_update.return_value = None
        resp = await client.patch(
            f"/api/v1/memory/table-fill/schemes/{uuid.uuid4()}",
            json={"name": "updated"},
        )

        assert resp.status_code == 404
        assert resp.json()["detail"] == "Scheme not found"


@pytest.mark.asyncio
async def test_update_table_fill_scheme_preflights_rust_boundary_when_candidate_write_enabled(
    client,
    mock_db,
):
    scheme_id = uuid.uuid4()
    with (
        patch("app.routers.memory.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.memory.preflight_candidate_memory_table_fill_scheme_update",
            new_callable=AsyncMock,
        ) as mock_preflight,
        patch("app.routers.memory.update_table_fill_scheme", new_callable=AsyncMock) as mock_update,
    ):
        item = MagicMock()
        item.id = scheme_id
        item.user_id = USER_ID
        item.name = "updated"
        item.prompt_text = "prompt"
        item.is_default = False
        item.temperature = 0.7
        item.blocks = []
        item.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        item.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        mock_update.return_value = item

        resp = await client.patch(
            f"/api/v1/memory/table-fill/schemes/{scheme_id}",
            json={"name": "updated", "temperature": 0.7},
        )

    assert resp.status_code == 200
    mock_preflight.assert_awaited_once_with(
        user_id=USER_ID,
        scheme_id=scheme_id,
        update_fields=["name", "temperature"],
    )
    mock_update.assert_awaited_once()


def _make_table_fill_block(block_id: uuid.UUID, scheme_id: uuid.UUID) -> MagicMock:
    block = MagicMock()
    block.id = block_id
    block.scheme_id = scheme_id
    block.role = "system"
    block.title = "Main Prompt"
    block.content = "prompt"
    block.enabled = True
    block.order_no = 0
    block.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    block.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    return block


@pytest.mark.asyncio
async def test_create_table_fill_block_preflights_rust_boundary_when_candidate_write_enabled(
    client,
    mock_db,
):
    scheme_id = uuid.uuid4()
    block_id = uuid.uuid4()
    with (
        patch("app.routers.memory.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.memory.preflight_candidate_memory_table_fill_scheme_block_create",
            new_callable=AsyncMock,
        ) as mock_preflight,
        patch("app.routers.memory.create_block", new_callable=AsyncMock) as mock_create,
    ):
        mock_create.return_value = _make_table_fill_block(block_id, scheme_id)

        resp = await client.post(
            f"/api/v1/memory/table-fill/schemes/{scheme_id}/blocks",
            json={
                "role": "system",
                "title": "Main Prompt",
                "content": "prompt",
                "enabled": True,
                "order_no": 0,
            },
        )

    assert resp.status_code == 201
    mock_preflight.assert_awaited_once_with(
        user_id=USER_ID,
        scheme_id=scheme_id,
        role="system",
        title="Main Prompt",
        content="prompt",
        enabled=True,
        order_no=0,
    )
    mock_create.assert_awaited_once()


@pytest.mark.asyncio
async def test_update_table_fill_block_preflights_rust_boundary_when_candidate_write_enabled(
    client,
    mock_db,
):
    scheme_id = uuid.uuid4()
    block_id = uuid.uuid4()
    with (
        patch("app.routers.memory.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.memory.preflight_candidate_memory_table_fill_scheme_block_update",
            new_callable=AsyncMock,
        ) as mock_preflight,
        patch("app.routers.memory.update_block", new_callable=AsyncMock) as mock_update,
    ):
        block = _make_table_fill_block(block_id, scheme_id)
        block.title = "Updated Prompt"
        block.enabled = False
        mock_update.return_value = block

        resp = await client.patch(
            f"/api/v1/memory/table-fill/schemes/blocks/{block_id}",
            json={"title": "Updated Prompt", "enabled": False},
        )

    assert resp.status_code == 200
    mock_preflight.assert_awaited_once_with(
        user_id=USER_ID,
        block_id=block_id,
        update_fields=["title", "enabled"],
        role=None,
        title="Updated Prompt",
        content=None,
        enabled=False,
        order_no=None,
    )
    mock_update.assert_awaited_once()


@pytest.mark.asyncio
async def test_delete_table_fill_block_preflights_rust_boundary_when_candidate_write_enabled(
    client,
    mock_db,
):
    block_id = uuid.uuid4()
    with (
        patch("app.routers.memory.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.memory.preflight_candidate_memory_table_fill_scheme_block_delete",
            new_callable=AsyncMock,
        ) as mock_preflight,
        patch("app.routers.memory.delete_block", new_callable=AsyncMock) as mock_delete,
    ):
        mock_delete.return_value = True

        resp = await client.delete(f"/api/v1/memory/table-fill/schemes/blocks/{block_id}")

    assert resp.status_code == 204
    mock_preflight.assert_awaited_once_with(user_id=USER_ID, block_id=block_id)
    mock_delete.assert_awaited_once()


@pytest.mark.asyncio
async def test_reorder_table_fill_blocks_preflights_rust_boundary_when_candidate_write_enabled(
    client,
    mock_db,
):
    scheme_id = uuid.uuid4()
    block_id = uuid.uuid4()
    with (
        patch("app.routers.memory.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.memory.preflight_candidate_memory_table_fill_scheme_block_reorder",
            new_callable=AsyncMock,
        ) as mock_preflight,
        patch("app.routers.memory.reorder_blocks", new_callable=AsyncMock) as mock_reorder,
    ):
        mock_reorder.return_value = True

        resp = await client.post(
            f"/api/v1/memory/table-fill/schemes/{scheme_id}/blocks/reorder",
            json={"block_ids": [str(block_id)]},
        )

    assert resp.status_code == 200
    assert resp.json() == {"ok": True}
    mock_preflight.assert_awaited_once_with(
        user_id=USER_ID,
        scheme_id=scheme_id,
        block_ids=[block_id],
    )
    mock_reorder.assert_awaited_once()


@pytest.mark.asyncio
async def test_upsert_auto_fill_config_preflights_rust_boundary_when_candidate_write_enabled(
    client,
    mock_db,
):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=MagicMock())
    mock_db.execute = AsyncMock(return_value=result)

    scheme_id = uuid.uuid4()
    table_scheme_id = uuid.uuid4()
    config_id = uuid.uuid4()
    table_configs = {
        "chat_summaries": {
            "enabled": True,
            "context_depth": 5,
            "update_frequency": 2,
        },
        "custom_notes": {
            "enabled": False,
            "context_depth": 4,
            "update_frequency": 3,
        },
    }
    with (
        patch("app.routers.memory.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.memory.preflight_candidate_memory_table_fill_auto_config_upsert",
            new_callable=AsyncMock,
        ) as mock_preflight,
        patch("app.routers.memory.upsert_auto_fill_config", new_callable=AsyncMock) as mock_upsert,
    ):
        config = MagicMock()
        config.id = config_id
        config.user_id = USER_ID
        config.character_id = CHAR_ID
        config.enabled = False
        config.scheme_id = scheme_id
        config.table_scheme_id = table_scheme_id
        config.context_depth = 7
        config.update_frequency = 2
        config.table_configs = table_configs
        config.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        config.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        mock_upsert.return_value = config

        resp = await client.put(
            f"/api/v1/memory/table-fill/auto-config/{CHAR_ID}",
            json={
                "enabled": False,
                "scheme_id": str(scheme_id),
                "table_scheme_id": str(table_scheme_id),
                "context_depth": 7,
                "update_frequency": 2,
                "table_configs": table_configs,
            },
        )

    assert resp.status_code == 200
    mock_preflight.assert_awaited_once_with(
        user_id=USER_ID,
        character_id=CHAR_ID,
        enabled=False,
        scheme_id=scheme_id,
        table_scheme_id=table_scheme_id,
        context_depth=7,
        update_frequency=2,
        table_configs=table_configs,
    )
    mock_upsert.assert_awaited_once_with(
        mock_db,
        USER_ID,
        CHAR_ID,
        enabled=False,
        scheme_id=scheme_id,
        table_scheme_id=table_scheme_id,
        context_depth=7,
        update_frequency=2,
        table_configs=table_configs,
    )


@pytest.mark.asyncio
async def test_upsert_auto_fill_config_maps_candidate_scheme_not_found_before_service(
    client,
    mock_db,
):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=MagicMock())
    mock_db.execute = AsyncMock(return_value=result)

    with (
        patch("app.routers.memory.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.memory.preflight_candidate_memory_table_fill_auto_config_upsert",
            new=AsyncMock(
                side_effect=CandidateWriteClientError(
                    "Scheme not found",
                    status_code=404,
                    body={"error": "Scheme not found"},
                )
            ),
        ),
        patch(
            "app.routers.memory.upsert_auto_fill_config",
            new_callable=AsyncMock,
        ) as mock_upsert,
    ):
        resp = await client.put(
            f"/api/v1/memory/table-fill/auto-config/{CHAR_ID}",
            json={"scheme_id": str(uuid.uuid4())},
        )

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Scheme not found"
    mock_upsert.assert_not_awaited()


@pytest.mark.asyncio
async def test_upsert_auto_fill_config_maps_authoritative_scheme_not_found(
    client,
    mock_db,
):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=MagicMock())
    mock_db.execute = AsyncMock(return_value=result)

    with (
        patch("app.routers.memory.rust_candidate_write_enabled", return_value=False),
        patch(
            "app.routers.memory.upsert_auto_fill_config",
            new=AsyncMock(side_effect=NotFoundError("Scheme not found")),
        ) as mock_upsert,
    ):
        resp = await client.put(
            f"/api/v1/memory/table-fill/auto-config/{CHAR_ID}",
            json={"scheme_id": str(uuid.uuid4())},
        )

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Scheme not found"
    mock_upsert.assert_awaited_once()


@pytest.mark.asyncio
async def test_upsert_auto_fill_config_does_not_preflight_when_character_guard_fails(
    client,
    mock_db,
):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    with (
        patch("app.routers.memory.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.memory.materialize_candidate_character_not_found_detail",
            new=AsyncMock(return_value={"status_code": 404, "detail": "Ai Character not found"}),
        ),
        patch(
            "app.routers.memory.preflight_candidate_memory_table_fill_auto_config_upsert",
            new_callable=AsyncMock,
        ) as mock_preflight,
        patch("app.routers.memory.upsert_auto_fill_config", new_callable=AsyncMock) as mock_upsert,
    ):
        resp = await client.put(
            f"/api/v1/memory/table-fill/auto-config/{CHAR_ID}",
            json={"enabled": True, "context_depth": 3, "update_frequency": 1},
        )

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Ai Character not found"
    mock_preflight.assert_not_awaited()
    mock_upsert.assert_not_awaited()


@pytest.mark.asyncio
async def test_update_table_fill_scheme_default_forbidden(client, mock_db):
    """PATCH /api/v1/memory/table-fill/schemes/{id} returns 403 for default scheme."""
    with patch("app.routers.memory.update_table_fill_scheme", new_callable=AsyncMock) as mock_update:
        mock_update.side_effect = ValueError("Cannot modify default scheme")

        resp = await client.patch(
            f"/api/v1/memory/table-fill/schemes/{uuid.uuid4()}",
            json={"name": "updated"},
        )

        assert resp.status_code == 403
        assert resp.json()["detail"] == "Cannot modify default scheme"


@pytest.mark.asyncio
async def test_delete_table_fill_scheme_not_found(client, mock_db):
    """DELETE /api/v1/memory/table-fill/schemes/{id} returns 404 when missing."""
    with patch("app.routers.memory.delete_table_fill_scheme", new_callable=AsyncMock) as mock_delete:
        mock_delete.return_value = False
        resp = await client.delete(f"/api/v1/memory/table-fill/schemes/{uuid.uuid4()}")

        assert resp.status_code == 404
        assert resp.json()["detail"] == "Scheme not found"


@pytest.mark.asyncio
async def test_delete_table_fill_scheme_default_forbidden(client, mock_db):
    """DELETE /api/v1/memory/table-fill/schemes/{id} returns 403 for default scheme."""
    with patch("app.routers.memory.delete_table_fill_scheme", new_callable=AsyncMock) as mock_delete:
        mock_delete.side_effect = ValueError("Cannot delete default scheme")

        resp = await client.delete(f"/api/v1/memory/table-fill/schemes/{uuid.uuid4()}")

        assert resp.status_code == 403
        assert resp.json()["detail"] == "Cannot delete default scheme"
