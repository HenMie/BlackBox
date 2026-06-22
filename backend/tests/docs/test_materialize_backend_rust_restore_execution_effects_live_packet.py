from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT
    / "scripts"
    / "materialize_backend_rust_restore_execution_effects_live_packet.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_restore_execution_effects_live_packet", SCRIPT_PATH
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _job_status(**overrides):
    payload = {
        "id": "22222222-2222-4222-8222-222222222222",
        "status": "completed",
        "result": {
            "user_id": "11111111-1111-4111-8111-111111111111",
            "job_id": "22222222-2222-4222-8222-222222222222",
            "filename": "2026-06-01.tar.gz",
            "status": "ok",
            "message": "Restore completed successfully",
            "staged_upload_files": ["uploads/live-restore-upload.txt"],
            "replaced_existing_uploads": True,
        },
        "error_message": None,
    }
    payload.update(overrides)
    return payload


def test_live_packet_materializes_execution_effects_only_gate():
    module = _load_module()

    packet = module.build_packet(
        job_status=_job_status(),
        worker_image="local/blackbox-rust-restore-worker:live-current-20260602",
        worker_status="Up 2 minutes (healthy)",
        queue_observation={
            "restore_queue_depth": 0,
            "restore_dead_letter_depth": 0,
        },
        queue_injection_method="manual_restore_execute_envelope",
        source_ref="scratch/job-status.json",
    )

    assert packet["stop_line"] == {
        "official_restore_worker_image_proof_ready": True,
        "rust_restore_execution_effects_packet_ready": True,
    }
    assert packet["execution_effects_packet"] == {
        "user_id": "11111111-1111-4111-8111-111111111111",
        "job_id": "22222222-2222-4222-8222-222222222222",
        "filename": "2026-06-01.tar.gz",
        "status": "ok",
        "staged_upload_files": ["uploads/live-restore-upload.txt"],
        "replaced_existing_uploads": True,
        "queued_rebuild_jobs": [],
        "warnings": [],
        "error": None,
        "closeout_result": {
            "status": "ok",
            "staged_upload_files": ["uploads/live-restore-upload.txt"],
            "queued_rebuild_jobs": [],
        },
        "closeout_error_message": None,
    }
    assert "It does not prove restore runtime handoff." in packet["non_claims"]
    assert "It does not prove broad public /api cutover." in packet["non_claims"]
    assert "It does not prove public restore trigger enqueue routing." in packet["non_claims"]
    assert packet["queue_injection_method"] == "manual_restore_execute_envelope"


def test_live_packet_rejects_empty_staged_uploads():
    module = _load_module()
    job_status = _job_status()
    job_status["result"]["staged_upload_files"] = []

    packet = module.build_packet(
        job_status=job_status,
        worker_image="local/blackbox-rust-restore-worker:live-current-20260602",
        worker_status="Up 2 minutes (healthy)",
        queue_observation={
            "restore_queue_depth": 0,
            "restore_dead_letter_depth": 0,
        },
        queue_injection_method="manual_restore_execute_envelope",
        source_ref="scratch/job-status.json",
    )

    assert packet["stop_line"]["official_restore_worker_image_proof_ready"] is True
    assert packet["stop_line"]["rust_restore_execution_effects_packet_ready"] is False


def test_live_packet_preserves_failed_restore_source_as_blocked_current():
    module = _load_module()
    job_status = {
        "id": "36deabf2-6102-4de0-abbb-7de35fe92e63",
        "user_id": "a054472d-5f9d-42d3-89b7-05290531e6fc",
        "job_type": "restore",
        "status": "failed",
        "payload": {"filename": "2026-06-02.tar.gz"},
        "result": None,
        "error_message": "Backup not found",
    }

    packet = module.build_packet(
        job_status=job_status,
        worker_image="local/blackbox-rust-restore-worker:live-current-20260602",
        worker_status="Up 2 minutes (healthy)",
        queue_observation={
            "restore_queue_depth": 0,
            "restore_dead_letter_depth": 0,
        },
        queue_injection_method="manual_restore_execute_envelope",
        source_ref=".omx/artifacts/restore-execution-effects-live-source-20260602/job-status.json",
    )

    assert packet["stop_line"] == {
        "official_restore_worker_image_proof_ready": True,
        "rust_restore_execution_effects_packet_ready": False,
    }
    assert packet["execution_effects_packet"] == {
        "user_id": "",
        "job_id": "36deabf2-6102-4de0-abbb-7de35fe92e63",
        "filename": "",
        "status": "",
        "staged_upload_files": [],
        "replaced_existing_uploads": False,
        "queued_rebuild_jobs": [],
        "warnings": [],
        "error": None,
        "closeout_result": {
            "status": "",
            "staged_upload_files": [],
            "queued_rebuild_jobs": [],
        },
        "closeout_error_message": "Backup not found",
    }
    assert "Backup not found" in packet["execution_effects_packet"]["closeout_error_message"]
    assert "It does not prove restore runtime handoff." in packet["non_claims"]


def test_live_packet_rejects_unhealthy_worker_image_evidence():
    module = _load_module()

    packet = module.build_packet(
        job_status=_job_status(),
        worker_image="local/blackbox-rust-restore-worker:live-current-20260602",
        worker_status="Exited",
        queue_observation={
            "restore_queue_depth": 0,
            "restore_dead_letter_depth": 0,
        },
        queue_injection_method="manual_restore_execute_envelope",
        source_ref="scratch/job-status.json",
    )

    assert packet["stop_line"] == {
        "official_restore_worker_image_proof_ready": False,
        "rust_restore_execution_effects_packet_ready": False,
    }


def test_live_packet_keeps_public_restore_trigger_boundary_visible():
    module = _load_module()

    packet = module.build_packet(
        job_status=_job_status(),
        worker_image="local/blackbox-rust-restore-worker:live-current-20260602",
        worker_status="Up 2 minutes (healthy)",
        queue_observation={
            "restore_queue_depth": 0,
            "restore_dead_letter_depth": 0,
        },
        queue_injection_method="manual_restore_execute_envelope",
        source_ref="scratch/job-status.json",
    )

    assert "public restore trigger enqueue" in " ".join(packet["non_claims"])
    assert "broad public /api cutover" in " ".join(packet["non_claims"])


def test_live_packet_missing_source_writes_blocker_without_readiness_claim():
    module = _load_module()

    packet = module.build_missing_source_packet(
        missing_inputs=["job_status_json:.omx/artifacts/missing-job-status.json"],
        worker_image="local/blackbox-rust-restore-worker:live-current-20260602",
        worker_status="Up 2 minutes (healthy)",
        queue_observation={
            "restore_queue_depth": 0,
            "restore_dead_letter_depth": 0,
        },
        queue_injection_method="manual_restore_execute_envelope",
        source_ref=".omx/artifacts/missing-job-status.json",
    )

    assert packet["source_status"]["ready"] is False
    assert packet["source_status"]["missing_inputs"] == [
        "job_status_json:.omx/artifacts/missing-job-status.json"
    ]
    assert packet["checks"] == {
        "job_status_source_ready": False,
        "worker_image_observed": True,
        "worker_healthy": True,
        "queue_empty": True,
        "queue_injection_method_disclosed": True,
    }
    assert packet["stop_line"] == {
        "official_restore_worker_image_proof_ready": True,
        "rust_restore_execution_effects_packet_ready": False,
    }
    assert packet["execution_effects_packet"]["staged_upload_files"] == []
    assert any(
        "Missing live job-status evidence keeps rust_restore_execution_effects_packet_ready=false"
        in claim
        for claim in packet["non_claims"]
    )
