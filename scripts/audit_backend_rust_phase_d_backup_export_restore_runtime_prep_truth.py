#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKUP_ROUTER = REPO_ROOT / "backend/app/routers/backup.py"
BACKUP_SERVICE = REPO_ROOT / "backend/app/services/backup.py"
BACKUP_RESTORE = REPO_ROOT / "backend/app/services/backup_restore.py"
BACKUP_CATALOG = REPO_ROOT / "backend/app/services/backup_catalog.py"
RUST_CANDIDATE_WRITE = REPO_ROOT / "backend/app/services/rust_candidate_write.py"
RUNTIME_DOMAIN_OWNERSHIP = (
    REPO_ROOT / "rust/crates/api-shell/src/runtime_domain_ownership.rs"
)
PHASE_D_PREP_DOC = (
    REPO_ROOT / "docs/backend-rust/phase-d-backup-export-restore-runtime-prep-20260411.md"
)
PHASE_D_BACKUP_EXPORT_RESTORE_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/phase-d-backup-export-restore-current/summary.json"
)


def now_utc_compact() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def ensure_artifact_dir(path: Path | None) -> Path:
    if path is not None:
        artifact_dir = path if path.is_absolute() else (REPO_ROOT / path)
        artifact_dir = artifact_dir.resolve()
        artifact_dir.mkdir(parents=True, exist_ok=True)
        return artifact_dir
    artifact_dir = (
        REPO_ROOT
        / ".omx"
        / "artifacts"
        / f"backend-rust-phase-d-backup-export-restore-runtime-prep-truth-{now_utc_compact()}"
    )
    artifact_dir.mkdir(parents=True, exist_ok=True)
    return artifact_dir


def display_path(path: Path) -> str:
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def _read(path: Path) -> str:
    return path.read_text()


def _read_json_if_exists(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    payload = json.loads(path.read_text())
    if not isinstance(payload, dict):
        return None
    return payload


def _normalize(text: str) -> str:
    return " ".join(text.split())


def _has_all(text: str, *needles: str) -> bool:
    return all(needle in text for needle in needles)


def audit_sources(
    *,
    backup_router: str,
    backup_service: str,
    backup_restore: str,
    backup_catalog: str,
    rust_candidate_write: str,
    runtime_domain_ownership: str,
) -> dict[str, bool]:
    normalized_router = _normalize(backup_router)
    normalized_service = _normalize(backup_service)
    normalized_restore = _normalize(backup_restore)
    normalized_catalog = _normalize(backup_catalog)
    normalized_rust = _normalize(rust_candidate_write)
    normalized_runtime = _normalize(runtime_domain_ownership)
    router_and_service = normalized_router + " " + normalized_service

    return {
        "export_runtime_is_first_route_driven_candidate": _has_all(
            normalized_router,
            '@router.post("/export", response_model=ExportResponse)',
            "job = AsyncJob(",
            "job_type=JobType.EXPORT",
            'status=JobStatus.PENDING',
            "await export_user_task.kiq(str(user.id), str(job.id))",
        )
        and _has_all(
            normalized_service,
            "async def export_user_task(",
            "if not settings.PYTHON_EXPORT_WORKER_ENABLED:",
            "python_export_worker_disabled",
            'job.status = "running"',
            "archive_path = export_file_path(uid, jid)",
            "size = await _write_archive(archive_path, payload, _uploads_dir(uid))",
            "cleaned = cleanup_old_exports_if_enabled(uid)",
            'job.status = "completed"',
            'job.status = "failed"',
        )
        and _has_all(
            normalized_catalog,
            "def public_job_result(job: AsyncJob) -> dict | None:",
            "if job.job_type != JobType.EXPORT:",
            "download_ready",
            "def public_job_error_message(job: AsyncJob) -> str | None:",
            "if job.job_type == JobType.EXPORT:",
        ),
        "restore_runtime_is_second_candidate_and_still_python_owned": _has_all(
            normalized_router,
            '@router.post("/restore", response_model=RestoreResponse)',
            "job = AsyncJob(",
            "job_type=JobType.RESTORE",
            'status=JobStatus.PENDING',
            "await restore_user_task.kiq(str(user.id), body.filename)",
        )
        and _has_all(
            normalized_service,
            "async def restore_user_task(",
            "if not settings.PYTHON_RESTORE_WORKER_ENABLED:",
            "python_restore_worker_disabled",
            'job.status = "running"',
            "result = await restore_from_backup(db, uid, filename)",
            'job.status = "completed"',
            'job.status = "failed"',
        )
        and _has_all(
            normalized_restore,
            "async def restore_from_backup(",
            'with tarfile.open(str(backup_path), "r:gz") as tar:',
            "_extract_upload_files(tar, _uploads_dir(user_id))",
            "rebuild_result = await enqueue_vector_rebuilds(db, user_id, _character_ids_from_backup(backup_data))",
        )
        and normalized_restore.count('user.status = "restoring"') >= 1
        and normalized_restore.count('user.status = "active"') >= 1,
        "import_is_request_scoped_closeout_not_taskiq_runtime": _has_all(
            normalized_router,
            '@router.post("/import", response_model=ImportResponse)',
            "job = AsyncJob(",
            "job_type=JobType.IMPORT",
            'status=JobStatus.RUNNING',
            "result = await import_user_data(db, user.id, str(tmp_path), mode=mode)",
        )
        and _has_all(
            normalized_restore,
            "async def import_user_data(",
            'user.status = "restoring"',
            'with tarfile.open(archive_path, "r:gz") as tar:',
            "rebuild_result = await enqueue_vector_rebuilds(",
            '"message": "Import (replace) completed"',
            'user.status = "active"',
        )
        and "import_user_task(" not in router_and_service,
        "landed_rust_slice_stays_internal_followup_only": _has_all(
            normalized_restore,
            'if settings.RUST_RUNTIME_MODE == "candidate_write":',
            "payload = await enqueue_candidate_backup_restore_vector_rebuilds(",
            "Rust backup-restore vector rebuild enqueue response validation failed",
        )
        and _has_all(
            normalized_rust,
            "async def enqueue_candidate_backup_restore_vector_rebuilds(",
            '"/_internal/candidate-write/backup-restore/vector-rebuilds/enqueue"',
        )
        and _has_all(
            normalized_runtime,
            'domain: "backup_restore_vector_rebuild_followup".to_string()',
            'surface: "internal_control_plane".to_string()',
            'owner: "rust".to_string()',
            "Rust batches vectors-mode memory rebuild enqueue plus warning aggregation after Python-owned restore/import execution completes; Python still owns restore/import worker closeout, import traffic, archive read/write, uploads extraction, import/restore status closeout, and storage/artifact rollback; exact POST /api/v1/data/restore trigger ingress can land on Rust only for restore-start job emission",
        ),
        "backup_creation_has_manual_and_cron_producer_transfer_below_storage_handoff": _has_all(
            normalized_service,
            "async def backup_user_task(",
            "if not settings.PYTHON_BACKUP_WORKER_ENABLED:",
            "python_backup_worker_disabled",
            "async def backup_cron_task() -> dict:",
            "rust_job = await create_candidate_backup_start(",
            "validated_job = _validate_candidate_backup_cron_start_payload(",
            "continue",
        )
        and _has_all(
            normalized_router,
            '@router.post("/backup", response_model=BackupCreateResponse)',
            "rust_payload = await create_candidate_backup_start(",
            "job_id = _validate_candidate_backup_start_payload(",
            "return await _materialize_backup_start_public_response(",
            "await backup_user_task.kiq(str(user.id), target_date)",
        ),
    }


def audit_doc(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "doc_keeps_candidate_order_explicit": _has_all(
            normalized,
            "1. export execution runtime",
            "2. restore execution runtime",
            "3. import closeout hardening only",
            "4. backup creation runtime",
            "the first D2 runtime owner transfer was export execution parity",
            "restore execution comes after export",
            "import remains request-scoped closeout",
            "backup creation runtime now has manual + cron producer transfer",
            "not a global storage/artifact owner flip",
        ),
        "doc_keeps_landed_rust_slice_narrow": _has_all(
            normalized,
            "backup_restore_vector_rebuild_followup",
            "only the internal",
            "still beneath Python-owned export/restore runtime, archive I/O, restore/import closeout, and storage/artifact rollback",
        ),
        "doc_keeps_nonclaims_explicit": _has_all(
            normalized,
            "It is **not**:",
            "backup/export/restore runtime ownership handoff",
            "archive/storage ownership handoff",
            "public `/api/v1/data` cutover",
            "global backup storage/artifact owner flip",
            "Phase 5 decommission",
            "Python retirement",
            "This prep note does **not** prove:",
            "restore/import status closeout handoff",
            "storage/artifact rollback handoff",
        ),
    }


def _evidence_ref_ready(status: Any) -> bool:
    if not isinstance(status, dict):
        return False
    return (
        status.get("ready") is True
        and isinstance(status.get("evidence_ref"), str)
        and bool(status.get("evidence_ref"))
    )


def phase_d_backup_export_restore_current_gates(
    runtime_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not runtime_summary:
        return {
            "phase_d_backup_export_restore_current_ready": False,
            "export_runtime_evidence_ready": False,
            "restore_runtime_evidence_ready": False,
            "backup_creation_transfer_evidence_ready": False,
            "import_closeout_boundary_evidence_ready": False,
            "backup_export_restore_dependency_chain_ready": False,
            "backup_export_restore_nonclaims_preserved": False,
        }

    export_ready = _evidence_ref_ready(
        runtime_summary.get("export_runtime_evidence")
    )
    restore_ready = _evidence_ref_ready(
        runtime_summary.get("restore_runtime_evidence")
    )
    backup_creation_ready = _evidence_ref_ready(
        runtime_summary.get("backup_creation_transfer_evidence")
    )
    import_boundary_ready = _evidence_ref_ready(
        runtime_summary.get("import_closeout_boundary_evidence")
    )

    stop_line = runtime_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("phase_d_backup_export_restore_runtime_prep_truth_ready") is True
        and stop_line.get("storage_artifact_blocker_truth_ready") is True
        and stop_line.get("phase5_completion_truth_ready") is True
        and stop_line.get("backup_export_restore_runtime_handoff_ready") is False
        and stop_line.get("storage_artifact_handoff_ready") is False
        and stop_line.get("public_data_cutover_ready") is False
        and stop_line.get("python_retirement_ready") is False
    )

    non_claims = " ".join(runtime_summary.get("non_claims", []))
    nonclaims_preserved = (
        "not backup/export/restore runtime ownership handoff" in non_claims
        and "not archive/storage ownership handoff" in non_claims
        and "not public `/api/v1/data` cutover" in non_claims
        and "not global backup storage/artifact owner flip" in non_claims
        and "not Phase 5 decommission" in non_claims
        and "not Python retirement" in non_claims
    )
    current_ready = (
        export_ready
        and restore_ready
        and backup_creation_ready
        and import_boundary_ready
        and dependency_ready
        and nonclaims_preserved
    )

    return {
        "phase_d_backup_export_restore_current_ready": current_ready,
        "export_runtime_evidence_ready": export_ready,
        "restore_runtime_evidence_ready": restore_ready,
        "backup_creation_transfer_evidence_ready": backup_creation_ready,
        "import_closeout_boundary_evidence_ready": import_boundary_ready,
        "backup_export_restore_dependency_chain_ready": dependency_ready,
        "backup_export_restore_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    backup_router: str,
    backup_service: str,
    backup_restore: str,
    backup_catalog: str,
    rust_candidate_write: str,
    runtime_domain_ownership: str,
    phase_d_prep_doc: str,
    runtime_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    source_checks = audit_sources(
        backup_router=backup_router,
        backup_service=backup_service,
        backup_restore=backup_restore,
        backup_catalog=backup_catalog,
        rust_candidate_write=rust_candidate_write,
        runtime_domain_ownership=runtime_domain_ownership,
    )
    doc_checks = audit_doc(phase_d_prep_doc)
    runtime_current = phase_d_backup_export_restore_current_gates(runtime_summary)

    stop_line = {
        "sources_ready": all(source_checks.values()),
        "doc_ready": all(doc_checks.values()),
    }
    stop_line["phase_d_backup_export_restore_runtime_prep_truth_ready"] = all(
        stop_line.values()
    )

    if stop_line["phase_d_backup_export_restore_runtime_prep_truth_ready"]:
        conclusion = (
            "Phase D backup/export/restore runtime prep truth is explicit and executable: "
            "export remains the first truthful D2 runtime candidate, restore remains second, "
            "import stays request-scoped closeout instead of a standalone TaskIQ lane, "
            "backup creation now has manual + cron producer transfer without a global "
            "storage/artifact owner flip, and the restore-side landed Rust slice remains "
            "the internal backup_restore_vector_rebuild_followup helper."
        )
    else:
        failing_checks = [
            name
            for name, ok in {**source_checks, **doc_checks}.items()
            if not ok
        ]
        conclusion = (
            "Phase D backup/export/restore runtime prep truth still drifts across repo-facing "
            f"artifacts: {', '.join(failing_checks)}."
        )

    return {
        "files": {
            "backup_router": display_path(BACKUP_ROUTER),
            "backup_service": display_path(BACKUP_SERVICE),
            "backup_restore": display_path(BACKUP_RESTORE),
            "backup_catalog": display_path(BACKUP_CATALOG),
            "rust_candidate_write": display_path(RUST_CANDIDATE_WRITE),
            "runtime_domain_ownership": display_path(RUNTIME_DOMAIN_OWNERSHIP),
            "phase_d_prep_doc": display_path(PHASE_D_PREP_DOC),
            "phase_d_backup_export_restore_current_summary": display_path(
                PHASE_D_BACKUP_EXPORT_RESTORE_CURRENT_SUMMARY
            ),
        },
        "checks": {
            "sources": source_checks,
            "doc": doc_checks,
            "phase_d_backup_export_restore_current": runtime_current,
        },
        "phase_d_backup_export_restore_current": runtime_current,
        "candidate_ordering": [
            "export_execution_runtime",
            "restore_execution_runtime",
            "import_closeout_hardening_only",
            "backup_creation_runtime_manual_and_cron_producer_transfer",
        ],
        "landed_rust_slice": "backup_restore_vector_rebuild_followup",
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Audit Phase D backup/export/restore runtime prep truth.",
    )
    parser.add_argument(
        "--artifacts-dir",
        type=Path,
        help="Optional artifact directory. Defaults under .omx/artifacts/.",
    )
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        backup_router=_read(BACKUP_ROUTER),
        backup_service=_read(BACKUP_SERVICE),
        backup_restore=_read(BACKUP_RESTORE),
        backup_catalog=_read(BACKUP_CATALOG),
        rust_candidate_write=_read(RUST_CANDIDATE_WRITE),
        runtime_domain_ownership=_read(RUNTIME_DOMAIN_OWNERSHIP),
        phase_d_prep_doc=_read(PHASE_D_PREP_DOC),
        runtime_summary=_read_json_if_exists(
            PHASE_D_BACKUP_EXPORT_RESTORE_CURRENT_SUMMARY
        ),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    print(
        "[phase-d-backup-export-restore-runtime-prep-truth] wrote "
        f"{display_path(summary_path)}"
    )
    return 0 if summary["stop_line"]["phase_d_backup_export_restore_runtime_prep_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
