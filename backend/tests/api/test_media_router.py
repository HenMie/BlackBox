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
async def test_list_media_candidate_write_shadow_compare_returns_python_truth_when_parity_matches(
    client,
    mock_db,
):
    """Candidate write shadows Rust MediaAsset list while keeping Python response truth."""
    assets = [_make_media_asset(), _make_media_asset(id=uuid.uuid4(), filename="other.jpg")]
    result = MagicMock()
    result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=assets)))
    mock_db.execute = AsyncMock(return_value=result)
    rust_assets = [
        {
            "id": str(asset.id),
            "user_id": str(asset.user_id),
            "filename": asset.filename,
            "storage_path": asset.storage_path,
            "mime_type": asset.mime_type,
            "file_size": asset.file_size,
            "checksum": asset.checksum,
            "width": asset.width,
            "height": asset.height,
            "created_at": asset.created_at.isoformat().replace("+00:00", "Z"),
        }
        for asset in assets
    ]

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


@pytest.mark.asyncio
async def test_list_media_skips_shadow_compare_when_candidate_write_disabled(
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
async def test_list_media_candidate_write_shadow_compare_surfaces_mismatch(
    client,
    mock_db,
):
    asset = _make_media_asset()
    result = MagicMock()
    result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=[asset])))
    mock_db.execute = AsyncMock(return_value=result)
    rust_asset = {
        "id": str(asset.id),
        "user_id": str(asset.user_id),
        "filename": "different.png",
        "storage_path": asset.storage_path,
        "mime_type": asset.mime_type,
        "file_size": asset.file_size,
        "checksum": asset.checksum,
        "width": asset.width,
        "height": asset.height,
        "created_at": asset.created_at.isoformat().replace("+00:00", "Z"),
    }

    with patch("app.routers.media.rust_candidate_write_enabled", return_value=True), \
         patch("app.routers.media.logger.warning") as mock_warning, \
         patch(
             "app.routers.media.list_media_assets_for_candidate_runtime",
             new_callable=AsyncMock,
             return_value=[rust_asset],
         ):
        resp = await client.get("/api/v1/media")

    assert resp.status_code == 502
    public_detail = resp.json()["detail"]
    assert public_detail == {
        "message": "Rust media list shadow mismatch",
        "reason_code": "rust_shadow_mismatch",
        "mismatch_count": 1,
        "mismatched_fields_truncated": False,
    }
    shadow_event = mock_warning.call_args.kwargs["extra"]["shadow_event"]
    assert shadow_event["event_name"] == "media_list_shadow_compare_failed"
    assert shadow_event["public_detail"] == public_detail
    assert shadow_event["internal_detail"] == {
        "message": "Rust media list shadow mismatch",
        "reason_code": "rust_shadow_mismatch",
        "mismatch_count": 1,
        "mismatched_fields_truncated": False,
        "mismatched_fields": [
            {
                "path": "[0].filename",
                "python": "test.png",
                "rust": "different.png",
            }
        ],
    }


@pytest.mark.asyncio
async def test_list_media_candidate_write_shadow_compare_surfaces_transport_error(
    client,
    mock_db,
):
    from app.services.rust_candidate_write import CandidateWriteClientError

    asset = _make_media_asset()
    result = MagicMock()
    result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=[asset])))
    mock_db.execute = AsyncMock(return_value=result)

    with patch("app.routers.media.rust_candidate_write_enabled", return_value=True), \
         patch("app.routers.media.logger.warning") as mock_warning, \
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
    public_detail = resp.json()["detail"]
    assert public_detail == {
        "message": "Rust media list shadow read failed",
        "reason_code": "rust_shadow_read_error",
    }
    shadow_event = mock_warning.call_args.kwargs["extra"]["shadow_event"]
    assert shadow_event["public_detail"] == public_detail
    assert shadow_event["internal_detail"] == {
        "message": "Rust media list shadow read failed",
        "reason_code": "rust_shadow_read_error",
        "rust_status_code": 502,
        "rust_error": "Rust media asset list failed",
    }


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
async def test_serve_media_candidate_write_shadow_compare_returns_python_file_when_parity_matches(
    client,
    mock_db,
    tmp_path,
):
    """Candidate write shadows Rust lookup while serving the Python DB asset file."""
    asset = _make_media_asset(storage_path="uploads/python-truth/test.png")
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=asset)
    mock_db.execute = AsyncMock(return_value=result)
    file_path = tmp_path / "test.png"
    file_path.write_bytes(b"python-file")
    rust_asset = {
        "id": str(asset.id),
        "user_id": str(asset.user_id),
        "filename": asset.filename,
        "storage_path": asset.storage_path,
        "mime_type": asset.mime_type,
        "file_size": asset.file_size,
        "checksum": asset.checksum,
        "width": asset.width,
        "height": asset.height,
        "created_at": asset.created_at.isoformat().replace("+00:00", "Z"),
    }

    with patch("app.routers.media.rust_candidate_write_enabled", return_value=True), \
         patch(
             "app.routers.media.lookup_media_asset_for_candidate_runtime",
             new_callable=AsyncMock,
             return_value=rust_asset,
         ) as mock_rust_lookup, \
         patch("app.routers.media.resolve_storage_path", return_value=file_path) as mock_resolve:
        resp = await client.get(f"/api/v1/media/{asset.id}")

    assert resp.status_code == 200
    assert resp.content == b"python-file"
    mock_rust_lookup.assert_awaited_once_with(asset_id=asset.id)
    mock_resolve.assert_called_once_with("uploads/python-truth/test.png")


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
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=asset)
    mock_db.execute = AsyncMock(return_value=result)

    with patch("app.routers.media.rust_candidate_write_enabled", return_value=True), \
         patch(
             "app.routers.media.delete_media_upload_for_candidate_runtime",
             new_callable=AsyncMock,
             return_value=True,
         ) as mock_rust_delete, \
         patch("app.routers.media.delete_file", new_callable=AsyncMock) as mock_delete:
        resp = await client.delete(f"/api/v1/media/{asset.id}")

    assert resp.status_code == 204
    mock_rust_delete.assert_awaited_once_with(
        user_id=USER_ID,
        asset_id=asset.id,
        storage_path="uploads/rust/test.png",
    )
    mock_delete.assert_not_awaited()
    mock_db.delete.assert_not_awaited()
    mock_db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_delete_media_candidate_write_error_returns_502_without_db_delete(
    client,
    mock_db,
):
    from app.services.rust_candidate_write import CandidateWriteClientError

    asset = _make_media_asset(storage_path="uploads/rust/test.png")
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=asset)
    mock_db.execute = AsyncMock(return_value=result)

    with patch("app.routers.media.rust_candidate_write_enabled", return_value=True), \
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
    mock_db.delete.assert_not_awaited()
    mock_db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_delete_media_candidate_write_missing_rust_asset_delete_returns_502_without_python_delete(
    client,
    mock_db,
):
    asset = _make_media_asset(storage_path="uploads/rust/test.png")
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=asset)
    mock_db.execute = AsyncMock(return_value=result)

    with patch("app.routers.media.rust_candidate_write_enabled", return_value=True), \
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
    mock_db.delete.assert_not_awaited()
    mock_db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_delete_media_candidate_write_not_found_stops_before_rust_delete(client, mock_db):
    """Candidate write delete still starts from Python's DB ownership gate."""
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    with patch("app.routers.media.rust_candidate_write_enabled", return_value=True), \
         patch(
             "app.routers.media.delete_media_upload_for_candidate_runtime",
             new_callable=AsyncMock,
         ) as mock_rust_delete, \
         patch("app.routers.media.delete_file", new_callable=AsyncMock) as mock_delete:
        resp = await client.delete(f"/api/v1/media/{uuid.uuid4()}")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Media Asset not found"
    mock_rust_delete.assert_not_awaited()
    mock_delete.assert_not_awaited()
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
    asset = _make_media_asset(storage_path="uploads/rust/test.png")
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=asset)
    mock_db.execute = AsyncMock(return_value=result)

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
             return_value=asset.id,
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
    mock_db.execute.assert_awaited_once()


@pytest.mark.asyncio
async def test_upload_file_candidate_write_upload_composite_missing_asset_returns_502(
    client,
    mock_db,
):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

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
             return_value=uuid.UUID("00000000-0000-0000-0000-000000000077"),
         ), \
         patch("app.routers.media.save_file", new_callable=AsyncMock) as mock_save:
        mock_read.return_value = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100

        resp = await client.post(
            "/api/v1/media/upload",
            files={"file": ("test.png", b"\x89PNG\r\n\x1a\n" + b"\x00" * 100, "image/png")},
        )

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust media upload created asset was not visible to Python"
    mock_save.assert_not_awaited()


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
async def test_serve_media_candidate_write_shadow_compare_mismatch_returns_502_before_file_lookup(
    client,
    mock_db,
):
    asset = _make_media_asset()
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=asset)
    mock_db.execute = AsyncMock(return_value=result)
    rust_asset = {
        "id": str(asset.id),
        "user_id": str(asset.user_id),
        "filename": asset.filename,
        "storage_path": asset.storage_path,
        "mime_type": "image/jpeg",
        "file_size": asset.file_size,
        "checksum": asset.checksum,
        "width": asset.width,
        "height": asset.height,
        "created_at": asset.created_at.isoformat().replace("+00:00", "Z"),
    }

    with patch("app.routers.media.rust_candidate_write_enabled", return_value=True), \
         patch("app.routers.media.logger.warning") as mock_warning, \
         patch(
             "app.routers.media.lookup_media_asset_for_candidate_runtime",
             new_callable=AsyncMock,
             return_value=rust_asset,
         ) as mock_rust_lookup, \
         patch("app.routers.media.resolve_storage_path") as mock_resolve:
        resp = await client.get(f"/api/v1/media/{asset.id}")

    assert resp.status_code == 502
    public_detail = resp.json()["detail"]
    assert public_detail == {
        "message": "Rust media lookup shadow mismatch",
        "reason_code": "rust_shadow_mismatch",
        "mismatch_count": 1,
        "mismatched_fields_truncated": False,
    }
    mock_rust_lookup.assert_awaited_once_with(asset_id=asset.id)
    mock_resolve.assert_not_called()
    shadow_event = mock_warning.call_args.kwargs["extra"]["shadow_event"]
    assert shadow_event["event_name"] == "media_lookup_shadow_compare_failed"
    assert shadow_event["public_detail"] == public_detail
    assert shadow_event["internal_detail"] == {
        "message": "Rust media lookup shadow mismatch",
        "reason_code": "rust_shadow_mismatch",
        "mismatch_count": 1,
        "mismatched_fields_truncated": False,
        "mismatched_fields": [
            {
                "path": "mime_type",
                "python": "image/png",
                "rust": "image/jpeg",
            }
        ],
    }


@pytest.mark.asyncio
async def test_serve_media_candidate_write_shadow_compare_accepts_null_not_found_as_mismatch(
    client,
    mock_db,
):
    asset = _make_media_asset()
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=asset)
    mock_db.execute = AsyncMock(return_value=result)

    with patch("app.routers.media.rust_candidate_write_enabled", return_value=True), \
         patch(
             "app.routers.media.lookup_media_asset_for_candidate_runtime",
             new_callable=AsyncMock,
             return_value=None,
         ) as mock_rust_lookup, \
         patch("app.routers.media.resolve_storage_path") as mock_resolve:
        resp = await client.get(f"/api/v1/media/{asset.id}")

    assert resp.status_code == 502
    assert resp.json()["detail"] == {
        "message": "Rust media lookup shadow mismatch",
        "reason_code": "rust_shadow_mismatch",
        "mismatch_count": 1,
        "mismatched_fields_truncated": False,
    }
    mock_rust_lookup.assert_awaited_once_with(asset_id=asset.id)
    mock_resolve.assert_not_called()


@pytest.mark.asyncio
async def test_serve_media_candidate_write_shadow_compare_transport_error_returns_502(
    client,
    mock_db,
):
    from app.services.rust_candidate_write import CandidateWriteClientError

    asset = _make_media_asset()
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=asset)
    mock_db.execute = AsyncMock(return_value=result)

    with patch("app.routers.media.rust_candidate_write_enabled", return_value=True), \
         patch("app.routers.media.logger.warning") as mock_warning, \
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
    public_detail = resp.json()["detail"]
    assert public_detail == {
        "message": "Rust media lookup shadow read failed",
        "reason_code": "rust_shadow_read_error",
    }
    mock_resolve.assert_not_called()
    shadow_event = mock_warning.call_args.kwargs["extra"]["shadow_event"]
    assert shadow_event["public_detail"] == public_detail
    assert shadow_event["internal_detail"] == {
        "message": "Rust media lookup shadow read failed",
        "reason_code": "rust_shadow_read_error",
        "rust_status_code": 502,
        "rust_error": "Rust media asset lookup failed",
    }
