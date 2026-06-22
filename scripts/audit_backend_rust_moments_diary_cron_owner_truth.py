#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
MOMENTS_SERVICE = REPO_ROOT / "backend/app/services/moments.py"
DIARY_SERVICE = REPO_ROOT / "backend/app/services/diary.py"
BACKEND_CONFIG = REPO_ROOT / "backend/app/config.py"
TASKIQ_SCHEDULER = REPO_ROOT / "backend/app/taskiq_scheduler.py"
DIARY_ROUTER = REPO_ROOT / "backend/app/routers/diary.py"
DIARY_PUBLIC_API_RS = REPO_ROOT / "rust/crates/api-shell/src/public_api/diary.rs"
MOMENTS_ROUTER = REPO_ROOT / "backend/app/routers/moments.py"
MOMENTS_PUBLIC_API_RS = REPO_ROOT / "rust/crates/api-shell/src/public_api/moments.rs"
MOMENTS_DIARY_CRON_SCHEDULE_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/moments_diary_cron_schedule.rs"
)
SCHEDULER_DOMAINS_RS = REPO_ROOT / "rust/crates/api-shell/src/scheduler_domains.rs"
CANDIDATE_WRITE_RS = REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
MAIN_RS = REPO_ROOT / "rust/crates/api-shell/src/main.rs"
SCHEDULER_OWNER_FLIP_GUARD = (
    REPO_ROOT / "rust/crates/api-shell/src/scheduler_owner_flip_guard.rs"
)
PUBLIC_API_MOD_RS = REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs"
NGINX_CONF = REPO_ROOT / "nginx.conf"
PUBLIC_ROUTE_FAMILY_FIXTURE = (
    REPO_ROOT
    / "backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json"
)
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
PHASE3_EXECUTION_PLAN = REPO_ROOT / "docs/backend-rust/phase3-prereq-execution-plan.md"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
MOMENTS_DIARY_CRON_OWNER_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/moments-diary-cron-owner-current/summary.json"
)
DOCKERFILE = REPO_ROOT / "Dockerfile"
DOCKER_COMPOSE = REPO_ROOT / "docker-compose.yml"
DOCKER_ENTRYPOINT = REPO_ROOT / "docker-entrypoint-rust.sh"
MAKEFILE = REPO_ROOT / "Makefile"
ENV_EXAMPLE = REPO_ROOT / ".env.example"
ENV_DEV_EXAMPLE = REPO_ROOT / ".env.dev.example"
CI_WORKFLOW = REPO_ROOT / ".github/workflows/ci.yml"
RELEASE_WORKFLOW = REPO_ROOT / ".github/workflows/release.yml"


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
        / f"backend-rust-moments-diary-cron-owner-truth-{now_utc_compact()}"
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


def _fixture_rows(fixture_json: str) -> list[dict[str, Any]]:
    return json.loads(fixture_json)["contracts"]


def _section(markdown: str, heading: str) -> str:
    lines = markdown.splitlines()
    start = lines.index(heading) + 1
    end = len(lines)
    for idx in range(start, len(lines)):
        if lines[idx].startswith("## "):
            end = idx
            break
    return "\n".join(lines[start:end])


def _source_between(content: str, start_marker: str, end_marker: str | None = None) -> str:
    start = content.find(start_marker)
    if start < 0:
        return ""
    if end_marker is None:
        return content[start:]
    end = content.find(end_marker, start + len(start_marker))
    if end < 0:
        return content[start:]
    return content[start:end]


def _numbered_item_containing(markdown: str, item_id: str, needle: str) -> str:
    lines = markdown.splitlines()
    marker = f"{item_id}."
    starts = [idx for idx, line in enumerate(lines) if line.startswith(marker)]
    start = None
    for candidate in starts:
        end = len(lines)
        for idx in range(candidate + 1, len(lines)):
            line = lines[idx]
            if line and line[0].isdigit() and "." in line.split(maxsplit=1)[0]:
                end = idx
                break
        item_text = "\n".join(lines[candidate:end])
        if needle in item_text:
            start = candidate
            break
    if start is None:
        return ""

    end = len(lines)
    for idx in range(start + 1, len(lines)):
        line = lines[idx]
        if line and line[0].isdigit() and "." in line.split(maxsplit=1)[0]:
            end = idx
            break
    return "\n".join(lines[start:end])


def audit_moments_service(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "moments_cron_keeps_python_schedule_evaluation_and_publish_semantics": _has_all(
            normalized,
            "@broker.task(schedule=[{\"cron\": \"* * * * *\"}]) async def moment_cron_task(",
            "settings = get_settings()",
            "if not settings.PYTHON_MOMENTS_CRON_ENABLED:",
            "\"reason\": \"python_moments_cron_disabled\"",
            "stmt = select(User).where(User.status == \"active\")",
            "results.append(await _evaluate_character_tick(db, user, char, now_utc))",
            "published = sum(1 for item in results if item.get(\"status\") == \"ok\")",
        ),
        "moments_workers_expose_default_on_stop_consuming_gate": _has_all(
            normalized,
            "async def moment_publish_task(",
            "async def moment_ai_reply_task(",
            "if not settings.PYTHON_MOMENTS_WORKER_ENABLED:",
            "\"reason\": \"python_moments_worker_disabled\"",
        ),
        "moments_cron_keeps_python_auto_post_logic": _has_all(
            normalized,
            "rule = _load_auto_rule(char.moment_auto_rule)",
            "should_publish, reason = _should_publish_now(rule, local_now, user.id, char.id)",
            "if not await _acquire_minute_publish_lock(user.id, char.id, local_now):",
            "return await _publish_tick_moment(db, user, char)",
        ),
    }


def audit_diary_service(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "diary_cron_keeps_python_schedule_and_timezone_evaluation": _has_all(
            normalized,
            "@broker.task(schedule=[{\"cron\": \"* * * * *\"}]) async def diary_cron_task(",
            "settings = get_settings()",
            "if not settings.PYTHON_DIARY_CRON_ENABLED:",
            "\"reason\": \"python_diary_cron_disabled\"",
            "stmt = select(User).where(User.status == \"active\")",
            "tz = _safe_timezone(user.timezone)",
            "user_now = now_utc.astimezone(tz)",
        ),
        "diary_worker_exposes_default_on_stop_consuming_gate": _has_all(
            normalized,
            "async def diary_generation_task(",
            "if not settings.PYTHON_DIARY_WORKER_ENABLED:",
            "\"reason\": \"python_diary_worker_disabled\"",
        ),
        "diary_cron_keeps_python_auto_generation_logic": _has_all(
            normalized,
            "rule = _load_diary_rule(char.diary_auto_rule)",
            "if not _is_fixed_time_hit(user_now, rule.time):",
            "result = await generate_diary_for_user_character(",
            "\"status\": \"error\"",
        ),
    }


def audit_backend_config(content: str) -> dict[str, bool]:
    return {
        "backend_config_exposes_default_off_moments_diary_cron_gates": _has_all(
            content,
            "PYTHON_MOMENTS_CRON_ENABLED: bool = False",
            "PYTHON_DIARY_CRON_ENABLED: bool = False",
        ),
        "backend_config_exposes_default_off_moments_diary_worker_gates": _has_all(
            content,
            "PYTHON_MOMENTS_WORKER_ENABLED: bool = False",
            "PYTHON_DIARY_WORKER_ENABLED: bool = False",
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


def audit_moments_diary_cron_schedule_rs(
    content: str, scheduler_domains: str
) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "moments_diary_cron_schedule_declares_prep_plan_symbols": _has_all(
            normalized,
            "pub const MOMENTS_DIARY_CRON_SCHEDULE_STOP_LINE: &str =",
            "pub struct MomentsCronCandidate",
            "pub struct DiaryCronCandidate",
            "pub struct MomentsDiaryCronSchedulePlan",
            "pub struct MomentsDiaryCronStartPlan",
            "pub struct MomentsDiaryCronLeaseGatedDispatchPlan",
            "pub enum MomentsDiaryCronStartRequest",
            "pub enum MomentsDiaryCronSchedulePlanError",
            "pub fn build_moments_cron_schedule_plan(",
            "pub fn build_diary_cron_schedule_plan(",
            "pub fn build_moments_diary_cron_lease_gated_dispatch_plan(",
            "pub fn moments_cron_schedule_key(target_minute: &str) -> String",
            "pub fn diary_cron_schedule_key(target_minute: &str) -> String",
            "fn validate_acquired_lease_matches_schedule_plan(",
        )
        and _has_all(
            scheduler_domains,
            "pub const BACKUP_CRON_SCHEDULER_DOMAIN: &str = \"backup_cron\";",
            "pub const MOMENTS_CRON_SCHEDULER_DOMAIN: &str = \"moments_cron\";",
            "pub const DIARY_CRON_SCHEDULER_DOMAIN: &str = \"diary_cron\";",
            "pub const SUPPORTED_SCHEDULER_OWNER_FLIP_DOMAINS: [&str; 3] = [",
        ),
        "moments_diary_cron_schedule_materializes_candidate_dispatch_and_lease_inputs": _has_all(
            normalized,
            "SchedulerLease",
            "SchedulerLeaseBuildError",
            "SchedulerLeaseDecision",
            "SchedulerLeaseRequest",
            "lease_request: SchedulerLeaseRequest",
            "lease_decision: SchedulerLeaseDecision",
            "dispatch_allowed: bool",
            "starts: Vec<MomentsDiaryCronStartPlan>",
            "build_scheduler_lease_request(",
            "validate_acquired_lease_matches_schedule_plan(",
            "SchedulerLeaseDecision::Acquired",
            "SchedulerLeaseDecision::DuplicateSuppressed",
            "SchedulerLeaseDecision::ExpiredCanRetry",
            "SchedulerLeaseDecision::ObservationMismatch",
            "MOMENTS_CRON_SCHEDULER_DOMAIN",
            "DIARY_CRON_SCHEDULER_DOMAIN",
            "MomentsDiaryCronStartRequest::MomentPublish",
            "MomentsDiaryCronStartRequest::DiaryGenerate",
            "idempotency_key: format!( \"moments_cron:{target_minute}:{}:{}\", candidate.user_id, candidate.character_id )",
            "idempotency_key: format!( \"diary_cron:{}:{}:{}\", candidate.target_date, candidate.user_id, candidate.character_id )",
        ),
        "moments_diary_cron_schedule_stop_line_keeps_nonclaims_explicit": _has_all(
            normalized,
            "Phase 2 prep only",
            "Rust-side moments/diary cron candidate dispatch inputs plus scheduler lease input",
            "only allows candidate dispatch after an acquired scheduler lease decision",
            "does not query active users or characters",
            "evaluate Python auto-rule semantics in production",
            "call LLMs",
            "write AIMoment or AIDiaryEntry rows",
            "enqueue or execute publish/generation workers",
            "replace Python TaskIQ scheduler",
            "prove live duplicate suppression",
            "transfer auto-post or auto-generation ownership",
            "retire Python",
        ),
        "moments_diary_cron_schedule_has_no_runtime_or_storage_side_effects": (
            "redis::" not in content
            and "sqlx" not in content
            and "TaskiqScheduler" not in content
            and "publish_moment(" not in content
            and "generate_diary_for_user_character(" not in content
            and "AIMoment {" not in content
            and "AIDiaryEntry {" not in content
        ),
    }


def audit_moments_diary_cron_scheduler_preview_source(
    candidate_write_rs: str, main_rs: str
) -> dict[str, bool]:
    candidate = _normalize(candidate_write_rs)
    main = _normalize(main_rs)
    preview_dispatch_source = _normalize(
        _source_between(
            candidate_write_rs,
            "async fn build_moments_diary_cron_dispatch_plans(",
            "\npub async fn run_moments_diary_cron_scheduler_preview(",
        )
        + _source_between(
            candidate_write_rs,
            "pub async fn run_moments_diary_cron_scheduler_preview(",
            "\npub async fn run_moments_diary_cron_scheduler_enqueue_once(",
        )
    )
    preview_queue_source = _normalize(
        _source_between(
            candidate_write_rs,
            "fn build_moments_diary_preview_worker_messages(",
            "\nfn moments_diary_cron_scheduler_enqueue_once_skip_reason(",
        )
    )
    preview_stop_line_source = _normalize(
        _source_between(
            candidate_write_rs,
            "pub const MOMENTS_DIARY_CRON_SCHEDULER_PREVIEW_STOP_LINE: &str =",
            "\npub const MOMENTS_DIARY_CRON_SCHEDULER_ENQUEUE_ONCE_STOP_LINE: &str =",
        )
    )
    enqueue_once_stop_line_source = _normalize(
        _source_between(
            candidate_write_rs,
            "pub const MOMENTS_DIARY_CRON_SCHEDULER_ENQUEUE_ONCE_STOP_LINE: &str =",
            "\npub const MOMENTS_DIARY_CRON_SCHEDULER_DUPLICATE_PROBE_STOP_LINE: &str =",
        )
    )
    duplicate_probe_stop_line_source = _normalize(
        _source_between(
            candidate_write_rs,
            "pub const MOMENTS_DIARY_CRON_SCHEDULER_DUPLICATE_PROBE_STOP_LINE: &str =",
            "\npub const MOMENTS_DIARY_WORKER_CLAIM_ONCE_STOP_LINE: &str =",
        )
    )
    enqueue_once_gate_source = _normalize(
        _source_between(
            candidate_write_rs,
            "fn moments_diary_cron_scheduler_enqueue_once_skip_reason(",
            "\nfn moments_diary_cron_scheduler_duplicate_probe_skip_reason(",
        )
        + _source_between(
            candidate_write_rs,
            "pub async fn run_moments_diary_cron_scheduler_enqueue_once(",
            "\nfn skipped_moments_diary_cron_scheduler_runtime_summary(",
        )
    )
    runtime_gate_source = _normalize(
        _source_between(
            candidate_write_rs,
            "fn moments_diary_cron_scheduler_runtime_skip_reason(",
            "\nfn skipped_moments_diary_cron_duplicate_probe_domain_summary(",
        )
        + _source_between(
            candidate_write_rs,
            "pub async fn run_moments_diary_cron_scheduler(",
            "\nfn moments_diary_worker_claim_once_skip_reason(",
        )
    )
    enqueue_once_source = _normalize(
        enqueue_once_gate_source
        + _source_between(
            candidate_write_rs,
            "fn skipped_moments_diary_cron_enqueue_domain_summary(",
            "\npub async fn run_moments_diary_cron_scheduler_preview(",
        )
        + runtime_gate_source
        + main_rs
    )
    duplicate_probe_source = _normalize(
        _source_between(
            candidate_write_rs,
            "fn moments_diary_cron_scheduler_duplicate_probe_skip_reason(",
            "\nfn skipped_moments_diary_cron_enqueue_domain_summary(",
        )
        + _source_between(
            candidate_write_rs,
            "pub async fn run_moments_diary_cron_scheduler_duplicate_probe(",
            "\nfn skipped_moments_diary_cron_enqueue_domain_summary(",
        )
        + main_rs
    )
    return {
        "preview_role_declares_candidate_write_and_python_cron_guards": _has_all(
            candidate,
            "pub const MOMENTS_DIARY_CRON_SCHEDULER_PREVIEW_STOP_LINE: &str =",
            "pub struct MomentsDiaryCronSchedulerPreviewSummary",
            "pub moments_schedule_key: String",
            "pub diary_schedule_key: String",
            "pub async fn run_moments_diary_cron_scheduler_preview(",
            "fn moments_diary_cron_scheduler_skip_reason(",
            "runtime_mode_not_candidate_write",
            "python_moments_cron_not_disabled",
            "python_diary_cron_not_disabled",
            "PYTHON_MOMENTS_CRON_ENABLED",
            "PYTHON_DIARY_CRON_ENABLED",
            '"moments-diary-cron-scheduler-preview"',
        ),
        "preview_role_keeps_schedule_key_traceability": _has_all(
            preview_dispatch_source,
            "let moments_schedule_key = moments_cron_schedule_key(&target_minute);",
            "let diary_schedule_key = diary_cron_schedule_key(&target_minute);",
            "moments_schedule_key,",
            "diary_schedule_key,",
        ),
        "preview_role_reads_candidates_and_acquires_leases_without_worker_enqueue": _has_all(
            candidate,
            "load_moments_cron_candidates(",
            "load_diary_cron_candidates(",
            "users.status = 'active' AND ai_characters.moment_enabled = TRUE",
            "users.status = 'active' AND ai_characters.diary_enabled = TRUE",
        )
        and _has_all(
            preview_dispatch_source,
            "load_moments_cron_candidates(",
            "load_diary_cron_candidates(",
            "RedisSchedulerLeaseStore::new(&config.redis_url)",
            "acquire_or_suppress_duplicate(",
            "build_moments_diary_cron_lease_gated_dispatch_plan(",
            "build_moments_diary_preview_domain_summary(",
            "scheduler_lease_not_acquired",
        )
        and "enqueue_moments" not in preview_dispatch_source
        and "enqueue_diary" not in preview_dispatch_source
        and ".enqueue_ready(" not in preview_dispatch_source,
        "preview_role_materializes_worker_envelope_and_queue_previews_without_enqueue": _has_all(
            candidate,
            "preview_worker_messages: Vec<MomentsDiaryWorkerRuntimeMessagePlan>",
            "preview_worker_envelopes: Vec<MomentsDiaryWorkerTaskEnvelope>",
            "preview_reliable_queue_messages: Vec<ReliableQueueMessage>",
            "preview_reliable_queue_enqueue_plans: Vec<RedisReliableQueueEnqueuePlan>",
            "moments_diary_cron_scheduler_preview_materializes_worker_envelope_and_queue_previews_only",
        )
        and _has_all(
            preview_queue_source,
            "fn build_moments_diary_preview_worker_messages(",
            "fn build_moments_diary_preview_worker_envelopes(",
            "fn build_moments_diary_preview_reliable_queue_messages(",
            "fn build_moments_diary_preview_reliable_queue_enqueue_plans(",
            "build_moment_publish_worker_message_plan(",
            "build_diary_generation_worker_message_plan(",
            "build_moments_diary_worker_task_envelope(",
            "build_moments_diary_reliable_queue_message(",
            "build_moments_diary_reliable_queue_enqueue_plan(",
        )
        and "enqueue_moments" not in preview_queue_source
        and "enqueue_diary" not in preview_queue_source
        and ".enqueue_ready(" not in preview_queue_source,
        "preview_stop_line_keeps_nonclaims_explicit": _has_all(
            preview_stop_line_source,
            "Phase 2 candidate scheduler lane only",
            "returns lease-gated dispatch previews without enqueueing workers",
            "calling LLMs",
            "writing AIMoment/AIDiaryEntry rows",
            "proving Python TaskIQ scheduler shutdown",
            "transferring scheduler/runtime ownership",
            "broadening /api",
            "retiring Python",
        ),
        "main_exposes_preview_role_without_general_scheduler_worker": _has_all(
            main,
            'Some("moments-diary-cron-scheduler-preview")',
            "run_moments_diary_cron_scheduler_preview(&candidate_config)",
            "moments/diary cron scheduler preview should run once",
        )
        and "scheduler-worker" not in main,
        "enqueue_once_role_is_explicitly_gated_and_nonclaiming": _has_all(
            candidate,
            "pub const MOMENTS_DIARY_CRON_SCHEDULER_ENQUEUE_ONCE_STOP_LINE: &str =",
            "pub struct MomentsDiaryCronSchedulerEnqueueOnceSummary",
            "pub async fn run_moments_diary_cron_scheduler_enqueue_once(",
            "fn moments_diary_cron_scheduler_enqueue_once_skip_reason(",
            "pub const MOMENTS_DIARY_CRON_SCHEDULER_RUNTIME_STOP_LINE: &str =",
            "pub struct MomentsDiaryCronSchedulerRuntimeSummary",
            "pub async fn run_moments_diary_cron_scheduler(",
            "fn moments_diary_cron_scheduler_runtime_skip_reason(",
        )
        and _has_all(
            enqueue_once_gate_source,
            "PYTHON_MOMENTS_CRON_ENABLED",
            "PYTHON_DIARY_CRON_ENABLED",
            "RUST_MOMENTS_DIARY_CRON_ENQUEUE_ENABLED",
            "rust_moments_diary_cron_enqueue_not_enabled",
        )
        and _has_all(
            runtime_gate_source,
            "RUST_MOMENTS_DIARY_CRON_SCHEDULER_ENABLED",
            "RUST_MOMENTS_DIARY_CRON_ENQUEUE_ENABLED",
            "rust_moments_diary_cron_scheduler_not_enabled",
            "rust_moments_diary_cron_enqueue_not_enabled",
        )
        and _has_all(
            enqueue_once_stop_line_source,
            "RUST_MOMENTS_DIARY_CRON_ENQUEUE_ENABLED",
            "candidate_write mode",
            "enqueues lease-gated reliable-queue messages",
            "without executing workers",
            "calling LLMs",
            "writing AIMoment/AIDiaryEntry rows",
            "proving Python worker or scheduler shutdown",
            "proving no-dual-consumer/no-dual-scheduler production state",
            "transferring scheduler/runtime ownership",
            "broadening /api",
            "retiring Python",
        )
        and _has_all(
            enqueue_once_source,
            "env_flag_explicitly_enabled(",
            "PYTHON_MOMENTS_CRON_ENABLED",
            "PYTHON_DIARY_CRON_ENABLED",
            "RUST_MOMENTS_DIARY_CRON_ENQUEUE_ENABLED",
            "rust_moments_diary_cron_enqueue_not_enabled",
            'Some("moments-diary-cron-scheduler-enqueue-once")',
            "run_moments_diary_cron_scheduler_enqueue_once(&candidate_config)",
            "moments/diary cron scheduler enqueue-once should run once",
            "RUST_MOMENTS_DIARY_CRON_SCHEDULER_ENABLED",
            "RUST_MOMENTS_DIARY_CRON_SCHEDULER_INTERVAL_MS",
            "RUST_MOMENTS_DIARY_CRON_SCHEDULER_MAX_ITERATIONS",
            "rust_moments_diary_cron_scheduler_not_enabled",
            'Some("moments-diary-cron-scheduler")',
            "run_moments_diary_cron_scheduler(&candidate_config)",
            "moments/diary cron scheduler runtime should run",
        ),
        "enqueue_once_uses_reliable_queue_enqueue_only_after_gate": _has_all(
            enqueue_once_source,
            "fn build_moments_diary_configured_reliable_queue_names(",
            "fn build_moments_diary_configured_reliable_queue_enqueue_plans(",
            "fn build_moments_diary_enqueue_domain_summary_without_io(",
            "async fn enqueue_moments_diary_domain_reliable_queue_messages(",
            "build_moments_diary_reliable_queue_enqueue_plan(message, queue_message)",
            "build_redis_reliable_queue_enqueue_plan(&names, queue_message)",
            "config.moments_queue_name.clone()",
            "config.diary_queue_name.clone()",
            "store.enqueue_ready(queue_message).await",
        )
        and _has_all(
            candidate,
            "moments_diary_cron_scheduler_enqueue_once_requires_candidate_write_python_cron_disablement_and_rust_gate",
            "moments_diary_cron_scheduler_enqueue_once_uses_configured_queue_names_without_io",
        )
        and candidate_write_rs.count(".enqueue_ready(") == 1,
        "duplicate_probe_role_is_explicitly_gated_and_nonclaiming": _has_all(
            candidate,
            "pub const MOMENTS_DIARY_CRON_SCHEDULER_DUPLICATE_PROBE_STOP_LINE: &str =",
            "pub struct MomentsDiaryCronSchedulerDuplicateProbeSummary",
            "pub async fn run_moments_diary_cron_scheduler_duplicate_probe(",
            "fn moments_diary_cron_scheduler_duplicate_probe_skip_reason(",
            "RUST_MOMENTS_DIARY_CRON_DUPLICATE_PROBE_ENABLED",
            "rust_moments_diary_cron_duplicate_probe_not_enabled",
            "moments-diary-cron-scheduler-duplicate-probe",
            "moments_diary_cron_scheduler_duplicate_probe_requires_candidate_write_python_cron_disablement_and_rust_gate",
            "moments_diary_cron_scheduler_duplicate_probe_summary_counts_duplicate_suppression",
            "candidate_write_config_requires_assets_for_moments_diary_cron_scheduler_duplicate_probe_role",
        )
        and _has_all(
            duplicate_probe_source,
            "PYTHON_MOMENTS_CRON_ENABLED",
            "PYTHON_DIARY_CRON_ENABLED",
            "RUST_MOMENTS_DIARY_CRON_DUPLICATE_PROBE_ENABLED",
            "RedisSchedulerLeaseStore::new(&config.redis_url)",
            "acquire_or_suppress_duplicate(request.clone(), run_at_epoch_ms)",
            "acquire_or_suppress_duplicate(request, run_at_epoch_ms)",
            'Some("moments-diary-cron-scheduler-duplicate-probe")',
            "run_moments_diary_cron_scheduler_duplicate_probe(&candidate_config)",
            "moments/diary cron scheduler duplicate-probe should run once",
        )
        and _has_all(
            duplicate_probe_stop_line_source,
            "Phase 2 candidate scheduler lock drill only",
            "Redis duplicate suppression",
            "without reading candidates",
            "enqueueing workers",
            "calling LLMs",
            "writing AIMoment/AIDiaryEntry rows",
            "proving Python TaskIQ scheduler shutdown",
            "proving no-dual-scheduler production state",
            "transferring scheduler/runtime ownership",
            "broadening /api",
            "retiring Python",
        ),
    }


def audit_moments_diary_cron_deploy_units(
    *,
    dockerfile: str,
    docker_compose: str,
    docker_entrypoint: str,
    makefile: str,
    env_example: str,
    env_dev_example: str,
    ci_workflow: str,
    release_workflow: str,
) -> dict[str, bool]:
    envs = env_example + "\n" + env_dev_example
    checks = {
        "dockerfile_exposes_scheduler_prep_and_persistent_runtime_targets": _has_all(
            dockerfile,
            "FROM rust-runtime-base AS rust-moments-diary-cron-scheduler-preview-runtime",
            'LABEL io.blackbox.runtime-unit="rust-moments-diary-cron-scheduler-preview"',
            "ENV BLACKBOX_RUNTIME_ROLE=rust-moments-diary-cron-scheduler-preview",
            "FROM rust-runtime-base AS rust-moments-diary-cron-scheduler-enqueue-once-runtime",
            'LABEL io.blackbox.runtime-unit="rust-moments-diary-cron-scheduler-enqueue-once"',
            "ENV BLACKBOX_RUNTIME_ROLE=rust-moments-diary-cron-scheduler-enqueue-once",
            "FROM rust-runtime-base AS rust-moments-diary-cron-scheduler-duplicate-probe-runtime",
            'LABEL io.blackbox.runtime-unit="rust-moments-diary-cron-scheduler-duplicate-probe"',
            "ENV BLACKBOX_RUNTIME_ROLE=rust-moments-diary-cron-scheduler-duplicate-probe",
            "FROM rust-runtime-base AS rust-moments-diary-cron-scheduler-runtime",
            'LABEL io.blackbox.runtime-unit="rust-moments-diary-cron-scheduler"',
            "ENV BLACKBOX_RUNTIME_ROLE=rust-moments-diary-cron-scheduler",
        ),
        "dockerfile_exposes_worker_drill_runtime_targets": _has_all(
            dockerfile,
            "FROM rust-runtime-base AS rust-moments-diary-worker-claim-once-runtime",
            'LABEL io.blackbox.runtime-unit="rust-moments-diary-worker-claim-once"',
            "ENV BLACKBOX_RUNTIME_ROLE=rust-moments-diary-worker-claim-once",
            "FROM rust-runtime-base AS rust-moments-diary-worker-dispose-once-runtime",
            'LABEL io.blackbox.runtime-unit="rust-moments-diary-worker-dispose-once"',
            "ENV BLACKBOX_RUNTIME_ROLE=rust-moments-diary-worker-dispose-once",
        ),
        "dockerfile_exposes_worker_execution_foundation_runtime_target": _has_all(
            dockerfile,
            "FROM rust-runtime-base AS rust-moments-diary-worker-runtime",
            'LABEL io.blackbox.runtime-unit="rust-moments-diary-worker"',
            "ENV BLACKBOX_RUNTIME_ROLE=rust-moments-diary-worker",
        ),
        "compose_exposes_scheduler_prep_and_persistent_services_with_cron_gates": _has_all(
            docker_compose,
            "blackbox-rust-moments-diary-cron-scheduler-preview:",
            "target: ${BLACKBOX_RUST_MOMENTS_DIARY_CRON_SCHEDULER_PREVIEW_BUILD_TARGET:-rust-moments-diary-cron-scheduler-preview-runtime}",
            "image: ${BLACKBOX_RUST_MOMENTS_DIARY_CRON_SCHEDULER_PREVIEW_IMAGE:-chouann/blackbox-rust-moments-diary-cron-scheduler-preview:${BLACKBOX_VERSION:-latest}}",
            "BLACKBOX_RUNTIME_ROLE: rust-moments-diary-cron-scheduler-preview",
            "blackbox-rust-moments-diary-cron-scheduler-enqueue-once:",
            "target: ${BLACKBOX_RUST_MOMENTS_DIARY_CRON_SCHEDULER_ENQUEUE_ONCE_BUILD_TARGET:-rust-moments-diary-cron-scheduler-enqueue-once-runtime}",
            "image: ${BLACKBOX_RUST_MOMENTS_DIARY_CRON_SCHEDULER_ENQUEUE_ONCE_IMAGE:-chouann/blackbox-rust-moments-diary-cron-scheduler-enqueue-once:${BLACKBOX_VERSION:-latest}}",
            "BLACKBOX_RUNTIME_ROLE: rust-moments-diary-cron-scheduler-enqueue-once",
            "RUST_MOMENTS_DIARY_CRON_ENQUEUE_ENABLED: \"true\"",
            "blackbox-rust-moments-diary-cron-scheduler-duplicate-probe:",
            "target: ${BLACKBOX_RUST_MOMENTS_DIARY_CRON_SCHEDULER_DUPLICATE_PROBE_BUILD_TARGET:-rust-moments-diary-cron-scheduler-duplicate-probe-runtime}",
            "image: ${BLACKBOX_RUST_MOMENTS_DIARY_CRON_SCHEDULER_DUPLICATE_PROBE_IMAGE:-chouann/blackbox-rust-moments-diary-cron-scheduler-duplicate-probe:${BLACKBOX_VERSION:-latest}}",
            "BLACKBOX_RUNTIME_ROLE: rust-moments-diary-cron-scheduler-duplicate-probe",
            "RUST_MOMENTS_DIARY_CRON_DUPLICATE_PROBE_ENABLED: \"true\"",
            "blackbox-rust-moments-diary-cron-scheduler:",
            "target: ${BLACKBOX_RUST_MOMENTS_DIARY_CRON_SCHEDULER_BUILD_TARGET:-rust-moments-diary-cron-scheduler-runtime}",
            "image: ${BLACKBOX_RUST_MOMENTS_DIARY_CRON_SCHEDULER_IMAGE:-chouann/blackbox-rust-moments-diary-cron-scheduler:${BLACKBOX_VERSION:-latest}}",
            "BLACKBOX_RUNTIME_ROLE: rust-moments-diary-cron-scheduler",
            "RUST_MOMENTS_DIARY_CRON_SCHEDULER_ENABLED:",
            "RUST_MOMENTS_DIARY_CRON_SCHEDULER_INTERVAL_MS:",
            "RUST_MOMENTS_DIARY_CRON_SCHEDULER_MAX_ITERATIONS:",
        )
        and docker_compose.count('restart: "no"') >= 4
        and docker_compose.count('PYTHON_MOMENTS_CRON_ENABLED: "false"') >= 4
        and docker_compose.count('PYTHON_DIARY_CRON_ENABLED: "false"') >= 4,
        "compose_exposes_worker_drill_services_with_worker_gates": _has_all(
            docker_compose,
            "blackbox-rust-moments-diary-worker-claim-once:",
            "target: ${BLACKBOX_RUST_MOMENTS_DIARY_WORKER_CLAIM_ONCE_BUILD_TARGET:-rust-moments-diary-worker-claim-once-runtime}",
            "image: ${BLACKBOX_RUST_MOMENTS_DIARY_WORKER_CLAIM_ONCE_IMAGE:-chouann/blackbox-rust-moments-diary-worker-claim-once:${BLACKBOX_VERSION:-latest}}",
            "BLACKBOX_RUNTIME_ROLE: rust-moments-diary-worker-claim-once",
            'PYTHON_MOMENTS_WORKER_ENABLED: "false"',
            'PYTHON_DIARY_WORKER_ENABLED: "false"',
            'RUST_MOMENTS_DIARY_WORKER_CLAIM_ONCE_ENABLED: "true"',
            "RUST_MOMENTS_DIARY_WORKER_MAX_EXPIRED_REQUEUES: ${RUST_MOMENTS_DIARY_WORKER_MAX_EXPIRED_REQUEUES:-1}",
            "blackbox-rust-moments-diary-worker-dispose-once:",
            "target: ${BLACKBOX_RUST_MOMENTS_DIARY_WORKER_DISPOSE_ONCE_BUILD_TARGET:-rust-moments-diary-worker-dispose-once-runtime}",
            "image: ${BLACKBOX_RUST_MOMENTS_DIARY_WORKER_DISPOSE_ONCE_IMAGE:-chouann/blackbox-rust-moments-diary-worker-dispose-once:${BLACKBOX_VERSION:-latest}}",
            "BLACKBOX_RUNTIME_ROLE: rust-moments-diary-worker-dispose-once",
            'RUST_MOMENTS_DIARY_WORKER_DISPOSE_ONCE_ENABLED: "true"',
        )
        and docker_compose.count('PYTHON_MOMENTS_WORKER_ENABLED: "false"') >= 2
        and docker_compose.count('PYTHON_DIARY_WORKER_ENABLED: "false"') >= 2
        and docker_compose.count('restart: "no"') >= 6,
        "compose_exposes_worker_execution_foundation_service_with_worker_gates": _has_all(
            docker_compose,
            "blackbox-rust-moments-diary-worker:",
            "target: ${BLACKBOX_RUST_MOMENTS_DIARY_WORKER_BUILD_TARGET:-rust-moments-diary-worker-runtime}",
            "image: ${BLACKBOX_RUST_MOMENTS_DIARY_WORKER_IMAGE:-chouann/blackbox-rust-moments-diary-worker:${BLACKBOX_VERSION:-latest}}",
            "BLACKBOX_RUNTIME_ROLE: rust-moments-diary-worker",
            'PYTHON_MOMENTS_WORKER_ENABLED: "false"',
            'PYTHON_DIARY_WORKER_ENABLED: "false"',
            "RUST_MOMENTS_DIARY_WORKER_ENABLED: ${RUST_MOMENTS_DIARY_WORKER_ENABLED:-true}",
            "RUST_MOMENTS_DIARY_WORKER_INTERVAL_MS: ${RUST_MOMENTS_DIARY_WORKER_INTERVAL_MS:-60000}",
            "RUST_MOMENTS_DIARY_WORKER_MAX_ITERATIONS: ${RUST_MOMENTS_DIARY_WORKER_MAX_ITERATIONS:-}",
            "RUST_MOMENTS_DIARY_WORKER_MAX_EXPIRED_REQUEUES: ${RUST_MOMENTS_DIARY_WORKER_MAX_EXPIRED_REQUEUES:-1}",
        ),
        "entrypoint_maps_runtime_roles_to_guarded_rust_roles": _has_all(
            docker_entrypoint,
            "run_rust_role()",
            'export BLACKBOX_RUST_ROLE="$rust_role"',
            "rust-moments-diary-cron-scheduler-preview)",
            'run_rust_role "moments-diary-cron-scheduler-preview"',
            "rust-moments-diary-cron-scheduler-enqueue-once)",
            'run_rust_role "moments-diary-cron-scheduler-enqueue-once"',
            "rust-moments-diary-cron-scheduler-duplicate-probe)",
            'run_rust_role "moments-diary-cron-scheduler-duplicate-probe"',
            "rust-moments-diary-cron-scheduler)",
            'run_rust_role "moments-diary-cron-scheduler"',
        ),
        "entrypoint_maps_worker_drill_runtime_roles_to_guarded_rust_roles": _has_all(
            docker_entrypoint,
            "run_rust_role()",
            'export BLACKBOX_RUST_ROLE="$rust_role"',
            "rust-moments-diary-worker-claim-once)",
            'run_rust_role "moments-diary-worker-claim-once"',
            "rust-moments-diary-worker-dispose-once)",
            'run_rust_role "moments-diary-worker-dispose-once"',
        ),
        "entrypoint_maps_worker_execution_foundation_runtime_role_to_guarded_rust_role": _has_all(
            docker_entrypoint,
            "run_rust_role()",
            'export BLACKBOX_RUST_ROLE="$rust_role"',
            "rust-moments-diary-worker)",
            'run_rust_role "moments-diary-worker"',
        ),
        "makefile_exposes_local_one_shot_run_targets": _has_all(
            makefile,
            "dev-rust-moments-diary-cron-scheduler-preview",
            'BLACKBOX_RUST_ROLE="moments-diary-cron-scheduler-preview"',
            "dev-rust-moments-diary-cron-scheduler-enqueue-once",
            'BLACKBOX_RUST_ROLE="moments-diary-cron-scheduler-enqueue-once"',
            'RUST_MOMENTS_DIARY_CRON_ENQUEUE_ENABLED="true"',
            "dev-rust-moments-diary-cron-scheduler-duplicate-probe",
            'BLACKBOX_RUST_ROLE="moments-diary-cron-scheduler-duplicate-probe"',
            'RUST_MOMENTS_DIARY_CRON_DUPLICATE_PROBE_ENABLED="true"',
            "dev-rust-moments-diary-cron-scheduler",
            'BLACKBOX_RUST_ROLE="moments-diary-cron-scheduler"',
            'RUST_MOMENTS_DIARY_CRON_SCHEDULER_ENABLED="$${RUST_MOMENTS_DIARY_CRON_SCHEDULER_ENABLED:-true}"',
            'RUST_MOMENTS_DIARY_CRON_SCHEDULER_MAX_ITERATIONS="$${RUST_MOMENTS_DIARY_CRON_SCHEDULER_MAX_ITERATIONS:-1}"',
        ),
        "makefile_exposes_local_worker_drill_run_targets": _has_all(
            makefile,
            "dev-rust-moments-diary-worker-claim-once",
            'BLACKBOX_RUST_ROLE="moments-diary-worker-claim-once"',
            'PYTHON_MOMENTS_WORKER_ENABLED="false"',
            'PYTHON_DIARY_WORKER_ENABLED="false"',
            'RUST_MOMENTS_DIARY_WORKER_CLAIM_ONCE_ENABLED="true"',
            "dev-rust-moments-diary-worker-dispose-once",
            'BLACKBOX_RUST_ROLE="moments-diary-worker-dispose-once"',
            'RUST_MOMENTS_DIARY_WORKER_DISPOSE_ONCE_ENABLED="true"',
            'RUST_MOMENTS_DIARY_WORKER_MAX_EXPIRED_REQUEUES="$${RUST_MOMENTS_DIARY_WORKER_MAX_EXPIRED_REQUEUES:-1}"',
        ),
        "makefile_exposes_local_worker_execution_foundation_run_target": _has_all(
            makefile,
            "dev-rust-moments-diary-worker",
            'BLACKBOX_RUST_ROLE="moments-diary-worker"',
            'PYTHON_MOMENTS_WORKER_ENABLED="false"',
            'PYTHON_DIARY_WORKER_ENABLED="false"',
            'RUST_MOMENTS_DIARY_WORKER_ENABLED="$${RUST_MOMENTS_DIARY_WORKER_ENABLED:-true}"',
            'RUST_MOMENTS_DIARY_WORKER_MAX_ITERATIONS="$${RUST_MOMENTS_DIARY_WORKER_MAX_ITERATIONS:-1}"',
        ),
        "env_examples_expose_build_image_and_explicit_gate_variables": _has_all(
            envs,
            "BLACKBOX_RUST_MOMENTS_DIARY_CRON_SCHEDULER_PREVIEW_BUILD_TARGET=rust-moments-diary-cron-scheduler-preview-runtime",
            "BLACKBOX_RUST_MOMENTS_DIARY_CRON_SCHEDULER_ENQUEUE_ONCE_BUILD_TARGET=rust-moments-diary-cron-scheduler-enqueue-once-runtime",
            "BLACKBOX_RUST_MOMENTS_DIARY_CRON_SCHEDULER_DUPLICATE_PROBE_BUILD_TARGET=rust-moments-diary-cron-scheduler-duplicate-probe-runtime",
            "BLACKBOX_RUST_MOMENTS_DIARY_CRON_SCHEDULER_BUILD_TARGET=rust-moments-diary-cron-scheduler-runtime",
            "BLACKBOX_RUST_MOMENTS_DIARY_CRON_SCHEDULER_PREVIEW_IMAGE=chouann/blackbox-rust-moments-diary-cron-scheduler-preview:latest",
            "BLACKBOX_RUST_MOMENTS_DIARY_CRON_SCHEDULER_ENQUEUE_ONCE_IMAGE=chouann/blackbox-rust-moments-diary-cron-scheduler-enqueue-once:latest",
            "BLACKBOX_RUST_MOMENTS_DIARY_CRON_SCHEDULER_DUPLICATE_PROBE_IMAGE=chouann/blackbox-rust-moments-diary-cron-scheduler-duplicate-probe:latest",
            "BLACKBOX_RUST_MOMENTS_DIARY_CRON_SCHEDULER_IMAGE=chouann/blackbox-rust-moments-diary-cron-scheduler:latest",
            "RUST_MOMENTS_DIARY_CRON_ENQUEUE_ENABLED=true",
            "RUST_MOMENTS_DIARY_CRON_DUPLICATE_PROBE_ENABLED=false",
            "RUST_MOMENTS_DIARY_CRON_SCHEDULER_ENABLED=true",
            "RUST_MOMENTS_DIARY_CRON_SCHEDULER_INTERVAL_MS=60000",
            "RUST_MOMENTS_DIARY_CRON_SCHEDULER_MAX_ITERATIONS=",
            "PYTHON_MOMENTS_CRON_ENABLED=false",
            "PYTHON_DIARY_CRON_ENABLED=false",
        ),
        "env_examples_expose_worker_drill_build_image_and_explicit_gate_variables": _has_all(
            envs,
            "BLACKBOX_RUST_MOMENTS_DIARY_WORKER_CLAIM_ONCE_BUILD_TARGET=rust-moments-diary-worker-claim-once-runtime",
            "BLACKBOX_RUST_MOMENTS_DIARY_WORKER_DISPOSE_ONCE_BUILD_TARGET=rust-moments-diary-worker-dispose-once-runtime",
            "BLACKBOX_RUST_MOMENTS_DIARY_WORKER_CLAIM_ONCE_IMAGE=chouann/blackbox-rust-moments-diary-worker-claim-once:latest",
            "BLACKBOX_RUST_MOMENTS_DIARY_WORKER_DISPOSE_ONCE_IMAGE=chouann/blackbox-rust-moments-diary-worker-dispose-once:latest",
            "RUST_MOMENTS_DIARY_WORKER_CLAIM_ONCE_ENABLED=false",
            "RUST_MOMENTS_DIARY_WORKER_DISPOSE_ONCE_ENABLED=false",
            "RUST_MOMENTS_DIARY_WORKER_MAX_EXPIRED_REQUEUES=1",
            "PYTHON_MOMENTS_WORKER_ENABLED=false",
            "PYTHON_DIARY_WORKER_ENABLED=false",
        ),
        "env_examples_expose_worker_execution_foundation_build_image_and_explicit_gate_variables": _has_all(
            envs,
            "BLACKBOX_RUST_MOMENTS_DIARY_WORKER_BUILD_TARGET=rust-moments-diary-worker-runtime",
            "BLACKBOX_RUST_MOMENTS_DIARY_WORKER_IMAGE=chouann/blackbox-rust-moments-diary-worker:latest",
            "RUST_MOMENTS_DIARY_WORKER_ENABLED=true",
            "RUST_MOMENTS_DIARY_WORKER_INTERVAL_MS=60000",
            "RUST_MOMENTS_DIARY_WORKER_MAX_ITERATIONS=",
            "RUST_MOMENTS_DIARY_WORKER_MAX_EXPIRED_REQUEUES=1",
            "PYTHON_MOMENTS_WORKER_ENABLED=false",
            "PYTHON_DIARY_WORKER_ENABLED=false",
        ),
        "ci_and_release_publish_each_scheduler_prep_unit": _has_all(
            ci_workflow,
            "- rust-moments-diary-cron-scheduler-preview-runtime",
            "- rust-moments-diary-cron-scheduler-enqueue-once-runtime",
            "- rust-moments-diary-cron-scheduler-duplicate-probe-runtime",
            "- rust-moments-diary-cron-scheduler-runtime",
        )
        and _has_all(
            release_workflow,
            "runtime_target: rust-moments-diary-cron-scheduler-preview-runtime",
            "image_suffix: rust-moments-diary-cron-scheduler-preview",
            "runtime_target: rust-moments-diary-cron-scheduler-enqueue-once-runtime",
            "image_suffix: rust-moments-diary-cron-scheduler-enqueue-once",
            "runtime_target: rust-moments-diary-cron-scheduler-duplicate-probe-runtime",
            "image_suffix: rust-moments-diary-cron-scheduler-duplicate-probe",
            "runtime_target: rust-moments-diary-cron-scheduler-runtime",
            "image_suffix: rust-moments-diary-cron-scheduler",
        ),
        "ci_and_release_publish_each_worker_drill_unit": _has_all(
            ci_workflow,
            "- rust-moments-diary-worker-claim-once-runtime",
            "- rust-moments-diary-worker-dispose-once-runtime",
        )
        and _has_all(
            release_workflow,
            "runtime_target: rust-moments-diary-worker-claim-once-runtime",
            "image_suffix: rust-moments-diary-worker-claim-once",
            "runtime_target: rust-moments-diary-worker-dispose-once-runtime",
            "image_suffix: rust-moments-diary-worker-dispose-once",
        ),
        "ci_and_release_publish_worker_execution_foundation_unit": _has_all(
            ci_workflow,
            "- rust-moments-diary-worker-runtime",
        )
        and _has_all(
            release_workflow,
            "runtime_target: rust-moments-diary-worker-runtime",
            "image_suffix: rust-moments-diary-worker",
        ),
    }
    # Compatibility aliases keep older negative-control tests meaningful while
    # the canonical keys now name both one-shot prep and persistent runtime units.
    checks["dockerfile_exposes_three_one_shot_runtime_targets"] = checks[
        "dockerfile_exposes_scheduler_prep_and_persistent_runtime_targets"
    ]
    checks["compose_exposes_three_one_shot_services_with_cron_gates"] = checks[
        "compose_exposes_scheduler_prep_and_persistent_services_with_cron_gates"
    ]
    return checks


def audit_scheduler_owner_flip_guard(
    content: str, scheduler_domains: str
) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "scheduler_owner_flip_guard_declares_moments_diary_cron_gate": _has_all(
            normalized,
            "pub const SCHEDULER_OWNER_FLIP_GUARD_STOP_LINE: &str =",
            "pub struct SchedulerOwnerFlipGuardInput",
            "pub struct SchedulerOwnerFlipGuardDecision",
            "pub fn evaluate_scheduler_owner_flip_guard(",
            "job_semantics_adr_approved: bool",
            "rust_scheduler_runtime_ready: bool",
            "live_scheduler_uniqueness_proven: bool",
            "python_old_emitter_shutdown_proven: bool",
            "no_dual_scheduler_observed: bool",
            "rollback_behavior_recorded: bool",
            "in_flight_duplicate_policy_recorded: bool",
            "rollback_target_verified: bool",
            "rust_scheduler_owner_flip_allowed: bool",
        )
        and _has_all(
            scheduler_domains,
            "pub const BACKUP_CRON_SCHEDULER_DOMAIN: &str = \"backup_cron\";",
            "pub const MOMENTS_CRON_SCHEDULER_DOMAIN: &str = \"moments_cron\";",
            "pub const DIARY_CRON_SCHEDULER_DOMAIN: &str = \"diary_cron\";",
            "pub const SUPPORTED_SCHEDULER_OWNER_FLIP_DOMAINS: [&str; 3] = [",
        )
        and _has_all(
            normalized,
            "SUPPORTED_SCHEDULER_OWNER_FLIP_DOMAINS.contains(&domain)",
        ),
        "scheduler_owner_flip_guard_stop_line_keeps_moments_diary_nonclaims_explicit": _has_all(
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


def audit_public_handler_prep(
    *,
    diary_router: str,
    diary_public_api_rs: str,
    moments_router: str,
    moments_public_api_rs: str,
    public_api_mod_rs: str,
    nginx_conf: str,
) -> dict[str, bool]:
    normalized_diary_router = _normalize(diary_router)
    normalized_moments_router = _normalize(moments_router)
    return {
        "python_diary_router_remains_public_owner": _has_all(
            normalized_diary_router,
            'router = APIRouter(prefix="/api/v1/diary", tags=["diary"])',
            "async def get_diary_by_date(",
            "async def list_diary_entries(",
            "async def list_diary_dates(",
            "async def trigger_diary_generation(",
            "generate_diary_for_user_character(",
        ),
        "rust_diary_read_sidecar_is_registered_and_guarded": _has_all(
            diary_public_api_rs,
            "pub async fn get_diary_by_date(",
            "pub async fn list_diary_entries(",
            "pub async fn list_diary_dates(",
            "pub async fn generate_diary(",
            "DiaryGenerateRequest",
            "diary_entry_by_date_query",
            "diary_entries_range_query",
            "diary_dates_query",
            "diary_exists_query",
            "diary_interactions_query",
            "insert_diary_entry_query",
            "execute_main_chat_text_runtime",
            "best_effort_vectorize_diary",
            "AT TIME ZONE COALESCE(NULLIF($4, ''), 'UTC')",
            "diary_public_handler_prep_serializes_python_entry_shape",
            "diary_public_handler_prep_keeps_python_range_error",
            "diary_public_handler_prep_calculates_month_end_like_python_monthrange",
            "diary_public_handler_prep_keeps_read_and_generation_query_shapes",
            "diary_public_generation_uses_database_timezone_day_bounds_for_interaction_probe",
            "get_diary_by_date_valid_request_reaches_db_pool_boundary",
            "list_diary_entries_valid_request_reaches_db_pool_boundary",
            "list_diary_dates_valid_request_reaches_db_pool_boundary",
            "generate_diary_valid_request_reaches_db_pool_boundary",
        )
        and _has_all(
            public_api_mod_rs,
            "pub mod diary;",
            '.route("/api/v1/diary", get(diary::get_diary_by_date))',
            '.route("/api/v1/diary/list", get(diary::list_diary_entries))',
            '.route("/api/v1/diary/dates", get(diary::list_diary_dates))',
            '.route("/api/v1/diary/generate", post(diary::generate_diary))',
        )
        and public_api_mod_rs.count("post(diary::") == 1
        and "post(diary::generate_diary)" in public_api_mod_rs
        and "patch(diary::" not in public_api_mod_rs
        and "delete(diary::" not in public_api_mod_rs
        and _has_all(
            nginx_conf,
            "location = /api/v1/diary {",
            "location = /api/v1/diary/list {",
            "location = /api/v1/diary/dates {",
            "location = /api/v1/diary/generate {",
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(GET|OPTIONS)$) {",
            "if ($request_method !~ ^(POST|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
            "location @default_api_upstream {",
            "proxy_pass http://${DEFAULT_API_UPSTREAM};",
        ),
        "python_moments_router_remains_public_owner": _has_all(
            normalized_moments_router,
            'router = APIRouter(prefix="/api/v1/moments", tags=["moments"])',
            "async def get_moments_feed(",
            "async def like_moment(",
            "async def comment_on_moment(",
            "async def list_interactions(",
            "async def trigger_moment_generation(",
            "moment_ai_reply_task.kiq(",
            "publish_moment(",
        ),
        "rust_moments_read_and_like_comment_sidecar_is_registered_and_guarded": _has_all(
            moments_public_api_rs,
            "pub async fn get_moments_feed(",
            "pub async fn list_interactions(",
            "pub async fn like_moment(",
            "pub async fn comment_on_moment(",
            "pub async fn generate_moment(",
            "MomentGenerateRequest",
            "owned_moment_query",
            "moment_interactions_query",
            "user_like_query",
            "delete_like_query",
            "insert_like_query",
            "insert_comment_query",
            "insert_moment_query",
            "validate_comment_content",
            "validate_moment_trigger_type",
            "execute_main_chat_text_runtime",
            "best_effort_vectorize_moment",
            "enrich_moment_rows",
            "moments_public_handler_prep_enriches_feed_like_python",
            "moments_public_handler_prep_rejects_invalid_cursor_like_python",
            "moments_public_handler_prep_keeps_read_and_write_query_shapes_scoped",
            "moments_public_generation_keeps_owned_write_runtime_query_shapes",
            "moments_public_generation_validates_trigger_type_like_python_pattern",
            "get_moments_feed_valid_request_reaches_db_pool_boundary",
            "list_interactions_valid_request_reaches_db_pool_boundary",
            "like_moment_valid_request_reaches_db_pool_boundary",
            "comment_on_moment_valid_request_reaches_db_pool_boundary",
            "generate_moment_valid_request_reaches_db_pool_boundary",
        )
        and _has_all(
            public_api_mod_rs,
            "pub mod moments;",
            '.route("/api/v1/moments/feed", get(moments::get_moments_feed))',
            '.route("/api/v1/moments/generate", post(moments::generate_moment))',
            '"/api/v1/moments/{moment_id}/like"',
            "post(moments::like_moment)",
            '"/api/v1/moments/{moment_id}/comment"',
            "post(moments::comment_on_moment)",
            '"/api/v1/moments/{moment_id}/interactions"',
            "get(moments::list_interactions)",
        )
        and public_api_mod_rs.count("post(moments::") == 3
        and "post(moments::generate_moment)" in public_api_mod_rs
        and "post(moments::like_moment)" in public_api_mod_rs
        and "post(moments::comment_on_moment)" in public_api_mod_rs
        and "patch(moments::" not in public_api_mod_rs
        and "delete(moments::" not in public_api_mod_rs
        and '"/api/v1/moments/{moment_id}/comments"' not in public_api_mod_rs
        and _has_all(
            nginx_conf,
            "location = /api/v1/moments/feed {",
            "location = /api/v1/moments/generate {",
            "location ~ \"^/api/v1/moments/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/like$\" {",
            "location ~ \"^/api/v1/moments/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/comment$\" {",
            "location ~ \"^/api/v1/moments/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/interactions$\" {",
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(GET|OPTIONS)$) {",
            "if ($request_method !~ ^(POST|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
            "location @default_api_upstream {",
            "proxy_pass http://${DEFAULT_API_UPSTREAM};",
        )
    }


def audit_route_owner_manifest(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "route_owner_manifest_keeps_moments_diary_generation_worker_and_cron_python_owned": _has_all(
            normalized,
            "| `/api/v1/moments` social moments API + tasks | Rust-owned public HTTP route-family (gateway exact/regex GET/POST/OPTIONS → Rust; no mounted Python diary/moments rollback target) | production moments public HTTP route-family retirement with cron/TaskIQ/AI-reply residuals | Rust public feed/interactions responses, manual `AIMoment` generation writes, and like/comment `AIMomentInteraction` writes; Python services retain cron generation, TaskIQ moment publish/AI-reply worker execution, and residual runtime ownership | Rust public HTTP manual generation handler; Python services for cron/TaskIQ emitters and AI-reply worker until worker handoff proof | Python TaskIQ scheduler | n/a | n/a |",
            "| `/api/v1/diary` diary API + tasks | Rust-owned public HTTP route-family (gateway exact GET/POST/OPTIONS → Rust; no mounted Python diary/moments rollback target) | production diary public HTTP route-family retirement with cron/TaskIQ residuals | Rust public diary read responses and manual `AIDiaryEntry` generation writes; Python services retain cron generation, TaskIQ diary worker execution, and residual runtime ownership | Rust public HTTP manual generation handler; Python services for cron/TaskIQ emitters until worker handoff proof | Python TaskIQ scheduler | n/a | n/a |",
            "`backend/app/main.py` no longer imports or mounts `moments.router`",
            "`backend/app/main.py` no longer imports or mounts `diary.router`",
            "| full cron runtime | blocked on job semantics ADR and scheduler uniqueness proof |",
            "| moments / diary cron domains | cron and auto-post semantics still Python-owned |",
        ),
    }


def audit_public_route_family_contract(fixture_json: str) -> dict[str, bool]:
    rows = _fixture_rows(fixture_json)
    row = next(
        item
        for item in rows
        if item["route_family"] == "/api/v1/moments + /api/v1/diary"
    )
    row_context = json.dumps(row, sort_keys=True)
    return {
        "moments_diary_row_keeps_hybrid_candidate_write_noncutover_contract": (
            row["phase_f_batch"]
            == "F-F moments/diary public HTTP route-family rollback target retired; cron/worker execution stays Python"
            and _has_all(
                row["phase_gate"],
                "G039 public HTTP route-family rollback-target retirement gate",
                "Phase 2 scheduler/runtime gate remains required before cron generation, TaskIQ moments/diary worker execution, AI-reply worker closeout, or scheduler ownership",
                "Phase 5/Python retirement remains blocked by broad /api, scheduler/runtime, storage/artifact, and remaining Python service ownership",
            )
            and row["readiness_mode"]
            == "public_http_route_family_retired_python_rollback"
            and row["cutover_ready"] is False
            and row["route_owner_approval"]
            == "pending_external_approval_no_broad_owner_movement"
            and row["job_semantics_approval"]
            == "pending_external_approval_no_owner_movement"
            and row["storage_migration_approval"] == "not_applicable_no_storage_surface"
            and row["shadow_review_approval"]
            == "pending_external_approval_no_owner_movement"
        ),
        "moments_diary_row_keeps_python_runtime_scheduler_and_rollback": _has_all(
            row_context,
            "gateway-routed Rust GET/OPTIONS /api/v1/diary, /api/v1/diary/list, /api/v1/diary/dates, POST/OPTIONS /api/v1/diary/generate, /api/v1/moments/feed, GET/OPTIONS /api/v1/moments/{moment_id}/interactions, POST/OPTIONS /api/v1/moments/generate, and POST/OPTIONS /api/v1/moments/{moment_id}/like/comment handlers",
            "no Rust cron generation, TaskIQ worker execution, AI-reply worker closeout, scheduler ownership, or broad route owner",
            "cron auto-generation, TaskIQ worker execution, moment AI-reply worker closeout, and broad location /api/ remain DEFAULT_API_UPSTREAM",
            "Rust public HTTP handlers for manual moments/diary generation; Python services for cron generation",
            '"scheduler_owner": "Python TaskIQ scheduler"',
            "No Python diary/moments route rollback target",
            "gateway-routed Rust diary/moments public HTTP route-family is Rust-owned with no mounted Python diary/moments rollback target",
        ),
        "moments_diary_row_keeps_scheduler_stop_line": _has_all(
            row["stop_line"],
            "Diary/moments public HTTP route-family Python rollback dependency is retired",
            "not cron generation ownership",
            "not TaskIQ moments/diary worker execution",
            "not moments AI-reply worker ownership",
            "not scheduler transfer",
            "not Rust scheduler/cron duplicate-suppression production proof",
            "not broad /api cutover",
            "not Python retirement",
        ),
    }


def audit_phase3_execution_plan(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "phase3_execution_plan_closes_moments_diary_cron_as_python_stop_line": _has_all(
            normalized,
            "**moments/diary cron owner-boundary re-evaluation** is now treated as closed",
            "moments/diary cron boundaries remain explicitly Python-owned",
            "`moment_cron_task` remains a Python `@broker.task(schedule=[{\"cron\": \"* * * * *\"}])` lane",
            "`diary_cron_task` remains a Python `@broker.task(schedule=[{\"cron\": \"* * * * *\"}])` lane",
            "wired directly to the Python broker",
            "no moments cron runtime migration to Rust",
            "no diary cron runtime migration to Rust",
            "no scheduler owner transfer",
            "no auto-post or auto-generation handoff",
        ),
    }


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    direct_index_entry = _normalize(
        _numbered_item_containing(
            content,
            "28b",
            "`audit_backend_rust_moments_diary_cron_owner_truth.py`",
        )
    )
    return {
        "readme_indexes_moments_diary_cron_truth_audit": _has_all(
            direct_index_entry,
            "`audit_backend_rust_moments_diary_cron_owner_truth.py`",
            "`backend/app/services/moments.py`",
            "`backend/app/services/diary.py`",
            "`backend/app/config.py`",
            "`backend/app/taskiq_scheduler.py`",
            "`rust/crates/api-shell/src/moments_diary_cron_schedule.rs`",
            "`rust/crates/api-shell/src/scheduler_owner_flip_guard.rs`",
            "`backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json`",
            "`route-owner-manifest-v0.md`",
            "`phase3-prereq-execution-plan.md`",
            "`/api/v1/moments + /api/v1/diary` public route-family row stays `public_http_route_family_retired_python_rollback` and `cutover_ready=false`",
            "pending route-owner, job-semantics, and shadow-review approvals",
            "so moments/diary cron stays grounded as Python-owned scheduled execution, cron evaluation, and auto-post/auto-generation truth",
            "`PYTHON_MOMENTS_CRON_ENABLED` and `PYTHON_DIARY_CRON_ENABLED` gates providing explicit future old-emitter stop-writing control surfaces",
            "the Rust moments/diary cron schedule plan remaining Phase 2 prep only rather than cron-runtime handoff, scheduler owner transfer, auto-post/auto-generation handoff, or Phase 5 decommission claims",
            "`PYTHON_MOMENTS_WORKER_ENABLED` and `PYTHON_DIARY_WORKER_ENABLED` provide default-on future stop-consuming control surfaces for Python moments publish/AI-reply and diary generation workers without proving worker shutdown",
            "the lease-gated dispatch helper only allows candidate dispatch after an acquired scheduler lease decision",
            "candidate scheduler preview now also materializes Rust worker-message, worker-envelope, reliable-queue message, and reliable-queue enqueue command-shape previews without enqueueing workers, executing workers, or writing moments/diary records",
            "The separate `moments-diary-cron-scheduler-enqueue-once` role remains gated behind `candidate_write` mode, explicit `PYTHON_MOMENTS_CRON_ENABLED=false`, explicit `PYTHON_DIARY_CRON_ENABLED=false`, and explicit `RUST_MOMENTS_DIARY_CRON_ENQUEUE_ENABLED=true`",
            "it enqueues only lease-gated reliable-queue messages to the configured Rust moments/diary queues",
            "does not execute workers, call LLMs, write `AIMoment`/`AIDiaryEntry` rows, prove Python worker or scheduler shutdown, prove no-dual-consumer/no-dual-scheduler production state, transfer scheduler/runtime ownership, broaden `/api`, or retire Python",
            "The scheduler owner-flip guard adds an explicit Phase 2 decision gate for backup/moments/diary cron domains that requires job-semantics approval, live scheduler uniqueness proof, old-emitter shutdown proof, no-dual-scheduler evidence, rollback behavior, in-flight duplicate policy, and Python rollback target verification before any serial scheduler owner flip; it is not production scheduler integration or scheduler handoff proof.",
        )
        and _has_all(
            normalized,
            "`rust/crates/api-shell/src/public_api/diary.rs`",
            "diary public HTTP route-family retirement",
            "manual diary generation now lands on Rust while cron/TaskIQ diary worker ownership, scheduler/cron ownership, broad public `/api`, and Python retirement remain Python-owned or blocked",
            "`rust/crates/api-shell/src/public_api/moments.rs`",
            "moments public HTTP route-family retirement",
            "manual moment generation now lands on Rust while cron moment generation, AI-reply worker ownership, scheduler/cron ownership, broad public `/api`, and Python retirement remain Python-owned or blocked",
        ),
        "readme_keeps_moments_diary_cron_nonclaims_explicit": _has_all(
            normalized,
            "The moments/diary cron owner-boundary truth audit is **not** moments cron runtime migration to Rust",
            "**not** diary cron runtime migration to Rust",
            "**not** scheduler owner transfer",
            "**not** auto-post or auto-generation handoff",
            "**not** moments/diary Python worker shutdown proof",
            "**not** Phase 5 decommission",
            "**not** Python retirement",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(content, "## Moments/diary cron owner-boundary truth audit")
    normalized = _normalize(section)
    return {
        "verification_indexes_moments_diary_cron_truth_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_moments_diary_cron_owner_truth.py --artifacts-dir .omx/artifacts/moments-diary-cron-owner-truth-audit",
            "backend/app/services/moments.py",
            "backend/app/services/diary.py",
            "backend/app/config.py",
            "backend/app/taskiq_scheduler.py",
            "backend/app/routers/diary.py",
            "rust/crates/api-shell/src/public_api/diary.rs",
            "backend/app/routers/moments.py",
            "rust/crates/api-shell/src/public_api/moments.rs",
            "rust/crates/api-shell/src/moments_diary_cron_schedule.rs",
            "rust/crates/api-shell/src/scheduler_owner_flip_guard.rs",
            "backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json",
            "route-owner-manifest-v0.md",
            "phase3-prereq-execution-plan.md",
            "`/api/v1/moments + /api/v1/diary` row remains `readiness_mode=public_http_route_family_retired_python_rollback` and `cutover_ready=false`",
            "pending route-owner, job-semantics, and shadow-review approvals",
            "Rust moments/diary cron schedule plan is Phase 2 prep only",
            "only allows candidate dispatch after an acquired scheduler lease decision",
            "candidate scheduler preview materializes Rust worker-message, worker-envelope, reliable-queue message, and reliable-queue enqueue command-shape previews without enqueueing workers, executing workers, or writing moments/diary records",
            "gated enqueue-once role is candidate_write-only and requires explicit PYTHON_MOMENTS_CRON_ENABLED=false, PYTHON_DIARY_CRON_ENABLED=false, and RUST_MOMENTS_DIARY_CRON_ENQUEUE_ENABLED=true",
            "enqueues only lease-gated reliable-queue messages to the configured Rust moments/diary queues",
            "does not execute workers, call LLMs, write AIMoment/AIDiaryEntry rows, prove Python worker or scheduler shutdown, prove no-dual-consumer/no-dual-scheduler production state, transfer scheduler/runtime ownership, broaden /api, or retire Python",
            "gated duplicate-probe role is candidate_write-only and requires explicit PYTHON_MOMENTS_CRON_ENABLED=false, PYTHON_DIARY_CRON_ENABLED=false, and RUST_MOMENTS_DIARY_CRON_DUPLICATE_PROBE_ENABLED=true",
            "it acquires each Rust moments/diary scheduler lock once and immediately probes the same lock for Redis duplicate suppression without reading candidates, enqueueing workers, calling LLMs, writing AIMoment/AIDiaryEntry rows, proving Python TaskIQ scheduler shutdown, proving no-dual-scheduler production state, transferring scheduler/runtime ownership, broadening /api, or retiring Python",
            "scheduler owner-flip guard requires job-semantics approval, live scheduler uniqueness proof, old-emitter shutdown proof, no-dual-scheduler evidence, rollback behavior, in-flight duplicate policy, and Python rollback target verification before any serial scheduler owner flip",
            "PYTHON_MOMENTS_WORKER_ENABLED",
            "PYTHON_DIARY_WORKER_ENABLED",
        ),
        "verification_keeps_moments_diary_cron_stop_line": _has_all(
            section,
            "it records gateway-routed Rust diary GET/OPTIONS read traffic and POST/OPTIONS manual generation traffic; it is not cron generation or TaskIQ diary worker ownership",
            "it records gateway-routed Rust moments feed/interactions GET/OPTIONS, POST/OPTIONS manual generation, and like/comment POST/OPTIONS traffic; it is not cron generation, TaskIQ moment worker execution, or AI-reply worker ownership",
            "does **not** prove moments cron runtime migration to Rust",
            "it records Rust worker-message, worker-envelope, reliable-queue message, and reliable-queue enqueue command-shape previews only; it does **not** prove worker enqueue or execution",
            "it records gated Rust reliable-queue enqueue-once for moments/diary cron; it does **not** prove worker execution, LLM calls, AIMoment/AIDiaryEntry row writes, Python worker or scheduler shutdown, no-dual-consumer/no-dual-scheduler production state, scheduler/runtime ownership transfer, broad `/api`, or Python retirement",
            "it records gated Rust duplicate-probe for moments/diary cron scheduler locks; it does **not** prove Python TaskIQ scheduler shutdown, no-dual-scheduler production state, scheduler/runtime ownership transfer, broad `/api`, or Python retirement",
            "does **not** prove diary cron runtime migration to Rust",
            "does **not** prove diary cron generation or TaskIQ diary worker handoff",
            "does **not** prove moments cron generation, TaskIQ moment worker execution, or AI-reply worker ownership transfer",
            "does **not** prove scheduler owner transfer",
            "does **not** prove old-emitter shutdown",
            "does **not** prove moments/diary Python worker shutdown",
            "does **not** prove auto-post or auto-generation handoff",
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


def moments_diary_cron_current_summary_gates(
    moments_diary_cron_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not moments_diary_cron_summary:
        return {
            "moments_diary_cron_current_ready": False,
            "moments_candidate_dispatch_current_ready": False,
            "diary_candidate_dispatch_current_ready": False,
            "python_cron_gates_current_ready": False,
            "python_worker_gates_current_ready": False,
            "scheduler_lease_dispatch_plan_current_ready": False,
            "moments_diary_cron_dependency_chain_ready": False,
            "moments_diary_cron_nonclaims_preserved": False,
        }

    moments_dispatch_ready = _evidence_ref_ready(
        moments_diary_cron_summary.get("moments_candidate_dispatch")
    )
    diary_dispatch_ready = _evidence_ref_ready(
        moments_diary_cron_summary.get("diary_candidate_dispatch")
    )
    python_cron_gates_ready = _evidence_ref_ready(
        moments_diary_cron_summary.get("python_cron_gates")
    )
    python_worker_gates_ready = _evidence_ref_ready(
        moments_diary_cron_summary.get("python_worker_gates")
    )
    lease_dispatch_ready = _evidence_ref_ready(
        moments_diary_cron_summary.get("scheduler_lease_dispatch_plan")
    )

    stop_line = moments_diary_cron_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("moments_diary_cron_owner_truth_ready") is True
        and stop_line.get("moments_diary_cron_schedule_ready") is True
        and stop_line.get("scheduler_owner_flip_guard_ready") is True
        and stop_line.get("public_route_family_contract_ready") is True
    )

    non_claims = " ".join(moments_diary_cron_summary.get("non_claims", []))
    nonclaims_preserved = (
        "It does not prove moments cron runtime migration to Rust." in non_claims
        and "It does not prove diary cron runtime migration to Rust." in non_claims
        and "It does not prove scheduler owner transfer." in non_claims
        and "It does not prove auto-post or auto-generation handoff." in non_claims
        and "It does not prove moments/diary Python worker shutdown." in non_claims
        and "It does not prove Phase 5 decommission." in non_claims
        and "It does not prove Python retirement." in non_claims
    )
    current_ready = (
        moments_dispatch_ready
        and diary_dispatch_ready
        and python_cron_gates_ready
        and python_worker_gates_ready
        and lease_dispatch_ready
        and dependency_ready
        and nonclaims_preserved
    )

    return {
        "moments_diary_cron_current_ready": current_ready,
        "moments_candidate_dispatch_current_ready": moments_dispatch_ready,
        "diary_candidate_dispatch_current_ready": diary_dispatch_ready,
        "python_cron_gates_current_ready": python_cron_gates_ready,
        "python_worker_gates_current_ready": python_worker_gates_ready,
        "scheduler_lease_dispatch_plan_current_ready": lease_dispatch_ready,
        "moments_diary_cron_dependency_chain_ready": dependency_ready,
        "moments_diary_cron_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    moments_service: str,
    diary_service: str,
    backend_config: str,
    taskiq_scheduler: str,
    diary_router: str,
    diary_public_api_rs: str,
    moments_router: str,
    moments_public_api_rs: str,
    moments_diary_cron_schedule_rs: str,
    scheduler_domains_rs: str,
    candidate_write_rs: str,
    main_rs: str,
    scheduler_owner_flip_guard: str,
    public_api_mod_rs: str,
    nginx_conf: str,
    route_owner_manifest: str,
    phase3_execution_plan: str,
    backend_rust_readme: str,
    verification_evidence: str,
    public_route_family_fixture: str | None = None,
    moments_diary_cron_summary: dict[str, Any] | None = None,
    dockerfile: str | None = None,
    docker_compose: str | None = None,
    docker_entrypoint: str | None = None,
    makefile: str | None = None,
    env_example: str | None = None,
    env_dev_example: str | None = None,
    ci_workflow: str | None = None,
    release_workflow: str | None = None,
) -> dict[str, Any]:
    moments_checks = audit_moments_service(moments_service)
    diary_checks = audit_diary_service(diary_service)
    backend_config_checks = audit_backend_config(backend_config)
    scheduler_checks = audit_taskiq_scheduler(taskiq_scheduler)
    moments_diary_cron_schedule_checks = audit_moments_diary_cron_schedule_rs(
        moments_diary_cron_schedule_rs, scheduler_domains_rs
    )
    moments_diary_cron_scheduler_preview_checks = (
        audit_moments_diary_cron_scheduler_preview_source(candidate_write_rs, main_rs)
    )
    deploy_unit_checks = audit_moments_diary_cron_deploy_units(
        dockerfile=dockerfile or _read(DOCKERFILE),
        docker_compose=docker_compose or _read(DOCKER_COMPOSE),
        docker_entrypoint=docker_entrypoint or _read(DOCKER_ENTRYPOINT),
        makefile=makefile or _read(MAKEFILE),
        env_example=env_example or _read(ENV_EXAMPLE),
        env_dev_example=env_dev_example or _read(ENV_DEV_EXAMPLE),
        ci_workflow=ci_workflow or _read(CI_WORKFLOW),
        release_workflow=release_workflow or _read(RELEASE_WORKFLOW),
    )
    scheduler_owner_flip_guard_checks = audit_scheduler_owner_flip_guard(
        scheduler_owner_flip_guard, scheduler_domains_rs
    )
    public_handler_checks = audit_public_handler_prep(
        diary_router=diary_router,
        diary_public_api_rs=diary_public_api_rs,
        moments_router=moments_router,
        moments_public_api_rs=moments_public_api_rs,
        public_api_mod_rs=public_api_mod_rs,
        nginx_conf=nginx_conf,
    )
    fixture_checks = audit_public_route_family_contract(
        public_route_family_fixture or _read(PUBLIC_ROUTE_FAMILY_FIXTURE)
    )
    manifest_checks = audit_route_owner_manifest(route_owner_manifest)
    phase3_checks = audit_phase3_execution_plan(phase3_execution_plan)
    readme_checks = audit_readme(backend_rust_readme)
    verification_checks = audit_verification_evidence(verification_evidence)
    moments_diary_cron_current = moments_diary_cron_current_summary_gates(
        moments_diary_cron_summary
    )

    stop_line = {
        "moments_service_ready": all(moments_checks.values()),
        "diary_service_ready": all(diary_checks.values()),
        "backend_config_ready": all(backend_config_checks.values()),
        "taskiq_scheduler_ready": all(scheduler_checks.values()),
        "moments_diary_cron_schedule_ready": all(
            moments_diary_cron_schedule_checks.values()
        ),
        "moments_diary_cron_scheduler_preview_ready": all(
            moments_diary_cron_scheduler_preview_checks.values()
        ),
        "moments_diary_cron_scheduler_preview_traceability_ready": moments_diary_cron_scheduler_preview_checks[
            "preview_role_keeps_schedule_key_traceability"
        ],
        "moments_diary_cron_deploy_units_ready": all(deploy_unit_checks.values()),
        "scheduler_owner_flip_guard_ready": all(
            scheduler_owner_flip_guard_checks.values()
        ),
        "public_handler_prep_ready": all(public_handler_checks.values()),
        "public_route_family_contract_ready": all(fixture_checks.values()),
        "route_owner_manifest_ready": all(manifest_checks.values()),
        "phase3_execution_plan_ready": all(phase3_checks.values()),
        "backend_rust_readme_ready": all(readme_checks.values()),
        "verification_evidence_ready": all(verification_checks.values()),
    }
    stop_line["moments_diary_cron_owner_truth_ready"] = all(stop_line.values())

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "moments_diary_cron_owner_truth_ready" and not ok
    ]
    if stop_line["moments_diary_cron_owner_truth_ready"]:
        conclusion = (
            "Moments/diary cron owner-boundary truth is explicit and executable "
            "across the Python cron tasks, TaskIQ scheduler wiring, gateway-routed Rust "
            "diary/moments read and moments like/comment registration, Rust moments/diary cron schedule "
            "prep plan, candidate scheduler preview, enqueue-once, and duplicate-probe roles, scheduler owner-flip guard, public route-family matrix row, route-owner manifest, Phase 3 "
            "stop-line, README index, and verification map. The repo keeps public "
            "manual HTTP generation is Rust-routed while cron generation, TaskIQ worker execution, AI-reply worker traffic, cron evaluation, "
            "auto-post/auto-generation semantics, and scheduler ownership on Python "
            "while default-on Python moments/diary cron gates provide future "
            "old-emitter stop-writing control surfaces, and "
            "default-on Python moments/diary worker gates provide future "
            "stop-consuming control surfaces without proving worker shutdown, "
            "moments_diary_cron_schedule.rs can only materialize candidate "
            "dispatch inputs plus scheduler lease input, and the lease-gated "
            "dispatch helper only allows candidate dispatch after an acquired "
            "scheduler lease decision. The candidate preview role can read "
            "candidate user/character pairs and acquire Rust scheduler leases "
            "only when both Python cron gates are explicitly disabled, but it "
            "returns previews plus Rust worker-message, worker-envelope, "
            "reliable-queue message, and reliable-queue enqueue command-shape "
            "previews without enqueueing workers, executing workers, or writing "
            "moments/diary records. The enqueue-once role requires candidate_write "
            "mode, explicit Python moments/diary cron disablement, and an explicit "
            "Rust enqueue gate before enqueueing only lease-gated reliable-queue "
            "messages to the configured Rust moments/diary queues; it does not "
            "execute workers, call LLMs, write AIMoment/AIDiaryEntry rows, prove "
            "Python worker or scheduler shutdown, prove no-dual-consumer/no-dual-scheduler "
            "production state, transfer scheduler/runtime ownership, broaden /api, "
            "or retire Python. The duplicate-probe role requires candidate_write "
            "mode, explicit Python moments/diary cron disablement, and an explicit "
            "Rust duplicate-probe gate before acquiring each Rust moments/diary "
            "scheduler lock once and immediately probing the same lock for Redis "
            "duplicate suppression; it does not read candidates, enqueue workers, "
            "call LLMs, write AIMoment/AIDiaryEntry rows, prove Python TaskIQ "
            "scheduler shutdown, prove no-dual-scheduler production state, "
            "transfer scheduler/runtime ownership, broaden /api, or retire Python. "
            "The scheduler owner-flip guard requires "
            "job-semantics approval, live scheduler uniqueness proof, "
            "old-emitter shutdown proof, no-dual-scheduler evidence, rollback "
            "behavior, in-flight duplicate policy, and Python rollback target "
            "verification before any serial scheduler owner flip; any production scheduler owner flip remains out "
            "of scope. "
            "The Rust moments/diary cron scheduler-preview summary now "
            "also carries explicit moments/diary schedule-key traceability so the "
            "lease keys are visible in emitted evidence instead of only being "
            "implicit in helper reconstruction. The three one-shot moments/diary cron scheduler "
            "roles now also have independently buildable/deployable one-shot Rust "
            "runtime units, compose services, entrypoint cases, Make run targets, "
            "env build/image variables, and CI/release publication targets. The persistent "
            "moments-diary-cron-scheduler runtime unit now also has a Rust runtime target, "
            "compose service, entrypoint case, Make target, env build/image variables, "
            "explicit RUST_MOMENTS_DIARY_CRON_SCHEDULER_ENABLED gate, interval control, "
            "and max-iteration control while repeatedly invoking enqueue-once only after "
            "candidate_write mode and explicit Python cron disablement. These deploy units "
            "are runtime-unit readiness evidence only and do not prove old-emitter "
            "shutdown, no-dual-scheduler production state, scheduler/runtime "
            "handoff, worker execution handoff, storage/artifact handoff, Phase 5 decommission, or Python "
            "retirement."
        )
    else:
        conclusion = (
            "Moments/diary cron owner-boundary truth still drifts across repo-facing "
            "artifacts: " + ", ".join(failing_checks) + "."
        )

    return {
        "files": {
            "moments_service": display_path(MOMENTS_SERVICE),
            "diary_service": display_path(DIARY_SERVICE),
            "backend_config": display_path(BACKEND_CONFIG),
            "taskiq_scheduler": display_path(TASKIQ_SCHEDULER),
            "diary_router": display_path(DIARY_ROUTER),
            "diary_public_api_rs": display_path(DIARY_PUBLIC_API_RS),
            "moments_router": display_path(MOMENTS_ROUTER),
            "moments_public_api_rs": display_path(MOMENTS_PUBLIC_API_RS),
            "moments_diary_cron_schedule_rs": display_path(
                MOMENTS_DIARY_CRON_SCHEDULE_RS
            ),
            "scheduler_domains_rs": display_path(SCHEDULER_DOMAINS_RS),
            "candidate_write_rs": display_path(CANDIDATE_WRITE_RS),
            "main_rs": display_path(MAIN_RS),
            "scheduler_owner_flip_guard": display_path(SCHEDULER_OWNER_FLIP_GUARD),
            "public_api_mod_rs": display_path(PUBLIC_API_MOD_RS),
            "nginx_conf": display_path(NGINX_CONF),
            "public_route_family_fixture": display_path(PUBLIC_ROUTE_FAMILY_FIXTURE),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "phase3_execution_plan": display_path(PHASE3_EXECUTION_PLAN),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "moments_diary_cron_owner_current_summary": display_path(
                MOMENTS_DIARY_CRON_OWNER_CURRENT_SUMMARY
            ),
        },
        "checks": {
            "moments_service": moments_checks,
            "diary_service": diary_checks,
            "backend_config": backend_config_checks,
            "taskiq_scheduler": scheduler_checks,
            "moments_diary_cron_schedule_rs": moments_diary_cron_schedule_checks,
            "moments_diary_cron_scheduler_preview": moments_diary_cron_scheduler_preview_checks,
            "moments_diary_cron_deploy_units": deploy_unit_checks,
            "scheduler_owner_flip_guard": scheduler_owner_flip_guard_checks,
            "public_handler_prep": public_handler_checks,
            "public_route_family_contract": fixture_checks,
            "route_owner_manifest": manifest_checks,
            "phase3_execution_plan": phase3_checks,
            "backend_rust_readme": readme_checks,
            "verification_evidence": verification_checks,
            "moments_diary_cron_current": moments_diary_cron_current,
        },
        "moments_diary_cron_current": moments_diary_cron_current,
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether moments/diary cron owner-boundary truth stays explicit "
            "and non-overclaiming across repo-facing artifacts."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        moments_service=_read(MOMENTS_SERVICE),
        diary_service=_read(DIARY_SERVICE),
        backend_config=_read(BACKEND_CONFIG),
        taskiq_scheduler=_read(TASKIQ_SCHEDULER),
        diary_router=_read(DIARY_ROUTER),
        diary_public_api_rs=_read(DIARY_PUBLIC_API_RS),
        moments_router=_read(MOMENTS_ROUTER),
        moments_public_api_rs=_read(MOMENTS_PUBLIC_API_RS),
        moments_diary_cron_schedule_rs=_read(MOMENTS_DIARY_CRON_SCHEDULE_RS),
        scheduler_domains_rs=_read(SCHEDULER_DOMAINS_RS),
        candidate_write_rs=_read(CANDIDATE_WRITE_RS),
        main_rs=_read(MAIN_RS),
        scheduler_owner_flip_guard=_read(SCHEDULER_OWNER_FLIP_GUARD),
        public_api_mod_rs=_read(PUBLIC_API_MOD_RS),
        nginx_conf=_read(NGINX_CONF),
        public_route_family_fixture=_read(PUBLIC_ROUTE_FAMILY_FIXTURE),
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
        phase3_execution_plan=_read(PHASE3_EXECUTION_PLAN),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        moments_diary_cron_summary=_read_json_if_exists(
            MOMENTS_DIARY_CRON_OWNER_CURRENT_SUMMARY
        ),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[moments-diary-cron-owner-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["moments_diary_cron_owner_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
