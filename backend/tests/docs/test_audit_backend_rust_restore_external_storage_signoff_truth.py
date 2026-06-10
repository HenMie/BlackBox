from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT
    / "scripts"
    / "audit_backend_rust_restore_external_storage_signoff_truth.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_restore_external_storage_signoff_truth",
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
        "storage_artifact_handoff_fixture": (
            REPO_ROOT
            / "backend/tests/fixtures/rust_parity/storage_artifact_handoff_contracts.json"
        ).read_text(),
        "restore_handoff_evidence_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/restore_handoff_evidence.rs"
        ).read_text(),
        "storage_migration_adr": (
            REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
        ).read_text(),
        "route_owner_approval_packet": (
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        "acceptance_audit": (
            REPO_ROOT
            / "scripts/audit_backend_rust_restore_after_effects_rollback_acceptance.py"
        ).read_text(),
        "restore_execution_effects_packet_audit": (
            REPO_ROOT
            / "scripts/audit_backend_rust_restore_execution_effects_packet_truth.py"
        ).read_text(),
        "same_effects_visibility_audit": (
            REPO_ROOT
            / "scripts/audit_backend_rust_restore_same_effects_python_rollback_visibility_truth.py"
        ).read_text(),
        "no_dual_closeout_audit": (
            REPO_ROOT
            / "scripts/audit_backend_rust_restore_no_dual_closeout_after_rollback_truth.py"
        ).read_text(),
        "restore_external_storage_signoff_readiness_rs": (
            REPO_ROOT
            / "rust/crates/api-shell/src/restore_external_storage_signoff_readiness.rs"
        ).read_text(),
        "restore_external_storage_signoff_readiness_probe_rs": (
            REPO_ROOT
            / "rust/crates/api-shell/src/bin/restore_external_storage_signoff_readiness_probe.rs"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
        "external_storage_signoff_summary": None,
        "restore_execution_effects_packet_summary": None,
        "same_effects_visibility_packet_summary": None,
        "no_dual_closeout_observation_summary": None,
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def _common_nonclaims():
    return [
        "It does not prove rollback after Rust restore effects.",
        "It does not prove uploads extraction owner transfer.",
        "It does not prove restore runtime handoff.",
        "It does not prove storage/artifact ownership handoff.",
        "It does not prove broad public /api cutover.",
        "It does not prove Python retirement.",
    ]


def _execution_effects_summary():
    return {
        "stop_line": {
            "official_restore_worker_image_proof_ready": True,
            "rust_restore_execution_effects_packet_ready": True,
        },
        "non_claims": _common_nonclaims(),
    }


def _same_effects_visibility_summary():
    return {
        "stop_line": {
            "official_restore_worker_image_proof_ready": True,
            "rust_restore_execution_effects_packet_ready": True,
            "same_effects_python_rollback_visibility_ready": True,
        },
        "non_claims": _common_nonclaims(),
    }


def _no_dual_closeout_summary():
    return {
        "stop_line": {
            "queue_drain_no_dual_consumer_observation_ready": True,
            "restore_executor_live_handoff_ready": True,
            "same_effects_python_rollback_visibility_ready": True,
            "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": True,
        },
        "non_claims": [
            "It does not prove rollback after Rust restore effects.",
            "It does not prove restore executor live handoff.",
            "It does not prove restore runtime handoff.",
            "It does not prove storage/artifact ownership handoff.",
            "It does not prove broad public /api cutover.",
            "It does not prove Python retirement.",
        ],
    }


def test_restore_external_storage_signoff_shape_ready_but_live_gate_false():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "restore_storage_contract_signoff_gate_ready": True,
        "restore_handoff_signoff_boundary_ready": True,
        "storage_approval_boundary_ready": True,
        "restore_signoff_dependency_chain_ready": True,
        "restore_external_storage_signoff_readiness_ready": True,
        "docs_index_ready": True,
        "restore_external_storage_signoff_truth_ready": True,
    }
    assert summary["restore_external_storage_signoff_gates"] == {
        "restore_external_storage_signoff_truth_ready": True,
        "restore_external_storage_signoff_readiness_ready": True,
        "external_storage_signoff_for_restore_transfer_shape_ready": True,
        "external_storage_signoff_for_restore_transfer_ready": False,
        "external_storage_signoff_verdict_ready": False,
        "partial_restore_signoff_dependency_rows_ready": False,
        "official_restore_worker_image_proof_ready": False,
        "rust_restore_execution_effects_packet_ready": False,
        "same_effects_python_rollback_visibility_ready": False,
        "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": False,
        "route_owner_manifest_restore_storage_flip_ready": False,
        "rollback_after_rust_restore_effects_ready": False,
        "restore_runtime_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "broad_public_api_cutover_ready": False,
        "python_retirement_ready": False,
    }
    assert summary["files"]["restore_external_storage_signoff_readiness_rs"] == (
        "rust/crates/api-shell/src/restore_external_storage_signoff_readiness.rs"
    )
    assert summary["files"]["restore_external_storage_signoff_readiness_probe_rs"] == (
        "rust/crates/api-shell/src/bin/restore_external_storage_signoff_readiness_probe.rs"
    )
    assert summary["restore_external_storage_signoff_readiness"] == {
        "restore_external_storage_signoff_readiness_ready": True,
        "verdict_shape_ready": True,
        "required_fields_ready": True,
        "verdict_validation_ready": True,
        "dependency_rows_ready": True,
        "false_handoff_gates_preserved": True,
        "nonclaims_preserved": True,
        "probe_ready": True,
        "readiness_ref": (
            "rust/crates/api-shell/src/restore_external_storage_signoff_readiness.rs"
        ),
        "probe_ref": (
            "rust/crates/api-shell/src/bin/restore_external_storage_signoff_readiness_probe.rs"
        ),
        "route_owner_manifest_restore_storage_flip_ready": False,
        "rollback_after_rust_restore_effects_ready": False,
        "restore_runtime_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "broad_public_api_cutover_ready": False,
        "python_retirement_ready": False,
        "non_claim": (
            "Restore external storage sign-off readiness is Rust proof-shape "
            "evidence only; it does not prove external approver sign-off, "
            "route-owner manifest storage flip, rollback after Rust restore "
            "effects, restore runtime handoff, storage/artifact handoff, "
            "broad /api, or Python retirement."
        ),
    }
    assert summary["checks"]["restore_external_storage_signoff_readiness"] == (
        summary["restore_external_storage_signoff_readiness"]
    )
    assert "external_storage_approver_identity" in summary["required_signoff_fields"]
    assert "restore_execution_effects_packet_ref" in summary["required_signoff_fields"]
    assert "same_effects_visibility_packet_ref" in summary["required_signoff_fields"]
    assert "no_dual_closeout_observation_ref" in summary["required_signoff_fields"]
    assert "accepted_upload_effect_paths" in summary["required_signoff_fields"]
    assert any(
        "does not prove external approver sign-off" in claim
        for claim in summary["non_claims"]
    )


def test_current_packets_mark_partial_dependency_rows_without_signoff_claim():
    module = _load_module()
    summary = _summary(
        module,
        restore_execution_effects_packet_summary=_execution_effects_summary(),
        same_effects_visibility_packet_summary=_same_effects_visibility_summary(),
        no_dual_closeout_observation_summary=_no_dual_closeout_summary(),
    )

    rows = summary["current_signoff_dependency_rows"]
    assert {key: row["status"] for key, row in rows.items()} == {
        "official_restore_worker_image_proof": "ready",
        "rust_restore_execution_effects_packet": "ready",
        "same_effects_python_rollback_visibility": "ready",
        "no_dual_consumer_or_duplicate_closeout_after_rollback": "ready",
    }
    gates = summary["restore_external_storage_signoff_gates"]
    assert gates["partial_restore_signoff_dependency_rows_ready"] is True
    assert gates["official_restore_worker_image_proof_ready"] is True
    assert gates["rust_restore_execution_effects_packet_ready"] is True
    assert gates["same_effects_python_rollback_visibility_ready"] is True
    assert (
        gates["no_dual_consumer_or_duplicate_closeout_after_rollback_ready"] is True
    )
    assert gates["external_storage_signoff_for_restore_transfer_ready"] is False
    assert gates["external_storage_signoff_verdict_ready"] is False
    assert gates["route_owner_manifest_restore_storage_flip_ready"] is False
    assert gates["rollback_after_rust_restore_effects_ready"] is False
    assert gates["restore_runtime_handoff_ready"] is False
    assert gates["storage_artifact_handoff_ready"] is False
    assert gates["broad_public_api_cutover_ready"] is False
    assert gates["python_retirement_ready"] is False
    assert rows["official_restore_worker_image_proof"]["evidence_scope"].endswith(
        "not repo-target build/registry proof"
    )


def test_current_dependency_without_nonclaims_stays_missing():
    module = _load_module()
    execution_summary = _execution_effects_summary()
    execution_summary["non_claims"] = [
        "It does not prove rollback after Rust restore effects.",
    ]
    summary = _summary(
        module,
        restore_execution_effects_packet_summary=execution_summary,
    )

    rows = summary["current_signoff_dependency_rows"]
    assert rows["official_restore_worker_image_proof"]["status"] == "missing"
    assert rows["rust_restore_execution_effects_packet"]["status"] == "missing"
    assert summary["restore_external_storage_signoff_gates"][
        "partial_restore_signoff_dependency_rows_ready"
    ] is False


def _signoff_summary(*, non_claims: list[str] | None = None, verdict: dict | None = None):
    verdict = verdict or {
        "external_storage_approver_identity": "storage-reviewer",
        "verdict": "approved",
        "verdict_date": "2026-06-02",
        "approved_restore_transfer_boundary": "restore/upload extraction transfer",
        "accepted_restore_artifact_classes": ["restore_artifact"],
        "accepted_upload_effect_paths": ["uploads/images/rust-restored.png"],
        "restore_execution_effects_packet_ref": ".omx/artifacts/restore-execution/summary.json",
        "same_effects_visibility_packet_ref": ".omx/artifacts/restore-visibility/summary.json",
        "no_dual_closeout_observation_ref": ".omx/artifacts/restore-no-dual/summary.json",
        "fallback_reextraction_observed": False,
        "orphan_upload_paths_observed": False,
        "remaining_preconditions": [],
        "route_owner_manifest_restore_storage_flip_ref": ".omx/artifacts/restore-manifest-storage-flip-current/summary.json",
    }
    return {
        "stop_line": {
            "external_storage_signoff_verdict_ready": True,
            "external_storage_signoff_for_restore_transfer_ready": True,
        },
        "signoff_verdict": verdict,
        "non_claims": non_claims
        or [
            "It does not prove route-owner manifest storage flip.",
            "It does not prove restore runtime handoff.",
            "It does not prove storage/artifact ownership handoff.",
            "It does not prove broad public /api cutover.",
            "It does not prove Python retirement.",
        ],
    }


def test_external_signoff_verdict_can_satisfy_signoff_gate_only():
    module = _load_module()
    summary = _summary(module, external_storage_signoff_summary=_signoff_summary())

    assert summary["checks"]["signoff_verdict"] == {
        "external_storage_signoff_for_restore_transfer_ready": True,
        "external_storage_signoff_verdict_ready": True,
        "signoff_verdict_field_shape_ready": True,
        "signoff_verdict_nonclaims_preserved": True,
    }
    assert summary["restore_external_storage_signoff_gates"][
        "external_storage_signoff_for_restore_transfer_ready"
    ] is True
    assert summary["restore_external_storage_signoff_gates"][
        "external_storage_signoff_verdict_ready"
    ] is True
    assert summary["restore_external_storage_signoff_gates"][
        "route_owner_manifest_restore_storage_flip_ready"
    ] is False
    assert summary["restore_external_storage_signoff_gates"][
        "storage_artifact_handoff_ready"
    ] is False
    assert summary["restore_external_storage_signoff_gates"][
        "broad_public_api_cutover_ready"
    ] is False


def test_external_signoff_with_remaining_preconditions_does_not_satisfy_gate():
    module = _load_module()
    verdict = _signoff_summary()["signoff_verdict"]
    verdict["remaining_preconditions"] = ["manifest flip still pending"]
    summary = _summary(
        module,
        external_storage_signoff_summary=_signoff_summary(verdict=verdict),
    )

    assert summary["checks"]["signoff_verdict"][
        "signoff_verdict_field_shape_ready"
    ] is False
    assert summary["restore_external_storage_signoff_gates"][
        "external_storage_signoff_for_restore_transfer_ready"
    ] is False


def test_external_signoff_with_separator_only_material_does_not_satisfy_gate():
    module = _load_module()
    verdict = _signoff_summary()["signoff_verdict"]
    verdict["external_storage_approver_identity"] = " -- :: // __ "
    verdict["verdict_date"] = " -- :: // __ "
    verdict["accepted_upload_effect_paths"] = [" -- :: // __ "]
    verdict["restore_execution_effects_packet_ref"] = " -- :: // __ "
    verdict["same_effects_visibility_packet_ref"] = " -- :: // __ "
    verdict["no_dual_closeout_observation_ref"] = " -- :: // __ "
    verdict["route_owner_manifest_restore_storage_flip_ref"] = " -- :: // __ "

    summary = _summary(
        module,
        external_storage_signoff_summary=_signoff_summary(verdict=verdict),
    )

    assert summary["checks"]["signoff_verdict"][
        "signoff_verdict_field_shape_ready"
    ] is False
    assert summary["checks"]["signoff_verdict"][
        "external_storage_signoff_verdict_ready"
    ] is False
    assert summary["restore_external_storage_signoff_gates"][
        "external_storage_signoff_for_restore_transfer_ready"
    ] is False
    assert summary["restore_external_storage_signoff_gates"][
        "external_storage_signoff_verdict_ready"
    ] is False
    assert summary["restore_external_storage_signoff_gates"][
        "storage_artifact_handoff_ready"
    ] is False


def test_external_signoff_with_material_non_artifact_refs_does_not_satisfy_gate():
    module = _load_module()
    verdict = _signoff_summary()["signoff_verdict"]
    verdict["restore_execution_effects_packet_ref"] = "restore-execution/summary.json"
    verdict["same_effects_visibility_packet_ref"] = "restore-visibility/summary.json"
    verdict["no_dual_closeout_observation_ref"] = "restore-no-dual/summary.json"

    summary = _summary(
        module,
        external_storage_signoff_summary=_signoff_summary(verdict=verdict),
    )

    assert summary["checks"]["signoff_verdict"][
        "signoff_verdict_field_shape_ready"
    ] is False
    assert summary["checks"]["signoff_verdict"][
        "external_storage_signoff_verdict_ready"
    ] is False
    assert summary["restore_external_storage_signoff_gates"][
        "external_storage_signoff_for_restore_transfer_ready"
    ] is False
    assert summary["restore_external_storage_signoff_gates"][
        "external_storage_signoff_verdict_ready"
    ] is False
    assert summary["restore_external_storage_signoff_gates"][
        "storage_artifact_handoff_ready"
    ] is False


def test_external_signoff_without_nonclaims_does_not_satisfy_gate():
    module = _load_module()
    summary = _summary(
        module,
        external_storage_signoff_summary=_signoff_summary(
            non_claims=["Storage handoff is complete."]
        ),
    )

    assert summary["checks"]["signoff_verdict"][
        "signoff_verdict_nonclaims_preserved"
    ] is False
    assert summary["restore_external_storage_signoff_gates"][
        "external_storage_signoff_verdict_ready"
    ] is False


def test_external_signoff_docs_path_route_owner_manifest_ref_fails_gate():
    module = _load_module()
    verdict = _signoff_summary()["signoff_verdict"]
    verdict["route_owner_manifest_restore_storage_flip_ref"] = (
        "docs/backend-rust/route-owner-manifest-v0.md"
    )
    summary = _summary(
        module,
        external_storage_signoff_summary=_signoff_summary(verdict=verdict),
    )

    assert summary["checks"]["signoff_verdict"][
        "signoff_verdict_field_shape_ready"
    ] is False
    assert summary["restore_external_storage_signoff_gates"][
        "external_storage_signoff_verdict_ready"
    ] is False


def test_missing_restore_storage_external_signoff_gate_fails_contract_gate():
    module = _load_module()
    fixture = (
        REPO_ROOT
        / "backend/tests/fixtures/rust_parity/storage_artifact_handoff_contracts.json"
    ).read_text()
    summary = _summary(
        module,
        storage_artifact_handoff_fixture=fixture.replace(
            '"external_storage_signoff_verdict"',
            '"external_storage_signoff_removed"',
        ),
    )

    assert summary["checks"]["restore_contract"][
        "restore_contract_keeps_external_signoff_and_manifest_flip_missing"
    ] is False
    assert summary["stop_line"]["restore_storage_contract_signoff_gate_ready"] is False


def test_missing_restore_handoff_external_signoff_field_fails_handoff_gate():
    module = _load_module()
    source = (
        REPO_ROOT / "rust/crates/api-shell/src/restore_handoff_evidence.rs"
    ).read_text()
    summary = _summary(
        module,
        restore_handoff_evidence_rs=source.replace(
            "external_storage_signoff_evidence",
            "external_storage_signoff_evidence_removed",
        ),
    )

    assert summary["checks"]["restore_handoff"][
        "restore_handoff_packet_requires_external_storage_signoff_before_transfer"
    ] is False
    assert summary["stop_line"]["restore_handoff_signoff_boundary_ready"] is False


def test_missing_storage_adr_restore_exclusion_fails_approval_boundary_gate():
    module = _load_module()
    adr = (REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md").read_text()
    summary = _summary(
        module,
        storage_migration_adr=adr.replace(
            "keep backup/export/restore artifact classes excluded from any current sign-off",
            "restore transfer is sign-off ready",
        ),
    )

    assert summary["checks"]["approval_boundary"][
        "storage_adr_excludes_restore_from_current_signoff_scope"
    ] is False
    assert summary["stop_line"]["storage_approval_boundary_ready"] is False


def test_acceptance_shape_must_require_external_storage_signoff_item():
    module = _load_module()
    acceptance = (
        REPO_ROOT
        / "scripts/audit_backend_rust_restore_after_effects_rollback_acceptance.py"
    ).read_text()
    summary = _summary(
        module,
        acceptance_audit=acceptance.replace(
            '"id": "external_storage_signoff_for_restore_transfer"',
            '"id": "external_storage_signoff_removed"',
        ),
    )

    assert summary["checks"]["acceptance_shape"][
        "after_effects_acceptance_requires_external_storage_signoff_for_restore_transfer"
    ] is False
    assert summary["stop_line"]["restore_signoff_dependency_chain_ready"] is False


def test_missing_restore_execution_effects_packet_dependency_fails_dependency_gate():
    module = _load_module()
    execution = (
        REPO_ROOT
        / "scripts/audit_backend_rust_restore_execution_effects_packet_truth.py"
    ).read_text()
    summary = _summary(
        module,
        restore_execution_effects_packet_audit=execution.replace(
            '"closeout_result"',
            '"closeout_result_removed"',
        ),
    )

    assert summary["checks"]["acceptance_shape"][
        "signoff_shape_depends_on_restore_execution_effects_packet"
    ] is False
    assert summary["stop_line"]["restore_signoff_dependency_chain_ready"] is False


def test_missing_same_effects_visibility_dependency_fails_dependency_gate():
    module = _load_module()
    same_effects = (
        REPO_ROOT
        / "scripts/audit_backend_rust_restore_same_effects_python_rollback_visibility_truth.py"
    ).read_text()
    summary = _summary(
        module,
        same_effects_visibility_audit=same_effects.replace(
            '"orphan_upload_paths_observed"',
            '"orphan_upload_paths_removed"',
        ),
    )

    assert summary["checks"]["acceptance_shape"][
        "signoff_shape_depends_on_same_effects_visibility_packet"
    ] is False
    assert summary["stop_line"]["restore_signoff_dependency_chain_ready"] is False


def test_missing_false_external_signoff_live_gate_fails_docs_index():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "external_storage_signoff_for_restore_transfer_ready=false",
            "external_storage_signoff_for_restore_transfer_ready=true",
        ),
    )

    assert summary["checks"]["docs"][
        "verification_indexes_restore_external_signoff_command_and_false_live_gates"
    ] is False
    assert summary["stop_line"]["docs_index_ready"] is False


def test_readiness_source_must_keep_false_handoff_gates():
    module = _load_module()
    readiness = (
        REPO_ROOT
        / "rust/crates/api-shell/src/restore_external_storage_signoff_readiness.rs"
    ).read_text()
    summary = _summary(
        module,
        restore_external_storage_signoff_readiness_rs=readiness.replace(
            "broad_public_api_cutover_ready: false",
            "broad_public_api_cutover_ready: true",
        ),
    )

    assert summary["checks"]["restore_external_storage_signoff_readiness"][
        "false_handoff_gates_preserved"
    ] is False
    assert summary["restore_external_storage_signoff_readiness"][
        "restore_external_storage_signoff_readiness_ready"
    ] is False
    assert summary["stop_line"][
        "restore_external_storage_signoff_readiness_ready"
    ] is False
    assert summary["stop_line"]["restore_external_storage_signoff_truth_ready"] is False


def test_readiness_source_must_require_material_dependency_row_refs():
    module = _load_module()
    readiness = (
        REPO_ROOT
        / "rust/crates/api-shell/src/restore_external_storage_signoff_readiness.rs"
    ).read_text()
    summary = _summary(
        module,
        restore_external_storage_signoff_readiness_rs=readiness.replace(
            "has_material_evidence(&row.evidence_ref)",
            "has_evidence(&row.evidence_ref)",
            1,
        ),
    )

    assert summary["checks"]["restore_external_storage_signoff_readiness"][
        "dependency_rows_ready"
    ] is False
    assert summary["restore_external_storage_signoff_readiness"][
        "restore_external_storage_signoff_readiness_ready"
    ] is False
    assert summary["stop_line"][
        "restore_external_storage_signoff_readiness_ready"
    ] is False
    assert summary["stop_line"]["restore_external_storage_signoff_truth_ready"] is False


def test_readiness_probe_must_expose_sample_verdict_flag():
    module = _load_module()
    probe = (
        REPO_ROOT
        / "rust/crates/api-shell/src/bin/restore_external_storage_signoff_readiness_probe.rs"
    ).read_text()
    summary = _summary(
        module,
        restore_external_storage_signoff_readiness_probe_rs=probe.replace(
            "--sample-verdict",
            "--external-approval",
        ),
    )

    assert summary["checks"]["restore_external_storage_signoff_readiness"][
        "probe_ready"
    ] is False
    assert summary["restore_external_storage_signoff_readiness"][
        "restore_external_storage_signoff_readiness_ready"
    ] is False
    assert summary["stop_line"][
        "restore_external_storage_signoff_readiness_ready"
    ] is False
