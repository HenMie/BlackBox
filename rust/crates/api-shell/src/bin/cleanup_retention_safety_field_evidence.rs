use std::env;
use std::fs;
use std::path::{Path, PathBuf};

use blackbox_api_shell::candidate_write::cleanup_retention_execute_response_from_report;
use blackbox_api_shell::{
    CleanupArtifactClass, CleanupCandidateFile, CleanupCandidatePlan, CleanupExecutionReport,
    CleanupSkipReason, cleanup_artifact_scope, execute_cleanup_candidate_plan,
    plan_cleanup_candidates_for_scope,
};
use serde::Serialize;
use serde_json::json;
use uuid::Uuid;

const STOP_LINE: &str = "This records Rust candidate cleanup-retention safety evidence only: it does not disable Python cleanup, does not prove old-cleaner disablement, does not prove cleanup/storage/artifact handoff, does not prove broad /api cutover, and does not prove Phase 5 decommission or Python retirement.";

#[derive(Debug, Serialize)]
struct EvidencePaths {
    scoped_removed_candidate: String,
    scoped_retained_candidate: String,
    outside_scope_candidate: String,
    other_user_candidate: String,
    ignored_non_archive: String,
    unscoped_candidate: String,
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
        "blackbox-cleanup-retention-safety-field-evidence-{}",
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

fn path_exists_no_follow(path: &Path) -> bool {
    fs::symlink_metadata(path).is_ok()
}

fn artifact_file_exists_no_follow(path: &Path) -> bool {
    fs::symlink_metadata(path).is_ok_and(|metadata| metadata.file_type().is_file())
}

fn main() -> Result<(), String> {
    let storage_root = parse_storage_root()?;
    if path_exists_no_follow(&storage_root) {
        fs::remove_dir_all(&storage_root)
            .map_err(|err| format!("remove existing {}: {err}", display_path(&storage_root)))?;
    }
    fs::create_dir_all(&storage_root)
        .map_err(|err| format!("create {}: {err}", display_path(&storage_root)))?;

    let user_id =
        Uuid::parse_str("00000000-0000-0000-0000-00000000cea7").map_err(|err| err.to_string())?;
    let other_user_id =
        Uuid::parse_str("00000000-0000-0000-0000-00000000cea8").map_err(|err| err.to_string())?;
    let scope = cleanup_artifact_scope(&storage_root, CleanupArtifactClass::Backup, user_id)
        .map_err(|err| err.to_string())?;
    let other_scope =
        cleanup_artifact_scope(&storage_root, CleanupArtifactClass::Backup, other_user_id)
            .map_err(|err| err.to_string())?;
    fs::create_dir_all(&scope.directory)
        .map_err(|err| format!("create {}: {err}", display_path(&scope.directory)))?;
    fs::create_dir_all(&other_scope.directory)
        .map_err(|err| format!("create {}: {err}", display_path(&other_scope.directory)))?;

    let scoped_removed = scope.directory.join("2026-04-01.tar.gz");
    let scoped_retained = scope.directory.join("2026-04-02.tar.gz");
    let ignored_non_archive = scope.directory.join("ignore.txt");
    let outside_dir = storage_root.join("outside-scope");
    let outside_scope_candidate = outside_dir.join("2026-04-00.tar.gz");
    let other_user_candidate = other_scope.directory.join("2026-04-01.tar.gz");
    let unscoped_dir = storage_root.join("unscoped-backups");
    let unscoped_candidate = unscoped_dir.join("2026-04-03.tar.gz");

    write_file(&scoped_removed, "old scoped backup\n")?;
    write_file(&scoped_retained, "new scoped backup\n")?;
    write_file(&ignored_non_archive, "ignore\n")?;
    write_file(&outside_scope_candidate, "outside user scope\n")?;
    write_file(&other_user_candidate, "other user backup\n")?;
    write_file(&unscoped_candidate, "unscoped backup must survive\n")?;

    let mut plan = plan_cleanup_candidates_for_scope(&scope, 1)
        .map_err(|err| format!("plan scoped cleanup candidates: {err}"))?;
    plan.removal_candidates.push(CleanupCandidateFile {
        filename: "2026-04-00.tar.gz".to_string(),
        path: outside_scope_candidate.clone(),
    });
    let report: CleanupExecutionReport = execute_cleanup_candidate_plan(plan)
        .map_err(|err| format!("execute scoped cleanup candidates: {err}"))?;
    let response = cleanup_retention_execute_response_from_report(report);

    let unscoped_report = execute_cleanup_candidate_plan(CleanupCandidatePlan {
        artifact_class: CleanupArtifactClass::Backup,
        directory: unscoped_dir.clone(),
        directory_exists: true,
        owner_user_id: None,
        keep: 0,
        retained_candidates: vec![],
        removal_candidates: vec![CleanupCandidateFile {
            filename: "2026-04-03.tar.gz".to_string(),
            path: unscoped_candidate.clone(),
        }],
        ignored_non_archive_count: 0,
    })
    .map_err(|err| format!("execute unscoped cleanup candidate guard: {err}"))?;
    let unscoped_missing_owner_scope_skip = unscoped_report
        .skipped_candidate_reasons
        .iter()
        .any(|skipped| skipped.reason == CleanupSkipReason::MissingOwnerScope);
    let unscoped_response = cleanup_retention_execute_response_from_report(unscoped_report);

    let removed_deleted = !path_exists_no_follow(&scoped_removed);
    let retained_preserved = artifact_file_exists_no_follow(&scoped_retained);
    let ignored_preserved = artifact_file_exists_no_follow(&ignored_non_archive);
    let outside_preserved = artifact_file_exists_no_follow(&outside_scope_candidate);
    let other_user_preserved = artifact_file_exists_no_follow(&other_user_candidate);
    let unscoped_preserved = artifact_file_exists_no_follow(&unscoped_candidate);
    let safety = &response.cleanup.safety;
    let ready = response.executed
        && response.removed_count == 1
        && response.skipped_count == 1
        && safety.removed_candidates_confined_to_scope
        && safety.owner_scope_enforced
        && safety.outside_scope_skip_count == 1
        && removed_deleted
        && retained_preserved
        && ignored_preserved
        && outside_preserved
        && other_user_preserved
        && unscoped_response.executed
        && unscoped_response.removed_count == 0
        && unscoped_response.skipped_count == 1
        && unscoped_missing_owner_scope_skip
        && unscoped_preserved;

    let summary = json!({
        "generated_by": "blackbox-api-shell cleanup_retention_safety_field_evidence",
        "storage_root": display_path(&storage_root),
        "user_id": user_id.to_string(),
        "other_user_id": other_user_id.to_string(),
        "artifact_class": "backup",
        "keep": 1,
        "seeded_paths": EvidencePaths {
            scoped_removed_candidate: display_path(&scoped_removed),
            scoped_retained_candidate: display_path(&scoped_retained),
            outside_scope_candidate: display_path(&outside_scope_candidate),
            other_user_candidate: display_path(&other_user_candidate),
            ignored_non_archive: display_path(&ignored_non_archive),
            unscoped_candidate: display_path(&unscoped_candidate),
        },
        "response": response.clone(),
        "unscoped_owner_scope_guard": {
            "response": unscoped_response.clone(),
            "candidate_preserved": unscoped_preserved,
            "missing_owner_scope_skip": unscoped_missing_owner_scope_skip,
            "stop_line": "Unscoped cleanup execution evidence must skip deletion with missing_owner_scope; this is guard evidence only and not cleanup authority transfer."
        },
        "checks": {
            "rust_cleanup_execution_ready": response.executed && response.removed_count == 1 && response.skipped_count == 1,
            "removed_candidates_confined_to_scope": safety.removed_candidates_confined_to_scope,
            "owner_scope_enforced": safety.owner_scope_enforced,
            "outside_scope_skip_count": safety.outside_scope_skip_count,
            "outside_scope_skip_count_positive": safety.outside_scope_skip_count == 1,
            "scoped_removed_candidate_deleted": removed_deleted,
            "scoped_retained_candidate_preserved": retained_preserved,
            "ignored_non_archive_preserved": ignored_preserved,
            "outside_scope_candidate_preserved": outside_preserved,
            "other_user_candidate_preserved": other_user_preserved,
            "unscoped_candidate_preserved": unscoped_preserved,
            "unscoped_missing_owner_scope_skip": unscoped_missing_owner_scope_skip,
            "stop_line_preserves_nonclaims": response.stop_line.contains("does not disable Python cleanup")
                && response.stop_line.contains("complete cleanup handoff")
                && response.stop_line.contains("retire Python"),
        },
        "stop_line": {
            "cleanup_retention_safety_field_evidence_ready": ready,
            "old_python_cleaner_disabled": false,
            "cleanup_handoff": false,
            "storage_artifact_handoff": false,
            "broad_api_cutover": false,
            "phase5_decommission": false,
            "python_retirement": false,
        },
        "non_claims": [
            "This records Rust candidate cleanup-retention safety evidence only.",
            "It does not disable Python cleanup.",
            "It does not prove old-cleaner disablement.",
            "It does not prove cleanup/storage/artifact handoff.",
            "It does not prove broad /api cutover.",
            "It does not prove Phase 5 decommission or Python retirement."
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

#[cfg(test)]
mod tests {
    use std::{env, fs};

    use uuid::Uuid;

    use super::{artifact_file_exists_no_follow, path_exists_no_follow};

    #[test]
    fn artifact_file_exists_no_follow_reports_regular_files_only() {
        let root = env::temp_dir().join(format!(
            "blackbox-cleanup-retention-field-evidence-file-{}",
            Uuid::new_v4()
        ));
        fs::create_dir_all(&root).expect("temp root should be creatable");
        let regular = root.join("2026-04-01.tar.gz");
        let directory = root.join("directory.tar.gz");
        fs::write(&regular, b"backup").expect("regular file should be writable");
        fs::create_dir_all(&directory).expect("directory-shaped artifact should be creatable");

        assert!(artifact_file_exists_no_follow(&regular));
        assert!(!artifact_file_exists_no_follow(&directory));
        assert!(!artifact_file_exists_no_follow(
            &root.join("missing.tar.gz")
        ));

        let _ = fs::remove_dir_all(root);
    }

    #[test]
    #[cfg(unix)]
    fn artifact_file_exists_no_follow_rejects_symlinked_file_evidence() {
        let root = env::temp_dir().join(format!(
            "blackbox-cleanup-retention-field-evidence-symlink-{}",
            Uuid::new_v4()
        ));
        let outside_root = env::temp_dir().join(format!(
            "blackbox-cleanup-retention-field-evidence-symlink-target-{}",
            Uuid::new_v4()
        ));
        fs::create_dir_all(&root).expect("temp root should be creatable");
        fs::create_dir_all(&outside_root).expect("outside root should be creatable");
        let outside_artifact = outside_root.join("2026-04-01.tar.gz");
        fs::write(&outside_artifact, b"outside backup")
            .expect("outside artifact should be writable");
        let symlink_artifact = root.join("2026-04-01.tar.gz");
        std::os::unix::fs::symlink(&outside_artifact, &symlink_artifact)
            .expect("artifact symlink should be creatable");

        assert!(path_exists_no_follow(&symlink_artifact));
        assert!(!artifact_file_exists_no_follow(&symlink_artifact));
        assert!(
            fs::symlink_metadata(&symlink_artifact)
                .expect("symlink metadata should remain")
                .file_type()
                .is_symlink(),
            "field evidence helper must not replace or follow symlinked artifact leaves"
        );
        assert!(outside_artifact.exists());

        let _ = fs::remove_dir_all(root);
        let _ = fs::remove_dir_all(outside_root);
    }
}
