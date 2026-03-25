use chrono::{Duration, TimeZone, Utc};
use jsonwebtoken::{
    Algorithm, DecodingKey, EncodingKey, Header, Validation, decode, encode,
    errors::Error as JwtError,
};
use serde::{Deserialize, Serialize};
use thiserror::Error;
use uuid::Uuid;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum TokenKind {
    Access,
    Refresh,
}

impl TokenKind {
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::Access => "access",
            Self::Refresh => "refresh",
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct AuthTokenClaims {
    pub sub: String,
    #[serde(rename = "type")]
    pub token_type: String,
    pub role: String,
    pub exp: i64,
    pub jti: String,
}

#[derive(Debug, Clone)]
pub struct AuthTokenSettings {
    pub secret_key: String,
    pub algorithm: Algorithm,
    pub access_ttl_minutes: i64,
    pub refresh_ttl_days: i64,
}

impl AuthTokenSettings {
    pub fn hs256(
        secret_key: impl Into<String>,
        access_ttl_minutes: i64,
        refresh_ttl_days: i64,
    ) -> Self {
        Self {
            secret_key: secret_key.into(),
            algorithm: Algorithm::HS256,
            access_ttl_minutes,
            refresh_ttl_days,
        }
    }
}

#[derive(Debug, Error)]
pub enum AuthTokenError {
    #[error("jwt error: {0}")]
    Jwt(#[from] JwtError),
}

fn create_token(
    user_id: &str,
    role: &str,
    token_kind: TokenKind,
    ttl: Duration,
    settings: &AuthTokenSettings,
) -> Result<String, AuthTokenError> {
    let claims = AuthTokenClaims {
        sub: user_id.to_owned(),
        token_type: token_kind.as_str().to_owned(),
        role: role.to_owned(),
        exp: (Utc::now() + ttl).timestamp(),
        jti: Uuid::new_v4().to_string(),
    };
    let header = Header::new(settings.algorithm);
    let token = encode(
        &header,
        &claims,
        &EncodingKey::from_secret(settings.secret_key.as_bytes()),
    )?;
    Ok(token)
}

pub fn create_access_token(
    user_id: &str,
    role: &str,
    settings: &AuthTokenSettings,
) -> Result<String, AuthTokenError> {
    create_token(
        user_id,
        role,
        TokenKind::Access,
        Duration::minutes(settings.access_ttl_minutes),
        settings,
    )
}

pub fn create_refresh_token(
    user_id: &str,
    role: &str,
    settings: &AuthTokenSettings,
) -> Result<String, AuthTokenError> {
    create_token(
        user_id,
        role,
        TokenKind::Refresh,
        Duration::days(settings.refresh_ttl_days),
        settings,
    )
}

pub fn decode_token(
    token: &str,
    settings: &AuthTokenSettings,
) -> Result<AuthTokenClaims, AuthTokenError> {
    let mut validation = Validation::new(settings.algorithm);
    validation.validate_exp = true;
    let data = decode::<AuthTokenClaims>(
        token,
        &DecodingKey::from_secret(settings.secret_key.as_bytes()),
        &validation,
    )?;
    Ok(data.claims)
}

pub fn exp_to_utc(exp: i64) -> chrono::DateTime<Utc> {
    Utc.timestamp_opt(exp, 0).single().expect("valid unix ts")
}

#[cfg(test)]
mod tests {
    use super::{
        AuthTokenSettings, create_access_token, create_refresh_token, decode_token, exp_to_utc,
    };
    use chrono::Utc;

    fn settings() -> AuthTokenSettings {
        AuthTokenSettings::hs256("test-secret", 15, 7)
    }

    #[test]
    fn access_token_decodes_with_expected_claims() {
        let token =
            create_access_token("user-1", "user", &settings()).expect("token should encode");
        let claims = decode_token(&token, &settings()).expect("token should decode");
        assert_eq!(claims.sub, "user-1");
        assert_eq!(claims.token_type, "access");
        assert_eq!(claims.role, "user");
        assert!(!claims.jti.is_empty());
        assert!(exp_to_utc(claims.exp) > Utc::now());
    }

    #[test]
    fn refresh_token_uses_longer_ttl() {
        let token =
            create_refresh_token("user-1", "admin", &settings()).expect("token should encode");
        let claims = decode_token(&token, &settings()).expect("token should decode");
        assert_eq!(claims.token_type, "refresh");
        assert_eq!(claims.role, "admin");
        assert!(exp_to_utc(claims.exp) > Utc::now() + chrono::Duration::hours(1));
    }
}
