from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT
    / "scripts"
    / "audit_backend_rust_storage_artifact_handoff_matrix_truth.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_storage_artifact_handoff_matrix_truth",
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
        "storage_handoff_contracts_rs": (
            REPO_ROOT
            / "rust/crates/api-shell/src/storage_artifact_handoff_contracts.rs"
        ).read_text(),
        "storage_handoff_fixture": (
            REPO_ROOT
            / "backend/tests/fixtures/rust_parity/storage_artifact_handoff_contracts.json"
        ).read_text(),
        "app_rs": (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text(),
        "lib_rs": (REPO_ROOT / "rust/crates/api-shell/src/lib.rs").read_text(),
        "phase5_blockers": (
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        "route_owner_manifest": (
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        "phase_e_plan": (
            REPO_ROOT / ".omx/plans/phase-e-storage-artifact-handoff-20260411.md"
        ).read_text(),
        "phase_e_execution_board": (
            REPO_ROOT
            / "docs/backend-rust/phase-e-storage-artifact-handoff-execution-board-20260411.md"
        ).read_text(),
        "storage_blocker_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_storage_artifact_blocker_truth.py"
        ).read_text(),
        "cleanup_missing_audit": (
            REPO_ROOT
            / "scripts/audit_backend_rust_cleanup_handoff_missing_primitives.py"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_repo_storage_artifact_handoff_matrix_truth_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "storage_artifact_handoff_contract_catalog_ready": True,
        "rust_parity_surface_ready": True,
        "storage_truth_documents_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "storage_artifact_handoff_matrix_truth_ready": True,
    }
    assert "phase e prep only" in summary["conclusion"].lower()


def test_fixture_claiming_export_handoff_ready_fails_audit():
    module = _load_module()
    fixture = (
        REPO_ROOT
        / "backend/tests/fixtures/rust_parity/storage_artifact_handoff_contracts.json"
    ).read_text()
    summary = _summary(
        module,
        storage_handoff_fixture=fixture.replace(
            '"domain": "export_artifact",\n      "artifact_class": "exports",\n      "current_owner": "hybrid exact-match Rust trigger/download and Rust export worker lane; storage/artifact owner remains Python",',
            '"domain": "export_artifact",\n      "artifact_class": "exports",\n      "current_owner": "Rust storage/artifact owner",',
            1,
        ).replace('"handoff_ready": false', '"handoff_ready": true', 1),
    )

    assert (
        summary["stop_line"]["storage_artifact_handoff_contract_catalog_ready"] is False
    )
    assert summary["stop_line"]["storage_artifact_handoff_matrix_truth_ready"] is False


def test_fixture_missing_restore_executor_stop_line_fails_audit():
    module = _load_module()
    fixture = (
        REPO_ROOT
        / "backend/tests/fixtures/rust_parity/storage_artifact_handoff_contracts.json"
    ).read_text()
    summary = _summary(
        module,
        storage_handoff_fixture=fixture.replace(
            '"restore_executor_live_handoff_evidence",',
            '"restore_executor_details_tracked_elsewhere",',
            1,
        ),
    )

    assert (
        summary["stop_line"]["storage_artifact_handoff_contract_catalog_ready"] is False
    )
    assert summary["stop_line"]["storage_artifact_handoff_matrix_truth_ready"] is False


def test_fixture_missing_cleanup_execute_scope_fails_audit():
    module = _load_module()
    fixture = (
        REPO_ROOT
        / "backend/tests/fixtures/rust_parity/storage_artifact_handoff_contracts.json"
    ).read_text()
    summary = _summary(
        module,
        storage_handoff_fixture=fixture.replace(
            "candidate-write-gated retention-execute route for scoped backup/export deletion",
            "cleanup execution details tracked elsewhere",
            1,
        ),
    )

    assert (
        summary["stop_line"]["storage_artifact_handoff_contract_catalog_ready"] is False
    )
    assert summary["stop_line"]["storage_artifact_handoff_matrix_truth_ready"] is False


def test_fixture_missing_cleanup_restore_generated_candidate_scope_fails_audit():
    module = _load_module()
    fixture = (
        REPO_ROOT
        / "backend/tests/fixtures/rust_parity/storage_artifact_handoff_contracts.json"
    ).read_text()
    summary = _summary(
        module,
        storage_handoff_fixture=fixture.replace(
            " plus restore staging and generated-image retention candidates",
            "",
            1,
        ),
    )

    assert (
        summary["stop_line"]["storage_artifact_handoff_contract_catalog_ready"] is False
    )
    assert summary["stop_line"]["storage_artifact_handoff_matrix_truth_ready"] is False


def test_app_missing_handoff_parity_payload_fails_audit():
    module = _load_module()
    app_rs = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()
    summary = _summary(
        module,
        app_rs=app_rs.replace(
            "pub storage_artifact_handoff_contracts: StorageArtifactHandoffContracts",
            "pub storage_contracts: StorageArtifactHandoffContracts",
            1,
        ),
    )

    assert summary["stop_line"]["rust_parity_surface_ready"] is False
    assert summary["stop_line"]["storage_artifact_handoff_matrix_truth_ready"] is False


def test_manifest_claiming_media_storage_owner_rust_fails_audit():
    module = _load_module()
    manifest = (REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md").read_text()
    summary = _summary(
        module,
        route_owner_manifest=manifest.replace(
            "Python (Rust candidate_write file write/delete/visibility prep only; no storage handoff)",
            "Rust storage owner",
            1,
        ),
    )

    assert summary["stop_line"]["storage_truth_documents_ready"] is False
    assert summary["stop_line"]["storage_artifact_handoff_matrix_truth_ready"] is False


def test_readme_missing_handoff_matrix_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_storage_artifact_handoff_matrix_truth.py`",
            "`removed_storage_artifact_handoff_matrix_truth.py`",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["storage_artifact_handoff_matrix_truth_ready"] is False


def test_verification_missing_handoff_matrix_command_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "python3 scripts/audit_backend_rust_storage_artifact_handoff_matrix_truth.py --artifacts-dir .omx/artifacts/storage-artifact-handoff-matrix-truth-audit",
            "python3 scripts/removed_storage_artifact_handoff_matrix_truth.py --artifacts-dir .omx/artifacts/storage-artifact-handoff-matrix-truth-audit",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["storage_artifact_handoff_matrix_truth_ready"] is False
