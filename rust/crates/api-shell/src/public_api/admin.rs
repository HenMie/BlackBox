use axum::{Json, extract::State};
use chrono::{DateTime, Utc};
use serde::Serialize;
use sqlx::{PgPool, Row};

use super::{error::ApiError, middleware::AdminUser};
use crate::app::AppState;

const GLOBAL_SYSTEM_SETTINGS_SCOPE: &str = "global";

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct AdminSystemSettingsResponse {
    pub allow_public_registration: bool,
    pub created_at: DateTime<Utc>,
    pub updated_at: DateTime<Utc>,
}

#[derive(Debug, Clone)]
struct SystemSettingsRow {
    allow_public_registration: bool,
    created_at: DateTime<Utc>,
    updated_at: DateTime<Utc>,
}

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

fn row_from_pg(row: sqlx::postgres::PgRow) -> SystemSettingsRow {
    SystemSettingsRow {
        allow_public_registration: row.get("allow_public_registration"),
        created_at: row.get("created_at"),
        updated_at: row.get("updated_at"),
    }
}

fn response_from_row(row: SystemSettingsRow) -> AdminSystemSettingsResponse {
    AdminSystemSettingsResponse {
        allow_public_registration: row.allow_public_registration,
        created_at: row.created_at,
        updated_at: row.updated_at,
    }
}

pub async fn read_system_settings(
    State(state): State<AppState>,
    _admin: AdminUser,
) -> Result<Json<AdminSystemSettingsResponse>, ApiError> {
    let pool = db_pool(&state)?;
    let row = sqlx::query(system_settings_query())
        .bind(GLOBAL_SYSTEM_SETTINGS_SCOPE)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load system settings"))?
        .ok_or_else(|| ApiError::not_found("System settings not found"))?;

    Ok(Json(response_from_row(row_from_pg(row))))
}

#[cfg(test)]
mod tests {
    use axum::{extract::State, http::StatusCode};
    use chrono::{DateTime, Utc};
    use serde_json::json;
    use uuid::Uuid;

    use super::{
        AdminSystemSettingsResponse, SystemSettingsRow, read_system_settings, response_from_row,
        system_settings_query,
    };
    use crate::{
        app::AppState,
        public_api::middleware::{AdminUser, AuthUser},
    };
    use blackbox_runtime_kernel::RuntimeMode;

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
    fn admin_system_settings_public_handler_prep_is_read_only_query_shape() {
        let query = system_settings_query();

        assert!(query.contains("FROM system_settings"));
        assert!(query.contains("WHERE scope = $1"));
        assert!(query.contains("LIMIT 1"));
        assert!(!query.contains("INSERT"));
        assert!(!query.contains("UPDATE"));
        assert!(!query.contains("admin_audit_logs"));
    }

    #[tokio::test]
    async fn read_system_settings_valid_request_reaches_db_pool_boundary() {
        let err = read_system_settings(
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_admin(),
        )
        .await
        .expect_err(
            "valid admin request should reach db pool boundary while handler remains unmounted",
        );

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }
}
