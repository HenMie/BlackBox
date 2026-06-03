from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "materialize_backend_rust_approval_review_closure_current.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_approval_review_closure_current", SCRIPT_PATH
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _truth_summary(module):
    return module._build_truth_summary()


def test_approval_review_closure_current_materializes_pending_boundary_only():
    module = _load_module()

    summary = module.build_summary(truth_summary=_truth_summary(module))

    assert summary["summary_kind"] == "approval_review_closure_current"
    assert summary["current_binding_ready"] is True
    assert summary["approval_review_closure_signoff"] == {
        "ready": False,
        "approver": "",
        "verdict": "pending",
        "evidence_ref": "",
        "stop_line": "External approval/review closure sign-off is not present; dependencies are current-bound only.",
    }
    assert summary["stop_line"] == {
        "phase_a_signoff_current_ready": True,
        "route_owner_approval_current_ready": True,
        "storage_approval_current_ready": True,
        "shadow_review_current_ready": True,
    }
    assert summary["checks"]["approval_review_dependency_chain_ready"] is True
    assert summary["checks"]["approved_closure_signoff_still_pending"] is True
    assert "It does not prove Python retirement." in summary["non_claims"]
    assert "pending-state truth" in summary["conclusion"]


def test_approval_review_closure_current_rejects_missing_route_owner_truth():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["route_owner_readiness_audit_ready"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["route_owner_approval_current_ready"] is False
    assert summary["checks"]["approval_review_dependency_chain_ready"] is False
    assert summary["approval_review_closure_signoff"]["ready"] is False


def test_approval_review_closure_current_rejects_missing_storage_truth():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["storage_approval_readiness_audit_ready"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["storage_approval_current_ready"] is False
    assert summary["checks"]["approval_review_dependency_chain_ready"] is False


def test_approval_review_closure_current_rejects_missing_blocker_truth():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["approval_review_blocker_truth_ready"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["approval_review_blocker_truth_ready"] is False
    assert summary["checks"]["approval_review_nonclaims_preserved"] is False
