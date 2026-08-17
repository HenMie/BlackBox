use serde::{Deserialize, Serialize};
use sqlx::{PgPool, Row};
use uuid::Uuid;

pub const CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_ROUTE: &str =
    "/_internal/conversations/message-regenerate-boundary/preflight";
pub const CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_SELECT_SQL: &str = "SELECT EXISTS(SELECT 1 FROM chat_messages m JOIN conversations c ON c.id = m.conversation_id WHERE m.id = $1 AND c.user_id = $2 AND m.deleted_at IS NULL) AS owned_message_exists, EXISTS(SELECT 1 FROM chat_messages m JOIN conversations c ON c.id = m.conversation_id WHERE m.id = $1 AND c.user_id = $2 AND m.deleted_at IS NULL AND m.role = 'assistant') AS assistant_message_exists, EXISTS(SELECT 1 FROM chat_messages m JOIN conversations c ON c.id = m.conversation_id WHERE m.id = $1 AND c.user_id = $2 AND m.deleted_at IS NULL AND m.role = 'assistant' AND m.parent_id IS NOT NULL) AS parent_pointer_exists, EXISTS(SELECT 1 FROM chat_messages m JOIN conversations c ON c.id = m.conversation_id JOIN chat_messages parent ON parent.id = m.parent_id AND parent.conversation_id = m.conversation_id WHERE m.id = $1 AND c.user_id = $2 AND m.deleted_at IS NULL AND m.role = 'assistant' AND parent.deleted_at IS NULL) AS parent_message_exists";
pub const CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_STOP_LINE: &str = "Rust preflight is non-mutating validation shared by the Rust public regenerate handler and Python compatibility/reference path: it validates the owned assistant message and parent-message gate; the preflight itself must not assign regen_group_id, mark the original inactive, commit or refresh, load the parent message for streaming, call materialize_chat_sse_response, emit SSE, or widen broad /api; it does not retire Python.";

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ConversationMessageRegeneratePreflightRequest {
    pub user_id: Uuid,
    pub message_id: Uuid,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct ConversationMessageRegeneratePreflightResponse {
    pub user_id: Uuid,
    pub message_id: Uuid,
    pub owned_message_exists: bool,
    pub assistant_message_exists: bool,
    pub parent_message_exists: bool,
    pub regenerate_allowed: bool,
    pub non_mutating: bool,
    pub permission_gate_sql: &'static str,
    pub regenerate_contract: &'static str,
    pub stop_line: &'static str,
}

#[derive(Debug)]
pub enum ConversationMessageRegeneratePreflightError {
    NotFound,
    InvalidRole,
    MissingParentPointer,
    MissingParentMessage,
    Database(sqlx::Error),
}

impl ConversationMessageRegeneratePreflightError {
    pub fn public_message(&self) -> &'static str {
        match self {
            Self::NotFound => "Message not found",
            Self::InvalidRole => "Can only regenerate assistant messages",
            Self::MissingParentPointer => "Cannot regenerate: no parent message found",
            Self::MissingParentMessage => "Cannot regenerate: parent message not found",
            Self::Database(_) => "Failed to preflight conversation message regenerate",
        }
    }
}

impl std::fmt::Display for ConversationMessageRegeneratePreflightError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::NotFound => f.write_str("Message not found"),
            Self::InvalidRole => f.write_str("Can only regenerate assistant messages"),
            Self::MissingParentPointer => f.write_str("Cannot regenerate: no parent message found"),
            Self::MissingParentMessage => {
                f.write_str("Cannot regenerate: parent message not found")
            }
            Self::Database(err) => {
                write!(
                    f,
                    "Failed to preflight conversation message regenerate: {err}"
                )
            }
        }
    }
}

impl std::error::Error for ConversationMessageRegeneratePreflightError {}

impl From<sqlx::Error> for ConversationMessageRegeneratePreflightError {
    fn from(value: sqlx::Error) -> Self {
        Self::Database(value)
    }
}

fn materialize_conversation_message_regenerate_preflight_response(
    request: &ConversationMessageRegeneratePreflightRequest,
) -> ConversationMessageRegeneratePreflightResponse {
    ConversationMessageRegeneratePreflightResponse {
        user_id: request.user_id,
        message_id: request.message_id,
        owned_message_exists: true,
        assistant_message_exists: true,
        parent_message_exists: true,
        regenerate_allowed: true,
        non_mutating: true,
        permission_gate_sql: CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_SELECT_SQL,
        regenerate_contract: "Rust public regenerate_message owns owned assistant lookup via preflight, assistant-role rejection, owned conversation/parent loading, atomic regen_group_id assignment, materialize_chat_sse_response SSE emission, atomic candidate insertion and sibling activation, token_usage event emission, and memory writeback enqueue where applicable; concurrent regenerations share the authoritative group and the original stays active when candidate creation fails; Python route code is compatibility/reference only; no mounted rollback target remains.",
        stop_line: CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_STOP_LINE,
    }
}

pub async fn preflight_conversation_message_regenerate(
    pool: &PgPool,
    request: &ConversationMessageRegeneratePreflightRequest,
) -> Result<
    ConversationMessageRegeneratePreflightResponse,
    ConversationMessageRegeneratePreflightError,
> {
    let row = sqlx::query(CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_SELECT_SQL)
        .bind(request.message_id)
        .bind(request.user_id)
        .fetch_one(pool)
        .await?;
    let owned_message_exists: bool = row.get("owned_message_exists");
    let assistant_message_exists: bool = row.get("assistant_message_exists");
    let parent_pointer_exists: bool = row.get("parent_pointer_exists");
    let parent_message_exists: bool = row.get("parent_message_exists");
    if !owned_message_exists {
        return Err(ConversationMessageRegeneratePreflightError::NotFound);
    }
    if !assistant_message_exists {
        return Err(ConversationMessageRegeneratePreflightError::InvalidRole);
    }
    if !parent_pointer_exists {
        return Err(ConversationMessageRegeneratePreflightError::MissingParentPointer);
    }
    if !parent_message_exists {
        return Err(ConversationMessageRegeneratePreflightError::MissingParentMessage);
    }
    Ok(materialize_conversation_message_regenerate_preflight_response(request))
}

#[cfg(test)]
mod tests {
    use super::{
        CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_SELECT_SQL,
        CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_STOP_LINE,
        ConversationMessageRegeneratePreflightRequest,
        materialize_conversation_message_regenerate_preflight_response,
    };
    use uuid::Uuid;

    #[test]
    fn conversation_message_regenerate_preflight_uses_non_mutating_assistant_parent_select() {
        assert!(CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_SELECT_SQL.starts_with("SELECT EXISTS"));
        assert!(CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_SELECT_SQL.contains("messages m"));
        assert!(
            CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_SELECT_SQL.contains("JOIN conversations c")
        );
        assert!(CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_SELECT_SQL.contains("m.id = $1"));
        assert!(CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_SELECT_SQL.contains("c.user_id = $2"));
        assert!(
            CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_SELECT_SQL.contains("m.role = 'assistant'")
        );
        assert!(
            CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_SELECT_SQL
                .contains("m.parent_id IS NOT NULL")
        );
        assert!(
            CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_SELECT_SQL
                .contains("parent.conversation_id = m.conversation_id")
        );
        assert!(
            CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_SELECT_SQL
                .contains("parent.deleted_at IS NULL")
        );
        assert!(!CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_SELECT_SQL.contains("UPDATE "));
        assert!(!CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_SELECT_SQL.contains("DELETE FROM"));
        assert!(
            CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_STOP_LINE.contains("or widen broad /api")
        );
        assert!(
            CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_STOP_LINE.contains("does not retire Python")
        );
    }

    #[test]
    fn conversation_message_regenerate_preflight_response_keeps_stop_line_below_cutover() {
        let request = ConversationMessageRegeneratePreflightRequest {
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000111")
                .expect("uuid should parse"),
            message_id: Uuid::parse_str("00000000-0000-0000-0000-000000000444")
                .expect("uuid should parse"),
        };
        let response = materialize_conversation_message_regenerate_preflight_response(&request);

        assert!(response.owned_message_exists);
        assert!(response.assistant_message_exists);
        assert!(response.parent_message_exists);
        assert!(response.regenerate_allowed);
        assert!(response.non_mutating);
        assert_eq!(
            response.permission_gate_sql,
            CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_SELECT_SQL
        );
        assert!(
            response
                .regenerate_contract
                .contains("Rust public regenerate_message owns")
        );
        assert!(response.stop_line.contains(
            "non-mutating validation shared by the Rust public regenerate handler and Python compatibility/reference path"
        ));
        assert!(
            response
                .stop_line
                .contains("must not assign regen_group_id")
        );
        assert!(response.stop_line.contains("emit SSE"));
        assert!(response.stop_line.contains("or widen broad /api"));
    }
}
