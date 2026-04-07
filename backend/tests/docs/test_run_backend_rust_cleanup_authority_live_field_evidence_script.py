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
