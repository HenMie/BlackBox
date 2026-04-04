from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
JOB_STATUS_CLOSEOUT = (
    REPO_ROOT / "docs/backend-rust/backup-job-status-shadow-compare-closeout.md"
)
EXPORT_HISTORY_CLOSEOUT = (
    REPO_ROOT / "docs/backend-rust/export-history-shadow-compare-closeout.md"
)
BACKUP_LIST_CLOSEOUT = (
    REPO_ROOT / "docs/backend-rust/backup-list-shadow-compare-closeout.md"
)
README_PATH = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_PATH = REPO_ROOT / "docs/backend-rust/verification-evidence.md"


def _read(path: Path) -> str:
    return path.read_text()


def test_backup_shadow_closeout_docs_keep_internal_control_plane_only_boundary():
    for path, public_phrase in [
        (
            JOB_STATUS_CLOSEOUT,
            "Python remains the public route owner for backup/export/restore job status",
        ),
        (
            EXPORT_HISTORY_CLOSEOUT,
            "Python remains the public route owner for export-history reads",
        ),
        (
            BACKUP_LIST_CLOSEOUT,
            "Python remains the public route owner for backup-list reads",
        ),
    ]:
        content = _read(path)
        normalized = " ".join(content.split())

        assert "Status: contract-hardening lane closed for now" in content
        assert public_phrase in content
        assert (
            "Rust remains limited to internal control-plane lookup / parity / "
            "candidate-write shadow surfaces in this lane"
            in normalized
        )
        assert (
            "This lane is **not** public `/api/v1/data` owner transfer, runtime "
            "handoff, or storage/artifact handoff."
            in normalized
        )
        assert "new capability or ownership question" in normalized


def test_readme_and_verification_index_backup_shadow_closeout_guard():
    readme = _read(README_PATH)
    verification = _read(VERIFICATION_PATH)
    normalized_readme = " ".join(readme.split())
    normalized_verification = " ".join(verification.split())

    assert "backup-job-status-shadow-compare-closeout.md" in readme
    assert "export-history-shadow-compare-closeout.md" in readme
    assert "backup-list-shadow-compare-closeout.md" in readme
    assert "audit_backend_rust_backup_shadow_closeouts.py" in readme
    assert "backup public-read shadow compare remains a Rust **internal control-plane only** surface" in normalized_readme
    assert "This audit is **not** public `/api/v1/data` owner transfer" in normalized_readme

    assert "## Backup public-read shadow closeout verification" in verification
    assert (
        "python3 scripts/audit_backend_rust_backup_shadow_closeouts.py --artifacts-dir .omx/artifacts/backup-shadow-closeouts-audit"
        in verification
    )
    assert "does **not** prove public `/api/v1/data` owner transfer" in normalized_verification
    assert "does **not** prove storage/artifact ownership handoff" in normalized_verification
    assert "does **not** prove backup/export/restore runtime ownership handoff" in normalized_verification
    assert "does **not** prove Python retirement" in normalized_verification
