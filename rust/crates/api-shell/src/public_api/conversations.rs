use std::collections::HashMap;

use axum::{
    Json,
    extract::{Path, Query, State},
};
use chrono::{DateTime, Utc};
use serde::Deserialize;
use serde_json::Value;
use sqlx::{PgPool, Postgres, QueryBuilder, Row};
use uuid::Uuid;

use super::{error::ApiError, middleware::AuthUser};
use crate::app::AppState;

#[derive(Debug, Deserialize, Default)]
pub struct ConversationsQuery {
    pub status_filter: Option<String>,
    pub character_id: Option<Uuid>,
}

#[derive(Debug, Deserialize, Default)]
pub struct MessagesQuery {
    pub before: Option<String>,
    pub limit: Option<i64>,
}

#[derive(Debug, Deserialize, Default)]
pub struct BranchesQuery {
    pub parent_id: Option<Uuid>,
}

#[derive(Debug, Clone)]
struct ConversationRow {
    id: Uuid,
    created_at: DateTime<Utc>,
    updated_at: DateTime<Utc>,
    character_id: Uuid,
    title: Option<String>,
    status: String,
    user_profile_id: Uuid,
    user_profile_name: Option<String>,
    last_message_content: Option<String>,
    message_count: i64,
}

#[derive(Debug, Clone)]
struct MessageRow {
    id: Uuid,
    created_at: DateTime<Utc>,
    conversation_id: Uuid,
    parent_id: Option<Uuid>,
    regen_group_id: Option<Uuid>,
    role: String,
    content: Option<String>,
    is_active: bool,
    is_deleted: bool,
    thinking: Option<String>,
    metadata: Option<Value>,
}

#[derive(Debug, Clone)]
struct MessageMediaRow {
    id: Uuid,
    message_id: Uuid,
    media_asset_id: Uuid,
    mime_type: String,
    filename: String,
    display_order: i32,
}

#[derive(Debug, serde::Serialize, PartialEq, Eq)]
pub struct ConversationResponse {
    pub id: Uuid,
    pub created_at: DateTime<Utc>,
    pub updated_at: DateTime<Utc>,
    pub character_id: Uuid,
    pub title: Option<String>,
    pub status: String,
    pub user_profile_id: Uuid,
    pub user_profile_name: String,
    pub last_message_content: Option<String>,
    pub message_count: i64,
}

#[derive(Debug, serde::Serialize, PartialEq, Eq)]
pub struct MediaAttachmentResponse {
    pub id: Uuid,
    pub media_asset_id: Uuid,
    pub mime_type: String,
    pub filename: String,
    pub display_order: i32,
}

#[derive(Debug, serde::Serialize, PartialEq)]
pub struct MessageResponse {
    pub id: Uuid,
    pub created_at: DateTime<Utc>,
    pub conversation_id: Uuid,
    pub parent_id: Option<Uuid>,
    pub regen_group_id: Option<Uuid>,
    pub role: String,
    pub content: Option<String>,
    pub is_active: bool,
    pub is_deleted: bool,
    pub thinking: Option<String>,
    pub metadata: Option<Value>,
    pub media: Vec<MediaAttachmentResponse>,
}

#[derive(Debug, serde::Serialize, PartialEq)]
pub struct MessagePageResponse {
    pub messages: Vec<MessageResponse>,
    pub next_cursor: Option<String>,
    pub has_more: bool,
}

fn db_pool(state: &AppState) -> Result<&PgPool, ApiError> {
    state
        .db_pool
        .as_ref()
        .ok_or_else(|| ApiError::internal("database pool not configured"))
}

fn list_conversations_base_query() -> &'static str {
    "SELECT c.id, c.created_at, c.updated_at, c.character_id, c.title, c.status, \
     c.user_profile_id, up.username AS user_profile_name, LEFT(lm.content, 100) AS last_message_content, \
     COALESCE(mc.message_count, 0)::BIGINT AS message_count \
     FROM conversations c \
     JOIN user_profiles up ON up.id = c.user_profile_id AND up.user_id = c.user_id \
     LEFT JOIN LATERAL ( \
       SELECT m.content FROM messages m \
       WHERE m.conversation_id = c.id AND m.is_deleted = FALSE AND m.is_active = TRUE \
       ORDER BY m.created_at DESC LIMIT 1 \
     ) lm ON TRUE \
     LEFT JOIN LATERAL ( \
       SELECT COUNT(*)::BIGINT AS message_count FROM messages m \
       WHERE m.conversation_id = c.id AND m.is_deleted = FALSE \
     ) mc ON TRUE \
     WHERE c.user_id = "
}

fn conversation_detail_query() -> &'static str {
    "SELECT c.id, c.created_at, c.updated_at, c.character_id, c.title, c.status, \
     c.user_profile_id, up.username AS user_profile_name, NULL::TEXT AS last_message_content, \
     COALESCE(mc.message_count, 0)::BIGINT AS message_count \
     FROM conversations c \
     LEFT JOIN user_profiles up ON up.id = c.user_profile_id AND up.user_id = c.user_id \
     LEFT JOIN LATERAL ( \
       SELECT COUNT(*)::BIGINT AS message_count FROM messages m \
       WHERE m.conversation_id = c.id AND m.is_deleted = FALSE \
     ) mc ON TRUE \
     WHERE c.id = $1 AND c.user_id = $2 LIMIT 1"
}

fn message_page_base_query() -> &'static str {
    "SELECT id, created_at, conversation_id, parent_id, regen_group_id, role, content, \
     is_active, is_deleted, thinking, metadata \
     FROM messages \
     WHERE conversation_id = "
}

fn message_branches_base_query() -> &'static str {
    "SELECT id, created_at, conversation_id, parent_id, regen_group_id, role, content, \
     is_active, is_deleted, thinking, metadata \
     FROM messages \
     WHERE conversation_id = "
}

fn conversation_row_from_pg(row: sqlx::postgres::PgRow) -> ConversationRow {
    ConversationRow {
        id: row.get("id"),
        created_at: row.get("created_at"),
        updated_at: row.get("updated_at"),
        character_id: row.get("character_id"),
        title: row.get("title"),
        status: row.get("status"),
        user_profile_id: row.get("user_profile_id"),
        user_profile_name: row.get("user_profile_name"),
        last_message_content: row.get("last_message_content"),
        message_count: row.get("message_count"),
    }
}

fn message_row_from_pg(row: sqlx::postgres::PgRow) -> MessageRow {
    MessageRow {
        id: row.get("id"),
        created_at: row.get("created_at"),
        conversation_id: row.get("conversation_id"),
        parent_id: row.get("parent_id"),
        regen_group_id: row.get("regen_group_id"),
        role: row.get("role"),
        content: row.get("content"),
        is_active: row.get("is_active"),
        is_deleted: row.get("is_deleted"),
        thinking: row.get("thinking"),
        metadata: row.get("metadata"),
    }
}

fn media_row_from_pg(row: sqlx::postgres::PgRow) -> MessageMediaRow {
    MessageMediaRow {
        id: row.get("id"),
        message_id: row.get("message_id"),
        media_asset_id: row.get("media_asset_id"),
        mime_type: row.get("mime_type"),
        filename: row.get("filename"),
        display_order: row.get("display_order"),
    }
}

fn response_from_conversation_row(row: ConversationRow) -> Result<ConversationResponse, ApiError> {
    let user_profile_name = row
        .user_profile_name
        .filter(|name| !name.is_empty())
        .ok_or_else(|| ApiError::bad_request("Conversation is bound to an invalid user profile"))?;

    Ok(ConversationResponse {
        id: row.id,
        created_at: row.created_at,
        updated_at: row.updated_at,
        character_id: row.character_id,
        title: row.title,
        status: row.status,
        user_profile_id: row.user_profile_id,
        user_profile_name,
        last_message_content: row.last_message_content,
        message_count: row.message_count,
    })
}

fn response_from_message_row(
    row: MessageRow,
    media: Vec<MediaAttachmentResponse>,
) -> MessageResponse {
    MessageResponse {
        id: row.id,
        created_at: row.created_at,
        conversation_id: row.conversation_id,
        parent_id: row.parent_id,
        regen_group_id: row.regen_group_id,
        role: row.role,
        content: row.content,
        is_active: row.is_active,
        is_deleted: row.is_deleted,
        thinking: row.thinking,
        metadata: row.metadata,
        media,
    }
}

fn response_from_media_row(row: MessageMediaRow) -> MediaAttachmentResponse {
    MediaAttachmentResponse {
        id: row.id,
        media_asset_id: row.media_asset_id,
        mime_type: row.mime_type,
        filename: row.filename,
        display_order: row.display_order,
    }
}

fn bounded_message_limit(limit: Option<i64>) -> i64 {
    limit.unwrap_or(50).clamp(1, 100)
}

fn parse_before_cursor(before: Option<&str>) -> Result<Option<DateTime<Utc>>, ApiError> {
    before
        .map(|value| {
            DateTime::parse_from_rfc3339(value)
                .map(|dt| dt.with_timezone(&Utc))
                .map_err(|_| ApiError::bad_request("Invalid cursor format"))
        })
        .transpose()
}

fn push_branch_parent_filter(builder: &mut QueryBuilder<'_, Postgres>, parent_id: Option<Uuid>) {
    if let Some(parent_id) = parent_id {
        builder.push(" AND parent_id = ").push_bind(parent_id);
    } else {
        builder.push(" AND parent_id IS NULL");
    }
}

pub async fn list_conversations(
    Query(query): Query<ConversationsQuery>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Vec<ConversationResponse>>, ApiError> {
    let pool = db_pool(&state)?;
    let status_filter = query.status_filter.unwrap_or_else(|| "active".to_string());

    let mut builder: QueryBuilder<'_, Postgres> =
        QueryBuilder::new(list_conversations_base_query());
    builder.push_bind(user.id);
    if let Some(character_id) = query.character_id {
        builder
            .push(" AND c.character_id = ")
            .push_bind(character_id);
    }
    if matches!(status_filter.as_str(), "active" | "archived") {
        builder.push(" AND c.status = ").push_bind(status_filter);
    }
    builder.push(" ORDER BY c.updated_at DESC");

    let rows = builder
        .build()
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to list conversations"))?;

    rows.into_iter()
        .map(conversation_row_from_pg)
        .map(response_from_conversation_row)
        .collect::<Result<Vec<_>, _>>()
        .map(Json)
}

pub async fn get_conversation(
    Path(conversation_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<ConversationResponse>, ApiError> {
    let pool = db_pool(&state)?;
    let row = sqlx::query(conversation_detail_query())
        .bind(conversation_id)
        .bind(user.id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load conversation"))?
        .ok_or_else(|| ApiError::not_found("Conversation not found"))?;

    response_from_conversation_row(conversation_row_from_pg(row)).map(Json)
}

async fn ensure_conversation_owned(
    pool: &PgPool,
    conversation_id: Uuid,
    user_id: Uuid,
) -> Result<(), ApiError> {
    let exists: Option<Uuid> =
        sqlx::query_scalar("SELECT id FROM conversations WHERE id = $1 AND user_id = $2 LIMIT 1")
            .bind(conversation_id)
            .bind(user_id)
            .fetch_optional(pool)
            .await
            .map_err(|_| ApiError::internal("Failed to load conversation"))?;

    exists
        .map(|_| ())
        .ok_or_else(|| ApiError::not_found("Conversation not found"))
}

async fn load_message_media(
    pool: &PgPool,
    message_ids: &[Uuid],
) -> Result<HashMap<Uuid, Vec<MediaAttachmentResponse>>, ApiError> {
    if message_ids.is_empty() {
        return Ok(HashMap::new());
    }

    let rows = sqlx::query(
        "SELECT mm.id, mm.message_id, mm.media_asset_id, ma.mime_type, ma.filename, mm.display_order \
         FROM message_media mm \
         JOIN media_assets ma ON ma.id = mm.media_asset_id \
         WHERE mm.message_id = ANY($1) \
         ORDER BY mm.display_order",
    )
    .bind(message_ids)
    .fetch_all(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load message media"))?;

    let mut media_map: HashMap<Uuid, Vec<MediaAttachmentResponse>> = HashMap::new();
    for row in rows.into_iter().map(media_row_from_pg) {
        media_map
            .entry(row.message_id)
            .or_default()
            .push(response_from_media_row(row));
    }
    Ok(media_map)
}

pub async fn list_messages(
    Path(conversation_id): Path<Uuid>,
    Query(query): Query<MessagesQuery>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<MessagePageResponse>, ApiError> {
    let pool = db_pool(&state)?;
    ensure_conversation_owned(pool, conversation_id, user.id).await?;

    let limit = bounded_message_limit(query.limit);
    let before = parse_before_cursor(query.before.as_deref())?;

    let mut builder: QueryBuilder<'_, Postgres> = QueryBuilder::new(message_page_base_query());
    builder.push_bind(conversation_id);
    builder.push(" AND is_deleted = FALSE");
    if let Some(before) = before {
        builder.push(" AND created_at < ").push_bind(before);
    }
    builder
        .push(" ORDER BY created_at DESC LIMIT ")
        .push_bind(limit + 1);

    let mut rows = builder
        .build()
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to list messages"))?
        .into_iter()
        .map(message_row_from_pg)
        .collect::<Vec<_>>();

    let has_more = rows.len() as i64 > limit;
    if has_more {
        rows.truncate(limit as usize);
    }
    rows.reverse();

    let message_ids = rows.iter().map(|row| row.id).collect::<Vec<_>>();
    let mut media_map = load_message_media(pool, &message_ids).await?;
    let next_cursor = if has_more {
        rows.first().map(|row| row.created_at.to_rfc3339())
    } else {
        None
    };
    let messages = rows
        .into_iter()
        .map(|row| {
            let media = media_map.remove(&row.id).unwrap_or_default();
            response_from_message_row(row, media)
        })
        .collect();

    Ok(Json(MessagePageResponse {
        messages,
        next_cursor,
        has_more,
    }))
}

pub async fn list_branches(
    Path(conversation_id): Path<Uuid>,
    Query(query): Query<BranchesQuery>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Vec<MessageResponse>>, ApiError> {
    let pool = db_pool(&state)?;
    ensure_conversation_owned(pool, conversation_id, user.id).await?;

    let mut builder: QueryBuilder<'_, Postgres> = QueryBuilder::new(message_branches_base_query());
    builder.push_bind(conversation_id);
    builder.push(" AND is_deleted = FALSE");
    push_branch_parent_filter(&mut builder, query.parent_id);
    builder.push(" ORDER BY created_at");

    let rows = builder
        .build()
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to list conversation branches"))?
        .into_iter()
        .map(message_row_from_pg)
        .collect::<Vec<_>>();

    let message_ids = rows.iter().map(|row| row.id).collect::<Vec<_>>();
    let mut media_map = load_message_media(pool, &message_ids).await?;
    let messages = rows
        .into_iter()
        .map(|row| {
            let media = media_map.remove(&row.id).unwrap_or_default();
            response_from_message_row(row, media)
        })
        .collect();

    Ok(Json(messages))
}

#[cfg(test)]
mod tests {
    use axum::{
        extract::{Path, Query, State},
        http::StatusCode,
    };
    use chrono::{DateTime, Utc};
    use serde_json::json;
    use sqlx::{Postgres, QueryBuilder};
    use uuid::Uuid;

    use super::{
        BranchesQuery, ConversationRow, ConversationsQuery, MessageMediaRow, MessageRow,
        MessagesQuery, bounded_message_limit, conversation_detail_query, get_conversation,
        list_branches, list_conversations, list_conversations_base_query, list_messages,
        message_branches_base_query, message_page_base_query, parse_before_cursor,
        push_branch_parent_filter, response_from_conversation_row, response_from_media_row,
        response_from_message_row,
    };
    use crate::{app::AppState, conversation_read_contracts, public_api::middleware::AuthUser};
    use blackbox_runtime_kernel::RuntimeMode;

    fn sample_user() -> AuthUser {
        AuthUser {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000004011").expect("uuid should parse"),
            email: "conversations@example.com".to_string(),
            username: "conversations".to_string(),
            timezone: "Asia/Shanghai".to_string(),
            display_settings: json!({}),
            status: "active".to_string(),
            role: "user".to_string(),
            last_online_at: Some(Utc::now()),
        }
    }

    fn ts(value: &str) -> DateTime<Utc> {
        DateTime::parse_from_rfc3339(value)
            .expect("timestamp should parse")
            .with_timezone(&Utc)
    }

    fn sample_conversation() -> ConversationRow {
        ConversationRow {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000000010").expect("uuid should parse"),
            created_at: ts("2026-01-01T00:00:00Z"),
            updated_at: ts("2026-01-01T00:00:00Z"),
            character_id: Uuid::parse_str("00000000-0000-0000-0000-000000000001")
                .expect("uuid should parse"),
            title: Some("Test Conversation".to_string()),
            status: "active".to_string(),
            user_profile_id: Uuid::parse_str("00000000-0000-0000-0000-000000000050")
                .expect("uuid should parse"),
            user_profile_name: Some("Default Profile".to_string()),
            last_message_content: Some("Hello from last message".to_string()),
            message_count: 3,
        }
    }

    fn sample_message() -> MessageRow {
        MessageRow {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000000060").expect("uuid should parse"),
            created_at: ts("2026-01-01T02:00:00Z"),
            conversation_id: Uuid::parse_str("00000000-0000-0000-0000-000000000010")
                .expect("uuid should parse"),
            parent_id: None,
            regen_group_id: None,
            role: "assistant".to_string(),
            content: Some("final answer".to_string()),
            is_active: true,
            is_deleted: false,
            thinking: Some("internal chain".to_string()),
            metadata: Some(json!({"source": "history"})),
        }
    }

    #[test]
    fn conversation_public_handler_prep_matches_read_contract_shape() {
        let contract = conversation_read_contracts().list_response[0].clone();
        let response = response_from_conversation_row(sample_conversation())
            .expect("conversation response should materialize");

        assert_eq!(response.id.to_string(), contract.id);
        assert_eq!(response.character_id.to_string(), contract.character_id);
        assert_eq!(response.title, contract.title);
        assert_eq!(response.user_profile_name, contract.user_profile_name);
        assert_eq!(response.last_message_content, contract.last_message_content);
        assert_eq!(response.message_count, i64::from(contract.message_count));
    }

    #[test]
    fn message_public_handler_prep_preserves_history_response_shape() {
        let media = response_from_media_row(MessageMediaRow {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000000070").expect("uuid should parse"),
            message_id: Uuid::parse_str("00000000-0000-0000-0000-000000000060")
                .expect("uuid should parse"),
            media_asset_id: Uuid::parse_str("00000000-0000-0000-0000-000000000071")
                .expect("uuid should parse"),
            mime_type: "image/png".to_string(),
            filename: "image.png".to_string(),
            display_order: 0,
        });
        let response = response_from_message_row(sample_message(), vec![media]);

        assert_eq!(response.role, "assistant");
        assert_eq!(response.content.as_deref(), Some("final answer"));
        assert_eq!(response.thinking.as_deref(), Some("internal chain"));
        assert_eq!(response.metadata, Some(json!({"source": "history"})));
        assert_eq!(response.media[0].filename, "image.png");
    }

    #[test]
    fn conversation_public_handler_prep_names_read_only_query_shape() {
        let joined = format!(
            "{} {} {} {}",
            list_conversations_base_query(),
            conversation_detail_query(),
            message_page_base_query(),
            message_branches_base_query()
        );

        assert!(joined.contains("FROM conversations"));
        assert!(joined.contains("JOIN user_profiles"));
        assert!(joined.contains("LEFT JOIN LATERAL"));
        assert!(joined.contains("LEFT(lm.content, 100)"));
        assert!(joined.contains("FROM messages"));
        assert!(!joined.contains("INSERT"));
        assert!(!joined.contains("UPDATE"));
        assert!(!joined.contains("DELETE"));
    }

    #[test]
    fn message_branches_public_handler_prep_matches_python_parent_filter() {
        let mut root_builder: QueryBuilder<'_, Postgres> =
            QueryBuilder::new(message_branches_base_query());
        root_builder.push_bind(
            Uuid::parse_str("00000000-0000-0000-0000-000000000010").expect("uuid should parse"),
        );
        root_builder.push(" AND is_deleted = FALSE");
        push_branch_parent_filter(&mut root_builder, None);
        root_builder.push(" ORDER BY created_at");
        let root_sql = root_builder.sql();
        assert!(root_sql.contains("FROM messages"));
        assert!(root_sql.contains("AND parent_id IS NULL"));
        assert!(root_sql.contains("ORDER BY created_at"));

        let mut child_builder: QueryBuilder<'_, Postgres> =
            QueryBuilder::new(message_branches_base_query());
        child_builder.push_bind(
            Uuid::parse_str("00000000-0000-0000-0000-000000000010").expect("uuid should parse"),
        );
        child_builder.push(" AND is_deleted = FALSE");
        push_branch_parent_filter(
            &mut child_builder,
            Some(
                Uuid::parse_str("00000000-0000-0000-0000-000000000061").expect("uuid should parse"),
            ),
        );
        let child_sql = child_builder.sql();
        assert!(child_sql.contains("AND parent_id ="));
        assert!(!child_sql.contains("INSERT"));
        assert!(!child_sql.contains("UPDATE"));
        assert!(!child_sql.contains("DELETE"));
    }

    #[test]
    fn message_query_prep_bounds_limit_and_validates_cursor() {
        assert_eq!(bounded_message_limit(None), 50);
        assert_eq!(bounded_message_limit(Some(0)), 1);
        assert_eq!(bounded_message_limit(Some(250)), 100);
        assert!(
            parse_before_cursor(Some("2026-01-01T00:00:00Z"))
                .expect("valid cursor")
                .is_some()
        );
        let err = parse_before_cursor(Some("bad cursor")).expect_err("invalid cursor should fail");
        assert_eq!(err.status, StatusCode::BAD_REQUEST);
        assert_eq!(err.detail, "Invalid cursor format");
    }

    #[tokio::test]
    async fn list_conversations_valid_request_reaches_db_pool_boundary() {
        let err = list_conversations(
            Query(ConversationsQuery::default()),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("valid request should reach db pool boundary while sidecar has no db pool");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn get_conversation_valid_request_reaches_db_pool_boundary() {
        let err = get_conversation(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000010").expect("uuid should parse"),
            ),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("valid request should reach db pool boundary while sidecar has no db pool");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn list_messages_valid_request_reaches_db_pool_boundary() {
        let err = list_messages(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000010").expect("uuid should parse"),
            ),
            Query(MessagesQuery::default()),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("valid request should reach db pool boundary while sidecar has no db pool");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn list_branches_valid_request_reaches_db_pool_boundary() {
        let err = list_branches(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000010").expect("uuid should parse"),
            ),
            Query(BranchesQuery::default()),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err(
            "valid branch list request should reach db pool boundary while sidecar has no db pool",
        );

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }
}
