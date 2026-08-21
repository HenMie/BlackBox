use serde::{Deserialize, Serialize};
use uuid::Uuid;

use crate::scheduler_domains::{DIARY_CRON_SCHEDULER_DOMAIN, MOMENTS_CRON_SCHEDULER_DOMAIN};
use crate::scheduler_lock::{
    SchedulerLease, SchedulerLeaseBuildError, SchedulerLeaseDecision, SchedulerLeaseRequest,
    build_scheduler_lease_request,
};
pub const MOMENTS_DIARY_CRON_SCHEDULE_STOP_LINE: &str =
    "Moments and diary scheduling dispatches only after the Redis scheduler lease is acquired.";

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MomentsCronCandidate {
    pub user_id: Uuid,
    pub character_id: Uuid,
    pub local_minute: String,
    pub trigger_kind: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct DiaryCronCandidate {
    pub user_id: Uuid,
    pub character_id: Uuid,
    pub target_date: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MomentsDiaryCronSchedulePlan {
    pub domain: &'static str,
    pub target_minute: String,
    pub scheduler_owner_id: String,
    pub lease_request: SchedulerLeaseRequest,
    pub starts: Vec<MomentsDiaryCronStartPlan>,
    pub stop_line: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MomentsDiaryCronStartPlan {
    pub user_id: Uuid,
    pub character_id: Uuid,
    pub idempotency_key: String,
    pub request: MomentsDiaryCronStartRequest,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MomentsDiaryCronLeaseGatedDispatchPlan {
    pub domain: &'static str,
    pub target_minute: String,
    pub scheduler_owner_id: String,
    pub lease_decision: SchedulerLeaseDecision,
    pub dispatch_allowed: bool,
    pub starts: Vec<MomentsDiaryCronStartPlan>,
    pub stop_line: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case")]
pub enum MomentsDiaryCronStartRequest {
    MomentPublish {
        user_id: Uuid,
        character_id: Uuid,
        local_minute: String,
        trigger_kind: String,
    },
    DiaryGenerate {
        user_id: Uuid,
        character_id: Uuid,
        target_date: String,
    },
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum MomentsDiaryCronSchedulePlanError {
    EmptyTargetMinute,
    EmptyLocalMinute,
    EmptyTriggerKind,
    EmptyTargetDate,
    SchedulerLease(SchedulerLeaseBuildError),
    LeaseMismatch,
}

impl From<SchedulerLeaseBuildError> for MomentsDiaryCronSchedulePlanError {
    fn from(error: SchedulerLeaseBuildError) -> Self {
        Self::SchedulerLease(error)
    }
}

pub fn build_moments_cron_schedule_plan(
    candidates: impl IntoIterator<Item = MomentsCronCandidate>,
    target_minute: impl Into<String>,
    scheduler_owner_id: impl Into<String>,
    run_at_epoch_ms: i64,
    lease_ttl_ms: i64,
) -> Result<MomentsDiaryCronSchedulePlan, MomentsDiaryCronSchedulePlanError> {
    let target_minute = target_minute.into();
    if target_minute.trim().is_empty() {
        return Err(MomentsDiaryCronSchedulePlanError::EmptyTargetMinute);
    }
    let scheduler_owner_id = scheduler_owner_id.into();
    let lease_request = build_scheduler_lease_request(
        MOMENTS_CRON_SCHEDULER_DOMAIN,
        moments_cron_schedule_key(&target_minute),
        scheduler_owner_id.clone(),
        run_at_epoch_ms,
        lease_ttl_ms,
    )?;
    let starts = candidates
        .into_iter()
        .map(|candidate| build_moments_cron_start_plan(candidate, &target_minute))
        .collect::<Result<Vec<_>, _>>()?;

    Ok(MomentsDiaryCronSchedulePlan {
        domain: MOMENTS_CRON_SCHEDULER_DOMAIN,
        target_minute,
        scheduler_owner_id,
        lease_request,
        starts,
        stop_line: MOMENTS_DIARY_CRON_SCHEDULE_STOP_LINE,
    })
}

pub fn build_diary_cron_schedule_plan(
    candidates: impl IntoIterator<Item = DiaryCronCandidate>,
    target_minute: impl Into<String>,
    scheduler_owner_id: impl Into<String>,
    run_at_epoch_ms: i64,
    lease_ttl_ms: i64,
) -> Result<MomentsDiaryCronSchedulePlan, MomentsDiaryCronSchedulePlanError> {
    let target_minute = target_minute.into();
    if target_minute.trim().is_empty() {
        return Err(MomentsDiaryCronSchedulePlanError::EmptyTargetMinute);
    }
    let scheduler_owner_id = scheduler_owner_id.into();
    let lease_request = build_scheduler_lease_request(
        DIARY_CRON_SCHEDULER_DOMAIN,
        diary_cron_schedule_key(&target_minute),
        scheduler_owner_id.clone(),
        run_at_epoch_ms,
        lease_ttl_ms,
    )?;
    let starts = candidates
        .into_iter()
        .map(build_diary_cron_start_plan)
        .collect::<Result<Vec<_>, _>>()?;

    Ok(MomentsDiaryCronSchedulePlan {
        domain: DIARY_CRON_SCHEDULER_DOMAIN,
        target_minute,
        scheduler_owner_id,
        lease_request,
        starts,
        stop_line: MOMENTS_DIARY_CRON_SCHEDULE_STOP_LINE,
    })
}

pub fn moments_cron_schedule_key(target_minute: &str) -> String {
    format!("moments:{target_minute}")
}

pub fn diary_cron_schedule_key(target_minute: &str) -> String {
    format!("diary:{target_minute}")
}

pub fn build_moments_diary_cron_lease_gated_dispatch_plan(
    schedule_plan: &MomentsDiaryCronSchedulePlan,
    lease_decision: SchedulerLeaseDecision,
) -> Result<MomentsDiaryCronLeaseGatedDispatchPlan, MomentsDiaryCronSchedulePlanError> {
    let (dispatch_allowed, starts) = match &lease_decision {
        SchedulerLeaseDecision::Acquired { lease } => {
            validate_acquired_lease_matches_schedule_plan(schedule_plan, lease)?;
            (true, schedule_plan.starts.clone())
        }
        SchedulerLeaseDecision::DuplicateSuppressed { .. }
        | SchedulerLeaseDecision::ExpiredCanRetry { .. }
        | SchedulerLeaseDecision::ObservationMismatch { .. } => (false, Vec::new()),
    };

    Ok(MomentsDiaryCronLeaseGatedDispatchPlan {
        domain: schedule_plan.domain,
        target_minute: schedule_plan.target_minute.clone(),
        scheduler_owner_id: schedule_plan.scheduler_owner_id.clone(),
        lease_decision,
        dispatch_allowed,
        starts,
        stop_line: MOMENTS_DIARY_CRON_SCHEDULE_STOP_LINE,
    })
}

fn build_moments_cron_start_plan(
    candidate: MomentsCronCandidate,
    target_minute: &str,
) -> Result<MomentsDiaryCronStartPlan, MomentsDiaryCronSchedulePlanError> {
    if candidate.local_minute.trim().is_empty() {
        return Err(MomentsDiaryCronSchedulePlanError::EmptyLocalMinute);
    }
    if candidate.trigger_kind.trim().is_empty() {
        return Err(MomentsDiaryCronSchedulePlanError::EmptyTriggerKind);
    }

    Ok(MomentsDiaryCronStartPlan {
        user_id: candidate.user_id,
        character_id: candidate.character_id,
        idempotency_key: format!(
            "moments_cron:{target_minute}:{}:{}",
            candidate.user_id, candidate.character_id
        ),
        request: MomentsDiaryCronStartRequest::MomentPublish {
            user_id: candidate.user_id,
            character_id: candidate.character_id,
            local_minute: candidate.local_minute,
            trigger_kind: candidate.trigger_kind,
        },
    })
}

fn validate_acquired_lease_matches_schedule_plan(
    schedule_plan: &MomentsDiaryCronSchedulePlan,
    lease: &SchedulerLease,
) -> Result<(), MomentsDiaryCronSchedulePlanError> {
    if lease.domain == schedule_plan.lease_request.domain
        && lease.schedule_key == schedule_plan.lease_request.schedule_key
        && lease.owner_id == schedule_plan.lease_request.owner_id
        && lease.run_at_epoch_ms == schedule_plan.lease_request.run_at_epoch_ms
    {
        Ok(())
    } else {
        Err(MomentsDiaryCronSchedulePlanError::LeaseMismatch)
    }
}

fn build_diary_cron_start_plan(
    candidate: DiaryCronCandidate,
) -> Result<MomentsDiaryCronStartPlan, MomentsDiaryCronSchedulePlanError> {
    if candidate.target_date.trim().is_empty() {
        return Err(MomentsDiaryCronSchedulePlanError::EmptyTargetDate);
    }

    Ok(MomentsDiaryCronStartPlan {
        user_id: candidate.user_id,
        character_id: candidate.character_id,
        idempotency_key: format!(
            "diary_cron:{}:{}:{}",
            candidate.target_date, candidate.user_id, candidate.character_id
        ),
        request: MomentsDiaryCronStartRequest::DiaryGenerate {
            user_id: candidate.user_id,
            character_id: candidate.character_id,
            target_date: candidate.target_date,
        },
    })
}
