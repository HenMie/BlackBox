"""Tests for the model config router (settings/models)."""

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.models.provider import UserModelProfile
from tests.conftest import USER_ID


PROFILE_ID = uuid.UUID("00000000-0000-0000-0000-000000000040")


def _make_profile(**overrides) -> UserModelProfile:
    defaults = dict(
        id=PROFILE_ID,
        user_id=USER_ID,
        task_type="main_chat",
        provider="openai",
        model="gpt-4",
        config=None,
        created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        updated_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )
    defaults.update(overrides)
    profile = UserModelProfile()
    for k, v in defaults.items():
        setattr(profile, k, v)
    return profile


@pytest.mark.asyncio
async def test_list_model_profiles(client, mock_db):
    """GET /api/v1/settings/models returns list of profiles."""
    profiles = [_make_profile()]
    result = MagicMock()
    result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=profiles)))
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.get("/api/v1/settings/models")

    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["task_type"] == "main_chat"


@pytest.mark.asyncio
async def test_get_model_profile(client, mock_db):
    """GET /api/v1/settings/models/{task_type} returns profile."""
    profile = _make_profile()
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=profile)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.get("/api/v1/settings/models/main_chat")

    assert resp.status_code == 200
    data = resp.json()
    assert data["provider"] == "openai"
    assert data["model"] == "gpt-4"


@pytest.mark.asyncio
async def test_get_model_profile_invalid_task(client, mock_db):
    """GET /api/v1/settings/models/{invalid_task} returns 400."""
    resp = await client.get("/api/v1/settings/models/invalid_task")

    assert resp.status_code == 400
    assert "Invalid task_type" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_get_model_profile_not_found(client, mock_db):
    """GET /api/v1/settings/models/{task_type} returns 404 when not configured."""
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.get("/api/v1/settings/models/embedding")

    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_upsert_model_profile_create(client, mock_db):
    """PATCH /api/v1/settings/models/{task_type} creates new profile."""
    # No existing profile
    result_none = MagicMock()
    result_none.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result_none)

    def _refresh_side_effect(obj):
        obj.id = PROFILE_ID
        obj.user_id = USER_ID
        obj.task_type = "main_chat"
        obj.provider = "deepseek"
        obj.model = "deepseek-chat"
        obj.config = None
        obj.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        obj.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)

    mock_db.refresh = AsyncMock(side_effect=_refresh_side_effect)

    resp = await client.patch("/api/v1/settings/models/main_chat", json={
        "provider": "deepseek",
        "model": "deepseek-chat",
    })

    assert resp.status_code == 200
    data = resp.json()
    assert data["provider"] == "deepseek"
    assert data["model"] == "deepseek-chat"


@pytest.mark.asyncio
async def test_upsert_model_profile_invalid_task(client, mock_db):
    """PATCH /api/v1/settings/models/{invalid_task} returns 400."""
    resp = await client.patch("/api/v1/settings/models/bogus_task", json={
        "provider": "openai",
        "model": "gpt-4",
    })

    assert resp.status_code == 400
