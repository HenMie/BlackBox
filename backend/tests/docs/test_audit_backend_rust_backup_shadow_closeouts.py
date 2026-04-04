from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "audit_backend_rust_backup_shadow_closeouts.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_backup_shadow_closeouts",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_repo_backup_shadow_closeouts_audit_is_ready():
    module = _load_module()

    summary = module.build_summary(
        backup_job_status_closeout=(
            REPO_ROOT / "docs/backend-rust/backup-job-status-shadow-compare-closeout.md"
        ).read_text(),
        export_history_closeout=(
            REPO_ROOT / "docs/backend-rust/export-history-shadow-compare-closeout.md"
        ).read_text(),
        backup_list_closeout=(
            REPO_ROOT / "docs/backend-rust/backup-list-shadow-compare-closeout.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"] == {
        "backup_job_status_closeout_ready": True,
        "export_history_closeout_ready": True,
        "backup_list_closeout_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "backup_shadow_closeouts_ready": True,
    }
    assert "backup public-read shadow closeouts are now explicit and executable" in summary[
        "conclusion"
    ].lower()


def test_closeout_missing_internal_control_plane_only_stop_line_fails_audit():
    module = _load_module()
    backup_list_closeout = (
        REPO_ROOT / "docs/backend-rust/backup-list-shadow-compare-closeout.md"
    ).read_text()

    summary = module.build_summary(
        backup_job_status_closeout=(
            REPO_ROOT / "docs/backend-rust/backup-job-status-shadow-compare-closeout.md"
        ).read_text(),
        export_history_closeout=(
            REPO_ROOT / "docs/backend-rust/export-history-shadow-compare-closeout.md"
        ).read_text(),
        backup_list_closeout=backup_list_closeout.replace(
            "Rust remains limited to internal control-plane lookup / parity / candidate-write shadow",
            "Rust now owns the public route and runtime boundary",
        ),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["backup_list_closeout_ready"] is False
    assert summary["stop_line"]["backup_shadow_closeouts_ready"] is False


def test_readme_missing_backup_shadow_audit_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()

    summary = module.build_summary(
        backup_job_status_closeout=(
            REPO_ROOT / "docs/backend-rust/backup-job-status-shadow-compare-closeout.md"
        ).read_text(),
        export_history_closeout=(
            REPO_ROOT / "docs/backend-rust/export-history-shadow-compare-closeout.md"
        ).read_text(),
        backup_list_closeout=(
            REPO_ROOT / "docs/backend-rust/backup-list-shadow-compare-closeout.md"
        ).read_text(),
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_backup_shadow_closeouts.py`",
            "`removed_backup_shadow_audit.py`",
        ),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["backup_shadow_closeouts_ready"] is False


def test_verification_missing_runtime_handoff_stop_line_fails_audit():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()

    summary = module.build_summary(
        backup_job_status_closeout=(
            REPO_ROOT / "docs/backend-rust/backup-job-status-shadow-compare-closeout.md"
        ).read_text(),
        export_history_closeout=(
            REPO_ROOT / "docs/backend-rust/export-history-shadow-compare-closeout.md"
        ).read_text(),
        backup_list_closeout=(
            REPO_ROOT / "docs/backend-rust/backup-list-shadow-compare-closeout.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=verification.replace(
            "does **not** prove backup/export/restore runtime ownership handoff",
            "does **not** prove backup runtime progress",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["backup_shadow_closeouts_ready"] is False
