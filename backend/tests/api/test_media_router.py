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


def _make_rust_media_asset(asset: MediaAsset | None = None, **overrides) -> dict[str, object]:
    source = asset or _make_media_asset()
    payload: dict[str, object] = {
        "id": str(source.id),
        "user_id": str(source.user_id),
        "filename": source.filename,
        "storage_path": source.storage_path,
        "mime_type": source.mime_type,
        "file_size": source.file_size,
        "checksum": source.checksum,
        "width": source.width,
        "height": source.height,
        "created_at": source.created_at.isoformat().replace("+00:00", "Z"),
    }
    payload.update(overrides)
    return payload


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
async def test_list_media_candidate_write_returns_rust_truth_without_python_db_read(
    client,
    mock_db,
):
    """Candidate write delegates media list truth to Rust below route-family handoff."""
    assets = [_make_media_asset(), _make_media_asset(id=uuid.uuid4(), filename="other.jpg")]
    mock_db.execute = AsyncMock()
    rust_assets = [_make_rust_media_asset(asset) for asset in assets]

    with patch("app.routers.media.rust_candidate_write_enabled", return_value=True), \
         patch(
             "app.routers.media.list_media_assets_for_candidate_runtime",
             new_callable=AsyncMock,
             return_value=rust_assets,
         ) as mock_rust_list:
        resp = await client.get("/api/v1/media")

    assert resp.status_code == 200
    assert [item["id"] for item in resp.json()] == [str(asset.id) for asset in assets]
    mock_rust_list.assert_awaited_once_with(user_id=USER_ID)
    mock_db.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_list_media_keeps_python_truth_when_candidate_write_disabled(
    client,
    mock_db,
):
    assets = [_make_media_asset()]
    result = MagicMock()
    result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=assets)))
    mock_db.execute = AsyncMock(return_value=result)

    with patch("app.routers.media.rust_candidate_write_enabled", return_value=False), \
         patch(
             "app.routers.media.list_media_assets_for_candidate_runtime",
             new_callable=AsyncMock,
         ) as mock_rust_list:
        resp = await client.get("/api/v1/media")

    assert resp.status_code == 200
    mock_rust_list.assert_not_awaited()


@pytest.mark.asyncio
async def test_list_media_candidate_write_owner_mismatch_returns_502_without_python_db_read(
    client,
    mock_db,
):
    asset = _make_media_asset(user_id=uuid.UUID("00000000-0000-0000-0000-000000000099"))
    mock_db.execute = AsyncMock()
    rust_asset = _make_rust_media_asset(asset)

    with patch("app.routers.media.rust_candidate_write_enabled", return_value=True), \
         patch(
             "app.routers.media.list_media_assets_for_candidate_runtime",
             new_callable=AsyncMock,
             return_value=[rust_asset],
         ):
        resp = await client.get("/api/v1/media")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust media list returned asset owner mismatch"
    mock_db.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_list_media_candidate_write_transport_error_returns_502_without_python_db_read(
    client,
    mock_db,
):
    from app.services.rust_candidate_write import CandidateWriteClientError

    mock_db.execute = AsyncMock()

    with patch("app.routers.media.rust_candidate_write_enabled", return_value=True), \
         patch(
             "app.routers.media.list_media_assets_for_candidate_runtime",
             new_callable=AsyncMock,
             side_effect=CandidateWriteClientError(
                 "boom",
                 status_code=502,
                 body={"error": "Rust media asset list failed"},
             ),
         ):
        resp = await client.get("/api/v1/media")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust media asset list failed"
    mock_db.execute.assert_not_awaited()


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
         patch("app.routers.media.build_storage_path_for_runtime", new_callable=AsyncMock) as mock_path, \
         patch("app.routers.media.save_file", new_callable=AsyncMock):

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
async def test_upload_candidate_write_keeps_python_mime_validation_before_rust_composite(
    client,
    mock_db,
):
    """Candidate write still depends on Python byte-level MIME/extension validation."""

    with patch("app.routers.media.read_upload", new_callable=AsyncMock) as mock_read, \
         patch(
             "app.routers.media.validate_mime_type",
             side_effect=ValueError("File type not allowed: .exe"),
         ) as mock_validate, \
         patch("app.routers.media.rust_candidate_write_enabled", return_value=True), \
         patch("app.routers.media.build_storage_path_for_runtime", new_callable=AsyncMock) as mock_path, \
         patch("app.routers.media.create_media_upload_for_candidate_runtime", new_callable=AsyncMock) as mock_rust_upload:

        mock_read.return_value = b"MZ" + b"\x00" * 100

        resp = await client.post(
            "/api/v1/media/upload",
            files={"file": ("evil.exe", b"MZ" + b"\x00" * 100, "application/octet-stream")},
        )

    assert resp.status_code == 422
    assert resp.json()["detail"] == "File type not allowed: .exe"
    mock_validate.assert_called_once()
    mock_path.assert_not_awaited()
    mock_rust_upload.assert_not_awaited()
    mock_db.add.assert_not_called()


@pytest.mark.asyncio
async def test_serve_media_candidate_write_uses_rust_lookup_metadata_without_python_db_read(
    client,
    mock_db,
    tmp_path,
):
    """Candidate write serves from Rust MediaAsset lookup metadata before route-family cutover."""
    asset = _make_media_asset(storage_path="uploads/rust-truth/test.png")
    file_path = tmp_path / "test.png"
    file_path.write_bytes(b"rust-file")
    rust_asset = _make_rust_media_asset(asset)

    with patch("app.routers.media.rust_candidate_write_enabled", return_value=True), \
         patch(
             "app.routers.media.lookup_media_asset_for_candidate_runtime",
             new_callable=AsyncMock,
             return_value=rust_asset,
         ) as mock_rust_lookup, \
         patch(
             "app.routers.media.probe_file_visibility_for_candidate_runtime",
             new_callable=AsyncMock,
             return_value={
                 "storage_path": "uploads/rust-truth/test.png",
                 "exists": True,
                 "is_file": True,
                 "byte_size": 9,
             },
         ) as mock_visibility, \
         patch("app.routers.media.resolve_storage_path", return_value=file_path) as mock_resolve:
        resp = await client.get(f"/api/v1/media/{asset.id}")

    assert resp.status_code == 200
    assert resp.content == b"rust-file"
    mock_rust_lookup.assert_awaited_once_with(asset_id=asset.id)
    mock_visibility.assert_awaited_once_with("uploads/rust-truth/test.png")
    mock_resolve.assert_called_once_with("uploads/rust-truth/test.png")
    mock_db.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_delete_media(client, mock_db):
    """DELETE /api/v1/media/{id} returns 204."""
    asset = _make_media_asset()
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=asset)
    mock_db.execute = AsyncMock(return_value=result)

    with patch("app.routers.media.rust_candidate_write_enabled", return_value=False), \
         patch("app.routers.media.delete_file", new_callable=AsyncMock) as mock_delete, \
         patch("app.routers.media.delete_media_upload_for_candidate_runtime", new_callable=AsyncMock) as mock_rust_delete:
        resp = await client.delete(f"/api/v1/media/{asset.id}")

    assert resp.status_code == 204
    mock_delete.assert_awaited_once_with(asset.storage_path)
    mock_rust_delete.assert_not_awaited()


@pytest.mark.asyncio
async def test_delete_media_candidate_write_uses_rust_upload_delete_composite_without_python_file_or_db_delete(
    client,
    mock_db,
):
    asset = _make_media_asset(storage_path="uploads/rust/test.png")

    with patch("app.routers.media.rust_candidate_write_enabled", return_value=True), \
         patch(
             "app.routers.media.lookup_media_asset_for_candidate_runtime",
             new_callable=AsyncMock,
             return_value=_make_rust_media_asset(asset),
         ) as mock_rust_lookup, \
         patch(
             "app.routers.media.delete_media_upload_for_candidate_runtime",
             new_callable=AsyncMock,
             return_value=True,
         ) as mock_rust_delete, \
         patch("app.routers.media.delete_file", new_callable=AsyncMock) as mock_delete:
        resp = await client.delete(f"/api/v1/media/{asset.id}")

    assert resp.status_code == 204
    mock_rust_lookup.assert_awaited_once_with(asset_id=asset.id)
    mock_rust_delete.assert_awaited_once_with(
        user_id=USER_ID,
        asset_id=asset.id,
        storage_path="uploads/rust/test.png",
    )
    mock_delete.assert_not_awaited()
    mock_db.execute.assert_not_awaited()
    mock_db.delete.assert_not_awaited()
    mock_db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_delete_media_candidate_write_error_returns_502_without_db_delete(
    client,
    mock_db,
):
    from app.services.rust_candidate_write import CandidateWriteClientError

    asset = _make_media_asset(storage_path="uploads/rust/test.png")

    with patch("app.routers.media.rust_candidate_write_enabled", return_value=True), \
         patch(
             "app.routers.media.lookup_media_asset_for_candidate_runtime",
             new_callable=AsyncMock,
             return_value=_make_rust_media_asset(asset),
         ), \
         patch(
             "app.routers.media.delete_media_upload_for_candidate_runtime",
             new_callable=AsyncMock,
             side_effect=CandidateWriteClientError(
                 "Rust media upload delete response validation failed",
                 status_code=502,
                 body={"error": "Rust media upload delete response validation failed"},
             ),
         ), \
         patch("app.routers.media.delete_file", new_callable=AsyncMock) as mock_delete:
        resp = await client.delete(f"/api/v1/media/{asset.id}")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust media upload delete response validation failed"
    mock_delete.assert_not_awaited()
    mock_db.execute.assert_not_awaited()
    mock_db.delete.assert_not_awaited()
    mock_db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_delete_media_candidate_write_missing_rust_asset_delete_returns_502_without_python_delete(
    client,
    mock_db,
):
    asset = _make_media_asset(storage_path="uploads/rust/test.png")

    with patch("app.routers.media.rust_candidate_write_enabled", return_value=True), \
         patch(
             "app.routers.media.lookup_media_asset_for_candidate_runtime",
             new_callable=AsyncMock,
             return_value=_make_rust_media_asset(asset),
         ), \
         patch(
             "app.routers.media.delete_media_upload_for_candidate_runtime",
             new_callable=AsyncMock,
             return_value=False,
         ), \
         patch("app.routers.media.delete_file", new_callable=AsyncMock) as mock_delete:
        resp = await client.delete(f"/api/v1/media/{asset.id}")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust media upload delete did not delete visible asset"
    mock_delete.assert_not_awaited()
    mock_db.execute.assert_not_awaited()
    mock_db.delete.assert_not_awaited()
    mock_db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_delete_media_candidate_write_missing_rust_lookup_stops_before_rust_delete(
    client,
    mock_db,
):
    """Candidate write delete uses Rust lookup as the ownership gate."""
    media_id = uuid.uuid4()

    with patch("app.routers.media.rust_candidate_write_enabled", return_value=True), \
         patch(
             "app.routers.media.lookup_media_asset_for_candidate_runtime",
             new_callable=AsyncMock,
             return_value=None,
         ) as mock_rust_lookup, \
         patch(
             "app.routers.media.delete_media_upload_for_candidate_runtime",
             new_callable=AsyncMock,
         ) as mock_rust_delete, \
         patch("app.routers.media.delete_file", new_callable=AsyncMock) as mock_delete:
        resp = await client.delete(f"/api/v1/media/{media_id}")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Media Asset not found"
    mock_rust_lookup.assert_awaited_once_with(asset_id=media_id)
    mock_rust_delete.assert_not_awaited()
    mock_delete.assert_not_awaited()
    mock_db.execute.assert_not_awaited()
    mock_db.delete.assert_not_awaited()
    mock_db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_delete_media_candidate_write_user_mismatch_stops_before_rust_delete(
    client,
    mock_db,
):
    """Rust lookup must still enforce owner isolation before composite delete."""
    asset = _make_media_asset(
        user_id=uuid.UUID("00000000-0000-0000-0000-000000000099"),
        storage_path="uploads/rust/other-user.png",
    )

    with patch("app.routers.media.rust_candidate_write_enabled", return_value=True), \
         patch(
             "app.routers.media.lookup_media_asset_for_candidate_runtime",
             new_callable=AsyncMock,
             return_value=_make_rust_media_asset(asset),
         ) as mock_rust_lookup, \
         patch(
             "app.routers.media.delete_media_upload_for_candidate_runtime",
             new_callable=AsyncMock,
         ) as mock_rust_delete, \
         patch("app.routers.media.delete_file", new_callable=AsyncMock) as mock_delete:
        resp = await client.delete(f"/api/v1/media/{asset.id}")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Media Asset not found"
    mock_rust_lookup.assert_awaited_once_with(asset_id=asset.id)
    mock_rust_delete.assert_not_awaited()
    mock_delete.assert_not_awaited()
    mock_db.execute.assert_not_awaited()
    mock_db.delete.assert_not_awaited()
    mock_db.commit.assert_not_awaited()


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


@pytest.mark.asyncio
async def test_upload_file_python_fallback_materialized_path_saves_file_and_writes_db(
    client,
    mock_db,
):
    """When Rust upload ownership is disabled, Python still saves the file and writes DB."""
    asset = _make_media_asset(storage_path="uploads/rust/test.png")

    def _refresh_side_effect(obj):
        obj.id = asset.id
        obj.filename = "test.png"
        obj.storage_path = "uploads/rust/test.png"
        obj.mime_type = "image/png"
        obj.file_size = 108
        obj.checksum = "abc123"
        obj.width = 100
        obj.height = 100
        obj.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)

    mock_db.refresh = AsyncMock(side_effect=_refresh_side_effect)

    with patch("app.routers.media.read_upload", new_callable=AsyncMock) as mock_read, \
         patch("app.routers.media.validate_mime_type", return_value="image/png"), \
         patch("app.routers.media.compute_checksum", return_value="abc123"), \
         patch("app.routers.media.get_image_dimensions", return_value=(100, 100)), \
         patch(
             "app.routers.media.build_storage_path_for_runtime",
             new_callable=AsyncMock,
             return_value="uploads/rust/test.png",
         ) as mock_path, \
         patch("app.routers.media.rust_candidate_write_enabled", return_value=False), \
         patch("app.routers.media.save_file", new_callable=AsyncMock) as mock_save:
        mock_read.return_value = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100

        resp = await client.post(
            "/api/v1/media/upload",
            files={"file": ("test.png", b"\x89PNG\r\n\x1a\n" + b"\x00" * 100, "image/png")},
        )

    assert resp.status_code == 201
    mock_path.assert_awaited_once_with(USER_ID, "test.png", "image/png")
    mock_save.assert_awaited_once_with("uploads/rust/test.png", b"\x89PNG\r\n\x1a\n" + b"\x00" * 100)
    mock_db.add.assert_called_once()
    mock_db.commit.assert_awaited_once()
    saved_asset = mock_db.add.call_args.args[0]
    assert saved_asset.storage_path == "uploads/rust/test.png"


@pytest.mark.asyncio
async def test_upload_file_candidate_write_upload_composite_creates_asset_without_python_file_or_db_write(
    client,
    mock_db,
):
    """Candidate write delegates user-upload file + MediaAsset creation to Rust."""
    asset = _make_media_asset(storage_path="uploads/rust/test.png", file_size=108)

    with patch("app.routers.media.read_upload", new_callable=AsyncMock) as mock_read, \
         patch("app.routers.media.validate_mime_type", return_value="image/png"), \
         patch("app.routers.media.compute_checksum", return_value="abc123"), \
         patch("app.routers.media.get_image_dimensions", return_value=(100, 100)), \
         patch(
             "app.routers.media.build_storage_path_for_runtime",
             new_callable=AsyncMock,
             return_value="uploads/rust/test.png",
         ) as mock_path, \
         patch("app.routers.media.rust_candidate_write_enabled", return_value=True), \
         patch(
             "app.routers.media.create_media_upload_for_candidate_runtime",
             new_callable=AsyncMock,
             return_value=asset,
         ) as mock_upload, \
         patch("app.routers.media.save_file", new_callable=AsyncMock) as mock_save, \
         patch("app.routers.media.delete_file", new_callable=AsyncMock) as mock_delete:
        mock_read.return_value = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100

        resp = await client.post(
            "/api/v1/media/upload",
            files={"file": ("test.png", b"\x89PNG\r\n\x1a\n" + b"\x00" * 100, "image/png")},
        )

    assert resp.status_code == 201
    data = resp.json()
    assert data["id"] == str(asset.id)
    assert data["filename"] == "test.png"
    mock_path.assert_awaited_once_with(USER_ID, "test.png", "image/png")
    mock_upload.assert_awaited_once_with(
        user_id=USER_ID,
        filename="test.png",
        storage_path="uploads/rust/test.png",
        mime_type="image/png",
        file_size=108,
        checksum="abc123",
        width=100,
        height=100,
        data=b"\x89PNG\r\n\x1a\n" + b"\x00" * 100,
    )
    mock_save.assert_not_awaited()
    mock_delete.assert_not_awaited()
    mock_db.add.assert_not_called()
    mock_db.commit.assert_not_awaited()
    mock_db.refresh.assert_not_awaited()
    mock_db.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_upload_file_candidate_write_upload_composite_owner_mismatch_returns_502(
    client,
    mock_db,
):
    asset = _make_media_asset(
        user_id=uuid.UUID("00000000-0000-0000-0000-000000000099"),
        storage_path="uploads/rust/test.png",
    )

    with patch("app.routers.media.read_upload", new_callable=AsyncMock) as mock_read, \
         patch("app.routers.media.validate_mime_type", return_value="image/png"), \
         patch("app.routers.media.compute_checksum", return_value="abc123"), \
         patch("app.routers.media.get_image_dimensions", return_value=(100, 100)), \
         patch(
             "app.routers.media.build_storage_path_for_runtime",
             new_callable=AsyncMock,
             return_value="uploads/rust/test.png",
         ), \
         patch("app.routers.media.rust_candidate_write_enabled", return_value=True), \
         patch(
             "app.routers.media.create_media_upload_for_candidate_runtime",
             new_callable=AsyncMock,
             return_value=asset,
         ), \
         patch("app.routers.media.save_file", new_callable=AsyncMock) as mock_save:
        mock_read.return_value = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100

        resp = await client.post(
            "/api/v1/media/upload",
            files={"file": ("test.png", b"\x89PNG\r\n\x1a\n" + b"\x00" * 100, "image/png")},
        )

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust media upload created asset owner mismatch"
    mock_save.assert_not_awaited()
    mock_db.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_upload_file_candidate_write_upload_composite_nil_asset_id_returns_502(
    client,
    mock_db,
):
    asset = _make_media_asset(id=uuid.UUID("00000000-0000-0000-0000-000000000000"))

    with patch("app.routers.media.read_upload", new_callable=AsyncMock) as mock_read, \
         patch("app.routers.media.validate_mime_type", return_value="image/png"), \
         patch("app.routers.media.compute_checksum", return_value="abc123"), \
         patch("app.routers.media.get_image_dimensions", return_value=(100, 100)), \
         patch(
             "app.routers.media.build_storage_path_for_runtime",
             new_callable=AsyncMock,
             return_value="uploads/test.png",
         ), \
         patch("app.routers.media.rust_candidate_write_enabled", return_value=True), \
         patch(
             "app.routers.media.create_media_upload_for_candidate_runtime",
             new_callable=AsyncMock,
             return_value=asset,
         ), \
         patch("app.routers.media.save_file", new_callable=AsyncMock) as mock_save:
        mock_read.return_value = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100

        resp = await client.post(
            "/api/v1/media/upload",
            files={"file": ("test.png", b"\x89PNG\r\n\x1a\n" + b"\x00" * 100, "image/png")},
        )

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust media upload created nil asset id"
    mock_save.assert_not_awaited()
    mock_db.add.assert_not_called()
    mock_db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_upload_file_candidate_write_upload_composite_storage_path_mismatch_returns_502(
    client,
    mock_db,
):
    asset = _make_media_asset(storage_path="uploads/rust/drift.png", file_size=108)

    with patch("app.routers.media.read_upload", new_callable=AsyncMock) as mock_read, \
         patch("app.routers.media.validate_mime_type", return_value="image/png"), \
         patch("app.routers.media.compute_checksum", return_value="abc123"), \
         patch("app.routers.media.get_image_dimensions", return_value=(100, 100)), \
         patch(
             "app.routers.media.build_storage_path_for_runtime",
             new_callable=AsyncMock,
             return_value="uploads/rust/test.png",
         ), \
         patch("app.routers.media.rust_candidate_write_enabled", return_value=True), \
         patch(
             "app.routers.media.create_media_upload_for_candidate_runtime",
             new_callable=AsyncMock,
             return_value=asset,
         ), \
         patch("app.routers.media.save_file", new_callable=AsyncMock) as mock_save:
        mock_read.return_value = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100

        resp = await client.post(
            "/api/v1/media/upload",
            files={"file": ("test.png", b"\x89PNG\r\n\x1a\n" + b"\x00" * 100, "image/png")},
        )

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust media upload created asset metadata mismatch"
    mock_save.assert_not_awaited()
    mock_db.add.assert_not_called()
    mock_db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_upload_file_candidate_write_upload_composite_error_returns_502_without_python_fallback(
    client,
    mock_db,
):
    from app.services.rust_candidate_write import CandidateWriteClientError

    with patch("app.routers.media.read_upload", new_callable=AsyncMock) as mock_read, \
         patch("app.routers.media.validate_mime_type", return_value="image/png"), \
         patch("app.routers.media.compute_checksum", return_value="abc123"), \
         patch("app.routers.media.get_image_dimensions", return_value=(100, 100)), \
         patch(
             "app.routers.media.build_storage_path_for_runtime",
             new_callable=AsyncMock,
             return_value="uploads/rust/test.png",
         ), \
         patch("app.routers.media.rust_candidate_write_enabled", return_value=True), \
         patch(
             "app.routers.media.create_media_upload_for_candidate_runtime",
             new_callable=AsyncMock,
             side_effect=CandidateWriteClientError(
                 "Rust media upload create response validation failed",
                 status_code=502,
                 body={"error": "Rust media upload create response validation failed"},
             ),
         ), \
         patch("app.routers.media.save_file", new_callable=AsyncMock) as mock_save:
        mock_read.return_value = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100

        resp = await client.post(
            "/api/v1/media/upload",
            files={"file": ("test.png", b"\x89PNG\r\n\x1a\n" + b"\x00" * 100, "image/png")},
        )

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust media upload create response validation failed"
    mock_save.assert_not_awaited()
    mock_db.add.assert_not_called()
    mock_db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_upload_file_candidate_write_path_error_returns_502_without_python_file_or_db_write(
    client,
    mock_db,
):
    from app.services.rust_candidate_write import CandidateWriteClientError

    with patch("app.routers.media.read_upload", new_callable=AsyncMock) as mock_read, \
         patch("app.routers.media.validate_mime_type", return_value="image/png"), \
         patch("app.routers.media.compute_checksum", return_value="abc123"), \
         patch("app.routers.media.get_image_dimensions", return_value=(100, 100)), \
         patch(
             "app.routers.media.build_storage_path_for_runtime",
             new_callable=AsyncMock,
             side_effect=CandidateWriteClientError(
                 "Rust media storage-path response validation failed",
                 status_code=502,
                 body={"error": "Rust media storage-path response validation failed"},
             ),
         ), \
         patch("app.routers.media.save_file", new_callable=AsyncMock) as mock_save:
        mock_read.return_value = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100

        resp = await client.post(
            "/api/v1/media/upload",
            files={"file": ("test.png", b"\x89PNG\r\n\x1a\n" + b"\x00" * 100, "image/png")},
        )

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust media storage-path response validation failed"
    mock_save.assert_not_awaited()
    mock_db.add.assert_not_called()
    mock_db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_serve_media_candidate_write_missing_rust_visibility_returns_404_before_file_lookup(
    client,
    mock_db,
):
    asset = _make_media_asset(storage_path="uploads/rust-missing/test.png")

    with patch("app.routers.media.rust_candidate_write_enabled", return_value=True), \
         patch(
             "app.routers.media.lookup_media_asset_for_candidate_runtime",
             new_callable=AsyncMock,
             return_value=_make_rust_media_asset(asset),
         ) as mock_rust_lookup, \
         patch(
             "app.routers.media.probe_file_visibility_for_candidate_runtime",
             new_callable=AsyncMock,
             return_value={
                 "storage_path": "uploads/rust-missing/test.png",
                 "exists": False,
                 "is_file": False,
                 "byte_size": None,
             },
         ) as mock_visibility, \
         patch("app.routers.media.resolve_storage_path") as mock_resolve:
        resp = await client.get(f"/api/v1/media/{asset.id}")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "File not found on disk"
    mock_rust_lookup.assert_awaited_once_with(asset_id=asset.id)
    mock_visibility.assert_awaited_once_with("uploads/rust-missing/test.png")
    mock_resolve.assert_not_called()
    mock_db.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_serve_media_candidate_write_visibility_path_mismatch_returns_502(
    client,
    mock_db,
):
    asset = _make_media_asset(storage_path="uploads/rust/test.png")

    with patch("app.routers.media.rust_candidate_write_enabled", return_value=True), \
         patch(
             "app.routers.media.lookup_media_asset_for_candidate_runtime",
             new_callable=AsyncMock,
             return_value=_make_rust_media_asset(asset),
         ), \
         patch(
             "app.routers.media.probe_file_visibility_for_candidate_runtime",
             new_callable=AsyncMock,
             return_value={
                 "storage_path": "uploads/rust/other.png",
                 "exists": True,
                 "is_file": True,
                 "byte_size": 10,
             },
         ), \
         patch("app.routers.media.resolve_storage_path") as mock_resolve:
        resp = await client.get(f"/api/v1/media/{asset.id}")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust media visibility returned storage path mismatch"
    mock_resolve.assert_not_called()
    mock_db.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_serve_media_candidate_write_visibility_byte_size_mismatch_returns_502(
    client,
    mock_db,
    tmp_path,
):
    asset = _make_media_asset(storage_path="uploads/rust/test.png")
    file_path = tmp_path / "test.png"
    file_path.write_bytes(b"rust-file")

    with patch("app.routers.media.rust_candidate_write_enabled", return_value=True), \
         patch(
             "app.routers.media.lookup_media_asset_for_candidate_runtime",
             new_callable=AsyncMock,
             return_value=_make_rust_media_asset(asset),
         ) as mock_rust_lookup, \
         patch(
             "app.routers.media.probe_file_visibility_for_candidate_runtime",
             new_callable=AsyncMock,
             return_value={
                 "storage_path": "uploads/rust/test.png",
                 "exists": True,
                 "is_file": True,
                 "byte_size": 1,
             },
         ) as mock_visibility, \
         patch("app.routers.media.resolve_storage_path", return_value=file_path) as mock_resolve:
        resp = await client.get(f"/api/v1/media/{asset.id}")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust media visibility returned byte size mismatch"
    mock_rust_lookup.assert_awaited_once_with(asset_id=asset.id)
    mock_visibility.assert_awaited_once_with("uploads/rust/test.png")
    mock_resolve.assert_called_once_with("uploads/rust/test.png")
    mock_db.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_serve_media_candidate_write_missing_rust_lookup_returns_404_before_file_lookup(
    client,
    mock_db,
):
    asset = _make_media_asset()

    with patch("app.routers.media.rust_candidate_write_enabled", return_value=True), \
         patch(
             "app.routers.media.lookup_media_asset_for_candidate_runtime",
             new_callable=AsyncMock,
             return_value=None,
         ) as mock_rust_lookup, \
         patch("app.routers.media.resolve_storage_path") as mock_resolve:
        resp = await client.get(f"/api/v1/media/{asset.id}")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Media asset not found"
    mock_rust_lookup.assert_awaited_once_with(asset_id=asset.id)
    mock_resolve.assert_not_called()
    mock_db.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_serve_media_candidate_write_rejects_rust_storage_path_escape(
    client,
    mock_db,
):
    asset = _make_media_asset(storage_path="../outside.txt")

    from app.services.rust_candidate_write import CandidateWriteClientError

    with patch("app.routers.media.rust_candidate_write_enabled", return_value=True), \
         patch(
             "app.routers.media.lookup_media_asset_for_candidate_runtime",
             new_callable=AsyncMock,
             return_value=_make_rust_media_asset(asset),
         ) as mock_rust_lookup, \
         patch(
             "app.routers.media.probe_file_visibility_for_candidate_runtime",
             new_callable=AsyncMock,
             side_effect=CandidateWriteClientError(
                 "Invalid storage path",
                 status_code=422,
                 body={"error": "Invalid storage path"},
             ),
         ) as mock_visibility:
        resp = await client.get(f"/api/v1/media/{asset.id}")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "File not found on disk"
    mock_rust_lookup.assert_awaited_once_with(asset_id=asset.id)
    mock_visibility.assert_awaited_once_with("../outside.txt")
    mock_db.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_serve_media_candidate_write_transport_error_returns_502_without_python_db_read(
    client,
    mock_db,
):
    from app.services.rust_candidate_write import CandidateWriteClientError

    asset = _make_media_asset()

    with patch("app.routers.media.rust_candidate_write_enabled", return_value=True), \
         patch(
             "app.routers.media.lookup_media_asset_for_candidate_runtime",
             new_callable=AsyncMock,
             side_effect=CandidateWriteClientError(
                 "boom",
                 status_code=502,
                 body={"error": "Rust media asset lookup failed"},
             ),
         ), \
         patch("app.routers.media.resolve_storage_path") as mock_resolve:
        resp = await client.get(f"/api/v1/media/{asset.id}")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust media asset lookup failed"
    mock_resolve.assert_not_called()
    mock_db.execute.assert_not_awaited()
