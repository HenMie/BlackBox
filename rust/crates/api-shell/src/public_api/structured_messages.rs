use axum::{
    Json,
    extract::{Path, Query, State},
    http::HeaderMap,
    http::StatusCode,
    response::Response,
};
use chrono::{DateTime, Utc};
use serde::{Deserialize, Serialize};
use serde_json::Value;
use sqlx::{FromRow, PgPool, Postgres, QueryBuilder, Row, Transaction, postgres::PgRow};
use uuid::Uuid;

use super::cursor::{TimestampCursor, decode as decode_cursor, encode as encode_cursor, page_size};
use super::idempotency::{RunClaim, claim_run};
use super::run_journal::{PgRunJournal, RunIdentity};
use super::{
    error::{ApiError, ErrorBody},
    idempotency::{
        Claim as IdempotencyClaim, abandon as abandon_idempotency, claim as claim_idempotency,
        complete as complete_idempotency, request_hash, required_key,
    },
    middleware::AuthUser,
};
use crate::app::AppState;

const MESSAGE_FORMAT_VERSION: i32 = 1;

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, utoipa::ToSchema)]
#[serde(tag = "type", deny_unknown_fields)]
pub enum MessagePart {
    #[serde(rename = "text")]
    Text { text: String },
    #[serde(rename = "reasoning")]
    Reasoning { text: String },
    #[serde(rename = "image")]
    Image {
        image: String,
        #[serde(default)]
        filename: Option<String>,
        #[serde(default)]
        mime_type: Option<String>,
        #[serde(default)]
        provider_metadata: Option<Value>,
    },
    #[serde(rename = "file")]
    File {
        data: String,
        #[serde(default)]
        filename: Option<String>,
        mime_type: String,
        #[serde(default)]
        provider_metadata: Option<Value>,
    },
    #[serde(rename = "data-sticker")]
    Sticker { data: Value },
    #[serde(rename = "data-prompt-inspect")]
    PromptInspect { data: Value },
    #[serde(rename = "data-memory-recall")]
    MemoryRecall { data: Value },
    #[serde(rename = "data-memory-retain")]
    MemoryRetain { data: Value },
    #[serde(rename = "data-token-usage")]
    TokenUsage { data: Value },
    #[serde(rename = "data-image-job")]
    ImageJob { data: Value },
    #[serde(rename = "source")]
    Source {
        id: String,
        source_type: SourceType,
        #[serde(default)]
        title: Option<String>,
        #[serde(default)]
        url: Option<String>,
        #[serde(default)]
        metadata: Option<Value>,
    },
    #[serde(rename = "tool-call")]
    ToolCall {
        tool_call_id: String,
        tool_name: String,
        args: serde_json::Map<String, Value>,
        #[serde(default)]
        result: Option<Value>,
        status: ToolCallStatus,
    },
}

#[derive(Debug, Clone, Copy, Serialize, Deserialize, PartialEq, Eq, utoipa::ToSchema)]
#[serde(rename_all = "lowercase")]
pub enum SourceType {
    Url,
    Document,
}

#[derive(Debug, Clone, Copy, Serialize, Deserialize, PartialEq, Eq, utoipa::ToSchema)]
#[serde(rename_all = "kebab-case")]
pub enum ToolCallStatus {
    Running,
    Complete,
    Incomplete,
    RequiresAction,
}

#[derive(Debug, Clone, Copy, Serialize, Deserialize, PartialEq, Eq, utoipa::ToSchema)]
#[serde(rename_all = "lowercase")]
pub enum MessageRole {
    User,
    Assistant,
    System,
}

impl MessageRole {
    fn as_str(self) -> &'static str {
        match self {
            Self::User => "user",
            Self::Assistant => "assistant",
            Self::System => "system",
        }
    }
}

#[derive(Debug, Clone, Copy, Serialize, Deserialize, PartialEq, Eq, utoipa::ToSchema)]
#[serde(rename_all = "lowercase")]
pub enum MessageStatus {
    Complete,
    Running,
    Cancelled,
    Error,
    Incomplete,
}

impl MessageStatus {
    fn as_str(self) -> &'static str {
        match self {
            Self::Complete => "complete",
            Self::Running => "running",
            Self::Cancelled => "cancelled",
            Self::Error => "error",
            Self::Incomplete => "incomplete",
        }
    }
}

#[derive(Debug, Serialize, Deserialize, utoipa::ToSchema)]
#[serde(deny_unknown_fields)]
pub struct MessageUpsertRequest {
    #[serde(default)]
    pub parent_id: Option<Uuid>,
    pub role: MessageRole,
    pub parts: Vec<MessagePart>,
    #[serde(default = "empty_object")]
    pub metadata: Value,
    pub status: MessageStatus,
    pub format_version: i32,
}

#[derive(Debug, Deserialize, utoipa::ToSchema)]
#[serde(deny_unknown_fields)]
pub struct BranchHeadUpdateRequest {
    pub message_id: Option<Uuid>,
}

#[derive(Debug, Deserialize, utoipa::ToSchema)]
#[serde(deny_unknown_fields)]
pub struct MessagePartsPatchRequest {
    pub parts: Vec<MessagePart>,
    #[serde(default)]
    pub metadata: Option<Value>,
}

#[derive(Debug, Deserialize, utoipa::ToSchema)]
#[serde(deny_unknown_fields)]
pub struct DeleteFromRequest {
    pub message_id: Uuid,
}

#[derive(Debug, Deserialize, Serialize, utoipa::ToSchema)]
#[serde(deny_unknown_fields)]
pub struct RunCreateRequest {
    #[serde(default)]
    pub parent_id: Option<Uuid>,
    pub user_message_id: Uuid,
    pub assistant_message_id: Uuid,
    pub parts: Vec<MessagePart>,
    #[serde(default)]
    pub model_preset_id: Option<Uuid>,
    #[serde(default)]
    pub prompt_template_id: Option<Uuid>,
}

#[derive(Debug, Deserialize, Serialize)]
struct StoredRunResponse {
    frames: String,
}

#[derive(Debug, Serialize, PartialEq, Eq, utoipa::ToSchema)]
pub struct DeleteFromResponse {
    pub deleted_count: u64,
}

#[derive(Debug, Clone)]
pub(super) struct StoredMessageRow {
    id: Uuid,
    conversation_id: Uuid,
    parent_id: Option<Uuid>,
    role: String,
    parts: Value,
    metadata: Value,
    status: String,
    format_version: i32,
    created_at: DateTime<Utc>,
    updated_at: DateTime<Utc>,
}

#[derive(Debug, Clone)]
struct OwnedConversationLock {
    active_message_id: Option<Uuid>,
}

impl<'r> FromRow<'r, PgRow> for OwnedConversationLock {
    fn from_row(row: &'r PgRow) -> Result<Self, sqlx::Error> {
        Ok(Self {
            active_message_id: row.try_get("active_message_id")?,
        })
    }
}

impl<'r> FromRow<'r, PgRow> for StoredMessageRow {
    fn from_row(row: &'r PgRow) -> Result<Self, sqlx::Error> {
        Ok(Self {
            id: row.try_get("id")?,
            conversation_id: row.try_get("conversation_id")?,
            parent_id: row.try_get("parent_id")?,
            role: row.try_get("role")?,
            parts: row.try_get("parts")?,
            metadata: row.try_get("metadata")?,
            status: row.try_get("status")?,
            format_version: row.try_get("format_version")?,
            created_at: row.try_get("created_at")?,
            updated_at: row.try_get("updated_at")?,
        })
    }
}

#[derive(Debug, Serialize, Deserialize, PartialEq, utoipa::ToSchema)]
pub struct StoredMessageResponse {
    pub id: Uuid,
    pub conversation_id: Uuid,
    pub parent_id: Option<Uuid>,
    pub role: String,
    pub parts: Vec<MessagePart>,
    pub metadata: Value,
    pub status: String,
    pub format_version: i32,
    pub created_at: DateTime<Utc>,
    pub updated_at: DateTime<Utc>,
    #[serde(default)]
    pub bookmarked: bool,
}

#[derive(Debug, Serialize, PartialEq, utoipa::ToSchema)]
pub struct MessageHistoryResponse {
    pub head_id: Option<Uuid>,
    pub messages: Vec<StoredMessageResponse>,
    pub next_cursor: Option<String>,
    pub has_more: bool,
}

#[derive(Debug, Deserialize, Default, utoipa::IntoParams)]
#[into_params(parameter_in = Query)]
pub struct MessageHistoryQuery {
    pub cursor: Option<String>,
    pub limit: Option<u32>,
    pub order: Option<MessageHistoryOrder>,
}

/// Pagination direction for `GET /conversations/{id}/messages`.
///
/// `asc` (default, unchanged behavior): oldest-first, the cursor walks forward.
/// `desc`: newest-first (chat-style history), the cursor walks backward from
/// the newest page; `next_cursor` resumes strictly before the oldest message
/// of the returned page.
#[derive(Debug, Clone, Copy, Default, Serialize, Deserialize, PartialEq, Eq, utoipa::ToSchema)]
#[serde(rename_all = "lowercase")]
pub enum MessageHistoryOrder {
    #[default]
    Asc,
    Desc,
}

impl MessageHistoryOrder {
    fn keyset_operator(self) -> &'static str {
        match self {
            Self::Asc => ">",
            Self::Desc => "<",
        }
    }

    fn order_clause(self) -> &'static str {
        match self {
            Self::Asc => " ORDER BY created_at ASC, id ASC",
            Self::Desc => " ORDER BY created_at DESC, id DESC",
        }
    }
}

fn empty_object() -> Value {
    Value::Object(Default::default())
}

fn db_pool(state: &AppState) -> Result<&PgPool, ApiError> {
    state
        .db_pool
        .as_ref()
        .ok_or_else(|| ApiError::internal("database pool not configured"))
}

fn validate_payload(payload: &MessageUpsertRequest) -> Result<(), ApiError> {
    if payload.format_version != MESSAGE_FORMAT_VERSION {
        return Err(ApiError::unprocessable(format!(
            "Unsupported message format_version: {}",
            payload.format_version
        )));
    }
    if !payload.metadata.is_object() {
        return Err(ApiError::unprocessable("metadata must be a JSON object"));
    }
    Ok(())
}

fn validate_patch(payload: &MessagePartsPatchRequest) -> Result<(), ApiError> {
    if payload
        .metadata
        .as_ref()
        .is_some_and(|value| !value.is_object())
    {
        return Err(ApiError::unprocessable("metadata must be a JSON object"));
    }
    Ok(())
}

fn validate_run_request(body: &RunCreateRequest) -> Result<(), ApiError> {
    if body.model_preset_id.is_some() || body.prompt_template_id.is_some() {
        return Err(ApiError::unprocessable(
            "Per-run model_preset_id and prompt_template_id are not supported by the Rust runtime",
        ));
    }
    if body.user_message_id == body.assistant_message_id {
        return Err(ApiError::unprocessable(
            "user_message_id and assistant_message_id must be different",
        ));
    }
    if body.parts.is_empty() {
        return Err(ApiError::unprocessable(
            "A run requires at least one user message part",
        ));
    }
    Ok(())
}

fn run_head_is_compatible(
    active_message_id: Option<Uuid>,
    requested_parent_id: Option<Uuid>,
    user_message_id: Uuid,
    user_message_exists: bool,
    active_head: Option<(Option<Uuid>, &str)>,
) -> bool {
    if active_message_id == requested_parent_id {
        return true;
    }
    if !user_message_exists {
        return false;
    }
    if active_message_id == Some(user_message_id) {
        return true;
    }
    match active_head {
        Some((Some(parent_id), "assistant")) => parent_id == user_message_id,
        Some((parent_id, "user")) => parent_id == requested_parent_id,
        _ => false,
    }
}

fn media_asset_id_from_metadata(metadata: &Option<Value>) -> Option<Uuid> {
    metadata
        .as_ref()?
        .get("blackbox")?
        .get("media_asset_id")?
        .as_str()
        .and_then(|value| Uuid::parse_str(value).ok())
}

fn message_asset_references(parts: &[MessagePart]) -> Result<Vec<(i32, Uuid)>, ApiError> {
    let mut references = Vec::new();
    for (index, part) in parts.iter().enumerate() {
        let asset_id = match part {
            MessagePart::Image {
                provider_metadata, ..
            }
            | MessagePart::File {
                provider_metadata, ..
            } => media_asset_id_from_metadata(provider_metadata),
            MessagePart::Sticker { data } => data
                .get("media_asset_id")
                .and_then(Value::as_str)
                .map(Uuid::parse_str)
                .transpose()
                .map_err(|_| ApiError::unprocessable("Invalid sticker media_asset_id"))?,
            _ => None,
        };
        if let Some(asset_id) = asset_id {
            let part_index = i32::try_from(index)
                .map_err(|_| ApiError::unprocessable("Too many message parts"))?;
            references.push((part_index, asset_id));
        }
    }
    Ok(references)
}

async fn lock_owned_conversation(
    tx: &mut Transaction<'_, Postgres>,
    conversation_id: Uuid,
    user_id: Uuid,
) -> Result<Option<OwnedConversationLock>, ApiError> {
    sqlx::query_as::<_, OwnedConversationLock>(
        "SELECT active_message_id FROM conversations WHERE id = $1 AND user_id = $2 FOR UPDATE",
    )
    .bind(conversation_id)
    .bind(user_id)
    .fetch_optional(tx.as_mut())
    .await
    .map_err(ApiError::from)
}

async fn ensure_message_belongs(
    tx: &mut Transaction<'_, Postgres>,
    conversation_id: Uuid,
    message_id: Uuid,
) -> Result<(), ApiError> {
    let exists = sqlx::query_scalar::<_, bool>(
        "SELECT EXISTS(SELECT 1 FROM chat_messages WHERE id = $1 AND conversation_id = $2 AND deleted_at IS NULL)",
    )
    .bind(message_id)
    .bind(conversation_id)
    .fetch_one(tx.as_mut())
    .await?;
    if !exists {
        return Err(ApiError::bad_request(
            "message_id not found in this conversation",
        ));
    }
    Ok(())
}

async fn validate_asset_ownership(
    tx: &mut Transaction<'_, Postgres>,
    user_id: Uuid,
    references: &[(i32, Uuid)],
) -> Result<(), ApiError> {
    let requested: std::collections::HashSet<_> =
        references.iter().map(|(_, asset_id)| *asset_id).collect();
    if requested.is_empty() {
        return Ok(());
    }
    let ids: Vec<_> = requested.iter().copied().collect();
    let owned = sqlx::query_scalar::<_, Uuid>(
        "SELECT id FROM media_assets WHERE user_id = $1 AND id = ANY($2)",
    )
    .bind(user_id)
    .bind(&ids)
    .fetch_all(tx.as_mut())
    .await?;
    if owned.into_iter().collect::<std::collections::HashSet<_>>() != requested {
        return Err(ApiError::unprocessable(
            "Message references a missing or cross-user media asset",
        ));
    }
    Ok(())
}

async fn replace_asset_references(
    tx: &mut Transaction<'_, Postgres>,
    message_id: Uuid,
    references: &[(i32, Uuid)],
) -> Result<(), ApiError> {
    sqlx::query("DELETE FROM chat_message_assets WHERE message_id = $1")
        .bind(message_id)
        .execute(tx.as_mut())
        .await?;
    for (display_order, (part_index, asset_id)) in references.iter().enumerate() {
        sqlx::query(
            "INSERT INTO chat_message_assets (id, message_id, media_asset_id, part_index, display_order, created_at) VALUES ($1, $2, $3, $4, $5, NOW())",
        )
        .bind(Uuid::new_v4())
        .bind(message_id)
        .bind(asset_id)
        .bind(part_index)
        .bind(i32::try_from(display_order).map_err(|_| ApiError::unprocessable("Too many message assets"))?)
        .execute(tx.as_mut())
        .await?;
    }
    Ok(())
}

pub(super) fn response_from_row(row: StoredMessageRow) -> Result<StoredMessageResponse, ApiError> {
    let parts = serde_json::from_value(row.parts)
        .map_err(|err| ApiError::internal(format!("Stored message parts are invalid: {err}")))?;
    let bookmarked = row
        .metadata
        .get("bookmarked")
        .and_then(Value::as_bool)
        .unwrap_or(false);
    Ok(StoredMessageResponse {
        id: row.id,
        conversation_id: row.conversation_id,
        parent_id: row.parent_id,
        role: row.role,
        parts,
        metadata: row.metadata,
        status: row.status,
        format_version: row.format_version,
        created_at: row.created_at,
        updated_at: row.updated_at,
        bookmarked,
    })
}

fn message_upsert_requires_memory_replace(
    existing_parts: Option<&Value>,
    next_parts: &Value,
) -> bool {
    existing_parts
        .is_some_and(|parts| memory_text_from_parts(parts) != memory_text_from_parts(next_parts))
}

fn memory_text_from_parts(parts: &Value) -> Vec<&str> {
    parts
        .as_array()
        .into_iter()
        .flatten()
        .filter(|part| part.get("type").and_then(Value::as_str) == Some("text"))
        .filter_map(|part| part.get("text").and_then(Value::as_str))
        .collect()
}

fn branch_head_requires_memory_replace(
    current_head_id: Option<Uuid>,
    next_head_id: Option<Uuid>,
    next_head_parent_id: Option<Uuid>,
) -> bool {
    current_head_id != next_head_id && next_head_parent_id != current_head_id
}

fn run_requires_memory_replace(
    current_head_id: Option<Uuid>,
    requested_parent_id: Option<Uuid>,
    user_message_id: Uuid,
    has_prior_branch_content: bool,
) -> bool {
    has_prior_branch_content
        || branch_head_requires_memory_replace(
            current_head_id,
            Some(user_message_id),
            requested_parent_id,
        )
}

#[utoipa::path(
    get,
    path = "/api/v1/conversations/{conversation_id}/messages",
    tag = "chat",
    params(
        ("conversation_id" = Uuid, Path, description = "Conversation id"),
        MessageHistoryQuery
    ),
    responses(
        (status = 200, description = "Messages of the conversation, ordered by created_at ascending (default) or descending when `order=desc`", body = MessageHistoryResponse),
        (status = 400, description = "Invalid cursor or limit", body = ErrorBody),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Conversation not found", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn list_messages(
    Path(conversation_id): Path<Uuid>,
    Query(query): Query<MessageHistoryQuery>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<MessageHistoryResponse>, ApiError> {
    let pool = db_pool(&state)?;
    let limit = page_size(query.limit)?;
    let order = query.order.unwrap_or_default();
    let cursor = decode_cursor(query.cursor.as_deref())?;
    let head_id = sqlx::query_scalar::<_, Option<Uuid>>(
        "SELECT active_message_id FROM conversations WHERE id = $1 AND user_id = $2",
    )
    .bind(conversation_id)
    .bind(user.id)
    .fetch_optional(pool)
    .await?
    .ok_or_else(|| ApiError::not_found("Conversation not found"))?;
    let mut builder = QueryBuilder::<Postgres>::new(
        "SELECT id, conversation_id, parent_id, role, parts, metadata, status, format_version, created_at, updated_at FROM chat_messages WHERE conversation_id = ",
    );
    builder
        .push_bind(conversation_id)
        .push(" AND deleted_at IS NULL");
    if let Some(cursor) = cursor {
        builder
            .push(" AND (created_at, id) ")
            .push(order.keyset_operator())
            .push(" (")
            .push_bind(cursor.timestamp)
            .push(", ")
            .push_bind(cursor.id)
            .push(")");
    }
    builder
        .push(order.order_clause())
        .push(" LIMIT ")
        .push_bind(i64::from(limit) + 1);
    let mut rows = builder
        .build_query_as::<StoredMessageRow>()
        .fetch_all(pool)
        .await?;
    let has_more = rows.len() > limit as usize;
    if has_more {
        rows.truncate(limit as usize);
    }
    let next_cursor = if has_more {
        rows.last()
            .map(|row| {
                encode_cursor(&TimestampCursor {
                    timestamp: row.created_at,
                    id: row.id,
                })
            })
            .transpose()?
    } else {
        None
    };
    let messages = rows
        .into_iter()
        .map(response_from_row)
        .collect::<Result<Vec<_>, _>>()?;
    Ok(Json(MessageHistoryResponse {
        head_id,
        messages,
        next_cursor,
        has_more,
    }))
}

/// Creates or replaces a message by id (idempotent upsert).
///
/// Used by clients to materialize a locally-created branch message before
/// starting a run on it. Role and parent_id cannot change across replays.
#[utoipa::path(
    put,
    path = "/api/v1/conversations/{conversation_id}/messages/{message_id}",
    tag = "chat",
    params(
        ("conversation_id" = Uuid, Path, description = "Conversation id"),
        ("message_id" = Uuid, Path, description = "Message id (client-generated for inserts)"),
        ("Idempotency-Key" = String, Header, description = "Idempotency key scoped to this message upsert"),
    ),
    request_body = MessageUpsertRequest,
    responses(
        (status = 200, description = "Message created or replaced", body = StoredMessageResponse),
        (status = 400, description = "Missing or invalid Idempotency-Key, or parent message not found", body = ErrorBody),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Conversation not found", body = ErrorBody),
        (status = 409, description = "Message id belongs to another conversation, role/parent_id changed on replay, or idempotency conflict", body = ErrorBody),
        (status = 422, description = "Validation failed (unsupported format_version, invalid parts or metadata)", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn upsert_message(
    Path((conversation_id, message_id)): Path<(Uuid, Uuid)>,
    State(state): State<AppState>,
    user: AuthUser,
    headers: HeaderMap,
    Json(body): Json<MessageUpsertRequest>,
) -> Result<Json<StoredMessageResponse>, ApiError> {
    validate_payload(&body)?;
    let pool = db_pool(&state)?;
    let idempotency_key = required_key(&headers)?;
    let request_hash = request_hash(&body)?;
    let operation = format!("message.upsert:{conversation_id}:{message_id}");
    let references = message_asset_references(&body.parts)?;
    let parts = serde_json::to_value(&body.parts)
        .map_err(|err| ApiError::unprocessable(format!("Invalid message parts: {err}")))?;
    let mut tx = pool.begin().await?;
    match claim_idempotency(
        &mut tx,
        user.id,
        &operation,
        &idempotency_key,
        &request_hash,
    )
    .await?
    {
        IdempotencyClaim::New => {}
        IdempotencyClaim::Replay { body, .. } => {
            tx.commit().await?;
            let stored: StoredMessageResponse = serde_json::from_value(body)
                .map_err(|_| ApiError::internal("Stored message idempotent response is invalid"))?;
            return Ok(Json(stored));
        }
    }
    lock_owned_conversation(&mut tx, conversation_id, user.id)
        .await?
        .ok_or_else(|| ApiError::not_found("Conversation not found"))?;
    if let Some(parent_id) = body.parent_id {
        ensure_message_belongs(&mut tx, conversation_id, parent_id).await?;
    }
    validate_asset_ownership(&mut tx, user.id, &references).await?;
    let existing = sqlx::query_as::<_, StoredMessageRow>(
        "SELECT id, conversation_id, parent_id, role, parts, metadata, status, format_version, created_at, updated_at FROM chat_messages WHERE id = $1 FOR UPDATE",
    )
    .bind(message_id)
    .fetch_optional(tx.as_mut())
    .await?;
    let replace_memory = message_upsert_requires_memory_replace(
        existing.as_ref().map(|message| &message.parts),
        &parts,
    );
    if let Some(existing) = &existing {
        if existing.conversation_id != conversation_id {
            return Err(ApiError::conflict(
                "Message ID already belongs to another conversation",
            ));
        }
        if existing.role != body.role.as_str() || existing.parent_id != body.parent_id {
            return Err(ApiError::conflict(
                "Idempotent message upsert cannot change role or parent_id",
            ));
        }
        sqlx::query(
            "UPDATE chat_messages SET parts = $2, metadata = $3, status = $4, format_version = $5, deleted_at = NULL, updated_at = NOW() WHERE id = $1",
        )
        .bind(message_id)
        .bind(&parts)
        .bind(&body.metadata)
        .bind(body.status.as_str())
        .bind(MESSAGE_FORMAT_VERSION)
        .execute(tx.as_mut())
        .await?;
    } else {
        sqlx::query(
            "INSERT INTO chat_messages (id, conversation_id, parent_id, role, parts, metadata, status, format_version, created_at, updated_at) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, NOW(), NOW())",
        )
        .bind(message_id)
        .bind(conversation_id)
        .bind(body.parent_id)
        .bind(body.role.as_str())
        .bind(&parts)
        .bind(&body.metadata)
        .bind(body.status.as_str())
        .bind(MESSAGE_FORMAT_VERSION)
        .execute(tx.as_mut())
        .await?;
    }
    replace_asset_references(&mut tx, message_id, &references).await?;
    let row = sqlx::query_as::<_, StoredMessageRow>(
        "SELECT id, conversation_id, parent_id, role, parts, metadata, status, format_version, created_at, updated_at FROM chat_messages WHERE id = $1",
    )
    .bind(message_id)
    .fetch_one(tx.as_mut())
    .await?;
    let response = response_from_row(row)?;
    complete_idempotency(
        &mut tx,
        user.id,
        &operation,
        &idempotency_key,
        StatusCode::OK,
        &response,
    )
    .await?;
    tx.commit().await?;
    if replace_memory {
        super::conversations::replace_hindsight_conversation_document(
            &state,
            pool,
            user.id,
            conversation_id,
        )
        .await?;
    }
    Ok(Json(response))
}

/// Moves the active branch head of the conversation.
///
/// Pass the leaf message id of the branch the user switched to; `null` clears
/// the head (empty conversation). Switching branches replaces the memory
/// document for the conversation.
#[utoipa::path(
    post,
    path = "/api/v1/conversations/{conversation_id}/branches/head",
    tag = "chat",
    params(
        ("conversation_id" = Uuid, Path, description = "Conversation id"),
    ),
    request_body = BranchHeadUpdateRequest,
    responses(
        (status = 204, description = "Branch head updated"),
        (status = 400, description = "message_id not found in this conversation", body = ErrorBody),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Conversation not found", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn update_branch_head(
    Path(conversation_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<BranchHeadUpdateRequest>,
) -> Result<StatusCode, ApiError> {
    let pool = db_pool(&state)?;
    let mut tx = pool.begin().await?;
    let conversation = lock_owned_conversation(&mut tx, conversation_id, user.id)
        .await?
        .ok_or_else(|| ApiError::not_found("Conversation not found"))?;
    let next_head_parent_id = if let Some(message_id) = body.message_id {
        ensure_message_belongs(&mut tx, conversation_id, message_id).await?;
        sqlx::query_scalar::<_, Option<Uuid>>(
            "SELECT parent_id FROM chat_messages WHERE id = $1 AND conversation_id = $2 AND deleted_at IS NULL",
        )
        .bind(message_id)
        .bind(conversation_id)
        .fetch_one(tx.as_mut())
        .await?
    } else {
        None
    };
    let replace_memory = branch_head_requires_memory_replace(
        conversation.active_message_id,
        body.message_id,
        next_head_parent_id,
    );
    sqlx::query(
        "UPDATE conversations SET active_message_id = $2, updated_at = NOW() WHERE id = $1",
    )
    .bind(conversation_id)
    .bind(body.message_id)
    .execute(tx.as_mut())
    .await?;
    tx.commit().await?;
    if replace_memory {
        super::conversations::replace_hindsight_conversation_document(
            &state,
            pool,
            user.id,
            conversation_id,
        )
        .await?;
    }
    Ok(StatusCode::NO_CONTENT)
}

/// Starts an assistant generation run.
///
/// The response is an SSE stream (`text/event-stream`) of framed events; the
/// event catalog and frame format are documented in
/// `docs/backend-rust/openapi-mvp.md`. Replays of a completed run with the
/// same `Idempotency-Key` return the stored frame transcript.
#[utoipa::path(
    post,
    path = "/api/v1/conversations/{conversation_id}/runs",
    tag = "chat",
    params(
        ("conversation_id" = Uuid, Path, description = "Conversation id"),
        ("Idempotency-Key" = String, Header, description = "Idempotency key scoped to the run; replays return the stored SSE transcript for 24h"),
    ),
    request_body = RunCreateRequest,
    responses(
        (status = 200, description = "SSE stream of assistant generation events (`id:`/`event:`/`data:` frames, protocol_version 1); see docs/backend-rust/openapi-mvp.md", content_type = "text/event-stream"),
        (status = 400, description = "Missing or invalid Idempotency-Key", body = ErrorBody),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Conversation not found", body = ErrorBody),
        (status = 409, description = "Run parent_id conflicts with the active branch, or idempotency replay conflict", body = ErrorBody),
        (status = 422, description = "Validation failed", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn create_run(
    Path(conversation_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
    headers: HeaderMap,
    Json(body): Json<RunCreateRequest>,
) -> Result<Response, ApiError> {
    validate_run_request(&body)?;
    let pool = db_pool(&state)?;
    let idempotency_key = required_key(&headers)?;
    let request_hash = request_hash(&body)?;
    let operation = format!("conversation.run:{conversation_id}");
    let mut journal = PgRunJournal::acquire(
        pool,
        RunIdentity {
            user_id: user.id,
            conversation_id,
            user_message_id: body.user_message_id,
            assistant_message_id: body.assistant_message_id,
            operation: operation.clone(),
            key: idempotency_key.clone(),
        },
    )
    .await?;
    let references = message_asset_references(&body.parts)?;
    let parts = serde_json::to_value(&body.parts)
        .map_err(|err| ApiError::unprocessable(format!("Invalid message parts: {err}")))?;
    let mut tx = pool.begin().await?;
    match claim_run(
        &mut tx,
        user.id,
        &operation,
        &idempotency_key,
        &request_hash,
    )
    .await?
    {
        RunClaim::New => {}
        RunClaim::InProgress => {
            tx.commit().await?;
            let frames = journal.recover_interrupted().await?;
            return Ok(super::conversations::assistant_stream_response_with_status(
                StatusCode::OK,
                frames,
            ));
        }
        RunClaim::Replay { status, body } => {
            tx.commit().await?;
            let stored: StoredRunResponse = serde_json::from_value(body)
                .map_err(|_| ApiError::internal("Stored run idempotent response is invalid"))?;
            return Ok(super::conversations::assistant_stream_response_with_status(
                status,
                stored.frames,
            ));
        }
    }
    let conversation = lock_owned_conversation(&mut tx, conversation_id, user.id)
        .await?
        .ok_or_else(|| ApiError::not_found("Conversation not found"))?;
    let assistant_exists: bool =
        sqlx::query_scalar("SELECT EXISTS(SELECT 1 FROM chat_messages WHERE id = $1)")
            .bind(body.assistant_message_id)
            .fetch_one(tx.as_mut())
            .await?;
    if assistant_exists {
        return Err(ApiError::with_code(
            StatusCode::CONFLICT,
            "run_message_already_exists",
            "Assistant message already exists; reconcile message history before starting another run",
        ));
    }
    if let Some(parent_id) = body.parent_id {
        ensure_message_belongs(&mut tx, conversation_id, parent_id).await?;
    }
    validate_asset_ownership(&mut tx, user.id, &references).await?;
    let existing = sqlx::query_as::<_, StoredMessageRow>(
        "SELECT id, conversation_id, parent_id, role, parts, metadata, status, format_version, created_at, updated_at FROM chat_messages WHERE id = $1 FOR UPDATE",
    )
    .bind(body.user_message_id)
    .fetch_optional(tx.as_mut())
    .await?;
    let user_message_exists = existing.is_some();
    if let Some(existing) = &existing
        && (existing.conversation_id != conversation_id
            || existing.parent_id != body.parent_id
            || existing.role != "user")
    {
        return Err(ApiError::conflict(
            "User message ID conflicts with an existing message",
        ));
    }
    let active_head = if conversation.active_message_id != body.parent_id {
        if let Some(active_message_id) = conversation.active_message_id {
            sqlx::query_as::<_, (Option<Uuid>, String)>(
                "SELECT parent_id, role FROM chat_messages WHERE id = $1 AND conversation_id = $2 AND deleted_at IS NULL",
            )
            .bind(active_message_id)
            .bind(conversation_id)
            .fetch_optional(tx.as_mut())
            .await?
        } else {
            None
        }
    } else {
        None
    };
    if !run_head_is_compatible(
        conversation.active_message_id,
        body.parent_id,
        body.user_message_id,
        user_message_exists,
        active_head
            .as_ref()
            .map(|(parent_id, role)| (*parent_id, role.as_str())),
    ) {
        return Err(ApiError::conflict(
            "Run parent_id is no longer compatible with the active conversation branch",
        ));
    }
    let has_prior_branch_content = sqlx::query_scalar::<_, bool>(
        "SELECT EXISTS(
            SELECT 1
            FROM chat_messages message
            WHERE message.conversation_id = $1
              AND message.id <> $2
              AND (
                (message.role = 'user' AND message.parent_id IS NOT DISTINCT FROM $3)
                OR (message.role = 'assistant' AND message.parent_id = $2)
              )
        )",
    )
    .bind(conversation_id)
    .bind(body.user_message_id)
    .bind(body.parent_id)
    .fetch_one(tx.as_mut())
    .await?;
    let replace_memory = run_requires_memory_replace(
        conversation.active_message_id,
        body.parent_id,
        body.user_message_id,
        has_prior_branch_content,
    );
    if existing.is_some() {
        sqlx::query(
            "UPDATE chat_messages SET parts = $2, metadata = '{}'::jsonb, status = 'complete', format_version = $3, deleted_at = NULL, updated_at = NOW() WHERE id = $1",
        )
        .bind(body.user_message_id)
        .bind(&parts)
        .bind(MESSAGE_FORMAT_VERSION)
        .execute(tx.as_mut())
        .await?;
    } else {
        sqlx::query(
            "INSERT INTO chat_messages (id, conversation_id, parent_id, role, parts, metadata, status, format_version, created_at, updated_at) VALUES ($1, $2, $3, 'user', $4, '{}'::jsonb, 'complete', $5, NOW(), NOW())",
        )
        .bind(body.user_message_id)
        .bind(conversation_id)
        .bind(body.parent_id)
        .bind(&parts)
        .bind(MESSAGE_FORMAT_VERSION)
        .execute(tx.as_mut())
        .await?;
    }
    replace_asset_references(&mut tx, body.user_message_id, &references).await?;
    sqlx::query(
        "UPDATE conversations SET active_message_id = $2, updated_at = NOW() WHERE id = $1",
    )
    .bind(conversation_id)
    .bind(body.user_message_id)
    .execute(tx.as_mut())
    .await?;
    journal.initialize(&mut tx).await?;
    tx.commit().await?;

    match super::conversations::run_structured_chat(
        &state,
        pool,
        super::conversations::RunStructuredChatRequest {
            user_id: user.id,
            conversation_id,
            user_message_id: body.user_message_id,
            assistant_message_id: body.assistant_message_id,
            replace_memory_document: replace_memory,
            journal: Box::new(journal),
        },
    )
    .await
    {
        Ok(response) => Ok(response),
        Err(error) => {
            let mut abandon_tx = pool.begin().await?;
            abandon_idempotency(&mut abandon_tx, user.id, &operation, &idempotency_key).await?;
            abandon_tx.commit().await?;
            Err(error)
        }
    }
}

/// Replaces a message's parts (and optionally metadata) in place.
///
/// Works for both `user` and `assistant` messages: supports in-place text
/// correction without triggering regeneration (when `metadata` is omitted,
/// existing fields such as `bookmarked` are preserved), as well as
/// "edit and regenerate" when followed by a run with the same `user_message_id`.
#[utoipa::path(
    patch,
    path = "/api/v1/conversations/{conversation_id}/messages/{message_id}",
    tag = "chat",
    params(
        ("conversation_id" = Uuid, Path, description = "Conversation id"),
        ("message_id" = Uuid, Path, description = "Message id"),
    ),
    request_body = MessagePartsPatchRequest,
    responses(
        (status = 200, description = "Message parts replaced", body = StoredMessageResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Conversation or message not found", body = ErrorBody),
        (status = 422, description = "Validation failed (invalid parts or metadata)", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn edit_message(
    Path((conversation_id, message_id)): Path<(Uuid, Uuid)>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<MessagePartsPatchRequest>,
) -> Result<Json<StoredMessageResponse>, ApiError> {
    validate_patch(&body)?;
    let pool = db_pool(&state)?;
    let references = message_asset_references(&body.parts)?;
    let parts = serde_json::to_value(&body.parts)
        .map_err(|err| ApiError::unprocessable(format!("Invalid message parts: {err}")))?;
    let mut tx = pool.begin().await?;
    lock_owned_conversation(&mut tx, conversation_id, user.id)
        .await?
        .ok_or_else(|| ApiError::not_found("Conversation not found"))?;
    validate_asset_ownership(&mut tx, user.id, &references).await?;
    let result = sqlx::query(
        "UPDATE chat_messages SET parts = $3, metadata = COALESCE($4, metadata), updated_at = NOW() WHERE id = $1 AND conversation_id = $2 AND deleted_at IS NULL",
    )
    .bind(message_id)
    .bind(conversation_id)
    .bind(&parts)
    .bind(&body.metadata)
    .execute(tx.as_mut())
    .await?;
    if result.rows_affected() == 0 {
        return Err(ApiError::not_found("Message not found"));
    }
    replace_asset_references(&mut tx, message_id, &references).await?;
    let row = sqlx::query_as::<_, StoredMessageRow>(
        "SELECT id, conversation_id, parent_id, role, parts, metadata, status, format_version, created_at, updated_at FROM chat_messages WHERE id = $1",
    )
    .bind(message_id)
    .fetch_one(tx.as_mut())
    .await?;
    tx.commit().await?;
    super::conversations::replace_hindsight_conversation_document(
        &state,
        pool,
        user.id,
        conversation_id,
    )
    .await?;
    Ok(Json(response_from_row(row)?))
}

/// Soft-deletes a single message; its live children are re-parented to the
/// deleted message's parent, and the branch head moves up if it pointed here.
#[utoipa::path(
    delete,
    path = "/api/v1/conversations/{conversation_id}/messages/{message_id}",
    tag = "chat",
    params(
        ("conversation_id" = Uuid, Path, description = "Conversation id"),
        ("message_id" = Uuid, Path, description = "Message id"),
    ),
    responses(
        (status = 204, description = "Message deleted"),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Conversation or message not found", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn delete_message(
    Path((conversation_id, message_id)): Path<(Uuid, Uuid)>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<StatusCode, ApiError> {
    let pool = db_pool(&state)?;
    let mut tx = pool.begin().await?;
    let conversation = lock_owned_conversation(&mut tx, conversation_id, user.id)
        .await?
        .ok_or_else(|| ApiError::not_found("Conversation not found"))?;
    let parent_id = sqlx::query_scalar::<_, Option<Uuid>>(
        "SELECT parent_id FROM chat_messages WHERE id = $1 AND conversation_id = $2 AND deleted_at IS NULL FOR UPDATE",
    )
    .bind(message_id)
    .bind(conversation_id)
    .fetch_optional(tx.as_mut())
    .await?
    .ok_or_else(|| ApiError::not_found("Message not found"))?;
    sqlx::query(
        "UPDATE chat_messages SET parent_id = $3, updated_at = NOW() WHERE conversation_id = $1 AND parent_id = $2 AND deleted_at IS NULL",
    )
    .bind(conversation_id)
    .bind(message_id)
    .bind(parent_id)
    .execute(tx.as_mut())
    .await?;
    sqlx::query("UPDATE chat_messages SET deleted_at = NOW(), updated_at = NOW() WHERE id = $1")
        .bind(message_id)
        .execute(tx.as_mut())
        .await?;
    if conversation.active_message_id == Some(message_id) {
        sqlx::query(
            "UPDATE conversations SET active_message_id = $2, updated_at = NOW() WHERE id = $1",
        )
        .bind(conversation_id)
        .bind(parent_id)
        .execute(tx.as_mut())
        .await?;
    }
    tx.commit().await?;
    super::conversations::replace_hindsight_conversation_document(
        &state,
        pool,
        user.id,
        conversation_id,
    )
    .await?;
    Ok(StatusCode::NO_CONTENT)
}

/// Soft-deletes a message and its entire descendant subtree, then moves the
/// branch head to the message's parent.
#[utoipa::path(
    post,
    path = "/api/v1/conversations/{conversation_id}/messages/delete-from",
    tag = "chat",
    params(
        ("conversation_id" = Uuid, Path, description = "Conversation id"),
    ),
    request_body = DeleteFromRequest,
    responses(
        (status = 200, description = "Messages deleted", body = DeleteFromResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Conversation or message not found", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn delete_messages_from(
    Path(conversation_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<DeleteFromRequest>,
) -> Result<Json<DeleteFromResponse>, ApiError> {
    let pool = db_pool(&state)?;
    let mut tx = pool.begin().await?;
    let _conversation = lock_owned_conversation(&mut tx, conversation_id, user.id)
        .await?
        .ok_or_else(|| ApiError::not_found("Conversation not found"))?;
    let parent_id = sqlx::query_scalar::<_, Option<Uuid>>(
        "SELECT parent_id FROM chat_messages WHERE id = $1 AND conversation_id = $2 AND deleted_at IS NULL FOR UPDATE",
    )
    .bind(body.message_id)
    .bind(conversation_id)
    .fetch_optional(tx.as_mut())
    .await?
    .ok_or_else(|| ApiError::not_found("Message not found"))?;
    let deleted_ids = sqlx::query_scalar::<_, Uuid>(
        "WITH RECURSIVE deleted_tree AS (SELECT id FROM chat_messages WHERE id = $1 AND conversation_id = $2 AND deleted_at IS NULL UNION ALL SELECT child.id FROM chat_messages child JOIN deleted_tree parent ON child.parent_id = parent.id WHERE child.conversation_id = $2 AND child.deleted_at IS NULL) SELECT id FROM deleted_tree",
    )
    .bind(body.message_id)
    .bind(conversation_id)
    .fetch_all(tx.as_mut())
    .await?;
    let result = sqlx::query(
        "UPDATE chat_messages SET deleted_at = NOW(), updated_at = NOW() WHERE id = ANY($1)",
    )
    .bind(&deleted_ids)
    .execute(tx.as_mut())
    .await?;
    sqlx::query(
        "UPDATE conversations SET active_message_id = $2, updated_at = NOW() WHERE id = $1",
    )
    .bind(conversation_id)
    .bind(parent_id)
    .execute(tx.as_mut())
    .await?;
    tx.commit().await?;
    super::conversations::replace_hindsight_conversation_document(
        &state,
        pool,
        user.id,
        conversation_id,
    )
    .await?;
    Ok(Json(DeleteFromResponse {
        deleted_count: result.rows_affected(),
    }))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn history_order_defaults_to_asc_and_parses_desc() {
        let empty: MessageHistoryQuery =
            serde_json::from_str("{}").expect("empty query must deserialize");
        assert_eq!(empty.order.unwrap_or_default(), MessageHistoryOrder::Asc);

        let desc: MessageHistoryQuery = serde_json::from_value(serde_json::json!({
            "cursor": null,
            "limit": 30,
            "order": "desc"
        }))
        .expect("desc query must deserialize");
        assert_eq!(desc.order, Some(MessageHistoryOrder::Desc));

        let invalid = serde_json::from_value::<MessageHistoryQuery>(serde_json::json!({
            "order": "sideways"
        }));
        assert!(invalid.is_err());
    }

    #[test]
    fn history_order_maps_to_keyset_and_sort_fragments() {
        assert_eq!(MessageHistoryOrder::Asc.keyset_operator(), ">");
        assert_eq!(
            MessageHistoryOrder::Asc.order_clause(),
            " ORDER BY created_at ASC, id ASC"
        );
        assert_eq!(MessageHistoryOrder::Desc.keyset_operator(), "<");
        assert_eq!(
            MessageHistoryOrder::Desc.order_clause(),
            " ORDER BY created_at DESC, id DESC"
        );
    }

    #[test]
    fn list_messages_handler_wires_order_into_keyset_and_sort() {
        let source = include_str!("structured_messages.rs");
        let handler_start = source
            .find("pub async fn list_messages")
            .expect("list_messages handler must exist");
        let handler_end = source[handler_start..]
            .find("pub async fn upsert_message")
            .map(|offset| handler_start + offset)
            .expect("upsert_message handler must follow list_messages");
        let handler = &source[handler_start..handler_end];
        assert!(handler.contains("let order = query.order.unwrap_or_default();"));
        assert!(handler.contains("order.keyset_operator()"));
        assert!(handler.contains("order.order_clause()"));
    }

    #[test]
    fn rejects_unknown_message_part_types() {
        let result = serde_json::from_value::<Vec<MessagePart>>(serde_json::json!([
            {"type": "data-unknown", "data": {}}
        ]));
        assert!(result.is_err());
    }

    #[test]
    fn extracts_image_file_and_sticker_asset_references_in_part_order() {
        let first = Uuid::new_v4();
        let second = Uuid::new_v4();
        let third = Uuid::new_v4();
        let parts = serde_json::from_value::<Vec<MessagePart>>(serde_json::json!([
            {"type": "image", "image": "/image", "provider_metadata": {"blackbox": {"media_asset_id": first}}},
            {"type": "text", "text": "hello"},
            {"type": "file", "data": "/file", "mime_type": "text/plain", "provider_metadata": {"blackbox": {"media_asset_id": second}}},
            {"type": "data-sticker", "data": {"media_asset_id": third}}
        ]))
        .expect("parts must deserialize");
        assert_eq!(
            message_asset_references(&parts).expect("references must validate"),
            vec![(0, first), (2, second), (3, third)]
        );
    }

    #[test]
    fn rejects_non_object_metadata_and_unknown_format_version() {
        let invalid_metadata = MessageUpsertRequest {
            parent_id: None,
            role: MessageRole::User,
            parts: vec![],
            metadata: Value::Null,
            status: MessageStatus::Complete,
            format_version: MESSAGE_FORMAT_VERSION,
        };
        assert_eq!(
            validate_payload(&invalid_metadata).unwrap_err().status,
            StatusCode::UNPROCESSABLE_ENTITY
        );
        let invalid_version = MessageUpsertRequest {
            metadata: empty_object(),
            format_version: 2,
            ..invalid_metadata
        };
        assert_eq!(
            validate_payload(&invalid_version).unwrap_err().status,
            StatusCode::UNPROCESSABLE_ENTITY
        );
    }

    #[test]
    fn run_contract_rejects_ambiguous_ids() {
        let user_message_id = Uuid::new_v4();
        let run = serde_json::from_value::<RunCreateRequest>(serde_json::json!({
            "parent_id": null,
            "user_message_id": user_message_id,
            "assistant_message_id": Uuid::new_v4(),
            "parts": [{"type": "text", "text": "hello"}]
        }))
        .expect("run request must deserialize");
        validate_run_request(&run).expect("run request must validate");

        let invalid = RunCreateRequest {
            assistant_message_id: user_message_id,
            ..run
        };
        assert_eq!(
            validate_run_request(&invalid).unwrap_err().status,
            StatusCode::UNPROCESSABLE_ENTITY
        );
    }

    #[test]
    fn run_head_accepts_new_sends_retries_and_assistant_sibling_regeneration() {
        let parent_id = Uuid::new_v4();
        let user_message_id = Uuid::new_v4();
        let assistant_message_id = Uuid::new_v4();

        assert!(run_head_is_compatible(
            Some(parent_id),
            Some(parent_id),
            user_message_id,
            false,
            None,
        ));
        assert!(run_head_is_compatible(
            Some(user_message_id),
            Some(parent_id),
            user_message_id,
            true,
            None,
        ));
        assert!(run_head_is_compatible(
            Some(assistant_message_id),
            Some(parent_id),
            user_message_id,
            true,
            Some((Some(user_message_id), "assistant")),
        ));
    }

    #[test]
    fn run_head_accepts_a_persisted_user_sibling_created_by_message_edit() {
        let requested_parent_id = Uuid::new_v4();
        let edited_user_message_id = Uuid::new_v4();
        let previous_user_sibling_id = Uuid::new_v4();

        assert!(run_head_is_compatible(
            Some(previous_user_sibling_id),
            Some(requested_parent_id),
            edited_user_message_id,
            true,
            Some((Some(requested_parent_id), "user")),
        ));
    }

    #[test]
    fn run_replaces_memory_only_when_generation_switches_the_active_branch() {
        let parent_id = Uuid::new_v4();
        let user_message_id = Uuid::new_v4();
        let previous_sibling_id = Uuid::new_v4();

        assert!(!run_requires_memory_replace(
            Some(parent_id),
            Some(parent_id),
            user_message_id,
            false,
        ));
        assert!(!run_requires_memory_replace(
            Some(user_message_id),
            Some(parent_id),
            user_message_id,
            false,
        ));
        assert!(run_requires_memory_replace(
            Some(previous_sibling_id),
            Some(parent_id),
            user_message_id,
            false,
        ));
        assert!(run_requires_memory_replace(
            Some(user_message_id),
            Some(parent_id),
            user_message_id,
            true,
        ));
    }

    #[test]
    fn run_head_rejects_unrelated_or_unpersisted_branches() {
        let requested_parent_id = Uuid::new_v4();
        let user_message_id = Uuid::new_v4();
        let unrelated_head_id = Uuid::new_v4();

        assert!(!run_head_is_compatible(
            Some(unrelated_head_id),
            Some(requested_parent_id),
            user_message_id,
            false,
            None,
        ));
        assert!(!run_head_is_compatible(
            Some(unrelated_head_id),
            Some(requested_parent_id),
            user_message_id,
            true,
            Some((Some(Uuid::new_v4()), "assistant")),
        ));
        assert!(!run_head_is_compatible(
            Some(unrelated_head_id),
            Some(requested_parent_id),
            user_message_id,
            true,
            Some((Some(user_message_id), "user")),
        ));
    }

    #[test]
    fn message_upsert_replaces_memory_only_when_existing_content_changes() {
        let original = serde_json::json!([{"type": "text", "text": "hello"}]);
        let with_runtime_data = serde_json::json!([
            {"type": "text", "text": "hello"},
            {"type": "data-memory-retain", "data": {"status": "completed"}}
        ]);
        let edited = serde_json::json!([{"type": "text", "text": "updated"}]);

        assert!(!message_upsert_requires_memory_replace(None, &original));
        assert!(!message_upsert_requires_memory_replace(
            Some(&original),
            &original,
        ));
        assert!(!message_upsert_requires_memory_replace(
            Some(&original),
            &with_runtime_data,
        ));
        assert!(message_upsert_requires_memory_replace(
            Some(&original),
            &edited,
        ));
    }

    #[test]
    fn linear_branch_progress_does_not_replace_memory_document() {
        let current_head = Uuid::new_v4();
        let child = Uuid::new_v4();

        assert!(!branch_head_requires_memory_replace(
            Some(current_head),
            Some(child),
            Some(current_head),
        ));
        assert!(!branch_head_requires_memory_replace(
            None,
            Some(child),
            None,
        ));
        assert!(!branch_head_requires_memory_replace(
            Some(current_head),
            Some(current_head),
            None,
        ));
    }

    #[test]
    fn branch_switch_or_clear_replaces_memory_document() {
        let current_head = Uuid::new_v4();
        let sibling = Uuid::new_v4();

        assert!(branch_head_requires_memory_replace(
            Some(current_head),
            Some(sibling),
            Some(Uuid::new_v4()),
        ));
        assert!(branch_head_requires_memory_replace(
            Some(current_head),
            None,
            None,
        ));
    }

    #[test]
    fn single_message_delete_reparents_live_children_before_soft_delete() {
        let source = include_str!("structured_messages.rs");
        let reparent = source
            .find("UPDATE chat_messages SET parent_id = $3")
            .expect("delete handler must reparent direct children");
        let soft_delete = source
            .find("UPDATE chat_messages SET deleted_at = NOW()")
            .expect("delete handler must soft delete the selected message");
        assert!(reparent < soft_delete);
        assert!(source[reparent..soft_delete].contains("parent_id = $2"));
        assert!(source[reparent..soft_delete].contains("deleted_at IS NULL"));
    }
}
