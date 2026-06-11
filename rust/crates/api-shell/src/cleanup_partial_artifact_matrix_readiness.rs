use std::collections::BTreeSet;

use serde::{Deserialize, Serialize};

use crate::async_job_export_history::ExportArtifactCleanupEvidenceContract;
use crate::backup_export_archive_storage_readiness::{
    current_backup_artifact_archive_evidence, current_export_artifact_archive_evidence,
};
use crate::backup_list::BackupArtifactCleanupEvidenceContract;
use crate::cleanup_handoff_evidence::{
    CLEANUP_PARTIAL_ARTIFACT_WRITE_MATRIX_STOP_LINE, CleanupArtifactWriteObservation,
    CleanupPartialArtifactWriteMatrixArtifactStatus, CleanupPartialArtifactWriteMatrixContract,
    CleanupPartialArtifactWriteObservationContract,
};
use crate::cleanup_partial_artifact_matrix::{
    CleanupPartialArtifactEvidenceMatrixRequest,
    materialize_cleanup_partial_artifact_evidence_matrix,
};
use crate::media_generated_image_storage_readiness::current_upload_media_generated_image_cleanup_evidence;
use crate::media_upload::UploadMediaGeneratedImageCleanupEvidenceContract;
use crate::restore_archive::{
    RESTORE_ROLLBACK_DISCOVERABILITY_STOP_LINE, RESTORE_UPLOAD_POST_STAGE_VISIBILITY_STOP_LINE,
    RestoreArchivePreflight, RestoreArtifactCleanupEvidenceContract,
    RestoreArtifactCleanupEvidenceRequest, RestoreImportNormalizationPlan, RestoreImportTableRows,
    RestoreUploadPostStageVisibilityPlan, RestoreUploadRollbackDiscoverabilityPlan,
    materialize_restore_artifact_cleanup_evidence, restore_artifact_summary_ref_shape_ready,
};

pub const CLEANUP_PARTIAL_ARTIFACT_MATRIX_READINESS_STOP_LINE: &str = "Cleanup partial artifact matrix readiness is Rust materialized all-class write/discover evidence only: it binds current backup_artifact, export_artifact, restore_artifact, and upload_media_generated_image cleanup evidence plus current blocker refs, but it does not prove old-owner stop-writing, prove old-cleaner disablement, prove rollback discoverability after real handoff, approve external storage sign-off, complete cleanup handoff, transfer storage/artifact ownership, flip route-owner manifest storage ownership, broaden /api, complete Phase 5, or retire Python.";

const REQUIRED_ARTIFACT_CLASSES: [&str; 4] = [
    "backup_artifact",
    "export_artifact",
    "restore_artifact",
    "upload_media_generated_image",
];

const REQUIRED_MISSING_PRIMITIVES: [&str; 5] = [
    "new_owner_writes_every_artifact_class",
    "old_owner_stops_creating_new_artifacts",
    "old_cleanup_path_disabled",
    "rollback_discoverability_after_real_handoff",
    "external_storage_signoff_verdict",
];

const CLEANUP_PARTIAL_ARTIFACT_MATRIX_NON_CLAIMS: [&str; 10] = [
    "It does not prove old-owner stop-writing.",
    "It does not prove old Python cleanup disablement.",
    "It does not prove rollback discoverability after real handoff.",
    "It does not prove external storage approval or sign-off.",
    "It does not prove cleanup handoff.",
    "It does not prove storage/artifact ownership handoff.",
    "It does not prove route-owner manifest storage flip.",
    "It does not prove broad public /api cutover.",
    "It does not prove Phase 5 decommission.",
    "It does not prove Python retirement.",
];

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct CleanupPartialArtifactMatrixReadinessMaterializeRequest {
    #[serde(default)]
    pub partial_matrix: Option<CleanupPartialArtifactWriteMatrixContract>,
    #[serde(default)]
    pub backup_export_archive_readiness_ref: String,
    #[serde(default)]
    pub restore_artifact_readiness_ref: String,
    #[serde(default)]
    pub media_generated_image_storage_readiness_ref: String,
    #[serde(default)]
    pub cleanup_missing_primitives_ref: String,
    #[serde(default)]
    pub cleanup_handoff_current_ref: String,
    #[serde(default)]
    pub storage_artifact_blocker_ref: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupPartialArtifactMatrixReadinessChecks {
    pub partial_matrix_present: bool,
    pub required_artifact_classes_complete: bool,
    pub all_artifact_classes_write_discover_ready: bool,
    pub required_missing_primitives_preserved: bool,
    pub old_owner_stop_writing_still_open: bool,
    pub old_cleanup_path_disabled_still_open: bool,
    pub rollback_discoverability_still_open: bool,
    pub external_storage_signoff_still_open: bool,
    pub cleanup_handoff_still_blocked: bool,
    pub storage_artifact_handoff_still_blocked: bool,
    pub readiness_refs_bound: bool,
    pub blocker_refs_bound: bool,
    pub nonclaims_preserved: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupPartialArtifactMatrixReadinessStopLine {
    pub cleanup_partial_artifact_matrix_readiness_truth_ready: bool,
    pub cleanup_partial_artifact_matrix_packet_ready: bool,
    pub all_artifact_classes_write_discover_ready: bool,
    pub old_owner_stop_writing_ready: bool,
    pub old_python_cleanup_disabled_ready: bool,
    pub rollback_discoverability_after_real_handoff_ready: bool,
    pub external_storage_signoff_verdict_ready: bool,
    pub cleanup_handoff_ready: bool,
    pub storage_artifact_handoff_ready: bool,
    pub route_owner_manifest_storage_flip_ready: bool,
    pub broad_public_api_cutover_ready: bool,
    pub phase5_decommission_ready: bool,
    pub python_retirement_ready: bool,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct CleanupPartialArtifactMatrixReadinessSummary {
    pub summary_kind: String,
    pub partial_matrix: Option<CleanupPartialArtifactWriteMatrixContract>,
    pub required_artifact_classes: Vec<String>,
    pub required_missing_primitives: Vec<String>,
    pub checks: CleanupPartialArtifactMatrixReadinessChecks,
    pub non_claims: Vec<String>,
    pub stop_line: CleanupPartialArtifactMatrixReadinessStopLine,
    pub owner_boundary: String,
    pub materializer_stop_line: String,
    pub conclusion: String,
}

pub fn cleanup_partial_artifact_matrix_required_classes() -> Vec<String> {
    REQUIRED_ARTIFACT_CLASSES
        .iter()
        .map(|artifact_class| (*artifact_class).to_string())
        .collect()
}

pub fn cleanup_partial_artifact_matrix_required_missing_primitives() -> Vec<String> {
    REQUIRED_MISSING_PRIMITIVES
        .iter()
        .map(|primitive| (*primitive).to_string())
        .collect()
}

pub fn cleanup_partial_artifact_matrix_non_claims() -> Vec<String> {
    CLEANUP_PARTIAL_ARTIFACT_MATRIX_NON_CLAIMS
        .iter()
        .map(|non_claim| (*non_claim).to_string())
        .collect()
}

fn has_evidence(value: &str) -> bool {
    !value.trim().is_empty()
}

fn has_identity_material(value: &str) -> bool {
    value
        .chars()
        .any(|character| character.is_ascii_alphanumeric())
}

fn has_material_evidence(value: &str) -> bool {
    has_evidence(value) && has_identity_material(value)
}

fn nonclaims_preserved(non_claims: &[String]) -> bool {
    CLEANUP_PARTIAL_ARTIFACT_MATRIX_NON_CLAIMS
        .iter()
        .all(|required| non_claims.iter().any(|non_claim| non_claim == required))
}

fn values_match_exactly<I, S>(values: I, required: &[&str]) -> bool
where
    I: IntoIterator<Item = S>,
    S: AsRef<str>,
{
    let values = values.into_iter().collect::<Vec<_>>();
    let value_set = values
        .iter()
        .map(|value| value.as_ref().to_string())
        .collect::<BTreeSet<_>>();

    values.len() == required.len()
        && value_set.len() == required.len()
        && required
            .iter()
            .all(|required_value| value_set.contains(*required_value))
}

fn artifact_classes_match_exactly<I, S>(classes: I) -> bool
where
    I: IntoIterator<Item = S>,
    S: AsRef<str>,
{
    values_match_exactly(classes, &REQUIRED_ARTIFACT_CLASSES)
}

fn missing_primitives_match_exactly<I, S>(primitives: I) -> bool
where
    I: IntoIterator<Item = S>,
    S: AsRef<str>,
{
    values_match_exactly(primitives, &REQUIRED_MISSING_PRIMITIVES)
}

fn required_artifact_classes_complete(
    matrix: Option<&CleanupPartialArtifactWriteMatrixContract>,
) -> bool {
    let Some(matrix) = matrix else {
        return false;
    };

    matrix.missing_artifact_classes.is_empty()
        && artifact_classes_match_exactly(
            matrix.required_artifact_classes.iter().map(String::as_str),
        )
        && artifact_classes_match_exactly(
            matrix
                .partial_observations
                .iter()
                .map(|observation| observation.observation.artifact_class.as_str()),
        )
        && artifact_classes_match_exactly(
            matrix
                .artifact_class_evidence
                .iter()
                .map(|status| status.artifact_class.as_str()),
        )
        && REQUIRED_ARTIFACT_CLASSES.iter().all(|artifact_class| {
            matrix
                .required_artifact_classes
                .iter()
                .any(|candidate| candidate == artifact_class)
                && matrix
                    .partial_observations
                    .iter()
                    .any(|observation| observation.observation.artifact_class == *artifact_class)
                && matrix
                    .artifact_class_evidence
                    .iter()
                    .any(|status| status.artifact_class == *artifact_class)
        })
}

fn all_artifact_classes_write_discover_ready(
    matrix: Option<&CleanupPartialArtifactWriteMatrixContract>,
) -> bool {
    let Some(matrix) = matrix else {
        return false;
    };

    matrix.rust_write_matrix_ready
        && matrix.artifact_class_evidence.iter().all(|status| {
            status.rust_write_ready
                && status.rust_discover_or_serve_ready
                && !status.old_owner_stop_writing_ready
                && !status.old_cleanup_path_disabled_ready
                && !status.rollback_discoverability_after_real_handoff_ready
                && !status.external_storage_signoff_ready
                && !status.artifact_class_cleanup_handoff_ready
                && artifact_status_binds_observation_identity(status, &matrix.partial_observations)
        })
        && matrix.partial_observations.iter().all(|observation| {
            has_material_evidence(&observation.observation.rust_write_evidence_ref)
                && has_material_evidence(
                    &observation.observation.rust_discover_or_serve_evidence_ref,
                )
        })
        && matrix.stop_line == CLEANUP_PARTIAL_ARTIFACT_WRITE_MATRIX_STOP_LINE
}

fn artifact_status_binds_observation_identity(
    status: &CleanupPartialArtifactWriteMatrixArtifactStatus,
    observations: &[CleanupPartialArtifactWriteObservationContract],
) -> bool {
    let Some(observation) = observations
        .iter()
        .find(|observation| observation.observation.artifact_class == status.artifact_class)
    else {
        return false;
    };

    status.rust_write_ready == observation.rust_write_ready
        && status.rust_discover_or_serve_ready == observation.rust_discover_or_serve_ready
        && status.old_owner_stop_writing_ready == observation.old_owner_stop_writing_ready
        && status.artifact_class_cleanup_handoff_ready == observation.cleanup_handoff_ready
        && !status.old_cleanup_path_disabled_ready
        && !status.rollback_discoverability_after_real_handoff_ready
        && !status.external_storage_signoff_ready
        && observation_ref_binds_artifact_class_identity(&observation.observation)
}

fn observation_ref_binds_artifact_class_identity(
    observation: &CleanupArtifactWriteObservation,
) -> bool {
    let write_ref = &observation.rust_write_evidence_ref;
    let discover_ref = &observation.rust_discover_or_serve_evidence_ref;

    match observation.artifact_class.as_str() {
        "backup_artifact" => {
            write_ref.contains("backup_archive:") && discover_ref.contains("backup_list_visible:")
        }
        "export_artifact" => {
            write_ref.contains("export_archive:") && discover_ref.contains("export_download_ready:")
        }
        "restore_artifact" => {
            write_ref.contains("restore_archive:") && discover_ref.contains("restore_preflight:")
        }
        "upload_media_generated_image" => {
            write_ref.contains("media_upload:")
                && write_ref.contains("generated_image:")
                && discover_ref.contains("media_upload_visible_bytes:")
                && discover_ref.contains("generated_image_visible_bytes:")
        }
        _ => false,
    }
}

fn required_missing_primitives_preserved(
    matrix: Option<&CleanupPartialArtifactWriteMatrixContract>,
) -> bool {
    let Some(matrix) = matrix else {
        return false;
    };

    missing_primitives_match_exactly(matrix.missing_cleanup_primitives.iter().map(String::as_str))
}

fn old_owner_stop_writing_still_open(
    matrix: Option<&CleanupPartialArtifactWriteMatrixContract>,
) -> bool {
    let Some(matrix) = matrix else {
        return true;
    };

    !matrix.old_owner_stop_writing_ready
        && matrix.partial_observations.iter().all(|observation| {
            !observation.old_owner_stop_writing_ready
                && observation
                    .observation
                    .old_owner_stop_writing_evidence_ref
                    .is_empty()
        })
}

fn old_cleanup_path_disabled_still_open(
    matrix: Option<&CleanupPartialArtifactWriteMatrixContract>,
) -> bool {
    matrix.is_none_or(|matrix| !matrix.old_cleanup_path_disabled_ready)
}

fn rollback_discoverability_still_open(
    matrix: Option<&CleanupPartialArtifactWriteMatrixContract>,
) -> bool {
    matrix.is_none_or(|matrix| !matrix.rollback_discoverability_after_real_handoff_ready)
}

fn external_storage_signoff_still_open(
    matrix: Option<&CleanupPartialArtifactWriteMatrixContract>,
) -> bool {
    matrix.is_none_or(|matrix| !matrix.external_storage_signoff_ready)
}

fn cleanup_handoff_still_blocked(
    matrix: Option<&CleanupPartialArtifactWriteMatrixContract>,
) -> bool {
    matrix.is_none_or(|matrix| !matrix.cleanup_handoff_ready)
}

fn storage_artifact_handoff_still_blocked(
    matrix: Option<&CleanupPartialArtifactWriteMatrixContract>,
) -> bool {
    matrix.is_none_or(|matrix| !matrix.storage_artifact_handoff_ready)
}

pub fn current_restore_artifact_cleanup_evidence()
-> Result<RestoreArtifactCleanupEvidenceContract, &'static str> {
    materialize_restore_artifact_cleanup_evidence(&RestoreArtifactCleanupEvidenceRequest {
        archive_filename: "restore-artifact-evidence.tar.gz".to_string(),
        archive_size_bytes: 8192,
        preflight: RestoreArchivePreflight {
            data_json_tables: vec!["ai_characters".to_string(), "messages".to_string()],
            upload_file_entries: vec!["uploads/user/new-image.png".to_string()],
            import_table_rows: vec![
                RestoreImportTableRows {
                    table_name: "ai_characters".to_string(),
                    row_count: 1,
                },
                RestoreImportTableRows {
                    table_name: "messages".to_string(),
                    row_count: 2,
                },
            ],
            rebuild_character_ids: vec![],
            has_user_metadata: false,
            has_user_profiles: false,
            keep_existing_user_profiles: true,
            normalization: RestoreImportNormalizationPlan {
                restorable_user_metadata_fields: vec![],
                sticker_legacy_field_cleanup_rows: 0,
                sticker_tag_migrations: vec![],
                ai_character_profile_fields_to_clear: 0,
                conversation_rows_needing_default_profile: 0,
            },
            upload_stage_would_replace_existing: true,
        },
        rollback_discoverability: RestoreUploadRollbackDiscoverabilityPlan {
            archive_upload_file_entries: vec!["uploads/user/new-image.png".to_string()],
            existing_upload_file_entries: vec!["uploads/old.txt".to_string()],
            upload_stage_would_replace_existing: true,
            stop_line: RESTORE_ROLLBACK_DISCOVERABILITY_STOP_LINE.to_string(),
        },
        post_stage_visibility: Some(RestoreUploadPostStageVisibilityPlan {
            staged_upload_file_entries: vec!["uploads/user/new-image.png".to_string()],
            visible_upload_file_entries: vec!["uploads/user/new-image.png".to_string()],
            missing_visible_staged_upload_entries: vec![],
            unexpected_visible_upload_entries: vec![],
            stage_result_visibility_ready: true,
            replaced_existing_uploads: true,
            stop_line: RESTORE_UPLOAD_POST_STAGE_VISIBILITY_STOP_LINE.to_string(),
        }),
    })
}

pub fn current_cleanup_partial_artifact_evidence_matrix()
-> Result<CleanupPartialArtifactWriteMatrixContract, String> {
    let backup_artifact: BackupArtifactCleanupEvidenceContract =
        current_backup_artifact_archive_evidence().map_err(str::to_string)?;
    let export_artifact: ExportArtifactCleanupEvidenceContract =
        current_export_artifact_archive_evidence().map_err(str::to_string)?;
    let restore_artifact: RestoreArtifactCleanupEvidenceContract =
        current_restore_artifact_cleanup_evidence().map_err(str::to_string)?;
    let upload_media_generated_image: UploadMediaGeneratedImageCleanupEvidenceContract =
        current_upload_media_generated_image_cleanup_evidence().map_err(|err| err.message())?;

    materialize_cleanup_partial_artifact_evidence_matrix(
        CleanupPartialArtifactEvidenceMatrixRequest {
            backup_artifact,
            export_artifact,
            restore_artifact,
            upload_media_generated_image,
        },
    )
    .map_err(str::to_string)
}

pub fn materialize_cleanup_partial_artifact_matrix_readiness_summary(
    request: CleanupPartialArtifactMatrixReadinessMaterializeRequest,
) -> CleanupPartialArtifactMatrixReadinessSummary {
    let non_claims = cleanup_partial_artifact_matrix_non_claims();
    let nonclaims_preserved = nonclaims_preserved(&non_claims);
    let matrix = request.partial_matrix.as_ref();
    let partial_matrix_present = matrix.is_some();
    let required_artifact_classes_complete =
        required_artifact_classes_complete(matrix) && nonclaims_preserved;
    let all_artifact_classes_write_discover_ready =
        all_artifact_classes_write_discover_ready(matrix) && nonclaims_preserved;
    let required_missing_primitives_preserved =
        required_missing_primitives_preserved(matrix) && nonclaims_preserved;
    let old_owner_stop_writing_still_open =
        old_owner_stop_writing_still_open(matrix) && nonclaims_preserved;
    let old_cleanup_path_disabled_still_open =
        old_cleanup_path_disabled_still_open(matrix) && nonclaims_preserved;
    let rollback_discoverability_still_open =
        rollback_discoverability_still_open(matrix) && nonclaims_preserved;
    let external_storage_signoff_still_open =
        external_storage_signoff_still_open(matrix) && nonclaims_preserved;
    let cleanup_handoff_still_blocked =
        cleanup_handoff_still_blocked(matrix) && nonclaims_preserved;
    let storage_artifact_handoff_still_blocked =
        storage_artifact_handoff_still_blocked(matrix) && nonclaims_preserved;
    let readiness_refs_bound =
        restore_artifact_summary_ref_shape_ready(&request.backup_export_archive_readiness_ref)
            && restore_artifact_summary_ref_shape_ready(&request.restore_artifact_readiness_ref)
            && restore_artifact_summary_ref_shape_ready(
                &request.media_generated_image_storage_readiness_ref,
            )
            && nonclaims_preserved;
    let blocker_refs_bound =
        restore_artifact_summary_ref_shape_ready(&request.cleanup_missing_primitives_ref)
            && restore_artifact_summary_ref_shape_ready(&request.cleanup_handoff_current_ref)
            && restore_artifact_summary_ref_shape_ready(&request.storage_artifact_blocker_ref)
            && nonclaims_preserved;
    let cleanup_partial_artifact_matrix_packet_ready = partial_matrix_present
        && required_artifact_classes_complete
        && all_artifact_classes_write_discover_ready
        && required_missing_primitives_preserved
        && old_owner_stop_writing_still_open
        && old_cleanup_path_disabled_still_open
        && rollback_discoverability_still_open
        && external_storage_signoff_still_open
        && cleanup_handoff_still_blocked
        && storage_artifact_handoff_still_blocked
        && readiness_refs_bound
        && blocker_refs_bound
        && nonclaims_preserved;

    let conclusion = if cleanup_partial_artifact_matrix_packet_ready {
        "Cleanup partial artifact matrix readiness is Rust-bound as all-class write/discover evidence only: backup, export, restore, and upload/media/generated-image artifact classes are present and Rust-visible, while old-owner stop-writing, old-cleaner disablement, rollback after real handoff, external sign-off, cleanup handoff, storage/artifact handoff, route-owner manifest storage flip, broad /api cutover, Phase 5 decommission, and Python retirement remain false."
    } else {
        "Cleanup partial artifact matrix readiness is pending all-class write/discover evidence, readiness refs, blocker refs, or non-claim preservation; no cleanup or storage handoff is claimed."
    };

    CleanupPartialArtifactMatrixReadinessSummary {
        summary_kind: "cleanup_partial_artifact_matrix_readiness".to_string(),
        partial_matrix: request.partial_matrix,
        required_artifact_classes: cleanup_partial_artifact_matrix_required_classes(),
        required_missing_primitives: cleanup_partial_artifact_matrix_required_missing_primitives(),
        checks: CleanupPartialArtifactMatrixReadinessChecks {
            partial_matrix_present,
            required_artifact_classes_complete,
            all_artifact_classes_write_discover_ready,
            required_missing_primitives_preserved,
            old_owner_stop_writing_still_open,
            old_cleanup_path_disabled_still_open,
            rollback_discoverability_still_open,
            external_storage_signoff_still_open,
            cleanup_handoff_still_blocked,
            storage_artifact_handoff_still_blocked,
            readiness_refs_bound,
            blocker_refs_bound,
            nonclaims_preserved,
        },
        non_claims,
        stop_line: CleanupPartialArtifactMatrixReadinessStopLine {
            cleanup_partial_artifact_matrix_readiness_truth_ready: true,
            cleanup_partial_artifact_matrix_packet_ready,
            all_artifact_classes_write_discover_ready,
            old_owner_stop_writing_ready: false,
            old_python_cleanup_disabled_ready: false,
            rollback_discoverability_after_real_handoff_ready: false,
            external_storage_signoff_verdict_ready: false,
            cleanup_handoff_ready: false,
            storage_artifact_handoff_ready: false,
            route_owner_manifest_storage_flip_ready: false,
            broad_public_api_cutover_ready: false,
            phase5_decommission_ready: false,
            python_retirement_ready: false,
        },
        owner_boundary: "Cleanup partial artifact matrix readiness remains below old-owner stop-writing, old Python cleanup disablement, rollback discoverability after real handoff, external sign-off, cleanup handoff, storage/artifact handoff, route-owner manifest storage flip, broad /api, Phase 5 decommission, and Python retirement authority".to_string(),
        materializer_stop_line: CLEANUP_PARTIAL_ARTIFACT_MATRIX_READINESS_STOP_LINE.to_string(),
        conclusion: conclusion.to_string(),
    }
}

#[cfg(test)]
mod tests {
    use super::{
        CLEANUP_PARTIAL_ARTIFACT_MATRIX_READINESS_STOP_LINE,
        CleanupPartialArtifactMatrixReadinessMaterializeRequest,
        current_cleanup_partial_artifact_evidence_matrix,
        materialize_cleanup_partial_artifact_matrix_readiness_summary,
    };

    fn current_request() -> CleanupPartialArtifactMatrixReadinessMaterializeRequest {
        CleanupPartialArtifactMatrixReadinessMaterializeRequest {
            partial_matrix: Some(
                current_cleanup_partial_artifact_evidence_matrix()
                    .expect("current matrix should materialize"),
            ),
            backup_export_archive_readiness_ref:
                ".omx/artifacts/backup-export-archive-storage-readiness/summary.json".to_string(),
            restore_artifact_readiness_ref:
                ".omx/artifacts/restore-artifact-readiness/summary.json".to_string(),
            media_generated_image_storage_readiness_ref:
                ".omx/artifacts/media-generated-image-storage-readiness/summary.json".to_string(),
            cleanup_missing_primitives_ref:
                ".omx/artifacts/cleanup-missing-primitives-readiness/summary.json".to_string(),
            cleanup_handoff_current_ref: ".omx/artifacts/cleanup-handoff-current/summary.json"
                .to_string(),
            storage_artifact_blocker_ref: ".omx/artifacts/storage-artifact-blocker/summary.json"
                .to_string(),
        }
    }

    #[test]
    fn materializes_current_partial_artifact_matrix_readiness_without_handoff_claims() {
        let summary =
            materialize_cleanup_partial_artifact_matrix_readiness_summary(current_request());

        assert_eq!(
            summary.summary_kind,
            "cleanup_partial_artifact_matrix_readiness"
        );
        assert_eq!(summary.required_artifact_classes.len(), 4);
        assert_eq!(summary.required_missing_primitives.len(), 5);
        assert!(summary.checks.partial_matrix_present);
        assert!(summary.checks.required_artifact_classes_complete);
        assert!(summary.checks.all_artifact_classes_write_discover_ready);
        assert!(summary.checks.required_missing_primitives_preserved);
        assert!(summary.checks.old_owner_stop_writing_still_open);
        assert!(summary.checks.old_cleanup_path_disabled_still_open);
        assert!(summary.checks.rollback_discoverability_still_open);
        assert!(summary.checks.external_storage_signoff_still_open);
        assert!(summary.checks.cleanup_handoff_still_blocked);
        assert!(summary.checks.storage_artifact_handoff_still_blocked);
        assert!(summary.checks.readiness_refs_bound);
        assert!(summary.checks.blocker_refs_bound);
        assert!(
            summary
                .stop_line
                .cleanup_partial_artifact_matrix_packet_ready
        );
        assert!(summary.stop_line.all_artifact_classes_write_discover_ready);
        assert!(!summary.stop_line.old_owner_stop_writing_ready);
        assert!(!summary.stop_line.old_python_cleanup_disabled_ready);
        assert!(
            !summary
                .stop_line
                .rollback_discoverability_after_real_handoff_ready
        );
        assert!(!summary.stop_line.external_storage_signoff_verdict_ready);
        assert!(!summary.stop_line.cleanup_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.route_owner_manifest_storage_flip_ready);
        assert!(!summary.stop_line.broad_public_api_cutover_ready);
        assert!(!summary.stop_line.phase5_decommission_ready);
        assert!(!summary.stop_line.python_retirement_ready);
        assert_eq!(
            summary.materializer_stop_line,
            CLEANUP_PARTIAL_ARTIFACT_MATRIX_READINESS_STOP_LINE
        );
        assert!(
            summary
                .conclusion
                .contains("all-class write/discover evidence only")
        );
    }

    #[test]
    fn missing_refs_keep_packet_pending_without_handoff_claims() {
        let summary = materialize_cleanup_partial_artifact_matrix_readiness_summary(
            CleanupPartialArtifactMatrixReadinessMaterializeRequest {
                partial_matrix: Some(
                    current_cleanup_partial_artifact_evidence_matrix()
                        .expect("current matrix should materialize"),
                ),
                backup_export_archive_readiness_ref: String::new(),
                restore_artifact_readiness_ref: String::new(),
                media_generated_image_storage_readiness_ref: String::new(),
                cleanup_missing_primitives_ref: String::new(),
                cleanup_handoff_current_ref: String::new(),
                storage_artifact_blocker_ref: String::new(),
            },
        );

        assert!(summary.checks.all_artifact_classes_write_discover_ready);
        assert!(!summary.checks.readiness_refs_bound);
        assert!(!summary.checks.blocker_refs_bound);
        assert!(
            !summary
                .stop_line
                .cleanup_partial_artifact_matrix_packet_ready
        );
        assert!(!summary.stop_line.cleanup_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn rejects_matrix_drift_into_old_owner_or_cleanup_claims() {
        let mut request = current_request();
        let matrix = request
            .partial_matrix
            .as_mut()
            .expect("matrix should be present");
        matrix.old_owner_stop_writing_ready = true;
        matrix.cleanup_handoff_ready = true;
        matrix.partial_observations[0].old_owner_stop_writing_ready = true;
        matrix.partial_observations[0]
            .observation
            .old_owner_stop_writing_evidence_ref = "old owner stopped writing".to_string();

        let summary = materialize_cleanup_partial_artifact_matrix_readiness_summary(request);

        assert!(!summary.checks.old_owner_stop_writing_still_open);
        assert!(!summary.checks.cleanup_handoff_still_blocked);
        assert!(
            !summary
                .stop_line
                .cleanup_partial_artifact_matrix_packet_ready
        );
        assert!(!summary.stop_line.cleanup_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn rejects_matrix_missing_artifact_or_missing_primitives() {
        let mut request = current_request();
        let matrix = request
            .partial_matrix
            .as_mut()
            .expect("matrix should be present");
        matrix
            .missing_artifact_classes
            .push("upload_media_generated_image".to_string());
        matrix
            .missing_cleanup_primitives
            .retain(|primitive| primitive != "new_owner_writes_every_artifact_class");

        let summary = materialize_cleanup_partial_artifact_matrix_readiness_summary(request);

        assert!(!summary.checks.required_artifact_classes_complete);
        assert!(!summary.checks.required_missing_primitives_preserved);
        assert!(
            !summary
                .stop_line
                .cleanup_partial_artifact_matrix_packet_ready
        );
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn rejects_forged_extra_required_class_entries() {
        let mut request = current_request();
        let matrix = request
            .partial_matrix
            .as_mut()
            .expect("matrix should be present");
        matrix
            .required_artifact_classes
            .push("legacy_python_artifact".to_string());

        let summary = materialize_cleanup_partial_artifact_matrix_readiness_summary(request);

        assert!(!summary.checks.required_artifact_classes_complete);
        assert!(summary.checks.all_artifact_classes_write_discover_ready);
        assert!(
            !summary
                .stop_line
                .cleanup_partial_artifact_matrix_packet_ready
        );
        assert!(!summary.stop_line.cleanup_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn rejects_forged_extra_missing_primitives() {
        let mut request = current_request();
        let matrix = request
            .partial_matrix
            .as_mut()
            .expect("matrix should be present");
        matrix
            .missing_cleanup_primitives
            .push("cleanup_handoff_completed".to_string());

        let summary = materialize_cleanup_partial_artifact_matrix_readiness_summary(request);

        assert!(!summary.checks.required_missing_primitives_preserved);
        assert!(summary.checks.required_artifact_classes_complete);
        assert!(
            !summary
                .stop_line
                .cleanup_partial_artifact_matrix_packet_ready
        );
        assert!(!summary.stop_line.cleanup_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn rejects_separator_only_matrix_refs_as_hollow_evidence() {
        let mut request = current_request();
        let matrix = request
            .partial_matrix
            .as_mut()
            .expect("matrix should be present");
        matrix.partial_observations[0]
            .observation
            .rust_write_evidence_ref = ":::/---".to_string();
        matrix.partial_observations[1]
            .observation
            .rust_discover_or_serve_evidence_ref = "///---".to_string();
        request.backup_export_archive_readiness_ref = "///".to_string();
        request.restore_artifact_readiness_ref = "::".to_string();
        request.media_generated_image_storage_readiness_ref = "---".to_string();
        request.cleanup_missing_primitives_ref = "   /  ".to_string();
        request.cleanup_handoff_current_ref = "...".to_string();
        request.storage_artifact_blocker_ref = "   :   ".to_string();

        let summary = materialize_cleanup_partial_artifact_matrix_readiness_summary(request);

        assert!(!summary.checks.all_artifact_classes_write_discover_ready);
        assert!(!summary.checks.readiness_refs_bound);
        assert!(!summary.checks.blocker_refs_bound);
        assert!(
            !summary
                .stop_line
                .cleanup_partial_artifact_matrix_packet_ready
        );
        assert!(!summary.stop_line.cleanup_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn rejects_artifact_status_rows_without_matching_observation_identity() {
        let mut request = current_request();
        let matrix = request
            .partial_matrix
            .as_mut()
            .expect("matrix should be present");
        matrix.partial_observations[0]
            .observation
            .rust_write_evidence_ref =
            "generic Rust write evidence without backup identity".to_string();
        matrix.partial_observations[0]
            .observation
            .rust_discover_or_serve_evidence_ref =
            "generic Rust discover evidence without backup identity".to_string();

        let summary = materialize_cleanup_partial_artifact_matrix_readiness_summary(request);

        assert!(summary.checks.required_artifact_classes_complete);
        assert!(!summary.checks.all_artifact_classes_write_discover_ready);
        assert!(
            !summary
                .stop_line
                .cleanup_partial_artifact_matrix_packet_ready
        );
        assert!(!summary.stop_line.cleanup_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn rejects_docs_path_readiness_and_blocker_refs_as_matrix_evidence() {
        let mut request = current_request();
        request.backup_export_archive_readiness_ref =
            "docs/backend-rust/backup-export-archive-readiness.md".to_string();
        request.restore_artifact_readiness_ref =
            "docs/backend-rust/restore-artifact-readiness.md".to_string();
        request.media_generated_image_storage_readiness_ref =
            "docs/backend-rust/media-generated-image-storage-readiness.md".to_string();
        request.cleanup_missing_primitives_ref =
            "docs/backend-rust/cleanup-missing-primitives.md".to_string();
        request.cleanup_handoff_current_ref =
            "docs/backend-rust/cleanup-handoff-current.md".to_string();
        request.storage_artifact_blocker_ref =
            "docs/backend-rust/storage-artifact-blocker.md".to_string();

        let summary = materialize_cleanup_partial_artifact_matrix_readiness_summary(request);

        assert!(summary.checks.partial_matrix_present);
        assert!(summary.checks.required_artifact_classes_complete);
        assert!(summary.checks.all_artifact_classes_write_discover_ready);
        assert!(summary.checks.required_missing_primitives_preserved);
        assert!(!summary.checks.readiness_refs_bound);
        assert!(!summary.checks.blocker_refs_bound);
        assert!(summary.checks.old_owner_stop_writing_still_open);
        assert!(summary.checks.cleanup_handoff_still_blocked);
        assert!(summary.checks.storage_artifact_handoff_still_blocked);
        assert!(
            !summary
                .stop_line
                .cleanup_partial_artifact_matrix_packet_ready
        );
        assert!(!summary.stop_line.cleanup_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }
}
