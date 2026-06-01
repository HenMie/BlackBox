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
STORAGE_VISIBILITY_SERVICES = (
    "blackbox-api",
    "blackbox-worker",
    "blackbox-scheduler",
    "blackbox-rust-api",
    "blackbox-rust-memory-writeback-worker",
    "blackbox-rust-memory-rebuild-worker",
    "blackbox-rust-export-worker",
    "blackbox-rust-backup-worker",
)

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
    removed_backups = backup_service.cleanup_old_backups_if_enabled(
        user_id, keep=keep_backups
    )
    removed_exports = backup_service.cleanup_old_exports_if_enabled(
        user_id, keep=keep_exports
    )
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
        "storage_cleanup_owner_enabled": os.environ.get(
            "RUST_STORAGE_CLEANUP_OWNER_ENABLED", ""
        ).strip().lower() in {"1", "true", "yes", "on"},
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
    storage_cleanup_owner_enabled = env_map.get(
        "RUST_STORAGE_CLEANUP_OWNER_ENABLED", ""
    ).strip().lower() in {"1", "true", "yes", "on"}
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
        "storage_cleanup_owner_enabled": storage_cleanup_owner_enabled,
        "compose_project": labels.get("com.docker.compose.project"),
        "compose_config_files": labels.get("com.docker.compose.project.config_files"),
        "compose_environment_file": labels.get("com.docker.compose.project.environment_file"),
        "storage_mounts": storage_mounts,
    }


def detect_compose_service_container(
    compose_project: str | None,
    service_name: str,
    *,
    log_path: Path,
) -> str | None:
    if not compose_project:
        return None
    completed = run_command(
        [
            "docker",
            "ps",
            "-a",
            "--filter",
            f"label=com.docker.compose.project={compose_project}",
            "--filter",
            f"label=com.docker.compose.service={service_name}",
            "--format",
            "{{.Names}}",
        ],
        log_path=log_path,
    )
    candidates = [name.strip() for name in completed.stdout.splitlines() if name.strip()]
    if not candidates:
        return None
    if len(candidates) > 1:
        raise RuntimeError(
            f"multiple compose containers matched {compose_project}/{service_name}: {', '.join(candidates)}"
        )
    return candidates[0]


def inspect_compose_service_container(container_name: str, *, log_path: Path) -> dict[str, Any]:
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
    storage_cleanup_owner_enabled = env_map.get(
        "RUST_STORAGE_CLEANUP_OWNER_ENABLED", ""
    ).strip().lower() in {"1", "true", "yes", "on"}
    return {
        "name": raw.get("Name", "").lstrip("/"),
        "state": raw.get("State", {}).get("Status"),
        "status": raw.get("State", {}).get("Status"),
        "health_status": raw.get("State", {}).get("Health", {}).get("Status"),
        "exit_code": raw.get("State", {}).get("ExitCode"),
        "runtime_role": env_map.get("BLACKBOX_RUNTIME_ROLE"),
        "storage_cleanup_owner_enabled": storage_cleanup_owner_enabled,
        "labels": raw.get("Config", {}).get("Labels", {}) or {},
        "mounts": raw.get("Mounts", []) or [],
    }


def capture_container_logs(container_name: str, *, log_path: Path, tail: int = 60) -> str:
    completed = run_command(
        ["docker", "logs", "--tail", str(tail), container_name],
        log_path=log_path,
        check=False,
    )
    combined = completed.stdout
    if completed.stderr:
        combined = combined + ("\n" if combined and not combined.endswith("\n") else "") + completed.stderr
    return combined.strip()


def summarize_postgres_bind_mount(service: dict[str, Any]) -> dict[str, Any] | None:
    for mount in service.get("mounts", []):
        if mount.get("Destination") != "/var/lib/postgresql/data":
            continue
        source = mount.get("Source")
        if not source:
            return {
                "source": None,
                "pg_version_present": False,
                "sample_entries": [],
            }
        source_path = Path(source)
        entries = sorted(item.name for item in source_path.iterdir()) if source_path.exists() else []
        return {
            "source": source,
            "pg_version_present": (source_path / "PG_VERSION").exists(),
            "sample_entries": entries[:12],
        }
    return None


def summarize_storage_mounts(service: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {
            "source": mount.get("Source"),
            "destination": mount.get("Destination"),
            "type": mount.get("Type"),
        }
        for mount in service.get("mounts", [])
        if mount.get("Destination") == "/app/backend/storage"
    ]


def extract_failure_signal(log_text: str, needle: str) -> str | None:
    for line in log_text.splitlines():
        if needle in line:
            return line.strip()
    return None


def capture_same_stack_boundary(
    container: dict[str, Any],
    *,
    log_path: Path,
) -> dict[str, Any]:
    compose_project = container.get("compose_project")
    postgres_name = detect_compose_service_container(compose_project, "postgres", log_path=log_path)
    api_name = detect_compose_service_container(compose_project, "blackbox-api", log_path=log_path)

    result: dict[str, Any] = {
        "compose_project": compose_project,
        "postgres": None,
        "blackbox_api": None,
    }

    if postgres_name:
        postgres_service = inspect_compose_service_container(postgres_name, log_path=log_path)
        postgres_logs = capture_container_logs(postgres_name, log_path=log_path)
        postgres_bind = summarize_postgres_bind_mount(postgres_service)
        result["postgres"] = {
            "container_name": postgres_name,
            "state": postgres_service.get("state"),
            "health_status": postgres_service.get("health_status"),
            "bind_mount": postgres_bind,
            "failure_signal": extract_failure_signal(
                postgres_logs,
                'initdb: error: directory "/var/lib/postgresql/data" exists but is not empty',
            ),
        }

    if api_name:
        api_service = inspect_compose_service_container(api_name, log_path=log_path)
        api_logs = capture_container_logs(api_name, log_path=log_path)
        result["blackbox_api"] = {
            "container_name": api_name,
            "state": api_service.get("state"),
            "health_status": api_service.get("health_status"),
            "failure_signal": extract_failure_signal(
                api_logs,
                "socket.gaierror: [Errno -2] Name or service not known",
            ),
        }

    return result


def capture_runtime_storage_visibility(
    container: dict[str, Any],
    *,
    log_path: Path,
) -> dict[str, Any]:
    compose_project = container.get("compose_project")
    services: dict[str, Any] = {}
    python_storage_mounted: list[str] = []
    rust_storage_mounted: list[str] = []
    rust_without_storage_mount: list[str] = []

    for service_name in STORAGE_VISIBILITY_SERVICES:
        container_name = detect_compose_service_container(
            compose_project,
            service_name,
            log_path=log_path,
        )
        if not container_name:
            services[service_name] = None
            continue
        service = inspect_compose_service_container(container_name, log_path=log_path)
        storage_mounts = summarize_storage_mounts(service)
        entry = {
            "container_name": container_name,
            "runtime_role": service.get("runtime_role"),
            "state": service.get("state"),
            "health_status": service.get("health_status"),
            "storage_cleanup_owner_enabled": bool(
                service.get("storage_cleanup_owner_enabled", False)
            ),
            "storage_mount_present": bool(storage_mounts),
            "storage_mounts": storage_mounts,
        }
        services[service_name] = entry
        if service_name.startswith("blackbox-rust-"):
            if storage_mounts:
                rust_storage_mounted.append(container_name)
            else:
                rust_without_storage_mount.append(container_name)
        elif storage_mounts:
            python_storage_mounted.append(container_name)

    return {
        "compose_project": compose_project,
        "services": services,
        "python_storage_mounted_containers": python_storage_mounted,
        "rust_storage_mounted_containers": rust_storage_mounted,
        "rust_without_storage_mount_containers": rust_without_storage_mount,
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
    same_stack_boundary: dict[str, Any],
    runtime_storage_visibility: dict[str, Any],
    artifact_dir: Path,
    log_path: Path,
) -> dict[str, Any]:
    python_storage_mounted = runtime_storage_visibility.get(
        "python_storage_mounted_containers", []
    )
    rust_storage_mounted = runtime_storage_visibility.get(
        "rust_storage_mounted_containers", []
    )
    rust_without_storage_mount = runtime_storage_visibility.get(
        "rust_without_storage_mount_containers", []
    )
    deleted_counts = probe.get("deleted_counts", {})
    deleted_backups = int(deleted_counts.get("backups", 0) or 0)
    deleted_exports = int(deleted_counts.get("exports", 0) or 0)
    cleanup_executed = deleted_backups > 0 or deleted_exports > 0
    rust_cleanup_owner_enabled = bool(
        probe.get("storage_cleanup_owner_enabled", False)
    )
    if rust_cleanup_owner_enabled and not cleanup_executed:
        cleanup_reason = (
            "Current same-stack live evidence shows the Rust cleanup-owner switch "
            "enabled: Python backup/export cleanup helpers are skipped, but this "
            "runner still does not prove cleanup-handoff completion, "
            "old-cleaner-disablement proof completion, storage/artifact handoff, "
            "or rollback-capable control plane ownership."
        )
    elif rust_cleanup_owner_enabled and cleanup_executed:
        cleanup_reason = (
            "Current same-stack live evidence shows the Rust cleanup-owner switch "
            "enabled, but the worker runtime here still executed Python cleanup "
            f"helpers (deleted {deleted_backups} backup candidates and "
            f"{deleted_exports} export candidates); old-cleaner disablement is "
            "still unproven because this runtime is not candidate_write."
        )
    elif rust_storage_mounted:
        cleanup_reason = (
            "Current same-stack live evidence shows Python and Rust services now "
            "share the `/app/backend/storage` bind mount, but the Rust "
            "cleanup-owner switch is still disabled: Python backup/export cleanup "
            "helpers still execute, and this runner still does not prove "
            "cleanup-handoff completion, old-cleaner-disablement proof completion, "
            "storage/artifact handoff, or rollback-capable control plane ownership."
        )
    else:
        cleanup_reason = (
            "Current same-stack live evidence still shows cleanup authority on the "
            "Python side only: Python services keep the `/app/backend/storage` bind "
            "mount, Rust services in this compose stack still lack that mount, and "
            "this runner proves present-state cleanup execution rather than a "
            "cleanup-handoff or rollback-capable control plane."
        )
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "artifact_dir": display_path(artifact_dir),
        "commands_log": display_path(log_path),
        "worker_container": container,
        "probe": probe,
        "same_stack_boundary": same_stack_boundary,
        "runtime_storage_visibility": runtime_storage_visibility,
        "rollback_support_assessment": {
            "truthful_same_stack_cleanup_rollback_supported": False,
            "reason": cleanup_reason,
            "supporting_facts": {
                "python_storage_mounted_containers": python_storage_mounted,
                "rust_storage_mounted_containers": rust_storage_mounted,
                "rust_without_storage_mount_containers": rust_without_storage_mount,
            },
            "ready_now_next_steps": [
                "Use this runner only to refresh present-state Python cleanup authority evidence for the current blackbox-rust-drill stack.",
                "Do not present the current blackbox-rust-drill stack as cleanup rollback-capable until a Rust cleanup runtime in the same stack has a verified `/app/backend/storage` path plus an explicit cleanup-owner switch.",
                "When those prerequisites exist, record a dedicated cleanup-handoff rollback drill artifact instead of reusing this present-state cleanup probe as rollback proof.",
            ],
        },
        "stop_line": {
            "python_owned_cleanup_live": cleanup_executed,
            "same_stack_broad_health_proof": False,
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
    same_stack_boundary = capture_same_stack_boundary(container, log_path=log_path)
    runtime_storage_visibility = capture_runtime_storage_visibility(
        container,
        log_path=log_path,
    )
    summary = build_summary(
        container=container,
        probe=probe,
        same_stack_boundary=same_stack_boundary,
        runtime_storage_visibility=runtime_storage_visibility,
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
