use serde::{Deserialize, Serialize};
use uuid::Uuid;

use crate::candidate_write::CandidateBackupStartRequest;
use crate::scheduler_domains::BACKUP_CRON_SCHEDULER_DOMAIN;
use crate::scheduler_lock::{
    SchedulerLease, SchedulerLeaseBuildError, SchedulerLeaseDecision, SchedulerLeaseRequest,
    build_scheduler_lease_request,
};
pub const BACKUP_CRON_SCHEDULE_STOP_LINE: &str = "Backup cron schedule plan is Phase 2 prep only: it materializes Rust-side candidate backup-start requests plus scheduler lease input and only allows candidate dispatch after an acquired scheduler lease decision, but it does not query active users, write AsyncJob rows, enqueue backup workers, replace Python TaskIQ scheduler, prove live duplicate suppression, transfer backup artifact ownership, or retire Python.";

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
        request: CandidateBackupStartRequest {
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

#[cfg(test)]
mod tests {
    use uuid::uuid;

    use crate::scheduler_domains::BACKUP_CRON_SCHEDULER_DOMAIN;
    use crate::scheduler_lock::{
        SchedulerLeaseDecision, SchedulerLeaseObservation, build_scheduler_lease_request,
        decide_scheduler_lease, scheduler_lock_key,
    };

    use super::{
        BACKUP_CRON_SCHEDULE_STOP_LINE, BackupCronSchedulePlanError, backup_cron_schedule_key,
        build_backup_cron_lease_gated_dispatch_plan, build_backup_cron_schedule_plan,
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

    #[test]
    fn backup_cron_dispatch_requires_acquired_matching_scheduler_lease() {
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
        let lease_decision = decide_scheduler_lease(plan.lease_request.clone(), None, 1_500);

        let dispatch = build_backup_cron_lease_gated_dispatch_plan(&plan, lease_decision)
            .expect("matching acquired lease should allow dispatch");

        assert!(dispatch.dispatch_allowed);
        assert_eq!(dispatch.starts, plan.starts);
        assert!(matches!(
            dispatch.lease_decision,
            SchedulerLeaseDecision::Acquired { .. }
        ));
        assert!(
            dispatch
                .stop_line
                .contains("only allows candidate dispatch after an acquired scheduler lease")
        );
    }

    #[test]
    fn backup_cron_dispatch_suppresses_duplicate_without_materializing_starts() {
        let user_a = uuid!("00000000-0000-0000-0000-00000000000a");
        let plan =
            build_backup_cron_schedule_plan([user_a], "2026-05-14", "scheduler-a", 1_000, 30_000)
                .expect("plan should build");
        let existing = SchedulerLeaseObservation {
            lock_key: scheduler_lock_key(
                &plan.lease_request.domain,
                &plan.lease_request.schedule_key,
                plan.lease_request.run_at_epoch_ms,
            ),
            owner_id: "scheduler-b".to_string(),
            expires_at_epoch_ms: 20_000,
        };
        let lease_decision =
            decide_scheduler_lease(plan.lease_request.clone(), Some(existing), 19_999);

        let dispatch = build_backup_cron_lease_gated_dispatch_plan(&plan, lease_decision)
            .expect("duplicate lease decision should be represented without dispatch");

        assert!(!dispatch.dispatch_allowed);
        assert!(dispatch.starts.is_empty());
        assert!(matches!(
            dispatch.lease_decision,
            SchedulerLeaseDecision::DuplicateSuppressed { .. }
        ));
    }

    #[test]
    fn backup_cron_dispatch_treats_expired_lock_as_retryable_without_dispatching() {
        let user_a = uuid!("00000000-0000-0000-0000-00000000000a");
        let plan =
            build_backup_cron_schedule_plan([user_a], "2026-05-14", "scheduler-a", 1_000, 30_000)
                .expect("plan should build");
        let existing = SchedulerLeaseObservation {
            lock_key: scheduler_lock_key(
                &plan.lease_request.domain,
                &plan.lease_request.schedule_key,
                plan.lease_request.run_at_epoch_ms,
            ),
            owner_id: "scheduler-b".to_string(),
            expires_at_epoch_ms: 20_000,
        };
        let lease_decision =
            decide_scheduler_lease(plan.lease_request.clone(), Some(existing), 20_000);

        let dispatch = build_backup_cron_lease_gated_dispatch_plan(&plan, lease_decision)
            .expect("expired lease decision should stay retry-only until reacquired");

        assert!(!dispatch.dispatch_allowed);
        assert!(dispatch.starts.is_empty());
        assert!(matches!(
            dispatch.lease_decision,
            SchedulerLeaseDecision::ExpiredCanRetry { .. }
        ));
    }

    #[test]
    fn backup_cron_dispatch_rejects_acquired_lease_for_different_schedule() {
        let user_a = uuid!("00000000-0000-0000-0000-00000000000a");
        let plan =
            build_backup_cron_schedule_plan([user_a], "2026-05-14", "scheduler-a", 1_000, 30_000)
                .expect("plan should build");
        let other_request = build_scheduler_lease_request(
            BACKUP_CRON_SCHEDULER_DOMAIN,
            backup_cron_schedule_key("2026-05-15"),
            "scheduler-a",
            1_000,
            30_000,
        )
        .expect("other request should build");
        let other_decision = decide_scheduler_lease(other_request, None, 1_500);

        assert_eq!(
            build_backup_cron_lease_gated_dispatch_plan(&plan, other_decision).unwrap_err(),
            BackupCronSchedulePlanError::LeaseMismatch
        );
    }
}
