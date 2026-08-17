use serde::{Deserialize, Serialize};
use sqlx::{PgPool, Row};
use uuid::Uuid;

pub const CONVERSATION_MESSAGE_EDIT_PREFLIGHT_ROUTE: &str =
    "/_internal/conversations/message-edit-boundary/preflight";
pub const CONVERSATION_MESSAGE_EDIT_PREFLIGHT_SELECT_SQL: &str = "SELECT EXISTS(SELECT 1 FROM chat_messages m JOIN conversations c ON c.id = m.conversation_id WHERE m.id = $1 AND c.user_id = $2 AND m.deleted_at IS NULL) AS owned_message_exists";
pub const CONVERSATION_MESSAGE_EDIT_PREFLIGHT_STOP_LINE: &str = "Conversation message-edit preflight is non-mutating internal prep only: it validates the owned-message permission gate and edit-field allowlist, but it does not update message content, does not commit or refresh, does not enrich media, does not add a gateway message PATCH exception, does not cut over broad /api, and does not retire Python.";
pub const CONVERSATION_MESSAGE_EDIT_ALLOWED_FIELDS: [&str; 1] = ["content"];

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ConversationMessageEditPreflightRequest {
    pub user_id: Uuid,
    pub message_id: Uuid,
    pub update_fields: Vec<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct ConversationMessageEditPreflightResponse {
    pub user_id: Uuid,
    pub message_id: Uuid,
    pub owned_message_exists: bool,
    pub edit_allowed: bool,
    pub non_mutating: bool,
    pub update_fields: Vec<String>,
    pub allowed_update_fields: Vec<&'static str>,
    pub permission_gate_sql: &'static str,
    pub edit_contract: &'static str,
    pub stop_line: &'static str,
}

#[derive(Debug)]
pub enum ConversationMessageEditPreflightError {
    NotFound,
    InvalidField(String),
    Database(sqlx::Error),
}

impl ConversationMessageEditPreflightError {
    pub fn public_message(&self) -> &'static str {
        match self {
            Self::NotFound => "Message not found",
            Self::InvalidField(_) => "Invalid conversation message edit field",
            Self::Database(_) => "Failed to preflight conversation message edit",
        }
    }
}

impl std::fmt::Display for ConversationMessageEditPreflightError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::NotFound => f.write_str("Message not found"),
            Self::InvalidField(field) => {
                write!(f, "Invalid conversation message edit field: {field}")
            }
            Self::Database(err) => {
                write!(f, "Failed to preflight conversation message edit: {err}")
            }
        }
    }
}

impl std::error::Error for ConversationMessageEditPreflightError {}

impl From<sqlx::Error> for ConversationMessageEditPreflightError {
    fn from(value: sqlx::Error) -> Self {
        Self::Database(value)
    }
}

fn validate_update_fields(fields: &[String]) -> Result<(), ConversationMessageEditPreflightError> {
    for field in fields {
        if !CONVERSATION_MESSAGE_EDIT_ALLOWED_FIELDS.contains(&field.as_str()) {
            return Err(ConversationMessageEditPreflightError::InvalidField(
                field.clone(),
            ));
        }
    }
    Ok(())
}

fn materialize_conversation_message_edit_preflight_response(
    request: &ConversationMessageEditPreflightRequest,
) -> Result<ConversationMessageEditPreflightResponse, ConversationMessageEditPreflightError> {
    validate_update_fields(&request.update_fields)?;
    Ok(ConversationMessageEditPreflightResponse {
        user_id: request.user_id,
        message_id: request.message_id,
        owned_message_exists: true,
        edit_allowed: true,
        non_mutating: true,
        update_fields: request.update_fields.clone(),
        allowed_update_fields: CONVERSATION_MESSAGE_EDIT_ALLOWED_FIELDS.to_vec(),
        permission_gate_sql: CONVERSATION_MESSAGE_EDIT_PREFLIGHT_SELECT_SQL,
        edit_contract: "Python remains owner of _get_user_message, content mutation, db.commit/db.refresh, _enrich_messages, and MessageResponse materialization after this preflight.",
        stop_line: CONVERSATION_MESSAGE_EDIT_PREFLIGHT_STOP_LINE,
    })
}

pub async fn preflight_conversation_message_edit(
    pool: &PgPool,
    request: &ConversationMessageEditPreflightRequest,
) -> Result<ConversationMessageEditPreflightResponse, ConversationMessageEditPreflightError> {
    validate_update_fields(&request.update_fields)?;
    let row = sqlx::query(CONVERSATION_MESSAGE_EDIT_PREFLIGHT_SELECT_SQL)
        .bind(request.message_id)
        .bind(request.user_id)
        .fetch_one(pool)
        .await?;
    let owned_message_exists: bool = row.get("owned_message_exists");
    if !owned_message_exists {
        return Err(ConversationMessageEditPreflightError::NotFound);
    }
    materialize_conversation_message_edit_preflight_response(request)
}

#[cfg(test)]
mod tests {
    use super::{
        CONVERSATION_MESSAGE_EDIT_ALLOWED_FIELDS, CONVERSATION_MESSAGE_EDIT_PREFLIGHT_SELECT_SQL,
        CONVERSATION_MESSAGE_EDIT_PREFLIGHT_STOP_LINE, ConversationMessageEditPreflightError,
        ConversationMessageEditPreflightRequest,
        materialize_conversation_message_edit_preflight_response,
    };
    use uuid::Uuid;

    #[test]
    fn conversation_message_edit_preflight_uses_non_mutating_owned_message_select_and_field_allowlist()
     {
        assert!(CONVERSATION_MESSAGE_EDIT_PREFLIGHT_SELECT_SQL.starts_with("SELECT EXISTS"));
        assert!(CONVERSATION_MESSAGE_EDIT_PREFLIGHT_SELECT_SQL.contains("messages m"));
        assert!(CONVERSATION_MESSAGE_EDIT_PREFLIGHT_SELECT_SQL.contains("JOIN conversations c"));
        assert!(CONVERSATION_MESSAGE_EDIT_PREFLIGHT_SELECT_SQL.contains("m.id = $1"));
        assert!(CONVERSATION_MESSAGE_EDIT_PREFLIGHT_SELECT_SQL.contains("c.user_id = $2"));
        assert!(CONVERSATION_MESSAGE_EDIT_PREFLIGHT_SELECT_SQL.contains("m.deleted_at IS NULL"));
        assert!(!CONVERSATION_MESSAGE_EDIT_PREFLIGHT_SELECT_SQL.contains("UPDATE "));
        assert!(!CONVERSATION_MESSAGE_EDIT_PREFLIGHT_SELECT_SQL.contains("DELETE FROM"));
        assert!(CONVERSATION_MESSAGE_EDIT_ALLOWED_FIELDS.contains(&"content"));
        assert!(!CONVERSATION_MESSAGE_EDIT_ALLOWED_FIELDS.contains(&"role"));
        assert!(
            CONVERSATION_MESSAGE_EDIT_PREFLIGHT_STOP_LINE
                .contains("does not add a gateway message PATCH exception")
        );
        assert!(CONVERSATION_MESSAGE_EDIT_PREFLIGHT_STOP_LINE.contains("does not retire Python"));
    }

    #[test]
    fn conversation_message_edit_preflight_response_keeps_stop_line_below_cutover() {
        let request = ConversationMessageEditPreflightRequest {
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000111")
                .expect("uuid should parse"),
            message_id: Uuid::parse_str("00000000-0000-0000-0000-000000000444")
                .expect("uuid should parse"),
            update_fields: vec!["content".to_string()],
        };
        let response = materialize_conversation_message_edit_preflight_response(&request)
            .expect("preflight response");

        assert!(response.owned_message_exists);
        assert!(response.edit_allowed);
        assert!(response.non_mutating);
        assert_eq!(response.update_fields, request.update_fields);
        assert_eq!(
            response.permission_gate_sql,
            CONVERSATION_MESSAGE_EDIT_PREFLIGHT_SELECT_SQL
        );
        assert!(response.edit_contract.contains("Python remains owner"));
        assert!(
            response
                .stop_line
                .contains("non-mutating internal prep only")
        );
        assert!(
            response
                .stop_line
                .contains("does not update message content")
        );
        assert!(
            response
                .stop_line
                .contains("does not add a gateway message PATCH exception")
        );
    }

    #[test]
    fn conversation_message_edit_preflight_rejects_fields_outside_content() {
        let request = ConversationMessageEditPreflightRequest {
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000111")
                .expect("uuid should parse"),
            message_id: Uuid::parse_str("00000000-0000-0000-0000-000000000444")
                .expect("uuid should parse"),
            update_fields: vec!["role".to_string()],
        };
        let err = materialize_conversation_message_edit_preflight_response(&request)
            .expect_err("role should stay outside edit preflight");
        assert!(matches!(
            err,
            ConversationMessageEditPreflightError::InvalidField(field) if field == "role"
        ));
    }
}
