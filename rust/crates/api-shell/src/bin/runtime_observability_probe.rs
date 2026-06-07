use std::env;

use blackbox_api_shell::config::{
    DEFAULT_BCRYPT_COST, DEFAULT_CORS_ORIGINS, DEFAULT_JWT_ACCESS_TTL_MINUTES,
    DEFAULT_JWT_ALGORITHM, DEFAULT_JWT_REFRESH_TTL_DAYS, DEFAULT_MAX_UPLOAD_SIZE_MB,
    DEFAULT_OPENAI_COMPAT_LITELLM_ENABLED, DEFAULT_PROVIDER_VALIDATION_PUBLIC_HTTPS_ONLY,
    DEFAULT_RUST_RESTORE_EXECUTOR_ENABLED, DEFAULT_STORAGE_CLEANUP_OWNER_ENABLED,
    DEFAULT_STORAGE_PATH,
};
use blackbox_api_shell::{
    RuntimeAuthConfigSummary, RuntimeJobQueueMetricNames, RuntimeMetricsPayload,
    RuntimeProductionConfigSummary, RuntimeQueueConfigSummary, RuntimeStatePayload,
    default_runtime_job_queue_metric_names, runtime_job_queue_metrics_with_status,
    runtime_metrics_payload_with_job_queue_metrics, runtime_state_payload_with_config,
};
use blackbox_runtime_kernel::RuntimeMode;
use serde::Serialize;

type DynError = Box<dyn std::error::Error + Send + Sync + 'static>;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum OutputMode {
    Bundle,
    State,
    Metrics,
}

#[derive(Debug)]
struct ProbeOptions {
    mode: RuntimeMode,
    output_mode: OutputMode,
    database_configured: bool,
    redis_configured: bool,
    storage_path: String,
    cors_origins: Vec<String>,
    max_upload_size_mb: u32,
    storage_cleanup_owner_enabled: bool,
    rust_restore_executor_enabled: bool,
    auth_secret_configured: bool,
    encryption_key_configured: bool,
    jwt_algorithm: String,
    auth_access_ttl_minutes: i64,
    auth_refresh_ttl_days: i64,
    bcrypt_cost: u32,
    provider_validation_public_https_only: bool,
    openai_compat_litellm_enabled: bool,
    task_queue_name: String,
    memory_writeback_queue_name: String,
    memory_rebuild_queue_name: String,
    export_queue_name: String,
    backup_queue_name: String,
    restore_queue_name: String,
    moments_queue_name: String,
    moments_dead_letter_queue_name: String,
    diary_queue_name: String,
    diary_dead_letter_queue_name: String,
    error_log_cleanup_queue_name: String,
    error_log_cleanup_dead_letter_queue_name: String,
}

#[derive(Debug, Serialize)]
struct RuntimeObservabilityProbeBundle {
    state: RuntimeStatePayload,
    metrics: RuntimeMetricsPayload,
}

fn usage() -> &'static str {
    "usage:
  runtime_observability_probe [--mode <disabled|shadow|read_only_parity|candidate_write>] [--state-only|--metrics-only] [--database-configured|--no-database-configured] [--redis-configured|--no-redis-configured] [--storage-path <path>] [--cors-origin <origin>] [--max-upload-size-mb <n>] [--storage-cleanup-owner-enabled|--no-storage-cleanup-owner-enabled] [--rust-restore-executor-enabled|--no-rust-restore-executor-enabled] [--auth-secret-configured|--no-auth-secret-configured] [--encryption-key-configured|--no-encryption-key-configured] [--jwt-algorithm <name>] [--auth-access-ttl-minutes <n>] [--auth-refresh-ttl-days <n>] [--bcrypt-cost <n>] [--provider-validation-public-https-only|--no-provider-validation-public-https-only] [--openai-compat-litellm-enabled|--no-openai-compat-litellm-enabled] [--task-queue-name <name>] [--memory-writeback-queue-name <name>] [--memory-rebuild-queue-name <name>] [--export-queue-name <name>] [--backup-queue-name <name>] [--restore-queue-name <name>] [--moments-queue-name <name>] [--moments-dead-letter-queue-name <name>] [--diary-queue-name <name>] [--diary-dead-letter-queue-name <name>] [--error-log-cleanup-queue-name <name>] [--error-log-cleanup-dead-letter-queue-name <name>]"
}

fn parse_runtime_mode(raw: &str) -> Result<RuntimeMode, DynError> {
    match raw {
        "disabled" => Ok(RuntimeMode::Disabled),
        "shadow" => Ok(RuntimeMode::Shadow),
        "read_only_parity" => Ok(RuntimeMode::ReadOnlyParity),
        "candidate_write" => Ok(RuntimeMode::CandidateWrite),
        _ => Err(format!("invalid runtime mode: {raw}\n{}", usage()).into()),
    }
}

fn default_options() -> ProbeOptions {
    let default_job_queue_names = default_runtime_job_queue_metric_names();
    ProbeOptions {
        mode: RuntimeMode::Shadow,
        output_mode: OutputMode::Bundle,
        database_configured: false,
        redis_configured: false,
        storage_path: DEFAULT_STORAGE_PATH.to_string(),
        cors_origins: DEFAULT_CORS_ORIGINS
            .iter()
            .map(|origin| origin.to_string())
            .collect(),
        max_upload_size_mb: DEFAULT_MAX_UPLOAD_SIZE_MB,
        storage_cleanup_owner_enabled: DEFAULT_STORAGE_CLEANUP_OWNER_ENABLED,
        rust_restore_executor_enabled: DEFAULT_RUST_RESTORE_EXECUTOR_ENABLED,
        auth_secret_configured: false,
        encryption_key_configured: false,
        jwt_algorithm: DEFAULT_JWT_ALGORITHM.to_string(),
        auth_access_ttl_minutes: DEFAULT_JWT_ACCESS_TTL_MINUTES,
        auth_refresh_ttl_days: DEFAULT_JWT_REFRESH_TTL_DAYS,
        bcrypt_cost: DEFAULT_BCRYPT_COST,
        provider_validation_public_https_only: DEFAULT_PROVIDER_VALIDATION_PUBLIC_HTTPS_ONLY,
        openai_compat_litellm_enabled: DEFAULT_OPENAI_COMPAT_LITELLM_ENABLED,
        task_queue_name: default_job_queue_names.task_queue_name,
        memory_writeback_queue_name: default_job_queue_names.memory_writeback_queue_name,
        memory_rebuild_queue_name: default_job_queue_names.memory_rebuild_queue_name,
        export_queue_name: default_job_queue_names.export_queue_name,
        backup_queue_name: default_job_queue_names.backup_queue_name,
        restore_queue_name: default_job_queue_names.restore_queue_name,
        moments_queue_name: default_job_queue_names.moments_queue_name,
        moments_dead_letter_queue_name: default_job_queue_names.moments_dead_letter_queue_name,
        diary_queue_name: default_job_queue_names.diary_queue_name,
        diary_dead_letter_queue_name: default_job_queue_names.diary_dead_letter_queue_name,
        error_log_cleanup_queue_name: default_job_queue_names.error_log_cleanup_queue_name,
        error_log_cleanup_dead_letter_queue_name: default_job_queue_names
            .error_log_cleanup_dead_letter_queue_name,
    }
}

fn parse_args(args: &[String]) -> Result<ProbeOptions, DynError> {
    let mut options = default_options();
    let mut idx = 0;
    while idx < args.len() {
        match args[idx].as_str() {
            "--mode" => {
                let value = args
                    .get(idx + 1)
                    .ok_or_else(|| format!("missing value after --mode\n{}", usage()))?;
                options.mode = parse_runtime_mode(value)?;
                idx += 2;
            }
            "--state-only" => {
                options.output_mode = OutputMode::State;
                idx += 1;
            }
            "--metrics-only" => {
                options.output_mode = OutputMode::Metrics;
                idx += 1;
            }
            "--database-configured" => {
                options.database_configured = true;
                idx += 1;
            }
            "--no-database-configured" => {
                options.database_configured = false;
                idx += 1;
            }
            "--redis-configured" => {
                options.redis_configured = true;
                idx += 1;
            }
            "--no-redis-configured" => {
                options.redis_configured = false;
                idx += 1;
            }
            "--storage-path" => {
                let value = args
                    .get(idx + 1)
                    .ok_or_else(|| format!("missing value after --storage-path\n{}", usage()))?;
                options.storage_path = value.clone();
                idx += 2;
            }
            "--cors-origin" => {
                let value = args
                    .get(idx + 1)
                    .ok_or_else(|| format!("missing value after --cors-origin\n{}", usage()))?;
                options.cors_origins.push(value.clone());
                idx += 2;
            }
            "--max-upload-size-mb" => {
                let value = args.get(idx + 1).ok_or_else(|| {
                    format!("missing value after --max-upload-size-mb\n{}", usage())
                })?;
                options.max_upload_size_mb = value.parse::<u32>()?;
                idx += 2;
            }
            "--storage-cleanup-owner-enabled" => {
                options.storage_cleanup_owner_enabled = true;
                idx += 1;
            }
            "--no-storage-cleanup-owner-enabled" => {
                options.storage_cleanup_owner_enabled = false;
                idx += 1;
            }
            "--rust-restore-executor-enabled" => {
                options.rust_restore_executor_enabled = true;
                idx += 1;
            }
            "--no-rust-restore-executor-enabled" => {
                options.rust_restore_executor_enabled = false;
                idx += 1;
            }
            "--auth-secret-configured" => {
                options.auth_secret_configured = true;
                idx += 1;
            }
            "--no-auth-secret-configured" => {
                options.auth_secret_configured = false;
                idx += 1;
            }
            "--encryption-key-configured" => {
                options.encryption_key_configured = true;
                idx += 1;
            }
            "--no-encryption-key-configured" => {
                options.encryption_key_configured = false;
                idx += 1;
            }
            "--jwt-algorithm" => {
                let value = args
                    .get(idx + 1)
                    .ok_or_else(|| format!("missing value after --jwt-algorithm\n{}", usage()))?;
                options.jwt_algorithm = value.clone();
                idx += 2;
            }
            "--auth-access-ttl-minutes" => {
                let value = args.get(idx + 1).ok_or_else(|| {
                    format!("missing value after --auth-access-ttl-minutes\n{}", usage())
                })?;
                options.auth_access_ttl_minutes = value.parse::<i64>()?;
                idx += 2;
            }
            "--auth-refresh-ttl-days" => {
                let value = args.get(idx + 1).ok_or_else(|| {
                    format!("missing value after --auth-refresh-ttl-days\n{}", usage())
                })?;
                options.auth_refresh_ttl_days = value.parse::<i64>()?;
                idx += 2;
            }
            "--bcrypt-cost" => {
                let value = args
                    .get(idx + 1)
                    .ok_or_else(|| format!("missing value after --bcrypt-cost\n{}", usage()))?;
                options.bcrypt_cost = value.parse::<u32>()?;
                idx += 2;
            }
            "--provider-validation-public-https-only" => {
                options.provider_validation_public_https_only = true;
                idx += 1;
            }
            "--no-provider-validation-public-https-only" => {
                options.provider_validation_public_https_only = false;
                idx += 1;
            }
            "--openai-compat-litellm-enabled" => {
                options.openai_compat_litellm_enabled = true;
                idx += 1;
            }
            "--no-openai-compat-litellm-enabled" => {
                options.openai_compat_litellm_enabled = false;
                idx += 1;
            }
            "--task-queue-name" => {
                let value = args
                    .get(idx + 1)
                    .ok_or_else(|| format!("missing value after --task-queue-name\n{}", usage()))?;
                options.task_queue_name = value.clone();
                idx += 2;
            }
            "--memory-writeback-queue-name" => {
                let value = args.get(idx + 1).ok_or_else(|| {
                    format!(
                        "missing value after --memory-writeback-queue-name\n{}",
                        usage()
                    )
                })?;
                options.memory_writeback_queue_name = value.clone();
                idx += 2;
            }
            "--memory-rebuild-queue-name" => {
                let value = args.get(idx + 1).ok_or_else(|| {
                    format!(
                        "missing value after --memory-rebuild-queue-name\n{}",
                        usage()
                    )
                })?;
                options.memory_rebuild_queue_name = value.clone();
                idx += 2;
            }
            "--export-queue-name" => {
                let value = args.get(idx + 1).ok_or_else(|| {
                    format!("missing value after --export-queue-name\n{}", usage())
                })?;
                options.export_queue_name = value.clone();
                idx += 2;
            }
            "--backup-queue-name" => {
                let value = args.get(idx + 1).ok_or_else(|| {
                    format!("missing value after --backup-queue-name\n{}", usage())
                })?;
                options.backup_queue_name = value.clone();
                idx += 2;
            }
            "--restore-queue-name" => {
                let value = args.get(idx + 1).ok_or_else(|| {
                    format!("missing value after --restore-queue-name\n{}", usage())
                })?;
                options.restore_queue_name = value.clone();
                idx += 2;
            }
            "--moments-queue-name" => {
                let value = args.get(idx + 1).ok_or_else(|| {
                    format!("missing value after --moments-queue-name\n{}", usage())
                })?;
                options.moments_queue_name = value.clone();
                idx += 2;
            }
            "--moments-dead-letter-queue-name" => {
                let value = args.get(idx + 1).ok_or_else(|| {
                    format!(
                        "missing value after --moments-dead-letter-queue-name\n{}",
                        usage()
                    )
                })?;
                options.moments_dead_letter_queue_name = value.clone();
                idx += 2;
            }
            "--diary-queue-name" => {
                let value = args.get(idx + 1).ok_or_else(|| {
                    format!("missing value after --diary-queue-name\n{}", usage())
                })?;
                options.diary_queue_name = value.clone();
                idx += 2;
            }
            "--diary-dead-letter-queue-name" => {
                let value = args.get(idx + 1).ok_or_else(|| {
                    format!(
                        "missing value after --diary-dead-letter-queue-name\n{}",
                        usage()
                    )
                })?;
                options.diary_dead_letter_queue_name = value.clone();
                idx += 2;
            }
            "--error-log-cleanup-queue-name" => {
                let value = args.get(idx + 1).ok_or_else(|| {
                    format!(
                        "missing value after --error-log-cleanup-queue-name\n{}",
                        usage()
                    )
                })?;
                options.error_log_cleanup_queue_name = value.clone();
                idx += 2;
            }
            "--error-log-cleanup-dead-letter-queue-name" => {
                let value = args.get(idx + 1).ok_or_else(|| {
                    format!(
                        "missing value after --error-log-cleanup-dead-letter-queue-name\n{}",
                        usage()
                    )
                })?;
                options.error_log_cleanup_dead_letter_queue_name = value.clone();
                idx += 2;
            }
            "-h" | "--help" => {
                return Err(usage().into());
            }
            other => {
                return Err(format!("unexpected argument: {other}\n{}", usage()).into());
            }
        }
    }

    if options.cors_origins.is_empty() {
        options
            .cors_origins
            .push(DEFAULT_CORS_ORIGINS[0].to_string());
    }

    Ok(options)
}

fn materialize_runtime_job_queue_metric_names(
    options: &ProbeOptions,
) -> RuntimeJobQueueMetricNames {
    RuntimeJobQueueMetricNames {
        task_queue_name: options.task_queue_name.clone(),
        memory_writeback_queue_name: options.memory_writeback_queue_name.clone(),
        memory_rebuild_queue_name: options.memory_rebuild_queue_name.clone(),
        export_queue_name: options.export_queue_name.clone(),
        backup_queue_name: options.backup_queue_name.clone(),
        restore_queue_name: options.restore_queue_name.clone(),
        moments_queue_name: options.moments_queue_name.clone(),
        moments_dead_letter_queue_name: options.moments_dead_letter_queue_name.clone(),
        diary_queue_name: options.diary_queue_name.clone(),
        diary_dead_letter_queue_name: options.diary_dead_letter_queue_name.clone(),
        error_log_cleanup_queue_name: options.error_log_cleanup_queue_name.clone(),
        error_log_cleanup_dead_letter_queue_name: options
            .error_log_cleanup_dead_letter_queue_name
            .clone(),
    }
}

fn materialize_runtime_production_config_summary(
    options: &ProbeOptions,
) -> RuntimeProductionConfigSummary {
    RuntimeProductionConfigSummary {
        database_configured: options.database_configured,
        redis_configured: options.redis_configured,
        storage_path: options.storage_path.clone(),
        cors_origins: options.cors_origins.clone(),
        max_upload_size_mb: options.max_upload_size_mb,
        storage_cleanup_owner_enabled: options.storage_cleanup_owner_enabled,
        rust_restore_executor_enabled: options.rust_restore_executor_enabled,
        auth_secret_configured: options.auth_secret_configured,
        encryption_key_configured: options.encryption_key_configured,
        auth_config: RuntimeAuthConfigSummary {
            jwt_algorithm: options.jwt_algorithm.clone(),
            access_ttl_minutes: options.auth_access_ttl_minutes,
            refresh_ttl_days: options.auth_refresh_ttl_days,
            bcrypt_cost: options.bcrypt_cost,
        },
        provider_validation_public_https_only: options.provider_validation_public_https_only,
        openai_compat_litellm_enabled: options.openai_compat_litellm_enabled,
        runtime_queue_names: RuntimeQueueConfigSummary::from(
            materialize_runtime_job_queue_metric_names(options),
        ),
    }
}

fn materialize_bundle(options: &ProbeOptions) -> RuntimeObservabilityProbeBundle {
    let state = runtime_state_payload_with_config(
        options.mode,
        materialize_runtime_production_config_summary(options),
    );
    let metrics = runtime_metrics_payload_with_job_queue_metrics(
        options.mode,
        runtime_job_queue_metrics_with_status(
            materialize_runtime_job_queue_metric_names(options),
            "redis_not_configured",
            Some("redis client is not configured for this metrics payload".to_string()),
        ),
    );
    RuntimeObservabilityProbeBundle { state, metrics }
}

fn materialize_output(options: &ProbeOptions) -> serde_json::Value {
    match options.output_mode {
        OutputMode::Bundle => serde_json::to_value(materialize_bundle(options))
            .expect("bundle output should serialize"),
        OutputMode::State => serde_json::to_value(materialize_bundle(options).state)
            .expect("state output should serialize"),
        OutputMode::Metrics => serde_json::to_value(materialize_bundle(options).metrics)
            .expect("metrics output should serialize"),
    }
}

fn main() -> Result<(), DynError> {
    let options = parse_args(&env::args().skip(1).collect::<Vec<_>>())?;
    println!(
        "{}",
        serde_json::to_string_pretty(&materialize_output(&options))?
    );
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::{OutputMode, materialize_bundle, materialize_output, parse_args};
    use blackbox_api_shell::RuntimeObservabilityDimensions;
    use blackbox_api_shell::config::{
        DEFAULT_CORS_ORIGINS, DEFAULT_PROVIDER_VALIDATION_PUBLIC_HTTPS_ONLY, DEFAULT_STORAGE_PATH,
    };
    use blackbox_api_shell::default_runtime_job_queue_metric_names;
    use blackbox_api_shell::observability::{
        RUNTIME_JOB_OWNER_MODE, RUNTIME_PYTHON_FALLBACK_USAGE, RUNTIME_ROLLBACK_MODE,
        RUNTIME_ROUTE_OWNER_MODE, RUNTIME_SCHEDULER_OWNER_MODE, RUNTIME_STORAGE_OWNER_MODE,
        RUNTIME_UNEXPECTED_PYTHON_FALLBACK_USAGE_STOP_LINE,
    };

    fn to_args(values: &[&str]) -> Vec<String> {
        values.iter().map(|value| (*value).to_string()).collect()
    }

    #[test]
    fn bundle_output_materializes_default_state_and_metrics() {
        let options = parse_args(&[]).expect("defaults should parse");
        let bundle = materialize_bundle(&options);

        assert_eq!(bundle.state.runtime_mode, "shadow");
        assert_eq!(bundle.state.write_owner, "python");
        assert_eq!(bundle.state.owner_modes.route_owner_mode, "shadow");
        assert_eq!(bundle.state.owner_modes.job_owner_mode, "python");
        assert_eq!(
            bundle.state.owner_modes.scheduler_owner_mode,
            "python_current_with_rust_observation_targets"
        );
        assert_eq!(bundle.state.owner_modes.storage_owner_mode, "mixed");
        assert_eq!(
            bundle.state.owner_modes.rollback_mode,
            "python_rollback_available"
        );
        assert_eq!(bundle.state.owner_modes.python_fallback_usage, "present");
        assert!(!bundle.state.production_config.rust_restore_executor_enabled);
        assert_eq!(
            bundle.state.production_config.auth_config.jwt_algorithm,
            "HS256"
        );
        assert_eq!(
            bundle
                .state
                .production_config
                .auth_config
                .access_ttl_minutes,
            15
        );
        assert_eq!(
            bundle.state.production_config.auth_config.refresh_ttl_days,
            7
        );
        assert_eq!(bundle.state.production_config.auth_config.bcrypt_cost, 12);
        assert_eq!(
            bundle
                .state
                .production_config
                .provider_validation_public_https_only,
            DEFAULT_PROVIDER_VALIDATION_PUBLIC_HTTPS_ONLY
        );
        assert_eq!(
            bundle.state.production_config.storage_path,
            DEFAULT_STORAGE_PATH
        );
        assert_eq!(
            bundle.state.production_config.cors_origins,
            DEFAULT_CORS_ORIGINS
                .iter()
                .map(|origin| origin.to_string())
                .collect::<Vec<_>>()
        );
        assert_eq!(
            bundle.state.observability_dimensions,
            RuntimeObservabilityDimensions {
                route_owner_mode: RUNTIME_ROUTE_OWNER_MODE,
                job_owner_mode: RUNTIME_JOB_OWNER_MODE,
                scheduler_owner_mode: RUNTIME_SCHEDULER_OWNER_MODE,
                storage_owner_mode: RUNTIME_STORAGE_OWNER_MODE,
                rollback_mode: RUNTIME_ROLLBACK_MODE,
                python_fallback_usage: RUNTIME_PYTHON_FALLBACK_USAGE,
            }
        );
        assert_eq!(bundle.state.python_fallback_usage_routes.len(), 19);
        assert_eq!(bundle.state.python_fallback_usage_route_count, 19);
        assert_eq!(bundle.state.expected_python_fallback_usage_routes.len(), 19);
        assert_eq!(bundle.state.expected_python_fallback_usage_route_count, 19);
        assert_eq!(
            bundle.state.unexpected_python_fallback_usage_routes.len(),
            0
        );
        assert_eq!(bundle.state.unexpected_python_fallback_usage_route_count, 0);
        assert_eq!(
            bundle.state.unexpected_python_fallback_usage_status,
            "none_declared_by_route_contracts"
        );
        assert_eq!(
            bundle.state.unexpected_python_fallback_usage_stop_line,
            RUNTIME_UNEXPECTED_PYTHON_FALLBACK_USAGE_STOP_LINE
        );
        assert!(
            bundle
                .state
                .python_fallback_usage_routes
                .contains(&"/api/v1/media".to_string())
        );
        assert_eq!(bundle.metrics.runtime_mode, "shadow");
        assert_eq!(bundle.metrics.owner_modes.route_owner_mode, "shadow");
        assert_eq!(bundle.metrics.owner_modes.job_owner_mode, "python");
        assert_eq!(
            bundle.metrics.owner_modes.scheduler_owner_mode,
            "python_current_with_rust_observation_targets"
        );
        assert_eq!(bundle.metrics.owner_modes.storage_owner_mode, "mixed");
        assert_eq!(
            bundle.metrics.owner_modes.rollback_mode,
            "python_rollback_available"
        );
        assert_eq!(bundle.metrics.owner_modes.python_fallback_usage, "present");
        let default_job_queue_names = default_runtime_job_queue_metric_names();
        assert_eq!(
            bundle
                .metrics
                .job_queue_metrics
                .queues
                .iter()
                .find(|queue| queue.domain == "memory_writeback_execute")
                .expect("memory_writeback_execute queue should exist")
                .queue_name,
            default_job_queue_names.memory_writeback_queue_name
        );
        assert_eq!(
            bundle.metrics.observability_dimensions,
            RuntimeObservabilityDimensions {
                route_owner_mode: RUNTIME_ROUTE_OWNER_MODE,
                job_owner_mode: RUNTIME_JOB_OWNER_MODE,
                scheduler_owner_mode: RUNTIME_SCHEDULER_OWNER_MODE,
                storage_owner_mode: RUNTIME_STORAGE_OWNER_MODE,
                rollback_mode: RUNTIME_ROLLBACK_MODE,
                python_fallback_usage: RUNTIME_PYTHON_FALLBACK_USAGE,
            }
        );
        assert_eq!(
            bundle
                .metrics
                .observability_dimensions
                .python_fallback_usage,
            "write_owner_and_rollback_target"
        );
        assert_eq!(
            bundle.metrics.expected_python_fallback_usage_route_count,
            19
        );
        assert_eq!(
            bundle.metrics.unexpected_python_fallback_usage_route_count,
            0
        );
        assert_eq!(
            bundle.metrics.unexpected_python_fallback_usage_status,
            "none_declared_by_route_contracts"
        );
        assert_eq!(
            bundle.metrics.unexpected_python_fallback_usage_stop_line,
            RUNTIME_UNEXPECTED_PYTHON_FALLBACK_USAGE_STOP_LINE
        );
    }

    #[test]
    fn bundle_output_materializes_custom_state_and_metrics() {
        let options = parse_args(&to_args(&[
            "--mode",
            "candidate_write",
            "--database-configured",
            "--redis-configured",
            "--storage-path",
            "/var/lib/blackbox/storage",
            "--cors-origin",
            "https://app.example.test",
            "--cors-origin",
            "https://admin.example.test",
            "--max-upload-size-mb",
            "75",
            "--storage-cleanup-owner-enabled",
            "--rust-restore-executor-enabled",
            "--auth-secret-configured",
            "--encryption-key-configured",
            "--jwt-algorithm",
            "HS256",
            "--auth-access-ttl-minutes",
            "30",
            "--auth-refresh-ttl-days",
            "14",
            "--bcrypt-cost",
            "13",
            "--no-provider-validation-public-https-only",
            "--openai-compat-litellm-enabled",
        ]))
        .expect("custom args should parse");
        assert_eq!(options.output_mode, OutputMode::Bundle);
        let bundle = materialize_bundle(&options);

        assert_eq!(bundle.state.runtime_mode, "candidate_write");
        assert_eq!(bundle.state.write_owner, "hybrid");
        assert_eq!(bundle.state.owner_modes.route_owner_mode, "candidate_write");
        assert_eq!(bundle.state.owner_modes.job_owner_mode, "hybrid");
        assert_eq!(
            bundle.state.owner_modes.scheduler_owner_mode,
            "python_current_with_rust_observation_targets"
        );
        assert_eq!(bundle.state.owner_modes.storage_owner_mode, "mixed");
        assert_eq!(
            bundle.state.owner_modes.rollback_mode,
            "python_rollback_available"
        );
        assert_eq!(bundle.state.owner_modes.python_fallback_usage, "present");
        assert!(bundle.state.production_write_allowed);
        assert!(bundle.state.production_config.database_configured);
        assert!(bundle.state.production_config.redis_configured);
        assert_eq!(
            bundle.state.production_config.storage_path,
            "/var/lib/blackbox/storage"
        );
        assert_eq!(
            bundle.state.production_config.cors_origins,
            vec![
                DEFAULT_CORS_ORIGINS[0].to_string(),
                "https://app.example.test".to_string(),
                "https://admin.example.test".to_string()
            ]
        );
        assert_eq!(bundle.state.production_config.max_upload_size_mb, 75);
        assert!(bundle.state.production_config.storage_cleanup_owner_enabled);
        assert!(bundle.state.production_config.rust_restore_executor_enabled);
        assert!(bundle.state.production_config.auth_secret_configured);
        assert!(bundle.state.production_config.encryption_key_configured);
        assert_eq!(
            bundle.state.production_config.auth_config.jwt_algorithm,
            "HS256"
        );
        assert_eq!(
            bundle
                .state
                .production_config
                .auth_config
                .access_ttl_minutes,
            30
        );
        assert_eq!(
            bundle.state.production_config.auth_config.refresh_ttl_days,
            14
        );
        assert_eq!(bundle.state.production_config.auth_config.bcrypt_cost, 13);
        assert!(
            !bundle
                .state
                .production_config
                .provider_validation_public_https_only
        );
        assert!(bundle.state.production_config.openai_compat_litellm_enabled);
        assert_eq!(
            bundle.state.observability_dimensions,
            RuntimeObservabilityDimensions {
                route_owner_mode: RUNTIME_ROUTE_OWNER_MODE,
                job_owner_mode: RUNTIME_JOB_OWNER_MODE,
                scheduler_owner_mode: RUNTIME_SCHEDULER_OWNER_MODE,
                storage_owner_mode: RUNTIME_STORAGE_OWNER_MODE,
                rollback_mode: RUNTIME_ROLLBACK_MODE,
                python_fallback_usage: RUNTIME_PYTHON_FALLBACK_USAGE,
            }
        );
        assert_eq!(bundle.state.python_fallback_usage_routes.len(), 19);
        assert_eq!(bundle.state.python_fallback_usage_route_count, 19);
        assert_eq!(bundle.state.expected_python_fallback_usage_routes.len(), 19);
        assert_eq!(bundle.state.expected_python_fallback_usage_route_count, 19);
        assert_eq!(
            bundle.state.unexpected_python_fallback_usage_routes.len(),
            0
        );
        assert_eq!(bundle.state.unexpected_python_fallback_usage_route_count, 0);
        assert_eq!(
            bundle.state.unexpected_python_fallback_usage_status,
            "none_declared_by_route_contracts"
        );
        assert!(
            bundle
                .state
                .python_fallback_usage_routes
                .contains(&"/api/v1/media".to_string())
        );
        assert_eq!(bundle.metrics.runtime_mode, "candidate_write");
        assert_eq!(
            bundle.metrics.owner_modes.route_owner_mode,
            "candidate_write"
        );
        assert_eq!(bundle.metrics.owner_modes.job_owner_mode, "hybrid");
        assert_eq!(
            bundle.metrics.owner_modes.scheduler_owner_mode,
            "python_current_with_rust_observation_targets"
        );
        assert_eq!(bundle.metrics.owner_modes.storage_owner_mode, "mixed");
        assert_eq!(
            bundle.metrics.owner_modes.rollback_mode,
            "python_rollback_available"
        );
        assert_eq!(bundle.metrics.owner_modes.python_fallback_usage, "present");
        let default_job_queue_names = default_runtime_job_queue_metric_names();
        assert_eq!(
            bundle
                .metrics
                .job_queue_metrics
                .queues
                .iter()
                .find(|queue| queue.domain == "backup_artifact_execute")
                .expect("backup_artifact_execute queue should exist")
                .queue_name,
            default_job_queue_names.backup_queue_name
        );
        assert_eq!(
            bundle.metrics.observability_dimensions,
            RuntimeObservabilityDimensions {
                route_owner_mode: RUNTIME_ROUTE_OWNER_MODE,
                job_owner_mode: RUNTIME_JOB_OWNER_MODE,
                scheduler_owner_mode: RUNTIME_SCHEDULER_OWNER_MODE,
                storage_owner_mode: RUNTIME_STORAGE_OWNER_MODE,
                rollback_mode: RUNTIME_ROLLBACK_MODE,
                python_fallback_usage: RUNTIME_PYTHON_FALLBACK_USAGE,
            }
        );
        assert_eq!(bundle.metrics.python_fallback_usage_route_count, 19);
        assert_eq!(
            bundle.metrics.expected_python_fallback_usage_route_count,
            19
        );
        assert_eq!(
            bundle.metrics.unexpected_python_fallback_usage_route_count,
            0
        );
        assert_eq!(
            bundle.metrics.unexpected_python_fallback_usage_status,
            "none_declared_by_route_contracts"
        );
        assert!(bundle.metrics.ownership_surface_counts.rust > 0);
    }

    #[test]
    fn bundle_output_materializes_custom_job_queue_names() {
        let options = parse_args(&to_args(&[
            "--task-queue-name",
            "taskiq-custom",
            "--memory-writeback-queue-name",
            "writeback-custom",
            "--memory-rebuild-queue-name",
            "rebuild-custom",
            "--export-queue-name",
            "export-custom",
            "--backup-queue-name",
            "backup-custom",
            "--restore-queue-name",
            "restore-custom",
            "--moments-queue-name",
            "moments-custom",
            "--moments-dead-letter-queue-name",
            "moments-dl-custom",
            "--diary-queue-name",
            "diary-custom",
            "--diary-dead-letter-queue-name",
            "diary-dl-custom",
            "--error-log-cleanup-queue-name",
            "cleanup-custom",
            "--error-log-cleanup-dead-letter-queue-name",
            "cleanup-dl-custom",
        ]))
        .expect("custom args should parse");

        let bundle = materialize_bundle(&options);

        assert_eq!(
            bundle
                .state
                .production_config
                .runtime_queue_names
                .task_queue_name,
            "taskiq-custom"
        );
        assert_eq!(
            bundle
                .state
                .production_config
                .runtime_queue_names
                .memory_writeback_queue_name,
            "writeback-custom"
        );
        assert_eq!(
            bundle
                .state
                .production_config
                .runtime_queue_names
                .moments_dead_letter_queue_name,
            "moments-dl-custom"
        );
        assert_eq!(
            bundle
                .state
                .production_config
                .runtime_queue_names
                .error_log_cleanup_dead_letter_queue_name,
            "cleanup-dl-custom"
        );

        let lookup = |domain: &str| {
            bundle
                .metrics
                .job_queue_metrics
                .queues
                .iter()
                .find(|queue| queue.domain == domain)
                .expect("queue contract should exist")
        };

        assert_eq!(
            lookup("memory_writeback_execute").queue_name.as_str(),
            "writeback-custom"
        );
        assert_eq!(
            lookup("memory_rebuild_vectors").queue_name.as_str(),
            "rebuild-custom"
        );
        assert_eq!(
            lookup("export_artifact_execute").queue_name.as_str(),
            "export-custom"
        );
        assert_eq!(
            lookup("backup_artifact_execute").queue_name.as_str(),
            "backup-custom"
        );
        assert_eq!(
            lookup("restore_artifact_execute").queue_name.as_str(),
            "restore-custom"
        );
        let moments = lookup("moments_publish_ai_reply");
        assert_eq!(moments.queue_name.as_str(), "moments-custom");
        assert_eq!(
            moments.processing_queue_name.as_deref(),
            Some("moments-custom-processing")
        );
        assert_eq!(
            moments.processing_deadline_set_name.as_deref(),
            Some("moments-custom-processing-deadline")
        );
        assert_eq!(
            moments.dead_letter_queue_name.as_deref(),
            Some("moments-dl-custom")
        );
        assert!(
            moments
                .retry_policy
                .contains("claim-cycle observation only")
        );
        let diary = lookup("diary_generation");
        assert_eq!(diary.queue_name.as_str(), "diary-custom");
        assert_eq!(
            diary.processing_queue_name.as_deref(),
            Some("diary-custom-processing")
        );
        assert_eq!(
            diary.processing_deadline_set_name.as_deref(),
            Some("diary-custom-processing-deadline")
        );
        assert_eq!(
            diary.dead_letter_queue_name.as_deref(),
            Some("diary-dl-custom")
        );
        assert!(diary.retry_policy.contains("claim-cycle observation only"));
        assert_eq!(
            lookup("maintenance_error_log_cleanup").queue_name.as_str(),
            "cleanup-custom"
        );
        assert_eq!(
            lookup("python_taskiq_shared").queue_name.as_str(),
            "taskiq-custom"
        );
    }

    #[test]
    fn state_only_output_materializes_state_shape() {
        let options = parse_args(&to_args(&["--state-only"])).expect("state-only should parse");
        let output = materialize_output(&options);

        assert_eq!(output["runtime_mode"], "shadow");
        assert_eq!(output["write_owner"], "python");
        assert!(output.get("production_config").is_some());
        assert_eq!(
            output["observability_dimensions"],
            serde_json::json!({
                "route_owner_mode": "runtime_mode",
                "job_owner_mode": "ownership_surfaces.owner",
                "scheduler_owner_mode": "ownership_surfaces.scheduler_owner",
                "storage_owner_mode": "route_family_readiness.storage_owner",
                "rollback_mode": "route_family_readiness.rollback_target",
                "python_fallback_usage": "write_owner_and_rollback_target",
            })
        );
        assert_eq!(
            output["python_fallback_usage_routes"]
                .as_array()
                .expect("python_fallback_usage_routes array")
                .len(),
            19
        );
        assert_eq!(output["python_fallback_usage_route_count"], 19);
        assert_eq!(output["expected_python_fallback_usage_route_count"], 19);
        assert_eq!(output["unexpected_python_fallback_usage_route_count"], 0);
        assert_eq!(
            output["unexpected_python_fallback_usage_status"],
            "none_declared_by_route_contracts"
        );
        assert_eq!(
            output["unexpected_python_fallback_usage_stop_line"],
            RUNTIME_UNEXPECTED_PYTHON_FALLBACK_USAGE_STOP_LINE
        );
        assert!(output.get("metrics").is_none());
    }

    #[test]
    fn metrics_only_output_materializes_metrics_shape() {
        let options = parse_args(&to_args(&["--metrics-only"])).expect("metrics-only should parse");
        let output = materialize_output(&options);

        assert_eq!(output["runtime_mode"], "shadow");
        assert_eq!(output["write_owner"], "python");
        assert!(output.get("route_family_counts").is_some());
        assert!(output.get("ownership_surface_counts").is_some());
        assert_eq!(
            output["observability_dimensions"],
            serde_json::json!({
                "route_owner_mode": "runtime_mode",
                "job_owner_mode": "ownership_surfaces.owner",
                "scheduler_owner_mode": "ownership_surfaces.scheduler_owner",
                "storage_owner_mode": "route_family_readiness.storage_owner",
                "rollback_mode": "route_family_readiness.rollback_target",
                "python_fallback_usage": "write_owner_and_rollback_target",
            })
        );
        assert_eq!(output["python_fallback_usage_route_count"], 19);
        assert_eq!(output["expected_python_fallback_usage_route_count"], 19);
        assert_eq!(output["unexpected_python_fallback_usage_route_count"], 0);
        assert_eq!(
            output["unexpected_python_fallback_usage_status"],
            "none_declared_by_route_contracts"
        );
        assert_eq!(
            output["unexpected_python_fallback_usage_stop_line"],
            RUNTIME_UNEXPECTED_PYTHON_FALLBACK_USAGE_STOP_LINE
        );
        assert!(output.get("job_queue_metrics").is_some());
        assert!(output.get("scheduler_metrics").is_some());
        assert!(output.get("python_runtime_gates").is_some());
        assert!(output.get("production_config").is_none());
    }
}
