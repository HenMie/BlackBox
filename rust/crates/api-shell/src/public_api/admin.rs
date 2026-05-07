use axum::{
    Json,
    extract::{Path, State},
};
use chrono::{DateTime, Utc};
use serde::Serialize;
use sqlx::{PgPool, Row};
use uuid::Uuid;

use super::{error::ApiError, middleware::AdminUser};
use crate::app::AppState;

const GLOBAL_SYSTEM_SETTINGS_SCOPE: &str = "global";

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct AdminSystemSettingsResponse {
    pub allow_public_registration: bool,
    pub created_at: DateTime<Utc>,
    pub updated_at: DateTime<Utc>,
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

#[cfg(test)]
mod tests {
    use axum::{extract::Path, extract::State, http::StatusCode};
    use chrono::{DateTime, Utc};
    use serde_json::json;
    use uuid::Uuid;

    use super::{
        AdminStatsResponse, AdminStatsRow, AdminSystemSettingsResponse, AdminUserResponse,
        AdminUserRow, SystemSettingsRow, admin_stats_query, admin_stats_response_from_row,
        admin_user_detail_query, admin_user_response_from_row, read_admin_stats, read_admin_user,
        read_system_settings, response_from_row, system_settings_query,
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

    fn sample_user_id() -> Uuid {
        Uuid::parse_str("00000000-0000-0000-0000-000000009111").expect("uuid should parse")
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
        let response = admin_user_response_from_row(AdminUserRow {
            id: sample_user_id(),
            email: "user@example.com".to_string(),
            username: "User".to_string(),
            role: "user".to_string(),
            status: "active".to_string(),
            timezone: "Asia/Shanghai".to_string(),
            last_online_at: Some(ts("2026-01-03T00:00:00Z")),
            created_at: ts("2026-01-01T00:00:00Z"),
            updated_at: ts("2026-01-02T00:00:00Z"),
        });

        assert_eq!(
            response,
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
        );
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

    #[tokio::test]
    async fn read_admin_stats_valid_request_reaches_db_pool_boundary() {
        let err = read_admin_stats(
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

    #[tokio::test]
    async fn read_admin_user_valid_request_reaches_db_pool_boundary() {
        let err = read_admin_user(
            Path(sample_user_id()),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_admin(),
        )
        .await
        .expect_err(
            "valid admin user detail request should reach db pool boundary while handler remains unmounted",
        );

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }
}
