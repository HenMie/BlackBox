use serde::{Deserialize, Serialize};
use uuid::Uuid;

pub const ERROR_LOG_CLEANUP_TASK_NAME: &str = "app.services.error_log:cleanup_error_logs_task";
pub const ERROR_LOG_CLEANUP_RUNTIME_DOMAIN: &str = "maintenance_error_log_cleanup";
pub const ERROR_LOG_CLEANUP_PLAN_STOP_LINE: &str =
    "Error-log cleanup validates retention and executes through the Rust maintenance queue.";

pub const ERROR_LOG_CLEANUP_EXECUTE_TASK_NAME: &str = "rust.maintenance.error_log_cleanup.execute";
pub const ERROR_LOG_CLEANUP_QUEUE_NAME: &str = "rust-maintenance-error-log-cleanup";
pub const ERROR_LOG_CLEANUP_DEAD_LETTER_QUEUE_NAME: &str =
    "rust-maintenance-error-log-cleanup-dead-letter";
pub const ERROR_LOG_CLEANUP_MAX_ATTEMPTS: u32 = 3;
pub const ERROR_LOG_CLEANUP_VISIBILITY_TIMEOUT_MS: i64 = 300_000;
pub const ERROR_LOG_CLEANUP_RETRY_DELAY_MS: i64 = 60_000;

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ErrorLogCleanupPlan {
    pub retention_days: i32,
    pub requested_at_epoch_seconds: i64,
    pub cutoff_epoch_seconds: i64,
    pub delete_sql: &'static str,
    pub task_name: &'static str,
    pub runtime_domain: &'static str,
    pub stop_line: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ErrorLogCleanupTaskPayloadPlan {
    pub task_name: &'static str,
    pub retention_days: i32,
    pub queue_kind: &'static str,
    pub stop_line: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ErrorLogCleanupExecuteTask {
    pub retention_days: i32,
    pub requested_at_epoch_seconds: i64,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ErrorLogCleanupRuntimeMessagePlan {
    pub domain: &'static str,
    pub queue_name: &'static str,
    pub dead_letter_queue_name: &'static str,
    pub task_name: &'static str,
    pub idempotency_key: String,
    pub max_attempts: u32,
    pub visibility_timeout_ms: i64,
    pub retry_delay_ms: i64,
    pub payload: ErrorLogCleanupExecuteTask,
    pub stop_line: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ErrorLogCleanupTaskEnvelope {
    pub task_id: Uuid,
    pub task_name: String,
    pub kwargs: ErrorLogCleanupExecuteTask,
    #[serde(default)]
    pub attempts: u32,
    #[serde(default = "default_error_log_cleanup_max_attempts")]
    pub max_attempts: u32,
    #[serde(default)]
    pub last_error: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case")]
pub enum ErrorLogCleanupFailureDisposition {
    Retry(ErrorLogCleanupTaskEnvelope),
    DeadLetter(ErrorLogCleanupTaskEnvelope),
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ErrorLogCleanupResultPlan {
    pub deleted_count: u64,
    pub response_status: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ErrorLogCleanupPlanError {
    RetentionDaysOutOfRange,
    InvalidRequestedAt,
    UnexpectedTaskName,
    InvalidAttemptBudget,
}

fn default_error_log_cleanup_max_attempts() -> u32 {
    ERROR_LOG_CLEANUP_MAX_ATTEMPTS
}

pub fn build_error_log_cleanup_plan(
    retention_days: i32,
    requested_at_epoch_seconds: i64,
) -> Result<ErrorLogCleanupPlan, ErrorLogCleanupPlanError> {
    validate_error_log_cleanup_retention_days(retention_days)?;
    if requested_at_epoch_seconds < 0 {
        return Err(ErrorLogCleanupPlanError::InvalidRequestedAt);
    }
    let retention_seconds = i64::from(retention_days) * 24 * 60 * 60;
    let cutoff_epoch_seconds = requested_at_epoch_seconds.saturating_sub(retention_seconds);

    Ok(ErrorLogCleanupPlan {
        retention_days,
        requested_at_epoch_seconds,
        cutoff_epoch_seconds,
        delete_sql: error_log_cleanup_delete_sql(),
        task_name: ERROR_LOG_CLEANUP_TASK_NAME,
        runtime_domain: ERROR_LOG_CLEANUP_RUNTIME_DOMAIN,
        stop_line: ERROR_LOG_CLEANUP_PLAN_STOP_LINE,
    })
}

pub fn build_error_log_cleanup_task_payload_plan(
    retention_days: i32,
) -> Result<ErrorLogCleanupTaskPayloadPlan, ErrorLogCleanupPlanError> {
    validate_error_log_cleanup_retention_days(retention_days)?;

    Ok(ErrorLogCleanupTaskPayloadPlan {
        task_name: ERROR_LOG_CLEANUP_TASK_NAME,
        retention_days,
        queue_kind: "maintenance_error_log_cleanup",
        stop_line: ERROR_LOG_CLEANUP_PLAN_STOP_LINE,
    })
}

pub fn build_error_log_cleanup_runtime_message_plan(
    retention_days: i32,
    requested_at_epoch_seconds: i64,
) -> Result<ErrorLogCleanupRuntimeMessagePlan, ErrorLogCleanupPlanError> {
    validate_error_log_cleanup_retention_days(retention_days)?;
    if requested_at_epoch_seconds < 0 {
        return Err(ErrorLogCleanupPlanError::InvalidRequestedAt);
    }

    Ok(ErrorLogCleanupRuntimeMessagePlan {
        domain: ERROR_LOG_CLEANUP_RUNTIME_DOMAIN,
        queue_name: ERROR_LOG_CLEANUP_QUEUE_NAME,
        dead_letter_queue_name: ERROR_LOG_CLEANUP_DEAD_LETTER_QUEUE_NAME,
        task_name: ERROR_LOG_CLEANUP_EXECUTE_TASK_NAME,
        idempotency_key: format!(
            "maintenance_error_log_cleanup:{retention_days}:{requested_at_epoch_seconds}"
        ),
        max_attempts: ERROR_LOG_CLEANUP_MAX_ATTEMPTS,
        visibility_timeout_ms: ERROR_LOG_CLEANUP_VISIBILITY_TIMEOUT_MS,
        retry_delay_ms: ERROR_LOG_CLEANUP_RETRY_DELAY_MS,
        payload: ErrorLogCleanupExecuteTask {
            retention_days,
            requested_at_epoch_seconds,
        },
        stop_line: ERROR_LOG_CLEANUP_PLAN_STOP_LINE,
    })
}

pub fn build_error_log_cleanup_task_envelope(
    retention_days: i32,
    requested_at_epoch_seconds: i64,
) -> Result<ErrorLogCleanupTaskEnvelope, ErrorLogCleanupPlanError> {
    Ok(ErrorLogCleanupTaskEnvelope {
        task_id: Uuid::new_v4(),
        task_name: ERROR_LOG_CLEANUP_EXECUTE_TASK_NAME.to_string(),
        kwargs: build_error_log_cleanup_runtime_message_plan(
            retention_days,
            requested_at_epoch_seconds,
        )?
        .payload,
        attempts: 0,
        max_attempts: ERROR_LOG_CLEANUP_MAX_ATTEMPTS,
        last_error: None,
    })
}

pub fn parse_error_log_cleanup_task_envelope(
    raw_payload: &str,
) -> Result<ErrorLogCleanupExecuteTask, ErrorLogCleanupPlanError> {
    let envelope: ErrorLogCleanupTaskEnvelope = serde_json::from_str(raw_payload)
        .map_err(|_| ErrorLogCleanupPlanError::UnexpectedTaskName)?;
    if envelope.task_name != ERROR_LOG_CLEANUP_EXECUTE_TASK_NAME {
        return Err(ErrorLogCleanupPlanError::UnexpectedTaskName);
    }
    validate_error_log_cleanup_attempt_budget(envelope.attempts, envelope.max_attempts)?;
    validate_error_log_cleanup_retention_days(envelope.kwargs.retention_days)?;
    if envelope.kwargs.requested_at_epoch_seconds < 0 {
        return Err(ErrorLogCleanupPlanError::InvalidRequestedAt);
    }
    Ok(envelope.kwargs)
}

pub fn parse_error_log_cleanup_task_envelope_full(
    raw_payload: &str,
) -> Result<ErrorLogCleanupTaskEnvelope, ErrorLogCleanupPlanError> {
    let envelope: ErrorLogCleanupTaskEnvelope = serde_json::from_str(raw_payload)
        .map_err(|_| ErrorLogCleanupPlanError::UnexpectedTaskName)?;
    validate_error_log_cleanup_task_envelope(&envelope)?;
    Ok(envelope)
}

pub fn validate_error_log_cleanup_task_envelope(
    envelope: &ErrorLogCleanupTaskEnvelope,
) -> Result<(), ErrorLogCleanupPlanError> {
    if envelope.task_name != ERROR_LOG_CLEANUP_EXECUTE_TASK_NAME {
        return Err(ErrorLogCleanupPlanError::UnexpectedTaskName);
    }
    validate_error_log_cleanup_attempt_budget(envelope.attempts, envelope.max_attempts)?;
    validate_error_log_cleanup_retention_days(envelope.kwargs.retention_days)?;
    if envelope.kwargs.requested_at_epoch_seconds < 0 {
        return Err(ErrorLogCleanupPlanError::InvalidRequestedAt);
    }
    Ok(())
}

pub fn materialize_error_log_cleanup_failure_disposition(
    mut envelope: ErrorLogCleanupTaskEnvelope,
    error: impl Into<String>,
) -> Result<ErrorLogCleanupFailureDisposition, ErrorLogCleanupPlanError> {
    validate_error_log_cleanup_task_envelope(&envelope)?;
    envelope.attempts = envelope.attempts.saturating_add(1);
    validate_error_log_cleanup_attempt_budget(envelope.attempts, envelope.max_attempts)?;
    envelope.last_error = Some(error.into().chars().take(500).collect());

    if envelope.attempts >= envelope.max_attempts {
        Ok(ErrorLogCleanupFailureDisposition::DeadLetter(envelope))
    } else {
        Ok(ErrorLogCleanupFailureDisposition::Retry(envelope))
    }
}

pub fn materialize_error_log_cleanup_result(deleted_count: u64) -> ErrorLogCleanupResultPlan {
    ErrorLogCleanupResultPlan {
        deleted_count,
        response_status: "cleanup_completed",
    }
}

pub fn validate_error_log_cleanup_retention_days(
    retention_days: i32,
) -> Result<(), ErrorLogCleanupPlanError> {
    if !(1..=365).contains(&retention_days) {
        return Err(ErrorLogCleanupPlanError::RetentionDaysOutOfRange);
    }
    Ok(())
}

pub fn validate_error_log_cleanup_attempt_budget(
    attempts: u32,
    max_attempts: u32,
) -> Result<(), ErrorLogCleanupPlanError> {
    if max_attempts == 0 || attempts > max_attempts {
        return Err(ErrorLogCleanupPlanError::InvalidAttemptBudget);
    }
    Ok(())
}

pub fn error_log_cleanup_delete_sql() -> &'static str {
    "DELETE FROM error_logs WHERE created_at < $1"
}
