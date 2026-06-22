from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "materialize_backend_rust_table_fill_auto_fill_current.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_table_fill_auto_fill_current", SCRIPT_PATH
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _truth_summary(module):
    return module._build_truth_summary()


def test_table_fill_auto_fill_current_materializes_python_owner_boundary():
    module = _load_module()

    summary = module.build_summary(truth_summary=_truth_summary(module))

    assert summary["summary_kind"] == "table_fill_auto_fill_owner_current"
    assert summary["current_binding_ready"] is True
    assert all(summary["checks"].values())
    assert summary["rust_text_generate"]["ready"] is True
    assert summary["rust_due_auto_fill_foundation"]["ready"] is True
    assert summary["python_apply_owner"]["ready"] is True
    assert summary["python_auto_fill_followup"]["ready"] is True
    assert summary["stop_line"] == {
        "table_fill_auto_fill_owner_truth_ready": True,
        "rust_due_auto_fill_foundation_ready": True,
        "route_owner_manifest_ready": True,
        "memory_rebuild_phase_c_blockers_ready": True,
        "phase5_blockers_ready": True,
    }
    assert (
        "It does not prove broad Rust table-fill application migration outside the Rust memory-writeback due-case finalize path."
        in summary["non_claims"]
    )
    assert (
        "It does not prove broad memory_rebuild table_fill/all runtime migration beyond the already Rust-owned explicit rebuild lane."
        in summary["non_claims"]
    )
    assert "It does not prove Python retirement." in summary["non_claims"]
    assert "Rust owns" in summary["conclusion"]
    assert "Python memory_writeback_finalize_task is opt-in rollback compatibility" in summary[
        "rust_due_auto_fill_foundation"
    ]["evidence_scope"]


def test_table_fill_auto_fill_current_rejects_missing_writeback_truth():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["writeback_service_ready"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["writeback_service_ready"] is False
    assert summary["checks"]["python_auto_fill_followup_current_ready"] is False
    assert summary["python_auto_fill_followup"]["ready"] is False


def test_table_fill_auto_fill_current_rejects_missing_phase5_boundary():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["phase5_blockers_ready"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["phase5_blockers_ready"] is False
    assert summary["checks"]["table_fill_auto_fill_dependency_chain_ready"] is False


def test_table_fill_auto_fill_current_rejects_missing_rust_foundation():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["rust_due_auto_fill_foundation_ready"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["rust_due_auto_fill_foundation_ready"] is False
    assert summary["checks"]["rust_due_auto_fill_foundation_current_ready"] is False
    assert summary["rust_due_auto_fill_foundation"]["ready"] is False


def test_table_fill_auto_fill_current_rejects_missing_owner_truth():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["table_fill_auto_fill_owner_truth_ready"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["table_fill_auto_fill_owner_truth_ready"] is False
    assert summary["checks"]["table_fill_auto_fill_nonclaims_preserved"] is False
