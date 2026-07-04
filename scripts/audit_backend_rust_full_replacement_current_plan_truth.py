#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
CURRENT_PLAN = (
    REPO_ROOT
    / ".omx/plans/backend-rust-full-replacement-remaining-rust-first-plan-20260604.md"
)
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
PHASE5_BLOCKERS = (
    REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
)
PHASE_E_BOARD = (
    REPO_ROOT
    / "docs/backend-rust/phase-e-storage-artifact-handoff-execution-board-20260411.md"
)
NGINX_CONF = REPO_ROOT / "nginx.conf"
DOCKER_ENTRYPOINT = REPO_ROOT / "docker-entrypoint.sh"
DOCKER_COMPOSE = REPO_ROOT / "docker-compose.yml"
PYTHON_MAIN = REPO_ROOT / "backend/app/main.py"
TASKIQ_BROKER = REPO_ROOT / "backend/app/taskiq_broker.py"
TASKIQ_SCHEDULER = REPO_ROOT / "backend/app/taskiq_scheduler.py"
RUST_CARGO = REPO_ROOT / "rust/Cargo.toml"
RUST_API_MAIN = REPO_ROOT / "rust/crates/api-shell/src/main.rs"
RUST_API_APP = REPO_ROOT / "rust/crates/api-shell/src/app.rs"
BROAD_PUBLIC_API_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_broad_public_api_blocker_truth.py"
)
BROAD_API_READINESS_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_broad_api_readiness_gate_truth.py"
)
PHASE5_COMPLETION_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_phase5_completion_readiness_truth.py"
)
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
FULL_REPLACEMENT_CURRENT_PLAN_SUMMARY = (
    REPO_ROOT
    / ".omx/artifacts/full-replacement-current-plan-current/summary.json"
)
PHASE5_COMPLETION_CURRENT_PARTIAL_PROGRESS_SUMMARY = (
    REPO_ROOT
    / ".omx/artifacts"
    / "phase5-completion-after-phase-e-g-blocker-fields-v3"
    / "summary.json"
)
BROAD_API_READINESS_CURRENT_PARTIAL_PROGRESS_SUMMARY = (
    REPO_ROOT
    / ".omx/artifacts"
    / "broad-api-readiness-after-broad-public-blocker-fields-v4"
    / "broad-api-readiness-gate-truth-summary.json"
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
        / f"backend-full-rust-current-plan-truth-{now_utc_compact()}"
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


def audit_current_plan(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    evidence = _normalize(_section(content, "## 2. Live Evidence Snapshot — 2026-06-07"))
    p3 = _normalize(_section(content, "### P3 — Broad `/api` Rust-default bake and rollback proof"))
    acceptance = _normalize(_section(content, "## 6. Acceptance Criteria for the Remaining Plan"))
    immediate = _normalize(
        _section(content, "## 8. Immediate Next Slice")
    )
    return {
        "plan_is_current_execution_plan_not_completion_claim": _has_all(
            normalized,
            "Status: current execution plan",
            "Build the production backend in Rust, move owners to Rust with explicit evidence, and let Python progressively leave production",
            "Do not add new Python production logic",
            "Treating broad public `/api` Rust-default ingress as Phase 5 decommission",
            "storage/runtime handoff, or Python retirement",
            "Claiming helper parity, candidate-write prep, guard routes, or direct sidecar route registration as owner transfer.",
        ),
        "evidence_map_anchors_current_rust_default_and_residual_blockers": _has_all(
            evidence,
            "Current Phase 5 readiness audits report `phase5_completion_truth_ready=true`",
            "`broad_public_api_cutover_ready=true`",
            "`runtime_scheduler_handoff_ready=true`",
            "`storage_artifact_handoff_ready=false`",
            "`approval_review_closure_ready=false`",
            "`python_retirement_ready=false`",
            "Python TaskIQ files remain rollback/reference and historical evidence only",
            "storage_artifact_handoff_current_ready=false",
            "Retirement is blocked by current repo truth",
        ),
        "p3_keeps_rust_default_bake_separate_from_retirement": _has_all(
            p3,
            "Broad public ingress already defaults to Rust through `DEFAULT_API_UPSTREAM`",
            "explicit override remains the rollback knob during bake",
            "Keep rendered gateway broad `/api/` default on Rust",
            "does not hide residual Python runtime/storage ownership",
            "Verify Python receives zero normal production ingress during bake",
        ),
        "acceptance_keeps_python_retirement_behind_owner_proof": _has_all(
            acceptance,
            "Rust owns storage/artifact creation, serving/discovery, cleanup, and rollback discoverability.",
            "Rendered broad `/api` routes to Rust.",
            "Python receives no normal production ingress, does not run production worker/scheduler roles, and is not a hidden producer/consumer.",
            "Rust-only production profile starts and passes health/e2e/storage/job/scheduler/rollback-after-retirement checks.",
            "Final Python-retirement audit reports no production blockers.",
        ),
        "immediate_work_stays_in_safe_lanes": _has_all(
            immediate,
            "Start with one implementation-first P1-C acceleration slice, not another audit-only slice.",
            "`upload_media_generated_image`",
            "`restore_artifact`",
            "do not attempt a global cleanup-handoff claim in the same slice",
            "must not modify Python production logic",
            "must not claim route-family owner transfer",
            "must not claim runtime/scheduler handoff until live broker/scheduler/worker evidence exists",
        ),
    }


def audit_repo_truth_sources(
    *,
    route_owner_manifest: str,
    phase5_blockers: str,
    phase_e_board: str,
    nginx_conf: str,
    docker_entrypoint: str,
    docker_compose: str,
    python_main: str,
    taskiq_broker: str,
    taskiq_scheduler: str,
    rust_cargo: str,
    rust_api_main: str,
    rust_api_app: str,
) -> dict[str, bool]:
    manifest = _normalize(route_owner_manifest)
    blockers = _normalize(phase5_blockers)
    phase_e = _normalize(phase_e_board)
    nginx = _normalize(nginx_conf)
    entrypoint = _normalize(docker_entrypoint)
    py_main = _normalize(python_main)
    broker = _normalize(taskiq_broker)
    scheduler = _normalize(taskiq_scheduler)
    cargo = _normalize(rust_cargo)
    api_main = _normalize(rust_api_main)
    api_app = _normalize(rust_api_app)
    return {
        "manifest_keeps_schema_default_and_current_rust_exceptions": _has_all(
            manifest,
            "Until a domain is explicitly approved for migration:",
            "- traffic owner = Python",
            "- DB write owner = Python",
            "- job emitter owner = Python",
            "- scheduler owner = Python",
            "- storage/artifact owner = Python",
            "- rollback target = Python",
            "broader public `/api/` remains on `DEFAULT_API_UPSTREAM` via `location /api/`",
            "public /api/v1/data backup/export/restore/import/read ingress routes are exact Rust exceptions",
            "Restore/import runtime closeout residuals are not migrated just because public /api/v1/data ingress is no longer mounted in Python FastAPI",
            "This does not transfer backup/data residuals, restore/import closeout, scheduler/runtime ownership, storage/artifact ownership, approval/review closure, or Python retirement.",
        ),
        "phase5_blockers_keep_completion_blocked": _has_all(
            blockers,
            "Broad public `/api` route ownership now defaults to Rust",
            "DEFAULT_API_UPSTREAM now defaults to Rust",
            "Broad public `/api` ingress no longer blocks Phase 5",
            "Auth route-family Python rollback dependency is retired",
            "Runtime/scheduler ownership is source-bound Rust default",
            "Runtime/scheduler handoff no longer blocks Phase 5 readiness",
            "Storage / artifact ownership still remains Python",
            "Approval and shadow-review gates remain open",
            "Python retirement is still blocked by active Python ownership in storage/artifact surfaces plus production-path grep, rollback, migration-history, and Rust-only production verification gates.",
            "Python retirement is also still blocked by open approval/review gates",
        ),
        "phase_e_board_keeps_storage_handoff_incomplete": _has_all(
            phase_e,
            "把 uploads / exports / backups / restores / cleanup authority 从 Python 迁到 Rust。",
            "storage/artifact owner 仍未切",
            "restore worker/runtime",
            "storage/artifact owner handoff",
            "Owner-switch proof（不存在）",
            "Post-handoff cleanup rollback drill artifact（不存在）",
        ),
        "gateway_default_is_rust_with_explicit_override_and_route_exceptions": _has_all(
            nginx,
            "env DEFAULT_API_UPSTREAM;",
            "proxy_pass http://${DEFAULT_API_UPSTREAM};",
            "proxy_pass http://${AUTH_API_UPSTREAM};",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        ),
        "entrypoint_default_api_upstream_defaults_to_rust": _has_all(
            entrypoint,
            'default_api_upstream="blackbox-rust-api:${RUST_API_PORT:-8080}"',
            'export DEFAULT_API_UPSTREAM="${DEFAULT_API_UPSTREAM:-$default_api_upstream}"',
            'export AUTH_API_UPSTREAM="${AUTH_API_UPSTREAM:-$RUST_API_UPSTREAM}"',
            'export BACKUP_READ_API_UPSTREAM="${BACKUP_READ_API_UPSTREAM:-$RUST_API_UPSTREAM}"',
        ),
        "compose_keeps_python_runtime_units_and_gateway_default": _has_all(
            docker_compose,
            "\n  blackbox-api:\n",
            "\n  blackbox-worker:\n",
            "\n  blackbox-scheduler:\n",
            "\n  blackbox-rust-api:\n",
            "\n  blackbox-rust-export-worker:\n",
            "\n  blackbox-rust-backup-worker:\n",
            "\n  blackbox-rust-maintenance-worker:\n",
            "      BLACKBOX_RUNTIME_ROLE: api\n",
            "      BLACKBOX_RUNTIME_ROLE: worker\n",
            "      BLACKBOX_RUNTIME_ROLE: scheduler\n",
            "      DEFAULT_API_UPSTREAM: ${DEFAULT_API_UPSTREAM:-blackbox-rust-api:${RUST_API_PORT:-8080}}",
        ),
        "python_app_unmounted_but_taskiq_reference_files_remain": not _has_all(
            py_main,
            "app.include_router(auth.router)",
            "app.include_router(backup.router)",
            "app.include_router(conversations.router)",
            "app.include_router(memory.router)",
            "app.include_router(error_reports.router)",
        )
        and _has_all(py_main, 'app = FastAPI(title="BlackBox API", version="1.0.0")')
        and _has_all(
            broker,
            "broker = ListQueueBroker(url=settings.REDIS_URL)",
            "import app.services.diary",
            "import app.services.moments",
            "import app.services.backup",
            "import app.services.memory_rebuild",
        )
        and _has_all(
            scheduler,
            "scheduler = TaskiqScheduler(",
            "sources=[LabelScheduleSource(broker)]",
        ),
        "rust_foundation_exists_but_contract_default_is_not_global_write_owner": _has_all(
            cargo,
            '"crates/runtime-kernel"',
            '"crates/auth"',
            '"crates/provider-gateway"',
            '"crates/memory-rag"',
            '"crates/api-shell"',
            '"crates/chat-shadow"',
        )
        and _has_all(
            api_main,
            'Some("memory-writeback-worker")',
            'Some("memory-rebuild-worker")',
            'Some("export-worker")',
            'Some("backup-worker")',
            "let app = build_router(app_state);",
        )
        and _has_all(
            api_app,
            'write_owner: "python"',
            "production_write_allowed: false",
            "pub db_pool: Option<sqlx::PgPool>",
            "pub redis_client: Option<redis::Client>",
        ),
    }


def audit_existing_audits(
    *,
    broad_public_api_audit: str,
    broad_api_readiness_audit: str,
    phase5_completion_audit: str,
) -> dict[str, bool]:
    broad = _normalize(broad_public_api_audit)
    readiness = _normalize(broad_api_readiness_audit)
    phase5 = _normalize(phase5_completion_audit)
    return {
        "broad_public_api_audit_exposes_phase_f_readiness_matrix": _has_all(
            broad,
            "def phase_f_readiness() -> dict[str, Any]:",
            '"phase_f_broad_cutover_ready": True',
            '"leader_only_f3_cutover_allowed_now": True',
            '"current_default_public_api_owner": "Rust via DEFAULT_API_UPSTREAM"',
            "HYBRID_PUBLIC_ROUTE_EXCEPTIONS",
            "REMAINING_PUBLIC_PYTHON_ROUTE_FAMILIES",
        ),
        "broad_api_readiness_audit_exposes_bounded_partial_progress_context": _has_all(
            readiness,
            "def broad_public_api_blocker_current_partial_progress_from_summary(",
            '"gateway_default_cutover_ready": False',
            '"broad_api_readiness_gate_truth_ready": False',
            '"broad_api_cutover_ready": False',
            '"route_family_owner_transfer_ready": False',
            '"python_retirement_ready": False',
            '"broad_public_api_blocker_current_partial_progress_summary": display_path(',
            '"broad_public_api_blocker_current_partial_progress": (',
            '"gateway_default_rust_ingress_nonclaim_ready": _ready(gateway_default)',
            '"broad_api_cutover_ready": False',
            '"route_family_owner_transfer_ready": False',
        ),
        "phase5_completion_audit_keeps_truth_ready_separate_from_completion_ready": _has_all(
            phase5,
            'stop_line["phase5_completion_truth_ready"] = all(stop_line.values())',
            '"phase5_completion_ready": all(readiness.values())',
            '"broad_public_api_cutover_ready"',
            '"runtime_scheduler_handoff_ready"',
            '"storage_artifact_handoff_ready"',
            '"python_retirement_ready"',
        ),
    }


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    return {
        "readme_indexes_current_plan_truth_audit": _has_all(
            execution_addendum,
            "39a. `audit_backend_rust_full_replacement_current_plan_truth.py` now audits",
            "`audit_backend_rust_full_replacement_current_plan_truth.py`",
            "`audit_backend_rust_broad_api_readiness_gate_truth.py`",
            "`backend-rust-full-replacement-remaining-rust-first-plan-20260604.md`",
            "`route-owner-manifest-v0.md`",
            "`phase5-decommission-blockers-20260329.md`",
            "`phase-e-storage-artifact-handoff-execution-board-20260411.md`",
            "broad public `/api` Rust-default ingress",
            "not Phase 5 decommission",
            "`broad_api_readiness_current_partial_progress`",
            "`broad_api_readiness_gate_truth_ready=true`",
            "`default_public_ingress_ready=true`",
            "`broad_api_cutover_still_blocked=true`",
            "`route_family_owner_transfer_still_blocked=true`",
            "`phase_f_broad_cutover_ready=true`",
            "`leader_only_f3_cutover_allowed_now=true`",
            "`full_replacement_current_plan_partial_progress`",
            "`phase5_completion_truth_ready=true`",
            "storage_artifact_partial_progress",
            "restore_artifact_partial_prerequisites_ready=true",
            "public ingress truth only",
            "bounded storage/route-family/Python-retirement context only",
        ),
        "readme_keeps_current_plan_nonclaims_explicit": _has_all(
            normalized,
            "The full replacement current-plan truth audit is **not** proof that broad public `/api` ingress is enough for Phase 5 completion",
            "**not** storage/artifact ownership handoff",
            "**not** runtime/scheduler handoff",
            "**not** Phase 5 decommission",
            "**not** Python retirement",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(content, "## Full replacement current-plan truth audit")
    normalized = _normalize(section)
    return {
        "verification_indexes_current_plan_truth_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_full_replacement_current_plan_truth.py --artifacts-dir .omx/artifacts/full-replacement-current-plan-truth-audit",
            "backend-rust-full-replacement-remaining-rust-first-plan-20260604.md",
            "route-owner-manifest-v0.md",
            "phase5-decommission-blockers-20260329.md",
            "phase-e-storage-artifact-handoff-execution-board-20260411.md",
            "nginx.conf",
            "docker-entrypoint.sh",
            "docker-compose.yml",
            "backend/app/main.py",
            "backend/app/taskiq_broker.py",
            "backend/app/taskiq_scheduler.py",
            "audit_backend_rust_broad_api_readiness_gate_truth.py",
            "rust/Cargo.toml",
            "rust/crates/api-shell/src/main.rs",
            "rust/crates/api-shell/src/app.rs",
            "broad_api_readiness_current_partial_progress",
            "broad_api_readiness_gate_truth_ready=true",
            "default_public_ingress_ready=true",
            "broad_api_cutover_still_blocked=true",
            "route_family_owner_transfer_still_blocked=true",
            "phase_f_broad_cutover_ready=true",
            "leader_only_f3_cutover_allowed_now=true",
            "full_replacement_current_plan_partial_progress",
            "phase5_completion_truth_ready=true",
            "storage_artifact_partial_progress",
            "restore_artifact_partial_prerequisites_ready=true",
            "public ingress truth only",
            "bounded storage/route-family/Python-retirement context only",
        ),
        "verification_keeps_current_plan_stop_line": _has_all(
            section,
            "does **not** prove broad public `/api` ingress is enough for Phase 5 completion",
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove runtime/scheduler handoff",
            "does **not** prove route-family migration completion",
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


def broad_api_readiness_current_partial_progress_from_summary(
    broad_api_readiness_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not isinstance(broad_api_readiness_summary, dict):
        return {
            "broad_api_readiness_current_partial_progress_ready": False,
            "broad_api_readiness_gate_truth_ready": False,
            "broad_api_cutover_current_ready": False,
            "default_public_ingress_ready": False,
            "broad_public_api_blocker_current_partial_progress_ready": False,
            "broad_public_api_blocker_truth_ready": False,
            "p0_p3_status_current_partial_progress_ready": False,
            "p0_p3_status_truth_ready": False,
            "phase5_blocker_current_partial_progress_ready": False,
            "phase5_blocker_truth_ready": False,
            "phase5_completion_still_blocked": False,
            "storage_artifact_partial_progress_ready": False,
            "storage_artifact_handoff_still_blocked": False,
            "broad_api_cutover_still_blocked": False,
            "route_family_owner_transfer_still_blocked": False,
            "python_retirement_still_blocked": False,
            "safe_current_lane_still_bounded_prep": False,
            "remaining_flow_plan_still_approval_first_only": False,
            "phase_e_g_gap_closure_still_blocked": False,
            "phase_f_broad_cutover_ready": False,
            "leader_only_f3_cutover_allowed_now": False,
        }

    stop_line = broad_api_readiness_summary.get("stop_line")
    if not isinstance(stop_line, dict):
        stop_line = {}
    current = broad_api_readiness_summary.get("broad_api_cutover_current")
    if not isinstance(current, dict):
        current = {}
    progress = broad_api_readiness_summary.get(
        "broad_public_api_blocker_current_partial_progress"
    )
    if not isinstance(progress, dict):
        progress = {}

    broad_api_readiness_gate_truth_ready = (
        stop_line.get("broad_api_readiness_gate_truth_ready") is True
    )
    broad_api_cutover_current_ready = (
        current.get("broad_api_cutover_current_ready") is True
    )
    default_public_ingress_ready = (
        stop_line.get("gateway_default_rust_ingress_nonclaim_ready") is True
        and current.get("gateway_default_cutover_ready") is True
    )
    broad_public_api_blocker_current_partial_progress_ready = (
        progress.get("broad_public_api_blocker_current_partial_progress_ready")
        is True
    )
    broad_public_api_blocker_truth_ready = (
        progress.get("broad_public_api_blocker_truth_ready") is True
    )
    p0_p3_status_current_partial_progress_ready = (
        progress.get("p0_p3_status_current_partial_progress_ready") is True
    )
    p0_p3_status_truth_ready = progress.get("p0_p3_status_truth_ready") is True
    phase5_blocker_current_partial_progress_ready = (
        progress.get("phase5_blocker_current_partial_progress_ready") is True
    )
    phase5_blocker_truth_ready = (
        progress.get("phase5_blocker_truth_ready") is True
    )
    phase5_completion_still_blocked = (
        progress.get("phase5_completion_still_blocked") is True
    )
    storage_artifact_partial_progress_ready = (
        progress.get("storage_artifact_partial_progress_ready") is True
    )
    storage_artifact_handoff_still_blocked = (
        progress.get("storage_artifact_handoff_still_blocked") is True
    )
    broad_api_cutover_still_blocked = (
        stop_line.get("broad_api_cutover_ready") is False
        and broad_api_cutover_current_ready is False
    )
    route_family_owner_transfer_still_blocked = (
        stop_line.get("route_family_owner_transfer_ready") is False
        and current.get("all_route_families_owner_transfer_ready") is False
    )
    python_retirement_still_blocked = (
        stop_line.get("python_retirement_ready") is False
    )
    safe_current_lane_still_bounded_prep = (
        broad_api_readiness_gate_truth_ready
        and default_public_ingress_ready
        and broad_api_cutover_still_blocked
        and route_family_owner_transfer_still_blocked
        and python_retirement_still_blocked
    )
    remaining_flow_plan_still_approval_first_only = (
        progress.get("remaining_flow_plan_still_approval_first_only") is True
    )
    phase_e_g_gap_closure_still_blocked = (
        progress.get("phase_e_g_gap_closure_still_blocked") is True
    )
    phase_f_broad_cutover_ready = default_public_ingress_ready
    leader_only_f3_cutover_allowed_now = default_public_ingress_ready

    partial_progress_ready = (
        broad_api_readiness_gate_truth_ready
        and not broad_api_cutover_current_ready
        and default_public_ingress_ready
        and broad_api_cutover_still_blocked
        and route_family_owner_transfer_still_blocked
        and python_retirement_still_blocked
        and safe_current_lane_still_bounded_prep
        and phase_f_broad_cutover_ready
        and leader_only_f3_cutover_allowed_now
    )
    return {
        "broad_api_readiness_current_partial_progress_ready": (
            partial_progress_ready
        ),
        "broad_api_readiness_gate_truth_ready": (
            broad_api_readiness_gate_truth_ready
        ),
        "broad_api_cutover_current_ready": broad_api_cutover_current_ready,
        "default_public_ingress_ready": default_public_ingress_ready,
        "broad_public_api_blocker_current_partial_progress_ready": (
            broad_public_api_blocker_current_partial_progress_ready
        ),
        "broad_public_api_blocker_truth_ready": (
            broad_public_api_blocker_truth_ready
        ),
        "p0_p3_status_current_partial_progress_ready": (
            p0_p3_status_current_partial_progress_ready
        ),
        "p0_p3_status_truth_ready": p0_p3_status_truth_ready,
        "phase5_blocker_current_partial_progress_ready": (
            phase5_blocker_current_partial_progress_ready
        ),
        "phase5_blocker_truth_ready": phase5_blocker_truth_ready,
        "phase5_completion_still_blocked": phase5_completion_still_blocked,
        "storage_artifact_partial_progress_ready": (
            storage_artifact_partial_progress_ready
        ),
        "storage_artifact_handoff_still_blocked": (
            storage_artifact_handoff_still_blocked
        ),
        "broad_api_cutover_still_blocked": broad_api_cutover_still_blocked,
        "route_family_owner_transfer_still_blocked": (
            route_family_owner_transfer_still_blocked
        ),
        "python_retirement_still_blocked": python_retirement_still_blocked,
        "safe_current_lane_still_bounded_prep": (
            safe_current_lane_still_bounded_prep
        ),
        "remaining_flow_plan_still_approval_first_only": (
            remaining_flow_plan_still_approval_first_only
        ),
        "phase_e_g_gap_closure_still_blocked": (
            phase_e_g_gap_closure_still_blocked
        ),
        "phase_f_broad_cutover_ready": phase_f_broad_cutover_ready,
        "leader_only_f3_cutover_allowed_now": leader_only_f3_cutover_allowed_now,
    }


def full_replacement_current_plan_gates(
    current_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not current_summary:
        return {
            "full_replacement_plan_current_evidence_ready": False,
            "phase0_truth_freeze_evidence_ready": False,
            "runtime_storage_route_prep_evidence_ready": False,
            "broad_api_stop_line_evidence_ready": False,
            "python_retirement_stop_line_evidence_ready": False,
            "full_replacement_plan_dependency_chain_ready": False,
            "full_replacement_plan_nonclaims_preserved": False,
        }

    phase0_ready = _evidence_ref_ready(
        current_summary.get("phase0_truth_freeze_evidence")
    )
    prep_ready = _evidence_ref_ready(
        current_summary.get("runtime_storage_route_prep_evidence")
    )
    broad_api_stop_ready = _evidence_ref_ready(
        current_summary.get("broad_api_stop_line_evidence")
    )
    python_retirement_stop_ready = _evidence_ref_ready(
        current_summary.get("python_retirement_stop_line_evidence")
    )

    stop_line = current_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("full_replacement_current_plan_truth_ready") is True
        and stop_line.get("public_route_family_matrix_truth_ready") is True
        and stop_line.get("storage_artifact_blocker_truth_ready") is True
        and stop_line.get("phase5_completion_truth_ready") is True
        and stop_line.get("broad_public_api_cutover_ready") is True
        and stop_line.get("python_retirement_ready") is False
    )

    non_claims = " ".join(current_summary.get("non_claims", []))
    nonclaims_preserved = (
        "not broad public `/api` ingress is enough for Phase 5 completion" in non_claims
        and "not storage/artifact ownership handoff" in non_claims
        and "not runtime/scheduler handoff" in non_claims
        and "not route-family migration completion" in non_claims
        and "not Phase 5 decommission" in non_claims
        and "not Python retirement" in non_claims
    )
    current_ready = (
        phase0_ready
        and prep_ready
        and broad_api_stop_ready
        and python_retirement_stop_ready
        and dependency_ready
        and nonclaims_preserved
    )

    return {
        "full_replacement_plan_current_evidence_ready": current_ready,
        "phase0_truth_freeze_evidence_ready": phase0_ready,
        "runtime_storage_route_prep_evidence_ready": prep_ready,
        "broad_api_stop_line_evidence_ready": broad_api_stop_ready,
        "python_retirement_stop_line_evidence_ready": python_retirement_stop_ready,
        "full_replacement_plan_dependency_chain_ready": dependency_ready,
        "full_replacement_plan_nonclaims_preserved": nonclaims_preserved,
    }


def storage_artifact_partial_progress_from_phase5(
    phase5_completion_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not isinstance(phase5_completion_summary, dict):
        return {
            "storage_artifact_partial_progress_ready": False,
            "restore_artifact_partial_prerequisites_ready": False,
            "storage_artifact_handoff_still_blocked": False,
            "broad_public_api_cutover_still_blocked": False,
            "default_public_ingress_ready": False,
            "python_retirement_still_blocked": False,
        }

    progress = phase5_completion_summary.get("storage_artifact_partial_progress")
    if not isinstance(progress, dict):
        progress = {}
    readiness = phase5_completion_summary.get("readiness")
    if not isinstance(readiness, dict):
        readiness = {}

    partial_ready = (
        progress.get("storage_artifact_partial_progress_ready") is True
        and progress.get("restore_artifact_partial_prerequisites_ready") is True
        and progress.get("storage_artifact_handoff_still_blocked") is True
    )
    return {
        "storage_artifact_partial_progress_ready": partial_ready,
        "restore_artifact_partial_prerequisites_ready": (
            progress.get("restore_artifact_partial_prerequisites_ready") is True
        ),
        "storage_artifact_handoff_still_blocked": (
            progress.get("storage_artifact_handoff_still_blocked") is True
        ),
        "broad_public_api_cutover_still_blocked": (
            readiness.get("broad_public_api_cutover_ready") is False
        ),
        "default_public_ingress_ready": (
            readiness.get("broad_public_api_cutover_ready") is True
        ),
        "python_retirement_still_blocked": (
            readiness.get("python_retirement_ready") is False
        ),
    }


def full_replacement_current_plan_partial_progress_from_phase5(
    phase5_completion_summary: dict[str, Any] | None,
    *,
    full_replacement_current_plan_truth_ready: bool,
    broad_api_readiness_current_partial_progress: dict[str, bool],
) -> dict[str, bool]:
    if not isinstance(phase5_completion_summary, dict):
        return {
            "full_replacement_current_plan_partial_progress_ready": False,
            "full_replacement_current_plan_truth_ready": (
                full_replacement_current_plan_truth_ready
            ),
            "broad_api_readiness_current_partial_progress_ready": False,
            "broad_api_readiness_gate_truth_ready": False,
            "phase5_completion_truth_ready": False,
            "phase_e_g_current_partial_progress_ready": False,
            "phase_e_g_gap_truth_ready": False,
            "remaining_flow_plan_current_partial_progress_ready": False,
            "remaining_flow_plan_truth_ready": False,
            "storage_artifact_partial_progress_ready": False,
            "storage_artifact_handoff_still_blocked": False,
            "broad_public_api_cutover_still_blocked": False,
            "default_public_ingress_ready": False,
            "broad_api_cutover_still_blocked": False,
            "route_family_owner_transfer_still_blocked": False,
            "python_retirement_still_blocked": False,
            "safe_current_lane_still_bounded_prep": False,
            "remaining_flow_plan_still_approval_first_only": False,
            "phase_e_g_gap_closure_still_blocked": False,
            "phase_f_broad_cutover_ready": False,
            "leader_only_f3_cutover_allowed_now": False,
        }

    stop_line = phase5_completion_summary.get("stop_line")
    if not isinstance(stop_line, dict):
        stop_line = {}
    progress = phase5_completion_summary.get("phase_e_g_current_partial_progress")
    if not isinstance(progress, dict):
        progress = {}
    storage_progress = phase5_completion_summary.get("storage_artifact_partial_progress")
    if not isinstance(storage_progress, dict):
        storage_progress = {}
    readiness = phase5_completion_summary.get("readiness")
    if not isinstance(readiness, dict):
        readiness = {}
    broad_api_progress = broad_api_readiness_current_partial_progress
    if not isinstance(broad_api_progress, dict):
        broad_api_progress = {}

    broad_api_readiness_current_partial_progress_ready = (
        broad_api_progress.get("broad_api_readiness_current_partial_progress_ready")
        is True
    )
    broad_api_readiness_gate_truth_ready = (
        broad_api_progress.get("broad_api_readiness_gate_truth_ready") is True
    )
    phase5_completion_truth_ready = (
        stop_line.get("phase5_completion_truth_ready") is True
    )
    phase_e_g_current_partial_progress_ready = (
        progress.get("phase_e_g_current_partial_progress_ready") is True
    )
    phase_e_g_gap_truth_ready = progress.get("phase_e_g_gap_truth_ready") is True
    remaining_flow_plan_current_partial_progress_ready = (
        progress.get("remaining_flow_plan_current_partial_progress_ready") is True
    )
    remaining_flow_plan_truth_ready = (
        progress.get("remaining_flow_plan_truth_ready") is True
    )
    storage_artifact_partial_progress_ready = (
        storage_progress.get("storage_artifact_partial_progress_ready") is True
        and broad_api_progress.get("storage_artifact_partial_progress_ready") is True
    )
    storage_artifact_handoff_still_blocked = (
        storage_progress.get("storage_artifact_handoff_still_blocked") is True
        and readiness.get("storage_artifact_handoff_ready") is False
    )
    broad_public_api_cutover_still_blocked = (
        progress.get("broad_public_api_cutover_still_blocked") is True
        and readiness.get("broad_public_api_cutover_ready") is False
    )
    default_public_ingress_ready = (
        readiness.get("broad_public_api_cutover_ready") is True
        and broad_api_progress.get("default_public_ingress_ready") is True
    )
    broad_api_cutover_still_blocked = (
        broad_api_progress.get("broad_api_cutover_still_blocked") is True
    )
    route_family_owner_transfer_still_blocked = (
        broad_api_progress.get("route_family_owner_transfer_still_blocked") is True
    )
    python_retirement_still_blocked = (
        readiness.get("python_retirement_ready") is False
        and broad_api_progress.get("python_retirement_still_blocked") is True
    )
    safe_current_lane_still_bounded_prep = (
        progress.get("safe_current_lane_still_bounded_prep") is True
        and broad_api_progress.get("safe_current_lane_still_bounded_prep") is True
    )
    remaining_flow_plan_still_approval_first_only = (
        progress.get("remaining_flow_plan_still_approval_first_only") is True
        and broad_api_progress.get("remaining_flow_plan_still_approval_first_only")
        is True
    )
    phase_e_g_gap_closure_still_blocked = (
        progress.get("phase_e_g_gap_closure_still_blocked") is True
        and broad_api_progress.get("phase_e_g_gap_closure_still_blocked") is True
    )
    phase_f_broad_cutover_ready = (
        broad_api_progress.get("phase_f_broad_cutover_ready") is True
    )
    leader_only_f3_cutover_allowed_now = (
        broad_api_progress.get("leader_only_f3_cutover_allowed_now") is True
    )

    partial_progress_ready = (
        full_replacement_current_plan_truth_ready
        and broad_api_readiness_current_partial_progress_ready
        and broad_api_readiness_gate_truth_ready
        and phase5_completion_truth_ready
        and phase_e_g_current_partial_progress_ready
        and phase_e_g_gap_truth_ready
        and remaining_flow_plan_current_partial_progress_ready
        and remaining_flow_plan_truth_ready
        and storage_artifact_partial_progress_ready
        and storage_artifact_handoff_still_blocked
        and default_public_ingress_ready
        and broad_api_cutover_still_blocked
        and route_family_owner_transfer_still_blocked
        and python_retirement_still_blocked
        and safe_current_lane_still_bounded_prep
        and remaining_flow_plan_still_approval_first_only
        and phase_e_g_gap_closure_still_blocked
        and phase_f_broad_cutover_ready
        and leader_only_f3_cutover_allowed_now
    )
    return {
        "full_replacement_current_plan_partial_progress_ready": (
            partial_progress_ready
        ),
        "full_replacement_current_plan_truth_ready": (
            full_replacement_current_plan_truth_ready
        ),
        "broad_api_readiness_current_partial_progress_ready": (
            broad_api_readiness_current_partial_progress_ready
        ),
        "broad_api_readiness_gate_truth_ready": (
            broad_api_readiness_gate_truth_ready
        ),
        "phase5_completion_truth_ready": phase5_completion_truth_ready,
        "phase_e_g_current_partial_progress_ready": (
            phase_e_g_current_partial_progress_ready
        ),
        "phase_e_g_gap_truth_ready": phase_e_g_gap_truth_ready,
        "remaining_flow_plan_current_partial_progress_ready": (
            remaining_flow_plan_current_partial_progress_ready
        ),
        "remaining_flow_plan_truth_ready": remaining_flow_plan_truth_ready,
        "storage_artifact_partial_progress_ready": (
            storage_artifact_partial_progress_ready
        ),
        "storage_artifact_handoff_still_blocked": (
            storage_artifact_handoff_still_blocked
        ),
        "broad_public_api_cutover_still_blocked": (
            broad_public_api_cutover_still_blocked
        ),
        "default_public_ingress_ready": default_public_ingress_ready,
        "broad_api_cutover_still_blocked": broad_api_cutover_still_blocked,
        "route_family_owner_transfer_still_blocked": (
            route_family_owner_transfer_still_blocked
        ),
        "python_retirement_still_blocked": python_retirement_still_blocked,
        "safe_current_lane_still_bounded_prep": (
            safe_current_lane_still_bounded_prep
        ),
        "remaining_flow_plan_still_approval_first_only": (
            remaining_flow_plan_still_approval_first_only
        ),
        "phase_e_g_gap_closure_still_blocked": (
            phase_e_g_gap_closure_still_blocked
        ),
        "phase_f_broad_cutover_ready": phase_f_broad_cutover_ready,
        "leader_only_f3_cutover_allowed_now": leader_only_f3_cutover_allowed_now,
    }


def build_summary(
    *,
    current_plan: str,
    route_owner_manifest: str,
    phase5_blockers: str,
    phase_e_board: str,
    nginx_conf: str,
    docker_entrypoint: str,
    docker_compose: str,
    python_main: str,
    taskiq_broker: str,
    taskiq_scheduler: str,
    rust_cargo: str,
    rust_api_main: str,
    rust_api_app: str,
    broad_public_api_audit: str,
    broad_api_readiness_audit: str,
    phase5_completion_audit: str,
    backend_rust_readme: str,
    verification_evidence: str,
    current_plan_summary: dict[str, Any] | None = None,
    broad_api_readiness_summary: dict[str, Any] | None = None,
    phase5_completion_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    plan_checks = audit_current_plan(current_plan)
    repo_checks = audit_repo_truth_sources(
        route_owner_manifest=route_owner_manifest,
        phase5_blockers=phase5_blockers,
        phase_e_board=phase_e_board,
        nginx_conf=nginx_conf,
        docker_entrypoint=docker_entrypoint,
        docker_compose=docker_compose,
        python_main=python_main,
        taskiq_broker=taskiq_broker,
        taskiq_scheduler=taskiq_scheduler,
        rust_cargo=rust_cargo,
        rust_api_main=rust_api_main,
        rust_api_app=rust_api_app,
    )
    existing_audits = audit_existing_audits(
        broad_public_api_audit=broad_public_api_audit,
        broad_api_readiness_audit=broad_api_readiness_audit,
        phase5_completion_audit=phase5_completion_audit,
    )
    readme_checks = audit_readme(backend_rust_readme)
    verification_checks = audit_verification_evidence(verification_evidence)
    current_plan_gates = full_replacement_current_plan_gates(current_plan_summary)
    broad_api_readiness_current_partial_progress = (
        broad_api_readiness_current_partial_progress_from_summary(
            broad_api_readiness_summary
        )
    )
    storage_artifact_partial_progress = (
        storage_artifact_partial_progress_from_phase5(phase5_completion_summary)
    )

    stop_line = {
        "current_plan_ready": all(plan_checks.values()),
        "repo_truth_ready": all(repo_checks.values()),
        "existing_audits_ready": all(existing_audits.values()),
        "readme_ready": all(readme_checks.values()),
        "verification_evidence_ready": all(verification_checks.values()),
    }
    stop_line["full_replacement_current_plan_truth_ready"] = all(stop_line.values())
    full_replacement_current_plan_partial_progress = (
        full_replacement_current_plan_partial_progress_from_phase5(
            phase5_completion_summary,
            full_replacement_current_plan_truth_ready=stop_line[
                "full_replacement_current_plan_truth_ready"
            ],
            broad_api_readiness_current_partial_progress=(
                broad_api_readiness_current_partial_progress
            ),
        )
    )

    failing = [
        name
        for name, ok in stop_line.items()
        if name != "full_replacement_current_plan_truth_ready" and not ok
    ]
    if stop_line["full_replacement_current_plan_truth_ready"]:
        conclusion = (
            "Full replacement current-plan truth is explicit and executable: the "
            "2026-06-04 execution plan is grounded in the current Rust-default "
            "public ingress, explicit DEFAULT_API_UPSTREAM rollback knob, Python "
            "TaskIQ rollback/reference residuals, Phase E storage/artifact blockers, "
            "and Phase 5/Python-retirement stop-lines. The safe current lane remains "
            "bounded storage/artifact owner proof and approval closure, not Phase 5 "
            "decommission or Python retirement."
        )
    else:
        conclusion = (
            "Full replacement current-plan truth still drifts across repo-facing "
            "artifacts: " + ", ".join(failing) + "."
        )

    return {
        "files": {
            "current_plan": display_path(CURRENT_PLAN),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "phase5_blockers": display_path(PHASE5_BLOCKERS),
            "phase_e_board": display_path(PHASE_E_BOARD),
            "nginx_conf": display_path(NGINX_CONF),
            "docker_entrypoint": display_path(DOCKER_ENTRYPOINT),
            "docker_compose": display_path(DOCKER_COMPOSE),
            "python_main": display_path(PYTHON_MAIN),
            "taskiq_broker": display_path(TASKIQ_BROKER),
            "taskiq_scheduler": display_path(TASKIQ_SCHEDULER),
            "rust_cargo": display_path(RUST_CARGO),
            "rust_api_main": display_path(RUST_API_MAIN),
            "rust_api_app": display_path(RUST_API_APP),
            "broad_public_api_audit": display_path(BROAD_PUBLIC_API_AUDIT),
            "broad_api_readiness_audit": display_path(BROAD_API_READINESS_AUDIT),
            "phase5_completion_audit": display_path(PHASE5_COMPLETION_AUDIT),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "full_replacement_current_plan_summary": display_path(
                FULL_REPLACEMENT_CURRENT_PLAN_SUMMARY
            ),
            "broad_api_readiness_current_partial_progress_summary": display_path(
                BROAD_API_READINESS_CURRENT_PARTIAL_PROGRESS_SUMMARY
            ),
            "phase5_completion_current_partial_progress_summary": display_path(
                PHASE5_COMPLETION_CURRENT_PARTIAL_PROGRESS_SUMMARY
            ),
        },
        "checks": {
            "current_plan": plan_checks,
            "repo_truth": repo_checks,
            "existing_audits": existing_audits,
            "readme": readme_checks,
            "verification_evidence": verification_checks,
            "full_replacement_current_plan": current_plan_gates,
            "broad_api_readiness_current_partial_progress": (
                broad_api_readiness_current_partial_progress
            ),
            "full_replacement_current_plan_partial_progress": (
                full_replacement_current_plan_partial_progress
            ),
            "storage_artifact_partial_progress": storage_artifact_partial_progress,
        },
        "full_replacement_current_plan": current_plan_gates,
        "broad_api_readiness_current_partial_progress": (
            broad_api_readiness_current_partial_progress
        ),
        "full_replacement_current_plan_partial_progress": (
            full_replacement_current_plan_partial_progress
        ),
        "storage_artifact_partial_progress": storage_artifact_partial_progress,
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether the backend full-Rust replacement current plan remains "
            "grounded in repo truth and does not authorize premature broad /api cutover."
        )
    )
    parser.add_argument(
        "--artifacts-dir", type=Path, help="Optional artifact directory path."
    )
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        current_plan=_read(CURRENT_PLAN),
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
        phase5_blockers=_read(PHASE5_BLOCKERS),
        phase_e_board=_read(PHASE_E_BOARD),
        nginx_conf=_read(NGINX_CONF),
        docker_entrypoint=_read(DOCKER_ENTRYPOINT),
        docker_compose=_read(DOCKER_COMPOSE),
        python_main=_read(PYTHON_MAIN),
        taskiq_broker=_read(TASKIQ_BROKER),
        taskiq_scheduler=_read(TASKIQ_SCHEDULER),
        rust_cargo=_read(RUST_CARGO),
        rust_api_main=_read(RUST_API_MAIN),
        rust_api_app=_read(RUST_API_APP),
        broad_public_api_audit=_read(BROAD_PUBLIC_API_AUDIT),
        broad_api_readiness_audit=_read(BROAD_API_READINESS_AUDIT),
        phase5_completion_audit=_read(PHASE5_COMPLETION_AUDIT),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        current_plan_summary=_read_json_if_exists(
            FULL_REPLACEMENT_CURRENT_PLAN_SUMMARY
        ),
        broad_api_readiness_summary=_read_json_if_exists(
            BROAD_API_READINESS_CURRENT_PARTIAL_PROGRESS_SUMMARY
        ),
        phase5_completion_summary=_read_json_if_exists(
            PHASE5_COMPLETION_CURRENT_PARTIAL_PROGRESS_SUMMARY
        ),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[full-replacement-current-plan-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["full_replacement_current_plan_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
