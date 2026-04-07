from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "audit_backend_rust_backup_public_read_live_rollback.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_backup_public_read_live_rollback",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _summary(module, **overrides):
    payload = {
        "live_rollback_drill": (
            REPO_ROOT / "docs/backend-rust/backup-public-read-live-rollback-drill-20260406.md"
        ).read_text(),
        "route_owner_approval_packet": (
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        "phase5_blockers": (
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
        "operator_checklist": (
            REPO_ROOT / "docs/backend-rust/public-backup-read-gateway-verification.md"
        ).read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def _replace_once(text: str, old: str, new: str) -> str:
    replaced = text.replace(old, new, 1)
    assert replaced != text, f"expected substring not found: {old!r}"
    return replaced


def _replace_in_section(text: str, heading: str, old: str, new: str) -> str:
    marker = f"{heading}\n"
    before, section = text.split(marker, 1)
    replaced_section = _replace_once(section, old, new)
    return before + marker + replaced_section



def test_repo_backup_public_read_live_rollback_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "live_rollback_drill_ready": True,
        "route_owner_approval_packet_ready": True,
        "phase5_blockers_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "operator_checklist_ready": True,
        "backup_public_read_live_rollback_audit_ready": True,
    }
    assert "backup public-read live rollback evidence is now explicit and executable" in summary[
        "conclusion"
    ].lower()



def test_live_drill_missing_gateway_only_proof_fails_audit():
    module = _load_module()
    live_drill = (
        REPO_ROOT / "docs/backend-rust/backup-public-read-live-rollback-drill-20260406.md"
    ).read_text()

    summary = _summary(
        module,
        live_rollback_drill=_replace_once(
            live_drill,
            "Only `blackbox-gateway` changed container id across the recorded rollback and\nrestore:",
            "Multiple services changed container ids across the drill",
        ),
    )

    assert summary["stop_line"]["live_rollback_drill_ready"] is False
    assert summary["stop_line"]["backup_public_read_live_rollback_audit_ready"] is False



def test_live_drill_missing_artifact_local_stack_identity_fails_audit():
    module = _load_module()
    live_drill = (
        REPO_ROOT / "docs/backend-rust/backup-public-read-live-rollback-drill-20260406.md"
    ).read_text()

    summary = _summary(
        module,
        live_rollback_drill=_replace_once(
            live_drill,
            "- compose project: `blackbox-backup-read-rollback-drill`",
            "- compose project: `later-to-be-recorded`",
        ),
    )

    assert summary["stop_line"]["live_rollback_drill_ready"] is False
    assert summary["stop_line"]["backup_public_read_live_rollback_audit_ready"] is False



def test_operator_checklist_missing_recorded_drill_pointer_fails_audit():
    module = _load_module()
    checklist = (
        REPO_ROOT / "docs/backend-rust/public-backup-read-gateway-verification.md"
    ).read_text()

    summary = _summary(
        module,
        operator_checklist=_replace_once(
            checklist,
            "Recorded live field evidence now exists at\n`docs/backend-rust/backup-public-read-live-rollback-drill-20260406.md`.",
            "Recorded evidence will be added later.",
        ),
    )

    assert summary["stop_line"]["operator_checklist_ready"] is False
    assert summary["stop_line"]["backup_public_read_live_rollback_audit_ready"] is False


def test_operator_checklist_missing_distinction_from_tmp_cleanup_probe_fails_audit():
    module = _load_module()
    checklist = (
        REPO_ROOT / "docs/backend-rust/public-backup-read-gateway-verification.md"
    ).read_text()

    summary = _summary(
        module,
        operator_checklist=_replace_once(
            checklist,
            "dedicated gateway origin `http://127.0.0.1:4301`, distinct from the current\n  `blackbox-rust-drill` tmp cleanup probe",
            "dedicated gateway origin `http://127.0.0.1:4301`, shared with the current\n  `blackbox-rust-drill` tmp cleanup probe",
        ),
    )

    assert summary["stop_line"]["operator_checklist_ready"] is False
    assert summary["stop_line"]["backup_public_read_live_rollback_audit_ready"] is False


def test_packet_missing_live_rollback_reference_fails_audit():
    module = _load_module()
    packet = (
        REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
    ).read_text()

    summary = _summary(
        module,
        route_owner_approval_packet=packet.replace(
            "`backup-public-read-live-rollback-drill-20260406.md`, ",
            "",
        ),
    )

    assert summary["stop_line"]["route_owner_approval_packet_ready"] is False
    assert summary["stop_line"]["backup_public_read_live_rollback_audit_ready"] is False



def test_phase5_broadening_live_rollback_claim_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()

    summary = _summary(
        module,
        phase5_blockers=_replace_once(
            blockers,
            "evidence remains route-family-specific live rollback confidence only, not\n  write/download/storage handoff or Phase 5 proof.",
            "broad migration readiness and Phase 5 proof.",
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["backup_public_read_live_rollback_audit_ready"] is False



def test_verification_missing_storage_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()

    summary = _summary(
        module,
        verification_evidence=_replace_in_section(
            verification,
            "## Backup public-read live rollback drill audit",
            "- it does **not** prove storage/artifact ownership handoff\n- it does **not** prove broad public `/api` cutover",
            "- it does **not** prove later state\n- it does **not** prove broad public `/api` cutover",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["backup_public_read_live_rollback_audit_ready"] is False
