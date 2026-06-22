from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "materialize_backend_rust_phase_d_table_fill_all_current.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_phase_d_table_fill_all_current", SCRIPT_PATH
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_phase_d_table_fill_all_current_materializes_rust_default_evidence():
    module = _load_module()

    summary = module.build_summary(
        table_fill_prep_summary=module._build_phase_d_table_fill_prep_summary(),
        runtime_prep_summary=module._build_phase_d_runtime_prep_summary(),
    )

    assert summary["summary_kind"] == "phase_d_table_fill_all_current"
    assert summary["current_binding_ready"] is True
    assert summary["phase_d_table_fill_all_current_ready"] is True
    assert all(summary["checks"].values())
    assert summary["table_fill_runtime_design_evidence"]["ready"] is True
    assert summary["table_mutation_audit_evidence"]["ready"] is True
    assert summary["all_dependency_evidence"]["ready"] is True
    assert summary["queue_shutdown_rollback_evidence"]["ready"] is True
    assert summary["owner_flip_prerequisites"] == {
        "rust_table_fill_runtime_ready": True,
        "rust_mutation_audit_parity_ready": True,
        "rust_finalize_followup_ready": True,
        "all_mode_dependency_ready": True,
        "python_old_emitter_shutdown_proven": True,
        "queue_partition_observed": True,
        "no_dual_consumer_observed": True,
        "in_flight_rollback_policy_recorded": True,
        "rollback_target_verified": True,
        "rust_owner_flip_allowed": True,
    }
    assert summary["stop_line"] == {
        "phase_d_table_fill_all_prep_truth_ready": True,
        "memory_rebuild_phase_c_truth_ready": True,
        "runtime_scheduler_handoff_ready": False,
        "table_fill_all_runtime_handoff_ready": True,
        "broad_public_memory_cutover_ready": False,
        "storage_artifact_handoff_ready": False,
        "python_retirement_ready": False,
    }
    assert "not Python retirement" in summary["non_claims"]
    assert "PYTHON_MEMORY_REBUILD_WORKER_ENABLED now defaults off" in summary["conclusion"]


def test_phase_d_table_fill_all_current_rejects_missing_runtime_prep():
    module = _load_module()
    runtime = copy.deepcopy(module._build_phase_d_runtime_prep_summary())
    runtime["stop_line"][
        "phase_d_memory_rebuild_table_fill_all_runtime_prep_truth_ready"
    ] = False

    summary = module.build_summary(
        table_fill_prep_summary=module._build_phase_d_table_fill_prep_summary(),
        runtime_prep_summary=runtime,
    )

    assert summary["current_binding_ready"] is False
    assert summary["checks"][
        "phase_d_memory_rebuild_table_fill_all_runtime_prep_truth_ready"
    ] is False
    assert summary["table_fill_runtime_design_evidence"]["ready"] is False
    assert summary["owner_flip_prerequisites"]["rust_owner_flip_allowed"] is False


def test_phase_d_table_fill_all_current_rejects_owner_flip_overclaim():
    module = _load_module()
    runtime = copy.deepcopy(module._build_phase_d_runtime_prep_summary())
    runtime["stop_line"]["owner_flip_guard_source_ready"] = False

    summary = module.build_summary(
        table_fill_prep_summary=module._build_phase_d_table_fill_prep_summary(),
        runtime_prep_summary=runtime,
    )

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["queue_shutdown_rollback_evidence_ready"] is False
    assert summary["queue_shutdown_rollback_evidence"]["ready"] is False
    assert summary["stop_line"]["table_fill_all_runtime_handoff_ready"] is True
    assert summary["owner_flip_prerequisites"]["rust_owner_flip_allowed"] is False
