from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "audit_backend_rust_phase_e_fresh_local_artifact_worker_smoke.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_phase_e_fresh_local_artifact_worker_smoke",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _json_clone(payload):
    return json.loads(json.dumps(payload))


def _drill_entrypoint_fixture():
    return {
        "tmp_root": "/tmp/blackbox-phase-e-local-drill",
        "start_command": [
            "blackbox-rust-export-worker",
            "blackbox-rust-backup-worker",
            "blackbox-gateway",
        ],
        "effective_env_overrides": {
            "COMPOSE_PROJECT_NAME": "blackbox-phase-e-local-drill",
            "FRONTEND_PORT": "3311",
        },
        "rust_artifact_worker_storage_scaffold": {
            "enabled": True,
            "storage_mount_path": "/app/backend/storage",
            "meaning": (
                "isolated Rust export/backup artifact drills share one tmp storage "
                "root; does not claim a live shipped-worker artifact proof, Python "
                "stop-writing proof, Phase 5 decommission, or Python retirement"
            ),
            "resolved_compose_storage_visibility": {
                "docker_compose_config_supported": True,
                "rust_artifact_worker_storage_mount_services": [
                    "blackbox-rust-export-worker",
                    "blackbox-rust-backup-worker",
                ],
            },
        },
    }


def _fresh_smoke_fixture():
    return {
        "scope": (
            "fresh Phase E local artifact-worker smoke against running "
            "blackbox-phase-e-local-drill stack"
        ),
        "base_url": "http://127.0.0.1:3311",
        "export": {
            "trigger_status": 200,
            "completed": True,
            "download_status": 200,
        },
        "backup": {
            "trigger_status": 200,
            "completed": True,
            "restore_trigger_status": 200,
        },
        "stop_line": {
            "fresh_local_export_worker_path_green": True,
            "fresh_local_backup_worker_path_green": True,
            "fresh_local_backup_restore_trigger_green": True,
            "published_image_manifests_present": False,
            "published_tag_rollback_ready": False,
            "phase_e_complete": False,
            "fresh_local_producer_attribution_recorded": True,
        },
        "non_claims": [
            "not Docker Hub publication proof",
            "not published baseline rollback pair",
            "not Python stop-writing proof",
            "not restore/upload/media ownership handoff",
            "not cleanup-handoff proof",
            "not external storage sign-off",
            "not Phase E completion",
            "producer logs are local attribution only, not global Python stop-writing proof",
        ],
        "producer_attribution": {
            "rust_export_worker_log_mentions_export_job": False,
            "rust_backup_worker_log_mentions_backup_or_role": False,
            "python_worker_log_mentions_fresh_export_or_backup_job": False,
            "export_archive_found_on_shared_storage": True,
            "backup_archive_found_on_shared_storage": True,
            "evidence_files": [
                "08-producer-log-attribution.txt",
                "09-storage-file-attribution.txt",
            ],
            "note": (
                "docker logs did not expose job-specific worker lines in this "
                "capture; storage files and API results remain the fresh local proof."
            ),
        },
    }


def _summary(module, **overrides):
    payload = {
        "drill_entrypoint": _drill_entrypoint_fixture(),
        "fresh_smoke": _fresh_smoke_fixture(),
        "nginx_conf": (REPO_ROOT / "nginx.conf").read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_repo_phase_e_fresh_local_artifact_worker_smoke_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "drill_entrypoint_ready": True,
        "gateway_split_ready": True,
        "fresh_smoke_ready": True,
        "phase_e_fresh_local_artifact_worker_smoke_ready": True,
    }
    assert "fresh phase e local artifact-worker smoke truth is now explicit and executable" in (
        summary["conclusion"].lower()
    )


def test_drill_entrypoint_without_artifact_worker_scaffold_fails_audit():
    module = _load_module()
    modified = _json_clone(_drill_entrypoint_fixture())
    modified["rust_artifact_worker_storage_scaffold"]["enabled"] = False

    summary = _summary(module, drill_entrypoint=modified)

    assert summary["stop_line"]["drill_entrypoint_ready"] is False
    assert summary["stop_line"]["phase_e_fresh_local_artifact_worker_smoke_ready"] is False


def test_gateway_without_rust_export_write_route_fails_audit():
    module = _load_module()
    nginx_conf = (REPO_ROOT / "nginx.conf").read_text()

    summary = _summary(
        module,
        nginx_conf=nginx_conf.replace(
            "location = /api/v1/data/export {\n            proxy_pass http://${RUST_API_UPSTREAM};",
            "location = /api/v1/data/export {\n            proxy_pass http://${DEFAULT_API_UPSTREAM};",
            1,
        ),
    )

    assert summary["stop_line"]["gateway_split_ready"] is False
    assert summary["stop_line"]["phase_e_fresh_local_artifact_worker_smoke_ready"] is False


def test_fresh_smoke_missing_python_stop_writing_nonclaim_fails_audit():
    module = _load_module()
    modified = _json_clone(_fresh_smoke_fixture())
    modified["non_claims"] = [
        item
        for item in modified["non_claims"]
        if item != "not Python stop-writing proof"
    ]

    summary = _summary(module, fresh_smoke=modified)

    assert summary["stop_line"]["fresh_smoke_ready"] is False
    assert summary["stop_line"]["phase_e_fresh_local_artifact_worker_smoke_ready"] is False


def test_fresh_smoke_claiming_phase_e_complete_fails_audit():
    module = _load_module()
    modified = _json_clone(_fresh_smoke_fixture())
    modified["stop_line"]["phase_e_complete"] = True

    summary = _summary(module, fresh_smoke=modified)

    assert summary["stop_line"]["fresh_smoke_ready"] is False
    assert summary["stop_line"]["phase_e_fresh_local_artifact_worker_smoke_ready"] is False
