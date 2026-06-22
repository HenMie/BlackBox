use axum::{
    extract::FromRequestParts,
    http::{HeaderMap, request::Parts},
};
use blackbox_auth::decode_token;
use chrono::{DateTime, Utc};
use sqlx::{PgPool, Row};
use uuid::Uuid;

use super::error::ApiError;
use crate::app::AppState;

#[derive(Debug, Clone)]
pub struct AuthUser {
    pub id: Uuid,
    pub email: String,
    pub username: String,
    pub timezone: String,
    pub display_settings: serde_json::Value,
    pub status: String,
    pub role: String,
    pub last_online_at: Option<DateTime<Utc>>,
}

fn extract_bearer_token(headers: &HeaderMap) -> Option<&str> {
    headers
        .get("authorization")
        .and_then(|v| v.to_str().ok())
        .and_then(|v| v.strip_prefix("Bearer "))
}

pub(crate) async fn load_user_by_id(
    pool: &PgPool,
    user_id: Uuid,
) -> Result<Option<AuthUser>, sqlx::Error> {
    let row = sqlx::query(
        "SELECT id, email, username, timezone, display_settings, status, role, last_online_at \
         FROM users WHERE id = $1",
    )
    .bind(user_id)
    .fetch_optional(pool)
    .await?;

    Ok(row.map(|r| AuthUser {
        id: r.get("id"),
        email: r.get("email"),
        username: r.get("username"),
        timezone: r.get("timezone"),
        display_settings: r.get("display_settings"),
        status: r.get("status"),
        role: r.get("role"),
        last_online_at: r.get("last_online_at"),
    }))
}

impl FromRequestParts<AppState> for AuthUser {
    type Rejection = ApiError;

    async fn from_request_parts(
        parts: &mut Parts,
        state: &AppState,
    ) -> Result<Self, Self::Rejection> {
        let pool = state
            .db_pool
            .as_ref()
            .ok_or_else(|| ApiError::internal("database pool not configured"))?;
        let auth_settings = state
            .auth_settings
            .as_ref()
            .ok_or_else(|| ApiError::internal("auth settings not configured"))?;

        let token = extract_bearer_token(&parts.headers)
            .ok_or_else(|| ApiError::unauthorized("Missing authorization header"))?;

        let claims = decode_token(token, auth_settings)
            .map_err(|_| ApiError::unauthorized("Invalid or expired token"))?;

        if claims.token_type != "access" {
            return Err(ApiError::unauthorized("Invalid or expired token"));
        }

        let user_id: Uuid = claims
            .sub
            .parse()
            .map_err(|_| ApiError::unauthorized("Invalid token payload"))?;

        let user = load_user_by_id(pool, user_id)
            .await
            .map_err(|_| ApiError::internal("Failed to verify user"))?
            .ok_or_else(|| ApiError::unauthorized("User not found or disabled"))?;

        if user.status != "active" && user.status != "restoring" {
            return Err(ApiError::unauthorized("User not found or disabled"));
        }

        if user.status == "restoring" {
            let method = &parts.method;
            if method != "GET" && method != "HEAD" && method != "OPTIONS" {
                return Err(ApiError::conflict("Data restore in progress. Please wait."));
            }
        }

        Ok(user)
    }
}

#[derive(Debug, Clone)]
pub struct AdminUser(pub AuthUser);

impl FromRequestParts<AppState> for AdminUser {
    type Rejection = ApiError;

    async fn from_request_parts(
        parts: &mut Parts,
        state: &AppState,
    ) -> Result<Self, Self::Rejection> {
        let user = AuthUser::from_request_parts(parts, state).await?;
        if user.role != "admin" {
            return Err(ApiError::forbidden("Admin access required"));
        }
        Ok(AdminUser(user))
    }
}
