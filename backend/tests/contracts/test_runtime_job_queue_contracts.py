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


def test_runtime_job_queue_contract_keeps_restore_trigger_python_runtime_explicit():
    restore = _row("restore_trigger_to_python_taskiq")

    assert restore["queue"] == "taskiq"
    assert restore["task_name"] == "app.services.backup:restore_user_task"
    assert restore["consumer_owner"] == "python TaskIQ restore worker"
    assert restore["rollback_target"] == "Python POST /api/v1/data/restore router and restore_user_task"
    assert (
        "already-enqueued Python restore_user_task jobs remain on Python"
        in restore["in_flight_rollback_policy"]
    )
    assert (
        "disabling Rust restore executor sends new exact-match restore trigger jobs back to Python TaskIQ"
        in restore["in_flight_rollback_policy"]
    )
    assert "Rust restore executor and Python restore_user_task must not run in parallel" in restore["dual_completion_window"]
    assert "Rust executor candidate uses job_id + filename" in restore["idempotency_key"]
    assert (
        "Default exact restore trigger ingress remains Python restore runtime"
        in restore["stop_line"]
    )


def test_runtime_job_queue_contract_records_restore_executor_candidate_lane():
    restore = _row("restore_artifact_execute")

    assert restore["queue"] == "rust-restore-artifact"
    assert restore["task_name"] == "rust.restore.execute"
    assert restore["consumer_owner"] == "rust restore-worker candidate path"
    assert restore["rollback_target"] == "Python restore_user_task and Python POST /api/v1/data/restore router"
    assert (
        "active Rust restore job_id finishes through Rust closeout or fails/dead-letters"
        in restore["in_flight_rollback_policy"]
    )
    assert (
        "Python restore_user_task rollback handles new restore jobs"
        in restore["in_flight_rollback_policy"]
    )
    assert (
        "Python restore_user_task and Rust restore-worker must not both import/close out"
        in restore["dual_completion_window"]
    )
    assert "job_id + filename" in restore["idempotency_key"]
    assert "rust-restore-artifact-dead-letter" in restore["dead_letter"]
    assert "flag-gated Rust worker path" in restore["stop_line"]
    assert "does not prove old Python restore stop-consuming" in restore["stop_line"]


def test_runtime_job_queue_contract_keeps_scheduler_stop_line_explicit():
    scheduler = _row("python_scheduler_cron_domains")

    assert scheduler["producer_owner"] == "python TaskIQ scheduler"
    assert "backup_cron_task" in scheduler["task_name"]
    assert "diary_cron_task" in scheduler["task_name"]
    assert "moment_cron_task" in scheduler["task_name"]
    assert "Rust scheduler lock scaffold exists" in scheduler["idempotency_key"]
    assert "no production leader-election key is wired yet" in scheduler["idempotency_key"]
    assert "no production scheduler owner" in scheduler["stop_line"]


def test_runtime_job_queue_contract_keeps_table_fill_all_python_owned():
    table_fill = _row("memory_rebuild_table_fill_all")

    assert table_fill["queue"] == "taskiq"
    assert table_fill["task_name"] == "app.services.memory_rebuild:memory_rebuild_task"
    assert table_fill["consumer_owner"] == "python TaskIQ worker"
    assert "table_fill/all" in table_fill["stop_line"]


def test_runtime_job_queue_contract_keeps_moments_diary_worker_contracts_prep_only():
    moments = _row("moments_publish_ai_reply")
    diary = _row("diary_generation")

    assert moments["queue"] == "rust-moments-worker"
    assert (
        moments["task_name"]
        == "rust.moments.publish.execute / rust.moments.ai_reply.execute"
    )
    assert "Python moment_publish_task" in moments["consumer_owner"]
    assert "moment_publish:{request_key}" in moments["idempotency_key"]
    assert "moment_ai_reply:{interaction_id}" in moments["idempotency_key"]
    assert moments["dead_letter"] == (
        "rust-moments-worker-dead-letter receives failed envelopes after 3 "
        "attempts; live stop-consuming handoff not proven"
    )
    assert "must not both create or close out" in moments["dual_completion_window"]
    assert "not LLM generation" in moments["stop_line"]
    assert "Python worker shutdown" in moments["stop_line"]

    assert diary["queue"] == "rust-diary-worker"
    assert diary["task_name"] == "rust.diary.generate.execute"
    assert "Python diary_generation_task remains production owner" in diary["consumer_owner"]
    assert "diary_generation:{target_date}" in diary["idempotency_key"]
    assert "rust-diary-worker-dead-letter" in diary["dead_letter"]
    assert "user_id/character_id/target_date diary identity" in diary["dual_completion_window"]
    assert "AIDiaryEntry/vector DB mutation ownership" in diary["stop_line"]
    assert "Python retirement" in diary["stop_line"]


def test_runtime_job_queue_contract_identifies_rust_worker_lanes_without_handoff_overclaim():
    backup = _row("backup_artifact_execute")
    export = _row("export_artifact_execute")
    memory_rebuild = _row("memory_rebuild_vectors")
    maintenance_cleanup = _row("maintenance_error_log_cleanup")

    assert backup["queue"] == "rust-backup-artifact"
    assert backup["consumer_owner"] == "rust backup-worker"
    assert "does not prove backup storage/artifact ownership" in backup["stop_line"]
    assert export["queue"] == "rust-export-artifact"
    assert export["consumer_owner"] == "rust export-worker"
    assert "not storage/artifact owner handoff" in export["stop_line"]
    assert memory_rebuild["queue"] == "rust-memory-rebuild"
    assert memory_rebuild["consumer_owner"] == "rust memory-rebuild-worker"
    assert (
        "public /api/v1/memory traffic remain Python-owned"
        in memory_rebuild["stop_line"]
    )
    assert maintenance_cleanup["queue"] == "rust-maintenance-error-log-cleanup"
    assert maintenance_cleanup["consumer_owner"] == "Rust maintenance worker candidate path"
    assert "rust-maintenance-error-log-cleanup-processing" in maintenance_cleanup[
        "visibility_timeout"
    ]
    assert "rust-maintenance-error-log-cleanup-processing-deadline" in maintenance_cleanup[
        "visibility_timeout"
    ]
    assert "processing-queue ack" in maintenance_cleanup["retry_policy"]
    assert "Python stop-consuming" in maintenance_cleanup["stop_line"]
    assert "processing-deadline lease-index" in maintenance_cleanup["stop_line"]
    assert "retry/dead-letter queue materialization" in maintenance_cleanup["stop_line"]
    assert "live operational proof" in maintenance_cleanup["stop_line"]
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
