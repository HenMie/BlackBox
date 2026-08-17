use serde::{Deserialize, Serialize};
use sqlx::{PgPool, Row};
use uuid::Uuid;

pub const CONVERSATION_BRANCH_SWITCH_PREFLIGHT_ROUTE: &str =
    "/_internal/conversations/branch-switch-boundary/preflight";
pub const CONVERSATION_BRANCH_SWITCH_PREFLIGHT_SELECT_SQL: &str = "SELECT EXISTS(SELECT 1 FROM chat_messages m JOIN conversations c ON c.id = m.conversation_id WHERE m.id = $1 AND m.conversation_id = $2 AND c.user_id = $3 AND m.deleted_at IS NULL) AS owned_message_exists";
pub const CONVERSATION_BRANCH_SWITCH_PREFLIGHT_STOP_LINE: &str = "Conversation branch-switch preflight is non-mutating internal prep only: it validates the owned message-in-conversation permission gate, but it does not deactivate siblings, does not mark messages active, does not commit or refresh, does not enrich media, does not add a gateway branch-switch POST exception, does not cut over broad /api, and does not retire Python.";

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ConversationBranchSwitchPreflightRequest {
    pub user_id: Uuid,
    pub conversation_id: Uuid,
    pub message_id: Uuid,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct ConversationBranchSwitchPreflightResponse {
    pub user_id: Uuid,
    pub conversation_id: Uuid,
    pub message_id: Uuid,
    pub owned_message_exists: bool,
    pub switch_allowed: bool,
    pub non_mutating: bool,
    pub permission_gate_sql: &'static str,
    pub switch_contract: &'static str,
    pub stop_line: &'static str,
}

#[derive(Debug)]
pub enum ConversationBranchSwitchPreflightError {
    NotFound,
    Database(sqlx::Error),
}

impl ConversationBranchSwitchPreflightError {
    pub fn public_message(&self) -> &'static str {
        match self {
            Self::NotFound => "Message not found",
            Self::Database(_) => "Failed to preflight conversation branch switch",
        }
    }
}

impl std::fmt::Display for ConversationBranchSwitchPreflightError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::NotFound => f.write_str("Message not found"),
            Self::Database(err) => {
                write!(f, "Failed to preflight conversation branch switch: {err}")
            }
        }
    }
}

impl std::error::Error for ConversationBranchSwitchPreflightError {}

impl From<sqlx::Error> for ConversationBranchSwitchPreflightError {
    fn from(value: sqlx::Error) -> Self {
        Self::Database(value)
    }
}

fn materialize_conversation_branch_switch_preflight_response(
    request: &ConversationBranchSwitchPreflightRequest,
) -> ConversationBranchSwitchPreflightResponse {
    ConversationBranchSwitchPreflightResponse {
        user_id: request.user_id,
        conversation_id: request.conversation_id,
        message_id: request.message_id,
        owned_message_exists: true,
        switch_allowed: true,
        non_mutating: true,
        permission_gate_sql: CONVERSATION_BRANCH_SWITCH_PREFLIGHT_SELECT_SQL,
        switch_contract: "Python remains owner of _get_owned_conversation_or_404, _get_user_message, message-in-conversation validation, deactivate_siblings, msg.is_active mutation, db.commit/db.refresh, _enrich_messages, and MessageResponse materialization after this preflight.",
        stop_line: CONVERSATION_BRANCH_SWITCH_PREFLIGHT_STOP_LINE,
    }
}

pub async fn preflight_conversation_branch_switch(
    pool: &PgPool,
    request: &ConversationBranchSwitchPreflightRequest,
) -> Result<ConversationBranchSwitchPreflightResponse, ConversationBranchSwitchPreflightError> {
    let row = sqlx::query(CONVERSATION_BRANCH_SWITCH_PREFLIGHT_SELECT_SQL)
        .bind(request.message_id)
        .bind(request.conversation_id)
        .bind(request.user_id)
        .fetch_one(pool)
        .await?;
    let owned_message_exists: bool = row.get("owned_message_exists");
    if !owned_message_exists {
        return Err(ConversationBranchSwitchPreflightError::NotFound);
    }
    Ok(materialize_conversation_branch_switch_preflight_response(
        request,
    ))
}

#[cfg(test)]
mod tests {
    use super::{
        CONVERSATION_BRANCH_SWITCH_PREFLIGHT_SELECT_SQL,
        CONVERSATION_BRANCH_SWITCH_PREFLIGHT_STOP_LINE, ConversationBranchSwitchPreflightRequest,
        materialize_conversation_branch_switch_preflight_response,
    };
    use uuid::Uuid;

    #[test]
    fn conversation_branch_switch_preflight_uses_non_mutating_owned_message_select() {
        assert!(CONVERSATION_BRANCH_SWITCH_PREFLIGHT_SELECT_SQL.starts_with("SELECT EXISTS"));
        assert!(CONVERSATION_BRANCH_SWITCH_PREFLIGHT_SELECT_SQL.contains("messages m"));
        assert!(CONVERSATION_BRANCH_SWITCH_PREFLIGHT_SELECT_SQL.contains("JOIN conversations c"));
        assert!(CONVERSATION_BRANCH_SWITCH_PREFLIGHT_SELECT_SQL.contains("m.id = $1"));
        assert!(CONVERSATION_BRANCH_SWITCH_PREFLIGHT_SELECT_SQL.contains("m.conversation_id = $2"));
        assert!(CONVERSATION_BRANCH_SWITCH_PREFLIGHT_SELECT_SQL.contains("c.user_id = $3"));
        assert!(CONVERSATION_BRANCH_SWITCH_PREFLIGHT_SELECT_SQL.contains("m.deleted_at IS NULL"));
        assert!(!CONVERSATION_BRANCH_SWITCH_PREFLIGHT_SELECT_SQL.contains("UPDATE "));
        assert!(!CONVERSATION_BRANCH_SWITCH_PREFLIGHT_SELECT_SQL.contains("DELETE FROM"));
        assert!(
            CONVERSATION_BRANCH_SWITCH_PREFLIGHT_STOP_LINE
                .contains("does not add a gateway branch-switch POST exception")
        );
        assert!(CONVERSATION_BRANCH_SWITCH_PREFLIGHT_STOP_LINE.contains("does not retire Python"));
    }

    #[test]
    fn conversation_branch_switch_preflight_response_keeps_stop_line_below_cutover() {
        let request = ConversationBranchSwitchPreflightRequest {
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000111")
                .expect("uuid should parse"),
            conversation_id: Uuid::parse_str("00000000-0000-0000-0000-000000000333")
                .expect("uuid should parse"),
            message_id: Uuid::parse_str("00000000-0000-0000-0000-000000000444")
                .expect("uuid should parse"),
        };
        let response = materialize_conversation_branch_switch_preflight_response(&request);

        assert!(response.owned_message_exists);
        assert!(response.switch_allowed);
        assert!(response.non_mutating);
        assert_eq!(
            response.permission_gate_sql,
            CONVERSATION_BRANCH_SWITCH_PREFLIGHT_SELECT_SQL
        );
        assert!(response.switch_contract.contains("Python remains owner"));
        assert!(
            response
                .stop_line
                .contains("non-mutating internal prep only")
        );
        assert!(response.stop_line.contains("does not deactivate siblings"));
        assert!(response.stop_line.contains("does not mark messages active"));
        assert!(
            response
                .stop_line
                .contains("does not add a gateway branch-switch POST exception")
        );
    }
}
