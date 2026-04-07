#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PROBE_USER_ID = "00000000-0000-0000-0000-00000000cea7"
DEFAULT_BACKUP_COUNT = 10
DEFAULT_EXPORT_COUNT = 12
DEFAULT_KEEP_BACKUPS = 7
DEFAULT_KEEP_EXPORTS = 10
WORKER_CONTAINER_PATTERN = re.compile(r"(^|[-_])blackbox-worker([_-]|$)")

PROBE_SCRIPT_TEMPLATE = r'''
import json
import os
import shutil
import uuid
from pathlib import Path

from app.config import get_settings
from app.services import backup as backup_service
from app.services import backup_catalog

user_id = uuid.UUID("__PROBE_USER_ID__")
keep_backups = __KEEP_BACKUPS__
keep_exports = __KEEP_EXPORTS__
backup_count = __BACKUP_COUNT__
export_count = __EXPORT_COUNT__
base = Path(get_settings().STORAGE_PATH)
backup_dir = base / "backups" / str(user_id)
export_dir = base / "exports" / str(user_id)

for path in (backup_dir, export_dir):
    if path.exists():
        shutil.rmtree(path)
    path.mkdir(parents=True, exist_ok=True)

for idx in range(backup_count):
    (backup_dir / f"2026-04-{idx + 1:02d}.tar.gz").write_text(
        f"backup-{idx}\\n", encoding="utf-8"
    )

for idx in range(export_count):
    export_path = export_dir / f"{idx}.tar.gz"
    export_path.write_text(f"export-{idx}\\n", encoding="utf-8")
    os.utime(export_path, (1700000000 + idx, 1700000000 + idx))

try:
    before_backups = sorted(path.name for path in backup_dir.glob("*.tar.gz"))
    before_exports = sorted(
        (path.name for path in export_dir.glob("*.tar.gz")),
        key=lambda name: int(name[:-7]),
    )
    removed_backups = backup_service.cleanup_old_backups(user_id, keep=keep_backups)
    removed_exports = backup_service.cleanup_old_exports(user_id, keep=keep_exports)
    after_backups = sorted(path.name for path in backup_dir.glob("*.tar.gz"))
    after_exports = sorted(
        (path.name for path in export_dir.glob("*.tar.gz")),
        key=lambda name: int(name[:-7]),
    )
    result = {
        "storage_path": str(base),
        "runtime_role": os.environ.get("BLACKBOX_RUNTIME_ROLE"),
        "probe_user_id": str(user_id),
        "keep": {"backups": keep_backups, "exports": keep_exports},
        "seeded_counts": {"backups": backup_count, "exports": export_count},
        "aliases": {
            "cleanup_old_backups_alias": backup_service.cleanup_old_backups is backup_catalog.cleanup_old_backups,
            "cleanup_old_exports_alias": backup_service.cleanup_old_exports is backup_catalog.cleanup_old_exports,
        },
        "modules": {
            "backup_cleanup_old_backups": backup_service.cleanup_old_backups.__module__,
            "backup_catalog_cleanup_old_backups": backup_catalog.cleanup_old_backups.__module__,
            "backup_cleanup_old_exports": backup_service.cleanup_old_exports.__module__,
            "backup_catalog_cleanup_old_exports": backup_catalog.cleanup_old_exports.__module__,
        },
        "before": {"backups": before_backups, "exports": before_exports},
        "deleted_counts": {"backups": removed_backups, "exports": removed_exports},
        "after": {"backups": after_backups, "exports": after_exports},
    }
    print(json.dumps(result, indent=2, ensure_ascii=False))
finally:
    for path in (backup_dir, export_dir):
        if path.exists():
            shutil.rmtree(path)
'''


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
        / f"backend-rust-cleanup-authority-live-field-evidence-{now_utc_compact()}"
    )
    artifact_dir.mkdir(parents=True, exist_ok=True)
    return artifact_dir


def display_path(path: Path) -> str:
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def append_log(log_path: Path, title: str, payload: str) -> None:
    with log_path.open("a", encoding="utf-8") as fh:
        fh.write(f"\n## {title}\n")
        fh.write(payload)
        if not payload.endswith("\n"):
            fh.write("\n")


def run_command(
    cmd: list[str],
    *,
    log_path: Path,
    input_text: str | None = None,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    pretty = " ".join(cmd)
    append_log(log_path, "command", pretty)
    completed = subprocess.run(
        cmd,
        cwd=REPO_ROOT,
        text=True,
        input=input_text,
        capture_output=True,
        check=False,
    )
    append_log(log_path, "stdout", completed.stdout if completed.stdout else "<empty>\n")
    append_log(log_path, "stderr", completed.stderr if completed.stderr else "<empty>\n")
    append_log(log_path, "exit-code", f"{completed.returncode}\n")
    if check and completed.returncode != 0:
        raise subprocess.CalledProcessError(
            completed.returncode,
            completed.args,
            output=completed.stdout,
            stderr=completed.stderr,
        )
    return completed


def detect_worker_container(*, explicit_name: str | None, log_path: Path) -> str:
    if explicit_name:
        run_command(["docker", "inspect", explicit_name], log_path=log_path)
        return explicit_name

    completed = run_command(["docker", "ps", "--format", "{{.Names}}"], log_path=log_path)
    candidates = [
        name.strip()
        for name in completed.stdout.splitlines()
        if WORKER_CONTAINER_PATTERN.search(name.strip())
    ]
    if not candidates:
        raise RuntimeError("no running blackbox worker container matched the cleanup live probe")
    if len(candidates) > 1:
        raise RuntimeError(
            "multiple running blackbox worker containers matched the cleanup live probe: "
            + ", ".join(candidates)
        )
    return candidates[0]


def inspect_container(container_name: str, *, log_path: Path) -> dict[str, Any]:
    completed = run_command(["docker", "inspect", container_name], log_path=log_path)
    payload = json.loads(completed.stdout)
    if not payload:
        raise RuntimeError(f"docker inspect returned no data for {container_name}")
    raw = payload[0]
    env_map = {}
    for item in raw.get("Config", {}).get("Env", []):
        if "=" in item:
            key, value = item.split("=", 1)
            env_map[key] = value
    storage_mounts = [
        {
            "source": mount.get("Source"),
            "destination": mount.get("Destination"),
            "type": mount.get("Type"),
        }
        for mount in raw.get("Mounts", [])
        if mount.get("Destination") == "/app/backend/storage"
    ]
    labels = raw.get("Config", {}).get("Labels", {})
    return {
        "name": raw.get("Name", "").lstrip("/"),
        "image": raw.get("Config", {}).get("Image"),
        "state": raw.get("State", {}).get("Status"),
        "runtime_role": env_map.get("BLACKBOX_RUNTIME_ROLE"),
        "compose_project": labels.get("com.docker.compose.project"),
        "compose_config_files": labels.get("com.docker.compose.project.config_files"),
        "compose_environment_file": labels.get("com.docker.compose.project.environment_file"),
        "storage_mounts": storage_mounts,
    }


def build_probe_script(
    *,
    probe_user_id: str,
    backup_count: int,
    export_count: int,
    keep_backups: int,
    keep_exports: int,
) -> str:
    probe_script = PROBE_SCRIPT_TEMPLATE
    replacements = {
        "__PROBE_USER_ID__": probe_user_id,
        "__BACKUP_COUNT__": str(backup_count),
        "__EXPORT_COUNT__": str(export_count),
        "__KEEP_BACKUPS__": str(keep_backups),
        "__KEEP_EXPORTS__": str(keep_exports),
    }
    for needle, replacement in replacements.items():
        probe_script = probe_script.replace(needle, replacement)
    return probe_script


def run_live_probe(
    container_name: str,
    *,
    log_path: Path,
    probe_user_id: str,
    backup_count: int,
    export_count: int,
    keep_backups: int,
    keep_exports: int,
) -> dict[str, Any]:
    completed = run_command(
        ["docker", "exec", "-i", container_name, "sh", "-lc", "cd /app/backend && python -"],
        log_path=log_path,
        input_text=build_probe_script(
            probe_user_id=probe_user_id,
            backup_count=backup_count,
            export_count=export_count,
            keep_backups=keep_backups,
            keep_exports=keep_exports,
        ),
    )
    return json.loads(completed.stdout)


def build_summary(
    *,
    container: dict[str, Any],
    probe: dict[str, Any],
    artifact_dir: Path,
    log_path: Path,
) -> dict[str, Any]:
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "artifact_dir": display_path(artifact_dir),
        "commands_log": display_path(log_path),
        "worker_container": container,
        "probe": probe,
        "stop_line": {
            "python_owned_cleanup_live": True,
            "cleanup_handoff_proof_completion": False,
            "old_cleaner_disablement_proof_completion": False,
            "rust_cleanup_owner_transfer": False,
            "storage_artifact_handoff": False,
            "phase5_decommission": False,
            "python_retirement": False,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Record live field evidence that current cleanup authority still executes "
            "from the Python worker/runtime only."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path)
    parser.add_argument("--worker-container")
    parser.add_argument("--probe-user-id", default=DEFAULT_PROBE_USER_ID)
    parser.add_argument("--backup-count", type=int, default=DEFAULT_BACKUP_COUNT)
    parser.add_argument("--export-count", type=int, default=DEFAULT_EXPORT_COUNT)
    parser.add_argument("--keep-backups", type=int, default=DEFAULT_KEEP_BACKUPS)
    parser.add_argument("--keep-exports", type=int, default=DEFAULT_KEEP_EXPORTS)
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    log_path = artifact_dir / "commands.log"
    container_name = detect_worker_container(
        explicit_name=args.worker_container,
        log_path=log_path,
    )
    container = inspect_container(container_name, log_path=log_path)
    probe = run_live_probe(
        container_name,
        log_path=log_path,
        probe_user_id=args.probe_user_id,
        backup_count=args.backup_count,
        export_count=args.export_count,
        keep_backups=args.keep_backups,
        keep_exports=args.keep_exports,
    )
    summary = build_summary(
        container=container,
        probe=probe,
        artifact_dir=artifact_dir,
        log_path=log_path,
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print(f"\n[cleanup-authority-live-field-evidence] wrote {display_path(summary_path)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
