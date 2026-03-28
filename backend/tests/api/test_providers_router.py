"""Tests for the providers/credentials router."""

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.models.provider import UserProviderCredential
from tests.conftest import USER_ID


CRED_ID = uuid.UUID("00000000-0000-0000-0000-000000000030")


def _make_credential(**overrides) -> UserProviderCredential:
    defaults = dict(
        id=CRED_ID,
        user_id=USER_ID,
        provider="openai",
        encrypted_key="encrypted_abc",
        key_hint="sk-a...xyz1",
        is_valid=True,
        created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        updated_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )
    defaults.update(overrides)
    cred = UserProviderCredential()
    for k, v in defaults.items():
        setattr(cred, k, v)
    return cred


@pytest.mark.asyncio
async def test_add_credential(client, mock_db):
    """POST /api/v1/providers/credentials creates a new credential."""
    # First execute returns None (no existing credential for this provider)
    result_none = MagicMock()
    result_none.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result_none)

    def _refresh_side_effect(obj):
        obj.id = CRED_ID
        obj.provider = "openai"
        obj.key_hint = "sk-t...st12"
        obj.is_valid = True
        obj.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        obj.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)

    mock_db.refresh = AsyncMock(side_effect=_refresh_side_effect)

    with patch("app.routers.providers.encrypt_api_key", return_value="encrypted_value"):
        resp = await client.post("/api/v1/providers/credentials", json={
            "provider": "openai",
            "api_key": "sk-test1234567890",
        })

    assert resp.status_code == 201
    data = resp.json()
    assert data["provider"] == "openai"
    assert data["is_valid"] is True


@pytest.mark.asyncio
async def test_list_credentials(client, mock_db):
    """GET /api/v1/providers/credentials returns list."""
    creds = [_make_credential()]
    result = MagicMock()
    result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=creds)))
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.get("/api/v1/providers/credentials")

    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["provider"] == "openai"


@pytest.mark.asyncio
async def test_delete_credential(client, mock_db):
    """DELETE /api/v1/providers/credentials/{id} returns 204."""
    cred = _make_credential()
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=cred)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.delete(f"/api/v1/providers/credentials/{CRED_ID}")

    assert resp.status_code == 204


@pytest.mark.asyncio
async def test_delete_credential_not_found(client, mock_db):
    """DELETE /api/v1/providers/credentials/{id} returns 404 if not found."""
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.delete(f"/api/v1/providers/credentials/{uuid.uuid4()}")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "User Provider Credential not found"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("validation_result", "expected_valid", "expected_message"),
    [
        ((True, "API key is valid"), True, "API key is valid"),
        ((False, "API key is invalid: HTTP 401"), False, "API key is invalid: HTTP 401"),
    ],
)
async def test_validate_credential_updates_validity_and_returns_message(
    client,
    mock_db,
    validation_result,
    expected_valid,
    expected_message,
):
    """POST /api/v1/providers/credentials/{id}/validate validates and persists status."""
    cred = _make_credential(is_valid=not expected_valid)
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=cred)
    mock_db.execute = AsyncMock(return_value=result)

    with patch("app.routers.providers.decrypt_api_key", return_value="sk-test"), patch(
        "app.routers.providers.validate_api_key",
        new=AsyncMock(return_value=validation_result),
    ):
        resp = await client.post(f"/api/v1/providers/credentials/{CRED_ID}/validate")

    assert resp.status_code == 200
    assert resp.json() == {
        "provider": "openai",
        "is_valid": expected_valid,
        "message": expected_message,
    }
    assert cred.is_valid is expected_valid
    mock_db.commit.assert_awaited()
