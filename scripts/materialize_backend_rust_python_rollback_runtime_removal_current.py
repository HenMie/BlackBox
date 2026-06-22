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
    "It does not prove post-retirement rollback readiness.",
    "It does not prove Rust-only migration ownership readiness.",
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


def build_summary(
    *,
    default_services: list[str],
    rollback_services: list[str],
    alembic_root: Path = ALEMBIC_ROOT,
    alembic_versions: Path = ALEMBIC_VERSIONS,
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
    exposed_rollback_services = sorted(
        PYTHON_ROLLBACK_SERVICES & rollback_service_set
    )
    version_files = _version_files(alembic_versions)
    alembic_history_retained = alembic_root.exists() and bool(version_files)
    alembic_runtime_files_retained = all(
        (alembic_root / name).exists()
        for name in (
            "env.py",
            "script.py.mako",
        )
    )
    output_ref_shape_ready = _summary_ref_shape_ready(output_ref)
    nonclaims_preserved = bool(REQUIRED_NON_CLAIMS)
    blocker_current_ready = all(
        [
            default_excludes_python_runtime,
            rollback_profile_exposes_python_runtime,
            alembic_history_retained,
            alembic_runtime_files_retained,
            output_ref_shape_ready,
            nonclaims_preserved,
        ]
    )
    rollback_runtime_removal_blockers = [
        {
            "id": "python_rollback_profile_still_exposes_runtime_services",
            "blocked": rollback_profile_exposes_python_runtime,
            "evidence": (
                "docker compose --profile python-rollback config --services "
                "still exposes blackbox-api, blackbox-worker, and blackbox-scheduler."
            ),
        },
        {
            "id": "alembic_python_migration_history_retained",
            "blocked": alembic_history_retained,
            "evidence": (
                "backend/alembic and backend/alembic/versions remain retained as "
                "offline schema/migration truth."
            ),
        },
    ]

    return {
        "summary_kind": "python_rollback_runtime_removal_current",
        "checked_at": _now_utc(),
        "source_refs": {
            "docker_compose": "docker-compose.yml",
            "alembic_root": _display(alembic_root),
            "alembic_versions": _display(alembic_versions),
            "output": output_ref,
        },
        "checks": {
            "default_compose_excludes_python_api_worker_scheduler": (
                default_excludes_python_runtime
            ),
            "rollback_profile_exposes_python_api_worker_scheduler": (
                rollback_profile_exposes_python_runtime
            ),
            "rollback_profile_removal_still_blocked": (
                rollback_profile_exposes_python_runtime
            ),
            "alembic_migration_history_retained": alembic_history_retained,
            "alembic_runtime_files_retained": alembic_runtime_files_retained,
            "migration_history_removal_still_blocked": alembic_history_retained,
            "output_ref_shape_ready": output_ref_shape_ready,
            "rollback_runtime_removal_nonclaims_preserved": nonclaims_preserved,
            "current_binding_ready": blocker_current_ready,
        },
        "service_contract": {
            "python_rollback_services": sorted(PYTHON_ROLLBACK_SERVICES),
            "default_python_runtime_blockers": sorted(
                default_service_set & PYTHON_ROLLBACK_SERVICES
            ),
            "rollback_exposed_python_runtime_services": exposed_rollback_services,
            "rollback_missing_python_runtime_services": sorted(
                PYTHON_ROLLBACK_SERVICES - rollback_service_set
            ),
        },
        "migration_history_contract": {
            "alembic_root_exists": alembic_root.exists(),
            "alembic_env_py_retained": (alembic_root / "env.py").exists(),
            "alembic_script_template_retained": (
                alembic_root / "script.py.mako"
            ).exists(),
            "alembic_version_file_count": len(version_files),
            "sample_version_files": version_files[:5],
        },
        "rollback_runtime_removal_blockers": rollback_runtime_removal_blockers,
        "stop_line": {
            "python_rollback_runtime_removal_current_ready": blocker_current_ready,
            "rollback_profile_removal_approved": False,
            "migration_history_removal_approved": False,
            "python_rollback_runtime_removal_ready": False,
            "post_retirement_rollback_ready": False,
            "migration_strategy_ready": False,
            "storage_artifact_handoff_ready": False,
            "approval_review_closure_ready": False,
            "phase5_completion_ready": False,
            "python_retirement_ready": False,
        },
        "non_claims": list(REQUIRED_NON_CLAIMS),
        "current_binding_ready": blocker_current_ready,
        "python_rollback_runtime_removal_current_ready": blocker_current_ready,
        "conclusion": (
            "Python rollback runtime removal blocker truth is source-bound: the "
            "default production compose excludes Python API/worker/scheduler, but "
            "the python-rollback profile still exposes blackbox-api, blackbox-worker, "
            "and blackbox-scheduler, and Alembic/Python migration history remains "
            "retained. This blocks rollback-profile removal and migration-history "
            "deletion; it does not prove completed Python retirement."
            if blocker_current_ready
            else "Python rollback runtime removal blocker truth is not source-bound clean yet; see checks."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize current blocker truth for removing the Python rollback "
            "runtime lane without approving profile or migration-history deletion."
        )
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=(
            "Output summary.json path. Defaults to "
            ".omx/artifacts/python-rollback-runtime-removal-current/summary.json."
        ),
    )
    args = parser.parse_args()

    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    summary = build_summary(
        default_services=_collect_services(rollback_profile=False),
        rollback_services=_collect_services(rollback_profile=True),
        output_ref=_display(output),
    )
    _write_json(output, summary)
    print(f"[python-rollback-runtime-removal-current] wrote {_display(output)}")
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
