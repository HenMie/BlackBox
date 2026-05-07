use axum::{
    Json,
    extract::{Path, State},
};
use chrono::{DateTime, Utc};
use sqlx::{PgPool, Row};
use uuid::Uuid;

use super::{error::ApiError, middleware::AuthUser};
use crate::app::AppState;

#[derive(Debug, Clone)]
struct ProviderCredentialRow {
    id: Uuid,
    created_at: DateTime<Utc>,
    updated_at: DateTime<Utc>,
    provider: String,
    key_hint: Option<String>,
    is_valid: bool,
}

#[derive(Debug, serde::Serialize, PartialEq, Eq)]
pub struct ProviderCredentialResponse {
    pub id: Uuid,
    pub created_at: DateTime<Utc>,
    pub updated_at: DateTime<Utc>,
    pub provider: String,
    pub key_hint: Option<String>,
    pub is_valid: bool,
}

fn db_pool(state: &AppState) -> Result<&PgPool, ApiError> {
    state
        .db_pool
        .as_ref()
        .ok_or_else(|| ApiError::internal("database pool not configured"))
}

fn row_from_pg(row: sqlx::postgres::PgRow) -> ProviderCredentialRow {
    ProviderCredentialRow {
        id: row.get("id"),
        created_at: row.get("created_at"),
        updated_at: row.get("updated_at"),
        provider: row.get("provider"),
        key_hint: row.get("key_hint"),
        is_valid: row.get("is_valid"),
    }
}

fn response_from_row(row: ProviderCredentialRow) -> ProviderCredentialResponse {
    ProviderCredentialResponse {
        id: row.id,
        created_at: row.created_at,
        updated_at: row.updated_at,
        provider: row.provider,
        key_hint: row.key_hint,
        is_valid: row.is_valid,
    }
}

fn provider_credentials_list_query() -> &'static str {
    "SELECT id, created_at, updated_at, provider, key_hint, is_valid \
     FROM user_provider_credentials WHERE user_id = $1 ORDER BY created_at"
}

fn provider_credential_detail_query() -> &'static str {
    "SELECT id, created_at, updated_at, provider, key_hint, is_valid \
     FROM user_provider_credentials WHERE id = $1 AND user_id = $2"
}

pub async fn list_credentials(
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Vec<ProviderCredentialResponse>>, ApiError> {
    let pool = db_pool(&state)?;
    let rows = sqlx::query(provider_credentials_list_query())
        .bind(user.id)
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to list provider credentials"))?;

    Ok(Json(
        rows.into_iter()
            .map(row_from_pg)
            .map(response_from_row)
            .collect(),
    ))
}

pub async fn get_credential(
    Path(credential_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<ProviderCredentialResponse>, ApiError> {
    let pool = db_pool(&state)?;
    let row = sqlx::query(provider_credential_detail_query())
        .bind(credential_id)
        .bind(user.id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to get provider credential"))?
        .ok_or_else(|| ApiError::not_found("User Provider Credential not found"))?;

    Ok(Json(response_from_row(row_from_pg(row))))
}

#[cfg(test)]
mod tests {
    use axum::extract::State;
    use chrono::{DateTime, Utc};
    use uuid::Uuid;

    use super::{
        ProviderCredentialRow, get_credential, list_credentials, provider_credential_detail_query,
        provider_credentials_list_query, response_from_row,
    };
    use crate::{app::AppState, public_api::middleware::AuthUser};
    use blackbox_runtime_kernel::RuntimeMode;

    fn sample_user() -> AuthUser {
        AuthUser {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000003031").expect("uuid should parse"),
            email: "providers@example.com".to_string(),
            username: "providers".to_string(),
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

    fn credential_row() -> ProviderCredentialRow {
        ProviderCredentialRow {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000000030").expect("uuid should parse"),
            created_at: ts("2026-01-01T00:00:00Z"),
            updated_at: ts("2026-01-01T00:00:00Z"),
            provider: "openai".to_string(),
            key_hint: Some("sk-a...7890".to_string()),
            is_valid: true,
        }
    }

    #[test]
    fn provider_credentials_public_handler_prep_matches_read_contract_shape() {
        let response = response_from_row(credential_row());

        assert_eq!(response.provider, "openai");
        assert_eq!(response.key_hint.as_deref(), Some("sk-a...7890"));
        assert!(response.is_valid);
    }

    #[test]
    fn provider_credentials_public_handler_prep_is_read_only_query_shape() {
        let joined = format!(
            "{} {}",
            provider_credentials_list_query(),
            provider_credential_detail_query()
        );

        assert!(joined.contains("FROM user_provider_credentials"));
        assert!(joined.contains("WHERE user_id = $1"));
        assert!(joined.contains("WHERE id = $1 AND user_id = $2"));
        assert!(joined.contains("ORDER BY created_at"));
        assert!(!joined.contains("encrypted_key"));
        assert!(!joined.contains("INSERT"));
        assert!(!joined.contains("UPDATE"));
        assert!(!joined.contains("DELETE"));
    }

    #[tokio::test]
    async fn provider_credential_detail_valid_request_reaches_db_pool_boundary() {
        let err = get_credential(
            axum::extract::Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000030").expect("uuid should parse"),
            ),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("valid request should reach db pool boundary while handler remains unmounted");

        assert_eq!(err.status, axum::http::StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn provider_credentials_valid_request_reaches_db_pool_boundary() {
        let err = list_credentials(
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("valid request should reach db pool boundary while handler remains unmounted");

        assert_eq!(err.status, axum::http::StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }
}
