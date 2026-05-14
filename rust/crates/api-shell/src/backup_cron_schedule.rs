use serde::{Deserialize, Serialize};
use uuid::Uuid;

use crate::candidate_write::CandidateBackupStartRequest;
use crate::scheduler_lock::{
    SchedulerLeaseBuildError, SchedulerLeaseRequest, build_scheduler_lease_request,
};

pub const BACKUP_CRON_SCHEDULER_DOMAIN: &str = "backup_cron";
pub const BACKUP_CRON_SCHEDULE_STOP_LINE: &str = "Backup cron schedule plan is Phase 2 prep only: it materializes Rust-side candidate backup-start requests plus scheduler lease input, but it does not query active users, write AsyncJob rows, enqueue backup workers, replace Python TaskIQ scheduler, prove live duplicate suppression, transfer backup artifact ownership, or retire Python.";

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
    pub request: CandidateBackupStartRequest,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum BackupCronSchedulePlanError {
    EmptyTargetDate,
    SchedulerLease(SchedulerLeaseBuildError),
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

fn build_backup_cron_user_start_plan(user_id: Uuid, target_date: &str) -> BackupCronUserStartPlan {
    BackupCronUserStartPlan {
        user_id,
        idempotency_key: format!("backup_cron:{target_date}:{user_id}"),
        request: CandidateBackupStartRequest {
            user_id,
            target_date: target_date.to_string(),
        },
    }
}

#[cfg(test)]
mod tests {
    use uuid::uuid;

    use super::{
        BACKUP_CRON_SCHEDULE_STOP_LINE, BACKUP_CRON_SCHEDULER_DOMAIN, BackupCronSchedulePlanError,
        backup_cron_schedule_key, build_backup_cron_schedule_plan,
    };

    #[test]
    fn backup_cron_schedule_plan_requires_target_date_and_scheduler_lease_inputs() {
        assert_eq!(
            build_backup_cron_schedule_plan(
                [uuid!("00000000-0000-0000-0000-000000000001")],
                "",
                "scheduler-a",
                1_000,
                30_000,
            )
            .unwrap_err(),
            BackupCronSchedulePlanError::EmptyTargetDate
        );
        assert!(
            build_backup_cron_schedule_plan(
                [uuid!("00000000-0000-0000-0000-000000000001")],
                "2026-05-14",
                "",
                1_000,
                30_000,
            )
            .is_err()
        );
        assert!(
            build_backup_cron_schedule_plan(
                [uuid!("00000000-0000-0000-0000-000000000001")],
                "2026-05-14",
                "scheduler-a",
                1_000,
                0,
            )
            .is_err()
        );
    }

    #[test]
    fn backup_cron_schedule_plan_materializes_candidate_start_requests() {
        let user_a = uuid!("00000000-0000-0000-0000-00000000000a");
        let user_b = uuid!("00000000-0000-0000-0000-00000000000b");

        let plan = build_backup_cron_schedule_plan(
            [user_a, user_b],
            "2026-05-14",
            "scheduler-a",
            1_000,
            30_000,
        )
        .expect("plan should build");

        assert_eq!(plan.target_date, "2026-05-14");
        assert_eq!(plan.scheduler_owner_id, "scheduler-a");
        assert_eq!(plan.lease_request.domain, BACKUP_CRON_SCHEDULER_DOMAIN);
        assert_eq!(
            plan.lease_request.schedule_key,
            backup_cron_schedule_key("2026-05-14")
        );
        assert_eq!(plan.starts.len(), 2);
        assert_eq!(plan.starts[0].request.user_id, user_a);
        assert_eq!(plan.starts[0].request.target_date, "2026-05-14");
        assert_eq!(
            plan.starts[0].idempotency_key,
            format!("backup_cron:2026-05-14:{user_a}")
        );
        assert_eq!(plan.starts[1].request.user_id, user_b);
        assert_eq!(plan.stop_line, BACKUP_CRON_SCHEDULE_STOP_LINE);
    }

    #[test]
    fn backup_cron_schedule_plan_allows_empty_active_user_set_without_claiming_successful_cron() {
        let plan = build_backup_cron_schedule_plan([], "2026-05-14", "scheduler-a", 1_000, 30_000)
            .expect("empty active-user set should still produce a lease-scoped plan");

        assert!(plan.starts.is_empty());
        assert!(
            plan.stop_line
                .contains("does not query active users, write AsyncJob rows")
        );
        assert!(plan.stop_line.contains("replace Python TaskIQ scheduler"));
    }
}
