from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "audit_backend_rust_storage_artifact_blocker_truth.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_storage_artifact_blocker_truth",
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
        "phase5_blockers": (
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        "route_owner_manifest": (
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
        "storage_artifact_handoff_current_summary_probe_rs": (
            REPO_ROOT
            / "rust/crates/api-shell/src/bin/storage_artifact_handoff_current_summary_probe.rs"
        ).read_text(),
        "backup_export_archive_storage_readiness_rs": (
            REPO_ROOT
            / "rust/crates/api-shell/src/backup_export_archive_storage_readiness.rs"
        ).read_text(),
        "backup_export_archive_storage_readiness_probe_rs": (
            REPO_ROOT
            / "rust/crates/api-shell/src/bin/backup_export_archive_storage_readiness_probe.rs"
        ).read_text(),
        "media_generated_image_storage_readiness_rs": (
            REPO_ROOT
            / "rust/crates/api-shell/src/media_generated_image_storage_readiness.rs"
        ).read_text(),
        "media_generated_image_storage_readiness_probe_rs": (
            REPO_ROOT
            / "rust/crates/api-shell/src/bin/media_generated_image_storage_readiness_probe.rs"
        ).read_text(),
        "storage_artifact_blocker_readiness_rs": (
            REPO_ROOT
            / "rust/crates/api-shell/src/storage_artifact_blocker_readiness.rs"
        ).read_text(),
        "storage_artifact_blocker_readiness_probe_rs": (
            REPO_ROOT
            / "rust/crates/api-shell/src/bin/storage_artifact_blocker_readiness_probe.rs"
        ).read_text(),
        "handoff_matrix_summary": None,
        "restore_after_effects_summary": None,
        "restore_after_effects_rollback_summary": None,
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def _restore_after_effects_summary():
    return {
        "stop_line": {
            "restore_after_effects_rollback_acceptance_shape_ready": True,
        },
        "restore_after_effects_gates": {
            "restore_after_effects_rollback_acceptance_shape_ready": True,
            "proof_shape_audit_coverage_ready": True,
            "official_restore_worker_image_proof_ready": True,
            "rust_restore_execution_effects_packet_ready": True,
            "same_effects_python_rollback_visibility_ready": True,
            "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": True,
            "external_storage_signoff_for_restore_transfer_ready": False,
            "route_owner_manifest_restore_storage_flip_ready": False,
            "rollback_after_rust_restore_effects_ready": False,
            "uploads_extraction_owner_transfer_ready": False,
            "storage_artifact_handoff_ready": False,
            "python_retirement_ready": False,
        },
        "non_claims": [
            "It does not prove rollback after Rust restore effects.",
            "It does not prove uploads extraction owner transfer.",
            "It does not prove storage/artifact ownership handoff.",
            "It does not prove Python retirement.",
        ],
    }


def _restore_after_effects_rollback_summary():
    return {
        "packet_kind": "restore_after_effects_rollback_current",
        "stop_line": {
            "restore_after_effects_rollback_current_ready": True,
            "rollback_after_rust_restore_effects_ready": True,
            "uploads_extraction_owner_transfer_ready": False,
            "external_storage_signoff_for_restore_transfer_ready": False,
            "route_owner_manifest_restore_storage_flip_ready": False,
            "restore_runtime_handoff_ready": False,
            "storage_artifact_handoff_ready": False,
            "phase5_completion_ready": False,
            "python_retirement_ready": False,
        },
        "restore_after_effects_gates": {
            "restore_after_effects_rollback_current_ready": True,
            "restore_after_effects_rollback_acceptance_shape_ready": True,
            "proof_shape_audit_coverage_ready": True,
            "official_restore_worker_image_proof_ready": True,
            "rust_restore_execution_effects_packet_ready": True,
            "same_effects_python_rollback_visibility_ready": True,
            "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": True,
            "rollback_after_rust_restore_effects_ready": True,
            "uploads_extraction_owner_transfer_ready": False,
            "external_storage_signoff_for_restore_transfer_ready": False,
            "route_owner_manifest_restore_storage_flip_ready": False,
            "restore_runtime_handoff_ready": False,
            "storage_artifact_handoff_ready": False,
            "phase5_completion_ready": False,
            "python_retirement_ready": False,
        },
        "non_claims": [
            "It proves only rollback after Rust restore effects for this source-bound restore drill.",
            "It does not prove uploads extraction owner transfer.",
            "It does not prove external storage sign-off.",
            "It does not prove route-owner manifest storage flip.",
            "It does not prove restore runtime handoff.",
            "It does not prove storage/artifact ownership handoff.",
            "It does not prove broad public /api cutover.",
            "It does not prove Phase 5 completion.",
            "It does not prove Python retirement.",
        ],
    }


def test_repo_storage_artifact_blocker_truth_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "phase5_blockers_ready": True,
        "route_owner_manifest_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "storage_artifact_handoff_current_summary_probe_ready": True,
        "backup_export_archive_storage_readiness_ready": True,
        "media_generated_image_storage_readiness_ready": True,
        "storage_artifact_blocker_readiness_ready": True,
        "storage_artifact_blocker_truth_ready": True,
    }
    assert summary["files"]["backup_export_archive_storage_readiness_rs"] == (
        "rust/crates/api-shell/src/backup_export_archive_storage_readiness.rs"
    )
    assert summary["files"]["backup_export_archive_storage_readiness_probe_rs"] == (
        "rust/crates/api-shell/src/bin/backup_export_archive_storage_readiness_probe.rs"
    )
    assert summary["files"]["media_generated_image_storage_readiness_rs"] == (
        "rust/crates/api-shell/src/media_generated_image_storage_readiness.rs"
    )
    assert summary["files"]["media_generated_image_storage_readiness_probe_rs"] == (
        "rust/crates/api-shell/src/bin/media_generated_image_storage_readiness_probe.rs"
    )
    assert summary["files"]["storage_artifact_blocker_readiness_rs"] == (
        "rust/crates/api-shell/src/storage_artifact_blocker_readiness.rs"
    )
    assert summary["files"]["storage_artifact_blocker_readiness_probe_rs"] == (
        "rust/crates/api-shell/src/bin/storage_artifact_blocker_readiness_probe.rs"
    )
    assert summary["files"]["storage_artifact_handoff_current_summary_probe_rs"] == (
        "rust/crates/api-shell/src/bin/storage_artifact_handoff_current_summary_probe.rs"
    )
    assert summary["files"]["restore_after_effects_current_bound_proof_rows"] == (
        ".omx/artifacts/restore-after-effects-current-bound-proof-rows/summary.json"
    )
    assert summary["checks"]["storage_artifact_handoff_current_summary_probe"] == {
        "probe_materializes_current_storage_artifact_summary": True,
        "probe_preserves_blocked_current_contract_checks": True,
        "probe_keeps_handoff_dependency_gates_false": True,
        "probe_compact_json_round_trips_without_handoff_claims": True,
        "probe_has_no_live_io_or_python_runtime_integration": True,
    }
    assert summary["backup_export_archive_storage_readiness"] == {
        "backup_export_archive_storage_readiness_ready": True,
        "backup_artifact_write_discover_ready": True,
        "export_artifact_write_discover_ready": True,
        "backup_export_archive_storage_packet_ready": True,
        "material_archive_refs_guard_ready": True,
        "false_handoff_gates_preserved": True,
        "nonclaims_preserved": True,
        "probe_ready": True,
        "readiness_ref": (
            "rust/crates/api-shell/src/backup_export_archive_storage_readiness.rs"
        ),
        "probe_ref": (
            "rust/crates/api-shell/src/bin/backup_export_archive_storage_readiness_probe.rs"
        ),
        "old_python_backup_export_stop_writing_ready": False,
        "old_python_cleanup_disabled_ready": False,
        "cleanup_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "route_owner_manifest_storage_flip_ready": False,
        "external_storage_signoff_verdict_ready": False,
        "rollback_discoverability_after_real_handoff_ready": False,
        "broad_public_api_cutover_ready": False,
        "phase5_decommission_ready": False,
        "python_retirement_ready": False,
        "non_claim": (
            "Backup/export archive storage readiness is Rust write/discover evidence "
            "only; it does not prove old Python stop-writing, old cleaner "
            "disablement, cleanup handoff, storage/artifact handoff, route-owner "
            "manifest storage flip, external sign-off, rollback after real handoff, "
            "broad /api, Phase 5, or Python retirement."
        ),
    }
    assert summary["checks"]["backup_export_archive_storage_readiness"] == (
        summary["backup_export_archive_storage_readiness"]
    )
    assert summary["media_generated_image_storage_readiness"] == {
        "media_generated_image_storage_readiness_ready": True,
        "media_upload_write_discover_ready": True,
        "media_upload_delete_absence_ready": True,
        "generated_image_write_link_discover_ready": True,
        "upload_media_generated_image_cleanup_evidence_ready": True,
        "generated_image_rollback_visibility_prepare_ready": True,
        "media_generated_image_storage_packet_ready": True,
        "material_media_generated_image_refs_guard_ready": True,
        "false_handoff_gates_preserved": True,
        "public_media_route_owner_source_bound": True,
        "nonclaims_preserved": True,
        "probe_ready": True,
        "readiness_ref": (
            "rust/crates/api-shell/src/media_generated_image_storage_readiness.rs"
        ),
        "probe_ref": (
            "rust/crates/api-shell/src/bin/media_generated_image_storage_readiness_probe.rs"
        ),
        "generated_image_runtime_owner_ready": False,
        "public_media_route_owner_ready": True,
        "old_python_media_generated_image_stop_writing_ready": False,
        "old_python_cleanup_disabled_ready": False,
        "cleanup_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "route_owner_manifest_storage_flip_ready": False,
        "external_storage_signoff_verdict_ready": False,
        "rollback_discoverability_after_real_handoff_ready": False,
        "broad_public_api_cutover_ready": False,
        "phase5_decommission_ready": False,
        "python_retirement_ready": False,
        "non_claim": (
            "Media/generated-image storage readiness is Rust current media route/storage "
            "evidence only; it does not transfer generated-image runtime "
            "ownership, old Python generated-image stop-writing, "
            "old cleaner disablement, cleanup handoff, storage/artifact handoff, "
            "route-owner manifest storage flip, external sign-off, rollback after "
            "real handoff, broad /api, Phase 5, or Python retirement."
        ),
    }
    assert summary["checks"]["media_generated_image_storage_readiness"] == (
        summary["media_generated_image_storage_readiness"]
    )
    assert summary["storage_artifact_blocker_readiness"] == {
        "storage_artifact_blocker_readiness_ready": True,
        "blocker_packet_shape_ready": True,
        "current_blocker_truth_fields_ready": True,
        "media_upload_delete_absence_context_ready": True,
        "material_audit_refs_guard_ready": True,
        "false_handoff_gates_preserved": True,
        "nonclaims_preserved": True,
        "probe_ready": True,
        "readiness_ref": (
            "rust/crates/api-shell/src/storage_artifact_blocker_readiness.rs"
        ),
        "probe_ref": (
            "rust/crates/api-shell/src/bin/storage_artifact_blocker_readiness_probe.rs"
        ),
        "storage_artifact_handoff_ready": False,
        "cleanup_handoff_ready": False,
        "route_owner_manifest_storage_flip_ready": False,
        "storage_approval_verdict_ready": False,
        "rollback_discoverability_after_real_handoff_ready": False,
        "broad_public_api_cutover_ready": False,
        "python_retirement_ready": False,
        "non_claim": (
            "Storage/artifact blocker readiness is Rust blocker-packet evidence "
            "only; it does not prove storage/artifact handoff, cleanup handoff, "
            "route-owner manifest storage flip, external sign-off, rollback "
            "after real handoff, broad /api, or Python retirement."
        ),
    }
    assert summary["checks"]["storage_artifact_blocker_readiness"] == (
        summary["storage_artifact_blocker_readiness"]
    )
    assert "storage/artifact blocker truth is now explicit and executable" in summary[
        "conclusion"
    ].lower()
    assert "backup/export archive readiness" in summary["conclusion"]
    assert "media/generated-image storage readiness" in summary["conclusion"].lower()
    assert "blocker-packet evidence only" in summary["conclusion"]
    assert summary["storage_artifact_handoff_current"] == {
        "storage_artifact_handoff_current_ready": False,
        "all_storage_domains_handoff_ready": False,
        "handoff_dependency_chain_ready": False,
        "rollback_discoverability_ready": False,
        "storage_artifact_nonclaims_preserved": False,
    }
    assert summary["restore_artifact_partial_prerequisites_current"] == {
        "restore_artifact_partial_prerequisites_ready": False,
        "rust_restore_execution_effects_packet_ready": False,
        "same_effects_python_rollback_visibility_ready": False,
        "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": False,
        "storage_artifact_handoff_still_blocked": False,
        "restore_partial_prereq_nonclaims_preserved": False,
    }


def _storage_artifact_handoff_summary(
    *,
    stop_line: dict | None = None,
    domain_overrides: dict | None = None,
    non_claims: list[str] | None = None,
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
        "stop_line": stop_line
        or {
            "storage_artifact_handoff_ready": True,
            "cleanup_handoff_evidence_summary_ready": True,
            "route_owner_manifest_storage_flip_ready": True,
            "storage_approval_verdict_ready": True,
            "rollback_discoverability_ready": True,
        },
        "non_claims": non_claims
        or [
            "It does not prove broad public /api cutover.",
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


def test_storage_artifact_handoff_summary_can_satisfy_current_handoff_only():
    module = _load_module()
    summary = _summary(
        module,
        storage_artifact_handoff_summary=_storage_artifact_handoff_summary(),
    )

    assert summary["storage_artifact_handoff_current"] == {
        "storage_artifact_handoff_current_ready": True,
        "all_storage_domains_handoff_ready": True,
        "handoff_dependency_chain_ready": True,
        "rollback_discoverability_ready": True,
        "storage_artifact_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is True


def test_storage_artifact_handoff_current_summary_probe_rejects_handoff_overclaim():
    module = _load_module()
    probe = (
        REPO_ROOT
        / "rust/crates/api-shell/src/bin/storage_artifact_handoff_current_summary_probe.rs"
    ).read_text()
    summary = _summary(
        module,
        storage_artifact_handoff_current_summary_probe_rs=probe.replace(
            "!summary.stop_line.storage_artifact_handoff_ready",
            "summary.stop_line.storage_artifact_handoff_ready",
            1,
        ),
    )

    probe_checks = summary["checks"]["storage_artifact_handoff_current_summary_probe"]
    assert probe_checks["probe_keeps_handoff_dependency_gates_false"] is False
    assert (
        summary["stop_line"]["storage_artifact_handoff_current_summary_probe_ready"]
        is False
    )
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_storage_artifact_handoff_current_summary_probe_rejects_missing_compact_roundtrip():
    module = _load_module()
    probe = (
        REPO_ROOT
        / "rust/crates/api-shell/src/bin/storage_artifact_handoff_current_summary_probe.rs"
    ).read_text()
    summary = _summary(
        module,
        storage_artifact_handoff_current_summary_probe_rs=probe.replace(
            "compact_probe_json_round_trips_and_preserves_nonclaims",
            "compact_probe_json_roundtrip_removed",
            1,
        ),
    )

    probe_checks = summary["checks"]["storage_artifact_handoff_current_summary_probe"]
    assert probe_checks["probe_compact_json_round_trips_without_handoff_claims"] is False
    assert (
        summary["stop_line"]["storage_artifact_handoff_current_summary_probe_ready"]
        is False
    )
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_restore_partial_prereqs_surface_without_closing_storage_blocker():
    module = _load_module()
    summary = _summary(
        module,
        handoff_matrix_summary=_handoff_matrix_summary(),
        restore_after_effects_summary=_restore_after_effects_summary(),
    )

    assert summary["restore_artifact_partial_prerequisites_current"] == {
        "restore_artifact_partial_prerequisites_ready": True,
        "rust_restore_execution_effects_packet_ready": True,
        "same_effects_python_rollback_visibility_ready": True,
        "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": True,
        "storage_artifact_handoff_still_blocked": True,
        "restore_partial_prereq_nonclaims_preserved": True,
    }
    assert summary["storage_artifact_handoff_current"][
        "storage_artifact_handoff_current_ready"
    ] is False
    assert summary["restore_after_effects_current"] == {
        "restore_after_effects_current_bound": True,
        "restore_after_effects_current_partial_progress_ready": True,
        "official_restore_worker_image_proof_ready": True,
        "rust_restore_execution_effects_packet_ready": True,
        "same_effects_python_rollback_visibility_ready": True,
        "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": True,
        "external_storage_signoff_for_restore_transfer_ready": False,
        "route_owner_manifest_restore_storage_flip_ready": False,
        "rollback_after_rust_restore_effects_ready": False,
        "rollback_after_rust_restore_effects_still_blocked": True,
        "restore_after_effects_rollback_current_ready": False,
        "uploads_extraction_owner_transfer_ready": False,
        "storage_artifact_handoff_still_blocked": True,
        "python_retirement_still_blocked": True,
        "restore_after_effects_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is True


def test_restore_after_effects_current_accepts_source_bound_rollback_packet():
    module = _load_module()
    summary = _summary(
        module,
        handoff_matrix_summary=_handoff_matrix_summary(),
        restore_after_effects_summary=_restore_after_effects_summary(),
        restore_after_effects_rollback_summary=(
            _restore_after_effects_rollback_summary()
        ),
    )

    assert summary["restore_after_effects_current"] == {
        "restore_after_effects_current_bound": True,
        "restore_after_effects_current_partial_progress_ready": True,
        "official_restore_worker_image_proof_ready": True,
        "rust_restore_execution_effects_packet_ready": True,
        "same_effects_python_rollback_visibility_ready": True,
        "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": True,
        "external_storage_signoff_for_restore_transfer_ready": False,
        "route_owner_manifest_restore_storage_flip_ready": False,
        "rollback_after_rust_restore_effects_ready": True,
        "rollback_after_rust_restore_effects_still_blocked": False,
        "restore_after_effects_rollback_current_ready": True,
        "uploads_extraction_owner_transfer_ready": False,
        "storage_artifact_handoff_still_blocked": True,
        "python_retirement_still_blocked": True,
        "restore_after_effects_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is True
    assert summary["storage_artifact_handoff_current"][
        "storage_artifact_handoff_current_ready"
    ] is False


def test_restore_after_effects_current_rejects_rollback_after_effects_overclaim():
    module = _load_module()
    after_effects = _restore_after_effects_summary()
    after_effects["restore_after_effects_gates"][
        "rollback_after_rust_restore_effects_ready"
    ] = True

    summary = _summary(
        module,
        handoff_matrix_summary=_handoff_matrix_summary(),
        restore_after_effects_summary=after_effects,
    )

    assert summary["restore_after_effects_current"][
        "restore_after_effects_current_partial_progress_ready"
    ] is False
    assert summary["restore_after_effects_current"][
        "rollback_after_rust_restore_effects_ready"
    ] is True
    assert summary["restore_after_effects_current"][
        "storage_artifact_handoff_still_blocked"
    ] is True


def test_backup_export_archive_storage_readiness_rejects_handoff_overclaim():
    module = _load_module()
    readiness = (
        REPO_ROOT / "rust/crates/api-shell/src/backup_export_archive_storage_readiness.rs"
    ).read_text()
    summary = _summary(
        module,
        backup_export_archive_storage_readiness_rs=readiness.replace(
            "old_python_backup_export_stop_writing_ready: false",
            "old_python_backup_export_stop_writing_ready: true",
            1,
        ),
    )

    archive_readiness = summary["backup_export_archive_storage_readiness"]
    assert archive_readiness["false_handoff_gates_preserved"] is False
    assert (
        archive_readiness["backup_export_archive_storage_readiness_ready"]
        is False
    )
    assert archive_readiness["cleanup_handoff_ready"] is False
    assert archive_readiness["storage_artifact_handoff_ready"] is False
    assert archive_readiness["python_retirement_ready"] is False
    assert (
        summary["stop_line"]["backup_export_archive_storage_readiness_ready"]
        is False
    )
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_backup_export_archive_storage_readiness_requires_summary_ref_shape_guard():
    module = _load_module()
    readiness = (
        REPO_ROOT / "rust/crates/api-shell/src/backup_export_archive_storage_readiness.rs"
    ).read_text()
    summary = _summary(
        module,
        backup_export_archive_storage_readiness_rs=readiness.replace(
            "restore_artifact_summary_ref_shape_ready(",
            "has_material_evidence(",
        ),
    )

    archive_readiness = summary["backup_export_archive_storage_readiness"]
    assert archive_readiness["material_archive_refs_guard_ready"] is False
    assert (
        archive_readiness["backup_export_archive_storage_readiness_ready"]
        is False
    )
    assert archive_readiness["cleanup_handoff_ready"] is False
    assert archive_readiness["storage_artifact_handoff_ready"] is False
    assert archive_readiness["python_retirement_ready"] is False
    assert (
        summary["stop_line"]["backup_export_archive_storage_readiness_ready"]
        is False
    )
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_backup_export_archive_storage_readiness_requires_identity_ref_guard():
    module = _load_module()
    readiness = (
        REPO_ROOT / "rust/crates/api-shell/src/backup_export_archive_storage_readiness.rs"
    ).read_text()
    summary = _summary(
        module,
        backup_export_archive_storage_readiness_rs=readiness.replace(
            "backup_artifact_refs_bind_identity(evidence)",
            "true",
            1,
        ).replace(
            "export_artifact_refs_bind_identity(evidence)",
            "true",
            1,
        ),
    )

    archive_readiness = summary["backup_export_archive_storage_readiness"]
    assert archive_readiness["material_archive_refs_guard_ready"] is False
    assert (
        archive_readiness["backup_export_archive_storage_readiness_ready"]
        is False
    )
    assert archive_readiness["cleanup_handoff_ready"] is False
    assert archive_readiness["storage_artifact_handoff_ready"] is False
    assert archive_readiness["python_retirement_ready"] is False
    assert (
        summary["stop_line"]["backup_export_archive_storage_readiness_ready"]
        is False
    )
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_backup_export_archive_storage_readiness_rejects_missing_probe_gate():
    module = _load_module()
    probe = (
        REPO_ROOT
        / "rust/crates/api-shell/src/bin/backup_export_archive_storage_readiness_probe.rs"
    ).read_text()
    summary = _summary(
        module,
        backup_export_archive_storage_readiness_probe_rs=probe.replace(
            "bound_evidence_and_refs_make_packet_ready_but_keep_handoff_false",
            "bound_evidence_and_refs_make_packet_ready",
            1,
        ),
    )

    archive_readiness = summary["backup_export_archive_storage_readiness"]
    assert archive_readiness["probe_ready"] is False
    assert (
        archive_readiness["backup_export_archive_storage_readiness_ready"]
        is False
    )
    assert archive_readiness["cleanup_handoff_ready"] is False
    assert archive_readiness["storage_artifact_handoff_ready"] is False
    assert archive_readiness["python_retirement_ready"] is False
    assert (
        summary["stop_line"]["backup_export_archive_storage_readiness_ready"]
        is False
    )
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_media_generated_image_storage_readiness_rejects_handoff_overclaim():
    module = _load_module()
    readiness = (
        REPO_ROOT / "rust/crates/api-shell/src/media_generated_image_storage_readiness.rs"
    ).read_text()
    summary = _summary(
        module,
        media_generated_image_storage_readiness_rs=readiness.replace(
            "generated_image_runtime_owner_ready: false",
            "generated_image_runtime_owner_ready: true",
            1,
        ),
    )

    media_readiness = summary["media_generated_image_storage_readiness"]
    assert media_readiness["false_handoff_gates_preserved"] is False
    assert (
        media_readiness["media_generated_image_storage_readiness_ready"]
        is False
    )
    assert media_readiness["generated_image_runtime_owner_ready"] is False
    assert media_readiness["public_media_route_owner_ready"] is True
    assert media_readiness["storage_artifact_handoff_ready"] is False
    assert media_readiness["python_retirement_ready"] is False
    assert (
        summary["stop_line"]["media_generated_image_storage_readiness_ready"]
        is False
    )
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_media_generated_image_storage_readiness_requires_summary_ref_shape_guard():
    module = _load_module()
    readiness = (
        REPO_ROOT / "rust/crates/api-shell/src/media_generated_image_storage_readiness.rs"
    ).read_text()
    summary = _summary(
        module,
        media_generated_image_storage_readiness_rs=readiness.replace(
            "restore_artifact_summary_ref_shape_ready(",
            "has_material_evidence(",
        ),
    )

    media_readiness = summary["media_generated_image_storage_readiness"]
    assert media_readiness["material_media_generated_image_refs_guard_ready"] is False
    assert (
        media_readiness["media_generated_image_storage_readiness_ready"]
        is False
    )
    assert media_readiness["generated_image_runtime_owner_ready"] is False
    assert media_readiness["public_media_route_owner_ready"] is True
    assert media_readiness["storage_artifact_handoff_ready"] is False
    assert media_readiness["python_retirement_ready"] is False
    assert (
        summary["stop_line"]["media_generated_image_storage_readiness_ready"]
        is False
    )
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_media_generated_image_storage_readiness_requires_checksum_identity_guard():
    module = _load_module()
    readiness = (
        REPO_ROOT / "rust/crates/api-shell/src/media_generated_image_storage_readiness.rs"
    ).read_text()
    summary = _summary(
        module,
        media_generated_image_storage_readiness_rs=readiness.replace(
            "has_material_evidence(&evidence.content_checksum)",
            "true",
        ).replace(
            ".contains(&media.content_checksum)",
            ".contains(&media.storage_path)",
        ).replace(
            ".contains(&generated.content_checksum)",
            ".contains(&generated.storage_path)",
        ),
    )

    media_readiness = summary["media_generated_image_storage_readiness"]
    assert media_readiness["material_media_generated_image_refs_guard_ready"] is False
    assert (
        media_readiness["media_generated_image_storage_readiness_ready"]
        is False
    )
    assert media_readiness["cleanup_handoff_ready"] is False
    assert media_readiness["storage_artifact_handoff_ready"] is False
    assert media_readiness["python_retirement_ready"] is False
    assert (
        summary["stop_line"]["media_generated_image_storage_readiness_ready"]
        is False
    )
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_media_generated_image_storage_readiness_requires_delete_absence_evidence():
    module = _load_module()
    readiness = (
        REPO_ROOT / "rust/crates/api-shell/src/media_generated_image_storage_readiness.rs"
    ).read_text()
    summary = _summary(
        module,
        media_generated_image_storage_readiness_rs=readiness.replace(
            "current_media_upload_delete_absence_evidence",
            "current_media_upload_delete_evidence",
        ),
    )

    media_readiness = summary["media_generated_image_storage_readiness"]
    assert media_readiness["media_upload_delete_absence_ready"] is False
    assert (
        media_readiness["media_generated_image_storage_readiness_ready"]
        is False
    )
    assert media_readiness["generated_image_runtime_owner_ready"] is False
    assert media_readiness["public_media_route_owner_ready"] is True
    assert media_readiness["storage_artifact_handoff_ready"] is False
    assert media_readiness["python_retirement_ready"] is False
    assert (
        summary["stop_line"]["media_generated_image_storage_readiness_ready"]
        is False
    )
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_media_generated_image_storage_readiness_rejects_missing_probe_gate():
    module = _load_module()
    probe = (
        REPO_ROOT
        / "rust/crates/api-shell/src/bin/media_generated_image_storage_readiness_probe.rs"
    ).read_text()
    summary = _summary(
        module,
        media_generated_image_storage_readiness_probe_rs=probe.replace(
            "bound_evidence_and_refs_make_packet_ready_but_keep_handoff_false",
            "bound_evidence_and_refs_make_packet_ready",
            1,
        ),
    )

    media_readiness = summary["media_generated_image_storage_readiness"]
    assert media_readiness["probe_ready"] is False
    assert (
        media_readiness["media_generated_image_storage_readiness_ready"]
        is False
    )
    assert media_readiness["generated_image_runtime_owner_ready"] is False
    assert media_readiness["public_media_route_owner_ready"] is True
    assert media_readiness["storage_artifact_handoff_ready"] is False
    assert media_readiness["python_retirement_ready"] is False
    assert (
        summary["stop_line"]["media_generated_image_storage_readiness_ready"]
        is False
    )
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_storage_artifact_blocker_readiness_rejects_handoff_overclaim():
    module = _load_module()
    readiness = (
        REPO_ROOT / "rust/crates/api-shell/src/storage_artifact_blocker_readiness.rs"
    ).read_text()
    summary = _summary(
        module,
        storage_artifact_blocker_readiness_rs=readiness.replace(
            "storage_artifact_handoff_ready: false",
            "storage_artifact_handoff_ready: true",
            1,
        ),
    )

    blocker_readiness = summary["storage_artifact_blocker_readiness"]
    assert blocker_readiness["false_handoff_gates_preserved"] is False
    assert blocker_readiness["storage_artifact_blocker_readiness_ready"] is False
    assert blocker_readiness["storage_artifact_handoff_ready"] is False
    assert blocker_readiness["cleanup_handoff_ready"] is False
    assert blocker_readiness["python_retirement_ready"] is False
    assert (
        summary["stop_line"]["storage_artifact_blocker_readiness_ready"]
        is False
    )
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_storage_artifact_blocker_readiness_requires_summary_ref_shape_guard():
    module = _load_module()
    readiness = (
        REPO_ROOT / "rust/crates/api-shell/src/storage_artifact_blocker_readiness.rs"
    ).read_text()
    summary = _summary(
        module,
        storage_artifact_blocker_readiness_rs=readiness.replace(
            "restore_artifact_summary_ref_shape_ready(",
            "has_material_evidence(",
        ),
    )

    blocker_readiness = summary["storage_artifact_blocker_readiness"]
    assert blocker_readiness["material_audit_refs_guard_ready"] is False
    assert blocker_readiness["storage_artifact_blocker_readiness_ready"] is False
    assert blocker_readiness["storage_artifact_handoff_ready"] is False
    assert blocker_readiness["cleanup_handoff_ready"] is False
    assert blocker_readiness["python_retirement_ready"] is False
    assert (
        summary["stop_line"]["storage_artifact_blocker_readiness_ready"]
        is False
    )
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_storage_artifact_blocker_readiness_requires_delete_absence_context():
    module = _load_module()
    readiness = (
        REPO_ROOT / "rust/crates/api-shell/src/storage_artifact_blocker_readiness.rs"
    ).read_text()
    summary = _summary(
        module,
        storage_artifact_blocker_readiness_rs=readiness.replace(
            "media_upload_delete_absence_context_ready",
            "media_upload_delete_context_ready",
        ),
    )

    blocker_readiness = summary["storage_artifact_blocker_readiness"]
    assert blocker_readiness["blocker_packet_shape_ready"] is False
    assert blocker_readiness["storage_artifact_blocker_readiness_ready"] is False
    assert blocker_readiness["storage_artifact_handoff_ready"] is False
    assert blocker_readiness["cleanup_handoff_ready"] is False
    assert blocker_readiness["python_retirement_ready"] is False
    assert (
        summary["stop_line"]["storage_artifact_blocker_readiness_ready"]
        is False
    )
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_storage_artifact_blocker_readiness_rejects_missing_probe_gate():
    module = _load_module()
    probe = (
        REPO_ROOT
        / "rust/crates/api-shell/src/bin/storage_artifact_blocker_readiness_probe.rs"
    ).read_text()
    summary = _summary(
        module,
        storage_artifact_blocker_readiness_probe_rs=probe.replace(
            "sample_blocker_packet_stays_below_handoff_and_retirement",
            "sample_blocker_packet_is_ready",
            1,
        ),
    )

    blocker_readiness = summary["storage_artifact_blocker_readiness"]
    assert blocker_readiness["probe_ready"] is False
    assert blocker_readiness["storage_artifact_blocker_readiness_ready"] is False
    assert blocker_readiness["storage_artifact_handoff_ready"] is False
    assert blocker_readiness["cleanup_handoff_ready"] is False
    assert blocker_readiness["python_retirement_ready"] is False
    assert (
        summary["stop_line"]["storage_artifact_blocker_readiness_ready"]
        is False
    )
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_restore_partial_prereqs_reject_missing_nonclaims():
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


def test_storage_artifact_handoff_summary_rejects_missing_domain_evidence():
    module = _load_module()
    summary = _summary(
        module,
        storage_artifact_handoff_summary=_storage_artifact_handoff_summary(
            domain_overrides={"cleanup_authority": {"evidence_ref": ""}},
        ),
    )

    assert summary["storage_artifact_handoff_current"][
        "all_storage_domains_handoff_ready"
    ] is False
    assert summary["storage_artifact_handoff_current"][
        "storage_artifact_handoff_current_ready"
    ] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is True


def test_storage_artifact_handoff_summary_rejects_missing_rollback_discoverability():
    module = _load_module()
    summary = _summary(
        module,
        storage_artifact_handoff_summary=_storage_artifact_handoff_summary(
            stop_line={
                "storage_artifact_handoff_ready": True,
                "cleanup_handoff_evidence_summary_ready": True,
                "route_owner_manifest_storage_flip_ready": True,
                "storage_approval_verdict_ready": True,
                "rollback_discoverability_ready": False,
            },
        ),
    )

    assert summary["storage_artifact_handoff_current"][
        "rollback_discoverability_ready"
    ] is False
    assert summary["storage_artifact_handoff_current"][
        "handoff_dependency_chain_ready"
    ] is False
    assert summary["storage_artifact_handoff_current"][
        "storage_artifact_handoff_current_ready"
    ] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is True


def test_storage_artifact_handoff_summary_rejects_downstream_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        storage_artifact_handoff_summary=_storage_artifact_handoff_summary(
            non_claims=["Storage/artifact handoff proves broad public /api cutover."],
        ),
    )

    assert summary["storage_artifact_handoff_current"][
        "storage_artifact_nonclaims_preserved"
    ] is False
    assert summary["storage_artifact_handoff_current"][
        "storage_artifact_handoff_current_ready"
    ] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is True


def test_phase5_blocker_missing_storage_subaudit_reference_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "scripts/audit_backend_rust_media_owner_truth.py",
            "removed_media_owner_truth.py",
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_phase5_blocker_missing_followup_audit_reference_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "scripts/audit_backend_rust_backup_restore_followup_truth.py",
            "removed_backup_restore_followup_truth.py",
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_phase5_blocker_missing_backup_public_helper_audit_reference_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "scripts/audit_backend_rust_backup_public_helper_truth.py",
            "removed_backup_public_helper_truth.py",
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_route_owner_manifest_missing_python_storage_boundary_fails_audit():
    module = _load_module()
    manifest = (
        REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
    ).read_text()
    summary = _summary(
        module,
        route_owner_manifest=manifest.replace(
            "storage/artifact ownership remains Python until storage ADR approval",
            "storage ownership is approved",
            1,
        ),
    )

    assert summary["stop_line"]["route_owner_manifest_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False




def test_phase5_blocker_missing_phase_e_batch_b_prep_truth_reference_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "scripts/audit_backend_rust_phase_e_batch_b_prep_truth.py",
            "removed_phase_e_batch_b_prep_truth.py",
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_phase5_blocker_missing_generated_image_runtime_residual_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "generated-image runtime, media auto-tag/Vision side effects, rollback discoverability, archive layout, restore safety, and cleanup authority remain Python-owned/pending",
            "generated-image runtime handoff proof",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_phase5_blocker_missing_restore_filename_guard_context_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            " plus its route-level non-basename archive filename guard before service lookup",
            "",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_phase5_blocker_missing_backup_public_read_review_evidence_reference_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "scripts/audit_backend_rust_backup_public_read_review_evidence.py",
            "removed_backup_public_read_review_evidence.py",
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_phase5_blocker_missing_backup_public_read_live_rollback_reference_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "scripts/audit_backend_rust_backup_public_read_live_rollback.py",
            "removed_backup_public_read_live_rollback.py",
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_phase5_blocker_missing_backup_writer_feasibility_reference_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "scripts/audit_backend_rust_batch_a_backup_writer_feasibility.py",
            "removed_backup_writer_feasibility.py",
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_readme_missing_backup_public_read_review_evidence_nonclaim_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "The reviewer-facing backup public-read evidence audit is **not** broad public\n  `/api` cutover",
            "The reviewer-facing backup public-read evidence audit is **not** route expansion",
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_readme_missing_backup_public_read_live_rollback_audit_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_backup_public_read_live_rollback.py`",
            "`removed_backup_public_read_live_rollback.py`",
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_readme_missing_backup_writer_feasibility_audit_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_batch_a_backup_writer_feasibility.py`",
            "`removed_backup_writer_feasibility.py`",
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_phase5_blocker_missing_executable_suite_wording_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "approval-pending stop lines executable",
            "approval-pending stop lines summarized",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_phase5_blocker_missing_live_cleanup_field_evidence_wording_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "helper materializers, live cleanup field evidence, reviewer-facing narrow backup public-read evidence",
            "helper materializers, reviewer-facing narrow backup public-read evidence",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_phase5_blocker_missing_live_cleanup_truthful_statement_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "The cleanup-authority live field evidence now records current Python\n  worker-backed cleanup execution against live storage mounts, but that\n  evidence proves present Python ownership only, not cleaner-handoff /\n  old-cleaner-disablement proof completion or storage/artifact handoff.",
            "cleanup field evidence summarized elsewhere.",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_phase5_blocker_missing_tmp_compose_scope_statement_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "That recorded probe is specific to the current `blackbox-rust-drill` tmp\n  compose stack, whose worker bind-mounts\n  `/tmp/blackbox-rust-drill/storage` into `/app/backend/storage`.\n",
            "",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_phase5_blocker_missing_repair_followup_statement_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            ".omx/artifacts/tmp-drill-live-repair-attempt-20260407T093410Z/",
            ".omx/artifacts/removed-live-repair-attempt/",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_phase5_blocker_missing_fresh_refresh_statement_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "A fresh same-stack refresh recorded under\n  `.omx/artifacts/cleanup-authority-live-field-evidence-20260407-refresh/`",
            "A later runtime context recorded under\n  `.omx/artifacts/removed-cleanup-refresh/`",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_phase5_blocker_missing_storage_visibility_split_statement_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "That same refresh also records the current Python storage-visible services\n  `blackbox-rust-drill-blackbox-api-1`,\n  `blackbox-rust-drill-blackbox-worker-1`, and\n  `blackbox-rust-drill-blackbox-scheduler-1` still bind-mounted\n  `/tmp/blackbox-rust-drill/storage` into `/app/backend/storage`, while\n  the current Rust services\n  `blackbox-rust-drill-blackbox-rust-api-1`,\n  `blackbox-rust-drill-blackbox-rust-memory-writeback-worker-1`, and\n  `blackbox-rust-drill-blackbox-rust-memory-rebuild-worker-1` had no\n  `/app/backend/storage` bind mount in `docker inspect`.\n",
            "",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_phase5_blocker_missing_resolved_compose_shape_context_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "optional Rust cleanup-owner candidate scaffold,\n  and the optional resolved compose storage visibility nested as\n  preparation-only context and scaffold-only compose shape rather than live\n  docker inspect evidence or owner-switch proof.",
            "optional compose visibility",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_phase5_blocker_missing_export_contract_stopline_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "gateway exact-match public trigger + download traffic can now land on Rust while storage/artifact ownership remains Python",
            "repo-side public export contract is enough",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_phase5_blocker_missing_top_level_export_ingress_stopline_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "Rust public API now exposes the trigger contract, and exact-match shipped\n  trigger + download ingress can now land on Rust while storage/artifact\n  ownership still remains Python.",
            "Rust public API exposes some export contract changes.",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_phase5_blocker_missing_export_rollback_supplement_truth_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "the separate rollback-supplement Rust-produced export job/list/download",
            "the same Rust-produced export job/list/download",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_phase5_blocker_missing_backup_rollback_supplement_truth_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "the separate rollback-supplement Rust-produced backup job/list/restore trigger",
            "the same Rust-produced backup job/list/restore trigger",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_readme_missing_storage_blocker_truth_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_storage_artifact_blocker_truth.py`",
            "`removed_storage_artifact_blocker_truth.py`",
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_readme_missing_export_rollback_supplement_truth_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "the separate rollback-supplement Rust-produced export job",
            "the same Rust-produced export job",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_readme_missing_backup_rollback_supplement_truth_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "rollback-supplement job status and",
            "same-artifact job status and",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False




def test_readme_missing_phase_e_batch_b_prep_truth_reference_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_phase_e_batch_b_prep_truth.py`",
            "`removed_phase_e_batch_b_prep_truth.py`",
            2,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False

def test_readme_missing_export_contract_stopline_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "not export handoff proof while the shipped path remains a narrow split",
            "repo-side contract alone settles the outcome",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_readme_missing_resolved_compose_shape_context_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "optional Rust cleanup-owner candidate scaffold remains preparation-only\n"
            "   context rather than live docker inspect evidence, the optional resolved compose\n"
            "   storage visibility remains scaffold-only compose shape rather than live\n"
            "   docker inspect evidence, and therefore there is still no truthful live\n"
            "   cleanup-handoff proof runner.",
            "optional compose visibility exists",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_readme_missing_storage_visibility_split_reference_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "That same refresh records the current Python storage-visible services\n"
            "   `blackbox-rust-drill-blackbox-api-1`,\n"
            "   `blackbox-rust-drill-blackbox-worker-1`, and\n"
            "   `blackbox-rust-drill-blackbox-scheduler-1` plus current Rust services\n"
            "   `blackbox-rust-drill-blackbox-rust-api-1`,\n"
            "   `blackbox-rust-drill-blackbox-rust-memory-writeback-worker-1`, and\n"
            "   `blackbox-rust-drill-blackbox-rust-memory-rebuild-worker-1`,\n"
            "   `blackbox-rust-drill-blackbox-rust-export-worker-1`, and\n"
            "   `blackbox-rust-drill-blackbox-rust-backup-worker-1` all sharing the same\n"
            "   `/app/backend/storage` bind mount source in `docker inspect`.\n",
            "",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_verification_missing_storage_blocker_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "does **not** prove backup/export/restore runtime or archive/storage\n  ownership handoff",
            "export/restore state",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_verification_missing_export_contract_stopline_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "so the shipped storage/artifact handoff is still incomplete.",
            "repo-side contract alone settles shipped ownership.",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_verification_missing_live_cleanup_evidence_reference_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "`audit_backend_rust_cleanup_authority_live_evidence.py`,\n`audit_backend_rust_media_owner_truth.py`,",
            "`removed_cleanup_authority_live_evidence.py`,\n`audit_backend_rust_media_owner_truth.py`,",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_verification_missing_storage_section_live_cleanup_reference_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "`audit_backend_rust_cleanup_authority_truth.py`,\n`audit_backend_rust_cleanup_authority_live_evidence.py`,\n`audit_backend_rust_media_owner_truth.py`,",
            "removed_cleanup_authority_live_evidence.py",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_verification_missing_backup_public_read_live_rollback_reference_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "audit_backend_rust_backup_public_read_live_rollback.py",
            "removed_backup_public_read_live_rollback.py",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_verification_missing_export_rollback_supplement_truth_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "the separate rollback-supplement Rust-produced export job",
            "the same Rust-produced export job",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_verification_missing_backup_rollback_supplement_truth_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "the separate rollback-supplement Rust-produced backup job",
            "the same Rust-produced backup job",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False




def test_verification_missing_phase_e_batch_b_prep_truth_reference_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    needle = "audit_backend_rust_phase_e_batch_b_prep_truth.py"
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            needle,
            "removed_phase_e_batch_b_prep_truth.py",
            verification.count(needle),
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False

def test_readme_missing_repaired_cleanup_context_reference_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "same-stack repaired cleanup\n  live boot/repair operational context without turning it into handoff proof",
            "later runtime context",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_readme_missing_fresh_refresh_operational_context_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "fresh healthy-at-probe refresh now sits alongside that same-stack",
            "later runtime context now sits alongside that same-stack",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_verification_missing_repaired_cleanup_context_reference_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "later same-stack repaired live boot/repair operational context",
            "later runtime context",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_verification_missing_fresh_refresh_reference_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "healthy-at-probe refresh from\n`.omx/artifacts/cleanup-authority-live-field-evidence-20260407-refresh/`.",
            "later runtime context from\n`.omx/artifacts/removed-cleanup-refresh/`.",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_verification_missing_storage_visibility_split_reference_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "It also keeps the current shared-storage visibility\nexplicit: the Python storage-visible services and the current Rust services\nall share `/app/backend/storage` from `/tmp/blackbox-rust-drill/storage` in\n`docker inspect`.",
            "different storage visibility summary",
            2,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_verification_missing_resolved_compose_shape_context_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "The optional Rust cleanup owner candidate mount scaffold only makes the\nrepo-side override shape express candidate Rust storage visibility for future\ndrills. The optional Rust export/backup/restore artifact worker storage scaffold only\nmakes the repo-side override shape express the shared-storage precondition\nacross Rust public artifact serving, Rust artifact workers, and Python\nrollback/discoverability services for a later isolated shipped-worker artifact\nproof. The optional resolved compose storage visibility only records the\nscaffold-only compose shape for that generated pair; none of these options by\nitself flips owner truth, proves live shipped-worker artifact writes, proves\nPython stop-writing, disables Python cleanup, or creates rollback evidence.",
            "optional compose visibility exists",
            2,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_phase5_blocker_missing_cleanup_missing_primitives_reference_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "scripts/audit_backend_rust_cleanup_handoff_missing_primitives.py",
            "removed_cleanup_handoff_missing_primitives.py",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_readme_missing_cleanup_missing_primitives_nonclaim_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "The cleanup-handoff missing-primitives audit is **not** cleanup-handoff /\n  old-cleaner-disablement proof completion, **not** a live Rust cleanup owner\n  switch, **not** storage/artifact ownership handoff, **not** Phase 5\n  decommission, and **not** Python retirement.",
            "The cleanup-handoff missing-primitives audit is informative only",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_verification_missing_cleanup_missing_primitives_context_fails_audit():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "The optional Rust cleanup-owner candidate scaffold\nremains preparation-only context, the optional resolved compose storage\nvisibility remains scaffold-only compose shape rather than live docker inspect\nevidence, and the optional live docker inspect shared-storage mount evidence is\nmount evidence only rather than artifact-write proof, Python stop-writing proof,\nrollback proof, cleanup-handoff completion, or storage/artifact ownership\ntransfer.",
            "optional Rust cleanup-owner candidate mount scaffold",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_verification_missing_restore_filename_guard_context_fails_audit():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "with the restore-start helper rejecting non-basename archive filenames before ownership gate/service lookup/enqueue and Rust public upload resolving common image/pdf/video/audio byte signatures before the DB boundary",
            "with Rust public upload resolving common image/pdf/video/audio byte signatures before the DB boundary",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_verification_missing_generated_image_rollback_visibility_prepare_fails_audit():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()
    rollback_visibility_phrase = (
        "generated-image rollback visibility prepare evidence as prep-only "
        "delete-request materialization"
    )
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            rollback_visibility_phrase,
            "generated-image rollback visibility handoff proof",
            verification.count(rollback_visibility_phrase),
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False



def test_phase5_blocker_missing_post_handoff_rollback_boundary_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "The top-level storage/artifact blocker therefore still treats the current",
            "Removed top-level blocker phrasing",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_readme_missing_post_handoff_rollback_boundary_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "rollback-capable control",
            "narrow cleanup context",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False


def test_verification_missing_post_handoff_rollback_boundary_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "rollback discoverability after a real handoff or a rollback-capable control plane; that future claim still requires a dedicated post-handoff cleanup rollback drill artifact.",
            "It also keeps current cleanup context narrow.",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["storage_artifact_blocker_truth_ready"] is False
