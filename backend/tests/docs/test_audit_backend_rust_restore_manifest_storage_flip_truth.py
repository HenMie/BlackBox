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
        "restore_manifest_storage_flip_readiness_rs": (
            REPO_ROOT
            / "rust/crates/api-shell/src/restore_manifest_storage_flip_readiness.rs"
        ).read_text(),
        "restore_manifest_storage_flip_readiness_probe_rs": (
            REPO_ROOT
            / "rust/crates/api-shell/src/bin/restore_manifest_storage_flip_readiness_probe.rs"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
        "restore_manifest_storage_flip_summary": None,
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


def test_restore_manifest_storage_flip_shape_ready_but_live_gate_false():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "route_owner_manifest_restore_storage_owner_current_truth_ready": True,
        "restore_contract_and_handoff_manifest_flip_gate_ready": True,
        "manifest_flip_dependency_chain_ready": True,
        "restore_manifest_storage_flip_readiness_ready": True,
        "docs_index_ready": True,
        "restore_manifest_storage_flip_truth_ready": True,
    }
    assert summary["restore_manifest_storage_flip_gates"] == {
        "restore_manifest_storage_flip_truth_ready": True,
        "restore_manifest_storage_flip_readiness_ready": True,
        "route_owner_manifest_restore_storage_flip_shape_ready": True,
        "route_owner_manifest_restore_storage_flip_ready": False,
        "external_storage_signoff_for_restore_transfer_ready": False,
        "rollback_after_rust_restore_effects_ready": False,
        "partial_restore_signoff_dependency_rows_ready": False,
        "official_restore_worker_image_proof_ready": False,
        "rust_restore_execution_effects_packet_ready": False,
        "same_effects_python_rollback_visibility_ready": False,
        "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": False,
        "restore_runtime_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "broad_public_api_cutover_ready": False,
        "python_retirement_ready": False,
    }
    assert summary["files"]["restore_manifest_storage_flip_readiness_rs"] == (
        "rust/crates/api-shell/src/restore_manifest_storage_flip_readiness.rs"
    )
    assert summary["files"]["restore_manifest_storage_flip_readiness_probe_rs"] == (
        "rust/crates/api-shell/src/bin/restore_manifest_storage_flip_readiness_probe.rs"
    )
    assert summary["restore_manifest_storage_flip_readiness"] == {
        "restore_manifest_storage_flip_readiness_ready": True,
        "manifest_flip_shape_ready": True,
        "required_fields_ready": True,
        "packet_validation_ready": True,
        "dependency_rows_ready": True,
        "false_handoff_gates_preserved": True,
        "nonclaims_preserved": True,
        "probe_ready": True,
        "readiness_ref": (
            "rust/crates/api-shell/src/restore_manifest_storage_flip_readiness.rs"
        ),
        "probe_ref": (
            "rust/crates/api-shell/src/bin/restore_manifest_storage_flip_readiness_probe.rs"
        ),
        "route_owner_manifest_restore_storage_flip_ready": False,
        "external_storage_signoff_for_restore_transfer_ready": False,
        "rollback_after_rust_restore_effects_ready": False,
        "restore_runtime_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "broad_public_api_cutover_ready": False,
        "python_retirement_ready": False,
        "non_claim": (
            "Restore route-owner manifest storage-flip readiness is Rust "
            "proof-shape evidence only; it does not prove route-owner "
            "manifest storage flip, external storage sign-off, rollback after "
            "Rust restore effects, restore runtime handoff, storage/artifact "
            "handoff, broad /api, or Python retirement."
        ),
    }
    assert summary["checks"]["restore_manifest_storage_flip_readiness"] == (
        summary["restore_manifest_storage_flip_readiness"]
    )
    assert "storage_artifact_owner" in summary["required_manifest_flip_fields"]
    assert "restore_execution_effects_packet_ref" in summary["required_manifest_flip_fields"]
    assert "same_effects_visibility_packet_ref" in summary["required_manifest_flip_fields"]
    assert "no_dual_closeout_observation_ref" in summary["required_manifest_flip_fields"]
    assert "accepted_upload_effect_paths" in summary["required_manifest_flip_fields"]
    assert any(
        "does not prove route-owner manifest storage flip" in claim
        for claim in summary["non_claims"]
    )


def test_current_packets_mark_partial_dependency_rows_without_manifest_claim():
    module = _load_module()
    summary = _summary(
        module,
        restore_execution_effects_packet_summary=_execution_effects_summary(),
        same_effects_visibility_packet_summary=_same_effects_visibility_summary(),
        no_dual_closeout_observation_summary=_no_dual_closeout_summary(),
    )

    rows = summary["current_manifest_dependency_rows"]
    assert {key: row["status"] for key, row in rows.items()} == {
        "official_restore_worker_image_proof": "ready",
        "rust_restore_execution_effects_packet": "ready",
        "same_effects_python_rollback_visibility": "ready",
        "no_dual_consumer_or_duplicate_closeout_after_rollback": "ready",
    }
    gates = summary["restore_manifest_storage_flip_gates"]
    assert gates["partial_restore_signoff_dependency_rows_ready"] is True
    assert gates["official_restore_worker_image_proof_ready"] is True
    assert gates["rust_restore_execution_effects_packet_ready"] is True
    assert gates["same_effects_python_rollback_visibility_ready"] is True
    assert (
        gates["no_dual_consumer_or_duplicate_closeout_after_rollback_ready"] is True
    )
    assert gates["route_owner_manifest_restore_storage_flip_ready"] is False
    assert gates["external_storage_signoff_for_restore_transfer_ready"] is False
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

    rows = summary["current_manifest_dependency_rows"]
    assert rows["official_restore_worker_image_proof"]["status"] == "missing"
    assert rows["rust_restore_execution_effects_packet"]["status"] == "missing"
    assert summary["restore_manifest_storage_flip_gates"][
        "partial_restore_signoff_dependency_rows_ready"
    ] is False


def _manifest_flip_summary(
    *,
    non_claims: list[str] | None = None,
    stop_line: dict | None = None,
    packet: dict | None = None,
):
    stop_line = stop_line or {
        "route_owner_manifest_restore_storage_flip_ready": True,
        "external_storage_signoff_for_restore_transfer_ready": True,
        "rollback_after_rust_restore_effects_ready": True,
        "rust_restore_execution_effects_packet_ready": True,
        "same_effects_python_rollback_visibility_ready": True,
        "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": True,
    }
    packet = packet or {
        "route_family": "/api/v1/data restore trigger (`POST /restore`)",
        "traffic_owner": "hybrid (gateway exact-match → Rust)",
        "db_write_owner": "hybrid (Rust restore-start AsyncJob creation)",
        "job_emitter_owner": "Rust",
        "scheduler_owner": "Python",
        "storage_artifact_owner": "Rust",
        "rollback_target": "Python",
        "accepted_evidence_refs": {
            "rust_restore_execution_effects_packet": ".omx/artifacts/restore-execution/summary.json",
            "same_effects_python_rollback_visibility": ".omx/artifacts/restore-visibility/summary.json",
            "no_dual_consumer_or_duplicate_closeout_after_rollback": ".omx/artifacts/restore-no-dual/summary.json",
            "external_storage_signoff_for_restore_transfer": ".omx/artifacts/restore-signoff/summary.json",
        },
        "restore_execution_effects_packet_ref": ".omx/artifacts/restore-execution/summary.json",
        "same_effects_visibility_packet_ref": ".omx/artifacts/restore-visibility/summary.json",
        "no_dual_closeout_observation_ref": ".omx/artifacts/restore-no-dual/summary.json",
        "accepted_upload_effect_paths": ["uploads/images/rust-restored.png"],
        "fallback_reextraction_observed": False,
        "orphan_upload_paths_observed": False,
        "approval_ref": ".omx/artifacts/restore-signoff/summary.json",
        "audit_command": (
            "python3 scripts/audit_backend_rust_restore_manifest_storage_flip_truth.py "
            "--artifacts-dir .omx/artifacts/restore-manifest-storage-flip-truth-audit"
        ),
        "stop_line": {
            "route_owner_manifest_restore_storage_flip_ready": True,
        },
    }
    return {
        "stop_line": stop_line,
        "manifest_flip_packet": packet,
        "non_claims": non_claims
        or [
            "It does not prove restore runtime handoff.",
            "It does not prove storage/artifact ownership handoff.",
            "It does not prove broad public /api cutover.",
            "It does not prove Python retirement.",
        ],
    }


def test_manifest_flip_evidence_can_satisfy_manifest_gate_only():
    module = _load_module()
    summary = _summary(
        module,
        restore_manifest_storage_flip_summary=_manifest_flip_summary(),
    )

    assert summary["checks"]["manifest_flip_evidence"] == {
        "route_owner_manifest_restore_storage_flip_ready": True,
        "external_storage_signoff_for_restore_transfer_ready": True,
        "rollback_after_rust_restore_effects_ready": True,
        "manifest_flip_dependency_acceptance_ready": True,
        "manifest_flip_field_shape_ready": True,
        "manifest_flip_nonclaims_preserved": True,
    }
    assert summary["restore_manifest_storage_flip_gates"][
        "route_owner_manifest_restore_storage_flip_ready"
    ] is True
    assert summary["restore_manifest_storage_flip_gates"][
        "external_storage_signoff_for_restore_transfer_ready"
    ] is True
    assert summary["restore_manifest_storage_flip_gates"][
        "rollback_after_rust_restore_effects_ready"
    ] is True
    assert summary["restore_manifest_storage_flip_gates"][
        "storage_artifact_handoff_ready"
    ] is False
    assert summary["restore_manifest_storage_flip_gates"][
        "broad_public_api_cutover_ready"
    ] is False
    assert summary["restore_manifest_storage_flip_gates"][
        "python_retirement_ready"
    ] is False


def test_manifest_flip_without_external_signoff_dependency_does_not_satisfy_gate():
    module = _load_module()
    stop_line = _manifest_flip_summary()["stop_line"]
    stop_line["external_storage_signoff_for_restore_transfer_ready"] = False
    summary = _summary(
        module,
        restore_manifest_storage_flip_summary=_manifest_flip_summary(
            stop_line=stop_line,
        ),
    )

    assert summary["checks"]["manifest_flip_evidence"][
        "manifest_flip_dependency_acceptance_ready"
    ] is False
    assert summary["restore_manifest_storage_flip_gates"][
        "route_owner_manifest_restore_storage_flip_ready"
    ] is False


def test_manifest_flip_without_downstream_nonclaims_does_not_satisfy_gate():
    module = _load_module()
    summary = _summary(
        module,
        restore_manifest_storage_flip_summary=_manifest_flip_summary(
            non_claims=["Manifest flip proves storage handoff."]
        ),
    )

    assert summary["checks"]["manifest_flip_evidence"][
        "manifest_flip_nonclaims_preserved"
    ] is False
    assert summary["restore_manifest_storage_flip_gates"][
        "route_owner_manifest_restore_storage_flip_ready"
    ] is False


def test_manifest_flip_packet_must_flip_storage_owner_to_rust():
    module = _load_module()
    packet = _manifest_flip_summary()["manifest_flip_packet"]
    packet["storage_artifact_owner"] = "Python"
    summary = _summary(
        module,
        restore_manifest_storage_flip_summary=_manifest_flip_summary(packet=packet),
    )

    assert summary["checks"]["manifest_flip_evidence"][
        "manifest_flip_field_shape_ready"
    ] is False
    assert summary["restore_manifest_storage_flip_gates"][
        "route_owner_manifest_restore_storage_flip_ready"
    ] is False


def test_manifest_flip_packet_rejects_separator_only_identity_material():
    module = _load_module()
    packet = _manifest_flip_summary()["manifest_flip_packet"]
    packet["traffic_owner"] = ":::"
    packet["db_write_owner"] = "---"
    packet["job_emitter_owner"] = "///"
    packet["scheduler_owner"] = "..."
    packet["accepted_evidence_refs"] = {
        "rust_restore_execution_effects_packet": "::",
        "same_effects_python_rollback_visibility": "--",
        "no_dual_consumer_or_duplicate_closeout_after_rollback": "//",
        "external_storage_signoff_for_restore_transfer": "__",
    }
    packet["restore_execution_effects_packet_ref"] = "::"
    packet["same_effects_visibility_packet_ref"] = "--"
    packet["no_dual_closeout_observation_ref"] = "//"
    packet["accepted_upload_effect_paths"] = ["..."]
    packet["approval_ref"] = "__"

    summary = _summary(
        module,
        restore_manifest_storage_flip_summary=_manifest_flip_summary(packet=packet),
    )

    assert summary["checks"]["manifest_flip_evidence"][
        "manifest_flip_field_shape_ready"
    ] is False
    assert summary["checks"]["manifest_flip_evidence"][
        "route_owner_manifest_restore_storage_flip_ready"
    ] is False
    assert summary["restore_manifest_storage_flip_gates"][
        "route_owner_manifest_restore_storage_flip_ready"
    ] is False
    assert summary["restore_manifest_storage_flip_gates"][
        "storage_artifact_handoff_ready"
    ] is False
    assert summary["restore_manifest_storage_flip_gates"][
        "python_retirement_ready"
    ] is False


def test_manifest_flip_packet_rejects_material_non_artifact_refs():
    module = _load_module()
    packet = _manifest_flip_summary()["manifest_flip_packet"]
    packet["accepted_evidence_refs"] = {
        "rust_restore_execution_effects_packet": "restore-execution/summary.json",
        "same_effects_python_rollback_visibility": "restore-visibility/summary.json",
        "no_dual_consumer_or_duplicate_closeout_after_rollback": "restore-no-dual/summary.json",
        "external_storage_signoff_for_restore_transfer": "restore-signoff/summary.json",
    }
    packet["restore_execution_effects_packet_ref"] = "restore-execution/summary.json"
    packet["same_effects_visibility_packet_ref"] = "restore-visibility/summary.json"
    packet["no_dual_closeout_observation_ref"] = "restore-no-dual/summary.json"
    packet["approval_ref"] = "restore-signoff/summary.json"

    summary = _summary(
        module,
        restore_manifest_storage_flip_summary=_manifest_flip_summary(packet=packet),
    )

    assert summary["checks"]["manifest_flip_evidence"][
        "manifest_flip_field_shape_ready"
    ] is False
    assert summary["checks"]["manifest_flip_evidence"][
        "route_owner_manifest_restore_storage_flip_ready"
    ] is False
    assert summary["restore_manifest_storage_flip_gates"][
        "route_owner_manifest_restore_storage_flip_ready"
    ] is False
    assert summary["restore_manifest_storage_flip_gates"][
        "storage_artifact_handoff_ready"
    ] is False
    assert summary["restore_manifest_storage_flip_gates"][
        "python_retirement_ready"
    ] is False


def test_manifest_restore_trigger_storage_owner_flip_fails_current_truth_gate():
    module = _load_module()
    manifest = (REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md").read_text()
    summary = _summary(
        module,
        route_owner_manifest=manifest.replace(
            "| `/api/v1/data` restore trigger (`POST /restore`) | Rust-owned route-family (exact restore trigger exception -> Rust; no mounted Python restore public ingress rollback target) | production | Rust for restore-start AsyncJob creation at public ingress; Python owns restore runtime/import closeout below ingress | Rust emits Python restore_user_task | Python | Python | No mounted Python POST /api/v1/data/restore rollback target; restore reviewed Python route mount or approved restore ingress service before rollback; restore_user_task remains residual runtime service |",
            "| `/api/v1/data` restore trigger (`POST /restore`) | Rust-owned route-family (exact restore trigger exception -> Rust; no mounted Python restore public ingress rollback target) | production | Rust for restore-start AsyncJob creation at public ingress | Rust emits Python restore_user_task | Python | Rust | No mounted Python POST /api/v1/data/restore rollback target; restore reviewed Python route mount or approved restore ingress service before rollback; restore_user_task remains residual runtime service |",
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


def test_readiness_source_must_keep_false_handoff_gates():
    module = _load_module()
    readiness = (
        REPO_ROOT
        / "rust/crates/api-shell/src/restore_manifest_storage_flip_readiness.rs"
    ).read_text()
    summary = _summary(
        module,
        restore_manifest_storage_flip_readiness_rs=readiness.replace(
            "broad_public_api_cutover_ready: false",
            "broad_public_api_cutover_ready: true",
        ),
    )

    assert summary["checks"]["restore_manifest_storage_flip_readiness"][
        "false_handoff_gates_preserved"
    ] is False
    assert summary["restore_manifest_storage_flip_readiness"][
        "restore_manifest_storage_flip_readiness_ready"
    ] is False
    assert summary["stop_line"][
        "restore_manifest_storage_flip_readiness_ready"
    ] is False
    assert summary["stop_line"]["restore_manifest_storage_flip_truth_ready"] is False


def test_readiness_source_must_require_material_manifest_evidence():
    module = _load_module()
    readiness = (
        REPO_ROOT
        / "rust/crates/api-shell/src/restore_manifest_storage_flip_readiness.rs"
    ).read_text()
    summary = _summary(
        module,
        restore_manifest_storage_flip_readiness_rs=readiness.replace(
            "has_material_evidence(&row.evidence_ref)",
            "has_evidence(&row.evidence_ref)",
            1,
        ),
    )

    assert summary["checks"]["restore_manifest_storage_flip_readiness"][
        "packet_validation_ready"
    ] is False
    assert summary["restore_manifest_storage_flip_readiness"][
        "restore_manifest_storage_flip_readiness_ready"
    ] is False
    assert summary["stop_line"][
        "restore_manifest_storage_flip_readiness_ready"
    ] is False
    assert summary["stop_line"]["restore_manifest_storage_flip_truth_ready"] is False


def test_readiness_source_must_shape_check_rollback_after_effects_ref():
    module = _load_module()
    readiness = (
        REPO_ROOT
        / "rust/crates/api-shell/src/restore_manifest_storage_flip_readiness.rs"
    ).read_text()
    summary = _summary(
        module,
        restore_manifest_storage_flip_readiness_rs=readiness.replace(
            "restore_artifact_summary_ref_shape_ready(rollback_after_rust_restore_effects_ref)",
            "has_material_evidence(rollback_after_rust_restore_effects_ref)",
            1,
        ),
    )

    assert summary["checks"]["restore_manifest_storage_flip_readiness"][
        "packet_validation_ready"
    ] is False
    assert summary["restore_manifest_storage_flip_readiness"][
        "restore_manifest_storage_flip_readiness_ready"
    ] is False
    assert summary["stop_line"][
        "restore_manifest_storage_flip_readiness_ready"
    ] is False
    assert summary["stop_line"]["restore_manifest_storage_flip_truth_ready"] is False


def test_readiness_probe_must_expose_sample_accepted_packet_flag():
    module = _load_module()
    probe = (
        REPO_ROOT
        / "rust/crates/api-shell/src/bin/restore_manifest_storage_flip_readiness_probe.rs"
    ).read_text()
    summary = _summary(
        module,
        restore_manifest_storage_flip_readiness_probe_rs=probe.replace(
            "--sample-accepted-packet",
            "--sample-manifest-packet",
        ),
    )

    assert summary["checks"]["restore_manifest_storage_flip_readiness"][
        "probe_ready"
    ] is False
    assert summary["restore_manifest_storage_flip_readiness"][
        "restore_manifest_storage_flip_readiness_ready"
    ] is False
    assert summary["stop_line"][
        "restore_manifest_storage_flip_readiness_ready"
    ] is False
