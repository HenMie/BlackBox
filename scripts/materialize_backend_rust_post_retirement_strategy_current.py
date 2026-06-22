#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = (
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
ALEMBIC_ROOT = REPO_ROOT / "backend/alembic"
ALEMBIC_VERSIONS = REPO_ROOT / "backend/alembic/versions"

REQUIRED_NON_CLAIMS = [
    "It does not approve removing the python-rollback compose profile.",
    "It does not approve deleting Python FastAPI/TaskIQ rollback code.",
    "It does not approve deleting Alembic/Python migration history.",
    "It does not prove storage/artifact ownership handoff.",
    "It does not prove approval/review closure.",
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


def _read_json_if_exists(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    payload = json.loads(path.read_text())
    return payload if isinstance(payload, dict) else None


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


def _version_files(versions_dir: Path) -> list[str]:
    if not versions_dir.exists():
        return []
    return sorted(path.name for path in versions_dir.glob("*.py") if path.is_file())


def _rollback_runtime_removal_current_bound(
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
    default_services: list[str],
    rollback_services: list[str],
    alembic_root: Path = ALEMBIC_ROOT,
    alembic_versions: Path = ALEMBIC_VERSIONS,
    python_rollback_runtime_removal_current: dict[str, Any] | None = None,
    python_rollback_runtime_removal_ref: str | None = None,
    output_ref: str,
) -> dict[str, Any]:
    default_service_set = set(default_services)
    rollback_service_set = set(rollback_services)
    default_excludes_python_runtime = not (
        default_service_set & PYTHON_ROLLBACK_SERVICES
    )
    rollback_profile_exposes_python_runtime = (
        PYTHON_ROLLBACK_SERVICES <= rollback_service_set
    )
    version_files = _version_files(alembic_versions)
    alembic_history_retained = alembic_root.exists() and bool(version_files)
    nonclaims_preserved = bool(REQUIRED_NON_CLAIMS)
    output_ref_shape_ready = _summary_ref_shape_ready(output_ref)
    python_rollback_runtime_removal_ref = (
        python_rollback_runtime_removal_ref
        or _display(PYTHON_ROLLBACK_RUNTIME_REMOVAL_CURRENT)
    )
    rollback_runtime_removal_ref_shape_ready = _summary_ref_shape_ready(
        python_rollback_runtime_removal_ref
    )
    rollback_runtime_removal_current_bound = (
        _rollback_runtime_removal_current_bound(
            python_rollback_runtime_removal_current,
            source_ref=python_rollback_runtime_removal_ref,
        )
    )
    current_binding_ready = all(
        [
            default_excludes_python_runtime,
            rollback_profile_exposes_python_runtime,
            alembic_history_retained,
            rollback_runtime_removal_current_bound,
            nonclaims_preserved,
            output_ref_shape_ready,
        ]
    )
    return {
        "summary_kind": "post_retirement_strategy_current",
        "checked_at": _now_utc(),
        "source_refs": {
            "docker_compose": "docker-compose.yml",
            "alembic_root": _display(alembic_root),
            "alembic_versions": _display(alembic_versions),
            "python_rollback_runtime_removal_current": (
                python_rollback_runtime_removal_ref
            ),
            "output": output_ref,
        },
        "checks": {
            "default_compose_excludes_python_api_worker_scheduler": (
                default_excludes_python_runtime
            ),
            "rollback_profile_exposes_python_api_worker_scheduler": (
                rollback_profile_exposes_python_runtime
            ),
            "alembic_migration_history_retained": alembic_history_retained,
            "python_rollback_context_preserved_for_policy": (
                rollback_profile_exposes_python_runtime
            ),
            "python_rollback_runtime_removal_current_bound": (
                rollback_runtime_removal_current_bound
            ),
            "python_rollback_runtime_removal_ref_shape_ready": (
                rollback_runtime_removal_ref_shape_ready
            ),
            "output_ref_shape_ready": output_ref_shape_ready,
            "post_retirement_policy_nonclaims_preserved": nonclaims_preserved,
            "current_binding_ready": current_binding_ready,
        },
        "strategy_contract": {
            "default_production_runtime": (
                "Default production compose remains Rust-only for API/worker/"
                "scheduler surfaces."
            ),
            "rollback_profile": (
                "The python-rollback compose profile remains the explicit "
                "rollback lane until a separate post-retirement ADR/drill "
                "approves removal."
            ),
            "migration_history": (
                "Alembic/Python migration history is retained as offline "
                "schema truth; deletion or replacement requires a separate "
                "migration-history approval."
            ),
        },
        "service_contract": {
            "python_rollback_services": sorted(PYTHON_ROLLBACK_SERVICES),
            "default_python_runtime_blockers": sorted(
                default_service_set & PYTHON_ROLLBACK_SERVICES
            ),
            "rollback_missing_python_runtime_services": sorted(
                PYTHON_ROLLBACK_SERVICES - rollback_service_set
            ),
        },
        "migration_history_contract": {
            "alembic_root_exists": alembic_root.exists(),
            "alembic_version_file_count": len(version_files),
            "sample_version_files": version_files[:5],
        },
        "stop_line": {
            "post_retirement_strategy_current_ready": current_binding_ready,
            "python_rollback_runtime_removal_current_ready": (
                rollback_runtime_removal_current_bound
            ),
            "post_retirement_rollback_policy_current_ready": current_binding_ready,
            "migration_history_retention_strategy_current_ready": (
                alembic_history_retained
            ),
            "rollback_profile_removal_approved": False,
            "migration_history_removal_approved": False,
            "post_retirement_rollback_ready": False,
            "migration_strategy_ready": False,
            "storage_artifact_handoff_ready": False,
            "approval_review_closure_ready": False,
            "phase5_completion_ready": False,
            "python_retirement_ready": False,
        },
        "python_rollback_runtime_removal_current": (
            python_rollback_runtime_removal_current
            if isinstance(python_rollback_runtime_removal_current, dict)
            else {}
        ),
        "non_claims": list(REQUIRED_NON_CLAIMS),
        "current_binding_ready": current_binding_ready,
        "post_retirement_strategy_current_ready": current_binding_ready,
        "conclusion": (
            "Post-retirement rollback and migration-history strategy is "
            "source-bound as current policy truth: default production excludes "
            "Python API/worker/scheduler, the python-rollback profile remains "
            "available, and Alembic/Python migration history is retained. This "
            "does not approve rollback-profile removal, migration-history "
            "deletion, storage/artifact handoff, approval closure, Phase 5 "
            "decommission, or completed Python retirement."
            if current_binding_ready
            else "Post-retirement strategy current truth is not source-bound clean yet; see checks."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize post-retirement rollback and migration-history strategy "
            "current truth without approving Python/Alembic deletion."
        )
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=(
            "Output summary.json path. Defaults to "
            ".omx/artifacts/post-retirement-strategy-current/summary.json."
        ),
    )
    args = parser.parse_args()

    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    summary = build_summary(
        default_services=_collect_services(rollback_profile=False),
        rollback_services=_collect_services(rollback_profile=True),
        python_rollback_runtime_removal_current=_read_json_if_exists(
            PYTHON_ROLLBACK_RUNTIME_REMOVAL_CURRENT
        ),
        output_ref=_display(output),
    )
    _write_json(output, summary)
    print(f"[post-retirement-strategy-current] wrote {_display(output)}")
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
