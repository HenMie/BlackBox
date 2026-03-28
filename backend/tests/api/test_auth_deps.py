"""Focused dependency tests for auth access/admin guards."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import Depends, FastAPI
from fastapi.responses import JSONResponse
from httpx import ASGITransport, AsyncClient

from app.constants import UserRole, UserStatus
from app.db import get_db
from app.deps import get_admin_user, get_current_user
from app.exceptions import AppError
from app.models.user import User
from tests.conftest import USER_ID


def _make_user(**overrides) -> User:
    defaults = dict(
        id=USER_ID,
        email="test@example.com",
        password_hash="$2b$12$fakehashfortest",
        username="TestUser",
        timezone="UTC",
        display_settings={"font_scale": "md", "chat_timestamp_format": "time_only"},
        status=UserStatus.ACTIVE,
        role=UserRole.USER,
        last_online_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        updated_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )
    defaults.update(overrides)
    user = User()
    for key, value in defaults.items():
        setattr(user, key, value)
    return user


@pytest.fixture
async def deps_client(mock_db):
    app = FastAPI()

    @app.exception_handler(AppError)
    async def _app_error_handler(_, exc: AppError):
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

    @app.get("/protected")
    async def _protected(user: User = Depends(get_current_user)):
        return {"id": str(user.id)}

    @app.post("/protected")
    async def _protected_post(user: User = Depends(get_current_user)):
        return {"id": str(user.id)}

    @app.get("/admin")
    async def _admin(user: User = Depends(get_admin_user)):
        return {"id": str(user.id)}

    async def _override_db():
        yield mock_db

    app.dependency_overrides[get_db] = _override_db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_get_current_user_rejects_invalid_token(deps_client):
    with patch("app.deps.decode_token", return_value=None):
        resp = await deps_client.get(
            "/protected",
            headers={"Authorization": "Bearer invalid-token"},
        )

    assert resp.status_code == 401
    assert resp.json()["detail"] == "Invalid or expired token"


@pytest.mark.asyncio
async def test_get_current_user_rejects_invalid_uuid_payload(deps_client):
    with patch(
        "app.deps.decode_token",
        return_value={"type": "access", "sub": "not-a-uuid"},
    ):
        resp = await deps_client.get(
            "/protected",
            headers={"Authorization": "Bearer invalid-payload"},
        )

    assert resp.status_code == 401
    assert resp.json()["detail"] == "Invalid token payload"


@pytest.mark.asyncio
async def test_get_current_user_blocks_write_during_restore(deps_client, mock_db):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(
        return_value=_make_user(status=UserStatus.RESTORING)
    )
    mock_db.execute = AsyncMock(return_value=result)

    with patch(
        "app.deps.decode_token",
        return_value={"type": "access", "sub": str(USER_ID)},
    ):
        resp = await deps_client.post(
            "/protected",
            headers={"Authorization": "Bearer restoring-token"},
        )

    assert resp.status_code == 409
    assert resp.json()["detail"] == "Data restore in progress. Please wait."


@pytest.mark.asyncio
async def test_get_admin_user_rejects_non_admin(deps_client, mock_db):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(
        return_value=_make_user(role=UserRole.USER)
    )
    mock_db.execute = AsyncMock(return_value=result)

    with patch(
        "app.deps.decode_token",
        return_value={"type": "access", "sub": str(USER_ID)},
    ):
        resp = await deps_client.get(
            "/admin",
            headers={"Authorization": "Bearer user-token"},
        )

    assert resp.status_code == 403
    assert resp.json()["detail"] == "Admin access required"
