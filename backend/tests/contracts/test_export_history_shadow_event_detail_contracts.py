import json
from pathlib import Path

from pydantic import ValidationError

from app.routers.backup import (
    _backup_job_status_shadow_error_detail,
    _build_shadow_mismatch_evidence,
    _build_shadow_validation_error_evidence,
)
from app.schemas.backup import ExportHistoryResponse

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
DETAIL_FIXTURE = json.loads(
    (FIXTURES_DIR / "export_history_shadow_event_detail_contracts.json").read_text()
)


def _build_validation_error() -> ValidationError:
    try:
        ExportHistoryResponse.model_validate({"exports": [{"job_id": "00000000-0000-0000-0000-000000000070"}]})
    except ValidationError as exc:
        return exc
    raise AssertionError("Expected ExportHistoryResponse validation to fail")


def test_export_history_shadow_transport_detail_contract_matches_fixture():
    detail = _backup_job_status_shadow_error_detail(
        reason_code="rust_shadow_transport_error",
        message="Rust export history shadow read failed",
        rust_status_code=502,
        rust_error="Rust control-plane request failed",
    )

    assert list(detail.keys()) == DETAIL_FIXTURE["transport"]["required_keys"]


def test_export_history_shadow_validation_detail_contract_matches_fixture():
    detail = _backup_job_status_shadow_error_detail(
        reason_code="rust_shadow_validation_error",
        message="Rust export history shadow response validation failed",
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


def test_export_history_shadow_mismatch_detail_contract_matches_fixture():
    detail = _backup_job_status_shadow_error_detail(
        reason_code="rust_shadow_mismatch",
        message="Rust export history shadow mismatch",
        **_build_shadow_mismatch_evidence(
            {
                "exports": [
                    {
                        "job_id": "00000000-0000-0000-0000-000000000070",
                        "download_ready": True,
                    }
                ]
            },
            {
                "exports": [
                    {
                        "job_id": "00000000-0000-0000-0000-000000000070",
                        "download_ready": False,
                    }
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
