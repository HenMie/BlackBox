"""Tests for the media router."""

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.models.media import MediaAsset
from tests.conftest import USER_ID


def _make_media_asset(**overrides) -> MediaAsset:
    defaults = dict(
        id=uuid.uuid4(),
        user_id=USER_ID,
        filename="test.png",
        storage_path="uploads/test.png",
        mime_type="image/png",
        file_size=1024,
        checksum="abc123",
        width=100,
        height=100,
        created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )
    defaults.update(overrides)
    asset = MediaAsset()
    for k, v in defaults.items():
        setattr(asset, k, v)
    return asset


@pytest.mark.asyncio
async def test_list_media(client, mock_db):
    """GET /api/v1/media returns a list of media assets."""
    assets = [_make_media_asset(), _make_media_asset(id=uuid.uuid4(), filename="other.jpg")]
    result = MagicMock()
    result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=assets)))
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.get("/api/v1/media")

    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 2
    assert data[0]["filename"] == "test.png"


@pytest.mark.asyncio
async def test_upload_file_success(client, mock_db):
    """POST /api/v1/media/upload with valid file returns 201."""
    asset = _make_media_asset()

    def _refresh_side_effect(obj):
        obj.id = asset.id
        obj.filename = "test.png"
        obj.mime_type = "image/png"
        obj.file_size = 1024
        obj.checksum = "abc123"
        obj.width = 100
        obj.height = 100
        obj.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)

    mock_db.refresh = AsyncMock(side_effect=_refresh_side_effect)

    with patch("app.routers.media.read_upload", new_callable=AsyncMock) as mock_read, \
         patch("app.routers.media.validate_mime_type") as mock_validate, \
         patch("app.routers.media.compute_checksum") as mock_checksum, \
         patch("app.routers.media.get_image_dimensions") as mock_dims, \
         patch("app.routers.media.build_storage_path") as mock_path, \
         patch("app.routers.media.save_file", new_callable=AsyncMock) as mock_save:

        mock_read.return_value = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
        mock_validate.return_value = "image/png"
        mock_checksum.return_value = "abc123"
        mock_dims.return_value = (100, 100)
        mock_path.return_value = "uploads/test.png"

        resp = await client.post(
            "/api/v1/media/upload",
            files={"file": ("test.png", b"\x89PNG\r\n\x1a\n" + b"\x00" * 100, "image/png")},
        )

        assert resp.status_code == 201
        data = resp.json()
        assert data["filename"] == "test.png"
        assert data["mime_type"] == "image/png"


@pytest.mark.asyncio
async def test_delete_media(client, mock_db):
    """DELETE /api/v1/media/{id} returns 204."""
    asset = _make_media_asset()
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=asset)
    mock_db.execute = AsyncMock(return_value=result)

    with patch("app.routers.media.delete_file", new_callable=AsyncMock):
        resp = await client.delete(f"/api/v1/media/{asset.id}")

    assert resp.status_code == 204


@pytest.mark.asyncio
async def test_serve_media_rejects_storage_path_escape(client, mock_db):
    """GET /api/v1/media/{id} returns 404 for invalid storage_path traversal."""
    asset = _make_media_asset(storage_path="../outside.txt")
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=asset)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.get(f"/api/v1/media/{asset.id}")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "File not found on disk"


@pytest.mark.asyncio
async def test_delete_media_not_found(client, mock_db):
    """DELETE /api/v1/media/{id} returns 404 if not found."""
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.delete(f"/api/v1/media/{uuid.uuid4()}")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Media Asset not found"
