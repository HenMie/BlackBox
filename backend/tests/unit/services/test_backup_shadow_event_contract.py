import uuid

from app.routers.backup import (
    _SHADOW_EVENT_NAME,
    _SHADOW_EVENT_SCHEMA_VERSION,
    _backup_job_status_shadow_error_detail,
    _build_backup_job_status_shadow_context,
    _build_backup_job_status_shadow_event,
)
from tests.conftest import USER_ID


JOB_ID = uuid.UUID("00000000-0000-0000-0000-000000000070")


def test_build_backup_job_status_shadow_context_contract():
    context = _build_backup_job_status_shadow_context(
        user_id=USER_ID,
        job_id=JOB_ID,
        job_type="export",
    )

    assert context == {
        "user_id": str(USER_ID),
        "job_id": str(JOB_ID),
        "job_type": "export",
    }


def test_build_backup_job_status_shadow_event_contract_freezes_field_set():
    shadow_context = _build_backup_job_status_shadow_context(
        user_id=USER_ID,
        job_id=JOB_ID,
        job_type="restore",
    )
    public_detail = _backup_job_status_shadow_error_detail(
        reason_code="rust_shadow_mismatch",
        message="Rust backup job-status shadow mismatch",
        mismatch_count=2,
        mismatched_fields_truncated=False,
    )
    internal_detail = _backup_job_status_shadow_error_detail(
        reason_code="rust_shadow_mismatch",
        message="Rust backup job-status shadow mismatch",
        mismatch_count=2,
        mismatched_fields_truncated=False,
        mismatched_fields=[
            {
                "path": "result.download_ready",
                "python": True,
                "rust": False,
            }
        ],
    )

    event = _build_backup_job_status_shadow_event(
        shadow_context=shadow_context,
        reason_code="rust_shadow_mismatch",
        public_detail=public_detail,
        internal_detail=internal_detail,
    )

    assert set(event.keys()) == {
        "event_name",
        "schema_version",
        "user_id",
        "job_id",
        "job_type",
        "reason_code",
        "public_detail",
        "internal_detail",
    }
    assert event["event_name"] == _SHADOW_EVENT_NAME
    assert event["schema_version"] == _SHADOW_EVENT_SCHEMA_VERSION
    assert event["user_id"] == str(USER_ID)
    assert event["job_id"] == str(JOB_ID)
    assert event["job_type"] == "restore"
    assert event["reason_code"] == "rust_shadow_mismatch"
    assert event["public_detail"] == public_detail
    assert event["internal_detail"] == internal_detail


def test_build_backup_job_status_shadow_error_detail_preserves_reason_code_contract():
    detail = _backup_job_status_shadow_error_detail(
        reason_code="rust_shadow_validation_error",
        message="Rust backup job-status shadow response validation failed",
        validation_error_count=4,
        validation_errors_truncated=False,
    )

    assert detail == {
        "message": "Rust backup job-status shadow response validation failed",
        "reason_code": "rust_shadow_validation_error",
        "validation_error_count": 4,
        "validation_errors_truncated": False,
    }
