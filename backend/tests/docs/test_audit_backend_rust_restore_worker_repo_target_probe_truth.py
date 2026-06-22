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
        "restore_worker_repo_target_readiness_rs": (
            REPO_ROOT
            / "rust/crates/api-shell/src/restore_worker_repo_target_readiness.rs"
        ).read_text(),
        "restore_worker_repo_target_readiness_probe_rs": (
            REPO_ROOT
            / "rust/crates/api-shell/src/bin/restore_worker_repo_target_readiness_probe.rs"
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
        "restore_worker_repo_target_readiness_ready": True,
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


    assert summary["files"]["restore_worker_repo_target_readiness_rs"] == (
        "rust/crates/api-shell/src/restore_worker_repo_target_readiness.rs"
    )
    assert summary["files"]["restore_worker_repo_target_readiness_probe_rs"] == (
        "rust/crates/api-shell/src/bin/restore_worker_repo_target_readiness_probe.rs"
    )
    assert summary["checks"]["restore_worker_repo_target_readiness"] == {
        "restore_worker_repo_target_readiness_ready": True,
        "materializer_shape_ready": True,
        "required_packet_fields_bound": True,
        "false_handoff_gates_preserved": True,
        "nonclaims_preserved": True,
        "probe_ready": True,
        "readiness_ref": (
            "rust/crates/api-shell/src/restore_worker_repo_target_readiness.rs"
        ),
        "probe_ref": (
            "rust/crates/api-shell/src/bin/restore_worker_repo_target_readiness_probe.rs"
        ),
        "restore_runtime_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "broad_public_api_cutover_ready": False,
        "python_retirement_ready": False,
        "non_claim": (
            "Restore worker repo-target readiness is Rust proof-shape evidence "
            "only; it does not execute restore/import, prove restore runtime "
            "handoff, transfer storage/artifact ownership, broaden /api, or "
            "retire Python."
        ),
    }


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
            "FROM rust-runtime-base AS rust-restore-worker-runtime",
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


def test_restore_worker_repo_target_readiness_rejects_missing_probe_gate():
    module = _load_module()
    probe = (
        REPO_ROOT
        / "rust/crates/api-shell/src/bin/restore_worker_repo_target_readiness_probe.rs"
    ).read_text()
    summary = _summary(
        module,
        restore_worker_repo_target_readiness_probe_rs=probe.replace(
            "sample_packet_with_refs_stays_below_handoff_and_retirement",
            "sample_packet_with_refs_sets_image_proof",
            1,
        ),
    )

    readiness = summary["checks"]["restore_worker_repo_target_readiness"]
    assert readiness["probe_ready"] is False
    assert readiness["restore_worker_repo_target_readiness_ready"] is False
    assert readiness["restore_runtime_handoff_ready"] is False
    assert readiness["storage_artifact_handoff_ready"] is False
    assert readiness["python_retirement_ready"] is False
    assert summary["stop_line"]["restore_worker_repo_target_readiness_ready"] is False
    assert summary["stop_line"]["restore_worker_repo_target_probe_truth_ready"] is False


def test_restore_worker_repo_target_readiness_rejects_false_handoff_gate_overclaim():
    module = _load_module()
    readiness_source = (
        REPO_ROOT
        / "rust/crates/api-shell/src/restore_worker_repo_target_readiness.rs"
    ).read_text()
    summary = _summary(
        module,
        restore_worker_repo_target_readiness_rs=readiness_source.replace(
            "restore_runtime_handoff_ready: false",
            "restore_runtime_handoff_ready: true",
            1,
        ),
    )

    readiness = summary["checks"]["restore_worker_repo_target_readiness"]
    assert readiness["false_handoff_gates_preserved"] is False
    assert readiness["restore_worker_repo_target_readiness_ready"] is False
    assert readiness["restore_runtime_handoff_ready"] is False
    assert readiness["storage_artifact_handoff_ready"] is False
    assert readiness["python_retirement_ready"] is False
    assert summary["stop_line"]["restore_worker_repo_target_readiness_ready"] is False
    assert summary["stop_line"]["restore_worker_repo_target_probe_truth_ready"] is False


def test_restore_worker_repo_target_readiness_requires_material_refs():
    module = _load_module()
    readiness_source = (
        REPO_ROOT
        / "rust/crates/api-shell/src/restore_worker_repo_target_readiness.rs"
    ).read_text()
    summary = _summary(
        module,
        restore_worker_repo_target_readiness_rs=readiness_source.replace(
            "has_material_evidence(&request.repo_target_runtime_shape_ref)",
            "has_evidence(&request.repo_target_runtime_shape_ref)",
            1,
        ),
    )

    readiness = summary["checks"]["restore_worker_repo_target_readiness"]
    assert readiness["required_packet_fields_bound"] is False
    assert readiness["restore_worker_repo_target_readiness_ready"] is False
    assert readiness["restore_runtime_handoff_ready"] is False
    assert readiness["storage_artifact_handoff_ready"] is False
    assert readiness["python_retirement_ready"] is False
    assert summary["stop_line"]["restore_worker_repo_target_readiness_ready"] is False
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
