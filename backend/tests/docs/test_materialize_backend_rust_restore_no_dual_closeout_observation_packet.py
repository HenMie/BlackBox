from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT
    / "scripts/materialize_backend_rust_restore_no_dual_closeout_observation_packet.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_restore_no_dual_closeout_observation_packet",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _execution_summary():
    return {
        "stop_line": {
            "official_restore_worker_image_proof_ready": True,
            "rust_restore_execution_effects_packet_ready": True,
        },
        "execution_effects_packet": {
            "user_id": "11111111-1111-4111-8111-111111111111",
            "job_id": "22222222-2222-4222-8222-222222222222",
            "filename": "backup.tar.gz",
            "status": "ok",
            "staged_upload_files": ["uploads/restored.txt"],
        },
    }


def _same_effects_summary():
    return {
        "stop_line": {"same_effects_python_rollback_visibility_ready": True},
        "visibility_packet": {
            "user_id": "11111111-1111-4111-8111-111111111111",
            "job_id": "22222222-2222-4222-8222-222222222222",
            "python_visible_upload_paths": ["uploads/restored.txt"],
        },
    }


def _runtime_probe_summary():
    return {
        "services": {
            "blackbox_worker": {
                "name": "blackbox-worker-1",
                "env": {"PYTHON_RESTORE_WORKER_ENABLED": "false"},
            },
            "blackbox_rust_restore_worker": {
                "name": "blackbox-rust-restore-worker-1",
                "env": {"BLACKBOX_RUST_ROLE": "restore-worker"},
            },
        },
        "queue_observations": {
            "taskiq": {"depth": 0},
            "rust-restore-artifact": {"depth": 0},
        },
        "stop_line": {
            "python_old_restore_consumer_shutdown_proof_ready": True,
            "queue_drain_no_dual_consumer_observation_ready": True,
            "restore_executor_live_handoff_ready": True,
        },
    }


def _rollback_event_summary():
    return {
        "rollback_event_id": "restore-exact-route-local-rollback-1",
        "stop_line": {
            "restore_exact_route_local_rollback_event_ready": True,
            "rollback_restore_route_python_ready": True,
            "broad_api_default_python_ready": True,
        },
    }


def _job_status():
    return {
        "id": "22222222-2222-4222-8222-222222222222",
        "status": "completed",
        "result": {
            "job_id": "22222222-2222-4222-8222-222222222222",
            "status": "ok",
            "user_id": "11111111-1111-4111-8111-111111111111",
            "staged_upload_files": ["uploads/restored.txt"],
        },
        "error_message": None,
    }


def _packet(module, **overrides):
    payload = {
        "execution_summary": _execution_summary(),
        "same_effects_summary": _same_effects_summary(),
        "runtime_probe_summary": _runtime_probe_summary(),
        "rollback_event_summary": _rollback_event_summary(),
        "job_status": _job_status(),
        "execution_ref": "execution/summary.json",
        "same_effects_ref": "same-effects/summary.json",
        "runtime_probe_ref": "runtime/summary.json",
        "rollback_event_ref": "rollback/summary.json",
        "job_status_ref": "job-status.json",
    }
    payload.update(overrides)
    return module.build_packet(**payload)


def test_build_packet_sets_no_dual_closeout_ready_for_matching_sources():
    module = _load_module()

    packet = _packet(module)

    assert packet["stop_line"] == {
        "queue_drain_no_dual_consumer_observation_ready": True,
        "restore_executor_live_handoff_ready": True,
        "same_effects_python_rollback_visibility_ready": True,
        "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": True,
    }
    assert packet["observation"]["async_job_closeout_writer"] == "rust"
    assert packet["observation"]["async_job_closeout_count"] == 1
    assert packet["observation"]["python_consumer_stopped"] is True
    assert "It does not prove restore executor live handoff." in packet["non_claims"]
    assert "It does not prove broad public /api cutover." in packet["non_claims"]
    assert "It does not prove Python retirement." in packet["non_claims"]


def test_build_packet_rejects_missing_rollback_event():
    module = _load_module()
    rollback = _rollback_event_summary()
    rollback["stop_line"]["restore_exact_route_local_rollback_event_ready"] = False

    packet = _packet(module, rollback_event_summary=rollback)

    assert packet["checks"]["rollback_event_ready"] is False
    assert packet["stop_line"]["no_dual_consumer_or_duplicate_closeout_after_rollback_ready"] is False


def test_build_packet_rejects_python_restore_consumer_enabled():
    module = _load_module()
    runtime = _runtime_probe_summary()
    runtime["services"]["blackbox_worker"]["env"]["PYTHON_RESTORE_WORKER_ENABLED"] = "true"

    packet = _packet(module, runtime_probe_summary=runtime)

    assert packet["checks"]["runtime_ready"] is False
    assert packet["observation"]["python_consumer_stopped"] is False
    assert packet["stop_line"]["no_dual_consumer_or_duplicate_closeout_after_rollback_ready"] is False


def test_build_packet_rejects_duplicate_or_non_rust_closeout_shape():
    module = _load_module()
    job_status = _job_status()
    job_status["status"] = "failed"

    packet = _packet(module, job_status=job_status)

    assert packet["checks"]["closeout_ready"] is False
    assert packet["observation"]["async_job_closeout_writer"] == ""
    assert packet["observation"]["async_job_closeout_count"] == 0


def test_missing_dependency_packet_records_blocker_but_preserves_runtime_probe():
    module = _load_module()
    execution = _execution_summary()
    execution["stop_line"]["rust_restore_execution_effects_packet_ready"] = False

    packet = module.build_missing_dependency_packet(
        execution_summary=execution,
        same_effects_summary=None,
        runtime_probe_summary=_runtime_probe_summary(),
        rollback_event_summary=_rollback_event_summary(),
        job_status=None,
        source_refs={
            "execution_packet": "restore-execution/summary.json",
            "same_effects_visibility_packet": "restore-same-effects/summary.json",
            "runtime_probe": "runtime/summary.json",
            "rollback_event": "rollback/summary.json",
            "job_status": "job-status.json",
        },
        missing_inputs=[
            "execution_packet_json:rust_restore_execution_effects_packet_ready=false",
            "same_effects_json:restore-same-effects/summary.json",
            "job_status_json:job-status.json",
        ],
    )

    assert packet["source_status"]["ready"] is False
    assert packet["checks"] == {
        "execution_packet_ready": False,
        "same_effects_visibility_ready": False,
        "runtime_ready": True,
        "rollback_event_ready": True,
        "job_status_ready": False,
        "blocked_by_missing_or_unready_inputs": True,
    }
    assert packet["stop_line"] == {
        "queue_drain_no_dual_consumer_observation_ready": True,
        "restore_executor_live_handoff_ready": True,
        "same_effects_python_rollback_visibility_ready": False,
        "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": False,
    }
    assert packet["observation"]["async_job_closeout_count"] == 0
    assert any(
        "Missing ready execution/same-effects/job-status evidence keeps no_dual_consumer_or_duplicate_closeout_after_rollback_ready=false"
        in claim
        for claim in packet["non_claims"]
    )
