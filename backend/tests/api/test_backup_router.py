"""Tests for the backup/data router."""

import json
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.config import get_settings
from app.models.token_usage import AsyncJob
from app.schemas.backup import ExportHistoryItem
from app.services.backup import EXPORT_FAILURE_MESSAGE
from app.services.rust_candidate_write import CandidateWriteClientError
from tests.conftest import USER_ID


JOB_ID = uuid.UUID("00000000-0000-0000-0000-000000000070")
FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
EXPORT_DOWNLOAD_NOT_READY_FIXTURE = json.loads(
    (FIXTURES_DIR / "async_job_export_download_not_ready_contracts.json").read_text()
)
EXPORT_DOWNLOAD_MISSING_FILE_FIXTURE = json.loads(
    (FIXTURES_DIR / "async_job_export_download_missing_file_error_contracts.json").read_text()
)
EXPORT_START_FIXTURE = json.loads(
    (FIXTURES_DIR / "async_job_export_start_contracts.json").read_text()
)
RESTORE_START_FIXTURE = json.loads(
    (FIXTURES_DIR / "async_job_restore_start_contracts.json").read_text()
)
RESTORE_ERROR_FIXTURE = json.loads(
    (FIXTURES_DIR / "async_job_restore_error_contracts.json").read_text()
)
IMPORT_SUCCESS_FIXTURE = json.loads(
    (FIXTURES_DIR / "async_job_import_success_contracts.json").read_text()
)
IMPORT_ERROR_FIXTURE = json.loads(
    (FIXTURES_DIR / "async_job_import_error_contracts.json").read_text()
)
BACKUP_LIST_FIXTURE = json.loads(
    (FIXTURES_DIR / "backup_list_contracts.json").read_text()
)
BACKUP_START_FIXTURE = json.loads(
    (FIXTURES_DIR / "async_job_backup_start_contracts.json").read_text()
)


class _StringifiesToExpectedStartValue:
    def __init__(self, value: str) -> None:
        self.value = value

    def __str__(self) -> str:
        return self.value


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
        created_at=datetime(2026, 2, 9, tzinfo=timezone.utc),
        updated_at=datetime(2026, 2, 9, tzinfo=timezone.utc),
    )
    defaults.update(overrides)
    job = AsyncJob()
    for k, v in defaults.items():
        setattr(job, k, v)
    return job


def _mock_candidate_start_job(
    mock_db,
    *,
    job_id: uuid.UUID = JOB_ID,
    user_id: uuid.UUID = USER_ID,
    job_type: str,
    status: str = "pending",
    payload: dict | None = None,
) -> AsyncJob:
    job = _make_job(
        id=job_id,
        user_id=user_id,
        job_type=job_type,
        status=status,
        payload=payload,
        result=None,
        error_message=None,
    )
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=job)
    mock_db.execute = AsyncMock(return_value=result)
    return job


@pytest.fixture
async def client(mock_db, mock_user):
    """Local compatibility app for historical backup router behavior tests.

    G047 removes public /api/v1/data ingress from app.main, but the Python
    backup router/service code remains importable as compatibility/reference
    coverage for residual worker/runtime paths. Endpoint-style tests in this
    module exercise that local app instead of re-mounting routes on the shipped
    FastAPI app.
    """
    from httpx import ASGITransport, AsyncClient

    from app.db import get_db
    from app.deps import get_current_user
    from app.routers import backup as backup_router
    from tests.conftest import create_compat_test_app

    compat_app = create_compat_test_app(routers=(backup_router.router,))

    async def _override_db():
        yield mock_db

    compat_app.dependency_overrides[get_db] = _override_db
    compat_app.dependency_overrides[get_current_user] = lambda: mock_user

    transport = ASGITransport(app=compat_app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    compat_app.dependency_overrides.clear()


def test_candidate_start_payload_rejects_non_string_fields():
    from app.routers import backup as backup_router

    expected_export_message = "Export job started. Check status with GET /api/v1/data/jobs/{job_id}."
    expected_restore_message = "Restore job started. Your data will be read-only during restore."

    cases = [
        (
            backup_router._validate_candidate_backup_start_payload,
            {
                "job_id": JOB_ID,
                "status": "pending",
                "target_date": "2026-04-15",
            },
            {"target_date": "2026-04-15"},
            "Rust backup start response validation failed",
        ),
        (
            backup_router._validate_candidate_backup_start_payload,
            {
                "job_id": str(JOB_ID),
                "status": "pending",
                "target_date": _StringifiesToExpectedStartValue("2026-04-15"),
            },
            {"target_date": "2026-04-15"},
            "Rust backup start response validation failed",
        ),
        (
            backup_router._validate_candidate_export_start_payload,
            {
                "job_id": str(JOB_ID),
                "status": "pending",
                "message": _StringifiesToExpectedStartValue(expected_export_message),
            },
            {},
            "Rust export start response validation failed",
        ),
        (
            backup_router._validate_candidate_restore_start_payload,
            {
                "job_id": str(JOB_ID),
                "status": _StringifiesToExpectedStartValue("pending"),
                "message": expected_restore_message,
            },
            {},
            "Rust restore start response validation failed",
        ),
    ]

    for validator, payload, kwargs, error_detail in cases:
        with pytest.raises(ValueError, match=error_detail):
            validator(payload, **kwargs)


def test_data_public_ingress_routes_are_not_mounted_in_python_fastapi():
    """G047 retires all Python FastAPI public /api/v1/data ingress routes."""
    from app.main import app

    mounted = {
        (getattr(route, "path", None), frozenset(getattr(route, "methods", set()) or set()))
        for route in app.routes
    }
    retired_public_data_routes = {
        ("/api/v1/data/backups", "GET"),
        ("/api/v1/data/exports", "GET"),
        ("/api/v1/data/export/{job_id}/download", "GET"),
        ("/api/v1/data/jobs/{job_id}", "GET"),
        ("/api/v1/data/backup", "POST"),
        ("/api/v1/data/export", "POST"),
        ("/api/v1/data/restore", "POST"),
        ("/api/v1/data/import", "POST"),
    }

    for path, method in retired_public_data_routes:
        assert all(
            not (route_path == path and method in methods)
            for route_path, methods in mounted
        )


def _materialize_backup_list_payload(*, backups: list[dict]) -> dict:
    return {
        "backups": [
            {
                "filename": item["filename"],
                "date": item["filename"].removesuffix(".tar.gz"),
                "size_bytes": item["size_bytes"],
                "size_human": (
                    f'{item["size_bytes"] / 1024 / 1024:.1f} MB'
                    if item["size_bytes"] > 1024 * 1024
                    else (
                        f'{item["size_bytes"] / 1024:.1f} KB'
                        if item["size_bytes"] > 1024
                        else f'{item["size_bytes"]} B'
                    )
                ),
            }
            for item in sorted(backups, key=lambda item: item["filename"], reverse=True)
        ]
    }


def _materialize_export_history_payload(*, exports: list[dict]) -> dict:
    return {
        "exports": [
            {
                "job_id": item["job_id"],
                "status": item["status"],
                "filename": item["filename"],
                "size_bytes": item["size_bytes"],
                "created_at": item["created_at"],
                "updated_at": item["updated_at"],
                "error_message": EXPORT_FAILURE_MESSAGE if item["error_message"] else None,
                "download_ready": item["status"] == "completed" and item["export_file_exists"],
            }
            for item in exports
        ]
    }


def _materialize_backup_job_status_payload(*, job: dict) -> dict:
    result = job["result"] if isinstance(job["result"], dict) else None
    public_result = None
    if result is not None:
        if job["job_type"] == "export":
            public_result = {
                "download_ready": job["status"] == "completed" and job["export_file_exists"],
            }
            if isinstance(result.get("filename"), str):
                public_result["filename"] = result["filename"]
            if isinstance(result.get("size_bytes"), int):
                public_result["size_bytes"] = result["size_bytes"]
        else:
            public_result = result
    return {
        "id": job["id"],
        "job_type": job["job_type"],
        "status": job["status"],
        "result": public_result,
        "error_message": (
            EXPORT_FAILURE_MESSAGE
            if job["job_type"] == "export" and job["error_message"]
            else job["error_message"]
        ),
        "created_at": job["created_at"],
        "updated_at": job["updated_at"],
    }


def _materialize_export_start_payload(*, job_id: str) -> dict:
    return {
        "job_id": job_id,
        "status": EXPORT_START_FIXTURE["response_contract"]["status"],
        "message": EXPORT_START_FIXTURE["response_contract"]["message"],
    }


def _materialize_backup_start_payload(*, job_id: str, target_date: str) -> dict:
    return {
        "job_id": job_id,
        "status": BACKUP_START_FIXTURE["response_contract"]["status"],
        "message": BACKUP_START_FIXTURE["response_contract"]["message"],
        "target_date": target_date,
    }


def _materialize_restore_start_payload(*, job_id: str) -> dict:
    return {
        "job_id": job_id,
        "status": RESTORE_START_FIXTURE["response_contract"]["status"],
        "message": RESTORE_START_FIXTURE["response_contract"]["message"],
        "warnings": RESTORE_START_FIXTURE["response_contract"]["warnings"],
    }


def _materialize_import_success_payload(
    *,
    job_id: str,
    message: str,
    warnings: list[str] | None,
) -> dict:
    return {
        "job_id": job_id,
        "status": "completed",
        "message": message,
        "warnings": warnings,
    }


def _materialize_export_download_not_ready_payload(*, status: str) -> dict:
    return {
        "status_code": EXPORT_DOWNLOAD_NOT_READY_FIXTURE["not_ready"]["status_code"],
        "detail": EXPORT_DOWNLOAD_NOT_READY_FIXTURE["not_ready"]["detail_template"].format(
            status=status
        ),
    }


def _materialize_export_download_missing_file_payload() -> dict:
    return EXPORT_DOWNLOAD_MISSING_FILE_FIXTURE["missing_file"]


def _materialize_import_invalid_archive_payload() -> dict:
    return IMPORT_ERROR_FIXTURE["invalid_archive"]


def _materialize_import_archive_too_large_payload() -> dict:
    return IMPORT_ERROR_FIXTURE["archive_too_large"]


def _materialize_restore_backup_not_found_payload() -> dict:
    return RESTORE_ERROR_FIXTURE["backup_not_found"]


def _materialize_backup_job_status_not_found_payload() -> dict:
    return {
        "status_code": 404,
        "detail": "Async Job not found",
    }


@pytest.fixture
def backup_materialize_mocks():
    async def _backup_list_side_effect(*, backups):
        return _materialize_backup_list_payload(backups=backups)

    async def _export_history_side_effect(*, exports):
        return _materialize_export_history_payload(exports=exports)

    async def _backup_job_status_side_effect(*, job):
        return _materialize_backup_job_status_payload(job=job)

    async def _export_start_side_effect(*, job_id):
        return _materialize_export_start_payload(job_id=job_id)

    async def _backup_start_side_effect(*, job_id, target_date):
        return _materialize_backup_start_payload(job_id=job_id, target_date=target_date)

    async def _restore_start_side_effect(*, job_id):
        return _materialize_restore_start_payload(job_id=job_id)

    async def _import_success_side_effect(*, job_id, message, warnings):
        return _materialize_import_success_payload(
            job_id=job_id,
            message=message,
            warnings=warnings,
        )

    async def _export_download_not_ready_side_effect(*, status):
        return _materialize_export_download_not_ready_payload(status=status)

    async def _export_download_missing_file_side_effect():
        return _materialize_export_download_missing_file_payload()

    async def _import_invalid_archive_side_effect():
        return _materialize_import_invalid_archive_payload()

    async def _import_archive_too_large_side_effect():
        return _materialize_import_archive_too_large_payload()

    async def _restore_backup_not_found_side_effect():
        return _materialize_restore_backup_not_found_payload()

    async def _backup_job_status_not_found_side_effect():
        return _materialize_backup_job_status_not_found_payload()

    with (
        patch(
            "app.routers.backup.materialize_candidate_backup_list_response",
            new_callable=AsyncMock,
            side_effect=_backup_list_side_effect,
        ) as backup_list_mock,
        patch(
            "app.routers.backup.materialize_candidate_export_history_response",
            new_callable=AsyncMock,
            side_effect=_export_history_side_effect,
        ) as export_history_mock,
        patch(
            "app.routers.backup.materialize_candidate_backup_job_status",
            new_callable=AsyncMock,
            side_effect=_backup_job_status_side_effect,
        ) as backup_job_status_mock,
        patch(
            "app.routers.backup.materialize_candidate_backup_start_response",
            new_callable=AsyncMock,
            side_effect=_backup_start_side_effect,
        ) as backup_start_mock,
        patch(
            "app.routers.backup.materialize_candidate_export_start_response",
            new_callable=AsyncMock,
            side_effect=_export_start_side_effect,
        ) as export_start_mock,
        patch(
            "app.routers.backup.materialize_candidate_restore_start_response",
            new_callable=AsyncMock,
            side_effect=_restore_start_side_effect,
        ) as restore_start_mock,
        patch(
            "app.routers.backup.materialize_candidate_import_success_response",
            new_callable=AsyncMock,
            side_effect=_import_success_side_effect,
        ) as import_success_mock,
        patch(
            "app.routers.backup.materialize_candidate_export_download_not_ready_detail",
            new_callable=AsyncMock,
            side_effect=_export_download_not_ready_side_effect,
        ) as export_download_not_ready_mock,
        patch(
            "app.routers.backup.materialize_candidate_export_download_missing_file_detail",
            new_callable=AsyncMock,
            side_effect=_export_download_missing_file_side_effect,
        ) as export_download_missing_file_mock,
        patch(
            "app.routers.backup.materialize_candidate_import_invalid_archive_detail",
            new_callable=AsyncMock,
            side_effect=_import_invalid_archive_side_effect,
        ) as import_invalid_archive_mock,
        patch(
            "app.routers.backup.materialize_candidate_import_archive_too_large_detail",
            new_callable=AsyncMock,
            side_effect=_import_archive_too_large_side_effect,
        ) as import_archive_too_large_mock,
        patch(
            "app.routers.backup.materialize_candidate_restore_backup_not_found_detail",
            new_callable=AsyncMock,
            side_effect=_restore_backup_not_found_side_effect,
        ) as restore_backup_not_found_mock,
        patch(
            "app.routers.backup.materialize_candidate_backup_job_status_not_found_detail",
            new_callable=AsyncMock,
            side_effect=_backup_job_status_not_found_side_effect,
        ) as backup_job_status_not_found_mock,
    ):
        yield {
            "backup_list": backup_list_mock,
            "export_history": export_history_mock,
            "backup_job_status": backup_job_status_mock,
            "backup_start": backup_start_mock,
            "export_start": export_start_mock,
            "restore_start": restore_start_mock,
            "import_success": import_success_mock,
            "export_download_not_ready": export_download_not_ready_mock,
            "export_download_missing_file": export_download_missing_file_mock,
            "import_invalid_archive": import_invalid_archive_mock,
            "import_archive_too_large": import_archive_too_large_mock,
            "restore_backup_not_found": restore_backup_not_found_mock,
            "backup_job_status_not_found": backup_job_status_not_found_mock,
        }


@pytest.fixture(autouse=True)
def _auto_backup_materialize_mocks(backup_materialize_mocks):
    yield


@pytest.mark.asyncio
async def test_list_backups(client, mock_db):
    """GET /api/v1/data/backups returns list of backups."""
    with patch("app.routers.backup.list_backups") as mock_list:
        mock_list.return_value = BACKUP_LIST_FIXTURE["response_contract"]["backups"]

        resp = await client.get("/api/v1/data/backups")

    assert resp.status_code == 200
    assert resp.json() == BACKUP_LIST_FIXTURE["response_contract"]


@pytest.mark.asyncio
async def test_list_backups_reads_rust_compatible_archive_from_normal_backup_root(
    client, mock_db
):
    backup_root = Path(get_settings().STORAGE_PATH) / "backups" / str(USER_ID)
    backup_path = backup_root / "2026-04-18.tar.gz"
    payload = b"rust-compatible backup archive"
    backup_root.mkdir(parents=True, exist_ok=True)
    backup_path.write_bytes(payload)

    try:
        resp = await client.get("/api/v1/data/backups")
    finally:
        backup_path.unlink(missing_ok=True)
        shutil.rmtree(backup_root, ignore_errors=True)

    assert resp.status_code == 200
    assert resp.json() == {
        "backups": [
            {
                "filename": "2026-04-18.tar.gz",
                "date": "2026-04-18",
                "size_bytes": len(payload),
                "size_human": f"{len(payload)} B",
            }
        ]
    }


@pytest.mark.asyncio
async def test_get_backup_list_candidate_write_shadow_compare_returns_python_truth_when_parity_matches(
    client,
    mock_db,
    backup_materialize_mocks,
):
    rust_payload = BACKUP_LIST_FIXTURE["response_contract"]

    with (
        patch("app.routers.backup.list_backups") as mock_list,
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.get_candidate_backup_list",
            new_callable=AsyncMock,
            return_value=rust_payload,
        ) as mock_rust_backup_list,
    ):
        mock_list.return_value = BACKUP_LIST_FIXTURE["response_contract"]["backups"]
        resp = await client.get("/api/v1/data/backups")

    assert resp.status_code == 200
    assert resp.json() == BACKUP_LIST_FIXTURE["response_contract"]
    mock_rust_backup_list.assert_awaited_once_with(user_id=USER_ID)
    backup_materialize_mocks["backup_list"].assert_awaited_once_with(
        backups=[
            {"filename": "2026-02-09.tar.gz", "size_bytes": 2097152},
            {"filename": "2026-02-08.tar.gz", "size_bytes": 512},
        ]
    )


@pytest.mark.asyncio
async def test_get_backup_list_skips_shadow_compare_when_candidate_write_disabled(
    client,
    mock_db,
):
    with (
        patch("app.routers.backup.list_backups") as mock_list,
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=False),
        patch(
            "app.routers.backup.get_candidate_backup_list",
            new_callable=AsyncMock,
        ) as mock_rust_backup_list,
    ):
        mock_list.return_value = BACKUP_LIST_FIXTURE["response_contract"]["backups"]
        resp = await client.get("/api/v1/data/backups")

    assert resp.status_code == 200
    assert resp.json() == BACKUP_LIST_FIXTURE["response_contract"]
    mock_rust_backup_list.assert_not_awaited()


@pytest.mark.asyncio
async def test_get_backup_list_candidate_write_shadow_compare_surfaces_transport_error(
    client,
    mock_db,
):
    with (
        patch("app.routers.backup.list_backups") as mock_list,
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch("app.routers.backup.logger.warning") as mock_warning,
        patch(
            "app.routers.backup.get_candidate_backup_list",
            new_callable=AsyncMock,
            side_effect=CandidateWriteClientError(
                "boom",
                status_code=502,
                body={"error": "Rust control-plane request failed"},
            ),
        ),
    ):
        mock_list.return_value = BACKUP_LIST_FIXTURE["response_contract"]["backups"]
        resp = await client.get("/api/v1/data/backups")

    assert resp.status_code == 502
    public_detail = resp.json()["detail"]
    assert public_detail == {
        "message": "Rust backup list shadow read failed",
        "reason_code": "rust_shadow_transport_error",
    }
    mock_warning.assert_called_once_with(
        "Rust backup list shadow compare failed",
        extra={
            "shadow_event": {
                "event_name": "backup_list_shadow_compare_failed",
                "schema_version": 1,
                "user_id": str(USER_ID),
                "reason_code": "rust_shadow_transport_error",
                "public_detail": public_detail,
                "internal_detail": {
                    "message": "Rust backup list shadow read failed",
                    "reason_code": "rust_shadow_transport_error",
                    "rust_status_code": 502,
                    "rust_error": "Rust control-plane request failed",
                },
            }
        },
    )


@pytest.mark.asyncio
async def test_get_backup_list_candidate_write_shadow_compare_surfaces_validation_error(
    client,
    mock_db,
):
    with (
        patch("app.routers.backup.list_backups") as mock_list,
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch("app.routers.backup.logger.warning") as mock_warning,
        patch(
            "app.routers.backup.get_candidate_backup_list",
            new_callable=AsyncMock,
            return_value={"backups": [{"filename": "2026-02-09.tar.gz"}]},
        ),
    ):
        mock_list.return_value = BACKUP_LIST_FIXTURE["response_contract"]["backups"]
        resp = await client.get("/api/v1/data/backups")

    assert resp.status_code == 502
    public_detail = resp.json()["detail"]
    assert public_detail == {
        "message": "Rust backup list shadow response validation failed",
        "reason_code": "rust_shadow_validation_error",
        "validation_error_count": 3,
        "validation_errors_truncated": False,
    }
    shadow_event = mock_warning.call_args.kwargs["extra"]["shadow_event"]
    assert shadow_event["event_name"] == "backup_list_shadow_compare_failed"
    assert shadow_event["public_detail"] == public_detail
    assert shadow_event["internal_detail"] == {
        "message": "Rust backup list shadow response validation failed",
        "reason_code": "rust_shadow_validation_error",
        "validation_error_count": 3,
        "validation_errors_truncated": False,
        "validation_errors": [
            {
                "path": "backups.0.date",
                "message": "Field required",
                "type": "missing",
            },
            {
                "path": "backups.0.size_bytes",
                "message": "Field required",
                "type": "missing",
            },
            {
                "path": "backups.0.size_human",
                "message": "Field required",
                "type": "missing",
            },
        ],
    }


@pytest.mark.asyncio
async def test_get_backup_list_candidate_write_shadow_compare_rejects_bool_size_bytes(
    client,
    mock_db,
):
    rust_payload = {
        "backups": [
            {
                "filename": "2026-02-09.tar.gz",
                "date": "2026-02-09",
                "size_bytes": True,
                "size_human": "1 B",
            }
        ]
    }

    with (
        patch("app.routers.backup.list_backups") as mock_list,
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch("app.routers.backup.logger.warning") as mock_warning,
        patch(
            "app.routers.backup.get_candidate_backup_list",
            new_callable=AsyncMock,
            return_value=rust_payload,
        ),
    ):
        mock_list.return_value = BACKUP_LIST_FIXTURE["response_contract"]["backups"]
        resp = await client.get("/api/v1/data/backups")

    assert resp.status_code == 502
    public_detail = resp.json()["detail"]
    assert public_detail == {
        "message": "Rust backup list shadow response validation failed",
        "reason_code": "rust_shadow_validation_error",
        "validation_error_count": 1,
        "validation_errors_truncated": False,
    }
    shadow_event = mock_warning.call_args.kwargs["extra"]["shadow_event"]
    assert shadow_event["internal_detail"]["validation_errors"] == [
        {
            "path": "backups.0.size_bytes",
            "message": "Input should be a valid integer",
            "type": "int_type",
        }
    ]


@pytest.mark.asyncio
async def test_get_backup_list_candidate_write_shadow_compare_transport_event_keeps_public_detail_minimal(
    client,
    mock_db,
):
    with (
        patch("app.routers.backup.list_backups") as mock_list,
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch("app.routers.backup.logger.warning") as mock_warning,
        patch(
            "app.routers.backup.get_candidate_backup_list",
            new_callable=AsyncMock,
            side_effect=CandidateWriteClientError(
                "boom",
                status_code=502,
                body={"error": "Rust control-plane request failed"},
            ),
        ),
    ):
        mock_list.return_value = BACKUP_LIST_FIXTURE["response_contract"]["backups"]
        resp = await client.get("/api/v1/data/backups")

    assert resp.status_code == 502
    public_detail = resp.json()["detail"]
    assert public_detail == {
        "message": "Rust backup list shadow read failed",
        "reason_code": "rust_shadow_transport_error",
    }
    shadow_event = mock_warning.call_args.kwargs["extra"]["shadow_event"]
    assert shadow_event["public_detail"] == public_detail
    assert shadow_event["internal_detail"] == {
        "message": "Rust backup list shadow read failed",
        "reason_code": "rust_shadow_transport_error",
        "rust_status_code": 502,
        "rust_error": "Rust control-plane request failed",
    }


@pytest.mark.asyncio
async def test_get_backup_list_maps_materialize_control_plane_error(
    client,
    mock_db,
):
    with (
        patch("app.routers.backup.list_backups") as mock_list,
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.get_candidate_backup_list",
            new_callable=AsyncMock,
            return_value=BACKUP_LIST_FIXTURE["response_contract"],
        ),
        patch(
            "app.routers.backup.materialize_candidate_backup_list_response",
            new_callable=AsyncMock,
            side_effect=CandidateWriteClientError(
                "boom",
                status_code=502,
                body={"error": "Rust control-plane request failed"},
            ),
        ),
    ):
        mock_list.return_value = BACKUP_LIST_FIXTURE["response_contract"]["backups"]
        resp = await client.get("/api/v1/data/backups")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust control-plane request failed"


@pytest.mark.asyncio
async def test_get_backup_list_rejects_materialized_response_mismatch(
    client,
    mock_db,
):
    rust_payload = BACKUP_LIST_FIXTURE["response_contract"]
    materialized_payload = {
        "backups": [
            {
                "filename": "2026-02-09.tar.gz",
                "date": "2026-02-09",
                "size_bytes": 2097152,
                "size_human": "2.0 MB",
            },
            {
                "filename": "2026-02-08.tar.gz",
                "date": "2026-02-08",
                "size_bytes": 512,
                "size_human": "513 B",
            },
        ]
    }

    with (
        patch("app.routers.backup.list_backups") as mock_list,
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.get_candidate_backup_list",
            new_callable=AsyncMock,
            return_value=rust_payload,
        ),
        patch(
            "app.routers.backup.materialize_candidate_backup_list_response",
            new_callable=AsyncMock,
            return_value=materialized_payload,
        ),
    ):
        mock_list.return_value = BACKUP_LIST_FIXTURE["response_contract"]["backups"]
        resp = await client.get("/api/v1/data/backups")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust backup list materialize response validation failed"


@pytest.mark.asyncio
async def test_get_backup_list_candidate_write_shadow_compare_validation_event_keeps_public_detail_minimal(
    client,
    mock_db,
):
    with (
        patch("app.routers.backup.list_backups") as mock_list,
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch("app.routers.backup.logger.warning") as mock_warning,
        patch(
            "app.routers.backup.get_candidate_backup_list",
            new_callable=AsyncMock,
            return_value={"backups": [{"filename": "2026-02-09.tar.gz"}]},
        ),
    ):
        mock_list.return_value = BACKUP_LIST_FIXTURE["response_contract"]["backups"]
        resp = await client.get("/api/v1/data/backups")

    assert resp.status_code == 502
    public_detail = resp.json()["detail"]
    assert public_detail == {
        "message": "Rust backup list shadow response validation failed",
        "reason_code": "rust_shadow_validation_error",
        "validation_error_count": 3,
        "validation_errors_truncated": False,
    }
    shadow_event = mock_warning.call_args.kwargs["extra"]["shadow_event"]
    assert shadow_event["public_detail"] == public_detail
    assert shadow_event["internal_detail"]["message"] == public_detail["message"]
    assert shadow_event["internal_detail"]["reason_code"] == public_detail["reason_code"]
    assert shadow_event["internal_detail"]["validation_error_count"] == 3
    assert shadow_event["internal_detail"]["validation_errors_truncated"] is False
    assert shadow_event["internal_detail"]["validation_errors"] == [
        {
            "path": "backups.0.date",
            "message": "Field required",
            "type": "missing",
        },
        {
            "path": "backups.0.size_bytes",
            "message": "Field required",
            "type": "missing",
        },
        {
            "path": "backups.0.size_human",
            "message": "Field required",
            "type": "missing",
        },
    ]


@pytest.mark.asyncio
async def test_get_backup_list_candidate_write_shadow_compare_surfaces_mismatch(
    client,
    mock_db,
):
    rust_payload = {
        "backups": [
            {
                "filename": "2026-02-09.tar.gz",
                "date": "2026-02-09",
                "size_bytes": 2097152,
                "size_human": "2.0 MB",
            },
            {
                "filename": "2026-02-08.tar.gz",
                "date": "2026-02-08",
                "size_bytes": 512,
                "size_human": "513 B",
            },
        ]
    }

    with (
        patch("app.routers.backup.list_backups") as mock_list,
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch("app.routers.backup.logger.warning") as mock_warning,
        patch(
            "app.routers.backup.get_candidate_backup_list",
            new_callable=AsyncMock,
            return_value=rust_payload,
        ),
    ):
        mock_list.return_value = BACKUP_LIST_FIXTURE["response_contract"]["backups"]
        resp = await client.get("/api/v1/data/backups")

    assert resp.status_code == 502
    public_detail = resp.json()["detail"]
    assert public_detail == {
        "message": "Rust backup list shadow mismatch",
        "reason_code": "rust_shadow_mismatch",
        "mismatch_count": 1,
        "mismatched_fields_truncated": False,
    }
    shadow_event = mock_warning.call_args.kwargs["extra"]["shadow_event"]
    assert shadow_event["event_name"] == "backup_list_shadow_compare_failed"
    assert shadow_event["public_detail"] == public_detail
    assert shadow_event["internal_detail"] == {
        "message": "Rust backup list shadow mismatch",
        "reason_code": "rust_shadow_mismatch",
        "mismatch_count": 1,
        "mismatched_fields_truncated": False,
        "mismatched_fields": [
            {
                "path": "backups[1].size_human",
                "python": "512 B",
                "rust": "513 B",
            }
        ],
    }


@pytest.mark.asyncio
async def test_get_backup_list_candidate_write_shadow_compare_mismatch_event_keeps_public_detail_minimal(
    client,
    mock_db,
):
    rust_payload = {
        "backups": [
            {
                "filename": "2026-02-09.tar.gz",
                "date": "2026-02-09",
                "size_bytes": 2097152,
                "size_human": "2.0 MB",
            },
            {
                "filename": "2026-02-08.tar.gz",
                "date": "2026-02-08",
                "size_bytes": 512,
                "size_human": "513 B",
            },
        ]
    }

    with (
        patch("app.routers.backup.list_backups") as mock_list,
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch("app.routers.backup.logger.warning") as mock_warning,
        patch(
            "app.routers.backup.get_candidate_backup_list",
            new_callable=AsyncMock,
            return_value=rust_payload,
        ),
    ):
        mock_list.return_value = BACKUP_LIST_FIXTURE["response_contract"]["backups"]
        resp = await client.get("/api/v1/data/backups")

    assert resp.status_code == 502
    public_detail = resp.json()["detail"]
    assert public_detail == {
        "message": "Rust backup list shadow mismatch",
        "reason_code": "rust_shadow_mismatch",
        "mismatch_count": 1,
        "mismatched_fields_truncated": False,
    }
    shadow_event = mock_warning.call_args.kwargs["extra"]["shadow_event"]
    assert shadow_event["public_detail"] == public_detail
    assert shadow_event["internal_detail"] == {
        "message": "Rust backup list shadow mismatch",
        "reason_code": "rust_shadow_mismatch",
        "mismatch_count": 1,
        "mismatched_fields_truncated": False,
        "mismatched_fields": [
            {
                "path": "backups[1].size_human",
                "python": "512 B",
                "rust": "513 B",
            }
        ],
    }


@pytest.mark.asyncio
async def test_trigger_backup(client, mock_db, backup_materialize_mocks):
    """POST /api/v1/data/backup creates a backup job."""

    def _refresh_side_effect(obj):
        obj.id = JOB_ID
        obj.user_id = USER_ID
        obj.job_type = "backup"
        obj.status = "pending"

    mock_db.refresh = AsyncMock(side_effect=_refresh_side_effect)
    _mock_candidate_start_job(
        mock_db,
        job_type="backup",
        payload={"target_date": "2026-04-15"},
    )

    with (
        patch(
            "app.routers.backup.create_candidate_backup_start",
            new_callable=AsyncMock,
            return_value={
                "job_id": str(JOB_ID),
                "status": "pending",
                "target_date": "2026-04-15",
            },
        ) as mock_backup_start,
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
    ):
        resp = await client.post(
            "/api/v1/data/backup",
            json={"target_date": "2026-04-15"},
        )

    assert resp.status_code == 200
    assert resp.json() == BACKUP_START_FIXTURE["response_contract"]
    backup_materialize_mocks["backup_start"].assert_awaited_once_with(
        job_id=str(JOB_ID),
        target_date="2026-04-15",
    )
    mock_backup_start.assert_awaited_once_with(
        user_id=USER_ID,
        target_date="2026-04-15",
    )


@pytest.mark.asyncio
async def test_trigger_backup_python_emitter_gate_returns_503_before_async_job_or_enqueue(
    client,
    mock_db,
):
    mock_db.add = MagicMock()
    mock_db.commit = AsyncMock()
    mock_db.refresh = AsyncMock()

    with (
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=False),
        patch(
            "app.routers.backup.get_settings",
            return_value=MagicMock(PYTHON_BACKUP_EXPORT_RESTORE_EMITTER_ENABLED=False),
        ),
        patch("app.routers.backup.backup_user_task") as mock_backup_task,
    ):
        mock_backup_task.kiq = AsyncMock()
        resp = await client.post(
            "/api/v1/data/backup",
            json={"target_date": "2026-04-15"},
        )

    assert resp.status_code == 503
    assert resp.json()["detail"] == "Python backup/export/restore emitter disabled"
    mock_db.add.assert_not_called()
    mock_db.commit.assert_not_awaited()
    mock_db.refresh.assert_not_awaited()
    mock_backup_task.kiq.assert_not_awaited()


@pytest.mark.asyncio
async def test_trigger_backup_candidate_write_path_skips_python_async_job_creation_and_writer_enqueue(
    client,
    mock_db,
    backup_materialize_mocks,
):
    mock_db.add = MagicMock()
    mock_db.commit = AsyncMock()
    mock_db.refresh = AsyncMock()
    _mock_candidate_start_job(
        mock_db,
        job_type="backup",
        payload={"target_date": "2026-04-15"},
    )

    with (
        patch(
            "app.routers.backup.create_candidate_backup_start",
            new_callable=AsyncMock,
            return_value={
                "job_id": str(JOB_ID),
                "status": "pending",
                "target_date": "2026-04-15",
            },
        ) as mock_backup_start,
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch("app.routers.backup.backup_user_task") as mock_backup_task,
    ):
        mock_backup_task.kiq = AsyncMock()
        resp = await client.post(
            "/api/v1/data/backup",
            json={"target_date": "2026-04-15"},
        )

    assert resp.status_code == 200
    backup_materialize_mocks["backup_start"].assert_awaited_once_with(
        job_id=str(JOB_ID),
        target_date="2026-04-15",
    )
    mock_backup_start.assert_awaited_once_with(
        user_id=USER_ID,
        target_date="2026-04-15",
    )
    mock_backup_task.kiq.assert_not_awaited()
    mock_db.add.assert_not_called()
    mock_db.commit.assert_not_awaited()
    mock_db.refresh.assert_not_awaited()


@pytest.mark.asyncio
async def test_trigger_backup_candidate_write_rejects_unowned_job_id(
    client,
    mock_db,
):
    _mock_candidate_start_job(
        mock_db,
        user_id=uuid.UUID("00000000-0000-0000-0000-000000000099"),
        job_type="backup",
        payload={"target_date": "2026-04-15"},
    )

    with (
        patch(
            "app.routers.backup.create_candidate_backup_start",
            new_callable=AsyncMock,
            return_value={
                "job_id": str(JOB_ID),
                "status": "pending",
                "target_date": "2026-04-15",
            },
        ),
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.materialize_candidate_backup_start_response",
            new_callable=AsyncMock,
        ) as materialize_mock,
    ):
        resp = await client.post(
            "/api/v1/data/backup",
            json={"target_date": "2026-04-15"},
        )

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust backup start response validation failed"
    materialize_mock.assert_not_awaited()


@pytest.mark.parametrize(
    ("scenario", "job_overrides"),
    [
        ("missing_job", None),
        (
            "wrong_job_type",
            {
                "job_type": "export",
                "payload": {"target_date": "2026-04-15"},
            },
        ),
        (
            "wrong_status",
            {
                "job_type": "backup",
                "status": "running",
                "payload": {"target_date": "2026-04-15"},
            },
        ),
        (
            "payload_mismatch",
            {
                "job_type": "backup",
                "payload": {"target_date": "2026-04-14"},
            },
        ),
    ],
)
@pytest.mark.asyncio
async def test_trigger_backup_candidate_write_rejects_invalid_persisted_start_job_identity(
    scenario,
    job_overrides,
    client,
    mock_db,
):
    if job_overrides is None:
        result = MagicMock()
        result.scalar_one_or_none = MagicMock(return_value=None)
        mock_db.execute = AsyncMock(return_value=result)
    else:
        _mock_candidate_start_job(mock_db, **job_overrides)

    with (
        patch(
            "app.routers.backup.create_candidate_backup_start",
            new_callable=AsyncMock,
            return_value={
                "job_id": str(JOB_ID),
                "status": "pending",
                "target_date": "2026-04-15",
            },
        ),
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch("app.routers.backup.backup_user_task") as mock_backup_task,
        patch(
            "app.routers.backup.materialize_candidate_backup_start_response",
            new_callable=AsyncMock,
        ) as materialize_mock,
    ):
        mock_backup_task.kiq = AsyncMock()
        resp = await client.post(
            "/api/v1/data/backup",
            json={"target_date": "2026-04-15"},
        )

    assert resp.status_code == 502, scenario
    assert resp.json()["detail"] == "Rust backup start response validation failed"
    materialize_mock.assert_not_awaited()
    mock_backup_task.kiq.assert_not_awaited()


@pytest.mark.asyncio
async def test_trigger_backup_candidate_write_rejects_target_date_mismatch(client, mock_db):
    with (
        patch(
            "app.routers.backup.create_candidate_backup_start",
            new_callable=AsyncMock,
            return_value={
                "job_id": str(JOB_ID),
                "status": "pending",
                "target_date": "2026-04-14",
            },
        ),
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
    ):
        resp = await client.post(
            "/api/v1/data/backup",
            json={"target_date": "2026-04-15"},
        )

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust backup start response validation failed"


@pytest.mark.asyncio
async def test_trigger_backup_candidate_write_rejects_wrong_candidate_status(
    client,
    mock_db,
):
    with (
        patch(
            "app.routers.backup.create_candidate_backup_start",
            new_callable=AsyncMock,
            return_value={
                "job_id": str(JOB_ID),
                "status": "completed",
                "target_date": "2026-04-15",
            },
        ),
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.materialize_candidate_backup_start_response",
            new_callable=AsyncMock,
        ) as materialize_mock,
    ):
        resp = await client.post(
            "/api/v1/data/backup",
            json={"target_date": "2026-04-15"},
        )

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust backup start response validation failed"
    materialize_mock.assert_not_awaited()


@pytest.mark.asyncio
async def test_trigger_backup_candidate_write_rejects_nil_candidate_job_id(
    client,
    mock_db,
):
    with (
        patch(
            "app.routers.backup.create_candidate_backup_start",
            new_callable=AsyncMock,
            return_value={
                "job_id": "00000000-0000-0000-0000-000000000000",
                "status": "pending",
                "target_date": "2026-04-15",
            },
        ),
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.materialize_candidate_backup_start_response",
            new_callable=AsyncMock,
        ) as materialize_mock,
    ):
        resp = await client.post(
            "/api/v1/data/backup",
            json={"target_date": "2026-04-15"},
        )

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust backup start response validation failed"
    materialize_mock.assert_not_awaited()


@pytest.mark.asyncio
async def test_trigger_backup_candidate_write_rejects_unexpected_candidate_keys(
    client,
    mock_db,
):
    with (
        patch(
            "app.routers.backup.create_candidate_backup_start",
            new_callable=AsyncMock,
            return_value={
                "job_id": str(JOB_ID),
                "status": "pending",
                "target_date": "2026-04-15",
                "message": "Backup job started. Check status with GET /api/v1/data/jobs/{job_id}.",
            },
        ),
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.materialize_candidate_backup_start_response",
            new_callable=AsyncMock,
        ) as materialize_mock,
    ):
        resp = await client.post(
            "/api/v1/data/backup",
            json={"target_date": "2026-04-15"},
        )

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust backup start response validation failed"
    materialize_mock.assert_not_awaited()


@pytest.mark.asyncio
async def test_trigger_backup_candidate_write_rejects_missing_candidate_key(
    client,
    mock_db,
):
    with (
        patch(
            "app.routers.backup.create_candidate_backup_start",
            new_callable=AsyncMock,
            return_value={
                "job_id": str(JOB_ID),
                "status": "pending",
            },
        ),
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.materialize_candidate_backup_start_response",
            new_callable=AsyncMock,
        ) as materialize_mock,
    ):
        resp = await client.post(
            "/api/v1/data/backup",
            json={"target_date": "2026-04-15"},
        )

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust backup start response validation failed"
    materialize_mock.assert_not_awaited()


@pytest.mark.asyncio
async def test_trigger_backup_candidate_write_rejects_wrong_materialized_message(
    client,
    mock_db,
):
    _mock_candidate_start_job(
        mock_db,
        job_type="backup",
        payload={"target_date": "2026-04-15"},
    )

    with (
        patch(
            "app.routers.backup.create_candidate_backup_start",
            new_callable=AsyncMock,
            return_value={
                "job_id": str(JOB_ID),
                "status": "pending",
                "target_date": "2026-04-15",
            },
        ),
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.materialize_candidate_backup_start_response",
            new_callable=AsyncMock,
            return_value={
                "job_id": str(JOB_ID),
                "status": "pending",
                "message": "Backup queued successfully",
                "target_date": "2026-04-15",
            },
        ),
    ):
        resp = await client.post(
            "/api/v1/data/backup",
            json={"target_date": "2026-04-15"},
        )

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust backup start materialize response validation failed"


@pytest.mark.asyncio
async def test_trigger_backup_candidate_write_rejects_missing_target_date_key(
    client,
    mock_db,
):
    _mock_candidate_start_job(
        mock_db,
        job_type="backup",
        payload={"target_date": "2026-04-15"},
    )

    with (
        patch(
            "app.routers.backup.create_candidate_backup_start",
            new_callable=AsyncMock,
            return_value={
                "job_id": str(JOB_ID),
                "status": "pending",
                "target_date": "2026-04-15",
            },
        ),
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.materialize_candidate_backup_start_response",
            new_callable=AsyncMock,
            return_value={
                "job_id": str(JOB_ID),
                "status": "pending",
                "message": "Backup job started. Check status with GET /api/v1/data/jobs/{job_id}.",
            },
        ),
    ):
        resp = await client.post(
            "/api/v1/data/backup",
            json={"target_date": "2026-04-15"},
        )

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust backup start materialize response validation failed"


@pytest.mark.asyncio
async def test_trigger_export(client, mock_db, backup_materialize_mocks):
    """POST /api/v1/data/export creates an export job."""

    def _refresh_side_effect(obj):
        obj.id = JOB_ID
        obj.user_id = USER_ID
        obj.job_type = "export"
        obj.status = "pending"

    mock_db.refresh = AsyncMock(side_effect=_refresh_side_effect)
    _mock_candidate_start_job(mock_db, job_type="export")

    with patch(
        "app.routers.backup.create_candidate_export_start",
        new_callable=AsyncMock,
        return_value={
            "job_id": str(JOB_ID),
            "status": "pending",
            "message": "Export job started. Check status with GET /api/v1/data/jobs/{job_id}.",
        },
    ) as mock_export_start, patch(
        "app.routers.backup.rust_candidate_write_enabled",
        return_value=True,
    ), patch("app.routers.backup.export_user_task") as mock_export_task:
        mock_export_task.kiq = AsyncMock()
        resp = await client.post("/api/v1/data/export")

    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "pending"
    assert "job_id" in data
    backup_materialize_mocks["export_start"].assert_awaited_once_with(job_id=str(JOB_ID))
    mock_export_start.assert_awaited_once_with(user_id=USER_ID)
    mock_export_task.kiq.assert_not_awaited()


@pytest.mark.asyncio
async def test_trigger_export_python_emitter_gate_returns_503_before_async_job_or_enqueue(
    client,
    mock_db,
):
    mock_db.add = MagicMock()
    mock_db.commit = AsyncMock()
    mock_db.refresh = AsyncMock()

    with (
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=False),
        patch(
            "app.routers.backup.get_settings",
            return_value=MagicMock(PYTHON_BACKUP_EXPORT_RESTORE_EMITTER_ENABLED=False),
        ),
        patch("app.routers.backup.export_user_task") as mock_export_task,
    ):
        mock_export_task.kiq = AsyncMock()
        resp = await client.post("/api/v1/data/export")

    assert resp.status_code == 503
    assert resp.json()["detail"] == "Python backup/export/restore emitter disabled"
    mock_db.add.assert_not_called()
    mock_db.commit.assert_not_awaited()
    mock_db.refresh.assert_not_awaited()
    mock_export_task.kiq.assert_not_awaited()


@pytest.mark.asyncio
async def test_trigger_export_candidate_write_path_skips_python_async_job_creation_and_writer_enqueue(
    client,
    mock_db,
    backup_materialize_mocks,
):
    mock_db.add = MagicMock()
    mock_db.commit = AsyncMock()
    mock_db.refresh = AsyncMock()
    _mock_candidate_start_job(mock_db, job_type="export")

    with patch(
        "app.routers.backup.create_candidate_export_start",
        new_callable=AsyncMock,
        return_value={
            "job_id": str(JOB_ID),
            "status": "pending",
            "message": "Export job started. Check status with GET /api/v1/data/jobs/{job_id}.",
        },
    ) as mock_export_start, patch(
        "app.routers.backup.rust_candidate_write_enabled",
        return_value=True,
    ), patch("app.routers.backup.export_user_task") as mock_export_task:
        mock_export_task.kiq = AsyncMock()
        resp = await client.post("/api/v1/data/export")

    assert resp.status_code == 200
    backup_materialize_mocks["export_start"].assert_awaited_once_with(job_id=str(JOB_ID))
    mock_export_start.assert_awaited_once_with(user_id=USER_ID)
    mock_export_task.kiq.assert_not_awaited()
    mock_db.add.assert_not_called()
    mock_db.commit.assert_not_awaited()
    mock_db.refresh.assert_not_awaited()


@pytest.mark.asyncio
async def test_trigger_export_candidate_write_rejects_wrong_job_type(
    client,
    mock_db,
):
    _mock_candidate_start_job(mock_db, job_type="backup")

    with (
        patch(
            "app.routers.backup.create_candidate_export_start",
            new_callable=AsyncMock,
            return_value={
                "job_id": str(JOB_ID),
                "status": "pending",
                "message": "Export job started. Check status with GET /api/v1/data/jobs/{job_id}.",
            },
        ),
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.materialize_candidate_export_start_response",
            new_callable=AsyncMock,
        ) as materialize_mock,
    ):
        resp = await client.post("/api/v1/data/export")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust export start response validation failed"
    materialize_mock.assert_not_awaited()


@pytest.mark.parametrize(
    ("scenario", "job_overrides"),
    [
        ("missing_job", None),
        (
            "wrong_user",
            {
                "user_id": uuid.UUID("00000000-0000-0000-0000-000000000099"),
                "job_type": "export",
            },
        ),
        (
            "wrong_status",
            {
                "job_type": "export",
                "status": "running",
            },
        ),
        (
            "payload_mismatch",
            {
                "job_type": "export",
                "payload": {"unexpected": True},
            },
        ),
    ],
)
@pytest.mark.asyncio
async def test_trigger_export_candidate_write_rejects_invalid_persisted_start_job_identity(
    scenario,
    job_overrides,
    client,
    mock_db,
):
    if job_overrides is None:
        result = MagicMock()
        result.scalar_one_or_none = MagicMock(return_value=None)
        mock_db.execute = AsyncMock(return_value=result)
    else:
        _mock_candidate_start_job(mock_db, **job_overrides)

    with (
        patch(
            "app.routers.backup.create_candidate_export_start",
            new_callable=AsyncMock,
            return_value={
                "job_id": str(JOB_ID),
                "status": "pending",
                "message": "Export job started. Check status with GET /api/v1/data/jobs/{job_id}.",
            },
        ),
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch("app.routers.backup.export_user_task") as mock_export_task,
        patch(
            "app.routers.backup.materialize_candidate_export_start_response",
            new_callable=AsyncMock,
        ) as materialize_mock,
    ):
        mock_export_task.kiq = AsyncMock()
        resp = await client.post("/api/v1/data/export")

    assert resp.status_code == 502, scenario
    assert resp.json()["detail"] == "Rust export start response validation failed"
    materialize_mock.assert_not_awaited()
    mock_export_task.kiq.assert_not_awaited()


@pytest.mark.asyncio
async def test_trigger_export_candidate_write_rejects_wrong_candidate_status(
    client,
    mock_db,
):
    with (
        patch(
            "app.routers.backup.create_candidate_export_start",
            new_callable=AsyncMock,
            return_value={
                "job_id": str(JOB_ID),
                "status": "completed",
                "message": "Export job started. Check status with GET /api/v1/data/jobs/{job_id}.",
            },
        ),
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.materialize_candidate_export_start_response",
            new_callable=AsyncMock,
        ) as materialize_mock,
    ):
        resp = await client.post("/api/v1/data/export")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust export start response validation failed"
    materialize_mock.assert_not_awaited()


@pytest.mark.asyncio
async def test_trigger_export_candidate_write_rejects_wrong_candidate_message(
    client,
    mock_db,
):
    with (
        patch(
            "app.routers.backup.create_candidate_export_start",
            new_callable=AsyncMock,
            return_value={
                "job_id": str(JOB_ID),
                "status": "pending",
                "message": "Export queued successfully",
            },
        ),
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.materialize_candidate_export_start_response",
            new_callable=AsyncMock,
        ) as materialize_mock,
    ):
        resp = await client.post("/api/v1/data/export")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust export start response validation failed"
    materialize_mock.assert_not_awaited()


@pytest.mark.asyncio
async def test_trigger_export_candidate_write_rejects_unexpected_candidate_keys(
    client,
    mock_db,
):
    with (
        patch(
            "app.routers.backup.create_candidate_export_start",
            new_callable=AsyncMock,
            return_value={
                "job_id": str(JOB_ID),
                "status": "pending",
                "message": "Export job started. Check status with GET /api/v1/data/jobs/{job_id}.",
                "warnings": [],
            },
        ),
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.materialize_candidate_export_start_response",
            new_callable=AsyncMock,
        ) as materialize_mock,
    ):
        resp = await client.post("/api/v1/data/export")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust export start response validation failed"
    materialize_mock.assert_not_awaited()


@pytest.mark.asyncio
async def test_trigger_export_candidate_write_rejects_missing_candidate_key(
    client,
    mock_db,
):
    with (
        patch(
            "app.routers.backup.create_candidate_export_start",
            new_callable=AsyncMock,
            return_value={
                "job_id": str(JOB_ID),
                "status": "pending",
            },
        ),
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.materialize_candidate_export_start_response",
            new_callable=AsyncMock,
        ) as materialize_mock,
    ):
        resp = await client.post("/api/v1/data/export")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust export start response validation failed"
    materialize_mock.assert_not_awaited()


@pytest.mark.asyncio
async def test_trigger_export_candidate_write_rejects_wrong_materialized_message(
    client,
    mock_db,
):
    def _refresh_side_effect(obj):
        obj.id = JOB_ID
        obj.user_id = USER_ID
        obj.job_type = "export"
        obj.status = "pending"

    mock_db.refresh = AsyncMock(side_effect=_refresh_side_effect)
    _mock_candidate_start_job(mock_db, job_type="export")

    with (
        patch(
            "app.routers.backup.create_candidate_export_start",
            new_callable=AsyncMock,
            return_value={
                "job_id": str(JOB_ID),
                "status": "pending",
                "message": "Export job started. Check status with GET /api/v1/data/jobs/{job_id}.",
            },
        ),
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.materialize_candidate_export_start_response",
            new_callable=AsyncMock,
            return_value={
                "job_id": str(JOB_ID),
                "status": "pending",
                "message": "Export queued successfully",
            },
        ),
    ):
        resp = await client.post("/api/v1/data/export")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust export start materialize response validation failed"


@pytest.mark.asyncio
async def test_trigger_export_candidate_write_rejects_unexpected_materialized_keys(
    client,
    mock_db,
):
    def _refresh_side_effect(obj):
        obj.id = JOB_ID
        obj.user_id = USER_ID
        obj.job_type = "export"
        obj.status = "pending"

    mock_db.refresh = AsyncMock(side_effect=_refresh_side_effect)
    _mock_candidate_start_job(mock_db, job_type="export")

    with (
        patch(
            "app.routers.backup.create_candidate_export_start",
            new_callable=AsyncMock,
            return_value={
                "job_id": str(JOB_ID),
                "status": "pending",
                "message": "Export job started. Check status with GET /api/v1/data/jobs/{job_id}.",
            },
        ),
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.materialize_candidate_export_start_response",
            new_callable=AsyncMock,
            return_value={
                "job_id": str(JOB_ID),
                "status": "pending",
                "message": "Export job started. Check status with GET /api/v1/data/jobs/{job_id}.",
                "warnings": [],
            },
        ),
    ):
        resp = await client.post("/api/v1/data/export")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust export start materialize response validation failed"


@pytest.mark.asyncio
async def test_trigger_export_candidate_write_rejects_wrong_materialized_job_id(
    client,
    mock_db,
):
    def _refresh_side_effect(obj):
        obj.id = JOB_ID
        obj.user_id = USER_ID
        obj.job_type = "export"
        obj.status = "pending"

    mock_db.refresh = AsyncMock(side_effect=_refresh_side_effect)
    _mock_candidate_start_job(mock_db, job_type="export")

    with (
        patch(
            "app.routers.backup.create_candidate_export_start",
            new_callable=AsyncMock,
            return_value={
                "job_id": str(JOB_ID),
                "status": "pending",
                "message": "Export job started. Check status with GET /api/v1/data/jobs/{job_id}.",
            },
        ),
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.materialize_candidate_export_start_response",
            new_callable=AsyncMock,
            return_value={
                "job_id": str(uuid.uuid4()),
                "status": "pending",
                "message": "Export job started. Check status with GET /api/v1/data/jobs/{job_id}.",
            },
        ),
    ):
        resp = await client.post("/api/v1/data/export")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust export start materialize response validation failed"


@pytest.mark.asyncio
async def test_get_export_history_reads_rust_compatible_archive_from_normal_export_root(
    client, mock_db
):
    rust_job_id = uuid.UUID("00000000-0000-0000-0000-000000000071")
    export_path = (
        Path(get_settings().STORAGE_PATH)
        / "exports"
        / str(USER_ID)
        / f"{rust_job_id}.tar.gz"
    )
    export_path.parent.mkdir(parents=True, exist_ok=True)
    export_path.write_bytes(b"rust-compatible export archive")

    job = _make_job(
        id=rust_job_id,
        result={"filename": f"{rust_job_id}.tar.gz", "size_bytes": export_path.stat().st_size},
    )
    result = MagicMock()
    result.scalars = MagicMock(
        return_value=MagicMock(all=MagicMock(return_value=[job]))
    )
    mock_db.execute = AsyncMock(return_value=result)

    try:
        resp = await client.get("/api/v1/data/exports")
    finally:
        shutil.rmtree(export_path.parent, ignore_errors=True)

    assert resp.status_code == 200
    assert resp.json()["exports"] == [
        {
            "job_id": str(rust_job_id),
            "status": "completed",
            "filename": f"{rust_job_id}.tar.gz",
            "size_bytes": len(b"rust-compatible export archive"),
            "created_at": "2026-02-09T00:00:00Z",
            "updated_at": "2026-02-09T00:00:00Z",
            "error_message": None,
            "download_ready": True,
        }
    ]


@pytest.mark.asyncio
async def test_get_export_history(client, mock_db):
    export_item = ExportHistoryItem(
        job_id=JOB_ID,
        status="completed",
        filename=f"{JOB_ID}.tar.gz",
        size_bytes=2048,
        created_at=datetime(2026, 2, 9, tzinfo=timezone.utc),
        updated_at=datetime(2026, 2, 9, tzinfo=timezone.utc),
        error_message=None,
        download_ready=True,
    )
    with patch("app.routers.backup.list_export_records", AsyncMock(return_value=[export_item])):
        resp = await client.get("/api/v1/data/exports")

    assert resp.status_code == 200
    data = resp.json()
    assert len(data["exports"]) == 1
    assert data["exports"][0]["job_id"] == str(JOB_ID)
    assert data["exports"][0]["download_ready"] is True


@pytest.mark.asyncio
async def test_get_export_history_running_export_stays_not_ready(client, mock_db):
    export_item = ExportHistoryItem(
        job_id=JOB_ID,
        status="running",
        filename=f"{JOB_ID}.tar.gz",
        size_bytes=2048,
        created_at=datetime(2026, 2, 9, tzinfo=timezone.utc),
        updated_at=datetime(2026, 2, 9, tzinfo=timezone.utc),
        error_message=None,
        download_ready=False,
    )
    with patch("app.routers.backup.list_export_records", AsyncMock(return_value=[export_item])):
        resp = await client.get("/api/v1/data/exports")

    assert resp.status_code == 200
    data = resp.json()
    assert data["exports"][0]["status"] == "running"
    assert data["exports"][0]["download_ready"] is False


@pytest.mark.asyncio
async def test_get_export_history_completed_missing_archive_stays_not_ready(client, mock_db):
    export_item = ExportHistoryItem(
        job_id=JOB_ID,
        status="completed",
        filename=f"{JOB_ID}.tar.gz",
        size_bytes=2048,
        created_at=datetime(2026, 2, 9, tzinfo=timezone.utc),
        updated_at=datetime(2026, 2, 9, tzinfo=timezone.utc),
        error_message=None,
        download_ready=False,
    )
    with patch("app.routers.backup.list_export_records", AsyncMock(return_value=[export_item])):
        resp = await client.get("/api/v1/data/exports")

    assert resp.status_code == 200
    data = resp.json()
    assert data["exports"][0]["status"] == "completed"
    assert data["exports"][0]["download_ready"] is False


@pytest.mark.asyncio
async def test_get_export_history_sanitizes_internal_error(client, mock_db):
    export_item = ExportHistoryItem(
        job_id=JOB_ID,
        status="failed",
        filename=None,
        size_bytes=None,
        created_at=datetime(2026, 2, 9, tzinfo=timezone.utc),
        updated_at=datetime(2026, 2, 9, tzinfo=timezone.utc),
        error_message=EXPORT_FAILURE_MESSAGE,
        download_ready=False,
    )
    with patch("app.routers.backup.list_export_records", AsyncMock(return_value=[export_item])):
        resp = await client.get("/api/v1/data/exports")

    assert resp.status_code == 200
    data = resp.json()
    assert data["exports"][0]["error_message"] == EXPORT_FAILURE_MESSAGE
    assert "Message" not in data["exports"][0]["error_message"]


@pytest.mark.asyncio
async def test_get_export_history_candidate_write_shadow_compare_returns_python_truth_when_parity_matches(
    client,
    mock_db,
    backup_materialize_mocks,
):
    export_item = ExportHistoryItem(
        job_id=JOB_ID,
        status="completed",
        filename=f"{JOB_ID}.tar.gz",
        size_bytes=2048,
        created_at=datetime(2026, 2, 9, tzinfo=timezone.utc),
        updated_at=datetime(2026, 2, 9, tzinfo=timezone.utc),
        error_message=None,
        download_ready=True,
    )
    rust_payload = {
        "exports": [
            {
                "job_id": str(JOB_ID),
                "status": "completed",
                "filename": f"{JOB_ID}.tar.gz",
                "size_bytes": 2048,
                "created_at": "2026-02-09T00:00:00Z",
                "updated_at": "2026-02-09T00:00:00Z",
                "error_message": None,
                "download_ready": True,
            }
        ]
    }

    with (
        patch("app.routers.backup.list_export_records", AsyncMock(return_value=[export_item])),
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.get_candidate_export_history",
            new_callable=AsyncMock,
            return_value=rust_payload,
        ) as mock_rust_export_history,
    ):
        resp = await client.get("/api/v1/data/exports")

    assert resp.status_code == 200
    assert resp.json() == rust_payload
    mock_rust_export_history.assert_awaited_once_with(user_id=USER_ID)
    backup_materialize_mocks["export_history"].assert_awaited_once_with(
        exports=[
            {
                "job_id": str(JOB_ID),
                "status": "completed",
                "filename": f"{JOB_ID}.tar.gz",
                "size_bytes": 2048,
                "created_at": "2026-02-09T00:00:00Z",
                "updated_at": "2026-02-09T00:00:00Z",
                "error_message": None,
                "export_file_exists": True,
            }
        ]
    )


@pytest.mark.asyncio
async def test_get_export_history_skips_shadow_compare_when_candidate_write_disabled(
    client,
    mock_db,
):
    export_item = ExportHistoryItem(
        job_id=JOB_ID,
        status="completed",
        filename=f"{JOB_ID}.tar.gz",
        size_bytes=2048,
        created_at=datetime(2026, 2, 9, tzinfo=timezone.utc),
        updated_at=datetime(2026, 2, 9, tzinfo=timezone.utc),
        error_message=None,
        download_ready=True,
    )

    with (
        patch("app.routers.backup.list_export_records", AsyncMock(return_value=[export_item])),
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=False),
        patch(
            "app.routers.backup.get_candidate_export_history",
            new_callable=AsyncMock,
        ) as mock_rust_export_history,
    ):
        resp = await client.get("/api/v1/data/exports")

    assert resp.status_code == 200
    assert resp.json() == {
        "exports": [
            {
                "job_id": str(JOB_ID),
                "status": "completed",
                "filename": f"{JOB_ID}.tar.gz",
                "size_bytes": 2048,
                "created_at": "2026-02-09T00:00:00Z",
                "updated_at": "2026-02-09T00:00:00Z",
                "error_message": None,
                "download_ready": True,
            }
        ]
    }
    mock_rust_export_history.assert_not_awaited()


@pytest.mark.asyncio
async def test_get_export_history_candidate_write_shadow_compare_surfaces_transport_error(
    client,
    mock_db,
):
    export_item = ExportHistoryItem(
        job_id=JOB_ID,
        status="completed",
        filename=f"{JOB_ID}.tar.gz",
        size_bytes=2048,
        created_at=datetime(2026, 2, 9, tzinfo=timezone.utc),
        updated_at=datetime(2026, 2, 9, tzinfo=timezone.utc),
        error_message=None,
        download_ready=True,
    )

    with (
        patch("app.routers.backup.list_export_records", AsyncMock(return_value=[export_item])),
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch("app.routers.backup.logger.warning") as mock_warning,
        patch(
            "app.routers.backup.get_candidate_export_history",
            new_callable=AsyncMock,
            side_effect=CandidateWriteClientError(
                "boom",
                status_code=502,
                body={"error": "Rust control-plane request failed"},
            ),
        ),
    ):
        resp = await client.get("/api/v1/data/exports")

    assert resp.status_code == 502
    public_detail = resp.json()["detail"]
    assert public_detail == {
        "message": "Rust export history shadow read failed",
        "reason_code": "rust_shadow_transport_error",
    }
    mock_warning.assert_called_once_with(
        "Rust export history shadow compare failed",
        extra={
            "shadow_event": {
                "event_name": "export_history_shadow_compare_failed",
                "schema_version": 1,
                "user_id": str(USER_ID),
                "reason_code": "rust_shadow_transport_error",
                "public_detail": public_detail,
                "internal_detail": {
                    "message": "Rust export history shadow read failed",
                    "reason_code": "rust_shadow_transport_error",
                    "rust_status_code": 502,
                    "rust_error": "Rust control-plane request failed",
                },
            }
        },
    )


@pytest.mark.asyncio
async def test_get_export_history_candidate_write_shadow_compare_surfaces_validation_error(
    client,
    mock_db,
):
    export_item = ExportHistoryItem(
        job_id=JOB_ID,
        status="completed",
        filename=f"{JOB_ID}.tar.gz",
        size_bytes=2048,
        created_at=datetime(2026, 2, 9, tzinfo=timezone.utc),
        updated_at=datetime(2026, 2, 9, tzinfo=timezone.utc),
        error_message=None,
        download_ready=True,
    )

    with (
        patch("app.routers.backup.list_export_records", AsyncMock(return_value=[export_item])),
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch("app.routers.backup.logger.warning") as mock_warning,
        patch(
            "app.routers.backup.get_candidate_export_history",
            new_callable=AsyncMock,
            return_value={"exports": [{"job_id": str(JOB_ID)}]},
        ),
    ):
        resp = await client.get("/api/v1/data/exports")

    assert resp.status_code == 502
    public_detail = resp.json()["detail"]
    assert public_detail == {
        "message": "Rust export history shadow response validation failed",
        "reason_code": "rust_shadow_validation_error",
        "validation_error_count": 4,
        "validation_errors_truncated": False,
    }
    shadow_event = mock_warning.call_args.kwargs["extra"]["shadow_event"]
    assert shadow_event["event_name"] == "export_history_shadow_compare_failed"
    assert shadow_event["public_detail"] == public_detail
    assert shadow_event["internal_detail"]["validation_error_count"] == 4
    assert shadow_event["internal_detail"]["validation_errors_truncated"] is False


@pytest.mark.asyncio
async def test_get_export_history_candidate_write_shadow_compare_rejects_bool_size_bytes(
    client,
    mock_db,
):
    export_item = ExportHistoryItem(
        job_id=JOB_ID,
        status="completed",
        filename=f"{JOB_ID}.tar.gz",
        size_bytes=2048,
        created_at=datetime(2026, 2, 9, tzinfo=timezone.utc),
        updated_at=datetime(2026, 2, 9, tzinfo=timezone.utc),
        error_message=None,
        download_ready=True,
    )
    rust_payload = {
        "exports": [
            {
                "job_id": str(JOB_ID),
                "status": "completed",
                "filename": f"{JOB_ID}.tar.gz",
                "size_bytes": True,
                "created_at": "2026-02-09T00:00:00Z",
                "updated_at": "2026-02-09T00:00:00Z",
                "error_message": None,
                "download_ready": True,
            }
        ]
    }

    with (
        patch("app.routers.backup.list_export_records", AsyncMock(return_value=[export_item])),
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch("app.routers.backup.logger.warning") as mock_warning,
        patch(
            "app.routers.backup.get_candidate_export_history",
            new_callable=AsyncMock,
            return_value=rust_payload,
        ),
    ):
        resp = await client.get("/api/v1/data/exports")

    assert resp.status_code == 502
    public_detail = resp.json()["detail"]
    assert public_detail == {
        "message": "Rust export history shadow response validation failed",
        "reason_code": "rust_shadow_validation_error",
        "validation_error_count": 1,
        "validation_errors_truncated": False,
    }
    shadow_event = mock_warning.call_args.kwargs["extra"]["shadow_event"]
    assert shadow_event["internal_detail"]["validation_errors"] == [
        {
            "path": "exports.0.size_bytes",
            "message": "Input should be a valid integer",
            "type": "int_type",
        }
    ]


@pytest.mark.asyncio
async def test_get_export_history_candidate_write_shadow_compare_validation_event_keeps_public_detail_minimal(
    client,
    mock_db,
):
    export_item = ExportHistoryItem(
        job_id=JOB_ID,
        status="completed",
        filename=f"{JOB_ID}.tar.gz",
        size_bytes=2048,
        created_at=datetime(2026, 2, 9, tzinfo=timezone.utc),
        updated_at=datetime(2026, 2, 9, tzinfo=timezone.utc),
        error_message=None,
        download_ready=True,
    )

    with (
        patch("app.routers.backup.list_export_records", AsyncMock(return_value=[export_item])),
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch("app.routers.backup.logger.warning") as mock_warning,
        patch(
            "app.routers.backup.get_candidate_export_history",
            new_callable=AsyncMock,
            return_value={"exports": [{"job_id": str(JOB_ID)}]},
        ),
    ):
        resp = await client.get("/api/v1/data/exports")

    assert resp.status_code == 502
    public_detail = resp.json()["detail"]
    assert public_detail == {
        "message": "Rust export history shadow response validation failed",
        "reason_code": "rust_shadow_validation_error",
        "validation_error_count": 4,
        "validation_errors_truncated": False,
    }
    shadow_event = mock_warning.call_args.kwargs["extra"]["shadow_event"]
    assert shadow_event["public_detail"] == public_detail
    assert shadow_event["internal_detail"] == {
        "message": "Rust export history shadow response validation failed",
        "reason_code": "rust_shadow_validation_error",
        "validation_error_count": 4,
        "validation_errors_truncated": False,
        "validation_errors": [
            {
                "path": "exports.0.status",
                "message": "Field required",
                "type": "missing",
            },
            {
                "path": "exports.0.created_at",
                "message": "Field required",
                "type": "missing",
            },
            {
                "path": "exports.0.updated_at",
                "message": "Field required",
                "type": "missing",
            },
            {
                "path": "exports.0.download_ready",
                "message": "Field required",
                "type": "missing",
            },
        ],
    }


@pytest.mark.asyncio
async def test_get_export_history_maps_materialize_control_plane_error(
    client,
    mock_db,
):
    export_item = ExportHistoryItem(
        job_id=JOB_ID,
        status="completed",
        filename=f"{JOB_ID}.tar.gz",
        size_bytes=2048,
        created_at=datetime(2026, 2, 9, tzinfo=timezone.utc),
        updated_at=datetime(2026, 2, 9, tzinfo=timezone.utc),
        error_message=None,
        download_ready=True,
    )
    rust_payload = {
        "exports": [
            {
                "job_id": str(JOB_ID),
                "status": "completed",
                "filename": f"{JOB_ID}.tar.gz",
                "size_bytes": 2048,
                "created_at": "2026-02-09T00:00:00Z",
                "updated_at": "2026-02-09T00:00:00Z",
                "error_message": None,
                "download_ready": True,
            }
        ]
    }

    with (
        patch("app.routers.backup.list_export_records", AsyncMock(return_value=[export_item])),
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.get_candidate_export_history",
            new_callable=AsyncMock,
            return_value=rust_payload,
        ),
        patch(
            "app.routers.backup.materialize_candidate_export_history_response",
            new_callable=AsyncMock,
            side_effect=CandidateWriteClientError(
                "boom",
                status_code=502,
                body={"error": "Rust control-plane request failed"},
            ),
        ),
    ):
        resp = await client.get("/api/v1/data/exports")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust control-plane request failed"


@pytest.mark.asyncio
async def test_get_export_history_rejects_materialized_response_mismatch(
    client,
    mock_db,
):
    export_item = ExportHistoryItem(
        job_id=JOB_ID,
        status="completed",
        filename=f"{JOB_ID}.tar.gz",
        size_bytes=2048,
        created_at=datetime(2026, 2, 9, tzinfo=timezone.utc),
        updated_at=datetime(2026, 2, 9, tzinfo=timezone.utc),
        error_message=None,
        download_ready=True,
    )
    rust_payload = {
        "exports": [
            {
                "job_id": str(JOB_ID),
                "status": "completed",
                "filename": f"{JOB_ID}.tar.gz",
                "size_bytes": 2048,
                "created_at": "2026-02-09T00:00:00Z",
                "updated_at": "2026-02-09T00:00:00Z",
                "error_message": None,
                "download_ready": True,
            }
        ]
    }
    materialized_payload = {
        "exports": [
            {
                "job_id": str(JOB_ID),
                "status": "completed",
                "filename": f"{JOB_ID}.tar.gz",
                "size_bytes": 2048,
                "created_at": "2026-02-09T00:00:00Z",
                "updated_at": "2026-02-09T00:00:00Z",
                "error_message": None,
                "download_ready": False,
            }
        ]
    }

    with (
        patch("app.routers.backup.list_export_records", AsyncMock(return_value=[export_item])),
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.get_candidate_export_history",
            new_callable=AsyncMock,
            return_value=rust_payload,
        ),
        patch(
            "app.routers.backup.materialize_candidate_export_history_response",
            new_callable=AsyncMock,
            return_value=materialized_payload,
        ),
    ):
        resp = await client.get("/api/v1/data/exports")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust export history materialize response validation failed"


@pytest.mark.asyncio
async def test_get_export_history_candidate_write_shadow_compare_surfaces_mismatch(
    client,
    mock_db,
):
    export_item = ExportHistoryItem(
        job_id=JOB_ID,
        status="completed",
        filename=f"{JOB_ID}.tar.gz",
        size_bytes=2048,
        created_at=datetime(2026, 2, 9, tzinfo=timezone.utc),
        updated_at=datetime(2026, 2, 9, tzinfo=timezone.utc),
        error_message=None,
        download_ready=True,
    )
    rust_payload = {
        "exports": [
            {
                "job_id": str(JOB_ID),
                "status": "completed",
                "filename": f"{JOB_ID}.tar.gz",
                "size_bytes": 2048,
                "created_at": "2026-02-09T00:00:00Z",
                "updated_at": "2026-02-09T00:00:00Z",
                "error_message": None,
                "download_ready": False,
            }
        ]
    }

    with (
        patch("app.routers.backup.list_export_records", AsyncMock(return_value=[export_item])),
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch("app.routers.backup.logger.warning") as mock_warning,
        patch(
            "app.routers.backup.get_candidate_export_history",
            new_callable=AsyncMock,
            return_value=rust_payload,
        ),
    ):
        resp = await client.get("/api/v1/data/exports")

    assert resp.status_code == 502
    public_detail = resp.json()["detail"]
    assert public_detail == {
        "message": "Rust export history shadow mismatch",
        "reason_code": "rust_shadow_mismatch",
        "mismatch_count": 1,
        "mismatched_fields_truncated": False,
    }
    shadow_event = mock_warning.call_args.kwargs["extra"]["shadow_event"]
    assert shadow_event["event_name"] == "export_history_shadow_compare_failed"
    assert shadow_event["public_detail"] == public_detail
    assert shadow_event["internal_detail"] == {
        "message": "Rust export history shadow mismatch",
        "reason_code": "rust_shadow_mismatch",
        "mismatch_count": 1,
        "mismatched_fields_truncated": False,
        "mismatched_fields": [
            {
                "path": "exports[0].download_ready",
                "python": True,
                "rust": False,
            }
        ],
    }


@pytest.mark.asyncio
async def test_trigger_restore_backup_not_found(client, mock_db):
    """POST /api/v1/data/restore returns 404 if backup file not found."""
    with patch("app.routers.backup.list_backups") as mock_list:
        mock_list.return_value = []

        resp = await client.post("/api/v1/data/restore", json={
            "filename": "nonexistent.tar.gz",
        })

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Backup not found"


@pytest.mark.asyncio
async def test_trigger_restore_backup_not_found_candidate_write_materializes_detail(
    client,
    mock_db,
    backup_materialize_mocks,
):
    with (
        patch("app.routers.backup.list_backups", return_value=[]),
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.get_candidate_backup_list",
            new_callable=AsyncMock,
            return_value={"backups": []},
        ),
    ):
        resp = await client.post("/api/v1/data/restore", json={"filename": "nonexistent.tar.gz"})

    assert resp.status_code == RESTORE_ERROR_FIXTURE["backup_not_found"]["status_code"]
    assert resp.json()["detail"] == RESTORE_ERROR_FIXTURE["backup_not_found"]["detail"]
    backup_materialize_mocks["restore_backup_not_found"].assert_awaited_once_with()


@pytest.mark.asyncio
async def test_trigger_restore_backup_not_found_candidate_write_rejects_non_error_status_code_payload(
    client,
    mock_db,
):
    with (
        patch("app.routers.backup.list_backups", return_value=[]),
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.get_candidate_backup_list",
            new_callable=AsyncMock,
            return_value={"backups": []},
        ),
        patch(
            "app.routers.backup.materialize_candidate_restore_backup_not_found_detail",
            new_callable=AsyncMock,
            return_value={"status_code": 200, "detail": "Backup not found"},
        ),
    ):
        resp = await client.post("/api/v1/data/restore", json={"filename": "nonexistent.tar.gz"})

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust restore backup-not-found response validation failed"


@pytest.mark.asyncio
async def test_trigger_restore_backup_not_found_candidate_write_rejects_wrong_detail_payload(
    client,
    mock_db,
):
    with (
        patch("app.routers.backup.list_backups", return_value=[]),
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.get_candidate_backup_list",
            new_callable=AsyncMock,
            return_value={"backups": []},
        ),
        patch(
            "app.routers.backup.materialize_candidate_restore_backup_not_found_detail",
            new_callable=AsyncMock,
            return_value={"status_code": 404, "detail": "Missing backup artifact"},
        ),
    ):
        resp = await client.post("/api/v1/data/restore", json={"filename": "nonexistent.tar.gz"})

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust restore backup-not-found response validation failed"


@pytest.mark.asyncio
async def test_trigger_restore_candidate_write_shadow_compare_surfaces_backup_list_transport_error(
    client,
    mock_db,
):
    with (
        patch("app.routers.backup.list_backups", return_value=[]),
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch("app.routers.backup.logger.warning") as mock_warning,
        patch(
            "app.routers.backup.get_candidate_backup_list",
            new_callable=AsyncMock,
            side_effect=CandidateWriteClientError(
                "boom",
                status_code=502,
                body={"error": "Rust control-plane request failed"},
            ),
        ),
    ):
        resp = await client.post("/api/v1/data/restore", json={"filename": "nonexistent.tar.gz"})

    assert resp.status_code == 502
    public_detail = resp.json()["detail"]
    assert public_detail == {
        "message": "Rust backup list shadow read failed",
        "reason_code": "rust_shadow_transport_error",
    }
    mock_warning.assert_called_once_with(
        "Rust backup list shadow compare failed",
        extra={
            "shadow_event": {
                "event_name": "backup_list_shadow_compare_failed",
                "schema_version": 1,
                "user_id": str(USER_ID),
                "reason_code": "rust_shadow_transport_error",
                "public_detail": public_detail,
                "internal_detail": {
                    "message": "Rust backup list shadow read failed",
                    "reason_code": "rust_shadow_transport_error",
                    "rust_status_code": 502,
                    "rust_error": "Rust control-plane request failed",
                },
            }
        },
    )


@pytest.mark.asyncio
async def test_trigger_restore_candidate_write_shadow_compare_surfaces_backup_list_mismatch(
    client,
    mock_db,
):
    with (
        patch(
            "app.routers.backup.list_backups",
            return_value=[
                {
                    "filename": "backup-2026.tar.gz",
                    "date": "2026-02-09",
                    "size_bytes": 1024,
                    "size_human": "1.0 KB",
                }
            ],
        ),
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch("app.routers.backup.logger.warning") as mock_warning,
        patch(
            "app.routers.backup.get_candidate_backup_list",
            new_callable=AsyncMock,
            return_value={"backups": []},
        ),
    ):
        resp = await client.post("/api/v1/data/restore", json={"filename": "backup-2026.tar.gz"})

    assert resp.status_code == 502
    public_detail = resp.json()["detail"]
    assert public_detail == {
        "message": "Rust backup list shadow mismatch",
        "reason_code": "rust_shadow_mismatch",
        "mismatch_count": 1,
        "mismatched_fields_truncated": False,
    }
    shadow_event = mock_warning.call_args.kwargs["extra"]["shadow_event"]
    assert shadow_event["event_name"] == "backup_list_shadow_compare_failed"
    assert shadow_event["public_detail"] == public_detail
    assert shadow_event["internal_detail"] == {
        "message": "Rust backup list shadow mismatch",
        "reason_code": "rust_shadow_mismatch",
        "mismatch_count": 1,
        "mismatched_fields_truncated": False,
        "mismatched_fields": [
            {
                "path": "backups[0]",
                "python": (
                    '{"date": "2026-02-09", "filename": "backup-2026.tar.gz", '
                    '"size_bytes": 1024, "size_human": "1.0 KB"}'
                ),
                "rust": "<missing>",
            },
        ],
    }


@pytest.mark.asyncio
async def test_trigger_restore_success(client, mock_db, backup_materialize_mocks):
    """POST /api/v1/data/restore starts a restore job."""

    def _refresh_side_effect(obj):
        obj.id = JOB_ID
        obj.status = "pending"

    mock_db.refresh = AsyncMock(side_effect=_refresh_side_effect)

    with patch("app.routers.backup.list_backups") as mock_list, \
         patch("app.routers.backup.restore_user_task") as mock_task, \
         patch("app.routers.backup.rust_candidate_write_enabled", return_value=True), \
         patch(
             "app.routers.backup.create_candidate_restore_start",
             new_callable=AsyncMock,
             return_value={
                "job_id": str(JOB_ID),
                "status": "pending",
                "message": "Restore job started. Your data will be read-only during restore.",
            },
         ) as mock_restore_start, \
         patch(
             "app.routers.backup.get_candidate_backup_list",
             new_callable=AsyncMock,
             return_value={
                 "backups": [
                     {
                         "filename": "backup-2026.tar.gz",
                         "date": "2026-02-09",
                         "size_bytes": 1024,
                         "size_human": "1.0 KB",
                     }
                 ]
             },
         ):
        _mock_candidate_start_job(
            mock_db,
            job_type="restore",
            payload={"filename": "backup-2026.tar.gz"},
        )
        mock_list.return_value = [
            {"filename": "backup-2026.tar.gz", "date": "2026-02-09", "size_bytes": 1024, "size_human": "1.0 KB"},
        ]
        mock_task.kiq = AsyncMock()

        resp = await client.post("/api/v1/data/restore", json={
            "filename": "backup-2026.tar.gz",
        })

    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "pending"
    mock_restore_start.assert_awaited_once_with(
        user_id=USER_ID,
        filename="backup-2026.tar.gz",
    )
    mock_task.kiq.assert_not_awaited()
    backup_materialize_mocks["restore_start"].assert_awaited_once_with(job_id=str(JOB_ID))


@pytest.mark.asyncio
async def test_trigger_restore_python_emitter_gate_returns_503_before_async_job_or_enqueue(
    client,
    mock_db,
):
    mock_db.add = MagicMock()
    mock_db.commit = AsyncMock()
    mock_db.refresh = AsyncMock()

    with (
        patch("app.routers.backup.list_backups") as mock_list,
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=False),
        patch(
            "app.routers.backup.get_settings",
            return_value=MagicMock(PYTHON_BACKUP_EXPORT_RESTORE_EMITTER_ENABLED=False),
        ),
        patch("app.routers.backup.restore_user_task") as mock_restore_task,
    ):
        mock_list.return_value = [
            {
                "filename": "backup-2026.tar.gz",
                "date": "2026-02-09",
                "size_bytes": 1024,
                "size_human": "1.0 KB",
            }
        ]
        mock_restore_task.kiq = AsyncMock()
        resp = await client.post(
            "/api/v1/data/restore",
            json={"filename": "backup-2026.tar.gz"},
        )

    assert resp.status_code == 503
    assert resp.json()["detail"] == "Python backup/export/restore emitter disabled"
    mock_db.add.assert_not_called()
    mock_db.commit.assert_not_awaited()
    mock_db.refresh.assert_not_awaited()
    mock_restore_task.kiq.assert_not_awaited()


@pytest.mark.asyncio
async def test_trigger_restore_success_candidate_write_rejects_payload_mismatch(
    client,
    mock_db,
):
    _mock_candidate_start_job(
        mock_db,
        job_type="restore",
        payload={"filename": "other-backup.tar.gz"},
    )

    with (
        patch("app.routers.backup.list_backups") as mock_list,
        patch("app.routers.backup.restore_user_task") as mock_task,
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.create_candidate_restore_start",
            new_callable=AsyncMock,
            return_value={
                "job_id": str(JOB_ID),
                "status": "pending",
                "message": "Restore job started. Your data will be read-only during restore.",
            },
        ),
        patch(
            "app.routers.backup.get_candidate_backup_list",
            new_callable=AsyncMock,
            return_value={
                "backups": [
                    {
                        "filename": "backup-2026.tar.gz",
                        "date": "2026-02-09",
                        "size_bytes": 1024,
                        "size_human": "1.0 KB",
                    }
                ]
            },
        ),
        patch(
            "app.routers.backup.materialize_candidate_restore_start_response",
            new_callable=AsyncMock,
        ) as materialize_mock,
    ):
        mock_list.return_value = [
            {"filename": "backup-2026.tar.gz", "date": "2026-02-09", "size_bytes": 1024, "size_human": "1.0 KB"},
        ]
        mock_task.kiq = AsyncMock()

        resp = await client.post("/api/v1/data/restore", json={"filename": "backup-2026.tar.gz"})

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust restore start response validation failed"
    materialize_mock.assert_not_awaited()
    mock_task.kiq.assert_not_awaited()


@pytest.mark.asyncio
async def test_trigger_restore_success_candidate_write_rejects_wrong_job_type(
    client,
    mock_db,
    backup_materialize_mocks,
):
    _mock_candidate_start_job(
        mock_db,
        job_type="backup",
        payload={"filename": "backup-2026.tar.gz"},
    )

    with (
        patch("app.routers.backup.list_backups") as mock_list,
        patch("app.routers.backup.restore_user_task") as mock_task,
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.create_candidate_restore_start",
            new_callable=AsyncMock,
            return_value={
                "job_id": str(JOB_ID),
                "status": "pending",
                "message": "Restore job started. Your data will be read-only during restore.",
            },
        ),
        patch(
            "app.routers.backup.get_candidate_backup_list",
            new_callable=AsyncMock,
            return_value={
                "backups": [
                    {
                        "filename": "backup-2026.tar.gz",
                        "date": "2026-02-09",
                        "size_bytes": 1024,
                        "size_human": "1.0 KB",
                    }
                ]
            },
        ),
    ):
        mock_list.return_value = [
            {
                "filename": "backup-2026.tar.gz",
                "date": "2026-02-09",
                "size_bytes": 1024,
                "size_human": "1.0 KB",
            },
        ]
        mock_task.kiq = AsyncMock()

        resp = await client.post(
            "/api/v1/data/restore",
            json={"filename": "backup-2026.tar.gz"},
        )

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust restore start response validation failed"
    backup_materialize_mocks["restore_start"].assert_not_awaited()
    mock_task.kiq.assert_not_awaited()


@pytest.mark.parametrize(
    ("scenario", "job_overrides"),
    [
        ("missing_job", None),
        (
            "wrong_user",
            {
                "user_id": uuid.UUID("00000000-0000-0000-0000-000000000099"),
                "job_type": "restore",
                "payload": {"filename": "backup-2026.tar.gz"},
            },
        ),
        (
            "wrong_status",
            {
                "job_type": "restore",
                "status": "running",
                "payload": {"filename": "backup-2026.tar.gz"},
            },
        ),
    ],
)
@pytest.mark.asyncio
async def test_trigger_restore_success_candidate_write_rejects_invalid_persisted_start_job_identity(
    scenario,
    job_overrides,
    client,
    mock_db,
):
    if job_overrides is None:
        result = MagicMock()
        result.scalar_one_or_none = MagicMock(return_value=None)
        mock_db.execute = AsyncMock(return_value=result)
    else:
        _mock_candidate_start_job(mock_db, **job_overrides)

    with (
        patch("app.routers.backup.list_backups") as mock_list,
        patch("app.routers.backup.restore_user_task") as mock_task,
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.create_candidate_restore_start",
            new_callable=AsyncMock,
            return_value={
                "job_id": str(JOB_ID),
                "status": "pending",
                "message": "Restore job started. Your data will be read-only during restore.",
            },
        ),
        patch(
            "app.routers.backup.get_candidate_backup_list",
            new_callable=AsyncMock,
            return_value={
                "backups": [
                    {
                        "filename": "backup-2026.tar.gz",
                        "date": "2026-02-09",
                        "size_bytes": 1024,
                        "size_human": "1.0 KB",
                    }
                ]
            },
        ),
        patch(
            "app.routers.backup.materialize_candidate_restore_start_response",
            new_callable=AsyncMock,
        ) as materialize_mock,
    ):
        mock_list.return_value = [
            {
                "filename": "backup-2026.tar.gz",
                "date": "2026-02-09",
                "size_bytes": 1024,
                "size_human": "1.0 KB",
            },
        ]
        mock_task.kiq = AsyncMock()

        resp = await client.post(
            "/api/v1/data/restore",
            json={"filename": "backup-2026.tar.gz"},
        )

    assert resp.status_code == 502, scenario
    assert resp.json()["detail"] == "Rust restore start response validation failed"
    materialize_mock.assert_not_awaited()
    mock_task.kiq.assert_not_awaited()


@pytest.mark.asyncio
async def test_trigger_restore_success_candidate_write_rejects_wrong_candidate_status(
    client,
    mock_db,
):
    with (
        patch("app.routers.backup.list_backups") as mock_list,
        patch("app.routers.backup.restore_user_task") as mock_task,
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.create_candidate_restore_start",
            new_callable=AsyncMock,
            return_value={
                "job_id": str(JOB_ID),
                "status": "completed",
                "message": "Restore job started. Your data will be read-only during restore.",
            },
        ),
        patch(
            "app.routers.backup.get_candidate_backup_list",
            new_callable=AsyncMock,
            return_value={
                "backups": [
                    {
                        "filename": "backup-2026.tar.gz",
                        "date": "2026-02-09",
                        "size_bytes": 1024,
                        "size_human": "1.0 KB",
                    }
                ]
            },
        ),
        patch(
            "app.routers.backup.materialize_candidate_restore_start_response",
            new_callable=AsyncMock,
        ) as materialize_mock,
    ):
        mock_list.return_value = [
            {"filename": "backup-2026.tar.gz", "date": "2026-02-09", "size_bytes": 1024, "size_human": "1.0 KB"},
        ]
        mock_task.kiq = AsyncMock()

        resp = await client.post("/api/v1/data/restore", json={"filename": "backup-2026.tar.gz"})

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust restore start response validation failed"
    materialize_mock.assert_not_awaited()
    mock_task.kiq.assert_not_awaited()


@pytest.mark.asyncio
async def test_trigger_restore_success_candidate_write_rejects_wrong_candidate_message(
    client,
    mock_db,
):
    with (
        patch("app.routers.backup.list_backups") as mock_list,
        patch("app.routers.backup.restore_user_task") as mock_task,
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.create_candidate_restore_start",
            new_callable=AsyncMock,
            return_value={
                "job_id": str(JOB_ID),
                "status": "pending",
                "message": "Restore queued successfully",
            },
        ),
        patch(
            "app.routers.backup.get_candidate_backup_list",
            new_callable=AsyncMock,
            return_value={
                "backups": [
                    {
                        "filename": "backup-2026.tar.gz",
                        "date": "2026-02-09",
                        "size_bytes": 1024,
                        "size_human": "1.0 KB",
                    }
                ]
            },
        ),
        patch(
            "app.routers.backup.materialize_candidate_restore_start_response",
            new_callable=AsyncMock,
        ) as materialize_mock,
    ):
        mock_list.return_value = [
            {"filename": "backup-2026.tar.gz", "date": "2026-02-09", "size_bytes": 1024, "size_human": "1.0 KB"},
        ]
        mock_task.kiq = AsyncMock()

        resp = await client.post("/api/v1/data/restore", json={"filename": "backup-2026.tar.gz"})

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust restore start response validation failed"
    materialize_mock.assert_not_awaited()
    mock_task.kiq.assert_not_awaited()


@pytest.mark.asyncio
async def test_trigger_restore_success_candidate_write_rejects_unexpected_candidate_keys(
    client,
    mock_db,
):
    with (
        patch("app.routers.backup.list_backups") as mock_list,
        patch("app.routers.backup.restore_user_task") as mock_task,
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.create_candidate_restore_start",
            new_callable=AsyncMock,
            return_value={
                "job_id": str(JOB_ID),
                "status": "pending",
                "message": "Restore job started. Your data will be read-only during restore.",
                "warnings": None,
            },
        ),
        patch(
            "app.routers.backup.get_candidate_backup_list",
            new_callable=AsyncMock,
            return_value={
                "backups": [
                    {
                        "filename": "backup-2026.tar.gz",
                        "date": "2026-02-09",
                        "size_bytes": 1024,
                        "size_human": "1.0 KB",
                    }
                ]
            },
        ),
        patch(
            "app.routers.backup.materialize_candidate_restore_start_response",
            new_callable=AsyncMock,
        ) as materialize_mock,
    ):
        mock_list.return_value = [
            {"filename": "backup-2026.tar.gz", "date": "2026-02-09", "size_bytes": 1024, "size_human": "1.0 KB"},
        ]
        mock_task.kiq = AsyncMock()

        resp = await client.post("/api/v1/data/restore", json={"filename": "backup-2026.tar.gz"})

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust restore start response validation failed"
    materialize_mock.assert_not_awaited()
    mock_task.kiq.assert_not_awaited()


@pytest.mark.asyncio
async def test_trigger_restore_success_candidate_write_rejects_missing_candidate_key(
    client,
    mock_db,
):
    with (
        patch("app.routers.backup.list_backups") as mock_list,
        patch("app.routers.backup.restore_user_task") as mock_task,
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.create_candidate_restore_start",
            new_callable=AsyncMock,
            return_value={
                "job_id": str(JOB_ID),
                "status": "pending",
            },
        ),
        patch(
            "app.routers.backup.get_candidate_backup_list",
            new_callable=AsyncMock,
            return_value={
                "backups": [
                    {
                        "filename": "backup-2026.tar.gz",
                        "date": "2026-02-09",
                        "size_bytes": 1024,
                        "size_human": "1.0 KB",
                    }
                ]
            },
        ),
        patch(
            "app.routers.backup.materialize_candidate_restore_start_response",
            new_callable=AsyncMock,
        ) as materialize_mock,
    ):
        mock_list.return_value = [
            {"filename": "backup-2026.tar.gz", "date": "2026-02-09", "size_bytes": 1024, "size_human": "1.0 KB"},
        ]
        mock_task.kiq = AsyncMock()

        resp = await client.post("/api/v1/data/restore", json={"filename": "backup-2026.tar.gz"})

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust restore start response validation failed"
    materialize_mock.assert_not_awaited()
    mock_task.kiq.assert_not_awaited()


@pytest.mark.asyncio
async def test_trigger_restore_accepts_rust_compatible_archive_from_normal_backup_root(
    client, mock_db
):
    def _refresh_side_effect(obj):
        obj.id = JOB_ID
        obj.status = "pending"

    mock_db.refresh = AsyncMock(side_effect=_refresh_side_effect)

    backup_root = Path(get_settings().STORAGE_PATH) / "backups" / str(USER_ID)
    backup_path = backup_root / "2026-04-18.tar.gz"
    backup_root.mkdir(parents=True, exist_ok=True)
    backup_path.write_bytes(b"rust-compatible backup archive")

    with (
        patch("app.routers.backup.restore_user_task") as mock_task,
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=False),
    ):
        mock_task.kiq = AsyncMock()
        try:
            resp = await client.post(
                "/api/v1/data/restore",
                json={"filename": "2026-04-18.tar.gz"},
            )
        finally:
            backup_path.unlink(missing_ok=True)
            shutil.rmtree(backup_root, ignore_errors=True)

    assert resp.status_code == 200
    assert resp.json()["status"] == "pending"
    mock_task.kiq.assert_awaited_once_with(str(USER_ID), "2026-04-18.tar.gz")


@pytest.mark.asyncio
async def test_trigger_restore_success_candidate_write_rejects_unexpected_warnings(
    client,
    mock_db,
):
    def _refresh_side_effect(obj):
        obj.id = JOB_ID
        obj.status = "pending"

    mock_db.refresh = AsyncMock(side_effect=_refresh_side_effect)
    _mock_candidate_start_job(
        mock_db,
        job_type="restore",
        payload={"filename": "backup-2026.tar.gz"},
    )

    with (
        patch("app.routers.backup.list_backups") as mock_list,
        patch("app.routers.backup.restore_user_task") as mock_task,
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.create_candidate_restore_start",
            new_callable=AsyncMock,
            return_value={
                "job_id": str(JOB_ID),
                "status": "pending",
                "message": "Restore job started. Your data will be read-only during restore.",
            },
        ),
        patch(
            "app.routers.backup.get_candidate_backup_list",
            new_callable=AsyncMock,
            return_value={
                "backups": [
                    {
                        "filename": "backup-2026.tar.gz",
                        "date": "2026-02-09",
                        "size_bytes": 1024,
                        "size_human": "1.0 KB",
                    }
                ]
            },
        ),
        patch(
            "app.routers.backup.materialize_candidate_restore_start_response",
            new_callable=AsyncMock,
            return_value={
                "job_id": str(JOB_ID),
                "status": "pending",
                "message": "Restore job started. Your data will be read-only during restore.",
                "warnings": ["unexpected"],
            },
        ),
    ):
        mock_list.return_value = [
            {"filename": "backup-2026.tar.gz", "date": "2026-02-09", "size_bytes": 1024, "size_human": "1.0 KB"},
        ]
        mock_task.kiq = AsyncMock()

        resp = await client.post("/api/v1/data/restore", json={"filename": "backup-2026.tar.gz"})

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust restore start materialize response validation failed"


@pytest.mark.asyncio
async def test_trigger_restore_success_candidate_write_rejects_missing_warnings_key(
    client,
    mock_db,
):
    def _refresh_side_effect(obj):
        obj.id = JOB_ID
        obj.status = "pending"

    mock_db.refresh = AsyncMock(side_effect=_refresh_side_effect)
    _mock_candidate_start_job(
        mock_db,
        job_type="restore",
        payload={"filename": "backup-2026.tar.gz"},
    )

    with (
        patch("app.routers.backup.list_backups") as mock_list,
        patch("app.routers.backup.restore_user_task") as mock_task,
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.create_candidate_restore_start",
            new_callable=AsyncMock,
            return_value={
                "job_id": str(JOB_ID),
                "status": "pending",
                "message": "Restore job started. Your data will be read-only during restore.",
            },
        ),
        patch(
            "app.routers.backup.get_candidate_backup_list",
            new_callable=AsyncMock,
            return_value={
                "backups": [
                    {
                        "filename": "backup-2026.tar.gz",
                        "date": "2026-02-09",
                        "size_bytes": 1024,
                        "size_human": "1.0 KB",
                    }
                ]
            },
        ),
        patch(
            "app.routers.backup.materialize_candidate_restore_start_response",
            new_callable=AsyncMock,
            return_value={
                "job_id": str(JOB_ID),
                "status": "pending",
                "message": "Restore job started. Your data will be read-only during restore.",
            },
        ),
    ):
        mock_list.return_value = [
            {"filename": "backup-2026.tar.gz", "date": "2026-02-09", "size_bytes": 1024, "size_human": "1.0 KB"},
        ]
        mock_task.kiq = AsyncMock()

        resp = await client.post("/api/v1/data/restore", json={"filename": "backup-2026.tar.gz"})

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust restore start materialize response validation failed"


@pytest.mark.asyncio
async def test_trigger_restore_success_candidate_write_rejects_wrong_status(
    client,
    mock_db,
):
    def _refresh_side_effect(obj):
        obj.id = JOB_ID
        obj.status = "pending"

    mock_db.refresh = AsyncMock(side_effect=_refresh_side_effect)
    _mock_candidate_start_job(
        mock_db,
        job_type="restore",
        payload={"filename": "backup-2026.tar.gz"},
    )

    with (
        patch("app.routers.backup.list_backups") as mock_list,
        patch("app.routers.backup.restore_user_task") as mock_task,
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.create_candidate_restore_start",
            new_callable=AsyncMock,
            return_value={
                "job_id": str(JOB_ID),
                "status": "pending",
                "message": "Restore job started. Your data will be read-only during restore.",
            },
        ),
        patch(
            "app.routers.backup.get_candidate_backup_list",
            new_callable=AsyncMock,
            return_value={
                "backups": [
                    {
                        "filename": "backup-2026.tar.gz",
                        "date": "2026-02-09",
                        "size_bytes": 1024,
                        "size_human": "1.0 KB",
                    }
                ]
            },
        ),
        patch(
            "app.routers.backup.materialize_candidate_restore_start_response",
            new_callable=AsyncMock,
            return_value={
                "job_id": str(JOB_ID),
                "status": "completed",
                "message": "Restore job started. Your data will be read-only during restore.",
                "warnings": None,
            },
        ),
    ):
        mock_list.return_value = [
            {"filename": "backup-2026.tar.gz", "date": "2026-02-09", "size_bytes": 1024, "size_human": "1.0 KB"},
        ]
        mock_task.kiq = AsyncMock()

        resp = await client.post("/api/v1/data/restore", json={"filename": "backup-2026.tar.gz"})

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust restore start materialize response validation failed"


@pytest.mark.asyncio
async def test_trigger_import_success(client, mock_db, backup_materialize_mocks):
    """POST /api/v1/data/import completes import and returns public success payload."""
    job = AsyncJob()
    job.id = JOB_ID
    job.user_id = USER_ID
    job.job_type = "import"
    job.status = "running"

    def _refresh_side_effect(obj):
        obj.id = JOB_ID
        obj.user_id = USER_ID
        obj.job_type = "import"
        obj.status = "running"

    mock_db.refresh = AsyncMock(side_effect=_refresh_side_effect)
    result = MagicMock()
    result.scalar_one = MagicMock(return_value=job)
    mock_db.execute = AsyncMock(return_value=result)

    import_result = {
        "status": "ok",
        "message": "Import (replace) completed",
        "warnings": [
            "Failed to queue vector rebuild for character 00000000-0000-0000-0000-000000000012: timeout"
        ],
    }

    with patch(
        "app.routers.backup.import_user_data",
        new_callable=AsyncMock,
        return_value=import_result,
    ), patch("app.routers.backup.rust_candidate_write_enabled", return_value=True):
        resp = await client.post(
            "/api/v1/data/import",
            files={
                "file": (
                    "import.tar.gz",
                    b"fake import archive",
                    "application/gzip",
                ),
            },
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["job_id"] == str(JOB_ID)
    assert data["status"] == "completed"
    assert data["message"] == "Import (replace) completed"
    assert data["warnings"] == import_result["warnings"]
    backup_materialize_mocks["import_success"].assert_awaited_once_with(
        job_id=str(JOB_ID),
        message="Import (replace) completed",
        warnings=import_result["warnings"],
    )


@pytest.mark.asyncio
async def test_trigger_import_success_candidate_write_rejects_mismatched_warnings(
    client,
    mock_db,
):
    job = AsyncJob()
    job.id = JOB_ID
    job.user_id = USER_ID
    job.job_type = "import"
    job.status = "running"

    def _refresh_side_effect(obj):
        obj.id = JOB_ID
        obj.user_id = USER_ID
        obj.job_type = "import"
        obj.status = "running"

    mock_db.refresh = AsyncMock(side_effect=_refresh_side_effect)
    result = MagicMock()
    result.scalar_one = MagicMock(return_value=job)
    mock_db.execute = AsyncMock(return_value=result)

    import_result = {
        "status": "ok",
        "message": "Import (replace) completed",
        "warnings": [
            "Failed to queue vector rebuild for character 00000000-0000-0000-0000-000000000012: timeout"
        ],
    }

    with (
        patch(
            "app.routers.backup.import_user_data",
            new_callable=AsyncMock,
            return_value=import_result,
        ),
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.materialize_candidate_import_success_response",
            new_callable=AsyncMock,
            return_value={
                "job_id": str(JOB_ID),
                "status": "completed",
                "message": "Import (replace) completed",
                "warnings": ["different warning"],
            },
        ),
    ):
        resp = await client.post(
            "/api/v1/data/import",
            files={
                "file": (
                    "import.tar.gz",
                    b"fake import archive",
                    "application/gzip",
                ),
            },
        )

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust import success materialize response validation failed"


@pytest.mark.asyncio
async def test_trigger_import_success_candidate_write_rejects_unexpected_materialized_keys(
    client,
    mock_db,
):
    job = AsyncJob()
    job.id = JOB_ID
    job.user_id = USER_ID
    job.job_type = "import"
    job.status = "running"

    def _refresh_side_effect(obj):
        obj.id = JOB_ID
        obj.user_id = USER_ID
        obj.job_type = "import"
        obj.status = "running"

    mock_db.refresh = AsyncMock(side_effect=_refresh_side_effect)
    result = MagicMock()
    result.scalar_one = MagicMock(return_value=job)
    mock_db.execute = AsyncMock(return_value=result)

    import_result = {
        "status": "ok",
        "message": "Import (replace) completed",
        "warnings": [
            "Failed to queue vector rebuild for character 00000000-0000-0000-0000-000000000012: timeout"
        ],
    }

    with (
        patch(
            "app.routers.backup.import_user_data",
            new_callable=AsyncMock,
            return_value=import_result,
        ),
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.materialize_candidate_import_success_response",
            new_callable=AsyncMock,
            return_value={
                "job_id": str(JOB_ID),
                "status": "completed",
                "message": "Import (replace) completed",
                "warnings": import_result["warnings"],
                "extra_detail": "unexpected",
            },
        ),
    ):
        resp = await client.post(
            "/api/v1/data/import",
            files={
                "file": (
                    "import.tar.gz",
                    b"fake import archive",
                    "application/gzip",
                ),
            },
        )

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust import success materialize response validation failed"


@pytest.mark.asyncio
async def test_trigger_import_success_candidate_write_rejects_mismatched_message(
    client,
    mock_db,
):
    job = AsyncJob()
    job.id = JOB_ID
    job.user_id = USER_ID
    job.job_type = "import"
    job.status = "running"

    def _refresh_side_effect(obj):
        obj.id = JOB_ID
        obj.user_id = USER_ID
        obj.job_type = "import"
        obj.status = "running"

    mock_db.refresh = AsyncMock(side_effect=_refresh_side_effect)
    result = MagicMock()
    result.scalar_one = MagicMock(return_value=job)
    mock_db.execute = AsyncMock(return_value=result)

    import_result = {
        "status": "ok",
        "message": "Import (replace) completed",
        "warnings": [
            "Failed to queue vector rebuild for character 00000000-0000-0000-0000-000000000012: timeout"
        ],
    }

    with (
        patch(
            "app.routers.backup.import_user_data",
            new_callable=AsyncMock,
            return_value=import_result,
        ),
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.materialize_candidate_import_success_response",
            new_callable=AsyncMock,
            return_value={
                "job_id": str(JOB_ID),
                "status": "completed",
                "message": "Import completed",
                "warnings": import_result["warnings"],
            },
        ),
    ):
        resp = await client.post(
            "/api/v1/data/import",
            files={
                "file": (
                    "import.tar.gz",
                    b"fake import archive",
                    "application/gzip",
                ),
            },
        )

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust import success materialize response validation failed"


@pytest.mark.asyncio
async def test_download_export_candidate_write_materializes_not_ready_detail(
    client,
    mock_db,
    backup_materialize_mocks,
):
    job = _make_job(status="pending")
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=job)
    mock_db.execute = AsyncMock(return_value=result)

    rust_payload = {
        "id": str(JOB_ID),
        "job_type": "export",
        "status": "pending",
        "result": {
            "filename": f"{JOB_ID}.tar.gz",
            "size_bytes": 1024,
            "download_ready": False,
        },
        "error_message": None,
        "created_at": "2026-02-09T00:00:00Z",
        "updated_at": "2026-02-09T00:00:00Z",
    }

    with (
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.get_candidate_backup_job_status",
            new_callable=AsyncMock,
            return_value=rust_payload,
        ) as mock_rust_status,
    ):
        resp = await client.get(f"/api/v1/data/export/{JOB_ID}/download")

    assert resp.status_code == EXPORT_DOWNLOAD_NOT_READY_FIXTURE["not_ready"]["status_code"]
    assert resp.json()["detail"] == EXPORT_DOWNLOAD_NOT_READY_FIXTURE["not_ready"][
        "detail_template"
    ].format(status="pending")
    mock_rust_status.assert_awaited_once_with(user_id=USER_ID, job_id=JOB_ID)
    backup_materialize_mocks["export_download_not_ready"].assert_awaited_once_with(
        status="pending"
    )


@pytest.mark.asyncio
async def test_download_export_candidate_write_rejects_wrong_not_ready_status_code_payload(
    client,
    mock_db,
):
    job = _make_job(status="pending")
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=job)
    mock_db.execute = AsyncMock(return_value=result)

    rust_payload = {
        "id": str(JOB_ID),
        "job_type": "export",
        "status": "pending",
        "result": {
            "filename": f"{JOB_ID}.tar.gz",
            "size_bytes": 1024,
            "download_ready": False,
        },
        "error_message": None,
        "created_at": "2026-02-09T00:00:00Z",
        "updated_at": "2026-02-09T00:00:00Z",
    }

    with (
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.get_candidate_backup_job_status",
            new_callable=AsyncMock,
            return_value=rust_payload,
        ),
        patch(
            "app.routers.backup.materialize_candidate_export_download_not_ready_detail",
            new_callable=AsyncMock,
            return_value={"status_code": 404, "detail": "Export not ready, status: pending"},
        ),
    ):
        resp = await client.get(f"/api/v1/data/export/{JOB_ID}/download")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust export download not-ready response validation failed"


@pytest.mark.asyncio
async def test_download_export_candidate_write_rejects_wrong_not_ready_detail_payload(
    client,
    mock_db,
):
    job = _make_job(status="pending")
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=job)
    mock_db.execute = AsyncMock(return_value=result)

    rust_payload = {
        "id": str(JOB_ID),
        "job_type": "export",
        "status": "pending",
        "result": {
            "filename": f"{JOB_ID}.tar.gz",
            "size_bytes": 1024,
            "download_ready": False,
        },
        "error_message": None,
        "created_at": "2026-02-09T00:00:00Z",
        "updated_at": "2026-02-09T00:00:00Z",
    }

    with (
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.get_candidate_backup_job_status",
            new_callable=AsyncMock,
            return_value=rust_payload,
        ),
        patch(
            "app.routers.backup.materialize_candidate_export_download_not_ready_detail",
            new_callable=AsyncMock,
            return_value={"status_code": 400, "detail": "Export still warming up"},
        ),
    ):
        resp = await client.get(f"/api/v1/data/export/{JOB_ID}/download")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust export download not-ready response validation failed"


@pytest.mark.asyncio
async def test_download_export_candidate_write_materializes_missing_file_detail(
    client,
    mock_db,
    backup_materialize_mocks,
):
    job = _make_job(
        result={"filename": f"{JOB_ID}.tar.gz", "size_bytes": 1024},
    )
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=job)
    mock_db.execute = AsyncMock(return_value=result)
    rust_payload = {
        "id": str(JOB_ID),
        "job_type": "export",
        "status": "completed",
        "result": {
            "filename": f"{JOB_ID}.tar.gz",
            "size_bytes": 1024,
            "download_ready": False,
        },
        "error_message": None,
        "created_at": "2026-02-09T00:00:00Z",
        "updated_at": "2026-02-09T00:00:00Z",
    }
    with (
        patch("app.routers.backup.export_file_path") as mock_path,
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch("app.services.backup_catalog.export_file_path") as mock_catalog_path,
        patch(
            "app.routers.backup.get_candidate_backup_job_status",
            new_callable=AsyncMock,
            return_value=rust_payload,
        ) as mock_rust_status,
    ):
        mock_file = MagicMock(spec=Path)
        mock_file.exists.return_value = False
        mock_path.return_value = mock_file
        mock_catalog_path.return_value = mock_file

        resp = await client.get(f"/api/v1/data/export/{JOB_ID}/download")

    assert resp.status_code == EXPORT_DOWNLOAD_MISSING_FILE_FIXTURE["missing_file"]["status_code"]
    assert resp.json()["detail"] == EXPORT_DOWNLOAD_MISSING_FILE_FIXTURE["missing_file"]["detail"]
    mock_rust_status.assert_awaited_once_with(user_id=USER_ID, job_id=JOB_ID)
    backup_materialize_mocks["export_download_missing_file"].assert_awaited_once_with()


@pytest.mark.asyncio
async def test_download_export_candidate_write_rejects_wrong_missing_file_status_code_payload(
    client,
    mock_db,
):
    job = _make_job(
        result={"filename": f"{JOB_ID}.tar.gz", "size_bytes": 1024},
    )
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=job)
    mock_db.execute = AsyncMock(return_value=result)
    rust_payload = {
        "id": str(JOB_ID),
        "job_type": "export",
        "status": "completed",
        "result": {
            "filename": f"{JOB_ID}.tar.gz",
            "size_bytes": 1024,
            "download_ready": False,
        },
        "error_message": None,
        "created_at": "2026-02-09T00:00:00Z",
        "updated_at": "2026-02-09T00:00:00Z",
    }
    with (
        patch("app.routers.backup.export_file_path") as mock_path,
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch("app.services.backup_catalog.export_file_path") as mock_catalog_path,
        patch(
            "app.routers.backup.get_candidate_backup_job_status",
            new_callable=AsyncMock,
            return_value=rust_payload,
        ),
        patch(
            "app.routers.backup.materialize_candidate_export_download_missing_file_detail",
            new_callable=AsyncMock,
            return_value={"status_code": 400, "detail": "Export file not found on disk"},
        ),
    ):
        mock_file = MagicMock(spec=Path)
        mock_file.exists.return_value = False
        mock_path.return_value = mock_file
        mock_catalog_path.return_value = mock_file

        resp = await client.get(f"/api/v1/data/export/{JOB_ID}/download")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust export download missing-file response validation failed"


@pytest.mark.asyncio
async def test_download_export_candidate_write_rejects_wrong_missing_file_detail_payload(
    client,
    mock_db,
):
    job = _make_job(
        result={"filename": f"{JOB_ID}.tar.gz", "size_bytes": 1024},
    )
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=job)
    mock_db.execute = AsyncMock(return_value=result)
    rust_payload = {
        "id": str(JOB_ID),
        "job_type": "export",
        "status": "completed",
        "result": {
            "filename": f"{JOB_ID}.tar.gz",
            "size_bytes": 1024,
            "download_ready": False,
        },
        "error_message": None,
        "created_at": "2026-02-09T00:00:00Z",
        "updated_at": "2026-02-09T00:00:00Z",
    }
    with (
        patch("app.routers.backup.export_file_path") as mock_path,
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch("app.services.backup_catalog.export_file_path") as mock_catalog_path,
        patch(
            "app.routers.backup.get_candidate_backup_job_status",
            new_callable=AsyncMock,
            return_value=rust_payload,
        ),
        patch(
            "app.routers.backup.materialize_candidate_export_download_missing_file_detail",
            new_callable=AsyncMock,
            return_value={"status_code": 404, "detail": "Export archive vanished"},
        ),
    ):
        mock_file = MagicMock(spec=Path)
        mock_file.exists.return_value = False
        mock_path.return_value = mock_file
        mock_catalog_path.return_value = mock_file

        resp = await client.get(f"/api/v1/data/export/{JOB_ID}/download")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust export download missing-file response validation failed"


@pytest.mark.asyncio
async def test_download_export_candidate_write_materializes_missing_job_detail(
    client,
    mock_db,
    backup_materialize_mocks,
):
    missing_job_id = uuid.uuid4()
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    with patch("app.routers.backup.rust_candidate_write_enabled", return_value=True):
        resp = await client.get(f"/api/v1/data/export/{missing_job_id}/download")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Async Job not found"
    backup_materialize_mocks["backup_job_status_not_found"].assert_awaited_once_with()
    backup_materialize_mocks["export_download_not_ready"].assert_not_awaited()
    backup_materialize_mocks["export_download_missing_file"].assert_not_awaited()


@pytest.mark.asyncio
async def test_download_export_missing_job_maps_materialize_control_plane_error(
    client,
    mock_db,
):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    with patch("app.routers.backup.rust_candidate_write_enabled", return_value=True), patch(
        "app.routers.backup.materialize_candidate_backup_job_status_not_found_detail",
        new_callable=AsyncMock,
        side_effect=CandidateWriteClientError(
            "boom",
            status_code=502,
            body={"error": "Rust control-plane request failed"},
        ),
    ):
        resp = await client.get(f"/api/v1/data/export/{uuid.uuid4()}/download")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust control-plane request failed"


@pytest.mark.asyncio
async def test_trigger_import_invalid_archive(client, mock_db):
    resp = await client.post(
        "/api/v1/data/import",
        files={
            "file": (
                "import.txt",
                b"not a tarball",
                "text/plain",
            ),
        },
    )

    assert resp.status_code == 400
    assert resp.json()["detail"] == "File must be a .tar.gz archive"


@pytest.mark.asyncio
async def test_trigger_import_invalid_archive_candidate_write_materializes_detail(
    client,
    mock_db,
    backup_materialize_mocks,
):
    with patch("app.routers.backup.rust_candidate_write_enabled", return_value=True):
        resp = await client.post(
            "/api/v1/data/import",
            files={
                "file": (
                    "import.txt",
                    b"not a tarball",
                    "text/plain",
                ),
            },
        )

    assert resp.status_code == IMPORT_ERROR_FIXTURE["invalid_archive"]["status_code"]
    assert resp.json()["detail"] == IMPORT_ERROR_FIXTURE["invalid_archive"]["detail"]
    backup_materialize_mocks["import_invalid_archive"].assert_awaited_once_with()


@pytest.mark.asyncio
async def test_trigger_import_invalid_archive_candidate_write_rejects_invalid_materialized_detail_payload(
    client,
    mock_db,
):
    with (
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.materialize_candidate_import_invalid_archive_detail",
            new_callable=AsyncMock,
            return_value={"status_code": 400, "detail": {"bad": "shape"}},
        ),
    ):
        resp = await client.post(
            "/api/v1/data/import",
            files={
                "file": (
                    "import.txt",
                    b"not a tarball",
                    "text/plain",
                ),
            },
        )

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust import invalid-archive response validation failed"


@pytest.mark.asyncio
async def test_trigger_import_invalid_archive_candidate_write_rejects_bool_status_code_payload(
    client,
    mock_db,
):
    with (
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.materialize_candidate_import_invalid_archive_detail",
            new_callable=AsyncMock,
            return_value={"status_code": True, "detail": "bad"},
        ),
    ):
        resp = await client.post(
            "/api/v1/data/import",
            files={
                "file": (
                    "import.txt",
                    b"not a tarball",
                    "text/plain",
                ),
            },
        )

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust import invalid-archive response validation failed"


@pytest.mark.asyncio
async def test_trigger_import_invalid_archive_candidate_write_rejects_out_of_range_status_code_payload(
    client,
    mock_db,
):
    with (
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.materialize_candidate_import_invalid_archive_detail",
            new_callable=AsyncMock,
            return_value={"status_code": 42, "detail": "bad"},
        ),
    ):
        resp = await client.post(
            "/api/v1/data/import",
            files={
                "file": (
                    "import.txt",
                    b"not a tarball",
                    "text/plain",
                ),
            },
        )

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust import invalid-archive response validation failed"


@pytest.mark.asyncio
async def test_trigger_import_invalid_archive_candidate_write_rejects_unexpected_extra_key_payload(
    client,
    mock_db,
):
    with (
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.materialize_candidate_import_invalid_archive_detail",
            new_callable=AsyncMock,
            return_value={
                "status_code": 400,
                "detail": "File must be a .tar.gz archive",
                "extra": "unexpected",
            },
        ),
    ):
        resp = await client.post(
            "/api/v1/data/import",
            files={
                "file": (
                    "import.txt",
                    b"not a tarball",
                    "text/plain",
                ),
            },
        )

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust import invalid-archive response validation failed"


@pytest.mark.asyncio
async def test_trigger_import_too_large(client, mock_db):
    with patch("app.routers.backup.MAX_IMPORT_SIZE_BYTES", 3):
        resp = await client.post(
            "/api/v1/data/import",
            files={
                "file": (
                    "import.tar.gz",
                    b"abcd",
                    "application/gzip",
                ),
            },
        )

    assert resp.status_code == 400
    assert resp.json()["detail"] == "Archive too large (max 500MB)"


@pytest.mark.asyncio
async def test_trigger_import_too_large_candidate_write_materializes_detail(
    client,
    mock_db,
    backup_materialize_mocks,
):
    with patch("app.routers.backup.MAX_IMPORT_SIZE_BYTES", 3), patch(
        "app.routers.backup.rust_candidate_write_enabled",
        return_value=True,
    ):
        resp = await client.post(
            "/api/v1/data/import",
            files={
                "file": (
                    "import.tar.gz",
                    b"abcd",
                    "application/gzip",
                ),
            },
        )

    assert resp.status_code == IMPORT_ERROR_FIXTURE["archive_too_large"]["status_code"]
    assert resp.json()["detail"] == IMPORT_ERROR_FIXTURE["archive_too_large"]["detail"]
    backup_materialize_mocks["import_archive_too_large"].assert_awaited_once_with()


@pytest.mark.asyncio
async def test_trigger_import_too_large_candidate_write_rejects_invalid_materialized_detail_payload(
    client,
    mock_db,
):
    with (
        patch("app.routers.backup.MAX_IMPORT_SIZE_BYTES", 3),
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.materialize_candidate_import_archive_too_large_detail",
            new_callable=AsyncMock,
            return_value=["invalid-payload"],
        ),
    ):
        resp = await client.post(
            "/api/v1/data/import",
            files={
                "file": (
                    "import.tar.gz",
                    b"abcd",
                    "application/gzip",
                ),
            },
        )

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust import archive-too-large response validation failed"


@pytest.mark.asyncio
async def test_trigger_import_too_large_candidate_write_rejects_wrong_detail_payload(
    client,
    mock_db,
):
    with (
        patch("app.routers.backup.MAX_IMPORT_SIZE_BYTES", 3),
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.materialize_candidate_import_archive_too_large_detail",
            new_callable=AsyncMock,
            return_value={"status_code": 400, "detail": "Archive exceeded size cap"},
        ),
    ):
        resp = await client.post(
            "/api/v1/data/import",
            files={
                "file": (
                    "import.tar.gz",
                    b"abcd",
                    "application/gzip",
                ),
            },
        )

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust import archive-too-large response validation failed"


@pytest.mark.asyncio
async def test_trigger_import_too_large_candidate_write_rejects_wrong_status_code_payload(
    client,
    mock_db,
):
    with (
        patch("app.routers.backup.MAX_IMPORT_SIZE_BYTES", 3),
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.materialize_candidate_import_archive_too_large_detail",
            new_callable=AsyncMock,
            return_value={"status_code": 404, "detail": "Archive too large (max 500MB)"},
        ),
    ):
        resp = await client.post(
            "/api/v1/data/import",
            files={
                "file": (
                    "import.tar.gz",
                    b"abcd",
                    "application/gzip",
                ),
            },
        )

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust import archive-too-large response validation failed"


@pytest.mark.asyncio
async def test_trigger_import_failed(client, mock_db):
    job = AsyncJob()
    job.id = JOB_ID
    job.user_id = USER_ID
    job.job_type = "import"
    job.status = "running"

    def _refresh_side_effect(obj):
        obj.id = JOB_ID
        obj.user_id = USER_ID
        obj.job_type = "import"
        obj.status = "running"

    mock_db.refresh = AsyncMock(side_effect=_refresh_side_effect)
    result = MagicMock()
    result.scalar_one = MagicMock(return_value=job)
    mock_db.execute = AsyncMock(return_value=result)

    with patch(
        "app.routers.backup.import_user_data",
        new_callable=AsyncMock,
        return_value={"status": "error", "error": "Import failed because archive was malformed"},
    ):
        resp = await client.post(
            "/api/v1/data/import",
            files={
                "file": (
                    "import.tar.gz",
                    b"fake import archive",
                    "application/gzip",
                ),
            },
        )

    assert resp.status_code == 500
    assert resp.json()["detail"] == "Import failed because archive was malformed"


@pytest.mark.asyncio
async def test_get_job_status(client, mock_db):
    """GET /api/v1/data/jobs/{id} returns job status."""
    job = _make_job()
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=job)
    mock_db.execute = AsyncMock(return_value=result)

    with patch("app.services.backup_catalog.export_file_path") as mock_path:
        mock_file = MagicMock(spec=Path)
        mock_file.exists.return_value = True
        mock_path.return_value = mock_file
        resp = await client.get(f"/api/v1/data/jobs/{JOB_ID}")

    assert resp.status_code == 200
    data = resp.json()
    assert data["job_type"] == "export"
    assert data["status"] == "completed"
    assert data["result"] == {
        "filename": f"{JOB_ID}.tar.gz",
        "size_bytes": 1024,
        "download_ready": True,
    }


@pytest.mark.asyncio
async def test_get_job_status_sanitizes_export_error(client, mock_db):
    job = _make_job(
        status="failed",
        error_message="type object 'Message' has no attribute 'user_id'",
    )
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=job)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.get(f"/api/v1/data/jobs/{JOB_ID}")

    assert resp.status_code == 200
    data = resp.json()
    assert data["error_message"] == EXPORT_FAILURE_MESSAGE
    assert "Message" not in data["error_message"]


@pytest.mark.asyncio
async def test_get_job_status_completed_export_missing_file_marks_download_not_ready(client, mock_db):
    job = _make_job(result={"filename": f"{JOB_ID}.tar.gz", "size_bytes": 2048})
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=job)
    mock_db.execute = AsyncMock(return_value=result)

    with patch("app.services.backup_catalog.export_file_path") as mock_path:
        mock_file = MagicMock(spec=Path)
        mock_file.exists.return_value = False
        mock_path.return_value = mock_file
        resp = await client.get(f"/api/v1/data/jobs/{JOB_ID}")

    assert resp.status_code == 200
    data = resp.json()
    assert data["result"] == {
        "filename": f"{JOB_ID}.tar.gz",
        "size_bytes": 2048,
        "download_ready": False,
    }


@pytest.mark.asyncio
async def test_get_job_status_pending_restore_keeps_public_result_and_error_empty(client, mock_db):
    job = _make_job(job_type="restore", status="pending", result=None, error_message=None)
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=job)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.get(f"/api/v1/data/jobs/{JOB_ID}")

    assert resp.status_code == 200
    data = resp.json()
    assert data["result"] is None
    assert data["error_message"] is None


@pytest.mark.asyncio
async def test_get_job_status_preserves_restore_completed_result(client, mock_db):
    restore_result = {
        "status": "ok",
        "message": "Restore completed successfully",
        "queued_rebuild_jobs": [
            {
                "character_id": "00000000-0000-0000-0000-000000000010",
                "job_id": "00000000-0000-0000-0000-000000000011",
            }
        ],
        "warnings": [
            "Failed to queue vector rebuild for character 00000000-0000-0000-0000-000000000010: timeout"
        ],
    }
    job = _make_job(job_type="restore", result=restore_result)
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=job)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.get(f"/api/v1/data/jobs/{JOB_ID}")

    assert resp.status_code == 200
    data = resp.json()
    assert data["result"] == restore_result
    assert data["error_message"] is None


@pytest.mark.asyncio
async def test_get_job_status_failed_import_preserves_public_error_without_result(client, mock_db):
    job = _make_job(
        job_type="import",
        status="failed",
        result=None,
        error_message="Import failed because archive was malformed",
    )
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=job)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.get(f"/api/v1/data/jobs/{JOB_ID}")

    assert resp.status_code == 200
    data = resp.json()
    assert data["result"] is None
    assert data["error_message"] == "Import failed because archive was malformed"


@pytest.mark.asyncio
async def test_get_job_status_preserves_import_completed_result(client, mock_db):
    import_result = {
        "status": "ok",
        "message": "Import (replace) completed",
        "queued_rebuild_jobs": [
            {
                "character_id": "00000000-0000-0000-0000-000000000012",
                "job_id": "00000000-0000-0000-0000-000000000013",
            }
        ],
        "warnings": [
            "Failed to queue vector rebuild for character 00000000-0000-0000-0000-000000000012: timeout"
        ],
    }
    job = _make_job(job_type="import", result=import_result)
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=job)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.get(f"/api/v1/data/jobs/{JOB_ID}")

    assert resp.status_code == 200
    data = resp.json()
    assert data["result"] == import_result
    assert data["error_message"] is None


@pytest.mark.asyncio
async def test_get_job_status_candidate_write_shadow_compare_returns_python_truth_when_parity_matches(
    client,
    mock_db,
    backup_materialize_mocks,
):
    job = _make_job(result={"filename": f"{JOB_ID}.tar.gz", "size_bytes": 1024})
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=job)
    mock_db.execute = AsyncMock(return_value=result)

    rust_payload = {
        "id": str(JOB_ID),
        "job_type": "export",
        "status": "completed",
        "result": {
            "filename": f"{JOB_ID}.tar.gz",
            "size_bytes": 1024,
            "download_ready": True,
        },
        "error_message": None,
        "created_at": "2026-02-09T00:00:00Z",
        "updated_at": "2026-02-09T00:00:00Z",
    }

    with (
        patch("app.services.backup_catalog.export_file_path") as mock_path,
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.get_candidate_backup_job_status",
            new_callable=AsyncMock,
            return_value=rust_payload,
        ) as mock_rust_status,
    ):
        mock_file = MagicMock(spec=Path)
        mock_file.exists.return_value = True
        mock_path.return_value = mock_file

        resp = await client.get(f"/api/v1/data/jobs/{JOB_ID}")

    assert resp.status_code == 200
    assert resp.json() == rust_payload
    mock_rust_status.assert_awaited_once_with(user_id=USER_ID, job_id=JOB_ID)
    backup_materialize_mocks["backup_job_status"].assert_awaited_once_with(
        job={
            "id": str(JOB_ID),
            "job_type": "export",
            "status": "completed",
            "result": {"filename": f"{JOB_ID}.tar.gz", "size_bytes": 1024},
            "error_message": None,
            "created_at": "2026-02-09T00:00:00Z",
            "updated_at": "2026-02-09T00:00:00Z",
            "export_file_exists": True,
        }
    )


@pytest.mark.asyncio
async def test_get_job_status_skips_shadow_compare_when_candidate_write_disabled(
    client,
    mock_db,
):
    job = _make_job(result={"filename": f"{JOB_ID}.tar.gz", "size_bytes": 1024})
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=job)
    mock_db.execute = AsyncMock(return_value=result)

    with (
        patch("app.services.backup_catalog.export_file_path") as mock_path,
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=False),
        patch(
            "app.routers.backup.get_candidate_backup_job_status",
            new_callable=AsyncMock,
        ) as mock_rust_status,
    ):
        mock_file = MagicMock(spec=Path)
        mock_file.exists.return_value = True
        mock_path.return_value = mock_file
        resp = await client.get(f"/api/v1/data/jobs/{JOB_ID}")

    assert resp.status_code == 200
    assert resp.json() == {
        "id": str(JOB_ID),
        "job_type": "export",
        "status": "completed",
        "result": {
            "filename": f"{JOB_ID}.tar.gz",
            "size_bytes": 1024,
            "download_ready": True,
        },
        "error_message": None,
        "created_at": "2026-02-09T00:00:00Z",
        "updated_at": "2026-02-09T00:00:00Z",
    }
    mock_rust_status.assert_not_awaited()


@pytest.mark.asyncio
async def test_get_job_status_candidate_write_shadow_compare_surfaces_transport_error(
    client,
    mock_db,
):
    job = _make_job()
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=job)
    mock_db.execute = AsyncMock(return_value=result)

    with (
        patch("app.services.backup_catalog.export_file_path") as mock_path,
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch("app.routers.backup.logger.warning") as mock_warning,
        patch(
            "app.routers.backup.get_candidate_backup_job_status",
            new_callable=AsyncMock,
            side_effect=CandidateWriteClientError(
                "boom",
                status_code=404,
                body={"error": "Async Job not found"},
            ),
        ),
    ):
        mock_file = MagicMock(spec=Path)
        mock_file.exists.return_value = True
        mock_path.return_value = mock_file

        resp = await client.get(f"/api/v1/data/jobs/{JOB_ID}")

    assert resp.status_code == 502
    assert resp.json()["detail"] == {
        "message": "Rust backup job-status shadow read failed",
        "reason_code": "rust_shadow_transport_error",
    }
    mock_warning.assert_called_once_with(
        "Rust backup job-status shadow compare failed",
        extra={
            "shadow_event": {
                "event_name": "backup_job_status_shadow_compare_failed",
                "schema_version": 1,
                "user_id": str(USER_ID),
                "job_id": str(JOB_ID),
                "job_type": "export",
                "reason_code": "rust_shadow_transport_error",
                "public_detail": {
                    "message": "Rust backup job-status shadow read failed",
                    "reason_code": "rust_shadow_transport_error",
                },
                "internal_detail": {
                    "message": "Rust backup job-status shadow read failed",
                    "reason_code": "rust_shadow_transport_error",
                    "rust_status_code": 404,
                    "rust_error": "Async Job not found",
                },
            }
        },
    )


@pytest.mark.asyncio
async def test_get_job_status_candidate_write_shadow_compare_transport_event_keeps_public_detail_minimal(
    client,
    mock_db,
):
    job = _make_job()
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=job)
    mock_db.execute = AsyncMock(return_value=result)

    with (
        patch("app.services.backup_catalog.export_file_path") as mock_path,
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch("app.routers.backup.logger.warning") as mock_warning,
        patch(
            "app.routers.backup.get_candidate_backup_job_status",
            new_callable=AsyncMock,
            side_effect=CandidateWriteClientError(
                "boom",
                status_code=404,
                body={"error": "Async Job not found"},
            ),
        ),
    ):
        mock_file = MagicMock(spec=Path)
        mock_file.exists.return_value = True
        mock_path.return_value = mock_file

        resp = await client.get(f"/api/v1/data/jobs/{JOB_ID}")

    assert resp.status_code == 502
    public_detail = resp.json()["detail"]
    assert public_detail == {
        "message": "Rust backup job-status shadow read failed",
        "reason_code": "rust_shadow_transport_error",
    }
    shadow_event = mock_warning.call_args.kwargs["extra"]["shadow_event"]
    assert shadow_event["public_detail"] == public_detail
    assert shadow_event["internal_detail"] == {
        "message": "Rust backup job-status shadow read failed",
        "reason_code": "rust_shadow_transport_error",
        "rust_status_code": 404,
        "rust_error": "Async Job not found",
    }


@pytest.mark.asyncio
async def test_get_job_status_maps_materialize_control_plane_error(
    client,
    mock_db,
):
    job = _make_job(result={"filename": f"{JOB_ID}.tar.gz", "size_bytes": 1024})
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=job)
    mock_db.execute = AsyncMock(return_value=result)

    rust_payload = {
        "id": str(JOB_ID),
        "job_type": "export",
        "status": "completed",
        "result": {
            "filename": f"{JOB_ID}.tar.gz",
            "size_bytes": 1024,
            "download_ready": True,
        },
        "error_message": None,
        "created_at": "2026-02-09T00:00:00Z",
        "updated_at": "2026-02-09T00:00:00Z",
    }

    with (
        patch("app.services.backup_catalog.export_file_path") as mock_path,
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.get_candidate_backup_job_status",
            new_callable=AsyncMock,
            return_value=rust_payload,
        ),
        patch(
            "app.routers.backup.materialize_candidate_backup_job_status",
            new_callable=AsyncMock,
            side_effect=CandidateWriteClientError(
                "boom",
                status_code=502,
                body={"error": "Rust control-plane request failed"},
            ),
        ),
    ):
        mock_file = MagicMock(spec=Path)
        mock_file.exists.return_value = True
        mock_path.return_value = mock_file

        resp = await client.get(f"/api/v1/data/jobs/{JOB_ID}")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust control-plane request failed"


@pytest.mark.asyncio
async def test_get_job_status_rejects_bool_size_bytes_from_materialized_response(
    client,
    mock_db,
):
    job = _make_job(result={"filename": f"{JOB_ID}.tar.gz", "size_bytes": 1024})
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=job)
    mock_db.execute = AsyncMock(return_value=result)

    rust_payload = {
        "id": str(JOB_ID),
        "job_type": "export",
        "status": "completed",
        "result": {
            "filename": f"{JOB_ID}.tar.gz",
            "size_bytes": 1024,
            "download_ready": True,
        },
        "error_message": None,
        "created_at": "2026-02-09T00:00:00Z",
        "updated_at": "2026-02-09T00:00:00Z",
    }
    materialized_payload = {
        **rust_payload,
        "result": {
            "filename": f"{JOB_ID}.tar.gz",
            "size_bytes": True,
            "download_ready": True,
        },
    }

    with (
        patch("app.services.backup_catalog.export_file_path") as mock_path,
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.get_candidate_backup_job_status",
            new_callable=AsyncMock,
            return_value=rust_payload,
        ),
        patch(
            "app.routers.backup.materialize_candidate_backup_job_status",
            new_callable=AsyncMock,
            return_value=materialized_payload,
        ),
    ):
        mock_file = MagicMock(spec=Path)
        mock_file.exists.return_value = True
        mock_path.return_value = mock_file

        resp = await client.get(f"/api/v1/data/jobs/{JOB_ID}")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust backup job-status materialize response validation failed"


@pytest.mark.asyncio
async def test_get_job_status_rejects_identity_mismatch_from_materialized_response(
    client,
    mock_db,
):
    job = _make_job(result={"filename": f"{JOB_ID}.tar.gz", "size_bytes": 1024})
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=job)
    mock_db.execute = AsyncMock(return_value=result)

    rust_payload = {
        "id": str(JOB_ID),
        "job_type": "export",
        "status": "completed",
        "result": {
            "filename": f"{JOB_ID}.tar.gz",
            "size_bytes": 1024,
            "download_ready": True,
        },
        "error_message": None,
        "created_at": "2026-02-09T00:00:00Z",
        "updated_at": "2026-02-09T00:00:00Z",
    }
    materialized_payload = {
        **rust_payload,
        "id": "00000000-0000-0000-0000-000000000071",
    }

    with (
        patch("app.services.backup_catalog.export_file_path") as mock_path,
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.get_candidate_backup_job_status",
            new_callable=AsyncMock,
            return_value=rust_payload,
        ),
        patch(
            "app.routers.backup.materialize_candidate_backup_job_status",
            new_callable=AsyncMock,
            return_value=materialized_payload,
        ),
    ):
        mock_file = MagicMock(spec=Path)
        mock_file.exists.return_value = True
        mock_path.return_value = mock_file

        resp = await client.get(f"/api/v1/data/jobs/{JOB_ID}")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust backup job-status materialize response validation failed"


@pytest.mark.asyncio
async def test_get_job_status_candidate_write_shadow_compare_surfaces_validation_error(
    client,
    mock_db,
):
    job = _make_job()
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=job)
    mock_db.execute = AsyncMock(return_value=result)

    with (
        patch("app.services.backup_catalog.export_file_path") as mock_path,
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch("app.routers.backup.logger.warning") as mock_warning,
        patch(
            "app.routers.backup.get_candidate_backup_job_status",
            new_callable=AsyncMock,
            return_value={"job_type": "export"},
        ),
    ):
        mock_file = MagicMock(spec=Path)
        mock_file.exists.return_value = True
        mock_path.return_value = mock_file

        resp = await client.get(f"/api/v1/data/jobs/{JOB_ID}")

    assert resp.status_code == 502
    public_detail = resp.json()["detail"]
    assert public_detail == {
        "message": "Rust backup job-status shadow response validation failed",
        "reason_code": "rust_shadow_validation_error",
        "validation_error_count": 4,
        "validation_errors_truncated": False,
    }
    mock_warning.assert_called_once_with(
        "Rust backup job-status shadow compare failed",
        extra={
            "shadow_event": {
                "event_name": "backup_job_status_shadow_compare_failed",
                "schema_version": 1,
                "user_id": str(USER_ID),
                "job_id": str(JOB_ID),
                "job_type": "export",
                "reason_code": "rust_shadow_validation_error",
                "public_detail": public_detail,
                "internal_detail": {
                    "message": "Rust backup job-status shadow response validation failed",
                    "reason_code": "rust_shadow_validation_error",
                    "validation_error_count": 4,
                    "validation_errors_truncated": False,
                    "validation_errors": [
                        {
                            "path": "id",
                            "message": "Field required",
                            "type": "missing",
                        },
                        {
                            "path": "status",
                            "message": "Field required",
                            "type": "missing",
                        },
                        {
                            "path": "created_at",
                            "message": "Field required",
                            "type": "missing",
                        },
                        {
                            "path": "updated_at",
                            "message": "Field required",
                            "type": "missing",
                        },
                    ],
                },
            },
        },
    )


@pytest.mark.asyncio
async def test_get_job_status_candidate_write_shadow_compare_rejects_bool_result_size_bytes(
    client,
    mock_db,
):
    job = _make_job(result={"filename": f"{JOB_ID}.tar.gz", "size_bytes": 1024})
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=job)
    mock_db.execute = AsyncMock(return_value=result)

    rust_payload = {
        "id": str(JOB_ID),
        "job_type": "export",
        "status": "completed",
        "result": {
            "filename": f"{JOB_ID}.tar.gz",
            "size_bytes": True,
            "download_ready": True,
        },
        "error_message": None,
        "created_at": "2026-02-09T00:00:00Z",
        "updated_at": "2026-02-09T00:00:00Z",
    }

    with (
        patch("app.services.backup_catalog.export_file_path") as mock_path,
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch("app.routers.backup.logger.warning") as mock_warning,
        patch(
            "app.routers.backup.get_candidate_backup_job_status",
            new_callable=AsyncMock,
            return_value=rust_payload,
        ),
    ):
        mock_file = MagicMock(spec=Path)
        mock_file.exists.return_value = True
        mock_path.return_value = mock_file

        resp = await client.get(f"/api/v1/data/jobs/{JOB_ID}")

    assert resp.status_code == 502
    public_detail = resp.json()["detail"]
    assert public_detail == {
        "message": "Rust backup job-status shadow response validation failed",
        "reason_code": "rust_shadow_validation_error",
        "validation_error_count": 1,
        "validation_errors_truncated": False,
    }
    shadow_event = mock_warning.call_args.kwargs["extra"]["shadow_event"]
    assert shadow_event["internal_detail"]["validation_errors"] == [
        {
            "path": "$",
            "message": "Value error, export result size_bytes must be an integer",
            "type": "value_error",
        }
    ]


@pytest.mark.asyncio
async def test_get_job_status_candidate_write_shadow_compare_surfaces_mismatch(
    client,
    mock_db,
):
    job = _make_job(result={"filename": f"{JOB_ID}.tar.gz", "size_bytes": 1024})
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=job)
    mock_db.execute = AsyncMock(return_value=result)

    rust_payload = {
        "id": str(JOB_ID),
        "job_type": "export",
        "status": "completed",
        "result": {
            "filename": f"{JOB_ID}.tar.gz",
            "size_bytes": 1024,
            "download_ready": False,
        },
        "error_message": None,
        "created_at": "2026-02-09T00:00:00Z",
        "updated_at": "2026-02-09T00:00:00Z",
    }

    with (
        patch("app.services.backup_catalog.export_file_path") as mock_path,
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch("app.routers.backup.logger.warning") as mock_warning,
        patch(
            "app.routers.backup.get_candidate_backup_job_status",
            new_callable=AsyncMock,
            return_value=rust_payload,
        ),
    ):
        mock_file = MagicMock(spec=Path)
        mock_file.exists.return_value = True
        mock_path.return_value = mock_file

        resp = await client.get(f"/api/v1/data/jobs/{JOB_ID}")

    assert resp.status_code == 502
    assert resp.json()["detail"] == {
        "message": "Rust backup job-status shadow mismatch",
        "reason_code": "rust_shadow_mismatch",
        "mismatch_count": 1,
        "mismatched_fields_truncated": False,
    }
    mock_warning.assert_called_once_with(
        "Rust backup job-status shadow compare failed",
        extra={
            "shadow_event": {
                "event_name": "backup_job_status_shadow_compare_failed",
                "schema_version": 1,
                "user_id": str(USER_ID),
                "job_id": str(JOB_ID),
                "job_type": "export",
                "reason_code": "rust_shadow_mismatch",
                "public_detail": {
                    "message": "Rust backup job-status shadow mismatch",
                    "reason_code": "rust_shadow_mismatch",
                    "mismatch_count": 1,
                    "mismatched_fields_truncated": False,
                },
                "internal_detail": {
                    "message": "Rust backup job-status shadow mismatch",
                    "reason_code": "rust_shadow_mismatch",
                    "mismatch_count": 1,
                    "mismatched_fields_truncated": False,
                    "mismatched_fields": [
                        {
                            "path": "result.download_ready",
                            "python": True,
                            "rust": False,
                        }
                    ],
                },
            }
        },
    )


@pytest.mark.asyncio
async def test_get_job_status_candidate_write_shadow_compare_mismatch_event_keeps_public_detail_minimal(
    client,
    mock_db,
):
    job = _make_job(result={"filename": f"{JOB_ID}.tar.gz", "size_bytes": 1024})
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=job)
    mock_db.execute = AsyncMock(return_value=result)

    rust_payload = {
        "id": str(JOB_ID),
        "job_type": "export",
        "status": "completed",
        "result": {
            "filename": f"{JOB_ID}.tar.gz",
            "size_bytes": 1024,
            "download_ready": False,
        },
        "error_message": None,
        "created_at": "2026-02-09T00:00:00Z",
        "updated_at": "2026-02-09T00:00:00Z",
    }

    with (
        patch("app.services.backup_catalog.export_file_path") as mock_path,
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch("app.routers.backup.logger.warning") as mock_warning,
        patch(
            "app.routers.backup.get_candidate_backup_job_status",
            new_callable=AsyncMock,
            return_value=rust_payload,
        ),
    ):
        mock_file = MagicMock(spec=Path)
        mock_file.exists.return_value = True
        mock_path.return_value = mock_file

        resp = await client.get(f"/api/v1/data/jobs/{JOB_ID}")

    assert resp.status_code == 502
    public_detail = resp.json()["detail"]
    assert public_detail == {
        "message": "Rust backup job-status shadow mismatch",
        "reason_code": "rust_shadow_mismatch",
        "mismatch_count": 1,
        "mismatched_fields_truncated": False,
    }
    shadow_event = mock_warning.call_args.kwargs["extra"]["shadow_event"]
    assert shadow_event["public_detail"] == public_detail
    assert shadow_event["internal_detail"] == {
        "message": "Rust backup job-status shadow mismatch",
        "reason_code": "rust_shadow_mismatch",
        "mismatch_count": 1,
        "mismatched_fields_truncated": False,
        "mismatched_fields": [
            {
                "path": "result.download_ready",
                "python": True,
                "rust": False,
            }
        ],
    }


@pytest.mark.asyncio
async def test_get_job_status_candidate_write_shadow_compare_validation_event_keeps_public_detail_minimal(
    client,
    mock_db,
):
    job = _make_job()
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=job)
    mock_db.execute = AsyncMock(return_value=result)

    with (
        patch("app.services.backup_catalog.export_file_path") as mock_path,
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch("app.routers.backup.logger.warning") as mock_warning,
        patch(
            "app.routers.backup.get_candidate_backup_job_status",
            new_callable=AsyncMock,
            return_value={"job_type": "export"},
        ),
    ):
        mock_file = MagicMock(spec=Path)
        mock_file.exists.return_value = True
        mock_path.return_value = mock_file

        resp = await client.get(f"/api/v1/data/jobs/{JOB_ID}")

    assert resp.status_code == 502
    public_detail = resp.json()["detail"]
    assert public_detail == {
        "message": "Rust backup job-status shadow response validation failed",
        "reason_code": "rust_shadow_validation_error",
        "validation_error_count": 4,
        "validation_errors_truncated": False,
    }
    shadow_event = mock_warning.call_args.kwargs["extra"]["shadow_event"]
    assert shadow_event["public_detail"] == public_detail
    assert shadow_event["internal_detail"]["message"] == public_detail["message"]
    assert shadow_event["internal_detail"]["reason_code"] == public_detail["reason_code"]
    assert shadow_event["internal_detail"]["validation_error_count"] == 4
    assert shadow_event["internal_detail"]["validation_errors_truncated"] is False
    assert len(shadow_event["internal_detail"]["validation_errors"]) == 4


@pytest.mark.asyncio
async def test_get_job_status_candidate_write_skips_shadow_compare_for_non_backup_job_types(
    client,
    mock_db,
):
    job = _make_job(
        job_type="memory_rebuild",
        status="running",
        result={"stage": "vectorizing"},
    )
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=job)
    mock_db.execute = AsyncMock(return_value=result)

    with (
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.get_candidate_backup_job_status",
            new_callable=AsyncMock,
        ) as mock_rust_status,
    ):
        resp = await client.get(f"/api/v1/data/jobs/{JOB_ID}")

    assert resp.status_code == 200
    assert resp.json()["job_type"] == "memory_rebuild"
    assert resp.json()["result"] == {"stage": "vectorizing"}
    mock_rust_status.assert_not_awaited()


@pytest.mark.asyncio
async def test_get_job_status_candidate_write_shadow_compare_caps_and_truncates_mismatch_evidence(
    client,
    mock_db,
):
    python_result = {f"k{i}": ("P" * 220 if i == 0 else f"python-{i}") for i in range(10)}
    rust_result = {f"k{i}": ("R" * 220 if i == 0 else f"rust-{i}") for i in range(10)}
    job = _make_job(job_type="restore", result=python_result)
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=job)
    mock_db.execute = AsyncMock(return_value=result)

    rust_payload = {
        "id": str(JOB_ID),
        "job_type": "restore",
        "status": "completed",
        "result": rust_result,
        "error_message": None,
        "created_at": "2026-02-09T00:00:00Z",
        "updated_at": "2026-02-09T00:00:00Z",
    }

    with (
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.backup.get_candidate_backup_job_status",
            new_callable=AsyncMock,
            return_value=rust_payload,
        ),
    ):
        resp = await client.get(f"/api/v1/data/jobs/{JOB_ID}")

    assert resp.status_code == 502
    detail = resp.json()["detail"]
    assert detail["reason_code"] == "rust_shadow_mismatch"
    assert detail["mismatch_count"] == 10
    assert detail["mismatched_fields_truncated"] is True
    assert "mismatched_fields" not in detail


@pytest.mark.asyncio
async def test_get_job_status_candidate_write_shadow_compare_caps_validation_evidence(
    client,
    mock_db,
):
    job = _make_job()
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=job)
    mock_db.execute = AsyncMock(return_value=result)

    with (
        patch("app.services.backup_catalog.export_file_path") as mock_path,
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch("app.routers.backup._MAX_SHADOW_VALIDATION_ERRORS", 2),
        patch(
            "app.routers.backup.get_candidate_backup_job_status",
            new_callable=AsyncMock,
            return_value={"job_type": "export"},
        ),
    ):
        mock_file = MagicMock(spec=Path)
        mock_file.exists.return_value = True
        mock_path.return_value = mock_file

        resp = await client.get(f"/api/v1/data/jobs/{JOB_ID}")

    assert resp.status_code == 502
    detail = resp.json()["detail"]
    assert detail["reason_code"] == "rust_shadow_validation_error"
    assert detail["validation_error_count"] == 4
    assert detail["validation_errors_truncated"] is True
    assert "validation_errors" not in detail


@pytest.mark.asyncio
async def test_download_export_uses_safe_path(client, mock_db):
    job = _make_job(
        result={"filename": f"{JOB_ID}.tar.gz", "size_bytes": 1024},
    )
    export_path = Path("/tmp") / f"{JOB_ID}.tar.gz"
    export_path.write_bytes(b"test")
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=job)
    mock_db.execute = AsyncMock(return_value=result)
    try:
        with patch("app.routers.backup.export_file_path",
            return_value=export_path,
        ) as mock_path:
            resp = await client.get(f"/api/v1/data/export/{JOB_ID}/download")

        assert resp.status_code == 200
        mock_path.assert_called_once()
        assert resp.content == b"test"
    finally:
        export_path.unlink(missing_ok=True)


@pytest.mark.asyncio
async def test_download_export_reads_rust_compatible_archive_from_normal_export_root(
    client, mock_db
):
    rust_job_id = uuid.UUID("00000000-0000-0000-0000-000000000071")
    export_path = (
        Path(get_settings().STORAGE_PATH)
        / "exports"
        / str(USER_ID)
        / f"{rust_job_id}.tar.gz"
    )
    export_path.parent.mkdir(parents=True, exist_ok=True)
    export_path.write_bytes(b"rust-compatible export archive")

    job = _make_job(
        id=rust_job_id,
        result={"filename": f"{rust_job_id}.tar.gz", "size_bytes": export_path.stat().st_size},
    )
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=job)
    mock_db.execute = AsyncMock(return_value=result)

    try:
        resp = await client.get(f"/api/v1/data/export/{rust_job_id}/download")
    finally:
        shutil.rmtree(export_path.parent, ignore_errors=True)

    assert resp.status_code == 200
    assert resp.content == b"rust-compatible export archive"


@pytest.mark.asyncio
async def test_download_export_missing_file_returns_404(client, mock_db):
    job = _make_job(
        result={"filename": f"{JOB_ID}.tar.gz", "size_bytes": 1024},
    )
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=job)
    mock_db.execute = AsyncMock(return_value=result)
    with patch("app.routers.backup.export_file_path") as mock_path:
        mock_file = MagicMock(spec=Path)
        mock_file.exists.return_value = False
        mock_path.return_value = mock_file

        resp = await client.get(f"/api/v1/data/export/{JOB_ID}/download")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Export file not found on disk"


@pytest.mark.asyncio
async def test_download_export_not_ready_returns_parameterized_400(client, mock_db):
    job = _make_job(status="pending")
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=job)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.get(f"/api/v1/data/export/{JOB_ID}/download")

    assert resp.status_code == EXPORT_DOWNLOAD_NOT_READY_FIXTURE["not_ready"]["status_code"]
    assert resp.json()["detail"] == EXPORT_DOWNLOAD_NOT_READY_FIXTURE["not_ready"][
        "detail_template"
    ].format(status="pending")


@pytest.mark.asyncio
async def test_download_export_missing_job_returns_async_job_not_found(client, mock_db):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)
    resp = await client.get(f"/api/v1/data/export/{uuid.uuid4()}/download")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Async Job not found"


@pytest.mark.asyncio
async def test_download_export_non_export_job_returns_async_job_not_found(client, mock_db):
    job = _make_job(job_type="restore", result={"status": "ok"})
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=job)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.get(f"/api/v1/data/export/{JOB_ID}/download")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Async Job not found"


@pytest.mark.asyncio
async def test_download_export_candidate_write_shadow_compare_surfaces_job_status_transport_error(
    client,
    mock_db,
):
    job = _make_job(result={"filename": f"{JOB_ID}.tar.gz", "size_bytes": 1024})
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=job)
    mock_db.execute = AsyncMock(return_value=result)

    with (
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch("app.routers.backup.logger.warning") as mock_warning,
        patch(
            "app.routers.backup.get_candidate_backup_job_status",
            new_callable=AsyncMock,
            side_effect=CandidateWriteClientError(
                "boom",
                status_code=502,
                body={"error": "Rust control-plane request failed"},
            ),
        ),
    ):
        resp = await client.get(f"/api/v1/data/export/{JOB_ID}/download")

    assert resp.status_code == 502
    public_detail = resp.json()["detail"]
    assert public_detail == {
        "message": "Rust backup job-status shadow read failed",
        "reason_code": "rust_shadow_transport_error",
    }
    mock_warning.assert_called_once_with(
        "Rust backup job-status shadow compare failed",
        extra={
            "shadow_event": {
                "event_name": "backup_job_status_shadow_compare_failed",
                "schema_version": 1,
                "user_id": str(USER_ID),
                "job_id": str(JOB_ID),
                "job_type": "export",
                "reason_code": "rust_shadow_transport_error",
                "public_detail": public_detail,
                "internal_detail": {
                    "message": "Rust backup job-status shadow read failed",
                    "reason_code": "rust_shadow_transport_error",
                    "rust_status_code": 502,
                    "rust_error": "Rust control-plane request failed",
                },
            }
        },
    )


@pytest.mark.asyncio
async def test_download_export_candidate_write_shadow_compare_surfaces_job_status_mismatch(
    client,
    mock_db,
):
    job = _make_job(result={"filename": f"{JOB_ID}.tar.gz", "size_bytes": 1024})
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=job)
    mock_db.execute = AsyncMock(return_value=result)

    rust_payload = {
        "id": str(JOB_ID),
        "job_type": "export",
        "status": "completed",
        "result": {
            "filename": f"{JOB_ID}.tar.gz",
            "size_bytes": 1024,
            "download_ready": False,
        },
        "error_message": None,
        "created_at": "2026-02-09T00:00:00Z",
        "updated_at": "2026-02-09T00:00:00Z",
    }

    with (
        patch("app.routers.backup.export_file_path") as mock_path,
        patch("app.services.backup_catalog.export_file_path") as mock_catalog_path,
        patch("app.routers.backup.rust_candidate_write_enabled", return_value=True),
        patch("app.routers.backup.logger.warning") as mock_warning,
        patch(
            "app.routers.backup.get_candidate_backup_job_status",
            new_callable=AsyncMock,
            return_value=rust_payload,
        ),
    ):
        mock_file = MagicMock(spec=Path)
        mock_file.exists.return_value = True
        mock_path.return_value = mock_file
        mock_catalog_path.return_value = mock_file
        resp = await client.get(f"/api/v1/data/export/{JOB_ID}/download")

    assert resp.status_code == 502
    public_detail = resp.json()["detail"]
    assert public_detail == {
        "message": "Rust backup job-status shadow mismatch",
        "reason_code": "rust_shadow_mismatch",
        "mismatch_count": 1,
        "mismatched_fields_truncated": False,
    }
    shadow_event = mock_warning.call_args.kwargs["extra"]["shadow_event"]
    assert shadow_event["event_name"] == "backup_job_status_shadow_compare_failed"
    assert shadow_event["public_detail"] == public_detail
    assert shadow_event["internal_detail"] == {
        "message": "Rust backup job-status shadow mismatch",
        "reason_code": "rust_shadow_mismatch",
        "mismatch_count": 1,
        "mismatched_fields_truncated": False,
        "mismatched_fields": [
            {
                "path": "result.download_ready",
                "python": True,
                "rust": False,
            }
        ],
    }


@pytest.mark.asyncio
async def test_get_job_status_not_found(client, mock_db, backup_materialize_mocks):
    """GET /api/v1/data/jobs/{id} returns 404 if job not found."""
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.get(f"/api/v1/data/jobs/{uuid.uuid4()}")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Async Job not found"
    backup_materialize_mocks["backup_job_status_not_found"].assert_not_awaited()


@pytest.mark.asyncio
async def test_get_job_status_candidate_write_materializes_not_found_detail(
    client,
    mock_db,
    backup_materialize_mocks,
):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    missing_job_id = uuid.uuid4()
    with patch("app.routers.backup.rust_candidate_write_enabled", return_value=True):
        resp = await client.get(f"/api/v1/data/jobs/{missing_job_id}")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Async Job not found"
    backup_materialize_mocks["backup_job_status_not_found"].assert_awaited_once_with()
    backup_materialize_mocks["backup_job_status"].assert_not_awaited()


@pytest.mark.asyncio
async def test_get_job_status_candidate_write_rejects_non_error_status_code_payload(
    client,
    mock_db,
):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    with patch("app.routers.backup.rust_candidate_write_enabled", return_value=True), patch(
        "app.routers.backup.materialize_candidate_backup_job_status_not_found_detail",
        new_callable=AsyncMock,
        return_value={"status_code": 302, "detail": "Async Job not found"},
    ):
        resp = await client.get(f"/api/v1/data/jobs/{uuid.uuid4()}")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust backup job-status not-found response validation failed"


@pytest.mark.asyncio
async def test_get_job_status_candidate_write_rejects_wrong_detail_payload(
    client,
    mock_db,
):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    with patch("app.routers.backup.rust_candidate_write_enabled", return_value=True), patch(
        "app.routers.backup.materialize_candidate_backup_job_status_not_found_detail",
        new_callable=AsyncMock,
        return_value={"status_code": 404, "detail": "Async job missing from store"},
    ):
        resp = await client.get(f"/api/v1/data/jobs/{uuid.uuid4()}")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust backup job-status not-found response validation failed"


@pytest.mark.asyncio
async def test_get_job_status_candidate_write_rejects_unexpected_extra_key_payload(
    client,
    mock_db,
):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    with patch("app.routers.backup.rust_candidate_write_enabled", return_value=True), patch(
        "app.routers.backup.materialize_candidate_backup_job_status_not_found_detail",
        new_callable=AsyncMock,
        return_value={
            "status_code": 404,
            "detail": "Async Job not found",
            "extra": "unexpected",
        },
    ):
        resp = await client.get(f"/api/v1/data/jobs/{uuid.uuid4()}")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust backup job-status not-found response validation failed"


@pytest.mark.asyncio
async def test_get_job_status_not_found_maps_materialize_control_plane_error(
    client,
    mock_db,
):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    with patch("app.routers.backup.rust_candidate_write_enabled", return_value=True), patch(
        "app.routers.backup.materialize_candidate_backup_job_status_not_found_detail",
        new_callable=AsyncMock,
        side_effect=CandidateWriteClientError(
            "boom",
            status_code=502,
            body={"error": "Rust control-plane request failed"},
        ),
    ):
        resp = await client.get(f"/api/v1/data/jobs/{uuid.uuid4()}")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust control-plane request failed"

# G047 keeps historical public-read/download/status GET behavior tests present as
# compatibility/reference coverage, but shipped app.main no longer mounts any
# public /api/v1/data ingress.
_RETIRED_PYTHON_PUBLIC_READ_GET_PREFIXES = (
    "test_list_backups",
    "test_get_backup_list",
    "test_get_export_history",
    "test_get_job_status",
    "test_download_export",
)

for _name, _obj in list(globals().items()):
    if _name.startswith(_RETIRED_PYTHON_PUBLIC_READ_GET_PREFIXES):
        globals()[_name] = pytest.mark.skip(
            reason="G047 retired Python FastAPI public /api/v1/data ingress; Rust owns these public routes."
        )(_obj)
