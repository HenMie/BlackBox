from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "audit_backend_rust_restore_worker_repo_target_probe_truth.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_restore_worker_repo_target_probe_truth",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _summary(module, **overrides):
    payload = {
        "dockerfile": (REPO_ROOT / "Dockerfile").read_text(),
        "docker_compose": (REPO_ROOT / "docker-compose.yml").read_text(),
        "docker_entrypoint": (REPO_ROOT / "docker-entrypoint.sh").read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
        "repo_target_live_probe_summary": None,
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_restore_worker_repo_target_probe_truth_ready_but_build_false():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "repo_target_runtime_shape_ready": True,
        "repo_target_build_probe_recorded": True,
        "restore_worker_repo_target_probe_truth_ready": True,
        "rust_builder_registry_metadata_ready": False,
        "repo_target_build_ready": False,
        "repo_target_live_handoff_ready": False,
        "official_restore_worker_image_proof_ready": False,
        "restore_runtime_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "python_retirement_ready": False,
    }
    assert "blocked before Docker build" in summary["conclusion"]


def test_current_live_probe_summary_can_satisfy_official_image_proof_only():
    module = _load_module()
    summary = _summary(
        module,
        repo_target_live_probe_summary={
            "stop_line": {
                "rust_builder_registry_metadata_ready": True,
                "repo_target_build_ready": True,
                "repo_target_live_probe_ready": True,
                "official_restore_worker_image_proof_ready": True,
                "restore_runtime_handoff_ready": False,
                "storage_artifact_handoff_ready": False,
                "python_retirement_ready": False,
            },
            "non_claims": [
                "This runner proves only repo-target image build plus selected compose-stack observation.",
                "It does not execute restore/import work.",
                "It does not prove restore/import status closeout handoff.",
                "It does not prove rollback after Rust restore effects.",
                "It does not prove storage/artifact ownership handoff.",
                "It does not prove broad public /api cutover.",
                "It does not prove Python retirement.",
            ],
        },
    )

    assert summary["checks"]["repo_target_live_probe"] == {
        "rust_builder_registry_metadata_ready": True,
        "repo_target_build_ready": True,
        "repo_target_live_handoff_ready": True,
        "official_restore_worker_image_proof_ready": True,
        "repo_target_live_probe_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["official_restore_worker_image_proof_ready"] is True
    assert summary["stop_line"]["restore_runtime_handoff_ready"] is False
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is False
    assert "closes only the official restore-worker image proof" in summary["conclusion"]


def test_current_live_probe_summary_without_nonclaims_does_not_satisfy_image_proof():
    module = _load_module()
    summary = _summary(
        module,
        repo_target_live_probe_summary={
            "stop_line": {
                "rust_builder_registry_metadata_ready": True,
                "repo_target_build_ready": True,
                "repo_target_live_probe_ready": True,
                "official_restore_worker_image_proof_ready": True,
            },
            "non_claims": ["Restore runtime handoff is ready."],
        },
    )

    assert summary["checks"]["repo_target_live_probe"][
        "repo_target_live_probe_nonclaims_preserved"
    ] is False
    assert summary["stop_line"]["official_restore_worker_image_proof_ready"] is False
    assert summary["stop_line"]["restore_runtime_handoff_ready"] is False


def test_missing_dockerfile_restore_target_fails_runtime_shape():
    module = _load_module()
    dockerfile = (REPO_ROOT / "Dockerfile").read_text()
    summary = _summary(
        module,
        dockerfile=dockerfile.replace(
            "FROM runtime-base AS rust-restore-worker-runtime",
            "FROM runtime-base AS restore-worker-runtime-removed",
        ),
    )

    assert summary["checks"]["repo_target_runtime_shape"][
        "dockerfile_declares_restore_worker_runtime_target"
    ] is False
    assert summary["stop_line"]["repo_target_runtime_shape_ready"] is False
    assert summary["stop_line"]["restore_worker_repo_target_probe_truth_ready"] is False


def test_compose_restore_target_knob_drift_fails_runtime_shape():
    module = _load_module()
    compose = (REPO_ROOT / "docker-compose.yml").read_text()
    summary = _summary(
        module,
        docker_compose=compose.replace(
            "target: ${BLACKBOX_RUST_RESTORE_WORKER_BUILD_TARGET:-rust-restore-worker-runtime}",
            "target: ${BLACKBOX_RUST_RESTORE_WORKER_BUILD_TARGET:-rust-api-runtime}",
        ),
    )

    assert summary["checks"]["repo_target_runtime_shape"][
        "compose_uses_restore_worker_build_target_and_image_knob"
    ] is False
    assert summary["stop_line"]["repo_target_runtime_shape_ready"] is False
    assert summary["stop_line"]["restore_worker_repo_target_probe_truth_ready"] is False


def test_docs_missing_repo_target_blocker_fails_truth():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "Docker build was skipped",
            "repo target build result documented elsewhere",
        ),
    )

    assert summary["checks"]["docs"][
        "verification_records_repo_target_commands_failure_and_nonclaims"
    ] is False
    assert summary["stop_line"]["repo_target_build_probe_recorded"] is False
    assert summary["stop_line"]["restore_worker_repo_target_probe_truth_ready"] is False
