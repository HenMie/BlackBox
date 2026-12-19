use axum::{
    Json,
    extract::{Path, Query, State},
    http::{HeaderMap, StatusCode},
};
use chrono::{DateTime, Utc};
use reqwest::Method as ReqwestMethod;
use serde::{Deserialize, Serialize};
use serde_json::json;
use sqlx::{PgPool, Row};
use std::collections::{HashMap, HashSet};
use uuid::Uuid;

use super::{
    calendar::{CalendarPromptContext, load_calendar_prompt_context, parse_local_date_from_system},
    error::{ApiError, ErrorBody},
    idempotency,
    middleware::AuthUser,
    prompts::{
        blocks_reference_calendar_variables, build_preview_system_context,
        build_scope_generation_variable_context, load_scope_template_blocks,
        render_preview_prep_response, rendered_template_sections, resolve_scope_prompt_template_id,
    },
};
use crate::social_tasks::{SocialGenerationTask, SocialTaskKind, SubmitSocialTask, submit_task};
use crate::{app::AppState, hindsight::memory_bank_id};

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
    /// 新评论保留发送时身份 id；无任务快照的历史评论使用仍可查的身份关联。
    pub user_profile_id: Option<Uuid>,
    /// 新评论使用发送时 username，不随身份改名/删除变化；历史评论使用现有归因。
    pub user_profile_username: Option<String>,
    pub created_at: DateTime<Utc>,
    pub reply_task_id: Option<Uuid>,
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
    /// Author of the moment: "user" when trigger_type == "user", otherwise "character".
    pub author_type: String,
    pub published_at: DateTime<Utc>,
    pub created_at: DateTime<Utc>,
    pub media: Vec<MomentMediaResponse>,
    pub interactions: Vec<MomentInteractionResponse>,
    pub like_count: i64,
    pub comment_count: i64,
    pub user_liked: bool,
    pub memory_sync_status: String,
    pub memory_operation_id: Option<Uuid>,
    pub memory_sync_error: Option<String>,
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
#[serde(deny_unknown_fields)]
pub struct MomentLikeUpdate {
    pub liked: bool,
}

#[derive(Debug, Deserialize, Serialize, utoipa::ToSchema)]
#[serde(deny_unknown_fields)]
pub struct MomentGenerateRequest {
    pub character_id: Uuid,
    #[serde(default = "default_moment_trigger_type")]
    pub trigger_type: String,
}

const MAX_USER_MOMENT_MEDIA: usize = 9;

#[derive(Debug, Deserialize, utoipa::ToSchema)]
#[serde(deny_unknown_fields)]
pub struct UserMomentCreateRequest {
    pub character_id: Uuid,
    pub content: String,
    #[serde(default)]
    pub media_asset_ids: Option<Vec<Uuid>>,
    #[serde(default)]
    pub user_profile_id: Option<Uuid>,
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
    memory_sync_status: String,
    memory_operation_id: Option<Uuid>,
    memory_sync_error: Option<String>,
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
    reply_task_id: Option<Uuid>,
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
    if trigger_type == "manual" {
        Ok(())
    } else {
        Err(ApiError::unprocessable(
            "Manual generation requires trigger_type = manual",
        ))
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
        memory_sync_status: row.get("memory_sync_status"),
        memory_operation_id: row.get("memory_operation_id"),
        memory_sync_error: row.get("memory_sync_error"),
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
        user_profile_username: row.get("user_profile_username"),
        reply_task_id: row.get("reply_task_id"),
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
        reply_task_id: row.reply_task_id,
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
    "SELECT id, user_id, character_id, content, trigger_type, published_at, created_at, memory_sync_status, memory_operation_id, memory_sync_error \
     FROM ai_moments \
     WHERE user_id = $1 AND character_id = $2 \
       AND (published_at < $3 OR (published_at = $3 AND id < $4)) \
     ORDER BY published_at DESC, id DESC LIMIT $5"
}

fn character_moments_feed_query() -> &'static str {
    "SELECT id, user_id, character_id, content, trigger_type, published_at, created_at, memory_sync_status, memory_operation_id, memory_sync_error \
     FROM ai_moments \
     WHERE user_id = $1 AND character_id = $2 \
     ORDER BY published_at DESC, id DESC LIMIT $3"
}

fn moments_feed_after_cursor_query() -> &'static str {
    "SELECT id, user_id, character_id, content, trigger_type, published_at, created_at, memory_sync_status, memory_operation_id, memory_sync_error \
     FROM ai_moments \
     WHERE user_id = $1 \
       AND (published_at < $2 OR (published_at = $2 AND id < $3)) \
     ORDER BY published_at DESC, id DESC LIMIT $4"
}

fn moments_feed_query() -> &'static str {
    "SELECT id, user_id, character_id, content, trigger_type, published_at, created_at, memory_sync_status, memory_operation_id, memory_sync_error \
     FROM ai_moments \
     WHERE user_id = $1 ORDER BY published_at DESC, id DESC LIMIT $2"
}

fn owned_moment_query() -> &'static str {
    "SELECT id FROM ai_moments WHERE id = $1 AND user_id = $2 LIMIT 1"
}

fn owned_moment_detail_query() -> &'static str {
    "SELECT id, character_id, content FROM ai_moments WHERE id = $1 AND user_id = $2 LIMIT 1"
}

fn owned_profile_username_query() -> &'static str {
    "SELECT username FROM user_profiles WHERE id = $1 AND user_id = $2 LIMIT 1"
}

fn interaction_select_query() -> &'static str {
    "SELECT i.id, i.moment_id, i.user_id, i.interaction_type, i.content, i.actor_type, \
     CASE WHEN t.job_id IS NOT NULL THEN (t.input_snapshot->'request'->>'user_profile_id')::uuid \
          ELSE i.user_profile_id END AS user_profile_id, \
     CASE WHEN t.job_id IS NOT NULL THEN t.input_snapshot->'request'->>'profile_username' \
          ELSE p.username END AS user_profile_username, t.job_id AS reply_task_id, i.created_at \
     FROM ai_moment_interactions i \
     LEFT JOIN user_profiles p ON p.id = i.user_profile_id \
     LEFT JOIN social_generation_tasks t ON t.source_interaction_id = i.id AND t.user_id = i.user_id"
}

fn moment_interactions_query() -> String {
    format!(
        "{} WHERE i.moment_id = $1 ORDER BY i.created_at, i.id",
        interaction_select_query()
    )
}

fn delete_like_query() -> &'static str {
    "DELETE FROM ai_moment_interactions \
     WHERE moment_id = $1 AND user_id = $2 AND interaction_type = 'like' AND actor_type = 'user'"
}

fn insert_like_query() -> &'static str {
    "INSERT INTO ai_moment_interactions \
     (id, moment_id, user_id, interaction_type, actor_type) \
     SELECT $1, $2, $3, 'like', 'user' WHERE NOT EXISTS ( \
       SELECT 1 FROM ai_moment_interactions WHERE moment_id = $2 AND user_id = $3 \
       AND interaction_type = 'like' AND actor_type = 'user')"
}

fn insert_comment_query() -> &'static str {
    "INSERT INTO ai_moment_interactions \
     (id, moment_id, user_id, interaction_type, content, actor_type, user_profile_id) \
     VALUES ($1, $2, $3, 'comment', $4, 'user', $5) \
     RETURNING id, moment_id, user_id, interaction_type, content, actor_type, \
     user_profile_id, created_at, NULL::text AS user_profile_username, NULL::uuid AS reply_task_id"
}

pub(crate) fn insert_ai_reply_query() -> &'static str {
    "INSERT INTO ai_moment_interactions \
     (id, moment_id, user_id, interaction_type, content, actor_type) \
     VALUES ($1, $2, $3, 'comment', $4, 'ai') \
     ON CONFLICT (id) DO UPDATE SET content = ai_moment_interactions.content \
     RETURNING id, moment_id, user_id, interaction_type, content, actor_type, \
     user_profile_id, created_at, NULL::text AS user_profile_username, NULL::uuid AS reply_task_id"
}

pub(crate) fn insert_moment_query() -> &'static str {
    "INSERT INTO ai_moments (id, user_id, character_id, content, trigger_type) \
     VALUES ($1, $2, $3, $4, $5) \
     RETURNING id, user_id, character_id, content, trigger_type, published_at, created_at, memory_sync_status, memory_operation_id, memory_sync_error"
}

fn author_type_for_trigger(trigger_type: &str) -> String {
    if trigger_type == "user" {
        "user".to_string()
    } else {
        "character".to_string()
    }
}

fn normalize_and_validate_user_moment(
    content: &str,
    media_asset_ids: Option<&[Uuid]>,
) -> Result<(String, Vec<Uuid>), ApiError> {
    let trimmed = content.trim();
    validate_comment_content(trimmed)?;
    let mut unique_ids = Vec::new();
    if let Some(ids) = media_asset_ids {
        if ids.len() > MAX_USER_MOMENT_MEDIA {
            return Err(ApiError::unprocessable(
                "media_asset_ids must contain at most 9 items",
            ));
        }
        for id in ids {
            if !unique_ids.contains(id) {
                unique_ids.push(*id);
            }
        }
    }
    Ok((trimmed.to_string(), unique_ids))
}

fn owned_character_query() -> &'static str {
    "SELECT id FROM ai_characters WHERE id = $1 AND user_id = $2 LIMIT 1"
}

fn owned_media_assets_query() -> &'static str {
    "SELECT id FROM media_assets WHERE user_id = $1 AND id = ANY($2)"
}

fn insert_moment_media_query() -> &'static str {
    "INSERT INTO ai_moment_media (id, moment_id, media_asset_id, display_order) \
     VALUES ($1, $2, $3, $4) \
     RETURNING id, moment_id, media_asset_id, display_order"
}

fn delete_owned_moment_query() -> &'static str {
    "DELETE FROM ai_moments WHERE id = $1 AND user_id = $2 RETURNING id"
}

fn delete_owned_interaction_query() -> &'static str {
    "DELETE FROM ai_moment_interactions i \
     USING ai_moments m \
     WHERE i.id = $1 AND i.moment_id = $2 AND m.id = i.moment_id \
       AND i.user_id = $3 AND m.user_id = $3 \
     RETURNING i.id"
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

#[cfg(test)]
fn build_moment_generation_prompt(memory_text: &str) -> String {
    compose_moment_generation_prompt(memory_text, None, None)
}

/// prompt 拼接的纯逻辑(可单测):模板 system 块非空时接管前导,否则保留
/// 硬编码 DEFAULT_MOMENT_PROMPT;非 system 块按 [role] 段落追加到用户段。
fn compose_moment_generation_prompt(
    memory_text: &str,
    sections: Option<&crate::public_api::prompts::RenderedTemplateSections>,
    calendar_reminder: Option<&str>,
) -> String {
    let mut system = sections
        .filter(|sections| !sections.system.is_empty())
        .map(|sections| sections.system.join("\n\n"))
        .unwrap_or_else(|| DEFAULT_MOMENT_PROMPT.to_string());
    if let Some(reminder) = calendar_reminder
        .map(str::trim)
        .filter(|value| !value.is_empty())
    {
        system.push_str("\n\n");
        system.push_str(reminder);
    }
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
pub(crate) async fn build_moment_generation_prompt_with_template(
    pool: &PgPool,
    user_id: Uuid,
    character_id: Uuid,
    timezone: &str,
    memory_text: &str,
) -> Result<String, ApiError> {
    let local_date = build_preview_system_context(pool, timezone)
        .await
        .ok()
        .and_then(|system| parse_local_date_from_system(&system));
    let calendar_context = match local_date {
        Some(date) => load_calendar_prompt_context(pool, user_id, character_id, date).await,
        None => CalendarPromptContext::default(),
    };
    let fallback = || {
        Ok(compose_moment_generation_prompt(
            memory_text,
            None,
            calendar_context.gentle_reminder_block().as_deref(),
        ))
    };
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
    let references_calendar = blocks_reference_calendar_variables(&blocks);
    let context = build_scope_generation_variable_context(
        pool,
        user_id,
        "moment",
        &character_name,
        timezone,
        memory_text,
        Some(&calendar_context),
    )
    .await;
    let rendered = render_preview_prep_response(blocks, context, &HashMap::new());
    let sections = rendered_template_sections(rendered.rendered_blocks);
    let auto_reminder = (!references_calendar)
        .then(|| calendar_context.gentle_reminder_block())
        .flatten();
    Ok(compose_moment_generation_prompt(
        memory_text,
        Some(&sections),
        auto_reminder.as_deref(),
    ))
}

pub(crate) fn build_moment_ai_reply_prompt(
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

pub(crate) fn deterministic_ai_reply_id(source_interaction_id: Uuid) -> Uuid {
    let mut bytes = *source_interaction_id.as_bytes();
    bytes[0] ^= 0xA1;
    bytes[1] ^= 0x1A;
    bytes[2] ^= 0x52;
    bytes[3] ^= 0xE5;
    bytes[6] = (bytes[6] & 0x0F) | 0x40;
    bytes[8] = (bytes[8] & 0x3F) | 0x80;
    Uuid::from_bytes(bytes)
}

pub(crate) async fn load_recent_memory_context(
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
        .map_err(|error| {
            ApiError::with_code(
                StatusCode::SERVICE_UNAVAILABLE,
                "memory_recall_failed",
                error.public_detail(),
            )
        })?;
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
            .map_err(|error| ApiError::with_code(StatusCode::SERVICE_UNAVAILABLE,"memory_recall_failed",error.public_detail()))?;
    crate::hindsight::recall_context_text(response).map_err(|error| {
        ApiError::with_code(
            StatusCode::BAD_GATEWAY,
            "memory_recall_invalid",
            error.public_detail(),
        )
    })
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
        .map(|moment| {
            let author_type = author_type_for_trigger(&moment.trigger_type);
            MomentResponse {
                id: moment.id,
                user_id: moment.user_id,
                character_id: moment.character_id,
                content: moment.content,
                trigger_type: moment.trigger_type,
                author_type,
                published_at: moment.published_at,
                created_at: moment.created_at,
                media: media_map.remove(&moment.id).unwrap_or_default(),
                interactions: interaction_map.remove(&moment.id).unwrap_or_default(),
                like_count: *like_counts.get(&moment.id).unwrap_or(&0),
                comment_count: *comment_counts.get(&moment.id).unwrap_or(&0),
                user_liked: user_likes.contains(&moment.id),
                memory_sync_status: moment.memory_sync_status,
                memory_operation_id: moment.memory_operation_id,
                memory_sync_error: moment.memory_sync_error,
            }
        })
        .collect()
}

#[utoipa::path(
    post,
    path = "/api/v1/moments",
    tag = "moments",
    request_body = UserMomentCreateRequest,
    responses(
        (status = 201, description = "User-authored moment created", body = MomentResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Character, user profile, or media asset not found", body = ErrorBody),
        (status = 422, description = "Invalid content or media count", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn create_user_moment(
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<UserMomentCreateRequest>,
) -> Result<(StatusCode, Json<MomentResponse>), ApiError> {
    let (content, media_ids) =
        normalize_and_validate_user_moment(&body.content, body.media_asset_ids.as_deref())?;
    let pool = db_pool(&state)?;
    let character_exists = sqlx::query(owned_character_query())
        .bind(body.character_id)
        .bind(user.id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to validate character"))?
        .is_some();
    if !character_exists {
        return Err(ApiError::not_found("Character not found"));
    }
    if let Some(profile_id) = body.user_profile_id {
        let _ = get_owned_profile_username(pool, profile_id, user.id).await?;
    }
    if !media_ids.is_empty() {
        let found_ids: Vec<Uuid> = sqlx::query_scalar(owned_media_assets_query())
            .bind(user.id)
            .bind(&media_ids)
            .fetch_all(pool)
            .await
            .map_err(|_| ApiError::internal("Failed to validate media assets"))?;
        if found_ids.len() != media_ids.len() {
            return Err(ApiError::not_found("Media asset not found"));
        }
    }

    let moment_id = Uuid::new_v4();
    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to start moment creation"))?;
    let moment_row = sqlx::query(insert_moment_query())
        .bind(moment_id)
        .bind(user.id)
        .bind(body.character_id)
        .bind(&content)
        .bind("user")
        .fetch_one(tx.as_mut())
        .await
        .map_err(|_| ApiError::internal("Failed to create moment"))?;
    let mut media_rows = Vec::with_capacity(media_ids.len());
    for (index, asset_id) in media_ids.iter().enumerate() {
        let media_row = sqlx::query(insert_moment_media_query())
            .bind(Uuid::new_v4())
            .bind(moment_id)
            .bind(*asset_id)
            .bind(index as i32)
            .fetch_one(tx.as_mut())
            .await
            .map_err(|_| ApiError::internal("Failed to attach moment media"))?;
        media_rows.push(media_row_from_pg(media_row));
    }
    crate::social_memory::enqueue(
        &mut tx,
        user.id,
        body.character_id,
        SocialTaskKind::Moment,
        moment_id,
        Utc::now(),
    )
    .await?;
    // Re-read the moment inside tx to reflect the updated memory_sync_status.
    let updated_row = sqlx::query(
        "SELECT id, user_id, character_id, content, trigger_type, published_at, created_at, \
                memory_sync_status, memory_operation_id, memory_sync_error \
         FROM ai_moments WHERE id = $1 AND user_id = $2",
    )
    .bind(moment_id)
    .bind(user.id)
    .fetch_one(tx.as_mut())
    .await
    .map_err(|_| ApiError::internal("Failed to load created moment"))?;
    let _ = moment_row;
    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to commit moment creation"))?;

    let response = enrich_moment_rows(
        vec![moment_row_from_pg(updated_row)],
        media_rows,
        Vec::new(),
        user.id,
    )
    .pop()
    .ok_or_else(|| ApiError::internal("Failed to build created moment response"))?;
    Ok((StatusCode::CREATED, Json(response)))
}

#[utoipa::path(
    delete,
    path = "/api/v1/moments/{moment_id}",
    tag = "moments",
    params(("moment_id" = Uuid, Path, description = "Moment id")),
    responses(
        (status = 204, description = "Moment deleted"),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Moment not found", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn delete_moment(
    Path(moment_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<StatusCode, ApiError> {
    let pool = db_pool(&state)?;
    let deleted = sqlx::query(delete_owned_moment_query())
        .bind(moment_id)
        .bind(user.id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to delete moment"))?;
    if deleted.is_none() {
        return Err(ApiError::not_found("Moment not found"));
    }
    Ok(StatusCode::NO_CONTENT)
}

#[utoipa::path(
    delete,
    path = "/api/v1/moments/{moment_id}/interactions/{interaction_id}",
    tag = "moments",
    params(
        ("moment_id" = Uuid, Path, description = "Moment id"),
        ("interaction_id" = Uuid, Path, description = "Interaction id"),
    ),
    responses(
        (status = 204, description = "Interaction deleted"),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Moment or interaction not found", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn delete_moment_interaction(
    Path((moment_id, interaction_id)): Path<(Uuid, Uuid)>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<StatusCode, ApiError> {
    let pool = db_pool(&state)?;
    let deleted = sqlx::query(delete_owned_interaction_query())
        .bind(interaction_id)
        .bind(moment_id)
        .bind(user.id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to delete moment interaction"))?;
    if deleted.is_none() {
        return Err(ApiError::not_found("Moment interaction not found"));
    }
    Ok(StatusCode::NO_CONTENT)
}

#[utoipa::path(
    post,
    path = "/api/v1/moments/generate",
    tag = "moments",
    request_body = MomentGenerateRequest,
    params(("Idempotency-Key" = String, Header, description = "Stable key for this generation request")),
    responses(
        (status = 202, description = "Persistent moment task accepted or replayed", body = SocialGenerationTask),
        (status = 400, description = "Missing or invalid idempotency key", body = ErrorBody),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Character not found", body = ErrorBody),
        (status = 409, description = "Idempotency key parameter conflict", body = ErrorBody),
        (status = 422, description = "Invalid trigger_type", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn generate_moment(
    State(state): State<AppState>,
    user: AuthUser,
    headers: HeaderMap,
    Json(body): Json<MomentGenerateRequest>,
) -> Result<(StatusCode, Json<SocialGenerationTask>), ApiError> {
    validate_moment_trigger_type(&body.trigger_type)?;
    let key = idempotency::required_key(&headers)?;
    let pool = db_pool(&state)?;
    let mut tx = pool.begin().await?;
    let task = submit_task(
        &mut tx,
        &SubmitSocialTask {
            user_id: user.id,
            character_id: body.character_id,
            kind: SocialTaskKind::Moment,
            business_key: format!("manual:{key}"),
            target_date: None,
            source_interaction_id: None,
            input: serde_json::to_value(&body)
                .map_err(|_| ApiError::internal("Failed to encode moment request"))?,
        },
        &key,
        Utc::now(),
    )
    .await?;
    tx.commit().await?;
    crate::social_worker::notify_task_best_effort(&state, &task).await;
    Ok((StatusCode::ACCEPTED, Json(task)))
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
    let query = format!(
        "{} WHERE i.moment_id = ANY($1) ORDER BY i.created_at, i.id",
        interaction_select_query()
    );
    let rows = sqlx::query(&query)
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

#[utoipa::path(get,path="/api/v1/moments/{moment_id}",tag="moments",
    params(("moment_id"=Uuid,Path)),
    responses((status=200,description="Owned moment and interactions",body=MomentResponse),
        (status=401,description="Unauthenticated",body=ErrorBody),
        (status=404,description="Moment not found",body=ErrorBody)),security(("bearer_auth"=[])))]
pub async fn get_moment(
    Path(id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<MomentResponse>, ApiError> {
    let pool = db_pool(&state)?;
    let row=sqlx::query("SELECT id,user_id,character_id,content,trigger_type,published_at,created_at,memory_sync_status,memory_operation_id,memory_sync_error FROM ai_moments WHERE id=$1 AND user_id=$2")
        .bind(id).bind(user.id).fetch_optional(pool).await?.ok_or_else(||ApiError::not_found("Moment not found"))?;
    let media = load_moment_media(pool, &[id]).await?;
    let interactions = load_moment_interactions(pool, &[id]).await?;
    enrich_moment_rows(vec![moment_row_from_pg(row)], media, interactions, user.id)
        .pop()
        .map(Json)
        .ok_or_else(|| ApiError::internal("Failed to read moment"))
}

#[utoipa::path(post,path="/api/v1/moments/{moment_id}/memory-sync",tag="moments",
    params(("moment_id"=Uuid,Path)),
    responses((status=200,description="Memory sync scheduled independently of content generation",body=MomentResponse),
        (status=401,description="Unauthenticated",body=ErrorBody),(status=404,description="Moment not found",body=ErrorBody),
        (status=409,description="Memory disabled or already synchronized",body=ErrorBody)),security(("bearer_auth"=[])))]
pub async fn retry_moment_memory_sync(
    Path(id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<MomentResponse>, ApiError> {
    let pool = db_pool(&state)?;
    let (character_id, _) = get_owned_moment_detail(pool, id, user.id).await?;
    if !crate::social_memory::retry(pool, user.id, id, Utc::now()).await? {
        let enabled: bool = sqlx::query_scalar(
            "SELECT memory_enabled FROM ai_characters WHERE id=$1 AND user_id=$2",
        )
        .bind(character_id)
        .bind(user.id)
        .fetch_one(pool)
        .await?;
        if !enabled {
            return Err(ApiError::conflict("Memory is disabled for this character"));
        }
        let mut tx = pool.begin().await?;
        crate::social_memory::enqueue(
            &mut tx,
            user.id,
            character_id,
            SocialTaskKind::Moment,
            id,
            Utc::now(),
        )
        .await?;
        tx.commit().await?;
    }
    if let Err(error) = crate::social_memory::reconcile_entry(
        pool,
        state.hindsight.as_ref(),
        user.id,
        id,
        Utc::now(),
    )
    .await
    {
        eprintln!(
            "Hindsight durable moment memory retry flush skipped for moment {id}: {}",
            error.detail
        );
    }
    get_moment(Path(id), State(state), user).await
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
    let rows = sqlx::query(&moment_interactions_query())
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
    put,
    path = "/api/v1/moments/{moment_id}/like",
    tag = "moments",
    params(
        ("moment_id" = Uuid, Path, description = "Moment id"),
    ),
    request_body = MomentLikeUpdate,
    responses(
        (status = 200, description = "Confirmed target like state", body = LikeMomentResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Moment not found", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn set_moment_like(
    Path(moment_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<MomentLikeUpdate>,
) -> Result<Json<LikeMomentResponse>, ApiError> {
    let pool = db_pool(&state)?;
    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to start like update"))?;
    // Serialize target-state writes on the owned moment, including concurrent inserts.
    sqlx::query("SELECT id FROM ai_moments WHERE id = $1 AND user_id = $2 FOR UPDATE")
        .bind(moment_id)
        .bind(user.id)
        .fetch_optional(&mut *tx)
        .await
        .map_err(|_| ApiError::internal("Failed to load moment"))?
        .ok_or_else(|| ApiError::not_found("Moment not found"))?;

    if body.liked {
        sqlx::query(insert_like_query())
            .bind(Uuid::new_v4())
            .bind(moment_id)
            .bind(user.id)
            .execute(&mut *tx)
            .await
            .map_err(|_| ApiError::internal("Failed to like moment"))?;
    } else {
        sqlx::query(delete_like_query())
            .bind(moment_id)
            .bind(user.id)
            .execute(&mut *tx)
            .await
            .map_err(|_| ApiError::internal("Failed to unlike moment"))?;
    }
    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to commit like update"))?;
    Ok(Json(LikeMomentResponse { liked: body.liked }))
}

#[utoipa::path(
    post,
    path = "/api/v1/moments/{moment_id}/comment",
    tag = "moments",
    params(
        ("moment_id" = Uuid, Path, description = "Moment id"),
        ("Idempotency-Key" = String, Header, description = "Stable key for this comment"),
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
    headers: HeaderMap,
    Json(body): Json<MomentCommentCreate>,
) -> Result<(StatusCode, Json<MomentInteractionResponse>), ApiError> {
    validate_comment_content(&body.content)?;
    let key = idempotency::required_key(&headers)?;
    let pool = db_pool(&state)?;
    let (character_id, moment_content) = get_owned_moment_detail(pool, moment_id, user.id).await?;

    use sha2::{Digest, Sha256};
    let identity = serde_json::to_vec(&(user.id, &key))
        .map_err(|_| ApiError::internal("Failed to encode comment key"))?;
    let digest = Sha256::digest(identity);
    let mut bytes = [0u8; 16];
    bytes.copy_from_slice(&digest[..16]);
    bytes[6] = (bytes[6] & 0x0F) | 0x40;
    bytes[8] = (bytes[8] & 0x3F) | 0x80;
    let comment_id = Uuid::from_bytes(bytes);
    let mut tx = pool.begin().await?;
    sqlx::query("SELECT pg_advisory_xact_lock(hashtextextended($1,0))")
        .bind(format!("social-comment:{}:{key}", user.id))
        .execute(tx.as_mut())
        .await?;
    let existing_query = format!(
        "{} WHERE i.id=$1 AND i.user_id=$2",
        interaction_select_query()
    );
    let existing = sqlx::query(&existing_query)
        .bind(comment_id)
        .bind(user.id)
        .fetch_optional(tx.as_mut())
        .await?;
    if let Some(row) = existing {
        let interaction = interaction_row_from_pg(row);
        if interaction.moment_id != moment_id
            || interaction.content.as_deref() != Some(body.content.as_str())
            || interaction.user_profile_id != Some(body.user_profile_id)
        {
            return Err(ApiError::with_code(
                StatusCode::CONFLICT,
                "idempotency_conflict",
                "The comment key was already used with different parameters",
            ));
        }
        let response = response_from_interaction(interaction);
        tx.commit().await?;
        return Ok((StatusCode::CREATED, Json(response)));
    }
    let profile_username = get_owned_profile_username(pool, body.user_profile_id, user.id).await?;
    let row = sqlx::query(insert_comment_query())
        .bind(comment_id)
        .bind(moment_id)
        .bind(user.id)
        .bind(&body.content)
        .bind(body.user_profile_id)
        .fetch_one(tx.as_mut())
        .await
        .map_err(|_| ApiError::internal("Failed to comment on moment"))?;
    let mut interaction = interaction_row_from_pg(row);
    interaction.user_profile_username = Some(profile_username);

    let task=submit_task(&mut tx,&SubmitSocialTask {
        user_id:user.id, character_id, kind:SocialTaskKind::MomentReply,
        business_key:comment_id.to_string(),target_date:None,source_interaction_id:Some(comment_id),
        input:json!({"moment_id":moment_id,"content":body.content,"user_profile_id":body.user_profile_id,
            "profile_username":interaction.user_profile_username,"moment_content":moment_content}),
    },&key,Utc::now()).await?;
    let mut response = response_from_interaction(interaction);
    response.reply_task_id = Some(task.id);
    tx.commit().await?;
    crate::social_worker::notify_task_best_effort(&state, &task).await;
    Ok((StatusCode::CREATED, Json(response)))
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
        MomentInteractionRow, MomentLikeUpdate, MomentMediaRow, MomentRow, MomentsFeedQuery,
        build_moment_ai_reply_prompt, build_moment_generation_prompt,
        character_moments_feed_after_cursor_query, character_moments_feed_query, comment_on_moment,
        compose_moment_generation_prompt, delete_like_query, deterministic_ai_reply_id,
        enrich_moment_rows, generate_moment, get_moments_feed, insert_ai_reply_query,
        insert_comment_query, insert_like_query, insert_moment_query, list_interactions,
        moment_interactions_query, moments_feed_after_cursor_query, moments_feed_query,
        owned_moment_detail_query, owned_moment_query, owned_profile_username_query, parse_cursor,
        response_from_interaction, serialize_cursor, set_moment_like, validate_comment_content,
        validate_moment_trigger_type, validate_moments_limit,
    };
    use crate::social_auto_rules::{
        AutoRuleError, MomentAutoRule, MomentSchedule, scheduled_local_minute,
    };
    use crate::{app::AppState, public_api::middleware::AuthUser};

    fn parse_moment_auto_rule(raw: &Value) -> Result<MomentAutoRule, AutoRuleError> {
        MomentAutoRule::parse(raw)
    }

    fn moment_should_publish_now(
        rule: &MomentAutoRule,
        local: &str,
        count: i64,
        roll: f64,
    ) -> bool {
        rule.should_publish(
            scheduled_local_minute(local).expect("valid local timestamp"),
            count,
            roll,
        )
    }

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
            memory_sync_status: "unconfirmed".into(),
            memory_operation_id: None,
            memory_sync_error: None,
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
            reply_task_id: None,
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
            "{} {} {} {} {}",
            owned_moment_query(),
            moment_interactions_query(),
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
        assert!(
            joined.contains(
                "DELETE FROM ai_moment_interactions WHERE moment_id = $1 AND user_id = $2"
            )
        );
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
    fn moments_public_generation_only_accepts_manual_requests() {
        validate_moment_trigger_type("manual").expect("manual should pass");
        for trigger in ["random", "event", "scheduled", "cron", "", " manual "] {
            let err = validate_moment_trigger_type(trigger).expect_err("not a manual request");
            assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
            assert_eq!(
                err.detail,
                "Manual generation requires trigger_type = manual"
            );
        }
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
        assert!(
            matches!(rule.schedule, MomentSchedule::FixedTime(time) if time.value() == 20 * 60)
        );
        assert_eq!(rule.daily_max_posts, 1);
    }

    #[test]
    fn moments_auto_rule_rejects_bad_shapes_without_defaults() {
        assert!(parse_moment_auto_rule(&serde_json::json!("fixed_time")).is_err());
        assert!(parse_moment_auto_rule(&serde_json::json!({})).is_err());
        let error = parse_moment_auto_rule(&serde_json::json!({
            "mode": "fixed_time",
            "daily_max_posts": 1,
            "fixed_time": {"time": "25:00"},
        }))
        .expect_err("invalid time is an explicit configuration failure");
        assert_eq!(error.field, "moment_auto_rule.fixed_time.time");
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
        assert!(
            parse_moment_auto_rule(&serde_json::json!({
                "mode": "random_window",
                "random_window": {"start_time": "09:00", "posts_per_day": 2}
            }))
            .is_err()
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
    fn moments_generation_prompt_uses_bound_template_sections() {
        let sections = crate::public_api::prompts::RenderedTemplateSections {
            system: vec!["你是在为 Alice 记录日常的伙伴。".to_string()],
            role_blocks: vec![("user".to_string(), "口吻：轻快、简短".to_string())],
        };
        let prompt = compose_moment_generation_prompt("- 一起喝了茶", Some(&sections), None);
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
    fn moments_generation_prompt_appends_calendar_reminder_when_provided() {
        let reminder = "【重要日期提醒】\n即将到来：明天（05月10日）：生日";
        let prompt = compose_moment_generation_prompt("", None, Some(reminder));
        assert!(prompt.contains(DEFAULT_MOMENT_PROMPT));
        assert!(prompt.contains(reminder));
    }

    #[test]
    fn moments_generation_prompt_keeps_hardcoded_lead_without_system_blocks() {
        let sections = crate::public_api::prompts::RenderedTemplateSections {
            system: vec![],
            role_blocks: vec![("user".to_string(), "补充段".to_string())],
        };
        let prompt = compose_moment_generation_prompt("", Some(&sections), None);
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
    fn moments_ai_reply_insert_preserves_existing_reply_content() {
        let joined = insert_ai_reply_query();
        assert!(joined.contains("ai_moment_interactions"));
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
        let joined = insert_moment_query();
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
            axum::http::HeaderMap::new(),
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
            "Manual generation requires trigger_type = manual"
        );
    }

    #[tokio::test]
    async fn generate_moment_valid_request_reaches_db_pool_boundary() {
        let err = generate_moment(
            State(AppState::test_stub()),
            sample_user(),
            axum::http::HeaderMap::from_iter([(
                axum::http::HeaderName::from_static("idempotency-key"),
                axum::http::HeaderValue::from_static("moment-test"),
            )]),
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
        let err = set_moment_like(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000001013").expect("uuid should parse"),
            ),
            State(AppState::test_stub()),
            sample_user(),
            Json(MomentLikeUpdate { liked: true }),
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
            axum::http::HeaderMap::new(),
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
            axum::http::HeaderMap::from_iter([(
                axum::http::HeaderName::from_static("idempotency-key"),
                axum::http::HeaderValue::from_static("comment-test"),
            )]),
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

    #[test]
    fn moments_author_type_maps_user_trigger_without_schema_migration() {
        let mut user_moment = sample_moment("00000000-0000-0000-0000-000000001020");
        user_moment.trigger_type = "user".to_string();
        let char_moment = sample_moment("00000000-0000-0000-0000-000000001021");
        let enriched = enrich_moment_rows(
            vec![user_moment, char_moment],
            Vec::new(),
            Vec::new(),
            sample_user().id,
        );
        assert_eq!(enriched[0].author_type, "user");
        assert_eq!(enriched[1].author_type, "character");
        assert_eq!(super::author_type_for_trigger("manual"), "character");
        assert_eq!(super::author_type_for_trigger("user"), "user");
    }

    #[test]
    fn user_moment_validation_trims_deduplicates_and_caps_media() {
        let id1 = Uuid::new_v4();
        let id2 = Uuid::new_v4();
        let (text, ids) =
            super::normalize_and_validate_user_moment("  你好呀  ", Some(&[id1, id2, id1]))
                .expect("valid user moment should pass");
        assert_eq!(text, "你好呀");
        assert_eq!(ids, vec![id1, id2]);

        let empty = super::normalize_and_validate_user_moment("   \n\t  ", None)
            .expect_err("whitespace-only moment should fail");
        assert_eq!(empty.status, StatusCode::UNPROCESSABLE_ENTITY);

        let too_many: Vec<Uuid> = (0..10).map(|_| Uuid::new_v4()).collect();
        let capped = super::normalize_and_validate_user_moment("photo dump", Some(&too_many))
            .expect_err("more than 9 media assets should fail");
        assert_eq!(capped.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(
            capped.detail,
            "media_asset_ids must contain at most 9 items"
        );
    }

    #[test]
    fn user_moment_and_delete_queries_are_tenant_scoped() {
        let media_check = super::owned_media_assets_query();
        assert!(media_check.contains("FROM media_assets WHERE user_id = $1 AND id = ANY($2)"));

        let delete_moment_sql = super::delete_owned_moment_query();
        assert!(
            delete_moment_sql.contains("DELETE FROM ai_moments WHERE id = $1 AND user_id = $2")
        );

        let delete_interaction_sql = super::delete_owned_interaction_query();
        assert!(delete_interaction_sql.contains("DELETE FROM ai_moment_interactions i"));
        assert!(delete_interaction_sql.contains("i.user_id = $3 AND m.user_id = $3"));
        assert!(delete_interaction_sql.contains("i.moment_id = $2"));
    }

    #[tokio::test]
    async fn create_user_moment_validates_before_db_pool() {
        let err = super::create_user_moment(
            State(AppState::test_stub()),
            sample_user(),
            Json(super::UserMomentCreateRequest {
                character_id: Uuid::new_v4(),
                content: "   ".to_string(),
                media_asset_ids: None,
                user_profile_id: None,
            }),
        )
        .await
        .expect_err("blank content should fail before db pool");
        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);

        let err = super::create_user_moment(
            State(AppState::test_stub()),
            sample_user(),
            Json(super::UserMomentCreateRequest {
                character_id: Uuid::new_v4(),
                content: "Hello".to_string(),
                media_asset_ids: Some((0..10).map(|_| Uuid::new_v4()).collect()),
                user_profile_id: None,
            }),
        )
        .await
        .expect_err("10 media assets should fail before db pool");
        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
    }

    #[tokio::test]
    async fn delete_moment_and_interaction_reach_db_pool_boundary() {
        let moment_err = super::delete_moment(
            Path(Uuid::new_v4()),
            State(AppState::test_stub()),
            sample_user(),
        )
        .await
        .expect_err("delete_moment should reach db pool");
        assert_eq!(moment_err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(moment_err.detail, "database pool not configured");

        let interaction_err = super::delete_moment_interaction(
            Path((Uuid::new_v4(), Uuid::new_v4())),
            State(AppState::test_stub()),
            sample_user(),
        )
        .await
        .expect_err("delete_moment_interaction should reach db pool");
        assert_eq!(interaction_err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(interaction_err.detail, "database pool not configured");
    }
}
