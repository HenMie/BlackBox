use serde::{Deserialize, Serialize};

use crate::async_job_export_history::{
    EXPORT_ARTIFACT_CLEANUP_EVIDENCE_STOP_LINE, ExportArtifactCleanupEvidenceContract,
};
use crate::backup_list::{
    BACKUP_ARTIFACT_CLEANUP_EVIDENCE_STOP_LINE, BackupArtifactCleanupEvidenceContract,
};
use crate::cleanup_handoff_evidence::{
    CleanupPartialArtifactWriteMatrixContract,
    materialize_cleanup_partial_artifact_write_matrix_from_observations,
};
use crate::media_upload::{
    UPLOAD_MEDIA_GENERATED_IMAGE_CLEANUP_EVIDENCE_STOP_LINE,
    UploadMediaGeneratedImageCleanupEvidenceContract,
};
use crate::restore_archive::{
    RESTORE_ARTIFACT_CLEANUP_EVIDENCE_STOP_LINE, RestoreArtifactCleanupEvidenceContract,
};

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct CleanupPartialArtifactEvidenceMatrixRequest {
    pub backup_artifact: BackupArtifactCleanupEvidenceContract,
    pub export_artifact: ExportArtifactCleanupEvidenceContract,
    pub restore_artifact: RestoreArtifactCleanupEvidenceContract,
    pub upload_media_generated_image: UploadMediaGeneratedImageCleanupEvidenceContract,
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
        CleanupPartialArtifactEvidenceMatrixRequest,
        materialize_cleanup_partial_artifact_evidence_matrix,
    };
    use crate::async_job_export_history::{
        EXPORT_ARTIFACT_CLEANUP_EVIDENCE_STOP_LINE, ExportArtifactCleanupEvidenceContract,
    };
    use crate::backup_list::{
        BACKUP_ARTIFACT_CLEANUP_EVIDENCE_STOP_LINE, BackupArtifactCleanupEvidenceContract,
    };
    use crate::cleanup_handoff_evidence::{
        CLEANUP_PARTIAL_ARTIFACT_WRITE_MATRIX_STOP_LINE,
        CleanupPartialArtifactWriteObservationRequest,
        materialize_cleanup_partial_artifact_write_observation,
    };
    use crate::media_upload::{
        UPLOAD_MEDIA_GENERATED_IMAGE_CLEANUP_EVIDENCE_STOP_LINE,
        UploadMediaGeneratedImageCleanupEvidenceContract,
    };
    use crate::restore_archive::{
        RESTORE_ARTIFACT_CLEANUP_EVIDENCE_STOP_LINE, RestoreArtifactCleanupEvidenceContract,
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
            rust_write_ready: true,
            rust_discover_or_serve_ready: true,
            cleanup_handoff_ready: false,
            rollback_discoverability_stop_line: "restore rollback discoverability prep".to_string(),
            owner_boundary: "Rust restore archive preflight evidence below Python restore/storage cleanup authority".to_string(),
            stop_line: RESTORE_ARTIFACT_CLEANUP_EVIDENCE_STOP_LINE.to_string(),
        }
    }

    fn upload_media_generated_image_evidence() -> UploadMediaGeneratedImageCleanupEvidenceContract {
        UploadMediaGeneratedImageCleanupEvidenceContract {
            partial_observation: partial("upload_media_generated_image"),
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
}
