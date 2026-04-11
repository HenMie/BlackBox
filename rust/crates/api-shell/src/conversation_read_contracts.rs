use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ConversationReadResponseContract {
    pub id: String,
    pub created_at: String,
    pub updated_at: String,
    pub character_id: String,
    pub title: Option<String>,
    pub status: String,
    pub user_profile_id: String,
    pub user_profile_name: String,
    pub last_message_content: Option<String>,
    pub message_count: u32,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ConversationReadContracts {
    pub list_response: Vec<ConversationReadResponseContract>,
    pub detail_response: ConversationReadResponseContract,
}

pub fn conversation_read_contracts() -> ConversationReadContracts {
    let detail_response = default_conversation_detail_response();

    ConversationReadContracts {
        list_response: vec![
            ConversationReadResponseContract {
                last_message_content: Some("Hello from last message".to_string()),
                message_count: 3,
                ..detail_response.clone()
            },
            ConversationReadResponseContract {
                id: "00000000-0000-0000-0000-000000000011".to_string(),
                title: Some("Second".to_string()),
                user_profile_name: "Default Profile".to_string(),
                last_message_content: None,
                message_count: 0,
                ..detail_response.clone()
            },
        ],
        detail_response,
    }
}

fn default_conversation_detail_response() -> ConversationReadResponseContract {
    ConversationReadResponseContract {
        id: "00000000-0000-0000-0000-000000000010".to_string(),
        created_at: "2026-01-01T00:00:00Z".to_string(),
        updated_at: "2026-01-01T00:00:00Z".to_string(),
        character_id: "00000000-0000-0000-0000-000000000001".to_string(),
        title: Some("Test Conversation".to_string()),
        status: "active".to_string(),
        user_profile_id: "00000000-0000-0000-0000-000000000050".to_string(),
        user_profile_name: "Default Profile".to_string(),
        last_message_content: None,
        message_count: 0,
    }
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::{ConversationReadContracts, conversation_read_contracts};

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn conversation_read_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("conversation_read_contracts.json"))
            .expect("fixture should exist");
        let contracts: ConversationReadContracts =
            serde_json::from_str(&raw).expect("fixture should be valid json");

        assert_eq!(conversation_read_contracts(), contracts);
    }

    #[test]
    fn conversation_read_fixture_round_trips_as_json_object() {
        let raw = fs::read_to_string(fixture_path("conversation_read_contracts.json"))
            .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");
        assert!(
            json.is_object(),
            "conversation read contracts should stay object-shaped"
        );
    }
}
