use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryRebuildErrorContractCase {
    pub name: String,
    pub raw_error: String,
    pub expected_error: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryRebuildErrorContracts {
    pub cases: Vec<MemoryRebuildErrorContractCase>,
}

pub fn memory_rebuild_error_contracts() -> MemoryRebuildErrorContracts {
    MemoryRebuildErrorContracts {
        cases: vec![
            MemoryRebuildErrorContractCase {
                name: "connection_timeout_maps_to_connection_message".to_string(),
                raw_error: "embedding connection timeout while talking to provider".to_string(),
                expected_error: "Embedding service connection failed. Please check your model preset configuration and try again.".to_string(),
            },
            MemoryRebuildErrorContractCase {
                name: "missing_model_maps_to_configuration_message".to_string(),
                raw_error: "no model configured for this character".to_string(),
                expected_error:
                    "No embedding model configured. Please set up an embedding model in settings."
                        .to_string(),
            },
            MemoryRebuildErrorContractCase {
                name: "auth_failure_maps_to_api_key_message".to_string(),
                raw_error: "embedding provider returned 401 invalid api key".to_string(),
                expected_error:
                    "Embedding API authentication failed. Please check your API key."
                        .to_string(),
            },
            MemoryRebuildErrorContractCase {
                name: "rate_limit_maps_to_retry_later_message".to_string(),
                raw_error: "provider returned 429 rate limit exceeded".to_string(),
                expected_error:
                    "Embedding API rate limit exceeded. Please wait a moment and try again."
                        .to_string(),
            },
            MemoryRebuildErrorContractCase {
                name: "unknown_error_maps_to_generic_message".to_string(),
                raw_error: "unexpected serializer panic in rebuild pipeline".to_string(),
                expected_error: "Memory rebuild failed. Please try again or contact support."
                    .to_string(),
            },
        ],
    }
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::memory_rebuild_error_contracts;

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn memory_rebuild_error_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path(
            "async_job_memory_rebuild_error_contracts.json",
        ))
        .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");

        let actual = serde_json::to_value(memory_rebuild_error_contracts())
            .expect("contracts should serialize");
        assert_eq!(actual, json);
    }
}
