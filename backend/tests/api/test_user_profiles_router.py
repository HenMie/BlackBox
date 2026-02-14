"""Tests for the user-profiles router."""

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

import pytest

from app.models.user_profile import UserProfile
from tests.conftest import USER_ID


PROFILE_ID = uuid.UUID("00000000-0000-0000-0000-0000000000a1")


def make_profile(**overrides) -> UserProfile:
    defaults = dict(
        id=PROFILE_ID,
        user_id=USER_ID,
        name="默认人设",
        username="用户",
        avatar_url=None,
        persona=None,
        signature=None,
        birthday=None,
        is_default=True,
        created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        updated_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )
    defaults.update(overrides)
    profile = UserProfile()
    for k, v in defaults.items():
        setattr(profile, k, v)
    return profile


@pytest.mark.asyncio
async def test_create_profile(client, mock_db):
    """POST /api/v1/user-profiles creates a profile -> 201."""
    created = make_profile(name="日常", username="小明", is_default=False)

    with patch(
        "app.routers.user_profiles.create_user_profile",
        new_callable=AsyncMock,
        return_value=created,
    ):
        resp = await client.post(
            "/api/v1/user-profiles",
            json={"name": "日常", "username": "小明"},
        )

    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "日常"
    assert data["username"] == "小明"
    assert data["is_default"] is False
    assert "id" in data


@pytest.mark.asyncio
async def test_list_profiles(client, mock_db):
    """GET /api/v1/user-profiles returns a list of profiles."""
    profiles = [
        make_profile(name="人设A", username="用户A"),
        make_profile(name="人设B", username="用户B", id=uuid.uuid4()),
    ]

    with patch(
        "app.routers.user_profiles.list_user_profiles",
        new_callable=AsyncMock,
        return_value=profiles,
    ):
        resp = await client.get("/api/v1/user-profiles")

    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 2
    assert data[0]["name"] == "人设A"
    assert data[1]["name"] == "人设B"


@pytest.mark.asyncio
async def test_get_profile(client, mock_db):
    """GET /api/v1/user-profiles/{id} returns a single profile."""
    profile = make_profile()

    with patch(
        "app.routers.user_profiles.get_user_profile",
        new_callable=AsyncMock,
        return_value=profile,
    ):
        resp = await client.get(f"/api/v1/user-profiles/{PROFILE_ID}")

    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "默认人设"
    assert data["username"] == "用户"


@pytest.mark.asyncio
async def test_get_profile_not_found(client, mock_db):
    """GET /api/v1/user-profiles/{id} returns 404 when not found."""
    from app.exceptions import NotFoundError

    with patch(
        "app.routers.user_profiles.get_user_profile",
        new_callable=AsyncMock,
        side_effect=NotFoundError("User profile not found"),
    ):
        fake_id = uuid.uuid4()
        resp = await client.get(f"/api/v1/user-profiles/{fake_id}")

    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_update_profile(client, mock_db):
    """PATCH /api/v1/user-profiles/{id} updates a profile -> 200."""
    profile = make_profile()
    updated = make_profile(username="新名字")

    with (
        patch(
            "app.routers.user_profiles.get_user_profile",
            new_callable=AsyncMock,
            return_value=profile,
        ),
        patch(
            "app.routers.user_profiles.update_user_profile",
            new_callable=AsyncMock,
            return_value=updated,
        ),
    ):
        resp = await client.patch(
            f"/api/v1/user-profiles/{PROFILE_ID}",
            json={"username": "新名字"},
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["username"] == "新名字"


@pytest.mark.asyncio
async def test_delete_profile(client, mock_db):
    """DELETE /api/v1/user-profiles/{id} returns 204."""
    profile = make_profile(is_default=False)

    with (
        patch(
            "app.routers.user_profiles.get_user_profile",
            new_callable=AsyncMock,
            return_value=profile,
        ),
        patch(
            "app.routers.user_profiles.delete_user_profile",
            new_callable=AsyncMock,
            return_value=None,
        ),
    ):
        resp = await client.delete(f"/api/v1/user-profiles/{PROFILE_ID}")

    assert resp.status_code == 204


@pytest.mark.asyncio
async def test_delete_default_profile_fails(client, mock_db):
    """DELETE /api/v1/user-profiles/{id} returns 409 for default profile."""
    from app.exceptions import ConflictError

    profile = make_profile(is_default=True)

    with (
        patch(
            "app.routers.user_profiles.get_user_profile",
            new_callable=AsyncMock,
            return_value=profile,
        ),
        patch(
            "app.routers.user_profiles.delete_user_profile",
            new_callable=AsyncMock,
            side_effect=ConflictError("Cannot delete the default profile"),
        ),
    ):
        resp = await client.delete(f"/api/v1/user-profiles/{PROFILE_ID}")

    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_set_default(client, mock_db):
    """POST /api/v1/user-profiles/{id}/set-default returns 200."""
    profile = make_profile(is_default=False)
    result = make_profile(is_default=True)

    with (
        patch(
            "app.routers.user_profiles.get_user_profile",
            new_callable=AsyncMock,
            return_value=profile,
        ),
        patch(
            "app.routers.user_profiles.set_default_profile",
            new_callable=AsyncMock,
            return_value=result,
        ),
    ):
        resp = await client.post(f"/api/v1/user-profiles/{PROFILE_ID}/set-default")

    assert resp.status_code == 200
    data = resp.json()
    assert data["is_default"] is True
