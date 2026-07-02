from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT
    / "scripts"
    / "materialize_backend_rust_memory_rebuild_table_fill_owner_flip_current.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_memory_rebuild_table_fill_owner_flip_current",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _summary(module, **overrides):
    kwargs = {
        "phase_d_current_summary": module._build_phase_d_current_summary(),
        "runtime_job_truth_summary": module._build_runtime_job_truth_summary(),
        "table_fill_handoff_evidence_rs": module._read(
            module.TABLE_FILL_HANDOFF_EVIDENCE_RS
        ),
        "owner_flip_guard_rs": module._read(module.OWNER_FLIP_GUARD_RS),
        "queue_partition_plan_rs": module._read(module.QUEUE_PARTITION_PLAN_RS),
        "runtime_start_gate_rs": module._read(module.RUNTIME_START_GATE_RS),
        "backend_config": module._read(module.BACKEND_CONFIG),
        "memory_rebuild_service": module._read(module.MEMORY_REBUILD_SERVICE),
    }
    kwargs.update(overrides)
    return module.build_summary(**kwargs)


def test_owner_flip_current_materializes_rust_default_packet():
    module = _load_module()

    summary = _summary(module)

    assert summary["summary_kind"] == "memory_rebuild_table_fill_owner_flip_current"
    assert summary["current_binding_ready"] is True
    assert summary["memory_rebuild_table_fill_owner_flip_current_ready"] is True
    assert all(summary["checks"].values())
    assert summary["stop_line"] == {
        "PYTHON_MEMORY_REBUILD_WORKER_ENABLED_default_off": True,
        "memory_rebuild_table_fill_handoff_packet_bound": True,
        "rust_owner_flip_allowed": True,
        "table_fill_all_runtime_handoff_ready": True,
        "runtime_scheduler_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "python_retirement_ready": False,
    }
    assert set(summary["owner_flip_modes"]) == {"table_fill", "all"}
    for mode, packet in summary["owner_flip_modes"].items():
        assert packet["rust_table_fill_runtime_ready"] is True
        assert packet["rust_finalize_followup_ready"] is True
        assert packet["all_mode_dependency_ready"] is True
        assert packet["python_old_emitter_shutdown_proven"] is True
        assert packet["queue_partition_observed"] is True
        assert packet["no_dual_consumer_observed"] is True
        assert packet["in_flight_rollback_policy_shape_ready"] is True
        assert packet["in_flight_rollback_execution_proven"] is True
        assert packet["rollback_target_shape_ready"] is True
        assert packet["rollback_target_verified"] is True
        assert packet["rust_owner_flip_allowed"] is True
        assert packet["missing_live_evidence"] == []
        assert packet["future_rust_queue"].startswith("rust-memory-rebuild")
        assert mode in packet["current_owner"]
    assert all(
        row["observable"] is True and row["current_proven"] is True
        for row in summary["live_evidence_interfaces"].values()
    )
    assert "PYTHON_MEMORY_REBUILD_WORKER_ENABLED is now rollback-only" in summary[
        "conclusion"
    ]
    assert "not Python retirement" in summary["non_claims"]


def test_owner_flip_current_rejects_missing_phase_d_current_binding():
    module = _load_module()
    phase = copy.deepcopy(module._build_phase_d_current_summary())
    phase["current_binding_ready"] = False

    summary = _summary(module, phase_d_current_summary=phase)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["phase_d_table_fill_all_current_ready"] is False
    assert summary["stop_line"]["rust_owner_flip_allowed"] is False
    assert summary["owner_flip_modes"]["table_fill"]["rust_owner_flip_allowed"] is False


def test_owner_flip_current_rejects_python_gate_default_on_regression():
    module = _load_module()
    backend_config = module._read(module.BACKEND_CONFIG).replace(
        "PYTHON_MEMORY_REBUILD_WORKER_ENABLED: bool = False",
        "PYTHON_MEMORY_REBUILD_WORKER_ENABLED: bool = True",
    )

    summary = _summary(module, backend_config=backend_config)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["python_residual_gate_source_ready"] is False
    assert summary["checks"]["python_table_fill_all_gate_default_off_ready"] is False
    assert summary["stop_line"]["rust_owner_flip_allowed"] is False


def test_owner_flip_current_rejects_memory_rebuild_emitter_default_on_regression():
    module = _load_module()
    backend_config = module._read(module.BACKEND_CONFIG).replace(
        "PYTHON_MEMORY_REBUILD_EMITTER_ENABLED: bool = False",
        "PYTHON_MEMORY_REBUILD_EMITTER_ENABLED: bool = True",
    )

    summary = _summary(module, backend_config=backend_config)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["python_residual_gate_source_ready"] is False
    assert summary["checks"]["python_memory_rebuild_emitter_gate_source_ready"] is False
    assert summary["stop_line"]["rust_owner_flip_allowed"] is False


def test_owner_flip_current_rejects_phase_runtime_handoff_regression():
    module = _load_module()
    phase = copy.deepcopy(module._build_phase_d_current_summary())
    phase["owner_flip_prerequisites"]["rust_table_fill_runtime_ready"] = False
    phase["owner_flip_prerequisites"]["rust_owner_flip_allowed"] = False

    summary = _summary(module, phase_d_current_summary=phase)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["rust_table_fill_runtime_evidence_ready"] is False
    assert summary["stop_line"]["table_fill_all_runtime_handoff_ready"] is True
    assert summary["stop_line"]["rust_owner_flip_allowed"] is False


def test_owner_flip_current_rejects_missing_handoff_evidence_contract():
    module = _load_module()
    runtime_truth = copy.deepcopy(module._build_runtime_job_truth_summary())
    runtime_truth["stop_line"]["memory_rebuild_table_fill_handoff_evidence_ready"] = False

    summary = _summary(module, runtime_job_truth_summary=runtime_truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"][
        "memory_rebuild_table_fill_handoff_evidence_contract_ready"
    ] is False
    assert summary["owner_flip_modes"]["table_fill"][
        "in_flight_rollback_policy_shape_ready"
    ] is False
    assert summary["stop_line"]["rust_owner_flip_allowed"] is False
