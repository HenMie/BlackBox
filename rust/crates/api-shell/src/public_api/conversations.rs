use std::{
    collections::{HashMap, HashSet},
    convert::Infallible,
    future::Future,
    time::Duration as StdDuration,
};

use axum::{
    Json,
    body::{Body, Bytes},
    extract::{DefaultBodyLimit, FromRequest, Multipart, Path, Query, Request, State},
    http::{HeaderMap, HeaderName, StatusCode, header},
    response::{IntoResponse, Response},
};
use chrono::{DateTime, Duration, NaiveDate, NaiveDateTime, TimeZone, Utc};
use reqwest::Method as ReqwestMethod;
use serde::{Deserialize, Deserializer, Serialize};
use serde_json::{Value, json};
use sqlx::{PgPool, Postgres, QueryBuilder, Row};
use tokio::sync::mpsc;
use uuid::Uuid;

use super::calendar::{
    CalendarPromptContext, load_calendar_prompt_context, parse_local_date_from_system,
};
use super::cursor::{TimestampCursor, decode as decode_cursor, encode as encode_cursor, page_size};
use super::idempotency::{
    Claim as IdempotencyClaim, claim as claim_idempotency, complete as complete_idempotency,
    request_hash, required_key,
};
use super::prompts::{
    RenderPreviewBlock, RenderPreviewInputBlock, blocks_reference_calendar_variables,
    build_preview_system_context, chat_recent_messages_count, load_profile_user_context,
    render_preview_input_block_from_pg, render_preview_prep_response,
};
use super::structured_messages::{StoredMessageResponse, StoredMessageRow, response_from_row};
use super::{
    error::{ApiError, ErrorBody},
    middleware::AuthUser,
};
use crate::{
    BackendTextGenerateRequest, CONVERSATION_CHAT_IMPORT_PREFLIGHT_SELECT_SQL,
    ConversationChatImportPreflightError, ConversationChatImportPreflightRequest,
    ConversationCreatePreflightRequest, ConversationDeletePreflightError,
    ConversationDeletePreflightRequest, ConversationUpdatePreflightError,
    ConversationUpdatePreflightRequest,
    app::AppState,
    hindsight::{HindsightError, memory_bank_id},
    preflight_conversation_chat_import, preflight_conversation_create,
    preflight_conversation_delete, preflight_conversation_update,
    prompt_variable_catalog_contracts,
};

#[derive(Debug, Deserialize, Default, utoipa::IntoParams)]
#[into_params(parameter_in = Query)]
pub struct ConversationsQuery {
    /// `active` (default) or `archived`.
    pub status_filter: Option<String>,
    pub character_id: Option<Uuid>,
    pub cursor: Option<String>,
    pub limit: Option<u32>,
}

#[derive(Debug, Deserialize, Serialize, utoipa::ToSchema)]
pub struct ConversationCreateRequest {
    pub character_id: Uuid,
    /// Omit to leave unset; `null` clears; a value sets it.
    #[serde(default)]
    #[schema(value_type = Option<String>, required = false)]
    pub title: NullablePatchField<String>,
    /// Omit to use the default user profile.
    #[serde(default)]
    #[schema(value_type = Option<Uuid>, required = false)]
    pub user_profile_id: NullablePatchField<Uuid>,
}

#[derive(Debug, Deserialize, utoipa::ToSchema)]
pub struct ConversationUpdateRequest {
    /// Omit to keep; `null` clears; a value sets it.
    #[serde(default)]
    #[schema(value_type = Option<String>, required = false)]
    pub title: NullablePatchField<String>,
    /// Omit to keep; `active` or `archived` (`null` is rejected).
    #[serde(default)]
    #[schema(value_type = Option<String>, required = false)]
    pub status: NullablePatchField<String>,
    /// Omit to keep; `null` is rejected; a value rebinds the profile.
    #[serde(default)]
    #[schema(value_type = Option<Uuid>, required = false)]
    pub user_profile_id: NullablePatchField<Uuid>,
    /// Omit to keep; `null` is rejected; a value changes the model preset
    /// and requires `generation_config` in the same request.
    #[serde(default)]
    #[schema(value_type = Option<Uuid>, required = false)]
    pub model_preset_id: NullablePatchField<Uuid>,
    /// Omit to keep; a value replaces the generation config. Required in the
    /// same request when `model_preset_id` changes the model preset.
    // `value_type` keeps this a plain `$ref` in the spec: the `oneOf [null, …]`
    // form that utoipa derives for `Option<T>` is not representable for the
    // Swift OpenAPI generator (property would be skipped entirely).
    #[serde(default)]
    #[schema(value_type = GenerationConfigRequest, required = false)]
    pub generation_config: Option<GenerationConfigRequest>,
}

#[derive(Debug, Clone, Deserialize, Serialize, PartialEq, utoipa::ToSchema)]
pub struct GenerationConfigRequest {
    pub temperature: Option<f64>,
    pub top_p: Option<f64>,
    #[serde(default)]
    pub presence_penalty: Option<f64>,
    #[serde(default)]
    pub frequency_penalty: Option<f64>,
    #[serde(default)]
    pub seed: Option<u64>,
    #[serde(default)]
    pub top_k: Option<u32>,
    pub max_tokens: i32,
    pub reasoning_effort: Option<String>,
    #[serde(default)]
    pub reasoning_budget: Option<u32>,
    #[serde(default)]
    pub reasoning_enabled: Option<bool>,
    #[serde(default)]
    pub response_format: Option<Value>,
    #[serde(default)]
    pub parallel_tool_calls: Option<bool>,
    pub thinking_mode: String,
}

#[derive(Debug, Deserialize, Default)]
pub struct ChatImportQuery {
    #[serde(rename = "format")]
    pub import_format: String,
}

#[derive(Debug, Serialize, PartialEq, Eq, utoipa::ToSchema)]
pub struct ChatImportResponse {
    pub imported_count: usize,
    pub skipped_count: usize,
    pub source_format: String,
    pub message: String,
}

#[derive(Debug, utoipa::ToSchema)]
pub struct ChatImportUploadForm {
    #[schema(format = Binary)]
    #[allow(dead_code)]
    file: String,
}

#[derive(Debug, Clone)]
struct ImportedChatMessage {
    role: String,
    content: String,
    created_at: DateTime<Utc>,
    thinking: Option<String>,
    metadata: Value,
    swipe_alternatives: Vec<String>,
}

#[derive(Debug, Clone)]
struct ImportExistingMessage {
    id: Uuid,
    created_at: DateTime<Utc>,
    parent_id: Option<Uuid>,
    content: Option<String>,
}

#[derive(Debug, Clone)]
struct ImportPersistMessage {
    id: Uuid,
    role: String,
    content: String,
    created_at: DateTime<Utc>,
    parent_id: Option<Uuid>,
    branch_anchor_id: Option<Uuid>,
    thinking: Option<String>,
    metadata: Value,
}

#[derive(Debug, Clone)]
struct ImportBranchSibling {
    id: Uuid,
    active_message_id: Uuid,
}

#[derive(Debug, Clone, Default)]
struct ChatImportMergePlan {
    new_active_messages: Vec<ImportPersistMessage>,
    swipe_extra_messages: Vec<ImportPersistMessage>,
    existing_parent_updates: Vec<(Uuid, Option<Uuid>)>,
    existing_sibling_parent_updates: Vec<(Uuid, Option<Uuid>)>,
    active_head_id: Option<Uuid>,
    skipped_count: usize,
}

#[derive(Debug, Clone)]
struct ActiveChainItem {
    id: Uuid,
    created_at: DateTime<Utc>,
    parent_id: Option<Uuid>,
    is_existing: bool,
}

#[derive(Debug, Clone, Copy)]
struct ChatImportMergeStats {
    imported_count: usize,
    skipped_count: usize,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Default)]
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

#[derive(Debug, Clone)]
struct ConversationRow {
    id: Uuid,
    created_at: DateTime<Utc>,
    updated_at: DateTime<Utc>,
    character_id: Uuid,
    title: Option<String>,
    status: String,
    user_profile_id: Uuid,
    user_profile_name: Option<String>,
    last_message_content: Option<String>,
    message_count: i64,
    model_preset_id: Option<Uuid>,
    preset_name: Option<String>,
    provider: Option<String>,
    model: Option<String>,
    temperature: Option<f64>,
    top_p: Option<f64>,
    max_tokens: i32,
    reasoning_effort: Option<String>,
    top_k: Option<i32>,
    presence_penalty: Option<f64>,
    frequency_penalty: Option<f64>,
    seed: Option<i64>,
    reasoning_budget: Option<i32>,
    reasoning_enabled: Option<bool>,
    response_format: Option<Value>,
    parallel_tool_calls: Option<bool>,
    thinking_mode: String,
    model_configuration_invalidated_at: Option<DateTime<Utc>>,
    model_available: bool,
}

#[derive(Debug, Clone)]
struct UserProfileBinding {
    id: Uuid,
}

#[derive(Debug, Clone)]
struct ChatGenerationMessage {
    id: Uuid,
    content: Option<String>,
}

#[derive(Debug, Clone)]
struct ConversationStreamContext {
    id: Uuid,
    character_id: Uuid,
    character_name: String,
    user_profile_id: Uuid,
    user_profile_name: String,
    memory_enabled: bool,
    model_preset_id: Option<Uuid>,
    generation_temperature: Option<f64>,
    generation_top_p: Option<f64>,
    generation_max_tokens: i32,
    reasoning_effort: Option<String>,
    generation_top_k: Option<i32>,
    generation_presence_penalty: Option<f64>,
    generation_frequency_penalty: Option<f64>,
    generation_seed: Option<i64>,
    generation_reasoning_budget: Option<i32>,
    generation_reasoning_enabled: Option<bool>,
    generation_response_format: Option<Value>,
    generation_parallel_tool_calls: Option<bool>,
    thinking_mode: String,
    user_timezone: String,
    chat_scheme_id: Option<Uuid>,
    prompt_template_id: Option<Uuid>,
}

#[derive(Debug, Clone)]
struct MessagePromptRow {
    role: String,
    content: String,
}

#[derive(Debug, Clone, Serialize, PartialEq, Eq)]
struct PromptContextUsage {
    system_tokens: usize,
    tools_tokens: usize,
    messages_tokens: usize,
    total_prompt_tokens: usize,
    estimation_mode: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq)]
struct ChatGenerationPrompt {
    rendered: String,
    context_usage: PromptContextUsage,
}

#[derive(Debug, serde::Serialize, PartialEq, utoipa::ToSchema)]
pub struct ConversationResponse {
    pub id: Uuid,
    pub created_at: DateTime<Utc>,
    pub updated_at: DateTime<Utc>,
    pub character_id: Uuid,
    pub title: Option<String>,
    pub status: String,
    pub user_profile_id: Uuid,
    pub user_profile_name: String,
    pub last_message_content: Option<String>,
    pub message_count: i64,
    pub model_preset_id: Option<Uuid>,
    pub preset_name: Option<String>,
    pub provider: Option<String>,
    pub model: Option<String>,
    pub generation_config: GenerationConfigRequest,
    pub model_configuration_invalidated_at: Option<DateTime<Utc>>,
    pub model_available: bool,
}

#[derive(Debug, Serialize, PartialEq, utoipa::ToSchema)]
pub struct ConversationPageResponse {
    pub items: Vec<ConversationResponse>,
    pub next_cursor: Option<String>,
    pub has_more: bool,
}

fn db_pool(state: &AppState) -> Result<&PgPool, ApiError> {
    state
        .db_pool
        .as_ref()
        .ok_or_else(|| ApiError::internal("database pool not configured"))
}

const EFFECTIVE_ACTIVE_MESSAGE_STATS_LATERAL: &str = "LEFT JOIN LATERAL ( \
       WITH RECURSIVE effective_active_messages(id, conversation_id, parent_id, parts, created_at) AS ( \
         SELECT root.id, root.conversation_id, root.parent_id, root.parts, root.created_at \
         FROM chat_messages root \
         WHERE root.id = c.active_message_id AND root.conversation_id = c.id \
           AND root.deleted_at IS NULL \
         UNION ALL \
         SELECT parent.id, parent.conversation_id, parent.parent_id, parent.parts, parent.created_at \
         FROM chat_messages parent \
         JOIN effective_active_messages child ON child.parent_id = parent.id \
         WHERE parent.conversation_id = child.conversation_id AND parent.deleted_at IS NULL \
       ) \
       SELECT \
         (SELECT COALESCE((SELECT string_agg(part->>'text', '' ORDER BY part_index) \
                           FROM jsonb_array_elements(active.parts) WITH ORDINALITY AS item(part, part_index) \
                           WHERE part->>'type' = 'text'), '') \
          FROM effective_active_messages active \
          ORDER BY active.created_at DESC, active.id DESC LIMIT 1) AS last_message_content, \
         (SELECT COUNT(*)::BIGINT FROM effective_active_messages) AS message_count \
     ) active_stats ON TRUE ";

fn list_conversations_base_query() -> String {
    format!(
        "SELECT c.id, c.created_at, c.updated_at, c.character_id, c.title, c.status, \
     c.user_profile_id, up.username AS user_profile_name, \
     LEFT(active_stats.last_message_content, 100) AS last_message_content, \
     COALESCE(active_stats.message_count, 0)::BIGINT AS message_count, \
     c.model_preset_id, mp.name AS preset_name, mp.provider, mp.model_name AS model, \
     c.temperature, c.top_p, c.top_k, c.presence_penalty, c.frequency_penalty, c.seed, c.max_tokens, c.reasoning_effort, c.reasoning_budget, c.reasoning_enabled, c.response_format, c.parallel_tool_calls, c.thinking_mode, \
     c.model_configuration_invalidated_at, \
     COALESCE(mp.is_enabled AND mp.is_valid AND (mp.provider_config_id IS NULL OR EXISTS (SELECT 1 FROM model_provider_configs provider_config WHERE provider_config.id = mp.provider_config_id AND provider_config.is_enabled = TRUE AND provider_config.is_valid = TRUE)) AND (mp.catalog_provider_id IS NULL OR EXISTS ( \
       SELECT 1 FROM model_catalog_models catalog WHERE catalog.provider_id = mp.catalog_provider_id \
         AND catalog.model_id = mp.catalog_model_id AND catalog.available = TRUE)), FALSE) AS model_available \
     FROM conversations c \
     JOIN user_profiles up ON up.id = c.user_profile_id AND up.user_id = c.user_id \
     LEFT JOIN model_presets mp ON mp.id = c.model_preset_id \
     {EFFECTIVE_ACTIVE_MESSAGE_STATS_LATERAL} \
     WHERE c.user_id = "
    )
}

fn conversation_detail_query() -> String {
    format!(
        "SELECT c.id, c.created_at, c.updated_at, c.character_id, c.title, c.status, \
     c.user_profile_id, up.username AS user_profile_name, NULL::TEXT AS last_message_content, \
     COALESCE(active_stats.message_count, 0)::BIGINT AS message_count, \
     c.model_preset_id, mp.name AS preset_name, mp.provider, mp.model_name AS model, \
     c.temperature, c.top_p, c.top_k, c.presence_penalty, c.frequency_penalty, c.seed, c.max_tokens, c.reasoning_effort, c.reasoning_budget, c.reasoning_enabled, c.response_format, c.parallel_tool_calls, c.thinking_mode, \
     c.model_configuration_invalidated_at, \
     COALESCE(mp.is_enabled AND mp.is_valid AND (mp.provider_config_id IS NULL OR EXISTS (SELECT 1 FROM model_provider_configs provider_config WHERE provider_config.id = mp.provider_config_id AND provider_config.is_enabled = TRUE AND provider_config.is_valid = TRUE)) AND (mp.catalog_provider_id IS NULL OR EXISTS ( \
       SELECT 1 FROM model_catalog_models catalog WHERE catalog.provider_id = mp.catalog_provider_id \
         AND catalog.model_id = mp.catalog_model_id AND catalog.available = TRUE)), FALSE) AS model_available \
     FROM conversations c \
     LEFT JOIN user_profiles up ON up.id = c.user_profile_id AND up.user_id = c.user_id \
     LEFT JOIN model_presets mp ON mp.id = c.model_preset_id \
     {EFFECTIVE_ACTIVE_MESSAGE_STATS_LATERAL} \
     WHERE c.id = $1 AND c.user_id = $2 LIMIT 1"
    )
}

fn create_conversation_query() -> &'static str {
    "WITH inserted AS ( \
       INSERT INTO conversations (id, user_id, character_id, title, status, user_profile_id, \
         model_preset_id, temperature, top_p, top_k, presence_penalty, frequency_penalty, seed, max_tokens, reasoning_effort, reasoning_budget, reasoning_enabled, response_format, parallel_tool_calls, thinking_mode, \
         model_configuration_invalidated_at) \
       SELECT $1, $2, character.id, $4, 'active', $5, \
         mp.id, \
         ump.temperature, ump.top_p, ump.top_k, ump.presence_penalty, ump.frequency_penalty, ump.seed, \
         COALESCE(ump.max_tokens, LEAST(mp.max_output_tokens, 65535), 65535), \
         ump.reasoning_effort, ump.reasoning_budget, ump.reasoning_enabled, ump.response_format, ump.parallel_tool_calls, COALESCE(ump.thinking_mode, 'auto'), \
         CASE WHEN mp.id IS NULL THEN NOW() ELSE NULL END \
       FROM ai_characters character \
       LEFT JOIN user_model_profiles ump ON ump.user_id = $2 AND ump.task_type = 'main_chat' \
       LEFT JOIN model_presets user_mp ON user_mp.id = ump.model_preset_id \
         AND user_mp.user_id IS NULL AND user_mp.is_enabled = TRUE AND user_mp.is_valid = TRUE \
         AND (user_mp.provider_config_id IS NULL OR EXISTS (SELECT 1 FROM model_provider_configs pc WHERE pc.id = user_mp.provider_config_id AND pc.is_enabled = TRUE AND pc.is_valid = TRUE)) \
         AND (user_mp.catalog_provider_id IS NULL OR EXISTS ( \
           SELECT 1 FROM model_catalog_models catalog \
           WHERE catalog.provider_id = user_mp.catalog_provider_id \
             AND catalog.model_id = user_mp.catalog_model_id AND catalog.available = TRUE)) \
       LEFT JOIN admin_model_task_defaults amd ON amd.task_type = 'main_chat' \
       LEFT JOIN model_presets admin_mp ON admin_mp.id = amd.model_preset_id \
         AND admin_mp.user_id IS NULL AND admin_mp.is_enabled = TRUE AND admin_mp.is_valid = TRUE \
         AND (admin_mp.provider_config_id IS NULL OR EXISTS (SELECT 1 FROM model_provider_configs pc WHERE pc.id = admin_mp.provider_config_id AND pc.is_enabled = TRUE AND pc.is_valid = TRUE)) \
         AND (admin_mp.catalog_provider_id IS NULL OR EXISTS ( \
           SELECT 1 FROM model_catalog_models catalog \
           WHERE catalog.provider_id = admin_mp.catalog_provider_id \
             AND catalog.model_id = admin_mp.catalog_model_id AND catalog.available = TRUE)) \
       LEFT JOIN model_presets mp ON mp.id = CASE \
         WHEN ump.selection_invalidated_at IS NOT NULL THEN NULL \
         WHEN user_mp.id IS NOT NULL THEN user_mp.id \
         WHEN ump.id IS NOT NULL AND ump.model_preset_id IS NOT NULL THEN NULL \
         ELSE admin_mp.id END \
       WHERE character.id = $3 AND character.user_id = $2 \
       RETURNING id, created_at, updated_at, character_id, title, status, user_profile_id, user_id, \
         model_preset_id, temperature, top_p, top_k, presence_penalty, frequency_penalty, seed, max_tokens, reasoning_effort, reasoning_budget, reasoning_enabled, response_format, parallel_tool_calls, thinking_mode, \
         model_configuration_invalidated_at \
     ) \
     SELECT c.id, c.created_at, c.updated_at, c.character_id, c.title, c.status, \
       c.user_profile_id, up.username AS user_profile_name, NULL::TEXT AS last_message_content, \
       0::BIGINT AS message_count, c.model_preset_id, mp.name AS preset_name, \
       mp.provider, mp.model_name AS model, c.temperature, c.top_p, c.top_k, c.presence_penalty, c.frequency_penalty, c.seed, c.max_tokens, \
       c.reasoning_effort, c.reasoning_budget, c.reasoning_enabled, c.response_format, c.parallel_tool_calls, c.thinking_mode, c.model_configuration_invalidated_at, \
       COALESCE(mp.is_enabled AND mp.is_valid AND (mp.provider_config_id IS NULL OR EXISTS (SELECT 1 FROM model_provider_configs provider_config WHERE provider_config.id = mp.provider_config_id AND provider_config.is_enabled = TRUE AND provider_config.is_valid = TRUE)) AND (mp.catalog_provider_id IS NULL OR EXISTS ( \
         SELECT 1 FROM model_catalog_models catalog WHERE catalog.provider_id = mp.catalog_provider_id \
           AND catalog.model_id = mp.catalog_model_id AND catalog.available = TRUE)), FALSE) AS model_available \
     FROM inserted c \
     JOIN user_profiles up ON up.id = c.user_profile_id AND up.user_id = c.user_id \
     LEFT JOIN model_presets mp ON mp.id = c.model_preset_id"
}

fn update_conversation_returning_select_suffix() -> String {
    format!(
        " RETURNING id, created_at, updated_at, character_id, title, status, user_profile_id, user_id, \
         model_preset_id, temperature, top_p, top_k, presence_penalty, frequency_penalty, seed, max_tokens, reasoning_effort, reasoning_budget, reasoning_enabled, response_format, parallel_tool_calls, thinking_mode, \
         model_configuration_invalidated_at, active_message_id \
     ) \
     SELECT c.id, c.created_at, c.updated_at, c.character_id, c.title, c.status, \
       c.user_profile_id, up.username AS user_profile_name, NULL::TEXT AS last_message_content, \
       COALESCE(active_stats.message_count, 0)::BIGINT AS message_count, \
       c.model_preset_id, mp.name AS preset_name, mp.provider, mp.model_name AS model, \
       c.temperature, c.top_p, c.top_k, c.presence_penalty, c.frequency_penalty, c.seed, c.max_tokens, c.reasoning_effort, c.reasoning_budget, c.reasoning_enabled, c.response_format, c.parallel_tool_calls, c.thinking_mode, \
       c.model_configuration_invalidated_at, \
       COALESCE(mp.is_enabled AND mp.is_valid AND (mp.provider_config_id IS NULL OR EXISTS (SELECT 1 FROM model_provider_configs provider_config WHERE provider_config.id = mp.provider_config_id AND provider_config.is_enabled = TRUE AND provider_config.is_valid = TRUE)) AND (mp.catalog_provider_id IS NULL OR EXISTS ( \
         SELECT 1 FROM model_catalog_models catalog WHERE catalog.provider_id = mp.catalog_provider_id \
           AND catalog.model_id = mp.catalog_model_id AND catalog.available = TRUE)), FALSE) AS model_available \
     FROM updated c \
     JOIN user_profiles up ON up.id = c.user_profile_id AND up.user_id = c.user_id \
     LEFT JOIN model_presets mp ON mp.id = c.model_preset_id \
     {EFFECTIVE_ACTIVE_MESSAGE_STATS_LATERAL}"
    )
}

fn conversation_delete_inventory_query() -> &'static str {
    "SELECT c.character_id, c.user_profile_id, m.id AS message_id \
     FROM conversations c \
     LEFT JOIN chat_messages m ON m.conversation_id = c.id AND m.deleted_at IS NULL \
     WHERE c.id = $1 AND c.user_id = $2"
}

fn delete_conversation_query() -> &'static str {
    "DELETE FROM conversations WHERE id = $1 AND user_id = $2"
}

fn active_conversation_lookup_query() -> &'static str {
    "SELECT id FROM conversations \
     WHERE user_id = $1 AND character_id = $2 AND user_profile_id = $3 \
       AND status = 'active' \
     ORDER BY updated_at DESC, id DESC LIMIT 1"
}

fn active_conversation_count_for_profile_query() -> &'static str {
    "SELECT COUNT(*)::BIGINT FROM conversations \
     WHERE user_id = $1 AND character_id = $2 AND user_profile_id = $3 \
       AND status = 'active'"
}

fn conversation_stream_context_query() -> &'static str {
    "SELECT c.id, c.character_id, c.user_profile_id, \
       ch.name AS character_name, COALESCE(up.username, 'Unknown profile') AS user_profile_name, \
       COALESCE(ch.memory_enabled, FALSE) AS memory_enabled, \
       mp.id AS model_preset_id, c.temperature AS generation_temperature, \
       c.top_p AS generation_top_p, c.top_k AS generation_top_k, c.max_tokens AS generation_max_tokens, \
       c.reasoning_effort AS reasoning_effort, c.presence_penalty AS generation_presence_penalty, c.frequency_penalty AS generation_frequency_penalty, c.seed AS generation_seed, c.reasoning_budget AS generation_reasoning_budget, c.reasoning_enabled AS generation_reasoning_enabled, c.response_format AS generation_response_format, c.parallel_tool_calls AS generation_parallel_tool_calls, c.thinking_mode, \
       u.timezone AS user_timezone, \
       ch.chat_scheme_id, ch.prompt_template_id \
     FROM conversations c \
     JOIN users u ON u.id = c.user_id \
     LEFT JOIN ai_characters ch ON ch.id = c.character_id AND ch.user_id = c.user_id \
     LEFT JOIN user_profiles up ON up.id = c.user_profile_id AND up.user_id = c.user_id \
     LEFT JOIN model_presets mp ON mp.id = c.model_preset_id \
       AND mp.user_id IS NULL AND mp.is_enabled = TRUE AND mp.is_valid = TRUE \
       AND (mp.provider_config_id IS NULL OR EXISTS (SELECT 1 FROM model_provider_configs provider_config WHERE provider_config.id = mp.provider_config_id AND provider_config.is_enabled = TRUE AND provider_config.is_valid = TRUE)) \
       AND (mp.catalog_provider_id IS NULL OR EXISTS ( \
         SELECT 1 FROM model_catalog_models catalog \
         WHERE catalog.provider_id = mp.catalog_provider_id \
           AND catalog.model_id = mp.catalog_model_id AND catalog.available = TRUE)) \
     WHERE c.id = $1 AND c.user_id = $2 LIMIT 1"
}

fn owned_conversation_lock_query() -> &'static str {
    "SELECT id FROM conversations WHERE id = $1 AND user_id = $2 FOR UPDATE"
}

fn message_history_prompt_rows_query() -> &'static str {
    "WITH RECURSIVE effective_active_messages(id, conversation_id, parent_id, role, parts, created_at) AS ( \
       SELECT root.id, root.conversation_id, root.parent_id, root.role, root.parts, root.created_at \
       FROM conversations conversation \
       JOIN chat_messages root ON root.id = conversation.active_message_id \
       WHERE conversation.id = $1 AND root.deleted_at IS NULL \
       UNION ALL \
       SELECT parent.id, parent.conversation_id, parent.parent_id, parent.role, parent.parts, parent.created_at \
       FROM chat_messages parent \
       JOIN effective_active_messages child ON child.parent_id = parent.id \
       WHERE parent.conversation_id = child.conversation_id AND parent.deleted_at IS NULL \
     ) \
     SELECT active.role, COALESCE(( \
       SELECT string_agg(part->>'text', '' ORDER BY part_index) \
       FROM jsonb_array_elements(active.parts) WITH ORDINALITY AS item(part, part_index) \
       WHERE part->>'type' = 'text' \
     ), '') AS content \
     FROM effective_active_messages active \
     ORDER BY active.created_at"
}

const MAX_IMPORT_SIZE_BYTES: usize = 50 * 1024 * 1024;
const MAX_IMPORT_MULTIPART_ENVELOPE_BYTES: usize = 1024 * 1024;
const MAX_IMPORT_BODY_LIMIT_BYTES: usize =
    MAX_IMPORT_SIZE_BYTES + MAX_IMPORT_MULTIPART_ENVELOPE_BYTES;
const MAX_IMPORT_MESSAGES: usize = 10_000;
const MAX_SWIPE_ALTERNATIVES: usize = 50;

fn chat_import_existing_active_messages_query() -> &'static str {
    "WITH RECURSIVE active_path(id, parent_id) AS ( \
       SELECT message.id, message.parent_id \
       FROM conversations conversation \
       JOIN chat_messages message ON message.id = conversation.active_message_id \
       WHERE conversation.id = $1 AND message.deleted_at IS NULL \
       UNION ALL \
       SELECT parent.id, parent.parent_id \
       FROM chat_messages parent \
       JOIN active_path child ON child.parent_id = parent.id \
       WHERE parent.deleted_at IS NULL \
     ) \
     SELECT message.id, message.created_at, message.parent_id, \
       text_parts.content \
     FROM chat_messages message \
     JOIN active_path active ON message.id = active.id \
     LEFT JOIN LATERAL ( \
       SELECT NULLIF(string_agg(part.value->>'text', '' ORDER BY part.ordinal), '') AS content \
       FROM jsonb_array_elements(message.parts) WITH ORDINALITY AS part(value, ordinal) \
       WHERE part.value->>'type' = 'text' \
     ) text_parts ON TRUE \
     ORDER BY message.created_at, message.id \
     FOR UPDATE OF message"
}

fn chat_import_branch_siblings_query() -> &'static str {
    "SELECT sibling.id, active.id AS active_message_id \
     FROM chat_messages active \
     JOIN chat_messages sibling \
       ON sibling.conversation_id = active.conversation_id \
      AND sibling.parent_id IS NOT DISTINCT FROM active.parent_id \
      AND sibling.role = active.role \
      AND sibling.id != active.id \
      AND sibling.deleted_at IS NULL \
     WHERE active.conversation_id = $1 \
       AND active.id = ANY($2::uuid[]) \
     ORDER BY active.id, sibling.id FOR UPDATE OF sibling"
}

fn chat_import_insert_message_query() -> &'static str {
    "INSERT INTO chat_messages \
       (id, conversation_id, parent_id, role, parts, metadata, status, format_version, created_at, updated_at) \
     VALUES ($1, $2, $3, $4, $5, $6, 'complete', 1, $7, $7)"
}

fn chat_import_update_parent_query() -> &'static str {
    "UPDATE chat_messages SET parent_id = $1, updated_at = NOW() WHERE id = $2"
}

fn chat_import_update_head_query() -> &'static str {
    "UPDATE conversations SET active_message_id = $2, updated_at = NOW() WHERE id = $1"
}

fn normalized_import_format(value: &str) -> String {
    value.trim().to_ascii_lowercase()
}

fn parse_import_datetime(value: &str) -> Result<DateTime<Utc>, ApiError> {
    if value.chars().all(|ch| ch.is_ascii_digit()) && value.len() >= 10 {
        let millis = value
            .parse::<i64>()
            .map_err(|_| ApiError::bad_request(format!("Invalid numeric timestamp: {value:?}")))?;
        return DateTime::<Utc>::from_timestamp_millis(millis)
            .ok_or_else(|| ApiError::bad_request(format!("Invalid numeric timestamp: {value:?}")));
    }

    let normalized = value.replace('Z', "+00:00");
    if let Ok(parsed) = DateTime::parse_from_rfc3339(&normalized) {
        return Ok(parsed.with_timezone(&Utc));
    }
    if let Ok(naive) = NaiveDateTime::parse_from_str(&normalized, "%Y-%m-%dT%H:%M:%S%.f") {
        return Ok(Utc.from_utc_datetime(&naive));
    }
    if let Ok(naive) = NaiveDateTime::parse_from_str(&normalized, "%Y-%m-%d %H:%M:%S%.f") {
        return Ok(Utc.from_utc_datetime(&naive));
    }
    if let Ok(date) = NaiveDate::parse_from_str(&normalized, "%Y-%m-%d")
        && let Some(naive) = date.and_hms_opt(0, 0, 0)
    {
        return Ok(Utc.from_utc_datetime(&naive));
    }

    Err(ApiError::bad_request(format!(
        "Invalid datetime: {value:?}"
    )))
}

fn trim_json_string(value: Option<&Value>) -> Option<String> {
    value
        .and_then(Value::as_str)
        .map(str::trim)
        .filter(|value| !value.is_empty())
        .map(ToOwned::to_owned)
}

fn parse_sillytavern_import(raw: &[u8]) -> Result<(Vec<ImportedChatMessage>, usize), ApiError> {
    let text = std::str::from_utf8(raw)
        .map_err(|err| ApiError::bad_request(format!("Invalid UTF-8: {err}")))?
        .trim_start_matches('\u{feff}');
    let lines = text.lines().collect::<Vec<_>>();
    if lines.is_empty() {
        return Err(ApiError::bad_request("Empty JSONL file"));
    }

    let mut imported = Vec::new();
    let mut skipped = 0usize;
    for line in lines.into_iter().skip(1) {
        let line = line.trim();
        if line.is_empty() {
            continue;
        }
        let obj: Value = serde_json::from_str(line)
            .map_err(|err| ApiError::bad_request(format!("Invalid JSON on line: {err}")))?;

        if obj
            .get("is_system")
            .and_then(Value::as_bool)
            .unwrap_or(false)
        {
            skipped += 1;
            continue;
        }

        let Some(content) = trim_json_string(obj.get("mes")) else {
            skipped += 1;
            continue;
        };

        let role = if obj.get("is_user").and_then(Value::as_bool).unwrap_or(false) {
            "user"
        } else {
            "assistant"
        }
        .to_string();

        let Some(send_date) = obj.get("send_date").and_then(Value::as_str) else {
            skipped += 1;
            continue;
        };
        let created_at = parse_import_datetime(send_date)?;

        let extra = obj.get("extra").and_then(Value::as_object);
        let thinking = extra
            .and_then(|extra| trim_json_string(extra.get("reasoning")))
            .filter(|value| !value.is_empty());
        let mut metadata = serde_json::Map::new();
        metadata.insert("source".to_string(), json!("sillytavern"));
        if let Some(model) = extra.and_then(|extra| extra.get("model")).cloned()
            && !model.is_null()
        {
            metadata.insert("model".to_string(), model);
        }

        let swipe_id = obj
            .get("swipe_id")
            .and_then(Value::as_u64)
            .and_then(|value| usize::try_from(value).ok())
            .unwrap_or(0);
        let swipe_alternatives = obj
            .get("swipes")
            .and_then(Value::as_array)
            .map(|swipes| {
                swipes
                    .iter()
                    .enumerate()
                    .filter_map(|(idx, value)| {
                        if idx == swipe_id {
                            return None;
                        }
                        trim_json_string(Some(value))
                    })
                    .take(MAX_SWIPE_ALTERNATIVES)
                    .collect::<Vec<_>>()
            })
            .unwrap_or_default();

        imported.push(ImportedChatMessage {
            role,
            content,
            created_at,
            thinking,
            metadata: Value::Object(metadata),
            swipe_alternatives,
        });

        if imported.len() >= MAX_IMPORT_MESSAGES {
            break;
        }
    }

    Ok((imported, skipped))
}

fn parse_lobehub_import(raw: &[u8]) -> Result<(Vec<ImportedChatMessage>, usize), ApiError> {
    let text = std::str::from_utf8(raw)
        .map_err(|err| ApiError::bad_request(format!("Invalid UTF-8: {err}")))?
        .trim_start_matches('\u{feff}');
    let data: Value = serde_json::from_str(text)
        .map_err(|err| ApiError::bad_request(format!("Invalid JSON: {err}")))?;

    let version = data.get("version").cloned().unwrap_or(Value::Null);
    if version.as_str() != Some("2.0") {
        return Err(ApiError::bad_request(format!(
            "Unsupported LobeHub export version: {version:?}. Only v2.0 is supported."
        )));
    }
    let messages = data
        .get("messages")
        .and_then(Value::as_array)
        .ok_or_else(|| ApiError::bad_request("Missing or invalid 'messages' array"))?;

    let mut imported = Vec::new();
    let mut skipped = 0usize;
    for obj in messages {
        let role_str = obj.get("role").and_then(Value::as_str).unwrap_or("");
        if role_str == "system" || role_str == "tool" {
            skipped += 1;
            continue;
        }
        if role_str == "assistant"
            && obj.get("tools").is_some()
            && trim_json_string(obj.get("content")).is_none()
        {
            skipped += 1;
            continue;
        }
        if role_str != "user" && role_str != "assistant" {
            skipped += 1;
            continue;
        }
        let Some(content) = trim_json_string(obj.get("content")) else {
            skipped += 1;
            continue;
        };
        let Some(created_at_str) = obj.get("createdAt").and_then(Value::as_str) else {
            skipped += 1;
            continue;
        };
        let created_at = parse_import_datetime(created_at_str)?;

        let thinking = match obj.get("reasoning") {
            Some(Value::Object(reasoning)) => trim_json_string(reasoning.get("content")),
            Some(Value::String(reasoning)) => {
                let trimmed = reasoning.trim();
                (!trimmed.is_empty()).then(|| trimmed.to_string())
            }
            _ => None,
        };
        let mut metadata = serde_json::Map::new();
        metadata.insert("source".to_string(), json!("lobehub"));
        if let Some(model) = obj.get("model").cloned()
            && !model.is_null()
        {
            metadata.insert("model".to_string(), model);
        }
        if let Some(provider) = obj.get("provider").cloned()
            && !provider.is_null()
        {
            metadata.insert("provider".to_string(), provider);
        }

        imported.push(ImportedChatMessage {
            role: role_str.to_string(),
            content,
            created_at,
            thinking,
            metadata: Value::Object(metadata),
            swipe_alternatives: Vec::new(),
        });

        if imported.len() >= MAX_IMPORT_MESSAGES {
            break;
        }
    }

    Ok((imported, skipped))
}

fn expected_import_extension(import_format: &str) -> Option<&'static str> {
    match import_format {
        "sillytavern" => Some(".jsonl"),
        "lobehub" => Some(".json"),
        _ => None,
    }
}

async fn parse_chat_import_multipart(mut request: Request) -> Result<Multipart, ApiError> {
    DefaultBodyLimit::max(MAX_IMPORT_BODY_LIMIT_BYTES).apply(&mut request);
    Multipart::from_request(request, &())
        .await
        .map_err(|err| ApiError::bad_request(format!("Invalid multipart upload: {err}")))
}

async fn ensure_owned_conversation_for_chat_import(
    pool: &PgPool,
    conversation_id: Uuid,
    user_id: Uuid,
) -> Result<(), ApiError> {
    let row = sqlx::query(CONVERSATION_CHAT_IMPORT_PREFLIGHT_SELECT_SQL)
        .bind(conversation_id)
        .bind(user_id)
        .fetch_one(pool)
        .await
        .map_err(|err| {
            map_chat_import_preflight_error(ConversationChatImportPreflightError::Database(err))
        })?;
    let owned_conversation_exists: bool = row.get("owned_conversation_exists");
    if !owned_conversation_exists {
        return Err(map_chat_import_preflight_error(
            ConversationChatImportPreflightError::ConversationNotFound,
        ));
    }
    Ok(())
}

async fn load_chat_import_upload_after_ownership_check<F, Fut>(
    request: Request,
    verify_ownership: F,
) -> Result<(String, Vec<u8>), ApiError>
where
    F: FnOnce() -> Fut,
    Fut: Future<Output = Result<(), ApiError>>,
{
    verify_ownership().await?;
    let multipart = parse_chat_import_multipart(request).await?;
    read_chat_import_multipart_file(multipart).await
}

async fn read_chat_import_multipart_file(
    mut multipart: Multipart,
) -> Result<(String, Vec<u8>), ApiError> {
    while let Some(mut field) = multipart.next_field().await.map_err(|err| {
        if err.status() == StatusCode::PAYLOAD_TOO_LARGE {
            ApiError::bad_request("File too large. Maximum size is 50 MB")
        } else {
            ApiError::bad_request(format!("Invalid multipart upload: {err}"))
        }
    })? {
        if field.name() != Some("file") {
            continue;
        }

        let filename = field.file_name().unwrap_or("").to_ascii_lowercase();
        let mut raw = Vec::new();
        while let Some(chunk) = field.chunk().await.map_err(|err| {
            if err.status() == StatusCode::PAYLOAD_TOO_LARGE {
                ApiError::bad_request("File too large. Maximum size is 50 MB")
            } else {
                ApiError::bad_request(format!("Invalid multipart upload: {err}"))
            }
        })? {
            if raw.len().saturating_add(chunk.len()) > MAX_IMPORT_SIZE_BYTES {
                return Err(ApiError::bad_request(
                    "File too large. Maximum size is 50 MB",
                ));
            }
            raw.extend_from_slice(&chunk);
        }
        return Ok((filename, raw));
    }

    Err(ApiError::unprocessable("Field required"))
}

fn parse_imported_messages(
    import_format: &str,
    raw: &[u8],
) -> Result<(Vec<ImportedChatMessage>, usize), ApiError> {
    match import_format {
        "sillytavern" => parse_sillytavern_import(raw),
        "lobehub" => parse_lobehub_import(raw),
        _ => Err(ApiError::bad_request("Unsupported import format")),
    }
}

fn map_chat_import_preflight_error(err: ConversationChatImportPreflightError) -> ApiError {
    match err {
        ConversationChatImportPreflightError::ConversationNotFound => {
            ApiError::not_found("Conversation not found")
        }
        ConversationChatImportPreflightError::InvalidFormat(_)
        | ConversationChatImportPreflightError::InvalidFilename { .. }
        | ConversationChatImportPreflightError::FileTooLarge
        | ConversationChatImportPreflightError::InvalidFileSize => {
            ApiError::bad_request(err.public_message())
        }
        ConversationChatImportPreflightError::Database(db_err) => {
            eprintln!("conversation chat import preflight database error: {db_err}");
            ApiError::internal("Failed to preflight conversation chat import")
        }
    }
}

fn import_existing_message_from_pg(row: sqlx::postgres::PgRow) -> ImportExistingMessage {
    ImportExistingMessage {
        id: row.get("id"),
        created_at: row.get("created_at"),
        parent_id: row.get("parent_id"),
        content: row.get("content"),
    }
}

fn import_branch_sibling_from_pg(row: sqlx::postgres::PgRow) -> ImportBranchSibling {
    ImportBranchSibling {
        id: row.get("id"),
        active_message_id: row.get("active_message_id"),
    }
}

fn plan_chat_import_merge(
    existing: &[ImportExistingMessage],
    branch_siblings: &[ImportBranchSibling],
    imported: Vec<ImportedChatMessage>,
) -> ChatImportMergePlan {
    if imported.is_empty() {
        return ChatImportMergePlan::default();
    }

    let existing_fingerprints = existing
        .iter()
        .filter_map(|message| {
            message
                .content
                .as_deref()
                .map(str::trim)
                .filter(|content| !content.is_empty())
                .map(|content| (content.to_string(), message.created_at))
        })
        .collect::<HashSet<_>>();

    let mut unique_imported = Vec::new();
    let mut skipped_count = 0usize;
    for message in imported {
        if existing_fingerprints.contains(&(message.content.trim().to_string(), message.created_at))
        {
            skipped_count += 1;
        } else {
            unique_imported.push(message);
        }
    }

    if unique_imported.is_empty() {
        return ChatImportMergePlan {
            skipped_count,
            ..ChatImportMergePlan::default()
        };
    }

    let mut timestamp_counter = HashMap::<DateTime<Utc>, i64>::new();
    for message in existing {
        timestamp_counter.insert(message.created_at, 1);
    }
    for message in &mut unique_imported {
        let base_ts = message.created_at;
        let offset = timestamp_counter.get(&base_ts).copied().unwrap_or(0);
        if offset > 0 {
            message.created_at = base_ts + Duration::microseconds(offset);
        }
        timestamp_counter.insert(base_ts, offset + 1);
    }

    let mut new_active_messages = Vec::new();
    let mut swipe_extra_messages = Vec::new();
    for message in unique_imported {
        let active_id = Uuid::new_v4();
        new_active_messages.push(ImportPersistMessage {
            id: active_id,
            role: message.role.clone(),
            content: message.content.clone(),
            created_at: message.created_at,
            parent_id: None,
            branch_anchor_id: None,
            thinking: message.thinking.clone(),
            metadata: message.metadata.clone(),
        });

        for alt_content in message.swipe_alternatives {
            swipe_extra_messages.push(ImportPersistMessage {
                id: Uuid::new_v4(),
                role: message.role.clone(),
                content: alt_content,
                created_at: message.created_at,
                parent_id: None,
                branch_anchor_id: Some(active_id),
                thinking: None,
                metadata: message.metadata.clone(),
            });
        }
    }

    let sibling_map = branch_siblings.iter().fold(
        HashMap::<Uuid, Vec<Uuid>>::new(),
        |mut sibling_map, sibling| {
            sibling_map
                .entry(sibling.active_message_id)
                .or_default()
                .push(sibling.id);
            sibling_map
        },
    );
    let mut active_chain = existing
        .iter()
        .map(|message| ActiveChainItem {
            id: message.id,
            created_at: message.created_at,
            parent_id: message.parent_id,
            is_existing: true,
        })
        .chain(new_active_messages.iter().map(|message| ActiveChainItem {
            id: message.id,
            created_at: message.created_at,
            parent_id: message.parent_id,
            is_existing: false,
        }))
        .collect::<Vec<_>>();
    active_chain.sort_by_key(|message| message.created_at);

    let mut existing_parent_updates = Vec::new();
    let mut existing_sibling_parent_updates = Vec::new();
    let mut new_parent_map = HashMap::<Uuid, Option<Uuid>>::new();
    let mut previous_id = None;
    for message in active_chain {
        let next_parent_id = previous_id;
        if message.is_existing {
            if message.parent_id != next_parent_id {
                existing_parent_updates.push((message.id, next_parent_id));
                if let Some(sibling_ids) = sibling_map.get(&message.id) {
                    existing_sibling_parent_updates
                        .extend(sibling_ids.iter().copied().map(|id| (id, next_parent_id)));
                }
            }
        } else {
            new_parent_map.insert(message.id, next_parent_id);
        }
        previous_id = Some(message.id);
    }

    for message in &mut new_active_messages {
        message.parent_id = new_parent_map.get(&message.id).copied().flatten();
    }
    let active_parent_map = new_active_messages
        .iter()
        .map(|message| (message.id, message.parent_id))
        .collect::<HashMap<_, _>>();
    for message in &mut swipe_extra_messages {
        if let Some(active_id) = message.branch_anchor_id {
            message.parent_id = active_parent_map.get(&active_id).copied().flatten();
        }
    }

    new_active_messages.sort_by_key(|message| message.created_at);
    swipe_extra_messages.sort_by_key(|message| message.created_at);

    ChatImportMergePlan {
        new_active_messages,
        swipe_extra_messages,
        existing_parent_updates,
        existing_sibling_parent_updates,
        active_head_id: previous_id,
        skipped_count,
    }
}

fn import_message_parts(message: &ImportPersistMessage) -> Value {
    let mut parts = Vec::new();
    if let Some(thinking) = message
        .thinking
        .as_deref()
        .map(str::trim)
        .filter(|thinking| !thinking.is_empty())
    {
        parts.push(json!({"type": "reasoning", "text": thinking}));
    }
    parts.push(json!({"type": "text", "text": message.content}));
    Value::Array(parts)
}

async fn insert_import_message(
    transaction: &mut sqlx::Transaction<'_, Postgres>,
    conversation_id: Uuid,
    message: &ImportPersistMessage,
) -> Result<(), sqlx::Error> {
    sqlx::query(chat_import_insert_message_query())
        .bind(message.id)
        .bind(conversation_id)
        .bind(message.parent_id)
        .bind(&message.role)
        .bind(import_message_parts(message))
        .bind(&message.metadata)
        .bind(message.created_at)
        .execute(&mut **transaction)
        .await?;
    Ok(())
}

async fn apply_chat_import_merge_plan(
    transaction: &mut sqlx::Transaction<'_, Postgres>,
    conversation_id: Uuid,
    plan: &ChatImportMergePlan,
) -> Result<ChatImportMergeStats, sqlx::Error> {
    for message in &plan.new_active_messages {
        insert_import_message(transaction, conversation_id, message).await?;
    }
    for message in &plan.swipe_extra_messages {
        insert_import_message(transaction, conversation_id, message).await?;
    }
    for (message_id, parent_id) in plan
        .existing_parent_updates
        .iter()
        .chain(plan.existing_sibling_parent_updates.iter())
    {
        sqlx::query(chat_import_update_parent_query())
            .bind(parent_id)
            .bind(message_id)
            .execute(&mut **transaction)
            .await?;
    }
    if let Some(active_head_id) = plan.active_head_id {
        sqlx::query(chat_import_update_head_query())
            .bind(conversation_id)
            .bind(active_head_id)
            .execute(&mut **transaction)
            .await?;
    }

    Ok(ChatImportMergeStats {
        imported_count: plan.new_active_messages.len() + plan.swipe_extra_messages.len(),
        skipped_count: plan.skipped_count,
    })
}

async fn merge_imported_into_conversation(
    pool: &PgPool,
    conversation_id: Uuid,
    user_id: Uuid,
    imported: Vec<ImportedChatMessage>,
) -> Result<ChatImportMergeStats, ApiError> {
    let mut transaction = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to start chat import transaction"))?;
    let conversation_locked = sqlx::query_scalar::<_, Uuid>(owned_conversation_lock_query())
        .bind(conversation_id)
        .bind(user_id)
        .fetch_optional(&mut *transaction)
        .await
        .map_err(|_| ApiError::internal("Failed to lock conversation for chat import"))?
        .is_some();
    if !conversation_locked {
        return Err(ApiError::not_found("Conversation not found"));
    }

    if imported.is_empty() {
        transaction
            .commit()
            .await
            .map_err(|_| ApiError::internal("Failed to commit chat import"))?;
        return Ok(ChatImportMergeStats {
            imported_count: 0,
            skipped_count: 0,
        });
    }

    let existing = sqlx::query(chat_import_existing_active_messages_query())
        .bind(conversation_id)
        .fetch_all(&mut *transaction)
        .await
        .map_err(|_| ApiError::internal("Failed to load existing conversation messages"))?
        .into_iter()
        .map(import_existing_message_from_pg)
        .collect::<Vec<_>>();
    let existing_active_ids = existing
        .iter()
        .map(|message| message.id)
        .collect::<Vec<_>>();
    let branch_siblings = if existing_active_ids.is_empty() {
        Vec::new()
    } else {
        sqlx::query(chat_import_branch_siblings_query())
            .bind(conversation_id)
            .bind(&existing_active_ids)
            .fetch_all(&mut *transaction)
            .await
            .map_err(|_| ApiError::internal("Failed to load conversation regen siblings"))?
            .into_iter()
            .map(import_branch_sibling_from_pg)
            .collect::<Vec<_>>()
    };

    let plan = plan_chat_import_merge(&existing, &branch_siblings, imported);
    let stats = apply_chat_import_merge_plan(&mut transaction, conversation_id, &plan)
        .await
        .map_err(|_| ApiError::internal("Failed to merge chat import into conversation"))?;
    transaction
        .commit()
        .await
        .map_err(|_| ApiError::internal("Failed to commit chat import"))?;
    Ok(stats)
}

fn conversation_row_from_pg(row: sqlx::postgres::PgRow) -> ConversationRow {
    ConversationRow {
        id: row.get("id"),
        created_at: row.get("created_at"),
        updated_at: row.get("updated_at"),
        character_id: row.get("character_id"),
        title: row.get("title"),
        status: row.get("status"),
        user_profile_id: row.get("user_profile_id"),
        user_profile_name: row.get("user_profile_name"),
        last_message_content: row.get("last_message_content"),
        message_count: row.get("message_count"),
        model_preset_id: row.get("model_preset_id"),
        preset_name: row.get("preset_name"),
        provider: row.get("provider"),
        model: row.get("model"),
        temperature: row.get("temperature"),
        top_p: row.get("top_p"),
        top_k: row.get("top_k"),
        presence_penalty: row.get("presence_penalty"),
        frequency_penalty: row.get("frequency_penalty"),
        seed: row.get::<Option<i64>, _>("seed"),
        max_tokens: row.get("max_tokens"),
        reasoning_effort: row.get("reasoning_effort"),
        reasoning_budget: row.get("reasoning_budget"),
        reasoning_enabled: row.get("reasoning_enabled"),
        response_format: row.get("response_format"),
        parallel_tool_calls: row.get("parallel_tool_calls"),
        thinking_mode: row.get("thinking_mode"),
        model_configuration_invalidated_at: row.get("model_configuration_invalidated_at"),
        model_available: row.get("model_available"),
    }
}

fn response_from_conversation_row(row: ConversationRow) -> Result<ConversationResponse, ApiError> {
    let user_profile_name = row
        .user_profile_name
        .filter(|name| !name.is_empty())
        .ok_or_else(|| ApiError::bad_request("Conversation is bound to an invalid user profile"))?;

    Ok(ConversationResponse {
        id: row.id,
        created_at: row.created_at,
        updated_at: row.updated_at,
        character_id: row.character_id,
        title: row.title,
        status: row.status,
        user_profile_id: row.user_profile_id,
        user_profile_name,
        last_message_content: row.last_message_content,
        message_count: row.message_count,
        model_preset_id: row.model_preset_id,
        preset_name: row.preset_name,
        provider: row.provider,
        model: row.model,
        generation_config: GenerationConfigRequest {
            temperature: row.temperature,
            top_p: row.top_p,
            top_k: row.top_k.map(|value| value as u32),
            presence_penalty: row.presence_penalty,
            frequency_penalty: row.frequency_penalty,
            seed: row.seed.map(|value| value as u64),
            max_tokens: row.max_tokens,
            reasoning_effort: row.reasoning_effort,
            reasoning_budget: row.reasoning_budget.map(|value| value as u32),
            reasoning_enabled: row.reasoning_enabled,
            response_format: row.response_format,
            parallel_tool_calls: row.parallel_tool_calls,
            thinking_mode: row.thinking_mode,
        },
        model_configuration_invalidated_at: row.model_configuration_invalidated_at,
        model_available: row.model_available,
    })
}

fn profile_binding_from_pg(row: sqlx::postgres::PgRow) -> UserProfileBinding {
    UserProfileBinding { id: row.get("id") }
}

fn validate_title(title: &str) -> Result<(), ApiError> {
    if title.chars().count() > 200 {
        return Err(ApiError::unprocessable(
            "String should have at most 200 characters",
        ));
    }
    Ok(())
}

fn validate_generation_config(config: &GenerationConfigRequest) -> Result<(), ApiError> {
    if config
        .temperature
        .is_some_and(|value| !(0.0..=2.0).contains(&value))
    {
        return Err(ApiError::bad_request("temperature must be between 0 and 2"));
    }
    if config
        .top_p
        .is_some_and(|value| !(0.0..=1.0).contains(&value))
    {
        return Err(ApiError::bad_request("top_p must be between 0 and 1"));
    }
    if config.max_tokens <= 0 {
        return Err(ApiError::bad_request("max_tokens must be positive"));
    }
    if config.top_k.is_some_and(|value| value == 0) {
        return Err(ApiError::bad_request("top_k must be positive"));
    }
    if !matches!(
        config.thinking_mode.as_str(),
        "auto" | "enabled" | "disabled"
    ) {
        return Err(ApiError::bad_request(
            "thinking_mode must be auto, enabled, or disabled",
        ));
    }
    if matches!(
        (config.reasoning_enabled, config.thinking_mode.as_str()),
        (Some(true), "disabled") | (Some(false), "enabled")
    ) {
        return Err(ApiError::bad_request(
            "reasoning_enabled conflicts with thinking_mode",
        ));
    }
    if (config.thinking_mode == "disabled" || config.reasoning_enabled == Some(false))
        && config.reasoning_budget.is_some_and(|budget| budget > 0)
    {
        return Err(ApiError::bad_request(
            "reasoning_budget cannot be positive when thinking is disabled",
        ));
    }
    Ok(())
}

async fn validate_generation_config_for_preset(
    pool: &PgPool,
    preset_id: Uuid,
    config: &GenerationConfigRequest,
) -> Result<(), ApiError> {
    let row = sqlx::query(
        "SELECT max_output_tokens, capabilities FROM model_presets \
         WHERE id = $1 AND user_id IS NULL AND preset_type = 'text' \
           AND is_enabled = TRUE AND is_valid = TRUE \
           AND (provider_config_id IS NULL OR EXISTS (SELECT 1 FROM model_provider_configs provider_config WHERE provider_config.id = model_presets.provider_config_id AND provider_config.is_enabled = TRUE AND provider_config.is_valid = TRUE)) \
           AND (catalog_provider_id IS NULL OR EXISTS ( \
             SELECT 1 FROM model_catalog_models catalog \
             WHERE catalog.provider_id = model_presets.catalog_provider_id \
               AND catalog.model_id = model_presets.catalog_model_id AND catalog.available = TRUE \
           )) LIMIT 1",
    )
    .bind(preset_id)
    .fetch_optional(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to validate conversation model"))?
    .ok_or_else(|| ApiError::bad_request("Selected model is unavailable"))?;
    let max_output_tokens: i32 = row.get("max_output_tokens");
    if config.max_tokens > max_output_tokens {
        return Err(ApiError::bad_request(format!(
            "max_tokens exceeds model output limit of {max_output_tokens}"
        )));
    }
    let capabilities: Value = row.get("capabilities");
    let capability = |key: &str| {
        capabilities
            .get(key)
            .and_then(Value::as_bool)
            .unwrap_or(false)
    };
    if config.temperature.is_some() && !capability("temperature") {
        return Err(ApiError::bad_request(
            "Selected model does not support temperature overrides",
        ));
    }
    if config.top_p.is_some() && !capability("top_p") {
        return Err(ApiError::bad_request(
            "Selected model does not support top_p overrides",
        ));
    }
    if config.top_k.is_some() && !capability("top_k") {
        return Err(ApiError::bad_request(
            "Selected model does not support top_k overrides",
        ));
    }
    if config.reasoning_budget.is_some() && !capability("reasoning") {
        return Err(ApiError::bad_request(
            "Selected model does not support reasoning budget overrides",
        ));
    }
    if config.reasoning_enabled.is_some() && !capability("reasoning") {
        return Err(ApiError::bad_request(
            "Selected model does not support reasoning toggles",
        ));
    }
    if config.response_format.is_some() && !capability("structured_output") {
        return Err(ApiError::bad_request(
            "Selected model does not support structured response formats",
        ));
    }
    if config.parallel_tool_calls.is_some() && !capability("tool_call") {
        return Err(ApiError::bad_request(
            "Selected model does not support tool calls",
        ));
    }
    if let Some(effort) = config.reasoning_effort.as_deref() {
        if !capability("reasoning") {
            return Err(ApiError::bad_request(
                "Selected model does not support reasoning effort",
            ));
        }
        if capabilities
            .get("reasoning_efforts")
            .and_then(Value::as_array)
            .is_some_and(|values| {
                !values.is_empty() && !values.iter().any(|value| value.as_str() == Some(effort))
            })
        {
            return Err(ApiError::bad_request(
                "reasoning_effort is not supported by the selected model",
            ));
        }
    }
    if config.thinking_mode != "auto" && !capability("thinking") {
        return Err(ApiError::bad_request(
            "Selected model does not support thinking mode overrides",
        ));
    }
    Ok(())
}

fn validate_status(status: &str) -> Result<(), ApiError> {
    if matches!(status, "active" | "archived") {
        Ok(())
    } else {
        Err(ApiError::unprocessable(
            "String should match pattern '^(active|archived)$'",
        ))
    }
}

fn conversation_create_fields(body: &ConversationCreateRequest) -> Vec<String> {
    let mut fields = vec!["character_id".to_string()];
    if !matches!(body.title, NullablePatchField::Missing) {
        fields.push("title".to_string());
    }
    if !matches!(body.user_profile_id, NullablePatchField::Missing) {
        fields.push("user_profile_id".to_string());
    }
    fields
}

fn conversation_update_fields(body: &ConversationUpdateRequest) -> Vec<String> {
    let mut fields = Vec::new();
    if !matches!(body.title, NullablePatchField::Missing) {
        fields.push("title".to_string());
    }
    if !matches!(body.status, NullablePatchField::Missing) {
        fields.push("status".to_string());
    }
    if !matches!(body.user_profile_id, NullablePatchField::Missing) {
        fields.push("user_profile_id".to_string());
    }
    fields
}

fn nullable_string_value(field: &NullablePatchField<String>) -> Option<String> {
    match field {
        NullablePatchField::Missing | NullablePatchField::Null => None,
        NullablePatchField::Value(value) => Some(value.clone()),
    }
}

fn nullable_uuid_value(field: &NullablePatchField<Uuid>) -> Option<Uuid> {
    match field {
        NullablePatchField::Missing | NullablePatchField::Null => None,
        NullablePatchField::Value(value) => Some(*value),
    }
}

async fn resolve_user_profile_for_conversation(
    pool: &PgPool,
    user_id: Uuid,
    requested_profile_id: Option<Uuid>,
) -> Result<UserProfileBinding, ApiError> {
    let row = if let Some(profile_id) = requested_profile_id {
        sqlx::query("SELECT id FROM user_profiles WHERE id = $1 AND user_id = $2 LIMIT 1")
            .bind(profile_id)
            .bind(user_id)
            .fetch_optional(pool)
            .await
            .map_err(|_| ApiError::internal("Failed to resolve user profile"))?
            .ok_or_else(|| ApiError::bad_request("Invalid user_profile_id"))?
    } else {
        sqlx::query(
            "SELECT id FROM user_profiles WHERE user_id = $1 \
             ORDER BY is_default DESC, created_at ASC LIMIT 1",
        )
        .bind(user_id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to resolve user profile"))?
        .ok_or_else(|| ApiError::bad_request("At least one user profile is required"))?
    };
    Ok(profile_binding_from_pg(row))
}

#[utoipa::path(
    get,
    path = "/api/v1/conversations",
    tag = "conversations",
    params(ConversationsQuery),
    responses(
        (status = 200, description = "Page of conversations ordered by updated_at desc", body = ConversationPageResponse),
        (status = 400, description = "Invalid cursor or limit", body = ErrorBody),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn list_conversations(
    Query(query): Query<ConversationsQuery>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<ConversationPageResponse>, ApiError> {
    let pool = db_pool(&state)?;
    let status_filter = query.status_filter.unwrap_or_else(|| "active".to_string());
    let limit = page_size(query.limit)?;
    let cursor = decode_cursor(query.cursor.as_deref())?;

    let mut builder: QueryBuilder<'_, Postgres> =
        QueryBuilder::new(list_conversations_base_query());
    builder.push_bind(user.id);
    if let Some(character_id) = query.character_id {
        builder
            .push(" AND c.character_id = ")
            .push_bind(character_id);
    }
    if matches!(status_filter.as_str(), "active" | "archived") {
        builder.push(" AND c.status = ").push_bind(status_filter);
    }
    if let Some(cursor) = cursor {
        builder
            .push(" AND (c.updated_at, c.id) < (")
            .push_bind(cursor.timestamp)
            .push(", ")
            .push_bind(cursor.id)
            .push(")");
    }
    builder
        .push(" ORDER BY c.updated_at DESC, c.id DESC LIMIT ")
        .push_bind(i64::from(limit) + 1);

    let rows = builder
        .build()
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to list conversations"))?;

    let mut rows = rows
        .into_iter()
        .map(conversation_row_from_pg)
        .collect::<Vec<_>>();
    let has_more = rows.len() > limit as usize;
    if has_more {
        rows.truncate(limit as usize);
    }
    let next_cursor = if has_more {
        rows.last()
            .map(|row| {
                encode_cursor(&TimestampCursor {
                    timestamp: row.updated_at,
                    id: row.id,
                })
            })
            .transpose()?
    } else {
        None
    };
    let items = rows
        .into_iter()
        .map(response_from_conversation_row)
        .collect::<Result<Vec<_>, _>>()?;

    Ok(Json(ConversationPageResponse {
        items,
        next_cursor,
        has_more,
    }))
}

#[utoipa::path(
    get,
    path = "/api/v1/conversations/{conversation_id}",
    tag = "conversations",
    params(("conversation_id" = Uuid, Path, description = "Conversation id")),
    responses(
        (status = 200, description = "Conversation detail", body = ConversationResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Conversation not found", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn get_conversation(
    Path(conversation_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<ConversationResponse>, ApiError> {
    let pool = db_pool(&state)?;
    let detail_query = conversation_detail_query();
    let row = sqlx::query(&detail_query)
        .bind(conversation_id)
        .bind(user.id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load conversation"))?
        .ok_or_else(|| ApiError::not_found("Conversation not found"))?;

    response_from_conversation_row(conversation_row_from_pg(row)).map(Json)
}

#[utoipa::path(
    post,
    path = "/api/v1/conversations",
    tag = "conversations",
    params(
        ("Idempotency-Key" = String, Header, description = "Idempotency key scoped to conversation.create; replays return the stored response for 24h"),
    ),
    request_body = ConversationCreateRequest,
    responses(
        (status = 200, description = "An active conversation for this (character, user profile) already exists; the existing conversation is returned instead of creating a new one", body = ConversationResponse),
        (status = 201, description = "Conversation created", body = ConversationResponse),
        (status = 400, description = "Missing or invalid Idempotency-Key", body = ErrorBody),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Character not found", body = ErrorBody),
        (status = 409, description = "Idempotency-Key replay conflict", body = ErrorBody),
        (status = 422, description = "Validation failed", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn create_conversation(
    State(state): State<AppState>,
    user: AuthUser,
    headers: HeaderMap,
    Json(body): Json<ConversationCreateRequest>,
) -> Result<Response, ApiError> {
    if let NullablePatchField::Value(title) = &body.title {
        validate_title(title)?;
    }
    preflight_conversation_create(&ConversationCreatePreflightRequest {
        user_id: user.id,
        create_fields: conversation_create_fields(&body),
    })
    .map_err(|err| ApiError::unprocessable(err.public_message()))?;

    let pool = db_pool(&state)?;
    let idempotency_key = required_key(&headers)?;
    let request_hash = request_hash(&body)?;
    let profile = resolve_user_profile_for_conversation(
        pool,
        user.id,
        nullable_uuid_value(&body.user_profile_id),
    )
    .await?;
    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to create conversation"))?;
    match claim_idempotency(
        &mut tx,
        user.id,
        "conversation.create",
        &idempotency_key,
        &request_hash,
    )
    .await?
    {
        IdempotencyClaim::New => {}
        IdempotencyClaim::Replay { status, body } => {
            tx.commit().await?;
            return Ok((status, Json(body)).into_response());
        }
    }
    // Idempotent create: one active conversation per (user, character, profile).
    // If one already exists, return it as-is (the requested title is ignored).
    if let Some(existing_id) = sqlx::query_scalar::<_, Uuid>(active_conversation_lookup_query())
        .bind(user.id)
        .bind(body.character_id)
        .bind(profile.id)
        .fetch_optional(&mut *tx)
        .await
        .map_err(|_| ApiError::internal("Failed to create conversation"))?
    {
        let detail_query = conversation_detail_query();
        let existing_row = sqlx::query(&detail_query)
            .bind(existing_id)
            .bind(user.id)
            .fetch_one(&mut *tx)
            .await
            .map_err(|_| ApiError::internal("Failed to load existing conversation"))?;
        let response = response_from_conversation_row(conversation_row_from_pg(existing_row))?;
        complete_idempotency(
            &mut tx,
            user.id,
            "conversation.create",
            &idempotency_key,
            StatusCode::OK,
            &response,
        )
        .await?;
        tx.commit()
            .await
            .map_err(|_| ApiError::internal("Failed to create conversation"))?;
        return Ok((StatusCode::OK, Json(response)).into_response());
    }
    let row = sqlx::query(create_conversation_query())
        .bind(Uuid::new_v4())
        .bind(user.id)
        .bind(body.character_id)
        .bind(nullable_string_value(&body.title))
        .bind(profile.id)
        .fetch_optional(&mut *tx)
        .await
        .map_err(|_| ApiError::internal("Failed to create conversation"))?
        .ok_or_else(|| ApiError::not_found("Character not found"))?;
    if let Some(preset_id) = row.get::<Option<Uuid>, _>("model_preset_id") {
        validate_generation_config_for_preset(
            pool,
            preset_id,
            &GenerationConfigRequest {
                temperature: row.get("temperature"),
                top_p: row.get("top_p"),
                top_k: row.get::<Option<i32>, _>("top_k").map(|value| value as u32),
                presence_penalty: row.get("presence_penalty"),
                frequency_penalty: row.get("frequency_penalty"),
                seed: row.get::<Option<i64>, _>("seed").map(|value| value as u64),
                max_tokens: row.get("max_tokens"),
                reasoning_effort: row.get("reasoning_effort"),
                reasoning_budget: row
                    .get::<Option<i32>, _>("reasoning_budget")
                    .map(|value| value as u32),
                reasoning_enabled: row.get("reasoning_enabled"),
                response_format: row.get("response_format"),
                parallel_tool_calls: row.get("parallel_tool_calls"),
                thinking_mode: row.get("thinking_mode"),
            },
        )
        .await?;
    }
    let response = response_from_conversation_row(conversation_row_from_pg(row))?;
    complete_idempotency(
        &mut tx,
        user.id,
        "conversation.create",
        &idempotency_key,
        StatusCode::CREATED,
        &response,
    )
    .await?;
    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to create conversation"))?;

    Ok((StatusCode::CREATED, Json(response)).into_response())
}

#[utoipa::path(
    patch,
    path = "/api/v1/conversations/{conversation_id}",
    tag = "conversations",
    params(("conversation_id" = Uuid, Path, description = "Conversation id")),
    request_body = ConversationUpdateRequest,
    responses(
        (status = 200, description = "Conversation updated", body = ConversationResponse),
        (status = 400, description = "Invalid field combination (e.g. null user_profile_id)", body = ErrorBody),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Conversation not found", body = ErrorBody),
        (status = 409, description = "Conversation model is not configured", body = ErrorBody),
        (status = 422, description = "Validation failed", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn update_conversation(
    Path(conversation_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<ConversationUpdateRequest>,
) -> Result<Json<ConversationResponse>, ApiError> {
    if let NullablePatchField::Value(title) = &body.title {
        validate_title(title)?;
    }
    if let NullablePatchField::Value(status) = &body.status {
        validate_status(status)?;
    }
    if matches!(body.status, NullablePatchField::Null) {
        return Err(ApiError::bad_request("status cannot be null"));
    }
    if matches!(body.user_profile_id, NullablePatchField::Null) {
        return Err(ApiError::bad_request("user_profile_id cannot be null"));
    }
    if matches!(body.model_preset_id, NullablePatchField::Null) {
        return Err(ApiError::bad_request("model_preset_id cannot be null"));
    }
    if matches!(body.model_preset_id, NullablePatchField::Value(_))
        && body.generation_config.is_none()
    {
        return Err(ApiError::bad_request(
            "generation_config is required when changing the conversation model",
        ));
    }
    if let Some(config) = &body.generation_config {
        validate_generation_config(config)?;
    }

    let pool = db_pool(&state)?;
    let update_fields = conversation_update_fields(&body);
    preflight_conversation_update(
        pool,
        &ConversationUpdatePreflightRequest {
            user_id: user.id,
            conversation_id,
            update_fields,
        },
    )
    .await
    .map_err(|err| match err {
        ConversationUpdatePreflightError::NotFound => ApiError::not_found("Conversation not found"),
        ConversationUpdatePreflightError::InvalidField(_) => {
            ApiError::unprocessable(err.public_message())
        }
        ConversationUpdatePreflightError::Database(_) => {
            ApiError::internal("Failed to preflight conversation update")
        }
    })?;

    let next_profile_id = match body.user_profile_id {
        NullablePatchField::Value(profile_id) => Some(
            resolve_user_profile_for_conversation(pool, user.id, Some(profile_id))
                .await?
                .id,
        ),
        NullablePatchField::Missing => None,
        NullablePatchField::Null => unreachable!("null user_profile_id rejected before DB"),
    };
    let next_model_preset_id = match body.model_preset_id {
        NullablePatchField::Value(preset_id) => Some(preset_id),
        NullablePatchField::Missing => None,
        NullablePatchField::Null => unreachable!("null model_preset_id rejected before DB"),
    };
    if let Some(config) = &body.generation_config {
        let validation_preset_id = match next_model_preset_id {
            Some(preset_id) => preset_id,
            None => sqlx::query_scalar::<_, Option<Uuid>>(
                "SELECT model_preset_id FROM conversations WHERE id = $1 AND user_id = $2",
            )
            .bind(conversation_id)
            .bind(user.id)
            .fetch_one(pool)
            .await
            .map_err(|_| ApiError::internal("Failed to load conversation model"))?
            .ok_or_else(|| ApiError::conflict("Conversation model is not configured"))?,
        };
        validate_generation_config_for_preset(pool, validation_preset_id, config).await?;
    }

    if matches!(
        (
            &body.title,
            &body.status,
            next_profile_id,
            next_model_preset_id,
            &body.generation_config
        ),
        (
            NullablePatchField::Missing,
            NullablePatchField::Missing,
            None,
            None,
            None,
        )
    ) {
        let detail_query = conversation_detail_query();
        let row = sqlx::query(&detail_query)
            .bind(conversation_id)
            .bind(user.id)
            .fetch_optional(pool)
            .await
            .map_err(|_| ApiError::internal("Failed to load conversation"))?
            .ok_or_else(|| ApiError::not_found("Conversation not found"))?;
        return response_from_conversation_row(conversation_row_from_pg(row)).map(Json);
    }

    let mut builder: QueryBuilder<'_, Postgres> =
        QueryBuilder::new("WITH updated AS ( UPDATE conversations SET ");
    let mut separated = builder.separated(", ");
    match &body.title {
        NullablePatchField::Missing => {}
        NullablePatchField::Null => {
            separated.push("title = NULL");
        }
        NullablePatchField::Value(title) => {
            separated.push("title = ").push_bind_unseparated(title);
        }
    }
    match &body.status {
        NullablePatchField::Missing => {}
        NullablePatchField::Null => {
            separated.push("status = NULL");
        }
        NullablePatchField::Value(status) => {
            separated.push("status = ").push_bind_unseparated(status);
        }
    }
    if let Some(profile_id) = next_profile_id {
        separated
            .push("user_profile_id = ")
            .push_bind_unseparated(profile_id);
    }
    if let Some(preset_id) = next_model_preset_id {
        separated
            .push("model_preset_id = ")
            .push_bind_unseparated(preset_id);
        separated.push("model_configuration_invalidated_at = NULL");
    }
    if let Some(config) = &body.generation_config {
        separated
            .push("temperature = ")
            .push_bind_unseparated(config.temperature);
        separated
            .push("top_p = ")
            .push_bind_unseparated(config.top_p);
        separated
            .push("top_k = ")
            .push_bind_unseparated(config.top_k.map(|value| value as i32));
        separated
            .push("presence_penalty = ")
            .push_bind_unseparated(config.presence_penalty);
        separated
            .push("frequency_penalty = ")
            .push_bind_unseparated(config.frequency_penalty);
        separated
            .push("seed = ")
            .push_bind_unseparated(config.seed.map(|value| value as i64));
        separated
            .push("max_tokens = ")
            .push_bind_unseparated(config.max_tokens);
        separated
            .push("reasoning_effort = ")
            .push_bind_unseparated(&config.reasoning_effort);
        separated
            .push("reasoning_budget = ")
            .push_bind_unseparated(config.reasoning_budget.map(|value| value as i32));
        separated
            .push("reasoning_enabled = ")
            .push_bind_unseparated(config.reasoning_enabled);
        separated
            .push("response_format = ")
            .push_bind_unseparated(&config.response_format);
        separated
            .push("parallel_tool_calls = ")
            .push_bind_unseparated(config.parallel_tool_calls);
        separated
            .push("thinking_mode = ")
            .push_bind_unseparated(&config.thinking_mode);
    }
    separated.push("updated_at = NOW()");
    builder
        .push(" WHERE id = ")
        .push_bind(conversation_id)
        .push(" AND user_id = ")
        .push_bind(user.id)
        .push(update_conversation_returning_select_suffix());

    let row = builder
        .build()
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to update conversation"))?
        .ok_or_else(|| ApiError::not_found("Conversation not found"))?;

    response_from_conversation_row(conversation_row_from_pg(row)).map(Json)
}

async fn load_conversation_delete_inventory(
    pool: &PgPool,
    conversation_id: Uuid,
    user_id: Uuid,
) -> Result<(Uuid, Uuid, Vec<Uuid>), ApiError> {
    let rows = sqlx::query(conversation_delete_inventory_query())
        .bind(conversation_id)
        .bind(user_id)
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load conversation delete inventory"))?;

    let first = rows
        .first()
        .ok_or_else(|| ApiError::not_found("Conversation not found"))?;
    let character_id: Uuid = first.get("character_id");
    let user_profile_id: Uuid = first.get("user_profile_id");
    let message_ids = rows
        .into_iter()
        .filter_map(|row| row.get::<Option<Uuid>, _>("message_id"))
        .collect::<Vec<_>>();

    Ok((character_id, user_profile_id, message_ids))
}

#[utoipa::path(
    delete,
    path = "/api/v1/conversations/{conversation_id}",
    tag = "conversations",
    params(("conversation_id" = Uuid, Path, description = "Conversation id")),
    responses(
        (status = 204, description = "Conversation deleted along with its messages and memory document; when this was the last active conversation for the (character, user profile) pair, the profile's relationship mental model is also removed from the memory bank (best-effort)"),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Conversation not found", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn delete_conversation(
    Path(conversation_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<StatusCode, ApiError> {
    let pool = db_pool(&state)?;
    preflight_conversation_delete(
        pool,
        &ConversationDeletePreflightRequest {
            user_id: user.id,
            conversation_id,
        },
    )
    .await
    .map_err(|err| match err {
        ConversationDeletePreflightError::NotFound => ApiError::not_found("Conversation not found"),
        ConversationDeletePreflightError::Database(_) => {
            ApiError::internal("Failed to preflight conversation delete")
        }
    })?;

    let (character_id, user_profile_id, _) =
        load_conversation_delete_inventory(pool, conversation_id, user.id).await?;
    delete_hindsight_conversation_document(&state, user.id, character_id, conversation_id).await?;
    let deleted = sqlx::query(delete_conversation_query())
        .bind(conversation_id)
        .bind(user.id)
        .execute(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to delete conversation"))?
        .rows_affected();

    if deleted == 0 {
        return Err(ApiError::not_found("Conversation not found"));
    }

    // When this was the last active conversation for the (character, profile)
    // pair, the companion should forget the relationship itself: drop the
    // `relationship-{profile}` mental model in Hindsight. This cleanup is
    // best-effort — failures are logged but never block the delete.
    let remaining_active =
        sqlx::query_scalar::<_, i64>(active_conversation_count_for_profile_query())
            .bind(user.id)
            .bind(character_id)
            .bind(user_profile_id)
            .fetch_one(pool)
            .await
            .map_err(|_| ApiError::internal("Failed to count remaining active conversations"))?;
    if remaining_active == 0
        && let Err(error) =
            delete_relationship_mental_model(&state, user.id, character_id, user_profile_id).await
    {
        eprintln!(
            "Failed to delete relationship mental model relationship-{user_profile_id} \
             for character {character_id}: {error}"
        );
    }

    Ok(StatusCode::NO_CONTENT)
}

fn stream_context_from_pg(row: sqlx::postgres::PgRow) -> ConversationStreamContext {
    ConversationStreamContext {
        id: row.get("id"),
        character_id: row.get("character_id"),
        character_name: row.get("character_name"),
        user_profile_id: row.get("user_profile_id"),
        user_profile_name: row.get("user_profile_name"),
        memory_enabled: row.get("memory_enabled"),
        model_preset_id: row.get("model_preset_id"),
        generation_temperature: row.get("generation_temperature"),
        generation_top_p: row.get("generation_top_p"),
        generation_top_k: row.get("generation_top_k"),
        generation_presence_penalty: row.get("generation_presence_penalty"),
        generation_frequency_penalty: row.get("generation_frequency_penalty"),
        generation_seed: row.get("generation_seed"),
        generation_max_tokens: row.get("generation_max_tokens"),
        reasoning_effort: row.get("reasoning_effort"),
        generation_reasoning_budget: row.get("generation_reasoning_budget"),
        generation_reasoning_enabled: row.get("generation_reasoning_enabled"),
        generation_response_format: row.get("generation_response_format"),
        generation_parallel_tool_calls: row.get("generation_parallel_tool_calls"),
        thinking_mode: row.get("thinking_mode"),
        user_timezone: row.get("user_timezone"),
        chat_scheme_id: row.get("chat_scheme_id"),
        prompt_template_id: row.get("prompt_template_id"),
    }
}

async fn load_conversation_stream_context(
    pool: &PgPool,
    conversation_id: Uuid,
    user_id: Uuid,
) -> Result<ConversationStreamContext, ApiError> {
    sqlx::query(conversation_stream_context_query())
        .bind(conversation_id)
        .bind(user_id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load conversation"))?
        .map(stream_context_from_pg)
        .ok_or_else(|| ApiError::not_found("Conversation not found"))
}

async fn load_prompt_history(
    pool: &PgPool,
    conversation_id: Uuid,
) -> Result<Vec<MessagePromptRow>, ApiError> {
    let rows = sqlx::query(message_history_prompt_rows_query())
        .bind(conversation_id)
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load conversation messages"))?;
    Ok(rows
        .into_iter()
        .map(|row| MessagePromptRow {
            role: row.get("role"),
            content: row.get("content"),
        })
        .collect())
}

async fn count_message_media(pool: &PgPool, message_id: Uuid) -> Result<i64, ApiError> {
    sqlx::query_scalar("SELECT COUNT(*)::BIGINT FROM chat_message_assets WHERE message_id = $1")
        .bind(message_id)
        .fetch_one(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load message media count"))
}

fn compose_chat_generation_prompt(
    history: &[MessagePromptRow],
    recall_context: Option<&str>,
    latest_user_sent_media: bool,
    template: Option<&ChatTemplateSections>,
    calendar_reminder: Option<&str>,
) -> ChatGenerationPrompt {
    // With no resolved template the hardcoded preamble is kept verbatim so
    // unbound users see zero behavior change.
    let mut system = template
        .filter(|template| !template.system.is_empty())
        .map(|template| template.system.join("\n\n"))
        .unwrap_or_else(|| {
            [
                "Continue the conversation as the assistant.",
                "Preserve the established tone and respond to the latest user turn.",
            ]
            .join("\n")
        });
    if let Some(reminder) = calendar_reminder
        .map(str::trim)
        .filter(|value| !value.is_empty())
    {
        system.push_str("\n\n");
        system.push_str(reminder);
    }
    let mut messages = Vec::new();
    if let Some(recall_context) = recall_context
        .map(str::trim)
        .filter(|value| !value.is_empty())
    {
        messages.push("[Related Memories]".to_string());
        messages.push(recall_context.to_string());
        messages.push(String::new());
    }
    messages.push("[Conversation]".to_string());
    for message in history {
        let content = message.content.trim();
        if content.is_empty() {
            continue;
        }
        messages.push(format!("[{}] {}", message.role, content));
    }
    if latest_user_sent_media {
        messages.push("[latest_user_input] User sent media or a sticker attachment.".to_string());
    }
    // Non-system template blocks (e.g. a `user` block carrying
    // {{chat.current_input}}) are appended after the conversation as sections
    // headed by their role, preserving template order. The provider gateway
    // consumes a single flattened prompt string, so role blocks cannot become
    // separate chat messages here.
    if let Some(template) = template {
        for (role, content) in &template.role_blocks {
            messages.push(String::new());
            messages.push(format!("[{role}]"));
            messages.push(content.clone());
        }
    }

    let messages = messages.join("\n").trim().to_string();
    let rendered = format!("{system}\n\n{messages}");
    let system_tokens = system.split_whitespace().count();
    let messages_tokens = messages.split_whitespace().count();
    ChatGenerationPrompt {
        rendered,
        context_usage: PromptContextUsage {
            system_tokens,
            tools_tokens: 0,
            messages_tokens,
            total_prompt_tokens: system_tokens + messages_tokens,
            estimation_mode: "rust_prompt_whitespace_estimate",
        },
    }
}

/// Rendered prompt-template blocks split for single-string composition:
/// `system` holds the rendered system-role blocks in `order_no` order;
/// `role_blocks` holds the remaining blocks as `(role, content)` pairs.
#[derive(Debug, Clone, PartialEq, Eq)]
struct ChatTemplateSections {
    system: Vec<String>,
    role_blocks: Vec<(String, String)>,
}

fn chat_template_sections_from_rendered(
    rendered_blocks: Vec<RenderPreviewBlock>,
) -> ChatTemplateSections {
    let mut system = Vec::new();
    let mut role_blocks = Vec::new();
    for block in rendered_blocks {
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
    ChatTemplateSections {
        system,
        role_blocks,
    }
}

/// Seeds every catalog variable declared for the `chat` scope with an empty
/// value so known-but-unsupplied variables (e.g. `memory.structured_hits`,
/// which the Rust chat path cannot load yet) render as empty strings instead
/// of leaking raw `{{...}}` placeholders into the prompt. Unknown variables
/// still pass through untouched, matching preview semantics.
fn seed_chat_scope_variables() -> HashMap<String, HashMap<String, String>> {
    let mut context: HashMap<String, HashMap<String, String>> = HashMap::new();
    for namespace in prompt_variable_catalog_contracts().namespaces {
        let values = context.entry(namespace.namespace).or_default();
        for variable in namespace.variables {
            if variable.scopes.iter().any(|scope| scope == "chat") {
                values.entry(variable.key).or_default();
            }
        }
    }
    context
}

/// Pure part of the runtime variable context: merges the preloaded
/// `system`/`user` namespaces with the runtime-supplied chat and memory
/// variables. `chat.recent_messages` is built from the already-loaded history
/// (whose tail is the current user message), honoring the template's
/// `count` parameter; `memory.chat_hits` carries the recall result.
#[allow(clippy::too_many_arguments)]
fn chat_template_variable_context(
    character_name: &str,
    system: HashMap<String, String>,
    user: HashMap<String, String>,
    blocks: &[RenderPreviewInputBlock],
    history: &[MessagePromptRow],
    current_input: &str,
    recall_context: Option<&str>,
    calendar: Option<&CalendarPromptContext>,
) -> HashMap<String, HashMap<String, String>> {
    let mut context = seed_chat_scope_variables();
    let system_values = context.entry("system".to_string()).or_default();
    system_values.extend(system);
    system_values.insert("character_name".to_string(), character_name.to_string());
    context.entry("user".to_string()).or_default().extend(user);

    let chat_values = context.entry("chat".to_string()).or_default();
    chat_values.insert("current_input".to_string(), current_input.to_string());
    let count = chat_recent_messages_count(blocks);
    let recent: Vec<String> = history
        .iter()
        .filter_map(|message| {
            let content = message.content.trim();
            (!content.is_empty()).then(|| format!("[{}] {}", message.role, content))
        })
        .collect();
    let start = recent.len().saturating_sub(count);
    chat_values.insert("recent_messages".to_string(), recent[start..].join("\n"));

    if let Some(recall_context) = recall_context
        .map(str::trim)
        .filter(|value| !value.is_empty())
    {
        context
            .entry("memory".to_string())
            .or_default()
            .insert("chat_hits".to_string(), recall_context.to_string());
    }
    if let Some(calendar) = calendar {
        context
            .entry("calendar".to_string())
            .or_default()
            .extend(calendar.to_variable_map());
    }
    context
}

#[allow(clippy::too_many_arguments)]
async fn build_chat_template_context(
    pool: &PgPool,
    user_id: Uuid,
    context: &ConversationStreamContext,
    system: HashMap<String, String>,
    blocks: &[RenderPreviewInputBlock],
    history: &[MessagePromptRow],
    parent_message: &ChatGenerationMessage,
    recall_context: Option<&str>,
    calendar: &CalendarPromptContext,
) -> Result<HashMap<String, HashMap<String, String>>, ApiError> {
    // `user.*` must follow the identity bound to the conversation, not the
    // account default profile.
    let user = load_profile_user_context(pool, user_id, context.user_profile_id).await?;
    let current_input = parent_message.content.as_deref().unwrap_or("").trim();
    Ok(chat_template_variable_context(
        &context.character_name,
        system,
        user,
        blocks,
        history,
        current_input,
        recall_context,
        Some(calendar),
    ))
}

/// Resolves the chat-scope template for a run. Precedence:
/// `character.chat_scheme_id` → its scheme's template, then the legacy
/// `character.prompt_template_id`, then the user's default chat scheme, then
/// the user's default chat template. The outer `prompt_templates` filter
/// enforces ownership and `scope = 'chat'` for every candidate; when nothing
/// resolves, the caller keeps the hardcoded prompt preamble.
fn chat_prompt_template_resolution_query() -> &'static str {
    "SELECT t.id FROM prompt_templates t \
     WHERE t.user_id = $2 AND t.scope = 'chat' AND t.id = COALESCE( \
       (SELECT s.template_id FROM prompt_schemes s \
         WHERE s.id = $1 AND s.user_id = $2 AND s.scope = 'chat'), \
       $3, \
       (SELECT d.template_id FROM prompt_schemes d \
         WHERE d.user_id = $2 AND d.scope = 'chat' AND d.is_default LIMIT 1), \
       (SELECT dt.id FROM prompt_templates dt \
         WHERE dt.user_id = $2 AND dt.scope = 'chat' AND dt.is_default LIMIT 1)) \
     LIMIT 1"
}

async fn resolve_chat_prompt_template_id(
    pool: &PgPool,
    user_id: Uuid,
    context: &ConversationStreamContext,
) -> Result<Option<Uuid>, ApiError> {
    sqlx::query_scalar(chat_prompt_template_resolution_query())
        .bind(context.chat_scheme_id)
        .bind(user_id)
        .bind(context.prompt_template_id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to resolve chat prompt template"))
}

async fn load_chat_template_blocks(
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
    .map_err(|_| ApiError::internal("Failed to load chat prompt blocks"))?;
    Ok(rows
        .into_iter()
        .map(render_preview_input_block_from_pg)
        .collect())
}

async fn build_chat_generation_prompt(
    pool: &PgPool,
    user_id: Uuid,
    context: &ConversationStreamContext,
    parent_message: &ChatGenerationMessage,
    recall_context: Option<&str>,
) -> Result<ChatGenerationPrompt, ApiError> {
    let history = load_prompt_history(pool, context.id).await?;
    let parent_content = parent_message.content.as_deref().unwrap_or("").trim();
    let latest_user_sent_media =
        parent_content.is_empty() && count_message_media(pool, parent_message.id).await? > 0;

    let system_context = build_preview_system_context(pool, &context.user_timezone)
        .await
        .unwrap_or_default();
    let calendar_context = match parse_local_date_from_system(&system_context) {
        Some(local_date) => {
            load_calendar_prompt_context(pool, user_id, context.character_id, local_date).await
        }
        None => CalendarPromptContext::default(),
    };

    let (template, template_references_calendar) =
        match resolve_chat_prompt_template_id(pool, user_id, context).await? {
            Some(template_id) => {
                let blocks = load_chat_template_blocks(pool, template_id).await?;
                let references_calendar = blocks_reference_calendar_variables(&blocks);
                let variable_context = build_chat_template_context(
                    pool,
                    user_id,
                    context,
                    system_context,
                    &blocks,
                    &history,
                    parent_message,
                    recall_context,
                    &calendar_context,
                )
                .await?;
                // Reuse the preview renderer so runtime substitution stays in
                // lockstep with what the template editor shows.
                let rendered =
                    render_preview_prep_response(blocks, variable_context, &HashMap::new());
                (
                    Some(chat_template_sections_from_rendered(
                        rendered.rendered_blocks,
                    )),
                    references_calendar,
                )
            }
            None => (None, false),
        };
    let auto_calendar_reminder = (!template_references_calendar)
        .then(|| calendar_context.gentle_reminder_block())
        .flatten();

    Ok(compose_chat_generation_prompt(
        &history,
        recall_context,
        latest_user_sent_media,
        template.as_ref(),
        auto_calendar_reminder.as_deref(),
    ))
}

fn map_hindsight_error(error: HindsightError) -> ApiError {
    eprintln!("Hindsight request failed: {error}");
    ApiError {
        status: error.status(),
        detail: error.public_detail(),
        code: None,
    }
}

async fn ensure_chat_memory_bank(
    state: &AppState,
    user_id: Uuid,
    context: &ConversationStreamContext,
) -> Result<String, ApiError> {
    let bank_id = memory_bank_id(user_id, context.character_id);
    state
        .hindsight
        .bank_request(
            ReqwestMethod::PUT,
            &bank_id,
            &[],
            &[],
            Some(json!({
                "name": context.character_name,
                "enable_observations": true,
                "enable_temporal_retrieval": true,
                "enable_graph_retrieval": true,
                "enable_reranking": true
            })),
        )
        .await
        .map_err(map_hindsight_error)?;
    ensure_relationship_mental_model(state, &bank_id, context).await?;
    Ok(bank_id)
}

fn relationship_mental_model_request(context: &ConversationStreamContext) -> Value {
    json!({
        "id": format!("relationship-{}", context.user_profile_id),
        "name": format!("{} relationship", context.user_profile_name),
        "source_query": "What is the current relationship with this user identity, and what should the companion remember about the relationship?",
        "tags": [format!("profile:{}", context.user_profile_id)],
        "max_tokens": 2048,
        "trigger": {"refresh_after_consolidation": true}
    })
}

async fn ensure_relationship_mental_model(
    state: &AppState,
    bank_id: &str,
    context: &ConversationStreamContext,
) -> Result<(), ApiError> {
    let mental_model_id = format!("relationship-{}", context.user_profile_id);
    match state
        .hindsight
        .bank_request(
            ReqwestMethod::GET,
            bank_id,
            &["mental-models", &mental_model_id],
            &[],
            None,
        )
        .await
    {
        Ok(_) => Ok(()),
        Err(HindsightError::Http { status, .. }) if status == StatusCode::NOT_FOUND => {
            match state
                .hindsight
                .bank_request(
                    ReqwestMethod::POST,
                    bank_id,
                    &["mental-models"],
                    &[],
                    Some(relationship_mental_model_request(context)),
                )
                .await
            {
                Ok(_) => Ok(()),
                Err(HindsightError::Http { status, .. }) if status == StatusCode::CONFLICT => {
                    Ok(())
                }
                Err(error) => Err(map_hindsight_error(error)),
            }
        }
        Err(error) => Err(map_hindsight_error(error)),
    }
}

fn chat_memory_recall_request(query: &str) -> Value {
    json!({
        "query": query,
        "budget": "mid",
        "max_tokens": 2048,
        "prefer_observations": true,
        "include": {"source_facts": {}}
    })
}

async fn recall_hindsight_chat_context(
    state: &AppState,
    user_id: Uuid,
    context: &ConversationStreamContext,
    parent_message: &ChatGenerationMessage,
) -> Result<(Option<String>, usize), ApiError> {
    let bank_id = ensure_chat_memory_bank(state, user_id, context).await?;
    let user_text = parent_message.content.as_deref().unwrap_or("").trim();
    let query = if user_text.is_empty() {
        "Recall context relevant to the current relationship and conversation."
    } else {
        user_text
    };
    let response = state
        .hindsight
        .bank_request(
            ReqwestMethod::POST,
            &bank_id,
            &["memories", "recall"],
            &[],
            Some(chat_memory_recall_request(query)),
        )
        .await
        .map_err(map_hindsight_error)?;
    let results = response
        .get("results")
        .and_then(Value::as_array)
        .ok_or_else(|| ApiError::internal("Hindsight recall response is missing results"))?;
    let mut lines = Vec::with_capacity(results.len());
    for result in results {
        let Some(text) = result.get("text").and_then(Value::as_str).map(str::trim) else {
            continue;
        };
        if text.is_empty() {
            continue;
        }
        let profile_label = result
            .get("metadata")
            .and_then(Value::as_object)
            .and_then(|metadata| metadata.get("profile_name"))
            .and_then(Value::as_str)
            .filter(|value| !value.trim().is_empty())
            .map(str::to_string)
            .or_else(|| {
                result
                    .get("tags")
                    .and_then(Value::as_array)
                    .and_then(|tags| {
                        tags.iter()
                            .filter_map(Value::as_str)
                            .find_map(|tag| tag.strip_prefix("profile:"))
                    })
                    .map(str::to_string)
            })
            .unwrap_or_else(|| "未标注身份".to_string());
        lines.push(format!("- [来源身份：{profile_label}] {text}"));
    }
    let count = lines.len();
    Ok(((!lines.is_empty()).then(|| lines.join("\n")), count))
}

async fn retain_hindsight_chat_turn(
    state: &AppState,
    user_id: Uuid,
    context: &ConversationStreamContext,
    parent_message: &ChatGenerationMessage,
    assistant_message_id: Uuid,
    assistant_content: &str,
) -> Result<String, ApiError> {
    let bank_id = ensure_chat_memory_bank(state, user_id, context).await?;
    let profile_tag = format!("profile:{}", context.user_profile_id);
    let conversation_tag = format!("conversation:{}", context.id);
    let content = serde_json::to_string(&json!({
        "messages": [
            {
                "id": parent_message.id,
                "role": "user",
                "content": parent_message.content.as_deref().unwrap_or("")
            },
            {
                "id": assistant_message_id,
                "role": "assistant",
                "content": assistant_content
            }
        ]
    }))
    .map_err(|_| ApiError::internal("Failed to serialize Hindsight retain content"))?;
    let response = state
        .hindsight
        .bank_request(
            ReqwestMethod::POST,
            &bank_id,
            &["memories"],
            &[],
            Some(json!({
                "async": true,
                "operation_id": assistant_message_id,
                "items": [{
                    "content": content,
                    "timestamp": Utc::now().to_rfc3339(),
                    "context": format!(
                        "Character {} interacting with user profile {}",
                        context.character_name, context.user_profile_name
                    ),
                    "metadata": {
                        "source": "chat",
                        "conversation_id": context.id.to_string(),
                        "profile_id": context.user_profile_id.to_string(),
                        "profile_name": context.user_profile_name,
                        "assistant_message_id": assistant_message_id.to_string()
                    },
                    "document_id": format!("conversation:{}", context.id),
                    "tags": [profile_tag.clone(), conversation_tag, "source:chat"],
                    "observation_scopes": [[profile_tag]],
                    "update_mode": "append"
                }]
            })),
        )
        .await
        .map_err(map_hindsight_error)?;
    response
        .get("operation_id")
        .and_then(Value::as_str)
        .map(str::to_string)
        .ok_or_else(|| ApiError::internal("Hindsight retain response is missing operation_id"))
}

pub(super) async fn replace_hindsight_conversation_document(
    state: &AppState,
    pool: &PgPool,
    user_id: Uuid,
    conversation_id: Uuid,
) -> Result<Option<String>, ApiError> {
    replace_hindsight_conversation_document_with_operation_id(
        state,
        pool,
        user_id,
        conversation_id,
        Uuid::new_v4(),
    )
    .await
}

async fn replace_hindsight_conversation_document_with_operation_id(
    state: &AppState,
    pool: &PgPool,
    user_id: Uuid,
    conversation_id: Uuid,
    operation_id: Uuid,
) -> Result<Option<String>, ApiError> {
    let row = sqlx::query(
        "SELECT c.character_id, c.user_profile_id, ch.name AS character_name,
                COALESCE(up.username, 'Unknown profile') AS user_profile_name,
                COALESCE(ch.memory_enabled, FALSE) AS memory_enabled
         FROM conversations c
         JOIN ai_characters ch ON ch.id = c.character_id AND ch.user_id = c.user_id
         LEFT JOIN user_profiles up ON up.id = c.user_profile_id AND up.user_id = c.user_id
         WHERE c.id = $1 AND c.user_id = $2 LIMIT 1",
    )
    .bind(conversation_id)
    .bind(user_id)
    .fetch_optional(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load conversation memory context"))?
    .ok_or_else(|| ApiError::not_found("Conversation not found"))?;
    let memory_enabled: bool = row.get("memory_enabled");
    if !memory_enabled {
        return Ok(None);
    }
    let context = ConversationStreamContext {
        id: conversation_id,
        character_id: row.get("character_id"),
        character_name: row.get("character_name"),
        user_profile_id: row.get("user_profile_id"),
        user_profile_name: row.get("user_profile_name"),
        memory_enabled: true,
        model_preset_id: None,
        generation_temperature: None,
        generation_top_p: None,
        generation_top_k: None,
        generation_presence_penalty: None,
        generation_frequency_penalty: None,
        generation_seed: None,
        generation_max_tokens: 1,
        reasoning_effort: None,
        generation_reasoning_budget: None,
        generation_reasoning_enabled: None,
        generation_response_format: None,
        generation_parallel_tool_calls: None,
        thinking_mode: "auto".to_string(),
        // Prompt-template binding fields are unused on the memory-document
        // replacement path; it never composes a generation prompt.
        user_timezone: "UTC".to_string(),
        chat_scheme_id: None,
        prompt_template_id: None,
    };
    let messages = sqlx::query(
        "WITH RECURSIVE active_chain AS (
            SELECT m.id, m.parent_id, m.role, m.parts, m.created_at, 0::integer AS depth
            FROM conversations c
            JOIN chat_messages m ON m.id = c.active_message_id
            WHERE c.id = $1 AND c.user_id = $2 AND m.deleted_at IS NULL
            UNION ALL
            SELECT parent.id, parent.parent_id, parent.role, parent.parts, parent.created_at, child.depth + 1
            FROM chat_messages parent
            JOIN active_chain child ON child.parent_id = parent.id
            WHERE parent.deleted_at IS NULL
        )
        SELECT id, role, created_at,
               COALESCE((SELECT string_agg(part->>'text', '' ORDER BY part_index)
                         FROM jsonb_array_elements(parts) WITH ORDINALITY AS item(part, part_index)
                         WHERE part->>'type' = 'text'), '') AS content
        FROM active_chain
        WHERE role IN ('user', 'assistant')
        ORDER BY depth DESC",
    )
    .bind(conversation_id)
    .bind(user_id)
    .fetch_all(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load active conversation memory chain"))?;
    if messages.is_empty() {
        delete_hindsight_conversation_document(
            state,
            user_id,
            context.character_id,
            conversation_id,
        )
        .await?;
        return Ok(None);
    }

    let serialized_messages = messages
        .into_iter()
        .map(|message| {
            json!({
                "id": message.get::<Uuid, _>("id"),
                "role": message.get::<String, _>("role"),
                "content": message.get::<String, _>("content"),
                "created_at": message.get::<DateTime<Utc>, _>("created_at")
            })
        })
        .collect::<Vec<_>>();
    let content = serde_json::to_string(&json!({"messages": serialized_messages}))
        .map_err(|_| ApiError::internal("Failed to serialize active conversation memory chain"))?;
    let profile_tag = format!("profile:{}", context.user_profile_id);
    let bank_id = ensure_chat_memory_bank(state, user_id, &context).await?;
    let response = state
        .hindsight
        .bank_request(
            ReqwestMethod::POST,
            &bank_id,
            &["memories"],
            &[],
            Some(json!({
                "async": true,
                "operation_id": operation_id,
                "items": [{
                    "content": content,
                    "context": format!(
                        "Character {} interacting with user profile {}",
                        context.character_name, context.user_profile_name
                    ),
                    "metadata": {
                        "source": "chat",
                        "conversation_id": conversation_id.to_string(),
                        "profile_id": context.user_profile_id.to_string(),
                        "profile_name": context.user_profile_name
                    },
                    "document_id": format!("conversation:{conversation_id}"),
                    "tags": [
                        profile_tag.clone(),
                        format!("conversation:{conversation_id}"),
                        "source:chat"
                    ],
                    "observation_scopes": [[profile_tag]],
                    "update_mode": "replace"
                }]
            })),
        )
        .await
        .map_err(map_hindsight_error)?;
    Ok(response
        .get("operation_id")
        .and_then(Value::as_str)
        .map(str::to_string))
}

pub(super) async fn delete_hindsight_conversation_document(
    state: &AppState,
    user_id: Uuid,
    character_id: Uuid,
    conversation_id: Uuid,
) -> Result<(), ApiError> {
    let bank_id = memory_bank_id(user_id, character_id);
    match state
        .hindsight
        .bank_request(
            ReqwestMethod::DELETE,
            &bank_id,
            &["documents", &format!("conversation:{conversation_id}")],
            &[],
            None,
        )
        .await
    {
        Ok(_) => Ok(()),
        Err(HindsightError::Http { status, .. }) if status == StatusCode::NOT_FOUND => Ok(()),
        Err(error) => Err(map_hindsight_error(error)),
    }
}

/// Deletes the per-profile relationship mental model
/// (`relationship-{user_profile_id}`) from the character's memory bank.
/// A missing model (404) counts as success; any other failure is returned so
/// the caller can log it without blocking the surrounding flow.
async fn delete_relationship_mental_model(
    state: &AppState,
    user_id: Uuid,
    character_id: Uuid,
    user_profile_id: Uuid,
) -> Result<(), HindsightError> {
    let bank_id = memory_bank_id(user_id, character_id);
    let mental_model_id = format!("relationship-{user_profile_id}");
    match state
        .hindsight
        .bank_request(
            ReqwestMethod::DELETE,
            &bank_id,
            &["mental-models", &mental_model_id],
            &[],
            None,
        )
        .await
    {
        Ok(_) => Ok(()),
        Err(HindsightError::Http { status, .. }) if status == StatusCode::NOT_FOUND => Ok(()),
        Err(error) => Err(error),
    }
}

pub(super) fn assistant_stream_frame(seq: &mut u64, event: &str, data: Value) -> String {
    *seq += 1;
    let supported = matches!(
        event,
        "heartbeat"
            | "message_start"
            | "thinking_chunk"
            | "content_chunk"
            | "token_usage"
            | "memory_recall"
            | "memory_retain"
            | "prompt_inspect"
            | "image_job"
            | "table_edit_suggestion"
            | "error"
            | "done"
    );
    let event = if supported { event } else { "error" };
    let data = if supported {
        data
    } else {
        json!({"error": "Unsupported assistant stream event"})
    };
    let value = serde_json::to_string(&json!({
        "protocol_version": 1,
        "event_id": *seq,
        "type": event,
        "data": data,
    }))
    .expect("assistant stream values are JSON-serializable by construction");
    format!("id: {seq}\nevent: {event}\ndata: {value}\n\n")
}

const ASSISTANT_STREAM_HEARTBEAT_INTERVAL: StdDuration = StdDuration::from_secs(15);

#[derive(Debug)]
enum ChatSseProductionError {
    Api(ApiError),
    Cancelled,
}

impl From<ApiError> for ChatSseProductionError {
    fn from(error: ApiError) -> Self {
        Self::Api(error)
    }
}

struct AssistantStreamEmitter {
    sender: Option<mpsc::Sender<String>>,
    seq: u64,
    assistant_message_id: Uuid,
    journal: Box<dyn super::run_journal::RunJournalPort>,
    content: String,
    metadata: Value,
    usage: Option<blackbox_runtime_kernel::TokenUsageLedgerWrite>,
    pending_frame: Option<String>,
}

impl AssistantStreamEmitter {
    fn new(
        sender: mpsc::Sender<String>,
        assistant_message_id: Uuid,
        journal: Box<dyn super::run_journal::RunJournalPort>,
    ) -> Self {
        Self {
            sender: Some(sender),
            seq: 0,
            assistant_message_id,
            journal,
            content: String::new(),
            metadata: json!({}),
            usage: None,
            pending_frame: None,
        }
    }

    async fn publish(&mut self, frame: String) -> Result<(), ChatSseProductionError> {
        let Some(sender) = self.sender.clone() else {
            return Ok(());
        };
        let capacity = sender.reserve();
        tokio::pin!(capacity);
        let mut checks = tokio::time::interval(ASSISTANT_STREAM_HEARTBEAT_INTERVAL);
        checks.set_missed_tick_behavior(tokio::time::MissedTickBehavior::Delay);
        loop {
            tokio::select! {
                biased;
                permit = &mut capacity => {
                    match permit {
                        Ok(permit) => permit.send(frame),
                        Err(_) => self.note_consumer_detached(),
                    }
                    return Ok(());
                }
                _ = checks.tick() => {
                    if self.journal.cancel_requested().await? {
                        // This frame is already durable. Keep it for delivery
                        // after cancellation commits, without holding the model open.
                        self.pending_frame = Some(frame);
                        return Err(ChatSseProductionError::Cancelled);
                    }
                }
            }
        }
    }

    fn note_consumer_detached(&mut self) {
        self.sender = None;
        eprintln!(
            "chat run {}: SSE consumer detached; run state remains durable",
            self.assistant_message_id
        );
    }

    async fn publish_committed(&mut self, frame: String) {
        if let Some(sender) = &self.sender
            && sender.send(frame).await.is_err()
        {
            self.note_consumer_detached();
        }
    }

    async fn emit(&mut self, event: &str, data: Value) -> Result<(), ChatSseProductionError> {
        let mut next_sequence = self.seq;
        let frame = assistant_stream_frame(&mut next_sequence, event, data.clone());
        self.journal.append(next_sequence, &frame).await?;
        self.seq = next_sequence;
        if event == "content_chunk" {
            let delta = data["content"]
                .as_str()
                .ok_or_else(|| ApiError::internal("Content delta is not text"))?;
            self.content.push_str(delta);
        }
        if matches!(event, "memory_recall" | "memory_retain") {
            self.metadata[event] = data;
        }
        self.publish(frame).await
    }

    async fn wait_with_heartbeats<F, T>(
        &mut self,
        phase: &str,
        future: F,
    ) -> Result<T, ChatSseProductionError>
    where
        F: Future<Output = T>,
    {
        if self.journal.cancel_requested().await? {
            return Err(ChatSseProductionError::Cancelled);
        }
        tokio::pin!(future);
        let mut interval = tokio::time::interval(ASSISTANT_STREAM_HEARTBEAT_INTERVAL);
        interval.set_missed_tick_behavior(tokio::time::MissedTickBehavior::Delay);
        interval.tick().await;
        loop {
            tokio::select! {
                output = &mut future => return Ok(output),
                _ = interval.tick() => {
                    if self.journal.cancel_requested().await? { return Err(ChatSseProductionError::Cancelled); }
                    self.emit("heartbeat", json!({"status":"processing", "phase":phase})).await?;
                }
            }
        }
    }

    async fn finish(
        &mut self,
        outcome: super::run_journal::RunOutcome,
        reason: &str,
    ) -> Result<super::run_journal::RunOutcome, ApiError> {
        use super::run_journal::{RunCompletion, done_usage};
        self.metadata["finish_reason"] = json!(reason);
        let done = assistant_stream_frame(
            &mut self.seq,
            "done",
            json!({
                "message_id":self.assistant_message_id,
                "finishReason":reason, "status":outcome.message_status(),
                "usage":done_usage(self.usage.as_ref()),
            }),
        );
        let committed = self
            .journal
            .finish(
                self.seq,
                &done,
                &RunCompletion {
                    outcome,
                    content: self.content.clone(),
                    metadata: self.metadata.clone(),
                    usage: self.usage.clone(),
                },
            )
            .await?;
        if let Some(frame) = self.pending_frame.take() {
            self.publish_committed(frame).await;
        }
        self.publish_committed(committed.frame).await;
        Ok(committed.outcome)
    }
}

pub(super) struct RunStructuredChatRequest {
    pub user_id: Uuid,
    pub conversation_id: Uuid,
    pub user_message_id: Uuid,
    pub assistant_message_id: Uuid,
    pub replace_memory_document: bool,
    pub journal: Box<dyn super::run_journal::RunJournalPort>,
}

struct ChatSseTask {
    user_id: Uuid,
    context: ConversationStreamContext,
    parent_message: ChatGenerationMessage,
    assistant_message_id: Uuid,
    replace_memory_document: bool,
}

pub(super) fn assistant_stream_response_with_status(
    status: StatusCode,
    frames: String,
) -> Response {
    (
        status,
        [
            (header::CONTENT_TYPE, "text/event-stream; charset=utf-8"),
            (header::CACHE_CONTROL, "no-cache, no-transform"),
            (HeaderName::from_static("x-accel-buffering"), "no"),
            (HeaderName::from_static("x-blackbox-stream-protocol"), "1"),
        ],
        frames,
    )
        .into_response()
}

fn assistant_stream_channel_response(
    status: StatusCode,
    receiver: mpsc::Receiver<String>,
) -> Response {
    let stream = futures_util::stream::unfold(receiver, |mut receiver| async move {
        receiver
            .recv()
            .await
            .map(|frame| (Ok::<Bytes, Infallible>(Bytes::from(frame)), receiver))
    });
    (
        status,
        [
            (header::CONTENT_TYPE, "text/event-stream; charset=utf-8"),
            (header::CACHE_CONTROL, "no-cache, no-transform"),
            (HeaderName::from_static("x-accel-buffering"), "no"),
            (HeaderName::from_static("x-blackbox-stream-protocol"), "1"),
        ],
        Body::from_stream(stream),
    )
        .into_response()
}

fn prompt_inspect_event(
    assistant_message_id: Uuid,
    prompt: &ChatGenerationPrompt,
    request: &BackendTextGenerateRequest,
    generation: &crate::BackendTextStreamModel,
) -> Value {
    let token_estimate = prompt.context_usage.total_prompt_tokens;
    // NOTE: the gateway consumes one flattened prompt string, so the event
    // reports a single `template_messages` section (the key is part of the
    // frontend prompt-inspector contract). When a prompt template is bound,
    // its rendered blocks are already baked into `prompt.rendered`; splitting
    // the event into per-block sections is left for the multi-message gateway
    // contract follow-up.
    json!({
        "message_id": assistant_message_id.to_string(),
        "model_info": {
            "model_preset_id": generation.model_preset_id,
            "provider": generation.provider,
            "model": generation.model,
            "base_url": generation.base_url,
            "temperature": request.temperature,
            "top_p": request.top_p,
            "max_tokens": request.max_tokens,
            "reasoning_effort": request.reasoning_effort,
            "thinking_mode": request.thinking_mode,
            "token_estimate_mode": "rust_prompt_whitespace_estimate",
            "token_estimate_source": "blackbox-api-shell",
            "token_estimate_reason": "Rust public conversation SSE uses a conservative prompt estimate"
        },
        "sections": [{
            "key": "template_messages",
            "content": prompt.rendered,
            "char_count": prompt.rendered.chars().count(),
            "token_estimate": token_estimate,
            "message_count": 1
        }],
        "messages": [{
            "role": "user",
            "content": prompt.rendered,
            "token_estimate": token_estimate
        }],
        "total_token_estimate": token_estimate,
        "context_usage": prompt.context_usage,
    })
}

async fn produce_chat_sse(
    state: &AppState,
    pool: &PgPool,
    task: ChatSseTask,
    emitter: &mut AssistantStreamEmitter,
) -> Result<String, ChatSseProductionError> {
    use crate::BackendTextStreamEvent;
    use futures_util::StreamExt;

    let ChatSseTask {
        user_id,
        context,
        parent_message,
        assistant_message_id,
        replace_memory_document,
    } = task;
    emitter
        .emit("heartbeat", json!({"status":"connected"}))
        .await?;
    let service = state
        .backend_runtime
        .as_ref()
        .ok_or_else(|| ApiError::internal("backend runtime service is not configured"))?;
    let start = emitter
        .wait_with_heartbeats(
            "message_start",
            service.create_message_start(&crate::BackendMessageStartRequest {
                conversation_id: context.id,
                parent_id: parent_message.id,
                message_id: Some(assistant_message_id),
            }),
        )
        .await?
        .map_err(map_backend_message_start_error)?;
    let assistant_id = start.message_id;
    emitter
        .emit(
            "message_start",
            json!({
                "message_id":assistant_id, "conversation_id":context.id, "role":"assistant",
            }),
        )
        .await?;

    let recall_context = if context.memory_enabled {
        emitter
            .emit(
                "memory_recall",
                json!({"message_id":assistant_id, "status":"started"}),
            )
            .await?;
        match emitter
            .wait_with_heartbeats(
                "memory_recall",
                recall_hindsight_chat_context(state, user_id, &context, &parent_message),
            )
            .await?
        {
            Ok((prompt_context, result_count)) => {
                emitter.emit("memory_recall", json!({"message_id":assistant_id, "status":"completed", "result_count":result_count})).await?;
                prompt_context
            }
            Err(error) => {
                emitter
                    .emit(
                        "memory_recall",
                        json!({"message_id":assistant_id, "status":"failed", "error":error.detail}),
                    )
                    .await?;
                return Err(ApiError::with_code(
                    StatusCode::SERVICE_UNAVAILABLE,
                    "memory_recall_failed",
                    "Memory recall failed; the reply was not generated",
                )
                .into());
            }
        }
    } else {
        None
    };
    let prompt = emitter
        .wait_with_heartbeats(
            "generation",
            build_chat_generation_prompt(
                pool,
                user_id,
                &context,
                &parent_message,
                recall_context.as_deref(),
            ),
        )
        .await??;
    let model_preset_id = context.model_preset_id.ok_or_else(|| {
        ApiError::conflict("Conversation model is not configured; select an available model")
    })?;
    let max_tokens = u32::try_from(context.generation_max_tokens)
        .map_err(|_| ApiError::internal("Conversation max_tokens is invalid"))?;
    let generation_request = BackendTextGenerateRequest {
        user_id,
        conversation_id: Some(context.id),
        model_preset_id: Some(model_preset_id),
        task_type: "main_chat".to_owned(),
        prompt: prompt.rendered.clone(),
        max_tokens,
        temperature: context.generation_temperature,
        top_p: context.generation_top_p,
        top_k: context.generation_top_k.map(|value| value as u32),
        presence_penalty: context.generation_presence_penalty,
        frequency_penalty: context.generation_frequency_penalty,
        seed: context.generation_seed.map(|value| value as u64),
        reasoning_budget: context
            .generation_reasoning_budget
            .map(|value| value as u32),
        reasoning_enabled: context.generation_reasoning_enabled,
        response_format: context.generation_response_format.clone(),
        parallel_tool_calls: context.generation_parallel_tool_calls,
        reasoning_effort: context.reasoning_effort.clone(),
        thinking_mode: context.thinking_mode.clone(),
    };
    let mut generation = emitter
        .wait_with_heartbeats("generation", service.stream_text(&generation_request))
        .await?
        .map_err(|error| ApiError::internal(format!("Chat generation failed: {error}")))?;
    let inspect = prompt_inspect_event(
        assistant_id,
        &prompt,
        &generation_request,
        &generation.model,
    );
    emitter.metadata["prompt_inspect"] = super::run_journal::prompt_inspect_metadata(&inspect);
    emitter.emit("prompt_inspect", inspect).await?;
    let reason = loop {
        let event = emitter
            .wait_with_heartbeats("generation", generation.events.next())
            .await?
            .ok_or_else(|| ApiError::internal("Text stream ended without a completion event"))?
            .map_err(|error| ApiError::internal(format!("Chat generation failed: {error}")))?;
        match event {
            BackendTextStreamEvent::ContentDelta(content) => {
                emitter
                    .emit(
                        "content_chunk",
                        json!({"message_id":assistant_id, "content":content}),
                    )
                    .await?;
            }
            BackendTextStreamEvent::Usage(usage) => {
                emitter.journal.save_usage(&usage).await?;
                emitter.usage = Some(usage);
            }
            BackendTextStreamEvent::Finished { reason } => break reason,
        }
    };
    emitter
        .journal
        .save_generated(&emitter.content, &emitter.metadata)
        .await?;
    if context.memory_enabled && !emitter.content.trim().is_empty() {
        emitter
            .emit(
                "memory_retain",
                json!({"message_id":assistant_id,"status":"started"}),
            )
            .await?;
        let retain_result = if replace_memory_document {
            match emitter
                .wait_with_heartbeats(
                    "memory_retain",
                    replace_hindsight_conversation_document_with_operation_id(
                        state,
                        pool,
                        user_id,
                        context.id,
                        assistant_id,
                    ),
                )
                .await?
            {
                Ok(Some(operation_id)) => Ok(operation_id),
                Ok(None) => Err(ApiError::internal(
                    "Hindsight replace did not return an operation_id",
                )),
                Err(error) => Err(error),
            }
        } else {
            let content = emitter.content.clone();
            emitter
                .wait_with_heartbeats(
                    "memory_retain",
                    retain_hindsight_chat_turn(
                        state,
                        user_id,
                        &context,
                        &parent_message,
                        assistant_id,
                        &content,
                    ),
                )
                .await?
        };
        match retain_result {
            Ok(operation_id) => emitter.emit("memory_retain", json!({
                "message_id":assistant_id, "status":"processing", "operation_id":operation_id,
            })).await?,
            Err(error) => emitter.emit("memory_retain", json!({
                "message_id":assistant_id, "status":"failed", "error":error.detail,
            })).await?,
        }
    }
    let usage = match &emitter.usage {
        Some(usage) => super::run_journal::usage_event(usage),
        None => json!({
            "provider":generation.model.provider, "model":generation.model.model, "status":"unknown",
            "prompt_tokens":null, "cache_write_prompt_tokens":null, "cache_read_prompt_tokens":null,
            "completion_tokens":null, "total_tokens":null, "estimated_cost":null,
        }),
    };
    emitter.emit("token_usage", usage).await?;
    emitter
        .journal
        .save_generated(&emitter.content, &emitter.metadata)
        .await?;
    Ok(reason)
}

pub(super) async fn run_structured_chat(
    state: &AppState,
    pool: &PgPool,
    request: RunStructuredChatRequest,
) -> Result<Response, ApiError> {
    let context =
        load_conversation_stream_context(pool, request.conversation_id, request.user_id).await?;
    let row = sqlx::query(
        "SELECT id, conversation_id, parent_id, role, created_at, metadata,
                COALESCE((SELECT string_agg(part->>'text', '' ORDER BY part_index)
                          FROM jsonb_array_elements(message.parts) WITH ORDINALITY AS item(part, part_index)
                          WHERE part->>'type' = 'text'), '') AS content
         FROM chat_messages message
         WHERE id = $1 AND conversation_id = $2 AND role = 'user' AND deleted_at IS NULL",
    )
    .bind(request.user_message_id)
    .bind(request.conversation_id)
    .fetch_optional(pool)
    .await?
    .ok_or_else(|| ApiError::not_found("User message not found"))?;
    let parent_message = ChatGenerationMessage {
        id: row.get("id"),
        content: row.get("content"),
    };
    let character_name = context.character_name.clone();
    let conversation_id = request.conversation_id;
    let user_id = request.user_id;
    let assistant_id = request.assistant_message_id;
    let task = ChatSseTask {
        user_id,
        context,
        parent_message,
        assistant_message_id: assistant_id,
        replace_memory_document: request.replace_memory_document,
    };
    let state = state.clone();
    let pool = pool.clone();
    let (sender, receiver) = mpsc::channel(32);
    tokio::spawn(async move {
        use super::run_journal::RunOutcome;
        let mut emitter = AssistantStreamEmitter::new(sender, assistant_id, request.journal);
        let result = match produce_chat_sse(&state, &pool, task, &mut emitter).await {
            Ok(reason) => emitter.finish(RunOutcome::Completed, &reason).await,
            Err(ChatSseProductionError::Cancelled) => {
                emitter.finish(RunOutcome::Cancelled, "cancelled").await
            }
            Err(ChatSseProductionError::Api(error)) => {
                let code = error.code.unwrap_or("generation_failed");
                emitter.metadata["stream_error"] = json!({"code":code,"message":error.detail});
                match emitter
                    .emit(
                        "error",
                        json!({
                            "message_id":assistant_id,"code":code,"error":error.detail,
                        }),
                    )
                    .await
                {
                    Ok(()) => emitter.finish(RunOutcome::Error, "error").await,
                    Err(ChatSseProductionError::Cancelled) => {
                        emitter.finish(RunOutcome::Cancelled, "cancelled").await
                    }
                    Err(ChatSseProductionError::Api(error)) => {
                        eprintln!(
                            "chat run {assistant_id}: failed to persist stream error: {error:?}"
                        );
                        return;
                    }
                }
            }
        };
        match result {
            Ok(RunOutcome::Completed) if !emitter.content.trim().is_empty() => {
                crate::notify::spawn_notify_chat_reply(
                    &pool,
                    user_id,
                    conversation_id,
                    &character_name,
                    &emitter.content,
                );
            }
            Ok(_) => {}
            Err(error) => {
                // Without a committed terminal frame the client must recover the
                // original run; closing the body cannot be interpreted as success.
                eprintln!("chat run {assistant_id}: failed to finalize: {error:?}");
            }
        }
    });
    Ok(assistant_stream_channel_response(StatusCode::OK, receiver))
}

fn map_backend_message_start_error(err: crate::BackendRuntimeError) -> ApiError {
    match err {
        crate::BackendRuntimeError::Conflict(detail) => ApiError::conflict(detail),
        crate::BackendRuntimeError::NotFound(detail) => ApiError::not_found(detail),
        crate::BackendRuntimeError::InvalidInput(detail) => ApiError::unprocessable(detail),
        crate::BackendRuntimeError::MissingConfig(_)
        | crate::BackendRuntimeError::Database(_)
        | crate::BackendRuntimeError::Redis(_)
        | crate::BackendRuntimeError::Serialization(_)
        | crate::BackendRuntimeError::TextRuntime(_)
        | crate::BackendRuntimeError::ArchiveIo(_)
        | crate::BackendRuntimeError::ArchivePath(_)
        | crate::BackendRuntimeError::Hindsight(_)
        | crate::BackendRuntimeError::Worker(_) => {
            ApiError::internal(format!("Failed to create assistant message: {err}"))
        }
    }
}

#[utoipa::path(
    post,
    path = "/api/v1/conversations/{conversation_id}/import",
    tag = "conversations",
    params(
        ("conversation_id" = Uuid, Path, description = "Target conversation ID"),
        ("format" = String, Query, description = "Source chat export format: \"sillytavern\" (.jsonl) or \"lobehub\" (.json)"),
    ),
    request_body(content = ChatImportUploadForm, content_type = "multipart/form-data"),
    responses(
        (status = 200, description = "Chat history imported and merged into conversation", body = ChatImportResponse),
        (status = 400, description = "Unsupported format, malformed file, or file too large", body = ErrorBody),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Conversation not found", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn import_chat_history(
    Path(conversation_id): Path<Uuid>,
    Query(query): Query<ChatImportQuery>,
    State(state): State<AppState>,
    user: AuthUser,
    request: Request,
) -> Result<Json<ChatImportResponse>, ApiError> {
    let import_format = normalized_import_format(&query.import_format);
    if expected_import_extension(&import_format).is_none() {
        return Err(ApiError::bad_request("Unsupported import format"));
    }

    let pool = db_pool(&state)?;
    let (filename, raw) = load_chat_import_upload_after_ownership_check(request, || {
        ensure_owned_conversation_for_chat_import(pool, conversation_id, user.id)
    })
    .await?;
    let file_size_bytes =
        i64::try_from(raw.len()).map_err(|_| ApiError::bad_request("Invalid import file size"))?;

    preflight_conversation_chat_import(
        pool,
        &ConversationChatImportPreflightRequest {
            user_id: user.id,
            conversation_id,
            import_format: import_format.clone(),
            filename,
            file_size_bytes,
        },
    )
    .await
    .map_err(map_chat_import_preflight_error)?;

    let (imported, parse_skipped_count) = parse_imported_messages(&import_format, &raw)?;
    let merge_stats =
        merge_imported_into_conversation(pool, conversation_id, user.id, imported).await?;
    replace_hindsight_conversation_document(&state, pool, user.id, conversation_id).await?;
    let total_skipped = parse_skipped_count + merge_stats.skipped_count;

    Ok(Json(ChatImportResponse {
        imported_count: merge_stats.imported_count,
        skipped_count: total_skipped,
        source_format: import_format.clone(),
        message: format!(
            "Successfully imported {} messages from {}",
            merge_stats.imported_count, import_format
        ),
    }))
}

// MARK: - Search, Bookmarks & Export (Gen 16)

const SEARCH_QUERY_MAX_CHARS: usize = 200;
const SEARCH_DEFAULT_LIMIT: i64 = 30;
const SEARCH_MAX_LIMIT: i64 = 100;
const BOOKMARKS_DEFAULT_LIMIT: i64 = 50;
const BOOKMARKS_MAX_LIMIT: i64 = 200;

#[derive(Debug, Deserialize, Default, utoipa::IntoParams)]
#[into_params(parameter_in = Query)]
pub struct ConversationMessageSearchQuery {
    /// Non-empty search query (1..=200 characters after trimming).
    pub q: String,
    /// Maximum number of matches returned (default 30, clamped to 1..=100).
    pub limit: Option<i64>,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq, utoipa::ToSchema)]
pub struct ConversationMessageSearchItem {
    pub id: Uuid,
    pub role: String,
    pub content: String,
    pub snippet: String,
    pub created_at: DateTime<Utc>,
    #[serde(default)]
    pub bookmarked: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq, utoipa::ToSchema)]
pub struct ConversationMessageSearchResponse {
    pub items: Vec<ConversationMessageSearchItem>,
    pub total_matches: i64,
}

#[derive(Debug, Clone, Deserialize, Serialize, PartialEq, Eq, utoipa::ToSchema)]
pub struct MessageBookmarkRequest {
    pub bookmarked: bool,
}

#[derive(Debug, Deserialize, Default, utoipa::IntoParams)]
#[into_params(parameter_in = Query)]
pub struct ConversationBookmarksQuery {
    /// Maximum number of bookmarked messages returned (default 50, clamped to 1..=200).
    pub limit: Option<i64>,
}

#[derive(Debug, Serialize, Deserialize, PartialEq, utoipa::ToSchema)]
pub struct ConversationBookmarksResponse {
    pub items: Vec<StoredMessageResponse>,
}

#[derive(Debug, Deserialize, Default, utoipa::IntoParams)]
#[into_params(parameter_in = Query)]
pub struct ConversationExportQuery {
    /// Export format: `markdown` (default) or `json`.
    pub format: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq, utoipa::ToSchema)]
pub struct ConversationExportResponse {
    pub filename: String,
    pub format: String,
    pub message_count: i64,
    pub content: String,
}

#[derive(Debug, Clone)]
struct ExportConversationMeta {
    id: Uuid,
    title: Option<String>,
    character_name: String,
    user_profile_name: String,
    created_at: DateTime<Utc>,
    updated_at: DateTime<Utc>,
}

#[derive(Debug, Clone, Serialize, PartialEq, Eq)]
struct ExportMessageItem {
    id: Uuid,
    role: String,
    content: String,
    created_at: DateTime<Utc>,
    status: String,
    bookmarked: bool,
}

fn validate_search_query(raw: &str) -> Result<String, ApiError> {
    let trimmed = raw.trim();
    if trimmed.is_empty() {
        return Err(ApiError::unprocessable("Search query cannot be blank"));
    }
    if trimmed.chars().count() > SEARCH_QUERY_MAX_CHARS {
        return Err(ApiError::unprocessable(format!(
            "Search query must have at most {SEARCH_QUERY_MAX_CHARS} characters"
        )));
    }
    Ok(trimmed.to_string())
}

fn normalize_search_limit(limit: Option<i64>) -> i64 {
    limit
        .unwrap_or(SEARCH_DEFAULT_LIMIT)
        .clamp(1, SEARCH_MAX_LIMIT)
}

fn normalize_bookmarks_limit(limit: Option<i64>) -> i64 {
    limit
        .unwrap_or(BOOKMARKS_DEFAULT_LIMIT)
        .clamp(1, BOOKMARKS_MAX_LIMIT)
}

fn escape_like_pattern(input: &str) -> String {
    let mut escaped = String::with_capacity(input.len());
    for ch in input.chars() {
        match ch {
            '\\' | '%' | '_' => {
                escaped.push('\\');
                escaped.push(ch);
            }
            other => escaped.push(other),
        }
    }
    escaped
}

fn build_search_snippet(content: &str, query: &str) -> String {
    let collapsed = content.split_whitespace().collect::<Vec<_>>().join(" ");
    let chars: Vec<char> = collapsed.chars().collect();
    if chars.is_empty() {
        return String::new();
    }
    let query_chars: Vec<char> = query
        .split_whitespace()
        .collect::<Vec<_>>()
        .join(" ")
        .chars()
        .collect();
    let lower_chars: Vec<String> = chars.iter().map(|c| c.to_lowercase().to_string()).collect();
    let lower_query: Vec<String> = query_chars
        .iter()
        .map(|c| c.to_lowercase().to_string())
        .collect();

    let match_pos = if !lower_query.is_empty() && lower_query.len() <= lower_chars.len() {
        (0..=(lower_chars.len() - lower_query.len())).find(|&idx| {
            lower_query
                .iter()
                .enumerate()
                .all(|(offset, q_ch)| lower_chars[idx + offset] == *q_ch)
        })
    } else {
        None
    };

    const BEFORE: usize = 36;
    const AFTER: usize = 84;
    const FALLBACK_LEN: usize = 120;

    let (start, end) = match match_pos {
        Some(idx) => {
            let s = idx.saturating_sub(BEFORE);
            let e = (idx + lower_query.len() + AFTER).min(chars.len());
            (s, e)
        }
        None => (0, FALLBACK_LEN.min(chars.len())),
    };

    let mut snippet = String::new();
    if start > 0 {
        snippet.push('…');
    }
    snippet.extend(&chars[start..end]);
    if end < chars.len() {
        snippet.push('…');
    }
    snippet
}

fn search_conversation_messages_sql() -> &'static str {
    "WITH RECURSIVE effective_active_messages(id, conversation_id, parent_id, role, parts, metadata, status, created_at, path) AS ( \
       SELECT root.id, root.conversation_id, root.parent_id, root.role, root.parts, root.metadata, root.status, root.created_at, ARRAY[root.id] \
       FROM chat_messages root \
       WHERE root.id = $2 AND root.conversation_id = $1 AND root.deleted_at IS NULL \
       UNION ALL \
       SELECT parent.id, parent.conversation_id, parent.parent_id, parent.role, parent.parts, parent.metadata, parent.status, parent.created_at, child.path || parent.id \
       FROM chat_messages parent \
       JOIN effective_active_messages child ON child.parent_id = parent.id \
       WHERE parent.conversation_id = child.conversation_id AND parent.deleted_at IS NULL \
         AND NOT (parent.id = ANY(child.path)) \
     ), \
     extracted AS ( \
       SELECT id, role, metadata, created_at, \
              COALESCE(( \
                SELECT string_agg(part->>'text', E'\\n' ORDER BY part_index) \
                FROM jsonb_array_elements(parts) WITH ORDINALITY AS item(part, part_index) \
                WHERE part->>'type' = 'text' \
              ), '') AS content \
       FROM effective_active_messages \
     ) \
     SELECT id, role, content, created_at, \
            COALESCE((metadata->>'bookmarked') = 'true', FALSE) AS bookmarked, \
            COUNT(*) OVER()::BIGINT AS total_matches \
     FROM extracted \
     WHERE btrim(content) <> '' AND content ILIKE $3 ESCAPE '\\' \
     ORDER BY created_at DESC, id DESC \
     LIMIT $4"
}

fn bookmark_update_sql() -> &'static str {
    "UPDATE chat_messages \
     SET metadata = jsonb_set(COALESCE(metadata, '{}'::jsonb), '{bookmarked}', to_jsonb($3::boolean), true), \
         updated_at = NOW() \
     WHERE id = $1 AND conversation_id = $2 AND deleted_at IS NULL \
     RETURNING id, conversation_id, parent_id, role, parts, metadata, status, format_version, created_at, updated_at"
}

fn list_bookmarks_sql() -> &'static str {
    "WITH RECURSIVE effective_active_messages(id, conversation_id, parent_id, role, parts, metadata, status, format_version, created_at, updated_at, path) AS ( \
       SELECT root.id, root.conversation_id, root.parent_id, root.role, root.parts, root.metadata, root.status, root.format_version, root.created_at, root.updated_at, ARRAY[root.id] \
       FROM chat_messages root \
       WHERE root.id = $2 AND root.conversation_id = $1 AND root.deleted_at IS NULL \
       UNION ALL \
       SELECT parent.id, parent.conversation_id, parent.parent_id, parent.role, parent.parts, parent.metadata, parent.status, parent.format_version, parent.created_at, parent.updated_at, child.path || parent.id \
       FROM chat_messages parent \
       JOIN effective_active_messages child ON child.parent_id = parent.id \
       WHERE parent.conversation_id = child.conversation_id AND parent.deleted_at IS NULL \
         AND NOT (parent.id = ANY(child.path)) \
     ) \
     SELECT id, conversation_id, parent_id, role, parts, metadata, status, format_version, created_at, updated_at \
     FROM effective_active_messages \
     WHERE (metadata->>'bookmarked') = 'true' \
     ORDER BY created_at DESC, id DESC \
     LIMIT $3"
}

fn parse_export_format(raw: Option<&str>) -> Result<&'static str, ApiError> {
    match raw.map(str::trim).map(str::to_ascii_lowercase).as_deref() {
        None | Some("") | Some("markdown") => Ok("markdown"),
        Some("json") => Ok("json"),
        Some(_) => Err(ApiError::unprocessable("format must be markdown or json")),
    }
}

fn sanitize_export_filename(title: &str, conversation_id: Uuid, format: &str) -> String {
    let ext = if format == "json" { "json" } else { "md" };
    let mut cleaned = String::new();
    let mut last_was_dash = false;
    for ch in title.chars() {
        if ch.is_control()
            || ch.is_whitespace()
            || matches!(ch, '/' | '\\' | ':' | '*' | '?' | '"' | '<' | '>' | '|')
        {
            if !last_was_dash && !cleaned.is_empty() {
                cleaned.push('-');
                last_was_dash = true;
            }
        } else {
            cleaned.push(ch);
            last_was_dash = ch == '-';
        }
    }
    let trimmed = cleaned.trim_matches(|c: char| matches!(c, '.' | '-' | '_' | ' '));
    let shortened: String = trimmed.chars().take(60).collect();
    let stem = shortened.trim_matches(|c: char| matches!(c, '.' | '-' | '_' | ' '));
    if stem.is_empty() {
        let id_hex = conversation_id.simple().to_string();
        let short_id = &id_hex[..8.min(id_hex.len())];
        format!("blackbox-chat-{short_id}.{ext}")
    } else {
        format!("{stem}.{ext}")
    }
}

fn extract_export_text_from_parts(parts: &Value) -> String {
    let Some(items) = parts.as_array() else {
        return String::new();
    };
    let mut segments: Vec<String> = Vec::new();
    let mut image_count = 0usize;
    let mut sticker_count = 0usize;
    for part in items {
        match part.get("type").and_then(Value::as_str) {
            Some("text") => {
                if let Some(text) = part.get("text").and_then(Value::as_str) {
                    let trimmed = text.trim_matches('\r');
                    if !trimmed.is_empty() {
                        segments.push(trimmed.to_string());
                    }
                }
            }
            Some("image") => image_count += 1,
            Some("data-sticker") => sticker_count += 1,
            _ => {}
        }
    }
    for _ in 0..image_count {
        segments.push("[图片]".to_string());
    }
    for _ in 0..sticker_count {
        segments.push("[贴纸]".to_string());
    }
    segments.join("\n")
}

fn format_export_markdown(
    meta: &ExportConversationMeta,
    messages: &[ExportMessageItem],
    exported_at: DateTime<Utc>,
) -> String {
    let heading = meta
        .title
        .as_deref()
        .map(str::trim)
        .filter(|value| !value.is_empty())
        .unwrap_or(&meta.character_name);
    let mut out = String::new();
    out.push_str(&format!("# {heading}\n\n"));
    out.push_str(&format!("- 伙伴：{}\n", meta.character_name));
    if !meta.user_profile_name.trim().is_empty() {
        out.push_str(&format!("- 身份：{}\n", meta.user_profile_name));
    }
    out.push_str(&format!(
        "- 导出时间：{}\n",
        exported_at.format("%Y-%m-%d %H:%M UTC")
    ));
    out.push_str(&format!("- 消息数量：{}\n", messages.len()));

    if messages.is_empty() {
        out.push_str("\n（暂无消息）\n");
        return out;
    }

    for message in messages {
        let role_label = match message.role.as_str() {
            "user" => "我",
            "assistant" => meta.character_name.as_str(),
            "system" => "系统",
            other => other,
        };
        let bookmark_suffix = if message.bookmarked {
            " · 已珍藏"
        } else {
            ""
        };
        out.push_str(&format!(
            "\n## {role_label} · {}{bookmark_suffix}\n\n",
            message.created_at.format("%Y-%m-%d %H:%M UTC")
        ));
        out.push_str(message.content.trim_end());
        out.push('\n');
    }
    out
}

fn format_export_json(
    meta: &ExportConversationMeta,
    messages: &[ExportMessageItem],
    exported_at: DateTime<Utc>,
) -> Result<String, ApiError> {
    let payload = json!({
        "conversation": {
            "id": meta.id,
            "title": meta.title,
            "character_name": meta.character_name,
            "user_profile_name": meta.user_profile_name,
            "created_at": meta.created_at,
            "updated_at": meta.updated_at,
            "exported_at": exported_at,
            "message_count": messages.len(),
        },
        "messages": messages,
    });
    serde_json::to_string_pretty(&payload)
        .map_err(|_| ApiError::internal("Failed to serialize exported conversation"))
}

fn export_conversation_meta_sql() -> &'static str {
    "SELECT c.id, c.title, c.active_message_id, c.created_at, c.updated_at, \
            ch.name AS character_name, COALESCE(up.username, '') AS user_profile_name \
     FROM conversations c \
     JOIN ai_characters ch ON ch.id = c.character_id AND ch.user_id = c.user_id \
     LEFT JOIN user_profiles up ON up.id = c.user_profile_id AND up.user_id = c.user_id \
     WHERE c.id = $1 AND c.user_id = $2 \
     LIMIT 1"
}

fn export_active_messages_sql() -> &'static str {
    "WITH RECURSIVE effective_active_messages(id, conversation_id, parent_id, role, parts, metadata, status, created_at, path) AS ( \
       SELECT root.id, root.conversation_id, root.parent_id, root.role, root.parts, root.metadata, root.status, root.created_at, ARRAY[root.id] \
       FROM chat_messages root \
       WHERE root.id = $2 AND root.conversation_id = $1 AND root.deleted_at IS NULL \
       UNION ALL \
       SELECT parent.id, parent.conversation_id, parent.parent_id, parent.role, parent.parts, parent.metadata, parent.status, parent.created_at, child.path || parent.id \
       FROM chat_messages parent \
       JOIN effective_active_messages child ON child.parent_id = parent.id \
       WHERE parent.conversation_id = child.conversation_id AND parent.deleted_at IS NULL \
         AND NOT (parent.id = ANY(child.path)) \
     ) \
     SELECT id, role, parts, metadata, status, created_at \
     FROM effective_active_messages \
     ORDER BY created_at ASC, id ASC"
}

/// Searches active-branch text messages within a single conversation using escaped `ILIKE`.
#[utoipa::path(
    get,
    path = "/api/v1/conversations/{conversation_id}/messages/search",
    tag = "chat",
    params(
        ("conversation_id" = Uuid, Path, description = "Conversation id"),
        ConversationMessageSearchQuery
    ),
    responses(
        (status = 200, description = "Matching messages ordered newest-first", body = ConversationMessageSearchResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Conversation not found", body = ErrorBody),
        (status = 422, description = "Blank or oversized search query", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn search_conversation_messages(
    Path(conversation_id): Path<Uuid>,
    Query(query): Query<ConversationMessageSearchQuery>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<ConversationMessageSearchResponse>, ApiError> {
    let trimmed_q = validate_search_query(&query.q)?;
    let limit = normalize_search_limit(query.limit);
    let pool = db_pool(&state)?;
    let active_head = sqlx::query_scalar::<_, Option<Uuid>>(
        "SELECT active_message_id FROM conversations WHERE id = $1 AND user_id = $2",
    )
    .bind(conversation_id)
    .bind(user.id)
    .fetch_optional(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to verify conversation ownership"))?
    .ok_or_else(|| ApiError::not_found("Conversation not found"))?;

    let Some(head_id) = active_head else {
        return Ok(Json(ConversationMessageSearchResponse {
            items: Vec::new(),
            total_matches: 0,
        }));
    };

    let like_pattern = format!("%{}%", escape_like_pattern(&trimmed_q));
    let rows = sqlx::query(search_conversation_messages_sql())
        .bind(conversation_id)
        .bind(head_id)
        .bind(like_pattern)
        .bind(limit)
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to search conversation messages"))?;

    let total_matches = rows
        .first()
        .map(|row| row.get::<i64, _>("total_matches"))
        .unwrap_or(0);
    let items = rows
        .into_iter()
        .map(|row| {
            let content: String = row.get("content");
            ConversationMessageSearchItem {
                id: row.get("id"),
                role: row.get("role"),
                snippet: build_search_snippet(&content, &trimmed_q),
                content,
                created_at: row.get("created_at"),
                bookmarked: row.get("bookmarked"),
            }
        })
        .collect();

    Ok(Json(ConversationMessageSearchResponse {
        items,
        total_matches,
    }))
}

/// Sets or clears the keepsake bookmark flag stored in `chat_messages.metadata`.
#[utoipa::path(
    patch,
    path = "/api/v1/conversations/{conversation_id}/messages/{message_id}/bookmark",
    tag = "chat",
    params(
        ("conversation_id" = Uuid, Path, description = "Conversation id"),
        ("message_id" = Uuid, Path, description = "Message id"),
    ),
    request_body = MessageBookmarkRequest,
    responses(
        (status = 200, description = "Updated message with bookmark state", body = StoredMessageResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Conversation or message not found", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn set_message_bookmark(
    Path((conversation_id, message_id)): Path<(Uuid, Uuid)>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<MessageBookmarkRequest>,
) -> Result<Json<StoredMessageResponse>, ApiError> {
    let pool = db_pool(&state)?;
    let owns_conversation = sqlx::query_scalar::<_, bool>(
        "SELECT EXISTS(SELECT 1 FROM conversations WHERE id = $1 AND user_id = $2)",
    )
    .bind(conversation_id)
    .bind(user.id)
    .fetch_one(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to verify conversation ownership"))?;
    if !owns_conversation {
        return Err(ApiError::not_found("Conversation not found"));
    }

    let row = sqlx::query_as::<_, StoredMessageRow>(bookmark_update_sql())
        .bind(message_id)
        .bind(conversation_id)
        .bind(body.bookmarked)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to update message bookmark"))?
        .ok_or_else(|| ApiError::not_found("Message not found"))?;

    response_from_row(row).map(Json)
}

/// Lists bookmarked messages in a conversation ordered newest-first.
#[utoipa::path(
    get,
    path = "/api/v1/conversations/{conversation_id}/bookmarks",
    tag = "chat",
    params(
        ("conversation_id" = Uuid, Path, description = "Conversation id"),
        ConversationBookmarksQuery
    ),
    responses(
        (status = 200, description = "Bookmarked messages ordered newest-first", body = ConversationBookmarksResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Conversation not found", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn list_bookmarked_messages(
    Path(conversation_id): Path<Uuid>,
    Query(query): Query<ConversationBookmarksQuery>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<ConversationBookmarksResponse>, ApiError> {
    let limit = normalize_bookmarks_limit(query.limit);
    let pool = db_pool(&state)?;
    let active_head = sqlx::query_scalar::<_, Option<Uuid>>(
        "SELECT active_message_id FROM conversations WHERE id = $1 AND user_id = $2",
    )
    .bind(conversation_id)
    .bind(user.id)
    .fetch_optional(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to verify conversation ownership"))?
    .ok_or_else(|| ApiError::not_found("Conversation not found"))?;

    let Some(head_id) = active_head else {
        return Ok(Json(ConversationBookmarksResponse { items: Vec::new() }));
    };

    let rows = sqlx::query_as::<_, StoredMessageRow>(list_bookmarks_sql())
        .bind(conversation_id)
        .bind(head_id)
        .bind(limit)
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load bookmarked messages"))?;

    let items = rows
        .into_iter()
        .map(response_from_row)
        .collect::<Result<Vec<_>, _>>()?;

    Ok(Json(ConversationBookmarksResponse { items }))
}

/// Exports the active branch of a single conversation as Markdown or JSON.
#[utoipa::path(
    get,
    path = "/api/v1/conversations/{conversation_id}/export",
    tag = "conversations",
    params(
        ("conversation_id" = Uuid, Path, description = "Conversation id"),
        ConversationExportQuery
    ),
    responses(
        (status = 200, description = "Exported conversation payload", body = ConversationExportResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Conversation not found", body = ErrorBody),
        (status = 422, description = "Unsupported export format", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn export_conversation(
    Path(conversation_id): Path<Uuid>,
    Query(query): Query<ConversationExportQuery>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<ConversationExportResponse>, ApiError> {
    let format = parse_export_format(query.format.as_deref())?;
    let pool = db_pool(&state)?;
    let meta_row = sqlx::query(export_conversation_meta_sql())
        .bind(conversation_id)
        .bind(user.id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load conversation for export"))?
        .ok_or_else(|| ApiError::not_found("Conversation not found"))?;

    let meta = ExportConversationMeta {
        id: meta_row.get("id"),
        title: meta_row.get("title"),
        character_name: meta_row.get("character_name"),
        user_profile_name: meta_row.get("user_profile_name"),
        created_at: meta_row.get("created_at"),
        updated_at: meta_row.get("updated_at"),
    };
    let active_head: Option<Uuid> = meta_row.get("active_message_id");

    let messages: Vec<ExportMessageItem> = if let Some(head_id) = active_head {
        let rows = sqlx::query(export_active_messages_sql())
            .bind(conversation_id)
            .bind(head_id)
            .fetch_all(pool)
            .await
            .map_err(|_| ApiError::internal("Failed to load conversation messages for export"))?;
        rows.into_iter()
            .filter_map(|row| {
                let parts: Value = row.get("parts");
                let content = extract_export_text_from_parts(&parts);
                let status: String = row.get("status");
                if status == "cancelled" && content.trim().is_empty() {
                    return None;
                }
                let metadata: Value = row.get("metadata");
                let bookmarked = metadata
                    .get("bookmarked")
                    .and_then(Value::as_bool)
                    .unwrap_or(false);
                Some(ExportMessageItem {
                    id: row.get("id"),
                    role: row.get("role"),
                    content,
                    created_at: row.get("created_at"),
                    status,
                    bookmarked,
                })
            })
            .collect()
    } else {
        Vec::new()
    };

    let exported_at = Utc::now();
    let title_for_file = meta
        .title
        .as_deref()
        .map(str::trim)
        .filter(|value| !value.is_empty())
        .unwrap_or(&meta.character_name);
    let filename = sanitize_export_filename(title_for_file, meta.id, format);
    let content = match format {
        "json" => format_export_json(&meta, &messages, exported_at)?,
        _ => format_export_markdown(&meta, &messages, exported_at),
    };
    let message_count = i64::try_from(messages.len()).unwrap_or(i64::MAX);

    Ok(Json(ConversationExportResponse {
        filename,
        format: format.to_string(),
        message_count,
        content,
    }))
}

#[cfg(test)]
mod tests {
    use axum::{
        Json,
        extract::{Path, Query, State},
        http::StatusCode,
    };
    use chrono::{DateTime, Utc};
    use futures_util::StreamExt;
    use serde_json::{Value, json};
    use tokio::sync::mpsc;
    use uuid::Uuid;

    use crate::BackendRuntimeError;

    use super::{
        ConversationCreateRequest, ConversationRow, ConversationUpdateRequest, ConversationsQuery,
        ImportBranchSibling, ImportExistingMessage, ImportedChatMessage, MessagePromptRow,
        NullablePatchField, active_conversation_count_for_profile_query,
        active_conversation_lookup_query, assistant_stream_channel_response,
        assistant_stream_frame, chat_import_branch_siblings_query,
        chat_import_existing_active_messages_query, chat_import_insert_message_query,
        chat_import_update_head_query, chat_import_update_parent_query, chat_memory_recall_request,
        chat_prompt_template_resolution_query, chat_template_sections_from_rendered,
        chat_template_variable_context, compose_chat_generation_prompt, conversation_create_fields,
        conversation_delete_inventory_query, conversation_detail_query, conversation_row_from_pg,
        conversation_update_fields, create_conversation, create_conversation_query,
        delete_conversation, delete_conversation_query, delete_relationship_mental_model,
        expected_import_extension, get_conversation, list_conversations,
        list_conversations_base_query, message_history_prompt_rows_query, normalized_import_format,
        nullable_string_value, nullable_uuid_value, owned_conversation_lock_query,
        parse_import_datetime, parse_lobehub_import, parse_sillytavern_import,
        plan_chat_import_merge, relationship_mental_model_request, response_from_conversation_row,
        update_conversation, update_conversation_returning_select_suffix,
    };
    use crate::{
        app::AppState,
        conversation_read_contracts,
        hindsight::{HindsightError, HindsightPort},
        public_api::middleware::AuthUser,
        public_api::prompts::{RenderPreviewInputBlock, render_preview_prep_response},
    };
    use async_trait::async_trait;
    use std::sync::{Arc, Mutex};

    fn sample_user() -> AuthUser {
        AuthUser {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000004011").expect("uuid should parse"),
            email: "conversations@example.com".to_string(),
            username: "conversations".to_string(),
            timezone: "Asia/Shanghai".to_string(),
            display_settings: json!({}),
            status: "active".to_string(),
            role: "user".to_string(),
            last_online_at: Some(Utc::now()),
        }
    }

    #[test]
    fn backend_message_start_conflict_remains_http_conflict() {
        let error = super::map_backend_message_start_error(BackendRuntimeError::Conflict(
            "Parent message is no longer active".to_string(),
        ));

        assert_eq!(error.status, StatusCode::CONFLICT);
        assert_eq!(error.detail, "Parent message is no longer active");
    }

    #[test]
    fn assistant_stream_frames_preserve_data_parts_and_finish_state() {
        let mut seq = 0;
        let start = assistant_stream_frame(
            &mut seq,
            "message_start",
            json!({"message_id": "message-1"}),
        );
        assert!(start.starts_with("id: 1\nevent: message_start\ndata: "));
        assert!(start.contains("\"protocol_version\":1"));
        let memory =
            assistant_stream_frame(&mut seq, "memory_recall", json!({"status": "running"}));
        assert!(memory.starts_with("id: 2\nevent: memory_recall\ndata: "));
        let done = assistant_stream_frame(
            &mut seq,
            "done",
            json!({"finishReason": "error", "usage": {"inputTokens": 0, "outputTokens": 0}}),
        );
        assert!(done.starts_with("id: 3\nevent: done\ndata: "));
        assert!(done.ends_with("\n\n"));
        assert_eq!(seq, 3);
    }

    #[test]
    fn assistant_stream_unknown_events_fail_explicitly() {
        let mut seq = 0;
        let frame = assistant_stream_frame(&mut seq, "unexpected", json!({}));
        assert!(frame.starts_with("id: 1\nevent: error\ndata: "));
        assert!(frame.contains("Unsupported assistant stream event"));
    }

    #[tokio::test]
    async fn assistant_stream_channel_yields_before_sender_closes() {
        let (sender, receiver) = mpsc::channel(1);
        let response = assistant_stream_channel_response(StatusCode::OK, receiver);
        let mut body = response.into_body().into_data_stream();
        sender
            .send("id: 1\nevent: heartbeat\ndata: {}\n\n".to_string())
            .await
            .expect("stream receiver should remain open");

        let chunk = tokio::time::timeout(std::time::Duration::from_secs(1), body.next())
            .await
            .expect("first SSE frame must not wait for channel close")
            .expect("stream should yield a frame")
            .expect("stream frame should be readable");

        assert_eq!(chunk, "id: 1\nevent: heartbeat\ndata: {}\n\n");
        assert!(!sender.is_closed());
    }

    #[test]
    fn chat_prompt_reports_the_exact_system_and_message_breakdown() {
        let prompt = compose_chat_generation_prompt(
            &[MessagePromptRow {
                role: "user".to_string(),
                content: "Hello".to_string(),
            }],
            Some("Alice likes tea"),
            true,
            None,
            None,
        );

        assert_eq!(
            prompt.rendered,
            "Continue the conversation as the assistant.\nPreserve the established tone and respond to the latest user turn.\n\n[Related Memories]\nAlice likes tea\n\n[Conversation]\n[user] Hello\n[latest_user_input] User sent media or a sticker attachment."
        );
        assert_eq!(prompt.context_usage.system_tokens, 17);
        assert_eq!(prompt.context_usage.tools_tokens, 0);
        assert_eq!(prompt.context_usage.messages_tokens, 16);
        assert_eq!(prompt.context_usage.total_prompt_tokens, 33);
        assert_eq!(
            prompt.context_usage.total_prompt_tokens,
            prompt.rendered.split_whitespace().count()
        );
        assert_eq!(
            prompt.context_usage.estimation_mode,
            "rust_prompt_whitespace_estimate"
        );
    }

    #[test]
    fn chat_memory_recall_uses_hindsight_source_facts_options_object() {
        let request = chat_memory_recall_request("hello");

        assert_eq!(request["query"], "hello");
        assert!(request["include"]["source_facts"].is_object());
    }

    #[test]
    fn relationship_mental_model_is_scoped_to_one_user_identity() {
        let profile_id = Uuid::parse_str("00000000-0000-4000-8000-000000004099").unwrap();
        let request = relationship_mental_model_request(&super::ConversationStreamContext {
            id: Uuid::new_v4(),
            character_id: Uuid::new_v4(),
            character_name: "Magi".to_string(),
            user_profile_id: profile_id,
            user_profile_name: "Alice".to_string(),
            memory_enabled: true,
            model_preset_id: Some(Uuid::new_v4()),
            generation_temperature: Some(0.0),
            generation_top_p: None,
            generation_top_k: None,
            generation_presence_penalty: None,
            generation_frequency_penalty: None,
            generation_seed: None,
            generation_max_tokens: 128,
            reasoning_effort: None,
            generation_reasoning_budget: None,
            generation_reasoning_enabled: None,
            generation_response_format: None,
            generation_parallel_tool_calls: None,
            thinking_mode: "auto".to_string(),
            user_timezone: "UTC".to_string(),
            chat_scheme_id: None,
            prompt_template_id: None,
        });

        assert_eq!(request["id"], format!("relationship-{profile_id}"));
        assert_eq!(request["tags"], json!([format!("profile:{profile_id}")]));
        assert_eq!(request["trigger"]["refresh_after_consolidation"], true);
    }

    fn template_block(
        role: &str,
        content: &str,
        enabled: bool,
        order_no: i32,
    ) -> RenderPreviewInputBlock {
        RenderPreviewInputBlock {
            block_id: Uuid::new_v4(),
            role: role.to_string(),
            title: format!("{role} block"),
            content: content.to_string(),
            enabled,
            order_no,
        }
    }

    #[test]
    fn chat_prompt_uses_bound_template_blocks_with_substituted_variables() {
        let history = [
            MessagePromptRow {
                role: "user".to_string(),
                content: "hi".to_string(),
            },
            MessagePromptRow {
                role: "assistant".to_string(),
                content: "hello there".to_string(),
            },
        ];
        let blocks = vec![
            template_block(
                "system",
                "You are {{system.character_name}} talking to {{user.username}}.",
                true,
                0,
            ),
            template_block("system", "disabled block must not render", false, 1),
            template_block("user", "Current input: {{chat.current_input}}", true, 2),
        ];
        let variable_context = chat_template_variable_context(
            "Magi",
            std::collections::HashMap::from([("date".to_string(), "2026-08-22".to_string())]),
            std::collections::HashMap::from([("username".to_string(), "alice".to_string())]),
            &blocks,
            &history,
            "how are you?",
            Some("Alice likes tea"),
            None,
        );
        let rendered = render_preview_prep_response(
            blocks,
            variable_context,
            &std::collections::HashMap::new(),
        );
        let sections = chat_template_sections_from_rendered(rendered.rendered_blocks);

        let prompt = compose_chat_generation_prompt(
            &history,
            Some("Alice likes tea"),
            false,
            Some(&sections),
            None,
        );

        assert_eq!(
            prompt.rendered,
            "You are Magi talking to alice.\n\n[Related Memories]\nAlice likes tea\n\n[Conversation]\n[user] hi\n[assistant] hello there\n\n[user]\nCurrent input: how are you?"
        );
        assert!(!prompt.rendered.contains("Continue the conversation"));
        assert!(!prompt.rendered.contains("disabled block"));
        assert_eq!(
            prompt.context_usage.total_prompt_tokens,
            prompt.rendered.split_whitespace().count()
        );
    }

    #[test]
    fn chat_prompt_falls_back_to_hardcoded_system_when_template_has_no_system_blocks() {
        let history = [MessagePromptRow {
            role: "user".to_string(),
            content: "hi".to_string(),
        }];
        let blocks = vec![template_block(
            "user",
            "Current input: {{chat.current_input}}",
            true,
            0,
        )];
        let variable_context = chat_template_variable_context(
            "Magi",
            std::collections::HashMap::new(),
            std::collections::HashMap::new(),
            &blocks,
            &history,
            "hi",
            None,
            None,
        );
        let rendered = render_preview_prep_response(
            blocks,
            variable_context,
            &std::collections::HashMap::new(),
        );
        let sections = chat_template_sections_from_rendered(rendered.rendered_blocks);

        let prompt = compose_chat_generation_prompt(&history, None, false, Some(&sections), None);

        assert!(
            prompt.rendered.starts_with(
                "Continue the conversation as the assistant.\nPreserve the established tone and respond to the latest user turn."
            )
        );
        assert!(prompt.rendered.contains("\n\n[user]\nCurrent input: hi"));
    }

    #[test]
    fn chat_template_context_supplies_runtime_variables() {
        let history = [
            MessagePromptRow {
                role: "user".to_string(),
                content: "one".to_string(),
            },
            MessagePromptRow {
                role: "assistant".to_string(),
                content: "two".to_string(),
            },
            MessagePromptRow {
                role: "user".to_string(),
                content: "three".to_string(),
            },
        ];
        let blocks = vec![template_block(
            "system",
            "Recent: {{chat.recent_messages(count=2)}}",
            true,
            0,
        )];

        let context = chat_template_variable_context(
            "Magi",
            std::collections::HashMap::from([("date".to_string(), "2026-08-22".to_string())]),
            std::collections::HashMap::from([("username".to_string(), "alice".to_string())]),
            &blocks,
            &history,
            "three",
            Some("Alice likes tea"),
            None,
        );

        assert_eq!(context["system"]["character_name"], "Magi");
        assert_eq!(context["system"]["date"], "2026-08-22");
        assert_eq!(context["user"]["username"], "alice");
        assert_eq!(context["chat"]["current_input"], "three");
        assert_eq!(
            context["chat"]["recent_messages"],
            "[assistant] two\n[user] three"
        );
        assert_eq!(context["memory"]["chat_hits"], "Alice likes tea");
        // Catalog variables the runtime cannot supply yet are seeded empty so
        // they render as "" instead of leaking raw placeholders.
        assert_eq!(context["memory"]["structured_hits"], "");
        assert_eq!(context["chat"]["recent_summary"], "");
        assert_eq!(context["calendar"]["today_anniversaries"], "");
        assert_eq!(context["calendar"]["upcoming_anniversaries"], "");
    }

    #[test]
    fn chat_prompt_supports_dual_mode_calendar_injection_without_duplication() {
        let history = [MessagePromptRow {
            role: "user".to_string(),
            content: "早安".to_string(),
        }];
        let calendar = super::CalendarPromptContext {
            today_anniversaries: "相识纪念日（第 2 周年）".to_string(),
            upcoming_anniversaries: "后天（01月01日）：元旦".to_string(),
        };

        // 1. 模板未显式引用 calendar.*：自动在 system 末尾附加温和提醒
        let plain_blocks = vec![template_block(
            "system",
            "你是{{system.character_name}}。",
            true,
            0,
        )];
        assert!(!super::blocks_reference_calendar_variables(&plain_blocks));
        let plain_ctx = chat_template_variable_context(
            "小满",
            std::collections::HashMap::new(),
            std::collections::HashMap::new(),
            &plain_blocks,
            &history,
            "早安",
            None,
            Some(&calendar),
        );
        let plain_rendered = render_preview_prep_response(
            plain_blocks,
            plain_ctx,
            &std::collections::HashMap::new(),
        );
        let plain_sections = chat_template_sections_from_rendered(plain_rendered.rendered_blocks);
        let auto_reminder = calendar.gentle_reminder_block();
        let auto_prompt = compose_chat_generation_prompt(
            &history,
            None,
            false,
            Some(&plain_sections),
            auto_reminder.as_deref(),
        );
        assert!(auto_prompt.rendered.contains("【重要日期提醒】"));
        assert!(auto_prompt.rendered.contains("相识纪念日（第 2 周年）"));
        assert!(auto_prompt.rendered.contains("后天（01月01日）：元旦"));

        // 2. 模板已显式引用 {{calendar.today_anniversaries}}：按模板位置渲染，不重复注入兜底段
        let custom_blocks = vec![template_block(
            "system",
            "你是{{system.character_name}}。今天纪念日：{{calendar.today_anniversaries}}",
            true,
            0,
        )];
        assert!(super::blocks_reference_calendar_variables(&custom_blocks));
        let custom_ctx = chat_template_variable_context(
            "小满",
            std::collections::HashMap::new(),
            std::collections::HashMap::new(),
            &custom_blocks,
            &history,
            "早安",
            None,
            Some(&calendar),
        );
        let custom_rendered = render_preview_prep_response(
            custom_blocks,
            custom_ctx,
            &std::collections::HashMap::new(),
        );
        let custom_sections = chat_template_sections_from_rendered(custom_rendered.rendered_blocks);
        let custom_prompt =
            compose_chat_generation_prompt(&history, None, false, Some(&custom_sections), None);
        assert!(
            custom_prompt
                .rendered
                .contains("今天纪念日：相识纪念日（第 2 周年）")
        );
        assert!(!custom_prompt.rendered.contains("【重要日期提醒】"));
    }

    #[test]
    fn chat_template_resolution_query_encodes_binding_fallback_chain() {
        let query = chat_prompt_template_resolution_query();

        assert!(query.contains("FROM prompt_templates t"));
        assert!(query.contains("t.user_id = $2 AND t.scope = 'chat'"));
        assert!(query.contains("FROM prompt_schemes s"));
        assert!(query.contains("s.id = $1"));
        assert!(query.contains("$3"));
        assert!(query.contains("d.is_default"));
        assert!(query.contains("dt.is_default"));
        assert!(query.contains("COALESCE"));
    }

    fn ts(value: &str) -> DateTime<Utc> {
        DateTime::parse_from_rfc3339(value)
            .expect("timestamp should parse")
            .with_timezone(&Utc)
    }

    fn sample_conversation() -> ConversationRow {
        ConversationRow {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000000010").expect("uuid should parse"),
            created_at: ts("2026-01-01T00:00:00Z"),
            updated_at: ts("2026-01-01T00:00:00Z"),
            character_id: Uuid::parse_str("00000000-0000-0000-0000-000000000001")
                .expect("uuid should parse"),
            title: Some("Test Conversation".to_string()),
            status: "active".to_string(),
            user_profile_id: Uuid::parse_str("00000000-0000-0000-0000-000000000050")
                .expect("uuid should parse"),
            user_profile_name: Some("Default Profile".to_string()),
            last_message_content: Some("Hello from last message".to_string()),
            message_count: 3,
            model_preset_id: Some(Uuid::new_v4()),
            preset_name: Some("Default Chat".to_string()),
            provider: Some("openai".to_string()),
            model: Some("gpt-5.6-terra".to_string()),
            temperature: None,
            top_p: None,
            top_k: None,
            presence_penalty: None,
            frequency_penalty: None,
            seed: None,
            max_tokens: 4096,
            reasoning_effort: None,
            reasoning_budget: None,
            reasoning_enabled: None,
            response_format: None,
            parallel_tool_calls: None,
            thinking_mode: "auto".to_string(),
            model_configuration_invalidated_at: None,
            model_available: true,
        }
    }

    #[test]
    fn prompt_history_query_scopes_effective_active_ancestor_shape() {
        let query = message_history_prompt_rows_query();

        assert!(query.contains("WITH RECURSIVE effective_active_messages"));
        assert!(query.contains("conversation.active_message_id"));
        assert!(query.contains("JOIN chat_messages root"));
        assert!(query.contains("child.parent_id = parent.id"));
        assert!(query.contains("parent.conversation_id = child.conversation_id"));
        assert!(query.contains("deleted_at IS NULL"));
        assert!(query.contains("jsonb_array_elements(active.parts)"));
        assert!(query.contains("part->>'type' = 'text'"));
        assert!(query.contains("ORDER BY active.created_at"));
    }

    #[test]
    fn conversation_public_handler_prep_matches_read_contract_shape() {
        let contract = conversation_read_contracts().list_response[0].clone();
        let response = response_from_conversation_row(sample_conversation())
            .expect("conversation response should materialize");

        assert_eq!(response.id.to_string(), contract.id);
        assert_eq!(response.character_id.to_string(), contract.character_id);
        assert_eq!(response.title, contract.title);
        assert_eq!(response.user_profile_name, contract.user_profile_name);
        assert_eq!(response.last_message_content, contract.last_message_content);
        assert_eq!(response.message_count, i64::from(contract.message_count));
    }

    #[test]
    fn conversation_public_handler_prep_names_read_only_query_shape() {
        let joined = format!(
            "{} {}",
            list_conversations_base_query(),
            conversation_detail_query()
        );

        assert!(joined.contains("FROM conversations"));
        assert!(joined.contains("JOIN user_profiles"));
        assert!(joined.contains("LEFT JOIN LATERAL"));
        assert!(joined.contains("LEFT(active_stats.last_message_content, 100)"));
        assert!(joined.contains("FROM chat_messages"));
        assert!(joined.contains("WITH RECURSIVE effective_active_messages"));
        assert!(joined.contains("root.id = c.active_message_id"));
        assert!(joined.contains("child.parent_id = parent.id"));
        assert!(!joined.contains("INSERT"));
        assert!(!joined.contains("UPDATE"));
        assert!(!joined.contains("DELETE"));
    }

    #[test]
    fn conversation_summary_queries_use_only_effective_active_message_chains() {
        let queries = [
            list_conversations_base_query(),
            conversation_detail_query(),
            update_conversation_returning_select_suffix(),
        ];

        for query in queries {
            assert!(query.contains("WITH RECURSIVE effective_active_messages"));
            assert!(query.contains("root.id = c.active_message_id"));
            assert!(query.contains("root.conversation_id = c.id"));
            assert!(query.contains("root.deleted_at IS NULL"));
            assert!(query.contains("child.parent_id = parent.id"));
            assert!(query.contains("parent.conversation_id = child.conversation_id"));
            assert!(query.contains("parent.deleted_at IS NULL"));
            assert!(query.contains("jsonb_array_elements(active.parts)"));
            assert!(query.contains("ORDER BY active.created_at DESC, active.id DESC LIMIT 1"));
            assert!(query.contains("COUNT(*)::BIGINT FROM effective_active_messages"));
        }
    }

    #[test]
    fn conversation_update_returns_active_head_for_summary_lateral() {
        let suffix = update_conversation_returning_select_suffix();
        let returning_projection = suffix
            .split(
                ") \
     SELECT",
            )
            .next()
            .expect("update suffix should contain the returning projection");

        assert!(returning_projection.contains("active_message_id"));
    }

    #[test]
    fn conversation_create_fields_match_current_exclude_unset_for_optional_nulls() {
        let character_id = "00000000-0000-0000-0000-000000000001";
        let omitted: ConversationCreateRequest =
            serde_json::from_value(json!({ "character_id": character_id }))
                .expect("omitted optional fields should parse");
        assert_eq!(conversation_create_fields(&omitted), vec!["character_id"]);
        assert_eq!(omitted.title, NullablePatchField::Missing);
        assert_eq!(omitted.user_profile_id, NullablePatchField::Missing);

        let explicit_nulls: ConversationCreateRequest = serde_json::from_value(json!({
            "character_id": character_id,
            "title": null,
            "user_profile_id": null
        }))
        .expect("explicit null optional fields should parse");
        assert_eq!(
            conversation_create_fields(&explicit_nulls),
            vec!["character_id", "title", "user_profile_id"]
        );
        assert_eq!(explicit_nulls.title, NullablePatchField::Null);
        assert_eq!(explicit_nulls.user_profile_id, NullablePatchField::Null);
        assert_eq!(nullable_string_value(&explicit_nulls.title), None);
        assert_eq!(nullable_uuid_value(&explicit_nulls.user_profile_id), None);

        let profile_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000050").expect("uuid should parse");
        let values: ConversationCreateRequest = serde_json::from_value(json!({
            "character_id": character_id,
            "title": "A new chat",
            "user_profile_id": profile_id
        }))
        .expect("value optional fields should parse");
        assert_eq!(
            conversation_create_fields(&values),
            vec!["character_id", "title", "user_profile_id"]
        );
        assert_eq!(
            nullable_string_value(&values.title).as_deref(),
            Some("A new chat")
        );
        assert_eq!(
            nullable_uuid_value(&values.user_profile_id),
            Some(profile_id)
        );
    }

    #[test]
    fn conversation_update_fields_distinguish_missing_null_and_value() {
        let omitted: ConversationUpdateRequest =
            serde_json::from_value(json!({})).expect("empty patch should parse");
        assert!(conversation_update_fields(&omitted).is_empty());
        assert_eq!(omitted.title, NullablePatchField::Missing);
        assert_eq!(omitted.status, NullablePatchField::Missing);
        assert_eq!(omitted.user_profile_id, NullablePatchField::Missing);

        let explicit_nulls: ConversationUpdateRequest = serde_json::from_value(json!({
            "title": null,
            "user_profile_id": null
        }))
        .expect("null patch should parse");
        assert_eq!(
            conversation_update_fields(&explicit_nulls),
            vec!["title", "user_profile_id"]
        );
        assert_eq!(explicit_nulls.title, NullablePatchField::Null);
        assert_eq!(explicit_nulls.user_profile_id, NullablePatchField::Null);

        let values: ConversationUpdateRequest = serde_json::from_value(json!({
            "status": "archived"
        }))
        .expect("value patch should parse");
        assert_eq!(conversation_update_fields(&values), vec!["status"]);
        assert_eq!(
            values.status,
            NullablePatchField::Value("archived".to_string())
        );
    }

    #[test]
    fn conversation_write_queries_stay_scoped_to_conversation_create_update_only() {
        let create_query = create_conversation_query();
        let joined = format!(
            "{} {}",
            create_query,
            update_conversation_returning_select_suffix()
        );

        assert!(joined.contains("INSERT INTO conversations"));
        assert!(joined.contains("'active'"));
        assert!(joined.contains("RETURNING id, created_at, updated_at"));
        assert!(joined.contains("COUNT(*)::BIGINT FROM effective_active_messages"));
        assert!(create_query.contains("FROM ai_characters"));
        assert!(create_query.contains("id = $3"));
        assert!(create_query.contains("user_id = $2"));
        assert!(!joined.contains("DELETE"));
        assert!(!joined.contains("INSERT INTO messages"));
        assert!(!joined.contains("UPDATE messages"));
        assert!(!joined.contains("branches/switch"));
        assert!(!joined.contains("regenerate"));
    }

    #[test]
    fn conversation_sampling_projection_keeps_columns_decoded_by_conversation_row_from_pg() {
        // Regression guard for the 0.5.0 create-conversation 500: migration 0014 added
        // presence_penalty/frequency_penalty/seed, but projections silently dropped them and
        // `conversation_row_from_pg` panicked on the missing column. Every query that feeds
        // that decoder must project all three.
        for query in [
            list_conversations_base_query(),
            conversation_detail_query(),
            create_conversation_query().to_string(),
            update_conversation_returning_select_suffix(),
        ] {
            for column in ["presence_penalty", "frequency_penalty", "seed"] {
                assert!(
                    query.contains(column),
                    "conversation projection must include {column}: {query}"
                );
            }
        }
    }

    /// Database URL for the conversation sampling regression test.
    ///
    /// `DATABASE_URL` is read first because that is the variable CI exports for
    /// the isolated `blackbox_test` database; `BLACKBOX_TEST_DATABASE_URL` stays
    /// as the explicit override the other database-backed tests document. There
    /// is deliberately no hardcoded fallback and no skip path: a missing or
    /// unreachable database has to fail the test instead of reporting success
    /// for a test that never ran.
    fn conversation_sampling_test_database_url() -> String {
        std::env::var("DATABASE_URL")
            .or_else(|_| std::env::var("BLACKBOX_TEST_DATABASE_URL"))
            .expect(
                "conversation sampling test requires DATABASE_URL or BLACKBOX_TEST_DATABASE_URL",
            )
    }

    async fn conversation_sampling_test_pool() -> sqlx::PgPool {
        let url = conversation_sampling_test_database_url();
        sqlx::postgres::PgPoolOptions::new()
            .max_connections(4)
            .connect(&url)
            .await
            .expect("conversation sampling test database must be reachable")
    }

    async fn insert_conversation_sampling_fixture(pool: &sqlx::PgPool) -> (Uuid, Uuid, Uuid) {
        let user_id = Uuid::new_v4();
        let character_id = Uuid::new_v4();
        let profile_id = Uuid::new_v4();
        sqlx::query(
            "INSERT INTO users (id, email, password_hash, username, timezone, status) \
             VALUES ($1, $2, 'x', $3, 'UTC', 'active')",
        )
        .bind(user_id)
        .bind(format!("conversation-sampling-{user_id}@example.com"))
        .bind(format!("conversation-sampling-{user_id}"))
        .execute(pool)
        .await
        .expect("test user should insert");
        sqlx::query(
            "INSERT INTO ai_characters (id, user_id, name, is_default) \
             VALUES ($1, $2, 'Sampling Regression', FALSE)",
        )
        .bind(character_id)
        .bind(user_id)
        .execute(pool)
        .await
        .expect("test character should insert");
        sqlx::query(
            "INSERT INTO user_profiles (id, user_id, username, is_default) \
             VALUES ($1, $2, 'Sampling Profile', FALSE)",
        )
        .bind(profile_id)
        .bind(user_id)
        .execute(pool)
        .await
        .expect("test user profile should insert");
        // Create copies the per-task sampling defaults into the conversation row.
        sqlx::query(
            "INSERT INTO user_model_profiles \
             (id, user_id, task_type, model_preset_id, temperature, top_p, top_k, \
              presence_penalty, frequency_penalty, seed, max_tokens) \
             VALUES ($1, $2, 'main_chat', NULL, 0.7, 0.9, 40, 0.25, 0.5, 12345, 512)",
        )
        .bind(Uuid::new_v4())
        .bind(user_id)
        .execute(pool)
        .await
        .expect("test user model profile should insert");
        (user_id, character_id, profile_id)
    }

    async fn cleanup_conversation_sampling_user(pool: &sqlx::PgPool, user_id: Uuid) {
        sqlx::query("DELETE FROM users WHERE id = $1")
            .bind(user_id)
            .execute(pool)
            .await
            .expect("test user cleanup should succeed");
    }

    #[tokio::test]
    async fn conversation_sampling_columns_survive_create_list_detail_and_update_sql() {
        let pool = conversation_sampling_test_pool().await;
        let (user_id, character_id, profile_id) = insert_conversation_sampling_fixture(&pool).await;
        let conversation_id = Uuid::new_v4();

        let created = sqlx::query(create_conversation_query())
            .bind(conversation_id)
            .bind(user_id)
            .bind(character_id)
            .bind(Option::<String>::None)
            .bind(profile_id)
            .fetch_optional(&pool)
            .await
            .expect("create conversation SQL must execute against the migrated schema")
            .expect("create conversation must return the inserted row");
        let created = response_from_conversation_row(conversation_row_from_pg(created))
            .expect("created conversation row must decode");
        assert_eq!(created.generation_config.presence_penalty, Some(0.25));
        assert_eq!(created.generation_config.frequency_penalty, Some(0.5));
        assert_eq!(created.generation_config.seed, Some(12345));

        let detail = sqlx::query(&conversation_detail_query())
            .bind(conversation_id)
            .bind(user_id)
            .fetch_optional(&pool)
            .await
            .expect("conversation detail SQL must execute")
            .expect("conversation detail must return the conversation");
        let detail = response_from_conversation_row(conversation_row_from_pg(detail))
            .expect("detail conversation row must decode");
        assert_eq!(detail.generation_config.presence_penalty, Some(0.25));
        assert_eq!(detail.generation_config.frequency_penalty, Some(0.5));
        assert_eq!(detail.generation_config.seed, Some(12345));

        let list_sql = format!(
            "{} $1 ORDER BY c.updated_at DESC, c.id DESC LIMIT 50",
            list_conversations_base_query()
        );
        let listed = sqlx::query(&list_sql)
            .bind(user_id)
            .fetch_all(&pool)
            .await
            .expect("list conversations SQL must execute");
        let listed = listed
            .into_iter()
            .map(conversation_row_from_pg)
            .find(|row| row.id == conversation_id)
            .expect("listed conversations must include the created row");
        let listed =
            response_from_conversation_row(listed).expect("listed conversation row must decode");
        assert_eq!(listed.generation_config.presence_penalty, Some(0.25));
        assert_eq!(listed.generation_config.frequency_penalty, Some(0.5));
        assert_eq!(listed.generation_config.seed, Some(12345));

        let update_sql = format!(
            "WITH updated AS ( UPDATE conversations SET presence_penalty = $3, \
             frequency_penalty = $4, seed = $5, updated_at = NOW() \
             WHERE id = $1 AND user_id = $2{}",
            update_conversation_returning_select_suffix()
        );
        let updated = sqlx::query(&update_sql)
            .bind(conversation_id)
            .bind(user_id)
            .bind(0.75_f64)
            .bind(-0.5_f64)
            .bind(99_i64)
            .fetch_optional(&pool)
            .await
            .expect("update conversation SQL must execute")
            .expect("update conversation must return the updated row");
        let updated = response_from_conversation_row(conversation_row_from_pg(updated))
            .expect("updated conversation row must decode");
        assert_eq!(updated.generation_config.presence_penalty, Some(0.75));
        assert_eq!(updated.generation_config.frequency_penalty, Some(-0.5));
        assert_eq!(updated.generation_config.seed, Some(99));

        cleanup_conversation_sampling_user(&pool, user_id).await;
    }

    #[test]
    fn conversation_delete_queries_stay_scoped_and_collect_non_deleted_inventory() {
        let inventory_query = conversation_delete_inventory_query();
        let delete_query = delete_conversation_query();

        assert!(inventory_query.contains("FROM conversations c"));
        assert!(inventory_query.contains("c.user_profile_id"));
        assert!(inventory_query.contains("LEFT JOIN chat_messages m"));
        assert!(inventory_query.contains("m.deleted_at IS NULL"));
        assert!(inventory_query.contains("c.id = $1"));
        assert!(inventory_query.contains("c.user_id = $2"));
        assert_eq!(
            delete_query,
            "DELETE FROM conversations WHERE id = $1 AND user_id = $2"
        );
        assert!(!delete_query.contains("DELETE FROM messages"));
        assert!(!delete_query.contains("UPDATE messages"));
    }

    #[test]
    fn conversation_create_lookup_reuses_only_active_conversation_for_profile() {
        let lookup_query = active_conversation_lookup_query();

        assert!(lookup_query.contains("FROM conversations"));
        assert!(lookup_query.contains("user_id = $1"));
        assert!(lookup_query.contains("character_id = $2"));
        assert!(lookup_query.contains("user_profile_id = $3"));
        assert!(lookup_query.contains("status = 'active'"));
        assert!(lookup_query.contains("LIMIT 1"));
        // Reuse must never insert or mutate anything.
        assert!(!lookup_query.contains("INSERT"));
        assert!(!lookup_query.contains("UPDATE"));
        assert!(!lookup_query.contains("DELETE"));
    }

    #[test]
    fn conversation_delete_counts_remaining_active_conversations_for_profile() {
        let count_query = active_conversation_count_for_profile_query();

        assert!(count_query.contains("COUNT(*)::BIGINT FROM conversations"));
        assert!(count_query.contains("user_id = $1"));
        assert!(count_query.contains("character_id = $2"));
        assert!(count_query.contains("user_profile_id = $3"));
        assert!(count_query.contains("status = 'active'"));
    }

    #[derive(Debug, Clone, PartialEq, Eq)]
    struct RecordedHindsightRequest {
        method: String,
        bank_id: String,
        path: Vec<String>,
    }

    struct ScriptedHindsight {
        requests: Arc<Mutex<Vec<RecordedHindsightRequest>>>,
        error: Mutex<Option<HindsightError>>,
    }

    impl ScriptedHindsight {
        fn succeeding() -> (Self, Arc<Mutex<Vec<RecordedHindsightRequest>>>) {
            Self::with_error(None)
        }

        fn with_error(
            error: Option<HindsightError>,
        ) -> (Self, Arc<Mutex<Vec<RecordedHindsightRequest>>>) {
            let requests = Arc::new(Mutex::new(Vec::new()));
            (
                Self {
                    requests: Arc::clone(&requests),
                    error: Mutex::new(error),
                },
                requests,
            )
        }
    }

    #[async_trait]
    impl HindsightPort for ScriptedHindsight {
        async fn health_ready(&self) -> Result<Value, HindsightError> {
            Ok(json!({"status": "healthy"}))
        }

        async fn bank_request(
            &self,
            method: reqwest::Method,
            bank_id: &str,
            path: &[&str],
            _query: &[(String, String)],
            _body: Option<Value>,
        ) -> Result<Value, HindsightError> {
            self.requests
                .lock()
                .expect("requests lock")
                .push(RecordedHindsightRequest {
                    method: method.to_string(),
                    bank_id: bank_id.to_string(),
                    path: path.iter().map(ToString::to_string).collect(),
                });
            match self.error.lock().expect("error lock").take() {
                Some(error) => Err(error),
                None => Ok(json!({"status": "deleted"})),
            }
        }
    }

    fn state_with_hindsight(hindsight: Arc<dyn HindsightPort>) -> AppState {
        let mut state = AppState::test_stub();
        state.hindsight = hindsight;
        state
    }

    #[tokio::test]
    async fn delete_relationship_mental_model_issues_scoped_hindsight_delete() {
        let (stub, requests) = ScriptedHindsight::succeeding();
        let state = state_with_hindsight(Arc::new(stub));
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000004011").expect("uuid");
        let character_id = Uuid::parse_str("00000000-0000-0000-0000-000000004012").expect("uuid");
        let profile_id = Uuid::parse_str("00000000-0000-0000-0000-000000004013").expect("uuid");

        delete_relationship_mental_model(&state, user_id, character_id, profile_id)
            .await
            .expect("successful delete should succeed");

        let requests = requests.lock().expect("requests lock");
        assert_eq!(requests.len(), 1);
        let request = &requests[0];
        assert_eq!(request.method, "DELETE");
        assert_eq!(
            request.bank_id,
            crate::hindsight::memory_bank_id(user_id, character_id)
        );
        assert_eq!(
            request.path,
            vec![
                "mental-models".to_string(),
                format!("relationship-{profile_id}")
            ]
        );
    }

    #[tokio::test]
    async fn delete_relationship_mental_model_treats_missing_model_as_success() {
        let (stub, _) = ScriptedHindsight::with_error(Some(HindsightError::Http {
            status: StatusCode::NOT_FOUND,
            detail: "Mental model not found".to_string(),
        }));
        let state = state_with_hindsight(Arc::new(stub));

        delete_relationship_mental_model(&state, Uuid::new_v4(), Uuid::new_v4(), Uuid::new_v4())
            .await
            .expect("404 should count as success");
    }

    #[tokio::test]
    async fn delete_relationship_mental_model_surfaces_other_failures_for_logging() {
        let (stub, _) = ScriptedHindsight::with_error(Some(HindsightError::Http {
            status: StatusCode::INTERNAL_SERVER_ERROR,
            detail: "hindsight blew up".to_string(),
        }));
        let state = state_with_hindsight(Arc::new(stub));

        let error = delete_relationship_mental_model(
            &state,
            Uuid::new_v4(),
            Uuid::new_v4(),
            Uuid::new_v4(),
        )
        .await
        .expect_err("non-404 failures must surface so the caller can log them");
        assert!(matches!(
            error,
            HindsightError::Http {
                status: StatusCode::INTERNAL_SERVER_ERROR,
                ..
            }
        ));
    }

    #[test]
    fn chat_import_format_and_queries_match_current_contract_scope() {
        assert_eq!(normalized_import_format(" SillyTavern "), "sillytavern");
        assert_eq!(expected_import_extension("sillytavern"), Some(".jsonl"));
        assert_eq!(expected_import_extension("lobehub"), Some(".json"));
        assert_eq!(expected_import_extension("unknown"), None);

        let joined = format!(
            "{} {} {} {} {} {}",
            owned_conversation_lock_query(),
            chat_import_existing_active_messages_query(),
            chat_import_branch_siblings_query(),
            chat_import_insert_message_query(),
            chat_import_update_parent_query(),
            chat_import_update_head_query()
        );
        assert!(joined.contains("id = $1 AND user_id = $2 FOR UPDATE"));
        assert!(joined.contains("WITH RECURSIVE active_path"));
        assert!(joined.contains("conversation.active_message_id"));
        assert!(joined.contains("child.parent_id = parent.id"));
        assert!(joined.contains("jsonb_array_elements(message.parts)"));
        assert!(joined.contains("ORDER BY message.created_at, message.id"));
        assert!(joined.contains("FOR UPDATE OF message"));
        assert!(joined.contains("FOR UPDATE OF sibling"));
        assert!(joined.contains("deleted_at IS NULL"));
        assert!(joined.contains("INSERT INTO chat_messages"));
        assert!(joined.contains("UPDATE chat_messages SET parent_id = $1"));
        assert!(joined.contains("active_message_id = $2"));
        assert!(joined.contains("format_version"));
        assert!(joined.contains("metadata"));
        assert!(!joined.contains("regen_group_id"));
        assert!(!joined.contains("is_active"));
        assert!(!joined.contains("stream_chat_response"));
        assert!(!joined.contains("regenerate"));
    }

    #[test]
    fn chat_import_datetime_parser_matches_current_supported_shapes() {
        assert_eq!(
            parse_import_datetime("1738885605200")
                .expect("numeric timestamp")
                .timestamp_millis(),
            1_738_885_605_200
        );
        assert_eq!(
            parse_import_datetime("2026-01-01T00:00:00Z")
                .expect("rfc3339 timestamp")
                .to_rfc3339(),
            "2026-01-01T00:00:00+00:00"
        );
        assert_eq!(
            parse_import_datetime("2026-01-01T00:00:00")
                .expect("naive timestamp")
                .to_rfc3339(),
            "2026-01-01T00:00:00+00:00"
        );
        assert!(parse_import_datetime("not-a-date").is_err());
    }

    #[test]
    fn parse_sillytavern_import_preserves_skips_thinking_metadata_and_swipes() {
        let raw = br#"{"user_name":"me"}
{"is_system":true,"mes":"system","send_date":"2026-01-01T00:00:00Z"}
{"is_user":true,"mes":" hello ","send_date":"2026-01-01T00:00:01Z"}
{"is_user":false,"mes":" answer ","send_date":"2026-01-01T00:00:02Z","extra":{"reasoning":" think ","model":"gpt"},"swipe_id":1,"swipes":["alt one"," answer ","alt two"]}
{"is_user":false,"mes":"   ","send_date":"2026-01-01T00:00:03Z"}
"#;
        let (messages, skipped) = parse_sillytavern_import(raw).expect("sillytavern parse");

        assert_eq!(skipped, 2);
        assert_eq!(messages.len(), 2);
        assert_eq!(messages[0].role, "user");
        assert_eq!(messages[0].content, "hello");
        assert_eq!(messages[1].role, "assistant");
        assert_eq!(messages[1].content, "answer");
        assert_eq!(messages[1].thinking.as_deref(), Some("think"));
        assert_eq!(
            messages[1].metadata,
            json!({"source": "sillytavern", "model": "gpt"})
        );
        assert_eq!(
            messages[1].swipe_alternatives,
            vec!["alt one".to_string(), "alt two".to_string()]
        );
    }

    #[test]
    fn parse_lobehub_import_preserves_skips_reasoning_and_metadata() {
        let raw = br#"{
  "version": "2.0",
  "messages": [
    {"role":"system","content":"ignored","createdAt":"2026-01-01T00:00:00Z"},
    {"role":"assistant","tools":[{"name":"search"}],"content":"","createdAt":"2026-01-01T00:00:01Z"},
    {"role":"user","content":" hi ","createdAt":"2026-01-01T00:00:02Z"},
    {"role":"assistant","content":" ok ","createdAt":"2026-01-01T00:00:03Z","reasoning":{"content":" chain "},"model":"model-a","provider":"openai"}
  ]
}"#;
        let (messages, skipped) = parse_lobehub_import(raw).expect("lobehub parse");

        assert_eq!(skipped, 2);
        assert_eq!(messages.len(), 2);
        assert_eq!(messages[0].role, "user");
        assert_eq!(messages[0].content, "hi");
        assert_eq!(messages[1].role, "assistant");
        assert_eq!(messages[1].thinking.as_deref(), Some("chain"));
        assert_eq!(
            messages[1].metadata,
            json!({"source": "lobehub", "model": "model-a", "provider": "openai"})
        );
    }

    #[test]
    fn chat_import_merge_plan_dedupes_offsets_swipes_and_repairs_parent_chain() {
        let e1 =
            Uuid::parse_str("00000000-0000-0000-0000-000000000101").expect("uuid should parse");
        let e2 =
            Uuid::parse_str("00000000-0000-0000-0000-000000000102").expect("uuid should parse");
        let branch_sibling =
            Uuid::parse_str("00000000-0000-0000-0000-000000000202").expect("uuid should parse");
        let existing = vec![
            ImportExistingMessage {
                id: e1,
                created_at: ts("2026-01-01T00:00:00Z"),
                parent_id: None,
                content: Some("hello".to_string()),
            },
            ImportExistingMessage {
                id: e2,
                created_at: ts("2026-01-01T00:00:03Z"),
                parent_id: Some(e1),
                content: Some("tail".to_string()),
            },
        ];
        let imported = vec![
            ImportedChatMessage {
                role: "user".to_string(),
                content: "hello".to_string(),
                created_at: ts("2026-01-01T00:00:00Z"),
                thinking: None,
                metadata: json!({"source": "sillytavern"}),
                swipe_alternatives: Vec::new(),
            },
            ImportedChatMessage {
                role: "assistant".to_string(),
                content: "middle".to_string(),
                created_at: ts("2026-01-01T00:00:00Z"),
                thinking: Some("thought".to_string()),
                metadata: json!({"source": "sillytavern", "model": "gpt"}),
                swipe_alternatives: vec!["middle alt".to_string()],
            },
        ];

        let plan = plan_chat_import_merge(
            &existing,
            &[ImportBranchSibling {
                id: branch_sibling,
                active_message_id: e1,
            }],
            imported,
        );

        assert_eq!(plan.skipped_count, 1);
        assert_eq!(plan.new_active_messages.len(), 1);
        assert_eq!(plan.swipe_extra_messages.len(), 1);
        let active = &plan.new_active_messages[0];
        assert_eq!(
            active.created_at,
            ts("2026-01-01T00:00:00Z") + chrono::Duration::microseconds(1)
        );
        assert_eq!(active.parent_id, Some(e1));
        assert!(active.branch_anchor_id.is_none());
        let swipe = &plan.swipe_extra_messages[0];
        assert_eq!(swipe.content, "middle alt");
        assert_eq!(swipe.parent_id, Some(e1));
        assert_eq!(swipe.branch_anchor_id, Some(active.id));
        assert_eq!(plan.existing_parent_updates, vec![(e2, Some(active.id))]);
        assert!(plan.existing_sibling_parent_updates.is_empty());
        assert_eq!(plan.active_head_id, Some(e2));
    }

    #[test]
    fn chat_import_merge_plan_never_repairs_descendants_outside_effective_chain() {
        let root = Uuid::from_u128(0x301);
        let active = Uuid::from_u128(0x302);
        let active_child = Uuid::from_u128(0x303);
        let inactive_sibling = Uuid::from_u128(0x304);
        let inactive_descendant = Uuid::from_u128(0x305);
        let existing = vec![
            ImportExistingMessage {
                id: root,
                created_at: ts("2026-01-01T00:00:00Z"),
                parent_id: None,
                content: Some("root".to_string()),
            },
            ImportExistingMessage {
                id: active,
                created_at: ts("2026-01-01T00:00:03Z"),
                parent_id: Some(root),
                content: Some("active".to_string()),
            },
            ImportExistingMessage {
                id: active_child,
                created_at: ts("2026-01-01T00:00:04Z"),
                parent_id: Some(active),
                content: Some("active child".to_string()),
            },
        ];
        let imported = vec![ImportedChatMessage {
            role: "user".to_string(),
            content: "inserted".to_string(),
            created_at: ts("2026-01-01T00:00:02Z"),
            thinking: None,
            metadata: json!({"source": "lobehub"}),
            swipe_alternatives: Vec::new(),
        }];

        let plan = plan_chat_import_merge(
            &existing,
            &[ImportBranchSibling {
                id: inactive_sibling,
                active_message_id: active,
            }],
            imported,
        );

        let inserted_id = plan.new_active_messages[0].id;
        assert_eq!(
            plan.existing_parent_updates,
            vec![(active, Some(inserted_id))]
        );
        assert_eq!(
            plan.existing_sibling_parent_updates,
            vec![(inactive_sibling, Some(inserted_id))]
        );
        assert_eq!(plan.active_head_id, Some(active_child));
        assert!(
            plan.existing_parent_updates
                .iter()
                .all(|(id, _)| *id != inactive_descendant)
        );
    }

    #[tokio::test]
    async fn list_conversations_valid_request_reaches_db_pool_boundary() {
        let err = list_conversations(
            Query(ConversationsQuery::default()),
            State(AppState::test_stub()),
            sample_user(),
        )
        .await
        .expect_err("valid request should reach db pool boundary while sidecar has no db pool");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn create_conversation_valid_request_reaches_db_pool_boundary() {
        let err = create_conversation(
            State(AppState::test_stub()),
            sample_user(),
            axum::http::HeaderMap::new(),
            Json(ConversationCreateRequest {
                character_id: Uuid::parse_str("00000000-0000-0000-0000-000000000001")
                    .expect("uuid should parse"),
                title: NullablePatchField::Value("New Conversation".to_string()),
                user_profile_id: NullablePatchField::Missing,
            }),
        )
        .await
        .expect_err("valid create should reach db pool boundary while sidecar has no db pool");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn create_conversation_rejects_long_title_before_db_pool_boundary() {
        let err = create_conversation(
            State(AppState::test_stub()),
            sample_user(),
            axum::http::HeaderMap::new(),
            Json(ConversationCreateRequest {
                character_id: Uuid::parse_str("00000000-0000-0000-0000-000000000001")
                    .expect("uuid should parse"),
                title: NullablePatchField::Value("x".repeat(201)),
                user_profile_id: NullablePatchField::Missing,
            }),
        )
        .await
        .expect_err("long title should fail before DB access");

        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "String should have at most 200 characters");
    }

    #[tokio::test]
    async fn update_conversation_valid_request_reaches_db_pool_boundary() {
        let err = update_conversation(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000010").expect("uuid should parse"),
            ),
            State(AppState::test_stub()),
            sample_user(),
            Json(ConversationUpdateRequest {
                title: NullablePatchField::Value("Renamed".to_string()),
                status: NullablePatchField::Missing,
                user_profile_id: NullablePatchField::Missing,
                model_preset_id: NullablePatchField::Missing,
                generation_config: None,
            }),
        )
        .await
        .expect_err("valid update should reach db pool boundary while sidecar has no db pool");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn update_conversation_rejects_invalid_status_before_db_pool_boundary() {
        let err = update_conversation(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000010").expect("uuid should parse"),
            ),
            State(AppState::test_stub()),
            sample_user(),
            Json(ConversationUpdateRequest {
                title: NullablePatchField::Missing,
                status: NullablePatchField::Value("deleted".to_string()),
                user_profile_id: NullablePatchField::Missing,
                model_preset_id: NullablePatchField::Missing,
                generation_config: None,
            }),
        )
        .await
        .expect_err("invalid status should fail before DB access");

        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(
            err.detail,
            "String should match pattern '^(active|archived)$'"
        );
    }

    #[tokio::test]
    async fn update_conversation_rejects_null_user_profile_before_db_pool_boundary() {
        let err = update_conversation(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000010").expect("uuid should parse"),
            ),
            State(AppState::test_stub()),
            sample_user(),
            Json(ConversationUpdateRequest {
                title: NullablePatchField::Missing,
                status: NullablePatchField::Missing,
                user_profile_id: NullablePatchField::Null,
                model_preset_id: NullablePatchField::Missing,
                generation_config: None,
            }),
        )
        .await
        .expect_err("null user_profile_id should fail before DB access");

        assert_eq!(err.status, StatusCode::BAD_REQUEST);
        assert_eq!(err.detail, "user_profile_id cannot be null");
    }

    #[tokio::test]
    async fn delete_conversation_valid_request_reaches_db_pool_boundary() {
        let err = delete_conversation(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000010").expect("uuid should parse"),
            ),
            State(AppState::test_stub()),
            sample_user(),
        )
        .await
        .expect_err("valid delete should reach db pool boundary while sidecar has no db pool");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn get_conversation_valid_request_reaches_db_pool_boundary() {
        let err = get_conversation(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000010").expect("uuid should parse"),
            ),
            State(AppState::test_stub()),
            sample_user(),
        )
        .await
        .expect_err("valid request should reach db pool boundary while sidecar has no db pool");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    fn build_chat_import_multipart_body(boundary: &str, filename: &str, payload: &[u8]) -> Vec<u8> {
        let mut body = Vec::with_capacity(payload.len() + 256);
        body.extend_from_slice(
            format!(
                "--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{filename}\"\r\nContent-Type: application/octet-stream\r\n\r\n"
            )
            .as_bytes(),
        );
        body.extend_from_slice(payload);
        body.extend_from_slice(format!("\r\n--{boundary}--\r\n").as_bytes());
        body
    }

    #[tokio::test]
    async fn chat_import_route_accepts_multipart_upload_larger_than_2_mib() {
        use axum::{Router, body::to_bytes, extract::Request, routing::post};
        use tower::ServiceExt;

        let boundary = "blackbox-chat-import-25mib";
        let payload_len = 2 * 1024 * 1024 + 512 * 1024; // 2.5 MiB (> Axum's 2 MiB default limit)
        let payload = vec![b'x'; payload_len];
        let body = build_chat_import_multipart_body(boundary, "History.JSONL", &payload);

        assert_eq!(
            super::MAX_IMPORT_BODY_LIMIT_BYTES,
            super::MAX_IMPORT_SIZE_BYTES + 1024 * 1024
        );

        let app = Router::new().route(
            "/api/v1/conversations/{conversation_id}/import",
            post(|request: Request| async move {
                let (filename, raw) =
                    super::load_chat_import_upload_after_ownership_check(request, || async {
                        Ok(())
                    })
                    .await?;
                Ok::<_, super::ApiError>(Json(json!({
                    "filename": filename,
                    "size": raw.len(),
                })))
            }),
        );

        let conversation_id = Uuid::new_v4();
        let req = axum::http::Request::builder()
            .method("POST")
            .uri(format!(
                "/api/v1/conversations/{conversation_id}/import?format=sillytavern"
            ))
            .header(
                axum::http::header::CONTENT_TYPE,
                format!("multipart/form-data; boundary={boundary}"),
            )
            .body(axum::body::Body::from(body))
            .expect("request should build");

        let response = app.oneshot(req).await.expect("router should respond");
        assert_eq!(response.status(), StatusCode::OK);
        let response_bytes = to_bytes(response.into_body(), usize::MAX)
            .await
            .expect("response body should read");
        let parsed: Value = serde_json::from_slice(&response_bytes).expect("valid json");
        assert_eq!(parsed["filename"], "history.jsonl");
        assert_eq!(parsed["size"], payload_len);
    }

    #[tokio::test]
    async fn chat_import_rejects_unowned_conversation_before_buffering_multipart_body() {
        use std::sync::{
            Arc,
            atomic::{AtomicUsize, Ordering},
        };

        use axum::{Router, body::to_bytes, extract::Request, routing::post};
        use futures_util::stream;
        use tower::ServiceExt;

        let boundary = "blackbox-chat-import-unowned";
        let payload = vec![b'y'; 2 * 1024 * 1024 + 512 * 1024];
        let full_body = build_chat_import_multipart_body(boundary, "history.jsonl", &payload);

        let polled_chunks = Arc::new(AtomicUsize::new(0));
        let polled_chunks_for_stream = Arc::clone(&polled_chunks);
        let body_stream = stream::unfold(Some(full_body), move |state| {
            let counter = Arc::clone(&polled_chunks_for_stream);
            async move {
                let bytes = state?;
                counter.fetch_add(1, Ordering::SeqCst);
                Some((
                    Ok::<_, std::io::Error>(axum::body::Bytes::from(bytes)),
                    None,
                ))
            }
        });

        let app = Router::new().route(
            "/api/v1/conversations/{conversation_id}/import",
            post(|request: Request| async move {
                let (_filename, _raw) =
                    super::load_chat_import_upload_after_ownership_check(request, || async {
                        Err(super::map_chat_import_preflight_error(
                            super::ConversationChatImportPreflightError::ConversationNotFound,
                        ))
                    })
                    .await?;
                Ok::<_, super::ApiError>(StatusCode::OK)
            }),
        );

        let conversation_id = Uuid::new_v4();
        let req = axum::http::Request::builder()
            .method("POST")
            .uri(format!(
                "/api/v1/conversations/{conversation_id}/import?format=sillytavern"
            ))
            .header(
                axum::http::header::CONTENT_TYPE,
                format!("multipart/form-data; boundary={boundary}"),
            )
            .body(axum::body::Body::from_stream(body_stream))
            .expect("request should build");

        let response = app.oneshot(req).await.expect("router should respond");
        assert_eq!(response.status(), StatusCode::NOT_FOUND);
        assert_eq!(
            polled_chunks.load(Ordering::SeqCst),
            0,
            "unowned conversation must reject before reading or buffering any multipart chunks"
        );
        let response_bytes = to_bytes(response.into_body(), usize::MAX)
            .await
            .expect("response body should read");
        let parsed: Value = serde_json::from_slice(&response_bytes).expect("valid json");
        assert_eq!(parsed["detail"], "Conversation not found");
    }

    #[tokio::test]
    async fn import_chat_history_does_not_buffer_body_before_db_boundary() {
        use std::sync::{
            Arc,
            atomic::{AtomicUsize, Ordering},
        };

        use futures_util::stream;

        let boundary = "blackbox-chat-import-direct";
        let full_body = build_chat_import_multipart_body(boundary, "history.jsonl", b"hello");
        let polled_chunks = Arc::new(AtomicUsize::new(0));
        let polled_chunks_for_stream = Arc::clone(&polled_chunks);
        let body_stream = stream::unfold(Some(full_body), move |state| {
            let counter = Arc::clone(&polled_chunks_for_stream);
            async move {
                let bytes = state?;
                counter.fetch_add(1, Ordering::SeqCst);
                Some((
                    Ok::<_, std::io::Error>(axum::body::Bytes::from(bytes)),
                    None,
                ))
            }
        });

        let request = axum::http::Request::builder()
            .method("POST")
            .uri("/api/v1/conversations/00000000-0000-0000-0000-000000000010/import?format=sillytavern")
            .header(
                axum::http::header::CONTENT_TYPE,
                format!("multipart/form-data; boundary={boundary}"),
            )
            .body(axum::body::Body::from_stream(body_stream))
            .expect("request should build");

        let err = super::import_chat_history(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000010").expect("uuid should parse"),
            ),
            Query(super::ChatImportQuery {
                import_format: "sillytavern".to_string(),
            }),
            State(AppState::test_stub()),
            sample_user(),
            request,
        )
        .await
        .expect_err("import should fail at DB boundary when pool is unconfigured");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
        assert_eq!(
            polled_chunks.load(Ordering::SeqCst),
            0,
            "multipart body must not be buffered before DB ownership check"
        );
    }

    // MARK: - Gen 16: Search, Bookmarks, Export & OpenAPI Contract Tests

    #[test]
    fn search_query_validation_rejects_blank_and_oversize_and_trims_valid() {
        assert_eq!(
            super::validate_search_query("").unwrap_err().status,
            StatusCode::UNPROCESSABLE_ENTITY
        );
        assert_eq!(
            super::validate_search_query("   \n\t  ")
                .unwrap_err()
                .status,
            StatusCode::UNPROCESSABLE_ENTITY
        );
        let too_long = "茶".repeat(201);
        assert_eq!(
            super::validate_search_query(&too_long).unwrap_err().status,
            StatusCode::UNPROCESSABLE_ENTITY
        );
        let exact_limit = "茶".repeat(200);
        assert_eq!(
            super::validate_search_query(&exact_limit).expect("200 chars allowed"),
            exact_limit
        );
        assert_eq!(
            super::validate_search_query("  京都秋游  ").expect("trimmed query valid"),
            "京都秋游"
        );
    }

    #[test]
    fn search_like_escaping_escapes_backslash_percent_and_underscore() {
        assert_eq!(super::escape_like_pattern(r"100%_a\b"), r"100\%\_a\\b");
        assert_eq!(super::escape_like_pattern("杏茶暖纸"), "杏茶暖纸");
        assert_eq!(super::normalize_search_limit(None), 30);
        assert_eq!(super::normalize_search_limit(Some(0)), 1);
        assert_eq!(super::normalize_search_limit(Some(-5)), 1);
        assert_eq!(super::normalize_search_limit(Some(500)), 100);
        assert_eq!(super::normalize_search_limit(Some(42)), 42);
    }

    #[test]
    fn search_snippet_handles_utf8_cjk_and_truncates_with_ellipsis() {
        let prefix = "春风拂面".repeat(15);
        let suffix = "茶香盈袖".repeat(30);
        let content = format!("{prefix}\n我们在 京都秋游 喝了杏茶\n{suffix}");
        let snippet = super::build_search_snippet(&content, "京都秋游");
        assert!(snippet.contains("京都秋游"));
        assert!(snippet.starts_with('…'));
        assert!(snippet.ends_with('…'));
        assert!(!snippet.contains('\n'));
    }

    #[tokio::test]
    async fn search_handler_rejects_blank_query_before_db() {
        let err = super::search_conversation_messages(
            Path(Uuid::new_v4()),
            Query(super::ConversationMessageSearchQuery {
                q: "   ".to_string(),
                limit: None,
            }),
            State(AppState::test_stub()),
            sample_user(),
        )
        .await
        .expect_err("blank query should fail with 422");
        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
    }

    #[test]
    fn bookmark_sql_uses_jsonb_set_and_owner_scoped_filter_and_defaults_serde() {
        let update_sql = super::bookmark_update_sql();
        assert!(update_sql.contains("jsonb_set(COALESCE(metadata, '{}'::jsonb), '{bookmarked}', to_jsonb($3::boolean), true)"));
        assert!(update_sql.contains("deleted_at IS NULL"));
        assert!(update_sql.contains("conversation_id = $2"));

        let list_sql = super::list_bookmarks_sql();
        assert!(list_sql.contains("effective_active_messages"));
        assert!(list_sql.contains("NOT (parent.id = ANY(child.path))"));
        assert!(list_sql.contains("(metadata->>'bookmarked') = 'true'"));
        assert!(list_sql.contains("ORDER BY created_at DESC, id DESC"));
        assert!(list_sql.contains("LIMIT $3"));

        let search_sql = super::search_conversation_messages_sql();
        assert!(search_sql.contains("NOT (parent.id = ANY(child.path))"));

        let export_messages_sql = super::export_active_messages_sql();
        assert!(export_messages_sql.contains("NOT (parent.id = ANY(child.path))"));

        let export_meta_sql = super::export_conversation_meta_sql();
        assert!(export_meta_sql.contains(
            "JOIN ai_characters ch ON ch.id = c.character_id AND ch.user_id = c.user_id"
        ));
        assert!(!export_meta_sql.contains("JOIN characters "));

        let req: super::MessageBookmarkRequest =
            serde_json::from_value(json!({"bookmarked": true})).expect("bookmark request parses");
        assert!(req.bookmarked);

        let legacy_json = json!({
            "id": Uuid::new_v4(),
            "conversation_id": Uuid::new_v4(),
            "parent_id": null,
            "role": "assistant",
            "parts": [{"type": "text", "text": "hi"}],
            "metadata": {},
            "status": "complete",
            "format_version": 1,
            "created_at": "2026-12-19T12:00:00Z",
            "updated_at": "2026-12-19T12:00:00Z"
        });
        let decoded: super::StoredMessageResponse = serde_json::from_value(legacy_json)
            .expect("legacy message without bookmarked defaults false");
        assert!(!decoded.bookmarked);

        let bookmarked_json = json!({
            "id": Uuid::new_v4(),
            "conversation_id": Uuid::new_v4(),
            "parent_id": null,
            "role": "assistant",
            "parts": [{"type": "text", "text": "hi"}],
            "metadata": {"bookmarked": true},
            "status": "complete",
            "format_version": 1,
            "created_at": "2026-12-19T12:00:00Z",
            "updated_at": "2026-12-19T12:00:00Z",
            "bookmarked": true
        });
        let decoded_bookmarked: super::StoredMessageResponse =
            serde_json::from_value(bookmarked_json).expect("bookmarked message parses");
        assert!(decoded_bookmarked.bookmarked);
    }

    #[test]
    fn export_format_validation_filename_sanitization_and_rendering() {
        assert_eq!(super::parse_export_format(None).unwrap(), "markdown");
        assert_eq!(super::parse_export_format(Some("")).unwrap(), "markdown");
        assert_eq!(
            super::parse_export_format(Some("MARKDOWN")).unwrap(),
            "markdown"
        );
        assert_eq!(super::parse_export_format(Some(" json ")).unwrap(), "json");
        assert_eq!(
            super::parse_export_format(Some("xml")).unwrap_err().status,
            StatusCode::UNPROCESSABLE_ENTITY
        );

        let conv_id = Uuid::parse_str("12345678-0000-4000-8000-000000000001").unwrap();
        assert_eq!(
            super::sanitize_export_filename("京都/秋游: 计划*?", conv_id, "markdown"),
            "京都-秋游-计划.md"
        );
        assert_eq!(
            super::sanitize_export_filename("///..  ", conv_id, "json"),
            "blackbox-chat-12345678.json"
        );

        let ts: DateTime<Utc> = "2026-12-19T10:30:00Z".parse().unwrap();
        let meta = super::ExportConversationMeta {
            id: conv_id,
            title: Some("冬日茶叙".to_string()),
            character_name: "小满".to_string(),
            user_profile_name: "宁日".to_string(),
            created_at: ts,
            updated_at: ts,
        };
        let msgs = vec![
            super::ExportMessageItem {
                id: Uuid::new_v4(),
                role: "user".to_string(),
                content: "泡了一壶杏茶".to_string(),
                created_at: ts,
                status: "complete".to_string(),
                bookmarked: false,
            },
            super::ExportMessageItem {
                id: Uuid::new_v4(),
                role: "assistant".to_string(),
                content: "真好，暖暖的".to_string(),
                created_at: ts,
                status: "complete".to_string(),
                bookmarked: true,
            },
        ];

        let md = super::format_export_markdown(&meta, &msgs, ts);
        assert!(md.starts_with("# 冬日茶叙\n"));
        assert!(md.contains("- 伙伴：小满"));
        assert!(md.contains("## 我 · 2026-12-19 10:30 UTC"));
        assert!(md.contains("## 小满 · 2026-12-19 10:30 UTC · 已珍藏"));
        assert!(md.contains("泡了一壶杏茶"));
        assert!(md.contains("真好，暖暖的"));

        let json_str = super::format_export_json(&meta, &msgs, ts).expect("json formats");
        let parsed: Value = serde_json::from_str(&json_str).expect("valid export json");
        assert_eq!(parsed["conversation"]["title"], "冬日茶叙");
        assert_eq!(parsed["conversation"]["message_count"], 2);
        assert_eq!(parsed["messages"].as_array().unwrap().len(), 2);
        assert_eq!(parsed["messages"][1]["bookmarked"], true);
    }

    #[tokio::test]
    async fn export_handler_rejects_unknown_format_before_db() {
        let err = super::export_conversation(
            Path(Uuid::new_v4()),
            Query(super::ConversationExportQuery {
                format: Some("csv".to_string()),
            }),
            State(AppState::test_stub()),
            sample_user(),
        )
        .await
        .expect_err("unknown format should fail with 422");
        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
    }

    #[test]
    fn openapi_registers_gen16_chat_endpoints_and_bookmarked_field() {
        use utoipa::OpenApi;

        let doc = serde_json::to_value(crate::public_api::openapi::ApiDoc::openapi())
            .expect("OpenAPI serializes");
        assert!(
            doc.pointer("/paths/~1api~1v1~1conversations~1{conversation_id}~1messages~1search/get")
                .is_some()
        );
        assert!(doc.pointer("/paths/~1api~1v1~1conversations~1{conversation_id}~1messages~1{message_id}~1bookmark/patch").is_some());
        assert!(
            doc.pointer("/paths/~1api~1v1~1conversations~1{conversation_id}~1bookmarks/get")
                .is_some()
        );
        assert!(
            doc.pointer("/paths/~1api~1v1~1conversations~1{conversation_id}~1export/get")
                .is_some()
        );
        assert!(
            doc.pointer("/components/schemas/StoredMessageResponse/properties/bookmarked")
                .is_some()
        );
        assert!(
            doc.pointer("/components/schemas/ConversationMessageSearchResponse")
                .is_some()
        );
        assert!(
            doc.pointer("/components/schemas/ConversationBookmarksResponse")
                .is_some()
        );
        assert!(
            doc.pointer("/components/schemas/ConversationExportResponse")
                .is_some()
        );
    }

    #[tokio::test]
    async fn update_conversation_rejects_null_status_before_db() {
        let body: ConversationUpdateRequest = serde_json::from_value(json!({ "status": null }))
            .expect("null status deserializes as Null variant");
        let err = super::update_conversation(
            Path(Uuid::new_v4()),
            State(AppState::test_stub()),
            sample_user(),
            Json(body),
        )
        .await
        .expect_err("null status should be rejected with 400");
        assert_eq!(err.status, StatusCode::BAD_REQUEST);
    }
}

#[cfg(test)]
mod stream_emitter_tests;
