#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKUP_ROUTER = REPO_ROOT / "backend/app/routers/backup.py"
BACKUP_SERVICE = REPO_ROOT / "backend/app/services/backup.py"
BACKUP_CATALOG = REPO_ROOT / "backend/app/services/backup_catalog.py"
RUST_CANDIDATE_WRITE = REPO_ROOT / "rust/crates/runtime-kernel/src/candidate_write.rs"
RUST_API_CANDIDATE_WRITE = REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
RUST_APP = REPO_ROOT / "rust/crates/api-shell/src/app.rs"
RUST_PUBLIC_API_MOD = REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs"
RUST_PUBLIC_API_BACKUP = REPO_ROOT / "rust/crates/api-shell/src/public_api/backup.rs"
RUST_EXPORT_HISTORY_LOOKUP = (
    REPO_ROOT / "rust/crates/api-shell/src/async_job_export_history_lookup.rs"
)
RUST_EXPORT_HISTORY = REPO_ROOT / "rust/crates/api-shell/src/async_job_export_history.rs"
RUST_BACKUP_JOB_STATUS_LOOKUP = (
    REPO_ROOT / "rust/crates/api-shell/src/async_job_backup_job_status_lookup.rs"
)
RUST_STORAGE_PROBE = (
    REPO_ROOT / "rust/crates/api-shell/src/bin/storage_mixed_artifact_probe.rs"
)
BACKUP_SERVICE_TEST = REPO_ROOT / "backend/tests/unit/services/test_backup_service.py"
BACKUP_ROUTER_TEST = REPO_ROOT / "backend/tests/api/test_backup_router.py"
PHASE5_BLOCKERS = (
    REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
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
        / f"backend-rust-batch-a-export-first-live-writer-feasibility-{now_utc_compact()}"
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


def _has_ordered_substrings(text: str, *needles: str) -> bool:
    cursor = 0
    for needle in needles:
        idx = text.find(needle, cursor)
        if idx == -1:
            return False
        cursor = idx + len(needle)
    return True


def _section(markdown: str, heading: str) -> str:
    lines = markdown.splitlines()
    start = lines.index(heading) + 1
    end = len(lines)
    for idx in range(start, len(lines)):
        if lines[idx].startswith("## "):
            end = idx
            break
    return "\n".join(lines[start:end])


def _slice_between(content: str, start_marker: str, end_marker: str) -> str:
    try:
        start = content.index(start_marker)
    except ValueError:
        return ""
    try:
        end = content.index(end_marker, start)
    except ValueError:
        end = len(content)
    return content[start:end]


def _function_block(content: str, function_name: str) -> str:
    start_marker = f"async def {function_name}("
    try:
        start = content.index(start_marker)
    except ValueError:
        start_marker = f"def {function_name}("
        try:
            start = content.index(start_marker)
        except ValueError:
            return ""
    next_test = content.find("\n@pytest", start + len(start_marker))
    next_async_def = content.find("\nasync def test_", start + len(start_marker))
    next_def = content.find("\ndef test_", start + len(start_marker))
    candidates = [
        idx
        for idx in (next_test, next_async_def, next_def)
        if idx != -1
    ]
    end = min(candidates) if candidates else len(content)
    return content[start:end]


def _table_rows(markdown: str, heading: str) -> list[dict[str, str]]:
    lines = markdown.splitlines()
    start = lines.index(heading)
    table_start = start + 1
    while table_start < len(lines) and not lines[table_start].startswith("|"):
        table_start += 1
    headers = [cell.strip() for cell in lines[table_start].split("|")[1:-1]]
    rows: list[dict[str, str]] = []
    for line in lines[table_start + 2 :]:
        if not line.startswith("|"):
            break
        values = [cell.strip() for cell in line.split("|")[1:-1]]
        rows.append(dict(zip(headers, values, strict=True)))
    return rows


def _extract_candidate_variants(content: str) -> list[str]:
    match = re.search(
        r"pub enum CandidateWriteDomain \{(?P<body>.*?)\n\}",
        content,
        re.S,
    )
    if match is None:
        return []
    return re.findall(r"^\s*([A-Za-z0-9_]+),$", match.group("body"), re.M)


def _extract_candidate_all_members(content: str) -> list[str]:
    match = re.search(
        r"pub const ALL: \[Self; \d+\] = \[(?P<body>.*?)\];",
        content,
        re.S,
    )
    if match is None:
        return []
    return re.findall(r"Self::([A-Za-z0-9_]+)", match.group("body"))


def audit_python_export_owner_chain(
    backup_router: str,
    backup_service: str,
    backup_catalog: str,
) -> dict[str, bool]:
    normalized_router = _normalize(backup_router)
    normalized_service = _normalize(backup_service)
    normalized_catalog = _normalize(backup_catalog)
    return {
        "python_export_owner_chain_ready_python_rollback_path": _has_all(
            normalized_router,
            '@router.post("/export", response_model=ExportResponse)',
            "job = AsyncJob(",
            "job_type=JobType.EXPORT",
            "await export_user_task.kiq(str(user.id), str(job.id))",
        ),
        "python_export_task_still_owns_archive_write": _has_all(
            normalized_service,
            "async def export_user_task(",
            "archive_path = export_file_path(uid, jid)",
            "payload = await _export_user_data(db, uid)",
            "size = await _write_archive(archive_path, payload, _uploads_dir(uid))",
            "cleaned = cleanup_old_exports_if_enabled(uid)",
        ),
        "python_export_catalog_visibility_still_tracks_storage_paths_below_ingress": _has_all(
            normalized_router,
            "def _build_job_status_response(job: AsyncJob) -> JobStatusResponse:",
            "result=public_job_result(job)",
            "async def _materialize_backup_job_status_response(job: AsyncJob) -> JobStatusResponse:",
            "public_result = public_job_result(job)",
            '"export_file_exists": ( bool(public_result and public_result.get("download_ready"))',
        )
        and _has_all(
            normalized_catalog,
            "def export_file_path(user_id: uuid.UUID, job_id: uuid.UUID) -> Path:",
            "def export_record_from_job(job: AsyncJob) -> ExportRecord:",
            'file_exists = export_file_path(job.user_id, job.id).exists() if filename else False',
            "download_ready=job.status == JobStatus.COMPLETED and file_exists",
            "async def _export_user_data(db: AsyncSession, user_id: uuid.UUID) -> dict:",
            "async def _write_archive(",
            "async def list_export_records(",
            "def public_job_result(job: AsyncJob) -> dict | None:",
            'file_exists = export_file_path(job.user_id, job.id).exists()',
            '"download_ready": job.status == JobStatus.COMPLETED and file_exists',
        ),
    }


def audit_rust_candidate_domain_catalog(content: str) -> dict[str, bool]:
    variants = _extract_candidate_variants(content)
    all_members = _extract_candidate_all_members(content)
    expected = [
        "ChatMessageStream",
        "TokenUsageLedger",
        "MemoryWriteback",
        "ExportArtifact",
        "BackupArtifact",
        "RestoreTrigger",
    ]
    return {
        "candidate_write_domain_catalog_includes_export_lane": variants == expected
        and all_members == expected,
    }


def audit_rust_route_surfaces(
    public_api_mod: str,
    public_api_backup: str,
    app: str,
) -> dict[str, bool]:
    normalized_mod = _normalize(public_api_mod)
    normalized_backup = _normalize(public_api_backup)
    normalized_app = _normalize(app)
    return {
        "rust_public_backup_routes_include_export_trigger_and_download_surfaces": _has_ordered_substrings(
            normalized_mod,
            '.route("/api/v1/data/export", post(backup::trigger_export))',
            '"/api/v1/data/export/{job_id}/download"',
            'get(backup::download_export)',
            '.route("/api/v1/data/backups", get(backup::get_backup_list))',
            '.route("/api/v1/data/exports", get(backup::get_export_history))',
            '.route("/api/v1/data/jobs/{job_id}", get(backup::get_job_status))',
        )
        and _has_all(
            normalized_backup,
            "pub async fn trigger_export(",
            "start_export_runtime(&CandidateExportStartRequest { user_id: user.id })",
            "Json(materialize_export_start_response(&response.job_id))",
            "pub async fn download_export(",
            "materialize_export_download_not_ready_detail(&job.status)",
            "materialize_export_download_missing_file_detail()",
            "ServeFile::new(&file_path)",
            "header::CONTENT_DISPOSITION",
            "pub async fn get_backup_list(",
            "load_backup_list(&BackupListLookupRequest { user_id: user.id })",
            "pub async fn get_export_history(",
            "load_export_history(&ExportHistoryLookupRequest { user_id: user.id })",
            "pub async fn get_job_status(",
            "load_backup_job_status(&AsyncJobBackupStatusLookupRequest {",
        )
        and "FileResponse" not in public_api_backup,
        "rust_internal_backup_export_surfaces_include_export_runtime_start": _has_all(
            normalized_app,
            '"/_internal/backup/job-status/lookup"',
            '"/_internal/backup/export-history/lookup"',
            '"/_internal/backup/list/lookup"',
            '"/_internal/backup/export-start/materialize"',
            '"/_internal/candidate-write/export/start"',
            '"/_internal/backup/export-download/not-ready/materialize"',
            '"/_internal/backup/export-download/missing-file/materialize"',
            "async fn export_history_lookup(",
            "load_export_history(&request)",
            "async fn export_start_materialize(",
            "Json(materialize_export_start_response(&request.job_id))",
            "async fn candidate_write_export_start(",
            ".start_export_runtime(&request)",
        ),
        "rust_public_export_history_tests_lock_completed_and_failed_public_shape": _has_all(
            normalized_backup,
            "async fn public_export_history_handler_materializes_sanitized_public_shape()",
            '"status": "completed"',
            '"download_ready": true',
            '"status": "failed"',
            '"error_message": "Export failed. Please try again. If the problem persists, contact support."',
            '"download_ready": false',
        ),
    }


def audit_rust_lookup_ports(
    export_history_contracts: str,
    export_history_lookup: str,
    backup_job_status_lookup: str,
) -> dict[str, bool]:
    normalized_contracts = _normalize(export_history_contracts)
    normalized_history = _normalize(export_history_lookup)
    normalized_status = _normalize(backup_job_status_lookup)
    return {
        "rust_lookup_ports_only_read_async_jobs_and_filesystem_visibility": _has_all(
            normalized_history,
            "fn export_file_exists_no_follow(path: &Path) -> bool",
            "fs::symlink_metadata(storage_root).is_ok_and(|metadata| metadata.file_type().is_dir())",
            "fs::symlink_metadata(export_parent).is_ok_and(|metadata| metadata.file_type().is_dir())",
            "fs::symlink_metadata(parent).is_ok_and(|metadata| metadata.file_type().is_dir())",
            "fs::symlink_metadata(path).is_ok_and(|metadata| metadata.file_type().is_file())",
            "async fn load_export_history(",
            "FROM async_jobs",
            "job_type = 'export'",
            "export_file_exists_no_follow(&self.export_file_path(user_id, job_id))",
            "export_file_exists:",
            "fn export_file_exists_no_follow_rejects_symlinked_leaf()",
            "fn export_file_exists_no_follow_rejects_symlinked_export_parent()",
            "fn export_file_exists_no_follow_rejects_symlinked_storage_root()",
            "fn export_file_exists_no_follow_rejects_symlinked_user_export_dir()",
        )
        and _has_all(
            normalized_status,
            'const SUPPORTED_PUBLIC_JOB_TYPES: [&str; 4] = ["backup", "export", "restore", "import"]',
            "fn export_file_exists_no_follow(path: &Path) -> bool",
            "fs::symlink_metadata(storage_root).is_ok_and(|metadata| metadata.file_type().is_dir())",
            "fs::symlink_metadata(export_parent).is_ok_and(|metadata| metadata.file_type().is_dir())",
            "fs::symlink_metadata(parent).is_ok_and(|metadata| metadata.file_type().is_dir())",
            "fs::symlink_metadata(path).is_ok_and(|metadata| metadata.file_type().is_file())",
            "async fn load_backup_job_status(",
            "FROM async_jobs",
            ".bind(SUPPORTED_PUBLIC_JOB_TYPES.to_vec())",
            'export_file_exists: job_type == "export"',
            "export_file_exists_no_follow(&self.export_file_path(user_id, job_id))",
            "fn export_file_exists_no_follow_rejects_symlinked_leaf()",
            "fn export_file_exists_no_follow_rejects_symlinked_export_parent()",
            "fn export_file_exists_no_follow_rejects_symlinked_storage_root()",
            "fn export_file_exists_no_follow_rejects_symlinked_user_export_dir()",
        ),
        "rust_export_history_public_shape_keeps_download_ready_and_sanitized_error_semantics": _has_all(
            normalized_contracts,
            'name: "completed_export_history_exposes_download_ready"',
            "download_ready: true",
            'name: "failed_export_history_keeps_sanitized_error"',
            "EXPORT_FAILURE_MESSAGE",
            "public_export_history_error_message(job)",
            'download_ready: job.status == "completed" && job.export_file_exists',
        ),
    }


def audit_probe_only(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "rust_storage_probe_stays_compatibility_tooling_only": _has_all(
            normalized,
            "storage_mixed_artifact_probe write-compatible-artifacts",
            '"write-compatible-artifacts" => write_compatible_artifacts(&args[2..])',
            '"list-backups" => list_backups(&args[2..])',
            '"export-exists" => export_exists(&args[2..])',
            "create_archive(&backup_path",
            "create_archive(&export_path",
            "build_backup_list_lookup_service(&storage_root)",
        )
        and '"/api/v1/data/export"' not in content,
    }


def audit_rust_runtime_attribution(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "rust_export_start_queue_preserves_user_and_job_attribution": _has_all(
            normalized,
            "async fn start_export_runtime_enqueues_export_job()",
            "export_entries: Arc<Mutex<Vec<CandidateExportExecuteRequest>>>",
            "self.export_entries.lock().unwrap().push(request.clone())",
            "assert_eq!(queued[0].user_id, user_id)",
            "assert_eq!(queued[0].job_id.to_string(), response.job_id)",
        ),
        "rust_export_runtime_traces_same_artifact_from_start_queue_to_execute": _has_all(
            normalized,
            "async fn export_runtime_traces_start_queue_and_execute_for_same_artifact()",
            "let start_response = service",
            "let queued_request = {",
            "assert_eq!(queued_request.user_id, user_id)",
            "assert_eq!(queued_request.job_id.to_string(), start_response.job_id)",
            "let execute_response = service",
            "assert_eq!(execute_response.job_id, start_response.job_id)",
            'Some(format!("{}.tar.gz", start_response.job_id))',
            'entry == &format!("export_start:{user_id}")',
            '"export_execute:{}:{}:/tmp/blackbox-export-storage"',
            "queued_request.user_id, queued_request.job_id",
        ),
        "rust_export_execute_repo_record_preserves_user_job_and_storage_attribution": _has_all(
            normalized,
            '"export_execute:{}:{}:{}"',
            "request.user_id, request.job_id, storage_path",
            "async fn candidate_write_mode_executes_export_runtime_via_repo()",
            '"export_execute:{}:{}:/tmp/blackbox-export-storage"',
            "request.user_id, request.job_id",
        ),
        "rust_export_worker_payload_uses_dedicated_export_task_name": _has_all(
            normalized,
            "fn export_execute_payload_uses_rust_worker_task_name()",
            "let payload = build_export_execute_payload(&request)",
            'assert_eq!(payload["task_name"], EXPORT_EXECUTE_TASK_NAME)',
            'assert_eq!(payload["kwargs"]["user_id"], request.user_id.to_string())',
            'assert_eq!(payload["kwargs"]["job_id"], request.job_id.to_string())',
        ),
    }


def audit_repo_local_export_archive_parity(
    backup_service_test: str,
    backup_router_test: str,
    rust_storage_probe: str,
) -> dict[str, bool]:
    normalized_service_test = _normalize(backup_service_test)
    normalized_router_test = _normalize(backup_router_test)
    normalized_export_candidate_write_test = _normalize(
        _function_block(
            backup_router_test,
            "test_trigger_export_candidate_write_path_skips_python_async_job_creation_and_writer_enqueue",
        )
    )
    normalized_probe = _normalize(rust_storage_probe)
    return {
        "probe_generated_export_archive_is_python_list_visible": _has_all(
            normalized_service_test,
            "async def test_probe_generated_export_archive_is_list_visible_and_download_ready",
            '"storage_mixed_artifact_probe"',
            '"write-compatible-artifacts"',
            'str(RUST_PROBE_EXPORT_JOB_ID)',
            'created["export_path"]',
            "records = await list_export_records(mock_db, USER_ID)",
            "record.download_ready is True",
        )
        and _has_all(
            normalized_probe,
            "storage_mixed_artifact_probe write-compatible-artifacts",
            "create_archive(&export_path",
            '"export-exists" => export_exists(&args[2..])',
        ),
        "public_export_history_and_download_accept_compatible_archive_under_normal_root": _has_all(
            normalized_router_test,
            "async def test_get_export_history_reads_rust_compatible_archive_from_normal_export_root",
            'await client.get("/api/v1/data/exports")',
            '"download_ready": True',
            "async def test_download_export_reads_rust_compatible_archive_from_normal_export_root",
            'await client.get(f"/api/v1/data/export/{rust_job_id}/download")',
            'assert resp.content == b"rust-compatible export archive"',
        ),
        "candidate_write_export_trigger_does_not_enqueue_python_export_task": _has_all(
            normalized_router_test,
            "async def test_trigger_export",
            '"app.routers.backup.create_candidate_export_start"',
            '"app.routers.backup.rust_candidate_write_enabled"',
            '"app.routers.backup.export_user_task"',
            "mock_export_task.kiq = AsyncMock()",
            "mock_export_task.kiq.assert_not_awaited()",
        ),
        "candidate_write_export_trigger_skips_python_async_job_creation": _has_all(
            normalized_export_candidate_write_test,
            "async def test_trigger_export_candidate_write_path_skips_python_async_job_creation_and_writer_enqueue",
            "mock_db.add = MagicMock()",
            "mock_db.commit = AsyncMock()",
            "mock_db.refresh = AsyncMock()",
            "mock_db.add.assert_not_called()",
            "mock_db.commit.assert_not_awaited()",
            "mock_db.refresh.assert_not_awaited()",
        ),
    }


def audit_phase5_blockers(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    truthful_statement = _normalize(_section(content, "## Truthful current statement"))
    matrix_rows = _table_rows(content, "## Current blocker matrix")
    storage_row = next(
        row
        for row in matrix_rows
        if row["Blocker"] == "Storage / artifact ownership still remains Python"
    )
    ordered_truth = _has_ordered_substrings(
        truthful_statement,
        "Exports may now be the first truthful Batch A live owner-flip candidate",
        "internal Rust export runtime primitive",
        "`rust/crates/runtime-kernel/src/candidate_write.rs` now exposes `export_artifact`",
        "`rust/crates/api-shell/src/app.rs` now adds `/_internal/candidate-write/export/start`",
        "`rust/crates/api-shell/src/public_api/mod.rs` now exposes public Rust",
        "`POST /api/v1/data/export` plus",
        "`GET /api/v1/data/export/{job_id}/download`",
        "export download/file-serving can now land on Rust on the exact-match route, but storage/artifact owner flip remains Python-owned",
        "Isolated local repo-head Rust export live proof now exists",
        ".omx/artifacts/phase-e-local-artifact-worker-live-export-20260422/summary.json",
        "local Rust API/export-worker/gateway images complete a gateway exact-match export",
        "completed` / `download_ready=true`",
        ".omx/artifacts/phase-e-local-rollback-discoverability-export-20260422/summary-live.json",
        "the separate rollback-supplement Rust-produced export job/list/download",
        "restoring the gateway baseline kept the rollback-supplement job/list/download checks at 200",
        "truthful published baseline/rollback pair `v0.2.12` / `v0.2.13` now exists for `blackbox-rust-export-worker`",
        "published release tags and per-unit Docker manifests are both present for the audited set",
        "published-tag restart drill proves image-tag rollback across that artifact-worker pair",
        "still not published/shipped release-path artifact-worker proof",
        "Python still owns `backend/app/routers/backup.py::trigger_export` -> `backend/app/services/backup.py::export_user_task` -> `backend/app/services/backup_catalog.py::_export_user_data` / `_write_archive` / `_uploads_dir`",
        "rollback/current owner path.",
    )
    return {
        "phase5_storage_blocker_indexes_export_first_feasibility_audit": _has_all(
            storage_row["Exact repo evidence"],
            "scripts/audit_backend_rust_batch_a_live_candidate_selection.py",
            "scripts/audit_backend_rust_batch_a_export_first_live_writer_feasibility.py",
        ),
        "phase5_storage_blocker_keeps_export_first_below_live_writer_claims": _has_all(
            truthful_statement,
            "Batch A live candidate selection truth, export-first live writer feasibility truth",
            "first truthful candidate",
            "current missing-primitives state",
            "live writer/handoff/readiness claims",
            "export download/file-serving can now land on Rust on the exact-match route, but storage/artifact owner flip remains Python-owned",
        )
        and ordered_truth
        and _has_all(
            normalized,
            "This artifact does **not** approve Phase 5 decommission.",
            "completed Phase 5 Python decommission",
        ),
    }


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    export_item = _normalize(
        _slice_between(
            content,
            "37s4. `audit_backend_rust_batch_a_export_first_live_writer_feasibility.py`",
            "37s5. `audit_backend_rust_batch_a_backup_writer_feasibility.py`",
        )
    )
    return {
        "indexes_export_first_live_writer_feasibility_audit": _has_all(
            export_item,
            "`audit_backend_rust_batch_a_export_first_live_writer_feasibility.py`",
            "real internal Rust export runtime primitive",
            "gateway exact-match public trigger + download traffic can now land on Rust while storage/artifact ownership remains Python",
            "`trigger_export -> export_user_task -> _export_user_data/_write_archive/_uploads_dir`",
            "Isolated local repo-head Rust export live proof now exists",
            ".omx/artifacts/phase-e-local-artifact-worker-live-export-20260422/summary.json",
            ".omx/artifacts/phase-e-local-rollback-discoverability-export-20260422/summary-live.json",
            "This closes a **local repo-head rollback discoverability** slice for export only, not a published/shipped release-path proof or handoff claim.",
            "`blackbox-rust-export-worker`",
            "Repo-local Rust-produced export archive/list/download parity also still exists through compatibility-only tooling under the normal export root",
            "truthful published baseline/rollback pair `v0.2.12` → `v0.2.13` now extends to `blackbox-rust-export-worker`",
            "published release tags and per-unit Docker manifests are both present for the audited set",
            "published-tag restart drill proves image-tag rollback across that artifact-worker pair",
            "export-first live writer feasibility audit is **not** public Rust export route ownership handoff",
        )
        and _has_ordered_substrings(
            export_item,
            "public Rust `POST /api/v1/data/export`",
            "`GET /api/v1/data/export/{job_id}/download`",
        )
        and _has_all(
            normalized,
            "`audit_backend_rust_storage_artifact_blocker_truth.py` records the top-level",
            "`audit_backend_rust_batch_a_live_candidate_selection.py` plus `audit_backend_rust_batch_a_export_first_live_writer_feasibility.py`",
            "export-first candidate-selection and missing-primitives truth only",
            "not public owner-flip or handoff proof",
        ),
        "keeps_export_first_live_writer_feasibility_nonclaims_explicit": _has_all(
            normalized,
            "The export-first live writer feasibility audit is **not** public Rust export route ownership handoff",
            "**not** Python stop-writing proof",
            "**not** a live owner flip",
            "**not** full storage/artifact handoff",
            "**not** rollback discoverability after a real handoff",
            "**not** storage/artifact ownership handoff",
            "**not** Phase 5 decommission",
            "**not** Python retirement",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(content, "## Batch A export-first live writer feasibility audit")
    normalized = _normalize(section)
    return {
        "indexes_export_first_live_writer_feasibility_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_batch_a_export_first_live_writer_feasibility.py --artifacts-dir .omx/artifacts/batch-a-export-first-live-writer-feasibility-audit",
            "real internal Rust export runtime primitive",
            "`rust/crates/runtime-kernel/src/candidate_write.rs`",
            "`/_internal/candidate-write/export/start`",
            "public Rust `POST /api/v1/data/export`",
            "`GET /api/v1/data/export/{job_id}/download`",
            "gateway exact-match public trigger + download traffic can now land on Rust while storage/artifact ownership remains Python for the shipped export path",
            "Rust public trigger/download ingress and internal export runtime are landed",
            "Python still owns archive discoverability/storage owner chain and rollback target semantics beneath the same shipped-path split",
            "Focused repo-local Rust-produced export archive/list/download parity also still exists for the still-Python-owned visibility surface",
            "Isolated local repo-head Rust export live proof now also exists",
            ".omx/artifacts/phase-e-local-artifact-worker-live-export-20260422/summary.json",
            ".omx/artifacts/phase-e-local-rollback-discoverability-export-20260422/summary-live.json",
            "the separate rollback-supplement Rust-produced export job returned 200 for job status, export list, and download",
            "those rollback-supplement checks still returned 200",
            "`blackbox-rust-export-worker`",
            "`GET /api/v1/data/jobs/{job_id}`, `GET /api/v1/data/exports`, and `GET /api/v1/data/export/{job_id}/download` observe that Rust-produced archive as `completed` / `download_ready=true`",
            "truthful published baseline/rollback pair `v0.2.12` / `v0.2.13` now exists for `blackbox-rust-export-worker`",
            "published release tags and per-unit Docker manifests are both present for the audited set",
            "published-tag restart drill proves image-tag rollback across that artifact-worker pair",
            "candidate_write_mode_executes_export_runtime_via_repo",
            "read_only_parity_blocks_export_runtime_execution",
            "write_export_archive_packs_data_json_and_upload_files",
            "cleanup_old_exports_removes_oldest_archives_beyond_keep_limit",
            "start_export_runtime_marks_job_failed_when_queue_enqueue_fails",
            "completed export history `download_ready=true` plus sanitized failed-export error public-shape coverage",
            "repo-side execute gating, archive packing, and export",
            "retention cleanup behavior",
            "export-history discoverability/materialization semantics only",
        )
        and _has_ordered_substrings(
            normalized,
            "public Rust `POST /api/v1/data/export`",
            "`GET /api/v1/data/export/{job_id}/download`",
        ),
        "keeps_export_first_live_writer_feasibility_nonclaims_explicit": _has_all(
            section,
            "does **not** prove public Rust export route ownership handoff",
            "does **not** prove Python stop-writing proof",
            "does **not** prove a live owner flip",
            "does **not** prove full storage/artifact handoff",
            "does **not** prove rollback discoverability after real handoff",
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove Phase 5 decommission",
            "does **not** prove Python retirement",
        ),
    }


def build_summary(
    *,
    backup_router: str,
    backup_service: str,
    backup_catalog: str,
    rust_candidate_write: str,
    rust_app: str,
    rust_public_api_mod: str,
    rust_public_api_backup: str,
    rust_api_candidate_write: str,
    rust_export_history: str,
    rust_export_history_lookup: str,
    rust_backup_job_status_lookup: str,
    rust_storage_probe: str,
    backup_service_test: str,
    backup_router_test: str,
    phase5_blockers: str,
    backend_rust_readme: str,
    verification_evidence: str,
) -> dict[str, Any]:
    python_owner_chain = audit_python_export_owner_chain(
        backup_router,
        backup_service,
        backup_catalog,
    )
    candidate_domains = audit_rust_candidate_domain_catalog(rust_candidate_write)
    route_surfaces = audit_rust_route_surfaces(
        rust_public_api_mod,
        rust_public_api_backup,
        rust_app,
    )
    lookup_ports = audit_rust_lookup_ports(
        rust_export_history,
        rust_export_history_lookup,
        rust_backup_job_status_lookup,
    )
    probe_only = audit_probe_only(rust_storage_probe)
    runtime_attribution = audit_rust_runtime_attribution(rust_api_candidate_write)
    repo_local_export_archive_parity = audit_repo_local_export_archive_parity(
        backup_service_test,
        backup_router_test,
        rust_storage_probe,
    )
    phase5 = audit_phase5_blockers(phase5_blockers)
    readme = audit_readme(backend_rust_readme)
    verification = audit_verification_evidence(verification_evidence)

    stop_line = {
        "python_export_owner_chain_ready": all(python_owner_chain.values()),
        "candidate_write_domain_catalog_ready": all(candidate_domains.values()),
        "rust_route_surfaces_ready": all(route_surfaces.values()),
        "rust_lookup_ports_ready": all(lookup_ports.values()),
        "compatibility_probe_boundary_ready": all(probe_only.values()),
        "rust_runtime_attribution_ready": all(runtime_attribution.values()),
        "repo_local_export_archive_parity_ready": all(repo_local_export_archive_parity.values()),
        "router_candidate_write_non_python_writer_boundary_ready": repo_local_export_archive_parity[
            "candidate_write_export_trigger_skips_python_async_job_creation"
        ],
        "phase5_blockers_ready": all(phase5.values()),
        "readme_ready": all(readme.values()),
        "verification_evidence_ready": all(verification.values()),
    }
    stop_line["batch_a_export_first_live_writer_feasibility_ready"] = all(
        stop_line.values()
    )

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "batch_a_export_first_live_writer_feasibility_ready" and not ok
    ]
    if stop_line["batch_a_export_first_live_writer_feasibility_ready"]:
        conclusion = (
            "Batch A export-first live writer feasibility is now explicit and executable "
            "across the current Python export owner chain, Rust candidate-domain catalog, "
            "Rust public/internal backup-export surfaces, repo-local Rust-produced export "
            "archive/list/download parity, Rust runtime attribution checks, top-level Phase 5 blocker wording, README index, "
            "and verification map. Exports may be the first truthful Batch A live owner-flip "
            "candidate, and the repo now has a real internal Rust export runtime primitive. "
            "The repo now also has public Rust trigger/download surfaces, and the shipped "
            "public ingress split is already recorded: gateway exact-match public trigger + "
            "download traffic can now land on Rust while storage/artifact ownership remains "
            "Python. Isolated local repo-head Rust export live proof now exists, and a "
            "local repo-head export rollback discoverability supplement now also exists "
            "for the same narrow exact-match drill shape. The shipped Python router test "
            "surface now also locks one narrower non-Python-writer boundary: when the "
            "candidate-write branch is enabled, the public trigger path skips local AsyncJob "
            "creation and does not enqueue Python `export_user_task`. Repo-local Rust-produced export "
            "archive/list/download parity also still exists through compatibility-only "
            "tooling under the normal export root, but published/shipped release-path "
            "artifact-worker proof, Python stop-writing proof, and rollback "
            "discoverability after a real export owner flip remain missing."
        )
    else:
        conclusion = (
            "Batch A export-first live writer feasibility truth still drifts across repo-facing artifacts: "
            + ", ".join(failing_checks)
            + "."
        )

    return {
        "files": {
            "backup_router": display_path(BACKUP_ROUTER),
            "backup_service": display_path(BACKUP_SERVICE),
            "backup_catalog": display_path(BACKUP_CATALOG),
            "rust_candidate_write": display_path(RUST_CANDIDATE_WRITE),
            "rust_app": display_path(RUST_APP),
            "rust_public_api_mod": display_path(RUST_PUBLIC_API_MOD),
            "rust_public_api_backup": display_path(RUST_PUBLIC_API_BACKUP),
            "rust_api_candidate_write": display_path(RUST_API_CANDIDATE_WRITE),
            "rust_export_history": display_path(RUST_EXPORT_HISTORY),
            "rust_export_history_lookup": display_path(RUST_EXPORT_HISTORY_LOOKUP),
            "rust_backup_job_status_lookup": display_path(RUST_BACKUP_JOB_STATUS_LOOKUP),
            "rust_storage_probe": display_path(RUST_STORAGE_PROBE),
            "backup_service_test": display_path(BACKUP_SERVICE_TEST),
            "backup_router_test": display_path(BACKUP_ROUTER_TEST),
            "phase5_blockers": display_path(PHASE5_BLOCKERS),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
        },
        "feasibility": {
            "selected_candidate": "exports",
            "status": "blocked",
            "missing_primitives": [
                "published baseline/rollback pair is closed for blackbox-rust-export-worker on the same gateway exact-match export path, but shipped-path Rust write proof is still missing",
                "no Python stop-writing proof after a controlled export owner flip",
                "no post-handoff rollback discoverability proof after a real export owner flip",
            ],
        },
        "checks": {
            "python_export_owner_chain": python_owner_chain,
            "candidate_write_domain_catalog": candidate_domains,
            "rust_route_surfaces": route_surfaces,
            "rust_lookup_ports": lookup_ports,
            "compatibility_probe_boundary": probe_only,
            "rust_runtime_attribution": runtime_attribution,
            "repo_local_export_archive_parity": repo_local_export_archive_parity,
            "phase5_blockers": phase5,
            "backend_rust_readme": readme,
            "verification_evidence": verification,
        },
        "stop_line": stop_line,
        "non_claims": [
            "not public Rust export route ownership handoff",
            "not Python stop-writing proof",
            "not a live owner flip",
            "not full storage/artifact handoff",
            "not rollback discoverability after a real handoff",
            "not storage/artifact ownership handoff",
            "not Phase 5 decommission",
            "not Python retirement",
        ],
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether export-first Batch A work is still blocked at live-writer "
            "feasibility rather than overstated as a Rust handoff."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        backup_router=_read(BACKUP_ROUTER),
        backup_service=_read(BACKUP_SERVICE),
        backup_catalog=_read(BACKUP_CATALOG),
        rust_candidate_write=_read(RUST_CANDIDATE_WRITE),
        rust_api_candidate_write=_read(RUST_API_CANDIDATE_WRITE),
        rust_app=_read(RUST_APP),
        rust_public_api_mod=_read(RUST_PUBLIC_API_MOD),
        rust_public_api_backup=_read(RUST_PUBLIC_API_BACKUP),
        rust_export_history=_read(RUST_EXPORT_HISTORY),
        rust_export_history_lookup=_read(RUST_EXPORT_HISTORY_LOOKUP),
        rust_backup_job_status_lookup=_read(RUST_BACKUP_JOB_STATUS_LOOKUP),
        rust_storage_probe=_read(RUST_STORAGE_PROBE),
        backup_service_test=_read(BACKUP_SERVICE_TEST),
        backup_router_test=_read(BACKUP_ROUTER_TEST),
        phase5_blockers=_read(PHASE5_BLOCKERS),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[batch-a-export-first-live-writer-feasibility] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["batch_a_export_first_live_writer_feasibility_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
