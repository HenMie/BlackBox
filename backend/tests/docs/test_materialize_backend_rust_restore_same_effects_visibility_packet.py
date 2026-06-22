from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT
    / "scripts"
    / "materialize_backend_rust_restore_same_effects_visibility_packet.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_restore_same_effects_visibility_packet", SCRIPT_PATH
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _execution_summary(**stop_overrides):
    stop_line = {
        "official_restore_worker_image_proof_ready": True,
        "rust_restore_execution_effects_packet_ready": True,
    }
    stop_line.update(stop_overrides)
    return {
        "stop_line": stop_line,
        "execution_effects_packet": {
            "user_id": "11111111-1111-4111-8111-111111111111",
            "job_id": "22222222-2222-4222-8222-222222222222",
            "filename": "2026-06-01.tar.gz",
            "staged_upload_files": ["uploads/live-restore-upload.txt"],
            "replaced_existing_uploads": True,
            "queued_rebuild_jobs": [],
        },
    }


def test_visibility_packet_materializes_same_effects_gate(tmp_path):
    module = _load_module()
    uploads_dir = tmp_path / "uploads" / "user"
    uploads_dir.mkdir(parents=True)
    (uploads_dir / "live-restore-upload.txt").write_text("payload")

    packet = module.build_packet(
        execution_summary=_execution_summary(),
        uploads_dir=uploads_dir,
        python_rollback_route_target="python-api route-specific restore rollback",
        source_ref="restore-execution/summary.json",
    )

    assert packet["stop_line"] == {
        "official_restore_worker_image_proof_ready": True,
        "rust_restore_execution_effects_packet_ready": True,
        "same_effects_python_rollback_visibility_ready": True,
    }
    assert packet["visibility_packet"] == {
        "user_id": "11111111-1111-4111-8111-111111111111",
        "job_id": "22222222-2222-4222-8222-222222222222",
        "filename": "2026-06-01.tar.gz",
        "staged_upload_files": ["uploads/live-restore-upload.txt"],
        "replaced_existing_uploads": True,
        "queued_rebuild_jobs": [],
        "python_rollback_route_target": "python-api route-specific restore rollback",
        "python_visible_upload_paths": ["uploads/live-restore-upload.txt"],
        "fallback_reextraction_observed": False,
        "orphan_upload_paths_observed": False,
    }
    assert "It does not prove restore runtime handoff." in packet["non_claims"]
    assert "It does not prove broad public /api cutover." in packet["non_claims"]


def test_visibility_packet_rejects_missing_staged_file(tmp_path):
    module = _load_module()
    uploads_dir = tmp_path / "uploads" / "user"
    uploads_dir.mkdir(parents=True)

    packet = module.build_packet(
        execution_summary=_execution_summary(),
        uploads_dir=uploads_dir,
        python_rollback_route_target="python-api route-specific restore rollback",
        source_ref="restore-execution/summary.json",
    )

    assert packet["visibility_packet"]["python_visible_upload_paths"] == []
    assert packet["stop_line"]["same_effects_python_rollback_visibility_ready"] is False


def test_visibility_packet_rejects_execution_packet_not_ready(tmp_path):
    module = _load_module()
    uploads_dir = tmp_path / "uploads" / "user"
    uploads_dir.mkdir(parents=True)
    (uploads_dir / "live-restore-upload.txt").write_text("payload")

    packet = module.build_packet(
        execution_summary=_execution_summary(
            rust_restore_execution_effects_packet_ready=False
        ),
        uploads_dir=uploads_dir,
        python_rollback_route_target="python-api route-specific restore rollback",
        source_ref="restore-execution/summary.json",
    )

    assert packet["visibility_packet"]["python_visible_upload_paths"] == [
        "uploads/live-restore-upload.txt"
    ]
    assert packet["stop_line"]["rust_restore_execution_effects_packet_ready"] is False
    assert packet["stop_line"]["same_effects_python_rollback_visibility_ready"] is False


def test_visibility_packet_rejects_non_python_rollback_target(tmp_path):
    module = _load_module()
    uploads_dir = tmp_path / "uploads" / "user"
    uploads_dir.mkdir(parents=True)
    (uploads_dir / "live-restore-upload.txt").write_text("payload")

    packet = module.build_packet(
        execution_summary=_execution_summary(),
        uploads_dir=uploads_dir,
        python_rollback_route_target="rust-only rollback target",
        source_ref="restore-execution/summary.json",
    )

    assert packet["stop_line"]["same_effects_python_rollback_visibility_ready"] is False


def test_visibility_packet_missing_dependency_records_blocker(tmp_path):
    module = _load_module()
    uploads_dir = tmp_path / "missing-uploads"

    packet = module.build_missing_dependency_packet(
        execution_summary=_execution_summary(
            rust_restore_execution_effects_packet_ready=False
        ),
        uploads_dir=uploads_dir,
        python_rollback_route_target="python-api route-specific restore rollback",
        source_ref="restore-execution/summary.json",
        missing_inputs=[
            "execution_packet_json:rust_restore_execution_effects_packet_ready=false",
            f"uploads_dir:{uploads_dir}",
        ],
    )

    assert packet["source_status"]["ready"] is False
    assert packet["checks"] == {
        "execution_packet_ready": False,
        "uploads_dir_exists": False,
        "python_rollback_target_disclosed": True,
    }
    assert packet["stop_line"] == {
        "official_restore_worker_image_proof_ready": True,
        "rust_restore_execution_effects_packet_ready": False,
        "same_effects_python_rollback_visibility_ready": False,
    }
    assert packet["visibility_packet"]["python_visible_upload_paths"] == []
    assert any(
        "Missing ready execution packet or visible staged uploads keeps same_effects_python_rollback_visibility_ready=false"
        in claim
        for claim in packet["non_claims"]
    )
