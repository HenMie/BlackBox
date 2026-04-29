use chrono::{DateTime, Utc};
use serde::{Deserialize, Serialize};
use sqlx::{PgPool, Row};
use uuid::Uuid;

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MessageMediaLinkRequest {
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
    if request.display_order < 0 {
        return Err(MessageMediaError::InvalidInput(
            "display_order must be non-negative".to_string(),
        ));
    }
    Ok(())
}

pub async fn link_message_media(
    pool: &PgPool,
    request: &MessageMediaLinkRequest,
) -> Result<MessageMediaLinkResponseContract, MessageMediaError> {
    validate_message_media_link_request(request)?;
    let link_id = Uuid::new_v4();
    let row = sqlx::query(
        "INSERT INTO message_media
         (id, message_id, media_asset_id, display_order)
         VALUES ($1, $2, $3, $4)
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
    use super::{MessageMediaLinkRequest, validate_message_media_link_request};
    use uuid::Uuid;

    fn valid_request() -> MessageMediaLinkRequest {
        MessageMediaLinkRequest {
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
    fn rejects_negative_display_order() {
        let mut request = valid_request();
        request.display_order = -1;

        let error =
            validate_message_media_link_request(&request).expect_err("display order should fail");
        assert_eq!(error.message(), "display_order must be non-negative");
    }
}
