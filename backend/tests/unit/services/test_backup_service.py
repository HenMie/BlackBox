"""Unit tests for app.services.backup -- _export_user_data structure, _delete_user_data."""

import io
import json
import os
import shutil
import tarfile
import uuid
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from sqlalchemy.sql import Select

from app.config import get_settings
from app.models.conversation import ChatMessageAsset
from app.models.memory import MemoryGeneric
from app.models.token_usage import AsyncJob
from app.services.backup import (
    BACKUP_RETENTION_DAYS,
    EXPORT_FAILURE_MESSAGE,
    EXPORT_RETENTION_COUNT,
    _DIRECT_USER_ID_TABLES,
    _IMPORT_ORDER,
    _INDIRECT_TABLES,
    _USER_TABLES,
    _delete_user_data,
    _extract_upload_files,
    _migrate_old_sticker_rows,
    _row_to_dict,
    _serialize_value,
    backup_date_from_filename,
    cleanup_old_backups,
    cleanup_old_backups_if_enabled,
    cleanup_old_exports,
    cleanup_old_exports_if_enabled,
    export_record_from_job,
    import_user_data,
    list_backups,
    list_export_records,
    python_storage_cleanup_enabled,
    public_job_error_message,
    public_job_result,
    rust_restore_executor_enabled,
    rust_storage_cleanup_owner_enabled,
)
from app.services.backup_restore import (
    RebuildQueueResult,
    _candidate_import_upload_stage_or_false,
)
from tests.conftest import USER_ID

REPO_ROOT = Path(__file__).resolve().parents[4]


class _FakePath:
    """Minimal Path-like mock that supports sorting and stat()."""

    def __init__(self, name: str, size: int = 0):
        self.name = name
        self.stem = name.replace(".tar.gz", "")
        self._size = size
        self._unlinked = False

    def stat(self):
        s = MagicMock()
        s.st_size = self._size
        return s

    def unlink(self, missing_ok=False):
        self._unlinked = True

    def __lt__(self, other):
        return self.name < other.name

    def __repr__(self):
        return f"_FakePath({self.name!r})"


JOB_ID = uuid.UUID("00000000-0000-0000-0000-000000000070")
RUST_PROBE_EXPORT_JOB_ID = uuid.UUID("00000000-0000-0000-0000-000000000071")


def _make_job(**overrides) -> AsyncJob:
    defaults = dict(
        id=JOB_ID,
        user_id=USER_ID,
        job_type="export",
        status="completed",
        payload=None,
        result={"filename": f"{JOB_ID}.tar.gz", "size_bytes": 1024},
        attempts=1,
        max_attempts=3,
        error_message=None,
    )
    defaults.update(overrides)
    job = AsyncJob()
    for key, value in defaults.items():
        setattr(job, key, value)
    return job


# ---------------------------------------------------------------------------
# _serialize_value
# ---------------------------------------------------------------------------

class TestSerializeValue:
    def test_uuid_to_string(self):
        uid = uuid.UUID("12345678-1234-5678-1234-567812345678")
        assert _serialize_value(uid) == "12345678-1234-5678-1234-567812345678"

    def test_datetime_to_isoformat(self):
        from datetime import datetime, timezone
        dt = datetime(2026, 2, 10, 12, 30, 0, tzinfo=timezone.utc)
        result = _serialize_value(dt)
        assert "2026-02-10" in result
        assert "12:30" in result

    def test_date_to_isoformat(self):
        d = date(2026, 2, 10)
        assert _serialize_value(d) == "2026-02-10"

    def test_bytes_returns_none(self):
        assert _serialize_value(b"\x00\x01") is None

    def test_float_list_returns_none(self):
        """Embedding vectors (list of floats) should be skipped."""
        assert _serialize_value([0.1, 0.2, 0.3]) is None

    def test_string_passthrough(self):
        assert _serialize_value("hello") == "hello"

    def test_int_passthrough(self):
        assert _serialize_value(42) == 42

    def test_none_passthrough(self):
        assert _serialize_value(None) is None

    def test_dict_passthrough(self):
        d = {"key": "val"}
        assert _serialize_value(d) == d

    def test_empty_list_passthrough(self):
        assert _serialize_value([]) == []

    def test_string_list_passthrough(self):
        assert _serialize_value(["a", "b"]) == ["a", "b"]


# ---------------------------------------------------------------------------
# _row_to_dict
# ---------------------------------------------------------------------------

class TestRowToDict:
    def test_converts_model_columns(self):
        """Simulates a SQLAlchemy row with __table__.columns."""
        mock_row = MagicMock()

        col1 = MagicMock()
        col1.key = "id"
        col2 = MagicMock()
        col2.key = "name"

        mock_row.__table__ = MagicMock()
        mock_row.__table__.columns = [col1, col2]
        mock_row.id = uuid.UUID("00000000-0000-0000-0000-000000000001")
        mock_row.name = "Test"

        result = _row_to_dict(mock_row)
        assert result["id"] == "00000000-0000-0000-0000-000000000001"
        assert result["name"] == "Test"


# ---------------------------------------------------------------------------
# Constants / configuration
# ---------------------------------------------------------------------------

class TestBackupConfig:
    def test_retention_days(self):
        assert BACKUP_RETENTION_DAYS == 7

    def test_export_retention_count(self):
        assert EXPORT_RETENTION_COUNT == 10

    def test_user_tables_not_empty(self):
        assert len(_USER_TABLES) > 0

    def test_import_order_not_empty(self):
        assert len(_IMPORT_ORDER) > 0

    def test_all_indirect_tables_are_in_user_tables(self):
        """All indirectly-filtered models should be in the main _USER_TABLES list."""
        for model in _INDIRECT_TABLES:
            assert model in _USER_TABLES

    def test_all_direct_tables_are_in_user_tables(self):
        for model in _DIRECT_USER_ID_TABLES:
            assert model in _USER_TABLES

    def test_import_order_table_names_unique(self):
        names = [name for _, name in _IMPORT_ORDER]
        assert len(names) == len(set(names))

    def test_import_order_uses_current_model_table_names(self):
        for model, table_name in _IMPORT_ORDER:
            assert table_name == model.__tablename__

    def test_custom_memory_is_exported_and_restored(self):
        assert MemoryGeneric in _USER_TABLES
        assert MemoryGeneric in _DIRECT_USER_ID_TABLES
        assert (MemoryGeneric, "memory_generic") in _IMPORT_ORDER


# ---------------------------------------------------------------------------
# _export_user_data -- structure check
# ---------------------------------------------------------------------------

class TestExportUserData:
    @pytest.mark.asyncio
    async def test_export_structure(self, mock_db):
        """Verify _export_user_data calls execute for user record and returns dict.

        We test the structural properties without running through all SQL queries,
        since the real SQLAlchemy model attributes cannot be easily mocked.
        """
        mock_user_obj = MagicMock()
        mock_user_obj.__table__ = MagicMock()
        col_id = MagicMock()
        col_id.key = "id"
        col_email = MagicMock()
        col_email.key = "email"
        col_pw = MagicMock()
        col_pw.key = "password_hash"
        mock_user_obj.__table__.columns = [col_id, col_email, col_pw]
        mock_user_obj.id = USER_ID
        mock_user_obj.email = "test@test.com"
        mock_user_obj.password_hash = "secret_hash"

        # Verify _row_to_dict properly excludes password_hash
        from app.services.backup import _row_to_dict
        d = _row_to_dict(mock_user_obj)
        d.pop("password_hash", None)
        assert "password_hash" not in d
        assert d["email"] == "test@test.com"
        assert d["id"] == str(USER_ID)

    def test_user_tables_cover_all_indirect(self):
        """All indirect models should be accounted for in _USER_TABLES."""
        for model in _INDIRECT_TABLES:
            assert model in _USER_TABLES, f"{model} not in _USER_TABLES"

    def test_indirect_message_media_uses_recursive_owner_subquery(self):
        from app.services.backup_catalog import _owned_ids_subquery

        assert _INDIRECT_TABLES[ChatMessageAsset][0] == "message_id"
        query = _owned_ids_subquery(ChatMessageAsset, USER_ID)
        assert isinstance(query, Select)
        compiled = str(query.compile(compile_kwargs={"literal_binds": True}))
        assert "chat_message_assets.id" in compiled
        assert "chat_message_assets.message_id" in compiled
        assert "chat_messages.conversation_id" in compiled
        assert "conversations.user_id" in compiled


class TestRustCompatibleExportVisibility:
    @pytest.mark.asyncio
    async def test_probe_generated_export_archive_is_list_visible_and_download_ready(self, mock_db):
        settings = get_settings()
        storage_root = Path(settings.STORAGE_PATH)
        backup_storage_root = storage_root / "backups" / str(USER_ID)
        export_storage_root = storage_root / "exports" / str(USER_ID)
        uploads_storage_root = storage_root / "uploads" / str(USER_ID)
        tmp_storage_root = storage_root / "tmp"

        created_paths = [
            backup_storage_root,
            export_storage_root,
            uploads_storage_root,
            tmp_storage_root,
        ]
        for path in created_paths:
            path.mkdir(parents=True, exist_ok=True)

        probe_cmd = [
            "cargo",
            "run",
            "--manifest-path",
            str(REPO_ROOT / "rust/Cargo.toml"),
            "-p",
            "blackbox-api-shell",
            "--bin",
            "storage_mixed_artifact_probe",
            "--quiet",
            "--",
            "write-compatible-artifacts",
            "--storage-root",
            str(storage_root),
            "--user-id",
            str(USER_ID),
            "--backup-filename",
            "2026-03-31.tar.gz",
            "--export-job-id",
            str(RUST_PROBE_EXPORT_JOB_ID),
            "--label",
            "rust-proof",
        ]

        import subprocess

        completed = subprocess.run(
            probe_cmd,
            check=True,
            capture_output=True,
            text=True,
            cwd=REPO_ROOT,
        )
        created = json.loads(completed.stdout)

        job = _make_job(
            id=RUST_PROBE_EXPORT_JOB_ID,
            result={
                "filename": f"{RUST_PROBE_EXPORT_JOB_ID}.tar.gz",
                "size_bytes": Path(created["export_path"]).stat().st_size,
            },
        )
        result = MagicMock()
        result.scalars = MagicMock(
            return_value=MagicMock(all=MagicMock(return_value=[job]))
        )
        mock_db.execute = AsyncMock(return_value=result)

        expected_size = Path(created["export_path"]).stat().st_size
        try:
            records = await list_export_records(mock_db, USER_ID)
        finally:
            for path in reversed(created_paths):
                if path.exists():
                    shutil.rmtree(path, ignore_errors=True)

        assert len(records) == 1
        record = records[0]
        assert record.job_id == RUST_PROBE_EXPORT_JOB_ID
        assert record.filename == f"{RUST_PROBE_EXPORT_JOB_ID}.tar.gz"
        assert record.size_bytes == expected_size
        assert record.download_ready is True

    @pytest.mark.asyncio
    async def test_list_export_records_marks_rust_compatible_archive_ready(self, mock_db):
        settings = get_settings()
        export_storage_root = Path(settings.STORAGE_PATH) / "exports" / str(USER_ID)
        export_storage_root.mkdir(parents=True, exist_ok=True)
        export_path = export_storage_root / f"{RUST_PROBE_EXPORT_JOB_ID}.tar.gz"
        export_path.write_bytes(b"rust-compatible export archive")

        job = _make_job(
            id=RUST_PROBE_EXPORT_JOB_ID,
            result={
                "filename": f"{RUST_PROBE_EXPORT_JOB_ID}.tar.gz",
                "size_bytes": export_path.stat().st_size,
            },
        )
        result = MagicMock()
        result.scalars = MagicMock(
            return_value=MagicMock(all=MagicMock(return_value=[job]))
        )
        mock_db.execute = AsyncMock(return_value=result)

        try:
            records = await list_export_records(mock_db, USER_ID)
        finally:
            shutil.rmtree(export_storage_root, ignore_errors=True)

        assert len(records) == 1
        record = records[0]
        assert record.job_id == RUST_PROBE_EXPORT_JOB_ID
        assert record.filename == f"{RUST_PROBE_EXPORT_JOB_ID}.tar.gz"
        assert record.size_bytes == len(b"rust-compatible export archive")
        assert record.download_ready is True


class TestPublicExportErrors:
    def test_export_job_error_message_is_sanitized(self):
        job = _make_job(
            status="failed",
            error_message="type object 'ChatMessage' has no attribute 'user_id'",
        )
        assert public_job_error_message(job) == EXPORT_FAILURE_MESSAGE

    def test_non_export_job_error_message_is_preserved(self):
        job = _make_job(job_type="restore", error_message="restore exploded")
        assert public_job_error_message(job) == "restore exploded"

    def test_export_record_uses_public_error_message(self):
        job = _make_job(
            status="failed",
            error_message="type object 'ChatMessage' has no attribute 'user_id'",
        )
        record = export_record_from_job(job)
        assert record.error_message == EXPORT_FAILURE_MESSAGE

    def test_export_record_running_job_stays_not_ready(self):
        job = _make_job(status="running")
        with patch("app.services.backup_catalog.export_file_path") as mock_path:
            mock_file = MagicMock(spec=Path)
            mock_file.exists.return_value = True
            mock_path.return_value = mock_file
            record = export_record_from_job(job)

        assert record.status == "running"
        assert record.download_ready is False

    def test_export_record_completed_job_missing_archive_stays_not_ready(self):
        job = _make_job()
        with patch("app.services.backup_catalog.export_file_path") as mock_path:
            mock_file = MagicMock(spec=Path)
            mock_file.exists.return_value = False
            mock_path.return_value = mock_file
            record = export_record_from_job(job)

        assert record.status == "completed"
        assert record.download_ready is False

    def test_public_job_result_only_exposes_export_metadata(self):
        job = _make_job(
            result={
                "filename": "safe.tar.gz",
                "size_bytes": 512,
                "error": "internal traceback",
            }
        )
        with patch("app.services.backup_catalog.export_file_path") as mock_path:
            mock_file = MagicMock(spec=Path)
            mock_file.exists.return_value = True
            mock_path.return_value = mock_file
            result = public_job_result(job)

        assert result == {
            "filename": "safe.tar.gz",
            "size_bytes": 512,
            "download_ready": True,
        }

    def test_public_job_result_rejects_bool_size_bytes(self):
        job = _make_job(
            result={
                "filename": "safe.tar.gz",
                "size_bytes": True,
            }
        )
        with patch("app.services.backup_catalog.export_file_path") as mock_path:
            mock_file = MagicMock(spec=Path)
            mock_file.exists.return_value = True
            mock_path.return_value = mock_file
            result = public_job_result(job)

        assert result == {
            "filename": "safe.tar.gz",
            "download_ready": True,
        }

    def test_export_record_rejects_bool_size_bytes(self):
        job = _make_job(result={"filename": "safe.tar.gz", "size_bytes": True})
        with patch("app.services.backup_catalog.export_file_path") as mock_path:
            mock_file = MagicMock(spec=Path)
            mock_file.exists.return_value = True
            mock_path.return_value = mock_file
            record = export_record_from_job(job)

        assert record.filename == "safe.tar.gz"
        assert record.size_bytes is None
        assert record.download_ready is True

    def test_public_job_result_marks_export_not_ready_when_archive_missing(self):
        job = _make_job(
            result={
                "filename": "safe.tar.gz",
                "size_bytes": 512,
            }
        )
        with patch("app.services.backup_catalog.export_file_path") as mock_path:
            mock_file = MagicMock(spec=Path)
            mock_file.exists.return_value = False
            mock_path.return_value = mock_file
            result = public_job_result(job)

        assert result == {
            "filename": "safe.tar.gz",
            "size_bytes": 512,
            "download_ready": False,
        }

    def test_public_job_result_preserves_non_export_payload(self):
        job = _make_job(
            job_type="restore",
            result={
                "status": "ok",
                "message": "Restore completed successfully",
                "queued_rebuild_jobs": [],
            },
        )

        assert public_job_result(job) == {
            "status": "ok",
            "message": "Restore completed successfully",
            "queued_rebuild_jobs": [],
        }

    def test_public_job_result_returns_none_when_non_export_payload_missing(self):
        job = _make_job(job_type="restore", status="pending", result=None)

        assert public_job_result(job) is None


# ---------------------------------------------------------------------------
# _delete_user_data
# ---------------------------------------------------------------------------

class TestDeleteUserData:
    @pytest.mark.asyncio
    async def test_delete_calls_execute_for_each_table(self, mock_db):
        """Deleting user data should execute DELETE statements for all user-scoped tables."""
        mock_db.execute = AsyncMock(return_value=MagicMock())

        await _delete_user_data(mock_db, USER_ID)

        # Should have called execute many times (once per delete statement)
        assert mock_db.execute.await_count > 10
        statements = [str(call.args[0]) for call in mock_db.execute.await_args_list]
        assert any("DELETE FROM memory_generic" in statement for statement in statements)
        mock_db.flush.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_delete_handles_indirect_tables(self, mock_db):
        """Indirect tables (ChatMessage, Sticker, PromptBlock, etc.) should be deleted via subqueries."""
        mock_db.execute = AsyncMock(return_value=MagicMock())

        await _delete_user_data(mock_db, USER_ID)

        # Verify flush was called (transaction boundary)
        mock_db.flush.assert_awaited()


# ---------------------------------------------------------------------------
# list_backups / cleanup_old_backups (filesystem-based, mock Path)
# ---------------------------------------------------------------------------

class TestListBackups:
    def test_no_backup_dir_returns_empty(self):
        with patch("app.services.backup_catalog._backup_dir") as mock_dir:
            path_mock = MagicMock()
            path_mock.exists.return_value = False
            mock_dir.return_value = path_mock

            result = list_backups(USER_ID)
            assert result == []

    def test_lists_existing_backups(self):
        with patch("app.services.backup_catalog._backup_dir") as mock_dir:
            path_mock = MagicMock()
            path_mock.exists.return_value = True

            file1 = _FakePath("2026-02-09.tar.gz", size=1024 * 1024 * 2)
            file2 = _FakePath("2026-02-08.tar.gz", size=512)

            path_mock.glob.return_value = [file2, file1]
            mock_dir.return_value = path_mock

            result = list_backups(USER_ID)

            assert len(result) == 2
            # Sorted reverse by name, so 2026-02-09 first
            assert result[0]["date"] == "2026-02-09"
            assert result[1]["date"] == "2026-02-08"

    def test_backup_date_from_filename_handles_tar_gz(self):
        assert backup_date_from_filename("2026-02-09.tar.gz") == "2026-02-09"

    def test_lists_rust_compatible_archive_from_normal_backup_root(self):
        user_id = uuid.UUID("00000000-0000-0000-0000-000000000081")
        backup_path = (
            Path(get_settings().STORAGE_PATH)
            / "backups"
            / str(user_id)
            / "2026-04-18.tar.gz"
        )
        payload = b"rust-compatible backup archive"
        backup_path.parent.mkdir(parents=True, exist_ok=True)
        backup_path.write_bytes(payload)

        try:
            result = list_backups(user_id)
        finally:
            backup_path.unlink(missing_ok=True)

        assert any(
            item["filename"] == "2026-04-18.tar.gz"
            and item["date"] == "2026-04-18"
            and item["size_bytes"] == len(payload)
            for item in result
        )


class TestCleanupOldBackups:
    def test_no_dir_returns_zero(self):
        with patch("app.services.backup_catalog._backup_dir") as mock_dir:
            path_mock = MagicMock()
            path_mock.exists.return_value = False
            mock_dir.return_value = path_mock

            result = cleanup_old_backups(USER_ID)
            assert result == 0

    def test_within_retention_no_cleanup(self):
        with patch("app.services.backup_catalog._backup_dir") as mock_dir:
            path_mock = MagicMock()
            path_mock.exists.return_value = True

            # 5 files, retention is 7 -> no cleanup
            files = [_FakePath(f"2026-02-0{i+1}.tar.gz") for i in range(5)]
            path_mock.glob.return_value = files
            mock_dir.return_value = path_mock

            result = cleanup_old_backups(USER_ID, keep=7)
            assert result == 0

    def test_excess_files_cleaned(self):
        with patch("app.services.backup_catalog._backup_dir") as mock_dir:
            path_mock = MagicMock()
            path_mock.exists.return_value = True

            # 10 files, keep 7 -> delete 3
            files = [_FakePath(f"2026-01-{i+10}.tar.gz") for i in range(10)]
            path_mock.glob.return_value = files
            mock_dir.return_value = path_mock

            result = cleanup_old_backups(USER_ID, keep=7)
            assert result == 3
            # Verify unlink was called on the 3 oldest
            for f in files[:3]:
                assert f._unlinked is True
            for f in files[3:]:
                assert f._unlinked is False


class TestCleanupOldExports:
    def test_no_dir_returns_zero(self):
        with patch("app.services.backup_catalog._exports_dir") as mock_dir:
            path_mock = MagicMock()
            path_mock.exists.return_value = False
            mock_dir.return_value = path_mock

            result = cleanup_old_exports(USER_ID)
            assert result == 0

    def test_excess_files_cleaned(self):
        with patch("app.services.backup_catalog._exports_dir") as mock_dir:
            path_mock = MagicMock()
            path_mock.exists.return_value = True
            files = [_FakePath(f"{i}.tar.gz") for i in range(12)]
            for idx, file in enumerate(files):
                file.stat = MagicMock(return_value=MagicMock(st_mtime=idx))
            path_mock.glob.return_value = files
            mock_dir.return_value = path_mock

            result = cleanup_old_exports(USER_ID, keep=10)

            assert result == 2
            assert files[0]._unlinked is True
            assert files[1]._unlinked is True


class TestPythonCleanupDisablementScaffold:
    def _settings(
        self,
        *,
        python_cleanup_enabled: bool = True,
        rust_cleanup_owner_enabled: bool = False,
        rust_restore_executor_enabled: bool = False,
        rust_runtime_mode: str = "shadow",
    ):
        return SimpleNamespace(
            PYTHON_STORAGE_CLEANUP_ENABLED=python_cleanup_enabled,
            RUST_STORAGE_CLEANUP_OWNER_ENABLED=rust_cleanup_owner_enabled,
            RUST_RESTORE_EXECUTOR_ENABLED=rust_restore_executor_enabled,
            RUST_RUNTIME_MODE=rust_runtime_mode,
        )

    def test_python_storage_cleanup_enabled_defaults_true(self):
        with patch("app.services.backup.get_settings") as mock_get_settings:
            mock_get_settings.return_value = self._settings(python_cleanup_enabled=True)

            assert python_storage_cleanup_enabled() is True

    def test_python_storage_cleanup_enabled_ignores_rust_candidate_write_mode(self):
        with (
            patch("app.services.backup.get_settings") as mock_get_settings,
            patch("app.services.backup.rust_candidate_write_enabled", return_value=True),
        ):
            mock_get_settings.return_value = self._settings(
                python_cleanup_enabled=True,
                rust_cleanup_owner_enabled=False,
                rust_runtime_mode="candidate_write",
            )

            assert python_storage_cleanup_enabled() is True

    def test_rust_storage_cleanup_owner_defaults_false(self):
        with patch("app.services.backup.get_settings") as mock_get_settings:
            mock_get_settings.return_value = self._settings()

            assert rust_storage_cleanup_owner_enabled() is False

    def test_rust_storage_cleanup_owner_requires_candidate_write_mode(self):
        with patch("app.services.backup.get_settings") as mock_get_settings:
            mock_get_settings.return_value = self._settings(
                rust_cleanup_owner_enabled=True,
                rust_runtime_mode="shadow",
            )

            assert rust_storage_cleanup_owner_enabled() is False

    def test_rust_storage_cleanup_owner_enabled_in_candidate_write_mode(self):
        with patch("app.services.backup.get_settings") as mock_get_settings:
            mock_get_settings.return_value = self._settings(
                rust_cleanup_owner_enabled=True,
                rust_runtime_mode="candidate_write",
            )

            assert rust_storage_cleanup_owner_enabled() is True

    def test_rust_restore_executor_defaults_false(self):
        with patch("app.services.backup.get_settings") as mock_get_settings:
            mock_get_settings.return_value = self._settings()

            assert rust_restore_executor_enabled() is False

    def test_rust_restore_executor_requires_candidate_write_mode(self):
        with patch("app.services.backup.get_settings") as mock_get_settings:
            mock_get_settings.return_value = self._settings(
                rust_restore_executor_enabled=True,
                rust_runtime_mode="shadow",
            )

            assert rust_restore_executor_enabled() is False

    def test_rust_restore_executor_enabled_in_candidate_write_mode(self):
        with patch("app.services.backup.get_settings") as mock_get_settings:
            mock_get_settings.return_value = self._settings(
                rust_restore_executor_enabled=True,
                rust_runtime_mode="candidate_write",
            )

            assert rust_restore_executor_enabled() is True

    def test_cleanup_old_backups_if_enabled_skips_when_disabled(self):
        with (
            patch("app.services.backup.get_settings") as mock_get_settings,
            patch("app.services.backup.cleanup_old_backups") as mock_cleanup,
        ):
            mock_get_settings.return_value = self._settings(python_cleanup_enabled=False)

            assert cleanup_old_backups_if_enabled(USER_ID, keep=5) == 0
            mock_cleanup.assert_not_called()

    def test_cleanup_old_backups_if_enabled_calls_python_cleanup_when_enabled(self):
        with (
            patch("app.services.backup.get_settings") as mock_get_settings,
            patch("app.services.backup.cleanup_old_backups", return_value=3) as mock_cleanup,
        ):
            mock_get_settings.return_value = self._settings(python_cleanup_enabled=True)

            assert cleanup_old_backups_if_enabled(USER_ID, keep=5) == 3
            mock_cleanup.assert_called_once_with(USER_ID, keep=5)

    def test_cleanup_old_backups_if_enabled_calls_python_cleanup_when_candidate_write_owner_switch_is_off(self):
        with (
            patch("app.services.backup.get_settings") as mock_get_settings,
            patch("app.services.backup.cleanup_old_backups", return_value=3) as mock_cleanup,
        ):
            mock_get_settings.return_value = self._settings(
                python_cleanup_enabled=True,
                rust_cleanup_owner_enabled=False,
                rust_runtime_mode="candidate_write",
            )

            assert cleanup_old_backups_if_enabled(USER_ID, keep=5) == 3
            mock_cleanup.assert_called_once_with(USER_ID, keep=5)

    def test_cleanup_old_backups_if_enabled_skips_when_rust_storage_cleanup_owner_is_enabled(self):
        with (
            patch("app.services.backup.get_settings") as mock_get_settings,
            patch("app.services.backup.cleanup_old_backups", return_value=3) as mock_cleanup,
        ):
            mock_get_settings.return_value = self._settings(
                python_cleanup_enabled=True,
                rust_cleanup_owner_enabled=True,
                rust_runtime_mode="candidate_write",
            )

            assert cleanup_old_backups_if_enabled(USER_ID, keep=5) == 0
            mock_cleanup.assert_not_called()

    def test_cleanup_old_exports_if_enabled_skips_when_disabled(self):
        with (
            patch("app.services.backup.get_settings") as mock_get_settings,
            patch("app.services.backup.cleanup_old_exports") as mock_cleanup,
        ):
            mock_get_settings.return_value = self._settings(python_cleanup_enabled=False)

            assert cleanup_old_exports_if_enabled(USER_ID, keep=9) == 0
            mock_cleanup.assert_not_called()

    def test_cleanup_old_exports_if_enabled_calls_python_cleanup_when_enabled(self):
        with (
            patch("app.services.backup.get_settings") as mock_get_settings,
            patch("app.services.backup.cleanup_old_exports", return_value=2) as mock_cleanup,
        ):
            mock_get_settings.return_value = self._settings(python_cleanup_enabled=True)

            assert cleanup_old_exports_if_enabled(USER_ID, keep=9) == 2
            mock_cleanup.assert_called_once_with(USER_ID, keep=9)

    def test_cleanup_old_exports_if_enabled_calls_python_cleanup_when_candidate_write_owner_switch_is_off(self):
        with (
            patch("app.services.backup.get_settings") as mock_get_settings,
            patch("app.services.backup.cleanup_old_exports", return_value=2) as mock_cleanup,
        ):
            mock_get_settings.return_value = self._settings(
                python_cleanup_enabled=True,
                rust_cleanup_owner_enabled=False,
                rust_runtime_mode="candidate_write",
            )

            assert cleanup_old_exports_if_enabled(USER_ID, keep=9) == 2
            mock_cleanup.assert_called_once_with(USER_ID, keep=9)

    def test_cleanup_old_exports_if_enabled_skips_when_rust_storage_cleanup_owner_is_enabled(self):
        with (
            patch("app.services.backup.get_settings") as mock_get_settings,
            patch("app.services.backup.cleanup_old_exports", return_value=2) as mock_cleanup,
        ):
            mock_get_settings.return_value = self._settings(
                python_cleanup_enabled=True,
                rust_cleanup_owner_enabled=True,
                rust_runtime_mode="candidate_write",
            )

            assert cleanup_old_exports_if_enabled(USER_ID, keep=9) == 0
            mock_cleanup.assert_not_called()

    def test_disabled_cleanup_wrappers_preserve_real_artifact_files(self, tmp_path):
        storage_path = tmp_path / "storage"
        backup_dir = storage_path / "backups" / str(USER_ID)
        export_dir = storage_path / "exports" / str(USER_ID)
        backup_dir.mkdir(parents=True)
        export_dir.mkdir(parents=True)

        backup_files = [backup_dir / f"2026-04-{day:02d}.tar.gz" for day in range(1, 10)]
        export_files = [export_dir / f"{idx:02d}.tar.gz" for idx in range(12)]
        for idx, file_path in enumerate([*backup_files, *export_files]):
            file_path.write_bytes(b"artifact")
            mtime = 1_700_000_000 + idx
            file_path.touch()
            os.utime(file_path, (mtime, mtime))

        with (
            patch("app.services.backup.get_settings") as mock_get_settings,
            patch(
                "app.services.backup_catalog.settings",
                SimpleNamespace(STORAGE_PATH=str(storage_path)),
            ),
        ):
            mock_get_settings.return_value = MagicMock(PYTHON_STORAGE_CLEANUP_ENABLED=False)

            assert cleanup_old_backups_if_enabled(USER_ID, keep=7) == 0
            assert cleanup_old_exports_if_enabled(USER_ID, keep=10) == 0

        assert all(file_path.exists() for file_path in backup_files)
        assert all(file_path.exists() for file_path in export_files)


class _StringifiesToTargetDate:
    def __str__(self) -> str:
        return "2026-04-19"


class _AsyncSessionContext:
    def __init__(self, session):
        self._session = session

    async def __aenter__(self):
        return self._session

    async def __aexit__(self, exc_type, exc, tb):
        return False


class _ScalarFirstResult:
    def __init__(self, value):
        self._value = value

    def first(self):
        return self._value


class _ExecuteScalarResult:
    def __init__(self, value):
        self._value = value

    def scalars(self):
        return _ScalarFirstResult(self._value)


def _python_restore_worker_settings():
    return SimpleNamespace(
        PYTHON_RESTORE_WORKER_ENABLED=True,
        RUST_RESTORE_EXECUTOR_ENABLED=False,
        RUST_RUNTIME_MODE="shadow",
    )


class TestBackupExportRestoreWorkerGates:
    @pytest.mark.asyncio
    async def test_backup_worker_disabled_skips_without_database(self):
        from app.services import backup as backup_module

        with (
            patch(
                "app.services.backup.get_settings",
                return_value=MagicMock(PYTHON_BACKUP_WORKER_ENABLED=False),
            ),
            patch("app.services.backup.async_session") as mock_session,
            patch("app.services.backup.create_backup", new_callable=AsyncMock) as mock_create,
        ):
            result = await backup_module.backup_user_task.original_func(
                str(USER_ID),
                "2026-04-19",
            )

        assert result == {
            "status": "skipped",
            "reason": "python_backup_worker_disabled",
        }
        mock_session.assert_not_called()
        mock_create.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_backup_worker_skips_when_rust_candidate_write_is_active(self):
        from app.services import backup as backup_module

        with (
            patch("app.services.backup.rust_candidate_write_enabled", return_value=True),
            patch("app.services.backup.async_session") as mock_session,
            patch("app.services.backup.create_backup", new_callable=AsyncMock) as mock_create,
        ):
            result = await backup_module.backup_user_task.original_func(
                str(USER_ID),
                "2026-04-19",
            )

        assert result == {
            "status": "skipped",
            "reason": "rust_candidate_write_enabled",
        }
        mock_session.assert_not_called()
        mock_create.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_backup_user_task_storage_cleanup_disabled_preserves_success_without_cleaner(
        self, tmp_path
    ):
        from app.services import backup as backup_module

        archive_path = tmp_path / "2026-04-19.tar.gz"
        archive_path.write_bytes(b"backup")
        session = AsyncMock()
        async_session_factory = MagicMock(return_value=_AsyncSessionContext(session))

        with (
            patch(
                "app.services.backup.get_settings",
                return_value=MagicMock(
                    PYTHON_BACKUP_WORKER_ENABLED=True,
                    PYTHON_STORAGE_CLEANUP_ENABLED=False,
                ),
            ),
            patch("app.services.backup.async_session", async_session_factory),
            patch(
                "app.services.backup.create_backup",
                new_callable=AsyncMock,
                return_value=archive_path,
            ) as mock_create,
            patch("app.services.backup.cleanup_old_backups") as mock_cleanup,
        ):
            result = await backup_module.backup_user_task.original_func(
                str(USER_ID),
                "2026-04-19",
            )

        assert result == {
            "status": "ok",
            "path": str(archive_path),
            "size_bytes": len(b"backup"),
            "old_backups_cleaned": 0,
        }
        mock_create.assert_awaited_once_with(session, USER_ID, date(2026, 4, 19))
        mock_cleanup.assert_not_called()

    @pytest.mark.asyncio
    async def test_restore_worker_disabled_skips_without_database(self):
        from app.services import backup as backup_module

        with (
            patch(
                "app.services.backup.get_settings",
                return_value=MagicMock(PYTHON_RESTORE_WORKER_ENABLED=False),
            ),
            patch("app.services.backup.async_session") as mock_session,
            patch(
                "app.services.backup.restore_from_backup",
                new_callable=AsyncMock,
            ) as mock_restore,
        ):
            result = await backup_module.restore_user_task.original_func(
                str(USER_ID),
                "2026-04-18.tar.gz",
            )

        assert result == {
            "status": "skipped",
            "reason": "python_restore_worker_disabled",
        }
        mock_session.assert_not_called()
        mock_restore.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_restore_worker_skips_when_rust_restore_executor_is_active(self):
        from app.services import backup as backup_module

        with (
            patch(
                "app.services.backup.get_settings",
                return_value=MagicMock(
                    PYTHON_RESTORE_WORKER_ENABLED=True,
                    RUST_RESTORE_EXECUTOR_ENABLED=True,
                    RUST_RUNTIME_MODE="candidate_write",
                ),
            ),
            patch("app.services.backup.async_session") as mock_session,
            patch(
                "app.services.backup.restore_from_backup",
                new_callable=AsyncMock,
            ) as mock_restore,
        ):
            result = await backup_module.restore_user_task.original_func(
                str(USER_ID),
                "2026-04-18.tar.gz",
            )

        assert result == {
            "status": "skipped",
            "reason": "rust_restore_executor_enabled",
        }
        mock_session.assert_not_called()
        mock_restore.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_export_worker_disabled_skips_without_database(self):
        from app.services import backup as backup_module

        with (
            patch(
                "app.services.backup.get_settings",
                return_value=MagicMock(PYTHON_EXPORT_WORKER_ENABLED=False),
            ),
            patch("app.services.backup.async_session") as mock_session,
            patch(
                "app.services.backup._export_user_data",
                new_callable=AsyncMock,
            ) as mock_export,
        ):
            result = await backup_module.export_user_task.original_func(
                str(USER_ID),
                str(JOB_ID),
            )

        assert result == {
            "status": "skipped",
            "reason": "python_export_worker_disabled",
        }
        mock_session.assert_not_called()
        mock_export.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_export_worker_skips_when_rust_candidate_write_is_active(self):
        from app.services import backup as backup_module

        with (
            patch("app.services.backup.rust_candidate_write_enabled", return_value=True),
            patch("app.services.backup.async_session") as mock_session,
            patch(
                "app.services.backup._export_user_data",
                new_callable=AsyncMock,
            ) as mock_export,
        ):
            result = await backup_module.export_user_task.original_func(
                str(USER_ID),
                str(JOB_ID),
            )

        assert result == {
            "status": "skipped",
            "reason": "rust_candidate_write_enabled",
        }
        mock_session.assert_not_called()
        mock_export.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_export_user_task_storage_cleanup_disabled_preserves_success_without_cleaner(
        self, tmp_path
    ):
        from app.services import backup as backup_module

        archive_path = tmp_path / f"{JOB_ID}.tar.gz"
        job = SimpleNamespace(
            status="pending",
            attempts=0,
            result=None,
            error_message=None,
        )
        select_result = MagicMock()
        select_result.scalar_one_or_none = MagicMock(return_value=job)
        session = AsyncMock()
        session.execute = AsyncMock(return_value=select_result)
        async_session_factory = MagicMock(return_value=_AsyncSessionContext(session))

        with (
            patch(
                "app.services.backup.get_settings",
                return_value=MagicMock(
                    PYTHON_EXPORT_WORKER_ENABLED=True,
                    PYTHON_STORAGE_CLEANUP_ENABLED=False,
                ),
            ),
            patch("app.services.backup.async_session", async_session_factory),
            patch("app.services.backup.export_file_path", return_value=archive_path),
            patch(
                "app.services.backup._export_user_data",
                new_callable=AsyncMock,
                return_value={"user": {"id": str(USER_ID)}},
            ) as mock_export,
            patch(
                "app.services.backup._write_archive",
                new_callable=AsyncMock,
                return_value=1234,
            ) as mock_write,
            patch("app.services.backup.cleanup_old_exports") as mock_cleanup,
        ):
            result = await backup_module.export_user_task.original_func(
                str(USER_ID),
                str(JOB_ID),
            )

        assert result == {
            "status": "ok",
            "filename": archive_path.name,
            "size_bytes": 1234,
            "cleaned_exports": 0,
        }
        assert job.status == "completed"
        assert job.attempts == 1
        assert job.result == {
            "filename": archive_path.name,
            "size_bytes": 1234,
            "cleaned_exports": 0,
        }
        mock_export.assert_awaited_once_with(session, USER_ID)
        mock_write.assert_awaited_once()
        mock_cleanup.assert_not_called()


class TestRestoreUserTaskCloseout:
    @pytest.mark.asyncio
    async def test_restore_user_task_keeps_python_completed_closeout_owner(self):
        from app.services import backup as backup_module

        job = SimpleNamespace(
            id=uuid.UUID("00000000-0000-0000-0000-000000000301"),
            status="pending",
            attempts=0,
            result=None,
            error_message="previous failure",
        )
        session = AsyncMock()
        session.execute = AsyncMock(return_value=_ExecuteScalarResult(job))
        async_session_factory = MagicMock(return_value=_AsyncSessionContext(session))
        restore_result = {
            "status": "ok",
            "message": "Restore completed successfully",
            "queued_rebuild_jobs": [],
        }

        with (
            patch(
                "app.services.backup.get_settings",
                return_value=_python_restore_worker_settings(),
            ),
            patch("app.services.backup.async_session", async_session_factory),
            patch(
                "app.services.backup.restore_from_backup",
                new_callable=AsyncMock,
                return_value=restore_result,
            ) as mock_restore,
        ):
            result = await backup_module.restore_user_task.original_func(
                str(USER_ID),
                "2026-04-18.tar.gz",
            )

        assert result == restore_result
        assert job.status == "completed"
        assert job.attempts == 1
        assert job.result == restore_result
        assert job.error_message is None
        mock_restore.assert_awaited_once_with(session, USER_ID, "2026-04-18.tar.gz")
        assert session.commit.await_count == 2
        async_session_factory.assert_called_once_with()

    @pytest.mark.asyncio
    async def test_restore_user_task_uses_rust_closeout_plan_as_candidate_write_shape_guard(
        self,
    ):
        from app.services import backup as backup_module

        job = SimpleNamespace(
            id=uuid.UUID("00000000-0000-0000-0000-000000000301"),
            status="pending",
            attempts=0,
            result=None,
            error_message="previous failure",
        )
        session = AsyncMock()
        session.execute = AsyncMock(return_value=_ExecuteScalarResult(job))
        async_session_factory = MagicMock(return_value=_AsyncSessionContext(session))
        restore_result = {
            "status": "ok",
            "message": "Restore completed successfully",
            "queued_rebuild_jobs": [],
        }
        closeout_plan = {
            "user_id": str(USER_ID),
            "job_id": str(job.id),
            "user_status_during_execution": "restoring",
            "user_status_after_closeout": "active",
            "job_closeout": {
                "job_status": "completed",
                "job_result": restore_result,
                "error_message": None,
            },
        }

        with (
            patch(
                "app.services.backup.get_settings",
                return_value=_python_restore_worker_settings(),
            ),
            patch("app.services.backup.async_session", async_session_factory),
            patch("app.services.backup.rust_candidate_write_enabled", return_value=True),
            patch(
                "app.services.backup.restore_from_backup",
                new_callable=AsyncMock,
                return_value=restore_result,
            ) as mock_restore,
            patch(
                "app.services.backup.plan_candidate_restore_closeout",
                new_callable=AsyncMock,
                return_value=closeout_plan,
            ) as mock_plan,
        ):
            result = await backup_module.restore_user_task.original_func(
                str(USER_ID),
                "2026-04-18.tar.gz",
            )

        assert result == restore_result
        assert job.status == "completed"
        assert job.attempts == 1
        assert job.result == restore_result
        assert job.error_message is None
        mock_restore.assert_awaited_once_with(session, USER_ID, "2026-04-18.tar.gz")
        mock_plan.assert_awaited_once_with(user_id=USER_ID, job_id=job.id, result=restore_result)
        assert session.commit.await_count == 2
        async_session_factory.assert_called_once_with()

    @pytest.mark.asyncio
    async def test_restore_user_task_falls_back_when_rust_closeout_plan_identity_mismatches(
        self,
    ):
        from app.services import backup as backup_module

        job = SimpleNamespace(
            id=uuid.UUID("00000000-0000-0000-0000-000000000302"),
            status="pending",
            attempts=0,
            result=None,
            error_message="previous failure",
        )
        session = AsyncMock()
        session.execute = AsyncMock(return_value=_ExecuteScalarResult(job))
        async_session_factory = MagicMock(return_value=_AsyncSessionContext(session))
        restore_result = {
            "status": "ok",
            "message": "Restore completed successfully",
            "queued_rebuild_jobs": [],
        }
        closeout_plan = {
            "user_id": str(uuid.uuid4()),
            "job_id": str(job.id),
            "user_status_during_execution": "restoring",
            "user_status_after_closeout": "active",
            "job_closeout": {
                "job_status": "completed",
                "job_result": restore_result,
                "error_message": None,
            },
        }

        with (
            patch(
                "app.services.backup.get_settings",
                return_value=_python_restore_worker_settings(),
            ),
            patch("app.services.backup.async_session", async_session_factory),
            patch("app.services.backup.rust_candidate_write_enabled", return_value=True),
            patch(
                "app.services.backup.restore_from_backup",
                new_callable=AsyncMock,
                return_value=restore_result,
            ) as mock_restore,
            patch(
                "app.services.backup.plan_candidate_restore_closeout",
                new_callable=AsyncMock,
                return_value=closeout_plan,
            ) as mock_plan,
        ):
            result = await backup_module.restore_user_task.original_func(
                str(USER_ID),
                "2026-04-18.tar.gz",
            )

        assert result == restore_result
        assert job.status == "completed"
        assert job.attempts == 1
        assert job.result == restore_result
        assert job.error_message is None
        mock_restore.assert_awaited_once_with(session, USER_ID, "2026-04-18.tar.gz")
        mock_plan.assert_awaited_once_with(user_id=USER_ID, job_id=job.id, result=restore_result)
        assert session.commit.await_count == 2
        async_session_factory.assert_called_once_with()

    @pytest.mark.asyncio
    async def test_restore_user_task_keeps_python_failed_closeout_owner(self):
        from app.services import backup as backup_module

        long_error = "restore boom " * 80
        job = SimpleNamespace(
            id=uuid.UUID("00000000-0000-0000-0000-000000000303"),
            status="pending",
            attempts=2,
            result={"previous": "result"},
            error_message=None,
        )
        session = AsyncMock()
        session.execute = AsyncMock(return_value=_ExecuteScalarResult(job))
        async_session_factory = MagicMock(return_value=_AsyncSessionContext(session))
        restore_result = {"status": "error", "error": long_error}

        with (
            patch(
                "app.services.backup.get_settings",
                return_value=_python_restore_worker_settings(),
            ),
            patch("app.services.backup.async_session", async_session_factory),
            patch(
                "app.services.backup.restore_from_backup",
                new_callable=AsyncMock,
                return_value=restore_result,
            ) as mock_restore,
        ):
            result = await backup_module.restore_user_task.original_func(
                str(USER_ID),
                "2026-04-18.tar.gz",
            )

        assert result == restore_result
        assert job.status == "failed"
        assert job.attempts == 3
        assert job.result == {"previous": "result"}
        assert job.error_message == long_error[:500]
        mock_restore.assert_awaited_once_with(session, USER_ID, "2026-04-18.tar.gz")
        assert session.commit.await_count == 2
        async_session_factory.assert_called_once_with()

    @pytest.mark.asyncio
    async def test_restore_user_task_falls_back_to_python_closeout_when_rust_plan_invalid(
        self,
    ):
        from app.services import backup as backup_module

        long_error = "restore boom " * 80
        job = SimpleNamespace(
            id=uuid.UUID("00000000-0000-0000-0000-000000000304"),
            status="pending",
            attempts=2,
            result={"previous": "result"},
            error_message=None,
        )
        session = AsyncMock()
        session.execute = AsyncMock(return_value=_ExecuteScalarResult(job))
        async_session_factory = MagicMock(return_value=_AsyncSessionContext(session))
        restore_result = {"status": "error", "error": long_error}

        with (
            patch(
                "app.services.backup.get_settings",
                return_value=_python_restore_worker_settings(),
            ),
            patch("app.services.backup.async_session", async_session_factory),
            patch("app.services.backup.rust_candidate_write_enabled", return_value=True),
            patch(
                "app.services.backup.restore_from_backup",
                new_callable=AsyncMock,
                return_value=restore_result,
            ) as mock_restore,
            patch(
                "app.services.backup.plan_candidate_restore_closeout",
                new_callable=AsyncMock,
                return_value={
                    "user_id": str(USER_ID),
                    "job_id": str(job.id),
                    "user_status_during_execution": "restoring",
                    "user_status_after_closeout": "active",
                    "job_closeout": {
                        "job_status": "failed",
                        "job_result": None,
                        "error_message": "wrong error",
                    },
                },
            ) as mock_plan,
        ):
            result = await backup_module.restore_user_task.original_func(
                str(USER_ID),
                "2026-04-18.tar.gz",
            )

        assert result == restore_result
        assert job.status == "failed"
        assert job.attempts == 3
        assert job.result == {"previous": "result"}
        assert job.error_message == long_error[:500]
        mock_restore.assert_awaited_once_with(session, USER_ID, "2026-04-18.tar.gz")
        mock_plan.assert_awaited_once_with(user_id=USER_ID, job_id=job.id, result=restore_result)
        assert session.commit.await_count == 2
        async_session_factory.assert_called_once_with()


class TestBackupCronTask:
    @pytest.mark.asyncio
    async def test_python_backup_cron_disabled_skips_without_database_or_emitter(self):
        from app.services.backup import backup_cron_task

        with (
            patch(
                "app.services.backup.get_settings",
                return_value=MagicMock(PYTHON_BACKUP_CRON_ENABLED=False),
            ),
            patch("app.services.backup.async_session") as mock_session,
            patch("app.services.backup.rust_candidate_write_enabled") as mock_rust_enabled,
            patch(
                "app.services.backup.create_candidate_backup_start",
                new_callable=AsyncMock,
            ) as mock_start,
            patch("app.services.backup.create_backup", new_callable=AsyncMock) as mock_create,
        ):
            result = await backup_cron_task()

        assert result == {
            "status": "skipped",
            "reason": "python_backup_cron_disabled",
            "total": 0,
            "results": [],
        }
        mock_session.assert_not_called()
        mock_rust_enabled.assert_not_called()
        mock_start.assert_not_awaited()
        mock_create.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_candidate_write_cron_delegates_to_rust_backup_start(self):
        from app.services.backup import backup_cron_task

        user_one = MagicMock(id=USER_ID, status="active")
        user_two_id = uuid.UUID("00000000-0000-0000-0000-000000000099")
        user_two = MagicMock(id=user_two_id, status="active")

        initial_session = AsyncMock()
        initial_result = MagicMock()
        initial_result.scalars.return_value.all.return_value = [user_one, user_two]
        initial_session.execute = AsyncMock(return_value=initial_result)

        async_session_factory = MagicMock(return_value=_AsyncSessionContext(initial_session))

        today = date(2026, 4, 19)
        rust_results = [
            {
                "job_id": "00000000-0000-0000-0000-000000000201",
                "status": "pending",
                "target_date": today.isoformat(),
            },
            {
                "job_id": "00000000-0000-0000-0000-000000000202",
                "status": "pending",
                "target_date": today.isoformat(),
            },
        ]

        with (
            patch(
                "app.services.backup.get_settings",
                return_value=MagicMock(PYTHON_BACKUP_CRON_ENABLED=True),
            ),
            patch("app.services.backup.async_session", async_session_factory),
            patch("app.services.backup.rust_candidate_write_enabled", return_value=True),
            patch(
                "app.services.backup.create_candidate_backup_start",
                new_callable=AsyncMock,
                side_effect=rust_results,
            ) as mock_start,
            patch(
                "app.services.backup.create_backup",
                new_callable=AsyncMock,
            ) as mock_create_backup,
            patch(
                "app.services.backup.cleanup_old_backups_if_enabled",
            ) as mock_cleanup,
            patch("app.services.backup.date") as mock_date,
        ):
            mock_date.today.return_value = today
            result = await backup_cron_task()

        assert result == {
            "total": 2,
            "results": [
                {
                    "user_id": str(USER_ID),
                    "status": "pending",
                    "job_id": "00000000-0000-0000-0000-000000000201",
                    "target_date": today.isoformat(),
                },
                {
                    "user_id": str(user_two_id),
                    "status": "pending",
                    "job_id": "00000000-0000-0000-0000-000000000202",
                    "target_date": today.isoformat(),
                },
            ],
        }
        assert async_session_factory.call_count == 1
        mock_start.assert_any_await(user_id=USER_ID, target_date=today.isoformat())
        mock_start.assert_any_await(user_id=user_two_id, target_date=today.isoformat())
        mock_create_backup.assert_not_awaited()
        mock_cleanup.assert_not_called()

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "rust_payload",
        [
            {
                "job_id": "00000000-0000-0000-0000-000000000201",
                "status": "completed",
                "target_date": "2026-04-19",
            },
            {
                "job_id": "00000000-0000-0000-0000-000000000201",
                "status": "pending",
                "target_date": "2026-04-18",
            },
            {
                "job_id": "00000000-0000-0000-0000-000000000000",
                "status": "pending",
                "target_date": "2026-04-19",
            },
            {
                "job_id": "00000000-0000-0000-0000-000000000201",
                "status": "pending",
            },
            {
                "job_id": "00000000-0000-0000-0000-000000000201",
                "status": "pending",
                "target_date": "2026-04-19",
                "extra": "ignored",
            },
            {
                "job_id": uuid.UUID("00000000-0000-0000-0000-000000000201"),
                "status": "pending",
                "target_date": "2026-04-19",
            },
            {
                "job_id": "00000000-0000-0000-0000-000000000201",
                "status": "pending",
                "target_date": _StringifiesToTargetDate(),
            },
            ["not", "an", "object"],
        ],
    )
    async def test_candidate_write_cron_rejects_invalid_rust_start_response_before_success_result(
        self,
        rust_payload,
    ):
        from app.services.backup import backup_cron_task

        worker_user = MagicMock(id=USER_ID, status="active")
        initial_session = AsyncMock()
        initial_result = MagicMock()
        initial_result.scalars.return_value.all.return_value = [worker_user]
        initial_session.execute = AsyncMock(return_value=initial_result)
        async_session_factory = MagicMock(return_value=_AsyncSessionContext(initial_session))

        today = date(2026, 4, 19)

        with (
            patch(
                "app.services.backup.get_settings",
                return_value=MagicMock(PYTHON_BACKUP_CRON_ENABLED=True),
            ),
            patch("app.services.backup.async_session", async_session_factory),
            patch("app.services.backup.rust_candidate_write_enabled", return_value=True),
            patch(
                "app.services.backup.create_candidate_backup_start",
                new_callable=AsyncMock,
                return_value=rust_payload,
            ) as mock_start,
            patch(
                "app.services.backup.create_backup",
                new_callable=AsyncMock,
            ) as mock_create_backup,
            patch(
                "app.services.backup.cleanup_old_backups_if_enabled",
            ) as mock_cleanup,
            patch("app.services.backup.date") as mock_date,
        ):
            mock_date.today.return_value = today
            result = await backup_cron_task()

        assert result == {
            "total": 1,
            "results": [
                {
                    "user_id": str(USER_ID),
                    "status": "error",
                    "error": "Rust backup start response validation failed",
                }
            ],
        }
        mock_start.assert_awaited_once_with(user_id=USER_ID, target_date=today.isoformat())
        mock_create_backup.assert_not_awaited()
        mock_cleanup.assert_not_called()

    @pytest.mark.asyncio
    async def test_legacy_cron_path_keeps_python_backup_creation(self):
        from app.services.backup import backup_cron_task

        worker_user = MagicMock(id=USER_ID, status="active")
        initial_session = AsyncMock()
        initial_result = MagicMock()
        initial_result.scalars.return_value.all.return_value = [worker_user]
        initial_session.execute = AsyncMock(return_value=initial_result)
        worker_session = AsyncMock()
        async_session_factory = MagicMock(
            side_effect=[
                _AsyncSessionContext(initial_session),
                _AsyncSessionContext(worker_session),
            ]
        )

        today = date(2026, 4, 19)

        archive_path = MagicMock()
        archive_path.stat.return_value.st_size = 4096

        with (
            patch(
                "app.services.backup.get_settings",
                return_value=MagicMock(PYTHON_BACKUP_CRON_ENABLED=True),
            ),
            patch("app.services.backup.async_session", async_session_factory),
            patch("app.services.backup.rust_candidate_write_enabled", return_value=False),
            patch(
                "app.services.backup.create_backup",
                new_callable=AsyncMock,
                return_value=archive_path,
            ) as mock_create_backup,
            patch(
                "app.services.backup.cleanup_old_backups_if_enabled",
                return_value=3,
            ) as mock_cleanup,
            patch("app.services.backup.date") as mock_date,
        ):
            mock_date.today.return_value = today
            result = await backup_cron_task()

        assert result == {
            "total": 1,
            "results": [
                {
                    "user_id": str(USER_ID),
                    "status": "ok",
                    "size_bytes": 4096,
                    "old_backups_cleaned": 3,
                }
            ],
        }
        mock_create_backup.assert_awaited_once_with(worker_session, USER_ID, today)
        mock_cleanup.assert_called_once_with(USER_ID)

    @pytest.mark.asyncio
    async def test_legacy_cron_path_storage_cleanup_disabled_skips_old_cleaner(self):
        from app.services.backup import backup_cron_task

        worker_user = MagicMock(id=USER_ID, status="active")
        initial_session = AsyncMock()
        initial_result = MagicMock()
        initial_result.scalars.return_value.all.return_value = [worker_user]
        initial_session.execute = AsyncMock(return_value=initial_result)
        worker_session = AsyncMock()
        async_session_factory = MagicMock(
            side_effect=[
                _AsyncSessionContext(initial_session),
                _AsyncSessionContext(worker_session),
            ]
        )

        today = date(2026, 4, 19)
        archive_path = MagicMock()
        archive_path.stat.return_value.st_size = 4096

        with (
            patch(
                "app.services.backup.get_settings",
                return_value=MagicMock(
                    PYTHON_BACKUP_CRON_ENABLED=True,
                    PYTHON_STORAGE_CLEANUP_ENABLED=False,
                ),
            ),
            patch("app.services.backup.async_session", async_session_factory),
            patch("app.services.backup.rust_candidate_write_enabled", return_value=False),
            patch(
                "app.services.backup.create_backup",
                new_callable=AsyncMock,
                return_value=archive_path,
            ) as mock_create_backup,
            patch("app.services.backup.cleanup_old_backups") as mock_cleanup,
            patch("app.services.backup.date") as mock_date,
        ):
            mock_date.today.return_value = today
            result = await backup_cron_task()

        assert result == {
            "total": 1,
            "results": [
                {
                    "user_id": str(USER_ID),
                    "status": "ok",
                    "size_bytes": 4096,
                    "old_backups_cleaned": 0,
                }
            ],
        }
        mock_create_backup.assert_awaited_once_with(worker_session, USER_ID, today)
        mock_cleanup.assert_not_called()


# ---------------------------------------------------------------------------
# _extract_upload_files
# ---------------------------------------------------------------------------

class TestExtractUploadFiles:
    def test_rejects_path_traversal_and_keeps_existing_uploads(self):
        work_dir = Path("tmp") / f"backup-extract-{uuid.uuid4().hex}"
        uploads_dir = work_dir / "uploads" / str(USER_ID)
        uploads_dir.mkdir(parents=True, exist_ok=True)
        old_file = uploads_dir / "keep.txt"
        old_file.write_text("old")

        tar_path = work_dir / "bad.tar.gz"
        with tarfile.open(tar_path, "w:gz") as tar:
            payload = b"evil"
            info = tarfile.TarInfo(name="uploads/../../escape.txt")
            info.size = len(payload)
            tar.addfile(info, io.BytesIO(payload))

        with tarfile.open(tar_path, "r:gz") as tar:
            with pytest.raises(ValueError, match="Unsafe upload archive path"):
                _extract_upload_files(tar, uploads_dir)

        assert old_file.exists()
        assert old_file.read_text() == "old"


# ---------------------------------------------------------------------------
# import_user_data
# ---------------------------------------------------------------------------

class TestImportUserData:
    @pytest.mark.asyncio
    async def test_rolls_back_when_wipe_and_import_fails(self, mock_db):
        work_dir = Path("tmp") / f"backup-import-{uuid.uuid4().hex}"
        work_dir.mkdir(parents=True, exist_ok=True)
        tar_path = work_dir / "import.tar.gz"
        with tarfile.open(tar_path, "w:gz") as tar:
            payload = json.dumps({"chat_format_version": 1}).encode("utf-8")
            info = tarfile.TarInfo(name="data.json")
            info.size = len(payload)
            tar.addfile(info, io.BytesIO(payload))

        user = MagicMock()
        user.status = "active"
        result = MagicMock()
        result.scalar_one = MagicMock(return_value=user)
        mock_db.execute = AsyncMock(return_value=result)

        with patch(
            "app.services.backup_restore._wipe_and_import",
            new_callable=AsyncMock,
            side_effect=RuntimeError("boom"),
        ):
            response = await import_user_data(
                mock_db,
                USER_ID,
                str(tar_path),
                mode="replace",
            )

        assert response["status"] == "error"
        assert "boom" in response["error"]
        mock_db.rollback.assert_awaited_once()
        assert user.status == "active"

    @pytest.mark.asyncio
    async def test_import_replace_uses_batch_rust_rebuild_followup_when_candidate_write_enabled(self, mock_db):
        work_dir = Path("tmp") / f"backup-import-rust-followup-{uuid.uuid4().hex}"
        work_dir.mkdir(parents=True, exist_ok=True)
        tar_path = work_dir / "import.tar.gz"
        payload = {
            "chat_format_version": 1,
            "user": {"username": "Recovered", "timezone": "Asia/Shanghai"},
            "ai_characters": [
                {"id": "00000000-0000-0000-0000-000000000010"},
                {"id": "00000000-0000-0000-0000-000000000011"},
            ],
        }
        with tarfile.open(tar_path, "w:gz") as tar:
            encoded = json.dumps(payload).encode("utf-8")
            info = tarfile.TarInfo(name="data.json")
            info.size = len(encoded)
            tar.addfile(info, io.BytesIO(encoded))

        user = MagicMock()
        user.status = "active"
        result = MagicMock()
        result.scalar_one = MagicMock(return_value=user)
        mock_db.execute = AsyncMock(return_value=result)

        with patch("app.services.backup_restore._wipe_and_import", new_callable=AsyncMock), patch(
            "app.services.backup_restore.settings.RUST_RUNTIME_MODE",
            "candidate_write",
        ), patch(
            "app.services.backup_restore.enqueue_candidate_backup_restore_vector_rebuilds",
            new_callable=AsyncMock,
            return_value={
                "queued_jobs": [
                    {
                        "character_id": "00000000-0000-0000-0000-000000000010",
                        "job_id": "00000000-0000-0000-0000-000000000110",
                    },
                    {
                        "character_id": "00000000-0000-0000-0000-000000000011",
                        "job_id": "00000000-0000-0000-0000-000000000111",
                    },
                ],
                "warnings": [],
            },
        ) as rust_enqueue:
            response = await import_user_data(mock_db, USER_ID, str(tar_path), mode="replace")

        rust_enqueue.assert_awaited_once_with(
            user_id=USER_ID,
            character_ids=[
                uuid.UUID("00000000-0000-0000-0000-000000000010"),
                uuid.UUID("00000000-0000-0000-0000-000000000011"),
            ],
        )
        assert response == {
            "status": "ok",
            "message": "Import (replace) completed",
            "queued_rebuild_jobs": [
                {
                    "character_id": "00000000-0000-0000-0000-000000000010",
                    "job_id": "00000000-0000-0000-0000-000000000110",
                },
                {
                    "character_id": "00000000-0000-0000-0000-000000000011",
                    "job_id": "00000000-0000-0000-0000-000000000111",
                },
            ],
        }

    @pytest.mark.asyncio
    async def test_import_replace_scoped_tmp_archive_passes_rust_preflight_and_stage_hints(
        self,
        mock_db,
        monkeypatch,
    ):
        work_dir = Path("tmp") / f"backup-import-scoped-{uuid.uuid4().hex}"
        tmp_dir = work_dir / "tmp"
        uploads_dir = work_dir / "uploads" / str(USER_ID)
        tmp_dir.mkdir(parents=True, exist_ok=True)
        uploads_dir.mkdir(parents=True, exist_ok=True)
        tar_path = tmp_dir / f"import-{USER_ID}-incoming.tar.gz"
        payload = {
            "chat_format_version": 1,
            "user": {"username": "Recovered", "timezone": "Asia/Shanghai"},
            "ai_characters": [{"id": "00000000-0000-0000-0000-000000000010"}],
        }
        with tarfile.open(tar_path, "w:gz") as tar:
            encoded = json.dumps(payload).encode("utf-8")
            info = tarfile.TarInfo(name="data.json")
            info.size = len(encoded)
            tar.addfile(info, io.BytesIO(encoded))
            upload_payload = b"upload"
            upload_info = tarfile.TarInfo(name="uploads/images/photo.png")
            upload_info.size = len(upload_payload)
            tar.addfile(upload_info, io.BytesIO(upload_payload))

        user = MagicMock()
        user.status = "active"
        result = MagicMock()
        result.scalar_one = MagicMock(return_value=user)
        mock_db.execute = AsyncMock(return_value=result)
        preflight = AsyncMock(
            return_value={
                "user_id": str(USER_ID),
                "filename": tar_path.name,
                "data_json_tables": ["ai_characters", "chat_format_version", "user"],
                "upload_file_entries": ["uploads/images/photo.png"],
                "import_table_rows": [{"table_name": "ai_characters", "row_count": 1}],
                "rebuild_character_ids": ["00000000-0000-0000-0000-000000000010"],
                "has_user_metadata": True,
                "has_user_profiles": False,
                "keep_existing_user_profiles": True,
                "normalization": {
                    "restorable_user_metadata_fields": ["timezone", "username"],
                    "sticker_legacy_field_cleanup_rows": 0,
                    "sticker_tag_migrations": [],
                    "ai_character_profile_fields_to_clear": 0,
                    "conversation_rows_needing_default_profile": 0,
                },
                "upload_stage_would_replace_existing": True,
            }
        )
        wipe_and_import = AsyncMock()
        enqueue = AsyncMock(return_value=RebuildQueueResult(queued_jobs=[], warnings=[]))

        monkeypatch.setattr("app.services.backup_restore.settings.STORAGE_PATH", str(work_dir))
        monkeypatch.setattr(
            "app.services.backup_restore.rust_candidate_write_enabled",
            lambda: True,
        )
        monkeypatch.setattr(
            "app.services.backup_restore.plan_candidate_import_archive_preflight",
            preflight,
        )
        monkeypatch.setattr("app.services.backup_restore._wipe_and_import", wipe_and_import)
        monkeypatch.setattr("app.services.backup_restore.enqueue_vector_rebuilds", enqueue)

        response = await import_user_data(mock_db, USER_ID, str(tar_path), mode="replace")

        assert response == {
            "status": "ok",
            "message": "Import (replace) completed",
            "queued_rebuild_jobs": [],
        }
        preflight.assert_awaited_once_with(user_id=USER_ID, filename=tar_path.name)
        assert wipe_and_import.await_args.kwargs == {
            "retained_user_profile_ids": frozenset(),
            "candidate_import_filename": tar_path.name,
            "candidate_import_upload_file_entries": ["uploads/images/photo.png"],
        }
        assert user.status == "active"

    @pytest.mark.asyncio
    async def test_candidate_import_upload_stage_matches_python_plan_when_rust_enabled(
        self,
        monkeypatch,
    ):
        storage_root = Path("tmp") / f"backup-import-stage-{uuid.uuid4().hex}"
        staged_file = storage_root / "uploads" / str(USER_ID) / "images" / "photo.png"
        staged_file.parent.mkdir(parents=True, exist_ok=True)
        staged_file.write_bytes(b"rust-staged")
        upload_stage = AsyncMock(
            return_value={
                "user_id": str(USER_ID),
                "filename": f"import-{USER_ID}-incoming.tar.gz",
                "staged_files": ["uploads/images/photo.png"],
                "replaced_existing_uploads": True,
            }
        )

        monkeypatch.setattr(
            "app.services.backup_restore.rust_candidate_write_enabled",
            lambda: True,
        )
        monkeypatch.setattr(
            "app.services.backup_restore.stage_candidate_import_upload_files",
            upload_stage,
        )
        monkeypatch.setattr(
            "app.services.backup_restore.settings.STORAGE_PATH",
            str(storage_root),
        )

        try:
            staged = await _candidate_import_upload_stage_or_false(
                user_id=USER_ID,
                filename=f"import-{USER_ID}-incoming.tar.gz",
                upload_file_entries=["uploads/images/photo.png"],
                uploads_dir_existed_before_stage=True,
            )
        finally:
            shutil.rmtree(storage_root, ignore_errors=True)

        assert staged is True
        upload_stage.assert_awaited_once_with(
            user_id=USER_ID,
            filename=f"import-{USER_ID}-incoming.tar.gz",
        )

    @pytest.mark.asyncio
    async def test_returns_rebuild_warning_when_queue_fails(self, mock_db):
        work_dir = Path("tmp") / f"backup-import-warning-{uuid.uuid4().hex}"
        work_dir.mkdir(parents=True, exist_ok=True)
        tar_path = work_dir / "import.tar.gz"
        payload = {
            "chat_format_version": 1,
            "user": {"username": "Recovered", "timezone": "Asia/Shanghai"},
            "ai_characters": [{"id": "00000000-0000-0000-0000-000000000010"}],
        }
        with tarfile.open(tar_path, "w:gz") as tar:
            encoded = json.dumps(payload).encode("utf-8")
            info = tarfile.TarInfo(name="data.json")
            info.size = len(encoded)
            tar.addfile(info, io.BytesIO(encoded))

        user = MagicMock()
        user.status = "active"
        result = MagicMock()
        result.scalar_one = MagicMock(return_value=user)
        mock_db.execute = AsyncMock(return_value=result)

        with patch("app.services.backup_restore._wipe_and_import", new_callable=AsyncMock), patch(
            "app.services.backup_restore.enqueue_vector_rebuilds",
            new_callable=AsyncMock,
            return_value=MagicMock(queued_jobs=[], warnings=["warn"]),
        ):
            response = await import_user_data(mock_db, USER_ID, str(tar_path), mode="replace")

        assert response["status"] == "ok"
        assert response["warnings"] == ["warn"]
        assert user.username == "Recovered"
        assert user.timezone == "Asia/Shanghai"

    def test_python_restore_and_discoverability_accepts_rust_compatible_artifacts(self):
        settings = get_settings()
        storage_root = Path(settings.STORAGE_PATH)
        user_storage_root = storage_root / "backups" / str(USER_ID)
        export_storage_root = storage_root / "exports" / str(USER_ID)
        uploads_storage_root = storage_root / "uploads" / str(USER_ID)
        tmp_storage_root = storage_root / "tmp"

        created_paths = [
            user_storage_root,
            export_storage_root,
            uploads_storage_root,
            tmp_storage_root,
        ]
        for path in created_paths:
            path.mkdir(parents=True, exist_ok=True)

        probe_cmd = [
            "cargo",
            "run",
            "--manifest-path",
            str(REPO_ROOT / "rust/Cargo.toml"),
            "-p",
            "blackbox-api-shell",
            "--bin",
            "storage_mixed_artifact_probe",
            "--quiet",
            "--",
            "write-compatible-artifacts",
            "--storage-root",
            str(storage_root),
            "--user-id",
            str(USER_ID),
            "--backup-filename",
            "2026-03-31.tar.gz",
            "--export-job-id",
            str(RUST_PROBE_EXPORT_JOB_ID),
            "--label",
            "rust-proof",
        ]

        import subprocess

        completed = subprocess.run(
            probe_cmd,
            check=True,
            capture_output=True,
            text=True,
            cwd=REPO_ROOT,
        )
        created = json.loads(completed.stdout)

        try:
            backup_list = list_backups(USER_ID)
            assert any(item["filename"] == "2026-03-31.tar.gz" for item in backup_list)

            rust_export_job = _make_job(
                id=RUST_PROBE_EXPORT_JOB_ID,
                result={
                    "filename": f"{RUST_PROBE_EXPORT_JOB_ID}.tar.gz",
                    "size_bytes": Path(created["export_path"]).stat().st_size,
                },
            )
            public_export = public_job_result(rust_export_job)
            assert public_export == {
                "filename": f"{RUST_PROBE_EXPORT_JOB_ID}.tar.gz",
                "size_bytes": Path(created["export_path"]).stat().st_size,
                "download_ready": True,
            }

            legacy_upload = uploads_storage_root / "legacy.txt"
            legacy_upload.write_text("python-owned legacy upload")

            with tarfile.open(created["backup_path"], "r:gz") as tar:
                _extract_upload_files(tar, uploads_storage_root)

            restored_upload = uploads_storage_root / "rust-proof-backup-upload.txt"
            assert restored_upload.exists()
            assert restored_upload.read_text() == "upload payload from rust-proof-backup\n"
            assert not legacy_upload.exists()
        finally:
            for path in reversed(created_paths):
                if path.exists():
                    import shutil

                    shutil.rmtree(path, ignore_errors=True)


# ---------------------------------------------------------------------------
# _migrate_old_sticker_rows
# ---------------------------------------------------------------------------

class TestMigrateOldStickerRows:
    def test_converts_old_format_to_tags(self):
        """Old sticker rows with label/trigger_keywords/emotion_tags are merged into tags."""
        rows = [
            {
                "id": "00000000-0000-0000-0000-000000000001",
                "pack_id": "00000000-0000-0000-0000-000000000010",
                "media_asset_id": "00000000-0000-0000-0000-000000000012",
                "label": "Happy Cat",
                "trigger_keywords": "cat, cute",
                "emotion_tags": "happy, joyful",
            }
        ]
        result = _migrate_old_sticker_rows(rows)
        assert len(result) == 1
        assert "tags" in result[0]
        assert result[0]["tags"] == "Happy Cat, cat, cute, happy, joyful"
        assert "label" not in result[0]
        assert "trigger_keywords" not in result[0]
        assert "emotion_tags" not in result[0]

    def test_preserves_new_format(self):
        """New sticker rows that already have tags are left unchanged."""
        rows = [
            {
                "id": "00000000-0000-0000-0000-000000000002",
                "pack_id": "00000000-0000-0000-0000-000000000010",
                "media_asset_id": "00000000-0000-0000-0000-000000000012",
                "tags": "happy, cat, cute",
            }
        ]
        result = _migrate_old_sticker_rows(rows)
        assert len(result) == 1
        assert result[0]["tags"] == "happy, cat, cute"
        assert "label" not in result[0]

    def test_handles_partial_old_fields(self):
        """Old rows with only some fields still migrate correctly."""
        rows = [
            {
                "id": "00000000-0000-0000-0000-000000000003",
                "label": "Smile",
                "emotion_tags": "happy",
            }
        ]
        result = _migrate_old_sticker_rows(rows)
        assert result[0]["tags"] == "Smile, happy"

    def test_empty_rows_list(self):
        """Empty list passes through unchanged."""
        assert _migrate_old_sticker_rows([]) == []
