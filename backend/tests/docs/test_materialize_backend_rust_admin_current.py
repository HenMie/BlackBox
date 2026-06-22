from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "materialize_backend_rust_admin_current.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_admin_current", SCRIPT_PATH
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _truth_summary(module):
    return module._build_truth_summary()


def test_admin_current_materializes_gateway_sidecar_boundary_only():
    module = _load_module()

    summary = module.build_summary(truth_summary=_truth_summary(module))

    assert summary["summary_kind"] == "admin_current"
    assert summary["current_binding_ready"] is True
    assert all(summary["checks"].values())
    assert summary["admin_gateway_exception"]["ready"] is True
    assert summary["admin_sidecar_boundary"]["ready"] is True
    assert summary["cleanup_runtime_boundary"]["ready"] is True
    assert summary["stop_line"] == {
        "admin_owner_truth_ready": True,
        "broad_api_default_unchanged": True,
        "cleanup_runtime_fallback_preserved": True,
        "admin_python_rollback_unmounted": True,
    }
    assert "It does not prove broad Rust admin runtime transfer beyond maintenance cleanup." in summary[
        "non_claims"
    ]
    assert "no mounted Python admin rollback target" in summary["conclusion"]


def test_admin_current_rejects_missing_gateway_exception():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["nginx_gateway_ready"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["nginx_gateway_ready"] is False
    assert summary["checks"]["broad_api_default_unchanged"] is False
    assert summary["admin_gateway_exception"]["ready"] is False


def test_admin_current_rejects_missing_sidecar_boundary():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["rust_admin_sidecars_ready"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["rust_admin_sidecars_ready"] is False
    assert summary["admin_sidecar_boundary"]["ready"] is False


def test_admin_current_rejects_missing_cleanup_fallback_boundary():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["services_ready"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["cleanup_runtime_fallback_preserved"] is False
    assert summary["cleanup_runtime_boundary"]["ready"] is False


def test_admin_current_rejects_missing_unmounted_python_admin_rollback_target():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["routers_ready"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["admin_python_rollback_unmounted"] is False
    assert summary["checks"]["admin_dependency_chain_ready"] is False
