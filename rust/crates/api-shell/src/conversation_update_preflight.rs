use serde::{Deserialize, Serialize};
use sqlx::{PgPool, Row};
use uuid::Uuid;

pub const CONVERSATION_UPDATE_PREFLIGHT_SELECT_SQL: &str = "SELECT EXISTS(SELECT 1 FROM conversations WHERE id = $1 AND user_id = $2) AS owned_conversation_exists";
pub const CONVERSATION_UPDATE_PREFLIGHT_STOP_LINE: &str =
    "Conversation update preflight validates ownership and the sparse field allowlist.";
pub const CONVERSATION_UPDATE_ALLOWED_FIELDS: [&str; 3] = ["title", "status", "user_profile_id"];

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ConversationUpdatePreflightRequest {
    pub user_id: Uuid,
    pub conversation_id: Uuid,
    pub update_fields: Vec<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct ConversationUpdatePreflightResponse {
    pub user_id: Uuid,
    pub conversation_id: Uuid,
    pub owned_conversation_exists: bool,
    pub update_allowed: bool,
    pub non_mutating: bool,
    pub update_fields: Vec<String>,
    pub allowed_update_fields: Vec<&'static str>,
    pub permission_gate_sql: &'static str,
    pub update_contract: &'static str,
    pub stop_line: &'static str,
}

#[derive(Debug)]
pub enum ConversationUpdatePreflightError {
    NotFound,
    InvalidField(String),
    Database(sqlx::Error),
}

impl ConversationUpdatePreflightError {
    pub fn public_message(&self) -> &'static str {
        match self {
            Self::NotFound => "Conversation not found",
            Self::InvalidField(_) => "Invalid conversation update field",
            Self::Database(_) => "Failed to preflight conversation update",
        }
    }
}

impl std::fmt::Display for ConversationUpdatePreflightError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::NotFound => f.write_str("Conversation not found"),
            Self::InvalidField(field) => write!(f, "Invalid conversation update field: {field}"),
            Self::Database(err) => write!(f, "Failed to preflight conversation update: {err}"),
        }
    }
}

impl std::error::Error for ConversationUpdatePreflightError {}

impl From<sqlx::Error> for ConversationUpdatePreflightError {
    fn from(value: sqlx::Error) -> Self {
        Self::Database(value)
    }
}

fn validate_update_fields(fields: &[String]) -> Result<(), ConversationUpdatePreflightError> {
    for field in fields {
        if !CONVERSATION_UPDATE_ALLOWED_FIELDS.contains(&field.as_str()) {
            return Err(ConversationUpdatePreflightError::InvalidField(
                field.clone(),
            ));
        }
    }
    Ok(())
}

fn materialize_conversation_update_preflight_response(
    request: &ConversationUpdatePreflightRequest,
) -> Result<ConversationUpdatePreflightResponse, ConversationUpdatePreflightError> {
    validate_update_fields(&request.update_fields)?;
    Ok(ConversationUpdatePreflightResponse {
        user_id: request.user_id,
        conversation_id: request.conversation_id,
        owned_conversation_exists: true,
        update_allowed: true,
        non_mutating: true,
        update_fields: request.update_fields.clone(),
        allowed_update_fields: CONVERSATION_UPDATE_ALLOWED_FIELDS.to_vec(),
        permission_gate_sql: CONVERSATION_UPDATE_PREFLIGHT_SELECT_SQL,
        update_contract: "Public Rust update_conversation owns user_profile_id null rejection and owner validation, sparse title/status/profile mutation, message count lookup, profile-name lookup, and ConversationResponse materialization for the gateway-routed PATCH path after this non-mutating preflight.",
        stop_line: CONVERSATION_UPDATE_PREFLIGHT_STOP_LINE,
    })
}

pub async fn preflight_conversation_update(
    pool: &PgPool,
    request: &ConversationUpdatePreflightRequest,
) -> Result<ConversationUpdatePreflightResponse, ConversationUpdatePreflightError> {
    validate_update_fields(&request.update_fields)?;
    let row = sqlx::query(CONVERSATION_UPDATE_PREFLIGHT_SELECT_SQL)
        .bind(request.conversation_id)
        .bind(request.user_id)
        .fetch_one(pool)
        .await?;
    let owned_conversation_exists: bool = row.get("owned_conversation_exists");
    if !owned_conversation_exists {
        return Err(ConversationUpdatePreflightError::NotFound);
    }
    materialize_conversation_update_preflight_response(request)
}
