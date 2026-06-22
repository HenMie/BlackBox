import json
from pathlib import Path


FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
QUEUE_FIXTURE = json.loads(
    (FIXTURES_DIR / "runtime_job_queue_contracts.json").read_text()
)


def _row(domain: str) -> dict:
    return next(item for item in QUEUE_FIXTURE["contracts"] if item["domain"] == domain)


def test_runtime_job_queue_contract_has_expected_domains():
    domains = [item["domain"] for item in QUEUE_FIXTURE["contracts"]]
    assert domains == [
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


def test_runtime_job_queue_contract_records_in_flight_rollback_policy_for_every_domain():
    for row in QUEUE_FIXTURE["contracts"]:
        assert row["in_flight_rollback_policy"].startswith(("drain:", "fail:", "requeue:"))
        assert row["dual_completion_window"].startswith(("forbidden:", "forbidden by contract only:"))

    backup = _row("backup_artifact_execute")
    assert "drain:" in backup["in_flight_rollback_policy"]
    assert "job_id/target_date" in backup["in_flight_rollback_policy"]
    assert "must not both write/close out" in backup["dual_completion_window"]

    scheduler = _row("python_scheduler_cron_domains")
    assert "Python scheduler as sole production producer" in scheduler["in_flight_rollback_policy"]
    assert "must not both emit the same schedule_key minute" in scheduler["dual_completion_window"]

    reliable = _row("reliable_queue_scaffold")
    assert "adapter candidate has no production in-flight work" in reliable["in_flight_rollback_policy"]
    assert "must choose drain/fail/requeue per domain" in reliable["in_flight_rollback_policy"]


def test_runtime_job_queue_contract_promotes_memory_writeback_finalize_to_rust_due_case():
    execute = _row("memory_writeback_execute")
    finalize = _row("memory_writeback_finalize")

    assert execute["queue"] == "rust-memory-writeback"
    assert execute["task_name"] == "rust.memory_writeback.execute"
    assert execute["consumer_owner"] == "rust memory-writeback-worker"
    assert "due auto-fill finalize closeout" in execute["status_owner"]
    assert "memory_writeback_task opt-in rollback fallback" in execute["rollback_target"]
    assert "PYTHON_MEMORY_WRITEBACK_WORKER_ENABLED=true" in execute["rollback_target"]
    assert "PYTHON_MEMORY_WRITEBACK_FINALIZE_WORKER_ENABLED=true" in execute["rollback_target"]
    assert "Rust execute ownership now includes finalize eligibility" in execute["stop_line"]
    assert "due auto-fill finalize runtime closeout" in execute["stop_line"]
    assert "memory_rebuild table_fill/all runtime" in execute["stop_line"]
    assert "Python retirement" in execute["stop_line"]

    assert finalize["queue"] == "rust-memory-writeback"
    assert finalize["task_name"] == "rust.memory_writeback.execute::due_auto_fill_finalize"
    assert (
        finalize["producer_owner"]
        == "rust memory-writeback-worker when finalize eligibility finds due auto-fill work"
    )
    assert "rust memory-writeback-worker due auto-fill runtime" in finalize["consumer_owner"]
    assert "default-disabled opt-in rollback compatibility" in finalize["consumer_owner"]
    assert "PYTHON_MEMORY_WRITEBACK_FINALIZE_WORKER_ENABLED=false" in finalize["consumer_owner"]
    assert (
        finalize["status_owner"]
        == "rust for due auto-fill finalize progress/result closeout; Python finalize task is rollback compatibility only"
    )
    assert "no separate TaskIQ finalize payload in the default path" in finalize["idempotency_key"]
    assert "no Python TaskIQ retry in the default path" in finalize["retry_policy"]
    assert "closes due-case inline after BRPOP execute consumption" in finalize["visibility_timeout"]
    assert "PYTHON_MEMORY_WRITEBACK_FINALIZE_WORKER_ENABLED=true" in finalize["rollback_target"]
    assert "legacy/manual finalize payloads only" in finalize["rollback_target"]
    assert "let already-claimed Rust memory-writeback execute/finalize due-case work finish" in finalize["in_flight_rollback_policy"]
    assert "Rust due auto-fill finalize runtime and Python memory_writeback_finalize_task must not both close out" in finalize["dual_completion_window"]
    assert "Rust memory-writeback-worker now owns default due auto-fill finalize progress/result closeout" in finalize["stop_line"]
    assert "default-disabled rollback compatibility only" in finalize["stop_line"]
    assert "not memory_rebuild table_fill/all runtime migration" in finalize["stop_line"]
    assert "not Python retirement" in finalize["stop_line"]


def test_runtime_job_queue_contract_keeps_restore_trigger_python_rollback_explicit():
    restore = _row("restore_trigger_to_python_taskiq")

    assert restore["queue"] == "taskiq"
    assert restore["task_name"] == "app.services.backup:restore_user_task"
    assert "Python restore_user_task opt-in rollback compatibility" in restore["consumer_owner"]
    assert "PYTHON_RESTORE_WORKER_ENABLED=false" in restore["consumer_owner"]
    assert "PYTHON_RESTORE_WORKER_ENABLED=true" in restore["rollback_target"]
    assert (
        "already-enqueued Python restore_user_task jobs remain on Python"
        in restore["in_flight_rollback_policy"]
    )
    assert "Rust restore-worker and Python restore_user_task must not run in parallel" in restore["dual_completion_window"]
    assert "default Rust restore executor uses job_id + filename" in restore["idempotency_key"]
    assert "default exact restore trigger emits rust.restore.execute" in restore["stop_line"]
    assert "not backup/export/restore emitter shutdown" in restore["stop_line"]
    assert "not Python retirement" in restore["stop_line"]


def test_runtime_job_queue_contract_records_restore_executor_default_lane():
    restore = _row("restore_artifact_execute")

    assert restore["queue"] == "rust-restore-artifact"
    assert restore["task_name"] == "rust.restore.execute"
    assert "rust restore-worker default runtime" in restore["consumer_owner"]
    assert "PYTHON_RESTORE_WORKER_ENABLED=false" in restore["consumer_owner"]
    assert "PYTHON_RESTORE_WORKER_ENABLED=true" in restore["rollback_target"]
    assert (
        "active Rust restore job_id finishes through Rust closeout or fails/dead-letters"
        in restore["in_flight_rollback_policy"]
    )
    assert (
        "Python restore_user_task and Rust restore-worker must not both import/close out"
        in restore["dual_completion_window"]
    )
    assert "job_id + filename" in restore["idempotency_key"]
    assert "rust-restore-artifact-dead-letter" in restore["dead_letter"]
    assert "Rust restore-worker owns the default restore artifact execute runtime" in restore["stop_line"]
    assert "does not prove restore storage/artifact ownership transfer" in restore["stop_line"]
    assert "not Python retirement" in restore["stop_line"]


def test_runtime_job_queue_contract_keeps_scheduler_stop_line_explicit():
    scheduler = _row("python_scheduler_cron_domains")

    assert scheduler["producer_owner"] == "python TaskIQ scheduler"
    assert "backup_cron_task" in scheduler["task_name"]
    assert "diary_cron_task" in scheduler["task_name"]
    assert "moment_cron_task" in scheduler["task_name"]
    assert "Rust scheduler lock scaffold exists" in scheduler["idempotency_key"]
    assert "no production leader-election key is wired yet" in scheduler["idempotency_key"]
    assert "no production scheduler owner" in scheduler["stop_line"]


def test_runtime_job_queue_contract_promotes_table_fill_all_to_rust_default():
    table_fill = _row("memory_rebuild_table_fill_all")

    assert table_fill["queue"] == "rust-memory-rebuild"
    assert table_fill["task_name"] == "rust.memory_rebuild.execute"
    assert table_fill["producer_owner"] == "rust candidate_write memory_rebuild_runtime start"
    assert "rust memory-rebuild-worker table_fill/all runtime" in table_fill["consumer_owner"]
    assert "PYTHON_MEMORY_REBUILD_WORKER_ENABLED=false" in table_fill["consumer_owner"]
    assert "Python memory_rebuild_task table_fill/all branch opt-in rollback fallback" in table_fill["rollback_target"]
    assert "PYTHON_MEMORY_REBUILD_WORKER_ENABLED=true" in table_fill["rollback_target"]
    assert "active Rust table_fill/all jobs finish" in table_fill["in_flight_rollback_policy"]
    assert "must not both mutate the same rebuild AsyncJob job_id" in table_fill["dual_completion_window"]
    assert "Rust memory-rebuild-worker owns table_fill/all default" in table_fill["stop_line"]
    assert "not full scheduler/runtime handoff" in table_fill["stop_line"]
    assert "not Python retirement" in table_fill["stop_line"]


def test_runtime_job_queue_contract_binds_moments_diary_worker_source_bound_closeout():
    moments = _row("moments_publish_ai_reply")
    diary = _row("diary_generation")

    assert moments["queue"] == "rust-moments-worker"
    assert (
        moments["task_name"]
        == "rust.moments.publish.execute / rust.moments.ai_reply.execute"
    )
    assert "rust moments-diary-worker closeout runtime" in moments["consumer_owner"]
    assert "execute and success-ack source-bound moment_publish closeout" in moments["consumer_owner"]
    assert "source-bound moment_ai_reply AIMomentInteraction closeout" in moments["consumer_owner"]
    assert "Python moment_publish_task and moment_ai_reply_task are rollback/current" in moments["consumer_owner"]
    assert "moment_publish:{request_key}" in moments["idempotency_key"]
    assert "moment_ai_reply:{interaction_id}" in moments["idempotency_key"]
    assert "success-acks moment_publish only after Rust generation/write/vector closeout completes" in moments["retry_policy"]
    assert "success-acks moment_ai_reply only after Rust reply generation" in moments["retry_policy"]
    assert "deterministic AIMomentInteraction actor_type='ai' insert/idempotency closeout" in moments["retry_policy"]
    assert moments["dead_letter"] == (
        "rust-moments-worker-dead-letter receives failed moment_publish or "
        "moment_ai_reply closeout envelopes after 3 attempts; live Python worker shutdown and production "
        "closeout handoff are not proven"
    )
    assert "must not both close out" in moments["dual_completion_window"]
    assert "deterministic moment_ai_reply closeout" in moments["dual_completion_window"]
    assert "execute source-bound moment_publish and moment_ai_reply closeout" in moments["stop_line"]
    assert "success-ack only after Rust closeout completes" in moments["stop_line"]
    assert "not Python worker shutdown" in moments["stop_line"]
    assert "not no-dual-consumer production proof" in moments["stop_line"]
    assert "not Python retirement" in moments["stop_line"]

    assert diary["queue"] == "rust-diary-worker"
    assert diary["task_name"] == "rust.diary.generate.execute"
    assert "rust moments-diary-worker closeout runtime" in diary["consumer_owner"]
    assert "execute Rust diary generation/write/vector closeout" in diary["consumer_owner"]
    assert "Python diary_generation_task remains rollback/current" in diary["consumer_owner"]
    assert "diary_generation:{target_date}" in diary["idempotency_key"]
    assert "success-acks diary_generation only after Rust generation/write/vector closeout completes" in diary["retry_policy"]
    assert diary["dead_letter"] == (
        "rust-diary-worker-dead-letter receives failed diary_generation closeout "
        "envelopes after 3 attempts; live Python worker shutdown and production "
        "closeout handoff are not proven"
    )
    assert "user_id/character_id/target_date diary identity" in diary[
        "dual_completion_window"
    ]
    assert "Rust success ack is allowed only after source-bound diary_generation closeout" in diary[
        "dual_completion_window"
    ]
    assert "execute source-bound diary_generation closeout" in diary["stop_line"]
    assert "success-ack only after Rust closeout completes" in diary["stop_line"]
    assert "not Python worker shutdown" in diary["stop_line"]
    assert "not no-dual-consumer production proof" in diary["stop_line"]
    assert "not Python retirement" in diary["stop_line"]


def test_runtime_job_queue_contract_identifies_rust_worker_lanes_without_handoff_overclaim():
    backup = _row("backup_artifact_execute")
    export = _row("export_artifact_execute")
    memory_rebuild = _row("memory_rebuild_vectors")
    maintenance_cleanup = _row("maintenance_error_log_cleanup")

    assert backup["queue"] == "rust-backup-artifact"
    assert "rust backup-worker default runtime" in backup["consumer_owner"]
    assert "PYTHON_BACKUP_WORKER_ENABLED=false" in backup["consumer_owner"]
    assert "PYTHON_BACKUP_WORKER_ENABLED=true" in backup["rollback_target"]
    assert "backup_cron_task remains scheduler producer fallback" in backup["rollback_target"]
    assert "active Rust backup job_id/target_date finishes" in backup["in_flight_rollback_policy"]
    assert "must not both write/close out the same backup AsyncJob job_id" in backup["dual_completion_window"]
    assert "does not prove backup storage/artifact ownership" in backup["stop_line"]
    assert "not backup/export emitter shutdown" in backup["stop_line"]
    assert "not backup cron scheduler handoff" in backup["stop_line"]
    assert "not Python retirement" in backup["stop_line"]
    assert export["queue"] == "rust-export-artifact"
    assert "rust export-worker default runtime" in export["consumer_owner"]
    assert "PYTHON_EXPORT_WORKER_ENABLED=false" in export["consumer_owner"]
    assert "PYTHON_EXPORT_WORKER_ENABLED=true" in export["rollback_target"]
    assert "active Rust export job_id finishes" in export["in_flight_rollback_policy"]
    assert "must not both write/close out the same export AsyncJob job_id" in export["dual_completion_window"]
    assert "not storage/artifact owner handoff" in export["stop_line"]
    assert "not backup/export emitter shutdown" in export["stop_line"]
    assert "not Python retirement" in export["stop_line"]
    assert memory_rebuild["queue"] == "rust-memory-rebuild"
    assert "rust memory-rebuild-worker vectors runtime" in memory_rebuild["consumer_owner"]
    assert "PYTHON_MEMORY_REBUILD_VECTORS_WORKER_ENABLED=false" in memory_rebuild["consumer_owner"]
    assert "PYTHON_MEMORY_REBUILD_VECTORS_WORKER_ENABLED=true" in memory_rebuild["rollback_target"]
    assert "active Rust vectors jobs finish" in memory_rebuild["in_flight_rollback_policy"]
    assert "must not both mutate vectors for the same AsyncJob job_id" in memory_rebuild["dual_completion_window"]
    assert "Rust memory-rebuild-worker owns vectors-mode default" in memory_rebuild["stop_line"]
    assert "vectors and table_fill/all now share Rust-owned default memory_rebuild runtime lanes" in memory_rebuild["stop_line"]
    table_fill = _row("memory_rebuild_table_fill_all")
    assert table_fill["queue"] == memory_rebuild["queue"] == "rust-memory-rebuild"
    assert "rust memory-rebuild-worker table_fill/all runtime" in table_fill["consumer_owner"]
    assert "PYTHON_MEMORY_REBUILD_WORKER_ENABLED=false" in table_fill["consumer_owner"]
    assert "not Python retirement" in memory_rebuild["stop_line"]
    assert maintenance_cleanup["queue"] == "rust-maintenance-error-log-cleanup"
    assert (
        maintenance_cleanup["consumer_owner"]
        == "Rust maintenance-worker runtime (BLACKBOX_RUST_ROLE=maintenance-worker)"
    )
    assert "rust-maintenance-error-log-cleanup-processing" in maintenance_cleanup[
        "visibility_timeout"
    ]
    assert "rust-maintenance-error-log-cleanup-processing-deadline" in maintenance_cleanup[
        "visibility_timeout"
    ]
    assert "processing-queue ack" in maintenance_cleanup["retry_policy"]
    assert (
        "Python cleanup_error_logs_task remains opt-in rollback compatibility fallback"
        in maintenance_cleanup["stop_line"]
    )
    assert "processing-deadline lease-index" in maintenance_cleanup["stop_line"]
    assert "retry/dead-letter queue materialization" in maintenance_cleanup["stop_line"]
    assert "scheduler transfer" in maintenance_cleanup["stop_line"]
    assert "broad admin ownership" in maintenance_cleanup["stop_line"]
    assert "Python retirement remain unproven" in maintenance_cleanup["stop_line"]


def test_runtime_job_queue_contract_marks_reliable_queue_as_prep_only():
    reliable_queue = _row("reliable_queue_scaffold")

    assert reliable_queue["queue"] == "rust-reliable-queue-scaffold"
    assert (
        reliable_queue["task_name"]
        == "rust.reliable_queue.claim_ack_retry_dead_letter"
    )
    assert "adapter candidate only" in reliable_queue["producer_owner"]
    assert "availability-gated Lua claim" in reliable_queue["consumer_owner"]
    assert "dead-letter invalid processing payloads" in reliable_queue["consumer_owner"]
    assert "RPOPLPUSH" in reliable_queue["consumer_owner"]
    assert "LREM" in reliable_queue["consumer_owner"]
    assert "LPUSH retry/dead-letter" in reliable_queue["consumer_owner"]
    assert "available_at_epoch_ms-gated claim plans" in reliable_queue["visibility_timeout"]
    assert (
        "claim-cycle summaries that report the expired requeue batch before the next claim"
        in reliable_queue["visibility_timeout"]
    )
    assert "processing-deadline sorted-set index" in reliable_queue["visibility_timeout"]
    assert "cleared on ack/retry/dead-letter" in reliable_queue["visibility_timeout"]
    assert "expired processing-payload requeue primitives" in reliable_queue["visibility_timeout"]
    assert "bounded batch drain" in reliable_queue["visibility_timeout"]
    assert "read-only depth snapshots" in reliable_queue["visibility_timeout"]
    assert "ready/processing/dead-letter/deadline lanes" in reliable_queue["visibility_timeout"]
    assert "raw payload" in reliable_queue["dead_letter"]
    assert (
        "generic reliable queue is not yet wired to all production queues"
        in reliable_queue["visibility_timeout"]
    )
    assert "Phase 2 prep only" in reliable_queue["stop_line"]
    assert "does not replace TaskIQ" in reliable_queue["stop_line"]
    assert "existing production worker dequeue paths" in reliable_queue["stop_line"]
    assert "production job runtime" in reliable_queue["stop_line"]


def test_runtime_job_queue_contract_marks_scheduler_lock_as_prep_only():
    scheduler_lock = _row("scheduler_lock_scaffold")

    assert scheduler_lock["queue"] == "rust-scheduler-lock-scaffold"
    assert (
        scheduler_lock["task_name"]
        == "rust.scheduler_lock.acquire_or_suppress_duplicate"
    )
    assert (
        "Python TaskIQ scheduler remains production producer"
        in scheduler_lock["producer_owner"]
    )
    assert "domain + schedule_key + run_at_epoch_ms" in scheduler_lock["idempotency_key"]
    assert "SET PX NX lock writes" in scheduler_lock["visibility_timeout"]
    assert "not wired to production cron" in scheduler_lock["visibility_timeout"]
    assert "Phase 2 prep only" in scheduler_lock["stop_line"]
    assert "does not replace Python TaskIQ scheduler" in scheduler_lock["stop_line"]
    assert "live duplicate-suppression under production cron" in scheduler_lock["stop_line"]
    assert "retire Python" in scheduler_lock["stop_line"]
