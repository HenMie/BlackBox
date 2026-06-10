#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
RUNTIME_JOB_QUEUE_CONTRACTS_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/runtime_job_queue_contracts.rs"
)
RUNTIME_JOB_QUEUE_CONTRACTS_PROBE_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/bin/runtime_job_queue_contracts_probe.rs"
)
CONFIG_RS = REPO_ROOT / "rust/crates/api-shell/src/config.rs"
RELIABLE_QUEUE_RS = REPO_ROOT / "rust/crates/api-shell/src/reliable_queue.rs"
RELIABLE_QUEUE_REDIS_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/reliable_queue_redis.rs"
)
SCHEDULER_LOCK_RS = REPO_ROOT / "rust/crates/api-shell/src/scheduler_lock.rs"
SCHEDULER_LOCK_REDIS_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/scheduler_lock_redis.rs"
)
WORKER_OWNER_FLIP_GUARD_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/worker_owner_flip_guard.rs"
)
WORKER_HANDOFF_EVIDENCE_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/worker_handoff_evidence.rs"
)
MEMORY_REBUILD_TABLE_FILL_HANDOFF_EVIDENCE_RS = (
    REPO_ROOT
    / "rust/crates/api-shell/src/memory_rebuild_table_fill_handoff_evidence.rs"
)
SCHEDULER_HANDOFF_EVIDENCE_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/scheduler_handoff_evidence.rs"
)
MOMENTS_DIARY_WORKER_CONTRACTS_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/moments_diary_worker_contracts.rs"
)
ERROR_LOG_CLEANUP_PLAN_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/error_log_cleanup_plan.rs"
)
ERROR_LOG_CLEANUP_HANDOFF_EVIDENCE_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/error_log_cleanup_handoff_evidence.rs"
)
RUNTIME_JOB_QUEUE_FIXTURE = (
    REPO_ROOT / "backend/tests/fixtures/rust_parity/runtime_job_queue_contracts.json"
)
CANDIDATE_WRITE_RS = REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
APP_RS = REPO_ROOT / "rust/crates/api-shell/src/app.rs"
MAIN_RS = REPO_ROOT / "rust/crates/api-shell/src/main.rs"
TASKIQ_BROKER = REPO_ROOT / "backend/app/taskiq_broker.py"
TASKIQ_SCHEDULER = REPO_ROOT / "backend/app/taskiq_scheduler.py"
BACKEND_CONFIG = REPO_ROOT / "backend/app/config.py"
BACKUP_SERVICE = REPO_ROOT / "backend/app/services/backup.py"
BACKUP_ROUTER = REPO_ROOT / "backend/app/routers/backup.py"
ADMIN_ROUTER = REPO_ROOT / "backend/app/routers/admin.py"
MEMORY_ROUTER = REPO_ROOT / "backend/app/routers/memory.py"
MOMENTS_ROUTER = REPO_ROOT / "backend/app/routers/moments.py"
DIARY_SERVICE = REPO_ROOT / "backend/app/services/diary.py"
MOMENTS_SERVICE = REPO_ROOT / "backend/app/services/moments.py"
MEMORY_REBUILD_SERVICE = REPO_ROOT / "backend/app/services/memory_rebuild.py"
BACKUP_RESTORE_SERVICE = REPO_ROOT / "backend/app/services/backup_restore.py"
ERROR_LOG_SERVICE = REPO_ROOT / "backend/app/services/error_log.py"
RUST_CANDIDATE_WRITE_PY = REPO_ROOT / "backend/app/services/rust_candidate_write.py"
RAG_WRITEBACK_SERVICE = REPO_ROOT / "backend/app/services/rag/writeback.py"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
ENV_EXAMPLE = REPO_ROOT / ".env.example"
ENV_DEV_EXAMPLE = REPO_ROOT / ".env.dev.example"
RUNTIME_JOB_QUEUE_HANDOFF_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/runtime-job-queue-handoff-current/summary.json"
)

EXPECTED_DOMAINS = [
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
]


def now_utc_compact() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def ensure_artifact_dir(path: Path | None) -> Path:
    if path is not None:
        artifact_dir = path if path.is_absolute() else (REPO_ROOT / path)
        artifact_dir = artifact_dir.resolve()
        artifact_dir.mkdir(parents=True, exist_ok=True)
        return artifact_dir
    artifact_dir = (
        REPO_ROOT
        / ".omx"
        / "artifacts"
        / f"backend-rust-runtime-job-queue-contract-truth-{now_utc_compact()}"
    )
    artifact_dir.mkdir(parents=True, exist_ok=True)
    return artifact_dir


def display_path(path: Path) -> str:
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def _read(path: Path) -> str:
    return path.read_text()


def _read_json_if_exists(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    payload = json.loads(path.read_text())
    if not isinstance(payload, dict):
        return None
    return payload


def _normalize(text: str) -> str:
    return " ".join(text.split())


def _has_all(text: str, *needles: str) -> bool:
    return all(needle in text for needle in needles)


def _section(markdown: str, heading: str) -> str:
    lines = markdown.splitlines()
    start = lines.index(heading) + 1
    end = len(lines)
    for idx in range(start, len(lines)):
        if lines[idx].startswith("## "):
            end = idx
            break
    return "\n".join(lines[start:end])


def _fixture_rows(fixture_json: str) -> dict[str, dict[str, str]]:
    payload = json.loads(fixture_json)
    return {row["domain"]: row for row in payload["contracts"]}


def audit_runtime_job_queue_contract_catalog(
    source: str, fixture_json: str
) -> dict[str, bool]:
    rows = _fixture_rows(fixture_json)
    domains = list(rows)
    return {
        "has_expected_contract_domains": domains == EXPECTED_DOMAINS,
        "source_exports_contract_payload": _has_all(
            source,
            "pub struct RuntimeJobQueueContract",
            "pub struct RuntimeJobQueueContracts",
            "pub fn runtime_job_queue_contracts() -> RuntimeJobQueueContracts",
            "pub visibility_timeout: String,",
            "pub dead_letter: String,",
            "pub rollback_target: String,",
            "pub in_flight_rollback_policy: String,",
            "pub dual_completion_window: String,",
            "pub stop_line: String,",
        ),
        "restore_trigger_keeps_python_runtime_stop_line": _has_all(
            json.dumps(rows["restore_trigger_to_python_taskiq"], sort_keys=True),
            "app.services.backup:restore_user_task",
            "python TaskIQ restore worker",
            "RUST_RESTORE_EXECUTOR_ENABLED is false",
            "Rust executor candidate uses job_id + filename",
            "Default exact restore trigger ingress remains Python restore runtime unless RUST_RESTORE_EXECUTOR_ENABLED is explicitly enabled",
            "already-enqueued Python restore_user_task jobs remain on Python",
            "Rust restore executor and Python restore_user_task must not run in parallel",
        ),
        "restore_artifact_keeps_flag_gated_rust_restore_truth": _has_all(
            json.dumps(rows["restore_artifact_execute"], sort_keys=True),
            "rust restore-worker candidate path",
            "rust AsyncJob restore closeout plus Rust vector-rebuild follow-up enqueue",
            "job_id + filename",
            "rust-restore-artifact-dead-letter",
            "flag-gated Rust worker path",
            "does not prove old Python restore stop-consuming",
            "storage/artifact ownership transfer",
            "restore/import public family readiness",
            "broad /api cutover",
            "Python retirement",
        ),
        "scheduler_contract_keeps_no_rust_scheduler_truth": _has_all(
            json.dumps(rows["python_scheduler_cron_domains"], sort_keys=True),
            "python TaskIQ scheduler",
            "backup_cron_task / diary_cron_task / moment_cron_task",
            "Rust scheduler lock scaffold exists",
            "no production leader-election key is wired yet",
            "Rust has no production scheduler owner",
            "live Redis duplicate-suppression proof",
            "Python scheduler as sole production producer",
            "must not both emit the same schedule_key minute",
        ),
        "scheduler_handoff_contract_keeps_decision_evidence_nonclaim": _has_all(
            json.dumps(rows["scheduler_handoff_evidence"], sort_keys=True),
            "rust-scheduler-handoff-evidence",
            "rust.scheduler_handoff.evaluate",
            "backup_cron / moments_cron / diary_cron",
            "Python TaskIQ scheduler remains current production and rollback producer",
            "job-semantics approval",
            "live scheduler uniqueness",
            "Redis SET PX NX acquisition",
            "duplicate-probe owner evidence",
            "owner-checked release evidence",
            "Python old-emitter shutdown",
            "no-dual-scheduler",
            "same schedule key and lock key",
            "rollback-target evidence",
            "before any backup/moments/diary Rust scheduler owner adoption",
            "does not acquire production cron locks",
            "does not dispatch scheduled jobs",
            "does not disable Python emitters",
            "does not prove live duplicate-suppression under production cron",
            "does not transfer scheduler ownership",
            "does not retire Python",
        ),
        "table_fill_all_keeps_python_runtime_truth": _has_all(
            json.dumps(rows["memory_rebuild_table_fill_all"], sort_keys=True),
            "app.services.memory_rebuild:memory_rebuild_task",
            "python TaskIQ worker",
            "Rust vectors-mode runtime does not migrate table_fill/all",
        ),
        "table_fill_handoff_contract_keeps_decision_evidence_nonclaim": _has_all(
            json.dumps(rows["memory_rebuild_table_fill_handoff_evidence"], sort_keys=True),
            "rust-memory-rebuild-table-fill-handoff-evidence",
            "rust.memory_rebuild.table_fill_handoff.evaluate",
            "table_fill / all memory rebuild modes",
            "Python memory_rebuild_task remains current production and rollback producer/consumer",
            "Rust table-fill runtime parity",
            "finalize/token follow-up parity",
            "Python old-emitter shutdown",
            "queue partition",
            "no-dual-consumer",
            "in-flight rollback policy",
            "rollback-target evidence",
            "before any table_fill/all Rust queue adoption",
            "does not enqueue table_fill/all Rust jobs",
            "does not disable Python producers",
            "does not change TaskIQ discovery",
            "does not wire Rust queues to production",
            "does not migrate table-fill runtime ownership",
            "does not transfer public memory route ownership",
            "does not retire Python",
        ),
        "runtime_contracts_record_in_flight_policy_and_dual_completion_for_every_domain": all(
            _has_all(
                json.dumps(row, sort_keys=True),
                "in_flight_rollback_policy",
                "dual_completion_window",
            )
            and str(row.get("in_flight_rollback_policy", "")).startswith(
                ("drain:", "fail:", "requeue:")
            )
            and str(row.get("dual_completion_window", "")).startswith(
                ("forbidden:", "forbidden by contract only:")
            )
            for row in rows.values()
        ),
        "runtime_contracts_make_key_in_flight_policies_executable": _has_all(
            json.dumps(rows, sort_keys=True),
            "active Rust export job_id finishes",
            "active Rust backup job_id/target_date finishes",
            "active Rust cleanup envelopes finish/retry/dead-letter",
            "adapter candidate has no production in-flight work",
            "must choose drain/fail/requeue per domain before wiring",
            "must not both write/close out the same export AsyncJob job_id",
            "must not both write/close out the same backup AsyncJob job_id",
            "must not both delete for the same retention_days/requested_at cleanup envelope",
        ),
        "moments_worker_contract_keeps_nonclaim_stop_line": _has_all(
            json.dumps(rows["moments_publish_ai_reply"], sort_keys=True),
            "rust-moments-worker",
            "rust.moments.publish.execute / rust.moments.ai_reply.execute",
            "Python moment_publish_task and moment_ai_reply_task remain production owners",
            "moment_publish:{request_key}:{user_id}:{character_id}:{trigger_type}",
            "moment_ai_reply:{interaction_id}",
            "rust-moments-worker-dead-letter",
            "future active Rust moments envelopes must finish/retry/dead-letter",
            "must not both create or close out the same AIMoment/AIMomentInteraction identity",
            "not LLM generation",
            "Python worker shutdown",
            "Python retirement",
        ),
        "diary_worker_contract_keeps_nonclaim_stop_line": _has_all(
            json.dumps(rows["diary_generation"], sort_keys=True),
            "rust-diary-worker",
            "rust.diary.generate.execute",
            "Python diary_generation_task remains production owner",
            "diary_generation:{target_date}:{user_id}:{character_id}",
            "rust-diary-worker-dead-letter",
            "future active Rust diary envelopes must finish/retry/dead-letter",
            "must not both create or close out the same user_id/character_id/target_date diary identity",
            "not LLM generation",
            "Python worker shutdown",
            "Python retirement",
        ),
        "rust_worker_lanes_keep_nonclaim_stop_lines": _has_all(
            json.dumps(rows, sort_keys=True),
            "rust-memory-rebuild",
            "rust-export-artifact",
            "rust-backup-artifact",
            "Redis BRPOPLPUSH claims into rust-export-artifact-processing",
            "writes a 300000 ms lease deadline into rust-export-artifact-processing-deadline",
            "Redis BRPOPLPUSH claims into rust-backup-artifact-processing",
            "writes a 300000 ms lease deadline into rust-backup-artifact-processing-deadline",
            "Redis BRPOPLPUSH claims into rust-restore-artifact-processing",
            "writes a 300000 ms lease deadline into rust-restore-artifact-processing-deadline",
            "successful execution removes the processing payload and clears the processing-deadline index",
            "failed candidate envelopes are removed from processing, cleared from processing-deadline",
            "malformed or wrong-task processing payloads are removed into rust-export-artifact-dead-letter with diagnostic metadata",
            "malformed or wrong-task processing payloads are removed into rust-backup-artifact-dead-letter with diagnostic metadata",
            "malformed or wrong-task processing payloads are removed into rust-restore-artifact-dead-letter with diagnostic metadata",
            "clear the processing-deadline index",
            "expired processing-deadline entries move one processing payload back to rust-export-artifact per worker-loop iteration",
            "expired processing-deadline entries move one processing payload back to rust-backup-artifact per worker-loop iteration",
            "expired processing-deadline entries move one processing payload back to rust-restore-artifact per worker-loop iteration",
            "rust-export-artifact-dead-letter",
            "rust-backup-artifact-dead-letter",
            "rust-restore-artifact-dead-letter",
            "3-attempt message contract",
            "not storage/artifact owner handoff",
            "does not prove backup storage/artifact ownership",
            "generic reliable-queue adoption for all domains",
            "public /api/v1/memory traffic remain Python-owned",
        ),
        "reliable_queue_scaffold_keeps_prep_only_stop_line": _has_all(
            json.dumps(rows["reliable_queue_scaffold"], sort_keys=True),
            "rust-reliable-queue-scaffold",
            "rust.reliable_queue.claim_ack_retry_dead_letter",
            "availability-gated Lua claim",
            "RPOPLPUSH",
            "available_at_epoch_ms-gated claim plans",
            "claim-cycle summaries that report the expired requeue batch before the next claim",
            "processing-deadline sorted-set index",
            "cleared on ack/retry/dead-letter",
            "expired processing-payload requeue primitives",
            "bounded batch drain",
            "read-only depth snapshots",
            "ready/processing/dead-letter/deadline lanes",
            "LREM",
            "LPUSH retry/dead-letter",
            "dead-letter invalid processing payloads",
            "raw payload",
            "adapter candidate",
            "generic reliable queue is not yet wired to all production queues",
            "existing production worker dequeue paths",
            "Phase 2 prep only",
            "does not replace TaskIQ",
            "scheduler ownership",
            "production job runtime",
        ),
        "scheduler_lock_scaffold_keeps_prep_only_stop_line": _has_all(
            json.dumps(rows["scheduler_lock_scaffold"], sort_keys=True),
            "rust-scheduler-lock-scaffold",
            "rust.scheduler_lock.acquire_or_suppress_duplicate",
            "Python TaskIQ scheduler remains production producer",
            "domain + schedule_key + run_at_epoch_ms",
            "SET PX NX lock writes",
            "not wired to production cron",
            "Phase 2 prep only",
            "does not replace Python TaskIQ scheduler",
            "live duplicate-suppression under production cron",
            "diary/moments/full cron ownership",
            "retire Python",
        ),
        "maintenance_cleanup_has_rust_trigger_worker_candidate_without_retirement_claim": _has_all(
            json.dumps(rows["maintenance_error_log_cleanup"], sort_keys=True),
            "rust-maintenance-error-log-cleanup",
            "rust.maintenance.error_log_cleanup.execute",
            "Rust admin cleanup trigger",
            "Rust maintenance worker candidate path",
            "maintenance_error_log_cleanup:{retention_days}:{requested_at_epoch_seconds}",
            "processing-queue ack plus 3-attempt retry/dead-letter message contract",
            "Redis BRPOPLPUSH claims into rust-maintenance-error-log-cleanup-processing",
            "writes a 300000 ms lease deadline into rust-maintenance-error-log-cleanup-processing-deadline",
            "successful execution removes the processing payload and clears the processing-deadline index",
            "failed candidate envelopes are removed from processing, cleared from processing-deadline",
            "malformed or wrong-task processing payloads are removed into rust-maintenance-error-log-cleanup-dead-letter with diagnostic metadata",
            "expired processing-deadline entries move one processing payload back to rust-maintenance-error-log-cleanup per worker-loop iteration",
            "processing-deadline lease-index",
            "rust-maintenance-error-log-cleanup-dead-letter",
            "live operational promotion still not proven",
            "Python admin cleanup route and Python TaskIQ worker",
            "Python stop-consuming",
            "Python retirement remain unproven",
        ),
    }


def audit_runtime_job_queue_contracts_probe_source(source: str) -> dict[str, bool]:
    normalized = _normalize(source)
    return {
        "probe_materializes_runtime_job_queue_contracts_json": _has_all(
            normalized,
            "runtime_job_queue_contracts_probe [--compact]",
            "fn materialize_runtime_job_queue_contracts_json(pretty: bool)",
            "let contracts = runtime_job_queue_contracts();",
            "serde_json::to_string_pretty(&contracts)",
            "serde_json::to_string(&contracts)",
            "println!(\"{}\", materialize_runtime_job_queue_contracts_json(pretty)?)",
        ),
        "probe_supports_compact_machine_readable_output": _has_all(
            normalized,
            '"--compact" => pretty = false',
            '"-h" | "--help"',
            "unexpected argument: {arg}",
        ),
        "probe_round_trip_tests_bind_to_library_contracts": _has_all(
            normalized,
            "probe_json_round_trips_to_runtime_job_queue_contracts",
            "compact_probe_output_remains_parseable",
            "use blackbox_api_shell::{RuntimeJobQueueContracts, runtime_job_queue_contracts};",
            "let contracts: RuntimeJobQueueContracts =",
            "serde_json::from_str(&json).expect(\"probe output should parse\")",
            "serde_json::from_str(&json).expect(\"compact output should parse\")",
            "assert_eq!(contracts, runtime_job_queue_contracts())",
            "assert!(json.contains(\"reliable_queue_scaffold\"))",
            "assert!(json.contains(\"scheduler_lock_scaffold\"))",
        ),
        "probe_stays_below_runtime_handoff": (
            "redis::" not in source
            and "sqlx" not in source
            and "TaskIQ" not in source
            and "AsyncJob" not in source
            and "worker" not in source.lower()
        ),
    }


def audit_reliable_queue_scaffold_source(source: str) -> dict[str, bool]:
    return {
        "pure_contract_types_cover_claim_ack_retry_dead_letter": _has_all(
            source,
            "pub struct ReliableQueueMessage",
            "pub struct ReliableQueueLease",
            "pub struct ReliableQueueAck",
            "pub struct ReliableQueueDeadLetter",
            "pub enum ReliableQueueFailureDisposition",
            "build_reliable_queue_message",
            "claim_reliable_queue_message",
            "acknowledge_reliable_queue_message",
            "acknowledge_reliable_queue_message_at",
            "handle_reliable_queue_failure",
            "validate_reliable_queue_live_lease",
            "lease_is_expired",
            "ReliableQueueLeaseError::ExpiredLease",
            "reliable_queue_timed_ack_and_failure_reject_expired_lease",
        ),
        "message_validation_keeps_idempotency_and_attempt_budget_explicit": _has_all(
            source,
            "EmptyDomain",
            "EmptyTaskName",
            "EmptyIdempotencyKey",
            "InvalidMaxAttempts",
            "max_attempts == 0",
            "idempotency_key.trim().is_empty()",
        ),
        "failure_reason_validation_keeps_retry_dead_letter_diagnostics_explicit": _has_all(
            source,
            "EmptyFailureReason",
            "NonCanonicalFailureReason",
            "validate_reliable_queue_failure_reason",
            "reason.trim().is_empty()",
            "reason != reason.trim()",
            "validate_reliable_queue_failure_reason(&error)?",
            "failure_reason: String",
            "failure_reason: error",
            "reliable_queue_failure_requires_explicit_canonical_reason",
        ),
        "scaffold_is_not_production_runtime_integration": (
            "redis::" not in source
            and "sqlx" not in source
            and "AsyncJob" not in source
            and "TaskIQ" not in source
            and "BRPOP" not in source
        ),
    }


def audit_reliable_queue_redis_adapter_source(source: str) -> dict[str, bool]:
    return {
        "redis_adapter_exposes_claim_ack_retry_dead_letter_plans": _has_all(
            source,
            "pub struct RedisReliableQueueNames",
            "pub struct RedisReliableQueueClaimPlan",
            "pub struct RedisReliableQueueRetryPlan",
            "pub struct RedisReliableQueueDeadLetterPlan",
            "pub enum RedisReliableQueueFailurePlan",
            "RedisReliableQueueStore",
            "build_redis_reliable_queue_claim_plan",
            "RedisReliableQueueClaimCyclePlan",
            "claim_next_after_requeueing_expired",
            "build_redis_reliable_queue_claim_cycle_plan",
            "build_redis_reliable_queue_failure_plan",
            "build_redis_reliable_queue_ack",
            "build_redis_reliable_queue_ack_at",
            "pub async fn ack_at(",
            "validate_ack_matches_lease",
            "RedisReliableQueueError::ExpiredLease",
            "reliable_queue_redis_timed_ack_and_failure_reject_expired_lease",
        ),
        "redis_adapter_materializes_available_claim_lrem_lpush_shape": _has_all(
            source,
            "CLAIM_AVAILABLE_MESSAGE_SCRIPT",
            "REQUEUE_EXPIRED_PROCESSING_MESSAGE_SCRIPT",
            'redis.call("LINDEX"',
            'redis.call("ZRANGEBYSCORE"',
            "pcall(cjson.decode",
            "available_at_epoch_ms",
            'redis.call("RPOPLPUSH"',
            'redis.call("ZADD"',
            'redis.call("LREM"',
            'redis.call("ZREM"',
            ".lpush(",
            "processing_deadline_set_name",
            "RedisReliableQueueExpiredRequeuePlan",
            "RedisReliableQueueExpiredRequeueBatch",
            "expired_requeue_batch",
            "ClaimProcessingKeyMismatch",
            "ExpiredRequeueQueueMismatch",
            "ClaimQueueMismatch",
            "RedisReliableQueueDepths",
            "requeue_one_expired_processing_payload",
            "requeue_expired_processing_payloads",
            "observe_depths",
            "build_redis_reliable_queue_depths",
            ".llen(",
            ".zcard(",
            "max_messages",
            "RedisReliableQueueInvalidProcessingLease",
            "RedisReliableQueueInvalidDeadLetter",
            "build_redis_reliable_queue_invalid_dead_letter_plan",
            "dead_letter_invalid_processing_payload",
            "default_redis_reliable_queue_names",
        ),
        "redis_adapter_stays_below_production_runtime_wiring": (
            "TaskIQ" not in source
            and "scheduler" not in source.lower()
            and "scheduler_lock" not in source
        ),
    }


def audit_scheduler_lock_scaffold_source(source: str) -> dict[str, bool]:
    return {
        "pure_contract_types_cover_acquire_suppress_and_retry": _has_all(
            source,
            "pub struct SchedulerLeaseRequest",
            "pub struct SchedulerLease",
            "pub struct SchedulerLeaseObservation",
            "pub enum SchedulerLeaseDecision",
            "Acquired",
            "DuplicateSuppressed",
            "ExpiredCanRetry",
            "ObservationMismatch",
            "expected_lock_key: String",
            "observed_lock_key: String",
            "existing.lock_key != lock_key",
            "scheduler_lease_rejects_mismatched_existing_lock_observation",
            "build_scheduler_lease_request",
            "decide_scheduler_lease",
            "scheduler_lock_key",
        ),
        "request_validation_keeps_domain_schedule_owner_ttl_explicit": _has_all(
            source,
            "EmptyDomain",
            "EmptyScheduleKey",
            "EmptyOwnerId",
            "InvalidTtl",
            "ttl_ms <= 0",
        ),
        "scaffold_is_not_production_scheduler_integration": (
            "redis::" not in source
            and "sqlx" not in source
            and "TaskIQ" not in source
            and "SET NX" not in source
        ),
    }


def audit_scheduler_lock_redis_adapter_source(source: str) -> dict[str, bool]:
    return {
        "redis_adapter_materializes_set_px_nx_shape": _has_all(
            source,
            "pub struct RedisSchedulerLockWrite",
            "pub struct RedisSchedulerLeaseStore",
            "build_redis_scheduler_lock_write",
            'redis::cmd("SET")',
            ".arg(write.ttl_mode)",
            ".arg(write.ttl_ms)",
            ".arg(write.condition)",
            '"PX"',
            '"NX"',
        ),
        "redis_adapter_reports_duplicate_without_claiming_scheduler_transfer": _has_all(
            source,
            "DuplicateSuppressed",
            'redis::cmd("PTTL")',
            "current_owner_id",
            "expires_at_epoch_ms",
        ),
        "redis_adapter_materializes_owner_checked_release_without_claiming_scheduler_transfer": _has_all(
            source,
            "pub struct RedisSchedulerLockRelease",
            "build_redis_scheduler_lock_release",
            "release_if_owner",
            "RELEASE_LOCK_IF_OWNER_SCRIPT",
            'redis.call("GET", KEYS[1])',
            "if current_owner ~= ARGV[1] then",
            'redis.call("DEL", KEYS[1])',
            "ReleaseOwnerMismatch",
            "owner_matches_before_del",
        ),
        "redis_adapter_does_not_reference_python_scheduler_or_cron_domains": (
            "taskiq_scheduler" not in source
            and "backup_cron_task" not in source
            and "diary_cron_task" not in source
            and "moment_cron_task" not in source
        ),
    }



def audit_worker_owner_flip_guard_source(source: str) -> dict[str, bool]:
    normalized = _normalize(source)
    return {
        "worker_owner_flip_guard_declares_supported_domain_gate": _has_all(
            normalized,
            "pub const WORKER_OWNER_FLIP_GUARD_STOP_LINE: &str =",
            "pub const SUPPORTED_WORKER_OWNER_FLIP_DOMAINS: [&str; 8] = [",
            '"memory_writeback_finalize",',
            '"memory_rebuild_table_fill_all",',
            '"export_artifact_execute",',
            '"backup_artifact_execute",',
            '"restore_executor",',
            '"maintenance_error_log_cleanup",',
            '"moments_publish_ai_reply",',
            '"diary_generation",',
            "pub struct WorkerOwnerFlipGuardInput",
            "pub struct WorkerOwnerFlipGuardDecision",
            "pub fn evaluate_worker_owner_flip_guard(",
            "SUPPORTED_WORKER_OWNER_FLIP_DOMAINS.contains(&domain)",
            "rust_worker_owner_flip_allowed: bool",
        ),
        "worker_owner_flip_guard_requires_pre_flip_evidence": _has_all(
            normalized,
            "rust_worker_runtime_ready: bool",
            "reliable_queue_or_visibility_timeout_ready: bool",
            "retry_dead_letter_policy_ready: bool",
            "python_old_consumer_shutdown_proven: bool",
            "queue_drain_observed: bool",
            "no_dual_consumer_observed: bool",
            "status_closeout_parity_proven: bool",
            "in_flight_rollback_policy_recorded: bool",
            "rollback_target_verified: bool",
            "Rust worker runtime readiness is not proven",
            "reliable queue or visibility-timeout readiness is not proven",
            "retry/dead-letter policy is not proven",
            "Python old-consumer shutdown proof is missing",
            "queue drain observation is missing",
            "no-dual-consumer evidence is missing",
            "status closeout parity is not proven",
            "in-flight rollback policy is not recorded",
            "Python rollback target verification is missing",
        ),
        "worker_owner_flip_guard_stop_line_keeps_nonclaims_explicit": _has_all(
            normalized,
            "Phase 2 prep only",
            "Rust worker readiness",
            "reliable queue or visibility-timeout readiness",
            "retry/dead-letter policy",
            "Python old-consumer shutdown",
            "queue drain observation",
            "no-dual-consumer evidence",
            "status closeout parity",
            "in-flight rollback policy",
            "rollback-target verification",
            "does not stop Python workers",
            "drain queues",
            "switch dequeue roles",
            "wire the reliable-queue adapter to production",
            "execute jobs",
            "transfer storage/artifact or auto-generation ownership",
            "retire Python",
        ),
        "worker_owner_flip_guard_requires_rollback_policy": _has_all(
            normalized,
            "drain or requeue active owner queue",
            "forbid dual consumers for the same job identity",
            "preserve status closeout ownership",
            "verify Python rollback target",
        ),
    }


def audit_worker_handoff_evidence_source(source: str) -> dict[str, bool]:
    normalized = _normalize(source)
    return {
        "worker_handoff_evidence_declares_packet_and_decision": _has_all(
            normalized,
            "pub const WORKER_HANDOFF_EVIDENCE_STOP_LINE: &str =",
            "pub struct WorkerQueueDrainObservation",
            "pub struct WorkerNoDualConsumerObservation",
            "pub struct WorkerHandoffEvidenceInput",
            "pub struct WorkerHandoffEvidenceDecision",
            "pub fn evaluate_worker_handoff_evidence(",
            "evaluate_worker_owner_flip_guard(guard_input)",
            "worker_handoff_evidence_ready: bool",
        ),
        "worker_handoff_evidence_requires_drain_and_old_owner_observation": _has_all(
            normalized,
            "rust_ready_queue_name: String",
            "rust_ready_queue_depth: u64",
            "rust_processing_queue_name: String",
            "rust_processing_queue_depth: u64",
            "rust_processing_deadline_set_name: String",
            "rust_processing_deadline_depth: u64",
            "rust_dead_letter_queue_name: String",
            "rust_dead_letter_queue_depth_observed: bool",
            "expired_processing_requeue_evidence: String",
            "old_owner_queue_name: String",
            "old_owner_domain_depth: u64",
            "old_owner_domain_filter_evidence: String",
            "!has_identity_material(&old_owner_domain_filter_evidence)",
            "has_evidence(&observation.expired_processing_requeue_evidence)",
            "has_evidence(&observation.old_owner_domain_filter_evidence)",
            "worker_handoff_typed_queue_drain_rejects_separator_only_old_owner_filter_evidence",
            "observation.rust_ready_queue_depth == 0",
            "observation.rust_processing_queue_depth == 0",
            "observation.rust_processing_deadline_depth == 0",
            "observation.old_owner_domain_depth == 0",
        ),
        "worker_handoff_evidence_requires_no_dual_consumer_observation": _has_all(
            normalized,
            "rust_consumer_identity: String",
            "python_consumer_identity: String",
            "python_consumer_stopped: bool",
            "rust_consumer_single_owner: bool",
            "evidence_ref: String",
            "&& observation.python_consumer_stopped && observation.rust_consumer_single_owner",
        ),
        "worker_handoff_evidence_maps_to_owner_flip_guard_inputs": _has_all(
            normalized,
            "fn has_identity_material(value: &str) -> bool",
            "!value.trim().is_empty() && has_identity_material(value)",
            "rust_worker_runtime_ready: has_evidence(&input.rust_worker_runtime_evidence)",
            "reliable_queue_or_visibility_timeout_ready: has_evidence(",
            "retry_dead_letter_policy_ready: has_evidence(&input.retry_dead_letter_policy_evidence)",
            "python_old_consumer_shutdown_proven: has_evidence(",
            "queue_drain_observed: queue_drain_observed(&input.queue_drain_observation)",
            "no_dual_consumer_observed: no_dual_consumer_observed(",
            "status_closeout_parity_proven: has_evidence(&input.status_closeout_parity_evidence)",
            "in_flight_rollback_policy_recorded: has_evidence(",
            "worker_rollback_policy_strategy(&input.in_flight_rollback_policy_evidence).is_some()",
            "rollback_target_verified: has_evidence(&input.rollback_target_evidence)",
            "worker_rollback_target_strategy(&input.domain, &input.rollback_target_evidence)",
            "worker_handoff_evidence_blocks_separator_only_proof_refs",
        ),
        "worker_handoff_evidence_requires_explicit_rollback_strategy": _has_all(
            normalized,
            "pub enum WorkerRollbackPolicyStrategy",
            "Drain",
            "Fail",
            "Requeue",
            "pub fn worker_rollback_policy_strategy(",
            '"drain" => Some(WorkerRollbackPolicyStrategy::Drain)',
            '"fail" => Some(WorkerRollbackPolicyStrategy::Fail)',
            '"requeue" => Some(WorkerRollbackPolicyStrategy::Requeue)',
            "worker_handoff_evidence_blocks_vague_rollback_policy_text",
        ),
        "worker_handoff_evidence_requires_explicit_domain_rollback_target_strategy": _has_all(
            normalized,
            "pub enum WorkerRollbackTargetStrategy",
            "PythonBackupUserTask",
            "PythonRestoreUserTask",
            "pub fn worker_rollback_target_strategy(",
            "fn worker_rollback_target_matches_domain(",
            '"python_backup_user_task" => WorkerRollbackTargetStrategy::PythonBackupUserTask',
            '"python_restore_user_task" => WorkerRollbackTargetStrategy::PythonRestoreUserTask',
            "worker_handoff_evidence_accepts_only_explicit_domain_rollback_target_strategies",
            "worker_handoff_evidence_blocks_vague_rollback_target_text",
            "worker_handoff_evidence_blocks_wrong_domain_rollback_target_text",
        ),
        "worker_handoff_evidence_stop_line_keeps_nonclaims_explicit": _has_all(
            normalized,
            "Phase 2 decision evidence only",
            "Rust worker runtime evidence",
            "reliable-queue or visibility-timeout evidence",
            "retry/dead-letter evidence",
            "Python old-consumer shutdown evidence",
            "queue-drain observation with processing-deadline depth",
            "expired-processing requeue",
            "claim-cycle evidence",
            "no-dual-consumer observation",
            "rollback-target evidence",
            "does not stop Python workers",
            "drain queues by itself",
            "switch dequeue roles",
            "wire reliable queues to production workers",
            "execute jobs",
            "transfer storage/artifact ownership",
            "retire Python",
        ),
    }


def audit_memory_rebuild_table_fill_handoff_evidence_source(source: str) -> dict[str, bool]:
    normalized = _normalize(source)
    return {
        "table_fill_handoff_evidence_declares_packet_and_decision": _has_all(
            normalized,
            "pub const MEMORY_REBUILD_TABLE_FILL_HANDOFF_EVIDENCE_STOP_LINE: &str =",
            "pub struct MemoryRebuildTableFillQueuePartitionObservation",
            "pub struct MemoryRebuildTableFillNoDualConsumerObservation",
            "pub struct MemoryRebuildTableFillHandoffEvidenceInput",
            "pub struct MemoryRebuildTableFillHandoffEvidenceDecision",
            "pub fn evaluate_memory_rebuild_table_fill_handoff_evidence(",
            "evaluate_memory_rebuild_owner_flip_guard(guard_input)",
            "table_fill_handoff_evidence_ready: bool",
        ),
        "table_fill_handoff_evidence_requires_queue_partition_observation": _has_all(
            normalized,
            "rust_queue_name: String",
            "rust_ready_queue_depth: u64",
            "rust_processing_queue_name: String",
            "rust_processing_queue_depth: u64",
            "old_owner_queue_name: String",
            "old_owner_domain_depth: u64",
            "same_async_job_checked: bool",
            "evidence_ref: String",
            "!has_identity_material(&evidence_ref)",
            "observation.rust_ready_queue_depth == 0",
            "observation.rust_processing_queue_depth == 0",
            "observation.old_owner_domain_depth == 0",
            "observation.same_async_job_checked",
            "has_evidence(&observation.evidence_ref)",
            "table_fill_typed_queue_partition_rejects_separator_only_evidence_ref",
        ),
        "table_fill_handoff_evidence_requires_no_dual_consumer_observation": _has_all(
            normalized,
            "rust_consumer_identity: String",
            "python_consumer_identity: String",
            "python_consumer_stopped: bool",
            "rust_consumer_single_owner: bool",
            "same_async_job_checked: bool",
            "&& observation.python_consumer_stopped",
            "&& observation.rust_consumer_single_owner",
            "&& observation.same_async_job_checked",
        ),
        "table_fill_handoff_evidence_maps_to_owner_flip_guard_inputs": _has_all(
            normalized,
            "fn has_identity_material(value: &str) -> bool",
            "!value.trim().is_empty() && has_identity_material(value)",
            "rust_table_fill_runtime_ready: has_evidence(&input.rust_table_fill_runtime_evidence)",
            "rust_finalize_followup_ready: has_evidence(&input.rust_finalize_followup_evidence)",
            "python_old_emitter_shutdown_proven: has_evidence(",
            "queue_partition_observed: queue_partition_observed(&input.queue_partition_observation)",
            "no_dual_consumer_observed: no_dual_consumer_observed(",
            "in_flight_rollback_policy_recorded: has_evidence(&input.in_flight_rollback_policy_evidence) && memory_rebuild_table_fill_rollback_policy_strategy( &input.in_flight_rollback_policy_evidence, ) .is_some()",
            "rollback_target_verified: has_evidence(&input.rollback_target_evidence)",
            "memory_rebuild_table_fill_rollback_target_strategy( &input.mode, &input.rollback_target_evidence, ) .is_some()",
            "table_fill_handoff_evidence_blocks_separator_only_proof_refs",
        ),
        "table_fill_handoff_evidence_requires_explicit_rollback_policy_strategy": _has_all(
            normalized,
            "pub enum MemoryRebuildTableFillRollbackPolicyStrategy",
            "Drain",
            "Fail",
            "Requeue",
            "pub fn memory_rebuild_table_fill_rollback_policy_strategy(",
            '"drain" => Some(MemoryRebuildTableFillRollbackPolicyStrategy::Drain)',
            '"fail" => Some(MemoryRebuildTableFillRollbackPolicyStrategy::Fail)',
            '"requeue" => Some(MemoryRebuildTableFillRollbackPolicyStrategy::Requeue)',
            "table_fill_handoff_evidence_blocks_vague_rollback_policy_text",
        ),

        "table_fill_handoff_evidence_requires_explicit_rollback_target_strategy": _has_all(
            normalized,
            "memory_rebuild_table_fill_rollback_target_strategy( &input.mode, &input.rollback_target_evidence, ) .is_some()",
            "pub enum MemoryRebuildTableFillRollbackTargetStrategy",
            "PythonMemoryRebuildTask",
            "pub fn memory_rebuild_table_fill_rollback_target_strategy(",
            '"python_memory_rebuild_task" => {',
            "table_fill_handoff_evidence_blocks_vague_rollback_target_text",
            "table_fill_handoff_evidence_blocks_wrong_target_token",
            "table_fill_handoff_evidence_accepts_only_explicit_rollback_target_strategy",
        ),
        "table_fill_handoff_evidence_stop_line_keeps_nonclaims_explicit": _has_all(
            normalized,
            "Phase 2 decision evidence only",
            "Rust table-fill runtime parity evidence",
            "finalize/token follow-up evidence",
            "Python old-emitter shutdown evidence",
            "queue partition observation",
            "no-dual-consumer observation",
            "rollback-target evidence",
            "does not enqueue table_fill/all Rust jobs",
            "disable Python producers",
            "change TaskIQ discovery",
            "wire Rust queues to production",
            "migrate table-fill runtime ownership",
            "transfer public memory route ownership",
            "retire Python",
        ),
        "table_fill_handoff_evidence_has_no_runtime_io": (
            "redis::" not in source
            and "sqlx" not in source
            and "PgPool" not in source
            and ".lpush(" not in source
            and "memory_rebuild_task.kiq" not in source
        ),
    }


def audit_scheduler_handoff_evidence_source(source: str) -> dict[str, bool]:
    normalized = _normalize(source)
    return {
        "scheduler_handoff_evidence_declares_packet_and_decision": _has_all(
            normalized,
            "pub const SCHEDULER_HANDOFF_EVIDENCE_STOP_LINE: &str =",
            "pub struct SchedulerUniquenessObservation",
            "pub enum SchedulerUniquenessObservationBuildError",
            "pub enum SchedulerNoDualObservationBuildError",
            "pub struct SchedulerNoDualObservation",
            "pub struct SchedulerHandoffEvidenceInput",
            "pub struct SchedulerHandoffEvidenceDecision",
            "pub fn build_scheduler_uniqueness_observation(",
            "pub fn build_scheduler_no_dual_observation(",
            "pub fn evaluate_scheduler_handoff_evidence(",
            "evaluate_scheduler_owner_flip_guard(guard_input)",
            "scheduler_handoff_evidence_ready: bool",
        ),
        "scheduler_handoff_evidence_requires_live_uniqueness_observation": _has_all(
            normalized,
            "lock_key: String",
            "domain: String",
            "schedule_key: String",
            "run_at_epoch_ms: i64",
            "rust_scheduler_owner_id: String",
            "redis_set_px_nx_acquired: bool",
            "duplicate_suppressed: bool",
            "duplicate_probe_current_owner_id: String",
            "duplicate_probe_remaining_ttl_ms: i64",
            "observed_single_owner: bool",
            "evidence_ref: String",
            "|| !has_identity_material(&evidence_ref) { return Err(SchedulerUniquenessObservationBuildError::MissingEvidenceRef);",
            "owner_checked_release_evidence: String",
            "has_evidence(&observation.domain)",
            "has_evidence(&observation.evidence_ref)",
            "observation.redis_set_px_nx_acquired",
            "observation.duplicate_suppressed",
            "observation.duplicate_probe_current_owner_id == observation.rust_scheduler_owner_id",
            "observation.duplicate_probe_remaining_ttl_ms > 0",
            "observation.observed_single_owner",
            "fn scheduler_uniqueness_observed_for_domain(",
            "observation.domain == domain",
            "scheduler_uniqueness_observation_builder_rejects_separator_only_evidence_ref",
        ),
        "scheduler_handoff_evidence_builder_binds_acquisition_to_duplicate_probe": _has_all(
            normalized,
            "SchedulerLeaseDecision::Acquired { lease } = acquisition_decision",
            "SchedulerLeaseDecision::DuplicateSuppressed",
            "lock_key,",
            "current_owner_id,",
            "expires_at_epoch_ms,",
            "lease.lock_key != *lock_key",
            "SchedulerUniquenessObservationBuildError::LockKeyMismatch",
            "lease.owner_id != *current_owner_id",
            "SchedulerUniquenessObservationBuildError::OwnerMismatch",
            "expires_at_epoch_ms.saturating_sub(observed_at_epoch_ms)",
            "SchedulerUniquenessObservationBuildError::NonPositiveRemainingTtl",
            "redis_set_px_nx_acquired: true",
            "duplicate_suppressed: true",
            "observed_single_owner: true",
        ),
        "scheduler_handoff_evidence_builder_derives_no_dual_from_uniqueness_observation": _has_all(
            normalized,
            "pub fn build_scheduler_no_dual_observation( uniqueness: &SchedulerUniquenessObservation,",
            "SchedulerNoDualObservationBuildError::UniquenessObservationMissing",
            "SchedulerNoDualObservationBuildError::MissingRustSchedulerIdentity",
            "SchedulerNoDualObservationBuildError::MissingPythonSchedulerIdentity",
            "SchedulerNoDualObservationBuildError::MissingEvidenceRef",
            "SchedulerNoDualObservationBuildError::PythonEmitterStillRunning",
            "SchedulerNoDualObservationBuildError::RustSchedulerNotSingleOwner",
            "SchedulerNoDualObservationBuildError::ScheduleKeyNotChecked",
            "if !scheduler_uniqueness_observed(uniqueness)",
            "|| !has_identity_material(&evidence_ref) { return Err(SchedulerNoDualObservationBuildError::MissingEvidenceRef);",
            "lock_key: uniqueness.lock_key.clone()",
            "schedule_key: uniqueness.schedule_key.clone()",
            "scheduler_no_dual_observation_builder_rejects_separator_only_evidence_ref",
        ),
        "scheduler_handoff_evidence_requires_no_dual_scheduler_observation": _has_all(
            normalized,
            "pub struct SchedulerNoDualObservation { pub lock_key: String, pub schedule_key: String,",
            "rust_scheduler_identity: String",
            "python_scheduler_identity: String",
            "python_emitter_stopped: bool",
            "rust_scheduler_single_owner: bool",
            "same_schedule_key_checked: bool",
            "fn no_dual_scheduler_observed( uniqueness: &SchedulerUniquenessObservation, observation: &SchedulerNoDualObservation, ) -> bool",
            "&& has_evidence(&observation.lock_key)",
            "&& has_evidence(&observation.schedule_key)",
            "&& has_evidence(&observation.evidence_ref)",
            "&& observation.lock_key == uniqueness.lock_key",
            "&& observation.schedule_key == uniqueness.schedule_key",
            "&& observation.python_emitter_stopped",
            "&& observation.rust_scheduler_single_owner",
            "&& observation.same_schedule_key_checked",
        ),
        "scheduler_handoff_evidence_maps_to_owner_flip_guard_inputs": _has_all(
            normalized,
            "fn has_identity_material(value: &str) -> bool",
            "!value.trim().is_empty() && has_identity_material(value)",
            "job_semantics_adr_approved: has_evidence(&input.job_semantics_approval_evidence)",
            "rust_scheduler_runtime_ready: has_evidence(&input.rust_scheduler_runtime_evidence)",
            "live_scheduler_uniqueness_proven: scheduler_uniqueness_observed_for_domain(",
            "&input.domain",
            ") && has_evidence(&input.owner_checked_release_evidence)",
            "python_old_emitter_shutdown_proven: has_evidence(",
            "no_dual_scheduler_observed: no_dual_scheduler_observed(",
            "&input.live_scheduler_uniqueness_observation",
            "&input.no_dual_scheduler_observation",
            "rollback_behavior_recorded: has_evidence(&input.rollback_behavior_evidence)",
            "scheduler_rollback_behavior_strategy(&input.rollback_behavior_evidence)",
            "in_flight_duplicate_policy_recorded: has_evidence(",
            "scheduler_duplicate_policy_strategy(",
            "&input.in_flight_duplicate_policy_evidence",
            "rollback_target_verified: has_evidence(&input.rollback_target_evidence)",
            "scheduler_rollback_target_strategy(&input.rollback_target_evidence).is_some()",
            "scheduler_handoff_evidence_blocks_separator_only_proof_refs",
        ),
        "scheduler_handoff_evidence_requires_explicit_rollback_behavior_strategy": _has_all(
            normalized,
            "pub enum SchedulerRollbackBehaviorStrategy",
            "RollbackToPython",
            "DisableRust",
            "SuppressDuplicate",
            "pub fn scheduler_rollback_behavior_strategy(",
            '"rollback_to_python" => Some(SchedulerRollbackBehaviorStrategy::RollbackToPython)',
            '"disable_rust" => Some(SchedulerRollbackBehaviorStrategy::DisableRust)',
            '"suppress_duplicate" => Some(SchedulerRollbackBehaviorStrategy::SuppressDuplicate)',
            "scheduler_handoff_evidence_blocks_vague_rollback_behavior_text",
        ),
        "scheduler_handoff_evidence_requires_explicit_duplicate_policy_strategy": _has_all(
            normalized,
            "pub enum SchedulerDuplicatePolicyStrategy",
            "Suppress",
            "Drain",
            "Fail",
            "pub fn scheduler_duplicate_policy_strategy(",
            '"suppress" => Some(SchedulerDuplicatePolicyStrategy::Suppress)',
            '"drain" => Some(SchedulerDuplicatePolicyStrategy::Drain)',
            '"fail" => Some(SchedulerDuplicatePolicyStrategy::Fail)',
            "scheduler_handoff_evidence_blocks_vague_duplicate_policy_text",
        ),
        "scheduler_handoff_evidence_requires_explicit_rollback_target_strategy": _has_all(
            normalized,
            "pub enum SchedulerRollbackTargetStrategy",
            "PythonTaskiqScheduler",
            "PythonCronEmitter",
            "pub fn scheduler_rollback_target_strategy(",
            '"python_taskiq_scheduler" => Some(SchedulerRollbackTargetStrategy::PythonTaskiqScheduler)',
            '"python_cron_emitter" => Some(SchedulerRollbackTargetStrategy::PythonCronEmitter)',
            "scheduler_handoff_evidence_blocks_vague_rollback_target_text",
        ),
        "scheduler_handoff_evidence_stop_line_keeps_nonclaims_explicit": _has_all(
            normalized,
            "Phase 2 decision evidence only",
            "job-semantics approval evidence",
            "live scheduler uniqueness observation",
            "Redis SET PX NX acquisition",
            "duplicate-probe owner evidence",
            "owner-checked release evidence",
            "Python old-emitter shutdown evidence",
            "no-dual-scheduler observation",
            "same schedule key and lock key",
            "rollback-target evidence",
            "does not acquire production cron locks",
            "dispatch scheduled jobs",
            "replace Python TaskIQ scheduler",
            "disable Python emitters",
            "prove live duplicate suppression",
            "transfer scheduler ownership",
            "retire Python",
        ),
    }

def audit_moments_diary_worker_contracts_source(source: str) -> dict[str, bool]:
    return {
        "worker_contracts_declare_task_domains_and_queue_policy": _has_all(
            source,
            "pub const MOMENTS_WORKER_DOMAIN: &str = \"moments_publish_ai_reply\";",
            "pub const DIARY_GENERATION_WORKER_DOMAIN: &str = \"diary_generation\";",
            "pub const MOMENT_PUBLISH_EXECUTE_TASK_NAME: &str = \"rust.moments.publish.execute\";",
            "pub const MOMENT_AI_REPLY_EXECUTE_TASK_NAME: &str = \"rust.moments.ai_reply.execute\";",
            "pub const DIARY_GENERATION_EXECUTE_TASK_NAME: &str = \"rust.diary.generate.execute\";",
            "pub const MOMENTS_WORKER_QUEUE_NAME: &str = \"rust-moments-worker\";",
            "pub const MOMENTS_WORKER_DEAD_LETTER_QUEUE_NAME: &str = \"rust-moments-worker-dead-letter\";",
            "pub const DIARY_WORKER_QUEUE_NAME: &str = \"rust-diary-worker\";",
            "pub const DIARY_WORKER_DEAD_LETTER_QUEUE_NAME: &str = \"rust-diary-worker-dead-letter\";",
            "MOMENTS_DIARY_WORKER_MAX_ATTEMPTS",
            "MOMENTS_DIARY_WORKER_VISIBILITY_TIMEOUT_MS",
            "MOMENTS_DIARY_WORKER_RETRY_DELAY_MS",
        ),
        "worker_contracts_materialize_payload_and_envelope_shapes": _has_all(
            source,
            "pub enum MomentsDiaryWorkerExecuteTask",
            "MomentPublish",
            "MomentAiReply",
            "DiaryGenerate",
            "pub struct MomentsDiaryWorkerRuntimeMessagePlan",
            "pub struct MomentsDiaryWorkerTaskEnvelope",
            "pub struct MomentsDiaryWorkerClaimInspection",
            "pub struct MomentsDiaryWorkerClaimAckPlan",
            "pub struct MomentsDiaryWorkerClaimFailurePlan",
            "pub struct MomentsDiaryWorkerExpiredRequeueInspection",
            "pub struct MomentsDiaryWorkerClaimCycleInspection",
            "pub enum MomentsDiaryWorkerFailureDisposition",
            "ReliableQueueMessage",
            "ReliableQueueLease",
            "ReliableQueueAck",
            "RedisReliableQueueClaimCyclePlan",
            "RedisReliableQueueExpiredRequeuePlan",
            "RedisReliableQueueFailurePlan",
            "build_reliable_queue_message",
            "build_redis_reliable_queue_ack",
            "build_redis_reliable_queue_failure_plan",
            "build_moment_publish_worker_message_plan",
            "build_moment_ai_reply_worker_message_plan",
            "build_diary_generation_worker_message_plan",
            "build_moments_diary_reliable_queue_message",
            "pub fn inspect_moments_diary_reliable_queue_claim(",
            "pub fn build_moments_diary_reliable_queue_ack_plan(",
            "pub fn build_moments_diary_reliable_queue_failure_plan(",
            "pub fn inspect_moments_diary_reliable_queue_claim_cycle(",
            "pub fn inspect_moments_diary_reliable_queue_claim_cycle_for_domain(",
            "build_moments_diary_worker_task_envelope",
            "parse_moments_diary_worker_task_envelope",
            "materialize_moments_diary_worker_failure_disposition",
            "validate_moments_diary_worker_task_envelope",
            "reliable_queue_message_preserves_worker_contract_identity_without_enqueueing",
            "reliable_queue_claim_inspection_materializes_validated_worker_envelope_without_execution",
            "reliable_queue_claim_ack_plan_targets_processing_payload_without_ack_mutation",
            "reliable_queue_claim_failure_plan_materializes_retry_without_retry_mutation",
            "reliable_queue_claim_failure_plan_materializes_dead_letter_without_dead_letter_mutation",
            "reliable_queue_claim_cycle_inspection_materializes_expired_requeue_and_claim_without_io",
            "reliable_queue_claim_cycle_inspection_accepts_empty_diary_cycle_without_claim",
            "reliable_queue_claim_cycle_inspection_accepts_configured_moments_and_diary_lanes",
            "reliable_queue_claim_cycle_inspection_for_domain_rejects_invalid_domain",
            "reliable_queue_claim_cycle_inspection_for_domain_rejects_mismatched_configured_requeue_lane",
            "reliable_queue_claim_cycle_inspection_rejects_mismatched_requeue_or_claim_lane",
            "reliable_queue_claim_cycle_inspection_rejects_malformed_requeue_payload",
        ),
        "worker_contracts_keep_idempotency_and_status_closeout_explicit": _has_all(
            source,
            "moment_publish:{request_key}:{user_id}:{character_id}",
            "moment_ai_reply:{interaction_id}",
            "diary_generation:{target_date}:{user_id}:{character_id}",
            "future Rust AIMoment publish closeout",
            "current Python moment_publish_task remains owner",
            "future Rust AIMomentInteraction reply closeout",
            "current Python moment_ai_reply_task remains owner",
            "future Rust AIDiaryEntry closeout",
            "current Python diary_generation_task remains owner",
            "TaskNamePayloadMismatch",
            "InvalidAttemptBudget",
            "PayloadSerialization",
            "ReliableQueueBuild",
            "ReliableQueueLeaseState",
            "ReliableQueueFailurePlan",
            "ReliableQueueClaimCyclePlan",
        ),
        "worker_contracts_keep_runtime_nonclaims_explicit": _has_all(
            source,
            "Phase 2 prep only",
            "do not call LLMs",
            "write AIMoment/AIMomentInteraction/AIDiaryEntry rows",
            "vectorize content",
            "stop Python workers",
            "drain TaskIQ",
            "no-dual-consumer production observation",
            "transfer scheduler/runtime ownership",
            "retire Python",
        ),
        "worker_contracts_have_no_direct_io_or_runtime_integration": (
            "redis::AsyncCommands" not in source
            and "redis::Client" not in source
            and "redis::Script" not in source
            and 'redis::cmd("' not in source
            and "sqlx" not in source
            and "generate_moment_content" not in source
            and "generate_diary_content" not in source
            and "db.commit" not in source
            and "broker.task" not in source
        ),
    }


def audit_error_log_cleanup_plan_source(source: str) -> dict[str, bool]:
    return {
        "cleanup_plan_declares_task_domain_and_result_contracts": _has_all(
            source,
            "pub const ERROR_LOG_CLEANUP_TASK_NAME: &str = \"app.services.error_log:cleanup_error_logs_task\";",
            "pub const ERROR_LOG_CLEANUP_RUNTIME_DOMAIN: &str = \"maintenance_error_log_cleanup\";",
            "pub const ERROR_LOG_CLEANUP_PLAN_STOP_LINE: &str =",
            "pub struct ErrorLogCleanupPlan",
            "pub struct ErrorLogCleanupTaskPayloadPlan",
            "pub struct ErrorLogCleanupResultPlan",
            "pub struct ErrorLogCleanupExecuteTask",
            "pub struct ErrorLogCleanupRuntimeMessagePlan",
            "pub struct ErrorLogCleanupTaskEnvelope",
            "pub enum ErrorLogCleanupFailureDisposition",
            "pub enum ErrorLogCleanupPlanError",
            "pub fn build_error_log_cleanup_plan(",
            "pub fn build_error_log_cleanup_task_payload_plan(",
            "pub fn build_error_log_cleanup_runtime_message_plan(",
            "pub fn build_error_log_cleanup_task_envelope(",
            "pub fn parse_error_log_cleanup_task_envelope(",
            "pub fn parse_error_log_cleanup_task_envelope_full(",
            "pub fn materialize_error_log_cleanup_failure_disposition(",
            "pub fn materialize_error_log_cleanup_result(",
            "pub fn validate_error_log_cleanup_attempt_budget(",
            "pub fn validate_error_log_cleanup_retention_days(",
            "pub fn error_log_cleanup_delete_sql() -> &'static str",
        ),
        "cleanup_plan_matches_python_retention_and_delete_shape": _has_all(
            source,
            "if !(1..=365).contains(&retention_days)",
            "RetentionDaysOutOfRange",
            "requested_at_epoch_seconds.saturating_sub(retention_seconds)",
            "\"DELETE FROM error_logs WHERE created_at < $1\"",
            "taskiq_compatible_payload",
            "rust.maintenance.error_log_cleanup.execute",
            "rust-maintenance-error-log-cleanup",
            "rust-maintenance-error-log-cleanup-dead-letter",
            "maintenance_error_log_cleanup:{retention_days}:{requested_at_epoch_seconds}",
            "cleanup_completed",
            "InvalidAttemptBudget",
        ),
        "cleanup_plan_keeps_runtime_nonclaims_explicit": _has_all(
            source,
            "Phase 2 prep only",
            "Rust cleanup trigger/worker candidate path",
            "does not by itself prove production stop-consuming",
            "scheduler ownership transfer",
            "broad admin ownership",
            "Python retirement",
        ),
        "cleanup_plan_has_no_direct_io_or_scheduler_integration": (
            "redis::" not in source
            and "sqlx" not in source
            and "AsyncSession" not in source
            and "TaskiqScheduler" not in source
            and ".execute(" not in source
            and ".lpush(" not in source
            and "cleanup_old_error_logs(" not in source
        ),
    }


def audit_error_log_cleanup_handoff_evidence_source(source: str) -> dict[str, bool]:
    normalized = _normalize(source)
    return {
        "error_log_cleanup_handoff_declares_domain_packet_and_decision": _has_all(
            normalized,
            "pub const ERROR_LOG_CLEANUP_HANDOFF_EVIDENCE_STOP_LINE: &str =",
            "pub struct ErrorLogCleanupQueueDrainObservation",
            "pub struct ErrorLogCleanupNoDualConsumerObservation",
            "pub struct ErrorLogCleanupHandoffEvidenceInput",
            "pub struct ErrorLogCleanupHandoffEvidenceDecision",
            "pub fn evaluate_error_log_cleanup_handoff_evidence(",
            "error_log_cleanup_handoff_evidence_ready: bool",
            "ERROR_LOG_CLEANUP_RUNTIME_DOMAIN",
            "evaluate_worker_owner_flip_guard(guard_input)",
        ),
        "error_log_cleanup_handoff_requires_admin_emitter_and_worker_evidence": _has_all(
            normalized,
            "rust_admin_trigger_evidence: String",
            "rust_worker_runtime_evidence: String",
            "visibility_timeout_or_queue_lease_evidence: String",
            "retry_dead_letter_policy_evidence: String",
            "python_old_emitter_shutdown_evidence: String",
            "python_old_consumer_shutdown_evidence: String",
            "status_closeout_parity_evidence: String",
            "in_flight_rollback_policy_evidence: String",
            "rollback_target_evidence: String",
            "Rust admin cleanup trigger evidence is missing",
            "Python old-emitter shutdown proof is missing",
            "Python old-consumer shutdown proof is missing",
        ),
        "error_log_cleanup_handoff_requires_queue_drain_and_no_dual_consumer": _has_all(
            normalized,
            "rust_ready_queue_depth: u64",
            "rust_processing_queue_depth: u64",
            "rust_processing_deadline_set_name: String",
            "rust_processing_deadline_depth: u64",
            "rust_dead_letter_queue_depth_observed: bool",
            "expired_processing_requeue_evidence: String",
            "python_taskiq_queue_name: String",
            "python_cleanup_task_depth: u64",
            "python_cleanup_task_filter_evidence: String",
            "!has_identity_material(&python_cleanup_task_filter_evidence)",
            "has_evidence(&observation.expired_processing_requeue_evidence)",
            "has_evidence(&observation.python_cleanup_task_filter_evidence)",
            "error_log_cleanup_typed_queue_drain_rejects_separator_only_python_filter_evidence",
            "observation.rust_ready_queue_depth == 0",
            "observation.rust_processing_queue_depth == 0",
            "observation.rust_processing_deadline_depth == 0",
            "observation.python_cleanup_task_depth == 0",
            "rust_maintenance_worker_identity: String",
            "python_taskiq_worker_identity: String",
            "python_worker_stopped: bool",
            "rust_worker_single_owner: bool",
            "same_retention_envelope_checked: bool",
            "&& observation.python_worker_stopped && observation.rust_worker_single_owner",
            "&& observation.same_retention_envelope_checked",
        ),
        "error_log_cleanup_handoff_maps_to_worker_owner_flip_guard": _has_all(
            normalized,
            "fn has_identity_material(value: &str) -> bool",
            "!value.trim().is_empty() && has_identity_material(value)",
            "rust_worker_runtime_ready: has_evidence(&input.rust_worker_runtime_evidence)",
            "reliable_queue_or_visibility_timeout_ready: has_evidence(",
            "retry_dead_letter_policy_ready: has_evidence(&input.retry_dead_letter_policy_evidence)",
            "python_old_consumer_shutdown_proven: has_evidence(",
            "queue_drain_observed: queue_drain_observed(&input.queue_drain_observation)",
            "no_dual_consumer_observed: no_dual_consumer_observed(",
            "status_closeout_parity_proven: has_evidence(&input.status_closeout_parity_evidence)",
            "in_flight_rollback_policy_recorded: has_evidence(",
            "rollback_target_verified: has_evidence(&input.rollback_target_evidence)",
            "worker_rollback_target_strategy(&input.domain, &input.rollback_target_evidence)",
            "error_log_cleanup_handoff_blocks_separator_only_proof_refs",
        ),

        "error_log_cleanup_handoff_requires_explicit_domain_rollback_target_strategy": _has_all(
            normalized,
            "worker_rollback_target_strategy(&input.domain, &input.rollback_target_evidence)",
            "python_error_log_cleanup_task: Python admin cleanup route",
            "error_log_cleanup_handoff_blocks_vague_rollback_target_text",
            "error_log_cleanup_handoff_blocks_wrong_domain_rollback_target_text",
        ),
        "error_log_cleanup_handoff_stop_line_keeps_nonclaims_explicit": _has_all(
            normalized,
            "Phase 2 decision evidence only",
            "Rust admin trigger evidence",
            "Rust maintenance worker runtime evidence",
            "Python admin old-emitter shutdown evidence",
            "Python TaskIQ old-consumer shutdown evidence",
            "queue-drain observation with processing-deadline depth",
            "expired-processing requeue",
            "claim-cycle evidence",
            "no-dual-consumer observation",
            "Python rollback-target evidence",
            "does not disable Python gates",
            "stop Python workers",
            "drain queues by itself",
            "switch broad admin ownership",
            "wire reliable queues to production workers",
            "execute cleanup",
            "transfer scheduler ownership",
            "broaden /api",
            "retire Python",
        ),
    }


def audit_candidate_write_queue_source(source: str, config: str) -> dict[str, bool]:
    return {
        "task_names_and_default_queues_match_contract": _has_all(
            source,
            'MEMORY_WRITEBACK_EXECUTE_TASK_NAME: &str = "rust.memory_writeback.execute"',
            'MEMORY_REBUILD_EXECUTE_TASK_NAME: &str = "rust.memory_rebuild.execute"',
            'EXPORT_EXECUTE_TASK_NAME: &str = "rust.export.execute"',
            'BACKUP_EXECUTE_TASK_NAME: &str = "rust.backup.execute"',
            'RESTORE_EXECUTE_TASK_NAME: &str = "rust.restore.execute"',
            'PYTHON_RESTORE_EXECUTE_TASK_NAME: &str = "app.services.backup:restore_user_task"',
            "MEMORY_WRITEBACK_FINALIZE_TASK_NAME",
            "app.services.rag.writeback:memory_writeback_finalize_task",
            "DEFAULT_BACKUP_QUEUE_NAME",
        ),
        "shared_config_source_keeps_queue_defaults_centralized": _has_all(
            config,
            'pub const DEFAULT_TASK_QUEUE_NAME: &str = "taskiq";',
            'pub const DEFAULT_MEMORY_WRITEBACK_QUEUE_NAME: &str = "rust-memory-writeback";',
            'pub const DEFAULT_MEMORY_REBUILD_QUEUE_NAME: &str = "rust-memory-rebuild";',
            'pub const DEFAULT_EXPORT_QUEUE_NAME: &str = "rust-export-artifact";',
            'pub const DEFAULT_BACKUP_QUEUE_NAME: &str = "rust-backup-artifact";',
            'pub const DEFAULT_RESTORE_QUEUE_NAME: &str = "rust-restore-artifact";',
            'pub const DEFAULT_MOMENTS_QUEUE_NAME: &str = "rust-moments-worker";',
            'pub const DEFAULT_MOMENTS_DEAD_LETTER_QUEUE_NAME: &str = "rust-moments-worker-dead-letter";',
            'pub const DEFAULT_DIARY_QUEUE_NAME: &str = "rust-diary-worker";',
            'pub const DEFAULT_DIARY_DEAD_LETTER_QUEUE_NAME: &str = "rust-diary-worker-dead-letter";',
            'pub const DEFAULT_ERROR_LOG_CLEANUP_QUEUE_NAME: &str = "rust-maintenance-error-log-cleanup";',
            'pub const DEFAULT_ERROR_LOG_CLEANUP_DEAD_LETTER_QUEUE_NAME: &str =',
            '"RUST_RESTORE_QUEUE_NAME"',
            '"RUST_MOMENTS_QUEUE_NAME"',
            '"RUST_MOMENTS_DEAD_LETTER_QUEUE_NAME"',
            '"RUST_DIARY_QUEUE_NAME"',
            '"RUST_DIARY_DEAD_LETTER_QUEUE_NAME"',
            '"RUST_ERROR_LOG_CLEANUP_QUEUE_NAME"',
            '"RUST_ERROR_LOG_CLEANUP_DEAD_LETTER_QUEUE_NAME"',
        ),
        "redis_list_semantics_are_explicit": _has_all(
            source,
            ".lpush(&self.memory_writeback_queue_name",
            ".lpush(&self.memory_rebuild_queue_name",
            ".lpush(&self.export_queue_name",
            ".lpush(&self.backup_queue_name",
            "let queue_name = if self.rust_restore_executor_enabled",
            "&self.restore_queue_name",
            "&self.task_queue_name",
            "conn.lpush(queue_name, encoded)",
            "RedisRestoreWorkerQueue",
            "dequeue_restore",
            'redis::cmd("BRPOP")',
        ),
        "artifact_and_maintenance_retry_dead_letter_candidates_are_explicit": _has_all(
            source,
            "ARTIFACT_WORKER_MAX_ATTEMPTS",
            "ARTIFACT_WORKER_VISIBILITY_TIMEOUT_MS",
            "ARTIFACT_WORKER_DEAD_LETTER_SUFFIX",
            "ARTIFACT_WORKER_PROCESSING_DEADLINE_SUFFIX",
            "artifact_worker_processing_deadline_epoch_ms",
            "processing_deadline_set_name",
            'redis::cmd("BRPOPLPUSH")',
            ".zadd(processing_deadline_set_name",
            "REMOVE_PROCESSING_ARTIFACT_SCRIPT",
            "REQUEUE_EXPIRED_PROCESSING_ARTIFACT_SCRIPT",
            'redis.call("ZRANGEBYSCORE"',
            'redis.call("ZREM"',
            "requeue_one_expired_artifact_worker_processing_payload",
            "requeue_one_expired_export_processing_payload",
            "requeue_one_expired_backup_processing_payload",
            "requeue_one_expired_restore_processing_payload",
            "InvalidArtifactWorkerLease",
            "ArtifactWorkerDequeue",
            "InvalidArtifactWorkerDeadLetter",
            "error_log_cleanup_processing_deadline_epoch_ms",
            "ErrorLogCleanupWorkerLease",
            "ErrorLogCleanupWorkerDequeue",
            "InvalidErrorLogCleanupWorkerLease",
            "InvalidErrorLogCleanupWorkerDeadLetter",
            "requeue_one_expired_error_log_cleanup_processing_payload",
            "dead_letter_invalid_error_log_cleanup",
            "ack_error_log_cleanup",
            "rust-maintenance-error-log-cleanup-processing-deadline",
            "dead_letter_invalid_artifact_worker_payload",
            "dead_letter_invalid_export",
            "dead_letter_invalid_backup",
            "dead_letter_invalid_restore",
            "build_artifact_worker_queue_payload",
            "materialize_artifact_worker_failure_disposition",
            "ArtifactWorkerFailureDisposition",
            "handle_export_failure",
            "handle_backup_failure",
            "handle_restore_failure",
            "execute_restore_runtime",
            "restore_queue_name",
            "error_log_cleanup_queue_name",
            "RedisErrorLogCleanupWorkerQueue",
            "dequeue_error_log_cleanup",
            "try_dequeue_error_log_cleanup",
            "build_error_log_cleanup_execute_payload",
            "execute_error_log_cleanup_runtime",
            "error_log_cleanup_dead_letter_queue_name",
            "moments_queue_name",
            "MOMENTS_WORKER_QUEUE_NAME",
            "moments_dead_letter_queue_name",
            "MOMENTS_WORKER_DEAD_LETTER_QUEUE_NAME",
            "diary_queue_name",
            "DIARY_WORKER_QUEUE_NAME",
            "diary_dead_letter_queue_name",
            "DIARY_WORKER_DEAD_LETTER_QUEUE_NAME",
            "handle_error_log_cleanup_failure",
            "materialize_error_log_cleanup_failure_disposition",
            "pub async fn run_maintenance_worker",
        ),
        "worker_loops_match_rust_owned_runtime_lanes": _has_all(
            source,
            "pub async fn run_memory_writeback_worker",
            "pub async fn run_memory_rebuild_worker",
            "pub async fn run_export_worker",
            "pub async fn run_backup_worker",
            "pub async fn run_restore_worker",
            "pub async fn run_maintenance_worker",
            "memory_writeback_status_requires_python_finalize",
            "close_memory_writeback_terminal_progress_if_possible",
        ),
        "moments_diary_worker_claim_once_drill_is_gated_and_nonowning": _has_all(
            source,
            "MOMENTS_DIARY_WORKER_CLAIM_ONCE_STOP_LINE",
            "Phase 2 candidate worker drill only",
            "RUST_MOMENTS_DIARY_WORKER_CLAIM_ONCE_ENABLED",
            "PYTHON_MOMENTS_WORKER_ENABLED",
            "PYTHON_DIARY_WORKER_ENABLED",
            "BLACKBOX_RUST_WORKER_OWNER_ID",
            "RUST_MOMENTS_DIARY_WORKER_MAX_EXPIRED_REQUEUES",
            "moments-diary-worker-claim-once",
            "claim_next_after_requeueing_expired_without_invalid_dead_letter",
            "inspect_moments_diary_reliable_queue_claim_cycle_for_domain",
            "pub async fn run_moments_diary_worker_claim_once",
            "without ack/retry/dead-letter",
            "LLM calls",
            "AIMoment/AIMomentInteraction/AIDiaryEntry writes",
            "Python worker shutdown proof",
            "no-dual-consumer production proof",
            "scheduler/runtime ownership transfer",
            "moments_diary_worker_claim_once_requires_candidate_write_python_workers_disabled_and_rust_gate",
            "moments_diary_worker_claim_once_uses_configured_queue_names_without_worker_execution",
            "candidate_write_config_requires_assets_for_moments_diary_worker_claim_once_role",
        ),
        "moments_diary_worker_dispose_once_drill_is_gated_and_nonowning": _has_all(
            source,
            "MOMENTS_DIARY_WORKER_DISPOSE_ONCE_STOP_LINE",
            "Phase 2 candidate worker disposition drill only",
            "RUST_MOMENTS_DIARY_WORKER_DISPOSE_ONCE_ENABLED",
            "PYTHON_MOMENTS_WORKER_ENABLED",
            "PYTHON_DIARY_WORKER_ENABLED",
            "BLACKBOX_RUST_WORKER_OWNER_ID",
            "RUST_MOMENTS_DIARY_WORKER_MAX_EXPIRED_REQUEUES",
            "moments-diary-worker-dispose-once",
            "claim_next_after_requeueing_expired_without_invalid_dead_letter",
            "record_failure(",
            "MOMENTS_DIARY_WORKER_DISPOSE_ONCE_FAILURE",
            "MOMENTS_DIARY_WORKER_RETRY_DELAY_MS",
            "pub async fn run_moments_diary_worker_dispose_once",
            "retry/dead-letter mutation without success ack",
            "LLM calls",
            "AIMoment/AIMomentInteraction/AIDiaryEntry writes",
            "Python worker shutdown proof",
            "no-dual-consumer production proof",
            "scheduler/runtime ownership transfer",
            "moments_diary_worker_dispose_once_requires_candidate_write_python_workers_disabled_and_rust_gate",
            "moments_diary_worker_dispose_once_uses_configured_queue_names_and_nonclaiming_stop_line",
            "candidate_write_config_requires_assets_for_moments_diary_worker_dispose_once_role",
        ),
        "maintenance_error_log_cleanup_worker_claim_once_drill_is_gated_and_nonowning": _has_all(
            source,
            "MAINTENANCE_ERROR_LOG_CLEANUP_WORKER_CLAIM_ONCE_STOP_LINE",
            "Phase 2 candidate worker drill only",
            "RUST_ERROR_LOG_CLEANUP_WORKER_CLAIM_ONCE_ENABLED",
            "PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED",
            "BLACKBOX_RUST_WORKER_OWNER_ID",
            "RUST_ERROR_LOG_CLEANUP_WORKER_MAX_EXPIRED_REQUEUES",
            "maintenance-error-log-cleanup-worker-claim-once",
            "try_dequeue_error_log_cleanup",
            'redis::cmd("RPOPLPUSH")',
            "pub async fn run_maintenance_error_log_cleanup_worker_claim_once",
            "without executing SQL deletes",
            "ack/retry/dead-letter mutation",
            "Python worker shutdown proof",
            "no-dual-consumer production proof",
            "broad admin ownership",
            "scheduler ownership transfer",
            "broad /api cutover",
            "maintenance_error_log_cleanup_worker_claim_once_gate_requires_explicit_handoff_inputs",
            "maintenance_error_log_cleanup_worker_claim_once_skipped_summary_keeps_nonclaims",
            "maintenance_error_log_cleanup_worker_claim_once_claimed_task_is_inspection_only",
            "candidate_write_config_includes_error_log_cleanup_queue_for_claim_once_role",
        ),
        "maintenance_error_log_cleanup_worker_dispose_once_drill_is_gated_and_nonowning": _has_all(
            source,
            "MAINTENANCE_ERROR_LOG_CLEANUP_WORKER_DISPOSE_ONCE_STOP_LINE",
            "MAINTENANCE_ERROR_LOG_CLEANUP_WORKER_DISPOSE_ONCE_FAILURE",
            "Phase 2 candidate worker disposition drill only",
            "RUST_ERROR_LOG_CLEANUP_WORKER_DISPOSE_ONCE_ENABLED",
            "PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED",
            "BLACKBOX_RUST_WORKER_OWNER_ID",
            "RUST_ERROR_LOG_CLEANUP_WORKER_MAX_EXPIRED_REQUEUES",
            "maintenance-error-log-cleanup-worker-dispose-once",
            "try_dequeue_error_log_cleanup",
            "record_error_log_cleanup_failure",
            "pub async fn run_maintenance_error_log_cleanup_worker_dispose_once",
            "without executing SQL deletes",
            "retry/dead-letter mutation without executing SQL deletes",
            "success ack",
            "Python worker shutdown proof",
            "no-dual-consumer production proof",
            "broad admin ownership",
            "scheduler ownership transfer",
            "broad /api cutover",
            "maintenance_error_log_cleanup_worker_dispose_once_gate_requires_explicit_handoff_inputs",
            "maintenance_error_log_cleanup_worker_dispose_once_skipped_summary_keeps_nonclaims",
            "maintenance_error_log_cleanup_worker_dispose_once_retry_disposition_is_nonowning",
            "candidate_write_config_includes_error_log_cleanup_queue_for_dispose_once_role",
        ),
    }


def audit_rust_parity_surface(app_rs: str, main_rs: str) -> dict[str, bool]:
    return {
        "parity_contracts_expose_runtime_queue_contracts": _has_all(
            app_rs,
            "pub runtime_job_queue_contracts: RuntimeJobQueueContracts",
            "runtime_job_queue_contracts: runtime_job_queue_contracts()",
            "runtime_job_queue_contracts",
            "parity_contracts_payload_reports_runtime_job_queue_boundaries",
            "restore_trigger_to_python_taskiq",
            "restore_artifact_execute",
            "python_scheduler_cron_domains",
        ),
        "candidate_write_handoff_evaluator_routes_are_exposed": _has_all(
            app_rs,
            "/_internal/candidate-write/memory-rebuild/table-fill-handoff/evaluate",
            "/_internal/candidate-write/scheduler/handoff/evaluate",
            "/_internal/candidate-write/worker/handoff/evaluate",
            "/_internal/candidate-write/error-log-cleanup/handoff/evaluate",
            "candidate_write_memory_rebuild_table_fill_handoff_evaluate",
            "candidate_write_scheduler_handoff_evaluate",
            "candidate_write_worker_handoff_evaluate",
            "candidate_write_error_log_cleanup_handoff_evaluate",
            "memory rebuild table_fill/all handoff evaluation is only exposed in candidate_write mode",
            "scheduler handoff evaluation is only exposed in candidate_write mode",
            "worker handoff evaluation is only exposed in candidate_write mode",
            "error-log cleanup handoff evaluation is only exposed in candidate_write mode",
        ),
        "rust_main_exposes_current_worker_roles_only": _has_all(
            main_rs,
            'Some("memory-writeback-worker")',
            'Some("memory-rebuild-worker")',
            'Some("export-worker")',
            'Some("backup-worker")',
            'Some("restore-worker")',
            'Some("maintenance-worker")',
            'Some("maintenance-error-log-cleanup-worker-claim-once")',
            "run_maintenance_error_log_cleanup_worker_claim_once",
            'Some("maintenance-error-log-cleanup-worker-dispose-once")',
            "run_maintenance_error_log_cleanup_worker_dispose_once",
            'Some("moments-diary-worker-claim-once")',
            "run_moments_diary_worker_claim_once",
            'Some("moments-diary-worker-dispose-once")',
            "run_moments_diary_worker_dispose_once",
        )
        and "scheduler-worker" not in main_rs,
        "runtime_metrics_expose_read_only_queue_depth_observations": _has_all(
            app_rs,
            "RuntimeJobQueueMetric",
            "RuntimeJobQueueMetricNames",
            "RuntimeJobQueueMetricsPayload",
            "runtime_metrics_payload_with_runtime_gates",
            "runtime_job_queue_metrics_for_state",
            "observe_runtime_job_queue_metrics",
            "observe_runtime_job_queue_metric",
            'redis::cmd("LLEN")',
            "queue_depth",
            "processing_queue_name",
            "processing_queue_depth",
            "if let Some(processing_queue_name) = &metric.processing_queue_name",
            "metric.processing_queue_depth = Some(processing_queue_depth)",
            "processing_deadline_set_name",
            "processing_deadline_depth",
            'redis::cmd("ZCARD")',
            "if let Some(processing_deadline_set_name) = &metric.processing_deadline_set_name",
            "metric.processing_deadline_depth = Some(processing_deadline_depth)",
            "dead_letter_depth",
            "redis_not_configured",
            "redis_error",
        )
        and app_rs.count('redis::cmd("LLEN")') >= 3
        and app_rs.count('redis::cmd("ZCARD")') >= 1,
        "runtime_metrics_expose_read_only_scheduler_lock_observations": _has_all(
            app_rs,
            "RuntimeSchedulerMetric",
            "RuntimeSchedulerMetricsPayload",
            "runtime_scheduler_metrics_for_state",
            "observe_runtime_scheduler_metrics",
            "observe_runtime_scheduler_metric",
            "runtime_scheduler_metric_targets",
            'redis::cmd("KEYS")',
            "scheduler_metrics",
            "scheduler_domains",
            "observed_active_locks",
            "sample_lock_keys",
            "redis_not_configured",
            "redis_error",
        ),
        "runtime_metrics_expose_python_runtime_gate_requested_state": _has_all(
            app_rs,
            "python_runtime_gates_from_env",
            "runtime_metrics_payload_with_runtime_gates",
            "python_runtime_gates",
        ),
        "runtime_metrics_use_configurable_moments_diary_queue_names": _has_all(
            app_rs,
            "moments_queue_name: state.moments_queue_name.clone()",
            "moments_dead_letter_queue_name: state.moments_dead_letter_queue_name.clone()",
            "diary_queue_name: state.diary_queue_name.clone()",
            "diary_dead_letter_queue_name: state.diary_dead_letter_queue_name.clone()",
            "moments_queue_name: config.moments_queue_name.clone()",
            "moments_dead_letter_queue_name: config.moments_dead_letter_queue_name.clone()",
            "diary_queue_name: config.diary_queue_name.clone()",
            "diary_dead_letter_queue_name: config.diary_dead_letter_queue_name.clone()",
        ),
    }


def audit_python_taskiq_truth(
    backend_config: str,
    broker: str,
    scheduler: str,
    backup: str,
    backup_router: str,
    admin_router: str,
    memory_router: str,
    moments_router: str,
    diary: str,
    moments: str,
    memory_rebuild: str,
    backup_restore: str,
    error_log: str,
    rust_candidate_write_py: str,
    rag_writeback: str,
) -> dict[str, bool]:
    return {
        "backend_config_exposes_default_on_memory_writeback_worker_gate": _has_all(
            backend_config,
            "PYTHON_MEMORY_WRITEBACK_WORKER_ENABLED: bool = True",
        ),
        "backend_config_exposes_default_on_memory_rebuild_worker_gate": _has_all(
            backend_config,
            "PYTHON_MEMORY_REBUILD_WORKER_ENABLED: bool = True",
        ),
        "backend_config_exposes_default_on_memory_rebuild_emitter_gate": _has_all(
            backend_config,
            "PYTHON_MEMORY_REBUILD_EMITTER_ENABLED: bool = True",
        ),
        "backend_config_exposes_default_on_backup_export_restore_worker_gates": _has_all(
            backend_config,
            "PYTHON_BACKUP_WORKER_ENABLED: bool = True",
            "PYTHON_EXPORT_WORKER_ENABLED: bool = True",
            "PYTHON_RESTORE_WORKER_ENABLED: bool = True",
        ),
        "backend_config_exposes_default_on_backup_export_restore_emitter_gate": _has_all(
            backend_config,
            "PYTHON_BACKUP_EXPORT_RESTORE_EMITTER_ENABLED: bool = True",
        ),
        "backend_config_exposes_default_on_moments_emitter_gate": _has_all(
            backend_config,
            "PYTHON_MOMENTS_EMITTER_ENABLED: bool = True",
        ),
        "backend_config_exposes_default_on_error_log_cleanup_worker_gate": _has_all(
            backend_config,
            "PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED: bool = True",
        ),
        "backend_config_exposes_default_on_error_log_cleanup_emitter_gate": _has_all(
            backend_config,
            "PYTHON_ERROR_LOG_CLEANUP_EMITTER_ENABLED: bool = True",
        ),
        "backend_config_exposes_default_on_moments_diary_worker_gates": _has_all(
            backend_config,
            "PYTHON_MOMENTS_WORKER_ENABLED: bool = True",
            "PYTHON_DIARY_WORKER_ENABLED: bool = True",
        ),
        "broker_still_discovers_python_task_modules": _has_all(
            broker,
            "import app.services.rag.writeback",
            "import app.services.diary",
            "import app.services.moments",
            "import app.services.backup",
            "import app.services.memory_rebuild",
            "import app.services.error_log",
        ),
        "scheduler_still_uses_taskiq_label_source": _has_all(
            scheduler,
            "TaskiqScheduler",
            "LabelScheduleSource",
            "sources=[LabelScheduleSource(broker)]",
        ),
        "cron_domains_still_have_python_scheduled_tasks": _has_all(
            backup,
            "@broker.task",
            "async def backup_cron_task",
        )
        and _has_all(
            diary,
            '@broker.task(schedule=[{"cron": "* * * * *"}])',
            "async def diary_cron_task",
        )
        and _has_all(
            moments,
            '@broker.task(schedule=[{"cron": "* * * * *"}])',
            "async def moment_cron_task",
        ),
        "admin_error_log_cleanup_candidate_write_delegates_to_rust_with_python_fallback": _has_all(
            admin_router,
            "if rust_candidate_write_enabled():",
            "trigger_candidate_error_log_cleanup",
            'request.headers.get("authorization")',
            "PYTHON_ERROR_LOG_CLEANUP_EMITTER_ENABLED",
            "cleanup_error_logs_task.kiq",
            "Python error-log cleanup emitter disabled",
        )
        and _has_all(
            rust_candidate_write_py,
            "trigger_candidate_error_log_cleanup",
            '"/api/v1/admin/error-logs/cleanup"',
            '_ADMIN_CANDIDATE_WRITE_PATHS',
            '"Authorization": authorization',
            '"status"',
            '"retention_days"',
            "Rust error-log cleanup trigger response validation failed",
        ),
        "error_log_cleanup_candidate_write_skips_python_worker_delete_path": _has_all(
            error_log,
            "if rust_candidate_write_enabled():",
            '"reason": "rust_candidate_write_enabled"',
            "async with async_session() as db:",
            "deleted_count = await cleanup_old_error_logs",
        ),
        "remaining_python_worker_domains_are_explicit": _has_all(
            backup,
            "async def backup_user_task",
            "if not settings.PYTHON_BACKUP_WORKER_ENABLED:",
            "python_backup_worker_disabled",
            "async def restore_user_task",
            "if not settings.PYTHON_RESTORE_WORKER_ENABLED:",
            "python_restore_worker_disabled",
            "async def export_user_task",
            "if not settings.PYTHON_EXPORT_WORKER_ENABLED:",
            "python_export_worker_disabled",
        )
        and _has_all(
            memory_rebuild,
            "@broker.task",
            "async def memory_rebuild_task",
            "if not settings.PYTHON_MEMORY_REBUILD_WORKER_ENABLED:",
            "python_memory_rebuild_worker_disabled",
            "table_fill",
        )
        and _has_all(
            error_log,
            "@broker.task",
            "async def cleanup_error_logs_task",
            "if rust_candidate_write_enabled():",
            '"reason": "rust_candidate_write_enabled"',
            "if not settings.PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED:",
            "python_error_log_cleanup_worker_disabled",
        )
        and _has_all(
            rag_writeback,
            "@broker.task",
            "async def memory_writeback_task",
            "memory_writeback_finalize_task",
            "if not settings.PYTHON_MEMORY_WRITEBACK_WORKER_ENABLED:",
            "python_memory_writeback_worker_disabled",
            "auto_fill_if_due",
        )
        and _has_all(
            moments,
            "@broker.task",
            "async def moment_publish_task",
            "async def moment_ai_reply_task",
            "if not settings.PYTHON_MOMENTS_WORKER_ENABLED:",
            "python_moments_worker_disabled",
        )
        and _has_all(
            diary,
            "@broker.task",
            "async def diary_generation_task",
            "if not settings.PYTHON_DIARY_WORKER_ENABLED:",
            "python_diary_worker_disabled",
        ),
        "memory_rebuild_emitters_have_default_on_python_stop_writing_gate": _has_all(
            memory_router,
            "PYTHON_MEMORY_REBUILD_EMITTER_ENABLED",
            "Python memory rebuild emitter disabled",
            "memory_rebuild_task.kiq",
        )
        and _has_all(
            backup_restore,
            "PYTHON_MEMORY_REBUILD_EMITTER_ENABLED",
            "python_memory_rebuild_emitter_disabled",
            "memory_rebuild_task.kiq",
        ),
        "backup_export_restore_emitters_have_default_on_python_stop_writing_gate": _has_all(
            backup_router,
            "PYTHON_BACKUP_EXPORT_RESTORE_EMITTER_ENABLED",
            "Python backup/export/restore emitter disabled",
            "backup_user_task.kiq",
            "restore_user_task.kiq",
            "export_user_task.kiq",
        )
        and backup_router.count(
            "if not get_settings().PYTHON_BACKUP_EXPORT_RESTORE_EMITTER_ENABLED:"
        )
        == 3,
        "moments_comment_ai_reply_trigger_has_default_on_python_stop_writing_gate": (
            _has_all(
                moments_router,
                "PYTHON_MOMENTS_EMITTER_ENABLED",
                "moment_ai_reply_task.kiq",
            )
            and moments_router.find(
                "if not get_settings().PYTHON_MOMENTS_EMITTER_ENABLED:"
            )
            != -1
            and moments_router.find(
                "if not get_settings().PYTHON_MOMENTS_EMITTER_ENABLED:"
            )
            < moments_router.find("await moment_ai_reply_task.kiq(")
        ),
    }


def audit_env_examples(env_example: str, env_dev_example: str) -> dict[str, bool]:
    required = (
        "RUST_MOMENTS_QUEUE_NAME=rust-moments-worker",
        "RUST_MOMENTS_DEAD_LETTER_QUEUE_NAME=rust-moments-worker-dead-letter",
        "RUST_DIARY_QUEUE_NAME=rust-diary-worker",
        "RUST_DIARY_DEAD_LETTER_QUEUE_NAME=rust-diary-worker-dead-letter",
    )
    return {
        "env_example_exposes_moments_diary_contract_queues": _has_all(env_example, *required),
        "env_dev_example_exposes_moments_diary_contract_queues": _has_all(
            env_dev_example, *required
        ),
    }


def audit_readme(content: str) -> dict[str, bool]:
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    normalized_content = _normalize(content)
    return {
        "indexes_runtime_job_queue_contract_truth": _has_all(
            execution_addendum,
            "`runtime_job_queue_contracts.rs`",
            "`runtime_job_queue_contracts_probe.rs`",
            "`runtime_job_queue_contracts.json`",
            "`reliable_queue.rs`",
            "`scheduler_lock.rs`",
            "`scheduler_lock_redis.rs`",
            "`error_log_cleanup_plan.rs`",
            "`worker_owner_flip_guard.rs`",
            "`worker_handoff_evidence.rs`",
            "`memory_rebuild_table_fill_handoff_evidence.rs`",
            "`scheduler_handoff_evidence.rs`",
            "`moments_diary_worker_contracts.rs`",
            "`audit_backend_rust_runtime_job_queue_contract_truth.py`",
            "Redis queue/task-name/idempotency/retry/visibility/dead-letter/rollback stop-lines",
            "probe binary round-trips the typed Rust",
            "supports compact machine-readable JSON",
            "staying below runtime/scheduler handoff",
            "reliable queue scaffold is Phase 2 prep only",
            "scheduler lock Redis adapter is Phase 2 prep only",
            "owner-checked scheduler lock release plan",
            "in-flight rollback policy and dual-completion stop-lines",
            "`GET /runtime/metrics` now exposes read-only queue/processing/processing-deadline/dead-letter",
            "read-only scheduler-lock target observations for backup/moments/diary cron",
            "Python runtime gate requested-state observations for worker",
            "export/backup/restore artifact workers and maintenance cleanup now have Rust candidate",
            "retry/dead-letter queue materialization",
            "processing-deadline lease-index",
            "one-expired-payload pre-claim requeue",
            "claim-cycle summaries that report the expired requeue batch before the next claim",
            "worker owner-flip guard is Phase 2",
            "Python old-consumer",
            "queue drain observation",
            "no-dual-consumer evidence",
            "status closeout parity",
            "verification before any worker owner adoption",
            "worker handoff evidence packet is Phase 2 decision evidence only",
            "expired-processing requeue / claim-cycle evidence",
            "memory rebuild table_fill/all handoff evidence packet is Phase 2 decision evidence only",
            "table-fill runtime parity evidence",
            "queue partition observation",
            "no-dual-consumer observation",
            "before any table_fill/all Rust queue adoption",
            "scheduler handoff evidence packet is Phase 2 decision evidence only",
            "job-semantics approval evidence",
            "live scheduler uniqueness observation",
            "owner-checked release",
            "Python old-emitter shutdown evidence",
            "no-dual-scheduler observation bound to the same schedule key and lock key",
            "moments/diary worker contracts are Phase 2 prep only",
            "rust-moments-worker",
            "rust-diary-worker",
            "reliable-queue message shapes",
            "claim-inspection envelope validation",
            "claim-result ack/retry/dead-letter plans",
            "claim-cycle expired-requeue inspection",
            "below any enqueue, worker execution",
            "`moments-diary-worker-claim-once`",
            "`RUST_MOMENTS_DIARY_WORKER_CLAIM_ONCE_ENABLED=true`",
            "claims at most one ready payload per configured",
            "without ack/retry/dead-letter",
            "`maintenance-error-log-cleanup-worker-claim-once`",
            "`RUST_ERROR_LOG_CLEANUP_WORKER_CLAIM_ONCE_ENABLED=true`",
            "claims at most one ready Rust maintenance error-log cleanup envelope",
            "without executing SQL deletes",
            "broad admin ownership",
            "`maintenance-error-log-cleanup-worker-dispose-once`",
            "`RUST_ERROR_LOG_CLEANUP_WORKER_DISPOSE_ONCE_ENABLED=true`",
            "records a deterministic execution-unavailable failure",
            "retry/dead-letter mutation without executing SQL deletes",
            "without success ack",
            "Python worker shutdown proof",
            "no-dual-consumer production proof",
            "ready/processing/processing-deadline/dead-letter/old-owner queue observation",
            "`PYTHON_MEMORY_WRITEBACK_WORKER_ENABLED` now provides a default-on future stop-consuming control surface",
            "`PYTHON_MEMORY_REBUILD_WORKER_ENABLED` now provides a default-on future stop-consuming control surface",
            "`PYTHON_MEMORY_REBUILD_EMITTER_ENABLED` now provides a default-on future stop-writing control surface",
            "`PYTHON_BACKUP_WORKER_ENABLED`, `PYTHON_EXPORT_WORKER_ENABLED`, and `PYTHON_RESTORE_WORKER_ENABLED`",
            "`PYTHON_BACKUP_EXPORT_RESTORE_EMITTER_ENABLED` now provides a default-on future stop-writing control surface",
            "`PYTHON_MOMENTS_EMITTER_ENABLED` now provides a default-on future stop-writing control surface",
            "restore trigger still defaults to Python `restore_user_task` unless",
            "`RUST_RESTORE_EXECUTOR_ENABLED` is explicitly enabled",
            "flag-gated Rust restore-worker candidate path emits `rust.restore.execute` into `rust-restore-artifact`",
            "Python admin cleanup route now delegates to the Rust cleanup trigger only in candidate_write mode",
            "default Python TaskIQ cleanup emitter fallback remains available",
            "`PYTHON_ERROR_LOG_CLEANUP_EMITTER_ENABLED` now provides a default-on future stop-writing control surface",
            "`PYTHON_MOMENTS_WORKER_ENABLED` and `PYTHON_DIARY_WORKER_ENABLED` now provide default-on future stop-consuming control surfaces",
            "Python TaskIQ scheduler still owns diary/moments/full cron evaluation",
            "Rust vectors-mode memory rebuild does not migrate `table_fill` / `all`",
        ),
        "keeps_runtime_job_queue_nonclaims_explicit": _has_all(
            normalized_content,
            "runtime job queue contract truth audit is **not** full runtime",
            "**not** Rust restore executor ownership",
            "diary/moments",
            "scheduler owner transfer",
            "**not** table-fill/all runtime migration",
            "**not** storage/artifact ownership handoff",
            "**not** production reliable-queue runtime integration",
            "not Python TaskIQ shutdown",
            "old-consumer drain proof",
            "live duplicate",
            "scheduler handoff proof",
            "container stop",
            "queue-drain proof",
            "**not** production scheduler lock integration",
            "**not** production scheduler lock release integration",
            "**not** worker owner transfer",
            "**not** Python old-consumer shutdown proof",
            "**not** worker handoff evidence completion",
            "**not** memory rebuild table_fill/all handoff evidence completion",
            "**not** reliable-queue adapter production wiring",
            "**not** memory writeback Python worker shutdown proof",
            "**not** memory rebuild table-fill/all Python worker shutdown proof",
            "**not** memory rebuild emitter shutdown proof",
            "**not** backup/export/restore Python worker shutdown proof",
            "**not** backup/export/restore emitter shutdown proof",
            "**not** moment comment AI-reply emitter shutdown proof",
            "**not** production export/backup/error-log cleanup stop-consuming",
            "**not** live Redis duplicate-suppression proof under production cron",
            "**not** broad public `/api` cutover",
            "**not** Python retirement",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(content, "## Runtime job queue contract truth audit")
    normalized = _normalize(section)
    return {
        "indexes_runtime_job_queue_truth_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_runtime_job_queue_contract_truth.py --artifacts-dir .omx/artifacts/runtime-job-queue-contract-truth-audit",
            "runtime_job_queue_contracts.rs",
            "runtime_job_queue_contracts_probe.rs",
            "runtime_job_queue_contracts.json",
            "reliable_queue.rs",
            "scheduler_lock.rs",
            "scheduler_lock_redis.rs",
            "error_log_cleanup_plan.rs",
            "worker_owner_flip_guard.rs",
            "worker_handoff_evidence.rs",
            "memory_rebuild_table_fill_handoff_evidence.rs",
            "scheduler_handoff_evidence.rs",
            "moments_diary_worker_contracts.rs",
            "candidate_write.rs",
            "backend/app/taskiq_broker.py",
            "backend/app/taskiq_scheduler.py",
            "backend/app/routers/memory.py",
            "backend/app/routers/backup.py",
            "backend/app/routers/admin.py",
            "backend/app/services/rust_candidate_write.py",
            "backend/app/routers/moments.py",
            "backend/app/services/backup_restore.py",
            "queue/task-name/idempotency/retry/visibility/dead-letter/rollback",
            "runtime_job_queue_contracts_probe.rs",
            "round-trips the typed Rust",
            "compact machine-readable JSON",
            "remaining below runtime/scheduler handoff",
            "in-flight rollback policy",
            "dual-completion",
            "GET /runtime/metrics",
            "queue/processing/processing-deadline/dead-letter observations",
            "scheduler-lock target observations",
            "backup/moments/diary cron lease keys",
            "Python runtime gate requested-state observations",
            "redis_not_configured",
            "redis_error",
            "reliable queue scaffold",
            "scheduler lock Redis adapter",
            "worker owner-flip guard",
            "worker handoff evidence packet",
            "expired-processing requeue / claim-cycle evidence",
            "memory rebuild table_fill/all handoff evidence packet",
            "scheduler handoff evidence packet",
            "moments/diary worker contracts",
            "rust-moments-worker",
            "rust-diary-worker",
            "error-log cleanup",
            "export/backup/restore artifact workers",
            "processing-deadline lease-index",
            "requeue one expired processing payload",
            "claim-cycle summaries that report the expired requeue batch before the next claim",
            "PYTHON_MEMORY_WRITEBACK_WORKER_ENABLED",
            "PYTHON_MEMORY_REBUILD_WORKER_ENABLED",
            "PYTHON_MEMORY_REBUILD_EMITTER_ENABLED",
            "PYTHON_BACKUP_WORKER_ENABLED",
            "PYTHON_EXPORT_WORKER_ENABLED",
            "PYTHON_RESTORE_WORKER_ENABLED",
            "PYTHON_BACKUP_EXPORT_RESTORE_EMITTER_ENABLED",
            "PYTHON_MOMENTS_EMITTER_ENABLED",
            "PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED",
            "PYTHON_ERROR_LOG_CLEANUP_EMITTER_ENABLED",
            "candidate_write admin cleanup trigger delegates to Rust public cleanup route",
            "candidate_write mode now skips Python cleanup worker deletion",
            "Python TaskIQ cleanup emitter fallback remains available",
            "PYTHON_MOMENTS_WORKER_ENABLED",
            "PYTHON_DIARY_WORKER_ENABLED",
            "3-attempt retry/dead-letter envelope materialization",
            "reliable-queue message shapes",
            "claim-inspection envelope validation",
            "claim-result ack/retry/dead-letter plans",
            "claim-cycle expired-requeue inspection",
            "without enqueueing, worker execution",
            "moments-diary-worker-claim-once",
            "RUST_MOMENTS_DIARY_WORKER_CLAIM_ONCE_ENABLED=true",
            "claims at most one ready payload per moments/diary lane",
            "without ack/retry/dead-letter",
            "maintenance-error-log-cleanup-worker-claim-once",
            "RUST_ERROR_LOG_CLEANUP_WORKER_CLAIM_ONCE_ENABLED=true",
            "claims at most one ready Rust maintenance error-log cleanup envelope",
            "without SQL deletes",
            "broad admin ownership",
            "maintenance-error-log-cleanup-worker-dispose-once",
            "RUST_ERROR_LOG_CLEANUP_WORKER_DISPOSE_ONCE_ENABLED=true",
            "execution-unavailable failure",
            "retry/dead-letter mutation without SQL deletes",
            "without success ack",
            "moments-diary-worker-dispose-once",
            "RUST_MOMENTS_DIARY_WORKER_DISPOSE_ONCE_ENABLED=true",
            "execution-unavailable failure",
            "retry/dead-letter mutation without success ack",
            "Python worker shutdown proof",
            "no-dual-consumer production proof",
            "rust.moments.publish.execute",
            "rust.moments.ai_reply.execute",
            "rust.diary.generate.execute",
        ),
        "keeps_runtime_job_queue_verification_nonclaims_explicit": _has_all(
            section,
            "records `runtime_job_queue_contracts_probe.rs` typed/compact JSON serialization",
            "does **not** prove runtime/scheduler handoff, production queue wiring, live old-consumer shutdown, or Python retirement",
            "does **not** prove full runtime/scheduler handoff",
            "does **not** prove Rust restore executor ownership",
            "does **not** prove diary/moments scheduler owner transfer",
            "does **not** prove table-fill/all runtime migration",
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove production reliable-queue runtime integration",
            "does **not** prove Python TaskIQ shutdown",
            "does **not** prove Python TaskIQ shutdown, old-consumer drain, live retry/drain drills, or production reliable-queue runtime integration",
            "does **not** prove Python TaskIQ scheduler shutdown, live duplicate-suppression under production cron, old-emitter shutdown, or scheduler handoff",
            "does **not** prove containers are stopped, queues are drained, old consumers are shut down, old emitters are shut down, or Python retirement",
            "does **not** prove production scheduler lock integration",
            "does **not** prove worker owner transfer, Python old-consumer shutdown, queue-drain proof, reliable-queue adapter production wiring, or live worker handoff",
            "does **not** prove worker handoff evidence completion, live old-owner shutdown, live queue drain, or no-dual-consumer production observation",
            "does **not** prove memory rebuild table_fill/all handoff evidence completion, Python old-emitter shutdown, queue partition proof, no-dual-consumer production observation, or table-fill/all runtime migration",
            "does **not** prove scheduler handoff evidence completion, live old-emitter shutdown, or same-schedule no-dual-scheduler production observation",
            "does **not** prove memory writeback Python worker shutdown",
            "does **not** prove memory rebuild table-fill/all Python worker shutdown",
            "does **not** prove memory rebuild emitter shutdown",
            "does **not** prove backup/export/restore Python worker shutdown",
            "does **not** prove backup/export/restore emitter shutdown",
            "does **not** prove moment comment AI-reply emitter shutdown",
            "does **not** prove enqueueing, worker execution, LLM generation",
            "does **not** prove moments/diary Python worker shutdown",
            "does **not** prove production export/backup/error-log cleanup stop-consuming",
            "does **not** prove error-log cleanup Python worker shutdown",
            "does **not** prove error-log cleanup emitter shutdown",
            "does **not** prove live Redis duplicate-suppression proof under production cron",
            "does **not** prove broad public `/api` cutover",
            "does **not** prove Python retirement",
        ),
    }


def _ready(results: dict[str, bool]) -> bool:
    return all(results.values())


def _evidence_ref_ready(status: Any) -> bool:
    if not isinstance(status, dict):
        return False
    return (
        status.get("ready") is True
        and isinstance(status.get("evidence_ref"), str)
        and bool(status.get("evidence_ref"))
    )


def runtime_job_queue_handoff_current_summary_gates(
    handoff_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not handoff_summary:
        return {
            "runtime_job_queue_handoff_current_ready": False,
            "all_runtime_domains_handoff_ready": False,
            "reliable_queue_production_ready": False,
            "scheduler_handoff_current_ready": False,
            "runtime_job_queue_dependency_chain_ready": False,
            "runtime_job_queue_nonclaims_preserved": False,
        }

    domains = handoff_summary.get("runtime_domains")
    if not isinstance(domains, dict):
        domains = handoff_summary.get("domains")
    if not isinstance(domains, dict):
        domains = {}
    all_domains_ready = all(
        _evidence_ref_ready(domains.get(domain)) for domain in EXPECTED_DOMAINS
    )
    reliable_queue_ready = _evidence_ref_ready(
        handoff_summary.get("reliable_queue_production_integration")
    )
    scheduler_handoff_ready = _evidence_ref_ready(
        handoff_summary.get("scheduler_handoff")
    )

    stop_line = handoff_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("runtime_job_queue_contract_truth_ready") is True
        and stop_line.get("python_old_consumers_shutdown_ready") is True
        and stop_line.get("queue_drain_observed") is True
        and stop_line.get("no_dual_consumer_ready") is True
        and stop_line.get("in_flight_rollback_policy_ready") is True
        and stop_line.get("rollback_target_ready") is True
    )

    non_claims = " ".join(handoff_summary.get("non_claims", []))
    nonclaims_preserved = (
        "It does not prove route-family owner transfer." in non_claims
        and "It does not prove storage/artifact ownership handoff." in non_claims
        and "It does not prove broad public /api cutover." in non_claims
        and "It does not prove Python retirement." in non_claims
    )
    current_ready = (
        all_domains_ready
        and reliable_queue_ready
        and scheduler_handoff_ready
        and dependency_ready
        and nonclaims_preserved
    )

    return {
        "runtime_job_queue_handoff_current_ready": current_ready,
        "all_runtime_domains_handoff_ready": all_domains_ready,
        "reliable_queue_production_ready": reliable_queue_ready,
        "scheduler_handoff_current_ready": scheduler_handoff_ready,
        "runtime_job_queue_dependency_chain_ready": dependency_ready,
        "runtime_job_queue_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    runtime_job_queue_contracts_rs: str,
    config_rs: str,
    runtime_job_queue_contracts_probe_rs: str,
    reliable_queue_rs: str,
    reliable_queue_redis_rs: str,
    scheduler_lock_rs: str,
    scheduler_lock_redis_rs: str,
    error_log_cleanup_plan_rs: str,
    error_log_cleanup_handoff_evidence_rs: str,
    worker_owner_flip_guard_rs: str,
    worker_handoff_evidence_rs: str,
    memory_rebuild_table_fill_handoff_evidence_rs: str,
    scheduler_handoff_evidence_rs: str,
    moments_diary_worker_contracts_rs: str,
    runtime_job_queue_fixture: str,
    candidate_write_rs: str,
    app_rs: str,
    main_rs: str,
    backend_config: str,
    taskiq_broker: str,
    taskiq_scheduler: str,
    backup_service: str,
    backup_router: str,
    admin_router: str,
    memory_router: str,
    moments_router: str,
    diary_service: str,
    moments_service: str,
    memory_rebuild_service: str,
    backup_restore_service: str,
    error_log_service: str,
    rust_candidate_write_py: str,
    rag_writeback_service: str,
    backend_rust_readme: str,
    verification_evidence: str,
    env_example: str,
    env_dev_example: str,
    runtime_job_queue_handoff_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    runtime_contract_audit = audit_runtime_job_queue_contract_catalog(
        runtime_job_queue_contracts_rs,
        runtime_job_queue_fixture,
    )
    runtime_job_queue_contracts_probe_audit = (
        audit_runtime_job_queue_contracts_probe_source(
            runtime_job_queue_contracts_probe_rs
        )
    )
    reliable_queue_audit = audit_reliable_queue_scaffold_source(reliable_queue_rs)
    reliable_queue_redis_audit = audit_reliable_queue_redis_adapter_source(
        reliable_queue_redis_rs
    )
    scheduler_lock_audit = audit_scheduler_lock_scaffold_source(scheduler_lock_rs)
    scheduler_lock_redis_audit = audit_scheduler_lock_redis_adapter_source(
        scheduler_lock_redis_rs
    )
    error_log_cleanup_plan_audit = audit_error_log_cleanup_plan_source(
        error_log_cleanup_plan_rs
    )
    error_log_cleanup_handoff_evidence_audit = (
        audit_error_log_cleanup_handoff_evidence_source(
            error_log_cleanup_handoff_evidence_rs
        )
    )
    worker_owner_flip_guard_audit = audit_worker_owner_flip_guard_source(
        worker_owner_flip_guard_rs
    )
    worker_handoff_evidence_audit = audit_worker_handoff_evidence_source(
        worker_handoff_evidence_rs
    )
    memory_rebuild_table_fill_handoff_evidence_audit = (
        audit_memory_rebuild_table_fill_handoff_evidence_source(
            memory_rebuild_table_fill_handoff_evidence_rs
        )
    )
    scheduler_handoff_evidence_audit = audit_scheduler_handoff_evidence_source(
        scheduler_handoff_evidence_rs
    )
    moments_diary_worker_contracts_audit = audit_moments_diary_worker_contracts_source(
        moments_diary_worker_contracts_rs
    )
    candidate_write_audit = audit_candidate_write_queue_source(
        candidate_write_rs,
        config_rs,
    )
    rust_parity_audit = audit_rust_parity_surface(app_rs, main_rs)
    python_taskiq_audit = audit_python_taskiq_truth(
        backend_config,
        taskiq_broker,
        taskiq_scheduler,
        backup_service,
        backup_router,
        admin_router,
        memory_router,
        moments_router,
        diary_service,
        moments_service,
        memory_rebuild_service,
        backup_restore_service,
        error_log_service,
        rust_candidate_write_py,
        rag_writeback_service,
    )
    env_examples_audit = audit_env_examples(env_example, env_dev_example)
    readme_audit = audit_readme(backend_rust_readme)
    verification_audit = audit_verification_evidence(verification_evidence)
    runtime_job_queue_handoff_current = (
        runtime_job_queue_handoff_current_summary_gates(
            runtime_job_queue_handoff_summary
        )
    )

    stop_line = {
        "runtime_job_queue_contract_catalog_ready": _ready(runtime_contract_audit),
        "runtime_job_queue_contracts_probe_ready": _ready(
            runtime_job_queue_contracts_probe_audit
        ),
        "reliable_queue_scaffold_source_ready": _ready(reliable_queue_audit),
        "reliable_queue_redis_adapter_source_ready": _ready(
            reliable_queue_redis_audit
        ),
        "scheduler_lock_scaffold_source_ready": _ready(scheduler_lock_audit),
        "scheduler_lock_redis_adapter_source_ready": _ready(scheduler_lock_redis_audit),
        "error_log_cleanup_plan_source_ready": _ready(error_log_cleanup_plan_audit),
        "error_log_cleanup_handoff_evidence_ready": _ready(
            error_log_cleanup_handoff_evidence_audit
        ),
        "worker_owner_flip_guard_ready": _ready(worker_owner_flip_guard_audit),
        "worker_handoff_evidence_ready": _ready(worker_handoff_evidence_audit),
        "memory_rebuild_table_fill_handoff_evidence_ready": _ready(
            memory_rebuild_table_fill_handoff_evidence_audit
        ),
        "scheduler_handoff_evidence_ready": _ready(scheduler_handoff_evidence_audit),
        "moments_diary_worker_contracts_source_ready": _ready(
            moments_diary_worker_contracts_audit
        ),
        "candidate_write_queue_source_ready": _ready(candidate_write_audit),
        "rust_parity_surface_ready": _ready(rust_parity_audit),
        "python_taskiq_runtime_truth_ready": _ready(python_taskiq_audit),
        "env_examples_ready": _ready(env_examples_audit),
        "readme_ready": _ready(readme_audit),
        "verification_evidence_ready": _ready(verification_audit),
    }
    stop_line["runtime_job_queue_contract_truth_ready"] = all(stop_line.values())

    return {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "files": {
            "runtime_job_queue_contracts_rs": display_path(
                RUNTIME_JOB_QUEUE_CONTRACTS_RS
            ),
            "runtime_job_queue_contracts_probe_rs": display_path(
                RUNTIME_JOB_QUEUE_CONTRACTS_PROBE_RS
            ),
            "reliable_queue_rs": display_path(RELIABLE_QUEUE_RS),
            "reliable_queue_redis_rs": display_path(RELIABLE_QUEUE_REDIS_RS),
            "scheduler_lock_rs": display_path(SCHEDULER_LOCK_RS),
            "scheduler_lock_redis_rs": display_path(SCHEDULER_LOCK_REDIS_RS),
            "error_log_cleanup_plan_rs": display_path(ERROR_LOG_CLEANUP_PLAN_RS),
            "error_log_cleanup_handoff_evidence_rs": display_path(
                ERROR_LOG_CLEANUP_HANDOFF_EVIDENCE_RS
            ),
            "worker_owner_flip_guard_rs": display_path(WORKER_OWNER_FLIP_GUARD_RS),
            "worker_handoff_evidence_rs": display_path(WORKER_HANDOFF_EVIDENCE_RS),
            "memory_rebuild_table_fill_handoff_evidence_rs": display_path(
                MEMORY_REBUILD_TABLE_FILL_HANDOFF_EVIDENCE_RS
            ),
            "scheduler_handoff_evidence_rs": display_path(SCHEDULER_HANDOFF_EVIDENCE_RS),
            "moments_diary_worker_contracts_rs": display_path(
                MOMENTS_DIARY_WORKER_CONTRACTS_RS
            ),
            "runtime_job_queue_fixture": display_path(RUNTIME_JOB_QUEUE_FIXTURE),
            "backend_config": display_path(BACKEND_CONFIG),
            "candidate_write_rs": display_path(CANDIDATE_WRITE_RS),
            "rust_candidate_write_py": display_path(RUST_CANDIDATE_WRITE_PY),
            "app_rs": display_path(APP_RS),
            "main_rs": display_path(MAIN_RS),
            "taskiq_broker": display_path(TASKIQ_BROKER),
            "taskiq_scheduler": display_path(TASKIQ_SCHEDULER),
            "backup_service": display_path(BACKUP_SERVICE),
            "backup_router": display_path(BACKUP_ROUTER),
            "admin_router": display_path(ADMIN_ROUTER),
            "memory_router": display_path(MEMORY_ROUTER),
            "moments_router": display_path(MOMENTS_ROUTER),
            "backup_restore_service": display_path(BACKUP_RESTORE_SERVICE),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "env_example": display_path(ENV_EXAMPLE),
            "env_dev_example": display_path(ENV_DEV_EXAMPLE),
        "runtime_job_queue_handoff_current_summary": display_path(
            RUNTIME_JOB_QUEUE_HANDOFF_CURRENT_SUMMARY
        ),
        "config_rs": display_path(CONFIG_RS),
    },
        "details": {
            "runtime_job_queue_contract_catalog": runtime_contract_audit,
            "runtime_job_queue_contracts_probe": runtime_job_queue_contracts_probe_audit,
            "reliable_queue_scaffold_source": reliable_queue_audit,
            "reliable_queue_redis_adapter_source": reliable_queue_redis_audit,
            "scheduler_lock_scaffold_source": scheduler_lock_audit,
            "scheduler_lock_redis_adapter_source": scheduler_lock_redis_audit,
            "error_log_cleanup_plan_source": error_log_cleanup_plan_audit,
            "error_log_cleanup_handoff_evidence": error_log_cleanup_handoff_evidence_audit,
            "worker_owner_flip_guard": worker_owner_flip_guard_audit,
            "worker_handoff_evidence": worker_handoff_evidence_audit,
            "memory_rebuild_table_fill_handoff_evidence": memory_rebuild_table_fill_handoff_evidence_audit,
            "scheduler_handoff_evidence": scheduler_handoff_evidence_audit,
            "moments_diary_worker_contracts": moments_diary_worker_contracts_audit,
            "candidate_write_queue_source": candidate_write_audit,
            "rust_parity_surface": rust_parity_audit,
            "python_taskiq_runtime_truth": python_taskiq_audit,
            "env_examples": env_examples_audit,
            "readme": readme_audit,
            "verification_evidence": verification_audit,
            "runtime_job_queue_handoff_current": runtime_job_queue_handoff_current,
        },
        "runtime_job_queue_handoff_current": runtime_job_queue_handoff_current,
        "stop_line": stop_line,
        "conclusion": (
            "Runtime job queue contract truth is now explicit and executable for "
            "Phase 2 mapping only; this does not prove runtime/scheduler handoff, "
            "restore executor ownership, production reliable-queue runtime "
            "integration, production scheduler lock integration, production error-log "
            "cleanup stop-consuming/dead-letter promotion, live Redis "
            "duplicate-suppression proof under production cron, storage/artifact "
            "handoff, broad /api cutover, or Python retirement."
        ),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Audit backend-rust Phase 2 runtime job queue contract truth without "
            "claiming runtime/scheduler handoff."
        )
    )
    parser.add_argument(
        "--artifacts-dir",
        type=Path,
        default=None,
        help="Directory for JSON evidence output. Defaults under .omx/artifacts/.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    summary = build_summary(
        runtime_job_queue_contracts_rs=_read(RUNTIME_JOB_QUEUE_CONTRACTS_RS),
        config_rs=_read(CONFIG_RS),
        runtime_job_queue_contracts_probe_rs=_read(
            RUNTIME_JOB_QUEUE_CONTRACTS_PROBE_RS
        ),
        reliable_queue_rs=_read(RELIABLE_QUEUE_RS),
        reliable_queue_redis_rs=_read(RELIABLE_QUEUE_REDIS_RS),
        scheduler_lock_rs=_read(SCHEDULER_LOCK_RS),
        scheduler_lock_redis_rs=_read(SCHEDULER_LOCK_REDIS_RS),
        error_log_cleanup_plan_rs=_read(ERROR_LOG_CLEANUP_PLAN_RS),
        error_log_cleanup_handoff_evidence_rs=_read(
            ERROR_LOG_CLEANUP_HANDOFF_EVIDENCE_RS
        ),
        worker_owner_flip_guard_rs=_read(WORKER_OWNER_FLIP_GUARD_RS),
        worker_handoff_evidence_rs=_read(WORKER_HANDOFF_EVIDENCE_RS),
        memory_rebuild_table_fill_handoff_evidence_rs=_read(
            MEMORY_REBUILD_TABLE_FILL_HANDOFF_EVIDENCE_RS
        ),
        scheduler_handoff_evidence_rs=_read(SCHEDULER_HANDOFF_EVIDENCE_RS),
        moments_diary_worker_contracts_rs=_read(MOMENTS_DIARY_WORKER_CONTRACTS_RS),
        runtime_job_queue_fixture=_read(RUNTIME_JOB_QUEUE_FIXTURE),
        backend_config=_read(BACKEND_CONFIG),
        candidate_write_rs=_read(CANDIDATE_WRITE_RS),
        app_rs=_read(APP_RS),
        main_rs=_read(MAIN_RS),
        taskiq_broker=_read(TASKIQ_BROKER),
        taskiq_scheduler=_read(TASKIQ_SCHEDULER),
        backup_service=_read(BACKUP_SERVICE),
        backup_router=_read(BACKUP_ROUTER),
        admin_router=_read(ADMIN_ROUTER),
        memory_router=_read(MEMORY_ROUTER),
        moments_router=_read(MOMENTS_ROUTER),
        diary_service=_read(DIARY_SERVICE),
        moments_service=_read(MOMENTS_SERVICE),
        memory_rebuild_service=_read(MEMORY_REBUILD_SERVICE),
        backup_restore_service=_read(BACKUP_RESTORE_SERVICE),
        error_log_service=_read(ERROR_LOG_SERVICE),
        rust_candidate_write_py=_read(RUST_CANDIDATE_WRITE_PY),
        rag_writeback_service=_read(RAG_WRITEBACK_SERVICE),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        env_example=_read(ENV_EXAMPLE),
        env_dev_example=_read(ENV_DEV_EXAMPLE),
        runtime_job_queue_handoff_summary=_read_json_if_exists(
            RUNTIME_JOB_QUEUE_HANDOFF_CURRENT_SUMMARY
        ),
    )
    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    (artifact_dir / "runtime-job-queue-contract-truth-summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n"
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0 if summary["stop_line"]["runtime_job_queue_contract_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
