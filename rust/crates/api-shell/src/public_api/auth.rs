use axum::{Json, extract::State, http::StatusCode};
use blackbox_auth::{
    AuthTokenSettings, create_access_token, create_refresh_token, decode_token, hash_password,
    verify_password,
};
use chrono::{DateTime, Utc};
use serde::{Deserialize, Deserializer, Serialize};
use sqlx::{PgPool, Row};
use uuid::Uuid;

use super::error::ApiError;
use super::middleware::AuthUser;
use crate::app::AppState;

const DEFAULT_TIMEZONE: &str = "Asia/Shanghai";
const DUMMY_HASH: &str = "$2b$12$LJ3m4ys3Lk0TSwHgHXcPheHg7v6XlmVXv5N3kXqLv0mRIj5Wservq";
const DISPLAY_FONT_SCALES: &[&str] = &["sm", "md", "lg", "xl"];
const DISPLAY_CHAT_TIMESTAMP_FORMATS: &[&str] = &["time_only", "time_with_date", "relative"];
const DISPLAY_THEME_PRESETS: &[&str] = &["warm_gold", "ink_amber", "moss_jade"];

#[derive(Debug, Deserialize)]
pub struct RegisterRequest {
    pub email: String,
    pub password: String,
    pub username: String,
}

#[derive(Debug, Deserialize)]
pub struct LoginRequest {
    pub email: String,
    pub password: String,
}

#[derive(Debug, Deserialize)]
pub struct RefreshRequest {
    pub refresh_token: String,
}

#[derive(Debug, Serialize)]
pub struct TokenResponse {
    pub access_token: String,
    pub refresh_token: String,
    pub token_type: String,
}

#[derive(Debug, Serialize)]
pub struct RegistrationStatusResponse {
    pub allow_public_registration: bool,
}

#[derive(Debug, Serialize, Deserialize, Clone)]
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

#[derive(Debug, Serialize)]
pub struct UserResponse {
    pub id: String,
    pub email: String,
    pub username: String,
    pub timezone: String,
    pub display_settings: DisplaySettings,
    pub status: String,
    pub role: String,
    pub last_online_at: Option<DateTime<Utc>>,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct UserUpdate {
    pub username: Option<String>,
    pub timezone: Option<String>,
    #[serde(default, deserialize_with = "deserialize_optional_display_settings")]
    pub display_settings: Option<DisplaySettings>,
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

fn to_user_response(user: &AuthUser) -> UserResponse {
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

    let tokens = make_tokens(&user_id.to_string(), "user", auth)?;
    Ok((StatusCode::CREATED, Json(tokens)))
}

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

    let tokens = make_tokens(&user_id.to_string(), &role, auth)?;
    Ok(Json(tokens))
}

pub async fn refresh(
    State(state): State<AppState>,
    Json(body): Json<RefreshRequest>,
) -> Result<Json<TokenResponse>, ApiError> {
    let (pool, auth) = pool_and_auth(&state)?;
    let redis_client = state
        .redis_client
        .as_ref()
        .ok_or_else(|| ApiError::internal("redis not configured"))?;

    let claims = decode_token(&body.refresh_token, auth)
        .map_err(|_| ApiError::unauthorized("Invalid refresh token"))?;

    if claims.token_type != "refresh" {
        return Err(ApiError::unauthorized("Invalid refresh token"));
    }

    if claims.jti.is_empty() {
        return Err(ApiError::unauthorized("Invalid refresh token"));
    }

    let user_id: Uuid = claims
        .sub
        .parse()
        .map_err(|_| ApiError::unauthorized("Invalid refresh token"))?;

    let row = sqlx::query("SELECT id, status, role FROM users WHERE id = $1")
        .bind(user_id)
        .fetch_optional(pool)
        .await?;

    let (user_status, role): (String, String) = match row {
        Some(r) => (r.get("status"), r.get("role")),
        None => return Err(ApiError::unauthorized("User not found or disabled")),
    };

    if user_status != "active" && user_status != "restoring" {
        return Err(ApiError::unauthorized("User not found or disabled"));
    }

    sqlx::query("UPDATE users SET last_online_at = $1 WHERE id = $2")
        .bind(Utc::now())
        .bind(user_id)
        .execute(pool)
        .await?;

    let tokens = make_tokens(&user_id.to_string(), &role, auth)?;
    let replay_key = blackbox_auth::refresh_replay_key(&claims.jti);
    let ttl_secs = auth.refresh_ttl_days * 86400;
    let mut conn = redis_client
        .get_multiplexed_async_connection()
        .await
        .map_err(|e| ApiError::unavailable(format!("redis: {e}")))?;

    let was_set: bool = redis::cmd("SET")
        .arg(&replay_key)
        .arg("1")
        .arg("EX")
        .arg(ttl_secs)
        .arg("NX")
        .query_async(&mut conn)
        .await
        .map_err(|e| ApiError::unavailable(format!("redis: {e}")))?;

    if !was_set {
        return Err(ApiError::unauthorized("Token has been revoked"));
    }

    Ok(Json(tokens))
}

pub async fn get_me(user: AuthUser) -> Result<Json<UserResponse>, ApiError> {
    Ok(Json(to_user_response(&user)))
}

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

    let mut set_clauses = Vec::new();
    let mut bind_index = 1u32;
    let mut binds_str: Vec<String> = Vec::new();
    let mut binds_json: Vec<serde_json::Value> = Vec::new();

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

    if set_clauses.is_empty() {
        return Ok(Json(to_user_response(&user)));
    }

    set_clauses.push("updated_at = now()".to_owned());
    let sql = format!(
        "UPDATE users SET {} WHERE id = $1 \
         RETURNING id, email, username, timezone, display_settings, status, role, last_online_at",
        set_clauses.join(", ")
    );

    let mut query = sqlx::query(&sql).bind(user.id);
    let mut si = 0;
    let ji = 0;
    if body.username.is_some() {
        query = query.bind(&binds_str[si]);
        si += 1;
    }
    if body.timezone.is_some() {
        query = query.bind(&binds_str[si]);
    }
    if body.display_settings.is_some() {
        query = query.bind(&binds_json[ji]);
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

    Ok(Json(to_user_response(&updated)))
}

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
mod tests {
    use super::*;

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
}
