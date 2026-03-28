import json
from pathlib import Path

from pydantic import ValidationError

from app.routers.backup import (
    _backup_job_status_shadow_error_detail,
    _build_shadow_mismatch_evidence,
    _build_shadow_validation_error_evidence,
)
from app.schemas.backup import JobStatusResponse

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
DETAIL_FIXTURE = json.loads(
    (FIXTURES_DIR / "backup_job_status_shadow_event_detail_contracts.json").read_text()
)


def _build_validation_error() -> ValidationError:
    try:
        JobStatusResponse.model_validate({"job_type": "export"})
    except ValidationError as exc:
        return exc
    raise AssertionError("Expected JobStatusResponse validation to fail")


def test_backup_job_status_shadow_transport_detail_contract_matches_fixture():
    detail = _backup_job_status_shadow_error_detail(
        reason_code="rust_shadow_transport_error",
        message="Rust backup job-status shadow read failed",
        rust_status_code=404,
        rust_error="Async Job not found",
    )

    assert list(detail.keys()) == DETAIL_FIXTURE["transport"]["required_keys"]


def test_backup_job_status_shadow_validation_detail_contract_matches_fixture():
    detail = _backup_job_status_shadow_error_detail(
        reason_code="rust_shadow_validation_error",
        message="Rust backup job-status shadow response validation failed",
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


def test_backup_job_status_shadow_mismatch_detail_contract_matches_fixture():
    detail = _backup_job_status_shadow_error_detail(
        reason_code="rust_shadow_mismatch",
        message="Rust backup job-status shadow mismatch",
        **_build_shadow_mismatch_evidence(
            {
                "id": "job-1",
                "result": {"download_ready": True},
            },
            {
                "id": "job-1",
                "result": {"download_ready": False},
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
