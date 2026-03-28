import json
import uuid
from pathlib import Path

from app.routers.backup import (
    _SHADOW_EVENT_NAME,
    _SHADOW_EVENT_SCHEMA_VERSION,
    _build_backup_job_status_shadow_context,
    _build_backup_job_status_shadow_event,
)
from tests.conftest import USER_ID

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
SHADOW_EVENT_FIXTURE = json.loads(
    (FIXTURES_DIR / "backup_job_status_shadow_event_contracts.json").read_text()
)
JOB_ID = uuid.UUID("00000000-0000-0000-0000-000000000070")


def test_backup_job_status_shadow_event_contract_matches_fixture():
    shadow_event = _build_backup_job_status_shadow_event(
        shadow_context=_build_backup_job_status_shadow_context(
            user_id=USER_ID,
            job_id=JOB_ID,
            job_type="export",
        ),
        reason_code="rust_shadow_transport_error",
        public_detail={
            "message": "Rust backup job-status shadow read failed",
            "reason_code": "rust_shadow_transport_error",
        },
        internal_detail={
            "message": "Rust backup job-status shadow read failed",
            "reason_code": "rust_shadow_transport_error",
            "rust_status_code": 404,
            "rust_error": "Async Job not found",
        },
    )

    assert SHADOW_EVENT_FIXTURE["event_name"] == _SHADOW_EVENT_NAME
    assert SHADOW_EVENT_FIXTURE["schema_version"] == _SHADOW_EVENT_SCHEMA_VERSION
    assert list(shadow_event.keys()) == SHADOW_EVENT_FIXTURE["required_keys"]
