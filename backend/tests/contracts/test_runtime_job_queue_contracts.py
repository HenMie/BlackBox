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
        "export_artifact_execute",
        "backup_artifact_execute",
        "restore_trigger_to_python_taskiq",
        "restore_artifact_execute",
        "python_scheduler_cron_domains",
        "moments_publish_ai_reply",
        "diary_generation",
        "maintenance_error_log_cleanup",
        "reliable_queue_scaffold",
        "scheduler_lock_scaffold",
        "scheduler_handoff_evidence",
    ]
    assert not any("memory" in domain or "table_fill" in domain for domain in domains)


def test_runtime_job_queue_contract_records_rollback_policy_for_every_domain():
    for row in QUEUE_FIXTURE["contracts"]:
        assert row["in_flight_rollback_policy"].startswith(("drain:", "fail:", "requeue:"))
        assert row["dual_completion_window"].startswith(
            ("forbidden:", "forbidden by contract only:")
        )


def test_runtime_job_queue_contract_keeps_restore_lanes_explicit():
    trigger = _row("restore_trigger_to_python_taskiq")
    runtime = _row("restore_artifact_execute")
    assert trigger["task_name"] == "app.services.backup:restore_user_task"
    assert "PYTHON_RESTORE_WORKER_ENABLED=true" in trigger["rollback_target"]
    assert runtime["task_name"] == "rust.restore.execute"
    assert runtime["queue"] == "rust-restore-artifact"
    assert "rust restore-worker default runtime" in runtime["consumer_owner"]


def test_runtime_job_queue_contract_binds_current_worker_lanes():
    assert _row("export_artifact_execute")["queue"] == "rust-export-artifact"
    assert _row("backup_artifact_execute")["queue"] == "rust-backup-artifact"
    assert _row("moments_publish_ai_reply")["queue"] == "rust-moments-worker"
    assert _row("diary_generation")["queue"] == "rust-diary-worker"
    assert (
        _row("maintenance_error_log_cleanup")["queue"]
        == "rust-maintenance-error-log-cleanup"
    )


def test_runtime_job_queue_contract_keeps_scheduler_and_queue_scaffolds_visible():
    scheduler = _row("python_scheduler_cron_domains")
    assert scheduler["producer_owner"] == "python TaskIQ scheduler"
    assert "no production scheduler owner" in scheduler["stop_line"]
    assert "adapter candidate has no production in-flight work" in _row(
        "reliable_queue_scaffold"
    )["in_flight_rollback_policy"]
