use serde::{Deserialize, Serialize};
use serde_json::json;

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
    let detail_response = default_character_read_response();
    let legacy_detail_response = legacy_character_read_response();

    CharacterReadContracts {
        list_response: vec![detail_response.clone(), legacy_detail_response.clone()],
        detail_response,
        legacy_detail_response,
    }
}

fn default_character_read_response() -> CharacterReadResponseContract {
    CharacterReadResponseContract {
        id: "00000000-0000-0000-0000-000000000002".to_string(),
        created_at: "2026-01-01T00:00:00Z".to_string(),
        updated_at: "2026-01-01T00:00:00Z".to_string(),
        name: "Test Character".to_string(),
        avatar_url: None,
        is_default: false,
        embedding_model: None,
        embedding_dim: 4096,
        memory_recall_enabled: true,
        memory_write_enabled: true,
        memory_recall_visible_in_chat: true,
        memory_write_visible_in_chat: true,
        prompt_template_id: None,
        diary_template_id: None,
        moment_template_id: None,
        chat_scheme_id: None,
        diary_scheme_id: None,
        moment_scheme_id: None,
        diary_enabled: true,
        diary_auto_rule: default_diary_auto_rule(),
        moment_enabled: true,
        moment_auto_rule: default_moment_auto_rule(),
        festivals_enabled: true,
        memory_recall_config: default_memory_recall_config(),
    }
}

fn legacy_character_read_response() -> CharacterReadResponseContract {
    CharacterReadResponseContract {
        id: "00000000-0000-0000-0000-000000000022".to_string(),
        created_at: "2026-01-01T00:00:00Z".to_string(),
        updated_at: "2026-01-01T00:00:00Z".to_string(),
        name: "Archive Guide".to_string(),
        avatar_url: Some("https://example.com/archive-guide.png".to_string()),
        is_default: false,
        embedding_model: Some("text-embedding-3-large".to_string()),
        embedding_dim: 4096,
        memory_recall_enabled: false,
        memory_write_enabled: true,
        memory_recall_visible_in_chat: false,
        memory_write_visible_in_chat: true,
        prompt_template_id: Some("00000000-0000-0000-0000-000000000101".to_string()),
        diary_template_id: Some("00000000-0000-0000-0000-000000000102".to_string()),
        moment_template_id: Some("00000000-0000-0000-0000-000000000103".to_string()),
        chat_scheme_id: Some("00000000-0000-0000-0000-000000000201".to_string()),
        diary_scheme_id: Some("00000000-0000-0000-0000-000000000202".to_string()),
        moment_scheme_id: Some("00000000-0000-0000-0000-000000000203".to_string()),
        diary_enabled: true,
        diary_auto_rule: default_diary_auto_rule(),
        moment_enabled: true,
        moment_auto_rule: default_moment_auto_rule(),
        festivals_enabled: true,
        memory_recall_config: legacy_memory_recall_config(),
    }
}

fn default_diary_auto_rule() -> serde_json::Value {
    json!({
        "time": "23:00"
    })
}

fn default_moment_auto_rule() -> serde_json::Value {
    json!({
        "mode": "fixed_time",
        "daily_max_posts": 1,
        "fixed_time": {
            "time": "20:00"
        },
        "probability": {
            "interval_minutes": 60,
            "probability": 0.3
        },
        "random_window": {
            "start_time": "09:00",
            "end_time": "22:00",
            "posts_per_day": 1
        }
    })
}

fn default_memory_recall_config() -> CharacterMemoryRecallConfigPayload {
    CharacterMemoryRecallConfigPayload {
        vector_max_distance: 0.85,
        characters_recall_k: 8,
        events_recall_k: 12,
        tasks_recall_k: 8,
        characters_keep_k: 4,
        events_keep_k: 7,
        tasks_keep_k: 4,
        chat_recall_k: 10,
        chat_keep_k: 5,
        chunk_context_enabled: true,
        chunk_context_keep_k: 4,
        recent_summary_skip_turns: 10,
        recent_summary_load_turns: 12,
        recent_summary_keep_k: 6,
    }
}

fn legacy_memory_recall_config() -> CharacterMemoryRecallConfigPayload {
    CharacterMemoryRecallConfigPayload {
        vector_max_distance: 0.85,
        characters_recall_k: 11,
        events_recall_k: 11,
        tasks_recall_k: 11,
        characters_keep_k: 4,
        events_keep_k: 7,
        tasks_keep_k: 4,
        chat_recall_k: 6,
        chat_keep_k: 5,
        chunk_context_enabled: true,
        chunk_context_keep_k: 4,
        recent_summary_skip_turns: 8,
        recent_summary_load_turns: 14,
        recent_summary_keep_k: 6,
    }
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::{CharacterReadContracts, character_read_contracts};

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn character_read_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("character_read_contracts.json"))
            .expect("fixture should exist");
        let contracts: CharacterReadContracts =
            serde_json::from_str(&raw).expect("fixture should be valid json");

        assert_eq!(character_read_contracts(), contracts);
    }

    #[test]
    fn character_read_fixture_round_trips_as_json_object() {
        let raw = fs::read_to_string(fixture_path("character_read_contracts.json"))
            .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");
        assert!(
            json.is_object(),
            "character read contracts should stay object-shaped"
        );
    }
}
