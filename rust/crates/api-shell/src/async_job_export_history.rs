use serde::{Deserialize, Serialize};

use crate::async_job_backup_job_status::EXPORT_FAILURE_MESSAGE;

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

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::{
        ExportHistoryContracts, ExportHistoryJobContract, export_history_contracts,
        materialize_export_history_response,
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
}
