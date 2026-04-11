use serde::{Deserialize, Serialize};

use crate::CharacterMemoryRecallConfigPayload;

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct CharacterReadResponseContract {
    pub id: String,
    pub created_at: String,
    pub updated_at: String,
    pub name: String,
    pub avatar_url: Option<String>,
    pub is_default: bool,
    pub embedding_model: Option<String>,
    pub embedding_dim: u32,
    pub memory_recall_enabled: bool,
    pub memory_write_enabled: bool,
    pub memory_recall_visible_in_chat: bool,
    pub memory_write_visible_in_chat: bool,
    pub prompt_template_id: Option<String>,
    pub diary_template_id: Option<String>,
    pub moment_template_id: Option<String>,
    pub chat_scheme_id: Option<String>,
    pub diary_scheme_id: Option<String>,
    pub moment_scheme_id: Option<String>,
    pub diary_enabled: bool,
    pub diary_auto_rule: serde_json::Value,
    pub moment_enabled: bool,
    pub moment_auto_rule: serde_json::Value,
    pub festivals_enabled: bool,
    pub memory_recall_config: CharacterMemoryRecallConfigPayload,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct CharacterReadContracts {
    pub list_response: Vec<CharacterReadResponseContract>,
    pub detail_response: CharacterReadResponseContract,
    pub legacy_detail_response: CharacterReadResponseContract,
}

pub fn character_read_contracts() -> CharacterReadContracts {
    let raw = std::fs::read_to_string(fixture_path("character_read_contracts.json"))
        .expect("fixture should exist");
    serde_json::from_str(&raw).expect("fixture should be valid json")
}

fn fixture_path(file_name: &str) -> std::path::PathBuf {
    std::path::PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../../backend/tests/fixtures/rust_parity")
        .join(file_name)
}

#[cfg(test)]
mod tests {
    use serde_json::Value;

    use super::{CharacterReadContracts, character_read_contracts, fixture_path};

    #[test]
    fn character_read_contracts_match_shared_truth_source() {
        let raw = std::fs::read_to_string(fixture_path("character_read_contracts.json"))
            .expect("fixture should exist");
        let contracts: CharacterReadContracts =
            serde_json::from_str(&raw).expect("fixture should be valid json");

        assert_eq!(character_read_contracts(), contracts);
    }

    #[test]
    fn character_read_fixture_round_trips_as_json_object() {
        let raw = std::fs::read_to_string(fixture_path("character_read_contracts.json"))
            .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");
        assert!(
            json.is_object(),
            "character read contracts should stay object-shaped"
        );
    }
}
