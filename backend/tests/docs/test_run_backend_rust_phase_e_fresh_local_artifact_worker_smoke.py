from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "run_backend_rust_phase_e_fresh_local_artifact_worker_smoke.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "run_backend_rust_phase_e_fresh_local_artifact_worker_smoke",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _write_json(path: Path, payload: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
    return path


def _write_entrypoint_fixture(tmp_path: Path) -> dict:
    env_path = tmp_path / "out" / "blackbox-rust-drill.env"
    override_path = tmp_path / "out" / "blackbox-rust-drill.override.yml"
    env_path.parent.mkdir(parents=True, exist_ok=True)
    env_path.write_text(
        "\n".join(
            [
                "BLACKBOX_RUST_EXPORT_WORKER_IMAGE=local/blackbox-rust-export-worker:phase-e-local",
                "BLACKBOX_RUST_BACKUP_WORKER_IMAGE=local/blackbox-rust-backup-worker:phase-e-local",
                "BLACKBOX_RUST_API_IMAGE=local/blackbox-rust-api:phase-e-local",
                "BLACKBOX_GATEWAY_IMAGE=local/blackbox-gateway:phase-e-local",
            ]
        )
        + "\n"
    )
    override_path.write_text("services: {}\n")
    return {
        "env_output_path": env_path.as_posix(),
        "override_output_path": override_path.as_posix(),
        "tmp_root": "/tmp/blackbox-phase-e-local-drill",
        "effective_env_overrides": {
            "COMPOSE_PROJECT_NAME": "blackbox-phase-e-local-drill",
            "FRONTEND_PORT": "3311",
        },
        "services": {
            "all": [
                "blackbox-gateway",
                "blackbox-rust-api",
                "blackbox-rust-export-worker",
                "blackbox-rust-backup-worker",
            ],
        },
    }


def test_load_drill_context_reads_phase_e_local_entrypoint_summary(tmp_path):
    module = _load_module()
    summary = _write_entrypoint_fixture(tmp_path)
    context = module.load_drill_context(summary)

    assert context["project_name"] == "blackbox-phase-e-local-drill"
    assert context["frontend_port"] == 3311
    assert context["base_url"] == "http://127.0.0.1:3311"
    assert context["tmp_root"] == Path("/tmp/blackbox-phase-e-local-drill")
    assert "blackbox-rust-export-worker" in context["services"]
    assert context["local_images"] == {
        "rust_export_worker": "local/blackbox-rust-export-worker:phase-e-local",
        "rust_backup_worker": "local/blackbox-rust-backup-worker:phase-e-local",
        "rust_api": "local/blackbox-rust-api:phase-e-local",
        "gateway": "local/blackbox-gateway:phase-e-local",
    }


def test_build_summary_matches_current_nonclaim_contract():
    module = _load_module()

    summary = module.build_summary(
        project_name="blackbox-phase-e-local-drill",
        base_url="http://127.0.0.1:3311",
        probe_email="phase-e-fresh-1776942090-6927eb70@example.com",
        export_job_id="d75a58d9-cc0a-4c13-8eea-6e6a563528d5",
        export_trigger_status=200,
        export_completed=True,
        export_download_status=200,
        export_download_body_bytes=758,
        backup_job_id="1a6224f9-2263-42e4-af1f-0e169a18d936",
        backup_target_date="2026-04-23",
        backup_trigger_status=200,
        backup_completed=True,
        backup_filename="2026-04-23.tar.gz",
        restore_trigger_status=200,
        producer_attribution={
            "rust_export_worker_log_mentions_export_job": False,
            "rust_backup_worker_log_mentions_backup_or_role": False,
            "python_worker_log_mentions_fresh_export_or_backup_job": False,
            "export_archive_found_on_shared_storage": True,
            "backup_archive_found_on_shared_storage": True,
            "evidence_files": [
                "08-producer-log-attribution.txt",
                "09-storage-file-attribution.txt",
            ],
        },
    )

    assert summary["scope"] == (
        "fresh Phase E local artifact-worker smoke against running "
        "blackbox-phase-e-local-drill stack"
    )
    assert summary["project_name"] == "blackbox-phase-e-local-drill"
    assert summary["stop_line"] == {
        "fresh_local_export_worker_path_green": True,
        "fresh_local_backup_worker_path_green": True,
        "fresh_local_backup_restore_trigger_green": True,
        "published_image_manifests_present": False,
        "published_tag_rollback_ready": False,
        "phase_e_complete": False,
        "fresh_local_producer_attribution_recorded": True,
    }
    assert summary["non_claims"] == [
        "not Docker Hub publication proof",
        "not published baseline rollback pair",
        "not Python stop-writing proof",
        "not restore/upload/media ownership handoff",
        "not cleanup-handoff proof",
        "not external storage sign-off",
        "not Phase E completion",
        "producer logs are local attribution only, not global Python stop-writing proof",
    ]
    assert summary["producer_attribution"]["note"] == (
        "docker logs did not expose job-specific worker lines in this capture; "
        "storage files and API results remain the fresh local proof."
    )


def test_build_summary_can_record_published_pair_as_prerequisite_only():
    module = _load_module()

    summary = module.build_summary(
        project_name="blackbox-phase-e-published-drill",
        base_url="http://127.0.0.1:3312",
        probe_email="phase-e-fresh-published@example.com",
        export_job_id="984b992d-7156-4123-b1ec-f45d0ed1da98",
        export_trigger_status=200,
        export_completed=True,
        export_download_status=200,
        export_download_body_bytes=752,
        backup_job_id="088a635c-77b3-41ae-8a58-24f7401e5d68",
        backup_target_date="2026-04-27",
        backup_trigger_status=200,
        backup_completed=True,
        backup_filename="2026-04-27.tar.gz",
        restore_trigger_status=200,
        producer_attribution={
            "rust_export_worker_log_mentions_export_job": False,
            "rust_backup_worker_log_mentions_backup_or_role": False,
            "python_worker_log_mentions_fresh_export_or_backup_job": False,
            "export_archive_found_on_shared_storage": True,
            "backup_archive_found_on_shared_storage": True,
            "evidence_files": [
                "08-producer-log-attribution.txt",
                "09-storage-file-attribution.txt",
            ],
        },
        published_image_manifests_present=True,
        published_tag_rollback_ready=True,
        publication_evidence={
            "published_release_summary": ".omx/artifacts/ralph-artifact-worker-published-release-v0212-v0213-20260423/summary.json",
            "published_tag_restart_summary": ".omx/artifacts/ralph-artifact-worker-published-tag-restart-drill-v0212-v0213-amd64-prepulled-20260423/summary.json",
        },
    )

    assert summary["scope"] == (
        "fresh Phase E local artifact-worker smoke against running "
        "blackbox-phase-e-published-drill stack"
    )
    assert summary["stop_line"] == {
        "fresh_local_export_worker_path_green": True,
        "fresh_local_backup_worker_path_green": True,
        "fresh_local_backup_restore_trigger_green": True,
        "published_image_manifests_present": True,
        "published_tag_rollback_ready": True,
        "phase_e_complete": False,
        "fresh_local_producer_attribution_recorded": True,
    }
    assert summary["non_claims"] == [
        "published baseline/rollback evidence is prerequisite only, not completion-grade rollback proof",
        "not Python stop-writing proof",
        "not restore/upload/media ownership handoff",
        "not cleanup-handoff proof",
        "not external storage sign-off",
        "not Phase E completion",
        "producer logs are local attribution only, not global Python stop-writing proof",
    ]
    assert summary["publication_evidence"] == {
        "published_release_summary": ".omx/artifacts/ralph-artifact-worker-published-release-v0212-v0213-20260423/summary.json",
        "published_tag_restart_summary": ".omx/artifacts/ralph-artifact-worker-published-tag-restart-drill-v0212-v0213-amd64-prepulled-20260423/summary.json",
    }


def test_capture_storage_file_attribution_detects_export_and_backup_paths(tmp_path):
    module = _load_module()
    tmp_root = tmp_path / "blackbox-phase-e-local-drill"
    export_file = (
        tmp_root
        / "storage/exports/7481d943-1e2b-4d67-82ba-fd18f3b2d217/d75a58d9-cc0a-4c13-8eea-6e6a563528d5.tar.gz"
    )
    backup_file = (
        tmp_root
        / "storage/backups/7481d943-1e2b-4d67-82ba-fd18f3b2d217/2026-04-23.tar.gz"
    )
    export_file.parent.mkdir(parents=True, exist_ok=True)
    backup_file.parent.mkdir(parents=True, exist_ok=True)
    export_file.write_bytes(b"export-bytes")
    backup_file.write_bytes(b"backup-bytes")

    result = module.capture_storage_file_attribution(
        tmp_root=tmp_root,
        export_job_id="d75a58d9-cc0a-4c13-8eea-6e6a563528d5",
        backup_filename="2026-04-23.tar.gz",
        artifact_dir=tmp_path,
    )

    assert result == {
        "export_archive_found_on_shared_storage": True,
        "backup_archive_found_on_shared_storage": True,
    }
    output = (tmp_path / "09-storage-file-attribution.txt").read_text()
    assert str(export_file) in output
    assert str(backup_file) in output


def test_resolve_auth_context_rejects_non_boolean_public_registration_flag(
    tmp_path,
    monkeypatch,
):
    module = _load_module()

    calls: list[str] = []

    def fake_request_json(method, url, **kwargs):  # type: ignore[no-untyped-def]
        calls.append(f"{method} {url}")
        return {
            "status": 200,
            "body": {"allow_public_registration": "false"},
            "raw": '{"allow_public_registration":"false"}',
        }

    def fake_register(*args, **kwargs):  # type: ignore[no-untyped-def]
        raise AssertionError("non-boolean public registration flag must not register")

    monkeypatch.setattr(module, "request_json", fake_request_json)
    monkeypatch.setattr(module, "register", fake_register)

    with pytest.raises(
        RuntimeError,
        match="register-status allow_public_registration must be a boolean",
    ):
        module.resolve_auth_context(
            base_url="http://127.0.0.1:3311",
            env_values={},
            artifact_dir=tmp_path,
        )

    assert calls == ["GET http://127.0.0.1:3311/api/v1/auth/register-status"]
    assert not (tmp_path / "01-register-redacted.json").exists()


def test_capture_producer_log_attribution_ignores_python_restore_filename_only_hits(tmp_path):
    module = _load_module()
    original_run_command = module.run_command

    logs = {
        "blackbox-phase-e-local-drill-blackbox-rust-export-worker-1": "",
        "blackbox-phase-e-local-drill-blackbox-rust-backup-worker-1": "",
        "blackbox-phase-e-local-drill-blackbox-worker-1": (
            "restore started for filename 2026-04-27.tar.gz without backup job id\n"
        ),
    }

    def fake_run_command(cmd, *, env_file, log_path, check=False):  # type: ignore[override]
        container = cmd[-1]
        return SimpleNamespace(stdout=logs.get(container, ""), stderr="")

    try:
        module.run_command = fake_run_command
        result = module.capture_producer_log_attribution(
            compose_project_name="blackbox-phase-e-local-drill",
            env_file=".env.dev",
            log_path=tmp_path / "commands.log",
            export_job_id="export-job-id",
            backup_job_id="backup-job-id",
            backup_filename="2026-04-27.tar.gz",
            artifact_dir=tmp_path,
        )
    finally:
        module.run_command = original_run_command

    assert result == {
        "rust_export_worker_log_mentions_export_job": False,
        "rust_backup_worker_log_mentions_backup_or_role": False,
        "python_worker_log_mentions_fresh_export_or_backup_job": False,
        "evidence_files": [
            "08-producer-log-attribution.txt",
            "09-storage-file-attribution.txt",
        ],
    }
    output = (tmp_path / "08-producer-log-attribution.txt").read_text()
    assert "--- python worker grep for fresh export/backup job ids ---" in output
    assert (
        "--- python worker backup filename-only lines (excluded; restore may reuse filename) ---"
        in output
    )
    assert "2026-04-27.tar.gz" in output


def test_load_publication_evidence_accepts_closed_published_pair(tmp_path):
    module = _load_module()
    release_summary = _write_json(
        tmp_path / "published-release" / "summary.json",
        {
            "stop_line": {"published_image_manifests_present": True},
            "runtime_images": {
                "blackbox-rust-export-worker": {
                    "image": "chouann/blackbox-rust-export-worker:v0.2.13"
                },
                "blackbox-rust-backup-worker": {
                    "image": "chouann/blackbox-rust-backup-worker:v0.2.13"
                },
            },
            "release_tags": ["v0.2.12", "v0.2.13"],
        },
    )
    restart_summary = _write_json(
        tmp_path / "published-tag-restart" / "summary.json",
        {
            "stop_line": {"image_tag_rollback_proof": True},
            "services": [
                "blackbox-rust-export-worker",
                "blackbox-rust-backup-worker",
            ],
        },
    )

    evidence, manifests_present, rollback_ready = module.load_publication_evidence(
        published_release_summary_path=release_summary,
        published_tag_restart_summary_path=restart_summary,
    )

    assert manifests_present is True
    assert rollback_ready is True
    assert evidence["published_release_summary"] == release_summary.as_posix()
    assert evidence["published_release_tags"] == ["v0.2.12", "v0.2.13"]
    assert evidence["published_tag_restart_summary"] == restart_summary.as_posix()
    assert evidence["published_tag_restart_services"] == [
        "blackbox-rust-export-worker",
        "blackbox-rust-backup-worker",
    ]
