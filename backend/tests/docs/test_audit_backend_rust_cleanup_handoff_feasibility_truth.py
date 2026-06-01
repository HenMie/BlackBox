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
    }
    payload.update(overrides)
    return module.build_summary(**payload)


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
        "cleanup_handoff_feasibility_truth_ready": True,
    }
    assert "cleanup-handoff feasibility truth is now explicit and executable" in (
        summary["conclusion"].lower()
    )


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


def test_rust_cleanup_tar_gz_glob_parity_missing_fails_audit():
    module = _load_module()
    planner = (REPO_ROOT / "rust/crates/api-shell/src/cleanup_plan.rs").read_text()
    summary = _summary(
        module,
        rust_cleanup_planner=planner.replace(
            'fn is_tar_gz_archive_candidate(filename: &str) -> bool {\n    filename.ends_with(".tar.gz")\n}',
            'fn is_tar_gz_archive_candidate(filename: &str) -> bool {\n    filename.ends_with(".gz")\n}',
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
