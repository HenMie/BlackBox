from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "audit_backend_rust_approval_review_blocker_truth.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_approval_review_blocker_truth",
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
        "phase5_blockers": (
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        "phase_a_signoff_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_phase_a_signoff_scaffolds.py"
        ).read_text(),
        "route_owner_readiness_audit": (
            REPO_ROOT
            / "scripts/audit_backend_rust_route_owner_artifact_readiness_truth.py"
        ).read_text(),
        "shadow_review_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_shadow_review_truth.py"
        ).read_text(),
        "storage_approval_readiness_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_storage_approval_readiness_truth.py"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_repo_approval_review_blocker_truth_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "phase5_blockers_ready": True,
        "phase_a_signoff_audit_ready": True,
        "route_owner_readiness_audit_ready": True,
        "shadow_review_audit_ready": True,
        "storage_approval_readiness_audit_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "approval_review_blocker_truth_ready": True,
    }
    assert "approval/review blocker truth is now explicit and executable" in summary[
        "conclusion"
    ].lower()


def test_phase5_blocker_missing_top_level_approval_review_audit_reference_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "scripts/audit_backend_rust_approval_review_blocker_truth.py",
            "removed_approval_review_blocker_truth.py",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["approval_review_blocker_truth_ready"] is False


def test_phase5_blocker_missing_shadow_review_pending_phrase_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "review-ready + approver-pending only beneath that same approval/review\n  blocker chain, not live shadow enablement or approval closure.",
            "review handling is tracked elsewhere.",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["approval_review_blocker_truth_ready"] is False


def test_phase_a_signoff_audit_missing_nonclaim_phrase_fails_audit():
    module = _load_module()
    audit = (
        REPO_ROOT / "scripts/audit_backend_rust_phase_a_signoff_scaffolds.py"
    ).read_text()
    summary = _summary(
        module,
        phase_a_signoff_audit=audit.replace(
            "external approver sign-off, live shadow enablement, broad public ",
            "later approval handling, live shadow enablement, broad public ",
            1,
        ),
    )

    assert summary["stop_line"]["phase_a_signoff_audit_ready"] is False
    assert summary["stop_line"]["approval_review_blocker_truth_ready"] is False


def test_route_owner_readiness_missing_pending_signoff_phrase_fails_audit():
    module = _load_module()
    audit = (
        REPO_ROOT / "scripts/audit_backend_rust_route_owner_artifact_readiness_truth.py"
    ).read_text()
    summary = _summary(
        module,
        route_owner_readiness_audit=audit.replace(
            "approval-ready with external verdict pending only",
            "approval-ready with later verdict handling",
            1,
        ),
    )

    assert summary["stop_line"]["route_owner_readiness_audit_ready"] is False
    assert summary["stop_line"]["approval_review_blocker_truth_ready"] is False


def test_shadow_review_missing_review_ready_phrase_fails_audit():
    module = _load_module()
    audit = (
        REPO_ROOT / "scripts/audit_backend_rust_shadow_review_truth.py"
    ).read_text()
    summary = _summary(
        module,
        shadow_review_audit=audit.replace(
            "review-ready and pending approver review only",
            "review preparation handled elsewhere",
            1,
        ),
    )

    assert summary["stop_line"]["shadow_review_audit_ready"] is False
    assert summary["stop_line"]["approval_review_blocker_truth_ready"] is False


def test_storage_approval_missing_approver_pending_phrase_fails_audit():
    module = _load_module()
    audit = (
        REPO_ROOT / "scripts/audit_backend_rust_storage_approval_readiness_truth.py"
    ).read_text()
    summary = _summary(
        module,
        storage_approval_readiness_audit=audit.replace(
            '"migration at approval-ready plus approver-pending state rather than drifting "',
            '"approval state handled elsewhere."',
            1,
        ),
    )

    assert summary["stop_line"]["storage_approval_readiness_audit_ready"] is False
    assert summary["stop_line"]["approval_review_blocker_truth_ready"] is False


def test_storage_approval_missing_route_owner_manifest_binding_fails_audit():
    module = _load_module()
    audit = (
        REPO_ROOT / "scripts/audit_backend_rust_storage_approval_readiness_truth.py"
    ).read_text()
    summary = _summary(
        module,
        storage_approval_readiness_audit=audit.replace(
            '"storage ADR, route-owner approval packet, route-owner manifest, Phase 5 "',
            '"storage ADR, route-owner approval packet, Phase 5 "',
            1,
        ),
    )

    assert summary["stop_line"]["storage_approval_readiness_audit_ready"] is False
    assert summary["stop_line"]["approval_review_blocker_truth_ready"] is False


def test_readme_missing_approval_review_blocker_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_approval_review_blocker_truth.py`",
            "`removed_approval_review_blocker_truth.py`",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["approval_review_blocker_truth_ready"] is False


def test_verification_missing_approval_review_blocker_command_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "python3 scripts/audit_backend_rust_approval_review_blocker_truth.py --artifacts-dir .omx/artifacts/approval-review-blocker-truth-audit",
            "python3 scripts/removed_approval_review_blocker_truth.py --artifacts-dir .omx/artifacts/approval-review-blocker-truth-audit",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["approval_review_blocker_truth_ready"] is False


def test_verification_missing_shadow_review_completion_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "does **not** prove external shadow review completion",
            "does **not** prove review status",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["approval_review_blocker_truth_ready"] is False
