use serde::{Deserialize, Serialize};
use serde_json::Value;

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MemoryRebuildActiveJobContract {
    pub status: String,
    pub mode: String,
    pub result: Value,
    pub error_message: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MemoryRebuildActiveCase {
    pub name: String,
    pub job: Option<MemoryRebuildActiveJobContract>,
    pub expected_response: Value,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MemoryRebuildActiveContracts {
    pub cases: Vec<MemoryRebuildActiveCase>,
}

pub fn memory_rebuild_active_contracts() -> MemoryRebuildActiveContracts {
    MemoryRebuildActiveContracts {
        cases: vec![
            MemoryRebuildActiveCase {
                name: "missing_job_returns_null".to_string(),
                job: None,
                expected_response: Value::Null,
            },
            MemoryRebuildActiveCase {
                name: "running_job_exposes_progress_only".to_string(),
                job: Some(MemoryRebuildActiveJobContract {
                    status: "running".to_string(),
                    mode: "vectors".to_string(),
                    result: serde_json::json!({
                        "stage": "vectorizing",
                        "processed": 3,
                        "total": 10,
                    }),
                    error_message: None,
                }),
                expected_response: serde_json::json!({
                    "job_id": "00000000-0000-0000-0000-000000000099",
                    "status": "running",
                    "mode": "vectors",
                    "progress": {
                        "stage": "vectorizing",
                        "processed": 3,
                        "total": 10,
                    },
                    "result": null,
                    "error": null,
                    "created_at": "2026-01-01T00:00:00Z",
                    "updated_at": "2026-01-01T00:00:00Z",
                }),
            },
            MemoryRebuildActiveCase {
                name: "completed_job_exposes_result_only".to_string(),
                job: Some(MemoryRebuildActiveJobContract {
                    status: "completed".to_string(),
                    mode: "table_fill".to_string(),
                    result: serde_json::json!({
                        "status": "completed",
                        "processed": 10,
                        "total": 10,
                    }),
                    error_message: None,
                }),
                expected_response: serde_json::json!({
                    "job_id": "00000000-0000-0000-0000-000000000099",
                    "status": "completed",
                    "mode": "table_fill",
                    "progress": null,
                    "result": {
                        "status": "completed",
                        "processed": 10,
                        "total": 10,
                    },
                    "error": null,
                    "created_at": "2026-01-01T00:00:00Z",
                    "updated_at": "2026-01-01T00:00:00Z",
                }),
            },
            MemoryRebuildActiveCase {
                name: "failed_job_sanitizes_connection_error".to_string(),
                job: Some(MemoryRebuildActiveJobContract {
                    status: "failed".to_string(),
                    mode: "all".to_string(),
                    result: Value::Null,
                    error_message: Some(
                        "embedding connection timeout while talking to provider".to_string(),
                    ),
                }),
                expected_response: serde_json::json!({
                    "job_id": "00000000-0000-0000-0000-000000000099",
                    "status": "failed",
                    "mode": "all",
                    "progress": null,
                    "result": null,
                    "error": "Embedding service connection failed. Please check your model preset configuration and try again.",
                    "created_at": "2026-01-01T00:00:00Z",
                    "updated_at": "2026-01-01T00:00:00Z",
                }),
            },
        ],
    }
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::memory_rebuild_active_contracts;

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn memory_rebuild_active_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path(
            "async_job_memory_rebuild_active_contracts.json",
        ))
        .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");

        let actual = serde_json::to_value(memory_rebuild_active_contracts())
            .expect("contracts should serialize");
        assert_eq!(actual, json);
    }
}
