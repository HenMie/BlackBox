use std::collections::{HashMap, HashSet};

use axum::{
    Json,
    extract::{Path, Query, State},
};
use blackbox_auth::{decrypt_api_key, encrypt_api_key, key_hint};
use blackbox_provider_gateway::validate_provider_api_key;
use chrono::{DateTime, NaiveDate, Utc};
use serde::{Deserialize, Deserializer};
use serde_json::Value;
use sqlx::{PgPool, Postgres, QueryBuilder, Row};
use uuid::Uuid;

use super::{
    characters::CharacterResponse,
    error::{ApiError, ErrorBody},
    middleware::AuthUser,
};
use crate::{
    PromptVariableCatalogContracts, app::AppState, expected_preset_type_for_task,
    prompt_default_scaffolding_contracts, prompt_variable_catalog_contracts,
    resolve_model_preset_request_filter,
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

#[derive(Debug, Deserialize, utoipa::ToSchema)]
pub struct SettingsModelUpdateRequest {
    pub assignment_mode: String,
    pub model_preset_id: Option<Uuid>,
    pub generation_config: SettingsGenerationConfig,
}

#[derive(Debug, Clone, Deserialize, serde::Serialize, PartialEq, utoipa::ToSchema)]
pub struct SettingsGenerationConfig {
    pub temperature: Option<f64>,
    pub top_p: Option<f64>,
    pub max_tokens: i32,
    pub reasoning_effort: Option<String>,
    pub thinking_mode: String,
}

impl Default for SettingsGenerationConfig {
    fn default() -> Self {
        Self {
            temperature: None,
            top_p: None,
            max_tokens: 65_535,
            reasoning_effort: None,
            thinking_mode: "auto".to_string(),
        }
    }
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
    catalog_provider_id: Option<String>,
    catalog_model_id: Option<String>,
    context_window: Option<i32>,
    max_output_tokens: i32,
    capabilities: Value,
    is_enabled: bool,
    catalog_available: bool,
    preset_type: String,
    input_price_per_million: f64,
    cache_write_input_price_per_million: f64,
    cache_read_input_price_per_million: f64,
    output_price_per_million: f64,
    is_valid: bool,
}

struct ModelPresetValidationRow {
    id: Uuid,
    provider: String,
    base_url: Option<String>,
    encrypted_key: String,
}

#[derive(Debug, Clone)]
struct ModelPresetMutationRow {
    name: String,
    provider: String,
    base_url: Option<String>,
    encrypted_key: String,
    key_hint: Option<String>,
    model_name: String,
    preset_type: String,
    input_price_per_million: f64,
    cache_write_input_price_per_million: f64,
    cache_read_input_price_per_million: f64,
    output_price_per_million: f64,
}

#[derive(Debug, Clone)]
struct ModelPresetUpdatePlan {
    name: String,
    provider: String,
    base_url: Option<String>,
    encrypted_key: String,
    key_hint: Option<String>,
    model_name: String,
    preset_type: String,
    input_price_per_million: f64,
    cache_write_input_price_per_million: f64,
    cache_read_input_price_per_million: f64,
    output_price_per_million: f64,
}

#[derive(Debug, Clone)]
struct ModelPresetPricing {
    input_price_per_million: f64,
    cache_write_input_price_per_million: f64,
    cache_read_input_price_per_million: f64,
    output_price_per_million: f64,
}

#[derive(Debug, Clone)]
struct TokenUsageLedgerPricingRow {
    id: Uuid,
    user_id: Uuid,
    created_at: DateTime<Utc>,
    prompt_tokens: i32,
    cache_write_prompt_tokens: i32,
    cache_read_prompt_tokens: i32,
    completion_tokens: i32,
}

#[derive(Debug, Clone)]
struct TokenUsageDailyAggregateRow {
    task_type: String,
    prompt_tokens: i64,
    cache_write_prompt_tokens: i64,
    cache_read_prompt_tokens: i64,
    completion_tokens: i64,
    total_tokens: i64,
    estimated_cost: f64,
}

#[derive(Debug, Clone, Deserialize)]
struct DefaultPromptTemplateConfig {
    templates: Vec<DefaultPromptTemplateDefinition>,
}

#[derive(Debug, Clone, Deserialize, PartialEq, Eq)]
struct DefaultPromptBlockDefinition {
    role: String,
    title: String,
    content: String,
    enabled: bool,
    order_no: i32,
    #[serde(default)]
    priority: i32,
}

#[derive(Debug, Clone, Deserialize)]
struct DefaultPromptTemplateDefinition {
    scope: String,
    name: String,
    blocks: Vec<DefaultPromptBlockDefinition>,
}

const DEFAULT_PROMPT_TEMPLATE_CONFIG_JSON: &str =
    include_str!("../../resources/prompt_template_defaults.json");

#[derive(Debug, Clone)]
struct SettingsModelProfileRow {
    id: Uuid,
    created_at: DateTime<Utc>,
    updated_at: DateTime<Utc>,
    task_type: String,
    model_preset_id: Option<Uuid>,
    temperature: Option<f64>,
    top_p: Option<f64>,
    max_tokens: i32,
    reasoning_effort: Option<String>,
    thinking_mode: String,
    selection_invalidated_at: Option<DateTime<Utc>>,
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

#[derive(Debug, Clone)]
struct BoundCharacterRow {
    id: Uuid,
    created_at: DateTime<Utc>,
    updated_at: DateTime<Utc>,
    name: String,
    avatar_url: Option<String>,
    is_default: bool,
    memory_enabled: bool,
    prompt_template_id: Option<Uuid>,
    diary_template_id: Option<Uuid>,
    moment_template_id: Option<Uuid>,
    chat_scheme_id: Option<Uuid>,
    diary_scheme_id: Option<Uuid>,
    moment_scheme_id: Option<Uuid>,
    diary_enabled: bool,
    diary_auto_rule: Value,
    moment_enabled: bool,
    moment_auto_rule: Value,
    festivals_enabled: bool,
}

#[derive(Debug, serde::Serialize, PartialEq, utoipa::ToSchema)]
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
}

#[derive(Debug, serde::Serialize, PartialEq, utoipa::ToSchema)]
pub struct PromptSchemeResponse {
    pub id: Uuid,
    pub created_at: DateTime<Utc>,
    pub updated_at: DateTime<Utc>,
    pub user_id: Uuid,
    pub name: String,
    pub scope: String,
    pub template_id: Option<Uuid>,
    pub is_default: bool,
    pub bound_character_count: i32,
}

#[derive(Debug, serde::Serialize, PartialEq, utoipa::ToSchema)]
pub struct ModelPresetResponse {
    pub id: Uuid,
    pub created_at: DateTime<Utc>,
    pub updated_at: DateTime<Utc>,
    pub name: String,
    pub provider: String,
    pub base_url: Option<String>,
    pub key_hint: Option<String>,
    pub model_name: String,
    pub catalog_provider_id: Option<String>,
    pub catalog_model_id: Option<String>,
    pub context_window: Option<i32>,
    pub max_output_tokens: i32,
    pub capabilities: Value,
    pub is_enabled: bool,
    pub preset_type: String,
    pub input_price_per_million: f64,
    pub cache_write_input_price_per_million: f64,
    pub cache_read_input_price_per_million: f64,
    pub output_price_per_million: f64,
    pub is_valid: bool,
    pub is_global: bool,
}

#[derive(Debug, serde::Serialize, PartialEq)]
pub struct ModelPresetValidateResponse {
    pub id: Uuid,
    pub is_valid: bool,
    pub message: String,
}

#[derive(Debug, Deserialize)]
pub struct ModelPresetCreateRequest {
    pub name: String,
    pub provider: String,
    pub base_url: Option<String>,
    pub api_key: String,
    pub model_name: String,
    #[serde(default = "default_model_preset_type")]
    pub preset_type: String,
    #[serde(default)]
    pub input_price_per_million: f64,
    #[serde(default)]
    pub cache_write_input_price_per_million: f64,
    #[serde(default)]
    pub cache_read_input_price_per_million: f64,
    #[serde(default)]
    pub output_price_per_million: f64,
}

#[derive(Debug, Deserialize, Default)]
pub struct ModelPresetUpdateRequest {
    pub name: Option<String>,
    pub provider: Option<String>,
    pub base_url: Option<String>,
    pub api_key: Option<String>,
    pub model_name: Option<String>,
    pub preset_type: Option<String>,
    pub input_price_per_million: Option<f64>,
    pub cache_write_input_price_per_million: Option<f64>,
    pub cache_read_input_price_per_million: Option<f64>,
    pub output_price_per_million: Option<f64>,
}

#[derive(Debug, serde::Serialize, PartialEq, utoipa::ToSchema)]
pub struct SettingsModelResponse {
    pub id: Option<Uuid>,
    pub task_type: String,
    pub assignment_mode: String,
    pub provider: Option<String>,
    pub model: Option<String>,
    pub effective_preset_id: Option<Uuid>,
    pub effective_preset_name: Option<String>,
    pub admin_preset_id: Option<Uuid>,
    pub admin_preset_name: Option<String>,
    pub is_admin_default_configured: bool,
    pub created_at: Option<DateTime<Utc>>,
    pub updated_at: Option<DateTime<Utc>>,
    pub warning: Option<String>,
    pub generation_config: SettingsGenerationConfig,
}

#[derive(Debug, serde::Serialize, PartialEq, Eq, utoipa::ToSchema)]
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

#[derive(Debug, serde::Serialize, PartialEq, utoipa::ToSchema)]
pub struct PromptTemplateDetailResponse {
    #[serde(flatten)]
    pub template: PromptTemplateResponse,
    pub blocks: Vec<PromptBlockResponse>,
}

#[derive(Debug, Deserialize, utoipa::ToSchema)]
#[serde(deny_unknown_fields)]
pub struct PromptTemplateCreateRequest {
    pub name: String,
    /// Defaults to "chat" when omitted.
    #[serde(default = "default_prompt_scope")]
    #[schema(required = false)]
    pub scope: String,
    pub character_id: Option<Uuid>,
}

#[derive(Debug, Deserialize, Default, utoipa::ToSchema)]
#[serde(deny_unknown_fields)]
pub struct PromptTemplateUpdateRequest {
    pub name: Option<String>,
    pub scope: Option<String>,
    /// Omit to keep; `null` clears the character binding; a value sets it.
    #[serde(default)]
    #[schema(value_type = Option<Uuid>, required = false)]
    character_id: NullablePatchField<Uuid>,
}

#[derive(Debug, Deserialize, utoipa::ToSchema)]
pub struct PromptBlockCreateRequest {
    /// Defaults to "system" when omitted.
    #[serde(default = "default_prompt_block_role")]
    #[schema(required = false)]
    pub role: String,
    pub title: String,
    pub content: String,
    /// Defaults to `true` when omitted.
    #[serde(default = "default_true")]
    #[schema(required = false)]
    pub enabled: bool,
    /// Defaults to 0 when omitted.
    #[serde(default)]
    #[schema(required = false)]
    pub order_no: i32,
}

#[derive(Debug, Deserialize, Default, utoipa::ToSchema)]
pub struct PromptBlockUpdateRequest {
    pub role: Option<String>,
    pub title: Option<String>,
    pub content: Option<String>,
    pub enabled: Option<bool>,
    pub order_no: Option<i32>,
}

#[derive(Debug, Deserialize, utoipa::ToSchema)]
pub struct PromptBlockReorderRequest {
    pub block_ids: Vec<Uuid>,
}

#[derive(Debug, Deserialize, utoipa::ToSchema)]
#[serde(deny_unknown_fields)]
pub struct PromptSchemeCreateRequest {
    pub name: String,
    /// Defaults to "chat" when omitted.
    #[serde(default = "default_prompt_scope")]
    #[schema(required = false)]
    pub scope: String,
    pub template_id: Option<Uuid>,
}

#[derive(Debug, Deserialize, Default, utoipa::ToSchema)]
#[serde(deny_unknown_fields)]
pub struct PromptSchemeUpdateRequest {
    pub name: Option<String>,
    pub scope: Option<String>,
    /// Omit to keep; `null` clears the template binding; a value sets it.
    #[serde(default)]
    #[schema(value_type = Option<Uuid>, required = false)]
    template_id: NullablePatchField<Uuid>,
}

#[derive(Debug, serde::Serialize, PartialEq, Eq, utoipa::ToSchema)]
pub struct RenderPreviewSegment {
    pub text: String,
    pub kind: String,
    pub full_key: Option<String>,
}

#[derive(Debug, serde::Serialize, PartialEq, Eq, utoipa::ToSchema)]
pub struct RenderPreviewBlock {
    pub block_id: Uuid,
    pub role: String,
    pub title: String,
    pub content: String,
    pub segments: Vec<RenderPreviewSegment>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct RenderPreviewInputBlock {
    pub block_id: Uuid,
    pub role: String,
    pub title: String,
    pub content: String,
    pub enabled: bool,
    pub order_no: i32,
}

#[derive(Debug, serde::Serialize, PartialEq, Eq)]
pub struct RenderPreviewPrepResponse {
    pub rendered_blocks: Vec<RenderPreviewBlock>,
    pub total_chars: usize,
}

#[derive(Debug, Deserialize, utoipa::ToSchema)]
pub struct RenderPreviewRequest {
    pub template_id: Uuid,
    pub character_id: Option<Uuid>,
    pub model_preset_id: Option<Uuid>,
    #[serde(default)]
    pub variables: HashMap<String, String>,
}

#[derive(Debug, serde::Serialize, PartialEq, Eq, utoipa::ToSchema)]
pub struct RenderPreviewResponse {
    pub rendered_blocks: Vec<RenderPreviewBlock>,
    pub total_chars: usize,
    pub total_token_estimate: Option<usize>,
    pub token_estimate_available: bool,
}

#[derive(Debug, Clone)]
struct UserProfileContextRow {
    username: String,
    persona: Option<String>,
    signature: Option<String>,
    birthday: Option<NaiveDate>,
}

fn default_prompt_scope() -> String {
    "chat".to_string()
}

fn default_model_preset_type() -> String {
    "text".to_string()
}

fn default_prompt_block_role() -> String {
    "system".to_string()
}

fn default_true() -> bool {
    true
}

#[derive(Debug, Clone, PartialEq, Eq, Default)]
enum NullablePatchField<T> {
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

fn db_pool(state: &AppState) -> Result<&PgPool, ApiError> {
    state
        .db_pool
        .as_ref()
        .ok_or_else(|| ApiError::internal("database pool not configured"))
}

fn default_scheme_name(definition: &DefaultPromptTemplateDefinition) -> String {
    definition.name.replace("模板", "方案")
}

fn default_prompt_template_definitions() -> Result<Vec<DefaultPromptTemplateDefinition>, ApiError> {
    let config: DefaultPromptTemplateConfig =
        serde_json::from_str(DEFAULT_PROMPT_TEMPLATE_CONFIG_JSON)
            .map_err(|_| ApiError::internal("Failed to load prompt default scaffolding"))?;
    validate_default_prompt_template_config(&config)?;
    Ok(config.templates)
}

fn validate_default_prompt_template_config(
    config: &DefaultPromptTemplateConfig,
) -> Result<(), ApiError> {
    let contracts = prompt_default_scaffolding_contracts();
    if config.templates.len() != contracts.templates.len()
        || config.templates.len() != contracts.schemes.len()
    {
        return Err(ApiError::internal(
            "Prompt default scaffolding contracts are out of sync",
        ));
    }

    for contract in &contracts.templates {
        let Some(definition) = config
            .templates
            .iter()
            .find(|definition| definition.scope == contract.scope)
        else {
            return Err(ApiError::internal(
                "Prompt default scaffolding contracts are out of sync",
            ));
        };

        let block_titles: Vec<String> = definition
            .blocks
            .iter()
            .map(|block| block.title.clone())
            .collect();
        if definition.name != contract.name
            || definition.blocks.len() as i32 != contract.block_count
            || block_titles != contract.block_titles
        {
            return Err(ApiError::internal(
                "Prompt default scaffolding contracts are out of sync",
            ));
        }
    }

    for contract in &contracts.schemes {
        let Some(definition) = config
            .templates
            .iter()
            .find(|definition| definition.scope == contract.scope)
        else {
            return Err(ApiError::internal(
                "Prompt default scaffolding contracts are out of sync",
            ));
        };
        if default_scheme_name(definition) != contract.name
            || definition.scope != contract.template_scope
            || definition.name != contract.template_name
        {
            return Err(ApiError::internal(
                "Prompt default scaffolding contracts are out of sync",
            ));
        }
    }

    Ok(())
}

fn is_unique_violation(err: &sqlx::Error) -> bool {
    matches!(err, sqlx::Error::Database(db_err) if db_err.code().as_deref() == Some("23505"))
}

fn default_prompt_block_from_pg(row: sqlx::postgres::PgRow) -> DefaultPromptBlockDefinition {
    DefaultPromptBlockDefinition {
        role: row.get("role"),
        title: row.get("title"),
        content: row.get("content"),
        enabled: row.get("enabled"),
        order_no: row.get("order_no"),
        priority: row.get("priority"),
    }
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
        catalog_provider_id: row.get("catalog_provider_id"),
        catalog_model_id: row.get("catalog_model_id"),
        context_window: row.try_get("context_window").ok(),
        max_output_tokens: row.get("max_output_tokens"),
        capabilities: row.get("capabilities"),
        is_enabled: row.get("is_enabled"),
        catalog_available: row.get("catalog_available"),
        preset_type: row.get("preset_type"),
        input_price_per_million: row.get("input_price_per_million"),
        cache_write_input_price_per_million: row.get("cache_write_input_price_per_million"),
        cache_read_input_price_per_million: row.get("cache_read_input_price_per_million"),
        output_price_per_million: row.get("output_price_per_million"),
        is_valid: row.get("is_valid"),
    }
}

fn model_preset_validation_row_from_pg(row: sqlx::postgres::PgRow) -> ModelPresetValidationRow {
    ModelPresetValidationRow {
        id: row.get("id"),
        provider: row.get("provider"),
        base_url: row.get("base_url"),
        encrypted_key: row.get("encrypted_key"),
    }
}

fn model_preset_mutation_row_from_pg(row: sqlx::postgres::PgRow) -> ModelPresetMutationRow {
    ModelPresetMutationRow {
        name: row.get("name"),
        provider: row.get("provider"),
        base_url: row.get("base_url"),
        encrypted_key: row.get("encrypted_key"),
        key_hint: row.get("key_hint"),
        model_name: row.get("model_name"),
        preset_type: row.get("preset_type"),
        input_price_per_million: row.get("input_price_per_million"),
        cache_write_input_price_per_million: row.get("cache_write_input_price_per_million"),
        cache_read_input_price_per_million: row.get("cache_read_input_price_per_million"),
        output_price_per_million: row.get("output_price_per_million"),
    }
}

fn token_usage_ledger_pricing_row_from_pg(
    row: sqlx::postgres::PgRow,
) -> TokenUsageLedgerPricingRow {
    TokenUsageLedgerPricingRow {
        id: row.get("id"),
        user_id: row.get("user_id"),
        created_at: row.get("created_at"),
        prompt_tokens: row.get("prompt_tokens"),
        cache_write_prompt_tokens: row.get("cache_write_prompt_tokens"),
        cache_read_prompt_tokens: row.get("cache_read_prompt_tokens"),
        completion_tokens: row.get("completion_tokens"),
    }
}

fn token_usage_daily_aggregate_row_from_pg(
    row: sqlx::postgres::PgRow,
) -> TokenUsageDailyAggregateRow {
    TokenUsageDailyAggregateRow {
        task_type: row.get("task_type"),
        prompt_tokens: row.get("prompt_tokens"),
        cache_write_prompt_tokens: row.get("cache_write_prompt_tokens"),
        cache_read_prompt_tokens: row.get("cache_read_prompt_tokens"),
        completion_tokens: row.get("completion_tokens"),
        total_tokens: row.get("total_tokens"),
        estimated_cost: row.get("estimated_cost"),
    }
}

fn settings_model_profile_row_from_pg(row: sqlx::postgres::PgRow) -> SettingsModelProfileRow {
    SettingsModelProfileRow {
        id: row.get("id"),
        created_at: row.get("created_at"),
        updated_at: row.get("updated_at"),
        task_type: row.get("task_type"),
        model_preset_id: row.get("model_preset_id"),
        temperature: row.get("temperature"),
        top_p: row.get("top_p"),
        max_tokens: row.get("max_tokens"),
        reasoning_effort: row.get("reasoning_effort"),
        thinking_mode: row.get("thinking_mode"),
        selection_invalidated_at: row.get("selection_invalidated_at"),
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

pub(crate) fn render_preview_input_block_from_pg(
    row: sqlx::postgres::PgRow,
) -> RenderPreviewInputBlock {
    RenderPreviewInputBlock {
        block_id: row.get("id"),
        role: row.get("role"),
        title: row.get("title"),
        content: row.get("content"),
        enabled: row.get("enabled"),
        order_no: row.get("order_no"),
    }
}

fn bound_character_row_from_pg(row: sqlx::postgres::PgRow) -> BoundCharacterRow {
    BoundCharacterRow {
        id: row.get("id"),
        created_at: row.get("created_at"),
        updated_at: row.get("updated_at"),
        name: row.get("name"),
        avatar_url: row.get("avatar_url"),
        is_default: row.get("is_default"),
        memory_enabled: row.get("memory_enabled"),
        prompt_template_id: row.get("prompt_template_id"),
        diary_template_id: row.get("diary_template_id"),
        moment_template_id: row.get("moment_template_id"),
        chat_scheme_id: row.get("chat_scheme_id"),
        diary_scheme_id: row.get("diary_scheme_id"),
        moment_scheme_id: row.get("moment_scheme_id"),
        diary_enabled: row.get("diary_enabled"),
        diary_auto_rule: row.get("diary_auto_rule"),
        moment_enabled: row.get("moment_enabled"),
        moment_auto_rule: row.get("moment_auto_rule"),
        festivals_enabled: row.get("festivals_enabled"),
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
        is_default: row.is_default,
        bound_character_count: binding_counts.get(&row.id).copied().unwrap_or(0),
    }
}

fn response_from_model_preset(row: ModelPresetRow) -> ModelPresetResponse {
    ModelPresetResponse {
        id: row.id,
        created_at: row.created_at,
        updated_at: row.updated_at,
        name: row.name,
        provider: row.provider,
        base_url: row.base_url,
        key_hint: row.key_hint,
        model_name: row.model_name,
        catalog_provider_id: row.catalog_provider_id,
        catalog_model_id: row.catalog_model_id,
        context_window: row.context_window,
        max_output_tokens: row.max_output_tokens,
        capabilities: row.capabilities,
        is_enabled: row.is_enabled,
        preset_type: row.preset_type,
        input_price_per_million: row.input_price_per_million,
        cache_write_input_price_per_million: row.cache_write_input_price_per_million,
        cache_read_input_price_per_million: row.cache_read_input_price_per_million,
        output_price_per_million: row.output_price_per_million,
        is_valid: row.is_valid,
        is_global: row.user_id.is_none(),
    }
}

const SETTINGS_MODEL_TASK_TYPES: [&str; 4] = ["main_chat", "diary", "moment", "vision"];

fn response_from_settings_model(
    task_type: &str,
    profile: Option<&SettingsModelProfileRow>,
    admin_default: Option<&AdminModelTaskDefaultRow>,
    presets_by_id: &HashMap<Uuid, ModelPresetRow>,
) -> Result<SettingsModelResponse, ApiError> {
    let admin_preset =
        admin_default.and_then(|default| presets_by_id.get(&default.model_preset_id));
    let usable_admin_preset = admin_preset
        .filter(|preset| preset.is_valid && preset.is_enabled && preset.catalog_available);
    let default_generation_config = SettingsGenerationConfig {
        temperature: None,
        top_p: None,
        max_tokens: usable_admin_preset
            .map(|preset| preset.max_output_tokens.min(65_535))
            .unwrap_or(65_535),
        reasoning_effort: None,
        thinking_mode: "auto".to_string(),
    };
    if let Some(profile) = profile {
        let generation_config = SettingsGenerationConfig {
            temperature: profile.temperature,
            top_p: profile.top_p,
            max_tokens: profile.max_tokens,
            reasoning_effort: profile.reasoning_effort.clone(),
            thinking_mode: profile.thinking_mode.clone(),
        };
        if profile.selection_invalidated_at.is_some() {
            return Ok(SettingsModelResponse {
                id: Some(profile.id),
                task_type: task_type.to_string(),
                assignment_mode: "custom".to_string(),
                provider: None,
                model: None,
                effective_preset_id: None,
                effective_preset_name: None,
                admin_preset_id: usable_admin_preset.map(|preset| preset.id),
                admin_preset_name: usable_admin_preset.map(|preset| preset.name.clone()),
                is_admin_default_configured: usable_admin_preset.is_some(),
                created_at: Some(profile.created_at),
                updated_at: Some(profile.updated_at),
                warning: Some("Previously selected model is no longer available".to_string()),
                generation_config,
            });
        }
        let profile_preset = profile
            .model_preset_id
            .and_then(|preset_id| presets_by_id.get(&preset_id));
        let usable_profile_preset = profile_preset
            .filter(|preset| preset.is_valid && preset.is_enabled && preset.catalog_available);
        let assignment_mode = if profile.model_preset_id.is_some() {
            "custom"
        } else {
            "follow_admin"
        };
        let effective_preset = if assignment_mode == "custom" {
            usable_profile_preset
        } else {
            usable_admin_preset
        };
        return Ok(SettingsModelResponse {
            id: Some(profile.id),
            task_type: task_type.to_string(),
            assignment_mode: assignment_mode.to_string(),
            provider: effective_preset.map(|preset| preset.provider.clone()),
            model: effective_preset.map(|preset| preset.model_name.clone()),
            effective_preset_id: effective_preset.map(|preset| preset.id),
            effective_preset_name: effective_preset.map(|preset| preset.name.clone()),
            admin_preset_id: usable_admin_preset.map(|preset| preset.id),
            admin_preset_name: usable_admin_preset.map(|preset| preset.name.clone()),
            is_admin_default_configured: usable_admin_preset.is_some(),
            created_at: Some(profile.created_at),
            updated_at: Some(profile.updated_at),
            warning: if effective_preset.is_none() {
                Some("Selected model is unavailable or not validated".to_string())
            } else {
                None
            },
            generation_config,
        });
    }

    Ok(SettingsModelResponse {
        id: None,
        task_type: task_type.to_string(),
        assignment_mode: "follow_admin".to_string(),
        provider: usable_admin_preset.map(|preset| preset.provider.clone()),
        model: usable_admin_preset.map(|preset| preset.model_name.clone()),
        effective_preset_id: usable_admin_preset.map(|preset| preset.id),
        effective_preset_name: usable_admin_preset.map(|preset| preset.name.clone()),
        admin_preset_id: usable_admin_preset.map(|preset| preset.id),
        admin_preset_name: usable_admin_preset.map(|preset| preset.name.clone()),
        is_admin_default_configured: usable_admin_preset.is_some(),
        created_at: None,
        updated_at: None,
        warning: if admin_preset.is_some() && usable_admin_preset.is_none() {
            Some("Administrator default model is unavailable or not validated".to_string())
        } else {
            None
        },
        generation_config: default_generation_config,
    })
}

fn invalid_task_type_error() -> ApiError {
    ApiError::bad_request(format!(
        "Invalid task_type. Must be one of: {}",
        SETTINGS_MODEL_TASK_TYPES.join(", ")
    ))
}

fn validate_settings_model_assignment(body: &SettingsModelUpdateRequest) -> Result<(), ApiError> {
    match body.assignment_mode.as_str() {
        "custom" if body.model_preset_id.is_some() => Ok(()),
        "custom" => Err(ApiError::unprocessable(
            "model_preset_id is required when assignment_mode=custom",
        )),
        "follow_admin" if body.model_preset_id.is_none() => Ok(()),
        "follow_admin" => Err(ApiError::unprocessable(
            "model_preset_id must be null when assignment_mode=follow_admin",
        )),
        _ => Err(ApiError::unprocessable(
            "assignment_mode must be custom or follow_admin",
        )),
    }
}

fn validate_settings_model_preset_matches_task(
    task_type: &str,
    preset: &ModelPresetRow,
) -> Result<(), ApiError> {
    let required = expected_preset_type_for_task(task_type).map_err(ApiError::bad_request)?;
    let actual = preset.preset_type.as_str();
    if actual != required {
        return Err(ApiError::bad_request(format!(
            "Task {task_type} requires a {required} preset, got {actual}"
        )));
    }
    Ok(())
}

fn validate_settings_generation_config(
    preset: &ModelPresetRow,
    config: &SettingsGenerationConfig,
) -> Result<(), ApiError> {
    if config
        .temperature
        .is_some_and(|value| !(0.0..=2.0).contains(&value))
    {
        return Err(ApiError::unprocessable(
            "temperature must be between 0 and 2",
        ));
    }
    if config
        .top_p
        .is_some_and(|value| !(0.0..=1.0).contains(&value))
    {
        return Err(ApiError::unprocessable("top_p must be between 0 and 1"));
    }
    if config.max_tokens <= 0 || config.max_tokens > preset.max_output_tokens {
        return Err(ApiError::unprocessable(format!(
            "max_tokens must be between 1 and {}",
            preset.max_output_tokens
        )));
    }
    let capability = |key: &str| {
        preset
            .capabilities
            .get(key)
            .and_then(Value::as_bool)
            .unwrap_or(false)
    };
    if config.temperature.is_some() && !capability("temperature") {
        return Err(ApiError::unprocessable(
            "Selected model does not support temperature overrides",
        ));
    }
    if config.top_p.is_some() && !capability("top_p") {
        return Err(ApiError::unprocessable(
            "Selected model does not support top_p overrides",
        ));
    }
    if let Some(effort) = config.reasoning_effort.as_deref() {
        if !capability("reasoning") {
            return Err(ApiError::unprocessable(
                "Selected model does not support reasoning effort",
            ));
        }
        let efforts = preset
            .capabilities
            .get("reasoning_efforts")
            .and_then(Value::as_array);
        if efforts.is_some_and(|values| {
            !values.is_empty() && !values.iter().any(|value| value.as_str() == Some(effort))
        }) {
            return Err(ApiError::unprocessable(
                "reasoning_effort is not supported by the selected model",
            ));
        }
    }
    if !matches!(
        config.thinking_mode.as_str(),
        "auto" | "enabled" | "disabled"
    ) {
        return Err(ApiError::unprocessable(
            "thinking_mode must be auto, enabled, or disabled",
        ));
    }
    if config.thinking_mode != "auto" && !capability("thinking") {
        return Err(ApiError::unprocessable(
            "Selected model does not support thinking mode overrides",
        ));
    }
    Ok(())
}

const ACCESSIBLE_MODEL_PRESET_SQL: &str = "SELECT id, created_at, updated_at, user_id, name, provider, base_url, key_hint, \
     model_name, catalog_provider_id, catalog_model_id, max_output_tokens, capabilities, is_enabled, \
     TRUE AS catalog_available, preset_type, input_price_per_million, cache_write_input_price_per_million, \
     cache_read_input_price_per_million, output_price_per_million, is_valid \
     FROM model_presets WHERE id = $1 AND user_id IS NULL AND is_enabled = TRUE AND is_valid = TRUE \
       AND (catalog_provider_id IS NULL OR EXISTS ( \
         SELECT 1 FROM model_catalog_models catalog \
         WHERE catalog.provider_id = model_presets.catalog_provider_id \
           AND catalog.model_id = model_presets.catalog_model_id AND catalog.available = TRUE \
       )) LIMIT 1";

const CREATE_PROMPT_TEMPLATE_SQL: &str = "INSERT INTO prompt_templates \
     (id, user_id, character_id, name, scope, is_default) \
     SELECT $1, $2, $3, $4, $5, FALSE \
     WHERE $3::UUID IS NULL OR EXISTS ( \
       SELECT 1 FROM ai_characters WHERE id = $3 AND user_id = $2 \
     ) \
     RETURNING id, created_at, updated_at, user_id, character_id, name, scope, is_default";

const UPDATE_PROMPT_TEMPLATE_SQL: &str = "UPDATE prompt_templates SET \
     name = $1, scope = $2, character_id = $3, updated_at = NOW() \
     WHERE id = $4 AND user_id = $5 \
       AND ($3::UUID IS NULL OR EXISTS ( \
         SELECT 1 FROM ai_characters WHERE id = $3 AND user_id = $5 \
       )) \
     RETURNING id, created_at, updated_at, user_id, character_id, name, scope, is_default";

async fn load_accessible_model_preset(
    pool: &PgPool,
    _user_id: Uuid,
    preset_id: Uuid,
) -> Result<ModelPresetRow, ApiError> {
    let row = sqlx::query(ACCESSIBLE_MODEL_PRESET_SQL)
        .bind(preset_id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load model preset"))?
        .ok_or_else(|| ApiError::not_found("Model Preset not found"))?;

    Ok(model_preset_row_from_pg(row))
}

async fn load_accessible_model_preset_for_validation(
    pool: &PgPool,
    user_id: Uuid,
    preset_id: Uuid,
) -> Result<ModelPresetValidationRow, ApiError> {
    let row = sqlx::query(
        "SELECT id, provider, base_url, encrypted_key \
         FROM model_presets WHERE id = $1 AND (user_id IS NULL OR user_id = $2) LIMIT 1",
    )
    .bind(preset_id)
    .bind(user_id)
    .fetch_optional(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load model preset"))?
    .ok_or_else(|| ApiError::not_found("Model Preset not found"))?;

    Ok(model_preset_validation_row_from_pg(row))
}

pub(super) fn encryption_key_from_state(state: &AppState) -> Result<String, ApiError> {
    state
        .encryption_key_b64
        .clone()
        .ok_or_else(|| ApiError::internal("ENCRYPTION_KEY is not configured"))
}

fn validate_model_preset_len(
    value: &str,
    field: &str,
    min: usize,
    max: Option<usize>,
) -> Result<(), ApiError> {
    let len = value.chars().count();
    if len < min || max.is_some_and(|max| len > max) {
        return match max {
            Some(max) => Err(ApiError::unprocessable(format!(
                "{field} must be between {min} and {max} characters"
            ))),
            None => Err(ApiError::unprocessable(format!(
                "{field} must contain at least {min} character(s)"
            ))),
        };
    }
    Ok(())
}

fn validate_nonnegative_price(value: f64, field: &str) -> Result<(), ApiError> {
    if !value.is_finite() || value < 0.0 {
        return Err(ApiError::unprocessable(format!(
            "{field} must be greater than or equal to 0"
        )));
    }
    Ok(())
}

fn validate_model_preset_create(body: &ModelPresetCreateRequest) -> Result<(), ApiError> {
    validate_model_preset_len(&body.name, "name", 1, Some(100))?;
    validate_model_preset_len(&body.provider, "provider", 1, Some(50))?;
    validate_model_preset_len(&body.api_key, "api_key", 1, None)?;
    validate_model_preset_len(&body.model_name, "model_name", 1, Some(100))?;
    validate_model_preset_len(&body.preset_type, "preset_type", 0, Some(30))?;
    validate_nonnegative_price(body.input_price_per_million, "input_price_per_million")?;
    validate_nonnegative_price(
        body.cache_write_input_price_per_million,
        "cache_write_input_price_per_million",
    )?;
    validate_nonnegative_price(
        body.cache_read_input_price_per_million,
        "cache_read_input_price_per_million",
    )?;
    validate_nonnegative_price(body.output_price_per_million, "output_price_per_million")?;
    Ok(())
}

fn validate_model_preset_update(body: &ModelPresetUpdateRequest) -> Result<(), ApiError> {
    if let Some(value) = body.name.as_deref() {
        validate_model_preset_len(value, "name", 1, Some(100))?;
    }
    if let Some(value) = body.provider.as_deref() {
        validate_model_preset_len(value, "provider", 1, Some(50))?;
    }
    if let Some(value) = body.api_key.as_deref() {
        validate_model_preset_len(value, "api_key", 1, None)?;
    }
    if let Some(value) = body.model_name.as_deref() {
        validate_model_preset_len(value, "model_name", 1, Some(100))?;
    }
    if let Some(value) = body.preset_type.as_deref() {
        validate_model_preset_len(value, "preset_type", 0, Some(30))?;
    }
    if let Some(value) = body.input_price_per_million {
        validate_nonnegative_price(value, "input_price_per_million")?;
    }
    if let Some(value) = body.cache_write_input_price_per_million {
        validate_nonnegative_price(value, "cache_write_input_price_per_million")?;
    }
    if let Some(value) = body.cache_read_input_price_per_million {
        validate_nonnegative_price(value, "cache_read_input_price_per_million")?;
    }
    if let Some(value) = body.output_price_per_million {
        validate_nonnegative_price(value, "output_price_per_million")?;
    }
    Ok(())
}

fn push_model_preset_change<T: serde::Serialize>(
    changes: &mut serde_json::Map<String, Value>,
    field: &str,
    from: T,
    to: T,
) {
    changes.insert(
        field.to_string(),
        serde_json::json!({"from": from, "to": to}),
    );
}

fn build_model_preset_update_plan(
    current: &ModelPresetMutationRow,
    body: &ModelPresetUpdateRequest,
    encryption_key: &str,
) -> Result<ModelPresetUpdatePlan, ApiError> {
    let mut changes = serde_json::Map::new();

    let mut name = current.name.clone();
    if let Some(value) = body.name.as_ref()
        && value != &current.name
    {
        push_model_preset_change(&mut changes, "name", current.name.clone(), value.clone());
        name = value.clone();
    }

    let mut provider = current.provider.clone();
    if let Some(value) = body.provider.as_ref()
        && value != &current.provider
    {
        push_model_preset_change(
            &mut changes,
            "provider",
            current.provider.clone(),
            value.clone(),
        );
        provider = value.clone();
    }

    let mut base_url = current.base_url.clone();
    if let Some(value) = body.base_url.as_ref()
        && Some(value.clone()) != current.base_url
    {
        push_model_preset_change(
            &mut changes,
            "base_url",
            current.base_url.clone(),
            Some(value.clone()),
        );
        base_url = Some(value.clone());
    }

    let mut encrypted_key = current.encrypted_key.clone();
    let mut hint = current.key_hint.clone();
    if let Some(api_key) = body.api_key.as_ref() {
        encrypted_key = encrypt_api_key(api_key, encryption_key)
            .map_err(|_| ApiError::internal("Failed to encrypt model preset credential"))?;
        hint = Some(key_hint(api_key));
        changes.insert("api_key".to_string(), serde_json::json!({"updated": true}));
    }

    let mut model_name = current.model_name.clone();
    if let Some(value) = body.model_name.as_ref()
        && value != &current.model_name
    {
        push_model_preset_change(
            &mut changes,
            "model_name",
            current.model_name.clone(),
            value.clone(),
        );
        model_name = value.clone();
    }

    let mut preset_type = current.preset_type.clone();
    if let Some(value) = body.preset_type.as_ref() {
        let canonical =
            resolve_model_preset_request_filter(value).map_err(ApiError::bad_request)?;
        if canonical != preset_type {
            push_model_preset_change(
                &mut changes,
                "preset_type",
                preset_type.clone(),
                canonical.clone(),
            );
            preset_type = canonical;
        }
    }

    let mut input_price = current.input_price_per_million;
    if let Some(value) = body.input_price_per_million
        && value != current.input_price_per_million
    {
        push_model_preset_change(
            &mut changes,
            "input_price_per_million",
            current.input_price_per_million,
            value,
        );
        input_price = value;
    }

    let mut cache_write_price = current.cache_write_input_price_per_million;
    if let Some(value) = body.cache_write_input_price_per_million
        && value != current.cache_write_input_price_per_million
    {
        push_model_preset_change(
            &mut changes,
            "cache_write_input_price_per_million",
            current.cache_write_input_price_per_million,
            value,
        );
        cache_write_price = value;
    }

    let mut cache_read_price = current.cache_read_input_price_per_million;
    if let Some(value) = body.cache_read_input_price_per_million
        && value != current.cache_read_input_price_per_million
    {
        push_model_preset_change(
            &mut changes,
            "cache_read_input_price_per_million",
            current.cache_read_input_price_per_million,
            value,
        );
        cache_read_price = value;
    }

    let mut output_price = current.output_price_per_million;
    if let Some(value) = body.output_price_per_million
        && value != current.output_price_per_million
    {
        push_model_preset_change(
            &mut changes,
            "output_price_per_million",
            current.output_price_per_million,
            value,
        );
        output_price = value;
    }

    Ok(ModelPresetUpdatePlan {
        name,
        provider,
        base_url,
        encrypted_key,
        key_hint: hint,
        model_name,
        preset_type,
        input_price_per_million: input_price,
        cache_write_input_price_per_million: cache_write_price,
        cache_read_input_price_per_million: cache_read_price,
        output_price_per_million: output_price,
    })
}

fn pricing_from_model_preset_response(response: &ModelPresetResponse) -> ModelPresetPricing {
    ModelPresetPricing {
        input_price_per_million: response.input_price_per_million,
        cache_write_input_price_per_million: response.cache_write_input_price_per_million,
        cache_read_input_price_per_million: response.cache_read_input_price_per_million,
        output_price_per_million: response.output_price_per_million,
    }
}

fn pricing_from_model_preset_plan(plan: &ModelPresetUpdatePlan) -> ModelPresetPricing {
    ModelPresetPricing {
        input_price_per_million: plan.input_price_per_million,
        cache_write_input_price_per_million: plan.cache_write_input_price_per_million,
        cache_read_input_price_per_million: plan.cache_read_input_price_per_million,
        output_price_per_million: plan.output_price_per_million,
    }
}

fn normalize_cache_prompt_tokens(
    prompt_tokens: i32,
    write_tokens: i32,
    read_tokens: i32,
) -> (i32, i32) {
    if prompt_tokens <= 0 {
        return (0, 0);
    }
    let normalized_prompt = prompt_tokens;
    let normalized_write = write_tokens.max(0).min(normalized_prompt);
    let remaining_prompt = (normalized_prompt - normalized_write).max(0);
    let normalized_read = read_tokens.max(0).min(remaining_prompt);
    (normalized_write, normalized_read)
}

fn calculate_estimated_cost(
    entry: &TokenUsageLedgerPricingRow,
    pricing: &ModelPresetPricing,
) -> f64 {
    let (write_tokens, read_tokens) = normalize_cache_prompt_tokens(
        entry.prompt_tokens,
        entry.cache_write_prompt_tokens,
        entry.cache_read_prompt_tokens,
    );
    let regular_prompt_tokens = (entry.prompt_tokens - write_tokens - read_tokens).max(0);
    let prompt_cost = regular_prompt_tokens as f64 * pricing.input_price_per_million
        + write_tokens as f64 * pricing.cache_write_input_price_per_million
        + read_tokens as f64 * pricing.cache_read_input_price_per_million;
    let completion_cost = entry.completion_tokens as f64 * pricing.output_price_per_million;
    (prompt_cost + completion_cost) / 1_000_000.0
}

fn usage_day_bounds(day: NaiveDate) -> Result<(DateTime<Utc>, DateTime<Utc>), ApiError> {
    let start = day
        .and_hms_opt(0, 0, 0)
        .ok_or_else(|| ApiError::internal("Failed to rebuild token usage daily aggregates"))?
        .and_utc();
    let next_day = day
        .succ_opt()
        .ok_or_else(|| ApiError::internal("Failed to rebuild token usage daily aggregates"))?;
    let end = next_day
        .and_hms_opt(0, 0, 0)
        .ok_or_else(|| ApiError::internal("Failed to rebuild token usage daily aggregates"))?
        .and_utc();
    Ok((start, end))
}

async fn reprice_model_preset_usage_in_tx(
    tx: &mut sqlx::Transaction<'_, Postgres>,
    preset_id: Uuid,
    pricing: &ModelPresetPricing,
) -> Result<(), ApiError> {
    let rows = sqlx::query(
        "SELECT id, user_id, created_at, prompt_tokens, cache_write_prompt_tokens, \
                cache_read_prompt_tokens, completion_tokens \
         FROM token_usage_ledger WHERE model_preset_id = $1",
    )
    .bind(preset_id)
    .fetch_all(&mut **tx)
    .await
    .map_err(|_| ApiError::internal("Failed to reprice model preset usage"))?;

    let mut affected_days: HashSet<(Uuid, NaiveDate)> = HashSet::new();
    for row in rows {
        let entry = token_usage_ledger_pricing_row_from_pg(row);
        let estimated_cost = calculate_estimated_cost(&entry, pricing);
        sqlx::query("UPDATE token_usage_ledger SET estimated_cost = $1 WHERE id = $2")
            .bind(estimated_cost)
            .bind(entry.id)
            .execute(&mut **tx)
            .await
            .map_err(|_| ApiError::internal("Failed to reprice model preset usage"))?;
        affected_days.insert((entry.user_id, entry.created_at.date_naive()));
    }

    for (user_id, usage_date) in affected_days {
        let (start, end) = usage_day_bounds(usage_date)?;
        sqlx::query("DELETE FROM token_usage_daily WHERE user_id = $1 AND usage_date = $2")
            .bind(user_id)
            .bind(usage_date)
            .execute(&mut **tx)
            .await
            .map_err(|_| ApiError::internal("Failed to rebuild token usage daily aggregates"))?;
        let aggregate_rows = sqlx::query(
            "SELECT task_type, \
                    COALESCE(SUM(prompt_tokens), 0)::BIGINT AS prompt_tokens, \
                    COALESCE(SUM(cache_write_prompt_tokens), 0)::BIGINT AS cache_write_prompt_tokens, \
                    COALESCE(SUM(cache_read_prompt_tokens), 0)::BIGINT AS cache_read_prompt_tokens, \
                    COALESCE(SUM(completion_tokens), 0)::BIGINT AS completion_tokens, \
                    COALESCE(SUM(total_tokens), 0)::BIGINT AS total_tokens, \
                    COALESCE(SUM(estimated_cost), 0)::DOUBLE PRECISION AS estimated_cost \
             FROM token_usage_ledger \
             WHERE user_id = $1 AND created_at >= $2 AND created_at < $3 \
             GROUP BY task_type",
        )
        .bind(user_id)
        .bind(start)
        .bind(end)
        .fetch_all(&mut **tx)
        .await
        .map_err(|_| ApiError::internal("Failed to rebuild token usage daily aggregates"))?;
        for row in aggregate_rows {
            let aggregate = token_usage_daily_aggregate_row_from_pg(row);
            sqlx::query(
                "INSERT INTO token_usage_daily \
                 (id, user_id, usage_date, task_type, total_prompt_tokens, \
                  total_cache_write_prompt_tokens, total_cache_read_prompt_tokens, \
                  total_completion_tokens, total_tokens, total_cost) \
                 VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)",
            )
            .bind(Uuid::new_v4())
            .bind(user_id)
            .bind(usage_date)
            .bind(&aggregate.task_type)
            .bind(aggregate.prompt_tokens)
            .bind(aggregate.cache_write_prompt_tokens)
            .bind(aggregate.cache_read_prompt_tokens)
            .bind(aggregate.completion_tokens)
            .bind(aggregate.total_tokens)
            .bind(aggregate.estimated_cost)
            .execute(&mut **tx)
            .await
            .map_err(|_| ApiError::internal("Failed to rebuild token usage daily aggregates"))?;
        }
    }

    Ok(())
}

struct ModelPresetValidateResponseProbe {
    is_valid: bool,
    message: String,
}

async fn validate_model_preset_key(
    preset: &ModelPresetValidationRow,
    api_key: &str,
) -> Result<ModelPresetValidateResponseProbe, ApiError> {
    let (is_valid, message) =
        validate_provider_api_key(&preset.provider, api_key, preset.base_url.as_deref()).await;
    Ok(ModelPresetValidateResponseProbe { is_valid, message })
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

fn validate_prompt_template_create(body: &PromptTemplateCreateRequest) -> Result<(), ApiError> {
    validate_template_name(&body.name)?;
    validate_template_scope(&body.scope)?;
    Ok(())
}

fn validate_prompt_template_update(body: &PromptTemplateUpdateRequest) -> Result<(), ApiError> {
    if let Some(name) = body.name.as_deref() {
        validate_template_name(name)?;
    }
    if let Some(scope) = body.scope.as_deref() {
        validate_template_scope(scope)?;
    }
    Ok(())
}

fn validate_prompt_scheme_create(body: &PromptSchemeCreateRequest) -> Result<(), ApiError> {
    validate_template_name(&body.name)?;
    validate_template_scope(&body.scope)?;
    Ok(())
}

fn validate_prompt_scheme_update(body: &PromptSchemeUpdateRequest) -> Result<(), ApiError> {
    if let Some(name) = body.name.as_deref() {
        validate_template_name(name)?;
    }
    if let Some(scope) = body.scope.as_deref() {
        validate_template_scope(scope)?;
    }
    Ok(())
}

fn validate_prompt_block_create(body: &PromptBlockCreateRequest) -> Result<(), ApiError> {
    validate_block_role(&body.role)?;
    validate_block_title(&body.title)?;
    validate_block_content(&body.content)?;
    if body.order_no < 0 {
        return Err(ApiError::unprocessable(
            "order_no must be greater than or equal to 0",
        ));
    }
    Ok(())
}

fn validate_prompt_block_update(body: &PromptBlockUpdateRequest) -> Result<(), ApiError> {
    if let Some(role) = body.role.as_deref() {
        validate_block_role(role)?;
    }
    if let Some(title) = body.title.as_deref() {
        validate_block_title(title)?;
    }
    if let Some(order_no) = body.order_no
        && order_no < 0
    {
        return Err(ApiError::unprocessable(
            "order_no must be greater than or equal to 0",
        ));
    }
    Ok(())
}

fn validate_template_name(name: &str) -> Result<(), ApiError> {
    let len = name.chars().count();
    if len == 0 || len > 100 {
        return Err(ApiError::unprocessable(
            "name must be between 1 and 100 characters",
        ));
    }
    Ok(())
}

fn validate_template_scope(scope: &str) -> Result<(), ApiError> {
    match scope {
        "chat" | "diary" | "moment" => Ok(()),
        _ => Err(ApiError::unprocessable(
            "scope must match pattern ^(chat|diary|moment)$",
        )),
    }
}

fn validate_block_role(role: &str) -> Result<(), ApiError> {
    match role {
        "system" | "user" | "assistant" => Ok(()),
        _ => Err(ApiError::unprocessable(
            "role must match pattern ^(system|user|assistant)$",
        )),
    }
}

fn validate_block_title(title: &str) -> Result<(), ApiError> {
    let len = title.chars().count();
    if len == 0 || len > 100 {
        return Err(ApiError::unprocessable(
            "title must be between 1 and 100 characters",
        ));
    }
    Ok(())
}

fn validate_block_content(content: &str) -> Result<(), ApiError> {
    if content.is_empty() {
        return Err(ApiError::unprocessable("content must be non-empty"));
    }
    Ok(())
}

fn check_template_not_default(row: &PromptTemplateRow) -> Result<(), ApiError> {
    if row.is_default {
        return Err(ApiError::forbidden("Cannot modify default template"));
    }
    Ok(())
}

fn check_template_delete_allowed(row: &PromptTemplateRow) -> Result<(), ApiError> {
    if row.is_default {
        return Err(ApiError::forbidden("Cannot delete default template"));
    }
    Ok(())
}

fn validate_default_template_update(
    existing: &PromptTemplateRow,
    body: &PromptTemplateUpdateRequest,
) -> Result<(), ApiError> {
    if !existing.is_default {
        return Ok(());
    }
    let mut blocked = Vec::new();
    if body.name.is_some() {
        blocked.push("name");
    }
    if body.scope.is_some() {
        blocked.push("scope");
    }
    if !matches!(&body.character_id, NullablePatchField::Missing) {
        blocked.push("character_id");
    }
    if !blocked.is_empty() {
        blocked.sort_unstable();
        return Err(ApiError::forbidden(format!(
            "Cannot modify default template fields: {}",
            blocked.join(", ")
        )));
    }
    Ok(())
}

fn next_optional_uuid(existing: Option<Uuid>, patch: NullablePatchField<Uuid>) -> Option<Uuid> {
    match patch {
        NullablePatchField::Missing => existing,
        NullablePatchField::Null => None,
        NullablePatchField::Value(value) => Some(value),
    }
}

async fn load_owned_template_row(
    pool: &PgPool,
    template_id: Uuid,
    user_id: Uuid,
) -> Result<PromptTemplateRow, ApiError> {
    let row = sqlx::query(
        "SELECT id, created_at, updated_at, user_id, character_id, name, scope, is_default \
         FROM prompt_templates WHERE id = $1 AND user_id = $2 LIMIT 1",
    )
    .bind(template_id)
    .bind(user_id)
    .fetch_optional(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load prompt template"))?
    .ok_or_else(|| ApiError::not_found("Prompt Template not found"))?;
    Ok(template_row_from_pg(row))
}

fn check_scheme_not_default(row: &PromptSchemeRow) -> Result<(), ApiError> {
    if row.is_default {
        return Err(ApiError::forbidden("Cannot modify default scheme"));
    }
    Ok(())
}

fn check_scheme_delete_allowed(row: &PromptSchemeRow) -> Result<(), ApiError> {
    if row.is_default {
        return Err(ApiError::forbidden("Cannot delete default scheme"));
    }
    Ok(())
}

async fn load_owned_scheme_row(
    pool: &PgPool,
    scheme_id: Uuid,
    user_id: Uuid,
) -> Result<PromptSchemeRow, ApiError> {
    let row = sqlx::query(
        "SELECT id, created_at, updated_at, user_id, name, scope, template_id, is_default \
         FROM prompt_schemes WHERE id = $1 AND user_id = $2 LIMIT 1",
    )
    .bind(scheme_id)
    .bind(user_id)
    .fetch_optional(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load prompt scheme"))?
    .ok_or_else(|| ApiError::not_found("Prompt Scheme not found"))?;
    Ok(scheme_row_from_pg(row))
}

async fn validate_scheme_template_scope(
    pool: &PgPool,
    user_id: Uuid,
    scope: &str,
    template_id: Option<Uuid>,
) -> Result<(), ApiError> {
    let Some(template_id) = template_id else {
        return Ok(());
    };
    let exists: Option<Uuid> = sqlx::query_scalar(
        "SELECT id FROM prompt_templates WHERE id = $1 AND user_id = $2 AND scope = $3 LIMIT 1",
    )
    .bind(template_id)
    .bind(user_id)
    .bind(scope)
    .fetch_optional(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to validate prompt scheme template"))?;
    if exists.is_none() {
        return Err(ApiError::bad_request(format!(
            "Invalid {scope} prompt template"
        )));
    }
    Ok(())
}

async fn ensure_scheme_not_bound(
    pool: &PgPool,
    scheme_id: Uuid,
    user_id: Uuid,
) -> Result<(), ApiError> {
    let existing: Option<Uuid> = sqlx::query_scalar(
        "SELECT id FROM ai_characters \
         WHERE user_id = $1 AND (chat_scheme_id = $2 OR diary_scheme_id = $2 OR moment_scheme_id = $2) \
         LIMIT 1",
    )
    .bind(user_id)
    .bind(scheme_id)
    .fetch_optional(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to check prompt scheme bindings"))?;
    if existing.is_some() {
        return Err(ApiError::conflict(
            "Prompt scheme is bound by one or more characters",
        ));
    }
    Ok(())
}

async fn load_owned_block_row_with_default(
    pool: &PgPool,
    block_id: Uuid,
    user_id: Uuid,
) -> Result<(PromptBlockRow, bool), ApiError> {
    let row = sqlx::query(
        "SELECT prompt_blocks.id, prompt_blocks.created_at, prompt_blocks.updated_at, \
         prompt_blocks.template_id, prompt_blocks.role, prompt_blocks.title, prompt_blocks.content, \
         prompt_blocks.enabled, prompt_blocks.order_no, prompt_templates.is_default AS template_is_default \
         FROM prompt_blocks JOIN prompt_templates ON prompt_blocks.template_id = prompt_templates.id \
         WHERE prompt_blocks.id = $1 AND prompt_templates.user_id = $2 LIMIT 1",
    )
    .bind(block_id)
    .bind(user_id)
    .fetch_optional(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load prompt block"))?
    .ok_or_else(|| ApiError::not_found("Block not found"))?;
    let is_default = row.get("template_is_default");
    Ok((block_row_from_pg(row), is_default))
}

fn user_profile_context_row_from_pg(row: sqlx::postgres::PgRow) -> UserProfileContextRow {
    UserProfileContextRow {
        username: row.get("username"),
        persona: row.get("persona"),
        signature: row.get("signature"),
        birthday: row.get("birthday"),
    }
}

pub(crate) async fn build_preview_system_context(
    pool: &PgPool,
    timezone: &str,
) -> Result<HashMap<String, String>, ApiError> {
    let (row, timezone_name) = match sqlx::query(
        "SELECT \
         to_char(CURRENT_TIMESTAMP AT TIME ZONE $1, 'YYYY-MM-DD') AS date, \
         to_char(CURRENT_TIMESTAMP AT TIME ZONE $1, 'HH24:MI') AS time",
    )
    .bind(timezone)
    .fetch_one(pool)
    .await
    {
        Ok(row) => (row, timezone.to_string()),
        Err(_) => {
            let row = sqlx::query(
                "SELECT \
                 to_char(CURRENT_TIMESTAMP AT TIME ZONE 'UTC', 'YYYY-MM-DD') AS date, \
                 to_char(CURRENT_TIMESTAMP AT TIME ZONE 'UTC', 'HH24:MI') AS time",
            )
            .fetch_one(pool)
            .await
            .map_err(|_| ApiError::internal("Failed to build prompt preview time context"))?;
            (row, "UTC".to_string())
        }
    };

    Ok(HashMap::from([
        ("date".to_string(), row.get("date")),
        ("time".to_string(), row.get("time")),
        ("timezone".to_string(), timezone_name),
    ]))
}

async fn load_preview_user_context(
    pool: &PgPool,
    user: &AuthUser,
) -> Result<HashMap<String, String>, ApiError> {
    let row = sqlx::query(
        "SELECT username, persona, signature, birthday \
         FROM user_profiles WHERE user_id = $1 AND is_default = TRUE LIMIT 1",
    )
    .bind(user.id)
    .fetch_optional(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load prompt preview user profile"))?;

    if let Some(row) = row {
        let profile = user_profile_context_row_from_pg(row);
        return Ok(HashMap::from([
            ("username".to_string(), profile.username),
            ("persona".to_string(), profile.persona.unwrap_or_default()),
            (
                "signature".to_string(),
                profile.signature.unwrap_or_default(),
            ),
            (
                "birthday".to_string(),
                profile
                    .birthday
                    .map(|birthday| birthday.to_string())
                    .unwrap_or_default(),
            ),
        ]));
    }

    Ok(HashMap::from([
        ("username".to_string(), user.username.clone()),
        ("persona".to_string(), String::new()),
        ("signature".to_string(), String::new()),
        ("birthday".to_string(), String::new()),
    ]))
}

/// Runtime variant of `load_preview_user_context`: resolves the `user.*`
/// namespace from a specific user profile (the identity bound to the
/// conversation) instead of the default profile. Preview behavior is
/// unchanged. A missing profile row yields empty values — the conversation
/// foreign key makes this an edge case, and generation must not fail on it.
pub(crate) async fn load_profile_user_context(
    pool: &PgPool,
    user_id: Uuid,
    profile_id: Uuid,
) -> Result<HashMap<String, String>, ApiError> {
    let row = sqlx::query(
        "SELECT username, persona, signature, birthday \
         FROM user_profiles WHERE user_id = $1 AND id = $2 LIMIT 1",
    )
    .bind(user_id)
    .bind(profile_id)
    .fetch_optional(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load conversation user profile"))?;

    let Some(row) = row else {
        return Ok(HashMap::from([
            ("username".to_string(), String::new()),
            ("persona".to_string(), String::new()),
            ("signature".to_string(), String::new()),
            ("birthday".to_string(), String::new()),
        ]));
    };
    let profile = user_profile_context_row_from_pg(row);
    Ok(HashMap::from([
        ("username".to_string(), profile.username),
        ("persona".to_string(), profile.persona.unwrap_or_default()),
        (
            "signature".to_string(),
            profile.signature.unwrap_or_default(),
        ),
        (
            "birthday".to_string(),
            profile
                .birthday
                .map(|birthday| birthday.to_string())
                .unwrap_or_default(),
        ),
    ]))
}

async fn build_preview_context(
    pool: &PgPool,
    user: &AuthUser,
    template: &PromptTemplateRow,
    request_character_id: Option<Uuid>,
) -> Result<HashMap<String, HashMap<String, String>>, ApiError> {
    let mut system = build_preview_system_context(pool, &user.timezone).await?;
    let effective_character_id = request_character_id.or(template.character_id);
    let mut calendar = super::calendar::CalendarPromptContext::default();
    if let Some(character_id) = effective_character_id {
        let character_name: Option<String> = sqlx::query_scalar(
            "SELECT name FROM ai_characters WHERE id = $1 AND user_id = $2 LIMIT 1",
        )
        .bind(character_id)
        .bind(user.id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load prompt preview character"))?;
        if let Some(character_name) = character_name {
            system.insert("character_name".to_string(), character_name);
        }
        if let Some(local_date) = super::calendar::parse_local_date_from_system(&system) {
            calendar = super::calendar::load_calendar_prompt_context(
                pool,
                user.id,
                character_id,
                local_date,
            )
            .await;
        }
    }

    Ok(HashMap::from([
        ("system".to_string(), system),
        (
            "user".to_string(),
            load_preview_user_context(pool, user).await?,
        ),
        ("calendar".to_string(), calendar.to_variable_map()),
    ]))
}

async fn load_preview_token_context(
    pool: &PgPool,
    user_id: Uuid,
    model_preset_id: Option<Uuid>,
) -> Result<(Option<String>, Option<String>, Option<String>), ApiError> {
    let Some(model_preset_id) = model_preset_id else {
        return Ok((None, None, None));
    };
    let preset = load_accessible_model_preset(pool, user_id, model_preset_id).await?;
    Ok((
        Some(preset.provider),
        Some(preset.model_name),
        preset.base_url,
    ))
}

const PREVIEW_ESTIMATED_CHARS_PER_TOKEN: usize = 4;

fn estimate_preview_tokens(
    rendered_blocks: &[RenderPreviewBlock],
    provider: Option<&str>,
    model: Option<&str>,
    base_url: Option<&str>,
) -> usize {
    // Keep the public estimate dependency-light and deterministic. Provider
    // specific tokenization is deliberately outside this API contract.
    let _ = (provider, model, base_url);
    rendered_blocks
        .iter()
        .map(|block| block.content.chars().count() / PREVIEW_ESTIMATED_CHARS_PER_TOKEN)
        .sum()
}

fn merge_preview_variables(
    context: &mut HashMap<String, HashMap<String, String>>,
    input_variables: &HashMap<String, String>,
) {
    for (key, value) in input_variables {
        let Some((namespace, var_key)) = key.split_once('.') else {
            continue;
        };
        if namespace.is_empty() || var_key.is_empty() {
            continue;
        }
        context
            .entry(namespace.to_string())
            .or_default()
            .insert(var_key.to_string(), value.clone());
    }
}

fn resolve_preview_placeholder(
    namespace: &str,
    key: &str,
    raw_text: &str,
    context: &HashMap<String, HashMap<String, String>>,
) -> (String, bool, String) {
    let full_key = format!("{namespace}.{key}");
    match context.get(namespace).and_then(|values| values.get(key)) {
        Some(value) => (value.clone(), true, full_key),
        None => (raw_text.to_string(), false, full_key),
    }
}

fn is_preview_identifier(value: &str) -> bool {
    !value.is_empty() && value.chars().all(|ch| ch == '_' || ch.is_alphanumeric())
}

fn parse_preview_variable_placeholder(
    text: &str,
    start: usize,
) -> Option<(usize, String, String, String)> {
    let rest = text.get(start..)?;
    if !rest.starts_with("{{") {
        return None;
    }
    let close_relative = rest.get(2..)?.find("}}")?;
    let close = start + 2 + close_relative;
    let body = text.get(start + 2..close)?;
    let (namespace, key_and_params) = body.split_once('.')?;
    let key_end = key_and_params.find('(').unwrap_or(key_and_params.len());
    let key = &key_and_params[..key_end];
    let params = &key_and_params[key_end..];
    if !is_preview_identifier(namespace) || !is_preview_identifier(key) {
        return None;
    }
    let mut inner_params = "";
    if !params.is_empty() {
        if !params.starts_with('(') || !params.ends_with(')') {
            return None;
        }
        inner_params = &params[1..params.len() - 1];
        if inner_params.contains(')') {
            return None;
        }
    }
    Some((
        close + 2,
        namespace.to_string(),
        key.to_string(),
        inner_params.to_string(),
    ))
}

/// Default and clamp bounds for the `count` parameter of
/// `chat.recent_messages`, mirroring the `prompt_variable_catalog` contract.
const DEFAULT_RECENT_MESSAGES_COUNT: usize = 10;
const MAX_RECENT_MESSAGES_COUNT: usize = 100;

fn parse_recent_messages_count_param(params: &str) -> Option<usize> {
    params.split(',').find_map(|pair| {
        let (name, value) = pair.split_once('=')?;
        if name.trim() != "count" {
            return None;
        }
        value.trim().parse::<usize>().ok()
    })
}

/// Collects the `count` parameter of `chat.recent_messages(count=N)`
/// placeholders across enabled blocks so the runtime can supply the matching
/// history slice. Later occurrences override earlier ones; the result is
/// clamped to the catalog contract range.
pub(crate) fn chat_recent_messages_count(blocks: &[RenderPreviewInputBlock]) -> usize {
    let mut count = DEFAULT_RECENT_MESSAGES_COUNT;
    for block in blocks.iter().filter(|block| block.enabled) {
        let mut search_at = 0;
        while let Some(relative_start) = block.content[search_at..].find("{{") {
            let start = search_at + relative_start;
            match parse_preview_variable_placeholder(&block.content, start) {
                Some((end, namespace, key, params)) => {
                    if namespace == "chat"
                        && key == "recent_messages"
                        && let Some(parsed) = parse_recent_messages_count_param(&params)
                    {
                        count = parsed;
                    }
                    search_at = end;
                }
                None => search_at = start + 2,
            }
        }
    }
    count.clamp(1, MAX_RECENT_MESSAGES_COUNT)
}

/// 检测启用的模板块是否已显式引用 `{{calendar.today_anniversaries}}` 或
/// `{{calendar.upcoming_anniversaries}}`。当已显式引用时，调用方不再自动附加
/// 兜底提醒段落，避免内容重复。
pub(crate) fn blocks_reference_calendar_variables(blocks: &[RenderPreviewInputBlock]) -> bool {
    for block in blocks.iter().filter(|block| block.enabled) {
        let mut search_at = 0;
        while let Some(relative_start) = block.content[search_at..].find("{{") {
            let start = search_at + relative_start;
            match parse_preview_variable_placeholder(&block.content, start) {
                Some((end, namespace, key, _)) => {
                    if namespace == "calendar"
                        && matches!(
                            key.as_str(),
                            "today_anniversaries" | "upcoming_anniversaries"
                        )
                    {
                        return true;
                    }
                    search_at = end;
                }
                None => search_at = start + 2,
            }
        }
    }
    false
}

fn render_preview_segments(
    text: &str,
    context: &HashMap<String, HashMap<String, String>>,
) -> (String, Vec<RenderPreviewSegment>) {
    let mut rendered = String::new();
    let mut segments = Vec::new();
    let mut cursor = 0;
    let mut search_at = 0;

    while let Some(relative_start) = text[search_at..].find("{{") {
        let start = search_at + relative_start;
        if let Some((end, namespace, key, _params)) =
            parse_preview_variable_placeholder(text, start)
        {
            if start > cursor {
                let plain = &text[cursor..start];
                rendered.push_str(plain);
                segments.push(RenderPreviewSegment {
                    text: plain.to_string(),
                    kind: "text".to_string(),
                    full_key: None,
                });
            }
            let raw_text = &text[start..end];
            let (value, resolved, full_key) =
                resolve_preview_placeholder(&namespace, &key, raw_text, context);
            rendered.push_str(&value);
            segments.push(RenderPreviewSegment {
                text: value,
                kind: if resolved {
                    "resolved_variable".to_string()
                } else {
                    "unresolved_variable".to_string()
                },
                full_key: Some(full_key),
            });
            cursor = end;
            search_at = end;
        } else {
            search_at = start + 2;
        }
    }

    if cursor < text.len() {
        let plain = &text[cursor..];
        rendered.push_str(plain);
        segments.push(RenderPreviewSegment {
            text: plain.to_string(),
            kind: "text".to_string(),
            full_key: None,
        });
    }

    (rendered, segments)
}

pub fn render_preview_prep_response(
    blocks: Vec<RenderPreviewInputBlock>,
    mut context: HashMap<String, HashMap<String, String>>,
    variables: &HashMap<String, String>,
) -> RenderPreviewPrepResponse {
    merge_preview_variables(&mut context, variables);
    let mut enabled: Vec<_> = blocks.into_iter().filter(|block| block.enabled).collect();
    enabled.sort_by_key(|block| block.order_no);

    let rendered_blocks: Vec<RenderPreviewBlock> = enabled
        .into_iter()
        .map(|block| {
            let (content, segments) = render_preview_segments(&block.content, &context);
            RenderPreviewBlock {
                block_id: block.block_id,
                role: block.role,
                title: block.title,
                content,
                segments,
            }
        })
        .collect();
    let total_chars = rendered_blocks
        .iter()
        .map(|block| block.content.chars().count())
        .sum();

    RenderPreviewPrepResponse {
        rendered_blocks,
        total_chars,
    }
}

// ─── scope 模板接通助手(diary / moment 生成路径共用;chat 在
// conversations.rs 有自己的内联实现,刻意不动)───

/// scope 参数化的模板解析,与 chat 的 resolution query 同构:
/// 角色 scheme → 角色直绑模板 → 用户默认 scheme → 用户默认模板。
/// 候选一律限制在 (user, scope) 内;无解析结果返回 None,调用方保留
/// 硬编码 prompt(未绑定用户零行为变化)。
pub(crate) fn scope_prompt_template_resolution_query() -> &'static str {
    "SELECT t.id FROM prompt_templates t \
     WHERE t.user_id = $3 AND t.scope = $4 AND t.id = COALESCE( \
       (SELECT s.template_id FROM prompt_schemes s \
         WHERE s.id = $1 AND s.user_id = $3 AND s.scope = $4), \
       $2, \
       (SELECT d.template_id FROM prompt_schemes d \
         WHERE d.user_id = $3 AND d.scope = $4 AND d.is_default LIMIT 1), \
       (SELECT dt.id FROM prompt_templates dt \
         WHERE dt.user_id = $3 AND dt.scope = $4 AND dt.is_default LIMIT 1)) \
     LIMIT 1"
}

pub(crate) async fn resolve_scope_prompt_template_id(
    pool: &PgPool,
    scheme_id: Option<Uuid>,
    template_id: Option<Uuid>,
    user_id: Uuid,
    scope: &str,
) -> Result<Option<Uuid>, ApiError> {
    sqlx::query_scalar(scope_prompt_template_resolution_query())
        .bind(scheme_id)
        .bind(template_id)
        .bind(user_id)
        .bind(scope)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to resolve scoped prompt template"))
}

pub(crate) async fn load_scope_template_blocks(
    pool: &PgPool,
    template_id: Uuid,
) -> Result<Vec<RenderPreviewInputBlock>, ApiError> {
    let rows = sqlx::query(
        "SELECT id, role, title, content, enabled, order_no \
         FROM prompt_blocks WHERE template_id = $1 ORDER BY order_no",
    )
    .bind(template_id)
    .fetch_all(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load scoped prompt blocks"))?;
    Ok(rows
        .into_iter()
        .map(render_preview_input_block_from_pg)
        .collect())
}

/// 渲染后的模板分段,与 chat 的 ChatTemplateSections 同构:system 块按
/// order_no 拼前导,其余块作为 (role, content) 追加段。独立成版是为了
/// 不动已经接通的 chat 路径。
pub(crate) struct RenderedTemplateSections {
    pub system: Vec<String>,
    pub role_blocks: Vec<(String, String)>,
}

pub(crate) fn rendered_template_sections(
    blocks: Vec<RenderPreviewBlock>,
) -> RenderedTemplateSections {
    let mut system = Vec::new();
    let mut role_blocks = Vec::new();
    for block in blocks {
        let content = block.content.trim().to_string();
        if content.is_empty() {
            continue;
        }
        if block.role == "system" {
            system.push(content);
        } else {
            role_blocks.push((block.role, content));
        }
    }
    RenderedTemplateSections {
        system,
        role_blocks,
    }
}

/// 把目录里声明了该 scope 的变量全部 seed 为空:未供给的已知变量
/// (如 diary/moment 场景下的 `chat.current_input`)渲染成空串而不是
/// 泄漏原始 `{{...}}`;未知变量按 preview 语义透传。
pub(crate) fn seed_scope_variables(scope: &str) -> HashMap<String, HashMap<String, String>> {
    let mut context: HashMap<String, HashMap<String, String>> = HashMap::new();
    for namespace in prompt_variable_catalog_contracts().namespaces {
        let values = context.entry(namespace.namespace).or_default();
        for variable in namespace.variables {
            if variable.scopes.iter().any(|candidate| candidate == scope) {
                values.entry(variable.key).or_default();
            }
        }
    }
    context
}

/// diary / moment 生成时的变量上下文:system.*(按用户时区)+ 默认身份的
/// user.* + system.character_name + memory.chat_hits(召回文本)。这两个
/// 场景没有"当前输入/最近消息",对应变量保持 seed 的空值。
/// system/user 上下文加载失败按 F8 降级为空——模板变量缺供给不阻断生成。
pub(crate) async fn build_scope_generation_variable_context(
    pool: &PgPool,
    user_id: Uuid,
    scope: &str,
    character_name: &str,
    timezone: &str,
    memory_text: &str,
    calendar: Option<&super::calendar::CalendarPromptContext>,
) -> HashMap<String, HashMap<String, String>> {
    let mut context = seed_scope_variables(scope);
    let system = build_preview_system_context(pool, timezone)
        .await
        .unwrap_or_default();
    let system_values = context.entry("system".to_string()).or_default();
    system_values.extend(system);
    system_values.insert("character_name".to_string(), character_name.to_string());
    let user = load_default_profile_user_context(pool, user_id).await;
    context.entry("user".to_string()).or_default().extend(user);
    if !memory_text.trim().is_empty() {
        context
            .entry("memory".to_string())
            .or_default()
            .insert("chat_hits".to_string(), memory_text.to_string());
    }
    if let Some(calendar) = calendar {
        context
            .entry("calendar".to_string())
            .or_default()
            .extend(calendar.to_variable_map());
    }
    context
}

/// 默认身份的 user.* 上下文:diary/moment 生成不绑会话,身份语义取账号
/// 默认身份;没有身份(理论不该发生)时给空映射,变量渲染为空。
async fn load_default_profile_user_context(
    pool: &PgPool,
    user_id: Uuid,
) -> HashMap<String, String> {
    let profile_id = sqlx::query_scalar::<_, Uuid>(
        "SELECT id FROM user_profiles WHERE user_id = $1 AND is_default LIMIT 1",
    )
    .bind(user_id)
    .fetch_optional(pool)
    .await
    .ok()
    .flatten();
    match profile_id {
        Some(profile_id) => load_profile_user_context(pool, user_id, profile_id)
            .await
            .unwrap_or_default(),
        None => HashMap::new(),
    }
}

#[utoipa::path(
    post,
    path = "/api/v1/prompts/render-preview",
    tag = "prompts",
    request_body = RenderPreviewRequest,
    responses(
        (status = 200, description = "Rendered prompt blocks with variable substitution; total_token_estimate is a deterministic chars/4 heuristic, present only when a usable model preset context exists", body = RenderPreviewResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Template or model preset not found", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn render_preview(
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<RenderPreviewRequest>,
) -> Result<Json<RenderPreviewResponse>, ApiError> {
    let pool = db_pool(&state)?;
    let template_row = sqlx::query(
        "SELECT id, created_at, updated_at, user_id, character_id, name, scope, is_default \
         FROM prompt_templates WHERE id = $1 AND user_id = $2 LIMIT 1",
    )
    .bind(body.template_id)
    .bind(user.id)
    .fetch_optional(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load prompt template"))?
    .ok_or_else(|| ApiError::not_found("Template not found"))?;
    let template = template_row_from_pg(template_row);
    let (provider, model, base_url) =
        load_preview_token_context(pool, user.id, body.model_preset_id).await?;

    let block_rows = sqlx::query(
        "SELECT id, role, title, content, enabled, order_no \
         FROM prompt_blocks WHERE template_id = $1 ORDER BY order_no",
    )
    .bind(body.template_id)
    .fetch_all(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load prompt blocks"))?;
    let blocks = block_rows
        .into_iter()
        .map(render_preview_input_block_from_pg)
        .collect();

    let context = build_preview_context(pool, &user, &template, body.character_id).await?;
    let preview = render_preview_prep_response(blocks, context, &body.variables);
    let total_token_estimate = provider.as_ref().map(|_| {
        estimate_preview_tokens(
            &preview.rendered_blocks,
            provider.as_deref(),
            model.as_deref(),
            base_url.as_deref(),
        )
    });

    Ok(Json(RenderPreviewResponse {
        rendered_blocks: preview.rendered_blocks,
        total_chars: preview.total_chars,
        total_token_estimate,
        token_estimate_available: provider.is_some(),
    }))
}

fn response_from_bound_character(row: BoundCharacterRow) -> Result<CharacterResponse, ApiError> {
    Ok(CharacterResponse {
        id: row.id,
        created_at: row.created_at,
        updated_at: row.updated_at,
        name: row.name,
        avatar_url: row.avatar_url,
        is_default: row.is_default,
        memory_enabled: row.memory_enabled,
        prompt_template_id: row.prompt_template_id,
        diary_template_id: row.diary_template_id,
        moment_template_id: row.moment_template_id,
        chat_scheme_id: row.chat_scheme_id,
        diary_scheme_id: row.diary_scheme_id,
        moment_scheme_id: row.moment_scheme_id,
        diary_enabled: row.diary_enabled,
        diary_auto_rule: row.diary_auto_rule,
        moment_enabled: row.moment_enabled,
        moment_auto_rule: row.moment_auto_rule,
        festivals_enabled: row.festivals_enabled,
    })
}

fn select_bound_character_columns() -> &'static str {
    "SELECT ai_characters.id, ai_characters.created_at, ai_characters.updated_at, ai_characters.name, \
     ai_characters.avatar_url, ai_characters.is_default, ai_characters.memory_enabled, \
     ai_characters.prompt_template_id, ai_characters.diary_template_id, ai_characters.moment_template_id, \
     ai_characters.chat_scheme_id, ai_characters.diary_scheme_id, ai_characters.moment_scheme_id, \
     ai_characters.diary_enabled, ai_characters.diary_auto_rule, ai_characters.moment_enabled, \
     ai_characters.moment_auto_rule, ai_characters.festivals_enabled \
     FROM ai_characters"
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

pub(crate) async fn ensure_default_prompt_templates(
    pool: &PgPool,
    user_id: Uuid,
) -> Result<(), ApiError> {
    let default_templates = default_prompt_template_definitions()?;
    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to ensure default prompt templates"))?;

    let existing_scope_rows =
        sqlx::query("SELECT scope FROM prompt_templates WHERE user_id = $1 AND is_default = TRUE")
            .bind(user_id)
            .fetch_all(&mut *tx)
            .await
            .map_err(|_| ApiError::internal("Failed to ensure default prompt templates"))?;
    let existing_scopes: HashSet<String> = existing_scope_rows
        .into_iter()
        .map(|row| row.get("scope"))
        .collect();

    for template in default_templates {
        if existing_scopes.contains(&template.scope) {
            continue;
        }

        let maybe_inserted = sqlx::query(
            "INSERT INTO prompt_templates \
             (id, user_id, character_id, name, scope, is_default) \
             VALUES ($1, $2, NULL, $3, $4, TRUE) \
             ON CONFLICT DO NOTHING RETURNING id",
        )
        .bind(Uuid::new_v4())
        .bind(user_id)
        .bind(&template.name)
        .bind(&template.scope)
        .fetch_optional(&mut *tx)
        .await
        .map_err(|_| ApiError::internal("Failed to ensure default prompt templates"))?;

        let Some(inserted) = maybe_inserted else {
            continue;
        };
        let template_id: Uuid = inserted.get("id");

        for block in &template.blocks {
            sqlx::query(
                "INSERT INTO prompt_blocks (id, template_id, role, title, content, enabled, order_no, priority) \
                 VALUES ($1, $2, $3, $4, $5, $6, $7, $8)",
            )
            .bind(Uuid::new_v4())
            .bind(template_id)
            .bind(&block.role)
            .bind(&block.title)
            .bind(&block.content)
            .bind(block.enabled)
            .bind(block.order_no)
            .bind(block.priority)
            .execute(&mut *tx)
            .await
            .map_err(|_| ApiError::internal("Failed to ensure default prompt templates"))?;
        }
    }

    if let Err(err) = tx.commit().await {
        if is_unique_violation(&err) {
            return Ok(());
        }
        return Err(ApiError::internal(
            "Failed to ensure default prompt templates",
        ));
    }

    Ok(())
}

pub(crate) async fn ensure_default_prompt_schemes(
    pool: &PgPool,
    user_id: Uuid,
) -> Result<(), ApiError> {
    ensure_default_prompt_templates(pool, user_id).await?;

    let default_templates = default_prompt_template_definitions()?;
    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to ensure default prompt schemes"))?;

    let existing_scope_rows =
        sqlx::query("SELECT scope FROM prompt_schemes WHERE user_id = $1 AND is_default = TRUE")
            .bind(user_id)
            .fetch_all(&mut *tx)
            .await
            .map_err(|_| ApiError::internal("Failed to ensure default prompt schemes"))?;
    let existing_scopes: HashSet<String> = existing_scope_rows
        .into_iter()
        .map(|row| row.get("scope"))
        .collect();

    let template_rows = sqlx::query(
        "SELECT id, scope FROM prompt_templates WHERE user_id = $1 AND is_default = TRUE",
    )
    .bind(user_id)
    .fetch_all(&mut *tx)
    .await
    .map_err(|_| ApiError::internal("Failed to ensure default prompt schemes"))?;
    let default_template_ids: HashMap<String, Uuid> = template_rows
        .into_iter()
        .map(|row| (row.get("scope"), row.get("id")))
        .collect();

    for template in default_templates {
        if existing_scopes.contains(&template.scope) {
            continue;
        }

        sqlx::query(
            "INSERT INTO prompt_schemes \
             (id, user_id, name, scope, template_id, is_default) \
             VALUES ($1, $2, $3, $4, $5, TRUE) \
             ON CONFLICT DO NOTHING",
        )
        .bind(Uuid::new_v4())
        .bind(user_id)
        .bind(default_scheme_name(&template))
        .bind(&template.scope)
        .bind(default_template_ids.get(&template.scope).copied())
        .execute(&mut *tx)
        .await
        .map_err(|_| ApiError::internal("Failed to ensure default prompt schemes"))?;
    }

    if let Err(err) = tx.commit().await {
        if is_unique_violation(&err) {
            return Ok(());
        }
        return Err(ApiError::internal(
            "Failed to ensure default prompt schemes",
        ));
    }

    Ok(())
}

async fn self_heal_default_prompt_template_blocks(
    pool: &PgPool,
    template_id: Uuid,
    user_id: Uuid,
) -> Result<(), ApiError> {
    let default_templates = default_prompt_template_definitions()?;
    let row = sqlx::query(
        "SELECT id, user_id, name, scope, is_default \
         FROM prompt_templates WHERE id = $1 AND user_id = $2 LIMIT 1",
    )
    .bind(template_id)
    .bind(user_id)
    .fetch_optional(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load prompt template"))?
    .ok_or_else(|| ApiError::not_found("Template not found"))?;
    let is_default: bool = row.get("is_default");
    if !is_default {
        return Ok(());
    }
    let scope: String = row.get("scope");
    let Some(definition) = default_templates
        .into_iter()
        .find(|definition| definition.scope == scope)
    else {
        return Ok(());
    };

    let block_rows = sqlx::query(
        "SELECT id, created_at, updated_at, template_id, role, title, content, enabled, order_no, priority \
         FROM prompt_blocks WHERE template_id = $1 ORDER BY order_no",
    )
    .bind(template_id)
    .fetch_all(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load prompt blocks"))?;
    let current_blocks: Vec<DefaultPromptBlockDefinition> = block_rows
        .into_iter()
        .map(default_prompt_block_from_pg)
        .collect();

    if current_blocks == definition.blocks {
        return Ok(());
    }

    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to self-heal prompt template"))?;
    sqlx::query("DELETE FROM prompt_blocks WHERE template_id = $1")
        .bind(template_id)
        .execute(&mut *tx)
        .await
        .map_err(|_| ApiError::internal("Failed to self-heal prompt template"))?;

    for block in &definition.blocks {
        sqlx::query(
            "INSERT INTO prompt_blocks (id, template_id, role, title, content, enabled, order_no, priority) \
             VALUES ($1, $2, $3, $4, $5, $6, $7, $8)",
        )
        .bind(Uuid::new_v4())
        .bind(template_id)
        .bind(&block.role)
        .bind(&block.title)
        .bind(&block.content)
        .bind(block.enabled)
        .bind(block.order_no)
        .bind(block.priority)
        .execute(&mut *tx)
        .await
        .map_err(|_| ApiError::internal("Failed to self-heal prompt template"))?;
    }
    sqlx::query(
        "UPDATE prompt_templates SET name = $1, updated_at = NOW() WHERE id = $2 AND user_id = $3",
    )
    .bind(&definition.name)
    .bind(template_id)
    .bind(user_id)
    .execute(&mut *tx)
    .await
    .map_err(|_| ApiError::internal("Failed to self-heal prompt template"))?;
    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to self-heal prompt template"))?;
    Ok(())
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
        "SELECT id, created_at, updated_at, task_type, model_preset_id, temperature, top_p, \
         max_tokens, reasoning_effort, thinking_mode, selection_invalidated_at \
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
         model_name, catalog_provider_id, catalog_model_id, (SELECT catalog.context_window \
           FROM model_catalog_models catalog WHERE catalog.provider_id = model_presets.catalog_provider_id \
           AND catalog.model_id = model_presets.catalog_model_id LIMIT 1) AS context_window, \
         max_output_tokens, capabilities, is_enabled, \
         (catalog_provider_id IS NULL OR EXISTS ( \
           SELECT 1 FROM model_catalog_models catalog \
           WHERE catalog.provider_id = model_presets.catalog_provider_id \
             AND catalog.model_id = model_presets.catalog_model_id AND catalog.available = TRUE \
         )) AS catalog_available, preset_type, input_price_per_million, cache_write_input_price_per_million, \
         cache_read_input_price_per_million, output_price_per_million, is_valid \
         FROM model_presets WHERE user_id IS NULL",
    )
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

#[utoipa::path(
    get,
    path = "/api/v1/prompts/variables",
    tag = "prompts",
    params(
        ("scope" = Option<String>, Query, description = "Optional task hint (chat, diary, moment); the unified catalog is always returned"),
    ),
    responses(
        (status = 200, description = "Unified prompt variable catalog grouped by namespace", body = PromptVariableCatalogContracts),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn list_variables(
    Query(query): Query<PromptVariablesQuery>,
    _user: AuthUser,
) -> Json<PromptVariableCatalogContracts> {
    // `scope` is an optional task hint; this endpoint always returns the unified
    // variable catalog.
    let _ = query.scope;
    Json(prompt_variable_catalog_contracts())
}

#[utoipa::path(
    post,
    path = "/api/v1/prompts/templates",
    tag = "prompts",
    request_body = PromptTemplateCreateRequest,
    responses(
        (status = 201, description = "Prompt template created", body = PromptTemplateResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Bound character not found", body = ErrorBody),
        (status = 422, description = "Invalid name or scope", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn create_template(
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<PromptTemplateCreateRequest>,
) -> Result<(axum::http::StatusCode, Json<PromptTemplateResponse>), ApiError> {
    validate_prompt_template_create(&body)?;
    let pool = db_pool(&state)?;
    let row = sqlx::query(CREATE_PROMPT_TEMPLATE_SQL)
        .bind(Uuid::new_v4())
        .bind(user.id)
        .bind(body.character_id)
        .bind(body.name)
        .bind(body.scope)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to create prompt template"))?
        .ok_or_else(|| ApiError::not_found("Ai Character not found"))?;

    Ok((
        axum::http::StatusCode::CREATED,
        Json(response_from_template(
            template_row_from_pg(row),
            &HashMap::new(),
        )),
    ))
}

#[utoipa::path(
    get,
    path = "/api/v1/prompts/templates",
    tag = "prompts",
    params(
        ("scope" = Option<String>, Query, description = "Filter by scope (chat, diary, moment)"),
        ("character_id" = Option<Uuid>, Query, description = "Filter by bound character id"),
    ),
    responses(
        (status = 200, description = "Prompt templates owned by the current user (defaults auto-provisioned), ordered by created_at asc", body = [PromptTemplateResponse]),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn list_templates(
    State(state): State<AppState>,
    user: AuthUser,
    Query(query): Query<PromptTemplatesQuery>,
) -> Result<Json<Vec<PromptTemplateResponse>>, ApiError> {
    let pool = db_pool(&state)?;
    ensure_default_prompt_templates(pool, user.id).await?;
    let binding_counts = count_template_bindings(pool, user.id).await?;
    let mut builder: QueryBuilder<'_, Postgres> = QueryBuilder::new(
        "SELECT id, created_at, updated_at, user_id, character_id, name, scope, is_default \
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

#[utoipa::path(
    get,
    path = "/api/v1/prompts/templates/{template_id}",
    tag = "prompts",
    params(("template_id" = Uuid, Path, description = "Template id")),
    responses(
        (status = 200, description = "Template detail with its blocks ordered by order_no", body = PromptTemplateDetailResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Template not found", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn get_template(
    Path(template_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<PromptTemplateDetailResponse>, ApiError> {
    let pool = db_pool(&state)?;
    self_heal_default_prompt_template_blocks(pool, template_id, user.id).await?;
    let row = sqlx::query(
        "SELECT id, created_at, updated_at, user_id, character_id, name, scope, is_default \
         FROM prompt_templates WHERE id = $1 AND user_id = $2 LIMIT 1",
    )
    .bind(template_id)
    .bind(user.id)
    .fetch_optional(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load prompt template"))?
    .ok_or_else(|| ApiError::not_found("Template not found"))?;
    let block_rows = sqlx::query(
        "SELECT id, created_at, updated_at, template_id, role, title, content, enabled, order_no, priority \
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

#[utoipa::path(
    patch,
    path = "/api/v1/prompts/templates/{template_id}",
    tag = "prompts",
    params(("template_id" = Uuid, Path, description = "Template id")),
    request_body = PromptTemplateUpdateRequest,
    responses(
        (status = 200, description = "Template updated", body = PromptTemplateResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 403, description = "Cannot modify protected fields of a default template", body = ErrorBody),
        (status = 404, description = "Template or bound character not found", body = ErrorBody),
        (status = 422, description = "Invalid name or scope", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn update_template(
    Path(template_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<PromptTemplateUpdateRequest>,
) -> Result<Json<PromptTemplateResponse>, ApiError> {
    validate_prompt_template_update(&body)?;
    let pool = db_pool(&state)?;
    let existing = load_owned_template_row(pool, template_id, user.id).await?;
    validate_default_template_update(&existing, &body)?;

    let next_name = body.name.clone().unwrap_or_else(|| existing.name.clone());
    let next_scope = body.scope.clone().unwrap_or_else(|| existing.scope.clone());
    let next_character_id = next_optional_uuid(existing.character_id, body.character_id.clone());

    let row = sqlx::query(UPDATE_PROMPT_TEMPLATE_SQL)
        .bind(next_name)
        .bind(next_scope)
        .bind(next_character_id)
        .bind(template_id)
        .bind(user.id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to update prompt template"))?
        .ok_or_else(|| ApiError::not_found("Ai Character not found"))?;

    Ok(Json(response_from_template(
        template_row_from_pg(row),
        &HashMap::new(),
    )))
}

#[utoipa::path(
    delete,
    path = "/api/v1/prompts/templates/{template_id}",
    tag = "prompts",
    params(("template_id" = Uuid, Path, description = "Template id")),
    responses(
        (status = 204, description = "Template deleted"),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 403, description = "Cannot delete a default template", body = ErrorBody),
        (status = 404, description = "Template not found", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn delete_template(
    Path(template_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<axum::http::StatusCode, ApiError> {
    let pool = db_pool(&state)?;
    let existing = load_owned_template_row(pool, template_id, user.id).await?;
    check_template_delete_allowed(&existing)?;
    sqlx::query("DELETE FROM prompt_templates WHERE id = $1 AND user_id = $2")
        .bind(template_id)
        .bind(user.id)
        .execute(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to delete prompt template"))?;
    Ok(axum::http::StatusCode::NO_CONTENT)
}

#[utoipa::path(
    post,
    path = "/api/v1/prompts/templates/{template_id}/duplicate",
    tag = "prompts",
    params(("template_id" = Uuid, Path, description = "Template id")),
    responses(
        (status = 201, description = "Template duplicated with all its blocks; the copy is named \"<name> (副本)\" and is not a default", body = PromptTemplateDetailResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Template not found", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn duplicate_template(
    Path(template_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<(axum::http::StatusCode, Json<PromptTemplateDetailResponse>), ApiError> {
    let pool = db_pool(&state)?;
    let src = load_owned_template_row(pool, template_id, user.id).await?;
    let src_block_rows = sqlx::query(
        "SELECT id, created_at, updated_at, template_id, role, title, content, enabled, order_no \
         FROM prompt_blocks WHERE template_id = $1 ORDER BY order_no",
    )
    .bind(template_id)
    .fetch_all(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load prompt blocks"))?;
    let src_blocks: Vec<_> = src_block_rows.into_iter().map(block_row_from_pg).collect();

    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to duplicate prompt template"))?;
    let new_template_id = Uuid::new_v4();
    let new_template_row = sqlx::query(
        "INSERT INTO prompt_templates \
         (id, user_id, character_id, name, scope, is_default) \
         VALUES ($1, $2, NULL, $3, $4, FALSE) \
         RETURNING id, created_at, updated_at, user_id, character_id, name, scope, is_default",
    )
    .bind(new_template_id)
    .bind(user.id)
    .bind(format!("{} (副本)", src.name))
    .bind(src.scope)
    .fetch_one(&mut *tx)
    .await
    .map_err(|_| ApiError::internal("Failed to duplicate prompt template"))?;

    let mut new_blocks = Vec::new();
    for block in src_blocks {
        let row = sqlx::query(
            "INSERT INTO prompt_blocks (id, template_id, role, title, content, enabled, order_no, priority) \
             VALUES ($1, $2, $3, $4, $5, $6, $7, 0) \
             RETURNING id, created_at, updated_at, template_id, role, title, content, enabled, order_no",
        )
        .bind(Uuid::new_v4())
        .bind(new_template_id)
        .bind(block.role)
        .bind(block.title)
        .bind(block.content)
        .bind(block.enabled)
        .bind(block.order_no)
        .fetch_one(&mut *tx)
        .await
        .map_err(|_| ApiError::internal("Failed to duplicate prompt template"))?;
        new_blocks.push(response_from_block(block_row_from_pg(row)));
    }
    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to duplicate prompt template"))?;

    Ok((
        axum::http::StatusCode::CREATED,
        Json(PromptTemplateDetailResponse {
            template: response_from_template(
                template_row_from_pg(new_template_row),
                &HashMap::new(),
            ),
            blocks: new_blocks,
        }),
    ))
}

#[utoipa::path(
    get,
    path = "/api/v1/prompts/templates/{template_id}/blocks",
    tag = "prompts",
    params(("template_id" = Uuid, Path, description = "Template id")),
    responses(
        (status = 200, description = "Blocks of the template ordered by order_no", body = [PromptBlockResponse]),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Template not found", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn list_template_blocks(
    Path(template_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Vec<PromptBlockResponse>>, ApiError> {
    let pool = db_pool(&state)?;
    sqlx::query("SELECT id FROM prompt_templates WHERE id = $1 AND user_id = $2 LIMIT 1")
        .bind(template_id)
        .bind(user.id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load prompt template"))?
        .ok_or_else(|| ApiError::not_found("Prompt Template not found"))?;

    let rows = sqlx::query(
        "SELECT id, created_at, updated_at, template_id, role, title, content, enabled, order_no \
         FROM prompt_blocks WHERE template_id = $1 ORDER BY order_no",
    )
    .bind(template_id)
    .fetch_all(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load prompt blocks"))?;

    Ok(Json(
        rows.into_iter()
            .map(block_row_from_pg)
            .map(response_from_block)
            .collect(),
    ))
}

#[utoipa::path(
    post,
    path = "/api/v1/prompts/templates/{template_id}/blocks",
    tag = "prompts",
    params(("template_id" = Uuid, Path, description = "Template id")),
    request_body = PromptBlockCreateRequest,
    responses(
        (status = 201, description = "Block created", body = PromptBlockResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 403, description = "Cannot modify a default template", body = ErrorBody),
        (status = 404, description = "Template not found", body = ErrorBody),
        (status = 422, description = "Invalid role, title, content, or order_no", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn create_block(
    Path(template_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<PromptBlockCreateRequest>,
) -> Result<(axum::http::StatusCode, Json<PromptBlockResponse>), ApiError> {
    validate_prompt_block_create(&body)?;
    let pool = db_pool(&state)?;
    let template = load_owned_template_row(pool, template_id, user.id).await?;
    check_template_not_default(&template)?;
    let row = sqlx::query(
        "INSERT INTO prompt_blocks (id, template_id, role, title, content, enabled, order_no, priority) \
         VALUES ($1, $2, $3, $4, $5, $6, $7, 0) \
         RETURNING id, created_at, updated_at, template_id, role, title, content, enabled, order_no",
    )
    .bind(Uuid::new_v4())
    .bind(template_id)
    .bind(body.role)
    .bind(body.title)
    .bind(body.content)
    .bind(body.enabled)
    .bind(body.order_no)
    .fetch_one(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to create block"))?;
    Ok((
        axum::http::StatusCode::CREATED,
        Json(response_from_block(block_row_from_pg(row))),
    ))
}

#[utoipa::path(
    patch,
    path = "/api/v1/prompts/blocks/{block_id}",
    tag = "prompts",
    params(("block_id" = Uuid, Path, description = "Block id")),
    request_body = PromptBlockUpdateRequest,
    responses(
        (status = 200, description = "Block updated", body = PromptBlockResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 403, description = "Cannot modify a default template", body = ErrorBody),
        (status = 404, description = "Block not found", body = ErrorBody),
        (status = 422, description = "Invalid role, title, or order_no", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn update_block(
    Path(block_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<PromptBlockUpdateRequest>,
) -> Result<Json<PromptBlockResponse>, ApiError> {
    validate_prompt_block_update(&body)?;
    let pool = db_pool(&state)?;
    let (existing, is_default) = load_owned_block_row_with_default(pool, block_id, user.id).await?;
    if is_default {
        return Err(ApiError::forbidden("Cannot modify default template"));
    }
    let row = sqlx::query(
        "UPDATE prompt_blocks SET role = $1, title = $2, content = $3, enabled = $4, order_no = $5, updated_at = NOW() \
         WHERE id = $6 \
         RETURNING id, created_at, updated_at, template_id, role, title, content, enabled, order_no",
    )
    .bind(body.role.unwrap_or(existing.role))
    .bind(body.title.unwrap_or(existing.title))
    .bind(body.content.unwrap_or(existing.content))
    .bind(body.enabled.unwrap_or(existing.enabled))
    .bind(body.order_no.unwrap_or(existing.order_no))
    .bind(block_id)
    .fetch_one(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to update prompt block"))?;
    Ok(Json(response_from_block(block_row_from_pg(row))))
}

#[utoipa::path(
    delete,
    path = "/api/v1/prompts/blocks/{block_id}",
    tag = "prompts",
    params(("block_id" = Uuid, Path, description = "Block id")),
    responses(
        (status = 204, description = "Block deleted"),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 403, description = "Cannot modify a default template", body = ErrorBody),
        (status = 404, description = "Block not found", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn delete_block(
    Path(block_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<axum::http::StatusCode, ApiError> {
    let pool = db_pool(&state)?;
    let (_existing, is_default) =
        load_owned_block_row_with_default(pool, block_id, user.id).await?;
    if is_default {
        return Err(ApiError::forbidden("Cannot modify default template"));
    }
    sqlx::query("DELETE FROM prompt_blocks WHERE id = $1")
        .bind(block_id)
        .execute(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to delete prompt block"))?;
    Ok(axum::http::StatusCode::NO_CONTENT)
}

#[utoipa::path(
    post,
    path = "/api/v1/prompts/templates/{template_id}/blocks/reorder",
    tag = "prompts",
    params(("template_id" = Uuid, Path, description = "Template id")),
    request_body = PromptBlockReorderRequest,
    responses(
        (status = 200, description = "Blocks reordered; returns the full block list in the new order", body = [PromptBlockResponse]),
        (status = 400, description = "A block id does not belong to this template", body = ErrorBody),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 403, description = "Cannot modify a default template", body = ErrorBody),
        (status = 404, description = "Template not found", body = ErrorBody),
        (status = 422, description = "block_ids must contain at least 1 item", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn reorder_blocks(
    Path(template_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<PromptBlockReorderRequest>,
) -> Result<Json<Vec<PromptBlockResponse>>, ApiError> {
    if body.block_ids.is_empty() {
        return Err(ApiError::unprocessable(
            "block_ids must contain at least 1 item",
        ));
    }
    let pool = db_pool(&state)?;
    let template = load_owned_template_row(pool, template_id, user.id).await?;
    check_template_not_default(&template)?;
    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to reorder prompt blocks"))?;
    for (order, block_id) in body.block_ids.iter().enumerate() {
        let result = sqlx::query(
            "UPDATE prompt_blocks SET order_no = $1, updated_at = NOW() WHERE id = $2 AND template_id = $3",
        )
        .bind(order as i32)
        .bind(block_id)
        .bind(template_id)
        .execute(&mut *tx)
        .await
        .map_err(|_| ApiError::internal("Failed to reorder prompt blocks"))?;
        if result.rows_affected() == 0 {
            return Err(ApiError::bad_request(format!(
                "Block {block_id} does not belong to this template"
            )));
        }
    }
    let rows = sqlx::query(
        "SELECT id, created_at, updated_at, template_id, role, title, content, enabled, order_no \
         FROM prompt_blocks WHERE template_id = $1 ORDER BY order_no",
    )
    .bind(template_id)
    .fetch_all(&mut *tx)
    .await
    .map_err(|_| ApiError::internal("Failed to load prompt blocks"))?;
    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to reorder prompt blocks"))?;

    Ok(Json(
        rows.into_iter()
            .map(block_row_from_pg)
            .map(response_from_block)
            .collect(),
    ))
}

#[utoipa::path(
    get,
    path = "/api/v1/prompts/templates/{template_id}/bound-characters",
    tag = "prompts",
    params(("template_id" = Uuid, Path, description = "Template id")),
    responses(
        (status = 200, description = "Characters bound to this template directly or via a scheme", body = [CharacterResponse]),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Template not found", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn get_template_bound_characters(
    Path(template_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Vec<CharacterResponse>>, ApiError> {
    let pool = db_pool(&state)?;
    sqlx::query("SELECT id FROM prompt_templates WHERE id = $1 AND user_id = $2 LIMIT 1")
        .bind(template_id)
        .bind(user.id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load prompt template"))?
        .ok_or_else(|| ApiError::not_found("Prompt Template not found"))?;

    let legacy_rows = sqlx::query(&format!(
        "{} WHERE ai_characters.user_id = $1 AND (ai_characters.prompt_template_id = $2 OR ai_characters.diary_template_id = $2 OR ai_characters.moment_template_id = $2)",
        select_bound_character_columns()
    ))
    .bind(user.id)
    .bind(template_id)
    .fetch_all(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load prompt template bound characters"))?;

    let mut seen = HashSet::new();
    let mut bound = Vec::new();
    for row in legacy_rows {
        let character = bound_character_row_from_pg(row);
        seen.insert(character.id);
        bound.push(response_from_bound_character(character)?);
    }

    let scheme_rows = sqlx::query(&format!(
        "{} JOIN prompt_schemes ON (ai_characters.chat_scheme_id = prompt_schemes.id OR ai_characters.diary_scheme_id = prompt_schemes.id OR ai_characters.moment_scheme_id = prompt_schemes.id) \
         WHERE ai_characters.user_id = $1 AND prompt_schemes.template_id = $2",
        select_bound_character_columns()
    ))
    .bind(user.id)
    .bind(template_id)
    .fetch_all(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load prompt template bound characters"))?;

    for row in scheme_rows {
        let character = bound_character_row_from_pg(row);
        if seen.insert(character.id) {
            bound.push(response_from_bound_character(character)?);
        }
    }

    Ok(Json(bound))
}

#[utoipa::path(
    post,
    path = "/api/v1/prompt-schemes",
    tag = "prompts",
    request_body = PromptSchemeCreateRequest,
    responses(
        (status = 201, description = "Prompt scheme created", body = PromptSchemeResponse),
        (status = 400, description = "template_id does not reference a template of the same scope", body = ErrorBody),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 422, description = "Invalid name or scope", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn create_scheme(
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<PromptSchemeCreateRequest>,
) -> Result<(axum::http::StatusCode, Json<PromptSchemeResponse>), ApiError> {
    validate_prompt_scheme_create(&body)?;
    let pool = db_pool(&state)?;
    validate_scheme_template_scope(pool, user.id, &body.scope, body.template_id).await?;
    let row = sqlx::query(
        "INSERT INTO prompt_schemes \
         (id, user_id, name, scope, template_id, is_default) \
         VALUES ($1, $2, $3, $4, $5, FALSE) \
         RETURNING id, created_at, updated_at, user_id, name, scope, template_id, is_default",
    )
    .bind(Uuid::new_v4())
    .bind(user.id)
    .bind(body.name)
    .bind(body.scope)
    .bind(body.template_id)
    .fetch_one(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to create prompt scheme"))?;

    Ok((
        axum::http::StatusCode::CREATED,
        Json(response_from_scheme(
            scheme_row_from_pg(row),
            &HashMap::new(),
        )),
    ))
}

#[utoipa::path(
    get,
    path = "/api/v1/prompt-schemes",
    tag = "prompts",
    params(
        ("scope" = Option<String>, Query, description = "Filter by scope (chat, diary, moment)"),
    ),
    responses(
        (status = 200, description = "Prompt schemes owned by the current user (defaults auto-provisioned), ordered by created_at asc", body = [PromptSchemeResponse]),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn list_schemes(
    State(state): State<AppState>,
    user: AuthUser,
    Query(query): Query<PromptSchemesQuery>,
) -> Result<Json<Vec<PromptSchemeResponse>>, ApiError> {
    let pool = db_pool(&state)?;
    ensure_default_prompt_schemes(pool, user.id).await?;
    let binding_counts = count_scheme_bindings(pool, user.id).await?;
    let mut builder: QueryBuilder<'_, Postgres> = QueryBuilder::new(
        "SELECT id, created_at, updated_at, user_id, name, scope, template_id, is_default \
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

#[utoipa::path(
    get,
    path = "/api/v1/prompt-schemes/{scheme_id}",
    tag = "prompts",
    params(("scheme_id" = Uuid, Path, description = "Scheme id")),
    responses(
        (status = 200, description = "Prompt scheme detail", body = PromptSchemeResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Scheme not found", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn get_scheme(
    Path(scheme_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<PromptSchemeResponse>, ApiError> {
    let pool = db_pool(&state)?;
    let row = sqlx::query(
        "SELECT id, created_at, updated_at, user_id, name, scope, template_id, is_default \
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

#[utoipa::path(
    patch,
    path = "/api/v1/prompt-schemes/{scheme_id}",
    tag = "prompts",
    params(("scheme_id" = Uuid, Path, description = "Scheme id")),
    request_body = PromptSchemeUpdateRequest,
    responses(
        (status = 200, description = "Scheme updated", body = PromptSchemeResponse),
        (status = 400, description = "template_id does not reference a template of the same scope", body = ErrorBody),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 403, description = "Cannot modify a default scheme", body = ErrorBody),
        (status = 404, description = "Scheme not found", body = ErrorBody),
        (status = 422, description = "Invalid name or scope", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn update_scheme(
    Path(scheme_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<PromptSchemeUpdateRequest>,
) -> Result<Json<PromptSchemeResponse>, ApiError> {
    validate_prompt_scheme_update(&body)?;
    let pool = db_pool(&state)?;
    let existing = load_owned_scheme_row(pool, scheme_id, user.id).await?;
    check_scheme_not_default(&existing)?;

    let next_name = body.name.clone().unwrap_or_else(|| existing.name.clone());
    let next_scope = body.scope.clone().unwrap_or_else(|| existing.scope.clone());
    let next_template_id = next_optional_uuid(existing.template_id, body.template_id.clone());
    validate_scheme_template_scope(pool, user.id, &next_scope, next_template_id).await?;

    let row = sqlx::query(
        "UPDATE prompt_schemes SET \
         name = $1, scope = $2, template_id = $3, updated_at = NOW() \
         WHERE id = $4 AND user_id = $5 \
         RETURNING id, created_at, updated_at, user_id, name, scope, template_id, is_default",
    )
    .bind(next_name)
    .bind(next_scope)
    .bind(next_template_id)
    .bind(scheme_id)
    .bind(user.id)
    .fetch_one(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to update prompt scheme"))?;
    let binding_counts = count_scheme_bindings(pool, user.id).await?;

    Ok(Json(response_from_scheme(
        scheme_row_from_pg(row),
        &binding_counts,
    )))
}

#[utoipa::path(
    delete,
    path = "/api/v1/prompt-schemes/{scheme_id}",
    tag = "prompts",
    params(("scheme_id" = Uuid, Path, description = "Scheme id")),
    responses(
        (status = 204, description = "Scheme deleted"),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 403, description = "Cannot delete a default scheme", body = ErrorBody),
        (status = 404, description = "Scheme not found", body = ErrorBody),
        (status = 409, description = "Scheme is still bound to one or more characters", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn delete_scheme(
    Path(scheme_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<axum::http::StatusCode, ApiError> {
    let pool = db_pool(&state)?;
    let existing = load_owned_scheme_row(pool, scheme_id, user.id).await?;
    check_scheme_delete_allowed(&existing)?;
    ensure_scheme_not_bound(pool, scheme_id, user.id).await?;
    sqlx::query("DELETE FROM prompt_schemes WHERE id = $1 AND user_id = $2")
        .bind(scheme_id)
        .bind(user.id)
        .execute(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to delete prompt scheme"))?;
    Ok(axum::http::StatusCode::NO_CONTENT)
}

fn scheme_scope_field(scope: &str) -> Result<&'static str, ApiError> {
    match scope {
        "chat" => Ok("chat_scheme_id"),
        "diary" => Ok("diary_scheme_id"),
        "moment" => Ok("moment_scheme_id"),
        _ => Err(ApiError::internal("Invalid prompt scheme scope")),
    }
}

#[utoipa::path(
    get,
    path = "/api/v1/prompt-schemes/{scheme_id}/bound-characters",
    tag = "prompts",
    params(("scheme_id" = Uuid, Path, description = "Scheme id")),
    responses(
        (status = 200, description = "Characters bound to this scheme in its scope slot", body = [CharacterResponse]),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Scheme not found", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn get_scheme_bound_characters(
    Path(scheme_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Vec<CharacterResponse>>, ApiError> {
    let pool = db_pool(&state)?;
    let scope: String = sqlx::query_scalar(
        "SELECT scope FROM prompt_schemes WHERE id = $1 AND user_id = $2 LIMIT 1",
    )
    .bind(scheme_id)
    .bind(user.id)
    .fetch_optional(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load prompt scheme"))?
    .ok_or_else(|| ApiError::not_found("Prompt Scheme not found"))?;
    let scheme_field = scheme_scope_field(&scope)?;

    let rows = sqlx::query(&format!(
        "{} WHERE ai_characters.user_id = $1 AND ai_characters.{scheme_field} = $2",
        select_bound_character_columns()
    ))
    .bind(user.id)
    .bind(scheme_id)
    .fetch_all(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load prompt scheme bound characters"))?;

    rows.into_iter()
        .map(bound_character_row_from_pg)
        .map(response_from_bound_character)
        .collect::<Result<Vec<_>, _>>()
        .map(Json)
}

#[utoipa::path(
    get,
    path = "/api/v1/model-presets",
    tag = "model-presets",
    params(
        ("preset_type" = Option<String>, Query, description = "Filter by preset type (one of: text, image_generation)"),
    ),
    responses(
        (status = 200, description = "Global, enabled and valid model presets ordered by created_at asc; for the chat model picker", body = [ModelPresetResponse]),
        (status = 400, description = "Unknown preset_type", body = ErrorBody),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn list_model_presets(
    State(state): State<AppState>,
    _user: AuthUser,
    Query(query): Query<ModelPresetsQuery>,
) -> Result<Json<Vec<ModelPresetResponse>>, ApiError> {
    let canonical_filter = query
        .preset_type
        .filter(|value| !value.is_empty())
        .map(|preset_type| resolve_model_preset_request_filter(&preset_type))
        .transpose()
        .map_err(ApiError::bad_request)?;
    let pool = db_pool(&state)?;
    let rows = sqlx::query(
        "SELECT id, created_at, updated_at, user_id, name, provider, base_url, key_hint, \
         model_name, catalog_provider_id, catalog_model_id, (SELECT catalog.context_window \
           FROM model_catalog_models catalog WHERE catalog.provider_id = model_presets.catalog_provider_id \
           AND catalog.model_id = model_presets.catalog_model_id LIMIT 1) AS context_window, \
         max_output_tokens, capabilities, is_enabled, \
         TRUE AS catalog_available, preset_type, input_price_per_million, cache_write_input_price_per_million, \
         cache_read_input_price_per_million, output_price_per_million, is_valid \
         FROM model_presets WHERE user_id IS NULL AND is_enabled = TRUE AND is_valid = TRUE \
           AND (catalog_provider_id IS NULL OR EXISTS ( \
             SELECT 1 FROM model_catalog_models catalog \
             WHERE catalog.provider_id = model_presets.catalog_provider_id \
               AND catalog.model_id = model_presets.catalog_model_id AND catalog.available = TRUE \
           )) ORDER BY created_at",
    )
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

#[utoipa::path(
    get,
    path = "/api/v1/model-presets/{preset_id}",
    tag = "model-presets",
    params(("preset_id" = Uuid, Path, description = "Model preset id")),
    responses(
        (status = 200, description = "Model preset detail", body = ModelPresetResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Model preset not found, disabled, or invalid", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn get_model_preset(
    Path(preset_id): Path<Uuid>,
    State(state): State<AppState>,
    _user: AuthUser,
) -> Result<Json<ModelPresetResponse>, ApiError> {
    let pool = db_pool(&state)?;
    let row = sqlx::query(
        "SELECT id, created_at, updated_at, user_id, name, provider, base_url, key_hint, \
         model_name, catalog_provider_id, catalog_model_id, (SELECT catalog.context_window \
           FROM model_catalog_models catalog WHERE catalog.provider_id = model_presets.catalog_provider_id \
           AND catalog.model_id = model_presets.catalog_model_id LIMIT 1) AS context_window, \
         max_output_tokens, capabilities, is_enabled, \
         TRUE AS catalog_available, preset_type, input_price_per_million, cache_write_input_price_per_million, \
         cache_read_input_price_per_million, output_price_per_million, is_valid \
         FROM model_presets WHERE id = $1 AND user_id IS NULL AND is_enabled = TRUE AND is_valid = TRUE \
           AND (catalog_provider_id IS NULL OR EXISTS ( \
             SELECT 1 FROM model_catalog_models catalog \
             WHERE catalog.provider_id = model_presets.catalog_provider_id \
               AND catalog.model_id = model_presets.catalog_model_id AND catalog.available = TRUE \
           )) LIMIT 1",
    )
    .bind(preset_id)
    .fetch_optional(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load model preset"))?
    .ok_or_else(|| ApiError::not_found("Model Preset not found"))?;

    Ok(Json(response_from_model_preset(model_preset_row_from_pg(
        row,
    ))))
}

pub async fn validate_model_preset(
    Path(preset_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<ModelPresetValidateResponse>, ApiError> {
    let pool = db_pool(&state)?;
    let preset = load_accessible_model_preset_for_validation(pool, user.id, preset_id).await?;
    let encryption_key = encryption_key_from_state(&state)?;
    let api_key = decrypt_api_key(&preset.encrypted_key, &encryption_key)
        .map_err(|_| ApiError::internal("Failed to decrypt model preset credential"))?;
    let result = validate_model_preset_key(&preset, &api_key).await?;

    Ok(Json(ModelPresetValidateResponse {
        id: preset.id,
        is_valid: result.is_valid,
        message: result.message,
    }))
}

async fn load_owned_model_preset_mutation_row(
    pool: &PgPool,
    preset_id: Uuid,
    user_id: Uuid,
) -> Result<ModelPresetMutationRow, ApiError> {
    let row = sqlx::query(
        "SELECT name, provider, base_url, encrypted_key, key_hint, \
                model_name, preset_type, input_price_per_million, \
                cache_write_input_price_per_million, cache_read_input_price_per_million, \
                output_price_per_million \
         FROM model_presets WHERE id = $1 AND user_id = $2 LIMIT 1",
    )
    .bind(preset_id)
    .bind(user_id)
    .fetch_optional(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load model preset"))?
    .ok_or_else(|| ApiError::not_found("Model Preset not found"))?;

    Ok(model_preset_mutation_row_from_pg(row))
}

pub async fn create_model_preset(
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<ModelPresetCreateRequest>,
) -> Result<(axum::http::StatusCode, Json<ModelPresetResponse>), ApiError> {
    validate_model_preset_create(&body)?;
    let preset_type =
        resolve_model_preset_request_filter(&body.preset_type).map_err(ApiError::bad_request)?;
    let encryption_key = encryption_key_from_state(&state)?;
    let encrypted_key = encrypt_api_key(&body.api_key, &encryption_key)
        .map_err(|_| ApiError::internal("Failed to encrypt model preset credential"))?;
    let hint = Some(key_hint(&body.api_key));
    let pool = db_pool(&state)?;

    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to create model preset"))?;
    let row = sqlx::query(
        "INSERT INTO model_presets \
         (id, user_id, name, provider, base_url, encrypted_key, key_hint, model_name, preset_type, \
          input_price_per_million, cache_write_input_price_per_million, \
          cache_read_input_price_per_million, output_price_per_million, is_valid) \
         VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, FALSE) \
         RETURNING id, created_at, updated_at, user_id, name, provider, base_url, key_hint, \
                   model_name, preset_type, input_price_per_million, \
                   cache_write_input_price_per_million, cache_read_input_price_per_million, \
                   output_price_per_million, is_valid",
    )
    .bind(Uuid::new_v4())
    .bind(user.id)
    .bind(&body.name)
    .bind(&body.provider)
    .bind(&body.base_url)
    .bind(&encrypted_key)
    .bind(&hint)
    .bind(&body.model_name)
    .bind(&preset_type)
    .bind(body.input_price_per_million)
    .bind(body.cache_write_input_price_per_million)
    .bind(body.cache_read_input_price_per_million)
    .bind(body.output_price_per_million)
    .fetch_one(&mut *tx)
    .await
    .map_err(|_| ApiError::internal("Failed to create model preset"))?;
    let response = response_from_model_preset(model_preset_row_from_pg(row));
    reprice_model_preset_usage_in_tx(
        &mut tx,
        response.id,
        &pricing_from_model_preset_response(&response),
    )
    .await?;
    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to create model preset"))?;

    Ok((axum::http::StatusCode::CREATED, Json(response)))
}

pub async fn update_model_preset(
    Path(preset_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<ModelPresetUpdateRequest>,
) -> Result<Json<ModelPresetResponse>, ApiError> {
    validate_model_preset_update(&body)?;
    let encryption_key = encryption_key_from_state(&state)?;
    let pool = db_pool(&state)?;
    let current = load_owned_model_preset_mutation_row(pool, preset_id, user.id).await?;
    let plan = build_model_preset_update_plan(&current, &body, &encryption_key)?;

    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to update model preset"))?;
    let row = sqlx::query(
        "UPDATE model_presets \
         SET name = $1, provider = $2, base_url = $3, encrypted_key = $4, key_hint = $5, \
             model_name = $6, preset_type = $7, input_price_per_million = $8, \
             cache_write_input_price_per_million = $9, cache_read_input_price_per_million = $10, \
             output_price_per_million = $11, updated_at = NOW() \
         WHERE id = $12 AND user_id = $13 \
         RETURNING id, created_at, updated_at, user_id, name, provider, base_url, key_hint, \
                   model_name, preset_type, input_price_per_million, \
                   cache_write_input_price_per_million, cache_read_input_price_per_million, \
                   output_price_per_million, is_valid",
    )
    .bind(&plan.name)
    .bind(&plan.provider)
    .bind(&plan.base_url)
    .bind(&plan.encrypted_key)
    .bind(&plan.key_hint)
    .bind(&plan.model_name)
    .bind(&plan.preset_type)
    .bind(plan.input_price_per_million)
    .bind(plan.cache_write_input_price_per_million)
    .bind(plan.cache_read_input_price_per_million)
    .bind(plan.output_price_per_million)
    .bind(preset_id)
    .bind(user.id)
    .fetch_optional(&mut *tx)
    .await
    .map_err(|_| ApiError::internal("Failed to update model preset"))?
    .ok_or_else(|| ApiError::not_found("Model Preset not found"))?;
    let response = response_from_model_preset(model_preset_row_from_pg(row));
    reprice_model_preset_usage_in_tx(&mut tx, response.id, &pricing_from_model_preset_plan(&plan))
        .await?;
    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to update model preset"))?;

    Ok(Json(response))
}

pub async fn delete_model_preset(
    Path(preset_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<axum::http::StatusCode, ApiError> {
    let pool = db_pool(&state)?;
    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to delete model preset"))?;
    let result = sqlx::query("DELETE FROM model_presets WHERE id = $1 AND user_id = $2")
        .bind(preset_id)
        .bind(user.id)
        .execute(&mut *tx)
        .await
        .map_err(|_| ApiError::internal("Failed to delete model preset"))?;
    if result.rows_affected() == 0 {
        return Err(ApiError::not_found("Model Preset not found"));
    }
    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to delete model preset"))?;

    Ok(axum::http::StatusCode::NO_CONTENT)
}

#[utoipa::path(
    get,
    path = "/api/v1/settings/models",
    tag = "settings",
    responses(
        (status = 200, description = "Effective model assignments for all configurable task types (main_chat, diary, moment, vision)", body = [SettingsModelResponse]),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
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
            .collect::<Result<Vec<_>, _>>()?,
    ))
}

#[utoipa::path(
    get,
    path = "/api/v1/settings/models/{task_type}",
    tag = "settings",
    params(("task_type" = String, Path, description = "One of: main_chat, diary, moment, vision")),
    responses(
        (status = 200, description = "Effective model assignment for the task; model is null when nothing usable is configured", body = SettingsModelResponse),
        (status = 400, description = "Unknown task_type", body = ErrorBody),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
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
    )?))
}

#[utoipa::path(
    patch,
    path = "/api/v1/settings/models/{task_type}",
    tag = "settings",
    params(("task_type" = String, Path, description = "One of: main_chat, diary, moment, vision")),
    request_body = SettingsModelUpdateRequest,
    responses(
        (status = 200, description = "Saved effective task model assignment and parameters", body = SettingsModelResponse),
        (status = 400, description = "Invalid task or unavailable model assignment", body = ErrorBody),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Selected model preset is not accessible", body = ErrorBody),
        (status = 422, description = "Invalid assignment or unsupported generation parameters", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn update_settings_model(
    Path(path): Path<SettingsModelsPath>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<SettingsModelUpdateRequest>,
) -> Result<Json<SettingsModelResponse>, ApiError> {
    if !SETTINGS_MODEL_TASK_TYPES.contains(&path.task_type.as_str()) {
        return Err(invalid_task_type_error());
    }
    validate_settings_model_assignment(&body)?;

    let pool = db_pool(&state)?;
    let (selected_preset_id, validation_preset_id) = match body.assignment_mode.as_str() {
        "custom" => {
            let preset_id = body
                .model_preset_id
                .expect("validated custom assignment includes preset id");
            (Some(preset_id), preset_id)
        }
        "follow_admin" => {
            let preset_id: Uuid = sqlx::query_scalar(
                "SELECT model_preset_id FROM admin_model_task_defaults WHERE task_type = $1 LIMIT 1",
            )
            .bind(&path.task_type)
            .fetch_optional(pool)
            .await
            .map_err(|_| ApiError::internal("Failed to load admin model default"))?
            .ok_or_else(|| ApiError::bad_request("Admin default is not configured for this task"))?;
            (None, preset_id)
        }
        _ => unreachable!("assignment_mode is validated before db access"),
    };
    let preset = load_accessible_model_preset(pool, user.id, validation_preset_id).await?;
    validate_settings_model_preset_matches_task(&path.task_type, &preset)?;
    validate_settings_generation_config(&preset, &body.generation_config)?;

    sqlx::query(
        "INSERT INTO user_model_profiles \
         (id, user_id, task_type, model_preset_id, temperature, top_p, max_tokens, \
          reasoning_effort, thinking_mode, selection_invalidated_at) \
         VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, NULL) \
         ON CONFLICT (user_id, task_type) DO UPDATE SET \
          model_preset_id = EXCLUDED.model_preset_id, temperature = EXCLUDED.temperature, \
          top_p = EXCLUDED.top_p, max_tokens = EXCLUDED.max_tokens, \
          reasoning_effort = EXCLUDED.reasoning_effort, thinking_mode = EXCLUDED.thinking_mode, \
          selection_invalidated_at = NULL, updated_at = NOW()",
    )
    .bind(Uuid::new_v4())
    .bind(user.id)
    .bind(&path.task_type)
    .bind(selected_preset_id)
    .bind(body.generation_config.temperature)
    .bind(body.generation_config.top_p)
    .bind(body.generation_config.max_tokens)
    .bind(&body.generation_config.reasoning_effort)
    .bind(&body.generation_config.thinking_mode)
    .execute(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to apply settings model profile"))?;

    let (profiles_by_task, defaults_by_task, presets_by_id) =
        load_settings_model_context(pool, user.id).await?;
    let response = response_from_settings_model(
        &path.task_type,
        profiles_by_task.get(&path.task_type),
        defaults_by_task.get(&path.task_type),
        &presets_by_id,
    )?;
    Ok(Json(response))
}

#[cfg(test)]
mod tests {
    use std::collections::HashMap;

    use axum::{Json, extract::Query};
    use chrono::{DateTime, Utc};
    use uuid::Uuid;

    #[test]
    fn scope_template_resolution_query_encodes_binding_fallback_chain() {
        let query = scope_prompt_template_resolution_query();
        // 与 chat 版同构,但 scope 走 $4 参数(diary / moment / 未来扩展)。
        assert!(query.contains("FROM prompt_templates t"));
        assert!(query.contains("t.user_id = $3 AND t.scope = $4"));
        assert!(query.contains("FROM prompt_schemes s"));
        assert!(query.contains("s.id = $1"));
        assert!(query.contains("$2"));
        assert!(query.contains("d.is_default"));
        assert!(query.contains("dt.is_default"));
        assert!(query.contains("COALESCE"));
    }

    #[test]
    fn seed_scope_variables_blanks_declared_variables_for_scope() {
        let context = seed_scope_variables("moment");
        // 目录声明了 moment scope 的已知变量全部置空(渲染为空串而非 {{...}})。
        assert_eq!(context["system"].get("date"), Some(&String::new()));
        assert_eq!(context["user"].get("username"), Some(&String::new()));
        assert_eq!(context["memory"].get("chat_hits"), Some(&String::new()));
        assert_eq!(context["chat"].get("current_input"), Some(&String::new()));
        // diary scope 同样覆盖(unified scopes)。
        let diary = seed_scope_variables("diary");
        assert_eq!(diary["memory"].get("chat_hits"), Some(&String::new()));
    }

    #[test]
    fn rendered_template_sections_splits_and_skips_empty() {
        let blocks = vec![
            RenderPreviewBlock {
                block_id: Uuid::new_v4(),
                role: "system".to_string(),
                title: "a".to_string(),
                content: "你是发朋友圈的伙伴。".to_string(),
                segments: vec![],
            },
            RenderPreviewBlock {
                block_id: Uuid::new_v4(),
                role: "system".to_string(),
                title: "blank".to_string(),
                content: "   ".to_string(),
                segments: vec![],
            },
            RenderPreviewBlock {
                block_id: Uuid::new_v4(),
                role: "user".to_string(),
                title: "b".to_string(),
                content: "口吻:轻快".to_string(),
                segments: vec![],
            },
        ];
        let sections = rendered_template_sections(blocks);
        assert_eq!(sections.system, vec!["你是发朋友圈的伙伴。".to_string()]);
        assert_eq!(
            sections.role_blocks,
            vec![("user".to_string(), "口吻:轻快".to_string())]
        );
    }

    use super::{
        ACCESSIBLE_MODEL_PRESET_SQL, AdminModelTaskDefaultRow, BoundCharacterRow,
        CREATE_PROMPT_TEMPLATE_SQL, CharacterTemplateBindingRow, ModelPresetCreateRequest,
        ModelPresetMutationRow, ModelPresetRow, ModelPresetUpdateRequest, ModelPresetValidationRow,
        ModelPresetsQuery, NullablePatchField, PromptBlockCreateRequest, PromptBlockRow,
        PromptBlockUpdateRequest, PromptSchemeCreateRequest, PromptSchemeRow,
        PromptSchemeUpdateRequest, PromptSchemesQuery, PromptTemplateCreateRequest,
        PromptTemplateRow, PromptTemplateUpdateRequest, PromptTemplatesQuery, PromptVariablesQuery,
        RenderPreviewBlock, RenderPreviewInputBlock, RenderPreviewRequest,
        SettingsGenerationConfig, SettingsModelProfileRow, SettingsModelUpdateRequest,
        SettingsModelsPath, UPDATE_PROMPT_TEMPLATE_SQL, build_model_preset_update_plan,
        chat_recent_messages_count, count_scheme_bindings_from_rows,
        count_template_bindings_from_rows, create_block, create_model_preset, create_scheme,
        create_template, default_prompt_template_definitions, default_scheme_name, delete_block,
        delete_model_preset, delete_scheme, delete_template, get_scheme_bound_characters,
        get_template_bound_characters, list_model_presets, list_schemes, list_settings_models,
        list_template_blocks, list_templates, list_variables, render_preview,
        render_preview_prep_response, rendered_template_sections, response_from_block,
        response_from_bound_character, response_from_model_preset, response_from_scheme,
        response_from_settings_model, response_from_template, scheme_scope_field,
        scope_prompt_template_resolution_query, seed_scope_variables,
        select_bound_character_columns, update_block, update_model_preset, update_scheme,
        update_settings_model, update_template, validate_default_template_update,
        validate_model_preset, validate_model_preset_create, validate_model_preset_key,
        validate_model_preset_update, validate_prompt_block_create, validate_prompt_block_update,
        validate_prompt_scheme_create, validate_prompt_scheme_update,
        validate_prompt_template_create, validate_prompt_template_update,
        validate_settings_model_assignment, validate_settings_model_preset_matches_task,
    };
    use crate::{
        app::AppState, prompt_default_scaffolding_contracts, prompt_variable_catalog_contracts,
        public_api::middleware::AuthUser,
    };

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

    fn state_with_encryption_key() -> AppState {
        let mut state = AppState::test_stub();
        state.encryption_key_b64 = Some("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=".to_string());
        state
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
            is_default: false,
        }
    }

    #[test]
    fn prompt_default_definitions_match_candidate_scaffolding_contracts() {
        let definitions =
            default_prompt_template_definitions().expect("default prompt config should parse");
        let contracts = prompt_default_scaffolding_contracts();

        assert_eq!(definitions.len(), contracts.templates.len());
        assert_eq!(definitions.len(), contracts.schemes.len());

        for contract in &contracts.templates {
            let definition = definitions
                .iter()
                .find(|definition| definition.scope == contract.scope)
                .expect("definition should exist for contract scope");
            assert_eq!(definition.name, contract.name);
            assert_eq!(definition.blocks.len() as i32, contract.block_count);
            assert_eq!(
                definition
                    .blocks
                    .iter()
                    .map(|block| block.title.clone())
                    .collect::<Vec<_>>(),
                contract.block_titles
            );
        }

        for contract in &contracts.schemes {
            let definition = definitions
                .iter()
                .find(|definition| definition.scope == contract.scope)
                .expect("definition should exist for scheme contract scope");
            assert_eq!(default_scheme_name(definition), contract.name);
            assert_eq!(definition.scope, contract.template_scope);
            assert_eq!(definition.name, contract.template_name);
        }
    }

    fn model_preset_row(user_id: Option<Uuid>, preset_type: &str) -> ModelPresetRow {
        let (provider, model_name) = match preset_type {
            "image" | "image_generation" => ("novelai", "nai-diffusion-4-5-full"),
            _ => ("openai", "gpt-5.6-terra"),
        };
        ModelPresetRow {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000000081").expect("uuid should parse"),
            created_at: ts("2026-02-02T00:00:00Z"),
            updated_at: ts("2026-02-02T00:00:00Z"),
            user_id,
            name: "My Preset".to_string(),
            provider: provider.to_string(),
            base_url: None,
            key_hint: Some("nk-a...4567".to_string()),
            model_name: model_name.to_string(),
            catalog_provider_id: None,
            catalog_model_id: None,
            context_window: None,
            max_output_tokens: 65_535,
            capabilities: serde_json::json!({"temperature": true, "top_p": true, "reasoning": true, "thinking": true, "reasoning_options": ["low", "medium", "high"]}),
            is_enabled: true,
            catalog_available: true,
            preset_type: preset_type.to_string(),
            input_price_per_million: 0.0,
            cache_write_input_price_per_million: 0.0,
            cache_read_input_price_per_million: 0.0,
            output_price_per_million: 0.0,
            is_valid: true,
        }
    }

    fn model_preset_mutation_row() -> ModelPresetMutationRow {
        ModelPresetMutationRow {
            name: "My Preset".to_string(),
            provider: "openai".to_string(),
            base_url: None,
            encrypted_key: "old-encrypted-key".to_string(),
            key_hint: Some("sk-o...lddd".to_string()),
            model_name: "gpt-5.6-terra".to_string(),
            preset_type: "text".to_string(),
            input_price_per_million: 1.0,
            cache_write_input_price_per_million: 2.0,
            cache_read_input_price_per_million: 0.5,
            output_price_per_million: 4.0,
        }
    }

    fn model_preset_validation_row(
        provider: &str,
        base_url: Option<&str>,
    ) -> ModelPresetValidationRow {
        ModelPresetValidationRow {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000000081").expect("uuid should parse"),
            provider: provider.to_string(),
            base_url: base_url.map(str::to_string),
            encrypted_key: "cipher-text".to_string(),
        }
    }

    fn settings_profile_row(preset_id: Uuid) -> SettingsModelProfileRow {
        SettingsModelProfileRow {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000000040").expect("uuid should parse"),
            created_at: ts("2026-01-01T00:00:00Z"),
            updated_at: ts("2026-01-01T00:00:00Z"),
            task_type: "main_chat".to_string(),
            model_preset_id: Some(preset_id),
            temperature: None,
            top_p: None,
            max_tokens: 65_535,
            reasoning_effort: None,
            thinking_mode: "auto".to_string(),
            selection_invalidated_at: None,
        }
    }

    fn admin_default_row(preset_id: Uuid) -> AdminModelTaskDefaultRow {
        AdminModelTaskDefaultRow {
            task_type: "main_chat".to_string(),
            model_preset_id: preset_id,
        }
    }

    fn bound_character_row() -> BoundCharacterRow {
        BoundCharacterRow {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000000091").expect("uuid should parse"),
            created_at: ts("2026-03-03T00:00:00Z"),
            updated_at: ts("2026-03-03T00:00:00Z"),
            name: "Bound Character".to_string(),
            avatar_url: Some("https://example.test/avatar.png".to_string()),
            is_default: false,
            memory_enabled: true,
            prompt_template_id: Some(
                Uuid::parse_str("00000000-0000-0000-0000-000000000020").expect("uuid should parse"),
            ),
            diary_template_id: None,
            moment_template_id: None,
            chat_scheme_id: Some(
                Uuid::parse_str("00000000-0000-0000-0000-000000000061").expect("uuid should parse"),
            ),
            diary_scheme_id: None,
            moment_scheme_id: None,
            diary_enabled: true,
            diary_auto_rule: serde_json::json!({"time": "23:00"}),
            moment_enabled: true,
            moment_auto_rule: serde_json::json!({
                "mode": "fixed_time",
                "daily_max_posts": 1,
                "fixed_time": {"time": "20:00"},
                "probability": {"interval_minutes": 60, "probability": 0.3},
                "random_window": {"start_time": "09:00", "end_time": "22:00", "posts_per_day": 1}
            }),
            festivals_enabled: true,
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
    async fn prompt_variables_public_handler_prep_ignores_legacy_scope_like_current() {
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
    fn prompt_bound_character_public_handler_prep_matches_character_response_shape() {
        let response =
            response_from_bound_character(bound_character_row()).expect("character should shape");

        assert_eq!(response.name, "Bound Character");
        assert_eq!(
            response.prompt_template_id.unwrap().to_string(),
            "00000000-0000-0000-0000-000000000020"
        );
        assert_eq!(
            response.chat_scheme_id.unwrap().to_string(),
            "00000000-0000-0000-0000-000000000061"
        );
        assert!(response.memory_enabled);
    }

    #[test]
    fn prompt_bound_character_public_handler_prep_uses_scope_specific_scheme_columns() {
        assert_eq!(
            scheme_scope_field("chat").expect("chat scope"),
            "chat_scheme_id"
        );
        assert_eq!(
            scheme_scope_field("diary").expect("diary scope"),
            "diary_scheme_id"
        );
        assert_eq!(
            scheme_scope_field("moment").expect("moment scope"),
            "moment_scheme_id"
        );
        assert_eq!(
            scheme_scope_field("invalid")
                .expect_err("invalid scope")
                .detail,
            "Invalid prompt scheme scope"
        );

        let columns = select_bound_character_columns();
        assert!(columns.contains("FROM ai_characters"));
        assert!(columns.contains("prompt_template_id"));
        assert!(columns.contains("chat_scheme_id"));
        assert!(columns.contains("memory_enabled"));
    }

    #[test]
    fn model_preset_public_handler_prep_matches_read_contract_shape() {
        let response = response_from_model_preset(model_preset_row(None, "image_generation"));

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
        let response = response_from_model_preset(model_preset_row(Some(user_id), "text"));

        assert_eq!(response.preset_type, "text");
        assert!(!response.is_global);
    }

    #[test]
    fn model_preset_write_sidecar_validates_payload_like_current_schema() {
        let err = validate_model_preset_create(&ModelPresetCreateRequest {
            name: "".to_string(),
            provider: "openai".to_string(),
            base_url: None,
            api_key: "sk-test".to_string(),
            model_name: "gpt-5.6-terra".to_string(),
            preset_type: "text".to_string(),
            input_price_per_million: 0.0,
            cache_write_input_price_per_million: 0.0,
            cache_read_input_price_per_million: 0.0,
            output_price_per_million: 0.0,
        })
        .expect_err("empty name should be rejected");
        assert_eq!(err.status, axum::http::StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "name must be between 1 and 100 characters");

        let err = validate_model_preset_update(&ModelPresetUpdateRequest {
            output_price_per_million: Some(-1.0),
            ..ModelPresetUpdateRequest::default()
        })
        .expect_err("negative pricing should be rejected");
        assert_eq!(err.status, axum::http::StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(
            err.detail,
            "output_price_per_million must be greater than or equal to 0"
        );
    }

    #[test]
    fn model_preset_update_plan_preserves_user_scoped_secret_write_shape() {
        let current = model_preset_mutation_row();
        let plan = build_model_preset_update_plan(
            &current,
            &ModelPresetUpdateRequest {
                name: Some("Renamed Preset".to_string()),
                base_url: Some("https://api.example.com/v1".to_string()),
                api_key: Some("sk-new-secret".to_string()),
                preset_type: Some("text".to_string()),
                output_price_per_million: Some(8.0),
                ..ModelPresetUpdateRequest::default()
            },
            "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        )
        .expect("valid update plan should build");

        assert_eq!(plan.name, "Renamed Preset");
        assert_eq!(plan.base_url.as_deref(), Some("https://api.example.com/v1"));
        assert_eq!(plan.preset_type, "text");
        assert_eq!(plan.output_price_per_million, 8.0);
        assert_eq!(plan.key_hint.as_deref(), Some("sk-n...cret"));
        assert_ne!(plan.encrypted_key, current.encrypted_key);
    }

    #[tokio::test]
    async fn model_preset_validate_gateway_preserves_security_plan_semantics() {
        let private_base_url = validate_model_preset_key(
            &model_preset_validation_row("openai", Some("https://127.0.0.1:4000/v1")),
            "sk-test",
        )
        .await
        .expect("private base_url should return a validation response");
        assert_eq!(
            private_base_url.message,
            "Custom base_url validation blocks localhost and private network targets"
        );
        assert!(!private_base_url.is_valid);

        let unsupported =
            validate_model_preset_key(&model_preset_validation_row("custom", None), "sk-test")
                .await
                .expect("unsupported provider should not probe network");
        assert_eq!(
            unsupported.message,
            "Validation not supported for this provider"
        );
        assert!(unsupported.is_valid);
    }

    #[tokio::test]
    async fn model_preset_validate_gateway_valid_request_reaches_db_pool_boundary() {
        let err = validate_model_preset(
            axum::extract::Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000081").expect("uuid should parse"),
            ),
            axum::extract::State(AppState::test_stub()),
            sample_user(),
        )
        .await
        .expect_err(
            "valid validate request should reach db pool boundary through the gateway-routed handler",
        );

        assert_eq!(err.status, axum::http::StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn model_preset_create_gateway_valid_request_reaches_db_pool_boundary() {
        let err = create_model_preset(
            axum::extract::State(state_with_encryption_key()),
            sample_user(),
            Json(ModelPresetCreateRequest {
                name: "User Chat".to_string(),
                provider: "openai".to_string(),
                base_url: None,
                api_key: "sk-test".to_string(),
                model_name: "gpt-5.6-terra".to_string(),
                preset_type: "text".to_string(),
                input_price_per_million: 0.0,
                cache_write_input_price_per_million: 0.0,
                cache_read_input_price_per_million: 0.0,
                output_price_per_million: 0.0,
            }),
        )
        .await
        .expect_err("valid create should reach db pool boundary");

        assert_eq!(err.status, axum::http::StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn model_preset_update_gateway_valid_request_reaches_db_pool_boundary() {
        let err = update_model_preset(
            axum::extract::Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000081").expect("uuid should parse"),
            ),
            axum::extract::State(state_with_encryption_key()),
            sample_user(),
            Json(ModelPresetUpdateRequest {
                name: Some("Renamed".to_string()),
                ..ModelPresetUpdateRequest::default()
            }),
        )
        .await
        .expect_err("valid update should reach db pool boundary");

        assert_eq!(err.status, axum::http::StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn model_preset_delete_gateway_valid_request_reaches_db_pool_boundary() {
        let err = delete_model_preset(
            axum::extract::Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000081").expect("uuid should parse"),
            ),
            axum::extract::State(AppState::test_stub()),
            sample_user(),
        )
        .await
        .expect_err("valid delete should reach db pool boundary");

        assert_eq!(err.status, axum::http::StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[test]
    fn settings_model_public_handler_prep_matches_follow_admin_shape() {
        let preset = model_preset_row(None, "text");
        let mut presets = HashMap::new();
        presets.insert(preset.id, preset.clone());
        let admin_default = admin_default_row(preset.id);

        let response =
            response_from_settings_model("main_chat", None, Some(&admin_default), &presets)
                .expect("follow-admin response should be valid");

        assert_eq!(response.assignment_mode, "follow_admin");
        assert_eq!(response.provider.as_deref(), Some("openai"));
        assert_eq!(response.effective_preset_id, Some(preset.id));
        assert!(response.is_admin_default_configured);
    }

    #[test]
    fn settings_model_public_handler_prep_matches_custom_preset_shape() {
        let preset = model_preset_row(None, "text");
        let profile = settings_profile_row(preset.id);
        let mut presets = HashMap::new();
        presets.insert(preset.id, preset.clone());
        let admin_default = admin_default_row(preset.id);

        let response = response_from_settings_model(
            "main_chat",
            Some(&profile),
            Some(&admin_default),
            &presets,
        )
        .expect("custom response should reference a preset");

        assert_eq!(response.assignment_mode, "custom");
        assert_eq!(response.provider.as_deref(), Some("openai"));
        assert_eq!(response.model.as_deref(), Some("gpt-5.6-terra"));
        assert_eq!(response.effective_preset_name.as_deref(), Some("My Preset"));
    }

    #[test]
    fn settings_model_write_sidecar_validators_match_current_schema_bounds() {
        validate_settings_model_assignment(&SettingsModelUpdateRequest {
            assignment_mode: "custom".to_string(),
            model_preset_id: Some(
                Uuid::parse_str("00000000-0000-0000-0000-000000000081").expect("uuid should parse"),
            ),
            generation_config: SettingsGenerationConfig::default(),
        })
        .expect("custom assignment with preset id is valid");
        validate_settings_model_assignment(&SettingsModelUpdateRequest {
            assignment_mode: "follow_admin".to_string(),
            model_preset_id: None,
            generation_config: SettingsGenerationConfig::default(),
        })
        .expect("follow-admin assignment without preset id is valid");

        assert_eq!(
            validate_settings_model_assignment(&SettingsModelUpdateRequest {
                assignment_mode: "custom".to_string(),
                model_preset_id: None,
                generation_config: SettingsGenerationConfig::default(),
            })
            .expect_err("custom assignment requires preset id")
            .detail,
            "model_preset_id is required when assignment_mode=custom"
        );
        assert_eq!(
            validate_settings_model_assignment(&SettingsModelUpdateRequest {
                assignment_mode: "follow_admin".to_string(),
                model_preset_id: Some(
                    Uuid::parse_str("00000000-0000-0000-0000-000000000081")
                        .expect("uuid should parse"),
                ),
                generation_config: SettingsGenerationConfig::default(),
            })
            .expect_err("follow-admin assignment rejects preset id")
            .detail,
            "model_preset_id must be null when assignment_mode=follow_admin"
        );
        assert_eq!(
            validate_settings_model_assignment(&SettingsModelUpdateRequest {
                assignment_mode: "manual".to_string(),
                model_preset_id: None,
                generation_config: SettingsGenerationConfig::default(),
            })
            .expect_err("unknown assignment mode should fail")
            .detail,
            "assignment_mode must be custom or follow_admin"
        );
    }

    #[test]
    fn settings_model_write_sidecar_validates_task_preset_compatibility() {
        assert_eq!(super::SETTINGS_MODEL_TASK_TYPES.len(), 4);
        assert!(super::SETTINGS_MODEL_TASK_TYPES.contains(&"vision"));
        let mut chat_preset = model_preset_row(None, "text");
        chat_preset.provider = "openai".to_string();
        chat_preset.model_name = "gpt-5.6-terra".to_string();
        validate_settings_model_preset_matches_task("main_chat", &chat_preset)
            .expect("main chat task accepts text preset");
        validate_settings_model_preset_matches_task("vision", &chat_preset)
            .expect("vision task accepts text preset");

        let mut text_preset = model_preset_row(None, "text");
        text_preset.provider = "openai".to_string();
        text_preset.model_name = "gpt-5.6-terra".to_string();
        let err = validate_settings_model_preset_matches_task("image_generation", &text_preset)
            .expect_err("image_generation task rejects text preset");
        assert_eq!(
            err.detail,
            "Task image_generation requires a image_generation preset, got text"
        );
    }

    #[test]
    fn prompt_render_preview_public_handler_prep_matches_segment_shape() {
        let mut context = HashMap::new();
        context.insert(
            "user".to_string(),
            HashMap::from([("username".to_string(), "alice".to_string())]),
        );
        let variables = HashMap::from([
            ("chat.current_input".to_string(), "hello".to_string()),
            ("bad_key".to_string(), "ignored".to_string()),
        ]);
        let response = render_preview_prep_response(
            vec![
                RenderPreviewInputBlock {
                    block_id: Uuid::parse_str("00000000-0000-0000-0000-000000000091")
                        .expect("uuid should parse"),
                    role: "system".to_string(),
                    title: "disabled".to_string(),
                    content: "disabled".to_string(),
                    enabled: false,
                    order_no: 0,
                },
                RenderPreviewInputBlock {
                    block_id: Uuid::parse_str("00000000-0000-0000-0000-000000000094")
                        .expect("uuid should parse"),
                    role: "system".to_string(),
                    title: "earlier".to_string(),
                    content: "Earlier={{user.username}}".to_string(),
                    enabled: true,
                    order_no: -1,
                },
                RenderPreviewInputBlock {
                    block_id: Uuid::parse_str("00000000-0000-0000-0000-000000000092")
                        .expect("uuid should parse"),
                    role: "user".to_string(),
                    title: "enabled".to_string(),
                    content: "U={{user.username}} CI={{chat.current_input}} M={{memory.chat_hits}}"
                        .to_string(),
                    enabled: true,
                    order_no: 1,
                },
            ],
            context,
            &variables,
        );

        assert_eq!(response.rendered_blocks.len(), 2);
        assert_eq!(response.rendered_blocks[0].title, "earlier");
        let block = &response.rendered_blocks[1];
        assert_eq!(block.content, "U=alice CI=hello M={{memory.chat_hits}}");
        assert_eq!(
            response.total_chars,
            response
                .rendered_blocks
                .iter()
                .map(|block| block.content.chars().count())
                .sum::<usize>()
        );
        let resolved_keys: Vec<_> = block
            .segments
            .iter()
            .filter(|segment| segment.kind == "resolved_variable")
            .filter_map(|segment| segment.full_key.as_deref())
            .collect();
        assert_eq!(resolved_keys, vec!["user.username", "chat.current_input"]);
        let unresolved_keys: Vec<_> = block
            .segments
            .iter()
            .filter(|segment| segment.kind == "unresolved_variable")
            .filter_map(|segment| segment.full_key.as_deref())
            .collect();
        assert_eq!(unresolved_keys, vec!["memory.chat_hits"]);
    }

    #[test]
    fn prompt_render_preview_public_handler_prep_supports_parameterized_variables() {
        let context = HashMap::from([("chat".to_string(), HashMap::new())]);
        let variables = HashMap::from([("chat.recent_messages".to_string(), "recent".to_string())]);
        let response = render_preview_prep_response(
            vec![RenderPreviewInputBlock {
                block_id: Uuid::parse_str("00000000-0000-0000-0000-000000000093")
                    .expect("uuid should parse"),
                role: "system".to_string(),
                title: "parameterized".to_string(),
                content: "R={{chat.recent_messages(count=3)}}".to_string(),
                enabled: true,
                order_no: 0,
            }],
            context,
            &variables,
        );

        assert_eq!(response.rendered_blocks[0].content, "R=recent");
        assert_eq!(
            response.rendered_blocks[0].segments[1].full_key.as_deref(),
            Some("chat.recent_messages")
        );
    }

    fn recent_messages_block(content: &str, enabled: bool) -> RenderPreviewInputBlock {
        RenderPreviewInputBlock {
            block_id: Uuid::new_v4(),
            role: "system".to_string(),
            title: "recent".to_string(),
            content: content.to_string(),
            enabled,
            order_no: 0,
        }
    }

    #[test]
    fn chat_recent_messages_count_defaults_parses_and_clamps() {
        assert_eq!(chat_recent_messages_count(&[]), 10);
        assert_eq!(
            chat_recent_messages_count(&[recent_messages_block("{{chat.recent_messages}}", true)]),
            10
        );
        assert_eq!(
            chat_recent_messages_count(&[recent_messages_block(
                "{{chat.recent_messages(count=3)}}",
                true
            )]),
            3
        );
        // Disabled blocks do not contribute parameters.
        assert_eq!(
            chat_recent_messages_count(&[recent_messages_block(
                "{{chat.recent_messages(count=3)}}",
                false
            )]),
            10
        );
        // Later occurrences override earlier ones.
        assert_eq!(
            chat_recent_messages_count(&[
                recent_messages_block("{{chat.recent_messages(count=3)}}", true),
                recent_messages_block("{{chat.recent_messages(count=7)}}", true),
            ]),
            7
        );
        // Invalid values fall back to the default; huge values clamp to the
        // catalog contract maximum.
        assert_eq!(
            chat_recent_messages_count(&[recent_messages_block(
                "{{chat.recent_messages(count=abc)}}",
                true
            )]),
            10
        );
        assert_eq!(
            chat_recent_messages_count(&[recent_messages_block(
                "{{chat.recent_messages(count=9999)}}",
                true
            )]),
            100
        );
        assert_eq!(
            chat_recent_messages_count(&[recent_messages_block(
                "{{chat.recent_messages(count=0)}}",
                true
            )]),
            1
        );
    }

    #[test]
    fn prompt_render_preview_public_handler_prep_keeps_non_current_regex_placeholders_as_text() {
        let context = HashMap::from([
            (
                "user".to_string(),
                HashMap::from([("username".to_string(), "alice".to_string())]),
            ),
            (
                "custom".to_string(),
                HashMap::from([("名字".to_string(), "名称".to_string())]),
            ),
        ]);
        let variables = HashMap::new();
        let raw = "A={{ user.username }} B={{user.username(unclosed}} C={{user.username()}} D={{custom.名字}}";
        let response = render_preview_prep_response(
            vec![RenderPreviewInputBlock {
                block_id: Uuid::parse_str("00000000-0000-0000-0000-000000000095")
                    .expect("uuid should parse"),
                role: "system".to_string(),
                title: "regex-boundary".to_string(),
                content: raw.to_string(),
                enabled: true,
                order_no: 0,
            }],
            context,
            &variables,
        );

        let block = &response.rendered_blocks[0];
        assert_eq!(
            block.content,
            "A={{ user.username }} B={{user.username(unclosed}} C=alice D=名称"
        );
        assert_eq!(
            block
                .segments
                .iter()
                .filter(|segment| segment.kind == "resolved_variable")
                .count(),
            2
        );
        assert_eq!(
            block
                .segments
                .last()
                .and_then(|segment| segment.full_key.as_deref()),
            Some("custom.名字")
        );
    }

    #[test]
    fn prompt_template_write_sidecar_validators_match_current_schema_bounds() {
        validate_prompt_template_create(&PromptTemplateCreateRequest {
            name: "Chat Template".to_string(),
            scope: "chat".to_string(),
            character_id: None,
        })
        .expect("valid template create request should pass");

        assert_eq!(
            validate_prompt_template_create(&PromptTemplateCreateRequest {
                name: "".to_string(),
                scope: "chat".to_string(),
                character_id: None,
            })
            .expect_err("empty name should fail")
            .detail,
            "name must be between 1 and 100 characters"
        );
        assert_eq!(
            validate_prompt_template_update(&PromptTemplateUpdateRequest {
                scope: Some("invalid".to_string()),
                ..PromptTemplateUpdateRequest::default()
            })
            .expect_err("invalid scope should fail")
            .detail,
            "scope must match pattern ^(chat|diary|moment)$"
        );
    }

    #[test]
    fn prompt_default_template_write_sidecar_blocks_identity_fields_only() {
        let default_template = PromptTemplateRow {
            is_default: true,
            ..template_row()
        };

        validate_default_template_update(
            &default_template,
            &PromptTemplateUpdateRequest::default(),
        )
        .expect("an empty default-template update remains valid");

        let err = validate_default_template_update(
            &default_template,
            &PromptTemplateUpdateRequest {
                name: Some("Renamed".to_string()),
                scope: Some("diary".to_string()),
                character_id: NullablePatchField::Null,
            },
        )
        .expect_err("default template identity fields should be blocked");

        assert_eq!(err.status, axum::http::StatusCode::FORBIDDEN);
        assert_eq!(
            err.detail,
            "Cannot modify default template fields: character_id, name, scope"
        );
    }

    #[test]
    fn prompt_block_write_sidecar_validators_match_current_schema_bounds() {
        validate_prompt_block_create(&PromptBlockCreateRequest {
            role: "system".to_string(),
            title: "Persona".to_string(),
            content: "You are helpful.".to_string(),
            enabled: true,
            order_no: 0,
        })
        .expect("valid block create request should pass");

        assert_eq!(
            validate_prompt_block_create(&PromptBlockCreateRequest {
                role: "tool".to_string(),
                title: "Persona".to_string(),
                content: "You are helpful.".to_string(),
                enabled: true,
                order_no: 0,
            })
            .expect_err("invalid role should fail")
            .detail,
            "role must match pattern ^(system|user|assistant)$"
        );
        assert_eq!(
            validate_prompt_block_create(&PromptBlockCreateRequest {
                role: "system".to_string(),
                title: "".to_string(),
                content: "You are helpful.".to_string(),
                enabled: true,
                order_no: 0,
            })
            .expect_err("empty title should fail")
            .detail,
            "title must be between 1 and 100 characters"
        );
        assert_eq!(
            validate_prompt_block_update(&PromptBlockUpdateRequest {
                role: Some("tool".to_string()),
                ..PromptBlockUpdateRequest::default()
            })
            .expect_err("invalid update role should fail")
            .detail,
            "role must match pattern ^(system|user|assistant)$"
        );
        assert_eq!(
            validate_prompt_block_update(&PromptBlockUpdateRequest {
                order_no: Some(-1),
                ..PromptBlockUpdateRequest::default()
            })
            .expect_err("negative order should fail")
            .detail,
            "order_no must be greater than or equal to 0"
        );
    }

    #[tokio::test]
    async fn prompt_template_write_sidecar_valid_requests_reach_db_pool_boundary() {
        let template_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000020").expect("uuid should parse");
        let state = axum::extract::State(AppState::test_stub());

        let err = create_template(
            state.clone(),
            sample_user(),
            Json(PromptTemplateCreateRequest {
                name: "Sidecar Template".to_string(),
                scope: "chat".to_string(),
                character_id: None,
            }),
        )
        .await
        .expect_err("valid create should reach db pool boundary");
        assert_eq!(err.detail, "database pool not configured");

        let err = update_template(
            axum::extract::Path(template_id),
            state.clone(),
            sample_user(),
            Json(PromptTemplateUpdateRequest {
                name: Some("Renamed".to_string()),
                ..PromptTemplateUpdateRequest::default()
            }),
        )
        .await
        .expect_err("valid update should reach db pool boundary");
        assert_eq!(err.detail, "database pool not configured");

        let err = delete_template(
            axum::extract::Path(template_id),
            state.clone(),
            sample_user(),
        )
        .await
        .expect_err("valid delete should reach db pool boundary");
        assert_eq!(err.detail, "database pool not configured");
    }

    #[test]
    fn settings_model_preset_reference_query_enforces_published_global_scope() {
        let normalized = ACCESSIBLE_MODEL_PRESET_SQL
            .split_whitespace()
            .collect::<Vec<_>>()
            .join(" ");

        assert!(normalized.contains(
            "WHERE id = $1 AND user_id IS NULL AND is_enabled = TRUE AND is_valid = TRUE"
        ));
        assert!(normalized.contains("catalog.available = TRUE"));
    }

    #[test]
    fn prompt_template_write_queries_scope_character_references_to_owner() {
        for (query, user_bind) in [
            (CREATE_PROMPT_TEMPLATE_SQL, "$2"),
            (UPDATE_PROMPT_TEMPLATE_SQL, "$5"),
        ] {
            let normalized = query.split_whitespace().collect::<Vec<_>>().join(" ");

            assert!(normalized.contains("EXISTS ("));
            assert!(normalized.contains("SELECT 1 FROM ai_characters"));
            assert!(normalized.contains("id = $3"));
            assert!(normalized.contains(&format!("user_id = {user_bind}")));
        }
    }

    #[tokio::test]
    async fn prompt_block_write_sidecar_valid_requests_reach_db_pool_boundary() {
        let template_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000020").expect("uuid should parse");
        let block_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000021").expect("uuid should parse");
        let state = axum::extract::State(AppState::test_stub());

        let err = create_block(
            axum::extract::Path(template_id),
            state.clone(),
            sample_user(),
            Json(PromptBlockCreateRequest {
                role: "system".to_string(),
                title: "Persona".to_string(),
                content: "You are helpful.".to_string(),
                enabled: true,
                order_no: 0,
            }),
        )
        .await
        .expect_err("valid block create should reach db pool boundary");
        assert_eq!(err.detail, "database pool not configured");

        let err = update_block(
            axum::extract::Path(block_id),
            state.clone(),
            sample_user(),
            Json(PromptBlockUpdateRequest {
                title: Some("Renamed".to_string()),
                ..PromptBlockUpdateRequest::default()
            }),
        )
        .await
        .expect_err("valid block update should reach db pool boundary");
        assert_eq!(err.detail, "database pool not configured");

        let err = delete_block(axum::extract::Path(block_id), state.clone(), sample_user())
            .await
            .expect_err("valid block delete should reach db pool boundary");
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn prompt_templates_valid_request_reaches_db_pool_boundary() {
        let err = list_templates(
            axum::extract::State(AppState::test_stub()),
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
    async fn prompt_template_bound_characters_valid_request_reaches_db_pool_boundary() {
        let err = get_template_bound_characters(
            axum::extract::Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000020").expect("uuid should parse"),
            ),
            axum::extract::State(AppState::test_stub()),
            sample_user(),
        )
        .await
        .expect_err("valid request should reach db pool boundary while handler remains unmounted");

        assert_eq!(err.status, axum::http::StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn prompt_template_blocks_valid_request_reaches_db_pool_boundary() {
        let err = list_template_blocks(
            axum::extract::Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000020").expect("uuid should parse"),
            ),
            axum::extract::State(AppState::test_stub()),
            sample_user(),
        )
        .await
        .expect_err("valid request should reach db pool boundary while handler remains unmounted");

        assert_eq!(err.status, axum::http::StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn prompt_render_preview_valid_request_reaches_db_pool_boundary() {
        let err = render_preview(
            axum::extract::State(AppState::test_stub()),
            sample_user(),
            Json(RenderPreviewRequest {
                template_id: Uuid::parse_str("00000000-0000-0000-0000-000000000020")
                    .expect("uuid should parse"),
                character_id: None,
                model_preset_id: None,
                variables: HashMap::from([(
                    "user.username".to_string(),
                    "preview-user".to_string(),
                )]),
            }),
        )
        .await
        .expect_err("valid request should reach db pool boundary for the direct preview sidecar");

        assert_eq!(err.status, axum::http::StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[test]
    fn prompt_scheme_write_sidecar_validators_match_current_schema_bounds() {
        validate_prompt_scheme_create(&PromptSchemeCreateRequest {
            name: "Chat Scheme".to_string(),
            scope: "chat".to_string(),
            template_id: None,
        })
        .expect("valid prompt scheme create request should pass");

        assert_eq!(
            validate_prompt_scheme_create(&PromptSchemeCreateRequest {
                name: "".to_string(),
                scope: "chat".to_string(),
                template_id: None,
            })
            .expect_err("empty scheme name should fail")
            .detail,
            "name must be between 1 and 100 characters"
        );
        assert_eq!(
            validate_prompt_scheme_update(&PromptSchemeUpdateRequest {
                scope: Some("invalid".to_string()),
                ..PromptSchemeUpdateRequest::default()
            })
            .expect_err("invalid scheme scope should fail")
            .detail,
            "scope must match pattern ^(chat|diary|moment)$"
        );
    }

    #[tokio::test]
    async fn prompt_scheme_write_sidecar_valid_requests_reach_db_pool_boundary() {
        let scheme_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000061").expect("uuid should parse");
        let state = axum::extract::State(AppState::test_stub());

        let err = create_scheme(
            state.clone(),
            sample_user(),
            Json(PromptSchemeCreateRequest {
                name: "Chat Scheme".to_string(),
                scope: "chat".to_string(),
                template_id: None,
            }),
        )
        .await
        .expect_err("valid scheme create should reach db pool boundary");
        assert_eq!(err.detail, "database pool not configured");

        let err = update_scheme(
            axum::extract::Path(scheme_id),
            state.clone(),
            sample_user(),
            Json(PromptSchemeUpdateRequest {
                name: Some("Renamed Scheme".to_string()),
                ..PromptSchemeUpdateRequest::default()
            }),
        )
        .await
        .expect_err("valid scheme update should reach db pool boundary");
        assert_eq!(err.detail, "database pool not configured");

        let err = delete_scheme(axum::extract::Path(scheme_id), state.clone(), sample_user())
            .await
            .expect_err("valid scheme delete should reach db pool boundary");
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn prompt_schemes_valid_request_reaches_db_pool_boundary() {
        let err = list_schemes(
            axum::extract::State(AppState::test_stub()),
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
    async fn prompt_scheme_bound_characters_valid_request_reaches_db_pool_boundary() {
        let err = get_scheme_bound_characters(
            axum::extract::Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000061").expect("uuid should parse"),
            ),
            axum::extract::State(AppState::test_stub()),
            sample_user(),
        )
        .await
        .expect_err("valid request should reach db pool boundary while handler remains unmounted");

        assert_eq!(err.status, axum::http::StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn model_presets_valid_request_reaches_db_pool_boundary() {
        let err = list_model_presets(
            axum::extract::State(AppState::test_stub()),
            sample_user(),
            Query(ModelPresetsQuery {
                preset_type: Some("image_generation".to_string()),
            }),
        )
        .await
        .expect_err("valid request should reach db pool boundary while handler remains unmounted");

        assert_eq!(err.status, axum::http::StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn settings_models_valid_request_reaches_db_pool_boundary() {
        let err = list_settings_models(axum::extract::State(AppState::test_stub()), sample_user())
            .await
            .expect_err(
                "valid request should reach db pool boundary while handler remains unmounted",
            );

        assert_eq!(err.status, axum::http::StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn settings_model_write_sidecar_valid_request_reaches_db_pool_boundary() {
        let err = update_settings_model(
            axum::extract::Path(SettingsModelsPath {
                task_type: "main_chat".to_string(),
            }),
            axum::extract::State(AppState::test_stub()),
            sample_user(),
            Json(SettingsModelUpdateRequest {
                assignment_mode: "follow_admin".to_string(),
                model_preset_id: None,
                generation_config: SettingsGenerationConfig::default(),
            }),
        )
        .await
        .expect_err("valid update should reach db pool boundary while handler remains unmounted");

        assert_eq!(err.status, axum::http::StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[test]
    fn blocks_reference_calendar_variables_respects_enabled_and_exact_keys() {
        let make_block = |content: &str, enabled: bool| RenderPreviewInputBlock {
            block_id: Uuid::new_v4(),
            role: "system".to_string(),
            title: "t".to_string(),
            content: content.to_string(),
            enabled,
            order_no: 0,
        };

        assert!(!super::blocks_reference_calendar_variables(&[make_block(
            "今天是 {{system.date}}",
            true
        )]));
        assert!(!super::blocks_reference_calendar_variables(&[make_block(
            "已禁用 {{calendar.today_anniversaries}}",
            false
        )]));
        assert!(!super::blocks_reference_calendar_variables(&[make_block(
            "未知字段 {{calendar.other_key}}",
            true
        )]));
        assert!(super::blocks_reference_calendar_variables(&[make_block(
            "今日纪念日：{{calendar.today_anniversaries}}",
            true
        )]));
        assert!(super::blocks_reference_calendar_variables(&[make_block(
            "即将到来：{{calendar.upcoming_anniversaries}}",
            true
        )]));
        // 含空格的非法占位符不会被渲染器替换，因此不应误判为已显式引用
        assert!(!super::blocks_reference_calendar_variables(&[make_block(
            "即将到来：{{ calendar.upcoming_anniversaries }}",
            true
        )]));
    }
}
