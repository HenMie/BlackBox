import json
from pathlib import Path

from pydantic import ValidationError

from app.routers.backup import (
    _backup_job_status_shadow_error_detail,
    _build_shadow_mismatch_evidence,
    _build_shadow_validation_error_evidence,
)
from app.schemas.backup import BackupListResponse

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
DETAIL_FIXTURE = json.loads(
    (FIXTURES_DIR / "backup_list_shadow_event_detail_contracts.json").read_text()
)


def _build_validation_error() -> ValidationError:
    try:
        BackupListResponse.model_validate({"backups": [{"filename": "2026-02-09.tar.gz"}]})
    except ValidationError as exc:
        return exc
    raise AssertionError("Expected BackupListResponse validation to fail")


def test_backup_list_shadow_transport_detail_contract_matches_fixture():
    detail = _backup_job_status_shadow_error_detail(
        reason_code="rust_shadow_transport_error",
        message="Rust backup list shadow read failed",
        rust_status_code=502,
        rust_error="Rust control-plane request failed",
    )

    assert list(detail.keys()) == DETAIL_FIXTURE["transport"]["required_keys"]


def test_backup_list_shadow_validation_detail_contract_matches_fixture():
    detail = _backup_job_status_shadow_error_detail(
        reason_code="rust_shadow_validation_error",
        message="Rust backup list shadow response validation failed",
        **_build_shadow_validation_error_evidence(_build_validation_error()),
    )

    assert list(detail.keys()) == DETAIL_FIXTURE["validation"]["required_keys"]
    assert detail["validation_errors"]
    assert (
        list(detail["validation_errors"][0].keys())
        == DETAIL_FIXTURE["validation"]["item_required_keys"]
    )
    assert (
        detail["validation_errors"][0]
        == DETAIL_FIXTURE["validation"]["expected_first_item"]
    )


def test_backup_list_shadow_mismatch_detail_contract_matches_fixture():
    detail = _backup_job_status_shadow_error_detail(
        reason_code="rust_shadow_mismatch",
        message="Rust backup list shadow mismatch",
        **_build_shadow_mismatch_evidence(
            {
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
                        "size_human": "512 B",
                    },
                ]
            },
            {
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
            },
        ),
    )

    assert list(detail.keys()) == DETAIL_FIXTURE["mismatch"]["required_keys"]
    assert detail["mismatched_fields"]
    assert (
        list(detail["mismatched_fields"][0].keys())
        == DETAIL_FIXTURE["mismatch"]["item_required_keys"]
    )
    assert (
        detail["mismatched_fields"][0]
        == DETAIL_FIXTURE["mismatch"]["expected_first_item"]
    )
