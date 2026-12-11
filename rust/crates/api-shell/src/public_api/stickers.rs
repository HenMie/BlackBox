use axum::{
    Json,
    extract::{Path, Query, State},
    http::StatusCode,
    response::{IntoResponse, Response},
};
use base64::{Engine as _, engine::general_purpose::STANDARD as BASE64_STANDARD};
use blackbox_provider_gateway::{
    ExecutedTextRuntime, Pricing, SqlxTextRuntimeResolver, TextRuntimeGenerationOptions,
    TextRuntimeImage, TextRuntimeResolver, TextRuntimeServiceError,
    execute_text_runtime_with_images, resolve_text_runtime_request,
};
use chrono::{DateTime, Utc};
use serde::{Deserialize, Deserializer, Serialize};
use sqlx::{PgPool, Row};
use std::path::{Path as FsPath, PathBuf};
use tokio::io::AsyncReadExt;
use uuid::Uuid;

use super::error::ErrorBody;
use super::{error::ApiError, middleware::AuthUser};
use crate::app::AppState;
use crate::filesystem_storage::{FilesystemStoragePort, LocalFilesystemStorage};
use crate::media_storage_path::MediaFileError;
use crate::media_upload::validate_media_upload_same_user_storage_path;

const STICKER_MAX_SIZE_MB: i64 = 5;
const STICKER_MAX_SIZE_BYTES: i64 = STICKER_MAX_SIZE_MB * 1024 * 1024;
const STICKER_SEARCH_LIMIT: i64 = 50;

#[derive(Debug, Clone, PartialEq, Eq, Default)]
pub enum NullablePatchField<T> {
    #[default]
    Missing,
    Null,
    Value(T),
}

impl<'de, T> Deserialize<'de> for NullablePatchField<T>
where
    T: Deserialize<'de>,
{
    fn deserialize<D>(deserializer: D) -> Result<Self, D::Error>
    where
        D: Deserializer<'de>,
    {
        Option::<T>::deserialize(deserializer).map(|value| match value {
            Some(value) => Self::Value(value),
            None => Self::Null,
        })
    }
}

#[derive(Debug, Deserialize, utoipa::ToSchema)]
#[serde(deny_unknown_fields)]
pub struct StickerPackCreate {
    pub name: String,
    pub cover_url: Option<String>,
}

#[derive(Debug, Deserialize, utoipa::ToSchema)]
#[serde(deny_unknown_fields)]
pub struct StickerPackUpdate {
    pub name: Option<String>,
    /// 省略保持原值;`null` 清除;传值设置。
    #[serde(default)]
    #[schema(value_type = Option<String>, required = false)]
    pub cover_url: NullablePatchField<String>,
}

#[derive(Debug, Serialize, PartialEq, Eq, utoipa::ToSchema)]
pub struct StickerPackResponse {
    pub id: Uuid,
    pub created_at: DateTime<Utc>,
    pub updated_at: DateTime<Utc>,
    pub name: String,
    pub cover_url: Option<String>,
}

#[derive(Debug, Deserialize, utoipa::ToSchema)]
#[serde(deny_unknown_fields)]
pub struct StickerCreate {
    pub media_asset_id: Uuid,
    pub tags: String,
}

#[derive(Debug, Deserialize, utoipa::ToSchema)]
#[serde(deny_unknown_fields)]
pub struct StickerUpdate {
    /// 省略保持原值;`null` 视为清空(被校验拒绝);传值设置。
    #[serde(default)]
    #[schema(value_type = Option<String>, required = false)]
    pub tags: NullablePatchField<String>,
}

#[derive(Debug, Serialize, PartialEq, Eq, utoipa::ToSchema)]
pub struct StickerResponse {
    pub id: Uuid,
    pub created_at: DateTime<Utc>,
    pub pack_id: Uuid,
    pub media_asset_id: Uuid,
    pub tags: String,
}

#[derive(Debug, Serialize, PartialEq, Eq, utoipa::ToSchema)]
pub struct StickerPackWithStickers {
    pub id: Uuid,
    pub created_at: DateTime<Utc>,
    pub updated_at: DateTime<Utc>,
    pub name: String,
    pub cover_url: Option<String>,
    pub stickers: Vec<StickerResponse>,
}

#[derive(Debug, Deserialize)]
pub struct StickerSearchQuery {
    pub q: String,
}

#[derive(Debug, Deserialize)]
pub struct StickerMatchQuery {
    pub keyword: String,
}

#[derive(Debug, Deserialize, utoipa::ToSchema)]
#[serde(deny_unknown_fields)]
pub struct AutoTagRequest {
    pub media_asset_id: Uuid,
    #[serde(default = "default_locale")]
    pub locale: String,
}

#[derive(Debug, Serialize, PartialEq, Eq, utoipa::ToSchema)]
pub struct AutoTagResponse {
    pub tags: Vec<String>,
}

#[derive(Debug, Serialize, PartialEq, utoipa::ToSchema)]
pub struct StickerMatchResult {
    pub sticker_id: Uuid,
    pub media_asset_id: Uuid,
    pub tags: String,
    pub score: f64,
}

#[derive(Debug, Clone)]
struct StickerPackRow {
    id: Uuid,
    created_at: DateTime<Utc>,
    updated_at: DateTime<Utc>,
    name: String,
    cover_url: Option<String>,
}

#[derive(Debug, Clone)]
struct StickerRow {
    id: Uuid,
    created_at: DateTime<Utc>,
    pack_id: Uuid,
    media_asset_id: Uuid,
    tags: String,
}

#[derive(Debug, Clone)]
struct MediaAssetRow {
    file_size: i64,
    mime_type: String,
    storage_path: String,
}

#[derive(Debug, Clone)]
struct TokenUsageLedgerWrite {
    user_id: Uuid,
    conversation_id: Option<Uuid>,
    model_preset_id: Option<Uuid>,
    provider: String,
    model: String,
    task_type: String,
    prompt_tokens: u32,
    cache_write_prompt_tokens: u32,
    cache_read_prompt_tokens: u32,
    completion_tokens: u32,
    total_tokens: u32,
    estimated_cost: f64,
    effective_config: serde_json::Value,
}

fn default_locale() -> String {
    "zh-CN".to_string()
}

fn db_pool(state: &AppState) -> Result<&PgPool, ApiError> {
    state
        .db_pool
        .as_ref()
        .ok_or_else(|| ApiError::internal("database pool not configured"))
}

fn validate_length(value: &str, field_name: &str, max_chars: usize) -> Result<(), ApiError> {
    let len = value.chars().count();
    if len == 0 || len > max_chars {
        return Err(ApiError::unprocessable(format!(
            "{field_name} must be between 1 and {max_chars} characters"
        )));
    }
    Ok(())
}

fn validate_pack_name(name: &str) -> Result<(), ApiError> {
    validate_length(name, "name", 100)
}

fn validate_tags(tags: &str) -> Result<(), ApiError> {
    validate_length(tags, "tags", 1000)
}

fn validate_query_value(value: &str, field_name: &str) -> Result<(), ApiError> {
    validate_length(value, field_name, 100)
}

fn validate_auto_tag_locale(locale: &str) -> Result<(), ApiError> {
    match locale {
        "zh-CN" | "en" => Ok(()),
        _ => Err(ApiError::unprocessable("locale must be zh-CN or en")),
    }
}

fn validate_sticker_file_size(file_size: i64) -> Result<(), ApiError> {
    if file_size > STICKER_MAX_SIZE_BYTES {
        return Err(ApiError {
            status: StatusCode::PAYLOAD_TOO_LARGE,
            detail: format!("Sticker file exceeds maximum size of {STICKER_MAX_SIZE_MB}MB"),
            code: None,
        });
    }
    Ok(())
}

fn response_from_pack(row: StickerPackRow) -> StickerPackResponse {
    StickerPackResponse {
        id: row.id,
        created_at: row.created_at,
        updated_at: row.updated_at,
        name: row.name,
        cover_url: row.cover_url,
    }
}

fn response_from_sticker(row: StickerRow) -> StickerResponse {
    StickerResponse {
        id: row.id,
        created_at: row.created_at,
        pack_id: row.pack_id,
        media_asset_id: row.media_asset_id,
        tags: row.tags,
    }
}

fn pack_row_from_pg(row: sqlx::postgres::PgRow) -> StickerPackRow {
    StickerPackRow {
        id: row.get("id"),
        created_at: row.get("created_at"),
        updated_at: row.get("updated_at"),
        name: row.get("name"),
        cover_url: row.get("cover_url"),
    }
}

fn sticker_row_from_pg(row: sqlx::postgres::PgRow) -> StickerRow {
    StickerRow {
        id: row.get("id"),
        created_at: row.get("created_at"),
        pack_id: row.get("pack_id"),
        media_asset_id: row.get("media_asset_id"),
        tags: row.get("tags"),
    }
}

async fn get_owned_pack_row(
    pool: &PgPool,
    pack_id: Uuid,
    user_id: Uuid,
) -> Result<StickerPackRow, ApiError> {
    let row = sqlx::query(
        "SELECT id, created_at, updated_at, name, cover_url \
         FROM sticker_packs WHERE id = $1 AND user_id = $2 LIMIT 1",
    )
    .bind(pack_id)
    .bind(user_id)
    .fetch_optional(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load sticker pack"))?
    .ok_or_else(|| ApiError::not_found("Sticker Pack not found"))?;
    Ok(pack_row_from_pg(row))
}

async fn get_user_sticker_row(
    pool: &PgPool,
    user_id: Uuid,
    sticker_id: Uuid,
) -> Result<StickerRow, ApiError> {
    let row = sqlx::query(
        "SELECT s.id, s.created_at, s.pack_id, s.media_asset_id, s.tags \
         FROM stickers s JOIN sticker_packs sp ON sp.id = s.pack_id \
         WHERE s.id = $1 AND sp.user_id = $2 LIMIT 1",
    )
    .bind(sticker_id)
    .bind(user_id)
    .fetch_optional(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load sticker"))?
    .ok_or_else(|| ApiError::not_found("Sticker not found"))?;
    Ok(sticker_row_from_pg(row))
}

async fn get_owned_media_asset_row(
    pool: &PgPool,
    media_asset_id: Uuid,
    user_id: Uuid,
) -> Result<MediaAssetRow, ApiError> {
    let row = sqlx::query(
        // media_assets 实际列名是 storage_key(仓库其他模块均用别名对齐)。
        "SELECT file_size, mime_type, storage_key AS storage_path \
             FROM media_assets WHERE id = $1 AND user_id = $2 LIMIT 1",
    )
    .bind(media_asset_id)
    .bind(user_id)
    .fetch_optional(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load media asset"))?
    .ok_or_else(|| ApiError::not_found("Media asset not found"))?;
    Ok(MediaAssetRow {
        file_size: row.get("file_size"),
        mime_type: row.get("mime_type"),
        storage_path: row.get("storage_path"),
    })
}

fn locale_instruction(locale: &str) -> &'static str {
    match locale {
        "zh-CN" => "请用中文生成标签。",
        "en" => "Generate tags in English.",
        _ => "Generate tags in English.",
    }
}

fn auto_tag_prompt(locale: &str) -> String {
    format!(
        "Describe this sticker image with 5-10 short tags (single words or short phrases) \
         that capture its visual content, emotion, and possible usage scenarios. \
         Return ONLY a comma-separated list of tags, nothing else. {} \
         Example output: happy, cat, waving, greeting, cute",
        locale_instruction(locale)
    )
}

fn parse_auto_tag_response(raw: &str) -> Vec<String> {
    let normalized = raw
        .trim()
        .trim_matches('"')
        .trim_matches('\'')
        .replace('\n', ",");
    let mut seen = std::collections::HashSet::new();
    let mut tags = Vec::new();
    for tag in normalized.split(',').map(str::trim) {
        if tag.is_empty() || tag.chars().count() > 50 {
            continue;
        }
        let key = tag.to_lowercase();
        if seen.insert(key) {
            tags.push(tag.to_string());
        }
    }
    tags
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
    let estimated_cost = calculate_estimated_cost(
        execution.response.prompt_tokens,
        execution.response.cache_write_prompt_tokens,
        execution.response.cache_read_prompt_tokens,
        execution.response.completion_tokens,
        &pricing.pricing,
    );
    TokenUsageLedgerWrite {
        user_id,
        conversation_id: None,
        model_preset_id: Some(pricing.model_preset_id),
        provider: execution.response.provider.clone(),
        model: execution.response.model.clone(),
        task_type: "vision".to_string(),
        prompt_tokens: execution.response.prompt_tokens,
        cache_write_prompt_tokens: execution.response.cache_write_prompt_tokens,
        cache_read_prompt_tokens: execution.response.cache_read_prompt_tokens,
        completion_tokens: execution.response.completion_tokens,
        total_tokens: execution.response.total_tokens,
        estimated_cost,
        effective_config: serde_json::json!({
            "task_type": "vision", "provider": execution.response.provider, "model": execution.response.model
        }),
    }
}

async fn insert_token_usage(pool: &PgPool, usage: &TokenUsageLedgerWrite) -> Result<(), ApiError> {
    sqlx::query(
        "INSERT INTO token_usage_ledger \
         (id, user_id, conversation_id, model_preset_id, provider, model, task_type, \
          prompt_tokens, cache_write_prompt_tokens, cache_read_prompt_tokens, \
          completion_tokens, total_tokens, estimated_cost, effective_config, has_split_cache_tokens) \
         VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, TRUE)",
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
    .bind(&usage.effective_config)
    .execute(pool)
    .await
    .map(|_| ())
    .map_err(|_| ApiError::internal("Failed to record token usage"))
}

fn is_missing_vision_runtime_config(err: &TextRuntimeServiceError) -> bool {
    matches!(
        err,
        TextRuntimeServiceError::MissingProfile(_, _)
            | TextRuntimeServiceError::MissingPreset(_)
            | TextRuntimeServiceError::InvalidPresetType { .. }
            | TextRuntimeServiceError::ModelPolicy(_)
    )
}

fn escaped_like_pattern(query: &str) -> String {
    let escaped = query
        .replace('\\', "\\\\")
        .replace('%', "\\%")
        .replace('_', "\\_");
    format!("%{escaped}%")
}

fn compute_match_score(tags: &str, keyword: &str) -> f64 {
    let keyword = keyword.trim().to_lowercase();
    if keyword.is_empty() || tags.is_empty() {
        return 0.0;
    }
    let mut score: f64 = 0.0;
    for tag in tags.split(',').map(str::trim).filter(|tag| !tag.is_empty()) {
        let tag = tag.to_lowercase();
        if keyword == tag {
            return 1.0;
        }
        if keyword.contains(&tag) || tag.contains(&keyword) {
            let overlap = keyword.chars().count().min(tag.chars().count()) as f64
                / keyword.chars().count().max(tag.chars().count()) as f64;
            score = score.max(0.5 + 0.4 * overlap);
        }
    }
    score
}

fn best_sticker_match(stickers: Vec<StickerRow>, keyword: &str) -> Option<StickerMatchResult> {
    let mut best: Option<(StickerRow, f64)> = None;
    for sticker in stickers {
        let score = compute_match_score(&sticker.tags, keyword);
        if score <= 0.0 {
            continue;
        }
        if best
            .as_ref()
            .map(|(_, best_score)| score > *best_score)
            .unwrap_or(true)
        {
            best = Some((sticker, score));
        }
    }
    best.map(|(sticker, score)| StickerMatchResult {
        sticker_id: sticker.id,
        media_asset_id: sticker.media_asset_id,
        tags: sticker.tags,
        score,
    })
}

fn next_cover_url(existing: Option<String>, patch: NullablePatchField<String>) -> Option<String> {
    match patch {
        NullablePatchField::Missing => existing,
        NullablePatchField::Null => None,
        NullablePatchField::Value(value) => Some(value),
    }
}

fn next_sticker_tags(
    existing: String,
    patch: NullablePatchField<String>,
) -> Result<String, ApiError> {
    match patch {
        NullablePatchField::Missing => Ok(existing),
        NullablePatchField::Null => Err(ApiError::unprocessable(
            "tags must be between 1 and 1000 characters",
        )),
        NullablePatchField::Value(tags) => {
            validate_tags(&tags)?;
            Ok(tags)
        }
    }
}

#[utoipa::path(
    post,
    path = "/api/v1/stickers/packs",
    tag = "stickers",
    request_body = StickerPackCreate,
    responses(
        (status = 201, description = "Sticker pack created", body = StickerPackResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 422, description = "Validation failed", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn create_pack(
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<StickerPackCreate>,
) -> Result<(StatusCode, Json<StickerPackResponse>), ApiError> {
    validate_pack_name(&body.name)?;
    let pool = db_pool(&state)?;
    let row = sqlx::query(
        "INSERT INTO sticker_packs (id, user_id, name, cover_url) \
         VALUES ($1, $2, $3, $4) \
         RETURNING id, created_at, updated_at, name, cover_url",
    )
    .bind(Uuid::new_v4())
    .bind(user.id)
    .bind(body.name)
    .bind(body.cover_url)
    .fetch_one(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to create sticker pack"))?;
    Ok((
        StatusCode::CREATED,
        Json(response_from_pack(pack_row_from_pg(row))),
    ))
}

#[utoipa::path(
    get,
    path = "/api/v1/stickers/packs",
    tag = "stickers",
    responses(
        (status = 200, description = "Sticker packs ordered by creation time", body = [StickerPackResponse]),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn list_packs(
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Vec<StickerPackResponse>>, ApiError> {
    let pool = db_pool(&state)?;
    let rows = sqlx::query(
        "SELECT id, created_at, updated_at, name, cover_url \
         FROM sticker_packs WHERE user_id = $1 ORDER BY created_at",
    )
    .bind(user.id)
    .fetch_all(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to list sticker packs"))?;
    Ok(Json(
        rows.into_iter()
            .map(pack_row_from_pg)
            .map(response_from_pack)
            .collect(),
    ))
}

#[utoipa::path(
    get,
    path = "/api/v1/stickers/packs/{pack_id}",
    tag = "stickers",
    params(("pack_id" = Uuid, Path, description = "Sticker pack id")),
    responses(
        (status = 200, description = "Sticker pack with its stickers ordered by creation time", body = StickerPackWithStickers),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Pack not found", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn get_pack(
    Path(pack_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<StickerPackWithStickers>, ApiError> {
    let pool = db_pool(&state)?;
    let pack = get_owned_pack_row(pool, pack_id, user.id).await?;
    let rows = sqlx::query(
        "SELECT id, created_at, pack_id, media_asset_id, tags \
         FROM stickers WHERE pack_id = $1 ORDER BY created_at",
    )
    .bind(pack.id)
    .fetch_all(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to list stickers"))?;
    Ok(Json(StickerPackWithStickers {
        id: pack.id,
        created_at: pack.created_at,
        updated_at: pack.updated_at,
        name: pack.name,
        cover_url: pack.cover_url,
        stickers: rows
            .into_iter()
            .map(sticker_row_from_pg)
            .map(response_from_sticker)
            .collect(),
    }))
}

#[utoipa::path(
    patch,
    path = "/api/v1/stickers/packs/{pack_id}",
    tag = "stickers",
    params(("pack_id" = Uuid, Path, description = "Sticker pack id")),
    request_body = StickerPackUpdate,
    responses(
        (status = 200, description = "Sticker pack updated", body = StickerPackResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Pack not found", body = ErrorBody),
        (status = 422, description = "Validation failed", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn update_pack(
    Path(pack_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<StickerPackUpdate>,
) -> Result<Json<StickerPackResponse>, ApiError> {
    if let Some(name) = body.name.as_deref() {
        validate_pack_name(name)?;
    }
    let pool = db_pool(&state)?;
    let existing = get_owned_pack_row(pool, pack_id, user.id).await?;
    let next_name = body.name.unwrap_or_else(|| existing.name.clone());
    let next_cover_url = next_cover_url(existing.cover_url, body.cover_url);
    let row = sqlx::query(
        "UPDATE sticker_packs SET name = $1, cover_url = $2, updated_at = NOW() \
         WHERE id = $3 AND user_id = $4 \
         RETURNING id, created_at, updated_at, name, cover_url",
    )
    .bind(next_name)
    .bind(next_cover_url)
    .bind(pack_id)
    .bind(user.id)
    .fetch_one(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to update sticker pack"))?;
    Ok(Json(response_from_pack(pack_row_from_pg(row))))
}

#[utoipa::path(
    delete,
    path = "/api/v1/stickers/packs/{pack_id}",
    tag = "stickers",
    params(("pack_id" = Uuid, Path, description = "Sticker pack id")),
    responses(
        (status = 204, description = "Sticker pack deleted"),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Pack not found", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn delete_pack(
    Path(pack_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<StatusCode, ApiError> {
    let pool = db_pool(&state)?;
    get_owned_pack_row(pool, pack_id, user.id).await?;
    sqlx::query("DELETE FROM sticker_packs WHERE id = $1 AND user_id = $2")
        .bind(pack_id)
        .bind(user.id)
        .execute(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to delete sticker pack"))?;
    Ok(StatusCode::NO_CONTENT)
}

#[utoipa::path(
    post,
    path = "/api/v1/stickers/packs/{pack_id}/stickers",
    tag = "stickers",
    params(("pack_id" = Uuid, Path, description = "Sticker pack id")),
    request_body = StickerCreate,
    responses(
        (status = 201, description = "Sticker added to the pack", body = StickerResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Pack or media asset not found", body = ErrorBody),
        (status = 413, description = "Media asset exceeds the sticker size limit", body = ErrorBody),
        (status = 422, description = "Validation failed", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn add_sticker(
    Path(pack_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<StickerCreate>,
) -> Result<(StatusCode, Json<StickerResponse>), ApiError> {
    validate_tags(&body.tags)?;
    let pool = db_pool(&state)?;
    let pack = get_owned_pack_row(pool, pack_id, user.id).await?;
    let asset = get_owned_media_asset_row(pool, body.media_asset_id, user.id).await?;
    validate_sticker_file_size(asset.file_size)?;
    let row = sqlx::query(
        "INSERT INTO stickers (id, pack_id, media_asset_id, tags) \
         VALUES ($1, $2, $3, $4) \
         RETURNING id, created_at, pack_id, media_asset_id, tags",
    )
    .bind(Uuid::new_v4())
    .bind(pack.id)
    .bind(body.media_asset_id)
    .bind(body.tags)
    .fetch_one(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to add sticker"))?;
    Ok((
        StatusCode::CREATED,
        Json(response_from_sticker(sticker_row_from_pg(row))),
    ))
}

#[utoipa::path(
    patch,
    path = "/api/v1/stickers/stickers/{sticker_id}",
    tag = "stickers",
    params(("sticker_id" = Uuid, Path, description = "Sticker id")),
    request_body = StickerUpdate,
    responses(
        (status = 200, description = "Sticker updated", body = StickerResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Sticker not found", body = ErrorBody),
        (status = 422, description = "Validation failed", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn update_sticker(
    Path(sticker_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<StickerUpdate>,
) -> Result<Json<StickerResponse>, ApiError> {
    let pool = db_pool(&state)?;
    let existing = get_user_sticker_row(pool, user.id, sticker_id).await?;
    let tags = next_sticker_tags(existing.tags, body.tags)?;
    let row = sqlx::query(
        "UPDATE stickers SET tags = $1 WHERE id = $2 \
         RETURNING id, created_at, pack_id, media_asset_id, tags",
    )
    .bind(tags)
    .bind(sticker_id)
    .fetch_one(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to update sticker"))?;
    Ok(Json(response_from_sticker(sticker_row_from_pg(row))))
}

#[utoipa::path(
    delete,
    path = "/api/v1/stickers/stickers/{sticker_id}",
    tag = "stickers",
    params(("sticker_id" = Uuid, Path, description = "Sticker id")),
    responses(
        (status = 204, description = "Sticker deleted"),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Sticker not found", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn delete_sticker(
    Path(sticker_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<StatusCode, ApiError> {
    let pool = db_pool(&state)?;
    get_user_sticker_row(pool, user.id, sticker_id).await?;
    sqlx::query("DELETE FROM stickers WHERE id = $1")
        .bind(sticker_id)
        .execute(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to delete sticker"))?;
    Ok(StatusCode::NO_CONTENT)
}

fn resolve_owned_sticker_image_path(
    storage_root: &FsPath,
    user_id: Uuid,
    storage_path: &str,
) -> Result<Option<PathBuf>, ApiError> {
    validate_media_upload_same_user_storage_path(user_id, storage_path)
        .map_err(|_| ApiError::not_found("Media asset not found"))?;

    let storage = LocalFilesystemStorage::new(storage_root);
    storage.resolve_read(storage_path).map_err(|err| match err {
        MediaFileError::InvalidStoragePath => ApiError::not_found("Media asset not found"),
        MediaFileError::RefusingToOverwriteExistingFile | MediaFileError::Io(_) => {
            ApiError::internal("Failed to inspect sticker media file")
        }
    })
}

async fn read_bounded_sticker_image_bytes(
    storage_root: &FsPath,
    user_id: Uuid,
    storage_path: &str,
    max_bytes: usize,
) -> Result<Option<Vec<u8>>, ApiError> {
    let Some(image_path) = resolve_owned_sticker_image_path(storage_root, user_id, storage_path)?
    else {
        return Ok(None);
    };

    let metadata = match tokio::fs::symlink_metadata(&image_path).await {
        Ok(metadata) => metadata,
        Err(err) if err.kind() == std::io::ErrorKind::NotFound => return Ok(None),
        Err(_) => return Err(ApiError::internal("Failed to inspect sticker image")),
    };
    if metadata.file_type().is_symlink() || !metadata.file_type().is_file() {
        return Err(ApiError::not_found("Media asset not found"));
    }
    if metadata.len() > max_bytes as u64 {
        return Err(ApiError {
            status: StatusCode::PAYLOAD_TOO_LARGE,
            detail: format!("Sticker file exceeds maximum size of {STICKER_MAX_SIZE_MB}MB"),
            code: None,
        });
    }

    let file = match tokio::fs::File::open(&image_path).await {
        Ok(file) => file,
        Err(err) if err.kind() == std::io::ErrorKind::NotFound => return Ok(None),
        Err(_) => return Err(ApiError::internal("Failed to read sticker image")),
    };
    let read_limit = u64::try_from(max_bytes)
        .ok()
        .and_then(|limit| limit.checked_add(1))
        .ok_or_else(|| ApiError::internal("Failed to compute sticker size limit"))?;
    let mut image_bytes = Vec::new();
    file.take(read_limit)
        .read_to_end(&mut image_bytes)
        .await
        .map_err(|_| ApiError::internal("Failed to read sticker image"))?;
    if image_bytes.len() > max_bytes {
        return Err(ApiError {
            status: StatusCode::PAYLOAD_TOO_LARGE,
            detail: format!("Sticker file exceeds maximum size of {STICKER_MAX_SIZE_MB}MB"),
            code: None,
        });
    }
    Ok(Some(image_bytes))
}

#[utoipa::path(
    post,
    path = "/api/v1/stickers/auto-tag",
    tag = "stickers",
    request_body = AutoTagRequest,
    responses(
        (status = 200, description = "Generated tags for the image", body = AutoTagResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Media asset not found", body = ErrorBody),
        (status = 409, description = "Vision model resolution or configuration failed", body = ErrorBody),
        (status = 422, description = "Locale or media type validation failed", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn auto_tag(
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<AutoTagRequest>,
) -> Result<Json<AutoTagResponse>, ApiError> {
    validate_auto_tag_locale(&body.locale)?;
    let pool = db_pool(&state)?;
    let asset = get_owned_media_asset_row(pool, body.media_asset_id, user.id).await?;
    if !asset.mime_type.starts_with("image/") {
        return Err(ApiError::bad_request("Media asset is not an image"));
    }
    validate_sticker_file_size(asset.file_size)?;

    let max_bytes = usize::try_from(STICKER_MAX_SIZE_BYTES)
        .map_err(|_| ApiError::internal("Failed to compute sticker size limit"))?;
    let Some(image_bytes) = read_bounded_sticker_image_bytes(
        FsPath::new(&state.storage_path),
        user.id,
        &asset.storage_path,
        max_bytes,
    )
    .await?
    else {
        return Ok(Json(AutoTagResponse { tags: Vec::new() }));
    };
    let image = TextRuntimeImage {
        media_type: asset.mime_type,
        data: BASE64_STANDARD.encode(image_bytes),
    };
    let resolver = SqlxTextRuntimeResolver::new(pool.clone());
    let runtime_request = match resolver.resolve_for_user_task(user.id, "vision").await {
        Ok(request) => request,
        Err(err) if is_missing_vision_runtime_config(&err) => {
            return Ok(Json(AutoTagResponse { tags: Vec::new() }));
        }
        Err(_) => return Err(ApiError::internal("Failed to resolve vision model")),
    };
    let encryption_key_b64 = state
        .encryption_key_b64
        .as_deref()
        .ok_or_else(|| ApiError::internal("ENCRYPTION_KEY is not configured"))?;
    let resolved = match resolve_text_runtime_request(
        runtime_request,
        encryption_key_b64,
        state.openai_compat_litellm_enabled,
    ) {
        Ok(resolved) => resolved,
        Err(err) if is_missing_vision_runtime_config(&err) => {
            return Ok(Json(AutoTagResponse { tags: Vec::new() }));
        }
        Err(_) => return Err(ApiError::internal("Failed to resolve vision runtime")),
    };
    let execution = execute_text_runtime_with_images(
        &reqwest::Client::new(),
        resolved,
        &auto_tag_prompt(&body.locale),
        &[image],
        TextRuntimeGenerationOptions {
            max_tokens: 200,
            temperature: Some(0.3),
            top_p: None,
            presence_penalty: None,
            frequency_penalty: None,
            seed: None,
            top_k: None,
            reasoning_budget: None,
            reasoning_enabled: None,
            response_format: None,
            parallel_tool_calls: None,
            interleaved_field: None,
            reasoning_effort: None,
            thinking_mode: "auto",
        },
    )
    .await
    .map_err(|_| ApiError::internal("Sticker auto-tag generation failed"))?;
    let usage = token_usage_from_text_execution(user.id, &execution);
    let _ = insert_token_usage(pool, &usage).await;
    Ok(Json(AutoTagResponse {
        tags: parse_auto_tag_response(&execution.response.content),
    }))
}

#[utoipa::path(
    get,
    path = "/api/v1/stickers/search",
    tag = "stickers",
    params(("q" = String, Query, description = "Tag search keyword")),
    responses(
        (status = 200, description = "Stickers whose tags match the query", body = [StickerResponse]),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 422, description = "Query validation failed", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn search_stickers(
    Query(query): Query<StickerSearchQuery>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Vec<StickerResponse>>, ApiError> {
    validate_query_value(&query.q, "q")?;
    let pool = db_pool(&state)?;
    let pattern = escaped_like_pattern(&query.q);
    let rows = sqlx::query(
        "SELECT s.id, s.created_at, s.pack_id, s.media_asset_id, s.tags \
         FROM stickers s JOIN sticker_packs sp ON sp.id = s.pack_id \
         WHERE sp.user_id = $1 AND s.tags ILIKE $2 \
         ORDER BY s.created_at LIMIT $3",
    )
    .bind(user.id)
    .bind(pattern)
    .bind(STICKER_SEARCH_LIMIT)
    .fetch_all(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to search stickers"))?;
    Ok(Json(
        rows.into_iter()
            .map(sticker_row_from_pg)
            .map(response_from_sticker)
            .collect(),
    ))
}

#[utoipa::path(
    get,
    path = "/api/v1/stickers/match",
    tag = "stickers",
    params(("keyword" = String, Query, description = "Keyword to match a sticker against")),
    responses(
        (status = 200, description = "Best-matching sticker for the keyword", body = StickerMatchResult),
        (status = 204, description = "No sticker matched the keyword"),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 422, description = "Query validation failed", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn match_sticker(
    Query(query): Query<StickerMatchQuery>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Response, ApiError> {
    validate_query_value(&query.keyword, "keyword")?;
    let pool = db_pool(&state)?;
    let rows = sqlx::query(
        "SELECT s.id, s.created_at, s.pack_id, s.media_asset_id, s.tags \
         FROM stickers s JOIN sticker_packs sp ON sp.id = s.pack_id \
         WHERE sp.user_id = $1 ORDER BY s.created_at",
    )
    .bind(user.id)
    .fetch_all(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to match sticker"))?;
    Ok(sticker_match_response(best_sticker_match(
        rows.into_iter().map(sticker_row_from_pg).collect(),
        &query.keyword,
    )))
}

fn sticker_match_response(result: Option<StickerMatchResult>) -> Response {
    match result {
        Some(result) => Json(result).into_response(),
        None => StatusCode::NO_CONTENT.into_response(),
    }
}

#[cfg(test)]
mod tests {
    use axum::{
        Json,
        body::to_bytes,
        extract::{Path, Query, State},
        http::StatusCode,
    };
    use chrono::{DateTime, Utc};
    use serde_json::json;
    use uuid::Uuid;

    use super::{
        AutoTagRequest, NullablePatchField, StickerCreate, StickerMatchQuery, StickerMatchResult,
        StickerPackCreate, StickerPackUpdate, StickerRow, StickerSearchQuery, StickerUpdate,
        add_sticker, auto_tag, auto_tag_prompt, best_sticker_match, compute_match_score,
        create_pack, escaped_like_pattern, get_pack, list_packs, match_sticker, next_cover_url,
        next_sticker_tags, parse_auto_tag_response, read_bounded_sticker_image_bytes,
        resolve_owned_sticker_image_path, search_stickers, sticker_match_response, update_pack,
        validate_sticker_file_size,
    };
    use crate::{app::AppState, public_api::middleware::AuthUser};

    fn sample_user() -> AuthUser {
        AuthUser {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000000811").expect("uuid should parse"),
            email: "stickers@example.com".to_string(),
            username: "stickers".to_string(),
            timezone: "Asia/Shanghai".to_string(),
            display_settings: json!({}),
            status: "active".to_string(),
            role: "user".to_string(),
            last_online_at: Some(Utc::now()),
        }
    }

    fn sticker_row(id: &str, tags: &str) -> StickerRow {
        StickerRow {
            id: Uuid::parse_str(id).expect("uuid should parse"),
            created_at: DateTime::parse_from_rfc3339("2026-01-01T00:00:00Z")
                .expect("timestamp should parse")
                .with_timezone(&Utc),
            pack_id: Uuid::parse_str("00000000-0000-0000-0000-000000000812")
                .expect("uuid should parse"),
            media_asset_id: Uuid::parse_str("00000000-0000-0000-0000-000000000813")
                .expect("uuid should parse"),
            tags: tags.to_string(),
        }
    }

    #[test]
    fn sticker_public_handler_prep_matches_current_score_semantics() {
        assert_eq!(compute_match_score("happy, cat", "happy"), 1.0);
        assert!(compute_match_score("happy-cat", "happy") > 0.5);
        assert_eq!(compute_match_score("sad", "happy"), 0.0);
    }

    #[test]
    fn sticker_public_handler_prep_selects_best_positive_match() {
        let best = best_sticker_match(
            vec![
                sticker_row("00000000-0000-0000-0000-000000000814", "sad"),
                sticker_row("00000000-0000-0000-0000-000000000815", "happy, cat"),
            ],
            "happy",
        )
        .expect("positive match should exist");
        assert_eq!(
            best.sticker_id.to_string(),
            "00000000-0000-0000-0000-000000000815"
        );
        assert_eq!(best.score, 1.0);
    }

    #[test]
    fn sticker_public_handler_prep_escapes_search_like_wildcards() {
        assert_eq!(escaped_like_pattern(r"cat_%\\"), r"%cat\_\%\\\\%");
    }

    #[test]
    fn sticker_public_handler_prep_distinguishes_missing_and_null_cover_url() {
        let omitted: StickerPackUpdate = serde_json::from_value(json!({})).expect("valid patch");
        let null_cover: StickerPackUpdate =
            serde_json::from_value(json!({"cover_url": null})).expect("valid patch");
        let value_cover: StickerPackUpdate =
            serde_json::from_value(json!({"cover_url": "/cover.png"})).expect("valid patch");

        assert_eq!(omitted.cover_url, NullablePatchField::Missing);
        assert_eq!(null_cover.cover_url, NullablePatchField::Null);
        assert_eq!(
            value_cover.cover_url,
            NullablePatchField::Value("/cover.png".to_string())
        );
        assert_eq!(
            next_cover_url(Some("/old.png".to_string()), omitted.cover_url),
            Some("/old.png".to_string())
        );
        assert_eq!(
            next_cover_url(Some("/old.png".to_string()), null_cover.cover_url),
            None
        );
    }

    #[test]
    fn sticker_public_handler_prep_treats_omitted_sticker_tags_as_noop() {
        let omitted: StickerUpdate = serde_json::from_value(json!({})).expect("valid patch");
        let null_tags: StickerUpdate =
            serde_json::from_value(json!({"tags": null})).expect("valid patch");
        let value_tags: StickerUpdate =
            serde_json::from_value(json!({"tags": "happy"})).expect("valid patch");

        assert_eq!(omitted.tags, NullablePatchField::Missing);
        assert_eq!(null_tags.tags, NullablePatchField::Null);
        assert_eq!(
            value_tags.tags,
            NullablePatchField::Value("happy".to_string())
        );
        assert_eq!(
            next_sticker_tags("old".to_string(), omitted.tags).expect("omitted is no-op"),
            "old"
        );
        let err = next_sticker_tags("old".to_string(), null_tags.tags)
            .expect_err("null tags should stay invalid");
        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
    }

    #[test]
    fn sticker_public_handler_prep_rejects_current_size_limit() {
        let err = validate_sticker_file_size(6 * 1024 * 1024).expect_err("large file should fail");
        assert_eq!(err.status, StatusCode::PAYLOAD_TOO_LARGE);
        assert!(err.detail.contains("5MB"));
    }

    #[tokio::test]
    async fn create_pack_rejects_blank_name_before_db_pool() {
        let err = create_pack(
            State(AppState::test_stub()),
            sample_user(),
            Json(StickerPackCreate {
                name: "".to_string(),
                cover_url: None,
            }),
        )
        .await
        .expect_err("invalid name should fail before db pool is required");
        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "name must be between 1 and 100 characters");
    }

    #[tokio::test]
    async fn update_pack_rejects_oversized_name_before_db_pool() {
        let err = update_pack(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000816").expect("uuid should parse"),
            ),
            State(AppState::test_stub()),
            sample_user(),
            Json(StickerPackUpdate {
                name: Some("x".repeat(101)),
                cover_url: NullablePatchField::Missing,
            }),
        )
        .await
        .expect_err("invalid name should fail before db pool is required");
        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "name must be between 1 and 100 characters");
    }

    #[tokio::test]
    async fn add_sticker_rejects_blank_tags_before_db_pool() {
        let err = add_sticker(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000816").expect("uuid should parse"),
            ),
            State(AppState::test_stub()),
            sample_user(),
            Json(StickerCreate {
                media_asset_id: Uuid::parse_str("00000000-0000-0000-0000-000000000817")
                    .expect("uuid should parse"),
                tags: "".to_string(),
            }),
        )
        .await
        .expect_err("invalid tags should fail before db pool is required");
        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "tags must be between 1 and 1000 characters");
    }

    #[tokio::test]
    async fn list_packs_valid_request_reaches_db_pool_boundary() {
        let err = list_packs(State(AppState::test_stub()), sample_user())
            .await
            .expect_err(
                "valid list request should reach db pool boundary while handler remains unmounted",
            );

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn get_pack_valid_request_reaches_db_pool_boundary() {
        let err = get_pack(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000816").expect("uuid should parse"),
            ),
            State(AppState::test_stub()),
            sample_user(),
        )
        .await
        .expect_err(
            "valid detail request should reach db pool boundary while handler remains unmounted",
        );

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn search_stickers_valid_request_reaches_db_pool_boundary() {
        let err = search_stickers(
            Query(StickerSearchQuery {
                q: "happy".to_string(),
            }),
            State(AppState::test_stub()),
            sample_user(),
        )
        .await
        .expect_err(
            "valid search request should reach db pool boundary while handler remains unmounted",
        );

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn match_sticker_valid_request_reaches_db_pool_boundary() {
        let err = match_sticker(
            Query(StickerMatchQuery {
                keyword: "happy".to_string(),
            }),
            State(AppState::test_stub()),
            sample_user(),
        )
        .await
        .expect_err(
            "valid match request should reach db pool boundary while handler remains unmounted",
        );

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn sticker_match_response_returns_json_for_a_match() {
        let result = StickerMatchResult {
            sticker_id: Uuid::parse_str("00000000-0000-0000-0000-000000000815")
                .expect("uuid should parse"),
            media_asset_id: Uuid::parse_str("00000000-0000-0000-0000-000000000816")
                .expect("uuid should parse"),
            tags: "happy wave".to_string(),
            score: 0.75,
        };

        let response = sticker_match_response(Some(result));
        assert_eq!(response.status(), StatusCode::OK);
        let body = to_bytes(response.into_body(), usize::MAX)
            .await
            .expect("response body should be readable");
        assert_eq!(
            serde_json::from_slice::<serde_json::Value>(&body).expect("body should be JSON"),
            json!({
                "sticker_id": "00000000-0000-0000-0000-000000000815",
                "media_asset_id": "00000000-0000-0000-0000-000000000816",
                "tags": "happy wave",
                "score": 0.75,
            })
        );
    }

    #[tokio::test]
    async fn sticker_match_response_returns_no_content_without_a_match() {
        let response = sticker_match_response(None);
        assert_eq!(response.status(), StatusCode::NO_CONTENT);
        let body = to_bytes(response.into_body(), usize::MAX)
            .await
            .expect("response body should be readable");
        assert!(body.is_empty());
    }

    #[test]
    fn auto_tag_prompt_uses_locale_specific_instruction() {
        assert!(auto_tag_prompt("zh-CN").contains("请用中文生成标签"));
        assert!(auto_tag_prompt("en").contains("Generate tags in English"));
        assert!(auto_tag_prompt("zh-CN").contains("comma-separated list"));
    }

    #[test]
    fn auto_tag_parser_deduplicates_and_ignores_invalid_tags() {
        let tags = parse_auto_tag_response(
            "\"happy, cat\nHappy, , a very very very very very very very very very long tag, waving\"",
        );
        assert_eq!(tags, vec!["happy", "cat", "waving"]);
    }

    #[tokio::test]
    async fn auto_tag_rejects_invalid_locale_before_db_pool() {
        let err = auto_tag(
            State(AppState::test_stub()),
            sample_user(),
            Json(AutoTagRequest {
                media_asset_id: Uuid::parse_str("00000000-0000-0000-0000-000000000817")
                    .expect("uuid should parse"),
                locale: "fr".to_string(),
            }),
        )
        .await
        .expect_err("invalid locale should be rejected before db pool is required");
        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "locale must be zh-CN or en");
    }

    #[tokio::test]
    async fn auto_tag_valid_request_reaches_db_pool_boundary() {
        let err = auto_tag(
            State(AppState::test_stub()),
            sample_user(),
            Json(AutoTagRequest {
                media_asset_id: Uuid::parse_str("00000000-0000-0000-0000-000000000817")
                    .expect("uuid should parse"),
                locale: "zh-CN".to_string(),
            }),
        )
        .await
        .expect_err("valid auto-tag request should reach db pool boundary");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn auto_tag_storage_key_reads_owned_image_and_enforces_byte_cap() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-sticker-autotag-cap-{}",
            Uuid::new_v4().simple()
        ));
        let user_id = sample_user().id;
        let ok_key = format!("uploads/{user_id}/2026/04/abcd1234_small.png");
        let big_key = format!("uploads/{user_id}/2026/04/abcd1234_large.png");
        let missing_key = format!("uploads/{user_id}/2026/04/abcd1234_missing.png");

        let ok_path = storage_root.join(&ok_key);
        std::fs::create_dir_all(ok_path.parent().expect("parent")).expect("create dir");
        std::fs::write(&ok_path, b"12345678").expect("write small file");
        std::fs::write(storage_root.join(&big_key), b"123456789").expect("write oversized file");

        let bytes = read_bounded_sticker_image_bytes(&storage_root, user_id, &ok_key, 8)
            .await
            .expect("owned image within cap should succeed")
            .expect("owned image should exist");
        assert_eq!(bytes, b"12345678");

        let missing = read_bounded_sticker_image_bytes(&storage_root, user_id, &missing_key, 8)
            .await
            .expect("missing owned image should return None");
        assert!(missing.is_none());

        let err = read_bounded_sticker_image_bytes(&storage_root, user_id, &big_key, 8)
            .await
            .expect_err("image exceeding byte cap must be rejected");
        assert_eq!(err.status, StatusCode::PAYLOAD_TOO_LARGE);

        let _ = std::fs::remove_dir_all(&storage_root);
    }

    #[tokio::test]
    async fn auto_tag_storage_key_rejects_absolute_traversal_cross_user_and_symlinks() {
        let base_dir = std::env::temp_dir().join(format!(
            "blackbox-sticker-autotag-confinement-{}",
            Uuid::new_v4().simple()
        ));
        let storage_root = base_dir.join("storage");
        let outside_file = base_dir.join("escape.png");
        std::fs::create_dir_all(&storage_root).expect("create storage root");
        std::fs::write(&outside_file, b"secret-outside").expect("write outside file");

        let owner_id = sample_user().id;
        let other_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000899").expect("uuid should parse");
        let other_key = format!("uploads/{other_id}/2026/04/abcd1234_secret.png");
        let backup_key = format!("backups/{other_id}/2026-04-01.tar.gz");
        for rel in [&other_key, &backup_key] {
            let full = storage_root.join(rel);
            std::fs::create_dir_all(full.parent().expect("parent")).expect("create dir");
            std::fs::write(&full, b"secret-tenant").expect("write tenant fixture");
        }

        for rejected in [
            "/etc/passwd".to_string(),
            outside_file.to_string_lossy().into_owned(),
            "../escape.png".to_string(),
            other_key,
            backup_key,
            format!("uploads/{owner_id}/2026/04/..\\escape.png"),
            format!("uploads/{owner_id}/2026/04/bad\0name.png"),
        ] {
            let err = resolve_owned_sticker_image_path(&storage_root, owner_id, &rejected)
                .expect_err(&format!(
                    "auto_tag path resolution must reject storage_key: {rejected:?}"
                ));
            assert_eq!(err.status, StatusCode::NOT_FOUND);

            let err = read_bounded_sticker_image_bytes(&storage_root, owner_id, &rejected, 1024)
                .await
                .expect_err(&format!(
                    "auto_tag reader must reject storage_key: {rejected:?}"
                ));
            assert_eq!(err.status, StatusCode::NOT_FOUND);
        }

        #[cfg(unix)]
        {
            let symlink_key = format!("uploads/{owner_id}/2026/04/abcd1234_link.png");
            let symlink_path = storage_root.join(&symlink_key);
            std::fs::create_dir_all(symlink_path.parent().expect("parent")).expect("create dir");
            std::os::unix::fs::symlink(&outside_file, &symlink_path).expect("create symlink");

            let err = resolve_owned_sticker_image_path(&storage_root, owner_id, &symlink_key)
                .expect_err("auto_tag path resolution must reject symlink escape");
            assert_eq!(err.status, StatusCode::NOT_FOUND);

            let err = read_bounded_sticker_image_bytes(&storage_root, owner_id, &symlink_key, 1024)
                .await
                .expect_err("auto_tag reader must reject symlink escape");
            assert_eq!(err.status, StatusCode::NOT_FOUND);
        }

        let _ = std::fs::remove_dir_all(&base_dir);
    }
}
