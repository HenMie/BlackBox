from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "materialize_backend_rust_storage_compatibility_current.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_storage_compatibility_current", SCRIPT_PATH
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _truth_summary(module):
    return module._build_truth_summary()


def test_storage_compatibility_current_materializes_compatibility_only():
    module = _load_module()

    summary = module.build_summary(truth_summary=_truth_summary(module))

    assert summary["summary_kind"] == "storage_compatibility_current"
    assert summary["current_binding_ready"] is True
    assert all(summary["checks"].values())
    assert summary["mixed_artifact_drill"] == {
        "ready": True,
        "evidence_ref": "docs/backend-rust/storage-mixed-old-new-artifact-drill-20260331.md",
    }
    assert summary["python_rollback_visibility"] == {
        "ready": True,
        "evidence_ref": "docs/backend-rust/storage-mixed-old-new-artifact-drill-20260331.md",
    }
    assert summary["python_cleanup_boundary"] == {
        "ready": True,
        "evidence_ref": "docs/backend-rust/storage-mixed-old-new-artifact-drill-20260331.md",
        "cleanup_owner": "Python",
    }
    assert summary["stop_line"] == {
        "storage_mixed_drill_ready": True,
        "storage_migration_adr_ready": True,
        "route_owner_approval_packet_ready": True,
        "storage_compatibility_truth_ready": True,
    }
    assert "It does not prove storage/artifact ownership handoff." in summary["non_claims"]
    assert "It does not prove Python retirement." in summary["non_claims"]
    assert "compatibility-only" in summary["conclusion"]


def test_storage_compatibility_current_rejects_missing_mixed_drill_truth():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["storage_mixed_drill_ready"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["storage_mixed_drill_ready"] is False
    assert summary["mixed_artifact_drill"]["ready"] is False
    assert summary["mixed_artifact_drill"]["evidence_ref"] == ""


def test_storage_compatibility_current_rejects_missing_approval_packet():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["route_owner_approval_packet_ready"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["route_owner_approval_packet_ready"] is False
    assert summary["checks"]["python_cleanup_boundary_bound"] is False
    assert summary["python_cleanup_boundary"]["cleanup_owner"] == ""


def test_storage_compatibility_current_rejects_missing_truth_summary():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["storage_compatibility_truth_ready"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["truth_summary_ready"] is False
    assert summary["checks"]["storage_compatibility_dependency_chain_ready"] is False
