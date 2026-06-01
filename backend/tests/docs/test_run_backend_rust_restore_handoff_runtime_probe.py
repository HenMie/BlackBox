from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "run_backend_rust_restore_handoff_runtime_probe.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "run_backend_rust_restore_handoff_runtime_probe",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _inspect_payload(
    *,
    name: str,
    service: str,
    env: list[str],
    health: str | None = "healthy",
    runtime_unit: str | None = None,
):
    runtime_unit = runtime_unit or service.removeprefix("blackbox-")
    return {
        "Name": f"/{name}",
        "Config": {
            "Image": "blackbox:test",
            "Env": env,
            "Labels": {
                "com.docker.compose.project": "blackbox-rust-drill",
                "com.docker.compose.service": service,
                "io.blackbox.runtime-unit": runtime_unit,
            },
        },
        "State": {
            "Status": "running",
            "Health": {"Status": health} if health is not None else None,
        },
        "Mounts": [{"Source": "/tmp/storage", "Destination": "/app/backend/storage", "Type": "bind"}],
    }


def test_container_summary_extracts_restore_runtime_role_env():
    module = _load_module()
    summary = module.container_summary_from_inspect(
        _inspect_payload(
            name="blackbox-rust-drill-blackbox-rust-restore-worker-1",
            service="blackbox-rust-restore-worker",
            env=[
                "BLACKBOX_RUNTIME_ROLE=rust-restore-worker",
                "BLACKBOX_RUST_ROLE=restore-worker",
                "RUST_RUNTIME_MODE=candidate_write",
                "RUST_RESTORE_EXECUTOR_ENABLED=true",
            ],
        )
    )

    assert summary["present"] is True
    assert summary["running"] is True
    assert summary["healthy"] is True
    assert summary["env"] == {
        "BLACKBOX_RUNTIME_ROLE": "rust-restore-worker",
        "BLACKBOX_RUST_ROLE": "restore-worker",
        "RUST_RUNTIME_MODE": "candidate_write",
        "RUST_RESTORE_EXECUTOR_ENABLED": "true",
    }
    assert summary["labels"]["com.docker.compose.service"] == "blackbox-rust-restore-worker"


def test_build_summary_can_prove_restore_live_handoff_gate_when_all_observations_match():
    module = _load_module()
    python_worker = module.container_summary_from_inspect(
        _inspect_payload(
            name="blackbox-rust-drill-blackbox-worker-1",
            service="blackbox-worker",
            env=[
                "BLACKBOX_RUNTIME_ROLE=worker",
                "PYTHON_RESTORE_WORKER_ENABLED=false",
                "RUST_RESTORE_EXECUTOR_ENABLED=true",
                "RUST_RUNTIME_MODE=candidate_write",
            ],
        )
    )
    rust_restore_worker = module.container_summary_from_inspect(
        _inspect_payload(
            name="blackbox-rust-drill-blackbox-rust-restore-worker-1",
            service="blackbox-rust-restore-worker",
            env=[
                "BLACKBOX_RUNTIME_ROLE=rust-restore-worker",
                "BLACKBOX_RUST_ROLE=restore-worker",
                "RUST_RUNTIME_MODE=candidate_write",
                "RUST_RESTORE_EXECUTOR_ENABLED=true",
            ],
        )
    )
    redis = module.container_summary_from_inspect(
        _inspect_payload(
            name="blackbox-rust-drill-redis-1",
            service="redis",
            env=[],
            health=None,
        )
    )

    summary = module.build_summary(
        compose_project="blackbox-rust-drill",
        python_worker=python_worker,
        rust_restore_worker=rust_restore_worker,
        redis=redis,
        queue_observations={
            "taskiq": {"queue": "taskiq", "observed": True, "depth": 0, "error": None},
            "rust-restore-artifact": {
                "queue": "rust-restore-artifact",
                "observed": True,
                "depth": 0,
                "error": None,
            },
        },
    )

    assert summary["stop_line"] == {
        "restore_runtime_live_probe_executable": True,
        "restore_worker_container_ready": True,
        "python_old_restore_consumer_shutdown_proof_ready": True,
        "queue_drain_no_dual_consumer_observation_ready": True,
        "restore_executor_live_handoff_ready": True,
    }


def test_build_summary_keeps_live_handoff_false_without_restore_worker_container():
    module = _load_module()
    python_worker = module.container_summary_from_inspect(
        _inspect_payload(
            name="blackbox-rust-drill-blackbox-worker-1",
            service="blackbox-worker",
            env=[
                "BLACKBOX_RUNTIME_ROLE=worker",
                "PYTHON_RESTORE_WORKER_ENABLED=false",
                "RUST_RESTORE_EXECUTOR_ENABLED=true",
                "RUST_RUNTIME_MODE=candidate_write",
            ],
        )
    )
    summary = module.build_summary(
        compose_project="blackbox-rust-drill",
        python_worker=python_worker,
        rust_restore_worker=module.container_summary_from_inspect(None),
        redis=module.container_summary_from_inspect(None),
        queue_observations={
            "taskiq": {"queue": "taskiq", "observed": True, "depth": 0, "error": None},
            "rust-restore-artifact": {
                "queue": "rust-restore-artifact",
                "observed": True,
                "depth": 0,
                "error": None,
            },
        },
    )

    assert summary["stop_line"]["python_old_restore_consumer_shutdown_proof_ready"] is True
    assert summary["stop_line"]["restore_worker_container_ready"] is False
    assert summary["stop_line"]["restore_executor_live_handoff_ready"] is False
    assert "It does not execute restore/import work." in summary["non_claims"]


def test_build_summary_rejects_stale_restore_worker_image_label():
    module = _load_module()
    python_worker = module.container_summary_from_inspect(
        _inspect_payload(
            name="blackbox-rust-drill-blackbox-worker-1",
            service="blackbox-worker",
            env=[
                "BLACKBOX_RUNTIME_ROLE=worker",
                "PYTHON_RESTORE_WORKER_ENABLED=false",
                "RUST_RESTORE_EXECUTOR_ENABLED=true",
                "RUST_RUNTIME_MODE=candidate_write",
            ],
        )
    )
    rust_restore_worker = module.container_summary_from_inspect(
        _inspect_payload(
            name="blackbox-rust-drill-blackbox-rust-restore-worker-1",
            service="blackbox-rust-restore-worker",
            runtime_unit="rust-api",
            env=[
                "BLACKBOX_RUNTIME_ROLE=rust-restore-worker",
                "BLACKBOX_RUST_ROLE=restore-worker",
                "RUST_RUNTIME_MODE=candidate_write",
                "RUST_RESTORE_EXECUTOR_ENABLED=true",
            ],
        )
    )
    summary = module.build_summary(
        compose_project="blackbox-rust-drill",
        python_worker=python_worker,
        rust_restore_worker=rust_restore_worker,
        redis=module.container_summary_from_inspect(None),
        queue_observations={
            "taskiq": {"queue": "taskiq", "observed": True, "depth": 0, "error": None},
            "rust-restore-artifact": {
                "queue": "rust-restore-artifact",
                "observed": True,
                "depth": 0,
                "error": None,
            },
        },
    )

    assert summary["checks"]["rust_restore_worker_image_unit_label_matches_restore"] is False
    assert summary["diagnostics"]["restore_worker_image_runtime_unit_label"] == "rust-api"
    assert summary["stop_line"]["restore_worker_container_ready"] is False
    assert summary["stop_line"]["restore_executor_live_handoff_ready"] is False
