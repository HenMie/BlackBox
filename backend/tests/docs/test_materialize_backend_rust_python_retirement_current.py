from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "materialize_backend_rust_python_retirement_current.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_python_retirement_current", SCRIPT_PATH
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _phase5_summary():
    return {
        "phase5_completion_ready": False,
        "stop_line": {"phase5_completion_truth_ready": True},
        "storage_artifact_partial_progress": {
            "storage_artifact_partial_progress_ready": True,
            "restore_artifact_partial_prerequisites_ready": True,
            "storage_artifact_handoff_still_blocked": True,
        },
        "phase_e_g_current_partial_progress": {
            "phase_e_g_current_partial_progress_ready": True,
            "phase_e_g_gap_truth_ready": True,
            "remaining_flow_plan_current_partial_progress_ready": True,
            "remaining_flow_plan_truth_ready": True,
            "full_replacement_current_plan_partial_progress_ready": True,
            "full_replacement_current_plan_truth_ready": True,
            "broad_api_readiness_current_partial_progress_ready": True,
            "broad_api_readiness_gate_truth_ready": True,
            "phase_f_broad_cutover_still_blocked": True,
            "leader_only_f3_cutover_still_blocked": True,
            "storage_artifact_partial_progress_ready": True,
            "storage_artifact_handoff_still_blocked": True,
            "broad_public_api_cutover_still_blocked": True,
            "python_retirement_still_blocked": True,
            "safe_current_lane_still_bounded_prep": True,
            "remaining_flow_plan_still_approval_first_only": True,
            "phase_e_g_gap_closure_still_blocked": True,
        },
        "readiness": {
            "storage_artifact_handoff_ready": False,
            "python_retirement_ready": False,
        },
    }


def _truth_summary(module, phase5_summary=None):
    return module._build_truth_summary(phase5_summary or _phase5_summary())


def test_python_retirement_current_materializes_blocked_current_truth():
    module = _load_module()

    summary = module.build_summary(truth_summary=_truth_summary(module))

    assert summary["summary_kind"] == "python_retirement_current"
    assert summary["current_binding_ready"] is True
    assert summary["checks"]["source_chain_ready"] is True
    assert summary["checks"]["python_retirement_still_blocked"] is True
    assert set(summary["retirement_domains"]) == set(module.EXPECTED_RETIREMENT_DOMAINS)
    assert all(not row["ready"] for row in summary["retirement_domains"].values())
    assert summary["production_path_grep"]["ready"] is False
    assert summary["stop_line"] == {
        "phase5_completion_ready": False,
        "broad_public_api_cutover_ready": False,
        "runtime_scheduler_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "approval_review_closure_ready": False,
        "python_retirement_ready": False,
        "post_retirement_rollback_ready": False,
        "rust_only_production_verification_ready": False,
    }
    assert "It does not prove completed Python retirement." in summary["non_claims"]
    assert "blocked current truth" in summary["conclusion"]


def test_python_retirement_current_rejects_missing_phase5_partial_context():
    module = _load_module()
    phase5 = _phase5_summary()
    phase5["phase_e_g_current_partial_progress"]["phase5_current_partial_progress_ready"] = False
    # The audit computes the aggregate from components; break an actual component.
    phase5["phase_e_g_current_partial_progress"]["broad_api_readiness_gate_truth_ready"] = False

    summary = module.build_summary(truth_summary=_truth_summary(module, phase5))

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["phase5_current_partial_progress_ready"] is False
    assert summary["checks"]["source_chain_ready"] is False


def test_python_retirement_current_rejects_retirement_ready_overclaim():
    module = _load_module()
    phase5 = _phase5_summary()
    phase5["phase_e_g_current_partial_progress"]["python_retirement_still_blocked"] = False

    summary = module.build_summary(truth_summary=_truth_summary(module, phase5))

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["python_retirement_still_blocked"] is False


def test_python_retirement_current_rejects_missing_blocker_truth():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["python_retirement_blocker_truth_ready"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["python_retirement_blocker_truth_ready"] is False
    assert summary["checks"]["python_retirement_nonclaims_preserved"] is False
