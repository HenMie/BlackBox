from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "materialize_backend_rust_backup_creation_cron_current.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_backup_creation_cron_current", SCRIPT_PATH
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _truth_summary(module, **overrides):
    summary = module._build_truth_summary()
    summary.update(overrides)
    return summary


def test_backup_creation_cron_current_materializes_rust_candidate_packet():
    module = _load_module()

    summary = module.build_summary(truth_summary=_truth_summary(module))

    assert summary["summary_kind"] == "backup_creation_cron_owner_current"
    assert summary["current_binding_ready"] is True
    assert summary["backup_creation_cron_current_ready"] is True
    assert summary["rust_candidate_backup_start"]["ready"] is True
    assert summary["python_backup_cron_gate"]["ready"] is True
    assert summary["scheduler_lease_dispatch_plan"]["ready"] is True
    assert summary["backup_cron_scheduler_runtime_unit"]["ready"] is True
    assert summary["checks"]["backup_creation_cron_owner_truth_ready"] is True
    assert summary["checks"]["rust_candidate_backup_start_current_ready"] is True
    assert summary["checks"]["python_backup_cron_gate_current_ready"] is True
    assert summary["checks"]["scheduler_lease_dispatch_plan_current_ready"] is True
    assert summary["checks"]["backup_cron_scheduler_runtime_unit_ready"] is True
    assert summary["checks"]["backup_creation_cron_dependency_chain_ready"] is True
    assert summary["checks"]["backup_creation_cron_nonclaims_preserved"] is True
    assert summary["stop_line"] == {
        "backup_creation_cron_owner_truth_ready": True,
        "backup_cron_schedule_ready": True,
        "scheduler_owner_flip_guard_ready": True,
        "backup_cron_scheduler_runtime_ready": True,
        "backup_cron_scheduler_runtime_deploy_unit_ready": True,
        "backup_creation_cron_current_ready": True,
        "runtime_scheduler_handoff_ready": False,
        "backup_runtime_migration_ready": False,
        "backup_artifact_ownership_handoff_ready": False,
        "scheduler_owner_transfer_ready": False,
        "old_emitter_shutdown_ready": False,
        "storage_artifact_handoff_ready": False,
        "broad_api_cutover_ready": False,
        "phase5_decommission_ready": False,
        "python_retirement_ready": False,
    }
    assert "candidate backup-start delegation" in summary["conclusion"]
    assert "gated persistent Rust backup-cron scheduler" in summary["conclusion"]
    assert "not prove old-emitter shutdown" in " ".join(summary["non_claims"])


def test_backup_creation_cron_current_rejects_missing_candidate_start_evidence():
    module = _load_module()
    truth = copy.deepcopy(module._build_truth_summary())
    truth["checks"]["backup_service"][
        "backup_cron_task_keeps_python_scheduler_wiring_but_delegates_producer_on_candidate_write"
    ] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["rust_candidate_backup_start_current_ready"] is False
    assert summary["checks"]["backup_creation_cron_current_ready"] is False


def test_backup_creation_cron_current_rejects_missing_dependency_chain():
    module = _load_module()
    truth = copy.deepcopy(module._build_truth_summary())
    truth["stop_line"]["backup_cron_schedule_ready"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["backup_creation_cron_dependency_chain_ready"] is False
    assert summary["checks"]["backup_creation_cron_current_ready"] is False



def test_backup_creation_cron_current_rejects_missing_runtime_unit_evidence():
    module = _load_module()
    truth = copy.deepcopy(module._build_truth_summary())
    truth["stop_line"]["backup_cron_scheduler_runtime_ready"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["backup_cron_scheduler_runtime_unit_ready"] is False
    assert summary["backup_cron_scheduler_runtime_unit"]["ready"] is False
    assert summary["checks"]["backup_creation_cron_current_ready"] is False

def test_backup_creation_cron_current_rejects_nonclaim_regression():
    module = _load_module()
    truth = copy.deepcopy(module._build_truth_summary())

    summary = module.build_summary(
        truth_summary=truth,
        non_claims=["It does not prove Python retirement."],
    )

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["backup_creation_cron_nonclaims_preserved"] is False
    assert summary["checks"]["backup_creation_cron_current_ready"] is False

