use serde::{Deserialize, Serialize};
use sqlx::{PgPool, Row};
use uuid::Uuid;

pub const CONVERSATION_DELETE_PREFLIGHT_SELECT_SQL: &str = "SELECT EXISTS(SELECT 1 FROM conversations WHERE id = $1 AND user_id = $2) AS owned_conversation_exists";
pub const CONVERSATION_DELETE_MUTATION_SQL_SHAPE: &str =
    "DELETE FROM conversations WHERE id = $1 AND user_id = $2";
pub const CONVERSATION_DELETE_PREFLIGHT_STOP_LINE: &str =
    "Conversation delete preflight validates ownership before cascading data and memory cleanup.";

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
        cleanup_contract: "delete_conversation owns message-id inventory, scoped conversation deletion, and best-effort memory cleanup.",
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
