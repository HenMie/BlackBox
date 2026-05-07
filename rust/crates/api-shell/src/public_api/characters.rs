use axum::{
    Json,
    extract::{Path, State},
};
use chrono::{DateTime, Utc};
use serde::Serialize;
use serde_json::Value;
use sqlx::{PgPool, Row};
use uuid::Uuid;

use super::{error::ApiError, middleware::AuthUser};
use crate::{
    CharacterMemoryRecallConfigPayload, app::AppState,
    character_memory_recall::build_character_response_memory_recall_payload,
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

fn db_pool(state: &AppState) -> Result<&PgPool, ApiError> {
    state
        .db_pool
        .as_ref()
        .ok_or_else(|| ApiError::internal("database pool not configured"))
}

fn select_character_columns() -> &'static str {
    "SELECT id, created_at, updated_at, name, avatar_url, is_default, embedding_model, embedding_dim, \
     memory_recall_enabled, memory_write_enabled, memory_recall_visible_in_chat, memory_write_visible_in_chat, \
     prompt_template_id, diary_template_id, moment_template_id, chat_scheme_id, diary_scheme_id, moment_scheme_id, \
     diary_enabled, diary_auto_rule, moment_enabled, moment_auto_rule, festivals_enabled, memory_recall_config \
     FROM ai_characters"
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

#[cfg(test)]
mod tests {
    use axum::{
        extract::{Path, State},
        http::StatusCode,
    };
    use chrono::{DateTime, Utc};
    use serde_json::json;
    use uuid::Uuid;

    use super::{
        CharacterRow, get_character, list_characters, response_from_row, select_character_columns,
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
}
