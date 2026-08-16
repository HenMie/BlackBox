use axum::{
    Json,
    extract::{Path, Query, State},
    http::StatusCode,
};
use blackbox_provider_gateway::{
    EmbeddingRuntimeResolver, ExecutedEmbeddingRuntime, ExecutedTextRuntime, Pricing,
    SqlxEmbeddingRuntimeResolver, SqlxTextRuntimeResolver, TextRuntimeResolver,
    execute_embedding_runtime, execute_text_runtime, resolve_embedding_runtime_request,
    resolve_text_runtime_request,
};
use blackbox_runtime_kernel::TokenUsageLedgerWrite;
use chrono::{DateTime, Utc};
use pgvector::Vector;
use reqwest::Client;
use serde::{Deserialize, Serialize};
use sqlx::{PgPool, Row};
use std::collections::{HashMap, HashSet};
use uuid::Uuid;

use super::{error::ApiError, middleware::AuthUser};
use crate::app::AppState;

const DEFAULT_MOMENTS_LIMIT: i64 = 20;
const MAX_MOMENTS_LIMIT: i64 = 50;
const MOMENT_GENERATION_MAX_TOKENS: u32 = 512;
const MOMENT_GENERATION_TEMPERATURE: f64 = 0.9;
const MOMENT_AI_REPLY_MAX_TOKENS: u32 = 256;
const MOMENT_AI_REPLY_TEMPERATURE: f64 = 0.8;
const DEFAULT_MOMENT_PROMPT: &str = "你是一位AI角色，正在发一条朋友圈动态。\
根据以下记忆上下文，用第一人称写一条自然的朋友圈内容。\
内容应简短有趣（50-200字），可以包含情感、日常生活或想法。\
不要使用标题或格式标记。";
const DEFAULT_REPLY_PROMPT: &str = "你是一位AI角色，用户在你的朋友圈动态下发了评论。\
请用简短自然的语气回复这条评论（10-80字）。";
const MEMORY_CONTEXT_LIMIT: i64 = 6;
const MEMORY_CHUNK_MAX_CHARS: usize = 500;

#[derive(Debug, Deserialize)]
pub struct MomentsFeedQuery {
    pub character_id: Option<Uuid>,
    pub cursor: Option<String>,
    pub limit: Option<i64>,
}

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct MomentInteractionResponse {
    pub id: Uuid,
    pub moment_id: Uuid,
    pub user_id: Uuid,
    pub interaction_type: String,
    pub content: Option<String>,
    pub actor_type: String,
    pub created_at: DateTime<Utc>,
}

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct MomentMediaResponse {
    pub id: Uuid,
    pub media_asset_id: Uuid,
    pub display_order: i32,
}

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct MomentResponse {
    pub id: Uuid,
    pub user_id: Uuid,
    pub character_id: Uuid,
    pub content: String,
    pub trigger_type: String,
    pub published_at: DateTime<Utc>,
    pub created_at: DateTime<Utc>,
    pub media: Vec<MomentMediaResponse>,
    pub interactions: Vec<MomentInteractionResponse>,
    pub like_count: i64,
    pub comment_count: i64,
    pub user_liked: bool,
}

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct MomentFeedResponse {
    pub moments: Vec<MomentResponse>,
    pub next_cursor: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
struct MomentFeedCursor {
    published_at: DateTime<Utc>,
    id: Uuid,
}

#[derive(Debug, Deserialize)]
pub struct MomentCommentCreate {
    pub content: String,
}

#[derive(Debug, Deserialize)]
pub struct MomentGenerateRequest {
    pub character_id: Uuid,
    #[serde(default = "default_moment_trigger_type")]
    pub trigger_type: String,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct MomentAiReplyCloseoutRequest {
    pub character_id: Uuid,
    pub moment_id: Uuid,
    pub interaction_id: Uuid,
    pub moment_content: String,
    pub user_comment: String,
}

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct LikeMomentResponse {
    pub liked: bool,
}

#[derive(Debug, Clone)]
struct MomentRow {
    id: Uuid,
    user_id: Uuid,
    character_id: Uuid,
    content: String,
    trigger_type: String,
    published_at: DateTime<Utc>,
    created_at: DateTime<Utc>,
}

#[derive(Debug, Clone)]
struct MomentMediaRow {
    id: Uuid,
    moment_id: Uuid,
    media_asset_id: Uuid,
    display_order: i32,
}

#[derive(Debug, Clone)]
struct MomentInteractionRow {
    id: Uuid,
    moment_id: Uuid,
    user_id: Uuid,
    interaction_type: String,
    content: Option<String>,
    actor_type: String,
    created_at: DateTime<Utc>,
}

fn db_pool(state: &AppState) -> Result<&PgPool, ApiError> {
    state
        .db_pool
        .as_ref()
        .ok_or_else(|| ApiError::internal("database pool not configured"))
}

fn default_moment_trigger_type() -> String {
    "manual".to_string()
}

fn validate_moment_trigger_type(trigger_type: &str) -> Result<(), ApiError> {
    match trigger_type {
        "manual" | "random" | "event" => Ok(()),
        _ => Err(ApiError::unprocessable(
            "trigger_type must match ^(manual|random|event)$",
        )),
    }
}

fn validate_moments_limit(limit: i64) -> Result<(), ApiError> {
    if !(1..=MAX_MOMENTS_LIMIT).contains(&limit) {
        return Err(ApiError::unprocessable("limit must be between 1 and 50"));
    }
    Ok(())
}

fn parse_cursor(cursor: Option<&str>) -> Result<Option<MomentFeedCursor>, ApiError> {
    cursor
        .map(|value| {
            serde_json::from_str(value).map_err(|_| ApiError::bad_request("Invalid cursor format"))
        })
        .transpose()
}

fn serialize_cursor(cursor: &MomentFeedCursor) -> Result<String, ApiError> {
    serde_json::to_string(cursor)
        .map_err(|_| ApiError::internal("Failed to encode moments feed cursor"))
}

fn moment_row_from_pg(row: sqlx::postgres::PgRow) -> MomentRow {
    MomentRow {
        id: row.get("id"),
        user_id: row.get("user_id"),
        character_id: row.get("character_id"),
        content: row.get("content"),
        trigger_type: row.get("trigger_type"),
        published_at: row.get("published_at"),
        created_at: row.get("created_at"),
    }
}

fn media_row_from_pg(row: sqlx::postgres::PgRow) -> MomentMediaRow {
    MomentMediaRow {
        id: row.get("id"),
        moment_id: row.get("moment_id"),
        media_asset_id: row.get("media_asset_id"),
        display_order: row.get("display_order"),
    }
}

fn interaction_row_from_pg(row: sqlx::postgres::PgRow) -> MomentInteractionRow {
    MomentInteractionRow {
        id: row.get("id"),
        moment_id: row.get("moment_id"),
        user_id: row.get("user_id"),
        interaction_type: row.get("interaction_type"),
        content: row.get("content"),
        actor_type: row.get("actor_type"),
        created_at: row.get("created_at"),
    }
}

fn response_from_interaction(row: MomentInteractionRow) -> MomentInteractionResponse {
    MomentInteractionResponse {
        id: row.id,
        moment_id: row.moment_id,
        user_id: row.user_id,
        interaction_type: row.interaction_type,
        content: row.content,
        actor_type: row.actor_type,
        created_at: row.created_at,
    }
}

fn response_from_media(row: MomentMediaRow) -> MomentMediaResponse {
    MomentMediaResponse {
        id: row.id,
        media_asset_id: row.media_asset_id,
        display_order: row.display_order,
    }
}

fn character_moments_feed_after_cursor_query() -> &'static str {
    "SELECT id, user_id, character_id, content, trigger_type, published_at, created_at \
     FROM ai_moments \
     WHERE user_id = $1 AND character_id = $2 \
       AND (published_at < $3 OR (published_at = $3 AND id < $4)) \
     ORDER BY published_at DESC, id DESC LIMIT $5"
}

fn character_moments_feed_query() -> &'static str {
    "SELECT id, user_id, character_id, content, trigger_type, published_at, created_at \
     FROM ai_moments \
     WHERE user_id = $1 AND character_id = $2 \
     ORDER BY published_at DESC, id DESC LIMIT $3"
}

fn moments_feed_after_cursor_query() -> &'static str {
    "SELECT id, user_id, character_id, content, trigger_type, published_at, created_at \
     FROM ai_moments \
     WHERE user_id = $1 \
       AND (published_at < $2 OR (published_at = $2 AND id < $3)) \
     ORDER BY published_at DESC, id DESC LIMIT $4"
}

fn moments_feed_query() -> &'static str {
    "SELECT id, user_id, character_id, content, trigger_type, published_at, created_at \
     FROM ai_moments \
     WHERE user_id = $1 ORDER BY published_at DESC, id DESC LIMIT $2"
}

fn owned_moment_query() -> &'static str {
    "SELECT id FROM ai_moments WHERE id = $1 AND user_id = $2 LIMIT 1"
}

fn owned_character_moment_query() -> &'static str {
    "SELECT id FROM ai_moments \
     WHERE id = $1 AND user_id = $2 AND character_id = $3 LIMIT 1"
}

fn moment_interactions_query() -> &'static str {
    "SELECT id, moment_id, user_id, interaction_type, content, actor_type, created_at \
     FROM ai_moment_interactions WHERE moment_id = $1 ORDER BY created_at"
}

fn user_like_query() -> &'static str {
    "SELECT id FROM ai_moment_interactions \
     WHERE moment_id = $1 AND user_id = $2 AND interaction_type = 'like' AND actor_type = 'user' \
     LIMIT 1"
}

fn delete_like_query() -> &'static str {
    "DELETE FROM ai_moment_interactions WHERE id = $1"
}

fn insert_like_query() -> &'static str {
    "INSERT INTO ai_moment_interactions \
     (id, moment_id, user_id, interaction_type, actor_type) \
     VALUES ($1, $2, $3, 'like', 'user')"
}

fn insert_comment_query() -> &'static str {
    "INSERT INTO ai_moment_interactions \
     (id, moment_id, user_id, interaction_type, content, actor_type) \
     VALUES ($1, $2, $3, 'comment', $4, 'user') \
     RETURNING id, moment_id, user_id, interaction_type, content, actor_type, created_at"
}

fn source_user_comment_query() -> &'static str {
    "SELECT id FROM ai_moment_interactions \
     WHERE id = $1 AND moment_id = $2 AND user_id = $3 \
       AND interaction_type = 'comment' AND actor_type = 'user' \
     LIMIT 1"
}

fn insert_ai_reply_query() -> &'static str {
    "INSERT INTO ai_moment_interactions \
     (id, moment_id, user_id, interaction_type, content, actor_type) \
     VALUES ($1, $2, $3, 'comment', $4, 'ai') \
     ON CONFLICT (id) DO UPDATE SET content = ai_moment_interactions.content \
     RETURNING id, moment_id, user_id, interaction_type, content, actor_type, created_at"
}

fn ensure_character_owned_query() -> &'static str {
    "SELECT id FROM ai_characters WHERE id = $1 AND user_id = $2 LIMIT 1"
}

fn recent_memory_context_query() -> &'static str {
    "SELECT content FROM chat_memory_vectors \
     WHERE user_id = $1 AND character_id = $2 \
     ORDER BY created_at DESC LIMIT $3"
}

fn insert_moment_query() -> &'static str {
    "INSERT INTO ai_moments (id, user_id, character_id, content, trigger_type) \
     VALUES ($1, $2, $3, $4, $5) \
     RETURNING id, user_id, character_id, content, trigger_type, published_at, created_at"
}

fn validate_comment_content(content: &str) -> Result<(), ApiError> {
    let length = content.chars().count();
    if length == 0 {
        return Err(ApiError::unprocessable(
            "content must be at least 1 character",
        ));
    }
    if length > 2_000 {
        return Err(ApiError::unprocessable(
            "content must be at most 2000 characters",
        ));
    }
    Ok(())
}

fn normalize_cache_prompt_tokens(
    prompt_tokens: u32,
    cache_write_prompt_tokens: u32,
    cache_read_prompt_tokens: u32,
) -> (u32, u32) {
    if prompt_tokens == 0 {
        return (0, 0);
    }
    let normalized_write = cache_write_prompt_tokens.min(prompt_tokens);
    let remaining_prompt = prompt_tokens.saturating_sub(normalized_write);
    let normalized_read = cache_read_prompt_tokens.min(remaining_prompt);
    (normalized_write, normalized_read)
}

fn calculate_estimated_cost(
    prompt_tokens: u32,
    cache_write_prompt_tokens: u32,
    cache_read_prompt_tokens: u32,
    completion_tokens: u32,
    pricing: &Pricing,
) -> f64 {
    let (normalized_write, normalized_read) = normalize_cache_prompt_tokens(
        prompt_tokens,
        cache_write_prompt_tokens,
        cache_read_prompt_tokens,
    );
    let regular_prompt_tokens = prompt_tokens
        .saturating_sub(normalized_write)
        .saturating_sub(normalized_read);
    let prompt_cost = (f64::from(regular_prompt_tokens) * pricing.input_price_per_million
        + f64::from(normalized_write) * pricing.cache_write_input_price_per_million
        + f64::from(normalized_read) * pricing.cache_read_input_price_per_million)
        / 1_000_000.0;
    let completion_cost =
        (f64::from(completion_tokens) * pricing.output_price_per_million) / 1_000_000.0;
    prompt_cost + completion_cost
}

fn token_i32(value: u32, field: &str) -> Result<i32, ApiError> {
    i32::try_from(value).map_err(|_| ApiError::internal(format!("{field} is out of range")))
}

fn token_usage_from_text_execution(
    user_id: Uuid,
    execution: &ExecutedTextRuntime,
) -> TokenUsageLedgerWrite {
    let pricing = &execution.resolved.pricing;
    TokenUsageLedgerWrite {
        user_id,
        conversation_id: None,
        model_preset_id: pricing.model_preset_id,
        provider: execution.response.provider.to_string(),
        model: execution.response.model.clone(),
        task_type: "main_chat".to_string(),
        prompt_tokens: execution.response.prompt_tokens,
        cache_write_prompt_tokens: execution.response.cache_write_prompt_tokens,
        cache_read_prompt_tokens: execution.response.cache_read_prompt_tokens,
        completion_tokens: execution.response.completion_tokens,
        total_tokens: execution.response.total_tokens,
        estimated_cost: calculate_estimated_cost(
            execution.response.prompt_tokens,
            execution.response.cache_write_prompt_tokens,
            execution.response.cache_read_prompt_tokens,
            execution.response.completion_tokens,
            &pricing.pricing,
        ),
    }
}

fn token_usage_from_embedding_execution(
    user_id: Uuid,
    execution: &ExecutedEmbeddingRuntime,
) -> TokenUsageLedgerWrite {
    let pricing = &execution.resolved.pricing;
    TokenUsageLedgerWrite {
        user_id,
        conversation_id: None,
        model_preset_id: pricing.model_preset_id,
        provider: execution.response.provider.to_string(),
        model: execution.response.model.clone(),
        task_type: "embedding".to_string(),
        prompt_tokens: execution.response.prompt_tokens,
        cache_write_prompt_tokens: 0,
        cache_read_prompt_tokens: execution.response.cache_read_prompt_tokens,
        completion_tokens: 0,
        total_tokens: execution.response.total_tokens,
        estimated_cost: calculate_estimated_cost(
            execution.response.prompt_tokens,
            0,
            execution.response.cache_read_prompt_tokens,
            0,
            &pricing.pricing,
        ),
    }
}

async fn insert_token_usage(pool: &PgPool, usage: &TokenUsageLedgerWrite) -> Result<(), ApiError> {
    sqlx::query(
        "INSERT INTO token_usage_ledger \
         (id, user_id, conversation_id, model_preset_id, provider, model, task_type, \
          prompt_tokens, cache_write_prompt_tokens, cache_read_prompt_tokens, \
          completion_tokens, total_tokens, estimated_cost, has_split_cache_tokens) \
         VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, TRUE)",
    )
    .bind(Uuid::new_v4())
    .bind(usage.user_id)
    .bind(usage.conversation_id)
    .bind(usage.model_preset_id)
    .bind(&usage.provider)
    .bind(&usage.model)
    .bind(&usage.task_type)
    .bind(token_i32(usage.prompt_tokens, "prompt_tokens")?)
    .bind(token_i32(
        usage.cache_write_prompt_tokens,
        "cache_write_prompt_tokens",
    )?)
    .bind(token_i32(
        usage.cache_read_prompt_tokens,
        "cache_read_prompt_tokens",
    )?)
    .bind(token_i32(usage.completion_tokens, "completion_tokens")?)
    .bind(token_i32(usage.total_tokens, "total_tokens")?)
    .bind(usage.estimated_cost)
    .execute(pool)
    .await
    .map(|_| ())
    .map_err(|_| ApiError::internal("Failed to record token usage"))
}

fn build_memory_context_text(rows: Vec<sqlx::postgres::PgRow>) -> String {
    rows.into_iter()
        .map(|row| row.get::<String, _>("content"))
        .collect::<Vec<_>>()
        .join("\n")
}

fn build_moment_generation_prompt(memory_text: &str) -> String {
    let user_prompt = if memory_text.trim().is_empty() {
        "（没有特别的记忆记录，发一条日常的朋友圈）".to_string()
    } else {
        format!("记忆上下文：\n{memory_text}")
    };
    format!("系统：{DEFAULT_MOMENT_PROMPT}\n\n用户：{user_prompt}")
}

fn build_moment_ai_reply_prompt(moment_content: &str, user_comment: &str) -> String {
    format!(
        "系统：{DEFAULT_REPLY_PROMPT}\n\n用户：你的朋友圈内容：{moment_content}\n\n用户的评论：{user_comment}"
    )
}

fn deterministic_ai_reply_id(source_interaction_id: Uuid) -> Uuid {
    let mut bytes = *source_interaction_id.as_bytes();
    bytes[0] ^= 0xA1;
    bytes[1] ^= 0x1A;
    bytes[2] ^= 0x52;
    bytes[3] ^= 0xE5;
    bytes[6] = (bytes[6] & 0x0F) | 0x40;
    bytes[8] = (bytes[8] & 0x3F) | 0x80;
    Uuid::from_bytes(bytes)
}

fn split_text_for_memory(text: &str) -> Vec<String> {
    if text.chars().count() <= MEMORY_CHUNK_MAX_CHARS {
        return if text.trim().is_empty() {
            Vec::new()
        } else {
            vec![text.to_string()]
        };
    }
    let separated = text
        .replace('。', "。\n")
        .replace('！', "！\n")
        .replace('？', "？\n");
    let mut chunks = Vec::new();
    let mut current = String::new();
    for sentence in separated.split('\n').map(str::trim) {
        if sentence.is_empty() {
            continue;
        }
        if !current.is_empty()
            && current.chars().count() + sentence.chars().count() > MEMORY_CHUNK_MAX_CHARS
        {
            chunks.push(current);
            current = sentence.to_string();
        } else {
            current.push_str(sentence);
        }
    }
    if !current.is_empty() {
        chunks.push(current);
    }
    chunks
}

async fn ensure_character_owned(
    pool: &PgPool,
    character_id: Uuid,
    user_id: Uuid,
) -> Result<(), ApiError> {
    let exists = sqlx::query(ensure_character_owned_query())
        .bind(character_id)
        .bind(user_id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load character"))?
        .is_some();
    if !exists {
        return Err(ApiError::not_found("Character not found"));
    }
    Ok(())
}

async fn load_recent_memory_context(
    pool: &PgPool,
    user_id: Uuid,
    character_id: Uuid,
) -> Result<String, ApiError> {
    let rows = sqlx::query(recent_memory_context_query())
        .bind(user_id)
        .bind(character_id)
        .bind(MEMORY_CONTEXT_LIMIT)
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load memory context"))?;
    Ok(build_memory_context_text(rows))
}

async fn execute_main_chat_text_runtime(
    state: &AppState,
    pool: &PgPool,
    user_id: Uuid,
    prompt: &str,
) -> Result<ExecutedTextRuntime, ApiError> {
    execute_main_chat_text_runtime_with_options(
        state,
        pool,
        user_id,
        prompt,
        MOMENT_GENERATION_MAX_TOKENS,
        MOMENT_GENERATION_TEMPERATURE,
    )
    .await
}

async fn execute_main_chat_text_runtime_with_options(
    state: &AppState,
    pool: &PgPool,
    user_id: Uuid,
    prompt: &str,
    max_tokens: u32,
    temperature: f64,
) -> Result<ExecutedTextRuntime, ApiError> {
    let encryption_key = state
        .encryption_key_b64
        .as_deref()
        .ok_or_else(|| ApiError::internal("ENCRYPTION_KEY is not configured"))?;
    let runtime_request = SqlxTextRuntimeResolver::new(pool.clone())
        .resolve_for_user_task(user_id, "main_chat")
        .await
        .map_err(|_| ApiError::internal("Moment generation failed"))?;
    let resolved = resolve_text_runtime_request(
        runtime_request,
        encryption_key,
        state.openai_compat_litellm_enabled,
    )
    .map_err(|_| ApiError::internal("Moment generation failed"))?;
    execute_text_runtime(
        &Client::new(),
        resolved,
        prompt,
        max_tokens,
        temperature,
        None,
        false,
    )
    .await
    .map_err(|_| ApiError::internal("Moment generation failed"))
}

async fn validate_and_lock_embedding_dim(
    pool: &PgPool,
    character_id: Uuid,
    user_id: Uuid,
    embedding_dim: usize,
    embedding_model: &str,
) -> Result<(), ApiError> {
    let embedding_dim_i32 = i32::try_from(embedding_dim)
        .map_err(|_| ApiError::internal("embedding_dim exceeds i32 range"))?;
    let row = sqlx::query(
        "SELECT embedding_model, embedding_dim FROM ai_characters \
         WHERE id = $1 AND user_id = $2 LIMIT 1",
    )
    .bind(character_id)
    .bind(user_id)
    .fetch_optional(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load character embedding lock"))?
    .ok_or_else(|| ApiError::not_found("Character not found"))?;
    let current_model: Option<String> = row.get("embedding_model");
    let current_dim: i32 = row.get("embedding_dim");
    if current_model.is_none() {
        sqlx::query(
            "UPDATE ai_characters SET embedding_model = $1, embedding_dim = $2, updated_at = NOW() \
             WHERE id = $3 AND user_id = $4",
        )
        .bind(embedding_model)
        .bind(embedding_dim_i32)
        .bind(character_id)
        .bind(user_id)
        .execute(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to lock character embedding dim"))?;
        return Ok(());
    }
    if current_dim != embedding_dim_i32 {
        return Err(ApiError::unprocessable(format!(
            "Embedding dimension mismatch: character locked to {current_dim}, got {embedding_dim}"
        )));
    }
    Ok(())
}

async fn best_effort_vectorize_moment(
    state: &AppState,
    pool: &PgPool,
    user_id: Uuid,
    character_id: Uuid,
    moment_id: Uuid,
    content: &str,
) -> usize {
    let Some(encryption_key) = state.encryption_key_b64.as_deref() else {
        return 0;
    };
    let chunks = split_text_for_memory(content);
    if chunks.is_empty() {
        return 0;
    }
    let mut runtime_request = match SqlxEmbeddingRuntimeResolver::new(pool.clone())
        .resolve_for_user(user_id)
        .await
    {
        Ok(request) => request,
        Err(_) => return 0,
    };
    runtime_request.character_id = character_id;
    let resolved = match resolve_embedding_runtime_request(
        runtime_request,
        encryption_key,
        state.openai_compat_litellm_enabled,
    ) {
        Ok(resolved) => resolved,
        Err(_) => return 0,
    };

    let mut stored = 0;
    for chunk in chunks {
        let execution =
            match execute_embedding_runtime(&Client::new(), resolved.clone(), &chunk).await {
                Ok(execution) => execution,
                Err(_) => return stored,
            };
        if validate_and_lock_embedding_dim(
            pool,
            character_id,
            user_id,
            execution.response.vector.len(),
            &execution.response.model,
        )
        .await
        .is_err()
        {
            return stored;
        }
        if sqlx::query(
            "INSERT INTO chat_memory_vectors \
             (id, user_id, character_id, user_profile_id, content, embedding, source_type, chunk_metadata, source_message_ids) \
             VALUES ($1, $2, $3, NULL, $4, $5, 'moment', NULL, NULL)",
        )
        .bind(Uuid::new_v4())
        .bind(user_id)
        .bind(character_id)
        .bind(format!("[moment:{moment_id}] {chunk}"))
        .bind(Vector::from(execution.response.vector.clone()))
        .execute(pool)
        .await
        .is_ok()
        {
            let usage = token_usage_from_embedding_execution(user_id, &execution);
            let _ = insert_token_usage(pool, &usage).await;
            stored += 1;
        }
    }
    stored
}

fn enrich_moment_rows(
    moments: Vec<MomentRow>,
    media_rows: Vec<MomentMediaRow>,
    interaction_rows: Vec<MomentInteractionRow>,
    user_id: Uuid,
) -> Vec<MomentResponse> {
    let mut media_map: HashMap<Uuid, Vec<MomentMediaResponse>> = HashMap::new();
    for media in media_rows {
        media_map
            .entry(media.moment_id)
            .or_default()
            .push(response_from_media(media));
    }

    let mut interaction_map: HashMap<Uuid, Vec<MomentInteractionResponse>> = HashMap::new();
    let mut like_counts: HashMap<Uuid, i64> = HashMap::new();
    let mut comment_counts: HashMap<Uuid, i64> = HashMap::new();
    let mut user_likes: HashSet<Uuid> = HashSet::new();

    for interaction in interaction_rows {
        if interaction.interaction_type == "like" {
            *like_counts.entry(interaction.moment_id).or_default() += 1;
            if interaction.user_id == user_id && interaction.actor_type == "user" {
                user_likes.insert(interaction.moment_id);
            }
        } else if interaction.interaction_type == "comment" {
            *comment_counts.entry(interaction.moment_id).or_default() += 1;
        }
        interaction_map
            .entry(interaction.moment_id)
            .or_default()
            .push(response_from_interaction(interaction));
    }

    moments
        .into_iter()
        .map(|moment| MomentResponse {
            id: moment.id,
            user_id: moment.user_id,
            character_id: moment.character_id,
            content: moment.content,
            trigger_type: moment.trigger_type,
            published_at: moment.published_at,
            created_at: moment.created_at,
            media: media_map.remove(&moment.id).unwrap_or_default(),
            interactions: interaction_map.remove(&moment.id).unwrap_or_default(),
            like_count: *like_counts.get(&moment.id).unwrap_or(&0),
            comment_count: *comment_counts.get(&moment.id).unwrap_or(&0),
            user_liked: user_likes.contains(&moment.id),
        })
        .collect()
}

pub async fn generate_moment(
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<MomentGenerateRequest>,
) -> Result<Json<MomentResponse>, ApiError> {
    generate_moment_closeout(&state, &user, body)
        .await
        .map(Json)
}

pub async fn generate_moment_closeout(
    state: &AppState,
    user: &AuthUser,
    body: MomentGenerateRequest,
) -> Result<MomentResponse, ApiError> {
    validate_moment_trigger_type(&body.trigger_type)?;
    let pool = db_pool(state)?;
    ensure_character_owned(pool, body.character_id, user.id).await?;
    let memory_text = load_recent_memory_context(pool, user.id, body.character_id).await?;
    let prompt = build_moment_generation_prompt(&memory_text);
    let execution = execute_main_chat_text_runtime(state, pool, user.id, &prompt).await?;
    let usage = token_usage_from_text_execution(user.id, &execution);
    let _ = insert_token_usage(pool, &usage).await;

    let row = sqlx::query(insert_moment_query())
        .bind(Uuid::new_v4())
        .bind(user.id)
        .bind(body.character_id)
        .bind(execution.response.content.trim())
        .bind(body.trigger_type)
        .fetch_one(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to publish moment"))?;
    let moment = moment_row_from_pg(row);
    let _ = best_effort_vectorize_moment(
        state,
        pool,
        user.id,
        moment.character_id,
        moment.id,
        &moment.content,
    )
    .await;

    let media_rows = load_moment_media(pool, &[moment.id]).await?;
    let interaction_rows = load_moment_interactions(pool, &[moment.id]).await?;
    let mut enriched = enrich_moment_rows(vec![moment], media_rows, interaction_rows, user.id);
    enriched
        .pop()
        .ok_or_else(|| ApiError::internal("Failed to load generated moment"))
}

async fn get_owned_moment_exists(
    pool: &PgPool,
    moment_id: Uuid,
    user_id: Uuid,
) -> Result<(), ApiError> {
    let exists = sqlx::query(owned_moment_query())
        .bind(moment_id)
        .bind(user_id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load moment"))?
        .is_some();
    if !exists {
        return Err(ApiError::not_found("Ai Moment not found"));
    }
    Ok(())
}

async fn get_owned_character_moment_exists(
    pool: &PgPool,
    moment_id: Uuid,
    user_id: Uuid,
    character_id: Uuid,
) -> Result<(), ApiError> {
    let exists = sqlx::query(owned_character_moment_query())
        .bind(moment_id)
        .bind(user_id)
        .bind(character_id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load moment"))?
        .is_some();
    if !exists {
        return Err(ApiError::not_found("Ai Moment not found"));
    }
    Ok(())
}

async fn get_source_user_comment_exists(
    pool: &PgPool,
    interaction_id: Uuid,
    moment_id: Uuid,
    user_id: Uuid,
) -> Result<(), ApiError> {
    let exists = sqlx::query(source_user_comment_query())
        .bind(interaction_id)
        .bind(moment_id)
        .bind(user_id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load moment interaction"))?
        .is_some();
    if !exists {
        return Err(ApiError::not_found("Moment comment not found"));
    }
    Ok(())
}

pub async fn generate_moment_ai_reply_closeout(
    state: &AppState,
    user: &AuthUser,
    body: MomentAiReplyCloseoutRequest,
) -> Result<MomentInteractionResponse, ApiError> {
    validate_comment_content(&body.user_comment)?;
    if body.moment_content.trim().is_empty() {
        return Err(ApiError::unprocessable(
            "moment_content must be at least 1 character",
        ));
    }
    let pool = db_pool(state)?;
    ensure_character_owned(pool, body.character_id, user.id).await?;
    get_owned_character_moment_exists(pool, body.moment_id, user.id, body.character_id).await?;
    get_source_user_comment_exists(pool, body.interaction_id, body.moment_id, user.id).await?;

    let prompt = build_moment_ai_reply_prompt(&body.moment_content, &body.user_comment);
    let execution = execute_main_chat_text_runtime_with_options(
        state,
        pool,
        user.id,
        &prompt,
        MOMENT_AI_REPLY_MAX_TOKENS,
        MOMENT_AI_REPLY_TEMPERATURE,
    )
    .await?;
    let usage = token_usage_from_text_execution(user.id, &execution);
    let _ = insert_token_usage(pool, &usage).await;

    let row = sqlx::query(insert_ai_reply_query())
        .bind(deterministic_ai_reply_id(body.interaction_id))
        .bind(body.moment_id)
        .bind(user.id)
        .bind(execution.response.content.trim())
        .fetch_one(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to insert AI moment reply"))?;
    Ok(response_from_interaction(interaction_row_from_pg(row)))
}

async fn load_moment_media(
    pool: &PgPool,
    moment_ids: &[Uuid],
) -> Result<Vec<MomentMediaRow>, ApiError> {
    if moment_ids.is_empty() {
        return Ok(Vec::new());
    }
    let rows = sqlx::query(
        "SELECT id, moment_id, media_asset_id, display_order \
         FROM ai_moment_media WHERE moment_id = ANY($1) ORDER BY display_order",
    )
    .bind(moment_ids)
    .fetch_all(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load moment media"))?;
    Ok(rows.into_iter().map(media_row_from_pg).collect())
}

async fn load_moment_interactions(
    pool: &PgPool,
    moment_ids: &[Uuid],
) -> Result<Vec<MomentInteractionRow>, ApiError> {
    if moment_ids.is_empty() {
        return Ok(Vec::new());
    }
    let rows = sqlx::query(
        "SELECT id, moment_id, user_id, interaction_type, content, actor_type, created_at \
         FROM ai_moment_interactions WHERE moment_id = ANY($1) ORDER BY created_at",
    )
    .bind(moment_ids)
    .fetch_all(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load moment interactions"))?;
    Ok(rows.into_iter().map(interaction_row_from_pg).collect())
}

pub async fn get_moments_feed(
    Query(query): Query<MomentsFeedQuery>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<MomentFeedResponse>, ApiError> {
    let limit = query.limit.unwrap_or(DEFAULT_MOMENTS_LIMIT);
    validate_moments_limit(limit)?;
    let cursor = parse_cursor(query.cursor.as_deref())?;
    let pool = db_pool(&state)?;
    let fetch_limit = limit + 1;

    let rows = match (query.character_id, cursor) {
        (Some(character_id), Some(cursor)) => {
            sqlx::query(character_moments_feed_after_cursor_query())
                .bind(user.id)
                .bind(character_id)
                .bind(cursor.published_at)
                .bind(cursor.id)
                .bind(fetch_limit)
                .fetch_all(pool)
                .await
        }
        (Some(character_id), None) => {
            sqlx::query(character_moments_feed_query())
                .bind(user.id)
                .bind(character_id)
                .bind(fetch_limit)
                .fetch_all(pool)
                .await
        }
        (None, Some(cursor)) => {
            sqlx::query(moments_feed_after_cursor_query())
                .bind(user.id)
                .bind(cursor.published_at)
                .bind(cursor.id)
                .bind(fetch_limit)
                .fetch_all(pool)
                .await
        }
        (None, None) => {
            sqlx::query(moments_feed_query())
                .bind(user.id)
                .bind(fetch_limit)
                .fetch_all(pool)
                .await
        }
    }
    .map_err(|_| ApiError::internal("Failed to load moments feed"))?;

    let mut moments: Vec<MomentRow> = rows.into_iter().map(moment_row_from_pg).collect();
    let has_more = moments.len() as i64 > limit;
    if has_more {
        moments.truncate(limit as usize);
    }
    let moment_ids: Vec<Uuid> = moments.iter().map(|moment| moment.id).collect();
    let media_rows = load_moment_media(pool, &moment_ids).await?;
    let interaction_rows = load_moment_interactions(pool, &moment_ids).await?;
    let next_cursor = if has_more {
        moments
            .last()
            .map(|moment| {
                serialize_cursor(&MomentFeedCursor {
                    published_at: moment.published_at,
                    id: moment.id,
                })
            })
            .transpose()?
    } else {
        None
    };

    Ok(Json(MomentFeedResponse {
        moments: enrich_moment_rows(moments, media_rows, interaction_rows, user.id),
        next_cursor,
    }))
}

pub async fn list_interactions(
    Path(moment_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Vec<MomentInteractionResponse>>, ApiError> {
    let pool = db_pool(&state)?;
    get_owned_moment_exists(pool, moment_id, user.id).await?;
    let rows = sqlx::query(moment_interactions_query())
        .bind(moment_id)
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to list moment interactions"))?;
    Ok(Json(
        rows.into_iter()
            .map(interaction_row_from_pg)
            .map(response_from_interaction)
            .collect(),
    ))
}

pub async fn like_moment(
    Path(moment_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<(StatusCode, Json<LikeMomentResponse>), ApiError> {
    let pool = db_pool(&state)?;
    get_owned_moment_exists(pool, moment_id, user.id).await?;

    let existing_like = sqlx::query(user_like_query())
        .bind(moment_id)
        .bind(user.id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load moment like"))?;

    if let Some(row) = existing_like {
        let like_id: Uuid = row.get("id");
        sqlx::query(delete_like_query())
            .bind(like_id)
            .execute(pool)
            .await
            .map_err(|_| ApiError::internal("Failed to unlike moment"))?;
        return Ok((
            StatusCode::CREATED,
            Json(LikeMomentResponse { liked: false }),
        ));
    }

    sqlx::query(insert_like_query())
        .bind(Uuid::new_v4())
        .bind(moment_id)
        .bind(user.id)
        .execute(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to like moment"))?;
    Ok((
        StatusCode::CREATED,
        Json(LikeMomentResponse { liked: true }),
    ))
}

pub async fn comment_on_moment(
    Path(moment_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<MomentCommentCreate>,
) -> Result<(StatusCode, Json<MomentInteractionResponse>), ApiError> {
    validate_comment_content(&body.content)?;
    let pool = db_pool(&state)?;
    get_owned_moment_exists(pool, moment_id, user.id).await?;

    let row = sqlx::query(insert_comment_query())
        .bind(Uuid::new_v4())
        .bind(moment_id)
        .bind(user.id)
        .bind(body.content)
        .fetch_one(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to comment on moment"))?;

    Ok((
        StatusCode::CREATED,
        Json(response_from_interaction(interaction_row_from_pg(row))),
    ))
}

#[cfg(test)]
mod tests {
    use axum::{
        Json,
        extract::{Path, Query, State},
        http::StatusCode,
    };
    use chrono::{DateTime, Utc};
    use serde_json::json;
    use uuid::Uuid;

    use super::{
        DEFAULT_MOMENT_PROMPT, DEFAULT_REPLY_PROMPT, MOMENT_AI_REPLY_MAX_TOKENS,
        MOMENT_AI_REPLY_TEMPERATURE, MomentFeedCursor, MomentGenerateRequest, MomentInteractionRow,
        MomentMediaRow, MomentRow, MomentsFeedQuery, build_moment_ai_reply_prompt,
        build_moment_generation_prompt, character_moments_feed_after_cursor_query,
        character_moments_feed_query, comment_on_moment, delete_like_query,
        deterministic_ai_reply_id, enrich_moment_rows, ensure_character_owned_query,
        generate_moment, get_moments_feed, insert_ai_reply_query, insert_comment_query,
        insert_like_query, insert_moment_query, like_moment, list_interactions,
        moment_interactions_query, moments_feed_after_cursor_query, moments_feed_query,
        owned_character_moment_query, owned_moment_query, parse_cursor,
        recent_memory_context_query, serialize_cursor, source_user_comment_query,
        split_text_for_memory, user_like_query, validate_comment_content,
        validate_moment_trigger_type, validate_moments_limit,
    };
    use crate::{app::AppState, public_api::middleware::AuthUser};
    use blackbox_runtime_kernel::RuntimeMode;

    fn sample_user() -> AuthUser {
        AuthUser {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000001011").expect("uuid should parse"),
            email: "moments@example.com".to_string(),
            username: "moments".to_string(),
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

    fn sample_moment(id: &str) -> MomentRow {
        MomentRow {
            id: Uuid::parse_str(id).expect("uuid should parse"),
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000001011")
                .expect("uuid should parse"),
            character_id: Uuid::parse_str("00000000-0000-0000-0000-000000001012")
                .expect("uuid should parse"),
            content: "Had a wonderful walk today!".to_string(),
            trigger_type: "random".to_string(),
            published_at: ts("2026-02-09T12:00:00Z"),
            created_at: ts("2026-02-09T12:00:00Z"),
        }
    }

    #[test]
    fn moments_public_handler_prep_enriches_feed_like_python() {
        let moment = sample_moment("00000000-0000-0000-0000-000000001013");
        let moment_id = moment.id;
        let user_id = moment.user_id;
        let media_rows = vec![MomentMediaRow {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000001014").expect("uuid should parse"),
            moment_id,
            media_asset_id: Uuid::parse_str("00000000-0000-0000-0000-000000001015")
                .expect("uuid should parse"),
            display_order: 0,
        }];
        let interaction_rows = vec![
            MomentInteractionRow {
                id: Uuid::parse_str("00000000-0000-0000-0000-000000001016")
                    .expect("uuid should parse"),
                moment_id,
                user_id,
                interaction_type: "like".to_string(),
                content: None,
                actor_type: "user".to_string(),
                created_at: ts("2026-02-09T13:00:00Z"),
            },
            MomentInteractionRow {
                id: Uuid::parse_str("00000000-0000-0000-0000-000000001017")
                    .expect("uuid should parse"),
                moment_id,
                user_id,
                interaction_type: "comment".to_string(),
                content: Some("Nice!".to_string()),
                actor_type: "user".to_string(),
                created_at: ts("2026-02-09T14:00:00Z"),
            },
        ];

        let enriched = enrich_moment_rows(vec![moment], media_rows, interaction_rows, user_id);

        assert_eq!(enriched.len(), 1);
        assert_eq!(enriched[0].like_count, 1);
        assert_eq!(enriched[0].comment_count, 1);
        assert!(enriched[0].user_liked);
        assert_eq!(enriched[0].media.len(), 1);
        assert_eq!(enriched[0].interactions.len(), 2);
    }

    #[test]
    fn moments_public_handler_prep_rejects_invalid_cursor_like_python() {
        let err = parse_cursor(Some("not-a-date")).expect_err("bad cursor should fail");
        assert_eq!(err.status, StatusCode::BAD_REQUEST);
        assert_eq!(err.detail, "Invalid cursor format");
    }

    #[test]
    fn moments_public_handler_prep_round_trips_python_composite_cursor() {
        let id =
            Uuid::parse_str("00000000-0000-0000-0000-000000001013").expect("uuid should parse");
        let cursor = MomentFeedCursor {
            published_at: ts("2026-02-09T12:00:00Z"),
            id,
        };

        let encoded = serialize_cursor(&cursor).expect("cursor should serialize");
        let decoded = parse_cursor(Some(&encoded))
            .expect("cursor should parse")
            .expect("cursor should be present");

        assert_eq!(decoded, cursor);
        assert_eq!(
            parse_cursor(Some(
                r#"{"published_at":"2026-02-09T12:00:00+00:00","id":"00000000-0000-0000-0000-000000001013"}"#,
            ))
            .expect("Python cursor should parse"),
            Some(cursor),
        );
    }

    #[test]
    fn moments_public_handler_prep_rejects_legacy_or_extended_cursor() {
        for cursor in [
            "2026-02-09T12:00:00+00:00",
            r#"{"published_at":"2026-02-09T12:00:00","id":"00000000-0000-0000-0000-000000001013"}"#,
            r#"{"published_at":"2026-02-09T12:00:00Z","id":"00000000-0000-0000-0000-000000001013","extra":true}"#,
        ] {
            let err = parse_cursor(Some(cursor)).expect_err("invalid cursor should fail");
            assert_eq!(err.status, StatusCode::BAD_REQUEST);
            assert_eq!(err.detail, "Invalid cursor format");
        }
    }

    #[test]
    fn moments_feed_queries_use_composite_cursor_and_stable_ordering() {
        let cursor_queries = [
            character_moments_feed_after_cursor_query(),
            moments_feed_after_cursor_query(),
        ];
        for query in cursor_queries {
            assert!(query.contains("published_at <"));
            assert!(query.contains("published_at ="));
            assert!(query.contains("id <"));
            assert!(query.contains("ORDER BY published_at DESC, id DESC"));
        }

        for query in [character_moments_feed_query(), moments_feed_query()] {
            assert!(query.contains("ORDER BY published_at DESC, id DESC"));
        }
    }

    #[test]
    fn moments_public_handler_prep_rejects_bad_limit() {
        let err = validate_moments_limit(51).expect_err("bad limit should fail");
        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "limit must be between 1 and 50");
    }

    #[test]
    fn moments_public_handler_prep_keeps_read_and_write_query_shapes_scoped() {
        let joined = format!(
            "{} {} {} {} {} {}",
            owned_moment_query(),
            moment_interactions_query(),
            user_like_query(),
            delete_like_query(),
            insert_like_query(),
            insert_comment_query()
        );

        assert!(joined.contains("FROM ai_moments"));
        assert!(joined.contains("WHERE id = $1 AND user_id = $2"));
        assert!(joined.contains("FROM ai_moment_interactions"));
        assert!(joined.contains("WHERE moment_id = $1"));
        assert!(joined.contains("ORDER BY created_at"));
        assert!(joined.contains("interaction_type = 'like'"));
        assert!(joined.contains("actor_type = 'user'"));
        assert!(joined.contains("DELETE FROM ai_moment_interactions WHERE id = $1"));
        assert!(joined.contains("INSERT INTO ai_moment_interactions"));
        assert!(joined.contains("'comment'"));
        assert!(joined.contains("RETURNING id, moment_id, user_id"));
        assert!(!joined.contains("SELECT *"));
        assert!(!joined.contains("UPDATE"));
    }

    #[test]
    fn moments_public_handler_prep_validates_comment_content_like_python() {
        let empty = validate_comment_content("").expect_err("empty comment should fail");
        assert_eq!(empty.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(empty.detail, "content must be at least 1 character");

        let too_long =
            validate_comment_content(&"x".repeat(2_001)).expect_err("long comment should fail");
        assert_eq!(too_long.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(too_long.detail, "content must be at most 2000 characters");

        validate_comment_content(&"x".repeat(2_000)).expect("max length should pass");
    }

    #[test]
    fn moments_public_generation_validates_trigger_type_like_python_pattern() {
        validate_moment_trigger_type("manual").expect("manual should pass");
        validate_moment_trigger_type("random").expect("random should pass");
        validate_moment_trigger_type("event").expect("event should pass");

        let err = validate_moment_trigger_type("cron").expect_err("bad trigger should fail");
        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(
            err.detail,
            "trigger_type must match ^(manual|random|event)$"
        );
    }

    #[test]
    fn moments_public_generation_prompt_keeps_default_manual_memory_intent() {
        let empty_prompt = build_moment_generation_prompt("");
        assert!(empty_prompt.contains(DEFAULT_MOMENT_PROMPT));
        assert!(empty_prompt.contains("发一条日常的朋友圈"));

        let memory_prompt = build_moment_generation_prompt("用户今天去了海边。");
        assert!(memory_prompt.contains("记忆上下文"));
        assert!(memory_prompt.contains("用户今天去了海边。"));
    }

    #[test]
    fn moments_ai_reply_prompt_matches_python_reply_semantics() {
        let prompt = build_moment_ai_reply_prompt("今天在海边散步。", "听起来很开心！");

        assert!(DEFAULT_REPLY_PROMPT.contains("用户在你的朋友圈动态下发了评论"));
        assert!(prompt.contains("系统："));
        assert!(prompt.contains(DEFAULT_REPLY_PROMPT));
        assert!(prompt.contains("用户：你的朋友圈内容：今天在海边散步。"));
        assert!(prompt.contains("用户的评论：听起来很开心！"));
        assert_eq!(MOMENT_AI_REPLY_MAX_TOKENS, 256);
        assert_eq!(MOMENT_AI_REPLY_TEMPERATURE, 0.8);
    }

    #[test]
    fn moments_ai_reply_closeout_queries_bind_source_comment_and_ai_actor_insert() {
        let joined = [
            owned_character_moment_query(),
            source_user_comment_query(),
            insert_ai_reply_query(),
        ]
        .join("\n");

        assert!(joined.contains("ai_moments"));
        assert!(joined.contains("character_id = $3"));
        assert!(joined.contains("ai_moment_interactions"));
        assert!(joined.contains("interaction_type = 'comment' AND actor_type = 'user'"));
        assert!(joined.contains("VALUES ($1, $2, $3, 'comment', $4, 'ai')"));
        assert!(joined.contains("ON CONFLICT (id) DO UPDATE"));
        assert!(joined.contains("RETURNING id, moment_id, user_id"));
    }

    #[test]
    fn moments_ai_reply_idempotency_id_is_stable_and_distinct_from_source_comment() {
        let interaction_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000001099").expect("uuid should parse");
        let reply_id = deterministic_ai_reply_id(interaction_id);

        assert_eq!(reply_id, deterministic_ai_reply_id(interaction_id));
        assert_ne!(reply_id, interaction_id);
    }

    #[test]
    fn moments_public_generation_chunks_vector_content_like_python_sentence_splitter() {
        let chunks = split_text_for_memory(&format!(
            "{}。{}！{}",
            "甲".repeat(490),
            "乙".repeat(20),
            "丙"
        ));
        assert_eq!(chunks.len(), 2);
        assert!(chunks[0].contains('甲'));
        assert!(chunks[1].contains('乙'));
    }

    #[test]
    fn moments_public_generation_keeps_owned_write_runtime_query_shapes() {
        let joined = format!(
            "{} {} {}",
            ensure_character_owned_query(),
            recent_memory_context_query(),
            insert_moment_query(),
        );

        assert!(joined.contains("FROM ai_characters"));
        assert!(joined.contains("WHERE id = $1 AND user_id = $2"));
        assert!(joined.contains("FROM chat_memory_vectors"));
        assert!(joined.contains("ORDER BY created_at DESC"));
        assert!(joined.contains("INSERT INTO ai_moments"));
        assert!(joined.contains("RETURNING id, user_id, character_id"));
        assert!(!joined.contains("SELECT *"));
        assert!(!joined.contains("ai_moment_interactions"));
    }

    #[tokio::test]
    async fn get_moments_feed_invalid_cursor_fails_before_db_pool() {
        let err = get_moments_feed(
            Query(MomentsFeedQuery {
                character_id: None,
                cursor: Some("not-a-date".to_string()),
                limit: Some(20),
            }),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("bad cursor should fail before db pool is required");

        assert_eq!(err.status, StatusCode::BAD_REQUEST);
        assert_eq!(err.detail, "Invalid cursor format");
    }

    #[tokio::test]
    async fn get_moments_feed_valid_request_reaches_db_pool_boundary() {
        let err = get_moments_feed(
            Query(MomentsFeedQuery {
                character_id: None,
                cursor: None,
                limit: Some(20),
            }),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("valid request should reach db pool boundary while sidecar has no db pool");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn generate_moment_invalid_trigger_fails_before_db_pool() {
        let err = generate_moment(
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
            Json(MomentGenerateRequest {
                character_id: Uuid::parse_str("00000000-0000-0000-0000-000000001012")
                    .expect("uuid should parse"),
                trigger_type: "cron".to_string(),
            }),
        )
        .await
        .expect_err("invalid trigger should fail before db pool is required");

        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(
            err.detail,
            "trigger_type must match ^(manual|random|event)$"
        );
    }

    #[tokio::test]
    async fn generate_moment_valid_request_reaches_db_pool_boundary() {
        let err = generate_moment(
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
            Json(MomentGenerateRequest {
                character_id: Uuid::parse_str("00000000-0000-0000-0000-000000001012")
                    .expect("uuid should parse"),
                trigger_type: "manual".to_string(),
            }),
        )
        .await
        .expect_err("valid request should reach db pool boundary while sidecar has no db pool");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn list_interactions_valid_request_reaches_db_pool_boundary() {
        let err = list_interactions(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000001013").expect("uuid should parse"),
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
    async fn like_moment_valid_request_reaches_db_pool_boundary() {
        let err = like_moment(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000001013").expect("uuid should parse"),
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
    async fn comment_on_moment_invalid_content_fails_before_db_pool() {
        let err = comment_on_moment(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000001013").expect("uuid should parse"),
            ),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
            Json(super::MomentCommentCreate {
                content: String::new(),
            }),
        )
        .await
        .expect_err("invalid comment should fail before db pool is required");

        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "content must be at least 1 character");
    }

    #[tokio::test]
    async fn comment_on_moment_valid_request_reaches_db_pool_boundary() {
        let err = comment_on_moment(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000001013").expect("uuid should parse"),
            ),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
            Json(super::MomentCommentCreate {
                content: "Nice moment".to_string(),
            }),
        )
        .await
        .expect_err("valid request should reach db pool boundary while sidecar has no db pool");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }
}
