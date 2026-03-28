use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryRebuildEstimateContract {
    pub conversation_count: u64,
    pub message_count: u64,
    pub context_depth: u64,
    pub update_frequency: u64,
    pub table_fill_batches: u64,
}

pub fn memory_rebuild_estimate_contract() -> MemoryRebuildEstimateContract {
    MemoryRebuildEstimateContract {
        conversation_count: 10,
        message_count: 100,
        context_depth: 5,
        update_frequency: 2,
        table_fill_batches: 24,
    }
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::memory_rebuild_estimate_contract;

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn memory_rebuild_estimate_contract_matches_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path(
            "async_job_memory_rebuild_estimate_contracts.json",
        ))
        .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");

        let actual = serde_json::to_value(memory_rebuild_estimate_contract())
            .expect("contract should serialize");
        assert_eq!(actual, json);
    }
}
