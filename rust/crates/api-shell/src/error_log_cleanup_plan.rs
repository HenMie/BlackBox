use serde::{Deserialize, Serialize};
use uuid::Uuid;

pub const ERROR_LOG_CLEANUP_TASK_NAME: &str = "app.services.error_log:cleanup_error_logs_task";
pub const ERROR_LOG_CLEANUP_RUNTIME_DOMAIN: &str = "maintenance_error_log_cleanup";
pub const ERROR_LOG_CLEANUP_PLAN_STOP_LINE: &str = "Error-log cleanup plan is Phase 2 prep only: it materializes Rust-side retention validation, cutoff/delete SQL shape, task payload identity, and result response semantics, and now shares the same payload contract used by the Rust cleanup trigger/worker candidate path, but it does not by itself prove production stop-consuming for the Python TaskIQ cleanup worker, scheduler ownership transfer, broad admin ownership, or Python retirement.";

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
        queue_kind: "taskiq_compatible_payload",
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

#[cfg(test)]
mod tests {
    use super::{
        ERROR_LOG_CLEANUP_DEAD_LETTER_QUEUE_NAME, ERROR_LOG_CLEANUP_EXECUTE_TASK_NAME,
        ERROR_LOG_CLEANUP_MAX_ATTEMPTS, ERROR_LOG_CLEANUP_PLAN_STOP_LINE,
        ERROR_LOG_CLEANUP_QUEUE_NAME, ERROR_LOG_CLEANUP_RETRY_DELAY_MS,
        ERROR_LOG_CLEANUP_RUNTIME_DOMAIN, ERROR_LOG_CLEANUP_TASK_NAME,
        ERROR_LOG_CLEANUP_VISIBILITY_TIMEOUT_MS, ErrorLogCleanupPlanError,
        build_error_log_cleanup_plan, build_error_log_cleanup_runtime_message_plan,
        build_error_log_cleanup_task_envelope, build_error_log_cleanup_task_payload_plan,
        error_log_cleanup_delete_sql, materialize_error_log_cleanup_failure_disposition,
        materialize_error_log_cleanup_result, parse_error_log_cleanup_task_envelope,
        parse_error_log_cleanup_task_envelope_full, validate_error_log_cleanup_attempt_budget,
        validate_error_log_cleanup_retention_days,
    };

    #[test]
    fn cleanup_plan_validates_retention_range_like_public_admin_handler() {
        validate_error_log_cleanup_retention_days(1).expect("minimum retention should pass");
        validate_error_log_cleanup_retention_days(365).expect("maximum retention should pass");
        assert_eq!(
            validate_error_log_cleanup_retention_days(0).unwrap_err(),
            ErrorLogCleanupPlanError::RetentionDaysOutOfRange
        );
        assert_eq!(
            validate_error_log_cleanup_retention_days(366).unwrap_err(),
            ErrorLogCleanupPlanError::RetentionDaysOutOfRange
        );
    }

    #[test]
    fn cleanup_plan_materializes_cutoff_and_delete_shape_without_executing_sql() {
        let plan = build_error_log_cleanup_plan(30, 1_700_000_000).expect("plan should build");

        assert_eq!(plan.retention_days, 30);
        assert_eq!(plan.requested_at_epoch_seconds, 1_700_000_000);
        assert_eq!(plan.cutoff_epoch_seconds, 1_697_408_000);
        assert_eq!(plan.delete_sql, error_log_cleanup_delete_sql());
        assert_eq!(plan.task_name, ERROR_LOG_CLEANUP_TASK_NAME);
        assert_eq!(plan.runtime_domain, ERROR_LOG_CLEANUP_RUNTIME_DOMAIN);
        assert_eq!(plan.stop_line, ERROR_LOG_CLEANUP_PLAN_STOP_LINE);
        assert!(
            plan.delete_sql
                .contains("DELETE FROM error_logs WHERE created_at < $1")
        );
    }

    #[test]
    fn cleanup_plan_rejects_invalid_request_time() {
        assert_eq!(
            build_error_log_cleanup_plan(30, -1).unwrap_err(),
            ErrorLogCleanupPlanError::InvalidRequestedAt
        );
    }

    #[test]
    fn task_payload_plan_preserves_taskiq_identity_without_queueing_work() {
        let payload =
            build_error_log_cleanup_task_payload_plan(45).expect("payload plan should build");

        assert_eq!(payload.task_name, ERROR_LOG_CLEANUP_TASK_NAME);
        assert_eq!(payload.retention_days, 45);
        assert_eq!(payload.queue_kind, "taskiq_compatible_payload");
        assert_eq!(payload.stop_line, ERROR_LOG_CLEANUP_PLAN_STOP_LINE);
    }

    #[test]
    fn cleanup_result_plan_matches_python_deleted_count_semantics() {
        let result = materialize_error_log_cleanup_result(17);

        assert_eq!(result.deleted_count, 17);
        assert_eq!(result.response_status, "cleanup_completed");
    }

    #[test]
    fn runtime_message_plan_declares_queue_retry_visibility_and_idempotency() {
        let plan = build_error_log_cleanup_runtime_message_plan(30, 1_700_000_000)
            .expect("runtime message plan should build");

        assert_eq!(plan.domain, ERROR_LOG_CLEANUP_RUNTIME_DOMAIN);
        assert_eq!(plan.queue_name, ERROR_LOG_CLEANUP_QUEUE_NAME);
        assert_eq!(
            plan.dead_letter_queue_name,
            ERROR_LOG_CLEANUP_DEAD_LETTER_QUEUE_NAME
        );
        assert_eq!(plan.task_name, ERROR_LOG_CLEANUP_EXECUTE_TASK_NAME);
        assert_eq!(plan.max_attempts, ERROR_LOG_CLEANUP_MAX_ATTEMPTS);
        assert_eq!(
            plan.visibility_timeout_ms,
            ERROR_LOG_CLEANUP_VISIBILITY_TIMEOUT_MS
        );
        assert_eq!(plan.retry_delay_ms, ERROR_LOG_CLEANUP_RETRY_DELAY_MS);
        assert_eq!(plan.payload.retention_days, 30);
        assert_eq!(plan.payload.requested_at_epoch_seconds, 1_700_000_000);
        assert_eq!(
            plan.idempotency_key,
            "maintenance_error_log_cleanup:30:1700000000"
        );
    }

    #[test]
    fn runtime_task_envelope_round_trips_and_rejects_wrong_task_name() {
        let envelope = build_error_log_cleanup_task_envelope(45, 1_700_000_000)
            .expect("task envelope should build");
        assert_eq!(envelope.task_name, ERROR_LOG_CLEANUP_EXECUTE_TASK_NAME);
        assert_eq!(envelope.kwargs.retention_days, 45);
        assert_eq!(envelope.attempts, 0);
        assert_eq!(envelope.max_attempts, ERROR_LOG_CLEANUP_MAX_ATTEMPTS);

        let raw = serde_json::to_string(&envelope).expect("envelope should serialize");
        let parsed =
            parse_error_log_cleanup_task_envelope(&raw).expect("valid envelope should parse");
        assert_eq!(parsed, envelope.kwargs);
        let parsed_full = parse_error_log_cleanup_task_envelope_full(&raw)
            .expect("valid envelope should parse with attempt metadata");
        assert_eq!(parsed_full, envelope);

        let wrong_task = raw.replace(
            ERROR_LOG_CLEANUP_EXECUTE_TASK_NAME,
            ERROR_LOG_CLEANUP_TASK_NAME,
        );
        assert_eq!(
            parse_error_log_cleanup_task_envelope(&wrong_task).unwrap_err(),
            ErrorLogCleanupPlanError::UnexpectedTaskName
        );
    }

    #[test]
    fn runtime_task_envelope_validates_attempt_budget() {
        validate_error_log_cleanup_attempt_budget(0, 1).expect("empty attempt history is valid");
        validate_error_log_cleanup_attempt_budget(1, 1).expect("final attempt is valid");
        assert_eq!(
            validate_error_log_cleanup_attempt_budget(0, 0).unwrap_err(),
            ErrorLogCleanupPlanError::InvalidAttemptBudget
        );
        assert_eq!(
            validate_error_log_cleanup_attempt_budget(2, 1).unwrap_err(),
            ErrorLogCleanupPlanError::InvalidAttemptBudget
        );
    }

    #[test]
    fn runtime_task_failure_disposition_retries_then_dead_letters() {
        let envelope = build_error_log_cleanup_task_envelope(30, 1_700_000_000)
            .expect("task envelope should build");

        let retry = materialize_error_log_cleanup_failure_disposition(envelope, "transient")
            .expect("first failure should classify");
        let retry_envelope = match retry {
            super::ErrorLogCleanupFailureDisposition::Retry(envelope) => envelope,
            super::ErrorLogCleanupFailureDisposition::DeadLetter(_) => {
                panic!("first failure should retry")
            }
        };
        assert_eq!(retry_envelope.attempts, 1);
        assert_eq!(retry_envelope.last_error.as_deref(), Some("transient"));

        let retry = materialize_error_log_cleanup_failure_disposition(retry_envelope, "again")
            .expect("second failure should classify");
        let retry_envelope = match retry {
            super::ErrorLogCleanupFailureDisposition::Retry(envelope) => envelope,
            super::ErrorLogCleanupFailureDisposition::DeadLetter(_) => {
                panic!("second failure should retry")
            }
        };
        assert_eq!(retry_envelope.attempts, 2);

        let dead = materialize_error_log_cleanup_failure_disposition(retry_envelope, "permanent")
            .expect("third failure should classify");
        match dead {
            super::ErrorLogCleanupFailureDisposition::DeadLetter(envelope) => {
                assert_eq!(envelope.attempts, ERROR_LOG_CLEANUP_MAX_ATTEMPTS);
                assert_eq!(envelope.last_error.as_deref(), Some("permanent"));
            }
            super::ErrorLogCleanupFailureDisposition::Retry(_) => {
                panic!("third failure should dead-letter")
            }
        }
    }

    #[test]
    fn stop_line_keeps_runtime_nonclaims_explicit() {
        assert!(ERROR_LOG_CLEANUP_PLAN_STOP_LINE.contains("Phase 2 prep only"));
        assert!(
            ERROR_LOG_CLEANUP_PLAN_STOP_LINE.contains("Rust cleanup trigger/worker candidate path")
        );
        assert!(
            ERROR_LOG_CLEANUP_PLAN_STOP_LINE
                .contains("does not by itself prove production stop-consuming")
        );
        assert!(ERROR_LOG_CLEANUP_PLAN_STOP_LINE.contains("scheduler ownership transfer"));
        assert!(ERROR_LOG_CLEANUP_PLAN_STOP_LINE.contains("Python retirement"));
    }
}
