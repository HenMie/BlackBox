#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
RUST_RESTORE_ARCHIVE_RS = REPO_ROOT / "rust/crates/api-shell/src/restore_archive.rs"
API_SHELL_APP_RS = REPO_ROOT / "rust/crates/api-shell/src/app.rs"
CANDIDATE_WRITE_RS = REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
PYTHON_BACKUP_RESTORE_SERVICE = REPO_ROOT / "backend/app/services/backup_restore.py"
PYTHON_RUST_CANDIDATE_WRITE = REPO_ROOT / "backend/app/services/rust_candidate_write.py"
PYTHON_BACKUP_RESTORE_TESTS = REPO_ROOT / "backend/tests/unit/services/test_backup_restore_service.py"
PYTHON_RUST_CANDIDATE_WRITE_TESTS = REPO_ROOT / "backend/tests/unit/services/test_rust_candidate_write.py"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
RESTORE_STAGE_SWAP_PARITY_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/restore-stage-swap-parity-current/summary.json"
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
        / f"backend-rust-restore-stage-swap-parity-truth-{now_utc_compact()}"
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


def _section(markdown: str, heading: str) -> str:
    lines = markdown.splitlines()
    try:
        start = lines.index(heading) + 1
    except ValueError:
        return ""
    end = len(lines)
    for idx in range(start, len(lines)):
        if lines[idx].startswith("## "):
            end = idx
            break
    return "\n".join(lines[start:end])


def audit_rust_stage_swap_helper(rust_restore_archive_rs: str) -> dict[str, bool]:
    source = _normalize(rust_restore_archive_rs)
    return {
        "rust_stage_helper_preflights_archive_before_touching_scratch_or_uploads": _has_all(
            source,
            "pub fn stage_restore_upload_files(",
            "let inspection = inspect_restore_archive(archive_path)?;",
            "if inspection.upload_file_entries.is_empty()",
            "return Ok(RestoreUploadStageResult",
            "if stage_dir.exists()",
            "fs::remove_dir_all(stage_dir)",
            "if backup_dir.exists()",
            "fs::remove_dir_all(backup_dir)",
        ),
        "rust_stage_helper_validates_paths_under_canonical_stage_root": _has_all(
            source,
            "fs::create_dir_all(stage_dir)",
            "let stage_root = stage_dir",
            ".canonicalize()",
            "validate_upload_archive_path(&normalized_path)?;",
            "let relative_path = normalized_path.strip_prefix(\"uploads/\")",
            "let target = stage_root.join(relative_path);",
            "if !target.starts_with(&stage_root)",
            "entry .unpack(&target)",
            "staged_files.push(format!(\"uploads/{relative_path}\"));",
        ),
        "rust_stage_helper_swaps_via_stage_backup_and_restores_on_unpack_or_swap_failure": _has_all(
            source,
            "let result = (|| {",
            "if let Err(err) = result",
            "let _ = fs::remove_dir_all(stage_dir);",
            "let _ = restore_uploads_from_backup(backup_dir, uploads_dir);",
            "let replaced_existing_uploads = uploads_dir.exists();",
            "rename_restore_path_no_replace(uploads_dir, backup_dir)",
            "if let Err(err) = rename_restore_path_no_replace(stage_dir, uploads_dir)",
            "let _ = restore_uploads_from_backup(backup_dir, uploads_dir);",
            "if backup_dir.exists()",
            "let _ = fs::remove_dir_all(backup_dir);",
        ),
        "rust_stage_helper_tests_cover_replace_empty_missing_data_unsafe_and_cleanup_failure": _has_all(
            source,
            "stage_restore_upload_files_replaces_existing_uploads_via_stage_dir",
            "stage_restore_upload_files_removes_empty_stage_when_no_uploads_exist",
            "stage_restore_upload_files_rejects_missing_data_before_touching_stage_dirs",
            "stage_restore_upload_files_rejects_unsafe_upload_before_swap",
            "stage_restore_upload_files_keeps_uploads_visible_when_backup_cleanup_fails",
        ),
    }


def audit_rust_upload_stage_routes(api_shell_app_rs: str) -> dict[str, bool]:
    source = _normalize(api_shell_app_rs)
    return {
        "internal_candidate_write_routes_expose_restore_and_import_upload_stage": _has_all(
            source,
            '"/_internal/candidate-write/restore/upload-stage"',
            "post(candidate_write_restore_upload_stage)",
            '"/_internal/candidate-write/restore/import-upload-stage"',
            "post(candidate_write_import_upload_stage)",
            "struct RestoreUploadStageResponse",
            "fn restore_upload_stage_response(",
            "user_id: request.user_id",
            "filename: request.filename.clone()",
        ),
        "route_adapters_scope_archive_and_scratch_paths_by_user_and_filename": _has_all(
            source,
            "fn backup_archive_path(storage_path: &str, user_id: uuid::Uuid, filename: &str) -> PathBuf",
            "fn import_archive_path(storage_path: &str, _user_id: uuid::Uuid, filename: &str) -> PathBuf",
            "fn restore_uploads_dir(storage_path: &str, user_id: uuid::Uuid) -> PathBuf",
            "fn restore_upload_stage_dir(storage_path: &str, user_id: uuid::Uuid, filename: &str) -> PathBuf",
            "fn restore_upload_backup_dir(storage_path: &str, user_id: uuid::Uuid, filename: &str) -> PathBuf",
            "format!(\".restore-stage-{}-{}\", user_id, filename)",
            "format!(\".restore-backup-{}-{}\", user_id, filename)",
        ),
        "route_adapters_keep_restore_and_import_filename_guards_before_stage_call": _has_all(
            source,
            "async fn candidate_write_restore_upload_stage(",
            "if !is_restore_archive_filename(&request.filename)",
            "async fn candidate_write_import_upload_stage(",
            "if !is_import_archive_filename(request.user_id, &request.filename)",
            "stage_restore_upload_files(archive_path, uploads_dir, stage_dir, backup_dir)",
            ".map(|result| Json(restore_upload_stage_response(&request, result)))",
        ),
        "route_tests_cover_restore_import_scoped_scratch_and_unsafe_rejection": _has_all(
            source,
            "router_stages_restore_uploads_through_internal_candidate_endpoint",
            "router_stages_import_uploads_through_scoped_tmp_endpoint",
            "router_scopes_restore_upload_stage_scratch_dirs_by_archive_filename",
            "router_rejects_restore_upload_stage_unsafe_upload_path_without_replacing_existing_uploads",
            "assert_eq!(json[\"user_id\"], user_id.to_string())",
            "assert_eq!(json[\"staged_files\"], json!([\"uploads/images/hello.txt\"]));",
        ),
    }


def audit_python_upload_stage_guard(
    *,
    python_backup_restore_service: str,
    python_rust_candidate_write: str,
) -> dict[str, bool]:
    restore = _normalize(python_backup_restore_service)
    client = _normalize(python_rust_candidate_write)
    return {
        "candidate_write_client_validates_stage_response_shape_identity_and_bool": _has_all(
            client,
            "async def stage_candidate_restore_upload_files(",
            '"/_internal/candidate-write/restore/upload-stage"',
            "async def stage_candidate_import_upload_files(",
            '"/_internal/candidate-write/restore/import-upload-stage"',
            "def _validate_candidate_restore_upload_stage_response(",
            "expected_keys = {\"user_id\", \"filename\", \"staged_files\", \"replaced_existing_uploads\"}",
            "payload[\"user_id\"] != str(user_id) or payload[\"filename\"] != filename",
            "not isinstance(payload[\"staged_files\"], list)",
            "not isinstance(payload[\"replaced_existing_uploads\"], bool)",
        ),
        "python_restore_runtime_revalidates_stage_shape_identity_and_drift_against_python_plan": _has_all(
            restore,
            "def _validate_restore_upload_stage_payload(",
            '"user_id"',
            '"filename"',
            '"staged_files"',
            '"replaced_existing_uploads"',
            "payload[\"user_id\"] != str(user_id) or payload[\"filename\"] != filename",
            "type(payload[\"replaced_existing_uploads\"]) is not bool",
            "def _candidate_restore_upload_stage_matches_python_plan(",
            '"staged_files": upload_file_entries',
            '"replaced_existing_uploads": bool(upload_file_entries) and uploads_dir_existed_before_stage',
            "Rust restore upload-stage response drifted from Python restore upload plan",
            "def _candidate_import_upload_stage_matches_python_plan(",
            "Rust import upload-stage response drifted from Python import upload plan",
        ),
        "python_confirms_staged_files_visible_under_uploads_before_skipping_fallback": _has_all(
            restore,
            "def _candidate_upload_stage_files_are_visible(",
            "uploads_dir = _uploads_dir(user_id)",
            "normalized = entry.replace(\"\\\\\", \"/\")",
            "if not normalized.startswith(\"uploads/\")",
            "candidate_path = (uploads_root / rel_path).resolve(strict=False)",
            "if not candidate_path.is_relative_to(uploads_root)",
            "if candidate_path.is_file()",
            "visible_files.append(normalized)",
            "Rust restore upload-stage response matched Python restore upload plan but staged files were not visible under the Python uploads directory",
            "Rust import upload-stage response matched Python import upload plan but staged files were not visible under the Python uploads directory",
        ),
        "python_restore_and_import_stage_fallbacks_keep_python_upload_extraction_owner": _has_all(
            restore,
            "async def _candidate_restore_upload_stage_or_false(",
            "if not rust_candidate_write_enabled():",
            "payload = await stage_candidate_restore_upload_files(",
            "stage_result = _validate_restore_upload_stage_payload(",
            "if not _candidate_restore_upload_stage_matches_python_plan(",
            "if not _candidate_upload_stage_files_are_visible(",
            "Rust restore upload-stage failed; falling back to Python upload extraction",
            "async def _candidate_import_upload_stage_or_false(",
            "payload = await stage_candidate_import_upload_files(",
            "if not _candidate_import_upload_stage_matches_python_plan(",
            "Rust import upload-stage failed; falling back to Python upload extraction",
        ),
    }


def audit_restore_runtime_upload_effect_response(candidate_write_rs: str) -> dict[str, bool]:
    source = _normalize(candidate_write_rs)
    return {
        "restore_execute_response_carries_upload_stage_effects": _has_all(
            source,
            "pub struct CandidateRestoreExecuteResponse",
            "pub staged_upload_files: Vec<String>",
            "pub replaced_existing_uploads: bool",
            "pub struct CandidateRestoreRuntimeImportOutcome",
            "pub staged_upload_files: Vec<String>",
            "pub replaced_existing_uploads: bool",
        ),
        "restore_runtime_import_threads_stage_result_into_execute_response": _has_all(
            source,
            "let upload_stage = stage_restore_upload_files",
            "Ok::<_, CandidateWriteError>((import_plan.rebuild_character_ids, upload_stage))",
            "Ok((rebuild_character_ids, upload_stage)) => Ok(CandidateRestoreRuntimeImportOutcome",
            "staged_upload_files: upload_stage.staged_files",
            "replaced_existing_uploads: upload_stage.replaced_existing_uploads",
            "staged_upload_files: outcome.staged_upload_files",
            "replaced_existing_uploads: outcome.replaced_existing_uploads",
        ),
        "restore_runtime_execute_test_asserts_upload_stage_effect_echo": _has_all(
            source,
            "execute_restore_runtime_enqueues_vector_rebuilds_and_marks_completion",
            "staged_upload_files: vec![\"uploads/images/photo.png\".to_string()]",
            "replaced_existing_uploads: true",
            "response.staged_upload_files",
            "assert!(response.replaced_existing_uploads)",
        ),
    }


def audit_tests(
    *,
    python_backup_restore_tests: str,
    python_rust_candidate_write_tests: str,
) -> dict[str, bool]:
    restore_tests = _normalize(python_backup_restore_tests)
    client_tests = _normalize(python_rust_candidate_write_tests)
    return {
        "candidate_write_tests_cover_restore_import_endpoint_and_malformed_flag": _has_all(
            client_tests,
            "test_restore_upload_stage_posts_filename_to_generic_candidate_write_upstream",
            "test_import_upload_stage_posts_scoped_filename_to_generic_candidate_write_upstream",
            "test_restore_upload_stage_rejects_malformed_flag_shape",
            "/_internal/candidate-write/restore/upload-stage",
            "/_internal/candidate-write/restore/import-upload-stage",
            "restore upload stage response validation failed",
        ),
        "backup_restore_tests_cover_invalid_identity_drift_invisible_and_visible_restore_stage": _has_all(
            restore_tests,
            "test_candidate_restore_upload_stage_falls_back_when_rust_payload_invalid",
            "test_candidate_restore_upload_stage_falls_back_when_rust_identity_echo_mismatches",
            "test_candidate_restore_upload_stage_falls_back_when_rust_stage_drifts_from_python_plan",
            "test_candidate_restore_upload_stage_falls_back_when_staged_files_are_not_visible",
            "test_candidate_restore_upload_stage_uses_rust_payload_when_staged_files_are_visible",
        ),
        "backup_restore_tests_cover_import_stage_visibility_and_fallback_paths": _has_all(
            restore_tests,
            "test_candidate_import_upload_stage_uses_rust_payload_when_response_matches_python_plan",
            "test_candidate_import_upload_stage_falls_back_when_rust_stage_drifts_from_python_plan",
            "test_wipe_and_import_candidate_import_uses_rust_upload_stage_when_upload_entries_exist",
        ),
    }


def audit_docs(backend_rust_readme: str, verification_evidence: str) -> dict[str, bool]:
    readme_section = _normalize(_section(backend_rust_readme, "## Current execution addendum"))
    evidence_section = _normalize(
        _section(verification_evidence, "## Restore stage-and-swap parity proof-gate")
    )
    return {
        "readme_indexes_stage_swap_parity_nonclaim": _has_all(
            readme_section,
            "audit_backend_rust_restore_stage_swap_parity_truth.py",
            "restore stage-and-swap parity proof-gate",
            "stage_restore_upload_files",
            "restore/upload-stage",
            "restore/import-upload-stage",
            "_candidate_restore_upload_stage_or_false",
            "_candidate_import_upload_stage_or_false",
            "restore runtime execute response now echoes",
            "staged_upload_files",
            "replaced_existing_uploads",
            "stage_and_swap_parity_plan_ready=true",
            "stage_and_swap_parity_ready=false",
            "uploads_extraction_owner_transfer_ready=false",
            "not live uploads extraction owner transfer",
            "not restore runtime ownership handoff",
            "not storage/artifact ownership handoff",
            "not Python retirement",
        ),
        "verification_indexes_stage_swap_command_and_false_live_gates": _has_all(
            evidence_section,
            "python3 scripts/audit_backend_rust_restore_stage_swap_parity_truth.py --artifacts-dir .omx/artifacts/restore-stage-swap-parity-truth-audit",
            "restore_stage_swap_parity_truth_ready",
            "restore runtime execute response preserves",
            "staged_upload_files",
            "replaced_existing_uploads",
            "stage_and_swap_parity_plan_ready=true",
            "stage_and_swap_parity_ready=false",
            "uploads_extraction_owner_transfer_ready=false",
            "restore_runtime_handoff_ready=false",
            "storage_artifact_handoff_ready=false",
            "python_retirement_ready=false",
            "does **not** prove live uploads extraction owner transfer",
            "does **not** prove restore runtime ownership handoff",
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove Python retirement",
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


def restore_stage_swap_parity_current_summary_gates(
    restore_stage_swap_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not restore_stage_swap_summary:
        return {
            "restore_stage_swap_parity_current_ready": False,
            "stage_and_swap_parity_ready": False,
            "restore_import_identity_echo_ready": False,
            "python_fallback_visibility_ready": False,
            "restore_stage_swap_dependency_chain_ready": False,
            "restore_stage_swap_nonclaims_preserved": False,
        }

    parity_ready = _evidence_ref_ready(
        restore_stage_swap_summary.get("stage_and_swap_parity")
    )
    identity_ready = _evidence_ref_ready(
        restore_stage_swap_summary.get("restore_import_identity_echo")
    )
    fallback_visibility_ready = _evidence_ref_ready(
        restore_stage_swap_summary.get("python_fallback_visibility")
    )

    stop_line = restore_stage_swap_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("restore_stage_swap_parity_truth_ready") is True
        and stop_line.get("stage_and_swap_parity_plan_ready") is True
    )

    non_claims = " ".join(restore_stage_swap_summary.get("non_claims", []))
    nonclaims_preserved = (
        "It does not prove live uploads extraction owner transfer." in non_claims
        and "It does not prove restore runtime handoff." in non_claims
        and "It does not prove storage/artifact ownership handoff." in non_claims
        and "It does not prove Python retirement." in non_claims
    )
    current_ready = (
        parity_ready
        and identity_ready
        and fallback_visibility_ready
        and dependency_ready
        and nonclaims_preserved
    )

    return {
        "restore_stage_swap_parity_current_ready": current_ready,
        "stage_and_swap_parity_ready": parity_ready,
        "restore_import_identity_echo_ready": identity_ready,
        "python_fallback_visibility_ready": fallback_visibility_ready,
        "restore_stage_swap_dependency_chain_ready": dependency_ready,
        "restore_stage_swap_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    rust_restore_archive_rs: str,
    api_shell_app_rs: str,
    candidate_write_rs: str,
    python_backup_restore_service: str,
    python_rust_candidate_write: str,
    python_backup_restore_tests: str,
    python_rust_candidate_write_tests: str,
    backend_rust_readme: str,
    verification_evidence: str,
    restore_stage_swap_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    rust_helper = audit_rust_stage_swap_helper(rust_restore_archive_rs)
    rust_routes = audit_rust_upload_stage_routes(api_shell_app_rs)
    restore_runtime_effect_response = audit_restore_runtime_upload_effect_response(
        candidate_write_rs
    )
    python_guard = audit_python_upload_stage_guard(
        python_backup_restore_service=python_backup_restore_service,
        python_rust_candidate_write=python_rust_candidate_write,
    )
    tests = audit_tests(
        python_backup_restore_tests=python_backup_restore_tests,
        python_rust_candidate_write_tests=python_rust_candidate_write_tests,
    )
    docs = audit_docs(backend_rust_readme, verification_evidence)
    restore_stage_swap_current = restore_stage_swap_parity_current_summary_gates(
        restore_stage_swap_summary
    )

    stop_line = {
        "rust_stage_swap_helper_ready": all(rust_helper.values()),
        "rust_stage_swap_routes_ready": all(rust_routes.values()),
        "restore_runtime_upload_effect_response_ready": all(
            restore_runtime_effect_response.values()
        ),
        "python_stage_swap_guard_ready": all(python_guard.values()),
        "stage_swap_test_coverage_ready": all(tests.values()),
        "docs_index_ready": all(docs.values()),
    }
    stop_line["restore_stage_swap_parity_truth_ready"] = all(stop_line.values())

    return {
        "files": {
            "rust_restore_archive": display_path(RUST_RESTORE_ARCHIVE_RS),
            "api_shell_app": display_path(API_SHELL_APP_RS),
            "candidate_write": display_path(CANDIDATE_WRITE_RS),
            "python_backup_restore_service": display_path(PYTHON_BACKUP_RESTORE_SERVICE),
            "python_rust_candidate_write": display_path(PYTHON_RUST_CANDIDATE_WRITE),
            "python_backup_restore_tests": display_path(PYTHON_BACKUP_RESTORE_TESTS),
            "python_rust_candidate_write_tests": display_path(PYTHON_RUST_CANDIDATE_WRITE_TESTS),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "restore_stage_swap_parity_current_summary": display_path(
                RESTORE_STAGE_SWAP_PARITY_CURRENT_SUMMARY
            ),
        },
        "checks": {
            "rust_stage_swap_helper": rust_helper,
            "rust_stage_swap_routes": rust_routes,
            "restore_runtime_upload_effect_response": restore_runtime_effect_response,
            "python_stage_swap_guard": python_guard,
            "tests": tests,
            "docs": docs,
            "restore_stage_swap_current": restore_stage_swap_current,
        },
        "stop_line": stop_line,
        "restore_stage_swap_current": restore_stage_swap_current,
        "restore_stage_swap_gates": {
            "restore_stage_swap_parity_truth_ready": stop_line[
                "restore_stage_swap_parity_truth_ready"
            ],
            "stage_and_swap_parity_plan_ready": stop_line[
                "restore_stage_swap_parity_truth_ready"
            ],
            "stage_and_swap_parity_ready": restore_stage_swap_current[
                "stage_and_swap_parity_ready"
            ],
            "uploads_extraction_owner_transfer_ready": False,
            "rollback_after_rust_restore_effects_ready": False,
            "restore_runtime_handoff_ready": False,
            "storage_artifact_handoff_ready": False,
            "python_retirement_ready": False,
        },
        "conclusion": (
            "Restore stage-and-swap parity proof-gate is explicit and executable: Rust "
            "stage_restore_upload_files validates archive readability/data.json and upload entry "
            "safety before touching scratch or uploads directories, stages under canonical scratch "
            "roots, swaps through backup dirs with restore-on-failure behavior, and exposes restore "
            "plus import upload-stage candidate-write routes with user_id/filename echo. Python "
            "validates candidate response shape, identity, same staged file set, replacement flag, and "
            "staged-file visibility before skipping fallback upload extraction. This is plan/parity "
            "evidence only; live uploads extraction owner transfer, restore runtime handoff, "
            "storage/artifact handoff, and Python retirement remain false."
        ),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Audit restore stage-and-swap parity proof-gate truth without claiming live handoff."
    )
    parser.add_argument("--artifacts-dir", type=Path)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        rust_restore_archive_rs=_read(RUST_RESTORE_ARCHIVE_RS),
        api_shell_app_rs=_read(API_SHELL_APP_RS),
        candidate_write_rs=_read(CANDIDATE_WRITE_RS),
        python_backup_restore_service=_read(PYTHON_BACKUP_RESTORE_SERVICE),
        python_rust_candidate_write=_read(PYTHON_RUST_CANDIDATE_WRITE),
        python_backup_restore_tests=_read(PYTHON_BACKUP_RESTORE_TESTS),
        python_rust_candidate_write_tests=_read(PYTHON_RUST_CANDIDATE_WRITE_TESTS),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        restore_stage_swap_summary=_read_json_if_exists(
            RESTORE_STAGE_SWAP_PARITY_CURRENT_SUMMARY
        ),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    print(f"[restore-stage-swap-parity-truth] wrote {summary_path}")
    print(json.dumps(summary["stop_line"], indent=2, ensure_ascii=False))
    print(json.dumps(summary["restore_stage_swap_gates"], indent=2, ensure_ascii=False))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["restore_stage_swap_parity_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
