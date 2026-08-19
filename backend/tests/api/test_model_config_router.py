"""Tests for the model config router (settings/models)."""

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

import pytest

from app.exceptions import NotFoundError
from app.constants import AssignmentMode
from app.schemas.provider import ModelProfileResponse
from app.services.rust_candidate_write import CandidateWriteClientError


PROFILE_ID = uuid.UUID("00000000-0000-0000-0000-000000000040")
PRESET_ID = uuid.UUID("00000000-0000-0000-0000-000000000041")


def _make_response(**overrides) -> ModelProfileResponse:
    defaults = dict(
        id=PROFILE_ID,
        task_type="main_chat",
        assignment_mode=AssignmentMode.CUSTOM,
        provider="openai",
        model="gpt-4o-mini",
        effective_preset_id=PRESET_ID,
        effective_preset_name="Chat Default",
        admin_preset_id=PRESET_ID,
        admin_preset_name="Chat Default",
        is_admin_default_configured=True,
        created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        updated_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        warning=None,
    )
    defaults.update(overrides)
    return ModelProfileResponse(**defaults)


@pytest.mark.asyncio
async def test_list_model_profiles(client):
    responses = [
        _make_response(task_type="main_chat"),
        _make_response(
            id=None,
            task_type="diary",
            assignment_mode=AssignmentMode.FOLLOW_ADMIN,
            provider="openai",
            model="gpt-4o-mini",
            effective_preset_id=PRESET_ID,
            effective_preset_name="Table Fill Default",
            admin_preset_id=PRESET_ID,
            admin_preset_name="Table Fill Default",
            created_at=None,
            updated_at=None,
        ),
    ]

    with patch(
        "app.routers.model_config.list_effective_model_profiles",
        new=AsyncMock(return_value=responses),
    ):
        resp = await client.get("/api/v1/settings/models")

    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 2
    assert data[0]["task_type"] == "main_chat"
    assert data[1]["assignment_mode"] == "follow_admin"


@pytest.mark.asyncio
async def test_get_model_profile_returns_follow_admin_state(client):
    response = _make_response(
        id=None,
        task_type="main_chat",
        assignment_mode=AssignmentMode.FOLLOW_ADMIN,
        provider="openai",
        model="gpt-4o-mini",
        effective_preset_id=PRESET_ID,
        effective_preset_name="Chat Default",
        admin_preset_id=PRESET_ID,
        admin_preset_name="Chat Default",
        created_at=None,
        updated_at=None,
    )

    with patch(
        "app.routers.model_config.get_effective_model_profile",
        new=AsyncMock(return_value=response),
    ):
        resp = await client.get("/api/v1/settings/models/main_chat")

    assert resp.status_code == 200
    data = resp.json()
    assert data["assignment_mode"] == "follow_admin"
    assert data["admin_preset_name"] == "Chat Default"


@pytest.mark.asyncio
async def test_get_model_profile_rejects_unknown_task(client):
    resp = await client.get("/api/v1/settings/models/unknown_task")

    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_get_model_profile_invalid_task(client):
    resp = await client.get("/api/v1/settings/models/invalid_task")

    assert resp.status_code == 400
    assert "Invalid task_type" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_upsert_model_profile_custom(client, mock_db):
    preset = type("Preset", (), {
        "id": PRESET_ID,
        "provider": "openai",
        "model_name": "gpt-4o-mini",
        "preset_type": "text",
        "max_output_tokens": 65535,
        "capabilities": {"temperature": True},
    })()
    response = _make_response()
    profile = type("Profile", (), {"id": PROFILE_ID})()

    with patch(
        "app.routers.model_config.get_accessible_model_preset",
        new=AsyncMock(return_value=preset),
    ), patch(
        "app.routers.model_config.validate_preset_matches_task",
        new=AsyncMock(),
    ), patch(
        "app.routers.model_config.set_custom_model_profile",
        new=AsyncMock(return_value=profile),
    ), patch(
        "app.routers.model_config.get_effective_model_profile",
        new=AsyncMock(return_value=response),
    ):
        mock_db.refresh = AsyncMock()
        mock_db.execute = AsyncMock(
            return_value=type("Result", (), {"scalar": lambda self: 0})()
        )
        resp = await client.patch("/api/v1/settings/models/main_chat", json={
            "assignment_mode": "custom",
            "model_preset_id": str(PRESET_ID),
        })

    assert resp.status_code == 200
    data = resp.json()
    assert data["assignment_mode"] == "custom"
    assert data["effective_preset_id"] == str(PRESET_ID)
    mock_db.commit.assert_awaited_once()
    mock_db.refresh.assert_awaited_once_with(profile)


@pytest.mark.asyncio
async def test_upsert_model_profile_follow_admin(client, mock_db):
    response = _make_response(
        id=None,
        task_type="diary",
        assignment_mode=AssignmentMode.FOLLOW_ADMIN,
        provider="openai",
        model="gpt-4o-mini",
        effective_preset_id=PRESET_ID,
        effective_preset_name="Vision Default",
        admin_preset_id=PRESET_ID,
        admin_preset_name="Vision Default",
        is_admin_default_configured=True,
        created_at=None,
        updated_at=None,
    )

    admin_default = type("AdminDefault", (), {"model_preset_id": PRESET_ID})()
    preset = type("Preset", (), {
        "id": PRESET_ID,
        "max_output_tokens": 65535,
        "capabilities": {"temperature": True},
    })()
    profile = type("Profile", (), {"id": PROFILE_ID})()

    with patch(
        "app.routers.model_config.get_admin_model_task_default_record",
        new=AsyncMock(return_value=admin_default),
    ), patch(
        "app.routers.model_config.get_accessible_model_preset",
        new=AsyncMock(return_value=preset),
    ), patch(
        "app.routers.model_config.set_custom_model_profile",
        new=AsyncMock(return_value=profile),
    ) as mock_set, patch(
        "app.routers.model_config.get_effective_model_profile",
        new=AsyncMock(return_value=response),
    ):
        mock_db.refresh = AsyncMock()
        resp = await client.patch("/api/v1/settings/models/diary", json={
            "assignment_mode": "follow_admin",
            "generation_config": {"max_tokens": 65535},
        })

    assert resp.status_code == 200
    assert resp.json()["assignment_mode"] == "follow_admin"
    mock_set.assert_awaited_once()
    mock_db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_upsert_model_profile_follow_admin_requires_admin_default(client, mock_db):
    with patch(
        "app.routers.model_config.get_admin_model_task_default_record",
        new=AsyncMock(return_value=None),
    ):
        resp = await client.patch("/api/v1/settings/models/diary", json={
            "assignment_mode": "follow_admin",
            "generation_config": {"max_tokens": 65535},
        })

    assert resp.status_code == 400
    assert resp.json()["detail"] == "Admin default is not configured for this task"
    mock_db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_upsert_model_profile_invalid_task(client):
    resp = await client.patch("/api/v1/settings/models/bogus_task", json={
        "assignment_mode": "follow_admin",
    })

    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_upsert_model_profile_maps_rust_control_plane_error(client, mock_db):
    preset = type("Preset", (), {
        "id": PRESET_ID,
        "provider": "openai",
        "model_name": "gpt-4o-mini",
        "preset_type": "text",
        "max_output_tokens": 65535,
        "capabilities": {"temperature": True},
    })()

    with patch(
        "app.routers.model_config.get_accessible_model_preset",
        new=AsyncMock(return_value=preset),
    ), patch(
        "app.routers.model_config.validate_preset_matches_task",
        new=AsyncMock(
            side_effect=CandidateWriteClientError(
                "rust failed",
                status_code=502,
                body={"error": "Rust settings-model bridge unavailable"},
            )
        ),
    ), patch(
        "app.routers.model_config.set_custom_model_profile",
        new=AsyncMock(),
    ) as mock_set:
        resp = await client.patch("/api/v1/settings/models/main_chat", json={
            "assignment_mode": "custom",
            "model_preset_id": str(PRESET_ID),
        })

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust settings-model bridge unavailable"
    mock_set.assert_not_awaited()
    mock_db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_upsert_model_profile_missing_preset_returns_python_not_found_when_candidate_write_disabled(
    client,
    mock_db,
):
    with patch(
        "app.routers.model_config.get_accessible_model_preset",
        new=AsyncMock(side_effect=NotFoundError("Model Preset not found")),
    ), patch(
        "app.routers.model_config.validate_preset_matches_task",
        new=AsyncMock(),
    ) as mock_validate:
        resp = await client.patch(
            "/api/v1/settings/models/main_chat",
            json={
                "assignment_mode": "custom",
                "model_preset_id": str(PRESET_ID),
            },
        )

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Model Preset not found"
    mock_validate.assert_not_awaited()
    mock_db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_upsert_model_profile_missing_preset_materializes_rust_detail_when_candidate_write_enabled(
    client,
    mock_db,
):
    with patch(
        "app.routers.model_config.get_accessible_model_preset",
        new=AsyncMock(side_effect=NotFoundError("Model preset not found")),
    ), patch(
        "app.routers.model_config.rust_candidate_write_enabled",
        return_value=True,
    ), patch(
        "app.routers.model_config.materialize_candidate_model_preset_not_found_detail",
        new=AsyncMock(return_value={"status_code": 404, "detail": "Model Preset not found"}),
    ) as mock_materialize, patch(
        "app.routers.model_config.validate_preset_matches_task",
        new=AsyncMock(),
    ) as mock_validate:
        resp = await client.patch(
            "/api/v1/settings/models/main_chat",
            json={
                "assignment_mode": "custom",
                "model_preset_id": str(PRESET_ID),
            },
        )

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Model Preset not found"
    mock_materialize.assert_awaited_once_with()
    mock_validate.assert_not_awaited()
    mock_db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_upsert_model_profile_missing_preset_maps_materialize_control_plane_error(
    client,
    mock_db,
):
    with patch(
        "app.routers.model_config.get_accessible_model_preset",
        new=AsyncMock(side_effect=NotFoundError("Model preset not found")),
    ), patch(
        "app.routers.model_config.rust_candidate_write_enabled",
        return_value=True,
    ), patch(
        "app.routers.model_config.materialize_candidate_model_preset_not_found_detail",
        new=AsyncMock(
            side_effect=CandidateWriteClientError(
                "rust failed",
                status_code=502,
                body={"error": "Rust model preset bridge unavailable"},
            )
        ),
    ), patch(
        "app.routers.model_config.validate_preset_matches_task",
        new=AsyncMock(),
    ) as mock_validate:
        resp = await client.patch(
            "/api/v1/settings/models/main_chat",
            json={
                "assignment_mode": "custom",
                "model_preset_id": str(PRESET_ID),
            },
        )

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust model preset bridge unavailable"
    mock_validate.assert_not_awaited()
    mock_db.commit.assert_not_awaited()
