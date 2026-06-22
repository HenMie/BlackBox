from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "materialize_backend_rust_runtime_job_queue_handoff_current.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_runtime_job_queue_handoff_current", SCRIPT_PATH
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _truth_summary(module):
    return module._build_truth_summary()


def test_runtime_job_queue_handoff_current_materializes_blocked_boundary():
    module = _load_module()

    summary = module.build_summary(truth_summary=_truth_summary(module))

    assert summary["summary_kind"] == "runtime_job_queue_handoff_current"
    assert summary["current_binding_ready"] is True
    assert summary["checks"]["source_chain_ready"] is True
    assert summary["checks"]["scoped_old_consumer_shutdown_ready"] is True
    assert summary["checks"]["scoped_queue_drain_evidence_ready"] is True
    assert summary["checks"]["scoped_no_dual_consumer_ready"] is True
    assert summary["checks"]["scoped_rollback_evidence_ready"] is True
    assert summary["checks"]["runtime_job_queue_handoff_still_blocked"] is True
    assert set(summary["runtime_domains"]) == set(
        module.EXPECTED_RUNTIME_JOB_QUEUE_DOMAINS
    )
    assert summary["runtime_domains"]["maintenance_error_log_cleanup"]["ready"] is True
    assert summary["runtime_domains"]["maintenance_error_log_cleanup"]["evidence_ref"]
    assert summary["runtime_domains"]["memory_writeback_execute"]["ready"] is True
    assert summary["runtime_domains"]["memory_writeback_execute"]["evidence_ref"]
    assert "default-disabled opt-in rollback" in summary["runtime_domains"][
        "memory_writeback_execute"
    ]["blocker_ref"]
    assert summary["runtime_domains"]["memory_writeback_finalize"]["ready"] is True
    assert summary["runtime_domains"]["memory_writeback_finalize"]["evidence_ref"]
    assert "default-disabled opt-in rollback compatibility" in summary[
        "runtime_domains"
    ]["memory_writeback_finalize"]["blocker_ref"]
    assert summary["runtime_domains"]["memory_rebuild_vectors"]["ready"] is True
    assert (
        summary["runtime_domains"]["memory_rebuild_vectors"]["evidence_ref"]
        == "runtime-job-queue/memory-rebuild-vectors-rust-default"
    )
    assert "table_fill/all now has its own Rust-owned default lane" in summary["runtime_domains"][
        "memory_rebuild_vectors"
    ]["blocker_ref"]
    assert summary["runtime_domains"]["memory_rebuild_table_fill_all"]["ready"] is True
    assert (
        summary["runtime_domains"]["memory_rebuild_table_fill_all"]["evidence_ref"]
        == "runtime-job-queue/memory-rebuild-table-fill-all-rust-default"
    )
    assert "default-disabled opt-in rollback compatibility" in summary[
        "runtime_domains"
    ]["memory_rebuild_table_fill_all"]["blocker_ref"]
    assert summary["runtime_domains"]["backup_artifact_execute"]["ready"] is True
    assert (
        summary["runtime_domains"]["backup_artifact_execute"]["evidence_ref"]
        == "runtime-job-queue/backup-artifact-rust-default"
    )
    assert "default-disabled opt-in rollback compatibility" in summary[
        "runtime_domains"
    ]["backup_artifact_execute"]["blocker_ref"]
    assert summary["runtime_domains"]["export_artifact_execute"]["ready"] is True
    assert (
        summary["runtime_domains"]["export_artifact_execute"]["evidence_ref"]
        == "runtime-job-queue/export-artifact-rust-default"
    )
    assert "default-disabled opt-in rollback compatibility" in summary[
        "runtime_domains"
    ]["export_artifact_execute"]["blocker_ref"]
    assert summary["runtime_domains"]["restore_artifact_execute"]["ready"] is True
    assert (
        summary["runtime_domains"]["restore_artifact_execute"]["evidence_ref"]
        == "runtime-job-queue/restore-artifact-rust-default"
    )
    assert "Rust restore-worker owns default restore artifact execution" in summary[
        "runtime_domains"
    ]["restore_artifact_execute"]["blocker_ref"]
    assert summary["runtime_domains"]["moments_publish_ai_reply"]["ready"] is True
    assert (
        summary["runtime_domains"]["moments_publish_ai_reply"]["evidence_ref"]
        == "runtime-job-queue/moments-worker-closeout-readiness-bound"
    )
    assert "source-bound closeout execution for moment_publish" in summary["runtime_domains"][
        "moments_publish_ai_reply"
    ]["blocker_ref"]
    assert "success ack is allowed only after closeout" in summary["runtime_domains"][
        "moments_publish_ai_reply"
    ]["blocker_ref"]
    assert "no-dual-consumer production proof" in summary["runtime_domains"][
        "moments_publish_ai_reply"
    ]["blocker_ref"]
    assert summary["runtime_domains"]["diary_generation"]["ready"] is True
    assert (
        summary["runtime_domains"]["diary_generation"]["evidence_ref"]
        == "runtime-job-queue/diary-worker-closeout-readiness-bound"
    )
    assert "source-bound closeout execution for diary_generation" in summary["runtime_domains"][
        "diary_generation"
    ]["blocker_ref"]
    assert "success ack is allowed only after closeout" in summary["runtime_domains"][
        "diary_generation"
    ]["blocker_ref"]
    assert "no-dual-consumer production proof" in summary["runtime_domains"][
        "diary_generation"
    ]["blocker_ref"]
    assert summary["checks"]["moments_diary_worker_execution_foundation_ready"] is True
    assert summary["checks"]["moments_diary_worker_closeout_readiness_bound"] is True
    assert all(
        row["ready"] is False
        for domain, row in summary["runtime_domains"].items()
        if domain
        not in {
            "maintenance_error_log_cleanup",
            "memory_writeback_execute",
            "memory_writeback_finalize",
            "memory_rebuild_vectors",
            "memory_rebuild_table_fill_all",
            "backup_artifact_execute",
            "export_artifact_execute",
            "restore_artifact_execute",
            "moments_publish_ai_reply",
            "diary_generation",
        }
    )
    assert summary["reliable_queue_production_integration"]["ready"] is False
    assert summary["scheduler_handoff"]["ready"] is False
    assert summary["scoped_python_old_consumers_shutdown"]["ready"] is True
    assert set(summary["scoped_python_old_consumers_shutdown"]["domains"]) == {
        "memory_writeback_execute",
        "memory_writeback_finalize",
        "memory_rebuild_vectors",
        "memory_rebuild_table_fill_all",
        "backup_artifact_execute",
        "export_artifact_execute",
        "restore_artifact_execute",
        "maintenance_error_log_cleanup",
    }
    assert summary["scoped_no_dual_consumer_evidence"]["ready"] is True
    assert set(summary["scoped_no_dual_consumer_evidence"]["domains"]) == {
        "memory_writeback_execute",
        "memory_writeback_finalize",
        "memory_rebuild_vectors",
        "memory_rebuild_table_fill_all",
        "backup_artifact_execute",
        "export_artifact_execute",
        "restore_artifact_execute",
        "maintenance_error_log_cleanup",
    }
    assert summary["scoped_no_dual_consumer_evidence"]["domains"][
        "memory_writeback_execute"
    ]["python_consumer_stopped_by_default"] is True
    assert summary["scoped_no_dual_consumer_evidence"]["domains"][
        "memory_writeback_finalize"
    ]["rust_consumer_identity"] == "rust memory-writeback-worker due auto-fill runtime"
    assert "cleanup_error_logs_task" in summary["scoped_no_dual_consumer_evidence"][
        "domains"
    ]["maintenance_error_log_cleanup"]["python_consumer_identity"]
    assert summary["scoped_no_dual_consumer_evidence"]["domains"][
        "memory_rebuild_vectors"
    ]["rust_consumer_identity"] == "rust memory-rebuild-worker vectors runtime"
    assert "memory_rebuild_task vectors branch" in summary[
        "scoped_no_dual_consumer_evidence"
    ]["domains"]["memory_rebuild_vectors"]["python_consumer_identity"]
    assert summary["scoped_no_dual_consumer_evidence"]["domains"][
        "backup_artifact_execute"
    ]["rust_consumer_identity"] == "rust backup-worker default runtime"
    assert "PYTHON_BACKUP_WORKER_ENABLED=true" in summary[
        "scoped_no_dual_consumer_evidence"
    ]["domains"]["backup_artifact_execute"]["python_consumer_identity"]
    assert summary["scoped_no_dual_consumer_evidence"]["domains"][
        "export_artifact_execute"
    ]["rust_consumer_identity"] == "rust export-worker default runtime"
    assert "PYTHON_EXPORT_WORKER_ENABLED=true" in summary[
        "scoped_no_dual_consumer_evidence"
    ]["domains"]["export_artifact_execute"]["python_consumer_identity"]
    assert summary["scoped_no_dual_consumer_evidence"]["domains"][
        "restore_artifact_execute"
    ]["rust_consumer_identity"] == "rust restore-worker default runtime"
    assert "PYTHON_RESTORE_WORKER_ENABLED=true" in summary[
        "scoped_no_dual_consumer_evidence"
    ]["domains"]["restore_artifact_execute"]["python_consumer_identity"]
    assert "memory_rebuild_table_fill_all" not in summary[
        "scoped_no_dual_consumer_evidence"
    ]["remaining_python_consumer_nonclaims"]
    assert summary["scoped_no_dual_consumer_evidence"]["domains"][
        "memory_rebuild_table_fill_all"
    ]["rust_consumer_identity"] == "rust memory-rebuild-worker table_fill/all runtime"
    assert "PYTHON_MEMORY_REBUILD_WORKER_ENABLED=true" in summary[
        "scoped_no_dual_consumer_evidence"
    ]["domains"]["memory_rebuild_table_fill_all"]["python_consumer_identity"]
    assert summary["scoped_queue_drain_evidence"]["ready"] is True
    assert set(summary["scoped_queue_drain_evidence"]["domains"]) == {
        "memory_writeback_execute",
        "memory_writeback_finalize",
        "memory_rebuild_vectors",
        "memory_rebuild_table_fill_all",
        "backup_artifact_execute",
        "export_artifact_execute",
        "restore_artifact_execute",
        "maintenance_error_log_cleanup",
    }
    for domain, row in summary["scoped_queue_drain_evidence"]["domains"].items():
        assert row["ready"] is True
        assert row["rust_ready_queue_depth"] == 0
        assert row["rust_processing_queue_depth"] == 0
        assert row["rust_processing_deadline_depth"] == 0
        assert row["rust_dead_letter_queue_depth_observed"] is True
        assert row["old_owner_domain_depth"] == 0
        assert row["old_owner_queue_name"] == "taskiq"
        assert row["expired_processing_requeue_checked"] is True
        assert "claim-cycle expired-processing requeue check" in row[
            "expired_processing_requeue_evidence"
        ]
        assert row["old_owner_domain_filter_evidence"]
        assert row["evidence_ref"].startswith("runtime-job-queue/")
        assert row[
            "typed_guard_ref"
        ] == "rust/crates/api-shell/src/worker_handoff_evidence.rs::materialize_worker_queue_drain_observation_from_reliable_queue"
    assert "backup_user_task" in summary["scoped_queue_drain_evidence"]["domains"][
        "backup_artifact_execute"
    ]["old_owner_domain_filter_evidence"]
    assert "memory_writeback_finalize_task" in summary[
        "scoped_queue_drain_evidence"
    ]["domains"]["memory_writeback_finalize"]["old_owner_domain_filter_evidence"]
    assert summary["scoped_rollback_evidence"]["ready"] is True
    assert set(summary["scoped_rollback_evidence"]["domains"]) == {
        "memory_writeback_execute",
        "memory_writeback_finalize",
        "memory_rebuild_vectors",
        "memory_rebuild_table_fill_all",
        "backup_artifact_execute",
        "export_artifact_execute",
        "restore_artifact_execute",
        "maintenance_error_log_cleanup",
    }
    assert summary["scoped_rollback_evidence"]["domains"][
        "memory_writeback_execute"
    ]["rollback_target"].startswith("Python TaskIQ memory_writeback_task")
    assert "due auto-fill finalize" in summary["scoped_rollback_evidence"]["domains"][
        "memory_writeback_finalize"
    ]["in_flight_rollback_policy"]
    assert "cleanup_error_logs_task" in summary["scoped_rollback_evidence"]["domains"][
        "maintenance_error_log_cleanup"
    ]["rollback_target"]
    assert "PYTHON_MEMORY_REBUILD_VECTORS_WORKER_ENABLED=true" in summary[
        "scoped_rollback_evidence"
    ]["domains"]["memory_rebuild_vectors"]["rollback_target"]
    assert "PYTHON_MEMORY_REBUILD_WORKER_ENABLED=true" in summary[
        "scoped_rollback_evidence"
    ]["domains"]["memory_rebuild_table_fill_all"]["rollback_target"]
    assert "PYTHON_BACKUP_WORKER_ENABLED=true" in summary[
        "scoped_rollback_evidence"
    ]["domains"]["backup_artifact_execute"]["rollback_target"]
    assert "PYTHON_EXPORT_WORKER_ENABLED=true" in summary[
        "scoped_rollback_evidence"
    ]["domains"]["export_artifact_execute"]["rollback_target"]
    assert "PYTHON_RESTORE_WORKER_ENABLED=true" in summary[
        "scoped_rollback_evidence"
    ]["domains"]["restore_artifact_execute"]["rollback_target"]
    assert summary["scoped_python_old_consumers_shutdown"]["domains"][
        "memory_writeback_execute"
    ]["gate"] == "PYTHON_MEMORY_WRITEBACK_WORKER_ENABLED"
    assert summary["scoped_python_old_consumers_shutdown"]["domains"][
        "memory_writeback_finalize"
    ]["gate"] == "PYTHON_MEMORY_WRITEBACK_FINALIZE_WORKER_ENABLED"
    assert summary["scoped_python_old_consumers_shutdown"]["domains"][
        "maintenance_error_log_cleanup"
    ]["gate"] == "PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED"
    assert summary["scoped_python_old_consumers_shutdown"]["domains"][
        "memory_rebuild_vectors"
    ]["gate"] == "PYTHON_MEMORY_REBUILD_VECTORS_WORKER_ENABLED"
    assert summary["scoped_python_old_consumers_shutdown"]["domains"][
        "backup_artifact_execute"
    ]["gate"] == "PYTHON_BACKUP_WORKER_ENABLED"
    assert summary["scoped_python_old_consumers_shutdown"]["domains"][
        "export_artifact_execute"
    ]["gate"] == "PYTHON_EXPORT_WORKER_ENABLED"
    assert summary["scoped_python_old_consumers_shutdown"]["domains"][
        "restore_artifact_execute"
    ]["gate"] == "PYTHON_RESTORE_WORKER_ENABLED"
    assert summary["scoped_python_old_consumers_shutdown"]["domains"][
        "memory_rebuild_table_fill_all"
    ]["gate"] == "PYTHON_MEMORY_REBUILD_WORKER_ENABLED"
    assert "memory_rebuild_table_fill_all" not in summary[
        "scoped_python_old_consumers_shutdown"
    ]["remaining_python_consumer_nonclaims"]
    assert summary["stop_line"] == {
        "runtime_job_queue_contract_truth_ready": True,
        "python_old_consumers_shutdown_ready": True,
        "queue_drain_observed": True,
        "no_dual_consumer_ready": True,
        "in_flight_rollback_policy_ready": True,
        "rollback_target_ready": True,
    }
    assert "It does not prove storage/artifact ownership handoff." in summary[
        "non_claims"
    ]
    assert "It does not prove broad runtime/scheduler handoff." in summary["non_claims"]
    assert "It does not prove broad production-path grep clean." in summary[
        "non_claims"
    ]
    assert "It does not prove Phase 5 decommission." in summary["non_claims"]
    assert (
        "It does not prove live broker/scheduler/worker ownership outside maintenance cleanup, memory writeback execute/finalize, memory rebuild vectors, memory rebuild table_fill/all, and backup/export/restore artifact execute lanes."
        in summary["non_claims"]
    )
    assert (
        "It does not prove production reliable-queue worker ownership outside maintenance cleanup, memory writeback execute/finalize, memory rebuild vectors, memory rebuild table_fill/all, and backup/export/restore artifact execute lanes."
        in summary["non_claims"]
    )
    assert (
        "It does not prove Python old-consumer shutdown outside maintenance cleanup, memory writeback execute/finalize, memory rebuild vectors, memory rebuild table_fill/all, and backup/export/restore artifact execute lanes."
        in summary["non_claims"]
    )
    assert "It does not prove Python retirement." in summary["non_claims"]
    assert "blocked current truth" in summary["conclusion"]


def test_runtime_job_queue_handoff_current_rejects_missing_contract_truth():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["runtime_job_queue_contract_truth_ready"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["runtime_job_queue_contract_truth_ready"] is False
    assert summary["checks"]["source_chain_ready"] is False
    assert summary["checks"]["nonclaims_preserved"] is False


def test_runtime_job_queue_handoff_current_rejects_missing_scheduler_source():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["scheduler_handoff_evidence_ready"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["scheduler_source_ready"] is False
    assert summary["checks"]["source_chain_ready"] is False
    assert summary["scheduler_handoff"]["ready"] is False


def test_runtime_job_queue_handoff_current_rejects_missing_python_runtime_truth():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["python_taskiq_runtime_truth_ready"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["python_taskiq_runtime_truth_ready"] is False
    assert summary["checks"]["source_chain_ready"] is False


def test_runtime_job_queue_handoff_current_rejects_missing_scoped_old_consumer_gate():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["details"]["python_taskiq_runtime_truth"][
        "backend_config_exposes_split_memory_writeback_worker_gates"
    ] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["scoped_old_consumer_shutdown_ready"] is False
    assert summary["scoped_python_old_consumers_shutdown"]["ready"] is False
    assert summary["scoped_python_old_consumers_shutdown"]["domains"][
        "memory_writeback_execute"
    ]["ready"] is False
    assert summary["scoped_python_old_consumers_shutdown"]["domains"][
        "memory_rebuild_vectors"
    ]["ready"] is True
    assert summary["scoped_python_old_consumers_shutdown"]["domains"][
        "maintenance_error_log_cleanup"
    ]["ready"] is True
    assert summary["stop_line"]["python_old_consumers_shutdown_ready"] is False
    assert summary["checks"]["scoped_no_dual_consumer_ready"] is False
    assert summary["stop_line"]["no_dual_consumer_ready"] is False


def test_runtime_job_queue_handoff_current_rejects_missing_scoped_vectors_gate():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["details"]["python_taskiq_runtime_truth"][
        "backend_config_exposes_default_off_memory_rebuild_vectors_worker_gate"
    ] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["scoped_old_consumer_shutdown_ready"] is False
    assert summary["scoped_python_old_consumers_shutdown"]["domains"][
        "memory_rebuild_vectors"
    ]["ready"] is False
    assert summary["scoped_python_old_consumers_shutdown"]["domains"][
        "memory_writeback_execute"
    ]["ready"] is True
    assert summary["stop_line"]["python_old_consumers_shutdown_ready"] is False


def test_runtime_job_queue_handoff_current_rejects_missing_scoped_no_dual_source_evidence():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["details"]["runtime_job_queue_contract_catalog"][
        "runtime_contracts_record_in_flight_policy_and_dual_completion_for_every_domain"
    ] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["scoped_no_dual_consumer_ready"] is False
    assert summary["scoped_no_dual_consumer_evidence"]["ready"] is False
    assert summary["scoped_no_dual_consumer_evidence"]["domains"][
        "memory_writeback_finalize"
    ]["ready"] is False
    assert summary["stop_line"]["no_dual_consumer_ready"] is False
    assert summary["stop_line"]["queue_drain_observed"] is False


def test_runtime_job_queue_handoff_current_rejects_missing_scoped_rollback_evidence():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["details"]["runtime_job_queue_contract_catalog"][
        "scoped_rust_owned_runtime_lanes_record_rollback_policy_and_target"
    ] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["scoped_rollback_evidence_ready"] is False
    assert summary["scoped_rollback_evidence"]["ready"] is False
    assert summary["scoped_rollback_evidence"]["domains"][
        "memory_writeback_finalize"
    ]["ready"] is False
    assert summary["stop_line"]["in_flight_rollback_policy_ready"] is False
    assert summary["stop_line"]["rollback_target_ready"] is False
    assert summary["stop_line"]["queue_drain_observed"] is True
    assert summary["stop_line"]["no_dual_consumer_ready"] is False


def test_runtime_job_queue_handoff_current_rejects_hollow_queue_drain_filter_evidence():
    module = _load_module()
    module.SCOPED_QUEUE_DRAIN_EVIDENCE["backup_artifact_execute"][
        "old_owner_domain_filter_evidence"
    ] = ":::"

    summary = module.build_summary(truth_summary=_truth_summary(module))

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["scoped_queue_drain_evidence_ready"] is False
    assert summary["scoped_queue_drain_evidence"]["ready"] is False
    assert summary["scoped_queue_drain_evidence"]["domains"][
        "backup_artifact_execute"
    ]["ready"] is False
    assert summary["stop_line"]["queue_drain_observed"] is False
    assert summary["stop_line"]["no_dual_consumer_ready"] is True


def test_runtime_job_queue_handoff_current_rejects_outstanding_scoped_queue_depth():
    module = _load_module()
    module.SCOPED_QUEUE_DRAIN_EVIDENCE["memory_writeback_execute"][
        "rust_ready_queue_depth"
    ] = 1

    summary = module.build_summary(truth_summary=_truth_summary(module))

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["scoped_queue_drain_evidence_ready"] is False
    assert summary["scoped_queue_drain_evidence"]["domains"][
        "memory_writeback_execute"
    ]["ready"] is False
    assert summary["stop_line"]["queue_drain_observed"] is False


def test_runtime_job_queue_handoff_current_rejects_missing_worker_handoff_source_for_queue_drain():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["worker_handoff_evidence_ready"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["worker_handoff_source_ready"] is False
    assert summary["checks"]["source_chain_ready"] is False
    assert summary["checks"]["scoped_queue_drain_evidence_ready"] is False
    assert summary["scoped_queue_drain_evidence"]["ready"] is False
    assert summary["stop_line"]["queue_drain_observed"] is False
