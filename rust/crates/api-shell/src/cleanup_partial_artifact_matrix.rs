use serde::{Deserialize, Serialize};

use crate::async_job_export_history::{
    EXPORT_ARTIFACT_CLEANUP_EVIDENCE_STOP_LINE, ExportArtifactCleanupEvidenceContract,
    ExportArtifactCleanupEvidenceRequest, materialize_export_artifact_cleanup_evidence,
};
use crate::backup_list::{
    BACKUP_ARTIFACT_CLEANUP_EVIDENCE_STOP_LINE, BackupArtifactCleanupEvidenceContract,
    BackupArtifactCleanupEvidenceRequest, materialize_backup_artifact_cleanup_evidence,
};
use crate::cleanup_handoff_evidence::{
    CleanupPartialArtifactWriteMatrixContract,
    materialize_cleanup_partial_artifact_write_matrix_from_observations,
};
use crate::media_upload::{
    UPLOAD_MEDIA_GENERATED_IMAGE_CLEANUP_EVIDENCE_STOP_LINE,
    UploadMediaGeneratedImageCleanupEvidenceContract,
    UploadMediaGeneratedImageCleanupEvidenceRequest,
    materialize_upload_media_generated_image_cleanup_evidence,
};
use crate::restore_archive::{
    RESTORE_ARTIFACT_CLEANUP_EVIDENCE_STOP_LINE, RESTORE_UPLOAD_POST_STAGE_VISIBILITY_STOP_LINE,
    RestoreArtifactCleanupEvidenceContract, RestoreArtifactCleanupEvidenceRequest,
    materialize_restore_artifact_cleanup_evidence,
};

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct CleanupPartialArtifactEvidenceMatrixRequest {
    pub backup_artifact: BackupArtifactCleanupEvidenceContract,
    pub export_artifact: ExportArtifactCleanupEvidenceContract,
    pub restore_artifact: RestoreArtifactCleanupEvidenceContract,
    pub upload_media_generated_image: UploadMediaGeneratedImageCleanupEvidenceContract,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct CleanupPartialArtifactEvidenceMatrixMaterializeRequest {
    pub backup_artifact: BackupArtifactCleanupEvidenceRequest,
    pub export_artifact: ExportArtifactCleanupEvidenceRequest,
    pub restore_artifact: RestoreArtifactCleanupEvidenceRequest,
    pub upload_media_generated_image: UploadMediaGeneratedImageCleanupEvidenceRequest,
}

pub fn materialize_cleanup_partial_artifact_evidence_matrix_from_requests(
    request: &CleanupPartialArtifactEvidenceMatrixMaterializeRequest,
) -> Result<CleanupPartialArtifactWriteMatrixContract, String> {
    let backup_artifact = materialize_backup_artifact_cleanup_evidence(&request.backup_artifact)
        .map_err(str::to_string)?;
    let export_artifact = materialize_export_artifact_cleanup_evidence(&request.export_artifact)
        .map_err(str::to_string)?;
    let restore_artifact = materialize_restore_artifact_cleanup_evidence(&request.restore_artifact)
        .map_err(str::to_string)?;
    let upload_media_generated_image = materialize_upload_media_generated_image_cleanup_evidence(
        &request.upload_media_generated_image,
    )
    .map_err(|err| err.message())?;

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

pub fn materialize_cleanup_partial_artifact_evidence_matrix(
    request: CleanupPartialArtifactEvidenceMatrixRequest,
) -> Result<CleanupPartialArtifactWriteMatrixContract, &'static str> {
    validate_backup_artifact_cleanup_evidence(&request.backup_artifact)?;
    validate_export_artifact_cleanup_evidence(&request.export_artifact)?;
    validate_restore_artifact_cleanup_evidence(&request.restore_artifact)?;
    validate_upload_media_generated_image_cleanup_evidence(&request.upload_media_generated_image)?;

    materialize_cleanup_partial_artifact_write_matrix_from_observations(vec![
        request.backup_artifact.partial_observation,
        request.export_artifact.partial_observation,
        request.restore_artifact.partial_observation,
        request.upload_media_generated_image.partial_observation,
    ])
}

fn validate_backup_artifact_cleanup_evidence(
    evidence: &BackupArtifactCleanupEvidenceContract,
) -> Result<(), &'static str> {
    if evidence.partial_observation.observation.artifact_class != "backup_artifact" {
        return Err("backup artifact cleanup evidence must describe backup_artifact");
    }
    if !evidence.rust_write_ready || !evidence.rust_discover_or_serve_ready {
        return Err("backup artifact cleanup evidence must have Rust write/discover readiness");
    }
    if evidence.cleanup_handoff_ready {
        return Err("backup artifact cleanup evidence must not claim cleanup handoff readiness");
    }
    if evidence.stop_line != BACKUP_ARTIFACT_CLEANUP_EVIDENCE_STOP_LINE {
        return Err("backup artifact cleanup evidence stop_line mismatch");
    }

    Ok(())
}

fn validate_export_artifact_cleanup_evidence(
    evidence: &ExportArtifactCleanupEvidenceContract,
) -> Result<(), &'static str> {
    if evidence.partial_observation.observation.artifact_class != "export_artifact" {
        return Err("export artifact cleanup evidence must describe export_artifact");
    }
    if !evidence.rust_write_ready || !evidence.rust_discover_or_serve_ready {
        return Err("export artifact cleanup evidence must have Rust write/discover readiness");
    }
    if evidence.cleanup_handoff_ready {
        return Err("export artifact cleanup evidence must not claim cleanup handoff readiness");
    }
    if evidence.stop_line != EXPORT_ARTIFACT_CLEANUP_EVIDENCE_STOP_LINE {
        return Err("export artifact cleanup evidence stop_line mismatch");
    }

    Ok(())
}

fn validate_restore_artifact_cleanup_evidence(
    evidence: &RestoreArtifactCleanupEvidenceContract,
) -> Result<(), &'static str> {
    if evidence.partial_observation.observation.artifact_class != "restore_artifact" {
        return Err("restore artifact cleanup evidence must describe restore_artifact");
    }
    if !evidence.rust_write_ready || !evidence.rust_discover_or_serve_ready {
        return Err("restore artifact cleanup evidence must have Rust write/discover readiness");
    }
    if evidence.cleanup_handoff_ready {
        return Err("restore artifact cleanup evidence must not claim cleanup handoff readiness");
    }
    if evidence.upload_file_count > 0 {
        if evidence.staged_upload_file_count != evidence.upload_file_count
            || evidence.visible_upload_file_count != evidence.upload_file_count
        {
            return Err(
                "restore artifact cleanup evidence must bind staged and visible upload counts",
            );
        }
        if !evidence.post_stage_visibility_ready {
            return Err("restore artifact cleanup evidence must bind ready post-stage visibility");
        }
        if evidence.post_stage_visibility_stop_line.as_deref()
            != Some(RESTORE_UPLOAD_POST_STAGE_VISIBILITY_STOP_LINE)
        {
            return Err(
                "restore artifact cleanup evidence post-stage visibility stop_line mismatch",
            );
        }
    }
    if evidence.stop_line != RESTORE_ARTIFACT_CLEANUP_EVIDENCE_STOP_LINE {
        return Err("restore artifact cleanup evidence stop_line mismatch");
    }

    Ok(())
}

fn validate_upload_media_generated_image_cleanup_evidence(
    evidence: &UploadMediaGeneratedImageCleanupEvidenceContract,
) -> Result<(), &'static str> {
    if evidence.partial_observation.observation.artifact_class != "upload_media_generated_image" {
        return Err(
            "upload/media/generated-image cleanup evidence must describe upload_media_generated_image",
        );
    }
    if !evidence.media_upload_write_ready
        || !evidence.media_upload_discover_or_serve_ready
        || !evidence.generated_image_write_ready
        || !evidence.generated_image_message_media_link_ready
        || !evidence.generated_image_discover_or_serve_ready
    {
        return Err(
            "upload/media/generated-image cleanup evidence must have Rust write/link/discover readiness",
        );
    }
    if evidence.cleanup_handoff_ready {
        return Err(
            "upload/media/generated-image cleanup evidence must not claim cleanup handoff readiness",
        );
    }
    if evidence.stop_line != UPLOAD_MEDIA_GENERATED_IMAGE_CLEANUP_EVIDENCE_STOP_LINE {
        return Err("upload/media/generated-image cleanup evidence stop_line mismatch");
    }

    Ok(())
}

#[cfg(test)]
mod tests {
    use uuid::Uuid;

    use super::{
        CleanupPartialArtifactEvidenceMatrixMaterializeRequest,
        CleanupPartialArtifactEvidenceMatrixRequest,
        materialize_cleanup_partial_artifact_evidence_matrix,
        materialize_cleanup_partial_artifact_evidence_matrix_from_requests,
    };
    use crate::async_job_export_history::{
        EXPORT_ARTIFACT_CLEANUP_EVIDENCE_STOP_LINE, ExportArtifactCleanupEvidenceContract,
        ExportArtifactCleanupEvidenceRequest, ExportHistoryJobContract,
    };
    use crate::backup_list::{
        BACKUP_ARTIFACT_CLEANUP_EVIDENCE_STOP_LINE, BackupArtifactCleanupEvidenceContract,
        BackupArtifactCleanupEvidenceRequest, BackupListFileContract,
    };
    use crate::cleanup_handoff_evidence::{
        CLEANUP_PARTIAL_ARTIFACT_WRITE_MATRIX_STOP_LINE,
        CleanupPartialArtifactWriteObservationRequest,
        materialize_cleanup_partial_artifact_write_observation,
    };
    use crate::media_upload::{
        GENERATED_IMAGE_UPLOAD_LINK_VISIBILITY_EVIDENCE_STOP_LINE,
        GeneratedImageUploadLinkVisibilityEvidenceContract,
        MEDIA_UPLOAD_WRITE_VISIBILITY_EVIDENCE_STOP_LINE,
        MediaUploadWriteVisibilityEvidenceContract,
        UPLOAD_MEDIA_GENERATED_IMAGE_CLEANUP_EVIDENCE_STOP_LINE,
        UploadMediaGeneratedImageCleanupEvidenceContract,
        UploadMediaGeneratedImageCleanupEvidenceRequest,
    };
    use crate::restore_archive::{
        RESTORE_ARTIFACT_CLEANUP_EVIDENCE_STOP_LINE, RESTORE_ROLLBACK_DISCOVERABILITY_STOP_LINE,
        RESTORE_UPLOAD_POST_STAGE_VISIBILITY_STOP_LINE, RestoreArchivePreflight,
        RestoreArtifactCleanupEvidenceContract, RestoreArtifactCleanupEvidenceRequest,
        RestoreImportNormalizationPlan, RestoreImportTableRows,
        RestoreUploadPostStageVisibilityPlan, RestoreUploadRollbackDiscoverabilityPlan,
    };

    fn partial(
        artifact_class: &str,
    ) -> crate::cleanup_handoff_evidence::CleanupPartialArtifactWriteObservationContract {
        materialize_cleanup_partial_artifact_write_observation(
            CleanupPartialArtifactWriteObservationRequest {
                artifact_class: artifact_class.to_string(),
                rust_write_evidence_ref: format!("{artifact_class} rust write evidence"),
                rust_discover_or_serve_evidence_ref: format!(
                    "{artifact_class} rust discover evidence"
                ),
            },
        )
        .expect("partial observation should materialize")
    }

    fn backup_evidence() -> BackupArtifactCleanupEvidenceContract {
        BackupArtifactCleanupEvidenceContract {
            partial_observation: partial("backup_artifact"),
            filename: "2026-06-08.tar.gz".to_string(),
            size_bytes: 2048,
            rust_write_ready: true,
            rust_discover_or_serve_ready: true,
            cleanup_handoff_ready: false,
            owner_boundary:
                "Rust backup artifact list evidence below Python storage cleanup authority"
                    .to_string(),
            stop_line: BACKUP_ARTIFACT_CLEANUP_EVIDENCE_STOP_LINE.to_string(),
        }
    }

    fn export_evidence() -> ExportArtifactCleanupEvidenceContract {
        ExportArtifactCleanupEvidenceContract {
            partial_observation: partial("export_artifact"),
            job_id: "00000000-0000-0000-0000-000000000099".to_string(),
            filename: "00000000-0000-0000-0000-000000000099.tar.gz".to_string(),
            size_bytes: 4096,
            rust_write_ready: true,
            rust_discover_or_serve_ready: true,
            cleanup_handoff_ready: false,
            owner_boundary: "Rust export artifact history/download evidence below Python storage cleanup authority".to_string(),
            stop_line: EXPORT_ARTIFACT_CLEANUP_EVIDENCE_STOP_LINE.to_string(),
        }
    }

    fn restore_evidence() -> RestoreArtifactCleanupEvidenceContract {
        RestoreArtifactCleanupEvidenceContract {
            partial_observation: partial("restore_artifact"),
            archive_filename: "restore-2026-06-08.tar.gz".to_string(),
            archive_size_bytes: 8192,
            import_table_count: 2,
            upload_file_count: 1,
            rollback_existing_upload_count: 1,
            staged_upload_file_count: 1,
            visible_upload_file_count: 1,
            post_stage_visibility_ready: true,
            rust_write_ready: true,
            rust_discover_or_serve_ready: true,
            cleanup_handoff_ready: false,
            rollback_discoverability_stop_line: "restore rollback discoverability prep".to_string(),
            post_stage_visibility_stop_line: Some(
                RESTORE_UPLOAD_POST_STAGE_VISIBILITY_STOP_LINE.to_string(),
            ),
            owner_boundary: "Rust restore archive preflight evidence below Python restore/storage cleanup authority".to_string(),
            stop_line: RESTORE_ARTIFACT_CLEANUP_EVIDENCE_STOP_LINE.to_string(),
        }
    }

    fn upload_media_generated_image_evidence() -> UploadMediaGeneratedImageCleanupEvidenceContract {
        UploadMediaGeneratedImageCleanupEvidenceContract {
            partial_observation: partial("upload_media_generated_image"),
            media_upload_storage_path:
                "uploads/00000000-0000-0000-0000-000000000123/2026/04/media.png".to_string(),
            media_upload_visible_byte_size: 33,
            generated_image_storage_path:
                "uploads/00000000-0000-0000-0000-000000000123/2026/04/generated.png".to_string(),
            generated_image_media_asset_id: Uuid::parse_str("00000000-0000-0000-0000-000000000777")
                .expect("uuid should parse"),
            generated_image_message_media_id: Uuid::parse_str(
                "00000000-0000-0000-0000-000000000888",
            )
            .expect("uuid should parse"),
            generated_image_message_id: Uuid::parse_str("00000000-0000-0000-0000-000000000789")
                .expect("uuid should parse"),
            generated_image_visible_byte_size: 33,
            media_upload_write_ready: true,
            media_upload_discover_or_serve_ready: true,
            generated_image_write_ready: true,
            generated_image_message_media_link_ready: true,
            generated_image_discover_or_serve_ready: true,
            cleanup_handoff_ready: false,
            owner_boundary: format!(
                "Rust upload/media/generated-image evidence below Python storage cleanup authority ({})",
                Uuid::nil()
            ),
            stop_line: UPLOAD_MEDIA_GENERATED_IMAGE_CLEANUP_EVIDENCE_STOP_LINE.to_string(),
        }
    }

    fn request() -> CleanupPartialArtifactEvidenceMatrixRequest {
        CleanupPartialArtifactEvidenceMatrixRequest {
            backup_artifact: backup_evidence(),
            export_artifact: export_evidence(),
            restore_artifact: restore_evidence(),
            upload_media_generated_image: upload_media_generated_image_evidence(),
        }
    }

    #[test]
    fn materializes_partial_artifact_evidence_matrix_without_handoff_claims() {
        let matrix = materialize_cleanup_partial_artifact_evidence_matrix(request())
            .expect("four-class cleanup partial evidence matrix should materialize");

        assert!(matrix.rust_write_matrix_ready);
        assert!(matrix.missing_artifact_classes.is_empty());
        assert_eq!(matrix.partial_observations.len(), 4);
        assert_eq!(matrix.artifact_class_evidence.len(), 4);
        assert!(
            matrix
                .artifact_class_evidence
                .iter()
                .all(|artifact| artifact.rust_write_ready
                    && artifact.rust_discover_or_serve_ready
                    && !artifact.old_owner_stop_writing_ready
                    && !artifact.old_cleanup_path_disabled_ready
                    && !artifact.rollback_discoverability_after_real_handoff_ready
                    && !artifact.external_storage_signoff_ready
                    && !artifact.artifact_class_cleanup_handoff_ready)
        );
        assert!(!matrix.old_owner_stop_writing_ready);
        assert!(!matrix.old_cleanup_path_disabled_ready);
        assert!(!matrix.rollback_discoverability_after_real_handoff_ready);
        assert!(!matrix.external_storage_signoff_ready);
        assert!(!matrix.cleanup_handoff_ready);
        assert!(!matrix.storage_artifact_handoff_ready);
        assert_eq!(
            matrix.missing_cleanup_primitives,
            vec![
                "new_owner_writes_every_artifact_class",
                "old_owner_stops_creating_new_artifacts",
                "old_cleanup_path_disabled",
                "rollback_discoverability_after_real_handoff",
                "external_storage_signoff_verdict",
            ]
        );
        assert_eq!(
            matrix.stop_line,
            CLEANUP_PARTIAL_ARTIFACT_WRITE_MATRIX_STOP_LINE
        );
    }

    #[test]
    fn rejects_per_class_cleanup_evidence_that_claims_handoff_or_loses_stop_line() {
        let mut backup_claim = request();
        backup_claim.backup_artifact.cleanup_handoff_ready = true;
        let error = materialize_cleanup_partial_artifact_evidence_matrix(backup_claim)
            .expect_err("backup cleanup handoff claim should be rejected");
        assert_eq!(
            error,
            "backup artifact cleanup evidence must not claim cleanup handoff readiness"
        );

        let mut export_not_ready = request();
        export_not_ready
            .export_artifact
            .rust_discover_or_serve_ready = false;
        let error = materialize_cleanup_partial_artifact_evidence_matrix(export_not_ready)
            .expect_err("export discover/readiness drift should be rejected");
        assert_eq!(
            error,
            "export artifact cleanup evidence must have Rust write/discover readiness"
        );

        let mut restore_stale_stop_line = request();
        restore_stale_stop_line.restore_artifact.stop_line = "stale stop line".to_string();
        let error = materialize_cleanup_partial_artifact_evidence_matrix(restore_stale_stop_line)
            .expect_err("restore stale stop line should be rejected");
        assert_eq!(
            error,
            "restore artifact cleanup evidence stop_line mismatch"
        );

        let mut upload_claim = request();
        upload_claim
            .upload_media_generated_image
            .partial_observation
            .observation
            .old_owner_stop_writing_evidence_ref = "Python media owner stopped writing".to_string();
        let error = materialize_cleanup_partial_artifact_evidence_matrix(upload_claim)
            .expect_err("old-owner stop-writing claim should be rejected by matrix adapter");
        assert_eq!(
            error,
            "partial observation must not include old-owner stop-writing proof"
        );
    }

    fn backup_source_request() -> BackupArtifactCleanupEvidenceRequest {
        BackupArtifactCleanupEvidenceRequest {
            backup: BackupListFileContract {
                filename: "2026-06-08.tar.gz".to_string(),
                size_bytes: 2048,
            },
        }
    }

    fn export_source_request() -> ExportArtifactCleanupEvidenceRequest {
        ExportArtifactCleanupEvidenceRequest {
            export: ExportHistoryJobContract {
                job_id: "00000000-0000-0000-0000-000000000101".to_string(),
                status: "completed".to_string(),
                filename: Some("00000000-0000-0000-0000-000000000101.tar.gz".to_string()),
                size_bytes: Some(4096),
                created_at: "2026-02-09T12:00:00Z".to_string(),
                updated_at: "2026-02-09T12:05:00Z".to_string(),
                error_message: None,
                export_file_exists: true,
            },
        }
    }

    fn restore_source_request() -> RestoreArtifactCleanupEvidenceRequest {
        RestoreArtifactCleanupEvidenceRequest {
            archive_filename: "restore-2026-06-08.tar.gz".to_string(),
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
        }
    }

    fn upload_media_generated_image_source_request()
    -> UploadMediaGeneratedImageCleanupEvidenceRequest {
        UploadMediaGeneratedImageCleanupEvidenceRequest {
            media_upload_evidence: MediaUploadWriteVisibilityEvidenceContract {
                storage_path:
                    "uploads/00000000-0000-0000-0000-000000000123/2026/04/1234abcd_photo.png"
                        .to_string(),
                content_checksum:
                    "1111111111111111111111111111111111111111111111111111111111111111"
                        .to_string(),
                bytes_written: 33,
                visible_byte_size: 33,
                write_response_matches_upload: true,
                visibility_matches_write: true,
                rust_write_evidence_ready: true,
                rust_discover_or_serve_evidence_ready: true,
                same_artifact_checked: true,
                owner_boundary:
                    "rust candidate-write media upload evidence below Python-owned public media route"
                        .to_string(),
                stop_line: MEDIA_UPLOAD_WRITE_VISIBILITY_EVIDENCE_STOP_LINE.to_string(),
            },
            generated_image_evidence: GeneratedImageUploadLinkVisibilityEvidenceContract {
                storage_path:
                    "uploads/00000000-0000-0000-0000-000000000123/2026/04/1234abcd_generated_abcdef12.png"
                        .to_string(),
                content_checksum:
                    "2222222222222222222222222222222222222222222222222222222222222222"
                        .to_string(),
                media_asset_id: Uuid::parse_str("00000000-0000-0000-0000-000000000777")
                    .expect("valid media asset id"),
                message_media_id: Uuid::parse_str("00000000-0000-0000-0000-000000000888")
                    .expect("valid message media id"),
                message_id: Uuid::parse_str("00000000-0000-0000-0000-000000000789")
                    .expect("valid message id"),
                bytes_written: 33,
                visible_byte_size: 33,
                upload_response_matches_request: true,
                link_targets_created_asset: true,
                visibility_matches_write: true,
                rust_generated_image_write_evidence_ready: true,
                rust_message_media_link_evidence_ready: true,
                rust_discover_or_serve_evidence_ready: true,
                same_artifact_checked: true,
                owner_boundary:
                    "rust candidate-write generated-image upload/link evidence below Python-owned runtime"
                        .to_string(),
                stop_line: GENERATED_IMAGE_UPLOAD_LINK_VISIBILITY_EVIDENCE_STOP_LINE.to_string(),
            },
        }
    }

    fn source_request() -> CleanupPartialArtifactEvidenceMatrixMaterializeRequest {
        CleanupPartialArtifactEvidenceMatrixMaterializeRequest {
            backup_artifact: backup_source_request(),
            export_artifact: export_source_request(),
            restore_artifact: restore_source_request(),
            upload_media_generated_image: upload_media_generated_image_source_request(),
        }
    }

    #[test]
    fn materializes_partial_artifact_evidence_matrix_from_source_requests() {
        let matrix =
            materialize_cleanup_partial_artifact_evidence_matrix_from_requests(&source_request())
                .expect("source cleanup evidence matrix should materialize");

        assert!(matrix.rust_write_matrix_ready);
        assert!(matrix.missing_artifact_classes.is_empty());
        assert_eq!(matrix.partial_observations.len(), 4);
        assert!(!matrix.old_owner_stop_writing_ready);
        assert!(!matrix.old_cleanup_path_disabled_ready);
        assert!(!matrix.rollback_discoverability_after_real_handoff_ready);
        assert!(!matrix.external_storage_signoff_ready);
        assert!(!matrix.cleanup_handoff_ready);
        assert!(!matrix.storage_artifact_handoff_ready);
        assert_eq!(
            matrix.missing_cleanup_primitives,
            vec![
                "new_owner_writes_every_artifact_class",
                "old_owner_stops_creating_new_artifacts",
                "old_cleanup_path_disabled",
                "rollback_discoverability_after_real_handoff",
                "external_storage_signoff_verdict",
            ]
        );
    }

    #[test]
    fn rejects_source_request_matrix_when_a_domain_evidence_is_not_ready() {
        let mut request = source_request();
        request
            .upload_media_generated_image
            .generated_image_evidence
            .rust_discover_or_serve_evidence_ready = false;

        let error = materialize_cleanup_partial_artifact_evidence_matrix_from_requests(&request)
            .expect_err("missing generated-image visibility should fail");
        assert_eq!(
            error,
            "generated-image cleanup evidence requires Rust write, link, and discover evidence"
        );
    }
}
