from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "audit_backend_rust_export_restore_owner_truth.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_export_restore_owner_truth",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_repo_export_restore_owner_truth_audit_is_ready():
    module = _load_module()

    summary = module.build_summary(
        backup_service=(REPO_ROOT / "backend/app/services/backup.py").read_text(),
        backup_catalog=(REPO_ROOT / "backend/app/services/backup_catalog.py").read_text(),
        backup_restore=(REPO_ROOT / "backend/app/services/backup_restore.py").read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"] == {
        "export_restore_sources_ready": True,
        "phase5_blockers_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "export_restore_owner_truth_ready": True,
    }
    assert "export/restore owner-boundary truth is now explicit and executable" in summary[
        "conclusion"
    ].lower()


def test_backup_service_missing_export_cleanup_call_fails_audit():
    module = _load_module()
    backup_service = (REPO_ROOT / "backend/app/services/backup.py").read_text()

    summary = module.build_summary(
        backup_service=backup_service.replace(
            "cleaned = cleanup_old_exports_if_enabled(uid)",
            "cleaned = 0",
        ),
        backup_catalog=(REPO_ROOT / "backend/app/services/backup_catalog.py").read_text(),
        backup_restore=(REPO_ROOT / "backend/app/services/backup_restore.py").read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["export_restore_sources_ready"] is False
    assert summary["stop_line"]["export_restore_owner_truth_ready"] is False


def test_backup_restore_missing_status_closeout_line_fails_audit():
    module = _load_module()
    backup_restore = (REPO_ROOT / "backend/app/services/backup_restore.py").read_text()

    summary = module.build_summary(
        backup_service=(REPO_ROOT / "backend/app/services/backup.py").read_text(),
        backup_catalog=(REPO_ROOT / "backend/app/services/backup_catalog.py").read_text(),
        backup_restore=backup_restore.replace(
            'user.status = "active"',
            'user.status = "done"',
        ),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["export_restore_sources_ready"] is False
    assert summary["stop_line"]["export_restore_owner_truth_ready"] is False


def test_backup_service_missing_restore_job_result_closeout_fails_audit():
    module = _load_module()
    backup_service = (REPO_ROOT / "backend/app/services/backup.py").read_text()

    summary = module.build_summary(
        backup_service=backup_service.replace(
            "job.result = result",
            "job.result = {}",
            1,
        ),
        backup_catalog=(REPO_ROOT / "backend/app/services/backup_catalog.py").read_text(),
        backup_restore=(REPO_ROOT / "backend/app/services/backup_restore.py").read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["export_restore_sources_ready"] is False
    assert summary["stop_line"]["export_restore_owner_truth_ready"] is False


def test_readme_missing_export_restore_truth_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()

    summary = module.build_summary(
        backup_service=(REPO_ROOT / "backend/app/services/backup.py").read_text(),
        backup_catalog=(REPO_ROOT / "backend/app/services/backup_catalog.py").read_text(),
        backup_restore=(REPO_ROOT / "backend/app/services/backup_restore.py").read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_export_restore_owner_truth.py`",
            "`removed_export_restore_owner_truth.py`",
        ),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["export_restore_owner_truth_ready"] is False


def test_verification_missing_export_restore_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()

    summary = module.build_summary(
        backup_service=(REPO_ROOT / "backend/app/services/backup.py").read_text(),
        backup_catalog=(REPO_ROOT / "backend/app/services/backup_catalog.py").read_text(),
        backup_restore=(REPO_ROOT / "backend/app/services/backup_restore.py").read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=verification.replace(
            "does **not** prove restore/import status closeout handoff",
            "does **not** prove restore state",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["export_restore_owner_truth_ready"] is False
