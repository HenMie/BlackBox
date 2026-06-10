from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT
    / "scripts"
    / "audit_backend_rust_restore_after_effects_rollback_acceptance.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_restore_after_effects_rollback_acceptance",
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
        "restore_handoff_evidence_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/restore_handoff_evidence.rs"
        ).read_text(),
        "restore_worker_repo_target_runner": (
            REPO_ROOT / "scripts/run_backend_rust_restore_worker_repo_target_probe.py"
        ).read_text(),
        "restore_rollback_policy_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_restore_rollback_policy_truth.py"
        ).read_text(),
        "restore_stage_swap_parity_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_restore_stage_swap_parity_truth.py"
        ).read_text(),
        "restore_closeout_parity_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_restore_closeout_plan_parity_truth.py"
        ).read_text(),
        "restore_after_effects_acceptance_readiness_rs": (
            REPO_ROOT
            / "rust/crates/api-shell/src/restore_after_effects_acceptance_readiness.rs"
        ).read_text(),
        "restore_after_effects_acceptance_readiness_probe_rs": (
            REPO_ROOT
            / "rust/crates/api-shell/src/bin/restore_after_effects_acceptance_readiness_probe.rs"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def _common_nonclaims():
    return [
        "It does not prove rollback after Rust restore effects.",
        "It does not prove uploads extraction owner transfer.",
        "It does not prove restore runtime handoff.",
        "It does not prove storage/artifact ownership handoff.",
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
            "It does not prove restore runtime handoff.",
            "It does not prove storage/artifact ownership handoff.",
            "It does not prove Python retirement.",
        ],
    }


def test_restore_after_effects_acceptance_shape_ready_but_live_gates_false():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "restore_handoff_evaluator_requires_after_effects_acceptance": True,
        "restore_prerequisite_proof_surfaces_ready": True,
        "restore_after_effects_required_proof_shape_ready": True,
        "restore_after_effects_proof_shape_audit_coverage_ready": True,
        "restore_after_effects_acceptance_readiness_ready": True,
        "docs_index_ready": True,
        "restore_after_effects_rollback_acceptance_shape_ready": True,
    }
    assert summary["restore_after_effects_gates"] == {
        "restore_after_effects_rollback_acceptance_shape_ready": True,
        "proof_shape_audit_coverage_ready": True,
        "official_restore_worker_image_proof_ready": False,
        "rust_restore_execution_effects_packet_ready": False,
        "same_effects_python_rollback_visibility_ready": False,
        "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": False,
        "external_storage_signoff_for_restore_transfer_ready": False,
        "route_owner_manifest_restore_storage_flip_ready": False,
        "rollback_after_rust_restore_effects_ready": False,
        "uploads_extraction_owner_transfer_ready": False,
        "restore_runtime_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "broad_public_api_cutover_ready": False,
        "python_retirement_ready": False,
    }
    assert summary["files"]["restore_after_effects_acceptance_readiness_rs"] == (
        "rust/crates/api-shell/src/restore_after_effects_acceptance_readiness.rs"
    )
    assert summary["files"]["restore_after_effects_acceptance_readiness_probe_rs"] == (
        "rust/crates/api-shell/src/bin/restore_after_effects_acceptance_readiness_probe.rs"
    )
    assert summary["restore_after_effects_acceptance_readiness"] == {
        "restore_after_effects_acceptance_readiness_ready": True,
        "proof_row_shape_ready": True,
        "required_rows_ready": True,
        "false_handoff_gates_preserved": True,
        "nonclaims_preserved": True,
        "probe_ready": True,
        "readiness_ref": (
            "rust/crates/api-shell/src/restore_after_effects_acceptance_readiness.rs"
        ),
        "probe_ref": (
            "rust/crates/api-shell/src/bin/restore_after_effects_acceptance_readiness_probe.rs"
        ),
        "rollback_after_rust_restore_effects_ready": False,
        "uploads_extraction_owner_transfer_ready": False,
        "restore_runtime_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "broad_public_api_cutover_ready": False,
        "python_retirement_ready": False,
        "non_claim": (
            "Restore after-effects acceptance readiness is Rust proof-shape "
            "evidence only; it does not prove rollback after Rust restore "
            "effects, uploads extraction owner transfer, restore runtime handoff, "
            "storage/artifact handoff, broad /api, or Python retirement."
        ),
    }
    assert summary["checks"]["restore_after_effects_acceptance_readiness"] == (
        summary["restore_after_effects_acceptance_readiness"]
    )
    assert [(item["id"], item["status"]) for item in summary["required_proof_shape"]] == [
        ("official_restore_worker_image_proof", "missing"),
        ("rust_restore_execution_effects_packet", "missing"),
        ("same_effects_python_rollback_visibility", "missing"),
        ("no_dual_consumer_or_duplicate_closeout_after_rollback", "missing"),
        ("external_storage_signoff_for_restore_transfer", "missing"),
        ("route_owner_manifest_restore_storage_flip", "missing"),
    ]
    assert {
        row["id"]: row["proof_shape_audit_indexed"]
        for row in summary["checks"]["proof_shape_audit_coverage"]
    } == {
        "official_restore_worker_image_proof": True,
        "rust_restore_execution_effects_packet": True,
        "same_effects_python_rollback_visibility": True,
        "no_dual_consumer_or_duplicate_closeout_after_rollback": True,
        "external_storage_signoff_for_restore_transfer": True,
        "route_owner_manifest_restore_storage_flip": True,
    }
    assert all(
        row["live_evidence_ready"] is False
        for row in summary["checks"]["proof_shape_audit_coverage"]
    )
    assert any(
        "indexes the required proof-shape audits/tests" in claim
        for claim in summary["non_claims"]
    )
    assert any(
        "does not prove rollback after Rust restore effects" in claim
        for claim in summary["non_claims"]
    )
    assert any(
        "proof-shape evidence only" in claim for claim in summary["non_claims"]
    )
    assert "proof-shape evidence only" in summary["conclusion"]
    assert "remain false" in summary["conclusion"]


def test_missing_restore_after_effects_field_fails_evaluator_gate():
    module = _load_module()
    restore_handoff = (
        REPO_ROOT / "rust/crates/api-shell/src/restore_handoff_evidence.rs"
    ).read_text()
    summary = _summary(
        module,
        restore_handoff_evidence_rs=restore_handoff.replace(
            "rollback_after_rust_restore_effects_evidence",
            "rollback_effects_evidence_removed",
        ),
    )

    assert summary["checks"]["restore_handoff_evaluator"][
        "restore_handoff_evaluator_requires_after_effects_and_upload_owner_evidence"
    ] is False
    assert summary["stop_line"][
        "restore_handoff_evaluator_requires_after_effects_acceptance"
    ] is False
    assert summary["stop_line"][
        "restore_after_effects_rollback_acceptance_shape_ready"
    ] is False


def test_missing_official_image_runner_gate_fails_prerequisite_surface():
    module = _load_module()
    runner = (
        REPO_ROOT / "scripts/run_backend_rust_restore_worker_repo_target_probe.py"
    ).read_text()
    summary = _summary(
        module,
        restore_worker_repo_target_runner=runner.replace(
            "official_restore_worker_image_proof_ready",
            "image_proof_ready",
        ),
    )

    assert summary["checks"]["prerequisite_proof_surfaces"][
        "repo_target_runner_can_close_official_restore_worker_image_proof_only"
    ] is False
    assert summary["stop_line"]["restore_prerequisite_proof_surfaces_ready"] is False


def test_missing_stage_swap_upload_transfer_boundary_fails_prerequisite_surface():
    module = _load_module()
    stage_swap = (
        REPO_ROOT / "scripts/audit_backend_rust_restore_stage_swap_parity_truth.py"
    ).read_text()
    summary = _summary(
        module,
        restore_stage_swap_parity_audit=stage_swap.replace(
            "uploads_extraction_owner_transfer_ready",
            "uploads_transfer_ready",
        ),
    )

    assert summary["checks"]["prerequisite_proof_surfaces"][
        "stage_swap_audit_keeps_upload_transfer_false_until_live_handoff"
    ] is False
    assert summary["stop_line"]["restore_prerequisite_proof_surfaces_ready"] is False


def test_docs_missing_command_fails_docs_index():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "audit_backend_rust_restore_after_effects_rollback_acceptance.py",
            "restore_after_effects_command_removed.py",
        ),
    )

    assert summary["checks"]["docs"][
        "verification_indexes_restore_after_effects_command_and_missing_items"
    ] is False
    assert summary["stop_line"]["docs_index_ready"] is False


def test_restore_after_effects_acceptance_readiness_rejects_handoff_overclaim():
    module = _load_module()
    readiness = (
        REPO_ROOT
        / "rust/crates/api-shell/src/restore_after_effects_acceptance_readiness.rs"
    ).read_text()
    summary = _summary(
        module,
        restore_after_effects_acceptance_readiness_rs=readiness.replace(
            "rollback_after_rust_restore_effects_ready: false",
            "rollback_after_rust_restore_effects_ready: true",
            1,
        ),
    )

    readiness_summary = summary["restore_after_effects_acceptance_readiness"]
    assert readiness_summary["false_handoff_gates_preserved"] is False
    assert (
        readiness_summary["restore_after_effects_acceptance_readiness_ready"]
        is False
    )
    assert readiness_summary["rollback_after_rust_restore_effects_ready"] is False
    assert readiness_summary["storage_artifact_handoff_ready"] is False
    assert readiness_summary["python_retirement_ready"] is False
    assert (
        summary["stop_line"]["restore_after_effects_acceptance_readiness_ready"]
        is False
    )
    assert (
        summary["stop_line"]["restore_after_effects_rollback_acceptance_shape_ready"]
        is False
    )


def test_restore_after_effects_readiness_source_must_require_material_proof_refs():
    module = _load_module()
    readiness = (
        REPO_ROOT
        / "rust/crates/api-shell/src/restore_after_effects_acceptance_readiness.rs"
    ).read_text()
    summary = _summary(
        module,
        restore_after_effects_acceptance_readiness_rs=readiness.replace(
            "has_material_evidence(&row.evidence_ref)",
            "has_evidence(&row.evidence_ref)",
            1,
        ),
    )

    readiness_summary = summary["restore_after_effects_acceptance_readiness"]
    assert readiness_summary["required_rows_ready"] is False
    assert (
        readiness_summary["restore_after_effects_acceptance_readiness_ready"]
        is False
    )
    assert (
        summary["stop_line"]["restore_after_effects_acceptance_readiness_ready"]
        is False
    )
    assert (
        summary["stop_line"]["restore_after_effects_rollback_acceptance_shape_ready"]
        is False
    )


def test_restore_after_effects_acceptance_readiness_rejects_missing_probe_gate():
    module = _load_module()
    probe = (
        REPO_ROOT
        / "rust/crates/api-shell/src/bin/restore_after_effects_acceptance_readiness_probe.rs"
    ).read_text()
    summary = _summary(
        module,
        restore_after_effects_acceptance_readiness_probe_rs=probe.replace(
            "sample_all_rows_ready_stays_below_live_handoff_and_retirement",
            "sample_all_rows_ready",
            1,
        ),
    )

    readiness_summary = summary["restore_after_effects_acceptance_readiness"]
    assert readiness_summary["probe_ready"] is False
    assert (
        readiness_summary["restore_after_effects_acceptance_readiness_ready"]
        is False
    )
    assert readiness_summary["storage_artifact_handoff_ready"] is False
    assert readiness_summary["python_retirement_ready"] is False
    assert (
        summary["stop_line"]["restore_after_effects_acceptance_readiness_ready"]
        is False
    )
    assert (
        summary["stop_line"]["restore_after_effects_rollback_acceptance_shape_ready"]
        is False
    )


def test_required_proof_shape_statuses_must_stay_missing_until_live_evidence():
    module = _load_module()
    proof_shape = module.required_proof_shape()

    assert all(item["status"] == "missing" for item in proof_shape)
    assert all(item["status_kind"] == "live_evidence" for item in proof_shape)
    assert all(item["proof_shape_audit_status"] == "indexed" for item in proof_shape)
    assert {item["id"] for item in proof_shape} == {
        "official_restore_worker_image_proof",
        "rust_restore_execution_effects_packet",
        "same_effects_python_rollback_visibility",
        "no_dual_consumer_or_duplicate_closeout_after_rollback",
        "external_storage_signoff_for_restore_transfer",
        "route_owner_manifest_restore_storage_flip",
    }


def test_current_packets_mark_partial_rows_ready_without_final_gate_claims():
    module = _load_module()
    summary = _summary(
        module,
        restore_execution_effects_packet_summary=_execution_effects_summary(),
        same_effects_visibility_packet_summary=_same_effects_visibility_summary(),
        no_dual_closeout_observation_summary=_no_dual_closeout_summary(),
    )

    statuses = {item["id"]: item["status"] for item in summary["required_proof_shape"]}
    assert statuses == {
        "official_restore_worker_image_proof": "ready",
        "rust_restore_execution_effects_packet": "ready",
        "same_effects_python_rollback_visibility": "ready",
        "no_dual_consumer_or_duplicate_closeout_after_rollback": "ready",
        "external_storage_signoff_for_restore_transfer": "missing",
        "route_owner_manifest_restore_storage_flip": "missing",
    }
    gates = summary["restore_after_effects_gates"]
    assert gates["official_restore_worker_image_proof_ready"] is True
    assert gates["rust_restore_execution_effects_packet_ready"] is True
    assert gates["same_effects_python_rollback_visibility_ready"] is True
    assert (
        gates["no_dual_consumer_or_duplicate_closeout_after_rollback_ready"] is True
    )
    assert gates["external_storage_signoff_for_restore_transfer_ready"] is False
    assert gates["route_owner_manifest_restore_storage_flip_ready"] is False
    assert gates["rollback_after_rust_restore_effects_ready"] is False
    assert gates["uploads_extraction_owner_transfer_ready"] is False
    assert gates["restore_runtime_handoff_ready"] is False
    assert gates["storage_artifact_handoff_ready"] is False
    assert gates["broad_public_api_cutover_ready"] is False
    assert gates["python_retirement_ready"] is False
    assert summary["stop_line"][
        "restore_after_effects_rollback_acceptance_shape_ready"
    ] is True
    assert summary["current_proof_evidence"]["official_restore_worker_image_proof"][
        "evidence_scope"
    ].endswith("not repo-target build/registry proof")
    assert all(
        row["live_evidence_ready"] is (statuses[row["id"]] == "ready")
        for row in summary["checks"]["proof_shape_audit_coverage"]
    )


def test_current_packet_without_nonclaims_does_not_mark_row_ready():
    module = _load_module()
    execution_summary = _execution_effects_summary()
    execution_summary["non_claims"] = [
        "It does not prove rollback after Rust restore effects.",
    ]

    summary = _summary(
        module,
        restore_execution_effects_packet_summary=execution_summary,
    )

    statuses = {item["id"]: item["status"] for item in summary["required_proof_shape"]}
    assert statuses["official_restore_worker_image_proof"] == "missing"
    assert statuses["rust_restore_execution_effects_packet"] == "missing"
    assert summary["restore_after_effects_gates"][
        "official_restore_worker_image_proof_ready"
    ] is False
    assert summary["restore_after_effects_gates"][
        "rust_restore_execution_effects_packet_ready"
    ] is False


def test_proof_shape_audit_coverage_indexes_each_required_live_gate():
    module = _load_module()
    coverage = module.audit_proof_shape_audit_coverage()

    assert [row["id"] for row in coverage] == [
        "official_restore_worker_image_proof",
        "rust_restore_execution_effects_packet",
        "same_effects_python_rollback_visibility",
        "no_dual_consumer_or_duplicate_closeout_after_rollback",
        "external_storage_signoff_for_restore_transfer",
        "route_owner_manifest_restore_storage_flip",
    ]
    assert all(row["audit_script_exists"] for row in coverage)
    assert all(row["test_file_exists"] for row in coverage)
    assert all(row["audit_indexes_required_id"] for row in coverage)
    assert all(row["audit_indexes_truth_ready_key"] for row in coverage)
    assert all(row["audit_indexes_shape_ready_key"] for row in coverage)
    assert all(row["audit_indexes_required_dependency_terms"] for row in coverage)
    assert all(row["audit_indexes_live_ready_false"] for row in coverage)
    assert all(row["test_indexes_truth_ready_key"] for row in coverage)
    assert all(row["proof_shape_audit_indexed"] for row in coverage)
    assert all(row["live_evidence_ready"] is False for row in coverage)


def test_proof_shape_audit_coverage_fails_when_dependency_terms_are_missing():
    module = _load_module()
    original = module.PROOF_SHAPE_AUDITS
    try:
        module.PROOF_SHAPE_AUDITS = [
            {
                **original[4],
                "required_source_terms": ["missing_dependency_term_for_test"],
            }
        ]
        coverage = module.audit_proof_shape_audit_coverage()
    finally:
        module.PROOF_SHAPE_AUDITS = original

    assert len(coverage) == 1
    assert coverage[0]["id"] == "external_storage_signoff_for_restore_transfer"
    assert coverage[0]["audit_indexes_required_dependency_terms"] is False
    assert coverage[0]["proof_shape_audit_indexed"] is False
