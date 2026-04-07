from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "audit_backend_rust_phase3_execution_plan_truth.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_phase3_execution_plan_truth",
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
        "phase3_execution_plan": (
            REPO_ROOT / "docs/backend-rust/phase3-prereq-execution-plan.md"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_repo_phase3_execution_plan_truth_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "phase3_execution_plan_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "phase3_execution_plan_truth_ready": True,
    }
    assert "phase 3 execution-plan truth is now explicit and executable" in summary[
        "conclusion"
    ].lower()


def test_execution_plan_missing_prerequisite_only_guardrail_fails_audit():
    module = _load_module()
    execution_plan = (
        REPO_ROOT / "docs/backend-rust/phase3-prereq-execution-plan.md"
    ).read_text()
    summary = _summary(
        module,
        phase3_execution_plan=execution_plan.replace(
            "This document is an execution-order and blocker-framing artifact only.",
            "This document records the approved Phase 3 cutover.",
        ),
    )

    assert summary["stop_line"]["phase3_execution_plan_ready"] is False
    assert summary["stop_line"]["phase3_execution_plan_truth_ready"] is False


def test_execution_plan_missing_design_review_gate_fails_audit():
    module = _load_module()
    execution_plan = (
        REPO_ROOT / "docs/backend-rust/phase3-prereq-execution-plan.md"
    ).read_text()
    summary = _summary(
        module,
        phase3_execution_plan=execution_plan.replace(
            "8. Only then prepare a Phase 3 cutover design review",
            "8. Phase 3 cutover is already approved",
        ),
    )

    assert summary["stop_line"]["phase3_execution_plan_ready"] is False
    assert summary["stop_line"]["phase3_execution_plan_truth_ready"] is False


def test_readme_missing_phase3_truth_audit_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_phase3_execution_plan_truth.py`",
            "`removed_phase3_execution_plan_truth.py`",
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["phase3_execution_plan_truth_ready"] is False


def test_readme_missing_pending_signoff_row_binding_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "blocker decomposition and the still-pending route-owner / storage sign-off\n   row",
            "blocker decomposition and the follow-up\n   row",
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["phase3_execution_plan_truth_ready"] is False


def test_verification_missing_phase3_cutover_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "does **not** prove an approved Phase 3 cutover design review",
            "does **not** prove a review",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["phase3_execution_plan_truth_ready"] is False


def test_verification_missing_signoff_row_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "does **not** prove route-owner / storage sign-off row closure",
            "does **not** prove sign-off progress",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["phase3_execution_plan_truth_ready"] is False
