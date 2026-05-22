use std::collections::HashMap;

use axum::{
    Json,
    extract::{Path, Query, State},
    http::{HeaderMap, StatusCode},
};
use chrono::{DateTime, Duration, Utc};
use redis::AsyncCommands;
use serde::{Deserialize, Serialize};
use serde_json::Value;
use sqlx::{PgPool, Postgres, QueryBuilder, Row};
use uuid::Uuid;

use super::{error::ApiError, middleware::AdminUser};
use crate::{
    app::AppState, build_error_log_cleanup_execute_payload, canonicalize_model_preset_type,
    expected_preset_type_for_task, resolve_model_preset_request_filter,
};

const GLOBAL_SYSTEM_SETTINGS_SCOPE: &str = "global";
const ADMIN_MODEL_TASK_TYPES: [&str; 7] = [
    "main_chat",
    "embedding",
    "memory_query",
    "memory_rerank",
    "image_generation",
    "vision",
    "table_fill",
];

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct AdminSystemSettingsResponse {
    pub allow_public_registration: bool,
    pub created_at: DateTime<Utc>,
    pub updated_at: DateTime<Utc>,
}

#[derive(Debug, Deserialize)]
pub struct AdminSystemSettingsUpdateRequest {
    pub allow_public_registration: Option<bool>,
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
    pub preset_type: String,
    pub input_price_per_million: f64,
    pub cache_write_input_price_per_million: f64,
    pub cache_read_input_price_per_million: f64,
    pub output_price_per_million: f64,
    pub is_valid: bool,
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

#[derive(Debug, Deserialize, Default)]
pub struct AdminAuditLogQuery {
    pub page: Option<u32>,
    pub per_page: Option<u32>,
    pub action: Option<String>,
    pub admin_id: Option<Uuid>,
}

#[derive(Debug, Deserialize, Default)]
pub struct AdminUserListQuery {
    pub page: Option<u32>,
    pub per_page: Option<u32>,
    pub search: Option<String>,
    pub role: Option<String>,
    pub status: Option<String>,
}

#[derive(Debug, Deserialize, Default)]
pub struct AdminModelPresetQuery {
    pub preset_type: Option<String>,
}

#[derive(Debug, Deserialize, Default)]
pub struct ErrorLogListQuery {
    pub page: Option<u32>,
    pub per_page: Option<u32>,
    pub level: Option<String>,
    pub source: Option<String>,
    pub path: Option<String>,
    pub start_date: Option<DateTime<Utc>>,
    pub end_date: Option<DateTime<Utc>>,
}

#[derive(Debug, Clone)]
struct SystemSettingsRow {
    allow_public_registration: bool,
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
    preset_type: String,
    input_price_per_million: f64,
    cache_write_input_price_per_million: f64,
    cache_read_input_price_per_million: f64,
    output_price_per_million: f64,
    is_valid: bool,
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
    "SELECT allow_public_registration, created_at, updated_at \
     FROM system_settings WHERE scope = $1 LIMIT 1"
}

fn system_settings_insert_default_query() -> &'static str {
    "INSERT INTO system_settings (scope, allow_public_registration) \
     VALUES ($1, TRUE) \
     ON CONFLICT (scope) DO NOTHING \
     RETURNING allow_public_registration, created_at, updated_at"
}

fn system_settings_update_registration_query() -> &'static str {
    "UPDATE system_settings \
     SET allow_public_registration = $1, updated_at = NOW() \
     WHERE scope = $2 AND allow_public_registration IS DISTINCT FROM $1 \
     RETURNING allow_public_registration, created_at, updated_at"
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
            (SELECT COUNT(*)::BIGINT FROM messages) AS total_messages"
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

fn admin_model_preset_list_query() -> &'static str {
    "SELECT id, created_at, updated_at, user_id, name, provider, base_url, key_hint, \
            model_name, preset_type, input_price_per_million, cache_write_input_price_per_million, \
            cache_read_input_price_per_million, output_price_per_million, is_valid \
     FROM model_presets WHERE user_id IS NULL ORDER BY created_at"
}

fn admin_model_preset_detail_query() -> &'static str {
    "SELECT id, created_at, updated_at, user_id, name, provider, base_url, key_hint, \
            model_name, preset_type, input_price_per_million, cache_write_input_price_per_million, \
            cache_read_input_price_per_million, output_price_per_million, is_valid \
     FROM model_presets WHERE id = $1 AND user_id IS NULL LIMIT 1"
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
            model_name, preset_type, input_price_per_million, cache_write_input_price_per_million, \
            cache_read_input_price_per_million, output_price_per_million, is_valid \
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

fn admin_audit_log_count_query() -> &'static str {
    "SELECT COUNT(*)::BIGINT AS count FROM admin_audit_logs"
}

fn admin_audit_log_list_query() -> &'static str {
    "SELECT id, admin_id, action, target_type, target_id, detail, ip_address, created_at \
     FROM admin_audit_logs"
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
        preset_type: row.get("preset_type"),
        input_price_per_million: row.get("input_price_per_million"),
        cache_write_input_price_per_million: row.get("cache_write_input_price_per_million"),
        cache_read_input_price_per_million: row.get("cache_read_input_price_per_million"),
        output_price_per_million: row.get("output_price_per_million"),
        is_valid: row.get("is_valid"),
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

fn admin_audit_log_row_from_pg(row: sqlx::postgres::PgRow) -> AdminAuditLogRow {
    AdminAuditLogRow {
        id: row.get("id"),
        admin_id: row.get("admin_id"),
        action: row.get("action"),
        target_type: row.get("target_type"),
        target_id: row.get("target_id"),
        detail: row.get("detail"),
        ip_address: row.get("ip_address"),
        created_at: row.get("created_at"),
    }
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
    let preset_type =
        canonicalize_model_preset_type(Some(&row.preset_type), &row.provider, &row.model_name);
    AdminModelPresetResponse {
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
        preset_type: preset_info.map(|(_, provider, model_name, preset_type)| {
            canonicalize_model_preset_type(Some(preset_type), provider, model_name)
        }),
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
    let actual = canonicalize_model_preset_type(
        Some(preset.preset_type.as_str()),
        &preset.provider,
        &preset.model_name,
    );
    if actual != required {
        return Err(ApiError::bad_request(format!(
            "Task {task_type} requires a {required} preset, got {actual}"
        )));
    }
    Ok(actual)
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

fn ip_address_from_headers(headers: &HeaderMap) -> Option<String> {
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

fn push_admin_audit_log_filters(
    builder: &mut QueryBuilder<'_, Postgres>,
    action: Option<&str>,
    admin_id: Option<Uuid>,
) {
    let mut has_filter = false;
    if let Some(action) = action.filter(|value| !value.is_empty()) {
        builder
            .push(" WHERE action = ")
            .push_bind(action.to_owned());
        has_filter = true;
    }
    if let Some(admin_id) = admin_id {
        if has_filter {
            builder.push(" AND ");
        } else {
            builder.push(" WHERE ");
        }
        builder.push("admin_id = ").push_bind(admin_id);
    }
}

fn push_error_log_filters(
    builder: &mut QueryBuilder<'_, Postgres>,
    level: Option<&str>,
    source: Option<&str>,
    path: Option<&str>,
    start_date: Option<DateTime<Utc>>,
    end_date: Option<DateTime<Utc>>,
) {
    let mut has_filter = false;
    if let Some(level) = level.filter(|value| !value.is_empty()) {
        builder.push(" WHERE level = ").push_bind(level.to_owned());
        has_filter = true;
    }
    if let Some(source) = source.filter(|value| !value.is_empty()) {
        if has_filter {
            builder.push(" AND ");
        } else {
            builder.push(" WHERE ");
        }
        builder.push("source = ").push_bind(source.to_owned());
        has_filter = true;
    }
    if let Some(path) = path.filter(|value| !value.is_empty()) {
        if has_filter {
            builder.push(" AND ");
        } else {
            builder.push(" WHERE ");
        }
        builder.push("path ILIKE ").push_bind(format!("%{path}%"));
        has_filter = true;
    }
    if let Some(start_date) = start_date {
        if has_filter {
            builder.push(" AND ");
        } else {
            builder.push(" WHERE ");
        }
        builder.push("created_at >= ").push_bind(start_date);
        has_filter = true;
    }
    if let Some(end_date) = end_date {
        if has_filter {
            builder.push(" AND ");
        } else {
            builder.push(" WHERE ");
        }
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

pub async fn update_system_settings(
    State(state): State<AppState>,
    admin: AdminUser,
    headers: HeaderMap,
    Json(body): Json<AdminSystemSettingsUpdateRequest>,
) -> Result<Json<AdminSystemSettingsResponse>, ApiError> {
    let pool = db_pool(&state)?;
    let current = load_or_create_system_settings(pool).await?;
    let Some(next_allow_public_registration) = body.allow_public_registration else {
        return Ok(Json(response_from_row(current)));
    };

    if current.allow_public_registration == next_allow_public_registration {
        return Ok(Json(response_from_row(current)));
    }

    let detail = serde_json::json!({
        "allow_public_registration": {
            "from": current.allow_public_registration,
            "to": next_allow_public_registration,
        }
    });
    let ip_address = ip_address_from_headers(&headers);
    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to update system settings"))?;

    let updated_row = sqlx::query(system_settings_update_registration_query())
        .bind(next_allow_public_registration)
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
        .bind(&detail)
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

pub async fn read_admin_audit_logs(
    Query(query): Query<AdminAuditLogQuery>,
    State(state): State<AppState>,
    _admin: AdminUser,
) -> Result<Json<AdminAuditLogListResponse>, ApiError> {
    let (page, per_page) = validate_admin_audit_log_pagination(query.page, query.per_page)?;
    let pool = db_pool(&state)?;

    let mut count_builder: QueryBuilder<'_, Postgres> =
        QueryBuilder::new(admin_audit_log_count_query());
    push_admin_audit_log_filters(&mut count_builder, query.action.as_deref(), query.admin_id);
    let count_row = count_builder
        .build()
        .fetch_one(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to count admin audit logs"))?;
    let total: i64 = count_row.get("count");

    let offset = i64::from(page - 1) * i64::from(per_page);
    let mut builder: QueryBuilder<'_, Postgres> = QueryBuilder::new(admin_audit_log_list_query());
    push_admin_audit_log_filters(&mut builder, query.action.as_deref(), query.admin_id);
    builder
        .push(" ORDER BY created_at DESC OFFSET ")
        .push_bind(offset)
        .push(" LIMIT ")
        .push_bind(i64::from(per_page));

    let rows = builder
        .build()
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load admin audit logs"))?;

    Ok(Json(AdminAuditLogListResponse {
        items: rows
            .into_iter()
            .map(admin_audit_log_row_from_pg)
            .map(admin_audit_log_response_from_row)
            .collect(),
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
    let pool = db_pool(&state)?;

    let mut count_builder: QueryBuilder<'_, Postgres> = QueryBuilder::new(error_log_total_query());
    push_error_log_filters(
        &mut count_builder,
        query.level.as_deref(),
        query.source.as_deref(),
        query.path.as_deref(),
        query.start_date,
        query.end_date,
    );
    let count_row = count_builder
        .build()
        .fetch_one(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to count error logs"))?;
    let total: i64 = count_row.get("count");

    let offset = i64::from(page - 1) * i64::from(per_page);
    let mut builder: QueryBuilder<'_, Postgres> = QueryBuilder::new(error_log_list_query());
    push_error_log_filters(
        &mut builder,
        query.level.as_deref(),
        query.source.as_deref(),
        query.path.as_deref(),
        query.start_date,
        query.end_date,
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
    use axum::{
        Json,
        extract::Path,
        extract::Query,
        extract::State,
        http::{HeaderMap, StatusCode},
    };
    use chrono::{DateTime, Utc};
    use serde_json::json;
    use uuid::Uuid;

    use super::{
        ADMIN_MODEL_TASK_TYPES, AdminAuditLogQuery, AdminAuditLogResponse, AdminAuditLogRow,
        AdminModelPresetQuery, AdminModelPresetResponse, AdminModelPresetRow,
        AdminModelTaskDefaultResponse, AdminModelTaskDefaultRow,
        AdminModelTaskDefaultUpdateRequest, AdminStatsResponse, AdminStatsRow,
        AdminSystemSettingsResponse, AdminSystemSettingsUpdateRequest, AdminUserListQuery,
        AdminUserListResponse, AdminUserResponse, AdminUserRow, ErrorLogCleanupRequest,
        ErrorLogCleanupResponse, ErrorLogDeleteRequest, ErrorLogDeleteResponse,
        ErrorLogLevelCountRow, ErrorLogListQuery, ErrorLogListResponse, ErrorLogResponse,
        ErrorLogRow, ErrorLogStatsResponse, SystemSettingsRow, admin_audit_log_count_query,
        admin_audit_log_list_query, admin_audit_log_response_from_row,
        admin_model_preset_detail_query, admin_model_preset_list_query,
        admin_model_preset_response_from_row, admin_model_task_default_audit_insert_query,
        admin_model_task_default_insert_query, admin_model_task_default_list_query,
        admin_model_task_default_response, admin_model_task_default_update_query,
        admin_stats_query, admin_stats_response_from_row, admin_user_count_query,
        admin_user_detail_query, admin_user_list_query, admin_user_response_from_row,
        cleanup_error_logs, delete_error_logs, error_log_by_level_query,
        error_log_cleanup_task_payload, error_log_delete_before_date_query, error_log_detail_query,
        error_log_last_24h_query, error_log_list_query, error_log_response_from_row,
        error_log_stats_response_from_rows, error_log_total_query,
        global_model_preset_for_task_default_query, ip_address_from_headers, read_admin_audit_logs,
        read_admin_model_preset, read_admin_model_presets, read_admin_model_task_default,
        read_admin_model_task_defaults, read_admin_stats, read_admin_user, read_admin_users,
        read_error_log, read_error_log_stats, read_error_logs, read_system_settings,
        response_from_row, system_settings_audit_insert_query,
        system_settings_insert_default_query, system_settings_query,
        system_settings_update_registration_query, update_admin_model_task_default,
        update_system_settings, validate_admin_model_task_default_preset,
        validate_error_log_cleanup_retention_days,
    };
    use crate::{
        app::AppState,
        public_api::middleware::{AdminUser, AuthUser},
    };
    use blackbox_runtime_kernel::RuntimeMode;
    use sqlx::{Postgres, QueryBuilder};
    use std::collections::BTreeMap;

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
            model_name: "gpt-4o-mini".to_string(),
            preset_type: preset_type.to_string(),
            input_price_per_million: 0.15,
            cache_write_input_price_per_million: 0.075,
            cache_read_input_price_per_million: 0.01,
            output_price_per_million: 0.6,
            is_valid: true,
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
            model_name: "gpt-4o-mini".to_string(),
            preset_type: preset_type.to_string(),
            input_price_per_million: 0.15,
            cache_write_input_price_per_million: 0.075,
            cache_read_input_price_per_million: 0.01,
            output_price_per_million: 0.6,
            is_valid: true,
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
            model_name: Some("gpt-4o-mini".to_string()),
            preset_type: Some("chat".to_string()),
        }
    }

    fn sample_admin_model_task_default_response() -> AdminModelTaskDefaultResponse {
        AdminModelTaskDefaultResponse {
            id: Some(sample_model_task_default_id()),
            task_type: "main_chat".to_string(),
            model_preset_id: Some(sample_model_preset_id()),
            preset_name: Some("Default Chat".to_string()),
            provider: Some("openai".to_string()),
            model_name: Some("gpt-4o-mini".to_string()),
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
    fn admin_system_settings_public_handler_prep_matches_python_response_shape() {
        let response = response_from_row(SystemSettingsRow {
            allow_public_registration: true,
            created_at: ts("2026-01-01T00:00:00Z"),
            updated_at: ts("2026-01-02T00:00:00Z"),
        });

        assert_eq!(
            response,
            AdminSystemSettingsResponse {
                allow_public_registration: true,
                created_at: ts("2026-01-01T00:00:00Z"),
                updated_at: ts("2026-01-02T00:00:00Z"),
            }
        );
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
        assert!(update_query.contains("WHERE scope = $2"));
        assert!(update_query.contains("IS DISTINCT FROM $1"));

        let audit_query = system_settings_audit_insert_query();
        assert!(audit_query.contains("INSERT INTO admin_audit_logs"));
        assert!(audit_query.contains("'system_settings.update'"));
        assert!(audit_query.contains("'system_settings'"));
    }

    #[test]
    fn admin_stats_public_handler_prep_matches_python_response_shape() {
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
        assert!(query.contains("FROM messages"));
        assert!(query.contains("status = 'active'"));
        assert!(query.contains("status = 'disabled'"));
        assert!(query.contains("role = 'admin'"));
        assert!(!query.contains("INSERT"));
        assert!(!query.contains("UPDATE"));
        assert!(!query.contains("DELETE"));
        assert!(!query.contains("admin_audit_logs"));
    }

    #[test]
    fn admin_user_detail_public_handler_prep_matches_python_response_shape() {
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
    fn admin_user_list_public_handler_prep_matches_python_response_shape() {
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
            .expect_err("page zero should be rejected like Python Query(ge=1)");
        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "page must be at least 1");

        let err = super::validate_admin_user_pagination(Some(1), Some(101))
            .expect_err("per_page above 100 should be rejected like Python Query(le=100)");
        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "per_page must be between 1 and 100");

        assert_eq!(
            super::validate_admin_user_pagination(None, None).expect("defaults should pass"),
            (1, 20)
        );
    }

    #[test]
    fn admin_model_preset_public_handler_prep_matches_python_response_shape() {
        let response =
            admin_model_preset_response_from_row(sample_admin_model_preset_row(None, "chat"));

        assert_eq!(response, sample_admin_model_preset_response("text", true));
    }

    #[test]
    fn admin_model_preset_public_handler_prep_marks_user_owned_rows_non_global() {
        let response = admin_model_preset_response_from_row(sample_admin_model_preset_row(
            Some(sample_user_id()),
            "embedding",
        ));

        assert_eq!(
            response,
            AdminModelPresetResponse {
                is_global: false,
                ..sample_admin_model_preset_response("embedding", false)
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
        assert!(!list_query.contains("encrypted_key"));
        assert!(!list_query.contains("INSERT"));
        assert!(!list_query.contains("UPDATE"));
        assert!(!list_query.contains("DELETE"));

        let detail_query = admin_model_preset_detail_query();
        assert!(detail_query.contains("FROM model_presets"));
        assert!(detail_query.contains("WHERE id = $1 AND user_id IS NULL"));
        assert!(detail_query.contains("LIMIT 1"));
        assert!(!detail_query.contains("encrypted_key"));
        assert!(!detail_query.contains("INSERT"));
        assert!(!detail_query.contains("UPDATE"));
        assert!(!detail_query.contains("DELETE"));
    }

    #[test]
    fn admin_model_task_default_public_handler_prep_matches_python_response_shape() {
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

        let err = validate_admin_model_task_default_preset("embedding", &text_preset)
            .expect_err("embedding task should reject text preset");
        assert_eq!(err.status, StatusCode::BAD_REQUEST);
        assert_eq!(
            err.detail,
            "Task embedding requires a embedding preset, got text"
        );
    }

    #[test]
    fn admin_model_task_default_write_sidecar_queries_are_bounded() {
        let preset_query = global_model_preset_for_task_default_query();
        assert!(preset_query.contains("FROM model_presets"));
        assert!(preset_query.contains("WHERE id = $1 AND user_id IS NULL"));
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
        assert!(ADMIN_MODEL_TASK_TYPES.contains(&"table_fill"));
        assert!(!query.contains("encrypted_key"));
        assert!(!query.contains("INSERT"));
        assert!(!query.contains("UPDATE"));
        assert!(!query.contains("DELETE"));
    }

    #[test]
    fn admin_audit_log_public_handler_prep_matches_python_response_shape() {
        let response = admin_audit_log_response_from_row(AdminAuditLogRow {
            id: sample_audit_id(),
            admin_id: Some(sample_user_id()),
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
        let mut count_builder: QueryBuilder<'_, Postgres> =
            QueryBuilder::new(admin_audit_log_count_query());
        super::push_admin_audit_log_filters(
            &mut count_builder,
            Some("user.update"),
            Some(sample_user_id()),
        );
        let count_sql = count_builder.sql();
        assert!(count_sql.contains("FROM admin_audit_logs"));
        assert!(count_sql.contains("WHERE action ="));
        assert!(count_sql.contains("AND admin_id ="));

        let mut list_builder: QueryBuilder<'_, Postgres> =
            QueryBuilder::new(admin_audit_log_list_query());
        super::push_admin_audit_log_filters(&mut list_builder, None, None);
        list_builder
            .push(" ORDER BY created_at DESC OFFSET ")
            .push_bind(0_i64)
            .push(" LIMIT ")
            .push_bind(20_i64);
        let list_sql = list_builder.sql();
        assert!(list_sql.contains("FROM admin_audit_logs"));
        assert!(list_sql.contains("ORDER BY created_at DESC"));
        assert!(list_sql.contains("OFFSET"));
        assert!(list_sql.contains("LIMIT"));
        assert!(!list_sql.contains("INSERT"));
        assert!(!list_sql.contains("UPDATE"));
        assert!(!list_sql.contains("DELETE"));
        assert!(!list_sql.contains("admin_audit_logs WHERE action ="));
    }

    #[test]
    fn error_log_stats_public_handler_prep_matches_python_response_shape() {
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
    fn error_log_detail_public_handler_prep_matches_python_response_shape() {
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
    fn error_log_list_public_handler_prep_matches_python_response_shape() {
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
        let mut count_builder: QueryBuilder<'_, Postgres> =
            QueryBuilder::new(error_log_total_query());
        super::push_error_log_filters(
            &mut count_builder,
            Some("error"),
            Some("backend"),
            Some("/api/v1/chat"),
            Some(ts("2026-01-01T00:00:00Z")),
            Some(ts("2026-01-31T00:00:00Z")),
        );
        let count_sql = count_builder.sql();
        assert!(count_sql.contains("FROM error_logs"));
        assert!(count_sql.contains("WHERE level ="));
        assert!(count_sql.contains("AND source ="));
        assert!(count_sql.contains("AND path ILIKE"));
        assert!(count_sql.contains("AND created_at >="));
        assert!(count_sql.contains("AND created_at <="));

        let mut list_builder: QueryBuilder<'_, Postgres> =
            QueryBuilder::new(error_log_list_query());
        super::push_error_log_filters(&mut list_builder, None, None, None, None, None);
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
    fn error_log_cleanup_public_handler_prep_matches_taskiq_payload_shape() {
        validate_error_log_cleanup_retention_days(1).expect("minimum should pass");
        validate_error_log_cleanup_retention_days(365).expect("maximum should pass");
        let err = validate_error_log_cleanup_retention_days(366)
            .expect_err("retention_days above Python Field(le=365) should be rejected");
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
            .expect_err("page zero should be rejected like Python Query(ge=1)");
        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "page must be at least 1");

        let err = super::validate_error_log_pagination(Some(1), Some(101))
            .expect_err("per_page above 100 should be rejected like Python Query(le=100)");
        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "per_page must be between 1 and 100");

        assert_eq!(
            super::validate_error_log_pagination(None, None).expect("defaults should pass"),
            (1, 20)
        );
    }

    #[tokio::test]
    async fn read_system_settings_valid_request_reaches_db_pool_boundary() {
        let err = read_system_settings(
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_admin(),
        )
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
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_admin(),
            HeaderMap::new(),
            Json(AdminSystemSettingsUpdateRequest {
                allow_public_registration: Some(false),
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
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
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
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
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
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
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
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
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
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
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
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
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
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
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
        let err = read_admin_stats(
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_admin(),
        )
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
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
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
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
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
    async fn read_admin_model_presets_valid_request_reaches_db_pool_boundary() {
        let err = read_admin_model_presets(
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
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
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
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
    async fn read_admin_model_task_defaults_valid_request_reaches_db_pool_boundary() {
        let err = read_admin_model_task_defaults(
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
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
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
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
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_admin(),
        )
        .await
        .expect_err("invalid task_type should fail before db pool lookup like Python route");

        assert_eq!(err.status, StatusCode::BAD_REQUEST);
        assert!(err.detail.contains("Invalid task_type"));
        assert!(err.detail.contains("main_chat"));
    }

    #[tokio::test]
    async fn update_admin_model_task_default_valid_request_reaches_db_pool_boundary() {
        let err = update_admin_model_task_default(
            Path("main_chat".to_string()),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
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
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_admin(),
            HeaderMap::new(),
            Json(AdminModelTaskDefaultUpdateRequest {
                model_preset_id: sample_model_preset_id(),
            }),
        )
        .await
        .expect_err("invalid task_type should fail before db pool lookup like Python route");

        assert_eq!(err.status, StatusCode::BAD_REQUEST);
        assert!(err.detail.contains("Invalid task_type"));
        assert!(err.detail.contains("main_chat"));
    }
}
