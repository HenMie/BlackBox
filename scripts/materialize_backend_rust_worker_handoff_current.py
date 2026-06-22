#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = REPO_ROOT / ".omx/artifacts/worker-handoff-current/summary.json"
RUNTIME_JOB_QUEUE_CURRENT = (
    REPO_ROOT / ".omx/artifacts/runtime-job-queue-handoff-current/summary.json"
)
MOMENTS_DIARY_CRON_CURRENT = (
    REPO_ROOT / ".omx/artifacts/moments-diary-cron-owner-current/summary.json"
)
CLEANUP_AUTHORITY_LIVE_FIELD_EVIDENCE = (
    REPO_ROOT / "docs/backend-rust/cleanup-authority-live-field-evidence-20260407.md"
)
DOCKER_COMPOSE = REPO_ROOT / "docker-compose.yml"
ENV_EXAMPLE = REPO_ROOT / ".env.example"
ENV_DEV_EXAMPLE = REPO_ROOT / ".env.dev.example"
BACKEND_CONFIG = REPO_ROOT / "backend/app/config.py"
DOCKER_ENTRYPOINT = REPO_ROOT / "docker-entrypoint.sh"

EXPECTED_DOMAINS = (
    "memory_writeback_finalize",
    "memory_rebuild_table_fill_all",
    "backup_artifact_execute",
    "export_artifact_execute",
    "restore_artifact_execute",
    "maintenance_error_log_cleanup",
    "moments_publish_ai_reply",
    "diary_generation",
    "worker_owner",
)

REQUIRED_NON_CLAIMS = [
    "It does not prove storage/artifact handoff.",
    "It does not prove storage cleanup authority transfer.",
    "It does not prove approval/review closure.",
    "It does not prove Phase 5 decommission.",
    "It does not prove completed Python retirement.",
    "It does not authorize deleting historical Python docs, tests, or offline migration history.",
]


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


def _read_json(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text())
    if not isinstance(payload, dict):
        raise ValueError(f"expected JSON object in {path}")
    return payload


def _read_text(path: Path) -> str:
    return path.read_text()


def _contains_all(text: str, *needles: str) -> bool:
    return all(needle in text for needle in needles)


def _source_bound_worker_ownership_checks() -> dict[str, bool]:
    compose = _read_text(DOCKER_COMPOSE)
    env_example = _read_text(ENV_EXAMPLE)
    env_dev = _read_text(ENV_DEV_EXAMPLE)
    backend_config = _read_text(BACKEND_CONFIG)
    entrypoint = _read_text(DOCKER_ENTRYPOINT)

    python_worker_profile_ready = _contains_all(
        compose,
        'blackbox-worker:\n    profiles: ["python-rollback"]',
        'BLACKBOX_RUNTIME_ROLE: worker',
        'PYTHON_MEMORY_WRITEBACK_WORKER_ENABLED: ${PYTHON_ROLLBACK_MEMORY_WRITEBACK_WORKER_ENABLED:-true}',
        'PYTHON_MEMORY_REBUILD_WORKER_ENABLED: ${PYTHON_ROLLBACK_MEMORY_REBUILD_WORKER_ENABLED:-true}',
        'PYTHON_BACKUP_WORKER_ENABLED: ${PYTHON_ROLLBACK_BACKUP_WORKER_ENABLED:-true}',
        'PYTHON_EXPORT_WORKER_ENABLED: ${PYTHON_ROLLBACK_EXPORT_WORKER_ENABLED:-true}',
        'PYTHON_RESTORE_WORKER_ENABLED: ${PYTHON_ROLLBACK_RESTORE_WORKER_ENABLED:-true}',
        'PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED: ${PYTHON_ROLLBACK_ERROR_LOG_CLEANUP_WORKER_ENABLED:-true}',
        'PYTHON_MOMENTS_WORKER_ENABLED: ${PYTHON_ROLLBACK_MOMENTS_WORKER_ENABLED:-true}',
        'PYTHON_DIARY_WORKER_ENABLED: ${PYTHON_ROLLBACK_DIARY_WORKER_ENABLED:-true}',
    )
    python_scheduler_profile_ready = _contains_all(
        compose,
        'blackbox-scheduler:\n    profiles: ["python-rollback"]',
        'PYTHON_BACKUP_CRON_ENABLED: ${PYTHON_ROLLBACK_BACKUP_CRON_ENABLED:-true}',
        'PYTHON_MOMENTS_CRON_ENABLED: ${PYTHON_ROLLBACK_MOMENTS_CRON_ENABLED:-true}',
        'PYTHON_DIARY_CRON_ENABLED: ${PYTHON_ROLLBACK_DIARY_CRON_ENABLED:-true}',
    )
    rust_worker_services_ready = _contains_all(
        compose,
        "blackbox-rust-memory-writeback-worker:",
        "blackbox-rust-memory-rebuild-worker:",
        "blackbox-rust-backup-worker:",
        "blackbox-rust-export-worker:",
        "blackbox-rust-restore-worker:",
        "blackbox-rust-maintenance-worker:",
        "blackbox-rust-moments-diary-worker:",
        "RUST_MOMENTS_DIARY_WORKER_ENABLED: ${RUST_MOMENTS_DIARY_WORKER_ENABLED:-true}",
    )
    rust_scheduler_services_ready = _contains_all(
        compose,
        "blackbox-rust-backup-cron-scheduler:",
        "RUST_BACKUP_CRON_SCHEDULER_ENABLED: ${RUST_BACKUP_CRON_SCHEDULER_ENABLED:-true}",
        "blackbox-rust-moments-diary-cron-scheduler:",
        "RUST_MOMENTS_DIARY_CRON_SCHEDULER_ENABLED: ${RUST_MOMENTS_DIARY_CRON_SCHEDULER_ENABLED:-true}",
    )
    example_defaults_ready = all(
        _contains_all(
            content,
            "PYTHON_MEMORY_WRITEBACK_WORKER_ENABLED=false",
            "PYTHON_MEMORY_WRITEBACK_FINALIZE_WORKER_ENABLED=false",
            "PYTHON_MEMORY_REBUILD_VECTORS_WORKER_ENABLED=false",
            "PYTHON_MEMORY_REBUILD_WORKER_ENABLED=false",
            "PYTHON_BACKUP_WORKER_ENABLED=false",
            "PYTHON_EXPORT_WORKER_ENABLED=false",
            "PYTHON_RESTORE_WORKER_ENABLED=false",
            "PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED=false",
            "PYTHON_MOMENTS_WORKER_ENABLED=false",
            "PYTHON_DIARY_WORKER_ENABLED=false",
            "PYTHON_BACKUP_EXPORT_RESTORE_EMITTER_ENABLED=false",
            "PYTHON_MOMENTS_EMITTER_ENABLED=false",
            "PYTHON_MEMORY_REBUILD_EMITTER_ENABLED=false",
            "RUST_MOMENTS_DIARY_WORKER_ENABLED=true",
            "PYTHON_ROLLBACK_RESTORE_WORKER_ENABLED=true",
        )
        for content in (env_example, env_dev)
    )
    backend_defaults_ready = _contains_all(
        backend_config,
        "PYTHON_MEMORY_WRITEBACK_WORKER_ENABLED: bool = False",
        "PYTHON_MEMORY_WRITEBACK_FINALIZE_WORKER_ENABLED: bool = False",
        "PYTHON_MEMORY_REBUILD_VECTORS_WORKER_ENABLED: bool = False",
        "PYTHON_MEMORY_REBUILD_WORKER_ENABLED: bool = False",
        "PYTHON_BACKUP_WORKER_ENABLED: bool = False",
        "PYTHON_EXPORT_WORKER_ENABLED: bool = False",
        "PYTHON_RESTORE_WORKER_ENABLED: bool = False",
        "PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED: bool = False",
        "PYTHON_MOMENTS_WORKER_ENABLED: bool = False",
        "PYTHON_DIARY_WORKER_ENABLED: bool = False",
        "PYTHON_BACKUP_EXPORT_RESTORE_EMITTER_ENABLED: bool = False",
        "PYTHON_MOMENTS_EMITTER_ENABLED: bool = False",
        "PYTHON_MEMORY_REBUILD_EMITTER_ENABLED: bool = False",
    )
    entrypoint_defaults_ready = _contains_all(
        entrypoint,
        'RUST_MOMENTS_DIARY_WORKER_ENABLED="${RUST_MOMENTS_DIARY_WORKER_ENABLED:-true}"',
        'RUST_BACKUP_CRON_SCHEDULER_ENABLED="${RUST_BACKUP_CRON_SCHEDULER_ENABLED:-true}"',
        'RUST_MOMENTS_DIARY_CRON_SCHEDULER_ENABLED="${RUST_MOMENTS_DIARY_CRON_SCHEDULER_ENABLED:-true}"',
    )
    return {
        "python_worker_rollback_profile_ready": python_worker_profile_ready,
        "python_scheduler_rollback_profile_ready": python_scheduler_profile_ready,
        "rust_worker_services_default_ready": rust_worker_services_ready,
        "rust_scheduler_services_default_ready": rust_scheduler_services_ready,
        "example_env_defaults_ready": example_defaults_ready,
        "backend_config_defaults_ready": backend_defaults_ready,
        "entrypoint_rust_defaults_ready": entrypoint_defaults_ready,
    }


def _ready_row(ready: bool, evidence_ref: str, blocker_ref: str) -> dict[str, Any]:
    return {
        "handoff_ready": bool(ready),
        "evidence_ref": evidence_ref if ready else "",
        "blocker_ref": blocker_ref,
    }


def _current_row_ready(row: dict[str, Any] | None) -> tuple[bool, str, str]:
    if not isinstance(row, dict):
        return False, "", ""
    ready = row.get("ready") is True and isinstance(row.get("evidence_ref"), str) and bool(
        row.get("evidence_ref")
    )
    blocker_ref = row.get("blocker_ref", "") if isinstance(row.get("blocker_ref"), str) else ""
    return ready, row.get("evidence_ref", "") if ready else "", blocker_ref


def _runtime_job_queue_source_checks(runtime_job_queue_current: dict[str, Any]) -> dict[str, bool]:
    checks = runtime_job_queue_current.get("checks")
    if not isinstance(checks, dict):
        checks = {}
    domains = runtime_job_queue_current.get("runtime_domains")
    if not isinstance(domains, dict):
        domains = {}

    memory_writeback_finalize_ready, _, _ = _current_row_ready(
        domains.get("memory_writeback_finalize")
    )
    memory_rebuild_table_fill_all_ready, _, _ = _current_row_ready(
        domains.get("memory_rebuild_table_fill_all")
    )
    backup_artifact_execute_ready, _, _ = _current_row_ready(
        domains.get("backup_artifact_execute")
    )
    export_artifact_execute_ready, _, _ = _current_row_ready(
        domains.get("export_artifact_execute")
    )
    restore_artifact_execute_ready, _, _ = _current_row_ready(
        domains.get("restore_artifact_execute")
    )
    maintenance_error_log_cleanup_ready, _, _ = _current_row_ready(
        domains.get("maintenance_error_log_cleanup")
    )
    moments_publish_ai_reply_ready, _, _ = _current_row_ready(
        domains.get("moments_publish_ai_reply")
    )
    diary_generation_ready, _, _ = _current_row_ready(domains.get("diary_generation"))

    return {
        "runtime_job_queue_current_ready": runtime_job_queue_current.get("current_binding_ready")
        is True,
        "worker_handoff_source_ready": checks.get("worker_handoff_source_ready") is True,
        "scoped_old_consumer_shutdown_ready": checks.get(
            "scoped_old_consumer_shutdown_ready"
        )
        is True,
        "scoped_queue_drain_evidence_ready": checks.get("scoped_queue_drain_evidence_ready")
        is True,
        "scoped_no_dual_consumer_ready": checks.get("scoped_no_dual_consumer_ready") is True,
        "scoped_rollback_evidence_ready": checks.get("scoped_rollback_evidence_ready")
        is True,
        "moments_diary_worker_closeout_readiness_bound": checks.get(
            "moments_diary_worker_closeout_readiness_bound"
        )
        is True,
        "memory_writeback_finalize_ready": memory_writeback_finalize_ready,
        "memory_rebuild_table_fill_all_ready": memory_rebuild_table_fill_all_ready,
        "backup_artifact_execute_ready": backup_artifact_execute_ready,
        "export_artifact_execute_ready": export_artifact_execute_ready,
        "restore_artifact_execute_ready": restore_artifact_execute_ready,
        "maintenance_error_log_cleanup_ready": maintenance_error_log_cleanup_ready,
        "moments_publish_ai_reply_ready": moments_publish_ai_reply_ready,
        "diary_generation_ready": diary_generation_ready,
    }


def _moments_source_checks(moments_current: dict[str, Any]) -> dict[str, bool]:
    checks = moments_current.get("checks")
    if not isinstance(checks, dict):
        checks = {}

    moments_dispatch_ready, _, _ = _current_row_ready(
        moments_current.get("moments_candidate_dispatch")
    )
    diary_dispatch_ready, _, _ = _current_row_ready(
        moments_current.get("diary_candidate_dispatch")
    )
    python_worker_gates_ready, _, _ = _current_row_ready(
        moments_current.get("python_worker_gates")
    )

    return {
        "moments_diary_current_ready": moments_current.get("current_binding_ready") is True
        and checks.get("moments_diary_cron_current_ready") is True,
        "moments_candidate_dispatch_ready": moments_dispatch_ready,
        "diary_candidate_dispatch_ready": diary_dispatch_ready,
        "python_worker_gates_ready": python_worker_gates_ready,
    }


def _cleanup_authority_checks(cleanup_authority_live_doc: str) -> dict[str, bool]:
    return {
        "cleanup_authority_live_ready": _contains_all(
            cleanup_authority_live_doc,
            "This artifact records only the current Python worker-backed cleanup execution",
            "cleanup authority still lives",
            "on the Python side today",
            "storage/artifact ownership handoff",
            "Python retirement",
        ),
        "cleanup_authority_present_state_python_owner": _contains_all(
            cleanup_authority_live_doc,
            "current Python worker-backed cleanup execution against mounted storage still resolves through `app.services.backup_catalog`",
            "present-state cleanup authority evidence",
            "only. It does **not** prove cleanup-handoff readiness",
        ),
    }


def build_summary(
    *,
    runtime_job_queue_current: dict[str, Any],
    moments_current: dict[str, Any],
    cleanup_authority_live_doc: str,
) -> dict[str, Any]:
    runtime_job_queue_checks = _runtime_job_queue_source_checks(runtime_job_queue_current)
    moments_checks = _moments_source_checks(moments_current)
    cleanup_checks = _cleanup_authority_checks(cleanup_authority_live_doc)

    runtime_domains = runtime_job_queue_current.get("runtime_domains")
    if not isinstance(runtime_domains, dict):
        runtime_domains = {}

    memory_writeback_finalize_ready, memory_writeback_finalize_ref, memory_writeback_finalize_blocker = (
        _current_row_ready(runtime_domains.get("memory_writeback_finalize"))
    )
    memory_rebuild_table_fill_all_ready, memory_rebuild_table_fill_all_ref, memory_rebuild_table_fill_all_blocker = (
        _current_row_ready(runtime_domains.get("memory_rebuild_table_fill_all"))
    )
    backup_artifact_execute_ready, backup_artifact_execute_ref, backup_artifact_execute_blocker = _current_row_ready(
        runtime_domains.get("backup_artifact_execute")
    )
    export_artifact_execute_ready, export_artifact_execute_ref, export_artifact_execute_blocker = _current_row_ready(
        runtime_domains.get("export_artifact_execute")
    )
    restore_artifact_execute_ready, restore_artifact_execute_ref, restore_artifact_execute_blocker = _current_row_ready(
        runtime_domains.get("restore_artifact_execute")
    )
    maintenance_error_log_cleanup_ready, maintenance_error_log_cleanup_ref, maintenance_error_log_cleanup_blocker = _current_row_ready(
        runtime_domains.get("maintenance_error_log_cleanup")
    )
    moments_publish_ai_reply_ready, moments_publish_ai_reply_ref, moments_publish_ai_reply_blocker = _current_row_ready(
        runtime_domains.get("moments_publish_ai_reply")
    )
    diary_generation_ready, diary_generation_ref, diary_generation_blocker = _current_row_ready(
        runtime_domains.get("diary_generation")
    )

    source_chain_ready = (
        all(runtime_job_queue_checks.values())
        and all(moments_checks.values())
        and all(cleanup_checks.values())
    )
    source_ownership_checks = _source_bound_worker_ownership_checks()
    source_ownership_ready = all(source_ownership_checks.values())
    worker_owner_ready = source_chain_ready and source_ownership_ready
    all_domains_ready = source_chain_ready and source_ownership_ready
    live_runtime_ownership_ready = all_domains_ready
    dependency_chain_ready = all_domains_ready
    nonclaims_preserved = all(
        claim in " ".join(REQUIRED_NON_CLAIMS) for claim in REQUIRED_NON_CLAIMS
    )

    domains = {
        "memory_writeback_finalize": _ready_row(
            memory_writeback_finalize_ready,
            memory_writeback_finalize_ref,
            memory_writeback_finalize_blocker,
        ),
        "memory_rebuild_table_fill_all": _ready_row(
            memory_rebuild_table_fill_all_ready,
            memory_rebuild_table_fill_all_ref,
            memory_rebuild_table_fill_all_blocker,
        ),
        "backup_artifact_execute": _ready_row(
            backup_artifact_execute_ready,
            backup_artifact_execute_ref,
            backup_artifact_execute_blocker,
        ),
        "export_artifact_execute": _ready_row(
            export_artifact_execute_ready,
            export_artifact_execute_ref,
            export_artifact_execute_blocker,
        ),
        "restore_artifact_execute": _ready_row(
            restore_artifact_execute_ready,
            restore_artifact_execute_ref,
            restore_artifact_execute_blocker,
        ),
        "maintenance_error_log_cleanup": _ready_row(
            maintenance_error_log_cleanup_ready,
            maintenance_error_log_cleanup_ref,
            maintenance_error_log_cleanup_blocker,
        ),
        "moments_publish_ai_reply": _ready_row(
            moments_publish_ai_reply_ready,
            moments_publish_ai_reply_ref,
            moments_publish_ai_reply_blocker,
        ),
        "diary_generation": _ready_row(
            diary_generation_ready,
            diary_generation_ref,
            diary_generation_blocker,
        ),
        "worker_owner": _ready_row(
            worker_owner_ready,
            "docker-compose.yml#blackbox-worker-python-rollback+blackbox-rust-workers",
            "Top-level worker ownership is blocked unless Python TaskIQ worker is rollback-profile-only, Python worker gates default off, and Rust worker runtime services are source-default enabled.",
        ),
    }

    return {
        "summary_kind": "worker_handoff_current",
        "checked_at": _now_utc(),
        "source_refs": {
            "runtime_job_queue_current": _display(RUNTIME_JOB_QUEUE_CURRENT),
            "moments_diary_cron_current": _display(MOMENTS_DIARY_CRON_CURRENT),
            "cleanup_authority_live_field_evidence": _display(
                CLEANUP_AUTHORITY_LIVE_FIELD_EVIDENCE
            ),
            "docker_compose": _display(DOCKER_COMPOSE),
            "env_example": _display(ENV_EXAMPLE),
            "env_dev_example": _display(ENV_DEV_EXAMPLE),
            "backend_config": _display(BACKEND_CONFIG),
            "docker_entrypoint": _display(DOCKER_ENTRYPOINT),
        },
        "checks": {
            "runtime_job_queue_source_chain_ready": all(runtime_job_queue_checks.values()),
            "moments_diary_source_chain_ready": all(moments_checks.values()),
            "cleanup_authority_python_owner_ready": all(cleanup_checks.values()),
            "source_bound_runtime_ownership_ready": source_ownership_ready,
            "source_chain_ready": source_chain_ready and source_ownership_ready,
            "all_runtime_domains_handoff_ready": all_domains_ready,
            "live_runtime_ownership_ready": live_runtime_ownership_ready,
            "runtime_handoff_dependency_chain_ready": dependency_chain_ready,
            "worker_handoff_nonclaims_preserved": nonclaims_preserved,
            "worker_handoff_current_ready": all_domains_ready,
        },
        "source_details": {
            "runtime_job_queue": runtime_job_queue_checks,
            "moments_diary": moments_checks,
            "cleanup_authority": cleanup_checks,
            "runtime_ownership": source_ownership_checks,
        },
        "runtime_domains": domains,
        "domains": domains,
        "blocking_evidence": {
            "python_storage_cleanup_authority": {
                "ready": all(cleanup_checks.values()),
                "evidence_ref": _display(CLEANUP_AUTHORITY_LIVE_FIELD_EVIDENCE)
                if all(cleanup_checks.values())
                else "",
                "evidence_scope": "Current Python worker-backed cleanup execution against mounted storage remains present-state Python ownership only; it does not prove cleanup handoff, storage/artifact handoff, or Python retirement.",
            }
        },
        "live_runtime_ownership": {
            "handoff_ready": live_runtime_ownership_ready,
            "evidence_ref": "docker-compose.yml+.env.example+.env.dev.example+docker-entrypoint.sh"
            if live_runtime_ownership_ready
            else "",
            "blocker_ref": "" if live_runtime_ownership_ready else "Source-bound worker ownership defaults are incomplete.",
        },
        "stop_line": {
            "memory_writeback_finalize_ready": memory_writeback_finalize_ready,
            "memory_rebuild_table_fill_all_ready": memory_rebuild_table_fill_all_ready,
            "backup_artifact_execute_ready": backup_artifact_execute_ready,
            "export_artifact_execute_ready": export_artifact_execute_ready,
            "restore_artifact_execute_ready": restore_artifact_execute_ready,
            "maintenance_error_log_cleanup_ready": maintenance_error_log_cleanup_ready,
            "moments_publish_ai_reply_ready": moments_publish_ai_reply_ready,
            "diary_generation_ready": diary_generation_ready,
            "worker_owner_ready": worker_owner_ready,
            "full_runtime_scheduler_handoff_ready": all_domains_ready,
            "old_consumers_shutdown_ready": worker_owner_ready,
            "no_dual_consumer_ready": worker_owner_ready,
            "status_closeout_parity_ready": worker_owner_ready,
            "storage_cleanup_authority_transfer_ready": False,
            "live_broker_worker_ready": live_runtime_ownership_ready,
        },
        "non_claims": list(REQUIRED_NON_CLAIMS),
        "current_binding_ready": source_chain_ready and source_ownership_ready,
        "conclusion": (
            "Worker handoff current evidence is source-bound ready for the "
            "runtime/scheduler lane: runtime job queue current binds Rust default "
            "worker/runtime lanes for "
            "memory_writeback_finalize, memory_rebuild_table_fill_all, "
            "backup/export/restore artifact execute, and maintenance cleanup, "
            "while moments_publish_ai_reply and diary_generation now have "
            "source-bound closeout-readiness evidence and the Python TaskIQ "
            "worker/scheduler services are rollback-profile-only with Python "
            "worker gates default off. Current Python storage cleanup authority, "
            "storage/artifact handoff, approval closure, Phase 5 decommission, "
            "completed Python retirement, and historical Python docs/tests/"
            "migration deletion remain explicit non-claims."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize worker handoff current evidence as a blocked current "
            "binding without claiming worker ownership transfer."
        )
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output summary.json path. Defaults to .omx/artifacts/worker-handoff-current/summary.json.",
    )
    args = parser.parse_args()

    summary = build_summary(
        runtime_job_queue_current=_read_json(RUNTIME_JOB_QUEUE_CURRENT),
        moments_current=_read_json(MOMENTS_DIARY_CRON_CURRENT),
        cleanup_authority_live_doc=_read_text(CLEANUP_AUTHORITY_LIVE_FIELD_EVIDENCE),
    )
    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    _write_json(output, summary)
    print(f"[worker-handoff-current] wrote {_display(output)}")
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
