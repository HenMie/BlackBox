import json
from pathlib import Path
from unittest.mock import patch

from pydantic import ValidationError

from app.routers.backup import (
    _MISSING,
    _build_shadow_mismatch_evidence,
    _build_shadow_validation_error_evidence,
    _normalize_shadow_compare_value,
    _truncate_shadow_compare_text,
)
from app.schemas.backup import ExportHistoryResponse

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
TRUNCATION_FIXTURE = json.loads(
    (FIXTURES_DIR / "export_history_shadow_truncation_contracts.json").read_text()
)


def _build_validation_error() -> ValidationError:
    try:
        ExportHistoryResponse.model_validate(
            {"exports": [{"job_id": "00000000-0000-0000-0000-000000000070"}]}
        )
    except ValidationError as exc:
        return exc
    raise AssertionError("Expected ExportHistoryResponse validation to fail")


def test_export_history_truncate_shadow_compare_text_contract_matches_fixture():
    shape = TRUNCATION_FIXTURE["truncate_text"]

    assert (
        _truncate_shadow_compare_text(shape["input"], max_chars=shape["max_chars"])
        == shape["expected"]
    )


def test_export_history_normalize_shadow_compare_missing_contract_matches_fixture():
    assert (
        _normalize_shadow_compare_value(_MISSING)
        == TRUNCATION_FIXTURE["normalize_missing"]["expected"]
    )


def test_export_history_shadow_validation_evidence_cap_contract_matches_fixture():
    shape = TRUNCATION_FIXTURE["validation_cap"]
    with patch("app.routers.backup._MAX_SHADOW_VALIDATION_ERRORS", shape["max_items"]):
        evidence = _build_shadow_validation_error_evidence(_build_validation_error())

    assert evidence["validation_error_count"] == shape["expected_count"]
    assert evidence["validation_errors_truncated"] is shape["expected_truncated"]
    assert len(evidence["validation_errors"]) == shape["expected_reported_len"]


def test_export_history_shadow_mismatch_evidence_cap_contract_matches_fixture():
    shape = TRUNCATION_FIXTURE["mismatch_cap"]
    with patch("app.routers.backup._MAX_SHADOW_MISMATCH_FIELDS", shape["max_items"]):
        evidence = _build_shadow_mismatch_evidence(
            {
                "exports": [
                    {"job_id": "job-1", "download_ready": True},
                    {"job_id": "job-2", "download_ready": True},
                    {"job_id": "job-3", "download_ready": True}
                ]
            },
            {"exports": []},
        )

    assert evidence["mismatch_count"] == shape["expected_count"]
    assert evidence["mismatched_fields_truncated"] is shape["expected_truncated"]
    assert len(evidence["mismatched_fields"]) == shape["expected_reported_len"]
