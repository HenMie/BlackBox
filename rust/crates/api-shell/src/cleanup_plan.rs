use std::collections::HashSet;
#[cfg(unix)]
use std::ffi::CString;
use std::fs;
use std::io;
#[cfg(unix)]
use std::os::unix::ffi::OsStrExt;
use std::path::{Component, Path, PathBuf};
use std::time::SystemTime;

use chrono::NaiveDate;
use serde::{Deserialize, Serialize};
use uuid::Uuid;

pub const CLEANUP_RETENTION_PREVIEW_STOP_LINE: &str = "Rust cleanup retention preview is non-mutating Phase 3 prep only: it enumerates scoped dated backup archives, UUID export archives, restore staging, and generated-image cleanup candidates with owner attribution and does not delete files, disable Python cleanup, prove old-cleaner disablement, complete cleanup handoff, transfer storage/artifact ownership, broaden /api, or retire Python.";
pub const CLEANUP_EXECUTION_SAFETY_OBSERVATION_STOP_LINE: &str = "Rust cleanup execution safety observation is filesystem-side retention execution evidence only: it records removed-path uniqueness, scope confinement, owner scope, outside-scope skips, and duplicate-delete signals; it does not prove DB metadata orphan absence, old-cleaner disablement, cleanup handoff, storage/artifact handoff, storage ownership transfer, broad /api cutover, or Python retirement.";
pub const CLEANUP_QUARANTINE_ROLLBACK_DRILL_STOP_LINE: &str = "Rust cleanup quarantine rollback drill is filesystem-side rollback safety evidence only: it revalidates scoped candidates, moves them into a same-user quarantine directory, and can restore them to their original paths, but it does not prove old-cleaner disablement, DB metadata orphan absence, cleanup handoff, storage/artifact handoff, storage ownership transfer, broad /api cutover, Phase 5 decommission, or Python retirement.";
pub const CLEANUP_QUARANTINE_TARGET_PREVIEW_STOP_LINE: &str = "Rust cleanup quarantine target preview is non-mutating rollback-safety prep only: it revalidates scoped cleanup candidates and same-user quarantine target paths without creating directories, moving files, deleting files, disabling Python cleanup, completing cleanup handoff, transferring storage/artifact ownership, broadening /api, completing Phase 5, or retiring Python.";

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum CleanupArtifactClass {
    Backup,
    Export,
    RestoreArtifact,
    UploadMediaGeneratedImage,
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
    MissingOwnerScope,
    MissingParent,
    NonRegularFile,
    OutsideDirectory,
    QuarantineTargetExists,
    RestoreTargetExists,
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

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupQuarantinedCandidate {
    pub original: CleanupCandidateFile,
    pub quarantined: CleanupCandidateFile,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupQuarantineReport {
    pub artifact_class: CleanupArtifactClass,
    pub directory: PathBuf,
    pub owner_user_id: Option<Uuid>,
    pub keep: usize,
    pub quarantine_directory: PathBuf,
    pub retained_candidates: Vec<CleanupCandidateFile>,
    pub quarantined_candidates: Vec<CleanupQuarantinedCandidate>,
    pub skipped_candidates: Vec<CleanupCandidateFile>,
    pub skipped_candidate_reasons: Vec<CleanupSkippedCandidate>,
    pub ignored_non_archive_count: usize,
    pub stop_line: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupQuarantineTargetPreview {
    pub artifact_class: CleanupArtifactClass,
    pub directory: PathBuf,
    pub owner_user_id: Option<Uuid>,
    pub keep: usize,
    pub quarantine_directory: PathBuf,
    pub retained_candidates: Vec<CleanupCandidateFile>,
    pub planned_quarantine_candidates: Vec<CleanupQuarantinedCandidate>,
    pub skipped_candidates: Vec<CleanupCandidateFile>,
    pub skipped_candidate_reasons: Vec<CleanupSkippedCandidate>,
    pub ignored_non_archive_count: usize,
    pub preview_only: bool,
    pub stop_line: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupQuarantineRestoreReport {
    pub artifact_class: CleanupArtifactClass,
    pub directory: PathBuf,
    pub owner_user_id: Option<Uuid>,
    pub quarantine_directory: PathBuf,
    pub restored_candidates: Vec<CleanupCandidateFile>,
    pub skipped_candidates: Vec<CleanupCandidateFile>,
    pub skipped_candidate_reasons: Vec<CleanupSkippedCandidate>,
    pub rollback_drill_ready: bool,
    pub stop_line: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupExecutionSafetyObservation {
    pub duplicate_deletion_observed: bool,
    pub no_duplicate_deletion_observed: bool,
    pub visibility_orphan_observed: bool,
    pub removed_candidate_paths_unique: bool,
    pub removed_candidates_confined_to_scope: bool,
    pub owner_scope_enforced: bool,
    pub outside_scope_skip_count: u64,
    pub filesystem_side_safety_ready: bool,
    pub orphan_metadata_check_status: String,
    pub observation: String,
    pub stop_line: String,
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
struct CleanupCandidateWithModifiedTime {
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
    let directory = match artifact_class {
        CleanupArtifactClass::Backup => storage_root.join("backups").join(user_id.to_string()),
        CleanupArtifactClass::Export => storage_root.join("exports").join(user_id.to_string()),
        CleanupArtifactClass::RestoreArtifact => storage_root.join("uploads"),
        CleanupArtifactClass::UploadMediaGeneratedImage => {
            storage_root.join("uploads").join(user_id.to_string())
        }
    };
    Ok(CleanupArtifactScope {
        artifact_class,
        owner_user_id: user_id,
        directory,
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
    if fs::symlink_metadata(storage_root).is_ok_and(|metadata| metadata.file_type().is_symlink()) {
        return Err(CleanupPlanError::InvalidStorageRoot);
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
    let directory_exists =
        cleanup_artifact_directory_exists_no_follow(backups_dir, CleanupArtifactClass::Backup)?;
    let (mut candidates, ignored_non_archive_count) = if directory_exists {
        collect_archive_candidates(backups_dir, CleanupArtifactClass::Backup)?
    } else {
        (vec![], 0)
    };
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
        directory_exists,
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
    let directory_exists =
        cleanup_artifact_directory_exists_no_follow(exports_dir, CleanupArtifactClass::Export)?;
    let (mut candidates, ignored_non_archive_count) = if directory_exists {
        collect_archive_candidates(exports_dir, CleanupArtifactClass::Export)?
    } else {
        (vec![], 0)
    };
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
        directory_exists,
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
        CleanupArtifactClass::RestoreArtifact => {
            plan_restore_cleanup_candidates_with_owner(&scope.directory, keep, scope.owner_user_id)
        }
        CleanupArtifactClass::UploadMediaGeneratedImage => {
            plan_generated_image_cleanup_candidates_with_owner(
                &scope.directory,
                keep,
                Some(scope.owner_user_id),
            )
        }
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

#[cfg(test)]
fn remove_cleanup_candidate_file(candidate: &CleanupCandidateFile) -> io::Result<bool> {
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

fn cleanup_directory_exists_no_follow(directory: &Path) -> io::Result<bool> {
    match fs::symlink_metadata(directory) {
        Ok(metadata) => Ok(metadata.file_type().is_dir()),
        Err(err) if err.kind() == io::ErrorKind::NotFound => Ok(false),
        Err(err) => Err(err),
    }
}

fn cleanup_artifact_directory_exists_no_follow(
    directory: &Path,
    artifact_class: CleanupArtifactClass,
) -> io::Result<bool> {
    let scoped_layout = match artifact_class {
        CleanupArtifactClass::Backup => {
            directory
                .parent()
                .and_then(Path::file_name)
                .and_then(|name| name.to_str())
                == Some("backups")
        }
        CleanupArtifactClass::Export => {
            directory
                .parent()
                .and_then(Path::file_name)
                .and_then(|name| name.to_str())
                == Some("exports")
        }
        CleanupArtifactClass::RestoreArtifact => {
            directory.file_name().and_then(|name| name.to_str()) == Some("uploads")
        }
        CleanupArtifactClass::UploadMediaGeneratedImage => {
            directory
                .parent()
                .and_then(Path::file_name)
                .and_then(|name| name.to_str())
                == Some("uploads")
        }
    };
    if !scoped_layout {
        return cleanup_directory_exists_no_follow(directory);
    }
    let Some(storage_root) = cleanup_storage_root_for_directory(directory, artifact_class) else {
        return cleanup_directory_exists_no_follow(directory);
    };
    if !cleanup_directory_exists_no_follow(&storage_root)? {
        return Ok(false);
    }
    Ok(validate_cleanup_parent_segments_no_follow(&storage_root, directory)?.is_none())
}

fn canonicalize_cleanup_artifact_directory_no_follow(
    directory: &Path,
    artifact_class: CleanupArtifactClass,
) -> io::Result<Option<PathBuf>> {
    if !cleanup_artifact_directory_exists_no_follow(directory, artifact_class)? {
        return Ok(None);
    }
    directory.canonicalize().map(Some)
}

fn validate_cleanup_parent_segments_no_follow(
    directory: &Path,
    parent: &Path,
) -> io::Result<Option<CleanupSkipReason>> {
    let Ok(relative_parent) = parent.strip_prefix(directory) else {
        return Ok(Some(CleanupSkipReason::OutsideDirectory));
    };
    let mut current = directory.to_path_buf();
    for component in relative_parent.components() {
        match component {
            Component::CurDir => {}
            Component::Normal(part) => {
                current.push(part);
                match fs::symlink_metadata(&current) {
                    Ok(metadata) => {
                        let file_type = metadata.file_type();
                        if file_type.is_symlink() {
                            return Ok(Some(CleanupSkipReason::OutsideDirectory));
                        }
                        if !file_type.is_dir() {
                            return Ok(Some(CleanupSkipReason::DirectoryUnavailable));
                        }
                    }
                    Err(err) if err.kind() == io::ErrorKind::NotFound => {
                        return Ok(Some(CleanupSkipReason::DirectoryUnavailable));
                    }
                    Err(err) => return Err(err),
                }
            }
            Component::ParentDir | Component::RootDir | Component::Prefix(_) => {
                return Ok(Some(CleanupSkipReason::OutsideDirectory));
            }
        }
    }
    Ok(None)
}

fn validate_cleanup_existing_parent_segments_no_follow(
    directory: &Path,
    parent: &Path,
) -> io::Result<Option<CleanupSkipReason>> {
    if !cleanup_directory_exists_no_follow(directory)? {
        return Ok(Some(CleanupSkipReason::DirectoryUnavailable));
    }
    let Ok(relative_parent) = parent.strip_prefix(directory) else {
        return Ok(Some(CleanupSkipReason::OutsideDirectory));
    };
    let mut current = directory.to_path_buf();
    for component in relative_parent.components() {
        match component {
            Component::CurDir => {}
            Component::Normal(part) => {
                current.push(part);
                match fs::symlink_metadata(&current) {
                    Ok(metadata) => {
                        let file_type = metadata.file_type();
                        if file_type.is_symlink() {
                            return Ok(Some(CleanupSkipReason::OutsideDirectory));
                        }
                        if !file_type.is_dir() {
                            return Ok(Some(CleanupSkipReason::DirectoryUnavailable));
                        }
                    }
                    Err(err) if err.kind() == io::ErrorKind::NotFound => return Ok(None),
                    Err(err) => return Err(err),
                }
            }
            Component::ParentDir | Component::RootDir | Component::Prefix(_) => {
                return Ok(Some(CleanupSkipReason::OutsideDirectory));
            }
        }
    }
    Ok(None)
}

fn validate_cleanup_candidate_scope(
    directory: &Path,
    artifact_class: CleanupArtifactClass,
    owner_user_id: Option<Uuid>,
    candidate: &CleanupCandidateFile,
) -> io::Result<Option<CleanupSkipReason>> {
    if let Some(owner_user_id) = owner_user_id {
        if !cleanup_report_directory_shape_matches_artifact_class(
            artifact_class,
            directory,
            owner_user_id,
        ) {
            return Ok(Some(CleanupSkipReason::DirectoryUnavailable));
        }
    }
    if !cleanup_candidate_name_allowed(artifact_class, owner_user_id, &candidate.filename) {
        return Ok(Some(CleanupSkipReason::InvalidArchiveName));
    }
    if candidate.path.file_name().and_then(|name| name.to_str())
        != Some(candidate.filename.as_str())
    {
        return Ok(Some(CleanupSkipReason::CandidatePathMismatch));
    }
    let Ok(Some(canonical_directory)) =
        canonicalize_cleanup_artifact_directory_no_follow(directory, artifact_class)
    else {
        return Ok(Some(CleanupSkipReason::DirectoryUnavailable));
    };
    let Some(parent) = candidate.path.parent() else {
        return Ok(Some(CleanupSkipReason::MissingParent));
    };
    if let Some(reason) = validate_cleanup_parent_segments_no_follow(directory, parent)? {
        return Ok(Some(reason));
    }
    let Ok(canonical_parent) = parent.canonicalize() else {
        return Ok(Some(CleanupSkipReason::DirectoryUnavailable));
    };
    if !cleanup_candidate_parent_allowed(artifact_class, &canonical_directory, &canonical_parent) {
        return Ok(Some(CleanupSkipReason::OutsideDirectory));
    }
    Ok(None)
}

fn validate_cleanup_restore_target_scope(
    directory: &Path,
    artifact_class: CleanupArtifactClass,
    owner_user_id: Option<Uuid>,
    candidate: &CleanupCandidateFile,
) -> io::Result<Option<CleanupSkipReason>> {
    let Some(owner_user_id) = owner_user_id else {
        return Ok(Some(CleanupSkipReason::MissingOwnerScope));
    };
    if !cleanup_report_directory_shape_matches_artifact_class(
        artifact_class,
        directory,
        owner_user_id,
    ) {
        return Ok(Some(CleanupSkipReason::DirectoryUnavailable));
    }
    if !cleanup_candidate_name_allowed(artifact_class, Some(owner_user_id), &candidate.filename) {
        return Ok(Some(CleanupSkipReason::InvalidArchiveName));
    }
    if candidate.path.file_name().and_then(|name| name.to_str())
        != Some(candidate.filename.as_str())
    {
        return Ok(Some(CleanupSkipReason::CandidatePathMismatch));
    }
    if !cleanup_artifact_directory_exists_no_follow(directory, artifact_class)? {
        return Ok(Some(CleanupSkipReason::DirectoryUnavailable));
    }
    let Some(parent) = candidate.path.parent() else {
        return Ok(Some(CleanupSkipReason::MissingParent));
    };
    let target_parent_allowed = match artifact_class {
        CleanupArtifactClass::UploadMediaGeneratedImage => {
            cleanup_path_descends_without_parent_components(directory, parent)
        }
        _ => parent == directory,
    };
    if !target_parent_allowed {
        return Ok(Some(CleanupSkipReason::OutsideDirectory));
    }
    if let Some(reason) = validate_cleanup_existing_parent_segments_no_follow(directory, parent)? {
        return Ok(Some(reason));
    }
    Ok(None)
}

fn remove_cleanup_candidate_file_from_directory(
    directory: &Path,
    artifact_class: CleanupArtifactClass,
    owner_user_id: Option<Uuid>,
    candidate: &CleanupCandidateFile,
) -> io::Result<Option<CleanupSkipReason>> {
    if let Some(reason) =
        validate_cleanup_candidate_scope(directory, artifact_class, owner_user_id, candidate)?
    {
        return Ok(Some(reason));
    }
    match artifact_class {
        CleanupArtifactClass::RestoreArtifact => {
            remove_cleanup_candidate_directory_with_reason(candidate)
        }
        _ => remove_cleanup_candidate_file_with_reason(candidate),
    }
}

pub fn execute_cleanup_candidate_plan(
    plan: CleanupCandidatePlan,
) -> io::Result<CleanupExecutionReport> {
    let mut removed_candidates = vec![];
    let mut skipped_candidates = vec![];
    let mut skipped_candidate_reasons = vec![];
    for candidate in plan.removal_candidates {
        if !plan.directory_exists {
            skipped_candidate_reasons.push(CleanupSkippedCandidate {
                candidate: candidate.clone(),
                reason: CleanupSkipReason::DirectoryUnavailable,
            });
            skipped_candidates.push(candidate);
            continue;
        }
        if plan.owner_user_id.is_none() {
            skipped_candidate_reasons.push(CleanupSkippedCandidate {
                candidate: candidate.clone(),
                reason: CleanupSkipReason::MissingOwnerScope,
            });
            skipped_candidates.push(candidate);
            continue;
        }
        match remove_cleanup_candidate_file_from_directory(
            &plan.directory,
            plan.artifact_class,
            plan.owner_user_id,
            &candidate,
        )? {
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

fn cleanup_artifact_class_slug(artifact_class: CleanupArtifactClass) -> &'static str {
    match artifact_class {
        CleanupArtifactClass::Backup => "backup",
        CleanupArtifactClass::Export => "export",
        CleanupArtifactClass::RestoreArtifact => "restore_artifact",
        CleanupArtifactClass::UploadMediaGeneratedImage => "upload_media_generated_image",
    }
}

fn cleanup_storage_root_for_directory(
    directory: &Path,
    artifact_class: CleanupArtifactClass,
) -> Option<PathBuf> {
    match artifact_class {
        CleanupArtifactClass::Backup
        | CleanupArtifactClass::Export
        | CleanupArtifactClass::UploadMediaGeneratedImage => {
            directory.parent().and_then(Path::parent).map(PathBuf::from)
        }
        CleanupArtifactClass::RestoreArtifact => directory.parent().map(PathBuf::from),
    }
}

fn cleanup_expected_quarantine_directory(
    directory: &Path,
    artifact_class: CleanupArtifactClass,
    owner_user_id: Uuid,
) -> Option<PathBuf> {
    let storage_root = cleanup_storage_root_for_directory(directory, artifact_class)?;
    Some(
        storage_root
            .join(".cleanup-quarantine")
            .join(owner_user_id.to_string())
            .join(cleanup_artifact_class_slug(artifact_class)),
    )
}

pub fn cleanup_quarantine_directory(plan: &CleanupCandidatePlan) -> Option<PathBuf> {
    let owner_user_id = plan.owner_user_id?;
    cleanup_expected_quarantine_directory(&plan.directory, plan.artifact_class, owner_user_id)
}

fn quarantine_target_for_candidate(
    directory: &Path,
    quarantine_directory: &Path,
    candidate: &CleanupCandidateFile,
) -> PathBuf {
    candidate
        .path
        .strip_prefix(directory)
        .map(|relative| quarantine_directory.join(relative))
        .unwrap_or_else(|_| quarantine_directory.join(&candidate.filename))
}

fn path_leaf_exists_no_follow(path: &Path) -> io::Result<bool> {
    match fs::symlink_metadata(path) {
        Ok(_) => Ok(true),
        Err(err) if err.kind() == io::ErrorKind::NotFound => Ok(false),
        Err(err) => Err(err),
    }
}

fn rename_cleanup_path_no_replace(source: &Path, target: &Path) -> io::Result<()> {
    rename_cleanup_path_no_replace_platform(source, target)
}

#[cfg(any(target_os = "macos", target_os = "ios"))]
fn rename_cleanup_path_no_replace_platform(source: &Path, target: &Path) -> io::Result<()> {
    const RENAME_EXCL: std::os::raw::c_uint = 0x00000004;

    unsafe extern "C" {
        fn renamex_np(
            old: *const std::os::raw::c_char,
            new: *const std::os::raw::c_char,
            flags: std::os::raw::c_uint,
        ) -> std::os::raw::c_int;
    }

    let source = cleanup_path_to_cstring(source)?;
    let target = cleanup_path_to_cstring(target)?;
    // SAFETY: The C strings are NUL-terminated and live for this call. RENAME_EXCL
    // asks the platform rename primitive to fail instead of replacing an existing
    // destination leaf, closing the preflight-exists/rename race.
    let result = unsafe { renamex_np(source.as_ptr(), target.as_ptr(), RENAME_EXCL) };
    if result == 0 {
        Ok(())
    } else {
        Err(io::Error::last_os_error())
    }
}

#[cfg(all(target_os = "linux", target_arch = "x86_64"))]
fn rename_cleanup_path_no_replace_platform(source: &Path, target: &Path) -> io::Result<()> {
    rename_cleanup_path_no_replace_linux(source, target, 316)
}

#[cfg(all(target_os = "linux", target_arch = "aarch64"))]
fn rename_cleanup_path_no_replace_platform(source: &Path, target: &Path) -> io::Result<()> {
    rename_cleanup_path_no_replace_linux(source, target, 276)
}

#[cfg(all(
    target_os = "linux",
    not(any(target_arch = "x86_64", target_arch = "aarch64"))
))]
fn rename_cleanup_path_no_replace_platform(source: &Path, target: &Path) -> io::Result<()> {
    rename_cleanup_path_no_replace_prechecked_fallback(source, target)
}

#[cfg(target_os = "linux")]
fn rename_cleanup_path_no_replace_linux(
    source: &Path,
    target: &Path,
    syscall_number: std::os::raw::c_long,
) -> io::Result<()> {
    const AT_FDCWD: std::os::raw::c_int = -100;
    const RENAME_NOREPLACE: std::os::raw::c_uint = 1;

    unsafe extern "C" {
        fn syscall(num: std::os::raw::c_long, ...) -> std::os::raw::c_long;
    }

    let source = cleanup_path_to_cstring(source)?;
    let target = cleanup_path_to_cstring(target)?;
    // SAFETY: The C strings are NUL-terminated and live for this syscall. The
    // renameat2 RENAME_NOREPLACE flag fails with EEXIST instead of replacing an
    // existing destination leaf.
    let result = unsafe {
        syscall(
            syscall_number,
            AT_FDCWD,
            source.as_ptr(),
            AT_FDCWD,
            target.as_ptr(),
            RENAME_NOREPLACE,
        )
    };
    if result == 0 {
        Ok(())
    } else {
        Err(io::Error::last_os_error())
    }
}

#[cfg(unix)]
fn cleanup_path_to_cstring(path: &Path) -> io::Result<CString> {
    CString::new(path.as_os_str().as_bytes()).map_err(|_| {
        io::Error::new(
            io::ErrorKind::InvalidInput,
            "cleanup path contains an interior NUL byte",
        )
    })
}

#[cfg(not(any(target_os = "macos", target_os = "ios", target_os = "linux")))]
fn rename_cleanup_path_no_replace_platform(source: &Path, target: &Path) -> io::Result<()> {
    rename_cleanup_path_no_replace_prechecked_fallback(source, target)
}

#[cfg(any(
    not(any(target_os = "macos", target_os = "ios", target_os = "linux")),
    all(
        target_os = "linux",
        not(any(target_arch = "x86_64", target_arch = "aarch64"))
    )
))]
fn rename_cleanup_path_no_replace_prechecked_fallback(
    source: &Path,
    target: &Path,
) -> io::Result<()> {
    if path_leaf_exists_no_follow(target)? {
        return Err(io::Error::new(
            io::ErrorKind::AlreadyExists,
            "cleanup move target already exists",
        ));
    }
    fs::rename(source, target)
}

fn ensure_directory_segment_no_follow(path: &Path) -> io::Result<Option<CleanupSkipReason>> {
    match fs::symlink_metadata(path) {
        Ok(metadata) => {
            let file_type = metadata.file_type();
            if file_type.is_symlink() {
                return Ok(Some(CleanupSkipReason::OutsideDirectory));
            }
            if !file_type.is_dir() {
                return Ok(Some(CleanupSkipReason::DirectoryUnavailable));
            }
            Ok(None)
        }
        Err(err) if err.kind() == io::ErrorKind::NotFound => {
            match fs::create_dir(path) {
                Ok(()) => {}
                Err(create_err) if create_err.kind() == io::ErrorKind::AlreadyExists => {}
                Err(create_err) => return Err(create_err),
            }
            ensure_directory_segment_no_follow(path)
        }
        Err(err) => Err(err),
    }
}

fn ensure_cleanup_parent_no_follow(
    root: &Path,
    allowed_directory: &Path,
    parent: &Path,
) -> io::Result<Option<CleanupSkipReason>> {
    if !cleanup_directory_exists_no_follow(root)? {
        return Ok(Some(CleanupSkipReason::DirectoryUnavailable));
    }
    if !parent.starts_with(allowed_directory) {
        return Ok(Some(CleanupSkipReason::OutsideDirectory));
    }
    let Ok(relative_parent) = parent.strip_prefix(root) else {
        return Ok(Some(CleanupSkipReason::OutsideDirectory));
    };
    let Ok(mut current) = root.canonicalize() else {
        return Ok(Some(CleanupSkipReason::DirectoryUnavailable));
    };

    for component in relative_parent.components() {
        match component {
            Component::CurDir => {}
            Component::Normal(part) => {
                current.push(part);
                if let Some(reason) = ensure_directory_segment_no_follow(&current)? {
                    return Ok(Some(reason));
                }
            }
            Component::ParentDir | Component::RootDir | Component::Prefix(_) => {
                return Ok(Some(CleanupSkipReason::OutsideDirectory));
            }
        }
    }

    Ok(None)
}

fn ensure_cleanup_quarantine_parent_no_follow(
    storage_root: &Path,
    quarantine_directory: &Path,
    parent: &Path,
) -> io::Result<Option<CleanupSkipReason>> {
    ensure_cleanup_parent_no_follow(storage_root, quarantine_directory, parent)
}

fn preview_cleanup_quarantine_parent_no_follow(
    storage_root: &Path,
    quarantine_directory: &Path,
    parent: &Path,
) -> io::Result<Option<CleanupSkipReason>> {
    if !cleanup_directory_exists_no_follow(storage_root)? {
        return Ok(Some(CleanupSkipReason::DirectoryUnavailable));
    }
    if !parent.starts_with(quarantine_directory) {
        return Ok(Some(CleanupSkipReason::OutsideDirectory));
    }
    let Ok(relative_parent) = parent.strip_prefix(storage_root) else {
        return Ok(Some(CleanupSkipReason::OutsideDirectory));
    };
    let Ok(mut current) = storage_root.canonicalize() else {
        return Ok(Some(CleanupSkipReason::DirectoryUnavailable));
    };

    for component in relative_parent.components() {
        match component {
            Component::CurDir => {}
            Component::Normal(part) => {
                current.push(part);
                match fs::symlink_metadata(&current) {
                    Ok(metadata) => {
                        let file_type = metadata.file_type();
                        if file_type.is_symlink() {
                            return Ok(Some(CleanupSkipReason::OutsideDirectory));
                        }
                        if !file_type.is_dir() {
                            return Ok(Some(CleanupSkipReason::DirectoryUnavailable));
                        }
                    }
                    Err(err) if err.kind() == io::ErrorKind::NotFound => return Ok(None),
                    Err(err) => return Err(err),
                }
            }
            Component::ParentDir | Component::RootDir | Component::Prefix(_) => {
                return Ok(Some(CleanupSkipReason::OutsideDirectory));
            }
        }
    }

    Ok(None)
}

fn preview_quarantine_cleanup_candidate_from_directory(
    directory: &Path,
    artifact_class: CleanupArtifactClass,
    owner_user_id: Option<Uuid>,
    quarantine_directory: &Path,
    candidate: &CleanupCandidateFile,
) -> io::Result<Result<CleanupQuarantinedCandidate, CleanupSkipReason>> {
    if let Some(reason) =
        validate_cleanup_candidate_scope(directory, artifact_class, owner_user_id, candidate)?
    {
        return Ok(Err(reason));
    }

    let Ok(metadata) = fs::symlink_metadata(&candidate.path) else {
        return Ok(Err(CleanupSkipReason::Missing));
    };
    let expected_type_matches = match artifact_class {
        CleanupArtifactClass::RestoreArtifact => metadata.file_type().is_dir(),
        _ => metadata.file_type().is_file(),
    };
    if !expected_type_matches {
        return Ok(Err(CleanupSkipReason::NonRegularFile));
    }

    let quarantined_path =
        quarantine_target_for_candidate(directory, quarantine_directory, candidate);
    let Some(parent) = quarantined_path.parent() else {
        return Ok(Err(CleanupSkipReason::MissingParent));
    };
    let Some(storage_root) = cleanup_storage_root_for_directory(directory, artifact_class) else {
        return Ok(Err(CleanupSkipReason::DirectoryUnavailable));
    };
    if let Some(reason) =
        preview_cleanup_quarantine_parent_no_follow(&storage_root, quarantine_directory, parent)?
    {
        return Ok(Err(reason));
    }
    if path_leaf_exists_no_follow(&quarantined_path)? {
        return Ok(Err(CleanupSkipReason::QuarantineTargetExists));
    }

    Ok(Ok(CleanupQuarantinedCandidate {
        original: candidate.clone(),
        quarantined: CleanupCandidateFile {
            filename: candidate.filename.clone(),
            path: quarantined_path,
        },
    }))
}

fn quarantine_cleanup_candidate_from_directory(
    directory: &Path,
    artifact_class: CleanupArtifactClass,
    owner_user_id: Option<Uuid>,
    quarantine_directory: &Path,
    candidate: &CleanupCandidateFile,
) -> io::Result<Result<CleanupQuarantinedCandidate, CleanupSkipReason>> {
    if let Some(reason) =
        validate_cleanup_candidate_scope(directory, artifact_class, owner_user_id, candidate)?
    {
        return Ok(Err(reason));
    }

    let Ok(metadata) = fs::symlink_metadata(&candidate.path) else {
        return Ok(Err(CleanupSkipReason::Missing));
    };
    let expected_type_matches = match artifact_class {
        CleanupArtifactClass::RestoreArtifact => metadata.file_type().is_dir(),
        _ => metadata.file_type().is_file(),
    };
    if !expected_type_matches {
        return Ok(Err(CleanupSkipReason::NonRegularFile));
    }

    let quarantined_path =
        quarantine_target_for_candidate(directory, quarantine_directory, candidate);
    let Some(parent) = quarantined_path.parent() else {
        return Ok(Err(CleanupSkipReason::MissingParent));
    };
    let Some(storage_root) = cleanup_storage_root_for_directory(directory, artifact_class) else {
        return Ok(Err(CleanupSkipReason::DirectoryUnavailable));
    };
    if let Some(reason) =
        ensure_cleanup_quarantine_parent_no_follow(&storage_root, quarantine_directory, parent)?
    {
        return Ok(Err(reason));
    }
    if path_leaf_exists_no_follow(&quarantined_path)? {
        return Ok(Err(CleanupSkipReason::QuarantineTargetExists));
    }
    match rename_cleanup_path_no_replace(&candidate.path, &quarantined_path) {
        Ok(()) => {}
        Err(err) if err.kind() == io::ErrorKind::AlreadyExists => {
            return Ok(Err(CleanupSkipReason::QuarantineTargetExists));
        }
        Err(err) => return Err(err),
    }

    Ok(Ok(CleanupQuarantinedCandidate {
        original: candidate.clone(),
        quarantined: CleanupCandidateFile {
            filename: candidate.filename.clone(),
            path: quarantined_path,
        },
    }))
}

pub fn preview_cleanup_quarantine_targets(
    plan: CleanupCandidatePlan,
) -> io::Result<CleanupQuarantineTargetPreview> {
    let quarantine_directory = cleanup_quarantine_directory(&plan)
        .unwrap_or_else(|| plan.directory.join(".cleanup-quarantine-missing-owner"));
    let mut planned_quarantine_candidates = vec![];
    let mut skipped_candidates = vec![];
    let mut skipped_candidate_reasons = vec![];

    for candidate in plan.removal_candidates {
        if !plan.directory_exists {
            skipped_candidate_reasons.push(CleanupSkippedCandidate {
                candidate: candidate.clone(),
                reason: CleanupSkipReason::DirectoryUnavailable,
            });
            skipped_candidates.push(candidate);
            continue;
        }
        if plan.owner_user_id.is_none() {
            skipped_candidate_reasons.push(CleanupSkippedCandidate {
                candidate: candidate.clone(),
                reason: CleanupSkipReason::MissingOwnerScope,
            });
            skipped_candidates.push(candidate);
            continue;
        }

        match preview_quarantine_cleanup_candidate_from_directory(
            &plan.directory,
            plan.artifact_class,
            plan.owner_user_id,
            &quarantine_directory,
            &candidate,
        )? {
            Ok(quarantined) => planned_quarantine_candidates.push(quarantined),
            Err(reason) => {
                skipped_candidate_reasons.push(CleanupSkippedCandidate {
                    candidate: candidate.clone(),
                    reason,
                });
                skipped_candidates.push(candidate);
            }
        }
    }

    Ok(CleanupQuarantineTargetPreview {
        artifact_class: plan.artifact_class,
        directory: plan.directory,
        owner_user_id: plan.owner_user_id,
        keep: plan.keep,
        quarantine_directory,
        retained_candidates: plan.retained_candidates,
        planned_quarantine_candidates,
        skipped_candidates,
        skipped_candidate_reasons,
        ignored_non_archive_count: plan.ignored_non_archive_count,
        preview_only: true,
        stop_line: CLEANUP_QUARANTINE_TARGET_PREVIEW_STOP_LINE.to_string(),
    })
}

pub fn quarantine_cleanup_candidate_plan(
    plan: CleanupCandidatePlan,
) -> io::Result<CleanupQuarantineReport> {
    let quarantine_directory = cleanup_quarantine_directory(&plan)
        .unwrap_or_else(|| plan.directory.join(".cleanup-quarantine-missing-owner"));
    let mut quarantined_candidates = vec![];
    let mut skipped_candidates = vec![];
    let mut skipped_candidate_reasons = vec![];

    for candidate in plan.removal_candidates {
        if !plan.directory_exists {
            skipped_candidate_reasons.push(CleanupSkippedCandidate {
                candidate: candidate.clone(),
                reason: CleanupSkipReason::DirectoryUnavailable,
            });
            skipped_candidates.push(candidate);
            continue;
        }
        if plan.owner_user_id.is_none() {
            skipped_candidate_reasons.push(CleanupSkippedCandidate {
                candidate: candidate.clone(),
                reason: CleanupSkipReason::MissingOwnerScope,
            });
            skipped_candidates.push(candidate);
            continue;
        }

        match quarantine_cleanup_candidate_from_directory(
            &plan.directory,
            plan.artifact_class,
            plan.owner_user_id,
            &quarantine_directory,
            &candidate,
        )? {
            Ok(quarantined) => quarantined_candidates.push(quarantined),
            Err(reason) => {
                skipped_candidate_reasons.push(CleanupSkippedCandidate {
                    candidate: candidate.clone(),
                    reason,
                });
                skipped_candidates.push(candidate);
            }
        }
    }

    Ok(CleanupQuarantineReport {
        artifact_class: plan.artifact_class,
        directory: plan.directory,
        owner_user_id: plan.owner_user_id,
        keep: plan.keep,
        quarantine_directory,
        retained_candidates: plan.retained_candidates,
        quarantined_candidates,
        skipped_candidates,
        skipped_candidate_reasons,
        ignored_non_archive_count: plan.ignored_non_archive_count,
        stop_line: CLEANUP_QUARANTINE_ROLLBACK_DRILL_STOP_LINE.to_string(),
    })
}

pub fn restore_quarantined_cleanup_candidates(
    report: &CleanupQuarantineReport,
) -> io::Result<CleanupQuarantineRestoreReport> {
    let mut restored_candidates = vec![];
    let mut skipped_candidates = vec![];
    let mut skipped_candidate_reasons = vec![];

    for quarantined in &report.quarantined_candidates {
        if let Some(reason) = validate_cleanup_restore_target_scope(
            &report.directory,
            report.artifact_class,
            report.owner_user_id,
            &quarantined.original,
        )? {
            skipped_candidate_reasons.push(CleanupSkippedCandidate {
                candidate: quarantined.original.clone(),
                reason,
            });
            skipped_candidates.push(quarantined.original.clone());
            continue;
        }
        if let Some(reason) = validate_quarantined_cleanup_candidate_scope(report, quarantined)? {
            skipped_candidate_reasons.push(CleanupSkippedCandidate {
                candidate: quarantined.original.clone(),
                reason,
            });
            skipped_candidates.push(quarantined.original.clone());
            continue;
        }
        if path_leaf_exists_no_follow(&quarantined.original.path)? {
            skipped_candidate_reasons.push(CleanupSkippedCandidate {
                candidate: quarantined.original.clone(),
                reason: CleanupSkipReason::RestoreTargetExists,
            });
            skipped_candidates.push(quarantined.original.clone());
            continue;
        }
        let Some(parent) = quarantined.original.path.parent() else {
            skipped_candidate_reasons.push(CleanupSkippedCandidate {
                candidate: quarantined.original.clone(),
                reason: CleanupSkipReason::MissingParent,
            });
            skipped_candidates.push(quarantined.original.clone());
            continue;
        };
        if let Some(reason) =
            ensure_cleanup_parent_no_follow(&report.directory, &report.directory, parent)?
        {
            skipped_candidate_reasons.push(CleanupSkippedCandidate {
                candidate: quarantined.original.clone(),
                reason,
            });
            skipped_candidates.push(quarantined.original.clone());
            continue;
        }
        match rename_cleanup_path_no_replace(
            &quarantined.quarantined.path,
            &quarantined.original.path,
        ) {
            Ok(()) => {}
            Err(err) if err.kind() == io::ErrorKind::AlreadyExists => {
                skipped_candidate_reasons.push(CleanupSkippedCandidate {
                    candidate: quarantined.original.clone(),
                    reason: CleanupSkipReason::RestoreTargetExists,
                });
                skipped_candidates.push(quarantined.original.clone());
                continue;
            }
            Err(err) => return Err(err),
        }
        restored_candidates.push(quarantined.original.clone());
    }

    let rollback_drill_ready = !report.quarantined_candidates.is_empty()
        && restored_candidates.len() == report.quarantined_candidates.len()
        && skipped_candidates.is_empty();

    Ok(CleanupQuarantineRestoreReport {
        artifact_class: report.artifact_class,
        directory: report.directory.clone(),
        owner_user_id: report.owner_user_id,
        quarantine_directory: report.quarantine_directory.clone(),
        restored_candidates,
        skipped_candidates,
        skipped_candidate_reasons,
        rollback_drill_ready,
        stop_line: CLEANUP_QUARANTINE_ROLLBACK_DRILL_STOP_LINE.to_string(),
    })
}

fn validate_quarantined_cleanup_candidate_scope(
    report: &CleanupQuarantineReport,
    quarantined: &CleanupQuarantinedCandidate,
) -> io::Result<Option<CleanupSkipReason>> {
    if quarantined.quarantined.filename != quarantined.original.filename
        || quarantined
            .quarantined
            .path
            .file_name()
            .and_then(|name| name.to_str())
            != Some(quarantined.original.filename.as_str())
    {
        return Ok(Some(CleanupSkipReason::CandidatePathMismatch));
    }

    let Some(owner_user_id) = report.owner_user_id else {
        return Ok(Some(CleanupSkipReason::MissingOwnerScope));
    };
    let Some(expected_quarantine_directory) = cleanup_expected_quarantine_directory(
        &report.directory,
        report.artifact_class,
        owner_user_id,
    ) else {
        return Ok(Some(CleanupSkipReason::DirectoryUnavailable));
    };
    if !cleanup_path_has_no_parent_components(&report.quarantine_directory)
        || report.quarantine_directory != expected_quarantine_directory
    {
        return Ok(Some(CleanupSkipReason::OutsideDirectory));
    }
    let Some(storage_root) =
        cleanup_storage_root_for_directory(&report.directory, report.artifact_class)
    else {
        return Ok(Some(CleanupSkipReason::DirectoryUnavailable));
    };
    if let Some(reason) =
        validate_cleanup_parent_segments_no_follow(&storage_root, &report.quarantine_directory)?
    {
        return Ok(Some(reason));
    }
    let expected_quarantined_path = quarantine_target_for_candidate(
        &report.directory,
        &report.quarantine_directory,
        &quarantined.original,
    );
    if quarantined.quarantined.path != expected_quarantined_path
        || !cleanup_path_has_no_parent_components(&quarantined.quarantined.path)
    {
        return Ok(Some(CleanupSkipReason::OutsideDirectory));
    }

    let Ok(metadata) = fs::symlink_metadata(&quarantined.quarantined.path) else {
        return Ok(Some(CleanupSkipReason::Missing));
    };
    let expected_type_matches = match report.artifact_class {
        CleanupArtifactClass::RestoreArtifact => metadata.file_type().is_dir(),
        _ => metadata.file_type().is_file(),
    };
    if !expected_type_matches {
        return Ok(Some(CleanupSkipReason::NonRegularFile));
    }

    let Ok(canonical_quarantine_directory) = report.quarantine_directory.canonicalize() else {
        return Ok(Some(CleanupSkipReason::DirectoryUnavailable));
    };
    let Some(parent) = quarantined.quarantined.path.parent() else {
        return Ok(Some(CleanupSkipReason::MissingParent));
    };
    let Ok(canonical_parent) = parent.canonicalize() else {
        return Ok(Some(CleanupSkipReason::DirectoryUnavailable));
    };
    if !cleanup_candidate_parent_allowed(
        report.artifact_class,
        &canonical_quarantine_directory,
        &canonical_parent,
    ) {
        return Ok(Some(CleanupSkipReason::OutsideDirectory));
    }

    Ok(None)
}

fn cleanup_removed_candidate_confined_to_scope(
    report: &CleanupExecutionReport,
    candidate: &CleanupCandidateFile,
) -> bool {
    let Some(parent) = candidate.path.parent() else {
        return false;
    };
    match report.artifact_class {
        CleanupArtifactClass::UploadMediaGeneratedImage => {
            cleanup_path_descends_without_parent_components(&report.directory, parent)
        }
        _ => parent == report.directory,
    }
}

fn cleanup_path_descends_without_parent_components(directory: &Path, path: &Path) -> bool {
    let Ok(relative_path) = path.strip_prefix(directory) else {
        return false;
    };
    relative_path
        .components()
        .all(|component| matches!(component, Component::CurDir | Component::Normal(_)))
}

fn cleanup_path_has_no_parent_components(path: &Path) -> bool {
    path.components()
        .all(|component| !matches!(component, Component::ParentDir))
}

fn path_file_name_equals(path: &Path, expected: &str) -> bool {
    path.file_name()
        .and_then(|name| name.to_str())
        .is_some_and(|name| name == expected)
}

fn path_parent_file_name_equals(path: &Path, expected: &str) -> bool {
    path.parent()
        .is_some_and(|parent| path_file_name_equals(parent, expected))
}

fn cleanup_report_directory_shape_matches_artifact_class(
    artifact_class: CleanupArtifactClass,
    directory: &Path,
    owner_user_id: Uuid,
) -> bool {
    if !cleanup_path_has_no_parent_components(directory) {
        return false;
    }
    let owner = owner_user_id.to_string();
    match artifact_class {
        CleanupArtifactClass::Backup => {
            path_file_name_equals(directory, &owner)
                && path_parent_file_name_equals(directory, "backups")
        }
        CleanupArtifactClass::Export => {
            path_file_name_equals(directory, &owner)
                && path_parent_file_name_equals(directory, "exports")
        }
        CleanupArtifactClass::RestoreArtifact => path_file_name_equals(directory, "uploads"),
        CleanupArtifactClass::UploadMediaGeneratedImage => {
            path_file_name_equals(directory, &owner)
                && path_parent_file_name_equals(directory, "uploads")
        }
    }
}

fn cleanup_owner_scope_enforced(report: &CleanupExecutionReport) -> bool {
    let Some(owner_user_id) = report.owner_user_id else {
        return false;
    };
    if !cleanup_report_directory_shape_matches_artifact_class(
        report.artifact_class,
        &report.directory,
        owner_user_id,
    ) {
        return false;
    }
    match report.artifact_class {
        CleanupArtifactClass::Backup | CleanupArtifactClass::Export => report
            .removed_candidates
            .iter()
            .chain(&report.skipped_candidates)
            .all(|candidate| {
                cleanup_candidate_name_allowed(
                    report.artifact_class,
                    Some(owner_user_id),
                    &candidate.filename,
                )
            }),
        CleanupArtifactClass::RestoreArtifact => report
            .removed_candidates
            .iter()
            .chain(&report.skipped_candidates)
            .all(|candidate| is_restore_stage_candidate(&candidate.filename, Some(owner_user_id))),
        CleanupArtifactClass::UploadMediaGeneratedImage => report
            .removed_candidates
            .iter()
            .chain(&report.skipped_candidates)
            .all(|candidate| is_generated_image_candidate(&candidate.filename)),
    }
}

pub fn cleanup_execution_safety_observation(
    report: &CleanupExecutionReport,
) -> CleanupExecutionSafetyObservation {
    let mut removed_paths = HashSet::new();
    let removed_candidate_paths_unique = report
        .removed_candidates
        .iter()
        .all(|candidate| removed_paths.insert(candidate.path.clone()));
    let removed_candidates_confined_to_scope = report
        .removed_candidates
        .iter()
        .all(|candidate| cleanup_removed_candidate_confined_to_scope(report, candidate));
    let owner_scope_enforced = cleanup_owner_scope_enforced(report);
    let outside_scope_skip_count = report
        .skipped_candidate_reasons
        .iter()
        .filter(|skipped| {
            matches!(
                skipped.reason,
                CleanupSkipReason::CandidatePathMismatch | CleanupSkipReason::OutsideDirectory
            )
        })
        .count() as u64;
    let orphan_metadata_check_status = match report.artifact_class {
        CleanupArtifactClass::Backup | CleanupArtifactClass::Export => {
            "not_applicable_filesystem_archive_retention"
        }
        CleanupArtifactClass::RestoreArtifact | CleanupArtifactClass::UploadMediaGeneratedImage => {
            "not_checked_metadata_visibility_not_proven"
        }
    }
    .to_string();
    let no_duplicate_deletion_observed = removed_candidate_paths_unique;
    let cleanup_candidate_evidence_observed =
        !report.removed_candidates.is_empty() || !report.skipped_candidates.is_empty();
    CleanupExecutionSafetyObservation {
        duplicate_deletion_observed: !no_duplicate_deletion_observed,
        no_duplicate_deletion_observed,
        visibility_orphan_observed: false,
        removed_candidate_paths_unique,
        removed_candidates_confined_to_scope,
        owner_scope_enforced,
        outside_scope_skip_count,
        filesystem_side_safety_ready: cleanup_candidate_evidence_observed
            && removed_candidate_paths_unique
            && removed_candidates_confined_to_scope
            && owner_scope_enforced,
        orphan_metadata_check_status,
        observation: "Rust cleanup execution safety observation records executable filesystem-side safety observations, removed-path confinement, same-user scope evidence, and duplicate-delete signals; it does not prove DB metadata orphan absence, old-cleaner disablement, cleanup handoff, storage ownership transfer, broad /api cutover, or Python retirement".to_string(),
        stop_line: CLEANUP_EXECUTION_SAFETY_OBSERVATION_STOP_LINE.to_string(),
    }
}

fn collect_archive_candidates(
    dir: &Path,
    artifact_class: CleanupArtifactClass,
) -> io::Result<(Vec<CleanupCandidateWithModifiedTime>, usize)> {
    if !cleanup_directory_exists_no_follow(dir)? {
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
        if !is_archive_cleanup_candidate(artifact_class, &filename) {
            ignored_non_archive_count += 1;
            continue;
        }
        let Ok(metadata) = fs::symlink_metadata(&path) else {
            continue;
        };
        let file_type = metadata.file_type();
        if !file_type.is_file() {
            ignored_non_archive_count += 1;
            continue;
        }
        let modified_at = metadata.modified().ok();
        candidates.push(CleanupCandidateWithModifiedTime {
            file: CleanupCandidateFile { filename, path },
            modified_at,
        });
    }
    Ok((candidates, ignored_non_archive_count))
}

fn plan_restore_cleanup_candidates_with_owner(
    uploads_root: &Path,
    keep: usize,
    owner_user_id: Uuid,
) -> io::Result<CleanupCandidatePlan> {
    let directory_exists = cleanup_artifact_directory_exists_no_follow(
        uploads_root,
        CleanupArtifactClass::RestoreArtifact,
    )?;
    let (mut candidates, ignored_non_archive_count) = if directory_exists {
        collect_restore_stage_candidates(uploads_root, owner_user_id)?
    } else {
        (vec![], 0)
    };
    candidates.sort_by(|left, right| {
        right
            .modified_at
            .cmp(&left.modified_at)
            .then_with(|| left.file.filename.cmp(&right.file.filename))
    });
    cleanup_plan_from_sorted_candidates(
        CleanupArtifactClass::RestoreArtifact,
        uploads_root,
        Some(owner_user_id),
        keep,
        candidates,
        ignored_non_archive_count,
    )
}

fn plan_generated_image_cleanup_candidates_with_owner(
    uploads_dir: &Path,
    keep: usize,
    owner_user_id: Option<Uuid>,
) -> io::Result<CleanupCandidatePlan> {
    let directory_exists = cleanup_artifact_directory_exists_no_follow(
        uploads_dir,
        CleanupArtifactClass::UploadMediaGeneratedImage,
    )?;
    let (mut candidates, ignored_non_archive_count) = if directory_exists {
        collect_generated_image_candidates(uploads_dir)?
    } else {
        (vec![], 0)
    };
    candidates.sort_by(|left, right| {
        right
            .modified_at
            .cmp(&left.modified_at)
            .then_with(|| left.file.filename.cmp(&right.file.filename))
    });
    cleanup_plan_from_sorted_candidates(
        CleanupArtifactClass::UploadMediaGeneratedImage,
        uploads_dir,
        owner_user_id,
        keep,
        candidates,
        ignored_non_archive_count,
    )
}

fn cleanup_plan_from_sorted_candidates(
    artifact_class: CleanupArtifactClass,
    directory: &Path,
    owner_user_id: Option<Uuid>,
    keep: usize,
    candidates: Vec<CleanupCandidateWithModifiedTime>,
    ignored_non_archive_count: usize,
) -> io::Result<CleanupCandidatePlan> {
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
        artifact_class,
        directory: directory.to_path_buf(),
        directory_exists: cleanup_artifact_directory_exists_no_follow(directory, artifact_class)?,
        owner_user_id,
        keep,
        retained_candidates,
        removal_candidates,
        ignored_non_archive_count,
    })
}

fn collect_restore_stage_candidates(
    dir: &Path,
    user_id: Uuid,
) -> io::Result<(Vec<CleanupCandidateWithModifiedTime>, usize)> {
    if !cleanup_directory_exists_no_follow(dir)? {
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
        let Ok(metadata) = fs::symlink_metadata(&path) else {
            continue;
        };
        let file_type = metadata.file_type();
        if !file_type.is_dir() || !is_restore_stage_candidate(&filename, Some(user_id)) {
            ignored_non_archive_count += 1;
            continue;
        }
        let modified_at = metadata.modified().ok();
        candidates.push(CleanupCandidateWithModifiedTime {
            file: CleanupCandidateFile { filename, path },
            modified_at,
        });
    }
    Ok((candidates, ignored_non_archive_count))
}

fn collect_generated_image_candidates(
    dir: &Path,
) -> io::Result<(Vec<CleanupCandidateWithModifiedTime>, usize)> {
    let mut candidates = vec![];
    let mut ignored_non_archive_count = 0_usize;
    collect_generated_image_candidates_recursive(
        dir,
        &mut candidates,
        &mut ignored_non_archive_count,
    )?;
    Ok((candidates, ignored_non_archive_count))
}

fn collect_generated_image_candidates_recursive(
    dir: &Path,
    candidates: &mut Vec<CleanupCandidateWithModifiedTime>,
    ignored_non_archive_count: &mut usize,
) -> io::Result<()> {
    if !cleanup_directory_exists_no_follow(dir)? {
        return Ok(());
    }
    for entry in fs::read_dir(dir)? {
        let Ok(entry) = entry else {
            continue;
        };
        let path = entry.path();
        let filename = entry.file_name().to_string_lossy().to_string();
        let Ok(metadata) = fs::symlink_metadata(&path) else {
            continue;
        };
        let file_type = metadata.file_type();
        if file_type.is_dir() {
            collect_generated_image_candidates_recursive(
                &path,
                candidates,
                ignored_non_archive_count,
            )?;
            continue;
        }
        if !file_type.is_file() {
            *ignored_non_archive_count += 1;
            continue;
        }
        if !is_generated_image_candidate(&filename) {
            *ignored_non_archive_count += 1;
            continue;
        }
        let modified_at = metadata.modified().ok();
        candidates.push(CleanupCandidateWithModifiedTime {
            file: CleanupCandidateFile { filename, path },
            modified_at,
        });
    }
    Ok(())
}

fn remove_cleanup_candidate_directory_with_reason(
    candidate: &CleanupCandidateFile,
) -> io::Result<Option<CleanupSkipReason>> {
    let Ok(metadata) = fs::symlink_metadata(&candidate.path) else {
        return Ok(Some(CleanupSkipReason::Missing));
    };
    if !metadata.file_type().is_dir() {
        return Ok(Some(CleanupSkipReason::NonRegularFile));
    }
    fs::remove_dir_all(&candidate.path)?;
    Ok(None)
}

fn cleanup_candidate_name_allowed(
    artifact_class: CleanupArtifactClass,
    owner_user_id: Option<Uuid>,
    filename: &str,
) -> bool {
    match artifact_class {
        CleanupArtifactClass::Backup => is_backup_archive_candidate(filename),
        CleanupArtifactClass::Export => is_export_archive_candidate(filename),
        CleanupArtifactClass::RestoreArtifact => {
            is_restore_stage_candidate(filename, owner_user_id)
        }
        CleanupArtifactClass::UploadMediaGeneratedImage => is_generated_image_candidate(filename),
    }
}

fn cleanup_candidate_parent_allowed(
    artifact_class: CleanupArtifactClass,
    canonical_directory: &Path,
    canonical_parent: &Path,
) -> bool {
    match artifact_class {
        CleanupArtifactClass::UploadMediaGeneratedImage => {
            canonical_parent.starts_with(canonical_directory)
        }
        _ => canonical_parent == canonical_directory,
    }
}

fn is_archive_cleanup_candidate(artifact_class: CleanupArtifactClass, filename: &str) -> bool {
    match artifact_class {
        CleanupArtifactClass::Backup => is_backup_archive_candidate(filename),
        CleanupArtifactClass::Export => is_export_archive_candidate(filename),
        CleanupArtifactClass::RestoreArtifact | CleanupArtifactClass::UploadMediaGeneratedImage => {
            false
        }
    }
}

fn is_plain_tar_gz_archive_basename(filename: &str) -> bool {
    is_tar_gz_archive_candidate(filename)
        && !filename.contains('/')
        && !filename.contains('\\')
        && filename != ".tar.gz"
}

fn is_tar_gz_archive_candidate(filename: &str) -> bool {
    filename.ends_with(".tar.gz")
}

fn is_backup_archive_candidate(filename: &str) -> bool {
    let Some(date) = filename.strip_suffix(".tar.gz") else {
        return false;
    };
    is_plain_tar_gz_archive_basename(filename)
        && date.len() == "YYYY-MM-DD".len()
        && date
            .chars()
            .enumerate()
            .all(|(index, character)| match index {
                4 | 7 => character == '-',
                _ => character.is_ascii_digit(),
            })
        && NaiveDate::parse_from_str(date, "%Y-%m-%d").is_ok()
}

fn is_export_archive_candidate(filename: &str) -> bool {
    let Some(job_id) = filename.strip_suffix(".tar.gz") else {
        return false;
    };
    is_plain_tar_gz_archive_basename(filename)
        && Uuid::parse_str(job_id).is_ok_and(|parsed| parsed.to_string() == job_id)
}

fn is_restore_stage_candidate(filename: &str, owner_user_id: Option<Uuid>) -> bool {
    let Some(owner_user_id) = owner_user_id else {
        return false;
    };
    let stage_prefix = format!(".restore-stage-{owner_user_id}-");
    let backup_prefix = format!(".restore-backup-{owner_user_id}-");
    (filename.starts_with(&stage_prefix) || filename.starts_with(&backup_prefix))
        && filename.ends_with(".tar.gz")
        && !filename.contains('/')
        && !filename.contains('\\')
}

fn is_generated_image_candidate(filename: &str) -> bool {
    let lower = filename.to_ascii_lowercase();
    (lower.ends_with(".png")
        || lower.ends_with(".jpg")
        || lower.ends_with(".jpeg")
        || lower.ends_with(".webp"))
        && lower.contains("_generated_")
        && !lower.contains('/')
        && !lower.contains('\\')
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
    fn cleanup_no_replace_move_refuses_existing_file_target() {
        let root = std::env::temp_dir().join(format!(
            "blackbox-cleanup-no-replace-file-{}",
            Uuid::new_v4()
        ));
        std::fs::create_dir_all(&root).expect("temp root should exist");
        let source = root.join("source.txt");
        let target = root.join("target.txt");
        std::fs::write(&source, b"source").expect("source file should exist");
        std::fs::write(&target, b"target").expect("target file should exist");

        let error = rename_cleanup_path_no_replace(&source, &target)
            .expect_err("no-replace move should reject existing file target");

        assert_eq!(error.kind(), io::ErrorKind::AlreadyExists);
        assert_eq!(
            std::fs::read(&source).expect("source should remain after refused move"),
            b"source"
        );
        assert_eq!(
            std::fs::read(&target).expect("target should remain after refused move"),
            b"target"
        );

        let _ = std::fs::remove_dir_all(&root);
    }

    #[test]
    fn cleanup_no_replace_move_refuses_existing_directory_target() {
        let root = std::env::temp_dir().join(format!(
            "blackbox-cleanup-no-replace-directory-{}",
            Uuid::new_v4()
        ));
        let source = root.join("source-dir");
        let target = root.join("target-dir");
        std::fs::create_dir_all(&source).expect("source dir should exist");
        std::fs::create_dir_all(&target).expect("target dir should exist");
        std::fs::write(source.join("source.txt"), b"source").expect("source content should exist");

        let error = rename_cleanup_path_no_replace(&source, &target)
            .expect_err("no-replace move should reject existing directory target");

        assert_eq!(error.kind(), io::ErrorKind::AlreadyExists);
        assert!(
            source.join("source.txt").exists(),
            "source directory must remain after refused move"
        );
        assert!(
            !target.join("source.txt").exists(),
            "existing target directory must not be replaced by source contents"
        );

        let _ = std::fs::remove_dir_all(&root);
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
        std::fs::write(backups_dir.join("manual-copy.tar.gz"), b"ignore")
            .expect("non-date tar.gz file");
        std::fs::write(backups_dir.join("2026-02-30.tar.gz"), b"ignore")
            .expect("invalid-date tar.gz file");
        std::fs::write(backups_dir.join("20260401.tar.gz"), b"ignore")
            .expect("compact-date tar.gz file");

        let plan = plan_backup_cleanup_candidates(&backups_dir, 7).expect("planner should succeed");

        assert_eq!(plan.artifact_class, CleanupArtifactClass::Backup);
        assert!(plan.directory_exists);
        assert_eq!(plan.keep, 7);
        assert_eq!(plan.ignored_non_archive_count, 5);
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
        assert!(backups_dir.join("manual-copy.tar.gz").exists());
        assert!(backups_dir.join("2026-02-30.tar.gz").exists());
        assert!(backups_dir.join("20260401.tar.gz").exists());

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
    fn cleanup_artifact_directory_scopes_restore_and_generated_image_classes() {
        let storage_root = PathBuf::from("/app/backend/storage");
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();

        assert_eq!(
            cleanup_artifact_directory(
                &storage_root,
                CleanupArtifactClass::RestoreArtifact,
                user_id
            )
            .expect("restore cleanup directory"),
            PathBuf::from("/app/backend/storage/uploads")
        );
        assert_eq!(
            cleanup_artifact_directory(
                &storage_root,
                CleanupArtifactClass::UploadMediaGeneratedImage,
                user_id
            )
            .expect("generated image cleanup directory"),
            PathBuf::from("/app/backend/storage/uploads/00000000-0000-0000-0000-000000000123")
        );
    }

    #[test]
    fn restore_cleanup_plan_targets_only_user_scoped_stage_directories_without_deleting() {
        let storage_root =
            std::env::temp_dir().join(format!("blackbox-restore-cleanup-plan-{}", Uuid::new_v4()));
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        let other_user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000456").unwrap();
        let scope = cleanup_artifact_scope(
            &storage_root,
            CleanupArtifactClass::RestoreArtifact,
            user_id,
        )
        .expect("restore cleanup scope");
        std::fs::create_dir_all(&scope.directory).expect("uploads root should exist");

        let stale_stage = scope
            .directory
            .join(format!(".restore-stage-{user_id}-2026-04-01.tar.gz"));
        let fresh_backup = scope
            .directory
            .join(format!(".restore-backup-{user_id}-2026-04-02.tar.gz"));
        let other_stage = scope
            .directory
            .join(format!(".restore-stage-{other_user_id}-2026-04-01.tar.gz"));
        for dir in [&stale_stage, &fresh_backup, &other_stage] {
            std::fs::create_dir_all(dir).expect("stage dir should exist");
            std::fs::write(dir.join("image.png"), b"image").expect("stage file should exist");
            std::thread::sleep(std::time::Duration::from_millis(5));
        }
        let malformed_stage = scope
            .directory
            .join(format!(".restore-stage-{user_id}-missing-suffix"));
        std::fs::create_dir_all(&malformed_stage).expect("malformed stage dir should exist");
        std::fs::write(malformed_stage.join("image.png"), b"image")
            .expect("malformed stage file should exist");
        std::fs::write(
            scope.directory.join(".restore-stage-not-a-user.tar.gz"),
            b"file",
        )
        .expect("file should be ignored");

        let plan = plan_cleanup_candidates_for_scope(&scope, 1).expect("plan should succeed");

        assert_eq!(plan.artifact_class, CleanupArtifactClass::RestoreArtifact);
        assert_eq!(plan.owner_user_id, Some(user_id));
        assert_eq!(plan.directory, scope.directory);
        assert_eq!(plan.retained_candidates.len(), 1);
        assert_eq!(plan.removal_candidates.len(), 1);
        assert_eq!(
            names(&plan.removal_candidates),
            vec![
                stale_stage
                    .file_name()
                    .unwrap()
                    .to_string_lossy()
                    .to_string()
            ]
        );
        assert_eq!(plan.ignored_non_archive_count, 3);
        assert!(
            stale_stage.exists(),
            "planner must not delete restore stage dir"
        );
        assert!(
            fresh_backup.exists(),
            "planner must not delete retained restore backup dir"
        );
        assert!(
            other_stage.exists(),
            "other user's restore dir must not be touched"
        );
        assert!(
            malformed_stage.exists(),
            "malformed restore dir must not affect retention ordering"
        );

        let _ = std::fs::remove_dir_all(&storage_root);
    }

    #[test]
    fn generated_image_cleanup_plan_recurses_user_uploads_without_touching_plain_uploads() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-generated-cleanup-plan-{}",
            Uuid::new_v4()
        ));
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        let other_user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000456").unwrap();
        let scope = cleanup_artifact_scope(
            &storage_root,
            CleanupArtifactClass::UploadMediaGeneratedImage,
            user_id,
        )
        .expect("generated image cleanup scope");
        let month_dir = scope.directory.join("2026").join("04");
        std::fs::create_dir_all(&month_dir).expect("month dir should exist");
        let other_month_dir = storage_root
            .join("uploads")
            .join(other_user_id.to_string())
            .join("2026")
            .join("04");
        std::fs::create_dir_all(&other_month_dir).expect("other month dir should exist");

        for filename in ["00000001_generated_old.png", "00000002_generated_new.webp"] {
            std::fs::write(month_dir.join(filename), b"image").expect("image should exist");
            std::thread::sleep(std::time::Duration::from_millis(5));
        }
        std::fs::write(month_dir.join("00000003_photo.png"), b"plain upload")
            .expect("plain upload should exist");
        std::fs::write(
            other_month_dir.join("00000001_generated_other.png"),
            b"other",
        )
        .expect("other generated image should exist");

        let plan = plan_cleanup_candidates_for_scope(&scope, 1).expect("plan should succeed");

        assert_eq!(
            plan.artifact_class,
            CleanupArtifactClass::UploadMediaGeneratedImage
        );
        assert_eq!(plan.owner_user_id, Some(user_id));
        assert_eq!(plan.retained_candidates.len(), 1);
        assert_eq!(plan.removal_candidates.len(), 1);
        assert_eq!(
            names(&plan.removal_candidates),
            vec!["00000001_generated_old.png"]
        );
        assert_eq!(plan.ignored_non_archive_count, 1);
        assert!(month_dir.join("00000001_generated_old.png").exists());
        assert!(month_dir.join("00000003_photo.png").exists());
        assert!(
            other_month_dir
                .join("00000001_generated_other.png")
                .exists()
        );

        let _ = std::fs::remove_dir_all(&storage_root);
    }

    #[test]
    #[cfg(unix)]
    fn restore_cleanup_plan_ignores_symlinked_stage_leaf() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-cleanup-restore-leaf-symlink-{}",
            Uuid::new_v4()
        ));
        let outside_stage_root = std::env::temp_dir().join(format!(
            "blackbox-cleanup-restore-leaf-symlink-target-{}",
            Uuid::new_v4()
        ));
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        let scope = cleanup_artifact_scope(
            &storage_root,
            CleanupArtifactClass::RestoreArtifact,
            user_id,
        )
        .expect("restore scope should be valid");
        std::fs::create_dir_all(&scope.directory).expect("uploads root should exist");
        let stage_name = format!(".restore-stage-{user_id}-2026-04-01.tar.gz");
        let outside_stage = outside_stage_root.join(&stage_name);
        std::fs::create_dir_all(&outside_stage).expect("outside restore stage should exist");
        std::fs::write(outside_stage.join("photo.png"), b"must-survive")
            .expect("outside restore stage file should exist");
        let symlinked_stage = scope.directory.join(&stage_name);
        std::os::unix::fs::symlink(&outside_stage, &symlinked_stage)
            .expect("restore stage leaf symlink should be created");

        let plan = plan_cleanup_candidates_for_scope(&scope, 0)
            .expect("planner should ignore symlinked restore stage leaves");

        assert!(plan.directory_exists);
        assert!(plan.retained_candidates.is_empty());
        assert!(plan.removal_candidates.is_empty());
        assert_eq!(plan.ignored_non_archive_count, 1);
        assert!(
            std::fs::symlink_metadata(&symlinked_stage)
                .expect("stage symlink should remain")
                .file_type()
                .is_symlink(),
            "planner must not replace or follow a symlinked restore stage leaf"
        );
        assert!(
            outside_stage.join("photo.png").exists(),
            "planner must not collect files behind a symlinked restore stage leaf"
        );

        let report = execute_cleanup_candidate_plan(CleanupCandidatePlan {
            artifact_class: CleanupArtifactClass::RestoreArtifact,
            directory: scope.directory.clone(),
            directory_exists: true,
            owner_user_id: Some(user_id),
            keep: 0,
            retained_candidates: vec![],
            removal_candidates: vec![CleanupCandidateFile {
                filename: stage_name,
                path: symlinked_stage.clone(),
            }],
            ignored_non_archive_count: 0,
        })
        .expect("execution should skip symlinked restore stage leaf");

        assert!(report.removed_candidates.is_empty());
        assert_eq!(
            report.skipped_candidate_reasons[0].reason,
            CleanupSkipReason::NonRegularFile
        );
        assert!(
            outside_stage.join("photo.png").exists(),
            "execution must not delete through a symlinked restore stage leaf"
        );

        let _ = std::fs::remove_dir_all(&storage_root);
        let _ = std::fs::remove_dir_all(&outside_stage_root);
    }

    #[test]
    #[cfg(unix)]
    fn generated_image_cleanup_plan_ignores_symlinked_image_leaf() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-generated-leaf-symlink-plan-{}",
            Uuid::new_v4()
        ));
        let outside_generated_root = std::env::temp_dir().join(format!(
            "blackbox-generated-leaf-symlink-target-{}",
            Uuid::new_v4()
        ));
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        let scope = cleanup_artifact_scope(
            &storage_root,
            CleanupArtifactClass::UploadMediaGeneratedImage,
            user_id,
        )
        .expect("generated-image scope should be valid");
        let month_dir = scope.directory.join("2026").join("04");
        std::fs::create_dir_all(&month_dir).expect("month dir should exist");
        std::fs::create_dir_all(&outside_generated_root)
            .expect("outside generated root should exist");
        let outside_generated = outside_generated_root.join("00000001_generated_old.png");
        std::fs::write(&outside_generated, b"must-survive")
            .expect("outside generated image should exist");
        let symlinked_generated = month_dir.join("00000001_generated_old.png");
        std::os::unix::fs::symlink(&outside_generated, &symlinked_generated)
            .expect("generated image leaf symlink should be created");

        let plan = plan_cleanup_candidates_for_scope(&scope, 0)
            .expect("planner should ignore symlinked generated image leaves");

        assert!(plan.directory_exists);
        assert!(plan.retained_candidates.is_empty());
        assert!(plan.removal_candidates.is_empty());
        assert_eq!(plan.ignored_non_archive_count, 1);
        assert!(
            std::fs::symlink_metadata(&symlinked_generated)
                .expect("generated-image symlink should remain")
                .file_type()
                .is_symlink(),
            "planner must not replace or follow a symlinked generated-image leaf"
        );
        assert!(
            outside_generated.exists(),
            "planner must not collect files behind a symlinked generated-image leaf"
        );

        let report = execute_cleanup_candidate_plan(CleanupCandidatePlan {
            artifact_class: CleanupArtifactClass::UploadMediaGeneratedImage,
            directory: scope.directory.clone(),
            directory_exists: true,
            owner_user_id: Some(user_id),
            keep: 0,
            retained_candidates: vec![],
            removal_candidates: vec![CleanupCandidateFile {
                filename: "00000001_generated_old.png".to_string(),
                path: symlinked_generated.clone(),
            }],
            ignored_non_archive_count: 0,
        })
        .expect("execution should skip symlinked generated-image leaf");

        assert!(report.removed_candidates.is_empty());
        assert_eq!(
            report.skipped_candidate_reasons[0].reason,
            CleanupSkipReason::NonRegularFile
        );
        assert!(
            outside_generated.exists(),
            "execution must not delete through a symlinked generated-image leaf"
        );

        let _ = std::fs::remove_dir_all(&storage_root);
        let _ = std::fs::remove_dir_all(&outside_generated_root);
    }

    #[test]
    fn execute_cleanup_candidate_plan_removes_restore_directories_and_generated_images_with_revalidation()
     {
        let storage_root =
            std::env::temp_dir().join(format!("blackbox-cleanup-new-classes-{}", Uuid::new_v4()));
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        let restore_scope = cleanup_artifact_scope(
            &storage_root,
            CleanupArtifactClass::RestoreArtifact,
            user_id,
        )
        .expect("restore scope");
        std::fs::create_dir_all(&restore_scope.directory).expect("uploads root should exist");
        let stale_restore = restore_scope
            .directory
            .join(format!(".restore-stage-{user_id}-2026-04-01.tar.gz"));
        std::fs::create_dir_all(&stale_restore).expect("restore dir should exist");
        std::fs::write(stale_restore.join("photo.png"), b"photo").expect("photo should exist");
        let forged_restore_file = restore_scope
            .directory
            .join(format!(".restore-stage-{user_id}-2026-04-02.tar.gz"));
        std::fs::write(&forged_restore_file, b"not a dir").expect("file should exist");
        let other_user_restore = restore_scope.directory.join(format!(
            ".restore-stage-{}-2026-04-03.tar.gz",
            Uuid::parse_str("00000000-0000-0000-0000-000000000456").unwrap()
        ));
        std::fs::create_dir_all(&other_user_restore).expect("other restore dir should exist");
        let path_shaped_restore = restore_scope
            .directory
            .join(format!(".restore-stage-{user_id}-..\\2026-04-04.tar.gz"));
        std::fs::create_dir_all(&path_shaped_restore)
            .expect("path-shaped restore dir leaf should exist");

        let restore_report = execute_cleanup_candidate_plan(CleanupCandidatePlan {
            artifact_class: CleanupArtifactClass::RestoreArtifact,
            directory: restore_scope.directory.clone(),
            directory_exists: true,
            owner_user_id: Some(user_id),
            keep: 0,
            retained_candidates: vec![],
            removal_candidates: vec![
                CleanupCandidateFile {
                    filename: stale_restore
                        .file_name()
                        .unwrap()
                        .to_string_lossy()
                        .to_string(),
                    path: stale_restore.clone(),
                },
                CleanupCandidateFile {
                    filename: forged_restore_file
                        .file_name()
                        .unwrap()
                        .to_string_lossy()
                        .to_string(),
                    path: forged_restore_file.clone(),
                },
                CleanupCandidateFile {
                    filename: other_user_restore
                        .file_name()
                        .unwrap()
                        .to_string_lossy()
                        .to_string(),
                    path: other_user_restore.clone(),
                },
                CleanupCandidateFile {
                    filename: path_shaped_restore
                        .file_name()
                        .unwrap()
                        .to_string_lossy()
                        .to_string(),
                    path: path_shaped_restore.clone(),
                },
            ],
            ignored_non_archive_count: 0,
        })
        .expect("restore cleanup execution should report skips");

        assert_eq!(
            names(&restore_report.removed_candidates),
            vec![
                stale_restore
                    .file_name()
                    .unwrap()
                    .to_string_lossy()
                    .to_string()
            ]
        );
        let forged_restore_filename = forged_restore_file
            .file_name()
            .unwrap()
            .to_string_lossy()
            .to_string();
        let other_user_restore_filename = other_user_restore
            .file_name()
            .unwrap()
            .to_string_lossy()
            .to_string();
        let path_shaped_restore_filename = path_shaped_restore
            .file_name()
            .unwrap()
            .to_string_lossy()
            .to_string();
        let skipped_names = names(&restore_report.skipped_candidates);
        assert!(skipped_names.contains(&forged_restore_filename));
        assert!(skipped_names.contains(&other_user_restore_filename));
        assert!(skipped_names.contains(&path_shaped_restore_filename));
        assert_eq!(skipped_names.len(), 3);
        let mut skipped_name_reasons = restore_report
            .skipped_candidate_reasons
            .iter()
            .map(|skipped| (skipped.candidate.filename.clone(), skipped.reason))
            .collect::<Vec<_>>();
        skipped_name_reasons.sort_by(|left, right| left.0.cmp(&right.0));
        let mut expected_skipped_name_reasons = vec![
            (forged_restore_filename, CleanupSkipReason::NonRegularFile),
            (
                other_user_restore_filename,
                CleanupSkipReason::InvalidArchiveName,
            ),
            (
                path_shaped_restore_filename,
                CleanupSkipReason::InvalidArchiveName,
            ),
        ];
        expected_skipped_name_reasons.sort_by(|left, right| left.0.cmp(&right.0));
        assert_eq!(skipped_name_reasons, expected_skipped_name_reasons);
        assert!(!stale_restore.exists());
        assert!(forged_restore_file.exists());
        assert!(other_user_restore.exists());
        assert!(path_shaped_restore.exists());

        let generated_scope = cleanup_artifact_scope(
            &storage_root,
            CleanupArtifactClass::UploadMediaGeneratedImage,
            user_id,
        )
        .expect("generated scope");
        let month_dir = generated_scope.directory.join("2026").join("04");
        std::fs::create_dir_all(&month_dir).expect("month dir should exist");
        let generated = month_dir.join("00000001_generated_old.png");
        let plain = month_dir.join("00000002_photo.png");
        let path_shaped_generated = month_dir.join("00000003_generated_..\\old.png");
        std::fs::write(&generated, b"image").expect("generated image should exist");
        std::fs::write(&plain, b"plain").expect("plain image should exist");
        std::fs::write(&path_shaped_generated, b"path-shaped image")
            .expect("path-shaped generated image leaf should exist");

        let generated_report = execute_cleanup_candidate_plan(CleanupCandidatePlan {
            artifact_class: CleanupArtifactClass::UploadMediaGeneratedImage,
            directory: generated_scope.directory.clone(),
            directory_exists: true,
            owner_user_id: Some(user_id),
            keep: 0,
            retained_candidates: vec![],
            removal_candidates: vec![
                CleanupCandidateFile {
                    filename: generated.file_name().unwrap().to_string_lossy().to_string(),
                    path: generated.clone(),
                },
                CleanupCandidateFile {
                    filename: plain.file_name().unwrap().to_string_lossy().to_string(),
                    path: plain.clone(),
                },
                CleanupCandidateFile {
                    filename: path_shaped_generated
                        .file_name()
                        .unwrap()
                        .to_string_lossy()
                        .to_string(),
                    path: path_shaped_generated.clone(),
                },
            ],
            ignored_non_archive_count: 0,
        })
        .expect("generated image cleanup execution should report skips");

        assert_eq!(
            names(&generated_report.removed_candidates),
            vec!["00000001_generated_old.png"]
        );
        assert_eq!(
            names(&generated_report.skipped_candidates),
            vec!["00000002_photo.png", "00000003_generated_..\\old.png"]
        );
        assert_eq!(
            generated_report.skipped_candidate_reasons[0].reason,
            CleanupSkipReason::InvalidArchiveName
        );
        assert_eq!(
            generated_report.skipped_candidate_reasons[1].reason,
            CleanupSkipReason::InvalidArchiveName
        );
        assert!(!generated.exists());
        assert!(plain.exists());
        assert!(path_shaped_generated.exists());

        let _ = std::fs::remove_dir_all(&storage_root);
    }

    #[test]
    #[cfg(unix)]
    fn execute_cleanup_candidate_plan_rejects_symlinked_generated_image_parent() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-cleanup-generated-parent-symlink-{}",
            Uuid::new_v4()
        ));
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        let scope = cleanup_artifact_scope(
            &storage_root,
            CleanupArtifactClass::UploadMediaGeneratedImage,
            user_id,
        )
        .expect("generated scope should be valid");
        let redirect_month_dir = scope.directory.join("redirect").join("04");
        std::fs::create_dir_all(&redirect_month_dir).expect("redirect month dir should exist");
        let redirected_generated = redirect_month_dir.join("00000001_generated_old.png");
        std::fs::write(&redirected_generated, b"must-survive")
            .expect("redirected generated image should exist");
        let symlinked_year = scope.directory.join("2026");
        std::os::unix::fs::symlink(scope.directory.join("redirect"), &symlinked_year)
            .expect("generated-image parent symlink should be created");
        let candidate_path = symlinked_year.join("04").join("00000001_generated_old.png");

        let report = execute_cleanup_candidate_plan(CleanupCandidatePlan {
            artifact_class: CleanupArtifactClass::UploadMediaGeneratedImage,
            directory: scope.directory.clone(),
            directory_exists: true,
            owner_user_id: Some(user_id),
            keep: 0,
            retained_candidates: vec![],
            removal_candidates: vec![CleanupCandidateFile {
                filename: "00000001_generated_old.png".to_string(),
                path: candidate_path,
            }],
            ignored_non_archive_count: 0,
        })
        .expect("cleanup should report symlinked parent skip");

        assert!(report.removed_candidates.is_empty());
        assert_eq!(
            names(&report.skipped_candidates),
            vec!["00000001_generated_old.png"]
        );
        assert_eq!(
            report.skipped_candidate_reasons[0].reason,
            CleanupSkipReason::OutsideDirectory
        );
        assert!(
            std::fs::symlink_metadata(&symlinked_year)
                .expect("symlinked parent should remain")
                .file_type()
                .is_symlink(),
            "cleanup must not replace or follow a symlinked generated-image parent"
        );
        assert_eq!(
            std::fs::read(&redirected_generated).expect("redirected file should remain"),
            b"must-survive"
        );

        let _ = std::fs::remove_dir_all(&storage_root);
    }

    #[test]
    fn export_cleanup_plan_identifies_oldest_job_archives_without_deleting() {
        let exports_dir =
            std::env::temp_dir().join(format!("blackbox-export-cleanup-plan-{}", Uuid::new_v4()));
        std::fs::create_dir_all(&exports_dir).expect("exports dir should exist");
        let job_ids = (1..=12)
            .map(|idx| format!("00000000-0000-0000-0000-{idx:012}"))
            .collect::<Vec<_>>();

        for job_id in &job_ids {
            let file = exports_dir.join(format!("{job_id}.tar.gz"));
            std::fs::write(&file, format!("archive-{job_id}"))
                .expect("archive file should be written");
            std::thread::sleep(std::time::Duration::from_millis(5));
        }
        std::fs::write(exports_dir.join("ignore.txt"), b"ignore").expect("ignored file");
        std::fs::write(exports_dir.join("partial-export.gz"), b"ignore").expect("non tar.gz file");
        std::fs::write(exports_dir.join("manual-export.tar.gz"), b"ignore")
            .expect("non-job tar.gz file");
        std::fs::write(
            exports_dir.join("00000000-0000-0000-0000-000000000001-copy.tar.gz"),
            b"ignore",
        )
        .expect("job-copy tar.gz file");

        let plan = plan_export_cleanup_candidates(&exports_dir, 10)
            .expect("export planner should succeed");

        assert_eq!(plan.artifact_class, CleanupArtifactClass::Export);
        assert!(plan.directory_exists);
        assert_eq!(plan.keep, 10);
        assert_eq!(plan.ignored_non_archive_count, 4);
        let mut expected_removed = job_ids
            .iter()
            .take(2)
            .map(|job_id| format!("{job_id}.tar.gz"))
            .collect::<Vec<_>>();
        expected_removed.sort();
        assert_eq!(names(&plan.removal_candidates), expected_removed);
        assert_eq!(plan.retained_candidates.len(), 10);

        for job_id in &job_ids {
            assert!(
                exports_dir.join(format!("{job_id}.tar.gz")).exists(),
                "dry-run planner must not delete export {job_id}"
            );
        }
        assert!(exports_dir.join("ignore.txt").exists());
        assert!(exports_dir.join("partial-export.gz").exists());
        assert!(exports_dir.join("manual-export.tar.gz").exists());
        assert!(
            exports_dir
                .join("00000000-0000-0000-0000-000000000001-copy.tar.gz")
                .exists()
        );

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
    #[cfg(unix)]
    fn cleanup_plan_treats_symlinked_restore_scope_as_unavailable() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-cleanup-restore-root-symlink-{}",
            Uuid::new_v4()
        ));
        let outside_uploads = std::env::temp_dir().join(format!(
            "blackbox-cleanup-restore-root-symlink-target-{}",
            Uuid::new_v4()
        ));
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        let uploads_root = storage_root.join("uploads");
        let stage_name = format!(".restore-stage-{user_id}-2026-04-01.tar.gz");
        let outside_stage = outside_uploads.join(&stage_name);
        std::fs::create_dir_all(&outside_stage).expect("outside restore stage should exist");
        std::fs::write(outside_stage.join("photo.png"), b"outside-photo")
            .expect("outside restore stage file should exist");
        std::fs::create_dir_all(&storage_root).expect("storage root should exist");
        std::os::unix::fs::symlink(&outside_uploads, &uploads_root)
            .expect("uploads root symlink should be created");

        let scope = cleanup_artifact_scope(
            &storage_root,
            CleanupArtifactClass::RestoreArtifact,
            user_id,
        )
        .expect("restore cleanup scope should resolve");
        let plan = plan_cleanup_candidates_for_scope(&scope, 0)
            .expect("symlinked restore scope should be treated as unavailable, not followed");

        assert!(!plan.directory_exists);
        assert!(plan.retained_candidates.is_empty());
        assert!(plan.removal_candidates.is_empty());
        assert_eq!(plan.ignored_non_archive_count, 0);
        assert!(
            std::fs::symlink_metadata(&uploads_root)
                .expect("uploads symlink should remain")
                .file_type()
                .is_symlink(),
            "planning must not replace or follow a symlinked cleanup scope root"
        );
        assert!(
            outside_stage.join("photo.png").exists(),
            "planning must not touch files behind a symlinked cleanup scope root"
        );

        let report = execute_cleanup_candidate_plan(CleanupCandidatePlan {
            artifact_class: CleanupArtifactClass::RestoreArtifact,
            directory: uploads_root.clone(),
            directory_exists: true,
            owner_user_id: Some(user_id),
            keep: 0,
            retained_candidates: vec![],
            removal_candidates: vec![CleanupCandidateFile {
                filename: stage_name,
                path: uploads_root.join(format!(".restore-stage-{user_id}-2026-04-01.tar.gz")),
            }],
            ignored_non_archive_count: 0,
        })
        .expect("execution should skip symlinked scope root instead of deleting target");

        assert!(report.removed_candidates.is_empty());
        assert_eq!(
            report.skipped_candidate_reasons[0].reason,
            CleanupSkipReason::DirectoryUnavailable
        );
        assert!(
            outside_stage.join("photo.png").exists(),
            "execution must not delete through a symlinked cleanup scope root"
        );

        let _ = std::fs::remove_dir_all(&storage_root);
        let _ = std::fs::remove_dir_all(&outside_uploads);
    }

    #[test]
    #[cfg(unix)]
    fn cleanup_artifact_scope_rejects_symlinked_storage_root() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-cleanup-scope-root-symlink-{}",
            Uuid::new_v4()
        ));
        let outside_root = std::env::temp_dir().join(format!(
            "blackbox-cleanup-scope-root-symlink-target-{}",
            Uuid::new_v4()
        ));
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        std::fs::create_dir_all(&outside_root).expect("outside root should exist");
        std::os::unix::fs::symlink(&outside_root, &storage_root)
            .expect("storage root symlink should be created");

        let error = cleanup_artifact_scope(&storage_root, CleanupArtifactClass::Backup, user_id)
            .expect_err("symlinked storage root should be rejected");

        assert_eq!(
            error.to_string(),
            "cleanup artifact storage_root must be non-empty, non-root-only, and traversal-free"
        );
        assert!(
            std::fs::symlink_metadata(&storage_root)
                .expect("storage root symlink should remain")
                .file_type()
                .is_symlink(),
            "cleanup scope materialization must not replace or follow the symlinked storage root"
        );

        let _ = std::fs::remove_file(&storage_root);
        let _ = std::fs::remove_dir_all(&outside_root);
    }

    #[test]
    #[cfg(unix)]
    fn cleanup_plan_treats_symlinked_backup_parent_as_unavailable() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-cleanup-backup-parent-symlink-{}",
            Uuid::new_v4()
        ));
        let outside_backups = std::env::temp_dir().join(format!(
            "blackbox-cleanup-backup-parent-symlink-target-{}",
            Uuid::new_v4()
        ));
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        let outside_user_dir = outside_backups.join(user_id.to_string());
        std::fs::create_dir_all(&outside_user_dir).expect("outside backup user dir should exist");
        let outside_archive = outside_user_dir.join("2026-04-01.tar.gz");
        std::fs::write(&outside_archive, b"must-survive")
            .expect("outside backup archive should exist");
        std::fs::create_dir_all(&storage_root).expect("storage root should exist");
        let backup_parent = storage_root.join("backups");
        std::os::unix::fs::symlink(&outside_backups, &backup_parent)
            .expect("backup parent symlink should be created");

        let scope = cleanup_artifact_scope(&storage_root, CleanupArtifactClass::Backup, user_id)
            .expect("backup cleanup scope should resolve");
        let plan = plan_cleanup_candidates_for_scope(&scope, 0)
            .expect("symlinked backup parent should be treated as unavailable, not followed");

        assert!(!plan.directory_exists);
        assert!(plan.retained_candidates.is_empty());
        assert!(plan.removal_candidates.is_empty());
        assert_eq!(plan.ignored_non_archive_count, 0);
        assert!(
            std::fs::symlink_metadata(&backup_parent)
                .expect("backup parent symlink should remain")
                .file_type()
                .is_symlink(),
            "planning must not replace or follow a symlinked backup parent"
        );
        assert!(
            outside_archive.exists(),
            "planning must not collect files behind a symlinked backup parent"
        );

        let report = execute_cleanup_candidate_plan(CleanupCandidatePlan {
            artifact_class: CleanupArtifactClass::Backup,
            directory: scope.directory.clone(),
            directory_exists: true,
            owner_user_id: Some(user_id),
            keep: 0,
            retained_candidates: vec![],
            removal_candidates: vec![CleanupCandidateFile {
                filename: "2026-04-01.tar.gz".to_string(),
                path: scope.directory.join("2026-04-01.tar.gz"),
            }],
            ignored_non_archive_count: 0,
        })
        .expect("execution should skip symlinked backup parent instead of deleting target");

        assert!(report.removed_candidates.is_empty());
        assert_eq!(
            report.skipped_candidate_reasons[0].reason,
            CleanupSkipReason::DirectoryUnavailable
        );
        assert!(
            outside_archive.exists(),
            "execution must not delete through a symlinked backup parent"
        );

        let _ = std::fs::remove_dir_all(&storage_root);
        let _ = std::fs::remove_dir_all(&outside_backups);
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
        assert!(remove_cleanup_candidate_file(&regular_candidate).expect("remove should succeed"));
        assert!(!regular.exists());

        let missing_candidate = CleanupCandidateFile {
            filename: "missing.tar.gz".to_string(),
            path: root.join("missing.tar.gz"),
        };
        assert!(!remove_cleanup_candidate_file(&missing_candidate).expect("missing should be ok"));

        let dir_path = root.join("directory.tar.gz");
        std::fs::create_dir_all(&dir_path).expect("directory should exist");
        let directory_candidate = CleanupCandidateFile {
            filename: "directory.tar.gz".to_string(),
            path: dir_path.clone(),
        };
        assert!(
            !remove_cleanup_candidate_file(&directory_candidate).expect("dir should be skipped")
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
            assert!(
                !remove_cleanup_candidate_file(&symlink_candidate).expect("symlink should skip")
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
    fn execute_cleanup_candidate_plan_requires_owner_scope_before_delete() {
        let cleanup_dir = std::env::temp_dir().join(format!(
            "blackbox-cleanup-owner-required-{}",
            Uuid::new_v4()
        ));
        std::fs::create_dir_all(&cleanup_dir).expect("cleanup dir should exist");
        let stale = cleanup_dir.join("2026-04-01.tar.gz");
        std::fs::write(&stale, b"stale").expect("stale archive should exist");

        let report = execute_cleanup_candidate_plan(CleanupCandidatePlan {
            artifact_class: CleanupArtifactClass::Backup,
            directory: cleanup_dir.clone(),
            directory_exists: true,
            owner_user_id: None,
            keep: 0,
            retained_candidates: vec![],
            removal_candidates: vec![CleanupCandidateFile {
                filename: "2026-04-01.tar.gz".to_string(),
                path: stale.clone(),
            }],
            ignored_non_archive_count: 0,
        })
        .expect("unscoped cleanup plan should report skip instead of deleting");

        assert!(report.removed_candidates.is_empty());
        assert_eq!(names(&report.skipped_candidates), vec!["2026-04-01.tar.gz"]);
        assert_eq!(
            report
                .skipped_candidate_reasons
                .iter()
                .map(|skipped| skipped.reason)
                .collect::<Vec<_>>(),
            vec![CleanupSkipReason::MissingOwnerScope]
        );
        assert!(
            stale.exists(),
            "cleanup execution must not delete without same-user owner scope"
        );
        let observation = cleanup_execution_safety_observation(&report);
        assert!(!observation.owner_scope_enforced);
        assert!(!observation.filesystem_side_safety_ready);

        let _ = std::fs::remove_dir_all(&cleanup_dir);
    }

    #[test]
    fn execute_cleanup_candidate_plan_rejects_stale_missing_directory_plan_before_delete() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-cleanup-stale-missing-directory-execute-{}",
            Uuid::new_v4()
        ));
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        let scope = cleanup_artifact_scope(&storage_root, CleanupArtifactClass::Backup, user_id)
            .expect("scope should be valid");
        std::fs::create_dir_all(&scope.directory).expect("backup dir should exist");
        let stale = scope.directory.join("2026-04-01.tar.gz");
        std::fs::write(&stale, b"must-survive")
            .expect("stale archive should be present despite stale plan flag");

        let report = execute_cleanup_candidate_plan(CleanupCandidatePlan {
            artifact_class: CleanupArtifactClass::Backup,
            directory: scope.directory.clone(),
            directory_exists: false,
            owner_user_id: Some(user_id),
            keep: 0,
            retained_candidates: vec![],
            removal_candidates: vec![CleanupCandidateFile {
                filename: "2026-04-01.tar.gz".to_string(),
                path: stale.clone(),
            }],
            ignored_non_archive_count: 0,
        })
        .expect("stale missing-directory plan should report skip instead of deleting");

        assert!(report.removed_candidates.is_empty());
        assert_eq!(names(&report.skipped_candidates), vec!["2026-04-01.tar.gz"]);
        assert_eq!(
            report.skipped_candidate_reasons[0].reason,
            CleanupSkipReason::DirectoryUnavailable
        );
        assert!(
            stale.exists(),
            "cleanup execution must not delete files from a plan that recorded directory_exists=false"
        );

        let _ = std::fs::remove_dir_all(&storage_root);
    }

    #[test]
    fn quarantine_cleanup_candidate_plan_rejects_stale_missing_directory_plan_before_move() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-cleanup-stale-missing-directory-quarantine-{}",
            Uuid::new_v4()
        ));
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        let scope = cleanup_artifact_scope(&storage_root, CleanupArtifactClass::Backup, user_id)
            .expect("scope should be valid");
        std::fs::create_dir_all(&scope.directory).expect("backup dir should exist");
        let stale = scope.directory.join("2026-04-01.tar.gz");
        std::fs::write(&stale, b"must-survive")
            .expect("stale archive should be present despite stale plan flag");
        let quarantine_dir = storage_root
            .join(".cleanup-quarantine")
            .join(user_id.to_string())
            .join("backup");

        let report = quarantine_cleanup_candidate_plan(CleanupCandidatePlan {
            artifact_class: CleanupArtifactClass::Backup,
            directory: scope.directory.clone(),
            directory_exists: false,
            owner_user_id: Some(user_id),
            keep: 0,
            retained_candidates: vec![],
            removal_candidates: vec![CleanupCandidateFile {
                filename: "2026-04-01.tar.gz".to_string(),
                path: stale.clone(),
            }],
            ignored_non_archive_count: 0,
        })
        .expect("stale missing-directory plan should report skip instead of moving");

        assert!(report.quarantined_candidates.is_empty());
        assert_eq!(names(&report.skipped_candidates), vec!["2026-04-01.tar.gz"]);
        assert_eq!(
            report.skipped_candidate_reasons[0].reason,
            CleanupSkipReason::DirectoryUnavailable
        );
        assert!(
            stale.exists(),
            "cleanup quarantine must not move files from a plan that recorded directory_exists=false"
        );
        assert!(
            !quarantine_dir.join("2026-04-01.tar.gz").exists(),
            "cleanup quarantine must not materialize a stale-plan quarantine target"
        );

        let _ = std::fs::remove_dir_all(&storage_root);
    }

    #[test]
    fn preview_cleanup_quarantine_targets_plans_scoped_backup_without_moving_or_creating_dirs() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-cleanup-quarantine-preview-{}",
            Uuid::new_v4()
        ));
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        let scope = cleanup_artifact_scope(&storage_root, CleanupArtifactClass::Backup, user_id)
            .expect("scope should be valid");
        std::fs::create_dir_all(&scope.directory).expect("user backup dir should exist");
        let stale = scope.directory.join("2026-04-01.tar.gz");
        let fresh = scope.directory.join("2026-04-02.tar.gz");
        std::fs::write(&stale, b"stale").expect("stale archive should be written");
        std::fs::write(&fresh, b"fresh").expect("fresh archive should be written");

        let quarantine_dir = storage_root
            .join(".cleanup-quarantine")
            .join(user_id.to_string())
            .join("backup");
        let plan = plan_cleanup_candidates_for_scope(&scope, 1).expect("plan should succeed");
        let preview =
            preview_cleanup_quarantine_targets(plan).expect("quarantine preview should succeed");

        assert_eq!(preview.artifact_class, CleanupArtifactClass::Backup);
        assert_eq!(preview.owner_user_id, Some(user_id));
        assert_eq!(preview.directory, scope.directory);
        assert_eq!(preview.keep, 1);
        assert_eq!(preview.quarantine_directory, quarantine_dir);
        assert_eq!(preview.planned_quarantine_candidates.len(), 1);
        assert!(preview.skipped_candidates.is_empty());
        assert_eq!(
            names(&preview.retained_candidates),
            vec!["2026-04-02.tar.gz"]
        );
        assert_eq!(
            preview.planned_quarantine_candidates[0].original.path,
            stale
        );
        assert_eq!(
            preview.planned_quarantine_candidates[0].quarantined.path,
            preview.quarantine_directory.join("2026-04-01.tar.gz")
        );
        assert!(preview.preview_only);
        assert_eq!(
            preview.stop_line,
            CLEANUP_QUARANTINE_TARGET_PREVIEW_STOP_LINE
        );
        assert!(preview.stop_line.contains("without creating directories"));
        assert!(preview.stop_line.contains("moving files"));
        assert!(preview.stop_line.contains("cleanup handoff"));
        assert!(preview.stop_line.contains("storage/artifact ownership"));
        assert!(preview.stop_line.contains("Phase 5"));
        assert!(preview.stop_line.contains("retiring Python"));
        assert!(
            stale.exists(),
            "quarantine preview must not move the source"
        );
        assert!(fresh.exists(), "retained archive must remain in place");
        assert!(
            !preview.quarantine_directory.exists(),
            "preview must not create the quarantine directory"
        );

        let _ = std::fs::remove_dir_all(&storage_root);
    }

    #[test]
    fn preview_cleanup_quarantine_targets_skips_existing_quarantine_target() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-cleanup-quarantine-preview-target-{}",
            Uuid::new_v4()
        ));
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        let scope = cleanup_artifact_scope(&storage_root, CleanupArtifactClass::Backup, user_id)
            .expect("scope should be valid");
        std::fs::create_dir_all(&scope.directory).expect("user backup dir should exist");
        let stale = scope.directory.join("2026-04-01.tar.gz");
        std::fs::write(&stale, b"stale").expect("stale archive should be written");
        let quarantine_dir = storage_root
            .join(".cleanup-quarantine")
            .join(user_id.to_string())
            .join("backup");
        std::fs::create_dir_all(&quarantine_dir).expect("quarantine dir should exist");
        let existing_target = quarantine_dir.join("2026-04-01.tar.gz");
        std::fs::write(&existing_target, b"existing")
            .expect("existing quarantine target should be written");

        let plan = plan_cleanup_candidates_for_scope(&scope, 0).expect("plan should succeed");
        let preview =
            preview_cleanup_quarantine_targets(plan).expect("quarantine preview should succeed");

        assert!(preview.planned_quarantine_candidates.is_empty());
        assert_eq!(
            names(&preview.skipped_candidates),
            vec!["2026-04-01.tar.gz"]
        );
        assert_eq!(
            preview.skipped_candidate_reasons[0].reason,
            CleanupSkipReason::QuarantineTargetExists
        );
        assert!(
            stale.exists(),
            "preview must not move source on target conflict"
        );
        assert_eq!(
            std::fs::read(&existing_target).expect("target should remain"),
            b"existing"
        );

        let _ = std::fs::remove_dir_all(&storage_root);
    }

    #[cfg(unix)]
    #[test]
    fn preview_cleanup_quarantine_targets_rejects_symlinked_quarantine_parent() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-cleanup-quarantine-preview-parent-symlink-{}",
            Uuid::new_v4()
        ));
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        let scope = cleanup_artifact_scope(&storage_root, CleanupArtifactClass::Backup, user_id)
            .expect("scope should be valid");
        std::fs::create_dir_all(&scope.directory).expect("user backup dir should exist");
        let stale = scope.directory.join("2026-04-01.tar.gz");
        std::fs::write(&stale, b"stale").expect("stale archive should be written");
        let quarantine_user_dir = storage_root
            .join(".cleanup-quarantine")
            .join(user_id.to_string());
        std::fs::create_dir_all(&quarantine_user_dir).expect("quarantine user dir should exist");
        let outside_target = std::env::temp_dir().join(format!(
            "blackbox-cleanup-quarantine-preview-parent-target-{}",
            Uuid::new_v4()
        ));
        std::fs::create_dir_all(&outside_target).expect("outside target should exist");
        let quarantine_parent_symlink = quarantine_user_dir.join("backup");
        std::os::unix::fs::symlink(&outside_target, &quarantine_parent_symlink)
            .expect("quarantine parent symlink should be created");

        let plan = plan_cleanup_candidates_for_scope(&scope, 0).expect("plan should succeed");
        let preview =
            preview_cleanup_quarantine_targets(plan).expect("quarantine preview should succeed");

        assert!(preview.planned_quarantine_candidates.is_empty());
        assert_eq!(
            names(&preview.skipped_candidates),
            vec!["2026-04-01.tar.gz"]
        );
        assert_eq!(
            preview.skipped_candidate_reasons[0].reason,
            CleanupSkipReason::OutsideDirectory
        );
        assert!(
            std::fs::symlink_metadata(&quarantine_parent_symlink)
                .expect("quarantine parent symlink should remain")
                .file_type()
                .is_symlink(),
            "preview must not replace the symlinked parent"
        );
        assert!(stale.exists(), "preview must not move source");
        assert!(
            !outside_target.join("2026-04-01.tar.gz").exists(),
            "preview must not follow a symlinked quarantine parent outside storage"
        );

        let _ = std::fs::remove_dir_all(&storage_root);
        let _ = std::fs::remove_dir_all(&outside_target);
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
    fn quarantine_cleanup_candidate_plan_moves_and_restores_scoped_backup_without_handoff_claims() {
        let storage_root =
            std::env::temp_dir().join(format!("blackbox-cleanup-quarantine-{}", Uuid::new_v4()));
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        let scope = cleanup_artifact_scope(&storage_root, CleanupArtifactClass::Backup, user_id)
            .expect("scope should be valid");
        std::fs::create_dir_all(&scope.directory).expect("user backup dir should exist");
        let stale = scope.directory.join("2026-04-01.tar.gz");
        let fresh = scope.directory.join("2026-04-02.tar.gz");
        std::fs::write(&stale, b"stale").expect("stale archive should be written");
        std::fs::write(&fresh, b"fresh").expect("fresh archive should be written");

        let quarantine_dir = storage_root
            .join(".cleanup-quarantine")
            .join(user_id.to_string())
            .join("backup");
        let plan = plan_cleanup_candidates_for_scope(&scope, 1).expect("plan should succeed");
        assert_eq!(
            cleanup_quarantine_directory(&plan).expect("quarantine dir should resolve"),
            quarantine_dir
        );

        let quarantine_report =
            quarantine_cleanup_candidate_plan(plan).expect("quarantine should succeed");

        assert_eq!(
            quarantine_report.artifact_class,
            CleanupArtifactClass::Backup
        );
        assert_eq!(quarantine_report.owner_user_id, Some(user_id));
        assert_eq!(quarantine_report.quarantined_candidates.len(), 1);
        assert!(quarantine_report.skipped_candidates.is_empty());
        assert_eq!(
            names(&quarantine_report.retained_candidates),
            vec!["2026-04-02.tar.gz"]
        );
        assert!(!stale.exists(), "quarantined original path should move out");
        assert!(
            quarantine_dir.join("2026-04-01.tar.gz").exists(),
            "quarantine target should contain moved candidate"
        );
        assert!(fresh.exists(), "retained archive must remain in place");
        assert!(
            quarantine_report
                .stop_line
                .contains("does not prove old-cleaner disablement")
                && quarantine_report.stop_line.contains("cleanup handoff")
                && quarantine_report
                    .stop_line
                    .contains("storage/artifact handoff")
                && quarantine_report.stop_line.contains("broad /api cutover")
                && quarantine_report.stop_line.contains("Python retirement")
        );

        let restore_report = restore_quarantined_cleanup_candidates(&quarantine_report)
            .expect("restore should succeed");

        assert!(restore_report.rollback_drill_ready);
        assert_eq!(
            names(&restore_report.restored_candidates),
            vec!["2026-04-01.tar.gz"]
        );
        assert!(restore_report.skipped_candidates.is_empty());
        assert!(
            stale.exists(),
            "rollback drill should restore original path"
        );
        assert!(
            !quarantine_dir.join("2026-04-01.tar.gz").exists(),
            "quarantine target should move back to original path"
        );
        assert_eq!(
            restore_report.stop_line,
            CLEANUP_QUARANTINE_ROLLBACK_DRILL_STOP_LINE
        );

        let _ = std::fs::remove_dir_all(&storage_root);
    }

    #[test]
    fn quarantine_cleanup_candidate_plan_skips_existing_directory_quarantine_target() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-cleanup-quarantine-directory-target-{}",
            Uuid::new_v4()
        ));
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        let scope = cleanup_artifact_scope(
            &storage_root,
            CleanupArtifactClass::RestoreArtifact,
            user_id,
        )
        .expect("restore scope should be valid");
        std::fs::create_dir_all(&scope.directory).expect("uploads root should exist");
        let stage_name = format!(".restore-stage-{user_id}-2026-04-01.tar.gz");
        let stale_stage = scope.directory.join(&stage_name);
        std::fs::create_dir_all(&stale_stage).expect("restore stage should exist");
        std::fs::write(stale_stage.join("image.png"), b"source-stage")
            .expect("restore stage content should exist");
        let quarantine_dir = storage_root
            .join(".cleanup-quarantine")
            .join(user_id.to_string())
            .join("restore_artifact");
        let quarantine_target = quarantine_dir.join(&stage_name);
        std::fs::create_dir_all(&quarantine_target)
            .expect("pre-existing quarantine directory target should exist");

        let report = quarantine_cleanup_candidate_plan(CleanupCandidatePlan {
            artifact_class: CleanupArtifactClass::RestoreArtifact,
            directory: scope.directory.clone(),
            directory_exists: true,
            owner_user_id: Some(user_id),
            keep: 0,
            retained_candidates: vec![],
            removal_candidates: vec![CleanupCandidateFile {
                filename: stage_name,
                path: stale_stage.clone(),
            }],
            ignored_non_archive_count: 0,
        })
        .expect("quarantine should report skip");

        assert!(report.quarantined_candidates.is_empty());
        assert_eq!(
            report.skipped_candidate_reasons[0].reason,
            CleanupSkipReason::QuarantineTargetExists
        );
        assert!(
            stale_stage.join("image.png").exists(),
            "source restore stage must remain after quarantine target conflict"
        );
        assert!(
            !quarantine_target.join("image.png").exists(),
            "existing empty quarantine directory must not be replaced by source stage"
        );

        let _ = std::fs::remove_dir_all(&storage_root);
    }

    #[test]
    #[cfg(unix)]
    fn quarantine_cleanup_candidate_plan_skips_broken_symlink_quarantine_target() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-cleanup-quarantine-target-symlink-{}",
            Uuid::new_v4()
        ));
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        let scope = cleanup_artifact_scope(&storage_root, CleanupArtifactClass::Backup, user_id)
            .expect("scope should be valid");
        std::fs::create_dir_all(&scope.directory).expect("user backup dir should exist");
        let stale = scope.directory.join("2026-04-01.tar.gz");
        std::fs::write(&stale, b"stale").expect("stale archive should be written");
        let quarantine_dir = storage_root
            .join(".cleanup-quarantine")
            .join(user_id.to_string())
            .join("backup");
        std::fs::create_dir_all(&quarantine_dir).expect("quarantine dir should exist");
        let broken_target = storage_root.join("missing-quarantine-target.tar.gz");
        let quarantine_symlink = quarantine_dir.join("2026-04-01.tar.gz");
        std::os::unix::fs::symlink(&broken_target, &quarantine_symlink)
            .expect("broken quarantine target symlink should be created");

        let report = quarantine_cleanup_candidate_plan(CleanupCandidatePlan {
            artifact_class: CleanupArtifactClass::Backup,
            directory: scope.directory.clone(),
            directory_exists: true,
            owner_user_id: Some(user_id),
            keep: 0,
            retained_candidates: vec![],
            removal_candidates: vec![CleanupCandidateFile {
                filename: "2026-04-01.tar.gz".to_string(),
                path: stale.clone(),
            }],
            ignored_non_archive_count: 0,
        })
        .expect("quarantine should report skip");

        assert!(report.quarantined_candidates.is_empty());
        assert_eq!(names(&report.skipped_candidates), vec!["2026-04-01.tar.gz"]);
        assert_eq!(
            report.skipped_candidate_reasons[0].reason,
            CleanupSkipReason::QuarantineTargetExists
        );
        assert!(stale.exists(), "source archive must remain in place");
        assert!(
            std::fs::symlink_metadata(&quarantine_symlink)
                .expect("quarantine symlink should remain")
                .file_type()
                .is_symlink(),
            "quarantine must not replace a broken symlink leaf"
        );
        assert!(
            !broken_target.exists(),
            "test target remains broken; no write should follow it"
        );

        let _ = std::fs::remove_dir_all(&storage_root);
    }

    #[test]
    #[cfg(unix)]
    fn quarantine_cleanup_candidate_plan_skips_symlinked_quarantine_parent() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-cleanup-quarantine-parent-symlink-{}",
            Uuid::new_v4()
        ));
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        let scope = cleanup_artifact_scope(&storage_root, CleanupArtifactClass::Backup, user_id)
            .expect("scope should be valid");
        std::fs::create_dir_all(&scope.directory).expect("user backup dir should exist");
        let stale = scope.directory.join("2026-04-01.tar.gz");
        std::fs::write(&stale, b"stale").expect("stale archive should be written");

        let quarantine_user_dir = storage_root
            .join(".cleanup-quarantine")
            .join(user_id.to_string());
        std::fs::create_dir_all(&quarantine_user_dir).expect("quarantine user dir should exist");
        let outside_target = std::env::temp_dir().join(format!(
            "blackbox-cleanup-quarantine-parent-target-{}",
            Uuid::new_v4()
        ));
        std::fs::create_dir_all(&outside_target).expect("outside target should exist");
        let quarantine_parent_symlink = quarantine_user_dir.join("backup");
        std::os::unix::fs::symlink(&outside_target, &quarantine_parent_symlink)
            .expect("quarantine parent symlink should be created");

        let report = quarantine_cleanup_candidate_plan(CleanupCandidatePlan {
            artifact_class: CleanupArtifactClass::Backup,
            directory: scope.directory.clone(),
            directory_exists: true,
            owner_user_id: Some(user_id),
            keep: 0,
            retained_candidates: vec![],
            removal_candidates: vec![CleanupCandidateFile {
                filename: "2026-04-01.tar.gz".to_string(),
                path: stale.clone(),
            }],
            ignored_non_archive_count: 0,
        })
        .expect("quarantine should report skip");

        assert!(report.quarantined_candidates.is_empty());
        assert_eq!(names(&report.skipped_candidates), vec!["2026-04-01.tar.gz"]);
        assert_eq!(
            report.skipped_candidate_reasons[0].reason,
            CleanupSkipReason::OutsideDirectory
        );
        assert!(stale.exists(), "source archive must remain in place");
        assert!(
            std::fs::symlink_metadata(&quarantine_parent_symlink)
                .expect("quarantine parent symlink should remain")
                .file_type()
                .is_symlink(),
            "quarantine must not replace the symlinked parent"
        );
        assert!(
            !outside_target.join("2026-04-01.tar.gz").exists(),
            "quarantine must not follow a symlinked parent outside storage"
        );

        let _ = std::fs::remove_dir_all(&storage_root);
        let _ = std::fs::remove_dir_all(&outside_target);
    }

    #[test]
    fn quarantine_cleanup_candidate_plan_preserves_forged_outside_scope_candidate() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-cleanup-quarantine-forged-{}",
            Uuid::new_v4()
        ));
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

        let report = quarantine_cleanup_candidate_plan(CleanupCandidatePlan {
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
        .expect("forged candidate should be skipped instead of quarantined");

        assert!(report.quarantined_candidates.is_empty());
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
            "quarantine execution must re-check candidate confinement before move"
        );

        let _ = std::fs::remove_dir_all(&storage_root);
    }

    #[test]
    fn restore_quarantined_cleanup_candidates_skips_existing_directory_restore_target() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-cleanup-quarantine-restore-directory-conflict-{}",
            Uuid::new_v4()
        ));
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        let scope = cleanup_artifact_scope(
            &storage_root,
            CleanupArtifactClass::RestoreArtifact,
            user_id,
        )
        .expect("restore scope should be valid");
        std::fs::create_dir_all(&scope.directory).expect("uploads root should exist");
        let stage_name = format!(".restore-stage-{user_id}-2026-04-01.tar.gz");
        let stage = scope.directory.join(&stage_name);
        std::fs::create_dir_all(&stage).expect("restore stage should exist");
        std::fs::write(stage.join("image.png"), b"quarantine-copy")
            .expect("restore stage content should exist");
        let plan = plan_cleanup_candidates_for_scope(&scope, 0).expect("plan should succeed");
        let report = quarantine_cleanup_candidate_plan(plan).expect("quarantine should succeed");
        assert_eq!(report.quarantined_candidates.len(), 1);
        assert!(!stage.exists());
        std::fs::create_dir_all(&stage).expect("conflicting restore target dir should exist");

        let restore_report =
            restore_quarantined_cleanup_candidates(&report).expect("restore should report skip");

        assert!(!restore_report.rollback_drill_ready);
        assert!(restore_report.restored_candidates.is_empty());
        assert_eq!(
            restore_report.skipped_candidate_reasons[0].reason,
            CleanupSkipReason::RestoreTargetExists
        );
        assert!(
            report.quarantined_candidates[0]
                .quarantined
                .path
                .join("image.png")
                .exists(),
            "conflicted restore must leave quarantine directory copy intact"
        );
        assert!(
            !stage.join("image.png").exists(),
            "existing empty restore directory must not be replaced by quarantine copy"
        );

        let _ = std::fs::remove_dir_all(&storage_root);
    }

    #[test]
    fn restore_quarantined_cleanup_candidates_skips_existing_restore_target() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-cleanup-quarantine-restore-conflict-{}",
            Uuid::new_v4()
        ));
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        let scope = cleanup_artifact_scope(
            &storage_root,
            CleanupArtifactClass::UploadMediaGeneratedImage,
            user_id,
        )
        .expect("generated-image scope should be valid");
        let month_dir = scope.directory.join("2026").join("04");
        std::fs::create_dir_all(&month_dir).expect("month dir should exist");
        let generated = month_dir.join("00000001_generated_old.png");
        std::fs::write(&generated, b"generated").expect("generated image should be written");
        let plan = plan_cleanup_candidates_for_scope(&scope, 0).expect("plan should succeed");
        let report = quarantine_cleanup_candidate_plan(plan).expect("quarantine should succeed");
        assert_eq!(report.quarantined_candidates.len(), 1);
        assert!(!generated.exists());
        std::fs::write(&generated, b"conflicting-new-file")
            .expect("conflicting restore target should be written");

        let restore_report =
            restore_quarantined_cleanup_candidates(&report).expect("restore should report skip");

        assert!(!restore_report.rollback_drill_ready);
        assert!(restore_report.restored_candidates.is_empty());
        assert_eq!(
            names(&restore_report.skipped_candidates),
            vec!["00000001_generated_old.png"]
        );
        assert_eq!(
            restore_report.skipped_candidate_reasons[0].reason,
            CleanupSkipReason::RestoreTargetExists
        );
        assert!(
            report.quarantined_candidates[0].quarantined.path.exists(),
            "conflicted restore must leave quarantine copy intact"
        );

        let _ = std::fs::remove_dir_all(&storage_root);
    }

    #[test]
    fn restore_quarantined_cleanup_candidates_rejects_missing_owner_before_target_conflict() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-cleanup-quarantine-restore-missing-owner-{}",
            Uuid::new_v4()
        ));
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        let scope = cleanup_artifact_scope(&storage_root, CleanupArtifactClass::Backup, user_id)
            .expect("scope should be valid");
        std::fs::create_dir_all(&scope.directory).expect("backup scope should exist");
        let restore_target = scope.directory.join("2026-04-01.tar.gz");
        std::fs::write(&restore_target, b"existing-target")
            .expect("existing restore target should be present");
        let quarantine_dir = storage_root.join(".cleanup-quarantine-missing-owner");
        std::fs::create_dir_all(&quarantine_dir).expect("quarantine dir should exist");
        let quarantine_copy = quarantine_dir.join("2026-04-01.tar.gz");
        std::fs::write(&quarantine_copy, b"quarantine-copy").expect("quarantine copy should exist");

        let report = CleanupQuarantineReport {
            artifact_class: CleanupArtifactClass::Backup,
            directory: scope.directory.clone(),
            owner_user_id: None,
            keep: 0,
            quarantine_directory: quarantine_dir,
            retained_candidates: vec![],
            quarantined_candidates: vec![CleanupQuarantinedCandidate {
                original: CleanupCandidateFile {
                    filename: "2026-04-01.tar.gz".to_string(),
                    path: restore_target.clone(),
                },
                quarantined: CleanupCandidateFile {
                    filename: "2026-04-01.tar.gz".to_string(),
                    path: quarantine_copy.clone(),
                },
            }],
            skipped_candidates: vec![],
            skipped_candidate_reasons: vec![],
            ignored_non_archive_count: 0,
            stop_line: CLEANUP_QUARANTINE_ROLLBACK_DRILL_STOP_LINE.to_string(),
        };

        let restore_report =
            restore_quarantined_cleanup_candidates(&report).expect("restore should report skip");

        assert!(!restore_report.rollback_drill_ready);
        assert!(restore_report.restored_candidates.is_empty());
        assert_eq!(
            names(&restore_report.skipped_candidates),
            vec!["2026-04-01.tar.gz"]
        );
        assert_eq!(
            restore_report.skipped_candidate_reasons[0].reason,
            CleanupSkipReason::MissingOwnerScope,
            "rollback restore must reject missing owner identity before target-path conflicts"
        );
        assert_eq!(
            std::fs::read(&restore_target).expect("existing restore target should remain"),
            b"existing-target"
        );
        assert!(
            quarantine_copy.exists(),
            "missing-owner rollback report must leave quarantine copy intact"
        );

        let _ = std::fs::remove_dir_all(&storage_root);
    }

    #[test]
    fn restore_quarantined_cleanup_candidates_recreates_missing_generated_image_parent() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-cleanup-quarantine-restore-missing-parent-{}",
            Uuid::new_v4()
        ));
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        let scope = cleanup_artifact_scope(
            &storage_root,
            CleanupArtifactClass::UploadMediaGeneratedImage,
            user_id,
        )
        .expect("generated-image scope should be valid");
        let year_dir = scope.directory.join("2026");
        let month_dir = year_dir.join("04");
        std::fs::create_dir_all(&month_dir).expect("month dir should exist");
        let generated = month_dir.join("00000001_generated_old.png");
        std::fs::write(&generated, b"generated").expect("generated image should be written");

        let plan = plan_cleanup_candidates_for_scope(&scope, 0).expect("plan should succeed");
        let report = quarantine_cleanup_candidate_plan(plan).expect("quarantine should succeed");
        assert_eq!(report.quarantined_candidates.len(), 1);
        assert!(!generated.exists());

        std::fs::remove_dir(&month_dir).expect("empty original month dir should be removable");
        std::fs::remove_dir(&year_dir).expect("empty original year dir should be removable");

        let restore_report =
            restore_quarantined_cleanup_candidates(&report).expect("restore should succeed");

        assert!(
            restore_report.rollback_drill_ready,
            "rollback restore should recreate missing generated-image parents safely"
        );
        assert_eq!(
            names(&restore_report.restored_candidates),
            vec!["00000001_generated_old.png"]
        );
        assert!(restore_report.skipped_candidates.is_empty());
        assert_eq!(
            std::fs::read(&generated).expect("generated image should be restored"),
            b"generated"
        );
        assert!(
            !report.quarantined_candidates[0].quarantined.path.exists(),
            "successful restore should move the quarantine copy back to original path"
        );
        assert_eq!(
            restore_report.stop_line,
            CLEANUP_QUARANTINE_ROLLBACK_DRILL_STOP_LINE
        );

        let _ = std::fs::remove_dir_all(&storage_root);
    }

    #[test]
    #[cfg(unix)]
    fn restore_quarantined_cleanup_candidates_skips_broken_symlink_restore_target() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-cleanup-quarantine-restore-symlink-{}",
            Uuid::new_v4()
        ));
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        let scope = cleanup_artifact_scope(
            &storage_root,
            CleanupArtifactClass::UploadMediaGeneratedImage,
            user_id,
        )
        .expect("generated-image scope should be valid");
        let month_dir = scope.directory.join("2026").join("04");
        std::fs::create_dir_all(&month_dir).expect("month dir should exist");
        let generated = month_dir.join("00000001_generated_old.png");
        std::fs::write(&generated, b"generated").expect("generated image should be written");
        let plan = plan_cleanup_candidates_for_scope(&scope, 0).expect("plan should succeed");
        let report = quarantine_cleanup_candidate_plan(plan).expect("quarantine should succeed");
        assert_eq!(report.quarantined_candidates.len(), 1);
        assert!(!generated.exists());
        let broken_target = storage_root.join("missing-restore-target.png");
        std::os::unix::fs::symlink(&broken_target, &generated)
            .expect("broken restore target symlink should be created");

        let restore_report =
            restore_quarantined_cleanup_candidates(&report).expect("restore should report skip");

        assert!(!restore_report.rollback_drill_ready);
        assert!(restore_report.restored_candidates.is_empty());
        assert_eq!(
            names(&restore_report.skipped_candidates),
            vec!["00000001_generated_old.png"]
        );
        assert_eq!(
            restore_report.skipped_candidate_reasons[0].reason,
            CleanupSkipReason::RestoreTargetExists
        );
        assert!(
            std::fs::symlink_metadata(&generated)
                .expect("restore target symlink should remain")
                .file_type()
                .is_symlink(),
            "rollback restore must not replace a broken symlink leaf"
        );
        assert!(
            report.quarantined_candidates[0].quarantined.path.exists(),
            "skipped restore must leave quarantine copy intact"
        );
        assert!(
            !broken_target.exists(),
            "test target remains broken; no restore should follow it"
        );

        let _ = std::fs::remove_dir_all(&storage_root);
    }

    #[test]
    #[cfg(unix)]
    fn restore_quarantined_cleanup_candidates_skips_symlinked_restore_parent() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-cleanup-quarantine-restore-parent-symlink-{}",
            Uuid::new_v4()
        ));
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        let scope = cleanup_artifact_scope(
            &storage_root,
            CleanupArtifactClass::UploadMediaGeneratedImage,
            user_id,
        )
        .expect("generated-image scope should be valid");
        let month_dir = scope.directory.join("2026").join("04");
        std::fs::create_dir_all(&month_dir).expect("month dir should exist");
        let generated = month_dir.join("00000001_generated_old.png");
        std::fs::write(&generated, b"generated").expect("generated image should be written");

        let plan = plan_cleanup_candidates_for_scope(&scope, 0).expect("plan should succeed");
        let report = quarantine_cleanup_candidate_plan(plan).expect("quarantine should succeed");
        assert_eq!(report.quarantined_candidates.len(), 1);
        assert!(!generated.exists());

        std::fs::remove_dir(&month_dir).expect("empty original month dir should be removable");
        let redirect_dir = scope.directory.join("redirect");
        std::fs::create_dir_all(&redirect_dir).expect("redirect dir should exist");
        std::os::unix::fs::symlink(&redirect_dir, &month_dir)
            .expect("restore parent symlink should be created");

        let restore_report =
            restore_quarantined_cleanup_candidates(&report).expect("restore should report skip");

        assert!(!restore_report.rollback_drill_ready);
        assert!(restore_report.restored_candidates.is_empty());
        assert_eq!(
            names(&restore_report.skipped_candidates),
            vec!["00000001_generated_old.png"]
        );
        assert_eq!(
            restore_report.skipped_candidate_reasons[0].reason,
            CleanupSkipReason::OutsideDirectory
        );
        assert!(
            std::fs::symlink_metadata(&month_dir)
                .expect("restore parent symlink should remain")
                .file_type()
                .is_symlink(),
            "restore must not replace or follow a symlinked original parent"
        );
        assert!(
            report.quarantined_candidates[0].quarantined.path.exists(),
            "skipped restore must leave quarantine copy intact"
        );
        assert!(
            !redirect_dir.join("00000001_generated_old.png").exists(),
            "restore must not write through the symlinked parent"
        );

        let _ = std::fs::remove_dir_all(&storage_root);
    }

    #[test]
    #[cfg(unix)]
    fn restore_quarantined_cleanup_candidates_rejects_symlinked_restore_parent_before_target_conflict()
     {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-cleanup-quarantine-restore-parent-symlink-conflict-{}",
            Uuid::new_v4()
        ));
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        let scope = cleanup_artifact_scope(
            &storage_root,
            CleanupArtifactClass::UploadMediaGeneratedImage,
            user_id,
        )
        .expect("generated-image scope should be valid");
        let month_dir = scope.directory.join("2026").join("04");
        std::fs::create_dir_all(&month_dir).expect("month dir should exist");
        let generated = month_dir.join("00000001_generated_old.png");
        std::fs::write(&generated, b"generated").expect("generated image should be written");

        let plan = plan_cleanup_candidates_for_scope(&scope, 0).expect("plan should succeed");
        let report = quarantine_cleanup_candidate_plan(plan).expect("quarantine should succeed");
        assert_eq!(report.quarantined_candidates.len(), 1);
        assert!(!generated.exists());

        std::fs::remove_dir(&month_dir).expect("empty original month dir should be removable");
        let redirect_dir = scope.directory.join("redirect-with-conflict");
        std::fs::create_dir_all(&redirect_dir).expect("redirect dir should exist");
        std::fs::write(redirect_dir.join("00000001_generated_old.png"), b"conflict")
            .expect("redirected conflict should exist");
        std::os::unix::fs::symlink(&redirect_dir, &month_dir)
            .expect("restore parent symlink should be created");

        let restore_report =
            restore_quarantined_cleanup_candidates(&report).expect("restore should report skip");

        assert!(!restore_report.rollback_drill_ready);
        assert!(restore_report.restored_candidates.is_empty());
        assert_eq!(
            names(&restore_report.skipped_candidates),
            vec!["00000001_generated_old.png"]
        );
        assert_eq!(
            restore_report.skipped_candidate_reasons[0].reason,
            CleanupSkipReason::OutsideDirectory,
            "rollback restore must reject a symlinked original parent before target-path conflicts"
        );
        assert!(
            std::fs::symlink_metadata(&month_dir)
                .expect("restore parent symlink should remain")
                .file_type()
                .is_symlink(),
            "restore must not replace or follow a symlinked original parent"
        );
        assert!(
            report.quarantined_candidates[0].quarantined.path.exists(),
            "skipped restore must leave quarantine copy intact"
        );
        assert_eq!(
            std::fs::read(redirect_dir.join("00000001_generated_old.png"))
                .expect("redirected conflict should remain"),
            b"conflict"
        );

        let _ = std::fs::remove_dir_all(&storage_root);
    }

    #[test]
    fn restore_quarantined_cleanup_candidates_revalidates_quarantine_source_scope() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-cleanup-quarantine-forged-restore-{}",
            Uuid::new_v4()
        ));
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        let scope = cleanup_artifact_scope(&storage_root, CleanupArtifactClass::Backup, user_id)
            .expect("scope should be valid");
        std::fs::create_dir_all(&scope.directory).expect("backup scope should exist");

        let outside_quarantine_dir = storage_root
            .join("forged-outside-quarantine")
            .join(user_id.to_string());
        std::fs::create_dir_all(&outside_quarantine_dir)
            .expect("outside quarantine dir should exist");
        let outside_quarantine_copy = outside_quarantine_dir.join("2026-04-01.tar.gz");
        std::fs::write(&outside_quarantine_copy, b"must-not-restore")
            .expect("outside quarantine copy should exist");
        let restore_target = scope.directory.join("2026-04-01.tar.gz");
        let real_quarantine_dir = storage_root
            .join(".cleanup-quarantine")
            .join(user_id.to_string())
            .join("backup");
        std::fs::create_dir_all(&real_quarantine_dir).expect("real quarantine dir should exist");

        let report = CleanupQuarantineReport {
            artifact_class: CleanupArtifactClass::Backup,
            directory: scope.directory.clone(),
            owner_user_id: Some(user_id),
            keep: 0,
            quarantine_directory: real_quarantine_dir,
            retained_candidates: vec![],
            quarantined_candidates: vec![CleanupQuarantinedCandidate {
                original: CleanupCandidateFile {
                    filename: "2026-04-01.tar.gz".to_string(),
                    path: restore_target.clone(),
                },
                quarantined: CleanupCandidateFile {
                    filename: "2026-04-01.tar.gz".to_string(),
                    path: outside_quarantine_copy.clone(),
                },
            }],
            skipped_candidates: vec![],
            skipped_candidate_reasons: vec![],
            ignored_non_archive_count: 0,
            stop_line: CLEANUP_QUARANTINE_ROLLBACK_DRILL_STOP_LINE.to_string(),
        };

        let restore_report =
            restore_quarantined_cleanup_candidates(&report).expect("restore should report skip");

        assert!(!restore_report.rollback_drill_ready);
        assert!(restore_report.restored_candidates.is_empty());
        assert_eq!(
            names(&restore_report.skipped_candidates),
            vec!["2026-04-01.tar.gz"]
        );
        assert_eq!(
            restore_report.skipped_candidate_reasons[0].reason,
            CleanupSkipReason::OutsideDirectory
        );
        assert!(
            outside_quarantine_copy.exists(),
            "forged outside quarantine source must stay in place"
        );
        assert!(
            !restore_target.exists(),
            "restore must not materialize original path from an outside quarantine source"
        );

        let _ = std::fs::remove_dir_all(&storage_root);
    }

    #[test]
    #[cfg(unix)]
    fn restore_quarantined_cleanup_candidates_rejects_symlinked_quarantine_directory() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-cleanup-quarantine-source-root-symlink-{}",
            Uuid::new_v4()
        ));
        let outside_quarantine_dir = std::env::temp_dir().join(format!(
            "blackbox-cleanup-quarantine-source-root-target-{}",
            Uuid::new_v4()
        ));
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        let scope = cleanup_artifact_scope(&storage_root, CleanupArtifactClass::Backup, user_id)
            .expect("scope should be valid");
        std::fs::create_dir_all(&scope.directory).expect("backup scope should exist");

        let expected_quarantine_dir = storage_root
            .join(".cleanup-quarantine")
            .join(user_id.to_string())
            .join("backup");
        std::fs::create_dir_all(
            expected_quarantine_dir
                .parent()
                .expect("quarantine user dir"),
        )
        .expect("quarantine user dir should exist");
        std::fs::create_dir_all(&outside_quarantine_dir)
            .expect("outside quarantine target should exist");
        std::os::unix::fs::symlink(&outside_quarantine_dir, &expected_quarantine_dir)
            .expect("expected quarantine directory symlink should be created");

        let quarantine_copy = expected_quarantine_dir.join("2026-04-01.tar.gz");
        std::fs::write(
            outside_quarantine_dir.join("2026-04-01.tar.gz"),
            b"must-not-restore",
        )
        .expect("outside quarantine copy should exist");
        let restore_target = scope.directory.join("2026-04-01.tar.gz");
        let report = CleanupQuarantineReport {
            artifact_class: CleanupArtifactClass::Backup,
            directory: scope.directory.clone(),
            owner_user_id: Some(user_id),
            keep: 0,
            quarantine_directory: expected_quarantine_dir.clone(),
            retained_candidates: vec![],
            quarantined_candidates: vec![CleanupQuarantinedCandidate {
                original: CleanupCandidateFile {
                    filename: "2026-04-01.tar.gz".to_string(),
                    path: restore_target.clone(),
                },
                quarantined: CleanupCandidateFile {
                    filename: "2026-04-01.tar.gz".to_string(),
                    path: quarantine_copy.clone(),
                },
            }],
            skipped_candidates: vec![],
            skipped_candidate_reasons: vec![],
            ignored_non_archive_count: 0,
            stop_line: CLEANUP_QUARANTINE_ROLLBACK_DRILL_STOP_LINE.to_string(),
        };

        let restore_report =
            restore_quarantined_cleanup_candidates(&report).expect("restore should report skip");

        assert!(!restore_report.rollback_drill_ready);
        assert!(restore_report.restored_candidates.is_empty());
        assert_eq!(
            names(&restore_report.skipped_candidates),
            vec!["2026-04-01.tar.gz"]
        );
        assert_eq!(
            restore_report.skipped_candidate_reasons[0].reason,
            CleanupSkipReason::OutsideDirectory,
            "rollback restore must reject a symlinked quarantine source root"
        );
        assert!(
            std::fs::symlink_metadata(&expected_quarantine_dir)
                .expect("quarantine directory symlink should remain")
                .file_type()
                .is_symlink(),
            "restore must not replace or follow the symlinked quarantine directory"
        );
        assert!(
            outside_quarantine_dir.join("2026-04-01.tar.gz").exists(),
            "forged quarantine source behind a symlink must stay in place"
        );
        assert!(
            !restore_target.exists(),
            "restore must not materialize original path from a symlinked quarantine source"
        );

        let _ = std::fs::remove_dir_all(&storage_root);
        let _ = std::fs::remove_dir_all(&outside_quarantine_dir);
    }

    #[test]
    fn restore_quarantined_cleanup_candidates_rejects_wrong_quarantine_owner_root() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-cleanup-quarantine-wrong-owner-root-{}",
            Uuid::new_v4()
        ));
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        let other_user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000456").unwrap();
        let scope = cleanup_artifact_scope(&storage_root, CleanupArtifactClass::Backup, user_id)
            .expect("scope should be valid");
        std::fs::create_dir_all(&scope.directory).expect("backup scope should exist");

        let wrong_quarantine_dir = storage_root
            .join(".cleanup-quarantine")
            .join(other_user_id.to_string())
            .join("backup");
        std::fs::create_dir_all(&wrong_quarantine_dir)
            .expect("wrong-owner quarantine dir should exist");
        let wrong_quarantine_copy = wrong_quarantine_dir.join("2026-04-01.tar.gz");
        std::fs::write(&wrong_quarantine_copy, b"must-not-restore")
            .expect("wrong-owner quarantine copy should exist");
        let restore_target = scope.directory.join("2026-04-01.tar.gz");

        let report = CleanupQuarantineReport {
            artifact_class: CleanupArtifactClass::Backup,
            directory: scope.directory.clone(),
            owner_user_id: Some(user_id),
            keep: 0,
            quarantine_directory: wrong_quarantine_dir,
            retained_candidates: vec![],
            quarantined_candidates: vec![CleanupQuarantinedCandidate {
                original: CleanupCandidateFile {
                    filename: "2026-04-01.tar.gz".to_string(),
                    path: restore_target.clone(),
                },
                quarantined: CleanupCandidateFile {
                    filename: "2026-04-01.tar.gz".to_string(),
                    path: wrong_quarantine_copy.clone(),
                },
            }],
            skipped_candidates: vec![],
            skipped_candidate_reasons: vec![],
            ignored_non_archive_count: 0,
            stop_line: CLEANUP_QUARANTINE_ROLLBACK_DRILL_STOP_LINE.to_string(),
        };

        let restore_report =
            restore_quarantined_cleanup_candidates(&report).expect("restore should report skip");

        assert!(!restore_report.rollback_drill_ready);
        assert!(restore_report.restored_candidates.is_empty());
        assert_eq!(
            names(&restore_report.skipped_candidates),
            vec!["2026-04-01.tar.gz"]
        );
        assert_eq!(
            restore_report.skipped_candidate_reasons[0].reason,
            CleanupSkipReason::OutsideDirectory
        );
        assert!(
            wrong_quarantine_copy.exists(),
            "wrong-owner quarantine source must stay in place"
        );
        assert!(
            !restore_target.exists(),
            "restore must not materialize original path from a wrong-owner quarantine root"
        );

        let _ = std::fs::remove_dir_all(&storage_root);
    }

    #[test]
    fn restore_quarantined_cleanup_candidates_rejects_wrong_source_before_target_conflict() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-cleanup-quarantine-wrong-source-conflict-{}",
            Uuid::new_v4()
        ));
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        let other_user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000456").unwrap();
        let scope = cleanup_artifact_scope(&storage_root, CleanupArtifactClass::Backup, user_id)
            .expect("scope should be valid");
        std::fs::create_dir_all(&scope.directory).expect("backup scope should exist");
        let restore_target = scope.directory.join("2026-04-01.tar.gz");
        std::fs::write(&restore_target, b"existing-target")
            .expect("existing restore target should be present");

        let wrong_quarantine_dir = storage_root
            .join(".cleanup-quarantine")
            .join(other_user_id.to_string())
            .join("backup");
        std::fs::create_dir_all(&wrong_quarantine_dir)
            .expect("wrong-owner quarantine dir should exist");
        let wrong_quarantine_copy = wrong_quarantine_dir.join("2026-04-01.tar.gz");
        std::fs::write(&wrong_quarantine_copy, b"must-not-restore")
            .expect("wrong-owner quarantine copy should exist");

        let report = CleanupQuarantineReport {
            artifact_class: CleanupArtifactClass::Backup,
            directory: scope.directory.clone(),
            owner_user_id: Some(user_id),
            keep: 0,
            quarantine_directory: wrong_quarantine_dir,
            retained_candidates: vec![],
            quarantined_candidates: vec![CleanupQuarantinedCandidate {
                original: CleanupCandidateFile {
                    filename: "2026-04-01.tar.gz".to_string(),
                    path: restore_target.clone(),
                },
                quarantined: CleanupCandidateFile {
                    filename: "2026-04-01.tar.gz".to_string(),
                    path: wrong_quarantine_copy.clone(),
                },
            }],
            skipped_candidates: vec![],
            skipped_candidate_reasons: vec![],
            ignored_non_archive_count: 0,
            stop_line: CLEANUP_QUARANTINE_ROLLBACK_DRILL_STOP_LINE.to_string(),
        };

        let restore_report =
            restore_quarantined_cleanup_candidates(&report).expect("restore should report skip");

        assert!(!restore_report.rollback_drill_ready);
        assert!(restore_report.restored_candidates.is_empty());
        assert_eq!(
            names(&restore_report.skipped_candidates),
            vec!["2026-04-01.tar.gz"]
        );
        assert_eq!(
            restore_report.skipped_candidate_reasons[0].reason,
            CleanupSkipReason::OutsideDirectory,
            "rollback restore must reject the wrong quarantine source before target-path conflicts"
        );
        assert_eq!(
            std::fs::read(&restore_target).expect("existing restore target should remain"),
            b"existing-target"
        );
        assert!(
            wrong_quarantine_copy.exists(),
            "wrong-owner quarantine source must stay in place"
        );

        let _ = std::fs::remove_dir_all(&storage_root);
    }

    #[test]
    fn restore_quarantined_cleanup_candidates_rejects_wrong_generated_quarantine_relative_path() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-cleanup-quarantine-wrong-generated-relative-{}",
            Uuid::new_v4()
        ));
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        let scope = cleanup_artifact_scope(
            &storage_root,
            CleanupArtifactClass::UploadMediaGeneratedImage,
            user_id,
        )
        .expect("generated-image scope should be valid");
        std::fs::create_dir_all(&scope.directory).expect("generated-image scope should exist");

        let quarantine_dir = storage_root
            .join(".cleanup-quarantine")
            .join(user_id.to_string())
            .join("upload_media_generated_image");
        let wrong_relative_dir = quarantine_dir.join("wrong").join("04");
        std::fs::create_dir_all(&wrong_relative_dir)
            .expect("wrong relative quarantine dir should exist");
        let wrong_quarantine_copy = wrong_relative_dir.join("00000001_generated_old.png");
        std::fs::write(&wrong_quarantine_copy, b"must-not-restore")
            .expect("wrong relative quarantine copy should exist");
        let restore_target = scope
            .directory
            .join("2026")
            .join("04")
            .join("00000001_generated_old.png");
        std::fs::create_dir_all(restore_target.parent().expect("restore target parent"))
            .expect("restore target parent should exist");

        let report = CleanupQuarantineReport {
            artifact_class: CleanupArtifactClass::UploadMediaGeneratedImage,
            directory: scope.directory.clone(),
            owner_user_id: Some(user_id),
            keep: 0,
            quarantine_directory: quarantine_dir,
            retained_candidates: vec![],
            quarantined_candidates: vec![CleanupQuarantinedCandidate {
                original: CleanupCandidateFile {
                    filename: "00000001_generated_old.png".to_string(),
                    path: restore_target.clone(),
                },
                quarantined: CleanupCandidateFile {
                    filename: "00000001_generated_old.png".to_string(),
                    path: wrong_quarantine_copy.clone(),
                },
            }],
            skipped_candidates: vec![],
            skipped_candidate_reasons: vec![],
            ignored_non_archive_count: 0,
            stop_line: CLEANUP_QUARANTINE_ROLLBACK_DRILL_STOP_LINE.to_string(),
        };

        let restore_report =
            restore_quarantined_cleanup_candidates(&report).expect("restore should report skip");

        assert!(!restore_report.rollback_drill_ready);
        assert!(restore_report.restored_candidates.is_empty());
        assert_eq!(
            names(&restore_report.skipped_candidates),
            vec!["00000001_generated_old.png"]
        );
        assert_eq!(
            restore_report.skipped_candidate_reasons[0].reason,
            CleanupSkipReason::OutsideDirectory
        );
        assert!(
            wrong_quarantine_copy.exists(),
            "wrong relative quarantine source must stay in place"
        );
        assert!(
            !restore_target.exists(),
            "restore must not materialize original path from a wrong generated-image quarantine path"
        );

        let _ = std::fs::remove_dir_all(&storage_root);
    }

    #[test]
    fn cleanup_execution_safety_observation_records_filesystem_nonclaims() {
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        let cleanup_dir = PathBuf::from(format!("/storage/backups/{user_id}"));
        let report = CleanupExecutionReport {
            artifact_class: CleanupArtifactClass::Backup,
            directory: cleanup_dir.clone(),
            owner_user_id: Some(user_id),
            keep: 7,
            retained_candidates: vec![CleanupCandidateFile {
                filename: "2026-04-03.tar.gz".to_string(),
                path: cleanup_dir.join("2026-04-03.tar.gz"),
            }],
            removed_candidates: vec![CleanupCandidateFile {
                filename: "2026-04-01.tar.gz".to_string(),
                path: cleanup_dir.join("2026-04-01.tar.gz"),
            }],
            skipped_candidates: vec![CleanupCandidateFile {
                filename: "2026-04-02.tar.gz".to_string(),
                path: cleanup_dir.join("nested/2026-04-02.tar.gz"),
            }],
            skipped_candidate_reasons: vec![CleanupSkippedCandidate {
                candidate: CleanupCandidateFile {
                    filename: "2026-04-02.tar.gz".to_string(),
                    path: cleanup_dir.join("nested/2026-04-02.tar.gz"),
                },
                reason: CleanupSkipReason::OutsideDirectory,
            }],
            ignored_non_archive_count: 0,
        };

        let observation = cleanup_execution_safety_observation(&report);

        assert!(!observation.duplicate_deletion_observed);
        assert!(observation.no_duplicate_deletion_observed);
        assert!(!observation.visibility_orphan_observed);
        assert!(observation.removed_candidate_paths_unique);
        assert!(observation.removed_candidates_confined_to_scope);
        assert!(observation.owner_scope_enforced);
        assert_eq!(observation.outside_scope_skip_count, 1);
        assert!(observation.filesystem_side_safety_ready);
        assert_eq!(
            observation.orphan_metadata_check_status,
            "not_applicable_filesystem_archive_retention"
        );
        assert!(
            observation
                .observation
                .contains("does not prove DB metadata orphan absence")
        );
        assert_eq!(
            observation.stop_line,
            CLEANUP_EXECUTION_SAFETY_OBSERVATION_STOP_LINE
        );
        assert!(
            observation.stop_line.contains("old-cleaner disablement")
                && observation.stop_line.contains("cleanup handoff")
                && observation.stop_line.contains("storage/artifact handoff")
                && observation.stop_line.contains("broad /api cutover")
                && observation.stop_line.contains("Python retirement"),
            "safety observation must preserve cleanup non-claims"
        );
    }

    #[test]
    fn cleanup_execution_safety_observation_requires_candidate_evidence() {
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        let cleanup_dir = PathBuf::from(format!("/storage/backups/{user_id}"));
        let report = CleanupExecutionReport {
            artifact_class: CleanupArtifactClass::Backup,
            directory: cleanup_dir,
            owner_user_id: Some(user_id),
            keep: 7,
            retained_candidates: vec![],
            removed_candidates: vec![],
            skipped_candidates: vec![],
            skipped_candidate_reasons: vec![],
            ignored_non_archive_count: 0,
        };

        let observation = cleanup_execution_safety_observation(&report);

        assert!(observation.removed_candidate_paths_unique);
        assert!(observation.removed_candidates_confined_to_scope);
        assert!(observation.owner_scope_enforced);
        assert!(
            !observation.filesystem_side_safety_ready,
            "empty cleanup execution reports must not count as filesystem-side safety evidence"
        );
        assert!(
            observation.stop_line.contains("cleanup handoff")
                && observation.stop_line.contains("Python retirement"),
            "empty safety observation must preserve cleanup non-claims"
        );
    }

    #[test]
    fn cleanup_execution_safety_observation_rejects_wrong_artifact_parent_scope() {
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        let restore_stage = format!(".restore-stage-{user_id}-2026-04-01.tar.gz");
        let cases = [
            (
                CleanupArtifactClass::Backup,
                PathBuf::from(format!("/storage/{user_id}")),
                "2026-04-01.tar.gz".to_string(),
                "backup cleanup safety evidence must come from a backups/<owner> directory",
            ),
            (
                CleanupArtifactClass::Export,
                PathBuf::from(format!("/storage/{user_id}")),
                "2026-04-01.tar.gz".to_string(),
                "export cleanup safety evidence must come from an exports/<owner> directory",
            ),
            (
                CleanupArtifactClass::RestoreArtifact,
                PathBuf::from("/storage/restores"),
                restore_stage,
                "restore cleanup safety evidence must come from an uploads directory",
            ),
            (
                CleanupArtifactClass::UploadMediaGeneratedImage,
                PathBuf::from(format!("/storage/generated/{user_id}")),
                "00000001_generated_old.png".to_string(),
                "generated-image cleanup safety evidence must come from an uploads/<owner> directory",
            ),
        ];

        for (artifact_class, cleanup_dir, filename, failure_message) in cases {
            let report = CleanupExecutionReport {
                artifact_class,
                directory: cleanup_dir.clone(),
                owner_user_id: Some(user_id),
                keep: 7,
                retained_candidates: vec![],
                removed_candidates: vec![CleanupCandidateFile {
                    filename: filename.clone(),
                    path: cleanup_dir.join(filename),
                }],
                skipped_candidates: vec![],
                skipped_candidate_reasons: vec![],
                ignored_non_archive_count: 0,
            };

            let observation = cleanup_execution_safety_observation(&report);

            assert!(!observation.owner_scope_enforced, "{failure_message}");
            assert!(!observation.filesystem_side_safety_ready);
            assert!(
                observation.stop_line.contains("cleanup handoff")
                    && observation.stop_line.contains("Python retirement"),
                "artifact parent scope safety observation must preserve cleanup non-claims"
            );
        }
    }

    #[test]
    fn cleanup_execution_safety_observation_rejects_invalid_archive_owner_names() {
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        let cleanup_dir = PathBuf::from(format!("/storage/backups/{user_id}"));
        let report = CleanupExecutionReport {
            artifact_class: CleanupArtifactClass::Backup,
            directory: cleanup_dir.clone(),
            owner_user_id: Some(user_id),
            keep: 7,
            retained_candidates: vec![],
            removed_candidates: vec![CleanupCandidateFile {
                filename: "..\\2026-04-01.tar.gz".to_string(),
                path: cleanup_dir.join("..\\2026-04-01.tar.gz"),
            }],
            skipped_candidates: vec![],
            skipped_candidate_reasons: vec![],
            ignored_non_archive_count: 0,
        };

        let observation = cleanup_execution_safety_observation(&report);

        assert!(
            !observation.owner_scope_enforced,
            "invalid backup/export cleanup names must not count as owner-scoped"
        );
        assert!(!observation.filesystem_side_safety_ready);
        assert!(
            observation.stop_line.contains("cleanup handoff")
                && observation.stop_line.contains("Python retirement"),
            "archive safety observation must preserve cleanup non-claims"
        );
    }

    #[test]
    fn cleanup_execution_safety_observation_rejects_path_shaped_restore_owner_names() {
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        let cleanup_dir = PathBuf::from("/storage/uploads");
        let report = CleanupExecutionReport {
            artifact_class: CleanupArtifactClass::RestoreArtifact,
            directory: cleanup_dir.clone(),
            owner_user_id: Some(user_id),
            keep: 7,
            retained_candidates: vec![],
            removed_candidates: vec![CleanupCandidateFile {
                filename: format!(".restore-stage-{user_id}-2026-04-01.tar.gz"),
                path: cleanup_dir.join(format!(".restore-stage-{user_id}-2026-04-01.tar.gz")),
            }],
            skipped_candidates: vec![CleanupCandidateFile {
                filename: format!(".restore-stage-{user_id}-..\\2026-04-02.tar.gz"),
                path: cleanup_dir.join(format!(".restore-stage-{user_id}-..\\2026-04-02.tar.gz")),
            }],
            skipped_candidate_reasons: vec![CleanupSkippedCandidate {
                candidate: CleanupCandidateFile {
                    filename: format!(".restore-stage-{user_id}-..\\2026-04-02.tar.gz"),
                    path: cleanup_dir
                        .join(format!(".restore-stage-{user_id}-..\\2026-04-02.tar.gz")),
                },
                reason: CleanupSkipReason::InvalidArchiveName,
            }],
            ignored_non_archive_count: 0,
        };

        let observation = cleanup_execution_safety_observation(&report);

        assert!(
            !observation.owner_scope_enforced,
            "separator-bearing restore cleanup candidates must not count as owner-scoped"
        );
        assert!(!observation.filesystem_side_safety_ready);
        assert!(
            observation.stop_line.contains("cleanup handoff")
                && observation.stop_line.contains("Python retirement"),
            "restore safety observation must preserve cleanup non-claims"
        );
    }

    #[test]
    fn cleanup_execution_safety_observation_flags_duplicate_paths_without_orphan_overclaim() {
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        let cleanup_dir = PathBuf::from(format!("/storage/uploads/{user_id}"));
        let duplicate = CleanupCandidateFile {
            filename: "00000001_generated_old.png".to_string(),
            path: cleanup_dir.join("2026/04/00000001_generated_old.png"),
        };
        let report = CleanupExecutionReport {
            artifact_class: CleanupArtifactClass::UploadMediaGeneratedImage,
            directory: cleanup_dir,
            owner_user_id: Some(user_id),
            keep: 100,
            retained_candidates: vec![],
            removed_candidates: vec![duplicate.clone(), duplicate],
            skipped_candidates: vec![],
            skipped_candidate_reasons: vec![],
            ignored_non_archive_count: 0,
        };

        let observation = cleanup_execution_safety_observation(&report);

        assert!(observation.duplicate_deletion_observed);
        assert!(!observation.no_duplicate_deletion_observed);
        assert!(!observation.removed_candidate_paths_unique);
        assert!(observation.removed_candidates_confined_to_scope);
        assert!(observation.owner_scope_enforced);
        assert!(!observation.filesystem_side_safety_ready);
        assert!(!observation.visibility_orphan_observed);
        assert_eq!(
            observation.orphan_metadata_check_status,
            "not_checked_metadata_visibility_not_proven"
        );
        assert!(
            observation
                .stop_line
                .contains("does not prove DB metadata orphan absence")
        );
    }

    #[test]
    fn cleanup_execution_safety_observation_rejects_generated_parent_dir_paths() {
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        let cleanup_dir = PathBuf::from(format!("/storage/uploads/{user_id}"));
        let report = CleanupExecutionReport {
            artifact_class: CleanupArtifactClass::UploadMediaGeneratedImage,
            directory: cleanup_dir.clone(),
            owner_user_id: Some(user_id),
            keep: 100,
            retained_candidates: vec![],
            removed_candidates: vec![CleanupCandidateFile {
                filename: "00000001_generated_old.png".to_string(),
                path: cleanup_dir
                    .join("..")
                    .join(user_id.to_string())
                    .join("2026/04/00000001_generated_old.png"),
            }],
            skipped_candidates: vec![],
            skipped_candidate_reasons: vec![],
            ignored_non_archive_count: 0,
        };

        let observation = cleanup_execution_safety_observation(&report);

        assert!(
            !observation.removed_candidates_confined_to_scope,
            "parent-dir generated-image report paths must not count as scope-confined"
        );
        assert!(!observation.filesystem_side_safety_ready);
        assert!(
            observation.stop_line.contains("cleanup handoff")
                && observation.stop_line.contains("Python retirement"),
            "generated-image safety observation must preserve cleanup non-claims"
        );
    }

    #[test]
    fn cleanup_execution_safety_observation_rejects_invalid_generated_owner_names() {
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        let cleanup_dir = PathBuf::from(format!("/storage/uploads/{user_id}"));
        let report = CleanupExecutionReport {
            artifact_class: CleanupArtifactClass::UploadMediaGeneratedImage,
            directory: cleanup_dir.clone(),
            owner_user_id: Some(user_id),
            keep: 100,
            retained_candidates: vec![],
            removed_candidates: vec![CleanupCandidateFile {
                filename: "00000001_generated_..\\old.png".to_string(),
                path: cleanup_dir.join("2026/04/00000001_generated_..\\old.png"),
            }],
            skipped_candidates: vec![],
            skipped_candidate_reasons: vec![],
            ignored_non_archive_count: 0,
        };

        let observation = cleanup_execution_safety_observation(&report);

        assert!(
            !observation.owner_scope_enforced,
            "invalid generated-image cleanup names must not count as owner-scoped"
        );
        assert!(!observation.filesystem_side_safety_ready);
        assert!(
            observation.stop_line.contains("cleanup handoff")
                && observation.stop_line.contains("Python retirement"),
            "generated-image safety observation must preserve cleanup non-claims"
        );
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
    fn execute_cleanup_candidate_plan_rejects_wrong_artifact_parent_before_delete() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-cleanup-wrong-artifact-parent-{}",
            Uuid::new_v4()
        ));
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        let cleanup_dir = storage_root.join(user_id.to_string());
        std::fs::create_dir_all(&cleanup_dir).expect("wrong artifact parent dir should exist");
        let archive = cleanup_dir.join("2026-04-01.tar.gz");
        std::fs::write(&archive, b"must-survive").expect("wrong-parent archive should be written");

        let report = execute_cleanup_candidate_plan(CleanupCandidatePlan {
            artifact_class: CleanupArtifactClass::Backup,
            directory: cleanup_dir.clone(),
            directory_exists: true,
            owner_user_id: Some(user_id),
            keep: 0,
            retained_candidates: vec![],
            removal_candidates: vec![CleanupCandidateFile {
                filename: "2026-04-01.tar.gz".to_string(),
                path: archive.clone(),
            }],
            ignored_non_archive_count: 0,
        })
        .expect("wrong-parent candidate should be skipped instead of deleted");

        assert!(report.removed_candidates.is_empty());
        assert_eq!(names(&report.skipped_candidates), vec!["2026-04-01.tar.gz"]);
        assert_eq!(
            report
                .skipped_candidate_reasons
                .iter()
                .map(|skipped| skipped.reason)
                .collect::<Vec<_>>(),
            vec![CleanupSkipReason::DirectoryUnavailable]
        );
        assert!(
            archive.exists(),
            "cleanup execution must not delete from a non-backups artifact parent"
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
        let path_shaped_archive = scope.directory.join("..\\2026-04-02.tar.gz");
        std::fs::write(&path_shaped_archive, b"path-shaped archive")
            .expect("path-shaped archive leaf should exist");
        let separator_only_archive = scope.directory.join(".tar.gz");
        std::fs::write(&separator_only_archive, b"separator-only archive")
            .expect("separator-only archive leaf should exist");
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
                    filename: "..\\2026-04-02.tar.gz".to_string(),
                    path: path_shaped_archive.clone(),
                },
                CleanupCandidateFile {
                    filename: ".tar.gz".to_string(),
                    path: separator_only_archive.clone(),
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
        let skipped_names = names(&report.skipped_candidates);
        assert!(skipped_names.contains(&"2026-04-02.tar.gz".to_string()));
        assert!(skipped_names.contains(&"..\\2026-04-02.tar.gz".to_string()));
        assert!(skipped_names.contains(&".tar.gz".to_string()));
        assert_eq!(skipped_names.len(), 3);
        let mut skipped_name_reasons = report
            .skipped_candidate_reasons
            .iter()
            .map(|skipped| (skipped.candidate.filename.clone(), skipped.reason))
            .collect::<Vec<_>>();
        skipped_name_reasons.sort_by(|left, right| left.0.cmp(&right.0));
        assert_eq!(
            skipped_name_reasons,
            vec![
                (
                    "..\\2026-04-02.tar.gz".to_string(),
                    CleanupSkipReason::InvalidArchiveName
                ),
                (".tar.gz".to_string(), CleanupSkipReason::InvalidArchiveName),
                (
                    "2026-04-02.tar.gz".to_string(),
                    CleanupSkipReason::CandidatePathMismatch
                )
            ]
        );
        assert!(
            non_archive.exists(),
            "cleanup execution must re-check candidate basename and archive shape before deletion"
        );
        assert!(
            path_shaped_archive.exists(),
            "cleanup execution must reject path-shaped archive candidate names before deletion"
        );
        assert!(
            separator_only_archive.exists(),
            "cleanup execution must reject separator-only archive candidate names before deletion"
        );
        assert!(!archive.exists());

        let _ = std::fs::remove_dir_all(&storage_root);
    }
}
