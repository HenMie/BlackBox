#!/usr/bin/env python3
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent


def _load_restart_module():
    module_name = "run_backend_rust_deploy_unit_restart_drill"
    if module_name in sys.modules:
        return sys.modules[module_name]
    script_path = SCRIPT_DIR / f"{module_name}.py"
    spec = importlib.util.spec_from_file_location(module_name, script_path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


_RESTART_MODULE = _load_restart_module()
ALL_SERVICES = _RESTART_MODULE.ALL_SERVICES
REPO_ROOT = _RESTART_MODULE.REPO_ROOT
display_path = _RESTART_MODULE.display_path


def materialize_effective_env(*args, **kwargs):
    original_root = _RESTART_MODULE.REPO_ROOT
    _RESTART_MODULE.REPO_ROOT = REPO_ROOT
    try:
        return _RESTART_MODULE.materialize_effective_env(*args, **kwargs)
    finally:
        _RESTART_MODULE.REPO_ROOT = original_root

DEFAULT_ENV_FILE = ".env.dev"
DEFAULT_PROJECT_NAME = "blackbox-rust-drill"
DEFAULT_FRONTEND_PORT = 3300
DEFAULT_TMP_ROOT = Path("/tmp/blackbox-rust-drill")
DEFAULT_ENV_OUTPUT_PATH = Path("/tmp/blackbox-rust-drill.env")
DEFAULT_OVERRIDE_OUTPUT_PATH = Path("/tmp/blackbox-rust-drill.override.yml")
STORAGE_MOUNT_SERVICES = ("blackbox-api", "blackbox-worker", "blackbox-scheduler")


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
        / f"backend-rust-tmp-drill-entrypoint-{now_utc_compact()}"
    )
    artifact_dir.mkdir(parents=True, exist_ok=True)
    return artifact_dir


def build_tmp_drill_override_content(tmp_root: Path) -> str:
    root = tmp_root.as_posix()
    lines = [
        "services:",
        "  postgres:",
        "    volumes:",
        f"      - {root}/postgres:/var/lib/postgresql/data",
        "  redis:",
        "    volumes:",
        f"      - {root}/redis:/data",
    ]
    for service in STORAGE_MOUNT_SERVICES:
        lines.extend(
            [
                f"  {service}:",
                "    volumes:",
                f"      - {root}/storage:/app/backend/storage",
            ]
        )
    return "\n".join(lines) + "\n"


def write_tmp_drill_override(path: Path, *, tmp_root: Path) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    content = build_tmp_drill_override_content(tmp_root)
    path.write_text(content, encoding="utf-8")
    return content


def ensure_tmp_drill_dirs(tmp_root: Path) -> list[str]:
    created: list[str] = []
    for name in ("postgres", "redis", "storage"):
        target = tmp_root / name
        target.mkdir(parents=True, exist_ok=True)
        created.append(target.as_posix())
    return created


def build_start_command(*, project_name: str, env_path: Path, override_path: Path) -> list[str]:
    return [
        "docker",
        "compose",
        "-p",
        project_name,
        "--env-file",
        env_path.as_posix(),
        "-f",
        "docker-compose.yml",
        "-f",
        override_path.as_posix(),
        "up",
        "-d",
        *ALL_SERVICES,
    ]


def build_summary(
    *,
    source_env_file: str,
    tmp_root: Path,
    env_path: Path,
    override_path: Path,
    effective_env_rewrites: dict[str, str],
    effective_env_overrides: dict[str, str],
    created_dirs: list[str],
    start_command: list[str],
    artifact_dir: Path,
) -> dict[str, Any]:
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "artifact_dir": display_path(artifact_dir),
        "source_env_file": source_env_file,
        "tmp_root": tmp_root.as_posix(),
        "env_output_path": env_path.as_posix(),
        "override_output_path": override_path.as_posix(),
        "created_dirs": created_dirs,
        "effective_env_rewrites": effective_env_rewrites,
        "effective_env_overrides": effective_env_overrides,
        "services": {
            "all": ALL_SERVICES,
            "storage_mount_services": list(STORAGE_MOUNT_SERVICES),
        },
        "start_command": start_command,
        "stop_line": {
            "repo_side_tmp_drill_entrypoint_materialized": True,
            "postgres_bootstrap_recovery": False,
            "same_stack_api_recovery": False,
            "cleanup_handoff_proof": False,
            "storage_artifact_handoff": False,
            "phase5_decommission": False,
            "python_retirement": False,
        },
    }


def prepare_tmp_drill_stack(
    *,
    source_env_file: str,
    artifact_dir: Path,
    project_name: str,
    frontend_port: int,
    tmp_root: Path,
    env_output_path: Path,
    override_output_path: Path,
) -> dict[str, Any]:
    created_dirs = ensure_tmp_drill_dirs(tmp_root)
    env_output_path.parent.mkdir(parents=True, exist_ok=True)
    effective_env = materialize_effective_env(
        source_env_file,
        artifact_dir=env_output_path.parent,
        explicit_overrides={
            "BLACKBOX_ENV_FILE": env_output_path.as_posix(),
            "COMPOSE_PROJECT_NAME": project_name,
            "FRONTEND_PORT": str(frontend_port),
        },
        output_name=env_output_path.name,
    )
    write_tmp_drill_override(override_output_path, tmp_root=tmp_root)
    start_command = build_start_command(
        project_name=project_name,
        env_path=effective_env.path,
        override_path=override_output_path,
    )
    return build_summary(
        source_env_file=source_env_file,
        tmp_root=tmp_root,
        env_path=effective_env.path,
        override_path=override_output_path,
        effective_env_rewrites=effective_env.rewrites,
        effective_env_overrides=effective_env.overrides,
        created_dirs=created_dirs,
        start_command=start_command,
        artifact_dir=artifact_dir,
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize repo-side env and compose-override entrypoints for the "
            "current blackbox-rust-drill tmp stack without claiming runtime recovery."
        )
    )
    parser.add_argument("--env-file", default=DEFAULT_ENV_FILE)
    parser.add_argument("--artifacts-dir", type=Path)
    parser.add_argument("--project-name", default=DEFAULT_PROJECT_NAME)
    parser.add_argument("--frontend-port", type=int, default=DEFAULT_FRONTEND_PORT)
    parser.add_argument("--tmp-root", type=Path, default=DEFAULT_TMP_ROOT)
    parser.add_argument("--env-output-path", type=Path, default=DEFAULT_ENV_OUTPUT_PATH)
    parser.add_argument(
        "--override-output-path",
        type=Path,
        default=DEFAULT_OVERRIDE_OUTPUT_PATH,
    )
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    env_output_path = (
        args.env_output_path
        if args.env_output_path.is_absolute()
        else (REPO_ROOT / args.env_output_path).resolve()
    )
    override_output_path = (
        args.override_output_path
        if args.override_output_path.is_absolute()
        else (REPO_ROOT / args.override_output_path).resolve()
    )
    tmp_root = (
        args.tmp_root if args.tmp_root.is_absolute() else (REPO_ROOT / args.tmp_root).resolve()
    )

    summary = prepare_tmp_drill_stack(
        source_env_file=args.env_file,
        artifact_dir=artifact_dir,
        project_name=args.project_name,
        frontend_port=args.frontend_port,
        tmp_root=tmp_root,
        env_output_path=env_output_path,
        override_output_path=override_output_path,
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print(f"\n[tmp-drill-entrypoint] wrote {display_path(summary_path)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
