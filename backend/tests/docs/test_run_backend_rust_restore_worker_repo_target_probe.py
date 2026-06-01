from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "run_backend_rust_restore_worker_repo_target_probe.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "run_backend_rust_restore_worker_repo_target_probe",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _result(module, name: str, returncode: int = 0, stderr: str = ""):
    return module.CommandResult(
        name=name,
        command=[name],
        returncode=returncode,
        stdout_tail="",
        stderr_tail=stderr,
    )


def test_planned_commands_use_repo_restore_target_and_service_image_override(tmp_path):
    module = _load_module()
    commands = module.planned_commands(
        image_tag="local/blackbox-rust-restore-worker:probe",
        compose_project="bb-probe",
        prepare_artifact_dir=tmp_path / "prepare",
        runtime_probe_artifact_dir=tmp_path / "runtime",
    )

    assert commands["rust_builder_registry_metadata"] == [
        "docker",
        "manifest",
        "inspect",
        "rust:1.90-slim",
    ]
    assert commands["docker_build"] == [
        "docker",
        "build",
        "--build-arg",
        "RUST_BUILDER_IMAGE=rust:1.90-slim",
        "--target",
        "rust-restore-worker-runtime",
        "-t",
        "local/blackbox-rust-restore-worker:probe",
        ".",
    ]
    assert "--enable-rust-restore-executor" in commands["prepare_tmp_drill_stack"]
    assert "--disable-python-restore-worker" in commands["prepare_tmp_drill_stack"]
    assert (
        "blackbox-rust-restore-worker=local/blackbox-rust-restore-worker:probe"
        in commands["prepare_tmp_drill_stack"]
    )
    assert commands["compose_up_restore_worker"][-3:] == [
        "redis",
        "blackbox-worker",
        "blackbox-rust-restore-worker",
    ]
    assert "run_backend_rust_restore_handoff_runtime_probe.py" in " ".join(
        commands["runtime_probe"]
    )


def test_summary_keeps_handoff_gates_false_when_registry_metadata_fails(tmp_path):
    module = _load_module()
    commands = module.planned_commands(
        image_tag="local/blackbox-rust-restore-worker:probe",
        compose_project="bb-probe",
        prepare_artifact_dir=tmp_path / "prepare",
        runtime_probe_artifact_dir=tmp_path / "runtime",
    )
    summary = module.build_summary(
        image_tag="local/blackbox-rust-restore-worker:probe",
        compose_project="bb-probe",
        rust_builder_image="rust:1.90-slim",
        commands=commands,
        results={
            "rust_builder_registry_metadata": _result(
                module,
                "rust_builder_registry_metadata",
                returncode=1,
                stderr="context deadline exceeded while awaiting headers",
            ),
            "docker_build": None,
            "prepare_tmp_drill_stack": None,
            "compose_up_restore_worker": None,
            "runtime_probe": None,
        },
        runtime_probe_summary=None,
    )

    assert summary["stop_line"]["restore_worker_repo_target_runner_ready"] is True
    assert summary["stop_line"]["rust_builder_registry_metadata_ready"] is False
    assert summary["stop_line"]["repo_target_build_ready"] is False
    assert summary["stop_line"]["official_restore_worker_image_proof_ready"] is False
    assert summary["stop_line"]["restore_runtime_handoff_ready"] is False
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is False
    assert "Docker build was skipped" in summary["conclusion"]
    assert "context deadline exceeded" in summary["conclusion"]


def test_summary_keeps_handoff_gates_false_when_docker_build_fails_after_registry(
    tmp_path,
):
    module = _load_module()
    commands = module.planned_commands(
        image_tag="local/blackbox-rust-restore-worker:probe",
        compose_project="bb-probe",
        prepare_artifact_dir=tmp_path / "prepare",
        runtime_probe_artifact_dir=tmp_path / "runtime",
    )
    summary = module.build_summary(
        image_tag="local/blackbox-rust-restore-worker:probe",
        compose_project="bb-probe",
        rust_builder_image="rust:1.90-slim",
        commands=commands,
        results={
            "rust_builder_registry_metadata": _result(
                module,
                "rust_builder_registry_metadata",
            ),
            "docker_build": _result(
                module,
                "docker_build",
                returncode=1,
                stderr="failed to build rust-restore-worker-runtime",
            ),
            "prepare_tmp_drill_stack": None,
            "compose_up_restore_worker": None,
            "runtime_probe": None,
        },
        runtime_probe_summary=None,
    )

    assert summary["stop_line"]["rust_builder_registry_metadata_ready"] is True
    assert summary["stop_line"]["repo_target_build_ready"] is False
    assert summary["stop_line"]["official_restore_worker_image_proof_ready"] is False
    assert "failed to build rust-restore-worker-runtime" in summary["conclusion"]


def test_summary_marks_image_proof_only_after_live_probe_passes(tmp_path):
    module = _load_module()
    commands = module.planned_commands(
        image_tag="local/blackbox-rust-restore-worker:probe",
        compose_project="bb-probe",
        prepare_artifact_dir=tmp_path / "prepare",
        runtime_probe_artifact_dir=tmp_path / "runtime",
    )
    summary = module.build_summary(
        image_tag="local/blackbox-rust-restore-worker:probe",
        compose_project="bb-probe",
        rust_builder_image="rust:1.90-slim",
        commands=commands,
        results={
            "rust_builder_registry_metadata": _result(
                module,
                "rust_builder_registry_metadata",
            ),
            "docker_build": _result(module, "docker_build"),
            "prepare_tmp_drill_stack": _result(module, "prepare_tmp_drill_stack"),
            "compose_up_restore_worker": _result(module, "compose_up_restore_worker"),
            "runtime_probe": _result(module, "runtime_probe"),
        },
        runtime_probe_summary={
            "stop_line": {
                "restore_worker_container_ready": True,
                "python_old_restore_consumer_shutdown_proof_ready": True,
                "queue_drain_no_dual_consumer_observation_ready": True,
                "restore_executor_live_handoff_ready": True,
            }
        },
    )

    assert summary["stop_line"]["rust_builder_registry_metadata_ready"] is True
    assert summary["stop_line"]["repo_target_build_ready"] is True
    assert summary["stop_line"]["repo_target_stack_prepared"] is True
    assert summary["stop_line"]["repo_target_compose_started"] is True
    assert summary["stop_line"]["repo_target_live_probe_ready"] is True
    assert summary["stop_line"]["official_restore_worker_image_proof_ready"] is True
    assert summary["stop_line"]["restore_runtime_handoff_ready"] is False
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is False


def test_run_probe_skips_later_commands_after_registry_metadata_failure(tmp_path):
    module = _load_module()
    calls: list[str] = []

    def fake_runner(name: str, command: list[str]):
        calls.append(name)
        return module.CommandResult(
            name=name,
            command=command,
            returncode=1,
            stdout_tail="",
            stderr_tail="registry timeout",
        )

    summary = module.run_repo_target_probe(
        artifact_dir=tmp_path,
        image_tag="local/blackbox-rust-restore-worker:probe",
        compose_project="bb-probe",
        command_runner=fake_runner,
    )

    assert calls == ["rust_builder_registry_metadata"]
    assert summary["results"]["docker_build"] is None
    assert summary["results"]["prepare_tmp_drill_stack"] is None
    assert summary["stop_line"]["rust_builder_registry_metadata_ready"] is False
    assert summary["stop_line"]["repo_target_build_ready"] is False


def test_run_probe_skips_later_commands_after_build_failure(tmp_path):
    module = _load_module()
    calls: list[str] = []

    def fake_runner(name: str, command: list[str]):
        calls.append(name)
        return module.CommandResult(
            name=name,
            command=command,
            returncode=0 if name == "rust_builder_registry_metadata" else 1,
            stdout_tail="",
            stderr_tail="build failed" if name == "docker_build" else "",
        )

    summary = module.run_repo_target_probe(
        artifact_dir=tmp_path,
        image_tag="local/blackbox-rust-restore-worker:probe",
        compose_project="bb-probe",
        command_runner=fake_runner,
    )

    assert calls == ["rust_builder_registry_metadata", "docker_build"]
    assert summary["results"]["prepare_tmp_drill_stack"] is None
    assert summary["stop_line"]["rust_builder_registry_metadata_ready"] is True
    assert summary["stop_line"]["repo_target_build_ready"] is False


def test_run_probe_reads_runtime_probe_summary_after_success(tmp_path):
    module = _load_module()
    calls: list[str] = []
    runtime_dir = tmp_path / "restore-handoff-runtime-probe"
    runtime_dir.mkdir()
    (runtime_dir / "summary.json").write_text(
        json.dumps(
            {
                "stop_line": {
                    "restore_worker_container_ready": True,
                    "python_old_restore_consumer_shutdown_proof_ready": True,
                    "queue_drain_no_dual_consumer_observation_ready": True,
                    "restore_executor_live_handoff_ready": True,
                }
            }
        )
    )

    def fake_runner(name: str, command: list[str]):
        calls.append(name)
        return module.CommandResult(
            name=name,
            command=command,
            returncode=0,
            stdout_tail="",
            stderr_tail="",
        )

    summary = module.run_repo_target_probe(
        artifact_dir=tmp_path,
        image_tag="local/blackbox-rust-restore-worker:probe",
        compose_project="bb-probe",
        command_runner=fake_runner,
    )

    assert calls == [
        "rust_builder_registry_metadata",
        "docker_build",
        "prepare_tmp_drill_stack",
        "compose_up_restore_worker",
        "runtime_probe",
    ]
    assert summary["stop_line"]["official_restore_worker_image_proof_ready"] is True
    assert summary["stop_line"]["restore_runtime_handoff_ready"] is False
