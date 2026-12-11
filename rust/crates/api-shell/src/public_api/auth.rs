use axum::{Json, extract::State, http::StatusCode};
use blackbox_auth::{
    AuthTokenClaims, AuthTokenSettings, create_access_token, create_refresh_token, decode_token,
    hash_password, refresh_token_hash, verify_password,
};
use chrono::{DateTime, Utc};
use serde::{Deserialize, Deserializer, Serialize};
use sqlx::{PgPool, Postgres, Row, Transaction};
use uuid::Uuid;

use super::error::{ApiError, ErrorBody};
use super::middleware::AuthUser;
use crate::app::AppState;

const DEFAULT_TIMEZONE: &str = "Asia/Shanghai";
const DUMMY_HASH: &str = "$2b$12$LJ3m4ys3Lk0TSwHgHXcPheHg7v6XlmVXv5N3kXqLv0mRIj5Wservq";
const DISPLAY_FONT_SCALES: &[&str] = &["sm", "md", "lg", "xl"];
const DISPLAY_CHAT_TIMESTAMP_FORMATS: &[&str] = &["time_only", "time_with_date", "relative"];
const DISPLAY_THEME_PRESETS: &[&str] = &["warm_gold", "ink_amber", "moss_jade"];
const AUTH_REFRESH_REVOKED_CODE: &str = "auth_refresh_revoked";
const AUTH_REFRESH_REPLAYED_CODE: &str = "auth_refresh_replayed";
const AUTH_SESSION_REVOKED_CODE: &str = "auth_session_revoked";
const AUTH_ACCOUNT_DISABLED_CODE: &str = "auth_account_disabled";
const INVALID_CURRENT_PASSWORD_CODE: &str = "invalid_current_password";

#[derive(Debug, Deserialize, utoipa::ToSchema)]
pub struct RegisterRequest {
    pub email: String,
    pub password: String,
    pub username: String,
}

#[derive(Debug, Deserialize, utoipa::ToSchema)]
pub struct LoginRequest {
    pub email: String,
    pub password: String,
}

#[derive(Debug, Deserialize, utoipa::ToSchema)]
pub struct RefreshRequest {
    pub refresh_token: String,
}

#[derive(Debug, Deserialize, utoipa::ToSchema)]
pub struct ChangePasswordRequest {
    pub current_password: String,
    pub new_password: String,
}

#[derive(Debug, Serialize, utoipa::ToSchema)]
pub struct TokenResponse {
    pub access_token: String,
    pub refresh_token: String,
    pub token_type: String,
}

#[derive(Debug, Serialize, utoipa::ToSchema)]
pub struct RegistrationStatusResponse {
    pub allow_public_registration: bool,
}

#[derive(Debug, Serialize, Deserialize, Clone, utoipa::ToSchema)]
#[serde(deny_unknown_fields)]
pub struct DisplaySettings {
    pub font_scale: String,
    pub chat_timestamp_format: String,
    pub theme_preset: String,
}

impl Default for DisplaySettings {
    fn default() -> Self {
        Self {
            font_scale: "md".to_owned(),
            chat_timestamp_format: "time_only".to_owned(),
            theme_preset: "warm_gold".to_owned(),
        }
    }
}

#[derive(Debug, Serialize, utoipa::ToSchema)]
pub struct UserResponse {
    pub id: String,
    pub email: String,
    pub username: String,
    pub timezone: String,
    pub display_settings: DisplaySettings,
    pub status: String,
    pub role: String,
    pub last_online_at: Option<DateTime<Utc>>,
    /// Bark 推送完整地址(https://host/<device_key>;None = 未配置)。
    pub bark_url: Option<String>,
    /// Bark 推送总开关(未配置地址时无意义)。
    pub bark_enabled: bool,
    /// 「聊天回复也推送」子开关(同步场景推送较频繁,可单独关)。
    pub bark_notify_chat: bool,
}

/// users 表的 bark 三元组(get_me / update_me 回显用;AuthUser 不携带,
/// 避免波及全仓构造点)。
#[derive(Debug, Clone)]
pub(crate) struct BarkFields {
    pub url: Option<String>,
    pub enabled: bool,
    pub notify_chat: bool,
}

pub(crate) async fn load_user_bark(pool: &PgPool, user_id: Uuid) -> Result<BarkFields, ApiError> {
    let row =
        sqlx::query("SELECT bark_url, bark_enabled, bark_notify_chat FROM users WHERE id = $1")
            .bind(user_id)
            .fetch_optional(pool)
            .await
            .map_err(|_| ApiError::internal("Failed to load bark settings"))?;
    let Some(row) = row else {
        return Ok(BarkFields {
            url: None,
            enabled: false,
            notify_chat: true,
        });
    };
    Ok(BarkFields {
        url: row.get("bark_url"),
        enabled: row.get("bark_enabled"),
        notify_chat: row.get("bark_notify_chat"),
    })
}

#[derive(Debug, Deserialize, utoipa::ToSchema)]
#[serde(deny_unknown_fields)]
pub struct UserUpdate {
    pub username: Option<String>,
    pub timezone: Option<String>,
    #[serde(default, deserialize_with = "deserialize_optional_display_settings")]
    #[schema(value_type = DisplaySettings, required = false)]
    pub display_settings: Option<DisplaySettings>,
    /// Bark 推送地址(传入 URL 设置,传入 null 清除;停用也可走 bark_enabled=false)。
    #[serde(default, deserialize_with = "deserialize_double_option_string")]
    #[schema(value_type = Option<String>, required = false)]
    pub bark_url: Option<Option<String>>,
    pub bark_enabled: Option<bool>,
    pub bark_notify_chat: Option<bool>,
}

fn deserialize_double_option_string<'de, D>(
    deserializer: D,
) -> Result<Option<Option<String>>, D::Error>
where
    D: Deserializer<'de>,
{
    Option::<String>::deserialize(deserializer).map(Some)
}

#[derive(Debug, Clone, PartialEq, Eq)]
enum BarkUrlPatch {
    Unchanged,
    Set(String),
    Clear,
}

fn resolve_bark_update(body: &UserUpdate) -> Result<(BarkUrlPatch, Option<bool>), ApiError> {
    let url_patch = match &body.bark_url {
        None => BarkUrlPatch::Unchanged,
        Some(None) => BarkUrlPatch::Clear,
        Some(Some(url)) => {
            crate::notify::split_bark_url(url).map_err(ApiError::unprocessable)?;
            BarkUrlPatch::Set(url.clone())
        }
    };
    let effective_enabled = match (body.bark_enabled, &url_patch) {
        (Some(true), BarkUrlPatch::Clear) => {
            return Err(ApiError::unprocessable(
                "bark_enabled cannot be true when clearing bark_url",
            ));
        }
        (Some(enabled), _) => Some(enabled),
        (None, BarkUrlPatch::Clear) => Some(false),
        (None, _) => None,
    };
    Ok((url_patch, effective_enabled))
}

fn deserialize_optional_display_settings<'de, D>(
    deserializer: D,
) -> Result<Option<DisplaySettings>, D::Error>
where
    D: Deserializer<'de>,
{
    let value = serde_json::Value::deserialize(deserializer)?;
    if value.is_null() {
        return Err(serde::de::Error::custom("display_settings cannot be null"));
    }
    DisplaySettings::deserialize(value)
        .map(Some)
        .map_err(serde::de::Error::custom)
}

fn to_user_response(user: &AuthUser, bark: &BarkFields) -> UserResponse {
    let display_settings = display_settings_from_value(&user.display_settings);
    UserResponse {
        id: user.id.to_string(),
        email: user.email.clone(),
        username: user.username.clone(),
        timezone: user.timezone.clone(),
        display_settings,
        status: user.status.clone(),
        role: user.role.clone(),
        last_online_at: user.last_online_at,
        bark_url: bark.url.clone(),
        bark_enabled: bark.enabled,
        bark_notify_chat: bark.notify_chat,
    }
}

fn display_settings_from_value(value: &serde_json::Value) -> DisplaySettings {
    let mut settings = DisplaySettings::default();

    if let Some(obj) = value.as_object() {
        if let Some(font_scale) = obj.get("font_scale").and_then(|v| v.as_str())
            && DISPLAY_FONT_SCALES.contains(&font_scale)
        {
            settings.font_scale = font_scale.to_owned();
        }
        if let Some(chat_timestamp_format) =
            obj.get("chat_timestamp_format").and_then(|v| v.as_str())
            && DISPLAY_CHAT_TIMESTAMP_FORMATS.contains(&chat_timestamp_format)
        {
            settings.chat_timestamp_format = chat_timestamp_format.to_owned();
        }
        if let Some(theme_preset) = obj.get("theme_preset").and_then(|v| v.as_str())
            && DISPLAY_THEME_PRESETS.contains(&theme_preset)
        {
            settings.theme_preset = theme_preset.to_owned();
        }
    }

    settings
}

fn pool_and_auth(state: &AppState) -> Result<(&PgPool, &AuthTokenSettings), ApiError> {
    let pool = state
        .db_pool
        .as_ref()
        .ok_or_else(|| ApiError::internal("database pool not configured"))?;
    let auth = state
        .auth_settings
        .as_ref()
        .ok_or_else(|| ApiError::internal("auth settings not configured"))?;
    Ok((pool, auth))
}

fn make_tokens(
    user_id: &str,
    role: &str,
    auth: &AuthTokenSettings,
) -> Result<TokenResponse, ApiError> {
    let access = create_access_token(user_id, role, auth)?;
    let refresh = create_refresh_token(user_id, role, auth)?;
    Ok(TokenResponse {
        access_token: access,
        refresh_token: refresh,
        token_type: "bearer".to_owned(),
    })
}

fn refresh_claim_jti(claims: &AuthTokenClaims) -> Result<Uuid, ApiError> {
    Uuid::parse_str(&claims.jti).map_err(|_| ApiError::unauthorized("Invalid refresh token"))
}

fn refresh_claim_expiry(claims: &AuthTokenClaims) -> Result<DateTime<Utc>, ApiError> {
    DateTime::from_timestamp(claims.exp, 0)
        .ok_or_else(|| ApiError::internal("Issued refresh token has an invalid expiry"))
}

async fn issue_session_tokens_in_tx(
    tx: &mut Transaction<'_, Postgres>,
    user_id: Uuid,
    role: &str,
    auth: &AuthTokenSettings,
) -> Result<TokenResponse, ApiError> {
    let tokens = make_tokens(&user_id.to_string(), role, auth)?;
    let claims = decode_token(&tokens.refresh_token, auth)
        .map_err(|_| ApiError::internal("Failed to decode issued refresh token"))?;
    let jti = refresh_claim_jti(&claims)
        .map_err(|_| ApiError::internal("Issued refresh token has an invalid identifier"))?;
    let expires_at = refresh_claim_expiry(&claims)?;
    let session_id = Uuid::new_v4();
    let token_hash = refresh_token_hash(&tokens.refresh_token, &auth.secret_key);

    sqlx::query("INSERT INTO auth_sessions (id, user_id, expires_at) VALUES ($1, $2, $3)")
        .bind(session_id)
        .bind(user_id)
        .bind(expires_at)
        .execute(&mut **tx)
        .await
        .map_err(|_| ApiError::internal("Failed to create auth session"))?;
    sqlx::query(
        "INSERT INTO auth_refresh_tokens (jti, session_id, token_hash, expires_at) \
         VALUES ($1, $2, $3, $4)",
    )
    .bind(jti)
    .bind(session_id)
    .bind(token_hash)
    .bind(expires_at)
    .execute(&mut **tx)
    .await
    .map_err(|_| ApiError::internal("Failed to store refresh token"))?;

    Ok(tokens)
}

async fn issue_session_tokens(
    pool: &PgPool,
    user_id: Uuid,
    role: &str,
    auth: &AuthTokenSettings,
) -> Result<TokenResponse, ApiError> {
    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to create auth session"))?;
    let tokens = issue_session_tokens_in_tx(&mut tx, user_id, role, auth).await?;
    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to create auth session"))?;

    Ok(tokens)
}

pub(crate) async fn revoke_user_sessions(
    tx: &mut Transaction<'_, Postgres>,
    user_id: Uuid,
    reason: &str,
) -> Result<u64, ApiError> {
    sqlx::query(
        "UPDATE auth_sessions \
         SET revoked_at = COALESCE(revoked_at, NOW()), \
             revoke_reason = COALESCE(revoke_reason, $2) \
         WHERE user_id = $1 AND revoked_at IS NULL",
    )
    .bind(user_id)
    .bind(reason)
    .execute(&mut **tx)
    .await
    .map(|result| result.rows_affected())
    .map_err(|_| ApiError::internal("Failed to revoke user sessions"))
}

async fn revoke_session(
    tx: &mut Transaction<'_, Postgres>,
    session_id: Uuid,
    reason: &str,
) -> Result<(), ApiError> {
    sqlx::query(
        "UPDATE auth_sessions \
         SET revoked_at = COALESCE(revoked_at, NOW()), \
             revoke_reason = COALESCE(revoke_reason, $2) \
         WHERE id = $1",
    )
    .bind(session_id)
    .bind(reason)
    .execute(&mut **tx)
    .await
    .map_err(|_| ApiError::internal("Failed to revoke auth session"))?;
    Ok(())
}

fn decode_refresh_claims(
    token: &str,
    auth: &AuthTokenSettings,
) -> Result<AuthTokenClaims, ApiError> {
    let claims =
        decode_token(token, auth).map_err(|_| ApiError::unauthorized("Invalid refresh token"))?;

    if claims.token_type != "refresh" {
        return Err(ApiError::unauthorized("Invalid refresh token"));
    }

    if claims.jti.is_empty() {
        return Err(ApiError::unauthorized("Invalid refresh token"));
    }

    Ok(claims)
}

fn validate_register_request(req: &RegisterRequest) -> Result<(), ApiError> {
    if req.password.len() < 8 {
        return Err(ApiError::unprocessable(
            "password must be at least 8 characters",
        ));
    }
    if req.username.is_empty() || req.username.len() > 100 {
        return Err(ApiError::unprocessable(
            "username must be between 1 and 100 characters",
        ));
    }
    if !validate_email_address(&req.email) {
        return Err(ApiError::unprocessable("invalid email address"));
    }
    Ok(())
}

fn validate_change_password_request(req: &ChangePasswordRequest) -> Result<(), ApiError> {
    if req.current_password.is_empty() {
        return Err(ApiError::unprocessable("current password is required"));
    }
    if req.new_password.len() < 8 {
        return Err(ApiError::unprocessable(
            "new password must be at least 8 characters",
        ));
    }
    if req.new_password == req.current_password {
        return Err(ApiError::unprocessable(
            "new password must be different from current password",
        ));
    }
    Ok(())
}

fn validate_email_address(email: &str) -> bool {
    if email.is_empty() || email.chars().any(char::is_whitespace) {
        return false;
    }

    let Some((local, domain)) = email.split_once('@') else {
        return false;
    };

    if local.is_empty() || domain.is_empty() || domain.contains('@') {
        return false;
    }

    if domain.starts_with('.') || domain.ends_with('.') || !domain.contains('.') {
        return false;
    }

    !domain.split('.').any(str::is_empty)
}

async fn fetch_allow_public_registration(pool: &PgPool) -> Result<bool, ApiError> {
    let allow: bool = sqlx::query_scalar(
        "SELECT COALESCE( \
             (SELECT allow_public_registration \
              FROM system_settings WHERE scope = 'global'), \
             true)",
    )
    .fetch_one(pool)
    .await?;

    Ok(allow)
}

fn validate_display_settings(settings: &DisplaySettings) -> Result<(), ApiError> {
    if !DISPLAY_FONT_SCALES.contains(&settings.font_scale.as_str()) {
        return Err(ApiError::unprocessable("Invalid font scale"));
    }
    if !DISPLAY_CHAT_TIMESTAMP_FORMATS.contains(&settings.chat_timestamp_format.as_str()) {
        return Err(ApiError::unprocessable("Invalid chat timestamp format"));
    }
    if !DISPLAY_THEME_PRESETS.contains(&settings.theme_preset.as_str()) {
        return Err(ApiError::unprocessable("Invalid theme preset"));
    }
    Ok(())
}

async fn validate_timezone(pool: &PgPool, timezone: &str) -> Result<(), ApiError> {
    let valid: bool =
        sqlx::query_scalar("SELECT EXISTS (SELECT 1 FROM pg_timezone_names WHERE name = $1)")
            .bind(timezone)
            .fetch_one(pool)
            .await?;

    if !valid {
        return Err(ApiError::unprocessable("Invalid timezone"));
    }

    Ok(())
}

#[utoipa::path(
    post,
    path = "/api/v1/auth/register",
    tag = "auth",
    request_body = RegisterRequest,
    responses(
        (status = 201, description = "User registered; tokens issued", body = TokenResponse),
        (status = 403, description = "Public registration is disabled", body = ErrorBody),
        (status = 409, description = "Email already registered", body = ErrorBody),
        (status = 422, description = "Validation failed", body = ErrorBody),
    )
)]
pub async fn register(
    State(state): State<AppState>,
    Json(body): Json<RegisterRequest>,
) -> Result<(StatusCode, Json<TokenResponse>), ApiError> {
    validate_register_request(&body)?;
    let (pool, auth) = pool_and_auth(&state)?;
    let allow = fetch_allow_public_registration(pool).await?;

    if !allow {
        return Err(ApiError::forbidden("Public registration is disabled"));
    }

    let email = body.email.to_lowercase();
    let password_hash =
        hash_password(&body.password, state.bcrypt_cost).map_err(|_| ApiError::internal("hash"))?;
    let now = Utc::now();
    let default_display = serde_json::to_value(DisplaySettings::default())
        .map_err(|_| ApiError::internal("serialize display settings"))?;

    let user_id: Uuid = match sqlx::query_scalar(
        "INSERT INTO users (id, email, password_hash, username, timezone, display_settings, status, role, last_online_at) \
         VALUES (gen_random_uuid(), $1, $2, $3, $4, $5, 'active', 'user', $6) \
         RETURNING id",
    )
    .bind(&email)
    .bind(&password_hash)
    .bind(&body.username)
    .bind(DEFAULT_TIMEZONE)
    .bind(&default_display)
    .bind(now)
    .fetch_one(pool)
    .await
    {
        Ok(id) => id,
        Err(err) => {
            if let Some(db_err) = err.as_database_error()
                && db_err.is_unique_violation()
            {
                return Err(ApiError::conflict("Email already registered"));
            }
            return Err(ApiError::from(err));
        }
    };

    sqlx::query(
        "INSERT INTO user_profiles (id, user_id, username, is_default) \
         VALUES (gen_random_uuid(), $1, $2, true)",
    )
    .bind(user_id)
    .bind(&body.username)
    .execute(pool)
    .await?;

    let tokens = issue_session_tokens(pool, user_id, "user", auth).await?;
    Ok((StatusCode::CREATED, Json(tokens)))
}

#[utoipa::path(
    post,
    path = "/api/v1/auth/login",
    tag = "auth",
    request_body = LoginRequest,
    responses(
        (status = 200, description = "Login succeeded; tokens issued", body = TokenResponse),
        (status = 401, description = "Invalid credentials", body = ErrorBody),
        (status = 403, description = "Account disabled", body = ErrorBody),
        (status = 422, description = "Invalid email address", body = ErrorBody),
    )
)]
pub async fn login(
    State(state): State<AppState>,
    Json(body): Json<LoginRequest>,
) -> Result<Json<TokenResponse>, ApiError> {
    let (pool, auth) = pool_and_auth(&state)?;
    if !validate_email_address(&body.email) {
        return Err(ApiError::unprocessable("invalid email address"));
    }
    let email = body.email.to_lowercase();

    let row = sqlx::query("SELECT id, password_hash, status, role FROM users WHERE email = $1")
        .bind(&email)
        .fetch_optional(pool)
        .await?;

    let (user_id, stored_hash, user_status, role): (Uuid, String, String, String) = match row {
        Some(r) => (
            r.get("id"),
            r.get("password_hash"),
            r.get("status"),
            r.get("role"),
        ),
        None => {
            let _ = verify_password(&body.password, DUMMY_HASH);
            return Err(ApiError::unauthorized("Invalid credentials"));
        }
    };

    let valid = verify_password(&body.password, &stored_hash).unwrap_or(false);
    if !valid {
        return Err(ApiError::unauthorized("Invalid credentials"));
    }

    if user_status != "active" {
        return Err(ApiError::forbidden("Account disabled"));
    }

    sqlx::query("UPDATE users SET last_online_at = $1 WHERE id = $2")
        .bind(Utc::now())
        .bind(user_id)
        .execute(pool)
        .await?;

    let tokens = issue_session_tokens(pool, user_id, &role, auth).await?;
    Ok(Json(tokens))
}

#[utoipa::path(
    post,
    path = "/api/v1/auth/refresh",
    tag = "auth",
    request_body = RefreshRequest,
    responses(
        (status = 200, description = "Token pair rotated", body = TokenResponse),
        (status = 401, description = "Non-retryable refresh failure; client must log in again. Stable codes: auth_refresh_revoked (unknown/rotated-away token), auth_refresh_replayed (replay detected; session family revoked), auth_session_revoked (logout / logout-all / admin revocation), auth_account_disabled", body = ErrorBody),
    )
)]
pub async fn refresh(
    State(state): State<AppState>,
    Json(body): Json<RefreshRequest>,
) -> Result<Json<TokenResponse>, ApiError> {
    let (pool, auth) = pool_and_auth(&state)?;
    let claims = decode_refresh_claims(&body.refresh_token, auth)?;
    let user_id = claims
        .sub
        .parse::<Uuid>()
        .map_err(|_| ApiError::unauthorized("Invalid refresh token"))?;
    let jti = refresh_claim_jti(&claims)?;
    let presented_hash = refresh_token_hash(&body.refresh_token, &auth.secret_key);

    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to rotate refresh token"))?;
    let row = sqlx::query(
        "SELECT rt.session_id, rt.token_hash, rt.used_at, rt.revoked_at AS token_revoked_at, \
                s.user_id, s.expires_at AS session_expires_at, s.revoked_at AS session_revoked_at, \
                u.status, u.role \
         FROM auth_refresh_tokens rt \
         JOIN auth_sessions s ON s.id = rt.session_id \
         JOIN users u ON u.id = s.user_id \
         WHERE rt.jti = $1 \
         FOR UPDATE",
    )
    .bind(jti)
    .fetch_optional(&mut *tx)
    .await
    .map_err(|_| ApiError::internal("Failed to load refresh token"))?;

    let Some(row) = row else {
        return Err(ApiError::unauthorized_with_code(
            AUTH_REFRESH_REVOKED_CODE,
            "Refresh token has been revoked",
        ));
    };

    let session_id: Uuid = row.get("session_id");
    let stored_hash: String = row.get("token_hash");
    if stored_hash != presented_hash {
        return Err(ApiError::unauthorized_with_code(
            AUTH_REFRESH_REVOKED_CODE,
            "Refresh token has been revoked",
        ));
    }

    // 检查顺序:账号状态 > 会话级吊销 > token 级吊销 > 重放 > 过期。
    // 管理员禁用/重置密码会同事务吊销会话,禁用账号优先报
    // auth_account_disabled;logout/logout-all/管理员吊销的会话报
    // auth_session_revoked;未知 jti 与 hash 不匹配保留 auth_refresh_revoked。
    let user_status: String = row.get("status");
    if user_status != "active" && user_status != "restoring" {
        revoke_session(&mut tx, session_id, "account_disabled").await?;
        tx.commit()
            .await
            .map_err(|_| ApiError::internal("Failed to revoke disabled account session"))?;
        return Err(ApiError::unauthorized_with_code(
            AUTH_ACCOUNT_DISABLED_CODE,
            "Account is disabled",
        ));
    }

    let session_revoked_at: Option<DateTime<Utc>> = row.get("session_revoked_at");
    if session_revoked_at.is_some() {
        return Err(ApiError::unauthorized_with_code(
            AUTH_SESSION_REVOKED_CODE,
            "Session has been revoked",
        ));
    }

    let token_revoked_at: Option<DateTime<Utc>> = row.get("token_revoked_at");
    if token_revoked_at.is_some() {
        return Err(ApiError::unauthorized_with_code(
            AUTH_REFRESH_REVOKED_CODE,
            "Refresh token has been revoked",
        ));
    }

    if row.get::<Option<DateTime<Utc>>, _>("used_at").is_some() {
        revoke_session(&mut tx, session_id, "refresh_replayed").await?;
        tx.commit()
            .await
            .map_err(|_| ApiError::internal("Failed to revoke replayed session"))?;
        return Err(ApiError::unauthorized_with_code(
            AUTH_REFRESH_REPLAYED_CODE,
            "Refresh token replay detected",
        ));
    }

    let session_expires_at: DateTime<Utc> = row.get("session_expires_at");
    if session_expires_at <= Utc::now() {
        revoke_session(&mut tx, session_id, "expired").await?;
        tx.commit()
            .await
            .map_err(|_| ApiError::internal("Failed to revoke expired session"))?;
        return Err(ApiError::unauthorized_with_code(
            AUTH_REFRESH_REVOKED_CODE,
            "Refresh token has been revoked",
        ));
    }

    let role: String = row.get("role");
    let tokens = make_tokens(&user_id.to_string(), &role, auth)?;
    let new_claims = decode_token(&tokens.refresh_token, auth)
        .map_err(|_| ApiError::internal("Failed to decode issued refresh token"))?;
    let new_jti = refresh_claim_jti(&new_claims)
        .map_err(|_| ApiError::internal("Issued refresh token has an invalid identifier"))?;
    let new_expires_at = refresh_claim_expiry(&new_claims)?;
    let new_hash = refresh_token_hash(&tokens.refresh_token, &auth.secret_key);
    let now = Utc::now();

    let updated = sqlx::query(
        "UPDATE auth_refresh_tokens SET used_at = $2 \
         WHERE jti = $1 AND used_at IS NULL AND revoked_at IS NULL",
    )
    .bind(jti)
    .bind(now)
    .execute(&mut *tx)
    .await
    .map_err(|_| ApiError::internal("Failed to rotate refresh token"))?;
    if updated.rows_affected() != 1 {
        revoke_session(&mut tx, session_id, "refresh_replayed").await?;
        tx.commit()
            .await
            .map_err(|_| ApiError::internal("Failed to revoke replayed session"))?;
        return Err(ApiError::unauthorized_with_code(
            AUTH_REFRESH_REPLAYED_CODE,
            "Refresh token replay detected",
        ));
    }

    sqlx::query(
        "INSERT INTO auth_refresh_tokens (jti, session_id, token_hash, issued_at, expires_at) \
         VALUES ($1, $2, $3, $4, $5)",
    )
    .bind(new_jti)
    .bind(session_id)
    .bind(new_hash)
    .bind(now)
    .bind(new_expires_at)
    .execute(&mut *tx)
    .await
    .map_err(|_| ApiError::internal("Failed to store rotated refresh token"))?;
    sqlx::query("UPDATE auth_sessions SET last_seen_at = $2 WHERE id = $1")
        .bind(session_id)
        .bind(now)
        .execute(&mut *tx)
        .await
        .map_err(|_| ApiError::internal("Failed to update auth session"))?;
    sqlx::query("UPDATE users SET last_online_at = $1 WHERE id = $2")
        .bind(now)
        .bind(user_id)
        .execute(&mut *tx)
        .await
        .map_err(|_| ApiError::internal("Failed to update user activity"))?;
    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to rotate refresh token"))?;

    Ok(Json(tokens))
}

#[utoipa::path(
    post,
    path = "/api/v1/auth/logout",
    tag = "auth",
    request_body = RefreshRequest,
    responses(
        (status = 204, description = "Refresh token revoked; the same token can no longer be exchanged at /auth/refresh"),
        (status = 401, description = "Non-retryable: invalid/expired token (auth_refresh_revoked) or the session was already revoked (auth_session_revoked); client must log in again", body = ErrorBody),
    )
)]
pub async fn logout(
    State(state): State<AppState>,
    Json(body): Json<RefreshRequest>,
) -> Result<StatusCode, ApiError> {
    // 先验签再要求 DB:无效 token 的 401 不依赖数据库可用性。
    let auth = state
        .auth_settings
        .as_ref()
        .ok_or_else(|| ApiError::internal("auth settings not configured"))?;
    let claims = decode_refresh_claims(&body.refresh_token, auth)?;
    let pool = state
        .db_pool
        .as_ref()
        .ok_or_else(|| ApiError::internal("database pool not configured"))?;
    let jti = refresh_claim_jti(&claims)?;
    let presented_hash = refresh_token_hash(&body.refresh_token, &auth.secret_key);
    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to revoke auth session"))?;
    let row = sqlx::query(
        "SELECT rt.session_id, rt.token_hash, s.revoked_at AS session_revoked_at \
         FROM auth_refresh_tokens rt \
         JOIN auth_sessions s ON s.id = rt.session_id \
         WHERE rt.jti = $1 \
         FOR UPDATE",
    )
    .bind(jti)
    .fetch_optional(&mut *tx)
    .await
    .map_err(|_| ApiError::internal("Failed to load refresh token"))?;
    let Some(row) = row else {
        return Err(ApiError::unauthorized_with_code(
            AUTH_REFRESH_REVOKED_CODE,
            "Refresh token has been revoked",
        ));
    };
    let stored_hash: String = row.get("token_hash");
    if stored_hash != presented_hash {
        return Err(ApiError::unauthorized_with_code(
            AUTH_REFRESH_REVOKED_CODE,
            "Refresh token has been revoked",
        ));
    }
    let session_revoked_at: Option<DateTime<Utc>> = row.get("session_revoked_at");
    if session_revoked_at.is_some() {
        return Err(ApiError::unauthorized_with_code(
            AUTH_SESSION_REVOKED_CODE,
            "Session has been revoked",
        ));
    }
    revoke_session(&mut tx, row.get("session_id"), "logout").await?;
    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to revoke auth session"))?;

    Ok(StatusCode::NO_CONTENT)
}

#[utoipa::path(
    post,
    path = "/api/v1/auth/logout-all",
    tag = "auth",
    responses(
        (status = 204, description = "All refresh-token sessions revoked"),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn logout_all(
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<StatusCode, ApiError> {
    let pool = state
        .db_pool
        .as_ref()
        .ok_or_else(|| ApiError::internal("database pool not configured"))?;
    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to revoke auth sessions"))?;
    revoke_user_sessions(&mut tx, user.id, "logout_all").await?;
    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to revoke auth sessions"))?;
    Ok(StatusCode::NO_CONTENT)
}

#[utoipa::path(
    post,
    path = "/api/v1/auth/change-password",
    tag = "auth",
    request_body = ChangePasswordRequest,
    responses(
        (status = 200, description = "Password updated; previous sessions revoked and fresh tokens issued", body = TokenResponse),
        (status = 401, description = "Invalid access token or incorrect current password (code: invalid_current_password)", body = ErrorBody),
        (status = 422, description = "Validation failed", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn change_password(
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<ChangePasswordRequest>,
) -> Result<Json<TokenResponse>, ApiError> {
    validate_change_password_request(&body)?;
    let (pool, auth) = pool_and_auth(&state)?;

    let row = sqlx::query("SELECT password_hash FROM users WHERE id = $1")
        .bind(user.id)
        .fetch_optional(pool)
        .await?
        .ok_or_else(|| ApiError::unauthorized("User not found or disabled"))?;
    let stored_hash: String = row.get("password_hash");

    if !verify_password(&body.current_password, &stored_hash).unwrap_or(false) {
        return Err(ApiError::unauthorized_with_code(
            INVALID_CURRENT_PASSWORD_CODE,
            "Current password is incorrect",
        ));
    }

    let new_hash = hash_password(&body.new_password, state.bcrypt_cost)
        .map_err(|_| ApiError::internal("Failed to hash password"))?;

    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to update password"))?;
    sqlx::query("UPDATE users SET password_hash = $1, updated_at = NOW() WHERE id = $2")
        .bind(&new_hash)
        .bind(user.id)
        .execute(&mut *tx)
        .await
        .map_err(|_| ApiError::internal("Failed to update password"))?;
    revoke_user_sessions(&mut tx, user.id, "password_change").await?;
    let tokens = issue_session_tokens_in_tx(&mut tx, user.id, &user.role, auth).await?;
    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to update password"))?;

    Ok(Json(tokens))
}

#[utoipa::path(
    get,
    path = "/api/v1/auth/me",
    tag = "auth",
    responses(
        (status = 200, description = "Current user", body = UserResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn get_me(
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<UserResponse>, ApiError> {
    let pool = state
        .db_pool
        .as_ref()
        .ok_or_else(|| ApiError::internal("database pool not configured"))?;
    let bark = load_user_bark(pool, user.id).await?;
    Ok(Json(to_user_response(&user, &bark)))
}

#[utoipa::path(
    patch,
    path = "/api/v1/auth/me",
    tag = "auth",
    request_body = UserUpdate,
    responses(
        (status = 200, description = "User updated", body = UserResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 422, description = "Validation failed", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn update_me(
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<UserUpdate>,
) -> Result<Json<UserResponse>, ApiError> {
    let pool = state
        .db_pool
        .as_ref()
        .ok_or_else(|| ApiError::internal("database pool not configured"))?;

    if let Some(ref tz) = body.timezone
        && (tz.is_empty() || tz.len() > 100)
    {
        return Err(ApiError::unprocessable("Invalid timezone"));
    }
    if let Some(ref name) = body.username
        && (name.is_empty() || name.len() > 100)
    {
        return Err(ApiError::unprocessable(
            "username must be between 1 and 100 characters",
        ));
    }
    if let Some(ref tz) = body.timezone {
        validate_timezone(pool, tz).await?;
    }
    if let Some(ref ds) = body.display_settings {
        validate_display_settings(ds)?;
    }
    // bark 地址校验(https + 拒绝内网,与 notify 发送侧同一套判定);显式 null 允许清除。
    let (bark_url_patch, effective_bark_enabled) = resolve_bark_update(&body)?;

    let mut set_clauses = Vec::new();
    let mut bind_index = 1u32;
    let mut binds_str: Vec<String> = Vec::new();
    let mut binds_json: Vec<serde_json::Value> = Vec::new();
    let mut binds_bool: Vec<bool> = Vec::new();

    if let Some(ref name) = body.username {
        bind_index += 1;
        set_clauses.push(format!("username = ${bind_index}"));
        binds_str.push(name.clone());
    }
    if let Some(ref tz) = body.timezone {
        bind_index += 1;
        set_clauses.push(format!("timezone = ${bind_index}"));
        binds_str.push(tz.clone());
    }
    if let Some(ref ds) = body.display_settings {
        bind_index += 1;
        set_clauses.push(format!("display_settings = ${bind_index}"));
        binds_json.push(
            serde_json::to_value(ds)
                .map_err(|_| ApiError::bad_request("invalid display settings"))?,
        );
    }
    match &bark_url_patch {
        BarkUrlPatch::Set(url) => {
            bind_index += 1;
            set_clauses.push(format!("bark_url = ${bind_index}"));
            binds_str.push(url.clone());
        }
        BarkUrlPatch::Clear => {
            set_clauses.push("bark_url = NULL".to_owned());
        }
        BarkUrlPatch::Unchanged => {}
    }
    if let Some(enabled) = effective_bark_enabled {
        bind_index += 1;
        set_clauses.push(format!("bark_enabled = ${bind_index}"));
        binds_bool.push(enabled);
    }
    if let Some(notify_chat) = body.bark_notify_chat {
        bind_index += 1;
        set_clauses.push(format!("bark_notify_chat = ${bind_index}"));
        binds_bool.push(notify_chat);
    }

    if set_clauses.is_empty() {
        let bark = load_user_bark(pool, user.id).await?;
        return Ok(Json(to_user_response(&user, &bark)));
    }

    set_clauses.push("updated_at = now()".to_owned());
    let sql = format!(
        "UPDATE users SET {} WHERE id = $1 \
         RETURNING id, email, username, timezone, display_settings, status, role, last_online_at, \
         bark_url, bark_enabled, bark_notify_chat",
        set_clauses.join(", ")
    );

    let mut query = sqlx::query(&sql).bind(user.id);
    let mut si = 0;
    let ji = 0;
    let mut bi = 0;
    if body.username.is_some() {
        query = query.bind(&binds_str[si]);
        si += 1;
    }
    if body.timezone.is_some() {
        query = query.bind(&binds_str[si]);
        si += 1;
    }
    if body.display_settings.is_some() {
        query = query.bind(&binds_json[ji]);
    }
    if matches!(bark_url_patch, BarkUrlPatch::Set(_)) {
        query = query.bind(&binds_str[si]);
    }
    if effective_bark_enabled.is_some() {
        query = query.bind(binds_bool[bi]);
        bi += 1;
    }
    if body.bark_notify_chat.is_some() {
        query = query.bind(binds_bool[bi]);
    }

    let row = query.fetch_one(pool).await?;

    let updated = AuthUser {
        id: row.get("id"),
        email: row.get("email"),
        username: row.get("username"),
        timezone: row.get("timezone"),
        display_settings: row.get("display_settings"),
        status: row.get("status"),
        role: row.get("role"),
        last_online_at: row.get("last_online_at"),
    };
    let bark = BarkFields {
        url: row.get("bark_url"),
        enabled: row.get("bark_enabled"),
        notify_chat: row.get("bark_notify_chat"),
    };

    Ok(Json(to_user_response(&updated, &bark)))
}

#[derive(Debug, Serialize, utoipa::ToSchema)]
pub struct BarkTestResponse {
    pub ok: bool,
}

fn bark_bad_gateway(detail: impl Into<String>) -> ApiError {
    ApiError {
        status: StatusCode::BAD_GATEWAY,
        detail: detail.into(),
        code: None,
    }
}

async fn send_test_bark_with_client(
    client: &reqwest::Client,
    base: &str,
    device_key: &str,
) -> Result<BarkTestResponse, ApiError> {
    let status = crate::notify::post_bark_push(
        client,
        base,
        device_key,
        "BlackBox 测试推送",
        "推送配置成功，点按通知可直达黑匣子设置页",
        Some(crate::notify::SETTINGS_DEEP_LINK),
    )
    .await
    .map_err(|_| bark_bad_gateway("Bark gateway unreachable"))?;
    if !status.is_success() {
        return Err(bark_bad_gateway("Bark gateway rejected the push"));
    }
    Ok(BarkTestResponse { ok: true })
}

/// 发一条测试 Bark 推送(配置页闭环):未配置 / 未启用 409,
/// 地址非法 422,网关失败 502。
#[utoipa::path(
    post,
    path = "/api/v1/auth/me/bark-test",
    tag = "auth",
    responses(
        (status = 200, description = "Test push delivered", body = BarkTestResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 409, description = "Bark push not configured or disabled", body = ErrorBody),
        (status = 422, description = "Stored bark url is invalid", body = ErrorBody),
        (status = 502, description = "Bark gateway rejected the push", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn test_bark(
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<BarkTestResponse>, ApiError> {
    let pool = state
        .db_pool
        .as_ref()
        .ok_or_else(|| ApiError::internal("database pool not configured"))?;
    let bark = load_user_bark(pool, user.id).await?;
    let Some(url) = bark.url else {
        return Err(ApiError::conflict("Bark push not configured"));
    };
    if !bark.enabled {
        return Err(ApiError::conflict("Bark push not enabled"));
    }
    let (base, device_key) =
        crate::notify::split_bark_url(&url).map_err(ApiError::unprocessable)?;
    let client = crate::notify::build_bark_http_client()
        .map_err(|_| ApiError::internal("Bark HTTP client unavailable"))?;
    let response = send_test_bark_with_client(&client, &base, &device_key).await?;
    Ok(Json(response))
}

#[utoipa::path(
    get,
    path = "/api/v1/auth/register-status",
    tag = "auth",
    responses(
        (status = 200, description = "Whether public registration is enabled", body = RegistrationStatusResponse),
    )
)]
pub async fn register_status(
    State(state): State<AppState>,
) -> Result<Json<RegistrationStatusResponse>, ApiError> {
    let pool = state
        .db_pool
        .as_ref()
        .ok_or_else(|| ApiError::internal("database pool not configured"))?;
    let allow = fetch_allow_public_registration(pool).await?;

    Ok(Json(RegistrationStatusResponse {
        allow_public_registration: allow,
    }))
}

#[cfg(test)]
mod auth_tests;

#[cfg(test)]
mod tests {
    use super::*;

    fn auth_test_state() -> AppState {
        let mut state = AppState::test_stub();
        state.auth_settings = Some(AuthTokenSettings::hs256("test-secret", 15, 7));
        state
    }

    #[tokio::test]
    async fn logout_rejects_invalid_refresh_token() {
        let err = logout(
            State(auth_test_state()),
            Json(RefreshRequest {
                refresh_token: "not-a-token".to_owned(),
            }),
        )
        .await
        .expect_err("invalid token should reject");

        assert_eq!(err.status, StatusCode::UNAUTHORIZED);
        assert_eq!(err.detail, "Invalid refresh token");
    }

    #[tokio::test]
    async fn logout_rejects_access_token() {
        let auth = AuthTokenSettings::hs256("test-secret", 15, 7);
        let access = create_access_token(&Uuid::new_v4().to_string(), "user", &auth)
            .expect("access token should build");
        let err = logout(
            State(auth_test_state()),
            Json(RefreshRequest {
                refresh_token: access,
            }),
        )
        .await
        .expect_err("access token should reject");

        assert_eq!(err.status, StatusCode::UNAUTHORIZED);
        assert_eq!(err.detail, "Invalid refresh token");
    }

    #[test]
    fn validate_register_accepts_normal_input() {
        let req = RegisterRequest {
            email: "a@b.co".to_owned(),
            password: "12345678".to_owned(),
            username: "u".to_owned(),
        };
        assert!(validate_register_request(&req).is_ok());
    }

    #[test]
    fn validate_register_rejects_short_password() {
        let req = RegisterRequest {
            email: "a@b.co".to_owned(),
            password: "short".to_owned(),
            username: "u".to_owned(),
        };
        let err = validate_register_request(&req).unwrap_err();
        assert_eq!(err.status, axum::http::StatusCode::UNPROCESSABLE_ENTITY);
    }

    #[test]
    fn validate_register_rejects_bad_email() {
        let req = RegisterRequest {
            email: "not-an-email".to_owned(),
            password: "12345678".to_owned(),
            username: "u".to_owned(),
        };
        assert!(validate_register_request(&req).is_err());
    }

    #[test]
    fn validate_register_rejects_empty_username() {
        let req = RegisterRequest {
            email: "a@b.co".to_owned(),
            password: "12345678".to_owned(),
            username: "".to_owned(),
        };
        assert!(validate_register_request(&req).is_err());
    }

    #[test]
    fn validate_email_accepts_plus_tag_and_unicode() {
        assert!(validate_email_address("foo+tag@example.com"));
        assert!(validate_email_address("汉字@example.com"));
    }

    #[test]
    fn validate_email_rejects_missing_domain_dot_and_whitespace() {
        assert!(!validate_email_address("foo@example"));
        assert!(!validate_email_address("a b@c.com"));
    }

    #[test]
    fn validate_display_settings_accepts_known_values() {
        let settings = DisplaySettings {
            font_scale: "lg".to_owned(),
            chat_timestamp_format: "relative".to_owned(),
            theme_preset: "warm_gold".to_owned(),
        };
        assert!(validate_display_settings(&settings).is_ok());
    }

    #[test]
    fn validate_display_settings_rejects_invalid_theme_preset() {
        let settings = DisplaySettings {
            font_scale: "lg".to_owned(),
            chat_timestamp_format: "relative".to_owned(),
            theme_preset: "sunset_coral".to_owned(),
        };
        let err = validate_display_settings(&settings).unwrap_err();
        assert_eq!(err.status, axum::http::StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "Invalid theme preset");
    }

    #[test]
    fn deserialize_user_update_distinguishes_omitted_null_and_set_bark_url() {
        let omitted: UserUpdate = serde_json::from_value(serde_json::json!({})).unwrap();
        assert_eq!(omitted.bark_url, None);
        assert_eq!(
            resolve_bark_update(&omitted).unwrap(),
            (BarkUrlPatch::Unchanged, None)
        );

        let cleared: UserUpdate =
            serde_json::from_value(serde_json::json!({ "bark_url": null })).unwrap();
        assert_eq!(cleared.bark_url, Some(None));
        assert_eq!(
            resolve_bark_update(&cleared).unwrap(),
            (BarkUrlPatch::Clear, Some(false))
        );

        let cleared_with_false: UserUpdate = serde_json::from_value(serde_json::json!({
            "bark_url": null,
            "bark_enabled": false
        }))
        .unwrap();
        assert_eq!(
            resolve_bark_update(&cleared_with_false).unwrap(),
            (BarkUrlPatch::Clear, Some(false))
        );

        let cleared_with_true: UserUpdate = serde_json::from_value(serde_json::json!({
            "bark_url": null,
            "bark_enabled": true
        }))
        .unwrap();
        let err = resolve_bark_update(&cleared_with_true).unwrap_err();
        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);

        let valid_url: UserUpdate = serde_json::from_value(serde_json::json!({
            "bark_url": "https://api.day.app/MyKey123",
            "bark_enabled": true
        }))
        .unwrap();
        assert_eq!(
            resolve_bark_update(&valid_url).unwrap(),
            (
                BarkUrlPatch::Set("https://api.day.app/MyKey123".to_owned()),
                Some(true)
            )
        );

        let empty_url: UserUpdate = serde_json::from_value(serde_json::json!({
            "bark_url": ""
        }))
        .unwrap();
        assert_eq!(
            resolve_bark_update(&empty_url).unwrap_err().status,
            StatusCode::UNPROCESSABLE_ENTITY
        );
    }

    #[test]
    fn deserialize_user_update_rejects_null_display_settings() {
        let err = serde_json::from_value::<UserUpdate>(serde_json::json!({
            "display_settings": null
        }))
        .unwrap_err();
        assert!(err.to_string().contains("display_settings cannot be null"));
    }

    #[test]
    fn deserialize_user_update_rejects_unknown_display_settings_field() {
        let err = serde_json::from_value::<UserUpdate>(serde_json::json!({
            "display_settings": {
                "font_scale": "lg",
                "chat_timestamp_format": "relative",
                "theme_preset": "warm_gold",
                "extra": true
            }
        }))
        .unwrap_err();
        assert!(err.to_string().contains("unknown field `extra`"));
    }

    #[test]
    fn display_settings_from_value_fills_missing_theme_preset() {
        let settings = display_settings_from_value(&serde_json::json!({
            "font_scale": "lg",
            "chat_timestamp_format": "relative"
        }));
        assert_eq!(settings.font_scale, "lg");
        assert_eq!(settings.chat_timestamp_format, "relative");
        assert_eq!(settings.theme_preset, "warm_gold");
    }

    #[test]
    fn display_settings_from_value_falls_back_for_null() {
        let settings = display_settings_from_value(&serde_json::Value::Null);
        assert_eq!(settings.font_scale, "md");
        assert_eq!(settings.chat_timestamp_format, "time_only");
        assert_eq!(settings.theme_preset, "warm_gold");
    }

    #[tokio::test]
    async fn test_bark_does_not_follow_redirects_and_returns_502() {
        use std::sync::{
            Arc,
            atomic::{AtomicUsize, Ordering},
        };

        use axum::{
            Router,
            http::{HeaderValue, header},
            response::IntoResponse,
            routing::any,
        };
        use tokio::net::TcpListener;

        let target_hits = Arc::new(AtomicUsize::new(0));
        let target_hits_route = Arc::clone(&target_hits);
        let target_router = Router::new().fallback(any(move || {
            let hits = Arc::clone(&target_hits_route);
            async move {
                hits.fetch_add(1, Ordering::SeqCst);
                StatusCode::OK
            }
        }));
        let target_listener = TcpListener::bind("127.0.0.1:0").await.expect("bind target");
        let target_addr = target_listener.local_addr().expect("target addr");
        let target_task = tokio::spawn(async move {
            let _ = axum::serve(target_listener, target_router).await;
        });

        let redirect_location = format!("http://{target_addr}/secret");
        let redirect_router = Router::new().fallback(any(move || {
            let location = redirect_location.clone();
            async move {
                (
                    StatusCode::TEMPORARY_REDIRECT,
                    [(
                        header::LOCATION,
                        HeaderValue::from_str(&location).expect("valid location"),
                    )],
                )
                    .into_response()
            }
        }));
        let redirect_listener = TcpListener::bind("127.0.0.1:0")
            .await
            .expect("bind redirect");
        let redirect_addr = redirect_listener.local_addr().expect("redirect addr");
        let redirect_task = tokio::spawn(async move {
            let _ = axum::serve(redirect_listener, redirect_router).await;
        });

        let client = crate::notify::bark_http_client_builder()
            .no_proxy()
            .build()
            .expect("hardened bark client");
        let err = send_test_bark_with_client(
            &client,
            &format!("http://{redirect_addr}"),
            "test-device-key",
        )
        .await
        .expect_err("307 redirect must fail as 502 without following");

        redirect_task.abort();
        target_task.abort();

        assert_eq!(err.status, StatusCode::BAD_GATEWAY);
        assert_eq!(err.detail, "Bark gateway rejected the push");
        assert_eq!(
            target_hits.load(Ordering::SeqCst),
            0,
            "test_bark must never follow redirects"
        );
    }

    #[tokio::test]
    async fn test_bark_returns_502_on_upstream_http_and_transport_errors() {
        use axum::{Router, routing::any};
        use tokio::net::TcpListener;

        let failing_router = Router::new().fallback(any(|| async {
            (StatusCode::INTERNAL_SERVER_ERROR, "internal-secret-trace")
        }));
        let failing_listener = TcpListener::bind("127.0.0.1:0")
            .await
            .expect("bind failing server");
        let failing_addr = failing_listener.local_addr().expect("failing addr");
        let failing_task = tokio::spawn(async move {
            let _ = axum::serve(failing_listener, failing_router).await;
        });

        let client = crate::notify::bark_http_client_builder()
            .no_proxy()
            .build()
            .expect("hardened bark client");
        let http_err = send_test_bark_with_client(
            &client,
            &format!("http://{failing_addr}"),
            "test-device-key",
        )
        .await
        .expect_err("upstream 500 should return 502");
        failing_task.abort();

        assert_eq!(http_err.status, StatusCode::BAD_GATEWAY);
        assert_eq!(http_err.detail, "Bark gateway rejected the push");
        assert!(!http_err.detail.contains("internal-secret-trace"));

        let closed_listener = TcpListener::bind("127.0.0.1:0")
            .await
            .expect("bind closed port");
        let closed_addr = closed_listener.local_addr().expect("closed addr");
        drop(closed_listener);

        let transport_err = send_test_bark_with_client(
            &client,
            &format!("http://{closed_addr}"),
            "test-device-key",
        )
        .await
        .expect_err("unreachable Bark upstream should return 502");
        assert_eq!(transport_err.status, StatusCode::BAD_GATEWAY);
        assert_eq!(transport_err.detail, "Bark gateway unreachable");
        assert!(!transport_err.detail.contains("127.0.0.1"));

        let ok_router = Router::new().fallback(any(|| async { StatusCode::OK }));
        let ok_listener = TcpListener::bind("127.0.0.1:0")
            .await
            .expect("bind ok server");
        let ok_addr = ok_listener.local_addr().expect("ok addr");
        let ok_task = tokio::spawn(async move {
            let _ = axum::serve(ok_listener, ok_router).await;
        });

        let ok =
            send_test_bark_with_client(&client, &format!("http://{ok_addr}"), "test-device-key")
                .await
                .expect("200 OK upstream should succeed");
        ok_task.abort();
        assert!(ok.ok);
    }
}
