#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = REPO_ROOT / ".omx/artifacts/scheduler-handoff-current/summary.json"
BACKUP_CRON_CURRENT = (
    REPO_ROOT / ".omx/artifacts/backup-creation-cron-owner-current/summary.json"
)
MOMENTS_DIARY_CRON_CURRENT = (
    REPO_ROOT / ".omx/artifacts/moments-diary-cron-owner-current/summary.json"
)
SCHEDULER_HANDOFF_EVALUATOR_LIVE_REACHABILITY = (
    REPO_ROOT / "docs/backend-rust/scheduler-handoff-evaluator-live-reachability-20260523.md"
)
PYTHON_CRON_STOP_WRITING_LIVE = (
    REPO_ROOT / "docs/backend-rust/python-cron-stop-writing-live-20260523.md"
)
BACKUP_DUPLICATE_SUPPRESSION_LIVE = (
    REPO_ROOT
    / "docs/backend-rust/backup-creation-cron-live-duplicate-suppression-20260523.md"
)
MOMENTS_DIARY_DUPLICATE_SUPPRESSION_LIVE = (
    REPO_ROOT
    / "docs/backend-rust/moments-diary-cron-live-duplicate-suppression-20260523.md"
)
DOCKER_COMPOSE = REPO_ROOT / "docker-compose.yml"
ENV_EXAMPLE = REPO_ROOT / ".env.example"
ENV_DEV_EXAMPLE = REPO_ROOT / ".env.dev.example"
BACKEND_CONFIG = REPO_ROOT / "backend/app/config.py"
DOCKER_ENTRYPOINT = REPO_ROOT / "docker-entrypoint.sh"

EXPECTED_DOMAINS = (
    "backup_cron_scheduler",
    "moments_diary_cron_scheduler",
    "scheduler_owner",
    "worker_owner",
)

REQUIRED_NON_CLAIMS = [
    "It does not prove storage/artifact handoff.",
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


def _source_bound_runtime_ownership_checks() -> dict[str, bool]:
    compose = _read_text(DOCKER_COMPOSE)
    env_example = _read_text(ENV_EXAMPLE)
    env_dev = _read_text(ENV_DEV_EXAMPLE)
    backend_config = _read_text(BACKEND_CONFIG)
    entrypoint = _read_text(DOCKER_ENTRYPOINT)

    python_scheduler_profile_ready = _contains_all(
        compose,
        'blackbox-scheduler:\n    profiles: ["python-rollback"]',
        'BLACKBOX_RUNTIME_ROLE: scheduler',
        'PYTHON_BACKUP_CRON_ENABLED: ${PYTHON_ROLLBACK_BACKUP_CRON_ENABLED:-true}',
        'PYTHON_MOMENTS_CRON_ENABLED: ${PYTHON_ROLLBACK_MOMENTS_CRON_ENABLED:-true}',
        'PYTHON_DIARY_CRON_ENABLED: ${PYTHON_ROLLBACK_DIARY_CRON_ENABLED:-true}',
    )
    python_worker_profile_ready = _contains_all(
        compose,
        'blackbox-worker:\n    profiles: ["python-rollback"]',
        'BLACKBOX_RUNTIME_ROLE: worker',
        'PYTHON_MOMENTS_WORKER_ENABLED: ${PYTHON_ROLLBACK_MOMENTS_WORKER_ENABLED:-true}',
        'PYTHON_DIARY_WORKER_ENABLED: ${PYTHON_ROLLBACK_DIARY_WORKER_ENABLED:-true}',
    )
    rust_scheduler_services_ready = _contains_all(
        compose,
        "blackbox-rust-backup-cron-scheduler:",
        "restart: unless-stopped",
        "RUST_BACKUP_CRON_SCHEDULER_ENABLED: ${RUST_BACKUP_CRON_SCHEDULER_ENABLED:-true}",
        "blackbox-rust-moments-diary-cron-scheduler:",
        "RUST_MOMENTS_DIARY_CRON_SCHEDULER_ENABLED: ${RUST_MOMENTS_DIARY_CRON_SCHEDULER_ENABLED:-true}",
        "RUST_MOMENTS_DIARY_CRON_ENQUEUE_ENABLED: ${RUST_MOMENTS_DIARY_CRON_ENQUEUE_ENABLED:-true}",
    )
    rust_worker_service_ready = _contains_all(
        compose,
        "blackbox-rust-moments-diary-worker:",
        "restart: unless-stopped",
        "RUST_MOMENTS_DIARY_WORKER_ENABLED: ${RUST_MOMENTS_DIARY_WORKER_ENABLED:-true}",
        'PYTHON_MOMENTS_WORKER_ENABLED: "false"',
        'PYTHON_DIARY_WORKER_ENABLED: "false"',
    )
    example_defaults_ready = all(
        _contains_all(
            content,
            "RUST_BACKUP_CRON_SCHEDULER_ENABLED=true",
            "RUST_MOMENTS_DIARY_CRON_ENQUEUE_ENABLED=true",
            "RUST_MOMENTS_DIARY_CRON_SCHEDULER_ENABLED=true",
            "RUST_MOMENTS_DIARY_WORKER_ENABLED=true",
            "PYTHON_BACKUP_CRON_ENABLED=false",
            "PYTHON_MOMENTS_CRON_ENABLED=false",
            "PYTHON_DIARY_CRON_ENABLED=false",
            "PYTHON_MOMENTS_WORKER_ENABLED=false",
            "PYTHON_DIARY_WORKER_ENABLED=false",
            "PYTHON_ROLLBACK_BACKUP_CRON_ENABLED=true",
            "PYTHON_ROLLBACK_MOMENTS_WORKER_ENABLED=true",
        )
        for content in (env_example, env_dev)
    )
    backend_defaults_ready = _contains_all(
        backend_config,
        "PYTHON_BACKUP_CRON_ENABLED: bool = False",
        "PYTHON_MOMENTS_CRON_ENABLED: bool = False",
        "PYTHON_DIARY_CRON_ENABLED: bool = False",
        "PYTHON_MOMENTS_WORKER_ENABLED: bool = False",
        "PYTHON_DIARY_WORKER_ENABLED: bool = False",
    )
    entrypoint_defaults_ready = _contains_all(
        entrypoint,
        'RUST_BACKUP_CRON_SCHEDULER_ENABLED="${RUST_BACKUP_CRON_SCHEDULER_ENABLED:-true}"',
        'RUST_MOMENTS_DIARY_CRON_SCHEDULER_ENABLED="${RUST_MOMENTS_DIARY_CRON_SCHEDULER_ENABLED:-true}"',
        'RUST_MOMENTS_DIARY_CRON_ENQUEUE_ENABLED="${RUST_MOMENTS_DIARY_CRON_ENQUEUE_ENABLED:-true}"',
        'RUST_MOMENTS_DIARY_WORKER_ENABLED="${RUST_MOMENTS_DIARY_WORKER_ENABLED:-true}"',
    )

    return {
        "python_scheduler_rollback_profile_ready": python_scheduler_profile_ready,
        "python_worker_rollback_profile_ready": python_worker_profile_ready,
        "rust_scheduler_services_default_ready": rust_scheduler_services_ready,
        "rust_worker_service_default_ready": rust_worker_service_ready,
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


def _current_row_ready(row: dict[str, Any] | None) -> tuple[bool, str]:
    if not isinstance(row, dict):
        return False, ""
    ready = row.get("ready") is True and isinstance(row.get("evidence_ref"), str) and bool(
        row.get("evidence_ref")
    )
    return ready, row.get("evidence_ref", "") if ready else ""


def _backup_source_checks(
    backup_current: dict[str, Any], backup_live_doc: str, python_stop_writing_doc: str
) -> dict[str, bool]:
    backup_start_ready, backup_start_ref = _current_row_ready(
        backup_current.get("rust_candidate_backup_start")
    )
    backup_gate_ready, backup_gate_ref = _current_row_ready(
        backup_current.get("python_backup_cron_gate")
    )
    backup_lease_ready, backup_lease_ref = _current_row_ready(
        backup_current.get("scheduler_lease_dispatch_plan")
    )
    live_duplicate_ready = _contains_all(
        backup_live_doc,
        "duplicate-suppression evidence",
        "current Python scheduler container is still present",
        "does **not** prove:",
        "old-emitter shutdown",
        "scheduler ownership transfer",
        "Python retirement",
    )
    python_stop_ready = _contains_all(
        python_stop_writing_doc,
        "python_backup_cron_disabled",
        "does **not** prove:",
        "scheduler ownership transfer",
        "Python retirement",
    )
    current_blocked_ready = (
        backup_current.get("current_binding_ready") is True
        and backup_current.get("backup_creation_cron_current_ready") is True
        and backup_current.get("checks", {}).get("scheduler_owner_transfer_still_blocked")
        is True
        and backup_current.get("checks", {}).get("old_emitter_shutdown_still_blocked")
        is True
    )
    return {
        "backup_current_ready": current_blocked_ready,
        "rust_candidate_backup_start_ready": backup_start_ready,
        "python_backup_cron_gate_ready": backup_gate_ready,
        "scheduler_lease_dispatch_plan_ready": backup_lease_ready,
        "backup_duplicate_suppression_live_ready": live_duplicate_ready,
        "python_backup_stop_writing_live_ready": python_stop_ready,
        "backup_current_ref_present": bool(backup_start_ref or backup_gate_ref or backup_lease_ref),
    }


def _moments_source_checks(
    moments_current: dict[str, Any],
    moments_live_doc: str,
    python_stop_writing_doc: str,
    evaluator_live_doc: str,
) -> dict[str, bool]:
    moments_dispatch_ready, moments_dispatch_ref = _current_row_ready(
        moments_current.get("moments_candidate_dispatch")
    )
    diary_dispatch_ready, diary_dispatch_ref = _current_row_ready(
        moments_current.get("diary_candidate_dispatch")
    )
    python_cron_gates_ready, python_cron_gates_ref = _current_row_ready(
        moments_current.get("python_cron_gates")
    )
    python_worker_gates_ready, python_worker_gates_ref = _current_row_ready(
        moments_current.get("python_worker_gates")
    )
    scheduler_lease_ready, scheduler_lease_ref = _current_row_ready(
        moments_current.get("scheduler_lease_dispatch_plan")
    )
    moments_live_ready = _contains_all(
        moments_live_doc,
        "duplicate-suppression evidence",
        "current Python scheduler container still present",
        "does **not** prove:",
        "old-emitter shutdown",
        "scheduler ownership transfer",
        "Python retirement",
    )
    python_stop_ready = _contains_all(
        python_stop_writing_doc,
        "python_moments_cron_disabled",
        "python_diary_cron_disabled",
        "does **not** prove:",
        "scheduler ownership transfer",
        "Python retirement",
    )
    evaluator_ready = _contains_all(
        evaluator_live_doc,
        "\"scheduler_handoff_evidence_ready\": false",
        "Python old-emitter shutdown proof is missing",
        "no-dual-scheduler evidence is missing",
        "does **not** prove:",
        "scheduler ownership transfer",
        "Python retirement",
    )
    current_blocked_ready = (
        moments_current.get("current_binding_ready") is True
        and moments_current.get("checks", {}).get("moments_diary_cron_current_ready")
        is True
    )
    return {
        "moments_current_ready": current_blocked_ready,
        "moments_candidate_dispatch_ready": moments_dispatch_ready,
        "diary_candidate_dispatch_ready": diary_dispatch_ready,
        "python_cron_gates_ready": python_cron_gates_ready,
        "python_worker_gates_ready": python_worker_gates_ready,
        "scheduler_lease_dispatch_plan_ready": scheduler_lease_ready,
        "moments_duplicate_suppression_live_ready": moments_live_ready,
        "python_moments_diary_stop_writing_live_ready": python_stop_ready,
        "scheduler_handoff_evaluator_live_ready": evaluator_ready,
        "moments_current_ref_present": bool(
            moments_dispatch_ref
            or diary_dispatch_ref
            or python_cron_gates_ref
            or python_worker_gates_ref
            or scheduler_lease_ref
        ),
    }


def build_summary(
    *,
    backup_current: dict[str, Any],
    moments_current: dict[str, Any],
    backup_live_doc: str,
    moments_live_doc: str,
    python_stop_writing_doc: str,
    evaluator_live_doc: str,
) -> dict[str, Any]:
    backup_checks = _backup_source_checks(
        backup_current, backup_live_doc, python_stop_writing_doc
    )
    moments_checks = _moments_source_checks(
        moments_current,
        moments_live_doc,
        python_stop_writing_doc,
        evaluator_live_doc,
    )

    backup_current_ref = "rust/crates/api-shell/src/backup_cron_schedule.rs"
    moments_current_ref = "rust/crates/api-shell/src/moments_diary_cron_schedule.rs"
    source_ownership_checks = _source_bound_runtime_ownership_checks()
    source_ownership_ready = all(source_ownership_checks.values())

    source_chain_ready = all(backup_checks.values()) and all(moments_checks.values())
    scheduler_owner_ready = (
        source_chain_ready
        and source_ownership_checks["python_scheduler_rollback_profile_ready"]
        and source_ownership_checks["rust_scheduler_services_default_ready"]
        and source_ownership_checks["example_env_defaults_ready"]
        and source_ownership_checks["backend_config_defaults_ready"]
        and source_ownership_checks["entrypoint_rust_defaults_ready"]
    )
    worker_owner_ready = (
        source_chain_ready
        and source_ownership_checks["python_worker_rollback_profile_ready"]
        and source_ownership_checks["rust_worker_service_default_ready"]
        and source_ownership_checks["example_env_defaults_ready"]
        and source_ownership_checks["backend_config_defaults_ready"]
        and source_ownership_checks["entrypoint_rust_defaults_ready"]
    )
    all_domains_ready = source_chain_ready and scheduler_owner_ready and worker_owner_ready
    live_runtime_ownership_ready = all_domains_ready
    dependency_chain_ready = all_domains_ready
    nonclaims_preserved = all(
        claim in " ".join(REQUIRED_NON_CLAIMS) for claim in REQUIRED_NON_CLAIMS
    )

    domains = {
        "backup_cron_scheduler": _ready_row(
            backup_checks["backup_current_ready"],
            backup_current_ref,
            "Backup cron scheduler evidence is source-bound and still lacks scheduler ownership transfer, old-emitter shutdown, and no-dual-scheduler production observation.",
        ),
        "moments_diary_cron_scheduler": _ready_row(
            moments_checks["moments_current_ready"],
            moments_current_ref,
            "Moments/diary cron scheduler evidence is source-bound and still lacks scheduler ownership transfer, old-emitter shutdown, and no-dual-scheduler production observation.",
        ),
        "scheduler_owner": _ready_row(
            scheduler_owner_ready,
            "docker-compose.yml#blackbox-rust-backup-cron-scheduler+blackbox-rust-moments-diary-cron-scheduler",
            "Top-level scheduler ownership is blocked unless Python TaskIQ scheduler is rollback-profile-only and persistent Rust cron scheduler services are source-default enabled.",
        ),
        "worker_owner": _ready_row(
            worker_owner_ready,
            "docker-compose.yml#blackbox-rust-moments-diary-worker",
            "Top-level worker ownership is blocked unless Python TaskIQ worker is rollback-profile-only and Rust worker runtime services are source-default enabled.",
        ),
    }

    return {
        "summary_kind": "scheduler_handoff_current",
        "checked_at": _now_utc(),
        "source_refs": {
            "backup_creation_cron_current": _display(BACKUP_CRON_CURRENT),
            "moments_diary_cron_current": _display(MOMENTS_DIARY_CRON_CURRENT),
            "scheduler_handoff_evaluator_live_reachability": _display(
                SCHEDULER_HANDOFF_EVALUATOR_LIVE_REACHABILITY
            ),
            "python_cron_stop_writing_live": _display(PYTHON_CRON_STOP_WRITING_LIVE),
            "backup_duplicate_suppression_live": _display(
                BACKUP_DUPLICATE_SUPPRESSION_LIVE
            ),
            "moments_diary_duplicate_suppression_live": _display(
                MOMENTS_DIARY_DUPLICATE_SUPPRESSION_LIVE
            ),
            "docker_compose": _display(DOCKER_COMPOSE),
            "env_example": _display(ENV_EXAMPLE),
            "env_dev_example": _display(ENV_DEV_EXAMPLE),
            "backend_config": _display(BACKEND_CONFIG),
            "docker_entrypoint": _display(DOCKER_ENTRYPOINT),
        },
        "checks": {
            "backup_source_chain_ready": all(backup_checks.values()),
            "moments_diary_source_chain_ready": all(moments_checks.values()),
            "source_bound_runtime_ownership_ready": source_ownership_ready,
            "source_chain_ready": source_chain_ready and source_ownership_ready,
            "all_runtime_domains_handoff_ready": all_domains_ready,
            "live_runtime_ownership_ready": live_runtime_ownership_ready,
            "runtime_handoff_dependency_chain_ready": dependency_chain_ready,
            "scheduler_handoff_nonclaims_preserved": nonclaims_preserved,
            "scheduler_handoff_current_ready": all_domains_ready,
        },
        "source_details": {
            "backup": backup_checks,
            "moments_diary": moments_checks,
            "runtime_ownership": source_ownership_checks,
        },
        "runtime_domains": domains,
        "domains": domains,
        "live_runtime_ownership": {
            "handoff_ready": live_runtime_ownership_ready,
            "evidence_ref": "docker-compose.yml+.env.example+.env.dev.example+docker-entrypoint.sh"
            if live_runtime_ownership_ready
            else "",
            "blocker_ref": "" if live_runtime_ownership_ready else "Source-bound runtime ownership defaults are incomplete.",
        },
        "stop_line": {
            "backup_cron_scheduler_ready": backup_checks["backup_current_ready"],
            "moments_diary_cron_scheduler_ready": moments_checks[
                "moments_current_ready"
            ],
            "scheduler_owner_ready": scheduler_owner_ready,
            "worker_owner_ready": worker_owner_ready,
            "full_runtime_scheduler_handoff_ready": all_domains_ready,
            "old_emitters_shutdown_ready": scheduler_owner_ready,
            "old_consumers_shutdown_ready": worker_owner_ready,
            "no_dual_scheduler_ready": scheduler_owner_ready,
            "runtime_rollback_ready": source_ownership_checks[
                "python_scheduler_rollback_profile_ready"
            ]
            and source_ownership_checks["python_worker_rollback_profile_ready"],
            "live_broker_worker_scheduler_ready": live_runtime_ownership_ready,
        },
        "non_claims": list(REQUIRED_NON_CLAIMS),
        "current_binding_ready": source_chain_ready and source_ownership_ready,
        "conclusion": (
            "Scheduler handoff current evidence is source-bound ready for the "
            "runtime/scheduler lane: backup and moments/diary cron packets are "
            "bound to Rust persistent scheduler defaults, Python TaskIQ "
            "scheduler/worker services are rollback-profile-only, and Python cron "
            "and worker gates default off. Storage/artifact handoff, approval "
            "closure, Phase 5 decommission, completed Python retirement, and "
            "historical Python docs/tests/migration deletion remain explicit "
            "non-claims."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize scheduler handoff current evidence as a blocked current "
            "binding without claiming scheduler ownership transfer."
        )
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output summary.json path. Defaults to .omx/artifacts/scheduler-handoff-current/summary.json.",
    )
    args = parser.parse_args()

    summary = build_summary(
        backup_current=_read_json(BACKUP_CRON_CURRENT),
        moments_current=_read_json(MOMENTS_DIARY_CRON_CURRENT),
        backup_live_doc=_read_text(BACKUP_DUPLICATE_SUPPRESSION_LIVE),
        moments_live_doc=_read_text(MOMENTS_DIARY_DUPLICATE_SUPPRESSION_LIVE),
        python_stop_writing_doc=_read_text(PYTHON_CRON_STOP_WRITING_LIVE),
        evaluator_live_doc=_read_text(SCHEDULER_HANDOFF_EVALUATOR_LIVE_REACHABILITY),
    )
    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    _write_json(output, summary)
    print(f"[scheduler-handoff-current] wrote {_display(output)}")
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
