#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
PUBLISHED_SMOKE_DIR = (
    REPO_ROOT / ".omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-20260427b"
)
PUBLISHED_SMOKE = PUBLISHED_SMOKE_DIR / "summary.json"
PUBLISHED_RUNTIME = PUBLISHED_SMOKE_DIR / "00-runtime-snapshot.json"
PUBLISHED_IMAGE_INSPECT = PUBLISHED_SMOKE_DIR / "01-published-image-inspect.json"
PUBLISHED_ROLLBACK_DIR = (
    REPO_ROOT / ".omx/artifacts/phase-e-published-rollback-discoverability-v0213-20260427"
)
PUBLISHED_ROLLBACK = PUBLISHED_ROLLBACK_DIR / "summary.json"
NO_PYTHON_WORKER_DIR = (
    REPO_ROOT
    / ".omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-no-python-worker-gating-20260427"
)
NO_PYTHON_WORKER_SMOKE = NO_PYTHON_WORKER_DIR / "summary.json"
NO_PYTHON_WORKER_STATUS = NO_PYTHON_WORKER_DIR / "10-worker-status.txt"
RUST_ONLY_DIR = (
    REPO_ROOT / ".omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-rust-only-exact-match-20260427"
)
RUST_ONLY_RUNTIME = RUST_ONLY_DIR / "00-runtime-snapshot.json"
RUST_ONLY_EXPORT_TRIGGER = RUST_ONLY_DIR / "02-export-trigger.json"
RUST_ONLY_EXPORT_POLLS = RUST_ONLY_DIR / "03-export-polls.json"
RUST_ONLY_EXPORT_DOWNLOAD = RUST_ONLY_DIR / "04-export-download.json"
RUST_ONLY_BACKUP_TRIGGER = RUST_ONLY_DIR / "05-backup-trigger.json"
RUST_ONLY_BACKUP_POLLS = RUST_ONLY_DIR / "06-backup-polls.json"
RUST_ONLY_RESTORE_TRIGGER = RUST_ONLY_DIR / "07-restore-trigger-for-backup.json"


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
        / f"backend-rust-phase-e-published-artifact-worker-smoke-audit-{now_utc_compact()}"
    )
    artifact_dir.mkdir(parents=True, exist_ok=True)
    return artifact_dir


def display_path(path: Path) -> str:
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def _read_json(path: Path) -> dict[str, Any] | list[dict[str, Any]]:
    return json.loads(path.read_text())


def _read_text(path: Path) -> str:
    return path.read_text()


def _final_export_body(export_polls: list[dict[str, Any]]) -> dict[str, Any]:
    if not export_polls:
        return {}
    return export_polls[-1].get("job_status", {}).get("body", {})


def _final_backup_body(backup_polls: list[dict[str, Any]]) -> dict[str, Any]:
    if not backup_polls:
        return {}
    return backup_polls[-1].get("job_status", {}).get("body", {})


def _is_strict_positive_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _is_nonempty_str(value: object) -> bool:
    return isinstance(value, str) and value != ""


def _nested_list_payload(
    payload: dict[str, Any],
    *keys: str,
) -> tuple[list[dict[str, Any]], bool]:
    current: Any = payload
    for key in keys:
        if not isinstance(current, dict):
            return [], False
        current = current.get(key)
    if not isinstance(current, list):
        return [], False
    if not all(isinstance(item, dict) for item in current):
        return [], False
    return current, True


def _dict_payload(payload: dict[str, Any], *keys: str) -> tuple[dict[str, Any], bool]:
    current: Any = payload
    for key in keys:
        if not isinstance(current, dict):
            return {}, False
        current = current.get(key)
    if not isinstance(current, dict):
        return {}, False
    return current, True


def build_evidence_layers(
    *,
    published_rollback: dict[str, Any],
    rust_only_export_trigger: dict[str, Any],
    rust_only_export_polls: list[dict[str, Any]],
    rust_only_export_download: dict[str, Any],
    rust_only_backup_trigger: dict[str, Any],
    rust_only_backup_polls: list[dict[str, Any]],
) -> dict[str, Any]:
    export_body = _final_export_body(rust_only_export_polls)
    export_result, export_result_shape_valid = _dict_payload(export_body, "result")
    backup_body = _final_backup_body(rust_only_backup_polls)
    backup_result, backup_result_shape_valid = _dict_payload(backup_body, "result")
    return {
        "published_rollback_discoverability": {
            "export_job_id": published_rollback.get("export_job_id"),
            "backup_job_id": published_rollback.get("backup_job_id"),
            "backup_filename": published_rollback.get("backup_filename"),
        },
        "rust_only_writer_attribution": {
            "export_job_id": rust_only_export_trigger.get("body", {}).get("job_id"),
            "export_filename": export_result.get("filename"),
            "export_download_bytes": rust_only_export_download.get("body_bytes"),
            "backup_job_id": rust_only_backup_trigger.get("body", {}).get("job_id"),
            "backup_target_date": rust_only_backup_trigger.get("body", {}).get(
                "target_date"
            ),
            "backup_filename": backup_result.get("filename"),
            "backup_size_bytes": backup_result.get("size_bytes"),
        },
        "evidence_shape": {
            "rust_only_export_job_result_is_object": export_result_shape_valid,
            "rust_only_backup_job_result_is_object": backup_result_shape_valid,
        },
        "acceptance_gaps": {
            "final_phase_e_wide_python_stop_writing_acceptance": "missing",
            "cleanup_coupled_backup_handoff_acceptance": "missing",
            "external_storage_sign_off": "missing",
            "restore_upload_media_ownership_handoff": "missing",
            "cleanup_handoff_proof": "missing",
            "phase_e_completion": "missing",
        },
        "acceptance_notes": {
            "backup_filename_shared_date_not_artifact_identity": (
                "backup filenames are date-based; matching backup_filename values do not "
                "collapse distinct rollback and rust-only writer-attribution job IDs into "
                "one acceptance artifact"
            ),
        },
    }


def audit_published_acceptance_gap(
    published_rollback: dict[str, Any],
    rust_only_export_trigger: dict[str, Any],
    rust_only_backup_trigger: dict[str, Any],
    rust_only_backup_polls: list[dict[str, Any]],
    rust_only_restore_trigger: dict[str, Any],
) -> dict[str, bool]:
    rollback_export_job_id = published_rollback.get("export_job_id")
    rollback_backup_job_id = published_rollback.get("backup_job_id")
    rust_only_export_job_id = rust_only_export_trigger.get("body", {}).get("job_id")
    rust_only_backup_job_id = rust_only_backup_trigger.get("body", {}).get("job_id")
    rust_only_backup_body = _final_backup_body(rust_only_backup_polls)
    rust_only_backup_result, rust_only_backup_result_shape_valid = _dict_payload(
        rust_only_backup_body,
        "result",
    )
    restore_body = rust_only_restore_trigger.get("body") or ""
    restore_raw = rust_only_restore_trigger.get("raw") or ""
    return {
        "published_acceptance_gap_keeps_rollback_export_distinct_from_rust_only_attribution": _is_nonempty_str(
            rollback_export_job_id
        )
        and _is_nonempty_str(rust_only_export_job_id)
        and rollback_export_job_id != rust_only_export_job_id,
        "published_acceptance_gap_keeps_rollback_backup_distinct_from_rust_only_attribution": _is_nonempty_str(
            rollback_backup_job_id
        )
        and _is_nonempty_str(rust_only_backup_job_id)
        and rollback_backup_job_id != rust_only_backup_job_id,
        "published_acceptance_gap_keeps_historical_restore_502_below_current_completion": rust_only_restore_trigger.get(
            "status"
        )
        == 502,
        "published_acceptance_gap_records_restore_bad_gateway_body": "502 Bad Gateway"
        in restore_body
        and "502 Bad Gateway" in restore_raw,
        "published_acceptance_gap_backup_job_result_is_object": rust_only_backup_result_shape_valid,
        "published_acceptance_gap_keeps_same_backup_filename_below_same_artifact_claim": _is_nonempty_str(
            rollback_backup_job_id
        )
        and _is_nonempty_str(rust_only_backup_job_id)
        and rollback_backup_job_id != rust_only_backup_job_id
        and rust_only_backup_result_shape_valid
        and published_rollback.get("backup_filename")
        == rust_only_backup_result.get("filename"),
    }


def audit_published_live(
    summary: dict[str, Any],
    runtime: dict[str, Any],
    image_inspect: list[dict[str, Any]],
) -> dict[str, bool]:
    expected_images = {
        "blackbox-gateway": "chouann/blackbox-gateway:0.2.13",
        "blackbox-rust-api": "chouann/blackbox-rust-api:0.2.13",
        "blackbox-rust-export-worker": "chouann/blackbox-rust-export-worker:0.2.13",
        "blackbox-rust-backup-worker": "chouann/blackbox-rust-backup-worker:0.2.13",
    }
    runtime_services = runtime.get("local_image_check", {}).get("services", {})
    runtime_images_match = {
        service: runtime_services.get(service, {}).get("image")
        for service in expected_images
    } == expected_images
    published_image_arches = {item["image"]: item["architecture"] for item in image_inspect}

    return {
        "published_live_smoke_keeps_release_tag_runtime_green": summary.get("project_name")
        == "blackbox-phase-e-published-drill"
        and summary.get("scope")
        == "fresh Phase E local artifact-worker smoke against running blackbox-phase-e-published-drill stack"
        and summary.get("base_url") == "http://127.0.0.1:3312"
        and summary.get("export", {}).get("trigger_status") == 200
        and summary.get("export", {}).get("completed") is True
        and summary.get("export", {}).get("download_status") == 200
        and summary.get("backup", {}).get("trigger_status") == 200
        and summary.get("backup", {}).get("completed") is True
        and summary.get("backup", {}).get("restore_trigger_status") == 200,
        "published_live_smoke_records_closed_publication_baseline_as_prerequisite_only": summary.get(
            "stop_line"
        )
        == {
            "fresh_local_export_worker_path_green": True,
            "fresh_local_backup_worker_path_green": True,
            "fresh_local_backup_restore_trigger_green": True,
            "published_image_manifests_present": True,
            "published_tag_rollback_ready": True,
            "phase_e_complete": False,
            "fresh_local_producer_attribution_recorded": True,
        }
        and summary.get("non_claims")
        == [
            "published baseline/rollback evidence is prerequisite only, not completion-grade rollback proof",
            "not Python stop-writing proof",
            "not restore/upload/media ownership handoff",
            "not cleanup-handoff proof",
            "not external storage sign-off",
            "not Phase E completion",
            "producer logs are local attribution only, not global Python stop-writing proof",
        ],
        "published_live_smoke_uses_true_remote_v0213_images": runtime.get("local_image_check", {}).get(
            "all_expected_images_match"
        )
        is True
        and runtime_images_match
        and published_image_arches == {
            "chouann/blackbox-rust-api:0.2.13": "amd64",
            "chouann/blackbox-gateway:0.2.13": "amd64",
            "chouann/blackbox-rust-export-worker:0.2.13": "amd64",
            "chouann/blackbox-rust-backup-worker:0.2.13": "amd64",
        }
        and all(item.get("repo_digests") for item in image_inspect),
    }


def audit_published_rollback(summary: dict[str, Any]) -> dict[str, bool]:
    return {
        "published_same_artifact_rollback_keeps_export_paths_green": summary == {
            "export_job_id": summary["export_job_id"],
            "backup_job_id": summary["backup_job_id"],
            "backup_filename": summary["backup_filename"],
            "rollback_export_job_status": 200,
            "rollback_exports_status": 200,
            "rollback_download_status": 200,
            "rollback_backup_job_status": 200,
            "rollback_backups_status": 200,
            "rollback_restore_status": 200,
            "restored_export_job_status": 200,
            "restored_exports_status": 200,
            "restored_download_status": 200,
            "restored_backup_job_status": 200,
            "restored_backups_status": 200,
            "restored_restore_status": 200,
        }
    }


def audit_no_python_worker(summary: dict[str, Any], worker_status: str) -> dict[str, bool]:
    normalized_status = " ".join(worker_status.split())
    return {
        "published_worker_down_candidate_keeps_exact_match_paths_green": summary.get("project_name")
        == "blackbox-phase-e-published-drill"
        and summary.get("export", {}).get("trigger_status") == 200
        and summary.get("export", {}).get("completed") is True
        and summary.get("export", {}).get("download_status") == 200
        and summary.get("backup", {}).get("trigger_status") == 200
        and summary.get("backup", {}).get("completed") is True
        and summary.get("backup", {}).get("restore_trigger_status") == 200
        and summary.get("stop_line", {}).get("published_image_manifests_present") is True
        and summary.get("stop_line", {}).get("published_tag_rollback_ready") is True
        and "blackbox-phase-e-published-drill-blackbox-worker-1 chouann/blackbox-worker:latest Exited"
        in normalized_status
        and "blackbox-phase-e-published-drill-blackbox-rust-export-worker-1 chouann/blackbox-rust-export-worker:0.2.13 Up"
        in normalized_status
        and "blackbox-phase-e-published-drill-blackbox-rust-backup-worker-1 chouann/blackbox-rust-backup-worker:0.2.13 Up"
        in normalized_status,
    }


def audit_rust_only_partial(
    runtime: dict[str, Any],
    export_trigger: dict[str, Any],
    export_polls: list[dict[str, Any]],
    export_download: dict[str, Any],
    backup_trigger: dict[str, Any],
    backup_polls: list[dict[str, Any]],
    restore_trigger: dict[str, Any],
) -> dict[str, bool]:
    final_export = export_polls[-1]
    final_backup = backup_polls[-1]
    return {
        "published_rust_only_exact_match_keeps_export_backup_green_but_restore_historical_502": runtime.get(
            "local_image_check", {}
        ).get("all_expected_images_match")
        is True
        and export_trigger.get("status") == 200
        and final_export.get("job_status", {}).get("body", {}).get("status") == "completed"
        and export_download.get("status") == 200
        and backup_trigger.get("status") == 200
        and final_backup.get("job_status", {}).get("body", {}).get("status") == "completed"
        and restore_trigger.get("status") == 502,
    }


def audit_rust_only_export_same_artifact_writer_attribution(
    runtime: dict[str, Any],
    export_trigger: dict[str, Any],
    export_polls: list[dict[str, Any]],
    export_download: dict[str, Any],
) -> dict[str, bool]:
    snapshot = runtime.get("snapshot", {})
    runtime_services = runtime.get("local_image_check", {}).get("services", {})
    rust_services_ready = all(
        runtime_services.get(service, {}).get("state") == "running"
        and runtime_services.get(service, {}).get("health") == "healthy"
        and runtime_services.get(service, {}).get("matches_expected_local_image") is True
        for service in (
            "blackbox-rust-api",
            "blackbox-rust-export-worker",
        )
    )
    python_write_services_absent = (
        snapshot.get("blackbox-api") is None and snapshot.get("blackbox-worker") is None
    )
    if not export_polls:
        final_export: dict[str, Any] = {}
    else:
        final_export = export_polls[-1]

    trigger_body = export_trigger.get("body", {})
    job_id = trigger_body.get("job_id")
    expected_filename = f"{job_id}.tar.gz" if _is_nonempty_str(job_id) else None
    job_status_body = final_export.get("job_status", {}).get("body", {})
    job_result, job_result_shape_valid = _dict_payload(job_status_body, "result")
    export_records, export_records_shape_valid = _nested_list_payload(
        final_export,
        "exports",
        "body",
        "exports",
    )
    matching_export = next(
        (record for record in export_records if record.get("job_id") == job_id),
        {},
    )
    download_headers = {
        str(key).lower(): value for key, value in export_download.get("headers", {}).items()
    }
    content_disposition = download_headers.get("content-disposition")

    observed_size = job_result.get("size_bytes")

    return {
        "published_rust_only_export_same_artifact_writer_attribution_ready": _is_nonempty_str(
            job_id
        )
        and rust_services_ready
        and python_write_services_absent
        and export_trigger.get("status") == 200
        and job_status_body.get("id") == job_id
        and job_status_body.get("job_type") == "export"
        and job_status_body.get("status") == "completed"
        and job_result_shape_valid
        and job_result.get("download_ready") is True
        and job_result.get("filename") == expected_filename
        and _is_strict_positive_int(observed_size)
        and export_records_shape_valid
        and matching_export.get("status") == "completed"
        and matching_export.get("filename") == expected_filename
        and matching_export.get("download_ready") is True
        and matching_export.get("size_bytes") == observed_size
        and export_download.get("status") == 200
        and export_download.get("body_bytes") == observed_size
        and content_disposition == f'attachment; filename="{expected_filename}"',
    }


def audit_rust_only_backup_same_artifact_writer_attribution(
    runtime: dict[str, Any],
    backup_trigger: dict[str, Any],
    backup_polls: list[dict[str, Any]],
) -> dict[str, bool]:
    snapshot = runtime.get("snapshot", {})
    runtime_services = runtime.get("local_image_check", {}).get("services", {})
    rust_services_ready = all(
        runtime_services.get(service, {}).get("state") == "running"
        and runtime_services.get(service, {}).get("health") == "healthy"
        and runtime_services.get(service, {}).get("matches_expected_local_image") is True
        for service in (
            "blackbox-rust-api",
            "blackbox-rust-backup-worker",
        )
    )
    python_write_services_absent = (
        snapshot.get("blackbox-api") is None and snapshot.get("blackbox-worker") is None
    )
    if not backup_polls:
        final_backup: dict[str, Any] = {}
    else:
        final_backup = backup_polls[-1]

    trigger_body = backup_trigger.get("body", {})
    job_id = trigger_body.get("job_id")
    target_date = trigger_body.get("target_date")
    job_status_body = final_backup.get("job_status", {}).get("body", {})
    job_result, job_result_shape_valid = _dict_payload(job_status_body, "result")
    backup_records, backup_records_shape_valid = _nested_list_payload(
        final_backup,
        "backups",
        "body",
        "backups",
    )
    matching_backup = next(
        (
            record
            for record in backup_records
            if record.get("filename") == job_result.get("filename")
        ),
        {},
    )

    observed_size = job_result.get("size_bytes")

    return {
        "published_rust_only_backup_same_artifact_writer_attribution_ready": _is_nonempty_str(
            job_id
        )
        and _is_nonempty_str(target_date)
        and rust_services_ready
        and python_write_services_absent
        and backup_trigger.get("status") == 200
        and job_status_body.get("id") == job_id
        and job_status_body.get("job_type") == "backup"
        and job_status_body.get("status") == "completed"
        and job_result_shape_valid
        and job_result.get("target_date") == target_date
        and _is_strict_positive_int(observed_size)
        and backup_records_shape_valid
        and matching_backup.get("date") == target_date
        and matching_backup.get("size_bytes") == observed_size
        and matching_backup.get("filename") == job_result.get("filename"),
    }


def build_summary(
    *,
    published_smoke: dict[str, Any],
    published_runtime: dict[str, Any],
    published_image_inspect: list[dict[str, Any]],
    published_rollback: dict[str, Any],
    no_python_worker_smoke: dict[str, Any],
    no_python_worker_status: str,
    rust_only_runtime: dict[str, Any],
    rust_only_export_trigger: dict[str, Any],
    rust_only_export_polls: list[dict[str, Any]],
    rust_only_export_download: dict[str, Any],
    rust_only_backup_trigger: dict[str, Any],
    rust_only_backup_polls: list[dict[str, Any]],
    rust_only_restore_trigger: dict[str, Any],
) -> dict[str, Any]:
    live = audit_published_live(
        published_smoke,
        published_runtime,
        published_image_inspect,
    )
    rollback = audit_published_rollback(published_rollback)
    no_python = audit_no_python_worker(
        no_python_worker_smoke,
        no_python_worker_status,
    )
    rust_only = audit_rust_only_partial(
        rust_only_runtime,
        rust_only_export_trigger,
        rust_only_export_polls,
        rust_only_export_download,
        rust_only_backup_trigger,
        rust_only_backup_polls,
        rust_only_restore_trigger,
    )
    rust_only_export_writer = audit_rust_only_export_same_artifact_writer_attribution(
        rust_only_runtime,
        rust_only_export_trigger,
        rust_only_export_polls,
        rust_only_export_download,
    )
    rust_only_backup_writer = audit_rust_only_backup_same_artifact_writer_attribution(
        rust_only_runtime,
        rust_only_backup_trigger,
        rust_only_backup_polls,
    )
    acceptance_gap = audit_published_acceptance_gap(
        published_rollback,
        rust_only_export_trigger,
        rust_only_backup_trigger,
        rust_only_backup_polls,
        rust_only_restore_trigger,
    )
    evidence_layers = build_evidence_layers(
        published_rollback=published_rollback,
        rust_only_export_trigger=rust_only_export_trigger,
        rust_only_export_polls=rust_only_export_polls,
        rust_only_export_download=rust_only_export_download,
        rust_only_backup_trigger=rust_only_backup_trigger,
        rust_only_backup_polls=rust_only_backup_polls,
    )

    stop_line = {
        "published_release_live_ready": all(live.values()),
        "published_same_artifact_rollback_ready": all(rollback.values()),
        "published_worker_down_candidate_ready": all(no_python.values()),
        "published_rust_only_exact_match_partial_ready": all(rust_only.values()),
        "published_rust_only_export_same_artifact_writer_ready": all(
            rust_only_export_writer.values()
        ),
        "published_rust_only_backup_same_artifact_writer_ready": all(
            rust_only_backup_writer.values()
        ),
        "published_acceptance_gap_truth_ready": all(acceptance_gap.values()),
    }
    stop_line["phase_e_published_artifact_worker_truth_ready"] = all(stop_line.values())

    if stop_line["phase_e_published_artifact_worker_truth_ready"]:
        conclusion = (
            "Published Phase E artifact-worker truth is now explicit and executable: "
            "the published `v0.2.13` Rust API/gateway/export-worker/backup-worker image set "
            "can run the exact-match export/backup paths green, the same published drill can "
            "rollback BACKUP_READ_API_UPSTREAM to Python and still read the same Rust-produced "
            "export/backup artifacts, and a worker-down candidate drill shows the exact-match "
            "export/backup paths still complete while `blackbox-worker` is stopped. A stronger "
            "partial drill also shows exact-match export/backup still run green with both "
            "`blackbox-worker` and `blackbox-api` stopped, while the historical restore probe "
            "recorded a 502 before the current repo-head restore exact-match ingress/job-emitter "
            "cutover; the export side of that rust-only drill now also keeps one same "
            "job id / filename / download byte count aligned from Rust trigger through "
            "job status, export history, and download while no Python API/worker is present "
            "in the running snapshot. The backup side likewise keeps one same job id / "
            "target date / filename / size aligned from Rust trigger through job status "
            "and backup list with no Python API/worker present. This sharpens the remaining "
            "gap to explicit Python stop-writing claim acceptance, cleanup-coupled backup "
            "handoff acceptance, external storage sign-off, and the non-Batch-A Phase E "
            "lanes rather than missing published release-path smoke. The 2026-04-29 "
            "acceptance-gap check also records that the published rollback export/backup "
            "job IDs stay distinct from the rust-only writer-attribution job IDs, so the "
            "current evidence remains support for a future handoff acceptance rather than "
            "final stop-writing acceptance or external sign-off."
        )
    else:
        failing = [
            name
            for name, ok in stop_line.items()
            if name != "phase_e_published_artifact_worker_truth_ready" and not ok
        ]
        conclusion = (
            "Published Phase E artifact-worker truth drifted across: "
            + ", ".join(failing)
            + "."
        )

    return {
        "files": {
            "published_smoke": display_path(PUBLISHED_SMOKE),
            "published_runtime": display_path(PUBLISHED_RUNTIME),
            "published_image_inspect": display_path(PUBLISHED_IMAGE_INSPECT),
            "published_rollback": display_path(PUBLISHED_ROLLBACK),
            "no_python_worker_smoke": display_path(NO_PYTHON_WORKER_SMOKE),
            "no_python_worker_status": display_path(NO_PYTHON_WORKER_STATUS),
            "rust_only_runtime": display_path(RUST_ONLY_RUNTIME),
            "rust_only_export_trigger": display_path(RUST_ONLY_EXPORT_TRIGGER),
            "rust_only_export_polls": display_path(RUST_ONLY_EXPORT_POLLS),
            "rust_only_export_download": display_path(RUST_ONLY_EXPORT_DOWNLOAD),
            "rust_only_backup_trigger": display_path(RUST_ONLY_BACKUP_TRIGGER),
            "rust_only_backup_polls": display_path(RUST_ONLY_BACKUP_POLLS),
            "rust_only_restore_trigger": display_path(RUST_ONLY_RESTORE_TRIGGER),
        },
        "checks": {
            "published_live": live,
            "published_rollback": rollback,
            "no_python_worker_candidate": no_python,
            "rust_only_partial": rust_only,
            "rust_only_export_same_artifact_writer": rust_only_export_writer,
            "rust_only_backup_same_artifact_writer": rust_only_backup_writer,
            "published_acceptance_gap": acceptance_gap,
        },
        "evidence_layers": evidence_layers,
        "stop_line": stop_line,
        "phase_e_complete": False,
        "non_claims": [
            "not final Phase E-wide Python stop-writing proof acceptance",
            "not cleanup-coupled backup handoff acceptance",
            "not external storage sign-off",
            "not restore/upload/media ownership handoff",
            "not cleanup-handoff proof",
            "not Phase E completion",
        ],
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit the published Phase E artifact-worker live/rollback/worker-down proof "
            "bundle without overclaiming full Phase E completion."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path, default=None)
    args = parser.parse_args()

    summary = build_summary(
        published_smoke=_read_json(PUBLISHED_SMOKE),
        published_runtime=_read_json(PUBLISHED_RUNTIME),
        published_image_inspect=_read_json(PUBLISHED_IMAGE_INSPECT),
        published_rollback=_read_json(PUBLISHED_ROLLBACK),
        no_python_worker_smoke=_read_json(NO_PYTHON_WORKER_SMOKE),
        no_python_worker_status=_read_text(NO_PYTHON_WORKER_STATUS),
        rust_only_runtime=_read_json(RUST_ONLY_RUNTIME),
        rust_only_export_trigger=_read_json(RUST_ONLY_EXPORT_TRIGGER),
        rust_only_export_polls=_read_json(RUST_ONLY_EXPORT_POLLS),
        rust_only_export_download=_read_json(RUST_ONLY_EXPORT_DOWNLOAD),
        rust_only_backup_trigger=_read_json(RUST_ONLY_BACKUP_TRIGGER),
        rust_only_backup_polls=_read_json(RUST_ONLY_BACKUP_POLLS),
        rust_only_restore_trigger=_read_json(RUST_ONLY_RESTORE_TRIGGER),
    )

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")

    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print(f"\nWrote {display_path(summary_path)}")
    return 0 if summary["stop_line"]["phase_e_published_artifact_worker_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
