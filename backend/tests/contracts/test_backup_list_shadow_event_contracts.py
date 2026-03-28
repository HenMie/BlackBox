import json
from pathlib import Path

from app.routers.backup import (
    _BACKUP_LIST_SHADOW_EVENT_NAME,
    _BACKUP_LIST_SHADOW_EVENT_SCHEMA_VERSION,
    _build_backup_list_shadow_context,
    _build_backup_list_shadow_event,
)
from tests.conftest import USER_ID

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
SHADOW_EVENT_FIXTURE = json.loads(
    (FIXTURES_DIR / "backup_list_shadow_event_contracts.json").read_text()
)


def test_backup_list_shadow_event_contract_matches_fixture():
    shadow_event = _build_backup_list_shadow_event(
        shadow_context=_build_backup_list_shadow_context(
            user_id=USER_ID,
        ),
        reason_code="rust_shadow_transport_error",
        public_detail={
            "message": "Rust backup list shadow read failed",
            "reason_code": "rust_shadow_transport_error",
        },
        internal_detail={
            "message": "Rust backup list shadow read failed",
            "reason_code": "rust_shadow_transport_error",
            "rust_status_code": 502,
            "rust_error": "Rust control-plane request failed",
        },
    )

    assert SHADOW_EVENT_FIXTURE["event_name"] == _BACKUP_LIST_SHADOW_EVENT_NAME
    assert (
        SHADOW_EVENT_FIXTURE["schema_version"]
        == _BACKUP_LIST_SHADOW_EVENT_SCHEMA_VERSION
    )
    assert list(shadow_event.keys()) == SHADOW_EVENT_FIXTURE["required_keys"]
