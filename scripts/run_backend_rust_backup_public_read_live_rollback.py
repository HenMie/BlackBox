#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import socket
import sys
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from run_backend_rust_deploy_unit_restart_drill import (
    build_compose_up_command,
    display_path,
    materialize_effective_env,
    parse_env_file,
    run_command,
    wait_for_services_healthy,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ENV_FILE = ".env.dev"
DEFAULT_COMPOSE_PROJECT = "blackbox-backup-read-rollback-drill"
DEFAULT_GATEWAY_PORT = 4301
DEFAULT_TIMEOUT_SECONDS = 600
DEFAULT_PASSWORD = "TestPassword123!"
DEFAULT_DEV_FALLBACK_EMAIL = "test@test.com"
DEFAULT_DEV_FALLBACK_PASSWORD = "test1234"
REQUIRED_SERVICES = [
    "postgres",
    "redis",
    "blackbox-rust-api",
    "blackbox-rust-memory-writeback-worker",
    "blackbox-rust-memory-rebuild-worker",
    "blackbox-api",
    "blackbox-frontend",
    "blackbox-gateway",
]
AUTH_HYBRID_AUDIT = REPO_ROOT / "scripts" / "audit_backend_rust_auth_hybrid_truth.py"
BACKUP_PUBLIC_READ_HYBRID_AUDIT = (
    REPO_ROOT / "scripts" / "audit_backend_rust_backup_public_read_hybrid_truth.py"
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
        / f"backend-rust-backup-public-read-live-rollback-{now_utc_compact()}"
    )
    artifact_dir.mkdir(parents=True, exist_ok=True)
    return artifact_dir


def write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def request_json(
    method: str,
    url: str,
    *,
    data: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    timeout: float = 30.0,
) -> dict[str, Any]:
    body = None
    request_headers = {"Accept": "application/json"}
    if data is not None:
        body = json.dumps(data).encode("utf-8")
        request_headers["Content-Type"] = "application/json"
    if headers:
        request_headers.update(headers)
    request = urllib.request.Request(url, data=body, headers=request_headers, method=method.upper())
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw_text = response.read().decode("utf-8")
            parsed_body: Any = json.loads(raw_text) if raw_text else None
            return {
                "status_code": response.getcode(),
                "headers": dict(response.info().items()),
                "body": parsed_body,
            }
    except urllib.error.HTTPError as exc:
        raw_text = exc.read().decode("utf-8")
        try:
            parsed_body = json.loads(raw_text) if raw_text else None
        except json.JSONDecodeError:
            parsed_body = raw_text
        return {
            "status_code": exc.code,
            "headers": dict(exc.headers.items()),
            "body": parsed_body,
        }


def is_local_port_available(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind(("127.0.0.1", port))
        except OSError:
            return False
    return True


def resolve_gateway_port(preferred_port: int) -> tuple[int, bool]:
    if is_local_port_available(preferred_port):
        return preferred_port, False
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        chosen = sock.getsockname()[1]
    return chosen, True


def run_preflight_audit(
    script: Path,
    *,
    artifact_dir: Path,
    env_file: str,
    log_path: Path,
    key: str,
) -> tuple[dict[str, Any], str]:
    audit_dir = artifact_dir / key
    run_command(
        [sys.executable, str(script), "--artifacts-dir", str(audit_dir)],
        env_file=env_file,
        log_path=log_path,
        check=False,
    )
    summary_path = audit_dir / "summary.json"
    if not summary_path.exists():
        raise RuntimeError(f"preflight audit missing summary: {display_path(summary_path)}")
    summary = json.loads(summary_path.read_text())
    ready_key = next((name for name in summary.get("stop_line", {}) if name.endswith("_ready")), None)
    if ready_key is None or not summary["stop_line"].get(ready_key, False):
        raise RuntimeError(
            f"preflight audit failed for {script.name}: {summary.get('conclusion', 'unknown failure')}"
        )
    return summary, display_path(audit_dir)


def auth_headers(access_token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {access_token}"}


def get_register_status(base_url: str) -> dict[str, Any]:
    response = request_json("GET", f"{base_url}/api/v1/auth/register-status")
    if response["status_code"] != 200:
        raise RuntimeError(f"register-status failed: {response}")
    return response


def login(base_url: str, email: str, password: str) -> str:
    response = request_json(
        "POST",
        f"{base_url}/api/v1/auth/login",
        data={"email": email, "password": password},
    )
    if response["status_code"] != 200:
        raise RuntimeError(f"login failed for {email}: {response}")
    token = response.get("body", {}).get("access_token")
    if not isinstance(token, str) or len(token) < 10:
        raise RuntimeError(f"login returned invalid access token for {email}")
    return token


def register(base_url: str, email: str, password: str, username: str) -> str:
    response = request_json(
        "POST",
        f"{base_url}/api/v1/auth/register",
        data={"email": email, "password": password, "username": username},
    )
    if response["status_code"] != 201:
        raise RuntimeError(f"register failed for {email}: {response}")
    token = response.get("body", {}).get("access_token")
    if not isinstance(token, str) or len(token) < 10:
        raise RuntimeError(f"register returned invalid access token for {email}")
    return token


def resolve_auth_context(
    *,
    base_url: str,
    env_values: dict[str, str],
    artifact_dir: Path,
) -> tuple[str, dict[str, Any]]:
    register_status = get_register_status(base_url)
    write_json(artifact_dir / "00-register-status.json", register_status)

    env_email = os.environ.get("BACKUP_PUBLIC_READ_TEST_EMAIL", "").strip()
    env_password = os.environ.get("BACKUP_PUBLIC_READ_TEST_PASSWORD", "").strip()
    if env_email and env_password:
        token = login(base_url, env_email, env_password)
        context = {
            "strategy": "env_credentials",
            "email": env_email,
            "register_status_allow_public_registration": register_status["body"]["allow_public_registration"],
            "access_token_redacted": True,
        }
        write_json(artifact_dir / "01-auth-context.json", context)
        return token, context

    if bool(register_status["body"]["allow_public_registration"]):
        suffix = now_utc_compact().lower()
        email = f"backup-read-rollback-{suffix}@test.com"
        username = f"backup-read-{suffix}"
        token = register(base_url, email, DEFAULT_PASSWORD, username)
        context = {
            "strategy": "gateway_register",
            "email": email,
            "username": username,
            "register_status_allow_public_registration": True,
            "access_token_redacted": True,
        }
        write_json(artifact_dir / "01-auth-context.json", context)
        return token, context

    fallback_email = env_values.get("ADMIN_EMAIL", "").strip().lower()
    if fallback_email == DEFAULT_DEV_FALLBACK_EMAIL:
        token = login(base_url, DEFAULT_DEV_FALLBACK_EMAIL, DEFAULT_DEV_FALLBACK_PASSWORD)
        context = {
            "strategy": "repo_local_dev_fallback",
            "email": DEFAULT_DEV_FALLBACK_EMAIL,
            "register_status_allow_public_registration": False,
            "access_token_redacted": True,
        }
        write_json(artifact_dir / "01-auth-context.json", context)
        return token, context

    raise RuntimeError(
        "public registration is disabled and no BACKUP_PUBLIC_READ_TEST_EMAIL/PASSWORD or repo-local fallback credentials are available"
    )


def capture_gateway_runtime_env(
    *,
    container_id: str,
    env_file: str,
    log_path: Path,
    output_path: Path,
) -> dict[str, str]:
    completed = run_command(
        [
            "docker",
            "exec",
            container_id,
            "/bin/sh",
            "-lc",
            "printf 'BACKUP_READ_API_UPSTREAM=%s\nDEFAULT_API_UPSTREAM=%s\nAUTH_API_UPSTREAM=%s\n' \"$BACKUP_READ_API_UPSTREAM\" \"$DEFAULT_API_UPSTREAM\" \"$AUTH_API_UPSTREAM\"",
        ],
        env_file=env_file,
        log_path=log_path,
    )
    output_path.write_text(completed.stdout, encoding="utf-8")
    env_map: dict[str, str] = {}
    for line in completed.stdout.splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            env_map[key] = value
    return env_map


def run_probe_stage(
    *,
    base_url: str,
    access_token: str,
    artifact_dir: Path,
    prefix: str,
) -> dict[str, Any]:
    headers = auth_headers(access_token)
    backups = request_json("GET", f"{base_url}/api/v1/data/backups", headers=headers)
    exports = request_json("GET", f"{base_url}/api/v1/data/exports", headers=headers)
    missing_job_id = str(uuid.uuid4())
    missing = request_json(
        "GET",
        f"{base_url}/api/v1/data/jobs/{missing_job_id}",
        headers=headers,
    )

    write_json(artifact_dir / f"{prefix}-backups.json", backups)
    write_json(artifact_dir / f"{prefix}-exports.json", exports)
    write_json(artifact_dir / f"{prefix}-missing-job.json", {"job_id": missing_job_id, **missing})

    backups_body = backups.get("body", {}) if isinstance(backups.get("body"), dict) else {}
    exports_body = exports.get("body", {}) if isinstance(exports.get("body"), dict) else {}
    missing_body = missing.get("body", {}) if isinstance(missing.get("body"), dict) else {}

    if backups["status_code"] != 200 or not isinstance(backups_body.get("backups"), list):
        raise RuntimeError(f"backup list probe failed for {prefix}: {backups}")
    if exports["status_code"] != 200 or not isinstance(exports_body.get("exports"), list):
        raise RuntimeError(f"export history probe failed for {prefix}: {exports}")
    if missing["status_code"] != 404 or missing_body.get("detail") != "Async Job not found":
        raise RuntimeError(f"missing-job probe failed for {prefix}: {missing}")

    return {
        "prefix": prefix,
        "backups_status": backups["status_code"],
        "backups_count": len(backups_body.get("backups", [])),
        "exports_status": exports["status_code"],
        "exports_count": len(exports_body.get("exports", [])),
        "missing_job_status": missing["status_code"],
        "missing_job_detail": missing_body.get("detail"),
        "missing_job_id": missing_job_id,
        "artifact_files": {
            "backups": display_path(artifact_dir / f"{prefix}-backups.json"),
            "exports": display_path(artifact_dir / f"{prefix}-exports.json"),
            "missing_job": display_path(artifact_dir / f"{prefix}-missing-job.json"),
        },
    }


def ensure_only_gateway_changed(before: dict[str, Any], after: dict[str, Any]) -> list[str]:
    changed: list[str] = []
    for service in REQUIRED_SERVICES:
        before_id = before[service].container_id
        after_id = after[service].container_id
        if before_id != after_id:
            changed.append(service)
    if changed != ["blackbox-gateway"]:
        raise RuntimeError(f"expected only blackbox-gateway to change container id, got {changed}")
    return changed


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run a live gateway-only rollback/restore drill for the narrow backup public-read GET-family hybrid.",
    )
    parser.add_argument("--env-file", default=DEFAULT_ENV_FILE)
    parser.add_argument("--artifacts-dir", type=Path)
    parser.add_argument("--timeout-seconds", type=int, default=DEFAULT_TIMEOUT_SECONDS)
    parser.add_argument("--gateway-port", type=int, default=DEFAULT_GATEWAY_PORT)
    parser.add_argument("--compose-project-name", default=DEFAULT_COMPOSE_PROJECT)
    parser.add_argument("--build", action="store_true")
    parser.add_argument("--keep-running", action="store_true")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    log_path = artifact_dir / "commands.log"
    source_env_path = (REPO_ROOT / args.env_file).resolve()
    env_values = parse_env_file(source_env_path)
    backend_port = env_values.get("BACKEND_PORT", "8000")
    rust_api_port = env_values.get("RUST_API_PORT", "8080")
    python_upstream = f"blackbox-api:{backend_port}"
    rust_upstream = f"blackbox-rust-api:{rust_api_port}"
    gateway_port, gateway_port_auto_selected = resolve_gateway_port(args.gateway_port)
    gateway_origin = f"http://127.0.0.1:{gateway_port}"

    os.environ["COMPOSE_PROJECT_NAME"] = args.compose_project_name

    compose_project_name = args.compose_project_name
    baseline_overrides = {
        "BLACKBOX_ENV_FILE": args.env_file,
        "FRONTEND_PORT": str(gateway_port),
        "BACKUP_READ_API_UPSTREAM": rust_upstream,
        "COMPOSE_PROJECT_NAME": compose_project_name,
    }
    rollback_overrides = {
        "BLACKBOX_ENV_FILE": args.env_file,
        "FRONTEND_PORT": str(gateway_port),
        "BACKUP_READ_API_UPSTREAM": python_upstream,
        "COMPOSE_PROJECT_NAME": compose_project_name,
    }

    baseline_env = materialize_effective_env(
        args.env_file,
        artifact_dir=artifact_dir,
        explicit_overrides=baseline_overrides,
        output_name="compose-effective-baseline.env",
    )
    rollback_env = materialize_effective_env(
        args.env_file,
        artifact_dir=artifact_dir,
        explicit_overrides=rollback_overrides,
        output_name="compose-effective-rollback.env",
    )

    auth_preflight_summary, auth_preflight_dir = run_preflight_audit(
        AUTH_HYBRID_AUDIT,
        artifact_dir=artifact_dir,
        env_file=str(baseline_env.path),
        log_path=log_path,
        key="auth-hybrid-truth-audit",
    )
    backup_preflight_summary, backup_preflight_dir = run_preflight_audit(
        BACKUP_PUBLIC_READ_HYBRID_AUDIT,
        artifact_dir=artifact_dir,
        env_file=str(baseline_env.path),
        log_path=log_path,
        key="backup-public-read-hybrid-truth-audit",
    )

    run_command(
        ["docker", "compose", "--env-file", str(baseline_env.path), "down", "--remove-orphans"],
        env_file=str(baseline_env.path),
        log_path=log_path,
        check=False,
    )
    run_command(
        build_compose_up_command(
            str(baseline_env.path),
            services=REQUIRED_SERVICES,
            build=args.build,
        ),
        env_file=str(baseline_env.path),
        log_path=log_path,
    )
    baseline_snapshot = wait_for_services_healthy(
        REQUIRED_SERVICES,
        env_file=str(baseline_env.path),
        log_path=log_path,
        timeout_seconds=args.timeout_seconds,
    )
    write_json(
        artifact_dir / "initial-ps.json",
        {service: baseline_snapshot[service].__dict__ for service in REQUIRED_SERVICES},
    )

    access_token, auth_context = resolve_auth_context(
        base_url=gateway_origin,
        env_values=env_values,
        artifact_dir=artifact_dir,
    )

    baseline_runtime_env = capture_gateway_runtime_env(
        container_id=baseline_snapshot["blackbox-gateway"].container_id,
        env_file=str(baseline_env.path),
        log_path=log_path,
        output_path=artifact_dir / "10-baseline-gateway-env.txt",
    )
    if baseline_runtime_env.get("BACKUP_READ_API_UPSTREAM") != rust_upstream:
        raise RuntimeError(f"baseline gateway env drifted: {baseline_runtime_env}")
    if baseline_runtime_env.get("DEFAULT_API_UPSTREAM") != python_upstream:
        raise RuntimeError(f"baseline default upstream drifted: {baseline_runtime_env}")
    baseline_probes = run_probe_stage(
        base_url=gateway_origin,
        access_token=access_token,
        artifact_dir=artifact_dir,
        prefix="11-baseline-rust",
    )

    run_command(
        build_compose_up_command(
            str(rollback_env.path),
            services=["blackbox-gateway"],
            no_deps=True,
            force_recreate=True,
        ),
        env_file=str(rollback_env.path),
        log_path=log_path,
    )
    rollback_snapshot = wait_for_services_healthy(
        REQUIRED_SERVICES,
        env_file=str(rollback_env.path),
        log_path=log_path,
        timeout_seconds=args.timeout_seconds,
    )
    write_json(
        artifact_dir / "step-01-rollback-to-python-ps.json",
        {service: rollback_snapshot[service].__dict__ for service in REQUIRED_SERVICES},
    )
    rollback_changed = ensure_only_gateway_changed(baseline_snapshot, rollback_snapshot)
    rollback_runtime_env = capture_gateway_runtime_env(
        container_id=rollback_snapshot["blackbox-gateway"].container_id,
        env_file=str(rollback_env.path),
        log_path=log_path,
        output_path=artifact_dir / "20-rollback-gateway-env.txt",
    )
    if rollback_runtime_env.get("BACKUP_READ_API_UPSTREAM") != python_upstream:
        raise RuntimeError(f"rollback gateway env drifted: {rollback_runtime_env}")
    if rollback_runtime_env.get("DEFAULT_API_UPSTREAM") != python_upstream:
        raise RuntimeError(f"rollback default upstream drifted: {rollback_runtime_env}")
    rollback_probes = run_probe_stage(
        base_url=gateway_origin,
        access_token=access_token,
        artifact_dir=artifact_dir,
        prefix="21-rollback-python",
    )

    run_command(
        build_compose_up_command(
            str(baseline_env.path),
            services=["blackbox-gateway"],
            no_deps=True,
            force_recreate=True,
        ),
        env_file=str(baseline_env.path),
        log_path=log_path,
    )
    restored_snapshot = wait_for_services_healthy(
        REQUIRED_SERVICES,
        env_file=str(baseline_env.path),
        log_path=log_path,
        timeout_seconds=args.timeout_seconds,
    )
    write_json(
        artifact_dir / "step-02-restore-to-rust-ps.json",
        {service: restored_snapshot[service].__dict__ for service in REQUIRED_SERVICES},
    )
    restore_changed = ensure_only_gateway_changed(rollback_snapshot, restored_snapshot)
    restored_runtime_env = capture_gateway_runtime_env(
        container_id=restored_snapshot["blackbox-gateway"].container_id,
        env_file=str(baseline_env.path),
        log_path=log_path,
        output_path=artifact_dir / "30-restored-gateway-env.txt",
    )
    if restored_runtime_env.get("BACKUP_READ_API_UPSTREAM") != rust_upstream:
        raise RuntimeError(f"restored gateway env drifted: {restored_runtime_env}")
    if restored_runtime_env.get("DEFAULT_API_UPSTREAM") != python_upstream:
        raise RuntimeError(f"restored default upstream drifted: {restored_runtime_env}")
    restored_probes = run_probe_stage(
        base_url=gateway_origin,
        access_token=access_token,
        artifact_dir=artifact_dir,
        prefix="31-restored-rust",
    )

    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "artifact_dir": display_path(artifact_dir),
        "compose_project_name": args.compose_project_name,
        "gateway_origin": gateway_origin,
        "gateway_port": gateway_port,
        "gateway_port_auto_selected": gateway_port_auto_selected,
        "env_file": args.env_file,
        "baseline_effective_env_file": display_path(baseline_env.path),
        "rollback_effective_env_file": display_path(rollback_env.path),
        "effective_env_rewrites": baseline_env.rewrites,
        "baseline_overrides": baseline_env.overrides,
        "rollback_overrides": rollback_env.overrides,
        "auth_hybrid_truth_preflight_artifact_dir": auth_preflight_dir,
        "auth_hybrid_truth_preflight_summary": auth_preflight_summary,
        "backup_public_read_truth_preflight_artifact_dir": backup_preflight_dir,
        "backup_public_read_truth_preflight_summary": backup_preflight_summary,
        "auth_context": auth_context,
        "upstreams": {
            "baseline_backup_read_api_upstream": rust_upstream,
            "rollback_backup_read_api_upstream": python_upstream,
            "restored_backup_read_api_upstream": rust_upstream,
            "default_api_upstream": python_upstream,
        },
        "container_ids": {
            "baseline": {
                service: baseline_snapshot[service].container_id for service in REQUIRED_SERVICES
            },
            "after_python_rollback": {
                service: rollback_snapshot[service].container_id for service in REQUIRED_SERVICES
            },
            "after_rust_restore": {
                service: restored_snapshot[service].container_id for service in REQUIRED_SERVICES
            },
        },
        "gateway_runtime_env": {
            "baseline": baseline_runtime_env,
            "after_python_rollback": rollback_runtime_env,
            "after_rust_restore": restored_runtime_env,
        },
        "changed_runtime_services": {
            "rollback_to_python": rollback_changed,
            "restore_to_rust": restore_changed,
        },
        "probe_results": {
            "baseline_rust": baseline_probes,
            "rollback_python": rollback_probes,
            "restored_rust": restored_probes,
        },
        "snapshot_paths": {
            "baseline": display_path(artifact_dir / "initial-ps.json"),
            "rollback_to_python": display_path(artifact_dir / "step-01-rollback-to-python-ps.json"),
            "restore_to_rust": display_path(artifact_dir / "step-02-restore-to-rust-ps.json"),
        },
        "build": args.build,
        "keep_running": args.keep_running,
        "stop_line": {
            "route_family_specific_live_rollback": True,
            "broad_public_api_cutover": False,
            "backup_export_restore_write_handoff": False,
            "download_file_serving_handoff": False,
            "storage_artifact_handoff": False,
            "phase5_decommission": False,
            "python_retirement": False,
        },
    }
    write_json(artifact_dir / "summary.json", summary)
    print(json.dumps(summary, indent=2, ensure_ascii=False))

    if not args.keep_running:
        run_command(
            ["docker", "compose", "--env-file", str(baseline_env.path), "down", "--remove-orphans"],
            env_file=str(baseline_env.path),
            log_path=log_path,
            check=False,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
