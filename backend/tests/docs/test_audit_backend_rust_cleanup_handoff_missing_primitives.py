from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "audit_backend_rust_cleanup_handoff_missing_primitives.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_cleanup_handoff_missing_primitives",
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
        "storage_migration_adr": (
            REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
        ).read_text(),
        "storage_mixed_drill": (
            REPO_ROOT / "docs/backend-rust/storage-mixed-old-new-artifact-drill-20260331.md"
        ).read_text(),
        "live_field_evidence": (
            REPO_ROOT / "docs/backend-rust/cleanup-authority-live-field-evidence-20260407.md"
        ).read_text(),
        "route_owner_approval_packet": (
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        "route_owner_manifest": (
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        "phase5_blockers": (
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "tmp_drill_helper": (
            REPO_ROOT / "scripts/prepare_backend_rust_tmp_drill_stack.py"
        ).read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
        "cleanup_handoff_evidence_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/cleanup_handoff_evidence.rs"
        ).read_text(),
        "cleanup_missing_primitives_readiness_rs": (
            REPO_ROOT
            / "rust/crates/api-shell/src/cleanup_missing_primitives_readiness.rs"
        ).read_text(),
        "cleanup_missing_primitives_readiness_probe_rs": (
            REPO_ROOT
            / "rust/crates/api-shell/src/bin/cleanup_missing_primitives_readiness_probe.rs"
        ).read_text(),
        "cleanup_partial_artifact_matrix_readiness_rs": (
            REPO_ROOT
            / "rust/crates/api-shell/src/cleanup_partial_artifact_matrix_readiness.rs"
        ).read_text(),
        "cleanup_partial_artifact_matrix_readiness_probe_rs": (
            REPO_ROOT
            / "rust/crates/api-shell/src/bin/cleanup_partial_artifact_matrix_readiness_probe.rs"
        ).read_text(),
        "cleanup_quarantine_rollback_drill_evidence_rs": (
            REPO_ROOT
            / "rust/crates/api-shell/src/bin/cleanup_quarantine_rollback_drill_evidence.rs"
        ).read_text(),
        "api_shell_app_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/app.rs"
        ).read_text(),
        "api_shell_lib_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/lib.rs"
        ).read_text(),
        "api_shell_candidate_write_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
        ).read_text(),
        "api_shell_media_upload_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/media_upload.rs"
        ).read_text(),
        "rust_candidate_write_py": (
            REPO_ROOT / "backend/app/services/rust_candidate_write.py"
        ).read_text(),
        "cleanup_handoff_summary": None,
        "export_cleanup_disabled_window_summary": None,
        "restore_handoff_summary": None,
        "media_summary": None,
        "cleanup_authority_summary": None,
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_repo_cleanup_handoff_missing_primitives_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "storage_migration_adr_ready": True,
        "storage_mixed_drill_ready": True,
        "live_field_evidence_ready": True,
        "route_owner_approval_packet_ready": True,
        "route_owner_manifest_ready": True,
        "phase5_blockers_ready": True,
        "backend_rust_readme_ready": True,
        "tmp_drill_helper_ready": True,
        "verification_evidence_ready": True,
        "cleanup_handoff_evidence_gate_ready": True,
        "cleanup_missing_primitives_readiness_probe_ready": True,
        "cleanup_quarantine_rollback_drill_evidence_ready": True,
        "cleanup_partial_artifact_matrix_readiness_ready": True,
        "cleanup_handoff_missing_primitives_ready": True,
    }
    assert summary["files"]["cleanup_missing_primitives_readiness_rs"] == (
        "rust/crates/api-shell/src/cleanup_missing_primitives_readiness.rs"
    )
    assert summary["files"]["cleanup_missing_primitives_readiness_probe_rs"] == (
        "rust/crates/api-shell/src/bin/cleanup_missing_primitives_readiness_probe.rs"
    )
    assert summary["files"]["cleanup_partial_artifact_matrix_readiness_rs"] == (
        "rust/crates/api-shell/src/cleanup_partial_artifact_matrix_readiness.rs"
    )
    assert summary["files"]["cleanup_partial_artifact_matrix_readiness_probe_rs"] == (
        "rust/crates/api-shell/src/bin/cleanup_partial_artifact_matrix_readiness_probe.rs"
    )
    assert summary["files"]["cleanup_quarantine_rollback_drill_evidence_rs"] == (
        "rust/crates/api-shell/src/bin/cleanup_quarantine_rollback_drill_evidence.rs"
    )
    assert summary["cleanup_quarantine_rollback_drill_evidence"] == {
        "cleanup_quarantine_rollback_drill_evidence_ready": True,
        "all_artifact_classes_drilled": True,
        "route_tests_ready": True,
        "missing_primitives_readiness_binding_ready": True,
        "pre_handoff_only_boundary_preserved": True,
        "evidence_ref": (
            "rust/crates/api-shell/src/bin/cleanup_quarantine_rollback_drill_evidence.rs"
        ),
        "readiness_ref": (
            "rust/crates/api-shell/src/cleanup_missing_primitives_readiness.rs"
        ),
        "route_test_ref": "rust/crates/api-shell/src/app.rs",
        "rollback_discoverability_after_real_handoff_ready": False,
        "cleanup_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "broad_public_api_cutover_ready": False,
        "python_retirement_ready": False,
        "non_claim": (
            "All-class cleanup quarantine rollback drill is pre-handoff filesystem "
            "safety evidence only; it does not prove real post-handoff rollback "
            "discoverability, cleanup handoff, storage/artifact handoff, broad /api, "
            "Phase 5, or Python retirement."
        ),
    }
    assert summary["checks"]["cleanup_quarantine_rollback_drill_evidence"] == (
        summary["cleanup_quarantine_rollback_drill_evidence"]
    )
    assert summary["cleanup_missing_primitives_readiness_probe"] == {
        "cleanup_missing_primitives_readiness_probe_ready": True,
        "materializer_shape_ready": True,
        "missing_primitives_truth_bound": True,
        "false_handoff_gates_preserved": True,
        "nonclaims_preserved": True,
        "probe_ready": True,
        "readiness_ref": (
            "rust/crates/api-shell/src/cleanup_missing_primitives_readiness.rs"
        ),
        "probe_ref": (
            "rust/crates/api-shell/src/bin/cleanup_missing_primitives_readiness_probe.rs"
        ),
        "cleanup_handoff_evidence_summary_ready": False,
        "cleanup_authority_handoff_ready": False,
        "old_python_cleanup_disabled_ready": False,
        "storage_artifact_handoff_ready": False,
        "route_owner_manifest_storage_flip_ready": False,
        "external_storage_signoff_verdict_ready": False,
        "rollback_discoverability_after_real_handoff_ready": False,
        "broad_public_api_cutover_ready": False,
        "python_retirement_ready": False,
        "non_claim": (
            "Cleanup missing-primitives readiness probe is Rust blocker-shape "
            "evidence only; it does not prove cleanup authority handoff, old "
            "Python cleanup disablement, storage/artifact handoff, route-owner "
            "manifest storage flip, external storage sign-off, rollback "
            "discoverability after real handoff, broad /api cutover, or Python "
            "retirement."
        ),
    }
    assert summary["checks"]["cleanup_missing_primitives_readiness_probe"] == (
        summary["cleanup_missing_primitives_readiness_probe"]
    )
    assert summary["cleanup_partial_artifact_matrix_readiness"] == {
        "cleanup_partial_artifact_matrix_readiness_ready": True,
        "required_artifact_classes_complete": True,
        "all_artifact_classes_write_discover_ready": True,
        "artifact_status_identity_guard_ready": True,
        "required_missing_primitives_preserved": True,
        "cleanup_partial_artifact_matrix_packet_ready": True,
        "material_matrix_refs_guard_ready": True,
        "false_handoff_gates_preserved": True,
        "nonclaims_preserved": True,
        "probe_ready": True,
        "readiness_ref": (
            "rust/crates/api-shell/src/cleanup_partial_artifact_matrix_readiness.rs"
        ),
        "probe_ref": (
            "rust/crates/api-shell/src/bin/cleanup_partial_artifact_matrix_readiness_probe.rs"
        ),
        "old_owner_stop_writing_ready": False,
        "old_python_cleanup_disabled_ready": False,
        "rollback_discoverability_after_real_handoff_ready": False,
        "external_storage_signoff_verdict_ready": False,
        "cleanup_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "route_owner_manifest_storage_flip_ready": False,
        "broad_public_api_cutover_ready": False,
        "phase5_decommission_ready": False,
        "python_retirement_ready": False,
        "non_claim": (
            "Cleanup partial artifact matrix readiness is Rust all-class "
            "write/discover evidence only; it does not prove old-owner "
            "stop-writing, old cleaner disablement, rollback discoverability after "
            "real handoff, external sign-off, cleanup handoff, storage/artifact "
            "handoff, route-owner manifest storage flip, broad /api, Phase 5, or "
            "Python retirement."
        ),
    }
    assert summary["checks"]["cleanup_partial_artifact_matrix_readiness"] == (
        summary["cleanup_partial_artifact_matrix_readiness"]
    )
    assert summary["proof_runner_supported"] is False
    assert summary["cleanup_handoff_current_summary"] == {
        "cleanup_handoff_evidence_summary_ready": False,
        "all_artifact_classes_cleanup_handoff_ready": False,
        "old_cleanup_path_disabled_observations_ready": False,
        "rollback_discoverability_after_real_handoff_ready": False,
        "external_storage_signoff_verdict_ready": False,
        "route_owner_manifest_storage_flip_ready": False,
        "storage_migration_adr_approval_ready": False,
        "cleanup_handoff_nonclaims_preserved": False,
    }
    assert summary["export_cleanup_disabled_window_current_summary"] == {
        "export_cleanup_disabled_window_current_summary_ready": False,
        "fresh_candidate_ready": False,
        "published_acceptance_boundary_preserved": False,
        "packet_nonclaims_preserved": False,
    }
    assert summary["restore_handoff_current_summary"] == {
        "restore_handoff_evidence_current_ready": False,
        "restore_handoff_packet_current_ready": False,
        "restore_worker_runtime_unit_current_ready": False,
        "restore_live_probe_observation_ready": False,
        "restore_stage_swap_plan_current_ready": False,
        "restore_status_closeout_parity_evidence_ready": False,
        "restore_in_flight_rollback_policy_evidence_ready": False,
        "rollback_after_rust_restore_effects_evidence_ready": False,
        "restore_handoff_dependency_chain_ready": False,
        "restore_handoff_nonclaims_preserved": False,
    }
    assert summary["media_current_summary"] == {
        "media_current_ready": False,
        "metadata_list_exception_ready": False,
        "candidate_write_helper_boundary_ready": False,
        "route_family_storage_boundary_ready": False,
        "media_dependency_chain_ready": False,
        "media_nonclaims_preserved": False,
    }
    assert summary["cleanup_authority_current_summary"] == {
        "cleanup_authority_current_ready": False,
        "old_python_cleaner_disabled_ready": False,
        "rust_cleanup_execution_ready": False,
        "path_and_same_user_confinement_ready": False,
        "rollback_discoverability_ready": False,
        "cleanup_authority_dependency_chain_ready": False,
        "cleanup_authority_nonclaims_preserved": False,
    }
    assert [item["id"] for item in summary["missing_primitives"]] == [
        "new_owner_writes_every_artifact_class",
        "old_owner_stops_creating_new_artifacts",
        "old_cleanup_path_disabled",
        "rollback_discoverability_after_real_handoff",
        "external_storage_signoff_verdict",
    ]
    backup_evidence = summary["per_artifact_cleanup_evidence"]["backup_artifact"]
    assert backup_evidence["rust_write_ready"] is False
    assert backup_evidence["rust_discover_or_serve_ready"] is False
    assert backup_evidence["old_owner_stop_writing_ready"] is False
    assert backup_evidence["old_cleanup_path_disabled_ready"] is False
    assert backup_evidence["no_duplicate_deletion_or_orphan_ready"] is False
    assert backup_evidence["artifact_class_cleanup_handoff_ready"] is False
    assert backup_evidence["write_evidence"] is None
    assert backup_evidence["rollback_discover_or_serve_evidence"] is None
    assert backup_evidence["evidence"] is None
    assert "does not prove global cleanup authority handoff" in backup_evidence["non_claim"]
    export_evidence = summary["per_artifact_cleanup_evidence"]["export_artifact"]
    assert export_evidence["rust_write_ready"] is False
    assert export_evidence["rust_discover_or_serve_ready"] is False
    assert export_evidence["old_owner_stop_writing_ready"] is False
    assert export_evidence["old_cleanup_path_disabled_ready"] is False
    assert export_evidence["cleanup_disabled_candidate_ready"] is False
    assert export_evidence["no_duplicate_deletion_or_orphan_ready"] is False
    assert export_evidence["artifact_class_cleanup_handoff_ready"] is False
    assert export_evidence["write_evidence"] is None
    assert export_evidence["rollback_discover_or_serve_evidence"] is None
    assert export_evidence["cleanup_candidate_evidence"] is None
    assert export_evidence["evidence"] is None
    assert "does not prove the published accepted export artifact cleanup path" in export_evidence[
        "non_claim"
    ]
    restore_evidence = summary["per_artifact_cleanup_evidence"]["restore_artifact"]
    assert restore_evidence["rust_write_ready"] is False
    assert restore_evidence["rust_discover_or_serve_ready"] is False
    assert restore_evidence["old_owner_stop_writing_ready"] is False
    assert restore_evidence["restore_no_dual_consumer_guard_ready"] is True
    assert restore_evidence["python_old_restore_consumer_shutdown_guard_ready"] is True
    assert restore_evidence["restore_handoff_evidence_packet_ready"] is True
    assert restore_evidence["python_old_restore_consumer_shutdown_proof_ready"] is False
    assert restore_evidence["old_cleanup_path_disabled_ready"] is False
    assert (
        restore_evidence["evidence"]
        == "scripts/audit_backend_rust_restore_no_dual_consumer_truth.py"
    )
    assert (
        restore_evidence["handoff_evidence"]
        == "scripts/audit_backend_rust_restore_handoff_evidence_truth.py"
    )
    assert "guard-only" in summary["per_artifact_cleanup_evidence"][
        "global_cleanup_authority"
    ]["reason"]
    assert "unit-level old-consumer shutdown guard" in restore_evidence["non_claim"]
    assert "proof-gate is packet-only" in restore_evidence["non_claim"]
    assert "does not prove live restore Python old-consumer shutdown proof" in restore_evidence[
        "non_claim"
    ]
    assert restore_evidence["required_next_evidence"] == [
        "restore_executor_live_handoff_evidence",
        "python_old_restore_consumer_shutdown_proof",
        "queue_drain_no_dual_consumer_observation",
        "rollback_after_rust_restore_effects",
        "external_storage_signoff_verdict",
        "route_owner_manifest_storage_flip",
    ]
    upload_evidence = summary["per_artifact_cleanup_evidence"][
        "upload_media_generated_image"
    ]
    assert upload_evidence == {
        "artifact_class": "upload_media_generated_image",
        "rust_write_ready": False,
        "rust_discover_or_serve_ready": False,
        "old_owner_stop_writing_ready": False,
        "old_cleanup_path_disabled_ready": False,
        "no_duplicate_deletion_or_orphan_ready": False,
        "artifact_class_cleanup_handoff_ready": False,
        "candidate_rust_upload_link_prep_ready": True,
        "candidate_rust_upload_link_helper_ready": True,
        "candidate_rust_upload_link_rollback_ready": True,
        "candidate_rust_upload_link_stop_line_ready": True,
        "candidate_rust_upload_link_route_ready": True,
        "candidate_rust_upload_link_export_ready": True,
        "candidate_rust_rollback_visibility_prepare_ready": True,
        "candidate_rust_rollback_visibility_prepare_helper_ready": True,
        "candidate_rust_rollback_visibility_prepare_stop_line_ready": True,
        "candidate_rust_rollback_visibility_prepare_route_ready": True,
        "candidate_rust_rollback_visibility_prepare_export_ready": True,
        "candidate_rust_upload_link_evidence": "rust/crates/api-shell/src/media_upload.rs",
        "candidate_rust_upload_link_route_evidence": "rust/crates/api-shell/src/app.rs",
        "candidate_rust_upload_link_export_evidence": "rust/crates/api-shell/src/lib.rs",
        "candidate_rust_rollback_visibility_prepare_evidence": "rust/crates/api-shell/src/media_upload.rs",
        "candidate_rust_rollback_visibility_prepare_route_evidence": "rust/crates/api-shell/src/app.rs",
        "candidate_rust_rollback_visibility_prepare_export_evidence": "rust/crates/api-shell/src/lib.rs",
        "evidence": "rust/crates/api-shell/src/media_upload.rs",
        "non_claim": (
            "generated-image upload/link candidate prep can create a Rust upload "
            "composite, link MessageMedia, and roll back the just-created asset/file "
            "below route-family ownership, and rollback visibility prepare can "
            "materialize the just-created asset/file delete request, but it does "
            "not prove Rust artifact owner-write, public file-serving handoff, "
            "Python stop-writing, old-cleaner disablement, post-handoff rollback "
            "discoverability, or Python retirement"
        ),
        "required_next_evidence": [
            "rust_upload_media_generated_image_owner_write_evidence",
            "rust_upload_media_generated_image_discover_or_serve_evidence",
            "python_media_old_owner_stop_writing_proof",
            "old_cleanup_path_disabled_evidence",
            "no_duplicate_deletion_or_orphan_evidence",
            "rollback_after_rust_media_artifacts",
        ],
    }
    assert (
        summary["per_artifact_cleanup_evidence"]["global_cleanup_authority"][
            "old_cleanup_path_disabled_ready"
        ]
        is False
    )
    assert "not truthfully supported yet" in summary["conclusion"].lower()
    assert "cleanup partial artifact matrix readiness" in summary["conclusion"].lower()


def test_cleanup_partial_artifact_matrix_readiness_rejects_handoff_overclaim():
    module = _load_module()
    readiness = (
        REPO_ROOT
        / "rust/crates/api-shell/src/cleanup_partial_artifact_matrix_readiness.rs"
    ).read_text()
    summary = _summary(
        module,
        cleanup_partial_artifact_matrix_readiness_rs=readiness.replace(
            "old_owner_stop_writing_ready: false",
            "old_owner_stop_writing_ready: true",
            1,
        ),
    )

    matrix_readiness = summary["cleanup_partial_artifact_matrix_readiness"]
    assert matrix_readiness["false_handoff_gates_preserved"] is False
    assert (
        matrix_readiness["cleanup_partial_artifact_matrix_readiness_ready"]
        is False
    )
    assert matrix_readiness["old_owner_stop_writing_ready"] is False
    assert matrix_readiness["cleanup_handoff_ready"] is False
    assert matrix_readiness["storage_artifact_handoff_ready"] is False
    assert matrix_readiness["python_retirement_ready"] is False
    assert (
        summary["stop_line"]["cleanup_partial_artifact_matrix_readiness_ready"]
        is False
    )
    assert summary["stop_line"]["cleanup_handoff_missing_primitives_ready"] is False


def test_cleanup_partial_artifact_matrix_readiness_requires_summary_ref_shape_guard():
    module = _load_module()
    readiness = (
        REPO_ROOT
        / "rust/crates/api-shell/src/cleanup_partial_artifact_matrix_readiness.rs"
    ).read_text()
    summary = _summary(
        module,
        cleanup_partial_artifact_matrix_readiness_rs=readiness.replace(
            "restore_artifact_summary_ref_shape_ready(",
            "has_material_evidence(",
        ),
    )

    matrix_readiness = summary["cleanup_partial_artifact_matrix_readiness"]
    assert matrix_readiness["material_matrix_refs_guard_ready"] is False
    assert (
        matrix_readiness["cleanup_partial_artifact_matrix_readiness_ready"]
        is False
    )
    assert matrix_readiness["cleanup_handoff_ready"] is False
    assert matrix_readiness["storage_artifact_handoff_ready"] is False
    assert matrix_readiness["python_retirement_ready"] is False
    assert (
        summary["stop_line"]["cleanup_partial_artifact_matrix_readiness_ready"]
        is False
    )
    assert summary["stop_line"]["cleanup_handoff_missing_primitives_ready"] is False


def test_cleanup_partial_artifact_matrix_readiness_rejects_missing_probe_gate():
    module = _load_module()
    probe = (
        REPO_ROOT
        / "rust/crates/api-shell/src/bin/cleanup_partial_artifact_matrix_readiness_probe.rs"
    ).read_text()
    summary = _summary(
        module,
        cleanup_partial_artifact_matrix_readiness_probe_rs=probe.replace(
            "bound_matrix_and_refs_make_packet_ready_but_keep_handoff_false",
            "bound_matrix_and_refs_make_packet_ready",
            1,
        ),
    )

    matrix_readiness = summary["cleanup_partial_artifact_matrix_readiness"]
    assert matrix_readiness["probe_ready"] is False
    assert (
        matrix_readiness["cleanup_partial_artifact_matrix_readiness_ready"]
        is False
    )
    assert matrix_readiness["cleanup_handoff_ready"] is False
    assert matrix_readiness["storage_artifact_handoff_ready"] is False
    assert matrix_readiness["python_retirement_ready"] is False
    assert (
        summary["stop_line"]["cleanup_partial_artifact_matrix_readiness_ready"]
        is False
    )
    assert summary["stop_line"]["cleanup_handoff_missing_primitives_ready"] is False


def test_cleanup_partial_artifact_matrix_readiness_requires_exact_class_set_guard():
    module = _load_module()
    readiness = (
        REPO_ROOT
        / "rust/crates/api-shell/src/cleanup_partial_artifact_matrix_readiness.rs"
    ).read_text()
    summary = _summary(
        module,
        cleanup_partial_artifact_matrix_readiness_rs=readiness.replace(
            "value_set.len() == required.len()",
            "values.len() >= required.len()",
            1,
        ),
    )

    matrix_readiness = summary["cleanup_partial_artifact_matrix_readiness"]
    assert matrix_readiness["required_artifact_classes_complete"] is False
    assert (
        matrix_readiness["cleanup_partial_artifact_matrix_readiness_ready"]
        is False
    )
    assert matrix_readiness["cleanup_handoff_ready"] is False
    assert matrix_readiness["storage_artifact_handoff_ready"] is False
    assert matrix_readiness["python_retirement_ready"] is False
    assert (
        summary["stop_line"]["cleanup_partial_artifact_matrix_readiness_ready"]
        is False
    )
    assert summary["stop_line"]["cleanup_handoff_missing_primitives_ready"] is False


def test_cleanup_partial_artifact_matrix_readiness_requires_extra_primitive_regression():
    module = _load_module()
    readiness = (
        REPO_ROOT
        / "rust/crates/api-shell/src/cleanup_partial_artifact_matrix_readiness.rs"
    ).read_text()
    summary = _summary(
        module,
        cleanup_partial_artifact_matrix_readiness_rs=readiness.replace(
            "rejects_forged_extra_missing_primitives",
            "accepts_forged_extra_missing_primitives",
            1,
        ),
    )

    matrix_readiness = summary["cleanup_partial_artifact_matrix_readiness"]
    assert matrix_readiness["required_missing_primitives_preserved"] is False
    assert (
        matrix_readiness["cleanup_partial_artifact_matrix_readiness_ready"]
        is False
    )
    assert matrix_readiness["cleanup_handoff_ready"] is False
    assert matrix_readiness["storage_artifact_handoff_ready"] is False
    assert matrix_readiness["python_retirement_ready"] is False
    assert (
        summary["stop_line"]["cleanup_partial_artifact_matrix_readiness_ready"]
        is False
    )
    assert summary["stop_line"]["cleanup_handoff_missing_primitives_ready"] is False


def test_cleanup_partial_artifact_matrix_readiness_requires_artifact_identity_guard():
    module = _load_module()
    readiness = (
        REPO_ROOT
        / "rust/crates/api-shell/src/cleanup_partial_artifact_matrix_readiness.rs"
    ).read_text()
    summary = _summary(
        module,
        cleanup_partial_artifact_matrix_readiness_rs=readiness.replace(
            "rejects_artifact_status_rows_without_matching_observation_identity",
            "accepts_artifact_status_rows_without_matching_observation_identity",
            1,
        ),
    )

    matrix_readiness = summary["cleanup_partial_artifact_matrix_readiness"]
    assert matrix_readiness["artifact_status_identity_guard_ready"] is False
    assert (
        matrix_readiness["cleanup_partial_artifact_matrix_readiness_ready"]
        is False
    )
    assert matrix_readiness["cleanup_handoff_ready"] is False
    assert matrix_readiness["storage_artifact_handoff_ready"] is False
    assert matrix_readiness["python_retirement_ready"] is False
    assert (
        summary["stop_line"]["cleanup_partial_artifact_matrix_readiness_ready"]
        is False
    )
    assert summary["stop_line"]["cleanup_handoff_missing_primitives_ready"] is False


def test_cleanup_missing_primitives_readiness_probe_rejects_missing_bind_refs_parser():
    module = _load_module()
    probe = (
        REPO_ROOT
        / "rust/crates/api-shell/src/bin/cleanup_missing_primitives_readiness_probe.rs"
    ).read_text()
    summary = _summary(
        module,
        cleanup_missing_primitives_readiness_probe_rs=probe.replace(
            '"--bind-refs" => options.bind_refs = true',
            '"--bind-audit-refs" => options.bind_refs = true',
            1,
        ),
    )

    probe_summary = summary["cleanup_missing_primitives_readiness_probe"]
    assert probe_summary["probe_ready"] is False
    assert (
        probe_summary["cleanup_missing_primitives_readiness_probe_ready"]
        is False
    )
    assert probe_summary["cleanup_authority_handoff_ready"] is False
    assert probe_summary["storage_artifact_handoff_ready"] is False
    assert probe_summary["python_retirement_ready"] is False
    assert (
        summary["stop_line"][
            "cleanup_missing_primitives_readiness_probe_ready"
        ]
        is False
    )
    assert summary["stop_line"]["cleanup_handoff_missing_primitives_ready"] is False


def test_cleanup_missing_primitives_readiness_probe_rejects_missing_bound_refs_test():
    module = _load_module()
    probe = (
        REPO_ROOT
        / "rust/crates/api-shell/src/bin/cleanup_missing_primitives_readiness_probe.rs"
    ).read_text()
    summary = _summary(
        module,
        cleanup_missing_primitives_readiness_probe_rs=probe.replace(
            "bound_refs_make_packet_ready_but_keep_handoff_false",
            "bound_refs_make_packet_ready",
            1,
        ),
    )

    probe_summary = summary["cleanup_missing_primitives_readiness_probe"]
    assert probe_summary["probe_ready"] is False
    assert (
        probe_summary["cleanup_missing_primitives_readiness_probe_ready"]
        is False
    )
    assert probe_summary["cleanup_authority_handoff_ready"] is False
    assert probe_summary["storage_artifact_handoff_ready"] is False
    assert probe_summary["python_retirement_ready"] is False
    assert (
        summary["stop_line"][
            "cleanup_missing_primitives_readiness_probe_ready"
        ]
        is False
    )
    assert summary["stop_line"]["cleanup_handoff_missing_primitives_ready"] is False


def test_cleanup_missing_primitives_readiness_probe_rejects_false_handoff_gate_overclaim():
    module = _load_module()
    readiness = (
        REPO_ROOT
        / "rust/crates/api-shell/src/cleanup_missing_primitives_readiness.rs"
    ).read_text()
    summary = _summary(
        module,
        cleanup_missing_primitives_readiness_rs=readiness.replace(
            "cleanup_handoff_evidence_summary_ready: false",
            "cleanup_handoff_evidence_summary_ready: true",
            1,
        ),
    )

    probe_summary = summary["cleanup_missing_primitives_readiness_probe"]
    assert probe_summary["false_handoff_gates_preserved"] is False
    assert (
        probe_summary["cleanup_missing_primitives_readiness_probe_ready"]
        is False
    )
    assert probe_summary["cleanup_handoff_evidence_summary_ready"] is False
    assert probe_summary["cleanup_authority_handoff_ready"] is False
    assert probe_summary["storage_artifact_handoff_ready"] is False
    assert probe_summary["python_retirement_ready"] is False
    assert (
        summary["stop_line"][
            "cleanup_missing_primitives_readiness_probe_ready"
        ]
        is False
    )
    assert summary["stop_line"]["cleanup_handoff_missing_primitives_ready"] is False


def test_cleanup_missing_primitives_readiness_probe_requires_summary_ref_shape_guard():
    module = _load_module()
    readiness = (
        REPO_ROOT
        / "rust/crates/api-shell/src/cleanup_missing_primitives_readiness.rs"
    ).read_text()
    summary = _summary(
        module,
        cleanup_missing_primitives_readiness_rs=readiness.replace(
            "restore_artifact_summary_ref_shape_ready(",
            "has_evidence(",
        ),
    )

    probe_summary = summary["cleanup_missing_primitives_readiness_probe"]
    assert probe_summary["materializer_shape_ready"] is False
    assert (
        probe_summary["cleanup_missing_primitives_readiness_probe_ready"]
        is False
    )
    assert (
        summary["stop_line"][
            "cleanup_missing_primitives_readiness_probe_ready"
        ]
        is False
    )
    assert summary["stop_line"]["cleanup_handoff_missing_primitives_ready"] is False


def _cleanup_handoff_summary(
    *,
    non_claims: list[str] | None = None,
    stop_line: dict | None = None,
    artifact_overrides: dict | None = None,
):
    artifact_status = {
        "rust_write_ready": True,
        "rust_discover_or_serve_ready": True,
        "old_owner_stop_writing_ready": True,
        "old_cleanup_path_disabled_ready": True,
        "no_duplicate_deletion_or_orphan_ready": True,
        "artifact_class_cleanup_handoff_ready": True,
        "evidence_ref": "cleanup-handoff/artifact-class-summary.json",
    }
    artifact_class_evidence = {
        "backup_artifact": dict(artifact_status),
        "export_artifact": dict(artifact_status),
        "restore_artifact": dict(artifact_status),
        "upload_media_generated_image": dict(artifact_status),
    }
    if artifact_overrides:
        for artifact_class, overrides in artifact_overrides.items():
            artifact_class_evidence[artifact_class].update(overrides)
    return {
        "artifact_class_evidence": artifact_class_evidence,
        "old_cleanup_path_disabled_observations": [
            {"artifact_class": artifact_class, "old_cleanup_disabled": True}
            for artifact_class in artifact_class_evidence
        ],
        "rollback_discoverability_after_real_handoff_ref": (
            "cleanup-handoff/rollback-discoverability.json"
        ),
        "external_storage_signoff_verdict_ref": "cleanup-handoff/signoff.json",
        "route_owner_manifest_storage_flip_ref": (
            ".omx/artifacts/restore-manifest-storage-flip-current/summary.json"
        ),
        "storage_migration_adr_approval_ref": (
            "docs/backend-rust/storage-migration-adr-template.md"
        ),
        "non_claims": non_claims
        or [
            "It does not prove broad public /api cutover.",
            "It does not prove Python retirement.",
        ],
        "stop_line": stop_line
        or {
            "cleanup_handoff_evidence_ready": True,
            "old_cleanup_path_disabled_ready": True,
            "rollback_discoverability_after_real_handoff_ready": True,
            "external_storage_signoff_verdict_ready": True,
            "route_owner_manifest_storage_flip_ready": True,
            "storage_migration_adr_approval_ready": True,
        },
    }


def _export_cleanup_disabled_window_current_summary(
    *,
    stop_line_overrides: dict | None = None,
    non_claims: list[str] | None = None,
    conclusion: str | None = None,
) -> dict:
    stop_line = {
        "fresh_local_export_cleanup_disabled_window_candidate_ready": True,
        "published_export_stop_writing_acceptance_ready": False,
        "same_accepted_export_cleanup_disabled_window_ready": False,
        "export_artifact_cleanup_path_packet_ready": False,
        "cleanup_handoff_evaluator_packet_ready": False,
        "phase_e_complete": False,
        "python_retirement": False,
    }
    if stop_line_overrides:
        stop_line.update(stop_line_overrides)
    return {
        "accepted_export_artifact": {
            "job_id": "4b4dc535-66fa-4706-9573-f4371943090c",
            "user_id": "45937e9a-ab26-4045-b922-ee2ae3d4d0b7",
            "filename": "4b4dc535-66fa-4706-9573-f4371943090c.tar.gz",
            "expected_size_bytes": 747,
            "source_evidence": (
                ".omx/artifacts/phase-e-export-cleanup-disabled-window-current/"
                "00-fresh-export-smoke-summary.json"
            ),
        },
        "checks": {
            "fresh_local_smoke_export_completed": True,
            "same_export_artifact_found_on_shared_storage": True,
            "process_level_cleanup_owner_switch_enabled": True,
            "accepted_export_existed_before_cleanup_window": True,
            "cleanup_owner_skip_deleted_zero_with_keep_zero": True,
            "accepted_export_remained_after_cleanup_window": True,
            "accepted_export_size_unchanged": True,
            "export_list_entry_preserved_after_cleanup_window": True,
            "export_download_preserved_after_cleanup_window": True,
        },
        "stop_line": stop_line,
        "non_claims": non_claims
        or [
            "not published export stop-writing acceptance",
            "not the published accepted export artifact cleanup-disabled-window proof",
            "not Python old-owner stop-writing proof",
            "not global cleanup-handoff readiness",
            "not storage/artifact ownership handoff",
            "not external storage sign-off",
            "not route-owner manifest storage flip",
            "not Phase E completion",
            "not Python retirement",
        ],
        "conclusion": conclusion
        or (
            "The fresh local Rust export artifact survived a same-artifact Python "
            "cleanup wrapper probe with process-level "
            "RUST_STORAGE_CLEANUP_OWNER_ENABLED=true and keep=0, and remained "
            "listable/downloadable after the cleanup window. This is candidate "
            "evidence for the export cleanup-disabled path only. It is not the "
            "published stop-writing acceptance artifact and therefore must not mark "
            "`export_artifact` cleanup-path readiness or global cleanup handoff ready."
        ),
    }


def test_export_cleanup_disabled_current_summary_is_evidence_only():
    module = _load_module()
    summary = _summary(
        module,
        export_cleanup_disabled_window_summary=(
            _export_cleanup_disabled_window_current_summary()
        ),
    )

    assert summary["export_cleanup_disabled_window_current_summary"] == {
        "export_cleanup_disabled_window_current_summary_ready": True,
        "fresh_candidate_ready": True,
        "published_acceptance_boundary_preserved": True,
        "packet_nonclaims_preserved": True,
    }
    assert summary["proof_runner_supported"] is False
    assert summary["missing_primitives"][0]["status"] == "missing"


def test_export_cleanup_disabled_current_summary_rejects_packet_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        export_cleanup_disabled_window_summary=(
            _export_cleanup_disabled_window_current_summary(
                stop_line_overrides={
                    "same_accepted_export_cleanup_disabled_window_ready": True,
                    "export_artifact_cleanup_path_packet_ready": True,
                }
            )
        ),
    )

    assert summary["export_cleanup_disabled_window_current_summary"][
        "published_acceptance_boundary_preserved"
    ] is False
    assert summary["export_cleanup_disabled_window_current_summary"][
        "export_cleanup_disabled_window_current_summary_ready"
    ] is False


def test_export_cleanup_disabled_current_summary_rejects_missing_nonclaims():
    module = _load_module()
    summary = _summary(
        module,
        export_cleanup_disabled_window_summary=(
            _export_cleanup_disabled_window_current_summary(
                non_claims=["global cleanup-handoff readiness"],
                conclusion="Export cleanup-disabled probe proves global handoff.",
            )
        ),
    )

    assert summary["export_cleanup_disabled_window_current_summary"][
        "packet_nonclaims_preserved"
    ] is False
    assert summary["export_cleanup_disabled_window_current_summary"][
        "export_cleanup_disabled_window_current_summary_ready"
    ] is False


def _restore_handoff_current_summary(
    *,
    restore_live_probe_observation: dict | None = None,
    restore_status_closeout_parity_evidence: dict | None = None,
    restore_in_flight_rollback_policy_evidence: dict | None = None,
    rollback_after_rust_restore_effects_evidence: dict | None = None,
    stop_line_overrides: dict | None = None,
    non_claims: list[str] | None = None,
) -> dict:
    stop_line = {
        "restore_handoff_evidence_truth_ready": True,
        "restore_stage_swap_parity_truth_ready": True,
        "public_route_family_matrix_truth_ready": True,
        "route_owner_manifest_schema_truth_ready": True,
        "storage_artifact_blocker_truth_ready": True,
    }
    if stop_line_overrides:
        stop_line.update(stop_line_overrides)
    return {
        "restore_handoff_packet": {
            "ready": True,
            "evidence_ref": "restore-handoff/packet.json",
        },
        "restore_worker_runtime_unit": {
            "ready": True,
            "evidence_ref": "restore-handoff/worker-runtime-unit.json",
        },
        "restore_live_probe_observation": restore_live_probe_observation
        or {
            "ready": True,
            "evidence_ref": "restore-handoff/live-probe-observation.json",
        },
        "stage_swap_parity_plan": {
            "ready": True,
            "evidence_ref": "restore-handoff/stage-swap-parity-plan.json",
        },
        "restore_status_closeout_parity_evidence": restore_status_closeout_parity_evidence
        or {
            "ready": True,
            "evidence_ref": "restore-handoff/status-closeout-parity.json",
        },
        "restore_in_flight_rollback_policy_evidence": restore_in_flight_rollback_policy_evidence
        or {
            "ready": True,
            "evidence_ref": "restore-handoff/in-flight-rollback-policy.json",
        },
        "rollback_after_rust_restore_effects_evidence": rollback_after_rust_restore_effects_evidence
        or {
            "ready": True,
            "evidence_ref": "restore-handoff/rollback-after-rust-effects.json",
        },
        "stop_line": stop_line,
        "non_claims": non_claims
        or [
            "not restore/import execution",
            "not restore/import status closeout handoff",
            "not restore runtime handoff",
            "not storage/artifact ownership handoff",
            "not broad /api cutover",
            "not Python retirement",
        ],
    }


def test_restore_handoff_current_summary_is_evidence_only():
    module = _load_module()
    summary = _summary(
        module,
        restore_handoff_summary=_restore_handoff_current_summary(),
    )

    assert summary["restore_handoff_current_summary"] == {
        "restore_handoff_evidence_current_ready": True,
        "restore_handoff_packet_current_ready": True,
        "restore_worker_runtime_unit_current_ready": True,
        "restore_live_probe_observation_ready": True,
        "restore_stage_swap_plan_current_ready": True,
        "restore_status_closeout_parity_evidence_ready": True,
        "restore_in_flight_rollback_policy_evidence_ready": True,
        "rollback_after_rust_restore_effects_evidence_ready": True,
        "restore_handoff_dependency_chain_ready": True,
        "restore_handoff_nonclaims_preserved": True,
    }
    restore_evidence = summary["per_artifact_cleanup_evidence"]["restore_artifact"]
    assert restore_evidence["artifact_class_cleanup_handoff_ready"] is False
    assert restore_evidence["rust_write_ready"] is False
    assert summary["proof_runner_supported"] is False


def test_restore_handoff_current_summary_rejects_missing_closeout_and_rollback_refs():
    module = _load_module()
    summary = _summary(
        module,
        restore_handoff_summary=_restore_handoff_current_summary(
            restore_status_closeout_parity_evidence={"ready": True, "evidence_ref": ""},
            restore_in_flight_rollback_policy_evidence={"ready": True, "evidence_ref": ""},
            rollback_after_rust_restore_effects_evidence={"ready": True, "evidence_ref": ""},
        ),
    )

    assert summary["restore_handoff_current_summary"][
        "restore_status_closeout_parity_evidence_ready"
    ] is False
    assert summary["restore_handoff_current_summary"][
        "restore_in_flight_rollback_policy_evidence_ready"
    ] is False
    assert summary["restore_handoff_current_summary"][
        "rollback_after_rust_restore_effects_evidence_ready"
    ] is False
    assert summary["restore_handoff_current_summary"][
        "restore_handoff_evidence_current_ready"
    ] is False


def test_restore_handoff_current_summary_rejects_missing_live_probe():
    module = _load_module()
    summary = _summary(
        module,
        restore_handoff_summary=_restore_handoff_current_summary(
            restore_live_probe_observation={"ready": True, "evidence_ref": ""}
        ),
    )

    assert summary["restore_handoff_current_summary"][
        "restore_live_probe_observation_ready"
    ] is False
    assert summary["restore_handoff_current_summary"][
        "restore_handoff_evidence_current_ready"
    ] is False


def test_restore_handoff_current_summary_rejects_runtime_handoff_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        restore_handoff_summary=_restore_handoff_current_summary(
            non_claims=[
                "Restore handoff evidence proves restore runtime handoff.",
                "not restore/import execution",
                "not storage/artifact ownership handoff",
                "not broad /api cutover",
                "not Python retirement",
            ],
        ),
    )

    assert summary["restore_handoff_current_summary"][
        "restore_handoff_nonclaims_preserved"
    ] is False
    assert summary["restore_handoff_current_summary"][
        "restore_handoff_evidence_current_ready"
    ] is False


def _media_current_summary(
    *,
    metadata_list_exception: dict | None = None,
    stop_line_overrides: dict | None = None,
    non_claims: list[str] | None = None,
) -> dict:
    stop_line = {
        "media_owner_truth_ready": True,
        "broad_api_default_unchanged": True,
        "route_family_cutover_blocked": True,
        "storage_artifact_handoff_blocked": True,
    }
    if stop_line_overrides:
        stop_line.update(stop_line_overrides)
    return {
        "metadata_list_exception": metadata_list_exception
        or {
            "ready": True,
            "evidence_ref": "media/metadata-list-exception.json",
        },
        "candidate_write_helper_boundary": {
            "ready": True,
            "evidence_ref": "media/candidate-write-helper-boundary.json",
        },
        "route_family_storage_boundary": {
            "ready": True,
            "evidence_ref": "media/route-family-storage-boundary.json",
        },
        "stop_line": stop_line,
        "non_claims": non_claims
        or [
            "It does not prove image job runtime ownership handoff.",
            (
                "It does not prove generated-image MediaAsset / MessageMedia "
                "ownership handoff."
            ),
            "It does not prove media upload/delete/file-serving ownership handoff.",
            "It does not prove route-family-complete public media cutover.",
            "It does not prove Phase 5 decommission.",
            "It does not prove Python retirement.",
        ],
    }


def test_media_current_summary_is_evidence_only():
    module = _load_module()
    summary = _summary(module, media_summary=_media_current_summary())

    assert summary["media_current_summary"] == {
        "media_current_ready": True,
        "metadata_list_exception_ready": True,
        "candidate_write_helper_boundary_ready": True,
        "route_family_storage_boundary_ready": True,
        "media_dependency_chain_ready": True,
        "media_nonclaims_preserved": True,
    }
    upload_evidence = summary["per_artifact_cleanup_evidence"][
        "upload_media_generated_image"
    ]
    assert upload_evidence["artifact_class_cleanup_handoff_ready"] is False
    assert upload_evidence["rust_write_ready"] is False
    assert summary["proof_runner_supported"] is False


def test_media_current_summary_rejects_missing_metadata_evidence():
    module = _load_module()
    summary = _summary(
        module,
        media_summary=_media_current_summary(
            metadata_list_exception={"ready": True, "evidence_ref": ""}
        ),
    )

    assert summary["media_current_summary"]["metadata_list_exception_ready"] is False
    assert summary["media_current_summary"]["media_current_ready"] is False


def test_media_current_summary_rejects_file_serving_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        media_summary=_media_current_summary(
            non_claims=[
                "Media metadata-list evidence proves media file-serving ownership handoff."
            ],
        ),
    )

    assert summary["media_current_summary"]["media_nonclaims_preserved"] is False
    assert summary["media_current_summary"]["media_current_ready"] is False


def _cleanup_authority_current_summary(
    *,
    old_python_cleaner_disabled: dict | None = None,
    path_and_same_user_confinement: dict | None = None,
    stop_line_overrides: dict | None = None,
    non_claims: list[str] | None = None,
) -> dict:
    evidence = {
        "ready": True,
        "evidence_ref": "cleanup-authority/evidence.json",
    }
    confinement_evidence = {
        **evidence,
        "unscoped_candidate_preserved": True,
        "unscoped_missing_owner_scope_skip": True,
    }
    stop_line = {
        "cleanup_authority_truth_ready": True,
        "storage_compatibility_current_ready": True,
        "storage_approval_current_ready": True,
        "route_owner_manifest_storage_flip_ready": True,
    }
    if stop_line_overrides:
        stop_line.update(stop_line_overrides)
    return {
        "old_python_cleaner_disabled": old_python_cleaner_disabled or dict(evidence),
        "rust_cleanup_execution": dict(evidence),
        "path_and_same_user_confinement": path_and_same_user_confinement
        or confinement_evidence,
        "rollback_discoverability": dict(evidence),
        "stop_line": stop_line,
        "non_claims": non_claims
        or [
            "It does not prove broad public /api cutover.",
            "It does not prove storage/artifact ownership handoff by itself.",
            "It does not prove Phase 5 decommission.",
            "It does not prove Python retirement.",
        ],
    }


def test_cleanup_authority_current_summary_accepts_wrapper_current_summary():
    module = _load_module()
    wrapped_summary = {
        "cleanup_authority_current_summary": _cleanup_authority_current_summary(),
    }

    normalized = module._normalize_cleanup_authority_summary(wrapped_summary)
    summary = module.cleanup_authority_current_summary_gates(normalized)

    assert summary == {
        "cleanup_authority_current_ready": True,
        "old_python_cleaner_disabled_ready": True,
        "rust_cleanup_execution_ready": True,
        "path_and_same_user_confinement_ready": True,
        "rollback_discoverability_ready": True,
        "cleanup_authority_dependency_chain_ready": True,
        "cleanup_authority_nonclaims_preserved": True,
    }


def test_cleanup_authority_current_summary_is_evidence_only():
    module = _load_module()
    summary = _summary(
        module,
        cleanup_authority_summary=_cleanup_authority_current_summary(),
    )

    assert summary["cleanup_authority_current_summary"] == {
        "cleanup_authority_current_ready": True,
        "old_python_cleaner_disabled_ready": True,
        "rust_cleanup_execution_ready": True,
        "path_and_same_user_confinement_ready": True,
        "rollback_discoverability_ready": True,
        "cleanup_authority_dependency_chain_ready": True,
        "cleanup_authority_nonclaims_preserved": True,
    }
    assert summary["per_artifact_cleanup_evidence"][
        "global_cleanup_authority"
    ]["old_cleanup_path_disabled_ready"] is False
    assert summary["proof_runner_supported"] is False


def test_cleanup_authority_current_summary_rejects_missing_old_cleaner_evidence():
    module = _load_module()
    summary = _summary(
        module,
        cleanup_authority_summary=_cleanup_authority_current_summary(
            old_python_cleaner_disabled={"ready": True, "evidence_ref": ""}
        ),
    )

    assert summary["cleanup_authority_current_summary"][
        "old_python_cleaner_disabled_ready"
    ] is False
    assert summary["cleanup_authority_current_summary"][
        "cleanup_authority_current_ready"
    ] is False


def test_cleanup_authority_current_summary_rejects_confinement_without_unscoped_guard():
    module = _load_module()
    summary = _summary(
        module,
        cleanup_authority_summary=_cleanup_authority_current_summary(
            path_and_same_user_confinement={
                "ready": True,
                "evidence_ref": "cleanup-authority/confinement.json",
                "unscoped_candidate_preserved": True,
                "unscoped_missing_owner_scope_skip": False,
            }
        ),
    )

    assert summary["cleanup_authority_current_summary"][
        "path_and_same_user_confinement_ready"
    ] is False
    assert summary["cleanup_authority_current_summary"][
        "cleanup_authority_current_ready"
    ] is False


def test_cleanup_authority_current_summary_rejects_confinement_missing_unscoped_guard():
    module = _load_module()
    summary = _summary(
        module,
        cleanup_authority_summary=_cleanup_authority_current_summary(
            path_and_same_user_confinement={
                "ready": True,
                "evidence_ref": "cleanup-authority/confinement.json",
                "unscoped_candidate_preserved": True,
            }
        ),
    )

    assert summary["cleanup_authority_current_summary"][
        "path_and_same_user_confinement_ready"
    ] is False
    assert summary["cleanup_authority_current_summary"][
        "cleanup_authority_current_ready"
    ] is False


def test_cleanup_authority_current_summary_rejects_storage_dependency_gap():
    module = _load_module()
    summary = _summary(
        module,
        cleanup_authority_summary=_cleanup_authority_current_summary(
            stop_line_overrides={"storage_approval_current_ready": False}
        ),
    )

    assert summary["cleanup_authority_current_summary"][
        "cleanup_authority_dependency_chain_ready"
    ] is False
    assert summary["cleanup_authority_current_summary"][
        "cleanup_authority_current_ready"
    ] is False


def test_cleanup_authority_current_summary_rejects_downstream_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        cleanup_authority_summary=_cleanup_authority_current_summary(
            non_claims=["Cleanup authority proves Python retirement."]
        ),
    )

    assert summary["cleanup_authority_current_summary"][
        "cleanup_authority_nonclaims_preserved"
    ] is False
    assert summary["cleanup_authority_current_summary"][
        "cleanup_authority_current_ready"
    ] is False


def test_cleanup_handoff_summary_can_make_future_runner_supported_only():
    module = _load_module()
    summary = _summary(module, cleanup_handoff_summary=_cleanup_handoff_summary())

    assert summary["proof_runner_supported"] is True
    assert summary["cleanup_handoff_current_summary"] == {
        "cleanup_handoff_evidence_summary_ready": True,
        "all_artifact_classes_cleanup_handoff_ready": True,
        "old_cleanup_path_disabled_observations_ready": True,
        "rollback_discoverability_after_real_handoff_ready": True,
        "external_storage_signoff_verdict_ready": True,
        "route_owner_manifest_storage_flip_ready": True,
        "storage_migration_adr_approval_ready": True,
        "cleanup_handoff_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["cleanup_handoff_missing_primitives_ready"] is True
    assert summary["missing_primitives"][0]["status"] == (
        "satisfied_by_cleanup_handoff_current_summary"
    )
    assert "Python retirement" in summary["missing_primitives"][0]["current_repo_truth"]


def test_cleanup_handoff_summary_rejects_missing_artifact_class_ready_flag():
    module = _load_module()
    summary = _summary(
        module,
        cleanup_handoff_summary=_cleanup_handoff_summary(
            artifact_overrides={
                "restore_artifact": {"old_cleanup_path_disabled_ready": False}
            }
        ),
    )

    assert summary["proof_runner_supported"] is False
    assert summary["cleanup_handoff_current_summary"][
        "all_artifact_classes_cleanup_handoff_ready"
    ] is False
    assert summary["cleanup_handoff_current_summary"][
        "cleanup_handoff_evidence_summary_ready"
    ] is False


def test_cleanup_handoff_summary_rejects_docs_path_manifest_ref():
    module = _load_module()
    cleanup_handoff_summary = _cleanup_handoff_summary()
    cleanup_handoff_summary["route_owner_manifest_storage_flip_ref"] = (
        "docs/backend-rust/route-owner-manifest-v0.md"
    )

    summary = _summary(module, cleanup_handoff_summary=cleanup_handoff_summary)

    assert summary["proof_runner_supported"] is False
    assert summary["cleanup_handoff_current_summary"][
        "route_owner_manifest_storage_flip_ready"
    ] is False
    assert summary["cleanup_handoff_current_summary"][
        "cleanup_handoff_evidence_summary_ready"
    ] is False


def test_cleanup_handoff_summary_rejects_downstream_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        cleanup_handoff_summary=_cleanup_handoff_summary(
            non_claims=["Cleanup handoff proves Python retirement."]
        ),
    )

    assert summary["proof_runner_supported"] is False
    assert summary["cleanup_handoff_current_summary"][
        "cleanup_handoff_nonclaims_preserved"
    ] is False


def test_verification_evidence_missing_precondition_helper_wording_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            (
                "`RUST_STORAGE_CLEANUP_OWNER_ENABLED` remains default `False`; enabling the Rust\n"
                "cleanup-owner switch in `candidate_write` can only support future owner-switch\n"
                "evidence and does not prove old-cleaner disablement or cleanup-handoff\n"
                "completion."
            ),
            "cleanup owner switch exists in repo.",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_missing_primitives_ready"] is False


def test_cleanup_handoff_evidence_gate_missing_old_cleanup_matrix_fails_audit():
    module = _load_module()
    cleanup_source = (
        REPO_ROOT / "rust/crates/api-shell/src/cleanup_handoff_evidence.rs"
    ).read_text()
    summary = _summary(
        module,
        cleanup_handoff_evidence_rs=cleanup_source.replace(
            "old_cleanup_path_disabled_observations",
            "old_cleanup_path_disabled_summary",
        ),
    )

    assert summary["stop_line"]["cleanup_handoff_evidence_gate_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_missing_primitives_ready"] is False


def test_cleanup_handoff_evidence_gate_missing_write_stop_writing_materializer_fails_audit():
    module = _load_module()
    cleanup_source = (
        REPO_ROOT / "rust/crates/api-shell/src/cleanup_handoff_evidence.rs"
    ).read_text()
    summary = _summary(
        module,
        cleanup_handoff_evidence_rs=cleanup_source.replace(
            "materialize_cleanup_artifact_write_stop_writing_observation",
            "removed_cleanup_artifact_write_stop_writing_observation",
        ),
    )

    assert summary["stop_line"]["cleanup_handoff_evidence_gate_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_missing_primitives_ready"] is False


def test_cleanup_handoff_evidence_gate_missing_old_cleanup_materializer_fails_audit():
    module = _load_module()
    cleanup_source = (
        REPO_ROOT / "rust/crates/api-shell/src/cleanup_handoff_evidence.rs"
    ).read_text()
    summary = _summary(
        module,
        cleanup_handoff_evidence_rs=cleanup_source.replace(
            "materialize_cleanup_old_cleanup_disablement_observation",
            "removed_cleanup_old_cleanup_disablement_observation",
        ),
    )

    assert summary["stop_line"]["cleanup_handoff_evidence_gate_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_missing_primitives_ready"] is False


def test_cleanup_handoff_evidence_gate_missing_class_prerequisite_packet_fails_audit():
    module = _load_module()
    cleanup_source = (
        REPO_ROOT / "rust/crates/api-shell/src/cleanup_handoff_evidence.rs"
    ).read_text()
    summary = _summary(
        module,
        cleanup_handoff_evidence_rs=cleanup_source.replace(
            "materialize_cleanup_artifact_class_prerequisite_packet",
            "removed_cleanup_artifact_class_prerequisite_packet",
        ),
    )

    assert summary["stop_line"]["cleanup_handoff_evidence_gate_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_missing_primitives_ready"] is False


def test_cleanup_handoff_evidence_gate_missing_class_prerequisite_matrix_fails_audit():
    module = _load_module()
    cleanup_source = (
        REPO_ROOT / "rust/crates/api-shell/src/cleanup_handoff_evidence.rs"
    ).read_text()
    summary = _summary(
        module,
        cleanup_handoff_evidence_rs=cleanup_source.replace(
            "materialize_cleanup_artifact_class_prerequisite_matrix",
            "removed_cleanup_artifact_class_prerequisite_matrix",
        ),
    )

    assert summary["stop_line"]["cleanup_handoff_evidence_gate_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_missing_primitives_ready"] is False


def test_cleanup_handoff_evidence_gate_missing_per_artifact_status_fails_audit():
    module = _load_module()
    cleanup_source = (
        REPO_ROOT / "rust/crates/api-shell/src/cleanup_handoff_evidence.rs"
    ).read_text()
    summary = _summary(
        module,
        cleanup_handoff_evidence_rs=cleanup_source.replace(
            "artifact_class_evidence",
            "artifact_class_summary",
        ),
    )

    assert summary["stop_line"]["cleanup_handoff_evidence_gate_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_missing_primitives_ready"] is False


def test_cleanup_handoff_evidence_gate_missing_nonhandoff_stop_line_fails_audit():
    module = _load_module()
    cleanup_source = (
        REPO_ROOT / "rust/crates/api-shell/src/cleanup_handoff_evidence.rs"
    ).read_text()
    summary = _summary(
        module,
        cleanup_handoff_evidence_rs=cleanup_source.replace(
            "does not delete files",
            "may delete files",
            1,
        ),
    )

    assert summary["stop_line"]["cleanup_handoff_evidence_gate_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_missing_primitives_ready"] is False


def test_storage_adr_missing_cleanup_handoff_prerequisite_fails_audit():
    module = _load_module()
    adr = (REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md").read_text()
    summary = _summary(
        module,
        storage_migration_adr=adr.replace(
            "3. the old cleanup path is disabled",
            "3. cleanup state changes later",
            1,
        ),
    )

    assert summary["stop_line"]["storage_migration_adr_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_missing_primitives_ready"] is False


def test_live_field_evidence_missing_rust_storage_visibility_boundary_fails_audit():
    module = _load_module()
    live_doc = (
        REPO_ROOT / "docs/backend-rust/cleanup-authority-live-field-evidence-20260407.md"
    ).read_text()
    summary = _summary(
        module,
        live_field_evidence=live_doc.replace(
            "the current Rust services `blackbox-rust-drill-blackbox-rust-api-1`,\n  `blackbox-rust-drill-blackbox-rust-memory-writeback-worker-1`, and\n  `blackbox-rust-drill-blackbox-rust-memory-rebuild-worker-1` had no\n  `/app/backend/storage` bind mount in `docker inspect`",
            "the current Rust services were inspected separately",
            1,
        ),
    )

    assert summary["stop_line"]["live_field_evidence_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_missing_primitives_ready"] is False


def test_approval_packet_missing_pending_signoff_state_fails_audit():
    module = _load_module()
    packet = (
        REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
    ).read_text()
    summary = _summary(
        module,
        route_owner_approval_packet=packet.replace(
            "keeps the ADR pending until cleaner-handoff proof exists",
            "marks the ADR ready for handoff now",
            1,
        ),
    )

    assert summary["stop_line"]["route_owner_approval_packet_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_missing_primitives_ready"] is False


def test_phase5_blocker_missing_media_guard_context_fails_audit():
    module = _load_module()
    phase5 = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=phase5.replace(
            "plus Rust dangerous-extension / allowed MIME-prefix rechecks plus checksum/content SHA-256 guard plus paired PNG/JPEG/GIF/WebP dimension metadata consistency guard plus common image/pdf/video/audio byte-signature mismatch guard",
            "",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_missing_primitives_ready"] is False


def test_phase5_blocker_missing_generated_image_rollback_visibility_fails_audit():
    module = _load_module()
    phase5 = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=phase5.replace(
            "generated-image rollback visibility prepare evidence as prep-only "
            "delete-request materialization",
            "",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_missing_primitives_ready"] is False


def test_phase5_blocker_missing_rust_storage_visibility_boundary_fails_audit():
    module = _load_module()
    phase5 = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=phase5.replace(
            "the current Rust services\n"
            "  `blackbox-rust-drill-blackbox-rust-api-1`,\n"
            "  `blackbox-rust-drill-blackbox-rust-memory-writeback-worker-1`, and\n"
            "  `blackbox-rust-drill-blackbox-rust-memory-rebuild-worker-1` had no\n"
            "  `/app/backend/storage` bind mount in `docker inspect`",
            "the current Rust services were inspected separately",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_missing_primitives_ready"] is False


def test_route_owner_manifest_missing_python_storage_owner_boundary_fails_audit():
    module = _load_module()
    manifest = (
        REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
    ).read_text()
    summary = _summary(
        module,
        route_owner_manifest=manifest.replace(
            "storage/artifact ownership remains Python until storage ADR approval",
            "storage ownership is ready for migration",
            1,
        ),
    )

    assert summary["stop_line"]["route_owner_manifest_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_missing_primitives_ready"] is False


def test_route_owner_manifest_collapsed_restore_import_row_fails_audit():
    module = _load_module()
    manifest = (
        REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
    ).read_text()
    summary = _summary(
        module,
        route_owner_manifest=manifest.replace(
            "`/api/v1/data` restore/import runtime closeout residuals",
            "`/api/v1/data` restore/import writes",
            1,
        ),
    )

    assert summary["stop_line"]["route_owner_manifest_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_missing_primitives_ready"] is False


def test_tmp_drill_helper_missing_cleanup_handoff_false_stop_line_fails_audit():
    module = _load_module()
    helper = (REPO_ROOT / "scripts/prepare_backend_rust_tmp_drill_stack.py").read_text()
    summary = _summary(
        module,
        tmp_drill_helper=helper.replace(
            '"cleanup_handoff_proof": False',
            '"cleanup_handoff_proof": True',
            1,
        ),
    )

    assert summary["stop_line"]["tmp_drill_helper_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_missing_primitives_ready"] is False


def test_tmp_drill_helper_missing_candidate_scaffold_expression_fails_audit():
    module = _load_module()
    helper = (REPO_ROOT / "scripts/prepare_backend_rust_tmp_drill_stack.py").read_text()
    summary = _summary(
        module,
        tmp_drill_helper=helper.replace(
            "--include-rust-cleanup-owner-candidate-mounts",
            "--include-rust-storage-mounts",
        ),
    )

    assert summary["stop_line"]["tmp_drill_helper_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_missing_primitives_ready"] is False


def test_tmp_drill_helper_missing_resolved_compose_visibility_expression_fails_audit():
    module = _load_module()
    helper = (REPO_ROOT / "scripts/prepare_backend_rust_tmp_drill_stack.py").read_text()
    summary = _summary(
        module,
        tmp_drill_helper=helper.replace(
            "--emit-resolved-compose-storage-visibility",
            "--emit-compose-shape",
            1,
        ),
    )

    assert summary["stop_line"]["tmp_drill_helper_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_missing_primitives_ready"] is False


def test_readme_missing_resolved_compose_visibility_context_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "optional Rust cleanup-owner\n   candidate mount scaffold, optional Rust artifact-worker storage scaffold,\n   optional resolved compose storage visibility, and optional live docker\n   inspect storage visibility",
            "candidate mount scaffold with optional compose visibility",
            1,
        ),
    )

    assert summary["stop_line"]["backend_rust_readme_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_missing_primitives_ready"] is False


def test_verification_missing_resolved_compose_visibility_context_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "optional resolved compose storage visibility as preparation context rather\nthan live docker inspect evidence or owner-switch proof. Treat optional live\ndocker inspect storage visibility as mount evidence only rather than\nartifact-write proof, Python stop-writing proof, rollback proof, or\nowner-switch proof",
            "optional compose visibility exists",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_missing_primitives_ready"] is False


def test_missing_primitives_keep_candidate_scaffold_as_nonproof_context():
    module = _load_module()
    summary = _summary(module)

    first = summary["missing_primitives"][0]["current_repo_truth"]
    assert "Rust cleanup-owner and Rust artifact-worker storage-mount scaffolds" in first
    assert "scaffold-only compose shape" in first
    assert "live docker inspect shared-storage mount evidence" in first
    assert "fresh cleanup-owner export artifact cleanup-disabled candidate" in first
    assert "generated-image upload/link candidate-write prep" in first
    assert "generated-image rollback visibility prepare evidence" in first
    assert "below ownership" in first
    assert "not published stop-writing acceptance" in first
    assert "post-handoff rollback visibility proof" in first
    assert "every-class owner-write proof" in first
    assert "remain missing" in first
    assert "Python stop-writing proof" in first
    assert "storage/artifact owner-switch proof" in first
    assert summary["ready_now_next_steps"][0].startswith(
        "Keep the current `blackbox-rust-drill` tmp stack framed as operational context only"
    )
    assert "only as partial preparation/evidence" in summary["ready_now_next_steps"][1]
    assert "Rust artifact-worker storage scaffold" in summary["ready_now_next_steps"][1]
    assert "resolved compose storage visibility" in summary["ready_now_next_steps"][1]
    assert "live docker inspect storage visibility" in summary["ready_now_next_steps"][1]
    assert "fresh cleanup-owner export cleanup-disabled candidate" in summary[
        "ready_now_next_steps"
    ][1]
    assert "generated-image upload/link candidate prep" in summary["ready_now_next_steps"][1]
    assert "all-class cleanup quarantine rollback drill" in summary[
        "ready_now_next_steps"
    ][1]
    assert "generated-image rollback visibility prepare evidence" in summary[
        "ready_now_next_steps"
    ][2]
    assert "every-class artifact proof" in summary["ready_now_next_steps"][1]
    assert "generated-image candidate upload/link prep" in summary["ready_now_next_steps"][2]
    old_owner_truth = summary["missing_primitives"][1]["current_repo_truth"]
    assert "generated-image rollback visibility prepare evidence" in old_owner_truth
    assert "mixed old/new compatibility evidence" in old_owner_truth


def test_cleanup_quarantine_rollback_drill_audit_rejects_missing_artifact_class():
    module = _load_module()
    evidence_source = (
        REPO_ROOT
        / "rust/crates/api-shell/src/bin/cleanup_quarantine_rollback_drill_evidence.rs"
    ).read_text()
    summary = _summary(
        module,
        cleanup_quarantine_rollback_drill_evidence_rs=evidence_source.replace(
            "CleanupArtifactClass::UploadMediaGeneratedImage",
            "CleanupArtifactClass::GeneratedImagePlaceholder",
            1,
        ),
    )

    drill = summary["cleanup_quarantine_rollback_drill_evidence"]
    assert drill["all_artifact_classes_drilled"] is False
    assert drill["cleanup_quarantine_rollback_drill_evidence_ready"] is False
    assert drill["cleanup_handoff_ready"] is False
    assert drill["storage_artifact_handoff_ready"] is False
    assert drill["rollback_discoverability_after_real_handoff_ready"] is False
    assert drill["broad_public_api_cutover_ready"] is False
    assert drill["python_retirement_ready"] is False
    assert (
        summary["stop_line"]["cleanup_quarantine_rollback_drill_evidence_ready"]
        is False
    )
    assert summary["stop_line"]["cleanup_handoff_missing_primitives_ready"] is False


def test_cleanup_quarantine_rollback_drill_audit_rejects_readiness_overclaim_drift():
    module = _load_module()
    readiness_source = (
        REPO_ROOT
        / "rust/crates/api-shell/src/cleanup_missing_primitives_readiness.rs"
    ).read_text()
    summary = _summary(
        module,
        cleanup_missing_primitives_readiness_rs=readiness_source.replace(
            "rollback_drill_ref_is_prefatory_and_does_not_flip_real_handoff_gate",
            "rollback_drill_ref_flips_real_handoff_gate",
            1,
        ),
    )

    drill = summary["cleanup_quarantine_rollback_drill_evidence"]
    assert drill["missing_primitives_readiness_binding_ready"] is False
    assert drill["pre_handoff_only_boundary_preserved"] is False
    assert drill["cleanup_quarantine_rollback_drill_evidence_ready"] is False
    assert drill["cleanup_handoff_ready"] is False
    assert drill["storage_artifact_handoff_ready"] is False
    assert drill["rollback_discoverability_after_real_handoff_ready"] is False
    assert drill["python_retirement_ready"] is False
    assert (
        summary["stop_line"]["cleanup_quarantine_rollback_drill_evidence_ready"]
        is False
    )
    assert summary["stop_line"]["cleanup_handoff_missing_primitives_ready"] is False


def test_backup_cleanup_disabled_window_evidence_missing_keeps_per_artifact_gate_false(monkeypatch):
    module = _load_module()
    monkeypatch.setattr(
        module,
        "BACKUP_CLEANUP_DISABLED_WINDOW_AUDIT",
        REPO_ROOT / ".omx/artifacts/missing-backup-cleanup-disabled-window.json",
    )

    summary = _summary(module)

    backup_evidence = summary["per_artifact_cleanup_evidence"]["backup_artifact"]
    assert backup_evidence["old_cleanup_path_disabled_ready"] is False
    assert backup_evidence["evidence"] is None
    assert summary["stop_line"]["cleanup_handoff_missing_primitives_ready"] is True
    assert [item["id"] for item in summary["missing_primitives"]] == [
        "new_owner_writes_every_artifact_class",
        "old_owner_stops_creating_new_artifacts",
        "old_cleanup_path_disabled",
        "rollback_discoverability_after_real_handoff",
        "external_storage_signoff_verdict",
    ]
