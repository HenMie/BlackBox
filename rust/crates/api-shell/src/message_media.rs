use chrono::{DateTime, Utc};
use serde::{Deserialize, Serialize};
use sqlx::{PgPool, Row};
use uuid::Uuid;

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MessageMediaLinkRequest {
    pub user_id: Uuid,
    pub message_id: Uuid,
    pub media_asset_id: Uuid,
    pub display_order: i32,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MessageMediaLinkResponseContract {
    pub id: Uuid,
    pub message_id: Uuid,
    pub media_asset_id: Uuid,
    pub display_order: i32,
    pub created_at: DateTime<Utc>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MessageMediaLinkOwnerGateRequest {
    pub user_id: Uuid,
    pub message_id: Uuid,
    pub media_asset_id: Uuid,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MessageMediaLinkOwnerGateContract {
    pub user_id: Uuid,
    pub message_id: Uuid,
    pub media_asset_id: Uuid,
    pub same_user_owner: bool,
}

#[derive(Debug)]
pub enum MessageMediaError {
    InvalidInput(String),
    Database(sqlx::Error),
}

impl MessageMediaError {
    pub fn message(&self) -> String {
        match self {
            Self::InvalidInput(message) => message.clone(),
            Self::Database(err) => format!("Message media operation failed: {err}"),
        }
    }
}

impl std::fmt::Display for MessageMediaError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str(&self.message())
    }
}

impl std::error::Error for MessageMediaError {}

impl From<sqlx::Error> for MessageMediaError {
    fn from(value: sqlx::Error) -> Self {
        Self::Database(value)
    }
}

pub fn validate_message_media_link_request(
    request: &MessageMediaLinkRequest,
) -> Result<(), MessageMediaError> {
    validate_message_media_link_owner_gate_request(&MessageMediaLinkOwnerGateRequest {
        user_id: request.user_id,
        message_id: request.message_id,
        media_asset_id: request.media_asset_id,
    })?;
    validate_message_media_link_display_order(request.display_order)
}

pub fn validate_message_media_link_display_order(
    display_order: i32,
) -> Result<(), MessageMediaError> {
    if display_order < 0 {
        return Err(MessageMediaError::InvalidInput(
            "display_order must be non-negative".to_string(),
        ));
    }
    Ok(())
}

pub fn validate_message_media_link_owner_gate_request(
    request: &MessageMediaLinkOwnerGateRequest,
) -> Result<(), MessageMediaError> {
    if request.user_id.is_nil() {
        return Err(MessageMediaError::InvalidInput(
            "message media user_id is required".to_string(),
        ));
    }
    if request.message_id.is_nil() {
        return Err(MessageMediaError::InvalidInput(
            "message media message_id is required".to_string(),
        ));
    }
    if request.media_asset_id.is_nil() {
        return Err(MessageMediaError::InvalidInput(
            "message media media_asset_id is required".to_string(),
        ));
    }
    Ok(())
}

pub async fn validate_message_media_link_owner_gate(
    pool: &PgPool,
    request: &MessageMediaLinkOwnerGateRequest,
) -> Result<MessageMediaLinkOwnerGateContract, MessageMediaError> {
    validate_message_media_link_owner_gate_request(request)?;
    let row = sqlx::query(
        "SELECT EXISTS(
            SELECT 1
            FROM chat_messages
            JOIN conversations ON chat_messages.conversation_id = conversations.id
            JOIN media_assets ON media_assets.id = $3
            WHERE chat_messages.id = $2
              AND chat_messages.deleted_at IS NULL
              AND conversations.user_id = $1
              AND media_assets.user_id = $1
        ) AS same_user_owner",
    )
    .bind(request.user_id)
    .bind(request.message_id)
    .bind(request.media_asset_id)
    .fetch_one(pool)
    .await?;
    let same_user_owner: bool = row.get("same_user_owner");
    if !same_user_owner {
        return Err(MessageMediaError::InvalidInput(
            "message and media asset must belong to the same user".to_string(),
        ));
    }
    Ok(MessageMediaLinkOwnerGateContract {
        user_id: request.user_id,
        message_id: request.message_id,
        media_asset_id: request.media_asset_id,
        same_user_owner,
    })
}

pub async fn link_message_media(
    pool: &PgPool,
    request: &MessageMediaLinkRequest,
) -> Result<MessageMediaLinkResponseContract, MessageMediaError> {
    validate_message_media_link_request(request)?;
    validate_message_media_link_owner_gate(
        pool,
        &MessageMediaLinkOwnerGateRequest {
            user_id: request.user_id,
            message_id: request.message_id,
            media_asset_id: request.media_asset_id,
        },
    )
    .await?;
    let link_id = Uuid::new_v4();
    let row = sqlx::query(
        "INSERT INTO chat_message_assets
         (id, message_id, media_asset_id, part_index, display_order, created_at)
         VALUES ($1, $2, $3, $4, $4, NOW())
         RETURNING id, message_id, media_asset_id, display_order, created_at",
    )
    .bind(link_id)
    .bind(request.message_id)
    .bind(request.media_asset_id)
    .bind(request.display_order)
    .fetch_one(pool)
    .await?;

    Ok(MessageMediaLinkResponseContract {
        id: row.get("id"),
        message_id: row.get("message_id"),
        media_asset_id: row.get("media_asset_id"),
        display_order: row.get("display_order"),
        created_at: row.get("created_at"),
    })
}

#[cfg(test)]
mod tests {
    use super::{
        MessageMediaLinkOwnerGateRequest, MessageMediaLinkRequest,
        validate_message_media_link_owner_gate_request, validate_message_media_link_request,
    };
    use uuid::Uuid;

    fn valid_request() -> MessageMediaLinkRequest {
        MessageMediaLinkRequest {
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000111").unwrap(),
            message_id: Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap(),
            media_asset_id: Uuid::parse_str("00000000-0000-0000-0000-000000000456").unwrap(),
            display_order: 0,
        }
    }

    #[test]
    fn validates_message_media_link_request() {
        validate_message_media_link_request(&valid_request()).expect("request should be valid");
    }

    #[test]
    fn builds_message_media_link_owner_gate_request_for_same_user_preflight() {
        let request = MessageMediaLinkOwnerGateRequest {
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000111").unwrap(),
            message_id: Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap(),
            media_asset_id: Uuid::parse_str("00000000-0000-0000-0000-000000000456").unwrap(),
        };

        assert_eq!(
            request.user_id.to_string(),
            "00000000-0000-0000-0000-000000000111"
        );
        assert_eq!(
            request.message_id.to_string(),
            "00000000-0000-0000-0000-000000000123"
        );
        assert_eq!(
            request.media_asset_id.to_string(),
            "00000000-0000-0000-0000-000000000456"
        );
    }

    #[test]
    fn rejects_negative_display_order() {
        let mut request = valid_request();
        request.display_order = -1;

        let error =
            validate_message_media_link_request(&request).expect_err("display order should fail");
        assert_eq!(error.message(), "display_order must be non-negative");
    }

    #[test]
    fn rejects_nil_user_id_before_message_media_db_query() {
        let mut request = valid_request();
        request.user_id = Uuid::nil();

        let error = validate_message_media_link_request(&request)
            .expect_err("nil user_id should fail before database lookup");

        assert_eq!(error.message(), "message media user_id is required");
    }

    #[test]
    fn rejects_nil_message_id_before_message_media_db_query() {
        let mut request = valid_request();
        request.message_id = Uuid::nil();

        let error = validate_message_media_link_request(&request)
            .expect_err("nil message_id should fail before database lookup");

        assert_eq!(error.message(), "message media message_id is required");
    }

    #[test]
    fn rejects_nil_media_asset_id_before_message_media_db_query() {
        let mut request = valid_request();
        request.media_asset_id = Uuid::nil();

        let error = validate_message_media_link_request(&request)
            .expect_err("nil media_asset_id should fail before database lookup");

        assert_eq!(error.message(), "message media media_asset_id is required");
    }

    #[test]
    fn owner_gate_request_rejects_nil_identity_before_db_query() {
        let mut request = MessageMediaLinkOwnerGateRequest {
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000111").unwrap(),
            message_id: Uuid::nil(),
            media_asset_id: Uuid::parse_str("00000000-0000-0000-0000-000000000456").unwrap(),
        };

        let error = validate_message_media_link_owner_gate_request(&request)
            .expect_err("nil owner-gate message_id should fail before database lookup");
        assert_eq!(error.message(), "message media message_id is required");

        request.message_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        request.media_asset_id = Uuid::nil();
        let error = validate_message_media_link_owner_gate_request(&request)
            .expect_err("nil owner-gate media_asset_id should fail before database lookup");
        assert_eq!(error.message(), "message media media_asset_id is required");
    }
}
