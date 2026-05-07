use std::collections::HashMap;

use axum::{
    Json,
    extract::{Path, Query, State},
};
use chrono::{DateTime, Utc};
use serde::Deserialize;
use serde_json::Value;
use sqlx::{PgPool, Postgres, QueryBuilder, Row};
use uuid::Uuid;

use super::{error::ApiError, middleware::AuthUser};
use crate::{
    PromptVariableCatalogContracts, app::AppState, canonicalize_model_preset_type,
    prompt_variable_catalog_contracts, resolve_model_preset_request_filter,
};

#[derive(Debug, Deserialize, Default)]
pub struct PromptVariablesQuery {
    pub scope: Option<String>,
}

#[derive(Debug, Deserialize, Default)]
pub struct PromptTemplatesQuery {
    pub scope: Option<String>,
    pub character_id: Option<Uuid>,
}

#[derive(Debug, Deserialize, Default)]
pub struct PromptSchemesQuery {
    pub scope: Option<String>,
}

#[derive(Debug, Deserialize, Default)]
pub struct ModelPresetsQuery {
    pub preset_type: Option<String>,
}

#[derive(Debug, Deserialize, Default)]
pub struct SettingsModelsPath {
    pub task_type: String,
}

#[derive(Debug, Clone)]
struct PromptTemplateRow {
    id: Uuid,
    created_at: DateTime<Utc>,
    updated_at: DateTime<Utc>,
    user_id: Uuid,
    character_id: Option<Uuid>,
    name: String,
    scope: String,
    is_default: bool,
    model_preset_id: Option<Uuid>,
    temperature: f64,
    top_p: f64,
    max_tokens: i32,
    reasoning_effort: Option<String>,
    enable_thinking: bool,
}

#[derive(Debug, Clone)]
struct PromptSchemeRow {
    id: Uuid,
    created_at: DateTime<Utc>,
    updated_at: DateTime<Utc>,
    user_id: Uuid,
    name: String,
    scope: String,
    template_id: Option<Uuid>,
    model_preset_id: Option<Uuid>,
    temperature: f64,
    top_p: f64,
    max_tokens: i32,
    reasoning_effort: Option<String>,
    enable_thinking: bool,
    is_default: bool,
}

#[derive(Debug, Clone)]
struct ModelPresetRow {
    id: Uuid,
    created_at: DateTime<Utc>,
    updated_at: DateTime<Utc>,
    user_id: Option<Uuid>,
    name: String,
    provider: String,
    base_url: Option<String>,
    key_hint: Option<String>,
    model_name: String,
    preset_type: String,
    input_price_per_million: f64,
    cache_write_input_price_per_million: f64,
    cache_read_input_price_per_million: f64,
    output_price_per_million: f64,
    is_valid: bool,
}

#[derive(Debug, Clone)]
struct SettingsModelProfileRow {
    id: Uuid,
    created_at: DateTime<Utc>,
    updated_at: DateTime<Utc>,
    task_type: String,
    provider: String,
    model: String,
    config: Option<Value>,
}

#[derive(Debug, Clone)]
struct AdminModelTaskDefaultRow {
    task_type: String,
    model_preset_id: Uuid,
}

struct PromptBlockRow {
    id: Uuid,
    created_at: DateTime<Utc>,
    updated_at: DateTime<Utc>,
    template_id: Uuid,
    role: String,
    title: String,
    content: String,
    enabled: bool,
    order_no: i32,
}

#[derive(Debug, Clone)]
struct CharacterTemplateBindingRow {
    prompt_template_id: Option<Uuid>,
    diary_template_id: Option<Uuid>,
    moment_template_id: Option<Uuid>,
    chat_scheme_id: Option<Uuid>,
    diary_scheme_id: Option<Uuid>,
    moment_scheme_id: Option<Uuid>,
}

#[derive(Debug, serde::Serialize, PartialEq)]
pub struct PromptTemplateResponse {
    pub id: Uuid,
    pub created_at: DateTime<Utc>,
    pub updated_at: DateTime<Utc>,
    pub user_id: Uuid,
    pub character_id: Option<Uuid>,
    pub name: String,
    pub scope: String,
    pub is_default: bool,
    pub bound_character_count: i32,
    pub model_preset_id: Option<Uuid>,
    pub temperature: f64,
    pub top_p: f64,
    pub max_tokens: i32,
    pub reasoning_effort: Option<String>,
    pub enable_thinking: bool,
}

#[derive(Debug, serde::Serialize, PartialEq)]
pub struct PromptSchemeResponse {
    pub id: Uuid,
    pub created_at: DateTime<Utc>,
    pub updated_at: DateTime<Utc>,
    pub user_id: Uuid,
    pub name: String,
    pub scope: String,
    pub template_id: Option<Uuid>,
    pub model_preset_id: Option<Uuid>,
    pub temperature: f64,
    pub top_p: f64,
    pub max_tokens: i32,
    pub reasoning_effort: Option<String>,
    pub enable_thinking: bool,
    pub is_default: bool,
    pub bound_character_count: i32,
}

#[derive(Debug, serde::Serialize, PartialEq)]
pub struct ModelPresetResponse {
    pub id: Uuid,
    pub created_at: DateTime<Utc>,
    pub updated_at: DateTime<Utc>,
    pub name: String,
    pub provider: String,
    pub base_url: Option<String>,
    pub key_hint: Option<String>,
    pub model_name: String,
    pub preset_type: String,
    pub input_price_per_million: f64,
    pub cache_write_input_price_per_million: f64,
    pub cache_read_input_price_per_million: f64,
    pub output_price_per_million: f64,
    pub is_valid: bool,
    pub is_global: bool,
}

#[derive(Debug, serde::Serialize, PartialEq)]
pub struct SettingsModelResponse {
    pub id: Option<Uuid>,
    pub task_type: String,
    pub assignment_mode: String,
    pub provider: Option<String>,
    pub model: Option<String>,
    pub config: Option<Value>,
    pub effective_preset_id: Option<Uuid>,
    pub effective_preset_name: Option<String>,
    pub admin_preset_id: Option<Uuid>,
    pub admin_preset_name: Option<String>,
    pub is_admin_default_configured: bool,
    pub is_legacy_custom_config: bool,
    pub created_at: Option<DateTime<Utc>>,
    pub updated_at: Option<DateTime<Utc>>,
    pub warning: Option<String>,
}

#[derive(Debug, serde::Serialize, PartialEq, Eq)]
pub struct PromptBlockResponse {
    pub id: Uuid,
    pub created_at: DateTime<Utc>,
    pub updated_at: DateTime<Utc>,
    pub template_id: Uuid,
    pub role: String,
    pub title: String,
    pub content: String,
    pub enabled: bool,
    pub order_no: i32,
}

#[derive(Debug, serde::Serialize, PartialEq)]
pub struct PromptTemplateDetailResponse {
    #[serde(flatten)]
    pub template: PromptTemplateResponse,
    pub blocks: Vec<PromptBlockResponse>,
}

fn db_pool(state: &AppState) -> Result<&PgPool, ApiError> {
    state
        .db_pool
        .as_ref()
        .ok_or_else(|| ApiError::internal("database pool not configured"))
}

fn template_row_from_pg(row: sqlx::postgres::PgRow) -> PromptTemplateRow {
    PromptTemplateRow {
        id: row.get("id"),
        created_at: row.get("created_at"),
        updated_at: row.get("updated_at"),
        user_id: row.get("user_id"),
        character_id: row.get("character_id"),
        name: row.get("name"),
        scope: row.get("scope"),
        is_default: row.get("is_default"),
        model_preset_id: row.get("model_preset_id"),
        temperature: row.get("temperature"),
        top_p: row.get("top_p"),
        max_tokens: row.get("max_tokens"),
        reasoning_effort: row.get("reasoning_effort"),
        enable_thinking: row.get("enable_thinking"),
    }
}

fn scheme_row_from_pg(row: sqlx::postgres::PgRow) -> PromptSchemeRow {
    PromptSchemeRow {
        id: row.get("id"),
        created_at: row.get("created_at"),
        updated_at: row.get("updated_at"),
        user_id: row.get("user_id"),
        name: row.get("name"),
        scope: row.get("scope"),
        template_id: row.get("template_id"),
        model_preset_id: row.get("model_preset_id"),
        temperature: row.get("temperature"),
        top_p: row.get("top_p"),
        max_tokens: row.get("max_tokens"),
        reasoning_effort: row.get("reasoning_effort"),
        enable_thinking: row.get("enable_thinking"),
        is_default: row.get("is_default"),
    }
}

fn model_preset_row_from_pg(row: sqlx::postgres::PgRow) -> ModelPresetRow {
    ModelPresetRow {
        id: row.get("id"),
        created_at: row.get("created_at"),
        updated_at: row.get("updated_at"),
        user_id: row.get("user_id"),
        name: row.get("name"),
        provider: row.get("provider"),
        base_url: row.get("base_url"),
        key_hint: row.get("key_hint"),
        model_name: row.get("model_name"),
        preset_type: row.get("preset_type"),
        input_price_per_million: row.get("input_price_per_million"),
        cache_write_input_price_per_million: row.get("cache_write_input_price_per_million"),
        cache_read_input_price_per_million: row.get("cache_read_input_price_per_million"),
        output_price_per_million: row.get("output_price_per_million"),
        is_valid: row.get("is_valid"),
    }
}

fn settings_model_profile_row_from_pg(row: sqlx::postgres::PgRow) -> SettingsModelProfileRow {
    SettingsModelProfileRow {
        id: row.get("id"),
        created_at: row.get("created_at"),
        updated_at: row.get("updated_at"),
        task_type: row.get("task_type"),
        provider: row.get("provider"),
        model: row.get("model"),
        config: row.get("config"),
    }
}

fn admin_model_task_default_row_from_pg(row: sqlx::postgres::PgRow) -> AdminModelTaskDefaultRow {
    AdminModelTaskDefaultRow {
        task_type: row.get("task_type"),
        model_preset_id: row.get("model_preset_id"),
    }
}

fn block_row_from_pg(row: sqlx::postgres::PgRow) -> PromptBlockRow {
    PromptBlockRow {
        id: row.get("id"),
        created_at: row.get("created_at"),
        updated_at: row.get("updated_at"),
        template_id: row.get("template_id"),
        role: row.get("role"),
        title: row.get("title"),
        content: row.get("content"),
        enabled: row.get("enabled"),
        order_no: row.get("order_no"),
    }
}

fn response_from_template(
    row: PromptTemplateRow,
    binding_counts: &HashMap<Uuid, i32>,
) -> PromptTemplateResponse {
    PromptTemplateResponse {
        id: row.id,
        created_at: row.created_at,
        updated_at: row.updated_at,
        user_id: row.user_id,
        character_id: row.character_id,
        name: row.name,
        scope: row.scope,
        is_default: row.is_default,
        bound_character_count: binding_counts.get(&row.id).copied().unwrap_or(0),
        model_preset_id: row.model_preset_id,
        temperature: row.temperature,
        top_p: row.top_p,
        max_tokens: row.max_tokens,
        reasoning_effort: row.reasoning_effort,
        enable_thinking: row.enable_thinking,
    }
}

fn response_from_scheme(
    row: PromptSchemeRow,
    binding_counts: &HashMap<Uuid, i32>,
) -> PromptSchemeResponse {
    PromptSchemeResponse {
        id: row.id,
        created_at: row.created_at,
        updated_at: row.updated_at,
        user_id: row.user_id,
        name: row.name,
        scope: row.scope,
        template_id: row.template_id,
        model_preset_id: row.model_preset_id,
        temperature: row.temperature,
        top_p: row.top_p,
        max_tokens: row.max_tokens,
        reasoning_effort: row.reasoning_effort,
        enable_thinking: row.enable_thinking,
        is_default: row.is_default,
        bound_character_count: binding_counts.get(&row.id).copied().unwrap_or(0),
    }
}

fn response_from_model_preset(row: ModelPresetRow) -> ModelPresetResponse {
    let preset_type = canonicalize_model_preset_type(
        Some(row.preset_type.as_str()),
        &row.provider,
        &row.model_name,
    );

    ModelPresetResponse {
        id: row.id,
        created_at: row.created_at,
        updated_at: row.updated_at,
        name: row.name,
        provider: row.provider,
        base_url: row.base_url,
        key_hint: row.key_hint,
        model_name: row.model_name,
        preset_type,
        input_price_per_million: row.input_price_per_million,
        cache_write_input_price_per_million: row.cache_write_input_price_per_million,
        cache_read_input_price_per_million: row.cache_read_input_price_per_million,
        output_price_per_million: row.output_price_per_million,
        is_valid: row.is_valid,
        is_global: row.user_id.is_none(),
    }
}

const SETTINGS_MODEL_TASK_TYPES: [&str; 7] = [
    "main_chat",
    "embedding",
    "memory_query",
    "memory_rerank",
    "image_generation",
    "vision",
    "table_fill",
];

fn model_preset_id_from_config(config: &Option<Value>) -> Option<Uuid> {
    config
        .as_ref()?
        .get("model_preset_id")?
        .as_str()
        .and_then(|value| Uuid::parse_str(value).ok())
}

fn response_from_settings_model(
    task_type: &str,
    profile: Option<&SettingsModelProfileRow>,
    admin_default: Option<&AdminModelTaskDefaultRow>,
    presets_by_id: &HashMap<Uuid, ModelPresetRow>,
) -> SettingsModelResponse {
    let admin_preset =
        admin_default.and_then(|default| presets_by_id.get(&default.model_preset_id));
    if let Some(profile) = profile {
        let profile_preset = model_preset_id_from_config(&profile.config)
            .and_then(|preset_id| presets_by_id.get(&preset_id));
        return SettingsModelResponse {
            id: Some(profile.id),
            task_type: task_type.to_string(),
            assignment_mode: "custom".to_string(),
            provider: Some(
                profile_preset
                    .map(|preset| preset.provider.clone())
                    .unwrap_or_else(|| profile.provider.clone()),
            ),
            model: Some(
                profile_preset
                    .map(|preset| preset.model_name.clone())
                    .unwrap_or_else(|| profile.model.clone()),
            ),
            config: profile.config.clone(),
            effective_preset_id: profile_preset.map(|preset| preset.id),
            effective_preset_name: profile_preset.map(|preset| preset.name.clone()),
            admin_preset_id: admin_preset.map(|preset| preset.id),
            admin_preset_name: admin_preset.map(|preset| preset.name.clone()),
            is_admin_default_configured: admin_preset.is_some(),
            is_legacy_custom_config: profile_preset.is_none(),
            created_at: Some(profile.created_at),
            updated_at: Some(profile.updated_at),
            warning: None,
        };
    }

    SettingsModelResponse {
        id: None,
        task_type: task_type.to_string(),
        assignment_mode: "follow_admin".to_string(),
        provider: admin_preset.map(|preset| preset.provider.clone()),
        model: admin_preset.map(|preset| preset.model_name.clone()),
        config: None,
        effective_preset_id: admin_preset.map(|preset| preset.id),
        effective_preset_name: admin_preset.map(|preset| preset.name.clone()),
        admin_preset_id: admin_preset.map(|preset| preset.id),
        admin_preset_name: admin_preset.map(|preset| preset.name.clone()),
        is_admin_default_configured: admin_preset.is_some(),
        is_legacy_custom_config: false,
        created_at: None,
        updated_at: None,
        warning: None,
    }
}

fn invalid_task_type_error() -> ApiError {
    ApiError::bad_request(format!(
        "Invalid task_type. Must be one of: {}",
        SETTINGS_MODEL_TASK_TYPES.join(", ")
    ))
}

fn response_from_block(row: PromptBlockRow) -> PromptBlockResponse {
    PromptBlockResponse {
        id: row.id,
        created_at: row.created_at,
        updated_at: row.updated_at,
        template_id: row.template_id,
        role: row.role,
        title: row.title,
        content: row.content,
        enabled: row.enabled,
        order_no: row.order_no,
    }
}

fn count_template_bindings_from_rows(
    scheme_to_template: &HashMap<Uuid, Uuid>,
    rows: &[CharacterTemplateBindingRow],
) -> HashMap<Uuid, i32> {
    let mut counts = HashMap::new();
    for row in rows {
        let legacy_templates = [
            row.prompt_template_id,
            row.diary_template_id,
            row.moment_template_id,
        ];
        let scheme_ids = [
            row.chat_scheme_id,
            row.diary_scheme_id,
            row.moment_scheme_id,
        ];

        for idx in 0..3 {
            if let Some(scheme_id) = scheme_ids[idx] {
                if let Some(template_id) = scheme_to_template.get(&scheme_id).copied() {
                    *counts.entry(template_id).or_insert(0) += 1;
                }
                continue;
            }
            if let Some(template_id) = legacy_templates[idx] {
                *counts.entry(template_id).or_insert(0) += 1;
            }
        }
    }
    counts
}

fn count_scheme_bindings_from_rows(rows: &[CharacterTemplateBindingRow]) -> HashMap<Uuid, i32> {
    let mut counts = HashMap::new();
    for row in rows {
        for scheme_id in [
            row.chat_scheme_id,
            row.diary_scheme_id,
            row.moment_scheme_id,
        ]
        .into_iter()
        .flatten()
        {
            *counts.entry(scheme_id).or_insert(0) += 1;
        }
    }
    counts
}

async fn count_template_bindings(
    pool: &PgPool,
    user_id: Uuid,
) -> Result<HashMap<Uuid, i32>, ApiError> {
    let scheme_rows = sqlx::query("SELECT id, template_id FROM prompt_schemes WHERE user_id = $1")
        .bind(user_id)
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to count prompt template bindings"))?;
    let scheme_to_template: HashMap<Uuid, Uuid> = scheme_rows
        .into_iter()
        .filter_map(|row| {
            let scheme_id: Uuid = row.get("id");
            let template_id: Option<Uuid> = row.get("template_id");
            template_id.map(|template_id| (scheme_id, template_id))
        })
        .collect();

    let character_rows = sqlx::query(
        "SELECT prompt_template_id, diary_template_id, moment_template_id, \
         chat_scheme_id, diary_scheme_id, moment_scheme_id \
         FROM ai_characters WHERE user_id = $1",
    )
    .bind(user_id)
    .fetch_all(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to count prompt template bindings"))?;
    let bindings: Vec<CharacterTemplateBindingRow> = character_rows
        .into_iter()
        .map(|row| CharacterTemplateBindingRow {
            prompt_template_id: row.get("prompt_template_id"),
            diary_template_id: row.get("diary_template_id"),
            moment_template_id: row.get("moment_template_id"),
            chat_scheme_id: row.get("chat_scheme_id"),
            diary_scheme_id: row.get("diary_scheme_id"),
            moment_scheme_id: row.get("moment_scheme_id"),
        })
        .collect();

    Ok(count_template_bindings_from_rows(
        &scheme_to_template,
        &bindings,
    ))
}

async fn count_scheme_bindings(
    pool: &PgPool,
    user_id: Uuid,
) -> Result<HashMap<Uuid, i32>, ApiError> {
    let character_rows = sqlx::query(
        "SELECT prompt_template_id, diary_template_id, moment_template_id, \
         chat_scheme_id, diary_scheme_id, moment_scheme_id \
         FROM ai_characters WHERE user_id = $1",
    )
    .bind(user_id)
    .fetch_all(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to count prompt scheme bindings"))?;
    let bindings: Vec<CharacterTemplateBindingRow> = character_rows
        .into_iter()
        .map(|row| CharacterTemplateBindingRow {
            prompt_template_id: row.get("prompt_template_id"),
            diary_template_id: row.get("diary_template_id"),
            moment_template_id: row.get("moment_template_id"),
            chat_scheme_id: row.get("chat_scheme_id"),
            diary_scheme_id: row.get("diary_scheme_id"),
            moment_scheme_id: row.get("moment_scheme_id"),
        })
        .collect();

    Ok(count_scheme_bindings_from_rows(&bindings))
}

async fn load_settings_model_context(
    pool: &PgPool,
    user_id: Uuid,
) -> Result<
    (
        HashMap<String, SettingsModelProfileRow>,
        HashMap<String, AdminModelTaskDefaultRow>,
        HashMap<Uuid, ModelPresetRow>,
    ),
    ApiError,
> {
    let profile_rows = sqlx::query(
        "SELECT id, created_at, updated_at, task_type, provider, model, config \
         FROM user_model_profiles WHERE user_id = $1",
    )
    .bind(user_id)
    .fetch_all(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load settings model profiles"))?;
    let profiles_by_task: HashMap<String, SettingsModelProfileRow> = profile_rows
        .into_iter()
        .map(settings_model_profile_row_from_pg)
        .map(|row| (row.task_type.clone(), row))
        .collect();

    let default_rows =
        sqlx::query("SELECT task_type, model_preset_id FROM admin_model_task_defaults")
            .fetch_all(pool)
            .await
            .map_err(|_| ApiError::internal("Failed to load admin model defaults"))?;
    let defaults_by_task: HashMap<String, AdminModelTaskDefaultRow> = default_rows
        .into_iter()
        .map(admin_model_task_default_row_from_pg)
        .map(|row| (row.task_type.clone(), row))
        .collect();

    let preset_rows = sqlx::query(
        "SELECT id, created_at, updated_at, user_id, name, provider, base_url, key_hint, \
         model_name, preset_type, input_price_per_million, cache_write_input_price_per_million, \
         cache_read_input_price_per_million, output_price_per_million, is_valid \
         FROM model_presets WHERE user_id IS NULL OR user_id = $1",
    )
    .bind(user_id)
    .fetch_all(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load settings model presets"))?;
    let presets_by_id: HashMap<Uuid, ModelPresetRow> = preset_rows
        .into_iter()
        .map(model_preset_row_from_pg)
        .map(|row| (row.id, row))
        .collect();

    Ok((profiles_by_task, defaults_by_task, presets_by_id))
}

pub async fn list_variables(
    Query(query): Query<PromptVariablesQuery>,
    _user: AuthUser,
) -> Json<PromptVariableCatalogContracts> {
    // Python accepts `scope` for backwards compatibility but returns the unified
    // catalog for every scope. Keep the same no-op behavior in this unmounted
    // prep handler so it can be route-mounted only after owner-transfer gates.
    let _ = query.scope;
    Json(prompt_variable_catalog_contracts())
}

pub async fn list_templates(
    State(state): State<AppState>,
    user: AuthUser,
    Query(query): Query<PromptTemplatesQuery>,
) -> Result<Json<Vec<PromptTemplateResponse>>, ApiError> {
    let pool = db_pool(&state)?;
    let binding_counts = count_template_bindings(pool, user.id).await?;
    let mut builder: QueryBuilder<'_, Postgres> = QueryBuilder::new(
        "SELECT id, created_at, updated_at, user_id, character_id, name, scope, is_default, \
         model_preset_id, temperature, top_p, max_tokens, reasoning_effort, enable_thinking \
         FROM prompt_templates WHERE user_id = ",
    );
    builder.push_bind(user.id);
    if let Some(scope) = query.scope.filter(|value| !value.is_empty()) {
        builder.push(" AND scope = ").push_bind(scope);
    }
    if let Some(character_id) = query.character_id {
        builder.push(" AND character_id = ").push_bind(character_id);
    }
    builder.push(" ORDER BY created_at");

    let rows = builder
        .build()
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to list prompt templates"))?;
    Ok(Json(
        rows.into_iter()
            .map(template_row_from_pg)
            .map(|row| response_from_template(row, &binding_counts))
            .collect(),
    ))
}

pub async fn get_template(
    Path(template_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<PromptTemplateDetailResponse>, ApiError> {
    let pool = db_pool(&state)?;
    let row = sqlx::query(
        "SELECT id, created_at, updated_at, user_id, character_id, name, scope, is_default, \
         model_preset_id, temperature, top_p, max_tokens, reasoning_effort, enable_thinking \
         FROM prompt_templates WHERE id = $1 AND user_id = $2 LIMIT 1",
    )
    .bind(template_id)
    .bind(user.id)
    .fetch_optional(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load prompt template"))?
    .ok_or_else(|| ApiError::not_found("Template not found"))?;
    let block_rows = sqlx::query(
        "SELECT id, created_at, updated_at, template_id, role, title, content, enabled, order_no \
         FROM prompt_blocks WHERE template_id = $1 ORDER BY order_no",
    )
    .bind(template_id)
    .fetch_all(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load prompt blocks"))?;
    let binding_counts = count_template_bindings(pool, user.id).await?;

    Ok(Json(PromptTemplateDetailResponse {
        template: response_from_template(template_row_from_pg(row), &binding_counts),
        blocks: block_rows
            .into_iter()
            .map(block_row_from_pg)
            .map(response_from_block)
            .collect(),
    }))
}

pub async fn list_schemes(
    State(state): State<AppState>,
    user: AuthUser,
    Query(query): Query<PromptSchemesQuery>,
) -> Result<Json<Vec<PromptSchemeResponse>>, ApiError> {
    let pool = db_pool(&state)?;
    let binding_counts = count_scheme_bindings(pool, user.id).await?;
    let mut builder: QueryBuilder<'_, Postgres> = QueryBuilder::new(
        "SELECT id, created_at, updated_at, user_id, name, scope, template_id, model_preset_id, \
         temperature, top_p, max_tokens, reasoning_effort, enable_thinking, is_default \
         FROM prompt_schemes WHERE user_id = ",
    );
    builder.push_bind(user.id);
    if let Some(scope) = query.scope.filter(|value| !value.is_empty()) {
        builder.push(" AND scope = ").push_bind(scope);
    }
    builder.push(" ORDER BY created_at");

    let rows = builder
        .build()
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to list prompt schemes"))?;
    Ok(Json(
        rows.into_iter()
            .map(scheme_row_from_pg)
            .map(|row| response_from_scheme(row, &binding_counts))
            .collect(),
    ))
}

pub async fn get_scheme(
    Path(scheme_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<PromptSchemeResponse>, ApiError> {
    let pool = db_pool(&state)?;
    let row = sqlx::query(
        "SELECT id, created_at, updated_at, user_id, name, scope, template_id, model_preset_id, \
         temperature, top_p, max_tokens, reasoning_effort, enable_thinking, is_default \
         FROM prompt_schemes WHERE id = $1 AND user_id = $2 LIMIT 1",
    )
    .bind(scheme_id)
    .bind(user.id)
    .fetch_optional(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load prompt scheme"))?
    .ok_or_else(|| ApiError::not_found("Prompt Scheme not found"))?;
    let binding_counts = count_scheme_bindings(pool, user.id).await?;

    Ok(Json(response_from_scheme(
        scheme_row_from_pg(row),
        &binding_counts,
    )))
}

pub async fn list_model_presets(
    State(state): State<AppState>,
    user: AuthUser,
    Query(query): Query<ModelPresetsQuery>,
) -> Result<Json<Vec<ModelPresetResponse>>, ApiError> {
    let canonical_filter = query
        .preset_type
        .filter(|value| !value.is_empty())
        .map(|preset_type| resolve_model_preset_request_filter(&preset_type))
        .transpose()
        .map_err(ApiError::bad_request)?;
    let pool = db_pool(&state)?;
    let mut builder: QueryBuilder<'_, Postgres> = QueryBuilder::new(
        "SELECT id, created_at, updated_at, user_id, name, provider, base_url, key_hint, \
         model_name, preset_type, input_price_per_million, cache_write_input_price_per_million, \
         cache_read_input_price_per_million, output_price_per_million, is_valid \
         FROM model_presets WHERE (user_id IS NULL OR user_id = ",
    );
    builder.push_bind(user.id);
    builder.push(") ORDER BY created_at");

    let rows = builder
        .build()
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to list model presets"))?;

    Ok(Json(
        rows.into_iter()
            .map(model_preset_row_from_pg)
            .map(response_from_model_preset)
            .filter(|row| match canonical_filter.as_ref() {
                Some(preset_type) => row.preset_type == *preset_type,
                None => true,
            })
            .collect(),
    ))
}

pub async fn get_model_preset(
    Path(preset_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<ModelPresetResponse>, ApiError> {
    let pool = db_pool(&state)?;
    let row = sqlx::query(
        "SELECT id, created_at, updated_at, user_id, name, provider, base_url, key_hint, \
         model_name, preset_type, input_price_per_million, cache_write_input_price_per_million, \
         cache_read_input_price_per_million, output_price_per_million, is_valid \
         FROM model_presets WHERE id = $1 AND (user_id IS NULL OR user_id = $2) LIMIT 1",
    )
    .bind(preset_id)
    .bind(user.id)
    .fetch_optional(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load model preset"))?
    .ok_or_else(|| ApiError::not_found("Model Preset not found"))?;

    Ok(Json(response_from_model_preset(model_preset_row_from_pg(
        row,
    ))))
}

pub async fn list_settings_models(
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Vec<SettingsModelResponse>>, ApiError> {
    let pool = db_pool(&state)?;
    let (profiles_by_task, defaults_by_task, presets_by_id) =
        load_settings_model_context(pool, user.id).await?;

    Ok(Json(
        SETTINGS_MODEL_TASK_TYPES
            .iter()
            .map(|task_type| {
                response_from_settings_model(
                    task_type,
                    profiles_by_task.get(*task_type),
                    defaults_by_task.get(*task_type),
                    &presets_by_id,
                )
            })
            .collect(),
    ))
}

pub async fn get_settings_model(
    Path(path): Path<SettingsModelsPath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<SettingsModelResponse>, ApiError> {
    if !SETTINGS_MODEL_TASK_TYPES.contains(&path.task_type.as_str()) {
        return Err(invalid_task_type_error());
    }

    let pool = db_pool(&state)?;
    let (profiles_by_task, defaults_by_task, presets_by_id) =
        load_settings_model_context(pool, user.id).await?;

    Ok(Json(response_from_settings_model(
        &path.task_type,
        profiles_by_task.get(&path.task_type),
        defaults_by_task.get(&path.task_type),
        &presets_by_id,
    )))
}

#[cfg(test)]
mod tests {
    use std::collections::HashMap;

    use axum::{Json, extract::Query};
    use chrono::{DateTime, Utc};
    use uuid::Uuid;

    use super::{
        AdminModelTaskDefaultRow, CharacterTemplateBindingRow, ModelPresetRow, ModelPresetsQuery,
        PromptBlockRow, PromptSchemeRow, PromptSchemesQuery, PromptTemplateRow,
        PromptTemplatesQuery, PromptVariablesQuery, SettingsModelProfileRow,
        count_scheme_bindings_from_rows, count_template_bindings_from_rows, list_model_presets,
        list_schemes, list_settings_models, list_templates, list_variables, response_from_block,
        response_from_model_preset, response_from_scheme, response_from_settings_model,
        response_from_template,
    };
    use crate::{
        app::AppState, prompt_variable_catalog_contracts, public_api::middleware::AuthUser,
    };
    use blackbox_runtime_kernel::RuntimeMode;

    fn sample_user() -> AuthUser {
        AuthUser {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000003011").expect("uuid should parse"),
            email: "prompts@example.com".to_string(),
            username: "prompts".to_string(),
            timezone: "Asia/Shanghai".to_string(),
            display_settings: serde_json::json!({}),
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

    fn template_row() -> PromptTemplateRow {
        PromptTemplateRow {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000000020").expect("uuid should parse"),
            created_at: ts("2026-01-01T00:00:00Z"),
            updated_at: ts("2026-01-01T00:00:00Z"),
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000001")
                .expect("uuid should parse"),
            character_id: None,
            name: "Test Template".to_string(),
            scope: "chat".to_string(),
            is_default: false,
            model_preset_id: Some(
                Uuid::parse_str("00000000-0000-0000-0000-000000000081").expect("uuid should parse"),
            ),
            temperature: 0.7,
            top_p: 1.0,
            max_tokens: 4096,
            reasoning_effort: Some("medium".to_string()),
            enable_thinking: false,
        }
    }

    fn block_row() -> PromptBlockRow {
        PromptBlockRow {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000000021").expect("uuid should parse"),
            created_at: ts("2026-01-01T00:00:00Z"),
            updated_at: ts("2026-01-01T00:00:00Z"),
            template_id: Uuid::parse_str("00000000-0000-0000-0000-000000000020")
                .expect("uuid should parse"),
            role: "system".to_string(),
            title: "Persona".to_string(),
            content: "You are a helpful assistant.".to_string(),
            enabled: true,
            order_no: 0,
        }
    }

    fn scheme_row() -> PromptSchemeRow {
        PromptSchemeRow {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000000061").expect("uuid should parse"),
            created_at: ts("2026-01-01T00:00:00Z"),
            updated_at: ts("2026-01-01T00:00:00Z"),
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000001")
                .expect("uuid should parse"),
            name: "Chat Scheme".to_string(),
            scope: "chat".to_string(),
            template_id: Some(
                Uuid::parse_str("00000000-0000-0000-0000-000000000020").expect("uuid should parse"),
            ),
            model_preset_id: Some(
                Uuid::parse_str("00000000-0000-0000-0000-000000000081").expect("uuid should parse"),
            ),
            temperature: 0.8,
            top_p: 0.9,
            max_tokens: 2048,
            reasoning_effort: Some("medium".to_string()),
            enable_thinking: true,
            is_default: false,
        }
    }

    fn model_preset_row(user_id: Option<Uuid>, preset_type: &str) -> ModelPresetRow {
        ModelPresetRow {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000000081").expect("uuid should parse"),
            created_at: ts("2026-02-02T00:00:00Z"),
            updated_at: ts("2026-02-02T00:00:00Z"),
            user_id,
            name: "My Preset".to_string(),
            provider: "novelai".to_string(),
            base_url: None,
            key_hint: Some("nk-a...4567".to_string()),
            model_name: "nai-diffusion-4-5-full".to_string(),
            preset_type: preset_type.to_string(),
            input_price_per_million: 0.0,
            cache_write_input_price_per_million: 0.0,
            cache_read_input_price_per_million: 0.0,
            output_price_per_million: 0.0,
            is_valid: true,
        }
    }

    fn settings_profile_row(preset_id: Uuid) -> SettingsModelProfileRow {
        SettingsModelProfileRow {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000000040").expect("uuid should parse"),
            created_at: ts("2026-01-01T00:00:00Z"),
            updated_at: ts("2026-01-01T00:00:00Z"),
            task_type: "embedding".to_string(),
            provider: "legacy-provider".to_string(),
            model: "legacy-model".to_string(),
            config: Some(serde_json::json!({"model_preset_id": preset_id.to_string()})),
        }
    }

    fn admin_default_row(preset_id: Uuid) -> AdminModelTaskDefaultRow {
        AdminModelTaskDefaultRow {
            task_type: "embedding".to_string(),
            model_preset_id: preset_id,
        }
    }

    #[tokio::test]
    async fn prompt_variables_public_handler_prep_returns_shared_catalog() {
        let Json(response) =
            list_variables(Query(PromptVariablesQuery::default()), sample_user()).await;

        assert_eq!(response, prompt_variable_catalog_contracts());
        assert_eq!(response.namespaces[0].namespace, "system");
        assert_eq!(
            response.namespaces[4].variables[0].full_key,
            "chat.recent_messages"
        );
    }

    #[tokio::test]
    async fn prompt_variables_public_handler_prep_ignores_legacy_scope_like_python() {
        let Json(response) = list_variables(
            Query(PromptVariablesQuery {
                scope: Some("chat".to_string()),
            }),
            sample_user(),
        )
        .await;

        assert_eq!(response, prompt_variable_catalog_contracts());
        assert!(
            response
                .namespaces
                .iter()
                .flat_map(|namespace| &namespace.variables)
                .all(|variable| variable.scopes == ["chat", "diary", "moment"])
        );
    }

    #[test]
    fn prompt_template_public_handler_prep_matches_read_contract_shape() {
        let mut counts = HashMap::new();
        counts.insert(template_row().id, 2);
        let template = response_from_template(template_row(), &counts);
        let block = response_from_block(block_row());

        assert_eq!(template.name, "Test Template");
        assert_eq!(template.bound_character_count, 2);
        assert_eq!(
            template.model_preset_id.unwrap().to_string(),
            "00000000-0000-0000-0000-000000000081"
        );
        assert_eq!(block.role, "system");
        assert_eq!(block.order_no, 0);
    }

    #[test]
    fn prompt_template_public_handler_prep_counts_scheme_first_then_legacy_bindings() {
        let chat_template =
            Uuid::parse_str("00000000-0000-0000-0000-000000000020").expect("uuid should parse");
        let diary_template =
            Uuid::parse_str("00000000-0000-0000-0000-000000000022").expect("uuid should parse");
        let chat_scheme =
            Uuid::parse_str("00000000-0000-0000-0000-000000000061").expect("uuid should parse");
        let mut scheme_map = HashMap::new();
        scheme_map.insert(chat_scheme, chat_template);
        let rows = vec![CharacterTemplateBindingRow {
            prompt_template_id: Some(diary_template),
            diary_template_id: Some(diary_template),
            moment_template_id: None,
            chat_scheme_id: Some(chat_scheme),
            diary_scheme_id: None,
            moment_scheme_id: None,
        }];

        let counts = count_template_bindings_from_rows(&scheme_map, &rows);

        assert_eq!(counts.get(&chat_template), Some(&1));
        assert_eq!(counts.get(&diary_template), Some(&1));
    }

    #[test]
    fn prompt_template_public_handler_prep_does_not_fallback_when_scheme_mapping_missing() {
        let legacy_template =
            Uuid::parse_str("00000000-0000-0000-0000-000000000022").expect("uuid should parse");
        let missing_scheme =
            Uuid::parse_str("00000000-0000-0000-0000-000000000062").expect("uuid should parse");
        let rows = vec![CharacterTemplateBindingRow {
            prompt_template_id: Some(legacy_template),
            diary_template_id: None,
            moment_template_id: None,
            chat_scheme_id: Some(missing_scheme),
            diary_scheme_id: None,
            moment_scheme_id: None,
        }];

        let counts = count_template_bindings_from_rows(&HashMap::new(), &rows);

        assert_eq!(counts.get(&legacy_template), None);
    }

    #[test]
    fn prompt_scheme_public_handler_prep_matches_read_contract_shape() {
        let mut counts = HashMap::new();
        counts.insert(scheme_row().id, 3);
        let scheme = response_from_scheme(scheme_row(), &counts);

        assert_eq!(scheme.name, "Chat Scheme");
        assert_eq!(scheme.scope, "chat");
        assert_eq!(scheme.bound_character_count, 3);
        assert_eq!(scheme.max_tokens, 2048);
        assert!(scheme.enable_thinking);
        assert_eq!(
            scheme.template_id.unwrap().to_string(),
            "00000000-0000-0000-0000-000000000020"
        );
    }

    #[test]
    fn prompt_scheme_public_handler_prep_counts_scheme_bindings_by_scope_columns() {
        let chat_scheme =
            Uuid::parse_str("00000000-0000-0000-0000-000000000061").expect("uuid should parse");
        let diary_scheme =
            Uuid::parse_str("00000000-0000-0000-0000-000000000062").expect("uuid should parse");
        let rows = vec![
            CharacterTemplateBindingRow {
                prompt_template_id: None,
                diary_template_id: None,
                moment_template_id: None,
                chat_scheme_id: Some(chat_scheme),
                diary_scheme_id: Some(diary_scheme),
                moment_scheme_id: None,
            },
            CharacterTemplateBindingRow {
                prompt_template_id: None,
                diary_template_id: None,
                moment_template_id: None,
                chat_scheme_id: Some(chat_scheme),
                diary_scheme_id: None,
                moment_scheme_id: None,
            },
        ];

        let counts = count_scheme_bindings_from_rows(&rows);

        assert_eq!(counts.get(&chat_scheme), Some(&2));
        assert_eq!(counts.get(&diary_scheme), Some(&1));
    }

    #[test]
    fn model_preset_public_handler_prep_matches_read_contract_shape() {
        let response = response_from_model_preset(model_preset_row(None, "image"));

        assert_eq!(response.name, "My Preset");
        assert_eq!(response.provider, "novelai");
        assert_eq!(response.preset_type, "image_generation");
        assert!(response.is_global);
        assert_eq!(response.key_hint.as_deref(), Some("nk-a...4567"));
    }

    #[test]
    fn model_preset_public_handler_prep_marks_user_owned_rows_non_global() {
        let user_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000001").expect("uuid should parse");
        let response = response_from_model_preset(model_preset_row(Some(user_id), "embedding"));

        assert_eq!(response.preset_type, "embedding");
        assert!(!response.is_global);
    }

    #[test]
    fn settings_model_public_handler_prep_matches_follow_admin_shape() {
        let preset = model_preset_row(None, "embedding");
        let mut presets = HashMap::new();
        presets.insert(preset.id, preset.clone());
        let admin_default = admin_default_row(preset.id);

        let response =
            response_from_settings_model("embedding", None, Some(&admin_default), &presets);

        assert_eq!(response.assignment_mode, "follow_admin");
        assert_eq!(response.provider.as_deref(), Some("novelai"));
        assert_eq!(response.effective_preset_id, Some(preset.id));
        assert!(response.is_admin_default_configured);
        assert!(!response.is_legacy_custom_config);
    }

    #[test]
    fn settings_model_public_handler_prep_matches_custom_preset_shape() {
        let preset = model_preset_row(None, "embedding");
        let profile = settings_profile_row(preset.id);
        let mut presets = HashMap::new();
        presets.insert(preset.id, preset.clone());
        let admin_default = admin_default_row(preset.id);

        let response = response_from_settings_model(
            "embedding",
            Some(&profile),
            Some(&admin_default),
            &presets,
        );

        assert_eq!(response.assignment_mode, "custom");
        assert_eq!(response.provider.as_deref(), Some("novelai"));
        assert_eq!(response.model.as_deref(), Some("nai-diffusion-4-5-full"));
        assert_eq!(response.effective_preset_name.as_deref(), Some("My Preset"));
        assert!(!response.is_legacy_custom_config);
    }

    #[tokio::test]
    async fn prompt_templates_valid_request_reaches_db_pool_boundary() {
        let err = list_templates(
            axum::extract::State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
            Query(PromptTemplatesQuery {
                scope: Some("chat".to_string()),
                character_id: None,
            }),
        )
        .await
        .expect_err("valid request should reach db pool boundary while handler remains unmounted");

        assert_eq!(err.status, axum::http::StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn prompt_schemes_valid_request_reaches_db_pool_boundary() {
        let err = list_schemes(
            axum::extract::State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
            Query(PromptSchemesQuery {
                scope: Some("chat".to_string()),
            }),
        )
        .await
        .expect_err("valid request should reach db pool boundary while handler remains unmounted");

        assert_eq!(err.status, axum::http::StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn model_presets_valid_request_reaches_db_pool_boundary() {
        let err = list_model_presets(
            axum::extract::State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
            Query(ModelPresetsQuery {
                preset_type: Some("image".to_string()),
            }),
        )
        .await
        .expect_err("valid request should reach db pool boundary while handler remains unmounted");

        assert_eq!(err.status, axum::http::StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn settings_models_valid_request_reaches_db_pool_boundary() {
        let err = list_settings_models(
            axum::extract::State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("valid request should reach db pool boundary while handler remains unmounted");

        assert_eq!(err.status, axum::http::StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }
}
