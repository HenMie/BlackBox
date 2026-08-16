use axum::{
    Json,
    extract::{Query, State},
};
use blackbox_provider_gateway::{
    EmbeddingRuntimeResolver, ExecutedEmbeddingRuntime, ExecutedTextRuntime, Pricing,
    SqlxEmbeddingRuntimeResolver, SqlxTextRuntimeResolver, TextRuntimeResolver,
    execute_embedding_runtime, execute_text_runtime, resolve_embedding_runtime_request,
    resolve_text_runtime_request,
};
use blackbox_runtime_kernel::TokenUsageLedgerWrite;
use chrono::{DateTime, Datelike, NaiveDate, Utc};
use pgvector::Vector;
use reqwest::Client;
use serde::{Deserialize, Serialize};
use sqlx::{PgPool, Row};
use uuid::Uuid;

use super::{error::ApiError, middleware::AuthUser};
use crate::app::AppState;
use crate::effective_active_message_queries::all_owned_conversation_effective_messages_cte;

const DIARY_GENERATION_MAX_TOKENS: u32 = 2048;
const DIARY_GENERATION_TEMPERATURE: f64 = 0.8;
const MEMORY_CONTEXT_LIMIT: i64 = 6;
const MEMORY_CHUNK_MAX_CHARS: usize = 500;
const DEFAULT_DIARY_PROMPT: &str = "你是一位AI角色，正在为你的用户写一篇私人日记。\
根据以下记忆上下文，用第一人称视角写一篇关于今天的日记。\
日记应该自然、温暖、包含情感细节，长度在200-500字之间。\
不要使用标题或格式标记，直接写日记内容。";

#[derive(Debug, Deserialize)]
pub struct DiaryByDateQuery {
    pub character_id: Uuid,
    #[serde(rename = "date")]
    pub entry_date: NaiveDate,
}

#[derive(Debug, Deserialize)]
pub struct DiaryListQuery {
    pub character_id: Uuid,
    #[serde(rename = "from")]
    pub from_date: NaiveDate,
    #[serde(rename = "to")]
    pub to_date: NaiveDate,
}

#[derive(Debug, Deserialize)]
pub struct DiaryDatesQuery {
    pub character_id: Uuid,
    pub year: i32,
    pub month: u32,
}

#[derive(Debug, Deserialize)]
pub struct DiaryGenerateRequest {
    pub character_id: Uuid,
    pub target_date: NaiveDate,
}

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct DiaryEntryResponse {
    pub id: Uuid,
    pub user_id: Uuid,
    pub character_id: Uuid,
    pub entry_date: NaiveDate,
    pub content: String,
    pub scope: String,
    pub created_at: DateTime<Utc>,
}

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct DiaryListResponse {
    pub entries: Vec<DiaryEntryResponse>,
    pub total: usize,
}

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct DiaryDateListResponse {
    pub dates: Vec<NaiveDate>,
}

#[derive(Debug, Clone)]
struct DiaryEntryRow {
    id: Uuid,
    user_id: Uuid,
    character_id: Uuid,
    entry_date: NaiveDate,
    content: String,
    scope: String,
    created_at: DateTime<Utc>,
}

fn db_pool(state: &AppState) -> Result<&PgPool, ApiError> {
    state
        .db_pool
        .as_ref()
        .ok_or_else(|| ApiError::internal("database pool not configured"))
}

fn validate_diary_list_range(from_date: NaiveDate, to_date: NaiveDate) -> Result<(), ApiError> {
    if from_date > to_date {
        return Err(ApiError::bad_request("'from' must be <= 'to'"));
    }
    Ok(())
}

fn validate_diary_month(year: i32, month: u32) -> Result<(), ApiError> {
    if !(1900..=2100).contains(&year) {
        return Err(ApiError::unprocessable(
            "year must be between 1900 and 2100",
        ));
    }
    if !(1..=12).contains(&month) {
        return Err(ApiError::unprocessable("month must be between 1 and 12"));
    }
    Ok(())
}

fn last_day_of_month(year: i32, month: u32) -> Result<u32, ApiError> {
    validate_diary_month(year, month)?;
    let (next_year, next_month) = if month == 12 {
        (year + 1, 1)
    } else {
        (year, month + 1)
    };
    let next_month_start = NaiveDate::from_ymd_opt(next_year, next_month, 1)
        .ok_or_else(|| ApiError::unprocessable("invalid year or month"))?;
    Ok(next_month_start
        .pred_opt()
        .ok_or_else(|| ApiError::unprocessable("invalid year or month"))?
        .day())
}

fn row_to_diary_entry(row: sqlx::postgres::PgRow) -> DiaryEntryRow {
    DiaryEntryRow {
        id: row.get("id"),
        user_id: row.get("user_id"),
        character_id: row.get("character_id"),
        entry_date: row.get("entry_date"),
        content: row.get("content"),
        scope: row.get("scope"),
        created_at: row.get("created_at"),
    }
}

fn response_from_entry(row: DiaryEntryRow) -> DiaryEntryResponse {
    DiaryEntryResponse {
        id: row.id,
        user_id: row.user_id,
        character_id: row.character_id,
        entry_date: row.entry_date,
        content: row.content,
        scope: row.scope,
        created_at: row.created_at,
    }
}

fn diary_entry_by_date_query() -> &'static str {
    "SELECT id, user_id, character_id, entry_date, content, scope, created_at \
     FROM ai_diary_entries \
     WHERE user_id = $1 AND character_id = $2 AND entry_date = $3 LIMIT 1"
}

fn diary_entries_range_query() -> &'static str {
    "SELECT id, user_id, character_id, entry_date, content, scope, created_at \
     FROM ai_diary_entries \
     WHERE user_id = $1 AND character_id = $2 AND entry_date >= $3 AND entry_date <= $4 \
     ORDER BY entry_date DESC"
}

fn diary_dates_query() -> &'static str {
    "SELECT entry_date FROM ai_diary_entries \
     WHERE user_id = $1 AND character_id = $2 AND entry_date >= $3 AND entry_date <= $4 \
     ORDER BY entry_date"
}

fn ensure_character_owned_query() -> &'static str {
    "SELECT id FROM ai_characters WHERE id = $1 AND user_id = $2 LIMIT 1"
}

fn diary_exists_query() -> &'static str {
    "SELECT id FROM ai_diary_entries \
     WHERE user_id = $1 AND character_id = $2 AND entry_date = $3 LIMIT 1"
}

fn diary_interactions_query() -> String {
    let effective_messages_cte = all_owned_conversation_effective_messages_cte();
    format!(
        "{effective_messages_cte}\
         SELECT EXISTS ( \
           SELECT 1 FROM messages \
           JOIN effective_active_messages active \
             ON messages.id = active.id \
            AND messages.conversation_id = active.conversation_id \
           WHERE messages.created_at >= (($3::date)::timestamp AT TIME ZONE COALESCE(NULLIF($4, ''), 'UTC')) \
             AND messages.created_at < ((($3::date + INTERVAL '1 day')::timestamp) AT TIME ZONE COALESCE(NULLIF($4, ''), 'UTC')) \
         ) AS has_interactions"
    )
}

fn recent_memory_context_query() -> &'static str {
    "SELECT content FROM chat_memory_vectors \
     WHERE user_id = $1 AND character_id = $2 \
     ORDER BY created_at DESC LIMIT $3"
}

fn insert_diary_entry_query() -> &'static str {
    "INSERT INTO ai_diary_entries (id, user_id, character_id, entry_date, content, scope) \
     VALUES ($1, $2, $3, $4, $5, 'diary') \
     RETURNING id, user_id, character_id, entry_date, content, scope, created_at"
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

fn build_diary_generation_prompt(target_date: NaiveDate, memory_text: &str) -> String {
    let user_prompt = if memory_text.trim().is_empty() {
        format!("日期：{target_date}\n\n（今天没有特别的记忆记录，写一篇平淡但温馨的日记）")
    } else {
        format!("日期：{target_date}\n\n记忆上下文：\n{memory_text}")
    };
    format!("系统：{DEFAULT_DIARY_PROMPT}\n\n用户：{user_prompt}")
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

async fn diary_exists(
    pool: &PgPool,
    user_id: Uuid,
    character_id: Uuid,
    entry_date: NaiveDate,
) -> Result<bool, ApiError> {
    sqlx::query(diary_exists_query())
        .bind(user_id)
        .bind(character_id)
        .bind(entry_date)
        .fetch_optional(pool)
        .await
        .map(|row| row.is_some())
        .map_err(|_| ApiError::internal("Failed to load diary entry"))
}

async fn has_diary_interactions(
    pool: &PgPool,
    user_id: Uuid,
    character_id: Uuid,
    target_date: NaiveDate,
    user_timezone: &str,
) -> Result<bool, ApiError> {
    let query = diary_interactions_query();
    let row = sqlx::query(&query)
        .bind(user_id)
        .bind(character_id)
        .bind(target_date)
        .bind(user_timezone)
        .fetch_one(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load diary interaction context"))?;
    Ok(row.get("has_interactions"))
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
    let encryption_key = state
        .encryption_key_b64
        .as_deref()
        .ok_or_else(|| ApiError::internal("ENCRYPTION_KEY is not configured"))?;
    let runtime_request = SqlxTextRuntimeResolver::new(pool.clone())
        .resolve_for_user_task(user_id, "main_chat")
        .await
        .map_err(|_| ApiError::internal("Diary generation failed"))?;
    let resolved = resolve_text_runtime_request(
        runtime_request,
        encryption_key,
        state.openai_compat_litellm_enabled,
    )
    .map_err(|_| ApiError::internal("Diary generation failed"))?;
    execute_text_runtime(
        &Client::new(),
        resolved,
        prompt,
        DIARY_GENERATION_MAX_TOKENS,
        DIARY_GENERATION_TEMPERATURE,
        None,
        false,
    )
    .await
    .map_err(|_| ApiError::internal("Diary generation failed"))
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

async fn best_effort_vectorize_diary(
    state: &AppState,
    pool: &PgPool,
    user_id: Uuid,
    character_id: Uuid,
    entry_date: NaiveDate,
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
             VALUES ($1, $2, $3, NULL, $4, $5, 'diary', NULL, NULL)",
        )
        .bind(Uuid::new_v4())
        .bind(user_id)
        .bind(character_id)
        .bind(format!("[diary:{entry_date}] {chunk}"))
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

pub async fn get_diary_by_date(
    Query(query): Query<DiaryByDateQuery>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<DiaryEntryResponse>, ApiError> {
    let pool = db_pool(&state)?;
    let row = sqlx::query(diary_entry_by_date_query())
        .bind(user.id)
        .bind(query.character_id)
        .bind(query.entry_date)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load diary entry"))?
        .ok_or_else(|| ApiError::not_found("No diary entry for this date"))?;

    Ok(Json(response_from_entry(row_to_diary_entry(row))))
}

pub async fn list_diary_entries(
    Query(query): Query<DiaryListQuery>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<DiaryListResponse>, ApiError> {
    validate_diary_list_range(query.from_date, query.to_date)?;
    let pool = db_pool(&state)?;
    let rows = sqlx::query(diary_entries_range_query())
        .bind(user.id)
        .bind(query.character_id)
        .bind(query.from_date)
        .bind(query.to_date)
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to list diary entries"))?;
    let entries: Vec<DiaryEntryResponse> = rows
        .into_iter()
        .map(row_to_diary_entry)
        .map(response_from_entry)
        .collect();
    Ok(Json(DiaryListResponse {
        total: entries.len(),
        entries,
    }))
}

pub async fn list_diary_dates(
    Query(query): Query<DiaryDatesQuery>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<DiaryDateListResponse>, ApiError> {
    let last_day = last_day_of_month(query.year, query.month)?;
    let first_day = NaiveDate::from_ymd_opt(query.year, query.month, 1)
        .ok_or_else(|| ApiError::unprocessable("invalid year or month"))?;
    let last_day = NaiveDate::from_ymd_opt(query.year, query.month, last_day)
        .ok_or_else(|| ApiError::unprocessable("invalid year or month"))?;
    let pool = db_pool(&state)?;
    let rows = sqlx::query(diary_dates_query())
        .bind(user.id)
        .bind(query.character_id)
        .bind(first_day)
        .bind(last_day)
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to list diary dates"))?;
    let dates = rows.into_iter().map(|row| row.get("entry_date")).collect();
    Ok(Json(DiaryDateListResponse { dates }))
}

pub async fn generate_diary(
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<DiaryGenerateRequest>,
) -> Result<Json<DiaryEntryResponse>, ApiError> {
    generate_diary_closeout(&state, &user, body).await.map(Json)
}

pub async fn generate_diary_closeout(
    state: &AppState,
    user: &AuthUser,
    body: DiaryGenerateRequest,
) -> Result<DiaryEntryResponse, ApiError> {
    let pool = db_pool(state)?;
    ensure_character_owned(pool, body.character_id, user.id).await?;
    if diary_exists(pool, user.id, body.character_id, body.target_date).await? {
        return Err(ApiError::conflict(
            "Diary generation skipped: already_exists",
        ));
    }
    if !has_diary_interactions(
        pool,
        user.id,
        body.character_id,
        body.target_date,
        &user.timezone,
    )
    .await?
    {
        return Err(ApiError::conflict(
            "Diary generation skipped: no_interactions",
        ));
    }
    let memory_text = load_recent_memory_context(pool, user.id, body.character_id).await?;
    let prompt = build_diary_generation_prompt(body.target_date, &memory_text);
    let execution = execute_main_chat_text_runtime(state, pool, user.id, &prompt).await?;
    let usage = token_usage_from_text_execution(user.id, &execution);
    let _ = insert_token_usage(pool, &usage).await;

    let row = sqlx::query(insert_diary_entry_query())
        .bind(Uuid::new_v4())
        .bind(user.id)
        .bind(body.character_id)
        .bind(body.target_date)
        .bind(execution.response.content.trim())
        .fetch_one(pool)
        .await
        .map_err(|err| {
            if matches!(err, sqlx::Error::Database(ref db_err) if db_err.is_unique_violation()) {
                ApiError::conflict("Diary generation skipped: already_exists")
            } else {
                ApiError::internal("Failed to create diary entry")
            }
        })?;
    let entry = response_from_entry(row_to_diary_entry(row));
    let _ = best_effort_vectorize_diary(
        state,
        pool,
        user.id,
        entry.character_id,
        entry.entry_date,
        &entry.content,
    )
    .await;
    Ok(entry)
}

#[cfg(test)]
mod tests {
    use axum::{
        Json,
        extract::{Query, State},
        http::StatusCode,
    };
    use chrono::{DateTime, NaiveDate, Utc};
    use serde_json::json;
    use uuid::Uuid;

    use super::{
        DEFAULT_DIARY_PROMPT, DiaryEntryRow, DiaryGenerateRequest, DiaryListQuery,
        build_diary_generation_prompt, diary_dates_query, diary_entries_range_query,
        diary_entry_by_date_query, diary_exists_query, diary_interactions_query,
        ensure_character_owned_query, generate_diary, get_diary_by_date, insert_diary_entry_query,
        last_day_of_month, list_diary_dates, list_diary_entries, recent_memory_context_query,
        response_from_entry, split_text_for_memory, validate_diary_list_range,
        validate_diary_month,
    };
    use crate::{app::AppState, public_api::middleware::AuthUser};
    use blackbox_runtime_kernel::RuntimeMode;

    fn sample_user() -> AuthUser {
        AuthUser {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000000911").expect("uuid should parse"),
            email: "diary@example.com".to_string(),
            username: "diary".to_string(),
            timezone: "Asia/Shanghai".to_string(),
            display_settings: json!({}),
            status: "active".to_string(),
            role: "user".to_string(),
            last_online_at: Some(Utc::now()),
        }
    }

    fn sample_entry(entry_date: NaiveDate) -> DiaryEntryRow {
        DiaryEntryRow {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000000912").expect("uuid should parse"),
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000911")
                .expect("uuid should parse"),
            character_id: Uuid::parse_str("00000000-0000-0000-0000-000000000913")
                .expect("uuid should parse"),
            entry_date,
            content: "Today was a good day.".to_string(),
            scope: "diary".to_string(),
            created_at: DateTime::parse_from_rfc3339("2026-02-09T12:00:00Z")
                .expect("timestamp should parse")
                .with_timezone(&Utc),
        }
    }

    #[test]
    fn diary_public_handler_prep_serializes_python_entry_shape() {
        let date = NaiveDate::from_ymd_opt(2026, 2, 9).expect("valid date");
        let response = response_from_entry(sample_entry(date));
        assert_eq!(response.entry_date, date);
        assert_eq!(response.content, "Today was a good day.");
        assert_eq!(response.scope, "diary");
    }

    #[test]
    fn diary_public_handler_prep_keeps_python_range_error() {
        let from_date = NaiveDate::from_ymd_opt(2026, 2, 28).expect("valid date");
        let to_date = NaiveDate::from_ymd_opt(2026, 2, 1).expect("valid date");
        let err =
            validate_diary_list_range(from_date, to_date).expect_err("invalid range should fail");
        assert_eq!(err.status, StatusCode::BAD_REQUEST);
        assert_eq!(err.detail, "'from' must be <= 'to'");
    }

    #[test]
    fn diary_public_handler_prep_calculates_month_end_like_python_monthrange() {
        assert_eq!(last_day_of_month(2026, 2).expect("valid month"), 28);
        assert_eq!(last_day_of_month(2024, 2).expect("leap month"), 29);
        assert_eq!(last_day_of_month(2026, 12).expect("december"), 31);
    }

    #[test]
    fn diary_public_handler_prep_rejects_invalid_month() {
        let err = validate_diary_month(2026, 13).expect_err("bad month should fail");
        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "month must be between 1 and 12");
    }

    #[test]
    fn diary_public_generation_prompt_keeps_default_manual_memory_intent() {
        let date = NaiveDate::from_ymd_opt(2026, 2, 9).expect("valid date");
        let empty_prompt = build_diary_generation_prompt(date, "");
        assert!(empty_prompt.contains(DEFAULT_DIARY_PROMPT));
        assert!(empty_prompt.contains("今天没有特别的记忆记录"));
        assert!(empty_prompt.contains("日期：2026-02-09"));

        let memory_prompt = build_diary_generation_prompt(date, "昨天一起做饭。");
        assert!(memory_prompt.contains("记忆上下文"));
        assert!(memory_prompt.contains("昨天一起做饭。"));
    }

    #[test]
    fn diary_public_generation_chunks_vector_content_like_python_sentence_splitter() {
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
    fn diary_public_generation_uses_database_timezone_day_bounds_for_interaction_probe() {
        let query = diary_interactions_query();
        assert!(query.contains("$3::date"));
        assert!(query.contains("AT TIME ZONE COALESCE(NULLIF($4, ''), 'UTC')"));
        assert!(query.contains("INTERVAL '1 day'"));
        assert!(query.contains("root.is_active = TRUE"));
        assert!(query.contains("root.is_deleted = FALSE"));
        assert!(query.contains("child.is_active = TRUE"));
        assert!(query.contains("child.is_deleted = FALSE"));
        assert!(!query.contains("conversations.status"));
        assert!(query.contains("SELECT EXISTS"));
        assert!(query.contains("JOIN effective_active_messages active"));
        assert!(query.contains("messages.id = active.id"));
        assert!(query.contains("messages.conversation_id = active.conversation_id"));
        assert!(!query.contains("messages.conversation_id IN"));
        let cte_end = query
            .find("SELECT EXISTS")
            .expect("interaction query should follow the recursive CTE");
        assert!(!query[..cte_end].contains("messages.created_at"));
        assert!(query[cte_end..].contains("messages.created_at"));
    }

    #[tokio::test]
    async fn get_diary_by_date_valid_request_reaches_db_pool_boundary() {
        let err = get_diary_by_date(
            Query(super::DiaryByDateQuery {
                character_id: Uuid::parse_str("00000000-0000-0000-0000-000000000913")
                    .expect("uuid should parse"),
                entry_date: NaiveDate::from_ymd_opt(2026, 2, 9).expect("valid date"),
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
    async fn generate_diary_valid_request_reaches_db_pool_boundary() {
        let err = generate_diary(
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
            Json(DiaryGenerateRequest {
                character_id: Uuid::parse_str("00000000-0000-0000-0000-000000000913")
                    .expect("uuid should parse"),
                target_date: NaiveDate::from_ymd_opt(2026, 2, 9).expect("valid date"),
            }),
        )
        .await
        .expect_err("valid request should reach db pool boundary while sidecar has no db pool");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[test]
    fn diary_public_handler_prep_keeps_read_and_generation_query_shapes() {
        let by_date = diary_entry_by_date_query();
        let range = diary_entries_range_query();
        let dates = diary_dates_query();
        let joined = format!(
            "{by_date} {range} {dates} {} {} {} {} {}",
            ensure_character_owned_query(),
            diary_exists_query(),
            diary_interactions_query(),
            recent_memory_context_query(),
            insert_diary_entry_query(),
        );

        assert!(by_date.contains("FROM ai_diary_entries"));
        assert!(by_date.contains("WHERE user_id = $1 AND character_id = $2"));
        assert!(by_date.contains("entry_date = $3 LIMIT 1"));

        assert!(range.contains("FROM ai_diary_entries"));
        assert!(range.contains("WHERE user_id = $1 AND character_id = $2"));
        assert!(range.contains("entry_date >= $3 AND entry_date <= $4"));
        assert!(range.contains("ORDER BY entry_date DESC"));

        assert!(dates.contains("SELECT entry_date FROM ai_diary_entries"));
        assert!(dates.contains("WHERE user_id = $1 AND character_id = $2"));
        assert!(dates.contains("entry_date >= $3 AND entry_date <= $4"));
        assert!(dates.contains("ORDER BY entry_date"));
        assert!(!dates.contains("ORDER BY entry_date DESC"));

        assert!(joined.contains("FROM ai_characters"));
        assert!(joined.contains("FROM messages"));
        assert!(joined.contains("root.is_deleted = FALSE"));
        assert!(joined.contains("child.is_deleted = FALSE"));
        assert!(joined.contains("AT TIME ZONE COALESCE(NULLIF($4, ''), 'UTC')"));
        assert!(joined.contains("FROM chat_memory_vectors"));
        assert!(joined.contains("INSERT INTO ai_diary_entries"));
        assert!(joined.contains("'diary'"));
        assert!(!joined.contains("SELECT *"));
        assert!(!joined.contains("UPDATE"));
        assert!(!joined.contains("DELETE"));
    }

    #[tokio::test]
    async fn list_diary_entries_valid_request_reaches_db_pool_boundary() {
        let err = list_diary_entries(
            Query(DiaryListQuery {
                character_id: Uuid::parse_str("00000000-0000-0000-0000-000000000913")
                    .expect("uuid should parse"),
                from_date: NaiveDate::from_ymd_opt(2026, 2, 1).expect("valid date"),
                to_date: NaiveDate::from_ymd_opt(2026, 2, 28).expect("valid date"),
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
    async fn list_diary_dates_valid_request_reaches_db_pool_boundary() {
        let err = list_diary_dates(
            Query(super::DiaryDatesQuery {
                character_id: Uuid::parse_str("00000000-0000-0000-0000-000000000913")
                    .expect("uuid should parse"),
                year: 2026,
                month: 2,
            }),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("valid request should reach db pool boundary while sidecar has no db pool");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }
}
