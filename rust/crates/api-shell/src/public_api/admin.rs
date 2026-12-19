use std::collections::{HashMap, HashSet};

use axum::{
    Json,
    extract::{Path, Query, State},
    http::{HeaderMap, StatusCode},
};
use blackbox_auth::{decrypt_api_key, encrypt_api_key, hash_password, key_hint};
use blackbox_provider_gateway::{validate_custom_base_url, validate_provider_api_key};
use chrono::{DateTime, Duration, NaiveDate, Utc};
use redis::AsyncCommands;
use reqwest::Method;
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};
use sqlx::{PgPool, Postgres, QueryBuilder, Row};
use uuid::Uuid;

use super::{auth::revoke_user_sessions, error::ApiError, middleware::AdminUser};
use crate::{
    MODEL_ASSIGNMENT_TASK_TYPES,
    app::AppState,
    build_error_log_cleanup_execute_payload, expected_preset_type_for_task,
    hindsight::{HindsightDeploymentConfig, HindsightError, memory_bank_id},
    resolve_model_preset_request_filter,
};

const GLOBAL_SYSTEM_SETTINGS_SCOPE: &str = "global";
const DEFAULT_TIMEZONE: &str = "Asia/Shanghai";
const ADMIN_MODEL_TASK_TYPES: [&str; 5] = MODEL_ASSIGNMENT_TASK_TYPES;
const ADMIN_MODEL_PRESET_DECRYPT_AUDIT_ACTION: &str = "model_preset.decrypt";

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct AdminSystemSettingsResponse {
    pub allow_public_registration: bool,
    pub model_catalog_sync_interval_hours: i32,
    pub created_at: DateTime<Utc>,
    pub updated_at: DateTime<Utc>,
}

#[derive(Debug, Deserialize)]
pub struct AdminSystemSettingsUpdateRequest {
    pub allow_public_registration: Option<bool>,
    pub model_catalog_sync_interval_hours: Option<i32>,
}

#[derive(Debug, Clone, Serialize, PartialEq, Eq)]
pub struct AdminHindsightConfigResponse {
    #[serde(flatten)]
    pub deployment: HindsightDeploymentConfig,
    pub runtime_status: String,
}

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct AdminStatsResponse {
    pub total_users: i64,
    pub active_users: i64,
    pub disabled_users: i64,
    pub admin_users: i64,
    pub total_conversations: i64,
    pub total_messages: i64,
}

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct AdminUserResponse {
    pub id: Uuid,
    pub email: String,
    pub username: String,
    pub role: String,
    pub status: String,
    pub timezone: String,
    pub last_online_at: Option<DateTime<Utc>>,
    pub created_at: DateTime<Utc>,
    pub updated_at: DateTime<Utc>,
}

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct AdminUserListResponse {
    pub items: Vec<AdminUserResponse>,
    pub total: i64,
    pub page: u32,
    pub per_page: u32,
}

#[derive(Debug, Serialize, PartialEq)]
pub struct AdminModelPresetResponse {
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
    pub max_output_tokens: i32,
    pub capabilities: Value,
    pub is_enabled: bool,
    pub preset_type: String,
    pub input_price_per_million: f64,
    pub cache_write_input_price_per_million: f64,
    pub cache_read_input_price_per_million: f64,
    pub output_price_per_million: f64,
    pub is_valid: bool,
    pub catalog_available: bool,
    pub is_global: bool,
}

#[derive(Debug, Serialize, PartialEq)]
pub struct AdminModelTaskDefaultResponse {
    pub id: Option<Uuid>,
    pub task_type: String,
    pub model_preset_id: Option<Uuid>,
    pub preset_name: Option<String>,
    pub provider: Option<String>,
    pub model_name: Option<String>,
    pub preset_type: Option<String>,
    pub is_configured: bool,
    pub created_at: Option<DateTime<Utc>>,
    pub updated_at: Option<DateTime<Utc>>,
}

#[derive(Debug, Deserialize)]
pub struct AdminModelTaskDefaultUpdateRequest {
    pub model_preset_id: Uuid,
}

#[derive(Debug, Serialize, PartialEq)]
pub struct AdminAuditLogResponse {
    pub id: Uuid,
    pub admin_id: Option<Uuid>,
    pub admin_email: Option<String>,
    pub admin_username: Option<String>,
    pub action: String,
    pub target_type: Option<String>,
    pub target_id: Option<String>,
    pub detail: Option<Value>,
    pub ip_address: Option<String>,
    pub created_at: DateTime<Utc>,
}

#[derive(Debug, Serialize, PartialEq)]
pub struct AdminAuditLogListResponse {
    pub items: Vec<AdminAuditLogResponse>,
    pub total: i64,
    pub page: u32,
    pub per_page: u32,
}

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct ErrorLogStatsResponse {
    pub total: i64,
    pub by_level: std::collections::BTreeMap<String, i64>,
    pub last_24h: i64,
}

#[derive(Debug, Serialize, PartialEq)]
pub struct ErrorLogResponse {
    pub id: Uuid,
    pub created_at: DateTime<Utc>,
    pub level: String,
    pub source: String,
    pub message: String,
    pub stack_trace: Option<String>,
    pub request_id: Option<String>,
    pub path: Option<String>,
    pub method: Option<String>,
    pub status_code: Option<i32>,
    pub user_id: Option<Uuid>,
    pub ip_address: Option<String>,
    pub user_agent: Option<String>,
    pub context: Option<Value>,
}

#[derive(Debug, Serialize, PartialEq)]
pub struct ErrorLogListResponse {
    pub items: Vec<ErrorLogResponse>,
    pub total: i64,
    pub page: u32,
    pub per_page: u32,
}

#[derive(Debug, Deserialize, Default)]
pub struct ErrorLogDeleteRequest {
    pub ids: Option<Vec<Uuid>>,
    pub before_date: Option<DateTime<Utc>>,
}

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct ErrorLogDeleteResponse {
    pub deleted: u64,
}

fn default_error_log_cleanup_retention_days() -> i32 {
    30
}

#[derive(Debug, Deserialize)]
pub struct ErrorLogCleanupRequest {
    #[serde(default = "default_error_log_cleanup_retention_days")]
    pub retention_days: i32,
}

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct ErrorLogCleanupResponse {
    pub status: String,
    pub retention_days: i32,
}

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct AdminRevokeSessionsResponse {
    pub revoked_count: u64,
}

#[derive(Debug, Serialize, PartialEq)]
pub struct AdminUsageWindowSummary {
    pub request_count: i64,
    pub prompt_tokens: i64,
    pub completion_tokens: i64,
    pub total_tokens: i64,
    pub estimated_cost: f64,
}

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct AdminPipelineQueueCounts {
    pub pending: i64,
    pub running: i64,
    pub failed: i64,
}

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct AdminPipelineHealthResponse {
    pub async_jobs: AdminPipelineQueueCounts,
    pub social_generation_tasks: AdminPipelineQueueCounts,
    pub bark_notification_deliveries: AdminPipelineQueueCounts,
    pub social_memory_jobs: AdminPipelineQueueCounts,
}

#[derive(Debug, Serialize, PartialEq)]
pub struct AdminUsageSummaryResponse {
    pub today: AdminUsageWindowSummary,
    pub last_7_days: AdminUsageWindowSummary,
    pub last_30_days: AdminUsageWindowSummary,
    pub pipeline_health: AdminPipelineHealthResponse,
}

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct ModelReferenceImpactResponse {
    pub model_entries_count: i64,
    pub conversations_count: i64,
    pub user_profiles_count: i64,
    pub task_defaults_count: i64,
    pub prompt_templates_count: i64,
}

#[derive(Debug, Deserialize, Default)]
pub struct AdminAuditLogQuery {
    pub page: Option<u32>,
    pub per_page: Option<u32>,
    pub action: Option<String>,
    pub admin_id: Option<Uuid>,
    pub target_type: Option<String>,
    pub target_id: Option<String>,
    pub from: Option<String>,
    pub to: Option<String>,
}

#[derive(Debug, Deserialize, Default)]
pub struct AdminUserListQuery {
    pub page: Option<u32>,
    pub per_page: Option<u32>,
    pub search: Option<String>,
    pub role: Option<String>,
    pub status: Option<String>,
}

fn default_admin_user_role() -> String {
    "user".to_string()
}

#[derive(Debug, Deserialize)]
pub struct AdminUserCreateRequest {
    pub email: String,
    pub password: String,
    pub username: String,
    #[serde(default = "default_admin_user_role")]
    pub role: String,
}

#[derive(Debug, Deserialize, Default)]
pub struct AdminUserUpdateRequest {
    pub role: Option<String>,
    pub status: Option<String>,
    pub username: Option<String>,
}

#[derive(Debug, Deserialize)]
pub struct AdminUserPasswordResetRequest {
    pub password: String,
}

#[derive(Debug, Deserialize, Default)]
pub struct AdminModelPresetQuery {
    pub preset_type: Option<String>,
}

fn default_model_preset_type() -> String {
    "text".to_string()
}

fn default_true() -> bool {
    true
}

#[derive(Debug, Deserialize)]
pub struct AdminModelPresetCreateRequest {
    pub name: String,
    pub provider: String,
    #[serde(default)]
    pub base_url: Option<String>,
    pub api_key: String,
    pub model_name: String,
    #[serde(default)]
    pub catalog_provider_id: Option<String>,
    #[serde(default)]
    pub catalog_model_id: Option<String>,
    pub max_output_tokens: Option<i32>,
    pub capabilities: Option<Value>,
    #[serde(default = "default_true")]
    pub is_enabled: bool,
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
pub struct AdminModelPresetUpdateRequest {
    #[serde(default)]
    pub name: Option<String>,
    #[serde(default)]
    pub provider: Option<String>,
    #[serde(default)]
    pub base_url: Option<String>,
    #[serde(default)]
    pub api_key: Option<String>,
    #[serde(default)]
    pub model_name: Option<String>,
    pub max_output_tokens: Option<i32>,
    pub capabilities: Option<Value>,
    pub is_enabled: Option<bool>,
    #[serde(default)]
    pub preset_type: Option<String>,
    #[serde(default)]
    pub input_price_per_million: Option<f64>,
    #[serde(default)]
    pub cache_write_input_price_per_million: Option<f64>,
    #[serde(default)]
    pub cache_read_input_price_per_million: Option<f64>,
    #[serde(default)]
    pub output_price_per_million: Option<f64>,
}

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct AdminModelPresetValidateResponse {
    pub id: Uuid,
    pub is_valid: bool,
    pub message: String,
}

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct AdminModelPresetDecryptResponse {
    pub id: Uuid,
    pub api_key: String,
}

#[derive(Debug, Deserialize, Default)]
pub struct ErrorLogListQuery {
    pub page: Option<u32>,
    pub per_page: Option<u32>,
    pub level: Option<String>,
    pub source: Option<String>,
    pub path: Option<String>,
    pub user_id: Option<String>,
    pub request_id: Option<String>,
    pub status_code: Option<i32>,
    pub q: Option<String>,
    pub start_date: Option<DateTime<Utc>>,
    pub end_date: Option<DateTime<Utc>>,
}

#[derive(Debug, Clone)]
struct SystemSettingsRow {
    allow_public_registration: bool,
    model_catalog_sync_interval_hours: i32,
    created_at: DateTime<Utc>,
    updated_at: DateTime<Utc>,
}

#[derive(Debug, Clone)]
struct AdminStatsRow {
    total_users: i64,
    active_users: i64,
    disabled_users: i64,
    admin_users: i64,
    total_conversations: i64,
    total_messages: i64,
}

#[derive(Debug, Clone)]
struct AdminUserRow {
    id: Uuid,
    email: String,
    username: String,
    role: String,
    status: String,
    timezone: String,
    last_online_at: Option<DateTime<Utc>>,
    created_at: DateTime<Utc>,
    updated_at: DateTime<Utc>,
}

#[derive(Debug, Clone)]
struct AdminModelPresetRow {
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
    max_output_tokens: i32,
    capabilities: Value,
    is_enabled: bool,
    preset_type: String,
    input_price_per_million: f64,
    cache_write_input_price_per_million: f64,
    cache_read_input_price_per_million: f64,
    output_price_per_million: f64,
    is_valid: bool,
    catalog_available: bool,
}

#[derive(Debug, Clone)]
struct AdminModelPresetMutationRow {
    name: String,
    provider: String,
    base_url: Option<String>,
    encrypted_key: String,
    key_hint: Option<String>,
    model_name: String,
    max_output_tokens: i32,
    capabilities: Value,
    is_enabled: bool,
    preset_type: String,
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

#[derive(Debug, Clone)]
struct AdminModelPresetUpdatePlan {
    name: String,
    provider: String,
    base_url: Option<String>,
    encrypted_key: String,
    key_hint: Option<String>,
    model_name: String,
    max_output_tokens: i32,
    capabilities: Value,
    is_enabled: bool,
    preset_type: String,
    input_price_per_million: f64,
    cache_write_input_price_per_million: f64,
    cache_read_input_price_per_million: f64,
    output_price_per_million: f64,
    changes: Value,
}

#[derive(Debug, Clone)]
struct AdminModelPresetPricing {
    input_price_per_million: f64,
    cache_write_input_price_per_million: f64,
    cache_read_input_price_per_million: f64,
    output_price_per_million: f64,
}

#[derive(Debug, Clone)]
struct AdminModelTaskDefaultRefRow {
    task_type: String,
}

#[derive(Debug, Clone)]
struct AdminModelPresetValidationRow {
    id: Uuid,
    provider: String,
    base_url: Option<String>,
    encrypted_key: String,
}

#[derive(Debug, Clone)]
struct CatalogPresetSeed {
    provider: String,
    base_url: Option<String>,
    model_name: String,
    max_output_tokens: i32,
    capabilities: Value,
    input_price_per_million: f64,
    cache_read_input_price_per_million: f64,
    output_price_per_million: f64,
}

#[derive(Debug, Clone)]
struct AdminModelTaskDefaultRow {
    id: Uuid,
    created_at: DateTime<Utc>,
    updated_at: DateTime<Utc>,
    task_type: String,
    model_preset_id: Uuid,
    preset_name: Option<String>,
    provider: Option<String>,
    model_name: Option<String>,
    preset_type: Option<String>,
}

#[derive(Debug, Clone)]
struct AdminAuditLogRow {
    id: Uuid,
    admin_id: Option<Uuid>,
    admin_email: Option<String>,
    admin_username: Option<String>,
    action: String,
    target_type: Option<String>,
    target_id: Option<String>,
    detail: Option<Value>,
    ip_address: Option<String>,
    created_at: DateTime<Utc>,
}

#[derive(Debug, Clone)]
struct ErrorLogLevelCountRow {
    level: String,
    count: i64,
}

#[derive(Debug, Clone)]
struct ErrorLogRow {
    id: Uuid,
    created_at: DateTime<Utc>,
    level: String,
    source: String,
    message: String,
    stack_trace: Option<String>,
    request_id: Option<String>,
    path: Option<String>,
    method: Option<String>,
    status_code: Option<i32>,
    user_id: Option<Uuid>,
    ip_address: Option<String>,
    user_agent: Option<String>,
    context: Option<Value>,
}

const DEFAULT_ADMIN_AUDIT_LOG_PAGE: u32 = 1;
const DEFAULT_ADMIN_AUDIT_LOG_PER_PAGE: u32 = 20;
const MAX_ADMIN_AUDIT_LOG_PER_PAGE: u32 = 100;
const DEFAULT_ADMIN_USER_PAGE: u32 = 1;
const DEFAULT_ADMIN_USER_PER_PAGE: u32 = 20;
const MAX_ADMIN_USER_PER_PAGE: u32 = 100;
const DEFAULT_ERROR_LOG_PAGE: u32 = 1;
const DEFAULT_ERROR_LOG_PER_PAGE: u32 = 20;
const MAX_ERROR_LOG_PER_PAGE: u32 = 100;

fn db_pool(state: &AppState) -> Result<&PgPool, ApiError> {
    state
        .db_pool
        .as_ref()
        .ok_or_else(|| ApiError::internal("database pool not configured"))
}

fn system_settings_query() -> &'static str {
    "SELECT allow_public_registration, model_catalog_sync_interval_hours, created_at, updated_at \
     FROM system_settings WHERE scope = $1 LIMIT 1"
}

fn system_settings_insert_default_query() -> &'static str {
    "INSERT INTO system_settings (scope, allow_public_registration, model_catalog_sync_interval_hours) \
     VALUES ($1, TRUE, 24) \
     ON CONFLICT (scope) DO NOTHING \
     RETURNING allow_public_registration, model_catalog_sync_interval_hours, created_at, updated_at"
}

fn system_settings_update_registration_query() -> &'static str {
    "UPDATE system_settings \
     SET allow_public_registration = $1, model_catalog_sync_interval_hours = $2, updated_at = NOW() \
     WHERE scope = $3 \
       AND (allow_public_registration IS DISTINCT FROM $1 \
            OR model_catalog_sync_interval_hours IS DISTINCT FROM $2) \
     RETURNING allow_public_registration, model_catalog_sync_interval_hours, created_at, updated_at"
}

fn system_settings_audit_insert_query() -> &'static str {
    "INSERT INTO admin_audit_logs \
     (id, admin_id, action, target_type, target_id, detail, ip_address) \
     VALUES ($1, $2, 'system_settings.update', 'system_settings', $3, $4, $5)"
}

fn admin_stats_query() -> &'static str {
    "SELECT (SELECT COUNT(*)::BIGINT FROM users) AS total_users, \
            (SELECT COUNT(*)::BIGINT FROM users WHERE status = 'active') AS active_users, \
            (SELECT COUNT(*)::BIGINT FROM users WHERE status = 'disabled') AS disabled_users, \
            (SELECT COUNT(*)::BIGINT FROM users WHERE role = 'admin') AS admin_users, \
            (SELECT COUNT(*)::BIGINT FROM conversations) AS total_conversations, \
            (SELECT COUNT(*)::BIGINT FROM chat_messages) AS total_messages"
}

fn admin_user_detail_query() -> &'static str {
    "SELECT id, email, username, role, status, timezone, last_online_at, created_at, updated_at \
     FROM users WHERE id = $1 LIMIT 1"
}

fn admin_user_count_query() -> &'static str {
    "SELECT COUNT(*)::BIGINT AS count FROM users"
}

fn admin_user_list_query() -> &'static str {
    "SELECT id, email, username, role, status, timezone, last_online_at, created_at, updated_at \
     FROM users"
}

fn admin_user_create_query() -> &'static str {
    "INSERT INTO users \
     (id, email, password_hash, username, timezone, display_settings, status, role, last_online_at) \
     VALUES ($1, $2, $3, $4, $5, $6, 'active', $7, NULL) \
     RETURNING id, email, username, role, status, timezone, last_online_at, created_at, updated_at"
}

fn admin_user_update_query() -> &'static str {
    "UPDATE users \
     SET username = $1, role = $2, status = $3, updated_at = NOW() \
     WHERE id = $4 \
     RETURNING id, email, username, role, status, timezone, last_online_at, created_at, updated_at"
}

fn admin_user_delete_query() -> &'static str {
    "DELETE FROM users WHERE id = $1"
}

fn admin_user_password_reset_query() -> &'static str {
    "UPDATE users \
     SET password_hash = $1, updated_at = NOW() \
     WHERE id = $2"
}

fn admin_user_character_banks_query() -> &'static str {
    "SELECT id, name FROM ai_characters WHERE user_id = $1 ORDER BY id"
}

fn map_hindsight_error(error: HindsightError) -> ApiError {
    eprintln!("Hindsight request failed: {error}");
    ApiError {
        status: error.status(),
        detail: error.public_detail(),
        code: None,
    }
}

fn admin_user_admin_count_query() -> &'static str {
    "SELECT COUNT(*)::BIGINT AS count FROM users WHERE role = 'admin'"
}

fn admin_user_audit_insert_query() -> &'static str {
    "INSERT INTO admin_audit_logs \
     (id, admin_id, action, target_type, target_id, detail, ip_address) \
     VALUES ($1, $2, $3, 'user', $4, $5, $6)"
}

fn admin_model_preset_list_query() -> &'static str {
    "SELECT id, created_at, updated_at, user_id, name, provider, base_url, key_hint, \
            model_name, catalog_provider_id, catalog_model_id, max_output_tokens, capabilities, is_enabled, \
            preset_type, input_price_per_million, cache_write_input_price_per_million, \
            cache_read_input_price_per_million, output_price_per_million, is_valid, \
            (catalog_provider_id IS NULL OR EXISTS ( \
              SELECT 1 FROM model_catalog_models catalog \
              WHERE catalog.provider_id = model_presets.catalog_provider_id \
                AND catalog.model_id = model_presets.catalog_model_id AND catalog.available = TRUE \
            )) AS catalog_available \
     FROM model_presets WHERE user_id IS NULL ORDER BY created_at"
}

fn admin_model_preset_detail_query() -> &'static str {
    "SELECT id, created_at, updated_at, user_id, name, provider, base_url, key_hint, \
            model_name, catalog_provider_id, catalog_model_id, max_output_tokens, capabilities, is_enabled, \
            preset_type, input_price_per_million, cache_write_input_price_per_million, \
            cache_read_input_price_per_million, output_price_per_million, is_valid, \
            (catalog_provider_id IS NULL OR EXISTS ( \
              SELECT 1 FROM model_catalog_models catalog \
              WHERE catalog.provider_id = model_presets.catalog_provider_id \
                AND catalog.model_id = model_presets.catalog_model_id AND catalog.available = TRUE \
            )) AS catalog_available \
     FROM model_presets WHERE id = $1 AND user_id IS NULL LIMIT 1"
}

fn admin_model_preset_mutation_detail_query() -> &'static str {
    "SELECT name, provider, base_url, encrypted_key, key_hint, model_name, max_output_tokens, \
            capabilities, is_enabled, preset_type, input_price_per_million, \
            cache_write_input_price_per_million, cache_read_input_price_per_million, \
            output_price_per_million FROM model_presets WHERE id = $1 AND user_id IS NULL LIMIT 1"
}

fn admin_model_preset_create_query() -> &'static str {
    "INSERT INTO model_presets \
     (id, user_id, name, provider, base_url, encrypted_key, key_hint, model_name, \
      catalog_provider_id, catalog_model_id, max_output_tokens, capabilities, is_enabled, preset_type, \
      input_price_per_million, cache_write_input_price_per_million, \
      cache_read_input_price_per_million, output_price_per_million, is_valid) \
     VALUES ($1, NULL, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, FALSE) \
     RETURNING id, created_at, updated_at, user_id, name, provider, base_url, key_hint, \
      model_name, catalog_provider_id, catalog_model_id, max_output_tokens, capabilities, is_enabled, \
      preset_type, input_price_per_million, cache_write_input_price_per_million, \
      cache_read_input_price_per_million, output_price_per_million, is_valid"
}

fn admin_model_preset_update_query() -> &'static str {
    "UPDATE model_presets SET name = $1, provider = $2, base_url = $3, encrypted_key = $4, \
     key_hint = $5, model_name = $6, max_output_tokens = $7, capabilities = $8, is_enabled = $9, \
     preset_type = $10, input_price_per_million = $11, cache_write_input_price_per_million = $12, \
     cache_read_input_price_per_million = $13, output_price_per_million = $14, updated_at = NOW() \
     WHERE id = $15 AND user_id IS NULL \
     RETURNING id, created_at, updated_at, user_id, name, provider, base_url, key_hint, \
      model_name, catalog_provider_id, catalog_model_id, max_output_tokens, capabilities, is_enabled, \
      preset_type, input_price_per_million, cache_write_input_price_per_million, \
      cache_read_input_price_per_million, output_price_per_million, is_valid"
}

fn admin_model_preset_delete_query() -> &'static str {
    "DELETE FROM model_presets WHERE id = $1 AND user_id IS NULL"
}

fn admin_model_preset_validation_query() -> &'static str {
    "SELECT id, provider, base_url, encrypted_key      FROM model_presets WHERE id = $1 AND user_id IS NULL LIMIT 1"
}

fn admin_model_preset_validation_update_query() -> &'static str {
    "UPDATE model_presets SET is_valid = $1, updated_at = NOW()      WHERE id = $2 AND user_id IS NULL"
}

fn admin_model_preset_audit_insert_query() -> &'static str {
    "INSERT INTO admin_audit_logs      (id, admin_id, action, target_type, target_id, detail, ip_address)      VALUES ($1, $2, $3, 'model_preset', $4, $5, $6)"
}

fn admin_model_task_default_refs_for_preset_query() -> &'static str {
    "SELECT task_type FROM admin_model_task_defaults WHERE model_preset_id = $1"
}

fn admin_model_task_defaults_delete_for_preset_query() -> &'static str {
    "DELETE FROM admin_model_task_defaults WHERE model_preset_id = $1 RETURNING task_type"
}

fn token_usage_ledger_for_preset_query() -> &'static str {
    "SELECT id, user_id, created_at, prompt_tokens, cache_write_prompt_tokens,             cache_read_prompt_tokens, completion_tokens      FROM token_usage_ledger WHERE model_preset_id = $1"
}

fn token_usage_ledger_cost_update_query() -> &'static str {
    "UPDATE token_usage_ledger SET estimated_cost = $1 WHERE id = $2"
}

fn token_usage_daily_delete_query() -> &'static str {
    "DELETE FROM token_usage_daily WHERE user_id = $1 AND usage_date = $2"
}

fn token_usage_daily_aggregate_query() -> &'static str {
    "SELECT task_type,             COALESCE(SUM(prompt_tokens), 0)::BIGINT AS prompt_tokens,             COALESCE(SUM(cache_write_prompt_tokens), 0)::BIGINT AS cache_write_prompt_tokens,             COALESCE(SUM(cache_read_prompt_tokens), 0)::BIGINT AS cache_read_prompt_tokens,             COALESCE(SUM(completion_tokens), 0)::BIGINT AS completion_tokens,             COALESCE(SUM(total_tokens), 0)::BIGINT AS total_tokens,             COALESCE(SUM(estimated_cost), 0)::DOUBLE PRECISION AS estimated_cost      FROM token_usage_ledger      WHERE user_id = $1 AND created_at >= $2 AND created_at < $3      GROUP BY task_type"
}

fn token_usage_daily_insert_query() -> &'static str {
    "INSERT INTO token_usage_daily      (id, user_id, usage_date, task_type, total_prompt_tokens, total_cache_write_prompt_tokens,       total_cache_read_prompt_tokens, total_completion_tokens, total_tokens, total_cost)      VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)"
}

fn admin_model_task_default_list_query() -> &'static str {
    "SELECT defaults.id, defaults.created_at, defaults.updated_at, defaults.task_type, \
            defaults.model_preset_id, presets.name AS preset_name, presets.provider, \
            presets.model_name, presets.preset_type \
     FROM admin_model_task_defaults AS defaults \
     LEFT JOIN model_presets AS presets ON presets.id = defaults.model_preset_id"
}

fn global_model_preset_for_task_default_query() -> &'static str {
    "SELECT id, created_at, updated_at, user_id, name, provider, base_url, key_hint, \
            model_name, catalog_provider_id, catalog_model_id, max_output_tokens, capabilities, is_enabled, \
            preset_type, input_price_per_million, cache_write_input_price_per_million, \
            cache_read_input_price_per_million, output_price_per_million, is_valid, \
            (catalog_provider_id IS NULL OR EXISTS ( \
         SELECT 1 FROM model_catalog_models catalog \
         WHERE catalog.provider_id = model_presets.catalog_provider_id \
           AND catalog.model_id = model_presets.catalog_model_id AND catalog.available = TRUE \
       )) AS catalog_available \
     FROM model_presets WHERE id = $1 AND user_id IS NULL LIMIT 1"
}

fn admin_model_task_default_update_query() -> &'static str {
    "UPDATE admin_model_task_defaults \
     SET model_preset_id = $1, updated_at = NOW() \
     WHERE task_type = $2 \
     RETURNING id, created_at, updated_at, task_type, model_preset_id"
}

fn admin_model_task_default_insert_query() -> &'static str {
    "INSERT INTO admin_model_task_defaults (id, task_type, model_preset_id) \
     VALUES ($1, $2, $3) \
     RETURNING id, created_at, updated_at, task_type, model_preset_id"
}

fn admin_model_task_default_audit_insert_query() -> &'static str {
    "INSERT INTO admin_audit_logs \
     (id, admin_id, action, target_type, target_id, detail, ip_address) \
     VALUES ($1, $2, 'model_task_default.update', 'model_task_default', $3, $4, $5)"
}

fn admin_usage_summary_query() -> &'static str {
    "SELECT \
       COUNT(*) FILTER (WHERE created_at >= $1)::BIGINT AS today_requests, \
       COALESCE(SUM(prompt_tokens) FILTER (WHERE created_at >= $1), 0)::BIGINT AS today_prompt_tokens, \
       COALESCE(SUM(completion_tokens) FILTER (WHERE created_at >= $1), 0)::BIGINT AS today_completion_tokens, \
       COALESCE(SUM(total_tokens) FILTER (WHERE created_at >= $1), 0)::BIGINT AS today_total_tokens, \
       COALESCE(SUM(estimated_cost) FILTER (WHERE created_at >= $1), 0)::DOUBLE PRECISION AS today_estimated_cost, \
       COUNT(*) FILTER (WHERE created_at >= $2)::BIGINT AS d7_requests, \
       COALESCE(SUM(prompt_tokens) FILTER (WHERE created_at >= $2), 0)::BIGINT AS d7_prompt_tokens, \
       COALESCE(SUM(completion_tokens) FILTER (WHERE created_at >= $2), 0)::BIGINT AS d7_completion_tokens, \
       COALESCE(SUM(total_tokens) FILTER (WHERE created_at >= $2), 0)::BIGINT AS d7_total_tokens, \
       COALESCE(SUM(estimated_cost) FILTER (WHERE created_at >= $2), 0)::DOUBLE PRECISION AS d7_estimated_cost, \
       COUNT(*) FILTER (WHERE created_at >= $3)::BIGINT AS d30_requests, \
       COALESCE(SUM(prompt_tokens) FILTER (WHERE created_at >= $3), 0)::BIGINT AS d30_prompt_tokens, \
       COALESCE(SUM(completion_tokens) FILTER (WHERE created_at >= $3), 0)::BIGINT AS d30_completion_tokens, \
       COALESCE(SUM(total_tokens) FILTER (WHERE created_at >= $3), 0)::BIGINT AS d30_total_tokens, \
       COALESCE(SUM(estimated_cost) FILTER (WHERE created_at >= $3), 0)::DOUBLE PRECISION AS d30_estimated_cost \
     FROM token_usage_ledger \
     WHERE created_at >= $3"
}

fn admin_async_jobs_health_query() -> &'static str {
    "SELECT \
       COUNT(*) FILTER (WHERE status IN ('pending', 'queued'))::BIGINT AS pending_count, \
       COUNT(*) FILTER (WHERE status IN ('running', 'processing'))::BIGINT AS running_count, \
       COUNT(*) FILTER (WHERE status IN ('failed', 'uncertain'))::BIGINT AS failed_count \
     FROM async_jobs"
}

fn admin_social_generation_tasks_health_query() -> &'static str {
    "SELECT \
       COUNT(*) FILTER (WHERE j.status IN ('pending', 'queued'))::BIGINT AS pending_count, \
       COUNT(*) FILTER (WHERE j.status IN ('running', 'processing'))::BIGINT AS running_count, \
       COUNT(*) FILTER (WHERE j.status IN ('failed', 'uncertain'))::BIGINT AS failed_count \
     FROM social_generation_tasks AS s \
     JOIN async_jobs AS j ON j.id = s.job_id"
}

fn admin_bark_deliveries_health_query() -> &'static str {
    "SELECT \
       COUNT(*) FILTER (WHERE status = 'pending')::BIGINT AS pending_count, \
       COUNT(*) FILTER (WHERE status = 'processing')::BIGINT AS running_count, \
       COUNT(*) FILTER (WHERE status IN ('failed', 'uncertain'))::BIGINT AS failed_count \
     FROM bark_notification_deliveries"
}

fn admin_social_memory_jobs_health_query() -> &'static str {
    "SELECT \
       COUNT(*) FILTER (WHERE status = 'pending')::BIGINT AS pending_count, \
       COUNT(*) FILTER (WHERE status = 'processing')::BIGINT AS running_count, \
       COUNT(*) FILTER (WHERE status = 'failed')::BIGINT AS failed_count \
     FROM social_memory_jobs"
}

fn usage_window_cutoffs(now: DateTime<Utc>) -> (DateTime<Utc>, DateTime<Utc>, DateTime<Utc>) {
    let today_start = now
        .date_naive()
        .and_hms_opt(0, 0, 0)
        .expect("midnight UTC is always valid")
        .and_utc();
    (
        today_start,
        now - Duration::days(7),
        now - Duration::days(30),
    )
}

fn admin_model_preset_impact_query() -> &'static str {
    "SELECT \
       (SELECT COUNT(*)::BIGINT FROM conversations WHERE model_preset_id = $1) AS conversations_count, \
       (SELECT COUNT(*)::BIGINT FROM user_model_profiles WHERE model_preset_id = $1) AS user_profiles_count, \
       (SELECT COUNT(*)::BIGINT FROM admin_model_task_defaults WHERE model_preset_id = $1) AS task_defaults_count"
}

fn admin_model_task_default_detail_for_clear_query() -> &'static str {
    "SELECT defaults.task_type, defaults.model_preset_id, presets.name AS preset_name, \
            presets.provider, presets.model_name, presets.preset_type \
     FROM admin_model_task_defaults AS defaults \
     LEFT JOIN model_presets AS presets ON presets.id = defaults.model_preset_id \
     WHERE defaults.task_type = $1 LIMIT 1 FOR UPDATE OF defaults"
}

fn admin_model_task_default_delete_query() -> &'static str {
    "DELETE FROM admin_model_task_defaults WHERE task_type = $1"
}

fn should_audit_task_default_clear(rows_affected: u64) -> bool {
    rows_affected == 1
}

fn admin_model_task_default_clear_audit_insert_query() -> &'static str {
    "INSERT INTO admin_audit_logs \
     (id, admin_id, action, target_type, target_id, detail, ip_address) \
     VALUES ($1, $2, 'model_task_default.clear', 'model_task_default', $3, $4, $5)"
}

fn admin_audit_log_count_query() -> &'static str {
    "SELECT COUNT(*)::BIGINT AS count FROM admin_audit_logs AS l"
}

fn admin_audit_log_list_query() -> &'static str {
    "SELECT l.id, l.admin_id, u.email AS admin_email, u.username AS admin_username, \
            l.action, l.target_type, l.target_id, l.detail, l.ip_address, l.created_at \
     FROM admin_audit_logs AS l \
     LEFT JOIN users AS u ON u.id = l.admin_id"
}

fn error_log_total_query() -> &'static str {
    "SELECT COUNT(*)::BIGINT AS count FROM error_logs"
}

fn error_log_by_level_query() -> &'static str {
    "SELECT level, COUNT(*)::BIGINT AS count FROM error_logs GROUP BY level"
}

fn error_log_last_24h_query() -> &'static str {
    "SELECT COUNT(*)::BIGINT AS count FROM error_logs WHERE created_at >= $1"
}

fn error_log_detail_query() -> &'static str {
    "SELECT id, created_at, level, source, message, stack_trace, request_id, path, method, \
            status_code, user_id, ip_address, user_agent, context \
     FROM error_logs WHERE id = $1 LIMIT 1"
}

fn error_log_list_query() -> &'static str {
    "SELECT id, created_at, level, source, message, stack_trace, request_id, path, method, \
            status_code, user_id, ip_address, user_agent, context \
     FROM error_logs"
}

fn error_log_delete_before_date_query() -> &'static str {
    "DELETE FROM error_logs WHERE created_at < $1"
}

fn error_log_delete_single_query() -> &'static str {
    "DELETE FROM error_logs WHERE id = $1 \
     RETURNING id, level, source, request_id, path, status_code"
}

fn error_log_delete_audit_insert_query() -> &'static str {
    "INSERT INTO admin_audit_logs \
     (id, admin_id, action, target_type, target_id, detail, ip_address) \
     VALUES ($1, $2, 'error_log.delete', 'error_log', $3, $4, $5)"
}

fn validate_error_log_cleanup_retention_days(retention_days: i32) -> Result<(), ApiError> {
    if !(1..=365).contains(&retention_days) {
        return Err(ApiError::unprocessable(
            "retention_days must be between 1 and 365",
        ));
    }
    Ok(())
}

fn error_log_cleanup_task_payload(retention_days: i32) -> Result<Value, ApiError> {
    build_error_log_cleanup_execute_payload(retention_days, Utc::now().timestamp())
        .map_err(|_| ApiError::internal("Failed to enqueue error-log cleanup task"))
}

fn row_from_pg(row: sqlx::postgres::PgRow) -> SystemSettingsRow {
    SystemSettingsRow {
        allow_public_registration: row.get("allow_public_registration"),
        model_catalog_sync_interval_hours: row.get("model_catalog_sync_interval_hours"),
        created_at: row.get("created_at"),
        updated_at: row.get("updated_at"),
    }
}

fn admin_stats_row_from_pg(row: sqlx::postgres::PgRow) -> AdminStatsRow {
    AdminStatsRow {
        total_users: row.get("total_users"),
        active_users: row.get("active_users"),
        disabled_users: row.get("disabled_users"),
        admin_users: row.get("admin_users"),
        total_conversations: row.get("total_conversations"),
        total_messages: row.get("total_messages"),
    }
}

fn admin_user_row_from_pg(row: sqlx::postgres::PgRow) -> AdminUserRow {
    AdminUserRow {
        id: row.get("id"),
        email: row.get("email"),
        username: row.get("username"),
        role: row.get("role"),
        status: row.get("status"),
        timezone: row.get("timezone"),
        last_online_at: row.get("last_online_at"),
        created_at: row.get("created_at"),
        updated_at: row.get("updated_at"),
    }
}

fn admin_model_preset_row_from_pg(row: sqlx::postgres::PgRow) -> AdminModelPresetRow {
    AdminModelPresetRow {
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
        max_output_tokens: row.get("max_output_tokens"),
        capabilities: row.get("capabilities"),
        is_enabled: row.get("is_enabled"),
        preset_type: row.get("preset_type"),
        input_price_per_million: row.get("input_price_per_million"),
        cache_write_input_price_per_million: row.get("cache_write_input_price_per_million"),
        cache_read_input_price_per_million: row.get("cache_read_input_price_per_million"),
        output_price_per_million: row.get("output_price_per_million"),
        is_valid: row.get("is_valid"),
        catalog_available: row.get("catalog_available"),
    }
}

fn admin_model_preset_mutation_row_from_pg(
    row: sqlx::postgres::PgRow,
) -> AdminModelPresetMutationRow {
    AdminModelPresetMutationRow {
        name: row.get("name"),
        provider: row.get("provider"),
        base_url: row.get("base_url"),
        encrypted_key: row.get("encrypted_key"),
        key_hint: row.get("key_hint"),
        model_name: row.get("model_name"),
        max_output_tokens: row.get("max_output_tokens"),
        capabilities: row.get("capabilities"),
        is_enabled: row.get("is_enabled"),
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

fn admin_model_task_default_ref_row_from_pg(
    row: sqlx::postgres::PgRow,
) -> AdminModelTaskDefaultRefRow {
    AdminModelTaskDefaultRefRow {
        task_type: row.get("task_type"),
    }
}

fn admin_model_preset_validation_row_from_pg(
    row: sqlx::postgres::PgRow,
) -> AdminModelPresetValidationRow {
    AdminModelPresetValidationRow {
        id: row.get("id"),
        provider: row.get("provider"),
        base_url: row.get("base_url"),
        encrypted_key: row.get("encrypted_key"),
    }
}

fn admin_model_task_default_row_from_pg(row: sqlx::postgres::PgRow) -> AdminModelTaskDefaultRow {
    AdminModelTaskDefaultRow {
        id: row.get("id"),
        created_at: row.get("created_at"),
        updated_at: row.get("updated_at"),
        task_type: row.get("task_type"),
        model_preset_id: row.get("model_preset_id"),
        preset_name: row.get("preset_name"),
        provider: row.get("provider"),
        model_name: row.get("model_name"),
        preset_type: row.get("preset_type"),
    }
}

fn admin_model_task_default_mutation_row_from_pg(
    row: sqlx::postgres::PgRow,
    preset: &AdminModelPresetRow,
) -> AdminModelTaskDefaultRow {
    AdminModelTaskDefaultRow {
        id: row.get("id"),
        created_at: row.get("created_at"),
        updated_at: row.get("updated_at"),
        task_type: row.get("task_type"),
        model_preset_id: row.get("model_preset_id"),
        preset_name: Some(preset.name.clone()),
        provider: Some(preset.provider.clone()),
        model_name: Some(preset.model_name.clone()),
        preset_type: Some(preset.preset_type.clone()),
    }
}

fn admin_audit_log_row_from_pg(row: sqlx::postgres::PgRow) -> Result<AdminAuditLogRow, ApiError> {
    let map_err = |_| ApiError::internal("Failed to decode admin audit log row");
    Ok(AdminAuditLogRow {
        id: row.try_get("id").map_err(map_err)?,
        admin_id: row.try_get("admin_id").map_err(map_err)?,
        admin_email: row.try_get("admin_email").map_err(map_err)?,
        admin_username: row.try_get("admin_username").map_err(map_err)?,
        action: row.try_get("action").map_err(map_err)?,
        target_type: row.try_get("target_type").map_err(map_err)?,
        target_id: row.try_get("target_id").map_err(map_err)?,
        detail: row.try_get("detail").map_err(map_err)?,
        ip_address: row.try_get("ip_address").map_err(map_err)?,
        created_at: row.try_get("created_at").map_err(map_err)?,
    })
}

fn error_log_level_count_row_from_pg(row: sqlx::postgres::PgRow) -> ErrorLogLevelCountRow {
    ErrorLogLevelCountRow {
        level: row.get("level"),
        count: row.get("count"),
    }
}

fn error_log_row_from_pg(row: sqlx::postgres::PgRow) -> ErrorLogRow {
    ErrorLogRow {
        id: row.get("id"),
        created_at: row.get("created_at"),
        level: row.get("level"),
        source: row.get("source"),
        message: row.get("message"),
        stack_trace: row.get("stack_trace"),
        request_id: row.get("request_id"),
        path: row.get("path"),
        method: row.get("method"),
        status_code: row.get("status_code"),
        user_id: row.get("user_id"),
        ip_address: row.get("ip_address"),
        user_agent: row.get("user_agent"),
        context: row.get("context"),
    }
}

fn response_from_row(row: SystemSettingsRow) -> AdminSystemSettingsResponse {
    AdminSystemSettingsResponse {
        allow_public_registration: row.allow_public_registration,
        model_catalog_sync_interval_hours: row.model_catalog_sync_interval_hours,
        created_at: row.created_at,
        updated_at: row.updated_at,
    }
}

fn admin_stats_response_from_row(row: AdminStatsRow) -> AdminStatsResponse {
    AdminStatsResponse {
        total_users: row.total_users,
        active_users: row.active_users,
        disabled_users: row.disabled_users,
        admin_users: row.admin_users,
        total_conversations: row.total_conversations,
        total_messages: row.total_messages,
    }
}

fn admin_user_response_from_row(row: AdminUserRow) -> AdminUserResponse {
    AdminUserResponse {
        id: row.id,
        email: row.email,
        username: row.username,
        role: row.role,
        status: row.status,
        timezone: row.timezone,
        last_online_at: row.last_online_at,
        created_at: row.created_at,
        updated_at: row.updated_at,
    }
}

fn admin_model_preset_response_from_row(row: AdminModelPresetRow) -> AdminModelPresetResponse {
    AdminModelPresetResponse {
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
        max_output_tokens: row.max_output_tokens,
        capabilities: row.capabilities,
        is_enabled: row.is_enabled,
        preset_type: row.preset_type,
        input_price_per_million: row.input_price_per_million,
        cache_write_input_price_per_million: row.cache_write_input_price_per_million,
        cache_read_input_price_per_million: row.cache_read_input_price_per_million,
        output_price_per_million: row.output_price_per_million,
        is_valid: row.is_valid,
        catalog_available: row.catalog_available,
        is_global: row.user_id.is_none(),
    }
}

fn admin_model_task_default_response(
    task_type: &str,
    row: Option<&AdminModelTaskDefaultRow>,
) -> AdminModelTaskDefaultResponse {
    let preset_info = row.and_then(|row| {
        Some((
            row.preset_name.as_ref()?,
            row.provider.as_ref()?,
            row.model_name.as_ref()?,
            row.preset_type.as_ref()?,
        ))
    });

    AdminModelTaskDefaultResponse {
        id: row.map(|row| row.id),
        task_type: task_type.to_string(),
        model_preset_id: row.map(|row| row.model_preset_id),
        preset_name: preset_info.map(|(name, _, _, _)| name.clone()),
        provider: preset_info.map(|(_, provider, _, _)| provider.clone()),
        model_name: preset_info.map(|(_, _, model_name, _)| model_name.clone()),
        preset_type: preset_info.map(|(_, _, _, preset_type)| preset_type.clone()),
        is_configured: row.is_some(),
        created_at: row.map(|row| row.created_at),
        updated_at: row.map(|row| row.updated_at),
    }
}

fn validate_admin_model_task_default_preset(
    task_type: &str,
    preset: &AdminModelPresetRow,
) -> Result<String, ApiError> {
    let required = expected_preset_type_for_task(task_type).map_err(ApiError::bad_request)?;
    let actual = preset.preset_type.as_str();
    if actual != required {
        return Err(ApiError::bad_request(format!(
            "Task {task_type} requires a {required} preset, got {actual}"
        )));
    }
    Ok(actual.to_string())
}

fn validate_admin_model_task_default_preset_availability(
    preset: &AdminModelPresetRow,
    catalog_available: bool,
) -> Result<(), ApiError> {
    if !preset.is_enabled {
        return Err(ApiError::conflict("Model preset is disabled"));
    }
    if !preset.is_valid {
        return Err(ApiError::conflict("Model preset has not passed validation"));
    }
    if !catalog_available {
        return Err(ApiError::conflict(
            "Model preset is unavailable in the model catalog",
        ));
    }
    Ok(())
}

fn validate_email_address(email: &str) -> bool {
    if email.is_empty() || email.chars().any(char::is_whitespace) {
        return false;
    }

    let Some((local, domain)) = email.split_once('@') else {
        return false;
    };

    if local.is_empty() || domain.is_empty() || domain.contains('@') {
        return false;
    }

    if domain.starts_with('.') || domain.ends_with('.') || !domain.contains('.') {
        return false;
    }

    !domain.split('.').any(str::is_empty)
}

fn validate_len(value: &str, field: &str, min: usize, max: Option<usize>) -> Result<(), ApiError> {
    let len = value.chars().count();
    if len < min {
        return Err(ApiError::unprocessable(format!(
            "{field} must be at least {min} character(s)"
        )));
    }
    if let Some(max) = max
        && len > max
    {
        return Err(ApiError::unprocessable(format!(
            "{field} must be at most {max} character(s)"
        )));
    }
    Ok(())
}

fn validate_admin_user_create(body: &AdminUserCreateRequest) -> Result<(), ApiError> {
    if !validate_email_address(&body.email) {
        return Err(ApiError::unprocessable("invalid email address"));
    }
    validate_len(&body.password, "password", 8, None)?;
    validate_len(&body.username, "username", 1, Some(100))?;
    validate_len(&body.role, "role", 1, Some(20))?;
    Ok(())
}

fn validate_admin_user_update(body: &AdminUserUpdateRequest) -> Result<(), ApiError> {
    if let Some(username) = body.username.as_deref() {
        validate_len(username.trim(), "username", 1, Some(100))?;
    }
    if let Some(role) = body.role.as_deref() {
        validate_len(role, "role", 1, Some(20))?;
    }
    if let Some(status) = body.status.as_deref() {
        validate_len(status, "status", 1, Some(20))?;
    }
    Ok(())
}

fn validate_admin_user_password_reset(
    body: &AdminUserPasswordResetRequest,
) -> Result<(), ApiError> {
    validate_len(&body.password, "password", 8, None)
}

fn validate_nonnegative_price(value: f64, field: &str) -> Result<(), ApiError> {
    if value < 0.0 {
        return Err(ApiError::unprocessable(format!(
            "{field} must be greater than or equal to 0"
        )));
    }
    Ok(())
}

fn default_display_settings() -> Value {
    serde_json::json!({
        "font_scale": "md",
        "chat_timestamp_format": "time_only",
        "theme_preset": "warm_gold",
    })
}

fn admin_user_create_audit_detail(email: &str, role: &str) -> Value {
    serde_json::json!({
        "email": email,
        "role": role,
    })
}

fn admin_user_delete_audit_detail(user: &AdminUserRow) -> Value {
    serde_json::json!({
        "email": user.email,
        "role": user.role,
    })
}

fn admin_user_password_reset_audit_detail(user: &AdminUserRow) -> Value {
    serde_json::json!({
        "email": user.email,
        "username": user.username,
    })
}

fn admin_user_revoke_sessions_audit_detail(user: &AdminUserRow, revoked_count: u64) -> Value {
    serde_json::json!({
        "email": user.email,
        "username": user.username,
        "revoked_count": revoked_count,
    })
}

#[derive(Debug, PartialEq)]
struct AdminUserUpdateChanges {
    next_username: String,
    next_role: String,
    next_status: String,
    audit_changes: Value,
    audit_action: Option<&'static str>,
    changed: bool,
}

fn admin_user_update_changes(
    current: &AdminUserRow,
    body: &AdminUserUpdateRequest,
    admin_id: Uuid,
) -> Result<AdminUserUpdateChanges, ApiError> {
    let mut changes = serde_json::Map::new();

    let mut next_role = current.role.clone();
    if let Some(role) = body.role.as_ref() {
        if current.id == admin_id {
            return Err(ApiError::forbidden("Cannot change your own role"));
        }
        if role != &current.role {
            push_change(&mut changes, "role", current.role.clone(), role.clone());
            next_role = role.clone();
        }
    }

    let mut next_status = current.status.clone();
    if let Some(status) = body.status.as_ref()
        && status != &current.status
    {
        if current.id == admin_id {
            return Err(ApiError::forbidden("Cannot change your own status"));
        }
        push_change(
            &mut changes,
            "status",
            current.status.clone(),
            status.clone(),
        );
        next_status = status.clone();
    }

    let next_username = body
        .username
        .as_deref()
        .map(str::trim)
        .map(str::to_owned)
        .unwrap_or_else(|| current.username.clone());
    if next_username != current.username {
        push_change(
            &mut changes,
            "username",
            current.username.clone(),
            next_username.clone(),
        );
    }
    let changed = !changes.is_empty();
    let action = if changes.contains_key("role") {
        Some("user.role_change")
    } else if changes.contains_key("status") {
        Some("user.status_change")
    } else if changes.contains_key("username") {
        Some("user.update")
    } else {
        None
    };
    if changed {
        changes.insert("email".to_string(), Value::String(current.email.clone()));
    }

    Ok(AdminUserUpdateChanges {
        next_username,
        next_role,
        next_status,
        audit_changes: Value::Object(changes),
        audit_action: action,
        changed,
    })
}

fn validate_admin_model_preset_create(
    body: &AdminModelPresetCreateRequest,
) -> Result<(), ApiError> {
    validate_len(&body.name, "name", 1, Some(100))?;
    validate_len(&body.provider, "provider", 1, Some(50))?;
    if let Some(base_url) = body
        .base_url
        .as_deref()
        .map(str::trim)
        .filter(|value| !value.is_empty())
    {
        validate_custom_base_url(base_url)
            .map_err(|error| ApiError::unprocessable(error.to_string()))?;
    }
    validate_len(&body.api_key, "api_key", 1, None)?;
    validate_len(&body.model_name, "model_name", 1, Some(100))?;
    match (&body.catalog_provider_id, &body.catalog_model_id) {
        (Some(provider_id), Some(model_id)) => {
            validate_len(provider_id, "catalog_provider_id", 1, Some(100))?;
            validate_len(model_id, "catalog_model_id", 1, Some(200))?;
        }
        (None, None) => {
            if body.max_output_tokens.is_none() || body.capabilities.is_none() {
                return Err(ApiError::unprocessable(
                    "custom models require max_output_tokens and capabilities",
                ));
            }
        }
        _ => {
            return Err(ApiError::unprocessable(
                "catalog_provider_id and catalog_model_id must be provided together",
            ));
        }
    }
    if body.max_output_tokens.is_some_and(|value| value <= 0) {
        return Err(ApiError::unprocessable(
            "max_output_tokens must be positive",
        ));
    }
    if body
        .capabilities
        .as_ref()
        .is_some_and(|value| !value.is_object())
    {
        return Err(ApiError::unprocessable("capabilities must be an object"));
    }
    validate_len(&body.preset_type, "preset_type", 0, Some(30))?;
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

fn validate_admin_model_preset_update(
    body: &AdminModelPresetUpdateRequest,
) -> Result<(), ApiError> {
    if let Some(value) = body.name.as_deref() {
        validate_len(value, "name", 1, Some(100))?;
    }
    if let Some(value) = body.provider.as_deref() {
        validate_len(value, "provider", 1, Some(50))?;
    }
    if let Some(base_url) = body
        .base_url
        .as_deref()
        .map(str::trim)
        .filter(|value| !value.is_empty())
    {
        validate_custom_base_url(base_url)
            .map_err(|error| ApiError::unprocessable(error.to_string()))?;
    }
    if let Some(value) = body.api_key.as_deref() {
        validate_len(value, "api_key", 1, None)?;
    }
    if let Some(value) = body.model_name.as_deref() {
        validate_len(value, "model_name", 1, Some(100))?;
    }
    if body.max_output_tokens.is_some_and(|value| value <= 0) {
        return Err(ApiError::unprocessable(
            "max_output_tokens must be positive",
        ));
    }
    if body
        .capabilities
        .as_ref()
        .is_some_and(|value| !value.is_object())
    {
        return Err(ApiError::unprocessable("capabilities must be an object"));
    }
    if let Some(value) = body.preset_type.as_deref() {
        validate_len(value, "preset_type", 0, Some(30))?;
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

fn encryption_key_from_state(state: &AppState) -> Result<String, ApiError> {
    state
        .encryption_key_b64
        .clone()
        .ok_or_else(|| ApiError::internal("ENCRYPTION_KEY is not configured"))
}

fn admin_model_preset_create_audit_detail(response: &AdminModelPresetResponse) -> Value {
    serde_json::json!({
        "name": response.name,
        "provider": response.provider,
        "model_name": response.model_name,
        "preset_type": response.preset_type,
        "input_price_per_million": response.input_price_per_million,
        "cache_write_input_price_per_million": response.cache_write_input_price_per_million,
        "cache_read_input_price_per_million": response.cache_read_input_price_per_million,
        "output_price_per_million": response.output_price_per_million,
    })
}

fn admin_model_preset_delete_audit_detail(
    preset: &AdminModelPresetMutationRow,
    cleared_task_defaults: &[String],
) -> Value {
    serde_json::json!({
        "name": preset.name,
        "provider": preset.provider,
        "model_name": preset.model_name,
        "cleared_task_defaults": cleared_task_defaults,
    })
}

fn admin_model_preset_decrypt_audit_detail(preset: &AdminModelPresetValidationRow) -> Value {
    serde_json::json!({
        "provider": preset.provider,
    })
}

fn push_change<T: serde::Serialize>(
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

fn build_admin_model_preset_update_plan(
    current: &AdminModelPresetMutationRow,
    body: &AdminModelPresetUpdateRequest,
    encryption_key: &str,
) -> Result<AdminModelPresetUpdatePlan, ApiError> {
    let mut changes = serde_json::Map::new();

    let mut name = current.name.clone();
    if let Some(value) = body.name.as_ref()
        && value != &current.name
    {
        push_change(&mut changes, "name", current.name.clone(), value.clone());
        name = value.clone();
    }

    let mut provider = current.provider.clone();
    if let Some(value) = body.provider.as_ref()
        && value != &current.provider
    {
        push_change(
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
        push_change(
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
        push_change(
            &mut changes,
            "model_name",
            current.model_name.clone(),
            value.clone(),
        );
        model_name = value.clone();
    }

    let mut max_output_tokens = current.max_output_tokens;
    if let Some(value) = body.max_output_tokens
        && value != current.max_output_tokens
    {
        push_change(
            &mut changes,
            "max_output_tokens",
            current.max_output_tokens,
            value,
        );
        max_output_tokens = value;
    }

    let mut capabilities = current.capabilities.clone();
    if let Some(value) = body.capabilities.as_ref()
        && value != &current.capabilities
    {
        push_change(
            &mut changes,
            "capabilities",
            current.capabilities.clone(),
            value.clone(),
        );
        capabilities = value.clone();
    }

    let mut is_enabled = current.is_enabled;
    if let Some(value) = body.is_enabled
        && value != current.is_enabled
    {
        push_change(&mut changes, "is_enabled", current.is_enabled, value);
        is_enabled = value;
    }

    let mut preset_type = current.preset_type.clone();
    if let Some(value) = body.preset_type.as_ref() {
        let canonical =
            resolve_model_preset_request_filter(value).map_err(ApiError::bad_request)?;
        if canonical != preset_type {
            push_change(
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
        push_change(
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
        push_change(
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
        push_change(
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
        push_change(
            &mut changes,
            "output_price_per_million",
            current.output_price_per_million,
            value,
        );
        output_price = value;
    }

    Ok(AdminModelPresetUpdatePlan {
        name,
        provider,
        base_url,
        encrypted_key,
        key_hint: hint,
        model_name,
        max_output_tokens,
        capabilities,
        is_enabled,
        preset_type,
        input_price_per_million: input_price,
        cache_write_input_price_per_million: cache_write_price,
        cache_read_input_price_per_million: cache_read_price,
        output_price_per_million: output_price,
        changes: Value::Object(changes),
    })
}

fn pricing_from_response(response: &AdminModelPresetResponse) -> AdminModelPresetPricing {
    AdminModelPresetPricing {
        input_price_per_million: response.input_price_per_million,
        cache_write_input_price_per_million: response.cache_write_input_price_per_million,
        cache_read_input_price_per_million: response.cache_read_input_price_per_million,
        output_price_per_million: response.output_price_per_million,
    }
}

fn pricing_from_plan(plan: &AdminModelPresetUpdatePlan) -> AdminModelPresetPricing {
    AdminModelPresetPricing {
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
    pricing: &AdminModelPresetPricing,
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
    pricing: &AdminModelPresetPricing,
) -> Result<(), ApiError> {
    let rows = sqlx::query(token_usage_ledger_for_preset_query())
        .bind(preset_id)
        .fetch_all(&mut **tx)
        .await
        .map_err(|_| ApiError::internal("Failed to reprice model preset usage"))?;

    let mut affected_days: HashSet<(Uuid, NaiveDate)> = HashSet::new();
    for row in rows {
        let entry = token_usage_ledger_pricing_row_from_pg(row);
        let estimated_cost = calculate_estimated_cost(&entry, pricing);
        sqlx::query(token_usage_ledger_cost_update_query())
            .bind(estimated_cost)
            .bind(entry.id)
            .execute(&mut **tx)
            .await
            .map_err(|_| ApiError::internal("Failed to reprice model preset usage"))?;
        affected_days.insert((entry.user_id, entry.created_at.date_naive()));
    }

    for (user_id, usage_date) in affected_days {
        let (start, end) = usage_day_bounds(usage_date)?;
        sqlx::query(token_usage_daily_delete_query())
            .bind(user_id)
            .bind(usage_date)
            .execute(&mut **tx)
            .await
            .map_err(|_| ApiError::internal("Failed to rebuild token usage daily aggregates"))?;
        let aggregate_rows = sqlx::query(token_usage_daily_aggregate_query())
            .bind(user_id)
            .bind(start)
            .bind(end)
            .fetch_all(&mut **tx)
            .await
            .map_err(|_| ApiError::internal("Failed to rebuild token usage daily aggregates"))?;
        for row in aggregate_rows {
            let aggregate = token_usage_daily_aggregate_row_from_pg(row);
            sqlx::query(token_usage_daily_insert_query())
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
                .map_err(|_| {
                    ApiError::internal("Failed to rebuild token usage daily aggregates")
                })?;
        }
    }

    Ok(())
}

async fn audit_admin_model_preset_in_tx(
    tx: &mut sqlx::Transaction<'_, Postgres>,
    admin: &AdminUser,
    headers: &HeaderMap,
    action: &str,
    target_id: Uuid,
    detail: &Value,
) -> Result<(), ApiError> {
    let ip_address = ip_address_from_headers(headers);
    sqlx::query(admin_model_preset_audit_insert_query())
        .bind(Uuid::new_v4())
        .bind(admin.0.id)
        .bind(action)
        .bind(target_id.to_string())
        .bind(detail)
        .bind(&ip_address)
        .execute(&mut **tx)
        .await
        .map_err(|_| ApiError::internal("Failed to audit admin model preset mutation"))?;
    Ok(())
}

async fn audit_admin_user_in_tx(
    tx: &mut sqlx::Transaction<'_, Postgres>,
    admin: &AdminUser,
    headers: &HeaderMap,
    action: &str,
    target_id: Uuid,
    detail: &Value,
) -> Result<(), ApiError> {
    let ip_address = ip_address_from_headers(headers);
    sqlx::query(admin_user_audit_insert_query())
        .bind(Uuid::new_v4())
        .bind(admin.0.id)
        .bind(action)
        .bind(target_id.to_string())
        .bind(detail)
        .bind(&ip_address)
        .execute(&mut **tx)
        .await
        .map_err(|_| ApiError::internal("Failed to audit admin user mutation"))?;
    Ok(())
}

async fn load_admin_user_row(pool: &PgPool, user_id: Uuid) -> Result<AdminUserRow, ApiError> {
    let row = sqlx::query(admin_user_detail_query())
        .bind(user_id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load admin user"))?
        .ok_or_else(|| ApiError::not_found("User not found"))?;
    Ok(admin_user_row_from_pg(row))
}

async fn count_admin_users(pool: &PgPool) -> Result<i64, ApiError> {
    let row = sqlx::query(admin_user_admin_count_query())
        .fetch_one(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to count admin users"))?;
    Ok(row.get("count"))
}

async fn load_admin_model_preset_mutation_row(
    pool: &PgPool,
    preset_id: Uuid,
) -> Result<AdminModelPresetMutationRow, ApiError> {
    let row = sqlx::query(admin_model_preset_mutation_detail_query())
        .bind(preset_id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load admin model preset"))?
        .ok_or_else(|| ApiError::not_found("Model Preset not found"))?;
    Ok(admin_model_preset_mutation_row_from_pg(row))
}

async fn load_catalog_preset_seed(
    pool: &PgPool,
    provider_id: &str,
    model_id: &str,
) -> Result<CatalogPresetSeed, ApiError> {
    let row = sqlx::query(
        "SELECT m.model_id, m.max_output_tokens, m.capabilities, m.pricing, \
         p.api_url, p.metadata FROM model_catalog_models m \
         JOIN model_catalog_providers p ON p.provider_id = m.provider_id \
         WHERE m.provider_id = $1 AND m.model_id = $2 \
           AND m.available = TRUE AND p.available = TRUE LIMIT 1",
    )
    .bind(provider_id)
    .bind(model_id)
    .fetch_optional(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load model catalog entry"))?
    .ok_or_else(|| ApiError::not_found("Model catalog entry not found or unavailable"))?;
    let metadata: Value = row.get("metadata");
    let npm = metadata
        .get("npm")
        .and_then(Value::as_str)
        .unwrap_or_default();
    let provider = match provider_id {
        "openai" => "openai",
        "anthropic" => "claude",
        "google" | "google-vertex" => "gemini",
        "novelai" => "novelai",
        _ if npm.contains("openai") => "openai",
        _ if npm.contains("anthropic") => "claude",
        _ if npm.contains("google") => "gemini",
        _ => {
            return Err(ApiError::unprocessable(format!(
                "Catalog provider {provider_id} has no supported runtime adapter"
            )));
        }
    }
    .to_string();
    let max_output_tokens = row
        .get::<Option<i32>, _>("max_output_tokens")
        .ok_or_else(|| ApiError::unprocessable("Catalog model has no maximum output limit"))?;
    let pricing: Value = row.get("pricing");
    let price = |key: &str| pricing.get(key).and_then(Value::as_f64).unwrap_or(0.0);
    Ok(CatalogPresetSeed {
        provider,
        base_url: row.get("api_url"),
        model_name: row.get("model_id"),
        max_output_tokens,
        capabilities: row.get("capabilities"),
        input_price_per_million: price("input"),
        cache_read_input_price_per_million: price("cache_read"),
        output_price_per_million: price("output"),
    })
}

async fn ensure_admin_model_preset_update_compatible(
    pool: &PgPool,
    preset_id: Uuid,
    preset_type: &str,
) -> Result<(), ApiError> {
    let final_preset_type = preset_type.to_string();
    let rows = sqlx::query(admin_model_task_default_refs_for_preset_query())
        .bind(preset_id)
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load admin model task defaults"))?;
    for row in rows {
        let task_ref = admin_model_task_default_ref_row_from_pg(row);
        let required =
            expected_preset_type_for_task(&task_ref.task_type).map_err(ApiError::bad_request)?;
        if required != final_preset_type {
            return Err(ApiError::conflict(format!(
                "Preset is referenced by an admin task default for task_type={} and cannot be changed to preset_type={}",
                task_ref.task_type, final_preset_type
            )));
        }
    }
    Ok(())
}

fn header_value(headers: &HeaderMap, name: &str) -> Option<String> {
    headers
        .get(name)
        .and_then(|value| value.to_str().ok())
        .filter(|value| !value.is_empty())
        .map(ToOwned::to_owned)
}

fn truncate_chars(value: String, max_chars: usize) -> String {
    value.chars().take(max_chars).collect()
}

pub(crate) fn ip_address_from_headers(headers: &HeaderMap) -> Option<String> {
    header_value(headers, "x-real-ip")
        .or_else(|| {
            header_value(headers, "x-forwarded-for")
                .map(|value| value.split(',').next().unwrap_or("").trim().to_string())
        })
        .filter(|value| !value.is_empty())
        .map(|value| truncate_chars(value, 45))
}

fn admin_audit_log_response_from_row(row: AdminAuditLogRow) -> AdminAuditLogResponse {
    AdminAuditLogResponse {
        id: row.id,
        admin_id: row.admin_id,
        admin_email: row.admin_email,
        admin_username: row.admin_username,
        action: row.action,
        target_type: row.target_type,
        target_id: row.target_id,
        detail: row.detail,
        ip_address: row.ip_address,
        created_at: row.created_at,
    }
}

fn error_log_stats_response_from_rows(
    total: i64,
    level_counts: Vec<ErrorLogLevelCountRow>,
    last_24h: i64,
) -> ErrorLogStatsResponse {
    ErrorLogStatsResponse {
        total,
        by_level: level_counts
            .into_iter()
            .map(|row| (row.level, row.count))
            .collect(),
        last_24h,
    }
}

fn error_log_response_from_row(row: ErrorLogRow) -> ErrorLogResponse {
    ErrorLogResponse {
        id: row.id,
        created_at: row.created_at,
        level: row.level,
        source: row.source,
        message: row.message,
        stack_trace: row.stack_trace,
        request_id: row.request_id,
        path: row.path,
        method: row.method,
        status_code: row.status_code,
        user_id: row.user_id,
        ip_address: row.ip_address,
        user_agent: row.user_agent,
        context: row.context,
    }
}

fn validate_admin_audit_log_pagination(
    page: Option<u32>,
    per_page: Option<u32>,
) -> Result<(u32, u32), ApiError> {
    let page = page.unwrap_or(DEFAULT_ADMIN_AUDIT_LOG_PAGE);
    if page == 0 {
        return Err(ApiError::unprocessable("page must be at least 1"));
    }

    let per_page = per_page.unwrap_or(DEFAULT_ADMIN_AUDIT_LOG_PER_PAGE);
    if !(1..=MAX_ADMIN_AUDIT_LOG_PER_PAGE).contains(&per_page) {
        return Err(ApiError::unprocessable(
            "per_page must be between 1 and 100",
        ));
    }

    Ok((page, per_page))
}

fn validate_admin_user_pagination(
    page: Option<u32>,
    per_page: Option<u32>,
) -> Result<(u32, u32), ApiError> {
    let page = page.unwrap_or(DEFAULT_ADMIN_USER_PAGE);
    if page == 0 {
        return Err(ApiError::unprocessable("page must be at least 1"));
    }

    let per_page = per_page.unwrap_or(DEFAULT_ADMIN_USER_PER_PAGE);
    if !(1..=MAX_ADMIN_USER_PER_PAGE).contains(&per_page) {
        return Err(ApiError::unprocessable(
            "per_page must be between 1 and 100",
        ));
    }

    Ok((page, per_page))
}

fn validate_error_log_pagination(
    page: Option<u32>,
    per_page: Option<u32>,
) -> Result<(u32, u32), ApiError> {
    let page = page.unwrap_or(DEFAULT_ERROR_LOG_PAGE);
    if page == 0 {
        return Err(ApiError::unprocessable("page must be at least 1"));
    }

    let per_page = per_page.unwrap_or(DEFAULT_ERROR_LOG_PER_PAGE);
    if !(1..=MAX_ERROR_LOG_PER_PAGE).contains(&per_page) {
        return Err(ApiError::unprocessable(
            "per_page must be between 1 and 100",
        ));
    }

    Ok((page, per_page))
}

fn push_admin_user_filters(
    builder: &mut QueryBuilder<'_, Postgres>,
    search: Option<&str>,
    role: Option<&str>,
    status: Option<&str>,
) {
    let mut has_filter = false;
    if let Some(search) = search.filter(|value| !value.is_empty()) {
        builder.push(" WHERE (email ILIKE ");
        builder
            .push_bind(format!("%{search}%"))
            .push(" OR username ILIKE ")
            .push_bind(format!("%{search}%"))
            .push(")");
        has_filter = true;
    }
    if let Some(role) = role.filter(|value| !value.is_empty()) {
        if has_filter {
            builder.push(" AND ");
        } else {
            builder.push(" WHERE ");
        }
        builder.push("role = ").push_bind(role.to_owned());
        has_filter = true;
    }
    if let Some(status) = status.filter(|value| !value.is_empty()) {
        if has_filter {
            builder.push(" AND ");
        } else {
            builder.push(" WHERE ");
        }
        builder.push("status = ").push_bind(status.to_owned());
    }
}

fn escape_like_pattern(raw: &str) -> String {
    let mut out = String::with_capacity(raw.len());
    for ch in raw.chars() {
        if matches!(ch, '\\' | '%' | '_') {
            out.push('\\');
        }
        out.push(ch);
    }
    out
}

fn parse_optional_rfc3339(
    raw: Option<&str>,
    field: &str,
) -> Result<Option<DateTime<Utc>>, ApiError> {
    let Some(trimmed) = raw.map(str::trim).filter(|value| !value.is_empty()) else {
        return Ok(None);
    };
    DateTime::parse_from_rfc3339(trimmed)
        .map(|dt| Some(dt.with_timezone(&Utc)))
        .map_err(|_| ApiError::unprocessable(format!("{field} must be a valid RFC3339 timestamp")))
}

fn parse_optional_uuid(raw: Option<&str>, field: &str) -> Result<Option<Uuid>, ApiError> {
    let Some(trimmed) = raw.map(str::trim).filter(|value| !value.is_empty()) else {
        return Ok(None);
    };
    Uuid::parse_str(trimmed)
        .map(Some)
        .map_err(|_| ApiError::unprocessable(format!("{field} must be a valid UUID")))
}

fn validate_optional_status_code(code: Option<i32>) -> Result<Option<i32>, ApiError> {
    if let Some(value) = code
        && !(100..=599).contains(&value)
    {
        return Err(ApiError::unprocessable(
            "status_code must be between 100 and 599",
        ));
    }
    Ok(code)
}

#[derive(Debug, Clone, Default)]
struct AdminAuditLogFilterParams<'a> {
    action: Option<&'a str>,
    admin_id: Option<Uuid>,
    target_type: Option<&'a str>,
    target_id: Option<&'a str>,
    from: Option<DateTime<Utc>>,
    to: Option<DateTime<Utc>>,
}

fn push_clause(builder: &mut QueryBuilder<'_, Postgres>, has_filter: &mut bool) {
    if *has_filter {
        builder.push(" AND ");
    } else {
        builder.push(" WHERE ");
        *has_filter = true;
    }
}

fn push_admin_audit_log_filters(
    builder: &mut QueryBuilder<'_, Postgres>,
    filters: &AdminAuditLogFilterParams<'_>,
) {
    let mut has_filter = false;
    if let Some(action) = filters
        .action
        .map(str::trim)
        .filter(|value| !value.is_empty())
    {
        push_clause(builder, &mut has_filter);
        builder.push("l.action = ").push_bind(action.to_owned());
    }
    if let Some(admin_id) = filters.admin_id {
        push_clause(builder, &mut has_filter);
        builder.push("l.admin_id = ").push_bind(admin_id);
    }
    if let Some(target_type) = filters
        .target_type
        .map(str::trim)
        .filter(|value| !value.is_empty())
    {
        push_clause(builder, &mut has_filter);
        builder
            .push("l.target_type = ")
            .push_bind(target_type.to_owned());
    }
    if let Some(target_id) = filters
        .target_id
        .map(str::trim)
        .filter(|value| !value.is_empty())
    {
        push_clause(builder, &mut has_filter);
        builder
            .push("l.target_id = ")
            .push_bind(target_id.to_owned());
    }
    if let Some(from) = filters.from {
        push_clause(builder, &mut has_filter);
        builder.push("l.created_at >= ").push_bind(from);
    }
    if let Some(to) = filters.to {
        push_clause(builder, &mut has_filter);
        builder.push("l.created_at <= ").push_bind(to);
    }
}

#[derive(Debug, Clone, Default)]
struct ErrorLogFilterParams<'a> {
    level: Option<&'a str>,
    source: Option<&'a str>,
    path: Option<&'a str>,
    user_id: Option<Uuid>,
    request_id: Option<&'a str>,
    status_code: Option<i32>,
    q: Option<&'a str>,
    start_date: Option<DateTime<Utc>>,
    end_date: Option<DateTime<Utc>>,
}

fn push_error_log_filters(
    builder: &mut QueryBuilder<'_, Postgres>,
    filters: &ErrorLogFilterParams<'_>,
) {
    let mut has_filter = false;
    if let Some(level) = filters
        .level
        .map(str::trim)
        .filter(|value| !value.is_empty())
    {
        push_clause(builder, &mut has_filter);
        builder.push("level = ").push_bind(level.to_owned());
    }
    if let Some(source) = filters
        .source
        .map(str::trim)
        .filter(|value| !value.is_empty())
    {
        push_clause(builder, &mut has_filter);
        builder.push("source = ").push_bind(source.to_owned());
    }
    if let Some(path) = filters
        .path
        .map(str::trim)
        .filter(|value| !value.is_empty())
    {
        push_clause(builder, &mut has_filter);
        builder
            .push("path ILIKE ")
            .push_bind(format!("%{}%", escape_like_pattern(path)))
            .push(" ESCAPE '\\'");
    }
    if let Some(user_id) = filters.user_id {
        push_clause(builder, &mut has_filter);
        builder.push("user_id = ").push_bind(user_id);
    }
    if let Some(request_id) = filters
        .request_id
        .map(str::trim)
        .filter(|value| !value.is_empty())
    {
        push_clause(builder, &mut has_filter);
        builder
            .push("request_id ILIKE ")
            .push_bind(format!("{}%", escape_like_pattern(request_id)))
            .push(" ESCAPE '\\'");
    }
    if let Some(status_code) = filters.status_code {
        push_clause(builder, &mut has_filter);
        builder.push("status_code = ").push_bind(status_code);
    }
    if let Some(q) = filters.q.map(str::trim).filter(|value| !value.is_empty()) {
        let pattern = format!("%{}%", escape_like_pattern(q));
        push_clause(builder, &mut has_filter);
        builder
            .push("(message ILIKE ")
            .push_bind(pattern.clone())
            .push(" ESCAPE '\\' OR COALESCE(path, '') ILIKE ")
            .push_bind(pattern)
            .push(" ESCAPE '\\')");
    }
    if let Some(start_date) = filters.start_date {
        push_clause(builder, &mut has_filter);
        builder.push("created_at >= ").push_bind(start_date);
    }
    if let Some(end_date) = filters.end_date {
        push_clause(builder, &mut has_filter);
        builder.push("created_at <= ").push_bind(end_date);
    }
}

async fn load_or_create_system_settings(pool: &PgPool) -> Result<SystemSettingsRow, ApiError> {
    if let Some(row) = sqlx::query(system_settings_query())
        .bind(GLOBAL_SYSTEM_SETTINGS_SCOPE)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load system settings"))?
    {
        return Ok(row_from_pg(row));
    }

    if let Some(row) = sqlx::query(system_settings_insert_default_query())
        .bind(GLOBAL_SYSTEM_SETTINGS_SCOPE)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to create default system settings"))?
    {
        return Ok(row_from_pg(row));
    }

    sqlx::query(system_settings_query())
        .bind(GLOBAL_SYSTEM_SETTINGS_SCOPE)
        .fetch_one(pool)
        .await
        .map(row_from_pg)
        .map_err(|_| ApiError::internal("Failed to load system settings"))
}

pub async fn read_system_settings(
    State(state): State<AppState>,
    _admin: AdminUser,
) -> Result<Json<AdminSystemSettingsResponse>, ApiError> {
    let pool = db_pool(&state)?;
    let row = load_or_create_system_settings(pool).await?;

    Ok(Json(response_from_row(row)))
}

pub async fn read_hindsight_config(
    State(state): State<AppState>,
    _admin: AdminUser,
) -> Result<Json<AdminHindsightConfigResponse>, ApiError> {
    let health = state
        .hindsight
        .health_ready()
        .await
        .map_err(map_hindsight_error)?;
    let runtime_status = health
        .get("status")
        .and_then(Value::as_str)
        .filter(|status| !status.trim().is_empty())
        .ok_or_else(|| ApiError::internal("Hindsight health response is missing status"))?;

    Ok(Json(AdminHindsightConfigResponse {
        deployment: state.hindsight_deployment_config.clone(),
        runtime_status: runtime_status.to_string(),
    }))
}

pub async fn update_system_settings(
    State(state): State<AppState>,
    admin: AdminUser,
    headers: HeaderMap,
    Json(body): Json<AdminSystemSettingsUpdateRequest>,
) -> Result<Json<AdminSystemSettingsResponse>, ApiError> {
    let pool = db_pool(&state)?;
    let current = load_or_create_system_settings(pool).await?;
    if body
        .model_catalog_sync_interval_hours
        .is_some_and(|value| value < 0)
    {
        return Err(ApiError::unprocessable(
            "model_catalog_sync_interval_hours must be greater than or equal to 0",
        ));
    }
    if body.allow_public_registration.is_none() && body.model_catalog_sync_interval_hours.is_none()
    {
        return Ok(Json(response_from_row(current)));
    }
    let next_allow_public_registration = body
        .allow_public_registration
        .unwrap_or(current.allow_public_registration);
    let next_model_catalog_sync_interval_hours = body
        .model_catalog_sync_interval_hours
        .unwrap_or(current.model_catalog_sync_interval_hours);

    if current.allow_public_registration == next_allow_public_registration
        && current.model_catalog_sync_interval_hours == next_model_catalog_sync_interval_hours
    {
        return Ok(Json(response_from_row(current)));
    }

    let mut detail = serde_json::Map::new();
    if current.allow_public_registration != next_allow_public_registration {
        detail.insert(
            "allow_public_registration".to_string(),
            serde_json::json!({
                "from": current.allow_public_registration,
                "to": next_allow_public_registration,
            }),
        );
    }
    if current.model_catalog_sync_interval_hours != next_model_catalog_sync_interval_hours {
        detail.insert(
            "model_catalog_sync_interval_hours".to_string(),
            serde_json::json!({
                "from": current.model_catalog_sync_interval_hours,
                "to": next_model_catalog_sync_interval_hours,
            }),
        );
    }
    let ip_address = ip_address_from_headers(&headers);
    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to update system settings"))?;

    let updated_row = sqlx::query(system_settings_update_registration_query())
        .bind(next_allow_public_registration)
        .bind(next_model_catalog_sync_interval_hours)
        .bind(GLOBAL_SYSTEM_SETTINGS_SCOPE)
        .fetch_optional(&mut *tx)
        .await
        .map_err(|_| ApiError::internal("Failed to update system settings"))?;

    let Some(updated_row) = updated_row else {
        tx.commit()
            .await
            .map_err(|_| ApiError::internal("Failed to update system settings"))?;
        let latest = load_or_create_system_settings(pool).await?;
        return Ok(Json(response_from_row(latest)));
    };

    sqlx::query(system_settings_audit_insert_query())
        .bind(Uuid::new_v4())
        .bind(admin.0.id)
        .bind(GLOBAL_SYSTEM_SETTINGS_SCOPE)
        .bind(Value::Object(detail))
        .bind(&ip_address)
        .execute(&mut *tx)
        .await
        .map_err(|_| ApiError::internal("Failed to audit system settings update"))?;
    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to update system settings"))?;

    Ok(Json(response_from_row(row_from_pg(updated_row))))
}

pub async fn read_admin_stats(
    State(state): State<AppState>,
    _admin: AdminUser,
) -> Result<Json<AdminStatsResponse>, ApiError> {
    let pool = db_pool(&state)?;
    let row = sqlx::query(admin_stats_query())
        .fetch_one(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load admin stats"))?;

    Ok(Json(admin_stats_response_from_row(
        admin_stats_row_from_pg(row),
    )))
}

fn decode_pipeline_counts(
    row: &sqlx::postgres::PgRow,
) -> Result<AdminPipelineQueueCounts, ApiError> {
    let map_err = |_| ApiError::internal("Failed to decode pipeline health counts");
    Ok(AdminPipelineQueueCounts {
        pending: row.try_get("pending_count").map_err(map_err)?,
        running: row.try_get("running_count").map_err(map_err)?,
        failed: row.try_get("failed_count").map_err(map_err)?,
    })
}

pub async fn read_admin_usage_summary(
    State(state): State<AppState>,
    _admin: AdminUser,
) -> Result<Json<AdminUsageSummaryResponse>, ApiError> {
    let pool = db_pool(&state)?;
    let (today_cutoff, d7_cutoff, d30_cutoff) = usage_window_cutoffs(Utc::now());
    let usage_row = sqlx::query(admin_usage_summary_query())
        .bind(today_cutoff)
        .bind(d7_cutoff)
        .bind(d30_cutoff)
        .fetch_one(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load admin usage summary"))?;
    let map_usage_err = |_| ApiError::internal("Failed to decode admin usage summary");
    let today = AdminUsageWindowSummary {
        request_count: usage_row.try_get("today_requests").map_err(map_usage_err)?,
        prompt_tokens: usage_row
            .try_get("today_prompt_tokens")
            .map_err(map_usage_err)?,
        completion_tokens: usage_row
            .try_get("today_completion_tokens")
            .map_err(map_usage_err)?,
        total_tokens: usage_row
            .try_get("today_total_tokens")
            .map_err(map_usage_err)?,
        estimated_cost: usage_row
            .try_get("today_estimated_cost")
            .map_err(map_usage_err)?,
    };
    let last_7_days = AdminUsageWindowSummary {
        request_count: usage_row.try_get("d7_requests").map_err(map_usage_err)?,
        prompt_tokens: usage_row
            .try_get("d7_prompt_tokens")
            .map_err(map_usage_err)?,
        completion_tokens: usage_row
            .try_get("d7_completion_tokens")
            .map_err(map_usage_err)?,
        total_tokens: usage_row
            .try_get("d7_total_tokens")
            .map_err(map_usage_err)?,
        estimated_cost: usage_row
            .try_get("d7_estimated_cost")
            .map_err(map_usage_err)?,
    };
    let last_30_days = AdminUsageWindowSummary {
        request_count: usage_row.try_get("d30_requests").map_err(map_usage_err)?,
        prompt_tokens: usage_row
            .try_get("d30_prompt_tokens")
            .map_err(map_usage_err)?,
        completion_tokens: usage_row
            .try_get("d30_completion_tokens")
            .map_err(map_usage_err)?,
        total_tokens: usage_row
            .try_get("d30_total_tokens")
            .map_err(map_usage_err)?,
        estimated_cost: usage_row
            .try_get("d30_estimated_cost")
            .map_err(map_usage_err)?,
    };

    let async_jobs_row = sqlx::query(admin_async_jobs_health_query())
        .fetch_one(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load async jobs health"))?;
    let social_tasks_row = sqlx::query(admin_social_generation_tasks_health_query())
        .fetch_one(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load social generation task health"))?;
    let bark_row = sqlx::query(admin_bark_deliveries_health_query())
        .fetch_one(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load Bark delivery health"))?;
    let social_memory_row = sqlx::query(admin_social_memory_jobs_health_query())
        .fetch_one(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load social memory job health"))?;

    Ok(Json(AdminUsageSummaryResponse {
        today,
        last_7_days,
        last_30_days,
        pipeline_health: AdminPipelineHealthResponse {
            async_jobs: decode_pipeline_counts(&async_jobs_row)?,
            social_generation_tasks: decode_pipeline_counts(&social_tasks_row)?,
            bark_notification_deliveries: decode_pipeline_counts(&bark_row)?,
            social_memory_jobs: decode_pipeline_counts(&social_memory_row)?,
        },
    }))
}

pub async fn read_admin_user(
    Path(user_id): Path<Uuid>,
    State(state): State<AppState>,
    _admin: AdminUser,
) -> Result<Json<AdminUserResponse>, ApiError> {
    let pool = db_pool(&state)?;
    let row = sqlx::query(admin_user_detail_query())
        .bind(user_id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load admin user"))?
        .ok_or_else(|| ApiError::not_found("User not found"))?;

    Ok(Json(admin_user_response_from_row(admin_user_row_from_pg(
        row,
    ))))
}

pub async fn read_admin_users(
    Query(query): Query<AdminUserListQuery>,
    State(state): State<AppState>,
    _admin: AdminUser,
) -> Result<Json<AdminUserListResponse>, ApiError> {
    let (page, per_page) = validate_admin_user_pagination(query.page, query.per_page)?;
    let pool = db_pool(&state)?;

    let mut count_builder: QueryBuilder<'_, Postgres> = QueryBuilder::new(admin_user_count_query());
    push_admin_user_filters(
        &mut count_builder,
        query.search.as_deref(),
        query.role.as_deref(),
        query.status.as_deref(),
    );
    let count_row = count_builder
        .build()
        .fetch_one(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to count admin users"))?;
    let total: i64 = count_row.get("count");

    let offset = i64::from(page - 1) * i64::from(per_page);
    let mut builder: QueryBuilder<'_, Postgres> = QueryBuilder::new(admin_user_list_query());
    push_admin_user_filters(
        &mut builder,
        query.search.as_deref(),
        query.role.as_deref(),
        query.status.as_deref(),
    );
    builder
        .push(" ORDER BY created_at DESC OFFSET ")
        .push_bind(offset)
        .push(" LIMIT ")
        .push_bind(i64::from(per_page));

    let rows = builder
        .build()
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load admin users"))?;

    Ok(Json(AdminUserListResponse {
        items: rows
            .into_iter()
            .map(admin_user_row_from_pg)
            .map(admin_user_response_from_row)
            .collect(),
        total,
        page,
        per_page,
    }))
}

pub async fn create_admin_user(
    State(state): State<AppState>,
    admin: AdminUser,
    headers: HeaderMap,
    Json(body): Json<AdminUserCreateRequest>,
) -> Result<(StatusCode, Json<AdminUserResponse>), ApiError> {
    validate_admin_user_create(&body)?;
    let pool = db_pool(&state)?;
    let email = body.email.to_lowercase();
    let password_hash = hash_password(&body.password, state.bcrypt_cost)
        .map_err(|_| ApiError::internal("Failed to hash admin user password"))?;
    let default_display = default_display_settings();

    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to create admin user"))?;
    let row = match sqlx::query(admin_user_create_query())
        .bind(Uuid::new_v4())
        .bind(&email)
        .bind(&password_hash)
        .bind(&body.username)
        .bind(DEFAULT_TIMEZONE)
        .bind(&default_display)
        .bind(&body.role)
        .fetch_one(&mut *tx)
        .await
    {
        Ok(row) => row,
        Err(err) => {
            if let Some(db_err) = err.as_database_error()
                && db_err.is_unique_violation()
            {
                return Err(ApiError::conflict("Email already registered"));
            }
            return Err(ApiError::internal("Failed to create admin user"));
        }
    };
    let response = admin_user_response_from_row(admin_user_row_from_pg(row));
    sqlx::query(
        "INSERT INTO user_profiles (id, user_id, username, is_default) \
         VALUES (gen_random_uuid(), $1, $2, true)",
    )
    .bind(response.id)
    .bind(&body.username)
    .execute(&mut *tx)
    .await
    .map_err(|_| ApiError::internal("Failed to create default user profile"))?;
    audit_admin_user_in_tx(
        &mut tx,
        &admin,
        &headers,
        "user.create",
        response.id,
        &admin_user_create_audit_detail(&email, &body.role),
    )
    .await?;
    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to create admin user"))?;

    Ok((StatusCode::CREATED, Json(response)))
}

pub async fn update_admin_user(
    Path(user_id): Path<Uuid>,
    State(state): State<AppState>,
    admin: AdminUser,
    headers: HeaderMap,
    Json(body): Json<AdminUserUpdateRequest>,
) -> Result<Json<AdminUserResponse>, ApiError> {
    validate_admin_user_update(&body)?;
    let pool = db_pool(&state)?;
    let current = load_admin_user_row(pool, user_id).await?;
    let changes = admin_user_update_changes(&current, &body, admin.0.id)?;
    let AdminUserUpdateChanges {
        next_username,
        next_role,
        next_status,
        audit_changes,
        audit_action,
        changed,
    } = changes;
    if current.role == "admin" && next_role != "admin" && count_admin_users(pool).await? <= 1 {
        return Err(ApiError::bad_request("Cannot remove the last admin"));
    }
    if !changed {
        return Ok(Json(admin_user_response_from_row(current)));
    }
    let should_revoke_sessions = current.status != "disabled" && next_status == "disabled";

    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to update admin user"))?;
    let row = sqlx::query(admin_user_update_query())
        .bind(&next_username)
        .bind(&next_role)
        .bind(&next_status)
        .bind(user_id)
        .fetch_optional(&mut *tx)
        .await
        .map_err(|_| ApiError::internal("Failed to update admin user"))?
        .ok_or_else(|| ApiError::not_found("User not found"))?;
    let response = admin_user_response_from_row(admin_user_row_from_pg(row));
    if should_revoke_sessions {
        revoke_user_sessions(&mut tx, user_id, "account_disabled").await?;
    }
    if let Some(action) = audit_action {
        audit_admin_user_in_tx(&mut tx, &admin, &headers, action, user_id, &audit_changes).await?;
    }
    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to update admin user"))?;

    Ok(Json(response))
}

pub async fn reset_admin_user_password(
    Path(user_id): Path<Uuid>,
    State(state): State<AppState>,
    admin: AdminUser,
    headers: HeaderMap,
    Json(body): Json<AdminUserPasswordResetRequest>,
) -> Result<StatusCode, ApiError> {
    validate_admin_user_password_reset(&body)?;
    let pool = db_pool(&state)?;
    let current = load_admin_user_row(pool, user_id).await?;
    let password_hash = hash_password(&body.password, state.bcrypt_cost)
        .map_err(|_| ApiError::internal("Failed to hash admin user password"))?;

    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to reset admin user password"))?;
    sqlx::query(admin_user_password_reset_query())
        .bind(&password_hash)
        .bind(user_id)
        .execute(&mut *tx)
        .await
        .map_err(|_| ApiError::internal("Failed to reset admin user password"))?;
    revoke_user_sessions(&mut tx, user_id, "password_reset").await?;
    audit_admin_user_in_tx(
        &mut tx,
        &admin,
        &headers,
        "user.password_reset",
        user_id,
        &admin_user_password_reset_audit_detail(&current),
    )
    .await?;
    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to reset admin user password"))?;

    Ok(StatusCode::NO_CONTENT)
}

pub async fn revoke_admin_user_sessions(
    Path(user_id): Path<Uuid>,
    State(state): State<AppState>,
    admin: AdminUser,
    headers: HeaderMap,
) -> Result<Json<AdminRevokeSessionsResponse>, ApiError> {
    if user_id == admin.0.id {
        return Err(ApiError::bad_request("Cannot revoke your own sessions"));
    }
    let pool = db_pool(&state)?;
    let current = load_admin_user_row(pool, user_id).await?;

    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to revoke user sessions"))?;
    let revoked_count = revoke_user_sessions(&mut tx, user_id, "admin_revoked").await?;
    audit_admin_user_in_tx(
        &mut tx,
        &admin,
        &headers,
        "user.revoke_sessions",
        user_id,
        &admin_user_revoke_sessions_audit_detail(&current, revoked_count),
    )
    .await?;
    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to revoke user sessions"))?;

    Ok(Json(AdminRevokeSessionsResponse { revoked_count }))
}

pub async fn delete_admin_user(
    Path(user_id): Path<Uuid>,
    State(state): State<AppState>,
    admin: AdminUser,
    headers: HeaderMap,
) -> Result<StatusCode, ApiError> {
    if user_id == admin.0.id {
        return Err(ApiError::forbidden("Cannot delete yourself"));
    }
    let pool = db_pool(&state)?;
    let current = load_admin_user_row(pool, user_id).await?;
    if current.role == "admin" && count_admin_users(pool).await? <= 1 {
        return Err(ApiError::bad_request("Cannot delete the last admin"));
    }

    let characters = sqlx::query(admin_user_character_banks_query())
        .bind(user_id)
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load user character banks"))?;
    for character in characters {
        let character_id: Uuid = character.get("id");
        let character_name: String = character.get("name");
        let bank_id = memory_bank_id(user_id, character_id);
        state
            .hindsight
            .bank_request(
                Method::PUT,
                &bank_id,
                &[],
                &[],
                Some(json!({"name": character_name})),
            )
            .await
            .map_err(map_hindsight_error)?;
        state
            .hindsight
            .bank_request(Method::DELETE, &bank_id, &[], &[], None)
            .await
            .map_err(map_hindsight_error)?;
    }

    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to delete admin user"))?;
    revoke_user_sessions(&mut tx, user_id, "user_deleted").await?;
    audit_admin_user_in_tx(
        &mut tx,
        &admin,
        &headers,
        "user.delete",
        user_id,
        &admin_user_delete_audit_detail(&current),
    )
    .await?;
    sqlx::query(admin_user_delete_query())
        .bind(user_id)
        .execute(&mut *tx)
        .await
        .map_err(|_| ApiError::internal("Failed to delete admin user"))?;
    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to delete admin user"))?;

    Ok(StatusCode::NO_CONTENT)
}

pub async fn read_admin_model_presets(
    State(state): State<AppState>,
    _admin: AdminUser,
    Query(query): Query<AdminModelPresetQuery>,
) -> Result<Json<Vec<AdminModelPresetResponse>>, ApiError> {
    let canonical_filter = query
        .preset_type
        .filter(|value| !value.is_empty())
        .map(|preset_type| resolve_model_preset_request_filter(&preset_type))
        .transpose()
        .map_err(ApiError::bad_request)?;
    let pool = db_pool(&state)?;
    let rows = sqlx::query(admin_model_preset_list_query())
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to list admin model presets"))?;

    Ok(Json(
        rows.into_iter()
            .map(admin_model_preset_row_from_pg)
            .map(admin_model_preset_response_from_row)
            .filter(|row| match canonical_filter.as_ref() {
                Some(preset_type) => row.preset_type == *preset_type,
                None => true,
            })
            .collect(),
    ))
}

pub async fn read_admin_model_preset(
    Path(preset_id): Path<Uuid>,
    State(state): State<AppState>,
    _admin: AdminUser,
) -> Result<Json<AdminModelPresetResponse>, ApiError> {
    let pool = db_pool(&state)?;
    let row = sqlx::query(admin_model_preset_detail_query())
        .bind(preset_id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load admin model preset"))?
        .ok_or_else(|| ApiError::not_found("Model Preset not found"))?;

    Ok(Json(admin_model_preset_response_from_row(
        admin_model_preset_row_from_pg(row),
    )))
}

pub async fn read_admin_model_preset_impact(
    Path(preset_id): Path<Uuid>,
    State(state): State<AppState>,
    _admin: AdminUser,
) -> Result<Json<ModelReferenceImpactResponse>, ApiError> {
    let pool = db_pool(&state)?;
    let exists =
        sqlx::query("SELECT id FROM model_presets WHERE id = $1 AND user_id IS NULL LIMIT 1")
            .bind(preset_id)
            .fetch_optional(pool)
            .await
            .map_err(|_| ApiError::internal("Failed to load admin model preset"))?;
    if exists.is_none() {
        return Err(ApiError::not_found("Model Preset not found"));
    }
    let row = sqlx::query(admin_model_preset_impact_query())
        .bind(preset_id)
        .fetch_one(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load model preset impact"))?;
    let map_err = |_| ApiError::internal("Failed to decode model preset impact");
    Ok(Json(ModelReferenceImpactResponse {
        model_entries_count: 0,
        conversations_count: row.try_get("conversations_count").map_err(map_err)?,
        user_profiles_count: row.try_get("user_profiles_count").map_err(map_err)?,
        task_defaults_count: row.try_get("task_defaults_count").map_err(map_err)?,
        // `prompt_templates` has no `model_preset_id` column in the current schema.
        prompt_templates_count: 0,
    }))
}

pub async fn create_admin_model_preset(
    State(state): State<AppState>,
    admin: AdminUser,
    headers: HeaderMap,
    Json(body): Json<AdminModelPresetCreateRequest>,
) -> Result<(StatusCode, Json<AdminModelPresetResponse>), ApiError> {
    validate_admin_model_preset_create(&body)?;
    let preset_type =
        resolve_model_preset_request_filter(&body.preset_type).map_err(ApiError::bad_request)?;
    let encryption_key = encryption_key_from_state(&state)?;
    let encrypted_key = encrypt_api_key(&body.api_key, &encryption_key)
        .map_err(|_| ApiError::internal("Failed to encrypt model preset credential"))?;
    let hint = Some(key_hint(&body.api_key));
    let pool = db_pool(&state)?;
    let catalog_seed = match (&body.catalog_provider_id, &body.catalog_model_id) {
        (Some(provider_id), Some(model_id)) => {
            Some(load_catalog_preset_seed(pool, provider_id, model_id).await?)
        }
        (None, None) => None,
        _ => unreachable!("catalog identity pair was validated"),
    };
    let provider = catalog_seed
        .as_ref()
        .map(|seed| seed.provider.as_str())
        .unwrap_or(&body.provider);
    let base_url = catalog_seed
        .as_ref()
        .and_then(|seed| seed.base_url.as_ref())
        .or(body.base_url.as_ref());
    let model_name = catalog_seed
        .as_ref()
        .map(|seed| seed.model_name.as_str())
        .unwrap_or(&body.model_name);
    validate_len(model_name, "model_name", 1, Some(100))?;
    let max_output_tokens = catalog_seed
        .as_ref()
        .map(|seed| seed.max_output_tokens)
        .or(body.max_output_tokens)
        .expect("custom max output was validated");
    let capabilities = catalog_seed
        .as_ref()
        .map(|seed| seed.capabilities.clone())
        .or_else(|| body.capabilities.clone())
        .expect("custom capabilities were validated");
    let input_price = catalog_seed
        .as_ref()
        .map(|seed| seed.input_price_per_million)
        .unwrap_or(body.input_price_per_million);
    let cache_read_price = catalog_seed
        .as_ref()
        .map(|seed| seed.cache_read_input_price_per_million)
        .unwrap_or(body.cache_read_input_price_per_million);
    let output_price = catalog_seed
        .as_ref()
        .map(|seed| seed.output_price_per_million)
        .unwrap_or(body.output_price_per_million);

    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to create admin model preset"))?;
    let row = sqlx::query(admin_model_preset_create_query())
        .bind(Uuid::new_v4())
        .bind(&body.name)
        .bind(provider)
        .bind(base_url)
        .bind(&encrypted_key)
        .bind(&hint)
        .bind(model_name)
        .bind(&body.catalog_provider_id)
        .bind(&body.catalog_model_id)
        .bind(max_output_tokens)
        .bind(&capabilities)
        .bind(body.is_enabled)
        .bind(&preset_type)
        .bind(input_price)
        .bind(body.cache_write_input_price_per_million)
        .bind(cache_read_price)
        .bind(output_price)
        .fetch_one(&mut *tx)
        .await
        .map_err(|_| ApiError::internal("Failed to create admin model preset"))?;
    let preset_id: Uuid = row.get("id");
    let response_row = sqlx::query(admin_model_preset_detail_query())
        .bind(preset_id)
        .fetch_one(&mut *tx)
        .await
        .map_err(|_| ApiError::internal("Failed to load created admin model preset"))?;
    let response =
        admin_model_preset_response_from_row(admin_model_preset_row_from_pg(response_row));
    reprice_model_preset_usage_in_tx(&mut tx, response.id, &pricing_from_response(&response))
        .await?;
    audit_admin_model_preset_in_tx(
        &mut tx,
        &admin,
        &headers,
        "model_preset.create",
        response.id,
        &admin_model_preset_create_audit_detail(&response),
    )
    .await?;
    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to create admin model preset"))?;

    Ok((StatusCode::CREATED, Json(response)))
}

pub async fn update_admin_model_preset(
    Path(preset_id): Path<Uuid>,
    State(state): State<AppState>,
    admin: AdminUser,
    headers: HeaderMap,
    Json(body): Json<AdminModelPresetUpdateRequest>,
) -> Result<Json<AdminModelPresetResponse>, ApiError> {
    validate_admin_model_preset_update(&body)?;
    let encryption_key = encryption_key_from_state(&state)?;
    let pool = db_pool(&state)?;
    let current = load_admin_model_preset_mutation_row(pool, preset_id).await?;
    let plan = build_admin_model_preset_update_plan(&current, &body, &encryption_key)?;
    ensure_admin_model_preset_update_compatible(pool, preset_id, &plan.preset_type).await?;

    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to update admin model preset"))?;
    let row = sqlx::query(admin_model_preset_update_query())
        .bind(&plan.name)
        .bind(&plan.provider)
        .bind(&plan.base_url)
        .bind(&plan.encrypted_key)
        .bind(&plan.key_hint)
        .bind(&plan.model_name)
        .bind(plan.max_output_tokens)
        .bind(&plan.capabilities)
        .bind(plan.is_enabled)
        .bind(&plan.preset_type)
        .bind(plan.input_price_per_million)
        .bind(plan.cache_write_input_price_per_million)
        .bind(plan.cache_read_input_price_per_million)
        .bind(plan.output_price_per_million)
        .bind(preset_id)
        .fetch_optional(&mut *tx)
        .await
        .map_err(|_| ApiError::internal("Failed to update admin model preset"))?
        .ok_or_else(|| ApiError::not_found("Model Preset not found"))?;
    let preset_id: Uuid = row.get("id");
    let response_row = sqlx::query(admin_model_preset_detail_query())
        .bind(preset_id)
        .fetch_one(&mut *tx)
        .await
        .map_err(|_| ApiError::internal("Failed to load updated admin model preset"))?;
    let response =
        admin_model_preset_response_from_row(admin_model_preset_row_from_pg(response_row));
    reprice_model_preset_usage_in_tx(&mut tx, response.id, &pricing_from_plan(&plan)).await?;
    audit_admin_model_preset_in_tx(
        &mut tx,
        &admin,
        &headers,
        "model_preset.update",
        response.id,
        &plan.changes,
    )
    .await?;
    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to update admin model preset"))?;

    Ok(Json(response))
}

pub async fn delete_admin_model_preset(
    Path(preset_id): Path<Uuid>,
    State(state): State<AppState>,
    admin: AdminUser,
    headers: HeaderMap,
) -> Result<StatusCode, ApiError> {
    let pool = db_pool(&state)?;
    let current = load_admin_model_preset_mutation_row(pool, preset_id).await?;
    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to delete admin model preset"))?;
    let mut cleared_task_defaults =
        sqlx::query(admin_model_task_defaults_delete_for_preset_query())
            .bind(preset_id)
            .fetch_all(&mut *tx)
            .await
            .map_err(|_| ApiError::internal("Failed to clear admin model task defaults"))?
            .into_iter()
            .map(|row| row.get::<String, _>("task_type"))
            .collect::<Vec<_>>();
    cleared_task_defaults.sort();
    audit_admin_model_preset_in_tx(
        &mut tx,
        &admin,
        &headers,
        "model_preset.delete",
        preset_id,
        &admin_model_preset_delete_audit_detail(&current, &cleared_task_defaults),
    )
    .await?;
    sqlx::query(
        "UPDATE conversations SET model_configuration_invalidated_at = NOW(), updated_at = NOW() \
         WHERE model_preset_id = $1",
    )
    .bind(preset_id)
    .execute(&mut *tx)
    .await
    .map_err(|_| ApiError::internal("Failed to invalidate conversation model selections"))?;
    sqlx::query(
        "UPDATE user_model_profiles SET selection_invalidated_at = NOW(), updated_at = NOW() \
         WHERE model_preset_id = $1",
    )
    .bind(preset_id)
    .execute(&mut *tx)
    .await
    .map_err(|_| ApiError::internal("Failed to invalidate user model selections"))?;
    sqlx::query(admin_model_preset_delete_query())
        .bind(preset_id)
        .execute(&mut *tx)
        .await
        .map_err(|_| ApiError::internal("Failed to delete admin model preset"))?;
    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to delete admin model preset"))?;

    Ok(StatusCode::NO_CONTENT)
}

pub async fn validate_admin_model_preset(
    Path(preset_id): Path<Uuid>,
    State(state): State<AppState>,
    _admin: AdminUser,
) -> Result<Json<AdminModelPresetValidateResponse>, ApiError> {
    let pool = db_pool(&state)?;
    let encryption_key = encryption_key_from_state(&state)?;
    let row = sqlx::query(admin_model_preset_validation_query())
        .bind(preset_id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load admin model preset"))?
        .ok_or_else(|| ApiError::not_found("Model Preset not found"))?;
    let preset = admin_model_preset_validation_row_from_pg(row);
    let api_key = decrypt_api_key(&preset.encrypted_key, &encryption_key)
        .map_err(|_| ApiError::internal("Failed to decrypt model preset credential"))?;
    let (is_valid, message) =
        validate_provider_api_key(&preset.provider, &api_key, preset.base_url.as_deref()).await;
    sqlx::query(admin_model_preset_validation_update_query())
        .bind(is_valid)
        .bind(preset.id)
        .execute(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to update admin model preset validation"))?;

    Ok(Json(AdminModelPresetValidateResponse {
        id: preset.id,
        is_valid,
        message,
    }))
}

pub async fn decrypt_admin_model_preset_key(
    Path(preset_id): Path<Uuid>,
    State(state): State<AppState>,
    admin: AdminUser,
    headers: HeaderMap,
) -> Result<Json<AdminModelPresetDecryptResponse>, ApiError> {
    let pool = db_pool(&state)?;
    let encryption_key = encryption_key_from_state(&state)?;
    let row = sqlx::query(admin_model_preset_validation_query())
        .bind(preset_id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load admin model preset"))?
        .ok_or_else(|| ApiError::not_found("Model Preset not found"))?;
    let preset = admin_model_preset_validation_row_from_pg(row);
    let api_key = decrypt_api_key(&preset.encrypted_key, &encryption_key)
        .map_err(|_| ApiError::internal("Failed to decrypt model preset credential"))?;
    let detail = admin_model_preset_decrypt_audit_detail(&preset);
    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to audit admin model preset decrypt"))?;
    audit_admin_model_preset_in_tx(
        &mut tx,
        &admin,
        &headers,
        ADMIN_MODEL_PRESET_DECRYPT_AUDIT_ACTION,
        preset.id,
        &detail,
    )
    .await?;
    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to audit admin model preset decrypt"))?;

    Ok(Json(AdminModelPresetDecryptResponse {
        id: preset.id,
        api_key,
    }))
}

pub async fn read_admin_model_task_defaults(
    State(state): State<AppState>,
    _admin: AdminUser,
) -> Result<Json<Vec<AdminModelTaskDefaultResponse>>, ApiError> {
    let pool = db_pool(&state)?;
    let rows = sqlx::query(admin_model_task_default_list_query())
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load admin model task defaults"))?;
    let rows_by_task: HashMap<String, AdminModelTaskDefaultRow> = rows
        .into_iter()
        .map(admin_model_task_default_row_from_pg)
        .map(|row| (row.task_type.clone(), row))
        .collect();

    Ok(Json(
        ADMIN_MODEL_TASK_TYPES
            .iter()
            .map(|task_type| {
                admin_model_task_default_response(task_type, rows_by_task.get(*task_type))
            })
            .collect(),
    ))
}

pub async fn read_admin_model_task_default(
    Path(task_type): Path<String>,
    State(state): State<AppState>,
    _admin: AdminUser,
) -> Result<Json<AdminModelTaskDefaultResponse>, ApiError> {
    if !ADMIN_MODEL_TASK_TYPES.contains(&task_type.as_str()) {
        return Err(ApiError::bad_request(format!(
            "Invalid task_type. Must be one of: {:?}",
            ADMIN_MODEL_TASK_TYPES
        )));
    }

    let pool = db_pool(&state)?;
    let rows = sqlx::query(admin_model_task_default_list_query())
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load admin model task defaults"))?;
    let rows_by_task: HashMap<String, AdminModelTaskDefaultRow> = rows
        .into_iter()
        .map(admin_model_task_default_row_from_pg)
        .map(|row| (row.task_type.clone(), row))
        .collect();

    Ok(Json(admin_model_task_default_response(
        &task_type,
        rows_by_task.get(&task_type),
    )))
}

pub async fn update_admin_model_task_default(
    Path(task_type): Path<String>,
    State(state): State<AppState>,
    admin: AdminUser,
    headers: HeaderMap,
    Json(body): Json<AdminModelTaskDefaultUpdateRequest>,
) -> Result<Json<AdminModelTaskDefaultResponse>, ApiError> {
    if !ADMIN_MODEL_TASK_TYPES.contains(&task_type.as_str()) {
        return Err(ApiError::bad_request(format!(
            "Invalid task_type. Must be one of: {:?}",
            ADMIN_MODEL_TASK_TYPES
        )));
    }

    let pool = db_pool(&state)?;
    let preset_row = sqlx::query(global_model_preset_for_task_default_query())
        .bind(body.model_preset_id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load admin model preset"))?
        .ok_or_else(|| ApiError::not_found("Model Preset not found"))?;
    let preset = admin_model_preset_row_from_pg(preset_row);
    validate_admin_model_task_default_preset_availability(&preset, preset.catalog_available)?;
    let preset_type = validate_admin_model_task_default_preset(&task_type, &preset)?;
    let detail = serde_json::json!({
        "task_type": task_type.clone(),
        "model_preset_id": preset.id.to_string(),
        "name": preset.name.clone(),
        "provider": preset.provider.clone(),
        "model_name": preset.model_name.clone(),
        "preset_type": preset_type,
    });
    let ip_address = ip_address_from_headers(&headers);

    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to update admin model task default"))?;
    let mutation_row = match sqlx::query(admin_model_task_default_update_query())
        .bind(preset.id)
        .bind(&task_type)
        .fetch_optional(&mut *tx)
        .await
        .map_err(|_| ApiError::internal("Failed to update admin model task default"))?
    {
        Some(row) => row,
        None => sqlx::query(admin_model_task_default_insert_query())
            .bind(Uuid::new_v4())
            .bind(&task_type)
            .bind(preset.id)
            .fetch_one(&mut *tx)
            .await
            .map_err(|_| ApiError::internal("Failed to create admin model task default"))?,
    };
    sqlx::query(admin_model_task_default_audit_insert_query())
        .bind(Uuid::new_v4())
        .bind(admin.0.id)
        .bind(&task_type)
        .bind(&detail)
        .bind(&ip_address)
        .execute(&mut *tx)
        .await
        .map_err(|_| ApiError::internal("Failed to audit admin model task default update"))?;
    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to update admin model task default"))?;

    Ok(Json(admin_model_task_default_response(
        &task_type,
        Some(&admin_model_task_default_mutation_row_from_pg(
            mutation_row,
            &preset,
        )),
    )))
}

pub async fn clear_admin_model_task_default(
    Path(task_type): Path<String>,
    State(state): State<AppState>,
    admin: AdminUser,
    headers: HeaderMap,
) -> Result<StatusCode, ApiError> {
    if !ADMIN_MODEL_TASK_TYPES.contains(&task_type.as_str()) {
        return Err(ApiError::bad_request(format!(
            "Invalid task_type. Must be one of: {:?}",
            ADMIN_MODEL_TASK_TYPES
        )));
    }

    let pool = db_pool(&state)?;
    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to clear admin model task default"))?;
    let existing = sqlx::query(admin_model_task_default_detail_for_clear_query())
        .bind(&task_type)
        .fetch_optional(&mut *tx)
        .await
        .map_err(|_| ApiError::internal("Failed to load admin model task default"))?;
    if let Some(row) = existing {
        let map_err = |_| ApiError::internal("Failed to decode admin model task default");
        let preset_id: Uuid = row.try_get("model_preset_id").map_err(map_err)?;
        let preset_name: Option<String> = row.try_get("preset_name").map_err(map_err)?;
        let provider: Option<String> = row.try_get("provider").map_err(map_err)?;
        let model_name: Option<String> = row.try_get("model_name").map_err(map_err)?;
        let preset_type: Option<String> = row.try_get("preset_type").map_err(map_err)?;
        let deleted = sqlx::query(admin_model_task_default_delete_query())
            .bind(&task_type)
            .execute(&mut *tx)
            .await
            .map_err(|_| ApiError::internal("Failed to clear admin model task default"))?;
        if should_audit_task_default_clear(deleted.rows_affected()) {
            let detail = serde_json::json!({
                "task_type": task_type.clone(),
                "model_preset_id": preset_id.to_string(),
                "name": preset_name,
                "provider": provider,
                "model_name": model_name,
                "preset_type": preset_type,
            });
            let ip_address = ip_address_from_headers(&headers);
            sqlx::query(admin_model_task_default_clear_audit_insert_query())
                .bind(Uuid::new_v4())
                .bind(admin.0.id)
                .bind(&task_type)
                .bind(&detail)
                .bind(&ip_address)
                .execute(&mut *tx)
                .await
                .map_err(|_| {
                    ApiError::internal("Failed to audit admin model task default clear")
                })?;
        }
    }
    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to clear admin model task default"))?;

    Ok(StatusCode::NO_CONTENT)
}

pub async fn read_admin_audit_logs(
    Query(query): Query<AdminAuditLogQuery>,
    State(state): State<AppState>,
    _admin: AdminUser,
) -> Result<Json<AdminAuditLogListResponse>, ApiError> {
    let (page, per_page) = validate_admin_audit_log_pagination(query.page, query.per_page)?;
    let from = parse_optional_rfc3339(query.from.as_deref(), "from")?;
    let to = parse_optional_rfc3339(query.to.as_deref(), "to")?;
    if let (Some(from_ts), Some(to_ts)) = (from, to)
        && from_ts > to_ts
    {
        return Err(ApiError::unprocessable("from must be on or before to"));
    }
    let filters = AdminAuditLogFilterParams {
        action: query.action.as_deref(),
        admin_id: query.admin_id,
        target_type: query.target_type.as_deref(),
        target_id: query.target_id.as_deref(),
        from,
        to,
    };
    let pool = db_pool(&state)?;

    let mut count_builder: QueryBuilder<'_, Postgres> =
        QueryBuilder::new(admin_audit_log_count_query());
    push_admin_audit_log_filters(&mut count_builder, &filters);
    let count_row = count_builder
        .build()
        .fetch_one(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to count admin audit logs"))?;
    let total: i64 = count_row
        .try_get("count")
        .map_err(|_| ApiError::internal("Failed to decode admin audit log count"))?;

    let offset = i64::from(page - 1) * i64::from(per_page);
    let mut builder: QueryBuilder<'_, Postgres> = QueryBuilder::new(admin_audit_log_list_query());
    push_admin_audit_log_filters(&mut builder, &filters);
    builder
        .push(" ORDER BY l.created_at DESC OFFSET ")
        .push_bind(offset)
        .push(" LIMIT ")
        .push_bind(i64::from(per_page));

    let rows = builder
        .build()
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load admin audit logs"))?;

    let items = rows
        .into_iter()
        .map(|row| admin_audit_log_row_from_pg(row).map(admin_audit_log_response_from_row))
        .collect::<Result<Vec<_>, _>>()?;

    Ok(Json(AdminAuditLogListResponse {
        items,
        total,
        page,
        per_page,
    }))
}

pub async fn read_error_log_stats(
    State(state): State<AppState>,
    _admin: AdminUser,
) -> Result<Json<ErrorLogStatsResponse>, ApiError> {
    let pool = db_pool(&state)?;
    let total_row = sqlx::query(error_log_total_query())
        .fetch_one(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to count error logs"))?;
    let total: i64 = total_row.get("count");

    let level_rows = sqlx::query(error_log_by_level_query())
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to count error logs by level"))?
        .into_iter()
        .map(error_log_level_count_row_from_pg)
        .collect();

    let cutoff = Utc::now() - Duration::hours(24);
    let last_24h_row = sqlx::query(error_log_last_24h_query())
        .bind(cutoff)
        .fetch_one(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to count recent error logs"))?;
    let last_24h: i64 = last_24h_row.get("count");

    Ok(Json(error_log_stats_response_from_rows(
        total, level_rows, last_24h,
    )))
}

pub async fn read_error_log(
    Path(error_id): Path<Uuid>,
    State(state): State<AppState>,
    _admin: AdminUser,
) -> Result<Json<ErrorLogResponse>, ApiError> {
    let pool = db_pool(&state)?;
    let row = sqlx::query(error_log_detail_query())
        .bind(error_id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load error log"))?
        .ok_or_else(|| ApiError::not_found("Error log not found"))?;

    Ok(Json(error_log_response_from_row(error_log_row_from_pg(
        row,
    ))))
}

pub async fn read_error_logs(
    Query(query): Query<ErrorLogListQuery>,
    State(state): State<AppState>,
    _admin: AdminUser,
) -> Result<Json<ErrorLogListResponse>, ApiError> {
    let (page, per_page) = validate_error_log_pagination(query.page, query.per_page)?;
    let user_id = parse_optional_uuid(query.user_id.as_deref(), "user_id")?;
    let status_code = validate_optional_status_code(query.status_code)?;
    if let (Some(start), Some(end)) = (query.start_date, query.end_date)
        && start > end
    {
        return Err(ApiError::unprocessable(
            "start_date must be on or before end_date",
        ));
    }
    let filters = ErrorLogFilterParams {
        level: query.level.as_deref(),
        source: query.source.as_deref(),
        path: query.path.as_deref(),
        user_id,
        request_id: query.request_id.as_deref(),
        status_code,
        q: query.q.as_deref(),
        start_date: query.start_date,
        end_date: query.end_date,
    };
    let pool = db_pool(&state)?;

    let mut count_builder: QueryBuilder<'_, Postgres> = QueryBuilder::new(error_log_total_query());
    push_error_log_filters(&mut count_builder, &filters);
    let count_row = count_builder
        .build()
        .fetch_one(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to count error logs"))?;
    let total: i64 = count_row
        .try_get("count")
        .map_err(|_| ApiError::internal("Failed to decode error log count"))?;

    let offset = i64::from(page - 1) * i64::from(per_page);
    let mut builder: QueryBuilder<'_, Postgres> = QueryBuilder::new(error_log_list_query());
    push_error_log_filters(&mut builder, &filters);
    builder
        .push(" ORDER BY created_at DESC OFFSET ")
        .push_bind(offset)
        .push(" LIMIT ")
        .push_bind(i64::from(per_page));

    let rows = builder
        .build()
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load error logs"))?;

    Ok(Json(ErrorLogListResponse {
        items: rows
            .into_iter()
            .map(error_log_row_from_pg)
            .map(error_log_response_from_row)
            .collect(),
        total,
        page,
        per_page,
    }))
}

pub async fn delete_error_log(
    Path(error_id): Path<Uuid>,
    State(state): State<AppState>,
    admin: AdminUser,
    headers: HeaderMap,
) -> Result<StatusCode, ApiError> {
    let pool = db_pool(&state)?;
    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to delete error log"))?;
    let row = sqlx::query(error_log_delete_single_query())
        .bind(error_id)
        .fetch_optional(&mut *tx)
        .await
        .map_err(|_| ApiError::internal("Failed to delete error log"))?
        .ok_or_else(|| ApiError::not_found("Error log not found"))?;
    let map_err = |_| ApiError::internal("Failed to decode deleted error log");
    let detail = serde_json::json!({
        "level": row.try_get::<String, _>("level").map_err(map_err)?,
        "source": row.try_get::<String, _>("source").map_err(map_err)?,
        "request_id": row.try_get::<Option<String>, _>("request_id").map_err(map_err)?,
        "path": row.try_get::<Option<String>, _>("path").map_err(map_err)?,
        "status_code": row.try_get::<Option<i32>, _>("status_code").map_err(map_err)?,
    });
    let ip_address = ip_address_from_headers(&headers);
    sqlx::query(error_log_delete_audit_insert_query())
        .bind(Uuid::new_v4())
        .bind(admin.0.id)
        .bind(error_id.to_string())
        .bind(&detail)
        .bind(&ip_address)
        .execute(&mut *tx)
        .await
        .map_err(|_| ApiError::internal("Failed to audit error log deletion"))?;
    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to delete error log"))?;

    Ok(StatusCode::NO_CONTENT)
}

pub async fn delete_error_logs(
    State(state): State<AppState>,
    _admin: AdminUser,
    Json(body): Json<ErrorLogDeleteRequest>,
) -> Result<Json<ErrorLogDeleteResponse>, ApiError> {
    let pool = db_pool(&state)?;

    let deleted = if let Some(ids) = body.ids.filter(|ids| !ids.is_empty()) {
        let mut builder: QueryBuilder<'_, Postgres> =
            QueryBuilder::new("DELETE FROM error_logs WHERE id IN (");
        let mut separated = builder.separated(", ");
        for id in ids {
            separated.push_bind(id);
        }
        separated.push_unseparated(")");
        builder
            .build()
            .execute(pool)
            .await
            .map_err(|_| ApiError::internal("Failed to delete error logs"))?
            .rows_affected()
    } else if let Some(before_date) = body.before_date {
        sqlx::query(error_log_delete_before_date_query())
            .bind(before_date)
            .execute(pool)
            .await
            .map_err(|_| ApiError::internal("Failed to delete error logs"))?
            .rows_affected()
    } else {
        0
    };

    Ok(Json(ErrorLogDeleteResponse { deleted }))
}

pub async fn cleanup_error_logs(
    State(state): State<AppState>,
    _admin: AdminUser,
    Json(body): Json<ErrorLogCleanupRequest>,
) -> Result<(StatusCode, Json<ErrorLogCleanupResponse>), ApiError> {
    validate_error_log_cleanup_retention_days(body.retention_days)?;
    let redis_client = state
        .redis_client
        .as_ref()
        .ok_or_else(|| ApiError::internal("redis not configured"))?;
    let payload = serde_json::to_string(&error_log_cleanup_task_payload(body.retention_days)?)
        .map_err(|_| ApiError::internal("Failed to enqueue error-log cleanup task"))?;
    let mut conn = redis_client
        .get_multiplexed_async_connection()
        .await
        .map_err(|_| ApiError::internal("Failed to enqueue error-log cleanup task"))?;
    let _: i64 = conn
        .lpush(&state.error_log_cleanup_queue_name, payload)
        .await
        .map_err(|_| ApiError::internal("Failed to enqueue error-log cleanup task"))?;

    Ok((
        StatusCode::ACCEPTED,
        Json(ErrorLogCleanupResponse {
            status: "cleanup_scheduled".to_string(),
            retention_days: body.retention_days,
        }),
    ))
}

#[cfg(test)]
mod tests {
    use std::sync::Arc;

    use async_trait::async_trait;
    use axum::{
        Json,
        extract::Path,
        extract::Query,
        extract::State,
        http::{HeaderMap, StatusCode},
    };
    use chrono::{DateTime, Utc};
    use serde_json::{Value, json};
    use uuid::Uuid;

    use super::{
        ADMIN_MODEL_PRESET_DECRYPT_AUDIT_ACTION, ADMIN_MODEL_TASK_TYPES, AdminAuditLogFilterParams,
        AdminAuditLogQuery, AdminAuditLogResponse, AdminAuditLogRow, AdminHindsightConfigResponse,
        AdminModelPresetCreateRequest, AdminModelPresetMutationRow, AdminModelPresetQuery,
        AdminModelPresetResponse, AdminModelPresetRow, AdminModelPresetUpdateRequest,
        AdminModelPresetValidationRow, AdminModelTaskDefaultResponse, AdminModelTaskDefaultRow,
        AdminModelTaskDefaultUpdateRequest, AdminStatsResponse, AdminStatsRow,
        AdminSystemSettingsResponse, AdminSystemSettingsUpdateRequest, AdminUserCreateRequest,
        AdminUserListQuery, AdminUserListResponse, AdminUserPasswordResetRequest,
        AdminUserResponse, AdminUserRow, AdminUserUpdateChanges, AdminUserUpdateRequest,
        ErrorLogCleanupRequest, ErrorLogCleanupResponse, ErrorLogDeleteRequest,
        ErrorLogDeleteResponse, ErrorLogFilterParams, ErrorLogLevelCountRow, ErrorLogListQuery,
        ErrorLogListResponse, ErrorLogResponse, ErrorLogRow, ErrorLogStatsResponse,
        SystemSettingsRow, admin_async_jobs_health_query, admin_audit_log_count_query,
        admin_audit_log_list_query, admin_audit_log_response_from_row,
        admin_bark_deliveries_health_query, admin_model_preset_audit_insert_query,
        admin_model_preset_create_audit_detail, admin_model_preset_create_query,
        admin_model_preset_decrypt_audit_detail, admin_model_preset_delete_audit_detail,
        admin_model_preset_delete_query, admin_model_preset_detail_query,
        admin_model_preset_impact_query, admin_model_preset_list_query,
        admin_model_preset_response_from_row, admin_model_preset_update_query,
        admin_model_preset_validation_query, admin_model_preset_validation_update_query,
        admin_model_task_default_audit_insert_query,
        admin_model_task_default_clear_audit_insert_query, admin_model_task_default_delete_query,
        admin_model_task_default_detail_for_clear_query, admin_model_task_default_insert_query,
        admin_model_task_default_list_query, admin_model_task_default_response,
        admin_model_task_default_update_query, admin_model_task_defaults_delete_for_preset_query,
        admin_social_generation_tasks_health_query, admin_social_memory_jobs_health_query,
        admin_stats_query, admin_stats_response_from_row, admin_usage_summary_query,
        admin_user_admin_count_query, admin_user_audit_insert_query, admin_user_count_query,
        admin_user_create_audit_detail, admin_user_create_query, admin_user_delete_audit_detail,
        admin_user_delete_query, admin_user_detail_query, admin_user_list_query,
        admin_user_password_reset_audit_detail, admin_user_password_reset_query,
        admin_user_response_from_row, admin_user_revoke_sessions_audit_detail,
        admin_user_update_changes, admin_user_update_query, build_admin_model_preset_update_plan,
        cleanup_error_logs, clear_admin_model_task_default, create_admin_model_preset,
        create_admin_user, decrypt_admin_model_preset_key, default_display_settings,
        delete_admin_model_preset, delete_admin_user, delete_error_log, delete_error_logs,
        error_log_by_level_query, error_log_cleanup_task_payload,
        error_log_delete_audit_insert_query, error_log_delete_before_date_query,
        error_log_delete_single_query, error_log_detail_query, error_log_last_24h_query,
        error_log_list_query, error_log_response_from_row, error_log_stats_response_from_rows,
        error_log_total_query, escape_like_pattern, global_model_preset_for_task_default_query,
        ip_address_from_headers, parse_optional_rfc3339, parse_optional_uuid,
        read_admin_audit_logs, read_admin_model_preset, read_admin_model_preset_impact,
        read_admin_model_presets, read_admin_model_task_default, read_admin_model_task_defaults,
        read_admin_stats, read_admin_usage_summary, read_admin_user, read_admin_users,
        read_error_log, read_error_log_stats, read_error_logs, read_hindsight_config,
        read_system_settings, response_from_row, revoke_admin_user_sessions,
        should_audit_task_default_clear, system_settings_audit_insert_query,
        system_settings_insert_default_query, system_settings_query,
        system_settings_update_registration_query, update_admin_model_preset,
        update_admin_model_task_default, update_admin_user, update_system_settings,
        usage_window_cutoffs, validate_admin_model_preset, validate_admin_model_preset_create,
        validate_admin_model_preset_update, validate_admin_model_task_default_preset,
        validate_admin_model_task_default_preset_availability, validate_admin_user_create,
        validate_admin_user_password_reset, validate_admin_user_update,
        validate_error_log_cleanup_retention_days, validate_optional_status_code,
    };
    use crate::{
        app::AppState,
        hindsight::{HindsightError, HindsightPort},
        public_api::middleware::{AdminUser, AuthUser},
    };
    use sqlx::{Postgres, QueryBuilder};
    use std::collections::BTreeMap;

    struct HealthyHindsight;

    #[async_trait]
    impl HindsightPort for HealthyHindsight {
        async fn health_ready(&self) -> Result<Value, HindsightError> {
            Ok(json!({"status": "healthy"}))
        }

        async fn bank_request(
            &self,
            _method: reqwest::Method,
            _bank_id: &str,
            _path: &[&str],
            _query: &[(String, String)],
            _body: Option<Value>,
        ) -> Result<Value, HindsightError> {
            Err(HindsightError::InvalidResponse(
                "bank request is not expected in this test".to_string(),
            ))
        }
    }

    fn sample_admin() -> AdminUser {
        AdminUser(AuthUser {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000009001").expect("uuid should parse"),
            email: "admin@example.com".to_string(),
            username: "admin".to_string(),
            timezone: "Asia/Shanghai".to_string(),
            display_settings: json!({}),
            status: "active".to_string(),
            role: "admin".to_string(),
            last_online_at: Some(Utc::now()),
        })
    }

    fn state_with_encryption_key() -> AppState {
        let mut state = AppState::test_stub();
        state.encryption_key_b64 = Some("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=".to_string());
        state
    }

    fn ts(value: &str) -> DateTime<Utc> {
        value.parse().expect("timestamp should parse")
    }

    fn sample_user_id() -> Uuid {
        Uuid::parse_str("00000000-0000-0000-0000-000000009111").expect("uuid should parse")
    }

    fn sample_audit_id() -> Uuid {
        Uuid::parse_str("00000000-0000-0000-0000-000000009222").expect("uuid should parse")
    }

    fn sample_error_id() -> Uuid {
        Uuid::parse_str("00000000-0000-0000-0000-000000009333").expect("uuid should parse")
    }

    fn sample_admin_user_row() -> AdminUserRow {
        AdminUserRow {
            id: sample_user_id(),
            email: "user@example.com".to_string(),
            username: "User".to_string(),
            role: "user".to_string(),
            status: "active".to_string(),
            timezone: "Asia/Shanghai".to_string(),
            last_online_at: Some(ts("2026-01-03T00:00:00Z")),
            created_at: ts("2026-01-01T00:00:00Z"),
            updated_at: ts("2026-01-02T00:00:00Z"),
        }
    }

    fn sample_admin_user_response() -> AdminUserResponse {
        AdminUserResponse {
            id: sample_user_id(),
            email: "user@example.com".to_string(),
            username: "User".to_string(),
            role: "user".to_string(),
            status: "active".to_string(),
            timezone: "Asia/Shanghai".to_string(),
            last_online_at: Some(ts("2026-01-03T00:00:00Z")),
            created_at: ts("2026-01-01T00:00:00Z"),
            updated_at: ts("2026-01-02T00:00:00Z"),
        }
    }

    fn sample_model_preset_id() -> Uuid {
        Uuid::parse_str("00000000-0000-0000-0000-000000009444").expect("uuid should parse")
    }

    fn sample_model_task_default_id() -> Uuid {
        Uuid::parse_str("00000000-0000-0000-0000-000000009555").expect("uuid should parse")
    }

    fn sample_admin_model_preset_row(
        user_id: Option<Uuid>,
        preset_type: &str,
    ) -> AdminModelPresetRow {
        AdminModelPresetRow {
            id: sample_model_preset_id(),
            created_at: ts("2026-01-06T00:00:00Z"),
            updated_at: ts("2026-01-07T00:00:00Z"),
            user_id,
            name: "Default Chat".to_string(),
            provider: "openai".to_string(),
            base_url: Some("https://api.openai.com/v1".to_string()),
            key_hint: Some("sk-...abcd".to_string()),
            model_name: "gpt-5.6-terra".to_string(),
            catalog_provider_id: None,
            catalog_model_id: None,
            max_output_tokens: 65_535,
            capabilities: json!({"temperature": true}),
            is_enabled: true,
            preset_type: preset_type.to_string(),
            input_price_per_million: 0.15,
            cache_write_input_price_per_million: 0.075,
            cache_read_input_price_per_million: 0.01,
            output_price_per_million: 0.6,
            is_valid: true,
            catalog_available: true,
        }
    }

    fn sample_admin_model_preset_response(
        preset_type: &str,
        is_global: bool,
    ) -> AdminModelPresetResponse {
        AdminModelPresetResponse {
            id: sample_model_preset_id(),
            created_at: ts("2026-01-06T00:00:00Z"),
            updated_at: ts("2026-01-07T00:00:00Z"),
            name: "Default Chat".to_string(),
            provider: "openai".to_string(),
            base_url: Some("https://api.openai.com/v1".to_string()),
            key_hint: Some("sk-...abcd".to_string()),
            model_name: "gpt-5.6-terra".to_string(),
            catalog_provider_id: None,
            catalog_model_id: None,
            max_output_tokens: 65_535,
            capabilities: json!({"temperature": true}),
            is_enabled: true,
            preset_type: preset_type.to_string(),
            input_price_per_million: 0.15,
            cache_write_input_price_per_million: 0.075,
            cache_read_input_price_per_million: 0.01,
            output_price_per_million: 0.6,
            is_valid: true,
            catalog_available: true,
            is_global,
        }
    }

    fn sample_admin_model_task_default_row() -> AdminModelTaskDefaultRow {
        AdminModelTaskDefaultRow {
            id: sample_model_task_default_id(),
            created_at: ts("2026-01-08T00:00:00Z"),
            updated_at: ts("2026-01-09T00:00:00Z"),
            task_type: "main_chat".to_string(),
            model_preset_id: sample_model_preset_id(),
            preset_name: Some("Default Chat".to_string()),
            provider: Some("openai".to_string()),
            model_name: Some("gpt-5.6-terra".to_string()),
            preset_type: Some("text".to_string()),
        }
    }

    fn sample_admin_model_task_default_response() -> AdminModelTaskDefaultResponse {
        AdminModelTaskDefaultResponse {
            id: Some(sample_model_task_default_id()),
            task_type: "main_chat".to_string(),
            model_preset_id: Some(sample_model_preset_id()),
            preset_name: Some("Default Chat".to_string()),
            provider: Some("openai".to_string()),
            model_name: Some("gpt-5.6-terra".to_string()),
            preset_type: Some("text".to_string()),
            is_configured: true,
            created_at: Some(ts("2026-01-08T00:00:00Z")),
            updated_at: Some(ts("2026-01-09T00:00:00Z")),
        }
    }

    fn sample_error_log_row() -> ErrorLogRow {
        ErrorLogRow {
            id: sample_error_id(),
            created_at: ts("2026-01-05T00:00:00Z"),
            level: "error".to_string(),
            source: "backend".to_string(),
            message: "boom".to_string(),
            stack_trace: Some("traceback".to_string()),
            request_id: Some("req-1".to_string()),
            path: Some("/api/v1/chat".to_string()),
            method: Some("POST".to_string()),
            status_code: Some(500),
            user_id: Some(sample_user_id()),
            ip_address: Some("127.0.0.1".to_string()),
            user_agent: Some("pytest".to_string()),
            context: Some(json!({"conversation_id": "c1"})),
        }
    }

    fn sample_error_log_response() -> ErrorLogResponse {
        ErrorLogResponse {
            id: sample_error_id(),
            created_at: ts("2026-01-05T00:00:00Z"),
            level: "error".to_string(),
            source: "backend".to_string(),
            message: "boom".to_string(),
            stack_trace: Some("traceback".to_string()),
            request_id: Some("req-1".to_string()),
            path: Some("/api/v1/chat".to_string()),
            method: Some("POST".to_string()),
            status_code: Some(500),
            user_id: Some(sample_user_id()),
            ip_address: Some("127.0.0.1".to_string()),
            user_agent: Some("pytest".to_string()),
            context: Some(json!({"conversation_id": "c1"})),
        }
    }

    #[test]
    fn admin_system_settings_public_handler_prep_matches_current_response_shape() {
        let response = response_from_row(SystemSettingsRow {
            allow_public_registration: true,
            model_catalog_sync_interval_hours: 24,
            created_at: ts("2026-01-01T00:00:00Z"),
            updated_at: ts("2026-01-02T00:00:00Z"),
        });

        assert_eq!(
            response,
            AdminSystemSettingsResponse {
                allow_public_registration: true,
                model_catalog_sync_interval_hours: 24,
                created_at: ts("2026-01-01T00:00:00Z"),
                updated_at: ts("2026-01-02T00:00:00Z"),
            }
        );
    }

    #[tokio::test]
    async fn read_hindsight_config_returns_injected_environment_summary() {
        let mut state = AppState::test_stub();
        state.hindsight = Arc::new(HealthyHindsight);
        state.hindsight_deployment_config.version = "1.3.3-test".to_string();

        let Json(response): Json<AdminHindsightConfigResponse> =
            read_hindsight_config(State(state), sample_admin())
                .await
                .expect("healthy Hindsight config should be readable");

        assert_eq!(response.runtime_status, "healthy");
        assert_eq!(response.deployment.version, "1.3.3-test");
        assert_eq!(response.deployment.configuration_source, "environment");
        assert!(response.deployment.changes_require_restart);
    }

    #[test]
    fn admin_system_settings_public_handler_prep_has_default_and_update_queries() {
        let query = system_settings_query();
        assert!(query.contains("FROM system_settings"));
        assert!(query.contains("WHERE scope = $1"));
        assert!(query.contains("LIMIT 1"));

        let insert_query = system_settings_insert_default_query();
        assert!(insert_query.contains("INSERT INTO system_settings"));
        assert!(insert_query.contains("ON CONFLICT (scope) DO NOTHING"));
        assert!(insert_query.contains("RETURNING allow_public_registration"));

        let update_query = system_settings_update_registration_query();
        assert!(update_query.contains("UPDATE system_settings"));
        assert!(update_query.contains("SET allow_public_registration = $1"));
        assert!(update_query.contains("updated_at = NOW()"));
        assert!(update_query.contains("WHERE scope = $3"));
        assert!(update_query.contains("IS DISTINCT FROM $1"));

        let audit_query = system_settings_audit_insert_query();
        assert!(audit_query.contains("INSERT INTO admin_audit_logs"));
        assert!(audit_query.contains("'system_settings.update'"));
        assert!(audit_query.contains("'system_settings'"));
    }

    #[test]
    fn admin_stats_public_handler_prep_matches_current_response_shape() {
        let response = admin_stats_response_from_row(AdminStatsRow {
            total_users: 42,
            active_users: 39,
            disabled_users: 3,
            admin_users: 2,
            total_conversations: 128,
            total_messages: 4096,
        });

        assert_eq!(
            response,
            AdminStatsResponse {
                total_users: 42,
                active_users: 39,
                disabled_users: 3,
                admin_users: 2,
                total_conversations: 128,
                total_messages: 4096,
            }
        );
    }

    #[test]
    fn admin_stats_public_handler_prep_is_read_only_query_shape() {
        let query = admin_stats_query();

        assert!(query.contains("FROM users"));
        assert!(query.contains("FROM conversations"));
        assert!(query.contains("FROM chat_messages"));
        assert!(query.contains("status = 'active'"));
        assert!(query.contains("status = 'disabled'"));
        assert!(query.contains("role = 'admin'"));
        assert!(!query.contains("INSERT"));
        assert!(!query.contains("UPDATE"));
        assert!(!query.contains("DELETE"));
        assert!(!query.contains("admin_audit_logs"));
    }

    #[test]
    fn admin_user_detail_public_handler_prep_matches_current_response_shape() {
        let response = admin_user_response_from_row(sample_admin_user_row());

        assert_eq!(response, sample_admin_user_response());
    }

    #[test]
    fn admin_user_detail_public_handler_prep_is_read_only_query_shape() {
        let query = admin_user_detail_query();

        assert!(query.contains("FROM users"));
        assert!(query.contains("WHERE id = $1"));
        assert!(query.contains("LIMIT 1"));
        assert!(query.contains("last_online_at"));
        assert!(!query.contains("INSERT"));
        assert!(!query.contains("UPDATE"));
        assert!(!query.contains("DELETE"));
        assert!(!query.contains("admin_audit_logs"));
    }

    #[test]
    fn admin_user_list_public_handler_prep_matches_current_response_shape() {
        let response = AdminUserListResponse {
            items: vec![admin_user_response_from_row(sample_admin_user_row())],
            total: 1,
            page: 2,
            per_page: 10,
        };

        assert_eq!(
            response,
            AdminUserListResponse {
                items: vec![sample_admin_user_response()],
                total: 1,
                page: 2,
                per_page: 10,
            }
        );
    }

    #[test]
    fn admin_user_list_public_handler_prep_is_read_only_query_shape() {
        let mut count_builder: QueryBuilder<'_, Postgres> =
            QueryBuilder::new(admin_user_count_query());
        super::push_admin_user_filters(
            &mut count_builder,
            Some("alice"),
            Some("admin"),
            Some("active"),
        );
        let count_sql = count_builder.sql();
        assert!(count_sql.contains("FROM users"));
        assert!(count_sql.contains("WHERE (email ILIKE"));
        assert!(count_sql.contains("OR username ILIKE"));
        assert!(count_sql.contains("AND role ="));
        assert!(count_sql.contains("AND status ="));

        let mut list_builder: QueryBuilder<'_, Postgres> =
            QueryBuilder::new(admin_user_list_query());
        super::push_admin_user_filters(&mut list_builder, None, None, None);
        list_builder
            .push(" ORDER BY created_at DESC OFFSET ")
            .push_bind(20_i64)
            .push(" LIMIT ")
            .push_bind(20_i64);
        let list_sql = list_builder.sql();
        assert!(list_sql.contains("FROM users"));
        assert!(list_sql.contains("ORDER BY created_at DESC"));
        assert!(list_sql.contains("OFFSET"));
        assert!(list_sql.contains("LIMIT"));
        assert!(!list_sql.contains("INSERT"));
        assert!(!list_sql.contains("UPDATE"));
        assert!(!list_sql.contains("DELETE"));
        assert!(!list_sql.contains("admin_audit_logs"));
    }

    #[test]
    fn admin_user_list_public_handler_prep_validates_query_bounds() {
        let err = super::validate_admin_user_pagination(Some(0), Some(20))
            .expect_err("page zero should be rejected like current Query(ge=1)");
        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "page must be at least 1");

        let err = super::validate_admin_user_pagination(Some(1), Some(101))
            .expect_err("per_page above 100 should be rejected like current Query(le=100)");
        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "per_page must be between 1 and 100");

        assert_eq!(
            super::validate_admin_user_pagination(None, None).expect("defaults should pass"),
            (1, 20)
        );
    }

    #[test]
    fn admin_user_create_public_handler_prep_matches_current_defaults_and_validation() {
        let body = AdminUserCreateRequest {
            email: "USER@EXAMPLE.COM".to_string(),
            password: "password123".to_string(),
            username: "User".to_string(),
            role: "user".to_string(),
        };
        validate_admin_user_create(&body).expect("valid admin user create body should pass");

        let query = admin_user_create_query();
        assert!(query.contains("INSERT INTO users"));
        assert!(query.contains("email, password_hash, username, timezone, display_settings"));
        assert!(query.contains("'active'"));
        assert!(query.contains("RETURNING id, email, username, role, status"));
        assert!(!query.contains("admin_audit_logs"));

        assert_eq!(
            default_display_settings(),
            json!({
                "font_scale": "md",
                "chat_timestamp_format": "time_only",
                "theme_preset": "warm_gold",
            })
        );
        assert_eq!(
            admin_user_create_audit_detail("user@example.com", "admin"),
            json!({
                "email": "user@example.com",
                "role": "admin",
            })
        );

        let invalid_email = AdminUserCreateRequest {
            email: "not-an-email".to_string(),
            ..body
        };
        let err = validate_admin_user_create(&invalid_email)
            .expect_err("invalid email should match current EmailStr rejection");
        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "invalid email address");

        let short_password = AdminUserCreateRequest {
            email: "user@example.com".to_string(),
            password: "short".to_string(),
            username: "User".to_string(),
            role: "user".to_string(),
        };
        let err = validate_admin_user_create(&short_password)
            .expect_err("short password should match current min_length=8");
        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "password must be at least 8 character(s)");
    }

    #[test]
    fn admin_user_update_public_handler_prep_matches_current_guards_and_audit_changes() {
        let current = sample_admin_user_row();
        let role_body = AdminUserUpdateRequest {
            role: Some("admin".to_string()),
            status: None,
            username: None,
        };
        let changes = admin_user_update_changes(&current, &role_body, sample_admin().0.id)
            .expect("role change for another user should pass");
        let AdminUserUpdateChanges {
            next_username,
            next_role,
            next_status,
            audit_changes,
            audit_action,
            changed,
        } = changes;
        assert_eq!(next_username, current.username);
        assert_eq!(next_role, "admin");
        assert_eq!(next_status, current.status);
        assert_eq!(audit_action, Some("user.role_change"));
        assert!(changed);
        assert_eq!(
            audit_changes,
            json!({
                "email": "user@example.com",
                "role": {
                    "from": "user",
                    "to": "admin",
                }
            })
        );

        let status_body = AdminUserUpdateRequest {
            role: None,
            status: Some("disabled".to_string()),
            username: None,
        };
        let changes = admin_user_update_changes(&current, &status_body, sample_admin().0.id)
            .expect("status change for another user should pass");
        assert_eq!(changes.next_status, "disabled");
        assert_eq!(changes.audit_action, Some("user.status_change"));
        assert!(changes.changed);
        assert_eq!(
            changes.audit_changes,
            json!({
                "email": "user@example.com",
                "status": {
                    "from": "active",
                    "to": "disabled",
                }
            })
        );

        let username_body = AdminUserUpdateRequest {
            role: None,
            status: None,
            username: Some("  Renamed  ".to_string()),
        };
        let changes = admin_user_update_changes(&current, &username_body, sample_admin().0.id)
            .expect("username-only change should trim, pass, and emit user.update audit action");
        assert_eq!(changes.next_username, "Renamed");
        assert_eq!(
            changes.audit_changes,
            json!({
                "email": "user@example.com",
                "username": {
                    "from": "User",
                    "to": "Renamed",
                }
            })
        );
        assert_eq!(changes.audit_action, Some("user.update"));
        assert!(changes.changed);

        let combined_role_username = AdminUserUpdateRequest {
            role: Some("admin".to_string()),
            status: None,
            username: Some("PromotedUser".to_string()),
        };
        let changes =
            admin_user_update_changes(&current, &combined_role_username, sample_admin().0.id)
                .expect("combined role+username change should pass");
        assert_eq!(changes.audit_action, Some("user.role_change"));
        assert!(changes.changed);
        assert_eq!(
            changes.audit_changes,
            json!({
                "email": "user@example.com",
                "role": { "from": "user", "to": "admin" },
                "username": { "from": "User", "to": "PromotedUser" },
            })
        );

        let combined_status_username = AdminUserUpdateRequest {
            role: None,
            status: Some("disabled".to_string()),
            username: Some("DisabledUser".to_string()),
        };
        let changes =
            admin_user_update_changes(&current, &combined_status_username, sample_admin().0.id)
                .expect("combined status+username change should pass");
        assert_eq!(changes.audit_action, Some("user.status_change"));
        assert!(changes.changed);
        assert_eq!(
            changes.audit_changes,
            json!({
                "email": "user@example.com",
                "status": { "from": "active", "to": "disabled" },
                "username": { "from": "User", "to": "DisabledUser" },
            })
        );

        let same_username_body = AdminUserUpdateRequest {
            role: None,
            status: None,
            username: Some(format!("  {}  ", current.username)),
        };
        let changes = admin_user_update_changes(&current, &same_username_body, sample_admin().0.id)
            .expect("padded unchanged username should be a no-op");
        assert_eq!(changes.next_username, current.username);
        assert_eq!(changes.audit_changes, json!({}));
        assert_eq!(changes.audit_action, None);
        assert!(!changes.changed);

        let no_change_body = AdminUserUpdateRequest::default();
        let changes = admin_user_update_changes(&current, &no_change_body, sample_admin().0.id)
            .expect("empty update should be a no-op");
        assert_eq!(changes.audit_changes, json!({}));
        assert_eq!(changes.audit_action, None);
        assert!(!changes.changed);

        let self_role_body = AdminUserUpdateRequest {
            role: Some(current.role.clone()),
            status: None,
            username: None,
        };
        let err = admin_user_update_changes(&current, &self_role_body, current.id)
            .expect_err("current forbids self role updates even when unchanged");
        assert_eq!(err.status, StatusCode::FORBIDDEN);
        assert_eq!(err.detail, "Cannot change your own role");

        let self_status_body = AdminUserUpdateRequest {
            role: None,
            status: Some("disabled".to_string()),
            username: None,
        };
        let err = admin_user_update_changes(&current, &self_status_body, current.id)
            .expect_err("current forbids self status changes");
        assert_eq!(err.status, StatusCode::FORBIDDEN);
        assert_eq!(err.detail, "Cannot change your own status");

        let query = admin_user_update_query();
        assert!(query.contains("UPDATE users"));
        assert!(query.contains("SET username = $1, role = $2, status = $3"));
        assert!(query.contains("WHERE id = $4"));
        assert!(query.contains("RETURNING id, email, username, role, status"));

        let admin_count_query = admin_user_admin_count_query();
        assert!(admin_count_query.contains("FROM users WHERE role = 'admin'"));
    }

    #[test]
    fn admin_user_delete_public_handler_prep_matches_current_audit_and_sql() {
        let current = sample_admin_user_row();

        assert_eq!(
            admin_user_delete_audit_detail(&current),
            json!({
                "email": "user@example.com",
                "role": "user",
            })
        );

        let query = admin_user_delete_query();
        assert_eq!(query, "DELETE FROM users WHERE id = $1");

        let audit_query = admin_user_audit_insert_query();
        assert!(audit_query.contains("INSERT INTO admin_audit_logs"));
        assert!(audit_query.contains("'user'"));
        assert!(audit_query.contains("ip_address"));
    }

    #[test]
    fn admin_user_password_reset_public_handler_prep_matches_validation_sql_and_audit() {
        let body = AdminUserPasswordResetRequest {
            password: "newpassword123".to_string(),
        };
        validate_admin_user_password_reset(&body).expect("valid reset body should pass");

        let short = AdminUserPasswordResetRequest {
            password: "short".to_string(),
        };
        let err = validate_admin_user_password_reset(&short)
            .expect_err("short password should match current min_length=8");
        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "password must be at least 8 character(s)");

        let query = admin_user_password_reset_query();
        assert!(query.contains("UPDATE users"));
        assert!(query.contains("SET password_hash = $1"));
        assert!(query.contains("updated_at = NOW()"));
        assert!(query.contains("WHERE id = $2"));

        // The audit detail must never carry the new password, plain or hashed.
        let detail = admin_user_password_reset_audit_detail(&sample_admin_user_row());
        assert_eq!(
            detail,
            json!({
                "email": "user@example.com",
                "username": "User",
            })
        );
        assert!(!detail.to_string().contains("password"));
    }

    #[test]
    fn admin_user_update_public_handler_prep_validates_current_field_bounds() {
        let valid = AdminUserUpdateRequest {
            role: Some("admin".to_string()),
            status: Some("active".to_string()),
            username: Some("User".to_string()),
        };
        validate_admin_user_update(&valid).expect("valid update body should pass");

        let err = validate_admin_user_update(&AdminUserUpdateRequest {
            role: None,
            status: None,
            username: Some("".to_string()),
        })
        .expect_err("empty username should match current min_length=1");
        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "username must be at least 1 character(s)");

        let err = validate_admin_user_update(&AdminUserUpdateRequest {
            role: None,
            status: None,
            username: Some("   \t\n  ".to_string()),
        })
        .expect_err("whitespace-only username must be rejected with 422");
        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "username must be at least 1 character(s)");

        validate_admin_user_update(&AdminUserUpdateRequest {
            role: None,
            status: None,
            username: Some("  bob  ".to_string()),
        })
        .expect("padded non-empty username should pass validation");

        let err = validate_admin_user_update(&AdminUserUpdateRequest {
            role: Some("x".repeat(21)),
            status: None,
            username: None,
        })
        .expect_err("role above model column length should be rejected");
        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "role must be at most 20 character(s)");
    }

    #[test]
    fn admin_model_preset_public_handler_prep_matches_current_response_shape() {
        let response =
            admin_model_preset_response_from_row(sample_admin_model_preset_row(None, "text"));

        assert_eq!(response, sample_admin_model_preset_response("text", true));
    }

    #[test]
    fn admin_model_preset_public_handler_prep_marks_user_owned_rows_non_global() {
        let response = admin_model_preset_response_from_row(sample_admin_model_preset_row(
            Some(sample_user_id()),
            "text",
        ));

        assert_eq!(
            response,
            AdminModelPresetResponse {
                is_global: false,
                ..sample_admin_model_preset_response("text", false)
            }
        );
    }

    #[test]
    fn admin_model_preset_public_handler_prep_is_read_only_query_shape() {
        let list_query = admin_model_preset_list_query();
        assert!(list_query.contains("FROM model_presets"));
        assert!(list_query.contains("WHERE user_id IS NULL"));
        assert!(list_query.contains("ORDER BY created_at"));
        assert!(list_query.contains("key_hint"));
        assert!(list_query.contains("AS catalog_available"));
        assert!(!list_query.contains("encrypted_key"));
        assert!(!list_query.contains("INSERT"));
        assert!(!list_query.contains("UPDATE"));
        assert!(!list_query.contains("DELETE"));

        let detail_query = admin_model_preset_detail_query();
        assert!(detail_query.contains("FROM model_presets"));
        assert!(detail_query.contains("AS catalog_available"));
        assert!(detail_query.contains("WHERE id = $1 AND user_id IS NULL"));
        assert!(detail_query.contains("LIMIT 1"));
        assert!(!detail_query.contains("encrypted_key"));
        assert!(!detail_query.contains("INSERT"));
        assert!(!detail_query.contains("UPDATE"));
        assert!(!detail_query.contains("DELETE"));
    }

    #[test]
    fn admin_model_preset_write_sidecar_queries_are_bounded() {
        let create_query = admin_model_preset_create_query();
        assert!(create_query.contains("INSERT INTO model_presets"));
        assert!(create_query.contains("VALUES ($1, NULL"));
        assert!(create_query.contains("encrypted_key"));
        assert!(create_query.contains("is_valid"));
        assert!(create_query.contains("FALSE"));
        assert!(create_query.contains("RETURNING id, created_at, updated_at"));

        let update_query = admin_model_preset_update_query();
        assert!(update_query.contains("UPDATE model_presets"));
        assert!(update_query.contains("SET name = $1"));
        assert!(update_query.contains("encrypted_key = $4"));
        assert!(update_query.contains("key_hint = $5"));
        assert!(update_query.contains("updated_at = NOW()"));
        assert!(update_query.contains("WHERE id = $15 AND user_id IS NULL"));
        assert!(update_query.contains("RETURNING id, created_at, updated_at"));

        let delete_query = admin_model_preset_delete_query();
        assert_eq!(
            delete_query,
            "DELETE FROM model_presets WHERE id = $1 AND user_id IS NULL"
        );
        assert_eq!(
            admin_model_task_defaults_delete_for_preset_query(),
            "DELETE FROM admin_model_task_defaults WHERE model_preset_id = $1 RETURNING task_type"
        );

        let validation_query = admin_model_preset_validation_query();
        assert!(validation_query.contains("SELECT id, provider, base_url, encrypted_key"));
        assert!(validation_query.contains("WHERE id = $1 AND user_id IS NULL"));
        assert!(validation_query.contains("LIMIT 1"));

        let validation_update_query = admin_model_preset_validation_update_query();
        assert!(validation_update_query.contains("UPDATE model_presets SET is_valid = $1"));
        assert!(validation_update_query.contains("WHERE id = $2 AND user_id IS NULL"));

        let audit_query = admin_model_preset_audit_insert_query();
        assert!(audit_query.contains("INSERT INTO admin_audit_logs"));
        assert!(audit_query.contains("'model_preset'"));
    }

    #[test]
    fn admin_model_preset_write_sidecar_validates_payload_like_current_schema() {
        let err = validate_admin_model_preset_create(&AdminModelPresetCreateRequest {
            name: "".to_string(),
            provider: "openai".to_string(),
            base_url: None,
            api_key: "sk-test".to_string(),
            model_name: "gpt-5.6-terra".to_string(),
            catalog_provider_id: None,
            catalog_model_id: None,
            max_output_tokens: Some(65_535),
            capabilities: Some(json!({"temperature": true})),
            is_enabled: true,
            preset_type: "text".to_string(),
            input_price_per_million: 0.0,
            cache_write_input_price_per_million: 0.0,
            cache_read_input_price_per_million: 0.0,
            output_price_per_million: 0.0,
        })
        .expect_err("blank name should be rejected before DB access");
        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "name must be at least 1 character(s)");

        let err = validate_admin_model_preset_update(&AdminModelPresetUpdateRequest {
            output_price_per_million: Some(-0.01),
            ..AdminModelPresetUpdateRequest::default()
        })
        .expect_err("negative price should be rejected before DB access");
        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(
            err.detail,
            "output_price_per_million must be greater than or equal to 0"
        );
    }

    #[test]
    fn admin_model_preset_update_plan_records_current_audit_changes() {
        let current = AdminModelPresetMutationRow {
            name: "Default Chat".to_string(),
            provider: "openai".to_string(),
            base_url: Some("https://api.openai.com/v1".to_string()),
            encrypted_key: "old-encrypted-key".to_string(),
            key_hint: Some("sk-o...lddd".to_string()),
            model_name: "gpt-5.6-terra".to_string(),
            max_output_tokens: 65_535,
            capabilities: json!({"temperature": true}),
            is_enabled: true,
            preset_type: "text".to_string(),
            input_price_per_million: 0.15,
            cache_write_input_price_per_million: 0.075,
            cache_read_input_price_per_million: 0.01,
            output_price_per_million: 0.6,
        };
        let plan = build_admin_model_preset_update_plan(
            &current,
            &AdminModelPresetUpdateRequest {
                name: Some("Updated Chat".to_string()),
                api_key: Some("sk-new-secret".to_string()),
                preset_type: Some("image_generation".to_string()),
                output_price_per_million: Some(0.9),
                ..AdminModelPresetUpdateRequest::default()
            },
            "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        )
        .expect("valid update plan should build");

        assert_eq!(plan.name, "Updated Chat");
        assert_eq!(plan.preset_type, "image_generation");
        assert_eq!(plan.output_price_per_million, 0.9);
        assert_eq!(plan.key_hint, Some("sk-n...cret".to_string()));
        assert_ne!(plan.encrypted_key, "old-encrypted-key");
        assert_eq!(
            plan.changes,
            json!({
                "name": {"from": "Default Chat", "to": "Updated Chat"},
                "api_key": {"updated": true},
                "preset_type": {"from": "text", "to": "image_generation"},
                "output_price_per_million": {"from": 0.6, "to": 0.9},
            })
        );
    }

    #[test]
    fn admin_model_preset_audit_details_match_current_service_shape() {
        let response = sample_admin_model_preset_response("text", true);
        assert_eq!(
            admin_model_preset_create_audit_detail(&response),
            json!({
                "name": "Default Chat",
                "provider": "openai",
                "model_name": "gpt-5.6-terra",
                "preset_type": "text",
                "input_price_per_million": 0.15,
                "cache_write_input_price_per_million": 0.075,
                "cache_read_input_price_per_million": 0.01,
                "output_price_per_million": 0.6,
            })
        );

        let current = AdminModelPresetMutationRow {
            name: "Default Chat".to_string(),
            provider: "openai".to_string(),
            base_url: None,
            encrypted_key: "encrypted".to_string(),
            key_hint: Some("sk-...test".to_string()),
            model_name: "gpt-5.6-terra".to_string(),
            max_output_tokens: 65_535,
            capabilities: json!({"temperature": true}),
            is_enabled: true,
            preset_type: "text".to_string(),
            input_price_per_million: 0.15,
            cache_write_input_price_per_million: 0.075,
            cache_read_input_price_per_million: 0.01,
            output_price_per_million: 0.6,
        };
        let cleared_task_defaults = vec!["main_chat".to_string(), "vision".to_string()];
        assert_eq!(
            admin_model_preset_delete_audit_detail(&current, &cleared_task_defaults),
            json!({
                "name": "Default Chat",
                "provider": "openai",
                "model_name": "gpt-5.6-terra",
                "cleared_task_defaults": ["main_chat", "vision"],
            })
        );
    }

    #[test]
    fn admin_model_task_default_public_handler_prep_matches_current_response_shape() {
        let response = admin_model_task_default_response(
            "main_chat",
            Some(&sample_admin_model_task_default_row()),
        );

        assert_eq!(response, sample_admin_model_task_default_response());
    }

    #[test]
    fn admin_model_task_default_public_handler_prep_returns_unconfigured_task_rows() {
        let response = admin_model_task_default_response("vision", None);

        assert_eq!(
            response,
            AdminModelTaskDefaultResponse {
                id: None,
                task_type: "vision".to_string(),
                model_preset_id: None,
                preset_name: None,
                provider: None,
                model_name: None,
                preset_type: None,
                is_configured: false,
                created_at: None,
                updated_at: None,
            }
        );
    }

    #[test]
    fn admin_model_task_default_public_handler_prep_keeps_missing_preset_info_null() {
        let mut row = sample_admin_model_task_default_row();
        row.preset_name = None;
        row.provider = None;
        row.model_name = None;
        row.preset_type = None;

        let response = admin_model_task_default_response("main_chat", Some(&row));

        assert_eq!(
            response,
            AdminModelTaskDefaultResponse {
                id: Some(sample_model_task_default_id()),
                task_type: "main_chat".to_string(),
                model_preset_id: Some(sample_model_preset_id()),
                preset_name: None,
                provider: None,
                model_name: None,
                preset_type: None,
                is_configured: true,
                created_at: Some(ts("2026-01-08T00:00:00Z")),
                updated_at: Some(ts("2026-01-09T00:00:00Z")),
            }
        );
    }

    #[test]
    fn admin_model_task_default_write_sidecar_validates_preset_type() {
        let text_preset = sample_admin_model_preset_row(None, "text");
        assert_eq!(
            validate_admin_model_task_default_preset("main_chat", &text_preset)
                .expect("text preset should match main_chat"),
            "text"
        );

        let err = validate_admin_model_task_default_preset("image_generation", &text_preset)
            .expect_err("image generation task should reject text preset");
        assert_eq!(err.status, StatusCode::BAD_REQUEST);
        assert_eq!(
            err.detail,
            "Task image_generation requires a image_generation preset, got text"
        );
    }

    #[test]
    fn admin_model_task_default_write_sidecar_rejects_unassignable_presets() {
        let mut preset = sample_admin_model_preset_row(None, "text");
        validate_admin_model_task_default_preset_availability(&preset, true)
            .expect("enabled and validated preset should be assignable");

        preset.is_enabled = false;
        let err = validate_admin_model_task_default_preset_availability(&preset, true)
            .expect_err("disabled preset should be rejected");
        assert_eq!(err.status, StatusCode::CONFLICT);
        assert_eq!(err.detail, "Model preset is disabled");

        preset.is_enabled = true;
        preset.is_valid = false;
        let err = validate_admin_model_task_default_preset_availability(&preset, true)
            .expect_err("unvalidated preset should be rejected");
        assert_eq!(err.status, StatusCode::CONFLICT);
        assert_eq!(err.detail, "Model preset has not passed validation");

        preset.is_valid = true;
        let err = validate_admin_model_task_default_preset_availability(&preset, false)
            .expect_err("catalog-unavailable preset should be rejected");
        assert_eq!(err.status, StatusCode::CONFLICT);
        assert_eq!(
            err.detail,
            "Model preset is unavailable in the model catalog"
        );
    }

    #[test]
    fn admin_model_task_default_write_sidecar_queries_are_bounded() {
        let preset_query = global_model_preset_for_task_default_query();
        assert!(preset_query.contains("FROM model_presets"));
        assert!(preset_query.contains("WHERE id = $1 AND user_id IS NULL"));
        assert!(preset_query.contains("AS catalog_available"));
        assert!(!preset_query.contains("AND is_enabled = TRUE"));
        assert!(!preset_query.contains("AND is_valid = TRUE"));
        assert!(preset_query.contains("LIMIT 1"));
        assert!(!preset_query.contains("encrypted_key"));

        let update_query = admin_model_task_default_update_query();
        assert!(update_query.contains("UPDATE admin_model_task_defaults"));
        assert!(update_query.contains("WHERE task_type = $2"));
        assert!(
            update_query
                .contains("RETURNING id, created_at, updated_at, task_type, model_preset_id")
        );

        let insert_query = admin_model_task_default_insert_query();
        assert!(insert_query.contains("INSERT INTO admin_model_task_defaults"));
        assert!(insert_query.contains("(id, task_type, model_preset_id)"));

        let audit_query = admin_model_task_default_audit_insert_query();
        assert!(audit_query.contains("INSERT INTO admin_audit_logs"));
        assert!(audit_query.contains("'model_task_default.update'"));
        assert!(audit_query.contains("'model_task_default'"));
    }

    #[test]
    fn admin_model_task_default_write_sidecar_extracts_proxy_ip() {
        let mut headers = HeaderMap::new();
        headers.insert("x-forwarded-for", "203.0.113.7, 10.0.0.1".parse().unwrap());
        assert_eq!(
            ip_address_from_headers(&headers),
            Some("203.0.113.7".to_string())
        );

        headers.insert("x-real-ip", "198.51.100.9".parse().unwrap());
        assert_eq!(
            ip_address_from_headers(&headers),
            Some("198.51.100.9".to_string())
        );
    }

    #[test]
    fn admin_model_task_default_public_handler_prep_is_read_only_query_shape() {
        let query = admin_model_task_default_list_query();
        assert!(query.contains("FROM admin_model_task_defaults AS defaults"));
        assert!(query.contains("LEFT JOIN model_presets AS presets"));
        assert!(query.contains("defaults.task_type"));
        assert!(query.contains("presets.preset_type"));
        assert!(ADMIN_MODEL_TASK_TYPES.contains(&"main_chat"));
        assert_eq!(ADMIN_MODEL_TASK_TYPES.len(), 5);
        assert!(!query.contains("encrypted_key"));
        assert!(!query.contains("INSERT"));
        assert!(!query.contains("UPDATE"));
        assert!(!query.contains("DELETE"));
    }

    #[test]
    fn admin_audit_log_public_handler_prep_matches_current_response_shape() {
        let response = admin_audit_log_response_from_row(AdminAuditLogRow {
            id: sample_audit_id(),
            admin_id: Some(sample_user_id()),
            admin_email: Some("admin@example.com".to_string()),
            admin_username: Some("Admin".to_string()),
            action: "user.update".to_string(),
            target_type: Some("user".to_string()),
            target_id: Some("target-1".to_string()),
            detail: Some(json!({"status": {"from": "active", "to": "disabled"}})),
            ip_address: Some("127.0.0.1".to_string()),
            created_at: ts("2026-01-04T00:00:00Z"),
        });

        assert_eq!(
            response,
            AdminAuditLogResponse {
                id: sample_audit_id(),
                admin_id: Some(sample_user_id()),
                admin_email: Some("admin@example.com".to_string()),
                admin_username: Some("Admin".to_string()),
                action: "user.update".to_string(),
                target_type: Some("user".to_string()),
                target_id: Some("target-1".to_string()),
                detail: Some(json!({"status": {"from": "active", "to": "disabled"}})),
                ip_address: Some("127.0.0.1".to_string()),
                created_at: ts("2026-01-04T00:00:00Z"),
            }
        );
    }

    #[test]
    fn admin_audit_log_public_handler_prep_is_read_only_query_shape() {
        let admin_id = sample_user_id();
        let filters = AdminAuditLogFilterParams {
            action: Some("user.update"),
            admin_id: Some(admin_id),
            target_type: Some("user"),
            target_id: Some("target-1"),
            from: Some(ts("2026-01-01T00:00:00Z")),
            to: Some(ts("2026-01-31T23:59:59Z")),
        };
        let mut count_builder: QueryBuilder<'_, Postgres> =
            QueryBuilder::new(admin_audit_log_count_query());
        super::push_admin_audit_log_filters(&mut count_builder, &filters);
        let count_sql = count_builder.sql();
        assert!(count_sql.contains("FROM admin_audit_logs AS l"));
        assert!(count_sql.contains("WHERE l.action ="));
        assert!(count_sql.contains("AND l.admin_id ="));
        assert!(count_sql.contains("AND l.target_type ="));
        assert!(count_sql.contains("AND l.target_id ="));
        assert!(count_sql.contains("AND l.created_at >="));
        assert!(count_sql.contains("AND l.created_at <="));

        let mut list_builder: QueryBuilder<'_, Postgres> =
            QueryBuilder::new(admin_audit_log_list_query());
        super::push_admin_audit_log_filters(
            &mut list_builder,
            &AdminAuditLogFilterParams::default(),
        );
        list_builder
            .push(" ORDER BY l.created_at DESC OFFSET ")
            .push_bind(0_i64)
            .push(" LIMIT ")
            .push_bind(20_i64);
        let list_sql = list_builder.sql();
        assert!(list_sql.contains("FROM admin_audit_logs AS l"));
        assert!(list_sql.contains("LEFT JOIN users AS u ON u.id = l.admin_id"));
        assert!(list_sql.contains("u.email AS admin_email"));
        assert!(list_sql.contains("u.username AS admin_username"));
        assert!(list_sql.contains("ORDER BY l.created_at DESC"));
        assert!(list_sql.contains("OFFSET"));
        assert!(list_sql.contains("LIMIT"));
        assert!(!list_sql.contains("INSERT"));
        assert!(!list_sql.contains("UPDATE"));
        assert!(!list_sql.contains("DELETE"));
    }

    #[test]
    fn error_log_stats_public_handler_prep_matches_current_response_shape() {
        let response = error_log_stats_response_from_rows(
            12,
            vec![
                ErrorLogLevelCountRow {
                    level: "error".to_string(),
                    count: 10,
                },
                ErrorLogLevelCountRow {
                    level: "warning".to_string(),
                    count: 2,
                },
            ],
            3,
        );

        assert_eq!(
            response,
            ErrorLogStatsResponse {
                total: 12,
                by_level: BTreeMap::from([("error".to_string(), 10), ("warning".to_string(), 2),]),
                last_24h: 3,
            }
        );
    }

    #[test]
    fn error_log_stats_public_handler_prep_is_read_only_query_shape() {
        let total_query = error_log_total_query();
        assert!(total_query.contains("FROM error_logs"));
        assert!(!total_query.contains("INSERT"));
        assert!(!total_query.contains("UPDATE"));
        assert!(!total_query.contains("DELETE"));

        let by_level_query = error_log_by_level_query();
        assert!(by_level_query.contains("FROM error_logs"));
        assert!(by_level_query.contains("GROUP BY level"));
        assert!(!by_level_query.contains("INSERT"));
        assert!(!by_level_query.contains("UPDATE"));
        assert!(!by_level_query.contains("DELETE"));

        let last_24h_query = error_log_last_24h_query();
        assert!(last_24h_query.contains("FROM error_logs"));
        assert!(last_24h_query.contains("created_at >= $1"));
        assert!(!last_24h_query.contains("INSERT"));
        assert!(!last_24h_query.contains("UPDATE"));
        assert!(!last_24h_query.contains("DELETE"));
    }

    #[test]
    fn error_log_detail_public_handler_prep_matches_current_response_shape() {
        let response = error_log_response_from_row(sample_error_log_row());

        assert_eq!(response, sample_error_log_response());
    }

    #[test]
    fn error_log_detail_public_handler_prep_is_read_only_query_shape() {
        let query = error_log_detail_query();

        assert!(query.contains("FROM error_logs"));
        assert!(query.contains("WHERE id = $1"));
        assert!(query.contains("LIMIT 1"));
        assert!(query.contains("stack_trace"));
        assert!(query.contains("request_id"));
        assert!(query.contains("status_code"));
        assert!(query.contains("context"));
        assert!(!query.contains("INSERT"));
        assert!(!query.contains("UPDATE"));
        assert!(!query.contains("DELETE"));
    }

    #[test]
    fn error_log_list_public_handler_prep_matches_current_response_shape() {
        let response = ErrorLogListResponse {
            items: vec![error_log_response_from_row(sample_error_log_row())],
            total: 1,
            page: 2,
            per_page: 10,
        };

        assert_eq!(
            response,
            ErrorLogListResponse {
                items: vec![sample_error_log_response()],
                total: 1,
                page: 2,
                per_page: 10,
            }
        );
    }

    #[test]
    fn error_log_list_public_handler_prep_is_read_only_query_shape() {
        let filters = ErrorLogFilterParams {
            level: Some("error"),
            source: Some("backend"),
            path: Some("/api/v1/chat"),
            user_id: Some(sample_user_id()),
            request_id: Some("req-100"),
            status_code: Some(502),
            q: Some("50%_err\\boom"),
            start_date: Some(ts("2026-01-01T00:00:00Z")),
            end_date: Some(ts("2026-01-31T00:00:00Z")),
        };
        let mut count_builder: QueryBuilder<'_, Postgres> =
            QueryBuilder::new(error_log_total_query());
        super::push_error_log_filters(&mut count_builder, &filters);
        let count_sql = count_builder.sql();
        assert!(count_sql.contains("FROM error_logs"));
        assert!(count_sql.contains("WHERE level ="));
        assert!(count_sql.contains("AND source ="));
        assert!(count_sql.contains("AND path ILIKE"));
        assert!(count_sql.contains("ESCAPE '\\'"));
        assert!(count_sql.contains("AND user_id ="));
        assert!(count_sql.contains("AND request_id ILIKE"));
        assert!(count_sql.contains("AND status_code ="));
        assert!(count_sql.contains("AND (message ILIKE"));
        assert!(count_sql.contains("OR COALESCE(path, '') ILIKE"));
        assert!(count_sql.contains("AND created_at >="));
        assert!(count_sql.contains("AND created_at <="));

        let mut list_builder: QueryBuilder<'_, Postgres> =
            QueryBuilder::new(error_log_list_query());
        super::push_error_log_filters(&mut list_builder, &ErrorLogFilterParams::default());
        list_builder
            .push(" ORDER BY created_at DESC OFFSET ")
            .push_bind(20_i64)
            .push(" LIMIT ")
            .push_bind(20_i64);
        let list_sql = list_builder.sql();
        assert!(list_sql.contains("FROM error_logs"));
        assert!(list_sql.contains("ORDER BY created_at DESC"));
        assert!(list_sql.contains("OFFSET"));
        assert!(list_sql.contains("LIMIT"));
        assert!(!list_sql.contains("INSERT"));
        assert!(!list_sql.contains("UPDATE"));
        assert!(!list_sql.contains("DELETE"));
    }

    #[test]
    fn error_log_delete_public_handler_prep_is_bounded_delete_shape() {
        let query = error_log_delete_before_date_query();
        assert!(query.contains("DELETE FROM error_logs"));
        assert!(query.contains("WHERE created_at < $1"));
        assert!(!query.contains("admin_audit_logs"));
        assert!(!query.contains("cleanup_error_logs"));

        let response = ErrorLogDeleteResponse { deleted: 3 };
        assert_eq!(response.deleted, 3);
    }

    #[test]
    fn error_log_cleanup_public_handler_matches_queue_payload_shape() {
        validate_error_log_cleanup_retention_days(1).expect("minimum should pass");
        validate_error_log_cleanup_retention_days(365).expect("maximum should pass");
        let err = validate_error_log_cleanup_retention_days(366)
            .expect_err("retention_days above current Field(le=365) should be rejected");
        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "retention_days must be between 1 and 365");

        let payload = error_log_cleanup_task_payload(45).expect("payload should build");
        assert_eq!(
            payload["task_name"],
            crate::ERROR_LOG_CLEANUP_EXECUTE_TASK_NAME
        );
        assert_eq!(payload["kwargs"]["retention_days"], 45);
        assert!(payload["kwargs"]["requested_at_epoch_seconds"].is_i64());
        assert_eq!(payload["attempts"], 0);
        assert_eq!(
            payload["max_attempts"],
            crate::ERROR_LOG_CLEANUP_MAX_ATTEMPTS
        );
        assert!(payload["last_error"].is_null());
        Uuid::parse_str(
            payload["task_id"]
                .as_str()
                .expect("task_id should be a string"),
        )
        .expect("task_id should be uuid-shaped");

        let response = ErrorLogCleanupResponse {
            status: "cleanup_scheduled".to_string(),
            retention_days: 45,
        };
        assert_eq!(response.retention_days, 45);
    }

    #[test]
    fn error_log_list_public_handler_prep_validates_query_bounds() {
        let err = super::validate_error_log_pagination(Some(0), Some(20))
            .expect_err("page zero should be rejected like current Query(ge=1)");
        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "page must be at least 1");

        let err = super::validate_error_log_pagination(Some(1), Some(101))
            .expect_err("per_page above 100 should be rejected like current Query(le=100)");
        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "per_page must be between 1 and 100");

        assert_eq!(
            super::validate_error_log_pagination(None, None).expect("defaults should pass"),
            (1, 20)
        );
    }

    #[tokio::test]
    async fn read_system_settings_valid_request_reaches_db_pool_boundary() {
        let err = read_system_settings(State(AppState::test_stub()), sample_admin())
            .await
            .expect_err(
                "valid admin request should reach db pool boundary while sidecar has no db pool",
            );

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn update_system_settings_valid_request_reaches_db_pool_boundary() {
        let err = update_system_settings(
            State(AppState::test_stub()),
            sample_admin(),
            HeaderMap::new(),
            Json(AdminSystemSettingsUpdateRequest {
                allow_public_registration: Some(false),
                model_catalog_sync_interval_hours: None,
            }),
        )
        .await
        .expect_err(
            "valid admin system-settings write request should reach db pool boundary while sidecar has no db pool",
        );

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn read_admin_audit_logs_valid_request_reaches_db_pool_boundary() {
        let err = read_admin_audit_logs(
            Query(AdminAuditLogQuery::default()),
            State(AppState::test_stub()),
            sample_admin(),
        )
        .await
        .expect_err(
            "valid admin audit-log request should reach db pool boundary while sidecar has no db pool",
        );

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn read_error_log_stats_valid_request_reaches_db_pool_boundary() {
        let err = read_error_log_stats(
            State(AppState::test_stub()),
            sample_admin(),
        )
        .await
        .expect_err(
            "valid admin error-log stats request should reach db pool boundary while sidecar has no db pool",
        );

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn read_error_log_valid_request_reaches_db_pool_boundary() {
        let err = read_error_log(
            Path(sample_error_id()),
            State(AppState::test_stub()),
            sample_admin(),
        )
        .await
        .expect_err(
            "valid admin error-log detail request should reach db pool boundary while sidecar has no db pool",
        );

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn read_error_logs_valid_request_reaches_db_pool_boundary() {
        let err = read_error_logs(
            Query(ErrorLogListQuery::default()),
            State(AppState::test_stub()),
            sample_admin(),
        )
        .await
        .expect_err(
            "valid admin error-log list request should reach db pool boundary while sidecar has no db pool",
        );

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn delete_error_logs_valid_request_reaches_db_pool_boundary() {
        let err = delete_error_logs(
            State(AppState::test_stub()),
            sample_admin(),
            Json(ErrorLogDeleteRequest {
                ids: Some(vec![sample_error_id()]),
                before_date: None,
            }),
        )
        .await
        .expect_err(
            "valid admin error-log delete request should reach db pool boundary while sidecar has no db pool",
        );

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn cleanup_error_logs_valid_request_reaches_redis_boundary() {
        let err = cleanup_error_logs(
            State(AppState::test_stub()),
            sample_admin(),
            Json(ErrorLogCleanupRequest { retention_days: 30 }),
        )
        .await
        .expect_err("valid admin error-log cleanup trigger should require redis enqueue support");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "redis not configured");
    }

    #[tokio::test]
    async fn cleanup_error_logs_rejects_invalid_retention_before_redis() {
        let err = cleanup_error_logs(
            State(AppState::test_stub()),
            sample_admin(),
            Json(ErrorLogCleanupRequest {
                retention_days: 366,
            }),
        )
        .await
        .expect_err("invalid retention_days should be rejected before redis");

        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "retention_days must be between 1 and 365");
    }

    #[tokio::test]
    async fn read_admin_stats_valid_request_reaches_db_pool_boundary() {
        let err = read_admin_stats(State(AppState::test_stub()), sample_admin())
            .await
            .expect_err(
                "valid admin request should reach db pool boundary while sidecar has no db pool",
            );

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn read_admin_user_valid_request_reaches_db_pool_boundary() {
        let err = read_admin_user(
            Path(sample_user_id()),
            State(AppState::test_stub()),
            sample_admin(),
        )
        .await
        .expect_err(
            "valid admin user detail request should reach db pool boundary while sidecar has no db pool",
        );

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn read_admin_users_valid_request_reaches_db_pool_boundary() {
        let err = read_admin_users(
            Query(AdminUserListQuery::default()),
            State(AppState::test_stub()),
            sample_admin(),
        )
        .await
        .expect_err(
            "valid admin user list request should reach db pool boundary while sidecar has no db pool",
        );

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn create_admin_user_valid_request_reaches_db_pool_boundary() {
        let err = create_admin_user(
            State(AppState::test_stub()),
            sample_admin(),
            HeaderMap::new(),
            Json(AdminUserCreateRequest {
                email: "USER@EXAMPLE.COM".to_string(),
                password: "password123".to_string(),
                username: "User".to_string(),
                role: "user".to_string(),
            }),
        )
        .await
        .expect_err(
            "valid admin user create request should reach db pool boundary while sidecar has no db pool",
        );

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn update_admin_user_valid_request_reaches_db_pool_boundary() {
        let err = update_admin_user(
            Path(sample_user_id()),
            State(AppState::test_stub()),
            sample_admin(),
            HeaderMap::new(),
            Json(AdminUserUpdateRequest {
                role: Some("admin".to_string()),
                status: None,
                username: None,
            }),
        )
        .await
        .expect_err(
            "valid admin user update request should reach db pool boundary while sidecar has no db pool",
        );

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn delete_admin_user_self_guard_runs_before_db_pool_boundary() {
        let err = delete_admin_user(
            Path(sample_admin().0.id),
            State(AppState::test_stub()),
            sample_admin(),
            HeaderMap::new(),
        )
        .await
        .expect_err("self-delete should be forbidden before reaching the database");

        assert_eq!(err.status, StatusCode::FORBIDDEN);
        assert_eq!(err.detail, "Cannot delete yourself");
    }

    #[tokio::test]
    async fn delete_admin_user_valid_request_reaches_db_pool_boundary() {
        let err = delete_admin_user(
            Path(sample_user_id()),
            State(AppState::test_stub()),
            sample_admin(),
            HeaderMap::new(),
        )
        .await
        .expect_err(
            "valid admin user delete request should reach db pool boundary while sidecar has no db pool",
        );

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn read_admin_model_presets_valid_request_reaches_db_pool_boundary() {
        let err = read_admin_model_presets(
            State(AppState::test_stub()),
            sample_admin(),
            Query(AdminModelPresetQuery::default()),
        )
        .await
        .expect_err(
            "valid admin model-preset list request should reach db pool boundary while sidecar has no db pool",
        );

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn read_admin_model_preset_valid_request_reaches_db_pool_boundary() {
        let err = read_admin_model_preset(
            Path(sample_model_preset_id()),
            State(AppState::test_stub()),
            sample_admin(),
        )
        .await
        .expect_err(
            "valid admin model-preset detail request should reach db pool boundary while sidecar has no db pool",
        );

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn create_admin_model_preset_valid_request_reaches_db_pool_boundary() {
        let err = create_admin_model_preset(
            State(state_with_encryption_key()),
            sample_admin(),
            HeaderMap::new(),
            Json(AdminModelPresetCreateRequest {
                name: "Default Chat".to_string(),
                provider: "openai".to_string(),
                base_url: Some("https://api.openai.com/v1".to_string()),
                api_key: "sk-test-secret".to_string(),
                model_name: "gpt-5.6-terra".to_string(),
                catalog_provider_id: None,
                catalog_model_id: None,
                max_output_tokens: Some(65_535),
                capabilities: Some(json!({"temperature": true})),
                is_enabled: true,
                preset_type: "text".to_string(),
                input_price_per_million: 0.15,
                cache_write_input_price_per_million: 0.075,
                cache_read_input_price_per_million: 0.01,
                output_price_per_million: 0.6,
            }),
        )
        .await
        .expect_err(
            "valid admin model-preset create should reach db pool boundary after schema/key validation",
        );

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn create_admin_model_preset_rejects_invalid_payload_before_db_pool() {
        let err = create_admin_model_preset(
            State(AppState::test_stub()),
            sample_admin(),
            HeaderMap::new(),
            Json(AdminModelPresetCreateRequest {
                name: "".to_string(),
                provider: "openai".to_string(),
                base_url: None,
                api_key: "sk-test-secret".to_string(),
                model_name: "gpt-5.6-terra".to_string(),
                catalog_provider_id: None,
                catalog_model_id: None,
                max_output_tokens: Some(65_535),
                capabilities: Some(json!({"temperature": true})),
                is_enabled: true,
                preset_type: "text".to_string(),
                input_price_per_million: 0.0,
                cache_write_input_price_per_million: 0.0,
                cache_read_input_price_per_million: 0.0,
                output_price_per_million: 0.0,
            }),
        )
        .await
        .expect_err("invalid create payload should fail before encryption/db lookup");

        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "name must be at least 1 character(s)");
    }

    #[tokio::test]
    async fn update_admin_model_preset_valid_request_reaches_db_pool_boundary() {
        let err = update_admin_model_preset(
            Path(sample_model_preset_id()),
            State(state_with_encryption_key()),
            sample_admin(),
            HeaderMap::new(),
            Json(AdminModelPresetUpdateRequest {
                name: Some("Updated Chat".to_string()),
                ..AdminModelPresetUpdateRequest::default()
            }),
        )
        .await
        .expect_err(
            "valid admin model-preset update should reach db pool boundary after schema/key validation",
        );

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn update_admin_model_preset_rejects_invalid_payload_before_db_pool() {
        let err = update_admin_model_preset(
            Path(sample_model_preset_id()),
            State(AppState::test_stub()),
            sample_admin(),
            HeaderMap::new(),
            Json(AdminModelPresetUpdateRequest {
                input_price_per_million: Some(-1.0),
                ..AdminModelPresetUpdateRequest::default()
            }),
        )
        .await
        .expect_err("invalid update payload should fail before encryption/db lookup");

        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(
            err.detail,
            "input_price_per_million must be greater than or equal to 0"
        );
    }

    #[tokio::test]
    async fn delete_admin_model_preset_valid_request_reaches_db_pool_boundary() {
        let err = delete_admin_model_preset(
            Path(sample_model_preset_id()),
            State(AppState::test_stub()),
            sample_admin(),
            HeaderMap::new(),
        )
        .await
        .expect_err(
            "valid admin model-preset delete should reach db pool boundary while sidecar has no db pool",
        );

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn validate_admin_model_preset_valid_request_reaches_db_pool_boundary() {
        let err = validate_admin_model_preset(
            Path(sample_model_preset_id()),
            State(AppState::test_stub()),
            sample_admin(),
        )
        .await
        .expect_err(
            "valid admin model-preset validation should reach db pool boundary while sidecar has no db pool",
        );

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn decrypt_admin_model_preset_key_valid_request_reaches_db_pool_boundary() {
        let err = decrypt_admin_model_preset_key(
            Path(sample_model_preset_id()),
            State(AppState::test_stub()),
            sample_admin(),
            HeaderMap::new(),
        )
        .await
        .expect_err(
            "valid admin model-preset decrypt should reach db pool boundary while sidecar has no db pool",
        );

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[test]
    fn admin_model_preset_validation_rejects_private_and_non_https_base_urls() {
        let base_create = |base_url: Option<&str>| AdminModelPresetCreateRequest {
            name: "Custom Chat".to_string(),
            provider: "openai".to_string(),
            base_url: base_url.map(str::to_string),
            api_key: "sk-test-secret".to_string(),
            model_name: "gpt-4o-mini".to_string(),
            catalog_provider_id: None,
            catalog_model_id: None,
            max_output_tokens: Some(4096),
            capabilities: Some(json!({"temperature": true})),
            is_enabled: true,
            preset_type: "text".to_string(),
            input_price_per_million: 0.0,
            cache_write_input_price_per_million: 0.0,
            cache_read_input_price_per_million: 0.0,
            output_price_per_million: 0.0,
        };

        for bad_url in [
            "https://127.0.0.1:4000/v1",
            "https://localhost/v1",
            "https://foo.localhost/v1",
            "https://printer.local/v1",
            "https://[::ffff:127.0.0.1]/v1",
            "https://10.0.0.1/v1",
            "http://public.example.com/v1",
            "https://user:pass@public.example.com/v1",
        ] {
            let create_err = validate_admin_model_preset_create(&base_create(Some(bad_url)))
                .expect_err(&format!("create must reject {bad_url}"));
            assert_eq!(create_err.status, StatusCode::UNPROCESSABLE_ENTITY);

            let update_err = validate_admin_model_preset_update(&AdminModelPresetUpdateRequest {
                base_url: Some(bad_url.to_string()),
                ..AdminModelPresetUpdateRequest::default()
            })
            .expect_err(&format!("update must reject {bad_url}"));
            assert_eq!(update_err.status, StatusCode::UNPROCESSABLE_ENTITY);
        }

        validate_admin_model_preset_create(&base_create(None)).expect("None base_url allowed");
        validate_admin_model_preset_create(&base_create(Some("   ")))
            .expect("blank base_url allowed");
        validate_admin_model_preset_create(&base_create(Some("https://api.example.com/v1")))
            .expect("public https base_url allowed");
        validate_admin_model_preset_update(&AdminModelPresetUpdateRequest {
            base_url: Some("https://api.example.com/v1".to_string()),
            ..AdminModelPresetUpdateRequest::default()
        })
        .expect("public https update base_url allowed");
    }

    #[tokio::test]
    async fn create_and_update_admin_model_preset_reject_private_base_url_before_db_pool() {
        let create_err = create_admin_model_preset(
            State(AppState::test_stub()),
            sample_admin(),
            HeaderMap::new(),
            Json(AdminModelPresetCreateRequest {
                name: "Private Target".to_string(),
                provider: "openai".to_string(),
                base_url: Some("https://127.0.0.1:8080/v1".to_string()),
                api_key: "sk-test-secret".to_string(),
                model_name: "gpt-4o-mini".to_string(),
                catalog_provider_id: None,
                catalog_model_id: None,
                max_output_tokens: Some(4096),
                capabilities: Some(json!({"temperature": true})),
                is_enabled: true,
                preset_type: "text".to_string(),
                input_price_per_million: 0.0,
                cache_write_input_price_per_million: 0.0,
                cache_read_input_price_per_million: 0.0,
                output_price_per_million: 0.0,
            }),
        )
        .await
        .expect_err("private base_url must be rejected before DB access");
        assert_eq!(create_err.status, StatusCode::UNPROCESSABLE_ENTITY);

        let update_err = update_admin_model_preset(
            Path(sample_model_preset_id()),
            State(AppState::test_stub()),
            sample_admin(),
            HeaderMap::new(),
            Json(AdminModelPresetUpdateRequest {
                base_url: Some("https://foo.localhost/v1".to_string()),
                ..AdminModelPresetUpdateRequest::default()
            }),
        )
        .await
        .expect_err("private base_url update must be rejected before DB access");
        assert_eq!(update_err.status, StatusCode::UNPROCESSABLE_ENTITY);
    }

    #[test]
    fn admin_model_preset_decrypt_audit_records_action_without_leaking_key() {
        assert_eq!(
            ADMIN_MODEL_PRESET_DECRYPT_AUDIT_ACTION,
            "model_preset.decrypt"
        );
        let preset = AdminModelPresetValidationRow {
            id: sample_model_preset_id(),
            provider: "openai".to_string(),
            base_url: Some("https://api.openai.com/v1".to_string()),
            encrypted_key: "ciphertext-secret-blob".to_string(),
        };
        let detail = admin_model_preset_decrypt_audit_detail(&preset);
        assert_eq!(detail, json!({"provider": "openai"}));
        let serialized = detail.to_string();
        assert!(!serialized.contains("ciphertext-secret-blob"));
        assert!(!serialized.contains("api_key"));
        assert!(!serialized.contains("encrypted_key"));

        let audit_query = admin_model_preset_audit_insert_query();
        assert!(audit_query.contains("INSERT INTO admin_audit_logs"));
        assert!(audit_query.contains("'model_preset'"));
    }

    #[tokio::test]
    async fn read_admin_model_task_defaults_valid_request_reaches_db_pool_boundary() {
        let err = read_admin_model_task_defaults(
            State(AppState::test_stub()),
            sample_admin(),
        )
        .await
        .expect_err(
            "valid admin model-task-default list request should reach db pool boundary while sidecar has no db pool",
        );

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn read_admin_model_task_default_valid_request_reaches_db_pool_boundary() {
        let err = read_admin_model_task_default(
            Path("main_chat".to_string()),
            State(AppState::test_stub()),
            sample_admin(),
        )
        .await
        .expect_err(
            "valid admin model-task-default detail request should reach db pool boundary while sidecar has no db pool",
        );

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn read_admin_model_task_default_rejects_invalid_task_type_before_db_pool() {
        let err = read_admin_model_task_default(
            Path("bogus".to_string()),
            State(AppState::test_stub()),
            sample_admin(),
        )
        .await
        .expect_err("invalid task_type should fail before db pool lookup like current route");

        assert_eq!(err.status, StatusCode::BAD_REQUEST);
        assert!(err.detail.contains("Invalid task_type"));
        assert!(err.detail.contains("main_chat"));
    }

    #[tokio::test]
    async fn update_admin_model_task_default_valid_request_reaches_db_pool_boundary() {
        let err = update_admin_model_task_default(
            Path("main_chat".to_string()),
            State(AppState::test_stub()),
            sample_admin(),
            HeaderMap::new(),
            Json(AdminModelTaskDefaultUpdateRequest {
                model_preset_id: sample_model_preset_id(),
            }),
        )
        .await
        .expect_err(
            "valid admin model-task-default write request should reach db pool boundary while sidecar has no db pool",
        );

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn update_admin_model_task_default_rejects_invalid_task_type_before_db_pool() {
        let err = update_admin_model_task_default(
            Path("bogus".to_string()),
            State(AppState::test_stub()),
            sample_admin(),
            HeaderMap::new(),
            Json(AdminModelTaskDefaultUpdateRequest {
                model_preset_id: sample_model_preset_id(),
            }),
        )
        .await
        .expect_err("invalid task_type should fail before db pool lookup like current route");

        assert_eq!(err.status, StatusCode::BAD_REQUEST);
        assert!(err.detail.contains("Invalid task_type"));
        assert!(err.detail.contains("main_chat"));
    }

    #[test]
    fn gen20_like_escaping_and_filter_validators() {
        assert_eq!(escape_like_pattern("100%_a\\b"), "100\\%\\_a\\\\b");
        assert_eq!(escape_like_pattern("plain"), "plain");

        assert_eq!(parse_optional_rfc3339(None, "from").unwrap(), None);
        assert_eq!(parse_optional_rfc3339(Some("  "), "from").unwrap(), None);
        assert_eq!(
            parse_optional_rfc3339(Some("2026-03-18T10:00:00+02:00"), "from").unwrap(),
            Some(ts("2026-03-18T08:00:00Z"))
        );
        let bad_ts = parse_optional_rfc3339(Some("2026-03-18"), "from").unwrap_err();
        assert_eq!(bad_ts.status, StatusCode::UNPROCESSABLE_ENTITY);

        assert_eq!(parse_optional_uuid(None, "user_id").unwrap(), None);
        assert_eq!(parse_optional_uuid(Some(" "), "user_id").unwrap(), None);
        assert_eq!(
            parse_optional_uuid(Some(&sample_user_id().to_string()), "user_id").unwrap(),
            Some(sample_user_id())
        );
        let bad_uuid = parse_optional_uuid(Some("not-a-uuid"), "user_id").unwrap_err();
        assert_eq!(bad_uuid.status, StatusCode::UNPROCESSABLE_ENTITY);

        assert_eq!(validate_optional_status_code(None).unwrap(), None);
        assert_eq!(validate_optional_status_code(Some(100)).unwrap(), Some(100));
        assert_eq!(validate_optional_status_code(Some(599)).unwrap(), Some(599));
        assert_eq!(
            validate_optional_status_code(Some(99)).unwrap_err().status,
            StatusCode::UNPROCESSABLE_ENTITY
        );
        assert_eq!(
            validate_optional_status_code(Some(600)).unwrap_err().status,
            StatusCode::UNPROCESSABLE_ENTITY
        );
    }

    #[test]
    fn gen20_usage_summary_and_pipeline_queries_cast_safely_and_match_schema() {
        let (today, d7, d30) = usage_window_cutoffs(ts("2026-03-18T14:30:00Z"));
        assert_eq!(today, ts("2026-03-18T00:00:00Z"));
        assert_eq!(d7, ts("2026-03-11T14:30:00Z"));
        assert_eq!(d30, ts("2026-02-16T14:30:00Z"));

        let usage_sql = admin_usage_summary_query();
        assert!(usage_sql.contains("FROM token_usage_ledger"));
        assert!(usage_sql.contains("COALESCE(SUM(prompt_tokens)"));
        assert!(usage_sql.contains("::BIGINT"));
        assert!(usage_sql.contains("::DOUBLE PRECISION"));

        assert!(admin_async_jobs_health_query().contains("FROM async_jobs"));
        let social_sql = admin_social_generation_tasks_health_query();
        assert!(social_sql.contains("FROM social_generation_tasks AS s"));
        assert!(social_sql.contains("JOIN async_jobs AS j ON j.id = s.job_id"));
        assert!(admin_bark_deliveries_health_query().contains("FROM bark_notification_deliveries"));
        assert!(admin_social_memory_jobs_health_query().contains("FROM social_memory_jobs"));

        let impact_sql = admin_model_preset_impact_query();
        assert!(impact_sql.contains("FROM conversations WHERE model_preset_id = $1"));
        assert!(impact_sql.contains("FROM user_model_profiles WHERE model_preset_id = $1"));
        assert!(impact_sql.contains("FROM admin_model_task_defaults WHERE model_preset_id = $1"));
        assert!(!impact_sql.contains("prompt_templates"));

        let clear_detail_sql = admin_model_task_default_detail_for_clear_query();
        assert!(clear_detail_sql.contains("admin_model_task_defaults"));
        assert!(clear_detail_sql.contains("LIMIT 1 FOR UPDATE OF defaults"));
        assert!(
            admin_model_task_default_delete_query()
                .contains("DELETE FROM admin_model_task_defaults")
        );
        assert!(!should_audit_task_default_clear(0));
        assert!(should_audit_task_default_clear(1));
        assert!(!should_audit_task_default_clear(2));
        assert!(
            admin_model_task_default_clear_audit_insert_query()
                .contains("'model_task_default.clear'")
        );
        assert!(error_log_delete_single_query().contains("DELETE FROM error_logs WHERE id = $1"));
        assert!(error_log_delete_audit_insert_query().contains("'error_log.delete'"));

        assert_eq!(
            admin_user_revoke_sessions_audit_detail(&sample_admin_user_row(), 3),
            json!({
                "email": "user@example.com",
                "username": "User",
                "revoked_count": 3,
            })
        );
    }

    #[tokio::test]
    async fn gen20_handlers_validate_inputs_and_reach_db_boundary() {
        let usage_err = read_admin_usage_summary(State(AppState::test_stub()), sample_admin())
            .await
            .expect_err("usage summary reaches db pool");
        assert_eq!(usage_err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(usage_err.detail, "database pool not configured");

        let self_revoke_err = revoke_admin_user_sessions(
            Path(sample_admin().0.id),
            State(AppState::test_stub()),
            sample_admin(),
            HeaderMap::new(),
        )
        .await
        .expect_err("self session revoke must be rejected with 400");
        assert_eq!(self_revoke_err.status, StatusCode::BAD_REQUEST);
        assert_eq!(self_revoke_err.detail, "Cannot revoke your own sessions");

        let revoke_err = revoke_admin_user_sessions(
            Path(sample_user_id()),
            State(AppState::test_stub()),
            sample_admin(),
            HeaderMap::new(),
        )
        .await
        .expect_err("valid revoke reaches db pool");
        assert_eq!(revoke_err.status, StatusCode::INTERNAL_SERVER_ERROR);

        let audit_bad_range = read_admin_audit_logs(
            Query(AdminAuditLogQuery {
                from: Some("2026-04-02T00:00:00Z".to_string()),
                to: Some("2026-04-01T00:00:00Z".to_string()),
                ..AdminAuditLogQuery::default()
            }),
            State(AppState::test_stub()),
            sample_admin(),
        )
        .await
        .expect_err("inverted audit range must return 422");
        assert_eq!(audit_bad_range.status, StatusCode::UNPROCESSABLE_ENTITY);

        let error_bad_uuid = read_error_logs(
            Query(ErrorLogListQuery {
                user_id: Some("bad-uuid".to_string()),
                ..ErrorLogListQuery::default()
            }),
            State(AppState::test_stub()),
            sample_admin(),
        )
        .await
        .expect_err("invalid user_id must return 422");
        assert_eq!(error_bad_uuid.status, StatusCode::UNPROCESSABLE_ENTITY);

        let error_bad_status = read_error_logs(
            Query(ErrorLogListQuery {
                status_code: Some(999),
                ..ErrorLogListQuery::default()
            }),
            State(AppState::test_stub()),
            sample_admin(),
        )
        .await
        .expect_err("invalid status_code must return 422");
        assert_eq!(error_bad_status.status, StatusCode::UNPROCESSABLE_ENTITY);

        let del_err = delete_error_log(
            Path(sample_error_id()),
            State(AppState::test_stub()),
            sample_admin(),
            HeaderMap::new(),
        )
        .await
        .expect_err("single error delete reaches db pool");
        assert_eq!(del_err.status, StatusCode::INTERNAL_SERVER_ERROR);

        let impact_err = read_admin_model_preset_impact(
            Path(sample_model_preset_id()),
            State(AppState::test_stub()),
            sample_admin(),
        )
        .await
        .expect_err("preset impact reaches db pool");
        assert_eq!(impact_err.status, StatusCode::INTERNAL_SERVER_ERROR);

        let clear_bad_task = clear_admin_model_task_default(
            Path("bogus".to_string()),
            State(AppState::test_stub()),
            sample_admin(),
            HeaderMap::new(),
        )
        .await
        .expect_err("invalid task_type must return 400");
        assert_eq!(clear_bad_task.status, StatusCode::BAD_REQUEST);

        let clear_err = clear_admin_model_task_default(
            Path("main_chat".to_string()),
            State(AppState::test_stub()),
            sample_admin(),
            HeaderMap::new(),
        )
        .await
        .expect_err("clear task default reaches db pool");
        assert_eq!(clear_err.status, StatusCode::INTERNAL_SERVER_ERROR);
    }
}
