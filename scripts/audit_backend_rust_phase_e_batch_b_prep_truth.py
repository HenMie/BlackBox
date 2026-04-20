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
MEDIA_ROUTER = REPO_ROOT / "backend/app/routers/media.py"
MEDIA_SERVICE = REPO_ROOT / "backend/app/services/media.py"
IMAGE_GEN_SERVICE = REPO_ROOT / "backend/app/services/image_gen.py"
RUST_CANDIDATE_WRITE = REPO_ROOT / "backend/app/services/rust_candidate_write.py"
RUST_API_APP = REPO_ROOT / "rust/crates/api-shell/src/app.rs"
RUNTIME_DOMAIN_OWNERSHIP = (
    REPO_ROOT / "rust/crates/api-shell/src/runtime_domain_ownership.rs"
)
PHASE_E_EXECUTION_BOARD = (
    REPO_ROOT
    / "docs/backend-rust/phase-e-storage-artifact-handoff-execution-board-20260411.md"
)
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"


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
        / f"backend-rust-phase-e-batch-b-prep-truth-{now_utc_compact()}"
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


def _normalize(text: str) -> str:
    return " ".join(text.split())


def _has_all(text: str, *needles: str) -> bool:
    return all(needle in text for needle in needles)


def _section(markdown: str, heading: str) -> str:
    lines = markdown.splitlines()
    start = lines.index(heading) + 1
    end = len(lines)
    for idx in range(start, len(lines)):
        if lines[idx].startswith("## "):
            end = idx
            break
    return "\n".join(lines[start:end])


def audit_sources(
    *,
    backup_router: str,
    backup_service: str,
    backup_restore: str,
    media_router: str,
    media_service: str,
    image_gen_service: str,
    rust_candidate_write: str,
    rust_api_app: str,
    runtime_domain_ownership: str,
) -> dict[str, bool]:
    normalized_backup_router = _normalize(backup_router)
    normalized_backup_service = _normalize(backup_service)
    normalized_backup_restore = _normalize(backup_restore)
    normalized_media_router = _normalize(media_router)
    normalized_media_service = _normalize(media_service)
    normalized_image_gen_service = _normalize(image_gen_service)
    normalized_rust_candidate_write = _normalize(rust_candidate_write)
    normalized_rust_api_app = _normalize(rust_api_app)
    normalized_runtime_domain_ownership = _normalize(runtime_domain_ownership)
    restore_stack = (
        normalized_backup_router
        + " "
        + normalized_backup_service
        + " "
        + normalized_backup_restore
    )

    return {
        "restore_route_and_task_closeout_stay_python_owned": _has_all(
            normalized_backup_router,
            '@router.post("/restore", response_model=RestoreResponse)',
            "job = AsyncJob(",
            "job_type=JobType.RESTORE",
            "status=JobStatus.PENDING",
            "await restore_user_task.kiq(str(user.id), body.filename)",
        )
        and _has_all(
            normalized_backup_service,
            "async def restore_user_task(",
            'job.status = "running"',
            "result = await restore_from_backup(db, uid, filename)",
            'job.status = "completed"',
            'job.status = "failed"',
        ),
        "restore_execution_and_import_closeout_stay_python_scoped": _has_all(
            normalized_backup_restore,
            "async def restore_from_backup(",
            'with tarfile.open(str(backup_path), "r:gz") as tar:',
            "_extract_upload_files(tar, _uploads_dir(user_id))",
            "await _wipe_and_import(db, user_id, backup_data, tar_opener)",
            "rebuild_result = await enqueue_vector_rebuilds(db, user_id, _character_ids_from_backup(backup_data))",
            "async def import_user_data(",
            'with tarfile.open(archive_path, "r:gz") as tar:',
            'if mode != "replace":',
            "await _wipe_and_import(db, user_id, import_data, tar_opener)",
            '"message": "Import (replace) completed"',
        )
        and normalized_backup_restore.count('user.status = "restoring"') >= 2
        and normalized_backup_restore.count('user.status = "active"') >= 2,
        "import_stays_request_scoped_not_runtime_lane": _has_all(
            normalized_backup_router,
            '@router.post("/import", response_model=ImportResponse)',
            "job_type=JobType.IMPORT",
            "status=JobStatus.RUNNING",
            "result = await import_user_data(db, user.id, str(tmp_path), mode=mode)",
        )
        and _has_all(
            normalized_backup_restore,
            "async def import_user_data(",
            'if mode != "replace":',
            'user.status = "restoring"',
            "rebuild_result = await enqueue_vector_rebuilds(",
            '"message": "Import (replace) completed"',
            'user.status = "active"',
        )
        and "import_user_task(" not in restore_stack,
        "upload_media_and_generated_image_storage_stay_python_owned": _has_all(
            normalized_media_router,
            'router = APIRouter(prefix="/api/v1/media", tags=["media"])',
            '@router.post("/upload", response_model=MediaAssetResponse, status_code=status.HTTP_201_CREATED)',
            '@router.get("", response_model=list[MediaAssetResponse])',
            "return FileResponse(",
            '@router.delete("/{media_id}", status_code=status.HTTP_204_NO_CONTENT)',
        )
        and _has_all(
            normalized_media_service,
            "DANGEROUS_EXTENSIONS",
            "def validate_mime_type(",
            "async def save_file(",
            "async def delete_file(",
        )
        and _has_all(
            normalized_image_gen_service,
            "async def create_detached_image_job(",
            "async def execute_image_job(",
            "Store the generated image as a MediaAsset",
            "Link to message via MessageMedia",
            "await save_file(storage_path, image_data)",
        ),
        "landed_rust_slice_stays_internal_followup_only": _has_all(
            normalized_backup_restore,
            'if settings.RUST_RUNTIME_MODE == "candidate_write":',
            "payload = await enqueue_candidate_backup_restore_vector_rebuilds(",
            "Rust backup-restore vector rebuild enqueue response validation failed",
        )
        and _has_all(
            normalized_rust_candidate_write,
            "async def enqueue_candidate_backup_restore_vector_rebuilds(",
            '"/_internal/candidate-write/backup-restore/vector-rebuilds/enqueue"',
        )
        and _has_all(
            normalized_rust_api_app,
            '.route( "/_internal/candidate-write/backup-restore/vector-rebuilds/enqueue", post(candidate_write_backup_restore_vector_rebuilds_enqueue), )',
            "async fn candidate_write_backup_restore_vector_rebuilds_enqueue(",
        )
        and _has_all(
            normalized_runtime_domain_ownership,
            'domain: "backup_restore_vector_rebuild_followup".to_string()',
            'surface: "internal_control_plane".to_string()',
            'owner: "rust".to_string()',
            'owner: "python".to_string()',
            "Python still owns restore/import public traffic, download/file-serving, archive read/write, uploads extraction, import/restore status closeout, and storage/artifact rollback",
            "candidate_write disabled; Python keeps restore/import post-processing and vectors-mode rebuild follow-up local after archive/import execution",
        ),
    }


def audit_phase_e_execution_board(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_restore_stop_lines_explicit": _has_all(
            normalized,
            "#### E3: Restore readability + stage-and-swap parity",
            "Python `POST /api/v1/data/restore` 仍创建 `AsyncJob(job_type=restore)` 并调用 `restore_user_task.kiq(...)`",
            "Python `restore_user_task` 仍负责 AsyncJob `running/completed/failed` closeout",
            "import 仍是 request-scoped `import_user_data(...)` closeout，不是单独 Rust/TaskIQ restore runtime",
            "当前 landed Rust slice 仍只有 internal `backup_restore_vector_rebuild_followup` helper",
            "因此 E3 当前不证明 restore runtime ownership handoff、Rust-side stage-and-swap parity、或 import/restore closeout handoff",
        ),
        "keeps_upload_media_stop_lines_explicit": _has_all(
            normalized,
            "#### E4: Upload / media path compatibility",
            "`/api/v1/media` upload/list/delete 仍全部由 Python router/service 执行",
            "`media.py` 仍负责 MIME detection、dangerous extension rejection、storage path resolution、以及 file save/delete",
            "`image_gen.py` 仍负责 detached image job create/execute 与 generated image storage write path",
            "当前没有 Rust upload/media candidate primitive 或 public route owner flip",
            "因此 E4 当前不证明 upload/media runtime ownership handoff、filesystem boundary handoff、或 generated-image storage ownership transfer",
        ),
    }


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    return {
        "indexes_batch_b_prep_truth_audit": _has_all(
            execution_addendum,
            "`audit_backend_rust_phase_e_batch_b_prep_truth.py`",
            "restore remains Python TaskIQ/runtime plus archive/import closeout",
            "upload/media remains Python route/storage-path owner",
            "internal `backup_restore_vector_rebuild_followup` helper",
        ),
        "keeps_batch_b_nonclaims_explicit": _has_all(
            normalized,
            "The Phase E Batch B restore/upload prep truth audit is **not** restore runtime ownership handoff",
            "**not** restore/import status closeout handoff",
            "**not** upload/media runtime or storage ownership handoff",
            "**not** generated-image storage ownership transfer",
            "**not** Rust-side stage-and-swap parity",
            "**not** public `/api/v1/data` or `/api/v1/media` cutover",
            "**not** Phase 5 decommission",
            "**not** Python retirement",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(content, "## Phase E Batch B restore/upload prep truth audit")
    normalized = _normalize(section)
    return {
        "indexes_batch_b_prep_truth_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_phase_e_batch_b_prep_truth.py --artifacts-dir .omx/artifacts/phase-e-batch-b-prep-truth-audit",
            "POST /api/v1/data/restore",
            "restore_user_task",
            "restore_from_backup(...)",
            "import_user_data(...)",
            "/api/v1/media",
            "media.py",
            "image_gen.py",
            "backup_restore_vector_rebuild_followup",
        ),
        "keeps_batch_b_verification_nonclaims_explicit": _has_all(
            section,
            "it does **not** prove restore runtime ownership handoff",
            "it does **not** prove restore/import status closeout handoff",
            "it does **not** prove upload/media runtime or storage ownership handoff",
            "it does **not** prove generated-image storage ownership transfer",
            "it does **not** prove Rust-side stage-and-swap parity",
            "it does **not** prove public `/api/v1/data` or `/api/v1/media` cutover",
            "it does **not** prove Phase 5 decommission",
            "it does **not** prove Python retirement",
            "it does **not** prove Phase 5 blocker closure",
        ),
    }


def build_summary(
    *,
    backup_router: str,
    backup_service: str,
    backup_restore: str,
    media_router: str,
    media_service: str,
    image_gen_service: str,
    rust_candidate_write: str,
    rust_api_app: str,
    runtime_domain_ownership: str,
    phase_e_execution_board: str,
    backend_rust_readme: str,
    verification_evidence: str,
) -> dict[str, Any]:
    source_checks = audit_sources(
        backup_router=backup_router,
        backup_service=backup_service,
        backup_restore=backup_restore,
        media_router=media_router,
        media_service=media_service,
        image_gen_service=image_gen_service,
        rust_candidate_write=rust_candidate_write,
        rust_api_app=rust_api_app,
        runtime_domain_ownership=runtime_domain_ownership,
    )
    phase_e_board_checks = audit_phase_e_execution_board(phase_e_execution_board)
    readme_checks = audit_readme(backend_rust_readme)
    verification_checks = audit_verification_evidence(verification_evidence)

    stop_line = {
        "sources_ready": all(source_checks.values()),
        "phase_e_board_ready": all(phase_e_board_checks.values()),
        "readme_ready": all(readme_checks.values()),
        "verification_ready": all(verification_checks.values()),
    }
    stop_line["phase_e_batch_b_prep_truth_ready"] = all(stop_line.values())

    if stop_line["phase_e_batch_b_prep_truth_ready"]:
        conclusion = (
            "Phase E Batch B restore/upload prep truth is explicit and executable: "
            "restore remains Python TaskIQ/runtime plus archive/import closeout, "
            "repo-local restore ingress compatibility now also exists for a "
            "Rust-compatible archive filename under the normal shipped backup root, "
            "upload/media remains Python route/storage-path owner, and the only "
            "landed Rust slice in this family remains the internal "
            "backup_restore_vector_rebuild_followup helper."
        )
    else:
        failing_checks = [
            name
            for name, ok in {
                **source_checks,
                **phase_e_board_checks,
                **readme_checks,
                **verification_checks,
            }.items()
            if not ok
        ]
        conclusion = (
            "Phase E Batch B restore/upload prep truth still drifts across repo-facing "
            f"artifacts: {', '.join(failing_checks)}."
        )

    return {
        "files": {
            "backup_router": display_path(BACKUP_ROUTER),
            "backup_service": display_path(BACKUP_SERVICE),
            "backup_restore": display_path(BACKUP_RESTORE),
            "media_router": display_path(MEDIA_ROUTER),
            "media_service": display_path(MEDIA_SERVICE),
            "image_gen_service": display_path(IMAGE_GEN_SERVICE),
            "rust_candidate_write": display_path(RUST_CANDIDATE_WRITE),
            "rust_api_app": display_path(RUST_API_APP),
            "runtime_domain_ownership": display_path(RUNTIME_DOMAIN_OWNERSHIP),
            "phase_e_execution_board": display_path(PHASE_E_EXECUTION_BOARD),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
        },
        "checks": {
            "sources": source_checks,
            "phase_e_execution_board": phase_e_board_checks,
            "readme": readme_checks,
            "verification": verification_checks,
        },
        "batch_b_scope": [
            "restore_runtime_and_import_closeout_remain_python_owned",
            "upload_media_and_generated_image_storage_remain_python_owned",
            "landed_rust_slice_remains_internal_followup_only",
        ],
        "landed_rust_slice": "backup_restore_vector_rebuild_followup",
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Audit Phase E Batch B restore/upload prep truth.",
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
        media_router=_read(MEDIA_ROUTER),
        media_service=_read(MEDIA_SERVICE),
        image_gen_service=_read(IMAGE_GEN_SERVICE),
        rust_candidate_write=_read(RUST_CANDIDATE_WRITE),
        rust_api_app=_read(RUST_API_APP),
        runtime_domain_ownership=_read(RUNTIME_DOMAIN_OWNERSHIP),
        phase_e_execution_board=_read(PHASE_E_EXECUTION_BOARD),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    print("[phase-e-batch-b-prep-truth] wrote " + display_path(summary_path))
    return 0 if summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
