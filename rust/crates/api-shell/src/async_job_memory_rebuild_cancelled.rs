use serde::{Deserialize, Serialize};
use serde_json::Value;

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryRebuildCancelResponseContract {
    pub ok: bool,
    pub discard: bool,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MemoryRebuildCancelledStatusContract {
    pub status: String,
    pub progress_present: bool,
    pub result_required_keys: Vec<String>,
    pub expected_result: Value,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MemoryRebuildCancelledContracts {
    pub cancel_response: MemoryRebuildCancelResponseContract,
    pub cancelled_status_shape: MemoryRebuildCancelledStatusContract,
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use super::MemoryRebuildCancelledContracts;

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn memory_rebuild_cancelled_contracts_fixture_is_self_consistent() {
        let raw = fs::read_to_string(fixture_path(
            "async_job_memory_rebuild_cancelled_contracts.json",
        ))
        .expect("fixture should exist");
        let contracts: MemoryRebuildCancelledContracts =
            serde_json::from_str(&raw).expect("fixture should be valid json");

        assert!(
            contracts.cancel_response.ok || !contracts.cancel_response.discard,
            "discard response cannot be true when ok is false"
        );

        let cancelled_shape = &contracts.cancelled_status_shape;
        assert!(
            !cancelled_shape.status.is_empty(),
            "status should not be empty"
        );

        let result_object = cancelled_shape
            .expected_result
            .as_object()
            .expect("expected_result should be an object");
        for key in &cancelled_shape.result_required_keys {
            assert!(
                result_object.contains_key(key),
                "expected_result should contain required key: {key}"
            );
        }
    }
}
