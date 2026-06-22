#!/usr/bin/env python3
from __future__ import annotations

import argparse
import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = REPO_ROOT / ".omx/artifacts/backup-creation-cron-owner-current/summary.json"
BACKUP_CRON_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_backup_creation_cron_owner_truth.py"

REQUIRED_NON_CLAIMS = [
    "It does not prove backup runtime migration to Rust.",
    "It does not prove backup artifact ownership handoff.",
    "It does not prove scheduler owner transfer.",
    "It does not prove old-emitter shutdown.",
    "It does not prove full runtime/scheduler handoff.",
    "It does not prove storage/artifact handoff.",
    "It does not prove broad /api cutover.",
    "It does not prove Phase 5 decommission.",
    "It does not prove Python retirement.",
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


def _load_audit_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_backup_creation_cron_owner_truth", BACKUP_CRON_AUDIT
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"failed to load {BACKUP_CRON_AUDIT}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _build_truth_summary() -> dict[str, Any]:
    audit = _load_audit_module()
    return audit.build_summary(
        backup_service=audit._read(audit.BACKUP_SERVICE),
        backup_catalog=audit._read(audit.BACKUP_CATALOG),
        backend_config=audit._read(audit.BACKEND_CONFIG),
        taskiq_scheduler=audit._read(audit.TASKIQ_SCHEDULER),
        backup_cron_schedule=audit._read(audit.BACKUP_CRON_SCHEDULE),
        scheduler_domains=audit._read(audit.SCHEDULER_DOMAINS),
        scheduler_owner_flip_guard=audit._read(audit.SCHEDULER_OWNER_FLIP_GUARD),
        candidate_write_rs=audit._read(audit.CANDIDATE_WRITE_RS),
        main_rs=audit._read(audit.MAIN_RS),
        route_owner_manifest=audit._read(audit.ROUTE_OWNER_MANIFEST),
        phase5_blockers=audit._read(audit.PHASE5_BLOCKERS),
        phase3_execution_plan=audit._read(audit.PHASE3_EXECUTION_PLAN),
        backend_rust_readme=audit._read(audit.BACKEND_RUST_README),
        verification_evidence=audit._read(audit.VERIFICATION_EVIDENCE),
        backup_creation_cron_summary=None,
    )


def _ready_ref(ready: bool, evidence_ref: str, scope: str) -> dict[str, Any]:
    return {
        "ready": bool(ready),
        "evidence_ref": evidence_ref if ready else "",
        "evidence_scope": scope if ready else "",
    }


def _stop_line(summary: dict[str, Any]) -> dict[str, Any]:
    stop_line = summary.get("stop_line")
    return stop_line if isinstance(stop_line, dict) else {}


def _checks(summary: dict[str, Any], key: str) -> dict[str, Any]:
    checks = summary.get("checks")
    if not isinstance(checks, dict):
        return {}
    value = checks.get(key)
    return value if isinstance(value, dict) else {}


def _all_nonclaims_present(non_claims: list[str]) -> bool:
    joined = " ".join(non_claims)
    return all(item in joined for item in REQUIRED_NON_CLAIMS)


def build_summary(
    *,
    truth_summary: dict[str, Any],
    non_claims: list[str] | None = None,
) -> dict[str, Any]:
    stop_line = _stop_line(truth_summary)
    non_claims = list(non_claims or REQUIRED_NON_CLAIMS)

    backup_service_checks = _checks(truth_summary, "backup_service")
    scheduler_once_checks = _checks(truth_summary, "backup_cron_scheduler_once")

    owner_truth_ready = stop_line.get("backup_creation_cron_owner_truth_ready") is True
    backup_service_ready = stop_line.get("backup_service_ready") is True
    backend_config_ready = stop_line.get("backend_config_ready") is True
    taskiq_scheduler_ready = stop_line.get("taskiq_scheduler_ready") is True
    backup_cron_schedule_ready = stop_line.get("backup_cron_schedule_ready") is True
    scheduler_owner_flip_guard_ready = (
        stop_line.get("scheduler_owner_flip_guard_ready") is True
    )
    backup_cron_scheduler_once_ready = (
        stop_line.get("backup_cron_scheduler_once_ready") is True
    )
    backup_cron_scheduler_runtime_ready = (
        stop_line.get("backup_cron_scheduler_runtime_ready") is True
    )
    backup_cron_scheduler_runtime_deploy_ready = (
        stop_line.get("backup_cron_scheduler_runtime_deploy_unit_ready") is True
    )

    candidate_start_ready = (
        owner_truth_ready
        and backup_service_ready
        and backup_cron_scheduler_once_ready
        and backup_service_checks.get(
            "backup_cron_task_keeps_python_scheduler_wiring_but_delegates_producer_on_candidate_write"
        )
        is True
        and scheduler_once_checks.get(
            "scheduler_once_role_acquires_lease_before_candidate_dispatch"
        )
        is True
    )
    python_gate_ready = (
        owner_truth_ready
        and backup_service_ready
        and backend_config_ready
        and taskiq_scheduler_ready
    )
    lease_dispatch_ready = (
        owner_truth_ready
        and backup_cron_schedule_ready
        and scheduler_owner_flip_guard_ready
        and backup_cron_scheduler_once_ready
        and scheduler_once_checks.get("scheduler_once_role_keeps_schedule_key_traceability")
        is True
    )
    backup_cron_scheduler_runtime_unit_ready = (
        owner_truth_ready
        and backup_cron_scheduler_runtime_ready
        and backup_cron_scheduler_runtime_deploy_ready
    )
    dependency_ready = (
        owner_truth_ready
        and backup_cron_schedule_ready
        and scheduler_owner_flip_guard_ready
        and stop_line.get("route_owner_manifest_ready") is True
        and stop_line.get("phase5_blockers_ready") is True
        and stop_line.get("phase3_execution_plan_ready") is True
        and stop_line.get("backend_rust_readme_ready") is True
        and stop_line.get("verification_evidence_ready") is True
    )
    nonclaims_preserved = _all_nonclaims_present(non_claims)

    # G074 binds the backup cron candidate-start and scheduler-lease evidence
    # packet only. The live Python TaskIQ scheduler, backup artifact/storage
    # handoff, broader runtime/scheduler handoff, and Python retirement remain
    # blocked until later evidence changes those gates.
    runtime_scheduler_handoff_ready = False
    backup_runtime_migration_ready = False
    backup_artifact_ownership_handoff_ready = False
    scheduler_owner_transfer_ready = False
    old_emitter_shutdown_ready = False
    storage_artifact_handoff_ready = False
    broad_api_cutover_ready = False
    phase5_decommission_ready = False
    python_retirement_ready = False

    current_binding_ready = (
        candidate_start_ready
        and python_gate_ready
        and lease_dispatch_ready
        and backup_cron_scheduler_runtime_unit_ready
        and dependency_ready
        and nonclaims_preserved
        and not runtime_scheduler_handoff_ready
        and not backup_runtime_migration_ready
        and not backup_artifact_ownership_handoff_ready
        and not scheduler_owner_transfer_ready
        and not old_emitter_shutdown_ready
        and not storage_artifact_handoff_ready
        and not broad_api_cutover_ready
        and not phase5_decommission_ready
        and not python_retirement_ready
    )

    return {
        "summary_kind": "backup_creation_cron_owner_current",
        "checked_at": _now_utc(),
        "source_refs": {
            "backup_creation_cron_audit": _display(BACKUP_CRON_AUDIT),
            "backup_service": "backend/app/services/backup.py",
            "backend_config": "backend/app/config.py",
            "taskiq_scheduler": "backend/app/taskiq_scheduler.py",
            "backup_cron_schedule": "rust/crates/api-shell/src/backup_cron_schedule.rs",
            "scheduler_owner_flip_guard": "rust/crates/api-shell/src/scheduler_owner_flip_guard.rs",
            "candidate_write_rs": "rust/crates/api-shell/src/candidate_write.rs",
            "main_rs": "rust/crates/api-shell/src/main.rs",
            "dockerfile": "Dockerfile",
            "docker_compose": "docker-compose.yml",
            "docker_entrypoint": "docker-entrypoint.sh",
        },
        "checks": {
            "backup_creation_cron_owner_truth_ready": owner_truth_ready,
            "rust_candidate_backup_start_current_ready": candidate_start_ready,
            "python_backup_cron_gate_current_ready": python_gate_ready,
            "scheduler_lease_dispatch_plan_current_ready": lease_dispatch_ready,
            "backup_cron_scheduler_runtime_unit_ready": backup_cron_scheduler_runtime_unit_ready,
            "backup_creation_cron_dependency_chain_ready": dependency_ready,
            "backup_creation_cron_nonclaims_preserved": nonclaims_preserved,
            "backup_creation_cron_current_ready": current_binding_ready,
            "runtime_scheduler_handoff_still_blocked": not runtime_scheduler_handoff_ready,
            "backup_runtime_migration_still_blocked": not backup_runtime_migration_ready,
            "backup_artifact_ownership_handoff_still_blocked": not backup_artifact_ownership_handoff_ready,
            "scheduler_owner_transfer_still_blocked": not scheduler_owner_transfer_ready,
            "old_emitter_shutdown_still_blocked": not old_emitter_shutdown_ready,
            "storage_artifact_handoff_still_blocked": not storage_artifact_handoff_ready,
            "broad_api_cutover_still_blocked": not broad_api_cutover_ready,
            "phase5_decommission_still_blocked": not phase5_decommission_ready,
            "python_retirement_still_blocked": not python_retirement_ready,
        },
        "rust_candidate_backup_start": _ready_ref(
            candidate_start_ready,
            "backend/app/services/backup.py",
            "Python backup_cron_task delegates candidate starts to Rust candidate_write in candidate_write mode and validates Rust start response identity before reporting success.",
        ),
        "python_backup_cron_gate": _ready_ref(
            python_gate_ready,
            "backend/app/config.py",
            "PYTHON_BACKUP_CRON_ENABLED remains the explicit Python old-emitter stop-writing gate; it is not old-emitter shutdown proof.",
        ),
        "scheduler_lease_dispatch_plan": _ready_ref(
            lease_dispatch_ready,
            "rust/crates/api-shell/src/backup_cron_schedule.rs",
            "Rust backup-cron scheduler-once evidence materializes schedule-key traceability and only dispatches candidate starts after an acquired scheduler lease.",
        ),
        "backup_cron_scheduler_runtime_unit": _ready_ref(
            backup_cron_scheduler_runtime_unit_ready,
            "rust/crates/api-shell/src/candidate_write.rs",
            "Persistent Rust backup-cron scheduler runtime is wired as a gated runtime unit that repeatedly invokes the lease-gated scheduler-once path only when candidate_write and explicit gates are enabled.",
        ),
        "stop_line": {
            "backup_creation_cron_owner_truth_ready": owner_truth_ready,
            "backup_cron_schedule_ready": backup_cron_schedule_ready,
            "scheduler_owner_flip_guard_ready": scheduler_owner_flip_guard_ready,
            "backup_cron_scheduler_runtime_ready": backup_cron_scheduler_runtime_ready,
            "backup_cron_scheduler_runtime_deploy_unit_ready": backup_cron_scheduler_runtime_deploy_ready,
            "backup_creation_cron_current_ready": current_binding_ready,
            "runtime_scheduler_handoff_ready": runtime_scheduler_handoff_ready,
            "backup_runtime_migration_ready": backup_runtime_migration_ready,
            "backup_artifact_ownership_handoff_ready": backup_artifact_ownership_handoff_ready,
            "scheduler_owner_transfer_ready": scheduler_owner_transfer_ready,
            "old_emitter_shutdown_ready": old_emitter_shutdown_ready,
            "storage_artifact_handoff_ready": storage_artifact_handoff_ready,
            "broad_api_cutover_ready": broad_api_cutover_ready,
            "phase5_decommission_ready": phase5_decommission_ready,
            "python_retirement_ready": python_retirement_ready,
        },
        "backup_creation_cron_current_ready": current_binding_ready,
        "current_binding_ready": current_binding_ready,
        "non_claims": non_claims,
        "truth_summary_stop_line": stop_line,
        "conclusion": (
            "Backup creation / cron current evidence is materialized as a G074 "
            "source-bound packet: Rust candidate backup-start delegation, the "
            "Python backup-cron stop-writing gate, the scheduler lease "
            "dispatch plan, and the gated persistent Rust backup-cron scheduler "
            "runtime unit are bound for the backup cron candidate path. This "
            "does not transfer scheduler ownership, does not transfer backup "
            "artifact/storage ownership, does not prove old-emitter shutdown or "
            "scheduler owner transfer, does not complete runtime/scheduler "
            "handoff, and does not retire Python."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize current backup creation / cron candidate-path evidence "
            "without claiming scheduler ownership or Python retirement."
        )
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output summary.json path. Defaults to .omx/artifacts/backup-creation-cron-owner-current/summary.json.",
    )
    args = parser.parse_args()

    summary = build_summary(truth_summary=_build_truth_summary())
    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    _write_json(output, summary)
    print(f"[backup-creation-cron-owner-current] wrote {_display(output)}")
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
