use serde::{Deserialize, Serialize};
use uuid::Uuid;

use crate::backend_runtime::BackendBackupStartRequest;
use crate::scheduler_domains::BACKUP_CRON_SCHEDULER_DOMAIN;
use crate::scheduler_lock::{
    SchedulerLease, SchedulerLeaseBuildError, SchedulerLeaseDecision, SchedulerLeaseRequest,
    build_scheduler_lease_request,
};
pub const BACKUP_CRON_SCHEDULE_STOP_LINE: &str =
    "Backup scheduling dispatches only after the Redis scheduler lease is acquired.";

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BackupCronSchedulePlan {
    pub target_date: String,
    pub scheduler_owner_id: String,
    pub lease_request: SchedulerLeaseRequest,
    pub starts: Vec<BackupCronUserStartPlan>,
    pub stop_line: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BackupCronUserStartPlan {
    pub user_id: Uuid,
    pub idempotency_key: String,
    pub request: BackendBackupStartRequest,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BackupCronLeaseGatedDispatchPlan {
    pub target_date: String,
    pub scheduler_owner_id: String,
    pub lease_decision: SchedulerLeaseDecision,
    pub dispatch_allowed: bool,
    pub starts: Vec<BackupCronUserStartPlan>,
    pub stop_line: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum BackupCronSchedulePlanError {
    EmptyTargetDate,
    SchedulerLease(SchedulerLeaseBuildError),
    LeaseMismatch,
}

impl From<SchedulerLeaseBuildError> for BackupCronSchedulePlanError {
    fn from(error: SchedulerLeaseBuildError) -> Self {
        Self::SchedulerLease(error)
    }
}

pub fn build_backup_cron_schedule_plan(
    active_user_ids: impl IntoIterator<Item = Uuid>,
    target_date: impl Into<String>,
    scheduler_owner_id: impl Into<String>,
    run_at_epoch_ms: i64,
    lease_ttl_ms: i64,
) -> Result<BackupCronSchedulePlan, BackupCronSchedulePlanError> {
    let target_date = target_date.into();
    if target_date.trim().is_empty() {
        return Err(BackupCronSchedulePlanError::EmptyTargetDate);
    }
    let scheduler_owner_id = scheduler_owner_id.into();
    let schedule_key = backup_cron_schedule_key(&target_date);
    let lease_request = build_scheduler_lease_request(
        BACKUP_CRON_SCHEDULER_DOMAIN,
        schedule_key,
        scheduler_owner_id.clone(),
        run_at_epoch_ms,
        lease_ttl_ms,
    )?;
    let starts = active_user_ids
        .into_iter()
        .map(|user_id| build_backup_cron_user_start_plan(user_id, &target_date))
        .collect();

    Ok(BackupCronSchedulePlan {
        target_date,
        scheduler_owner_id,
        lease_request,
        starts,
        stop_line: BACKUP_CRON_SCHEDULE_STOP_LINE,
    })
}

pub fn backup_cron_schedule_key(target_date: &str) -> String {
    format!("backup:{target_date}")
}

pub fn build_backup_cron_lease_gated_dispatch_plan(
    schedule_plan: &BackupCronSchedulePlan,
    lease_decision: SchedulerLeaseDecision,
) -> Result<BackupCronLeaseGatedDispatchPlan, BackupCronSchedulePlanError> {
    let (dispatch_allowed, starts) = match &lease_decision {
        SchedulerLeaseDecision::Acquired { lease } => {
            validate_acquired_lease_matches_schedule_plan(schedule_plan, lease)?;
            (true, schedule_plan.starts.clone())
        }
        SchedulerLeaseDecision::DuplicateSuppressed { .. }
        | SchedulerLeaseDecision::ExpiredCanRetry { .. }
        | SchedulerLeaseDecision::ObservationMismatch { .. } => (false, Vec::new()),
    };

    Ok(BackupCronLeaseGatedDispatchPlan {
        target_date: schedule_plan.target_date.clone(),
        scheduler_owner_id: schedule_plan.scheduler_owner_id.clone(),
        lease_decision,
        dispatch_allowed,
        starts,
        stop_line: BACKUP_CRON_SCHEDULE_STOP_LINE,
    })
}

fn build_backup_cron_user_start_plan(user_id: Uuid, target_date: &str) -> BackupCronUserStartPlan {
    BackupCronUserStartPlan {
        user_id,
        idempotency_key: format!("backup_cron:{target_date}:{user_id}"),
        request: BackendBackupStartRequest {
            user_id,
            target_date: target_date.to_string(),
        },
    }
}

fn validate_acquired_lease_matches_schedule_plan(
    schedule_plan: &BackupCronSchedulePlan,
    lease: &SchedulerLease,
) -> Result<(), BackupCronSchedulePlanError> {
    if lease.domain == schedule_plan.lease_request.domain
        && lease.schedule_key == schedule_plan.lease_request.schedule_key
        && lease.owner_id == schedule_plan.lease_request.owner_id
        && lease.run_at_epoch_ms == schedule_plan.lease_request.run_at_epoch_ms
    {
        Ok(())
    } else {
        Err(BackupCronSchedulePlanError::LeaseMismatch)
    }
}
