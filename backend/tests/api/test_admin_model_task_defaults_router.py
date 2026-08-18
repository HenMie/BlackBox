"""Admin model-task-defaults router tests."""

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

import pytest

from app.constants import UserRole
from app.exceptions import NotFoundError
from app.models.user import User
from app.schemas.model_task_default import AdminModelTaskDefaultResponse
from app.services.rust_candidate_write import CandidateWriteClientError


PRESET_ID = uuid.UUID("00000000-0000-0000-0000-0000000000c1")
ADMIN_ID = uuid.UUID("00000000-0000-0000-0000-0000000000a1")


def _make_response(**overrides) -> AdminModelTaskDefaultResponse:
    defaults = dict(
        id=uuid.UUID("00000000-0000-0000-0000-0000000000d1"),
        task_type="main_chat",
        model_preset_id=PRESET_ID,
        preset_name="Chat Default",
        provider="openai",
        model_name="gpt-4o-mini",
        preset_type="text",
        is_configured=True,
        created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        updated_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )
    defaults.update(overrides)
    return AdminModelTaskDefaultResponse(**defaults)


@pytest.fixture
def admin_user() -> User:
    user = User()
    user.id = ADMIN_ID
    user.email = "admin@example.com"
    user.role = UserRole.ADMIN
    user.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    user.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    return user


@pytest.fixture
async def admin_client(mock_db, admin_user):
    from httpx import ASGITransport, AsyncClient

    from app.db import get_db
    from app.deps import get_admin_user
    from tests.conftest import create_compat_test_app

    from app.routers import admin_model_task_defaults

    app = create_compat_test_app(routers=(admin_model_task_defaults.router,))

    async def _override_db():
        yield mock_db

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_admin_user] = lambda: admin_user

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_list_admin_model_task_defaults(admin_client):
    responses = [
        _make_response(task_type="main_chat"),
        _make_response(
            id=None,
            task_type="vision",
            model_preset_id=None,
            preset_name=None,
            provider=None,
            model_name=None,
            preset_type=None,
            is_configured=False,
            created_at=None,
            updated_at=None,
        ),
    ]

    with patch(
        "app.routers.admin_model_task_defaults.list_admin_model_task_defaults",
        new=AsyncMock(return_value=responses),
    ):
        resp = await admin_client.get("/api/v1/admin/model-task-defaults")

    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 2
    assert data[0]["task_type"] == "main_chat"
    assert data[1]["is_configured"] is False


@pytest.mark.asyncio
async def test_update_admin_model_task_default(admin_client):
    response = _make_response(task_type="vision")

    with patch(
        "app.routers.admin_model_task_defaults.set_admin_model_task_default",
        new=AsyncMock(return_value=response),
    ) as mock_set:
        resp = await admin_client.patch(
            "/api/v1/admin/model-task-defaults/vision",
            json={"model_preset_id": str(PRESET_ID)},
        )

    assert resp.status_code == 200
    assert resp.json()["task_type"] == "vision"
    mock_set.assert_awaited_once()


@pytest.mark.asyncio
async def test_update_admin_model_task_default_invalid_task(admin_client):
    resp = await admin_client.patch(
        "/api/v1/admin/model-task-defaults/not_a_task",
        json={"model_preset_id": str(PRESET_ID)},
    )

    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_get_admin_model_task_default_rejects_unknown_task(admin_client):
    resp = await admin_client.get("/api/v1/admin/model-task-defaults/unknown_task")

    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_update_admin_model_task_default_rejects_null_preset_id(admin_client):
    resp = await admin_client.patch(
        "/api/v1/admin/model-task-defaults/main_chat",
        json={"model_preset_id": None},
    )

    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_update_admin_model_task_default_maps_rust_control_plane_error(admin_client):
    with patch(
        "app.routers.admin_model_task_defaults.set_admin_model_task_default",
        new=AsyncMock(
            side_effect=CandidateWriteClientError(
                "rust failed",
                status_code=502,
                body={"error": "Rust settings-model bridge unavailable"},
            )
        ),
    ):
        resp = await admin_client.patch(
            "/api/v1/admin/model-task-defaults/main_chat",
            json={"model_preset_id": str(PRESET_ID)},
        )

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust settings-model bridge unavailable"


@pytest.mark.asyncio
async def test_update_admin_model_task_default_missing_preset_returns_python_not_found(
    admin_client,
):
    with patch(
        "app.routers.admin_model_task_defaults.set_admin_model_task_default",
        new=AsyncMock(side_effect=NotFoundError("Global model preset not found")),
    ):
        resp = await admin_client.patch(
            "/api/v1/admin/model-task-defaults/main_chat",
            json={"model_preset_id": str(PRESET_ID)},
        )

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Global model preset not found"


@pytest.mark.asyncio
async def test_update_admin_model_task_default_missing_preset_materializes_rust_detail_when_candidate_write_enabled(
    admin_client,
):
    with patch(
        "app.routers.admin_model_task_defaults.set_admin_model_task_default",
        new=AsyncMock(side_effect=NotFoundError("Global model preset not found")),
    ), patch(
        "app.routers.admin_model_task_defaults.rust_candidate_write_enabled",
        return_value=True,
    ), patch(
        "app.routers.admin_model_task_defaults.materialize_candidate_model_preset_not_found_detail",
        new=AsyncMock(return_value={"status_code": 404, "detail": "Model Preset not found"}),
    ) as mock_materialize:
        resp = await admin_client.patch(
            "/api/v1/admin/model-task-defaults/main_chat",
            json={"model_preset_id": str(PRESET_ID)},
        )

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Model Preset not found"
    mock_materialize.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_update_admin_model_task_default_missing_preset_maps_materialize_control_plane_error(
    admin_client,
):
    with patch(
        "app.routers.admin_model_task_defaults.set_admin_model_task_default",
        new=AsyncMock(side_effect=NotFoundError("Global model preset not found")),
    ), patch(
        "app.routers.admin_model_task_defaults.rust_candidate_write_enabled",
        return_value=True,
    ), patch(
        "app.routers.admin_model_task_defaults.materialize_candidate_model_preset_not_found_detail",
        new=AsyncMock(
            side_effect=CandidateWriteClientError(
                "rust failed",
                status_code=502,
                body={"error": "Rust model preset bridge unavailable"},
            )
        ),
    ):
        resp = await admin_client.patch(
            "/api/v1/admin/model-task-defaults/main_chat",
            json={"model_preset_id": str(PRESET_ID)},
        )

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust model preset bridge unavailable"
