"""Tests for the auth router (register, login, refresh)."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.exc import IntegrityError

from app.constants import DEFAULT_TIMEZONE
from tests.conftest import create_compat_test_app
from app.db import get_db
from app.models.system_settings import GLOBAL_SYSTEM_SETTINGS_SCOPE, SystemSetting
from app.models.user import User
from app.schemas.auth import DEFAULT_DISPLAY_SETTINGS

from tests.conftest import USER_ID


@pytest.fixture
def mock_db_auth():
    """Return a fully-mocked AsyncSession for auth tests."""
    session = AsyncMock()
    session.commit = AsyncMock()
    session.refresh = AsyncMock()
    session.rollback = AsyncMock()
    session.flush = AsyncMock()
    session.close = AsyncMock()
    session.add = MagicMock()
    session.delete = AsyncMock()
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=[])))
    result.rowcount = 0
    session.execute = AsyncMock(return_value=result)
    return session


@pytest.fixture
async def auth_client(mock_db_auth):
    """httpx AsyncClient that overrides only get_db (auth endpoints are public)."""

    async def _override_db():
        yield mock_db_auth

    from app.routers import auth

    app = create_compat_test_app(routers=(auth.router,))
    app.dependency_overrides[get_db] = _override_db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()


def _make_user_for_login(**overrides) -> User:
    from app.auth import hash_password

    defaults = dict(
        id=USER_ID,
        email="test@example.com",
        password_hash=hash_password("correct-password"),
        username="TestUser",
        timezone=DEFAULT_TIMEZONE,
        display_settings=dict(DEFAULT_DISPLAY_SETTINGS),
        status="active",
        created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        updated_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )
    defaults.update(overrides)
    user = User()
    for k, v in defaults.items():
        setattr(user, k, v)
    return user


def _make_system_settings(**overrides) -> SystemSetting:
    defaults = dict(
        scope=GLOBAL_SYSTEM_SETTINGS_SCOPE,
        allow_public_registration=True,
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


@pytest.mark.asyncio
async def test_register_success(auth_client, mock_db_auth):
    captured_user: User | None = None
    captured_profile = None
    mock_db_auth.execute = AsyncMock(return_value=_make_scalar_result(_make_system_settings()))

    def _refresh_side_effect(obj):
        obj.id = USER_ID

    def _add_side_effect(obj):
        nonlocal captured_user, captured_profile
        if isinstance(obj, User):
          captured_user = obj
        else:
          captured_profile = obj

    mock_db_auth.add = MagicMock(side_effect=_add_side_effect)
    mock_db_auth.refresh = AsyncMock(side_effect=_refresh_side_effect)

    resp = await auth_client.post("/api/v1/auth/register", json={
        "email": "new@example.com",
        "password": "strongpassword123",
        "username": "NewUser",
    })

    assert resp.status_code == 201
    data = resp.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["token_type"] == "bearer"
    assert captured_user is not None
    assert captured_profile is not None
    assert captured_user.timezone == DEFAULT_TIMEZONE
    assert captured_user.display_settings == DEFAULT_DISPLAY_SETTINGS
    assert captured_user.last_online_at is not None
    assert captured_profile.username == "NewUser"


@pytest.mark.asyncio
async def test_register_duplicate_email(auth_client, mock_db_auth):
    mock_db_auth.execute = AsyncMock(return_value=_make_scalar_result(_make_system_settings()))
    mock_db_auth.flush = AsyncMock(side_effect=IntegrityError("dup", {}, None))

    resp = await auth_client.post("/api/v1/auth/register", json={
        "email": "existing@example.com",
        "password": "strongpassword123",
        "username": "ExistingUser",
    })

    assert resp.status_code == 409
    assert resp.json()["detail"] == "Email already registered"


@pytest.mark.asyncio
async def test_register_short_password(auth_client):
    resp = await auth_client.post("/api/v1/auth/register", json={
        "email": "new@example.com",
        "password": "short",
        "username": "ShortPwdUser",
    })

    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_register_blocked_when_public_registration_disabled(auth_client, mock_db_auth):
    mock_db_auth.execute = AsyncMock(
        return_value=_make_scalar_result(
            _make_system_settings(allow_public_registration=False)
        )
    )

    resp = await auth_client.post("/api/v1/auth/register", json={
        "email": "new@example.com",
        "password": "strongpassword123",
        "username": "NewUser",
    })

    assert resp.status_code == 403
    assert resp.json()["detail"] == "Public registration is disabled"


@pytest.mark.asyncio
async def test_register_status_returns_current_public_registration_flag(auth_client, mock_db_auth):
    mock_db_auth.execute = AsyncMock(
        return_value=_make_scalar_result(
            _make_system_settings(allow_public_registration=False)
        )
    )

    resp = await auth_client.get("/api/v1/auth/register-status")

    assert resp.status_code == 200
    assert resp.json() == {"allow_public_registration": False}


@pytest.mark.asyncio
async def test_login_success(auth_client, mock_db_auth):
    user = _make_user_for_login()

    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=user)
    mock_db_auth.execute = AsyncMock(return_value=result)

    resp = await auth_client.post("/api/v1/auth/login", json={
        "email": "test@example.com",
        "password": "correct-password",
    })

    assert resp.status_code == 200
    data = resp.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert user.last_online_at is not None
    mock_db_auth.commit.assert_awaited()


@pytest.mark.asyncio
async def test_login_wrong_password(auth_client, mock_db_auth):
    user = _make_user_for_login()

    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=user)
    mock_db_auth.execute = AsyncMock(return_value=result)

    resp = await auth_client.post("/api/v1/auth/login", json={
        "email": "test@example.com",
        "password": "wrong-password",
    })

    assert resp.status_code == 401
    assert resp.json()["detail"] == "Invalid credentials"


@pytest.mark.asyncio
async def test_login_nonexistent_user(auth_client, mock_db_auth):
    resp = await auth_client.post("/api/v1/auth/login", json={
        "email": "nobody@example.com",
        "password": "somepassword",
    })

    assert resp.status_code == 401
    assert resp.json()["detail"] == "Invalid credentials"


@pytest.mark.asyncio
async def test_refresh_success_updates_last_online(auth_client, mock_db_auth):
    user = _make_user_for_login()

    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=user)
    mock_db_auth.execute = AsyncMock(return_value=result)

    with patch(
        "app.routers.auth.decode_token",
        return_value={"type": "refresh", "sub": str(USER_ID), "jti": "rt-jti"},
    ), patch(
        "app.routers.auth.mark_refresh_token_used_once",
        new=AsyncMock(return_value=True),
    ):
        resp = await auth_client.post("/api/v1/auth/refresh", json={"refresh_token": "valid-rt"})

    assert resp.status_code == 200
    assert user.last_online_at is not None
    mock_db_auth.commit.assert_awaited()


@pytest.mark.asyncio
async def test_refresh_rejects_reused_token(auth_client, mock_db_auth):
    with patch(
        "app.routers.auth.decode_token",
        return_value={"type": "refresh", "sub": str(USER_ID), "jti": "used-jti"},
    ), patch(
        "app.routers.auth.mark_refresh_token_used_once",
        new=AsyncMock(return_value=False),
    ):
        resp = await auth_client.post("/api/v1/auth/refresh", json={"refresh_token": "used-rt"})

    assert resp.status_code == 401
    assert resp.json()["detail"] == "Token has been revoked"


@pytest.mark.asyncio
async def test_refresh_allows_restoring_user(auth_client, mock_db_auth):
    user = _make_user_for_login(status="restoring")

    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=user)
    mock_db_auth.execute = AsyncMock(return_value=result)

    with patch(
        "app.routers.auth.decode_token",
        return_value={"type": "refresh", "sub": str(USER_ID), "jti": "rt-jti"},
    ), patch(
        "app.routers.auth.mark_refresh_token_used_once",
        new=AsyncMock(return_value=True),
    ):
        resp = await auth_client.post("/api/v1/auth/refresh", json={"refresh_token": "restoring-rt"})

    assert resp.status_code == 200
    assert user.last_online_at is not None
    mock_db_auth.commit.assert_awaited()


@pytest.mark.asyncio
async def test_get_me_includes_last_online_at(client, mock_user):
    mock_user.last_online_at = datetime(2026, 1, 2, tzinfo=timezone.utc)

    resp = await client.get("/api/v1/auth/me")

    assert resp.status_code == 200
    data = resp.json()
    assert data["id"] == str(mock_user.id)
    assert data["last_online_at"] == "2026-01-02T00:00:00Z"
    assert data["display_settings"] == DEFAULT_DISPLAY_SETTINGS


@pytest.mark.asyncio
async def test_get_me_falls_back_for_legacy_missing_theme_preset(client, mock_user):
    mock_user.display_settings = {"font_scale": "lg", "chat_timestamp_format": "relative"}

    resp = await client.get("/api/v1/auth/me")

    assert resp.status_code == 200
    assert resp.json()["display_settings"] == {
        "font_scale": "lg",
        "chat_timestamp_format": "relative",
        "theme_preset": "warm_gold",
    }


@pytest.mark.asyncio
async def test_get_me_falls_back_for_legacy_null_display_settings(client, mock_user):
    mock_user.display_settings = None

    resp = await client.get("/api/v1/auth/me")

    assert resp.status_code == 200
    assert resp.json()["display_settings"] == DEFAULT_DISPLAY_SETTINGS


@pytest.mark.asyncio
async def test_update_me_accepts_valid_timezone(client):
    resp = await client.patch("/api/v1/auth/me", json={"timezone": "Asia/Shanghai"})

    assert resp.status_code == 200
    assert resp.json()["timezone"] == "Asia/Shanghai"


@pytest.mark.asyncio
@pytest.mark.parametrize("theme_preset", ["warm_gold", "ink_amber", "moss_jade"])
async def test_update_me_accepts_valid_display_settings(client, theme_preset):
    payload = {
        "display_settings": {
            "font_scale": "lg",
            "chat_timestamp_format": "relative",
            "theme_preset": theme_preset,
        }
    }

    resp = await client.patch("/api/v1/auth/me", json=payload)

    assert resp.status_code == 200
    assert resp.json()["display_settings"] == payload["display_settings"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "payload",
    [
        {
            "display_settings": {
                "font_scale": "huge",
                "chat_timestamp_format": "relative",
                "theme_preset": "warm_gold",
            }
        },
        {
            "display_settings": {
                "font_scale": "lg",
                "chat_timestamp_format": "full",
                "theme_preset": "warm_gold",
            }
        },
        {"display_settings": {"font_scale": "lg", "chat_timestamp_format": "relative"}},
        {
            "display_settings": {
                "font_scale": "lg",
                "chat_timestamp_format": "relative",
                "theme_preset": "sunset_coral",
            }
        },
        {"display_settings": None},
        {
            "display_settings": {
                "font_scale": "lg",
                "chat_timestamp_format": "relative",
                "theme_preset": "warm_gold",
                "extra": True,
            }
        },
    ],
)
async def test_update_me_rejects_invalid_display_settings(client, payload):
    resp = await client.patch("/api/v1/auth/me", json=payload)

    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_update_me_rejects_invalid_timezone(client):
    resp = await client.patch("/api/v1/auth/me", json={"timezone": "UTC+8"})

    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_get_me_handles_legacy_null_role(client):
    resp = await client.get("/api/v1/auth/me")

    assert resp.status_code == 200
    data = resp.json()
    assert data["role"] == "user"
