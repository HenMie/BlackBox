#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
TASKIQ_SCHEDULER = REPO_ROOT / "backend/app/taskiq_scheduler.py"
BACKUP_SERVICE = REPO_ROOT / "backend/app/services/backup.py"
MOMENTS_SERVICE = REPO_ROOT / "backend/app/services/moments.py"
DIARY_SERVICE = REPO_ROOT / "backend/app/services/diary.py"
CANDIDATE_WRITE_RS = REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
BACKUP_CRON_SCHEDULE = REPO_ROOT / "rust/crates/api-shell/src/backup_cron_schedule.rs"
MOMENTS_DIARY_CRON_SCHEDULE = (
    REPO_ROOT / "rust/crates/api-shell/src/moments_diary_cron_schedule.rs"
)
SCHEDULER_DOMAINS_RS = REPO_ROOT / "rust/crates/api-shell/src/scheduler_domains.rs"
MAIN_RS = REPO_ROOT / "rust/crates/api-shell/src/main.rs"
JOB_SEMANTICS_ADR = REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md"
PHASE_D_PREP_DOC = REPO_ROOT / "docs/backend-rust/phase-d-cron-domains-prep-20260412.md"
PHASE_D_CRON_DOMAINS_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/phase-d-cron-domains-current/summary.json"
)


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
        / f"backend-rust-phase-d-cron-domains-prep-truth-{now_utc_compact()}"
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


def audit_sources(
    *,
    taskiq_scheduler: str,
    backup_service: str,
    moments_service: str,
    diary_service: str,
    candidate_write_rs: str,
    backup_cron_schedule: str,
    moments_diary_cron_schedule: str,
    scheduler_domains_rs: str,
    main_rs: str,
    job_semantics_adr: str,
) -> dict[str, bool]:
    normalized_scheduler = _normalize(taskiq_scheduler)
    normalized_backup = _normalize(backup_service)
    normalized_moments = _normalize(moments_service)
    normalized_diary = _normalize(diary_service)
    normalized_candidate = _normalize(candidate_write_rs)
    normalized_backup_cron_schedule = _normalize(backup_cron_schedule)
    normalized_moments_diary_cron_schedule = _normalize(moments_diary_cron_schedule)
    normalized_scheduler_domains = _normalize(scheduler_domains_rs)
    normalized_main = _normalize(main_rs)
    normalized_adr = _normalize(job_semantics_adr)

    return {
        "python_scheduler_still_global_owner": _has_all(
            normalized_scheduler,
            "scheduler = TaskiqScheduler(",
            "broker=broker",
            "sources=[LabelScheduleSource(broker)]",
        ),
        "moments_has_explicit_python_minute_lock": _has_all(
            normalized_moments,
            '@broker.task(schedule=[{"cron": "* * * * *"}]) async def moment_cron_task(',
            "should_publish, reason = _should_publish_now(rule, local_now, user.id, char.id)",
            "if not await _acquire_minute_publish_lock(user.id, char.id, local_now):",
            "locked = await redis_client.set(lock_key, \"1\", ex=120, nx=True)",
            "return await _publish_tick_moment(db, user, char)",
        ),
        "python_diary_cron_remains_time_gated_and_fallback_path_unleased": _has_all(
            normalized_diary,
            '@broker.task(schedule=[{"cron": "* * * * *"}]) async def diary_cron_task(',
            "tz = _safe_timezone(user.timezone)",
            "if not _is_fixed_time_hit(user_now, rule.time):",
            "result = await generate_diary_for_user_character(",
        ) and "redis_client.set(" not in normalized_diary,
        "python_backup_cron_remains_scheduler_owned_and_fallback_path_unleased": _has_all(
            normalized_backup,
            "@broker.task async def backup_cron_task(",
            "if not settings.PYTHON_BACKUP_CRON_ENABLED:",
            "candidate_write_active = rust_candidate_write_enabled()",
            "rust_job = await create_candidate_backup_start(",
            'stmt = select(User).where(User.status == "active")',
            "path = await create_backup(db, user.id, today)",
            "cleaned = cleanup_old_backups_if_enabled(user.id)",
        ) and "redis_client.set(" not in normalized_backup and "pg_advisory" not in normalized_backup,
        "rust_backup_scheduler_once_declares_candidate_write_lease_gated_prep": _has_all(
            normalized_candidate,
            "pub const BACKUP_CRON_SCHEDULER_ONCE_STOP_LINE: &str =",
            "pub async fn run_backup_cron_scheduler_once(",
            "fn backup_cron_scheduler_skip_reason(",
            "runtime_mode_not_candidate_write",
            "python_backup_cron_not_disabled",
            "PYTHON_BACKUP_CRON_ENABLED",
            '"backup-cron-scheduler-once"',
            "load_active_backup_cron_user_ids(",
            "RedisSchedulerLeaseStore::new(&config.redis_url)",
            "acquire_or_suppress_duplicate(",
            "build_backup_cron_lease_gated_dispatch_plan(",
            "scheduler_lease_not_acquired",
            "does not prove Python TaskIQ scheduler shutdown",
            "global scheduler ownership transfer",
        )
        and _has_all(
            normalized_backup_cron_schedule,
            "use crate::scheduler_domains::BACKUP_CRON_SCHEDULER_DOMAIN;",
            "BACKUP_CRON_SCHEDULER_DOMAIN",
            "pub fn backup_cron_schedule_key(target_date: &str) -> String",
            "pub fn build_backup_cron_lease_gated_dispatch_plan(",
            "SchedulerLeaseDecision::Acquired",
            "SchedulerLeaseDecision::DuplicateSuppressed",
            "only allows candidate dispatch after an acquired scheduler lease decision",
        )
        and _has_all(
            normalized_scheduler_domains,
            "pub const BACKUP_CRON_SCHEDULER_DOMAIN: &str = \"backup_cron\";",
            "pub const MOMENTS_CRON_SCHEDULER_DOMAIN: &str = \"moments_cron\";",
            "pub const DIARY_CRON_SCHEDULER_DOMAIN: &str = \"diary_cron\";",
            "SUPPORTED_SCHEDULER_OWNER_FLIP_DOMAINS",
        )
        and _has_all(
            normalized_main,
            'Some("backup-cron-scheduler-once")',
            "run_backup_cron_scheduler_once(&candidate_config)",
            "backup cron scheduler should run once",
        ),
        "rust_moments_diary_scheduler_preview_declares_candidate_write_lease_gated_prep": _has_all(
            normalized_candidate,
            "pub const MOMENTS_DIARY_CRON_SCHEDULER_PREVIEW_STOP_LINE: &str =",
            "pub async fn run_moments_diary_cron_scheduler_preview(",
            "fn moments_diary_cron_scheduler_skip_reason(",
            "runtime_mode_not_candidate_write",
            "python_moments_cron_not_disabled",
            "python_diary_cron_not_disabled",
            "PYTHON_MOMENTS_CRON_ENABLED",
            "PYTHON_DIARY_CRON_ENABLED",
            '"moments-diary-cron-scheduler-preview"',
            "load_moments_cron_candidates(",
            "load_diary_cron_candidates(",
            "RedisSchedulerLeaseStore::new(&config.redis_url)",
            "acquire_or_suppress_duplicate(",
            "build_moments_diary_cron_lease_gated_dispatch_plan(",
            "preview_starts",
            "scheduler_lease_not_acquired",
            "returns lease-gated dispatch previews without enqueueing workers",
            "transferring scheduler/runtime ownership",
        )
        and _has_all(
            normalized_moments_diary_cron_schedule,
            "use crate::scheduler_domains::{DIARY_CRON_SCHEDULER_DOMAIN, MOMENTS_CRON_SCHEDULER_DOMAIN};",
            "MOMENTS_CRON_SCHEDULER_DOMAIN",
            "DIARY_CRON_SCHEDULER_DOMAIN",
            "pub fn moments_cron_schedule_key(target_minute: &str) -> String",
            "pub fn diary_cron_schedule_key(target_minute: &str) -> String",
            "pub fn build_moments_diary_cron_lease_gated_dispatch_plan(",
            "SchedulerLeaseDecision::Acquired",
            "SchedulerLeaseDecision::DuplicateSuppressed",
            "only allows candidate dispatch after an acquired scheduler lease decision",
            "does not query active users or characters",
            "enqueue or execute publish/generation workers",
            "transfer auto-post or auto-generation ownership",
        )
        and _has_all(
            normalized_scheduler_domains,
            "pub const BACKUP_CRON_SCHEDULER_DOMAIN: &str = \"backup_cron\";",
            "pub const MOMENTS_CRON_SCHEDULER_DOMAIN: &str = \"moments_cron\";",
            "pub const DIARY_CRON_SCHEDULER_DOMAIN: &str = \"diary_cron\";",
            "SUPPORTED_SCHEDULER_OWNER_FLIP_DOMAINS",
        )
        and _has_all(
            normalized_main,
            'Some("moments-diary-cron-scheduler-preview")',
            "run_moments_diary_cron_scheduler_preview(&candidate_config)",
            "moments/diary cron scheduler preview should run once",
        ),
        "job_semantics_adr_keeps_uniqueness_bundle_gate_explicit": _has_all(
            normalized_adr,
            "Current cron domains are minute-scheduled and rely on runtime-local duplicate avoidance.",
            "`moment_cron_task()` every",
            "`_acquire_minute_publish_lock(...)` to suppress duplicate",
            "backup_cron_task()",
            "no explicit cross-instance lease in the excerpted code",
            "BLACKBOX_RUST_ROLE=backup-cron-scheduler-once",
            "PYTHON_BACKUP_CRON_ENABLED",
            "build_backup_cron_lease_gated_dispatch_plan(...)",
            "BLACKBOX_RUST_ROLE=moments-diary-cron-scheduler-preview",
            "PYTHON_MOMENTS_CRON_ENABLED",
            "PYTHON_DIARY_CRON_ENABLED",
            "build_moments_diary_cron_lease_gated_dispatch_plan(...)",
            "does not enqueue workers",
            "transfer scheduler/runtime ownership",
            "does not prove Python scheduler shutdown",
            "any Rust takeover of cron domains requires explicit uniqueness proof",
            "name the lease/lock owner, observation command, and rollback behavior.",
        ),
    }


def audit_prep_doc(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_prep_scope_and_nonclaims_explicit": _has_all(
            normalized,
            "Status: prep truth only (not an owner flip)",
            "This note freezes the current repo-backed Phase D runtime-prep truth for the cron domains only",
            "It is **not**:",
            "cron runtime ownership handoff",
            "scheduler ownership handoff",
            "Phase 5 decommission",
            "Python retirement",
        ),
        "captures_candidate_ordering_and_current_stop_line": _has_all(
            normalized,
            "moments cron uniqueness-proof bundle",
            "backup cron uniqueness-proof bundle",
            "diary cron uniqueness-proof bundle",
            "full scheduler handoff",
            "Python still owns the scheduler and all three cron runtime lanes",
            "`moment_cron_task` has an explicit Python Redis minute lock",
            "`backup-cron-scheduler-once` now has a candidate_write-only Rust scheduler lease prep lane",
            "`moments-diary-cron-scheduler-preview` now has candidate_write-only Rust scheduler lease prep lanes",
            "`diary_cron_task` still lacks production auto-generation ownership evidence",
        ),
        "captures_missing_primitives_and_next_slice": _has_all(
            normalized,
            "Domain-specific uniqueness proof",
            "Observation command + operator proof surface",
            "Rollback behavior for scheduled in-flight work",
            "Old Python scheduler/emitter shutdown proof",
            "Scheduler boundary decision",
            "The next truthful D3 step is a standalone proof artifact for **one cron domain's uniqueness bundle**",
        ),
    }


def _evidence_ref_ready(status: Any) -> bool:
    if not isinstance(status, dict):
        return False
    return (
        status.get("ready") is True
        and isinstance(status.get("evidence_ref"), str)
        and bool(status.get("evidence_ref"))
    )


def phase_d_cron_domains_current_gates(
    cron_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not cron_summary:
        return {
            "phase_d_cron_domains_current_ready": False,
            "moments_uniqueness_evidence_ready": False,
            "diary_uniqueness_evidence_ready": False,
            "backup_uniqueness_evidence_ready": False,
            "scheduler_boundary_evidence_ready": False,
            "cron_dependency_chain_ready": False,
            "cron_nonclaims_preserved": False,
        }

    moments_ready = _evidence_ref_ready(
        cron_summary.get("moments_uniqueness_evidence")
    )
    diary_ready = _evidence_ref_ready(
        cron_summary.get("diary_uniqueness_evidence")
    )
    backup_ready = _evidence_ref_ready(
        cron_summary.get("backup_uniqueness_evidence")
    )
    scheduler_ready = _evidence_ref_ready(
        cron_summary.get("scheduler_boundary_evidence")
    )

    stop_line = cron_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("phase_d_cron_domains_prep_truth_ready") is True
        and stop_line.get("runtime_scheduler_handoff_ready") is False
        and stop_line.get("python_scheduler_shutdown_ready") is False
        and stop_line.get("python_retirement_ready") is False
    )

    non_claims = " ".join(cron_summary.get("non_claims", []))
    nonclaims_preserved = (
        "not cron runtime ownership handoff" in non_claims
        and "not scheduler ownership handoff" in non_claims
        and "not Phase 5 decommission" in non_claims
        and "not Python retirement" in non_claims
    )
    current_ready = (
        moments_ready
        and diary_ready
        and backup_ready
        and scheduler_ready
        and dependency_ready
        and nonclaims_preserved
    )

    return {
        "phase_d_cron_domains_current_ready": current_ready,
        "moments_uniqueness_evidence_ready": moments_ready,
        "diary_uniqueness_evidence_ready": diary_ready,
        "backup_uniqueness_evidence_ready": backup_ready,
        "scheduler_boundary_evidence_ready": scheduler_ready,
        "cron_dependency_chain_ready": dependency_ready,
        "cron_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    taskiq_scheduler: str,
    backup_service: str,
    moments_service: str,
    diary_service: str,
    candidate_write_rs: str,
    backup_cron_schedule: str,
    moments_diary_cron_schedule: str,
    scheduler_domains_rs: str,
    main_rs: str,
    job_semantics_adr: str,
    phase_d_prep_doc: str,
    cron_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    source_checks = audit_sources(
        taskiq_scheduler=taskiq_scheduler,
        backup_service=backup_service,
        moments_service=moments_service,
        diary_service=diary_service,
        candidate_write_rs=candidate_write_rs,
        backup_cron_schedule=backup_cron_schedule,
        moments_diary_cron_schedule=moments_diary_cron_schedule,
        scheduler_domains_rs=scheduler_domains_rs,
        main_rs=main_rs,
        job_semantics_adr=job_semantics_adr,
    )
    doc_checks = audit_prep_doc(phase_d_prep_doc)
    cron_current = phase_d_cron_domains_current_gates(cron_summary)

    stop_line = {
        "sources_ready": all(source_checks.values()),
        "doc_ready": all(doc_checks.values()),
    }
    stop_line["phase_d_cron_domains_prep_truth_ready"] = all(stop_line.values())

    candidate_ordering = [
        "moments_cron_uniqueness_bundle",
        "backup_cron_uniqueness_bundle",
        "diary_cron_uniqueness_bundle",
        "full_scheduler_handoff_after_adr_review",
    ]
    landed_anchor = "python_taskiq_scheduler_plus_python_cron_lanes"

    if stop_line["phase_d_cron_domains_prep_truth_ready"]:
        conclusion = (
            "Phase D cron-domain prep truth is now explicit and executable: Python still owns scheduler and cron runtime, moments exposes a Python Redis minute lock, backup cron now has a candidate_write-only Rust scheduler-once lease prep lane below handoff, moments/diary now have candidate_write-only Rust scheduler preview lease prep lanes, and diary remains missing production auto-generation ownership evidence."
        )
    else:
        conclusion = (
            "Phase D cron-domain prep truth still drifts across repo-backed sources or the prep artifact."
        )

    return {
        "files": {
            "taskiq_scheduler": display_path(TASKIQ_SCHEDULER),
            "backup_service": display_path(BACKUP_SERVICE),
            "moments_service": display_path(MOMENTS_SERVICE),
            "diary_service": display_path(DIARY_SERVICE),
            "candidate_write_rs": display_path(CANDIDATE_WRITE_RS),
            "backup_cron_schedule": display_path(BACKUP_CRON_SCHEDULE),
            "moments_diary_cron_schedule": display_path(MOMENTS_DIARY_CRON_SCHEDULE),
            "scheduler_domains_rs": display_path(SCHEDULER_DOMAINS_RS),
            "main_rs": display_path(MAIN_RS),
            "job_semantics_adr": display_path(JOB_SEMANTICS_ADR),
            "phase_d_prep_doc": display_path(PHASE_D_PREP_DOC),
            "phase_d_cron_domains_current_summary": display_path(
                PHASE_D_CRON_DOMAINS_CURRENT_SUMMARY
            ),
        },
        "source_checks": source_checks,
        "doc_checks": doc_checks,
        "phase_d_cron_domains_current": cron_current,
        "stop_line": stop_line,
        "candidate_ordering": candidate_ordering,
        "landed_anchor": landed_anchor,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Audit whether Phase D cron domains runtime prep truth stays explicit and executable."
    )
    parser.add_argument(
        "--artifacts-dir",
        type=Path,
        default=None,
        help="Directory to write summary.json into (defaults under .omx/artifacts).",
    )
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        taskiq_scheduler=_read(TASKIQ_SCHEDULER),
        backup_service=_read(BACKUP_SERVICE),
        moments_service=_read(MOMENTS_SERVICE),
        diary_service=_read(DIARY_SERVICE),
        candidate_write_rs=_read(CANDIDATE_WRITE_RS),
        backup_cron_schedule=_read(BACKUP_CRON_SCHEDULE),
        moments_diary_cron_schedule=_read(MOMENTS_DIARY_CRON_SCHEDULE),
        scheduler_domains_rs=_read(SCHEDULER_DOMAINS_RS),
        main_rs=_read(MAIN_RS),
        job_semantics_adr=_read(JOB_SEMANTICS_ADR),
        phase_d_prep_doc=_read(PHASE_D_PREP_DOC),
        cron_summary=_read_json_if_exists(PHASE_D_CRON_DOMAINS_CURRENT_SUMMARY),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({"artifact_dir": str(artifact_dir), "summary_path": str(summary_path), "summary": summary}, indent=2))
    return 0 if summary["stop_line"]["phase_d_cron_domains_prep_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
