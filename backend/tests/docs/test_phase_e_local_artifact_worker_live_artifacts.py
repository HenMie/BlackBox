from __future__ import annotations

import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]

EXPORT_LIVE_DIR = REPO_ROOT / ".omx/artifacts/phase-e-local-artifact-worker-live-export-20260422"
EXPORT_LIVE = EXPORT_LIVE_DIR / "summary.json"
EXPORT_LIVE_TRIGGER = EXPORT_LIVE_DIR / "18-gateway-local-rust-export-trigger-after-schema-fix.json"
EXPORT_LIVE_POLL = EXPORT_LIVE_DIR / "19-gateway-local-rust-export-poll-after-schema-fix.json"
EXPORT_LIVE_DOWNLOAD = EXPORT_LIVE_DIR / "23-gateway-local-rust-export-download-result-after-schema-fix.json"
EXPORT_LIVE_STORAGE = EXPORT_LIVE_DIR / "25-storage-files-final-after-schema-fix.txt"

EXPORT_ROLLBACK_DIR = REPO_ROOT / ".omx/artifacts/phase-e-local-rollback-discoverability-export-20260422"
EXPORT_ROLLBACK = EXPORT_ROLLBACK_DIR / "summary-live.json"
EXPORT_ROLLBACK_TRIGGER = EXPORT_ROLLBACK_DIR / "02-trigger-export.json"
EXPORT_ROLLBACK_POLL = EXPORT_ROLLBACK_DIR / "03-poll-01.json"
EXPORT_ROLLBACK_EXPORTS = EXPORT_ROLLBACK_DIR / "23-rollback-exports.json"
EXPORT_ROLLBACK_DOWNLOAD = EXPORT_ROLLBACK_DIR / "24-rollback-download-result.json"

BACKUP_LIVE_DIR = REPO_ROOT / ".omx/artifacts/phase-e-local-artifact-worker-live-backup-20260422"
BACKUP_LIVE = BACKUP_LIVE_DIR / "summary.json"
BACKUP_LIVE_TRIGGER = BACKUP_LIVE_DIR / "03-gateway-local-rust-backup-trigger.json"
BACKUP_LIVE_POLL = BACKUP_LIVE_DIR / "04-gateway-local-rust-backup-poll.json"
BACKUP_LIVE_STORAGE = BACKUP_LIVE_DIR / "07-storage-files-final.json"
BACKUP_LIVE_TAR_MEMBERS = BACKUP_LIVE_DIR / "08-backup-tar-members.json"

BACKUP_ROLLBACK_DIR = REPO_ROOT / ".omx/artifacts/phase-e-local-rollback-discoverability-backup-20260422"
BACKUP_ROLLBACK = BACKUP_ROLLBACK_DIR / "summary-live.json"
BACKUP_ROLLBACK_TRIGGER = BACKUP_ROLLBACK_DIR / "03-trigger-backup.json"
BACKUP_ROLLBACK_POLL = BACKUP_ROLLBACK_DIR / "04-poll-01.json"
BACKUP_ROLLBACK_JOB = BACKUP_ROLLBACK_DIR / "12-rollback-job.json"
BACKUP_ROLLBACK_BACKUPS = BACKUP_ROLLBACK_DIR / "13-rollback-backups.json"
BACKUP_ROLLBACK_RESTORE = BACKUP_ROLLBACK_DIR / "14-rollback-restore-trigger.json"

PUBLISHED_SMOKE_DIR = (
    REPO_ROOT / ".omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-20260427b"
)
PUBLISHED_SMOKE = PUBLISHED_SMOKE_DIR / "summary.json"
PUBLISHED_RUNTIME = PUBLISHED_SMOKE_DIR / "00-runtime-snapshot.json"
PUBLISHED_IMAGE_INSPECT = PUBLISHED_SMOKE_DIR / "01-published-image-inspect.json"


def _json(path: Path):
    return json.loads(path.read_text())


def test_export_local_live_artifact_keeps_scope_narrow_but_records_rust_written_export():
    summary = _json(EXPORT_LIVE)

    assert summary["scope"] == "isolated local repo-head Rust export live proof"
    assert summary["project"] == "blackbox-phase-e-local-drill"
    assert summary["local_images"]["rust_export_worker"] == "local/blackbox-rust-export-worker:phase-e-local"
    assert summary["successful_job_id"] == "3e1acfd9-f0cd-47c5-b182-9111d2434a17"
    assert summary["successful_archive"].endswith(
        "/storage/exports/0f359155-b8fa-476e-b1e0-e5e438352351/3e1acfd9-f0cd-47c5-b182-9111d2434a17.tar.gz"
    )
    assert "Rust export worker can complete an export job and write a downloadable archive under the shared normal export root" in summary["proves"]
    assert "Python stop-writing proof" in summary["does_not_prove"]
    assert "post-handoff rollback discoverability after a real owner flip" in summary["does_not_prove"]
    assert "Phase E completion or Phase 5 decommission" in summary["does_not_prove"]


def test_export_local_live_bundle_keeps_same_job_id_across_trigger_poll_download_and_storage():
    summary = _json(EXPORT_LIVE)
    trigger = _json(EXPORT_LIVE_TRIGGER)
    polls = _json(EXPORT_LIVE_POLL)
    download = _json(EXPORT_LIVE_DOWNLOAD)
    storage_text = EXPORT_LIVE_STORAGE.read_text()

    job_id = summary["successful_job_id"]
    filename = f"{job_id}.tar.gz"
    completed = polls[-1]

    assert trigger["body"]["job_id"] == job_id
    assert completed["job_status"]["body"]["id"] == job_id
    assert completed["job_status"]["body"]["result"]["filename"] == filename
    assert completed["exports"]["body"]["exports"][0]["job_id"] == job_id
    assert completed["exports"]["body"]["exports"][0]["filename"] == filename
    assert download["status"] == 200
    assert download["headers"]["content-disposition"] == f'attachment; filename="{filename}"'
    assert f"/{filename}" in storage_text


def test_export_local_rollback_artifact_is_supplement_only_not_completion_grade_proof():
    summary = _json(EXPORT_ROLLBACK)

    assert summary["job_id"] == "0fe9dcf8-2076-4600-8927-7df91a52f5ee"
    assert summary["rollback_job_status"] == 200
    assert summary["rollback_exports_status"] == 200
    assert summary["rollback_download_status"] == 200
    assert summary["restored_job_status"] == 200
    assert summary["restored_exports_status"] == 200
    assert summary["restored_download_status"] == 200


def test_export_local_rollback_bundle_keeps_same_job_id_across_trigger_status_exports_and_download():
    summary = _json(EXPORT_ROLLBACK)
    trigger = _json(EXPORT_ROLLBACK_TRIGGER)
    poll = _json(EXPORT_ROLLBACK_POLL)
    exports = _json(EXPORT_ROLLBACK_EXPORTS)
    download = _json(EXPORT_ROLLBACK_DOWNLOAD)

    job_id = summary["job_id"]
    filename = f"{job_id}.tar.gz"

    assert trigger["body"]["job_id"] == job_id
    assert poll["job_status"]["body"]["id"] == job_id
    assert poll["job_status"]["body"]["result"]["filename"] == filename
    assert exports["body"]["exports"][0]["job_id"] == job_id
    assert exports["body"]["exports"][0]["filename"] == filename
    assert download["status"] == 200
    assert download["headers"]["content-disposition"] == f'attachment; filename="{filename}"'


def test_backup_local_live_artifact_keeps_scope_narrow_but_records_rust_written_backup():
    summary = _json(BACKUP_LIVE)

    assert summary["scope"] == "isolated local repo-head Rust backup live proof"
    assert summary["project"] == "blackbox-phase-e-local-drill"
    assert summary["successful_job_id"] == "37051525-c5f8-4fd7-a571-54d6c205d06c"
    assert summary["successful_archive"].endswith(
        "/storage/backups/a77d99ff-0e4e-4dc3-93a4-ee19a08c85bc/2026-04-22.tar.gz"
    )
    assert "Rust backup worker can write a backup archive under the shared normal backup root" in summary["proves"]
    assert "Python stop-writing proof" in summary["does_not_prove"]
    assert "post-handoff rollback discoverability after a real owner flip" in summary["does_not_prove"]
    assert "Phase E completion or Phase 5 decommission" in summary["does_not_prove"]


def test_backup_local_live_bundle_keeps_same_job_id_across_trigger_poll_storage_and_tar_members():
    summary = _json(BACKUP_LIVE)
    trigger = _json(BACKUP_LIVE_TRIGGER)
    polls = _json(BACKUP_LIVE_POLL)
    storage = _json(BACKUP_LIVE_STORAGE)
    tar_members = _json(BACKUP_LIVE_TAR_MEMBERS)

    job_id = summary["successful_job_id"]
    filename = summary["successful_archive"].split("/")[-1]
    target_date = summary["target_date"]
    completed = polls[-1]

    assert trigger["body"]["job_id"] == job_id
    assert trigger["body"]["target_date"] == target_date
    assert completed["job_status"]["body"]["id"] == job_id
    assert completed["job_status"]["body"]["result"]["filename"] == filename
    assert completed["job_status"]["body"]["result"]["target_date"] == target_date
    assert completed["backups"]["body"]["backups"][0]["filename"] == filename
    assert completed["backups"]["body"]["backups"][0]["date"] == target_date
    assert any(item["path"].endswith(f"/{filename}") for item in storage)
    assert tar_members["exists"] is True
    assert tar_members["backup_path"].endswith(f"/{filename}")
    assert tar_members["members"] == [{"name": "data.json", "size": 1850, "type": "file"}]


def test_backup_local_rollback_artifact_is_supplement_only_not_completion_grade_proof():
    summary = _json(BACKUP_ROLLBACK)

    assert summary["job_id"] == "7ae9872f-c170-4480-8ab8-f2a1d5917336"
    assert summary["rollback_job_status"] == 200
    assert summary["rollback_backups_status"] == 200
    assert summary["rollback_restore_status"] == 200
    assert summary["restored_job_status"] == 200
    assert summary["restored_backups_status"] == 200
    assert summary["filename"] == "2026-04-22.tar.gz"


def test_backup_local_rollback_bundle_keeps_same_job_id_across_trigger_status_list_and_restore():
    summary = _json(BACKUP_ROLLBACK)
    trigger = _json(BACKUP_ROLLBACK_TRIGGER)
    poll = _json(BACKUP_ROLLBACK_POLL)
    job = _json(BACKUP_ROLLBACK_JOB)
    backups = _json(BACKUP_ROLLBACK_BACKUPS)
    restore = _json(BACKUP_ROLLBACK_RESTORE)

    job_id = summary["job_id"]
    filename = summary["filename"]

    assert trigger["body"]["job_id"] == job_id
    assert poll["job_status"]["body"]["id"] == job_id
    assert poll["job_status"]["body"]["result"]["filename"] == filename
    assert job["body"]["id"] == job_id
    assert job["body"]["result"]["filename"] == filename
    assert backups["body"]["backups"][0]["filename"] == filename
    assert restore["status"] == 200
    assert restore["body"]["status"] == "pending"


def test_published_artifact_worker_smoke_uses_v0213_release_tags_but_keeps_phase_e_incomplete():
    summary = _json(PUBLISHED_SMOKE)
    runtime = _json(PUBLISHED_RUNTIME)
    published_images = _json(PUBLISHED_IMAGE_INSPECT)

    assert summary["project_name"] == "blackbox-phase-e-published-drill"
    assert summary["scope"] == (
        "fresh Phase E local artifact-worker smoke against running "
        "blackbox-phase-e-published-drill stack"
    )
    assert summary["base_url"] == "http://127.0.0.1:3312"
    assert summary["stop_line"] == {
        "fresh_local_export_worker_path_green": True,
        "fresh_local_backup_worker_path_green": True,
        "fresh_local_backup_restore_trigger_green": True,
        "published_image_manifests_present": True,
        "published_tag_rollback_ready": True,
        "phase_e_complete": False,
        "fresh_local_producer_attribution_recorded": True,
    }
    assert runtime["local_image_check"]["all_expected_images_match"] is True
    assert {
        service: runtime["local_image_check"]["services"][service]["image"]
        for service in runtime["local_image_check"]["services"]
    } == {
        "blackbox-gateway": "chouann/blackbox-gateway:0.2.13",
        "blackbox-rust-api": "chouann/blackbox-rust-api:0.2.13",
        "blackbox-rust-export-worker": "chouann/blackbox-rust-export-worker:0.2.13",
        "blackbox-rust-backup-worker": "chouann/blackbox-rust-backup-worker:0.2.13",
    }
    assert {item["image"]: item["architecture"] for item in published_images} == {
        "chouann/blackbox-rust-api:0.2.13": "amd64",
        "chouann/blackbox-gateway:0.2.13": "amd64",
        "chouann/blackbox-rust-export-worker:0.2.13": "amd64",
        "chouann/blackbox-rust-backup-worker:0.2.13": "amd64",
    }
    assert all(item["repo_digests"] for item in published_images)
    assert summary["publication_evidence"]["published_release_tags"] == [
        "v0.2.12",
        "v0.2.13",
    ]
    assert summary["publication_evidence"]["published_tag_restart_services"] == [
        "blackbox-rust-export-worker",
        "blackbox-rust-backup-worker",
    ]
