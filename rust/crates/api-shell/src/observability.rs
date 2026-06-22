use blackbox_runtime_kernel::{CandidateWriteDomain, RuntimeMode};
use serde::Serialize;

use crate::{
    BACKUP_CRON_SCHEDULER_DOMAIN, DIARY_CRON_SCHEDULER_DOMAIN, MOMENTS_CRON_SCHEDULER_DOMAIN,
    PublicRouteFamilyMigrationContract, RuntimeDomainOwnershipSurface,
    config::{
        DEFAULT_BACKUP_QUEUE_NAME, DEFAULT_CORS_ORIGINS, DEFAULT_DIARY_DEAD_LETTER_QUEUE_NAME,
        DEFAULT_DIARY_QUEUE_NAME, DEFAULT_ERROR_LOG_CLEANUP_DEAD_LETTER_QUEUE_NAME,
        DEFAULT_ERROR_LOG_CLEANUP_QUEUE_NAME, DEFAULT_EXPORT_QUEUE_NAME,
        DEFAULT_MAX_UPLOAD_SIZE_MB, DEFAULT_MEMORY_REBUILD_QUEUE_NAME,
        DEFAULT_MEMORY_WRITEBACK_QUEUE_NAME, DEFAULT_MOMENTS_DEAD_LETTER_QUEUE_NAME,
        DEFAULT_MOMENTS_QUEUE_NAME, DEFAULT_OPENAI_COMPAT_LITELLM_ENABLED,
        DEFAULT_PROVIDER_VALIDATION_PUBLIC_HTTPS_ONLY, DEFAULT_RESTORE_QUEUE_NAME,
        DEFAULT_STORAGE_CLEANUP_OWNER_ENABLED, DEFAULT_STORAGE_PATH, DEFAULT_TASK_QUEUE_NAME,
    },
    public_route_family_migration_contracts, runtime_state_ownership_surfaces,
    runtime_state_write_owner,
};

pub const RUNTIME_JOB_QUEUE_METRICS_STOP_LINE: &str = "Runtime job queue metrics are read-only queue/processing/processing-deadline/dead-letter observations for Phase 2 operational visibility only; they do not prove Python TaskIQ shutdown, old-consumer drain, live retry/drain drills, scheduler ownership transfer, storage/artifact handoff, broad /api cutover, or Python retirement.";
pub const RUNTIME_SCHEDULER_METRICS_STOP_LINE: &str = "Runtime scheduler metrics are read-only scheduler-lock target observations for Phase 2 operational visibility only; they do not prove Python TaskIQ scheduler shutdown, live duplicate-suppression under production cron, scheduler ownership transfer, old-emitter shutdown, broad /api cutover, or Python retirement.";
pub const PYTHON_RUNTIME_GATES_STOP_LINE: &str = "Python runtime gate metrics are environment-level requested-state observations for Phase 2 only; they do not prove containers are stopped, queues are drained, old consumers are shut down, old emitters are shut down, scheduler ownership transferred, broad /api cutover, or Python retirement.";
pub const RUNTIME_ROUTE_OWNER_MODE: &str = "runtime_mode";
pub const RUNTIME_JOB_OWNER_MODE: &str = "ownership_surfaces.owner";
pub const RUNTIME_SCHEDULER_OWNER_MODE: &str = "ownership_surfaces.scheduler_owner";
pub const RUNTIME_STORAGE_OWNER_MODE: &str = "route_family_readiness.storage_owner";
pub const RUNTIME_ROLLBACK_MODE: &str = "route_family_readiness.rollback_target";
pub const RUNTIME_PYTHON_FALLBACK_USAGE: &str = "write_owner_and_rollback_target";
pub const RUNTIME_UNEXPECTED_PYTHON_FALLBACK_USAGE_STOP_LINE: &str = "Unexpected Python fallback usage is a static route-contract observation only: expected rollback/fallback routes stay listed separately, unexpected routes must remain empty before owner-transfer claims, and this does not prove live traffic absence, broad /api cutover, Python worker shutdown, or Python retirement.";

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct RuntimeStatePayload {
    pub runtime_mode: &'static str,
    pub write_owner: &'static str,
    pub production_write_allowed: bool,
    pub candidate_domains: Vec<&'static str>,
    pub ownership_surfaces: Vec<RuntimeDomainOwnershipSurface>,
    pub route_family_readiness: Vec<RuntimeRouteFamilyReadiness>,
    pub python_fallback_usage_routes: Vec<String>,
    pub python_fallback_usage_route_count: usize,
    pub expected_python_fallback_usage_routes: Vec<String>,
    pub expected_python_fallback_usage_route_count: usize,
    pub unexpected_python_fallback_usage_routes: Vec<String>,
    pub unexpected_python_fallback_usage_route_count: usize,
    pub unexpected_python_fallback_usage_status: &'static str,
    pub unexpected_python_fallback_usage_stop_line: &'static str,
    pub production_config: RuntimeProductionConfigSummary,
    pub observability_dimensions: RuntimeObservabilityDimensions,
    pub owner_modes: RuntimeOwnerModeSummary,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct RuntimeRouteFamilyReadiness {
    pub route_family: String,
    pub readiness: &'static str,
    pub traffic_owner: String,
    pub db_write_owner: String,
    pub storage_owner: String,
    pub rollback_target: String,
    pub stop_line: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct RuntimeMetricsPayload {
    pub runtime_mode: &'static str,
    pub write_owner: &'static str,
    pub production_write_allowed: bool,
    pub route_family_counts: RuntimeRouteFamilyReadinessCounts,
    pub ownership_surface_counts: RuntimeOwnershipSurfaceCounts,
    pub python_fallback_usage_route_count: usize,
    pub expected_python_fallback_usage_route_count: usize,
    pub unexpected_python_fallback_usage_route_count: usize,
    pub unexpected_python_fallback_usage_status: &'static str,
    pub unexpected_python_fallback_usage_stop_line: &'static str,
    pub job_queue_metrics: RuntimeJobQueueMetricsPayload,
    pub scheduler_metrics: RuntimeSchedulerMetricsPayload,
    pub python_runtime_gates: PythonRuntimeGatesPayload,
    pub observability_dimensions: RuntimeObservabilityDimensions,
    pub owner_modes: RuntimeOwnerModeSummary,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct RuntimeRouteFamilyReadinessCounts {
    pub disabled: usize,
    pub shadow: usize,
    pub candidate_write: usize,
    pub rust_owner: usize,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct RuntimeOwnershipSurfaceCounts {
    pub python: usize,
    pub rust: usize,
    pub hybrid: usize,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct RuntimeJobQueueMetricsPayload {
    pub queues: Vec<RuntimeJobQueueMetric>,
    pub stop_line: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct RuntimeJobQueueMetric {
    pub domain: &'static str,
    pub queue_name: String,
    pub processing_queue_name: Option<String>,
    pub processing_deadline_set_name: Option<String>,
    pub dead_letter_queue_name: Option<String>,
    pub queue_depth: Option<i64>,
    pub processing_queue_depth: Option<i64>,
    pub processing_deadline_depth: Option<i64>,
    pub dead_letter_depth: Option<i64>,
    pub retry_policy: &'static str,
    pub observation_status: String,
    pub error: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct RuntimeJobQueueMetricNames {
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
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct RuntimeSchedulerMetricsPayload {
    pub scheduler_domains: Vec<RuntimeSchedulerMetric>,
    pub stop_line: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct RuntimeSchedulerMetric {
    pub domain: &'static str,
    pub schedule_key_shape: &'static str,
    pub lock_key_pattern: String,
    pub observed_active_locks: Option<usize>,
    pub sample_lock_keys: Vec<String>,
    pub duplicate_suppression_surface: &'static str,
    pub observation_status: String,
    pub error: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct PythonRuntimeGatesPayload {
    pub gates: Vec<PythonRuntimeGateMetric>,
    pub stop_line: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct PythonRuntimeGateMetric {
    pub gate: &'static str,
    pub domain: &'static str,
    pub gate_type: &'static str,
    pub default_enabled: bool,
    pub requested_enabled: bool,
    pub rust_replacement_surface: &'static str,
    pub shutdown_proof_status: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct RuntimeProductionConfigSummary {
    pub database_configured: bool,
    pub redis_configured: bool,
    pub storage_path: String,
    pub cors_origins: Vec<String>,
    pub max_upload_size_mb: u32,
    pub storage_cleanup_owner_enabled: bool,
    pub rust_restore_executor_enabled: bool,
    pub auth_secret_configured: bool,
    pub encryption_key_configured: bool,
    pub auth_config: RuntimeAuthConfigSummary,
    pub provider_validation_public_https_only: bool,
    pub openai_compat_litellm_enabled: bool,
    pub runtime_queue_names: RuntimeQueueConfigSummary,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct RuntimeAuthConfigSummary {
    pub jwt_algorithm: String,
    pub access_ttl_minutes: i64,
    pub refresh_ttl_days: i64,
    pub bcrypt_cost: u32,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct RuntimeQueueConfigSummary {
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
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct RuntimeObservabilityDimensions {
    pub route_owner_mode: &'static str,
    pub job_owner_mode: &'static str,
    pub scheduler_owner_mode: &'static str,
    pub storage_owner_mode: &'static str,
    pub rollback_mode: &'static str,
    pub python_fallback_usage: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct RuntimeOwnerModeSummary {
    pub route_owner_mode: String,
    pub job_owner_mode: String,
    pub scheduler_owner_mode: String,
    pub storage_owner_mode: String,
    pub rollback_mode: String,
    pub python_fallback_usage: String,
}

pub fn runtime_state_payload(mode: RuntimeMode) -> RuntimeStatePayload {
    runtime_state_payload_with_config(mode, default_runtime_production_config_summary())
}

pub fn runtime_state_payload_with_config(
    mode: RuntimeMode,
    production_config: RuntimeProductionConfigSummary,
) -> RuntimeStatePayload {
    let production_write_allowed = matches!(mode, RuntimeMode::CandidateWrite);
    let route_family_readiness = runtime_route_family_readiness();
    let python_fallback_usage_routes =
        runtime_python_fallback_usage_routes(&route_family_readiness);
    let python_fallback_usage_route_count = python_fallback_usage_routes.len();
    let expected_python_fallback_usage_routes = python_fallback_usage_routes.clone();
    let expected_python_fallback_usage_route_count = expected_python_fallback_usage_routes.len();
    let unexpected_python_fallback_usage_routes =
        runtime_unexpected_python_fallback_usage_routes(&route_family_readiness);
    let unexpected_python_fallback_usage_route_count =
        unexpected_python_fallback_usage_routes.len();
    let unexpected_python_fallback_usage_status = runtime_unexpected_python_fallback_usage_status(
        unexpected_python_fallback_usage_route_count,
    );
    let ownership_surfaces = runtime_state_ownership_surfaces(production_write_allowed);
    let owner_modes = runtime_owner_mode_summary(
        mode,
        &ownership_surfaces,
        &route_family_readiness,
        python_fallback_usage_route_count,
    );
    RuntimeStatePayload {
        runtime_mode: mode.as_str(),
        write_owner: runtime_state_write_owner(production_write_allowed),
        production_write_allowed,
        candidate_domains: CandidateWriteDomain::ALL
            .map(CandidateWriteDomain::as_str)
            .to_vec(),
        ownership_surfaces,
        route_family_readiness,
        python_fallback_usage_routes,
        python_fallback_usage_route_count,
        expected_python_fallback_usage_routes,
        expected_python_fallback_usage_route_count,
        unexpected_python_fallback_usage_routes,
        unexpected_python_fallback_usage_route_count,
        unexpected_python_fallback_usage_status,
        unexpected_python_fallback_usage_stop_line:
            RUNTIME_UNEXPECTED_PYTHON_FALLBACK_USAGE_STOP_LINE,
        production_config,
        observability_dimensions: runtime_observability_dimensions(),
        owner_modes,
    }
}

pub(crate) fn default_runtime_production_config_summary() -> RuntimeProductionConfigSummary {
    RuntimeProductionConfigSummary {
        database_configured: false,
        redis_configured: false,
        storage_path: DEFAULT_STORAGE_PATH.to_string(),
        cors_origins: DEFAULT_CORS_ORIGINS
            .iter()
            .map(|origin| origin.to_string())
            .collect(),
        max_upload_size_mb: DEFAULT_MAX_UPLOAD_SIZE_MB,
        storage_cleanup_owner_enabled: DEFAULT_STORAGE_CLEANUP_OWNER_ENABLED,
        rust_restore_executor_enabled: crate::config::DEFAULT_RUST_RESTORE_EXECUTOR_ENABLED,
        auth_secret_configured: false,
        encryption_key_configured: false,
        auth_config: RuntimeAuthConfigSummary {
            jwt_algorithm: crate::config::DEFAULT_JWT_ALGORITHM.to_string(),
            access_ttl_minutes: crate::config::DEFAULT_JWT_ACCESS_TTL_MINUTES,
            refresh_ttl_days: crate::config::DEFAULT_JWT_REFRESH_TTL_DAYS,
            bcrypt_cost: crate::config::DEFAULT_BCRYPT_COST,
        },
        provider_validation_public_https_only: DEFAULT_PROVIDER_VALIDATION_PUBLIC_HTTPS_ONLY,
        openai_compat_litellm_enabled: DEFAULT_OPENAI_COMPAT_LITELLM_ENABLED,
        runtime_queue_names: RuntimeQueueConfigSummary::from(
            default_runtime_job_queue_metric_names(),
        ),
    }
}

impl From<RuntimeJobQueueMetricNames> for RuntimeQueueConfigSummary {
    fn from(value: RuntimeJobQueueMetricNames) -> Self {
        Self {
            task_queue_name: value.task_queue_name,
            memory_writeback_queue_name: value.memory_writeback_queue_name,
            memory_rebuild_queue_name: value.memory_rebuild_queue_name,
            export_queue_name: value.export_queue_name,
            backup_queue_name: value.backup_queue_name,
            restore_queue_name: value.restore_queue_name,
            moments_queue_name: value.moments_queue_name,
            moments_dead_letter_queue_name: value.moments_dead_letter_queue_name,
            diary_queue_name: value.diary_queue_name,
            diary_dead_letter_queue_name: value.diary_dead_letter_queue_name,
            error_log_cleanup_queue_name: value.error_log_cleanup_queue_name,
            error_log_cleanup_dead_letter_queue_name: value
                .error_log_cleanup_dead_letter_queue_name,
        }
    }
}

pub(crate) fn runtime_observability_dimensions() -> RuntimeObservabilityDimensions {
    RuntimeObservabilityDimensions {
        route_owner_mode: RUNTIME_ROUTE_OWNER_MODE,
        job_owner_mode: RUNTIME_JOB_OWNER_MODE,
        scheduler_owner_mode: RUNTIME_SCHEDULER_OWNER_MODE,
        storage_owner_mode: RUNTIME_STORAGE_OWNER_MODE,
        rollback_mode: RUNTIME_ROLLBACK_MODE,
        python_fallback_usage: RUNTIME_PYTHON_FALLBACK_USAGE,
    }
}

pub(crate) fn runtime_owner_mode_summary(
    mode: RuntimeMode,
    ownership_surfaces: &[RuntimeDomainOwnershipSurface],
    route_family_readiness: &[RuntimeRouteFamilyReadiness],
    python_fallback_usage_route_count: usize,
) -> RuntimeOwnerModeSummary {
    RuntimeOwnerModeSummary {
        route_owner_mode: mode.as_str().to_string(),
        job_owner_mode: summarize_owner_values(
            ownership_surfaces
                .iter()
                .map(|surface| surface.owner.as_str()),
        ),
        scheduler_owner_mode: "python_current_with_rust_observation_targets".to_string(),
        storage_owner_mode: summarize_owner_values(
            route_family_readiness
                .iter()
                .map(|route| route.storage_owner.as_str()),
        ),
        rollback_mode: summarize_rollback_mode(route_family_readiness),
        python_fallback_usage: if python_fallback_usage_route_count == 0 {
            "none".to_string()
        } else {
            "present".to_string()
        },
    }
}

fn summarize_owner_values<'a>(values: impl Iterator<Item = &'a str>) -> String {
    let mut saw_python = false;
    let mut saw_rust = false;
    let mut saw_hybrid = false;
    let mut saw_na = false;
    let mut saw_other = false;

    for value in values {
        let lower = value.to_ascii_lowercase();
        if lower == "n/a" {
            saw_na = true;
        } else if lower.starts_with("hybrid") || lower.contains("hybrid") {
            saw_hybrid = true;
        } else if lower.starts_with("rust") || lower.contains(" rust") {
            saw_rust = true;
        } else if lower.starts_with("python") || lower.contains(" python") {
            saw_python = true;
        } else {
            saw_other = true;
        }
    }

    match (saw_python, saw_rust, saw_hybrid, saw_na, saw_other) {
        (true, false, false, false, false) => "python".to_string(),
        (false, true, false, false, false) => "rust".to_string(),
        (false, false, false, true, false) => "n/a".to_string(),
        (false, false, false, false, false) => "n/a".to_string(),
        _ => "mixed".to_string(),
    }
}

fn summarize_rollback_mode(route_family_readiness: &[RuntimeRouteFamilyReadiness]) -> String {
    if route_family_readiness.iter().any(|route| {
        route.rollback_target.starts_with("Python") || route.rollback_target.contains(" Python")
    }) {
        "python_rollback_available".to_string()
    } else {
        "no_python_rollback_target".to_string()
    }
}

fn runtime_python_fallback_usage_routes(
    route_family_readiness: &[RuntimeRouteFamilyReadiness],
) -> Vec<String> {
    route_family_readiness
        .iter()
        .filter(|route| {
            route.traffic_owner != "Python" && route.rollback_target.starts_with("Python")
        })
        .map(|route| route.route_family.clone())
        .collect()
}

fn runtime_unexpected_python_fallback_usage_routes(
    route_family_readiness: &[RuntimeRouteFamilyReadiness],
) -> Vec<String> {
    route_family_readiness
        .iter()
        .filter(|route| {
            route.traffic_owner != "Python"
                && route.rollback_target.starts_with("Python")
                && route.stop_line.contains("unexpected Python fallback")
        })
        .map(|route| route.route_family.clone())
        .collect()
}

fn runtime_unexpected_python_fallback_usage_status(route_count: usize) -> &'static str {
    if route_count == 0 {
        "none_declared_by_route_contracts"
    } else {
        "unexpected_python_fallback_routes_declared"
    }
}

pub fn runtime_metrics_payload(mode: RuntimeMode) -> RuntimeMetricsPayload {
    runtime_metrics_payload_with_job_queue_metrics(
        mode,
        runtime_job_queue_metrics_with_status(
            default_runtime_job_queue_metric_names(),
            "redis_not_configured",
            Some("redis client is not configured for this metrics payload".to_string()),
        ),
    )
}

pub fn runtime_metrics_payload_with_job_queue_metrics(
    mode: RuntimeMode,
    job_queue_metrics: RuntimeJobQueueMetricsPayload,
) -> RuntimeMetricsPayload {
    runtime_metrics_payload_with_operational_metrics(
        mode,
        job_queue_metrics,
        runtime_scheduler_metrics_with_status(
            "redis_not_configured",
            Some("redis client is not configured for this metrics payload".to_string()),
        ),
    )
}

pub fn runtime_metrics_payload_with_operational_metrics(
    mode: RuntimeMode,
    job_queue_metrics: RuntimeJobQueueMetricsPayload,
    scheduler_metrics: RuntimeSchedulerMetricsPayload,
) -> RuntimeMetricsPayload {
    runtime_metrics_payload_with_runtime_gates(
        mode,
        job_queue_metrics,
        scheduler_metrics,
        python_runtime_gates_from_env(),
    )
}

pub fn runtime_metrics_payload_with_runtime_gates(
    mode: RuntimeMode,
    job_queue_metrics: RuntimeJobQueueMetricsPayload,
    scheduler_metrics: RuntimeSchedulerMetricsPayload,
    python_runtime_gates: PythonRuntimeGatesPayload,
) -> RuntimeMetricsPayload {
    let state = runtime_state_payload(mode);
    let mut route_family_counts = RuntimeRouteFamilyReadinessCounts {
        disabled: 0,
        shadow: 0,
        candidate_write: 0,
        rust_owner: 0,
    };
    for route in &state.route_family_readiness {
        match route.readiness {
            "disabled" => route_family_counts.disabled += 1,
            "shadow" => route_family_counts.shadow += 1,
            "candidate_write" => route_family_counts.candidate_write += 1,
            "rust_owner" => route_family_counts.rust_owner += 1,
            _ => {}
        }
    }

    let mut ownership_surface_counts = RuntimeOwnershipSurfaceCounts {
        python: 0,
        rust: 0,
        hybrid: 0,
    };
    for surface in &state.ownership_surfaces {
        match surface.owner.as_str() {
            "python" | "Python" => ownership_surface_counts.python += 1,
            "rust" | "Rust" => ownership_surface_counts.rust += 1,
            owner if owner.starts_with("hybrid") => ownership_surface_counts.hybrid += 1,
            _ => {}
        }
    }

    RuntimeMetricsPayload {
        runtime_mode: state.runtime_mode,
        write_owner: state.write_owner,
        production_write_allowed: state.production_write_allowed,
        route_family_counts,
        ownership_surface_counts,
        python_fallback_usage_route_count: state.python_fallback_usage_routes.len(),
        expected_python_fallback_usage_route_count: state
            .expected_python_fallback_usage_routes
            .len(),
        unexpected_python_fallback_usage_route_count: state
            .unexpected_python_fallback_usage_routes
            .len(),
        unexpected_python_fallback_usage_status: state.unexpected_python_fallback_usage_status,
        unexpected_python_fallback_usage_stop_line: state
            .unexpected_python_fallback_usage_stop_line,
        job_queue_metrics,
        scheduler_metrics,
        python_runtime_gates,
        observability_dimensions: runtime_observability_dimensions(),
        owner_modes: state.owner_modes,
    }
}

pub fn default_runtime_job_queue_metric_names() -> RuntimeJobQueueMetricNames {
    RuntimeJobQueueMetricNames {
        task_queue_name: DEFAULT_TASK_QUEUE_NAME.to_string(),
        memory_writeback_queue_name: DEFAULT_MEMORY_WRITEBACK_QUEUE_NAME.to_string(),
        memory_rebuild_queue_name: DEFAULT_MEMORY_REBUILD_QUEUE_NAME.to_string(),
        export_queue_name: DEFAULT_EXPORT_QUEUE_NAME.to_string(),
        backup_queue_name: DEFAULT_BACKUP_QUEUE_NAME.to_string(),
        restore_queue_name: DEFAULT_RESTORE_QUEUE_NAME.to_string(),
        moments_queue_name: DEFAULT_MOMENTS_QUEUE_NAME.to_string(),
        moments_dead_letter_queue_name: DEFAULT_MOMENTS_DEAD_LETTER_QUEUE_NAME.to_string(),
        diary_queue_name: DEFAULT_DIARY_QUEUE_NAME.to_string(),
        diary_dead_letter_queue_name: DEFAULT_DIARY_DEAD_LETTER_QUEUE_NAME.to_string(),
        error_log_cleanup_queue_name: DEFAULT_ERROR_LOG_CLEANUP_QUEUE_NAME.to_string(),
        error_log_cleanup_dead_letter_queue_name: DEFAULT_ERROR_LOG_CLEANUP_DEAD_LETTER_QUEUE_NAME
            .to_string(),
    }
}

pub fn runtime_job_queue_metrics_with_status(
    names: RuntimeJobQueueMetricNames,
    observation_status: impl Into<String>,
    error: Option<String>,
) -> RuntimeJobQueueMetricsPayload {
    let observation_status = observation_status.into();
    let queues = runtime_job_queue_metric_targets(&names)
        .into_iter()
        .map(|mut metric| {
            metric.observation_status = observation_status.clone();
            metric.error = error.clone();
            metric
        })
        .collect();

    RuntimeJobQueueMetricsPayload {
        queues,
        stop_line: RUNTIME_JOB_QUEUE_METRICS_STOP_LINE,
    }
}

pub fn runtime_job_queue_metric_targets(
    names: &RuntimeJobQueueMetricNames,
) -> Vec<RuntimeJobQueueMetric> {
    vec![
        RuntimeJobQueueMetric {
            domain: "memory_writeback_execute",
            queue_name: names.memory_writeback_queue_name.clone(),
            processing_queue_name: None,
            processing_deadline_set_name: None,
            dead_letter_queue_name: None,
            queue_depth: None,
            processing_queue_depth: None,
            processing_deadline_depth: None,
            dead_letter_depth: None,
            retry_policy: "terminal progress/error status; no Rust dead-letter queue proven",
            observation_status: "not_observed".to_string(),
            error: None,
        },
        RuntimeJobQueueMetric {
            domain: "memory_rebuild_vectors",
            queue_name: names.memory_rebuild_queue_name.clone(),
            processing_queue_name: None,
            processing_deadline_set_name: None,
            dead_letter_queue_name: None,
            queue_depth: None,
            processing_queue_depth: None,
            processing_deadline_depth: None,
            dead_letter_depth: None,
            retry_policy: "terminal AsyncJob status; no Rust dead-letter queue proven",
            observation_status: "not_observed".to_string(),
            error: None,
        },
        RuntimeJobQueueMetric {
            domain: "export_artifact_execute",
            queue_name: names.export_queue_name.clone(),
            processing_queue_name: Some(format!("{}-processing", names.export_queue_name)),
            processing_deadline_set_name: Some(format!(
                "{}-processing-deadline",
                names.export_queue_name
            )),
            dead_letter_queue_name: Some(format!("{}-dead-letter", names.export_queue_name)),
            queue_depth: None,
            processing_queue_depth: None,
            processing_deadline_depth: None,
            dead_letter_depth: None,
            retry_policy: "processing queue ack plus 3-attempt retry then export dead-letter queue",
            observation_status: "not_observed".to_string(),
            error: None,
        },
        RuntimeJobQueueMetric {
            domain: "backup_artifact_execute",
            queue_name: names.backup_queue_name.clone(),
            processing_queue_name: Some(format!("{}-processing", names.backup_queue_name)),
            processing_deadline_set_name: Some(format!(
                "{}-processing-deadline",
                names.backup_queue_name
            )),
            dead_letter_queue_name: Some(format!("{}-dead-letter", names.backup_queue_name)),
            queue_depth: None,
            processing_queue_depth: None,
            processing_deadline_depth: None,
            dead_letter_depth: None,
            retry_policy: "processing queue ack plus 3-attempt retry then backup dead-letter queue",
            observation_status: "not_observed".to_string(),
            error: None,
        },
        RuntimeJobQueueMetric {
            domain: "restore_artifact_execute",
            queue_name: names.restore_queue_name.clone(),
            processing_queue_name: Some(format!("{}-processing", names.restore_queue_name)),
            processing_deadline_set_name: Some(format!(
                "{}-processing-deadline",
                names.restore_queue_name
            )),
            dead_letter_queue_name: Some(format!("{}-dead-letter", names.restore_queue_name)),
            queue_depth: None,
            processing_queue_depth: None,
            processing_deadline_depth: None,
            dead_letter_depth: None,
            retry_policy: "processing queue ack plus 3-attempt retry then restore dead-letter queue; flag-gated candidate path",
            observation_status: "not_observed".to_string(),
            error: None,
        },
        RuntimeJobQueueMetric {
            domain: "moments_publish_ai_reply",
            queue_name: names.moments_queue_name.clone(),
            processing_queue_name: Some(format!("{}-processing", names.moments_queue_name)),
            processing_deadline_set_name: Some(format!(
                "{}-processing-deadline",
                names.moments_queue_name
            )),
            dead_letter_queue_name: Some(names.moments_dead_letter_queue_name.clone()),
            queue_depth: None,
            processing_queue_depth: None,
            processing_deadline_depth: None,
            dead_letter_depth: None,
            retry_policy: "processing queue claim visibility plus 3-attempt retry then moments worker dead-letter queue; claim-cycle observation only",
            observation_status: "not_observed".to_string(),
            error: None,
        },
        RuntimeJobQueueMetric {
            domain: "diary_generation",
            queue_name: names.diary_queue_name.clone(),
            processing_queue_name: Some(format!("{}-processing", names.diary_queue_name)),
            processing_deadline_set_name: Some(format!(
                "{}-processing-deadline",
                names.diary_queue_name
            )),
            dead_letter_queue_name: Some(names.diary_dead_letter_queue_name.clone()),
            queue_depth: None,
            processing_queue_depth: None,
            processing_deadline_depth: None,
            dead_letter_depth: None,
            retry_policy: "processing queue claim visibility plus 3-attempt retry then diary worker dead-letter queue; claim-cycle observation only",
            observation_status: "not_observed".to_string(),
            error: None,
        },
        RuntimeJobQueueMetric {
            domain: "restore_trigger_to_python_taskiq",
            queue_name: names.task_queue_name.clone(),
            processing_queue_name: None,
            processing_deadline_set_name: None,
            dead_letter_queue_name: None,
            queue_depth: None,
            processing_queue_depth: None,
            processing_deadline_depth: None,
            dead_letter_depth: None,
            retry_policy: "Python TaskIQ/Redis semantics; restore worker remains Python-owned",
            observation_status: "not_observed".to_string(),
            error: None,
        },
        RuntimeJobQueueMetric {
            domain: "python_taskiq_shared",
            queue_name: names.task_queue_name.clone(),
            processing_queue_name: None,
            processing_deadline_set_name: None,
            dead_letter_queue_name: None,
            queue_depth: None,
            processing_queue_depth: None,
            processing_deadline_depth: None,
            dead_letter_depth: None,
            retry_policy: "shared Python TaskIQ fallback queue visibility only",
            observation_status: "not_observed".to_string(),
            error: None,
        },
        RuntimeJobQueueMetric {
            domain: "maintenance_error_log_cleanup",
            queue_name: names.error_log_cleanup_queue_name.clone(),
            processing_queue_name: Some(format!(
                "{}-processing",
                names.error_log_cleanup_queue_name
            )),
            processing_deadline_set_name: Some(format!(
                "{}-processing-deadline",
                names.error_log_cleanup_queue_name
            )),
            dead_letter_queue_name: Some(names.error_log_cleanup_dead_letter_queue_name.clone()),
            queue_depth: None,
            processing_queue_depth: None,
            processing_deadline_depth: None,
            dead_letter_depth: None,
            retry_policy: "processing queue ack plus 3-attempt retry then maintenance cleanup dead-letter queue",
            observation_status: "not_observed".to_string(),
            error: None,
        },
    ]
}

pub fn runtime_scheduler_metrics_with_status(
    observation_status: impl Into<String>,
    error: Option<String>,
) -> RuntimeSchedulerMetricsPayload {
    let observation_status = observation_status.into();
    let scheduler_domains = runtime_scheduler_metric_targets()
        .into_iter()
        .map(|mut metric| {
            metric.observation_status = observation_status.clone();
            metric.error = error.clone();
            metric
        })
        .collect();

    RuntimeSchedulerMetricsPayload {
        scheduler_domains,
        stop_line: RUNTIME_SCHEDULER_METRICS_STOP_LINE,
    }
}

pub fn runtime_scheduler_metric_targets() -> Vec<RuntimeSchedulerMetric> {
    vec![
        RuntimeSchedulerMetric {
            domain: BACKUP_CRON_SCHEDULER_DOMAIN,
            schedule_key_shape: "backup:{target_date}",
            lock_key_pattern: scheduler_lock_pattern(BACKUP_CRON_SCHEDULER_DOMAIN),
            observed_active_locks: None,
            sample_lock_keys: Vec::new(),
            duplicate_suppression_surface: "Redis scheduler lock SET PX NX adapter plus backup lease-gated dispatch plan",
            observation_status: "not_observed".to_string(),
            error: None,
        },
        RuntimeSchedulerMetric {
            domain: MOMENTS_CRON_SCHEDULER_DOMAIN,
            schedule_key_shape: "moments:{target_minute}",
            lock_key_pattern: scheduler_lock_pattern(MOMENTS_CRON_SCHEDULER_DOMAIN),
            observed_active_locks: None,
            sample_lock_keys: Vec::new(),
            duplicate_suppression_surface: "Redis scheduler lock SET PX NX adapter plus moments lease-gated dispatch plan",
            observation_status: "not_observed".to_string(),
            error: None,
        },
        RuntimeSchedulerMetric {
            domain: DIARY_CRON_SCHEDULER_DOMAIN,
            schedule_key_shape: "diary:{target_minute}",
            lock_key_pattern: scheduler_lock_pattern(DIARY_CRON_SCHEDULER_DOMAIN),
            observed_active_locks: None,
            sample_lock_keys: Vec::new(),
            duplicate_suppression_surface: "Redis scheduler lock SET PX NX adapter plus diary lease-gated dispatch plan",
            observation_status: "not_observed".to_string(),
            error: None,
        },
    ]
}

fn scheduler_lock_pattern(domain: &str) -> String {
    format!("rust:scheduler-lock:{domain}:*")
}

pub fn python_runtime_gates_from_env() -> PythonRuntimeGatesPayload {
    PythonRuntimeGatesPayload {
        gates: python_runtime_gate_targets()
            .into_iter()
            .map(|mut gate| {
                gate.requested_enabled = env_bool(gate.gate, gate.default_enabled);
                gate
            })
            .collect(),
        stop_line: PYTHON_RUNTIME_GATES_STOP_LINE,
    }
}

pub fn python_runtime_gate_targets() -> Vec<PythonRuntimeGateMetric> {
    vec![
        PythonRuntimeGateMetric {
            gate: "PYTHON_MEMORY_WRITEBACK_WORKER_ENABLED",
            domain: "memory_writeback_execute_rollback_fallback",
            gate_type: "worker_stop_consuming",
            default_enabled: false,
            requested_enabled: false,
            rust_replacement_surface: "rust memory-writeback-worker owns default execute consumption; Python memory_writeback_task is opt-in rollback compatibility",
            shutdown_proof_status: "default-disabled fallback gate only; no queue drain or no-dual-consumer production proof",
        },
        PythonRuntimeGateMetric {
            gate: "PYTHON_MEMORY_WRITEBACK_FINALIZE_WORKER_ENABLED",
            domain: "memory_writeback_finalize_due_auto_fill",
            gate_type: "worker_stop_consuming",
            default_enabled: false,
            requested_enabled: false,
            rust_replacement_surface: "rust memory-writeback-worker owns default due auto-fill finalize closeout; Python memory_writeback_finalize_task is opt-in rollback compatibility",
            shutdown_proof_status: "default-disabled rollback compatibility gate only; no broad table_fill/all runtime, scheduler, or Python retirement proof",
        },
        PythonRuntimeGateMetric {
            gate: "PYTHON_MEMORY_REBUILD_VECTORS_WORKER_ENABLED",
            domain: "memory_rebuild_vectors_rollback_fallback",
            gate_type: "worker_stop_consuming",
            default_enabled: false,
            requested_enabled: false,
            rust_replacement_surface: "rust memory-rebuild-worker owns vectors-mode default; Python memory_rebuild_task vectors branch is opt-in rollback compatibility",
            shutdown_proof_status: "default-disabled rollback compatibility gate only; table_fill/all has a separate Rust-owned default lane; no live queue drain, scheduler/runtime, or Python retirement proof",
        },
        PythonRuntimeGateMetric {
            gate: "PYTHON_MEMORY_REBUILD_WORKER_ENABLED",
            domain: "memory_rebuild_table_fill_all",
            gate_type: "worker_stop_consuming",
            default_enabled: false,
            requested_enabled: false,
            rust_replacement_surface: "rust memory-rebuild-worker owns table_fill/all default; Python memory_rebuild_task table_fill/all branch is opt-in rollback compatibility",
            shutdown_proof_status: "default-disabled rollback compatibility gate only; no auto_fill_if_due broad orchestration, scheduler/runtime, storage/artifact, broad /api, or Python retirement proof",
        },
        PythonRuntimeGateMetric {
            gate: "PYTHON_MEMORY_REBUILD_EMITTER_ENABLED",
            domain: "memory_rebuild_emitters",
            gate_type: "emitter_stop_writing",
            default_enabled: true,
            requested_enabled: true,
            rust_replacement_surface: "rust memory rebuild candidate start for vectors and table_fill/all modes",
            shutdown_proof_status: "requested-state only; not broad memory route cutover",
        },
        PythonRuntimeGateMetric {
            gate: "PYTHON_BACKUP_WORKER_ENABLED",
            domain: "backup_artifact_execute",
            gate_type: "worker_stop_consuming",
            default_enabled: false,
            requested_enabled: false,
            rust_replacement_surface: "rust backup-worker owns default artifact execution; Python backup_user_task is opt-in rollback compatibility",
            shutdown_proof_status: "default-disabled rollback compatibility gate only; no backup/export emitter shutdown, scheduler handoff, storage/artifact handoff, or Python retirement proof",
        },
        PythonRuntimeGateMetric {
            gate: "PYTHON_EXPORT_WORKER_ENABLED",
            domain: "export_artifact_execute",
            gate_type: "worker_stop_consuming",
            default_enabled: false,
            requested_enabled: false,
            rust_replacement_surface: "rust export-worker owns default artifact execution; Python export_user_task is opt-in rollback compatibility",
            shutdown_proof_status: "default-disabled rollback compatibility gate only; no backup/export emitter shutdown, storage/artifact handoff, scheduler handoff, or Python retirement proof",
        },
        PythonRuntimeGateMetric {
            gate: "PYTHON_RESTORE_WORKER_ENABLED",
            domain: "restore_artifact_execute",
            gate_type: "worker_stop_consuming",
            default_enabled: false,
            requested_enabled: false,
            rust_replacement_surface: "rust restore-worker owns default artifact execution; Python restore_user_task is opt-in rollback compatibility",
            shutdown_proof_status: "default-disabled rollback compatibility gate only; no backup/export/restore emitter shutdown, storage/artifact handoff, scheduler handoff, or Python retirement proof",
        },
        PythonRuntimeGateMetric {
            gate: "PYTHON_BACKUP_EXPORT_RESTORE_EMITTER_ENABLED",
            domain: "backup_export_restore_emitters",
            gate_type: "emitter_stop_writing",
            default_enabled: true,
            requested_enabled: true,
            rust_replacement_surface: "rust backup/export starts plus restore trigger candidate surfaces",
            shutdown_proof_status: "requested-state only; not storage/artifact handoff",
        },
        PythonRuntimeGateMetric {
            gate: "PYTHON_BACKUP_CRON_ENABLED",
            domain: "backup_cron",
            gate_type: "scheduler_emitter_stop_writing",
            default_enabled: true,
            requested_enabled: true,
            rust_replacement_surface: "rust backup cron schedule plan and lease-gated dispatch prep",
            shutdown_proof_status: "requested-state only; no production scheduler owner proof",
        },
        PythonRuntimeGateMetric {
            gate: "PYTHON_MOMENTS_CRON_ENABLED",
            domain: "moments_cron",
            gate_type: "scheduler_emitter_stop_writing",
            default_enabled: true,
            requested_enabled: true,
            rust_replacement_surface: "rust moments cron schedule plan and lease-gated dispatch prep",
            shutdown_proof_status: "requested-state only; no production scheduler owner proof",
        },
        PythonRuntimeGateMetric {
            gate: "PYTHON_DIARY_CRON_ENABLED",
            domain: "diary_cron",
            gate_type: "scheduler_emitter_stop_writing",
            default_enabled: true,
            requested_enabled: true,
            rust_replacement_surface: "rust diary cron schedule plan and lease-gated dispatch prep",
            shutdown_proof_status: "requested-state only; no production scheduler owner proof",
        },
        PythonRuntimeGateMetric {
            gate: "PYTHON_MOMENTS_WORKER_ENABLED",
            domain: "moments_publish_and_ai_reply",
            gate_type: "worker_stop_consuming",
            default_enabled: true,
            requested_enabled: true,
            rust_replacement_surface: "rust moments publish/AI-reply worker contract only; no production owner flip",
            shutdown_proof_status: "requested-state only; moments runtime remains Python-owned until worker handoff evidence passes",
        },
        PythonRuntimeGateMetric {
            gate: "PYTHON_MOMENTS_EMITTER_ENABLED",
            domain: "moment_ai_reply_emitter",
            gate_type: "emitter_stop_writing",
            default_enabled: true,
            requested_enabled: true,
            rust_replacement_surface: "moment comment AI-reply emitter gate only",
            shutdown_proof_status: "requested-state only; no Rust AI-reply worker owner proof",
        },
        PythonRuntimeGateMetric {
            gate: "PYTHON_DIARY_WORKER_ENABLED",
            domain: "diary_generation",
            gate_type: "worker_stop_consuming",
            default_enabled: true,
            requested_enabled: true,
            rust_replacement_surface: "rust diary generation worker contract only; no production owner flip",
            shutdown_proof_status: "requested-state only; diary runtime remains Python-owned until worker handoff evidence passes",
        },
        PythonRuntimeGateMetric {
            gate: "PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED",
            domain: "maintenance_error_log_cleanup",
            gate_type: "worker_stop_consuming",
            default_enabled: true,
            requested_enabled: true,
            rust_replacement_surface: "rust maintenance-worker candidate path",
            shutdown_proof_status: "requested-state only; no live operational promotion proof",
        },
        PythonRuntimeGateMetric {
            gate: "PYTHON_ERROR_LOG_CLEANUP_EMITTER_ENABLED",
            domain: "maintenance_error_log_cleanup_emitter",
            gate_type: "emitter_stop_writing",
            default_enabled: true,
            requested_enabled: true,
            rust_replacement_surface: "rust admin cleanup trigger candidate path",
            shutdown_proof_status: "requested-state only; not broad admin ownership",
        },
    ]
}

fn env_bool(name: &str, default: bool) -> bool {
    match std::env::var(name) {
        Ok(raw) => matches!(
            raw.trim().to_ascii_lowercase().as_str(),
            "1" | "true" | "yes" | "on"
        ),
        Err(_) => default,
    }
}

pub fn runtime_route_family_readiness() -> Vec<RuntimeRouteFamilyReadiness> {
    public_route_family_migration_contracts()
        .contracts
        .into_iter()
        .map(|contract| {
            let readiness = route_family_readiness_flag(&contract);
            RuntimeRouteFamilyReadiness {
                route_family: contract.route_family,
                readiness,
                traffic_owner: contract.traffic_owner,
                db_write_owner: contract.db_write_owner,
                storage_owner: contract.storage_owner,
                rollback_target: contract.rollback_target,
                stop_line: contract.stop_line,
            }
        })
        .collect()
}

fn route_family_readiness_flag(contract: &PublicRouteFamilyMigrationContract) -> &'static str {
    if contract.cutover_ready {
        return "rust_owner";
    }

    let traffic = contract.traffic_owner.as_str();
    let writes = contract.db_write_owner.as_str();
    let rust_surface = contract.rust_public_surface.as_str();

    if traffic == "Python" && rust_surface.contains("no Rust") {
        return "disabled";
    }

    if writes.starts_with("hybrid")
        || writes.starts_with("Rust")
        || contract.job_emitter_owner.starts_with("Rust")
    {
        return "candidate_write";
    }

    if traffic.starts_with("hybrid")
        || rust_surface.contains("helper")
        || rust_surface.contains("contract")
        || rust_surface.contains("sidecar")
    {
        return "shadow";
    }

    "disabled"
}

#[cfg(test)]
mod tests {
    use blackbox_runtime_kernel::RuntimeMode;

    use super::{
        RUNTIME_JOB_OWNER_MODE, RUNTIME_PYTHON_FALLBACK_USAGE, RUNTIME_ROLLBACK_MODE,
        RUNTIME_ROUTE_OWNER_MODE, RUNTIME_SCHEDULER_OWNER_MODE, RUNTIME_STORAGE_OWNER_MODE,
        RUNTIME_UNEXPECTED_PYTHON_FALLBACK_USAGE_STOP_LINE, RuntimeAuthConfigSummary,
        RuntimeJobQueueMetricNames, RuntimeObservabilityDimensions, RuntimeProductionConfigSummary,
        RuntimeQueueConfigSummary, default_runtime_job_queue_metric_names,
        default_runtime_production_config_summary, python_runtime_gate_targets,
        runtime_job_queue_metric_targets, runtime_metrics_payload,
        runtime_observability_dimensions, runtime_owner_mode_summary,
        runtime_route_family_readiness, runtime_scheduler_metric_targets, runtime_state_payload,
    };
    use crate::config::{
        DEFAULT_BACKUP_QUEUE_NAME, DEFAULT_DIARY_DEAD_LETTER_QUEUE_NAME, DEFAULT_DIARY_QUEUE_NAME,
        DEFAULT_ERROR_LOG_CLEANUP_DEAD_LETTER_QUEUE_NAME, DEFAULT_ERROR_LOG_CLEANUP_QUEUE_NAME,
        DEFAULT_EXPORT_QUEUE_NAME, DEFAULT_MEMORY_REBUILD_QUEUE_NAME,
        DEFAULT_MEMORY_WRITEBACK_QUEUE_NAME, DEFAULT_MOMENTS_DEAD_LETTER_QUEUE_NAME,
        DEFAULT_MOMENTS_QUEUE_NAME, DEFAULT_RESTORE_QUEUE_NAME, DEFAULT_TASK_QUEUE_NAME,
    };
    use crate::config::{
        DEFAULT_CORS_ORIGINS, DEFAULT_MAX_UPLOAD_SIZE_MB, DEFAULT_OPENAI_COMPAT_LITELLM_ENABLED,
        DEFAULT_PROVIDER_VALIDATION_PUBLIC_HTTPS_ONLY, DEFAULT_RUST_RESTORE_EXECUTOR_ENABLED,
        DEFAULT_STORAGE_CLEANUP_OWNER_ENABLED, DEFAULT_STORAGE_PATH,
    };
    use crate::{
        BACKUP_CRON_SCHEDULER_DOMAIN, DIARY_CRON_SCHEDULER_DOMAIN, MOMENTS_CRON_SCHEDULER_DOMAIN,
    };

    #[test]
    fn runtime_metrics_report_mode_owner_and_route_family_counts() {
        let state = runtime_state_payload(RuntimeMode::ReadOnlyParity);
        let metrics = runtime_metrics_payload(RuntimeMode::ReadOnlyParity);

        assert_eq!(metrics.runtime_mode, "read_only_parity");
        assert_eq!(
            metrics.observability_dimensions,
            runtime_observability_dimensions()
        );
        assert_eq!(metrics.owner_modes.route_owner_mode, "read_only_parity");
        assert_eq!(metrics.owner_modes.job_owner_mode, "python");
        assert_eq!(
            metrics.owner_modes.scheduler_owner_mode,
            "python_current_with_rust_observation_targets"
        );
        assert_eq!(metrics.owner_modes.storage_owner_mode, "mixed");
        assert_eq!(
            metrics.owner_modes.rollback_mode,
            "python_rollback_available"
        );
        assert_eq!(metrics.owner_modes.python_fallback_usage, "present");
        assert_eq!(metrics.write_owner, "python");
        assert!(!metrics.production_write_allowed);
        assert_eq!(state.route_family_readiness.len(), 21);
        assert_eq!(
            metrics.route_family_counts.disabled
                + metrics.route_family_counts.shadow
                + metrics.route_family_counts.candidate_write
                + metrics.route_family_counts.rust_owner,
            state.route_family_readiness.len()
        );
        assert_eq!(metrics.route_family_counts.candidate_write, 17);
        assert_eq!(metrics.route_family_counts.shadow, 2);
        assert_eq!(metrics.route_family_counts.disabled, 1);
        assert_eq!(metrics.route_family_counts.rust_owner, 0);
        assert_eq!(metrics.expected_python_fallback_usage_route_count, 4);
        assert_eq!(metrics.unexpected_python_fallback_usage_route_count, 0);
        assert_eq!(
            metrics.unexpected_python_fallback_usage_status,
            "none_declared_by_route_contracts"
        );
        assert_eq!(
            metrics.unexpected_python_fallback_usage_stop_line,
            RUNTIME_UNEXPECTED_PYTHON_FALLBACK_USAGE_STOP_LINE
        );
        assert_eq!(
            metrics.job_queue_metrics.queues.len(),
            runtime_job_queue_metric_targets(&default_runtime_job_queue_metric_names()).len()
        );
        assert!(metrics.job_queue_metrics.queues.iter().any(|queue| {
            queue.domain == "python_taskiq_shared"
                && queue.queue_name == "taskiq"
                && queue.observation_status == "redis_not_configured"
        }));
        assert!(metrics.job_queue_metrics.queues.iter().any(|queue| {
            queue.domain == "restore_artifact_execute"
                && queue.queue_name == "rust-restore-artifact"
                && queue.processing_deadline_set_name.as_deref()
                    == Some("rust-restore-artifact-processing-deadline")
                && queue.dead_letter_queue_name.as_deref()
                    == Some("rust-restore-artifact-dead-letter")
                && queue
                    .retry_policy
                    .contains("3-attempt retry then restore dead-letter queue")
        }));
        assert!(metrics.job_queue_metrics.queues.iter().any(|queue| {
            queue.domain == "moments_publish_ai_reply"
                && queue.queue_name == "rust-moments-worker"
                && queue.processing_queue_name.as_deref() == Some("rust-moments-worker-processing")
                && queue.processing_deadline_set_name.as_deref()
                    == Some("rust-moments-worker-processing-deadline")
                && queue.dead_letter_queue_name.as_deref()
                    == Some("rust-moments-worker-dead-letter")
                && queue.retry_policy.contains("claim-cycle observation only")
        }));
        assert!(metrics.job_queue_metrics.queues.iter().any(|queue| {
            queue.domain == "diary_generation"
                && queue.queue_name == "rust-diary-worker"
                && queue.processing_queue_name.as_deref() == Some("rust-diary-worker-processing")
                && queue.processing_deadline_set_name.as_deref()
                    == Some("rust-diary-worker-processing-deadline")
                && queue.dead_letter_queue_name.as_deref() == Some("rust-diary-worker-dead-letter")
                && queue.retry_policy.contains("claim-cycle observation only")
        }));
        assert!(
            metrics
                .job_queue_metrics
                .stop_line
                .contains("do not prove Python TaskIQ shutdown")
        );
        assert_eq!(
            metrics.scheduler_metrics.scheduler_domains.len(),
            runtime_scheduler_metric_targets().len()
        );
        assert!(
            metrics
                .scheduler_metrics
                .scheduler_domains
                .iter()
                .any(|domain| {
                    domain.domain == BACKUP_CRON_SCHEDULER_DOMAIN
                        && domain.lock_key_pattern == "rust:scheduler-lock:backup_cron:*"
                        && domain.observation_status == "redis_not_configured"
                })
        );
        assert!(
            metrics
                .scheduler_metrics
                .scheduler_domains
                .iter()
                .any(|domain| {
                    domain.domain == MOMENTS_CRON_SCHEDULER_DOMAIN
                        && domain.lock_key_pattern == "rust:scheduler-lock:moments_cron:*"
                        && domain.observation_status == "redis_not_configured"
                })
        );
        assert!(
            metrics
                .scheduler_metrics
                .scheduler_domains
                .iter()
                .any(|domain| {
                    domain.domain == DIARY_CRON_SCHEDULER_DOMAIN
                        && domain.lock_key_pattern == "rust:scheduler-lock:diary_cron:*"
                        && domain.observation_status == "redis_not_configured"
                })
        );
        assert!(
            metrics
                .scheduler_metrics
                .stop_line
                .contains("do not prove Python TaskIQ scheduler shutdown")
        );
        assert_eq!(
            metrics.python_runtime_gates.gates.len(),
            python_runtime_gate_targets().len()
        );
        assert!(metrics.python_runtime_gates.gates.iter().any(|gate| {
            gate.gate == "PYTHON_RESTORE_WORKER_ENABLED"
                && gate.domain == "restore_artifact_execute"
                && !gate.requested_enabled
                && gate
                    .rust_replacement_surface
                    .contains("rust restore-worker owns default artifact execution")
                && gate
                    .shutdown_proof_status
                    .contains("no live drain or storage/artifact handoff proof")
        }));
        assert!(
            metrics
                .python_runtime_gates
                .stop_line
                .contains("do not prove containers are stopped")
        );
    }

    #[test]
    fn default_runtime_job_queue_metric_names_match_config_defaults() {
        assert_eq!(
            default_runtime_job_queue_metric_names(),
            RuntimeJobQueueMetricNames {
                task_queue_name: DEFAULT_TASK_QUEUE_NAME.to_string(),
                memory_writeback_queue_name: DEFAULT_MEMORY_WRITEBACK_QUEUE_NAME.to_string(),
                memory_rebuild_queue_name: DEFAULT_MEMORY_REBUILD_QUEUE_NAME.to_string(),
                export_queue_name: DEFAULT_EXPORT_QUEUE_NAME.to_string(),
                backup_queue_name: DEFAULT_BACKUP_QUEUE_NAME.to_string(),
                restore_queue_name: DEFAULT_RESTORE_QUEUE_NAME.to_string(),
                moments_queue_name: DEFAULT_MOMENTS_QUEUE_NAME.to_string(),
                moments_dead_letter_queue_name: DEFAULT_MOMENTS_DEAD_LETTER_QUEUE_NAME.to_string(),
                diary_queue_name: DEFAULT_DIARY_QUEUE_NAME.to_string(),
                diary_dead_letter_queue_name: DEFAULT_DIARY_DEAD_LETTER_QUEUE_NAME.to_string(),
                error_log_cleanup_queue_name: DEFAULT_ERROR_LOG_CLEANUP_QUEUE_NAME.to_string(),
                error_log_cleanup_dead_letter_queue_name:
                    DEFAULT_ERROR_LOG_CLEANUP_DEAD_LETTER_QUEUE_NAME.to_string(),
            }
        );
    }

    #[test]
    fn runtime_metrics_track_candidate_write_ownership_surfaces() {
        let metrics = runtime_metrics_payload(RuntimeMode::CandidateWrite);

        assert_eq!(metrics.runtime_mode, "candidate_write");
        assert_eq!(metrics.write_owner, "hybrid");
        assert!(metrics.production_write_allowed);
        assert_eq!(metrics.ownership_surface_counts.rust, 9);
        assert_eq!(metrics.ownership_surface_counts.python, 0);
        assert_eq!(metrics.ownership_surface_counts.hybrid, 0);
        assert_eq!(metrics.python_fallback_usage_route_count, 4);
        assert_eq!(metrics.expected_python_fallback_usage_route_count, 4);
        assert_eq!(metrics.unexpected_python_fallback_usage_route_count, 0);
        assert_eq!(
            metrics.unexpected_python_fallback_usage_status,
            "none_declared_by_route_contracts"
        );
    }

    #[test]
    fn runtime_observability_dimensions_are_centralized_truth() {
        assert_eq!(
            runtime_observability_dimensions(),
            RuntimeObservabilityDimensions {
                route_owner_mode: RUNTIME_ROUTE_OWNER_MODE,
                job_owner_mode: RUNTIME_JOB_OWNER_MODE,
                scheduler_owner_mode: RUNTIME_SCHEDULER_OWNER_MODE,
                storage_owner_mode: RUNTIME_STORAGE_OWNER_MODE,
                rollback_mode: RUNTIME_ROLLBACK_MODE,
                python_fallback_usage: RUNTIME_PYTHON_FALLBACK_USAGE,
            }
        );
    }

    #[test]
    fn runtime_owner_mode_summary_exposes_current_owner_values_without_transfer_claims() {
        let readiness = runtime_route_family_readiness();
        let ownership_surfaces = crate::runtime_state_ownership_surfaces(true);
        let summary = runtime_owner_mode_summary(
            RuntimeMode::CandidateWrite,
            &ownership_surfaces,
            &readiness,
            19,
        );

        assert_eq!(summary.route_owner_mode, "candidate_write");
        assert_eq!(summary.job_owner_mode, "rust");
        assert_eq!(
            summary.scheduler_owner_mode,
            "python_current_with_rust_observation_targets"
        );
        assert_eq!(summary.storage_owner_mode, "mixed");
        assert_eq!(summary.rollback_mode, "python_rollback_available");
        assert_eq!(summary.python_fallback_usage, "present");
    }

    #[test]
    fn runtime_state_payload_exposes_explicit_storage_owner_field() {
        let payload = runtime_state_payload(RuntimeMode::CandidateWrite);
        let export_trigger = payload
            .route_family_readiness
            .iter()
            .find(|route| route.route_family == "/api/v1/data export trigger + download")
            .expect("export trigger/download readiness should exist");
        let backup_trigger = payload
            .route_family_readiness
            .iter()
            .find(|route| route.route_family == "/api/v1/data backup trigger")
            .expect("backup trigger readiness should exist");

        assert_eq!(export_trigger.storage_owner, "Python");
        assert_eq!(backup_trigger.storage_owner, "Python");
        assert_eq!(
            RUNTIME_STORAGE_OWNER_MODE,
            "route_family_readiness.storage_owner"
        );
    }

    #[test]
    fn runtime_state_payload_exposes_python_fallback_usage_routes() {
        let payload = runtime_state_payload(RuntimeMode::CandidateWrite);

        assert_eq!(payload.python_fallback_usage_routes.len(), 4);
        assert_eq!(payload.python_fallback_usage_route_count, 4);
        assert_eq!(payload.expected_python_fallback_usage_routes.len(), 4);
        assert_eq!(payload.expected_python_fallback_usage_route_count, 4);
        assert_eq!(payload.unexpected_python_fallback_usage_routes.len(), 0);
        assert_eq!(payload.unexpected_python_fallback_usage_route_count, 0);
        assert_eq!(
            payload.unexpected_python_fallback_usage_status,
            "none_declared_by_route_contracts"
        );
        assert_eq!(
            payload.unexpected_python_fallback_usage_stop_line,
            RUNTIME_UNEXPECTED_PYTHON_FALLBACK_USAGE_STOP_LINE
        );
        assert_eq!(payload.owner_modes.route_owner_mode, "candidate_write");
        assert_eq!(payload.owner_modes.job_owner_mode, "rust");
        assert_eq!(
            payload.owner_modes.scheduler_owner_mode,
            "python_current_with_rust_observation_targets"
        );
        assert_eq!(payload.owner_modes.storage_owner_mode, "mixed");
        assert_eq!(
            payload.owner_modes.rollback_mode,
            "python_rollback_available"
        );
        assert_eq!(payload.owner_modes.python_fallback_usage, "present");
        assert!(
            payload
                .python_fallback_usage_routes
                .contains(&"/api/v1/data backup public-read GET family".to_string())
        );
        assert!(
            payload
                .python_fallback_usage_routes
                .contains(&"/api/v1/data export trigger + download".to_string())
        );
    }

    #[test]
    fn runtime_route_family_readiness_keeps_media_retired_python_rollback_boundary_visible() {
        let media = runtime_route_family_readiness()
            .into_iter()
            .find(|route| route.route_family == "/api/v1/media")
            .expect("media readiness should exist");

        assert_eq!(media.readiness, "candidate_write");
        assert!(media.traffic_owner.contains("Rust-owned route-family"));
        assert!(
            media
                .traffic_owner
                .contains("no mounted Python media rollback target")
        );
        assert!(
            media
                .db_write_owner
                .contains("public upload MediaAsset create")
        );
        assert!(
            media
                .db_write_owner
                .contains("public delete MediaAsset delete")
        );
        assert!(
            media
                .storage_owner
                .contains("Rust route-scoped user media upload/delete file effects")
        );
        assert!(
            media
                .rollback_target
                .contains("No Python media rollback target")
        );
        assert!(
            media
                .stop_line
                .contains("not generated-image runtime ownership")
        );
        assert!(
            media
                .stop_line
                .contains("not media auto-tag/Vision side-effect ownership")
        );
        assert!(
            media
                .stop_line
                .contains("not broad storage/artifact handoff")
        );
        assert!(
            media
                .stop_line
                .contains("not route-family-complete /api/v1/media cutover")
        );
        assert!(media.stop_line.contains("not broad /api cutover"));
        assert!(media.stop_line.contains("not Python retirement"));
    }

    #[test]
    fn default_runtime_production_config_summary_matches_config_defaults() {
        let summary = default_runtime_production_config_summary();

        assert_eq!(
            summary,
            RuntimeProductionConfigSummary {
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
                auth_config: RuntimeAuthConfigSummary {
                    jwt_algorithm: crate::config::DEFAULT_JWT_ALGORITHM.to_string(),
                    access_ttl_minutes: crate::config::DEFAULT_JWT_ACCESS_TTL_MINUTES,
                    refresh_ttl_days: crate::config::DEFAULT_JWT_REFRESH_TTL_DAYS,
                    bcrypt_cost: crate::config::DEFAULT_BCRYPT_COST,
                },
                provider_validation_public_https_only:
                    DEFAULT_PROVIDER_VALIDATION_PUBLIC_HTTPS_ONLY,
                openai_compat_litellm_enabled: DEFAULT_OPENAI_COMPAT_LITELLM_ENABLED,
                runtime_queue_names: RuntimeQueueConfigSummary::from(
                    default_runtime_job_queue_metric_names(),
                ),
            }
        );
    }
}
