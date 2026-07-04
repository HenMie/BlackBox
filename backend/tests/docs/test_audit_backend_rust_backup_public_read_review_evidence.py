from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "audit_backend_rust_backup_public_read_review_evidence.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_backup_public_read_review_evidence",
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
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_repo_backup_public_read_review_evidence_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "route_owner_approval_packet_ready": True,
        "phase5_blocker_matrix_ready": True,
        "readme_index_ready": True,
        "verification_evidence_ready": True,
        "backup_public_read_review_evidence_audit_ready": True,
    }
    assert "reviewer-facing backup public-read evidence is now explicit and executable" in summary[
        "conclusion"
    ].lower()


def test_route_owner_packet_missing_backup_truth_audit_fails_review_evidence_audit():
    module = _load_module()
    packet = (
        REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
    ).read_text()

    summary = _summary(
        module,
        route_owner_approval_packet=packet.replace(
            "`audit_backend_rust_backup_public_read_hybrid_truth.py` | repo-backed truth audit",
            "`removed_backup_public_read_truth.py` | repo-backed truth audit",
        ),
    )

    assert summary["stop_line"]["route_owner_approval_packet_ready"] is False
    assert summary["stop_line"]["backup_public_read_review_evidence_audit_ready"] is False


def test_route_owner_packet_broadens_backup_public_read_scope_fails_review_evidence_audit():
    module = _load_module()
    packet = (
        REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
    ).read_text()

    summary = _summary(
        module,
        route_owner_approval_packet=packet.replace(
            "without widening it into backup/export/restore write handoff outside exact public ingress rows, restore/import runtime closeout, storage/artifact transfer, or broad public `/api` cutover",
            "as approval for broader `/api` and write handoff",
        ),
    )

    assert summary["stop_line"]["route_owner_approval_packet_ready"] is False
    assert summary["stop_line"]["backup_public_read_review_evidence_audit_ready"] is False


def test_phase5_blocker_missing_backup_review_scope_fails_review_evidence_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()

    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "The backup public-read hybrid now also has an explicit operator checklist and\n  opt-in smoke coverage, but that evidence remains route-family-specific\n  confidence only, not write/download/storage handoff or Phase 5 proof.",
            "The backup public-read hybrid now proves broad migration readiness.",
        ),
    )

    assert summary["stop_line"]["phase5_blocker_matrix_ready"] is False
    assert summary["stop_line"]["backup_public_read_review_evidence_audit_ready"] is False


def test_readme_missing_backup_review_index_fails_review_evidence_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()

    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "separate reviewer-facing closeout item",
            "backup note",
            1,
        ),
    )

    assert summary["stop_line"]["readme_index_ready"] is False
    assert summary["stop_line"]["backup_public_read_review_evidence_audit_ready"] is False


def test_verification_missing_storage_nonclaim_fails_review_evidence_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()

    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "This verification maps reviewer-facing backup public-read evidence only:\n\n- it does **not** prove backup/export/restore write ownership handoff\n- it does **not** prove restore/import runtime closeout\n- it does **not** prove storage/artifact ownership handoff",
            "This verification maps reviewer-facing backup public-read evidence only:\n\n- it does **not** prove backup/export/restore write ownership handoff\n- it does **not** prove restore/import runtime closeout\n- it does **not** prove later state",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["backup_public_read_review_evidence_audit_ready"] is False
