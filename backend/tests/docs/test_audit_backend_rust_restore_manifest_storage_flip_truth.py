from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "audit_backend_rust_restore_manifest_storage_flip_truth.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_restore_manifest_storage_flip_truth",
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
        "route_owner_manifest": (
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        "storage_artifact_handoff_fixture": (
            REPO_ROOT
            / "backend/tests/fixtures/rust_parity/storage_artifact_handoff_contracts.json"
        ).read_text(),
        "restore_handoff_evidence_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/restore_handoff_evidence.rs"
        ).read_text(),
        "external_storage_signoff_audit": (
            REPO_ROOT
            / "scripts/audit_backend_rust_restore_external_storage_signoff_truth.py"
        ).read_text(),
        "acceptance_audit": (
            REPO_ROOT
            / "scripts/audit_backend_rust_restore_after_effects_rollback_acceptance.py"
        ).read_text(),
        "broad_api_readiness_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_broad_api_readiness_gate_truth.py"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_restore_manifest_storage_flip_shape_ready_but_live_gate_false():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "route_owner_manifest_restore_storage_owner_current_truth_ready": True,
        "restore_contract_and_handoff_manifest_flip_gate_ready": True,
        "manifest_flip_dependency_chain_ready": True,
        "docs_index_ready": True,
        "restore_manifest_storage_flip_truth_ready": True,
    }
    assert summary["restore_manifest_storage_flip_gates"] == {
        "restore_manifest_storage_flip_truth_ready": True,
        "route_owner_manifest_restore_storage_flip_shape_ready": True,
        "route_owner_manifest_restore_storage_flip_ready": False,
        "external_storage_signoff_for_restore_transfer_ready": False,
        "rollback_after_rust_restore_effects_ready": False,
        "restore_runtime_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "broad_public_api_cutover_ready": False,
        "python_retirement_ready": False,
    }
    assert "storage_artifact_owner" in summary["required_manifest_flip_fields"]
    assert "restore_execution_effects_packet_ref" in summary["required_manifest_flip_fields"]
    assert "same_effects_visibility_packet_ref" in summary["required_manifest_flip_fields"]
    assert "no_dual_closeout_observation_ref" in summary["required_manifest_flip_fields"]
    assert "accepted_upload_effect_paths" in summary["required_manifest_flip_fields"]
    assert any(
        "does not prove route-owner manifest storage flip" in claim
        for claim in summary["non_claims"]
    )


def test_manifest_restore_trigger_storage_owner_flip_fails_current_truth_gate():
    module = _load_module()
    manifest = (REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md").read_text()
    summary = _summary(
        module,
        route_owner_manifest=manifest.replace(
            "| `/api/v1/data` restore trigger (`POST /restore`) | hybrid (gateway exact-match → Rust) | production | hybrid (Rust restore-start AsyncJob creation; Python restore worker still owns running/completed/failed closeout) | Rust | Python | Python | Python |",
            "| `/api/v1/data` restore trigger (`POST /restore`) | hybrid (gateway exact-match → Rust) | production | hybrid (Rust restore-start AsyncJob creation) | Rust | Rust | Python | Python |",
        ),
    )

    assert summary["checks"]["route_owner_manifest"][
        "manifest_keeps_restore_trigger_storage_owner_python_until_flip"
    ] is False
    assert summary["stop_line"][
        "route_owner_manifest_restore_storage_owner_current_truth_ready"
    ] is False


def test_missing_manifest_flip_required_gate_fails_contract_gate():
    module = _load_module()
    fixture = (
        REPO_ROOT
        / "backend/tests/fixtures/rust_parity/storage_artifact_handoff_contracts.json"
    ).read_text()
    summary = _summary(
        module,
        storage_artifact_handoff_fixture=fixture.replace(
            '"route_owner_manifest_storage_flip"',
            '"route_owner_manifest_storage_flip_removed"',
        ),
    )

    assert summary["checks"]["contract_and_handoff"][
        "restore_storage_contract_requires_manifest_flip_and_stays_not_ready"
    ] is False
    assert summary["stop_line"][
        "restore_contract_and_handoff_manifest_flip_gate_ready"
    ] is False


def test_missing_external_signoff_dependency_chain_fails_manifest_dependency_gate():
    module = _load_module()
    signoff = (
        REPO_ROOT
        / "scripts/audit_backend_rust_restore_external_storage_signoff_truth.py"
    ).read_text()
    summary = _summary(
        module,
        external_storage_signoff_audit=signoff.replace(
            "restore_signoff_dependency_chain_ready",
            "restore_signoff_dependency_chain_removed",
        ),
    )

    assert summary["checks"]["dependencies"][
        "external_signoff_shape_inherits_effects_visibility_no_dual_chain"
    ] is False
    assert summary["stop_line"]["manifest_flip_dependency_chain_ready"] is False


def test_missing_restore_handoff_manifest_flip_field_fails_contract_gate():
    module = _load_module()
    source = (
        REPO_ROOT / "rust/crates/api-shell/src/restore_handoff_evidence.rs"
    ).read_text()
    summary = _summary(
        module,
        restore_handoff_evidence_rs=source.replace(
            "route_owner_manifest_storage_flip_evidence",
            "route_owner_manifest_storage_flip_evidence_removed",
        ),
    )

    assert summary["checks"]["contract_and_handoff"][
        "restore_handoff_evaluator_requires_manifest_flip_evidence_before_ready"
    ] is False
    assert summary["stop_line"][
        "restore_contract_and_handoff_manifest_flip_gate_ready"
    ] is False


def test_acceptance_shape_must_require_manifest_storage_flip_item():
    module = _load_module()
    acceptance = (
        REPO_ROOT
        / "scripts/audit_backend_rust_restore_after_effects_rollback_acceptance.py"
    ).read_text()
    summary = _summary(
        module,
        acceptance_audit=acceptance.replace(
            '"id": "route_owner_manifest_restore_storage_flip"',
            '"id": "route_owner_manifest_restore_storage_flip_removed"',
        ),
    )

    assert summary["checks"]["dependencies"][
        "after_effects_acceptance_requires_restore_manifest_storage_flip_item"
    ] is False
    assert summary["stop_line"]["manifest_flip_dependency_chain_ready"] is False


def test_missing_false_manifest_flip_live_gate_fails_docs_index():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "route_owner_manifest_restore_storage_flip_ready=false",
            "route_owner_manifest_restore_storage_flip_ready=true",
        ),
    )

    assert summary["checks"]["docs"][
        "verification_indexes_restore_manifest_flip_command_and_false_live_gates"
    ] is False
    assert summary["stop_line"]["docs_index_ready"] is False
