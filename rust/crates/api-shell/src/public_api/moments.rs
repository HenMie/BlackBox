use axum::{
    Json,
    extract::{Path, Query, State},
    http::StatusCode,
};
use blackbox_provider_gateway::{
    ExecutedTextRuntime, Pricing, SqlxTextRuntimeResolver, TextRuntimeGenerationOptions,
    TextRuntimeResolver, execute_text_runtime_with_thinking_mode, resolve_text_runtime_request,
};
use blackbox_runtime_kernel::TokenUsageLedgerWrite;
use chrono::{DateTime, Utc};
use redis::AsyncCommands;
use reqwest::{Client, Method as ReqwestMethod};
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};
use sqlx::{PgPool, Row};
use std::collections::{HashMap, HashSet};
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
use crate::{
    app::AppState,
    hindsight::{HindsightError, memory_bank_id},
    moments_diary_worker_contracts::{
        build_moment_ai_reply_worker_message_plan, build_moments_diary_reliable_queue_enqueue_plan,
        build_moments_diary_reliable_queue_message,
    },
    reliable_queue_redis::RedisReliableQueueEnqueuePlan,
};

const DEFAULT_MOMENTS_LIMIT: i64 = 20;
const MAX_MOMENTS_LIMIT: i64 = 50;
const DEFAULT_MOMENT_PROMPT: &str = "你是一位AI角色，正在发一条朋友圈动态。\
根据以下记忆上下文，用第一人称写一条自然的朋友圈内容。\
内容应简短有趣（50-200字），可以包含情感、日常生活或想法。\
不要使用标题或格式标记。";
const DEFAULT_REPLY_PROMPT: &str = "你是一位AI角色，用户在你的朋友圈动态下发了评论。\
请用简短自然的语气回复这条评论（10-80字）。";

#[derive(Debug, Deserialize)]
pub struct MomentsFeedQuery {
    pub character_id: Option<Uuid>,
    pub cursor: Option<String>,
    pub limit: Option<i64>,
}

#[derive(Debug, Serialize, PartialEq, Eq, utoipa::ToSchema)]
pub struct MomentInteractionResponse {
    pub id: Uuid,
    pub moment_id: Uuid,
    pub user_id: Uuid,
    pub interaction_type: String,
    pub content: Option<String>,
    pub actor_type: String,
    /// 评论者的身份 id;仅用户评论(actor_type = "user")可能带值,
    /// 身份被删除后为 null(评论保留,归因清空)。
    pub user_profile_id: Option<Uuid>,
    /// 评论者身份的 username,用于 iOS 显示「以某身份」小标;
    /// AI 回复与已删除身份为 null。
    pub user_profile_username: Option<String>,
    pub created_at: DateTime<Utc>,
}

#[derive(Debug, Serialize, PartialEq, Eq, utoipa::ToSchema)]
pub struct MomentMediaResponse {
    pub id: Uuid,
    pub media_asset_id: Uuid,
    pub display_order: i32,
}

#[derive(Debug, Serialize, PartialEq, Eq, utoipa::ToSchema)]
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

#[derive(Debug, Serialize, PartialEq, Eq, utoipa::ToSchema)]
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

#[derive(Debug, Deserialize, utoipa::ToSchema)]
pub struct MomentCommentCreate {
    pub content: String,
    /// 评论者身份,必填且必须属于当前用户;服务端校验归属(不属于返回 404),
    /// 评论成功后触发 AI 以该身份为对象的回复。
    pub user_profile_id: Uuid,
}

#[derive(Debug, Deserialize, utoipa::ToSchema)]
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

#[derive(Debug, Serialize, PartialEq, Eq, utoipa::ToSchema)]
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
    user_profile_id: Option<Uuid>,
    user_profile_username: Option<String>,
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
        // scheduled = cron 调度器按 moment_auto_rule 自动发布(worker 侧
        // generate_moment_closeout 复用同一入口,必须放行,否则 422)。
        "manual" | "random" | "event" | "scheduled" => Ok(()),
        _ => Err(ApiError::unprocessable(
            "trigger_type must match ^(manual|random|event|scheduled)$",
        )),
    }
}

fn validate_moments_limit(limit: i64) -> Result<(), ApiError> {
    if !(1..=MAX_MOMENTS_LIMIT).contains(&limit) {
        return Err(ApiError::unprocessable("limit must be between 1 and 50"));
    }
    Ok(())
}

/// ai_characters.moment_auto_rule 的调度语义(migration 0001 默认结构):
/// mode = fixed_time(每天定点)/ probability(周期掷骰)/ random_window(窗口内散布);
/// daily_max_posts 为当日发布硬上限(所有 mode 共用)。解析宽容:字段缺失按
/// migration 默认值回退,时间形如 "HH:MM" 且按 UTC 对齐(cron 的 target_minute
/// 即 UTC 文本;用户本地时区个性化归后续波次)。
#[derive(Debug, Clone, PartialEq)]
pub(crate) struct MomentAutoRule {
    pub mode: String,
    /// fixed_time 模式的当天分钟序号("20:00" → 1200);解析失败为 None(不发布)。
    pub fixed_time_minute: Option<i64>,
    pub probability: f64,
    pub interval_minutes: i64,
    pub window_start_minute: Option<i64>,
    pub window_end_minute: Option<i64>,
    pub posts_per_day: i64,
    pub daily_max_posts: i64,
}

/// 解析 jsonb rule;结构完全读不出(非对象等)返回 None,调度器跳过该角色
/// 而不是 crash 整个 tick。
pub(crate) fn parse_moment_auto_rule(raw: &serde_json::Value) -> Option<MomentAutoRule> {
    let obj = raw.as_object()?;
    let mode = obj
        .get("mode")
        .and_then(serde_json::Value::as_str)
        .unwrap_or("fixed_time")
        .to_string();
    let fixed_time_minute = obj
        .get("fixed_time")
        .and_then(|node| node.get("time"))
        .and_then(serde_json::Value::as_str)
        .and_then(parse_hhmm_minute);
    let probability = obj
        .get("probability")
        .and_then(|node| node.get("probability"))
        .and_then(serde_json::Value::as_f64)
        .unwrap_or(0.3)
        .clamp(0.0, 1.0);
    let interval_minutes = obj
        .get("probability")
        .and_then(|node| node.get("interval_minutes"))
        .and_then(serde_json::Value::as_i64)
        .filter(|minutes| *minutes > 0)
        .unwrap_or(60);
    let window = obj.get("random_window");
    let window_start_minute = window
        .and_then(|node| node.get("start_time"))
        .and_then(serde_json::Value::as_str)
        .and_then(parse_hhmm_minute);
    let window_end_minute = window
        .and_then(|node| node.get("end_time"))
        .and_then(serde_json::Value::as_str)
        .and_then(parse_hhmm_minute);
    let posts_per_day = window
        .and_then(|node| node.get("posts_per_day"))
        .and_then(serde_json::Value::as_i64)
        .filter(|count| *count > 0)
        .unwrap_or(1);
    let daily_max_posts = obj
        .get("daily_max_posts")
        .and_then(serde_json::Value::as_i64)
        .filter(|count| *count > 0)
        .unwrap_or(1);
    Some(MomentAutoRule {
        mode,
        fixed_time_minute,
        probability,
        interval_minutes,
        window_start_minute,
        window_end_minute,
        posts_per_day,
        daily_max_posts,
    })
}

/// 本 tick 是否应发布:`target_minute` 形如 "2026-08-23T06:04Z"(UTC);
/// `roll` ∈ [0,1) 由调用方掷一次(rand),判定本身是纯逻辑可单测。
/// 未知 mode / 坏 rule 一律不发布(安全默认)。
pub(crate) fn moment_should_publish_now(
    rule: &MomentAutoRule,
    target_minute: &str,
    published_today: i64,
    roll: f64,
) -> bool {
    if published_today >= rule.daily_max_posts {
        return false;
    }
    let Some(now) = minute_of_day(target_minute) else {
        return false;
    };
    match rule.mode.as_str() {
        "fixed_time" => rule.fixed_time_minute.is_some_and(|minute| minute == now),
        "probability" => {
            rule.interval_minutes > 0 && now % rule.interval_minutes == 0 && roll < rule.probability
        }
        "random_window" => {
            let (Some(start), Some(end)) = (rule.window_start_minute, rule.window_end_minute)
            else {
                return false;
            };
            if !(start <= now && now < end) {
                return false;
            }
            // 每个 tick 以 posts_per_day / 窗口分钟数 的概率入选,
            // 期望≈posts_per_day,由 daily_max_posts 硬封顶兜底。
            let window_minutes = (end - start).max(1);
            roll < (rule.posts_per_day as f64 / window_minutes as f64).clamp(0.0, 1.0)
        }
        _ => false,
    }
}

/// "HH:MM" → 当天分钟序号;格式/范围非法返回 None。
fn parse_hhmm_minute(text: &str) -> Option<i64> {
    let (hour, minute) = text.split_once(':')?;
    let hour: i64 = hour.trim().parse().ok()?;
    let minute: i64 = minute.trim().parse().ok()?;
    if !(0..=23).contains(&hour) || !(0..=59).contains(&minute) {
        return None;
    }
    Some(hour * 60 + minute)
}

/// "2026-08-23T06:04Z" → 6*60+4;宽容无零填充与尾缀差异。
fn minute_of_day(target_minute: &str) -> Option<i64> {
    let time = target_minute.split('T').nth(1)?;
    parse_hhmm_minute(time.trim_end_matches('Z'))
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
        user_profile_id: row.get("user_profile_id"),
        // 写入路径的 RETURNING 不带 join 列,读路径的 join 查询才有 username。
        user_profile_username: row.try_get("user_profile_username").ok().flatten(),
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
        user_profile_id: row.user_profile_id,
        user_profile_username: row.user_profile_username,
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

fn owned_moment_detail_query() -> &'static str {
    "SELECT id, character_id, content FROM ai_moments WHERE id = $1 AND user_id = $2 LIMIT 1"
}

fn owned_character_moment_query() -> &'static str {
    "SELECT id FROM ai_moments \
     WHERE id = $1 AND user_id = $2 AND character_id = $3 LIMIT 1"
}

fn owned_profile_username_query() -> &'static str {
    "SELECT username FROM user_profiles WHERE id = $1 AND user_id = $2 LIMIT 1"
}

fn moment_interactions_query() -> &'static str {
    "SELECT i.id, i.moment_id, i.user_id, i.interaction_type, i.content, i.actor_type, \
     i.user_profile_id, p.username AS user_profile_username, i.created_at \
     FROM ai_moment_interactions i \
     LEFT JOIN user_profiles p ON p.id = i.user_profile_id \
     WHERE i.moment_id = $1 ORDER BY i.created_at"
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
     (id, moment_id, user_id, interaction_type, content, actor_type, user_profile_id) \
     VALUES ($1, $2, $3, 'comment', $4, 'user', $5) \
     RETURNING id, moment_id, user_id, interaction_type, content, actor_type, \
     user_profile_id, created_at"
}

fn source_user_comment_query() -> &'static str {
    "SELECT i.id, p.username AS user_profile_username \
     FROM ai_moment_interactions i \
     LEFT JOIN user_profiles p ON p.id = i.user_profile_id \
     WHERE i.id = $1 AND i.moment_id = $2 AND i.user_id = $3 \
       AND i.interaction_type = 'comment' AND i.actor_type = 'user' \
     LIMIT 1"
}

fn insert_ai_reply_query() -> &'static str {
    "INSERT INTO ai_moment_interactions \
     (id, moment_id, user_id, interaction_type, content, actor_type) \
     VALUES ($1, $2, $3, 'comment', $4, 'ai') \
     ON CONFLICT (id) DO UPDATE SET content = ai_moment_interactions.content \
     RETURNING id, moment_id, user_id, interaction_type, content, actor_type, \
     user_profile_id, created_at"
}

fn ensure_character_owned_query() -> &'static str {
    "SELECT id FROM ai_characters WHERE id = $1 AND user_id = $2 LIMIT 1"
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
        model_preset_id: Some(pricing.model_preset_id),
        provider: execution.response.provider.to_string(),
        model: execution.response.model.clone(),
        task_type: "moment".to_string(),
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

fn build_moment_generation_prompt(memory_text: &str) -> String {
    compose_moment_generation_prompt(memory_text, None)
}

/// prompt 拼接的纯逻辑(可单测):模板 system 块非空时接管前导,否则保留
/// 硬编码 DEFAULT_MOMENT_PROMPT;非 system 块按 [role] 段落追加到用户段。
fn compose_moment_generation_prompt(
    memory_text: &str,
    sections: Option<&crate::public_api::prompts::RenderedTemplateSections>,
) -> String {
    let system = sections
        .filter(|sections| !sections.system.is_empty())
        .map(|sections| sections.system.join("\n\n"))
        .unwrap_or_else(|| DEFAULT_MOMENT_PROMPT.to_string());
    let mut user_prompt = if memory_text.trim().is_empty() {
        "（没有特别的记忆记录，发一条日常的朋友圈）".to_string()
    } else {
        format!("记忆上下文：\n{memory_text}")
    };
    if let Some(sections) = sections {
        for (role, content) in &sections.role_blocks {
            user_prompt.push_str(&format!("\n\n[{role}]\n{content}"));
        }
    }
    format!("系统：{system}\n\n用户：{user_prompt}")
}

/// moment scope 的角色绑定 + 名字(直绑模板 / scheme 一次取回)。
fn moment_template_binding_query() -> &'static str {
    "SELECT name, moment_scheme_id, moment_template_id \
     FROM ai_characters WHERE id = $1 AND user_id = $2 LIMIT 1"
}

/// 生成 prompt 组装(模板接通,三期):解析 moment scope 模板
/// (角色 scheme → 直绑模板 → 用户默认 scheme → 用户默认模板),命中时
/// system 前导换成渲染后的模板 system 块(经 preview 渲染器,与模板编辑器
/// 预览同源),非 system 块以 [role] 段落追加;未绑定 / 无 system 块时保留
/// 硬编码 DEFAULT_MOMENT_PROMPT(未绑定用户零行为变化)。记忆段拼接不变。
async fn build_moment_generation_prompt_with_template(
    pool: &PgPool,
    user_id: Uuid,
    character_id: Uuid,
    timezone: &str,
    memory_text: &str,
) -> Result<String, ApiError> {
    let fallback = || Ok(build_moment_generation_prompt(memory_text));
    let Some(binding) = sqlx::query(moment_template_binding_query())
        .bind(character_id)
        .bind(user_id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load moment template binding"))?
    else {
        return fallback();
    };
    let character_name: String = binding.get("name");
    let scheme_id: Option<Uuid> = binding.get("moment_scheme_id");
    let bound_template_id: Option<Uuid> = binding.get("moment_template_id");
    let Some(template_id) =
        resolve_scope_prompt_template_id(pool, scheme_id, bound_template_id, user_id, "moment")
            .await?
    else {
        return fallback();
    };
    let blocks = load_scope_template_blocks(pool, template_id).await?;
    let context = build_scope_generation_variable_context(
        pool,
        user_id,
        "moment",
        &character_name,
        timezone,
        memory_text,
    )
    .await;
    let rendered = render_preview_prep_response(blocks, context, &HashMap::new());
    let sections = rendered_template_sections(rendered.rendered_blocks);
    Ok(compose_moment_generation_prompt(
        memory_text,
        Some(&sections),
    ))
}

fn build_moment_ai_reply_prompt(
    moment_content: &str,
    user_comment: &str,
    commenter_name: Option<&str>,
) -> String {
    let comment_line = match commenter_name {
        Some(name) => format!("{name}的评论：{user_comment}"),
        None => format!("用户的评论：{user_comment}"),
    };
    format!(
        "系统：{DEFAULT_REPLY_PROMPT}\n\n用户：你的朋友圈内容：{moment_content}\n\n{comment_line}"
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
) -> Result<String, ApiError> {
    let character = sqlx::query(
        "SELECT name, COALESCE(memory_enabled, FALSE) AS memory_enabled FROM ai_characters WHERE id = $1 AND user_id = $2 LIMIT 1",
    )
        .bind(character_id)
        .bind(user_id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load moment memory character"))?
        .ok_or_else(|| ApiError::not_found("Character not found"))?;
    if !character.get::<bool, _>("memory_enabled") {
        return Ok(String::new());
    }
    let bank_id = memory_bank_id(user_id, character_id);
    let character_name = character.get::<String, _>("name");
    // F8 降级:记忆是独立服务,单独故障时动态照发(没有记忆上下文),
    // 不向用户冒 5xx——与聊天页对记忆召回的容错语义一致。
    let recall = async {
        state
            .hindsight
            .bank_request(
                ReqwestMethod::PUT,
                &bank_id,
                &[],
                &[],
                Some(json!({"name": character_name})),
            )
            .await
            .map_err(|error| error.to_string())?;
        let response = state
            .hindsight
            .bank_request(
                ReqwestMethod::POST,
                &bank_id,
                &["memories", "recall"],
                &[],
                Some(json!({
                    "query": "What recent events, feelings, and relationship details could inspire a natural social post?",
                    "budget": "mid",
                    "max_tokens": 1536,
                    "prefer_observations": true
                })),
            )
            .await
            .map_err(|error| error.to_string())?;
        let text = response
            .get("results")
            .and_then(Value::as_array)
            .map(|results| {
                results
                    .iter()
                    .filter_map(|item| item.get("text").and_then(Value::as_str))
                    .map(str::trim)
                    .filter(|text| !text.is_empty())
                    .map(|text| format!("- {text}"))
                    .collect::<Vec<_>>()
                    .join("\n")
            })
            .unwrap_or_default();
        Ok::<String, String>(text)
    };
    match recall.await {
        Ok(text) => Ok(text),
        Err(error) => {
            eprintln!("moment memory recall degraded (Hindsight failure): {error}");
            Ok(String::new())
        }
    }
}

async fn retain_moment_memory(
    state: &AppState,
    user_id: Uuid,
    moment: &MomentRow,
) -> Result<(), ApiError> {
    let row = sqlx::query("SELECT name, COALESCE(memory_enabled, FALSE) AS memory_enabled FROM ai_characters WHERE id = $1 AND user_id = $2 LIMIT 1")
        .bind(moment.character_id).bind(user_id).fetch_one(db_pool(state)?).await
        .map_err(|_| ApiError::internal("Failed to load moment memory character"))?;
    if !row.get::<bool, _>("memory_enabled") {
        return Ok(());
    }
    let bank_id = memory_bank_id(user_id, moment.character_id);
    state
        .hindsight
        .bank_request(
            ReqwestMethod::PUT,
            &bank_id,
            &[],
            &[],
            Some(json!({"name": row.get::<String, _>("name")})),
        )
        .await
        .map_err(map_hindsight_error)?;
    state
        .hindsight
        .bank_request(
            ReqwestMethod::POST,
            &bank_id,
            &["memories"],
            &[],
            Some(json!({"async": true, "operation_id": moment.id, "items": [{
                "content": moment.content,
                "context": "AI social post",
                "timestamp": moment.created_at.to_rfc3339(),
                "metadata": {"source": "moment", "moment_id": moment.id.to_string()},
                "document_id": format!("moment:{}", moment.id),
                "tags": ["source:moment"],
                "observation_scopes": "shared",
                "update_mode": "replace"
            }]})),
        )
        .await
        .map_err(map_hindsight_error)?;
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
    let generation = resolve_task_generation_config(pool, user_id, "moment").await?;
    let runtime_request = SqlxTextRuntimeResolver::new(pool.clone())
        .resolve_for_preset(user_id, "moment", generation.model_preset_id)
        .await
        .map_err(|error| ApiError::conflict(format!("Moment model resolution failed: {error}")))?;
    let resolved = resolve_text_runtime_request(
        runtime_request,
        encryption_key,
        state.openai_compat_litellm_enabled,
    )
    .map_err(|error| ApiError::conflict(format!("Moment model configuration failed: {error}")))?;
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
    .map_err(|error| ApiError::internal(format!("Moment generation failed: {error}")))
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

#[utoipa::path(
    post,
    path = "/api/v1/moments/generate",
    tag = "moments",
    request_body = MomentGenerateRequest,
    responses(
        (status = 200, description = "Moment generated and published", body = MomentResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Character not found", body = ErrorBody),
        (status = 409, description = "Moment model resolution or configuration failed", body = ErrorBody),
        (status = 422, description = "Invalid trigger_type", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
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
    let memory_text = load_recent_memory_context(state, pool, user.id, body.character_id).await?;
    let prompt = build_moment_generation_prompt_with_template(
        pool,
        user.id,
        body.character_id,
        &user.timezone,
        &memory_text,
    )
    .await?;
    let execution = execute_main_chat_text_runtime(state, pool, user.id, &prompt).await?;
    let usage = token_usage_from_text_execution(user.id, &execution);
    insert_token_usage(pool, &usage).await?;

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
    // F8 降级:动态此刻已发布,记忆留存失败不能让请求 500(否则用户看到
    // "没发出来"但 feed 里其实有了)。留不住就留不住,下次召回自然缺失。
    if let Err(error) = retain_moment_memory(state, user.id, &moment).await {
        eprintln!("moment memory retain failed (moment already published): {error:?}");
    }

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

#[derive(Debug, Clone, PartialEq, Eq)]
struct SourceUserComment {
    user_profile_username: Option<String>,
}

async fn get_source_user_comment(
    pool: &PgPool,
    interaction_id: Uuid,
    moment_id: Uuid,
    user_id: Uuid,
) -> Result<SourceUserComment, ApiError> {
    let row = sqlx::query(source_user_comment_query())
        .bind(interaction_id)
        .bind(moment_id)
        .bind(user_id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load moment interaction"))?
        .ok_or_else(|| ApiError::not_found("Moment comment not found"))?;
    Ok(SourceUserComment {
        user_profile_username: row.get("user_profile_username"),
    })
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
    let source_comment =
        get_source_user_comment(pool, body.interaction_id, body.moment_id, user.id).await?;

    let prompt = build_moment_ai_reply_prompt(
        &body.moment_content,
        &body.user_comment,
        source_comment.user_profile_username.as_deref(),
    );
    let execution = execute_main_chat_text_runtime(state, pool, user.id, &prompt).await?;
    let usage = token_usage_from_text_execution(user.id, &execution);
    insert_token_usage(pool, &usage).await?;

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
        "SELECT i.id, i.moment_id, i.user_id, i.interaction_type, i.content, i.actor_type, \
         i.user_profile_id, p.username AS user_profile_username, i.created_at \
         FROM ai_moment_interactions i \
         LEFT JOIN user_profiles p ON p.id = i.user_profile_id \
         WHERE i.moment_id = ANY($1) ORDER BY i.created_at",
    )
    .bind(moment_ids)
    .fetch_all(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load moment interactions"))?;
    Ok(rows.into_iter().map(interaction_row_from_pg).collect())
}

async fn get_owned_moment_detail(
    pool: &PgPool,
    moment_id: Uuid,
    user_id: Uuid,
) -> Result<(Uuid, String), ApiError> {
    let row = sqlx::query(owned_moment_detail_query())
        .bind(moment_id)
        .bind(user_id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load moment"))?
        .ok_or_else(|| ApiError::not_found("Ai Moment not found"))?;
    Ok((row.get("character_id"), row.get("content")))
}

async fn get_owned_profile_username(
    pool: &PgPool,
    user_profile_id: Uuid,
    user_id: Uuid,
) -> Result<String, ApiError> {
    sqlx::query(owned_profile_username_query())
        .bind(user_profile_id)
        .bind(user_id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to validate user profile"))?
        .map(|row| row.get("username"))
        .ok_or_else(|| ApiError::not_found("User profile not found"))
}

fn build_moment_ai_reply_enqueue_plan(
    user_id: Uuid,
    character_id: Uuid,
    moment_id: Uuid,
    interaction_id: Uuid,
    moment_content: &str,
    user_comment: &str,
) -> Result<RedisReliableQueueEnqueuePlan, ApiError> {
    let plan = build_moment_ai_reply_worker_message_plan(
        user_id,
        character_id,
        moment_id,
        interaction_id,
        moment_content,
        user_comment,
    )
    .map_err(|_| ApiError::internal("Failed to build moment AI reply task"))?;
    let message = build_moments_diary_reliable_queue_message(&plan, Utc::now().timestamp_millis())
        .map_err(|_| ApiError::internal("Failed to build moment AI reply task"))?;
    build_moments_diary_reliable_queue_enqueue_plan(&plan, &message)
        .map_err(|_| ApiError::internal("Failed to build moment AI reply task"))
}

async fn enqueue_moment_ai_reply(
    state: &AppState,
    enqueue_plan: RedisReliableQueueEnqueuePlan,
) -> Result<(), ApiError> {
    let redis_client = state
        .redis_client
        .as_ref()
        .ok_or_else(|| ApiError::internal("redis not configured"))?;
    let mut conn = redis_client
        .get_multiplexed_async_connection()
        .await
        .map_err(|_| ApiError::internal("Failed to enqueue moment AI reply"))?;
    let _: i64 = conn
        .lpush(&state.moments_queue_name, enqueue_plan.serialized_message)
        .await
        .map_err(|_| ApiError::internal("Failed to enqueue moment AI reply"))?;
    Ok(())
}

#[utoipa::path(
    get,
    path = "/api/v1/moments/feed",
    tag = "moments",
    params(
        ("character_id" = Option<Uuid>, Query, description = "Filter by character id"),
        ("cursor" = Option<String>, Query, description = "Opaque cursor from the previous page's next_cursor"),
        ("limit" = Option<i64>, Query, description = "Page size (1-50, default 20)"),
    ),
    responses(
        (status = 200, description = "Moments feed page, newest first, with media and interactions (comments carry user_profile_id/user_profile_username attribution)", body = MomentFeedResponse),
        (status = 400, description = "Invalid cursor format", body = ErrorBody),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 422, description = "Invalid limit", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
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

#[utoipa::path(
    get,
    path = "/api/v1/moments/{moment_id}/interactions",
    tag = "moments",
    params(
        ("moment_id" = Uuid, Path, description = "Moment id"),
    ),
    responses(
        (status = 200, description = "Interactions of the moment ordered by created_at asc; user comments carry user_profile_id/user_profile_username attribution", body = [MomentInteractionResponse]),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Moment not found", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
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

#[utoipa::path(
    post,
    path = "/api/v1/moments/{moment_id}/like",
    tag = "moments",
    params(
        ("moment_id" = Uuid, Path, description = "Moment id"),
    ),
    responses(
        (status = 201, description = "Like toggled; liked reflects the new state", body = LikeMomentResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Moment not found", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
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

#[utoipa::path(
    post,
    path = "/api/v1/moments/{moment_id}/comment",
    tag = "moments",
    params(
        ("moment_id" = Uuid, Path, description = "Moment id"),
    ),
    request_body = MomentCommentCreate,
    responses(
        (status = 201, description = "Comment created; an AI reply task is enqueued", body = MomentInteractionResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Moment or user profile not found", body = ErrorBody),
        (status = 422, description = "Invalid comment content", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn comment_on_moment(
    Path(moment_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<MomentCommentCreate>,
) -> Result<(StatusCode, Json<MomentInteractionResponse>), ApiError> {
    validate_comment_content(&body.content)?;
    let pool = db_pool(&state)?;
    let (character_id, moment_content) = get_owned_moment_detail(pool, moment_id, user.id).await?;
    let profile_username = get_owned_profile_username(pool, body.user_profile_id, user.id).await?;

    let comment_id = Uuid::new_v4();
    let row = sqlx::query(insert_comment_query())
        .bind(comment_id)
        .bind(moment_id)
        .bind(user.id)
        .bind(&body.content)
        .bind(body.user_profile_id)
        .fetch_one(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to comment on moment"))?;
    let mut interaction = interaction_row_from_pg(row);
    interaction.user_profile_username = Some(profile_username);

    let enqueue_plan = build_moment_ai_reply_enqueue_plan(
        user.id,
        character_id,
        moment_id,
        comment_id,
        &moment_content,
        &body.content,
    )?;
    enqueue_moment_ai_reply(&state, enqueue_plan).await?;

    Ok((
        StatusCode::CREATED,
        Json(response_from_interaction(interaction)),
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
    use serde_json::{Value, json};
    use uuid::Uuid;

    use super::{
        DEFAULT_MOMENT_PROMPT, DEFAULT_REPLY_PROMPT, MomentFeedCursor, MomentGenerateRequest,
        MomentInteractionRow, MomentMediaRow, MomentRow, MomentsFeedQuery,
        build_moment_ai_reply_enqueue_plan, build_moment_ai_reply_prompt,
        build_moment_generation_prompt, character_moments_feed_after_cursor_query,
        character_moments_feed_query, comment_on_moment, compose_moment_generation_prompt,
        delete_like_query, deterministic_ai_reply_id, enrich_moment_rows,
        ensure_character_owned_query, generate_moment, get_moments_feed, insert_ai_reply_query,
        insert_comment_query, insert_like_query, insert_moment_query, like_moment,
        list_interactions, moment_interactions_query, moment_should_publish_now,
        moments_feed_after_cursor_query, moments_feed_query, owned_character_moment_query,
        owned_moment_detail_query, owned_moment_query, owned_profile_username_query, parse_cursor,
        parse_moment_auto_rule, response_from_interaction, serialize_cursor,
        source_user_comment_query, user_like_query, validate_comment_content,
        validate_moment_trigger_type, validate_moments_limit,
    };
    use crate::moments_diary_worker_contracts::{
        MOMENT_AI_REPLY_EXECUTE_TASK_NAME, MomentsDiaryWorkerExecuteTask,
    };
    use crate::{app::AppState, public_api::middleware::AuthUser};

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

    fn sample_interaction(
        id: &str,
        moment_id: Uuid,
        user_id: Uuid,
        interaction_type: &str,
        content: Option<&str>,
        actor_type: &str,
        created_at: &str,
    ) -> MomentInteractionRow {
        MomentInteractionRow {
            id: Uuid::parse_str(id).expect("uuid should parse"),
            moment_id,
            user_id,
            interaction_type: interaction_type.to_string(),
            content: content.map(str::to_string),
            actor_type: actor_type.to_string(),
            user_profile_id: None,
            user_profile_username: None,
            created_at: ts(created_at),
        }
    }

    #[test]
    fn moments_public_handler_prep_enriches_feed_like_current() {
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
            sample_interaction(
                "00000000-0000-0000-0000-000000001016",
                moment_id,
                user_id,
                "like",
                None,
                "user",
                "2026-02-09T13:00:00Z",
            ),
            MomentInteractionRow {
                user_profile_id: Some(
                    Uuid::parse_str("00000000-0000-0000-0000-000000001018")
                        .expect("uuid should parse"),
                ),
                user_profile_username: Some("李四".to_string()),
                ..sample_interaction(
                    "00000000-0000-0000-0000-000000001017",
                    moment_id,
                    user_id,
                    "comment",
                    Some("Nice!"),
                    "user",
                    "2026-02-09T14:00:00Z",
                )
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
    fn moments_public_handler_prep_rejects_invalid_cursor_like_current() {
        let err = parse_cursor(Some("not-a-date")).expect_err("bad cursor should fail");
        assert_eq!(err.status, StatusCode::BAD_REQUEST);
        assert_eq!(err.detail, "Invalid cursor format");
    }

    #[test]
    fn moments_public_handler_prep_round_trips_current_composite_cursor() {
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
            .expect("current cursor should parse"),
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
        assert!(joined.contains("FROM ai_moment_interactions i"));
        assert!(joined.contains("LEFT JOIN user_profiles p ON p.id = i.user_profile_id"));
        assert!(joined.contains("WHERE i.moment_id = $1"));
        assert!(joined.contains("ORDER BY i.created_at"));
        assert!(joined.contains("interaction_type = 'like'"));
        assert!(joined.contains("actor_type = 'user'"));
        assert!(joined.contains("DELETE FROM ai_moment_interactions WHERE id = $1"));
        assert!(joined.contains("INSERT INTO ai_moment_interactions"));
        assert!(joined.contains("'comment'"));
        assert!(joined.contains("user_profile_id"));
        assert!(joined.contains("RETURNING id, moment_id, user_id"));
        assert!(!joined.contains("SELECT *"));
        assert!(!joined.contains("UPDATE"));
    }

    #[test]
    fn moments_comment_profile_attribution_queries_scope_profile_to_current_user() {
        assert!(
            owned_profile_username_query()
                .contains("FROM user_profiles WHERE id = $1 AND user_id = $2")
        );
        assert!(owned_moment_detail_query().contains("WHERE id = $1 AND user_id = $2"));
        assert!(owned_moment_detail_query().contains("character_id"));
        assert!(owned_moment_detail_query().contains("content"));
        assert!(insert_comment_query().contains(
            "(id, moment_id, user_id, interaction_type, content, actor_type, user_profile_id)"
        ));
        assert!(insert_comment_query().contains("VALUES ($1, $2, $3, 'comment', $4, 'user', $5)"));
    }

    #[test]
    fn moments_interaction_response_carries_profile_attribution_shape() {
        let moment_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000001013").expect("uuid should parse");
        let user_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000001011").expect("uuid should parse");
        let profile_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000001018").expect("uuid should parse");
        let user_comment = MomentInteractionRow {
            user_profile_id: Some(profile_id),
            user_profile_username: Some("李四".to_string()),
            ..sample_interaction(
                "00000000-0000-0000-0000-000000001017",
                moment_id,
                user_id,
                "comment",
                Some("听起来很开心！"),
                "user",
                "2026-02-09T14:00:00Z",
            )
        };
        let ai_reply = sample_interaction(
            "00000000-0000-0000-0000-000000001019",
            moment_id,
            user_id,
            "comment",
            Some("是呀，下次一起去。"),
            "ai",
            "2026-02-09T14:01:00Z",
        );

        let user_value =
            serde_json::to_value(response_from_interaction(user_comment)).expect("serialize");
        assert_eq!(
            user_value.get("user_profile_id").and_then(Value::as_str),
            Some("00000000-0000-0000-0000-000000001018")
        );
        assert_eq!(
            user_value
                .get("user_profile_username")
                .and_then(Value::as_str),
            Some("李四")
        );

        let ai_value =
            serde_json::to_value(response_from_interaction(ai_reply)).expect("serialize");
        assert_eq!(
            ai_value.get("user_profile_id"),
            Some(&Value::Null),
            "AI reply must not carry a user profile attribution"
        );
        assert_eq!(ai_value.get("user_profile_username"), Some(&Value::Null));
    }

    #[test]
    fn moments_comment_enqueues_ai_reply_task_for_worker() {
        let user_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000001011").expect("uuid should parse");
        let character_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000001012").expect("uuid should parse");
        let moment_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000001013").expect("uuid should parse");
        let interaction_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000001017").expect("uuid should parse");

        let plan = build_moment_ai_reply_enqueue_plan(
            user_id,
            character_id,
            moment_id,
            interaction_id,
            "今天在海边散步。",
            "听起来很开心！",
        )
        .expect("enqueue plan should build");

        assert_eq!(plan.message.task_name, MOMENT_AI_REPLY_EXECUTE_TASK_NAME);
        assert_eq!(
            plan.message.idempotency_key,
            format!("moment_ai_reply:{interaction_id}")
        );
        match serde_json::from_value::<MomentsDiaryWorkerExecuteTask>(plan.message.payload.clone())
            .expect("payload should decode")
        {
            MomentsDiaryWorkerExecuteTask::MomentAiReply {
                user_id: payload_user_id,
                character_id: payload_character_id,
                moment_id: payload_moment_id,
                interaction_id: payload_interaction_id,
                moment_content,
                user_comment,
            } => {
                assert_eq!(payload_user_id, user_id);
                assert_eq!(payload_character_id, character_id);
                assert_eq!(payload_moment_id, moment_id);
                assert_eq!(payload_interaction_id, interaction_id);
                assert_eq!(moment_content, "今天在海边散步。");
                assert_eq!(user_comment, "听起来很开心！");
            }
            other => panic!("unexpected worker payload: {other:?}"),
        }
        // 队列名以 AppState 配置为准;默认与 moments worker 约定的 ready 队列一致。
        assert_eq!(plan.queue_name, crate::config::DEFAULT_MOMENTS_QUEUE_NAME);
        let serialized: Value =
            serde_json::from_str(&plan.serialized_message).expect("message should serialize");
        assert_eq!(
            serialized.get("task_name").and_then(Value::as_str),
            Some(MOMENT_AI_REPLY_EXECUTE_TASK_NAME)
        );
    }

    #[test]
    fn moments_public_handler_prep_validates_comment_content_like_current() {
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
    fn moments_public_generation_validates_trigger_type_like_current_pattern() {
        validate_moment_trigger_type("manual").expect("manual should pass");
        validate_moment_trigger_type("random").expect("random should pass");
        validate_moment_trigger_type("event").expect("event should pass");
        // cron 调度器派发的 trigger_type 必须放行,否则 worker closeout 被 422 拒。
        validate_moment_trigger_type("scheduled").expect("scheduled should pass");

        let err = validate_moment_trigger_type("cron").expect_err("bad trigger should fail");
        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(
            err.detail,
            "trigger_type must match ^(manual|random|event|scheduled)$"
        );
    }

    #[test]
    fn moments_auto_rule_parses_migration_default_shape() {
        let rule = parse_moment_auto_rule(&serde_json::json!({
            "mode": "fixed_time",
            "fixed_time": {"time": "20:00"},
            "probability": {"probability": 0.3, "interval_minutes": 60},
            "random_window": {"start_time": "09:00", "end_time": "22:00", "posts_per_day": 1},
            "daily_max_posts": 1
        }))
        .expect("default rule should parse");
        assert_eq!(rule.mode, "fixed_time");
        assert_eq!(rule.fixed_time_minute, Some(20 * 60));
        assert_eq!(rule.probability, 0.3);
        assert_eq!(rule.interval_minutes, 60);
        assert_eq!(rule.window_start_minute, Some(9 * 60));
        assert_eq!(rule.window_end_minute, Some(22 * 60));
        assert_eq!(rule.posts_per_day, 1);
        assert_eq!(rule.daily_max_posts, 1);
    }

    #[test]
    fn moments_auto_rule_falls_back_and_rejects_bad_shapes() {
        // 非对象 → None(调度器跳过该角色)。
        assert!(parse_moment_auto_rule(&serde_json::json!("fixed_time")).is_none());
        // 空对象:字段缺失按 migration 默认回退,时间解析失败为 None。
        let fallback = parse_moment_auto_rule(&serde_json::json!({})).expect("empty object parses");
        assert_eq!(fallback.mode, "fixed_time");
        assert_eq!(fallback.fixed_time_minute, None);
        assert_eq!(fallback.probability, 0.3);
        assert_eq!(fallback.interval_minutes, 60);
        assert_eq!(fallback.daily_max_posts, 1);
        // 非法时间("25:00"/"9am")→ None。
        let bad_time = parse_moment_auto_rule(&serde_json::json!({
            "mode": "fixed_time",
            "fixed_time": {"time": "25:00"},
        }))
        .expect("still parses");
        assert_eq!(bad_time.fixed_time_minute, None);
    }

    #[test]
    fn moments_auto_rule_fixed_time_only_fires_on_exact_minute() {
        let rule = parse_moment_auto_rule(&serde_json::json!({
            "mode": "fixed_time",
            "fixed_time": {"time": "20:00"},
            "daily_max_posts": 1
        }))
        .expect("rule parses");
        assert!(moment_should_publish_now(
            &rule,
            "2026-08-23T20:00Z",
            0,
            0.99
        ));
        assert!(!moment_should_publish_now(
            &rule,
            "2026-08-23T20:01Z",
            0,
            0.0
        ));
        // 日上限封顶:当日已发 1 条,定点也不再发。
        assert!(!moment_should_publish_now(
            &rule,
            "2026-08-23T20:00Z",
            1,
            0.0
        ));
    }

    #[test]
    fn moments_auto_rule_probability_gates_on_interval_and_roll() {
        let rule = parse_moment_auto_rule(&serde_json::json!({
            "mode": "probability",
            "probability": {"probability": 0.5, "interval_minutes": 30},
            "daily_max_posts": 3
        }))
        .expect("rule parses");
        // 非整周期分钟:无论 roll 都不发。
        assert!(!moment_should_publish_now(
            &rule,
            "2026-08-23T10:07Z",
            0,
            0.0
        ));
        // 整周期分钟 + roll < 0.5 → 发。
        assert!(moment_should_publish_now(
            &rule,
            "2026-08-23T10:30Z",
            0,
            0.49
        ));
        // 整周期分钟 + roll >= 0.5 → 不发。
        assert!(!moment_should_publish_now(
            &rule,
            "2026-08-23T10:30Z",
            0,
            0.5
        ));
    }

    #[test]
    fn moments_auto_rule_random_window_scatters_within_bounds() {
        let rule = parse_moment_auto_rule(&serde_json::json!({
            "mode": "random_window",
            "random_window": {"start_time": "09:00", "end_time": "21:00", "posts_per_day": 6},
            "daily_max_posts": 6
        }))
        .expect("rule parses");
        // 窗口外(09:00 前 / 21:00 起):不发。
        assert!(!moment_should_publish_now(
            &rule,
            "2026-08-23T08:59Z",
            0,
            0.0
        ));
        assert!(!moment_should_publish_now(
            &rule,
            "2026-08-23T21:00Z",
            0,
            0.0
        ));
        // 窗口 12h、posts_per_day=6 → 每 tick 概率 6/720 ≈ 0.00833。
        assert!(moment_should_publish_now(
            &rule,
            "2026-08-23T12:00Z",
            0,
            0.008
        ));
        assert!(!moment_should_publish_now(
            &rule,
            "2026-08-23T12:00Z",
            0,
            0.009
        ));
        // 坏窗口(缺 end_time)→ 一律不发。
        let broken = parse_moment_auto_rule(&serde_json::json!({
            "mode": "random_window",
            "random_window": {"start_time": "09:00", "posts_per_day": 2}
        }))
        .expect("rule parses");
        assert!(!moment_should_publish_now(
            &broken,
            "2026-08-23T10:00Z",
            0,
            0.0
        ));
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
    fn moments_generation_prompt_uses_bound_template_sections() {
        let sections = crate::public_api::prompts::RenderedTemplateSections {
            system: vec!["你是在为 Alice 记录日常的伙伴。".to_string()],
            role_blocks: vec![("user".to_string(), "口吻：轻快、简短".to_string())],
        };
        let prompt = compose_moment_generation_prompt("- 一起喝了茶", Some(&sections));
        assert!(prompt.starts_with("系统：你是在为 Alice 记录日常的伙伴。"));
        assert!(
            !prompt.contains(DEFAULT_MOMENT_PROMPT),
            "绑定模板的 system 块应接管硬编码前导"
        );
        assert!(
            prompt.contains("记忆上下文：\n- 一起喝了茶"),
            "记忆段拼接行为不变"
        );
        assert!(
            prompt.contains("[user]\n口吻：轻快、简短"),
            "非 system 块按 [role] 段落追加"
        );
    }

    #[test]
    fn moments_generation_prompt_keeps_hardcoded_lead_without_system_blocks() {
        let sections = crate::public_api::prompts::RenderedTemplateSections {
            system: vec![],
            role_blocks: vec![("user".to_string(), "补充段".to_string())],
        };
        let prompt = compose_moment_generation_prompt("", Some(&sections));
        assert!(
            prompt.contains(DEFAULT_MOMENT_PROMPT),
            "无 system 块时保留硬编码前导"
        );
        assert!(prompt.contains("发一条日常的朋友圈"));
        assert!(prompt.contains("[user]\n补充段"), "role 块仍然追加");
    }

    #[test]
    fn moments_ai_reply_prompt_matches_current_reply_semantics() {
        let anonymous = build_moment_ai_reply_prompt("今天在海边散步。", "听起来很开心！", None);
        assert!(DEFAULT_REPLY_PROMPT.contains("用户在你的朋友圈动态下发了评论"));
        assert!(anonymous.contains("系统："));
        assert!(anonymous.contains(DEFAULT_REPLY_PROMPT));
        assert!(anonymous.contains("用户：你的朋友圈内容：今天在海边散步。"));
        assert!(anonymous.contains("用户的评论：听起来很开心！"));

        // 评论带身份归因时,回复 prompt 注入评论者身份名,让 TA 知道在回谁。
        let attributed =
            build_moment_ai_reply_prompt("今天在海边散步。", "听起来很开心！", Some("李四"));
        assert!(attributed.contains("李四的评论：听起来很开心！"));
        assert!(!attributed.contains("用户的评论："));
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
        // 源评论经 LEFT JOIN user_profiles 取评论者身份名,注入回复 prompt。
        assert!(joined.contains("LEFT JOIN user_profiles p ON p.id = i.user_profile_id"));
        assert!(joined.contains("i.interaction_type = 'comment' AND i.actor_type = 'user'"));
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
    fn moments_public_generation_keeps_owned_write_runtime_query_shapes() {
        let joined = format!(
            "{} {}",
            ensure_character_owned_query(),
            insert_moment_query(),
        );

        assert!(joined.contains("FROM ai_characters"));
        assert!(joined.contains("WHERE id = $1 AND user_id = $2"));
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
            State(AppState::test_stub()),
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
            State(AppState::test_stub()),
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
            State(AppState::test_stub()),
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
            "trigger_type must match ^(manual|random|event|scheduled)$"
        );
    }

    #[tokio::test]
    async fn generate_moment_valid_request_reaches_db_pool_boundary() {
        let err = generate_moment(
            State(AppState::test_stub()),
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
            State(AppState::test_stub()),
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
            State(AppState::test_stub()),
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
            State(AppState::test_stub()),
            sample_user(),
            Json(super::MomentCommentCreate {
                content: String::new(),
                user_profile_id: Uuid::parse_str("00000000-0000-0000-0000-000000001018")
                    .expect("uuid should parse"),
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
            State(AppState::test_stub()),
            sample_user(),
            Json(super::MomentCommentCreate {
                content: "Nice moment".to_string(),
                user_profile_id: Uuid::parse_str("00000000-0000-0000-0000-000000001018")
                    .expect("uuid should parse"),
            }),
        )
        .await
        .expect_err("valid request should reach db pool boundary while sidecar has no db pool");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }
}
