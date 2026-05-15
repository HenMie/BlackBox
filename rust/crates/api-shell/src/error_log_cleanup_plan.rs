use serde::{Deserialize, Serialize};

pub const ERROR_LOG_CLEANUP_TASK_NAME: &str = "app.services.error_log:cleanup_error_logs_task";
pub const ERROR_LOG_CLEANUP_RUNTIME_DOMAIN: &str = "maintenance_error_log_cleanup";
pub const ERROR_LOG_CLEANUP_PLAN_STOP_LINE: &str = "Error-log cleanup plan is Phase 2 prep only: it materializes Rust-side retention validation, cutoff/delete SQL shape, task payload identity, and result response semantics, but it does not replace the Python TaskIQ cleanup worker, execute DELETE statements in production, enqueue through the reliable queue, prove retry/dead-letter behavior, transfer maintenance cleanup runtime ownership, or retire Python.";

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
pub struct ErrorLogCleanupResultPlan {
    pub deleted_count: u64,
    pub response_status: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ErrorLogCleanupPlanError {
    RetentionDaysOutOfRange,
    InvalidRequestedAt,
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

pub fn error_log_cleanup_delete_sql() -> &'static str {
    "DELETE FROM error_logs WHERE created_at < $1"
}

#[cfg(test)]
mod tests {
    use super::{
        ERROR_LOG_CLEANUP_PLAN_STOP_LINE, ERROR_LOG_CLEANUP_RUNTIME_DOMAIN,
        ERROR_LOG_CLEANUP_TASK_NAME, ErrorLogCleanupPlanError, build_error_log_cleanup_plan,
        build_error_log_cleanup_task_payload_plan, error_log_cleanup_delete_sql,
        materialize_error_log_cleanup_result, validate_error_log_cleanup_retention_days,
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
    fn stop_line_keeps_runtime_nonclaims_explicit() {
        assert!(ERROR_LOG_CLEANUP_PLAN_STOP_LINE.contains("Phase 2 prep only"));
        assert!(
            ERROR_LOG_CLEANUP_PLAN_STOP_LINE
                .contains("does not replace the Python TaskIQ cleanup worker")
        );
        assert!(
            ERROR_LOG_CLEANUP_PLAN_STOP_LINE.contains("execute DELETE statements in production")
        );
        assert!(
            ERROR_LOG_CLEANUP_PLAN_STOP_LINE
                .contains("transfer maintenance cleanup runtime ownership")
        );
        assert!(ERROR_LOG_CLEANUP_PLAN_STOP_LINE.contains("retire Python"));
    }
}
