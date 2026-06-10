from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "audit_backend_rust_cleanup_handoff_feasibility_truth.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_cleanup_handoff_feasibility_truth",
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
        "backup_service": (REPO_ROOT / "backend/app/services/backup.py").read_text(),
        "backup_catalog": (
            REPO_ROOT / "backend/app/services/backup_catalog.py"
        ).read_text(),
        "backup_service_tests": (
            REPO_ROOT / "backend/tests/unit/services/test_backup_service.py"
        ).read_text(),
        "storage_migration_adr": (
            REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
        ).read_text(),
        "storage_mixed_drill": (
            REPO_ROOT / "docs/backend-rust/storage-mixed-old-new-artifact-drill-20260331.md"
        ).read_text(),
        "route_owner_manifest": (
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        "phase5_blockers": (
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
        "rust_cleanup_planner": (
            REPO_ROOT / "rust/crates/api-shell/src/cleanup_plan.rs"
        ).read_text(),
        "rust_candidate_write": (
            REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
        ).read_text(),
        "cleanup_handoff_feasibility_readiness_rs": (
            REPO_ROOT
            / "rust/crates/api-shell/src/cleanup_handoff_feasibility_readiness.rs"
        ).read_text(),
        "cleanup_handoff_feasibility_readiness_probe_rs": (
            REPO_ROOT
            / "rust/crates/api-shell/src/bin/cleanup_handoff_feasibility_readiness_probe.rs"
        ).read_text(),
        "cleanup_handoff_current_summary_probe_rs": (
            REPO_ROOT
            / "rust/crates/api-shell/src/bin/cleanup_handoff_current_summary_probe.rs"
        ).read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def _cleanup_handoff_summary(
    *,
    non_claims: list[str] | None = None,
    stop_line: dict | None = None,
    artifact_overrides: dict | None = None,
    old_cleanup_path_disabled_observations: list[dict] | None = None,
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
        "old_cleanup_path_disabled_observations": (
            old_cleanup_path_disabled_observations
            if old_cleanup_path_disabled_observations is not None
            else [
                {"artifact_class": artifact_class, "old_cleanup_disabled": True}
                for artifact_class in artifact_class_evidence
            ]
        ),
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
            "It does not prove restore/runtime scheduler handoff.",
            "It does not prove storage/artifact handoff.",
            "It does not prove Phase 5 completion.",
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


def test_repo_cleanup_handoff_feasibility_truth_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "rust_cleanup_planner_ready": True,
        "rust_candidate_writer_cleanup_ready": True,
        "python_cleanup_sources_ready": True,
        "storage_migration_adr_ready": True,
        "storage_mixed_drift_ready": True,
        "route_owner_manifest_ready": True,
        "phase5_blockers_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "cleanup_handoff_current_summary_probe_ready": True,
        "cleanup_handoff_feasibility_rust_readiness_ready": True,
        "cleanup_handoff_feasibility_truth_ready": True,
    }
    assert "cleanup-handoff feasibility truth is now explicit and executable" in (
        summary["conclusion"].lower()
    )
    assert summary["cleanup_handoff_current"] == {
        "cleanup_handoff_current_evidence_ready": False,
        "all_artifact_classes_cleanup_handoff_ready": False,
        "old_cleanup_path_disabled_observations_ready": False,
        "rollback_discoverability_after_real_handoff_ready": False,
        "external_storage_signoff_verdict_ready": False,
        "route_owner_manifest_storage_flip_ready": False,
        "storage_migration_adr_approval_ready": False,
        "cleanup_handoff_nonclaims_preserved": False,
    }
    assert summary["files"]["cleanup_handoff_feasibility_readiness_rs"] == (
        "rust/crates/api-shell/src/cleanup_handoff_feasibility_readiness.rs"
    )
    assert summary["files"]["cleanup_handoff_feasibility_readiness_probe_rs"] == (
        "rust/crates/api-shell/src/bin/cleanup_handoff_feasibility_readiness_probe.rs"
    )
    assert summary["files"]["cleanup_handoff_current_summary_probe_rs"] == (
        "rust/crates/api-shell/src/bin/cleanup_handoff_current_summary_probe.rs"
    )
    assert summary["checks"]["cleanup_handoff_current_summary_probe"] == {
        "probe_materializes_typed_cleanup_handoff_current_summary": True,
        "probe_binds_required_artifact_classes_and_evidence_refs": True,
        "probe_exposes_downstream_ref_options_without_claiming_live_handoff": True,
        "probe_compact_json_round_trips_to_typed_summary": True,
        "probe_has_no_live_io_or_python_runtime_integration": True,
    }
    assert summary["cleanup_handoff_feasibility_rust_readiness"] == {
        "cleanup_handoff_feasibility_rust_readiness_ready": True,
        "materializer_shape_ready": True,
        "feasibility_packet_fields_ready": True,
        "refs_bound_ready": True,
        "blocked_state_ready": True,
        "false_handoff_gates_preserved": True,
        "nonclaims_preserved": True,
        "probe_ready": True,
        "readiness_ref": (
            "rust/crates/api-shell/src/cleanup_handoff_feasibility_readiness.rs"
        ),
        "probe_ref": (
            "rust/crates/api-shell/src/bin/cleanup_handoff_feasibility_readiness_probe.rs"
        ),
        "cleanup_authority_handoff_ready": False,
        "old_python_cleanup_disabled_ready": False,
        "storage_artifact_handoff_ready": False,
        "route_owner_manifest_storage_flip_ready": False,
        "external_storage_signoff_verdict_ready": False,
        "rollback_discoverability_after_real_handoff_ready": False,
        "broad_public_api_cutover_ready": False,
        "phase5_decommission_ready": False,
        "python_retirement_ready": False,
        "non_claim": (
            "Cleanup-handoff feasibility Rust readiness is feasibility-only "
            "evidence; it does not prove cleanup handoff, old Python cleaner "
            "disablement, storage/artifact handoff, route-owner manifest "
            "storage flip, external signoff, rollback after real handoff, "
            "broad /api cutover, Phase 5 decommission, or Python retirement."
        ),
    }
    assert summary["checks"]["cleanup_handoff_feasibility_rust_readiness"] == summary[
        "cleanup_handoff_feasibility_rust_readiness"
    ]


def test_cleanup_handoff_current_summary_probe_missing_false_live_gate_fails_audit():
    module = _load_module()
    probe_source = (
        REPO_ROOT
        / "rust/crates/api-shell/src/bin/cleanup_handoff_current_summary_probe.rs"
    ).read_text()
    summary = _summary(
        module,
        cleanup_handoff_current_summary_probe_rs=probe_source.replace(
            "!summary.stop_line.live_cleanup_handoff_ready",
            "summary.stop_line.live_cleanup_handoff_ready",
        ),
    )

    assert summary["checks"]["cleanup_handoff_current_summary_probe"][
        "probe_exposes_downstream_ref_options_without_claiming_live_handoff"
    ] is False
    assert summary["stop_line"]["cleanup_handoff_current_summary_probe_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_feasibility_truth_ready"] is False


def test_cleanup_handoff_current_summary_probe_missing_compact_roundtrip_fails_audit():
    module = _load_module()
    probe_source = (
        REPO_ROOT
        / "rust/crates/api-shell/src/bin/cleanup_handoff_current_summary_probe.rs"
    ).read_text()
    summary = _summary(
        module,
        cleanup_handoff_current_summary_probe_rs=probe_source.replace(
            "compact_probe_json_round_trips_to_current_summary",
            "compact_probe_json_roundtrip_removed",
            1,
        ),
    )

    assert summary["checks"]["cleanup_handoff_current_summary_probe"][
        "probe_compact_json_round_trips_to_typed_summary"
    ] is False
    assert summary["stop_line"]["cleanup_handoff_current_summary_probe_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_feasibility_truth_ready"] is False


def test_cleanup_handoff_current_summary_is_evidence_only_not_base_stop_line():
    module = _load_module()
    planner = (REPO_ROOT / "rust/crates/api-shell/src/cleanup_plan.rs").read_text()
    summary = _summary(
        module,
        rust_cleanup_planner=planner.replace(
            "CLEANUP_RETENTION_PREVIEW_STOP_LINE",
            "CLEANUP_RETENTION_PREVIEW_BOUNDARY_REMOVED",
        ),
        cleanup_handoff_summary=_cleanup_handoff_summary(),
    )

    assert summary["cleanup_handoff_current"] == {
        "cleanup_handoff_current_evidence_ready": True,
        "all_artifact_classes_cleanup_handoff_ready": True,
        "old_cleanup_path_disabled_observations_ready": True,
        "rollback_discoverability_after_real_handoff_ready": True,
        "external_storage_signoff_verdict_ready": True,
        "route_owner_manifest_storage_flip_ready": True,
        "storage_migration_adr_approval_ready": True,
        "cleanup_handoff_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["rust_cleanup_planner_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_feasibility_truth_ready"] is False


def test_cleanup_handoff_feasibility_readiness_preserves_false_handoff_gates():
    module = _load_module()
    readiness_source = (
        REPO_ROOT
        / "rust/crates/api-shell/src/cleanup_handoff_feasibility_readiness.rs"
    ).read_text()
    summary = _summary(
        module,
        cleanup_handoff_feasibility_readiness_rs=readiness_source.replace(
            "cleanup_authority_handoff_ready: false",
            "cleanup_authority_handoff_ready: true",
            1,
        ),
    )

    assert summary["cleanup_handoff_feasibility_rust_readiness"][
        "false_handoff_gates_preserved"
    ] is False
    assert summary["cleanup_handoff_feasibility_rust_readiness"][
        "cleanup_handoff_feasibility_rust_readiness_ready"
    ] is False
    assert summary["stop_line"][
        "cleanup_handoff_feasibility_rust_readiness_ready"
    ] is False
    assert summary["stop_line"]["cleanup_handoff_feasibility_truth_ready"] is False


def test_cleanup_handoff_feasibility_probe_exposes_bound_readiness_modes():
    module = _load_module()
    probe_source = (
        REPO_ROOT
        / "rust/crates/api-shell/src/bin/cleanup_handoff_feasibility_readiness_probe.rs"
    ).read_text()
    summary = _summary(
        module,
        cleanup_handoff_feasibility_readiness_probe_rs=probe_source.replace(
            "--bind-blocked-state",
            "--removed-bind-blocked-state",
        ),
    )

    assert summary["cleanup_handoff_feasibility_rust_readiness"]["probe_ready"] is False
    assert summary["cleanup_handoff_feasibility_rust_readiness"][
        "cleanup_handoff_feasibility_rust_readiness_ready"
    ] is False
    assert summary["stop_line"][
        "cleanup_handoff_feasibility_rust_readiness_ready"
    ] is False
    assert summary["stop_line"]["cleanup_handoff_feasibility_truth_ready"] is False


def test_cleanup_handoff_current_summary_rejects_missing_artifact_class_ready_flag():
    module = _load_module()
    summary = _summary(
        module,
        cleanup_handoff_summary=_cleanup_handoff_summary(
            artifact_overrides={
                "restore_artifact": {"old_cleanup_path_disabled_ready": False}
            }
        ),
    )

    assert summary["cleanup_handoff_current"][
        "all_artifact_classes_cleanup_handoff_ready"
    ] is False
    assert summary["cleanup_handoff_current"][
        "cleanup_handoff_current_evidence_ready"
    ] is False
    assert summary["stop_line"]["cleanup_handoff_feasibility_truth_ready"] is True


def test_cleanup_handoff_current_summary_rejects_missing_downstream_evidence():
    module = _load_module()
    stop_line_cases = [
        (
            "old_cleanup_path_disabled_ready",
            "old_cleanup_path_disabled_observations_ready",
        ),
        (
            "rollback_discoverability_after_real_handoff_ready",
            "rollback_discoverability_after_real_handoff_ready",
        ),
        (
            "external_storage_signoff_verdict_ready",
            "external_storage_signoff_verdict_ready",
        ),
        (
            "route_owner_manifest_storage_flip_ready",
            "route_owner_manifest_storage_flip_ready",
        ),
        (
            "storage_migration_adr_approval_ready",
            "storage_migration_adr_approval_ready",
        ),
    ]
    base_stop_line = _cleanup_handoff_summary()["stop_line"]
    for source_gate, current_gate in stop_line_cases:
        stop_line = {**base_stop_line, source_gate: False}
        summary = _summary(
            module,
            cleanup_handoff_summary=_cleanup_handoff_summary(stop_line=stop_line),
        )

        assert summary["cleanup_handoff_current"][current_gate] is False
        assert summary["cleanup_handoff_current"][
            "cleanup_handoff_current_evidence_ready"
        ] is False
        assert summary["stop_line"]["cleanup_handoff_feasibility_truth_ready"] is True


def test_cleanup_handoff_current_summary_rejects_docs_path_manifest_ref():
    module = _load_module()
    cleanup_handoff_summary = _cleanup_handoff_summary()
    cleanup_handoff_summary["route_owner_manifest_storage_flip_ref"] = (
        "docs/backend-rust/route-owner-manifest-v0.md"
    )

    summary = _summary(
        module,
        cleanup_handoff_summary=cleanup_handoff_summary,
    )

    assert summary["cleanup_handoff_current"][
        "route_owner_manifest_storage_flip_ready"
    ] is False
    assert summary["cleanup_handoff_current"][
        "cleanup_handoff_current_evidence_ready"
    ] is False


def test_cleanup_handoff_current_summary_rejects_incomplete_old_cleaner_observations():
    module = _load_module()
    summary = _summary(
        module,
        cleanup_handoff_summary=_cleanup_handoff_summary(
            old_cleanup_path_disabled_observations=[
                {"artifact_class": "backup_artifact", "old_cleanup_disabled": True}
            ],
        ),
    )

    assert summary["cleanup_handoff_current"][
        "old_cleanup_path_disabled_observations_ready"
    ] is False
    assert summary["cleanup_handoff_current"][
        "cleanup_handoff_current_evidence_ready"
    ] is False


def test_cleanup_handoff_current_summary_rejects_duplicate_old_cleaner_classes():
    module = _load_module()
    summary = _summary(
        module,
        cleanup_handoff_summary=_cleanup_handoff_summary(
            old_cleanup_path_disabled_observations=[
                {"artifact_class": "backup_artifact", "old_cleanup_disabled": True},
                {"artifact_class": "backup_artifact", "old_cleanup_disabled": True},
                {"artifact_class": "export_artifact", "old_cleanup_disabled": True},
                {"artifact_class": "restore_artifact", "old_cleanup_disabled": True},
                {
                    "artifact_class": "upload_media_generated_image",
                    "old_cleanup_disabled": True,
                },
            ],
        ),
    )

    assert summary["cleanup_handoff_current"][
        "old_cleanup_path_disabled_observations_ready"
    ] is False
    assert summary["cleanup_handoff_current"][
        "cleanup_handoff_current_evidence_ready"
    ] is False


def test_cleanup_handoff_current_summary_rejects_downstream_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        cleanup_handoff_summary=_cleanup_handoff_summary(
            non_claims=["Cleanup handoff proves Python retirement."]
        ),
    )

    assert summary["cleanup_handoff_current"][
        "cleanup_handoff_nonclaims_preserved"
    ] is False
    assert summary["cleanup_handoff_current"][
        "cleanup_handoff_current_evidence_ready"
    ] is False


def test_rust_cleanup_preview_stop_line_missing_fails_audit():
    module = _load_module()
    planner = (REPO_ROOT / "rust/crates/api-shell/src/cleanup_plan.rs").read_text()
    summary = _summary(
        module,
        rust_cleanup_planner=planner.replace(
            "CLEANUP_RETENTION_PREVIEW_STOP_LINE",
            "CLEANUP_RETENTION_PREVIEW_BOUNDARY_REMOVED",
        ),
    )

    assert summary["stop_line"]["rust_cleanup_planner_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_feasibility_truth_ready"] is False


def test_rust_candidate_writer_preview_route_missing_fails_audit():
    module = _load_module()
    candidate_write = (
        REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_candidate_write=candidate_write.replace(
            '"/_internal/candidate-write/cleanup/retention-preview"',
            '"/_internal/candidate-write/cleanup/retention-preview-removed"',
        ),
    )

    assert summary["stop_line"]["rust_candidate_writer_cleanup_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_feasibility_truth_ready"] is False


def test_rust_cleanup_planner_missing_delete_revalidation_fails_audit():
    module = _load_module()
    planner = (REPO_ROOT / "rust/crates/api-shell/src/cleanup_plan.rs").read_text()
    summary = _summary(
        module,
        rust_cleanup_planner=planner.replace(
            "fn remove_cleanup_candidate_file_from_directory",
            "fn removed_cleanup_candidate_file_from_directory",
            1,
        ),
    )

    assert summary["stop_line"]["rust_cleanup_planner_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_feasibility_truth_ready"] is False


def test_rust_cleanup_planner_missing_skip_reason_report_fails_audit():
    module = _load_module()
    planner = (REPO_ROOT / "rust/crates/api-shell/src/cleanup_plan.rs").read_text()
    summary = _summary(
        module,
        rust_cleanup_planner=planner.replace(
            "pub struct CleanupSkippedCandidate",
            "pub struct RemovedCleanupSkippedCandidate",
            1,
        ),
    )

    assert summary["stop_line"]["rust_cleanup_planner_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_feasibility_truth_ready"] is False


def test_rust_cleanup_planner_missing_restore_generated_image_coverage_fails_audit():
    module = _load_module()
    planner = (REPO_ROOT / "rust/crates/api-shell/src/cleanup_plan.rs").read_text()
    summary = _summary(
        module,
        rust_cleanup_planner=planner.replace(
            "fn collect_restore_stage_candidates",
            "fn collect_removed_restore_stage_candidates",
            1,
        ),
    )

    assert summary["stop_line"]["rust_cleanup_planner_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_feasibility_truth_ready"] is False


def test_rust_cleanup_archive_shape_guard_missing_fails_audit():
    module = _load_module()
    planner = (REPO_ROOT / "rust/crates/api-shell/src/cleanup_plan.rs").read_text()
    summary = _summary(
        module,
        rust_cleanup_planner=planner.replace(
            "Uuid::parse_str(job_id).is_ok_and(|parsed| parsed.to_string() == job_id)",
            "job_id.ends_with(\".tar\")",
            1,
        ),
    )

    assert summary["stop_line"]["rust_cleanup_planner_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_feasibility_truth_ready"] is False


def test_rust_candidate_writer_cleanup_primitive_missing_fails_audit():
    module = _load_module()
    candidate_write = (
        REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_candidate_write=candidate_write.replace(
            "execute_cleanup_candidate_plan(plan)?",
            "CleanupExecutionReport { removed_candidates: vec![] }",
        ),
    )

    assert summary["stop_line"]["rust_candidate_writer_cleanup_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_feasibility_truth_ready"] is False


def test_rust_candidate_writer_cleanup_summary_missing_fails_audit():
    module = _load_module()
    candidate_write = (
        REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_candidate_write=candidate_write.replace(
            "cleanup_summary_json(&cleanup)?",
            "serde_json::Value::Null",
        ),
    )

    assert summary["stop_line"]["rust_candidate_writer_cleanup_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_feasibility_truth_ready"] is False


def test_rust_candidate_writer_cleanup_safety_observation_missing_fails_audit():
    module = _load_module()
    candidate_write = (
        REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_candidate_write=candidate_write.replace(
            "pub struct CandidateCleanupSafetyObservation",
            "pub struct CandidateCleanupObservationRemoved",
        ),
    )

    assert summary["stop_line"]["rust_candidate_writer_cleanup_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_feasibility_truth_ready"] is False


def test_rust_candidate_writer_cleanup_safety_nonclaim_missing_fails_audit():
    module = _load_module()
    candidate_write = (
        REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_candidate_write=candidate_write.replace(
            "does not prove DB metadata orphan absence",
            "proves DB metadata orphan absence",
        ),
    )

    assert summary["stop_line"]["rust_candidate_writer_cleanup_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_feasibility_truth_ready"] is False


def test_python_cleanup_alias_missing_fails_audit():
    module = _load_module()
    backup_service = (REPO_ROOT / "backend/app/services/backup.py").read_text()
    summary = _summary(
        module,
        backup_service=backup_service.replace(
            "cleanup_old_backups = _backup_catalog.cleanup_old_backups",
            "cleanup_old_backups = local_cleanup_old_backups",
            1,
        ),
    )

    assert summary["stop_line"]["python_cleanup_sources_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_feasibility_truth_ready"] is False


def test_python_cleanup_disablement_scaffold_missing_fails_audit():
    module = _load_module()
    backup_service = (REPO_ROOT / "backend/app/services/backup.py").read_text()
    summary = _summary(
        module,
        backup_service=backup_service.replace(
            "PYTHON_STORAGE_CLEANUP_ENABLED",
            "PYTHON_STORAGE_CLEANUP_DISABLED",
            1,
        ),
    )

    assert summary["stop_line"]["python_cleanup_sources_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_feasibility_truth_ready"] is False


def test_python_disabled_cleanup_worker_regression_tests_missing_fails_audit():
    module = _load_module()
    backup_service_tests = (
        REPO_ROOT / "backend/tests/unit/services/test_backup_service.py"
    ).read_text()

    summary = _summary(
        module,
        backup_service_tests=backup_service_tests.replace(
            "test_backup_user_task_storage_cleanup_disabled_preserves_success_without_cleaner",
            "test_backup_user_task_cleanup_disabled_removed",
            1,
        ),
    )

    assert summary["stop_line"]["python_cleanup_sources_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_feasibility_truth_ready"] is False

def test_storage_adr_missing_duplicate_deletion_guard_fails_audit():
    module = _load_module()
    adr = (REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md").read_text()
    summary = _summary(
        module,
        storage_migration_adr=adr.replace(
            "without duplicate deletion",
            "after rollback validation",
            1,
        ),
    )

    assert summary["stop_line"]["storage_migration_adr_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_feasibility_truth_ready"] is False


def test_storage_mixed_drill_missing_no_rust_cleanup_path_fails_audit():
    module = _load_module()
    drill = (
        REPO_ROOT / "docs/backend-rust/storage-mixed-old-new-artifact-drill-20260331.md"
    ).read_text()
    summary = _summary(
        module,
        storage_mixed_drill=drill.replace(
            "The drill does **not** enable any Rust cleanup path.",
            "The drill keeps cleanup details out of scope.",
            1,
        ),
    )

    assert summary["stop_line"]["storage_mixed_drift_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_feasibility_truth_ready"] is False


def test_manifest_missing_python_storage_owner_fails_audit():
    module = _load_module()
    manifest = (REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md").read_text()
    summary = _summary(
        module,
        route_owner_manifest=manifest.replace(
            "storage/artifact owner = Python",
            "storage/artifact owner = Rust",
            1,
        ),
    )

    assert summary["stop_line"]["route_owner_manifest_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_feasibility_truth_ready"] is False


def test_manifest_missing_export_storage_owner_split_fails_audit():
    module = _load_module()
    manifest = (REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md").read_text()
    summary = _summary(
        module,
        route_owner_manifest=manifest.replace(
            "| `/api/v1/data` export trigger + download (`POST /export`, `GET /export/{job_id}/download`) | hybrid (gateway exact-match → Rust) | production | hybrid (Rust public trigger/download handlers; Python router still mounted for rollback) | Rust | Rust | Python | Python |",
            "| `/api/v1/data` export trigger + download (`POST /export`, `GET /export/{job_id}/download`) | hybrid (gateway exact-match → Rust) | production | hybrid (Rust public trigger/download handlers; Python router still mounted for rollback) | Rust | Rust | Rust | Python |",
            1,
        ),
    )

    assert summary["stop_line"]["route_owner_manifest_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_feasibility_truth_ready"] is False


def test_manifest_collapsed_restore_import_row_fails_audit():
    module = _load_module()
    manifest = (REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md").read_text()
    summary = _summary(
        module,
        route_owner_manifest=manifest.replace(
            "| `/api/v1/data` restore/import writes except trigger (`POST /import`; "
            "restore worker/closeout) | Python | production | Python | Python | "
            "Python | Python | Python |",
            "| `/api/v1/data` restore/import writes (`POST /restore`, `POST /import`) | "
            "Python | production | Python | Python | Python | Python | Python |",
            1,
        ),
    )

    assert summary["stop_line"]["route_owner_manifest_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_feasibility_truth_ready"] is False


def test_phase5_missing_no_runner_statement_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "No truthful live cleanup-handoff proof runner can be claimed yet.",
            "Future cleanup proof remains pending.",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_feasibility_truth_ready"] is False


def test_readme_missing_cleanup_handoff_feasibility_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_cleanup_handoff_feasibility_truth.py`",
            "`removed_cleanup_handoff_feasibility_truth.py`",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_feasibility_truth_ready"] is False


def test_verification_missing_no_runner_statement_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "no truthful live cleanup-handoff proof\nrunner can be claimed yet.",
            "Cleanup handoff remains pending.",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_feasibility_truth_ready"] is False


def test_phase5_missing_candidate_scaffold_preparation_context_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "The optional Rust cleanup-owner candidate scaffold remains\n"
            "  preparation-only context rather than live docker inspect evidence or\n"
            "  owner-switch proof, and the optional resolved",
            "The optional Rust cleanup-owner candidate scaffold is tracked elsewhere, and the optional resolved",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_feasibility_truth_ready"] is False


def test_phase5_missing_resolved_compose_shape_context_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "optional resolved compose storage visibility",
            "compose visibility is handled elsewhere",
        ).replace(
            "scaffold-only compose shape",
            "non-authoritative compose metadata",
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_feasibility_truth_ready"] is False


def test_readme_missing_candidate_scaffold_context_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "The\n   optional Rust cleanup-owner candidate scaffold remains preparation-only\n   context rather than live docker inspect evidence, the optional resolved compose",
            "The optional Rust cleanup-owner candidate scaffold exists, the optional resolved compose",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_feasibility_truth_ready"] is False


def test_readme_missing_resolved_compose_shape_context_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "the optional resolved compose\n   storage visibility remains scaffold-only compose shape rather than live\n   docker inspect evidence, and therefore there is still no truthful live\n   cleanup-handoff proof runner.",
            "optional compose visibility exists,",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_feasibility_truth_ready"] is False


def test_verification_missing_candidate_scaffold_context_fails_audit():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "The optional Rust cleanup-owner candidate scaffold\nremains preparation-only context rather than live docker inspect evidence, the\noptional resolved compose storage",
            "The optional Rust cleanup-owner candidate scaffold exists, the\noptional resolved compose storage",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_feasibility_truth_ready"] is False


def test_verification_missing_resolved_compose_shape_context_fails_audit():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "optional resolved compose storage visibility remains scaffold-only compose\n"
            "shape rather than live docker inspect evidence, and the optional live docker\n"
            "inspect shared-storage mount evidence is mount evidence only rather than",
            "optional resolved compose storage visibility exists, and the optional live docker\n"
            "inspect shared-storage mount evidence is mount evidence only rather than",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_feasibility_truth_ready"] is False
