use serde::{Deserialize, Serialize};
use sqlx::{PgPool, Row};
use uuid::Uuid;

pub const CONVERSATION_UPDATE_PREFLIGHT_ROUTE: &str =
    "/_internal/conversations/update-boundary/preflight";
pub const CONVERSATION_UPDATE_PREFLIGHT_SELECT_SQL: &str = "SELECT EXISTS(SELECT 1 FROM conversations WHERE id = $1 AND user_id = $2) AS owned_conversation_exists";
pub const CONVERSATION_UPDATE_PREFLIGHT_STOP_LINE: &str = "Conversation UPDATE preflight is non-mutating internal prep only: it validates the owned-conversation permission gate and sparse update-field allowlist, but the preflight itself does not execute UPDATE, does not validate user_profile_id ownership, does not set title/status/profile bindings, does not commit or materialize the response, does not route gateway traffic, does not cut over chat import/SSE/message writes, does not cut over broad /api, and does not retire Python; public Rust PATCH ownership lives in public_api::conversations::update_conversation.";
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

#[cfg(test)]
mod tests {
    use super::{
        CONVERSATION_UPDATE_ALLOWED_FIELDS, CONVERSATION_UPDATE_PREFLIGHT_SELECT_SQL,
        CONVERSATION_UPDATE_PREFLIGHT_STOP_LINE, ConversationUpdatePreflightError,
        ConversationUpdatePreflightRequest, materialize_conversation_update_preflight_response,
    };
    use uuid::Uuid;

    #[test]
    fn conversation_update_preflight_uses_non_mutating_owned_select_and_field_allowlist() {
        assert!(CONVERSATION_UPDATE_PREFLIGHT_SELECT_SQL.starts_with("SELECT EXISTS"));
        assert!(CONVERSATION_UPDATE_PREFLIGHT_SELECT_SQL.contains("conversations"));
        assert!(CONVERSATION_UPDATE_PREFLIGHT_SELECT_SQL.contains("id = $1"));
        assert!(CONVERSATION_UPDATE_PREFLIGHT_SELECT_SQL.contains("user_id = $2"));
        assert!(!CONVERSATION_UPDATE_PREFLIGHT_SELECT_SQL.contains("UPDATE "));
        assert!(CONVERSATION_UPDATE_ALLOWED_FIELDS.contains(&"title"));
        assert!(CONVERSATION_UPDATE_ALLOWED_FIELDS.contains(&"status"));
        assert!(CONVERSATION_UPDATE_ALLOWED_FIELDS.contains(&"user_profile_id"));
        assert!(!CONVERSATION_UPDATE_ALLOWED_FIELDS.contains(&"character_id"));
        assert!(CONVERSATION_UPDATE_PREFLIGHT_STOP_LINE.contains("does not route gateway traffic"));
        assert!(CONVERSATION_UPDATE_PREFLIGHT_STOP_LINE.contains(
            "public Rust PATCH ownership lives in public_api::conversations::update_conversation"
        ));
        assert!(CONVERSATION_UPDATE_PREFLIGHT_STOP_LINE.contains("does not retire Python"));
    }

    #[test]
    fn conversation_update_preflight_response_keeps_stop_line_below_cutover() {
        let request = ConversationUpdatePreflightRequest {
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000111")
                .expect("uuid should parse"),
            conversation_id: Uuid::parse_str("00000000-0000-0000-0000-000000000333")
                .expect("uuid should parse"),
            update_fields: vec!["title".to_string(), "user_profile_id".to_string()],
        };
        let response = materialize_conversation_update_preflight_response(&request)
            .expect("preflight response");

        assert!(response.owned_conversation_exists);
        assert!(response.update_allowed);
        assert!(response.non_mutating);
        assert_eq!(response.update_fields, request.update_fields);
        assert_eq!(
            response.permission_gate_sql,
            CONVERSATION_UPDATE_PREFLIGHT_SELECT_SQL
        );
        assert!(
            response
                .update_contract
                .contains("Public Rust update_conversation owns")
        );
        assert!(
            response
                .stop_line
                .contains("non-mutating internal prep only")
        );
        assert!(response.stop_line.contains("does not execute UPDATE"));
        assert!(
            response
                .stop_line
                .contains("does not validate user_profile_id ownership")
        );
    }

    #[test]
    fn conversation_update_preflight_rejects_fields_outside_conversation_update() {
        let request = ConversationUpdatePreflightRequest {
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000111")
                .expect("uuid should parse"),
            conversation_id: Uuid::parse_str("00000000-0000-0000-0000-000000000333")
                .expect("uuid should parse"),
            update_fields: vec!["character_id".to_string()],
        };
        let err = materialize_conversation_update_preflight_response(&request)
            .expect_err("character_id should stay create-only");
        assert!(matches!(
            err,
            ConversationUpdatePreflightError::InvalidField(field) if field == "character_id"
        ));
    }
}
