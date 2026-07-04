from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "materialize_backend_rust_backup_public_read_current.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_backup_public_read_current", SCRIPT_PATH
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _truth_summary(module):
    return module._build_truth_summary()


def test_backup_public_read_current_materializes_read_boundary_only():
    module = _load_module()

    summary = module.build_summary(truth_summary=_truth_summary(module))

    assert summary["summary_kind"] == "backup_public_read_current"
    assert summary["current_binding_ready"] is True
    assert all(summary["checks"].values())
    assert summary["gateway_boundary"]["ready"] is True
    assert summary["no_mounted_public_ingress_rollback"]["ready"] is True
    assert summary["opt_in_smoke"]["ready"] is True
    assert summary["stop_line"] == {
        "backup_public_read_hybrid_truth_ready": True,
        "broad_api_default_unchanged": True,
        "write_download_storage_boundaries_preserved": True,
    }
    assert "It does not prove restore/import runtime closeout." in summary["non_claims"]
    assert "BACKUP_READ_API_UPSTREAM GET family" in summary["conclusion"]


def test_backup_public_read_current_rejects_missing_gateway_boundary():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["gateway_backup_public_read_boundary_present"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["gateway_backup_public_read_boundary_present"] is False
    assert summary["checks"]["gateway_boundary_current_ready"] is False
    assert summary["checks"]["broad_api_default_unchanged"] is False
    assert summary["gateway_boundary"]["ready"] is False


def test_backup_public_read_current_rejects_missing_no_mounted_ingress_rollback_boundary():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["runbook_backup_public_read_rollback_present"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["runbook_backup_public_read_rollback_present"] is False
    assert summary["checks"]["no_mounted_public_ingress_rollback_current_ready"] is False
    assert summary["no_mounted_public_ingress_rollback"]["ready"] is False


def test_backup_public_read_current_rejects_missing_smoke_contract():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["opt_in_smoke_ready"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["opt_in_smoke_ready"] is False
    assert summary["checks"]["opt_in_smoke_current_ready"] is False
    assert summary["opt_in_smoke"]["ready"] is False


def test_backup_public_read_current_rejects_missing_boundary_docs():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["verification_evidence_ready"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["verification_evidence_ready"] is False
    assert summary["checks"]["write_download_storage_boundaries_preserved"] is False
    assert summary["checks"]["backup_public_read_dependency_chain_ready"] is False
