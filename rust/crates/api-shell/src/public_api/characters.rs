use axum::{
    Json,
    extract::{Path, State},
    http::StatusCode,
};
use chrono::{DateTime, Utc};
use serde::{Deserialize, Deserializer, Serialize};
use serde_json::{Map, Value};
use sqlx::{PgPool, Postgres, QueryBuilder, Row};
use uuid::Uuid;

use super::{error::ApiError, middleware::AuthUser, prompts::ensure_default_prompt_schemes};
use crate::{
    CharacterCreatePreflightRequest, CharacterMemoryRecallConfigPayload,
    CharacterMemoryToggleContractError, CharacterMemoryToggleState,
    CharacterUpdatePreflightRequest, MemoryRecallFieldState, app::AppState,
    apply_character_memory_toggle_patch, build_character_create_memory_recall_payload,
    build_character_memory_toggle_patch, build_character_update_memory_recall_payload,
    character_memory_recall::build_character_response_memory_recall_payload,
    character_write_contracts::build_character_create_write_defaults_payload,
    preflight_character_create, preflight_character_update,
};

#[derive(Debug, Serialize, PartialEq)]
pub struct CharacterResponse {
    pub id: Uuid,
    pub created_at: DateTime<Utc>,
    pub updated_at: DateTime<Utc>,
    pub name: String,
    pub avatar_url: Option<String>,
    pub is_default: bool,
    pub embedding_model: Option<String>,
    pub embedding_dim: i32,
    pub memory_recall_enabled: bool,
    pub memory_write_enabled: bool,
    pub memory_recall_visible_in_chat: bool,
    pub memory_write_visible_in_chat: bool,
    pub prompt_template_id: Option<Uuid>,
    pub diary_template_id: Option<Uuid>,
    pub moment_template_id: Option<Uuid>,
    pub chat_scheme_id: Option<Uuid>,
    pub diary_scheme_id: Option<Uuid>,
    pub moment_scheme_id: Option<Uuid>,
    pub diary_enabled: bool,
    pub diary_auto_rule: Value,
    pub moment_enabled: bool,
    pub moment_auto_rule: Value,
    pub festivals_enabled: bool,
    pub memory_recall_config: CharacterMemoryRecallConfigPayload,
}

#[derive(Debug, Clone)]
struct CharacterRow {
    id: Uuid,
    created_at: DateTime<Utc>,
    updated_at: DateTime<Utc>,
    name: String,
    avatar_url: Option<String>,
    is_default: bool,
    embedding_model: Option<String>,
    embedding_dim: i32,
    memory_recall_enabled: bool,
    memory_write_enabled: bool,
    memory_recall_visible_in_chat: bool,
    memory_write_visible_in_chat: bool,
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
    memory_recall_config: Option<Value>,
}

#[derive(Debug, Deserialize, Serialize)]
pub struct CharacterMemoryToggleRequest {
    #[serde(default)]
    memory_recall_enabled: Option<bool>,
    #[serde(default)]
    memory_write_enabled: Option<bool>,
    #[serde(default)]
    memory_recall_visible_in_chat: Option<bool>,
    #[serde(default)]
    memory_write_visible_in_chat: Option<bool>,
}

#[derive(Debug, Deserialize, Serialize)]
pub struct CharacterCreateRequest {
    pub name: String,
    #[serde(default)]
    pub avatar_url: Option<String>,
    #[serde(default)]
    pub embedding_model: Option<String>,
    #[serde(default = "default_embedding_dim")]
    pub embedding_dim: i32,
    #[serde(default)]
    pub prompt_template_id: Option<Uuid>,
    #[serde(default)]
    pub diary_template_id: Option<Uuid>,
    #[serde(default)]
    pub moment_template_id: Option<Uuid>,
    #[serde(default)]
    pub chat_scheme_id: Option<Uuid>,
    #[serde(default)]
    pub diary_scheme_id: Option<Uuid>,
    #[serde(default)]
    pub moment_scheme_id: Option<Uuid>,
    #[serde(default = "default_true")]
    pub diary_enabled: bool,
    #[serde(default)]
    pub diary_auto_rule: Option<Value>,
    #[serde(default = "default_true")]
    pub moment_enabled: bool,
    #[serde(default)]
    pub moment_auto_rule: Option<Value>,
    #[serde(default = "default_true")]
    pub festivals_enabled: bool,
    #[serde(default)]
    pub memory_recall_config: Option<Value>,
}

#[derive(Debug, Deserialize, Serialize, Default)]
pub struct CharacterUpdateRequest {
    #[serde(default)]
    pub name: Option<String>,
    #[serde(default)]
    pub avatar_url: NullablePatchField<String>,
    #[serde(default)]
    pub prompt_template_id: NullablePatchField<Uuid>,
    #[serde(default)]
    pub diary_template_id: NullablePatchField<Uuid>,
    #[serde(default)]
    pub moment_template_id: NullablePatchField<Uuid>,
    #[serde(default)]
    pub chat_scheme_id: NullablePatchField<Uuid>,
    #[serde(default)]
    pub diary_scheme_id: NullablePatchField<Uuid>,
    #[serde(default)]
    pub moment_scheme_id: NullablePatchField<Uuid>,
    #[serde(default)]
    pub diary_enabled: Option<bool>,
    #[serde(default)]
    pub diary_auto_rule: NullablePatchField<Value>,
    #[serde(default)]
    pub moment_enabled: Option<bool>,
    #[serde(default)]
    pub moment_auto_rule: NullablePatchField<Value>,
    #[serde(default)]
    pub festivals_enabled: Option<bool>,
    #[serde(default)]
    pub memory_recall_config: NullablePatchField<Value>,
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

fn db_pool(state: &AppState) -> Result<&PgPool, ApiError> {
    state
        .db_pool
        .as_ref()
        .ok_or_else(|| ApiError::internal("database pool not configured"))
}

fn default_embedding_dim() -> i32 {
    4096
}

fn default_true() -> bool {
    true
}

fn validate_character_name(name: &str) -> Result<(), ApiError> {
    let len = name.chars().count();
    if len == 0 || len > 100 {
        return Err(ApiError::unprocessable(
            "name must be between 1 and 100 characters",
        ));
    }
    Ok(())
}

fn character_create_fields() -> Vec<String> {
    vec![
        "name".to_string(),
        "avatar_url".to_string(),
        "embedding_model".to_string(),
        "embedding_dim".to_string(),
        "prompt_template_id".to_string(),
        "diary_template_id".to_string(),
        "moment_template_id".to_string(),
        "chat_scheme_id".to_string(),
        "diary_scheme_id".to_string(),
        "moment_scheme_id".to_string(),
        "diary_enabled".to_string(),
        "diary_auto_rule".to_string(),
        "moment_enabled".to_string(),
        "moment_auto_rule".to_string(),
        "festivals_enabled".to_string(),
        "memory_recall_config".to_string(),
    ]
}

fn character_update_fields(body: &CharacterUpdateRequest) -> Vec<String> {
    let mut fields = Vec::new();
    if body.name.is_some() {
        fields.push("name".to_string());
    }
    if !matches!(body.avatar_url, NullablePatchField::Missing) {
        fields.push("avatar_url".to_string());
    }
    if !matches!(body.prompt_template_id, NullablePatchField::Missing) {
        fields.push("prompt_template_id".to_string());
    }
    if !matches!(body.diary_template_id, NullablePatchField::Missing) {
        fields.push("diary_template_id".to_string());
    }
    if !matches!(body.moment_template_id, NullablePatchField::Missing) {
        fields.push("moment_template_id".to_string());
    }
    if !matches!(body.chat_scheme_id, NullablePatchField::Missing) {
        fields.push("chat_scheme_id".to_string());
    }
    if !matches!(body.diary_scheme_id, NullablePatchField::Missing) {
        fields.push("diary_scheme_id".to_string());
    }
    if !matches!(body.moment_scheme_id, NullablePatchField::Missing) {
        fields.push("moment_scheme_id".to_string());
    }
    if body.diary_enabled.is_some() {
        fields.push("diary_enabled".to_string());
    }
    if !matches!(body.diary_auto_rule, NullablePatchField::Missing) {
        fields.push("diary_auto_rule".to_string());
    }
    if body.moment_enabled.is_some() {
        fields.push("moment_enabled".to_string());
    }
    if !matches!(body.moment_auto_rule, NullablePatchField::Missing) {
        fields.push("moment_auto_rule".to_string());
    }
    if body.festivals_enabled.is_some() {
        fields.push("festivals_enabled".to_string());
    }
    if !matches!(body.memory_recall_config, NullablePatchField::Missing) {
        fields.push("memory_recall_config".to_string());
    }
    fields
}

fn default_diary_auto_rule_value() -> Value {
    build_character_create_write_defaults_payload(&Map::new())["diary_auto_rule"].clone()
}

fn default_moment_auto_rule_value() -> Value {
    build_character_create_write_defaults_payload(&Map::new())["moment_auto_rule"].clone()
}

fn nullable_uuid_to_option(field: &NullablePatchField<Uuid>) -> Option<Uuid> {
    match field {
        NullablePatchField::Value(value) => Some(*value),
        NullablePatchField::Null | NullablePatchField::Missing => None,
    }
}

fn memory_recall_field_state(field: &NullablePatchField<Value>) -> MemoryRecallFieldState<'_> {
    match field {
        NullablePatchField::Missing => MemoryRecallFieldState::Omitted,
        NullablePatchField::Null => MemoryRecallFieldState::Null,
        NullablePatchField::Value(value) => MemoryRecallFieldState::Value(value),
    }
}

fn create_character_query() -> &'static str {
    "INSERT INTO ai_characters \
     (id, user_id, name, avatar_url, embedding_model, embedding_dim, prompt_template_id, diary_template_id, moment_template_id, \
      chat_scheme_id, diary_scheme_id, moment_scheme_id, is_default, memory_recall_enabled, memory_write_enabled, \
      memory_recall_visible_in_chat, memory_write_visible_in_chat, diary_enabled, diary_auto_rule, moment_enabled, moment_auto_rule, \
      festivals_enabled, memory_recall_config) \
     VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18, $19, $20, $21, $22, $23) \
     RETURNING id, created_at, updated_at, name, avatar_url, is_default, embedding_model, embedding_dim, \
     memory_recall_enabled, memory_write_enabled, memory_recall_visible_in_chat, memory_write_visible_in_chat, \
     prompt_template_id, diary_template_id, moment_template_id, chat_scheme_id, diary_scheme_id, moment_scheme_id, \
     diary_enabled, diary_auto_rule, moment_enabled, moment_auto_rule, festivals_enabled, memory_recall_config"
}

fn update_character_returning_suffix() -> &'static str {
    " RETURNING id, created_at, updated_at, name, avatar_url, is_default, embedding_model, embedding_dim, \
     memory_recall_enabled, memory_write_enabled, memory_recall_visible_in_chat, memory_write_visible_in_chat, \
     prompt_template_id, diary_template_id, moment_template_id, chat_scheme_id, diary_scheme_id, moment_scheme_id, \
     diary_enabled, diary_auto_rule, moment_enabled, moment_auto_rule, festivals_enabled, memory_recall_config"
}

fn select_character_columns() -> &'static str {
    "SELECT id, created_at, updated_at, name, avatar_url, is_default, embedding_model, embedding_dim, \
     memory_recall_enabled, memory_write_enabled, memory_recall_visible_in_chat, memory_write_visible_in_chat, \
     prompt_template_id, diary_template_id, moment_template_id, chat_scheme_id, diary_scheme_id, moment_scheme_id, \
     diary_enabled, diary_auto_rule, moment_enabled, moment_auto_rule, festivals_enabled, memory_recall_config \
     FROM ai_characters"
}

fn update_character_memory_toggles_query() -> &'static str {
    "UPDATE ai_characters \
     SET memory_recall_enabled = $1, memory_write_enabled = $2, \
         memory_recall_visible_in_chat = $3, memory_write_visible_in_chat = $4, \
         updated_at = NOW() \
     WHERE id = $5 AND user_id = $6 \
     RETURNING id, created_at, updated_at, name, avatar_url, is_default, embedding_model, embedding_dim, \
     memory_recall_enabled, memory_write_enabled, memory_recall_visible_in_chat, memory_write_visible_in_chat, \
     prompt_template_id, diary_template_id, moment_template_id, chat_scheme_id, diary_scheme_id, moment_scheme_id, \
     diary_enabled, diary_auto_rule, moment_enabled, moment_auto_rule, festivals_enabled, memory_recall_config"
}

fn delete_character_query() -> &'static str {
    "DELETE FROM ai_characters WHERE id = $1 AND user_id = $2"
}

fn row_from_pg(row: sqlx::postgres::PgRow) -> CharacterRow {
    CharacterRow {
        id: row.get("id"),
        created_at: row.get("created_at"),
        updated_at: row.get("updated_at"),
        name: row.get("name"),
        avatar_url: row.get("avatar_url"),
        is_default: row.get("is_default"),
        embedding_model: row.get("embedding_model"),
        embedding_dim: row.get("embedding_dim"),
        memory_recall_enabled: row.get("memory_recall_enabled"),
        memory_write_enabled: row.get("memory_write_enabled"),
        memory_recall_visible_in_chat: row.get("memory_recall_visible_in_chat"),
        memory_write_visible_in_chat: row.get("memory_write_visible_in_chat"),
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
        memory_recall_config: row.get("memory_recall_config"),
    }
}

fn response_from_row(row: CharacterRow) -> Result<CharacterResponse, ApiError> {
    let memory_recall_config =
        build_character_response_memory_recall_payload(row.memory_recall_config.as_ref())
            .map_err(|_| ApiError::internal("Failed to normalize memory recall config"))?;

    Ok(CharacterResponse {
        id: row.id,
        created_at: row.created_at,
        updated_at: row.updated_at,
        name: row.name,
        avatar_url: row.avatar_url,
        is_default: row.is_default,
        embedding_model: row.embedding_model,
        embedding_dim: row.embedding_dim,
        memory_recall_enabled: row.memory_recall_enabled,
        memory_write_enabled: row.memory_write_enabled,
        memory_recall_visible_in_chat: row.memory_recall_visible_in_chat,
        memory_write_visible_in_chat: row.memory_write_visible_in_chat,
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
        memory_recall_config,
    })
}

fn memory_toggle_contract_error(err: CharacterMemoryToggleContractError) -> ApiError {
    ApiError::unprocessable(err.to_string())
}

fn memory_recall_contract_error(_: crate::CharacterMemoryRecallContractError) -> ApiError {
    ApiError::unprocessable("memory_recall_config validation failed")
}

async fn fill_default_scheme_ids(
    pool: &PgPool,
    user_id: Uuid,
    chat_scheme_id: &mut Option<Uuid>,
    diary_scheme_id: &mut Option<Uuid>,
    moment_scheme_id: &mut Option<Uuid>,
) -> Result<(), ApiError> {
    if chat_scheme_id.is_some() && diary_scheme_id.is_some() && moment_scheme_id.is_some() {
        return Ok(());
    }
    let rows = sqlx::query(
        "SELECT id, scope FROM prompt_schemes WHERE user_id = $1 AND is_default = TRUE",
    )
    .bind(user_id)
    .fetch_all(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to fill default prompt schemes"))?;

    for row in rows {
        let id: Uuid = row.get("id");
        let scope: String = row.get("scope");
        match scope.as_str() {
            "chat" if chat_scheme_id.is_none() => *chat_scheme_id = Some(id),
            "diary" if diary_scheme_id.is_none() => *diary_scheme_id = Some(id),
            "moment" if moment_scheme_id.is_none() => *moment_scheme_id = Some(id),
            _ => {}
        }
    }
    Ok(())
}

async fn validate_template_bindings(
    pool: &PgPool,
    user_id: Uuid,
    prompt_template_id: Option<Uuid>,
    diary_template_id: Option<Uuid>,
    moment_template_id: Option<Uuid>,
) -> Result<(), ApiError> {
    for (field, scope, template_id) in [
        ("chat", "chat", prompt_template_id),
        ("diary", "diary", diary_template_id),
        ("moment", "moment", moment_template_id),
    ] {
        if let Some(template_id) = template_id {
            let exists: Option<Uuid> = sqlx::query_scalar(
                "SELECT id FROM prompt_templates WHERE id = $1 AND user_id = $2 AND scope = $3 LIMIT 1",
            )
            .bind(template_id)
            .bind(user_id)
            .bind(scope)
            .fetch_optional(pool)
            .await
            .map_err(|_| ApiError::internal("Failed to validate prompt template binding"))?;
            if exists.is_none() {
                return Err(ApiError::unprocessable(format!(
                    "Invalid {field} prompt template"
                )));
            }
        }
    }
    Ok(())
}

async fn validate_scheme_bindings(
    pool: &PgPool,
    user_id: Uuid,
    chat_scheme_id: Option<Uuid>,
    diary_scheme_id: Option<Uuid>,
    moment_scheme_id: Option<Uuid>,
) -> Result<(), ApiError> {
    for (field, scope, scheme_id) in [
        ("chat", "chat", chat_scheme_id),
        ("diary", "diary", diary_scheme_id),
        ("moment", "moment", moment_scheme_id),
    ] {
        if let Some(scheme_id) = scheme_id {
            let exists: Option<Uuid> = sqlx::query_scalar(
                "SELECT id FROM prompt_schemes WHERE id = $1 AND user_id = $2 AND scope = $3 LIMIT 1",
            )
            .bind(scheme_id)
            .bind(user_id)
            .bind(scope)
            .fetch_optional(pool)
            .await
            .map_err(|_| ApiError::internal("Failed to validate prompt scheme binding"))?;
            if exists.is_none() {
                return Err(ApiError::unprocessable(format!(
                    "Invalid {field} prompt scheme"
                )));
            }
        }
    }
    Ok(())
}

async fn ensure_default_fill_scheme(pool: &PgPool, user_id: Uuid) -> Result<Uuid, ApiError> {
    if let Some(id) = sqlx::query_scalar::<_, Uuid>(
        "SELECT id FROM table_fill_schemes WHERE user_id = $1 AND is_default = TRUE ORDER BY created_at, id LIMIT 1",
    )
    .bind(user_id)
    .fetch_optional(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to ensure default fill scheme"))? {
        return Ok(id);
    }

    let scheme_id = Uuid::new_v4();
    sqlx::query(
        "INSERT INTO table_fill_schemes (id, user_id, name, prompt_text, temperature, is_default) \
         VALUES ($1, $2, '默认填表方案', '', 0.8, TRUE)",
    )
    .bind(scheme_id)
    .bind(user_id)
    .execute(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to ensure default fill scheme"))?;

    let defaults: Value = serde_json::from_str(include_str!(
        "../../../../../backend/app/services/table_fill_default_scheme.json"
    ))
    .map_err(|_| ApiError::internal("Failed to load default fill scheme"))?;
    let blocks = defaults
        .get("blocks")
        .and_then(Value::as_array)
        .cloned()
        .unwrap_or_default();
    for (index, block) in blocks.iter().enumerate() {
        sqlx::query(
            "INSERT INTO table_fill_scheme_blocks (id, scheme_id, role, title, content, enabled, order_no) \
             VALUES ($1, $2, $3, $4, $5, $6, $7)",
        )
        .bind(Uuid::new_v4())
        .bind(scheme_id)
        .bind(block.get("role").and_then(Value::as_str).unwrap_or("system"))
        .bind(
            block
                .get("title")
                .and_then(Value::as_str)
                .map(str::to_string)
                .unwrap_or_else(|| format!("Block {index}")),
        )
        .bind(block.get("content").and_then(Value::as_str).unwrap_or(""))
        .bind(block.get("enabled").and_then(Value::as_bool).unwrap_or(true))
        .bind(
            block
                .get("order_no")
                .and_then(Value::as_i64)
                .unwrap_or(index as i64) as i32,
        )
        .execute(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to ensure default fill scheme"))?;
    }
    Ok(scheme_id)
}

async fn ensure_default_table_scheme(pool: &PgPool, user_id: Uuid) -> Result<Uuid, ApiError> {
    let rows = sqlx::query(
        "SELECT id FROM table_schemes WHERE user_id = $1 AND is_system = TRUE ORDER BY created_at, id",
    )
    .bind(user_id)
    .fetch_all(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to ensure default table scheme"))?;

    if let Some(primary) = rows.first() {
        let primary_id: Uuid = primary.get("id");
        for duplicate in rows.iter().skip(1) {
            let duplicate_id: Uuid = duplicate.get("id");
            sqlx::query(
                "UPDATE table_schemes SET is_system = FALSE, updated_at = NOW() WHERE id = $1",
            )
            .bind(duplicate_id)
            .execute(pool)
            .await
            .map_err(|_| ApiError::internal("Failed to ensure default table scheme"))?;
        }
        return Ok(primary_id);
    }

    let scheme_id = Uuid::new_v4();
    let tables: Value = serde_json::from_str(include_str!(
        "../../../../../backend/app/services/table_scheme_default.json"
    ))
    .map_err(|_| ApiError::internal("Failed to load default table scheme"))?;
    sqlx::query(
        "INSERT INTO table_schemes (id, user_id, name, description, is_system, tables) \
         VALUES ($1, $2, '默认表格方案', '系统内置默认表格方案，包含6张记忆表的完整结构定义与填表规则。', TRUE, $3)",
    )
    .bind(scheme_id)
    .bind(user_id)
    .bind(tables)
    .execute(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to ensure default table scheme"))?;
    Ok(scheme_id)
}

async fn upsert_auto_fill_config(
    pool: &PgPool,
    user_id: Uuid,
    character_id: Uuid,
    scheme_id: Uuid,
    table_scheme_id: Uuid,
) -> Result<(), ApiError> {
    sqlx::query(
        "INSERT INTO auto_fill_configs \
         (id, user_id, character_id, enabled, scheme_id, table_scheme_id, context_depth, update_frequency, table_configs) \
         VALUES ($1, $2, $3, TRUE, $4, $5, 3, 1, '{}'::jsonb) \
         ON CONFLICT ON CONSTRAINT uq_autofill_user_character DO UPDATE SET \
         enabled = EXCLUDED.enabled, scheme_id = EXCLUDED.scheme_id, table_scheme_id = EXCLUDED.table_scheme_id, \
         context_depth = EXCLUDED.context_depth, update_frequency = EXCLUDED.update_frequency, updated_at = NOW()",
    )
    .bind(Uuid::new_v4())
    .bind(user_id)
    .bind(character_id)
    .bind(scheme_id)
    .bind(table_scheme_id)
    .execute(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to upsert auto-fill config"))?;
    Ok(())
}

async fn ensure_character_auto_fill_defaults(
    pool: &PgPool,
    user_id: Uuid,
    character_id: Uuid,
) -> Result<(), ApiError> {
    let fill_scheme_id = ensure_default_fill_scheme(pool, user_id).await?;
    let table_scheme_id = ensure_default_table_scheme(pool, user_id).await?;
    upsert_auto_fill_config(pool, user_id, character_id, fill_scheme_id, table_scheme_id).await
}

pub async fn create_character(
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<CharacterCreateRequest>,
) -> Result<(StatusCode, Json<CharacterResponse>), ApiError> {
    validate_character_name(&body.name)?;
    let pool = db_pool(&state)?;
    ensure_default_prompt_schemes(pool, user.id).await?;

    let mut raw = Map::new();
    raw.insert(
        "diary_auto_rule".to_string(),
        body.diary_auto_rule.clone().unwrap_or(Value::Null),
    );
    raw.insert(
        "moment_auto_rule".to_string(),
        body.moment_auto_rule.clone().unwrap_or(Value::Null),
    );
    let defaults = build_character_create_write_defaults_payload(&raw);
    let diary_auto_rule = defaults
        .get("diary_auto_rule")
        .cloned()
        .unwrap_or_else(default_diary_auto_rule_value);
    let moment_auto_rule = defaults
        .get("moment_auto_rule")
        .cloned()
        .unwrap_or_else(default_moment_auto_rule_value);
    let memory_recall_payload =
        build_character_create_memory_recall_payload(body.memory_recall_config.as_ref())
            .map_err(memory_recall_contract_error)?;
    let memory_recall_config = serde_json::to_value(memory_recall_payload)
        .map_err(|_| ApiError::internal("Failed to serialize memory recall config"))?;

    preflight_character_create(&CharacterCreatePreflightRequest {
        user_id: user.id,
        create_fields: character_create_fields(),
    })
    .map_err(|err| ApiError::unprocessable(err.to_string()))?;

    let mut chat_scheme_id = body.chat_scheme_id;
    let mut diary_scheme_id = body.diary_scheme_id;
    let mut moment_scheme_id = body.moment_scheme_id;
    fill_default_scheme_ids(
        pool,
        user.id,
        &mut chat_scheme_id,
        &mut diary_scheme_id,
        &mut moment_scheme_id,
    )
    .await?;
    validate_template_bindings(
        pool,
        user.id,
        body.prompt_template_id,
        body.diary_template_id,
        body.moment_template_id,
    )
    .await?;
    validate_scheme_bindings(
        pool,
        user.id,
        chat_scheme_id,
        diary_scheme_id,
        moment_scheme_id,
    )
    .await?;

    let character_id = Uuid::new_v4();
    let row = sqlx::query(create_character_query())
        .bind(character_id)
        .bind(user.id)
        .bind(&body.name)
        .bind(body.avatar_url)
        .bind(body.embedding_model)
        .bind(body.embedding_dim)
        .bind(body.prompt_template_id)
        .bind(body.diary_template_id)
        .bind(body.moment_template_id)
        .bind(chat_scheme_id)
        .bind(diary_scheme_id)
        .bind(moment_scheme_id)
        .bind(false)
        .bind(true)
        .bind(true)
        .bind(true)
        .bind(true)
        .bind(body.diary_enabled)
        .bind(diary_auto_rule)
        .bind(body.moment_enabled)
        .bind(moment_auto_rule)
        .bind(body.festivals_enabled)
        .bind(memory_recall_config)
        .fetch_one(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to create character"))?;

    let _ = ensure_character_auto_fill_defaults(pool, user.id, character_id).await;

    response_from_row(row_from_pg(row)).map(|response| (StatusCode::CREATED, Json(response)))
}

pub async fn update_character(
    Path(character_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<CharacterUpdateRequest>,
) -> Result<Json<CharacterResponse>, ApiError> {
    if let Some(name) = body.name.as_deref() {
        validate_character_name(name)?;
    }
    let pool = db_pool(&state)?;
    let update_fields = character_update_fields(&body);
    preflight_character_update(
        pool,
        &CharacterUpdatePreflightRequest {
            user_id: user.id,
            character_id,
            update_fields,
        },
    )
    .await
    .map_err(|err| match err {
        crate::CharacterUpdatePreflightError::NotFound => {
            ApiError::not_found("Ai Character not found")
        }
        crate::CharacterUpdatePreflightError::InvalidField(_) => {
            ApiError::unprocessable(err.to_string())
        }
        crate::CharacterUpdatePreflightError::Database(_) => {
            ApiError::internal("Failed to preflight character update")
        }
    })?;

    let diary_auto_rule = match &body.diary_auto_rule {
        NullablePatchField::Missing => None,
        NullablePatchField::Null => Some(default_diary_auto_rule_value()),
        NullablePatchField::Value(value) => Some(value.clone()),
    };
    let moment_auto_rule = match &body.moment_auto_rule {
        NullablePatchField::Missing => None,
        NullablePatchField::Null => Some(default_moment_auto_rule_value()),
        NullablePatchField::Value(value) => Some(value.clone()),
    };
    let memory_recall_config = build_character_update_memory_recall_payload(
        memory_recall_field_state(&body.memory_recall_config),
    )
    .map_err(memory_recall_contract_error)?;

    validate_template_bindings(
        pool,
        user.id,
        nullable_uuid_to_option(&body.prompt_template_id),
        nullable_uuid_to_option(&body.diary_template_id),
        nullable_uuid_to_option(&body.moment_template_id),
    )
    .await?;
    validate_scheme_bindings(
        pool,
        user.id,
        nullable_uuid_to_option(&body.chat_scheme_id),
        nullable_uuid_to_option(&body.diary_scheme_id),
        nullable_uuid_to_option(&body.moment_scheme_id),
    )
    .await?;

    let mut builder: QueryBuilder<Postgres> = QueryBuilder::new("UPDATE ai_characters SET ");
    let mut separated = builder.separated(", ");
    if let Some(name) = body.name.as_ref() {
        separated.push("name = ").push_bind_unseparated(name);
    }
    match &body.avatar_url {
        NullablePatchField::Missing => {}
        NullablePatchField::Null => {
            separated.push("avatar_url = NULL");
        }
        NullablePatchField::Value(value) => {
            separated.push("avatar_url = ").push_bind_unseparated(value);
        }
    }
    for (field_name, patch) in [
        ("prompt_template_id", &body.prompt_template_id),
        ("diary_template_id", &body.diary_template_id),
        ("moment_template_id", &body.moment_template_id),
        ("chat_scheme_id", &body.chat_scheme_id),
        ("diary_scheme_id", &body.diary_scheme_id),
        ("moment_scheme_id", &body.moment_scheme_id),
    ] {
        match patch {
            NullablePatchField::Missing => {}
            NullablePatchField::Null => {
                separated.push(field_name).push_unseparated(" = NULL");
            }
            NullablePatchField::Value(value) => {
                separated
                    .push(field_name)
                    .push_unseparated(" = ")
                    .push_bind_unseparated(value);
            }
        }
    }
    if let Some(value) = body.diary_enabled {
        separated
            .push("diary_enabled = ")
            .push_bind_unseparated(value);
    }
    if let Some(value) = diary_auto_rule.as_ref() {
        separated
            .push("diary_auto_rule = ")
            .push_bind_unseparated(value);
    }
    if let Some(value) = body.moment_enabled {
        separated
            .push("moment_enabled = ")
            .push_bind_unseparated(value);
    }
    if let Some(value) = moment_auto_rule.as_ref() {
        separated
            .push("moment_auto_rule = ")
            .push_bind_unseparated(value);
    }
    if let Some(value) = body.festivals_enabled {
        separated
            .push("festivals_enabled = ")
            .push_bind_unseparated(value);
    }
    if let Some(value) = memory_recall_config.as_ref() {
        separated
            .push("memory_recall_config = ")
            .push_bind_unseparated(value);
    }
    separated.push("updated_at = NOW()");
    builder
        .push(" WHERE id = ")
        .push_bind(character_id)
        .push(" AND user_id = ")
        .push_bind(user.id)
        .push(update_character_returning_suffix());

    let row = builder
        .build()
        .fetch_one(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to update character"))?;
    response_from_row(row_from_pg(row)).map(Json)
}

pub async fn list_characters(
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Vec<CharacterResponse>>, ApiError> {
    let pool = db_pool(&state)?;
    let rows = sqlx::query(&format!(
        "{} WHERE user_id = $1 ORDER BY created_at",
        select_character_columns()
    ))
    .bind(user.id)
    .fetch_all(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to list characters"))?;

    rows.into_iter()
        .map(row_from_pg)
        .map(response_from_row)
        .collect::<Result<Vec<_>, _>>()
        .map(Json)
}

pub async fn get_character(
    Path(character_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<CharacterResponse>, ApiError> {
    let pool = db_pool(&state)?;
    let row = sqlx::query(&format!(
        "{} WHERE id = $1 AND user_id = $2 LIMIT 1",
        select_character_columns()
    ))
    .bind(character_id)
    .bind(user.id)
    .fetch_optional(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load character"))?
    .ok_or_else(|| ApiError::not_found("Ai Character not found"))?;

    response_from_row(row_from_pg(row)).map(Json)
}

pub async fn delete_character(
    Path(character_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<StatusCode, ApiError> {
    let pool = db_pool(&state)?;
    let result = sqlx::query(delete_character_query())
        .bind(character_id)
        .bind(user.id)
        .execute(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to delete character"))?;

    if result.rows_affected() == 0 {
        return Err(ApiError::not_found("Ai Character not found"));
    }

    Ok(StatusCode::NO_CONTENT)
}

pub async fn update_memory_toggles(
    Path(character_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<CharacterMemoryToggleRequest>,
) -> Result<Json<CharacterResponse>, ApiError> {
    let pool = db_pool(&state)?;
    let row = sqlx::query(&format!(
        "{} WHERE id = $1 AND user_id = $2 LIMIT 1",
        select_character_columns()
    ))
    .bind(character_id)
    .bind(user.id)
    .fetch_optional(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load character"))?
    .ok_or_else(|| ApiError::not_found("Ai Character not found"))?;
    let current = row_from_pg(row);
    let patch = serde_json::to_value(&body)
        .map_err(|_| ApiError::internal("Failed to serialize memory toggle patch"))?;
    let next = apply_character_memory_toggle_patch(
        CharacterMemoryToggleState {
            memory_recall_enabled: current.memory_recall_enabled,
            memory_write_enabled: current.memory_write_enabled,
            memory_recall_visible_in_chat: current.memory_recall_visible_in_chat,
            memory_write_visible_in_chat: current.memory_write_visible_in_chat,
        },
        build_character_memory_toggle_patch(&patch).map_err(memory_toggle_contract_error)?,
    );
    let row = sqlx::query(update_character_memory_toggles_query())
        .bind(next.memory_recall_enabled)
        .bind(next.memory_write_enabled)
        .bind(next.memory_recall_visible_in_chat)
        .bind(next.memory_write_visible_in_chat)
        .bind(character_id)
        .bind(user.id)
        .fetch_one(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to update character memory toggles"))?;

    response_from_row(row_from_pg(row)).map(Json)
}

#[cfg(test)]
mod tests {
    use axum::{
        Json,
        extract::{Path, State},
        http::StatusCode,
    };
    use chrono::{DateTime, Utc};
    use serde_json::json;
    use uuid::Uuid;

    use super::{
        CharacterCreateRequest, CharacterMemoryToggleRequest, CharacterRow, CharacterUpdateRequest,
        NullablePatchField, create_character, delete_character, delete_character_query,
        get_character, list_characters, response_from_row, select_character_columns,
        update_character, update_character_memory_toggles_query, update_memory_toggles,
    };
    use crate::{app::AppState, public_api::middleware::AuthUser};
    use blackbox_runtime_kernel::RuntimeMode;

    fn sample_user() -> AuthUser {
        AuthUser {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000002011").expect("uuid should parse"),
            email: "characters@example.com".to_string(),
            username: "characters".to_string(),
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

    fn sample_character(memory_recall_config: Option<serde_json::Value>) -> CharacterRow {
        CharacterRow {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000002012").expect("uuid should parse"),
            created_at: ts("2026-01-01T00:00:00Z"),
            updated_at: ts("2026-01-01T00:00:00Z"),
            name: "Test Character".to_string(),
            avatar_url: None,
            is_default: false,
            embedding_model: None,
            embedding_dim: 4096,
            memory_recall_enabled: true,
            memory_write_enabled: true,
            memory_recall_visible_in_chat: true,
            memory_write_visible_in_chat: true,
            prompt_template_id: None,
            diary_template_id: None,
            moment_template_id: None,
            chat_scheme_id: None,
            diary_scheme_id: None,
            moment_scheme_id: None,
            diary_enabled: true,
            diary_auto_rule: json!({"time": "23:00"}),
            moment_enabled: true,
            moment_auto_rule: json!({
                "mode": "fixed_time",
                "daily_max_posts": 1,
                "fixed_time": {"time": "20:00"},
                "probability": {"interval_minutes": 60, "probability": 0.3},
                "random_window": {
                    "start_time": "09:00",
                    "end_time": "22:00",
                    "posts_per_day": 1
                }
            }),
            festivals_enabled: true,
            memory_recall_config,
        }
    }

    #[test]
    fn character_public_handler_prep_normalizes_default_memory_recall_like_python() {
        let response =
            response_from_row(sample_character(None)).expect("response should normalize");

        assert_eq!(response.name, "Test Character");
        assert_eq!(response.embedding_dim, 4096);
        assert_eq!(response.diary_auto_rule, json!({"time": "23:00"}));
        assert_eq!(response.memory_recall_config.chat_recall_k, 10);
        assert_eq!(response.memory_recall_config.characters_recall_k, 8);
        assert_eq!(response.memory_recall_config.recent_summary_skip_turns, 10);
    }

    #[test]
    fn character_public_handler_prep_normalizes_legacy_memory_recall_like_python() {
        let response = response_from_row(sample_character(Some(json!({
            "vector_top_k": 6,
            "structured_top_k": 11,
            "summary_skip_turns": 8,
            "summary_load_turns": 14
        }))))
        .expect("legacy memory recall should normalize");

        assert_eq!(response.memory_recall_config.chat_recall_k, 6);
        assert_eq!(response.memory_recall_config.characters_recall_k, 11);
        assert_eq!(response.memory_recall_config.events_recall_k, 11);
        assert_eq!(response.memory_recall_config.tasks_recall_k, 11);
        assert_eq!(response.memory_recall_config.recent_summary_skip_turns, 8);
        assert_eq!(response.memory_recall_config.recent_summary_load_turns, 14);
    }

    #[test]
    fn character_public_handler_prep_names_read_only_query_shape() {
        let query = select_character_columns();

        assert!(query.contains("FROM ai_characters"));
        assert!(query.contains("memory_recall_config"));
        assert!(!query.contains("INSERT"));
        assert!(!query.contains("UPDATE"));
        assert!(!query.contains("DELETE"));
    }

    #[test]
    fn character_create_query_writes_python_side_defaults_explicitly() {
        let query = super::create_character_query();

        assert!(query.contains("INSERT INTO ai_characters"));
        assert!(query.contains("is_default"));
        assert!(query.contains("memory_recall_enabled"));
        assert!(query.contains("memory_write_enabled"));
        assert!(query.contains("memory_recall_visible_in_chat"));
        assert!(query.contains("memory_write_visible_in_chat"));
        assert!(query.contains("moment_scheme_id, is_default, memory_recall_enabled"));
        assert!(query.contains("VALUES ($1, $2, $3"));
        assert!(query.contains("$21, $22, $23"));
        assert!(query.contains("RETURNING id, created_at, updated_at"));
        assert!(!query.contains("UPDATE"));
        assert!(!query.contains("DELETE"));
    }

    #[test]
    fn character_memory_toggle_sidecar_preserves_patch_write_shape() {
        let query = update_character_memory_toggles_query();

        assert!(query.contains("UPDATE ai_characters"));
        assert!(query.contains("SET memory_recall_enabled = $1"));
        assert!(query.contains("memory_write_enabled = $2"));
        assert!(query.contains("memory_recall_visible_in_chat = $3"));
        assert!(query.contains("memory_write_visible_in_chat = $4"));
        assert!(query.contains("WHERE id = $5 AND user_id = $6"));
        assert!(query.contains("RETURNING id, created_at, updated_at"));
        assert!(!query.contains("INSERT"));
        assert!(!query.contains("DELETE"));
    }

    #[test]
    fn character_delete_gateway_handler_uses_bounded_owned_delete_shape() {
        let query = delete_character_query();

        assert_eq!(
            query,
            "DELETE FROM ai_characters WHERE id = $1 AND user_id = $2"
        );
        assert!(!query.contains("prompt_templates"));
        assert!(!query.contains("prompt_schemes"));
        assert!(!query.contains("conversations"));
    }

    #[tokio::test]
    async fn list_characters_valid_request_reaches_db_pool_boundary() {
        let err = list_characters(
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("valid request should reach db pool boundary while handler remains unmounted");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn get_character_valid_request_reaches_db_pool_boundary() {
        let err = get_character(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000002012").expect("uuid should parse"),
            ),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("valid request should reach db pool boundary while handler remains unmounted");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn create_character_valid_request_reaches_db_pool_boundary() {
        let err = create_character(
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
            Json(CharacterCreateRequest {
                name: "Test Character".to_string(),
                avatar_url: None,
                embedding_model: None,
                embedding_dim: 4096,
                prompt_template_id: None,
                diary_template_id: None,
                moment_template_id: None,
                chat_scheme_id: None,
                diary_scheme_id: None,
                moment_scheme_id: None,
                diary_enabled: true,
                diary_auto_rule: None,
                moment_enabled: true,
                moment_auto_rule: None,
                festivals_enabled: true,
                memory_recall_config: None,
            }),
        )
        .await
        .expect_err("valid create should reach db pool boundary on the Rust gateway path");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn update_character_valid_request_reaches_db_pool_boundary() {
        let err = update_character(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000002012").expect("uuid should parse"),
            ),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
            Json(CharacterUpdateRequest {
                name: Some("Updated Character".to_string()),
                avatar_url: NullablePatchField::Missing,
                prompt_template_id: NullablePatchField::Missing,
                diary_template_id: NullablePatchField::Missing,
                moment_template_id: NullablePatchField::Missing,
                chat_scheme_id: NullablePatchField::Missing,
                diary_scheme_id: NullablePatchField::Missing,
                moment_scheme_id: NullablePatchField::Missing,
                diary_enabled: None,
                diary_auto_rule: NullablePatchField::Missing,
                moment_enabled: None,
                moment_auto_rule: NullablePatchField::Missing,
                festivals_enabled: None,
                memory_recall_config: NullablePatchField::Missing,
            }),
        )
        .await
        .expect_err("valid update should reach db pool boundary on the Rust gateway path");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn delete_character_valid_request_reaches_db_pool_boundary() {
        let err = delete_character(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000002012").expect("uuid should parse"),
            ),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("valid delete should reach db pool boundary on the Rust gateway path");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn memory_toggles_valid_request_reaches_db_pool_boundary() {
        let err = update_memory_toggles(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000002012").expect("uuid should parse"),
            ),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
            Json(CharacterMemoryToggleRequest {
                memory_recall_enabled: Some(false),
                memory_write_enabled: None,
                memory_recall_visible_in_chat: None,
                memory_write_visible_in_chat: Some(false),
            }),
        )
        .await
        .expect_err("valid request should reach db pool boundary while handler remains unmounted");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }
}
