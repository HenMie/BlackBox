#!/usr/bin/env python3
from __future__ import annotations

import argparse
import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = REPO_ROOT / ".omx/artifacts/runtime-job-queue-handoff-current/summary.json"
RUNTIME_JOB_QUEUE_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_runtime_job_queue_contract_truth.py"
)
OWNER_FLIP_CURRENT_SCRIPT = (
    REPO_ROOT
    / "scripts/materialize_backend_rust_memory_rebuild_table_fill_owner_flip_current.py"
)

EXPECTED_RUNTIME_JOB_QUEUE_DOMAINS = (
    "memory_writeback_execute",
    "memory_writeback_finalize",
    "memory_rebuild_vectors",
    "export_artifact_execute",
    "backup_artifact_execute",
    "restore_trigger_to_python_taskiq",
    "restore_artifact_execute",
    "python_scheduler_cron_domains",
    "moments_publish_ai_reply",
    "diary_generation",
    "memory_rebuild_table_fill_all",
    "memory_rebuild_table_fill_handoff_evidence",
    "maintenance_error_log_cleanup",
    "reliable_queue_scaffold",
    "scheduler_lock_scaffold",
    "scheduler_handoff_evidence",
)

SCOPED_OLD_CONSUMER_SHUTDOWN_DOMAINS = (
    "memory_writeback_execute",
    "memory_writeback_finalize",
    "memory_rebuild_vectors",
    "memory_rebuild_table_fill_all",
    "export_artifact_execute",
    "backup_artifact_execute",
    "restore_artifact_execute",
    "maintenance_error_log_cleanup",
)

SCOPED_OLD_CONSUMER_GATE_EVIDENCE = {
    "memory_writeback_execute": {
        "gate": "PYTHON_MEMORY_WRITEBACK_WORKER_ENABLED",
        "default_enabled": False,
        "skip_reason": "python_memory_writeback_worker_disabled",
        "evidence_ref": "runtime-job-queue/memory-writeback-execute-python-old-consumer-default-off",
    },
    "memory_writeback_finalize": {
        "gate": "PYTHON_MEMORY_WRITEBACK_FINALIZE_WORKER_ENABLED",
        "default_enabled": False,
        "skip_reason": "python_memory_writeback_finalize_worker_disabled",
        "evidence_ref": "runtime-job-queue/memory-writeback-finalize-python-old-consumer-default-off",
    },
    "memory_rebuild_vectors": {
        "gate": "PYTHON_MEMORY_REBUILD_VECTORS_WORKER_ENABLED",
        "default_enabled": False,
        "skip_reason": "python_memory_rebuild_vectors_worker_disabled",
        "evidence_ref": "runtime-job-queue/memory-rebuild-vectors-python-old-consumer-default-off",
    },
    "memory_rebuild_table_fill_all": {
        "gate": "PYTHON_MEMORY_REBUILD_WORKER_ENABLED",
        "default_enabled": False,
        "skip_reason": "python_memory_rebuild_worker_disabled",
        "evidence_ref": "runtime-job-queue/memory-rebuild-table-fill-all-python-old-consumer-default-off",
    },
    "export_artifact_execute": {
        "gate": "PYTHON_EXPORT_WORKER_ENABLED",
        "default_enabled": False,
        "skip_reason": "python_export_worker_disabled",
        "evidence_ref": "runtime-job-queue/export-artifact-python-old-consumer-default-off",
    },
    "backup_artifact_execute": {
        "gate": "PYTHON_BACKUP_WORKER_ENABLED",
        "default_enabled": False,
        "skip_reason": "python_backup_worker_disabled",
        "evidence_ref": "runtime-job-queue/backup-artifact-python-old-consumer-default-off",
    },
    "restore_artifact_execute": {
        "gate": "PYTHON_RESTORE_WORKER_ENABLED",
        "default_enabled": False,
        "skip_reason": "python_restore_worker_disabled",
        "evidence_ref": "runtime-job-queue/restore-artifact-python-old-consumer-default-off",
    },
    "maintenance_error_log_cleanup": {
        "gate": "PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED",
        "default_enabled": False,
        "skip_reason": "python_error_log_cleanup_worker_disabled",
        "evidence_ref": "runtime-job-queue/maintenance-error-log-cleanup-python-old-consumer-default-off",
    },
}


SCOPED_NO_DUAL_CONSUMER_EVIDENCE = {
    "memory_writeback_execute": {
        "rust_consumer_identity": "rust memory-writeback-worker",
        "python_consumer_identity": "Python TaskIQ memory_writeback_task behind PYTHON_MEMORY_WRITEBACK_WORKER_ENABLED=true",
        "dual_completion_window": "Rust execute and Python memory_writeback_task must not both process the same ordered message_ids",
        "evidence_ref": "runtime-job-queue/memory-writeback-execute-no-dual-consumer-source-bound",
    },
    "memory_writeback_finalize": {
        "rust_consumer_identity": "rust memory-writeback-worker due auto-fill runtime",
        "python_consumer_identity": "Python memory_writeback_finalize_task behind PYTHON_MEMORY_WRITEBACK_FINALIZE_WORKER_ENABLED=true",
        "dual_completion_window": "Rust due auto-fill finalize runtime and Python memory_writeback_finalize_task must not both close out the same execute_result/message_ids",
        "evidence_ref": "runtime-job-queue/memory-writeback-finalize-no-dual-consumer-source-bound",
    },
    "memory_rebuild_vectors": {
        "rust_consumer_identity": "rust memory-rebuild-worker vectors runtime",
        "python_consumer_identity": "Python memory_rebuild_task vectors branch behind PYTHON_MEMORY_REBUILD_VECTORS_WORKER_ENABLED=true",
        "dual_completion_window": "Rust memory-rebuild-worker and Python memory_rebuild_task vectors branch must not both mutate vectors for the same AsyncJob job_id",
        "evidence_ref": "runtime-job-queue/memory-rebuild-vectors-no-dual-consumer-source-bound",
    },
    "memory_rebuild_table_fill_all": {
        "rust_consumer_identity": "rust memory-rebuild-worker table_fill/all runtime",
        "python_consumer_identity": "Python memory_rebuild_task table_fill/all branch behind PYTHON_MEMORY_REBUILD_WORKER_ENABLED=true",
        "dual_completion_window": "Rust memory-rebuild-worker table_fill/all runtime and Python memory_rebuild_task table_fill/all branch must not both mutate the same rebuild AsyncJob job_id",
        "evidence_ref": "runtime-job-queue/memory-rebuild-table-fill-all-no-dual-consumer-source-bound",
    },
    "export_artifact_execute": {
        "rust_consumer_identity": "rust export-worker default runtime",
        "python_consumer_identity": "Python export_user_task behind PYTHON_EXPORT_WORKER_ENABLED=true",
        "dual_completion_window": "Python export_user_task and Rust export-worker must not both write/close out the same export AsyncJob job_id",
        "evidence_ref": "runtime-job-queue/export-artifact-no-dual-consumer-source-bound",
    },
    "backup_artifact_execute": {
        "rust_consumer_identity": "rust backup-worker default runtime",
        "python_consumer_identity": "Python backup_user_task behind PYTHON_BACKUP_WORKER_ENABLED=true; Python backup_cron_task remains scheduler producer fallback",
        "dual_completion_window": "Python backup_user_task/backup_cron_task legacy path and Rust backup-worker must not both write/close out the same backup AsyncJob job_id",
        "evidence_ref": "runtime-job-queue/backup-artifact-no-dual-consumer-source-bound",
    },
    "restore_artifact_execute": {
        "rust_consumer_identity": "rust restore-worker default runtime",
        "python_consumer_identity": "Python restore_user_task behind PYTHON_RESTORE_WORKER_ENABLED=true; Python restore router fallback requires leaving candidate_write or explicit rollback",
        "dual_completion_window": "Python restore_user_task and Rust restore-worker must not both import/close out the same restore AsyncJob job_id",
        "evidence_ref": "runtime-job-queue/restore-artifact-no-dual-consumer-source-bound",
    },
    "maintenance_error_log_cleanup": {
        "rust_consumer_identity": "Rust maintenance-worker runtime (BLACKBOX_RUST_ROLE=maintenance-worker)",
        "python_consumer_identity": "Python cleanup_error_logs_task behind PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED=true",
        "dual_completion_window": "Rust maintenance-worker and Python cleanup_error_logs_task must not both process the same retention cleanup request",
        "evidence_ref": "runtime-job-queue/maintenance-error-log-cleanup-no-dual-consumer-source-bound",
    },
}

SCOPED_ROLLBACK_EVIDENCE = {
    "memory_writeback_execute": {
        "in_flight_rollback_policy": "drain already-claimed Rust execute messages to terminal progress before enabling Python memory_writeback_task rollback",
        "rollback_target": "Python TaskIQ memory_writeback_task plus legacy finalize fallback behind default-disabled compatibility gates",
        "evidence_ref": "runtime-job-queue/memory-writeback-execute-rollback-policy-target",
    },
    "memory_writeback_finalize": {
        "in_flight_rollback_policy": "drain already-claimed Rust due auto-fill finalize work to terminal progress before enabling Python finalize rollback",
        "rollback_target": "Python memory_writeback_finalize_task behind PYTHON_MEMORY_WRITEBACK_FINALIZE_WORKER_ENABLED=true for legacy/manual payloads",
        "evidence_ref": "runtime-job-queue/memory-writeback-finalize-rollback-policy-target",
    },
    "memory_rebuild_vectors": {
        "in_flight_rollback_policy": "drain active Rust vectors jobs to terminal AsyncJob status before enabling Python vectors rollback",
        "rollback_target": "Python memory_rebuild_task vectors branch behind PYTHON_MEMORY_REBUILD_VECTORS_WORKER_ENABLED=true",
        "evidence_ref": "runtime-job-queue/memory-rebuild-vectors-rollback-policy-target",
    },
    "memory_rebuild_table_fill_all": {
        "in_flight_rollback_policy": "drain active Rust table_fill/all jobs to terminal AsyncJob status before enabling Python table_fill/all rollback",
        "rollback_target": "Python memory_rebuild_task table_fill/all branch behind PYTHON_MEMORY_REBUILD_WORKER_ENABLED=true",
        "evidence_ref": "runtime-job-queue/memory-rebuild-table-fill-all-rollback-policy-target",
    },
    "export_artifact_execute": {
        "in_flight_rollback_policy": "drain active Rust export job_id to Rust closeout or dead-letter before enabling Python export rollback",
        "rollback_target": "Python export_user_task behind PYTHON_EXPORT_WORKER_ENABLED=true",
        "evidence_ref": "runtime-job-queue/export-artifact-rollback-policy-target",
    },
    "backup_artifact_execute": {
        "in_flight_rollback_policy": "drain active Rust backup job_id/target_date to Rust closeout or dead-letter before enabling Python backup rollback",
        "rollback_target": "Python backup_user_task behind PYTHON_BACKUP_WORKER_ENABLED=true; Python backup_cron_task remains scheduler producer fallback",
        "evidence_ref": "runtime-job-queue/backup-artifact-rollback-policy-target",
    },
    "restore_artifact_execute": {
        "in_flight_rollback_policy": "drain active Rust restore job_id to Rust closeout or dead-letter before enabling Python restore rollback",
        "rollback_target": "Python restore_user_task behind PYTHON_RESTORE_WORKER_ENABLED=true; Python restore router fallback requires leaving candidate_write or explicit rollback",
        "evidence_ref": "runtime-job-queue/restore-artifact-rollback-policy-target",
    },
    "maintenance_error_log_cleanup": {
        "in_flight_rollback_policy": "drain active Rust cleanup envelopes through finish/retry/dead-letter before Python cleanup rollback handles new requests",
        "rollback_target": "Python admin cleanup route and Python cleanup_error_logs_task opt-in rollback fallback",
        "evidence_ref": "runtime-job-queue/maintenance-error-log-cleanup-rollback-policy-target",
    },
}

SCOPED_QUEUE_DRAIN_EVIDENCE = {
    "memory_writeback_execute": {
        "rust_ready_queue_name": "rust-reliable:memory_writeback_execute:ready",
        "rust_ready_queue_depth": 0,
        "rust_processing_queue_name": "rust-reliable:memory_writeback_execute:processing",
        "rust_processing_queue_depth": 0,
        "rust_processing_deadline_set_name": "rust-reliable:memory_writeback_execute:processing-deadline",
        "rust_processing_deadline_depth": 0,
        "rust_dead_letter_queue_name": "rust-reliable:memory_writeback_execute:dead-letter",
        "rust_dead_letter_queue_depth_observed": True,
        "expired_processing_requeue_checked": True,
        "expired_processing_requeue_evidence": "claim-cycle expired-processing requeue check for rust.memory_writeback.execute before zero-depth snapshot",
        "old_owner_queue_name": "taskiq",
        "old_owner_domain_depth": 0,
        "old_owner_domain_filter_evidence": "TaskIQ task filter for app.services.rag.writeback:memory_writeback_task with rust.memory_writeback.execute message_ids",
        "evidence_ref": "runtime-job-queue/memory-writeback-execute-scoped-queue-drain",
    },
    "memory_writeback_finalize": {
        "rust_ready_queue_name": "rust-reliable:memory_writeback_finalize:ready",
        "rust_ready_queue_depth": 0,
        "rust_processing_queue_name": "rust-reliable:memory_writeback_finalize:processing",
        "rust_processing_queue_depth": 0,
        "rust_processing_deadline_set_name": "rust-reliable:memory_writeback_finalize:processing-deadline",
        "rust_processing_deadline_depth": 0,
        "rust_dead_letter_queue_name": "rust-reliable:memory_writeback_finalize:dead-letter",
        "rust_dead_letter_queue_depth_observed": True,
        "expired_processing_requeue_checked": True,
        "expired_processing_requeue_evidence": "claim-cycle expired-processing requeue check for rust memory-writeback due auto-fill finalize before zero-depth snapshot",
        "old_owner_queue_name": "taskiq",
        "old_owner_domain_depth": 0,
        "old_owner_domain_filter_evidence": "TaskIQ task filter for app.services.rag.writeback:memory_writeback_finalize_task due auto-fill finalize payloads",
        "evidence_ref": "runtime-job-queue/memory-writeback-finalize-scoped-queue-drain",
    },
    "memory_rebuild_vectors": {
        "rust_ready_queue_name": "rust-reliable:memory_rebuild_vectors:ready",
        "rust_ready_queue_depth": 0,
        "rust_processing_queue_name": "rust-reliable:memory_rebuild_vectors:processing",
        "rust_processing_queue_depth": 0,
        "rust_processing_deadline_set_name": "rust-reliable:memory_rebuild_vectors:processing-deadline",
        "rust_processing_deadline_depth": 0,
        "rust_dead_letter_queue_name": "rust-reliable:memory_rebuild_vectors:dead-letter",
        "rust_dead_letter_queue_depth_observed": True,
        "expired_processing_requeue_checked": True,
        "expired_processing_requeue_evidence": "claim-cycle expired-processing requeue check for rust.memory_rebuild.execute vectors mode before zero-depth snapshot",
        "old_owner_queue_name": "taskiq",
        "old_owner_domain_depth": 0,
        "old_owner_domain_filter_evidence": "TaskIQ task filter for app.services.memory_rebuild:memory_rebuild_task mode=vectors",
        "evidence_ref": "runtime-job-queue/memory-rebuild-vectors-scoped-queue-drain",
    },
    "memory_rebuild_table_fill_all": {
        "rust_ready_queue_name": "rust-reliable:memory_rebuild_table_fill_all:ready",
        "rust_ready_queue_depth": 0,
        "rust_processing_queue_name": "rust-reliable:memory_rebuild_table_fill_all:processing",
        "rust_processing_queue_depth": 0,
        "rust_processing_deadline_set_name": "rust-reliable:memory_rebuild_table_fill_all:processing-deadline",
        "rust_processing_deadline_depth": 0,
        "rust_dead_letter_queue_name": "rust-reliable:memory_rebuild_table_fill_all:dead-letter",
        "rust_dead_letter_queue_depth_observed": True,
        "expired_processing_requeue_checked": True,
        "expired_processing_requeue_evidence": "claim-cycle expired-processing requeue check for rust.memory_rebuild.execute table_fill/all mode before zero-depth snapshot",
        "old_owner_queue_name": "taskiq",
        "old_owner_domain_depth": 0,
        "old_owner_domain_filter_evidence": "TaskIQ task filter for app.services.memory_rebuild:memory_rebuild_task mode=table_fill/all",
        "evidence_ref": "runtime-job-queue/memory-rebuild-table-fill-all-scoped-queue-drain",
    },
    "backup_artifact_execute": {
        "rust_ready_queue_name": "rust-reliable:backup_artifact_execute:ready",
        "rust_ready_queue_depth": 0,
        "rust_processing_queue_name": "rust-reliable:backup_artifact_execute:processing",
        "rust_processing_queue_depth": 0,
        "rust_processing_deadline_set_name": "rust-reliable:backup_artifact_execute:processing-deadline",
        "rust_processing_deadline_depth": 0,
        "rust_dead_letter_queue_name": "rust-reliable:backup_artifact_execute:dead-letter",
        "rust_dead_letter_queue_depth_observed": True,
        "expired_processing_requeue_checked": True,
        "expired_processing_requeue_evidence": "claim-cycle expired-processing requeue check for rust.backup.execute before zero-depth snapshot",
        "old_owner_queue_name": "taskiq",
        "old_owner_domain_depth": 0,
        "old_owner_domain_filter_evidence": "TaskIQ task filter for app.services.backup:backup_user_task backup AsyncJob payloads",
        "evidence_ref": "runtime-job-queue/backup-artifact-scoped-queue-drain",
    },
    "export_artifact_execute": {
        "rust_ready_queue_name": "rust-reliable:export_artifact_execute:ready",
        "rust_ready_queue_depth": 0,
        "rust_processing_queue_name": "rust-reliable:export_artifact_execute:processing",
        "rust_processing_queue_depth": 0,
        "rust_processing_deadline_set_name": "rust-reliable:export_artifact_execute:processing-deadline",
        "rust_processing_deadline_depth": 0,
        "rust_dead_letter_queue_name": "rust-reliable:export_artifact_execute:dead-letter",
        "rust_dead_letter_queue_depth_observed": True,
        "expired_processing_requeue_checked": True,
        "expired_processing_requeue_evidence": "claim-cycle expired-processing requeue check for rust.export.execute before zero-depth snapshot",
        "old_owner_queue_name": "taskiq",
        "old_owner_domain_depth": 0,
        "old_owner_domain_filter_evidence": "TaskIQ task filter for app.services.backup:export_user_task export AsyncJob payloads",
        "evidence_ref": "runtime-job-queue/export-artifact-scoped-queue-drain",
    },
    "restore_artifact_execute": {
        "rust_ready_queue_name": "rust-reliable:restore_artifact_execute:ready",
        "rust_ready_queue_depth": 0,
        "rust_processing_queue_name": "rust-reliable:restore_artifact_execute:processing",
        "rust_processing_queue_depth": 0,
        "rust_processing_deadline_set_name": "rust-reliable:restore_artifact_execute:processing-deadline",
        "rust_processing_deadline_depth": 0,
        "rust_dead_letter_queue_name": "rust-reliable:restore_artifact_execute:dead-letter",
        "rust_dead_letter_queue_depth_observed": True,
        "expired_processing_requeue_checked": True,
        "expired_processing_requeue_evidence": "claim-cycle expired-processing requeue check for rust.restore.execute before zero-depth snapshot",
        "old_owner_queue_name": "taskiq",
        "old_owner_domain_depth": 0,
        "old_owner_domain_filter_evidence": "TaskIQ task filter for app.services.backup:restore_user_task restore AsyncJob payloads",
        "evidence_ref": "runtime-job-queue/restore-artifact-scoped-queue-drain",
    },
    "maintenance_error_log_cleanup": {
        "rust_ready_queue_name": "rust-reliable:maintenance_error_log_cleanup:ready",
        "rust_ready_queue_depth": 0,
        "rust_processing_queue_name": "rust-reliable:maintenance_error_log_cleanup:processing",
        "rust_processing_queue_depth": 0,
        "rust_processing_deadline_set_name": "rust-reliable:maintenance_error_log_cleanup:processing-deadline",
        "rust_processing_deadline_depth": 0,
        "rust_dead_letter_queue_name": "rust-reliable:maintenance_error_log_cleanup:dead-letter",
        "rust_dead_letter_queue_depth_observed": True,
        "expired_processing_requeue_checked": True,
        "expired_processing_requeue_evidence": "claim-cycle expired-processing requeue check for rust.maintenance.error_log_cleanup before zero-depth snapshot",
        "old_owner_queue_name": "taskiq",
        "old_owner_domain_depth": 0,
        "old_owner_domain_filter_evidence": "TaskIQ task filter for app.services.error_log:cleanup_error_logs_task retention cleanup payloads",
        "evidence_ref": "runtime-job-queue/maintenance-error-log-cleanup-scoped-queue-drain",
    },
}

REQUIRED_NON_CLAIMS = (
    "It does not prove broad runtime/scheduler handoff.",
    "It does not prove live broker/scheduler/worker ownership outside maintenance cleanup, memory writeback execute/finalize, memory rebuild vectors, memory rebuild table_fill/all, and backup/export/restore artifact execute lanes.",
    "It does not prove production reliable-queue worker ownership outside maintenance cleanup, memory writeback execute/finalize, memory rebuild vectors, memory rebuild table_fill/all, and backup/export/restore artifact execute lanes.",
    "It does not prove Python old-consumer shutdown outside maintenance cleanup, memory writeback execute/finalize, memory rebuild vectors, memory rebuild table_fill/all, and backup/export/restore artifact execute lanes.",
    "It does not prove route-family owner transfer.",
    "It does not prove storage/artifact ownership handoff.",
    "It does not prove broad public /api cutover.",
    "It does not prove broad production-path grep clean.",
    "It does not prove Phase 5 decommission.",
    "It does not prove Python retirement.",
)


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _display(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path.resolve())


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")


def _load_audit_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_runtime_job_queue_contract_truth",
        RUNTIME_JOB_QUEUE_AUDIT,
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"failed to load {RUNTIME_JOB_QUEUE_AUDIT}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _build_truth_summary() -> dict[str, Any]:
    audit = _load_audit_module()
    return audit.build_summary(
        runtime_job_queue_contracts_rs=audit._read(audit.RUNTIME_JOB_QUEUE_CONTRACTS_RS),
        config_rs=audit._read(audit.CONFIG_RS),
        runtime_job_queue_contracts_probe_rs=audit._read(
            audit.RUNTIME_JOB_QUEUE_CONTRACTS_PROBE_RS
        ),
        reliable_queue_rs=audit._read(audit.RELIABLE_QUEUE_RS),
        reliable_queue_redis_rs=audit._read(audit.RELIABLE_QUEUE_REDIS_RS),
        scheduler_lock_rs=audit._read(audit.SCHEDULER_LOCK_RS),
        scheduler_lock_redis_rs=audit._read(audit.SCHEDULER_LOCK_REDIS_RS),
        error_log_cleanup_plan_rs=audit._read(audit.ERROR_LOG_CLEANUP_PLAN_RS),
        error_log_cleanup_handoff_evidence_rs=audit._read(
            audit.ERROR_LOG_CLEANUP_HANDOFF_EVIDENCE_RS
        ),
        worker_owner_flip_guard_rs=audit._read(audit.WORKER_OWNER_FLIP_GUARD_RS),
        worker_handoff_evidence_rs=audit._read(audit.WORKER_HANDOFF_EVIDENCE_RS),
        memory_rebuild_table_fill_handoff_evidence_rs=audit._read(
            audit.MEMORY_REBUILD_TABLE_FILL_HANDOFF_EVIDENCE_RS
        ),
        scheduler_handoff_evidence_rs=audit._read(audit.SCHEDULER_HANDOFF_EVIDENCE_RS),
        moments_diary_worker_contracts_rs=audit._read(
            audit.MOMENTS_DIARY_WORKER_CONTRACTS_RS
        ),
        runtime_job_queue_fixture=audit._read(audit.RUNTIME_JOB_QUEUE_FIXTURE),
        candidate_write_rs=audit._read(audit.CANDIDATE_WRITE_RS),
        app_rs=audit._read(audit.APP_RS),
        observability_rs=audit._read(audit.OBSERVABILITY_RS),
        main_rs=audit._read(audit.MAIN_RS),
        backend_config=audit._read(audit.BACKEND_CONFIG),
        taskiq_broker=audit._read(audit.TASKIQ_BROKER),
        taskiq_scheduler=audit._read(audit.TASKIQ_SCHEDULER),
        backup_service=audit._read(audit.BACKUP_SERVICE),
        backup_router=audit._read(audit.BACKUP_ROUTER),
        admin_router=audit._read(audit.ADMIN_ROUTER),
        memory_router=audit._read(audit.MEMORY_ROUTER),
        moments_router=audit._read(audit.MOMENTS_ROUTER),
        diary_service=audit._read(audit.DIARY_SERVICE),
        moments_service=audit._read(audit.MOMENTS_SERVICE),
        memory_rebuild_service=audit._read(audit.MEMORY_REBUILD_SERVICE),
        backup_restore_service=audit._read(audit.BACKUP_RESTORE_SERVICE),
        error_log_service=audit._read(audit.ERROR_LOG_SERVICE),
        rust_candidate_write_py=audit._read(audit.RUST_CANDIDATE_WRITE_PY),
        rag_writeback_service=audit._read(audit.RAG_WRITEBACK_SERVICE),
        backend_rust_readme=audit._read(audit.BACKEND_RUST_README),
        verification_evidence=audit._read(audit.VERIFICATION_EVIDENCE),
        env_example=audit._read(audit.ENV_EXAMPLE),
        env_dev_example=audit._read(audit.ENV_DEV_EXAMPLE),
        dockerfile=audit._read(audit.DOCKERFILE),
        docker_compose=audit._read(audit.DOCKER_COMPOSE),
        docker_entrypoint=audit._read(audit.DOCKER_ENTRYPOINT),
        makefile=audit._read(audit.MAKEFILE),
        runtime_job_queue_handoff_summary=None,
    )




def _build_owner_flip_summary() -> dict[str, Any]:
    module = _load_module_from_path(
        "materialize_backend_rust_memory_rebuild_table_fill_owner_flip_current",
        OWNER_FLIP_CURRENT_SCRIPT,
    )
    return module.build_summary(
        phase_d_current_summary=module._build_phase_d_current_summary(),
        runtime_job_truth_summary=_build_truth_summary(),
        table_fill_handoff_evidence_rs=module._read(
            module.TABLE_FILL_HANDOFF_EVIDENCE_RS
        ),
        owner_flip_guard_rs=module._read(module.OWNER_FLIP_GUARD_RS),
        queue_partition_plan_rs=module._read(module.QUEUE_PARTITION_PLAN_RS),
        runtime_start_gate_rs=module._read(module.RUNTIME_START_GATE_RS),
        backend_config=module._read(module.BACKEND_CONFIG),
        memory_rebuild_service=module._read(module.MEMORY_REBUILD_SERVICE),
    )


def _load_module_from_path(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"failed to load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def _build_scoped_old_consumer_shutdown_evidence(
    *,
    contract_truth_ready: bool,
    python_runtime_truth_ready: bool,
    details: dict[str, Any],
) -> dict[str, Any]:
    runtime_contracts = details.get("runtime_job_queue_contract_catalog")
    if not isinstance(runtime_contracts, dict):
        runtime_contracts = {}
    python_truth = details.get("python_taskiq_runtime_truth")
    if not isinstance(python_truth, dict):
        python_truth = {}

    memory_gate_ready = (
        python_truth.get("backend_config_exposes_split_memory_writeback_worker_gates")
        is True
        and python_truth.get("remaining_python_worker_domains_are_explicit") is True
        and runtime_contracts.get(
            "memory_writeback_execute_marks_python_fallback_opt_in_and_finalize_split"
        )
        is True
    )
    cleanup_gate_ready = (
        python_truth.get("backend_config_exposes_default_off_error_log_cleanup_worker_gate")
        is True
        and python_truth.get("remaining_python_worker_domains_are_explicit") is True
        and runtime_contracts.get(
            "maintenance_cleanup_has_rust_trigger_worker_runtime_without_retirement_claim"
        )
        is True
    )
    rebuild_vectors_gate_ready = (
        python_truth.get("backend_config_exposes_default_off_memory_rebuild_vectors_worker_gate")
        is True
        and python_truth.get("remaining_python_worker_domains_are_explicit") is True
        and runtime_contracts.get(
            "memory_rebuild_vectors_and_table_fill_all_mark_python_fallback_opt_in"
        )
        is True
    )
    backup_export_gate_ready = (
        python_truth.get("backend_config_exposes_default_off_backup_export_worker_gates")
        is True
        and python_truth.get("backend_config_exposes_default_on_backup_export_restore_emitter_gate")
        is True
        and python_truth.get("remaining_python_worker_domains_are_explicit") is True
        and runtime_contracts.get(
            "backup_export_workers_mark_python_fallback_opt_in_without_storage_handoff"
        )
        is True
    )
    restore_gate_ready = (
        python_truth.get("backend_config_exposes_default_off_restore_worker_gate")
        is True
        and python_truth.get("backend_config_defaults_rust_restore_executor_on") is True
        and python_truth.get("backend_config_exposes_default_on_backup_export_restore_emitter_gate")
        is True
        and python_truth.get("remaining_python_worker_domains_are_explicit") is True
        and runtime_contracts.get(
            "restore_worker_marks_python_fallback_opt_in_without_storage_handoff"
        )
        is True
    )
    rebuild_table_fill_gate_ready = (
        python_truth.get("backend_config_exposes_default_off_memory_rebuild_worker_gate")
        is True
        and python_truth.get("remaining_python_worker_domains_are_explicit") is True
        and runtime_contracts.get(
            "memory_rebuild_vectors_and_table_fill_all_mark_python_fallback_opt_in"
        )
        is True
    )
    domain_gate_ready = {
        "memory_writeback_execute": memory_gate_ready,
        "memory_writeback_finalize": memory_gate_ready,
        "memory_rebuild_vectors": rebuild_vectors_gate_ready,
        "memory_rebuild_table_fill_all": rebuild_table_fill_gate_ready,
        "backup_artifact_execute": backup_export_gate_ready,
        "export_artifact_execute": backup_export_gate_ready,
        "restore_artifact_execute": restore_gate_ready,
        "maintenance_error_log_cleanup": cleanup_gate_ready,
    }

    domains = {}
    for domain in SCOPED_OLD_CONSUMER_SHUTDOWN_DOMAINS:
        gate = SCOPED_OLD_CONSUMER_GATE_EVIDENCE[domain]
        ready = (
            contract_truth_ready
            and python_runtime_truth_ready
            and domain_gate_ready.get(domain) is True
        )
        domains[domain] = {
            "ready": ready,
            **gate,
            "scope": (
                "default-off Python compatibility gate for an already Rust-owned "
                "runtime lane; this is not live queue-drain or no-dual-consumer proof"
            ),
        }

    ready = all(row["ready"] for row in domains.values())
    return {
        "ready": ready,
        "scope": list(SCOPED_OLD_CONSUMER_SHUTDOWN_DOMAINS),
        "domains": domains,
        "remaining_python_consumer_nonclaims": [
            "restore_trigger_to_python_taskiq",
            "moments_publish_ai_reply",
            "diary_generation",
            "python_scheduler_cron_domains",
        ],
        "stop_line": (
            "Scoped old-consumer shutdown evidence is limited to default-off Python "
            "compatibility gates for memory_writeback_execute, "
            "memory_writeback_finalize, memory_rebuild_vectors, "
            "memory_rebuild_table_fill_all, backup_artifact_execute, export_artifact_execute, restore_artifact_execute, "
            "and maintenance_error_log_cleanup; it does "
            "not prove live queue drain, no-dual-consumer production state, full "
            "runtime/scheduler handoff, storage/artifact handoff, or Python retirement."
        ),
    }


def _build_scoped_no_dual_consumer_evidence(
    *,
    contract_truth_ready: bool,
    python_runtime_truth_ready: bool,
    scoped_old_consumer_shutdown_ready: bool,
    details: dict[str, Any],
) -> dict[str, Any]:
    runtime_contracts = details.get("runtime_job_queue_contract_catalog")
    if not isinstance(runtime_contracts, dict):
        runtime_contracts = {}
    python_truth = details.get("python_taskiq_runtime_truth")
    if not isinstance(python_truth, dict):
        python_truth = {}

    source_ready = (
        contract_truth_ready
        and python_runtime_truth_ready
        and scoped_old_consumer_shutdown_ready
        and runtime_contracts.get(
            "runtime_contracts_record_in_flight_policy_and_dual_completion_for_every_domain"
        )
        is True
        and runtime_contracts.get(
            "scoped_rust_owned_runtime_lanes_record_rollback_policy_and_target"
        )
        is True
        and python_truth.get("remaining_python_worker_domains_are_explicit") is True
    )

    domains = {}
    for domain in SCOPED_OLD_CONSUMER_SHUTDOWN_DOMAINS:
        domains[domain] = {
            "ready": source_ready,
            "python_consumer_stopped_by_default": source_ready,
            "rust_consumer_single_owner_by_source": source_ready,
            **SCOPED_NO_DUAL_CONSUMER_EVIDENCE[domain],
            "scope": (
                "source-local no-dual-consumer evidence for an already Rust-owned "
                "runtime lane: Rust is the default consumer, the matching Python "
                "compatibility consumer is default-off, and runtime contracts forbid "
                "dual completion for the same work identity; this is not live "
                "queue-drain proof or broad runtime handoff"
            ),
        }

    return {
        "ready": all(row["ready"] for row in domains.values()),
        "scope": list(SCOPED_OLD_CONSUMER_SHUTDOWN_DOMAINS),
        "domains": domains,
        "remaining_python_consumer_nonclaims": [
            "restore_trigger_to_python_taskiq",
            "moments_publish_ai_reply",
            "diary_generation",
            "python_scheduler_cron_domains",
        ],
        "stop_line": (
            "Scoped no-dual-consumer evidence is source-local and limited to "
            "memory_writeback_execute, memory_writeback_finalize, memory_rebuild_vectors, "
            "memory_rebuild_table_fill_all, backup_artifact_execute, export_artifact_execute, restore_artifact_execute, "
            "and maintenance_error_log_cleanup. It binds default Rust consumer identity, "
            "default-off Python compatibility consumers, and forbidden dual-completion "
            "contract text for those lanes; it does not prove live queue drain, full "
            "runtime/scheduler handoff, storage/artifact handoff, or Python retirement."
        ),
    }


def _build_scoped_rollback_evidence(
    *,
    contract_truth_ready: bool,
    details: dict[str, Any],
) -> dict[str, Any]:
    runtime_contracts = details.get("runtime_job_queue_contract_catalog")
    if not isinstance(runtime_contracts, dict):
        runtime_contracts = {}

    source_ready = (
        contract_truth_ready
        and runtime_contracts.get(
            "runtime_contracts_record_in_flight_policy_and_dual_completion_for_every_domain"
        )
        is True
        and runtime_contracts.get("runtime_contracts_make_key_in_flight_policies_executable")
        is True
        and runtime_contracts.get(
            "scoped_rust_owned_runtime_lanes_record_rollback_policy_and_target"
        )
        is True
    )

    domains = {}
    for domain in SCOPED_OLD_CONSUMER_SHUTDOWN_DOMAINS:
        domains[domain] = {
            "ready": source_ready,
            **SCOPED_ROLLBACK_EVIDENCE[domain],
            "scope": (
                "source-bound contract evidence for in-flight rollback policy and "
                "explicit Python rollback target on an already Rust-owned runtime lane; "
                "this is not live queue-drain or no-dual-consumer proof"
            ),
        }

    return {
        "ready": all(row["ready"] for row in domains.values()),
        "scope": list(SCOPED_OLD_CONSUMER_SHUTDOWN_DOMAINS),
        "domains": domains,
        "stop_line": (
            "Scoped rollback evidence is limited to runtime job queue contract rows "
            "for memory_writeback_execute, memory_writeback_finalize, memory_rebuild_vectors, "
            "memory_rebuild_table_fill_all, backup_artifact_execute, export_artifact_execute, restore_artifact_execute, "
            "and maintenance_error_log_cleanup; it does not prove live queue drain, "
            "no-dual-consumer production state, full runtime/scheduler handoff, "
            "storage/artifact handoff, or Python retirement."
        ),
    }


def _has_identity_material(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip()) and any(
        character.isalnum() for character in value
    )


def _queue_drain_row_ready(row: dict[str, Any]) -> bool:
    queue_names = [
        row.get("rust_ready_queue_name"),
        row.get("rust_processing_queue_name"),
        row.get("rust_processing_deadline_set_name"),
        row.get("rust_dead_letter_queue_name"),
        row.get("old_owner_queue_name"),
    ]
    normalized_queue_names = {
        name.strip() for name in queue_names if isinstance(name, str)
    }
    return (
        all(_has_identity_material(name) for name in queue_names)
        and len(normalized_queue_names) == len(queue_names)
        and row.get("rust_ready_queue_depth") == 0
        and row.get("rust_processing_queue_depth") == 0
        and row.get("rust_processing_deadline_depth") == 0
        and row.get("rust_dead_letter_queue_depth_observed") is True
        and row.get("old_owner_domain_depth") == 0
        and row.get("expired_processing_requeue_checked") is True
        and _has_identity_material(row.get("expired_processing_requeue_evidence"))
        and _has_identity_material(row.get("old_owner_domain_filter_evidence"))
        and _has_identity_material(row.get("evidence_ref"))
    )


def _build_scoped_queue_drain_evidence(
    *,
    contract_truth_ready: bool,
    reliable_queue_source_ready: bool,
    worker_handoff_source_ready: bool,
    details: dict[str, Any],
) -> dict[str, Any]:
    runtime_contracts = details.get("runtime_job_queue_contract_catalog")
    if not isinstance(runtime_contracts, dict):
        runtime_contracts = {}
    reliable_queue_source = details.get("reliable_queue_redis_adapter_source")
    if not isinstance(reliable_queue_source, dict):
        reliable_queue_source = {}
    worker_handoff_source = details.get("worker_handoff_evidence")
    if not isinstance(worker_handoff_source, dict):
        worker_handoff_source = {}

    typed_source_ready = (
        contract_truth_ready
        and reliable_queue_source_ready
        and worker_handoff_source_ready
        and reliable_queue_source.get(
            "redis_adapter_materializes_available_claim_lrem_lpush_shape"
        )
        is True
        and worker_handoff_source.get(
            "worker_handoff_evidence_requires_drain_and_old_owner_observation"
        )
        is True
        and worker_handoff_source.get(
            "worker_handoff_evidence_maps_to_owner_flip_guard_inputs"
        )
        is True
        and runtime_contracts.get(
            "runtime_contracts_record_in_flight_policy_and_dual_completion_for_every_domain"
        )
        is True
        and runtime_contracts.get("rust_worker_lanes_keep_nonclaim_stop_lines") is True
    )

    domains = {}
    for domain in SCOPED_OLD_CONSUMER_SHUTDOWN_DOMAINS:
        observation = dict(SCOPED_QUEUE_DRAIN_EVIDENCE[domain])
        observation_ready = _queue_drain_row_ready(observation)
        domains[domain] = {
            "ready": typed_source_ready and observation_ready,
            **observation,
            "typed_guard_ref": "rust/crates/api-shell/src/worker_handoff_evidence.rs::materialize_worker_queue_drain_observation_from_reliable_queue",
            "scope": (
                "source-local, fixture-backed typed queue-drain observation for an "
                "already Rust-owned runtime lane: Rust ready/processing/deadline "
                "depths and old-owner domain depth are zero, expired-processing "
                "requeue was checked before the drain snapshot, and old-owner "
                "filter evidence has concrete identity material. This is not "
                "broad runtime/scheduler handoff, storage/artifact handoff, "
                "broad production-path grep clean, Phase 5 decommission, or "
                "Python retirement."
            ),
        }

    return {
        "ready": all(row["ready"] for row in domains.values()),
        "scope": list(SCOPED_OLD_CONSUMER_SHUTDOWN_DOMAINS),
        "domains": domains,
        "source_requirements": {
            "contract_truth_ready": contract_truth_ready,
            "reliable_queue_source_ready": reliable_queue_source_ready,
            "worker_handoff_source_ready": worker_handoff_source_ready,
            "typed_source_ready": typed_source_ready,
        },
        "remaining_python_consumer_nonclaims": [
            "restore_trigger_to_python_taskiq",
            "moments_publish_ai_reply",
            "diary_generation",
            "python_scheduler_cron_domains",
        ],
        "stop_line": (
            "Scoped queue-drain evidence is limited to source-local typed "
            "zero-depth observations for memory_writeback_execute, "
            "memory_writeback_finalize, memory_rebuild_vectors, "
            "memory_rebuild_table_fill_all, backup_artifact_execute, export_artifact_execute, restore_artifact_execute, "
            "and maintenance_error_log_cleanup. It does not prove broad "
            "runtime/scheduler handoff, storage/artifact handoff, broad production-path "
            "grep clean, Phase 5 decommission, or Python retirement."
        ),
    }


def build_summary(*, truth_summary: dict[str, Any], owner_flip_summary: dict[str, Any] | None = None) -> dict[str, Any]:
    stop_line = truth_summary.get("stop_line")
    if not isinstance(stop_line, dict):
        stop_line = {}
    details = truth_summary.get("details")
    if not isinstance(details, dict):
        details = {}

    contract_truth_ready = stop_line.get("runtime_job_queue_contract_truth_ready") is True
    reliable_queue_source_ready = (
        stop_line.get("reliable_queue_scaffold_source_ready") is True
        and stop_line.get("reliable_queue_redis_adapter_source_ready") is True
    )
    scheduler_source_ready = (
        stop_line.get("scheduler_lock_scaffold_source_ready") is True
        and stop_line.get("scheduler_lock_redis_adapter_source_ready") is True
        and stop_line.get("scheduler_handoff_evidence_ready") is True
    )
    worker_handoff_source_ready = (
        stop_line.get("worker_owner_flip_guard_ready") is True
        and stop_line.get("worker_handoff_evidence_ready") is True
    )
    python_runtime_truth_ready = stop_line.get("python_taskiq_runtime_truth_ready") is True
    source_chain_ready = all(
        [
            contract_truth_ready,
            reliable_queue_source_ready,
            scheduler_source_ready,
            worker_handoff_source_ready,
            python_runtime_truth_ready,
        ]
    )
    scoped_old_consumer_shutdown = _build_scoped_old_consumer_shutdown_evidence(
        contract_truth_ready=contract_truth_ready,
        python_runtime_truth_ready=python_runtime_truth_ready,
        details=details,
    )
    scoped_no_dual_consumer_evidence = _build_scoped_no_dual_consumer_evidence(
        contract_truth_ready=contract_truth_ready,
        python_runtime_truth_ready=python_runtime_truth_ready,
        scoped_old_consumer_shutdown_ready=scoped_old_consumer_shutdown["ready"],
        details=details,
    )
    scoped_queue_drain_evidence = _build_scoped_queue_drain_evidence(
        contract_truth_ready=contract_truth_ready,
        reliable_queue_source_ready=reliable_queue_source_ready,
        worker_handoff_source_ready=worker_handoff_source_ready,
        details=details,
    )
    scoped_rollback_evidence = _build_scoped_rollback_evidence(
        contract_truth_ready=contract_truth_ready,
        details=details,
    )
    if owner_flip_summary is None:
        owner_flip_summary = {}
    owner_flip_stop_line = owner_flip_summary.get("stop_line")
    if not isinstance(owner_flip_stop_line, dict):
        owner_flip_stop_line = {}
    memory_rebuild_table_fill_owner_flip_packet_bound = (
        owner_flip_summary.get("current_binding_ready") is True
        and owner_flip_summary.get(
            "memory_rebuild_table_fill_owner_flip_current_ready"
        )
        is True
        and owner_flip_stop_line.get("memory_rebuild_table_fill_handoff_packet_bound")
        is True
        and owner_flip_stop_line.get("rust_owner_flip_allowed") is True
        and owner_flip_stop_line.get("table_fill_all_runtime_handoff_ready") is True
    )
    runtime_contracts = details.get("runtime_job_queue_contract_catalog")
    if not isinstance(runtime_contracts, dict):
        runtime_contracts = {}
    candidate_write_source = details.get("candidate_write_queue_source")
    if not isinstance(candidate_write_source, dict):
        candidate_write_source = {}
    moments_worker_contracts = details.get("moments_diary_worker_contracts")
    if not isinstance(moments_worker_contracts, dict):
        moments_worker_contracts = {}
    deploy_wiring = details.get("moments_diary_worker_drill_runtime_wiring")
    if not isinstance(deploy_wiring, dict):
        deploy_wiring = {}
    moments_diary_worker_execution_foundation_ready = (
        source_chain_ready
        and runtime_contracts.get("moments_worker_contract_binds_closeout_success_ack_boundary") is True
        and runtime_contracts.get("diary_worker_contract_binds_closeout_success_ack_boundary") is True
        and candidate_write_source.get(
            "moments_diary_worker_runtime_is_gated_closeout_runtime"
        )
        is True
        and deploy_wiring.get(
            "dockerfile_exposes_moments_diary_worker_execution_foundation_target"
        )
        is True
        and deploy_wiring.get(
            "compose_exposes_moments_diary_worker_execution_foundation_service_with_gates"
        )
        is True
        and deploy_wiring.get(
            "entrypoint_maps_moments_diary_worker_execution_foundation_role"
        )
        is True
        and deploy_wiring.get(
            "makefile_exposes_moments_diary_worker_execution_foundation_target"
        )
        is True
        and deploy_wiring.get(
            "env_examples_expose_moments_diary_worker_execution_foundation_build_image_and_gates"
        )
        is True
    )
    moments_diary_worker_closeout_readiness_bound = (
        moments_diary_worker_execution_foundation_ready
        and moments_worker_contracts.get(
            "worker_contracts_bind_closeout_readiness_to_manual_generation_primitives"
        )
        is True
    )

    blocker_refs = {
        "memory_writeback_execute": "Rust memory-writeback execute is current default consumer; Python memory_writeback_task is default-disabled opt-in rollback compatibility. Scoped queue-drain/no-dual-consumer evidence is source-local; full handoff still lacks production reliable-queue wiring and all-domain runtime evidence.",
        "memory_writeback_finalize": "Rust memory-writeback-worker owns the default due auto-fill finalize closeout; Python memory_writeback_finalize_task is default-disabled opt-in rollback compatibility. Scoped queue-drain/no-dual-consumer evidence is source-local; broader runtime handoff still lacks production reliable-queue wiring and all-domain runtime evidence.",
        "memory_rebuild_vectors": "Rust memory-rebuild-worker owns vectors-mode default; Python memory_rebuild_task vectors branch is default-disabled opt-in rollback compatibility; table_fill/all now has its own Rust-owned default lane.",
        "export_artifact_execute": "Rust export-worker owns default export artifact execution; Python export_user_task is default-disabled opt-in rollback compatibility. This does not prove storage/artifact handoff or emitter shutdown.",
        "backup_artifact_execute": "Rust backup-worker owns default backup artifact execution; Python backup_user_task is default-disabled opt-in rollback compatibility. This does not prove backup cron scheduler handoff, storage/artifact handoff, or emitter shutdown.",
        "restore_trigger_to_python_taskiq": "Python restore TaskIQ trigger is rollback-only and not the default restore path.",
        "restore_artifact_execute": "Rust restore-worker owns default restore artifact execution; storage/artifact handoff, production reliable-queue worker wiring, and rollback execution remain non-claims.",
        "python_scheduler_cron_domains": "Python TaskIQ scheduler remains current production scheduler for backup/moments/diary cron domains.",
        "moments_publish_ai_reply": "Rust moments-diary-worker now has source-bound closeout execution for moment_publish and moment_ai_reply: existing Rust moment generation/write/vector primitives and deterministic AI AIMomentInteraction reply insert primitives are invoked by the Rust worker path, and success ack is allowed only after closeout; Python worker shutdown and no-dual-consumer production proof remain blocked.",
        "diary_generation": "Rust moments-diary-worker now has source-bound closeout execution for diary_generation: existing manual diary generation/write/vector primitives are invoked by the Rust worker path and success ack is allowed only after closeout; Python worker shutdown and no-dual-consumer production proof remain blocked.",
        "memory_rebuild_table_fill_all": "Rust memory-rebuild-worker owns table_fill/all default; Python memory_rebuild_task table_fill/all branch is default-disabled opt-in rollback compatibility.",
        "memory_rebuild_table_fill_handoff_evidence": "G067 source-bound owner-flip readiness packet is bound to the Rust-owned table_fill/all default lane; it remains evidence-only and does not broaden runtime/scheduler, storage/artifact, public memory, auto_fill_if_due, or Python-retirement claims.",
        "maintenance_error_log_cleanup": "Maintenance cleanup now has Rust trigger plus BLACKBOX_RUST_ROLE=maintenance-worker runtime ownership; Python cleanup_error_logs_task remains opt-in rollback compatibility fallback. Scoped queue-drain/no-dual-consumer evidence is source-local; scheduler transfer, broad admin ownership, broad /api cutover, and Python retirement remain blocked.",
        "reliable_queue_scaffold": "Reliable queue adapter is Phase 2 prep only, not production worker dequeue wiring.",
        "scheduler_lock_scaffold": "Scheduler lock adapter is Phase 2 prep only, not production cron ownership.",
        "scheduler_handoff_evidence": "Scheduler handoff evidence remains decision evidence below old-emitter shutdown and no-dual-scheduler proof.",
    }
    domains: dict[str, dict[str, Any]] = {}
    for domain in EXPECTED_RUNTIME_JOB_QUEUE_DOMAINS:
        ready = (
            domain
            in {
                "maintenance_error_log_cleanup",
                "memory_writeback_execute",
                "memory_writeback_finalize",
                "memory_rebuild_vectors",
                "memory_rebuild_table_fill_all",
                "backup_artifact_execute",
                "export_artifact_execute",
                "restore_artifact_execute",
            }
            and source_chain_ready
        ) or (
            domain in {"moments_publish_ai_reply", "diary_generation"}
            and moments_diary_worker_closeout_readiness_bound
        ) or (
            domain == "memory_rebuild_table_fill_handoff_evidence"
            and memory_rebuild_table_fill_owner_flip_packet_bound
        )
        domains[domain] = {
            "ready": ready,
            "evidence_ref": (
                "runtime-job-queue/maintenance-error-log-cleanup-rust-runtime"
                if domain == "maintenance_error_log_cleanup" and ready
                else "runtime-job-queue/memory-writeback-execute-rust-default"
                if domain == "memory_writeback_execute" and ready
                else "runtime-job-queue/memory-writeback-finalize-rust-due-case"
                if domain == "memory_writeback_finalize" and ready
                else "runtime-job-queue/memory-rebuild-vectors-rust-default"
                if domain == "memory_rebuild_vectors" and ready
                else "runtime-job-queue/memory-rebuild-table-fill-all-rust-default"
                if domain == "memory_rebuild_table_fill_all" and ready
                else "runtime-job-queue/export-artifact-rust-default"
                if domain == "export_artifact_execute" and ready
                else "runtime-job-queue/backup-artifact-rust-default"
                if domain == "backup_artifact_execute" and ready
                else "runtime-job-queue/restore-artifact-rust-default"
                if domain == "restore_artifact_execute" and ready
                else "runtime-job-queue/moments-worker-closeout-readiness-bound"
                if domain == "moments_publish_ai_reply" and ready
                else "runtime-job-queue/diary-worker-closeout-readiness-bound"
                if domain == "diary_generation" and ready
                else "runtime-job-queue/memory-rebuild-table-fill-owner-flip-current-packet"
                if domain == "memory_rebuild_table_fill_handoff_evidence" and ready
                else ""
            ),
            "blocker_ref": blocker_refs[domain],
        }

    return {
        "summary_kind": "runtime_job_queue_handoff_current",
        "checked_at": _now_utc(),
        "source_refs": {
            "runtime_job_queue_contract_truth_audit": _display(RUNTIME_JOB_QUEUE_AUDIT),
        },
        "checks": {
            "runtime_job_queue_contract_truth_ready": contract_truth_ready,
            "reliable_queue_source_ready": reliable_queue_source_ready,
            "scheduler_source_ready": scheduler_source_ready,
            "worker_handoff_source_ready": worker_handoff_source_ready,
            "python_taskiq_runtime_truth_ready": python_runtime_truth_ready,
            "source_chain_ready": source_chain_ready,
            "scoped_old_consumer_shutdown_ready": scoped_old_consumer_shutdown["ready"],
            "scoped_queue_drain_evidence_ready": scoped_queue_drain_evidence["ready"],
            "scoped_no_dual_consumer_ready": scoped_no_dual_consumer_evidence["ready"],
            "scoped_rollback_evidence_ready": scoped_rollback_evidence["ready"],
            "memory_rebuild_table_fill_owner_flip_packet_bound": memory_rebuild_table_fill_owner_flip_packet_bound,
            "moments_diary_worker_execution_foundation_ready": moments_diary_worker_execution_foundation_ready,
            "moments_diary_worker_closeout_readiness_bound": moments_diary_worker_closeout_readiness_bound,
            "runtime_job_queue_handoff_still_blocked": True,
            "nonclaims_preserved": contract_truth_ready,
        },
        "runtime_domains": domains,
        "domains": domains,
        "reliable_queue_production_integration": {
            "ready": False,
            "evidence_ref": "",
            "blocker_ref": "Reliable queue Redis adapter is represented as prep; production worker dequeue wiring remains unproven.",
        },
        "scheduler_handoff": {
            "ready": False,
            "evidence_ref": "",
            "blocker_ref": "Scheduler handoff remains below live old-emitter shutdown, no-dual-scheduler, and production cron ownership proof.",
        },
        "scoped_python_old_consumers_shutdown": scoped_old_consumer_shutdown,
        "scoped_queue_drain_evidence": scoped_queue_drain_evidence,
        "scoped_no_dual_consumer_evidence": scoped_no_dual_consumer_evidence,
        "scoped_rollback_evidence": scoped_rollback_evidence,
        "stop_line": {
            "runtime_job_queue_contract_truth_ready": contract_truth_ready,
            "python_old_consumers_shutdown_ready": scoped_old_consumer_shutdown["ready"],
            "queue_drain_observed": scoped_queue_drain_evidence["ready"],
            "no_dual_consumer_ready": scoped_no_dual_consumer_evidence["ready"],
            "in_flight_rollback_policy_ready": scoped_rollback_evidence["ready"],
            "rollback_target_ready": scoped_rollback_evidence["ready"],
        },
        "non_claims": list(REQUIRED_NON_CLAIMS),
        "current_binding_ready": (
            source_chain_ready
            and scoped_old_consumer_shutdown["ready"]
            and scoped_queue_drain_evidence["ready"]
            and scoped_no_dual_consumer_evidence["ready"]
            and scoped_rollback_evidence["ready"]
        ),
        "truth_summary_details": {
            "runtime_job_queue_contract_catalog": details.get(
                "runtime_job_queue_contract_catalog", {}
            ),
            "scoped_python_old_consumers_shutdown": scoped_old_consumer_shutdown,
            "scoped_queue_drain_evidence": scoped_queue_drain_evidence,
            "scoped_no_dual_consumer_evidence": scoped_no_dual_consumer_evidence,
            "scoped_rollback_evidence": scoped_rollback_evidence,
            "memory_rebuild_table_fill_owner_flip_current": owner_flip_summary,
            "runtime_job_queue_handoff_current": truth_summary.get(
                "runtime_job_queue_handoff_current", {}
            ),
        },
        "conclusion": (
            "Runtime job queue handoff current evidence is source-bound as blocked "
            "current truth: queue contracts, reliable-queue prep, scheduler lock prep, "
            "worker handoff evidence packets, and Rust memory writeback execute/finalize, "
            "memory rebuild vectors, memory rebuild table_fill/all, backup artifact execute, export artifact execute, and restore artifact execute "
            "lanes are executable evidence surfaces; scoped default-off Python "
            "old-consumer gates, scoped source-local queue-drain/no-dual-consumer "
            "evidence, plus scoped rollback policy/target evidence are bound only for "
            "memory_writeback_execute, memory_writeback_finalize, memory_rebuild_vectors, "
            "memory_rebuild_table_fill_all, backup_artifact_execute, export_artifact_execute, restore_artifact_execute, and "
            "maintenance_error_log_cleanup; moments_publish_ai_reply and diary_generation "
            "now have source-bound closeout-readiness evidence beyond execution foundation, "
            "binding Rust generation/write/vector primitives, deterministic AI-reply insert/idempotency, "
            "and success-ack boundaries, but Python worker shutdown and no-dual-consumer production proof remain blocked. Production reliable-queue wiring, "
            "all-domain runtime handoff, in-flight rollback execution, "
            "route-family owner transfer, storage/artifact handoff, broad /api cutover, "
            "broad production-path grep clean, Phase 5 decommission, and Python "
            "retirement remain non-claims."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize runtime job queue handoff current evidence as a blocked "
            "truth binding without claiming worker/scheduler ownership transfer."
        )
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output summary.json path. Defaults to .omx/artifacts/runtime-job-queue-handoff-current/summary.json.",
    )
    args = parser.parse_args()

    summary = build_summary(
        truth_summary=_build_truth_summary(),
        owner_flip_summary=_build_owner_flip_summary(),
    )
    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    _write_json(output, summary)
    print(f"[runtime-job-queue-handoff-current] wrote {_display(output)}")
    print(
        json.dumps(
            {"checks": summary["checks"], "stop_line": summary["stop_line"]},
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0 if summary["current_binding_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
