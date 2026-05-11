use axum::{
    Json,
    extract::{Path, State},
    http::StatusCode,
};
use blackbox_auth::{decrypt_api_key, encrypt_api_key, key_hint};
use blackbox_provider_gateway::validate_provider_api_key;
use chrono::{DateTime, Utc};
use serde::Deserialize;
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

#[derive(Debug, Clone)]
struct ProviderCredentialValidationRow {
    provider: String,
    encrypted_key: String,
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

#[derive(Debug, serde::Serialize, PartialEq, Eq)]
pub struct ProviderCredentialValidateResponse {
    pub provider: String,
    pub is_valid: bool,
    pub message: String,
}

#[derive(Debug, Deserialize)]
pub struct ProviderCredentialCreateRequest {
    pub provider: String,
    pub api_key: String,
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

fn validation_row_from_pg(row: sqlx::postgres::PgRow) -> ProviderCredentialValidationRow {
    ProviderCredentialValidationRow {
        provider: row.get("provider"),
        encrypted_key: row.get("encrypted_key"),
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

fn provider_credential_validation_query() -> &'static str {
    "SELECT provider, encrypted_key \
     FROM user_provider_credentials WHERE id = $1 AND user_id = $2"
}

fn provider_credential_update_query() -> &'static str {
    "UPDATE user_provider_credentials \
     SET encrypted_key = $1, key_hint = $2, is_valid = TRUE, updated_at = NOW() \
     WHERE user_id = $3 AND provider = $4 \
     RETURNING id, created_at, updated_at, provider, key_hint, is_valid"
}

fn provider_credential_insert_query() -> &'static str {
    "INSERT INTO user_provider_credentials \
     (id, user_id, provider, encrypted_key, key_hint, is_valid) \
     VALUES ($1, $2, $3, $4, $5, TRUE) \
     RETURNING id, created_at, updated_at, provider, key_hint, is_valid"
}

fn provider_credential_delete_query() -> &'static str {
    "DELETE FROM user_provider_credentials WHERE id = $1 AND user_id = $2"
}

fn provider_credential_validation_update_query() -> &'static str {
    "UPDATE user_provider_credentials \
     SET is_valid = $1, updated_at = NOW() \
     WHERE id = $2 AND user_id = $3"
}

fn validate_provider_credential_create(
    body: &ProviderCredentialCreateRequest,
) -> Result<(), ApiError> {
    let provider_len = body.provider.chars().count();
    if !(1..=50).contains(&provider_len) {
        return Err(ApiError::unprocessable(
            "provider must be between 1 and 50 characters",
        ));
    }
    if body.api_key.is_empty() {
        return Err(ApiError::unprocessable("api_key must be non-empty"));
    }
    Ok(())
}

fn encryption_key_from_env() -> Result<String, ApiError> {
    std::env::var("ENCRYPTION_KEY")
        .map_err(|_| ApiError::internal("ENCRYPTION_KEY is not configured"))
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

pub async fn create_credential(
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<ProviderCredentialCreateRequest>,
) -> Result<(StatusCode, Json<ProviderCredentialResponse>), ApiError> {
    validate_provider_credential_create(&body)?;
    let pool = db_pool(&state)?;
    let encryption_key = encryption_key_from_env()?;
    let encrypted_key = encrypt_api_key(&body.api_key, &encryption_key)
        .map_err(|_| ApiError::internal("Failed to encrypt provider credential"))?;
    let key_hint = key_hint(&body.api_key);

    if let Some(row) = sqlx::query(provider_credential_update_query())
        .bind(&encrypted_key)
        .bind(&key_hint)
        .bind(user.id)
        .bind(&body.provider)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to update provider credential"))?
    {
        return Ok((
            StatusCode::CREATED,
            Json(response_from_row(row_from_pg(row))),
        ));
    }

    let row = sqlx::query(provider_credential_insert_query())
        .bind(Uuid::new_v4())
        .bind(user.id)
        .bind(&body.provider)
        .bind(&encrypted_key)
        .bind(&key_hint)
        .fetch_one(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to create provider credential"))?;

    Ok((
        StatusCode::CREATED,
        Json(response_from_row(row_from_pg(row))),
    ))
}

pub async fn delete_credential(
    Path(credential_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<StatusCode, ApiError> {
    let pool = db_pool(&state)?;
    let result = sqlx::query(provider_credential_delete_query())
        .bind(credential_id)
        .bind(user.id)
        .execute(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to delete provider credential"))?;
    if result.rows_affected() == 0 {
        return Err(ApiError::not_found("User Provider Credential not found"));
    }
    Ok(StatusCode::NO_CONTENT)
}

pub async fn validate_credential(
    Path(credential_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<ProviderCredentialValidateResponse>, ApiError> {
    let pool = db_pool(&state)?;
    let row = sqlx::query(provider_credential_validation_query())
        .bind(credential_id)
        .bind(user.id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to get provider credential"))?
        .ok_or_else(|| ApiError::not_found("User Provider Credential not found"))?;
    let credential = validation_row_from_pg(row);
    let encryption_key = encryption_key_from_env()?;
    let api_key = decrypt_api_key(&credential.encrypted_key, &encryption_key)
        .map_err(|_| ApiError::internal("Failed to decrypt provider credential"))?;
    let (is_valid, message) = validate_provider_api_key(&credential.provider, &api_key, None).await;

    sqlx::query(provider_credential_validation_update_query())
        .bind(is_valid)
        .bind(credential_id)
        .bind(user.id)
        .execute(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to update provider credential validation"))?;

    Ok(Json(ProviderCredentialValidateResponse {
        provider: credential.provider,
        is_valid,
        message,
    }))
}

#[cfg(test)]
mod tests {
    use axum::extract::State;
    use chrono::{DateTime, Utc};
    use uuid::Uuid;

    use super::{
        ProviderCredentialCreateRequest, ProviderCredentialRow, ProviderCredentialValidationRow,
        create_credential, delete_credential, get_credential, list_credentials,
        provider_credential_delete_query, provider_credential_detail_query,
        provider_credential_insert_query, provider_credential_update_query,
        provider_credential_validation_query, provider_credential_validation_update_query,
        provider_credentials_list_query, response_from_row, validate_credential,
        validate_provider_credential_create,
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

    fn credential_validation_row() -> ProviderCredentialValidationRow {
        ProviderCredentialValidationRow {
            provider: "openai".to_string(),
            encrypted_key: "cipher-text".to_string(),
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

    #[test]
    fn provider_credential_write_sidecar_validators_match_python_schema_bounds() {
        validate_provider_credential_create(&ProviderCredentialCreateRequest {
            provider: "openai".to_string(),
            api_key: "sk-test-123456".to_string(),
        })
        .expect("valid credential create request");

        assert_eq!(
            validate_provider_credential_create(&ProviderCredentialCreateRequest {
                provider: "".to_string(),
                api_key: "sk-test-123456".to_string(),
            })
            .expect_err("provider is required")
            .detail,
            "provider must be between 1 and 50 characters"
        );
        assert_eq!(
            validate_provider_credential_create(&ProviderCredentialCreateRequest {
                provider: "openai".to_string(),
                api_key: "".to_string(),
            })
            .expect_err("api_key is required")
            .detail,
            "api_key must be non-empty"
        );
    }

    #[test]
    fn provider_credential_write_sidecar_preserves_secret_write_shape() {
        let joined = format!(
            "{} {} {}",
            provider_credential_update_query(),
            provider_credential_insert_query(),
            provider_credential_delete_query(),
        );

        assert!(joined.contains("encrypted_key = $1"));
        assert!(joined.contains("key_hint = $2"));
        assert!(joined.contains("is_valid = TRUE"));
        assert!(joined.contains("WHERE user_id = $3 AND provider = $4"));
        assert!(joined.contains("WHERE id = $1 AND user_id = $2"));
        assert!(!joined.contains("api_key"));
        assert!(!joined.contains("SELECT encrypted_key"));
        assert!(!joined.contains("base_url"));
    }

    #[test]
    fn provider_credential_validate_sidecar_preserves_secret_status_write_shape() {
        let joined = format!(
            "{} {}",
            provider_credential_validation_query(),
            provider_credential_validation_update_query(),
        );
        let validation_row = credential_validation_row();

        assert_eq!(validation_row.provider, "openai");
        assert_eq!(validation_row.encrypted_key, "cipher-text");
        assert!(joined.contains("SELECT provider, encrypted_key"));
        assert!(joined.contains("FROM user_provider_credentials WHERE id = $1 AND user_id = $2"));
        assert!(joined.contains("SET is_valid = $1, updated_at = NOW()"));
        assert!(joined.contains("WHERE id = $2 AND user_id = $3"));
        assert!(!joined.contains("base_url"));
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

    #[tokio::test]
    async fn provider_credential_write_sidecar_valid_requests_reach_db_pool_boundary() {
        let delete_err = delete_credential(
            axum::extract::Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000030").expect("uuid should parse"),
            ),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("valid delete should reach db pool boundary while handler remains unmounted");

        assert_eq!(
            delete_err.status,
            axum::http::StatusCode::INTERNAL_SERVER_ERROR
        );
        assert_eq!(delete_err.detail, "database pool not configured");

        let create_err = create_credential(
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
            axum::Json(ProviderCredentialCreateRequest {
                provider: "openai".to_string(),
                api_key: "sk-test-123456".to_string(),
            }),
        )
        .await
        .expect_err(
            "valid create should reach db pool/encryption boundary while handler remains unmounted",
        );

        assert_eq!(
            create_err.status,
            axum::http::StatusCode::INTERNAL_SERVER_ERROR
        );
        assert!(
            create_err.detail == "database pool not configured"
                || create_err.detail == "ENCRYPTION_KEY is not configured"
        );

        let validate_err = validate_credential(
            axum::extract::Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000030").expect("uuid should parse"),
            ),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("valid validate should reach db pool boundary while handler remains unmounted");

        assert_eq!(
            validate_err.status,
            axum::http::StatusCode::INTERNAL_SERVER_ERROR
        );
        assert_eq!(validate_err.detail, "database pool not configured");
    }
}
