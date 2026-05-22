"""Unit tests for app.services.media -- MIME validation, storage path, upload reading."""

import uuid
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.media import (
    validate_mime_type,
    validate_media_metadata,
    build_storage_path,
    read_upload,
    resolve_storage_path,
    _sanitize_filename,
    DANGEROUS_EXTENSIONS,
)

from tests.conftest import USER_ID


# ---------------------------------------------------------------------------
# _sanitize_filename
# ---------------------------------------------------------------------------

class TestSanitizeFilename:
    def test_basic_filename(self):
        assert _sanitize_filename("photo.jpg") == "photo.jpg"

    def test_strips_path(self):
        result = _sanitize_filename("some/path/photo.jpg")
        assert "/" not in result
        assert result == "photo.jpg"

    def test_replaces_unsafe_chars(self):
        result = _sanitize_filename("my file (1).jpg")
        assert " " not in result
        assert "(" not in result

    def test_empty_returns_unnamed(self):
        result = _sanitize_filename("")
        assert result == "unnamed"


# ---------------------------------------------------------------------------
# validate_mime_type
# ---------------------------------------------------------------------------

class TestValidateMimeType:
    def test_valid_image_allowed(self):
        """An image/png file should be allowed."""
        with patch("app.services.media._detect_mime_type", return_value="image/png"):
            result = validate_mime_type(b"\x89PNG\r\n\x1a\n" + b"\x00" * 100, "photo.png")
            assert result == "image/png"

    def test_dangerous_extension_rejected(self):
        """Files with dangerous extensions should be rejected regardless of content."""
        with patch("app.services.media._detect_mime_type", return_value="application/octet-stream"):
            with pytest.raises(ValueError, match="not allowed"):
                validate_mime_type(b"\x00" * 100, "evil.exe")

    def test_all_dangerous_extensions_rejected(self):
        for ext in DANGEROUS_EXTENSIONS:
            with patch("app.services.media._detect_mime_type", return_value="application/octet-stream"):
                with pytest.raises(ValueError):
                    validate_mime_type(b"\x00" * 100, f"file{ext}")

    def test_disallowed_mime_rejected(self):
        """A MIME type not in ALLOWED_MIME_PREFIXES should be rejected."""
        with patch("app.services.media._detect_mime_type", return_value="application/x-shellscript"):
            mock_settings = MagicMock()
            mock_settings.ALLOWED_MIME_PREFIXES = ["image/", "video/", "audio/"]
            with patch("app.services.media.settings", mock_settings):
                with pytest.raises(ValueError, match="not allowed"):
                    validate_mime_type(b"\x00" * 100, "script.sh")

    def test_pdf_allowed_when_configured(self):
        with patch("app.services.media._detect_mime_type", return_value="application/pdf"):
            mock_settings = MagicMock()
            mock_settings.ALLOWED_MIME_PREFIXES = ["image/", "application/pdf"]
            with patch("app.services.media.settings", mock_settings):
                result = validate_mime_type(b"%PDF-1.4" + b"\x00" * 100, "doc.pdf")
                assert result == "application/pdf"

    def test_missing_libmagic_raises_explicit_error(self):
        with patch("app.services.media._detect_mime_type", side_effect=RuntimeError("libmagic missing")):
            with pytest.raises(RuntimeError, match="libmagic missing"):
                validate_mime_type(b"\x00" * 100, "photo.png")

    def test_validate_media_metadata_reuses_python_dangerous_extension_rule(self):
        with pytest.raises(ValueError, match=r"File type not allowed: \.exe"):
            validate_media_metadata(
                filename="some/path/evil.EXE",
                detected_mime_type="image/png",
                allowed_mime_prefixes=["image/"],
            )

    def test_validate_media_metadata_reuses_python_allowed_mime_prefix_rule(self):
        with pytest.raises(ValueError, match="File type not allowed: application/x-shellscript"):
            validate_media_metadata(
                filename="photo.png",
                detected_mime_type="application/x-shellscript",
                allowed_mime_prefixes=["image/"],
            )

    def test_validate_media_metadata_accepts_configured_prefix_without_magic(self):
        validate_media_metadata(
            filename="doc.pdf",
            detected_mime_type="application/pdf",
            allowed_mime_prefixes=["image/", "application/pdf"],
        )

    def test_validate_media_metadata_preserves_explicit_empty_prefix_list(self):
        with pytest.raises(ValueError, match="File type not allowed: image/png"):
            validate_media_metadata(
                filename="photo.png",
                detected_mime_type="image/png",
                allowed_mime_prefixes=[],
            )


# ---------------------------------------------------------------------------
# build_storage_path
# ---------------------------------------------------------------------------

class TestBuildStoragePath:
    def test_path_starts_with_uploads(self):
        path = build_storage_path(USER_ID, "photo.jpg")
        assert path.startswith(f"uploads/{USER_ID}/")

    def test_path_contains_year_and_month(self):
        path = build_storage_path(USER_ID, "file.png")
        parts = path.split("/")
        # uploads / user_id / year / month / filename
        assert len(parts) == 5
        # Year should be 4 digits
        assert len(parts[2]) == 4
        assert parts[2].isdigit()
        # Month should be 2 digits
        assert len(parts[3]) == 2
        assert parts[3].isdigit()

    def test_filename_is_sanitized(self):
        path = build_storage_path(USER_ID, "evil/../../../etc/passwd")
        # Should not contain path traversal
        assert ".." not in path
        # The final filename part should be sanitized
        filename = path.split("/")[-1]
        assert "/" not in filename

    def test_filename_has_uuid_prefix(self):
        path = build_storage_path(USER_ID, "photo.jpg")
        filename = path.split("/")[-1]
        # Format: {8-hex-chars}_{sanitized_name}
        assert "_" in filename
        prefix = filename.split("_")[0]
        assert len(prefix) == 8

    def test_different_calls_produce_different_paths(self):
        p1 = build_storage_path(USER_ID, "a.jpg")
        p2 = build_storage_path(USER_ID, "a.jpg")
        # UUID prefix makes them unique
        assert p1 != p2


# ---------------------------------------------------------------------------
# resolve_storage_path
# ---------------------------------------------------------------------------

class TestResolveStoragePath:
    def test_resolve_storage_path_inside_root(self):
        mock_settings = MagicMock()
        mock_settings.STORAGE_PATH = "/tmp/blackbox-storage"
        with patch("app.services.media.settings", mock_settings):
            path = resolve_storage_path("uploads/user/file.png")
        assert path == (Path(mock_settings.STORAGE_PATH).resolve() / "uploads/user/file.png")

    def test_resolve_storage_path_rejects_escape(self):
        mock_settings = MagicMock()
        mock_settings.STORAGE_PATH = "/tmp/blackbox-storage"
        with patch("app.services.media.settings", mock_settings):
            with pytest.raises(ValueError, match="Invalid storage path"):
                resolve_storage_path("../etc/passwd")


# ---------------------------------------------------------------------------
# read_upload
# ---------------------------------------------------------------------------

class TestReadUpload:
    @pytest.mark.asyncio
    async def test_reads_file_within_limit(self):
        mock_upload = AsyncMock()
        mock_upload.read = AsyncMock(return_value=b"small file content")

        mock_settings = MagicMock()
        mock_settings.MAX_UPLOAD_SIZE_MB = 50

        with patch("app.services.media.settings", mock_settings):
            data = await read_upload(mock_upload)

        assert data == b"small file content"

    @pytest.mark.asyncio
    async def test_rejects_oversized_file(self):
        # Create data that exceeds 1MB limit
        large_data = b"x" * (2 * 1024 * 1024)  # 2MB
        mock_upload = AsyncMock()
        mock_upload.read = AsyncMock(return_value=large_data)

        mock_settings = MagicMock()
        mock_settings.MAX_UPLOAD_SIZE_MB = 1  # 1MB limit

        with patch("app.services.media.settings", mock_settings):
            with pytest.raises(ValueError, match="exceeds maximum size"):
                await read_upload(mock_upload)

    @pytest.mark.asyncio
    async def test_exact_limit_is_accepted(self):
        exact_data = b"x" * (1 * 1024 * 1024)  # exactly 1MB
        mock_upload = AsyncMock()
        mock_upload.read = AsyncMock(return_value=exact_data)

        mock_settings = MagicMock()
        mock_settings.MAX_UPLOAD_SIZE_MB = 1

        with patch("app.services.media.settings", mock_settings):
            data = await read_upload(mock_upload)

        assert len(data) == 1 * 1024 * 1024

    @pytest.mark.asyncio
    async def test_one_byte_over_limit_rejected(self):
        over_data = b"x" * (1 * 1024 * 1024 + 1)  # 1MB + 1 byte
        mock_upload = AsyncMock()
        mock_upload.read = AsyncMock(return_value=over_data)

        mock_settings = MagicMock()
        mock_settings.MAX_UPLOAD_SIZE_MB = 1

        with patch("app.services.media.settings", mock_settings):
            with pytest.raises(ValueError):
                await read_upload(mock_upload)

    @pytest.mark.asyncio
    async def test_empty_file_accepted(self):
        mock_upload = AsyncMock()
        mock_upload.read = AsyncMock(return_value=b"")

        mock_settings = MagicMock()
        mock_settings.MAX_UPLOAD_SIZE_MB = 50

        with patch("app.services.media.settings", mock_settings):
            data = await read_upload(mock_upload)

        assert data == b""


# ---------------------------------------------------------------------------
# build_storage_path_for_runtime
# ---------------------------------------------------------------------------

class TestBuildStoragePathForRuntime:
    @pytest.mark.asyncio
    async def test_candidate_write_disabled_uses_python_path_builder(self):
        from app.services import media as media_service

        with patch("app.services.media.rust_candidate_write_enabled", return_value=False), \
             patch("app.services.media.build_storage_path", return_value="uploads/python.png") as mock_build, \
             patch("app.services.media.materialize_candidate_media_storage_path", new_callable=AsyncMock) as mock_rust:
            path = await media_service.build_storage_path_for_runtime(USER_ID, "photo.png", "image/png")

        assert path == "uploads/python.png"
        mock_build.assert_called_once_with(USER_ID, "photo.png")
        mock_rust.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_candidate_write_enabled_uses_rust_path_materializer(self):
        from app.services import media as media_service

        with patch("app.services.media.rust_candidate_write_enabled", return_value=True), \
             patch(
                 "app.services.media.materialize_candidate_media_storage_path",
                 new_callable=AsyncMock,
                 return_value={"storage_path": f"uploads/{USER_ID}/2026/05/1234abcd_photo.png"},
             ) as mock_rust:
            path = await media_service.build_storage_path_for_runtime(USER_ID, "photo.png", "image/png")

        assert path == f"uploads/{USER_ID}/2026/05/1234abcd_photo.png"
        mock_rust.assert_awaited_once_with(
            user_id=USER_ID,
            filename="photo.png",
            detected_mime_type="image/png",
            allowed_mime_prefixes=list(media_service.settings.ALLOWED_MIME_PREFIXES),
        )

    @pytest.mark.asyncio
    async def test_candidate_write_enabled_rejects_missing_detected_mime_type(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        with patch("app.services.media.rust_candidate_write_enabled", return_value=True), \
             patch(
                 "app.services.media.materialize_candidate_media_storage_path",
                 new_callable=AsyncMock,
             ) as mock_rust:
            with pytest.raises(
                CandidateWriteClientError,
                match="missing detected mime type",
            ):
                await media_service.build_storage_path_for_runtime(USER_ID, "photo.png", None)

        mock_rust.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_candidate_write_invalid_payload_raises_explicit_error(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        with patch("app.services.media.rust_candidate_write_enabled", return_value=True), \
             patch(
                 "app.services.media.materialize_candidate_media_storage_path",
                 new_callable=AsyncMock,
                 return_value={"path": "uploads/rust/photo.png"},
             ):
            with pytest.raises(CandidateWriteClientError, match="storage-path response validation failed"):
                await media_service.build_storage_path_for_runtime(USER_ID, "photo.png", "image/png")

    @pytest.mark.asyncio
    async def test_candidate_write_rejects_cross_user_materialized_storage_path(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        other_user_id = uuid.UUID("00000000-0000-0000-0000-000000000099")
        with patch("app.services.media.rust_candidate_write_enabled", return_value=True), \
             patch(
                 "app.services.media.materialize_candidate_media_storage_path",
                 new_callable=AsyncMock,
                 return_value={
                     "storage_path": f"uploads/{other_user_id}/2026/05/photo.png",
                 },
        ):
            with pytest.raises(CandidateWriteClientError, match="storage-path response validation failed"):
                await media_service.build_storage_path_for_runtime(USER_ID, "photo.png", "image/png")

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "storage_path",
        [
            f"/uploads/{USER_ID}/2026/05/photo.png",
            f"uploads/{USER_ID}/../photo.png",
            f"uploads/{USER_ID}/./photo.png",
            f"uploads/{USER_ID}//photo.png",
            f"uploads/{USER_ID}/",
        ],
    )
    async def test_candidate_write_rejects_unsafe_materialized_storage_path(self, storage_path: str):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        with patch("app.services.media.rust_candidate_write_enabled", return_value=True), \
             patch(
                 "app.services.media.materialize_candidate_media_storage_path",
                 new_callable=AsyncMock,
                 return_value={"storage_path": storage_path},
             ):
            with pytest.raises(CandidateWriteClientError, match="storage-path response validation failed"):
                await media_service.build_storage_path_for_runtime(USER_ID, "photo.png", "image/png")

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "storage_path",
        [
            f"uploads/{USER_ID}/photo.png",
            f"uploads/{USER_ID}/2026/photo.png",
            f"uploads/{USER_ID}/year/05/photo.png",
            f"uploads/{USER_ID}/2026/5/photo.png",
            f"uploads/{USER_ID}/2026/00/photo.png",
            f"uploads/{USER_ID}/2026/13/photo.png",
            f"uploads/{USER_ID}/2026/05/nested/photo.png",
        ],
    )
    async def test_candidate_write_rejects_materialized_storage_path_shape_drift(self, storage_path: str):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        with patch("app.services.media.rust_candidate_write_enabled", return_value=True), \
             patch(
                 "app.services.media.materialize_candidate_media_storage_path",
                 new_callable=AsyncMock,
                 return_value={"storage_path": storage_path},
             ):
            with pytest.raises(CandidateWriteClientError, match="storage-path response validation failed"):
                await media_service.build_storage_path_for_runtime(USER_ID, "photo.png", "image/png")

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "storage_path",
        [
            f"uploads/{USER_ID}/2026/05/photo.png",
            f"uploads/{USER_ID}/2026/05/1234567_photo.png",
            f"uploads/{USER_ID}/2026/05/zzzzzzzz_photo.png",
            f"uploads/{USER_ID}/2026/05/12345678_other.png",
        ],
    )
    async def test_candidate_write_rejects_materialized_storage_filename_drift(self, storage_path: str):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        with patch("app.services.media.rust_candidate_write_enabled", return_value=True), \
             patch(
                 "app.services.media.materialize_candidate_media_storage_path",
                 new_callable=AsyncMock,
                 return_value={"storage_path": storage_path},
             ):
            with pytest.raises(CandidateWriteClientError, match="storage-path response validation failed"):
                await media_service.build_storage_path_for_runtime(USER_ID, "photo.png", "image/png")


class TestCandidateRuntimeFilePrimitives:
    @pytest.mark.asyncio
    async def test_write_file_for_candidate_runtime_validates_rust_payload(self):
        from app.services import media as media_service

        with patch(
            "app.services.media.write_candidate_media_file",
            new_callable=AsyncMock,
            return_value={"storage_path": "uploads/rust/photo.png", "bytes_written": 3},
        ) as mock_write:
            written = await media_service.write_file_for_candidate_runtime(
                "uploads/rust/photo.png",
                b"abc",
            )

        assert written == 3
        mock_write.assert_awaited_once_with(
            storage_path="uploads/rust/photo.png",
            content_bytes=[97, 98, 99],
        )

    @pytest.mark.asyncio
    async def test_write_file_for_candidate_runtime_rejects_invalid_payload(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        with patch(
            "app.services.media.write_candidate_media_file",
            new_callable=AsyncMock,
            return_value={"storage_path": "uploads/rust/photo.png", "written": 3},
        ):
            with pytest.raises(CandidateWriteClientError, match="media file write response validation failed"):
                await media_service.write_file_for_candidate_runtime("uploads/rust/photo.png", b"abc")

    @pytest.mark.asyncio
    async def test_write_file_for_candidate_runtime_rejects_storage_path_mismatch(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        with patch(
            "app.services.media.write_candidate_media_file",
            new_callable=AsyncMock,
            return_value={"storage_path": "uploads/other/photo.png", "bytes_written": 3},
        ):
            with pytest.raises(
                CandidateWriteClientError,
                match="media file write response validation failed",
            ):
                await media_service.write_file_for_candidate_runtime(
                    "uploads/rust/photo.png",
                    b"abc",
                )

    @pytest.mark.asyncio
    async def test_write_file_for_candidate_runtime_rejects_byte_count_mismatch(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        with patch(
            "app.services.media.write_candidate_media_file",
            new_callable=AsyncMock,
            return_value={"storage_path": "uploads/rust/photo.png", "bytes_written": 2},
        ):
            with pytest.raises(
                CandidateWriteClientError,
                match="media file write response validation failed",
            ):
                await media_service.write_file_for_candidate_runtime(
                    "uploads/rust/photo.png",
                    b"abc",
                )

    @pytest.mark.asyncio
    async def test_write_file_for_candidate_runtime_rejects_bool_byte_count(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        with patch(
            "app.services.media.write_candidate_media_file",
            new_callable=AsyncMock,
            return_value={"storage_path": "uploads/rust/photo.png", "bytes_written": True},
        ):
            with pytest.raises(
                CandidateWriteClientError,
                match="media file write response validation failed",
            ):
                await media_service.write_file_for_candidate_runtime(
                    "uploads/rust/photo.png",
                    b"\x00",
                )

    @pytest.mark.asyncio
    async def test_delete_file_for_candidate_runtime_validates_rust_payload(self):
        from app.services import media as media_service

        with patch(
            "app.services.media.delete_candidate_media_file",
            new_callable=AsyncMock,
            return_value={"storage_path": "uploads/rust/photo.png", "deleted": True},
        ) as mock_delete:
            deleted = await media_service.delete_file_for_candidate_runtime("uploads/rust/photo.png")

        assert deleted is True
        mock_delete.assert_awaited_once_with(storage_path="uploads/rust/photo.png")

    @pytest.mark.asyncio
    async def test_delete_file_for_candidate_runtime_rejects_storage_path_mismatch(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        with patch(
            "app.services.media.delete_candidate_media_file",
            new_callable=AsyncMock,
            return_value={"storage_path": "uploads/other/photo.png", "deleted": True},
        ):
            with pytest.raises(
                CandidateWriteClientError,
                match="media file delete response validation failed",
            ):
                await media_service.delete_file_for_candidate_runtime(
                    "uploads/rust/photo.png"
                )

    @pytest.mark.asyncio
    async def test_delete_file_for_candidate_runtime_rejects_bool_mismatch(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        with patch(
            "app.services.media.delete_candidate_media_file",
            new_callable=AsyncMock,
            return_value={"storage_path": "uploads/rust/photo.png", "deleted": "true"},
        ):
            with pytest.raises(
                CandidateWriteClientError,
                match="media file delete response validation failed",
            ):
                await media_service.delete_file_for_candidate_runtime(
                    "uploads/rust/photo.png"
                )


    @pytest.mark.asyncio
    async def test_probe_file_visibility_for_candidate_runtime_validates_rust_payload(self):
        from app.services import media as media_service

        with patch(
            "app.services.media.probe_candidate_media_file_visibility",
            new_callable=AsyncMock,
            return_value={
                "storage_path": "uploads/rust/photo.png",
                "exists": True,
                "is_file": True,
                "byte_size": 3,
            },
        ) as mock_probe:
            visibility = await media_service.probe_file_visibility_for_candidate_runtime(
                "uploads/rust/photo.png"
            )

        assert visibility == {
            "storage_path": "uploads/rust/photo.png",
            "exists": True,
            "is_file": True,
            "byte_size": 3,
        }
        mock_probe.assert_awaited_once_with(storage_path="uploads/rust/photo.png")

    @pytest.mark.asyncio
    async def test_probe_file_visibility_for_candidate_runtime_rejects_invalid_payload(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        with patch(
            "app.services.media.probe_candidate_media_file_visibility",
            new_callable=AsyncMock,
            return_value={
                "storage_path": "uploads/rust/photo.png",
                "exists": True,
                "is_file": False,
                "byte_size": 3,
            },
        ):
            with pytest.raises(
                CandidateWriteClientError,
                match="media file visibility response validation failed",
            ):
                await media_service.probe_file_visibility_for_candidate_runtime(
                    "uploads/rust/photo.png"
                )

    @pytest.mark.asyncio
    async def test_probe_file_visibility_for_candidate_runtime_rejects_storage_path_mismatch(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        with patch(
            "app.services.media.probe_candidate_media_file_visibility",
            new_callable=AsyncMock,
            return_value={
                "storage_path": "uploads/other/photo.png",
                "exists": True,
                "is_file": True,
                "byte_size": 3,
            },
        ):
            with pytest.raises(
                CandidateWriteClientError,
                match="media file visibility response validation failed",
            ):
                await media_service.probe_file_visibility_for_candidate_runtime(
                    "uploads/rust/photo.png"
                )

    @pytest.mark.asyncio
    async def test_probe_file_visibility_for_candidate_runtime_rejects_bool_mismatch(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        with patch(
            "app.services.media.probe_candidate_media_file_visibility",
            new_callable=AsyncMock,
            return_value={
                "storage_path": "uploads/rust/photo.png",
                "exists": "true",
                "is_file": True,
                "byte_size": 3,
            },
        ):
            with pytest.raises(
                CandidateWriteClientError,
                match="media file visibility response validation failed",
            ):
                await media_service.probe_file_visibility_for_candidate_runtime(
                    "uploads/rust/photo.png"
                )

        with patch(
            "app.services.media.probe_candidate_media_file_visibility",
            new_callable=AsyncMock,
            return_value={
                "storage_path": "uploads/rust/photo.png",
                "exists": True,
                "is_file": "true",
                "byte_size": 3,
            },
        ):
            with pytest.raises(
                CandidateWriteClientError,
                match="media file visibility response validation failed",
            ):
                await media_service.probe_file_visibility_for_candidate_runtime(
                    "uploads/rust/photo.png"
                )


    @pytest.mark.asyncio
    async def test_probe_file_visibility_for_candidate_runtime_rejects_bool_byte_size(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        with patch(
            "app.services.media.probe_candidate_media_file_visibility",
            new_callable=AsyncMock,
            return_value={
                "storage_path": "uploads/rust/photo.png",
                "exists": True,
                "is_file": True,
                "byte_size": True,
            },
        ):
            with pytest.raises(
                CandidateWriteClientError,
                match="media file visibility response validation failed",
            ):
                await media_service.probe_file_visibility_for_candidate_runtime(
                    "uploads/rust/photo.png"
                )

    @pytest.mark.asyncio
    async def test_probe_file_visibility_for_candidate_runtime_rejects_missing_byte_size_for_existing_file(
        self,
    ):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        with patch(
            "app.services.media.probe_candidate_media_file_visibility",
            new_callable=AsyncMock,
            return_value={
                "storage_path": "uploads/rust/photo.png",
                "exists": True,
                "is_file": True,
                "byte_size": None,
            },
        ):
            with pytest.raises(
                CandidateWriteClientError,
                match="media file visibility response validation failed",
            ):
                await media_service.probe_file_visibility_for_candidate_runtime(
                    "uploads/rust/photo.png"
                )

    @pytest.mark.asyncio
    async def test_create_media_asset_for_candidate_runtime_validates_rust_payload(self):
        from app.services import media as media_service

        asset_id = uuid.UUID("00000000-0000-0000-0000-000000000077")
        with patch(
            "app.services.media.create_candidate_media_asset",
            new_callable=AsyncMock,
            return_value={
                "id": str(asset_id),
                "user_id": str(USER_ID),
                "filename": "photo.png",
                "storage_path": "uploads/rust/photo.png",
                "mime_type": "image/png",
                "file_size": 3,
                "checksum": "abc123",
                "width": 1,
                "height": 2,
                "created_at": "2026-01-01T00:00:00Z",
            },
        ) as mock_create:
            created_id = await media_service.create_media_asset_for_candidate_runtime(
                user_id=USER_ID,
                filename="photo.png",
                storage_path="uploads/rust/photo.png",
                mime_type="image/png",
                file_size=3,
                checksum="abc123",
                width=1,
                height=2,
            )

        assert created_id == asset_id
        mock_create.assert_awaited_once_with(
            user_id=USER_ID,
            filename="photo.png",
            storage_path="uploads/rust/photo.png",
            mime_type="image/png",
            file_size=3,
            checksum="abc123",
            width=1,
            height=2,
        )

    @pytest.mark.asyncio
    async def test_create_media_asset_for_candidate_runtime_rejects_invalid_payload(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        with patch(
            "app.services.media.create_candidate_media_asset",
            new_callable=AsyncMock,
            return_value={"id": "not-a-uuid"},
        ):
            with pytest.raises(CandidateWriteClientError, match="media asset create response validation failed"):
                await media_service.create_media_asset_for_candidate_runtime(
                    user_id=USER_ID,
                    filename="photo.png",
                    storage_path="uploads/rust/photo.png",
                    mime_type="image/png",
                    file_size=3,
                    checksum="abc123",
                )

    @pytest.mark.asyncio
    async def test_create_media_asset_for_candidate_runtime_rejects_response_mismatch(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        asset_id = uuid.UUID("00000000-0000-0000-0000-000000000077")
        with patch(
            "app.services.media.create_candidate_media_asset",
            new_callable=AsyncMock,
            return_value={
                "id": str(asset_id),
                "user_id": str(USER_ID),
                "filename": "photo.png",
                "storage_path": "uploads/other/photo.png",
                "mime_type": "image/png",
                "file_size": 3,
                "checksum": "abc123",
                "width": 1,
                "height": 2,
                "created_at": "2026-01-01T00:00:00Z",
            },
        ):
            with pytest.raises(
                CandidateWriteClientError,
                match="media asset create response validation failed",
            ):
                await media_service.create_media_asset_for_candidate_runtime(
                    user_id=USER_ID,
                    filename="photo.png",
                    storage_path="uploads/rust/photo.png",
                    mime_type="image/png",
                    file_size=3,
                    checksum="abc123",
                    width=1,
                    height=2,
                )

    @pytest.mark.asyncio
    async def test_create_media_asset_for_candidate_runtime_rejects_bool_numeric_metadata(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        asset_id = uuid.UUID("00000000-0000-0000-0000-000000000077")
        base_payload = {
            "id": str(asset_id),
            "user_id": str(USER_ID),
            "filename": "photo.png",
            "storage_path": "uploads/rust/photo.png",
            "mime_type": "image/png",
            "file_size": 3,
            "checksum": "abc123",
            "width": 1,
            "height": 2,
            "created_at": "2026-01-01T00:00:00Z",
        }
        cases = [
            ({"file_size": True}, {"file_size": 1, "width": 1, "height": 2}),
            ({"width": True}, {"file_size": 3, "width": 1, "height": 2}),
            ({"height": False}, {"file_size": 3, "width": 1, "height": 0}),
        ]

        for payload_override, call_override in cases:
            payload = base_payload | payload_override
            with patch(
                "app.services.media.create_candidate_media_asset",
                new_callable=AsyncMock,
                return_value=payload,
            ):
                with pytest.raises(
                    CandidateWriteClientError,
                    match="media asset create response validation failed",
                ):
                    await media_service.create_media_asset_for_candidate_runtime(
                        user_id=USER_ID,
                        filename="photo.png",
                        storage_path="uploads/rust/photo.png",
                        mime_type="image/png",
                        checksum="abc123",
                        **call_override,
                    )


    @pytest.mark.asyncio
    async def test_delete_media_asset_for_candidate_runtime_validates_rust_payload(self):
        from app.services import media as media_service

        asset_id = uuid.UUID("00000000-0000-0000-0000-000000000077")
        with patch(
            "app.services.media.delete_candidate_media_asset",
            new_callable=AsyncMock,
            return_value={
                "asset_id": str(asset_id),
                "storage_path": "uploads/rust/photo.png",
                "asset_deleted": True,
            },
        ) as mock_delete:
            deleted = await media_service.delete_media_asset_for_candidate_runtime(
                user_id=USER_ID,
                asset_id=asset_id,
                storage_path="uploads/rust/photo.png",
            )

        assert deleted is True
        mock_delete.assert_awaited_once_with(
            user_id=USER_ID,
            asset_id=asset_id,
            storage_path="uploads/rust/photo.png",
        )

    @pytest.mark.asyncio
    async def test_delete_media_asset_for_candidate_runtime_rejects_invalid_payload(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        asset_id = uuid.UUID("00000000-0000-0000-0000-000000000077")
        with patch(
            "app.services.media.delete_candidate_media_asset",
            new_callable=AsyncMock,
            return_value={"asset_id": "not-a-uuid", "storage_path": "uploads/rust/photo.png", "asset_deleted": True},
        ):
            with pytest.raises(CandidateWriteClientError, match="media asset delete response validation failed"):
                await media_service.delete_media_asset_for_candidate_runtime(
                    user_id=USER_ID,
                    asset_id=asset_id,
                    storage_path="uploads/rust/photo.png",
                )


    @pytest.mark.asyncio
    async def test_delete_media_asset_for_candidate_runtime_rejects_bool_mismatch(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        asset_id = uuid.UUID("00000000-0000-0000-0000-000000000077")
        with patch(
            "app.services.media.delete_candidate_media_asset",
            new_callable=AsyncMock,
            return_value={
                "asset_id": str(asset_id),
                "storage_path": "uploads/rust/photo.png",
                "asset_deleted": "true",
            },
        ):
            with pytest.raises(
                CandidateWriteClientError,
                match="media asset delete response validation failed",
            ):
                await media_service.delete_media_asset_for_candidate_runtime(
                    user_id=USER_ID,
                    asset_id=asset_id,
                    storage_path="uploads/rust/photo.png",
                )


    @pytest.mark.asyncio
    async def test_delete_media_asset_for_candidate_runtime_rejects_nil_asset_id(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        asset_id = uuid.UUID("00000000-0000-0000-0000-000000000000")
        with patch(
            "app.services.media.delete_candidate_media_asset",
            new_callable=AsyncMock,
            return_value={
                "asset_id": str(asset_id),
                "storage_path": "uploads/rust/photo.png",
                "asset_deleted": True,
            },
        ):
            with pytest.raises(
                CandidateWriteClientError,
                match="media asset delete response validation failed",
            ):
                await media_service.delete_media_asset_for_candidate_runtime(
                    user_id=USER_ID,
                    asset_id=asset_id,
                    storage_path="uploads/rust/photo.png",
                )

    @pytest.mark.asyncio
    async def test_delete_media_asset_for_candidate_runtime_rejects_response_mismatch(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        asset_id = uuid.UUID("00000000-0000-0000-0000-000000000077")
        with patch(
            "app.services.media.delete_candidate_media_asset",
            new_callable=AsyncMock,
            return_value={
                "asset_id": str(asset_id),
                "storage_path": "uploads/other/photo.png",
                "asset_deleted": True,
            },
        ):
            with pytest.raises(
                CandidateWriteClientError,
                match="media asset delete response validation failed",
            ):
                await media_service.delete_media_asset_for_candidate_runtime(
                    user_id=USER_ID,
                    asset_id=asset_id,
                    storage_path="uploads/rust/photo.png",
                )

    @pytest.mark.asyncio
    async def test_list_media_assets_for_candidate_runtime_validates_rust_payload(self):
        from app.services import media as media_service

        asset_id = uuid.UUID("00000000-0000-0000-0000-000000000077")
        with patch(
            "app.services.media.list_candidate_media_assets",
            new_callable=AsyncMock,
            return_value={
                "assets": [
                    {
                        "id": str(asset_id),
                        "user_id": str(USER_ID),
                        "filename": "photo.png",
                        "storage_path": "uploads/rust/photo.png",
                        "mime_type": "image/png",
                        "file_size": 3,
                        "checksum": "abc123",
                        "width": 1,
                        "height": 2,
                        "created_at": "2026-01-01T00:00:00Z",
                    }
                ]
            },
        ) as mock_list:
            assets = await media_service.list_media_assets_for_candidate_runtime(
                user_id=USER_ID
            )

        assert assets[0]["id"] == str(asset_id)
        mock_list.assert_awaited_once_with(user_id=USER_ID)

    @pytest.mark.asyncio
    async def test_list_media_assets_for_candidate_runtime_rejects_invalid_payload(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        with patch(
            "app.services.media.list_candidate_media_assets",
            new_callable=AsyncMock,
            return_value={"assets": ["not-an-object"]},
        ):
            with pytest.raises(
                CandidateWriteClientError,
                match="media asset list response validation failed",
            ):
                await media_service.list_media_assets_for_candidate_runtime(user_id=USER_ID)

    @pytest.mark.asyncio
    async def test_list_media_assets_for_candidate_runtime_rejects_owner_mismatch(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        asset_id = uuid.UUID("00000000-0000-0000-0000-000000000077")
        other_user_id = uuid.UUID("00000000-0000-0000-0000-000000000099")
        with patch(
            "app.services.media.list_candidate_media_assets",
            new_callable=AsyncMock,
            return_value={
                "assets": [
                    {
                        "id": str(asset_id),
                        "user_id": str(other_user_id),
                        "filename": "photo.png",
                        "storage_path": "uploads/rust/photo.png",
                        "mime_type": "image/png",
                        "file_size": 3,
                        "checksum": "abc123",
                        "width": 1,
                        "height": 2,
                        "created_at": "2026-01-01T00:00:00Z",
                    }
                ]
            },
        ):
            with pytest.raises(
                CandidateWriteClientError,
                match="media list returned asset owner mismatch",
            ):
                await media_service.list_media_assets_for_candidate_runtime(user_id=USER_ID)

    @pytest.mark.asyncio
    async def test_lookup_media_asset_for_candidate_runtime_validates_rust_payload(self):
        from app.services import media as media_service

        asset_id = uuid.UUID("00000000-0000-0000-0000-000000000077")
        with patch(
            "app.services.media.lookup_candidate_media_asset",
            new_callable=AsyncMock,
            return_value={
                "id": str(asset_id),
                "user_id": str(USER_ID),
                "filename": "photo.png",
                "storage_path": "uploads/rust/photo.png",
                "mime_type": "image/png",
                "file_size": 3,
                "checksum": "abc123",
                "width": 1,
                "height": 2,
                "created_at": "2026-01-01T00:00:00Z",
            },
        ) as mock_lookup:
            asset = await media_service.lookup_media_asset_for_candidate_runtime(
                asset_id=asset_id
            )

        assert asset is not None
        assert asset["id"] == str(asset_id)
        mock_lookup.assert_awaited_once_with(asset_id=asset_id)

    @pytest.mark.asyncio
    async def test_lookup_media_asset_for_candidate_runtime_accepts_null_not_found(self):
        from app.services import media as media_service

        asset_id = uuid.UUID("00000000-0000-0000-0000-000000000077")
        with patch(
            "app.services.media.lookup_candidate_media_asset",
            new_callable=AsyncMock,
            return_value=None,
        ):
            asset = await media_service.lookup_media_asset_for_candidate_runtime(
                asset_id=asset_id
            )

        assert asset is None

    @pytest.mark.asyncio
    async def test_lookup_media_asset_for_candidate_runtime_rejects_invalid_payload(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        asset_id = uuid.UUID("00000000-0000-0000-0000-000000000077")
        with patch(
            "app.services.media.lookup_candidate_media_asset",
            new_callable=AsyncMock,
            return_value={"id": "not-a-uuid"},
        ):
            with pytest.raises(
                CandidateWriteClientError,
                match="media asset lookup response validation failed",
            ):
                await media_service.lookup_media_asset_for_candidate_runtime(
                    asset_id=asset_id
                )

    @pytest.mark.asyncio
    async def test_lookup_media_asset_for_candidate_runtime_rejects_id_mismatch(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        requested_asset_id = uuid.UUID("00000000-0000-0000-0000-000000000077")
        returned_asset_id = uuid.UUID("00000000-0000-0000-0000-000000000078")
        with patch(
            "app.services.media.lookup_candidate_media_asset",
            new_callable=AsyncMock,
            return_value={
                "id": str(returned_asset_id),
                "user_id": str(USER_ID),
                "filename": "photo.png",
                "storage_path": "uploads/rust/photo.png",
                "mime_type": "image/png",
                "file_size": 3,
                "checksum": "abc123",
                "width": 1,
                "height": 2,
                "created_at": "2026-01-01T00:00:00Z",
            },
        ):
            with pytest.raises(
                CandidateWriteClientError,
                match="media asset lookup response validation failed",
            ):
                await media_service.lookup_media_asset_for_candidate_runtime(
                    asset_id=requested_asset_id
                )


    @pytest.mark.asyncio
    async def test_validate_media_upload_public_route_candidate_for_candidate_runtime_validates_payload(self):
        from app.services import media as media_service

        with patch(
            "app.services.media.validate_candidate_media_upload_public_route_candidate",
            new_callable=AsyncMock,
            return_value={
                "user_id": str(USER_ID),
                "storage_path": "uploads/rust/photo.png",
                "mime_type": "image/png",
                "public_route_candidate_valid": True,
            },
        ) as mock_validate:
            valid = await media_service.validate_media_upload_public_route_candidate_for_candidate_runtime(
                user_id=USER_ID,
                filename="photo.png",
                storage_path="uploads/rust/photo.png",
                mime_type="image/png",
                file_size=8,
                checksum="abc123",
                width=1,
                height=2,
                data=b"\x89PNG\r\n\x1a\n",
            )

        assert valid is True
        mock_validate.assert_awaited_once_with(
            user_id=USER_ID,
            filename="photo.png",
            storage_path="uploads/rust/photo.png",
            mime_type="image/png",
            allowed_mime_prefixes=list(media_service.settings.ALLOWED_MIME_PREFIXES),
            file_size=8,
            checksum="abc123",
            width=1,
            height=2,
            content_bytes=[137, 80, 78, 71, 13, 10, 26, 10],
        )

    @pytest.mark.asyncio
    async def test_validate_media_upload_public_route_candidate_for_candidate_runtime_returns_false_when_rust_rejects_public_route_candidate(self):
        from app.services import media as media_service

        with patch(
            "app.services.media.validate_candidate_media_upload_public_route_candidate",
            new_callable=AsyncMock,
            return_value={
                "user_id": str(USER_ID),
                "storage_path": "uploads/rust/photo.png",
                "mime_type": "image/png",
                "public_route_candidate_valid": False,
            },
        ):
            valid = await media_service.validate_media_upload_public_route_candidate_for_candidate_runtime(
                user_id=USER_ID,
                filename="photo.png",
                storage_path="uploads/rust/photo.png",
                mime_type="image/png",
                file_size=8,
                checksum="abc123",
                data=b"\x89PNG\r\n\x1a\n",
            )

        assert valid is False

    @pytest.mark.asyncio
    async def test_validate_media_upload_public_route_candidate_for_candidate_runtime_rejects_invalid_payload(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        with patch(
            "app.services.media.validate_candidate_media_upload_public_route_candidate",
            new_callable=AsyncMock,
            return_value={
                "user_id": "not-a-uuid",
                "storage_path": "uploads/rust/photo.png",
                "mime_type": "image/png",
                "public_route_candidate_valid": True,
            },
        ):
            with pytest.raises(
                CandidateWriteClientError,
                match="media upload public-route candidate validation response failed",
            ):
                await media_service.validate_media_upload_public_route_candidate_for_candidate_runtime(
                    user_id=USER_ID,
                    filename="photo.png",
                    storage_path="uploads/rust/photo.png",
                    mime_type="image/png",
                    file_size=8,
                    checksum="abc123",
                    data=b"\x89PNG\r\n\x1a\n",
                )

    @pytest.mark.asyncio
    async def test_validate_media_upload_public_route_candidate_rejects_bool_mismatch(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        with patch(
            "app.services.media.validate_candidate_media_upload_public_route_candidate",
            new_callable=AsyncMock,
            return_value={
                "user_id": str(USER_ID),
                "storage_path": "uploads/rust/photo.png",
                "mime_type": "image/png",
                "public_route_candidate_valid": "false",
            },
        ):
            with pytest.raises(
                CandidateWriteClientError,
                match="media upload public-route candidate validation response failed",
            ):
                await media_service.validate_media_upload_public_route_candidate_for_candidate_runtime(
                    user_id=USER_ID,
                    filename="photo.png",
                    storage_path="uploads/rust/photo.png",
                    mime_type="image/png",
                    file_size=8,
                    checksum="abc123",
                    data=b"\x89PNG\r\n\x1a\n",
                )

    @pytest.mark.asyncio
    async def test_validate_media_upload_public_route_candidate_rejects_response_mismatch(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        with patch(
            "app.services.media.validate_candidate_media_upload_public_route_candidate",
            new_callable=AsyncMock,
            return_value={
                "user_id": str(USER_ID),
                "storage_path": "uploads/other/photo.png",
                "mime_type": "image/png",
                "public_route_candidate_valid": True,
            },
        ):
            with pytest.raises(
                CandidateWriteClientError,
                match="media upload public-route candidate validation response failed",
            ):
                await media_service.validate_media_upload_public_route_candidate_for_candidate_runtime(
                    user_id=USER_ID,
                    filename="photo.png",
                    storage_path="uploads/rust/photo.png",
                    mime_type="image/png",
                    file_size=8,
                    checksum="abc123",
                    data=b"\x89PNG\r\n\x1a\n",
                )

    @pytest.mark.asyncio
    async def test_create_media_upload_for_candidate_runtime_validates_rust_payload(self):
        from app.services import media as media_service

        asset_id = uuid.UUID("00000000-0000-0000-0000-000000000077")
        with patch(
            "app.services.media.create_candidate_media_upload",
            new_callable=AsyncMock,
            return_value={
                "asset": {
                    "id": str(asset_id),
                    "user_id": str(USER_ID),
                    "filename": "photo.png",
                    "storage_path": "uploads/rust/photo.png",
                    "mime_type": "image/png",
                    "file_size": 3,
                    "checksum": "abc123",
                    "width": 1,
                    "height": 2,
                    "created_at": "2026-01-01T00:00:00Z",
                },
                "bytes_written": 3,
                "rollback_on_db_failure": True,
            },
        ) as mock_create:
            created = await media_service.create_media_upload_for_candidate_runtime(
                user_id=USER_ID,
                filename="photo.png",
                storage_path="uploads/rust/photo.png",
                mime_type="image/png",
                file_size=3,
                checksum="abc123",
                width=1,
                height=2,
                data=b"abc",
            )

        assert created.id == asset_id
        assert created.user_id == USER_ID
        assert created.filename == "photo.png"
        assert created.storage_path == "uploads/rust/photo.png"
        assert created.mime_type == "image/png"
        assert created.file_size == 3
        assert created.checksum == "abc123"
        assert created.width == 1
        assert created.height == 2
        assert created.created_at == datetime(2026, 1, 1, tzinfo=timezone.utc)
        mock_create.assert_awaited_once_with(
            user_id=USER_ID,
            filename="photo.png",
            storage_path="uploads/rust/photo.png",
            mime_type="image/png",
            allowed_mime_prefixes=list(media_service.settings.ALLOWED_MIME_PREFIXES),
            file_size=3,
            checksum="abc123",
            width=1,
            height=2,
            content_bytes=[97, 98, 99],
        )

    @pytest.mark.asyncio
    async def test_create_media_upload_for_candidate_runtime_rejects_invalid_payload(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        with patch(
            "app.services.media.create_candidate_media_upload",
            new_callable=AsyncMock,
            return_value={"asset": {"id": "not-a-uuid"}, "bytes_written": 3, "rollback_on_db_failure": True},
        ):
            with pytest.raises(CandidateWriteClientError, match="media upload create response validation failed"):
                await media_service.create_media_upload_for_candidate_runtime(
                    user_id=USER_ID,
                    filename="photo.png",
                    storage_path="uploads/rust/photo.png",
                    mime_type="image/png",
                    file_size=3,
                    checksum="abc123",
                    width=1,
                    height=2,
                    data=b"abc",
                )

    @pytest.mark.asyncio
    async def test_create_media_upload_for_candidate_runtime_rejects_response_mismatch(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        asset_id = uuid.UUID("00000000-0000-0000-0000-000000000077")
        with patch(
            "app.services.media.create_candidate_media_upload",
            new_callable=AsyncMock,
            return_value={
                "asset": {
                    "id": str(asset_id),
                    "user_id": str(USER_ID),
                    "filename": "photo.png",
                    "storage_path": "uploads/other/photo.png",
                    "mime_type": "image/png",
                    "file_size": 3,
                    "checksum": "abc123",
                    "width": 1,
                    "height": 2,
                    "created_at": "2026-01-01T00:00:00Z",
                },
                "bytes_written": 3,
                "rollback_on_db_failure": True,
            },
        ):
            with pytest.raises(
                CandidateWriteClientError,
                match="media upload create response validation failed",
            ):
                await media_service.create_media_upload_for_candidate_runtime(
                    user_id=USER_ID,
                    filename="photo.png",
                    storage_path="uploads/rust/photo.png",
                    mime_type="image/png",
                    file_size=3,
                    checksum="abc123",
                    width=1,
                    height=2,
                    data=b"abc",
                )

    @pytest.mark.asyncio
    async def test_create_media_upload_for_candidate_runtime_rejects_written_size_mismatch(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        asset_id = uuid.UUID("00000000-0000-0000-0000-000000000077")
        with patch(
            "app.services.media.create_candidate_media_upload",
            new_callable=AsyncMock,
            return_value={
                "asset": {
                    "id": str(asset_id),
                    "user_id": str(USER_ID),
                    "filename": "photo.png",
                    "storage_path": "uploads/rust/photo.png",
                    "mime_type": "image/png",
                    "file_size": 3,
                    "checksum": "abc123",
                    "width": 1,
                    "height": 2,
                    "created_at": "2026-01-01T00:00:00Z",
                },
                "bytes_written": 2,
                "rollback_on_db_failure": True,
            },
        ):
            with pytest.raises(
                CandidateWriteClientError,
                match="media upload create response validation failed",
            ):
                await media_service.create_media_upload_for_candidate_runtime(
                    user_id=USER_ID,
                    filename="photo.png",
                    storage_path="uploads/rust/photo.png",
                    mime_type="image/png",
                    file_size=3,
                    checksum="abc123",
                    width=1,
                    height=2,
                    data=b"abc",
                )

    @pytest.mark.asyncio
    async def test_create_media_upload_for_candidate_runtime_rejects_bool_written_size(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        asset_id = uuid.UUID("00000000-0000-0000-0000-000000000077")
        with patch(
            "app.services.media.create_candidate_media_upload",
            new_callable=AsyncMock,
            return_value={
                "asset": {
                    "id": str(asset_id),
                    "user_id": str(USER_ID),
                    "filename": "photo.png",
                    "storage_path": "uploads/rust/photo.png",
                    "mime_type": "image/png",
                    "file_size": 1,
                    "checksum": "abc123",
                    "width": 1,
                    "height": 2,
                    "created_at": "2026-01-01T00:00:00Z",
                },
                "bytes_written": True,
                "rollback_on_db_failure": True,
            },
        ):
            with pytest.raises(
                CandidateWriteClientError,
                match="media upload create response validation failed",
            ):
                await media_service.create_media_upload_for_candidate_runtime(
                    user_id=USER_ID,
                    filename="photo.png",
                    storage_path="uploads/rust/photo.png",
                    mime_type="image/png",
                    file_size=1,
                    checksum="abc123",
                    width=1,
                    height=2,
                    data=b"\x00",
                )

    @pytest.mark.asyncio
    async def test_create_media_upload_for_candidate_runtime_rejects_invalid_created_at(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        asset_id = uuid.UUID("00000000-0000-0000-0000-000000000077")
        with patch(
            "app.services.media.create_candidate_media_upload",
            new_callable=AsyncMock,
            return_value={
                "asset": {
                    "id": str(asset_id),
                    "user_id": str(USER_ID),
                    "filename": "photo.png",
                    "storage_path": "uploads/rust/photo.png",
                    "mime_type": "image/png",
                    "file_size": 3,
                    "checksum": "abc123",
                    "width": 1,
                    "height": 2,
                    "created_at": "not-a-timestamp",
                },
                "bytes_written": 3,
                "rollback_on_db_failure": True,
            },
        ):
            with pytest.raises(
                CandidateWriteClientError,
                match="media upload create response validation failed",
            ):
                await media_service.create_media_upload_for_candidate_runtime(
                    user_id=USER_ID,
                    filename="photo.png",
                    storage_path="uploads/rust/photo.png",
                    mime_type="image/png",
                    file_size=3,
                    checksum="abc123",
                    data=b"abc",
                )

    @pytest.mark.asyncio
    async def test_create_media_upload_for_candidate_runtime_rejects_bool_rollback(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        asset_id = uuid.UUID("00000000-0000-0000-0000-000000000077")
        with patch(
            "app.services.media.create_candidate_media_upload",
            new_callable=AsyncMock,
            return_value={
                "asset": {
                    "id": str(asset_id),
                    "user_id": str(USER_ID),
                    "filename": "photo.png",
                    "storage_path": "uploads/rust/photo.png",
                    "mime_type": "image/png",
                    "file_size": 3,
                    "checksum": "abc123",
                    "width": 1,
                    "height": 2,
                    "created_at": "2026-01-01T00:00:00Z",
                },
                "bytes_written": 3,
                "rollback_on_db_failure": "true",
            },
        ):
            with pytest.raises(
                CandidateWriteClientError,
                match="media upload create response validation failed",
            ):
                await media_service.create_media_upload_for_candidate_runtime(
                    user_id=USER_ID,
                    filename="photo.png",
                    storage_path="uploads/rust/photo.png",
                    mime_type="image/png",
                    file_size=3,
                    checksum="abc123",
                    data=b"abc",
                )


    @pytest.mark.asyncio
    async def test_create_media_upload_for_candidate_runtime_rejects_nil_asset_id(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        with patch(
            "app.services.media.create_candidate_media_upload",
            new_callable=AsyncMock,
            return_value={
                "asset": {
                    "id": "00000000-0000-0000-0000-000000000000",
                    "user_id": str(USER_ID),
                    "filename": "photo.png",
                    "storage_path": "uploads/rust/photo.png",
                    "mime_type": "image/png",
                    "file_size": 3,
                    "checksum": "abc123",
                    "width": 1,
                    "height": 2,
                    "created_at": "2026-01-01T00:00:00Z",
                },
                "bytes_written": 3,
                "rollback_on_db_failure": True,
            },
        ):
            with pytest.raises(
                CandidateWriteClientError,
                match="media upload create response validation failed",
            ):
                await media_service.create_media_upload_for_candidate_runtime(
                    user_id=USER_ID,
                    filename="photo.png",
                    storage_path="uploads/rust/photo.png",
                    mime_type="image/png",
                    file_size=3,
                    checksum="abc123",
                    data=b"abc",
                )

    @pytest.mark.asyncio
    async def test_delete_media_upload_for_candidate_runtime_validates_rust_payload(self):
        from app.services import media as media_service

        asset_id = uuid.UUID("00000000-0000-0000-0000-000000000077")
        with patch(
            "app.services.media.delete_candidate_media_upload",
            new_callable=AsyncMock,
            return_value={
                "asset": {
                    "asset_id": str(asset_id),
                    "storage_path": "uploads/rust/photo.png",
                    "asset_deleted": True,
                },
                "file_deleted": True,
            },
        ) as mock_delete:
            deleted = await media_service.delete_media_upload_for_candidate_runtime(
                user_id=USER_ID,
                asset_id=asset_id,
                storage_path="uploads/rust/photo.png",
            )

        assert deleted is True
        mock_delete.assert_awaited_once_with(
            user_id=USER_ID,
            asset_id=asset_id,
            storage_path="uploads/rust/photo.png",
        )

    @pytest.mark.asyncio
    async def test_delete_media_upload_for_candidate_runtime_rejects_invalid_payload(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        asset_id = uuid.UUID("00000000-0000-0000-0000-000000000077")
        with patch(
            "app.services.media.delete_candidate_media_upload",
            new_callable=AsyncMock,
            return_value={"asset": {"asset_id": "not-a-uuid"}, "file_deleted": True},
        ):
            with pytest.raises(CandidateWriteClientError, match="media upload delete response validation failed"):
                await media_service.delete_media_upload_for_candidate_runtime(
                    user_id=USER_ID,
                    asset_id=asset_id,
                    storage_path="uploads/rust/photo.png",
                )


    @pytest.mark.asyncio
    async def test_delete_media_upload_for_candidate_runtime_rejects_bool_mismatch(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        asset_id = uuid.UUID("00000000-0000-0000-0000-000000000077")
        base_payload = {
            "asset": {
                "asset_id": str(asset_id),
                "storage_path": "uploads/rust/photo.png",
                "asset_deleted": True,
            },
            "file_deleted": True,
        }
        cases = [
            {"asset": {**base_payload["asset"], "asset_deleted": "true"}},
            {"file_deleted": "true"},
        ]

        for payload_override in cases:
            payload = {**base_payload, **payload_override}
            with patch(
                "app.services.media.delete_candidate_media_upload",
                new_callable=AsyncMock,
                return_value=payload,
            ):
                with pytest.raises(
                    CandidateWriteClientError,
                    match="media upload delete response validation failed",
                ):
                    await media_service.delete_media_upload_for_candidate_runtime(
                        user_id=USER_ID,
                        asset_id=asset_id,
                        storage_path="uploads/rust/photo.png",
                    )


    @pytest.mark.asyncio
    async def test_delete_media_upload_for_candidate_runtime_rejects_nil_asset_id(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        asset_id = uuid.UUID("00000000-0000-0000-0000-000000000000")
        with patch(
            "app.services.media.delete_candidate_media_upload",
            new_callable=AsyncMock,
            return_value={
                "asset": {
                    "asset_id": str(asset_id),
                    "storage_path": "uploads/rust/photo.png",
                    "asset_deleted": True,
                },
                "file_deleted": True,
            },
        ):
            with pytest.raises(
                CandidateWriteClientError,
                match="media upload delete response validation failed",
            ):
                await media_service.delete_media_upload_for_candidate_runtime(
                    user_id=USER_ID,
                    asset_id=asset_id,
                    storage_path="uploads/rust/photo.png",
                )

    @pytest.mark.asyncio
    async def test_delete_media_upload_for_candidate_runtime_rejects_response_mismatch(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        asset_id = uuid.UUID("00000000-0000-0000-0000-000000000077")
        with patch(
            "app.services.media.delete_candidate_media_upload",
            new_callable=AsyncMock,
            return_value={
                "asset": {
                    "asset_id": str(asset_id),
                    "storage_path": "uploads/other/photo.png",
                    "asset_deleted": True,
                },
                "file_deleted": True,
            },
        ):
            with pytest.raises(
                CandidateWriteClientError,
                match="media upload delete response validation failed",
            ):
                await media_service.delete_media_upload_for_candidate_runtime(
                    user_id=USER_ID,
                    asset_id=asset_id,
                    storage_path="uploads/rust/photo.png",
                )

    @pytest.mark.asyncio
    async def test_delete_media_upload_for_candidate_runtime_returns_false_when_file_delete_misses(self):
        from app.services import media as media_service

        asset_id = uuid.UUID("00000000-0000-0000-0000-000000000077")
        with patch(
            "app.services.media.delete_candidate_media_upload",
            new_callable=AsyncMock,
            return_value={
                "asset": {
                    "asset_id": str(asset_id),
                    "storage_path": "uploads/rust/photo.png",
                    "asset_deleted": True,
                },
                "file_deleted": False,
            },
        ):
            deleted = await media_service.delete_media_upload_for_candidate_runtime(
                user_id=USER_ID,
                asset_id=asset_id,
                storage_path="uploads/rust/photo.png",
            )

        assert deleted is False

    @pytest.mark.asyncio
    async def test_delete_media_upload_for_candidate_runtime_returns_false_when_asset_delete_misses(self):
        from app.services import media as media_service

        asset_id = uuid.UUID("00000000-0000-0000-0000-000000000077")
        with patch(
            "app.services.media.delete_candidate_media_upload",
            new_callable=AsyncMock,
            return_value={
                "asset": {
                    "asset_id": str(asset_id),
                    "storage_path": "uploads/rust/photo.png",
                    "asset_deleted": False,
                },
                "file_deleted": False,
            },
        ):
            deleted = await media_service.delete_media_upload_for_candidate_runtime(
                user_id=USER_ID,
                asset_id=asset_id,
                storage_path="uploads/rust/photo.png",
            )

        assert deleted is False

    @pytest.mark.asyncio
    async def test_validate_message_media_owner_gate_for_candidate_runtime_validates_rust_payload(self):
        from app.services import media as media_service

        message_id = uuid.UUID("00000000-0000-0000-0000-000000000123")
        media_asset_id = uuid.UUID("00000000-0000-0000-0000-000000000456")
        with patch(
            "app.services.media.validate_candidate_message_media_owner_gate",
            new_callable=AsyncMock,
            return_value={
                "user_id": str(USER_ID),
                "message_id": str(message_id),
                "media_asset_id": str(media_asset_id),
                "same_user_owner": True,
            },
        ) as mock_gate:
            same_user_owner = await media_service.validate_message_media_owner_gate_for_candidate_runtime(
                user_id=USER_ID,
                message_id=message_id,
                media_asset_id=media_asset_id,
            )

        assert same_user_owner is True
        mock_gate.assert_awaited_once_with(
            user_id=USER_ID,
            message_id=message_id,
            media_asset_id=media_asset_id,
        )

    @pytest.mark.asyncio
    async def test_validate_message_media_owner_gate_for_candidate_runtime_rejects_invalid_payload(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        message_id = uuid.UUID("00000000-0000-0000-0000-000000000123")
        media_asset_id = uuid.UUID("00000000-0000-0000-0000-000000000456")
        with patch(
            "app.services.media.validate_candidate_message_media_owner_gate",
            new_callable=AsyncMock,
            return_value={"user_id": "not-a-uuid", "message_id": str(message_id), "media_asset_id": str(media_asset_id), "same_user_owner": True},
        ):
            with pytest.raises(CandidateWriteClientError, match="message media owner-gate response validation failed"):
                await media_service.validate_message_media_owner_gate_for_candidate_runtime(
                    user_id=USER_ID,
                    message_id=message_id,
                    media_asset_id=media_asset_id,
                )

    @pytest.mark.asyncio
    async def test_validate_message_media_owner_gate_for_candidate_runtime_rejects_bool_mismatch(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        message_id = uuid.UUID("00000000-0000-0000-0000-000000000123")
        media_asset_id = uuid.UUID("00000000-0000-0000-0000-000000000456")
        with patch(
            "app.services.media.validate_candidate_message_media_owner_gate",
            new_callable=AsyncMock,
            return_value={
                "user_id": str(USER_ID),
                "message_id": str(message_id),
                "media_asset_id": str(media_asset_id),
                "same_user_owner": "true",
            },
        ):
            with pytest.raises(
                CandidateWriteClientError,
                match="message media owner-gate response validation failed",
            ):
                await media_service.validate_message_media_owner_gate_for_candidate_runtime(
                    user_id=USER_ID,
                    message_id=message_id,
                    media_asset_id=media_asset_id,
                )


    @pytest.mark.asyncio
    async def test_validate_message_media_owner_gate_for_candidate_runtime_rejects_nil_message_id(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        message_id = uuid.UUID("00000000-0000-0000-0000-000000000000")
        media_asset_id = uuid.UUID("00000000-0000-0000-0000-000000000456")
        with patch(
            "app.services.media.validate_candidate_message_media_owner_gate",
            new_callable=AsyncMock,
            return_value={
                "user_id": str(USER_ID),
                "message_id": str(message_id),
                "media_asset_id": str(media_asset_id),
                "same_user_owner": True,
            },
        ):
            with pytest.raises(
                CandidateWriteClientError,
                match="message media owner-gate response validation failed",
            ):
                await media_service.validate_message_media_owner_gate_for_candidate_runtime(
                    user_id=USER_ID,
                    message_id=message_id,
                    media_asset_id=media_asset_id,
                )

    @pytest.mark.asyncio
    async def test_validate_message_media_owner_gate_rejects_response_mismatch(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        message_id = uuid.UUID("00000000-0000-0000-0000-000000000123")
        other_message_id = uuid.UUID("00000000-0000-0000-0000-000000000124")
        media_asset_id = uuid.UUID("00000000-0000-0000-0000-000000000456")
        with patch(
            "app.services.media.validate_candidate_message_media_owner_gate",
            new_callable=AsyncMock,
            return_value={
                "user_id": str(USER_ID),
                "message_id": str(other_message_id),
                "media_asset_id": str(media_asset_id),
                "same_user_owner": True,
            },
        ):
            with pytest.raises(
                CandidateWriteClientError,
                match="message media owner-gate response validation failed",
            ):
                await media_service.validate_message_media_owner_gate_for_candidate_runtime(
                    user_id=USER_ID,
                    message_id=message_id,
                    media_asset_id=media_asset_id,
                )

    @pytest.mark.asyncio
    async def test_link_message_media_for_candidate_runtime_validates_rust_payload(self):
        from app.services import media as media_service

        link_id = uuid.UUID("00000000-0000-0000-0000-000000000088")
        message_id = uuid.UUID("00000000-0000-0000-0000-000000000123")
        media_asset_id = uuid.UUID("00000000-0000-0000-0000-000000000456")
        with patch(
            "app.services.media.link_candidate_message_media",
            new_callable=AsyncMock,
            return_value={
                "id": str(link_id),
                "message_id": str(message_id),
                "media_asset_id": str(media_asset_id),
                "display_order": 0,
                "created_at": "2026-01-01T00:00:00Z",
            },
        ) as mock_link:
            created_id = await media_service.link_message_media_for_candidate_runtime(
                user_id=USER_ID,
                message_id=message_id,
                media_asset_id=media_asset_id,
                display_order=0,
            )

        assert created_id == link_id
        mock_link.assert_awaited_once_with(
            user_id=USER_ID,
            message_id=message_id,
            media_asset_id=media_asset_id,
            display_order=0,
        )

    @pytest.mark.asyncio
    async def test_link_message_media_for_candidate_runtime_rejects_invalid_payload(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        message_id = uuid.UUID("00000000-0000-0000-0000-000000000123")
        media_asset_id = uuid.UUID("00000000-0000-0000-0000-000000000456")
        with patch(
            "app.services.media.link_candidate_message_media",
            new_callable=AsyncMock,
            return_value={"id": "not-a-uuid"},
        ):
            with pytest.raises(CandidateWriteClientError, match="message media link response validation failed"):
                await media_service.link_message_media_for_candidate_runtime(
                    user_id=USER_ID,
                    message_id=message_id,
                    media_asset_id=media_asset_id,
                )

    @pytest.mark.asyncio
    async def test_link_message_media_for_candidate_runtime_rejects_nil_link_id(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        message_id = uuid.UUID("00000000-0000-0000-0000-000000000123")
        media_asset_id = uuid.UUID("00000000-0000-0000-0000-000000000456")
        with patch(
            "app.services.media.link_candidate_message_media",
            new_callable=AsyncMock,
            return_value={
                "id": "00000000-0000-0000-0000-000000000000",
                "message_id": str(message_id),
                "media_asset_id": str(media_asset_id),
                "display_order": 0,
                "created_at": "2026-01-01T00:00:00Z",
            },
        ):
            with pytest.raises(
                CandidateWriteClientError,
                match="message media link response validation failed",
            ):
                await media_service.link_message_media_for_candidate_runtime(
                    user_id=USER_ID,
                    message_id=message_id,
                    media_asset_id=media_asset_id,
                )

    @pytest.mark.asyncio
    async def test_link_message_media_for_candidate_runtime_rejects_response_mismatch(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        link_id = uuid.UUID("00000000-0000-0000-0000-000000000088")
        message_id = uuid.UUID("00000000-0000-0000-0000-000000000123")
        media_asset_id = uuid.UUID("00000000-0000-0000-0000-000000000456")
        with patch(
            "app.services.media.link_candidate_message_media",
            new_callable=AsyncMock,
            return_value={
                "id": str(link_id),
                "message_id": str(message_id),
                "media_asset_id": str(media_asset_id),
                "display_order": 99,
                "created_at": "2026-01-01T00:00:00Z",
            },
        ):
            with pytest.raises(
                CandidateWriteClientError,
                match="message media link response validation failed",
            ):
                await media_service.link_message_media_for_candidate_runtime(
                    user_id=USER_ID,
                    message_id=message_id,
                    media_asset_id=media_asset_id,
                    display_order=0,
                )

    @pytest.mark.asyncio
    async def test_link_message_media_for_candidate_runtime_rejects_invalid_created_at(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        link_id = uuid.UUID("00000000-0000-0000-0000-000000000088")
        message_id = uuid.UUID("00000000-0000-0000-0000-000000000123")
        media_asset_id = uuid.UUID("00000000-0000-0000-0000-000000000456")
        with patch(
            "app.services.media.link_candidate_message_media",
            new_callable=AsyncMock,
            return_value={
                "id": str(link_id),
                "message_id": str(message_id),
                "media_asset_id": str(media_asset_id),
                "display_order": 0,
                "created_at": "not-a-timestamp",
            },
        ):
            with pytest.raises(
                CandidateWriteClientError,
                match="message media link response validation failed",
            ):
                await media_service.link_message_media_for_candidate_runtime(
                    user_id=USER_ID,
                    message_id=message_id,
                    media_asset_id=media_asset_id,
                    display_order=0,
                )


    @pytest.mark.asyncio
    async def test_link_message_media_for_candidate_runtime_rejects_bool_display_order(self):
        from app.services import media as media_service
        from app.services.rust_candidate_write import CandidateWriteClientError

        link_id = uuid.UUID("00000000-0000-0000-0000-000000000088")
        message_id = uuid.UUID("00000000-0000-0000-0000-000000000123")
        media_asset_id = uuid.UUID("00000000-0000-0000-0000-000000000456")
        with patch(
            "app.services.media.link_candidate_message_media",
            new_callable=AsyncMock,
            return_value={
                "id": str(link_id),
                "message_id": str(message_id),
                "media_asset_id": str(media_asset_id),
                "display_order": True,
                "created_at": "2026-01-01T00:00:00Z",
            },
        ):
            with pytest.raises(
                CandidateWriteClientError,
                match="message media link response validation failed",
            ):
                await media_service.link_message_media_for_candidate_runtime(
                    user_id=USER_ID,
                    message_id=message_id,
                    media_asset_id=media_asset_id,
                    display_order=0,
                )
