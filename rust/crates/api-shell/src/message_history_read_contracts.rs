use serde::{Deserialize, Serialize};
use serde_json::Value;

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MessageHistoryAttachmentContract {
    pub id: String,
    pub media_asset_id: String,
    pub mime_type: String,
    pub filename: String,
    pub display_order: u32,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MessageHistoryMessageContract {
    pub id: String,
    pub created_at: String,
    pub conversation_id: String,
    pub parent_id: Option<String>,
    pub regen_group_id: Option<String>,
    pub role: String,
    pub content: Option<String>,
    pub is_active: bool,
    pub is_deleted: bool,
    pub thinking: Option<String>,
    pub metadata: Option<Value>,
    pub media: Vec<MessageHistoryAttachmentContract>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MessageHistoryPageContract {
    pub messages: Vec<MessageHistoryMessageContract>,
    pub next_cursor: Option<String>,
    pub has_more: bool,
}

pub fn message_history_read_contracts() -> MessageHistoryPageContract {
    MessageHistoryPageContract {
        messages: vec![
            MessageHistoryMessageContract {
                id: "00000000-0000-0000-0000-000000000060".to_string(),
                created_at: "2026-01-01T02:00:00Z".to_string(),
                conversation_id: "00000000-0000-0000-0000-000000000010".to_string(),
                parent_id: None,
                regen_group_id: None,
                role: "assistant".to_string(),
                content: Some("final answer".to_string()),
                is_active: true,
                is_deleted: false,
                thinking: Some("internal chain".to_string()),
                metadata: Some(serde_json::json!({"source": "history"})),
                media: vec![],
            },
            MessageHistoryMessageContract {
                id: "00000000-0000-0000-0000-000000000061".to_string(),
                created_at: "2026-01-01T01:59:00Z".to_string(),
                conversation_id: "00000000-0000-0000-0000-000000000010".to_string(),
                parent_id: Some("00000000-0000-0000-0000-000000000060".to_string()),
                regen_group_id: None,
                role: "user".to_string(),
                content: Some("Hello world".to_string()),
                is_active: true,
                is_deleted: false,
                thinking: None,
                metadata: None,
                media: vec![],
            },
        ],
        next_cursor: None,
        has_more: false,
    }
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::{MessageHistoryPageContract, message_history_read_contracts};

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn message_history_read_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("message_history_read_contracts.json"))
            .expect("fixture should exist");
        let contracts: MessageHistoryPageContract =
            serde_json::from_str(&raw).expect("fixture should be valid json");

        assert_eq!(message_history_read_contracts(), contracts);
    }

    #[test]
    fn message_history_fixture_round_trips_as_json_object() {
        let raw = fs::read_to_string(fixture_path("message_history_read_contracts.json"))
            .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");
        assert!(
            json.is_object(),
            "message history read contracts should stay object-shaped"
        );
    }
}
