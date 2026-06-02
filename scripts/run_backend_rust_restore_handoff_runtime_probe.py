#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_COMPOSE_PROJECT = "blackbox-rust-drill"
DEFAULT_RESTORE_QUEUE = "rust-restore-artifact"
DEFAULT_TASKIQ_QUEUE = "taskiq"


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
        / f"backend-rust-restore-handoff-runtime-probe-{now_utc_compact()}"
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


def run_command(cmd: list[str], *, log_path: Path, check: bool = False) -> subprocess.CompletedProcess[str]:
    append_log(log_path, "command", " ".join(cmd))
    completed = subprocess.run(
        cmd,
        cwd=REPO_ROOT,
        text=True,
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


def docker_service_container_name(
    *,
    compose_project: str,
    service_name: str,
    log_path: Path,
) -> str | None:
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
    names = [line.strip() for line in completed.stdout.splitlines() if line.strip()]
    if len(names) != 1:
        return None
    return names[0]


def env_map(env_items: list[str]) -> dict[str, str]:
    result: dict[str, str] = {}
    for item in env_items:
        if "=" in item:
            key, value = item.split("=", 1)
            result[key] = value
    return result


def container_summary_from_inspect(
    raw: dict[str, Any] | None,
    *,
    process_env: dict[str, str] | None = None,
) -> dict[str, Any]:
    if not raw:
        return {
            "present": False,
            "running": False,
            "healthy": False,
            "name": None,
            "image": None,
            "state": None,
            "health": None,
            "env": {},
            "labels": {},
            "mounts": [],
        }
    state = raw.get("State", {})
    config = raw.get("Config", {})
    labels = config.get("Labels", {}) or {}
    env = env_map(config.get("Env", []) or [])
    if process_env:
        # Docker inspect only reports Config.Env. Runtime roles exported by the
        # entrypoint before exec, such as BLACKBOX_RUST_ROLE=restore-worker, are
        # visible in /proc/1/environ but not necessarily in Config.Env.
        env.update(process_env)
    health = (state.get("Health") or {}).get("Status")
    return {
        "present": True,
        "running": state.get("Status") == "running",
        "healthy": health in (None, "healthy"),
        "name": raw.get("Name", "").lstrip("/"),
        "image": config.get("Image"),
        "state": state.get("Status"),
        "health": health,
        "env": {
            key: env.get(key)
            for key in [
                "BLACKBOX_RUNTIME_ROLE",
                "BLACKBOX_RUST_ROLE",
                "RUST_RUNTIME_MODE",
                "RUST_RESTORE_EXECUTOR_ENABLED",
                "PYTHON_RESTORE_WORKER_ENABLED",
                "RUST_RESTORE_QUEUE_NAME",
                "TASKIQ_QUEUE_NAME",
            ]
            if key in env
        },
        "labels": {
            key: labels.get(key)
            for key in [
                "com.docker.compose.project",
                "com.docker.compose.service",
                "io.blackbox.runtime-unit",
            ]
            if key in labels
        },
        "mounts": [
            {
                "source": mount.get("Source"),
                "destination": mount.get("Destination"),
                "type": mount.get("Type"),
            }
            for mount in raw.get("Mounts", [])
        ],
    }


def inspect_container(container_name: str | None, *, log_path: Path) -> dict[str, Any]:
    if not container_name:
        return container_summary_from_inspect(None)
    completed = run_command(["docker", "inspect", container_name], log_path=log_path)
    if completed.returncode != 0:
        return container_summary_from_inspect(None)
    process_env = read_container_process_env(container_name, log_path=log_path)
    payload = json.loads(completed.stdout)
    return container_summary_from_inspect(
        payload[0] if payload else None,
        process_env=process_env,
    )


def read_container_process_env(container_name: str, *, log_path: Path) -> dict[str, str]:
    completed = run_command(
        [
            "docker",
            "exec",
            container_name,
            "sh",
            "-c",
            "tr '\\0' '\\n' < /proc/1/environ",
        ],
        log_path=log_path,
    )
    if completed.returncode != 0:
        return {}
    return env_map(completed.stdout.splitlines())


def redis_llen(
    redis_container: str | None,
    queue_name: str,
    *,
    log_path: Path,
) -> dict[str, Any]:
    if not redis_container:
        return {"queue": queue_name, "observed": False, "depth": None, "error": "redis container missing"}
    completed = run_command(
        ["docker", "exec", redis_container, "redis-cli", "LLEN", queue_name],
        log_path=log_path,
    )
    if completed.returncode != 0:
        return {
            "queue": queue_name,
            "observed": False,
            "depth": None,
            "error": completed.stderr.strip() or "redis-cli LLEN failed",
        }
    try:
        depth = int(completed.stdout.strip())
    except ValueError:
        return {
            "queue": queue_name,
            "observed": False,
            "depth": None,
            "error": f"unexpected LLEN output: {completed.stdout!r}",
        }
    return {"queue": queue_name, "observed": True, "depth": depth, "error": None}


def truthy(value: str | None) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes", "on"}


def falsey(value: str | None) -> bool:
    return (value or "").strip().lower() in {"0", "false", "no", "off"}


def runtime_unit_label_matches_restore_worker(container: dict[str, Any]) -> bool:
    return (
        container.get("labels", {}).get("io.blackbox.runtime-unit")
        == "rust-restore-worker"
    )


def build_summary(
    *,
    compose_project: str,
    python_worker: dict[str, Any],
    rust_restore_worker: dict[str, Any],
    redis: dict[str, Any],
    queue_observations: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    python_env = python_worker.get("env", {})
    rust_env = rust_restore_worker.get("env", {})
    restore_queue = (
        rust_env.get("RUST_RESTORE_QUEUE_NAME")
        or python_env.get("RUST_RESTORE_QUEUE_NAME")
        or DEFAULT_RESTORE_QUEUE
    )
    taskiq_queue = python_env.get("TASKIQ_QUEUE_NAME") or DEFAULT_TASKIQ_QUEUE
    python_disable_requested = falsey(python_env.get("PYTHON_RESTORE_WORKER_ENABLED"))
    rust_skip_requested = (
        truthy(python_env.get("RUST_RESTORE_EXECUTOR_ENABLED"))
        and python_env.get("RUST_RUNTIME_MODE") == "candidate_write"
    )
    rust_executor_requested = (
        truthy(rust_env.get("RUST_RESTORE_EXECUTOR_ENABLED"))
        or truthy(python_env.get("RUST_RESTORE_EXECUTOR_ENABLED"))
    )
    rust_restore_image_label_matches = runtime_unit_label_matches_restore_worker(
        rust_restore_worker
    )
    rust_restore_worker_ready = (
        rust_restore_worker.get("running") is True
        and rust_restore_worker.get("healthy") is True
        and rust_restore_image_label_matches
        and rust_env.get("BLACKBOX_RUNTIME_ROLE") == "rust-restore-worker"
        and rust_env.get("BLACKBOX_RUST_ROLE") == "restore-worker"
        and rust_env.get("RUST_RUNTIME_MODE") == "candidate_write"
    )
    old_consumer_shutdown_observed = bool(python_worker.get("running")) and (
        python_disable_requested or rust_skip_requested
    )
    restore_queue_obs = queue_observations.get(restore_queue, {})
    taskiq_queue_obs = queue_observations.get(taskiq_queue, {})
    queue_drain_no_dual_observed = (
        rust_restore_worker_ready
        and old_consumer_shutdown_observed
        and restore_queue_obs.get("observed") is True
        and restore_queue_obs.get("depth") == 0
        and taskiq_queue_obs.get("observed") is True
        and taskiq_queue_obs.get("depth") == 0
    )

    checks = {
        "rust_restore_worker_running_with_restore_role": rust_restore_worker_ready,
        "rust_restore_worker_image_unit_label_matches_restore": rust_restore_image_label_matches,
        "python_old_restore_consumer_shutdown_observed": old_consumer_shutdown_observed,
        "rust_restore_executor_requested": rust_executor_requested,
        "restore_queue_depth_observed_zero": restore_queue_obs.get("observed") is True
        and restore_queue_obs.get("depth") == 0,
        "taskiq_queue_depth_observed_zero": taskiq_queue_obs.get("observed") is True
        and taskiq_queue_obs.get("depth") == 0,
        "queue_drain_no_dual_consumer_observed": queue_drain_no_dual_observed,
    }
    stop_line = {
        "restore_runtime_live_probe_executable": True,
        "restore_worker_container_ready": rust_restore_worker_ready,
        "python_old_restore_consumer_shutdown_proof_ready": old_consumer_shutdown_observed,
        "queue_drain_no_dual_consumer_observation_ready": queue_drain_no_dual_observed,
        "restore_executor_live_handoff_ready": all(
            [
                rust_executor_requested,
                rust_restore_worker_ready,
                old_consumer_shutdown_observed,
                queue_drain_no_dual_observed,
            ]
        ),
    }
    return {
        "compose_project": compose_project,
        "services": {
            "blackbox_worker": python_worker,
            "blackbox_rust_restore_worker": rust_restore_worker,
            "redis": redis,
        },
        "queue_names": {
            "taskiq": taskiq_queue,
            "rust_restore": restore_queue,
        },
        "queue_observations": queue_observations,
        "checks": checks,
        "diagnostics": {
            "restore_worker_image_runtime_unit_label": rust_restore_worker.get(
                "labels", {}
            ).get("io.blackbox.runtime-unit"),
            "restore_worker_state": rust_restore_worker.get("state"),
            "restore_worker_health": rust_restore_worker.get("health"),
            "restore_worker_image": rust_restore_worker.get("image"),
            "restore_worker_blocker_hint": (
                None
                if rust_restore_worker_ready
                else (
                    "restore worker container must be running/healthy with "
                    "io.blackbox.runtime-unit=rust-restore-worker, "
                    "BLACKBOX_RUNTIME_ROLE=rust-restore-worker, "
                    "BLACKBOX_RUST_ROLE=restore-worker, and "
                    "RUST_RUNTIME_MODE=candidate_write"
                )
            ),
        },
        "stop_line": stop_line,
        "non_claims": [
            "This probe is live docker/redis observation only for the selected compose project.",
            "It does not execute restore/import work.",
            "It does not prove status closeout parity, rollback after Rust restore effects, storage/artifact handoff, broad /api cutover, or Python retirement.",
        ],
    }


def run_probe(*, compose_project: str, artifact_dir: Path) -> dict[str, Any]:
    log_path = artifact_dir / "probe.log"
    names = {
        service: docker_service_container_name(
            compose_project=compose_project,
            service_name=service,
            log_path=log_path,
        )
        for service in ["blackbox-worker", "blackbox-rust-restore-worker", "redis"]
    }
    python_worker = inspect_container(names["blackbox-worker"], log_path=log_path)
    rust_restore_worker = inspect_container(
        names["blackbox-rust-restore-worker"],
        log_path=log_path,
    )
    redis = inspect_container(names["redis"], log_path=log_path)
    python_env = python_worker.get("env", {})
    rust_env = rust_restore_worker.get("env", {})
    restore_queue = (
        rust_env.get("RUST_RESTORE_QUEUE_NAME")
        or python_env.get("RUST_RESTORE_QUEUE_NAME")
        or DEFAULT_RESTORE_QUEUE
    )
    taskiq_queue = python_env.get("TASKIQ_QUEUE_NAME") or DEFAULT_TASKIQ_QUEUE
    queue_observations = {
        taskiq_queue: redis_llen(names["redis"], taskiq_queue, log_path=log_path),
        restore_queue: redis_llen(names["redis"], restore_queue, log_path=log_path),
    }
    return build_summary(
        compose_project=compose_project,
        python_worker=python_worker,
        rust_restore_worker=rust_restore_worker,
        redis=redis,
        queue_observations=queue_observations,
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Record live docker/redis observation for restore worker handoff readiness "
            "without executing restore/import or claiming storage/artifact handoff."
        )
    )
    parser.add_argument("--compose-project", default=DEFAULT_COMPOSE_PROJECT)
    parser.add_argument("--artifacts-dir", type=Path)
    parser.add_argument(
        "--require-live-handoff",
        action="store_true",
        help="Exit non-zero unless the selected live stack satisfies the restore executor handoff gate.",
    )
    args = parser.parse_args()
    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = run_probe(compose_project=args.compose_project, artifact_dir=artifact_dir)
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    print(f"[restore-handoff-runtime-probe] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2, ensure_ascii=False))
    if args.require_live_handoff and not summary["stop_line"]["restore_executor_live_handoff_ready"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
