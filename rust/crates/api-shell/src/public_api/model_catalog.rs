use axum::{
    Json,
    extract::{Query, State},
    http::StatusCode,
};
use chrono::{DateTime, Utc};
use serde::{Deserialize, Serialize};
use serde_json::Value;
use sqlx::{Postgres, QueryBuilder, Row};

use super::{error::ApiError, middleware::AdminUser};
use crate::{
    app::AppState,
    model_catalog::{
        ModelCatalogSyncStateResponse, ModelCatalogSyncSummary, read_model_catalog_sync_state,
        sync_model_catalog,
    },
    model_catalog_match::{CatalogMatchResult, load_available_catalog_cards, match_catalog_cards},
};

#[derive(Debug, Deserialize, Default)]
pub struct ModelCatalogMatchQuery {
    #[serde(default)]
    pub q: String,
    pub provider_hint: Option<String>,
    pub limit: Option<u32>,
}

#[derive(Debug, Deserialize, Default)]
pub struct ModelCatalogListQuery {
    pub provider_id: Option<String>,
    pub q: Option<String>,
    #[serde(default)]
    pub include_unavailable: bool,
    pub limit: Option<u32>,
}

#[derive(Debug, Serialize)]
pub struct ModelCatalogProviderResponse {
    pub provider_id: String,
    pub name: String,
    pub api_url: Option<String>,
    pub available: bool,
    pub last_seen_at: DateTime<Utc>,
}

#[derive(Debug, Serialize)]
pub struct ModelCatalogModelResponse {
    pub provider_id: String,
    pub provider_name: String,
    pub provider_api_url: Option<String>,
    pub model_id: String,
    pub name: String,
    pub family: Option<String>,
    pub capabilities: Value,
    pub modalities: Value,
    pub context_window: Option<i32>,
    pub max_output_tokens: Option<i32>,
    pub pricing: Value,
    pub reasoning_options: Value,
    pub interleaved: Value,
    pub input_limit: Option<i32>,
    pub metadata: Option<Value>,
    pub raw: Value,
    pub available: bool,
    pub last_seen_at: DateTime<Utc>,
}

fn pool(state: &AppState) -> Result<&sqlx::PgPool, ApiError> {
    state
        .db_pool
        .as_ref()
        .ok_or_else(|| ApiError::internal("database pool not configured"))
}

pub async fn read_status(
    State(state): State<AppState>,
    _admin: AdminUser,
) -> Result<Json<ModelCatalogSyncStateResponse>, ApiError> {
    read_model_catalog_sync_state(pool(&state)?)
        .await
        .map(Json)
        .map_err(|error| ApiError::internal(error.to_string()))
}

pub async fn sync_now(
    State(state): State<AppState>,
    _admin: AdminUser,
) -> Result<Json<ModelCatalogSyncSummary>, ApiError> {
    sync_model_catalog(pool(&state)?)
        .await
        .map(Json)
        .map_err(|error| ApiError {
            status: StatusCode::BAD_GATEWAY,
            detail: error.to_string(),
            code: None,
        })
}

pub async fn list_providers(
    State(state): State<AppState>,
    _admin: AdminUser,
    Query(query): Query<ModelCatalogListQuery>,
) -> Result<Json<Vec<ModelCatalogProviderResponse>>, ApiError> {
    let mut sql = QueryBuilder::<Postgres>::new(
        "SELECT provider_id, name, api_url, available, last_seen_at \
         FROM model_catalog_providers WHERE TRUE",
    );
    if !query.include_unavailable {
        sql.push(" AND available = TRUE");
    }
    if let Some(search) = query.q.filter(|value| !value.trim().is_empty()) {
        let pattern = format!("%{}%", search.trim());
        sql.push(" AND (provider_id ILIKE ")
            .push_bind(pattern.clone())
            .push(" OR name ILIKE ")
            .push_bind(pattern)
            .push(")");
    }
    sql.push(" ORDER BY name, provider_id LIMIT ")
        .push_bind(i64::from(query.limit.unwrap_or(200).clamp(1, 500)));
    let rows = sql.build().fetch_all(pool(&state)?).await?;
    Ok(Json(
        rows.into_iter()
            .map(|row| ModelCatalogProviderResponse {
                provider_id: row.get("provider_id"),
                name: row.get("name"),
                api_url: row.get("api_url"),
                available: row.get("available"),
                last_seen_at: row.get("last_seen_at"),
            })
            .collect(),
    ))
}

pub async fn list_models(
    State(state): State<AppState>,
    _admin: AdminUser,
    Query(query): Query<ModelCatalogListQuery>,
) -> Result<Json<Vec<ModelCatalogModelResponse>>, ApiError> {
    let mut sql = QueryBuilder::<Postgres>::new(
        "SELECT m.provider_id, p.name AS provider_name, p.api_url AS provider_api_url, \
         m.model_id, m.name, m.family, m.capabilities, m.modalities, m.context_window, \
         m.max_output_tokens, m.pricing, m.metadata, m.raw, m.available, m.last_seen_at \
         FROM model_catalog_models m JOIN model_catalog_providers p ON p.provider_id = m.provider_id \
         WHERE TRUE",
    );
    if !query.include_unavailable {
        sql.push(" AND m.available = TRUE AND p.available = TRUE");
    }
    if let Some(provider_id) = query.provider_id.filter(|value| !value.is_empty()) {
        sql.push(" AND m.provider_id = ").push_bind(provider_id);
    }
    if let Some(search) = query.q.filter(|value| !value.trim().is_empty()) {
        let pattern = format!("%{}%", search.trim());
        sql.push(" AND (m.model_id ILIKE ")
            .push_bind(pattern.clone())
            .push(" OR m.name ILIKE ")
            .push_bind(pattern)
            .push(")");
    }
    sql.push(" ORDER BY p.name, m.name, m.model_id LIMIT ")
        .push_bind(i64::from(query.limit.unwrap_or(200).clamp(1, 500)));
    let rows = sql.build().fetch_all(pool(&state)?).await?;
    Ok(Json(
        rows.into_iter()
            .map(|row| ModelCatalogModelResponse {
                provider_id: row.get("provider_id"),
                provider_name: row.get("provider_name"),
                provider_api_url: row.get("provider_api_url"),
                model_id: row.get("model_id"),
                name: row.get("name"),
                family: row.get("family"),
                capabilities: row.get("capabilities"),
                modalities: row.get("modalities"),
                context_window: row.get("context_window"),
                max_output_tokens: row.get("max_output_tokens"),
                pricing: row.get("pricing"),
                reasoning_options: row
                    .get::<Value, _>("raw")
                    .get("reasoning_options")
                    .cloned()
                    .unwrap_or_else(|| Value::Array(Vec::new())),
                interleaved: row
                    .get::<Value, _>("raw")
                    .get("interleaved")
                    .cloned()
                    .unwrap_or(Value::Null),
                input_limit: row
                    .get::<Value, _>("raw")
                    .pointer("/limit/input")
                    .and_then(Value::as_i64)
                    .and_then(|n| i32::try_from(n).ok()),
                metadata: row.get("metadata"),
                raw: row.get("raw"),
                available: row.get("available"),
                last_seen_at: row.get("last_seen_at"),
            })
            .collect(),
    ))
}

pub async fn match_models(
    State(state): State<AppState>,
    _admin: AdminUser,
    Query(query): Query<ModelCatalogMatchQuery>,
) -> Result<Json<CatalogMatchResult>, ApiError> {
    let trimmed = query.q.trim();
    if trimmed.is_empty() {
        return Ok(Json(CatalogMatchResult {
            auto_match: None,
            suggestions: Vec::new(),
        }));
    }
    let cards = load_available_catalog_cards(pool(&state)?).await?;
    let limit = usize::try_from(query.limit.unwrap_or(8).clamp(1, 20)).unwrap_or(8);
    Ok(Json(match_catalog_cards(
        trimmed,
        query.provider_hint.as_deref(),
        &cards,
        limit,
    )))
}
