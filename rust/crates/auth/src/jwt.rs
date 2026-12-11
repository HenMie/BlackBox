use base64::{Engine, engine::general_purpose::URL_SAFE_NO_PAD};
use chrono::{Duration, TimeZone, Utc};
use hmac::{Hmac, Mac};
use jsonwebtoken::{
    Algorithm, DecodingKey, EncodingKey, Header, Validation, decode, encode,
    errors::Error as JwtError,
};
use serde::{Deserialize, Serialize};
use sha2::Sha256;
use thiserror::Error;
use uuid::Uuid;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum TokenKind {
    Access,
    Refresh,
}

impl TokenKind {
    pub const ALL: [Self; 2] = [Self::Access, Self::Refresh];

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

pub fn exp_to_utc(exp: i64) -> Option<chrono::DateTime<Utc>> {
    Utc.timestamp_opt(exp, 0).single()
}

pub fn refresh_replay_key(jti: &str) -> String {
    format!("used_rt:{jti}")
}

/// Returns a keyed digest suitable for storing a refresh token server-side.
/// The raw token is intentionally never persisted or included in diagnostics.
pub fn refresh_token_hash(token: &str, secret_key: &str) -> String {
    let mut mac = Hmac::<Sha256>::new_from_slice(secret_key.as_bytes())
        .expect("HMAC-SHA256 accepts keys of every length");
    mac.update(b"blackbox-refresh-token-v1\0");
    mac.update(token.as_bytes());
    URL_SAFE_NO_PAD.encode(mac.finalize().into_bytes())
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::{
        AuthTokenSettings, create_access_token, create_refresh_token, decode_token, exp_to_utc,
        refresh_replay_key, refresh_token_hash,
    };
    use chrono::Utc;

    fn settings() -> AuthTokenSettings {
        AuthTokenSettings::hs256("test-secret", 15, 7)
    }

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../fixtures")
            .join(file_name)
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
        assert!(exp_to_utc(claims.exp).expect("valid access exp") > Utc::now());
    }

    #[test]
    fn refresh_token_uses_longer_ttl() {
        let token =
            create_refresh_token("user-1", "admin", &settings()).expect("token should encode");
        let claims = decode_token(&token, &settings()).expect("token should decode");
        assert_eq!(claims.token_type, "refresh");
        assert_eq!(claims.role, "admin");
        assert!(
            exp_to_utc(claims.exp).expect("valid refresh exp")
                > Utc::now() + chrono::Duration::hours(1)
        );
    }

    #[test]
    fn exp_to_utc_handles_out_of_range_timestamps_without_panicking() {
        assert_eq!(exp_to_utc(i64::MAX), None);
        assert_eq!(exp_to_utc(i64::MIN), None);
        assert_eq!(
            exp_to_utc(0)
                .expect("unix epoch should convert")
                .timestamp(),
            0
        );
    }

    #[test]
    fn auth_token_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("auth_compat_contracts.json"))
            .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");

        let access =
            create_access_token("user-1", "user", &settings()).expect("access token should work");
        let refresh = create_refresh_token("user-1", "admin", &settings())
            .expect("refresh token should work");
        let access_claims = decode_token(&access, &settings()).expect("access decode should work");
        let refresh_claims =
            decode_token(&refresh, &settings()).expect("refresh decode should work");

        for claim in json["jwt_required_claims"]
            .as_array()
            .expect("jwt_required_claims should be array")
        {
            let key = claim.as_str().expect("claim name should be string");
            let access_value = serde_json::to_value(&access_claims).expect("serialize access");
            let refresh_value = serde_json::to_value(&refresh_claims).expect("serialize refresh");
            assert!(
                access_value.get(key).is_some(),
                "missing access claim {key}"
            );
            assert!(
                refresh_value.get(key).is_some(),
                "missing refresh claim {key}"
            );
        }

        assert_eq!(
            access_claims.token_type,
            json["access_type"]
                .as_str()
                .expect("access_type should be string")
        );
        assert_eq!(
            refresh_claims.token_type,
            json["refresh_type"]
                .as_str()
                .expect("refresh_type should be string")
        );
        assert!(
            refresh_claims.exp - access_claims.exp
                > json["refresh_longer_than_access_by_seconds"]
                    .as_i64()
                    .expect("refresh threshold should be integer")
        );
    }

    #[test]
    fn refresh_replay_key_matches_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("auth_compat_contracts.json"))
            .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");
        let prefix = json["refresh_replay_key_prefix"]
            .as_str()
            .expect("prefix should be string");
        assert_eq!(refresh_replay_key("abc"), format!("{prefix}abc"));
    }

    #[test]
    fn refresh_token_hash_is_keyed_and_does_not_expose_token() {
        let token = "header.payload.signature";
        let digest = refresh_token_hash(token, "test-secret");
        assert_ne!(digest, token);
        assert_eq!(digest, refresh_token_hash(token, "test-secret"));
        assert_ne!(digest, refresh_token_hash(token, "other-secret"));
    }
}
