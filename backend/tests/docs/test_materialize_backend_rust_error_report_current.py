from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "materialize_backend_rust_error_report_current.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_error_report_current", SCRIPT_PATH
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _truth_summary(module):
    return module._build_truth_summary()


def test_error_report_current_materializes_exact_create_exception_only():
    module = _load_module()

    summary = module.build_summary(truth_summary=_truth_summary(module))

    assert summary["summary_kind"] == "error_report_current"
    assert summary["current_binding_ready"] is True
    assert all(summary["checks"].values())
    assert summary["exact_create_exception"]["ready"] is True
    assert summary["route_family_boundary"]["ready"] is True
    assert summary["cleanup_boundary"]["ready"] is True
    assert summary["stop_line"] == {
        "error_report_contract_truth_ready": True,
        "broad_api_default_unchanged": True,
        "python_cleanup_boundary_preserved": True,
    }
    assert "It does not prove long-tail CRUD cutover." in summary["non_claims"]
    assert (
        "It does not prove admin/error-log cleanup worker ownership transfer."
        in summary["non_claims"]
    )
    assert "candidate_write with cutover_ready=false" in summary["conclusion"]
    assert "cleanup remains a boundary marker" in summary["conclusion"]


def test_error_report_current_rejects_missing_contract_truth():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["error_report_contract_truth_ready"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["error_report_contract_truth_ready"] is False
    assert summary["checks"]["error_report_dependency_chain_ready"] is False
    assert summary["checks"]["error_report_nonclaims_preserved"] is False


def test_error_report_current_rejects_missing_route_boundary():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["route_family_boundary_ready"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["route_family_boundary_ready"] is False
    assert summary["checks"]["broad_api_default_unchanged"] is False
    assert summary["route_family_boundary"]["ready"] is False


def test_error_report_current_rejects_missing_cleanup_boundary():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["python_frontend_create_reference_ready"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["python_frontend_create_reference_ready"] is False
    assert summary["checks"]["cleanup_boundary_current_ready"] is False
    assert summary["checks"]["python_cleanup_boundary_preserved"] is False
    assert summary["cleanup_boundary"]["ready"] is False
