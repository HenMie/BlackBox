use serde::{Deserialize, Serialize};
use uuid::Uuid;

use crate::async_job_backup_job_status::EXPORT_FAILURE_MESSAGE;
use crate::cleanup_handoff_evidence::{
    CleanupPartialArtifactWriteObservationContract, CleanupPartialArtifactWriteObservationRequest,
    materialize_cleanup_partial_artifact_write_observation,
};

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ExportHistoryJobContract {
    pub job_id: String,
    pub status: String,
    pub filename: Option<String>,
    pub size_bytes: Option<i64>,
    pub created_at: String,
    pub updated_at: String,
    pub error_message: Option<String>,
    pub export_file_exists: bool,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ExportHistoryRecordContract {
    pub job_id: String,
    pub status: String,
    pub filename: Option<String>,
    pub size_bytes: Option<i64>,
    pub created_at: String,
    pub updated_at: String,
    pub error_message: Option<String>,
    pub download_ready: bool,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ExportHistoryResponseContract {
    pub exports: Vec<ExportHistoryRecordContract>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ExportHistoryContractCase {
    pub name: String,
    pub record: ExportHistoryRecordContract,
    pub expected_response: ExportHistoryResponseContract,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ExportHistoryContracts {
    pub cases: Vec<ExportHistoryContractCase>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ExportHistoryMaterializeRequest {
    pub exports: Vec<ExportHistoryJobContract>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ExportArtifactCleanupEvidenceRequest {
    pub export: ExportHistoryJobContract,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ExportArtifactCleanupEvidenceContract {
    pub partial_observation: CleanupPartialArtifactWriteObservationContract,
    pub job_id: String,
    pub filename: String,
    pub size_bytes: i64,
    pub rust_write_ready: bool,
    pub rust_discover_or_serve_ready: bool,
    pub cleanup_handoff_ready: bool,
    pub owner_boundary: String,
    pub stop_line: String,
}

pub const EXPORT_ARTIFACT_CLEANUP_EVIDENCE_STOP_LINE: &str = "Export artifact cleanup evidence is Rust evidence-matrix prep only: it records one completed Rust-visible export archive with download-ready discoverability as export_artifact write/discover evidence while intentionally leaving old-owner stop-writing, old-cleaner disablement, rollback discoverability, external sign-off, cleanup handoff, storage/artifact handoff, broad /api cutover, and Python retirement unproven.";

pub fn export_history_contracts() -> ExportHistoryContracts {
    ExportHistoryContracts {
        cases: vec![
            ExportHistoryContractCase {
                name: "running_export_history_stays_not_ready".to_string(),
                record: ExportHistoryRecordContract {
                    job_id: "00000000-0000-0000-0000-000000000099".to_string(),
                    status: "running".to_string(),
                    filename: Some("00000000-0000-0000-0000-000000000099.tar.gz".to_string()),
                    size_bytes: Some(2048),
                    created_at: "2026-02-09T00:00:00Z".to_string(),
                    updated_at: "2026-02-09T00:00:00Z".to_string(),
                    error_message: None,
                    download_ready: false,
                },
                expected_response: ExportHistoryResponseContract {
                    exports: vec![ExportHistoryRecordContract {
                        job_id: "00000000-0000-0000-0000-000000000099".to_string(),
                        status: "running".to_string(),
                        filename: Some("00000000-0000-0000-0000-000000000099.tar.gz".to_string()),
                        size_bytes: Some(2048),
                        created_at: "2026-02-09T00:00:00Z".to_string(),
                        updated_at: "2026-02-09T00:00:00Z".to_string(),
                        error_message: None,
                        download_ready: false,
                    }],
                },
            },
            ExportHistoryContractCase {
                name: "completed_export_history_exposes_download_ready".to_string(),
                record: ExportHistoryRecordContract {
                    job_id: "00000000-0000-0000-0000-000000000099".to_string(),
                    status: "completed".to_string(),
                    filename: Some("00000000-0000-0000-0000-000000000099.tar.gz".to_string()),
                    size_bytes: Some(2048),
                    created_at: "2026-02-09T00:00:00Z".to_string(),
                    updated_at: "2026-02-09T00:00:00Z".to_string(),
                    error_message: None,
                    download_ready: true,
                },
                expected_response: ExportHistoryResponseContract {
                    exports: vec![ExportHistoryRecordContract {
                        job_id: "00000000-0000-0000-0000-000000000099".to_string(),
                        status: "completed".to_string(),
                        filename: Some("00000000-0000-0000-0000-000000000099.tar.gz".to_string()),
                        size_bytes: Some(2048),
                        created_at: "2026-02-09T00:00:00Z".to_string(),
                        updated_at: "2026-02-09T00:00:00Z".to_string(),
                        error_message: None,
                        download_ready: true,
                    }],
                },
            },
            ExportHistoryContractCase {
                name: "completed_export_history_missing_archive_stays_not_ready".to_string(),
                record: ExportHistoryRecordContract {
                    job_id: "00000000-0000-0000-0000-000000000099".to_string(),
                    status: "completed".to_string(),
                    filename: Some("00000000-0000-0000-0000-000000000099.tar.gz".to_string()),
                    size_bytes: Some(2048),
                    created_at: "2026-02-09T00:00:00Z".to_string(),
                    updated_at: "2026-02-09T00:00:00Z".to_string(),
                    error_message: None,
                    download_ready: false,
                },
                expected_response: ExportHistoryResponseContract {
                    exports: vec![ExportHistoryRecordContract {
                        job_id: "00000000-0000-0000-0000-000000000099".to_string(),
                        status: "completed".to_string(),
                        filename: Some("00000000-0000-0000-0000-000000000099.tar.gz".to_string()),
                        size_bytes: Some(2048),
                        created_at: "2026-02-09T00:00:00Z".to_string(),
                        updated_at: "2026-02-09T00:00:00Z".to_string(),
                        error_message: None,
                        download_ready: false,
                    }],
                },
            },
            ExportHistoryContractCase {
                name: "failed_export_history_keeps_sanitized_error".to_string(),
                record: ExportHistoryRecordContract {
                    job_id: "00000000-0000-0000-0000-000000000099".to_string(),
                    status: "failed".to_string(),
                    filename: None,
                    size_bytes: None,
                    created_at: "2026-02-09T00:00:00Z".to_string(),
                    updated_at: "2026-02-09T00:00:00Z".to_string(),
                    error_message: Some(EXPORT_FAILURE_MESSAGE.to_string()),
                    download_ready: false,
                },
                expected_response: ExportHistoryResponseContract {
                    exports: vec![ExportHistoryRecordContract {
                        job_id: "00000000-0000-0000-0000-000000000099".to_string(),
                        status: "failed".to_string(),
                        filename: None,
                        size_bytes: None,
                        created_at: "2026-02-09T00:00:00Z".to_string(),
                        updated_at: "2026-02-09T00:00:00Z".to_string(),
                        error_message: Some(EXPORT_FAILURE_MESSAGE.to_string()),
                        download_ready: false,
                    }],
                },
            },
        ],
    }
}

pub fn public_export_history_error_message(job: &ExportHistoryJobContract) -> Option<String> {
    job.error_message
        .as_ref()
        .map(|_| EXPORT_FAILURE_MESSAGE.to_string())
}

pub fn public_export_history_record(job: &ExportHistoryJobContract) -> ExportHistoryRecordContract {
    ExportHistoryRecordContract {
        job_id: job.job_id.clone(),
        status: job.status.clone(),
        filename: job.filename.clone(),
        size_bytes: job.size_bytes,
        created_at: job.created_at.clone(),
        updated_at: job.updated_at.clone(),
        error_message: public_export_history_error_message(job),
        download_ready: job.status == "completed" && job.export_file_exists,
    }
}

pub fn materialize_export_history_response(
    exports: &[ExportHistoryJobContract],
) -> ExportHistoryResponseContract {
    ExportHistoryResponseContract {
        exports: exports.iter().map(public_export_history_record).collect(),
    }
}

fn is_export_archive_basename_tar_gz(filename: &str) -> bool {
    filename.ends_with(".tar.gz")
        && !filename.contains('/')
        && !filename.contains('\\')
        && filename != ".tar.gz"
}

fn is_canonical_export_job_id(job_id: &str) -> bool {
    Uuid::parse_str(job_id).is_ok_and(|parsed| parsed.to_string() == job_id)
}

pub fn materialize_export_artifact_cleanup_evidence(
    request: &ExportArtifactCleanupEvidenceRequest,
) -> Result<ExportArtifactCleanupEvidenceContract, &'static str> {
    let public_record = public_export_history_record(&request.export);
    if public_record.status != "completed" {
        return Err("export artifact job must be completed");
    }
    let filename = public_record
        .filename
        .clone()
        .ok_or("export artifact filename is required")?;
    if !filename.ends_with(".tar.gz") {
        return Err("export artifact filename must end with .tar.gz");
    }
    if !is_export_archive_basename_tar_gz(&filename) {
        return Err("export artifact filename must be a basename .tar.gz");
    }
    if !is_canonical_export_job_id(&request.export.job_id) {
        return Err("export artifact job_id must be a canonical UUID");
    }
    if filename != format!("{}.tar.gz", request.export.job_id) {
        return Err("export artifact filename must match job_id archive");
    }
    let size_bytes = public_record
        .size_bytes
        .ok_or("export artifact size_bytes is required")?;
    if size_bytes <= 0 {
        return Err("export artifact size_bytes must be positive");
    }
    if !public_record.download_ready {
        return Err("export artifact must be download ready");
    }

    let partial_observation = materialize_cleanup_partial_artifact_write_observation(
        CleanupPartialArtifactWriteObservationRequest {
            artifact_class: "export_artifact".to_string(),
            rust_write_evidence_ref: format!(
                "export_archive:{}:{}:{}",
                request.export.job_id, filename, size_bytes
            ),
            rust_discover_or_serve_evidence_ref: format!(
                "export_download_ready:{}:{}",
                request.export.job_id, filename
            ),
        },
    )?;

    Ok(ExportArtifactCleanupEvidenceContract {
        partial_observation,
        job_id: request.export.job_id.clone(),
        filename,
        size_bytes,
        rust_write_ready: true,
        rust_discover_or_serve_ready: true,
        cleanup_handoff_ready: false,
        owner_boundary:
            "Rust export artifact history/download evidence below Python storage cleanup authority"
                .to_string(),
        stop_line: EXPORT_ARTIFACT_CLEANUP_EVIDENCE_STOP_LINE.to_string(),
    })
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::{
        EXPORT_ARTIFACT_CLEANUP_EVIDENCE_STOP_LINE, ExportArtifactCleanupEvidenceRequest,
        ExportHistoryContracts, ExportHistoryJobContract, export_history_contracts,
        materialize_export_artifact_cleanup_evidence, materialize_export_history_response,
    };
    use crate::async_job_backup_job_status::EXPORT_FAILURE_MESSAGE;

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn export_history_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("async_job_export_history_contracts.json"))
            .expect("fixture should exist");
        let contracts: ExportHistoryContracts =
            serde_json::from_str(&raw).expect("fixture should be valid json");

        assert_eq!(export_history_contracts(), contracts);
    }

    #[test]
    fn export_history_fixture_round_trips_as_json_object() {
        let raw = fs::read_to_string(fixture_path("async_job_export_history_contracts.json"))
            .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");
        assert!(
            json.is_object(),
            "export history contracts should stay object-shaped"
        );
    }

    #[test]
    fn export_history_materialization_keeps_public_semantics() {
        let response = materialize_export_history_response(&[
            ExportHistoryJobContract {
                job_id: "00000000-0000-0000-0000-000000000099".to_string(),
                status: "running".to_string(),
                filename: Some("00000000-0000-0000-0000-000000000099.tar.gz".to_string()),
                size_bytes: Some(2048),
                created_at: "2026-02-09T00:00:00Z".to_string(),
                updated_at: "2026-02-09T00:00:00Z".to_string(),
                error_message: None,
                export_file_exists: false,
            },
            ExportHistoryJobContract {
                job_id: "00000000-0000-0000-0000-000000000099".to_string(),
                status: "completed".to_string(),
                filename: Some("00000000-0000-0000-0000-000000000099.tar.gz".to_string()),
                size_bytes: Some(2048),
                created_at: "2026-02-09T00:00:00Z".to_string(),
                updated_at: "2026-02-09T00:00:00Z".to_string(),
                error_message: None,
                export_file_exists: false,
            },
            ExportHistoryJobContract {
                job_id: "00000000-0000-0000-0000-000000000099".to_string(),
                status: "failed".to_string(),
                filename: None,
                size_bytes: None,
                created_at: "2026-02-09T00:00:00Z".to_string(),
                updated_at: "2026-02-09T00:00:00Z".to_string(),
                error_message: Some("type object 'Message' has no attribute 'user_id'".to_string()),
                export_file_exists: false,
            },
        ]);

        assert!(!response.exports[0].download_ready);
        assert!(!response.exports[1].download_ready);
        assert_eq!(
            response.exports[2].error_message,
            Some(EXPORT_FAILURE_MESSAGE.to_string())
        );
    }

    #[test]
    fn export_history_materialization_sets_download_ready_when_completed_archive_exists() {
        let response = materialize_export_history_response(&[ExportHistoryJobContract {
            job_id: "00000000-0000-0000-0000-000000000101".to_string(),
            status: "completed".to_string(),
            filename: Some("00000000-0000-0000-0000-000000000101.tar.gz".to_string()),
            size_bytes: Some(4096),
            created_at: "2026-02-09T12:00:00Z".to_string(),
            updated_at: "2026-02-09T12:05:00Z".to_string(),
            error_message: None,
            export_file_exists: true,
        }]);

        assert_eq!(response.exports.len(), 1);
        assert!(response.exports[0].download_ready);
        assert_eq!(
            response.exports[0].filename,
            Some("00000000-0000-0000-0000-000000000101.tar.gz".to_string())
        );
    }

    #[test]
    fn public_export_history_error_message_hides_internal_failure_detail() {
        let response = materialize_export_history_response(&[ExportHistoryJobContract {
            job_id: "00000000-0000-0000-0000-000000000100".to_string(),
            status: "failed".to_string(),
            filename: None,
            size_bytes: None,
            created_at: "2026-02-10T00:00:00Z".to_string(),
            updated_at: "2026-02-10T00:00:00Z".to_string(),
            error_message: Some("traceback should stay private".to_string()),
            export_file_exists: false,
        }]);

        assert_eq!(response.exports.len(), 1);
        assert_eq!(
            response.exports[0].error_message,
            Some(EXPORT_FAILURE_MESSAGE.to_string())
        );
        assert!(!response.exports[0].download_ready);
    }

    #[test]
    fn materializes_export_artifact_cleanup_evidence_as_partial_matrix_entry() {
        let evidence =
            materialize_export_artifact_cleanup_evidence(&ExportArtifactCleanupEvidenceRequest {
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
            })
            .expect("export artifact evidence should materialize");

        assert_eq!(evidence.job_id, "00000000-0000-0000-0000-000000000101");
        assert_eq!(
            evidence.filename,
            "00000000-0000-0000-0000-000000000101.tar.gz"
        );
        assert_eq!(evidence.size_bytes, 4096);
        assert!(evidence.rust_write_ready);
        assert!(evidence.rust_discover_or_serve_ready);
        assert!(!evidence.cleanup_handoff_ready);
        assert_eq!(
            evidence.partial_observation.observation.artifact_class,
            "export_artifact"
        );
        assert!(
            evidence
                .partial_observation
                .observation
                .rust_write_evidence_ref
                .contains("export_archive:00000000-0000-0000-0000-000000000101")
        );
        assert!(
            evidence
                .partial_observation
                .observation
                .rust_discover_or_serve_evidence_ref
                .contains("export_download_ready:00000000-0000-0000-0000-000000000101")
        );
        assert!(
            evidence
                .partial_observation
                .observation
                .old_owner_stop_writing_evidence_ref
                .is_empty()
        );
        assert!(!evidence.partial_observation.old_owner_stop_writing_ready);
        assert!(!evidence.partial_observation.cleanup_handoff_ready);
        assert!(
            evidence
                .owner_boundary
                .contains("Python storage cleanup authority")
        );
        assert_eq!(
            evidence.stop_line,
            EXPORT_ARTIFACT_CLEANUP_EVIDENCE_STOP_LINE
        );
        assert!(evidence.stop_line.contains("old-owner stop-writing"));
        assert!(evidence.stop_line.contains("storage/artifact handoff"));
        assert!(evidence.stop_line.contains("Python retirement"));
    }

    #[test]
    fn rejects_export_artifact_cleanup_evidence_without_completed_download_ready_archive() {
        let base_export = ExportHistoryJobContract {
            job_id: "00000000-0000-0000-0000-000000000102".to_string(),
            status: "completed".to_string(),
            filename: Some("00000000-0000-0000-0000-000000000102.tar.gz".to_string()),
            size_bytes: Some(4096),
            created_at: "2026-02-09T12:00:00Z".to_string(),
            updated_at: "2026-02-09T12:05:00Z".to_string(),
            error_message: None,
            export_file_exists: true,
        };

        let mut running = base_export.clone();
        running.status = "running".to_string();
        let running_error =
            materialize_export_artifact_cleanup_evidence(&ExportArtifactCleanupEvidenceRequest {
                export: running,
            })
            .expect_err("running export should fail");
        assert_eq!(running_error, "export artifact job must be completed");

        let mut missing_file = base_export.clone();
        missing_file.export_file_exists = false;
        let missing_file_error =
            materialize_export_artifact_cleanup_evidence(&ExportArtifactCleanupEvidenceRequest {
                export: missing_file,
            })
            .expect_err("completed export without file should fail");
        assert_eq!(missing_file_error, "export artifact must be download ready");

        let mut wrong_extension = base_export.clone();
        wrong_extension.filename = Some("00000000-0000-0000-0000-000000000102.zip".to_string());
        let wrong_extension_error =
            materialize_export_artifact_cleanup_evidence(&ExportArtifactCleanupEvidenceRequest {
                export: wrong_extension,
            })
            .expect_err("non tarball export should fail");
        assert_eq!(
            wrong_extension_error,
            "export artifact filename must end with .tar.gz"
        );

        let mut nested_path = base_export.clone();
        nested_path.filename = Some("../00000000-0000-0000-0000-000000000102.tar.gz".to_string());
        let nested_path_error =
            materialize_export_artifact_cleanup_evidence(&ExportArtifactCleanupEvidenceRequest {
                export: nested_path,
            })
            .expect_err("path-shaped export artifact filename should fail");
        assert_eq!(
            nested_path_error,
            "export artifact filename must be a basename .tar.gz"
        );

        let mut invalid_job_id = base_export.clone();
        invalid_job_id.job_id = "export-job".to_string();
        invalid_job_id.filename = Some("export-job.tar.gz".to_string());
        let invalid_job_id_error =
            materialize_export_artifact_cleanup_evidence(&ExportArtifactCleanupEvidenceRequest {
                export: invalid_job_id,
            })
            .expect_err("export cleanup evidence should require canonical job id");
        assert_eq!(
            invalid_job_id_error,
            "export artifact job_id must be a canonical UUID"
        );

        let mut wrong_job_archive = base_export.clone();
        wrong_job_archive.filename =
            Some("00000000-0000-0000-0000-000000000999.tar.gz".to_string());
        let wrong_job_archive_error =
            materialize_export_artifact_cleanup_evidence(&ExportArtifactCleanupEvidenceRequest {
                export: wrong_job_archive,
            })
            .expect_err("export cleanup evidence should bind filename to job_id");
        assert_eq!(
            wrong_job_archive_error,
            "export artifact filename must match job_id archive"
        );

        let mut empty_file = base_export;
        empty_file.size_bytes = Some(0);
        let empty_file_error =
            materialize_export_artifact_cleanup_evidence(&ExportArtifactCleanupEvidenceRequest {
                export: empty_file,
            })
            .expect_err("empty export should fail");
        assert_eq!(
            empty_file_error,
            "export artifact size_bytes must be positive"
        );
    }
}
