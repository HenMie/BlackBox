use serde::{Deserialize, Serialize};
use sqlx::{PgPool, Row};
use uuid::Uuid;

pub const CONVERSATION_DELETE_PREFLIGHT_ROUTE: &str =
    "/_internal/conversations/delete-boundary/preflight";
pub const CONVERSATION_DELETE_PREFLIGHT_SELECT_SQL: &str = "SELECT EXISTS(SELECT 1 FROM conversations WHERE id = $1 AND user_id = $2) AS owned_conversation_exists";
pub const CONVERSATION_DELETE_MUTATION_SQL_SHAPE: &str =
    "DELETE FROM conversations WHERE id = $1 AND user_id = $2";
pub const CONVERSATION_DELETE_PREFLIGHT_STOP_LINE: &str = "Conversation DELETE preflight is non-mutating internal prep only: it validates the owned-conversation permission gate and records the bounded delete/cleanup contract, but the preflight itself does not execute DELETE, does not collect message IDs, does not mark memory health stale, does not delete vectors or table memory, does not cut over broad /api, and does not retire Python; production gateway DELETE ownership lives in public_api::conversations::delete_conversation.";

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ConversationDeletePreflightRequest {
    pub user_id: Uuid,
    pub conversation_id: Uuid,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct ConversationDeletePreflightResponse {
    pub user_id: Uuid,
    pub conversation_id: Uuid,
    pub owned_conversation_exists: bool,
    pub delete_allowed: bool,
    pub non_mutating: bool,
    pub permission_gate_sql: &'static str,
    pub delete_sql_shape: &'static str,
    pub cleanup_contract: &'static str,
    pub stop_line: &'static str,
}

#[derive(Debug)]
pub enum ConversationDeletePreflightError {
    NotFound,
    Database(sqlx::Error),
}

impl ConversationDeletePreflightError {
    pub fn public_message(&self) -> &'static str {
        match self {
            Self::NotFound => "Conversation not found",
            Self::Database(_) => "Failed to preflight conversation delete",
        }
    }
}

impl std::fmt::Display for ConversationDeletePreflightError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::NotFound => f.write_str("Conversation not found"),
            Self::Database(err) => write!(f, "Failed to preflight conversation delete: {err}"),
        }
    }
}

impl std::error::Error for ConversationDeletePreflightError {}

impl From<sqlx::Error> for ConversationDeletePreflightError {
    fn from(value: sqlx::Error) -> Self {
        Self::Database(value)
    }
}

fn materialize_conversation_delete_preflight_response(
    request: &ConversationDeletePreflightRequest,
) -> ConversationDeletePreflightResponse {
    ConversationDeletePreflightResponse {
        user_id: request.user_id,
        conversation_id: request.conversation_id,
        owned_conversation_exists: true,
        delete_allowed: true,
        non_mutating: true,
        permission_gate_sql: CONVERSATION_DELETE_PREFLIGHT_SELECT_SQL,
        delete_sql_shape: CONVERSATION_DELETE_MUTATION_SQL_SHAPE,
        cleanup_contract: "Rust public delete_conversation owns message-id inventory, scoped conversation DELETE, and best-effort mark_memory_health_stale, delete_vectors_by_message_ids, and cleanup_table_memory_by_message_ids parity for the gateway-routed DELETE path; Python route code is compatibility/reference only; rollback requires restoring a reviewed Python route target.",
        stop_line: CONVERSATION_DELETE_PREFLIGHT_STOP_LINE,
    }
}

pub async fn preflight_conversation_delete(
    pool: &PgPool,
    request: &ConversationDeletePreflightRequest,
) -> Result<ConversationDeletePreflightResponse, ConversationDeletePreflightError> {
    let row = sqlx::query(CONVERSATION_DELETE_PREFLIGHT_SELECT_SQL)
        .bind(request.conversation_id)
        .bind(request.user_id)
        .fetch_one(pool)
        .await?;
    let owned_conversation_exists: bool = row.get("owned_conversation_exists");
    if !owned_conversation_exists {
        return Err(ConversationDeletePreflightError::NotFound);
    }
    Ok(materialize_conversation_delete_preflight_response(request))
}

#[cfg(test)]
mod tests {
    use super::{
        CONVERSATION_DELETE_MUTATION_SQL_SHAPE, CONVERSATION_DELETE_PREFLIGHT_SELECT_SQL,
        CONVERSATION_DELETE_PREFLIGHT_STOP_LINE, ConversationDeletePreflightRequest,
        materialize_conversation_delete_preflight_response,
    };
    use uuid::Uuid;

    #[test]
    fn conversation_delete_preflight_uses_non_mutating_owned_select() {
        assert!(CONVERSATION_DELETE_PREFLIGHT_SELECT_SQL.starts_with("SELECT EXISTS"));
        assert!(CONVERSATION_DELETE_PREFLIGHT_SELECT_SQL.contains("conversations"));
        assert!(CONVERSATION_DELETE_PREFLIGHT_SELECT_SQL.contains("id = $1"));
        assert!(CONVERSATION_DELETE_PREFLIGHT_SELECT_SQL.contains("user_id = $2"));
        assert!(!CONVERSATION_DELETE_PREFLIGHT_SELECT_SQL.contains("DELETE FROM"));
        assert!(CONVERSATION_DELETE_MUTATION_SQL_SHAPE.starts_with("DELETE FROM"));
        assert!(CONVERSATION_DELETE_MUTATION_SQL_SHAPE.contains("conversations"));
        assert!(CONVERSATION_DELETE_MUTATION_SQL_SHAPE.contains("id = $1"));
        assert!(CONVERSATION_DELETE_MUTATION_SQL_SHAPE.contains("user_id = $2"));
    }

    #[test]
    fn conversation_delete_preflight_response_keeps_stop_line_below_cutover() {
        let request = ConversationDeletePreflightRequest {
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000111")
                .expect("uuid should parse"),
            conversation_id: Uuid::parse_str("00000000-0000-0000-0000-000000000333")
                .expect("uuid should parse"),
        };
        let response = materialize_conversation_delete_preflight_response(&request);

        assert!(response.owned_conversation_exists);
        assert!(response.delete_allowed);
        assert!(response.non_mutating);
        assert_eq!(
            response.permission_gate_sql,
            CONVERSATION_DELETE_PREFLIGHT_SELECT_SQL
        );
        assert_eq!(
            response.delete_sql_shape,
            CONVERSATION_DELETE_MUTATION_SQL_SHAPE
        );
        assert!(
            response
                .cleanup_contract
                .contains("Rust public delete_conversation owns")
        );
        assert!(
            response
                .stop_line
                .contains("non-mutating internal prep only")
        );
        assert!(response.stop_line.contains("does not execute DELETE"));
        assert!(response.stop_line.contains("does not collect message IDs"));
        assert!(
            response
                .stop_line
                .contains("production gateway DELETE ownership lives")
        );
        assert!(CONVERSATION_DELETE_PREFLIGHT_STOP_LINE.contains("does not retire Python"));
    }
}
