use std::sync::Arc;

use axum::{
    Json, Router,
    http::{HeaderName, HeaderValue, Method, header},
    routing::get,
};
use serde::Serialize;
use tower_http::cors::{AllowOrigin, CorsLayer};

use crate::async_job_backup_job_status_lookup::{
    AsyncJobBackupStatusLookupError, AsyncJobBackupStatusLookupPort,
    build_async_job_backup_status_lookup_service,
};
use crate::async_job_export_history_lookup::{
    AsyncJobExportHistoryLookupPort, ExportHistoryLookupError,
    build_async_job_export_history_lookup_service,
};
use crate::backend_runtime::{
    BackendRuntimeConfig, BackendRuntimeError, BackendRuntimePort,
    build_live_backend_runtime_service,
};
use crate::backup_list_lookup::{BackupListLookupPort, build_backup_list_lookup_service};

#[derive(Clone)]
pub struct AppState {
    pub backend_runtime: Option<Arc<dyn BackendRuntimePort>>,
    pub hindsight: Arc<dyn crate::hindsight::HindsightPort>,
    pub hindsight_deployment_config: crate::hindsight::HindsightDeploymentConfig,
    pub backup_job_status_lookup: Option<Arc<dyn AsyncJobBackupStatusLookupPort>>,
    pub export_history_lookup: Option<Arc<dyn AsyncJobExportHistoryLookupPort>>,
    pub backup_list_lookup: Option<Arc<dyn BackupListLookupPort>>,
    pub storage_path: String,
    pub cors_origins: Vec<String>,
    pub max_upload_size_mb: u32,
    pub provider_validation_public_https_only: bool,
    pub openai_compat_litellm_enabled: bool,
    pub error_log_cleanup_queue_name: String,
    pub moments_queue_name: String,
    pub diary_queue_name: String,
    pub db_pool: Option<sqlx::PgPool>,
    pub redis_client: Option<redis::Client>,
    pub auth_settings: Option<blackbox_auth::AuthTokenSettings>,
    pub bcrypt_cost: u32,
    pub encryption_key_b64: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct HealthPayload {
    pub status: &'static str,
}

pub fn health_payload() -> HealthPayload {
    HealthPayload { status: "ok" }
}

pub fn build_production_router(state: AppState) -> Router {
    let origins = state
        .cors_origins
        .iter()
        .filter_map(|origin| origin.parse::<HeaderValue>().ok())
        .collect::<Vec<_>>();
    let cors = CorsLayer::new()
        .allow_origin(AllowOrigin::list(origins))
        .allow_methods([
            Method::GET,
            Method::POST,
            Method::PUT,
            Method::PATCH,
            Method::DELETE,
            Method::OPTIONS,
        ])
        .allow_headers([
            header::CONTENT_TYPE,
            header::AUTHORIZATION,
            HeaderName::from_static("idempotency-key"),
        ])
        .allow_credentials(true);

    let public_api =
        crate::public_api::build_public_api_router().layer(axum::middleware::from_fn_with_state(
            state.clone(),
            crate::public_api::error_reports::capture_backend_server_errors,
        ));

    Router::new()
        .merge(public_api)
        .route("/health", get(|| async move { Json(health_payload()) }))
        .route("/healthz", get(|| async move { Json(health_payload()) }))
        .with_state(state)
        .layer(cors)
}

fn build_optional_redis_client(
    redis_url: &str,
) -> Result<Option<redis::Client>, BackendRuntimeError> {
    let redis_url = redis_url.trim();
    if redis_url.is_empty() {
        return Ok(None);
    }
    redis::Client::open(redis_url)
        .map(Some)
        .map_err(BackendRuntimeError::Redis)
}

pub fn build_app_state_from_config(
    config: &BackendRuntimeConfig,
) -> Result<AppState, BackendRuntimeError> {
    let backend_runtime =
        Arc::new(build_live_backend_runtime_service(config)?) as Arc<dyn BackendRuntimePort>;
    let backup_job_status_lookup =
        build_async_job_backup_status_lookup_service(&config.database_url, &config.storage_path)
            .map_err(|error| match error {
                AsyncJobBackupStatusLookupError::Database(source) => {
                    BackendRuntimeError::Database(source)
                }
                AsyncJobBackupStatusLookupError::NotFound => BackendRuntimeError::NotFound(
                    "backup job status lookup service missing".to_string(),
                ),
            })?;
    let export_history_lookup =
        build_async_job_export_history_lookup_service(&config.database_url, &config.storage_path)
            .map_err(|error| match error {
            ExportHistoryLookupError::Database(source) => BackendRuntimeError::Database(source),
        })?;
    let db_pool = sqlx::postgres::PgPoolOptions::new()
        .max_connections(10)
        .connect_lazy(&config.database_url)
        .map_err(BackendRuntimeError::Database)?;
    let auth_settings = blackbox_auth::AuthTokenSettings::hs256(
        config.auth_secret_key.clone(),
        config.auth_access_ttl_minutes,
        config.auth_refresh_ttl_days,
    );

    Ok(AppState {
        backend_runtime: Some(backend_runtime),
        hindsight: crate::hindsight::build_hindsight_client_from_env()
            .map_err(|error| BackendRuntimeError::InvalidInput(error.to_string()))?,
        hindsight_deployment_config: crate::hindsight::HindsightDeploymentConfig::from_env()
            .map_err(|error| BackendRuntimeError::InvalidInput(error.to_string()))?,
        backup_job_status_lookup: Some(backup_job_status_lookup),
        export_history_lookup: Some(export_history_lookup),
        backup_list_lookup: Some(build_backup_list_lookup_service(&config.storage_path)),
        storage_path: config.storage_path.clone(),
        cors_origins: config.cors_origins.clone(),
        max_upload_size_mb: config.max_upload_size_mb,
        provider_validation_public_https_only: config.provider_validation_public_https_only,
        openai_compat_litellm_enabled: config.openai_compat_litellm_enabled,
        error_log_cleanup_queue_name: config.error_log_cleanup_queue_name.clone(),
        moments_queue_name: config.moments_queue_name.clone(),
        diary_queue_name: config.diary_queue_name.clone(),
        db_pool: Some(db_pool),
        redis_client: build_optional_redis_client(&config.redis_url)?,
        auth_settings: Some(auth_settings),
        bcrypt_cost: config.bcrypt_cost,
        encryption_key_b64: (!config.encryption_key_b64.trim().is_empty())
            .then(|| config.encryption_key_b64.clone()),
    })
}

#[cfg(test)]
impl AppState {
    pub fn test_stub() -> Self {
        Self {
            backend_runtime: None,
            hindsight: crate::hindsight::build_hindsight_client_from_env()
                .expect("default Hindsight client should build"),
            hindsight_deployment_config: crate::hindsight::HindsightDeploymentConfig::default(),
            backup_job_status_lookup: None,
            export_history_lookup: None,
            backup_list_lookup: None,
            storage_path: "./storage".to_string(),
            cors_origins: vec!["http://127.0.0.1:3000".to_string()],
            max_upload_size_mb: 10,
            provider_validation_public_https_only: true,
            openai_compat_litellm_enabled: true,
            error_log_cleanup_queue_name: "blackbox:error-log-cleanup".to_string(),
            moments_queue_name: crate::config::DEFAULT_MOMENTS_QUEUE_NAME.to_string(),
            diary_queue_name: crate::config::DEFAULT_DIARY_QUEUE_NAME.to_string(),
            db_pool: None,
            redis_client: None,
            auth_settings: None,
            bcrypt_cost: crate::config::DEFAULT_BCRYPT_COST,
            encryption_key_b64: None,
        }
    }
}
