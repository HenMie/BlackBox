use axum::{
    Json,
    extract::{Path, State},
    http::{HeaderMap, StatusCode},
};
use chrono::{DateTime, Utc};
use reqwest::Method;
use serde::{Deserialize, Deserializer, Serialize};
use serde_json::{Map, Value, json};
use sqlx::{PgPool, Postgres, QueryBuilder, Row};
use uuid::Uuid;

use super::{
    error::{ApiError, ErrorBody},
    idempotency::{
        Claim as IdempotencyClaim, abandon as abandon_idempotency, claim as claim_idempotency,
        complete as complete_idempotency, optional_key as optional_idempotency_key, request_hash,
    },
    middleware::AuthUser,
    prompts::ensure_default_prompt_schemes,
};
use crate::{
    app::AppState,
    character_write_defaults::build_character_create_write_defaults_payload,
    hindsight::{HindsightError, memory_bank_id},
    social_auto_rules::{AutoRuleError, DiaryAutoRule, MomentAutoRule},
};

#[derive(Debug, Deserialize, Serialize, PartialEq, utoipa::ToSchema)]
pub struct CharacterResponse {
    pub id: Uuid,
    pub created_at: DateTime<Utc>,
    pub updated_at: DateTime<Utc>,
    pub name: String,
    pub avatar_url: Option<String>,
    pub is_default: bool,
    pub memory_enabled: bool,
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
}

#[derive(Debug, Deserialize, Serialize, utoipa::ToSchema)]
pub struct CharacterCreateRequest {
    pub name: String,
    #[serde(default)]
    pub avatar_url: Option<String>,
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
    /// Defaults to `true` when omitted.
    #[serde(default = "default_true")]
    #[schema(required = false)]
    pub memory_enabled: bool,
    /// Defaults to `true` when omitted.
    #[serde(default = "default_true")]
    #[schema(required = false)]
    pub diary_enabled: bool,
    #[serde(default)]
    pub diary_auto_rule: Option<Value>,
    /// Defaults to `true` when omitted.
    #[serde(default = "default_true")]
    #[schema(required = false)]
    pub moment_enabled: bool,
    #[serde(default)]
    pub moment_auto_rule: Option<Value>,
    /// Defaults to `true` when omitted.
    #[serde(default = "default_true")]
    #[schema(required = false)]
    pub festivals_enabled: bool,
}

#[derive(Debug, Deserialize, Serialize, Default, utoipa::ToSchema)]
pub struct CharacterUpdateRequest {
    #[serde(default)]
    pub name: Option<String>,
    /// Omit to keep; `null` clears; a value sets it.
    #[serde(default)]
    #[schema(value_type = Option<String>, required = false)]
    pub avatar_url: NullablePatchField<String>,
    /// Omit to keep; `null` clears; a value sets it.
    #[serde(default)]
    #[schema(value_type = Option<Uuid>, required = false)]
    pub prompt_template_id: NullablePatchField<Uuid>,
    /// Omit to keep; `null` clears; a value sets it.
    #[serde(default)]
    #[schema(value_type = Option<Uuid>, required = false)]
    pub diary_template_id: NullablePatchField<Uuid>,
    /// Omit to keep; `null` clears; a value sets it.
    #[serde(default)]
    #[schema(value_type = Option<Uuid>, required = false)]
    pub moment_template_id: NullablePatchField<Uuid>,
    /// Omit to keep; `null` clears; a value sets it.
    #[serde(default)]
    #[schema(value_type = Option<Uuid>, required = false)]
    pub chat_scheme_id: NullablePatchField<Uuid>,
    /// Omit to keep; `null` clears; a value sets it.
    #[serde(default)]
    #[schema(value_type = Option<Uuid>, required = false)]
    pub diary_scheme_id: NullablePatchField<Uuid>,
    /// Omit to keep; `null` clears; a value sets it.
    #[serde(default)]
    #[schema(value_type = Option<Uuid>, required = false)]
    pub moment_scheme_id: NullablePatchField<Uuid>,
    #[serde(default)]
    pub memory_enabled: Option<bool>,
    #[serde(default)]
    pub diary_enabled: Option<bool>,
    /// Omit to keep; `null` resets to the default rule; a value sets it.
    #[serde(default)]
    #[schema(value_type = Option<Value>, required = false)]
    pub diary_auto_rule: NullablePatchField<Value>,
    #[serde(default)]
    pub moment_enabled: Option<bool>,
    /// Omit to keep; `null` resets to the default rule; a value sets it.
    #[serde(default)]
    #[schema(value_type = Option<Value>, required = false)]
    pub moment_auto_rule: NullablePatchField<Value>,
    #[serde(default)]
    pub festivals_enabled: Option<bool>,
}

/// Complete automation resource. Required nullable bindings distinguish an explicit
/// return to defaults from an omitted PATCH field in generated clients.
#[derive(Debug, Deserialize, utoipa::ToSchema)]
#[serde(deny_unknown_fields)]
pub struct CharacterAutomationRequest {
    pub diary_enabled: bool,
    pub diary_auto_rule: Value,
    pub moment_enabled: bool,
    pub moment_auto_rule: Value,
    #[serde(deserialize_with = "deserialize_required_nullable")]
    #[schema(required = true)]
    pub diary_template_id: Option<Uuid>,
    #[serde(deserialize_with = "deserialize_required_nullable")]
    #[schema(required = true)]
    pub moment_template_id: Option<Uuid>,
    #[serde(deserialize_with = "deserialize_required_nullable")]
    #[schema(required = true)]
    pub diary_scheme_id: Option<Uuid>,
    #[serde(deserialize_with = "deserialize_required_nullable")]
    #[schema(required = true)]
    pub moment_scheme_id: Option<Uuid>,
}

fn deserialize_required_nullable<'de, D, T>(deserializer: D) -> Result<Option<T>, D::Error>
where
    D: Deserializer<'de>,
    T: Deserialize<'de>,
{
    Option::deserialize(deserializer)
}

impl From<CharacterAutomationRequest> for CharacterUpdateRequest {
    fn from(body: CharacterAutomationRequest) -> Self {
        let binding =
            |value: Option<Uuid>| value.map_or(NullablePatchField::Null, NullablePatchField::Value);
        Self {
            diary_enabled: Some(body.diary_enabled),
            diary_auto_rule: NullablePatchField::Value(body.diary_auto_rule),
            moment_enabled: Some(body.moment_enabled),
            moment_auto_rule: NullablePatchField::Value(body.moment_auto_rule),
            diary_template_id: binding(body.diary_template_id),
            moment_template_id: binding(body.moment_template_id),
            diary_scheme_id: binding(body.diary_scheme_id),
            moment_scheme_id: binding(body.moment_scheme_id),
            ..Self::default()
        }
    }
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

fn default_true() -> bool {
    true
}

fn db_pool(state: &AppState) -> Result<&PgPool, ApiError> {
    state
        .db_pool
        .as_ref()
        .ok_or_else(|| ApiError::internal("database pool not configured"))
}

fn map_hindsight_error(error: HindsightError) -> ApiError {
    eprintln!("Hindsight request failed: {error}");
    ApiError {
        status: error.status(),
        detail: error.public_detail(),
        code: None,
    }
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

fn invalid_auto_rule(error: AutoRuleError) -> ApiError {
    ApiError::with_code(
        StatusCode::UNPROCESSABLE_ENTITY,
        "invalid_auto_rule",
        error.to_string(),
    )
}

fn validate_auto_rules(diary: Option<&Value>, moment: Option<&Value>) -> Result<(), ApiError> {
    if let Some(value) = diary {
        DiaryAutoRule::parse(value).map_err(invalid_auto_rule)?;
    }
    if let Some(value) = moment {
        MomentAutoRule::parse(value).map_err(invalid_auto_rule)?;
    }
    Ok(())
}

fn rule_patch_value(patch: &NullablePatchField<Value>) -> Option<&Value> {
    match patch {
        NullablePatchField::Value(value) => Some(value),
        NullablePatchField::Missing | NullablePatchField::Null => None,
    }
}

fn default_diary_auto_rule_value() -> Value {
    build_character_create_write_defaults_payload(&Map::new())["diary_auto_rule"].clone()
}

fn default_moment_auto_rule_value() -> Value {
    build_character_create_write_defaults_payload(&Map::new())["moment_auto_rule"].clone()
}

fn select_character_columns() -> &'static str {
    "SELECT id, created_at, updated_at, name, avatar_url, is_default, memory_enabled, \
     prompt_template_id, diary_template_id, moment_template_id, chat_scheme_id, diary_scheme_id, moment_scheme_id, \
     diary_enabled, diary_auto_rule, moment_enabled, moment_auto_rule, festivals_enabled FROM ai_characters"
}

fn response_from_row(row: sqlx::postgres::PgRow) -> CharacterResponse {
    CharacterResponse {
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

async fn fill_default_scheme_ids(
    pool: &PgPool,
    user_id: Uuid,
    chat_scheme_id: &mut Option<Uuid>,
    diary_scheme_id: &mut Option<Uuid>,
    moment_scheme_id: &mut Option<Uuid>,
) -> Result<(), ApiError> {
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

async fn validate_bindings(
    pool: &PgPool,
    user_id: Uuid,
    table: &str,
    bindings: [(&str, Option<Uuid>); 3],
) -> Result<(), ApiError> {
    for (scope, id) in bindings {
        let Some(id) = id else { continue };
        let sql = match table {
            "prompt_templates" => {
                "SELECT id FROM prompt_templates WHERE id = $1 AND user_id = $2 AND scope = $3 LIMIT 1"
            }
            "prompt_schemes" => {
                "SELECT id FROM prompt_schemes WHERE id = $1 AND user_id = $2 AND scope = $3 LIMIT 1"
            }
            _ => return Err(ApiError::internal("Invalid character binding table")),
        };
        let exists = sqlx::query_scalar::<_, Uuid>(sql)
            .bind(id)
            .bind(user_id)
            .bind(scope)
            .fetch_optional(pool)
            .await
            .map_err(|_| ApiError::internal("Failed to validate character binding"))?;
        if exists.is_none() {
            return Err(ApiError::unprocessable(format!("Invalid {scope} binding")));
        }
    }
    Ok(())
}

fn begin_update_field(builder: &mut QueryBuilder<'_, Postgres>, first: &mut bool) {
    if !*first {
        builder.push(", ");
    }
    *first = false;
}

fn patch_uuid(
    builder: &mut QueryBuilder<'_, Postgres>,
    first: &mut bool,
    field: &str,
    patch: &NullablePatchField<Uuid>,
) {
    match patch {
        NullablePatchField::Missing => {}
        NullablePatchField::Null => {
            begin_update_field(builder, first);
            builder.push(field).push(" = NULL");
        }
        NullablePatchField::Value(value) => {
            begin_update_field(builder, first);
            builder.push(field).push(" = ").push_bind(*value);
        }
    }
}

#[utoipa::path(
    post,
    path = "/api/v1/characters",
    tag = "characters",
    params(
        ("Idempotency-Key" = Option<String>, Header, description = "Optional idempotency key scoped to character.create; replays return the stored response for 24h"),
    ),
    request_body = CharacterCreateRequest,
    responses(
        (status = 201, description = "Character created", body = CharacterResponse),
        (status = 400, description = "Invalid Idempotency-Key", body = ErrorBody),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 409, description = "Idempotency-Key replay conflict", body = ErrorBody),
        (status = 422, description = "Validation failed", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn create_character(
    State(state): State<AppState>,
    user: AuthUser,
    headers: HeaderMap,
    Json(body): Json<CharacterCreateRequest>,
) -> Result<(StatusCode, Json<CharacterResponse>), ApiError> {
    validate_character_name(&body.name)?;
    validate_auto_rules(
        body.diary_auto_rule.as_ref(),
        body.moment_auto_rule.as_ref(),
    )?;
    let idempotency_key = optional_idempotency_key(&headers)?;
    let pool = db_pool(&state)?;
    if let Some(key) = idempotency_key.as_deref() {
        let req_hash = request_hash(&body)?;
        let mut claim_tx = pool
            .begin()
            .await
            .map_err(|_| ApiError::internal("Failed to create character"))?;
        match claim_idempotency(&mut claim_tx, user.id, "character.create", key, &req_hash).await? {
            IdempotencyClaim::New => {
                claim_tx
                    .commit()
                    .await
                    .map_err(|_| ApiError::internal("Failed to create character"))?;
            }
            IdempotencyClaim::Replay { status, body } => {
                claim_tx
                    .commit()
                    .await
                    .map_err(|_| ApiError::internal("Failed to create character"))?;
                let response: CharacterResponse = serde_json::from_value(body).map_err(|_| {
                    ApiError::internal("Stored character idempotent response is invalid")
                })?;
                return Ok((status, Json(response)));
            }
        }
    }

    let created = create_character_inner(pool, &state, &user, &body).await;
    match (created, idempotency_key.as_deref()) {
        (Ok(response), Some(key)) => {
            let mut complete_tx = pool
                .begin()
                .await
                .map_err(|_| ApiError::internal("Failed to record idempotent response"))?;
            complete_idempotency(
                &mut complete_tx,
                user.id,
                "character.create",
                key,
                StatusCode::CREATED,
                &response,
            )
            .await?;
            complete_tx
                .commit()
                .await
                .map_err(|_| ApiError::internal("Failed to record idempotent response"))?;
            Ok((StatusCode::CREATED, Json(response)))
        }
        (Ok(response), None) => Ok((StatusCode::CREATED, Json(response))),
        (Err(error), Some(key)) => {
            if let Ok(mut tx) = pool.begin().await {
                let _ = abandon_idempotency(&mut tx, user.id, "character.create", key).await;
                let _ = tx.commit().await;
            }
            Err(error)
        }
        (Err(error), None) => Err(error),
    }
}

async fn create_character_inner(
    pool: &PgPool,
    state: &AppState,
    user: &AuthUser,
    body: &CharacterCreateRequest,
) -> Result<CharacterResponse, ApiError> {
    ensure_default_prompt_schemes(pool, user.id).await?;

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
    validate_bindings(
        pool,
        user.id,
        "prompt_templates",
        [
            ("chat", body.prompt_template_id),
            ("diary", body.diary_template_id),
            ("moment", body.moment_template_id),
        ],
    )
    .await?;
    validate_bindings(
        pool,
        user.id,
        "prompt_schemes",
        [
            ("chat", chat_scheme_id),
            ("diary", diary_scheme_id),
            ("moment", moment_scheme_id),
        ],
    )
    .await?;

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
    let character_id = Uuid::new_v4();
    let row = sqlx::query(
        "INSERT INTO ai_characters (
            id, user_id, name, avatar_url, is_default, memory_enabled,
            prompt_template_id, diary_template_id, moment_template_id,
            chat_scheme_id, diary_scheme_id, moment_scheme_id,
            diary_enabled, diary_auto_rule, moment_enabled, moment_auto_rule, festivals_enabled
         ) VALUES (
            $1, $2, $3, $4,
            NOT EXISTS(SELECT 1 FROM ai_characters WHERE user_id = $2),
            $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16
         ) RETURNING id, created_at, updated_at, name, avatar_url, is_default, memory_enabled,
            prompt_template_id, diary_template_id, moment_template_id,
            chat_scheme_id, diary_scheme_id, moment_scheme_id,
            diary_enabled, diary_auto_rule, moment_enabled, moment_auto_rule, festivals_enabled",
    )
    .bind(character_id)
    .bind(user.id)
    .bind(&body.name)
    .bind(&body.avatar_url)
    .bind(body.memory_enabled)
    .bind(body.prompt_template_id)
    .bind(body.diary_template_id)
    .bind(body.moment_template_id)
    .bind(chat_scheme_id)
    .bind(diary_scheme_id)
    .bind(moment_scheme_id)
    .bind(body.diary_enabled)
    .bind(
        defaults
            .get("diary_auto_rule")
            .cloned()
            .unwrap_or_else(default_diary_auto_rule_value),
    )
    .bind(body.moment_enabled)
    .bind(
        defaults
            .get("moment_auto_rule")
            .cloned()
            .unwrap_or_else(default_moment_auto_rule_value),
    )
    .bind(body.festivals_enabled)
    .fetch_one(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to create character"))?;

    let bank_id = memory_bank_id(user.id, character_id);
    if let Err(error) = state
        .hindsight
        .bank_request(
            Method::PUT,
            &bank_id,
            &[],
            &[],
            Some(json!({
                "name": body.name,
                "enable_observations": true,
                "enable_temporal_retrieval": true,
                "enable_graph_retrieval": true,
                "enable_reranking": true
            })),
        )
        .await
    {
        sqlx::query("DELETE FROM ai_characters WHERE id = $1 AND user_id = $2")
            .bind(character_id)
            .bind(user.id)
            .execute(pool)
            .await
            .map_err(|_| ApiError::internal("Failed to roll back character creation"))?;
        return Err(map_hindsight_error(error));
    }

    Ok(response_from_row(row))
}

#[utoipa::path(
    patch,
    path = "/api/v1/characters/{character_id}",
    tag = "characters",
    params(("character_id" = Uuid, Path, description = "Character id")),
    request_body = CharacterUpdateRequest,
    responses(
        (status = 200, description = "Character updated", body = CharacterResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Character not found", body = ErrorBody),
        (status = 422, description = "Validation failed", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn update_character(
    Path(character_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<CharacterUpdateRequest>,
) -> Result<Json<CharacterResponse>, ApiError> {
    if let Some(name) = body.name.as_deref() {
        validate_character_name(name)?;
    }
    validate_auto_rules(
        rule_patch_value(&body.diary_auto_rule),
        rule_patch_value(&body.moment_auto_rule),
    )?;
    let pool = db_pool(&state)?;
    let existing = sqlx::query(&format!(
        "{} WHERE id = $1 AND user_id = $2 LIMIT 1",
        select_character_columns()
    ))
    .bind(character_id)
    .bind(user.id)
    .fetch_optional(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load character"))?
    .ok_or_else(|| ApiError::not_found("Ai Character not found"))?;

    validate_bindings(
        pool,
        user.id,
        "prompt_templates",
        [
            ("chat", uuid_value(&body.prompt_template_id)),
            ("diary", uuid_value(&body.diary_template_id)),
            ("moment", uuid_value(&body.moment_template_id)),
        ],
    )
    .await?;
    validate_bindings(
        pool,
        user.id,
        "prompt_schemes",
        [
            ("chat", uuid_value(&body.chat_scheme_id)),
            ("diary", uuid_value(&body.diary_scheme_id)),
            ("moment", uuid_value(&body.moment_scheme_id)),
        ],
    )
    .await?;

    let changed = body.name.is_some()
        || !matches!(body.avatar_url, NullablePatchField::Missing)
        || !matches!(body.prompt_template_id, NullablePatchField::Missing)
        || !matches!(body.diary_template_id, NullablePatchField::Missing)
        || !matches!(body.moment_template_id, NullablePatchField::Missing)
        || !matches!(body.chat_scheme_id, NullablePatchField::Missing)
        || !matches!(body.diary_scheme_id, NullablePatchField::Missing)
        || !matches!(body.moment_scheme_id, NullablePatchField::Missing)
        || body.memory_enabled.is_some()
        || body.diary_enabled.is_some()
        || !matches!(body.diary_auto_rule, NullablePatchField::Missing)
        || body.moment_enabled.is_some()
        || !matches!(body.moment_auto_rule, NullablePatchField::Missing)
        || body.festivals_enabled.is_some();
    if !changed {
        return Ok(Json(response_from_row(existing)));
    }

    let mut builder: QueryBuilder<Postgres> = QueryBuilder::new("UPDATE ai_characters SET ");
    let mut first = true;
    if let Some(name) = body.name.as_ref() {
        begin_update_field(&mut builder, &mut first);
        builder.push("name = ").push_bind(name);
    }
    match &body.avatar_url {
        NullablePatchField::Missing => {}
        NullablePatchField::Null => {
            begin_update_field(&mut builder, &mut first);
            builder.push("avatar_url = NULL");
        }
        NullablePatchField::Value(value) => {
            begin_update_field(&mut builder, &mut first);
            builder.push("avatar_url = ").push_bind(value);
        }
    }
    for (name, patch) in [
        ("prompt_template_id", &body.prompt_template_id),
        ("diary_template_id", &body.diary_template_id),
        ("moment_template_id", &body.moment_template_id),
        ("chat_scheme_id", &body.chat_scheme_id),
        ("diary_scheme_id", &body.diary_scheme_id),
        ("moment_scheme_id", &body.moment_scheme_id),
    ] {
        patch_uuid(&mut builder, &mut first, name, patch);
    }
    if let Some(value) = body.memory_enabled {
        begin_update_field(&mut builder, &mut first);
        builder.push("memory_enabled = ").push_bind(value);
    }
    if let Some(value) = body.diary_enabled {
        begin_update_field(&mut builder, &mut first);
        builder.push("diary_enabled = ").push_bind(value);
    }
    match &body.diary_auto_rule {
        NullablePatchField::Missing => {}
        NullablePatchField::Null => {
            begin_update_field(&mut builder, &mut first);
            builder
                .push("diary_auto_rule = ")
                .push_bind(default_diary_auto_rule_value());
        }
        NullablePatchField::Value(value) => {
            begin_update_field(&mut builder, &mut first);
            builder.push("diary_auto_rule = ").push_bind(value);
        }
    }
    if let Some(value) = body.moment_enabled {
        begin_update_field(&mut builder, &mut first);
        builder.push("moment_enabled = ").push_bind(value);
    }
    match &body.moment_auto_rule {
        NullablePatchField::Missing => {}
        NullablePatchField::Null => {
            begin_update_field(&mut builder, &mut first);
            builder
                .push("moment_auto_rule = ")
                .push_bind(default_moment_auto_rule_value());
        }
        NullablePatchField::Value(value) => {
            begin_update_field(&mut builder, &mut first);
            builder.push("moment_auto_rule = ").push_bind(value);
        }
    }
    if let Some(value) = body.festivals_enabled {
        begin_update_field(&mut builder, &mut first);
        builder.push("festivals_enabled = ").push_bind(value);
    }
    begin_update_field(&mut builder, &mut first);
    builder.push("updated_at = NOW()");
    builder
        .push(" WHERE id = ")
        .push_bind(character_id)
        .push(" AND user_id = ")
        .push_bind(user.id)
        .push(
            " RETURNING id, created_at, updated_at, name, avatar_url, is_default, memory_enabled,
            prompt_template_id, diary_template_id, moment_template_id,
            chat_scheme_id, diary_scheme_id, moment_scheme_id,
            diary_enabled, diary_auto_rule, moment_enabled, moment_auto_rule, festivals_enabled",
        );

    let row = builder
        .build()
        .fetch_one(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to update character"))?;
    Ok(Json(response_from_row(row)))
}

#[utoipa::path(
    put,
    path = "/api/v1/characters/{character_id}/automation",
    tag = "characters",
    params(("character_id" = Uuid, Path, description = "Character id")),
    request_body = CharacterAutomationRequest,
    responses(
        (status = 200, description = "Automation rules and bindings replaced atomically", body = CharacterResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Character not found", body = ErrorBody),
        (status = 422, description = "Invalid rules or bindings", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn replace_character_automation(
    path: Path<Uuid>,
    state: State<AppState>,
    user: AuthUser,
    Json(body): Json<CharacterAutomationRequest>,
) -> Result<Json<CharacterResponse>, ApiError> {
    update_character(path, state, user, Json(body.into())).await
}

fn uuid_value(field: &NullablePatchField<Uuid>) -> Option<Uuid> {
    match field {
        NullablePatchField::Value(value) => Some(*value),
        NullablePatchField::Missing | NullablePatchField::Null => None,
    }
}

#[utoipa::path(
    get,
    path = "/api/v1/characters",
    tag = "characters",
    responses(
        (status = 200, description = "Characters owned by the current user ordered by created_at asc", body = [CharacterResponse]),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn list_characters(
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Vec<CharacterResponse>>, ApiError> {
    let rows = sqlx::query(&format!(
        "{} WHERE user_id = $1 ORDER BY created_at",
        select_character_columns()
    ))
    .bind(user.id)
    .fetch_all(db_pool(&state)?)
    .await
    .map_err(|_| ApiError::internal("Failed to list characters"))?;
    Ok(Json(rows.into_iter().map(response_from_row).collect()))
}

#[utoipa::path(
    get,
    path = "/api/v1/characters/{character_id}",
    tag = "characters",
    params(("character_id" = Uuid, Path, description = "Character id")),
    responses(
        (status = 200, description = "Character detail", body = CharacterResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Character not found", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn get_character(
    Path(character_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<CharacterResponse>, ApiError> {
    let row = sqlx::query(&format!(
        "{} WHERE id = $1 AND user_id = $2 LIMIT 1",
        select_character_columns()
    ))
    .bind(character_id)
    .bind(user.id)
    .fetch_optional(db_pool(&state)?)
    .await
    .map_err(|_| ApiError::internal("Failed to load character"))?
    .ok_or_else(|| ApiError::not_found("Ai Character not found"))?;
    Ok(Json(response_from_row(row)))
}

#[utoipa::path(
    delete,
    path = "/api/v1/characters/{character_id}",
    tag = "characters",
    params(("character_id" = Uuid, Path, description = "Character id")),
    responses(
        (status = 204, description = "Character deleted (cascades memory bank and conversations)"),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Character not found", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn delete_character(
    Path(character_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<StatusCode, ApiError> {
    let pool = db_pool(&state)?;
    let name = sqlx::query_scalar::<_, String>(
        "SELECT name FROM ai_characters WHERE id = $1 AND user_id = $2 LIMIT 1",
    )
    .bind(character_id)
    .bind(user.id)
    .fetch_optional(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load character"))?
    .ok_or_else(|| ApiError::not_found("Ai Character not found"))?;

    let bank_id = memory_bank_id(user.id, character_id);
    state
        .hindsight
        .bank_request(Method::PUT, &bank_id, &[], &[], Some(json!({"name": name})))
        .await
        .map_err(map_hindsight_error)?;
    state
        .hindsight
        .bank_request(Method::DELETE, &bank_id, &[], &[], None)
        .await
        .map_err(map_hindsight_error)?;

    let result = sqlx::query("DELETE FROM ai_characters WHERE id = $1 AND user_id = $2")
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

#[cfg(test)]
mod tests {
    use super::{
        CharacterCreateRequest, CharacterUpdateRequest, create_character, update_character,
    };

    #[test]
    fn automation_replacement_requires_nullable_bindings_and_preserves_clear_semantics() {
        let body = serde_json::json!({
            "diary_enabled": false, "diary_auto_rule": {"time":"23:00"},
            "moment_enabled": true, "moment_auto_rule": {"mode":"fixed_time","daily_max_posts":1,"fixed_time":{"time":"20:00"}},
            "diary_template_id": null, "moment_template_id": uuid::Uuid::new_v4(),
            "diary_scheme_id": null, "moment_scheme_id": null
        });
        for field in [
            "diary_template_id",
            "moment_template_id",
            "diary_scheme_id",
            "moment_scheme_id",
        ] {
            let mut missing = body.clone();
            missing.as_object_mut().unwrap().remove(field);
            assert!(serde_json::from_value::<super::CharacterAutomationRequest>(missing).is_err());
        }
        let request: super::CharacterAutomationRequest = serde_json::from_value(body).unwrap();
        let patch = CharacterUpdateRequest::from(request);
        assert_eq!(patch.diary_template_id, super::NullablePatchField::Null);
        assert_eq!(patch.diary_scheme_id, super::NullablePatchField::Null);
        assert_eq!(patch.moment_scheme_id, super::NullablePatchField::Null);
        assert!(matches!(
            patch.moment_template_id,
            super::NullablePatchField::Value(_)
        ));
        assert_eq!(patch.prompt_template_id, super::NullablePatchField::Missing);
        assert_eq!(patch.diary_enabled, Some(false));
    }

    fn user() -> crate::public_api::middleware::AuthUser {
        crate::public_api::middleware::AuthUser {
            id: uuid::Uuid::new_v4(),
            email: "rules@example.com".into(),
            username: "rules".into(),
            timezone: "Asia/Shanghai".into(),
            display_settings: serde_json::json!({}),
            status: "active".into(),
            role: "user".into(),
            last_online_at: None,
        }
    }

    #[tokio::test]
    async fn auto_rule_create_and_patch_reject_invalid_values_before_database_access() {
        use axum::{
            Json,
            extract::{Path, State},
            http::{HeaderMap, StatusCode},
        };
        for rule in ["diary_auto_rule", "moment_auto_rule"] {
            let mut body = serde_json::json!({"name":"Magi"});
            body[rule] = serde_json::json!({"invalid":true});
            let created = create_character(
                State(crate::app::AppState::test_stub()),
                user(),
                HeaderMap::new(),
                Json(serde_json::from_value(body.clone()).unwrap()),
            )
            .await
            .unwrap_err();
            assert_eq!(created.status, StatusCode::UNPROCESSABLE_ENTITY);
            assert_eq!(created.code, Some("invalid_auto_rule"));
            let updated = update_character(
                Path(uuid::Uuid::new_v4()),
                State(crate::app::AppState::test_stub()),
                user(),
                Json(serde_json::from_value(body).unwrap()),
            )
            .await
            .unwrap_err();
            assert_eq!(updated.status, StatusCode::UNPROCESSABLE_ENTITY);
            assert_eq!(updated.code, Some("invalid_auto_rule"));
        }
    }

    #[tokio::test]
    async fn create_character_rejects_blank_idempotency_key_and_allows_absent_key() {
        use axum::{
            Json,
            extract::State,
            http::{HeaderMap, HeaderValue, StatusCode},
        };
        let mut headers = HeaderMap::new();
        headers.insert("idempotency-key", HeaderValue::from_static("  bad  "));
        let err = create_character(
            State(crate::app::AppState::test_stub()),
            user(),
            headers,
            Json(serde_json::from_str(r#"{"name":"Magi"}"#).unwrap()),
        )
        .await
        .unwrap_err();
        assert_eq!(err.status, StatusCode::BAD_REQUEST);

        let missing_err = create_character(
            State(crate::app::AppState::test_stub()),
            user(),
            HeaderMap::new(),
            Json(serde_json::from_str(r#"{"name":"Magi"}"#).unwrap()),
        )
        .await
        .unwrap_err();
        assert_eq!(missing_err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(missing_err.detail, "database pool not configured");
    }

    #[test]
    fn character_contract_has_one_memory_switch() {
        let create: CharacterCreateRequest = serde_json::from_str(r#"{"name":"Magi"}"#).unwrap();
        assert!(create.memory_enabled);
        let update: CharacterUpdateRequest =
            serde_json::from_str(r#"{"memory_enabled":false}"#).unwrap();
        assert_eq!(update.memory_enabled, Some(false));
    }
}
