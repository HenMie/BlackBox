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

REQUIRED_NON_CLAIMS = (
    "It does not prove runtime/scheduler handoff.",
    "It does not prove live broker/scheduler/worker ownership.",
    "It does not prove production reliable-queue worker ownership.",
    "It does not prove route-family owner transfer.",
    "It does not prove storage/artifact ownership handoff.",
    "It does not prove broad public /api cutover.",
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
        runtime_job_queue_handoff_summary=None,
    )


def build_summary(*, truth_summary: dict[str, Any]) -> dict[str, Any]:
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

    blocker_refs = {
        "memory_writeback_execute": "Python memory writeback worker remains current consumer until old-consumer shutdown, drain, no-dual-consumer, status closeout, and rollback evidence exist.",
        "memory_writeback_finalize": "Python memory writeback finalize worker remains current consumer until live worker handoff evidence exists.",
        "memory_rebuild_vectors": "Vectors-only memory rebuild prep exists below full memory runtime worker handoff.",
        "export_artifact_execute": "Rust export worker prep exists below production reliable-queue integration and old-consumer shutdown.",
        "backup_artifact_execute": "Rust backup worker prep exists below production reliable-queue integration and old-consumer shutdown.",
        "restore_trigger_to_python_taskiq": "Restore trigger remains Python TaskIQ by default until restore runtime handoff proof closes.",
        "restore_artifact_execute": "Rust restore worker candidate remains flag-gated below live queue drain/no-dual-consumer and rollback evidence.",
        "python_scheduler_cron_domains": "Python TaskIQ scheduler remains current production scheduler for backup/moments/diary cron domains.",
        "moments_publish_ai_reply": "Moments worker candidate remains below LLM/write execution, old-consumer shutdown, and no-dual-consumer proof.",
        "diary_generation": "Diary worker candidate remains below generation/write execution, old-consumer shutdown, and no-dual-consumer proof.",
        "memory_rebuild_table_fill_all": "table_fill/all runtime remains Python-owned until handoff evidence and route-family readiness close.",
        "memory_rebuild_table_fill_handoff_evidence": "Decision evidence packet exists below table_fill/all Rust queue adoption.",
        "maintenance_error_log_cleanup": "Maintenance cleanup candidate remains below live old-consumer shutdown, queue drain, no-dual-consumer, and cleanup authority proof.",
        "reliable_queue_scaffold": "Reliable queue adapter is Phase 2 prep only, not production worker dequeue wiring.",
        "scheduler_lock_scaffold": "Scheduler lock adapter is Phase 2 prep only, not production cron ownership.",
        "scheduler_handoff_evidence": "Scheduler handoff evidence remains decision evidence below old-emitter shutdown and no-dual-scheduler proof.",
    }
    domains: dict[str, dict[str, Any]] = {}
    for domain in EXPECTED_RUNTIME_JOB_QUEUE_DOMAINS:
        domains[domain] = {
            "ready": False,
            "evidence_ref": "",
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
        "stop_line": {
            "runtime_job_queue_contract_truth_ready": contract_truth_ready,
            "python_old_consumers_shutdown_ready": False,
            "queue_drain_observed": False,
            "no_dual_consumer_ready": False,
            "in_flight_rollback_policy_ready": False,
            "rollback_target_ready": False,
        },
        "non_claims": list(REQUIRED_NON_CLAIMS),
        "current_binding_ready": source_chain_ready,
        "truth_summary_details": {
            "runtime_job_queue_contract_catalog": details.get(
                "runtime_job_queue_contract_catalog", {}
            ),
            "runtime_job_queue_handoff_current": truth_summary.get(
                "runtime_job_queue_handoff_current", {}
            ),
        },
        "conclusion": (
            "Runtime job queue handoff current evidence is source-bound as blocked "
            "current truth: queue contracts, reliable-queue prep, scheduler lock prep, "
            "and worker handoff evidence packets are executable evidence surfaces, but "
            "production reliable-queue wiring, old-consumer shutdown, queue drain, "
            "no-dual-consumer proof, in-flight rollback execution, rollback target "
            "verification, route-family owner transfer, storage/artifact handoff, "
            "broad /api cutover, and Python retirement remain non-claims."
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

    summary = build_summary(truth_summary=_build_truth_summary())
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
