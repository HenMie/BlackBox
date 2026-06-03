from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT
    / "scripts"
    / "materialize_backend_rust_phase_d_backup_export_restore_current.py"
)
EXPORT_LIVE_DIR = REPO_ROOT / ".omx/artifacts/phase-e-local-artifact-worker-live-export-20260422"
EXPORT_ROLLBACK_DIR = (
    REPO_ROOT / ".omx/artifacts/phase-e-local-rollback-discoverability-export-20260422"
)
RESTORE_EXECUTION_EFFECTS = (
    REPO_ROOT / ".omx/artifacts/restore-execution-effects-live-packet-current/summary.json"
)
BACKUP_TRANSFER = (
    REPO_ROOT / ".omx/artifacts/phase-e-backup-stop-writing-current/summary.json"
)
BACKUP_ROUTER = REPO_ROOT / "backend/app/routers/backup.py"
BACKUP_SERVICE = REPO_ROOT / "backend/app/services/backup.py"
BACKUP_RESTORE = REPO_ROOT / "backend/app/services/backup_restore.py"
BACKUP_ROUTER_TESTS = REPO_ROOT / "backend/tests/api/test_backup_router.py"
BACKUP_RESTORE_TESTS = REPO_ROOT / "backend/tests/unit/services/test_backup_restore_service.py"
PHASE_D_PREP_DOC = (
    REPO_ROOT / "docs/backend-rust/phase-d-backup-export-restore-runtime-prep-20260411.md"
)
PHASE_E_BOARD_DOC = (
    REPO_ROOT
    / "docs/backend-rust/phase-e-storage-artifact-handoff-execution-board-20260411.md"
)
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_phase_d_backup_export_restore_current", SCRIPT_PATH
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _fixture_payload(module):
    return {
        "live_summary": module._read_json(EXPORT_LIVE_DIR / "summary.json"),
        "live_trigger": module._read_json(
            EXPORT_LIVE_DIR / "18-gateway-local-rust-export-trigger-after-schema-fix.json"
        ),
        "live_polls": module._read_json(
            EXPORT_LIVE_DIR / "19-gateway-local-rust-export-poll-after-schema-fix.json"
        ),
        "live_download": module._read_json(
            EXPORT_LIVE_DIR / "23-gateway-local-rust-export-download-result-after-schema-fix.json"
        ),
        "live_tar_members": module._read_json(
            EXPORT_LIVE_DIR / "24-gateway-local-rust-export-tar-members-after-schema-fix.json"
        ),
        "rollback_summary": module._read_json(EXPORT_ROLLBACK_DIR / "summary-live.json"),
        "rollback_job": module._read_json(EXPORT_ROLLBACK_DIR / "22-rollback-job.json"),
        "rollback_exports": module._read_json(EXPORT_ROLLBACK_DIR / "23-rollback-exports.json"),
        "rollback_download": module._read_json(
            EXPORT_ROLLBACK_DIR / "24-rollback-download-result.json"
        ),
        "restore_execution_effects_packet": module._read_json(RESTORE_EXECUTION_EFFECTS),
        "backup_creation_transfer_summary": module._read_json(BACKUP_TRANSFER),
        "backup_router": BACKUP_ROUTER.read_text(),
        "backup_service": BACKUP_SERVICE.read_text(),
        "backup_restore": BACKUP_RESTORE.read_text(),
        "backup_router_tests": BACKUP_ROUTER_TESTS.read_text(),
        "backup_restore_tests": BACKUP_RESTORE_TESTS.read_text(),
        "phase_d_prep_doc": PHASE_D_PREP_DOC.read_text(),
        "phase_e_board_doc": PHASE_E_BOARD_DOC.read_text(),
        "route_owner_manifest": ROUTE_OWNER_MANIFEST.read_text(),
        "source_refs": {
            "local_export_live_summary": ".omx/artifacts/phase-e-local-artifact-worker-live-export-20260422/summary.json",
            "local_export_rollback_summary": ".omx/artifacts/phase-e-local-rollback-discoverability-export-20260422/summary-live.json",
            "restore_execution_effects_live_packet": ".omx/artifacts/restore-execution-effects-live-packet-current/summary.json",
            "backup_creation_transfer_summary": ".omx/artifacts/phase-e-backup-stop-writing-current/summary.json",
            "backup_router": "backend/app/routers/backup.py",
            "backup_service": "backend/app/services/backup.py",
            "backup_restore": "backend/app/services/backup_restore.py",
            "backup_router_tests": "backend/tests/api/test_backup_router.py",
            "backup_restore_tests": "backend/tests/unit/services/test_backup_restore_service.py",
            "phase_d_prep_doc": "docs/backend-rust/phase-d-backup-export-restore-runtime-prep-20260411.md",
            "phase_e_board_doc": "docs/backend-rust/phase-e-storage-artifact-handoff-execution-board-20260411.md",
            "route_owner_manifest": "docs/backend-rust/route-owner-manifest-v0.md",
        },
    }


def _summary(module, **overrides):
    payload = _fixture_payload(module)
    payload.update(overrides)
    return module.build_summary(**payload)


def test_phase_d_current_materializes_export_restore_and_backup_transfer_evidence_only():
    module = _load_module()

    summary = _summary(module)

    assert summary["summary_kind"] == "phase_d_backup_export_restore_current"
    assert summary["phase_d_backup_export_restore_current_ready"] is True
    assert summary["export_runtime_evidence"]["ready"] is True
    assert summary["export_runtime_evidence"]["evidence_kind"] == (
        "local_repo_head_export_runtime_plus_rollback_supplement"
    )
    assert summary["export_runtime_evidence"]["live_job_id"] == (
        "3e1acfd9-f0cd-47c5-b182-9111d2434a17"
    )
    assert summary["export_runtime_evidence"]["rollback_supplement_job_id"] == (
        "0fe9dcf8-2076-4600-8927-7df91a52f5ee"
    )
    assert all(summary["export_runtime_evidence"]["checks"]["live"].values())
    assert all(
        summary["export_runtime_evidence"]["checks"]["rollback_supplement"].values()
    )
    assert summary["restore_runtime_evidence"]["ready"] is True
    assert summary["restore_runtime_evidence"]["evidence_kind"] == (
        "restore_execution_effects_live_packet_not_handoff"
    )
    assert summary["restore_runtime_evidence"]["job_id"] == (
        "f927c118-664c-4abc-9c68-66e05a0676ee"
    )
    assert summary["restore_runtime_evidence"]["filename"] == "2026-06-01.tar.gz"
    assert all(summary["restore_runtime_evidence"]["checks"].values())
    assert "restore runtime handoff" in summary["restore_runtime_evidence"]["reason"]
    assert summary["backup_creation_transfer_evidence"]["ready"] is True
    assert summary["backup_creation_transfer_evidence"]["evidence_kind"] == (
        "published_rust_only_backup_stop_writing_acceptance_not_storage_handoff"
    )
    assert summary["backup_creation_transfer_evidence"]["job_id"] == (
        "c6c83981-d287-4f81-a9f9-2467fbe7297a"
    )
    assert summary["backup_creation_transfer_evidence"]["target_date"] == "2026-04-27"
    assert summary["backup_creation_transfer_evidence"]["filename"] == "2026-04-27.tar.gz"
    assert all(summary["backup_creation_transfer_evidence"]["checks"].values())
    assert "storage/artifact owner flip" in summary["backup_creation_transfer_evidence"]["reason"]
    assert summary["import_closeout_boundary_evidence"]["ready"] is True
    assert summary["import_closeout_boundary_evidence"]["evidence_kind"] == (
        "source_backed_request_scoped_python_import_closeout_boundary_not_handoff"
    )
    assert all(summary["import_closeout_boundary_evidence"]["checks"].values())
    assert "Python-owned request-scoped closeout boundary" in summary[
        "import_closeout_boundary_evidence"
    ]["reason"]
    assert "backend/app/routers/backup.py" in summary[
        "import_closeout_boundary_evidence"
    ]["evidence_ref"]
    assert "docs/backend-rust/route-owner-manifest-v0.md" in summary[
        "import_closeout_boundary_evidence"
    ]["evidence_ref"]
    assert summary["stop_line"] == {
        "phase_d_backup_export_restore_runtime_prep_truth_ready": True,
        "storage_artifact_blocker_truth_ready": True,
        "phase5_completion_truth_ready": True,
        "backup_export_restore_runtime_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "public_data_cutover_ready": False,
        "python_retirement_ready": False,
    }
    assert "not backup/export/restore runtime ownership handoff" in summary["non_claims"]
    assert "not public `/api/v1/data` cutover" in summary["non_claims"]
    assert "not import closeout handoff" in summary["non_claims"]


def test_phase_d_current_rejects_live_export_download_without_matching_archive():
    module = _load_module()
    payload = _fixture_payload(module)
    live_download = copy.deepcopy(payload["live_download"])
    live_download["headers"]["content-disposition"] = 'attachment; filename="wrong.tar.gz"'

    summary = _summary(module, live_download=live_download)

    assert summary["export_runtime_evidence"]["ready"] is False
    assert summary["export_runtime_evidence"]["evidence_ref"] == ""
    assert summary["export_runtime_evidence"]["checks"]["live"][
        "local_export_download_serves_archive"
    ] is False
    assert summary["phase_d_backup_export_restore_current_ready"] is False


def test_phase_d_current_rejects_missing_rollback_visibility():
    module = _load_module()
    payload = _fixture_payload(module)
    rollback_exports = copy.deepcopy(payload["rollback_exports"])
    rollback_exports["body"]["exports"][0]["download_ready"] = False

    summary = _summary(module, rollback_exports=rollback_exports)

    assert summary["export_runtime_evidence"]["ready"] is False
    assert summary["export_runtime_evidence"]["checks"]["rollback_supplement"][
        "rollback_supplement_export_history_visible_after_python_gateway_target"
    ] is False
    assert summary["restore_runtime_evidence"]["ready"] is True
    assert summary["backup_creation_transfer_evidence"]["ready"] is True


def test_phase_d_current_rejects_live_summary_overclaim_or_missing_nonclaim():
    module = _load_module()
    payload = _fixture_payload(module)
    live_summary = copy.deepcopy(payload["live_summary"])
    live_summary["does_not_prove"] = [
        item for item in live_summary["does_not_prove"] if item != "Python stop-writing proof"
    ]

    summary = _summary(module, live_summary=live_summary)

    assert summary["export_runtime_evidence"]["ready"] is False
    assert summary["export_runtime_evidence"]["checks"]["live"][
        "local_export_live_keeps_nonclaims_explicit"
    ] is False


def test_phase_d_current_rejects_restore_packet_without_nonclaims():
    module = _load_module()
    payload = _fixture_payload(module)
    restore_packet = copy.deepcopy(payload["restore_execution_effects_packet"])
    restore_packet["non_claims"] = ["Restore runtime handoff is ready."]

    summary = _summary(module, restore_execution_effects_packet=restore_packet)

    assert summary["export_runtime_evidence"]["ready"] is True
    assert summary["restore_runtime_evidence"]["ready"] is False
    assert summary["restore_runtime_evidence"]["checks"][
        "restore_execution_packet_nonclaims_preserved"
    ] is False
    assert summary["backup_creation_transfer_evidence"]["ready"] is True
    assert summary["phase_d_backup_export_restore_current_ready"] is False


def test_phase_d_current_rejects_backup_transfer_summary_without_nonclaims():
    module = _load_module()
    payload = _fixture_payload(module)
    backup_summary = copy.deepcopy(payload["backup_creation_transfer_summary"])
    backup_summary["non_claims"] = ["Backup storage handoff is complete."]

    summary = _summary(module, backup_creation_transfer_summary=backup_summary)

    assert summary["export_runtime_evidence"]["ready"] is True
    assert summary["restore_runtime_evidence"]["ready"] is True
    assert summary["backup_creation_transfer_evidence"]["ready"] is False
    assert summary["backup_creation_transfer_evidence"]["checks"][
        "backup_transfer_nonclaims_preserved"
    ] is False
    assert summary["import_closeout_boundary_evidence"]["ready"] is True
    assert summary["phase_d_backup_export_restore_current_ready"] is False


def test_phase_d_current_rejects_import_boundary_route_handoff_overclaim():
    module = _load_module()
    payload = _fixture_payload(module)
    manifest = payload["route_owner_manifest"].replace(
        "| `/api/v1/data` restore/import writes except trigger (`POST /import`; "
        "restore worker/closeout) | Python | production | Python | Python | "
        "Python | Python | Python |",
        "| `/api/v1/data` restore/import writes except trigger (`POST /import`; "
        "restore worker/closeout) | hybrid (gateway exact-match → Rust) | "
        "production | Rust | Rust | Rust | Rust | Python |",
        1,
    )

    summary = _summary(module, route_owner_manifest=manifest)

    assert summary["export_runtime_evidence"]["ready"] is True
    assert summary["restore_runtime_evidence"]["ready"] is True
    assert summary["backup_creation_transfer_evidence"]["ready"] is True
    assert summary["import_closeout_boundary_evidence"]["ready"] is False
    assert summary["import_closeout_boundary_evidence"]["checks"][
        "route_owner_manifest_keeps_post_import_python_owned"
    ] is False
    assert summary["phase_d_backup_export_restore_current_ready"] is False
