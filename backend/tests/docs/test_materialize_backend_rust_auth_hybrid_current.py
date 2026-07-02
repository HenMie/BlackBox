from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "materialize_backend_rust_auth_hybrid_current.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_auth_hybrid_current", SCRIPT_PATH
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _truth_summary(module):
    return module._build_truth_summary()


def test_auth_retirement_current_materializes_rust_owned_auth_without_python_rollback():
    module = _load_module()

    summary = module.build_summary(truth_summary=_truth_summary(module))

    assert summary["summary_kind"] == "auth_retirement_current"
    assert summary["current_binding_ready"] is True
    assert all(summary["checks"].values())
    assert summary["auth_route_family"]["ready"] is True
    assert summary["python_rollback_removed"]["ready"] is True
    assert summary["auth_review_signoff"]["ready"] is True
    assert summary["stop_line"] == {
        "auth_retirement_ready": True,
        "auth_route_family_owner_transfer_ready": True,
        "auth_python_rollback_removed_ready": True,
        "auth_review_signoff_ready": True,
    }
    assert "It does not prove broad public /api cutover." in summary["non_claims"]
    assert "It does not prove non-auth Python router retirement." in summary["non_claims"]
    assert "It does not prove approval/review closure." in summary["non_claims"]
    assert "no longer mounts auth.router" in summary["conclusion"]


def test_auth_hybrid_current_rejects_missing_gateway_boundary():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["checks"]["gateway_auth_boundary_present"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["gateway_auth_boundary_present"] is False
    assert summary["checks"]["auth_route_family_owner_transfer_ready"] is False
    assert summary["auth_route_family"]["ready"] is False


def test_auth_retirement_current_rejects_mounted_python_auth_rollback_target():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["checks"]["python_auth_router_unmounted"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["python_auth_router_unmounted"] is False
    assert summary["checks"]["auth_python_rollback_removed_ready"] is False
    assert summary["python_rollback_removed"]["ready"] is False


def test_auth_hybrid_current_rejects_missing_review_packet():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["checks"]["verification_evidence_records_auth_retirement_current"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["verification_evidence_records_auth_retirement_current"] is False
    assert summary["checks"]["auth_review_packet_current_ready"] is False
    assert summary["auth_review_signoff"]["ready"] is False


def test_auth_retirement_current_rejects_missing_broad_api_default_boundary():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["checks"]["verification_doc_records_no_python_auth_rollback"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["verification_doc_records_no_python_auth_rollback"] is False
    assert summary["checks"]["auth_python_rollback_removed_ready"] is False
    assert summary["python_rollback_removed"]["ready"] is False


def test_auth_retirement_current_rejects_missing_runbook_current_truth():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["checks"]["runbook_records_no_python_auth_rollback"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["runbook_records_no_python_auth_rollback"] is False
    assert summary["checks"]["auth_python_rollback_removed_ready"] is False
    assert summary["python_rollback_removed"]["ready"] is False


def test_auth_retirement_current_rejects_missing_truth_nonclaims():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["non_claims"] = ["It does not prove broad public /api cutover."]

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["auth_retirement_nonclaims_preserved"] is False
