from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "audit_backend_rust_phase_e_published_artifact_worker_smoke.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_phase_e_published_artifact_worker_smoke",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _summary(module, **overrides):
    payload = {
        "published_smoke": json.loads(
            (
                REPO_ROOT
                / ".omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-20260427b/summary.json"
            ).read_text()
        ),
        "published_runtime": json.loads(
            (
                REPO_ROOT
                / ".omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-20260427b/00-runtime-snapshot.json"
            ).read_text()
        ),
        "published_image_inspect": json.loads(
            (
                REPO_ROOT
                / ".omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-20260427b/01-published-image-inspect.json"
            ).read_text()
        ),
        "published_rollback": json.loads(
            (
                REPO_ROOT
                / ".omx/artifacts/phase-e-published-rollback-discoverability-v0213-20260427/summary.json"
            ).read_text()
        ),
        "no_python_worker_smoke": json.loads(
            (
                REPO_ROOT
                / ".omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-no-python-worker-gating-20260427/summary.json"
            ).read_text()
        ),
        "no_python_worker_status": (
            REPO_ROOT
            / ".omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-no-python-worker-gating-20260427/10-worker-status.txt"
        ).read_text(),
        "rust_only_runtime": json.loads(
            (
                REPO_ROOT
                / ".omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-rust-only-exact-match-20260427/00-runtime-snapshot.json"
            ).read_text()
        ),
        "rust_only_export_trigger": json.loads(
            (
                REPO_ROOT
                / ".omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-rust-only-exact-match-20260427/02-export-trigger.json"
            ).read_text()
        ),
        "rust_only_export_polls": json.loads(
            (
                REPO_ROOT
                / ".omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-rust-only-exact-match-20260427/03-export-polls.json"
            ).read_text()
        ),
        "rust_only_export_download": json.loads(
            (
                REPO_ROOT
                / ".omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-rust-only-exact-match-20260427/04-export-download.json"
            ).read_text()
        ),
        "rust_only_backup_trigger": json.loads(
            (
                REPO_ROOT
                / ".omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-rust-only-exact-match-20260427/05-backup-trigger.json"
            ).read_text()
        ),
        "rust_only_backup_polls": json.loads(
            (
                REPO_ROOT
                / ".omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-rust-only-exact-match-20260427/06-backup-polls.json"
            ).read_text()
        ),
        "rust_only_restore_trigger": json.loads(
            (
                REPO_ROOT
                / ".omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-rust-only-exact-match-20260427/07-restore-trigger-for-backup.json"
            ).read_text()
        ),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_repo_published_phase_e_artifact_worker_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "published_release_live_ready": True,
        "published_same_artifact_rollback_ready": True,
        "published_worker_down_candidate_ready": True,
        "published_rust_only_exact_match_partial_ready": True,
        "published_rust_only_export_same_artifact_writer_ready": True,
        "published_rust_only_backup_same_artifact_writer_ready": True,
        "published_acceptance_gap_truth_ready": True,
        "phase_e_published_artifact_worker_truth_ready": True,
    }
    assert "published phase e artifact-worker truth is now explicit and executable" in (
        summary["conclusion"].lower()
    )
    assert summary["non_claims"] == [
        "not final Phase E-wide Python stop-writing proof acceptance",
        "not cleanup-coupled backup handoff acceptance",
        "not external storage sign-off",
        "not restore/upload/media ownership handoff",
        "not cleanup-handoff proof",
        "not Phase E completion",
    ]
    assert summary["checks"]["rust_only_partial"] == {
        "published_rust_only_exact_match_keeps_export_backup_green_but_restore_historical_502": True
    }
    assert summary["checks"]["rust_only_export_same_artifact_writer"] == {
        "published_rust_only_export_same_artifact_writer_attribution_ready": True
    }
    assert summary["checks"]["rust_only_backup_same_artifact_writer"] == {
        "published_rust_only_backup_same_artifact_writer_attribution_ready": True
    }
    assert summary["checks"]["published_acceptance_gap"] == {
        "published_acceptance_gap_keeps_rollback_export_distinct_from_rust_only_attribution": True,
        "published_acceptance_gap_keeps_rollback_backup_distinct_from_rust_only_attribution": True,
        "published_acceptance_gap_keeps_historical_restore_502_below_current_completion": True,
        "published_acceptance_gap_records_restore_bad_gateway_body": True,
        "published_acceptance_gap_backup_job_result_is_object": True,
        "published_acceptance_gap_keeps_same_backup_filename_below_same_artifact_claim": True,
    }
    assert summary["phase_e_complete"] is False
    assert summary["evidence_layers"]["published_rollback_discoverability"] == {
        "export_job_id": "9c21314f-9ada-4b8b-b0f9-fb867118ea04",
        "backup_job_id": "ffa2a505-060b-494a-8b37-a236a1b44f49",
        "backup_filename": "2026-04-27.tar.gz",
    }
    assert summary["evidence_layers"]["rust_only_writer_attribution"] == {
        "export_job_id": "dec6b422-735a-4eb3-9287-f7130923f9e9",
        "export_filename": "dec6b422-735a-4eb3-9287-f7130923f9e9.tar.gz",
        "export_download_bytes": 747,
        "backup_job_id": "c6c83981-d287-4f81-a9f9-2467fbe7297a",
        "backup_target_date": "2026-04-27",
        "backup_filename": "2026-04-27.tar.gz",
        "backup_size_bytes": 747,
    }
    assert summary["evidence_layers"]["evidence_shape"] == {
        "rust_only_export_job_result_is_object": True,
        "rust_only_backup_job_result_is_object": True,
    }
    assert summary["evidence_layers"]["acceptance_gaps"] == {
        "final_phase_e_wide_python_stop_writing_acceptance": "missing",
        "cleanup_coupled_backup_handoff_acceptance": "missing",
        "external_storage_sign_off": "missing",
        "restore_upload_media_ownership_handoff": "missing",
        "cleanup_handoff_proof": "missing",
        "phase_e_completion": "missing",
    }
    assert summary["evidence_layers"]["acceptance_notes"] == {
        "backup_filename_shared_date_not_artifact_identity": (
            "backup filenames are date-based; matching backup_filename values do not "
            "collapse distinct rollback and rust-only writer-attribution job IDs into "
            "one acceptance artifact"
        )
    }
    assert "same job id / filename / download byte count aligned" in summary["conclusion"]
    assert "same job id / target date / filename / size aligned" in summary["conclusion"]


def test_published_live_missing_remote_v0213_image_fails_audit():
    module = _load_module()
    runtime = json.loads(
        (
            REPO_ROOT
            / ".omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-20260427b/00-runtime-snapshot.json"
        ).read_text()
    )
    modified = json.loads(json.dumps(runtime))
    modified["local_image_check"]["services"]["blackbox-rust-api"]["image"] = (
        "chouann/blackbox-rust-api:latest"
    )

    summary = _summary(module, published_runtime=modified)

    assert summary["stop_line"]["published_release_live_ready"] is False
    assert summary["stop_line"]["phase_e_published_artifact_worker_truth_ready"] is False


def test_published_rollback_missing_restored_download_green_fails_audit():
    module = _load_module()
    rollback = json.loads(
        (
            REPO_ROOT
            / ".omx/artifacts/phase-e-published-rollback-discoverability-v0213-20260427/summary.json"
        ).read_text()
    )
    modified = json.loads(json.dumps(rollback))
    modified["restored_download_status"] = 404

    summary = _summary(module, published_rollback=modified)

    assert summary["stop_line"]["published_same_artifact_rollback_ready"] is False
    assert summary["stop_line"]["phase_e_published_artifact_worker_truth_ready"] is False


def test_python_worker_down_candidate_without_exited_python_worker_fails_audit():
    module = _load_module()
    status = (
        REPO_ROOT
        / ".omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-no-python-worker-gating-20260427/10-worker-status.txt"
    ).read_text()
    modified = status.replace(
        "blackbox-phase-e-published-drill-blackbox-worker-1                         chouann/blackbox-worker:latest                         Exited (0) 4 minutes ago",
        "blackbox-phase-e-published-drill-blackbox-worker-1                         chouann/blackbox-worker:latest                         Up 4 minutes (healthy)",
    )

    summary = _summary(module, no_python_worker_status=modified)

    assert summary["stop_line"]["published_worker_down_candidate_ready"] is False
    assert summary["stop_line"]["phase_e_published_artifact_worker_truth_ready"] is False


def test_rust_only_partial_without_python_bound_restore_fails_audit():
    module = _load_module()
    restore_trigger = json.loads(
        (
            REPO_ROOT
            / ".omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-rust-only-exact-match-20260427/07-restore-trigger-for-backup.json"
        ).read_text()
    )
    modified = json.loads(json.dumps(restore_trigger))
    modified["status"] = 200

    summary = _summary(module, rust_only_restore_trigger=modified)

    assert summary["stop_line"]["published_rust_only_exact_match_partial_ready"] is False
    assert summary["stop_line"]["phase_e_published_artifact_worker_truth_ready"] is False


def test_acceptance_gap_without_restore_bad_gateway_body_fails_audit():
    module = _load_module()
    restore_trigger = json.loads(
        (
            REPO_ROOT
            / ".omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-rust-only-exact-match-20260427/07-restore-trigger-for-backup.json"
        ).read_text()
    )
    modified = json.loads(json.dumps(restore_trigger))
    modified["body"] = "restore unavailable"

    summary = _summary(module, rust_only_restore_trigger=modified)

    assert summary["stop_line"]["published_acceptance_gap_truth_ready"] is False
    assert summary["stop_line"]["phase_e_published_artifact_worker_truth_ready"] is False


def test_rust_only_export_writer_without_absent_python_api_fails_audit():
    module = _load_module()
    runtime = json.loads(
        (
            REPO_ROOT
            / ".omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-rust-only-exact-match-20260427/00-runtime-snapshot.json"
        ).read_text()
    )
    modified = json.loads(json.dumps(runtime))
    modified["snapshot"]["blackbox-api"] = {
        "service": "blackbox-api",
        "image": "chouann/blackbox-api:latest",
        "state": "running",
        "health": "healthy",
    }

    summary = _summary(module, rust_only_runtime=modified)

    assert summary["stop_line"]["published_rust_only_export_same_artifact_writer_ready"] is False
    assert summary["stop_line"]["phase_e_published_artifact_worker_truth_ready"] is False


def test_rust_only_export_writer_without_same_download_filename_fails_audit():
    module = _load_module()
    export_download = json.loads(
        (
            REPO_ROOT
            / ".omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-rust-only-exact-match-20260427/04-export-download.json"
        ).read_text()
    )
    modified = json.loads(json.dumps(export_download))
    modified["headers"]["content-disposition"] = 'attachment; filename="other.tar.gz"'

    summary = _summary(module, rust_only_export_download=modified)

    assert summary["stop_line"]["published_rust_only_export_same_artifact_writer_ready"] is False
    assert summary["stop_line"]["phase_e_published_artifact_worker_truth_ready"] is False


def test_rust_only_export_writer_rejects_bool_size_bytes_fails_audit():
    module = _load_module()
    export_polls = json.loads(
        (
            REPO_ROOT
            / ".omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-rust-only-exact-match-20260427/03-export-polls.json"
        ).read_text()
    )
    export_download = json.loads(
        (
            REPO_ROOT
            / ".omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-rust-only-exact-match-20260427/04-export-download.json"
        ).read_text()
    )
    modified_polls = json.loads(json.dumps(export_polls))
    modified_download = json.loads(json.dumps(export_download))
    modified_polls[-1]["job_status"]["body"]["result"]["size_bytes"] = True
    modified_polls[-1]["exports"]["body"]["exports"][0]["size_bytes"] = True
    modified_download["body_bytes"] = True

    summary = _summary(
        module,
        rust_only_export_polls=modified_polls,
        rust_only_export_download=modified_download,
    )

    assert summary["stop_line"]["published_rust_only_export_same_artifact_writer_ready"] is False
    assert summary["stop_line"]["phase_e_published_artifact_worker_truth_ready"] is False


def test_rust_only_export_writer_rejects_non_string_job_id():
    module = _load_module()
    export_trigger = json.loads(
        (
            REPO_ROOT
            / ".omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-rust-only-exact-match-20260427/02-export-trigger.json"
        ).read_text()
    )
    export_polls = json.loads(
        (
            REPO_ROOT
            / ".omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-rust-only-exact-match-20260427/03-export-polls.json"
        ).read_text()
    )
    export_download = json.loads(
        (
            REPO_ROOT
            / ".omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-rust-only-exact-match-20260427/04-export-download.json"
        ).read_text()
    )
    modified_trigger = json.loads(json.dumps(export_trigger))
    modified_polls = json.loads(json.dumps(export_polls))
    modified_download = json.loads(json.dumps(export_download))
    modified_trigger["body"]["job_id"] = 1
    modified_polls[-1]["job_status"]["body"]["id"] = 1
    modified_polls[-1]["job_status"]["body"]["result"]["filename"] = "1.tar.gz"
    modified_polls[-1]["exports"]["body"]["exports"][0]["job_id"] = 1
    modified_polls[-1]["exports"]["body"]["exports"][0]["filename"] = "1.tar.gz"
    modified_download["headers"]["content-disposition"] = 'attachment; filename="1.tar.gz"'

    summary = _summary(
        module,
        rust_only_export_trigger=modified_trigger,
        rust_only_export_polls=modified_polls,
        rust_only_export_download=modified_download,
    )

    assert summary["checks"]["rust_only_export_same_artifact_writer"][
        "published_rust_only_export_same_artifact_writer_attribution_ready"
    ] is False
    assert summary["stop_line"]["published_rust_only_export_same_artifact_writer_ready"] is False
    assert summary["stop_line"]["phase_e_published_artifact_worker_truth_ready"] is False


def test_rust_only_export_writer_rejects_non_list_export_history_shape():
    module = _load_module()
    export_polls = json.loads(
        (
            REPO_ROOT
            / ".omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-rust-only-exact-match-20260427/03-export-polls.json"
        ).read_text()
    )
    modified = json.loads(json.dumps(export_polls))
    modified[-1]["exports"]["body"]["exports"] = {"job_id": "not-a-list"}

    summary = _summary(module, rust_only_export_polls=modified)

    assert summary["checks"]["rust_only_export_same_artifact_writer"][
        "published_rust_only_export_same_artifact_writer_attribution_ready"
    ] is False
    assert summary["stop_line"]["published_rust_only_export_same_artifact_writer_ready"] is False
    assert summary["stop_line"]["phase_e_published_artifact_worker_truth_ready"] is False


def test_rust_only_export_writer_rejects_non_object_job_result_shape():
    module = _load_module()
    export_polls = json.loads(
        (
            REPO_ROOT
            / ".omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-rust-only-exact-match-20260427/03-export-polls.json"
        ).read_text()
    )
    modified = json.loads(json.dumps(export_polls))
    modified[-1]["job_status"]["body"]["result"] = ["not-an-object"]

    summary = _summary(module, rust_only_export_polls=modified)

    assert summary["evidence_layers"]["evidence_shape"][
        "rust_only_export_job_result_is_object"
    ] is False
    assert summary["checks"]["rust_only_export_same_artifact_writer"][
        "published_rust_only_export_same_artifact_writer_attribution_ready"
    ] is False
    assert summary["stop_line"]["published_rust_only_export_same_artifact_writer_ready"] is False
    assert summary["stop_line"]["phase_e_published_artifact_worker_truth_ready"] is False


def test_rust_only_backup_writer_without_same_backup_size_fails_audit():
    module = _load_module()
    backup_polls = json.loads(
        (
            REPO_ROOT
            / ".omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-rust-only-exact-match-20260427/06-backup-polls.json"
        ).read_text()
    )
    modified = json.loads(json.dumps(backup_polls))
    modified[-1]["backups"]["body"]["backups"][0]["size_bytes"] = 1

    summary = _summary(module, rust_only_backup_polls=modified)

    assert summary["stop_line"]["published_rust_only_backup_same_artifact_writer_ready"] is False
    assert summary["stop_line"]["phase_e_published_artifact_worker_truth_ready"] is False


def test_rust_only_backup_writer_rejects_bool_size_bytes_fails_audit():
    module = _load_module()
    backup_polls = json.loads(
        (
            REPO_ROOT
            / ".omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-rust-only-exact-match-20260427/06-backup-polls.json"
        ).read_text()
    )
    modified = json.loads(json.dumps(backup_polls))
    modified[-1]["job_status"]["body"]["result"]["size_bytes"] = True
    modified[-1]["backups"]["body"]["backups"][0]["size_bytes"] = True

    summary = _summary(module, rust_only_backup_polls=modified)

    assert summary["stop_line"]["published_rust_only_backup_same_artifact_writer_ready"] is False
    assert summary["stop_line"]["phase_e_published_artifact_worker_truth_ready"] is False


def test_rust_only_backup_writer_rejects_non_list_backup_history_shape():
    module = _load_module()
    backup_polls = json.loads(
        (
            REPO_ROOT
            / ".omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-rust-only-exact-match-20260427/06-backup-polls.json"
        ).read_text()
    )
    modified = json.loads(json.dumps(backup_polls))
    modified[-1]["backups"]["body"]["backups"] = {"filename": "not-a-list"}

    summary = _summary(module, rust_only_backup_polls=modified)

    assert summary["checks"]["rust_only_backup_same_artifact_writer"][
        "published_rust_only_backup_same_artifact_writer_attribution_ready"
    ] is False
    assert summary["stop_line"]["published_rust_only_backup_same_artifact_writer_ready"] is False
    assert summary["stop_line"]["phase_e_published_artifact_worker_truth_ready"] is False


def test_rust_only_backup_writer_rejects_non_object_job_result_shape():
    module = _load_module()
    backup_polls = json.loads(
        (
            REPO_ROOT
            / ".omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-rust-only-exact-match-20260427/06-backup-polls.json"
        ).read_text()
    )
    modified = json.loads(json.dumps(backup_polls))
    modified[-1]["job_status"]["body"]["result"] = ["not-an-object"]

    summary = _summary(module, rust_only_backup_polls=modified)

    assert summary["evidence_layers"]["evidence_shape"][
        "rust_only_backup_job_result_is_object"
    ] is False
    assert summary["checks"]["published_acceptance_gap"][
        "published_acceptance_gap_backup_job_result_is_object"
    ] is False
    assert summary["checks"]["rust_only_backup_same_artifact_writer"][
        "published_rust_only_backup_same_artifact_writer_attribution_ready"
    ] is False
    assert summary["stop_line"]["published_rust_only_backup_same_artifact_writer_ready"] is False
    assert summary["stop_line"]["phase_e_published_artifact_worker_truth_ready"] is False


def test_rust_only_backup_writer_rejects_non_string_job_id_and_target_date():
    module = _load_module()
    backup_trigger = json.loads(
        (
            REPO_ROOT
            / ".omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-rust-only-exact-match-20260427/05-backup-trigger.json"
        ).read_text()
    )
    backup_polls = json.loads(
        (
            REPO_ROOT
            / ".omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-rust-only-exact-match-20260427/06-backup-polls.json"
        ).read_text()
    )
    modified_trigger = json.loads(json.dumps(backup_trigger))
    modified_polls = json.loads(json.dumps(backup_polls))
    modified_trigger["body"]["job_id"] = 1
    modified_trigger["body"]["target_date"] = True
    modified_polls[-1]["job_status"]["body"]["id"] = 1
    modified_polls[-1]["job_status"]["body"]["result"]["target_date"] = True
    modified_polls[-1]["job_status"]["body"]["result"]["filename"] = "True.tar.gz"
    modified_polls[-1]["backups"]["body"]["backups"][0]["filename"] = "True.tar.gz"
    modified_polls[-1]["backups"]["body"]["backups"][0]["date"] = True

    summary = _summary(
        module,
        rust_only_backup_trigger=modified_trigger,
        rust_only_backup_polls=modified_polls,
    )

    assert summary["checks"]["rust_only_backup_same_artifact_writer"][
        "published_rust_only_backup_same_artifact_writer_attribution_ready"
    ] is False
    assert summary["stop_line"]["published_rust_only_backup_same_artifact_writer_ready"] is False
    assert summary["stop_line"]["phase_e_published_artifact_worker_truth_ready"] is False


def test_acceptance_gap_collapsing_rollback_export_into_rust_only_id_fails_audit():
    module = _load_module()
    rollback = json.loads(
        (
            REPO_ROOT
            / ".omx/artifacts/phase-e-published-rollback-discoverability-v0213-20260427/summary.json"
        ).read_text()
    )
    export_trigger = json.loads(
        (
            REPO_ROOT
            / ".omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-rust-only-exact-match-20260427/02-export-trigger.json"
        ).read_text()
    )
    modified = json.loads(json.dumps(rollback))
    modified["export_job_id"] = export_trigger["body"]["job_id"]

    summary = _summary(module, published_rollback=modified)

    assert summary["stop_line"]["published_acceptance_gap_truth_ready"] is False
    assert summary["stop_line"]["phase_e_published_artifact_worker_truth_ready"] is False


def test_acceptance_gap_collapsing_rollback_backup_into_rust_only_id_fails_audit():
    module = _load_module()
    rollback = json.loads(
        (
            REPO_ROOT
            / ".omx/artifacts/phase-e-published-rollback-discoverability-v0213-20260427/summary.json"
        ).read_text()
    )
    backup_trigger = json.loads(
        (
            REPO_ROOT
            / ".omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-rust-only-exact-match-20260427/05-backup-trigger.json"
        ).read_text()
    )
    modified = json.loads(json.dumps(rollback))
    modified["backup_job_id"] = backup_trigger["body"]["job_id"]

    summary = _summary(module, published_rollback=modified)

    assert summary["stop_line"]["published_acceptance_gap_truth_ready"] is False
    assert summary["stop_line"]["phase_e_published_artifact_worker_truth_ready"] is False


def test_acceptance_gap_rejects_non_string_distinct_job_ids():
    module = _load_module()
    rollback = json.loads(
        (
            REPO_ROOT
            / ".omx/artifacts/phase-e-published-rollback-discoverability-v0213-20260427/summary.json"
        ).read_text()
    )
    export_trigger = json.loads(
        (
            REPO_ROOT
            / ".omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-rust-only-exact-match-20260427/02-export-trigger.json"
        ).read_text()
    )
    backup_trigger = json.loads(
        (
            REPO_ROOT
            / ".omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-rust-only-exact-match-20260427/05-backup-trigger.json"
        ).read_text()
    )
    modified_rollback = json.loads(json.dumps(rollback))
    modified_export_trigger = json.loads(json.dumps(export_trigger))
    modified_backup_trigger = json.loads(json.dumps(backup_trigger))
    modified_rollback["export_job_id"] = 1
    modified_export_trigger["body"]["job_id"] = 2
    modified_rollback["backup_job_id"] = 3
    modified_backup_trigger["body"]["job_id"] = 4

    summary = _summary(
        module,
        published_rollback=modified_rollback,
        rust_only_export_trigger=modified_export_trigger,
        rust_only_backup_trigger=modified_backup_trigger,
    )

    assert summary["checks"]["published_acceptance_gap"][
        "published_acceptance_gap_keeps_rollback_export_distinct_from_rust_only_attribution"
    ] is False
    assert summary["checks"]["published_acceptance_gap"][
        "published_acceptance_gap_keeps_rollback_backup_distinct_from_rust_only_attribution"
    ] is False
    assert summary["checks"]["published_acceptance_gap"][
        "published_acceptance_gap_keeps_same_backup_filename_below_same_artifact_claim"
    ] is False
    assert summary["stop_line"]["published_acceptance_gap_truth_ready"] is False
    assert summary["stop_line"]["phase_e_published_artifact_worker_truth_ready"] is False


def test_acceptance_gap_without_same_backup_filename_note_fails_audit():
    module = _load_module()
    backup_polls = json.loads(
        (
            REPO_ROOT
            / ".omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-rust-only-exact-match-20260427/06-backup-polls.json"
        ).read_text()
    )
    modified = json.loads(json.dumps(backup_polls))
    modified[-1]["job_status"]["body"]["result"]["filename"] = "2026-04-28.tar.gz"

    summary = _summary(module, rust_only_backup_polls=modified)

    assert summary["stop_line"]["published_acceptance_gap_truth_ready"] is False
    assert summary["stop_line"]["phase_e_published_artifact_worker_truth_ready"] is False


def test_docs_record_published_acceptance_gap_as_missing_not_completion():
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()
    board = (
        REPO_ROOT
        / "docs/backend-rust/phase-e-storage-artifact-handoff-execution-board-20260411.md"
    ).read_text()

    for content in (readme, verification, board):
        assert ".omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260429-acceptance-gap/summary.json" in content
        assert "9c21314f-9ada-4b8b-b0f9-fb867118ea04" in content
        assert "ffa2a505-060b-494a-8b37-a236a1b44f49" in content
        assert "dec6b422-735a-4eb3-9287-f7130923f9e9" in content
        assert "c6c83981-d287-4f81-a9f9-2467fbe7297a" in content
    assert "records the remaining acceptance gaps as missing" in readme
    assert "same backup filename/date is not treated as same acceptance artifact" in readme
    assert "Phase E completion remain missing" in verification
    assert "same backup filename/date is not enough to collapse those job ids" in verification
    assert "防止把当前证据误合并成 final stop-writing acceptance" in board
