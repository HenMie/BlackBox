#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ENV_FILE = ".env.dev"
DEFAULT_IMAGE_NAMESPACE = "chouann"
DEPENDENCY_SERVICES = ["postgres", "redis"]
RUNTIME_SERVICES = [
    "blackbox-api",
    "blackbox-worker",
    "blackbox-scheduler",
    "blackbox-frontend",
    "blackbox-rust-api",
    "blackbox-rust-memory-writeback-worker",
    "blackbox-rust-memory-rebuild-worker",
    "blackbox-rust-export-worker",
    "blackbox-rust-backup-worker",
    "blackbox-rust-restore-worker",
    "blackbox-gateway",
]
ALL_SERVICES = DEPENDENCY_SERVICES + RUNTIME_SERVICES
SERVICE_IMAGE_ENV = {
    "blackbox-api": "BLACKBOX_API_IMAGE",
    "blackbox-worker": "BLACKBOX_WORKER_IMAGE",
    "blackbox-scheduler": "BLACKBOX_SCHEDULER_IMAGE",
    "blackbox-frontend": "BLACKBOX_FRONTEND_IMAGE",
    "blackbox-rust-api": "BLACKBOX_RUST_API_IMAGE",
    "blackbox-rust-memory-writeback-worker": "BLACKBOX_RUST_MEMORY_WRITEBACK_WORKER_IMAGE",
    "blackbox-rust-memory-rebuild-worker": "BLACKBOX_RUST_MEMORY_REBUILD_WORKER_IMAGE",
    "blackbox-rust-export-worker": "BLACKBOX_RUST_EXPORT_WORKER_IMAGE",
    "blackbox-rust-backup-worker": "BLACKBOX_RUST_BACKUP_WORKER_IMAGE",
    "blackbox-rust-restore-worker": "BLACKBOX_RUST_RESTORE_WORKER_IMAGE",
    "blackbox-gateway": "BLACKBOX_GATEWAY_IMAGE",
}
UPSTREAM_REWRITE_KEYS = [
    "CHAT_API_UPSTREAM",
    "TOKEN_USAGE_API_UPSTREAM",
    "MEMORY_WRITEBACK_API_UPSTREAM",
    "BACKUP_READ_API_UPSTREAM",
    "AUTH_API_UPSTREAM",
]


def docker_tag_from_git_tag(tag: str) -> str:
    return tag[1:] if tag.startswith("v") else tag


def service_image_overrides_for_git_tag(
    services: list[str],
    *,
    git_tag: str,
    image_namespace: str,
) -> dict[str, str]:
    docker_tag = docker_tag_from_git_tag(git_tag)
    return {
        service: f"{image_namespace}/{service}:{docker_tag}"
        for service in services
    }


def audit_published_tag_rollout_readiness(
    *,
    baseline_tag: str,
    rollback_tag: str,
    runtime_services: list[str],
    image_namespace: str,
    artifact_dir: Path,
    env_file: str,
    log_path: Path,
) -> tuple[dict[str, Any], str]:
    audit_dir = artifact_dir / "published-release-audit"
    audit_cmd = [
        sys.executable,
        str(REPO_ROOT / "scripts" / "audit_backend_rust_published_release_images.py"),
        "--release-tag",
        baseline_tag,
        "--release-tag",
        rollback_tag,
        "--runtime-services",
        ",".join(runtime_services),
        "--image-namespace",
        image_namespace,
        "--artifacts-dir",
        str(audit_dir),
    ]
    run_command(
        audit_cmd,
        env_file=env_file,
        log_path=log_path,
        check=False,
    )
    summary_path = audit_dir / "summary.json"
    if not summary_path.exists():
        raise RuntimeError(
            "published-release audit did not write summary.json: "
            f"{display_path(summary_path)}"
        )
    return json.loads(summary_path.read_text()), display_path(audit_dir)


def audit_auth_hybrid_truth_readiness(
    *,
    artifact_dir: Path,
    env_file: str,
    log_path: Path,
) -> tuple[dict[str, Any], str]:
    audit_dir = artifact_dir / "auth-hybrid-truth-audit"
    audit_cmd = [
        sys.executable,
        str(REPO_ROOT / "scripts" / "audit_backend_rust_auth_hybrid_truth.py"),
        "--artifacts-dir",
        str(audit_dir),
    ]
    run_command(
        audit_cmd,
        env_file=env_file,
        log_path=log_path,
        check=False,
    )
    summary_path = audit_dir / "summary.json"
    if not summary_path.exists():
        raise RuntimeError(
            "auth-hybrid truth audit did not write summary.json: "
            f"{display_path(summary_path)}"
        )
    return json.loads(summary_path.read_text()), display_path(audit_dir)


@dataclass
class ServiceSnapshot:
    service: str
    container_id: str
    image: str
    image_id: str
    state: str
    health: str


@dataclass
class EffectiveEnv:
    path: Path
    source_env_file: str
    rewrites: dict[str, str]
    overrides: dict[str, str]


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
        / f"backend-rust-deploy-unit-restart-drill-{now_utc_compact()}"
    )
    artifact_dir.mkdir(parents=True, exist_ok=True)
    return artifact_dir


def display_path(path: Path) -> str:
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def parse_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw_line in path.read_text().splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        values[key] = value
    return values


def rewrite_url_host(url: str, new_host: str) -> str:
    return re.sub(r"@([^:/]+)", f"@{new_host}", url, count=1)


def needs_compose_safe_rewrite(values: dict[str, str]) -> bool:
    watched = [
        values.get("DATABASE_URL", ""),
        values.get("REDIS_URL", ""),
        values.get("RUST_CANDIDATE_WRITE_BASE_URL", ""),
        *(values.get(key, "") for key in UPSTREAM_REWRITE_KEYS),
    ]
    return any(
        "localhost" in value or "127.0.0.1" in value
        for value in watched
        if value
    )


def materialize_effective_env(
    source_env_file: str,
    *,
    artifact_dir: Path,
    explicit_overrides: dict[str, str] | None = None,
    output_name: str = "compose-effective.env",
) -> EffectiveEnv:
    source_path = (REPO_ROOT / source_env_file).resolve()
    if not source_path.exists():
        raise FileNotFoundError(f"env file does not exist: {source_path}")
    values = parse_env_file(source_path)
    rewrites: dict[str, str] = {}
    if needs_compose_safe_rewrite(values):
        database_url = values.get("DATABASE_URL")
        if database_url:
            rewritten = rewrite_url_host(database_url, "postgres")
            if rewritten != database_url:
                values["DATABASE_URL"] = rewritten
                rewrites["DATABASE_URL"] = rewritten
        redis_url = values.get("REDIS_URL")
        if redis_url:
            rewritten = redis_url.replace("localhost", "redis").replace("127.0.0.1", "redis")
            if rewritten != redis_url:
                values["REDIS_URL"] = rewritten
                rewrites["REDIS_URL"] = rewritten
        rust_base = values.get("RUST_CANDIDATE_WRITE_BASE_URL")
        if rust_base:
            rewritten = (
                rust_base.replace("127.0.0.1", "blackbox-rust-api")
                .replace("localhost", "blackbox-rust-api")
            )
            if rewritten != rust_base:
                values["RUST_CANDIDATE_WRITE_BASE_URL"] = rewritten
                rewrites["RUST_CANDIDATE_WRITE_BASE_URL"] = rewritten
        for key in UPSTREAM_REWRITE_KEYS:
            current = values.get(key)
            if not current:
                continue
            rewritten = (
                current.replace("127.0.0.1", "blackbox-rust-api")
                .replace("localhost", "blackbox-rust-api")
            )
            if rewritten != current:
                values[key] = rewritten
                rewrites[key] = rewritten
    overrides = explicit_overrides or {}
    values.update(overrides)
    effective_path = artifact_dir / output_name
    lines = [f"{key}={value}" for key, value in values.items()]
    effective_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return EffectiveEnv(
        path=effective_path,
        source_env_file=source_env_file,
        rewrites=rewrites,
        overrides=overrides,
    )


def append_log(log_path: Path, title: str, payload: str) -> None:
    with log_path.open("a", encoding="utf-8") as fh:
        fh.write(f"\n## {title}\n")
        fh.write(payload)
        if not payload.endswith("\n"):
            fh.write("\n")


def run_command(
    cmd: list[str],
    *,
    env_file: str,
    log_path: Path,
    capture: bool = True,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["BLACKBOX_ENV_FILE"] = env_file
    pretty = " ".join(shlex.quote(part) for part in cmd)
    append_log(log_path, "command", pretty)
    completed = subprocess.run(
        cmd,
        cwd=REPO_ROOT,
        env=env,
        text=True,
        capture_output=capture,
        check=False,
    )
    append_log(
        log_path,
        "stdout",
        completed.stdout if completed.stdout else "<empty>\n",
    )
    append_log(
        log_path,
        "stderr",
        completed.stderr if completed.stderr else "<empty>\n",
    )
    append_log(log_path, "exit-code", f"{completed.returncode}\n")
    if check and completed.returncode != 0:
        raise subprocess.CalledProcessError(
            completed.returncode,
            completed.args,
            output=completed.stdout,
            stderr=completed.stderr,
        )
    return completed


def inspect_container_image_id(
    container_id: str,
    *,
    env_file: str,
    log_path: Path,
) -> str:
    completed = run_command(
        ["docker", "inspect", "--format", "{{.Image}}", container_id],
        env_file=env_file,
        log_path=log_path,
    )
    return completed.stdout.strip()


def inspect_local_image_ref(
    image_ref: str,
    *,
    env_file: str,
    log_path: Path,
) -> str | None:
    completed = run_command(
        ["docker", "image", "inspect", "--format", "{{.Id}}", image_ref],
        env_file=env_file,
        log_path=log_path,
        check=False,
    )
    if completed.returncode != 0:
        return None
    image_id = completed.stdout.strip()
    return image_id or None


def inspect_remote_manifest_ref(
    image_ref: str,
    *,
    env_file: str,
    log_path: Path,
) -> bool:
    completed = run_command(
        ["docker", "manifest", "inspect", image_ref],
        env_file=env_file,
        log_path=log_path,
        check=False,
    )
    return completed.returncode == 0


def verify_service_image_overrides(
    service_image_overrides: dict[str, str],
    *,
    env_file: str,
    log_path: Path,
) -> dict[str, dict[str, str]]:
    availability: dict[str, dict[str, str]] = {}
    for service, image_ref in service_image_overrides.items():
        local_image_id = inspect_local_image_ref(
            image_ref,
            env_file=env_file,
            log_path=log_path,
        )
        if local_image_id is not None:
            availability[service] = {
                "image_ref": image_ref,
                "source": "local-image",
                "image_id": local_image_id,
            }
            continue
        if inspect_remote_manifest_ref(
            image_ref,
            env_file=env_file,
            log_path=log_path,
        ):
            availability[service] = {
                "image_ref": image_ref,
                "source": "remote-manifest",
            }
            continue
        raise RuntimeError(
            "service image override is not available locally and has no remote "
            f"manifest: {service} -> {image_ref}"
        )
    return availability


def parse_compose_ps_json(stdout: str) -> list[dict[str, Any]]:
    stripped = stdout.strip()
    if not stripped:
        return []
    if stripped.startswith("["):
        parsed = json.loads(stripped)
        if not isinstance(parsed, list):
            raise ValueError("expected docker compose ps JSON array")
        return parsed
    rows = []
    for line in stripped.splitlines():
        rows.append(json.loads(line))
    return rows


def snapshot_services(env_file: str, log_path: Path) -> dict[str, ServiceSnapshot]:
    completed = run_command(
        ["docker", "compose", "--env-file", env_file, "ps", "--format", "json"],
        env_file=env_file,
        log_path=log_path,
    )
    rows = parse_compose_ps_json(completed.stdout)
    result: dict[str, ServiceSnapshot] = {}
    for row in rows:
        service = row["Service"]
        result[service] = ServiceSnapshot(
            service=service,
            container_id=row.get("ID", ""),
            image=row.get("Image", ""),
            image_id=inspect_container_image_id(
                row.get("ID", ""),
                env_file=env_file,
                log_path=log_path,
            ) if row.get("ID", "") else "",
            state=row.get("State", ""),
            health=row.get("Health", ""),
        )
    return result


def wait_for_services_healthy(
    services: list[str],
    *,
    env_file: str,
    log_path: Path,
    timeout_seconds: int,
) -> dict[str, ServiceSnapshot]:
    deadline = time.time() + timeout_seconds
    last_snapshot: dict[str, ServiceSnapshot] = {}
    while time.time() < deadline:
        last_snapshot = snapshot_services(env_file, log_path)
        ready = True
        for service in services:
            snap = last_snapshot.get(service)
            if snap is None:
                ready = False
                break
            if snap.state != "running":
                ready = False
                break
            if snap.health and snap.health != "healthy":
                ready = False
                break
        if ready:
            return last_snapshot
        time.sleep(2)
    missing = [service for service in services if service not in last_snapshot]
    unhealthy = {
        service: asdict(last_snapshot[service])
        for service in services
        if service in last_snapshot
        and (
            last_snapshot[service].state != "running"
            or (
                last_snapshot[service].health
                and last_snapshot[service].health != "healthy"
            )
        )
    }
    raise RuntimeError(
        "timed out waiting for services to become healthy: "
        f"missing={missing}, unhealthy={json.dumps(unhealthy, ensure_ascii=False)}"
    )


def build_compose_up_command(
    env_file: str,
    *,
    services: list[str],
    build: bool = False,
    no_build: bool = False,
    no_deps: bool = False,
    force_recreate: bool = False,
) -> list[str]:
    cmd = ["docker", "compose", "--env-file", env_file, "up", "-d"]
    if build:
        cmd.append("--build")
    if no_build:
        cmd.append("--no-build")
    if no_deps:
        cmd.append("--no-deps")
    if force_recreate:
        cmd.append("--force-recreate")
    cmd.extend(services)
    return cmd


def summarize_changed_services(
    before: dict[str, ServiceSnapshot],
    after: dict[str, ServiceSnapshot],
    services: list[str],
) -> list[str]:
    changed: list[str] = []
    for service in services:
        before_id = before.get(
            service,
            ServiceSnapshot(service, "", "", "", "", ""),
        ).container_id
        after_id = after.get(
            service,
            ServiceSnapshot(service, "", "", "", "", ""),
        ).container_id
        if before_id != after_id:
            changed.append(service)
    return changed


def parse_runtime_services(raw: str | None) -> list[str]:
    if raw is None or not raw.strip():
        return list(RUNTIME_SERVICES)
    requested = [part.strip() for part in raw.split(",") if part.strip()]
    unknown = [service for service in requested if service not in RUNTIME_SERVICES]
    if unknown:
        raise ValueError(
            "unknown runtime service(s): "
            + ", ".join(sorted(unknown))
            + "; expected one of "
            + ", ".join(RUNTIME_SERVICES)
        )
    if not requested:
        raise ValueError("at least one runtime service must be selected")
    return requested


def parse_service_image_overrides(raw_items: list[str]) -> dict[str, str]:
    overrides: dict[str, str] = {}
    for raw in raw_items:
        service, sep, image_ref = raw.partition("=")
        service = service.strip()
        image_ref = image_ref.strip()
        if not sep or not service or not image_ref:
            raise ValueError(
                "service image overrides must use service=image-ref form"
            )
        if service not in SERVICE_IMAGE_ENV:
            raise ValueError(
                f"unknown runtime service for image override: {service}"
            )
        overrides[service] = image_ref
    return overrides


def image_tag_rollback_proof_satisfied(
    service_image_overrides: dict[str, str],
    changed_image_services: set[str],
) -> bool:
    return bool(service_image_overrides) and all(
        service in changed_image_services
        for service in service_image_overrides
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Run a live deploy-unit no-deps force-recreate drill for the "
            "BlackBox backend-rust split runtime services."
        ),
    )
    parser.add_argument(
        "--env-file",
        default=DEFAULT_ENV_FILE,
        help="Compose env file to use (default: %(default)s).",
    )
    parser.add_argument(
        "--artifacts-dir",
        type=Path,
        help="Optional artifact directory. Defaults under .omx/artifacts/.",
    )
    parser.add_argument(
        "--timeout-seconds",
        type=int,
        default=300,
        help="Health wait timeout per step (default: %(default)s).",
    )
    parser.add_argument(
        "--build",
        action="store_true",
        help="Build images on the initial compose up.",
    )
    parser.add_argument(
        "--runtime-services",
        help=(
            "Comma-separated runtime services to include in the drill. "
            "Defaults to every runtime unit."
        ),
    )
    parser.add_argument(
        "--service-image",
        action="append",
        default=[],
        metavar="SERVICE=IMAGE",
        help=(
            "Deprecated alias for --rollback-service-image. Override the image "
            "for one runtime service during the restart step via the matching "
            "BLACKBOX_*_IMAGE env var. Can be passed multiple times."
        ),
    )
    parser.add_argument(
        "--baseline-service-image",
        action="append",
        default=[],
        metavar="SERVICE=IMAGE",
        help=(
            "Override the image for one runtime service during the initial "
            "baseline compose up. Can be passed multiple times."
        ),
    )
    parser.add_argument(
        "--rollback-service-image",
        action="append",
        default=[],
        metavar="SERVICE=IMAGE",
        help=(
            "Override the image for one runtime service during its restart "
            "step so the drill can prove image swap, not just container restart. "
            "Can be passed multiple times."
        ),
    )
    parser.add_argument(
        "--baseline-tag",
        help=(
            "Git release tag to derive baseline per-service published image refs "
            "for the selected runtime services (for example v0.2.7)."
        ),
    )
    parser.add_argument(
        "--rollback-tag",
        help=(
            "Git release tag to derive rollback-step per-service published image "
            "refs for the selected runtime services (for example v0.2.8)."
        ),
    )
    parser.add_argument(
        "--image-namespace",
        default=DEFAULT_IMAGE_NAMESPACE,
        help=(
            "Container registry namespace/user used when deriving published image "
            "refs from --baseline-tag/--rollback-tag (default: %(default)s)."
        ),
    )
    parser.add_argument(
        "--keep-running",
        action="store_true",
        help="Keep compose services running after the drill completes.",
    )
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    log_path = artifact_dir / "commands.log"
    summary_path = artifact_dir / "summary.json"
    runtime_services = parse_runtime_services(args.runtime_services)
    explicit_baseline_service_image_overrides = parse_service_image_overrides(
        args.baseline_service_image
    )
    explicit_rollback_service_image_overrides = parse_service_image_overrides(
        [*args.rollback_service_image, *args.service_image]
    )
    published_tag_mode = bool(args.baseline_tag or args.rollback_tag)
    if published_tag_mode and not (args.baseline_tag and args.rollback_tag):
        parser.error("--baseline-tag and --rollback-tag must be provided together")
    if published_tag_mode and (
        docker_tag_from_git_tag(args.baseline_tag)
        == docker_tag_from_git_tag(args.rollback_tag)
    ):
        parser.error(
            "--baseline-tag and --rollback-tag must resolve to two distinct released versions"
        )
    if published_tag_mode and (
        explicit_baseline_service_image_overrides
        or explicit_rollback_service_image_overrides
    ):
        parser.error(
            "published-tag mode cannot be combined with explicit per-service image "
            "overrides; use either --baseline-tag/--rollback-tag or "
            "--baseline-service-image/--rollback-service-image"
        )

    published_tag_preflight_summary: dict[str, Any] | None = None
    published_tag_preflight_artifact_dir: str | None = None
    auth_hybrid_truth_preflight_summary: dict[str, Any] | None = None
    auth_hybrid_truth_preflight_artifact_dir: str | None = None
    (
        auth_hybrid_truth_preflight_summary,
        auth_hybrid_truth_preflight_artifact_dir,
    ) = audit_auth_hybrid_truth_readiness(
        artifact_dir=artifact_dir,
        env_file=args.env_file,
        log_path=log_path,
    )
    if not auth_hybrid_truth_preflight_summary.get("stop_line", {}).get(
        "auth_hybrid_truth_audit_ready",
        False,
    ):
        raise RuntimeError(
            "auth-hybrid truth preflight failed: "
            + auth_hybrid_truth_preflight_summary.get(
                "conclusion",
                "unknown auth-hybrid truth audit failure",
            )
            + f" (artifact: {auth_hybrid_truth_preflight_artifact_dir})"
        )
    if published_tag_mode:
        (
            published_tag_preflight_summary,
            published_tag_preflight_artifact_dir,
        ) = audit_published_tag_rollout_readiness(
            baseline_tag=args.baseline_tag,
            rollback_tag=args.rollback_tag,
            runtime_services=runtime_services,
            image_namespace=args.image_namespace,
            artifact_dir=artifact_dir,
            env_file=args.env_file,
            log_path=log_path,
        )
        if not published_tag_preflight_summary.get("stop_line", {}).get(
            "published_tag_rollback_ready",
            False,
        ):
            raise RuntimeError(
                "published-tag rollback preflight failed: "
                + published_tag_preflight_summary.get(
                    "conclusion",
                    "unknown published-release audit failure",
                )
                + f" (artifact: {published_tag_preflight_artifact_dir})"
            )
        baseline_service_image_overrides = service_image_overrides_for_git_tag(
            runtime_services,
            git_tag=args.baseline_tag,
            image_namespace=args.image_namespace,
        )
        rollback_service_image_overrides = service_image_overrides_for_git_tag(
            runtime_services,
            git_tag=args.rollback_tag,
            image_namespace=args.image_namespace,
        )
    else:
        baseline_service_image_overrides = explicit_baseline_service_image_overrides
        rollback_service_image_overrides = explicit_rollback_service_image_overrides
    baseline_env_overrides = {
        SERVICE_IMAGE_ENV[service]: image_ref
        for service, image_ref in baseline_service_image_overrides.items()
    }
    rollback_env_overrides = {
        SERVICE_IMAGE_ENV[service]: image_ref
        for service, image_ref in rollback_service_image_overrides.items()
    }
    baseline_env = materialize_effective_env(
        args.env_file,
        artifact_dir=artifact_dir,
        explicit_overrides=baseline_env_overrides,
        output_name="compose-effective-baseline.env",
    )
    rollback_env = materialize_effective_env(
        args.env_file,
        artifact_dir=artifact_dir,
        explicit_overrides=rollback_env_overrides,
        output_name="compose-effective-rollback.env",
    )
    verified_baseline_service_images = verify_service_image_overrides(
        baseline_service_image_overrides,
        env_file=str(baseline_env.path),
        log_path=log_path,
    )
    verified_rollback_service_images = verify_service_image_overrides(
        rollback_service_image_overrides,
        env_file=str(rollback_env.path),
        log_path=log_path,
    )

    initial_up_cmd = build_compose_up_command(
        str(baseline_env.path),
        services=ALL_SERVICES,
        build=args.build,
        no_build=not args.build,
    )
    run_command(
        ["docker", "compose", "--env-file", str(baseline_env.path), "down", "--remove-orphans"],
        env_file=str(baseline_env.path),
        log_path=log_path,
        check=False,
    )
    run_command(initial_up_cmd, env_file=str(baseline_env.path), log_path=log_path)
    current = wait_for_services_healthy(
        ALL_SERVICES,
        env_file=str(baseline_env.path),
        log_path=log_path,
        timeout_seconds=args.timeout_seconds,
    )

    step_results: list[dict[str, Any]] = []
    (artifact_dir / "initial-ps.json").write_text(
        json.dumps({k: asdict(v) for k, v in current.items()}, indent=2, ensure_ascii=False)
    )

    initial_service_images = {
        service: current[service].image
        for service in runtime_services
        if service in current
    }
    initial_service_image_ids = {
        service: current[service].image_id
        for service in runtime_services
        if service in current
    }

    for index, service in enumerate(runtime_services, start=1):
        before = current
        step_env_path = (
            rollback_env.path
            if service in rollback_service_image_overrides
            else baseline_env.path
        )
        step_cmd = build_compose_up_command(
            str(step_env_path),
            services=[service],
            no_build=True,
            no_deps=True,
            force_recreate=True,
        )
        run_command(step_cmd, env_file=str(step_env_path), log_path=log_path)
        current = wait_for_services_healthy(
            ALL_SERVICES,
            env_file=str(step_env_path),
            log_path=log_path,
            timeout_seconds=args.timeout_seconds,
        )
        changed_runtime_services = summarize_changed_services(before, current, RUNTIME_SERVICES)
        changed_dependency_services = summarize_changed_services(
            before, current, DEPENDENCY_SERVICES
        )
        if changed_runtime_services != [service]:
            raise RuntimeError(
                f"expected only {service} runtime container id to change, "
                f"got {changed_runtime_services}"
            )
        if changed_dependency_services:
            raise RuntimeError(
                "expected dependency services to remain unchanged, got "
                f"{changed_dependency_services}"
            )
        image_changed = before[service].image_id != current[service].image_id
        step_snapshot_path = artifact_dir / f"step-{index:02d}-{service}-ps.json"
        step_snapshot_path.write_text(
            json.dumps({k: asdict(v) for k, v in current.items()}, indent=2, ensure_ascii=False)
        )
        step_results.append(
            {
                "service": service,
                "before_container_id": before[service].container_id,
                "after_container_id": current[service].container_id,
                "before_image": before[service].image,
                "after_image": current[service].image,
                "before_image_id": before[service].image_id,
                "after_image_id": current[service].image_id,
                "image_changed": image_changed,
                "changed_runtime_services": changed_runtime_services,
                "changed_dependency_services": changed_dependency_services,
                "step_env_file": display_path(Path(step_env_path)),
                "unchanged_runtime_services": [
                    candidate for candidate in runtime_services if candidate != service
                ],
                "snapshot_path": display_path(step_snapshot_path),
            }
        )

    changed_image_services = {
        step["service"]
        for step in step_results
        if step.get("image_changed")
    }
    image_tag_rollback_proof = image_tag_rollback_proof_satisfied(
        rollback_service_image_overrides,
        changed_image_services,
    )
    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "env_file": args.env_file,
        "baseline_effective_env_file": display_path(baseline_env.path),
        "rollback_effective_env_file": display_path(rollback_env.path),
        "effective_env_rewrites": baseline_env.rewrites,
        "baseline_effective_env_overrides": baseline_env.overrides,
        "rollback_effective_env_overrides": rollback_env.overrides,
        "build": args.build,
        "artifact_dir": display_path(artifact_dir),
        "services": runtime_services,
        "dependency_services": DEPENDENCY_SERVICES,
        "initial_service_images": initial_service_images,
        "initial_service_image_ids": initial_service_image_ids,
        "baseline_service_image_overrides": baseline_service_image_overrides,
        "rollback_service_image_overrides": rollback_service_image_overrides,
        "verified_baseline_service_images": verified_baseline_service_images,
        "verified_rollback_service_images": verified_rollback_service_images,
        "changed_image_services": sorted(changed_image_services),
        "initial_snapshot_path": display_path(artifact_dir / "initial-ps.json"),
        "auth_hybrid_truth_preflight_artifact_dir": auth_hybrid_truth_preflight_artifact_dir,
        "auth_hybrid_truth_preflight_summary": auth_hybrid_truth_preflight_summary,
        "published_tag_preflight_artifact_dir": published_tag_preflight_artifact_dir,
        "published_tag_preflight_summary": published_tag_preflight_summary,
        "step_results": step_results,
        "stop_line": {
            "broad_public_api_cutover": False,
            "storage_artifact_handoff": False,
            "python_retirement": False,
            "auth_hybrid_truth_audit_ready": auth_hybrid_truth_preflight_summary.get(
                "stop_line",
                {},
            ).get("auth_hybrid_truth_audit_ready", False),
            "image_tag_rollback_proof": image_tag_rollback_proof,
        },
        "keep_running": args.keep_running,
    }
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False))
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    if not args.keep_running:
        run_command(
            [
                "docker",
                "compose",
                "--env-file",
                str(rollback_env.path if rollback_service_image_overrides else baseline_env.path),
                "down",
                "--remove-orphans",
            ],
            env_file=str(rollback_env.path if rollback_service_image_overrides else baseline_env.path),
            log_path=log_path,
            check=False,
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
