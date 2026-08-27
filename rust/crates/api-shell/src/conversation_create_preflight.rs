use serde::{Deserialize, Serialize};
use uuid::Uuid;

pub const CONVERSATION_CREATE_PREFLIGHT_STOP_LINE: &str =
    "Conversation create preflight validates request fields before the transactional write.";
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
