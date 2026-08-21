use std::path::Path;

use blackbox_runtime_kernel::ConfigError;

pub const DEFAULT_BIND_ADDR: &str = "127.0.0.1:8080";
pub const DEFAULT_DATABASE_URL: &str = "postgres://blackbox:blackbox@localhost:5432/blackbox";
pub const DEFAULT_REDIS_URL: &str = "redis://localhost:6379/0";
pub const DEFAULT_STORAGE_PATH: &str = "/app/storage";
pub const DEFAULT_CORS_ORIGINS_RAW: &str = "http://localhost:3000";
pub const DEFAULT_CORS_ORIGINS: [&str; 1] = [DEFAULT_CORS_ORIGINS_RAW];
pub const DEFAULT_MAX_UPLOAD_SIZE_MB_RAW: &str = "50";
pub const DEFAULT_MAX_UPLOAD_SIZE_MB: u32 = 50;
pub const DEFAULT_PROVIDER_VALIDATION_PUBLIC_HTTPS_ONLY_RAW: &str = "true";
pub const DEFAULT_PROVIDER_VALIDATION_PUBLIC_HTTPS_ONLY: bool = true;
pub const DEFAULT_EXPORT_QUEUE_NAME: &str = "rust-export-artifact";
pub const DEFAULT_BACKUP_QUEUE_NAME: &str = "rust-backup-artifact";
pub const DEFAULT_RESTORE_QUEUE_NAME: &str = "rust-restore-artifact";
pub const DEFAULT_MOMENTS_QUEUE_NAME: &str = "rust-moments-worker";
pub const DEFAULT_MOMENTS_DEAD_LETTER_QUEUE_NAME: &str = "rust-moments-worker-dead-letter";
pub const DEFAULT_DIARY_QUEUE_NAME: &str = "rust-diary-worker";
pub const DEFAULT_DIARY_DEAD_LETTER_QUEUE_NAME: &str = "rust-diary-worker-dead-letter";
pub const DEFAULT_ERROR_LOG_CLEANUP_QUEUE_NAME: &str = "rust-maintenance-error-log-cleanup";
pub const DEFAULT_ERROR_LOG_CLEANUP_DEAD_LETTER_QUEUE_NAME: &str =
    "rust-maintenance-error-log-cleanup-dead-letter";
pub const DEFAULT_SECRET_KEY: &str = "change-me-in-production";
pub const DEFAULT_JWT_ALGORITHM: &str = "HS256";
pub const DEFAULT_JWT_ACCESS_TTL_MINUTES_RAW: &str = "15";
pub const DEFAULT_JWT_ACCESS_TTL_MINUTES: i64 = 15;
pub const DEFAULT_JWT_REFRESH_TTL_DAYS_RAW: &str = "7";
pub const DEFAULT_JWT_REFRESH_TTL_DAYS: i64 = 7;
pub const DEFAULT_BCRYPT_COST_RAW: &str = "12";
pub const DEFAULT_BCRYPT_COST: u32 = 12;
pub const DEFAULT_OPENAI_COMPAT_LITELLM_ENABLED_RAW: &str = "false";
pub const DEFAULT_OPENAI_COMPAT_LITELLM_ENABLED: bool = false;

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ApiShellConfig {
    pub bind_addr: String,
    pub auth: ApiShellAuthConfig,
    pub database_url: String,
    pub redis_url: String,
    pub storage_path: String,
    pub cors_origins: Vec<String>,
    pub max_upload_size_mb: u32,
    pub provider_validation_public_https_only: bool,
    pub export_queue_name: String,
    pub backup_queue_name: String,
    pub restore_queue_name: String,
    pub moments_queue_name: String,
    pub moments_dead_letter_queue_name: String,
    pub diary_queue_name: String,
    pub diary_dead_letter_queue_name: String,
    pub error_log_cleanup_queue_name: String,
    pub error_log_cleanup_dead_letter_queue_name: String,
    pub provider: ApiShellProviderConfig,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ApiShellAuthConfig {
    pub secret_key: String,
    pub jwt_algorithm: String,
    pub access_ttl_minutes: i64,
    pub refresh_ttl_days: i64,
    pub bcrypt_cost: u32,
    pub encryption_key_b64: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ApiShellProviderConfig {
    pub openai_compat_litellm_enabled: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Default)]
pub struct ApiShellConfigParts<'a> {
    pub bind_addr: Option<&'a str>,
    pub database_url: Option<&'a str>,
    pub redis_url: Option<&'a str>,
    pub storage_path: Option<&'a str>,
    pub cors_origins: Option<&'a str>,
    pub max_upload_size_mb: Option<&'a str>,
    pub provider_validation_public_https_only: Option<&'a str>,
    pub export_queue_name: Option<&'a str>,
    pub backup_queue_name: Option<&'a str>,
    pub restore_queue_name: Option<&'a str>,
    pub moments_queue_name: Option<&'a str>,
    pub moments_dead_letter_queue_name: Option<&'a str>,
    pub diary_queue_name: Option<&'a str>,
    pub diary_dead_letter_queue_name: Option<&'a str>,
    pub error_log_cleanup_queue_name: Option<&'a str>,
    pub error_log_cleanup_dead_letter_queue_name: Option<&'a str>,
    pub secret_key: Option<&'a str>,
    pub jwt_algorithm: Option<&'a str>,
    pub jwt_access_ttl_minutes: Option<&'a str>,
    pub jwt_refresh_ttl_days: Option<&'a str>,
    pub bcrypt_cost: Option<&'a str>,
    pub encryption_key: Option<&'a str>,
    pub openai_compat_litellm_enabled: Option<&'a str>,
}

impl ApiShellConfig {
    pub fn from_config_parts(parts: ApiShellConfigParts<'_>) -> Result<Self, ConfigError> {
        let bind_addr = parse_bind_addr(parts.bind_addr)?;
        let database_url =
            normalize_database_url(parts.database_url.unwrap_or(DEFAULT_DATABASE_URL))?;
        let redis_url =
            required_non_empty("REDIS_URL", parts.redis_url.unwrap_or(DEFAULT_REDIS_URL))?
                .to_string();
        let storage_path =
            normalize_storage_path(parts.storage_path.unwrap_or(DEFAULT_STORAGE_PATH))?;
        let cors_origins =
            parse_cors_origins(parts.cors_origins.unwrap_or(DEFAULT_CORS_ORIGINS_RAW))?;
        let max_upload_size_mb = parse_positive_u32(
            "MAX_UPLOAD_SIZE_MB",
            parts
                .max_upload_size_mb
                .unwrap_or(DEFAULT_MAX_UPLOAD_SIZE_MB_RAW),
        )?;
        let provider_validation_public_https_only = parse_bool(
            "PROVIDER_VALIDATION_PUBLIC_HTTPS_ONLY",
            parts
                .provider_validation_public_https_only
                .unwrap_or(DEFAULT_PROVIDER_VALIDATION_PUBLIC_HTTPS_ONLY_RAW),
        )?;
        let export_queue_name =
            parse_runtime_queue_name(parts.export_queue_name, DEFAULT_EXPORT_QUEUE_NAME)?;
        let backup_queue_name =
            parse_runtime_queue_name(parts.backup_queue_name, DEFAULT_BACKUP_QUEUE_NAME)?;
        let restore_queue_name =
            parse_runtime_queue_name(parts.restore_queue_name, DEFAULT_RESTORE_QUEUE_NAME)?;
        let moments_queue_name =
            parse_runtime_queue_name(parts.moments_queue_name, DEFAULT_MOMENTS_QUEUE_NAME)?;
        let moments_dead_letter_queue_name = parse_runtime_queue_name(
            parts.moments_dead_letter_queue_name,
            DEFAULT_MOMENTS_DEAD_LETTER_QUEUE_NAME,
        )?;
        let diary_queue_name =
            parse_runtime_queue_name(parts.diary_queue_name, DEFAULT_DIARY_QUEUE_NAME)?;
        let diary_dead_letter_queue_name = parse_runtime_queue_name(
            parts.diary_dead_letter_queue_name,
            DEFAULT_DIARY_DEAD_LETTER_QUEUE_NAME,
        )?;
        let error_log_cleanup_queue_name = parse_runtime_queue_name(
            parts.error_log_cleanup_queue_name,
            DEFAULT_ERROR_LOG_CLEANUP_QUEUE_NAME,
        )?;
        let error_log_cleanup_dead_letter_queue_name = parse_runtime_queue_name(
            parts.error_log_cleanup_dead_letter_queue_name,
            DEFAULT_ERROR_LOG_CLEANUP_DEAD_LETTER_QUEUE_NAME,
        )?;
        let secret_key =
            required_non_empty("SECRET_KEY", parts.secret_key.unwrap_or(DEFAULT_SECRET_KEY))?
                .to_string();
        let jwt_algorithm =
            parse_jwt_algorithm(parts.jwt_algorithm.unwrap_or(DEFAULT_JWT_ALGORITHM))?;
        let access_ttl_minutes = parse_positive_i64(
            "JWT_ACCESS_TTL_MINUTES",
            parts
                .jwt_access_ttl_minutes
                .unwrap_or(DEFAULT_JWT_ACCESS_TTL_MINUTES_RAW),
        )?;
        let refresh_ttl_days = parse_positive_i64(
            "JWT_REFRESH_TTL_DAYS",
            parts
                .jwt_refresh_ttl_days
                .unwrap_or(DEFAULT_JWT_REFRESH_TTL_DAYS_RAW),
        )?;
        let bcrypt_cost = parse_positive_u32(
            "BCRYPT_COST",
            parts.bcrypt_cost.unwrap_or(DEFAULT_BCRYPT_COST_RAW),
        )?;
        let encryption_key_b64 = match parts.encryption_key {
            Some(raw) if !raw.trim().is_empty() => {
                blackbox_auth::validate_encryption_key(raw.trim()).map_err(|_| {
                    ConfigError::Invalid("ENCRYPTION_KEY must decode to exactly 32 bytes (AES-256)")
                })?;
                Some(raw.trim().to_string())
            }
            Some(_) => {
                return Err(ConfigError::Invalid(
                    "ENCRYPTION_KEY is required and cannot be empty",
                ));
            }
            None => None,
        };
        let openai_compat_litellm_enabled = parse_bool(
            "OPENAI_COMPAT_LITELLM_ENABLED",
            parts
                .openai_compat_litellm_enabled
                .unwrap_or(DEFAULT_OPENAI_COMPAT_LITELLM_ENABLED_RAW),
        )?;

        Ok(Self {
            bind_addr,
            auth: ApiShellAuthConfig {
                secret_key,
                jwt_algorithm,
                access_ttl_minutes,
                refresh_ttl_days,
                bcrypt_cost,
                encryption_key_b64,
            },
            database_url,
            redis_url,
            storage_path,
            cors_origins,
            max_upload_size_mb,
            provider_validation_public_https_only,
            export_queue_name,
            backup_queue_name,
            restore_queue_name,
            moments_queue_name,
            moments_dead_letter_queue_name,
            diary_queue_name,
            diary_dead_letter_queue_name,
            error_log_cleanup_queue_name,
            error_log_cleanup_dead_letter_queue_name,
            provider: ApiShellProviderConfig {
                openai_compat_litellm_enabled,
            },
        })
    }

    pub fn from_env() -> Result<Self, ConfigError> {
        let bind_addr = std::env::var("RUST_API_BIND_ADDR").ok();
        let database_url = std::env::var("DATABASE_URL").ok();
        let redis_url = std::env::var("REDIS_URL").ok();
        let storage_path = std::env::var("STORAGE_PATH").ok();
        let cors_origins = std::env::var("CORS_ORIGINS").ok();
        let max_upload_size_mb = std::env::var("MAX_UPLOAD_SIZE_MB").ok();
        let provider_validation_public_https_only =
            std::env::var("PROVIDER_VALIDATION_PUBLIC_HTTPS_ONLY").ok();
        let export_queue_name = std::env::var("RUST_EXPORT_QUEUE_NAME").ok();
        let backup_queue_name = std::env::var("RUST_BACKUP_QUEUE_NAME").ok();
        let restore_queue_name = std::env::var("RUST_RESTORE_QUEUE_NAME").ok();
        let moments_queue_name = std::env::var("RUST_MOMENTS_QUEUE_NAME").ok();
        let moments_dead_letter_queue_name =
            std::env::var("RUST_MOMENTS_DEAD_LETTER_QUEUE_NAME").ok();
        let diary_queue_name = std::env::var("RUST_DIARY_QUEUE_NAME").ok();
        let diary_dead_letter_queue_name = std::env::var("RUST_DIARY_DEAD_LETTER_QUEUE_NAME").ok();
        let error_log_cleanup_queue_name = std::env::var("RUST_ERROR_LOG_CLEANUP_QUEUE_NAME").ok();
        let error_log_cleanup_dead_letter_queue_name =
            std::env::var("RUST_ERROR_LOG_CLEANUP_DEAD_LETTER_QUEUE_NAME").ok();
        let secret_key = std::env::var("SECRET_KEY").ok();
        let jwt_algorithm = std::env::var("JWT_ALGORITHM").ok();
        let jwt_access_ttl_minutes = std::env::var("JWT_ACCESS_TTL_MINUTES").ok();
        let jwt_refresh_ttl_days = std::env::var("JWT_REFRESH_TTL_DAYS").ok();
        let bcrypt_cost = std::env::var("BCRYPT_COST").ok();
        let encryption_key = std::env::var("ENCRYPTION_KEY").ok();
        let openai_compat_litellm_enabled = std::env::var("OPENAI_COMPAT_LITELLM_ENABLED").ok();
        Self::from_config_parts(ApiShellConfigParts {
            bind_addr: bind_addr.as_deref(),
            database_url: database_url.as_deref(),
            redis_url: redis_url.as_deref(),
            storage_path: storage_path.as_deref(),
            cors_origins: cors_origins.as_deref(),
            max_upload_size_mb: max_upload_size_mb.as_deref(),
            provider_validation_public_https_only: provider_validation_public_https_only.as_deref(),
            export_queue_name: export_queue_name.as_deref(),
            backup_queue_name: backup_queue_name.as_deref(),
            restore_queue_name: restore_queue_name.as_deref(),
            moments_queue_name: moments_queue_name.as_deref(),
            moments_dead_letter_queue_name: moments_dead_letter_queue_name.as_deref(),
            diary_queue_name: diary_queue_name.as_deref(),
            diary_dead_letter_queue_name: diary_dead_letter_queue_name.as_deref(),
            error_log_cleanup_queue_name: error_log_cleanup_queue_name.as_deref(),
            error_log_cleanup_dead_letter_queue_name: error_log_cleanup_dead_letter_queue_name
                .as_deref(),
            secret_key: secret_key.as_deref(),
            jwt_algorithm: jwt_algorithm.as_deref(),
            jwt_access_ttl_minutes: jwt_access_ttl_minutes.as_deref(),
            jwt_refresh_ttl_days: jwt_refresh_ttl_days.as_deref(),
            bcrypt_cost: bcrypt_cost.as_deref(),
            encryption_key: encryption_key.as_deref(),
            openai_compat_litellm_enabled: openai_compat_litellm_enabled.as_deref(),
        })
    }
}

fn required_non_empty<'a>(name: &'static str, value: &'a str) -> Result<&'a str, ConfigError> {
    let trimmed = value.trim();
    if trimmed.is_empty() {
        return Err(ConfigError::Invalid(match name {
            "SECRET_KEY" => "SECRET_KEY is required and cannot be empty",
            "REDIS_URL" => "REDIS_URL is required and cannot be empty",
            _ => "required setting is empty",
        }));
    }
    Ok(trimmed)
}

fn parse_bind_addr(raw: Option<&str>) -> Result<String, ConfigError> {
    let value = raw.unwrap_or(DEFAULT_BIND_ADDR);
    if value.trim().is_empty() {
        return Err(ConfigError::Invalid("RUST_API_BIND_ADDR must not be empty"));
    }
    if value != value.trim() {
        return Err(ConfigError::Invalid(
            "RUST_API_BIND_ADDR must not include surrounding whitespace",
        ));
    }
    Ok(value.to_string())
}

fn normalize_database_url(raw: &str) -> Result<String, ConfigError> {
    let trimmed = required_non_empty("DATABASE_URL", raw)?;
    Ok(trimmed.to_string())
}

fn normalize_storage_path(raw: &str) -> Result<String, ConfigError> {
    let trimmed = raw.trim();
    if trimmed.is_empty() {
        return Err(ConfigError::Invalid(
            "STORAGE_PATH is required and cannot be empty",
        ));
    }
    let path = Path::new(trimmed);
    if !path.is_absolute() {
        return Err(ConfigError::Invalid("STORAGE_PATH must be absolute"));
    }
    Ok(trimmed.to_string())
}

fn parse_cors_origins(raw: &str) -> Result<Vec<String>, ConfigError> {
    let trimmed = raw.trim();
    if trimmed.is_empty() {
        return Err(ConfigError::Invalid(
            "CORS_ORIGINS is required and cannot be empty",
        ));
    }

    let values = if trimmed.starts_with('[') {
        serde_json::from_str::<Vec<String>>(trimmed).map_err(|_| {
            ConfigError::Invalid("CORS_ORIGINS must be a JSON list or comma-separated list")
        })?
    } else {
        trimmed.split(',').map(str::to_string).collect()
    };

    let origins: Vec<String> = values
        .into_iter()
        .map(|value| value.trim().to_string())
        .filter(|value| !value.is_empty())
        .collect();
    if origins.is_empty() {
        return Err(ConfigError::Invalid(
            "CORS_ORIGINS must include at least one origin",
        ));
    }
    Ok(origins)
}

fn parse_runtime_queue_name(raw: Option<&str>, default: &str) -> Result<String, ConfigError> {
    let value = raw.unwrap_or(default);
    if value.trim().is_empty() {
        return Err(ConfigError::Invalid("runtime queue name must not be empty"));
    }
    if value != value.trim() {
        return Err(ConfigError::Invalid(
            "runtime queue name must not include surrounding whitespace",
        ));
    }
    Ok(value.to_string())
}

fn parse_jwt_algorithm(raw: &str) -> Result<String, ConfigError> {
    match raw.trim() {
        "HS256" => Ok("HS256".to_string()),
        _ => Err(ConfigError::Invalid("JWT_ALGORITHM must be HS256")),
    }
}

fn parse_positive_i64(name: &'static str, raw: &str) -> Result<i64, ConfigError> {
    raw.trim()
        .parse::<i64>()
        .ok()
        .filter(|value| *value > 0)
        .ok_or(ConfigError::Invalid(match name {
            "JWT_ACCESS_TTL_MINUTES" => "JWT_ACCESS_TTL_MINUTES must be a positive integer",
            "JWT_REFRESH_TTL_DAYS" => "JWT_REFRESH_TTL_DAYS must be a positive integer",
            _ => "setting must be a positive integer",
        }))
}

fn parse_positive_u32(name: &'static str, raw: &str) -> Result<u32, ConfigError> {
    raw.trim()
        .parse::<u32>()
        .ok()
        .filter(|value| *value > 0)
        .ok_or(ConfigError::Invalid(match name {
            "BCRYPT_COST" => "BCRYPT_COST must be a positive integer",
            _ => "setting must be a positive integer",
        }))
}

fn parse_bool(name: &'static str, raw: &str) -> Result<bool, ConfigError> {
    match raw.trim().to_ascii_lowercase().as_str() {
        "1" | "true" | "yes" | "on" => Ok(true),
        "0" | "false" | "no" | "off" => Ok(false),
        _ => Err(ConfigError::Invalid(match name {
            "OPENAI_COMPAT_LITELLM_ENABLED" => "OPENAI_COMPAT_LITELLM_ENABLED must be a boolean",
            "PROVIDER_VALIDATION_PUBLIC_HTTPS_ONLY" => {
                "PROVIDER_VALIDATION_PUBLIC_HTTPS_ONLY must be a boolean"
            }
            "RUST_STORAGE_CLEANUP_OWNER_ENABLED" => {
                "RUST_STORAGE_CLEANUP_OWNER_ENABLED must be a boolean"
            }
            "RUST_RESTORE_EXECUTOR_ENABLED" => "RUST_RESTORE_EXECUTOR_ENABLED must be a boolean",
            _ => "setting must be a boolean",
        })),
    }
}
