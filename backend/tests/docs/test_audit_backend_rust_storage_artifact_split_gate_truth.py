from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT
    / "scripts"
    / "audit_backend_rust_storage_artifact_split_gate_truth.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_storage_artifact_split_gate_truth",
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
        "route_owner_manifest": (
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        "phase5_blockers": (
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        "handoff_matrix_audit": (
            REPO_ROOT
            / "scripts/audit_backend_rust_storage_artifact_handoff_matrix_truth.py"
        ).read_text(),
        "export_stop_writing_audit": (
            REPO_ROOT
            / "scripts/audit_backend_rust_phase_e_export_stop_writing_acceptance.py"
        ).read_text(),
        "export_rollback_audit": (
            REPO_ROOT
            / "scripts/audit_backend_rust_phase_e_export_rollback_handoff_acceptance.py"
        ).read_text(),
        "backup_stop_writing_audit": (
            REPO_ROOT
            / "scripts/audit_backend_rust_phase_e_backup_stop_writing_acceptance.py"
        ).read_text(),
        "backup_cleanup_audit": (
            REPO_ROOT
            / "scripts/audit_backend_rust_phase_e_backup_cleanup_coupled_handoff_acceptance.py"
        ).read_text(),
        "restore_no_dual_consumer_audit": (
            REPO_ROOT
            / "scripts/audit_backend_rust_restore_no_dual_consumer_truth.py"
        ).read_text(),
        "restore_handoff_evidence_audit": (
            REPO_ROOT
            / "scripts/audit_backend_rust_restore_handoff_evidence_truth.py"
        ).read_text(),
        "media_owner_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_media_owner_truth.py"
        ).read_text(),
        "cleanup_authority_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_cleanup_authority_truth.py"
        ).read_text(),
        "cleanup_live_evidence_audit": (
            REPO_ROOT
            / "scripts/audit_backend_rust_cleanup_authority_live_evidence.py"
        ).read_text(),
        "storage_approval_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_storage_approval_readiness_truth.py"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
        "handoff_matrix_summary": None,
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_repo_storage_artifact_split_gate_truth_audit_is_ready_but_handoff_blocked():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "split_gate_contract_ready": True,
        "existing_audit_chain_ready": True,
        "route_owner_manifest_boundary_ready": True,
        "phase5_blocker_boundary_ready": True,
        "docs_index_ready": True,
        "storage_artifact_split_gate_truth_ready": True,
        "storage_artifact_handoff_ready": False,
        "cleanup_ownership_ready": False,
        "external_storage_signoff_ready": False,
    }
    assert summary["split_gates"]["export_artifact"] == {
        "python_stop_writing_ready": True,
        "same_artifact_rollback_discoverable": True,
        "cleanup_ownership_ready": False,
        "external_signoff_ready": False,
        "route_owner_manifest_storage_flip_ready": False,
        "handoff_ready": False,
        "stop_line": (
            "archive/discoverability/storage/cleanup owner chain and route-owner "
            "manifest storage/artifact owner remain Python until handoff "
            "acceptance, external sign-off, and manifest flip"
        ),
    }
    assert summary["split_gates"]["restore_artifact"]["python_stop_writing_ready"] is False
    assert (
        summary["split_gates"]["restore_artifact"][
            "restore_no_dual_consumer_guard_ready"
        ]
        is True
    )
    assert (
        summary["split_gates"]["restore_artifact"][
            "python_old_restore_consumer_shutdown_guard_ready"
        ]
        is True
    )
    assert (
        summary["split_gates"]["restore_artifact"][
            "restore_handoff_evidence_packet_ready"
        ]
        is True
    )
    assert summary["split_gates"]["upload_media_generated_image"]["handoff_ready"] is False
    assert (
        summary["split_gates"]["upload_media_generated_image"][
            "rollback_visibility_prepare_evidence_ready"
        ]
        is True
    )
    assert (
        summary["split_gates"]["upload_media_generated_image"][
            "same_artifact_rollback_discoverable"
        ]
        is False
    )
    assert "still blocked" in summary["conclusion"]
    assert summary["storage_artifact_split_gate_current"] == {
        "storage_artifact_split_gate_current_ready": False,
        "all_artifact_domain_handoffs_ready": False,
        "cleanup_authority_handoff_ready": False,
        "external_storage_signoff_ready": False,
        "route_owner_manifest_storage_flip_ready": False,
        "storage_artifact_split_gate_nonclaims_preserved": False,
    }
    assert summary["restore_artifact_partial_prerequisites_current"] == {
        "restore_artifact_partial_prerequisites_ready": False,
        "rust_restore_execution_effects_packet_ready": False,
        "same_effects_python_rollback_visibility_ready": False,
        "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": False,
        "storage_artifact_handoff_still_blocked": False,
        "restore_partial_prereq_nonclaims_preserved": False,
    }


def _storage_artifact_split_gate_summary(
    *,
    external_storage_signoff: dict | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    return {
        "external_storage_signoff": external_storage_signoff
        or {
            "ready": True,
            "approver": "external-storage-reviewer",
            "verdict": "approved",
            "evidence_ref": "storage/split-gate-signoff.json",
        },
        "stop_line": stop_line
        or {
            "export_artifact_handoff_ready": True,
            "backup_artifact_handoff_ready": True,
            "restore_artifact_handoff_ready": True,
            "upload_media_generated_image_handoff_ready": True,
            "cleanup_authority_handoff_ready": True,
            "route_owner_manifest_storage_flip_ready": True,
        },
        "non_claims": non_claims
        or [
            "It does not prove broad public /api cutover.",
            "It does not prove route-family owner transfer.",
            "It does not prove runtime/scheduler handoff.",
            "It does not prove Phase 5 decommission.",
            "It does not prove Python retirement.",
        ],
    }


def _handoff_matrix_summary():
    return {
        "storage_artifact_handoff_current": {
            "storage_artifact_handoff_current_ready": False,
        },
        "restore_artifact_partial_prerequisites": {
            "restore_artifact_partial_prerequisites_ready": True,
            "rows": {
                "rust_restore_execution_effects_packet": {
                    "ready": True,
                    "status": "ready",
                    "ready_key": "rust_restore_execution_effects_packet_ready",
                },
                "same_effects_python_rollback_visibility": {
                    "ready": True,
                    "status": "ready",
                    "ready_key": "same_effects_python_rollback_visibility_ready",
                },
                "no_dual_consumer_or_duplicate_closeout_after_rollback": {
                    "ready": True,
                    "status": "ready",
                    "ready_key": (
                        "no_dual_consumer_or_duplicate_closeout_after_rollback_ready"
                    ),
                },
            },
            "non_claims": [
                "Partial restore prerequisites do not prove storage/artifact handoff.",
                "Partial restore prerequisites do not prove route-owner manifest storage flip.",
                "Partial restore prerequisites do not prove Python retirement.",
            ],
        },
    }


def test_storage_artifact_split_gate_summary_can_satisfy_current_only():
    module = _load_module()
    summary = _summary(
        module,
        storage_artifact_split_gate_summary=_storage_artifact_split_gate_summary(),
    )

    assert summary["storage_artifact_split_gate_current"] == {
        "storage_artifact_split_gate_current_ready": True,
        "all_artifact_domain_handoffs_ready": True,
        "cleanup_authority_handoff_ready": True,
        "external_storage_signoff_ready": True,
        "route_owner_manifest_storage_flip_ready": True,
        "storage_artifact_split_gate_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["storage_artifact_split_gate_truth_ready"] is True
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False


def test_handoff_matrix_restore_partial_prereqs_surface_without_split_gate_claim():
    module = _load_module()
    summary = _summary(
        module,
        handoff_matrix_summary=_handoff_matrix_summary(),
    )

    assert summary["restore_artifact_partial_prerequisites_current"] == {
        "restore_artifact_partial_prerequisites_ready": True,
        "rust_restore_execution_effects_packet_ready": True,
        "same_effects_python_rollback_visibility_ready": True,
        "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": True,
        "storage_artifact_handoff_still_blocked": True,
        "restore_partial_prereq_nonclaims_preserved": True,
    }
    assert summary["storage_artifact_split_gate_current"][
        "storage_artifact_split_gate_current_ready"
    ] is False
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False
    assert summary["stop_line"]["external_storage_signoff_ready"] is False


def test_handoff_matrix_restore_partial_prereqs_reject_missing_nonclaims():
    module = _load_module()
    matrix = _handoff_matrix_summary()
    matrix["restore_artifact_partial_prerequisites"]["non_claims"] = [
        "Partial restore prerequisites prove handoff.",
    ]

    summary = _summary(
        module,
        handoff_matrix_summary=matrix,
    )

    assert summary["restore_artifact_partial_prerequisites_current"][
        "restore_artifact_partial_prerequisites_ready"
    ] is False
    assert summary["restore_artifact_partial_prerequisites_current"][
        "restore_partial_prereq_nonclaims_preserved"
    ] is False


def test_storage_artifact_split_gate_summary_rejects_missing_restore_handoff():
    module = _load_module()
    summary = _summary(
        module,
        storage_artifact_split_gate_summary=_storage_artifact_split_gate_summary(
            stop_line={
                "export_artifact_handoff_ready": True,
                "backup_artifact_handoff_ready": True,
                "restore_artifact_handoff_ready": False,
                "upload_media_generated_image_handoff_ready": True,
                "cleanup_authority_handoff_ready": True,
                "route_owner_manifest_storage_flip_ready": True,
            },
        ),
    )

    assert summary["storage_artifact_split_gate_current"][
        "all_artifact_domain_handoffs_ready"
    ] is False
    assert summary["storage_artifact_split_gate_current"][
        "storage_artifact_split_gate_current_ready"
    ] is False
    assert summary["stop_line"]["storage_artifact_split_gate_truth_ready"] is True


def test_storage_artifact_split_gate_summary_rejects_missing_external_signoff():
    module = _load_module()
    summary = _summary(
        module,
        storage_artifact_split_gate_summary=_storage_artifact_split_gate_summary(
            external_storage_signoff={
                "ready": True,
                "approver": "",
                "verdict": "approved",
                "evidence_ref": "storage/split-gate-signoff.json",
            },
        ),
    )

    assert summary["storage_artifact_split_gate_current"][
        "external_storage_signoff_ready"
    ] is False
    assert summary["storage_artifact_split_gate_current"][
        "storage_artifact_split_gate_current_ready"
    ] is False
    assert summary["stop_line"]["storage_artifact_split_gate_truth_ready"] is True


def test_storage_artifact_split_gate_summary_rejects_downstream_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        storage_artifact_split_gate_summary=_storage_artifact_split_gate_summary(
            non_claims=["Storage split gate proves Python retirement."],
        ),
    )

    assert summary["storage_artifact_split_gate_current"][
        "storage_artifact_split_gate_nonclaims_preserved"
    ] is False
    assert summary["storage_artifact_split_gate_current"][
        "storage_artifact_split_gate_current_ready"
    ] is False
    assert summary["stop_line"]["storage_artifact_split_gate_truth_ready"] is True


def test_fixture_claiming_export_handoff_or_signoff_fails_split_gate_audit():
    module = _load_module()
    fixture = (
        REPO_ROOT
        / "backend/tests/fixtures/rust_parity/storage_artifact_handoff_contracts.json"
    ).read_text()
    summary = _summary(
        module,
        storage_handoff_fixture=fixture.replace(
            '"external_storage_signoff_verdict",\n        "route_owner_manifest_storage_flip"',
            '"route_owner_manifest_storage_flip"',
            1,
        ).replace('"handoff_ready": false', '"handoff_ready": true', 1),
    )

    assert summary["stop_line"]["split_gate_contract_ready"] is False
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is True
    assert summary["stop_line"]["external_storage_signoff_ready"] is True
    assert summary["stop_line"]["storage_artifact_split_gate_truth_ready"] is False


def test_fixture_removing_restore_rollback_gate_fails_split_gate_audit():
    module = _load_module()
    fixture = (
        REPO_ROOT
        / "backend/tests/fixtures/rust_parity/storage_artifact_handoff_contracts.json"
    ).read_text()
    summary = _summary(
        module,
        storage_handoff_fixture=fixture.replace(
            '"rollback_after_rust_restore_effects",',
            '"restore_rollback_documented_elsewhere",',
            1,
        ),
    )

    assert summary["stop_line"]["split_gate_contract_ready"] is False
    assert summary["stop_line"]["storage_artifact_split_gate_truth_ready"] is False


def test_fixture_removing_media_rollback_visibility_prep_fails_split_gate_audit():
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
        summary["split_gates"]["upload_media_generated_image"][
            "rollback_visibility_prepare_evidence_ready"
        ]
        is False
    )
    assert (
        summary["split_gates"]["upload_media_generated_image"][
            "same_artifact_rollback_discoverable"
        ]
        is False
    )
    assert summary["stop_line"]["split_gate_contract_ready"] is False
    assert summary["stop_line"]["storage_artifact_split_gate_truth_ready"] is False


def test_restore_audit_losing_no_dual_boundary_fails_split_gate_audit():
    module = _load_module()
    restore_audit = (
        REPO_ROOT / "scripts/audit_backend_rust_restore_no_dual_consumer_truth.py"
    ).read_text()
    summary = _summary(
        module,
        restore_no_dual_consumer_audit=restore_audit.replace(
            "does **not** prove live queue-drain/no-dual observation",
            "does **not** prove live queue-drain observation",
            1,
        ),
    )

    assert summary["stop_line"]["existing_audit_chain_ready"] is False
    assert summary["stop_line"]["storage_artifact_split_gate_truth_ready"] is False


def test_restore_handoff_evidence_audit_losing_packet_gate_fails_split_gate_audit():
    module = _load_module()
    restore_handoff_audit = (
        REPO_ROOT / "scripts/audit_backend_rust_restore_handoff_evidence_truth.py"
    ).read_text()
    summary = _summary(
        module,
        restore_handoff_evidence_audit=restore_handoff_audit.replace(
            "restore_handoff_evidence_packet_ready",
            "restore_handoff_packet_ready",
        ),
    )

    assert summary["stop_line"]["existing_audit_chain_ready"] is False
    assert summary["stop_line"]["storage_artifact_split_gate_truth_ready"] is False


def test_fixture_removing_restore_old_consumer_guard_fails_split_gate_audit():
    module = _load_module()
    fixture = (
        REPO_ROOT
        / "backend/tests/fixtures/rust_parity/storage_artifact_handoff_contracts.json"
    ).read_text()
    summary = _summary(
        module,
        storage_handoff_fixture=fixture.replace(
            "default-disabled no-dual/old-consumer shutdown guard",
            "",
            1,
        ),
    )

    assert summary["split_gates"]["restore_artifact"][
        "python_old_restore_consumer_shutdown_guard_ready"
    ] is False
    assert summary["stop_line"]["split_gate_contract_ready"] is False
    assert summary["stop_line"]["storage_artifact_split_gate_truth_ready"] is False


def test_manifest_claiming_media_storage_owner_rust_fails_split_gate_audit():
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

    assert summary["stop_line"]["route_owner_manifest_boundary_ready"] is False
    assert summary["stop_line"]["storage_artifact_split_gate_truth_ready"] is False


def test_missing_docs_index_fails_split_gate_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_storage_artifact_split_gate_truth.py`",
            "`removed_storage_artifact_split_gate_truth.py`",
            1,
        ),
        verification_evidence=verification.replace(
            "python3 scripts/audit_backend_rust_storage_artifact_split_gate_truth.py --artifacts-dir .omx/artifacts/storage-artifact-split-gate-truth-audit",
            "python3 scripts/removed_storage_artifact_split_gate_truth.py --artifacts-dir .omx/artifacts/storage-artifact-split-gate-truth-audit",
            1,
        ),
    )

    assert summary["stop_line"]["docs_index_ready"] is False
    assert summary["stop_line"]["storage_artifact_split_gate_truth_ready"] is False


def test_external_signoff_boundary_missing_from_storage_approval_audit_fails():
    module = _load_module()
    storage_approval = (
        REPO_ROOT / "scripts/audit_backend_rust_storage_approval_readiness_truth.py"
    ).read_text()
    summary = _summary(
        module,
        storage_approval_audit=storage_approval.replace(
            "no artifact-class owner handoff is currently ready for sign-off",
            "artifact-class handoff is approved",
            1,
        ),
    )

    assert summary["stop_line"]["existing_audit_chain_ready"] is False
    assert summary["stop_line"]["storage_artifact_split_gate_truth_ready"] is False


def test_cleanup_default_python_owner_gate_missing_from_audit_fails():
    module = _load_module()
    cleanup_authority = (
        REPO_ROOT / "scripts/audit_backend_rust_cleanup_authority_truth.py"
    ).read_text()
    summary = _summary(
        module,
        cleanup_authority_audit=cleanup_authority.replace(
            "PYTHON_STORAGE_CLEANUP_ENABLED: bool = True",
            "PYTHON_STORAGE_CLEANUP_ENABLED: bool = False",
            1,
        ),
    )

    assert summary["stop_line"]["existing_audit_chain_ready"] is False
    assert summary["stop_line"]["storage_artifact_split_gate_truth_ready"] is False


def test_cleanup_future_proof_stop_line_missing_from_audit_fails():
    module = _load_module()
    cleanup_authority = (
        REPO_ROOT / "scripts/audit_backend_rust_cleanup_authority_truth.py"
    ).read_text()
    summary = _summary(
        module,
        cleanup_authority_audit=cleanup_authority.replace(
            "proof rather than a completed handoff.",
            "proof and completed handoff.",
            1,
        ),
    )

    assert summary["stop_line"]["existing_audit_chain_ready"] is False
    assert summary["stop_line"]["storage_artifact_split_gate_truth_ready"] is False
