#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKUP_SERVICE = REPO_ROOT / "backend/app/services/backup.py"
BACKUP_CATALOG = REPO_ROOT / "backend/app/services/backup_catalog.py"
BACKEND_CONFIG = REPO_ROOT / "backend/app/config.py"
TASKIQ_SCHEDULER = REPO_ROOT / "backend/app/taskiq_scheduler.py"
BACKUP_CRON_SCHEDULE = REPO_ROOT / "rust/crates/api-shell/src/backup_cron_schedule.rs"
SCHEDULER_DOMAINS = REPO_ROOT / "rust/crates/api-shell/src/scheduler_domains.rs"
SCHEDULER_OWNER_FLIP_GUARD = (
    REPO_ROOT / "rust/crates/api-shell/src/scheduler_owner_flip_guard.rs"
)
CANDIDATE_WRITE_RS = REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
MAIN_RS = REPO_ROOT / "rust/crates/api-shell/src/main.rs"
DOCKERFILE = REPO_ROOT / "Dockerfile"
DOCKER_COMPOSE = REPO_ROOT / "docker-compose.yml"
DOCKER_ENTRYPOINT = REPO_ROOT / "docker-entrypoint-rust.sh"
MAKEFILE = REPO_ROOT / "Makefile"
ENV_EXAMPLE = REPO_ROOT / ".env.example"
ENV_DEV_EXAMPLE = REPO_ROOT / ".env.dev.example"
CI_WORKFLOW = REPO_ROOT / ".github/workflows/ci.yml"
RELEASE_WORKFLOW = REPO_ROOT / ".github/workflows/release.yml"
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
PHASE5_BLOCKERS = (
    REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
)
PHASE3_EXECUTION_PLAN = REPO_ROOT / "docs/backend-rust/phase3-prereq-execution-plan.md"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
BACKUP_CREATION_CRON_OWNER_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/backup-creation-cron-owner-current/summary.json"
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
        / f"backend-rust-backup-creation-cron-owner-truth-{now_utc_compact()}"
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


def _rust_const_value(content: str, const_name: str) -> str:
    marker = f"pub const {const_name}: &str ="
    start = content.find(marker)
    if start < 0:
        return ""
    end = content.find(";\n", start)
    if end < 0:
        end = content.find(";", start)
    if end < 0:
        return content[start:]
    return content[start : end + 1]


def _section(markdown: str, heading: str) -> str:
    lines = markdown.splitlines()
    start = lines.index(heading) + 1
    end = len(lines)
    for idx in range(start, len(lines)):
        if lines[idx].startswith("## "):
            end = idx
            break
    return "\n".join(lines[start:end])


def audit_backup_service(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "backup_user_task_keeps_python_artifact_creation_and_cleanup_chain": _has_all(
            normalized,
            "@broker.task async def backup_user_task(",
            "path = await create_backup(db, uid, target)",
            "cleaned = cleanup_old_backups_if_enabled(uid)",
            "\"old_backups_cleaned\": cleaned",
        ),
        "backup_cron_task_keeps_python_scheduler_wiring_but_delegates_producer_on_candidate_write": _has_all(
            normalized,
            "@broker.task async def backup_cron_task(",
            "settings = get_settings()",
            "if not settings.PYTHON_BACKUP_CRON_ENABLED:",
            "\"reason\": \"python_backup_cron_disabled\"",
            "stmt = select(User).where(User.status == \"active\")",
            "candidate_write_active = rust_candidate_write_enabled()",
            "def _validate_candidate_backup_cron_start_payload(",
            "not isinstance(payload, dict)",
            "set(payload.keys()) != {\"job_id\", \"status\", \"target_date\"}",
            "not all(isinstance(payload[key], str) for key in (\"job_id\", \"status\", \"target_date\"))",
            "if job_id.int == 0:",
            "payload[\"status\"] != \"pending\"",
            "payload[\"target_date\"] != target_date",
            "rust_job = await create_candidate_backup_start(",
            "validated_job = _validate_candidate_backup_cron_start_payload(",
            "**validated_job",
            "path = await create_backup(db, user.id, today)",
            "cleaned = cleanup_old_backups_if_enabled(user.id)",
            "\"old_backups_cleaned\": cleaned",
        ),
    }


def audit_backup_catalog(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "backup_catalog_keeps_python_artifact_creation_and_cleanup_helpers": _has_all(
            normalized,
            "async def create_backup(",
            "backup_path = _backup_dir(user_id) / f\"{target_date.isoformat()}.tar.gz\"",
            "await _write_archive(backup_path, user_data, _uploads_dir(user_id))",
            "def cleanup_old_backups(",
            "files = sorted(backup_dir.glob(\"*.tar.gz\"))",
        ),
    }


def audit_backend_config(content: str) -> dict[str, bool]:
    return {
        "backend_config_exposes_default_off_python_backup_cron_gate": _has_all(
            content,
            "PYTHON_BACKUP_CRON_ENABLED: bool = False",
        ),
    }


def audit_taskiq_scheduler(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "taskiq_scheduler_stays_python_broker_wired": _has_all(
            normalized,
            "scheduler = TaskiqScheduler(",
            "broker=broker",
            "sources=[LabelScheduleSource(broker)]",
        ),
    }


def audit_scheduler_domains(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "scheduler_domains_centralizes_supported_cron_constants": _has_all(
            normalized,
            'pub const BACKUP_CRON_SCHEDULER_DOMAIN: &str = "backup_cron";',
            'pub const MOMENTS_CRON_SCHEDULER_DOMAIN: &str = "moments_cron";',
            'pub const DIARY_CRON_SCHEDULER_DOMAIN: &str = "diary_cron";',
            "pub const SUPPORTED_SCHEDULER_OWNER_FLIP_DOMAINS: [&str; 3] = [",
            "BACKUP_CRON_SCHEDULER_DOMAIN,",
            "MOMENTS_CRON_SCHEDULER_DOMAIN,",
            "DIARY_CRON_SCHEDULER_DOMAIN,",
        )
    }


def audit_backup_cron_schedule(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "backup_cron_schedule_declares_prep_plan_symbols": _has_all(
            normalized,
            "use crate::scheduler_domains::BACKUP_CRON_SCHEDULER_DOMAIN;",
            "pub const BACKUP_CRON_SCHEDULE_STOP_LINE: &str =",
            "pub struct BackupCronSchedulePlan",
            "pub struct BackupCronUserStartPlan",
            "pub struct BackupCronLeaseGatedDispatchPlan",
            "pub enum BackupCronSchedulePlanError",
            "pub fn build_backup_cron_schedule_plan(",
            "pub fn build_backup_cron_lease_gated_dispatch_plan(",
            "pub fn backup_cron_schedule_key(target_date: &str) -> String",
            "fn validate_acquired_lease_matches_schedule_plan(",
            "fn build_backup_cron_user_start_plan(",
        ),
        "backup_cron_schedule_materializes_candidate_start_and_scheduler_lease_inputs": _has_all(
            normalized,
            "use crate::candidate_write::CandidateBackupStartRequest;",
            "SchedulerLease",
            "SchedulerLeaseBuildError",
            "SchedulerLeaseDecision",
            "SchedulerLeaseRequest",
            "lease_request: SchedulerLeaseRequest",
            "lease_decision: SchedulerLeaseDecision",
            "dispatch_allowed: bool",
            "starts: Vec<BackupCronUserStartPlan>",
            "build_scheduler_lease_request(",
            "validate_acquired_lease_matches_schedule_plan(",
            "SchedulerLeaseDecision::Acquired",
            "SchedulerLeaseDecision::DuplicateSuppressed",
            "SchedulerLeaseDecision::ExpiredCanRetry",
            "SchedulerLeaseDecision::ObservationMismatch",
            "CandidateBackupStartRequest { user_id, target_date: target_date.to_string(), }",
            "idempotency_key: format!(\"backup_cron:{target_date}:{user_id}\")",
        ),
        "backup_cron_schedule_stop_line_keeps_nonclaims_explicit": _has_all(
            normalized,
            "Phase 2 prep only",
            "Rust-side candidate backup-start requests plus scheduler lease input",
            "only allows candidate dispatch after an acquired scheduler lease decision",
            "does not query active users",
            "write AsyncJob rows",
            "enqueue backup workers",
            "replace Python TaskIQ scheduler",
            "prove live duplicate suppression",
            "transfer backup artifact ownership",
            "retire Python",
        ),
    }


def audit_scheduler_owner_flip_guard(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "scheduler_owner_flip_guard_declares_backup_cron_gate": _has_all(
            normalized,
            "pub const SCHEDULER_OWNER_FLIP_GUARD_STOP_LINE: &str =",
            "use crate::scheduler_domains::SUPPORTED_SCHEDULER_OWNER_FLIP_DOMAINS;",
            "pub struct SchedulerOwnerFlipGuardInput",
            "pub struct SchedulerOwnerFlipGuardDecision",
            "pub fn evaluate_scheduler_owner_flip_guard(",
            "SUPPORTED_SCHEDULER_OWNER_FLIP_DOMAINS.contains(&domain)",
            "job_semantics_adr_approved: bool",
            "rust_scheduler_runtime_ready: bool",
            "live_scheduler_uniqueness_proven: bool",
            "python_old_emitter_shutdown_proven: bool",
            "no_dual_scheduler_observed: bool",
            "rollback_behavior_recorded: bool",
            "in_flight_duplicate_policy_recorded: bool",
            "rollback_target_verified: bool",
            "rust_scheduler_owner_flip_allowed: bool",
        ),
        "scheduler_owner_flip_guard_stop_line_keeps_nonclaims_explicit": _has_all(
            normalized,
            "Phase 2 prep only",
            "job-semantics approval",
            "live scheduler uniqueness",
            "old-emitter shutdown",
            "no-dual-scheduler",
            "rollback behavior",
            "backup/moments/diary Rust scheduler takeover",
            "does not acquire production cron locks",
            "dispatch scheduled jobs",
            "replace Python TaskIQ scheduler",
            "prove live duplicate suppression",
            "disable Python emitters",
            "transfer artifact or auto-generation ownership",
            "retire Python",
        ),
        "scheduler_owner_flip_guard_requires_serial_flip_evidence": _has_all(
            normalized,
            "job semantics ADR approval is missing",
            "Rust scheduler runtime readiness is not proven",
            "live scheduler uniqueness proof is missing",
            "Python old-emitter shutdown proof is missing",
            "no-dual-scheduler evidence is missing",
            "scheduler rollback behavior is not recorded",
            "in-flight duplicate rollback policy is not recorded",
            "Python rollback target verification is missing",
            "one scheduler owner per schedule key",
            "verify Python rollback target",
        ),
    }


def audit_backup_cron_scheduler_once_source(
    candidate_write_rs: str, main_rs: str
) -> dict[str, bool]:
    candidate = _normalize(candidate_write_rs)
    once_stop_line = _normalize(
        _rust_const_value(candidate_write_rs, "BACKUP_CRON_SCHEDULER_ONCE_STOP_LINE")
    )
    once_start = candidate.find("async fn load_active_backup_cron_user_ids(")
    once_end = candidate.find("fn moments_diary_cron_scheduler_skip_reason(")
    scheduler_once_body = (
        candidate[once_start:once_end]
        if once_start >= 0 and once_end > once_start
        else ""
    )
    main = _normalize(main_rs)
    return {
        "scheduler_once_role_declares_candidate_write_and_python_cron_guards": _has_all(
            candidate,
            "pub const BACKUP_CRON_SCHEDULER_ONCE_STOP_LINE: &str =",
            "pub struct BackupCronSchedulerOnceSummary",
            "pub schedule_key: String",
            "pub async fn run_backup_cron_scheduler_once(",
            "fn backup_cron_scheduler_skip_reason(",
            "runtime_mode_not_candidate_write",
            "python_backup_cron_not_disabled",
            "PYTHON_BACKUP_CRON_ENABLED",
            '"backup-cron-scheduler-once"',
        ),
        "scheduler_once_role_keeps_schedule_key_traceability": _has_all(
            candidate,
            "let schedule_key = backup_cron_schedule_key(&target_date);",
            "schedule_key,",
            "backup_cron_schedule_key(&target_date)",
        ),
        "scheduler_once_role_acquires_lease_before_candidate_dispatch": _has_all(
            scheduler_once_body,
            "load_active_backup_cron_user_ids(",
            "let lease_store = RedisSchedulerLeaseStore::new(&config.redis_url)",
            "acquire_or_suppress_duplicate(",
            "build_backup_cron_lease_gated_dispatch_plan(",
            "scheduler_lease_not_acquired",
            "dispatch_backup_cron_candidate_starts(",
            "service.start_backup_runtime(&start.request).await",
        ),
        "scheduler_once_stop_line_keeps_nonclaims_explicit": _has_all(
            once_stop_line,
            "Phase 2 candidate scheduler lane only",
            "runs only in candidate_write mode",
            "PYTHON_BACKUP_CRON_ENABLED is explicitly disabled",
            "acquires a Rust scheduler lease before dispatching candidate backup starts",
            "does not prove Python TaskIQ scheduler shutdown",
            "global scheduler ownership transfer",
            "backup storage/artifact ownership handoff",
            "broad /api cutover",
            "Python retirement",
        ),
        "main_exposes_scheduler_once_role_without_general_scheduler_worker": _has_all(
            main,
            'Some("backup-cron-scheduler-once")',
            "run_backup_cron_scheduler_once(&candidate_config)",
            "backup cron scheduler should run once",
        )
        and "scheduler-worker" not in main,
    }


def audit_backup_cron_scheduler_runtime_source(
    candidate_write_rs: str, main_rs: str
) -> dict[str, bool]:
    candidate = _normalize(candidate_write_rs)
    runtime_stop_line = _normalize(
        _rust_const_value(candidate_write_rs, "BACKUP_CRON_SCHEDULER_RUNTIME_STOP_LINE")
    )
    main = _normalize(main_rs)
    return {
        "scheduler_runtime_declares_explicit_gates_and_controls": _has_all(
            candidate,
            "pub const BACKUP_CRON_SCHEDULER_RUNTIME_STOP_LINE: &str =",
            "pub struct BackupCronSchedulerRuntimePlan",
            "pub struct BackupCronSchedulerRuntimeSummary",
            "fn backup_cron_scheduler_runtime_skip_reason(",
            "build_backup_cron_scheduler_runtime_plan_from_env",
            "RUST_BACKUP_CRON_SCHEDULER_ENABLED",
            "RUST_BACKUP_CRON_SCHEDULER_INTERVAL_MS",
            "RUST_BACKUP_CRON_SCHEDULER_MAX_ITERATIONS",
            "rust_backup_cron_scheduler_not_enabled",
            "pub async fn run_backup_cron_scheduler(",
            "run_backup_cron_scheduler_once(config).await",
        ),
        "scheduler_runtime_stop_line_keeps_nonclaims_explicit": _has_all(
            runtime_stop_line,
            "Phase 2 candidate scheduler runtime unit only",
            "runs only in candidate_write mode",
            "PYTHON_BACKUP_CRON_ENABLED=false",
            "RUST_BACKUP_CRON_SCHEDULER_ENABLED=true",
            "explicit interval and max-iteration controls",
            "does not prove Python TaskIQ scheduler shutdown",
            "global scheduler ownership transfer",
            "no-dual-scheduler production state",
            "backup storage/artifact ownership handoff",
            "old-emitter shutdown beyond the scoped Python backup cron gate",
            "broad /api cutover",
            "Phase 5 decommission",
            "Python retirement",
        ),
        "main_exposes_scheduler_runtime_role_without_general_scheduler_worker": _has_all(
            main,
            'Some("backup-cron-scheduler")',
            "run_backup_cron_scheduler(&candidate_config)",
            "backup cron scheduler runtime should run",
        )
        and "scheduler-worker" not in main,
    }


def audit_backup_cron_scheduler_runtime_deploy_units(
    *,
    dockerfile: str | None = None,
    docker_compose: str | None = None,
    docker_entrypoint: str | None = None,
    makefile: str | None = None,
    env_example: str | None = None,
    env_dev_example: str | None = None,
    ci_workflow: str | None = None,
    release_workflow: str | None = None,
) -> dict[str, bool]:
    return {
        "deploy_files_expose_persistent_backup_cron_scheduler_runtime_unit": _has_all(
            dockerfile,
            "FROM rust-runtime-base AS rust-backup-cron-scheduler-runtime",
            'LABEL io.blackbox.runtime-unit="rust-backup-cron-scheduler"',
            "ENV BLACKBOX_RUNTIME_ROLE=rust-backup-cron-scheduler",
        )
        and _has_all(
            docker_compose,
            "\n  blackbox-rust-backup-cron-scheduler:\n",
            "${BLACKBOX_RUST_BACKUP_CRON_SCHEDULER_BUILD_TARGET:-rust-backup-cron-scheduler-runtime}",
            "${BLACKBOX_RUST_BACKUP_CRON_SCHEDULER_IMAGE:-chouann/blackbox-rust-backup-cron-scheduler:${BLACKBOX_VERSION:-latest}}",
            "BLACKBOX_RUNTIME_ROLE: rust-backup-cron-scheduler",
            'PYTHON_BACKUP_CRON_ENABLED: "false"',
            "RUST_BACKUP_CRON_SCHEDULER_ENABLED: ${RUST_BACKUP_CRON_SCHEDULER_ENABLED:-true}",
            "RUST_BACKUP_CRON_SCHEDULER_INTERVAL_MS: ${RUST_BACKUP_CRON_SCHEDULER_INTERVAL_MS:-60000}",
            "RUST_BACKUP_CRON_SCHEDULER_MAX_ITERATIONS: ${RUST_BACKUP_CRON_SCHEDULER_MAX_ITERATIONS:-}",
            "RUST_RUNTIME_MODE: ${RUST_RUNTIME_MODE:-candidate_write}",
        )
        and _has_all(
            docker_entrypoint,
            "run_rust_role()",
            'export BLACKBOX_RUST_ROLE="$rust_role"',
            "rust-backup-cron-scheduler)",
            'run_rust_role "backup-cron-scheduler"',
        ),
        "dev_and_env_files_expose_persistent_backup_cron_scheduler_controls": _has_all(
            makefile,
            "dev-rust-backup-cron-scheduler:",
            'BLACKBOX_RUST_ROLE="backup-cron-scheduler"',
            'PYTHON_BACKUP_CRON_ENABLED="false"',
            'RUST_BACKUP_CRON_SCHEDULER_ENABLED="$${RUST_BACKUP_CRON_SCHEDULER_ENABLED:-true}"',
            'RUST_BACKUP_CRON_SCHEDULER_INTERVAL_MS="$${RUST_BACKUP_CRON_SCHEDULER_INTERVAL_MS:-60000}"',
            'RUST_BACKUP_CRON_SCHEDULER_MAX_ITERATIONS="$${RUST_BACKUP_CRON_SCHEDULER_MAX_ITERATIONS:-1}"',
        )
        and _has_all(
            env_example,
            "BLACKBOX_RUST_BACKUP_CRON_SCHEDULER_BUILD_TARGET=rust-backup-cron-scheduler-runtime",
            "BLACKBOX_RUST_BACKUP_CRON_SCHEDULER_IMAGE=chouann/blackbox-rust-backup-cron-scheduler:latest",
            "RUST_BACKUP_CRON_SCHEDULER_ENABLED=true",
            "RUST_BACKUP_CRON_SCHEDULER_INTERVAL_MS=60000",
            "RUST_BACKUP_CRON_SCHEDULER_MAX_ITERATIONS=",
        )
        and _has_all(
            env_dev_example,
            "BLACKBOX_RUST_BACKUP_CRON_SCHEDULER_BUILD_TARGET=rust-backup-cron-scheduler-runtime",
            "BLACKBOX_RUST_BACKUP_CRON_SCHEDULER_IMAGE=chouann/blackbox-rust-backup-cron-scheduler:latest",
            "RUST_BACKUP_CRON_SCHEDULER_ENABLED=true",
            "RUST_BACKUP_CRON_SCHEDULER_INTERVAL_MS=60000",
            "RUST_BACKUP_CRON_SCHEDULER_MAX_ITERATIONS=",
        ),
        "ci_and_release_publish_persistent_backup_cron_scheduler_runtime_unit": _has_all(
            ci_workflow,
            "- rust-backup-cron-scheduler-runtime",
        )
        and _has_all(
            release_workflow,
            "runtime_target: rust-backup-cron-scheduler-runtime",
            "image_suffix: rust-backup-cron-scheduler",
        ),
    }


def audit_route_owner_manifest(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "route_owner_manifest_keeps_split_backup_producer_boundary_explicit": _has_all(
            normalized,
            "| `/api/v1/data` backup trigger (`POST /backup`) | Rust-owned route-family (exact backup trigger exception -> Rust; no mounted Python backup public ingress rollback target) | production | Rust AsyncJob/backup closeout for the narrow runtime lane; Python route is compatibility/reference only and not mounted | Rust for manual and cron backup producer entrypoints when enabled | Python scheduler remains authoritative; Rust has no full scheduler handoff | Python | No mounted Python POST /api/v1/data/backup rollback target; restore reviewed Python route mount or approved backup ingress service before rollback; backup_user_task and backup_cron_task remain residual runtime services |",
            "Status: Rust-owned exact backup trigger public ingress; retention/cleanup/storage owner chain remains pending below the ingress boundary.",
            "Stop-line: Backup trigger public ingress is not mounted in Python FastAPI; this is not backup storage/artifact ownership, cleanup ownership, scheduler transfer, broad /api cutover, or Python retirement.",
            "Nonclaim: Do not widen Rust-owned exact backup trigger ingress into backup storage/artifact ownership, cleanup ownership, scheduler transfer, broad `/api` cutover, or Python retirement.",
            "| backup artifact internal runtime primitive | hybrid exact-match gateway route for public `POST /api/v1/data/backup`; Rust now owns manual + cron backup producer entrypoints while Python still owns broader `/api/v1/data` write traffic | Rust in `candidate_write` mode for backup start + worker execution primitive | Rust for backup job emission | rust | Python | gateway exact-match `POST /api/v1/data/backup` can now land on Rust, cron now delegates to Rust backup start in `candidate_write`, and repo-local Rust archive/list parity exists through `write_storage_archive(...)`; live shipped-worker archive/storage/cleanup owner chain and rollback target remain Python-owned until a later handoff. |",
            "| full cron runtime | blocked on job semantics ADR and scheduler uniqueness proof |",
            "| backup/export/restore | storage/artifact ownership remains Python until storage ADR approval |",
        ),
    }


def audit_phase5_blockers(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "phase5_blockers_keep_backup_producer_transfer_below_storage_handoff": _has_all(
            normalized,
            "runtime/scheduler handoff is now a completed",
            "source-bound readiness dependency for the runtime/scheduler lane only",
            "`backend/app/services/backup.py` still exposes Python-owned `@broker.task`",
            "Python `backup_cron_task` now delegates to `create_candidate_backup_start(...)` in `candidate_write` mode rather than calling `create_backup(...)` plus",
            "`cleanup_old_backups_if_enabled(...)` directly, so the repo now proves **manual + cron backup producer transfer**",
            "Backup-writer work therefore remains producer-transfer plus",
            "repo-local archive/list parity truth, not storage/artifact handoff and not",
            "Phase 5 proof.",
            "Storage / artifact ownership still remains Python",
            "`backend/app/services/backup_catalog.py` still defines the live backup,",
        ),
    }


def audit_phase3_execution_plan(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "phase3_execution_plan_keeps_historical_closeout_and_later_split_boundary_explicit": _has_all(
            normalized,
            "**backup creation / cron owner-boundary re-evaluation** is now treated as closed",
            "backup creation and cron boundaries remain explicitly Python-owned",
            "`backup_user_task` / `backup_cron_task` still own the live runtime path into backup artifact creation and cleanup",
            "TaskIQ scheduler wiring remains attached to the Python broker instead of any Rust runtime lane",
            "no backup runtime migration to Rust",
            "no backup artifact owner handoff",
            "no scheduler owner transfer",
            "Later Phase E follow-up (current repo truth):",
            "public `POST /api/v1/data/backup` exact-match trigger can now land on Rust",
            "`backup_cron_task` now delegates to `create_candidate_backup_start(...)` in `candidate_write` mode",
            "backup artifact creation/cleanup/storage owner chain and scheduler wiring remain Python-owned / Python-gated",
            "still no backup artifact owner handoff, no scheduler owner transfer, and no Phase 5 proof",
        ),
    }


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    return {
        "readme_indexes_backup_creation_cron_truth_audit": _has_all(
            execution_addendum,
            "28a. `audit_backend_rust_backup_creation_cron_owner_truth.py` now audits",
            "`backend/app/services/backup.py`",
            "`backend/app/services/backup_catalog.py`",
            "`backend/app/config.py`",
            "`backend/app/taskiq_scheduler.py`",
            "`rust/crates/api-shell/src/backup_cron_schedule.rs`",
            "`rust/crates/api-shell/src/scheduler_owner_flip_guard.rs`",
            "`route-owner-manifest-v0.md`",
            "`phase5-decommission-blockers-20260329.md`",
            "`phase3-prereq-execution-plan.md`",
            "so backup creation / cron stays grounded as a split producer/runtime boundary: exact-match public backup trigger plus candidate_write cron producer delegation can land on Rust, with the cron branch now validating the Rust start response identity before reporting success, the default-on `PYTHON_BACKUP_CRON_ENABLED` gate providing an explicit future old-emitter stop-writing control surface, and the Rust backup cron schedule plan is Phase 2 prep only rather than scheduler integration, artifact handoff, or Python retirement; the lease-gated dispatch helper only allows candidate dispatch after an acquired scheduler lease decision, and backup artifact creation/cleanup/storage owner chain and scheduler wiring remain Python-owned / Python-gated rather than drifting into backup artifact handoff, scheduler ownership transfer, old-emitter shutdown proof, or Phase 5 decommission claims.",
            "The scheduler owner-flip guard adds an explicit Phase 2 decision gate for backup/moments/diary cron domains that requires job-semantics approval, live scheduler uniqueness proof, old-emitter shutdown proof, no-dual-scheduler evidence, rollback behavior, in-flight duplicate policy, and Python rollback target verification before any serial scheduler owner flip; it is not production scheduler integration or scheduler handoff proof.",
            "This repo-facing audit now also requires the persistent gated Rust backup-cron scheduler runtime unit, but it remains runtime-unit readiness below scheduler owner transfer, not old-emitter shutdown or no-dual-scheduler production proof.",
        ),
        "readme_keeps_backup_creation_cron_nonclaims_explicit": _has_all(
            normalized,
            "The backup creation / cron owner-boundary truth audit is **not** backup runtime migration to Rust",
            "**not** backup artifact ownership handoff",
            "**not** scheduler owner transfer",
            "**not** Phase 5 decommission",
            "**not** Python retirement",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(content, "## Backup creation / cron owner-boundary truth audit")
    normalized = _normalize(section)
    return {
        "verification_indexes_backup_creation_cron_truth_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_backup_creation_cron_owner_truth.py --artifacts-dir .omx/artifacts/backup-creation-cron-owner-truth-audit",
            "backend/app/services/backup.py",
            "backend/app/services/backup_catalog.py",
            "backend/app/config.py",
            "backend/app/taskiq_scheduler.py",
            "route-owner-manifest-v0.md",
            "phase5-decommission-blockers-20260329.md",
            "phase3-prereq-execution-plan.md",
            "exact-match public backup trigger plus candidate_write cron producer delegation can now land on Rust",
            "cron producer branch validates the Rust start response identity before reporting a success result",
            "default-on `PYTHON_BACKUP_CRON_ENABLED` gate provides a future old-emitter stop-writing control surface",
            "only allows candidate dispatch after an acquired scheduler lease decision",
            "scheduler owner-flip guard requires job-semantics approval, live scheduler uniqueness proof, old-emitter shutdown proof, no-dual-scheduler evidence, rollback behavior, in-flight duplicate policy, and Python rollback target verification before any serial scheduler owner flip",
            "Backup artifact creation/cleanup/storage owner chain and scheduler wiring remain Python-owned / Python-gated",
            "persistent gated Rust backup-cron scheduler runtime unit",
            "runtime-unit readiness below scheduler owner transfer",
        ),
        "verification_keeps_backup_creation_cron_stop_line": _has_all(
            section,
            "does **not** prove backup runtime migration to Rust",
            "does **not** prove backup artifact ownership handoff",
            "does **not** prove scheduler owner transfer",
            "does **not** prove old-emitter shutdown",
            "does **not** prove Phase 5 decommission",
            "does **not** prove Python retirement",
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


def backup_creation_cron_current_summary_gates(
    backup_creation_cron_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not backup_creation_cron_summary:
        return {
            "backup_creation_cron_current_ready": False,
            "rust_candidate_backup_start_current_ready": False,
            "python_backup_cron_gate_current_ready": False,
            "scheduler_lease_dispatch_plan_current_ready": False,
            "backup_cron_scheduler_runtime_unit_current_ready": False,
            "backup_creation_cron_dependency_chain_ready": False,
            "backup_creation_cron_nonclaims_preserved": False,
        }

    candidate_start_ready = _evidence_ref_ready(
        backup_creation_cron_summary.get("rust_candidate_backup_start")
    )
    python_gate_ready = _evidence_ref_ready(
        backup_creation_cron_summary.get("python_backup_cron_gate")
    )
    lease_dispatch_ready = _evidence_ref_ready(
        backup_creation_cron_summary.get("scheduler_lease_dispatch_plan")
    )
    runtime_unit_ready = _evidence_ref_ready(
        backup_creation_cron_summary.get("backup_cron_scheduler_runtime_unit")
    )

    stop_line = backup_creation_cron_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("backup_creation_cron_owner_truth_ready") is True
        and stop_line.get("backup_cron_schedule_ready") is True
        and stop_line.get("scheduler_owner_flip_guard_ready") is True
        and stop_line.get("backup_cron_scheduler_runtime_ready") is True
        and stop_line.get("backup_cron_scheduler_runtime_deploy_unit_ready") is True
    )

    non_claims = " ".join(backup_creation_cron_summary.get("non_claims", []))
    nonclaims_preserved = (
        "It does not prove backup runtime migration to Rust." in non_claims
        and "It does not prove backup artifact ownership handoff." in non_claims
        and "It does not prove scheduler owner transfer." in non_claims
        and "It does not prove old-emitter shutdown." in non_claims
        and "It does not prove Phase 5 decommission." in non_claims
        and "It does not prove Python retirement." in non_claims
    )
    current_ready = (
        candidate_start_ready
        and python_gate_ready
        and lease_dispatch_ready
        and runtime_unit_ready
        and dependency_ready
        and nonclaims_preserved
    )

    return {
        "backup_creation_cron_current_ready": current_ready,
        "rust_candidate_backup_start_current_ready": candidate_start_ready,
        "python_backup_cron_gate_current_ready": python_gate_ready,
        "scheduler_lease_dispatch_plan_current_ready": lease_dispatch_ready,
        "backup_cron_scheduler_runtime_unit_current_ready": runtime_unit_ready,
        "backup_creation_cron_dependency_chain_ready": dependency_ready,
        "backup_creation_cron_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    backup_service: str,
    backup_catalog: str,
    backend_config: str,
    taskiq_scheduler: str,
    backup_cron_schedule: str,
    scheduler_domains: str,
    scheduler_owner_flip_guard: str,
    candidate_write_rs: str,
    main_rs: str,
    dockerfile: str | None = None,
    docker_compose: str | None = None,
    docker_entrypoint: str | None = None,
    makefile: str | None = None,
    env_example: str | None = None,
    env_dev_example: str | None = None,
    ci_workflow: str | None = None,
    release_workflow: str | None = None,
    route_owner_manifest: str,
    phase5_blockers: str,
    phase3_execution_plan: str,
    backend_rust_readme: str,
    verification_evidence: str,
    backup_creation_cron_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    backup_service_checks = audit_backup_service(backup_service)
    backup_catalog_checks = audit_backup_catalog(backup_catalog)
    backend_config_checks = audit_backend_config(backend_config)
    scheduler_checks = audit_taskiq_scheduler(taskiq_scheduler)
    scheduler_domains_checks = audit_scheduler_domains(scheduler_domains)
    backup_cron_schedule_checks = audit_backup_cron_schedule(backup_cron_schedule)
    scheduler_owner_flip_guard_checks = audit_scheduler_owner_flip_guard(
        scheduler_owner_flip_guard
    )
    dockerfile = dockerfile if dockerfile is not None else _read(DOCKERFILE)
    docker_compose = docker_compose if docker_compose is not None else _read(DOCKER_COMPOSE)
    docker_entrypoint = (
        docker_entrypoint if docker_entrypoint is not None else _read(DOCKER_ENTRYPOINT)
    )
    makefile = makefile if makefile is not None else _read(MAKEFILE)
    env_example = env_example if env_example is not None else _read(ENV_EXAMPLE)
    env_dev_example = (
        env_dev_example if env_dev_example is not None else _read(ENV_DEV_EXAMPLE)
    )
    ci_workflow = ci_workflow if ci_workflow is not None else _read(CI_WORKFLOW)
    release_workflow = (
        release_workflow if release_workflow is not None else _read(RELEASE_WORKFLOW)
    )
    backup_cron_scheduler_once_checks = audit_backup_cron_scheduler_once_source(
        candidate_write_rs,
        main_rs,
    )
    backup_cron_scheduler_runtime_checks = audit_backup_cron_scheduler_runtime_source(
        candidate_write_rs,
        main_rs,
    )
    backup_cron_scheduler_runtime_deploy_checks = (
        audit_backup_cron_scheduler_runtime_deploy_units(
            dockerfile=dockerfile,
            docker_compose=docker_compose,
            docker_entrypoint=docker_entrypoint,
            makefile=makefile,
            env_example=env_example,
            env_dev_example=env_dev_example,
            ci_workflow=ci_workflow,
            release_workflow=release_workflow,
        )
    )
    manifest_checks = audit_route_owner_manifest(route_owner_manifest)
    phase5_checks = audit_phase5_blockers(phase5_blockers)
    phase3_checks = audit_phase3_execution_plan(phase3_execution_plan)
    readme_checks = audit_readme(backend_rust_readme)
    verification_checks = audit_verification_evidence(verification_evidence)
    backup_creation_cron_current = backup_creation_cron_current_summary_gates(
        backup_creation_cron_summary
    )

    stop_line = {
        "backup_service_ready": all(backup_service_checks.values()),
        "backup_catalog_ready": all(backup_catalog_checks.values()),
        "backend_config_ready": all(backend_config_checks.values()),
        "taskiq_scheduler_ready": all(scheduler_checks.values()),
        "scheduler_domains_ready": all(scheduler_domains_checks.values()),
        "backup_cron_schedule_ready": all(backup_cron_schedule_checks.values()),
        "scheduler_owner_flip_guard_ready": all(
            scheduler_owner_flip_guard_checks.values()
        ),
        "backup_cron_scheduler_once_ready": all(
            backup_cron_scheduler_once_checks.values()
        ),
        "backup_cron_scheduler_once_traceability_ready": backup_cron_scheduler_once_checks[
            "scheduler_once_role_keeps_schedule_key_traceability"
        ],
        "backup_cron_scheduler_runtime_ready": all(
            backup_cron_scheduler_runtime_checks.values()
        ),
        "backup_cron_scheduler_runtime_deploy_unit_ready": all(
            backup_cron_scheduler_runtime_deploy_checks.values()
        ),
        "route_owner_manifest_ready": all(manifest_checks.values()),
        "phase5_blockers_ready": all(phase5_checks.values()),
        "phase3_execution_plan_ready": all(phase3_checks.values()),
        "backend_rust_readme_ready": all(readme_checks.values()),
        "verification_evidence_ready": all(verification_checks.values()),
    }
    stop_line["backup_creation_cron_owner_truth_ready"] = all(stop_line.values())

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "backup_creation_cron_owner_truth_ready" and not ok
    ]
    if stop_line["backup_creation_cron_owner_truth_ready"]:
        conclusion = (
            "Backup creation / cron owner-boundary truth is explicit and executable "
            "across the Python backup tasks, backup artifact helpers, backend config "
            "gate, TaskIQ scheduler wiring, Rust backup cron schedule prep plan, "
            "scheduler owner-flip guard, guarded backup-cron scheduler-once role, "
            "gated persistent backup-cron scheduler runtime unit, "
            "route-owner manifest, Phase "
            "5 blocker matrix, Phase 3 execution plan stop-line, README index, and "
            "verification map. The repo now keeps the split boundary explicit: "
            "exact-match public backup trigger plus candidate_write cron producer "
            "delegation can land on Rust, backup_cron_schedule.rs can materialize "
            "Rust-side candidate backup-start requests and scheduler lease input, "
            "the lease-gated dispatch helper only allows candidate dispatch after "
            "an acquired scheduler lease decision, the cron branch validates Rust "
            "start response identity before reporting success, the default-on "
            "PYTHON_BACKUP_CRON_ENABLED gate provides a future old-emitter "
            "stop-writing control surface, the Rust backup-cron scheduler-once role "
            "runs only when candidate_write is active and PYTHON_BACKUP_CRON_ENABLED "
            "is explicitly disabled, acquires a Rust scheduler lease before "
            "dispatching candidate backup starts, the persistent Rust backup-cron "
            "scheduler runtime unit runs only when candidate_write is active, "
            "PYTHON_BACKUP_CRON_ENABLED=false, and "
            "RUST_BACKUP_CRON_SCHEDULER_ENABLED=true, repeatedly invokes that "
            "lease-gated scheduler-once path with explicit interval and "
            "max-iteration controls, the scheduler owner-flip guard requires "
            "job-semantics approval, live scheduler uniqueness proof, "
            "old-emitter shutdown proof, no-dual-scheduler evidence, rollback "
            "behavior, in-flight duplicate policy, and Python rollback target "
            "verification before any serial scheduler owner flip, and backup artifact "
            "creation/cleanup/storage ownership, "
            "production scheduler integration, and Python retirement remain out of "
            "scope until a later handoff."
            "The Rust backup cron scheduler-once "
            "summary now also carries explicit schedule-key traceability so the "
            "lease key is visible in emitted evidence instead of only being implicit "
            "in helper reconstruction."
        )
    else:
        conclusion = (
            "Backup creation / cron owner-boundary truth still drifts across repo-facing "
            "artifacts: " + ", ".join(failing_checks) + "."
        )

    return {
        "files": {
            "backup_service": display_path(BACKUP_SERVICE),
            "backup_catalog": display_path(BACKUP_CATALOG),
            "backend_config": display_path(BACKEND_CONFIG),
            "taskiq_scheduler": display_path(TASKIQ_SCHEDULER),
            "backup_cron_schedule": display_path(BACKUP_CRON_SCHEDULE),
            "scheduler_domains": display_path(SCHEDULER_DOMAINS),
            "scheduler_owner_flip_guard": display_path(SCHEDULER_OWNER_FLIP_GUARD),
            "candidate_write_rs": display_path(CANDIDATE_WRITE_RS),
            "main_rs": display_path(MAIN_RS),
            "dockerfile": display_path(DOCKERFILE),
            "docker_compose": display_path(DOCKER_COMPOSE),
            "docker_entrypoint": display_path(DOCKER_ENTRYPOINT),
            "makefile": display_path(MAKEFILE),
            "env_example": display_path(ENV_EXAMPLE),
            "env_dev_example": display_path(ENV_DEV_EXAMPLE),
            "ci_workflow": display_path(CI_WORKFLOW),
            "release_workflow": display_path(RELEASE_WORKFLOW),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "phase5_blockers": display_path(PHASE5_BLOCKERS),
            "phase3_execution_plan": display_path(PHASE3_EXECUTION_PLAN),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "backup_creation_cron_owner_current_summary": display_path(
                BACKUP_CREATION_CRON_OWNER_CURRENT_SUMMARY
            ),
        },
        "checks": {
            "backup_service": backup_service_checks,
            "backup_catalog": backup_catalog_checks,
            "backend_config": backend_config_checks,
            "taskiq_scheduler": scheduler_checks,
            "scheduler_domains": scheduler_domains_checks,
            "backup_cron_schedule": backup_cron_schedule_checks,
            "scheduler_owner_flip_guard": scheduler_owner_flip_guard_checks,
            "backup_cron_scheduler_once": backup_cron_scheduler_once_checks,
            "backup_cron_scheduler_runtime": backup_cron_scheduler_runtime_checks,
            "backup_cron_scheduler_runtime_deploy": backup_cron_scheduler_runtime_deploy_checks,
            "route_owner_manifest": manifest_checks,
            "phase5_blockers": phase5_checks,
            "phase3_execution_plan": phase3_checks,
            "backend_rust_readme": readme_checks,
            "verification_evidence": verification_checks,
            "backup_creation_cron_current": backup_creation_cron_current,
        },
        "backup_creation_cron_current": backup_creation_cron_current,
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether backup creation / cron owner-boundary truth stays "
            "explicit and non-overclaiming across repo-facing artifacts."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        backup_service=_read(BACKUP_SERVICE),
        backup_catalog=_read(BACKUP_CATALOG),
        backend_config=_read(BACKEND_CONFIG),
        taskiq_scheduler=_read(TASKIQ_SCHEDULER),
        backup_cron_schedule=_read(BACKUP_CRON_SCHEDULE),
        scheduler_domains=_read(SCHEDULER_DOMAINS),
        scheduler_owner_flip_guard=_read(SCHEDULER_OWNER_FLIP_GUARD),
        candidate_write_rs=_read(CANDIDATE_WRITE_RS),
        main_rs=_read(MAIN_RS),
        dockerfile=_read(DOCKERFILE),
        docker_compose=_read(DOCKER_COMPOSE),
        docker_entrypoint=_read(DOCKER_ENTRYPOINT),
        makefile=_read(MAKEFILE),
        env_example=_read(ENV_EXAMPLE),
        env_dev_example=_read(ENV_DEV_EXAMPLE),
        ci_workflow=_read(CI_WORKFLOW),
        release_workflow=_read(RELEASE_WORKFLOW),
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
        phase5_blockers=_read(PHASE5_BLOCKERS),
        phase3_execution_plan=_read(PHASE3_EXECUTION_PLAN),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        backup_creation_cron_summary=_read_json_if_exists(
            BACKUP_CREATION_CRON_OWNER_CURRENT_SUMMARY
        ),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[backup-creation-cron-owner-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["backup_creation_cron_owner_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
