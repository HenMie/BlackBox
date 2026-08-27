use axum::{Json, extract::Path, extract::State, http::StatusCode};
use chrono::{DateTime, NaiveDate, Utc};
use serde::{Deserialize, Serialize};
use sqlx::{PgPool, Row};
use uuid::Uuid;

use super::{
    error::{ApiError, ErrorBody},
    middleware::AuthUser,
};
use crate::app::AppState;

#[derive(Debug, Deserialize, utoipa::ToSchema)]
#[serde(deny_unknown_fields)]
pub struct UserProfileCreate {
    pub username: String,
    pub avatar_url: Option<String>,
    pub persona: Option<String>,
    pub signature: Option<String>,
    pub birthday: Option<NaiveDate>,
}

#[derive(Debug, Deserialize, utoipa::ToSchema)]
#[serde(deny_unknown_fields)]
pub struct UserProfileUpdate {
    pub username: Option<String>,
    /// Omit to keep; `null` clears; a value sets it.
    #[serde(default)]
    #[schema(value_type = Option<String>, required = false)]
    pub avatar_url: Option<Option<String>>,
    /// Omit to keep; `null` clears; a value sets it.
    #[serde(default)]
    #[schema(value_type = Option<String>, required = false)]
    pub persona: Option<Option<String>>,
    /// Omit to keep; `null` clears; a value sets it.
    #[serde(default)]
    #[schema(value_type = Option<String>, required = false)]
    pub signature: Option<Option<String>>,
    /// Omit to keep; `null` clears; a value sets it.
    #[serde(default)]
    #[schema(value_type = Option<NaiveDate>, required = false)]
    pub birthday: Option<Option<NaiveDate>>,
}

#[derive(Debug, Serialize, utoipa::ToSchema)]
pub struct UserProfileResponse {
    pub id: Uuid,
    pub created_at: DateTime<Utc>,
    pub updated_at: DateTime<Utc>,
    pub username: String,
    pub avatar_url: Option<String>,
    pub persona: Option<String>,
    pub signature: Option<String>,
    pub birthday: Option<NaiveDate>,
    pub is_default: bool,
}

struct UserProfileRow {
    id: Uuid,
    created_at: DateTime<Utc>,
    updated_at: DateTime<Utc>,
    username: String,
    avatar_url: Option<String>,
    persona: Option<String>,
    signature: Option<String>,
    birthday: Option<NaiveDate>,
    is_default: bool,
}

fn db_pool(state: &AppState) -> Result<&PgPool, ApiError> {
    state
        .db_pool
        .as_ref()
        .ok_or_else(|| ApiError::internal("database pool not configured"))
}

fn validate_username(username: &str) -> Result<(), ApiError> {
    let len = username.chars().count();
    if len == 0 || len > 100 {
        return Err(ApiError::unprocessable(
            "username must be between 1 and 100 characters",
        ));
    }
    Ok(())
}

fn validate_signature(signature: Option<&str>) -> Result<(), ApiError> {
    if let Some(signature) = signature
        && signature.chars().count() > 500
    {
        return Err(ApiError::unprocessable(
            "signature must be at most 500 characters",
        ));
    }
    Ok(())
}

fn response_from_row(row: UserProfileRow) -> UserProfileResponse {
    UserProfileResponse {
        id: row.id,
        created_at: row.created_at,
        updated_at: row.updated_at,
        username: row.username,
        avatar_url: row.avatar_url,
        persona: row.persona,
        signature: row.signature,
        birthday: row.birthday,
        is_default: row.is_default,
    }
}

fn row_from_pg(row: sqlx::postgres::PgRow) -> UserProfileRow {
    UserProfileRow {
        id: row.get("id"),
        created_at: row.get("created_at"),
        updated_at: row.get("updated_at"),
        username: row.get("username"),
        avatar_url: row.get("avatar_url"),
        persona: row.get("persona"),
        signature: row.get("signature"),
        birthday: row.get("birthday"),
        is_default: row.get("is_default"),
    }
}

async fn get_owned_profile_row(
    pool: &PgPool,
    profile_id: Uuid,
    user_id: Uuid,
) -> Result<UserProfileRow, ApiError> {
    let row = sqlx::query(
        "SELECT id, created_at, updated_at, username, avatar_url, persona, signature, birthday, is_default \
         FROM user_profiles WHERE id = $1 AND user_id = $2 LIMIT 1",
    )
    .bind(profile_id)
    .bind(user_id)
    .fetch_optional(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load user profile"))?
    .ok_or_else(|| ApiError::not_found("User profile not found"))?;

    Ok(row_from_pg(row))
}

async fn count_user_profiles(pool: &PgPool, user_id: Uuid) -> Result<i64, ApiError> {
    let row = sqlx::query("SELECT COUNT(*)::BIGINT AS count FROM user_profiles WHERE user_id = $1")
        .bind(user_id)
        .fetch_one(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to count user profiles"))?;
    Ok(row.get("count"))
}

async fn count_bound_conversations(
    pool: &PgPool,
    user_id: Uuid,
    profile_id: Uuid,
) -> Result<i64, ApiError> {
    let row = sqlx::query(
        "SELECT COUNT(*)::BIGINT AS count FROM conversations WHERE user_id = $1 AND user_profile_id = $2",
    )
    .bind(user_id)
    .bind(profile_id)
    .fetch_one(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to count bound conversations"))?;
    Ok(row.get("count"))
}

#[utoipa::path(
    post,
    path = "/api/v1/user-profiles",
    tag = "user-profiles",
    request_body = UserProfileCreate,
    responses(
        (status = 201, description = "User profile created (never default; use set-default to promote)", body = UserProfileResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 422, description = "Validation failed", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn create_profile(
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<UserProfileCreate>,
) -> Result<(StatusCode, Json<UserProfileResponse>), ApiError> {
    validate_username(&body.username)?;
    validate_signature(body.signature.as_deref())?;
    let pool = db_pool(&state)?;

    let row = sqlx::query(
        "INSERT INTO user_profiles \
         (id, user_id, username, avatar_url, persona, signature, birthday, is_default) \
         VALUES ($1, $2, $3, $4, $5, $6, $7, FALSE) \
         RETURNING id, created_at, updated_at, username, avatar_url, persona, signature, birthday, is_default",
    )
    .bind(Uuid::new_v4())
    .bind(user.id)
    .bind(body.username)
    .bind(body.avatar_url)
    .bind(body.persona)
    .bind(body.signature)
    .bind(body.birthday)
    .fetch_one(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to create user profile"))?;

    Ok((
        StatusCode::CREATED,
        Json(response_from_row(row_from_pg(row))),
    ))
}

#[utoipa::path(
    get,
    path = "/api/v1/user-profiles",
    tag = "user-profiles",
    responses(
        (status = 200, description = "User profiles ordered by created_at", body = Vec<UserProfileResponse>),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn list_profiles(
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Vec<UserProfileResponse>>, ApiError> {
    let pool = db_pool(&state)?;
    let rows = sqlx::query(
        "SELECT id, created_at, updated_at, username, avatar_url, persona, signature, birthday, is_default \
         FROM user_profiles WHERE user_id = $1 ORDER BY created_at",
    )
    .bind(user.id)
    .fetch_all(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to list user profiles"))?;

    Ok(Json(
        rows.into_iter()
            .map(row_from_pg)
            .map(response_from_row)
            .collect(),
    ))
}

pub async fn get_profile(
    Path(profile_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<UserProfileResponse>, ApiError> {
    let pool = db_pool(&state)?;
    Ok(Json(response_from_row(
        get_owned_profile_row(pool, profile_id, user.id).await?,
    )))
}

#[utoipa::path(
    patch,
    path = "/api/v1/user-profiles/{profile_id}",
    tag = "user-profiles",
    params(("profile_id" = Uuid, Path, description = "User profile id")),
    request_body = UserProfileUpdate,
    responses(
        (status = 200, description = "User profile updated", body = UserProfileResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "User profile not found", body = ErrorBody),
        (status = 422, description = "Validation failed", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn update_profile(
    Path(profile_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<UserProfileUpdate>,
) -> Result<Json<UserProfileResponse>, ApiError> {
    if let Some(username) = body.username.as_deref() {
        validate_username(username)?;
    }
    validate_signature(body.signature.as_ref().and_then(|value| value.as_deref()))?;
    let pool = db_pool(&state)?;

    let existing = get_owned_profile_row(pool, profile_id, user.id).await?;
    let row = sqlx::query(
        "UPDATE user_profiles SET \
         username = $1, avatar_url = $2, persona = $3, signature = $4, birthday = $5, updated_at = NOW() \
         WHERE id = $6 AND user_id = $7 \
         RETURNING id, created_at, updated_at, username, avatar_url, persona, signature, birthday, is_default",
    )
    .bind(body.username.unwrap_or(existing.username))
    .bind(body.avatar_url.unwrap_or(existing.avatar_url))
    .bind(body.persona.unwrap_or(existing.persona))
    .bind(body.signature.unwrap_or(existing.signature))
    .bind(body.birthday.unwrap_or(existing.birthday))
    .bind(profile_id)
    .bind(user.id)
    .fetch_one(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to update user profile"))?;

    Ok(Json(response_from_row(row_from_pg(row))))
}

#[utoipa::path(
    delete,
    path = "/api/v1/user-profiles/{profile_id}",
    tag = "user-profiles",
    params(("profile_id" = Uuid, Path, description = "User profile id")),
    responses(
        (status = 204, description = "User profile deleted (no cascade; conversations must be deleted first)"),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "User profile not found", body = ErrorBody),
        (status = 409, description = "Default profile, last remaining profile, or profile still bound to conversations", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn delete_profile(
    Path(profile_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<StatusCode, ApiError> {
    let pool = db_pool(&state)?;
    let profile = get_owned_profile_row(pool, profile_id, user.id).await?;
    if profile.is_default {
        return Err(ApiError::conflict("Cannot delete the default profile"));
    }
    if count_user_profiles(pool, user.id).await? <= 1 {
        return Err(ApiError::conflict("Cannot delete the last profile"));
    }
    if count_bound_conversations(pool, user.id, profile_id).await? > 0 {
        return Err(ApiError::conflict(
            "Cannot delete a profile bound to conversations",
        ));
    }

    sqlx::query("DELETE FROM user_profiles WHERE id = $1 AND user_id = $2")
        .bind(profile_id)
        .bind(user.id)
        .execute(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to delete user profile"))?;
    Ok(StatusCode::NO_CONTENT)
}

#[utoipa::path(
    post,
    path = "/api/v1/user-profiles/{profile_id}/set-default",
    tag = "user-profiles",
    params(("profile_id" = Uuid, Path, description = "User profile id")),
    responses(
        (status = 200, description = "Profile promoted to default (previous default demoted in the same transaction)", body = UserProfileResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "User profile not found", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn set_default(
    Path(profile_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<UserProfileResponse>, ApiError> {
    let pool = db_pool(&state)?;
    get_owned_profile_row(pool, profile_id, user.id).await?;
    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to set default user profile"))?;
    sqlx::query(
        "UPDATE user_profiles SET is_default = FALSE WHERE user_id = $1 AND is_default = TRUE",
    )
    .bind(user.id)
    .execute(&mut *tx)
    .await
    .map_err(|_| ApiError::internal("Failed to set default user profile"))?;
    let row = sqlx::query(
        "UPDATE user_profiles SET is_default = TRUE, updated_at = NOW() \
         WHERE id = $1 AND user_id = $2 \
         RETURNING id, created_at, updated_at, username, avatar_url, persona, signature, birthday, is_default",
    )
    .bind(profile_id)
    .bind(user.id)
    .fetch_one(&mut *tx)
    .await
    .map_err(|_| ApiError::internal("Failed to set default user profile"))?;
    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to set default user profile"))?;
    Ok(Json(response_from_row(row_from_pg(row))))
}

#[cfg(test)]
mod tests {
    use axum::{Json, extract::Path, extract::State, http::StatusCode};
    use chrono::Utc;
    use serde_json::json;
    use uuid::Uuid;

    use super::{
        UserProfileCreate, UserProfileUpdate, create_profile, delete_profile, update_profile,
    };
    use crate::{app::AppState, public_api::middleware::AuthUser};

    fn sample_user() -> AuthUser {
        AuthUser {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000000444").expect("uuid should parse"),
            email: "profiles@example.com".to_string(),
            username: "profiles".to_string(),
            timezone: "Asia/Shanghai".to_string(),
            display_settings: json!({}),
            status: "active".to_string(),
            role: "user".to_string(),
            last_online_at: Some(Utc::now()),
        }
    }

    #[tokio::test]
    async fn create_profile_rejects_blank_username_before_db_pool() {
        let err = create_profile(
            State(AppState::test_stub()),
            sample_user(),
            Json(UserProfileCreate {
                username: "".to_string(),
                avatar_url: None,
                persona: None,
                signature: None,
                birthday: None,
            }),
        )
        .await
        .expect_err("invalid username should fail before db pool is required");

        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "username must be between 1 and 100 characters");
    }

    #[tokio::test]
    async fn update_profile_rejects_oversized_signature_before_db_pool() {
        let err = update_profile(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000555").expect("uuid should parse"),
            ),
            State(AppState::test_stub()),
            sample_user(),
            Json(UserProfileUpdate {
                username: None,
                avatar_url: None,
                persona: None,
                signature: Some(Some("x".repeat(501))),
                birthday: None,
            }),
        )
        .await
        .expect_err("invalid signature should fail before db pool is required");

        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "signature must be at most 500 characters");
    }

    #[tokio::test]
    async fn delete_profile_valid_request_requires_db_pool() {
        let err = delete_profile(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000555").expect("uuid should parse"),
            ),
            State(AppState::test_stub()),
            sample_user(),
        )
        .await
        .expect_err("valid delete should reach db pool boundary");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }
}
