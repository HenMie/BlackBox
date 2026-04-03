from pathlib import Path
from unittest.mock import AsyncMock

import pytest

from app.services.backup_restore import restore_from_backup
from app.services.rust_candidate_write import CandidateWriteClientError
from tests.conftest import USER_ID


@pytest.mark.asyncio
async def test_restore_from_backup_missing_file_keeps_legacy_detail_when_candidate_write_disabled(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr(
        "app.services.backup_restore._backup_dir",
        lambda user_id: Path("/tmp/blackbox-backup-restore-missing-off"),
    )
    monkeypatch.setattr(
        "app.services.backup_restore.rust_candidate_write_enabled",
        lambda: False,
    )

    result = await restore_from_backup(mock_db, USER_ID, "missing.tar.gz")

    assert result == {"status": "error", "error": "Backup file not found"}
    mock_db.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_restore_from_backup_missing_file_uses_rust_detail_when_candidate_write_enabled(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr(
        "app.services.backup_restore._backup_dir",
        lambda user_id: Path("/tmp/blackbox-backup-restore-missing-on"),
    )
    monkeypatch.setattr(
        "app.services.backup_restore.rust_candidate_write_enabled",
        lambda: True,
    )
    materialize = AsyncMock(return_value={"status_code": 404, "detail": "Backup not found"})
    monkeypatch.setattr(
        "app.services.backup_restore.materialize_candidate_restore_backup_not_found_detail",
        materialize,
    )

    result = await restore_from_backup(mock_db, USER_ID, "missing.tar.gz")

    assert result == {"status": "error", "error": "Backup not found"}
    materialize.assert_awaited_once_with()
    mock_db.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_restore_from_backup_missing_file_rejects_invalid_rust_payload(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr(
        "app.services.backup_restore._backup_dir",
        lambda user_id: Path("/tmp/blackbox-backup-restore-missing-invalid"),
    )
    monkeypatch.setattr(
        "app.services.backup_restore.rust_candidate_write_enabled",
        lambda: True,
    )
    monkeypatch.setattr(
        "app.services.backup_restore.materialize_candidate_restore_backup_not_found_detail",
        AsyncMock(return_value={"status_code": "404", "detail": None}),
    )

    with pytest.raises(
        CandidateWriteClientError,
        match="Rust restore backup-not-found response validation failed",
    ):
        await restore_from_backup(mock_db, USER_ID, "missing.tar.gz")
