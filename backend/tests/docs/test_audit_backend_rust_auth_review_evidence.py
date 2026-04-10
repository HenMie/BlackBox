from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "audit_backend_rust_auth_review_evidence.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_auth_review_evidence",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_repo_auth_review_evidence_audit_is_ready():
    module = _load_module()

    summary = module.build_summary(
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"] == {
        "route_owner_approval_packet_ready": True,
        "phase5_blocker_matrix_ready": True,
        "readme_index_ready": True,
        "verification_evidence_ready": True,
        "auth_review_evidence_audit_ready": True,
    }
    assert "reviewer-facing auth evidence is now explicit and executable" in summary[
        "conclusion"
    ].lower()
    assert "auth retirement" in summary["conclusion"].lower()


def test_route_owner_packet_missing_auth_truth_audit_fails_review_evidence_audit():
    module = _load_module()
    packet = (
        REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
    ).read_text()

    summary = module.build_summary(
        route_owner_approval_packet=packet.replace(
            "`audit_backend_rust_auth_hybrid_truth.py`, ",
            "",
        ),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["route_owner_approval_packet_ready"] is False
    assert summary["stop_line"]["auth_review_evidence_audit_ready"] is False


def test_phase5_blocker_missing_auth_truth_audit_fails_review_evidence_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()

    summary = module.build_summary(
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        phase5_blockers=blockers.replace(
            "scripts/audit_backend_rust_auth_hybrid_truth.py",
            "removed_auth_truth_audit.py",
        ),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["phase5_blocker_matrix_ready"] is False
    assert summary["stop_line"]["auth_review_evidence_audit_ready"] is False


def test_route_owner_packet_broad_cutover_wording_fails_review_evidence_audit():
    module = _load_module()
    packet = (
        REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
    ).read_text()

    summary = module.build_summary(
        route_owner_approval_packet=packet.replace(
            "without widening it into broad public `/api` cutover",
            "as approval for broader public `/api` cutover",
        ),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["route_owner_approval_packet_ready"] is False
    assert summary["stop_line"]["auth_review_evidence_audit_ready"] is False


def test_route_owner_packet_missing_python_rollback_target_fails_review_evidence_audit():
    module = _load_module()
    packet = (
        REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
    ).read_text()

    summary = module.build_summary(
        route_owner_approval_packet=packet.replace(
            "route-family-specific\n   exception that still retains Python rollback target and does not imply broad\n   public `/api` cutover or auth retirement",
            "route-family-specific\n   exception that keeps rollback detail elsewhere",
            1,
        ),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["route_owner_approval_packet_ready"] is False
    assert summary["stop_line"]["auth_review_evidence_audit_ready"] is False


def test_route_owner_packet_missing_no_retirement_stop_line_fails_review_evidence_audit():
    module = _load_module()
    packet = (
        REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
    ).read_text()

    summary = module.build_summary(
        route_owner_approval_packet=packet.replace(
            "- Python retirement / Phase 5 decommission",
            "- broader deployment cleanup",
        ),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["route_owner_approval_packet_ready"] is False
    assert summary["stop_line"]["auth_review_evidence_audit_ready"] is False


def test_phase5_blocker_missing_phase5_stop_line_fails_review_evidence_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()

    summary = module.build_summary(
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        phase5_blockers=blockers.replace(
            "completed Phase 5 Python decommission",
            "completed backend replacement",
        ),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["phase5_blocker_matrix_ready"] is False
    assert summary["stop_line"]["auth_review_evidence_audit_ready"] is False


def test_readme_missing_auth_review_evidence_index_fails_review_evidence_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()

    summary = module.build_summary(
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_auth_review_evidence.py`",
            "`removed_auth_review_evidence.py`",
        ),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["readme_index_ready"] is False
    assert summary["stop_line"]["auth_review_evidence_audit_ready"] is False


def test_verification_evidence_missing_no_overclaim_stop_line_fails_review_evidence_audit():
    module = _load_module()
    verification_evidence = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()

    summary = module.build_summary(
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=verification_evidence.replace(
            "does **not** prove Python retirement",
            "does **not** prove backend completion",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["auth_review_evidence_audit_ready"] is False


def test_route_owner_packet_missing_auth_retirement_boundary_fails_review_evidence_audit():
    module = _load_module()
    packet = (
        REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
    ).read_text()

    summary = module.build_summary(
        route_owner_approval_packet=packet.replace(
            "auth retirement boundary, and any security follow-ups",
            "and any security follow-ups",
            1,
        ),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["route_owner_approval_packet_ready"] is False
    assert summary["stop_line"]["auth_review_evidence_audit_ready"] is False


def test_phase5_blocker_missing_auth_retirement_nonclaim_fails_review_evidence_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()

    summary = module.build_summary(
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        phase5_blockers=blockers.replace(
            "for auth retirement, broader route-owner expansion, or Phase 5 decommission.",
            "for broader route-owner expansion or Phase 5 decommission.",
            1,
        ),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["phase5_blocker_matrix_ready"] is False
    assert summary["stop_line"]["auth_review_evidence_audit_ready"] is False


def test_readme_missing_auth_retirement_nonclaim_fails_review_evidence_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()

    summary = module.build_summary(
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=readme.replace(
            "The reviewer-facing auth packet/blocker audit is **not** broad public `/api`\n  cutover, **not** auth retirement, **not** live approver sign-off, and **not**\n  Python retirement.",
            "The reviewer-facing auth packet/blocker audit is review-only.",
            1,
        ),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["readme_index_ready"] is False
    assert summary["stop_line"]["auth_review_evidence_audit_ready"] is False


def test_verification_evidence_missing_auth_retirement_nonclaim_fails_review_evidence_audit():
    module = _load_module()
    verification_evidence = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()

    summary = module.build_summary(
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=verification_evidence.replace(
            "This verification maps reviewer-facing auth evidence only:\n\n- it does **not** prove broad public `/api` cutover\n- it does **not** prove auth retirement",
            "This verification maps reviewer-facing auth evidence only:\n\n- it does **not** prove broad public `/api` cutover",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["auth_review_evidence_audit_ready"] is False
