use std::path::Path;

use blackbox_runtime_kernel::{ConfigError, RuntimeMode};

pub const DEFAULT_BIND_ADDR: &str = "127.0.0.1:8080";
pub const DEFAULT_RUNTIME_MODE: &str = "shadow";
pub const DEFAULT_DATABASE_URL: &str =
    "postgresql+asyncpg://blackbox:blackbox@localhost:5432/blackbox";
pub const DEFAULT_REDIS_URL: &str = "redis://localhost:6379/0";
pub const DEFAULT_STORAGE_PATH: &str = "/app/storage";
pub const DEFAULT_CORS_ORIGINS_RAW: &str = "http://localhost:3000";
pub const DEFAULT_CORS_ORIGINS: [&str; 1] = [DEFAULT_CORS_ORIGINS_RAW];
pub const DEFAULT_MAX_UPLOAD_SIZE_MB_RAW: &str = "50";
pub const DEFAULT_MAX_UPLOAD_SIZE_MB: u32 = 50;
pub const DEFAULT_STORAGE_CLEANUP_OWNER_ENABLED_RAW: &str = "false";
pub const DEFAULT_STORAGE_CLEANUP_OWNER_ENABLED: bool = false;
pub const DEFAULT_RUST_RESTORE_EXECUTOR_ENABLED_RAW: &str = "true";
pub const DEFAULT_RUST_RESTORE_EXECUTOR_ENABLED: bool = true;
pub const DEFAULT_PROVIDER_VALIDATION_PUBLIC_HTTPS_ONLY_RAW: &str = "true";
pub const DEFAULT_PROVIDER_VALIDATION_PUBLIC_HTTPS_ONLY: bool = true;
pub const DEFAULT_TASK_QUEUE_NAME: &str = "taskiq";
pub const DEFAULT_MEMORY_WRITEBACK_QUEUE_NAME: &str = "rust-memory-writeback";
pub const DEFAULT_MEMORY_REBUILD_QUEUE_NAME: &str = "rust-memory-rebuild";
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
pub const MIN_INTERNAL_SERVICE_TOKEN_LENGTH: usize = 32;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum RuntimeOwnershipMode {
    Disabled,
    Shadow,
    ReadOnlyParity,
    CandidateWrite,
}

impl RuntimeOwnershipMode {
    pub const fn into_runtime_mode(self) -> RuntimeMode {
        match self {
            Self::Disabled => RuntimeMode::Disabled,
            Self::Shadow => RuntimeMode::Shadow,
            Self::ReadOnlyParity => RuntimeMode::ReadOnlyParity,
            Self::CandidateWrite => RuntimeMode::CandidateWrite,
        }
    }

    pub const fn from_runtime_mode(mode: RuntimeMode) -> Self {
        match mode {
            RuntimeMode::Disabled => Self::Disabled,
            RuntimeMode::Shadow => Self::Shadow,
            RuntimeMode::ReadOnlyParity => Self::ReadOnlyParity,
            RuntimeMode::CandidateWrite => Self::CandidateWrite,
        }
    }

    pub const fn as_env_value(self) -> &'static str {
        match self {
            Self::Disabled => "disabled",
            Self::Shadow => "shadow",
            Self::ReadOnlyParity => "read_only_parity",
            Self::CandidateWrite => "candidate_write",
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ApiShellConfig {
    pub bind_addr: String,
    pub ownership_mode: RuntimeOwnershipMode,
    pub internal_service_token: String,
    pub auth: ApiShellAuthConfig,
    pub database_url: String,
    pub redis_url: String,
    pub storage_path: String,
    pub cors_origins: Vec<String>,
    pub max_upload_size_mb: u32,
    pub storage_cleanup_owner_enabled: bool,
    pub rust_restore_executor_enabled: bool,
    pub provider_validation_public_https_only: bool,
    pub task_queue_name: String,
    pub memory_writeback_queue_name: String,
    pub memory_rebuild_queue_name: String,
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
    pub runtime_mode: Option<&'a str>,
    pub internal_service_token: Option<&'a str>,
    pub database_url: Option<&'a str>,
    pub redis_url: Option<&'a str>,
    pub storage_path: Option<&'a str>,
    pub cors_origins: Option<&'a str>,
    pub max_upload_size_mb: Option<&'a str>,
    pub storage_cleanup_owner_enabled: Option<&'a str>,
    pub rust_restore_executor_enabled: Option<&'a str>,
    pub provider_validation_public_https_only: Option<&'a str>,
    pub task_queue_name: Option<&'a str>,
    pub memory_writeback_queue_name: Option<&'a str>,
    pub memory_rebuild_queue_name: Option<&'a str>,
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
    pub fn from_parts(
        bind_addr: Option<&str>,
        runtime_mode: Option<&str>,
    ) -> Result<Self, ConfigError> {
        Self::from_config_parts(ApiShellConfigParts {
            bind_addr,
            runtime_mode,
            ..ApiShellConfigParts::default()
        })
    }

    pub fn from_config_parts(parts: ApiShellConfigParts<'_>) -> Result<Self, ConfigError> {
        let bind_addr = parse_bind_addr(parts.bind_addr)?;
        let ownership_mode = parse_runtime_ownership_mode(parts.runtime_mode)?;
        let internal_service_token =
            parse_internal_service_token(parts.internal_service_token, ownership_mode)?;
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
        let storage_cleanup_owner_enabled = parse_bool(
            "RUST_STORAGE_CLEANUP_OWNER_ENABLED",
            parts
                .storage_cleanup_owner_enabled
                .unwrap_or(DEFAULT_STORAGE_CLEANUP_OWNER_ENABLED_RAW),
        )?;
        let rust_restore_executor_enabled = parse_bool(
            "RUST_RESTORE_EXECUTOR_ENABLED",
            parts
                .rust_restore_executor_enabled
                .unwrap_or(DEFAULT_RUST_RESTORE_EXECUTOR_ENABLED_RAW),
        )?;
        let provider_validation_public_https_only = parse_bool(
            "PROVIDER_VALIDATION_PUBLIC_HTTPS_ONLY",
            parts
                .provider_validation_public_https_only
                .unwrap_or(DEFAULT_PROVIDER_VALIDATION_PUBLIC_HTTPS_ONLY_RAW),
        )?;
        let default_job_queue_names = crate::default_runtime_job_queue_metric_names();
        let task_queue_name = parse_runtime_queue_name(
            parts.task_queue_name,
            &default_job_queue_names.task_queue_name,
        )?;
        let memory_writeback_queue_name = parse_runtime_queue_name(
            parts.memory_writeback_queue_name,
            &default_job_queue_names.memory_writeback_queue_name,
        )?;
        let memory_rebuild_queue_name = parse_runtime_queue_name(
            parts.memory_rebuild_queue_name,
            &default_job_queue_names.memory_rebuild_queue_name,
        )?;
        let export_queue_name = parse_runtime_queue_name(
            parts.export_queue_name,
            &default_job_queue_names.export_queue_name,
        )?;
        let backup_queue_name = parse_runtime_queue_name(
            parts.backup_queue_name,
            &default_job_queue_names.backup_queue_name,
        )?;
        let restore_queue_name = parse_runtime_queue_name(
            parts.restore_queue_name,
            &default_job_queue_names.restore_queue_name,
        )?;
        let moments_queue_name = parse_runtime_queue_name(
            parts.moments_queue_name,
            &default_job_queue_names.moments_queue_name,
        )?;
        let moments_dead_letter_queue_name = parse_runtime_queue_name(
            parts.moments_dead_letter_queue_name,
            &default_job_queue_names.moments_dead_letter_queue_name,
        )?;
        let diary_queue_name = parse_runtime_queue_name(
            parts.diary_queue_name,
            &default_job_queue_names.diary_queue_name,
        )?;
        let diary_dead_letter_queue_name = parse_runtime_queue_name(
            parts.diary_dead_letter_queue_name,
            &default_job_queue_names.diary_dead_letter_queue_name,
        )?;
        let error_log_cleanup_queue_name = parse_runtime_queue_name(
            parts.error_log_cleanup_queue_name,
            &default_job_queue_names.error_log_cleanup_queue_name,
        )?;
        let error_log_cleanup_dead_letter_queue_name = parse_runtime_queue_name(
            parts.error_log_cleanup_dead_letter_queue_name,
            &default_job_queue_names.error_log_cleanup_dead_letter_queue_name,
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
            ownership_mode,
            internal_service_token,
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
            storage_cleanup_owner_enabled,
            rust_restore_executor_enabled,
            provider_validation_public_https_only,
            task_queue_name,
            memory_writeback_queue_name,
            memory_rebuild_queue_name,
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
        Self::from_env_with_runtime_mode_override(None)
    }

    pub fn from_env_with_runtime_mode_override(
        runtime_mode_override: Option<RuntimeOwnershipMode>,
    ) -> Result<Self, ConfigError> {
        let bind_addr = std::env::var("RUST_API_BIND_ADDR").ok();
        let runtime_mode = std::env::var("RUST_RUNTIME_MODE").ok();
        let internal_service_token = std::env::var("BLACKBOX_INTERNAL_SERVICE_TOKEN").ok();
        let database_url = std::env::var("DATABASE_URL").ok();
        let redis_url = std::env::var("REDIS_URL").ok();
        let storage_path = std::env::var("STORAGE_PATH").ok();
        let cors_origins = std::env::var("CORS_ORIGINS").ok();
        let max_upload_size_mb = std::env::var("MAX_UPLOAD_SIZE_MB").ok();
        let storage_cleanup_owner_enabled =
            std::env::var("RUST_STORAGE_CLEANUP_OWNER_ENABLED").ok();
        let rust_restore_executor_enabled = std::env::var("RUST_RESTORE_EXECUTOR_ENABLED").ok();
        let provider_validation_public_https_only =
            std::env::var("PROVIDER_VALIDATION_PUBLIC_HTTPS_ONLY").ok();
        let task_queue_name = std::env::var("TASKIQ_QUEUE_NAME").ok();
        let memory_writeback_queue_name = std::env::var("RUST_MEMORY_WRITEBACK_QUEUE_NAME").ok();
        let memory_rebuild_queue_name = std::env::var("RUST_MEMORY_REBUILD_QUEUE_NAME").ok();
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
            runtime_mode: runtime_mode_override
                .map(RuntimeOwnershipMode::as_env_value)
                .or(runtime_mode.as_deref()),
            internal_service_token: internal_service_token.as_deref(),
            database_url: database_url.as_deref(),
            redis_url: redis_url.as_deref(),
            storage_path: storage_path.as_deref(),
            cors_origins: cors_origins.as_deref(),
            max_upload_size_mb: max_upload_size_mb.as_deref(),
            storage_cleanup_owner_enabled: storage_cleanup_owner_enabled.as_deref(),
            rust_restore_executor_enabled: rust_restore_executor_enabled.as_deref(),
            provider_validation_public_https_only: provider_validation_public_https_only.as_deref(),
            task_queue_name: task_queue_name.as_deref(),
            memory_writeback_queue_name: memory_writeback_queue_name.as_deref(),
            memory_rebuild_queue_name: memory_rebuild_queue_name.as_deref(),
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

fn parse_internal_service_token(
    raw: Option<&str>,
    ownership_mode: RuntimeOwnershipMode,
) -> Result<String, ConfigError> {
    let Some(value) = raw else {
        if matches!(ownership_mode, RuntimeOwnershipMode::CandidateWrite) {
            return Err(ConfigError::MissingSetting(
                "BLACKBOX_INTERNAL_SERVICE_TOKEN",
            ));
        }
        return Ok(String::new());
    };

    if value.is_empty() {
        if matches!(ownership_mode, RuntimeOwnershipMode::CandidateWrite) {
            return Err(ConfigError::Invalid(
                "BLACKBOX_INTERNAL_SERVICE_TOKEN must not be empty",
            ));
        }
        return Ok(String::new());
    }
    if value != value.trim() {
        return Err(ConfigError::Invalid(
            "BLACKBOX_INTERNAL_SERVICE_TOKEN must not include surrounding whitespace",
        ));
    }
    if !value.is_ascii() {
        return Err(ConfigError::Invalid(
            "BLACKBOX_INTERNAL_SERVICE_TOKEN must contain only ASCII characters",
        ));
    }
    if value.len() < MIN_INTERNAL_SERVICE_TOKEN_LENGTH {
        return Err(ConfigError::Invalid(
            "BLACKBOX_INTERNAL_SERVICE_TOKEN must contain at least 32 characters",
        ));
    }

    Ok(value.to_string())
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

fn parse_runtime_ownership_mode(raw: Option<&str>) -> Result<RuntimeOwnershipMode, ConfigError> {
    let value = raw.unwrap_or(DEFAULT_RUNTIME_MODE);
    if value.trim().is_empty() {
        return Err(ConfigError::Invalid("RUST_RUNTIME_MODE must not be empty"));
    }
    if value != value.trim() {
        return Err(ConfigError::Invalid(
            "RUST_RUNTIME_MODE must not include surrounding whitespace",
        ));
    }
    match value.to_ascii_lowercase().as_str() {
        "disabled" => Ok(RuntimeOwnershipMode::Disabled),
        "shadow" => Ok(RuntimeOwnershipMode::Shadow),
        "read_only_parity" => Ok(RuntimeOwnershipMode::ReadOnlyParity),
        "candidate_write" => Ok(RuntimeOwnershipMode::CandidateWrite),
        _ => Err(ConfigError::Invalid(
            "RUST_RUNTIME_MODE must be disabled, shadow, read_only_parity, or candidate_write",
        )),
    }
}

fn normalize_database_url(raw: &str) -> Result<String, ConfigError> {
    let trimmed = required_non_empty("DATABASE_URL", raw)?;
    Ok(trimmed
        .strip_prefix("postgresql+asyncpg://")
        .map(|rest| format!("postgres://{rest}"))
        .unwrap_or_else(|| trimmed.to_string()))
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

#[cfg(test)]
mod tests {
    use std::sync::{LazyLock, Mutex};

    use super::{ApiShellConfig, ApiShellConfigParts, RuntimeOwnershipMode};

    static ENV_LOCK: LazyLock<Mutex<()>> = LazyLock::new(|| Mutex::new(()));

    struct EnvGuard {
        saved: Vec<(&'static str, Option<String>)>,
    }

    impl Drop for EnvGuard {
        fn drop(&mut self) {
            for (key, value) in self.saved.iter().rev() {
                if let Some(value) = value {
                    // Test-only process env restore, serialized by ENV_LOCK.
                    unsafe { std::env::set_var(key, value) };
                } else {
                    // Test-only process env restore, serialized by ENV_LOCK.
                    unsafe { std::env::remove_var(key) };
                }
            }
        }
    }

    fn with_test_env(vars: &[(&'static str, &'static str)]) -> EnvGuard {
        let saved = vars
            .iter()
            .map(|(key, _)| (*key, std::env::var(key).ok()))
            .collect::<Vec<_>>();
        for (key, value) in vars {
            // Test-only process env mutation, serialized by ENV_LOCK.
            unsafe { std::env::set_var(key, value) };
        }
        EnvGuard { saved }
    }

    fn with_cleared_test_env(vars: &[&'static str]) -> EnvGuard {
        let saved = vars
            .iter()
            .map(|key| (*key, std::env::var(key).ok()))
            .collect::<Vec<_>>();
        for key in vars {
            // Test-only process env mutation, serialized by ENV_LOCK.
            unsafe { std::env::remove_var(key) };
        }
        EnvGuard { saved }
    }

    #[test]
    fn defaults_to_shadow_mode() {
        let config = ApiShellConfig::from_parts(None, None).expect("config should load");
        assert_eq!(config.bind_addr, "127.0.0.1:8080");
        assert_eq!(config.ownership_mode, RuntimeOwnershipMode::Shadow);
        assert_eq!(
            config.database_url,
            "postgres://blackbox:blackbox@localhost:5432/blackbox"
        );
        assert_eq!(config.redis_url, "redis://localhost:6379/0");
        assert_eq!(config.storage_path, "/app/storage");
        assert_eq!(
            config.cors_origins,
            vec!["http://localhost:3000".to_string()]
        );
        assert_eq!(config.max_upload_size_mb, 50);
        assert_eq!(config.auth.secret_key, "change-me-in-production");
        assert_eq!(config.auth.jwt_algorithm, "HS256");
        assert_eq!(config.auth.access_ttl_minutes, 15);
        assert_eq!(config.auth.refresh_ttl_days, 7);
        assert_eq!(config.auth.bcrypt_cost, 12);
        assert!(!config.storage_cleanup_owner_enabled);
        assert!(config.rust_restore_executor_enabled);
        assert!(config.provider_validation_public_https_only);
        assert_eq!(config.task_queue_name, "taskiq");
        assert_eq!(config.memory_writeback_queue_name, "rust-memory-writeback");
        assert_eq!(config.memory_rebuild_queue_name, "rust-memory-rebuild");
        assert_eq!(config.export_queue_name, "rust-export-artifact");
        assert_eq!(config.backup_queue_name, "rust-backup-artifact");
        assert_eq!(config.restore_queue_name, "rust-restore-artifact");
        assert_eq!(config.moments_queue_name, "rust-moments-worker");
        assert_eq!(
            config.moments_dead_letter_queue_name,
            "rust-moments-worker-dead-letter"
        );
        assert_eq!(config.diary_queue_name, "rust-diary-worker");
        assert_eq!(
            config.diary_dead_letter_queue_name,
            "rust-diary-worker-dead-letter"
        );
        assert_eq!(
            config.error_log_cleanup_queue_name,
            "rust-maintenance-error-log-cleanup"
        );
        assert_eq!(
            config.error_log_cleanup_dead_letter_queue_name,
            "rust-maintenance-error-log-cleanup-dead-letter"
        );
        assert!(!config.provider.openai_compat_litellm_enabled);
    }

    #[test]
    fn accepts_read_only_parity_mode() {
        let config =
            ApiShellConfig::from_parts(None, Some("read_only_parity")).expect("config should load");
        assert_eq!(config.ownership_mode, RuntimeOwnershipMode::ReadOnlyParity);
    }

    #[test]
    fn accepts_disabled_mode() {
        let config =
            ApiShellConfig::from_parts(None, Some("disabled")).expect("config should load");
        assert_eq!(config.ownership_mode, RuntimeOwnershipMode::Disabled);
    }

    #[test]
    fn accepts_candidate_write_mode() {
        let config = ApiShellConfig::from_config_parts(ApiShellConfigParts {
            runtime_mode: Some("candidate_write"),
            internal_service_token: Some("test-only-internal-service-token-1234567890"),
            ..ApiShellConfigParts::default()
        })
        .expect("config should load");
        assert_eq!(config.ownership_mode, RuntimeOwnershipMode::CandidateWrite);
    }

    #[test]
    fn rejects_empty_or_noncanonical_runtime_mode() {
        let blank_error = ApiShellConfig::from_config_parts(ApiShellConfigParts {
            runtime_mode: Some("   "),
            ..ApiShellConfigParts::default()
        })
        .expect_err("blank Rust runtime mode should be rejected");
        assert_eq!(
            blank_error.to_string(),
            "invalid configuration: RUST_RUNTIME_MODE must not be empty"
        );

        let noncanonical_error = ApiShellConfig::from_config_parts(ApiShellConfigParts {
            runtime_mode: Some(" candidate_write "),
            ..ApiShellConfigParts::default()
        })
        .expect_err("Rust runtime mode with surrounding whitespace should be rejected");
        assert_eq!(
            noncanonical_error.to_string(),
            "invalid configuration: RUST_RUNTIME_MODE must not include surrounding whitespace"
        );
    }

    #[test]
    fn rejects_empty_or_noncanonical_bind_addr() {
        let blank_error = ApiShellConfig::from_config_parts(ApiShellConfigParts {
            bind_addr: Some("   "),
            ..ApiShellConfigParts::default()
        })
        .expect_err("blank Rust bind address should be rejected");
        assert_eq!(
            blank_error.to_string(),
            "invalid configuration: RUST_API_BIND_ADDR must not be empty"
        );

        let noncanonical_error = ApiShellConfig::from_config_parts(ApiShellConfigParts {
            bind_addr: Some(" 0.0.0.0:9000 "),
            ..ApiShellConfigParts::default()
        })
        .expect_err("Rust bind address with surrounding whitespace should be rejected");
        assert_eq!(
            noncanonical_error.to_string(),
            "invalid configuration: RUST_API_BIND_ADDR must not include surrounding whitespace"
        );
    }

    #[test]
    fn maps_python_env_compatible_database_redis_and_storage_settings() {
        let config = ApiShellConfig::from_config_parts(ApiShellConfigParts {
            database_url: Some("postgresql+asyncpg://user:pass@postgres:5432/app"),
            redis_url: Some("redis://redis:6379/2"),
            storage_path: Some("/app/backend/storage"),
            cors_origins: Some(r#"["http://localhost:3000", "https://blackbox.example"]"#),
            max_upload_size_mb: Some("75"),
            ..ApiShellConfigParts::default()
        })
        .expect("config should load");

        assert_eq!(
            config.database_url,
            "postgres://user:pass@postgres:5432/app"
        );
        assert_eq!(config.redis_url, "redis://redis:6379/2");
        assert_eq!(config.storage_path, "/app/backend/storage");
        assert_eq!(
            config.cors_origins,
            vec![
                "http://localhost:3000".to_string(),
                "https://blackbox.example".to_string()
            ]
        );
        assert_eq!(config.max_upload_size_mb, 75);
    }

    #[test]
    fn maps_python_auth_settings_and_validates_encryption_key_shape() {
        let config = ApiShellConfig::from_config_parts(ApiShellConfigParts {
            secret_key: Some("secret"),
            jwt_algorithm: Some("HS256"),
            jwt_access_ttl_minutes: Some("30"),
            jwt_refresh_ttl_days: Some("14"),
            bcrypt_cost: Some("13"),
            encryption_key: Some("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="),
            ..ApiShellConfigParts::default()
        })
        .expect("config should load");

        assert_eq!(config.auth.secret_key, "secret");
        assert_eq!(config.auth.jwt_algorithm, "HS256");
        assert_eq!(config.auth.access_ttl_minutes, 30);
        assert_eq!(config.auth.refresh_ttl_days, 14);
        assert_eq!(config.auth.bcrypt_cost, 13);
        assert_eq!(
            config.auth.encryption_key_b64.as_deref(),
            Some("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=")
        );
    }

    #[test]
    fn maps_provider_feature_flag_from_python_env_semantics() {
        let config = ApiShellConfig::from_config_parts(ApiShellConfigParts {
            openai_compat_litellm_enabled: Some("true"),
            ..ApiShellConfigParts::default()
        })
        .expect("config should load");

        assert!(config.provider.openai_compat_litellm_enabled);
    }

    #[test]
    fn maps_storage_cleanup_owner_flag_from_python_env_semantics() {
        let config = ApiShellConfig::from_config_parts(ApiShellConfigParts {
            storage_cleanup_owner_enabled: Some("true"),
            ..ApiShellConfigParts::default()
        })
        .expect("config should load");

        assert!(config.storage_cleanup_owner_enabled);
    }

    #[test]
    fn maps_restore_executor_flag_from_python_env_semantics() {
        let config = ApiShellConfig::from_config_parts(ApiShellConfigParts {
            rust_restore_executor_enabled: Some("true"),
            ..ApiShellConfigParts::default()
        })
        .expect("config should load");

        assert!(config.rust_restore_executor_enabled);
    }

    #[test]
    fn maps_provider_validation_public_https_only_flag_from_env_semantics() {
        let config = ApiShellConfig::from_config_parts(ApiShellConfigParts {
            provider_validation_public_https_only: Some("false"),
            ..ApiShellConfigParts::default()
        })
        .expect("config should load");

        assert!(!config.provider_validation_public_https_only);
    }

    #[test]
    fn rejects_invalid_provider_validation_public_https_only_flag_with_specific_error() {
        let error = ApiShellConfig::from_config_parts(ApiShellConfigParts {
            provider_validation_public_https_only: Some("sometimes"),
            ..ApiShellConfigParts::default()
        })
        .expect_err("invalid provider validation public-https-only flag should be rejected");

        assert_eq!(
            error.to_string(),
            "invalid configuration: PROVIDER_VALIDATION_PUBLIC_HTTPS_ONLY must be a boolean"
        );
    }

    #[test]
    fn maps_runtime_queue_names_from_env_semantics() {
        let config = ApiShellConfig::from_config_parts(ApiShellConfigParts {
            task_queue_name: Some("taskiq-custom"),
            memory_writeback_queue_name: Some("writeback-custom"),
            memory_rebuild_queue_name: Some("rebuild-custom"),
            export_queue_name: Some("export-custom"),
            backup_queue_name: Some("backup-custom"),
            restore_queue_name: Some("restore-custom"),
            moments_queue_name: Some("moments-custom"),
            moments_dead_letter_queue_name: Some("moments-dl-custom"),
            diary_queue_name: Some("diary-custom"),
            diary_dead_letter_queue_name: Some("diary-dl-custom"),
            error_log_cleanup_queue_name: Some("cleanup-custom"),
            error_log_cleanup_dead_letter_queue_name: Some("cleanup-dl-custom"),
            ..ApiShellConfigParts::default()
        })
        .expect("config should load");

        assert_eq!(config.task_queue_name, "taskiq-custom");
        assert_eq!(config.memory_writeback_queue_name, "writeback-custom");
        assert_eq!(config.memory_rebuild_queue_name, "rebuild-custom");
        assert_eq!(config.export_queue_name, "export-custom");
        assert_eq!(config.backup_queue_name, "backup-custom");
        assert_eq!(config.restore_queue_name, "restore-custom");
        assert_eq!(config.moments_queue_name, "moments-custom");
        assert_eq!(config.moments_dead_letter_queue_name, "moments-dl-custom");
        assert_eq!(config.diary_queue_name, "diary-custom");
        assert_eq!(config.diary_dead_letter_queue_name, "diary-dl-custom");
        assert_eq!(config.error_log_cleanup_queue_name, "cleanup-custom");
        assert_eq!(
            config.error_log_cleanup_dead_letter_queue_name,
            "cleanup-dl-custom"
        );
    }

    #[test]
    fn rejects_empty_or_noncanonical_runtime_queue_names() {
        let blank_error = ApiShellConfig::from_config_parts(ApiShellConfigParts {
            memory_rebuild_queue_name: Some("   "),
            ..ApiShellConfigParts::default()
        })
        .expect_err("blank runtime queue name should be rejected");
        assert_eq!(
            blank_error.to_string(),
            "invalid configuration: runtime queue name must not be empty"
        );

        let noncanonical_error = ApiShellConfig::from_config_parts(ApiShellConfigParts {
            moments_queue_name: Some(" moments-custom "),
            ..ApiShellConfigParts::default()
        })
        .expect_err("runtime queue name with surrounding whitespace should be rejected");
        assert_eq!(
            noncanonical_error.to_string(),
            "invalid configuration: runtime queue name must not include surrounding whitespace"
        );
    }

    #[test]
    fn maps_full_runtime_config_from_env_semantics() {
        let _env_lock = ENV_LOCK.lock().expect("env lock should not be poisoned");
        let _guard = with_test_env(&[
            ("RUST_RUNTIME_MODE", "candidate_write"),
            (
                "BLACKBOX_INTERNAL_SERVICE_TOKEN",
                "test-only-internal-service-token-1234567890",
            ),
            ("RUST_API_BIND_ADDR", "0.0.0.0:9000"),
            (
                "DATABASE_URL",
                "postgresql+asyncpg://user:pass@postgres:5432/app",
            ),
            ("REDIS_URL", "redis://redis:6379/4"),
            ("STORAGE_PATH", "/app/backend/storage"),
            (
                "CORS_ORIGINS",
                r#"["https://app.example.test","https://admin.example.test"]"#,
            ),
            ("MAX_UPLOAD_SIZE_MB", "75"),
            ("RUST_STORAGE_CLEANUP_OWNER_ENABLED", "true"),
            ("RUST_RESTORE_EXECUTOR_ENABLED", "true"),
            ("PROVIDER_VALIDATION_PUBLIC_HTTPS_ONLY", "false"),
            ("TASKIQ_QUEUE_NAME", "taskiq-custom"),
            ("RUST_MEMORY_WRITEBACK_QUEUE_NAME", "writeback-custom"),
            ("RUST_MEMORY_REBUILD_QUEUE_NAME", "rebuild-custom"),
            ("RUST_EXPORT_QUEUE_NAME", "export-custom"),
            ("RUST_BACKUP_QUEUE_NAME", "backup-custom"),
            ("RUST_RESTORE_QUEUE_NAME", "restore-custom"),
            ("RUST_MOMENTS_QUEUE_NAME", "moments-custom"),
            ("RUST_MOMENTS_DEAD_LETTER_QUEUE_NAME", "moments-dl-custom"),
            ("RUST_DIARY_QUEUE_NAME", "diary-custom"),
            ("RUST_DIARY_DEAD_LETTER_QUEUE_NAME", "diary-dl-custom"),
            ("RUST_ERROR_LOG_CLEANUP_QUEUE_NAME", "cleanup-custom"),
            (
                "RUST_ERROR_LOG_CLEANUP_DEAD_LETTER_QUEUE_NAME",
                "cleanup-dl-custom",
            ),
            ("SECRET_KEY", "secret"),
            ("JWT_ALGORITHM", "HS256"),
            ("JWT_ACCESS_TTL_MINUTES", "30"),
            ("JWT_REFRESH_TTL_DAYS", "14"),
            ("BCRYPT_COST", "13"),
            (
                "ENCRYPTION_KEY",
                "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
            ),
            ("OPENAI_COMPAT_LITELLM_ENABLED", "true"),
        ]);
        let config = ApiShellConfig::from_env().expect("config should load");

        assert_eq!(config.bind_addr, "0.0.0.0:9000");
        assert_eq!(config.ownership_mode, RuntimeOwnershipMode::CandidateWrite);
        assert_eq!(
            config.internal_service_token,
            "test-only-internal-service-token-1234567890"
        );
        assert_eq!(
            config.database_url,
            "postgres://user:pass@postgres:5432/app"
        );
        assert_eq!(config.redis_url, "redis://redis:6379/4");
        assert_eq!(config.storage_path, "/app/backend/storage");
        assert_eq!(
            config.cors_origins,
            vec![
                "https://app.example.test".to_string(),
                "https://admin.example.test".to_string()
            ]
        );
        assert_eq!(config.max_upload_size_mb, 75);
        assert!(config.storage_cleanup_owner_enabled);
        assert!(config.rust_restore_executor_enabled);
        assert!(!config.provider_validation_public_https_only);
        assert_eq!(config.task_queue_name, "taskiq-custom");
        assert_eq!(config.memory_writeback_queue_name, "writeback-custom");
        assert_eq!(config.memory_rebuild_queue_name, "rebuild-custom");
        assert_eq!(config.export_queue_name, "export-custom");
        assert_eq!(config.backup_queue_name, "backup-custom");
        assert_eq!(config.restore_queue_name, "restore-custom");
        assert_eq!(config.moments_queue_name, "moments-custom");
        assert_eq!(config.moments_dead_letter_queue_name, "moments-dl-custom");
        assert_eq!(config.diary_queue_name, "diary-custom");
        assert_eq!(config.diary_dead_letter_queue_name, "diary-dl-custom");
        assert_eq!(config.error_log_cleanup_queue_name, "cleanup-custom");
        assert_eq!(
            config.error_log_cleanup_dead_letter_queue_name,
            "cleanup-dl-custom"
        );
        assert_eq!(config.auth.secret_key, "secret");
        assert_eq!(config.auth.jwt_algorithm, "HS256");
        assert_eq!(config.auth.access_ttl_minutes, 30);
        assert_eq!(config.auth.refresh_ttl_days, 14);
        assert_eq!(config.auth.bcrypt_cost, 13);
        assert_eq!(
            config.auth.encryption_key_b64.as_deref(),
            Some("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=")
        );
        assert!(config.provider.openai_compat_litellm_enabled);
    }

    #[test]
    fn from_env_without_overrides_matches_default_shadow_config() {
        let _env_lock = ENV_LOCK.lock().expect("env lock should not be poisoned");
        let _guard = with_cleared_test_env(&[
            "RUST_API_BIND_ADDR",
            "RUST_RUNTIME_MODE",
            "BLACKBOX_INTERNAL_SERVICE_TOKEN",
            "DATABASE_URL",
            "REDIS_URL",
            "STORAGE_PATH",
            "CORS_ORIGINS",
            "MAX_UPLOAD_SIZE_MB",
            "RUST_STORAGE_CLEANUP_OWNER_ENABLED",
            "RUST_RESTORE_EXECUTOR_ENABLED",
            "PROVIDER_VALIDATION_PUBLIC_HTTPS_ONLY",
            "TASKIQ_QUEUE_NAME",
            "RUST_MEMORY_WRITEBACK_QUEUE_NAME",
            "RUST_MEMORY_REBUILD_QUEUE_NAME",
            "RUST_EXPORT_QUEUE_NAME",
            "RUST_BACKUP_QUEUE_NAME",
            "RUST_RESTORE_QUEUE_NAME",
            "RUST_MOMENTS_QUEUE_NAME",
            "RUST_MOMENTS_DEAD_LETTER_QUEUE_NAME",
            "RUST_DIARY_QUEUE_NAME",
            "RUST_DIARY_DEAD_LETTER_QUEUE_NAME",
            "RUST_ERROR_LOG_CLEANUP_QUEUE_NAME",
            "RUST_ERROR_LOG_CLEANUP_DEAD_LETTER_QUEUE_NAME",
            "SECRET_KEY",
            "JWT_ALGORITHM",
            "JWT_ACCESS_TTL_MINUTES",
            "JWT_REFRESH_TTL_DAYS",
            "BCRYPT_COST",
            "ENCRYPTION_KEY",
            "OPENAI_COMPAT_LITELLM_ENABLED",
        ]);

        let from_env = ApiShellConfig::from_env().expect("config should load");
        let from_parts = ApiShellConfig::from_parts(None, None).expect("config should load");

        assert_eq!(from_env, from_parts);
    }

    #[test]
    fn rejects_invalid_python_env_compatible_config_values() {
        assert!(
            ApiShellConfig::from_config_parts(ApiShellConfigParts {
                storage_path: Some("relative/storage"),
                ..ApiShellConfigParts::default()
            })
            .is_err()
        );
        assert!(
            ApiShellConfig::from_config_parts(ApiShellConfigParts {
                jwt_algorithm: Some("HS512"),
                ..ApiShellConfigParts::default()
            })
            .is_err()
        );
        assert!(
            ApiShellConfig::from_config_parts(ApiShellConfigParts {
                jwt_access_ttl_minutes: Some("0"),
                ..ApiShellConfigParts::default()
            })
            .is_err()
        );
        assert!(
            ApiShellConfig::from_config_parts(ApiShellConfigParts {
                encryption_key: Some("not-base64"),
                ..ApiShellConfigParts::default()
            })
            .is_err()
        );
        assert!(
            ApiShellConfig::from_config_parts(ApiShellConfigParts {
                openai_compat_litellm_enabled: Some("sometimes"),
                ..ApiShellConfigParts::default()
            })
            .is_err()
        );
        assert!(
            ApiShellConfig::from_config_parts(ApiShellConfigParts {
                provider_validation_public_https_only: Some("sometimes"),
                ..ApiShellConfigParts::default()
            })
            .is_err()
        );
        assert!(
            ApiShellConfig::from_config_parts(ApiShellConfigParts {
                cors_origins: Some("[]"),
                ..ApiShellConfigParts::default()
            })
            .is_err()
        );
        assert!(
            ApiShellConfig::from_config_parts(ApiShellConfigParts {
                max_upload_size_mb: Some("0"),
                ..ApiShellConfigParts::default()
            })
            .is_err()
        );
    }

    #[test]
    fn non_candidate_modes_accept_explicit_empty_internal_service_token() {
        for runtime_mode in ["disabled", "shadow", "read_only_parity"] {
            let config = ApiShellConfig::from_config_parts(ApiShellConfigParts {
                runtime_mode: Some(runtime_mode),
                internal_service_token: Some(""),
                ..ApiShellConfigParts::default()
            })
            .expect("non-candidate modes should allow an unset service token");

            assert!(config.internal_service_token.is_empty());
        }

        let whitespace = ApiShellConfig::from_config_parts(ApiShellConfigParts {
            runtime_mode: Some("shadow"),
            internal_service_token: Some(" "),
            ..ApiShellConfigParts::default()
        })
        .expect_err("whitespace-only tokens must remain invalid");
        assert_eq!(
            whitespace.to_string(),
            "invalid configuration: BLACKBOX_INTERNAL_SERVICE_TOKEN must not include surrounding whitespace"
        );
    }

    #[test]
    fn candidate_write_mode_requires_strong_internal_service_token() {
        let missing = ApiShellConfig::from_config_parts(ApiShellConfigParts {
            runtime_mode: Some("candidate_write"),
            ..ApiShellConfigParts::default()
        })
        .expect_err("candidate-write mode must require internal service auth");
        assert_eq!(
            missing.to_string(),
            "missing required setting: BLACKBOX_INTERNAL_SERVICE_TOKEN"
        );

        let blank = ApiShellConfig::from_config_parts(ApiShellConfigParts {
            runtime_mode: Some("candidate_write"),
            internal_service_token: Some(""),
            ..ApiShellConfigParts::default()
        })
        .expect_err("candidate-write mode must reject an empty service token");
        assert_eq!(
            blank.to_string(),
            "invalid configuration: BLACKBOX_INTERNAL_SERVICE_TOKEN must not be empty"
        );

        let short = ApiShellConfig::from_config_parts(ApiShellConfigParts {
            runtime_mode: Some("candidate_write"),
            internal_service_token: Some("too-short"),
            ..ApiShellConfigParts::default()
        })
        .expect_err("short internal service token must be rejected");
        assert_eq!(
            short.to_string(),
            "invalid configuration: BLACKBOX_INTERNAL_SERVICE_TOKEN must contain at least 32 characters"
        );
    }
}
