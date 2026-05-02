from pathlib import Path
import uuid
from unittest.mock import AsyncMock

import pytest

from app.services.backup_restore import enqueue_vector_rebuilds, restore_from_backup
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


@pytest.mark.asyncio
async def test_restore_from_backup_missing_file_rejects_non_object_rust_payload(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr(
        "app.services.backup_restore._backup_dir",
        lambda user_id: Path("/tmp/blackbox-backup-restore-missing-list"),
    )
    monkeypatch.setattr(
        "app.services.backup_restore.rust_candidate_write_enabled",
        lambda: True,
    )
    monkeypatch.setattr(
        "app.services.backup_restore.materialize_candidate_restore_backup_not_found_detail",
        AsyncMock(return_value=["invalid-payload"]),
    )

    with pytest.raises(
        CandidateWriteClientError,
        match="Rust restore backup-not-found response validation failed",
    ):
        await restore_from_backup(mock_db, USER_ID, "missing.tar.gz")


@pytest.mark.asyncio
async def test_restore_from_backup_missing_file_rejects_bool_status_code_rust_payload(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr(
        "app.services.backup_restore._backup_dir",
        lambda user_id: Path("/tmp/blackbox-backup-restore-missing-bool"),
    )
    monkeypatch.setattr(
        "app.services.backup_restore.rust_candidate_write_enabled",
        lambda: True,
    )
    monkeypatch.setattr(
        "app.services.backup_restore.materialize_candidate_restore_backup_not_found_detail",
        AsyncMock(return_value={"status_code": True, "detail": "Backup not found"}),
    )

    with pytest.raises(
        CandidateWriteClientError,
        match="Rust restore backup-not-found response validation failed",
    ):
        await restore_from_backup(mock_db, USER_ID, "missing.tar.gz")


@pytest.mark.asyncio
async def test_restore_from_backup_missing_file_rejects_out_of_range_status_code_rust_payload(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr(
        "app.services.backup_restore._backup_dir",
        lambda user_id: Path("/tmp/blackbox-backup-restore-missing-range"),
    )
    monkeypatch.setattr(
        "app.services.backup_restore.rust_candidate_write_enabled",
        lambda: True,
    )
    monkeypatch.setattr(
        "app.services.backup_restore.materialize_candidate_restore_backup_not_found_detail",
        AsyncMock(return_value={"status_code": 42, "detail": "Backup not found"}),
    )

    with pytest.raises(
        CandidateWriteClientError,
        match="Rust restore backup-not-found response validation failed",
    ):
        await restore_from_backup(mock_db, USER_ID, "missing.tar.gz")


@pytest.mark.asyncio
async def test_restore_from_backup_missing_file_rejects_success_status_code_rust_payload(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr(
        "app.services.backup_restore._backup_dir",
        lambda user_id: Path("/tmp/blackbox-backup-restore-missing-success"),
    )
    monkeypatch.setattr(
        "app.services.backup_restore.rust_candidate_write_enabled",
        lambda: True,
    )
    monkeypatch.setattr(
        "app.services.backup_restore.materialize_candidate_restore_backup_not_found_detail",
        AsyncMock(return_value={"status_code": 200, "detail": "Backup not found"}),
    )

    with pytest.raises(
        CandidateWriteClientError,
        match="Rust restore backup-not-found response validation failed",
    ):
        await restore_from_backup(mock_db, USER_ID, "missing.tar.gz")


@pytest.mark.asyncio
async def test_restore_from_backup_missing_file_rejects_wrong_error_status_code_rust_payload(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr(
        "app.services.backup_restore._backup_dir",
        lambda user_id: Path("/tmp/blackbox-backup-restore-missing-wrong-error"),
    )
    monkeypatch.setattr(
        "app.services.backup_restore.rust_candidate_write_enabled",
        lambda: True,
    )
    monkeypatch.setattr(
        "app.services.backup_restore.materialize_candidate_restore_backup_not_found_detail",
        AsyncMock(return_value={"status_code": 500, "detail": "Backup not found"}),
    )

    with pytest.raises(
        CandidateWriteClientError,
        match="Rust restore backup-not-found response validation failed",
    ):
        await restore_from_backup(mock_db, USER_ID, "missing.tar.gz")


@pytest.mark.asyncio
async def test_restore_from_backup_missing_file_rejects_wrong_detail_rust_payload(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr(
        "app.services.backup_restore._backup_dir",
        lambda user_id: Path("/tmp/blackbox-backup-restore-missing-wrong-detail"),
    )
    monkeypatch.setattr(
        "app.services.backup_restore.rust_candidate_write_enabled",
        lambda: True,
    )
    monkeypatch.setattr(
        "app.services.backup_restore.materialize_candidate_restore_backup_not_found_detail",
        AsyncMock(return_value={"status_code": 404, "detail": "Restore source missing"}),
    )

    with pytest.raises(
        CandidateWriteClientError,
        match="Rust restore backup-not-found response validation failed",
    ):
        await restore_from_backup(mock_db, USER_ID, "missing.tar.gz")


@pytest.mark.asyncio
async def test_restore_from_backup_missing_file_rejects_unexpected_extra_key_rust_payload(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr(
        "app.services.backup_restore._backup_dir",
        lambda user_id: Path("/tmp/blackbox-backup-restore-missing-extra-key"),
    )
    monkeypatch.setattr(
        "app.services.backup_restore.rust_candidate_write_enabled",
        lambda: True,
    )
    monkeypatch.setattr(
        "app.services.backup_restore.materialize_candidate_restore_backup_not_found_detail",
        AsyncMock(
            return_value={
                "status_code": 404,
                "detail": "Backup not found",
                "extra": "unexpected",
            }
        ),
    )

    with pytest.raises(
        CandidateWriteClientError,
        match="Rust restore backup-not-found response validation failed",
    ):
        await restore_from_backup(mock_db, USER_ID, "missing.tar.gz")


@pytest.mark.asyncio
async def test_enqueue_vector_rebuilds_candidate_write_uses_batch_rust_followup(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr("app.services.backup_restore.settings.RUST_RUNTIME_MODE", "candidate_write")
    rust_enqueue = AsyncMock(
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
        }
    )
    monkeypatch.setattr(
        "app.services.backup_restore.enqueue_candidate_backup_restore_vector_rebuilds",
        rust_enqueue,
    )

    result = await enqueue_vector_rebuilds(
        mock_db,
        USER_ID,
        [
            uuid.UUID("00000000-0000-0000-0000-000000000010"),
            uuid.UUID("00000000-0000-0000-0000-000000000010"),
            uuid.UUID("00000000-0000-0000-0000-000000000011"),
        ],
    )

    rust_enqueue.assert_awaited_once_with(
        user_id=USER_ID,
        character_ids=[
            uuid.UUID("00000000-0000-0000-0000-000000000010"),
            uuid.UUID("00000000-0000-0000-0000-000000000011"),
        ],
    )
    assert result.queued_jobs == [
        {
            "character_id": "00000000-0000-0000-0000-000000000010",
            "job_id": "00000000-0000-0000-0000-000000000110",
        },
        {
            "character_id": "00000000-0000-0000-0000-000000000011",
            "job_id": "00000000-0000-0000-0000-000000000111",
        },
    ]
    assert result.warnings == []
    mock_db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_enqueue_vector_rebuilds_candidate_write_rejects_invalid_rust_followup_payload(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr("app.services.backup_restore.settings.RUST_RUNTIME_MODE", "candidate_write")
    monkeypatch.setattr(
        "app.services.backup_restore.enqueue_candidate_backup_restore_vector_rebuilds",
        AsyncMock(
            return_value={
                "queued_jobs": [{"character_id": "00000000-0000-0000-0000-000000000010"}],
                "warnings": ["warn"],
            }
        ),
    )

    with pytest.raises(
        CandidateWriteClientError,
        match="Rust backup-restore vector rebuild enqueue response validation failed",
    ):
        await enqueue_vector_rebuilds(
            mock_db,
            USER_ID,
            [uuid.UUID("00000000-0000-0000-0000-000000000010")],
        )


@pytest.mark.asyncio
async def test_enqueue_vector_rebuilds_candidate_write_rejects_unexpected_top_level_key(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr("app.services.backup_restore.settings.RUST_RUNTIME_MODE", "candidate_write")
    monkeypatch.setattr(
        "app.services.backup_restore.enqueue_candidate_backup_restore_vector_rebuilds",
        AsyncMock(
            return_value={
                "queued_jobs": [
                    {
                        "character_id": "00000000-0000-0000-0000-000000000010",
                        "job_id": "00000000-0000-0000-0000-000000000110",
                    }
                ],
                "warnings": [],
                "extra": "unexpected",
            }
        ),
    )

    with pytest.raises(
        CandidateWriteClientError,
        match="Rust backup-restore vector rebuild enqueue response validation failed",
    ):
        await enqueue_vector_rebuilds(
            mock_db,
            USER_ID,
            [uuid.UUID("00000000-0000-0000-0000-000000000010")],
        )


@pytest.mark.asyncio
async def test_enqueue_vector_rebuilds_candidate_write_rejects_missing_warnings_key(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr("app.services.backup_restore.settings.RUST_RUNTIME_MODE", "candidate_write")
    monkeypatch.setattr(
        "app.services.backup_restore.enqueue_candidate_backup_restore_vector_rebuilds",
        AsyncMock(
            return_value={
                "queued_jobs": [
                    {
                        "character_id": "00000000-0000-0000-0000-000000000010",
                        "job_id": "00000000-0000-0000-0000-000000000110",
                    }
                ]
            }
        ),
    )

    with pytest.raises(
        CandidateWriteClientError,
        match="Rust backup-restore vector rebuild enqueue response validation failed",
    ):
        await enqueue_vector_rebuilds(
            mock_db,
            USER_ID,
            [uuid.UUID("00000000-0000-0000-0000-000000000010")],
        )


@pytest.mark.asyncio
async def test_enqueue_vector_rebuilds_candidate_write_rejects_unexpected_queued_job_key(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr("app.services.backup_restore.settings.RUST_RUNTIME_MODE", "candidate_write")
    monkeypatch.setattr(
        "app.services.backup_restore.enqueue_candidate_backup_restore_vector_rebuilds",
        AsyncMock(
            return_value={
                "queued_jobs": [
                    {
                        "character_id": "00000000-0000-0000-0000-000000000010",
                        "job_id": "00000000-0000-0000-0000-000000000110",
                        "extra": "unexpected",
                    }
                ],
                "warnings": [],
            }
        ),
    )

    with pytest.raises(
        CandidateWriteClientError,
        match="Rust backup-restore vector rebuild enqueue response validation failed",
    ):
        await enqueue_vector_rebuilds(
            mock_db,
            USER_ID,
            [uuid.UUID("00000000-0000-0000-0000-000000000010")],
        )


@pytest.mark.asyncio
async def test_enqueue_vector_rebuilds_candidate_write_rejects_invalid_character_id_uuid(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr("app.services.backup_restore.settings.RUST_RUNTIME_MODE", "candidate_write")
    monkeypatch.setattr(
        "app.services.backup_restore.enqueue_candidate_backup_restore_vector_rebuilds",
        AsyncMock(
            return_value={
                "queued_jobs": [
                    {
                        "character_id": "not-a-uuid",
                        "job_id": "00000000-0000-0000-0000-000000000110",
                    }
                ],
                "warnings": [],
            }
        ),
    )

    with pytest.raises(
        CandidateWriteClientError,
        match="Rust backup-restore vector rebuild enqueue response validation failed",
    ):
        await enqueue_vector_rebuilds(
            mock_db,
            USER_ID,
            [uuid.UUID("00000000-0000-0000-0000-000000000010")],
        )


@pytest.mark.asyncio
async def test_enqueue_vector_rebuilds_candidate_write_rejects_invalid_job_id_uuid(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr("app.services.backup_restore.settings.RUST_RUNTIME_MODE", "candidate_write")
    monkeypatch.setattr(
        "app.services.backup_restore.enqueue_candidate_backup_restore_vector_rebuilds",
        AsyncMock(
            return_value={
                "queued_jobs": [
                    {
                        "character_id": "00000000-0000-0000-0000-000000000010",
                        "job_id": "not-a-uuid",
                    }
                ],
                "warnings": [],
            }
        ),
    )

    with pytest.raises(
        CandidateWriteClientError,
        match="Rust backup-restore vector rebuild enqueue response validation failed",
    ):
        await enqueue_vector_rebuilds(
            mock_db,
            USER_ID,
            [uuid.UUID("00000000-0000-0000-0000-000000000010")],
        )


@pytest.mark.asyncio
async def test_enqueue_vector_rebuilds_candidate_write_rejects_nil_followup_ids(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr("app.services.backup_restore.settings.RUST_RUNTIME_MODE", "candidate_write")
    monkeypatch.setattr(
        "app.services.backup_restore.enqueue_candidate_backup_restore_vector_rebuilds",
        AsyncMock(
            return_value={
                "queued_jobs": [
                    {
                        "character_id": "00000000-0000-0000-0000-000000000010",
                        "job_id": "00000000-0000-0000-0000-000000000000",
                    }
                ],
                "warnings": [],
            }
        ),
    )

    with pytest.raises(
        CandidateWriteClientError,
        match="Rust backup-restore vector rebuild enqueue response validation failed",
    ):
        await enqueue_vector_rebuilds(
            mock_db,
            USER_ID,
            [uuid.UUID("00000000-0000-0000-0000-000000000010")],
        )


@pytest.mark.asyncio
async def test_enqueue_vector_rebuilds_filters_nil_character_ids_before_rust_followup(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr("app.services.backup_restore.settings.RUST_RUNTIME_MODE", "candidate_write")
    rust_enqueue = AsyncMock(
        return_value={
            "queued_jobs": [
                {
                    "character_id": "00000000-0000-0000-0000-000000000010",
                    "job_id": "00000000-0000-0000-0000-000000000110",
                }
            ],
            "warnings": [],
        }
    )
    monkeypatch.setattr(
        "app.services.backup_restore.enqueue_candidate_backup_restore_vector_rebuilds",
        rust_enqueue,
    )

    result = await enqueue_vector_rebuilds(
        mock_db,
        USER_ID,
        [
            uuid.UUID("00000000-0000-0000-0000-000000000000"),
            uuid.UUID("00000000-0000-0000-0000-000000000010"),
        ],
    )

    rust_enqueue.assert_awaited_once_with(
        user_id=USER_ID,
        character_ids=[uuid.UUID("00000000-0000-0000-0000-000000000010")],
    )
    assert result.queued_jobs == [
        {
            "character_id": "00000000-0000-0000-0000-000000000010",
            "job_id": "00000000-0000-0000-0000-000000000110",
        }
    ]
    assert result.warnings == []


@pytest.mark.asyncio
async def test_enqueue_vector_rebuilds_candidate_write_rejects_unrequested_character_id(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr("app.services.backup_restore.settings.RUST_RUNTIME_MODE", "candidate_write")
    monkeypatch.setattr(
        "app.services.backup_restore.enqueue_candidate_backup_restore_vector_rebuilds",
        AsyncMock(
            return_value={
                "queued_jobs": [
                    {
                        "character_id": "00000000-0000-0000-0000-000000000099",
                        "job_id": "00000000-0000-0000-0000-000000000110",
                    }
                ],
                "warnings": [],
            }
        ),
    )

    with pytest.raises(
        CandidateWriteClientError,
        match="Rust backup-restore vector rebuild enqueue response validation failed",
    ):
        await enqueue_vector_rebuilds(
            mock_db,
            USER_ID,
            [uuid.UUID("00000000-0000-0000-0000-000000000010")],
        )


@pytest.mark.asyncio
async def test_enqueue_vector_rebuilds_candidate_write_rejects_duplicate_character_id(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr("app.services.backup_restore.settings.RUST_RUNTIME_MODE", "candidate_write")
    monkeypatch.setattr(
        "app.services.backup_restore.enqueue_candidate_backup_restore_vector_rebuilds",
        AsyncMock(
            return_value={
                "queued_jobs": [
                    {
                        "character_id": "00000000-0000-0000-0000-000000000010",
                        "job_id": "00000000-0000-0000-0000-000000000110",
                    },
                    {
                        "character_id": "00000000-0000-0000-0000-000000000010",
                        "job_id": "00000000-0000-0000-0000-000000000111",
                    },
                ],
                "warnings": [],
            }
        ),
    )

    with pytest.raises(
        CandidateWriteClientError,
        match="Rust backup-restore vector rebuild enqueue response validation failed",
    ):
        await enqueue_vector_rebuilds(
            mock_db,
            USER_ID,
            [uuid.UUID("00000000-0000-0000-0000-000000000010")],
        )


@pytest.mark.asyncio
async def test_enqueue_vector_rebuilds_candidate_write_rejects_reordered_queued_jobs(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr("app.services.backup_restore.settings.RUST_RUNTIME_MODE", "candidate_write")
    monkeypatch.setattr(
        "app.services.backup_restore.enqueue_candidate_backup_restore_vector_rebuilds",
        AsyncMock(
            return_value={
                "queued_jobs": [
                    {
                        "character_id": "00000000-0000-0000-0000-000000000011",
                        "job_id": "00000000-0000-0000-0000-000000000111",
                    },
                    {
                        "character_id": "00000000-0000-0000-0000-000000000010",
                        "job_id": "00000000-0000-0000-0000-000000000110",
                    },
                ],
                "warnings": [],
            }
        ),
    )

    with pytest.raises(
        CandidateWriteClientError,
        match="Rust backup-restore vector rebuild enqueue response validation failed",
    ):
        await enqueue_vector_rebuilds(
            mock_db,
            USER_ID,
            [
                uuid.UUID("00000000-0000-0000-0000-000000000010"),
                uuid.UUID("00000000-0000-0000-0000-000000000011"),
            ],
        )


@pytest.mark.asyncio
async def test_enqueue_vector_rebuilds_candidate_write_rejects_missing_job_without_warning(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr("app.services.backup_restore.settings.RUST_RUNTIME_MODE", "candidate_write")
    monkeypatch.setattr(
        "app.services.backup_restore.enqueue_candidate_backup_restore_vector_rebuilds",
        AsyncMock(
            return_value={
                "queued_jobs": [
                    {
                        "character_id": "00000000-0000-0000-0000-000000000010",
                        "job_id": "00000000-0000-0000-0000-000000000110",
                    }
                ],
                "warnings": [],
            }
        ),
    )

    with pytest.raises(
        CandidateWriteClientError,
        match="Rust backup-restore vector rebuild enqueue response validation failed",
    ):
        await enqueue_vector_rebuilds(
            mock_db,
            USER_ID,
            [
                uuid.UUID("00000000-0000-0000-0000-000000000010"),
                uuid.UUID("00000000-0000-0000-0000-000000000011"),
            ],
        )


@pytest.mark.asyncio
async def test_enqueue_vector_rebuilds_candidate_write_rejects_spurious_warning(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr("app.services.backup_restore.settings.RUST_RUNTIME_MODE", "candidate_write")
    monkeypatch.setattr(
        "app.services.backup_restore.enqueue_candidate_backup_restore_vector_rebuilds",
        AsyncMock(
            return_value={
                "queued_jobs": [
                    {
                        "character_id": "00000000-0000-0000-0000-000000000010",
                        "job_id": "00000000-0000-0000-0000-000000000110",
                    }
                ],
                "warnings": ["warning without a missing requested character"],
            }
        ),
    )

    with pytest.raises(
        CandidateWriteClientError,
        match="Rust backup-restore vector rebuild enqueue response validation failed",
    ):
        await enqueue_vector_rebuilds(
            mock_db,
            USER_ID,
            [uuid.UUID("00000000-0000-0000-0000-000000000010")],
        )


@pytest.mark.asyncio
async def test_enqueue_vector_rebuilds_candidate_write_accepts_partial_requested_jobs(
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr("app.services.backup_restore.settings.RUST_RUNTIME_MODE", "candidate_write")
    monkeypatch.setattr(
        "app.services.backup_restore.enqueue_candidate_backup_restore_vector_rebuilds",
        AsyncMock(
            return_value={
                "queued_jobs": [
                    {
                        "character_id": "00000000-0000-0000-0000-000000000010",
                        "job_id": "00000000-0000-0000-0000-000000000110",
                    }
                ],
                "warnings": [
                    "Failed to queue vector rebuild for character 00000000-0000-0000-0000-000000000011: ownership gate violation"
                ],
            }
        ),
    )

    result = await enqueue_vector_rebuilds(
        mock_db,
        USER_ID,
        [
            uuid.UUID("00000000-0000-0000-0000-000000000010"),
            uuid.UUID("00000000-0000-0000-0000-000000000011"),
        ],
    )

    assert result.queued_jobs == [
        {
            "character_id": "00000000-0000-0000-0000-000000000010",
            "job_id": "00000000-0000-0000-0000-000000000110",
        }
    ]
    assert result.warnings == [
        "Failed to queue vector rebuild for character 00000000-0000-0000-0000-000000000011: ownership gate violation"
    ]


@pytest.mark.asyncio
async def test_enqueue_vector_rebuilds_returns_empty_without_characters(mock_db, monkeypatch):
    monkeypatch.setattr("app.services.backup_restore.settings.RUST_RUNTIME_MODE", "candidate_write")
    rust_enqueue = AsyncMock()
    monkeypatch.setattr(
        "app.services.backup_restore.enqueue_candidate_backup_restore_vector_rebuilds",
        rust_enqueue,
    )

    result = await enqueue_vector_rebuilds(mock_db, USER_ID, [])

    assert result.queued_jobs == []
    assert result.warnings == []
    rust_enqueue.assert_not_awaited()
