#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
SETTINGS = REPO_ROOT / "backend/app/config.py"
BACKUP_SERVICE = REPO_ROOT / "backend/app/services/backup.py"
BACKUP_CATALOG = REPO_ROOT / "backend/app/services/backup_catalog.py"
BACKUP_SERVICE_TESTS = REPO_ROOT / "backend/tests/unit/services/test_backup_service.py"
STORAGE_MIGRATION_ADR = (
    REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
)
STORAGE_MIXED_DRILL = (
    REPO_ROOT / "docs/backend-rust/storage-mixed-old-new-artifact-drill-20260331.md"
)
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
PHASE5_BLOCKERS = (
    REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
)
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
RUST_CLEANUP_PLAN = REPO_ROOT / "rust/crates/api-shell/src/cleanup_plan.rs"
RUST_CANDIDATE_WRITE = REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
CLEANUP_HANDOFF_FEASIBILITY_READINESS_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/cleanup_handoff_feasibility_readiness.rs"
)
CLEANUP_HANDOFF_FEASIBILITY_READINESS_PROBE_RS = (
    REPO_ROOT
    / "rust/crates/api-shell/src/bin/cleanup_handoff_feasibility_readiness_probe.rs"
)
CLEANUP_HANDOFF_CURRENT_SUMMARY_PROBE_RS = (
    REPO_ROOT
    / "rust/crates/api-shell/src/bin/cleanup_handoff_current_summary_probe.rs"
)
CLEANUP_HANDOFF_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/cleanup-handoff-current/summary.json"
)

ARTIFACT_DOMAIN_ORDER = [
    "backup_artifact",
    "export_artifact",
    "restore_artifact",
    "upload_media_generated_image",
]


def now_utc_compact() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _artifact_summary_ref_ready(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    if (
        "\\" in value
        or not value.startswith(".omx/artifacts/")
        or not value.endswith("/summary.json")
    ):
        return False
    relative_ref = value.removeprefix(".omx/artifacts/")
    if not relative_ref:
        return False
    for segment in relative_ref.split("/"):
        if not segment or segment in {".", ".."}:
            return False
        if not all(
            ch.isascii() and (ch.isalnum() or ch in "-_.") for ch in segment
        ):
            return False
    return True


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
        / f"backend-rust-cleanup-handoff-feasibility-truth-{now_utc_compact()}"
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
    start = lines.index(heading) + 1
    end = len(lines)
    for idx in range(start, len(lines)):
        if lines[idx].startswith("## "):
            end = idx
            break
    return "\n".join(lines[start:end])


def required_cleanup_handoff_summary_fields() -> list[str]:
    return [
        "artifact_class_evidence",
        "old_cleanup_path_disabled_observations",
        "rollback_discoverability_after_real_handoff_ref",
        "external_storage_signoff_verdict_ref",
        "route_owner_manifest_storage_flip_ref",
        "storage_migration_adr_approval_ref",
        "non_claims",
        "stop_line",
    ]


def _artifact_cleanup_status_ready(status: Any) -> bool:
    if not isinstance(status, dict):
        return False
    return (
        status.get("rust_write_ready") is True
        and status.get("rust_discover_or_serve_ready") is True
        and status.get("old_owner_stop_writing_ready") is True
        and status.get("old_cleanup_path_disabled_ready") is True
        and status.get("no_duplicate_deletion_or_orphan_ready") is True
        and status.get("artifact_class_cleanup_handoff_ready") is True
        and isinstance(status.get("evidence_ref"), str)
        and bool(status.get("evidence_ref"))
    )


def cleanup_handoff_current_summary_gates(
    cleanup_handoff_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not cleanup_handoff_summary:
        return {
            "cleanup_handoff_current_evidence_ready": False,
            "all_artifact_classes_cleanup_handoff_ready": False,
            "old_cleanup_path_disabled_observations_ready": False,
            "rollback_discoverability_after_real_handoff_ready": False,
            "external_storage_signoff_verdict_ready": False,
            "route_owner_manifest_storage_flip_ready": False,
            "storage_migration_adr_approval_ready": False,
            "cleanup_handoff_nonclaims_preserved": False,
        }

    artifact_class_evidence = cleanup_handoff_summary.get("artifact_class_evidence", {})
    stop_line = cleanup_handoff_summary.get("stop_line", {})
    non_claims = " ".join(cleanup_handoff_summary.get("non_claims", []))
    all_artifacts_ready = (
        isinstance(artifact_class_evidence, dict)
        and all(
            _artifact_cleanup_status_ready(artifact_class_evidence.get(domain))
            for domain in ARTIFACT_DOMAIN_ORDER
        )
    )
    old_cleanup_observations = cleanup_handoff_summary.get(
        "old_cleanup_path_disabled_observations"
    )
    observed_old_cleanup_classes = (
        {
            observation.get("artifact_class")
            for observation in old_cleanup_observations
            if isinstance(observation, dict)
            and observation.get("old_cleanup_disabled") is True
            and isinstance(observation.get("artifact_class"), str)
        }
        if isinstance(old_cleanup_observations, list)
        else set()
    )
    old_cleanup_ready = (
        isinstance(old_cleanup_observations, list)
        and len(old_cleanup_observations) == len(ARTIFACT_DOMAIN_ORDER)
        and observed_old_cleanup_classes == set(ARTIFACT_DOMAIN_ORDER)
        and isinstance(stop_line, dict)
        and stop_line.get("old_cleanup_path_disabled_ready") is True
    )
    rollback_ready = (
        isinstance(
            cleanup_handoff_summary.get(
                "rollback_discoverability_after_real_handoff_ref"
            ),
            str,
        )
        and bool(
            cleanup_handoff_summary.get(
                "rollback_discoverability_after_real_handoff_ref"
            )
        )
        and isinstance(stop_line, dict)
        and stop_line.get("rollback_discoverability_after_real_handoff_ready") is True
    )
    signoff_ready = (
        isinstance(
            cleanup_handoff_summary.get("external_storage_signoff_verdict_ref"), str
        )
        and bool(cleanup_handoff_summary.get("external_storage_signoff_verdict_ref"))
        and isinstance(stop_line, dict)
        and stop_line.get("external_storage_signoff_verdict_ready") is True
    )
    manifest_ready = (
        isinstance(
            cleanup_handoff_summary.get("route_owner_manifest_storage_flip_ref"), str
        )
        and bool(cleanup_handoff_summary.get("route_owner_manifest_storage_flip_ref"))
        and _artifact_summary_ref_ready(
            cleanup_handoff_summary.get("route_owner_manifest_storage_flip_ref")
        )
        and isinstance(stop_line, dict)
        and stop_line.get("route_owner_manifest_storage_flip_ready") is True
    )
    adr_ready = (
        isinstance(
            cleanup_handoff_summary.get("storage_migration_adr_approval_ref"), str
        )
        and bool(cleanup_handoff_summary.get("storage_migration_adr_approval_ref"))
        and isinstance(stop_line, dict)
        and stop_line.get("storage_migration_adr_approval_ready") is True
    )
    nonclaims_preserved = (
        "It does not prove broad public /api cutover." in non_claims
        and "It does not prove restore/runtime scheduler handoff." in non_claims
        and "It does not prove storage/artifact handoff." in non_claims
        and "It does not prove Phase 5 completion." in non_claims
        and "It does not prove Python retirement." in non_claims
    )
    current_ready = (
        all(
            field in cleanup_handoff_summary
            for field in required_cleanup_handoff_summary_fields()
        )
        and all_artifacts_ready
        and old_cleanup_ready
        and rollback_ready
        and signoff_ready
        and manifest_ready
        and adr_ready
        and isinstance(stop_line, dict)
        and stop_line.get("cleanup_handoff_evidence_ready") is True
        and nonclaims_preserved
    )
    return {
        "cleanup_handoff_current_evidence_ready": current_ready,
        "all_artifact_classes_cleanup_handoff_ready": all_artifacts_ready,
        "old_cleanup_path_disabled_observations_ready": old_cleanup_ready,
        "rollback_discoverability_after_real_handoff_ready": rollback_ready,
        "external_storage_signoff_verdict_ready": signoff_ready,
        "route_owner_manifest_storage_flip_ready": manifest_ready,
        "storage_migration_adr_approval_ready": adr_ready,
        "cleanup_handoff_nonclaims_preserved": nonclaims_preserved,
    }


def audit_cleanup_handoff_current_summary_probe_source(source: str) -> dict[str, bool]:
    normalized = _normalize(source)
    return {
        "probe_materializes_typed_cleanup_handoff_current_summary": _has_all(
            normalized,
            "cleanup_handoff_current_summary_probe [--compact]",
            "CleanupHandoffCurrentSummary",
            "CleanupHandoffCurrentSummaryMaterializeRequest",
            "materialize_cleanup_artifact_class_prerequisite_matrix_from_requests",
            "materialize_cleanup_handoff_current_summary(",
            "fn materialize_probe_summary(",
            "fn materialize_probe_summary_json(",
            "serde_json::to_string_pretty(&summary)",
            "serde_json::to_string(&summary)",
        ),
        "probe_binds_required_artifact_classes_and_evidence_refs": _has_all(
            normalized,
            "const REQUIRED_ARTIFACT_CLASSES: [&str; 4] = [",
            '"backup_artifact"',
            '"export_artifact"',
            '"restore_artifact"',
            '"upload_media_generated_image"',
            "DEFAULT_EVIDENCE_PREFIX",
            "prerequisite_packet_request(",
            "rust_write_evidence_ref",
            "rust_discover_or_serve_evidence_ref",
            "old_owner_stop_writing_evidence_ref",
            "old_cleanup_disabled_evidence_ref",
            "no_duplicate_deletion_or_orphan_evidence_ref",
            "post_handoff_drill_evidence_ref",
        ),
        "probe_exposes_downstream_ref_options_without_claiming_live_handoff": _has_all(
            normalized,
            "--rollback-discoverability-ref",
            "--external-storage-signoff-ref",
            "--route-owner-manifest-storage-flip-ref",
            "--storage-migration-adr-approval-ref",
            "probe_materializes_blocked_summary_without_live_handoff_claims",
            "probe_marks_evidence_ready_only_when_all_refs_are_present",
            "!summary.stop_line.live_cleanup_handoff_ready",
            "!summary.stop_line.storage_artifact_handoff_ready",
            "!summary.stop_line.broad_api_cutover_ready",
            "!summary.stop_line.python_retirement_ready",
            "It does not prove live cleanup handoff.",
            "It does not prove Python retirement.",
            "does not execute cleanup",
        ),
        "probe_compact_json_round_trips_to_typed_summary": _has_all(
            normalized,
            "compact_probe_json_round_trips_to_current_summary",
            "options.compact = true",
            "let summary: blackbox_api_shell::CleanupHandoffCurrentSummary =",
            "serde_json::from_str(&json).expect(\"summary json should parse\")",
            "value[\"artifact_class_evidence\"][\"backup_artifact\"][\"rust_write_ready\"]",
            "value[\"stop_line\"][\"cleanup_handoff_evidence_ready\"]",
            "value[\"stop_line\"][\"live_cleanup_handoff_ready\"]",
            "value[\"stop_line\"][\"python_retirement_ready\"]",
        ),
        "probe_has_no_live_io_or_python_runtime_integration": (
            "redis::" not in source
            and "sqlx" not in source
            and "PgPool" not in source
            and "TaskIQ" not in source
            and "docker" not in source.lower()
        ),
    }


def audit_python_cleanup_sources(
    backup_service: str, backup_catalog: str, backup_service_tests: str
) -> dict[str, bool]:
    normalized_service = _normalize(backup_service)
    normalized_catalog = _normalize(backup_catalog)
    normalized_tests = _normalize(backup_service_tests)
    normalized_settings = _normalize(SETTINGS.read_text())
    return {
        "python_cleanup_paths_are_default_enabled_but_switchable": _has_all(
            normalized_settings,
            "PYTHON_STORAGE_CLEANUP_ENABLED: bool = True",
            "RUST_STORAGE_CLEANUP_OWNER_ENABLED: bool = False",
        )
        and _has_all(
            normalized_service,
            "cleanup_old_backups = _backup_catalog.cleanup_old_backups",
            "cleanup_old_exports = _backup_catalog.cleanup_old_exports",
            "def python_storage_cleanup_enabled() -> bool:",
            "return get_settings().PYTHON_STORAGE_CLEANUP_ENABLED",
            "def rust_storage_cleanup_owner_enabled() -> bool:",
            "settings.RUST_STORAGE_CLEANUP_OWNER_ENABLED",
            "settings.RUST_RUNTIME_MODE == \"candidate_write\"",
            "Skipping Python backup cleanup for user %s because Rust storage cleanup owner is enabled",
            "Skipping Python export cleanup for user %s because Rust storage cleanup owner is enabled",
            "def cleanup_old_backups_if_enabled(",
            "return cleanup_old_backups(user_id, keep=keep)",
            "def cleanup_old_exports_if_enabled(",
            "return cleanup_old_exports(user_id, keep=keep)",
            "cleaned = cleanup_old_backups_if_enabled(uid)",
            "cleaned = cleanup_old_backups_if_enabled(user.id)",
            "cleaned = cleanup_old_exports_if_enabled(uid)",
        )
        and _has_all(
            normalized_tests,
            "test_backup_user_task_storage_cleanup_disabled_preserves_success_without_cleaner",
            "test_legacy_cron_path_storage_cleanup_disabled_skips_old_cleaner",
            "test_export_user_task_storage_cleanup_disabled_preserves_success_without_cleaner",
            "test_rust_storage_cleanup_owner_enabled_in_candidate_write_mode",
            "test_cleanup_old_backups_if_enabled_calls_python_cleanup_when_candidate_write_owner_switch_is_off",
            "test_cleanup_old_backups_if_enabled_skips_when_rust_storage_cleanup_owner_is_enabled",
            "test_cleanup_old_exports_if_enabled_calls_python_cleanup_when_candidate_write_owner_switch_is_off",
            "test_cleanup_old_exports_if_enabled_skips_when_rust_storage_cleanup_owner_is_enabled",
            "mock_cleanup.assert_not_called()",
        )
        and _has_all(
            normalized_catalog,
            "def cleanup_old_backups(",
            "file_path.unlink()",
            "def cleanup_old_exports(",
            "file_path.unlink(missing_ok=True)",
        ),
    }


def audit_storage_adr(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "storage_adr_requires_missing_cleanup_primitives": _has_all(
            normalized,
            "**Cleanup handoff requires positive disablement of the old cleaner.** No dual cleanup window is allowed.",
            "`PYTHON_STORAGE_CLEANUP_ENABLED`",
            "`RUST_STORAGE_CLEANUP_OWNER_ENABLED`",
            "only skips the old Python backup/export cleaner when the Rust cleanup owner switch is explicitly enabled in `candidate_write` mode",
            "This is an owner-switch control surface and precondition scaffold only.",
            "the old cleanup path is disabled",
            "a rollback drill proves Python can resume listing and serving remaining files without duplicate deletion",
            "no orphaned visibility metadata points to a removed file",
            "keep cleanup authority excluded from any current sign-off until old-cleaner disablement and rollback discoverability proof are both recorded",
        ),
    }


def audit_storage_mixed_drill(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "mixed_drift_keeps_no_rust_cleanup_path": _has_all(
            normalized,
            "The drill does **not** enable any Rust cleanup path.",
            "Cleanup ownership remains Python-only",
            "This closes only the mixed old/new compatibility proof, not the cleanup disablement proof.",
            "cleanup owner is still Python",
        ),
    }


def audit_rust_cleanup_planner(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "rust_cleanup_planner_collects_candidates_without_deleting": _has_all(
            normalized,
            "pub fn plan_backup_cleanup_candidates",
            "pub fn plan_export_cleanup_candidates",
            "retained_candidates",
            "removal_candidates",
            "ignored_non_archive_count",
            "directory_exists",
        ),
        "rust_cleanup_retention_preview_is_prep_only": _has_all(
            normalized,
            "CLEANUP_RETENTION_PREVIEW_STOP_LINE",
            "pub struct CleanupCandidatePlanPreview",
            "pub fn preview_cleanup_candidate_plan",
            "preview_only: true",
            "does not delete files",
            "disable Python cleanup",
            "complete cleanup handoff",
            "retire Python",
            "preview_cleanup_candidate_plan_reports_counts_without_deleting",
        ),
        "rust_cleanup_execution_revalidates_candidate_before_delete": _has_all(
            normalized,
            "pub enum CleanupSkipReason",
            "pub struct CleanupSkippedCandidate",
            "skipped_candidate_reasons",
            "CleanupSkipReason::Missing",
            "CleanupSkipReason::NonRegularFile",
            "CleanupSkipReason::OutsideDirectory",
            "CleanupSkipReason::CandidatePathMismatch",
            "fn remove_cleanup_candidate_file_from_directory",
            "cleanup_candidate_parent_allowed(artifact_class, &canonical_directory, &canonical_parent)",
            "cleanup_candidate_name_allowed(artifact_class, owner_user_id, &candidate.filename)",
            "candidate.path.file_name().and_then(|name| name.to_str()) != Some(candidate.filename.as_str())",
            "execute_cleanup_candidate_plan_skips_forged_candidate_outside_directory",
            "execute_cleanup_candidate_plan_revalidates_candidate_filename_before_delete",
            "execute_cleanup_candidate_plan_reports_removed_and_skipped_candidates",
        ),
        "rust_cleanup_planner_covers_restore_stage_and_generated_image_candidates": _has_all(
            normalized,
            "CleanupArtifactClass::RestoreArtifact",
            "CleanupArtifactClass::UploadMediaGeneratedImage",
            "fn collect_restore_stage_candidates",
            "fn collect_generated_image_candidates_recursive",
            "fn remove_cleanup_candidate_directory_with_reason",
            "is_restore_stage_candidate(filename, owner_user_id)",
            "is_generated_image_candidate(filename)",
            "restore_cleanup_plan_targets_only_user_scoped_stage_directories_without_deleting",
            "generated_image_cleanup_plan_recurses_user_uploads_without_touching_plain_uploads",
            "execute_cleanup_candidate_plan_removes_restore_directories_and_generated_images_with_revalidation",
        ),
        "rust_cleanup_candidate_selection_requires_class_specific_archive_shapes": _has_all(
            normalized,
            "fn is_archive_cleanup_candidate(artifact_class: CleanupArtifactClass, filename: &str) -> bool",
            "CleanupArtifactClass::Backup => is_backup_archive_candidate(filename)",
            "CleanupArtifactClass::Export => is_export_archive_candidate(filename)",
            "fn is_backup_archive_candidate(filename: &str) -> bool",
            'date.len() == "YYYY-MM-DD".len()',
            'NaiveDate::parse_from_str(date, "%Y-%m-%d").is_ok()',
            "fn is_export_archive_candidate(filename: &str) -> bool",
            "Uuid::parse_str(job_id).is_ok_and",
            "manual-copy.tar.gz",
            "2026-02-30.tar.gz",
            "manual-export.tar.gz",
            "00000000-0000-0000-0000-000000000001-copy.tar.gz",
            "export_cleanup_plan_identifies_oldest_job_archives_without_deleting",
            "partial-backup.gz",
            "partial-export.gz",
        ),
    }


def audit_rust_candidate_writer_cleanup(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "rust_candidate_writer_exposes_cleanup_retention_preview_prep_only": _has_all(
            normalized,
            "CANDIDATE_CLEANUP_RETENTION_PREVIEW_ROUTE",
            '"/_internal/candidate-write/cleanup/retention-preview"',
            "pub struct CandidateCleanupRetentionPreviewRequest",
            "CandidateCleanupRetentionPreviewResponse",
            "pub fn preview_cleanup_retention",
            "cleanup_retention_keep",
            "plan_cleanup_candidates_for_scope(&scope, keep)?",
            "preview_cleanup_candidate_plan(plan)",
        ),
        "rust_candidate_writer_exposes_candidate_write_gated_cleanup_execute_prep_only": _has_all(
            normalized,
            "CANDIDATE_CLEANUP_RETENTION_EXECUTE_ROUTE",
            '"/_internal/candidate-write/cleanup/retention-execute"',
            "CANDIDATE_CLEANUP_RETENTION_EXECUTE_STOP_LINE",
            "pub struct CandidateCleanupRetentionExecuteRequest",
            "CandidateCleanupRetentionExecuteResponse",
            "pub fn execute_cleanup_retention",
            'forbid_production_write("cleanup retention execute primitive")',
            "execute_cleanup_candidate_plan(plan)?",
            "does not disable Python cleanup",
            "complete cleanup handoff",
            "retire Python",
        ),
        "rust_candidate_writer_executes_retention_cleanup_for_supported_artifact_classes": _has_all(
            normalized,
            "pub struct CandidateCleanupExecutionSummary",
            "pub struct CandidateCleanupSkippedArtifact",
            "pub struct CandidateCleanupSafetyObservation",
            "cleanup_safety_observation(",
            "duplicate_deletion_observed",
            "visibility_orphan_observed",
            "removed_candidate_paths_unique",
            "orphan_metadata_check_status",
            "not_checked_metadata_visibility_not_proven",
            "does not prove DB metadata orphan absence",
            "cleanup_execution_summary(",
            "cleanup_summary_json(&cleanup)?",
            "cleaned_backups\": cleanup.removed_count",
            "cleaned_exports\": cleanup.removed_count",
            "cleanup: Some(cleanup)",
            "async fn cleanup_old_backups_for_user(",
            "async fn cleanup_old_exports_for_user(",
            "cleanup_artifact_scope(storage_root, CleanupArtifactClass::Backup, user_id)",
            "cleanup_artifact_scope(storage_root, CleanupArtifactClass::Export, user_id)",
            "CleanupArtifactClass::RestoreArtifact => 1",
            "CleanupArtifactClass::UploadMediaGeneratedImage => 100",
            "plan_cleanup_candidates_for_scope(&scope, KEEP)?",
            "execute_cleanup_candidate_plan(plan)?",
            "cleanup_execution_summary_preserves_skip_reason_labels_for_worker_results",
            "cleanup_execution_summary_flags_duplicate_removed_paths_without_orphan_overclaim",
            "cleanup_old_backups_removes_oldest_archives_beyond_keep_limit",
            "cleanup_old_exports_removes_oldest_archives_beyond_keep_limit",
            "partial-backup.gz",
            "partial-export.gz",
        ),
    }


def audit_route_owner_manifest(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "route_owner_manifest_keeps_storage_owner_python": _has_all(
            normalized,
            "storage/artifact owner = Python",
            "`/api/v1/data` export trigger + download",
            "Rust-owned route-family (exact POST /export and download GET -> Rust; no mounted Python export public ingress rollback target)",
            "Python storage/archive residuals remain below ingress",
            "archive discoverability and storage owner chain remain Python-owned until later handoff",
            "`/api/v1/data` backup trigger (`POST /backup`)",
            "Rust-owned exact backup trigger public ingress; retention/cleanup/storage owner chain remains pending below the ingress boundary",
            "`/api/v1/data` restore trigger (`POST /restore`)",
            "Rust-owned exact restore trigger ingress; restore executor and import closeout remain Python-owned below ingress",
            "`/api/v1/data` import trigger (`POST /import`)",
            "Python for broad backup/export/restore artifacts and cleanup authority",
            "Rust owns only the exact import upload temp archive consumption/staging side effects for this route",
            "`/api/v1/data` restore/import runtime closeout residuals",
            "storage/artifact cleanup remain unmigrated below exact Rust public ingress exceptions",
            "`/api/v1/media` media/image pipeline",
            "Rust route-scoped user media only; broad storage/artifact ownership handoff remains Python/pending",
            "storage/artifact ownership remains Python until storage ADR approval",
        ),
    }


def audit_phase5_blockers(content: str) -> dict[str, bool]:
    truthful_statement = _normalize(_section(content, "## Truthful current statement"))
    return {
        "phase5_blockers_record_cleanup_handoff_runner_missing": _has_all(
            truthful_statement,
            "Rust cleanup candidate collection now narrows backup cleanup to `YYYY-MM-DD.tar.gz` archives and export cleanup to `{job_id}.tar.gz` UUID archives",
            "restore staging scratch dirs plus generated-image upload candidates",
            "Rust candidate backup/export/restore-stage/generated-image retention execution remains candidate_write-gated prep.",
            "`RUST_STORAGE_CLEANUP_OWNER_ENABLED` with default `False` as a standalone cleanup owner",
            "only skips the old Python backup/export cleaner",
            "No cleanup-handoff runner is",
            "optional Rust cleanup-owner candidate scaffold remains preparation-only context rather than live docker inspect evidence",
            "optional resolved compose storage visibility",
            "scaffold-only compose shape",
            "preparation-only context rather than live docker inspect evidence or owner-switch proof",
            "`backend/app/config.py` still exposes `PYTHON_STORAGE_CLEANUP_ENABLED` with",
            "default `True`",
            "cleanup_old_backups_if_enabled(...)",
            "cleanup_old_exports_if_enabled(...)",
            "`storage-mixed-old-new-artifact-drill-20260331.md` still says it does **not** enable any Rust cleanup path",
            "Those Rust cleanup primitives are preparation-only and are not old-cleaner disablement proof or cleanup-handoff completion.",
            "`route-owner-manifest-v0.md` still keeps storage/artifact owner = Python",
            "That default-enabled scaffold is not old-cleaner disablement proof or cleanup-handoff completion.",
            "plus Rust dangerous-extension / allowed MIME-prefix rechecks plus checksum/content SHA-256 guard plus paired PNG/JPEG/GIF/WebP dimension metadata consistency guard plus common image/pdf/video/audio byte-signature mismatch guard",
            "generated-image rollback visibility prepare evidence as prep-only delete-request materialization",
            "No truthful live cleanup-handoff proof runner can be claimed yet.",
        ),
    }


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    return {
        "indexes_cleanup_handoff_feasibility_audit": _has_all(
            execution_addendum,
            "`audit_backend_rust_cleanup_handoff_feasibility_truth.py`",
            "`backend/app/config.py`",
            "`backend/app/services/backup.py`",
            "`backend/app/services/backup_catalog.py`",
            "`rust/crates/api-shell/src/cleanup_plan.rs`",
            "`rust/crates/api-shell/src/candidate_write.rs`",
            "`cleanup_handoff_feasibility_readiness.rs`",
            "`cleanup_handoff_feasibility_readiness_probe.rs`",
            "`cleanup_handoff_current_summary_probe.rs`",
            "cleanup_handoff_feasibility_rust_readiness_ready=true",
            "cleanup handoff current summary probe materializes typed prerequisite evidence",
            "compact JSON",
            "does not prove live cleanup handoff",
            "`storage-migration-adr-template.md`",
            "`storage-mixed-old-new-artifact-drill-20260331.md`",
            "`route-owner-manifest-v0.md`",
            "`phase5-decommission-blockers-20260329.md`",
            "operator-controlled `PYTHON_STORAGE_CLEANUP_ENABLED` scaffold still",
            "`RUST_STORAGE_CLEANUP_OWNER_ENABLED` now",
            "standalone cleanup owner switch",
            "Python cleanup only stops when that Rust-owner switch is enabled in",
            "Rust cleanup candidate collection now narrows backup cleanup to `YYYY-MM-DD.tar.gz` archives and export cleanup to `{job_id}.tar.gz` UUID archives",
            "Rust candidate backup/export/restore-stage/generated-image",
            "per-cleanup executable safety observations",
            "does not prove DB metadata orphan absence",
            "no cleanup-handoff",
            "optional Rust cleanup-owner candidate scaffold remains preparation-only context rather than live docker inspect evidence",
            "optional resolved compose storage visibility remains scaffold-only compose shape rather than live docker inspect evidence",
            "no truthful live cleanup-handoff proof runner",
        ),
        "keeps_cleanup_handoff_feasibility_nonclaims_explicit": _has_all(
            normalized,
            "The cleanup-handoff feasibility truth audit is **not** cleanup-handoff / old-cleaner-disablement proof completion",
            "**not** storage/artifact ownership handoff",
            "**not** broad `/api` cutover",
            "**not** Phase 5 decommission",
            "**not** Python retirement",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(content, "## Cleanup-handoff feasibility truth audit")
    normalized = _normalize(section)
    return {
        "indexes_cleanup_handoff_feasibility_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_cleanup_handoff_feasibility_truth.py --artifacts-dir .omx/artifacts/cleanup-handoff-feasibility-truth-audit",
            "backend/app/config.py",
            "backend/app/services/backup.py",
            "backend/app/services/backup_catalog.py",
            "rust/crates/api-shell/src/cleanup_plan.rs",
            "rust/crates/api-shell/src/candidate_write.rs",
            "cleanup_handoff_feasibility_rust_readiness_ready=true",
            "rust/crates/api-shell/src/cleanup_handoff_feasibility_readiness.rs",
            "rust/crates/api-shell/src/bin/cleanup_handoff_feasibility_readiness_probe.rs",
            "rust/crates/api-shell/src/bin/cleanup_handoff_current_summary_probe.rs",
            "cleanup handoff current summary probe materializes typed prerequisite evidence",
            "compact JSON",
            "does not prove live cleanup handoff",
            "storage-migration-adr-template.md",
            "storage-mixed-old-new-artifact-drill-20260331.md",
            "route-owner-manifest-v0.md",
            "phase5-decommission-blockers-20260329.md",
            "`PYTHON_STORAGE_CLEANUP_ENABLED` scaffold with default `True`",
            "`RUST_STORAGE_CLEANUP_OWNER_ENABLED` cleanup owner switch with default `False`",
            "Python cleanup only stops when that Rust-owner switch is",
            "Rust cleanup candidate collection now narrows backup cleanup to `YYYY-MM-DD.tar.gz` archives",
            "export cleanup to `{job_id}.tar.gz` UUID archives, restore staging scratch dirs, and",
            "generated-image upload candidates",
            "Rust candidate backup/export/restore-stage/generated-image",
            "retention execution is",
            "candidate_write-gated prep",
            "per-cleanup executable safety observations",
            "does not prove DB metadata orphan absence",
            "still no cleanup-handoff runner",
            "optional Rust cleanup-owner candidate scaffold remains preparation-only context rather than live docker inspect evidence",
            "optional resolved compose storage visibility remains scaffold-only compose shape rather than live docker inspect evidence",
            "no truthful live cleanup-handoff proof runner can be claimed yet.",
        ),
        "keeps_cleanup_handoff_feasibility_nonclaims_explicit": _has_all(
            section,
            "records cleanup handoff current summary probe serialization",
            "does **not** prove live cleanup handoff",
            "does **not** prove cleanup-handoff / old-cleaner-disablement proof completion",
            "does **not** prove cleanup-handoff owner path",
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove broad public `/api` cutover",
            "does **not** prove Phase 5 decommission",
            "does **not** prove Python retirement",
        ),
    }


def cleanup_handoff_feasibility_readiness_gates(
    *,
    cleanup_handoff_feasibility_readiness_rs: str,
    cleanup_handoff_feasibility_readiness_probe_rs: str,
) -> dict[str, Any]:
    readiness_source = _normalize(cleanup_handoff_feasibility_readiness_rs)
    probe_source = _normalize(cleanup_handoff_feasibility_readiness_probe_rs)

    materializer_shape_ready = _has_all(
        readiness_source,
        "CLEANUP_HANDOFF_FEASIBILITY_READINESS_STOP_LINE",
        "CleanupHandoffFeasibilityTruthPacket",
        "CleanupHandoffCurrentFeasibilityState",
        "CleanupHandoffFeasibilityReadinessMaterializeRequest",
        "CleanupHandoffFeasibilityReadinessChecks",
        "CleanupHandoffFeasibilityReadinessStopLine",
        "CleanupHandoffFeasibilityReadinessSummary",
        "materialize_cleanup_handoff_feasibility_readiness_summary",
        "current_cleanup_handoff_feasibility_truth_packet",
        "current_cleanup_handoff_blocked_state",
        "cleanup_handoff_feasibility_required_fields",
        "cleanup_handoff_feasibility_non_claims",
    )
    feasibility_packet_fields_ready = _has_all(
        readiness_source,
        "rust_cleanup_planner_ready",
        "rust_candidate_writer_cleanup_ready",
        "python_cleanup_sources_ready",
        "storage_migration_adr_ready",
        "storage_mixed_drift_ready",
        "route_owner_manifest_ready",
        "phase5_blockers_ready",
        "readme_ready",
        "verification_evidence_ready",
        "cleanup_handoff_feasibility_truth_ready",
    )
    refs_bound_ready = _has_all(
        readiness_source,
        "cleanup_handoff_feasibility_audit_ref",
        "rust_cleanup_planner_ref",
        "rust_candidate_writer_cleanup_ref",
        "python_cleanup_sources_ref",
        "storage_migration_adr_ref",
        "storage_mixed_drill_ref",
        "route_owner_manifest_ref",
        "phase5_blockers_ref",
        "verification_evidence_ref",
        "has_evidence(&request.cleanup_handoff_feasibility_audit_ref)",
        "has_evidence(&request.rust_cleanup_planner_ref)",
        "has_evidence(&request.rust_candidate_writer_cleanup_ref)",
    )
    blocked_state_ready = _has_all(
        readiness_source,
        "cleanup_handoff_current_state_bound",
        "cleanup_handoff_still_blocked",
        "!state.cleanup_handoff_current_evidence_ready",
        "!state.all_artifact_classes_cleanup_handoff_ready",
        "!state.old_cleanup_path_disabled_observations_ready",
        "!state.rollback_discoverability_after_real_handoff_ready",
        "!state.external_storage_signoff_verdict_ready",
        "!state.route_owner_manifest_storage_flip_ready",
        "!state.storage_migration_adr_approval_ready",
        "!state.cleanup_handoff_nonclaims_preserved",
        "state.is_none() || cleanup_handoff_current_state_bound(state)",
    )
    false_handoff_gates_preserved = _has_all(
        readiness_source,
        "cleanup_handoff_current_evidence_ready: false",
        "old_python_cleanup_disabled_ready: false",
        "cleanup_authority_handoff_ready: false",
        "storage_artifact_handoff_ready: false",
        "route_owner_manifest_storage_flip_ready: false",
        "external_storage_signoff_verdict_ready: false",
        "rollback_discoverability_after_real_handoff_ready: false",
        "broad_public_api_cutover_ready: false",
        "phase5_decommission_ready: false",
        "python_retirement_ready: false",
    )
    nonclaims_preserved = _has_all(
        readiness_source,
        "Cleanup handoff feasibility readiness is Rust materialized feasibility-only evidence",
        "It does not prove cleanup-handoff completion.",
        "It does not prove old Python cleaner disablement completion.",
        "It does not prove storage/artifact ownership handoff.",
        "It does not prove route-owner manifest storage flip.",
        "It does not prove broad public /api cutover.",
        "It does not prove Phase 5 decommission.",
        "It does not prove Python retirement.",
    )
    probe_ready = _has_all(
        probe_source,
        "cleanup_handoff_feasibility_readiness_probe",
        "--bind-refs",
        "--bind-blocked-state",
        "probe_materializes_unbound_feasibility_without_handoff_claims",
        "bound_refs_and_blocked_state_make_packet_ready_but_keep_handoff_false",
        "compact_probe_json_round_trips_and_preserves_false_gates",
        "cleanup_handoff_feasibility_readiness",
        "cleanup_handoff_feasibility_packet_ready",
        "cleanup_authority_handoff_ready",
        "storage_artifact_handoff_ready",
        "broad_public_api_cutover_ready",
        "phase5_decommission_ready",
        "python_retirement_ready",
    )
    readiness_ready = (
        materializer_shape_ready
        and feasibility_packet_fields_ready
        and refs_bound_ready
        and blocked_state_ready
        and false_handoff_gates_preserved
        and nonclaims_preserved
        and probe_ready
    )

    return {
        "cleanup_handoff_feasibility_rust_readiness_ready": readiness_ready,
        "materializer_shape_ready": materializer_shape_ready,
        "feasibility_packet_fields_ready": feasibility_packet_fields_ready,
        "refs_bound_ready": refs_bound_ready,
        "blocked_state_ready": blocked_state_ready,
        "false_handoff_gates_preserved": false_handoff_gates_preserved,
        "nonclaims_preserved": nonclaims_preserved,
        "probe_ready": probe_ready,
        "readiness_ref": display_path(CLEANUP_HANDOFF_FEASIBILITY_READINESS_RS),
        "probe_ref": display_path(CLEANUP_HANDOFF_FEASIBILITY_READINESS_PROBE_RS),
        "cleanup_authority_handoff_ready": False,
        "old_python_cleanup_disabled_ready": False,
        "storage_artifact_handoff_ready": False,
        "route_owner_manifest_storage_flip_ready": False,
        "external_storage_signoff_verdict_ready": False,
        "rollback_discoverability_after_real_handoff_ready": False,
        "broad_public_api_cutover_ready": False,
        "phase5_decommission_ready": False,
        "python_retirement_ready": False,
        "non_claim": (
            "Cleanup-handoff feasibility Rust readiness is feasibility-only "
            "evidence; it does not prove cleanup handoff, old Python cleaner "
            "disablement, storage/artifact handoff, route-owner manifest "
            "storage flip, external signoff, rollback after real handoff, "
            "broad /api cutover, Phase 5 decommission, or Python retirement."
        ),
    }


def build_summary(
    *,
    backup_service: str,
    backup_catalog: str,
    backup_service_tests: str,
    storage_migration_adr: str,
    storage_mixed_drill: str,
    route_owner_manifest: str,
    phase5_blockers: str,
    backend_rust_readme: str,
    verification_evidence: str,
    rust_cleanup_planner: str,
    rust_candidate_write: str,
    cleanup_handoff_feasibility_readiness_rs: str,
    cleanup_handoff_feasibility_readiness_probe_rs: str,
    cleanup_handoff_current_summary_probe_rs: str,
    cleanup_handoff_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    rust_planner = audit_rust_cleanup_planner(rust_cleanup_planner)
    rust_candidate_writer = audit_rust_candidate_writer_cleanup(rust_candidate_write)
    python_sources = audit_python_cleanup_sources(
        backup_service, backup_catalog, backup_service_tests
    )
    storage_adr = audit_storage_adr(storage_migration_adr)
    mixed_drill = audit_storage_mixed_drill(storage_mixed_drill)
    manifest = audit_route_owner_manifest(route_owner_manifest)
    blockers = audit_phase5_blockers(phase5_blockers)
    readme = audit_readme(backend_rust_readme)
    verification = audit_verification_evidence(verification_evidence)
    cleanup_handoff_current = cleanup_handoff_current_summary_gates(
        cleanup_handoff_summary
    )
    cleanup_handoff_current_summary_probe = (
        audit_cleanup_handoff_current_summary_probe_source(
            cleanup_handoff_current_summary_probe_rs
        )
    )
    cleanup_handoff_feasibility_rust_readiness = (
        cleanup_handoff_feasibility_readiness_gates(
            cleanup_handoff_feasibility_readiness_rs=cleanup_handoff_feasibility_readiness_rs,
            cleanup_handoff_feasibility_readiness_probe_rs=cleanup_handoff_feasibility_readiness_probe_rs,
        )
    )

    stop_line = {
        "rust_cleanup_planner_ready": all(rust_planner.values()),
        "rust_candidate_writer_cleanup_ready": all(rust_candidate_writer.values()),
        "python_cleanup_sources_ready": all(python_sources.values()),
        "storage_migration_adr_ready": all(storage_adr.values()),
        "storage_mixed_drift_ready": all(mixed_drill.values()),
        "route_owner_manifest_ready": all(manifest.values()),
        "phase5_blockers_ready": all(blockers.values()),
        "readme_ready": all(readme.values()),
        "verification_evidence_ready": all(verification.values()),
        "cleanup_handoff_current_summary_probe_ready": all(
            cleanup_handoff_current_summary_probe.values()
        ),
        "cleanup_handoff_feasibility_rust_readiness_ready": (
            cleanup_handoff_feasibility_rust_readiness[
                "cleanup_handoff_feasibility_rust_readiness_ready"
            ]
        ),
    }
    stop_line["cleanup_handoff_feasibility_truth_ready"] = all(stop_line.values())

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "cleanup_handoff_feasibility_truth_ready" and not ok
    ]
    if stop_line["cleanup_handoff_feasibility_truth_ready"]:
        conclusion = (
            "Cleanup-handoff feasibility truth is now explicit and executable across "
            "the Python cleanup call sites, storage ADR, mixed old/new storage drill, "
            "route-owner manifest, Phase 5 blocker matrix, README index, and verification map. "
            "The repo still lacks a truthful live cleanup-handoff proof runner because "
            "Rust cleanup candidate collection now narrows backup cleanup to dated backup archives "
            "and export cleanup to job-id export archives while candidate backup/export workers can execute retention cleanup. "
            "Python old-cleaner stop-writing now has a standalone default-off Rust cleanup owner "
            "switch that only suppresses Python backup/export cleanup in candidate_write mode, "
            "but the repo still lacks a live cleanup-handoff runner and real rollback/sign-off evidence."
        )
    else:
        conclusion = (
            "Cleanup-handoff feasibility truth still drifts across repo-facing artifacts: "
            + ", ".join(failing_checks)
            + "."
        )

    return {
        "files": {
            "settings": display_path(SETTINGS),
            "backup_service": display_path(BACKUP_SERVICE),
            "backup_catalog": display_path(BACKUP_CATALOG),
            "backup_service_tests": display_path(BACKUP_SERVICE_TESTS),
            "storage_migration_adr": display_path(STORAGE_MIGRATION_ADR),
            "storage_mixed_drill": display_path(STORAGE_MIXED_DRILL),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "phase5_blockers": display_path(PHASE5_BLOCKERS),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "rust_cleanup_planner": display_path(RUST_CLEANUP_PLAN),
            "rust_candidate_write": display_path(RUST_CANDIDATE_WRITE),
            "cleanup_handoff_feasibility_readiness_rs": display_path(
                CLEANUP_HANDOFF_FEASIBILITY_READINESS_RS
            ),
            "cleanup_handoff_feasibility_readiness_probe_rs": display_path(
                CLEANUP_HANDOFF_FEASIBILITY_READINESS_PROBE_RS
            ),
            "cleanup_handoff_current_summary_probe_rs": display_path(
                CLEANUP_HANDOFF_CURRENT_SUMMARY_PROBE_RS
            ),
            "cleanup_handoff_current_summary": display_path(
                CLEANUP_HANDOFF_CURRENT_SUMMARY
            ),
        },
        "checks": {
            "rust_cleanup_planner": rust_planner,
            "rust_candidate_write": rust_candidate_writer,
            "backup_service": python_sources,
            "storage_migration_adr": storage_adr,
            "storage_mixed_drill": mixed_drill,
            "route_owner_manifest": manifest,
            "phase5_blockers": blockers,
            "backend_rust_readme": readme,
            "verification_evidence": verification,
            "cleanup_handoff_current": cleanup_handoff_current,
            "cleanup_handoff_current_summary_probe": cleanup_handoff_current_summary_probe,
            "cleanup_handoff_feasibility_rust_readiness": (
                cleanup_handoff_feasibility_rust_readiness
            ),
        },
        "cleanup_handoff_current": cleanup_handoff_current,
        "cleanup_handoff_feasibility_rust_readiness": (
            cleanup_handoff_feasibility_rust_readiness
        ),
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether cleanup-handoff feasibility truth stays explicit and "
            "non-overclaiming across repo-facing artifacts."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        backup_service=_read(BACKUP_SERVICE),
        backup_catalog=_read(BACKUP_CATALOG),
        backup_service_tests=_read(BACKUP_SERVICE_TESTS),
        storage_migration_adr=_read(STORAGE_MIGRATION_ADR),
        storage_mixed_drill=_read(STORAGE_MIXED_DRILL),
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
        phase5_blockers=_read(PHASE5_BLOCKERS),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        rust_cleanup_planner=_read(RUST_CLEANUP_PLAN),
        rust_candidate_write=_read(RUST_CANDIDATE_WRITE),
        cleanup_handoff_feasibility_readiness_rs=_read(
            CLEANUP_HANDOFF_FEASIBILITY_READINESS_RS
        ),
        cleanup_handoff_feasibility_readiness_probe_rs=_read(
            CLEANUP_HANDOFF_FEASIBILITY_READINESS_PROBE_RS
        ),
        cleanup_handoff_current_summary_probe_rs=_read(
            CLEANUP_HANDOFF_CURRENT_SUMMARY_PROBE_RS
        ),
        cleanup_handoff_summary=_read_json_if_exists(CLEANUP_HANDOFF_CURRENT_SUMMARY),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[cleanup-handoff-feasibility-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["cleanup_handoff_feasibility_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
