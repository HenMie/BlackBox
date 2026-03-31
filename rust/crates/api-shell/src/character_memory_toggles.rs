use serde::{Deserialize, Serialize};
use serde_json::{Map, Value};
use thiserror::Error;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub struct CharacterMemoryToggleState {
    pub memory_recall_enabled: bool,
    pub memory_write_enabled: bool,
    pub memory_recall_visible_in_chat: bool,
    pub memory_write_visible_in_chat: bool,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct CharacterMemoryTogglePatch {
    pub memory_recall_enabled: Option<bool>,
    pub memory_write_enabled: Option<bool>,
    pub memory_recall_visible_in_chat: Option<bool>,
    pub memory_write_visible_in_chat: Option<bool>,
}

#[derive(Debug, Error)]
pub enum CharacterMemoryToggleContractError {
    #[error("memory toggle request must be an object")]
    InvalidShape,
    #[error("field {0} must be a bool")]
    InvalidBool(&'static str),
}

pub fn build_character_memory_toggle_patch(
    raw: &Value,
) -> Result<CharacterMemoryTogglePatch, CharacterMemoryToggleContractError> {
    let object = raw
        .as_object()
        .ok_or(CharacterMemoryToggleContractError::InvalidShape)?;

    Ok(CharacterMemoryTogglePatch {
        memory_recall_enabled: optional_bool_field(object, "memory_recall_enabled")?,
        memory_write_enabled: optional_bool_field(object, "memory_write_enabled")?,
        memory_recall_visible_in_chat: optional_bool_field(
            object,
            "memory_recall_visible_in_chat",
        )?,
        memory_write_visible_in_chat: optional_bool_field(object, "memory_write_visible_in_chat")?,
    })
}

pub fn apply_character_memory_toggle_patch(
    current: CharacterMemoryToggleState,
    patch: CharacterMemoryTogglePatch,
) -> CharacterMemoryToggleState {
    CharacterMemoryToggleState {
        memory_recall_enabled: patch
            .memory_recall_enabled
            .unwrap_or(current.memory_recall_enabled),
        memory_write_enabled: patch
            .memory_write_enabled
            .unwrap_or(current.memory_write_enabled),
        memory_recall_visible_in_chat: patch
            .memory_recall_visible_in_chat
            .unwrap_or(current.memory_recall_visible_in_chat),
        memory_write_visible_in_chat: patch
            .memory_write_visible_in_chat
            .unwrap_or(current.memory_write_visible_in_chat),
    }
}

fn optional_bool_field(
    object: &Map<String, Value>,
    key: &'static str,
) -> Result<Option<bool>, CharacterMemoryToggleContractError> {
    match object.get(key) {
        None | Some(Value::Null) => Ok(None),
        Some(Value::Bool(value)) => Ok(Some(*value)),
        Some(_) => Err(CharacterMemoryToggleContractError::InvalidBool(key)),
    }
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::{
        CharacterMemoryToggleState, apply_character_memory_toggle_patch,
        build_character_memory_toggle_patch,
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

    fn state_from_value(value: &Value) -> CharacterMemoryToggleState {
        let object = value.as_object().expect("state should be object");
        CharacterMemoryToggleState {
            memory_recall_enabled: object["memory_recall_enabled"]
                .as_bool()
                .expect("memory_recall_enabled should be bool"),
            memory_write_enabled: object["memory_write_enabled"]
                .as_bool()
                .expect("memory_write_enabled should be bool"),
            memory_recall_visible_in_chat: object["memory_recall_visible_in_chat"]
                .as_bool()
                .expect("memory_recall_visible_in_chat should be bool"),
            memory_write_visible_in_chat: object["memory_write_visible_in_chat"]
                .as_bool()
                .expect("memory_write_visible_in_chat should be bool"),
        }
    }

    #[test]
    fn character_memory_toggle_defaults_match_shared_truth_source() {
        let json = fixture_json("character_memory_toggle_api_contracts.json");
        let actual = serde_json::to_value(state_from_value(&json["default_state"]))
            .expect("state should serialize");
        assert_eq!(actual, json["default_state"]);
    }

    #[test]
    fn character_memory_toggle_cases_match_shared_truth_source() {
        let json = fixture_json("character_memory_toggle_api_contracts.json");

        for case in json["cases"].as_array().expect("cases should be an array") {
            let current = state_from_value(&case["current_state"]);
            let patch =
                build_character_memory_toggle_patch(&case["request"]).expect("patch should parse");
            let updated = apply_character_memory_toggle_patch(current, patch);
            let serialized = serde_json::to_value(updated).expect("state should serialize");
            assert_eq!(serialized, case["expected_state"]);
        }
    }
}
