#!/usr/bin/env python3
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import socket
import sys
import time
import urllib.error
import urllib.request
import uuid
from dataclasses import asdict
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
display_path = _RESTART_MODULE.display_path
parse_env_file = _RESTART_MODULE.parse_env_file
run_command = _RESTART_MODULE.run_command
snapshot_services = _RESTART_MODULE.snapshot_services
wait_for_services_healthy = _RESTART_MODULE.wait_for_services_healthy

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ENTRYPOINT_SUMMARY = (
    REPO_ROOT
    / ".omx/artifacts/phase-e-local-artifact-worker-drill-entrypoint-20260422/summary.json"
)
DEFAULT_TIMEOUT_SECONDS = 120
DEFAULT_MAX_POLLS = 20
DEFAULT_POLL_INTERVAL_SECONDS = 1.0
DEFAULT_PASSWORD = "TestPassword123!"
DEFAULT_DEV_FALLBACK_EMAIL = "test@test.com"
DEFAULT_DEV_FALLBACK_PASSWORD = "test1234"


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
        / f"phase-e-fresh-live-artifact-worker-smoke-{now_utc_compact()}"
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
            raw_bytes = response.read()
            raw_text = raw_bytes.decode("utf-8")
            parsed_body: Any = json.loads(raw_text) if raw_text else None
            return {
                "status": response.getcode(),
                "headers": dict(response.info().items()),
                "body": parsed_body,
                "raw": raw_text,
            }
    except urllib.error.HTTPError as exc:
        raw_bytes = exc.read()
        raw_text = raw_bytes.decode("utf-8")
        try:
            parsed_body = json.loads(raw_text) if raw_text else None
        except json.JSONDecodeError:
            parsed_body = raw_text
        return {
            "status": exc.code,
            "headers": dict(exc.headers.items()),
            "body": parsed_body,
            "raw": raw_text,
        }


def request_bytes(
    method: str,
    url: str,
    *,
    headers: dict[str, str] | None = None,
    timeout: float = 30.0,
) -> dict[str, Any]:
    request_headers = {"Accept": "*/*"}
    if headers:
        request_headers.update(headers)
    request = urllib.request.Request(url, headers=request_headers, method=method.upper())
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read()
            return {
                "status": response.getcode(),
                "headers": dict(response.info().items()),
                "body_bytes": len(body),
            }
    except urllib.error.HTTPError as exc:
        body = exc.read()
        return {
            "status": exc.code,
            "headers": dict(exc.headers.items()),
            "body_bytes": len(body),
        }


def auth_headers(access_token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {access_token}"}


def redact_auth_record(record: dict[str, Any]) -> dict[str, Any]:
    redacted = json.loads(json.dumps(record))
    body = redacted.get("body")
    if isinstance(body, dict):
        if "access_token" in body:
            body["access_token"] = "<redacted>"
        if "refresh_token" in body:
            body["refresh_token"] = "<redacted>"
    if "raw" in redacted:
        redacted["raw"] = "<redacted>"
    return redacted


def login(base_url: str, email: str, password: str) -> tuple[str, dict[str, Any]]:
    response = request_json(
        "POST",
        f"{base_url}/api/v1/auth/login",
        data={"email": email, "password": password},
    )
    if response["status"] != 200:
        raise RuntimeError(f"login failed for {email}: {response}")
    token = response.get("body", {}).get("access_token")
    if not isinstance(token, str) or len(token) < 10:
        raise RuntimeError(f"login returned invalid access token for {email}")
    return token, response


def register(base_url: str, email: str, password: str, username: str) -> tuple[str, dict[str, Any]]:
    response = request_json(
        "POST",
        f"{base_url}/api/v1/auth/register",
        data={"email": email, "password": password, "username": username},
    )
    if response["status"] != 201:
        raise RuntimeError(f"register failed for {email}: {response}")
    token = response.get("body", {}).get("access_token")
    if not isinstance(token, str) or len(token) < 10:
        raise RuntimeError(f"register returned invalid access token for {email}")
    return token, response


def resolve_auth_context(
    *,
    base_url: str,
    env_values: dict[str, str],
    artifact_dir: Path,
) -> tuple[str, dict[str, Any]]:
    register_status = request_json("GET", f"{base_url}/api/v1/auth/register-status")
    if register_status["status"] != 200:
        raise RuntimeError(f"register-status failed: {register_status}")

    env_email = os.environ.get("PHASE_E_FRESH_SMOKE_TEST_EMAIL", "").strip()
    env_password = os.environ.get("PHASE_E_FRESH_SMOKE_TEST_PASSWORD", "").strip()
    if env_email and env_password:
        token, response = login(base_url, env_email, env_password)
        redacted = redact_auth_record(response)
        redacted["probe_email"] = env_email
        write_json(artifact_dir / "01-login-redacted.json", redacted)
        return token, {"email": env_email, "strategy": "env_credentials"}

    allow_public = register_status.get("body", {}).get("allow_public_registration")
    if not isinstance(allow_public, bool):
        raise RuntimeError(
            "register-status allow_public_registration must be a boolean"
        )
    if allow_public:
        suffix = f"{int(time.time())}-{uuid.uuid4().hex[:8]}"
        email = f"phase-e-fresh-{suffix}@example.com"
        username = f"phase-e-fresh-{suffix}"
        token, response = register(base_url, email, DEFAULT_PASSWORD, username)
        redacted = redact_auth_record(response)
        redacted["probe_email"] = email
        write_json(artifact_dir / "01-register-redacted.json", redacted)
        return token, {"email": email, "strategy": "gateway_register"}

    fallback_email = env_values.get("ADMIN_EMAIL", "").strip().lower()
    if fallback_email == DEFAULT_DEV_FALLBACK_EMAIL:
        token, response = login(
            base_url,
            DEFAULT_DEV_FALLBACK_EMAIL,
            DEFAULT_DEV_FALLBACK_PASSWORD,
        )
        redacted = redact_auth_record(response)
        redacted["probe_email"] = DEFAULT_DEV_FALLBACK_EMAIL
        write_json(artifact_dir / "01-login-redacted.json", redacted)
        return token, {"email": DEFAULT_DEV_FALLBACK_EMAIL, "strategy": "repo_local_dev_fallback"}

    raise RuntimeError(
        "public registration is disabled and no PHASE_E_FRESH_SMOKE_TEST_EMAIL/PASSWORD "
        "or repo-local fallback credentials are available"
    )


def load_drill_context(summary: dict[str, Any]) -> dict[str, Any]:
    env_path = Path(summary["env_output_path"])
    override_path = Path(summary["override_output_path"])
    project_name = summary["effective_env_overrides"]["COMPOSE_PROJECT_NAME"]
    frontend_port = int(summary["effective_env_overrides"]["FRONTEND_PORT"])
    base_url = f"http://127.0.0.1:{frontend_port}"
    local_images = {
        "rust_export_worker": env_path.read_text().split("BLACKBOX_RUST_EXPORT_WORKER_IMAGE=", 1)[1].splitlines()[0],
        "rust_backup_worker": env_path.read_text().split("BLACKBOX_RUST_BACKUP_WORKER_IMAGE=", 1)[1].splitlines()[0],
        "rust_api": env_path.read_text().split("BLACKBOX_RUST_API_IMAGE=", 1)[1].splitlines()[0],
        "gateway": env_path.read_text().split("BLACKBOX_GATEWAY_IMAGE=", 1)[1].splitlines()[0],
    }
    return {
        "env_path": env_path,
        "override_path": override_path,
        "project_name": project_name,
        "frontend_port": frontend_port,
        "base_url": base_url,
        "tmp_root": Path(summary["tmp_root"]),
        "services": list(summary["services"]["all"]),
        "local_images": local_images,
    }


def assert_local_image_runtime(
    *,
    compose_project_name: str,
    env_file: str,
    log_path: Path,
    expected_images: dict[str, str],
) -> dict[str, Any]:
    snapshots = snapshot_services(env_file, log_path)
    service_map = {
        "gateway": "blackbox-gateway",
        "rust_api": "blackbox-rust-api",
        "rust_export_worker": "blackbox-rust-export-worker",
        "rust_backup_worker": "blackbox-rust-backup-worker",
    }
    result: dict[str, Any] = {"services": {}, "all_expected_images_match": True}
    for key, service in service_map.items():
        snap = snapshots.get(service)
        if snap is None:
            raise RuntimeError(f"required service missing from compose snapshot: {service}")
        expected = expected_images[key]
        actual = snap.image
        matches = actual == expected
        result["services"][service] = {
            "container_id": snap.container_id,
            "image": actual,
            "expected_image": expected,
            "state": snap.state,
            "health": snap.health,
            "matches_expected_local_image": matches,
        }
        result["all_expected_images_match"] = (
            result["all_expected_images_match"] and matches
        )
    write_json(
        log_path.parent / "00-runtime-snapshot.json",
        {
            "compose_project_name": compose_project_name,
            "snapshot": {name: asdict(snap) for name, snap in snapshots.items()},
            "local_image_check": result,
        },
    )
    if not result["all_expected_images_match"]:
        raise RuntimeError(f"fresh smoke stack is not using expected local images: {result}")
    return result


def find_single_artifact(root: Path, filename: str) -> Path | None:
    matches = list(root.rglob(filename))
    if not matches:
        return None
    if len(matches) > 1:
        matches.sort()
    return matches[0]


def describe_file(path: Path) -> str:
    stat = path.stat()
    return f"{path.as_posix()}\nsize_bytes={stat.st_size}\nmtime={datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat()}\n"


def poll_export_until_complete(
    *,
    base_url: str,
    access_token: str,
    job_id: str,
    artifact_dir: Path,
    max_polls: int,
    poll_interval_seconds: float,
) -> list[dict[str, Any]]:
    headers = auth_headers(access_token)
    observations: list[dict[str, Any]] = []
    for poll in range(max_polls):
        job_status = request_json(
            "GET",
            f"{base_url}/api/v1/data/jobs/{job_id}",
            headers=headers,
        )
        exports = request_json(
            "GET",
            f"{base_url}/api/v1/data/exports",
            headers=headers,
        )
        observation = {
            "poll": poll,
            "job_status": job_status,
            "exports": exports,
        }
        observations.append(observation)
        job_body = job_status.get("body", {})
        export_items = exports.get("body", {}).get("exports", [])
        if (
            job_status["status"] == 200
            and isinstance(job_body, dict)
            and job_body.get("status") == "completed"
            and isinstance(job_body.get("result"), dict)
            and job_body["result"].get("download_ready") is True
            and any(
                item.get("job_id") == job_id and item.get("download_ready") is True
                for item in export_items
                if isinstance(item, dict)
            )
        ):
            write_json(artifact_dir / "03-export-polls.json", observations)
            return observations
        time.sleep(poll_interval_seconds)
    write_json(artifact_dir / "03-export-polls.json", observations)
    raise RuntimeError(f"export job did not complete within {max_polls} polls: {job_id}")


def poll_backup_until_complete(
    *,
    base_url: str,
    access_token: str,
    job_id: str,
    target_date: str,
    artifact_dir: Path,
    max_polls: int,
    poll_interval_seconds: float,
) -> list[dict[str, Any]]:
    headers = auth_headers(access_token)
    observations: list[dict[str, Any]] = []
    for poll in range(max_polls):
        job_status = request_json(
            "GET",
            f"{base_url}/api/v1/data/jobs/{job_id}",
            headers=headers,
        )
        backups = request_json(
            "GET",
            f"{base_url}/api/v1/data/backups",
            headers=headers,
        )
        observation = {
            "poll": poll,
            "job_status": job_status,
            "backups": backups,
        }
        observations.append(observation)
        job_body = job_status.get("body", {})
        backup_items = backups.get("body", {}).get("backups", [])
        filename = f"{target_date}.tar.gz"
        if (
            job_status["status"] == 200
            and isinstance(job_body, dict)
            and job_body.get("status") == "completed"
            and isinstance(job_body.get("result"), dict)
            and job_body["result"].get("filename") == filename
            and any(
                item.get("filename") == filename and item.get("date") == target_date
                for item in backup_items
                if isinstance(item, dict)
            )
        ):
            write_json(artifact_dir / "06-backup-polls.json", observations)
            return observations
        time.sleep(poll_interval_seconds)
    write_json(artifact_dir / "06-backup-polls.json", observations)
    raise RuntimeError(f"backup job did not complete within {max_polls} polls: {job_id}")


def capture_producer_log_attribution(
    *,
    compose_project_name: str,
    env_file: str,
    log_path: Path,
    export_job_id: str,
    backup_job_id: str,
    backup_filename: str,
    artifact_dir: Path,
) -> dict[str, Any]:
    services = {
        "rust_export_worker": f"{compose_project_name}-blackbox-rust-export-worker-1",
        "rust_backup_worker": f"{compose_project_name}-blackbox-rust-backup-worker-1",
        "python_worker": f"{compose_project_name}-blackbox-worker-1",
    }
    captured: dict[str, str] = {}
    for key, container in services.items():
        completed = run_command(
            ["docker", "logs", "--tail", "400", container],
            env_file=env_file,
            log_path=log_path,
            check=False,
        )
        captured[key] = (completed.stdout or "") + (completed.stderr or "")

    rust_export_hit = export_job_id in captured["rust_export_worker"]
    rust_backup_hit = (
        backup_job_id in captured["rust_backup_worker"]
        or backup_filename in captured["rust_backup_worker"]
    )
    python_worker_job_lines = [
        line
        for line in captured["python_worker"].splitlines()
        if export_job_id in line or backup_job_id in line
    ]
    python_worker_filename_only_lines = [
        line
        for line in captured["python_worker"].splitlines()
        if backup_filename in line
        and export_job_id not in line
        and backup_job_id not in line
    ]
    python_worker_hit = bool(python_worker_job_lines)

    lines = [
        "--- rust export worker grep ---",
        "\n".join(
            line
            for line in captured["rust_export_worker"].splitlines()
            if export_job_id in line
        )
        or "",
        "--- rust backup worker grep ---",
        "\n".join(
            line
            for line in captured["rust_backup_worker"].splitlines()
            if backup_job_id in line or backup_filename in line
        )
        or "",
        "--- python worker grep for fresh export/backup job ids ---",
        "\n".join(python_worker_job_lines) or "",
        "--- python worker backup filename-only lines (excluded; restore may reuse filename) ---",
        "\n".join(python_worker_filename_only_lines) or "",
    ]
    (artifact_dir / "08-producer-log-attribution.txt").write_text(
        "\n".join(lines).strip() + "\n",
        encoding="utf-8",
    )
    return {
        "rust_export_worker_log_mentions_export_job": rust_export_hit,
        "rust_backup_worker_log_mentions_backup_or_role": rust_backup_hit,
        "python_worker_log_mentions_fresh_export_or_backup_job": python_worker_hit,
        "evidence_files": [
            "08-producer-log-attribution.txt",
            "09-storage-file-attribution.txt",
        ],
    }


def capture_storage_file_attribution(
    *,
    tmp_root: Path,
    export_job_id: str,
    backup_filename: str,
    artifact_dir: Path,
) -> dict[str, bool]:
    export_path = find_single_artifact(tmp_root / "storage/exports", f"{export_job_id}.tar.gz")
    backup_path = find_single_artifact(tmp_root / "storage/backups", backup_filename)

    parts = ["--- export file ---"]
    if export_path is not None:
        parts.append(describe_file(export_path).rstrip())
    else:
        parts.append("<missing>")
    parts.append("--- backup file ---")
    if backup_path is not None:
        parts.append(describe_file(backup_path).rstrip())
    else:
        parts.append("<missing>")
    (artifact_dir / "09-storage-file-attribution.txt").write_text(
        "\n".join(parts) + "\n",
        encoding="utf-8",
    )
    return {
        "export_archive_found_on_shared_storage": export_path is not None,
        "backup_archive_found_on_shared_storage": backup_path is not None,
    }


def build_summary(
    *,
    project_name: str,
    base_url: str,
    probe_email: str,
    export_job_id: str,
    export_trigger_status: int,
    export_completed: bool,
    export_download_status: int,
    export_download_body_bytes: int,
    backup_job_id: str,
    backup_target_date: str,
    backup_trigger_status: int,
    backup_completed: bool,
    backup_filename: str,
    restore_trigger_status: int,
    producer_attribution: dict[str, Any],
    published_image_manifests_present: bool = False,
    published_tag_rollback_ready: bool = False,
    publication_evidence: dict[str, Any] | None = None,
) -> dict[str, Any]:
    producer_summary = {
        **producer_attribution,
        "note": (
            "docker logs did not expose job-specific worker lines in this capture; "
            "storage files and API results remain the fresh local proof."
            if not producer_attribution["rust_export_worker_log_mentions_export_job"]
            and not producer_attribution["rust_backup_worker_log_mentions_backup_or_role"]
            else "worker log capture recorded at least one job-specific attribution line."
        ),
    }
    stop_line = {
        "fresh_local_export_worker_path_green": export_trigger_status == 200
        and export_completed
        and export_download_status == 200,
        "fresh_local_backup_worker_path_green": backup_trigger_status == 200
        and backup_completed,
        "fresh_local_backup_restore_trigger_green": restore_trigger_status == 200,
        "published_image_manifests_present": published_image_manifests_present,
        "published_tag_rollback_ready": published_tag_rollback_ready,
        "phase_e_complete": False,
        "fresh_local_producer_attribution_recorded": (
            producer_summary["export_archive_found_on_shared_storage"]
            and producer_summary["backup_archive_found_on_shared_storage"]
        ),
    }
    non_claims = [
        "not Python stop-writing proof",
        "not restore/upload/media ownership handoff",
        "not cleanup-handoff proof",
        "not external storage sign-off",
        "not Phase E completion",
        "producer logs are local attribution only, not global Python stop-writing proof",
    ]
    if not published_image_manifests_present:
        non_claims.insert(0, "not Docker Hub publication proof")
    if not published_tag_rollback_ready:
        non_claims.insert(1 if not published_image_manifests_present else 0, "not published baseline rollback pair")
    else:
        non_claims.insert(
            0,
            "published baseline/rollback evidence is prerequisite only, not completion-grade rollback proof",
        )
    summary = {
        "scope": f"fresh Phase E local artifact-worker smoke against running {project_name} stack",
        "project_name": project_name,
        "base_url": base_url,
        "probe_email": probe_email,
        "export": {
            "job_id": export_job_id,
            "trigger_status": export_trigger_status,
            "completed": export_completed,
            "download_status": export_download_status,
            "download_body_bytes": export_download_body_bytes,
        },
        "backup": {
            "job_id": backup_job_id,
            "target_date": backup_target_date,
            "trigger_status": backup_trigger_status,
            "completed": backup_completed,
            "filename": backup_filename,
            "restore_trigger_status": restore_trigger_status,
        },
        "stop_line": stop_line,
        "non_claims": non_claims,
        "producer_attribution": producer_summary,
    }
    if publication_evidence:
        summary["publication_evidence"] = publication_evidence
    return summary


def assert_port_open(host: str, port: int) -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(5)
        if sock.connect_ex((host, port)) != 0:
            raise RuntimeError(f"gateway port is not reachable at {host}:{port}")


def load_publication_evidence(
    *,
    published_release_summary_path: Path | None,
    published_tag_restart_summary_path: Path | None,
) -> tuple[dict[str, Any], bool, bool]:
    evidence: dict[str, Any] = {}
    published_image_manifests_present = False
    published_tag_rollback_ready = False

    if published_release_summary_path is not None:
        summary = json.loads(published_release_summary_path.read_text())
        stop_line = summary.get("stop_line", {})
        runtime_images = summary.get("runtime_images", {})
        if stop_line.get("published_image_manifests_present") is not True:
            raise RuntimeError(
                "published release summary does not prove published_image_manifests_present"
            )
        required_services = {
            "blackbox-rust-export-worker",
            "blackbox-rust-backup-worker",
        }
        if not required_services.issubset(runtime_images):
            raise RuntimeError(
                "published release summary does not cover export/backup artifact workers"
            )
        published_image_manifests_present = True
        evidence["published_release_summary"] = display_path(published_release_summary_path)
        evidence["published_release_tags"] = summary.get("release_tags", [])

    if published_tag_restart_summary_path is not None:
        summary = json.loads(published_tag_restart_summary_path.read_text())
        stop_line = summary.get("stop_line", {})
        if stop_line.get("image_tag_rollback_proof") is not True:
            raise RuntimeError(
                "published tag restart summary does not prove image_tag_rollback_proof"
            )
        published_tag_rollback_ready = True
        evidence["published_tag_restart_summary"] = display_path(
            published_tag_restart_summary_path
        )
        evidence["published_tag_restart_services"] = summary.get("services", [])

    return evidence, published_image_manifests_present, published_tag_rollback_ready


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Run a fresh local Phase E export/backup artifact-worker smoke against the "
            "running blackbox-phase-e-local-drill stack without overclaiming Phase E completion."
        )
    )
    parser.add_argument("--entrypoint-summary", type=Path, default=DEFAULT_ENTRYPOINT_SUMMARY)
    parser.add_argument("--artifacts-dir", type=Path)
    parser.add_argument(
        "--published-release-summary",
        type=Path,
        default=None,
        help=(
            "Optional published release summary.json proving artifact-worker image manifests "
            "exist for the audited release pair."
        ),
    )
    parser.add_argument(
        "--published-tag-restart-summary",
        type=Path,
        default=None,
        help=(
            "Optional published tag restart drill summary.json proving artifact-worker "
            "image-tag rollback on the audited release pair."
        ),
    )
    parser.add_argument("--timeout-seconds", type=int, default=DEFAULT_TIMEOUT_SECONDS)
    parser.add_argument("--max-polls", type=int, default=DEFAULT_MAX_POLLS)
    parser.add_argument(
        "--poll-interval-seconds",
        type=float,
        default=DEFAULT_POLL_INTERVAL_SECONDS,
    )
    args = parser.parse_args()

    entrypoint_summary_path = (
        args.entrypoint_summary
        if args.entrypoint_summary.is_absolute()
        else (REPO_ROOT / args.entrypoint_summary).resolve()
    )
    entrypoint_summary = json.loads(entrypoint_summary_path.read_text())
    context = load_drill_context(entrypoint_summary)
    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    log_path = artifact_dir / "commands.log"
    published_release_summary_path = None
    if args.published_release_summary is not None:
        published_release_summary_path = (
            args.published_release_summary
            if args.published_release_summary.is_absolute()
            else (REPO_ROOT / args.published_release_summary).resolve()
        )
    published_tag_restart_summary_path = None
    if args.published_tag_restart_summary is not None:
        published_tag_restart_summary_path = (
            args.published_tag_restart_summary
            if args.published_tag_restart_summary.is_absolute()
            else (REPO_ROOT / args.published_tag_restart_summary).resolve()
        )
    publication_evidence, published_image_manifests_present, published_tag_rollback_ready = (
        load_publication_evidence(
            published_release_summary_path=published_release_summary_path,
            published_tag_restart_summary_path=published_tag_restart_summary_path,
        )
    )

    wait_for_services_healthy(
        context["services"],
        env_file=str(context["env_path"]),
        log_path=log_path,
        timeout_seconds=args.timeout_seconds,
    )
    assert_local_image_runtime(
        compose_project_name=context["project_name"],
        env_file=str(context["env_path"]),
        log_path=log_path,
        expected_images=context["local_images"],
    )
    assert_port_open("127.0.0.1", context["frontend_port"])

    env_values = parse_env_file(context["env_path"])
    access_token, auth_context = resolve_auth_context(
        base_url=context["base_url"],
        env_values=env_values,
        artifact_dir=artifact_dir,
    )
    headers = auth_headers(access_token)

    export_trigger = request_json(
        "POST",
        f"{context['base_url']}/api/v1/data/export",
        headers=headers,
    )
    write_json(artifact_dir / "02-export-trigger.json", export_trigger)
    if export_trigger["status"] != 200:
        raise RuntimeError(f"export trigger failed: {export_trigger}")
    export_job_id = export_trigger["body"]["job_id"]

    export_polls = poll_export_until_complete(
        base_url=context["base_url"],
        access_token=access_token,
        job_id=export_job_id,
        artifact_dir=artifact_dir,
        max_polls=args.max_polls,
        poll_interval_seconds=args.poll_interval_seconds,
    )
    final_export = export_polls[-1]
    export_download = request_bytes(
        "GET",
        f"{context['base_url']}/api/v1/data/export/{export_job_id}/download",
        headers=headers,
    )
    write_json(artifact_dir / "04-export-download.json", export_download)
    if export_download["status"] != 200:
        raise RuntimeError(f"export download failed: {export_download}")

    target_date = datetime.now().date().isoformat()
    backup_trigger = request_json(
        "POST",
        f"{context['base_url']}/api/v1/data/backup",
        headers=headers,
        data={"target_date": target_date},
    )
    write_json(artifact_dir / "05-backup-trigger.json", backup_trigger)
    if backup_trigger["status"] != 200:
        raise RuntimeError(f"backup trigger failed: {backup_trigger}")
    backup_job_id = backup_trigger["body"]["job_id"]

    backup_polls = poll_backup_until_complete(
        base_url=context["base_url"],
        access_token=access_token,
        job_id=backup_job_id,
        target_date=target_date,
        artifact_dir=artifact_dir,
        max_polls=args.max_polls,
        poll_interval_seconds=args.poll_interval_seconds,
    )
    final_backup = backup_polls[-1]
    backup_filename = final_backup["job_status"]["body"]["result"]["filename"]

    restore_trigger = request_json(
        "POST",
        f"{context['base_url']}/api/v1/data/restore",
        headers=headers,
        data={"filename": backup_filename},
    )
    write_json(artifact_dir / "07-restore-trigger-for-backup.json", restore_trigger)
    if restore_trigger["status"] != 200:
        raise RuntimeError(f"restore trigger failed: {restore_trigger}")

    producer_attribution = capture_producer_log_attribution(
        compose_project_name=context["project_name"],
        env_file=str(context["env_path"]),
        log_path=log_path,
        export_job_id=export_job_id,
        backup_job_id=backup_job_id,
        backup_filename=backup_filename,
        artifact_dir=artifact_dir,
    )
    producer_attribution.update(
        capture_storage_file_attribution(
            tmp_root=context["tmp_root"],
            export_job_id=export_job_id,
            backup_filename=backup_filename,
            artifact_dir=artifact_dir,
        )
    )

    summary = build_summary(
        project_name=context["project_name"],
        base_url=context["base_url"],
        probe_email=auth_context["email"],
        export_job_id=export_job_id,
        export_trigger_status=export_trigger["status"],
        export_completed=final_export["job_status"]["body"]["status"] == "completed",
        export_download_status=export_download["status"],
        export_download_body_bytes=export_download["body_bytes"],
        backup_job_id=backup_job_id,
        backup_target_date=target_date,
        backup_trigger_status=backup_trigger["status"],
        backup_completed=final_backup["job_status"]["body"]["status"] == "completed",
        backup_filename=backup_filename,
        restore_trigger_status=restore_trigger["status"],
        producer_attribution=producer_attribution,
        published_image_manifests_present=published_image_manifests_present,
        published_tag_rollback_ready=published_tag_rollback_ready,
        publication_evidence=publication_evidence,
    )
    write_json(artifact_dir / "summary.json", summary)
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print(f"\nWrote {display_path(artifact_dir / 'summary.json')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
