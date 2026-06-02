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


def _full_replacement_current_plan_summary() -> dict:
    return {
        "full_replacement_current_plan_partial_progress": {
            "full_replacement_current_plan_partial_progress_ready": True,
            "full_replacement_current_plan_truth_ready": True,
            "broad_api_readiness_current_partial_progress_ready": True,
            "broad_api_readiness_gate_truth_ready": True,
            "phase5_completion_truth_ready": True,
            "phase_e_g_current_partial_progress_ready": True,
            "phase_e_g_gap_truth_ready": True,
            "remaining_flow_plan_current_partial_progress_ready": True,
            "remaining_flow_plan_truth_ready": True,
            "storage_artifact_partial_progress_ready": True,
            "storage_artifact_handoff_still_blocked": True,
            "broad_public_api_cutover_still_blocked": True,
            "python_retirement_still_blocked": True,
            "safe_current_lane_still_bounded_prep": True,
            "remaining_flow_plan_still_approval_first_only": True,
            "phase_e_g_gap_closure_still_blocked": True,
            "phase_f_broad_cutover_still_blocked": True,
            "leader_only_f3_cutover_still_blocked": True,
        },
        "stop_line": {
            "full_replacement_current_plan_truth_ready": True,
        },
        "conclusion": (
            "Full replacement current-plan truth is explicit and executable. "
            "The safe current lane is Phase 0 truth freeze plus bounded "
            "runtime/storage/route-family prep, not broad /api cutover."
        ),
    }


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
    assert summary["phase3_execution_plan_current"] == {
        "phase3_execution_plan_current_ready": False,
        "prerequisite_ordering_evidence_ready": False,
        "blocker_decomposition_evidence_ready": False,
        "pending_signoff_row_evidence_ready": False,
        "phase3_dependency_chain_ready": False,
        "phase3_nonclaims_preserved": False,
    }
    assert summary["full_replacement_current_plan_partial_progress"] == {
        "full_replacement_current_plan_partial_progress_ready": False,
        "full_replacement_current_plan_truth_ready": False,
        "broad_api_readiness_current_partial_progress_ready": False,
        "broad_api_readiness_gate_truth_ready": False,
        "phase5_completion_truth_ready": False,
        "phase_e_g_current_partial_progress_ready": False,
        "phase_e_g_gap_truth_ready": False,
        "remaining_flow_plan_current_partial_progress_ready": False,
        "remaining_flow_plan_truth_ready": False,
        "storage_artifact_partial_progress_ready": False,
        "storage_artifact_handoff_still_blocked": False,
        "broad_public_api_cutover_still_blocked": False,
        "python_retirement_still_blocked": False,
        "safe_current_lane_still_bounded_prep": False,
        "remaining_flow_plan_still_approval_first_only": False,
        "phase_e_g_gap_closure_still_blocked": False,
        "phase_f_broad_cutover_still_blocked": False,
        "leader_only_f3_cutover_still_blocked": False,
    }


def test_full_replacement_partial_progress_artifact_tracks_blocker_fields():
    module = _load_module()

    assert module.FULL_REPLACEMENT_CURRENT_PLAN_PARTIAL_PROGRESS_SUMMARY == (
        REPO_ROOT
        / ".omx/artifacts"
        / "full-replacement-after-broad-readiness-blocker-fields-v2"
        / "summary.json"
    )


def _phase3_summary(
    *,
    prerequisite_ordering_evidence: dict | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    return {
        "prerequisite_ordering_evidence": prerequisite_ordering_evidence
        or {
            "ready": True,
            "evidence_ref": "phase3/prerequisite-ordering.json",
        },
        "blocker_decomposition_evidence": {
            "ready": True,
            "evidence_ref": "phase3/blocker-decomposition.json",
        },
        "pending_signoff_row_evidence": {
            "ready": True,
            "evidence_ref": "phase3/pending-signoff-row.json",
        },
        "stop_line": stop_line
        or {
            "phase3_execution_plan_truth_ready": True,
            "storage_artifact_blocker_truth_ready": True,
            "route_owner_manifest_schema_truth_ready": True,
            "phase5_completion_truth_ready": True,
            "phase3_cutover_approved": False,
            "storage_artifact_handoff_ready": False,
        },
        "non_claims": non_claims
        or [
            "not approved Phase 3 cutover design review",
            "not route-owner / storage sign-off row closure",
            "not broad public `/api` cutover",
            "not approved route-owner / rollback-owner sign-off",
            "not storage/artifact ownership handoff",
            "not Phase 5 decommission",
            "not Python retirement",
        ],
    }


def test_phase3_summary_can_satisfy_current_evidence_only():
    module = _load_module()
    summary = _summary(module, phase3_summary=_phase3_summary())

    assert summary["phase3_execution_plan_current"] == {
        "phase3_execution_plan_current_ready": True,
        "prerequisite_ordering_evidence_ready": True,
        "blocker_decomposition_evidence_ready": True,
        "pending_signoff_row_evidence_ready": True,
        "phase3_dependency_chain_ready": True,
        "phase3_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["phase3_execution_plan_truth_ready"] is True


def test_full_replacement_current_plan_partial_progress_is_phase3_context_only():
    module = _load_module()
    execution_plan = (
        REPO_ROOT / "docs/backend-rust/phase3-prereq-execution-plan.md"
    ).read_text()
    summary = _summary(
        module,
        phase3_execution_plan=execution_plan.replace(
            "This document is an execution-order and blocker-framing artifact only.",
            "This document is execution prep.",
            1,
        ),
        full_replacement_current_plan_summary=(
            _full_replacement_current_plan_summary()
        ),
    )

    assert summary["full_replacement_current_plan_partial_progress"] == {
        "full_replacement_current_plan_partial_progress_ready": True,
        "full_replacement_current_plan_truth_ready": True,
        "broad_api_readiness_current_partial_progress_ready": True,
        "broad_api_readiness_gate_truth_ready": True,
        "phase5_completion_truth_ready": True,
        "phase_e_g_current_partial_progress_ready": True,
        "phase_e_g_gap_truth_ready": True,
        "remaining_flow_plan_current_partial_progress_ready": True,
        "remaining_flow_plan_truth_ready": True,
        "storage_artifact_partial_progress_ready": True,
        "storage_artifact_handoff_still_blocked": True,
        "broad_public_api_cutover_still_blocked": True,
        "python_retirement_still_blocked": True,
        "safe_current_lane_still_bounded_prep": True,
        "remaining_flow_plan_still_approval_first_only": True,
        "phase_e_g_gap_closure_still_blocked": True,
        "phase_f_broad_cutover_still_blocked": True,
        "leader_only_f3_cutover_still_blocked": True,
    }
    assert summary["stop_line"]["phase3_execution_plan_ready"] is False
    assert summary["stop_line"]["phase3_execution_plan_truth_ready"] is False


def test_full_replacement_current_plan_partial_progress_rejects_storage_handoff_overclaim():
    module = _load_module()
    current_plan_summary = _full_replacement_current_plan_summary()
    current_plan_summary["full_replacement_current_plan_partial_progress"][
        "storage_artifact_handoff_still_blocked"
    ] = False
    summary = _summary(
        module,
        full_replacement_current_plan_summary=current_plan_summary,
    )

    assert summary["full_replacement_current_plan_partial_progress"][
        "storage_artifact_handoff_still_blocked"
    ] is False
    assert summary["full_replacement_current_plan_partial_progress"][
        "full_replacement_current_plan_partial_progress_ready"
    ] is False


def test_full_replacement_current_plan_partial_progress_rejects_f3_overclaim():
    module = _load_module()
    current_plan_summary = _full_replacement_current_plan_summary()
    current_plan_summary["full_replacement_current_plan_partial_progress"][
        "leader_only_f3_cutover_still_blocked"
    ] = False
    summary = _summary(
        module,
        full_replacement_current_plan_summary=current_plan_summary,
    )

    assert summary["full_replacement_current_plan_partial_progress"][
        "leader_only_f3_cutover_still_blocked"
    ] is False
    assert summary["full_replacement_current_plan_partial_progress"][
        "full_replacement_current_plan_partial_progress_ready"
    ] is False


def test_phase3_summary_rejects_missing_prerequisite_ordering_evidence():
    module = _load_module()
    summary = _summary(
        module,
        phase3_summary=_phase3_summary(
            prerequisite_ordering_evidence={"ready": True, "evidence_ref": ""}
        ),
    )

    assert summary["phase3_execution_plan_current"][
        "prerequisite_ordering_evidence_ready"
    ] is False
    assert summary["phase3_execution_plan_current"][
        "phase3_execution_plan_current_ready"
    ] is False
    assert summary["stop_line"]["phase3_execution_plan_truth_ready"] is True


def test_phase3_summary_rejects_premature_cutover_dependency():
    module = _load_module()
    summary = _summary(
        module,
        phase3_summary=_phase3_summary(
            stop_line={
                "phase3_execution_plan_truth_ready": True,
                "storage_artifact_blocker_truth_ready": True,
                "route_owner_manifest_schema_truth_ready": True,
                "phase5_completion_truth_ready": True,
                "phase3_cutover_approved": True,
                "storage_artifact_handoff_ready": False,
            },
        ),
    )

    assert summary["phase3_execution_plan_current"][
        "phase3_dependency_chain_ready"
    ] is False
    assert summary["phase3_execution_plan_current"][
        "phase3_execution_plan_current_ready"
    ] is False
    assert summary["stop_line"]["phase3_execution_plan_truth_ready"] is True


def test_phase3_summary_rejects_current_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        phase3_summary=_phase3_summary(
            non_claims=[
                "Phase 3 cutover design review approved",
                "not route-owner / storage sign-off row closure",
                "not broad public `/api` cutover",
                "not approved route-owner / rollback-owner sign-off",
                "not storage/artifact ownership handoff",
                "not Phase 5 decommission",
                "not Python retirement",
            ],
        ),
    )

    assert summary["phase3_execution_plan_current"][
        "phase3_nonclaims_preserved"
    ] is False
    assert summary["phase3_execution_plan_current"][
        "phase3_execution_plan_current_ready"
    ] is False
    assert summary["stop_line"]["phase3_execution_plan_truth_ready"] is True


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
            "the still-pending route-owner /\n   storage sign-off row",
            "the follow-up /\n   storage sign-off row",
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
