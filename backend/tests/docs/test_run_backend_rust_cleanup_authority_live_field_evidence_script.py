from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "run_backend_rust_cleanup_authority_live_field_evidence.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "run_backend_rust_cleanup_authority_live_field_evidence",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_inspect_container_extracts_tmp_compose_provenance_and_storage_mount():
    module = _load_module()

    inspect_payload = [
        {
            "Name": "/blackbox-rust-drill-blackbox-worker-1",
            "Config": {
                "Image": "chouann/blackbox:latest",
                "Env": [
                    "BLACKBOX_RUNTIME_ROLE=worker",
                    "BLACKBOX_ENV_FILE=/tmp/blackbox-rust-drill.env",
                ],
                "Labels": {
                    "com.docker.compose.project": "blackbox-rust-drill",
                    "com.docker.compose.project.config_files": "/Users/chouann/Documents/code/BlackBox/docker-compose.yml,/tmp/blackbox-rust-drill.override.yml",
                    "com.docker.compose.project.environment_file": "/tmp/blackbox-rust-drill.env",
                },
            },
            "State": {"Status": "running"},
            "Mounts": [
                {
                    "Source": "/tmp/blackbox-rust-drill/storage",
                    "Destination": "/app/backend/storage",
                    "Type": "bind",
                }
            ],
        }
    ]

    original_run_command = module.run_command
    try:

        def fake_run_command(cmd, *, log_path, input_text=None, check=True):  # type: ignore[override]
            return module.subprocess.CompletedProcess(
                cmd,
                0,
                stdout=json.dumps(inspect_payload),
                stderr="",
            )

        module.run_command = fake_run_command
        container = module.inspect_container(
            "blackbox-rust-drill-blackbox-worker-1",
            log_path=Path("/tmp/fake.log"),
        )
    finally:
        module.run_command = original_run_command

    assert container == {
        "name": "blackbox-rust-drill-blackbox-worker-1",
        "image": "chouann/blackbox:latest",
        "state": "running",
        "runtime_role": "worker",
        "storage_cleanup_owner_enabled": False,
        "compose_project": "blackbox-rust-drill",
        "compose_config_files": "/Users/chouann/Documents/code/BlackBox/docker-compose.yml,/tmp/blackbox-rust-drill.override.yml",
        "compose_environment_file": "/tmp/blackbox-rust-drill.env",
        "storage_mounts": [
            {
                "source": "/tmp/blackbox-rust-drill/storage",
                "destination": "/app/backend/storage",
                "type": "bind",
            }
        ],
    }


def test_inspect_container_marks_cleanup_owner_switch_when_present():
    module = _load_module()

    inspect_payload = [
        {
            "Name": "/blackbox-rust-drill-blackbox-worker-1",
            "Config": {
                "Image": "chouann/blackbox:latest",
                "Env": [
                    "BLACKBOX_RUNTIME_ROLE=worker",
                    "RUST_STORAGE_CLEANUP_OWNER_ENABLED=true",
                ],
                "Labels": {
                    "com.docker.compose.project": "blackbox-rust-drill",
                    "com.docker.compose.project.config_files": "/Users/chouann/Documents/code/BlackBox/docker-compose.yml,/tmp/blackbox-rust-drill.override.yml",
                    "com.docker.compose.project.environment_file": "/tmp/blackbox-rust-drill.env",
                },
            },
            "State": {"Status": "running"},
            "Mounts": [],
        }
    ]

    original_run_command = module.run_command
    try:

        def fake_run_command(cmd, *, log_path, input_text=None, check=True):  # type: ignore[override]
            return module.subprocess.CompletedProcess(
                cmd,
                0,
                stdout=json.dumps(inspect_payload),
                stderr="",
            )

        module.run_command = fake_run_command
        container = module.inspect_container(
            "blackbox-rust-drill-blackbox-worker-1",
            log_path=Path("/tmp/fake.log"),
        )
    finally:
        module.run_command = original_run_command

    assert container["storage_cleanup_owner_enabled"] is True


def test_build_probe_script_uses_if_enabled_cleanup_helpers():
    module = _load_module()

    probe = module.build_probe_script(
        probe_user_id="00000000-0000-0000-0000-00000000cea7",
        backup_count=10,
        export_count=12,
        keep_backups=7,
        keep_exports=10,
    )

    assert "cleanup_old_backups_if_enabled" in probe
    assert "cleanup_old_exports_if_enabled" in probe


def test_build_summary_records_same_stack_boundary_as_non_health_proof():
    module = _load_module()

    summary = module.build_summary(
        container={"name": "blackbox-rust-drill-blackbox-worker-1"},
        probe={"deleted_counts": {"backups": 3, "exports": 2}},
        same_stack_boundary={
            "compose_project": "blackbox-rust-drill",
            "postgres": {
                "container_name": "blackbox-rust-drill-postgres-1",
                "state": "restarting",
                "health_status": "starting",
                "bind_mount": {
                    "source": "/tmp/blackbox-rust-drill/postgres",
                    "pg_version_present": False,
                    "sample_entries": ["base", "global", "pg_wal"],
                },
                "failure_signal": 'initdb: error: directory "/var/lib/postgresql/data" exists but is not empty',
            },
            "blackbox_api": {
                "container_name": "blackbox-rust-drill-blackbox-api-1",
                "state": "restarting",
                "health_status": "starting",
                "failure_signal": "socket.gaierror: [Errno -2] Name or service not known",
            },
        },
        runtime_storage_visibility={
            "compose_project": "blackbox-rust-drill",
            "services": {
                "blackbox-worker": {
                    "container_name": "blackbox-rust-drill-blackbox-worker-1",
                    "runtime_role": "worker",
                    "state": "running",
                    "health_status": "healthy",
                    "storage_mount_present": True,
                    "storage_mounts": [
                        {
                            "source": "/tmp/blackbox-rust-drill/storage",
                            "destination": "/app/backend/storage",
                            "type": "bind",
                        }
                    ],
                },
                "blackbox-rust-memory-writeback-worker": {
                    "container_name": "blackbox-rust-drill-blackbox-rust-memory-writeback-worker-1",
                    "runtime_role": "rust-memory-writeback-worker",
                    "state": "running",
                    "health_status": "healthy",
                    "storage_mount_present": False,
                    "storage_mounts": [],
                },
            },
            "python_storage_mounted_containers": [
                "blackbox-rust-drill-blackbox-worker-1",
            ],
            "rust_storage_mounted_containers": [],
            "rust_without_storage_mount_containers": [
                "blackbox-rust-drill-blackbox-rust-memory-writeback-worker-1",
            ],
        },
        artifact_dir=Path("/tmp/cleanup-live"),
        log_path=Path("/tmp/cleanup-live/commands.log"),
    )

    assert summary["same_stack_boundary"]["postgres"]["bind_mount"]["pg_version_present"] is False
    assert summary["same_stack_boundary"]["postgres"]["health_status"] == "starting"
    assert summary["same_stack_boundary"]["blackbox_api"]["state"] == "restarting"
    assert summary["same_stack_boundary"]["blackbox_api"]["health_status"] == "starting"
    assert summary["runtime_storage_visibility"]["python_storage_mounted_containers"] == [
        "blackbox-rust-drill-blackbox-worker-1"
    ]
    assert summary["runtime_storage_visibility"]["rust_storage_mounted_containers"] == []
    assert summary["runtime_storage_visibility"]["rust_without_storage_mount_containers"] == [
        "blackbox-rust-drill-blackbox-rust-memory-writeback-worker-1"
    ]
    assert summary["rollback_support_assessment"] == {
        "truthful_same_stack_cleanup_rollback_supported": False,
        "reason": (
            "Current same-stack live evidence still shows cleanup authority on the "
            "Python side only: Python services keep the `/app/backend/storage` bind "
            "mount, Rust services in this compose stack still lack that mount, and "
            "this runner proves present-state cleanup execution rather than a "
            "cleanup-handoff or rollback-capable control plane."
        ),
        "supporting_facts": {
            "python_storage_mounted_containers": [
                "blackbox-rust-drill-blackbox-worker-1",
            ],
            "rust_storage_mounted_containers": [],
            "rust_without_storage_mount_containers": [
                "blackbox-rust-drill-blackbox-rust-memory-writeback-worker-1",
            ],
        },
        "ready_now_next_steps": [
            "Use this runner only to refresh present-state Python cleanup authority evidence for the current blackbox-rust-drill stack.",
            "Do not present the current blackbox-rust-drill stack as cleanup rollback-capable until a Rust cleanup runtime in the same stack has a verified `/app/backend/storage` path plus an explicit cleanup-owner switch.",
            "When those prerequisites exist, record a dedicated cleanup-handoff rollback drill artifact instead of reusing this present-state cleanup probe as rollback proof.",
        ],
    }
    assert summary["stop_line"]["python_owned_cleanup_live"] is True
    assert summary["stop_line"]["same_stack_broad_health_proof"] is False


def test_build_summary_reflects_rust_cleanup_owner_switch_as_not_python_owned():
    module = _load_module()

    summary = module.build_summary(
        container={"name": "blackbox-rust-drill-blackbox-worker-1"},
        probe={
            "storage_cleanup_owner_enabled": True,
            "deleted_counts": {"backups": 0, "exports": 0},
        },
        same_stack_boundary={
            "compose_project": "blackbox-rust-drill",
            "postgres": None,
            "blackbox_api": None,
        },
        runtime_storage_visibility={
            "compose_project": "blackbox-rust-drill",
            "services": {},
            "python_storage_mounted_containers": [],
            "rust_storage_mounted_containers": [
                "blackbox-rust-drill-blackbox-rust-api-1",
            ],
            "rust_without_storage_mount_containers": [],
        },
        artifact_dir=Path("/tmp/cleanup-live"),
        log_path=Path("/tmp/cleanup-live/commands.log"),
    )

    assert (
        "Rust cleanup-owner switch enabled"
        in summary["rollback_support_assessment"]["reason"]
    )
    assert summary["stop_line"]["python_owned_cleanup_live"] is False


def test_build_summary_reflects_enabled_switch_but_python_cleanup_still_executed():
    module = _load_module()

    summary = module.build_summary(
        container={"name": "blackbox-rust-drill-blackbox-worker-1"},
        probe={
            "storage_cleanup_owner_enabled": True,
            "deleted_counts": {"backups": 3, "exports": 2},
        },
        same_stack_boundary={
            "compose_project": "blackbox-rust-drill-cleanup-owner",
            "postgres": None,
            "blackbox_api": None,
        },
        runtime_storage_visibility={
            "compose_project": "blackbox-rust-drill-cleanup-owner",
            "services": {},
            "python_storage_mounted_containers": [
                "blackbox-rust-drill-cleanup-owner-blackbox-api-1",
            ],
            "rust_storage_mounted_containers": [
                "blackbox-rust-drill-cleanup-owner-blackbox-rust-api-1",
            ],
            "rust_without_storage_mount_containers": [],
        },
        artifact_dir=Path("/tmp/cleanup-live"),
        log_path=Path("/tmp/cleanup-live/commands.log"),
    )

    assert "worker runtime here still executed Python cleanup helpers" in summary[
        "rollback_support_assessment"
    ]["reason"]
    assert summary["stop_line"]["python_owned_cleanup_live"] is True


def test_build_summary_reflects_shared_storage_mount_with_python_cleanup_only():
    module = _load_module()

    summary = module.build_summary(
        container={"name": "blackbox-rust-drill-blackbox-worker-1"},
        probe={
            "storage_cleanup_owner_enabled": False,
            "deleted_counts": {"backups": 3, "exports": 2},
        },
        same_stack_boundary={
            "compose_project": "blackbox-rust-drill",
            "postgres": None,
            "blackbox_api": None,
        },
        runtime_storage_visibility={
            "compose_project": "blackbox-rust-drill",
            "services": {},
            "python_storage_mounted_containers": [
                "blackbox-rust-drill-blackbox-worker-1",
                "blackbox-rust-drill-blackbox-api-1",
            ],
            "rust_storage_mounted_containers": [
                "blackbox-rust-drill-blackbox-rust-api-1",
                "blackbox-rust-drill-blackbox-rust-backup-worker-1",
            ],
            "rust_without_storage_mount_containers": [],
        },
        artifact_dir=Path("/tmp/cleanup-live"),
        log_path=Path("/tmp/cleanup-live/commands.log"),
    )

    assert "share the `/app/backend/storage` bind mount" in summary[
        "rollback_support_assessment"
    ]["reason"]
    assert "switch is still disabled" in summary["rollback_support_assessment"][
        "reason"
    ]
    assert summary["stop_line"]["python_owned_cleanup_live"] is True


def test_capture_runtime_storage_visibility_distinguishes_python_and_rust_mounts():
    module = _load_module()

    original_detect = module.detect_compose_service_container
    original_inspect = module.inspect_compose_service_container
    try:
        mapping = {
            "blackbox-api": "blackbox-rust-drill-blackbox-api-1",
            "blackbox-worker": "blackbox-rust-drill-blackbox-worker-1",
            "blackbox-scheduler": "blackbox-rust-drill-blackbox-scheduler-1",
            "blackbox-rust-api": "blackbox-rust-drill-blackbox-rust-api-1",
            "blackbox-rust-memory-writeback-worker": "blackbox-rust-drill-blackbox-rust-memory-writeback-worker-1",
            "blackbox-rust-memory-rebuild-worker": "blackbox-rust-drill-blackbox-rust-memory-rebuild-worker-1",
            "blackbox-rust-export-worker": "blackbox-rust-drill-blackbox-rust-export-worker-1",
            "blackbox-rust-backup-worker": "blackbox-rust-drill-blackbox-rust-backup-worker-1",
        }
        inspections = {
            "blackbox-rust-drill-blackbox-api-1": {
                "state": "running",
                "health_status": "healthy",
                "runtime_role": "api",
                "mounts": [
                    {
                        "Source": "/tmp/blackbox-rust-drill/storage",
                        "Destination": "/app/backend/storage",
                        "Type": "bind",
                    }
                ],
            },
            "blackbox-rust-drill-blackbox-worker-1": {
                "state": "running",
                "health_status": "healthy",
                "runtime_role": "worker",
                "mounts": [
                    {
                        "Source": "/tmp/blackbox-rust-drill/storage",
                        "Destination": "/app/backend/storage",
                        "Type": "bind",
                    }
                ],
            },
            "blackbox-rust-drill-blackbox-scheduler-1": {
                "state": "running",
                "health_status": "healthy",
                "runtime_role": "scheduler",
                "mounts": [
                    {
                        "Source": "/tmp/blackbox-rust-drill/storage",
                        "Destination": "/app/backend/storage",
                        "Type": "bind",
                    }
                ],
            },
            "blackbox-rust-drill-blackbox-rust-api-1": {
                "state": "running",
                "health_status": "healthy",
                "runtime_role": "rust-api",
                "mounts": [],
            },
            "blackbox-rust-drill-blackbox-rust-memory-writeback-worker-1": {
                "state": "running",
                "health_status": "healthy",
                "runtime_role": "rust-memory-writeback-worker",
                "mounts": [],
            },
            "blackbox-rust-drill-blackbox-rust-memory-rebuild-worker-1": {
                "state": "running",
                "health_status": "healthy",
                "runtime_role": "rust-memory-rebuild-worker",
                "mounts": [],
            },
            "blackbox-rust-drill-blackbox-rust-export-worker-1": {
                "state": "running",
                "health_status": "healthy",
                "runtime_role": "rust-export-worker",
                "mounts": [
                    {
                        "Source": "/tmp/blackbox-rust-drill/storage",
                        "Destination": "/app/backend/storage",
                        "Type": "bind",
                    }
                ],
            },
            "blackbox-rust-drill-blackbox-rust-backup-worker-1": {
                "state": "running",
                "health_status": "healthy",
                "runtime_role": "rust-backup-worker",
                "mounts": [
                    {
                        "Source": "/tmp/blackbox-rust-drill/storage",
                        "Destination": "/app/backend/storage",
                        "Type": "bind",
                    }
                ],
            },
        }

        def fake_detect(compose_project, service_name, *, log_path):  # type: ignore[override]
            assert compose_project == "blackbox-rust-drill"
            return mapping.get(service_name)

        def fake_inspect(container_name, *, log_path):  # type: ignore[override]
            payload = inspections[container_name]
            return {
                "name": container_name,
                **payload,
                "labels": {},
            }

        module.detect_compose_service_container = fake_detect
        module.inspect_compose_service_container = fake_inspect

        summary = module.capture_runtime_storage_visibility(
            {"compose_project": "blackbox-rust-drill"},
            log_path=Path("/tmp/fake.log"),
        )
    finally:
        module.detect_compose_service_container = original_detect
        module.inspect_compose_service_container = original_inspect

    assert summary["python_storage_mounted_containers"] == [
        "blackbox-rust-drill-blackbox-api-1",
        "blackbox-rust-drill-blackbox-worker-1",
        "blackbox-rust-drill-blackbox-scheduler-1",
    ]
    assert summary["rust_storage_mounted_containers"] == [
        "blackbox-rust-drill-blackbox-rust-export-worker-1",
        "blackbox-rust-drill-blackbox-rust-backup-worker-1",
    ]
    assert summary["rust_without_storage_mount_containers"] == [
        "blackbox-rust-drill-blackbox-rust-api-1",
        "blackbox-rust-drill-blackbox-rust-memory-writeback-worker-1",
        "blackbox-rust-drill-blackbox-rust-memory-rebuild-worker-1",
    ]
