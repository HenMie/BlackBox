use std::env;

use blackbox_api_shell::{
    RuntimeMetricsPayload, RuntimeProductionConfigSummary, RuntimeStatePayload,
    runtime_metrics_payload, runtime_state_payload_with_config,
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
    auth_secret_configured: bool,
    encryption_key_configured: bool,
    provider_validation_public_https_only: bool,
    openai_compat_litellm_enabled: bool,
}

#[derive(Debug, Serialize)]
struct RuntimeObservabilityProbeBundle {
    state: RuntimeStatePayload,
    metrics: RuntimeMetricsPayload,
}

fn usage() -> &'static str {
    "usage:
  runtime_observability_probe [--mode <disabled|shadow|read_only_parity|candidate_write>] [--state-only|--metrics-only] [--database-configured|--no-database-configured] [--redis-configured|--no-redis-configured] [--storage-path <path>] [--cors-origin <origin>] [--max-upload-size-mb <n>] [--storage-cleanup-owner-enabled|--no-storage-cleanup-owner-enabled] [--auth-secret-configured|--no-auth-secret-configured] [--encryption-key-configured|--no-encryption-key-configured] [--provider-validation-public-https-only|--no-provider-validation-public-https-only] [--openai-compat-litellm-enabled|--no-openai-compat-litellm-enabled]"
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
    ProbeOptions {
        mode: RuntimeMode::Shadow,
        output_mode: OutputMode::Bundle,
        database_configured: false,
        redis_configured: false,
        storage_path: "/app/storage".to_string(),
        cors_origins: vec!["http://localhost:3000".to_string()],
        max_upload_size_mb: 50,
        storage_cleanup_owner_enabled: false,
        auth_secret_configured: false,
        encryption_key_configured: false,
        provider_validation_public_https_only: true,
        openai_compat_litellm_enabled: false,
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
            .push("http://localhost:3000".to_string());
    }

    Ok(options)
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
        auth_secret_configured: options.auth_secret_configured,
        encryption_key_configured: options.encryption_key_configured,
        provider_validation_public_https_only: options.provider_validation_public_https_only,
        openai_compat_litellm_enabled: options.openai_compat_litellm_enabled,
    }
}

fn materialize_bundle(options: &ProbeOptions) -> RuntimeObservabilityProbeBundle {
    let state = runtime_state_payload_with_config(
        options.mode,
        materialize_runtime_production_config_summary(options),
    );
    let metrics = runtime_metrics_payload(options.mode);
    RuntimeObservabilityProbeBundle { state, metrics }
}

fn main() -> Result<(), DynError> {
    let options = parse_args(&env::args().skip(1).collect::<Vec<_>>())?;
    let output = match options.output_mode {
        OutputMode::Bundle => serde_json::to_value(materialize_bundle(&options))?,
        OutputMode::State => serde_json::to_value(materialize_bundle(&options).state)?,
        OutputMode::Metrics => serde_json::to_value(materialize_bundle(&options).metrics)?,
    };

    println!("{}", serde_json::to_string_pretty(&output)?);
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::{OutputMode, materialize_bundle, parse_args};

    fn to_args(values: &[&str]) -> Vec<String> {
        values.iter().map(|value| (*value).to_string()).collect()
    }

    #[test]
    fn bundle_output_materializes_default_state_and_metrics() {
        let options = parse_args(&[]).expect("defaults should parse");
        let bundle = materialize_bundle(&options);

        assert_eq!(bundle.state.runtime_mode, "shadow");
        assert_eq!(bundle.state.write_owner, "python");
        assert!(
            bundle
                .state
                .production_config
                .provider_validation_public_https_only
        );
        assert_eq!(bundle.state.production_config.storage_path, "/app/storage");
        assert_eq!(
            bundle.state.production_config.cors_origins,
            vec!["http://localhost:3000"]
        );
        assert_eq!(bundle.metrics.runtime_mode, "shadow");
        assert_eq!(
            bundle
                .metrics
                .observability_dimensions
                .python_fallback_usage,
            "write_owner_and_rollback_target"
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
            "--auth-secret-configured",
            "--encryption-key-configured",
            "--no-provider-validation-public-https-only",
            "--openai-compat-litellm-enabled",
        ]))
        .expect("custom args should parse");
        assert_eq!(options.output_mode, OutputMode::Bundle);
        let bundle = materialize_bundle(&options);

        assert_eq!(bundle.state.runtime_mode, "candidate_write");
        assert_eq!(bundle.state.write_owner, "hybrid");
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
                "http://localhost:3000".to_string(),
                "https://app.example.test".to_string(),
                "https://admin.example.test".to_string()
            ]
        );
        assert_eq!(bundle.state.production_config.max_upload_size_mb, 75);
        assert!(bundle.state.production_config.storage_cleanup_owner_enabled);
        assert!(bundle.state.production_config.auth_secret_configured);
        assert!(bundle.state.production_config.encryption_key_configured);
        assert!(
            !bundle
                .state
                .production_config
                .provider_validation_public_https_only
        );
        assert!(bundle.state.production_config.openai_compat_litellm_enabled);
        assert_eq!(bundle.metrics.runtime_mode, "candidate_write");
        assert!(bundle.metrics.ownership_surface_counts.rust > 0);
    }
}
