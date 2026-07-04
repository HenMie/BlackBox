#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKUP_ROUTER = REPO_ROOT / "backend/app/routers/backup.py"
BACKUP_ROUTER_TESTS = REPO_ROOT / "backend/tests/api/test_backup_router.py"
BACKUP_SERVICE = REPO_ROOT / "backend/app/services/backup.py"
BACKUP_RESTORE = REPO_ROOT / "backend/app/services/backup_restore.py"
MEDIA_ROUTER = REPO_ROOT / "backend/app/routers/media.py"
MEDIA_ROUTER_TESTS = REPO_ROOT / "backend/tests/api/test_media_router.py"
MEDIA_SERVICE_TESTS = REPO_ROOT / "backend/tests/unit/services/test_media_service.py"
MEDIA_SERVICE = REPO_ROOT / "backend/app/services/media.py"
IMAGE_GEN_SERVICE = REPO_ROOT / "backend/app/services/image_gen.py"
RUST_CANDIDATE_WRITE = REPO_ROOT / "backend/app/services/rust_candidate_write.py"
RUST_API_APP = REPO_ROOT / "rust/crates/api-shell/src/app.rs"
RUST_CANDIDATE_WRITE_SERVICE = REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
RUST_PUBLIC_API_BACKUP = REPO_ROOT / "rust/crates/api-shell/src/public_api/backup.rs"
RUST_PUBLIC_API_MEDIA = REPO_ROOT / "rust/crates/api-shell/src/public_api/media.rs"
RUST_PUBLIC_API_MOD = REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs"
RUST_RESTORE_ARCHIVE = REPO_ROOT / "rust/crates/api-shell/src/restore_archive.rs"
RUST_RESTORE_CLOSEOUT_PLAN = (
    REPO_ROOT / "rust/crates/api-shell/src/restore_closeout_plan.rs"
)
RUST_MEDIA_STORAGE_PATH = REPO_ROOT / "rust/crates/api-shell/src/media_storage_path.rs"
RUST_MEDIA_ASSET = REPO_ROOT / "rust/crates/api-shell/src/media_asset.rs"
RUST_MEDIA_UPLOAD = REPO_ROOT / "rust/crates/api-shell/src/media_upload.rs"
RUST_MESSAGE_MEDIA = REPO_ROOT / "rust/crates/api-shell/src/message_media.rs"
RUNTIME_DOMAIN_OWNERSHIP = (
    REPO_ROOT / "rust/crates/api-shell/src/runtime_domain_ownership.rs"
)
PHASE_E_EXECUTION_BOARD = (
    REPO_ROOT
    / "docs/backend-rust/phase-e-storage-artifact-handoff-execution-board-20260411.md"
)
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
RESTORE_CLOSEOUT_PLAN_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/restore-closeout-plan-current/summary.json"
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


def _has_in_order(text: str, *needles: str) -> bool:
    position = 0
    for needle in needles:
        found = text.find(needle, position)
        if found == -1:
            return False
        position = found + len(needle)
    return True


def _stage_restore_upload_files_preflight_guarded(function_body: str) -> bool:
    expected_pre_inspect = "\n".join(
        [
            "pub fn stage_restore_upload_files(",
            "    archive_path: impl AsRef<Path>,",
            "    uploads_dir: impl AsRef<Path>,",
            "    stage_dir: impl AsRef<Path>,",
            "    backup_dir: impl AsRef<Path>,",
            ") -> Result<RestoreUploadStageResult, RestoreArchiveInspectionError> {",
            "    let archive_path = archive_path.as_ref();",
            "    let uploads_dir = uploads_dir.as_ref();",
            "    let stage_dir = stage_dir.as_ref();",
            "    let backup_dir = backup_dir.as_ref();",
        ]
    )
    inspect_call = "let inspection = inspect_restore_archive(archive_path)?;"
    no_upload_guard = "\n".join(
        [
            "if inspection.upload_file_entries.is_empty() {",
            "        return Ok(RestoreUploadStageResult {",
            "            staged_files: vec![],",
            "            replaced_existing_uploads: false,",
            "        });",
            "    }",
        ]
    )
    inspect_pos = function_body.find(inspect_call)
    guard_pos = function_body.find(no_upload_guard, inspect_pos + len(inspect_call))
    if inspect_pos == -1 or guard_pos == -1:
        return False

    if _normalize(function_body[:inspect_pos]) != _normalize(expected_pre_inspect):
        return False

    guard_end = guard_pos + len(no_upload_guard)
    mutating_upload_stage_ops = (
        "remove_dir_all(",
        "create_dir_all(",
        "hard_link(",
        "rename(",
        "rename_restore_path_no_replace(",
        "remove_file(",
        "copy(",
        "fs::write(",
        "File::create(",
        "restore_uploads_from_backup(backup_dir, uploads_dir)",
        ".unpack(",
    )
    before_no_upload_guard = function_body[inspect_pos + len(inspect_call) : guard_pos]
    if any(operation in before_no_upload_guard for operation in mutating_upload_stage_ops):
        return False

    ordered_stage_ops = (
        "if stage_dir.exists()",
        "fs::remove_dir_all(stage_dir)",
        "if backup_dir.exists()",
        "fs::remove_dir_all(backup_dir)",
        "fs::create_dir_all(stage_dir)",
        "entry\n                .unpack(&target)",
        "rename_restore_path_no_replace(uploads_dir, backup_dir)",
        "rename_restore_path_no_replace(stage_dir, uploads_dir)",
    )
    positions: list[int] = []
    position = guard_end
    for operation in ordered_stage_ops:
        found = function_body.find(operation, position)
        if found == -1:
            return False
        positions.append(found)
        position = found + len(operation)

    before_stage_cleanup = function_body[guard_end : positions[0]]
    return not any(operation in before_stage_cleanup for operation in mutating_upload_stage_ops)


def _between(text: str, start: str, end: str) -> str:
    start_pos = text.find(start)
    if start_pos == -1:
        return ""
    end_pos = text.find(end, start_pos + len(start))
    if end_pos == -1:
        return text[start_pos:]
    return text[start_pos:end_pos]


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
    backup_router_tests: str,
    media_router: str,
    media_router_tests: str,
    media_service_tests: str,
    media_service: str,
    image_gen_service: str,
    rust_candidate_write: str,
    rust_api_app: str,
    rust_candidate_write_service: str,
    rust_public_api_backup: str,
    rust_public_api_media: str,
    rust_public_api_mod: str,
    rust_restore_archive: str,
    rust_restore_closeout_plan: str,
    rust_media_storage_path: str,
    rust_media_asset: str,
    rust_media_upload: str,
    rust_message_media: str,
    runtime_domain_ownership: str,
) -> dict[str, bool]:
    normalized_backup_router = _normalize(backup_router)
    normalized_backup_service = _normalize(backup_service)
    normalized_backup_restore = _normalize(backup_restore)
    normalized_backup_router_tests = _normalize(backup_router_tests)
    normalized_media_router = _normalize(media_router)
    normalized_media_router_tests = _normalize(media_router_tests)
    normalized_media_service_tests = _normalize(media_service_tests)
    normalized_media_service = _normalize(media_service)
    normalized_image_gen_service = _normalize(image_gen_service)
    normalized_rust_candidate_write = _normalize(rust_candidate_write)
    normalized_rust_api_app = _normalize(rust_api_app)
    normalized_rust_restore_start_handler = _normalize(
        _between(
            rust_api_app,
            "async fn candidate_write_restore_start(",
            "#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]\nstruct RestoreArchivePreflightRequest",
        )
    )
    normalized_rust_candidate_write_service = _normalize(rust_candidate_write_service)
    normalized_rust_public_api_backup = _normalize(rust_public_api_backup)
    normalized_rust_public_api_media = _normalize(rust_public_api_media)
    normalized_rust_public_api_mod = _normalize(rust_public_api_mod)
    normalized_rust_restore_archive = _normalize(rust_restore_archive)
    normalized_restore_from_backup = _normalize(
        _between(
            backup_restore,
            "async def restore_from_backup(",
            "\n\nasync def import_user_data(",
        )
    )
    stage_restore_upload_files = _between(
        rust_restore_archive,
        "pub fn stage_restore_upload_files(",
        "#[cfg(test)]",
    )
    normalized_rust_restore_closeout_plan = _normalize(rust_restore_closeout_plan)
    normalized_rust_media_storage_path = _normalize(rust_media_storage_path)
    normalized_rust_media_asset = _normalize(rust_media_asset)
    normalized_rust_media_upload = _normalize(rust_media_upload)
    normalized_rust_media_upload_impl = _normalize(
        rust_media_upload.split("#[cfg(test)]", 1)[0]
    )
    normalized_rust_message_media = _normalize(rust_message_media)
    normalized_runtime_domain_ownership = _normalize(runtime_domain_ownership)
    restore_stack = (
        normalized_backup_router
        + " "
        + normalized_backup_service
        + " "
        + normalized_backup_restore
    )

    return {
        "restore_trigger_start_is_rust_prep_and_task_closeout_stays_python_owned": _has_all(
            normalized_backup_router,
            '@router.post("/restore", response_model=RestoreResponse)',
            "rust_payload = await create_candidate_restore_start(",
            "def _validate_candidate_restore_start_payload(",
            'expected_keys={"job_id", "status", "message"}',
            "job_id = _validate_candidate_restore_start_payload(rust_payload)",
            "await _validate_candidate_start_job_identity(",
            "if job is None:",
            "if job.user_id != user_id:",
            "expected_job_type=JobType.RESTORE",
            "if job.status != JobStatus.PENDING:",
            'expected_payload={"filename": body.filename}',
            "expected_message=\"Restore job started. Your data will be read-only during restore.\"",
            'detail="Rust restore start response validation failed"',
            "job = AsyncJob(",
            "job_type=JobType.RESTORE",
            "status=JobStatus.PENDING",
            "await restore_user_task.kiq(str(user.id), body.filename)",
        )
        and normalized_backup_router.count('expected_keys={"job_id", "status", "message"}') >= 2
        and _has_all(
            normalized_backup_router_tests,
            "test_trigger_restore_success_candidate_write_rejects_wrong_job_type",
            "test_trigger_restore_success_candidate_write_rejects_invalid_persisted_start_job_identity",
            '"missing_job"',
            '"wrong_user"',
            '"wrong_status"',
            "backup_materialize_mocks[\"restore_start\"].assert_not_awaited()",
            "materialize_mock.assert_not_awaited()",
            "mock_task.kiq.assert_not_awaited()",
        )
        and _has_all(
            normalized_rust_candidate_write,
            "async def create_candidate_restore_start(",
            '"/_internal/candidate-write/restore/start"',
        )
        and _has_all(
            normalized_rust_candidate_write_service,
            "validate_restore_archive_filename(",
            "validate_restore_archive_filename(&request.filename)?;",
            "restore archive filename must be a .tar.gz basename",
        )
        and _has_all(
            normalized_rust_api_app,
            '"/_internal/candidate-write/restore/start"',
            "post(candidate_write_restore_start)",
            "router_rejects_candidate_write_restore_start_invalid_filename_before_service_lookup",
        )
        and _has_all(
            normalized_rust_restore_start_handler,
            "async fn candidate_write_restore_start(",
            "if !is_restore_archive_filename(&request.filename)",
            "candidate write service is not configured",
        )
        and _has_all(
            normalized_rust_public_api_mod,
            '"/api/v1/data/restore"',
            "post(backup::trigger_restore)",
        )
        and _has_all(
            normalized_rust_public_api_backup,
            "pub struct RestoreStartPublicRequest",
            "pub async fn trigger_restore(",
            "RESTORE_ARCHIVE_FILENAME_BASENAME_ERROR",
            "is_restore_archive_filename",
            "if !is_restore_archive_filename(&body.filename)",
            "BackupListLookupRequest { user_id: user.id }",
            "materialize_restore_backup_not_found_detail()",
            "start_restore_runtime(&CandidateRestoreStartRequest",
            "materialize_restore_start_response(&response.job_id)",
            "public_restore_trigger_handler_rejects_invalid_filename_before_lookup_services",
        )
        and _has_all(
            normalized_backup_service,
            "async def restore_user_task(",
            'job.status = "running"',
            "result = await restore_from_backup(db, uid, filename)",
            "closeout_plan = await _candidate_restore_closeout_plan_or_none(",
            "user_id=uid",
            "job_id=job.id",
            "_apply_restore_job_closeout(job, result, closeout_plan=closeout_plan)",
            'job.status = "completed"',
            'job.status = "failed"',
        ),
        "restore_archive_preflight_adapter_is_internal_prep_only": _has_all(
            normalized_rust_candidate_write,
            "async def plan_candidate_restore_archive_preflight(",
            '"/_internal/candidate-write/restore/archive-preflight"',
            "async def plan_candidate_import_archive_preflight(",
            '"/_internal/candidate-write/restore/import-archive-preflight"',
            "async def stage_candidate_restore_upload_files(",
            '"/_internal/candidate-write/restore/upload-stage"',
            "async def stage_candidate_import_upload_files(",
            '"/_internal/candidate-write/restore/import-upload-stage"',
        )
        and _has_all(
            normalized_backup_restore,
            "plan_candidate_restore_archive_preflight",
            "plan_candidate_import_archive_preflight",
            "def _validate_restore_archive_preflight_payload(",
            "Rust restore archive preflight response validation failed",
            'if payload["user_id"] != str(user_id) or payload["filename"] != filename:',
            "def _candidate_restore_archive_preflight_matches_python_plan(",
            "async def _candidate_restore_archive_preflight_matches_python_plan_or_none(",
            "preflight = await _candidate_restore_archive_preflight_or_none(",
            "async def _candidate_import_archive_preflight_matches_python_plan_or_none(",
            "preflight = await _candidate_import_archive_preflight_or_none(",
            "async def _candidate_restore_archive_preflight_or_none(",
            "async def _candidate_import_archive_preflight_or_none(",
            "if not rust_candidate_write_enabled():",
            "preflight = await plan_candidate_restore_archive_preflight(",
            "preflight = await plan_candidate_import_archive_preflight(",
            "Rust restore archive preflight drifted from Python restore import plan",
            "falling back to Python restore archive handling",
            "falling back to Python import archive handling",
            "async def _candidate_restore_upload_stage_or_false(",
            "async def _candidate_import_upload_stage_or_false(",
            "payload = await stage_candidate_restore_upload_files(",
            "payload = await stage_candidate_import_upload_files(",
            "Rust restore upload-stage response validation failed",
            'if payload["user_id"] != str(user_id) or payload["filename"] != filename:',
            "Rust restore upload-stage failed; falling back to Python upload extraction",
            "Rust import upload-stage failed; falling back to Python upload extraction",
            "def _candidate_upload_stage_files_are_visible(",
            "candidate_path.is_relative_to(uploads_root)",
            "candidate_path.is_file()",
            "Rust restore upload-stage response matched Python restore upload plan but staged files were not visible under the Python uploads directory",
            "Rust import upload-stage response matched Python import upload plan but staged files were not visible under the Python uploads directory",
            "def _request_scoped_import_candidate_filename(",
            "filename.startswith(f\"import-{user_id}-\")",
        )
        and _has_all(
            normalized_restore_from_backup,
            "upload_file_entries = _archive_upload_file_entries(tar)",
            "await _candidate_restore_archive_preflight_matches_python_plan_or_none(",
            "uploads_dir_exists=_uploads_dir(user_id).exists()",
            "candidate_restore_filename=filename",
            "candidate_restore_upload_file_entries=upload_file_entries",
            'user.status = "restoring"',
        )
        and _has_all(
            normalized_rust_api_app,
            '.route( "/_internal/candidate-write/restore/archive-preflight", post(candidate_write_restore_archive_preflight), )',
            '.route( "/_internal/candidate-write/restore/import-archive-preflight", post(candidate_write_import_archive_preflight), )',
            '.route( "/_internal/candidate-write/restore/upload-stage", post(candidate_write_restore_upload_stage), )',
            '.route( "/_internal/candidate-write/restore/import-upload-stage", post(candidate_write_import_upload_stage), )',
            "post(candidate_write_restore_archive_preflight)",
            "post(candidate_write_import_archive_preflight)",
            "async fn candidate_write_restore_archive_preflight(",
            "async fn candidate_write_import_archive_preflight(",
            "struct RestoreArchivePreflightResponse",
            "fn restore_archive_preflight_response(",
            "async fn candidate_write_restore_upload_stage(",
            "async fn candidate_write_import_upload_stage(",
            "struct RestoreUploadStageResponse",
            "fn restore_upload_stage_response(",
            "user_id: request.user_id",
            "filename: request.filename.clone()",
            "is_restore_archive_filename(&request.filename)",
            "is_import_archive_filename(request.user_id, &request.filename)",
            "RESTORE_ARCHIVE_FILENAME_BASENAME_ERROR",
            "RESTORE_IMPORT_ARCHIVE_FILENAME_BASENAME_ERROR",
            "router_preflights_restore_archive_without_running_restore",
            "router_preflights_import_archive_through_scoped_tmp_endpoint",
            "router_stages_restore_uploads_through_internal_candidate_endpoint",
            "router_stages_import_uploads_through_scoped_tmp_endpoint",
            "router_rejects_restore_archive_preflight_unsafe_upload_path",
            "router_rejects_restore_archive_preflight_invalid_filenames",
        ),
        "restore_archive_readability_import_profile_normalization_preflight_stage_prep_is_rust_only_and_safe": _has_all(
            normalized_rust_restore_archive,
            "pub struct RestoreArchiveInspection",
            "pub struct RestoreImportTableRows",
            "pub struct RestoreStickerTagMigrationPlan",
            "pub struct RestoreImportNormalizationPlan",
            "pub struct RestoreImportPlan",
            "pub struct RestoreArchivePreflight",
            "pub struct RestoreUploadStageResult",
            "pub enum RestoreArchiveInspectionError",
            "const RESTORABLE_USER_FIELDS",
            "pub fn inspect_restore_archive(",
            "pub fn plan_restore_import_from_archive(",
            "pub fn plan_restore_archive_preflight(",
            "pub fn stage_restore_upload_files(",
            "const RESTORE_IMPORT_TABLES",
            "normalized_path == \"data.json\"",
            "RestoreArchiveInspectionError::MissingDataJson",
            "RestoreArchiveInspectionError::DataJsonNotObject",
            "RestoreArchiveInspectionError::InvalidDataTableRows",
            "rebuild_character_ids",
            "Uuid::parse_str(raw_id)",
            "keep_existing_user_profiles: !has_user_profiles",
            "restorable_user_metadata_fields",
            "sticker_legacy_field_cleanup_rows",
            "sticker_tag_migrations",
            "ai_character_profile_fields_to_clear",
            "conversation_rows_needing_default_profile",
            "upload_stage_would_replace_existing",
            "plan_restore_import_from_archive_previews_python_row_normalization",
            "plan_restore_import_from_archive_preserves_existing_profiles_when_missing",
            "validate_upload_archive_path(&normalized_path)",
            "segment.is_empty() || segment == \".\" || segment == \"..\"",
            "restore_uploads_from_backup(",
            "rename_restore_path_no_replace(uploads_dir, backup_dir)",
            "rename_restore_path_no_replace(stage_dir, uploads_dir)",
            "inspect_restore_archive_lists_data_tables_and_upload_files",
            "inspect_restore_archive_rejects_missing_data_json",
            "inspect_restore_archive_rejects_unsafe_upload_paths",
            "plan_restore_import_from_archive_counts_tables_and_rebuild_ids",
            "plan_restore_import_from_archive_rejects_non_array_import_table",
            "plan_restore_archive_preflight_reports_upload_replace_without_mutating_uploads",
            "plan_restore_archive_preflight_reports_no_upload_replace_when_archive_has_no_uploads",
            "plan_restore_archive_preflight_rejects_unsafe_upload_without_mutating_uploads",
            "stage_restore_upload_files_replaces_existing_uploads_via_stage_dir",
            "stage_restore_upload_files_removes_empty_stage_when_no_uploads_exist",
            "stage_restore_upload_files_rejects_missing_data_before_touching_stage_dirs",
            "stage_restore_upload_files_rejects_unsafe_upload_before_swap",
        )
        and _stage_restore_upload_files_preflight_guarded(stage_restore_upload_files)
        and _has_all(
            normalized_backup_restore,
            "def _migrate_old_sticker_rows(",
            "for field_name in RESTORABLE_USER_FIELDS",
            "def _normalize_import_rows(",
            "if model is Sticker:",
            "row.pop(\"user_profile_id\", None)",
            "row.pop(\"diary_profile_id\", None)",
            "row[\"user_profile_id\"] = row.get(\"user_profile_id\") or str(default_profile_id)",
        ),
        "restore_closeout_plan_is_rust_prep_only_below_python_task_closeout": _has_all(
            normalized_rust_restore_closeout_plan,
            "pub struct RestoreJobCloseoutPlan",
            "pub struct RestoreRuntimeCloseoutPlan",
            "pub fn plan_restore_job_closeout(",
            "pub fn plan_restore_runtime_closeout(",
            "pub fn plan_restore_runtime_closeout_for_task(",
            "user_id: Some(user_id.into())",
            "job_id: Some(job_id.into())",
            'job_status: "completed".to_string()',
            "job_result: Some(result)",
            "error_message: None",
            'job_status: "failed".to_string()',
            ".chars()",
            ".take(500)",
            "error_message: Some(error_message)",
            'user_status_during_execution: "restoring".to_string()',
            'user_status_after_closeout: "active".to_string()',
            "plan_restore_job_closeout_preserves_success_result",
            "plan_restore_job_closeout_truncates_failed_error_message",
            "plan_restore_job_closeout_uses_empty_failed_error_when_missing",
            "plan_restore_runtime_closeout_previews_success_user_status_reset",
            "plan_restore_runtime_closeout_previews_failed_user_status_reset",
            "plan_restore_runtime_closeout_for_task_echoes_restore_task_identity",
        )
        and _has_all(
            normalized_rust_candidate_write,
            "async def plan_candidate_restore_closeout(",
            "user_id: uuid.UUID",
            "job_id: uuid.UUID",
            '"/_internal/candidate-write/restore/closeout-plan"',
        )
        and _has_all(
            normalized_backup_service,
            "from app.services.rust_candidate_write import (",
            "plan_candidate_restore_closeout",
            "def _validate_candidate_restore_closeout_plan(",
            "user_id",
            "job_id",
            "user_status_during_execution",
            "user_status_after_closeout",
            "job_closeout",
            "Rust restore closeout plan response validation failed",
            'if payload["user_id"] != str(user_id) or payload["job_id"] != str(job_id):',
            "async def _candidate_restore_closeout_plan_or_none(",
            "if not rust_candidate_write_enabled():",
            "plan = await plan_candidate_restore_closeout(",
            "job_id=job.id",
            "falling back to Python restore closeout",
            "def _apply_restore_job_closeout(",
            "closeout_plan: dict[str, object] | None = None",
            "job.result = job_result if isinstance(job_result, dict) else None",
        )
        and _has_all(
            normalized_rust_api_app,
            '"/_internal/candidate-write/restore/closeout-plan"',
            '.route( "/_internal/candidate-write/restore/closeout-plan", post(candidate_write_restore_closeout_plan), )',
            "post(candidate_write_restore_closeout_plan)",
            "struct RestoreCloseoutPlanRequest",
            "user_id: uuid::Uuid",
            "job_id: uuid::Uuid",
            "async fn candidate_write_restore_closeout_plan(",
            "plan_restore_runtime_closeout_for_task(",
            "request.user_id.to_string()",
            "request.job_id.to_string()",
            "router_preflights_restore_closeout_plan_without_mutating_rows",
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
            "upload_file_entries = _archive_upload_file_entries(tar)",
            'if mode != "replace":',
            "import_filename = _request_scoped_import_candidate_filename(",
            "await _candidate_import_archive_preflight_matches_python_plan_or_none(",
            "candidate_import_filename=import_filename",
            "candidate_import_upload_file_entries=upload_file_entries",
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
            "async def build_storage_path_for_runtime(",
            "payload = await materialize_candidate_media_storage_path(",
            "detected_mime_type=detected_mime_type",
            "allowed_mime_prefixes=list(settings.ALLOWED_MIME_PREFIXES)",
            "return _validate_candidate_storage_path(",
            "expected_user_id=user_id",
            "expected_filename=filename",
            "len(parts) != 5",
            're.fullmatch(r"\\d{4}", year)',
            're.fullmatch(r"\\d{2}", month)',
            "not 1 <= int(month) <= 12",
            "expected_safe_name = _sanitize_filename(expected_filename)",
            'expected_filename_pattern = rf"[0-9a-f]{{8}}_{re.escape(expected_safe_name)}"',
            "re.fullmatch(expected_filename_pattern, filename)",
            "def _validate_candidate_media_file_write(",
            "expected_storage_path: str",
            'payload["storage_path"] != expected_storage_path',
            "def _candidate_media_asset_matches_expected(",
            "expected_user_id: uuid.UUID",
            "async def save_file(",
            "async def delete_file(",
            "async def write_file_for_candidate_runtime(",
            "payload = await write_candidate_media_file(",
            "expected_storage_path=relative_path",
            "expected_bytes_written=len(data)",
            "bytes_written != expected_bytes_written",
            "async def delete_file_for_candidate_runtime(",
            "payload = await delete_candidate_media_file(",
            "async def probe_file_visibility_for_candidate_runtime(",
            "payload = await probe_candidate_media_file_visibility(",
            "async def create_media_asset_for_candidate_runtime(",
            "payload = await create_candidate_media_asset(",
            "expected_filename=filename",
            "expected_checksum=checksum",
            "async def delete_media_asset_for_candidate_runtime(",
            "payload = await delete_candidate_media_asset(",
            "expected_asset_id=asset_id",
            "async def list_media_assets_for_candidate_runtime(",
            "payload = await list_candidate_media_assets(",
            "async def lookup_media_asset_for_candidate_runtime(",
            "payload = await lookup_candidate_media_asset(",
            "async def validate_media_upload_public_route_candidate_for_candidate_runtime(",
            "payload = await validate_candidate_media_upload_public_route_candidate(",
            "expected_mime_type=mime_type",
            'if not isinstance(payload["public_route_candidate_valid"], bool):',
            'return payload["public_route_candidate_valid"]',
            "async def validate_message_media_owner_gate_for_candidate_runtime(",
            "payload = await validate_candidate_message_media_owner_gate(",
            "expected_message_id=message_id",
            "async def link_message_media_for_candidate_runtime(",
            "user_id: uuid.UUID",
            "payload = await link_candidate_message_media(",
            "user_id=user_id",
            "expected_display_order=display_order",
            "not _is_non_nil_uuid(expected_message_id)",
            "not _is_non_nil_uuid(expected_media_asset_id)",
            "async def create_media_upload_for_candidate_runtime(",
            "payload = await create_candidate_media_upload(",
            "def _is_non_nil_uuid(",
            "not _is_non_nil_uuid(asset_id)",
            "not _is_non_nil_uuid(user_id)",
            "not _is_non_nil_uuid(expected_asset_id)",
            "bytes_written != expected_file_size",
            "allowed_mime_prefixes=list(settings.ALLOWED_MIME_PREFIXES)",
            "async def delete_media_upload_for_candidate_runtime(",
            "payload = await delete_candidate_media_upload(",
            "return asset_deleted and file_deleted",
        )
        and _has_all(
            normalized_media_service_tests,
            "test_validate_media_upload_public_route_candidate_for_candidate_runtime_returns_false_when_rust_rejects_public_route_candidate",
            "test_validate_media_upload_public_route_candidate_rejects_bool_mismatch",
            "test_delete_file_for_candidate_runtime_rejects_bool_mismatch",
            "test_probe_file_visibility_for_candidate_runtime_rejects_bool_mismatch",
            "test_delete_media_asset_for_candidate_runtime_rejects_bool_mismatch",
            "test_create_media_upload_for_candidate_runtime_rejects_bool_rollback",
            "test_delete_media_upload_for_candidate_runtime_rejects_bool_mismatch",
            "test_delete_media_upload_for_candidate_runtime_returns_false_when_file_delete_misses",
            "test_delete_media_upload_for_candidate_runtime_returns_false_when_asset_delete_misses",
            "test_validate_message_media_owner_gate_for_candidate_runtime_rejects_bool_mismatch",
            "test_link_message_media_for_candidate_runtime_rejects_invalid_created_at",
        )
        and _has_all(
            normalized_media_router,
            "if rust_candidate_write_enabled():",
            "asset = await create_media_upload_for_candidate_runtime(",
            "asset.user_id != user.id",
            "Rust media upload created asset owner mismatch",
            "not _is_non_nil_uuid(asset.id)",
            "Rust media upload created nil asset id",
            "asset.filename != file.filename",
            "asset.storage_path != relative_path",
            "asset.file_size != len(data)",
            "Rust media upload created asset metadata mismatch",
            "assets = await list_media_assets_for_candidate_runtime(user_id=user.id)",
            "Rust media list returned asset owner mismatch",
            "asset = await lookup_media_asset_for_candidate_runtime(asset_id=media_id)",
            'storage_path = str(asset["storage_path"])',
            'mime_type = str(asset["mime_type"])',
            'filename = str(asset["filename"])',
            "visibility = await probe_file_visibility_for_candidate_runtime(storage_path)",
            "err.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY",
            'visibility["storage_path"] != storage_path',
            "Rust media visibility returned storage path mismatch",
            'not visibility["exists"] or not visibility["is_file"]',
            'visible_byte_size = visibility["byte_size"]',
            "file_path.stat().st_size != visible_byte_size",
            "Rust media visibility returned byte size mismatch",
            'uuid.UUID(str(asset["user_id"])) != user.id',
            'storage_path=str(asset["storage_path"])',
            "return assets",
            "return FileResponse(",
            "await save_file(relative_path, data)",
            "db.add(asset)",
            "await delete_file(asset.storage_path)",
            "asset_deleted = await delete_media_upload_for_candidate_runtime(",
            "Rust media upload delete did not delete visible asset",
        )
        and _has_all(
            normalized_media_router_tests,
            "test_serve_media_candidate_write_uses_rust_lookup_metadata_without_python_db_read",
            "Candidate write serves from Rust MediaAsset lookup metadata before route-family cutover.",
            "mock_resolve.assert_called_once_with(\"uploads/rust-truth/test.png\")",
            "test_upload_file_candidate_write_upload_composite_storage_path_mismatch_returns_502",
            "test_upload_file_candidate_write_upload_composite_nil_asset_id_returns_502",
            "test_serve_media_candidate_write_visibility_byte_size_mismatch_returns_502",
            "Rust media visibility returned byte size mismatch",
            "test_delete_media_candidate_write_missing_rust_lookup_stops_before_rust_delete",
            "Candidate write delete uses Rust lookup as the ownership gate.",
            "test_delete_media_candidate_write_user_mismatch_stops_before_rust_delete",
            "test_list_media_candidate_write_returns_rust_truth_without_python_db_read",
            "test_list_media_candidate_write_owner_mismatch_returns_502_without_python_db_read",
            "mock_rust_delete.assert_not_awaited()",
            "mock_db.execute.assert_not_awaited()",
        )
        and _has_all(
            normalized_rust_public_api_media,
            "let (filename, declared_mime_type, content_bytes) =",
            "resolve_media_upload_public_route_mime_type(&declared_mime_type, &content_bytes)",
            "materialize_media_upload_public_route_prepare",
            "upload_file_resolves_detected_mime_before_db_pool",
            "upload_file_rejects_multipart_mime_signature_drift_before_db_pool",
        )
        and _has_all(
            normalized_image_gen_service,
            "async def create_detached_image_job(",
            "async def execute_image_job(",
            "Store the generated image as a MediaAsset",
            "Link to message via MessageMedia",
            "storage_path = await build_storage_path_for_runtime(user_id, filename, content_type)",
            "if rust_candidate_write_enabled():",
            "asset = await create_media_upload_for_candidate_runtime(",
            "Rust generated image upload created asset owner mismatch",
            "asset.filename != filename",
            "asset.storage_path != storage_path",
            "asset.mime_type != content_type",
            "asset.file_size != len(image_data)",
            "asset.checksum != checksum",
            "asset.width != width",
            "asset.height != height",
            "Rust generated image upload created asset metadata mismatch",
            "not _is_non_nil_uuid(asset.id)",
            "await link_message_media_for_candidate_runtime(",
            "user_id=job.user_id",
            "await save_file(storage_path, image_data)",
            "asset = MediaAsset(",
            "db.add(MessageMedia(",
        )
        and "create_media_asset_for_candidate_runtime" not in normalized_image_gen_service
        and "link_message_media_for_candidate_runtime" not in normalized_media_router
        and _has_all(
            normalized_rust_candidate_write,
            "async def materialize_candidate_media_storage_path(",
            '"/_internal/media/storage-path/materialize"',
            "async def write_candidate_media_file(",
            '"/_internal/media/file/write"',
            "async def delete_candidate_media_file(",
            '"/_internal/media/file/delete"',
            "async def probe_candidate_media_file_visibility(",
            '"/_internal/media/file/visibility"',
            "async def create_candidate_media_asset(",
            '"/_internal/media/asset/create"',
            "async def delete_candidate_media_asset(",
            '"/_internal/media/asset/delete"',
            "async def list_candidate_media_assets(",
            '"/_internal/media/asset/list"',
            "async def lookup_candidate_media_asset(",
            '"/_internal/media/asset/lookup"',
            "async def validate_candidate_media_upload_public_route_candidate(",
            '"/_internal/media/upload/public-route-candidate/validate"',
            "async def validate_candidate_message_media_owner_gate(",
            '"/_internal/message-media/owner-gate"',
            "async def link_candidate_message_media(",
            "user_id: uuid.UUID",
            '"/_internal/message-media/link"',
            '"user_id": str(user_id)',
            "async def create_candidate_media_upload(",
            "allowed_mime_prefixes: list[str] | None = None",
            '"allowed_mime_prefixes": allowed_mime_prefixes or []',
            '"/_internal/media/upload/create"',
            "async def delete_candidate_media_upload(",
            '"/_internal/media/upload/delete"',
        )
        and _has_all(
            normalized_rust_api_app,
            '"/_internal/media/storage-path/materialize"',
            '.route( "/_internal/media/storage-path/materialize", post(media_storage_path_materialize), )',
            '"/_internal/media/file/write"',
            '"/_internal/media/file/delete"',
            '"/_internal/media/file/visibility"',
            '"/_internal/media/asset/create"',
            '"/_internal/media/asset/delete"',
            '"/_internal/media/asset/list"',
            '"/_internal/media/asset/lookup"',
            '"/_internal/message-media/link"',
            '"/_internal/media/upload/public-route-candidate/validate"',
            '.route( "/_internal/media/upload/public-route-candidate/validate", post(media_upload_public_route_candidate_validate), )',
            '"/_internal/media/upload/create"',
            '"/_internal/media/upload/delete"',
            '"/_internal/message-media/owner-gate"',
            '.route( "/_internal/message-media/owner-gate", post(message_media_owner_gate), )',
            "async fn media_storage_path_materialize(",
            "async fn media_file_write(",
            "async fn media_file_delete(",
            "async fn media_file_visibility(",
            "router_probes_internal_media_file_visibility_without_db_pool",
            "router_rejects_internal_media_file_visibility_path_escape",
            "async fn media_asset_create(",
            "validate_media_asset_create_request(&request).map_err(map_media_asset_error)?",
            "router_rejects_internal_media_asset_create_invalid_payload_before_db_pool",
            "async fn media_asset_delete(",
            "validate_media_asset_delete_request(&request).map_err(map_media_asset_error)?",
            "router_rejects_internal_media_asset_delete_invalid_payload_before_db_pool",
            "async fn media_asset_list(",
            "async fn media_asset_lookup(",
            "async fn message_media_owner_gate(",
            "router_rejects_internal_message_media_owner_gate_without_db_pool",
            "async fn message_media_link(",
            "validate_message_media_link_request(&request).map_err(map_message_media_error)?",
            "router_rejects_internal_message_media_link_invalid_display_order_before_db_pool",
            "async fn media_upload_public_route_candidate_validate(",
            "router_validates_internal_media_upload_public_route_candidate_without_db_pool",
            "async fn media_upload_create(",
            "validate_media_upload_create_request(&request).map_err(map_media_upload_error)?",
            "router_rejects_internal_media_upload_create_invalid_payload_before_db_pool",
            "async fn media_upload_delete(",
            "validate_media_upload_delete_request(&request).map_err(map_media_upload_error)?",
            "router_rejects_internal_media_upload_delete_invalid_payload_before_db_pool",
            '"/_internal/media/generated-image/rollback-visibility/prepare"',
            "async fn generated_image_rollback_visibility_prepare(",
            "router_prepares_internal_generated_image_rollback_visibility_without_db_pool",
            "router_rejects_internal_generated_image_rollback_visibility_nil_asset_id",
        )
        and _has_all(
            normalized_rust_media_storage_path,
            "pub fn materialize_media_storage_path(",
            "pub fn validate_media_storage_metadata(",
            "DANGEROUS_EXTENSIONS",
            "allowed_mime_prefixes",
            'storage_path: format!("uploads/{user_id}/{year}/{month:02}/{uuid_prefix}_{safe_name}"',
            "pub struct MediaFileWriteRequest",
            "pub struct MediaFileDeleteRequest",
            "pub struct MediaFileVisibilityRequest",
            "pub struct MediaFileVisibilityResponseContract",
            "pub fn resolve_media_storage_path_for_write(",
            "pub fn resolve_new_media_storage_path_for_write(",
            "RefusingToOverwriteExistingFile",
            "pub fn write_media_file(",
            "pub fn delete_media_file(",
            "pub fn probe_media_file_visibility(",
            "probe_media_file_visibility_reports_existing_file_size_without_writing",
            "probe_media_file_visibility_rejects_path_traversal",
            "write_media_file_refuses_to_overwrite_existing_regular_file",
        )
        and _has_all(
            normalized_rust_media_asset,
            "pub struct MediaAssetCreateRequest",
            "pub struct MediaAssetCreateResponseContract",
            "pub fn validate_media_asset_create_request(",
            "pub async fn create_media_asset(",
            "INSERT INTO media_assets",
            "pub struct MediaAssetDeleteRequest",
            "pub struct MediaAssetDeleteResponseContract",
            "pub fn validate_media_asset_delete_request(",
            "pub async fn delete_media_asset(",
            "DELETE FROM media_assets",
            "pub struct MediaAssetListRequest",
            "pub struct MediaAssetLookupRequest",
            "pub async fn list_media_assets(",
            "pub async fn lookup_media_asset(",
        )
        and _has_all(
            normalized_rust_media_upload,
            "pub struct MediaUploadCreateRequest",
            "pub struct MediaUploadCreateResponseContract",
            "pub struct GeneratedImageRollbackVisibilityPrepareRequest",
            "pub struct GeneratedImageRollbackVisibilityPrepareResponseContract",
            "GENERATED_IMAGE_ROLLBACK_VISIBILITY_PREPARE_STOP_LINE",
            "pub fn materialize_generated_image_rollback_visibility_prepare(",
            "materializes_generated_image_rollback_visibility_prepare_delete_shape",
            "rejects_generated_image_rollback_visibility_prepare_nil_asset_id",
            "fn detect_media_mime_type_from_bytes(",
            "fn is_png_image_header(",
            "content_bytes.len() < 33",
            "let ihdr_chunk_size = u32::from_be_bytes",
            "ihdr_chunk_size == 13",
            "fn is_jpeg_image_header(",
            "fn is_gif_image_header(",
            "content_bytes.len() >= 13",
            "fn is_pdf_file_header(",
            "content_bytes.len() >= 9",
            "matches!(content_bytes[8], b'\\r' | b'\\n')",
            "fn detect_mp4_family_mime_type(",
            "fn is_mp4_video_brand(",
            "fn is_webm_container_header(",
            "fn read_ebml_vint_size(",
            "let Some((size_len, ebml_payload_size))",
            "let Some(ebml_payload_end) = ebml_payload_start.checked_add(ebml_payload_size)",
            "fn is_webp_container_header(",
            "let riff_size = u32::from_le_bytes",
            "let chunk_size = u32::from_le_bytes",
            "fn is_adts_aac_header(",
            "fn is_ogg_page_header(",
            "let page_segments = usize::from(content_bytes[26])",
            "let payload_len: usize",
            "fn is_flac_stream_marker(",
            "flac_metadata_block_type == 0",
            "flac_metadata_block_len == 34",
            "fn is_id3v2_header(",
            "tag_size > 0",
            "fn is_mpeg_audio_frame_header(",
            "fn mpeg_audio_bitrate_kbps(",
            "fn mpeg_audio_sample_rate_hz(",
            "fn is_wav_fmt_chunk_header(",
            "let Some(riff_declared_end) = 8_usize.checked_add(riff_size)",
            "riff_size >= fmt_chunk_end",
            "image/avif",
            "video/mp4",
            "video/webm",
            "audio/mpeg",
            "audio/aac",
            "audio/mp4",
            "audio/x-m4a",
            "audio/wav",
            "audio/x-wav",
            "audio/flac",
            "audio/x-flac",
            "audio/ogg",
            "video/ogg",
            "application/ogg",
            "fn declared_mime_type_matches_detected(",
            "fn declared_mime_type_requires_known_signature(",
            "pub fn resolve_media_upload_public_route_mime_type(",
            "fn preserve_declared_ogg_alias(",
            "content_bytes do not match mime_type",
            "content_bytes do not match mime_type: unknown signature",
            "media_filename_dangerous_extension(&request.filename)",
            "media_mime_type_allowed(&request.mime_type, &effective_allowed_mime_prefixes)",
            "File type not allowed: {}",
            "rejects_dangerous_filename_extension_before_composite_write",
            "rejects_disallowed_mime_prefix_before_composite_write",
            "rejects_png_signature_without_ihdr_when_claimed_as_png",
            "rejects_png_ihdr_with_wrong_chunk_size_when_claimed_as_png",
            "rejects_png_ihdr_without_data_tail_and_crc_when_claimed_as_png",
            "rejects_jpeg_soi_without_sof_when_claimed_as_jpeg",
            "rejects_gif_signature_without_logical_screen_descriptor_when_claimed_as_gif",
            "rejects_gif_logical_screen_without_descriptor_tail_when_claimed_as_gif",
            "rejects_pdf_signature_without_version_header_when_claimed_as_pdf",
            "rejects_pdf_version_header_without_line_boundary_when_claimed_as_pdf",
            "accepts_matching_webp_container_chunk_signatures",
            "rejects_unknown_webp_chunk_when_claimed_as_webp",
            "rejects_webp_primary_chunk_without_declared_payload_when_claimed_as_webp",
            "rejects_short_webp_primary_chunk_payload_when_claimed_as_webp",
            "accepts_matching_common_video_and_audio_signatures",
            "accepts_audio_wav_alias_for_wav_signature",
            "accepts_audio_flac_alias_for_flac_signature",
            "accepts_audio_m4a_alias_for_mp4_audio_container_signature",
            "rejects_aac_adts_signature_when_claimed_as_mpeg",
            "rejects_aac_syncword_without_adts_frame_length_when_claimed_as_aac",
            "rejects_m4a_container_signature_when_claimed_as_video_mp4",
            "accepts_common_mp4_video_container_brands",
            "rejects_unknown_ftyp_brand_when_claimed_as_video_mp4",
            "rejects_ftyp_box_size_drift_when_claimed_as_video_mp4",
            "accepts_matching_webm_container_doctype_signature",
            "rejects_ebml_header_without_webm_doctype_when_claimed_as_webm",
            "rejects_webm_doctype_outside_declared_ebml_size_when_claimed_as_webm",
            "rejects_matroska_ebml_header_when_claimed_as_webm",
            "accepts_matching_avif_container_signature",
            "rejects_avif_container_signature_when_claimed_as_video_mp4",
            "rejects_declared_avif_mime_type_with_unknown_signature",
            "accepts_ogg_container_signature_for_audio_and_video_claims",
            "rejects_ogg_capture_pattern_without_page_header_when_claimed_as_ogg",
            "rejects_ogg_page_with_missing_laced_payload_when_claimed_as_ogg",
            "rejects_flac_marker_without_metadata_block_header_when_claimed_as_flac",
            "rejects_flac_streaminfo_header_without_payload_when_claimed_as_flac",
            "rejects_id3_capture_pattern_without_v2_header_when_claimed_as_mpeg",
            "rejects_id3v2_header_without_declared_payload_when_claimed_as_mpeg",
            "rejects_mpeg_frame_header_without_complete_frame_when_claimed_as_mpeg",
            "rejects_wav_riff_wave_header_without_fmt_chunk_when_claimed_as_wav",
            "rejects_wav_fmt_chunk_outside_declared_riff_size_when_claimed_as_wav",
            "public_route_mime_resolution_uses_detected_common_signature",
            "public_route_mime_resolution_preserves_declared_ogg_alias",
            "public_route_mime_resolution_rejects_known_declared_type_with_unknown_signature",
            "rejects_declared_common_video_audio_mime_types_with_unknown_signatures",
            "pub struct MediaUploadPublicRouteCandidateValidationContract",
            "pub fn materialize_media_upload_public_route_candidate_validation(",
            "materializes_public_route_candidate_validation_without_asset_request",
            "materialize_public_route_candidate_validation_rejects_wrong_owner_path",
            "pub fn validate_media_upload_create_request(",
            "pub fn validate_media_upload_public_route_candidate(",
            "fn validate_media_upload_same_user_storage_path(",
            "media_relative_storage_path_is_safe(storage_path)",
            "let parts: Vec<&str> = storage_path.split('/').collect();",
            "parts.len() == 5",
            "parts[0] == \"uploads\"",
            "parts[1] == expected_user_id.as_str()",
            "validates_public_route_candidate_upload_gate",
            "public_route_candidate_rejects_cross_user_storage_path",
            "pub async fn create_media_upload(",
            "rollback_on_db_failure",
            "pub struct MediaUploadDeleteRequest",
            "validate_media_upload_same_user_storage_path(request.user_id, &request.storage_path)",
            "validates_public_route_candidate_delete_gate",
            "public_route_candidate_delete_rejects_cross_user_storage_path",
            "pub async fn delete_media_upload(",
            "let asset_response = delete_media_asset(pool, &asset_request).await?;",
            "materialize_media_upload_delete_after_asset_response(storage_root, request, asset_response)",
            "fn materialize_media_upload_delete_after_asset_response(",
            "let file_deleted = delete_media_upload_file_with_absence_check(",
            "async fn delete_media_upload_preserves_file_when_asset_delete_errors()",
        )
        and _has_in_order(
            normalized_rust_media_upload_impl,
            "pub async fn delete_media_upload(",
            "let asset_response = delete_media_asset(pool, &asset_request).await?;",
            "materialize_media_upload_delete_after_asset_response(storage_root, request, asset_response)",
            "fn materialize_media_upload_delete_after_asset_response(",
            "let file_deleted = delete_media_upload_file_with_absence_check(",
        )
        and _has_all(
            normalized_rust_message_media,
            "pub struct MessageMediaLinkRequest",
            "pub user_id: Uuid",
            "pub struct MessageMediaLinkResponseContract",
            "pub fn validate_message_media_link_request(",
            "rejects_negative_display_order",
            "pub async fn link_message_media(",
            "validate_message_media_link_owner_gate(",
            "INSERT INTO message_media",
        ),
        "landed_rust_slice_stays_internal_followup_only": _has_all(
            normalized_backup_restore,
            'if settings.RUST_RUNTIME_MODE == "candidate_write":',
            "payload = await enqueue_candidate_backup_restore_vector_rebuilds(",
            "expected_character_id_sequence = expected_character_ids or []",
            "if character_uuid.int == 0 or job_uuid.int == 0:",
            "character_id for character_id in dict.fromkeys(character_ids) if character_id.int != 0",
            "if queued_positions != sorted(queued_positions):",
            "if len(warnings) != len(missing_character_ids):",
            "for warning, character_id in zip(warnings, missing_character_ids, strict=True):",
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
            "Python still owns restore/import worker closeout, import traffic, archive read/write, uploads extraction, import/restore status closeout, and storage/artifact rollback",
            "exact POST /api/v1/data/restore trigger ingress can land on Rust only for restore-start job emission",
            "candidate_write disabled; Python keeps restore/import post-processing and vectors-mode rebuild follow-up local after archive/import execution",
        ),
    }


def audit_phase_e_execution_board(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_restore_stop_lines_explicit": _has_all(
            normalized,
            "#### E3: Restore readability + stage-and-swap parity",
            "gateway exact-match `location = /api/v1/data/restore` 现在可把生产 ingress 送到 Rust",
            "Rust public restore trigger 会在 backup 存在性校验通过后调用 candidate_write `/_internal/candidate-write/restore/start` 创建 `AsyncJob(job_type=restore)` 并把 `app.services.backup:restore_user_task` 投递回 Python TaskIQ 队列",
            "candidate_write 关闭或网关回滚时仍保留原 Python 本地 job 创建 + `restore_user_task.kiq(...)` fallback",
            "Python `restore_user_task` 仍负责 AsyncJob `running/completed/failed` closeout",
            "Rust `restore_closeout_plan::plan_restore_job_closeout(...)` 现在只预演 completed/failed result/error_message closeout 形状，`plan_restore_runtime_closeout(...)` 只预演 `restoring -> active` user-status reset plus job closeout 形状，并通过 internal `/_internal/candidate-write/restore/closeout-plan` adapter 暴露 non-mutating closeout plan；保持在 prep-only 层，未接管 `restore_user_task`",
            "import 仍是 request-scoped `import_user_data(...)` closeout，不是单独 Rust/TaskIQ restore runtime",
            "当前 landed Rust slice 已扩展为 internal `backup_restore_vector_rebuild_followup` helper + candidate_write restore-start job-emitter prep helper（会在 service lookup / ownership gate / enqueue 前拒绝非 basename `.tar.gz` archive filename） + internal `/_internal/candidate-write/restore/archive-preflight` adapter with `user_id`/`filename` identity echo validation + internal `/_internal/candidate-write/restore/closeout-plan` adapter + Rust public restore trigger exact-match ingress/job-emitter helper（会在 backup-list lookup / restore-start service lookup 前拒绝非 basename `.tar.gz` archive filename） + restore_archive readability/import/profile/normalization/preflight/stage prep + restore_closeout_plan completed/failed closeout shape plus user-status reset prep with `user_id`/`job_id` identity echo validation；仍低于 restore execution/runtime handoff",
            "Rust public `/api/v1/data/restore` handler 现在是 exact-match ingress/job-emitter helper",
            "会先拒绝非 basename `.tar.gz` archive filename，再用 Rust backup-list truth 验证存在性，然后调用 candidate_write restore-start",
            "internal `/_internal/candidate-write/restore/archive-preflight` 现在会把 user backup root 下的 `.tar.gz` basename 映射到 Rust `plan_restore_archive_preflight(...)`，返回非破坏性的 archive/import/normalization/upload replacement-risk summary，但不执行 restore；Python `restore_from_backup(...)` 现在会把该 Rust preflight 与 Python 实际解析出的 archive/import/upload plan 做非破坏性 parity guard，并要求 preflight 回显的 `user_id`/`filename` 匹配请求，identity mismatch/drift 只记录 warning 并继续 Python restore runtime；internal `/_internal/candidate-write/restore/upload-stage` 可在 matched preflight 之后调用 Rust stage/backup upload swap helper，response drift、identity mismatch 或 candidate_write failure 会回退 Python upload extraction；Rust `restore_archive::inspect_restore_archive(...)` 现在可读取 `data.json` table keys 并验证 `uploads/` tar entry safety，`plan_restore_import_from_archive(...)` 可预演 import table row counts、rebuild character ids、user-profile retention、legacy sticker tag migration、AICharacter profile-field clears、conversation default-profile backfill 与 restorable user metadata fields，`plan_restore_archive_preflight(...)` 可把 archive readability、import row plan、profile/normalization retention、rebuild ids 与 upload-stage replace risk 合成非破坏性 preflight summary，`stage_restore_upload_files(...)` 现在也可通过 internal candidate_write upload-stage adapter 在 Python restore runtime 下执行 deterministic stage/backup swap，并且会在触碰 stage/backup/uploads 目录前复用 archive inspection 验证 `data.json` 与 upload entry safety",
            "request-scoped import path 现在只在 `import-{user_id}-*.tar.gz` tmp basename 与 `settings.STORAGE_PATH/tmp` 边界同时匹配时调用 internal `/_internal/candidate-write/restore/import-archive-preflight` / `/_internal/candidate-write/restore/import-upload-stage`，仍由 Python `import_user_data(...)` 驱动 DB mutation、status closeout 与 fallback upload extraction",
            "nginx / route-owner manifest 现在只把 exact `POST /api/v1/data/restore` trigger ingress / job emitter 交给 Rust；`POST /import`、restore worker/runtime、archive/import closeout 与 storage/artifact rollback 仍未交给 Rust",
            "因此 E3 当前不证明 restore runtime ownership handoff、Rust-side stage-and-swap parity、import/restore closeout handoff、或 storage/artifact owner handoff",
        ),
        "keeps_upload_media_stop_lines_explicit": _has_all(
            normalized,
            "#### E4: Upload / media path compatibility",
            "`/api/v1/media` 仍由 Python router 挂载；candidate_write 下 list/upload/delete 已可走 Rust list/upload/delete helpers",
            "`media.py` 仍负责 production/candidate_write upload composites 的 MIME detection、dangerous extension rejection、storage path resolution、以及 public route fallback file save/delete；direct Rust public upload sidecar 现在会在 DB boundary 前解析 common image/pdf/video/audio byte signatures（仍低于 gateway owner transfer）",
            "candidate_write 模式则继续把 Python 已检测 MIME + allowed prefixes 交给 Rust",
            "做 metadata guard + relative storage-path materialization",
            "`/_internal/media/file/write` / `/_internal/media/file/delete`",
            "`/_internal/media/upload/delete` 作为 internal file+MediaAsset delete composite prep helper",
            "candidate_write 模式下 user-upload/generated-image branches 可调用 Rust upload composite prep helper 写入文件 + `MediaAsset` 并直接使用 Rust 返回的 asset payload（仅做 owner mismatch guard，不再回查 Python DB）",
            "user-upload delete branch 也可调用 Rust file+MediaAsset delete composite prep helper 删除文件并删除可见 asset row",
            "candidate_write 模式下 public list 已直接使用 Rust MediaAsset list truth 并做 owner guard，serve 已用 Rust lookup + Rust visibility 作 metadata/visibility gate，delete 已用 Rust lookup 作 metadata/ownership gate",
            "successful candidate_write serve gates the Rust lookup storage path through Rust visibility before Python FileResponse without a Python DB metadata read",
            "missing/user-mismatched candidate_write delete stops at the Rust lookup ownership gate before composite delete",
            "Python fallback upload/delete、fallback DB delete、rollback target、route-family manifest 仍保持 Python owner",
            "`image_gen.py` 仍负责 detached image job create/execute；fallback 仍走 Python `save_file(...)` + `MediaAsset` + `db.add(MessageMedia(...))`",
            "candidate_write branch 现在可调用 Rust upload composite prep helper 写入文件 + `MediaAsset` 并直接使用 Rust 返回的 asset payload（仅做 owner mismatch guard，不再回查 Python DB），并可调用 Rust MessageMedia link prep helper with same-user owner gate enforcement and display-order validation before the message-media route requires a database pool",
            "当前已有 direct Rust public upload sidecar common image/pdf/video/audio byte-signature resolution before the DB boundary + Rust upload/media metadata-guarded storage-path materializer + internal file write-new/delete/visibility prep primitive（file write refuses existing-file overwrite and Python wrappers reject response identity/path/byte-count mismatches） + internal MediaAsset create/delete/list/lookup prep primitive + internal MessageMedia link with same-user owner gate prep plus display-order validation before the message-media route requires a database pool primitive",
            "direct Rust public upload sidecar common image/pdf/video/audio byte-signature resolution before the DB boundary",
            "internal upload create/delete composite prep primitive + generated-image rollback visibility prepare evidence as prep-only delete-request materialization + Rust dangerous-extension / allowed MIME-prefix rechecks plus common image/pdf/video/audio byte-signature mismatch guard including PNG complete IHDR chunk boundary, JPEG SOF, GIF complete logical screen, WebP sized primary chunks, PDF version line header, known sized MP4 video ftyp boxes, AVIF/M4A-family sized ftyp boxes, WebM EBML-sized DocType, MP3 ID3v2 declared payload/MPEG frame-length, AAC ADTS frame header, WAV RIFF-sized fmt chunk, Ogg page header plus laced payload, and FLAC STREAMINFO block payload and same-user public-route candidate upload/delete gates before the upload-create/upload-delete routes require a database pool",
            "user-upload/generated-image candidate_write upload-composite payload-return prep branches、user-upload candidate_write delete-composite prep branch 与 generated-image candidate_write MessageMedia-link prep branch with same-user owner gate enforcement and display-order validation before the message-media route requires a database pool 已接入",
            "generated-image rollback visibility prepare evidence as prep-only delete-request materialization",
            "没有 full libmagic-equivalent Rust byte-level MIME detection handoff、media route-family-complete upload/delete/list owner、public-route-wired `MessageMedia` ownership、generated-image storage owner、或 public route-family owner flip",
            "因此 E4 当前只证明 upload/media metadata guard + storage-path materializer parity prep + direct Rust public upload sidecar common image/pdf/video/audio byte-signature resolution before the DB boundary + internal file write-new/delete/visibility prep（file write refuses existing-file overwrite and Python wrappers reject response identity/path/byte-count mismatches） + internal MediaAsset create/delete/list/lookup prep + internal MessageMedia link with same-user owner gate prep plus display-order validation before the message-media route requires a database pool + internal upload create/delete composite prep + Rust dangerous-extension / allowed MIME-prefix rechecks plus common image/pdf/video/audio byte-signature mismatch guard including PNG complete IHDR chunk boundary, JPEG SOF, GIF complete logical screen, WebP sized primary chunks, PDF version line header, known sized MP4 video ftyp boxes, AVIF/M4A-family sized ftyp boxes, WebM EBML-sized DocType, MP3 ID3v2 declared payload/MPEG frame-length, AAC ADTS frame header, WAV RIFF-sized fmt chunk, Ogg page header plus laced payload, and FLAC STREAMINFO block payload and same-user public-route candidate upload/delete gates before the upload-create/upload-delete routes require a database pool，以及 public list Rust truth with owner guard plus Rust lookup+visibility-gated serve and Rust lookup-gated delete below route-family handoff + successful candidate_write serve gates the Rust lookup storage path through Rust visibility before Python FileResponse without a Python DB metadata read + missing/user-mismatched candidate_write delete stops at the Rust lookup ownership gate before composite delete + user-upload/generated-image candidate_write upload-composite payload-return prep branches + user-upload candidate_write delete-composite prep branch + generated-image candidate_write MessageMedia-link prep branch with same-user owner gate enforcement and display-order validation before the message-media route requires a database pool",
            "不证明 upload/media runtime/storage ownership handoff、public filesystem boundary handoff、full byte-level MIME detection handoff、route-family-complete public-route-wired `MediaAsset` ownership、`MessageMedia` ownership、或 generated-image storage ownership transfer",
        ),
    }


def audit_route_owner_manifest_boundary(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "restore_trigger_ingress_is_rust_exact_match_below_python_runtime": _has_all(
            normalized,
            "| `/api/v1/data` restore trigger (`POST /restore`) | Rust-owned route-family (exact restore trigger exception -> Rust; no mounted Python restore public ingress rollback target) | production | Rust for restore-start AsyncJob creation at public ingress; Python owns restore runtime/import closeout below ingress | Rust emits Python restore_user_task | Python | Python | No mounted Python POST /api/v1/data/restore rollback target; restore reviewed Python route mount or approved restore ingress service before rollback; restore_user_task remains residual runtime service |",
            "Status: Rust-owned exact restore trigger ingress; restore executor and import closeout remain Python-owned below ingress.",
            "Nonclaim: Do not widen Rust-owned exact restore trigger ingress/job emission into restore runtime, import closeout, uploads extraction, storage/artifact rollback, broad `/api` cutover, or Python retirement.",
            "| `/api/v1/data` restore/import runtime closeout residuals | Python for restore/import runtime closeout residuals below public ingress; public /api/v1/data ingress routes are Rust-owned exact exceptions | production residual runtime/storage closeout | Python for restore runtime/status closeout residuals outside exact Rust public import replacement path | Python for restore worker/runtime residuals below exact Rust backup/export/restore/import public ingress exceptions | Python | Python | No mounted Python public /api/v1/data ingress rollback target; Python residual services remain below ingress |",
            "Status: restore runtime/status closeout, broad archive/import follow-up, and storage/artifact cleanup remain unmigrated below exact Rust public ingress exceptions.",
            "Nonclaim: Residual restore/import runtime closeout, archive/import follow-up, and storage/artifact cleanup remain Python-owned below exact Rust public ingress exceptions; this is not broad `/api` cutover or Python retirement.",
        ),
        "media_route_family_stays_python_owned_below_candidate_write_prep": _has_all(
            normalized,
            "| `/api/v1/media` media/image pipeline | Rust-owned route-family (gateway exact/UUID media list/upload/file-serving/delete exceptions → Rust; no mounted Python media rollback target) | production media list/upload/file-serving/delete route-family retirement with generated-image/runtime residuals | Rust public upload MediaAsset create and public delete MediaAsset delete; Rust public media metadata-list/file-serving handlers own route-scoped user MediaAsset reads and file-serving lookup; Python generated-image runtime, media auto-tag/Vision side effects, and residual broad storage-backed flows remain outside this slice | Python/generated-image pipeline and media auto-tag/Vision side effects | n/a | Rust route-scoped user media only; broad storage/artifact ownership handoff remains Python/pending | n/a |",
            "Gateway: `nginx.conf` `GET/OPTIONS /api/v1/media`, `POST/OPTIONS /api/v1/media/upload`, and UUID `GET/DELETE/OPTIONS /api/v1/media/{media_id}` → `RUST_API_UPSTREAM` with non-allowed-method fallback to `DEFAULT_API_UPSTREAM`; generated-image runtime routes and broader `/api/` remain on `DEFAULT_API_UPSTREAM`.",
            "Python media router is compatibility/reference only, not mounted: `backend/app/routers/media.py`; `backend/app/main.py` no longer imports or includes `media.router`.",
            "Python generated-image/runtime residuals remain in `backend/app/services/image_gen.py`, `backend/app/services/media.py`, and `backend/app/services/rust_candidate_write.py`.",
            "rust/crates/api-shell/src/media_storage_path.rs",
            "rust/crates/api-shell/src/public_api/media.rs",
            "rust/crates/api-shell/src/public_api/mod.rs",
            "Rollback: no mounted Python media rollback target remains; restore a reviewed Python media route target or approved media service before rollback, without widening into generated-image runtime, media auto-tag/Vision side effects, broad storage/artifact owner handoff, broad `/api` cutover, or Python retirement",
            "generated-image runtime, media auto-tag/Vision side effects, broad storage/artifact handoff, schedulers/workers, broad `/api`, and Python retirement remain pending.",
        ),
    }


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    return {
        "indexes_batch_b_prep_truth_audit": _has_all(
            execution_addendum,
            "`audit_backend_rust_phase_e_batch_b_prep_truth.py`",
            "candidate_write restore-start job-emitter prep helper",
            "rejects non-basename archive filenames before ownership gate/service lookup/enqueue",
            "internal `/_internal/candidate-write/restore/archive-preflight` adapter",
            "Rust public restore trigger handler is exact-match ingress/job-emitter only",
            "rejects non-basename archive filenames before backup-list lookup/restore-start service lookup",
            "restore_archive readability/import/profile/normalization/preflight/stage prep",
            "request-scoped import path only calls Rust import archive preflight/upload-stage under `settings.STORAGE_PATH/tmp` and `import-{user_id}-*.tar.gz` basename guards",
            "restore archive preflight responses echo `user_id`/`filename` and Python rejects identity mismatches before trusting matched Rust preflight plans",
            "restore upload-stage responses echo `user_id`/`filename` and Python rejects identity mismatches before trusting staged file results",
            "Python now also confirms matched Rust restore/import upload-stage file paths are visible under the Python uploads directory before skipping fallback extraction",
            "restore closeout-plan responses echo `user_id`/`job_id` and Python rejects identity mismatches before trusting planned job closeout",
            "Python import-row normalization",
            "legacy sticker tags",
            "AICharacter profile-field clears",
            "default conversation profile backfill",
            "restorable user metadata fields",
            "restore_closeout_plan completed/failed closeout shape plus user-status reset prep",
            "internal `/_internal/candidate-write/restore/closeout-plan` adapter",
            "Python worker/runtime plus archive/import closeout remain authoritative",
            "upload/media remains Python-mounted route-family/generated-image owner while candidate_write list/lookup uses Rust truth, with candidate_write serve Rust lookup+visibility-gated and delete Rust lookup-gated only, with Python byte-level MIME / dangerous-extension validation still gating production/candidate_write upload composites before Rust, while the direct Rust public upload sidecar now resolves common image/pdf/video/audio byte signatures before the DB boundary, and Rust metadata guard + storage-path materializer plus internal file write/delete/visibility, MediaAsset create/delete/list/lookup prep primitives, MessageMedia link with same-user owner gate prep plus display-order validation before the message-media route requires a database pool, upload create/delete composite prep primitives plus Rust dangerous-extension / allowed MIME-prefix rechecks, checksum/content SHA-256 guard, paired PNG/JPEG/GIF/WebP dimension metadata consistency guard, common image/pdf/video/audio byte-signature mismatch guard, and same-user public-route candidate upload/delete gates before the upload-create/upload-delete routes require a database pool, candidate_write public list/lookup Rust truth with owner guard plus Rust lookup+visibility-gated serve and Rust lookup-gated delete below route-family ownership, with regression coverage that successful candidate_write serve gates the Rust lookup storage path through Rust visibility before Python FileResponse without a Python DB metadata read and missing/user-mismatched candidate_write delete stops at the Rust lookup ownership gate before composite delete, user-upload/generated-image candidate_write upload-composite payload-return prep branches, user-upload candidate_write delete-composite prep branch, and generated-image candidate_write MessageMedia-link prep branch with same-user owner gate enforcement and display-order validation before the message-media route requires a database pool only",
            "generated-image rollback visibility prepare evidence as prep-only delete-request materialization",
            "internal `backup_restore_vector_rebuild_followup` helper",
        ),
        "keeps_batch_b_nonclaims_explicit": _has_all(
            normalized,
            "The Phase E Batch B restore/upload prep truth audit is **not** restore runtime ownership handoff",
            "**not** restore/import status closeout handoff",
            "**not** upload/media runtime or storage ownership handoff",
            "**not** route-family-complete public-route-wired `MediaAsset` ownership",
            "**not** `MessageMedia` ownership",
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
            "Rust public restore trigger handler remains exact-match ingress/job-emitter only",
            "rejects non-basename archive filenames before backup-list lookup/restore-start service lookup",
            "restore_archive readability/import/profile/normalization/preflight/stage prep",
            "Python import-row normalization",
            "legacy sticker tags",
            "AICharacter profile-field clears",
            "default conversation profile backfill",
            "restorable user metadata fields",
            "restore_closeout_plan completed/failed closeout shape plus user-status reset prep",
            "/_internal/candidate-write/restore/start",
            "rejects non-basename archive filenames before ownership gate/service lookup/enqueue",
            "/_internal/candidate-write/restore/archive-preflight",
            "Python now also confirms matched Rust restore/import upload-stage file paths are visible under the Python uploads directory before skipping fallback extraction",
            "/_internal/candidate-write/restore/closeout-plan",
            "restore_user_task",
            "restore_from_backup(...)",
            "import_user_data(...)",
            "/api/v1/media",
            "media.py",
            "image_gen.py",
            "backup_restore_vector_rebuild_followup",
            "Python byte-level MIME / dangerous-extension validation still gates production/candidate_write upload composites before Rust",
            "direct Rust public upload sidecar now resolves common image/pdf/video/audio byte signatures before the DB boundary",
            "Rust upload/delete composite helpers now add the dangerous-extension / allowed MIME-prefix rechecks, checksum/content SHA-256 guard, paired PNG/JPEG/GIF/WebP dimension metadata consistency guard, common upload byte-signature mismatch guard for image/pdf/video/audio claims, and same-user public-route candidate upload/delete gates before the upload-create/upload-delete routes require a database pool",
            "Rust applies the metadata guard",
            "materializes relative storage paths",
            "user-upload/generated-image candidate_write branches can exercise Rust upload composite creation",
            "user-upload delete can exercise the Rust file+MediaAsset delete composite prep helper",
            "generated-image candidate_write can exercise Rust MessageMedia link prep with same-user owner gate enforcement and display-order validation before the message-media route requires a database pool",
            "generated-image rollback visibility prepare evidence as prep-only delete-request materialization",
            "candidate_write public list/lookup Rust truth with owner guard plus Rust lookup+visibility-gated serve and Rust lookup-gated delete below route-family ownership",
            "successful candidate_write serve gates the Rust lookup storage path through Rust visibility before Python FileResponse without a Python DB metadata read",
            "missing/user-mismatched candidate_write delete stops at the Rust lookup ownership gate before composite delete",
            "exposes internal file write/delete/visibility, MediaAsset create/delete/list/lookup prep helpers, MessageMedia link with same-user owner gate prep plus display-order validation before the message-media route requires a database pool, and upload create/delete composite prep helpers",
        ),
        "keeps_batch_b_verification_nonclaims_explicit": _has_all(
            section,
            "it does **not** prove restore runtime ownership handoff",
            "it does **not** prove restore/import status closeout handoff",
            "it does **not** prove upload/media runtime or storage ownership handoff",
            "it does **not** prove route-family-complete public-route-wired `MediaAsset` ownership",
            "it does **not** prove `MessageMedia` ownership",
            "it does **not** prove generated-image storage ownership transfer",
            "it does **not** prove Rust-side stage-and-swap parity",
            "it does **not** prove public `/api/v1/data` or `/api/v1/media` cutover",
            "it does **not** prove Phase 5 decommission",
            "it does **not** prove Python retirement",
            "it does **not** prove Phase 5 blocker closure",
        ),
    }


def phase_e_batch_b_current_gates(
    restore_closeout_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not restore_closeout_summary:
        return {
            "phase_e_batch_b_current_ready": False,
            "restore_closeout_current_ready": False,
            "restore_closeout_parity_truth_ready": False,
            "restore_closeout_downstream_gates_preserved": False,
            "phase_e_batch_b_nonclaims_preserved": False,
        }

    restore_closeout_current = restore_closeout_summary.get("restore_closeout_current")
    if not isinstance(restore_closeout_current, dict):
        restore_closeout_current = {}
    closeout_current_ready = (
        restore_closeout_current.get("restore_closeout_current_ready") is True
    )

    stop_line = restore_closeout_summary.get("stop_line")
    if not isinstance(stop_line, dict):
        stop_line = {}
    parity_truth_ready = (
        stop_line.get("restore_closeout_plan_parity_truth_ready") is True
    )

    gates = restore_closeout_summary.get("restore_closeout_plan_gates")
    if not isinstance(gates, dict):
        gates = {}
    downstream_preserved = (
        gates.get("restore_runtime_handoff_ready") is False
        and gates.get("storage_artifact_handoff_ready") is False
        and gates.get("python_retirement_ready") is False
    )

    non_claims = " ".join(restore_closeout_summary.get("non_claims", []))
    non_claims = f"{non_claims} {restore_closeout_summary.get('conclusion', '')}"
    nonclaims_preserved = (
        "live restore/import status closeout handoff" in non_claims
        and "restore runtime handoff" in non_claims
        and "storage/artifact handoff" in non_claims
        and "Python retirement" in non_claims
    )
    current_ready = (
        closeout_current_ready
        and parity_truth_ready
        and downstream_preserved
        and nonclaims_preserved
    )

    return {
        "phase_e_batch_b_current_ready": current_ready,
        "restore_closeout_current_ready": closeout_current_ready,
        "restore_closeout_parity_truth_ready": parity_truth_ready,
        "restore_closeout_downstream_gates_preserved": downstream_preserved,
        "phase_e_batch_b_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    backup_router: str,
    backup_service: str,
    backup_restore: str,
    backup_router_tests: str,
    media_router: str,
    media_router_tests: str,
    media_service: str,
    image_gen_service: str,
    rust_candidate_write: str,
    rust_api_app: str,
    rust_candidate_write_service: str,
    rust_public_api_backup: str,
    rust_public_api_media: str,
    rust_public_api_mod: str,
    rust_restore_archive: str,
    rust_restore_closeout_plan: str,
    rust_media_storage_path: str,
    rust_media_asset: str,
    rust_media_upload: str,
    rust_message_media: str,
    runtime_domain_ownership: str,
    phase_e_execution_board: str,
    route_owner_manifest: str,
    backend_rust_readme: str,
    verification_evidence: str,
    media_service_tests: str | None = None,
    restore_closeout_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    source_checks = audit_sources(
        backup_router=backup_router,
        backup_service=backup_service,
        backup_restore=backup_restore,
        backup_router_tests=backup_router_tests,
        media_router=media_router,
        media_router_tests=media_router_tests,
        media_service_tests=media_service_tests or _read(MEDIA_SERVICE_TESTS),
        media_service=media_service,
        image_gen_service=image_gen_service,
        rust_candidate_write=rust_candidate_write,
        rust_api_app=rust_api_app,
        rust_candidate_write_service=rust_candidate_write_service,
        rust_public_api_backup=rust_public_api_backup,
        rust_public_api_media=rust_public_api_media,
        rust_public_api_mod=rust_public_api_mod,
        rust_restore_archive=rust_restore_archive,
        rust_restore_closeout_plan=rust_restore_closeout_plan,
        rust_media_storage_path=rust_media_storage_path,
        rust_media_asset=rust_media_asset,
        rust_message_media=rust_message_media,
        rust_media_upload=rust_media_upload,
        runtime_domain_ownership=runtime_domain_ownership,
    )
    phase_e_board_checks = audit_phase_e_execution_board(phase_e_execution_board)
    manifest_checks = audit_route_owner_manifest_boundary(route_owner_manifest)
    readme_checks = audit_readme(backend_rust_readme)
    verification_checks = audit_verification_evidence(verification_evidence)
    phase_e_batch_b_current = phase_e_batch_b_current_gates(restore_closeout_summary)

    stop_line = {
        "sources_ready": all(source_checks.values()),
        "phase_e_board_ready": all(phase_e_board_checks.values()),
        "route_owner_manifest_ready": all(manifest_checks.values()),
        "readme_ready": all(readme_checks.values()),
        "verification_ready": all(verification_checks.values()),
    }
    stop_line["phase_e_batch_b_prep_truth_ready"] = all(stop_line.values())

    if stop_line["phase_e_batch_b_prep_truth_ready"]:
        conclusion = (
            "Phase E Batch B restore/upload prep truth is explicit and executable: "
            "restore now has a Rust internal candidate_write restore-start job-emitter prep helper, "
            "that helper rejects non-basename archive filenames before ownership gate/service lookup/enqueue, "
            "the Rust public restore trigger exact-match ingress/job-emitter helper also rejects non-basename archive filenames before backup-list lookup/restore-start service lookup, "
            "an internal `/_internal/candidate-write/restore/archive-preflight` adapter that exposes non-mutating archive/import/normalization/upload replacement-risk preflight only and now echoes `user_id`/`filename` for Python-side identity validation, "
            "an internal `/_internal/candidate-write/restore/upload-stage` adapter that can perform the Rust stage/backup upload swap only under Python restore runtime after matched preflight and now echoes `user_id`/`filename` for Python-side identity validation, "
            "an internal `/_internal/candidate-write/restore/closeout-plan` adapter that exposes non-mutating completed/failed closeout plus user-status reset planning only and now echoes `user_id`/`job_id` for Python-side identity validation, "
            "and the Rust public restore trigger handler is now an exact-match gateway ingress/job-emitter slice only, "
            "Rust restore_archive readability/import/profile/normalization/preflight/stage prep can inspect data.json, plan import table row counts plus rebuild character ids, user-profile retention, and Python import-row normalization for legacy sticker tags / AICharacter profile-field clears / default conversation profile backfill / restorable user metadata fields, validate uploads/ entry safety, merge archive/import/normalization/upload replacement risk into a non-mutating preflight summary, and stage uploads through a deterministic stage/backup swap helper that validates data.json plus upload entry safety before touching stage/backup/uploads directories, "
            "Rust restore_closeout_plan can preflight completed/failed result/error_message closeout shape plus restoring-to-active user-status reset shape without updating AsyncJob or User rows, now through the internal closeout-plan adapter with `user_id`/`job_id` identity echo as well as the pure planner, "
            "and request-scoped import can call Rust import archive preflight/upload-stage only for `settings.STORAGE_PATH/tmp/import-{user_id}-*.tar.gz` basenames before falling back to Python archive handling on drift, identity mismatch, or candidate_write failure, "
            "while restore worker/runtime plus archive/import closeout remain Python-owned, "
            "repo-local restore ingress compatibility now also exists for a "
            "Rust-compatible archive filename under the normal shipped backup root, "
            "upload/media remains Python-mounted route-family/generated-image owner while candidate_write list/lookup uses Rust truth, with candidate_write serve Rust lookup+visibility-gated and delete Rust lookup-gated only, with Python byte-level MIME / dangerous-extension validation still gating production/candidate_write upload composites before Rust, while the direct Rust public upload sidecar now resolves common image/pdf/video/audio byte signatures before the DB boundary, and Rust "
            "metadata guard + storage-path materializer plus internal file write-new/delete/visibility（file write refuses existing-file overwrite and Python wrappers now reject response identity/path/byte-count mismatches）, MediaAsset create/delete/list/lookup, MessageMedia link with same-user owner gate prep plus display-order validation before the message-media route requires a database pool, upload create/delete composite prep primitives plus generated-image rollback visibility prepare evidence as prep-only delete-request materialization plus Rust dangerous-extension / allowed MIME-prefix rechecks plus common image/pdf/video/audio byte-signature mismatch guard and same-user public-route candidate upload/delete gates before the upload-create/upload-delete routes require a database pool, candidate_write public list/lookup Rust truth with owner guard plus Rust lookup+visibility-gated serve and Rust lookup-gated delete below route-family ownership, with regression coverage that successful candidate_write serve gates the Rust lookup storage path through Rust visibility before Python FileResponse without a Python DB metadata read and missing/user-mismatched candidate_write delete stops at the Rust lookup ownership gate before composite delete, user-upload/generated-image candidate_write upload-composite payload-return prep branches, user-upload candidate_write delete-composite prep branch, and generated-image candidate_write MessageMedia-link prep branch with same-user owner gate enforcement and display-order validation before the message-media route requires a database pool only; those candidate_write branches can exercise the Rust upload composite helper and use its returned asset payload without a Python DB visibility read, user-upload candidate_write can exercise the Rust file+MediaAsset delete composite helper, generated-image candidate_write can exercise the Rust MessageMedia link prep helper with same-user owner gate enforcement and display-order validation before the message-media route requires a database pool, and generated-image rollback visibility prepare evidence materializes the just-created asset/file delete request as prep-only visibility context, and the restore-side landed "
            "Rust slices in this family remain the internal "
            "backup_restore_vector_rebuild_followup helper plus the candidate_write "
            "restore-start job-emitter prep helper plus its route-level invalid filename guard before service lookup plus the internal restore archive preflight adapter with `user_id`/`filename` identity echo validation plus the internal restore upload-stage adapter with `user_id`/`filename` identity echo validation plus scoped import archive preflight/upload-stage adapters plus the internal restore closeout-plan adapter with `user_id`/`job_id` identity echo validation plus the public restore trigger exact-match ingress/job-emitter helper plus its route-level invalid filename guard before backup-list lookup plus restore_archive readability/import/profile/normalization/preflight/stage prep plus restore_closeout_plan completed/failed closeout shape plus user-status reset prep."
        )
    else:
        failing_checks = [
            name
            for name, ok in {
                **source_checks,
                **phase_e_board_checks,
                **manifest_checks,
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
            "backup_router_tests": display_path(BACKUP_ROUTER_TESTS),
            "media_router": display_path(MEDIA_ROUTER),
            "media_router_tests": display_path(MEDIA_ROUTER_TESTS),
            "media_service_tests": display_path(MEDIA_SERVICE_TESTS),
            "media_service": display_path(MEDIA_SERVICE),
            "image_gen_service": display_path(IMAGE_GEN_SERVICE),
            "rust_candidate_write": display_path(RUST_CANDIDATE_WRITE),
            "rust_api_app": display_path(RUST_API_APP),
            "rust_candidate_write_service": display_path(RUST_CANDIDATE_WRITE_SERVICE),
            "rust_public_api_backup": display_path(RUST_PUBLIC_API_BACKUP),
            "rust_public_api_media": display_path(RUST_PUBLIC_API_MEDIA),
            "rust_public_api_mod": display_path(RUST_PUBLIC_API_MOD),
            "rust_restore_archive": display_path(RUST_RESTORE_ARCHIVE),
            "rust_restore_closeout_plan": display_path(RUST_RESTORE_CLOSEOUT_PLAN),
            "rust_media_storage_path": display_path(RUST_MEDIA_STORAGE_PATH),
            "rust_media_asset": display_path(RUST_MEDIA_ASSET),
            "rust_message_media": display_path(RUST_MESSAGE_MEDIA),
            "rust_media_upload": display_path(RUST_MEDIA_UPLOAD),
            "runtime_domain_ownership": display_path(RUNTIME_DOMAIN_OWNERSHIP),
            "phase_e_execution_board": display_path(PHASE_E_EXECUTION_BOARD),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "restore_closeout_plan_current_summary": display_path(
                RESTORE_CLOSEOUT_PLAN_CURRENT_SUMMARY
            ),
        },
        "checks": {
            "sources": source_checks,
            "phase_e_execution_board": phase_e_board_checks,
            "route_owner_manifest": manifest_checks,
            "readme": readme_checks,
            "verification": verification_checks,
            "phase_e_batch_b_current": phase_e_batch_b_current,
        },
        "phase_e_batch_b_current": phase_e_batch_b_current,
        "batch_b_scope": [
            "restore_runtime_and_import_closeout_remain_python_owned",
            "candidate_write_restore_start_job_emitter_prep_is_rust_internal",
            "rust_public_restore_trigger_handler_is_exact_match_ingress_only",
            "rust_restore_archive_readability_import_profile_normalization_preflight_stage_prep_is_internal_only",
            "candidate_write_restore_archive_preflight_adapter_is_internal_only",
            "restore_closeout_plan_is_rust_prep_only_below_python_task_closeout",
            "upload_media_route_file_db_and_generated_image_storage_remain_python_owned",
            "rust_media_metadata_guard_path_materializer_file_asset_and_upload_helpers_are_prep_only",
            "landed_restore_slices_remain_internal_prep_only",
        ],
        "landed_rust_slice": "backup_restore_vector_rebuild_followup + restore_start_job_emitter_route_validation_prep + restore_archive_preflight_adapter_prep + restore_upload_stage_adapter_prep + restore_closeout_plan_adapter_prep + restore_public_trigger_exact_match_ingress + restore_archive_readability_import_profile_normalization_preflight_stage_prep + restore_closeout_plan_prep + media_metadata_guarded_storage_path_materializer + media_file_write_delete_visibility_prep + media_asset_create_delete_list_lookup_prep + message_media_link_display_order_validation_prep + media_upload_composite_prep + media_upload_public_route_candidate_validator_prep + common_media_upload_image_pdf_video_audio_signature_guard + media_upload_same_user_delete_gate_prep + generated_image_rollback_visibility_prepare_prep",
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
        backup_router_tests=_read(BACKUP_ROUTER_TESTS),
        media_router=_read(MEDIA_ROUTER),
        media_router_tests=_read(MEDIA_ROUTER_TESTS),
        media_service_tests=_read(MEDIA_SERVICE_TESTS),
        media_service=_read(MEDIA_SERVICE),
        image_gen_service=_read(IMAGE_GEN_SERVICE),
        rust_candidate_write=_read(RUST_CANDIDATE_WRITE),
        rust_api_app=_read(RUST_API_APP),
        rust_candidate_write_service=_read(RUST_CANDIDATE_WRITE_SERVICE),
        rust_public_api_backup=_read(RUST_PUBLIC_API_BACKUP),
        rust_public_api_media=_read(RUST_PUBLIC_API_MEDIA),
        rust_public_api_mod=_read(RUST_PUBLIC_API_MOD),
        rust_restore_archive=_read(RUST_RESTORE_ARCHIVE),
        rust_restore_closeout_plan=_read(RUST_RESTORE_CLOSEOUT_PLAN),
        rust_media_storage_path=_read(RUST_MEDIA_STORAGE_PATH),
        rust_media_asset=_read(RUST_MEDIA_ASSET),
        rust_message_media=_read(RUST_MESSAGE_MEDIA),
        rust_media_upload=_read(RUST_MEDIA_UPLOAD),
        runtime_domain_ownership=_read(RUNTIME_DOMAIN_OWNERSHIP),
        phase_e_execution_board=_read(PHASE_E_EXECUTION_BOARD),
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        restore_closeout_summary=_read_json_if_exists(
            RESTORE_CLOSEOUT_PLAN_CURRENT_SUMMARY
        ),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    print("[phase-e-batch-b-prep-truth] wrote " + display_path(summary_path))
    return 0 if summary["stop_line"]["phase_e_batch_b_prep_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
