use std::fs;
use std::io;
use std::path::{Component, Path, PathBuf};
use std::time::SystemTime;

use serde::{Deserialize, Serialize};
use uuid::Uuid;

pub const CLEANUP_RETENTION_PREVIEW_STOP_LINE: &str = "Rust cleanup retention preview is non-mutating Phase 3 prep only: it enumerates scoped backup/export .tar.gz retention candidates with owner attribution and does not delete files, disable Python cleanup, prove old-cleaner disablement, complete cleanup handoff, transfer storage/artifact ownership, broaden /api, or retire Python.";

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum CleanupArtifactClass {
    Backup,
    Export,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupArtifactScope {
    pub artifact_class: CleanupArtifactClass,
    pub owner_user_id: Uuid,
    pub directory: PathBuf,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupCandidateFile {
    pub filename: String,
    pub path: PathBuf,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupCandidatePlan {
    pub artifact_class: CleanupArtifactClass,
    pub directory: PathBuf,
    pub directory_exists: bool,
    pub owner_user_id: Option<Uuid>,
    pub keep: usize,
    pub retained_candidates: Vec<CleanupCandidateFile>,
    pub removal_candidates: Vec<CleanupCandidateFile>,
    pub ignored_non_archive_count: usize,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupCandidatePlanPreview {
    pub artifact_class: CleanupArtifactClass,
    pub owner_user_id: Option<Uuid>,
    pub directory: PathBuf,
    pub directory_exists: bool,
    pub keep: usize,
    pub retained_count: usize,
    pub removal_count: usize,
    pub ignored_non_archive_count: usize,
    pub retained_candidates: Vec<CleanupCandidateFile>,
    pub removal_candidates: Vec<CleanupCandidateFile>,
    pub preview_only: bool,
    pub stop_line: String,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum CleanupSkipReason {
    CandidatePathMismatch,
    DirectoryUnavailable,
    InvalidArchiveName,
    Missing,
    MissingParent,
    NonRegularFile,
    OutsideDirectory,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupSkippedCandidate {
    pub candidate: CleanupCandidateFile,
    pub reason: CleanupSkipReason,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupExecutionReport {
    pub artifact_class: CleanupArtifactClass,
    pub directory: PathBuf,
    pub owner_user_id: Option<Uuid>,
    pub keep: usize,
    pub retained_candidates: Vec<CleanupCandidateFile>,
    pub removed_candidates: Vec<CleanupCandidateFile>,
    pub skipped_candidates: Vec<CleanupCandidateFile>,
    pub skipped_candidate_reasons: Vec<CleanupSkippedCandidate>,
    pub ignored_non_archive_count: usize,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum CleanupPlanError {
    InvalidUserId,
    InvalidStorageRoot,
}

impl std::fmt::Display for CleanupPlanError {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::InvalidUserId => write!(formatter, "cleanup artifact user_id cannot be nil"),
            Self::InvalidStorageRoot => write!(
                formatter,
                "cleanup artifact storage_root must be non-empty, non-root-only, and traversal-free"
            ),
        }
    }
}

impl std::error::Error for CleanupPlanError {}

#[derive(Debug, Clone)]
struct ArchiveCandidate {
    file: CleanupCandidateFile,
    modified_at: Option<SystemTime>,
}

pub fn cleanup_artifact_directory(
    storage_root: &Path,
    artifact_class: CleanupArtifactClass,
    user_id: Uuid,
) -> Result<PathBuf, CleanupPlanError> {
    Ok(cleanup_artifact_scope(storage_root, artifact_class, user_id)?.directory)
}

pub fn cleanup_artifact_scope(
    storage_root: &Path,
    artifact_class: CleanupArtifactClass,
    user_id: Uuid,
) -> Result<CleanupArtifactScope, CleanupPlanError> {
    if user_id == Uuid::nil() {
        return Err(CleanupPlanError::InvalidUserId);
    }
    let storage_root = normalize_cleanup_storage_root(storage_root)?;
    let class_dir = match artifact_class {
        CleanupArtifactClass::Backup => "backups",
        CleanupArtifactClass::Export => "exports",
    };
    Ok(CleanupArtifactScope {
        artifact_class,
        owner_user_id: user_id,
        directory: storage_root.join(class_dir).join(user_id.to_string()),
    })
}

fn normalize_cleanup_storage_root(storage_root: &Path) -> Result<PathBuf, CleanupPlanError> {
    let mut normalized = PathBuf::new();
    let mut has_normal_component = false;
    for component in storage_root.components() {
        match component {
            Component::Prefix(prefix) => normalized.push(prefix.as_os_str()),
            Component::RootDir => normalized.push(component.as_os_str()),
            Component::CurDir => {}
            Component::ParentDir => return Err(CleanupPlanError::InvalidStorageRoot),
            Component::Normal(part) => {
                normalized.push(part);
                has_normal_component = true;
            }
        }
    }
    if !has_normal_component {
        return Err(CleanupPlanError::InvalidStorageRoot);
    }
    Ok(normalized)
}

pub fn plan_backup_cleanup_candidates(
    backups_dir: &Path,
    keep: usize,
) -> io::Result<CleanupCandidatePlan> {
    plan_backup_cleanup_candidates_with_owner(backups_dir, keep, None)
}

fn plan_backup_cleanup_candidates_with_owner(
    backups_dir: &Path,
    keep: usize,
    owner_user_id: Option<Uuid>,
) -> io::Result<CleanupCandidatePlan> {
    let (mut candidates, ignored_non_archive_count) = collect_archive_candidates(backups_dir)?;
    candidates.sort_by(|left, right| left.file.filename.cmp(&right.file.filename));

    let removal_count = candidates.len().saturating_sub(keep);
    let removal_candidates = candidates
        .iter()
        .take(removal_count)
        .map(|candidate| candidate.file.clone())
        .collect::<Vec<_>>();
    let retained_candidates = candidates
        .iter()
        .skip(removal_count)
        .map(|candidate| candidate.file.clone())
        .collect::<Vec<_>>();

    Ok(CleanupCandidatePlan {
        artifact_class: CleanupArtifactClass::Backup,
        directory: backups_dir.to_path_buf(),
        directory_exists: backups_dir.exists(),
        owner_user_id,
        keep,
        retained_candidates,
        removal_candidates,
        ignored_non_archive_count,
    })
}

pub fn plan_export_cleanup_candidates(
    exports_dir: &Path,
    keep: usize,
) -> io::Result<CleanupCandidatePlan> {
    plan_export_cleanup_candidates_with_owner(exports_dir, keep, None)
}

fn plan_export_cleanup_candidates_with_owner(
    exports_dir: &Path,
    keep: usize,
    owner_user_id: Option<Uuid>,
) -> io::Result<CleanupCandidatePlan> {
    let (mut candidates, ignored_non_archive_count) = collect_archive_candidates(exports_dir)?;
    candidates.sort_by(|left, right| {
        right
            .modified_at
            .cmp(&left.modified_at)
            .then_with(|| left.file.filename.cmp(&right.file.filename))
    });

    let retained_candidates = candidates
        .iter()
        .take(keep)
        .map(|candidate| candidate.file.clone())
        .collect::<Vec<_>>();
    let removal_candidates = candidates
        .iter()
        .skip(keep)
        .map(|candidate| candidate.file.clone())
        .collect::<Vec<_>>();

    Ok(CleanupCandidatePlan {
        artifact_class: CleanupArtifactClass::Export,
        directory: exports_dir.to_path_buf(),
        directory_exists: exports_dir.exists(),
        owner_user_id,
        keep,
        retained_candidates,
        removal_candidates,
        ignored_non_archive_count,
    })
}

pub fn plan_cleanup_candidates_for_scope(
    scope: &CleanupArtifactScope,
    keep: usize,
) -> io::Result<CleanupCandidatePlan> {
    match scope.artifact_class {
        CleanupArtifactClass::Backup => plan_backup_cleanup_candidates_with_owner(
            &scope.directory,
            keep,
            Some(scope.owner_user_id),
        ),
        CleanupArtifactClass::Export => plan_export_cleanup_candidates_with_owner(
            &scope.directory,
            keep,
            Some(scope.owner_user_id),
        ),
    }
}

pub fn preview_cleanup_candidate_plan(plan: CleanupCandidatePlan) -> CleanupCandidatePlanPreview {
    CleanupCandidatePlanPreview {
        artifact_class: plan.artifact_class,
        owner_user_id: plan.owner_user_id,
        directory: plan.directory,
        directory_exists: plan.directory_exists,
        keep: plan.keep,
        retained_count: plan.retained_candidates.len(),
        removal_count: plan.removal_candidates.len(),
        ignored_non_archive_count: plan.ignored_non_archive_count,
        retained_candidates: plan.retained_candidates,
        removal_candidates: plan.removal_candidates,
        preview_only: true,
        stop_line: CLEANUP_RETENTION_PREVIEW_STOP_LINE.to_string(),
    }
}

pub fn remove_cleanup_candidate_file(candidate: &CleanupCandidateFile) -> io::Result<bool> {
    Ok(remove_cleanup_candidate_file_with_reason(candidate)?.is_none())
}

fn remove_cleanup_candidate_file_with_reason(
    candidate: &CleanupCandidateFile,
) -> io::Result<Option<CleanupSkipReason>> {
    let Ok(metadata) = fs::symlink_metadata(&candidate.path) else {
        return Ok(Some(CleanupSkipReason::Missing));
    };
    if !metadata.file_type().is_file() {
        return Ok(Some(CleanupSkipReason::NonRegularFile));
    }
    fs::remove_file(&candidate.path)?;
    Ok(None)
}

fn remove_cleanup_candidate_file_from_directory(
    directory: &Path,
    candidate: &CleanupCandidateFile,
) -> io::Result<Option<CleanupSkipReason>> {
    if !is_tar_gz_archive_candidate(&candidate.filename) {
        return Ok(Some(CleanupSkipReason::InvalidArchiveName));
    }
    if candidate.path.file_name().and_then(|name| name.to_str())
        != Some(candidate.filename.as_str())
    {
        return Ok(Some(CleanupSkipReason::CandidatePathMismatch));
    }
    let Ok(canonical_directory) = directory.canonicalize() else {
        return Ok(Some(CleanupSkipReason::DirectoryUnavailable));
    };
    let Some(parent) = candidate.path.parent() else {
        return Ok(Some(CleanupSkipReason::MissingParent));
    };
    let Ok(canonical_parent) = parent.canonicalize() else {
        return Ok(Some(CleanupSkipReason::DirectoryUnavailable));
    };
    if canonical_parent != canonical_directory {
        return Ok(Some(CleanupSkipReason::OutsideDirectory));
    }
    remove_cleanup_candidate_file_with_reason(candidate)
}

pub fn execute_cleanup_candidate_plan(
    plan: CleanupCandidatePlan,
) -> io::Result<CleanupExecutionReport> {
    let mut removed_candidates = vec![];
    let mut skipped_candidates = vec![];
    let mut skipped_candidate_reasons = vec![];
    for candidate in plan.removal_candidates {
        match remove_cleanup_candidate_file_from_directory(&plan.directory, &candidate)? {
            None => removed_candidates.push(candidate),
            Some(reason) => {
                skipped_candidate_reasons.push(CleanupSkippedCandidate {
                    candidate: candidate.clone(),
                    reason,
                });
                skipped_candidates.push(candidate);
            }
        }
    }
    Ok(CleanupExecutionReport {
        artifact_class: plan.artifact_class,
        directory: plan.directory,
        owner_user_id: plan.owner_user_id,
        keep: plan.keep,
        retained_candidates: plan.retained_candidates,
        removed_candidates,
        skipped_candidates,
        skipped_candidate_reasons,
        ignored_non_archive_count: plan.ignored_non_archive_count,
    })
}

fn collect_archive_candidates(dir: &Path) -> io::Result<(Vec<ArchiveCandidate>, usize)> {
    if !dir.exists() {
        return Ok((vec![], 0));
    }

    let mut candidates = vec![];
    let mut ignored_non_archive_count = 0_usize;
    for entry in fs::read_dir(dir)? {
        let Ok(entry) = entry else {
            continue;
        };
        let path = entry.path();
        let filename = entry.file_name().to_string_lossy().to_string();
        if !is_tar_gz_archive_candidate(&filename) {
            ignored_non_archive_count += 1;
            continue;
        }
        let Ok(file_type) = entry.file_type() else {
            continue;
        };
        if !file_type.is_file() {
            ignored_non_archive_count += 1;
            continue;
        }
        let modified_at = entry.metadata().and_then(|meta| meta.modified()).ok();
        candidates.push(ArchiveCandidate {
            file: CleanupCandidateFile { filename, path },
            modified_at,
        });
    }
    Ok((candidates, ignored_non_archive_count))
}

fn is_tar_gz_archive_candidate(filename: &str) -> bool {
    filename.ends_with(".tar.gz")
}

#[cfg(test)]
mod tests {
    use super::*;
    use uuid::Uuid;

    fn names(files: &[CleanupCandidateFile]) -> Vec<String> {
        let mut names = files
            .iter()
            .map(|file| file.filename.clone())
            .collect::<Vec<_>>();
        names.sort();
        names
    }

    #[test]
    fn cleanup_artifact_directory_scopes_class_under_user_root() {
        let storage_root = PathBuf::from("/app/backend/storage");
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();

        assert_eq!(
            cleanup_artifact_directory(&storage_root, CleanupArtifactClass::Backup, user_id)
                .expect("backup directory"),
            PathBuf::from("/app/backend/storage/backups/00000000-0000-0000-0000-000000000123")
        );
        assert_eq!(
            cleanup_artifact_directory(&storage_root, CleanupArtifactClass::Export, user_id)
                .expect("export directory"),
            PathBuf::from("/app/backend/storage/exports/00000000-0000-0000-0000-000000000123")
        );

        let backup_scope =
            cleanup_artifact_scope(&storage_root, CleanupArtifactClass::Backup, user_id)
                .expect("backup scope");
        assert_eq!(backup_scope.artifact_class, CleanupArtifactClass::Backup);
        assert_eq!(backup_scope.owner_user_id, user_id);
        assert_eq!(
            backup_scope.directory,
            PathBuf::from("/app/backend/storage/backups/00000000-0000-0000-0000-000000000123")
        );
    }

    #[test]
    fn cleanup_artifact_directory_normalizes_current_dir_components() {
        let storage_root = PathBuf::from("/app/backend/./storage");
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();

        assert_eq!(
            cleanup_artifact_directory(&storage_root, CleanupArtifactClass::Backup, user_id)
                .expect("backup directory"),
            PathBuf::from("/app/backend/storage/backups/00000000-0000-0000-0000-000000000123")
        );
    }

    #[test]
    fn cleanup_artifact_directory_rejects_nil_user_id() {
        let error = cleanup_artifact_directory(
            Path::new("/app/backend/storage"),
            CleanupArtifactClass::Backup,
            Uuid::nil(),
        )
        .expect_err("nil user should fail");

        assert_eq!(error, CleanupPlanError::InvalidUserId);
        assert_eq!(error.to_string(), "cleanup artifact user_id cannot be nil");
    }

    #[test]
    fn cleanup_artifact_directory_rejects_unsafe_storage_roots() {
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        for unsafe_root in [Path::new(""), Path::new("/"), Path::new("../storage")] {
            let error =
                cleanup_artifact_directory(unsafe_root, CleanupArtifactClass::Backup, user_id)
                    .expect_err("unsafe storage root should fail");

            assert_eq!(error, CleanupPlanError::InvalidStorageRoot);
            assert_eq!(
                error.to_string(),
                "cleanup artifact storage_root must be non-empty, non-root-only, and traversal-free"
            );
        }
    }

    #[test]
    fn backup_cleanup_plan_identifies_oldest_archives_without_deleting() {
        let backups_dir =
            std::env::temp_dir().join(format!("blackbox-backup-cleanup-plan-{}", Uuid::new_v4()));
        std::fs::create_dir_all(&backups_dir).expect("backups dir should exist");

        for day in 1..=10 {
            let file = backups_dir.join(format!("2026-04-{day:02}.tar.gz"));
            std::fs::write(&file, format!("backup-{day}")).expect("backup file should be written");
        }
        std::fs::write(backups_dir.join("ignore.txt"), b"ignore").expect("ignored file");
        std::fs::write(backups_dir.join("partial-backup.gz"), b"ignore").expect("non tar.gz file");

        let plan = plan_backup_cleanup_candidates(&backups_dir, 7).expect("planner should succeed");

        assert_eq!(plan.artifact_class, CleanupArtifactClass::Backup);
        assert!(plan.directory_exists);
        assert_eq!(plan.keep, 7);
        assert_eq!(plan.ignored_non_archive_count, 2);
        assert_eq!(
            names(&plan.removal_candidates),
            vec![
                "2026-04-01.tar.gz",
                "2026-04-02.tar.gz",
                "2026-04-03.tar.gz",
            ]
        );
        assert_eq!(plan.retained_candidates.len(), 7);

        for day in 1..=10 {
            assert!(
                backups_dir
                    .join(format!("2026-04-{day:02}.tar.gz"))
                    .exists(),
                "dry-run planner must not delete backup day {day}"
            );
        }
        assert!(backups_dir.join("ignore.txt").exists());
        assert!(backups_dir.join("partial-backup.gz").exists());

        let _ = std::fs::remove_dir_all(&backups_dir);
    }

    #[test]
    fn scoped_cleanup_plan_preserves_owner_attribution() {
        let storage_root =
            std::env::temp_dir().join(format!("blackbox-scoped-cleanup-{}", Uuid::new_v4()));
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        let other_user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000456").unwrap();
        let scope = cleanup_artifact_scope(&storage_root, CleanupArtifactClass::Backup, user_id)
            .expect("scope should be valid");
        std::fs::create_dir_all(&scope.directory).expect("user backup dir should exist");
        let other_scope =
            cleanup_artifact_scope(&storage_root, CleanupArtifactClass::Backup, other_user_id)
                .expect("other scope should be valid");
        std::fs::create_dir_all(&other_scope.directory).expect("other backup dir should exist");

        for day in 1..=3 {
            std::fs::write(
                scope.directory.join(format!("2026-04-{day:02}.tar.gz")),
                format!("backup-{day}"),
            )
            .expect("user backup archive should be written");
            std::fs::write(
                other_scope
                    .directory
                    .join(format!("2026-04-{day:02}.tar.gz")),
                format!("other-backup-{day}"),
            )
            .expect("other backup archive should be written");
        }

        let plan = plan_cleanup_candidates_for_scope(&scope, 1).expect("plan should succeed");

        assert_eq!(plan.artifact_class, CleanupArtifactClass::Backup);
        assert_eq!(plan.owner_user_id, Some(user_id));
        assert_eq!(plan.directory, scope.directory);
        assert_eq!(names(&plan.removal_candidates).len(), 2);
        assert!(
            plan.removal_candidates
                .iter()
                .all(|candidate| candidate.path.starts_with(&scope.directory)),
            "scoped cleanup must not include another user's artifacts"
        );
        assert!(
            other_scope.directory.join("2026-04-01.tar.gz").exists(),
            "other user's artifact must remain outside scoped cleanup plan"
        );

        let _ = std::fs::remove_dir_all(&storage_root);
    }

    #[test]
    fn preview_cleanup_candidate_plan_reports_counts_without_deleting() {
        let storage_root =
            std::env::temp_dir().join(format!("blackbox-cleanup-preview-{}", Uuid::new_v4()));
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        let scope = cleanup_artifact_scope(&storage_root, CleanupArtifactClass::Backup, user_id)
            .expect("scope should be valid");
        std::fs::create_dir_all(&scope.directory).expect("user backup dir should exist");

        for day in 1..=4 {
            std::fs::write(
                scope.directory.join(format!("2026-04-{day:02}.tar.gz")),
                format!("backup-{day}"),
            )
            .expect("backup archive should be written");
        }
        std::fs::write(scope.directory.join("ignore.txt"), b"ignore").expect("ignored file");

        let plan = plan_cleanup_candidates_for_scope(&scope, 2).expect("plan should succeed");
        let preview = preview_cleanup_candidate_plan(plan);

        assert_eq!(preview.artifact_class, CleanupArtifactClass::Backup);
        assert_eq!(preview.owner_user_id, Some(user_id));
        assert_eq!(preview.directory, scope.directory);
        assert!(preview.directory_exists);
        assert_eq!(preview.keep, 2);
        assert_eq!(preview.retained_count, 2);
        assert_eq!(preview.removal_count, 2);
        assert_eq!(preview.ignored_non_archive_count, 1);
        assert_eq!(
            names(&preview.removal_candidates),
            vec!["2026-04-01.tar.gz", "2026-04-02.tar.gz"]
        );
        assert!(preview.preview_only);
        assert_eq!(preview.stop_line, CLEANUP_RETENTION_PREVIEW_STOP_LINE);
        assert!(
            preview.stop_line.contains("does not delete files"),
            "preview stop-line must keep non-mutating boundary explicit"
        );

        for day in 1..=4 {
            assert!(
                scope
                    .directory
                    .join(format!("2026-04-{day:02}.tar.gz"))
                    .exists(),
                "preview must not delete backup day {day}"
            );
        }
        assert!(scope.directory.join("ignore.txt").exists());

        let _ = std::fs::remove_dir_all(&storage_root);
    }

    #[test]
    fn export_cleanup_plan_identifies_oldest_archives_without_deleting() {
        let exports_dir =
            std::env::temp_dir().join(format!("blackbox-export-cleanup-plan-{}", Uuid::new_v4()));
        std::fs::create_dir_all(&exports_dir).expect("exports dir should exist");

        for idx in 0..12 {
            let file = exports_dir.join(format!("{idx:02}.tar.gz"));
            std::fs::write(&file, format!("archive-{idx}"))
                .expect("archive file should be written");
            std::thread::sleep(std::time::Duration::from_millis(5));
        }
        std::fs::write(exports_dir.join("ignore.txt"), b"ignore").expect("ignored file");
        std::fs::write(exports_dir.join("partial-export.gz"), b"ignore").expect("non tar.gz file");

        let plan = plan_export_cleanup_candidates(&exports_dir, 10)
            .expect("export planner should succeed");

        assert_eq!(plan.artifact_class, CleanupArtifactClass::Export);
        assert!(plan.directory_exists);
        assert_eq!(plan.keep, 10);
        assert_eq!(plan.ignored_non_archive_count, 2);
        assert_eq!(
            names(&plan.removal_candidates),
            vec!["00.tar.gz", "01.tar.gz"]
        );
        assert_eq!(plan.retained_candidates.len(), 10);

        for idx in 0..12 {
            assert!(
                exports_dir.join(format!("{idx:02}.tar.gz")).exists(),
                "dry-run planner must not delete export {idx:02}"
            );
        }
        assert!(exports_dir.join("ignore.txt").exists());
        assert!(exports_dir.join("partial-export.gz").exists());

        let _ = std::fs::remove_dir_all(&exports_dir);
    }

    #[test]
    fn cleanup_plan_for_missing_directory_is_empty_and_non_destructive() {
        let missing_dir =
            std::env::temp_dir().join(format!("blackbox-missing-cleanup-plan-{}", Uuid::new_v4()));

        let plan =
            plan_backup_cleanup_candidates(&missing_dir, 7).expect("missing dir should be ok");

        assert!(!plan.directory_exists);
        assert!(plan.retained_candidates.is_empty());
        assert!(plan.removal_candidates.is_empty());
        assert_eq!(plan.ignored_non_archive_count, 0);
        assert!(!missing_dir.exists());
    }

    #[test]
    fn cleanup_plan_ignores_non_regular_archive_candidates() {
        let backups_dir = std::env::temp_dir().join(format!(
            "blackbox-backup-cleanup-non-regular-{}",
            Uuid::new_v4()
        ));
        std::fs::create_dir_all(&backups_dir).expect("backups dir should exist");
        std::fs::write(backups_dir.join("2026-04-01.tar.gz"), b"real archive")
            .expect("real archive should be written");
        std::fs::create_dir_all(backups_dir.join("2026-04-02.tar.gz"))
            .expect("archive-named directory should be created");

        #[cfg(unix)]
        let external_target = std::env::temp_dir().join(format!(
            "blackbox-cleanup-symlink-target-{}",
            Uuid::new_v4()
        ));
        #[cfg(unix)]
        {
            std::fs::write(&external_target, b"must survive")
                .expect("external target should be written");
            std::os::unix::fs::symlink(&external_target, backups_dir.join("2026-04-03.tar.gz"))
                .expect("archive-named symlink should be created");
        }

        let plan = plan_backup_cleanup_candidates(&backups_dir, 0).expect("planner should succeed");

        assert_eq!(names(&plan.removal_candidates), vec!["2026-04-01.tar.gz"]);
        assert!(plan.retained_candidates.is_empty());
        #[cfg(unix)]
        assert_eq!(plan.ignored_non_archive_count, 2);
        #[cfg(not(unix))]
        assert_eq!(plan.ignored_non_archive_count, 1);
        assert!(
            backups_dir.join("2026-04-02.tar.gz").is_dir(),
            "archive-named directories are not cleanup candidates"
        );
        #[cfg(unix)]
        {
            assert!(
                std::fs::symlink_metadata(backups_dir.join("2026-04-03.tar.gz"))
                    .expect("symlink metadata")
                    .file_type()
                    .is_symlink(),
                "archive-named symlinks are not cleanup candidates"
            );
            assert!(
                external_target.exists(),
                "planner must not follow or delete symlink targets"
            );
            let _ = std::fs::remove_file(&external_target);
        }

        let _ = std::fs::remove_dir_all(&backups_dir);
    }

    #[test]
    fn remove_cleanup_candidate_file_is_nofollow_and_missing_safe() {
        let root =
            std::env::temp_dir().join(format!("blackbox-cleanup-remove-safe-{}", Uuid::new_v4()));
        std::fs::create_dir_all(&root).expect("root should exist");
        let regular = root.join("regular.tar.gz");
        std::fs::write(&regular, b"archive").expect("regular file should exist");

        let regular_candidate = CleanupCandidateFile {
            filename: "regular.tar.gz".to_string(),
            path: regular.clone(),
        };
        assert_eq!(
            remove_cleanup_candidate_file(&regular_candidate).expect("remove should succeed"),
            true
        );
        assert!(!regular.exists());

        let missing_candidate = CleanupCandidateFile {
            filename: "missing.tar.gz".to_string(),
            path: root.join("missing.tar.gz"),
        };
        assert_eq!(
            remove_cleanup_candidate_file(&missing_candidate).expect("missing should be ok"),
            false
        );

        let dir_path = root.join("directory.tar.gz");
        std::fs::create_dir_all(&dir_path).expect("directory should exist");
        let directory_candidate = CleanupCandidateFile {
            filename: "directory.tar.gz".to_string(),
            path: dir_path.clone(),
        };
        assert_eq!(
            remove_cleanup_candidate_file(&directory_candidate).expect("dir should be skipped"),
            false
        );
        assert!(dir_path.is_dir());

        #[cfg(unix)]
        {
            let external_target = std::env::temp_dir()
                .join(format!("blackbox-cleanup-remove-target-{}", Uuid::new_v4()));
            std::fs::write(&external_target, b"target").expect("symlink target should exist");
            let symlink_path = root.join("symlink.tar.gz");
            std::os::unix::fs::symlink(&external_target, &symlink_path)
                .expect("symlink should exist");
            let symlink_candidate = CleanupCandidateFile {
                filename: "symlink.tar.gz".to_string(),
                path: symlink_path.clone(),
            };
            assert_eq!(
                remove_cleanup_candidate_file(&symlink_candidate).expect("symlink should skip"),
                false
            );
            assert!(
                symlink_path.exists(),
                "helper must not delete symlink targets"
            );
            assert!(external_target.exists());
            let _ = std::fs::remove_file(&external_target);
        }

        let _ = std::fs::remove_dir_all(&root);
    }

    #[test]
    fn execute_cleanup_candidate_plan_reports_removed_and_skipped_candidates() {
        let storage_root =
            std::env::temp_dir().join(format!("blackbox-cleanup-report-{}", Uuid::new_v4()));
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        let scope = cleanup_artifact_scope(&storage_root, CleanupArtifactClass::Backup, user_id)
            .expect("scope should be valid");
        std::fs::create_dir_all(&scope.directory).expect("user backup dir should exist");
        let stale = scope.directory.join("2026-04-01.tar.gz");
        std::fs::write(&stale, b"stale").expect("stale archive should be written");
        let missing = scope.directory.join("2026-04-02.tar.gz");
        let fresh = scope.directory.join("2026-04-03.tar.gz");
        std::fs::write(&fresh, b"fresh").expect("fresh archive should be written");

        let report = execute_cleanup_candidate_plan(CleanupCandidatePlan {
            artifact_class: CleanupArtifactClass::Backup,
            directory: scope.directory.clone(),
            directory_exists: true,
            owner_user_id: Some(user_id),
            keep: 1,
            retained_candidates: vec![CleanupCandidateFile {
                filename: "2026-04-03.tar.gz".to_string(),
                path: fresh.clone(),
            }],
            removal_candidates: vec![
                CleanupCandidateFile {
                    filename: "2026-04-01.tar.gz".to_string(),
                    path: stale.clone(),
                },
                CleanupCandidateFile {
                    filename: "2026-04-02.tar.gz".to_string(),
                    path: missing.clone(),
                },
            ],
            ignored_non_archive_count: 0,
        })
        .expect("report should be created");

        assert_eq!(report.artifact_class, CleanupArtifactClass::Backup);
        assert_eq!(report.owner_user_id, Some(user_id));
        assert_eq!(report.directory, scope.directory);
        assert_eq!(report.keep, 1);
        assert_eq!(names(&report.removed_candidates), vec!["2026-04-01.tar.gz"]);
        assert_eq!(names(&report.skipped_candidates), vec!["2026-04-02.tar.gz"]);
        assert_eq!(
            report.skipped_candidate_reasons,
            vec![CleanupSkippedCandidate {
                candidate: CleanupCandidateFile {
                    filename: "2026-04-02.tar.gz".to_string(),
                    path: missing.clone(),
                },
                reason: CleanupSkipReason::Missing,
            }]
        );
        assert_eq!(
            names(&report.retained_candidates),
            vec!["2026-04-03.tar.gz"]
        );
        assert!(!stale.exists());
        assert!(fresh.exists());

        let _ = std::fs::remove_dir_all(&storage_root);
    }

    #[test]
    fn execute_cleanup_candidate_plan_skips_forged_candidate_outside_directory() {
        let storage_root =
            std::env::temp_dir().join(format!("blackbox-cleanup-confine-{}", Uuid::new_v4()));
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        let other_user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000456").unwrap();
        let scope = cleanup_artifact_scope(&storage_root, CleanupArtifactClass::Backup, user_id)
            .expect("scope should be valid");
        let other_scope =
            cleanup_artifact_scope(&storage_root, CleanupArtifactClass::Backup, other_user_id)
                .expect("other scope should be valid");
        std::fs::create_dir_all(&scope.directory).expect("user backup dir should exist");
        std::fs::create_dir_all(&other_scope.directory).expect("other backup dir should exist");
        let forged_target = other_scope.directory.join("2026-04-01.tar.gz");
        std::fs::write(&forged_target, b"other-user-archive")
            .expect("other user's backup should exist");

        let report = execute_cleanup_candidate_plan(CleanupCandidatePlan {
            artifact_class: CleanupArtifactClass::Backup,
            directory: scope.directory.clone(),
            directory_exists: true,
            owner_user_id: Some(user_id),
            keep: 0,
            retained_candidates: vec![],
            removal_candidates: vec![CleanupCandidateFile {
                filename: "2026-04-01.tar.gz".to_string(),
                path: scope
                    .directory
                    .join("../")
                    .join(other_user_id.to_string())
                    .join("2026-04-01.tar.gz"),
            }],
            ignored_non_archive_count: 0,
        })
        .expect("forged candidate should be skipped instead of deleted");

        assert!(report.removed_candidates.is_empty());
        assert_eq!(names(&report.skipped_candidates), vec!["2026-04-01.tar.gz"]);
        assert_eq!(
            report
                .skipped_candidate_reasons
                .iter()
                .map(|skipped| skipped.reason)
                .collect::<Vec<_>>(),
            vec![CleanupSkipReason::OutsideDirectory]
        );
        assert!(
            forged_target.exists(),
            "cleanup execution must re-check candidate confinement before deletion"
        );

        let _ = std::fs::remove_dir_all(&storage_root);
    }

    #[test]
    fn execute_cleanup_candidate_plan_revalidates_candidate_filename_before_delete() {
        let storage_root =
            std::env::temp_dir().join(format!("blackbox-cleanup-basename-{}", Uuid::new_v4()));
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        let scope = cleanup_artifact_scope(&storage_root, CleanupArtifactClass::Backup, user_id)
            .expect("scope should be valid");
        std::fs::create_dir_all(&scope.directory).expect("user backup dir should exist");
        let non_archive = scope.directory.join("must-survive.txt");
        std::fs::write(&non_archive, b"not-an-archive").expect("non archive should exist");
        let archive = scope.directory.join("2026-04-01.tar.gz");
        std::fs::write(&archive, b"archive").expect("archive should exist");

        let report = execute_cleanup_candidate_plan(CleanupCandidatePlan {
            artifact_class: CleanupArtifactClass::Backup,
            directory: scope.directory.clone(),
            directory_exists: true,
            owner_user_id: Some(user_id),
            keep: 0,
            retained_candidates: vec![],
            removal_candidates: vec![
                CleanupCandidateFile {
                    filename: "2026-04-02.tar.gz".to_string(),
                    path: non_archive.clone(),
                },
                CleanupCandidateFile {
                    filename: "2026-04-01.tar.gz".to_string(),
                    path: archive.clone(),
                },
            ],
            ignored_non_archive_count: 0,
        })
        .expect("basename mismatch should be skipped instead of deleting");

        assert_eq!(names(&report.removed_candidates), vec!["2026-04-01.tar.gz"]);
        assert_eq!(names(&report.skipped_candidates), vec!["2026-04-02.tar.gz"]);
        assert_eq!(
            report
                .skipped_candidate_reasons
                .iter()
                .map(|skipped| skipped.reason)
                .collect::<Vec<_>>(),
            vec![CleanupSkipReason::CandidatePathMismatch]
        );
        assert!(
            non_archive.exists(),
            "cleanup execution must re-check candidate basename and archive shape before deletion"
        );
        assert!(!archive.exists());

        let _ = std::fs::remove_dir_all(&storage_root);
    }
}
