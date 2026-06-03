from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "materialize_backend_rust_backup_public_helper_current.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_backup_public_helper_current", SCRIPT_PATH
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _truth_summary(module):
    return module._build_truth_summary()


def test_backup_public_helper_current_materializes_helper_only_boundary():
    module = _load_module()

    summary = module.build_summary(truth_summary=_truth_summary(module))

    assert summary["summary_kind"] == "backup_public_helper_current"
    assert summary["current_binding_ready"] is True
    assert all(summary["checks"].values())
    assert summary["helper_materializers"]["ready"] is True
    assert summary["route_owner_boundary"]["ready"] is True
    assert summary["write_runtime_storage_boundary"]["ready"] is True
    assert summary["stop_line"] == {
        "backup_public_helper_truth_ready": True,
        "backup_public_read_gateway_ready": True,
        "write_runtime_storage_boundaries_preserved": True,
    }
    assert (
        "It does not prove backup/export/restore write ownership handoff."
        in summary["non_claims"]
    )
    assert "public-read GET gateway capability separate" in summary["conclusion"]


def test_backup_public_helper_current_rejects_missing_router_truth():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["backup_router_ready"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["backup_router_ready"] is False
    assert summary["checks"]["helper_materializers_current_ready"] is False
    assert summary["helper_materializers"]["ready"] is False


def test_backup_public_helper_current_rejects_missing_route_owner_boundary():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["route_owner_manifest_ready"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["route_owner_manifest_ready"] is False
    assert summary["checks"]["route_owner_boundary_current_ready"] is False
    assert summary["checks"]["write_runtime_storage_boundary_ready"] is False
    assert summary["route_owner_boundary"]["ready"] is False


def test_backup_public_helper_current_rejects_missing_phase5_boundary():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["phase5_blockers_ready"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["phase5_blockers_ready"] is False
    assert summary["checks"]["backup_public_read_gateway_ready"] is False
    assert summary["checks"]["write_runtime_storage_boundaries_preserved"] is False
    assert summary["write_runtime_storage_boundary"]["ready"] is False


def test_backup_public_helper_current_rejects_missing_nonclaims_truth():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["backup_public_helper_truth_ready"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["backup_public_helper_truth_ready"] is False
    assert summary["checks"]["backup_public_helper_dependency_chain_ready"] is False
    assert summary["checks"]["backup_public_helper_nonclaims_preserved"] is False
