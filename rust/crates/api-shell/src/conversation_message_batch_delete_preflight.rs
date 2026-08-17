use serde::{Deserialize, Serialize};
use sqlx::{PgPool, Row};
use uuid::Uuid;

pub const CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_ROUTE: &str =
    "/_internal/conversations/message-batch-delete-boundary/preflight";
pub const CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_SELECT_SQL: &str = "SELECT EXISTS(SELECT 1 FROM chat_messages m JOIN conversations c ON c.id = m.conversation_id WHERE m.id = $1 AND m.conversation_id = $2 AND c.user_id = $3 AND m.deleted_at IS NULL) AS owned_anchor_exists";
pub const CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_STOP_LINE: &str = "Conversation message batch-delete preflight is non-mutating internal prep only: it validates the owned anchor message-in-conversation permission gate, but it does not collect message ids, does not update is_deleted, does not commit or refresh, does not mark memory health stale, does not delete vectors or clean table memory, does not add a gateway delete-from exception, does not cut over broad /api, and does not retire Python.";

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ConversationMessageBatchDeletePreflightRequest {
    pub user_id: Uuid,
    pub conversation_id: Uuid,
    pub anchor_message_id: Uuid,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct ConversationMessageBatchDeletePreflightResponse {
    pub user_id: Uuid,
    pub conversation_id: Uuid,
    pub anchor_message_id: Uuid,
    pub owned_anchor_exists: bool,
    pub batch_delete_allowed: bool,
    pub non_mutating: bool,
    pub permission_gate_sql: &'static str,
    pub delete_from_contract: &'static str,
    pub stop_line: &'static str,
}

#[derive(Debug)]
pub enum ConversationMessageBatchDeletePreflightError {
    NotFound,
    Database(sqlx::Error),
}

impl ConversationMessageBatchDeletePreflightError {
    pub fn public_message(&self) -> &'static str {
        match self {
            Self::NotFound => "Message not found",
            Self::Database(_) => "Failed to preflight conversation message batch delete",
        }
    }
}

impl std::fmt::Display for ConversationMessageBatchDeletePreflightError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::NotFound => f.write_str("Message not found"),
            Self::Database(err) => {
                write!(
                    f,
                    "Failed to preflight conversation message batch delete: {err}"
                )
            }
        }
    }
}

impl std::error::Error for ConversationMessageBatchDeletePreflightError {}

impl From<sqlx::Error> for ConversationMessageBatchDeletePreflightError {
    fn from(value: sqlx::Error) -> Self {
        Self::Database(value)
    }
}

fn materialize_conversation_message_batch_delete_preflight_response(
    request: &ConversationMessageBatchDeletePreflightRequest,
) -> ConversationMessageBatchDeletePreflightResponse {
    ConversationMessageBatchDeletePreflightResponse {
        user_id: request.user_id,
        conversation_id: request.conversation_id,
        anchor_message_id: request.anchor_message_id,
        owned_anchor_exists: true,
        batch_delete_allowed: true,
        non_mutating: true,
        permission_gate_sql: CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_SELECT_SQL,
        delete_from_contract: "Python remains owner of _get_owned_conversation_or_404, _get_user_message, anchor conversation validation, message-id inventory, UPDATE messages SET is_deleted, db.commit, mark_memory_health_stale, delete_vectors_by_message_ids, and cleanup_table_memory_by_message_ids after this preflight.",
        stop_line: CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_STOP_LINE,
    }
}

pub async fn preflight_conversation_message_batch_delete(
    pool: &PgPool,
    request: &ConversationMessageBatchDeletePreflightRequest,
) -> Result<
    ConversationMessageBatchDeletePreflightResponse,
    ConversationMessageBatchDeletePreflightError,
> {
    let row = sqlx::query(CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_SELECT_SQL)
        .bind(request.anchor_message_id)
        .bind(request.conversation_id)
        .bind(request.user_id)
        .fetch_one(pool)
        .await?;
    let owned_anchor_exists: bool = row.get("owned_anchor_exists");
    if !owned_anchor_exists {
        return Err(ConversationMessageBatchDeletePreflightError::NotFound);
    }
    Ok(materialize_conversation_message_batch_delete_preflight_response(request))
}

#[cfg(test)]
mod tests {
    use super::{
        CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_SELECT_SQL,
        CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_STOP_LINE,
        ConversationMessageBatchDeletePreflightRequest,
        materialize_conversation_message_batch_delete_preflight_response,
    };
    use uuid::Uuid;

    #[test]
    fn conversation_message_batch_delete_preflight_uses_non_mutating_owned_anchor_select() {
        assert!(
            CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_SELECT_SQL.starts_with("SELECT EXISTS")
        );
        assert!(CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_SELECT_SQL.contains("messages m"));
        assert!(
            CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_SELECT_SQL.contains("JOIN conversations c")
        );
        assert!(CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_SELECT_SQL.contains("m.id = $1"));
        assert!(
            CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_SELECT_SQL
                .contains("m.conversation_id = $2")
        );
        assert!(CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_SELECT_SQL.contains("c.user_id = $3"));
        assert!(
            CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_SELECT_SQL.contains("m.deleted_at IS NULL")
        );
        assert!(!CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_SELECT_SQL.contains("UPDATE "));
        assert!(!CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_SELECT_SQL.contains("DELETE FROM"));
        assert!(
            CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_STOP_LINE
                .contains("does not add a gateway delete-from exception")
        );
        assert!(
            CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_STOP_LINE
                .contains("does not retire Python")
        );
    }

    #[test]
    fn conversation_message_batch_delete_preflight_response_keeps_stop_line_below_cutover() {
        let request = ConversationMessageBatchDeletePreflightRequest {
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000111")
                .expect("uuid should parse"),
            conversation_id: Uuid::parse_str("00000000-0000-0000-0000-000000000333")
                .expect("uuid should parse"),
            anchor_message_id: Uuid::parse_str("00000000-0000-0000-0000-000000000444")
                .expect("uuid should parse"),
        };
        let response = materialize_conversation_message_batch_delete_preflight_response(&request);

        assert!(response.owned_anchor_exists);
        assert!(response.batch_delete_allowed);
        assert!(response.non_mutating);
        assert_eq!(
            response.permission_gate_sql,
            CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_SELECT_SQL
        );
        assert!(
            response
                .delete_from_contract
                .contains("Python remains owner")
        );
        assert!(
            response
                .stop_line
                .contains("non-mutating internal prep only")
        );
        assert!(response.stop_line.contains("does not collect message ids"));
        assert!(response.stop_line.contains("does not update is_deleted"));
        assert!(
            response
                .stop_line
                .contains("does not add a gateway delete-from exception")
        );
    }
}
