#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DRILL_ENTRYPOINT = (
    REPO_ROOT
    / ".omx/artifacts/phase-e-local-artifact-worker-drill-entrypoint-20260422/summary.json"
)
FRESH_SMOKE = (
    REPO_ROOT / ".omx/artifacts/phase-e-fresh-live-artifact-worker-smoke-20260423/summary.json"
)
NGINX_CONF = REPO_ROOT / "nginx.conf"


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
        / f"backend-rust-phase-e-fresh-local-artifact-worker-smoke-{now_utc_compact()}"
    )
    artifact_dir.mkdir(parents=True, exist_ok=True)
    return artifact_dir


def display_path(path: Path) -> str:
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text())


def _read_text(path: Path) -> str:
    return path.read_text()


def _normalize(text: str) -> str:
    return " ".join(text.split())


def _has_all(text: str, *needles: str) -> bool:
    return all(needle in text for needle in needles)


def audit_drill_entrypoint(summary: dict[str, Any]) -> dict[str, bool]:
    start_command = " ".join(summary.get("start_command", []))
    scaffold = summary.get("rust_artifact_worker_storage_scaffold", {})
    resolved = scaffold.get("resolved_compose_storage_visibility", {})
    overrides = summary.get("effective_env_overrides", {})
    return {
        "local_drill_entrypoint_keeps_artifact_worker_scope": summary.get("tmp_root")
        == "/tmp/blackbox-phase-e-local-drill"
        and overrides.get("COMPOSE_PROJECT_NAME") == "blackbox-phase-e-local-drill"
        and overrides.get("FRONTEND_PORT") == "3311"
        and _has_all(
            start_command,
            "blackbox-rust-export-worker",
            "blackbox-rust-backup-worker",
            "blackbox-gateway",
        ),
        "local_drill_entrypoint_records_artifact_worker_mount_scaffold": scaffold.get(
            "enabled"
        )
        is True
        and scaffold.get("storage_mount_path") == "/app/backend/storage"
        and _has_all(
            _normalize(scaffold.get("meaning", "")),
            "isolated Rust export/backup artifact drills share one tmp storage root",
            "does not claim a live shipped-worker artifact proof",
            "Python stop-writing proof",
            "Phase 5 decommission",
            "Python retirement",
        )
        and resolved.get("docker_compose_config_supported") is True
        and resolved.get("rust_artifact_worker_storage_mount_services")
        == ["blackbox-rust-export-worker", "blackbox-rust-backup-worker"],
    }


def audit_gateway_split(nginx_conf: str) -> dict[str, bool]:
    normalized = _normalize(nginx_conf)
    return {
        "gateway_keeps_exact_export_backup_write_routes_on_rust": _has_all(
            normalized,
            "location = /api/v1/data/export { proxy_pass http://${RUST_API_UPSTREAM};",
            "location = /api/v1/data/backup { proxy_pass http://${RUST_API_UPSTREAM};",
            "location ~ \"^/api/v1/data/export/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/download$\" { proxy_pass http://${RUST_API_UPSTREAM};",
        ),
        "gateway_keeps_read_rollback_routes_explicit": _has_all(
            normalized,
            "location = /api/v1/data/exports { proxy_pass http://${BACKUP_READ_API_UPSTREAM};",
            "location ~ \"^/api/v1/data/jobs/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" { proxy_pass http://${BACKUP_READ_API_UPSTREAM};",
        ),
    }


def audit_fresh_smoke(summary: dict[str, Any]) -> dict[str, bool]:
    non_claims = summary.get("non_claims", [])
    producer = summary.get("producer_attribution", {})
    stop_line = summary.get("stop_line", {})
    export = summary.get("export", {})
    backup = summary.get("backup", {})
    return {
        "fresh_smoke_keeps_local_export_backup_paths_green": summary.get("scope")
        == "fresh Phase E local artifact-worker smoke against running blackbox-phase-e-local-drill stack"
        and summary.get("base_url") == "http://127.0.0.1:3311"
        and export.get("trigger_status") == 200
        and export.get("completed") is True
        and export.get("download_status") == 200
        and backup.get("trigger_status") == 200
        and backup.get("completed") is True
        and backup.get("restore_trigger_status") == 200,
        "fresh_smoke_stop_line_keeps_phase_e_incomplete": stop_line
        == {
            "fresh_local_export_worker_path_green": True,
            "fresh_local_backup_worker_path_green": True,
            "fresh_local_backup_restore_trigger_green": True,
            "published_image_manifests_present": False,
            "published_tag_rollback_ready": False,
            "phase_e_complete": False,
            "fresh_local_producer_attribution_recorded": True,
        },
        "fresh_smoke_nonclaims_stay_explicit": non_claims
        == [
            "not Docker Hub publication proof",
            "not published baseline rollback pair",
            "not Python stop-writing proof",
            "not restore/upload/media ownership handoff",
            "not cleanup-handoff proof",
            "not external storage sign-off",
            "not Phase E completion",
            "producer logs are local attribution only, not global Python stop-writing proof",
        ],
        "fresh_smoke_records_local_producer_attribution_only": producer == {
            "rust_export_worker_log_mentions_export_job": False,
            "rust_backup_worker_log_mentions_backup_or_role": False,
            "python_worker_log_mentions_fresh_export_or_backup_job": False,
            "export_archive_found_on_shared_storage": True,
            "backup_archive_found_on_shared_storage": True,
            "evidence_files": [
                "08-producer-log-attribution.txt",
                "09-storage-file-attribution.txt",
            ],
            "note": "docker logs did not expose job-specific worker lines in this capture; storage files and API results remain the fresh local proof.",
        },
    }


def build_summary(
    *,
    drill_entrypoint: dict[str, Any],
    fresh_smoke: dict[str, Any],
    nginx_conf: str,
) -> dict[str, Any]:
    entrypoint = audit_drill_entrypoint(drill_entrypoint)
    gateway = audit_gateway_split(nginx_conf)
    smoke = audit_fresh_smoke(fresh_smoke)

    stop_line = {
        "drill_entrypoint_ready": all(entrypoint.values()),
        "gateway_split_ready": all(gateway.values()),
        "fresh_smoke_ready": all(smoke.values()),
    }
    stop_line["phase_e_fresh_local_artifact_worker_smoke_ready"] = all(stop_line.values())

    if stop_line["phase_e_fresh_local_artifact_worker_smoke_ready"]:
        conclusion = (
            "Fresh Phase E local artifact-worker smoke truth is now explicit and "
            "executable: the local drill entrypoint still mounts shared storage "
            "for Rust artifact workers, the gateway still keeps exact export/"
            "backup write routes on Rust with read rollback routes explicit, and "
            "the fresh local export/backup smoke still proves repo-head worker "
            "paths only. Publication proof, Python stop-writing proof, and Phase "
            "E completion remain explicit non-claims."
        )
    else:
        failing = [
            name
            for name, ok in stop_line.items()
            if name != "phase_e_fresh_local_artifact_worker_smoke_ready" and not ok
        ]
        conclusion = (
            "Fresh Phase E local artifact-worker smoke truth drifted across: "
            + ", ".join(failing)
            + "."
        )

    return {
        "files": {
            "drill_entrypoint": display_path(DRILL_ENTRYPOINT),
            "fresh_smoke": display_path(FRESH_SMOKE),
            "nginx_conf": display_path(NGINX_CONF),
        },
        "checks": {
            "drill_entrypoint": entrypoint,
            "gateway_split": gateway,
            "fresh_smoke": smoke,
        },
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit the fresh local Phase E artifact-worker smoke bundle without "
            "overclaiming publication, Python stop-writing, or Phase E completion."
        )
    )
    parser.add_argument(
        "--artifacts-dir",
        type=Path,
        default=None,
        help="Optional directory for the generated summary.json artifact.",
    )
    args = parser.parse_args()

    summary = build_summary(
        drill_entrypoint=_read_json(DRILL_ENTRYPOINT),
        fresh_smoke=_read_json(FRESH_SMOKE),
        nginx_conf=_read_text(NGINX_CONF),
    )

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")

    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print(f"\nWrote {display_path(summary_path)}")
    return 0 if summary["stop_line"]["phase_e_fresh_local_artifact_worker_smoke_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
