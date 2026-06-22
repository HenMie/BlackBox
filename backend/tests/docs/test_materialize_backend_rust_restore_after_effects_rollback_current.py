from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT
    / "scripts"
    / "materialize_backend_rust_restore_after_effects_rollback_current.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_restore_after_effects_rollback_current", SCRIPT_PATH
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _execution_summary():
    return {
        "source_ref": ".omx/artifacts/restore-execution-effects-live-source/job-status.json",
        "stop_line": {
            "official_restore_worker_image_proof_ready": True,
            "rust_restore_execution_effects_packet_ready": True,
        },
        "execution_effects_packet": {
            "user_id": "user-1",
            "job_id": "job-1",
            "filename": "backup.tar.gz",
            "staged_upload_files": ["uploads/live-restore-upload.txt"],
            "replaced_existing_uploads": False,
            "queued_rebuild_jobs": [],
        },
        "non_claims": [
            "It does not prove rollback after Rust restore effects.",
            "It does not prove uploads extraction owner transfer.",
            "It does not prove restore runtime handoff.",
            "It does not prove storage/artifact ownership handoff.",
            "It does not prove broad public /api cutover.",
            "It does not prove Python retirement.",
        ],
    }


def _visibility_summary():
    return {
        "stop_line": {
            "official_restore_worker_image_proof_ready": True,
            "rust_restore_execution_effects_packet_ready": True,
            "same_effects_python_rollback_visibility_ready": True,
        },
        "visibility_packet": {
            "user_id": "user-1",
            "job_id": "job-1",
            "filename": "backup.tar.gz",
            "staged_upload_files": ["uploads/live-restore-upload.txt"],
            "python_visible_upload_paths": ["uploads/live-restore-upload.txt"],
            "fallback_reextraction_observed": False,
            "orphan_upload_paths_observed": False,
        },
        "non_claims": [
            "It does not prove rollback after Rust restore effects.",
            "It does not prove uploads extraction owner transfer.",
            "It does not prove restore runtime handoff.",
            "It does not prove storage/artifact ownership handoff.",
            "It does not prove broad public /api cutover.",
            "It does not prove Python retirement.",
        ],
    }


def _no_dual_summary():
    return {
        "stop_line": {
            "queue_drain_no_dual_consumer_observation_ready": True,
            "restore_executor_live_handoff_ready": True,
            "same_effects_python_rollback_visibility_ready": True,
            "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": True,
        },
        "observation": {
            "user_id": "user-1",
            "job_id": "job-1",
            "rollback_event_id": "restore-exact-route-local-rollback",
            "python_consumer_stopped": True,
            "rust_consumer_single_owner": True,
            "python_visible_upload_paths": ["uploads/live-restore-upload.txt"],
            "async_job_closeout_writer": "rust",
            "async_job_closeout_count": 1,
            "pre_rollback_async_job_status": "completed",
            "post_rollback_async_job_status": "completed",
        },
        "non_claims": [
            "It does not prove rollback after Rust restore effects.",
            "It does not prove uploads extraction owner transfer.",
            "It does not prove restore runtime handoff.",
            "It does not prove storage/artifact ownership handoff.",
            "It does not prove broad public /api cutover.",
            "It does not prove Python retirement.",
        ],
    }


def _summary(module, **overrides):
    payload = {
        "execution_effects_summary": _execution_summary(),
        "execution_effects_ref": ".omx/artifacts/restore-execution-effects-live-packet-current/summary.json",
        "same_effects_visibility_summary": _visibility_summary(),
        "same_effects_visibility_ref": ".omx/artifacts/restore-same-effects-python-rollback-visibility-current/summary.json",
        "no_dual_closeout_summary": _no_dual_summary(),
        "no_dual_closeout_ref": ".omx/artifacts/restore-no-dual-closeout-after-rollback-current/summary.json",
    }
    payload.update(overrides)
    return module.build_current_summary(**payload)


def test_materializes_rollback_after_effects_current_without_handoff_claims():
    module = _load_module()
    summary = _summary(module)

    assert summary["packet_kind"] == "restore_after_effects_rollback_current"
    assert summary["current_binding_ready"] is True
    assert summary["stop_line"]["rollback_after_rust_restore_effects_ready"] is True
    assert summary["stop_line"]["same_job_identity_ready"] is True
    assert summary["stop_line"]["same_upload_effects_ready"] is True
    assert summary["stop_line"]["uploads_extraction_owner_transfer_ready"] is False
    assert summary["stop_line"]["external_storage_signoff_for_restore_transfer_ready"] is False
    assert summary["stop_line"]["route_owner_manifest_restore_storage_flip_ready"] is False
    assert summary["stop_line"]["restore_runtime_handoff_ready"] is False
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is False
    assert "It proves only rollback after Rust restore effects" in " ".join(
        summary["non_claims"]
    )
    assert "Python retirement remain false" in summary["conclusion"]


def test_rejects_mismatched_job_identity():
    module = _load_module()
    visibility = _visibility_summary()
    visibility["visibility_packet"]["job_id"] = "other-job"

    summary = _summary(module, same_effects_visibility_summary=visibility)

    assert summary["current_binding_ready"] is False
    assert summary["stop_line"]["same_job_identity_ready"] is False
    assert summary["stop_line"]["rollback_after_rust_restore_effects_ready"] is False
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False


def test_rejects_fallback_reextraction_or_orphan_uploads():
    module = _load_module()
    visibility = _visibility_summary()
    visibility["visibility_packet"]["fallback_reextraction_observed"] = True
    visibility["visibility_packet"]["orphan_upload_paths_observed"] = True

    summary = _summary(module, same_effects_visibility_summary=visibility)

    assert summary["stop_line"]["rollback_visibility_clean_ready"] is False
    assert summary["stop_line"]["rollback_after_rust_restore_effects_ready"] is False


def test_rejects_duplicate_or_python_closeout():
    module = _load_module()
    no_dual = _no_dual_summary()
    no_dual["observation"]["async_job_closeout_writer"] = "python"
    no_dual["observation"]["async_job_closeout_count"] = 2

    summary = _summary(module, no_dual_closeout_summary=no_dual)

    assert summary["stop_line"]["async_job_closeout_stable_ready"] is False
    assert summary["stop_line"]["rollback_after_rust_restore_effects_ready"] is False
