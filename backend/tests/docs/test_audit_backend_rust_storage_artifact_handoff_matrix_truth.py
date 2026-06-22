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
        "storage_handoff_current_probe_rs": (
            REPO_ROOT
            / "rust/crates/api-shell/src/bin/storage_artifact_handoff_current_summary_probe.rs"
        ).read_text(),
        "app_rs": (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text(),
        "lib_rs": (REPO_ROOT / "rust/crates/api-shell/src/lib.rs").read_text(),
        "phase5_blockers": (
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        "route_owner_manifest": (
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        "phase_e_plan": module._read_optional(
            REPO_ROOT / ".omx/plans/phase-e-storage-artifact-handoff-20260411.md"
        ),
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
        "storage_artifact_handoff_summary": None,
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
        "It does not prove Python retirement.",
    ]


def _execution_effects_summary():
    return {
        "stop_line": {"rust_restore_execution_effects_packet_ready": True},
        "non_claims": _common_nonclaims(),
    }


def _same_effects_visibility_summary():
    return {
        "stop_line": {"same_effects_python_rollback_visibility_ready": True},
        "non_claims": _common_nonclaims(),
    }


def _no_dual_closeout_summary():
    return {
        "stop_line": {
            "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": True,
        },
        "non_claims": [
            "It does not prove rollback after Rust restore effects.",
            "It does not prove restore runtime handoff.",
            "It does not prove storage/artifact ownership handoff.",
            "It does not prove Python retirement.",
        ],
    }


def test_repo_storage_artifact_handoff_matrix_truth_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "storage_artifact_handoff_contract_catalog_ready": True,
        "storage_artifact_handoff_current_rust_binding_ready": True,
        "rust_parity_surface_ready": True,
        "storage_truth_documents_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "storage_artifact_handoff_matrix_truth_ready": True,
    }
    assert summary["files"]["storage_handoff_current_probe_rs"] == (
        "rust/crates/api-shell/src/bin/"
        "storage_artifact_handoff_current_summary_probe.rs"
    )
    expected_current_binding = {
        "storage_artifact_handoff_current_rust_binding_ready": True,
        "materializer_shape_ready": True,
        "blocked_checks_ready": True,
        "false_handoff_gates_preserved": True,
        "nonclaims_preserved": True,
        "probe_ready": True,
        "materializer_ref": "rust/crates/api-shell/src/storage_artifact_handoff_contracts.rs",
        "probe_ref": (
            "rust/crates/api-shell/src/bin/"
            "storage_artifact_handoff_current_summary_probe.rs"
        ),
        "storage_artifact_handoff_ready": False,
        "cleanup_handoff_evidence_summary_ready": False,
        "external_storage_signoff_verdict_ready": False,
        "route_owner_manifest_storage_flip_ready": False,
        "storage_approval_verdict_ready": False,
        "rollback_discoverability_ready": False,
        "broad_public_api_cutover_ready": False,
        "python_retirement_ready": False,
        "non_claim": (
            "Storage/artifact handoff current Rust binding is blocked-current "
            "evidence only; it does not prove storage/artifact ownership "
            "handoff, cleanup handoff, route-owner manifest storage flip, "
            "external storage sign-off, rollback discoverability after real "
            "handoff, broad /api cutover, or Python retirement."
        ),
    }
    assert (
        summary["storage_artifact_handoff_current_rust_binding"]
        == expected_current_binding
    )
    assert summary["details"]["storage_artifact_handoff_current_rust_binding"] == (
        summary["storage_artifact_handoff_current_rust_binding"]
    )
    assert "phase e prep only" in summary["conclusion"].lower()
    assert summary["storage_artifact_handoff_current"] == {
        "storage_artifact_handoff_current_ready": False,
        "all_storage_domains_handoff_ready": False,
        "handoff_dependency_chain_ready": False,
        "storage_artifact_handoff_nonclaims_preserved": False,
    }
    assert summary["restore_artifact_partial_prerequisites"][
        "restore_artifact_partial_prerequisites_ready"
    ] is False


def test_current_restore_packets_mark_partial_prerequisites_only():
    module = _load_module()
    summary = _summary(
        module,
        restore_execution_effects_packet_summary=_execution_effects_summary(),
        same_effects_visibility_packet_summary=_same_effects_visibility_summary(),
        no_dual_closeout_observation_summary=_no_dual_closeout_summary(),
    )

    partial = summary["restore_artifact_partial_prerequisites"]
    assert partial["restore_artifact_partial_prerequisites_ready"] is True
    assert {key: row["status"] for key, row in partial["rows"].items()} == {
        "rust_restore_execution_effects_packet": "ready",
        "same_effects_python_rollback_visibility": "ready",
        "no_dual_consumer_or_duplicate_closeout_after_rollback": "ready",
    }
    assert summary["storage_artifact_handoff_current"][
        "storage_artifact_handoff_current_ready"
    ] is False
    assert any(
        "do not prove storage/artifact handoff" in claim
        for claim in partial["non_claims"]
    )


def test_current_restore_packet_without_nonclaims_stays_missing():
    module = _load_module()
    execution_summary = _execution_effects_summary()
    execution_summary["non_claims"] = [
        "It does not prove rollback after Rust restore effects.",
    ]

    summary = _summary(
        module,
        restore_execution_effects_packet_summary=execution_summary,
    )

    partial = summary["restore_artifact_partial_prerequisites"]
    assert partial["rows"]["rust_restore_execution_effects_packet"]["status"] == "missing"
    assert partial["restore_artifact_partial_prerequisites_ready"] is False


def test_current_restore_packet_with_false_gate_is_blocked_current_not_missing():
    module = _load_module()
    execution_summary = _execution_effects_summary()
    execution_summary["stop_line"]["rust_restore_execution_effects_packet_ready"] = False

    summary = _summary(
        module,
        restore_execution_effects_packet_summary=execution_summary,
    )

    partial = summary["restore_artifact_partial_prerequisites"]
    assert (
        partial["rows"]["rust_restore_execution_effects_packet"]["status"]
        == "blocked_current"
    )
    assert partial["rows"]["rust_restore_execution_effects_packet"]["ready"] is False
    assert partial["restore_artifact_partial_prerequisites_ready"] is False


def _storage_artifact_handoff_summary(
    *,
    non_claims: list[str] | None = None,
    stop_line: dict | None = None,
    domain_overrides: dict | None = None,
):
    domain_status = {"handoff_ready": True, "evidence_ref": "handoff/domain.json"}
    domains = {
        "export_artifact": dict(domain_status),
        "backup_artifact": dict(domain_status),
        "restore_artifact": dict(domain_status),
        "upload_media_generated_image": dict(domain_status),
        "cleanup_authority": dict(domain_status),
    }
    if domain_overrides:
        for domain, overrides in domain_overrides.items():
            domains[domain].update(overrides)
    return {
        "domains": domains,
        "approval_ref": "storage-approval/summary.json",
        "manifest_ref": "docs/backend-rust/route-owner-manifest-v0.md",
        "stop_line": stop_line
        or {
            "storage_approval_verdict_ready": True,
            "cleanup_handoff_evidence_summary_ready": True,
            "route_owner_manifest_storage_flip_ready": True,
            "storage_artifact_handoff_ready": True,
        },
        "non_claims": non_claims
        or [
            "It does not prove broad public /api cutover.",
            "It does not prove Python retirement.",
        ],
    }


def test_storage_artifact_handoff_summary_can_satisfy_handoff_only():
    module = _load_module()
    summary = _summary(
        module,
        storage_artifact_handoff_summary=_storage_artifact_handoff_summary(),
    )

    assert summary["storage_artifact_handoff_current"] == {
        "storage_artifact_handoff_current_ready": True,
        "all_storage_domains_handoff_ready": True,
        "handoff_dependency_chain_ready": True,
        "storage_artifact_handoff_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["storage_artifact_handoff_matrix_truth_ready"] is True
    assert "does not prove broad /api cutover" in summary["conclusion"]


def test_storage_artifact_handoff_summary_rejects_missing_domain():
    module = _load_module()
    summary = _summary(
        module,
        storage_artifact_handoff_summary=_storage_artifact_handoff_summary(
            domain_overrides={"restore_artifact": {"handoff_ready": False}}
        ),
    )

    assert summary["storage_artifact_handoff_current"][
        "all_storage_domains_handoff_ready"
    ] is False
    assert summary["storage_artifact_handoff_current"][
        "storage_artifact_handoff_current_ready"
    ] is False


def test_storage_artifact_handoff_summary_rejects_downstream_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        storage_artifact_handoff_summary=_storage_artifact_handoff_summary(
            non_claims=["Storage handoff proves Python retirement."]
        ),
    )

    assert summary["storage_artifact_handoff_current"][
        "storage_artifact_handoff_nonclaims_preserved"
    ] is False
    assert summary["storage_artifact_handoff_current"][
        "storage_artifact_handoff_current_ready"
    ] is False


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


def test_fixture_missing_media_rollback_visibility_prep_scope_fails_audit():
    module = _load_module()
    fixture = (
        REPO_ROOT
        / "backend/tests/fixtures/rust_parity/storage_artifact_handoff_contracts.json"
    ).read_text()
    summary = _summary(
        module,
        storage_handoff_fixture=fixture.replace(
            ", and generated-image rollback visibility prepare evidence",
            "",
            1,
        ),
    )

    assert (
        summary["stop_line"]["storage_artifact_handoff_contract_catalog_ready"]
        is False
    )
    assert summary["stop_line"]["storage_artifact_handoff_matrix_truth_ready"] is False


def test_source_claiming_current_storage_handoff_ready_fails_binding():
    module = _load_module()
    source = (
        REPO_ROOT / "rust/crates/api-shell/src/storage_artifact_handoff_contracts.rs"
    ).read_text()
    summary = _summary(
        module,
        storage_handoff_contracts_rs=source.replace(
            "storage_artifact_handoff_ready: false",
            "storage_artifact_handoff_ready: true",
            1,
        ),
    )

    binding = summary["storage_artifact_handoff_current_rust_binding"]
    assert binding["false_handoff_gates_preserved"] is False
    assert binding["storage_artifact_handoff_current_rust_binding_ready"] is False
    assert (
        summary["stop_line"]["storage_artifact_handoff_current_rust_binding_ready"]
        is False
    )
    assert summary["stop_line"]["storage_artifact_handoff_matrix_truth_ready"] is False


def test_probe_missing_compact_cli_fails_current_binding():
    module = _load_module()
    probe = (
        REPO_ROOT
        / "rust/crates/api-shell/src/bin/storage_artifact_handoff_current_summary_probe.rs"
    ).read_text()
    summary = _summary(
        module,
        storage_handoff_current_probe_rs=probe.replace(
            '"--compact" => compact = true', '"--json" => compact = true', 1
        ),
    )

    binding = summary["storage_artifact_handoff_current_rust_binding"]
    assert binding["probe_ready"] is False
    assert binding["storage_artifact_handoff_current_rust_binding_ready"] is False
    assert (
        summary["stop_line"]["storage_artifact_handoff_current_rust_binding_ready"]
        is False
    )
    assert summary["stop_line"]["storage_artifact_handoff_matrix_truth_ready"] is False


def test_probe_missing_round_trip_test_name_fails_current_binding():
    module = _load_module()
    probe = (
        REPO_ROOT
        / "rust/crates/api-shell/src/bin/storage_artifact_handoff_current_summary_probe.rs"
    ).read_text()
    summary = _summary(
        module,
        storage_handoff_current_probe_rs=probe.replace(
            "compact_probe_json_round_trips_and_preserves_nonclaims",
            "compact_probe_json_round_trips",
            1,
        ),
    )

    binding = summary["storage_artifact_handoff_current_rust_binding"]
    assert binding["probe_ready"] is False
    assert binding["storage_artifact_handoff_current_rust_binding_ready"] is False
    assert (
        summary["stop_line"]["storage_artifact_handoff_current_rust_binding_ready"]
        is False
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
            "Rust route-scoped user media only; broad storage/artifact ownership handoff remains Python/pending",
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
