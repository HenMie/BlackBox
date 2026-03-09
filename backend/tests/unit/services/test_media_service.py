"""Unit tests for app.services.media -- MIME validation, storage path, upload reading."""

import uuid
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.media import (
    validate_mime_type,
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
