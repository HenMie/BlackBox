use axum::{
    Json,
    extract::{Path, State},
    http::{HeaderMap, StatusCode},
};
use blackbox_auth::{decrypt_api_key, encrypt_api_key, key_hint};
use blackbox_provider_gateway::{validate_custom_base_url, validate_provider_api_key};
use chrono::{DateTime, Utc};
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};
use sqlx::{PgPool, Postgres, Row};
use uuid::Uuid;

use super::{admin::ip_address_from_headers, error::ApiError, middleware::AdminUser};
use crate::app::AppState;

async fn write_provider_audit_in_tx(
    tx: &mut sqlx::Transaction<'_, Postgres>,
    admin: &AdminUser,
    headers: &HeaderMap,
    action: &str,
    target_type: &str,
    target_id: Uuid,
    detail: &Value,
) -> Result<(), ApiError> {
    let ip_address = ip_address_from_headers(headers);
    sqlx::query(
        "INSERT INTO admin_audit_logs \
         (id, admin_id, action, target_type, target_id, detail, ip_address) \
         VALUES ($1, (SELECT id FROM users WHERE id = $2), $3, $4, $5, $6, $7)",
    )
    .bind(Uuid::new_v4())
    .bind(admin.0.id)
    .bind(action)
    .bind(target_type)
    .bind(target_id.to_string())
    .bind(detail)
    .bind(&ip_address)
    .execute(&mut **tx)
    .await
    .map_err(|_| ApiError::internal("Failed to write admin audit log"))?;
    Ok(())
}

fn pool(state: &AppState) -> Result<&PgPool, ApiError> {
    state
        .db_pool
        .as_ref()
        .ok_or_else(|| ApiError::internal("database pool not configured"))
}

fn encryption_key(state: &AppState) -> Result<&str, ApiError> {
    state
        .encryption_key_b64
        .as_deref()
        .ok_or_else(|| ApiError::internal("ENCRYPTION_KEY is not configured"))
}

fn validate_adapter(adapter_kind: &str) -> Result<(), ApiError> {
    match adapter_kind {
        "openai"
        | "openai_responses"
        | "openai_compat"
        | "openai_compat_litellm"
        | "gemini"
        | "claude"
        | "novelai" => Ok(()),
        _ => Err(ApiError::unprocessable(format!(
            "unsupported adapter_kind {adapter_kind:?}"
        ))),
    }
}

fn validate_text(value: &str, field: &str, max: usize) -> Result<String, ApiError> {
    let value = value.trim();
    if value.is_empty() || value.chars().count() > max {
        return Err(ApiError::unprocessable(format!(
            "{field} must be between 1 and {max} characters"
        )));
    }
    Ok(value.to_owned())
}

#[derive(Debug, Serialize)]
pub struct ProviderConfigResponse {
    pub id: Uuid,
    pub provider_key: String,
    pub display_name: String,
    pub adapter_kind: String,
    pub base_url: Option<String>,
    pub key_hint: Option<String>,
    pub is_enabled: bool,
    pub is_valid: bool,
    pub catalog_provider_id: Option<String>,
    pub model_count: i64,
    pub created_at: DateTime<Utc>,
    pub updated_at: DateTime<Utc>,
}

#[derive(Debug, Deserialize)]
pub struct ProviderConfigCreateRequest {
    pub provider_key: String,
    pub display_name: String,
    pub adapter_kind: String,
    pub base_url: Option<String>,
    pub api_key: String,
    #[serde(default = "default_true")]
    pub is_enabled: bool,
    pub catalog_provider_id: Option<String>,
}

#[derive(Debug, Deserialize, Default)]
pub struct ProviderConfigUpdateRequest {
    pub provider_key: Option<String>,
    pub display_name: Option<String>,
    pub adapter_kind: Option<String>,
    pub base_url: Option<String>,
    pub api_key: Option<String>,
    pub is_enabled: Option<bool>,
    pub catalog_provider_id: Option<String>,
}

fn default_true() -> bool {
    true
}

#[derive(Debug, Serialize)]
pub struct ModelEntryResponse {
    pub id: Uuid,
    pub provider_config_id: Uuid,
    pub provider_key: String,
    pub provider_display_name: String,
    pub name: String,
    pub model_name: String,
    pub catalog_provider_id: Option<String>,
    pub catalog_model_id: Option<String>,
    pub preset_type: String,
    pub max_output_tokens: i32,
    pub capabilities: Value,
    pub catalog_metadata: Option<Value>,
    pub metadata_overrides: Value,
    pub is_enabled: bool,
    pub is_valid: bool,
    pub catalog_available: bool,
    pub input_price_per_million: f64,
    pub cache_write_input_price_per_million: f64,
    pub cache_read_input_price_per_million: f64,
    pub output_price_per_million: f64,
    pub created_at: DateTime<Utc>,
    pub updated_at: DateTime<Utc>,
}

#[derive(Debug, Deserialize)]
pub struct ModelEntryCreateRequest {
    pub name: String,
    pub model_id: String,
    #[serde(default = "default_model_type")]
    pub preset_type: String,
    pub catalog_provider_id: Option<String>,
    pub catalog_model_id: Option<String>,
    pub max_output_tokens: Option<i32>,
    pub capabilities: Option<Value>,
    #[serde(default)]
    pub is_enabled: bool,
    pub input_price_per_million: Option<f64>,
    pub cache_write_input_price_per_million: Option<f64>,
    pub cache_read_input_price_per_million: Option<f64>,
    pub output_price_per_million: Option<f64>,
}

fn default_model_type() -> String {
    "text".to_owned()
}

fn merge_capabilities(base: Option<&Value>, overrides: Option<&Value>) -> Result<Value, ApiError> {
    let mut merged = serde_json::Map::new();
    for value in [base, overrides].into_iter().flatten() {
        let object = value
            .as_object()
            .ok_or_else(|| ApiError::unprocessable("capabilities must be an object"))?;
        merged.extend(object.clone());
    }
    Ok(Value::Object(merged))
}

fn record_metadata_overrides(
    current: &Value,
    capabilities: Option<&Value>,
    max_output: Option<i32>,
    prices: &[(&str, Option<f64>)],
) -> Result<Value, ApiError> {
    let mut next = current.clone();
    if let Some(capabilities) = capabilities {
        next["capabilities"] = merge_capabilities(current.get("capabilities"), Some(capabilities))?;
    }
    if let Some(max_output) = max_output {
        if next.get("limit").is_none() {
            next["limit"] = json!({});
        }
        next["limit"]["output"] = json!(max_output);
    }
    for &(name, price) in prices {
        if let Some(price) = price {
            if !price.is_finite() || price < 0.0 {
                return Err(ApiError::unprocessable(format!(
                    "cost.{name} must be a non-negative finite price in USD / million tokens"
                )));
            }
            if next.get("cost").is_none() {
                next["cost"] = json!({});
            }
            next["cost"][name] = json!(price);
        }
    }
    Ok(next)
}

#[derive(Debug, Deserialize, Default)]
pub struct ModelEntryUpdateRequest {
    pub name: Option<String>,
    pub model_id: Option<String>,
    pub preset_type: Option<String>,
    pub max_output_tokens: Option<i32>,
    pub capabilities: Option<Value>,
    pub is_enabled: Option<bool>,
    pub input_price_per_million: Option<f64>,
    pub cache_write_input_price_per_million: Option<f64>,
    pub cache_read_input_price_per_million: Option<f64>,
    pub output_price_per_million: Option<f64>,
}

const PROVIDER_LIST_QUERY: &str = "SELECT p.id, p.provider_key, p.display_name, p.adapter_kind, p.base_url, p.key_hint, p.is_enabled, p.is_valid, p.catalog_provider_id, p.created_at, p.updated_at, COUNT(m.id)::BIGINT AS model_count FROM model_provider_configs p LEFT JOIN model_presets m ON m.provider_config_id = p.id WHERE m.user_id IS NULL OR m.id IS NULL GROUP BY p.id ORDER BY p.display_name, p.id";

const MODEL_LIST_QUERY: &str = "SELECT m.id, m.provider_config_id, p.provider_key, p.display_name AS provider_display_name, m.name, m.model_name, m.catalog_provider_id, m.catalog_model_id, m.preset_type, m.max_output_tokens, m.capabilities, m.catalog_metadata, m.metadata_overrides, m.is_enabled, m.is_valid, (m.catalog_provider_id IS NULL OR EXISTS (SELECT 1 FROM model_catalog_models c WHERE c.provider_id = m.catalog_provider_id AND c.model_id = m.catalog_model_id AND c.available = TRUE)) AS catalog_available, m.input_price_per_million, m.cache_write_input_price_per_million, m.cache_read_input_price_per_million, m.output_price_per_million, m.created_at, m.updated_at FROM model_presets m JOIN model_provider_configs p ON p.id = m.provider_config_id WHERE m.id = $1 AND m.user_id IS NULL";
const MODEL_LIST_FOR_PROVIDER_QUERY: &str = "SELECT m.id, m.provider_config_id, p.provider_key, p.display_name AS provider_display_name, m.name, m.model_name, m.catalog_provider_id, m.catalog_model_id, m.preset_type, m.max_output_tokens, m.capabilities, m.catalog_metadata, m.metadata_overrides, m.is_enabled, m.is_valid, (m.catalog_provider_id IS NULL OR EXISTS (SELECT 1 FROM model_catalog_models c WHERE c.provider_id = m.catalog_provider_id AND c.model_id = m.catalog_model_id AND c.available = TRUE)) AS catalog_available, m.input_price_per_million, m.cache_write_input_price_per_million, m.cache_read_input_price_per_million, m.output_price_per_million, m.created_at, m.updated_at FROM model_presets m JOIN model_provider_configs p ON p.id = m.provider_config_id WHERE m.provider_config_id = $1 AND m.user_id IS NULL ORDER BY m.name, m.model_name";

fn provider_from_row(row: &sqlx::postgres::PgRow) -> ProviderConfigResponse {
    ProviderConfigResponse {
        id: row.get("id"),
        provider_key: row.get("provider_key"),
        display_name: row.get("display_name"),
        adapter_kind: row.get("adapter_kind"),
        base_url: row.get("base_url"),
        key_hint: row.get("key_hint"),
        is_enabled: row.get("is_enabled"),
        is_valid: row.get("is_valid"),
        catalog_provider_id: row.get("catalog_provider_id"),
        model_count: row.get("model_count"),
        created_at: row.get("created_at"),
        updated_at: row.get("updated_at"),
    }
}

fn model_from_row(row: sqlx::postgres::PgRow) -> ModelEntryResponse {
    ModelEntryResponse {
        id: row.get("id"),
        provider_config_id: row.get("provider_config_id"),
        provider_key: row.get("provider_key"),
        provider_display_name: row.get("provider_display_name"),
        name: row.get("name"),
        model_name: row.get("model_name"),
        catalog_provider_id: row.get("catalog_provider_id"),
        catalog_model_id: row.get("catalog_model_id"),
        preset_type: row.get("preset_type"),
        max_output_tokens: row.get("max_output_tokens"),
        capabilities: row.get("capabilities"),
        catalog_metadata: row.get("catalog_metadata"),
        metadata_overrides: row.get("metadata_overrides"),
        is_enabled: row.get("is_enabled"),
        is_valid: row.get("is_valid"),
        catalog_available: row.get("catalog_available"),
        input_price_per_million: row.get("input_price_per_million"),
        cache_write_input_price_per_million: row.get("cache_write_input_price_per_million"),
        cache_read_input_price_per_million: row.get("cache_read_input_price_per_million"),
        output_price_per_million: row.get("output_price_per_million"),
        created_at: row.get("created_at"),
        updated_at: row.get("updated_at"),
    }
}

async fn load_provider(pool: &PgPool, id: Uuid) -> Result<sqlx::postgres::PgRow, ApiError> {
    sqlx::query("SELECT id, provider_key, display_name, adapter_kind, base_url, encrypted_api_key, key_hint, is_enabled, is_valid, catalog_provider_id, created_at, updated_at FROM model_provider_configs WHERE id = $1")
        .bind(id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load model provider"))?
        .ok_or_else(|| ApiError::not_found("Model provider not found"))
}

pub async fn list_provider_configs(
    State(state): State<AppState>,
    _admin: AdminUser,
) -> Result<Json<Vec<ProviderConfigResponse>>, ApiError> {
    let rows = sqlx::query(PROVIDER_LIST_QUERY)
        .fetch_all(pool(&state)?)
        .await
        .map_err(|_| ApiError::internal("Failed to list model providers"))?;
    Ok(Json(rows.iter().map(provider_from_row).collect()))
}

pub async fn create_provider_config(
    State(state): State<AppState>,
    admin: AdminUser,
    headers: HeaderMap,
    Json(body): Json<ProviderConfigCreateRequest>,
) -> Result<(StatusCode, Json<ProviderConfigResponse>), ApiError> {
    let provider_key = validate_text(&body.provider_key, "provider_key", 50)?.to_ascii_lowercase();
    let display_name = validate_text(&body.display_name, "display_name", 100)?;
    let adapter_kind = validate_text(&body.adapter_kind, "adapter_kind", 32)?;
    validate_adapter(&adapter_kind)?;
    let api_key = validate_text(&body.api_key, "api_key", 4096)?;
    let base_url = body
        .base_url
        .as_deref()
        .map(str::trim)
        .filter(|v| !v.is_empty());
    if let Some(url) = base_url {
        validate_custom_base_url(url)
            .map_err(|error| ApiError::unprocessable(error.to_string()))?;
    }
    let encrypted = encrypt_api_key(&api_key, encryption_key(&state)?)
        .map_err(|_| ApiError::internal("Failed to encrypt model provider credential"))?;
    let id = Uuid::new_v4();
    let pool = pool(&state)?;
    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to create model provider"))?;
    sqlx::query("INSERT INTO model_provider_configs (id, provider_key, display_name, adapter_kind, base_url, encrypted_api_key, key_hint, is_enabled, is_valid, catalog_provider_id) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,FALSE,$9)")
        .bind(id).bind(&provider_key).bind(&display_name).bind(&adapter_kind).bind(base_url).bind(&encrypted).bind(key_hint(&api_key)).bind(body.is_enabled).bind(&body.catalog_provider_id)
        .execute(&mut *tx).await.map_err(|_| ApiError::internal("Failed to create model provider"))?;
    write_provider_audit_in_tx(
        &mut tx,
        &admin,
        &headers,
        "model_provider.create",
        "model_provider",
        id,
        &json!({
            "display_name": display_name,
            "provider_key": provider_key,
            "adapter_kind": adapter_kind,
            "is_enabled": body.is_enabled,
        }),
    )
    .await?;
    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to create model provider"))?;
    let row = sqlx::query(PROVIDER_LIST_QUERY)
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load created model provider"))?
        .into_iter()
        .find(|row| row.get::<Uuid, _>("id") == id)
        .ok_or_else(|| ApiError::internal("Created model provider disappeared"))?;
    Ok((StatusCode::CREATED, Json(provider_from_row(&row))))
}

pub async fn update_provider_config(
    Path(id): Path<Uuid>,
    State(state): State<AppState>,
    admin: AdminUser,
    headers: HeaderMap,
    Json(body): Json<ProviderConfigUpdateRequest>,
) -> Result<Json<ProviderConfigResponse>, ApiError> {
    let pool = pool(&state)?;
    let current = load_provider(pool, id).await?;
    let provider_key = body
        .provider_key
        .as_deref()
        .map(|v| validate_text(v, "provider_key", 50))
        .transpose()?
        .map(|v| v.to_ascii_lowercase())
        .unwrap_or_else(|| current.get("provider_key"));
    let display_name = body
        .display_name
        .as_deref()
        .map(|v| validate_text(v, "display_name", 100))
        .transpose()?
        .unwrap_or_else(|| current.get("display_name"));
    let adapter_kind = body
        .adapter_kind
        .as_deref()
        .map(|v| validate_text(v, "adapter_kind", 32))
        .transpose()?
        .unwrap_or_else(|| current.get("adapter_kind"));
    validate_adapter(&adapter_kind)?;
    let base_url = body
        .base_url
        .as_deref()
        .map(str::trim)
        .filter(|v| !v.is_empty())
        .map(str::to_owned)
        .or_else(|| current.get("base_url"));
    if let Some(url) = base_url.as_deref() {
        validate_custom_base_url(url)
            .map_err(|error| ApiError::unprocessable(error.to_string()))?;
    }
    let key_rotated = body
        .api_key
        .as_deref()
        .is_some_and(|v| !v.trim().is_empty());
    let (encrypted, hint) = if let Some(api_key) =
        body.api_key.as_deref().filter(|v| !v.trim().is_empty())
    {
        let api_key = validate_text(api_key, "api_key", 4096)?;
        (
            encrypt_api_key(&api_key, encryption_key(&state)?)
                .map_err(|_| ApiError::internal("Failed to encrypt model provider credential"))?,
            Some(key_hint(&api_key)),
        )
    } else {
        (current.get("encrypted_api_key"), current.get("key_hint"))
    };
    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to update model provider"))?;
    sqlx::query("UPDATE model_provider_configs SET provider_key=$1, display_name=$2, adapter_kind=$3, base_url=$4, encrypted_api_key=$5, key_hint=$6, is_enabled=COALESCE($7,is_enabled), is_valid=CASE WHEN $8 THEN FALSE ELSE is_valid END, catalog_provider_id=COALESCE($9,catalog_provider_id), updated_at=NOW() WHERE id=$10")
        .bind(&provider_key).bind(&display_name).bind(&adapter_kind).bind(&base_url).bind(&encrypted).bind(&hint).bind(body.is_enabled).bind(key_rotated || body.base_url.is_some() || body.provider_key.is_some() || body.adapter_kind.is_some()).bind(&body.catalog_provider_id).bind(id)
        .execute(&mut *tx).await.map_err(|_| ApiError::internal("Failed to update model provider"))?;
    write_provider_audit_in_tx(
        &mut tx,
        &admin,
        &headers,
        "model_provider.update",
        "model_provider",
        id,
        &json!({
            "display_name": display_name,
            "provider_key": provider_key,
            "adapter_kind": adapter_kind,
            "api_key_updated": key_rotated,
            "is_enabled": body.is_enabled,
        }),
    )
    .await?;
    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to update model provider"))?;
    let row = sqlx::query(PROVIDER_LIST_QUERY)
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load updated model provider"))?
        .into_iter()
        .find(|row| row.get::<Uuid, _>("id") == id)
        .ok_or_else(|| ApiError::internal("Updated model provider disappeared"))?;
    Ok(Json(provider_from_row(&row)))
}

pub async fn delete_provider_config(
    Path(id): Path<Uuid>,
    State(state): State<AppState>,
    admin: AdminUser,
    headers: HeaderMap,
) -> Result<StatusCode, ApiError> {
    let pool = pool(&state)?;
    let current = load_provider(pool, id).await?;
    let count: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM model_presets WHERE provider_config_id=$1")
            .bind(id)
            .fetch_one(pool)
            .await
            .map_err(|_| ApiError::internal("Failed to inspect model provider"))?;
    if count > 0 {
        return Err(ApiError::conflict("Model provider still has model entries"));
    }
    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to delete model provider"))?;
    let result = sqlx::query("DELETE FROM model_provider_configs WHERE id=$1")
        .bind(id)
        .execute(&mut *tx)
        .await
        .map_err(|_| ApiError::internal("Failed to delete model provider"))?;
    if result.rows_affected() == 0 {
        return Err(ApiError::not_found("Model provider not found"));
    }
    write_provider_audit_in_tx(
        &mut tx,
        &admin,
        &headers,
        "model_provider.delete",
        "model_provider",
        id,
        &json!({
            "display_name": current.get::<String, _>("display_name"),
            "provider_key": current.get::<String, _>("provider_key"),
        }),
    )
    .await?;
    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to delete model provider"))?;
    Ok(StatusCode::NO_CONTENT)
}

pub async fn validate_provider_config(
    Path(id): Path<Uuid>,
    State(state): State<AppState>,
    _admin: AdminUser,
) -> Result<Json<Value>, ApiError> {
    let pool = pool(&state)?;
    let row = load_provider(pool, id).await?;
    let api_key: String = decrypt_api_key(
        &row.get::<String, _>("encrypted_api_key"),
        encryption_key(&state)?,
    )
    .map_err(|_| ApiError::internal("Failed to decrypt model provider credential"))?;
    let provider_key = row.get::<String, _>("provider_key");
    let adapter_kind = row.get::<String, _>("adapter_kind");
    let validation_provider = match adapter_kind.as_str() {
        "openai" | "openai_responses" | "openai_compat" | "openai_compat_litellm" => "openai",
        "gemini" => "gemini",
        "claude" => "claude",
        "novelai" => "novelai",
        _ => provider_key.as_str(),
    };
    let (is_valid, message) = validate_provider_api_key(
        validation_provider,
        &api_key,
        row.get::<Option<String>, _>("base_url").as_deref(),
    )
    .await;
    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to store model provider validation"))?;
    sqlx::query("UPDATE model_provider_configs SET is_valid=$1, updated_at=NOW() WHERE id=$2")
        .bind(is_valid)
        .bind(id)
        .execute(&mut *tx)
        .await
        .map_err(|_| ApiError::internal("Failed to store model provider validation"))?;
    sqlx::query(
        "UPDATE model_presets SET is_valid=$1, updated_at=NOW() WHERE provider_config_id=$2",
    )
    .bind(is_valid)
    .bind(id)
    .execute(&mut *tx)
    .await
    .map_err(|_| ApiError::internal("Failed to update model provider entries"))?;
    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to store model provider validation"))?;
    Ok(Json(
        json!({"id": id, "is_valid": is_valid, "message": message}),
    ))
}

pub async fn decrypt_provider_config(
    Path(id): Path<Uuid>,
    State(state): State<AppState>,
    admin: AdminUser,
    headers: HeaderMap,
) -> Result<Json<Value>, ApiError> {
    let pool = pool(&state)?;
    let row = load_provider(pool, id).await?;
    let api_key = decrypt_api_key(
        &row.get::<String, _>("encrypted_api_key"),
        encryption_key(&state)?,
    )
    .map_err(|_| ApiError::internal("Failed to decrypt model provider credential"))?;
    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to audit model provider decrypt"))?;
    write_provider_audit_in_tx(
        &mut tx,
        &admin,
        &headers,
        "model_provider.decrypt",
        "model_provider",
        id,
        &json!({
            "display_name": row.get::<String, _>("display_name"),
            "provider_key": row.get::<String, _>("provider_key"),
        }),
    )
    .await?;
    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to audit model provider decrypt"))?;
    Ok(Json(json!({"id": id, "api_key": api_key})))
}

pub async fn list_model_entries(
    Path(provider_id): Path<Uuid>,
    State(state): State<AppState>,
    _admin: AdminUser,
) -> Result<Json<Vec<ModelEntryResponse>>, ApiError> {
    let rows = sqlx::query(MODEL_LIST_FOR_PROVIDER_QUERY)
        .bind(provider_id)
        .fetch_all(pool(&state)?)
        .await
        .map_err(|_| ApiError::internal("Failed to list model entries"))?;
    Ok(Json(rows.into_iter().map(model_from_row).collect()))
}

pub async fn create_model_entry(
    Path(provider_id): Path<Uuid>,
    State(state): State<AppState>,
    admin: AdminUser,
    headers: HeaderMap,
    Json(body): Json<ModelEntryCreateRequest>,
) -> Result<(StatusCode, Json<ModelEntryResponse>), ApiError> {
    let pool = pool(&state)?;
    let provider = load_provider(pool, provider_id).await?;
    let name = validate_text(&body.name, "name", 100)?;
    let model_id = validate_text(&body.model_id, "model_id", 200)?;
    if body.preset_type != "text" && body.preset_type != "image_generation" {
        return Err(ApiError::unprocessable(
            "preset_type must be text or image_generation",
        ));
    }
    if body.catalog_provider_id.is_some() != body.catalog_model_id.is_some() {
        return Err(ApiError::unprocessable(
            "catalog_provider_id and catalog_model_id must be provided together",
        ));
    }
    let catalog_metadata: Option<Value> = if let (Some(catalog_provider), Some(catalog_model)) =
        (&body.catalog_provider_id, &body.catalog_model_id)
    {
        let row = sqlx::query("SELECT metadata FROM model_catalog_models WHERE provider_id = $1 AND model_id = $2 AND available = TRUE")
            .bind(catalog_provider).bind(catalog_model).fetch_optional(pool).await?
            .ok_or_else(|| ApiError::unprocessable("Catalog model is unavailable"))?;
        Some(row.get::<Option<Value>, _>("metadata").ok_or_else(|| {
            ApiError::unprocessable(
                "Catalog model has no validated metadata; sync the model catalog before importing",
            )
        })?)
    } else {
        None
    };
    let base = catalog_metadata.as_ref();
    let capabilities = merge_capabilities(
        base.and_then(|m| m.get("capabilities")),
        body.capabilities.as_ref(),
    )?;
    let max_output = body
        .max_output_tokens
        .or_else(|| {
            base.and_then(|m| m.pointer("/limit/output"))
                .and_then(Value::as_i64)
                .and_then(|n| i32::try_from(n).ok())
        })
        .unwrap_or(65535);
    if max_output <= 0 {
        return Err(ApiError::unprocessable(
            "max_output_tokens must be positive",
        ));
    }
    let prices = [
        ("input", body.input_price_per_million),
        ("cache_write", body.cache_write_input_price_per_million),
        ("cache_read", body.cache_read_input_price_per_million),
        ("output", body.output_price_per_million),
    ];
    let metadata_overrides = record_metadata_overrides(
        &json!({}),
        body.capabilities.as_ref(),
        body.max_output_tokens,
        &prices,
    )?;
    let resolved_prices = prices.map(|(name, explicit)| {
        explicit
            .or_else(|| {
                base.and_then(|m| m.get("cost"))
                    .and_then(|m| m.get(name))
                    .and_then(Value::as_f64)
            })
            .unwrap_or(0.0)
    });
    let id = Uuid::new_v4();
    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to create model entry"))?;
    sqlx::query("INSERT INTO model_presets (id,user_id,name,provider,base_url,encrypted_key,key_hint,model_name,catalog_provider_id,catalog_model_id,max_output_tokens,capabilities,is_enabled,preset_type,input_price_per_million,cache_write_input_price_per_million,cache_read_input_price_per_million,output_price_per_million,is_valid,provider_config_id,catalog_metadata,metadata_overrides) VALUES ($1,NULL,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16,$17,$18,$19,$20,$21)")
        .bind(id).bind(&name).bind(provider.get::<String,_>("provider_key")).bind(provider.get::<Option<String>,_>("base_url")).bind(provider.get::<String,_>("encrypted_api_key")).bind(provider.get::<Option<String>,_>("key_hint")).bind(&model_id).bind(&body.catalog_provider_id).bind(&body.catalog_model_id).bind(max_output).bind(&capabilities).bind(body.is_enabled).bind(&body.preset_type).bind(resolved_prices[0]).bind(resolved_prices[1]).bind(resolved_prices[2]).bind(resolved_prices[3]).bind(provider.get::<bool,_>("is_valid")).bind(provider_id).bind(&catalog_metadata).bind(&metadata_overrides)
        .execute(&mut *tx).await.map_err(|_| ApiError::internal("Failed to create model entry"))?;
    write_provider_audit_in_tx(
        &mut tx,
        &admin,
        &headers,
        "model_entry.create",
        "model_preset",
        id,
        &json!({
            "name": name,
            "model_name": model_id,
            "provider_key": provider.get::<String, _>("provider_key"),
            "preset_type": body.preset_type,
        }),
    )
    .await?;
    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to create model entry"))?;
    let row = sqlx::query(MODEL_LIST_QUERY)
        .bind(id)
        .fetch_one(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load created model entry"))?;
    Ok((StatusCode::CREATED, Json(model_from_row(row))))
}

pub async fn update_model_entry(
    Path((provider_id, model_id)): Path<(Uuid, Uuid)>,
    State(state): State<AppState>,
    admin: AdminUser,
    headers: HeaderMap,
    Json(body): Json<ModelEntryUpdateRequest>,
) -> Result<Json<ModelEntryResponse>, ApiError> {
    let pool = pool(&state)?;
    let current = sqlx::query(MODEL_LIST_QUERY)
        .bind(model_id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load model entry"))?
        .ok_or_else(|| ApiError::not_found("Model entry not found"))?;
    if current.get::<Uuid, _>("provider_config_id") != provider_id {
        return Err(ApiError::not_found("Model entry not found"));
    }
    let name = body
        .name
        .as_deref()
        .map(|v| validate_text(v, "name", 100))
        .transpose()?
        .unwrap_or_else(|| current.get("name"));
    let next_model = body
        .model_id
        .as_deref()
        .map(|v| validate_text(v, "model_id", 200))
        .transpose()?
        .unwrap_or_else(|| current.get("model_name"));
    let clear_catalog = body.model_id.is_some()
        && body.model_id.as_deref() != Some(current.get::<String, _>("model_name").as_str());
    let preset_type = body
        .preset_type
        .clone()
        .unwrap_or_else(|| current.get("preset_type"));
    if preset_type != "text" && preset_type != "image_generation" {
        return Err(ApiError::unprocessable(
            "preset_type must be text or image_generation",
        ));
    }
    let max_output = body
        .max_output_tokens
        .unwrap_or_else(|| current.get("max_output_tokens"));
    if max_output <= 0 {
        return Err(ApiError::unprocessable(
            "max_output_tokens must be positive",
        ));
    }
    let capabilities = merge_capabilities(
        Some(&current.get::<Value, _>("capabilities")),
        body.capabilities.as_ref(),
    )?;
    let metadata_overrides = record_metadata_overrides(
        &current.get::<Value, _>("metadata_overrides"),
        body.capabilities.as_ref(),
        body.max_output_tokens,
        &[
            ("input", body.input_price_per_million),
            ("cache_write", body.cache_write_input_price_per_million),
            ("cache_read", body.cache_read_input_price_per_million),
            ("output", body.output_price_per_million),
        ],
    )?;
    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to update model entry"))?;
    sqlx::query("UPDATE model_presets SET name=$1, model_name=$2, catalog_provider_id=CASE WHEN $3 THEN NULL ELSE catalog_provider_id END, catalog_model_id=CASE WHEN $3 THEN NULL ELSE catalog_model_id END, max_output_tokens=$4, capabilities=$5, is_enabled=COALESCE($6,is_enabled), preset_type=$7, input_price_per_million=COALESCE($8,input_price_per_million), cache_write_input_price_per_million=COALESCE($9,cache_write_input_price_per_million), cache_read_input_price_per_million=COALESCE($10,cache_read_input_price_per_million), output_price_per_million=COALESCE($11,output_price_per_million), catalog_metadata=CASE WHEN $3 THEN NULL ELSE catalog_metadata END, metadata_overrides=$14, updated_at=NOW() WHERE id=$12 AND provider_config_id=$13")
        .bind(&name).bind(&next_model).bind(clear_catalog).bind(max_output).bind(&capabilities).bind(body.is_enabled).bind(&preset_type).bind(body.input_price_per_million).bind(body.cache_write_input_price_per_million).bind(body.cache_read_input_price_per_million).bind(body.output_price_per_million).bind(model_id).bind(current.get::<Uuid,_>("provider_config_id")).bind(&metadata_overrides)
        .execute(&mut *tx).await.map_err(|_| ApiError::internal("Failed to update model entry"))?;
    write_provider_audit_in_tx(
        &mut tx,
        &admin,
        &headers,
        "model_entry.update",
        "model_preset",
        model_id,
        &json!({
            "name": name,
            "model_name": next_model,
            "preset_type": preset_type,
            "is_enabled": body.is_enabled,
        }),
    )
    .await?;
    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to update model entry"))?;
    let row = sqlx::query(MODEL_LIST_QUERY)
        .bind(model_id)
        .fetch_one(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load updated model entry"))?;
    Ok(Json(model_from_row(row)))
}

pub async fn delete_model_entry(
    Path((provider_id, model_id)): Path<(Uuid, Uuid)>,
    State(state): State<AppState>,
    admin: AdminUser,
    headers: HeaderMap,
) -> Result<StatusCode, ApiError> {
    let pool = pool(&state)?;
    let current = sqlx::query(MODEL_LIST_QUERY)
        .bind(model_id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load model entry"))?
        .ok_or_else(|| ApiError::not_found("Model entry not found"))?;
    if current.get::<Uuid, _>("provider_config_id") != provider_id {
        return Err(ApiError::not_found("Model entry not found"));
    }
    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to delete model entry"))?;
    let mut cleared_task_defaults = sqlx::query(
        "DELETE FROM admin_model_task_defaults WHERE model_preset_id = $1 RETURNING task_type",
    )
    .bind(model_id)
    .fetch_all(&mut *tx)
    .await
    .map_err(|_| ApiError::internal("Failed to clear admin model task defaults"))?
    .into_iter()
    .map(|row| row.get::<String, _>("task_type"))
    .collect::<Vec<_>>();
    cleared_task_defaults.sort();
    sqlx::query(
        "UPDATE conversations SET model_configuration_invalidated_at = NOW(), updated_at = NOW() \
         WHERE model_preset_id = $1",
    )
    .bind(model_id)
    .execute(&mut *tx)
    .await
    .map_err(|_| ApiError::internal("Failed to invalidate conversation model selections"))?;
    sqlx::query(
        "UPDATE user_model_profiles SET selection_invalidated_at = NOW(), updated_at = NOW() \
         WHERE model_preset_id = $1",
    )
    .bind(model_id)
    .execute(&mut *tx)
    .await
    .map_err(|_| ApiError::internal("Failed to invalidate user model selections"))?;
    let result = sqlx::query("DELETE FROM model_presets WHERE id=$1 AND provider_config_id=$2")
        .bind(model_id)
        .bind(provider_id)
        .execute(&mut *tx)
        .await
        .map_err(|_| ApiError::internal("Failed to delete model entry"))?;
    if result.rows_affected() == 0 {
        return Err(ApiError::not_found("Model entry not found"));
    }
    write_provider_audit_in_tx(
        &mut tx,
        &admin,
        &headers,
        "model_entry.delete",
        "model_preset",
        model_id,
        &json!({
            "name": current.get::<String, _>("name"),
            "model_name": current.get::<String, _>("model_name"),
            "cleared_task_defaults": cleared_task_defaults,
        }),
    )
    .await?;
    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to delete model entry"))?;
    Ok(StatusCode::NO_CONTENT)
}
