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


def _summary(module, **overrides):
    payload = {
        "backup_service": (REPO_ROOT / "backend/app/services/backup.py").read_text(),
        "backup_catalog": (
            REPO_ROOT / "backend/app/services/backup_catalog.py"
        ).read_text(),
        "backup_restore": (
            REPO_ROOT / "backend/app/services/backup_restore.py"
        ).read_text(),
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
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_repo_export_restore_owner_truth_audit_is_ready():
    module = _load_module()

    summary = _summary(module)

    assert summary["stop_line"] == {
        "export_restore_sources_ready": True,
        "phase5_blockers_ready": True,
        "route_owner_manifest_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "export_restore_owner_truth_ready": True,
    }
    assert "export/restore owner-boundary truth is now explicit and executable" in summary[
        "conclusion"
    ].lower()
    assert summary["export_restore_current"] == {
        "export_restore_current_ready": False,
        "export_runtime_python_boundary_ready": False,
        "restore_closeout_python_boundary_ready": False,
        "archive_storage_boundary_ready": False,
        "export_restore_dependency_chain_ready": False,
        "export_restore_nonclaims_preserved": False,
    }


def _export_restore_summary(
    *,
    export_runtime_python_boundary: dict | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    return {
        "export_runtime_python_boundary": export_runtime_python_boundary
        or {
            "ready": True,
            "evidence_ref": "export-restore/export-runtime-python-boundary.json",
        },
        "restore_closeout_python_boundary": {
            "ready": True,
            "evidence_ref": "export-restore/restore-closeout-python-boundary.json",
        },
        "archive_storage_boundary": {
            "ready": True,
            "evidence_ref": "export-restore/archive-storage-boundary.json",
        },
        "stop_line": stop_line
        or {
            "export_restore_owner_truth_ready": True,
            "public_route_family_matrix_truth_ready": True,
            "route_owner_manifest_schema_truth_ready": True,
            "storage_artifact_blocker_truth_ready": True,
            "route_owner_job_storage_shadow_review_pending": True,
        },
        "non_claims": non_claims
        or [
            "not backup/export/restore runtime ownership handoff",
            "not archive/storage ownership handoff",
            "not restore/import status closeout handoff",
            "not public `/api/v1/data` cutover",
            "not Python retirement",
        ],
    }


def test_export_restore_summary_can_satisfy_current_gate_only():
    module = _load_module()
    summary = _summary(
        module,
        export_restore_summary=_export_restore_summary(),
    )

    assert summary["export_restore_current"] == {
        "export_restore_current_ready": True,
        "export_runtime_python_boundary_ready": True,
        "restore_closeout_python_boundary_ready": True,
        "archive_storage_boundary_ready": True,
        "export_restore_dependency_chain_ready": True,
        "export_restore_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["export_restore_owner_truth_ready"] is True


def test_export_restore_summary_rejects_missing_export_evidence():
    module = _load_module()
    summary = _summary(
        module,
        export_restore_summary=_export_restore_summary(
            export_runtime_python_boundary={"ready": True, "evidence_ref": ""}
        ),
    )

    assert (
        summary["export_restore_current"]["export_runtime_python_boundary_ready"]
        is False
    )
    assert summary["export_restore_current"]["export_restore_current_ready"] is False
    assert summary["stop_line"]["export_restore_owner_truth_ready"] is True


def test_export_restore_summary_rejects_missing_storage_dependency():
    module = _load_module()
    summary = _summary(
        module,
        export_restore_summary=_export_restore_summary(
            stop_line={
                "export_restore_owner_truth_ready": True,
                "public_route_family_matrix_truth_ready": True,
                "route_owner_manifest_schema_truth_ready": True,
                "storage_artifact_blocker_truth_ready": False,
                "route_owner_job_storage_shadow_review_pending": True,
            },
        ),
    )

    assert (
        summary["export_restore_current"][
            "export_restore_dependency_chain_ready"
        ]
        is False
    )
    assert summary["export_restore_current"]["export_restore_current_ready"] is False
    assert summary["stop_line"]["export_restore_owner_truth_ready"] is True


def test_export_restore_summary_rejects_closeout_handoff_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        export_restore_summary=_export_restore_summary(
            non_claims=[
                "Export/restore evidence proves restore/import status closeout handoff.",
                "not backup/export/restore runtime ownership handoff",
                "not archive/storage ownership handoff",
                "not public `/api/v1/data` cutover",
                "not Python retirement",
            ],
        ),
    )

    assert (
        summary["export_restore_current"]["export_restore_nonclaims_preserved"]
        is False
    )
    assert summary["export_restore_current"]["export_restore_current_ready"] is False
    assert summary["stop_line"]["export_restore_owner_truth_ready"] is True


def test_repo_export_restore_owner_truth_audit_file_map_is_explicit():
    module = _load_module()
    summary = _summary(module)

    assert summary["files"] == {
        "backup_service": "backend/app/services/backup.py",
        "backup_catalog": "backend/app/services/backup_catalog.py",
        "backup_restore": "backend/app/services/backup_restore.py",
        "phase5_blockers": "docs/backend-rust/phase5-decommission-blockers-20260329.md",
        "route_owner_manifest": "docs/backend-rust/route-owner-manifest-v0.md",
        "backend_rust_readme": "docs/backend-rust/README.md",
        "verification_evidence": "docs/backend-rust/verification-evidence.md",
        "export_restore_current_summary": ".omx/artifacts/export-restore-current/summary.json",
    }


def test_backup_service_missing_export_cleanup_call_fails_audit():
    module = _load_module()
    backup_service = (REPO_ROOT / "backend/app/services/backup.py").read_text()

    summary = _summary(
        module,
        backup_service=backup_service.replace(
            "cleaned = cleanup_old_exports_if_enabled(uid)",
            "cleaned = 0",
        ),
    )

    assert summary["stop_line"]["export_restore_sources_ready"] is False
    assert summary["stop_line"]["export_restore_owner_truth_ready"] is False


def test_backup_restore_missing_status_closeout_line_fails_audit():
    module = _load_module()
    backup_restore = (REPO_ROOT / "backend/app/services/backup_restore.py").read_text()

    summary = _summary(
        module,
        backup_restore=backup_restore.replace(
            'user.status = "active"',
            'user.status = "done"',
        ),
    )

    assert summary["stop_line"]["export_restore_sources_ready"] is False
    assert summary["stop_line"]["export_restore_owner_truth_ready"] is False


def test_backup_service_missing_restore_job_result_closeout_fails_audit():
    module = _load_module()
    backup_service = (REPO_ROOT / "backend/app/services/backup.py").read_text()

    summary = _summary(
        module,
        backup_service=backup_service.replace(
            "job.result = result",
            "job.result = {}",
            1,
        ),
    )

    assert summary["stop_line"]["export_restore_sources_ready"] is False
    assert summary["stop_line"]["export_restore_owner_truth_ready"] is False


def test_backup_service_missing_restore_error_closeout_helper_fails_audit():
    module = _load_module()
    backup_service = (REPO_ROOT / "backend/app/services/backup.py").read_text()

    summary = _summary(
        module,
        backup_service=backup_service.replace(
            "job.error_message = _restore_error_message(result)",
            "job.error_message = str(result)",
            1,
        ),
    )

    assert summary["stop_line"]["export_restore_sources_ready"] is False
    assert summary["stop_line"]["export_restore_owner_truth_ready"] is False


def test_backup_restore_missing_upload_extraction_fails_audit():
    module = _load_module()
    backup_restore = (REPO_ROOT / "backend/app/services/backup_restore.py").read_text()

    summary = _summary(
        module,
        backup_restore=backup_restore.replace(
            "_extract_upload_files(tar, _uploads_dir(user_id))",
            "pass  # upload extraction moved",
            1,
        ),
    )

    assert summary["stop_line"]["export_restore_sources_ready"] is False
    assert summary["stop_line"]["export_restore_owner_truth_ready"] is False


def test_route_owner_manifest_missing_restore_python_owner_fails_audit():
    module = _load_module()
    manifest = (REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md").read_text()

    summary = _summary(
        module,
        route_owner_manifest=manifest.replace(
            "| `/api/v1/data` restore/import runtime closeout residuals | "
            "Python for restore/import runtime closeout residuals below public ingress; "
            "public /api/v1/data ingress routes are Rust-owned exact exceptions |",
            "| `/api/v1/data` restore/import runtime closeout residuals | "
            "Rust for restore/import runtime closeout residuals below public ingress; "
            "public /api/v1/data ingress routes are Rust-owned exact exceptions |",
            1,
        ),
    )

    assert summary["stop_line"]["route_owner_manifest_ready"] is False
    assert summary["stop_line"]["export_restore_owner_truth_ready"] is False


def test_phase5_missing_public_data_exception_stop_line_fails_audit():
    module = _load_module()
    phase5 = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()

    summary = _summary(
        module,
        phase5_blockers=phase5.replace(
            "public `/api/v1/data` backup/export/restore/import/read ingress routes "
            "are Rust-owned exact exceptions with no mounted Python `/api/v1/data` "
            "public ingress rollback target",
            "public `/api/v1/data` backup/export/restore/import/read ingress routes "
            "prove broad storage/artifact ownership handoff",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["export_restore_owner_truth_ready"] is False


def test_readme_missing_export_restore_truth_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()

    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_export_restore_owner_truth.py`",
            "`removed_export_restore_owner_truth.py`",
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["export_restore_owner_truth_ready"] is False


def test_verification_missing_export_restore_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()

    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "does **not** prove restore/import status closeout handoff",
            "does **not** prove restore state",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["export_restore_owner_truth_ready"] is False
