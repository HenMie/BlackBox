#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import subprocess
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PASSWORD = "TestPassword123!"
DEFAULT_BASE_URL = "http://127.0.0.1:3333"
DEFAULT_PROJECT_NAME = "blackbox-rust-drill-cleanup-owner"
DEFAULT_MAX_POLLS = 20
DEFAULT_POLL_INTERVAL_SECONDS = 1.0
PUBLISHED_EXPORT_STOP_WRITING_ACCEPTANCE_AUDIT = (
    REPO_ROOT / ".omx/artifacts/phase-e-export-stop-writing-acceptance-audit/summary.json"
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
        / f"phase-e-export-cleanup-disabled-window-fresh-local-{now_utc_compact()}"
    )
    artifact_dir.mkdir(parents=True, exist_ok=True)
    return artifact_dir


def display_path(path: Path) -> str:
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def read_json_if_exists(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    payload = json.loads(path.read_text())
    return payload if isinstance(payload, dict) else None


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
    append_log(log_path, "command", " ".join(cmd))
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
            raw = response.read().decode("utf-8")
            return {
                "status": response.getcode(),
                "headers": dict(response.info().items()),
                "body": json.loads(raw) if raw else None,
                "raw": raw,
            }
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8")
        try:
            parsed: Any = json.loads(raw) if raw else None
        except json.JSONDecodeError:
            parsed = raw
        return {
            "status": exc.code,
            "headers": dict(exc.headers.items()),
            "body": parsed,
            "raw": raw,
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


def login(base_url: str, email: str, password: str) -> tuple[str, dict[str, Any]]:
    response = request_json(
        "POST",
        f"{base_url}/api/v1/auth/login",
        data={"email": email, "password": password},
    )
    token = response.get("body", {}).get("access_token") if response["status"] == 200 else None
    if not isinstance(token, str) or len(token) < 10:
        raise RuntimeError(f"login failed for {email}: {response}")
    return token, response


def register(base_url: str, email: str, password: str, username: str) -> tuple[str, dict[str, Any]]:
    response = request_json(
        "POST",
        f"{base_url}/api/v1/auth/register",
        data={"email": email, "password": password, "username": username},
    )
    token = response.get("body", {}).get("access_token") if response["status"] == 201 else None
    if not isinstance(token, str) or len(token) < 10:
        raise RuntimeError(f"register failed for {email}: {response}")
    return token, response


def redacted_auth(response: dict[str, Any], *, email: str) -> dict[str, Any]:
    redacted = json.loads(json.dumps(response))
    body = redacted.get("body")
    if isinstance(body, dict):
        if "access_token" in body:
            body["access_token"] = "<redacted>"
        if "refresh_token" in body:
            body["refresh_token"] = "<redacted>"
    redacted["raw"] = "<redacted>"
    redacted["probe_email"] = email
    return redacted


def poll_export_until_complete(
    *,
    base_url: str,
    access_token: str,
    job_id: str,
    max_polls: int,
    poll_interval_seconds: float,
) -> list[dict[str, Any]]:
    observations: list[dict[str, Any]] = []
    headers = auth_headers(access_token)
    for poll in range(1, max_polls + 1):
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
        observations.append(
            {"poll": poll, "job_status": job_status, "exports": exports}
        )
        if job_status.get("body", {}).get("status") == "completed":
            return observations
        time.sleep(poll_interval_seconds)
    raise RuntimeError(f"export job did not complete within {max_polls} polls: {job_id}")


def run_fresh_export_smoke(
    *,
    base_url: str,
    project_name: str,
    artifact_dir: Path,
    password: str,
    max_polls: int,
    poll_interval_seconds: float,
) -> tuple[dict[str, Any], Path, str]:
    suffix = f"{int(time.time())}-{uuid.uuid4().hex[:8]}"
    email = f"cleanup-export-{suffix}@example.com"
    username = f"cleanup-export-{suffix}"
    access_token, register_response = register(base_url, email, password, username)
    write_json(
        artifact_dir / "00-register-redacted.json",
        redacted_auth(register_response, email=email),
    )
    headers = auth_headers(access_token)
    export_trigger = request_json(
        "POST",
        f"{base_url}/api/v1/data/export",
        headers=headers,
    )
    write_json(artifact_dir / "01-export-trigger.json", export_trigger)
    if export_trigger["status"] != 200:
        raise RuntimeError(f"export trigger failed: {export_trigger}")
    job_id = export_trigger["body"]["job_id"]
    export_polls = poll_export_until_complete(
        base_url=base_url,
        access_token=access_token,
        job_id=job_id,
        max_polls=max_polls,
        poll_interval_seconds=poll_interval_seconds,
    )
    write_json(artifact_dir / "02-export-polls.json", export_polls)
    final_export = export_polls[-1]
    export_download = request_bytes(
        "GET",
        f"{base_url}/api/v1/data/export/{job_id}/download",
        headers=headers,
    )
    write_json(artifact_dir / "03-export-download-before-cleanup-window.json", export_download)
    if export_download["status"] != 200:
        raise RuntimeError(f"export download failed: {export_download}")

    summary = {
        "scope": "fresh cleanup-owner export smoke generated by cleanup-disabled window runner",
        "project_name": project_name,
        "base_url": base_url,
        "probe_email": email,
        "export": {
            "job_id": job_id,
            "trigger_status": export_trigger["status"],
            "completed": final_export["job_status"]["body"].get("status") == "completed",
            "download_status": export_download["status"],
            "download_body_bytes": export_download["body_bytes"],
        },
        "stop_line": {
            "fresh_cleanup_owner_export_worker_path_green": export_trigger["status"] == 200
            and final_export["job_status"]["body"].get("status") == "completed"
            and export_download["status"] == 200,
            "phase_e_complete": False,
            "python_retirement": False,
        },
        "non_claims": [
            "not published export stop-writing acceptance",
            "not Python stop-writing proof",
            "not global cleanup-handoff readiness",
        ],
    }
    summary_path = artifact_dir / "00-fresh-export-smoke-summary.json"
    write_json(summary_path, summary)
    return summary, summary_path, access_token


def inspect_container(container: str, *, log_path: Path) -> dict[str, Any]:
    completed = run_command(["docker", "inspect", container], log_path=log_path)
    payload = json.loads(completed.stdout)
    if not payload:
        raise RuntimeError(f"docker inspect returned no data for {container}")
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
    labels = raw.get("Config", {}).get("Labels", {}) or {}
    return {
        "name": raw.get("Name", "").lstrip("/"),
        "image": raw.get("Config", {}).get("Image"),
        "state": raw.get("State", {}).get("Status"),
        "runtime_role": env_map.get("BLACKBOX_RUNTIME_ROLE"),
        "rust_runtime_mode": env_map.get("RUST_RUNTIME_MODE"),
        "rust_storage_cleanup_owner_enabled": env_map.get(
            "RUST_STORAGE_CLEANUP_OWNER_ENABLED"
        ),
        "python_storage_cleanup_enabled": env_map.get("PYTHON_STORAGE_CLEANUP_ENABLED"),
        "compose_project": labels.get("com.docker.compose.project"),
        "storage_mounts": storage_mounts,
    }


def infer_artifact_from_storage(
    *,
    container: dict[str, Any],
    job_id: str,
    expected_size: int,
) -> dict[str, Any]:
    mounts = container.get("storage_mounts", [])
    if len(mounts) != 1 or not mounts[0].get("source"):
        return {
            "found": False,
            "reason": "container does not expose exactly one /app/backend/storage bind mount",
        }
    storage_root = Path(mounts[0]["source"])
    matches = sorted(storage_root.glob(f"exports/*/{job_id}.tar.gz"))
    if len(matches) != 1:
        return {
            "found": False,
            "storage_root": str(storage_root),
            "matches": [str(path) for path in matches],
            "reason": "expected exactly one matching export artifact",
        }
    artifact_path = matches[0]
    size = artifact_path.stat().st_size
    return {
        "found": True,
        "storage_root": str(storage_root),
        "host_path": str(artifact_path),
        "relative_path": str(artifact_path.relative_to(storage_root)),
        "user_id": artifact_path.parent.name,
        "filename": artifact_path.name,
        "size_bytes": size,
        "size_matches_smoke": size == expected_size,
    }


def build_cleanup_probe_script(*, user_id: str, filename: str) -> str:
    return f"""
import json
import os
import uuid
from pathlib import Path

from app.config import get_settings
from app.services import backup as backup_service

user_id = uuid.UUID({user_id!r})
filename = {filename!r}
settings = get_settings()
export_dir = Path(settings.STORAGE_PATH) / "exports" / str(user_id)
accepted = export_dir / filename

def describe(path):
    return {{
        "name": path.name,
        "size_bytes": path.stat().st_size,
        "mtime": path.stat().st_mtime,
    }}

before = sorted(describe(path) for path in export_dir.glob("*.tar.gz"))
accepted_before = accepted.exists()
accepted_size_before = accepted.stat().st_size if accepted.exists() else None
deleted_count = backup_service.cleanup_old_exports_if_enabled(user_id, keep=0)
after = sorted(describe(path) for path in export_dir.glob("*.tar.gz"))
accepted_after = accepted.exists()
accepted_size_after = accepted.stat().st_size if accepted.exists() else None

print(json.dumps({{
    "storage_path": str(settings.STORAGE_PATH),
    "runtime_role": os.environ.get("BLACKBOX_RUNTIME_ROLE"),
    "rust_runtime_mode_env": os.environ.get("RUST_RUNTIME_MODE"),
    "rust_storage_cleanup_owner_enabled_env": os.environ.get("RUST_STORAGE_CLEANUP_OWNER_ENABLED"),
    "python_storage_cleanup_enabled_env": os.environ.get("PYTHON_STORAGE_CLEANUP_ENABLED"),
    "settings": {{
        "RUST_RUNTIME_MODE": settings.RUST_RUNTIME_MODE,
        "RUST_STORAGE_CLEANUP_OWNER_ENABLED": settings.RUST_STORAGE_CLEANUP_OWNER_ENABLED,
        "PYTHON_STORAGE_CLEANUP_ENABLED": settings.PYTHON_STORAGE_CLEANUP_ENABLED,
    }},
    "rust_storage_cleanup_owner_enabled": backup_service.rust_storage_cleanup_owner_enabled(),
    "python_storage_cleanup_enabled": backup_service.python_storage_cleanup_enabled(),
    "probe_user_id": str(user_id),
    "accepted_filename": filename,
    "before": before,
    "after": after,
    "accepted_before": accepted_before,
    "accepted_after": accepted_after,
    "accepted_size_before": accepted_size_before,
    "accepted_size_after": accepted_size_after,
    "deleted_count": deleted_count,
}}, indent=2, ensure_ascii=False))
"""


def run_cleanup_probe(
    *,
    container_name: str,
    user_id: str,
    filename: str,
    log_path: Path,
) -> dict[str, Any]:
    completed = run_command(
        [
            "docker",
            "exec",
            "-i",
            "-e",
            "RUST_RUNTIME_MODE=candidate_write",
            "-e",
            "RUST_STORAGE_CLEANUP_OWNER_ENABLED=true",
            container_name,
            "sh",
            "-lc",
            "cd /app/backend && python -",
        ],
        log_path=log_path,
        input_text=build_cleanup_probe_script(user_id=user_id, filename=filename),
    )
    return json.loads(completed.stdout)


def find_export_item(exports_response: dict[str, Any], *, job_id: str) -> dict[str, Any]:
    body = exports_response.get("body")
    items = body.get("exports") if isinstance(body, dict) else []
    if not isinstance(items, list):
        return {}
    for item in items:
        if isinstance(item, dict) and item.get("job_id") == job_id:
            return item
    return {}


def export_cleanup_disabled_window_non_claims(*, same_published_artifact: bool) -> list[str]:
    non_claims = [
        "not global cleanup-handoff readiness",
        "not storage/artifact ownership handoff",
        "not external storage sign-off",
        "not route-owner manifest storage flip",
        "not Phase E completion",
        "not Python retirement",
    ]
    if same_published_artifact:
        non_claims.insert(0, "not cleanup-handoff evaluator packet readiness")
    else:
        non_claims[:0] = [
            "not published export stop-writing acceptance",
            "not the published accepted export artifact cleanup-disabled-window proof",
            "not Python old-owner stop-writing proof",
        ]
    return non_claims


def export_cleanup_disabled_window_conclusion(*, same_published_artifact: bool) -> str:
    if same_published_artifact:
        return (
            "The published accepted Rust export artifact survived a same-artifact Python "
            "cleanup wrapper probe with process-level RUST_STORAGE_CLEANUP_OWNER_ENABLED=true "
            "and keep=0, and remained listable/downloadable after the cleanup window. This "
            "can populate the export_artifact cleanup-path row only; it still does not mark "
            "global cleanup handoff, storage/artifact ownership handoff, external sign-off, "
            "Phase E completion, or Python retirement ready."
        )
    return (
        "The fresh local Rust export artifact survived a same-artifact Python cleanup "
        "wrapper probe with process-level RUST_STORAGE_CLEANUP_OWNER_ENABLED=true and "
        "keep=0, and remained listable/downloadable after the cleanup window. This is "
        "candidate evidence for the export cleanup-disabled path only. It is not the "
        "published export stop-writing acceptance artifact and therefore must not mark "
        "`export_artifact` cleanup-path readiness or global cleanup handoff ready."
    )


def build_summary(
    *,
    fresh_smoke_summary: dict[str, Any],
    fresh_smoke_summary_path: Path,
    python_container_name: str,
    python_container: dict[str, Any],
    storage_artifact: dict[str, Any],
    cleanup_probe: dict[str, Any],
    exports_after: dict[str, Any],
    export_download_after: dict[str, Any],
    artifact_dir: Path,
    log_path: Path,
    published_export_stop_writing_summary: dict[str, Any] | None = None,
    published_export_stop_writing_summary_path: Path | None = None,
) -> dict[str, Any]:
    export = fresh_smoke_summary.get("export", {})
    job_id = export.get("job_id")
    expected_filename = f"{job_id}.tar.gz" if isinstance(job_id, str) else None
    expected_size = export.get("download_body_bytes")
    export_item = find_export_item(exports_after, job_id=job_id)
    cleanup_owner_enabled = cleanup_probe.get("rust_storage_cleanup_owner_enabled") is True
    expected_size_valid = isinstance(expected_size, int) and not isinstance(expected_size, bool) and expected_size > 0
    checks = {
        "fresh_local_smoke_export_completed": export.get("trigger_status") == 200
        and export.get("completed") is True
        and export.get("download_status") == 200
        and expected_size_valid,
        "same_export_artifact_found_on_shared_storage": storage_artifact.get("found") is True
        and storage_artifact.get("filename") == expected_filename
        and storage_artifact.get("size_matches_smoke") is True,
        "process_level_cleanup_owner_switch_enabled": cleanup_owner_enabled
        and cleanup_probe.get("settings", {}).get("RUST_RUNTIME_MODE") == "candidate_write"
        and cleanup_probe.get("settings", {}).get("RUST_STORAGE_CLEANUP_OWNER_ENABLED") is True,
        "accepted_export_existed_before_cleanup_window": cleanup_probe.get("accepted_before")
        is True
        and cleanup_probe.get("accepted_size_before") == expected_size,
        "cleanup_owner_skip_deleted_zero_with_keep_zero": cleanup_probe.get("deleted_count") == 0,
        "accepted_export_remained_after_cleanup_window": cleanup_probe.get("accepted_after")
        is True,
        "accepted_export_size_unchanged": cleanup_probe.get("accepted_size_after")
        == cleanup_probe.get("accepted_size_before")
        == expected_size,
        "export_list_entry_preserved_after_cleanup_window": exports_after.get("status") == 200
        and export_item.get("job_id") == job_id
        and export_item.get("status") == "completed"
        and export_item.get("filename") == expected_filename
        and export_item.get("size_bytes") == expected_size
        and export_item.get("download_ready") is True,
        "export_download_preserved_after_cleanup_window": export_download_after.get("status")
        == 200
        and export_download_after.get("body_bytes") == expected_size,
    }
    fresh_candidate_ready = all(checks.values())
    published_scope = (
        published_export_stop_writing_summary.get("accepted_scope", {})
        if isinstance(published_export_stop_writing_summary, dict)
        else {}
    )
    published_stop_line = (
        published_export_stop_writing_summary.get("stop_line", {})
        if isinstance(published_export_stop_writing_summary, dict)
        else {}
    )
    if not isinstance(published_stop_line, dict):
        published_stop_line = {}
    published_acceptance_ready = (
        isinstance(published_scope, dict)
        and published_scope.get("artifact_class") == "exports"
        and published_scope.get("accepted_boundary")
        == "published rust-only exact-match export stop-writing acceptance"
        and published_stop_line.get("phase_e_export_stop_writing_acceptance_ready")
        is True
    )
    published_job_id = published_scope.get("job_id") if isinstance(published_scope, dict) else None
    published_filename = (
        published_scope.get("filename") if isinstance(published_scope, dict) else None
    )
    published_size_bytes = (
        published_scope.get("size_bytes") if isinstance(published_scope, dict) else None
    )
    fresh_candidate_matches_published_acceptance = (
        published_acceptance_ready
        and published_job_id == job_id
        and published_filename == expected_filename
        and published_size_bytes == expected_size
    )
    same_accepted_export_cleanup_disabled_window_ready = (
        fresh_candidate_ready and fresh_candidate_matches_published_acceptance
    )
    packet_boundary = (
        "This probe is the same published accepted export artifact cleanup-disabled-window proof; "
        "it can populate the export_artifact cleanup-path row, but it still does not prove "
        "global cleanup handoff, storage/artifact ownership handoff, external storage sign-off, "
        "Phase E completion, or Python retirement."
        if same_accepted_export_cleanup_disabled_window_ready
        else (
            "A fresh candidate can prove only the fresh cleanup-disabled path. It "
            "cannot populate the published accepted export artifact cleanup-path row "
            "unless it matches the published accepted job, filename, and size."
        )
    )
    evidence_boundary = {
        "fresh_candidate_role": "fresh_local_export_cleanup_disabled_window_candidate",
        "fresh_candidate_job_id": job_id,
        "fresh_candidate_filename": expected_filename,
        "fresh_candidate_size_bytes": expected_size,
        "published_acceptance_role": (
            "published rust-only exact-match export stop-writing acceptance"
        ),
        "published_acceptance_summary": (
            display_path(published_export_stop_writing_summary_path)
            if published_export_stop_writing_summary_path is not None
            else None
        ),
        "published_acceptance_ready": published_acceptance_ready,
        "published_accepted_job_id": published_job_id,
        "published_accepted_filename": published_filename,
        "published_accepted_size_bytes": published_size_bytes,
        "fresh_candidate_matches_published_acceptance": (
            fresh_candidate_matches_published_acceptance
        ),
        "fresh_candidate_is_distinct_from_published_acceptance": (
            published_acceptance_ready
            and isinstance(job_id, str)
            and isinstance(published_job_id, str)
            and job_id != published_job_id
        ),
        "packet_boundary": packet_boundary,
    }
    stop_line = {
        "fresh_local_export_cleanup_disabled_window_candidate_ready": fresh_candidate_ready,
        "published_export_stop_writing_acceptance_ready": (
            same_accepted_export_cleanup_disabled_window_ready
        ),
        "same_accepted_export_cleanup_disabled_window_ready": (
            same_accepted_export_cleanup_disabled_window_ready
        ),
        "export_artifact_cleanup_path_packet_ready": (
            same_accepted_export_cleanup_disabled_window_ready
        ),
        "cleanup_handoff_evaluator_packet_ready": False,
        "phase_e_complete": False,
        "python_retirement": False,
    }
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "scope": (
            "fresh local export cleanup-disabled window candidate probe for the same "
            "Rust-produced export artifact"
        ),
        "artifact_dir": display_path(artifact_dir),
        "commands_log": display_path(log_path),
        "fresh_smoke_summary": display_path(fresh_smoke_summary_path),
        "python_container_name": python_container_name,
        "python_container": python_container,
        "accepted_export_artifact": {
            "job_id": job_id,
            "user_id": storage_artifact.get("user_id"),
            "filename": expected_filename,
            "expected_size_bytes": expected_size,
            "source_evidence": display_path(fresh_smoke_summary_path),
        },
        "storage_artifact": storage_artifact,
        "cleanup_probe": cleanup_probe,
        "exports_after_cleanup_window": {
            "status": exports_after.get("status"),
            "matching_item": export_item,
        },
        "export_download_after_cleanup_window": {
            "status": export_download_after.get("status"),
            "body_bytes": export_download_after.get("body_bytes"),
        },
        "checks": checks,
        "evidence_boundary": evidence_boundary,
        "stop_line": stop_line,
        "non_claims": export_cleanup_disabled_window_non_claims(
            same_published_artifact=same_accepted_export_cleanup_disabled_window_ready
        ),
        "conclusion": export_cleanup_disabled_window_conclusion(
            same_published_artifact=same_accepted_export_cleanup_disabled_window_ready
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Probe whether a fresh local Rust-produced export artifact survives the Python "
            "cleanup wrapper when the Rust cleanup-owner switch is enabled in the probe "
            "process. This records candidate evidence only and does not claim Phase E closure."
        )
    )
    parser.add_argument(
        "--fresh-smoke-summary",
        type=Path,
        default=None,
        help=(
            "Optional existing fresh export smoke summary. When omitted, this runner "
            "registers a probe user and creates a fresh export in the target stack."
        ),
    )
    parser.add_argument("--artifacts-dir", type=Path)
    parser.add_argument(
        "--python-container",
        default="blackbox-rust-drill-cleanup-owner-blackbox-worker-1",
        help="Python API/worker container sharing the fresh smoke stack storage mount.",
    )
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    parser.add_argument("--project-name", default=DEFAULT_PROJECT_NAME)
    parser.add_argument("--max-polls", type=int, default=DEFAULT_MAX_POLLS)
    parser.add_argument(
        "--poll-interval-seconds",
        type=float,
        default=DEFAULT_POLL_INTERVAL_SECONDS,
    )
    parser.add_argument("--password", default=DEFAULT_PASSWORD)
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    log_path = artifact_dir / "commands.log"
    access_token: str | None = None
    if args.fresh_smoke_summary is not None:
        fresh_smoke_summary_path = (
            args.fresh_smoke_summary
            if args.fresh_smoke_summary.is_absolute()
            else (REPO_ROOT / args.fresh_smoke_summary).resolve()
        )
        fresh_smoke_summary = json.loads(fresh_smoke_summary_path.read_text())
    else:
        fresh_smoke_summary, fresh_smoke_summary_path, access_token = run_fresh_export_smoke(
            base_url=args.base_url,
            project_name=args.project_name,
            artifact_dir=artifact_dir,
            password=args.password,
            max_polls=args.max_polls,
            poll_interval_seconds=args.poll_interval_seconds,
        )

    export = fresh_smoke_summary.get("export", {})
    job_id = export.get("job_id")
    if not isinstance(job_id, str) or not job_id:
        raise RuntimeError("fresh smoke summary does not contain an export job id")
    expected_size = export.get("download_body_bytes")
    if not isinstance(expected_size, int) or isinstance(expected_size, bool) or expected_size <= 0:
        raise RuntimeError("fresh smoke summary does not contain a positive export size")

    python_container = inspect_container(args.python_container, log_path=log_path)
    storage_artifact = infer_artifact_from_storage(
        container=python_container,
        job_id=job_id,
        expected_size=expected_size,
    )
    if storage_artifact.get("found") is not True:
        raise RuntimeError(f"fresh export artifact not found on shared storage: {storage_artifact}")

    cleanup_probe = run_cleanup_probe(
        container_name=args.python_container,
        user_id=storage_artifact["user_id"],
        filename=storage_artifact["filename"],
        log_path=log_path,
    )
    write_json(artifact_dir / "01-python-cleanup-owner-window.json", cleanup_probe)

    base_url = fresh_smoke_summary["base_url"]
    probe_email = fresh_smoke_summary["probe_email"]
    if access_token is None:
        access_token, login_response = login(base_url, probe_email, args.password)
        write_json(artifact_dir / "02-login-redacted.json", redacted_auth(login_response, email=probe_email))
    headers = auth_headers(access_token)
    exports_after = request_json(
        "GET",
        f"{base_url}/api/v1/data/exports",
        headers=headers,
    )
    write_json(artifact_dir / "03-exports-after-cleanup-window.json", exports_after)
    export_download_after = request_bytes(
        "GET",
        f"{base_url}/api/v1/data/export/{job_id}/download",
        headers=headers,
    )
    write_json(
        artifact_dir / "04-export-download-after-cleanup-window.json",
        export_download_after,
    )

    summary = build_summary(
        fresh_smoke_summary=fresh_smoke_summary,
        fresh_smoke_summary_path=fresh_smoke_summary_path,
        python_container_name=args.python_container,
        python_container=python_container,
        storage_artifact=storage_artifact,
        cleanup_probe=cleanup_probe,
        exports_after=exports_after,
            export_download_after=export_download_after,
            artifact_dir=artifact_dir,
            log_path=log_path,
            published_export_stop_writing_summary=read_json_if_exists(
                PUBLISHED_EXPORT_STOP_WRITING_ACCEPTANCE_AUDIT
            ),
            published_export_stop_writing_summary_path=(
                PUBLISHED_EXPORT_STOP_WRITING_ACCEPTANCE_AUDIT
            ),
        )
    write_json(artifact_dir / "summary.json", summary)
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print(f"\n[export-cleanup-disabled-window-probe] wrote {display_path(artifact_dir / 'summary.json')}")
    return 0 if summary["stop_line"]["fresh_local_export_cleanup_disabled_window_candidate_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
