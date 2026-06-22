#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = REPO_ROOT / ".omx/artifacts/rust-only-production-verification-current/summary.json"
PRODUCTION_PROFILE_CURRENT = (
    REPO_ROOT / ".omx/artifacts/rust-only-production-profile-current/summary.json"
)
POST_RETIREMENT_STRATEGY_CURRENT = (
    REPO_ROOT / ".omx/artifacts/post-retirement-strategy-current/summary.json"
)
PYTHON_ROLLBACK_RUNTIME_REMOVAL_CURRENT = (
    REPO_ROOT / ".omx/artifacts/python-rollback-runtime-removal-current/summary.json"
)

PYTHON_ROLLBACK_SERVICES = {
    "blackbox-api",
    "blackbox-worker",
    "blackbox-scheduler",
}
RUST_DEFAULT_REQUIRED_SERVICES = {
    "blackbox-rust-api",
    "blackbox-gateway",
    "blackbox-frontend",
}

VERIFICATION_COMMANDS = [
    "python3 scripts/materialize_backend_rust_production_profile_current.py",
    "python3 scripts/materialize_backend_rust_python_rollback_runtime_removal_current.py",
    "python3 scripts/materialize_backend_rust_post_retirement_strategy_current.py",
    "python3 scripts/materialize_backend_rust_python_retirement_current.py",
    "python3 scripts/audit_backend_rust_python_retirement_blocker_truth.py --artifacts-dir .omx/artifacts/python-retirement-blocker-truth-audit-g109",
    "python3 scripts/audit_backend_rust_phase5_completion_readiness_truth.py --artifacts-dir .omx/artifacts/phase5-completion-readiness-truth-audit-g109",
    "cd backend && .venv/bin/pytest tests/docs/test_materialize_backend_rust_production_verification_current.py tests/docs/test_materialize_backend_rust_production_profile_current.py tests/docs/test_deploy_split_artifacts.py tests/docs/test_materialize_backend_rust_phase5_completion_current.py tests/docs/test_materialize_backend_rust_python_retirement_current.py tests/docs/test_audit_backend_rust_phase5_completion_readiness_truth.py tests/docs/test_audit_backend_rust_python_retirement_blocker_truth.py -q",
    "cargo fmt --manifest-path rust/Cargo.toml --all --check",
    "git diff --check",
    "docker compose config --services",
    "docker compose --profile python-rollback config --services",
]

REQUIRED_NON_CLAIMS = [
    "It does not prove storage/artifact ownership handoff.",
    "It does not prove approval/review closure.",
    "It does not approve post-retirement rollback removal.",
    "It does not approve removing Python/Alembic migration history.",
    "It does not prove Phase 5 decommission.",
    "It does not prove completed Python retirement.",
]


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _display(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path.resolve())


def _read_json_if_exists(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    payload = json.loads(path.read_text())
    return payload if isinstance(payload, dict) else None


def _summary_ref_shape_ready(reference: Any) -> bool:
    if not isinstance(reference, str):
        return False
    if not reference.startswith(".omx/artifacts/"):
        return False
    if not reference.endswith("/summary.json"):
        return False
    if "\\" in reference:
        return False
    relative_ref = reference.removeprefix(".omx/artifacts/")
    if not relative_ref:
        return False
    return all(
        segment
        and segment not in {".", ".."}
        and all(ch.isalnum() or ch in {"-", "_", "."} for ch in segment)
        for segment in relative_ref.split("/")
    )


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")


def _collect_services(*, rollback_profile: bool) -> list[str]:
    cmd = ["docker", "compose"]
    if rollback_profile:
        cmd.extend(["--profile", "python-rollback"])
    cmd.extend(["config", "--services"])
    result = subprocess.run(
        cmd,
        cwd=REPO_ROOT,
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    return [line.strip() for line in result.stdout.splitlines() if line.strip()]


def _profile_ready(profile: dict[str, Any] | None) -> bool:
    if not isinstance(profile, dict):
        return False
    stop_line = profile.get("stop_line")
    checks = profile.get("checks")
    return (
        profile.get("summary_kind") == "rust_only_production_profile_current"
        and profile.get("current_binding_ready") is True
        and isinstance(stop_line, dict)
        and isinstance(checks, dict)
        and profile.get("rust_only_production_profile_current_ready") is True
        and stop_line.get("rust_only_production_profile_ready") is True
        and stop_line.get("no_python_production_runtime_refs") is True
        and stop_line.get("production_path_grep_ready") is True
        and checks.get("python_rollback_context_preserved") is True
        and not profile.get("blocking_matches")
    )


def _post_retirement_strategy_ready(
    summary: dict[str, Any] | None, *, source_ref: Any
) -> bool:
    if not isinstance(summary, dict):
        return False
    checks = summary.get("checks")
    if not isinstance(checks, dict):
        checks = {}
    stop_line = summary.get("stop_line")
    if not isinstance(stop_line, dict):
        stop_line = {}
    source_refs = summary.get("source_refs")
    if not isinstance(source_refs, dict):
        source_refs = {}
    return (
        summary.get("summary_kind") == "post_retirement_strategy_current"
        and summary.get("current_binding_ready") is True
        and _summary_ref_shape_ready(source_ref)
        and _summary_ref_shape_ready(source_refs.get("output"))
        and checks.get("default_compose_excludes_python_api_worker_scheduler") is True
        and checks.get("rollback_profile_exposes_python_api_worker_scheduler") is True
        and checks.get("alembic_migration_history_retained") is True
        and checks.get("output_ref_shape_ready") is True
        and checks.get("python_rollback_runtime_removal_current_bound") is True
        and checks.get("python_rollback_runtime_removal_ref_shape_ready") is True
        and stop_line.get("post_retirement_strategy_current_ready") is True
        and stop_line.get("python_rollback_runtime_removal_current_ready") is True
        and stop_line.get("rollback_profile_removal_approved") is False
        and stop_line.get("migration_history_removal_approved") is False
        and stop_line.get("post_retirement_rollback_ready") is False
        and stop_line.get("migration_strategy_ready") is False
    )


def _rollback_runtime_removal_current_ready(
    summary: dict[str, Any] | None, *, source_ref: Any
) -> bool:
    if not isinstance(summary, dict):
        return False
    checks = summary.get("checks")
    if not isinstance(checks, dict):
        checks = {}
    stop_line = summary.get("stop_line")
    if not isinstance(stop_line, dict):
        stop_line = {}
    source_refs = summary.get("source_refs")
    if not isinstance(source_refs, dict):
        source_refs = {}
    return (
        summary.get("summary_kind") == "python_rollback_runtime_removal_current"
        and summary.get("current_binding_ready") is True
        and _summary_ref_shape_ready(source_ref)
        and _summary_ref_shape_ready(source_refs.get("output"))
        and checks.get("default_compose_excludes_python_api_worker_scheduler") is True
        and checks.get("rollback_profile_exposes_python_api_worker_scheduler") is True
        and checks.get("rollback_profile_removal_still_blocked") is True
        and checks.get("alembic_migration_history_retained") is True
        and checks.get("migration_history_removal_still_blocked") is True
        and checks.get("output_ref_shape_ready") is True
        and stop_line.get("python_rollback_runtime_removal_current_ready") is True
        and stop_line.get("rollback_profile_removal_approved") is False
        and stop_line.get("migration_history_removal_approved") is False
        and stop_line.get("python_rollback_runtime_removal_ready") is False
        and stop_line.get("post_retirement_rollback_ready") is False
        and stop_line.get("migration_strategy_ready") is False
        and stop_line.get("python_retirement_ready") is False
    )


def build_summary(
    *,
    production_profile_current: dict[str, Any] | None,
    post_retirement_strategy_current: dict[str, Any] | None = None,
    post_retirement_strategy_ref: str | None = None,
    python_rollback_runtime_removal_current: dict[str, Any] | None = None,
    python_rollback_runtime_removal_ref: str | None = None,
    default_services: list[str],
    rollback_services: list[str],
    output_ref: str,
) -> dict[str, Any]:
    default_service_set = set(default_services)
    rollback_service_set = set(rollback_services)
    default_excludes_python_runtime = not (
        default_service_set & PYTHON_ROLLBACK_SERVICES
    )
    default_has_rust_runtime = RUST_DEFAULT_REQUIRED_SERVICES <= default_service_set
    rollback_exposes_python_runtime = PYTHON_ROLLBACK_SERVICES <= rollback_service_set
    profile_clean = _profile_ready(production_profile_current)
    post_retirement_strategy_ref = (
        post_retirement_strategy_ref or _display(POST_RETIREMENT_STRATEGY_CURRENT)
    )
    post_retirement_strategy_ref_shape_ready = _summary_ref_shape_ready(
        post_retirement_strategy_ref
    )
    python_rollback_runtime_removal_ref = (
        python_rollback_runtime_removal_ref
        or _display(PYTHON_ROLLBACK_RUNTIME_REMOVAL_CURRENT)
    )
    python_rollback_runtime_removal_ref_shape_ready = _summary_ref_shape_ready(
        python_rollback_runtime_removal_ref
    )
    post_retirement_strategy_bound = _post_retirement_strategy_ready(
        post_retirement_strategy_current,
        source_ref=post_retirement_strategy_ref,
    )
    python_rollback_runtime_removal_bound = _rollback_runtime_removal_current_ready(
        python_rollback_runtime_removal_current,
        source_ref=python_rollback_runtime_removal_ref,
    )
    command_contract_ready = all(VERIFICATION_COMMANDS)
    rust_only_production_verification_ready = all(
        [
            profile_clean,
            post_retirement_strategy_bound,
            python_rollback_runtime_removal_bound,
            default_excludes_python_runtime,
            default_has_rust_runtime,
            rollback_exposes_python_runtime,
            command_contract_ready,
        ]
    )
    default_blockers = sorted(default_service_set & PYTHON_ROLLBACK_SERVICES)
    rollback_missing = sorted(PYTHON_ROLLBACK_SERVICES - rollback_service_set)
    default_missing = sorted(RUST_DEFAULT_REQUIRED_SERVICES - default_service_set)

    return {
        "summary_kind": "rust_only_production_verification_current",
        "checked_at": _now_utc(),
        "source_refs": {
            "production_profile_current": _display(PRODUCTION_PROFILE_CURRENT),
            "post_retirement_strategy_current": post_retirement_strategy_ref,
            "python_rollback_runtime_removal_current": (
                python_rollback_runtime_removal_ref
            ),
            "docker_compose": "docker-compose.yml",
            "output": output_ref,
        },
        "checks": {
            "production_profile_current_bound": profile_clean,
            "post_retirement_strategy_current_bound": (
                post_retirement_strategy_bound
            ),
            "post_retirement_strategy_ref_shape_ready": (
                post_retirement_strategy_ref_shape_ready
            ),
            "python_rollback_runtime_removal_current_bound": (
                python_rollback_runtime_removal_bound
            ),
            "python_rollback_runtime_removal_ref_shape_ready": (
                python_rollback_runtime_removal_ref_shape_ready
            ),
            "default_compose_excludes_python_api_worker_scheduler": (
                default_excludes_python_runtime
            ),
            "default_compose_has_rust_runtime_services": default_has_rust_runtime,
            "rollback_profile_exposes_python_api_worker_scheduler": (
                rollback_exposes_python_runtime
            ),
            "verification_command_contract_ready": command_contract_ready,
            "python_retirement_nonclaims_preserved": True,
            "current_binding_ready": rust_only_production_verification_ready,
        },
        "default_compose_services": default_services,
        "rollback_profile_services": rollback_services,
        "service_contract": {
            "python_rollback_services": sorted(PYTHON_ROLLBACK_SERVICES),
            "rust_default_required_services": sorted(RUST_DEFAULT_REQUIRED_SERVICES),
            "default_python_runtime_blockers": default_blockers,
            "default_missing_rust_runtime_services": default_missing,
            "rollback_missing_python_runtime_services": rollback_missing,
        },
        "verification_commands": [
            {"command": command, "represented": True}
            for command in VERIFICATION_COMMANDS
        ],
        "stop_line": {
            "rust_only_production_verification_ready": (
                rust_only_production_verification_ready
            ),
            "post_retirement_strategy_current_ready": (
                post_retirement_strategy_bound
            ),
            "python_rollback_runtime_removal_current_ready": (
                python_rollback_runtime_removal_bound
            ),
            "storage_artifact_handoff_ready": False,
            "approval_review_closure_ready": False,
            "rollback_profile_removal_approved": False,
            "migration_history_removal_approved": False,
            "post_retirement_rollback_ready": False,
            "migration_strategy_ready": False,
            "phase5_completion_ready": False,
            "python_retirement_ready": False,
        },
        "post_retirement_strategy_current": (
            post_retirement_strategy_current
            if isinstance(post_retirement_strategy_current, dict)
            else {}
        ),
        "python_rollback_runtime_removal_current": (
            python_rollback_runtime_removal_current
            if isinstance(python_rollback_runtime_removal_current, dict)
            else {}
        ),
        "non_claims": list(REQUIRED_NON_CLAIMS),
        "current_binding_ready": rust_only_production_verification_ready,
        "rust_only_production_verification_current_ready": (
            rust_only_production_verification_ready
        ),
        "conclusion": (
            "Rust-only production verification is source-bound for the default "
            "production runtime: default compose excludes Python API/worker/scheduler, "
            "Rust runtime services are present, rollback profile still exposes Python "
            "rollback services, and verification commands are represented. This does "
            "not prove storage/artifact handoff, approval closure, post-retirement "
            "rollback removal, migration-history retirement, Phase 5 completion, or "
            "completed Python retirement."
            if rust_only_production_verification_ready
            else "Rust-only production verification is not source-bound clean yet; see service_contract and checks."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize Rust-only production verification current truth after "
            "the default production runtime is off Python."
        )
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output summary.json path. Defaults to .omx/artifacts/rust-only-production-verification-current/summary.json.",
    )
    args = parser.parse_args()

    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    summary = build_summary(
        production_profile_current=_read_json_if_exists(PRODUCTION_PROFILE_CURRENT),
        post_retirement_strategy_current=_read_json_if_exists(
            POST_RETIREMENT_STRATEGY_CURRENT
        ),
        python_rollback_runtime_removal_current=_read_json_if_exists(
            PYTHON_ROLLBACK_RUNTIME_REMOVAL_CURRENT
        ),
        default_services=_collect_services(rollback_profile=False),
        rollback_services=_collect_services(rollback_profile=True),
        output_ref=_display(output),
    )
    _write_json(output, summary)
    print(f"[rust-only-production-verification-current] wrote {_display(output)}")
    print(json.dumps({"checks": summary["checks"], "stop_line": summary["stop_line"]}, indent=2, ensure_ascii=False))
    return 0 if summary["current_binding_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
