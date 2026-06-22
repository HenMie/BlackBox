use serde::{Deserialize, Serialize};
use uuid::Uuid;

pub const CONVERSATION_CREATE_PREFLIGHT_ROUTE: &str =
    "/_internal/conversations/create-boundary/preflight";
pub const CONVERSATION_CREATE_PREFLIGHT_STOP_LINE: &str = "Conversation CREATE preflight is non-mutating internal prep only: it validates the create-field allowlist and required character_id boundary, but the preflight itself does not validate character ownership, does not resolve user_profile_id, does not insert Conversation rows, does not commit or refresh, does not materialize ConversationResponse, does not route gateway traffic, does not cut over chat import/SSE/message writes, does not cut over broad /api, and does not retire Python; public Rust POST ownership lives in public_api::conversations::create_conversation.";
pub const CONVERSATION_CREATE_ALLOWED_FIELDS: [&str; 3] =
    ["character_id", "title", "user_profile_id"];
pub const CONVERSATION_CREATE_REQUIRED_FIELDS: [&str; 1] = ["character_id"];

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ConversationCreatePreflightRequest {
    pub user_id: Uuid,
    pub create_fields: Vec<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct ConversationCreatePreflightResponse {
    pub user_id: Uuid,
    pub create_allowed: bool,
    pub non_mutating: bool,
    pub create_fields: Vec<String>,
    pub allowed_create_fields: Vec<&'static str>,
    pub required_fields: Vec<&'static str>,
    pub create_contract: &'static str,
    pub stop_line: &'static str,
}

#[derive(Debug)]
pub enum ConversationCreatePreflightError {
    MissingRequiredField(String),
    InvalidField(String),
}

impl ConversationCreatePreflightError {
    pub fn public_message(&self) -> &'static str {
        match self {
            Self::MissingRequiredField(_) => "Missing required conversation create field",
            Self::InvalidField(_) => "Invalid conversation create field",
        }
    }
}

impl std::fmt::Display for ConversationCreatePreflightError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::MissingRequiredField(field) => {
                write!(f, "Missing required conversation create field: {field}")
            }
            Self::InvalidField(field) => write!(f, "Invalid conversation create field: {field}"),
        }
    }
}

impl std::error::Error for ConversationCreatePreflightError {}

fn validate_create_fields(fields: &[String]) -> Result<(), ConversationCreatePreflightError> {
    for required_field in CONVERSATION_CREATE_REQUIRED_FIELDS {
        if !fields.iter().any(|field| field == required_field) {
            return Err(ConversationCreatePreflightError::MissingRequiredField(
                required_field.to_string(),
            ));
        }
    }
    for field in fields {
        if !CONVERSATION_CREATE_ALLOWED_FIELDS.contains(&field.as_str()) {
            return Err(ConversationCreatePreflightError::InvalidField(
                field.clone(),
            ));
        }
    }
    Ok(())
}

pub fn preflight_conversation_create(
    request: &ConversationCreatePreflightRequest,
) -> Result<ConversationCreatePreflightResponse, ConversationCreatePreflightError> {
    validate_create_fields(&request.create_fields)?;
    Ok(ConversationCreatePreflightResponse {
        user_id: request.user_id,
        create_allowed: true,
        non_mutating: true,
        create_fields: request.create_fields.clone(),
        allowed_create_fields: CONVERSATION_CREATE_ALLOWED_FIELDS.to_vec(),
        required_fields: CONVERSATION_CREATE_REQUIRED_FIELDS.to_vec(),
        create_contract: "Public Rust create_conversation owns user-profile resolution and ownership validation, Conversation insertion, default active status, and ConversationResponse materialization for the gateway-routed POST path after this non-mutating preflight.",
        stop_line: CONVERSATION_CREATE_PREFLIGHT_STOP_LINE,
    })
}

#[cfg(test)]
mod tests {
    use super::{
        CONVERSATION_CREATE_ALLOWED_FIELDS, CONVERSATION_CREATE_PREFLIGHT_STOP_LINE,
        ConversationCreatePreflightError, ConversationCreatePreflightRequest,
        preflight_conversation_create,
    };
    use uuid::Uuid;

    #[test]
    fn conversation_create_preflight_uses_non_mutating_create_field_allowlist() {
        assert!(CONVERSATION_CREATE_ALLOWED_FIELDS.contains(&"character_id"));
        assert!(CONVERSATION_CREATE_ALLOWED_FIELDS.contains(&"title"));
        assert!(CONVERSATION_CREATE_ALLOWED_FIELDS.contains(&"user_profile_id"));
        assert!(!CONVERSATION_CREATE_ALLOWED_FIELDS.contains(&"status"));
        assert!(!CONVERSATION_CREATE_ALLOWED_FIELDS.contains(&"created_at"));
        assert!(
            CONVERSATION_CREATE_PREFLIGHT_STOP_LINE.contains("does not insert Conversation rows")
        );
        assert!(CONVERSATION_CREATE_PREFLIGHT_STOP_LINE.contains("does not route gateway traffic"));
        assert!(CONVERSATION_CREATE_PREFLIGHT_STOP_LINE.contains(
            "public Rust POST ownership lives in public_api::conversations::create_conversation"
        ));
        assert!(CONVERSATION_CREATE_PREFLIGHT_STOP_LINE.contains("does not retire Python"));
    }

    #[test]
    fn conversation_create_preflight_response_keeps_stop_line_below_cutover() {
        let request = ConversationCreatePreflightRequest {
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000111")
                .expect("uuid should parse"),
            create_fields: vec![
                "character_id".to_string(),
                "title".to_string(),
                "user_profile_id".to_string(),
            ],
        };
        let response = preflight_conversation_create(&request).expect("preflight response");

        assert!(response.create_allowed);
        assert!(response.non_mutating);
        assert_eq!(response.create_fields, request.create_fields);
        assert_eq!(response.required_fields, vec!["character_id"]);
        assert!(
            response
                .create_contract
                .contains("Public Rust create_conversation owns")
        );
        assert!(
            response
                .stop_line
                .contains("non-mutating internal prep only")
        );
        assert!(
            response
                .stop_line
                .contains("does not validate character ownership")
        );
    }

    #[test]
    fn conversation_create_preflight_rejects_fields_outside_conversation_create() {
        let request = ConversationCreatePreflightRequest {
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000111")
                .expect("uuid should parse"),
            create_fields: vec!["character_id".to_string(), "status".to_string()],
        };
        let err = preflight_conversation_create(&request)
            .expect_err("status should stay database/default-owned");
        assert!(matches!(
            err,
            ConversationCreatePreflightError::InvalidField(field) if field == "status"
        ));
    }

    #[test]
    fn conversation_create_preflight_requires_character_id_boundary() {
        let request = ConversationCreatePreflightRequest {
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000111")
                .expect("uuid should parse"),
            create_fields: vec!["title".to_string()],
        };
        let err =
            preflight_conversation_create(&request).expect_err("character_id should be required");
        assert!(matches!(
            err,
            ConversationCreatePreflightError::MissingRequiredField(field) if field == "character_id"
        ));
    }
}
