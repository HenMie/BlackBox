import uuid

from app.routers.backup import (
    _EXPORT_HISTORY_SHADOW_EVENT_NAME,
    _EXPORT_HISTORY_SHADOW_EVENT_SCHEMA_VERSION,
    _backup_job_status_shadow_error_detail,
    _build_export_history_shadow_context,
    _build_export_history_shadow_event,
)
from tests.conftest import USER_ID


JOB_ID = uuid.UUID("00000000-0000-0000-0000-000000000070")


def test_build_export_history_shadow_context_contract():
    context = _build_export_history_shadow_context(user_id=USER_ID)

    assert context == {
        "user_id": str(USER_ID),
    }


def test_build_export_history_shadow_event_contract_freezes_field_set():
    shadow_context = _build_export_history_shadow_context(user_id=USER_ID)
    public_detail = _backup_job_status_shadow_error_detail(
        reason_code="rust_shadow_mismatch",
        message="Rust export history shadow mismatch",
        mismatch_count=2,
        mismatched_fields_truncated=False,
    )
    internal_detail = _backup_job_status_shadow_error_detail(
        reason_code="rust_shadow_mismatch",
        message="Rust export history shadow mismatch",
        mismatch_count=2,
        mismatched_fields_truncated=False,
        mismatched_fields=[
            {
                "path": "exports[0].download_ready",
                "python": True,
                "rust": False,
            }
        ],
    )

    event = _build_export_history_shadow_event(
        shadow_context=shadow_context,
        reason_code="rust_shadow_mismatch",
        public_detail=public_detail,
        internal_detail=internal_detail,
    )

    assert set(event.keys()) == {
        "event_name",
        "schema_version",
        "user_id",
        "reason_code",
        "public_detail",
        "internal_detail",
    }
    assert event["event_name"] == _EXPORT_HISTORY_SHADOW_EVENT_NAME
    assert event["schema_version"] == _EXPORT_HISTORY_SHADOW_EVENT_SCHEMA_VERSION
    assert event["user_id"] == str(USER_ID)
    assert event["reason_code"] == "rust_shadow_mismatch"
    assert event["public_detail"] == public_detail
    assert event["internal_detail"] == internal_detail


def test_build_export_history_shadow_error_detail_preserves_reason_code_contract():
    detail = _backup_job_status_shadow_error_detail(
        reason_code="rust_shadow_validation_error",
        message="Rust export history shadow response validation failed",
        validation_error_count=4,
        validation_errors_truncated=False,
    )

    assert detail == {
        "message": "Rust export history shadow response validation failed",
        "reason_code": "rust_shadow_validation_error",
        "validation_error_count": 4,
        "validation_errors_truncated": False,
    }
