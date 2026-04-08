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


def test_repo_cleanup_authority_truth_audit_is_ready():
    module = _load_module()

    summary = module.build_summary(
        backup_service=(REPO_ROOT / "backend/app/services/backup.py").read_text(),
        backup_catalog=(REPO_ROOT / "backend/app/services/backup_catalog.py").read_text(),
        storage_migration_adr=(
            REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
        ).read_text(),
        storage_mixed_drill=(
            REPO_ROOT / "docs/backend-rust/storage-mixed-old-new-artifact-drill-20260331.md"
        ).read_text(),
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        rollback_runbook=(
            REPO_ROOT / "docs/backend-rust/control-plane-rollback-runbook.md"
        ).read_text(),
        rollback_dry_run_template=(
            REPO_ROOT / "docs/backend-rust/rollback-drill-dry-run-template.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"] == {
        "python_cleanup_sources_ready": True,
        "storage_migration_adr_ready": True,
        "storage_mixed_drill_ready": True,
        "route_owner_approval_packet_ready": True,
        "phase5_blockers_ready": True,
        "rollback_artifacts_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "cleanup_authority_truth_ready": True,
    }
    assert "cleanup-authority truth is now explicit and executable" in summary[
        "conclusion"
    ].lower()


def test_backup_service_missing_cleanup_call_fails_audit():
    module = _load_module()
    backup_service = (REPO_ROOT / "backend/app/services/backup.py").read_text()

    summary = module.build_summary(
        backup_service=backup_service.replace(
            "cleaned = cleanup_old_exports_if_enabled(uid)",
            "cleaned = 0",
        ),
        backup_catalog=(REPO_ROOT / "backend/app/services/backup_catalog.py").read_text(),
        storage_migration_adr=(
            REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
        ).read_text(),
        storage_mixed_drill=(
            REPO_ROOT / "docs/backend-rust/storage-mixed-old-new-artifact-drill-20260331.md"
        ).read_text(),
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        rollback_runbook=(
            REPO_ROOT / "docs/backend-rust/control-plane-rollback-runbook.md"
        ).read_text(),
        rollback_dry_run_template=(
            REPO_ROOT / "docs/backend-rust/rollback-drill-dry-run-template.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["python_cleanup_sources_ready"] is False
    assert summary["stop_line"]["cleanup_authority_truth_ready"] is False


def test_backup_service_missing_cleanup_scaffold_fails_audit():
    module = _load_module()
    backup_service = (REPO_ROOT / "backend/app/services/backup.py").read_text()

    summary = module.build_summary(
        backup_service=backup_service.replace(
            "def cleanup_old_backups_if_enabled(",
            "def cleanup_old_backups_disabled(",
            1,
        ),
        backup_catalog=(REPO_ROOT / "backend/app/services/backup_catalog.py").read_text(),
        storage_migration_adr=(
            REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
        ).read_text(),
        storage_mixed_drill=(
            REPO_ROOT / "docs/backend-rust/storage-mixed-old-new-artifact-drill-20260331.md"
        ).read_text(),
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        rollback_runbook=(
            REPO_ROOT / "docs/backend-rust/control-plane-rollback-runbook.md"
        ).read_text(),
        rollback_dry_run_template=(
            REPO_ROOT / "docs/backend-rust/rollback-drill-dry-run-template.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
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
            return original_read_text(self, *args, **kwargs) + "\nfn cleanup_old_backups() { unlink(\"x\"); }\n"
        return original_read_text(self, *args, **kwargs)

    module.Path.read_text = fake_read_text
    try:
        summary = module.build_summary(
            backup_service=backup_service,
            backup_catalog=backup_catalog,
            storage_migration_adr=(
                REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
            ).read_text(),
            storage_mixed_drill=(
                REPO_ROOT / "docs/backend-rust/storage-mixed-old-new-artifact-drill-20260331.md"
            ).read_text(),
            route_owner_approval_packet=(
                REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
            ).read_text(),
            phase5_blockers=(
                REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
            ).read_text(),
            rollback_runbook=(
                REPO_ROOT / "docs/backend-rust/control-plane-rollback-runbook.md"
            ).read_text(),
            rollback_dry_run_template=(
                REPO_ROOT / "docs/backend-rust/rollback-drill-dry-run-template.md"
            ).read_text(),
            backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
            verification_evidence=(
                REPO_ROOT / "docs/backend-rust/verification-evidence.md"
            ).read_text(),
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

    summary = module.build_summary(
        backup_service=(REPO_ROOT / "backend/app/services/backup.py").read_text(),
        backup_catalog=(REPO_ROOT / "backend/app/services/backup_catalog.py").read_text(),
        storage_migration_adr=(
            REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
        ).read_text(),
        storage_mixed_drill=drill.replace(
            "This closes only the mixed old/new compatibility proof, not the cleanup\ndisablement proof.",
            "This closes the cleanup proof too.",
        ),
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        rollback_runbook=(
            REPO_ROOT / "docs/backend-rust/control-plane-rollback-runbook.md"
        ).read_text(),
        rollback_dry_run_template=(
            REPO_ROOT / "docs/backend-rust/rollback-drill-dry-run-template.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["storage_mixed_drill_ready"] is False
    assert summary["stop_line"]["cleanup_authority_truth_ready"] is False


def test_readme_missing_cleanup_truth_audit_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()

    summary = module.build_summary(
        backup_service=(REPO_ROOT / "backend/app/services/backup.py").read_text(),
        backup_catalog=(REPO_ROOT / "backend/app/services/backup_catalog.py").read_text(),
        storage_migration_adr=(
            REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
        ).read_text(),
        storage_mixed_drill=(
            REPO_ROOT / "docs/backend-rust/storage-mixed-old-new-artifact-drill-20260331.md"
        ).read_text(),
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        rollback_runbook=(
            REPO_ROOT / "docs/backend-rust/control-plane-rollback-runbook.md"
        ).read_text(),
        rollback_dry_run_template=(
            REPO_ROOT / "docs/backend-rust/rollback-drill-dry-run-template.md"
        ).read_text(),
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_cleanup_authority_truth.py`",
            "`removed_cleanup_authority_truth.py`",
        ),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["cleanup_authority_truth_ready"] is False


def test_verification_missing_cleanup_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()

    summary = module.build_summary(
        backup_service=(REPO_ROOT / "backend/app/services/backup.py").read_text(),
        backup_catalog=(REPO_ROOT / "backend/app/services/backup_catalog.py").read_text(),
        storage_migration_adr=(
            REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
        ).read_text(),
        storage_mixed_drill=(
            REPO_ROOT / "docs/backend-rust/storage-mixed-old-new-artifact-drill-20260331.md"
        ).read_text(),
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        rollback_runbook=(
            REPO_ROOT / "docs/backend-rust/control-plane-rollback-runbook.md"
        ).read_text(),
        rollback_dry_run_template=(
            REPO_ROOT / "docs/backend-rust/rollback-drill-dry-run-template.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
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

    summary = module.build_summary(
        backup_service=(REPO_ROOT / "backend/app/services/backup.py").read_text(),
        backup_catalog=(REPO_ROOT / "backend/app/services/backup_catalog.py").read_text(),
        storage_migration_adr=(
            REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
        ).read_text(),
        storage_mixed_drill=(
            REPO_ROOT / "docs/backend-rust/storage-mixed-old-new-artifact-drill-20260331.md"
        ).read_text(),
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        phase5_blockers=phase5.replace(
            "and the live rollback drill do not equal owner transfer",
            "and the live rollback drill prove owner transfer",
        ),
        rollback_runbook=(
            REPO_ROOT / "docs/backend-rust/control-plane-rollback-runbook.md"
        ).read_text(),
        rollback_dry_run_template=(
            REPO_ROOT / "docs/backend-rust/rollback-drill-dry-run-template.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["cleanup_authority_truth_ready"] is False
