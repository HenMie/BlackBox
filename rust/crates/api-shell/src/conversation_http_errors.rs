use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ConversationHttpErrorCase {
    pub status_code: u16,
    pub detail: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ConversationHttpErrorContracts {
    pub not_found: ConversationHttpErrorCase,
    pub message_not_found: ConversationHttpErrorCase,
}

pub fn conversation_http_error_contracts() -> ConversationHttpErrorContracts {
    ConversationHttpErrorContracts {
        not_found: ConversationHttpErrorCase {
            status_code: 404,
            detail: "Conversation not found".to_string(),
        },
        message_not_found: ConversationHttpErrorCase {
            status_code: 404,
            detail: "Message not found".to_string(),
        },
    }
}

pub fn materialize_conversation_not_found_error() -> ConversationHttpErrorCase {
    conversation_http_error_contracts().not_found
}

pub fn materialize_conversation_message_not_found_error() -> ConversationHttpErrorCase {
    conversation_http_error_contracts().message_not_found
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::{
        ConversationHttpErrorContracts, conversation_http_error_contracts,
        materialize_conversation_message_not_found_error, materialize_conversation_not_found_error,
    };

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn conversation_http_error_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("conversation_http_error_contracts.json"))
            .expect("fixture should exist");
        let contracts: ConversationHttpErrorContracts =
            serde_json::from_str(&raw).expect("fixture should be valid json");

        assert_eq!(conversation_http_error_contracts(), contracts);
    }

    #[test]
    fn materialize_conversation_not_found_error_reuses_contract() {
        let contracts = conversation_http_error_contracts();
        assert_eq!(
            materialize_conversation_not_found_error(),
            contracts.not_found
        );
        assert_eq!(
            materialize_conversation_message_not_found_error(),
            contracts.message_not_found
        );
    }

    #[test]
    fn conversation_http_error_fixture_round_trips_as_json_object() {
        let raw = fs::read_to_string(fixture_path("conversation_http_error_contracts.json"))
            .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");
        assert!(
            json.is_object(),
            "conversation http error contracts should stay object-shaped"
        );
    }
}
