from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "run_backend_rust_phase_e_export_cleanup_disabled_window_probe.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "run_backend_rust_phase_e_export_cleanup_disabled_window_probe",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_build_summary_records_fresh_export_cleanup_window_as_candidate_only(tmp_path):
    module = _load_module()

    summary = module.build_summary(
        fresh_smoke_summary={
            "project_name": "blackbox-rust-drill-cleanup-owner",
            "base_url": "http://127.0.0.1:3333",
            "probe_email": "cleanup-export@example.com",
            "export": {
                "job_id": "95e8f535-7c89-4f39-ba8f-97bf22af9970",
                "trigger_status": 200,
                "completed": True,
                "download_status": 200,
                "download_body_bytes": 746,
            },
        },
        fresh_smoke_summary_path=Path(
            "/repo/.omx/artifacts/phase-e-cleanup-owner-fresh-export-smoke-20260601/summary.json"
        ),
        python_container_name="blackbox-rust-drill-cleanup-owner-blackbox-worker-1",
        python_container={
            "name": "blackbox-rust-drill-cleanup-owner-blackbox-worker-1",
            "runtime_role": "worker",
            "rust_runtime_mode": "candidate_write",
            "rust_storage_cleanup_owner_enabled": "true",
            "storage_mounts": [
                {
                    "source": "/tmp/blackbox-rust-drill-cleanup-owner/storage",
                    "destination": "/app/backend/storage",
                    "type": "bind",
                }
            ],
        },
        storage_artifact={
            "found": True,
            "storage_root": "/tmp/blackbox-rust-drill-cleanup-owner/storage",
            "host_path": "/tmp/blackbox-rust-drill-cleanup-owner/storage/exports/user/95e8f535-7c89-4f39-ba8f-97bf22af9970.tar.gz",
            "relative_path": "exports/user/95e8f535-7c89-4f39-ba8f-97bf22af9970.tar.gz",
            "user_id": "cd76e18f-8706-4b38-a1c3-c89c808e0608",
            "filename": "95e8f535-7c89-4f39-ba8f-97bf22af9970.tar.gz",
            "size_bytes": 746,
            "size_matches_smoke": True,
        },
        cleanup_probe={
            "settings": {
                "RUST_RUNTIME_MODE": "candidate_write",
                "RUST_STORAGE_CLEANUP_OWNER_ENABLED": True,
                "PYTHON_STORAGE_CLEANUP_ENABLED": True,
            },
            "rust_storage_cleanup_owner_enabled": True,
            "accepted_before": True,
            "accepted_after": True,
            "accepted_size_before": 746,
            "accepted_size_after": 746,
            "deleted_count": 0,
        },
        exports_after={
            "status": 200,
            "body": {
                "exports": [
                    {
                        "job_id": "95e8f535-7c89-4f39-ba8f-97bf22af9970",
                        "status": "completed",
                        "filename": "95e8f535-7c89-4f39-ba8f-97bf22af9970.tar.gz",
                        "size_bytes": 746,
                        "download_ready": True,
                    }
                ]
            },
        },
        export_download_after={"status": 200, "body_bytes": 746},
        artifact_dir=tmp_path,
        log_path=tmp_path / "commands.log",
        published_export_stop_writing_summary={
            "accepted_scope": {
                "artifact_class": "exports",
                "accepted_boundary": (
                    "published rust-only exact-match export stop-writing acceptance"
                ),
                "job_id": "dec6b422-735a-4eb3-9287-f7130923f9e9",
                "filename": "dec6b422-735a-4eb3-9287-f7130923f9e9.tar.gz",
                "size_bytes": 747,
            },
            "stop_line": {
                "phase_e_export_stop_writing_acceptance_ready": True,
            },
        },
        published_export_stop_writing_summary_path=Path(
            "/repo/.omx/artifacts/phase-e-export-stop-writing-acceptance-audit/summary.json"
        ),
    )

    assert summary["stop_line"] == {
        "fresh_local_export_cleanup_disabled_window_candidate_ready": True,
        "published_export_stop_writing_acceptance_ready": False,
        "same_accepted_export_cleanup_disabled_window_ready": False,
        "export_artifact_cleanup_path_packet_ready": False,
        "cleanup_handoff_evaluator_packet_ready": False,
        "phase_e_complete": False,
        "python_retirement": False,
    }
    assert summary["checks"] == {
        "fresh_local_smoke_export_completed": True,
        "same_export_artifact_found_on_shared_storage": True,
        "process_level_cleanup_owner_switch_enabled": True,
        "accepted_export_existed_before_cleanup_window": True,
        "cleanup_owner_skip_deleted_zero_with_keep_zero": True,
        "accepted_export_remained_after_cleanup_window": True,
        "accepted_export_size_unchanged": True,
        "export_list_entry_preserved_after_cleanup_window": True,
        "export_download_preserved_after_cleanup_window": True,
    }
    assert "not the published accepted export artifact cleanup-disabled-window proof" in summary[
        "non_claims"
    ]
    assert summary["accepted_export_artifact"] == {
        "job_id": "95e8f535-7c89-4f39-ba8f-97bf22af9970",
        "user_id": "cd76e18f-8706-4b38-a1c3-c89c808e0608",
        "filename": "95e8f535-7c89-4f39-ba8f-97bf22af9970.tar.gz",
        "expected_size_bytes": 746,
        "source_evidence": "/repo/.omx/artifacts/phase-e-cleanup-owner-fresh-export-smoke-20260601/summary.json",
    }
    assert summary["evidence_boundary"] == {
        "fresh_candidate_role": "fresh_local_export_cleanup_disabled_window_candidate",
        "fresh_candidate_job_id": "95e8f535-7c89-4f39-ba8f-97bf22af9970",
        "fresh_candidate_filename": "95e8f535-7c89-4f39-ba8f-97bf22af9970.tar.gz",
        "fresh_candidate_size_bytes": 746,
        "published_acceptance_role": (
            "published rust-only exact-match export stop-writing acceptance"
        ),
        "published_acceptance_summary": (
            "/repo/.omx/artifacts/phase-e-export-stop-writing-acceptance-audit/summary.json"
        ),
        "published_acceptance_ready": True,
        "published_accepted_job_id": "dec6b422-735a-4eb3-9287-f7130923f9e9",
        "published_accepted_filename": (
            "dec6b422-735a-4eb3-9287-f7130923f9e9.tar.gz"
        ),
        "published_accepted_size_bytes": 747,
        "fresh_candidate_matches_published_acceptance": False,
        "fresh_candidate_is_distinct_from_published_acceptance": True,
        "packet_boundary": (
            "A fresh candidate can prove only the fresh cleanup-disabled path. It "
            "cannot populate the published accepted export artifact cleanup-path row "
            "unless it matches the published accepted job, filename, and size."
        ),
    }


def test_build_summary_refuses_to_promote_candidate_when_download_disappears(tmp_path):
    module = _load_module()

    summary = module.build_summary(
        fresh_smoke_summary={
            "export": {
                "job_id": "95e8f535-7c89-4f39-ba8f-97bf22af9970",
                "trigger_status": 200,
                "completed": True,
                "download_status": 200,
                "download_body_bytes": 746,
            }
        },
        fresh_smoke_summary_path=Path("/repo/fresh-summary.json"),
        python_container_name="blackbox-rust-drill-cleanup-owner-blackbox-worker-1",
        python_container={},
        storage_artifact={
            "found": True,
            "filename": "95e8f535-7c89-4f39-ba8f-97bf22af9970.tar.gz",
            "size_matches_smoke": True,
            "user_id": "cd76e18f-8706-4b38-a1c3-c89c808e0608",
        },
        cleanup_probe={
            "settings": {
                "RUST_RUNTIME_MODE": "candidate_write",
                "RUST_STORAGE_CLEANUP_OWNER_ENABLED": True,
            },
            "rust_storage_cleanup_owner_enabled": True,
            "accepted_before": True,
            "accepted_after": True,
            "accepted_size_before": 746,
            "accepted_size_after": 746,
            "deleted_count": 0,
        },
        exports_after={
            "status": 200,
            "body": {
                "exports": [
                    {
                        "job_id": "95e8f535-7c89-4f39-ba8f-97bf22af9970",
                        "status": "completed",
                        "filename": "95e8f535-7c89-4f39-ba8f-97bf22af9970.tar.gz",
                        "size_bytes": 746,
                        "download_ready": True,
                    }
                ]
            },
        },
        export_download_after={"status": 404, "body_bytes": 0},
        artifact_dir=tmp_path,
        log_path=tmp_path / "commands.log",
    )

    assert summary["checks"]["export_download_preserved_after_cleanup_window"] is False
    assert (
        summary["stop_line"]["fresh_local_export_cleanup_disabled_window_candidate_ready"]
        is False
    )
    assert summary["stop_line"]["export_artifact_cleanup_path_packet_ready"] is False


def test_build_summary_promotes_matching_published_cleanup_path_only(tmp_path):
    module = _load_module()

    summary = module.build_summary(
        fresh_smoke_summary={
            "export": {
                "job_id": "dec6b422-735a-4eb3-9287-f7130923f9e9",
                "trigger_status": 200,
                "completed": True,
                "download_status": 200,
                "download_body_bytes": 747,
            }
        },
        fresh_smoke_summary_path=Path("/repo/fresh-summary.json"),
        python_container_name="blackbox-rust-drill-cleanup-owner-blackbox-worker-1",
        python_container={},
        storage_artifact={
            "found": True,
            "filename": "dec6b422-735a-4eb3-9287-f7130923f9e9.tar.gz",
            "size_matches_smoke": True,
            "user_id": "cd76e18f-8706-4b38-a1c3-c89c808e0608",
        },
        cleanup_probe={
            "settings": {
                "RUST_RUNTIME_MODE": "candidate_write",
                "RUST_STORAGE_CLEANUP_OWNER_ENABLED": True,
            },
            "rust_storage_cleanup_owner_enabled": True,
            "accepted_before": True,
            "accepted_after": True,
            "accepted_size_before": 747,
            "accepted_size_after": 747,
            "deleted_count": 0,
        },
        exports_after={
            "status": 200,
            "body": {
                "exports": [
                    {
                        "job_id": "dec6b422-735a-4eb3-9287-f7130923f9e9",
                        "status": "completed",
                        "filename": "dec6b422-735a-4eb3-9287-f7130923f9e9.tar.gz",
                        "size_bytes": 747,
                        "download_ready": True,
                    }
                ]
            },
        },
        export_download_after={"status": 200, "body_bytes": 747},
        artifact_dir=tmp_path,
        log_path=tmp_path / "commands.log",
        published_export_stop_writing_summary={
            "accepted_scope": {
                "artifact_class": "exports",
                "accepted_boundary": (
                    "published rust-only exact-match export stop-writing acceptance"
                ),
                "job_id": "dec6b422-735a-4eb3-9287-f7130923f9e9",
                "filename": "dec6b422-735a-4eb3-9287-f7130923f9e9.tar.gz",
                "size_bytes": 747,
            },
            "stop_line": {
                "phase_e_export_stop_writing_acceptance_ready": True,
            },
        },
    )

    assert summary["evidence_boundary"][
        "fresh_candidate_matches_published_acceptance"
    ] is True
    assert summary["evidence_boundary"][
        "fresh_candidate_is_distinct_from_published_acceptance"
    ] is False
    assert summary["stop_line"] == {
        "fresh_local_export_cleanup_disabled_window_candidate_ready": True,
        "published_export_stop_writing_acceptance_ready": True,
        "same_accepted_export_cleanup_disabled_window_ready": True,
        "export_artifact_cleanup_path_packet_ready": True,
        "cleanup_handoff_evaluator_packet_ready": False,
        "phase_e_complete": False,
        "python_retirement": False,
    }
    assert "not cleanup-handoff evaluator packet readiness" in summary["non_claims"]
    assert "not global cleanup-handoff readiness" in summary["non_claims"]
    assert "not Python retirement" in summary["non_claims"]
    assert "same published accepted export artifact cleanup-disabled-window proof" in summary[
        "evidence_boundary"
    ]["packet_boundary"]
