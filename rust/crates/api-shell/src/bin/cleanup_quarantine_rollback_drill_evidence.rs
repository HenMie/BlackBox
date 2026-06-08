use std::env;
use std::fs;
use std::path::{Path, PathBuf};

use blackbox_api_shell::{
    CLEANUP_QUARANTINE_ROLLBACK_DRILL_STOP_LINE, CleanupArtifactClass, CleanupCandidateFile,
    CleanupCandidatePlan, CleanupSkipReason, cleanup_artifact_scope, cleanup_quarantine_directory,
    plan_cleanup_candidates_for_scope, quarantine_cleanup_candidate_plan,
    restore_quarantined_cleanup_candidates,
};
use serde::Serialize;
use serde_json::json;
use uuid::Uuid;

const STOP_LINE: &str = "This records Rust cleanup quarantine rollback-drill evidence only: it does not disable Python cleanup, does not prove old-cleaner disablement, does not prove cleanup/storage/artifact handoff, does not prove broad public /api cutover, and does not prove Phase 5 decommission or Python retirement.";

#[derive(Debug, Serialize)]
struct EvidencePaths {
    scoped_quarantined_candidate: String,
    scoped_retained_candidate: String,
    outside_scope_candidate: String,
    restore_conflict_candidate: String,
}

fn display_path(path: &Path) -> String {
    path.to_string_lossy().to_string()
}

fn parse_storage_root() -> Result<PathBuf, String> {
    let mut args = env::args().skip(1);
    while let Some(arg) = args.next() {
        if arg == "--storage-root" {
            let Some(value) = args.next() else {
                return Err("--storage-root requires a value".to_string());
            };
            return Ok(PathBuf::from(value));
        }
        if let Some(value) = arg.strip_prefix("--storage-root=") {
            return Ok(PathBuf::from(value));
        }
        return Err(format!("unsupported argument: {arg}"));
    }
    Ok(env::temp_dir().join(format!(
        "blackbox-cleanup-quarantine-rollback-drill-evidence-{}",
        Uuid::new_v4()
    )))
}

fn write_file(path: &Path, contents: &str) -> Result<(), String> {
    if let Some(parent) = path.parent() {
        fs::create_dir_all(parent)
            .map_err(|err| format!("create {}: {err}", display_path(parent)))?;
    }
    fs::write(path, contents).map_err(|err| format!("write {}: {err}", display_path(path)))
}

fn main() -> Result<(), String> {
    let storage_root = parse_storage_root()?;
    if storage_root.exists() {
        fs::remove_dir_all(&storage_root)
            .map_err(|err| format!("remove existing {}: {err}", display_path(&storage_root)))?;
    }
    fs::create_dir_all(&storage_root)
        .map_err(|err| format!("create {}: {err}", display_path(&storage_root)))?;

    let user_id =
        Uuid::parse_str("00000000-0000-0000-0000-00000000c1ea").map_err(|err| err.to_string())?;
    let other_user_id =
        Uuid::parse_str("00000000-0000-0000-0000-00000000c1eb").map_err(|err| err.to_string())?;
    let scope = cleanup_artifact_scope(&storage_root, CleanupArtifactClass::Backup, user_id)
        .map_err(|err| err.to_string())?;
    let other_scope =
        cleanup_artifact_scope(&storage_root, CleanupArtifactClass::Backup, other_user_id)
            .map_err(|err| err.to_string())?;
    fs::create_dir_all(&scope.directory)
        .map_err(|err| format!("create {}: {err}", display_path(&scope.directory)))?;
    fs::create_dir_all(&other_scope.directory)
        .map_err(|err| format!("create {}: {err}", display_path(&other_scope.directory)))?;

    let scoped_quarantined = scope.directory.join("2026-04-01.tar.gz");
    let scoped_retained = scope.directory.join("2026-04-02.tar.gz");
    let outside_scope_candidate = other_scope.directory.join("2026-04-01.tar.gz");
    let restore_conflict_candidate = scope.directory.join("2026-04-03.tar.gz");

    write_file(&scoped_quarantined, "old scoped backup\n")?;
    write_file(&scoped_retained, "new scoped backup\n")?;
    write_file(&outside_scope_candidate, "other user's backup\n")?;

    let mut plan = plan_cleanup_candidates_for_scope(&scope, 1)
        .map_err(|err| format!("plan scoped cleanup candidates: {err}"))?;
    plan.removal_candidates.push(CleanupCandidateFile {
        filename: "2026-04-01.tar.gz".to_string(),
        path: outside_scope_candidate.clone(),
    });
    let expected_quarantine_directory = cleanup_quarantine_directory(&plan)
        .ok_or_else(|| "expected scoped quarantine directory".to_string())?;
    let quarantine_report = quarantine_cleanup_candidate_plan(plan)
        .map_err(|err| format!("quarantine scoped cleanup candidates: {err}"))?;
    let quarantined_path = expected_quarantine_directory.join("2026-04-01.tar.gz");

    let quarantine_ready = quarantine_report.quarantined_candidates.len() == 1
        && quarantine_report
            .skipped_candidate_reasons
            .iter()
            .any(|skipped| {
                skipped.reason == CleanupSkipReason::OutsideDirectory
                    && skipped.candidate.path == outside_scope_candidate
            })
        && !scoped_quarantined.exists()
        && quarantined_path.exists()
        && scoped_retained.exists()
        && outside_scope_candidate.exists()
        && quarantine_report.stop_line == CLEANUP_QUARANTINE_ROLLBACK_DRILL_STOP_LINE;

    let restore_report = restore_quarantined_cleanup_candidates(&quarantine_report)
        .map_err(|err| format!("restore quarantined cleanup candidates: {err}"))?;
    let restore_ready = restore_report.rollback_drill_ready
        && restore_report.restored_candidates.len() == 1
        && restore_report.skipped_candidates.is_empty()
        && scoped_quarantined.exists()
        && !quarantined_path.exists()
        && restore_report.stop_line == CLEANUP_QUARANTINE_ROLLBACK_DRILL_STOP_LINE;

    write_file(&restore_conflict_candidate, "restore-conflict original\n")?;
    let conflict_report = quarantine_cleanup_candidate_plan(CleanupCandidatePlan {
        artifact_class: CleanupArtifactClass::Backup,
        directory: scope.directory.clone(),
        directory_exists: true,
        owner_user_id: Some(user_id),
        keep: 0,
        retained_candidates: vec![],
        removal_candidates: vec![CleanupCandidateFile {
            filename: "2026-04-03.tar.gz".to_string(),
            path: restore_conflict_candidate.clone(),
        }],
        ignored_non_archive_count: 0,
    })
    .map_err(|err| format!("quarantine conflict candidate: {err}"))?;
    let conflict_quarantined_path = expected_quarantine_directory.join("2026-04-03.tar.gz");
    write_file(
        &restore_conflict_candidate,
        "new conflicting restore target\n",
    )?;
    let conflict_restore_report = restore_quarantined_cleanup_candidates(&conflict_report)
        .map_err(|err| format!("restore conflict candidate: {err}"))?;
    let restore_conflict_guard_ready = !conflict_restore_report.rollback_drill_ready
        && conflict_restore_report.restored_candidates.is_empty()
        && conflict_restore_report
            .skipped_candidate_reasons
            .iter()
            .any(|skipped| skipped.reason == CleanupSkipReason::RestoreTargetExists)
        && restore_conflict_candidate.exists()
        && conflict_quarantined_path.exists();

    let ready = quarantine_ready && restore_ready && restore_conflict_guard_ready;
    let summary = json!({
        "generated_by": "blackbox-api-shell cleanup_quarantine_rollback_drill_evidence",
        "storage_root": display_path(&storage_root),
        "user_id": user_id.to_string(),
        "other_user_id": other_user_id.to_string(),
        "artifact_class": "backup",
        "keep": 1,
        "seeded_paths": EvidencePaths {
            scoped_quarantined_candidate: display_path(&scoped_quarantined),
            scoped_retained_candidate: display_path(&scoped_retained),
            outside_scope_candidate: display_path(&outside_scope_candidate),
            restore_conflict_candidate: display_path(&restore_conflict_candidate),
        },
        "quarantine_directory": display_path(&expected_quarantine_directory),
        "quarantine_report": quarantine_report,
        "restore_report": restore_report,
        "restore_conflict_guard": {
            "report": conflict_restore_report,
            "original_target_preserved": restore_conflict_candidate.exists(),
            "quarantine_copy_preserved": conflict_quarantined_path.exists(),
        },
        "checks": {
            "cleanup_quarantine_rollback_drill_ready": ready,
            "quarantine_ready": quarantine_ready,
            "restore_ready": restore_ready,
            "restore_conflict_guard_ready": restore_conflict_guard_ready,
            "outside_scope_candidate_preserved": outside_scope_candidate.exists(),
            "retained_candidate_preserved": scoped_retained.exists(),
            "stop_line_preserves_nonclaims": STOP_LINE.contains("does not disable Python cleanup")
                && STOP_LINE.contains("does not prove cleanup/storage/artifact handoff")
                && STOP_LINE.contains("does not prove broad public /api cutover")
                && STOP_LINE.contains("Python retirement"),
        },
        "cleanup_authority_current_patch_shape": {
            "rollback_discoverability": {
                "ready": ready,
                "evidence_ref": "<artifact-dir>/cleanup-quarantine-rollback-drill-summary.json",
                "quarantine_ready": quarantine_ready,
                "restore_ready": restore_ready,
                "restore_conflict_guard_ready": restore_conflict_guard_ready,
            },
            "old_python_cleaner_disabled": {
                "ready": false,
                "evidence_ref": "",
                "reason": "This runner only drills Rust quarantine/restore rollback safety and does not disable or remove the old Python cleanup path."
            }
        },
        "stop_line": {
            "cleanup_quarantine_rollback_drill_ready": ready,
            "old_python_cleaner_disabled": false,
            "cleanup_handoff": false,
            "storage_artifact_handoff": false,
            "broad_api_cutover": false,
            "phase5_decommission": false,
            "python_retirement": false,
        },
        "non_claims": [
            "This records Rust cleanup quarantine rollback-drill evidence only.",
            "It does not disable Python cleanup.",
            "It does not prove old-cleaner disablement.",
            "It does not prove cleanup/storage/artifact handoff.",
            "It does not prove broad public /api cutover.",
            "It does not prove Phase 5 decommission.",
            "It does not prove Python retirement."
        ],
        "stop_line_text": STOP_LINE,
    });

    println!(
        "{}",
        serde_json::to_string_pretty(&summary).map_err(|err| err.to_string())?
    );

    fs::remove_dir_all(&storage_root)
        .map_err(|err| format!("cleanup {}: {err}", display_path(&storage_root)))?;
    Ok(())
}
