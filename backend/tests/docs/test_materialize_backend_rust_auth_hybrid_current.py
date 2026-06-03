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


def test_auth_hybrid_current_materializes_narrow_gateway_boundary_only():
    module = _load_module()

    summary = module.build_summary(truth_summary=_truth_summary(module))

    assert summary["summary_kind"] == "auth_hybrid_current"
    assert summary["current_binding_ready"] is True
    assert all(summary["checks"].values())
    assert summary["auth_gateway_boundary"]["ready"] is True
    assert summary["auth_python_rollback_target"]["ready"] is True
    assert summary["auth_review_packet"]["ready"] is True
    assert summary["stop_line"] == {
        "auth_hybrid_truth_ready": True,
        "broad_api_default_unchanged": True,
        "auth_python_rollback_target_ready": True,
    }
    assert "It does not prove broad public /api cutover." in summary["non_claims"]
    assert "It does not prove auth retirement." in summary["non_claims"]
    assert "It does not prove live approver sign-off." in summary["non_claims"]
    assert "AUTH_API_UPSTREAM is separate from DEFAULT_API_UPSTREAM" in summary["conclusion"]


def test_auth_hybrid_current_rejects_missing_gateway_boundary():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["gateway_auth_boundary_present"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["gateway_auth_boundary_present"] is False
    assert summary["checks"]["auth_gateway_boundary_current_ready"] is False
    assert summary["checks"]["broad_api_default_unchanged"] is False
    assert summary["auth_gateway_boundary"]["ready"] is False


def test_auth_hybrid_current_rejects_missing_python_rollback_target():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["runbook_auth_rollback_present"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["runbook_auth_rollback_present"] is False
    assert summary["checks"]["auth_python_rollback_current_ready"] is False
    assert summary["checks"]["auth_python_rollback_target_ready"] is False
    assert summary["auth_python_rollback_target"]["ready"] is False


def test_auth_hybrid_current_rejects_missing_review_packet():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["verification_doc_boundary_present"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["verification_doc_boundary_present"] is False
    assert summary["checks"]["auth_review_packet_current_ready"] is False
    assert summary["auth_review_packet"]["ready"] is False


def test_auth_hybrid_current_rejects_missing_truth_nonclaims():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["auth_hybrid_truth_audit_ready"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["auth_hybrid_truth_ready"] is False
    assert summary["checks"]["auth_hybrid_dependency_chain_ready"] is False
    assert summary["checks"]["auth_hybrid_nonclaims_preserved"] is False
