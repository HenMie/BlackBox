from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "audit_backend_rust_cleanup_authority_truth.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_cleanup_authority_truth",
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
            REPO_ROOT
            / "docs/backend-rust/storage-mixed-old-new-artifact-drill-20260331.md"
        ).read_text(),
        "route_owner_approval_packet": (
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        "phase5_blockers": (
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        "route_owner_manifest": (
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        "rollback_runbook": (
            REPO_ROOT / "docs/backend-rust/control-plane-rollback-runbook.md"
        ).read_text(),
        "rollback_dry_run_template": (
            REPO_ROOT / "docs/backend-rust/rollback-drill-dry-run-template.md"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
        "rust_candidate_write": (
            REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
        ).read_text(),
        "rust_cleanup_plan": (
            REPO_ROOT / "rust/crates/api-shell/src/cleanup_plan.rs"
        ).read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_repo_cleanup_authority_truth_audit_is_ready():
    module = _load_module()

    summary = _summary(module)

    assert summary["stop_line"] == {
        "python_cleanup_sources_ready": True,
        "storage_migration_adr_ready": True,
        "storage_mixed_drill_ready": True,
        "route_owner_approval_packet_ready": True,
        "phase5_blockers_ready": True,
        "route_owner_manifest_ready": True,
        "rollback_artifacts_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "cleanup_authority_truth_ready": True,
    }
    assert (
        "cleanup-authority truth is now explicit and executable"
        in summary["conclusion"].lower()
    )
    assert summary["cleanup_authority_current"] == {
        "cleanup_authority_current_ready": False,
        "old_python_cleaner_disabled_ready": False,
        "rust_cleanup_execution_ready": False,
        "path_and_same_user_confinement_ready": False,
        "rollback_discoverability_ready": False,
        "cleanup_authority_dependency_chain_ready": False,
        "cleanup_authority_nonclaims_preserved": False,
    }


def _cleanup_authority_summary(
    *,
    old_python_cleaner_disabled: dict | None = None,
    rust_cleanup_execution: dict | None = None,
    path_and_same_user_confinement: dict | None = None,
    rollback_discoverability: dict | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    evidence = {
        "ready": True,
        "evidence_ref": "cleanup-authority/evidence.json",
    }
    confinement_evidence = {
        **evidence,
        "unscoped_candidate_preserved": True,
        "unscoped_missing_owner_scope_skip": True,
    }
    return {
        "old_python_cleaner_disabled": old_python_cleaner_disabled or dict(evidence),
        "rust_cleanup_execution": rust_cleanup_execution or dict(evidence),
        "path_and_same_user_confinement": path_and_same_user_confinement
        or confinement_evidence,
        "rollback_discoverability": rollback_discoverability or dict(evidence),
        "stop_line": stop_line
        or {
            "cleanup_authority_truth_ready": True,
            "storage_compatibility_current_ready": True,
            "storage_approval_current_ready": True,
            "route_owner_manifest_storage_flip_ready": True,
        },
        "non_claims": non_claims
        or [
            "It does not prove broad public /api cutover.",
            "It does not prove storage/artifact ownership handoff by itself.",
            "It does not prove Phase 5 decommission.",
            "It does not prove Python retirement.",
        ],
    }


def test_cleanup_authority_summary_accepts_wrapper_current_summary():
    module = _load_module()
    wrapped_summary = {
        "cleanup_authority_current_summary": _cleanup_authority_summary()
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


def test_cleanup_authority_summary_can_satisfy_cleanup_only():
    module = _load_module()
    summary = _summary(
        module,
        cleanup_authority_summary=_cleanup_authority_summary(),
    )

    assert summary["cleanup_authority_current"] == {
        "cleanup_authority_current_ready": True,
        "old_python_cleaner_disabled_ready": True,
        "rust_cleanup_execution_ready": True,
        "path_and_same_user_confinement_ready": True,
        "rollback_discoverability_ready": True,
        "cleanup_authority_dependency_chain_ready": True,
        "cleanup_authority_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["cleanup_authority_truth_ready"] is True


def test_cleanup_authority_summary_rejects_missing_old_cleaner_evidence():
    module = _load_module()
    summary = _summary(
        module,
        cleanup_authority_summary=_cleanup_authority_summary(
            old_python_cleaner_disabled={
                "ready": True,
                "evidence_ref": "",
            },
        ),
    )

    assert summary["cleanup_authority_current"][
        "old_python_cleaner_disabled_ready"
    ] is False
    assert summary["cleanup_authority_current"][
        "cleanup_authority_current_ready"
    ] is False
    assert summary["stop_line"]["cleanup_authority_truth_ready"] is True


def test_cleanup_authority_summary_rejects_missing_confinement_evidence():
    module = _load_module()
    summary = _summary(
        module,
        cleanup_authority_summary=_cleanup_authority_summary(
            path_and_same_user_confinement={
                "ready": False,
                "evidence_ref": "cleanup-authority/confinement.json",
            },
        ),
    )

    assert summary["cleanup_authority_current"][
        "path_and_same_user_confinement_ready"
    ] is False
    assert summary["cleanup_authority_current"][
        "cleanup_authority_current_ready"
    ] is False
    assert summary["stop_line"]["cleanup_authority_truth_ready"] is True


def test_cleanup_authority_summary_rejects_confinement_without_unscoped_guard():
    module = _load_module()
    summary = _summary(
        module,
        cleanup_authority_summary=_cleanup_authority_summary(
            path_and_same_user_confinement={
                "ready": True,
                "evidence_ref": "cleanup-authority/confinement.json",
                "unscoped_candidate_preserved": True,
                "unscoped_missing_owner_scope_skip": False,
            },
        ),
    )

    assert summary["cleanup_authority_current"][
        "path_and_same_user_confinement_ready"
    ] is False
    assert summary["cleanup_authority_current"][
        "cleanup_authority_current_ready"
    ] is False
    assert summary["stop_line"]["cleanup_authority_truth_ready"] is True


def test_cleanup_authority_summary_rejects_confinement_missing_unscoped_guard():
    module = _load_module()
    summary = _summary(
        module,
        cleanup_authority_summary=_cleanup_authority_summary(
            path_and_same_user_confinement={
                "ready": True,
                "evidence_ref": "cleanup-authority/confinement.json",
                "unscoped_candidate_preserved": True,
            },
        ),
    )

    assert summary["cleanup_authority_current"][
        "path_and_same_user_confinement_ready"
    ] is False
    assert summary["cleanup_authority_current"][
        "cleanup_authority_current_ready"
    ] is False
    assert summary["stop_line"]["cleanup_authority_truth_ready"] is True


def test_cleanup_authority_summary_rejects_missing_storage_dependency():
    module = _load_module()
    summary = _summary(
        module,
        cleanup_authority_summary=_cleanup_authority_summary(
            stop_line={
                "cleanup_authority_truth_ready": True,
                "storage_compatibility_current_ready": True,
                "storage_approval_current_ready": False,
                "route_owner_manifest_storage_flip_ready": True,
            },
        ),
    )

    assert summary["cleanup_authority_current"][
        "cleanup_authority_dependency_chain_ready"
    ] is False
    assert summary["cleanup_authority_current"][
        "cleanup_authority_current_ready"
    ] is False
    assert summary["stop_line"]["cleanup_authority_truth_ready"] is True


def test_cleanup_authority_summary_rejects_downstream_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        cleanup_authority_summary=_cleanup_authority_summary(
            non_claims=["Cleanup authority proves Python retirement."],
        ),
    )

    assert summary["cleanup_authority_current"][
        "cleanup_authority_nonclaims_preserved"
    ] is False
    assert summary["cleanup_authority_current"][
        "cleanup_authority_current_ready"
    ] is False
    assert summary["stop_line"]["cleanup_authority_truth_ready"] is True


def test_backup_service_missing_cleanup_call_fails_audit():
    module = _load_module()
    backup_service = (REPO_ROOT / "backend/app/services/backup.py").read_text()

    summary = _summary(
        module,
        backup_service=backup_service.replace(
            "cleaned = cleanup_old_exports_if_enabled(uid)",
            "cleaned = 0",
        ),
    )

    assert summary["stop_line"]["python_cleanup_sources_ready"] is False
    assert summary["stop_line"]["cleanup_authority_truth_ready"] is False


def test_backup_service_missing_cleanup_scaffold_fails_audit():
    module = _load_module()
    backup_service = (REPO_ROOT / "backend/app/services/backup.py").read_text()

    summary = _summary(
        module,
        backup_service=backup_service.replace(
            "def cleanup_old_backups_if_enabled(",
            "def cleanup_old_backups_disabled(",
            1,
        ),
    )

    assert summary["stop_line"]["python_cleanup_sources_ready"] is False
    assert summary["stop_line"]["cleanup_authority_truth_ready"] is False


def test_python_disabled_cleanup_worker_regression_tests_missing_fails_audit():
    module = _load_module()
    backup_service_tests = (
        REPO_ROOT / "backend/tests/unit/services/test_backup_service.py"
    ).read_text()

    summary = _summary(
        module,
        backup_service_tests=backup_service_tests.replace(
            "test_export_user_task_storage_cleanup_disabled_preserves_success_without_cleaner",
            "test_export_user_task_cleanup_disabled_removed",
            1,
        ),
    )

    assert summary["stop_line"]["python_cleanup_sources_ready"] is False
    assert summary["stop_line"]["cleanup_authority_truth_ready"] is False

def test_candidate_write_cleanup_execute_gate_missing_fails_audit():
    module = _load_module()
    candidate_write = (
        REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
    ).read_text()

    summary = _summary(
        module,
        rust_candidate_write=candidate_write.replace(
            'forbid_production_write("cleanup retention execute primitive")',
            'allow_cleanup_retention_execute_without_gate()',
            1,
        ),
    )

    assert summary["stop_line"]["python_cleanup_sources_ready"] is False
    assert summary["stop_line"]["cleanup_authority_truth_ready"] is False


def test_candidate_write_cleanup_execute_stop_line_missing_fails_audit():
    module = _load_module()
    candidate_write = (
        REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
    ).read_text()

    summary = _summary(
        module,
        rust_candidate_write=candidate_write.replace(
            "CANDIDATE_CLEANUP_RETENTION_EXECUTE_STOP_LINE",
            "REMOVED_EXECUTE_STOP_BOUNDARY",
        ),
    )

    assert summary["stop_line"]["python_cleanup_sources_ready"] is False
    assert summary["stop_line"]["cleanup_authority_truth_ready"] is False


def test_candidate_write_cleanup_execute_candidate_lists_missing_fails_audit():
    module = _load_module()
    candidate_write = (
        REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
    ).read_text()

    summary = _summary(
        module,
        rust_candidate_write=candidate_write.replace(
            "removed_candidates: report.removed_candidates,",
            "removed_candidates: vec![],",
            1,
        ),
    )

    assert summary["stop_line"]["python_cleanup_sources_ready"] is False
    assert summary["stop_line"]["cleanup_authority_truth_ready"] is False


def test_candidate_write_cleanup_execute_confinement_fields_missing_fails_audit():
    module = _load_module()
    candidate_write = (
        REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
    ).read_text()

    summary = _summary(
        module,
        rust_candidate_write=candidate_write.replace(
            "removed_candidates_confined_to_scope",
            "removed_candidates_scope_field_removed",
        ),
    )

    assert summary["stop_line"]["python_cleanup_sources_ready"] is False
    assert summary["stop_line"]["cleanup_authority_truth_ready"] is False


def test_cleanup_plan_owner_scope_guard_missing_fails_audit():
    module = _load_module()
    cleanup_plan = (
        REPO_ROOT / "rust/crates/api-shell/src/cleanup_plan.rs"
    ).read_text()

    summary = _summary(
        module,
        rust_cleanup_plan=cleanup_plan.replace(
            "CleanupSkipReason::MissingOwnerScope",
            "CleanupSkipReason::Missing",
        ),
    )

    assert summary["stop_line"]["python_cleanup_sources_ready"] is False
    assert summary["stop_line"]["cleanup_authority_truth_ready"] is False


def test_python_cleanup_sources_fail_when_rust_side_exposes_cleanup_delete_path():
    module = _load_module()
    backup_catalog = (REPO_ROOT / "backend/app/services/backup_catalog.py").read_text()
    backup_service = (REPO_ROOT / "backend/app/services/backup.py").read_text()
    original_read_text = module.Path.read_text

    def fake_read_text(self, *args, **kwargs):
        if self.name == "backup_list_lookup.rs":
            return (
                original_read_text(self, *args, **kwargs)
                + '\nfn cleanup_old_backups() { unlink("x"); }\n'
            )
        return original_read_text(self, *args, **kwargs)

    module.Path.read_text = fake_read_text
    try:
        summary = _summary(
            module,
            backup_service=backup_service,
            backup_catalog=backup_catalog,
        )
    finally:
        module.Path.read_text = original_read_text

    assert summary["stop_line"]["python_cleanup_sources_ready"] is False
    assert summary["stop_line"]["cleanup_authority_truth_ready"] is False


def test_storage_drill_missing_nonclaim_cleanup_line_fails_audit():
    module = _load_module()
    drill = (
        REPO_ROOT / "docs/backend-rust/storage-mixed-old-new-artifact-drill-20260331.md"
    ).read_text()

    summary = _summary(
        module,
        storage_mixed_drill=drill.replace(
            "This closes only the mixed old/new compatibility proof, not the cleanup\ndisablement proof.",
            "This closes the cleanup proof too.",
        ),
    )

    assert summary["stop_line"]["storage_mixed_drill_ready"] is False
    assert summary["stop_line"]["cleanup_authority_truth_ready"] is False


def test_route_owner_manifest_missing_cleanup_python_owner_fails_audit():
    module = _load_module()
    manifest = (REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md").read_text()

    summary = _summary(
        module,
        route_owner_manifest=manifest.replace(
            "- storage/artifact owner = Python",
            "- storage/artifact owner = Rust",
            1,
        ),
    )

    assert summary["stop_line"]["route_owner_manifest_ready"] is False
    assert summary["stop_line"]["cleanup_authority_truth_ready"] is False


def test_route_owner_manifest_collapsed_restore_import_row_fails_audit():
    module = _load_module()
    manifest = (REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md").read_text()

    summary = _summary(
        module,
        route_owner_manifest=manifest.replace(
            "| `/api/v1/data` restore/import runtime closeout residuals | Python for "
            "restore/import runtime closeout residuals below public ingress; public "
            "/api/v1/data ingress routes are Rust-owned exact exceptions |",
            "| `/api/v1/data` restore/import runtime closeout residuals | Rust-owned "
            "route-family because public ingress routes moved to Rust |",
            1,
        ),
    )

    assert summary["stop_line"]["route_owner_manifest_ready"] is False
    assert summary["stop_line"]["cleanup_authority_truth_ready"] is False


def test_readme_missing_cleanup_truth_audit_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()

    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_cleanup_authority_truth.py`",
            "`removed_cleanup_authority_truth.py`",
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["cleanup_authority_truth_ready"] is False


def test_verification_missing_cleanup_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()

    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "does **not** prove cleanup-handoff / old-cleaner-disablement proof completion",
            "does **not** prove cleanup state",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["cleanup_authority_truth_ready"] is False


def test_phase5_blocker_missing_live_rollback_nonclaim_fails_cleanup_audit():
    module = _load_module()
    phase5 = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()

    summary = _summary(
        module,
        phase5_blockers=phase5.replace(
            "and the live rollback drill do not equal owner transfer",
            "and the live rollback drill prove owner transfer",
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["cleanup_authority_truth_ready"] is False
