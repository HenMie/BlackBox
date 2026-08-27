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

pub const CLEANUP_RETENTION_PREVIEW_STOP_LINE: &str =
    "Retention preview is non-mutating and restricted to the selected user and artifact class.";
pub const CLEANUP_EXECUTION_SAFETY_OBSERVATION_STOP_LINE: &str =
    "Cleanup reports path confinement, owner scope, duplicate deletes, and skipped files.";
pub const CLEANUP_QUARANTINE_ROLLBACK_DRILL_STOP_LINE: &str =
    "Quarantine restore revalidates every source and target path before moving files.";
pub const CLEANUP_QUARANTINE_TARGET_PREVIEW_STOP_LINE: &str =
    "Quarantine preview validates targets without creating directories or moving files.";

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
    if let Some(owner_user_id) = owner_user_id
        && !cleanup_report_directory_shape_matches_artifact_class(
            artifact_class,
            directory,
            owner_user_id,
        )
    {
        return Ok(Some(CleanupSkipReason::DirectoryUnavailable));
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
    let cleanup_execution_observed =
        !report.removed_candidates.is_empty() || !report.skipped_candidates.is_empty();
    CleanupExecutionSafetyObservation {
        duplicate_deletion_observed: !no_duplicate_deletion_observed,
        no_duplicate_deletion_observed,
        visibility_orphan_observed: false,
        removed_candidate_paths_unique,
        removed_candidates_confined_to_scope,
        owner_scope_enforced,
        outside_scope_skip_count,
        filesystem_side_safety_ready: cleanup_execution_observed
            && removed_candidate_paths_unique
            && removed_candidates_confined_to_scope
            && owner_scope_enforced,
        orphan_metadata_check_status,
        observation: "Cleanup execution records filesystem safety, removed-path confinement, same-user scope, and duplicate-delete signals".to_string(),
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
