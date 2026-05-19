import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.schemas.character import MEMORY_RECALL_CONFIG_DEFAULTS
from app.services.rust_candidate_write import CandidateWriteClientError
from tests.conftest import USER_ID, CHAR_ID, make_character

LEGACY_MEMORY_RECALL_CONFIG = {
    "vector_top_k": 6,
    "structured_top_k": 11,
    "summary_skip_turns": 8,
    "summary_load_turns": 14,
}

SPARSE_MEMORY_RECALL_CONFIG = {
    "chat_recall_k": 7,
    "recent_summary_load_turns": 14,
}

NORMALIZED_LEGACY_MEMORY_RECALL_CONFIG = {
    **MEMORY_RECALL_CONFIG_DEFAULTS,
    "characters_recall_k": 11,
    "events_recall_k": 11,
    "tasks_recall_k": 11,
    "chat_recall_k": 6,
    "recent_summary_skip_turns": 8,
    "recent_summary_load_turns": 14,
}

NORMALIZED_SPARSE_MEMORY_RECALL_CONFIG = {
    **MEMORY_RECALL_CONFIG_DEFAULTS,
    "chat_recall_k": 7,
    "recent_summary_load_turns": 14,
}

DEFAULT_MEMORY_TOGGLE_STATE = {
    "memory_recall_enabled": True,
    "memory_write_enabled": True,
    "memory_recall_visible_in_chat": True,
    "memory_write_visible_in_chat": True,
}

MIXED_MEMORY_TOGGLE_STATE = {
    "memory_recall_enabled": False,
    "memory_write_enabled": True,
    "memory_recall_visible_in_chat": False,
    "memory_write_visible_in_chat": True,
}


def _toggle_subset(character) -> dict:
    return {
        key: getattr(character, key)
        for key in DEFAULT_MEMORY_TOGGLE_STATE
    }


def _toggle_subset_from_response(payload: dict) -> dict:
    return {
        key: payload[key]
        for key in DEFAULT_MEMORY_TOGGLE_STATE
    }


def _character_not_found_payload() -> dict:
    return {
        "status_code": 404,
        "detail": "Ai Character not found",
    }


@pytest.mark.asyncio
async def test_create_character(client, mock_db):
    """POST /api/v1/characters creates a character with auto-assigned default schemes."""
    chat_sid = uuid.uuid4()
    diary_sid = uuid.uuid4()
    moment_sid = uuid.uuid4()

    async def _fill(db, uid, data):
        data["chat_scheme_id"] = chat_sid
        data["diary_scheme_id"] = diary_sid
        data["moment_scheme_id"] = moment_sid

    def _refresh_side_effect(obj):
        obj.id = CHAR_ID
        from datetime import datetime, timezone
        obj.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        obj.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        obj.is_default = False
        obj.memory_recall_enabled = True
        obj.memory_write_enabled = True
        obj.memory_recall_visible_in_chat = True
        obj.memory_write_visible_in_chat = True
        obj.embedding_model = None
        obj.embedding_dim = 4096
        obj.diary_auto_rule = {"time": "23:00"}
        obj.moment_auto_rule = {
            "mode": "fixed_time",
            "daily_max_posts": 1,
            "fixed_time": {"time": "20:00"},
            "probability": {"interval_minutes": 60, "probability": 0.3},
            "random_window": {
                "start_time": "09:00",
                "end_time": "22:00",
                "posts_per_day": 1,
            },
        }
        obj.festivals_enabled = True
        obj.memory_recall_config = {**MEMORY_RECALL_CONFIG_DEFAULTS}

    mock_db.refresh = AsyncMock(side_effect=_refresh_side_effect)

    mock_fill_scheme = MagicMock(id=uuid.uuid4())
    mock_table_scheme = MagicMock(id=uuid.uuid4())

    with (
        patch("app.routers.characters.ensure_default_prompt_templates", new_callable=AsyncMock),
        patch("app.routers.characters.ensure_default_prompt_schemes", new_callable=AsyncMock),
        patch("app.routers.characters.fill_default_scheme_ids", side_effect=_fill),
        patch("app.routers.characters.validate_template_bindings", new_callable=AsyncMock),
        patch("app.routers.characters.validate_scheme_bindings", new_callable=AsyncMock),
        patch("app.routers.characters.ensure_default_fill_scheme", new_callable=AsyncMock, return_value=mock_fill_scheme),
        patch("app.routers.characters.ensure_default_scheme", new_callable=AsyncMock, return_value=mock_table_scheme),
        patch("app.routers.characters.upsert_auto_fill_config", new_callable=AsyncMock) as mock_upsert,
    ):
        resp = await client.post("/api/v1/characters", json={
            "name": "Alice",
        })

    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "Alice"
    assert "id" in data
    # Verify default scheme IDs were auto-assigned
    assert data["chat_scheme_id"] == str(chat_sid)
    assert data["diary_scheme_id"] == str(diary_sid)
    assert data["moment_scheme_id"] == str(moment_sid)
    assert data["diary_auto_rule"]["time"] == "23:00"
    assert data["moment_auto_rule"]["mode"] == "fixed_time"
    assert data["memory_recall_config"] == MEMORY_RECALL_CONFIG_DEFAULTS
    # Verify AutoFillConfig was created with default schemes
    mock_upsert.assert_awaited_once()
    call_kwargs = mock_upsert.call_args.kwargs
    assert call_kwargs["enabled"] is True
    assert call_kwargs["scheme_id"] == mock_fill_scheme.id
    assert call_kwargs["table_scheme_id"] == mock_table_scheme.id


@pytest.mark.asyncio
async def test_list_characters(client, mock_db):
    """GET /api/v1/characters returns a list of characters."""
    chars = [make_character(name="Char1"), make_character(name="Char2", id=uuid.uuid4())]
    result = MagicMock()
    result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=chars)))
    mock_db.execute = MagicMock(return_value=result)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.get("/api/v1/characters")

    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 2
    assert data[0]["name"] == "Char1"


@pytest.mark.asyncio
async def test_get_character(client, mock_db):
    """GET /api/v1/characters/{id} returns a single character."""
    char = make_character()
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=char)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.get(f"/api/v1/characters/{CHAR_ID}")

    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "Test Character"


@pytest.mark.asyncio
async def test_get_character_with_legacy_memory_recall_config_returns_normalized_response(client, mock_db):
    """GET /api/v1/characters/{id} expands legacy memory_recall_config shapes in the response."""
    char = make_character(memory_recall_config=LEGACY_MEMORY_RECALL_CONFIG)
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=char)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.get(f"/api/v1/characters/{CHAR_ID}")

    assert resp.status_code == 200
    assert resp.json()["memory_recall_config"] == NORMALIZED_LEGACY_MEMORY_RECALL_CONFIG


@pytest.mark.asyncio
async def test_update_character_with_null_memory_recall_config_resets_defaults(client, mock_db):
    """PATCH /api/v1/characters/{id} resets memory_recall_config defaults on null."""
    char = make_character(memory_recall_config=SPARSE_MEMORY_RECALL_CONFIG)
    char_result = MagicMock()
    char_result.scalar_one_or_none = MagicMock(return_value=char)
    mock_db.execute = AsyncMock(return_value=char_result)

    resp = await client.patch(
        f"/api/v1/characters/{CHAR_ID}",
        json={"memory_recall_config": None},
    )

    assert resp.status_code == 200
    assert char.memory_recall_config == MEMORY_RECALL_CONFIG_DEFAULTS
    assert resp.json()["memory_recall_config"] == MEMORY_RECALL_CONFIG_DEFAULTS


@pytest.mark.asyncio
async def test_update_character_with_partial_memory_recall_config_returns_expanded_response(client, mock_db):
    """PATCH /api/v1/characters/{id} stores sparse updates but returns expanded defaults."""
    char = make_character(memory_recall_config=LEGACY_MEMORY_RECALL_CONFIG)
    char_result = MagicMock()
    char_result.scalar_one_or_none = MagicMock(return_value=char)
    mock_db.execute = AsyncMock(return_value=char_result)

    resp = await client.patch(
        f"/api/v1/characters/{CHAR_ID}",
        json={
            "memory_recall_config": SPARSE_MEMORY_RECALL_CONFIG
        },
    )

    assert resp.status_code == 200
    assert char.memory_recall_config == SPARSE_MEMORY_RECALL_CONFIG
    assert resp.json()["memory_recall_config"] == NORMALIZED_SPARSE_MEMORY_RECALL_CONFIG


@pytest.mark.asyncio
async def test_get_character_not_found(client, mock_db):
    """GET /api/v1/characters/{id} returns 404 when not found."""
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    fake_id = uuid.uuid4()
    resp = await client.get(f"/api/v1/characters/{fake_id}")

    assert resp.status_code == 404
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_get_character_not_found_materializes_rust_helper_when_candidate_write_enabled(
    client,
    mock_db,
):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    fake_id = uuid.uuid4()
    with (
        patch("app.routers.characters.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.characters.materialize_candidate_character_not_found_detail",
            new_callable=AsyncMock,
            return_value=_character_not_found_payload(),
        ) as mock_materialize,
    ):
        resp = await client.get(f"/api/v1/characters/{fake_id}")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Ai Character not found"
    mock_materialize.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_get_character_not_found_maps_rust_control_plane_error_when_candidate_write_enabled(
    client,
    mock_db,
):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    fake_id = uuid.uuid4()
    with (
        patch("app.routers.characters.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.characters.materialize_candidate_character_not_found_detail",
            new_callable=AsyncMock,
            side_effect=CandidateWriteClientError(
                "boom",
                status_code=502,
                body={"error": "Rust control-plane request failed"},
            ),
        ),
    ):
        resp = await client.get(f"/api/v1/characters/{fake_id}")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust control-plane request failed"


@pytest.mark.asyncio
async def test_delete_character(client, mock_db):
    """DELETE /api/v1/characters/{id} returns 204."""
    char = make_character()
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=char)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.delete(f"/api/v1/characters/{CHAR_ID}")

    assert resp.status_code == 204




@pytest.mark.asyncio
async def test_delete_character_uses_rust_preflight_when_candidate_write_enabled(client, mock_db):
    char = make_character()
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=char)
    mock_db.execute = AsyncMock(return_value=result)

    with (
        patch("app.routers.characters.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.characters.preflight_candidate_character_delete",
            new_callable=AsyncMock,
            return_value={
                "user_id": str(USER_ID),
                "character_id": str(CHAR_ID),
                "owned_character_exists": True,
                "delete_allowed": True,
                "non_mutating": True,
            },
        ) as mock_preflight,
    ):
        resp = await client.delete(f"/api/v1/characters/{CHAR_ID}")

    assert resp.status_code == 204
    mock_preflight.assert_awaited_once_with(
        user_id=USER_ID,
        character_id=CHAR_ID,
    )
    mock_db.delete.assert_awaited_once_with(char)
    mock_db.commit.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_delete_character_maps_rust_preflight_error_when_candidate_write_enabled(client, mock_db):
    char = make_character()
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=char)
    mock_db.execute = AsyncMock(return_value=result)

    with (
        patch("app.routers.characters.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.characters.preflight_candidate_character_delete",
            new_callable=AsyncMock,
            side_effect=CandidateWriteClientError(
                "preflight failed",
                status_code=502,
                body={"error": "Rust control-plane request failed"},
            ),
        ) as mock_preflight,
    ):
        resp = await client.delete(f"/api/v1/characters/{CHAR_ID}")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust control-plane request failed"
    mock_preflight.assert_awaited_once_with(
        user_id=USER_ID,
        character_id=CHAR_ID,
    )
    mock_db.delete.assert_not_awaited()
    mock_db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_delete_character_not_found_materializes_rust_helper_when_candidate_write_enabled(
    client,
    mock_db,
):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    fake_id = uuid.uuid4()
    with (
        patch("app.routers.characters.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.characters.materialize_candidate_character_not_found_detail",
            new_callable=AsyncMock,
            return_value=_character_not_found_payload(),
        ) as mock_materialize,
    ):
        resp = await client.delete(f"/api/v1/characters/{fake_id}")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Ai Character not found"
    mock_materialize.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_update_memory_toggles(client, mock_db):
    """PATCH /api/v1/characters/{id}/memory-toggles updates toggles."""
    char = make_character(memory_recall_enabled=True, memory_write_enabled=True)
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=char)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.patch(
        f"/api/v1/characters/{CHAR_ID}/memory-toggles",
        json={"memory_recall_enabled": False},
    )

    assert resp.status_code == 200
    assert char.memory_recall_enabled is False
    assert _toggle_subset(char) == {
        **DEFAULT_MEMORY_TOGGLE_STATE,
        "memory_recall_enabled": False,
    }
    assert _toggle_subset_from_response(resp.json()) == {
        **DEFAULT_MEMORY_TOGGLE_STATE,
        "memory_recall_enabled": False,
    }


@pytest.mark.asyncio
async def test_update_memory_toggles_not_found_materializes_rust_helper_when_candidate_write_enabled(
    client,
    mock_db,
):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    with (
        patch("app.routers.characters.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.characters.materialize_candidate_character_not_found_detail",
            new_callable=AsyncMock,
            return_value=_character_not_found_payload(),
        ) as mock_materialize,
        patch(
            "app.routers.characters.apply_candidate_character_memory_toggle_patch",
            new_callable=AsyncMock,
        ) as mock_toggle,
    ):
        resp = await client.patch(
            f"/api/v1/characters/{CHAR_ID}/memory-toggles",
            json={"memory_recall_enabled": False},
        )

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Ai Character not found"
    mock_materialize.assert_awaited_once_with()
    mock_toggle.assert_not_awaited()


@pytest.mark.asyncio
async def test_update_memory_toggles_with_chat_visibility(client, mock_db):
    """PATCH /api/v1/characters/{id}/memory-toggles updates chat visibility toggles."""
    char = make_character(
        memory_recall_visible_in_chat=True,
        memory_write_visible_in_chat=True,
    )
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=char)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.patch(
        f"/api/v1/characters/{CHAR_ID}/memory-toggles",
        json={
            "memory_recall_visible_in_chat": False,
            "memory_write_visible_in_chat": False,
        },
    )

    assert resp.status_code == 200
    assert char.memory_recall_visible_in_chat is False
    assert char.memory_write_visible_in_chat is False
    assert _toggle_subset(char) == {
        **DEFAULT_MEMORY_TOGGLE_STATE,
        "memory_recall_visible_in_chat": False,
        "memory_write_visible_in_chat": False,
    }
    assert _toggle_subset_from_response(resp.json()) == {
        **DEFAULT_MEMORY_TOGGLE_STATE,
        "memory_recall_visible_in_chat": False,
        "memory_write_visible_in_chat": False,
    }


@pytest.mark.asyncio
async def test_update_memory_toggles_with_empty_body_keeps_existing_state(client, mock_db):
    """PATCH /api/v1/characters/{id}/memory-toggles treats omitted fields as no-op."""
    char = make_character(**MIXED_MEMORY_TOGGLE_STATE)
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=char)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.patch(
        f"/api/v1/characters/{CHAR_ID}/memory-toggles",
        json={},
    )

    assert resp.status_code == 200
    assert _toggle_subset(char) == MIXED_MEMORY_TOGGLE_STATE
    assert _toggle_subset_from_response(resp.json()) == MIXED_MEMORY_TOGGLE_STATE


@pytest.mark.asyncio
async def test_update_memory_toggles_with_null_fields_keeps_existing_state(client, mock_db):
    """PATCH /api/v1/characters/{id}/memory-toggles treats null fields as no-op."""
    char = make_character(**MIXED_MEMORY_TOGGLE_STATE)
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=char)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.patch(
        f"/api/v1/characters/{CHAR_ID}/memory-toggles",
        json={
            "memory_recall_enabled": None,
            "memory_write_visible_in_chat": None,
        },
    )

    assert resp.status_code == 200
    assert _toggle_subset(char) == MIXED_MEMORY_TOGGLE_STATE
    assert _toggle_subset_from_response(resp.json()) == MIXED_MEMORY_TOGGLE_STATE


@pytest.mark.asyncio
async def test_update_character_not_found_materializes_rust_helper_when_candidate_write_enabled(
    client,
    mock_db,
):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    fake_id = uuid.uuid4()
    with (
        patch("app.routers.characters.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.characters.materialize_candidate_character_not_found_detail",
            new_callable=AsyncMock,
            return_value=_character_not_found_payload(),
        ) as mock_materialize,
    ):
        resp = await client.patch(
            f"/api/v1/characters/{fake_id}",
            json={"name": "Updated Name"},
        )

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Ai Character not found"
    mock_materialize.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_update_character_not_found_maps_rust_control_plane_error_when_candidate_write_enabled(
    client,
    mock_db,
):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    fake_id = uuid.uuid4()
    with (
        patch("app.routers.characters.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.characters.materialize_candidate_character_not_found_detail",
            new_callable=AsyncMock,
            side_effect=CandidateWriteClientError(
                "boom",
                status_code=502,
                body={"error": "Rust control-plane request failed"},
            ),
        ),
    ):
        resp = await client.patch(
            f"/api/v1/characters/{fake_id}",
            json={"name": "Updated Name"},
        )

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust control-plane request failed"


@pytest.mark.asyncio
async def test_update_character_with_scheme_binding(client, mock_db):
    """PATCH /api/v1/characters/{id} accepts prompt scheme bindings."""
    char = make_character()

    class _Scheme:
        scope = "chat"
        user_id = USER_ID
        id = uuid.uuid4()

    char_result = MagicMock()
    char_result.scalar_one_or_none = MagicMock(return_value=char)

    scheme_result = MagicMock()
    scheme_result.scalar_one_or_none = MagicMock(return_value=_Scheme())

    mock_db.execute = AsyncMock(side_effect=[char_result, scheme_result])

    resp = await client.patch(
        f"/api/v1/characters/{CHAR_ID}",
        json={"chat_scheme_id": str(_Scheme.id)},
    )

    assert resp.status_code == 200
    assert str(char.chat_scheme_id) == str(_Scheme.id)


@pytest.mark.asyncio
async def test_update_character_with_moment_auto_rule(client, mock_db):
    """PATCH /api/v1/characters/{id} accepts moment_auto_rule updates."""
    char = make_character()
    char_result = MagicMock()
    char_result.scalar_one_or_none = MagicMock(return_value=char)
    mock_db.execute = AsyncMock(return_value=char_result)

    resp = await client.patch(
        f"/api/v1/characters/{CHAR_ID}",
        json={
            "moment_auto_rule": {
                "mode": "probability",
                "daily_max_posts": 3,
                "fixed_time": {"time": "20:00"},
                "probability": {"interval_minutes": 30, "probability": 0.4},
                "random_window": {
                    "start_time": "09:00",
                    "end_time": "22:00",
                    "posts_per_day": 2,
                },
            }
        },
    )

    assert resp.status_code == 200
    assert char.moment_auto_rule["mode"] == "probability"
    assert char.moment_auto_rule["daily_max_posts"] == 3


@pytest.mark.asyncio
async def test_get_character_uses_rust_memory_recall_response_payload_when_candidate_write_enabled(client, mock_db):
    char = make_character(memory_recall_config=SPARSE_MEMORY_RECALL_CONFIG)
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=char)
    mock_db.execute = AsyncMock(return_value=result)

    with (
        patch("app.routers.characters.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.characters.build_candidate_character_memory_recall_response_payload",
            new_callable=AsyncMock,
            return_value=NORMALIZED_SPARSE_MEMORY_RECALL_CONFIG,
        ) as mock_bridge,
    ):
        resp = await client.get(f"/api/v1/characters/{CHAR_ID}")

    assert resp.status_code == 200
    assert resp.json()["memory_recall_config"] == NORMALIZED_SPARSE_MEMORY_RECALL_CONFIG
    mock_bridge.assert_awaited_once_with(
        stored_memory_recall_config=SPARSE_MEMORY_RECALL_CONFIG,
    )


@pytest.mark.asyncio
async def test_update_character_uses_rust_memory_recall_update_and_response_payload_when_candidate_write_enabled(client, mock_db):
    char = make_character(memory_recall_config=LEGACY_MEMORY_RECALL_CONFIG)
    char_result = MagicMock()
    char_result.scalar_one_or_none = MagicMock(return_value=char)
    mock_db.execute = AsyncMock(return_value=char_result)

    with (
        patch("app.routers.characters.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.characters.build_candidate_character_memory_recall_update_payload",
            new_callable=AsyncMock,
            return_value=SPARSE_MEMORY_RECALL_CONFIG,
        ) as mock_update_bridge,
        patch(
            "app.routers.characters.build_candidate_character_write_update_defaults_payload",
            new_callable=AsyncMock,
            return_value={},
        ) as mock_write_defaults_bridge,
        patch(
            "app.routers.characters.build_candidate_character_memory_recall_response_payload",
            new_callable=AsyncMock,
            return_value=NORMALIZED_SPARSE_MEMORY_RECALL_CONFIG,
        ) as mock_response_bridge,
        patch(
            "app.routers.characters.preflight_candidate_character_update",
            new_callable=AsyncMock,
            return_value={
                "user_id": str(USER_ID),
                "character_id": str(CHAR_ID),
                "owned_character_exists": True,
                "update_allowed": True,
                "non_mutating": True,
                "update_fields": ["memory_recall_config"],
            },
        ) as mock_preflight,
    ):
        resp = await client.patch(
            f"/api/v1/characters/{CHAR_ID}",
            json={"memory_recall_config": SPARSE_MEMORY_RECALL_CONFIG},
        )

    assert resp.status_code == 200
    assert char.memory_recall_config == SPARSE_MEMORY_RECALL_CONFIG
    assert resp.json()["memory_recall_config"] == NORMALIZED_SPARSE_MEMORY_RECALL_CONFIG
    mock_update_bridge.assert_awaited_once_with(
        request_payload={"memory_recall_config": SPARSE_MEMORY_RECALL_CONFIG},
    )
    mock_write_defaults_bridge.assert_awaited_once_with(
        request_payload={"memory_recall_config": SPARSE_MEMORY_RECALL_CONFIG},
    )
    mock_response_bridge.assert_awaited_once_with(
        stored_memory_recall_config=SPARSE_MEMORY_RECALL_CONFIG,
    )
    mock_preflight.assert_awaited_once_with(
        user_id=USER_ID,
        character_id=CHAR_ID,
        update_fields=["memory_recall_config"],
    )


@pytest.mark.asyncio
async def test_update_character_maps_rust_preflight_error_when_candidate_write_enabled(client, mock_db):
    char = make_character(memory_recall_config=LEGACY_MEMORY_RECALL_CONFIG)
    char_result = MagicMock()
    char_result.scalar_one_or_none = MagicMock(return_value=char)
    mock_db.execute = AsyncMock(return_value=char_result)

    with (
        patch("app.routers.characters.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.characters.build_candidate_character_memory_recall_update_payload",
            new_callable=AsyncMock,
            return_value=None,
        ),
        patch(
            "app.routers.characters.build_candidate_character_write_update_defaults_payload",
            new_callable=AsyncMock,
            return_value={},
        ),
        patch(
            "app.routers.characters.preflight_candidate_character_update",
            new_callable=AsyncMock,
            side_effect=CandidateWriteClientError(
                "preflight failed",
                status_code=422,
                body={"error": "Invalid character update field"},
            ),
        ) as mock_preflight,
    ):
        resp = await client.patch(
            f"/api/v1/characters/{CHAR_ID}",
            json={"name": "Rusty"},
        )

    assert resp.status_code == 422
    assert resp.json()["detail"] == "Invalid character update field"
    mock_preflight.assert_awaited_once_with(
        user_id=USER_ID,
        character_id=CHAR_ID,
        update_fields=["name"],
    )
    assert char.name != "Rusty"
    mock_db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_create_character_maps_rust_default_scaffolding_error(client, mock_db):
    from app.services.rust_candidate_write import CandidateWriteClientError

    with (
        patch("app.routers.characters.ensure_default_prompt_templates", new_callable=AsyncMock, side_effect=CandidateWriteClientError(
            "transport failed",
            status_code=502,
            body={"error": "Rust control-plane request failed"},
        )),
        patch("app.routers.characters.ensure_default_prompt_schemes", new_callable=AsyncMock),
    ):
        resp = await client.post(
            "/api/v1/characters",
            json={"name": "Alice"},
        )

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust control-plane request failed"


@pytest.mark.asyncio
async def test_create_character_uses_rust_memory_recall_create_payload_when_candidate_write_enabled(client, mock_db):
    chat_sid = uuid.uuid4()
    diary_sid = uuid.uuid4()
    moment_sid = uuid.uuid4()

    async def _fill(db, uid, data):
        data["chat_scheme_id"] = chat_sid
        data["diary_scheme_id"] = diary_sid
        data["moment_scheme_id"] = moment_sid

    def _refresh_side_effect(obj):
        obj.id = CHAR_ID
        from datetime import datetime, timezone
        obj.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        obj.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        obj.is_default = False
        obj.memory_recall_enabled = True
        obj.memory_write_enabled = True
        obj.memory_recall_visible_in_chat = True
        obj.memory_write_visible_in_chat = True
        obj.embedding_model = None
        obj.embedding_dim = 4096
        obj.diary_auto_rule = {"time": "23:00"}
        obj.moment_auto_rule = {
            "mode": "fixed_time",
            "daily_max_posts": 1,
            "fixed_time": {"time": "20:00"},
            "probability": {"interval_minutes": 60, "probability": 0.3},
            "random_window": {
                "start_time": "09:00",
                "end_time": "22:00",
                "posts_per_day": 1,
            },
        }
        obj.festivals_enabled = True

    mock_db.refresh = AsyncMock(side_effect=_refresh_side_effect)
    mock_fill_scheme = MagicMock(id=uuid.uuid4())
    mock_table_scheme = MagicMock(id=uuid.uuid4())

    with (
        patch("app.routers.characters.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.characters.build_candidate_character_memory_recall_create_payload",
            new_callable=AsyncMock,
            return_value=NORMALIZED_SPARSE_MEMORY_RECALL_CONFIG,
        ) as mock_create_bridge,
        patch(
            "app.routers.characters.build_candidate_character_write_create_defaults_payload",
            new_callable=AsyncMock,
            return_value={
                "diary_auto_rule": {"time": "23:00"},
                "moment_auto_rule": {
                    "mode": "fixed_time",
                    "daily_max_posts": 1,
                    "fixed_time": {"time": "20:00"},
                    "probability": {"interval_minutes": 60, "probability": 0.3},
                    "random_window": {
                        "start_time": "09:00",
                        "end_time": "22:00",
                        "posts_per_day": 1,
                    },
                },
            },
        ) as mock_write_defaults_bridge,
        patch(
            "app.routers.characters.preflight_candidate_character_create",
            new_callable=AsyncMock,
            return_value={
                "user_id": str(USER_ID),
                "create_allowed": True,
                "non_mutating": True,
                "create_fields": [
                    "name",
                    "memory_recall_config",
                    "diary_auto_rule",
                    "moment_auto_rule",
                ],
            },
        ) as mock_preflight,
        patch("app.routers.characters.ensure_default_prompt_templates", new_callable=AsyncMock),
        patch("app.routers.characters.ensure_default_prompt_schemes", new_callable=AsyncMock),
        patch("app.routers.characters.fill_default_scheme_ids", side_effect=_fill),
        patch("app.routers.characters.validate_template_bindings", new_callable=AsyncMock),
        patch("app.routers.characters.validate_scheme_bindings", new_callable=AsyncMock),
        patch("app.routers.characters.ensure_default_fill_scheme", new_callable=AsyncMock, return_value=mock_fill_scheme),
        patch("app.routers.characters.ensure_default_scheme", new_callable=AsyncMock, return_value=mock_table_scheme),
        patch("app.routers.characters.upsert_auto_fill_config", new_callable=AsyncMock),
    ):
        resp = await client.post(
            "/api/v1/characters",
            json={
                "name": "Rust Character",
                "memory_recall_config": SPARSE_MEMORY_RECALL_CONFIG,
            },
        )

    assert resp.status_code == 201
    assert resp.json()["memory_recall_config"] == NORMALIZED_SPARSE_MEMORY_RECALL_CONFIG
    mock_write_defaults_bridge.assert_awaited_once()
    mock_create_bridge.assert_awaited_once_with(
        memory_recall_config=NORMALIZED_SPARSE_MEMORY_RECALL_CONFIG,
    )
    mock_preflight.assert_awaited_once_with(
        user_id=USER_ID,
        create_fields=[
            "name",
            "avatar_url",
            "embedding_model",
            "embedding_dim",
            "prompt_template_id",
            "diary_template_id",
            "moment_template_id",
            "chat_scheme_id",
            "diary_scheme_id",
            "moment_scheme_id",
            "diary_enabled",
            "diary_auto_rule",
            "moment_enabled",
            "moment_auto_rule",
            "festivals_enabled",
            "memory_recall_config",
        ],
    )


@pytest.mark.asyncio
async def test_create_character_maps_rust_preflight_error_when_candidate_write_enabled(client, mock_db):
    with (
        patch("app.routers.characters.rust_candidate_write_enabled", return_value=True),
        patch("app.routers.characters.ensure_default_prompt_templates", new_callable=AsyncMock),
        patch("app.routers.characters.ensure_default_prompt_schemes", new_callable=AsyncMock),
        patch(
            "app.routers.characters.build_candidate_character_memory_recall_create_payload",
            new_callable=AsyncMock,
            return_value=NORMALIZED_SPARSE_MEMORY_RECALL_CONFIG,
        ),
        patch(
            "app.routers.characters.build_candidate_character_write_create_defaults_payload",
            new_callable=AsyncMock,
            return_value={},
        ),
        patch(
            "app.routers.characters.preflight_candidate_character_create",
            new_callable=AsyncMock,
            side_effect=CandidateWriteClientError(
                "preflight failed",
                status_code=422,
                body={"error": "Invalid character create field"},
            ),
        ) as mock_preflight,
    ):
        resp = await client.post(
            "/api/v1/characters",
            json={"name": "Rust Character"},
        )

    assert resp.status_code == 422
    assert resp.json()["detail"] == "Invalid character create field"
    mock_preflight.assert_awaited_once()
    mock_db.add.assert_not_called()
    mock_db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_update_memory_toggles_uses_rust_toggle_bridge_when_candidate_write_enabled(client, mock_db):
    char = make_character(**MIXED_MEMORY_TOGGLE_STATE)
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=char)
    mock_db.execute = AsyncMock(return_value=result)

    rust_state = {
        **MIXED_MEMORY_TOGGLE_STATE,
        "memory_recall_enabled": True,
        "memory_write_visible_in_chat": False,
    }

    with (
        patch("app.routers.characters.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.characters.apply_candidate_character_memory_toggle_patch",
            new_callable=AsyncMock,
            return_value=rust_state,
        ) as mock_toggle_bridge,
    ):
        resp = await client.patch(
            f"/api/v1/characters/{CHAR_ID}/memory-toggles",
            json={
                "memory_recall_enabled": True,
                "memory_write_visible_in_chat": False,
            },
        )

    assert resp.status_code == 200
    assert _toggle_subset(char) == rust_state
    assert _toggle_subset_from_response(resp.json()) == rust_state
    mock_toggle_bridge.assert_awaited_once_with(
        current_state=MIXED_MEMORY_TOGGLE_STATE,
        patch={
            "memory_recall_enabled": True,
            "memory_write_visible_in_chat": False,
        },
    )
