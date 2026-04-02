use serde::{Deserialize, Serialize};
use serde_json::{Map, Value};

pub const EXPORT_FAILURE_MESSAGE: &str =
    "Export failed. Please try again. If the problem persists, contact support.";

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct AsyncJobBackupStatusJobContract {
    pub id: String,
    pub job_type: String,
    pub status: String,
    pub result: Value,
    pub error_message: Option<String>,
    pub created_at: String,
    pub updated_at: String,
    pub export_file_exists: bool,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct AsyncJobBackupStatusResponseContract {
    pub id: String,
    pub job_type: String,
    pub status: String,
    pub result: Option<Value>,
    pub error_message: Option<String>,
    pub created_at: String,
    pub updated_at: String,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct AsyncJobBackupStatusContractCase {
    pub name: String,
    pub job: AsyncJobBackupStatusJobContract,
    pub expected_response: AsyncJobBackupStatusResponseContract,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct AsyncJobBackupStatusErrorContract {
    pub status_code: u16,
    pub detail: String,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct AsyncJobBackupStatusContracts {
    pub cases: Vec<AsyncJobBackupStatusContractCase>,
    pub not_found_error: AsyncJobBackupStatusErrorContract,
}

pub fn async_job_backup_job_status_contracts() -> AsyncJobBackupStatusContracts {
    AsyncJobBackupStatusContracts {
        cases: vec![
            AsyncJobBackupStatusContractCase {
                name: "completed_export_exposes_only_public_metadata".to_string(),
                job: AsyncJobBackupStatusJobContract {
                    id: "00000000-0000-0000-0000-000000000099".to_string(),
                    job_type: "export".to_string(),
                    status: "completed".to_string(),
                    result: serde_json::json!({
                        "filename": "00000000-0000-0000-0000-000000000099.tar.gz",
                        "size_bytes": 1024,
                        "error": "internal traceback",
                    }),
                    error_message: None,
                    created_at: "2026-02-09T00:00:00Z".to_string(),
                    updated_at: "2026-02-09T00:00:00Z".to_string(),
                    export_file_exists: true,
                },
                expected_response: AsyncJobBackupStatusResponseContract {
                    id: "00000000-0000-0000-0000-000000000099".to_string(),
                    job_type: "export".to_string(),
                    status: "completed".to_string(),
                    result: Some(serde_json::json!({
                        "download_ready": true,
                        "filename": "00000000-0000-0000-0000-000000000099.tar.gz",
                        "size_bytes": 1024,
                    })),
                    error_message: None,
                    created_at: "2026-02-09T00:00:00Z".to_string(),
                    updated_at: "2026-02-09T00:00:00Z".to_string(),
                },
            },
            AsyncJobBackupStatusContractCase {
                name: "failed_export_sanitizes_error_message".to_string(),
                job: AsyncJobBackupStatusJobContract {
                    id: "00000000-0000-0000-0000-000000000099".to_string(),
                    job_type: "export".to_string(),
                    status: "failed".to_string(),
                    result: Value::Null,
                    error_message: Some(
                        "type object 'Message' has no attribute 'user_id'".to_string(),
                    ),
                    created_at: "2026-02-09T00:00:00Z".to_string(),
                    updated_at: "2026-02-09T00:00:00Z".to_string(),
                    export_file_exists: false,
                },
                expected_response: AsyncJobBackupStatusResponseContract {
                    id: "00000000-0000-0000-0000-000000000099".to_string(),
                    job_type: "export".to_string(),
                    status: "failed".to_string(),
                    result: None,
                    error_message: Some(EXPORT_FAILURE_MESSAGE.to_string()),
                    created_at: "2026-02-09T00:00:00Z".to_string(),
                    updated_at: "2026-02-09T00:00:00Z".to_string(),
                },
            },
            AsyncJobBackupStatusContractCase {
                name: "pending_export_keeps_public_result_and_error_empty".to_string(),
                job: AsyncJobBackupStatusJobContract {
                    id: "00000000-0000-0000-0000-000000000099".to_string(),
                    job_type: "export".to_string(),
                    status: "pending".to_string(),
                    result: Value::Null,
                    error_message: None,
                    created_at: "2026-02-09T00:00:00Z".to_string(),
                    updated_at: "2026-02-09T00:00:00Z".to_string(),
                    export_file_exists: false,
                },
                expected_response: AsyncJobBackupStatusResponseContract {
                    id: "00000000-0000-0000-0000-000000000099".to_string(),
                    job_type: "export".to_string(),
                    status: "pending".to_string(),
                    result: None,
                    error_message: None,
                    created_at: "2026-02-09T00:00:00Z".to_string(),
                    updated_at: "2026-02-09T00:00:00Z".to_string(),
                },
            },
            AsyncJobBackupStatusContractCase {
                name: "completed_export_without_archive_marks_download_not_ready".to_string(),
                job: AsyncJobBackupStatusJobContract {
                    id: "00000000-0000-0000-0000-000000000099".to_string(),
                    job_type: "export".to_string(),
                    status: "completed".to_string(),
                    result: serde_json::json!({
                        "filename": "00000000-0000-0000-0000-000000000099.tar.gz",
                        "size_bytes": 2048,
                    }),
                    error_message: None,
                    created_at: "2026-02-09T00:00:00Z".to_string(),
                    updated_at: "2026-02-09T00:00:00Z".to_string(),
                    export_file_exists: false,
                },
                expected_response: AsyncJobBackupStatusResponseContract {
                    id: "00000000-0000-0000-0000-000000000099".to_string(),
                    job_type: "export".to_string(),
                    status: "completed".to_string(),
                    result: Some(serde_json::json!({
                        "download_ready": false,
                        "filename": "00000000-0000-0000-0000-000000000099.tar.gz",
                        "size_bytes": 2048,
                    })),
                    error_message: None,
                    created_at: "2026-02-09T00:00:00Z".to_string(),
                    updated_at: "2026-02-09T00:00:00Z".to_string(),
                },
            },
            AsyncJobBackupStatusContractCase {
                name: "running_export_keeps_public_result_and_error_empty".to_string(),
                job: AsyncJobBackupStatusJobContract {
                    id: "00000000-0000-0000-0000-000000000099".to_string(),
                    job_type: "export".to_string(),
                    status: "running".to_string(),
                    result: Value::Null,
                    error_message: None,
                    created_at: "2026-02-09T00:00:00Z".to_string(),
                    updated_at: "2026-02-09T00:00:00Z".to_string(),
                    export_file_exists: false,
                },
                expected_response: AsyncJobBackupStatusResponseContract {
                    id: "00000000-0000-0000-0000-000000000099".to_string(),
                    job_type: "export".to_string(),
                    status: "running".to_string(),
                    result: None,
                    error_message: None,
                    created_at: "2026-02-09T00:00:00Z".to_string(),
                    updated_at: "2026-02-09T00:00:00Z".to_string(),
                },
            },
            AsyncJobBackupStatusContractCase {
                name: "pending_restore_keeps_public_result_and_error_empty".to_string(),
                job: AsyncJobBackupStatusJobContract {
                    id: "00000000-0000-0000-0000-000000000099".to_string(),
                    job_type: "restore".to_string(),
                    status: "pending".to_string(),
                    result: Value::Null,
                    error_message: None,
                    created_at: "2026-02-09T00:00:00Z".to_string(),
                    updated_at: "2026-02-09T00:00:00Z".to_string(),
                    export_file_exists: false,
                },
                expected_response: AsyncJobBackupStatusResponseContract {
                    id: "00000000-0000-0000-0000-000000000099".to_string(),
                    job_type: "restore".to_string(),
                    status: "pending".to_string(),
                    result: None,
                    error_message: None,
                    created_at: "2026-02-09T00:00:00Z".to_string(),
                    updated_at: "2026-02-09T00:00:00Z".to_string(),
                },
            },
            AsyncJobBackupStatusContractCase {
                name: "running_restore_keeps_public_result_and_error_empty".to_string(),
                job: AsyncJobBackupStatusJobContract {
                    id: "00000000-0000-0000-0000-000000000099".to_string(),
                    job_type: "restore".to_string(),
                    status: "running".to_string(),
                    result: Value::Null,
                    error_message: None,
                    created_at: "2026-02-09T00:00:00Z".to_string(),
                    updated_at: "2026-02-09T00:00:00Z".to_string(),
                    export_file_exists: false,
                },
                expected_response: AsyncJobBackupStatusResponseContract {
                    id: "00000000-0000-0000-0000-000000000099".to_string(),
                    job_type: "restore".to_string(),
                    status: "running".to_string(),
                    result: None,
                    error_message: None,
                    created_at: "2026-02-09T00:00:00Z".to_string(),
                    updated_at: "2026-02-09T00:00:00Z".to_string(),
                },
            },
            AsyncJobBackupStatusContractCase {
                name: "restore_job_preserves_public_result_and_error".to_string(),
                job: AsyncJobBackupStatusJobContract {
                    id: "00000000-0000-0000-0000-000000000099".to_string(),
                    job_type: "restore".to_string(),
                    status: "failed".to_string(),
                    result: serde_json::json!({
                        "status": "error",
                        "error": "restore exploded",
                    }),
                    error_message: Some("restore exploded".to_string()),
                    created_at: "2026-02-09T00:00:00Z".to_string(),
                    updated_at: "2026-02-09T00:00:00Z".to_string(),
                    export_file_exists: false,
                },
                expected_response: AsyncJobBackupStatusResponseContract {
                    id: "00000000-0000-0000-0000-000000000099".to_string(),
                    job_type: "restore".to_string(),
                    status: "failed".to_string(),
                    result: Some(serde_json::json!({
                        "status": "error",
                        "error": "restore exploded",
                    })),
                    error_message: Some("restore exploded".to_string()),
                    created_at: "2026-02-09T00:00:00Z".to_string(),
                    updated_at: "2026-02-09T00:00:00Z".to_string(),
                },
            },
            AsyncJobBackupStatusContractCase {
                name: "failed_restore_surfaces_public_error_without_result".to_string(),
                job: AsyncJobBackupStatusJobContract {
                    id: "00000000-0000-0000-0000-000000000099".to_string(),
                    job_type: "restore".to_string(),
                    status: "failed".to_string(),
                    result: Value::Null,
                    error_message: Some("restore exploded".to_string()),
                    created_at: "2026-02-09T00:00:00Z".to_string(),
                    updated_at: "2026-02-09T00:00:00Z".to_string(),
                    export_file_exists: false,
                },
                expected_response: AsyncJobBackupStatusResponseContract {
                    id: "00000000-0000-0000-0000-000000000099".to_string(),
                    job_type: "restore".to_string(),
                    status: "failed".to_string(),
                    result: None,
                    error_message: Some("restore exploded".to_string()),
                    created_at: "2026-02-09T00:00:00Z".to_string(),
                    updated_at: "2026-02-09T00:00:00Z".to_string(),
                },
            },
            AsyncJobBackupStatusContractCase {
                name: "completed_restore_preserves_public_result_payload".to_string(),
                job: AsyncJobBackupStatusJobContract {
                    id: "00000000-0000-0000-0000-000000000099".to_string(),
                    job_type: "restore".to_string(),
                    status: "completed".to_string(),
                    result: serde_json::json!({
                        "status": "ok",
                        "message": "Restore completed successfully",
                        "queued_rebuild_jobs": [
                            {
                                "character_id": "00000000-0000-0000-0000-000000000010",
                                "job_id": "00000000-0000-0000-0000-000000000011",
                            }
                        ],
                        "warnings": [
                            "Failed to queue vector rebuild for character 00000000-0000-0000-0000-000000000010: timeout"
                        ],
                    }),
                    error_message: None,
                    created_at: "2026-02-09T00:00:00Z".to_string(),
                    updated_at: "2026-02-09T00:00:00Z".to_string(),
                    export_file_exists: false,
                },
                expected_response: AsyncJobBackupStatusResponseContract {
                    id: "00000000-0000-0000-0000-000000000099".to_string(),
                    job_type: "restore".to_string(),
                    status: "completed".to_string(),
                    result: Some(serde_json::json!({
                        "status": "ok",
                        "message": "Restore completed successfully",
                        "queued_rebuild_jobs": [
                            {
                                "character_id": "00000000-0000-0000-0000-000000000010",
                                "job_id": "00000000-0000-0000-0000-000000000011",
                            }
                        ],
                        "warnings": [
                            "Failed to queue vector rebuild for character 00000000-0000-0000-0000-000000000010: timeout"
                        ],
                    })),
                    error_message: None,
                    created_at: "2026-02-09T00:00:00Z".to_string(),
                    updated_at: "2026-02-09T00:00:00Z".to_string(),
                },
            },
            AsyncJobBackupStatusContractCase {
                name: "running_import_keeps_public_result_and_error_empty".to_string(),
                job: AsyncJobBackupStatusJobContract {
                    id: "00000000-0000-0000-0000-000000000099".to_string(),
                    job_type: "import".to_string(),
                    status: "running".to_string(),
                    result: Value::Null,
                    error_message: None,
                    created_at: "2026-02-09T00:00:00Z".to_string(),
                    updated_at: "2026-02-09T00:00:00Z".to_string(),
                    export_file_exists: false,
                },
                expected_response: AsyncJobBackupStatusResponseContract {
                    id: "00000000-0000-0000-0000-000000000099".to_string(),
                    job_type: "import".to_string(),
                    status: "running".to_string(),
                    result: None,
                    error_message: None,
                    created_at: "2026-02-09T00:00:00Z".to_string(),
                    updated_at: "2026-02-09T00:00:00Z".to_string(),
                },
            },
            AsyncJobBackupStatusContractCase {
                name: "failed_import_surfaces_public_error_without_result".to_string(),
                job: AsyncJobBackupStatusJobContract {
                    id: "00000000-0000-0000-0000-000000000099".to_string(),
                    job_type: "import".to_string(),
                    status: "failed".to_string(),
                    result: Value::Null,
                    error_message: Some("Import failed because archive was malformed".to_string()),
                    created_at: "2026-02-09T00:00:00Z".to_string(),
                    updated_at: "2026-02-09T00:00:00Z".to_string(),
                    export_file_exists: false,
                },
                expected_response: AsyncJobBackupStatusResponseContract {
                    id: "00000000-0000-0000-0000-000000000099".to_string(),
                    job_type: "import".to_string(),
                    status: "failed".to_string(),
                    result: None,
                    error_message: Some("Import failed because archive was malformed".to_string()),
                    created_at: "2026-02-09T00:00:00Z".to_string(),
                    updated_at: "2026-02-09T00:00:00Z".to_string(),
                },
            },
            AsyncJobBackupStatusContractCase {
                name: "completed_import_preserves_public_result_payload".to_string(),
                job: AsyncJobBackupStatusJobContract {
                    id: "00000000-0000-0000-0000-000000000099".to_string(),
                    job_type: "import".to_string(),
                    status: "completed".to_string(),
                    result: serde_json::json!({
                        "status": "ok",
                        "message": "Import (replace) completed",
                        "queued_rebuild_jobs": [
                            {
                                "character_id": "00000000-0000-0000-0000-000000000012",
                                "job_id": "00000000-0000-0000-0000-000000000013",
                            }
                        ],
                        "warnings": [
                            "Failed to queue vector rebuild for character 00000000-0000-0000-0000-000000000012: timeout"
                        ],
                    }),
                    error_message: None,
                    created_at: "2026-02-09T00:00:00Z".to_string(),
                    updated_at: "2026-02-09T00:00:00Z".to_string(),
                    export_file_exists: false,
                },
                expected_response: AsyncJobBackupStatusResponseContract {
                    id: "00000000-0000-0000-0000-000000000099".to_string(),
                    job_type: "import".to_string(),
                    status: "completed".to_string(),
                    result: Some(serde_json::json!({
                        "status": "ok",
                        "message": "Import (replace) completed",
                        "queued_rebuild_jobs": [
                            {
                                "character_id": "00000000-0000-0000-0000-000000000012",
                                "job_id": "00000000-0000-0000-0000-000000000013",
                            }
                        ],
                        "warnings": [
                            "Failed to queue vector rebuild for character 00000000-0000-0000-0000-000000000012: timeout"
                        ],
                    })),
                    error_message: None,
                    created_at: "2026-02-09T00:00:00Z".to_string(),
                    updated_at: "2026-02-09T00:00:00Z".to_string(),
                },
            },
        ],
        not_found_error: AsyncJobBackupStatusErrorContract {
            status_code: 404,
            detail: "Async Job not found".to_string(),
        },
    }
}

pub fn public_backup_job_result(job: &AsyncJobBackupStatusJobContract) -> Option<Value> {
    let result = job.result.as_object()?;
    if job.job_type != "export" {
        return Some(Value::Object(result.clone()));
    }

    let mut public = Map::from_iter([(
        "download_ready".to_string(),
        Value::Bool(job.status == "completed" && job.export_file_exists),
    )]);
    if let Some(filename) = result.get("filename").and_then(Value::as_str) {
        public.insert("filename".to_string(), Value::String(filename.to_string()));
    }
    if let Some(size_bytes) = result.get("size_bytes").and_then(Value::as_i64) {
        public.insert("size_bytes".to_string(), Value::from(size_bytes));
    }
    Some(Value::Object(public))
}

pub fn public_backup_job_error_message(job: &AsyncJobBackupStatusJobContract) -> Option<String> {
    let error_message = job.error_message.as_deref()?;
    if job.job_type == "export" {
        return Some(EXPORT_FAILURE_MESSAGE.to_string());
    }
    Some(error_message.to_string())
}

pub fn materialize_async_job_backup_status(
    job: &AsyncJobBackupStatusJobContract,
) -> AsyncJobBackupStatusResponseContract {
    AsyncJobBackupStatusResponseContract {
        id: job.id.clone(),
        job_type: job.job_type.clone(),
        status: job.status.clone(),
        result: public_backup_job_result(job),
        error_message: public_backup_job_error_message(job),
        created_at: job.created_at.clone(),
        updated_at: job.updated_at.clone(),
    }
}

pub fn materialize_async_job_backup_status_not_found_error() -> AsyncJobBackupStatusErrorContract {
    async_job_backup_job_status_contracts().not_found_error
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::{
        AsyncJobBackupStatusContracts, async_job_backup_job_status_contracts,
        materialize_async_job_backup_status, materialize_async_job_backup_status_not_found_error,
    };

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn async_job_backup_status_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("async_job_backup_job_status_contracts.json"))
            .expect("fixture should exist");
        let contracts: AsyncJobBackupStatusContracts =
            serde_json::from_str(&raw).expect("fixture should be valid json");

        assert_eq!(async_job_backup_job_status_contracts(), contracts);

        for case in &contracts.cases {
            assert_eq!(
                materialize_async_job_backup_status(&case.job),
                case.expected_response
            );
        }
    }

    #[test]
    fn backup_status_fixture_round_trips_as_json_object() {
        let raw = fs::read_to_string(fixture_path("async_job_backup_job_status_contracts.json"))
            .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");
        assert!(
            json.is_object(),
            "backup status contracts should stay object-shaped"
        );
    }

    #[test]
    fn backup_status_not_found_materializer_reuses_contract() {
        assert_eq!(
            materialize_async_job_backup_status_not_found_error(),
            async_job_backup_job_status_contracts().not_found_error
        );
    }
}
