"""Tests for the stickers router."""

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.models.media import MediaAsset, StickerPack, Sticker
from tests.conftest import USER_ID


PACK_ID = uuid.UUID("00000000-0000-0000-0000-000000000010")
STICKER_ID = uuid.UUID("00000000-0000-0000-0000-000000000011")
MEDIA_ASSET_ID = uuid.UUID("00000000-0000-0000-0000-000000000012")


def _make_pack(**overrides) -> StickerPack:
    defaults = dict(
        id=PACK_ID,
        user_id=USER_ID,
        name="Test Pack",
        cover_url=None,
        created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        updated_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )
    defaults.update(overrides)
    pack = StickerPack()
    for k, v in defaults.items():
        setattr(pack, k, v)
    return pack


def _make_sticker(**overrides) -> Sticker:
    defaults = dict(
        id=STICKER_ID,
        pack_id=PACK_ID,
        media_asset_id=MEDIA_ASSET_ID,
        tags="happy, smile, grin, joy",
        created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )
    defaults.update(overrides)
    sticker = Sticker()
    for k, v in defaults.items():
        setattr(sticker, k, v)
    return sticker


def _make_media_asset(**overrides) -> MediaAsset:
    defaults = dict(
        id=MEDIA_ASSET_ID,
        user_id=USER_ID,
        filename="sticker.png",
        storage_path="uploads/test/sticker.png",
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
async def test_create_pack(client, mock_db):
    """POST /api/v1/stickers/packs creates a sticker pack."""

    def _refresh_side_effect(obj):
        obj.id = PACK_ID
        obj.name = "My Pack"
        obj.cover_url = None
        obj.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        obj.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)

    mock_db.refresh = AsyncMock(side_effect=_refresh_side_effect)

    resp = await client.post("/api/v1/stickers/packs", json={"name": "My Pack"})

    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "My Pack"


@pytest.mark.asyncio
async def test_list_packs(client, mock_db):
    """GET /api/v1/stickers/packs returns list of packs."""
    packs = [_make_pack()]
    result = MagicMock()
    result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=packs)))
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.get("/api/v1/stickers/packs")

    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["name"] == "Test Pack"


@pytest.mark.asyncio
async def test_update_pack_name(client, mock_db):
    """PATCH /api/v1/stickers/packs/{id} updates pack name."""
    pack = _make_pack(name="Old Pack")
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=pack)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.patch(f"/api/v1/stickers/packs/{PACK_ID}", json={"name": "New Pack"})

    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "New Pack"


@pytest.mark.asyncio
async def test_get_pack_not_found(client, mock_db):
    """GET /api/v1/stickers/packs/{id} returns 404 if not found."""
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.get(f"/api/v1/stickers/packs/{uuid.uuid4()}")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Sticker Pack not found"


@pytest.mark.asyncio
async def test_delete_pack(client, mock_db):
    """DELETE /api/v1/stickers/packs/{id} returns 204."""
    pack = _make_pack()
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=pack)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.delete(f"/api/v1/stickers/packs/{PACK_ID}")

    assert resp.status_code == 204


@pytest.mark.asyncio
async def test_delete_sticker(client, mock_db):
    """DELETE /api/v1/stickers/stickers/{id} returns 204."""
    sticker = _make_sticker()
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=sticker)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.delete(f"/api/v1/stickers/stickers/{STICKER_ID}")

    assert resp.status_code == 204


@pytest.mark.asyncio
async def test_search_stickers(client, mock_db):
    """GET /api/v1/stickers/search?q=happy returns matching stickers."""
    stickers = [_make_sticker()]
    result = MagicMock()
    result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=stickers)))
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.get("/api/v1/stickers/search", params={"q": "happy"})

    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["tags"] == "happy, smile, grin, joy"


@pytest.mark.asyncio
async def test_add_sticker_rejects_large_media(client, mock_db):
    """POST /api/v1/stickers/packs/{id}/stickers 在媒体超过5MB时返回 413。"""
    pack = _make_pack()
    large_asset = _make_media_asset(file_size=6 * 1024 * 1024)

    result_pack = MagicMock()
    result_pack.scalar_one_or_none = MagicMock(return_value=pack)
    result_asset = MagicMock()
    result_asset.scalar_one_or_none = MagicMock(return_value=large_asset)
    mock_db.execute = AsyncMock(side_effect=[result_pack, result_asset])

    resp = await client.post(f"/api/v1/stickers/packs/{PACK_ID}/stickers", json={
        "media_asset_id": str(MEDIA_ASSET_ID),
        "tags": "big, sticker",
    })

    assert resp.status_code == 413
    assert "5MB" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_auto_tag_sticker(client, mock_db):
    """POST /api/v1/stickers/auto-tag returns AI-generated tags."""
    asset = _make_media_asset(mime_type="image/png")

    result_asset = MagicMock()
    result_asset.scalar_one_or_none = MagicMock(return_value=asset)
    mock_db.execute = AsyncMock(return_value=result_asset)

    with patch("app.routers.stickers.auto_tag_sticker", new_callable=AsyncMock) as mock_auto:
        mock_auto.return_value = ["happy", "cat", "cute"]
        resp = await client.post("/api/v1/stickers/auto-tag", json={
            "media_asset_id": str(MEDIA_ASSET_ID),
            "locale": "zh-CN",
        })

    assert resp.status_code == 200
    data = resp.json()
    assert data["tags"] == ["happy", "cat", "cute"]


@pytest.mark.asyncio
async def test_auto_tag_rejects_non_image(client, mock_db):
    """POST /api/v1/stickers/auto-tag returns 400 for non-image media."""
    asset = _make_media_asset(mime_type="video/mp4")

    result_asset = MagicMock()
    result_asset.scalar_one_or_none = MagicMock(return_value=asset)
    mock_db.execute = AsyncMock(return_value=result_asset)

    resp = await client.post("/api/v1/stickers/auto-tag", json={
        "media_asset_id": str(MEDIA_ASSET_ID),
        "locale": "en",
    })

    assert resp.status_code == 400
    assert "not an image" in resp.json()["detail"]
