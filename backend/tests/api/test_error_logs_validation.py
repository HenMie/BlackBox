"""Error logs input validation tests."""

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.constants import UserRole
from app.models.user import User


@pytest.fixture
def admin_user() -> User:
    user = User()
    user.id = uuid.UUID("00000000-0000-0000-0000-0000000000a1")
    user.email = "admin@example.com"
    user.role = UserRole.ADMIN
    user.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    user.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    return user


@pytest.fixture
async def admin_client(mock_db, admin_user):
    """Local compatibility app for residual Python error-log admin routes.

    G051 keeps the Python admin cleanup route importable as opt-in rollback
    compatibility coverage, but production ``app.main`` no longer remounts
    these retired Python route families. Endpoint-style tests in this module
    exercise a local app instead of restoring production mounts.
    """
    from fastapi import FastAPI
    from httpx import ASGITransport, AsyncClient

    from app.db import get_db
    from app.deps import get_admin_user
    from app.routers import admin as admin_router

    compat_app = FastAPI()
    compat_app.include_router(admin_router.router)

    async def _override_db():
        yield mock_db

    compat_app.dependency_overrides[get_db] = _override_db
    compat_app.dependency_overrides[get_admin_user] = lambda: admin_user

    transport = ASGITransport(app=compat_app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    compat_app.dependency_overrides.clear()


@pytest.fixture
async def client(mock_db, mock_user):
    """Local compatibility app for residual Python error-report route tests."""
    from fastapi import FastAPI
    from httpx import ASGITransport, AsyncClient

    from app.db import get_db
    from app.deps import get_current_user
    from app.routers import error_reports as error_reports_router

    compat_app = FastAPI()
    compat_app.include_router(error_reports_router.router)

    async def _override_db():
        yield mock_db

    compat_app.dependency_overrides[get_db] = _override_db
    compat_app.dependency_overrides[get_current_user] = lambda: mock_user

    transport = ASGITransport(app=compat_app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    compat_app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_admin_error_logs_rejects_invalid_start_date(admin_client):
    """GET /admin/error-logs should return 422 for malformed datetime filter."""
    resp = await admin_client.get(
        "/api/v1/admin/error-logs?start_date=not-a-date"
    )

    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_admin_error_log_cleanup_disabled_python_emitter_fails_before_kiq(
    admin_client,
):
    with (
        patch(
            "app.routers.admin.get_settings",
            return_value=MagicMock(PYTHON_ERROR_LOG_CLEANUP_EMITTER_ENABLED=False),
        ),
        patch(
            "app.services.error_log.cleanup_error_logs_task.kiq",
            new_callable=AsyncMock,
        ) as mock_kiq,
    ):
        resp = await admin_client.post(
            "/api/v1/admin/error-logs/cleanup",
            json={"retention_days": 45},
        )

    assert resp.status_code == 503
    assert resp.json()["detail"] == "Python error-log cleanup emitter disabled"
    mock_kiq.assert_not_awaited()


@pytest.mark.asyncio
async def test_admin_error_log_cleanup_enabled_python_emitter_keeps_existing_kiq(
    admin_client,
):
    with (
        patch(
            "app.routers.admin.get_settings",
            return_value=MagicMock(PYTHON_ERROR_LOG_CLEANUP_EMITTER_ENABLED=True),
        ),
        patch(
            "app.services.error_log.cleanup_error_logs_task.kiq",
            new_callable=AsyncMock,
        ) as mock_kiq,
    ):
        resp = await admin_client.post(
            "/api/v1/admin/error-logs/cleanup",
            json={"retention_days": 45},
        )

    assert resp.status_code == 202
    assert resp.json() == {"status": "cleanup_scheduled", "retention_days": 45}
    mock_kiq.assert_awaited_once_with(retention_days=45)


@pytest.mark.asyncio
async def test_admin_error_log_cleanup_candidate_write_delegates_to_rust_and_skips_kiq(
    admin_client,
):
    with (
        patch("app.routers.admin.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.admin.trigger_candidate_error_log_cleanup",
            new_callable=AsyncMock,
            return_value={"status": "cleanup_scheduled", "retention_days": 45},
        ) as mock_rust_cleanup,
        patch(
            "app.services.error_log.cleanup_error_logs_task.kiq",
            new_callable=AsyncMock,
        ) as mock_kiq,
    ):
        resp = await admin_client.post(
            "/api/v1/admin/error-logs/cleanup",
            headers={"Authorization": "Bearer admin-token"},
            json={"retention_days": 45},
        )

    assert resp.status_code == 202
    assert resp.json() == {"status": "cleanup_scheduled", "retention_days": 45}
    mock_rust_cleanup.assert_awaited_once_with(
        retention_days=45,
        authorization="Bearer admin-token",
    )
    mock_kiq.assert_not_awaited()


@pytest.mark.asyncio
async def test_admin_error_log_cleanup_candidate_write_error_maps_gateway_detail(
    admin_client,
):
    from app.services.rust_candidate_write import CandidateWriteClientError

    with (
        patch("app.routers.admin.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.admin.trigger_candidate_error_log_cleanup",
            new_callable=AsyncMock,
            side_effect=CandidateWriteClientError(
                "rust cleanup rejected",
                status_code=502,
                body={
                    "error": (
                        "Rust error-log cleanup trigger response validation failed"
                    )
                },
            ),
        ),
        patch(
            "app.services.error_log.cleanup_error_logs_task.kiq",
            new_callable=AsyncMock,
        ) as mock_kiq,
    ):
        resp = await admin_client.post(
            "/api/v1/admin/error-logs/cleanup",
            json={"retention_days": 45},
        )

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust error-log cleanup trigger response validation failed"
    mock_kiq.assert_not_awaited()


@pytest.mark.asyncio
async def test_error_reports_rejects_invalid_level(client, mock_db):
    """POST /error-reports should return 422 when level is not allowed."""
    resp = await client.post(
        "/api/v1/error-reports",
        json={
            "level": "this-level-is-definitely-longer-than-twenty",
            "message": "frontend failure",
        },
    )

    assert resp.status_code == 422
    mock_db.commit.assert_not_awaited()
