use std::collections::HashMap;

use axum::{
    Json,
    extract::{Path, Query, State},
};
use chrono::{DateTime, Utc};
use serde::Deserialize;
use sqlx::{PgPool, Postgres, QueryBuilder, Row};
use uuid::Uuid;

use super::{error::ApiError, middleware::AuthUser};
use crate::{PromptVariableCatalogContracts, app::AppState, prompt_variable_catalog_contracts};

#[derive(Debug, Deserialize, Default)]
pub struct PromptVariablesQuery {
    pub scope: Option<String>,
}

#[derive(Debug, Deserialize, Default)]
pub struct PromptTemplatesQuery {
    pub scope: Option<String>,
    pub character_id: Option<Uuid>,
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
            let template_id = scheme_ids[idx]
                .and_then(|scheme_id| scheme_to_template.get(&scheme_id).copied())
                .or(legacy_templates[idx]);
            if let Some(template_id) = template_id {
                *counts.entry(template_id).or_insert(0) += 1;
            }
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

#[cfg(test)]
mod tests {
    use std::collections::HashMap;

    use axum::{Json, extract::Query};
    use chrono::{DateTime, Utc};
    use uuid::Uuid;

    use super::{
        CharacterTemplateBindingRow, PromptBlockRow, PromptTemplateRow, PromptTemplatesQuery,
        PromptVariablesQuery, count_template_bindings_from_rows, list_templates, list_variables,
        response_from_block, response_from_template,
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
}
