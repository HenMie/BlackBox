use serde::{Deserialize, Serialize};
use serde_json::Value;

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MessageHistoryMessageContract {
    pub id: String,
    pub conversation_id: String,
    pub parent_id: Option<String>,
    pub role: String,
    pub parts: Vec<Value>,
    pub metadata: Value,
    pub status: String,
    pub format_version: u32,
    pub created_at: String,
    pub updated_at: String,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MessageHistoryPageContract {
    pub head_id: Option<String>,
    pub messages: Vec<MessageHistoryMessageContract>,
    pub next_cursor: Option<String>,
    pub has_more: bool,
}

pub fn message_history_read_contracts() -> MessageHistoryPageContract {
    MessageHistoryPageContract {
        head_id: Some("00000000-0000-0000-0000-000000000061".to_string()),
        messages: vec![
            MessageHistoryMessageContract {
                id: "00000000-0000-0000-0000-000000000060".to_string(),
                conversation_id: "00000000-0000-0000-0000-000000000010".to_string(),
                parent_id: None,
                role: "user".to_string(),
                parts: vec![serde_json::json!({"type": "text", "text": "Hello world"})],
                metadata: serde_json::json!({}),
                status: "complete".to_string(),
                format_version: 1,
                created_at: "2026-01-01T01:59:00Z".to_string(),
                updated_at: "2026-01-01T01:59:00Z".to_string(),
            },
            MessageHistoryMessageContract {
                id: "00000000-0000-0000-0000-000000000061".to_string(),
                conversation_id: "00000000-0000-0000-0000-000000000010".to_string(),
                parent_id: Some("00000000-0000-0000-0000-000000000060".to_string()),
                role: "assistant".to_string(),
                parts: vec![
                    serde_json::json!({"type": "reasoning", "text": "internal chain"}),
                    serde_json::json!({"type": "text", "text": "final answer"}),
                ],
                metadata: serde_json::json!({"source": "history"}),
                status: "complete".to_string(),
                format_version: 1,
                created_at: "2026-01-01T02:00:00Z".to_string(),
                updated_at: "2026-01-01T02:00:00Z".to_string(),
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
