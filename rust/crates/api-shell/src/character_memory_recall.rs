use blackbox_memory_rag::{MemoryRecallConfigInput, normalize_memory_recall_config};
use blackbox_runtime_kernel::DomainError;
use serde::{Deserialize, Serialize};
use serde_json::{Map, Value};
use thiserror::Error;

const DEFAULT_VECTOR_MAX_DISTANCE: f64 = 0.85;
const DEFAULT_CHUNK_CONTEXT_ENABLED: bool = true;
const DEFAULT_CHUNK_CONTEXT_KEEP_K: u32 = 4;

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct CharacterMemoryRecallConfigPayload {
    pub vector_max_distance: f64,
    pub characters_recall_k: u32,
    pub events_recall_k: u32,
    pub tasks_recall_k: u32,
    pub characters_keep_k: u32,
    pub events_keep_k: u32,
    pub tasks_keep_k: u32,
    pub chat_recall_k: u32,
    pub chat_keep_k: u32,
    pub chunk_context_enabled: bool,
    pub chunk_context_keep_k: u32,
    pub recent_summary_skip_turns: u32,
    pub recent_summary_load_turns: u32,
    pub recent_summary_keep_k: u32,
}

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum MemoryRecallFieldState<'a> {
    Omitted,
    Null,
    Value(&'a Value),
}

#[derive(Debug, Error)]
pub enum CharacterMemoryRecallContractError {
    #[error("memory_recall_config must be an object")]
    InvalidShape,
    #[error("field {0} must be a bool")]
    InvalidBool(&'static str),
    #[error("field {0} must be an integer")]
    InvalidInteger(&'static str),
    #[error("field {0} must be a number")]
    InvalidNumber(&'static str),
    #[error(transparent)]
    Domain(#[from] DomainError),
}

pub fn default_character_memory_recall_config_payload() -> CharacterMemoryRecallConfigPayload {
    let normalized = normalize_memory_recall_config(None)
        .expect("default memory recall normalization should succeed");
    CharacterMemoryRecallConfigPayload {
        vector_max_distance: DEFAULT_VECTOR_MAX_DISTANCE,
        characters_recall_k: normalized.characters_recall_k,
        events_recall_k: normalized.events_recall_k,
        tasks_recall_k: normalized.tasks_recall_k,
        characters_keep_k: normalized.characters_keep_k,
        events_keep_k: normalized.events_keep_k,
        tasks_keep_k: normalized.tasks_keep_k,
        chat_recall_k: normalized.chat_recall_k,
        chat_keep_k: normalized.chat_keep_k,
        chunk_context_enabled: DEFAULT_CHUNK_CONTEXT_ENABLED,
        chunk_context_keep_k: DEFAULT_CHUNK_CONTEXT_KEEP_K,
        recent_summary_skip_turns: normalized.recent_summary_skip_turns,
        recent_summary_load_turns: normalized.recent_summary_load_turns,
        recent_summary_keep_k: normalized.recent_summary_keep_k,
    }
}

pub fn build_character_create_memory_recall_payload(
    raw: Option<&Value>,
) -> Result<CharacterMemoryRecallConfigPayload, CharacterMemoryRecallContractError> {
    build_character_response_memory_recall_payload(raw)
}

pub fn build_character_update_memory_recall_payload(
    raw: MemoryRecallFieldState<'_>,
) -> Result<Option<Value>, CharacterMemoryRecallContractError> {
    match raw {
        MemoryRecallFieldState::Omitted => Ok(None),
        MemoryRecallFieldState::Null => Ok(Some(
            serde_json::to_value(default_character_memory_recall_config_payload())
                .expect("default payload should serialize"),
        )),
        MemoryRecallFieldState::Value(value) => {
            let object = raw_object(value)?;
            validate_partial_payload(object)?;
            Ok(Some(Value::Object(build_sparse_update_payload(object)?)))
        }
    }
}

pub fn build_character_response_memory_recall_payload(
    raw: Option<&Value>,
) -> Result<CharacterMemoryRecallConfigPayload, CharacterMemoryRecallContractError> {
    match raw {
        None | Some(Value::Null) => Ok(default_character_memory_recall_config_payload()),
        Some(value) => build_full_payload(raw_object(value)?),
    }
}

fn raw_object(raw: &Value) -> Result<&Map<String, Value>, CharacterMemoryRecallContractError> {
    raw.as_object()
        .ok_or(CharacterMemoryRecallContractError::InvalidShape)
}

fn build_full_payload(
    raw: &Map<String, Value>,
) -> Result<CharacterMemoryRecallConfigPayload, CharacterMemoryRecallContractError> {
    let normalized = normalize_memory_recall_config(Some(&memory_rag_input(raw)?))?;
    Ok(CharacterMemoryRecallConfigPayload {
        vector_max_distance: optional_f64(raw, "vector_max_distance")?
            .unwrap_or(DEFAULT_VECTOR_MAX_DISTANCE),
        characters_recall_k: normalized.characters_recall_k,
        events_recall_k: normalized.events_recall_k,
        tasks_recall_k: normalized.tasks_recall_k,
        characters_keep_k: normalized.characters_keep_k,
        events_keep_k: normalized.events_keep_k,
        tasks_keep_k: normalized.tasks_keep_k,
        chat_recall_k: normalized.chat_recall_k,
        chat_keep_k: normalized.chat_keep_k,
        chunk_context_enabled: optional_bool(raw, "chunk_context_enabled")?
            .unwrap_or(DEFAULT_CHUNK_CONTEXT_ENABLED),
        chunk_context_keep_k: optional_u32(raw, "chunk_context_keep_k")?
            .unwrap_or(DEFAULT_CHUNK_CONTEXT_KEEP_K),
        recent_summary_skip_turns: normalized.recent_summary_skip_turns,
        recent_summary_load_turns: normalized.recent_summary_load_turns,
        recent_summary_keep_k: normalized.recent_summary_keep_k,
    })
}

fn validate_partial_payload(
    raw: &Map<String, Value>,
) -> Result<(), CharacterMemoryRecallContractError> {
    let input = memory_rag_input(raw)?;
    normalize_memory_recall_config(Some(&input))?;
    let _ = optional_f64(raw, "vector_max_distance")?;
    let _ = optional_bool(raw, "chunk_context_enabled")?;
    let _ = optional_u32(raw, "chunk_context_keep_k")?;
    Ok(())
}

fn build_sparse_update_payload(
    raw: &Map<String, Value>,
) -> Result<Map<String, Value>, CharacterMemoryRecallContractError> {
    let mut payload = Map::new();

    copy_number(raw, &mut payload, "vector_max_distance")?;
    copy_integer(raw, &mut payload, "characters_recall_k")?;
    copy_integer(raw, &mut payload, "events_recall_k")?;
    copy_integer(raw, &mut payload, "tasks_recall_k")?;
    copy_integer(raw, &mut payload, "characters_keep_k")?;
    copy_integer(raw, &mut payload, "events_keep_k")?;
    copy_integer(raw, &mut payload, "tasks_keep_k")?;
    copy_integer(raw, &mut payload, "chat_recall_k")?;
    copy_integer(raw, &mut payload, "chat_keep_k")?;
    copy_bool(raw, &mut payload, "chunk_context_enabled")?;
    copy_integer(raw, &mut payload, "chunk_context_keep_k")?;
    copy_integer(raw, &mut payload, "recent_summary_skip_turns")?;
    copy_integer(raw, &mut payload, "recent_summary_load_turns")?;
    copy_integer(raw, &mut payload, "recent_summary_keep_k")?;

    if !payload.contains_key("chat_recall_k")
        && let Some(value) = optional_u32(raw, "vector_top_k")?
    {
        payload.insert("chat_recall_k".to_string(), Value::from(value));
    }

    if let Some(value) = optional_u32(raw, "structured_top_k")? {
        for key in ["characters_recall_k", "events_recall_k", "tasks_recall_k"] {
            payload
                .entry(key.to_string())
                .or_insert_with(|| Value::from(value));
        }
    }

    if !payload.contains_key("recent_summary_skip_turns")
        && let Some(value) = optional_u32(raw, "summary_skip_turns")?
    {
        payload.insert("recent_summary_skip_turns".to_string(), Value::from(value));
    }

    if !payload.contains_key("recent_summary_load_turns")
        && let Some(value) = optional_u32(raw, "summary_load_turns")?
    {
        payload.insert("recent_summary_load_turns".to_string(), Value::from(value));
    }

    Ok(payload)
}

fn copy_integer(
    raw: &Map<String, Value>,
    payload: &mut Map<String, Value>,
    key: &'static str,
) -> Result<(), CharacterMemoryRecallContractError> {
    if let Some(value) = optional_u32(raw, key)? {
        payload.insert(key.to_string(), Value::from(value));
    }
    Ok(())
}

fn copy_number(
    raw: &Map<String, Value>,
    payload: &mut Map<String, Value>,
    key: &'static str,
) -> Result<(), CharacterMemoryRecallContractError> {
    if let Some(value) = optional_f64(raw, key)? {
        payload.insert(key.to_string(), Value::from(value));
    }
    Ok(())
}

fn copy_bool(
    raw: &Map<String, Value>,
    payload: &mut Map<String, Value>,
    key: &'static str,
) -> Result<(), CharacterMemoryRecallContractError> {
    if let Some(value) = optional_bool(raw, key)? {
        payload.insert(key.to_string(), Value::from(value));
    }
    Ok(())
}

fn memory_rag_input(
    raw: &Map<String, Value>,
) -> Result<MemoryRecallConfigInput, CharacterMemoryRecallContractError> {
    Ok(MemoryRecallConfigInput {
        vector_top_k: optional_u32(raw, "vector_top_k")?,
        structured_top_k: optional_u32(raw, "structured_top_k")?,
        summary_skip_turns: optional_u32(raw, "summary_skip_turns")?,
        summary_load_turns: optional_u32(raw, "summary_load_turns")?,
        characters_recall_k: optional_u32(raw, "characters_recall_k")?,
        events_recall_k: optional_u32(raw, "events_recall_k")?,
        tasks_recall_k: optional_u32(raw, "tasks_recall_k")?,
        characters_keep_k: optional_u32(raw, "characters_keep_k")?,
        events_keep_k: optional_u32(raw, "events_keep_k")?,
        tasks_keep_k: optional_u32(raw, "tasks_keep_k")?,
        chat_recall_k: optional_u32(raw, "chat_recall_k")?,
        chat_keep_k: optional_u32(raw, "chat_keep_k")?,
        recent_summary_skip_turns: optional_u32(raw, "recent_summary_skip_turns")?,
        recent_summary_load_turns: optional_u32(raw, "recent_summary_load_turns")?,
        recent_summary_keep_k: optional_u32(raw, "recent_summary_keep_k")?,
    })
}

fn optional_u32(
    raw: &Map<String, Value>,
    key: &'static str,
) -> Result<Option<u32>, CharacterMemoryRecallContractError> {
    raw.get(key)
        .map(|value| {
            value
                .as_u64()
                .map(|value| value as u32)
                .ok_or(CharacterMemoryRecallContractError::InvalidInteger(key))
        })
        .transpose()
}

fn optional_f64(
    raw: &Map<String, Value>,
    key: &'static str,
) -> Result<Option<f64>, CharacterMemoryRecallContractError> {
    raw.get(key)
        .map(|value| {
            value
                .as_f64()
                .ok_or(CharacterMemoryRecallContractError::InvalidNumber(key))
        })
        .transpose()
}

fn optional_bool(
    raw: &Map<String, Value>,
    key: &'static str,
) -> Result<Option<bool>, CharacterMemoryRecallContractError> {
    raw.get(key)
        .map(|value| {
            value
                .as_bool()
                .ok_or(CharacterMemoryRecallContractError::InvalidBool(key))
        })
        .transpose()
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::{
        MemoryRecallFieldState, build_character_create_memory_recall_payload,
        build_character_response_memory_recall_payload,
        build_character_update_memory_recall_payload,
        default_character_memory_recall_config_payload,
    };

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    fn fixture_json(file_name: &str) -> Value {
        let raw = fs::read_to_string(fixture_path(file_name)).expect("fixture should exist");
        serde_json::from_str(&raw).expect("fixture should be valid json")
    }

    fn request_memory_recall(case: &Value) -> Option<MemoryRecallFieldState<'_>> {
        let request = case["request"]
            .as_object()
            .expect("request should be object");
        if let Some(value) = request.get("memory_recall_config") {
            if value.is_null() {
                Some(MemoryRecallFieldState::Null)
            } else {
                Some(MemoryRecallFieldState::Value(value))
            }
        } else {
            None
        }
    }

    #[test]
    fn character_memory_recall_defaults_match_shared_truth_source() {
        let json = fixture_json("character_memory_recall_api_contracts.json");
        let actual = serde_json::to_value(default_character_memory_recall_config_payload())
            .expect("default payload should serialize");
        assert_eq!(actual, json["defaults"]);
    }

    #[test]
    fn character_create_memory_recall_contracts_match_shared_truth_source() {
        let json = fixture_json("character_memory_recall_api_contracts.json");

        for case in json["create_cases"]
            .as_array()
            .expect("create_cases should be an array")
        {
            let raw = request_memory_recall(case).and_then(|state| match state {
                MemoryRecallFieldState::Omitted => None,
                MemoryRecallFieldState::Null => None,
                MemoryRecallFieldState::Value(value) => Some(value),
            });
            let payload = build_character_create_memory_recall_payload(raw)
                .expect("create contract should normalize");
            let serialized = serde_json::to_value(payload).expect("payload should serialize");
            assert_eq!(serialized, case["expected_write"]);
            assert_eq!(serialized, case["expected_response"]);
        }
    }

    #[test]
    fn character_update_memory_recall_contracts_match_shared_truth_source() {
        let json = fixture_json("character_memory_recall_api_contracts.json");

        for case in json["update_cases"]
            .as_array()
            .expect("update_cases should be an array")
        {
            let state = request_memory_recall(case).unwrap_or(MemoryRecallFieldState::Omitted);
            let write_payload = build_character_update_memory_recall_payload(state)
                .expect("update contract should normalize");

            match case["expected_write_kind"]
                .as_str()
                .expect("expected_write_kind should be string")
            {
                "omitted" => assert!(write_payload.is_none()),
                "value" => assert_eq!(write_payload, Some(case["expected_write"].clone())),
                other => panic!("unexpected write kind: {other}"),
            }

            let stored = write_payload.as_ref().unwrap_or(&case["existing_stored"]);
            let response = build_character_response_memory_recall_payload(Some(stored))
                .expect("response payload should normalize");
            let serialized = serde_json::to_value(response).expect("response should serialize");
            assert_eq!(serialized, case["expected_response"]);
        }
    }

    #[test]
    fn character_response_memory_recall_round_trip_matches_shared_truth_source() {
        let json = fixture_json("character_memory_recall_api_contracts.json");

        for case in json["response_round_trip_cases"]
            .as_array()
            .expect("response_round_trip_cases should be an array")
        {
            let response = match &case["stored"] {
                Value::Null => build_character_response_memory_recall_payload(None),
                value => build_character_response_memory_recall_payload(Some(value)),
            }
            .expect("response contract should normalize");
            let serialized = serde_json::to_value(response).expect("response should serialize");
            assert_eq!(serialized, case["expected"]);
        }
    }
}
