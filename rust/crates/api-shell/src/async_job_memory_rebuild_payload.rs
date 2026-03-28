use serde::{Deserialize, Serialize};
use serde_json::{Map, Value};
use uuid::Uuid;

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryRebuildStartPayloadRequest {
    pub character_id: String,
    pub mode: String,
    pub start_from: Option<u64>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryRebuildStartOrchestrationRequest {
    pub user_id: Uuid,
    pub character_id: Uuid,
    pub mode: String,
    pub start_from: Option<u64>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MemoryRebuildCancelPayloadRequest {
    pub payload: Map<String, Value>,
    pub discard: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryRebuildCancelOrchestrationRequest {
    pub user_id: Uuid,
    pub character_id: Uuid,
    pub job_id: Uuid,
    pub discard: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryRebuildStartPayloadInput {
    pub mode: String,
    pub start_from: Option<u64>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryRebuildStartPayloadCase {
    pub input: MemoryRebuildStartPayloadInput,
    pub expected: Map<String, Value>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryRebuildCancelPayloadCase {
    pub input: Map<String, Value>,
    pub discard: bool,
    pub expected: Map<String, Value>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryRebuildPayloadContracts {
    pub start_payload: MemoryRebuildStartPayloadCase,
    pub default_start_payload: MemoryRebuildStartPayloadCase,
    pub cancel_payload: MemoryRebuildCancelPayloadCase,
    pub cancel_payload_noop: MemoryRebuildCancelPayloadCase,
}

pub fn build_memory_rebuild_start_payload(
    character_id: &str,
    mode: &str,
    start_from: Option<u64>,
) -> Map<String, Value> {
    Map::from_iter([
        (
            "character_id".to_string(),
            Value::String(character_id.to_string()),
        ),
        ("mode".to_string(), Value::String(mode.to_string())),
        (
            "start_from".to_string(),
            Value::from(start_from.unwrap_or(0)),
        ),
    ])
}

pub fn apply_memory_rebuild_cancel_payload(
    payload: &Map<String, Value>,
    discard: bool,
) -> Map<String, Value> {
    let mut updated = payload.clone();
    if discard {
        updated.insert("cancel_discard".to_string(), Value::Bool(true));
    }
    updated
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::{
        MemoryRebuildPayloadContracts, apply_memory_rebuild_cancel_payload,
        build_memory_rebuild_start_payload,
    };

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn memory_rebuild_payload_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path(
            "async_job_memory_rebuild_payload_contracts.json",
        ))
        .expect("fixture should exist");
        let contracts: MemoryRebuildPayloadContracts =
            serde_json::from_str(&raw).expect("fixture should be valid json");

        assert_eq!(
            build_memory_rebuild_start_payload(
                "00000000-0000-0000-0000-000000000002",
                &contracts.start_payload.input.mode,
                contracts.start_payload.input.start_from,
            ),
            contracts.start_payload.expected
        );
        assert_eq!(
            build_memory_rebuild_start_payload(
                "00000000-0000-0000-0000-000000000002",
                &contracts.default_start_payload.input.mode,
                contracts.default_start_payload.input.start_from,
            ),
            contracts.default_start_payload.expected
        );
        assert_eq!(
            apply_memory_rebuild_cancel_payload(
                &contracts.cancel_payload.input,
                contracts.cancel_payload.discard,
            ),
            contracts.cancel_payload.expected
        );
        assert_eq!(
            apply_memory_rebuild_cancel_payload(
                &contracts.cancel_payload_noop.input,
                contracts.cancel_payload_noop.discard,
            ),
            contracts.cancel_payload_noop.expected
        );
    }

    #[test]
    fn payload_fixture_round_trips_as_json_object() {
        let raw = fs::read_to_string(fixture_path(
            "async_job_memory_rebuild_payload_contracts.json",
        ))
        .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");
        assert!(
            json.is_object(),
            "payload contracts should stay object-shaped"
        );
    }
}
