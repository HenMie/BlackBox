use serde::{Deserialize, Serialize};
use serde_json::Value;

pub const MEMORY_REBUILD_ACCEPTED_MODES: [&str; 3] = ["vectors", "table_fill", "all"];

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryRebuildStartRequestContract {
    pub mode: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub start_from: Option<u64>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryRebuildStartExpectedContract {
    pub mode: String,
    pub start_from: Option<u64>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryRebuildStartRequestCase {
    pub name: String,
    pub request: MemoryRebuildStartRequestContract,
    pub expected: MemoryRebuildStartExpectedContract,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MemoryRebuildStartInvalidCase {
    pub name: String,
    pub request: Value,
    pub expected_error_contains: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryRebuildStartResponseContract {
    pub job_id: String,
    pub status: String,
    pub mode: String,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MemoryRebuildStartContracts {
    pub accepted_modes: Vec<String>,
    pub request_cases: Vec<MemoryRebuildStartRequestCase>,
    pub invalid_cases: Vec<MemoryRebuildStartInvalidCase>,
    pub response_contract: MemoryRebuildStartResponseContract,
}

pub fn validate_memory_rebuild_start_mode(mode: &str) -> Result<(), &'static str> {
    if MEMORY_REBUILD_ACCEPTED_MODES.contains(&mode) {
        Ok(())
    } else {
        Err("String should match pattern")
    }
}

pub fn memory_rebuild_start_contracts() -> MemoryRebuildStartContracts {
    MemoryRebuildStartContracts {
        accepted_modes: MEMORY_REBUILD_ACCEPTED_MODES
            .iter()
            .map(|mode| (*mode).to_string())
            .collect(),
        request_cases: vec![
            MemoryRebuildStartRequestCase {
                name: "vectors_without_start_from_keeps_null_offset".to_string(),
                request: MemoryRebuildStartRequestContract {
                    mode: "vectors".to_string(),
                    start_from: None,
                },
                expected: MemoryRebuildStartExpectedContract {
                    mode: "vectors".to_string(),
                    start_from: None,
                },
            },
            MemoryRebuildStartRequestCase {
                name: "table_fill_with_zero_start_from_is_accepted".to_string(),
                request: MemoryRebuildStartRequestContract {
                    mode: "table_fill".to_string(),
                    start_from: Some(0),
                },
                expected: MemoryRebuildStartExpectedContract {
                    mode: "table_fill".to_string(),
                    start_from: Some(0),
                },
            },
            MemoryRebuildStartRequestCase {
                name: "all_with_nonzero_start_from_is_accepted".to_string(),
                request: MemoryRebuildStartRequestContract {
                    mode: "all".to_string(),
                    start_from: Some(50),
                },
                expected: MemoryRebuildStartExpectedContract {
                    mode: "all".to_string(),
                    start_from: Some(50),
                },
            },
        ],
        invalid_cases: vec![
            MemoryRebuildStartInvalidCase {
                name: "negative_start_from_is_rejected".to_string(),
                request: serde_json::json!({
                    "mode": "vectors",
                    "start_from": -1,
                }),
                expected_error_contains: "greater than or equal to 0".to_string(),
            },
            MemoryRebuildStartInvalidCase {
                name: "unknown_mode_is_rejected".to_string(),
                request: serde_json::json!({
                    "mode": "archive",
                }),
                expected_error_contains: "String should match pattern".to_string(),
            },
        ],
        response_contract: MemoryRebuildStartResponseContract {
            job_id: "00000000-0000-0000-0000-000000000010".to_string(),
            status: "pending".to_string(),
            mode: "vectors".to_string(),
        },
    }
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::{memory_rebuild_start_contracts, validate_memory_rebuild_start_mode};

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn memory_rebuild_start_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path(
            "async_job_memory_rebuild_start_contracts.json",
        ))
        .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");

        let actual = serde_json::to_value(memory_rebuild_start_contracts())
            .expect("contracts should serialize");
        assert_eq!(actual, json);
    }

    #[test]
    fn validate_memory_rebuild_start_mode_rejects_unknown_mode() {
        assert_eq!(
            validate_memory_rebuild_start_mode("archive"),
            Err("String should match pattern")
        );
    }
}
