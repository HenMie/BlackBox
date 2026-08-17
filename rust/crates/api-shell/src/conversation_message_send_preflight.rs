use serde::{Deserialize, Serialize};
use sqlx::{PgPool, Row};
use uuid::Uuid;

pub const CONVERSATION_MESSAGE_SEND_PREFLIGHT_ROUTE: &str =
    "/_internal/conversations/message-send-boundary/preflight";
pub const CONVERSATION_MESSAGE_SEND_PREFLIGHT_SELECT_SQL: &str = "SELECT EXISTS(SELECT 1 FROM conversations WHERE id = $1 AND user_id = $2) AS owned_conversation_exists, ($3::uuid IS NULL OR EXISTS(SELECT 1 FROM chat_messages m WHERE m.id = $3 AND m.conversation_id = $1 AND m.deleted_at IS NULL)) AS parent_exists, ($4::uuid IS NULL OR EXISTS(SELECT 1 FROM stickers s JOIN sticker_packs sp ON sp.id = s.pack_id WHERE s.id = $4 AND sp.user_id = $2)) AS sticker_exists, NOT EXISTS(SELECT 1 FROM unnest($5::uuid[]) AS requested(asset_id) LEFT JOIN media_assets ma ON ma.id = requested.asset_id AND ma.user_id = $2 WHERE ma.id IS NULL) AS media_assets_owned";
pub const CONVERSATION_MESSAGE_SEND_PREFLIGHT_STOP_LINE: &str = "Rust preflight is non-mutating validation shared by the Rust public send handler and Python compatibility/reference path: it validates owned conversation, non-empty content/sticker/media boundary, optional parent message, user-owned media assets, and user-owned sticker gate; the preflight itself must not insert Message rows, attach MessageMedia rows, commit or refresh, deactivate siblings, call materialize_chat_sse_response, emit SSE, or widen broad /api; it does not retire Python.";

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ConversationMessageSendPreflightRequest {
    pub user_id: Uuid,
    pub conversation_id: Uuid,
    pub parent_id: Option<Uuid>,
    pub has_content: bool,
    pub sticker_id: Option<Uuid>,
    #[serde(default)]
    pub media_asset_ids: Vec<Uuid>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct ConversationMessageSendPreflightResponse {
    pub user_id: Uuid,
    pub conversation_id: Uuid,
    pub parent_id: Option<Uuid>,
    pub has_content: bool,
    pub sticker_id: Option<Uuid>,
    pub media_asset_ids: Vec<Uuid>,
    pub owned_conversation_exists: bool,
    pub parent_exists: bool,
    pub sticker_exists: bool,
    pub media_assets_owned: bool,
    pub send_allowed: bool,
    pub non_mutating: bool,
    pub permission_gate_sql: &'static str,
    pub send_contract: &'static str,
    pub stop_line: &'static str,
}

#[derive(Debug)]
pub enum ConversationMessageSendPreflightError {
    ConversationNotFound,
    MissingContentOrAttachment,
    ParentNotFound,
    MediaAssetsNotFound,
    StickerNotFound,
    Database(sqlx::Error),
}

impl ConversationMessageSendPreflightError {
    pub fn public_message(&self) -> &'static str {
        match self {
            Self::ConversationNotFound => "Conversation not found",
            Self::MissingContentOrAttachment => {
                "Either content, sticker_id, or media_asset_ids is required"
            }
            Self::ParentNotFound => "parent_id not found in this conversation",
            Self::MediaAssetsNotFound => "Media assets not found",
            Self::StickerNotFound => "Sticker not found",
            Self::Database(_) => "Failed to preflight conversation message send",
        }
    }
}

impl std::fmt::Display for ConversationMessageSendPreflightError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::ConversationNotFound => f.write_str("Conversation not found"),
            Self::MissingContentOrAttachment => {
                f.write_str("Either content, sticker_id, or media_asset_ids is required")
            }
            Self::ParentNotFound => f.write_str("parent_id not found in this conversation"),
            Self::MediaAssetsNotFound => f.write_str("Media assets not found"),
            Self::StickerNotFound => f.write_str("Sticker not found"),
            Self::Database(err) => {
                write!(f, "Failed to preflight conversation message send: {err}")
            }
        }
    }
}

impl std::error::Error for ConversationMessageSendPreflightError {}

impl From<sqlx::Error> for ConversationMessageSendPreflightError {
    fn from(value: sqlx::Error) -> Self {
        Self::Database(value)
    }
}

fn request_has_content_or_attachment(request: &ConversationMessageSendPreflightRequest) -> bool {
    request.has_content || request.sticker_id.is_some() || !request.media_asset_ids.is_empty()
}

fn materialize_conversation_message_send_preflight_response(
    request: &ConversationMessageSendPreflightRequest,
) -> Result<ConversationMessageSendPreflightResponse, ConversationMessageSendPreflightError> {
    if !request_has_content_or_attachment(request) {
        return Err(ConversationMessageSendPreflightError::MissingContentOrAttachment);
    }
    Ok(ConversationMessageSendPreflightResponse {
        user_id: request.user_id,
        conversation_id: request.conversation_id,
        parent_id: request.parent_id,
        has_content: request.has_content,
        sticker_id: request.sticker_id,
        media_asset_ids: request.media_asset_ids.clone(),
        owned_conversation_exists: true,
        parent_exists: true,
        sticker_exists: true,
        media_assets_owned: true,
        send_allowed: true,
        non_mutating: true,
        permission_gate_sql: CONVERSATION_MESSAGE_SEND_PREFLIGHT_SELECT_SQL,
        send_contract: "Rust public send_message owns owned-conversation gating via preflight, empty-send rejection, _validate_parent-compatible parent validation, media/sticker lookup, transaction-time ownership and parent revalidation, conversation-to-parent-to-ordered-siblings row locking, single-transaction Message construction, MessageMedia attachment, and sibling deactivation, materialize_chat_sse_response SSE emission, token_usage event emission, and memory writeback enqueue where applicable; Python route code is compatibility/reference only; no mounted rollback target remains; this describes the implementation boundary and does not claim live PostgreSQL concurrency or failure-injection evidence.",
        stop_line: CONVERSATION_MESSAGE_SEND_PREFLIGHT_STOP_LINE,
    })
}

pub async fn preflight_conversation_message_send(
    pool: &PgPool,
    request: &ConversationMessageSendPreflightRequest,
) -> Result<ConversationMessageSendPreflightResponse, ConversationMessageSendPreflightError> {
    if !request_has_content_or_attachment(request) {
        return Err(ConversationMessageSendPreflightError::MissingContentOrAttachment);
    }
    let row = sqlx::query(CONVERSATION_MESSAGE_SEND_PREFLIGHT_SELECT_SQL)
        .bind(request.conversation_id)
        .bind(request.user_id)
        .bind(request.parent_id)
        .bind(request.sticker_id)
        .bind(&request.media_asset_ids)
        .fetch_one(pool)
        .await?;
    let owned_conversation_exists: bool = row.get("owned_conversation_exists");
    let parent_exists: bool = row.get("parent_exists");
    let media_assets_owned: bool = row.get("media_assets_owned");
    let sticker_exists: bool = row.get("sticker_exists");
    if !owned_conversation_exists {
        return Err(ConversationMessageSendPreflightError::ConversationNotFound);
    }
    if !parent_exists {
        return Err(ConversationMessageSendPreflightError::ParentNotFound);
    }
    if !media_assets_owned {
        return Err(ConversationMessageSendPreflightError::MediaAssetsNotFound);
    }
    if !sticker_exists {
        return Err(ConversationMessageSendPreflightError::StickerNotFound);
    }
    materialize_conversation_message_send_preflight_response(request)
}

#[cfg(test)]
mod tests {
    use super::{
        CONVERSATION_MESSAGE_SEND_PREFLIGHT_SELECT_SQL,
        CONVERSATION_MESSAGE_SEND_PREFLIGHT_STOP_LINE, ConversationMessageSendPreflightError,
        ConversationMessageSendPreflightRequest,
        materialize_conversation_message_send_preflight_response,
    };
    use uuid::Uuid;

    #[test]
    fn conversation_message_send_preflight_uses_non_mutating_boundary_select() {
        assert!(CONVERSATION_MESSAGE_SEND_PREFLIGHT_SELECT_SQL.starts_with("SELECT EXISTS"));
        assert!(CONVERSATION_MESSAGE_SEND_PREFLIGHT_SELECT_SQL.contains("conversations"));
        assert!(CONVERSATION_MESSAGE_SEND_PREFLIGHT_SELECT_SQL.contains("id = $1"));
        assert!(CONVERSATION_MESSAGE_SEND_PREFLIGHT_SELECT_SQL.contains("user_id = $2"));
        assert!(CONVERSATION_MESSAGE_SEND_PREFLIGHT_SELECT_SQL.contains("messages m"));
        assert!(CONVERSATION_MESSAGE_SEND_PREFLIGHT_SELECT_SQL.contains("m.id = $3"));
        assert!(CONVERSATION_MESSAGE_SEND_PREFLIGHT_SELECT_SQL.contains("m.deleted_at IS NULL"));
        assert!(CONVERSATION_MESSAGE_SEND_PREFLIGHT_SELECT_SQL.contains("sticker_packs sp"));
        assert!(CONVERSATION_MESSAGE_SEND_PREFLIGHT_SELECT_SQL.contains("media_assets ma"));
        assert!(CONVERSATION_MESSAGE_SEND_PREFLIGHT_SELECT_SQL.contains("unnest($5::uuid[])"));
        assert!(!CONVERSATION_MESSAGE_SEND_PREFLIGHT_SELECT_SQL.contains("INSERT"));
        assert!(!CONVERSATION_MESSAGE_SEND_PREFLIGHT_SELECT_SQL.contains("UPDATE "));
        assert!(!CONVERSATION_MESSAGE_SEND_PREFLIGHT_SELECT_SQL.contains("DELETE FROM"));
        assert!(CONVERSATION_MESSAGE_SEND_PREFLIGHT_STOP_LINE.contains("or widen broad /api"));
        assert!(CONVERSATION_MESSAGE_SEND_PREFLIGHT_STOP_LINE.contains("does not retire Python"));
    }

    #[test]
    fn conversation_message_send_preflight_response_keeps_stop_line_below_cutover() {
        let request = ConversationMessageSendPreflightRequest {
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000111")
                .expect("uuid should parse"),
            conversation_id: Uuid::parse_str("00000000-0000-0000-0000-000000000333")
                .expect("uuid should parse"),
            parent_id: Some(
                Uuid::parse_str("00000000-0000-0000-0000-000000000444").expect("uuid should parse"),
            ),
            has_content: true,
            sticker_id: None,
            media_asset_ids: vec![
                Uuid::parse_str("00000000-0000-0000-0000-000000000555").expect("uuid should parse"),
            ],
        };
        let response = materialize_conversation_message_send_preflight_response(&request)
            .expect("preflight response");

        assert!(response.owned_conversation_exists);
        assert!(response.parent_exists);
        assert!(response.sticker_exists);
        assert!(response.media_assets_owned);
        assert!(response.send_allowed);
        assert!(response.non_mutating);
        assert_eq!(
            response.permission_gate_sql,
            CONVERSATION_MESSAGE_SEND_PREFLIGHT_SELECT_SQL
        );
        assert!(
            response
                .send_contract
                .contains("Rust public send_message owns")
        );
        assert!(response.stop_line.contains(
            "non-mutating validation shared by the Rust public send handler and Python compatibility/reference path"
        ));
        assert!(response.stop_line.contains("must not insert Message rows"));
        assert!(response.stop_line.contains("emit SSE"));
        assert!(response.stop_line.contains("or widen broad /api"));
    }

    #[test]
    fn conversation_message_send_preflight_rejects_empty_send_boundary() {
        let request = ConversationMessageSendPreflightRequest {
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000111")
                .expect("uuid should parse"),
            conversation_id: Uuid::parse_str("00000000-0000-0000-0000-000000000333")
                .expect("uuid should parse"),
            parent_id: None,
            has_content: false,
            sticker_id: None,
            media_asset_ids: vec![],
        };
        let err = materialize_conversation_message_send_preflight_response(&request)
            .expect_err("empty sends should stay rejected");
        assert!(matches!(
            err,
            ConversationMessageSendPreflightError::MissingContentOrAttachment
        ));
    }
}
