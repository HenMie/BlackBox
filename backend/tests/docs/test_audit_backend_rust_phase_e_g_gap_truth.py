from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "audit_backend_rust_phase_e_g_gap_truth.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_phase_e_g_gap_truth",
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
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
        "remaining_flow_ralplan": (
            REPO_ROOT / ".omx/plans/ralplan-backend-rust-full-replacement-remaining-flow-20260331.md"
        ).read_text(),
        "remaining_flow_prd": (
            REPO_ROOT / ".omx/plans/prd-backend-rust-full-replacement-remaining-flow-execution.md"
        ).read_text(),
        "remaining_flow_test_spec": (
            REPO_ROOT / ".omx/plans/test-spec-backend-rust-full-replacement-remaining-flow-execution.md"
        ).read_text(),
        "remaining_flow_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_remaining_flow_plan_truth.py"
        ).read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_repo_phase_e_g_gap_truth_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "phase_e_gap_sources_ready": True,
        "phase_g_gap_sources_ready": True,
        "remaining_flow_audit_ready": True,
        "phase_e_g_gap_truth_ready": True,
    }
    assert [item["id"] for item in summary["phase_e_missing_primitives"]] == [
        "python_storage_owner_still_active",
        "rollback_discoverability_after_real_handoff_not_proven",
        "old_cleaner_disablement_proof_missing",
        "cleanup_authority_single_chain_not_transferred",
        "external_storage_signoff_missing",
    ]
    assert [item["id"] for item in summary["phase_g_missing_primitives"]] == [
        "broad_public_api_still_python_default",
        "job_runtime_scheduler_still_partly_python",
        "storage_artifact_owner_not_migrated",
        "approval_review_gates_still_open",
        "python_retirement_is_future_acceptance_only",
    ]
    assert "do not claim storage handoff" in summary["conclusion"].lower()


def test_phase_e_verification_missing_old_cleaner_gap_fails_audit():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "old-cleaner disablement remains a missing future proof",
            "cleanup state handled elsewhere",
            1,
        ),
    )
    assert summary["stop_line"]["phase_e_gap_sources_ready"] is False
    assert summary["stop_line"]["phase_e_g_gap_truth_ready"] is False


def test_phase_g_blocker_matrix_missing_python_public_ingress_gap_fails_audit():
    module = _load_module()
    blockers = (REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md").read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "Broad public `/api` route ownership still lands on Python",
            "Public route state handled elsewhere",
            1,
        ),
    )
    assert summary["stop_line"]["phase_g_gap_sources_ready"] is False
    assert summary["stop_line"]["phase_e_g_gap_truth_ready"] is False


def test_remaining_flow_audit_missing_nonclaim_fails_audit():
    module = _load_module()
    audit_script = (REPO_ROOT / "scripts/audit_backend_rust_remaining_flow_plan_truth.py").read_text()
    summary = _summary(
        module,
        remaining_flow_audit=audit_script.replace(
            "does **not** prove Python retirement",
            "does **not** prove runtime state",
            1,
        ),
    )
    assert summary["stop_line"]["remaining_flow_audit_ready"] is False
    assert summary["stop_line"]["phase_e_g_gap_truth_ready"] is False
