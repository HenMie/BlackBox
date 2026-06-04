use axum::{
    Json,
    extract::{Path, Query, State},
    http::StatusCode,
};
use chrono::{DateTime, Utc};
use serde::{Deserialize, Deserializer, Serialize};
use sqlx::{PgPool, Row};
use uuid::Uuid;

use super::{error::ApiError, middleware::AuthUser};
use crate::app::AppState;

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

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct StickerPackCreate {
    pub name: String,
    pub cover_url: Option<String>,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct StickerPackUpdate {
    pub name: Option<String>,
    #[serde(default)]
    pub cover_url: NullablePatchField<String>,
}

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct StickerPackResponse {
    pub id: Uuid,
    pub created_at: DateTime<Utc>,
    pub updated_at: DateTime<Utc>,
    pub name: String,
    pub cover_url: Option<String>,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct StickerCreate {
    pub media_asset_id: Uuid,
    pub tags: String,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct StickerUpdate {
    #[serde(default)]
    pub tags: NullablePatchField<String>,
}

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct StickerResponse {
    pub id: Uuid,
    pub created_at: DateTime<Utc>,
    pub pack_id: Uuid,
    pub media_asset_id: Uuid,
    pub tags: String,
}

#[derive(Debug, Serialize, PartialEq, Eq)]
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

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct AutoTagRequest {
    pub media_asset_id: Uuid,
    #[serde(default = "default_locale")]
    pub locale: String,
}

#[derive(Debug, Serialize, PartialEq)]
pub struct StickerMatchResult {
    pub sticker_id: Uuid,
    pub media_asset_id: Uuid,
    pub tags: String,
    pub score: f64,
}

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct StickerAutoTagOwnershipGuard {
    pub detail: &'static str,
    pub current_owner: &'static str,
    pub rust_route_scope: &'static str,
    pub rollback_target: &'static str,
    pub required_gates: Vec<&'static str>,
    pub non_claims: Vec<&'static str>,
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
        });
    }
    Ok(())
}

fn auto_tag_ownership_guard() -> StickerAutoTagOwnershipGuard {
    StickerAutoTagOwnershipGuard {
        detail: "Vision auto-tag generation remains Python-owned for stickers",
        current_owner: "python",
        rust_route_scope: "guard-only; no Vision request, provider call, media read, tag generation, DB write, or storage/artifact ownership",
        rollback_target: "DEFAULT_API_UPSTREAM / Python sticker auto-tag route",
        required_gates: vec![
            "Vision runtime owner transfer",
            "MediaAsset storage/artifact owner transfer",
            "route-owner approval",
            "job-semantics approval",
            "storage-migration approval",
            "shadow-review approval",
        ],
        non_claims: vec![
            "not Vision auto-tag runtime transfer",
            "not MediaAsset storage/artifact ownership transfer",
            "not broad public /api cutover",
            "not Python retirement",
        ],
    }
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
    let row =
        sqlx::query("SELECT file_size FROM media_assets WHERE id = $1 AND user_id = $2 LIMIT 1")
            .bind(media_asset_id)
            .bind(user_id)
            .fetch_optional(pool)
            .await
            .map_err(|_| ApiError::internal("Failed to load media asset"))?
            .ok_or_else(|| ApiError::not_found("Media asset not found"))?;
    Ok(MediaAssetRow {
        file_size: row.get("file_size"),
    })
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

pub async fn auto_tag(
    Json(body): Json<AutoTagRequest>,
) -> Result<(StatusCode, Json<StickerAutoTagOwnershipGuard>), ApiError> {
    validate_auto_tag_locale(&body.locale)?;
    let _ = body.media_asset_id;
    Ok((
        StatusCode::NOT_IMPLEMENTED,
        Json(auto_tag_ownership_guard()),
    ))
}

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

pub async fn match_sticker(
    Query(query): Query<StickerMatchQuery>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Option<StickerMatchResult>>, ApiError> {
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
    Ok(Json(best_sticker_match(
        rows.into_iter().map(sticker_row_from_pg).collect(),
        &query.keyword,
    )))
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
        AutoTagRequest, NullablePatchField, StickerCreate, StickerMatchQuery, StickerPackCreate,
        StickerPackUpdate, StickerRow, StickerSearchQuery, StickerUpdate, add_sticker, auto_tag,
        auto_tag_ownership_guard, best_sticker_match, compute_match_score, create_pack,
        escaped_like_pattern, get_pack, list_packs, match_sticker, next_cover_url,
        next_sticker_tags, search_stickers, update_pack, validate_sticker_file_size,
    };
    use crate::{app::AppState, public_api::middleware::AuthUser};
    use blackbox_runtime_kernel::RuntimeMode;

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
    fn sticker_public_handler_prep_matches_python_score_semantics() {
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
    fn sticker_public_handler_prep_rejects_python_size_limit() {
        let err = validate_sticker_file_size(6 * 1024 * 1024).expect_err("large file should fail");
        assert_eq!(err.status, StatusCode::PAYLOAD_TOO_LARGE);
        assert!(err.detail.contains("5MB"));
    }

    #[tokio::test]
    async fn create_pack_rejects_blank_name_before_db_pool() {
        let err = create_pack(
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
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
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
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
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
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
        let err = list_packs(
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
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
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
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
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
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
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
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
    async fn auto_tag_remains_python_owned_guard() {
        let (status, Json(guard)) = auto_tag(Json(AutoTagRequest {
            media_asset_id: Uuid::parse_str("00000000-0000-0000-0000-000000000817")
                .expect("uuid should parse"),
            locale: "zh-CN".to_string(),
        }))
        .await
        .expect("auto-tag should return structured guard");
        assert_eq!(status, StatusCode::NOT_IMPLEMENTED);
        assert_eq!(guard, auto_tag_ownership_guard());
        assert_eq!(guard.current_owner, "python");
        assert!(
            guard
                .rust_route_scope
                .contains("no Vision request, provider call, media read")
        );
        assert!(
            guard
                .non_claims
                .contains(&"not MediaAsset storage/artifact ownership transfer")
        );
    }

    #[tokio::test]
    async fn auto_tag_guard_validates_locale_before_owner_response() {
        let err = auto_tag(Json(AutoTagRequest {
            media_asset_id: Uuid::parse_str("00000000-0000-0000-0000-000000000817")
                .expect("uuid should parse"),
            locale: "fr".to_string(),
        }))
        .await
        .expect_err("invalid locale should be rejected before owner guard");
        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "locale must be zh-CN or en");
    }
}
