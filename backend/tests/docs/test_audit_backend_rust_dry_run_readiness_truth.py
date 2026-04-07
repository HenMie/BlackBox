from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "audit_backend_rust_dry_run_readiness_truth.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_dry_run_readiness_truth",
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
        "route_owner_switch_dry_run": (
            REPO_ROOT / "docs/backend-rust/route-owner-switch-dry-run-template.md"
        ).read_text(),
        "rollback_drill_dry_run": (
            REPO_ROOT / "docs/backend-rust/rollback-drill-dry-run-template.md"
        ).read_text(),
        "control_plane_runbook": (
            REPO_ROOT / "docs/backend-rust/control-plane-rollback-runbook.md"
        ).read_text(),
        "rollback_drill_plan": (
            REPO_ROOT / "docs/backend-rust/rollback-drill-plan.md"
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
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_repo_dry_run_readiness_truth_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "route_owner_switch_dry_run_ready": True,
        "rollback_drill_dry_run_ready": True,
        "control_plane_runbook_ready": True,
        "rollback_drill_plan_ready": True,
        "route_owner_approval_packet_ready": True,
        "phase5_blockers_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "dry_run_readiness_truth_ready": True,
    }
    assert "dry-run readiness artifacts are now explicit and executable" in summary[
        "conclusion"
    ].lower()


def test_switch_template_missing_preparation_stop_line_fails_audit():
    module = _load_module()
    content = (
        REPO_ROOT / "docs/backend-rust/route-owner-switch-dry-run-template.md"
    ).read_text()
    summary = _summary(
        module,
        route_owner_switch_dry_run=content.replace(
            "This artifact is preparation only. It does **not** satisfy the approved route-owner / rollback-owner artifact gate by itself.",
            "This artifact satisfies the approved route-owner gate.",
        ),
    )

    assert summary["stop_line"]["route_owner_switch_dry_run_ready"] is False
    assert summary["stop_line"]["dry_run_readiness_truth_ready"] is False


def test_rollback_template_missing_not_executed_stop_line_fails_audit():
    module = _load_module()
    content = (
        REPO_ROOT / "docs/backend-rust/rollback-drill-dry-run-template.md"
    ).read_text()
    summary = _summary(
        module,
        rollback_drill_dry_run=content.replace(
            "Status: dry-run template only (not an executed drill)",
            "Status: executed rollback drill",
        ),
    )

    assert summary["stop_line"]["rollback_drill_dry_run_ready"] is False
    assert summary["stop_line"]["dry_run_readiness_truth_ready"] is False


def test_rollback_plan_missing_preparation_only_boundary_fails_audit():
    module = _load_module()
    content = (REPO_ROOT / "docs/backend-rust/rollback-drill-plan.md").read_text()
    summary = _summary(
        module,
        rollback_drill_plan=content.replace(
            "This generated file is a preparation artifact only.",
            "This generated file is now an executed drill artifact.",
        ),
    )

    assert summary["stop_line"]["rollback_drill_plan_ready"] is False
    assert summary["stop_line"]["dry_run_readiness_truth_ready"] is False


def test_readme_missing_dry_run_truth_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_dry_run_readiness_truth.py`",
            "`removed_dry_run_readiness_truth.py`",
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["dry_run_readiness_truth_ready"] is False


def test_phase5_missing_storage_blocker_decomposition_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "The storage/artifact blocker now points back to executable compatibility,\n  cleanup-authority, media/image, export/restore, and approval-readiness audits\n  instead of a single prose-only handoff summary.",
            "The storage/artifact blocker stays summarized at a high level.",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["dry_run_readiness_truth_ready"] is False


def test_readme_missing_storage_blocker_decomposition_binding_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    start = readme.index("32. `audit_backend_rust_dry_run_readiness_truth.py` now audits")
    end = readme.index("33. `audit_backend_rust_shadow_review_truth.py` now audits")
    section = readme[start:end]
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            section,
            section.replace(
                "beneath the executable storage/artifact blocker\n   decomposition",
                "beneath the blocker summary",
                1,
            ),
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["dry_run_readiness_truth_ready"] is False


def test_readme_missing_pending_signoff_row_binding_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    start = readme.index("32. `audit_backend_rust_dry_run_readiness_truth.py` now audits")
    end = readme.index("33. `audit_backend_rust_shadow_review_truth.py` now audits")
    section = readme[start:end]
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            section,
            section.replace(
                "generated preparation/readiness\n   artifacts stay grounded beneath the executable storage/artifact blocker\n   decomposition while the route-owner / storage sign-off row remains\n   pending-state repo truth, as not-approved / not-executed templates",
                "generated preparation/readiness artifacts stay grounded as follow-up scaffolding only",
                1,
            ),
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["dry_run_readiness_truth_ready"] is False


def test_verification_missing_recorded_drill_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "does **not** prove a recorded rollback drill with real operator names and timestamps",
            "does **not** prove rollback state",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["dry_run_readiness_truth_ready"] is False


def test_verification_missing_pending_signoff_row_binding_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "route-owner / storage\nsign-off row remains pending-state repo truth",
            "follow-up row remains pending-state repo truth",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["dry_run_readiness_truth_ready"] is False


def test_verification_missing_pending_signoff_row_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    start = verification.index("## Dry-run readiness truth audit")
    end = verification.index("## Shadow review truth audit")
    section = verification[start:end]
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            section,
            section.replace(
                "does **not** prove route-owner / storage sign-off row closure",
                "does **not** prove sign-off progress",
                1,
            ),
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["dry_run_readiness_truth_ready"] is False


def test_verification_missing_storage_blocker_decomposition_binding_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "preparation/readiness artifacts stay grounded beneath the executable\nstorage/artifact blocker decomposition only while the route-owner / storage\nsign-off row remains pending-state repo truth.",
            "preparation/readiness artifacts stay grounded only.",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["dry_run_readiness_truth_ready"] is False
