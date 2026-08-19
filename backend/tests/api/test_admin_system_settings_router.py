"""Admin system-settings router tests."""

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.constants import UserRole
from app.models.admin_audit_log import AdminAuditLog
from app.models.system_settings import GLOBAL_SYSTEM_SETTINGS_SCOPE, SystemSetting
from app.models.user import User


ADMIN_ID = uuid.UUID("00000000-0000-0000-0000-0000000000a1")
USER_ID = uuid.UUID("00000000-0000-0000-0000-0000000000b1")


def _make_settings(**overrides) -> SystemSetting:
    defaults = dict(
        scope=GLOBAL_SYSTEM_SETTINGS_SCOPE,
        allow_public_registration=True,
        model_catalog_sync_interval_hours=24,
        created_at=datetime(2026, 3, 1, tzinfo=timezone.utc),
        updated_at=datetime(2026, 3, 1, tzinfo=timezone.utc),
    )
    defaults.update(overrides)
    settings = SystemSetting()
    for key, value in defaults.items():
        setattr(settings, key, value)
    return settings


def _make_scalar_result(value):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=value)
    return result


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

    from app.routers import admin, admin_system_settings

    app = create_compat_test_app(routers=(admin.router, admin_system_settings.router))

    async def _override_db():
        yield mock_db

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_admin_user] = lambda: admin_user

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_admin_get_system_settings_creates_default_enabled(admin_client, mock_db):
    captured_settings: SystemSetting | None = None
    mock_db.execute = AsyncMock(return_value=_make_scalar_result(None))

    def _add_side_effect(obj):
        nonlocal captured_settings
        if isinstance(obj, SystemSetting):
            captured_settings = obj

    async def _refresh_side_effect(obj):
        obj.created_at = datetime(2026, 3, 1, tzinfo=timezone.utc)
        obj.updated_at = datetime(2026, 3, 1, tzinfo=timezone.utc)

    mock_db.add = MagicMock(side_effect=_add_side_effect)
    mock_db.refresh = AsyncMock(side_effect=_refresh_side_effect)

    resp = await admin_client.get("/api/v1/admin/system-settings")

    assert resp.status_code == 200
    assert resp.json()["allow_public_registration"] is True
    assert captured_settings is not None
    assert captured_settings.scope == GLOBAL_SYSTEM_SETTINGS_SCOPE
    mock_db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_admin_patch_system_settings_updates_registration_flag_and_audit(admin_client, mock_db):
    settings = _make_settings(allow_public_registration=True)
    mock_db.execute = AsyncMock(return_value=_make_scalar_result(settings))

    resp = await admin_client.patch(
        "/api/v1/admin/system-settings",
        json={"allow_public_registration": False},
    )

    assert resp.status_code == 200
    assert resp.json()["allow_public_registration"] is False
    mock_db.commit.assert_awaited_once()
    mock_db.refresh.assert_awaited_once_with(settings)

    audit_log = next(
        call.args[0]
        for call in mock_db.add.call_args_list
        if isinstance(call.args[0], AdminAuditLog)
    )
    assert audit_log.action == "system_settings.update"
    assert audit_log.detail == {
        "allow_public_registration": {"from": True, "to": False}
    }


@pytest.mark.asyncio
async def test_admin_create_user_unaffected_by_public_registration_toggle(admin_client, mock_db):
    captured_user: User | None = None

    def _add_side_effect(obj):
        nonlocal captured_user
        if isinstance(obj, User):
            captured_user = obj

    async def _flush_side_effect():
        assert captured_user is not None
        captured_user.id = USER_ID
        captured_user.created_at = datetime(2026, 3, 1, tzinfo=timezone.utc)
        captured_user.updated_at = datetime(2026, 3, 1, tzinfo=timezone.utc)
        captured_user.timezone = "Asia/Shanghai"
        captured_user.status = "active"

    mock_db.add = MagicMock(side_effect=_add_side_effect)
    mock_db.flush = AsyncMock(side_effect=_flush_side_effect)

    resp = await admin_client.post(
        "/api/v1/admin/users",
        json={
            "email": "created@example.com",
            "password": "strong-password-123",
            "username": "CreatedUser",
            "role": "user",
        },
    )

    assert resp.status_code == 201
    assert resp.json()["email"] == "created@example.com"
    assert mock_db.execute.await_count == 0
