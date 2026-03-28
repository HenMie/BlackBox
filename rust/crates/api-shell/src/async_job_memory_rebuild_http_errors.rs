use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryRebuildHttpErrorCase {
    pub status_code: u16,
    pub detail: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryRebuildHttpErrorContracts {
    pub start_conflict: MemoryRebuildHttpErrorCase,
    pub status_not_found: MemoryRebuildHttpErrorCase,
    pub cancel_not_found: MemoryRebuildHttpErrorCase,
    pub start_enqueue_failure: MemoryRebuildHttpErrorCase,
}

pub fn memory_rebuild_http_error_contracts() -> MemoryRebuildHttpErrorContracts {
    MemoryRebuildHttpErrorContracts {
        start_conflict: MemoryRebuildHttpErrorCase {
            status_code: 409,
            detail: "A rebuild job is already active for this character".to_string(),
        },
        status_not_found: MemoryRebuildHttpErrorCase {
            status_code: 404,
            detail: "Job not found".to_string(),
        },
        cancel_not_found: MemoryRebuildHttpErrorCase {
            status_code: 404,
            detail: "Job not found or not cancellable".to_string(),
        },
        start_enqueue_failure: MemoryRebuildHttpErrorCase {
            status_code: 500,
            detail: "Failed to start rebuild job".to_string(),
        },
    }
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use super::{MemoryRebuildHttpErrorContracts, memory_rebuild_http_error_contracts};

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn memory_rebuild_http_error_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path(
            "async_job_memory_rebuild_http_error_contracts.json",
        ))
        .expect("fixture should exist");
        let contracts: MemoryRebuildHttpErrorContracts =
            serde_json::from_str(&raw).expect("fixture should be valid json");

        assert_eq!(memory_rebuild_http_error_contracts(), contracts);
    }
}
