use axum::{
    Json,
    extract::{Path, Query, State},
};
use blackbox_provider_gateway::{
    ExecutedTextRuntime, Pricing, SqlxTextRuntimeResolver, TextRuntimeGenerationOptions,
    TextRuntimeResolver, execute_text_runtime_with_thinking_mode, resolve_text_runtime_request,
};
use blackbox_runtime_kernel::TokenUsageLedgerWrite;
use chrono::{DateTime, Datelike, NaiveDate, Utc};
use reqwest::{Client, Method as ReqwestMethod};
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};
use sqlx::{PgPool, Row};
use uuid::Uuid;

use super::{
    error::{ApiError, ErrorBody},
    middleware::AuthUser,
    model_config::resolve_task_generation_config,
    prompts::{
        build_scope_generation_variable_context, load_scope_template_blocks,
        render_preview_prep_response, rendered_template_sections, resolve_scope_prompt_template_id,
    },
};
use crate::effective_active_message_queries::all_owned_conversation_effective_messages_cte;
use crate::{
    app::AppState,
    hindsight::{HindsightError, memory_bank_id},
};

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

#[derive(Debug, Deserialize, utoipa::ToSchema)]
pub struct DiaryGenerateRequest {
    pub character_id: Uuid,
    pub target_date: NaiveDate,
}

#[derive(Debug, Serialize, PartialEq, Eq, utoipa::ToSchema)]
pub struct DiaryEntryResponse {
    pub id: Uuid,
    pub user_id: Uuid,
    pub character_id: Uuid,
    pub entry_date: NaiveDate,
    pub content: String,
    pub scope: String,
    pub created_at: DateTime<Utc>,
    pub memory_sync_status: String,
    pub memory_operation_id: Option<Uuid>,
    pub memory_sync_error: Option<String>,
}

#[derive(Debug, Serialize, PartialEq, Eq, utoipa::ToSchema)]
pub struct DiaryListResponse {
    pub entries: Vec<DiaryEntryResponse>,
    pub total: usize,
}

#[derive(Debug, Serialize, PartialEq, Eq, utoipa::ToSchema)]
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
    memory_sync_status: String,
    memory_operation_id: Option<Uuid>,
    memory_sync_error: Option<String>,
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
        memory_sync_status: row.get("memory_sync_status"),
        memory_operation_id: row.get("memory_operation_id"),
        memory_sync_error: row.get("memory_sync_error"),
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
        memory_sync_status: row.memory_sync_status,
        memory_operation_id: row.memory_operation_id,
        memory_sync_error: row.memory_sync_error,
    }
}

fn diary_entry_by_date_query() -> &'static str {
    "SELECT id, user_id, character_id, entry_date, content, scope, created_at, \
            memory_sync_status, memory_operation_id, memory_sync_error \
     FROM ai_diary_entries \
     WHERE user_id = $1 AND character_id = $2 AND entry_date = $3 LIMIT 1"
}

fn diary_entry_by_id_query() -> &'static str {
    "SELECT id, user_id, character_id, entry_date, content, scope, created_at, \
            memory_sync_status, memory_operation_id, memory_sync_error \
     FROM ai_diary_entries \
     WHERE id = $1 AND user_id = $2 LIMIT 1"
}

fn diary_entries_range_query() -> &'static str {
    "SELECT id, user_id, character_id, entry_date, content, scope, created_at, \
            memory_sync_status, memory_operation_id, memory_sync_error \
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
           SELECT 1 FROM chat_messages messages \
           JOIN effective_active_messages active \
             ON messages.id = active.id \
            AND messages.conversation_id = active.conversation_id \
           WHERE messages.created_at >= (($3::date)::timestamp AT TIME ZONE COALESCE(NULLIF($4, ''), 'UTC')) \
             AND messages.created_at < ((($3::date + INTERVAL '1 day')::timestamp) AT TIME ZONE COALESCE(NULLIF($4, ''), 'UTC')) \
         ) AS has_interactions"
    )
}

fn insert_diary_entry_query() -> &'static str {
    "INSERT INTO ai_diary_entries \
     (id, user_id, character_id, entry_date, content, scope, memory_sync_status) \
     VALUES ($1, $2, $3, $4, $5, 'diary', 'pending') \
     RETURNING id, user_id, character_id, entry_date, content, scope, created_at, \
               memory_sync_status, memory_operation_id, memory_sync_error"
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
        model_preset_id: Some(pricing.model_preset_id),
        provider: execution.response.provider.to_string(),
        model: execution.response.model.clone(),
        task_type: "diary".to_string(),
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

fn build_diary_generation_prompt(target_date: NaiveDate, memory_text: &str) -> String {
    compose_diary_generation_prompt(target_date, memory_text, None)
}

/// prompt 拼接的纯逻辑(可单测):模板 system 块非空时接管前导,否则保留
/// 硬编码 DEFAULT_DIARY_PROMPT;非 system 块按 [role] 段落追加到用户段。
fn compose_diary_generation_prompt(
    target_date: NaiveDate,
    memory_text: &str,
    sections: Option<&crate::public_api::prompts::RenderedTemplateSections>,
) -> String {
    let system = sections
        .filter(|sections| !sections.system.is_empty())
        .map(|sections| sections.system.join("\n\n"))
        .unwrap_or_else(|| DEFAULT_DIARY_PROMPT.to_string());
    let mut user_prompt = if memory_text.trim().is_empty() {
        format!("日期：{target_date}\n\n（今天没有特别的记忆记录，写一篇平淡但温馨的日记）")
    } else {
        format!("日期：{target_date}\n\n记忆上下文：\n{memory_text}")
    };
    if let Some(sections) = sections {
        for (role, content) in &sections.role_blocks {
            user_prompt.push_str(&format!("\n\n[{role}]\n{content}"));
        }
    }
    format!("系统：{system}\n\n用户：{user_prompt}")
}

/// diary scope 的角色绑定 + 名字(直绑模板 / scheme 一次取回)。
fn diary_template_binding_query() -> &'static str {
    "SELECT name, diary_scheme_id, diary_template_id \
     FROM ai_characters WHERE id = $1 AND user_id = $2 LIMIT 1"
}

/// 生成 prompt 组装(模板接通,三期):解析 diary scope 模板
/// (角色 scheme → 直绑模板 → 用户默认 scheme → 用户默认模板),命中时
/// system 前导换成渲染后的模板 system 块(经 preview 渲染器,与模板编辑器
/// 预览同源),非 system 块以 [role] 段落追加;未绑定 / 无 system 块时保留
/// 硬编码 DEFAULT_DIARY_PROMPT(未绑定用户零行为变化)。日期/记忆段不变。
async fn build_diary_generation_prompt_with_template(
    pool: &PgPool,
    user_id: Uuid,
    character_id: Uuid,
    timezone: &str,
    target_date: NaiveDate,
    memory_text: &str,
) -> Result<String, ApiError> {
    use std::collections::HashMap;

    let fallback = || Ok(build_diary_generation_prompt(target_date, memory_text));
    let Some(binding) = sqlx::query(diary_template_binding_query())
        .bind(character_id)
        .bind(user_id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load diary template binding"))?
    else {
        return fallback();
    };
    let character_name: String = binding.get("name");
    let scheme_id: Option<Uuid> = binding.get("diary_scheme_id");
    let bound_template_id: Option<Uuid> = binding.get("diary_template_id");
    let Some(template_id) =
        resolve_scope_prompt_template_id(pool, scheme_id, bound_template_id, user_id, "diary")
            .await?
    else {
        return fallback();
    };
    let blocks = load_scope_template_blocks(pool, template_id).await?;
    let context = build_scope_generation_variable_context(
        pool,
        user_id,
        "diary",
        &character_name,
        timezone,
        memory_text,
    )
    .await;
    let rendered = render_preview_prep_response(blocks, context, &HashMap::new());
    let sections = rendered_template_sections(rendered.rendered_blocks);
    Ok(compose_diary_generation_prompt(
        target_date,
        memory_text,
        Some(&sections),
    ))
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

fn map_hindsight_error(error: HindsightError) -> ApiError {
    eprintln!("Hindsight request failed: {error}");
    ApiError {
        status: error.status(),
        detail: error.public_detail(),
        code: None,
    }
}

async fn load_recent_memory_context(
    state: &AppState,
    pool: &PgPool,
    user_id: Uuid,
    character_id: Uuid,
    target_date: NaiveDate,
) -> Result<String, ApiError> {
    let character = sqlx::query(
        "SELECT name, COALESCE(memory_enabled, FALSE) AS memory_enabled FROM ai_characters WHERE id = $1 AND user_id = $2 LIMIT 1",
    )
        .bind(character_id)
        .bind(user_id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load diary memory character"))?
        .ok_or_else(|| ApiError::not_found("Character not found"))?;
    if !character.get::<bool, _>("memory_enabled") {
        return Ok(String::new());
    }
    let bank_id = memory_bank_id(user_id, character_id);
    // Hindsight 不可用时降级为空记忆上下文:日记生成不依赖记忆召回,
    // 仅 DB 等非 Hindsight 错误向上传播。
    if let Err(error) = state
        .hindsight
        .bank_request(
            ReqwestMethod::PUT,
            &bank_id,
            &[],
            &[],
            Some(json!({"name": character.get::<String, _>("name")})),
        )
        .await
    {
        eprintln!("Hindsight bank upsert failed, diary memory recall degraded: {error}");
        return Ok(String::new());
    }
    let response = match state.hindsight.bank_request(
        ReqwestMethod::POST,
        &bank_id,
        &["memories", "recall"],
        &[],
        Some(json!({
            "query": format!("What events, feelings, and relationship details are relevant to the diary for {target_date}?"),
            "budget": "mid",
            "max_tokens": 2048,
            "prefer_observations": true
        })),
    ).await {
        Ok(response) => response,
        Err(error) => {
            eprintln!("Hindsight memory recall failed, diary memory context degraded: {error}");
            return Ok(String::new());
        }
    };
    let Some(results) = response.get("results").and_then(Value::as_array) else {
        eprintln!("Hindsight recall response is missing results, diary memory context degraded");
        return Ok(String::new());
    };
    Ok(results
        .iter()
        .filter_map(|item| item.get("text").and_then(Value::as_str))
        .map(str::trim)
        .filter(|text| !text.is_empty())
        .map(|text| format!("- {text}"))
        .collect::<Vec<_>>()
        .join("\n"))
}

/// retain 失败落库 failed + 公开安全错误(不含 URL / token / 内部细节),
/// 完整错误只进服务端日志;与 calendar 的状态机语义对齐。
async fn mark_diary_sync_failed(
    pool: &PgPool,
    entry_id: Uuid,
    error: &HindsightError,
) -> Result<(), ApiError> {
    eprintln!("Hindsight diary memory sync failed: {error}");
    sqlx::query(
        "UPDATE ai_diary_entries
         SET memory_sync_status = 'failed', memory_operation_id = NULL,
             memory_sync_error = $2
         WHERE id = $1",
    )
    .bind(entry_id)
    .bind(error.public_detail())
    .execute(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to record diary memory sync failure"))?;
    Ok(())
}

async fn get_user_diary_entry(
    pool: &PgPool,
    user_id: Uuid,
    entry_id: Uuid,
) -> Result<DiaryEntryRow, ApiError> {
    let row = sqlx::query(diary_entry_by_id_query())
        .bind(entry_id)
        .bind(user_id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load diary entry"))?
        .ok_or_else(|| ApiError::not_found("Diary entry not found"))?;
    Ok(row_to_diary_entry(row))
}

/// retain 作为状态机:条目已落库,Hindsight 失败不再让生成失败,
/// 只把状态更新为 failed 并返回条目;仅 DB 错误向上传播。
/// 角色 memory_enabled=false 时不写入记忆,状态保持插入时的 'pending'
/// (与 calendar 纪念日的语义一致)。
async fn retain_diary_memory(
    state: &AppState,
    pool: &PgPool,
    user_id: Uuid,
    entry: &DiaryEntryRow,
) -> Result<DiaryEntryRow, ApiError> {
    let row = sqlx::query("SELECT name, COALESCE(memory_enabled, FALSE) AS memory_enabled FROM ai_characters WHERE id = $1 AND user_id = $2 LIMIT 1")
        .bind(entry.character_id).bind(user_id).fetch_one(pool).await
        .map_err(|_| ApiError::internal("Failed to load diary memory character"))?;
    if !row.get::<bool, _>("memory_enabled") {
        return Ok(entry.clone());
    }
    let bank_id = memory_bank_id(user_id, entry.character_id);
    if let Err(error) = state
        .hindsight
        .bank_request(
            ReqwestMethod::PUT,
            &bank_id,
            &[],
            &[],
            Some(json!({"name": row.get::<String, _>("name")})),
        )
        .await
    {
        mark_diary_sync_failed(pool, entry.id, &error).await?;
        return get_user_diary_entry(pool, user_id, entry.id).await;
    }
    let result = state
        .hindsight
        .bank_request(
            ReqwestMethod::POST,
            &bank_id,
            &["memories"],
            &[],
            Some(json!({"async": true, "operation_id": entry.id, "items": [{
                "content": entry.content,
                "context": format!("AI diary for {}", entry.entry_date),
                "timestamp": entry.created_at.to_rfc3339(),
                "metadata": {"source": "diary", "entry_id": entry.id.to_string()},
                "document_id": format!("diary:{}", entry.entry_date),
                "tags": ["source:diary"],
                "observation_scopes": "shared",
                "update_mode": "replace"
            }]})),
        )
        .await;
    match result {
        Ok(response) => {
            let returned_id = response
                .get("operation_id")
                .and_then(Value::as_str)
                .and_then(|value| Uuid::parse_str(value).ok())
                .unwrap_or(entry.id);
            sqlx::query(
                "UPDATE ai_diary_entries
                 SET memory_sync_status = 'processing', memory_operation_id = $2,
                     memory_sync_error = NULL
                 WHERE id = $1",
            )
            .bind(entry.id)
            .bind(returned_id)
            .execute(pool)
            .await
            .map_err(|_| ApiError::internal("Failed to record diary memory operation"))?;
        }
        Err(error) => {
            mark_diary_sync_failed(pool, entry.id, &error).await?;
        }
    }
    get_user_diary_entry(pool, user_id, entry.id).await
}

/// 读路径上对账 'processing' 的异步 retain 操作(对齐 calendar 的
/// refresh_anniversary_sync_statuses);Hindsight 不可用时降级跳过,
/// 不影响日记读取。
async fn refresh_diary_sync_statuses(
    state: &AppState,
    pool: &PgPool,
    user_id: Uuid,
    character_id: Uuid,
) -> Result<(), ApiError> {
    let rows = sqlx::query(
        "SELECT id, memory_operation_id FROM ai_diary_entries
         WHERE user_id = $1 AND character_id = $2
           AND memory_sync_status = 'processing' AND memory_operation_id IS NOT NULL",
    )
    .bind(user_id)
    .bind(character_id)
    .fetch_all(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load pending diary memory operations"))?;
    if rows.is_empty() {
        return Ok(());
    }

    let bank_id = memory_bank_id(user_id, character_id);
    for row in rows {
        let entry_id: Uuid = row.get("id");
        let operation_id: Uuid = row.get("memory_operation_id");
        let operation = match state
            .hindsight
            .bank_request(
                ReqwestMethod::GET,
                &bank_id,
                &["operations", &operation_id.to_string()],
                &[],
                None,
            )
            .await
        {
            Ok(operation) => operation,
            Err(error) => {
                eprintln!("Hindsight diary operation refresh skipped: {error}");
                continue;
            }
        };
        match operation.get("status").and_then(Value::as_str) {
            Some("completed") => {
                sqlx::query(
                    "UPDATE ai_diary_entries SET memory_sync_status = 'completed',
                     memory_sync_error = NULL WHERE id = $1",
                )
                .bind(entry_id)
                .execute(pool)
                .await
                .map_err(|_| ApiError::internal("Failed to complete diary memory sync"))?;
            }
            Some("failed" | "cancelled") => {
                let detail = operation
                    .get("error_message")
                    .or_else(|| operation.get("error"))
                    .and_then(Value::as_str)
                    .unwrap_or("Hindsight operation failed");
                sqlx::query(
                    "UPDATE ai_diary_entries SET memory_sync_status = 'failed',
                     memory_sync_error = $2 WHERE id = $1",
                )
                .bind(entry_id)
                .bind(detail)
                .execute(pool)
                .await
                .map_err(|_| ApiError::internal("Failed to record diary memory failure"))?;
            }
            Some("pending" | "processing" | "running") => {}
            Some(status) => {
                eprintln!("Hindsight diary operation returned unknown status {status}");
            }
            None => {
                eprintln!("Hindsight diary operation response is missing status");
            }
        }
    }
    Ok(())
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
    let generation = resolve_task_generation_config(pool, user_id, "diary").await?;
    let runtime_request = SqlxTextRuntimeResolver::new(pool.clone())
        .resolve_for_preset(user_id, "diary", generation.model_preset_id)
        .await
        .map_err(|error| ApiError::conflict(format!("Diary model resolution failed: {error}")))?;
    let resolved = resolve_text_runtime_request(
        runtime_request,
        encryption_key,
        state.openai_compat_litellm_enabled,
    )
    .map_err(|error| ApiError::conflict(format!("Diary model configuration failed: {error}")))?;
    execute_text_runtime_with_thinking_mode(
        &Client::new(),
        resolved,
        prompt,
        TextRuntimeGenerationOptions {
            max_tokens: generation.max_tokens,
            temperature: generation.temperature,
            top_p: generation.top_p,
            reasoning_effort: generation.reasoning_effort.as_deref(),
            thinking_mode: &generation.thinking_mode,
        },
    )
    .await
    .map_err(|error| ApiError::internal(format!("Diary generation failed: {error}")))
}

#[utoipa::path(
    get,
    path = "/api/v1/diary",
    tag = "diary",
    params(
        ("character_id" = Uuid, Query, description = "Character id"),
        ("date" = NaiveDate, Query, description = "Entry date (YYYY-MM-DD)"),
    ),
    responses(
        (status = 200, description = "Diary entry for the date", body = DiaryEntryResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "No diary entry for this date", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn get_diary_by_date(
    Query(query): Query<DiaryByDateQuery>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<DiaryEntryResponse>, ApiError> {
    let pool = db_pool(&state)?;
    refresh_diary_sync_statuses(&state, pool, user.id, query.character_id).await?;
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

#[utoipa::path(
    get,
    path = "/api/v1/diary/list",
    tag = "diary",
    params(
        ("character_id" = Uuid, Query, description = "Character id"),
        ("from" = NaiveDate, Query, description = "Range start date (YYYY-MM-DD, inclusive)"),
        ("to" = NaiveDate, Query, description = "Range end date (YYYY-MM-DD, inclusive)"),
    ),
    responses(
        (status = 200, description = "Diary entries in the date range, newest first", body = DiaryListResponse),
        (status = 400, description = "'from' must be <= 'to'", body = ErrorBody),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn list_diary_entries(
    Query(query): Query<DiaryListQuery>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<DiaryListResponse>, ApiError> {
    validate_diary_list_range(query.from_date, query.to_date)?;
    let pool = db_pool(&state)?;
    refresh_diary_sync_statuses(&state, pool, user.id, query.character_id).await?;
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

#[utoipa::path(
    get,
    path = "/api/v1/diary/dates",
    tag = "diary",
    params(
        ("character_id" = Uuid, Query, description = "Character id"),
        ("year" = i32, Query, description = "Calendar year (1900-2100)"),
        ("month" = u32, Query, description = "Calendar month (1-12)"),
    ),
    responses(
        (status = 200, description = "Dates in the month that have a diary entry, ascending", body = DiaryDateListResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 422, description = "Invalid year or month", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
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

#[utoipa::path(
    post,
    path = "/api/v1/diary/generate",
    tag = "diary",
    request_body = DiaryGenerateRequest,
    responses(
        (status = 200, description = "Diary entry generated for the target date", body = DiaryEntryResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Character not found", body = ErrorBody),
        (status = 409, description = "Generation skipped: entry already exists or the date had no interactions", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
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
    let memory_text =
        load_recent_memory_context(state, pool, user.id, body.character_id, body.target_date)
            .await?;
    let prompt = build_diary_generation_prompt_with_template(
        pool,
        user.id,
        body.character_id,
        &user.timezone,
        body.target_date,
        &memory_text,
    )
    .await?;
    let execution = execute_main_chat_text_runtime(state, pool, user.id, &prompt).await?;
    let usage = token_usage_from_text_execution(user.id, &execution);
    insert_token_usage(pool, &usage).await?;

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
    let entry = row_to_diary_entry(row);
    let entry = retain_diary_memory(state, pool, user.id, &entry).await?;
    Ok(response_from_entry(entry))
}

#[utoipa::path(
    post,
    path = "/api/v1/diary/{entry_id}/memory-sync",
    tag = "diary",
    params(
        ("entry_id" = Uuid, Path, description = "Diary entry id"),
    ),
    responses(
        (status = 200, description = "Memory sync retry scheduled", body = DiaryEntryResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Diary entry not found", body = ErrorBody),
        (status = 409, description = "Memory disabled or nothing to retry", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn retry_diary_memory_sync(
    Path(entry_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<DiaryEntryResponse>, ApiError> {
    let pool = db_pool(&state)?;
    let entry = get_user_diary_entry(pool, user.id, entry_id).await?;
    let character = sqlx::query("SELECT COALESCE(memory_enabled, FALSE) AS memory_enabled FROM ai_characters WHERE id = $1 AND user_id = $2 LIMIT 1")
        .bind(entry.character_id)
        .bind(user.id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load diary memory character"))?
        .ok_or_else(|| ApiError::not_found("Character not found"))?;
    if !character.get::<bool, _>("memory_enabled") {
        return Err(ApiError::conflict("Memory is disabled for this character"));
    }
    if entry.memory_sync_status == "failed"
        && let Some(operation_id) = entry.memory_operation_id
    {
        let bank_id = memory_bank_id(user.id, entry.character_id);
        state
            .hindsight
            .bank_request(
                ReqwestMethod::POST,
                &bank_id,
                &["operations", &operation_id.to_string(), "retry"],
                &[],
                None,
            )
            .await
            .map_err(map_hindsight_error)?;
        sqlx::query(
            "UPDATE ai_diary_entries SET memory_sync_status = 'processing',
                 memory_sync_error = NULL WHERE id = $1",
        )
        .bind(entry_id)
        .execute(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to record diary memory retry"))?;
        let entry = get_user_diary_entry(pool, user.id, entry_id).await?;
        return Ok(Json(response_from_entry(entry)));
    }
    if entry.memory_sync_status == "failed" || entry.memory_sync_status == "pending" {
        let entry = retain_diary_memory(&state, pool, user.id, &entry).await?;
        return Ok(Json(response_from_entry(entry)));
    }
    Err(ApiError::conflict("Memory sync has nothing to retry"))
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
        build_diary_generation_prompt, compose_diary_generation_prompt, diary_dates_query,
        diary_entries_range_query, diary_entry_by_date_query, diary_exists_query,
        diary_interactions_query, ensure_character_owned_query, generate_diary, get_diary_by_date,
        insert_diary_entry_query, last_day_of_month, list_diary_dates, list_diary_entries,
        response_from_entry, validate_diary_list_range, validate_diary_month,
    };
    use crate::{app::AppState, public_api::middleware::AuthUser};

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
            memory_sync_status: "completed".to_string(),
            memory_operation_id: None,
            memory_sync_error: None,
        }
    }

    #[test]
    fn diary_public_handler_prep_serializes_current_entry_shape() {
        let date = NaiveDate::from_ymd_opt(2026, 2, 9).expect("valid date");
        let response = response_from_entry(sample_entry(date));
        assert_eq!(response.entry_date, date);
        assert_eq!(response.content, "Today was a good day.");
        assert_eq!(response.scope, "diary");
    }

    #[test]
    fn diary_public_handler_prep_keeps_current_range_error() {
        let from_date = NaiveDate::from_ymd_opt(2026, 2, 28).expect("valid date");
        let to_date = NaiveDate::from_ymd_opt(2026, 2, 1).expect("valid date");
        let err =
            validate_diary_list_range(from_date, to_date).expect_err("invalid range should fail");
        assert_eq!(err.status, StatusCode::BAD_REQUEST);
        assert_eq!(err.detail, "'from' must be <= 'to'");
    }

    #[test]
    fn diary_public_handler_prep_calculates_month_end_like_current_monthrange() {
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
    fn diary_generation_prompt_uses_bound_template_sections() {
        let date = NaiveDate::from_ymd_opt(2026, 2, 9).expect("valid date");
        let sections = crate::public_api::prompts::RenderedTemplateSections {
            system: vec!["你是 Alice 的伙伴,在写今天的私人日记。".to_string()],
            role_blocks: vec![("user".to_string(), "视角:第一人称".to_string())],
        };
        let prompt = compose_diary_generation_prompt(date, "昨天一起做饭。", Some(&sections));
        assert!(prompt.starts_with("系统：你是 Alice 的伙伴"));
        assert!(
            !prompt.contains(DEFAULT_DIARY_PROMPT),
            "绑定模板的 system 块应接管硬编码前导"
        );
        assert!(prompt.contains("日期：2026-02-09"), "日期段拼接行为不变");
        assert!(prompt.contains("记忆上下文：\n昨天一起做饭。"));
        assert!(
            prompt.contains("[user]\n视角:第一人称"),
            "非 system 块按 [role] 段落追加"
        );
    }

    #[test]
    fn diary_generation_prompt_keeps_hardcoded_lead_without_system_blocks() {
        let date = NaiveDate::from_ymd_opt(2026, 2, 9).expect("valid date");
        let sections = crate::public_api::prompts::RenderedTemplateSections {
            system: vec![],
            role_blocks: vec![("user".to_string(), "补充段".to_string())],
        };
        let prompt = compose_diary_generation_prompt(date, "", Some(&sections));
        assert!(
            prompt.contains(DEFAULT_DIARY_PROMPT),
            "无 system 块时保留硬编码前导"
        );
        assert!(prompt.contains("[user]\n补充段"), "role 块仍然追加");
    }

    #[test]
    fn diary_public_generation_uses_database_timezone_day_bounds_for_interaction_probe() {
        let query = diary_interactions_query();
        assert!(query.contains("$3::date"));
        assert!(query.contains("AT TIME ZONE COALESCE(NULLIF($4, ''), 'UTC')"));
        assert!(query.contains("INTERVAL '1 day'"));
        assert!(query.contains("conversations.active_message_id"));
        assert!(query.contains("head.deleted_at IS NULL"));
        assert!(query.contains("parent.deleted_at IS NULL"));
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
            State(AppState::test_stub()),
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
            State(AppState::test_stub()),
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
            "{by_date} {range} {dates} {} {} {} {}",
            ensure_character_owned_query(),
            diary_exists_query(),
            diary_interactions_query(),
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
        assert!(joined.contains("FROM chat_messages"));
        assert!(joined.contains("head.deleted_at IS NULL"));
        assert!(joined.contains("parent.deleted_at IS NULL"));
        assert!(joined.contains("AT TIME ZONE COALESCE(NULLIF($4, ''), 'UTC')"));
        assert!(joined.contains("INSERT INTO ai_diary_entries"));
        assert!(joined.contains("'diary'"));
        assert!(by_date.contains("memory_sync_status"));
        assert!(range.contains("memory_sync_status"));
        assert!(joined.contains("memory_operation_id"));
        assert!(joined.contains("memory_sync_error"));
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
            State(AppState::test_stub()),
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
            State(AppState::test_stub()),
            sample_user(),
        )
        .await
        .expect_err("valid request should reach db pool boundary while sidecar has no db pool");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    // ---- Hindsight 降级与记忆同步状态机(依赖 dev 数据库,连不上则跳过)----

    use std::sync::{Arc, Mutex};

    use async_trait::async_trait;
    use axum::extract::Path;
    use serde_json::Value;
    use sqlx::PgPool;

    use super::{
        get_user_diary_entry, load_recent_memory_context, retain_diary_memory,
        retry_diary_memory_sync,
    };
    use crate::hindsight::{HindsightError, HindsightPort};

    #[derive(Debug, Clone, PartialEq, Eq)]
    struct RecordedHindsightRequest {
        method: String,
        path: Vec<String>,
    }

    /// 可脚本化的 Hindsight 假实现:fail=true 时所有请求返回 502;
    /// GET operations/* 返回指定的 operation_status,其余返回固定 operation_id。
    struct ScriptedHindsight {
        fail: bool,
        operation_id: Uuid,
        operation_status: Option<String>,
        requests: Arc<Mutex<Vec<RecordedHindsightRequest>>>,
    }

    impl ScriptedHindsight {
        fn succeeding(
            operation_status: Option<&str>,
        ) -> (Self, Arc<Mutex<Vec<RecordedHindsightRequest>>>) {
            let requests = Arc::new(Mutex::new(Vec::new()));
            (
                Self {
                    fail: false,
                    operation_id: Uuid::new_v4(),
                    operation_status: operation_status.map(ToString::to_string),
                    requests: Arc::clone(&requests),
                },
                requests,
            )
        }

        fn failing() -> Self {
            Self {
                fail: true,
                operation_id: Uuid::new_v4(),
                operation_status: None,
                requests: Arc::new(Mutex::new(Vec::new())),
            }
        }
    }

    #[async_trait]
    impl HindsightPort for ScriptedHindsight {
        async fn health_ready(&self) -> Result<Value, HindsightError> {
            Ok(json!({"status": "healthy"}))
        }

        async fn bank_request(
            &self,
            method: reqwest::Method,
            _bank_id: &str,
            path: &[&str],
            _query: &[(String, String)],
            _body: Option<Value>,
        ) -> Result<Value, HindsightError> {
            self.requests
                .lock()
                .expect("requests lock")
                .push(RecordedHindsightRequest {
                    method: method.to_string(),
                    path: path.iter().map(ToString::to_string).collect(),
                });
            if self.fail {
                return Err(HindsightError::Http {
                    status: StatusCode::BAD_GATEWAY,
                    detail: "bank bb-secret at http://hindsight.internal:8888 exploded".to_string(),
                });
            }
            if method == reqwest::Method::GET && path.first() == Some(&"operations") {
                return Ok(json!({
                    "status": self.operation_status.as_deref().unwrap_or("completed"),
                }));
            }
            Ok(json!({
                "operation_id": self.operation_id.to_string(),
                "results": [{"text": "昨天一起做饭。"}],
            }))
        }
    }

    async fn test_pool() -> Option<PgPool> {
        let url = std::env::var("BLACKBOX_TEST_DATABASE_URL")
            .unwrap_or_else(|_| "postgres://blackbox:blackbox@localhost:5432/blackbox".to_owned());
        let pool = match sqlx::postgres::PgPoolOptions::new()
            .max_connections(4)
            .connect(&url)
            .await
        {
            Ok(pool) => pool,
            Err(err) => {
                eprintln!("skipping diary memory db test: postgres unreachable: {err}");
                return None;
            }
        };
        if let Err(err) = sqlx::query("SELECT 1").execute(&pool).await {
            eprintln!("skipping diary memory db test: probe query failed: {err}");
            return None;
        }
        Some(pool)
    }

    fn state_with(pool: &PgPool, hindsight: Arc<dyn HindsightPort>) -> AppState {
        let mut state = AppState::test_stub();
        state.db_pool = Some(pool.clone());
        state.hindsight = hindsight;
        state
    }

    fn user_for(id: Uuid) -> AuthUser {
        AuthUser {
            id,
            email: "diary-memory@example.com".to_string(),
            username: "diary-memory".to_string(),
            timezone: "Asia/Shanghai".to_string(),
            display_settings: json!({}),
            status: "active".to_string(),
            role: "user".to_string(),
            last_online_at: Some(Utc::now()),
        }
    }

    async fn insert_memory_test_character(pool: &PgPool, memory_enabled: bool) -> (Uuid, Uuid) {
        let user_id = Uuid::new_v4();
        let character_id = Uuid::new_v4();
        sqlx::query(
            "INSERT INTO users (id, email, password_hash, username, timezone, status) \
             VALUES ($1, $2, 'x', $3, 'UTC', 'active')",
        )
        .bind(user_id)
        .bind(format!("diary-memory-{user_id}@example.com"))
        .bind(format!("diary-memory-{user_id}"))
        .execute(pool)
        .await
        .expect("test user should insert");
        sqlx::query(
            "INSERT INTO ai_characters (id, user_id, name, is_default, memory_enabled) \
             VALUES ($1, $2, 'Diary Memory', FALSE, $3)",
        )
        .bind(character_id)
        .bind(user_id)
        .bind(memory_enabled)
        .execute(pool)
        .await
        .expect("test character should insert");
        (user_id, character_id)
    }

    async fn insert_memory_test_entry(
        pool: &PgPool,
        user_id: Uuid,
        character_id: Uuid,
        status: &str,
        operation_id: Option<Uuid>,
    ) -> Uuid {
        let entry_id = Uuid::new_v4();
        sqlx::query(
            "INSERT INTO ai_diary_entries \
             (id, user_id, character_id, entry_date, content, scope, \
              memory_sync_status, memory_operation_id) \
             VALUES ($1, $2, $3, $4, 'memory sync test entry', 'diary', $5, $6)",
        )
        .bind(entry_id)
        .bind(user_id)
        .bind(character_id)
        .bind(NaiveDate::from_ymd_opt(2026, 2, 9).expect("valid date"))
        .bind(status)
        .bind(operation_id)
        .execute(pool)
        .await
        .expect("test diary entry should insert");
        entry_id
    }

    async fn cleanup_memory_test_user(pool: &PgPool, user_id: Uuid) {
        sqlx::query("DELETE FROM users WHERE id = $1")
            .bind(user_id)
            .execute(pool)
            .await
            .expect("test user cleanup should succeed");
    }

    #[tokio::test]
    async fn diary_memory_recall_failure_degrades_to_empty_context() {
        let Some(pool) = test_pool().await else {
            return;
        };
        let (user_id, character_id) = insert_memory_test_character(&pool, true).await;
        let state = state_with(&pool, Arc::new(ScriptedHindsight::failing()));

        let context = load_recent_memory_context(
            &state,
            &pool,
            user_id,
            character_id,
            NaiveDate::from_ymd_opt(2026, 2, 9).expect("valid date"),
        )
        .await
        .expect("recall failure must degrade instead of failing diary generation");

        assert_eq!(context, "", "recall failure yields an empty memory context");
        cleanup_memory_test_user(&pool, user_id).await;
    }

    #[tokio::test]
    async fn diary_retain_failure_marks_failed_without_failing_generation() {
        let Some(pool) = test_pool().await else {
            return;
        };
        let (user_id, character_id) = insert_memory_test_character(&pool, true).await;
        let entry_id =
            insert_memory_test_entry(&pool, user_id, character_id, "pending", None).await;
        let entry = get_user_diary_entry(&pool, user_id, entry_id)
            .await
            .expect("entry should load");
        let state = state_with(&pool, Arc::new(ScriptedHindsight::failing()));

        let updated = retain_diary_memory(&state, &pool, user_id, &entry)
            .await
            .expect("retain failure must not fail diary generation");

        assert_eq!(updated.memory_sync_status, "failed");
        assert_eq!(updated.memory_operation_id, None);
        let error = updated
            .memory_sync_error
            .expect("failed status keeps an error");
        assert_eq!(error, "Hindsight returned HTTP 502 Bad Gateway");
        assert!(
            !error.contains("hindsight.internal") && !error.contains("bb-secret"),
            "memory_sync_error 必须是公开安全的,不含 URL / 内部标识"
        );
        let persisted = get_user_diary_entry(&pool, user_id, entry_id)
            .await
            .expect("entry should reload");
        assert_eq!(persisted.memory_sync_status, "failed");
        cleanup_memory_test_user(&pool, user_id).await;
    }

    #[tokio::test]
    async fn diary_retain_success_marks_processing_with_operation_id() {
        let Some(pool) = test_pool().await else {
            return;
        };
        let (user_id, character_id) = insert_memory_test_character(&pool, true).await;
        let entry_id =
            insert_memory_test_entry(&pool, user_id, character_id, "pending", None).await;
        let entry = get_user_diary_entry(&pool, user_id, entry_id)
            .await
            .expect("entry should load");
        let (stub, requests) = ScriptedHindsight::succeeding(None);
        let operation_id = stub.operation_id;
        let state = state_with(&pool, Arc::new(stub));

        let updated = retain_diary_memory(&state, &pool, user_id, &entry)
            .await
            .expect("retain success should return the entry");

        assert_eq!(updated.memory_sync_status, "processing");
        assert_eq!(updated.memory_operation_id, Some(operation_id));
        assert_eq!(updated.memory_sync_error, None);
        let paths: Vec<Vec<String>> = requests
            .lock()
            .expect("requests lock")
            .iter()
            .map(|request| request.path.clone())
            .collect();
        assert_eq!(
            paths,
            vec![Vec::<String>::new(), vec!["memories".to_string()]]
        );
        cleanup_memory_test_user(&pool, user_id).await;
    }

    #[tokio::test]
    async fn diary_retain_skipped_when_memory_disabled_keeps_pending() {
        let Some(pool) = test_pool().await else {
            return;
        };
        let (user_id, character_id) = insert_memory_test_character(&pool, false).await;
        let entry_id =
            insert_memory_test_entry(&pool, user_id, character_id, "pending", None).await;
        let entry = get_user_diary_entry(&pool, user_id, entry_id)
            .await
            .expect("entry should load");
        let (stub, requests) = ScriptedHindsight::succeeding(None);
        let state = state_with(&pool, Arc::new(stub));

        let updated = retain_diary_memory(&state, &pool, user_id, &entry)
            .await
            .expect("disabled memory should skip retain");

        assert_eq!(updated.memory_sync_status, "pending");
        assert!(
            requests.lock().expect("requests lock").is_empty(),
            "memory_enabled=false 不产生任何 Hindsight 请求"
        );
        cleanup_memory_test_user(&pool, user_id).await;
    }

    #[tokio::test]
    async fn get_diary_by_date_reconciles_processing_operation_on_read() {
        let Some(pool) = test_pool().await else {
            return;
        };
        let (user_id, character_id) = insert_memory_test_character(&pool, true).await;
        let operation_id = Uuid::new_v4();
        let entry_id = insert_memory_test_entry(
            &pool,
            user_id,
            character_id,
            "processing",
            Some(operation_id),
        )
        .await;
        let (stub, requests) = ScriptedHindsight::succeeding(Some("completed"));
        let state = state_with(&pool, Arc::new(stub));

        let Json(response) = get_diary_by_date(
            Query(super::DiaryByDateQuery {
                character_id,
                entry_date: NaiveDate::from_ymd_opt(2026, 2, 9).expect("valid date"),
            }),
            State(state),
            user_for(user_id),
        )
        .await
        .expect("read should succeed");

        assert_eq!(response.id, entry_id);
        assert_eq!(response.memory_sync_status, "completed");
        {
            let recorded = requests.lock().expect("requests lock");
            assert_eq!(recorded.len(), 1);
            assert_eq!(recorded[0].method, "GET");
            assert_eq!(
                recorded[0].path,
                vec!["operations".to_string(), operation_id.to_string()]
            );
        }
        cleanup_memory_test_user(&pool, user_id).await;
    }

    #[tokio::test]
    async fn retry_diary_memory_sync_rejects_when_memory_disabled() {
        let Some(pool) = test_pool().await else {
            return;
        };
        let (user_id, character_id) = insert_memory_test_character(&pool, false).await;
        let entry_id =
            insert_memory_test_entry(&pool, user_id, character_id, "failed", Some(Uuid::new_v4()))
                .await;
        let (stub, _) = ScriptedHindsight::succeeding(None);
        let state = state_with(&pool, Arc::new(stub));

        let err = retry_diary_memory_sync(Path(entry_id), State(state), user_for(user_id))
            .await
            .expect_err("memory disabled must conflict");

        assert_eq!(err.status, StatusCode::CONFLICT);
        assert_eq!(err.detail, "Memory is disabled for this character");
        cleanup_memory_test_user(&pool, user_id).await;
    }

    #[tokio::test]
    async fn retry_diary_memory_sync_rejects_other_users_entry() {
        let Some(pool) = test_pool().await else {
            return;
        };
        let (user_id, character_id) = insert_memory_test_character(&pool, true).await;
        let entry_id = insert_memory_test_entry(&pool, user_id, character_id, "failed", None).await;
        let (stub, _) = ScriptedHindsight::succeeding(None);
        let state = state_with(&pool, Arc::new(stub));

        let err = retry_diary_memory_sync(Path(entry_id), State(state), user_for(Uuid::new_v4()))
            .await
            .expect_err("other user's entry must not be found");

        assert_eq!(err.status, StatusCode::NOT_FOUND);
        assert_eq!(err.detail, "Diary entry not found");
        cleanup_memory_test_user(&pool, user_id).await;
    }

    #[tokio::test]
    async fn retry_diary_memory_sync_retries_failed_operation() {
        let Some(pool) = test_pool().await else {
            return;
        };
        let (user_id, character_id) = insert_memory_test_character(&pool, true).await;
        let operation_id = Uuid::new_v4();
        let entry_id =
            insert_memory_test_entry(&pool, user_id, character_id, "failed", Some(operation_id))
                .await;
        let (stub, requests) = ScriptedHindsight::succeeding(None);
        let state = state_with(&pool, Arc::new(stub));

        let Json(response) =
            retry_diary_memory_sync(Path(entry_id), State(state), user_for(user_id))
                .await
                .expect("failed operation retry should succeed");

        assert_eq!(response.memory_sync_status, "processing");
        assert_eq!(response.memory_sync_error, None);
        {
            let recorded = requests.lock().expect("requests lock");
            assert_eq!(recorded.len(), 1);
            assert_eq!(recorded[0].method, "POST");
            assert_eq!(
                recorded[0].path,
                vec![
                    "operations".to_string(),
                    operation_id.to_string(),
                    "retry".to_string()
                ]
            );
        }
        cleanup_memory_test_user(&pool, user_id).await;
    }

    #[tokio::test]
    async fn retry_diary_memory_sync_full_retain_when_no_operation_id() {
        let Some(pool) = test_pool().await else {
            return;
        };
        let (user_id, character_id) = insert_memory_test_character(&pool, true).await;
        let entry_id = insert_memory_test_entry(&pool, user_id, character_id, "failed", None).await;
        let (stub, requests) = ScriptedHindsight::succeeding(None);
        let operation_id = stub.operation_id;
        let state = state_with(&pool, Arc::new(stub));

        let Json(response) =
            retry_diary_memory_sync(Path(entry_id), State(state), user_for(user_id))
                .await
                .expect("retain retry should succeed");

        assert_eq!(response.memory_sync_status, "processing");
        assert_eq!(response.memory_operation_id, Some(operation_id));
        let paths: Vec<Vec<String>> = requests
            .lock()
            .expect("requests lock")
            .iter()
            .map(|request| request.path.clone())
            .collect();
        assert_eq!(
            paths,
            vec![Vec::<String>::new(), vec!["memories".to_string()]]
        );
        cleanup_memory_test_user(&pool, user_id).await;
    }

    #[tokio::test]
    async fn retry_diary_memory_sync_rejects_completed_entry() {
        let Some(pool) = test_pool().await else {
            return;
        };
        let (user_id, character_id) = insert_memory_test_character(&pool, true).await;
        let entry_id =
            insert_memory_test_entry(&pool, user_id, character_id, "completed", None).await;
        let (stub, requests) = ScriptedHindsight::succeeding(None);
        let state = state_with(&pool, Arc::new(stub));

        let err = retry_diary_memory_sync(Path(entry_id), State(state), user_for(user_id))
            .await
            .expect_err("completed entry has nothing to retry");

        assert_eq!(err.status, StatusCode::CONFLICT);
        assert_eq!(err.detail, "Memory sync has nothing to retry");
        assert!(requests.lock().expect("requests lock").is_empty());
        cleanup_memory_test_user(&pool, user_id).await;
    }
}
