use serde::{Deserialize, Serialize};
use uuid::Uuid;

use crate::scheduler_lock::{
    SchedulerLeaseBuildError, SchedulerLeaseRequest, build_scheduler_lease_request,
};

pub const MOMENTS_CRON_SCHEDULER_DOMAIN: &str = "moments_cron";
pub const DIARY_CRON_SCHEDULER_DOMAIN: &str = "diary_cron";
pub const MOMENTS_DIARY_CRON_SCHEDULE_STOP_LINE: &str = "Moments/diary cron schedule plan is Phase 2 prep only: it materializes Rust-side moments/diary cron candidate dispatch inputs plus scheduler lease input, but it does not query active users or characters, evaluate Python auto-rule semantics in production, call LLMs, write AIMoment or AIDiaryEntry rows, enqueue or execute publish/generation workers, replace Python TaskIQ scheduler, prove live duplicate suppression, transfer auto-post or auto-generation ownership, or retire Python.";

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

#[cfg(test)]
mod tests {
    use uuid::uuid;

    use super::{
        DIARY_CRON_SCHEDULER_DOMAIN, DiaryCronCandidate, MOMENTS_CRON_SCHEDULER_DOMAIN,
        MOMENTS_DIARY_CRON_SCHEDULE_STOP_LINE, MomentsCronCandidate,
        MomentsDiaryCronSchedulePlanError, MomentsDiaryCronStartRequest,
        build_diary_cron_schedule_plan, build_moments_cron_schedule_plan, diary_cron_schedule_key,
        moments_cron_schedule_key,
    };

    #[test]
    fn moments_and_diary_schedule_plans_require_target_minute_and_scheduler_lease_inputs() {
        let candidate = MomentsCronCandidate {
            user_id: uuid!("00000000-0000-0000-0000-000000000001"),
            character_id: uuid!("00000000-0000-0000-0000-000000000002"),
            local_minute: "2026-05-14T20:30+08:00".to_string(),
            trigger_kind: "fixed_time".to_string(),
        };
        assert_eq!(
            build_moments_cron_schedule_plan([candidate.clone()], "", "scheduler-a", 1_000, 30_000)
                .unwrap_err(),
            MomentsDiaryCronSchedulePlanError::EmptyTargetMinute
        );
        assert!(
            build_moments_cron_schedule_plan(
                [candidate.clone()],
                "2026-05-14T12:30Z",
                "",
                1_000,
                30_000,
            )
            .is_err()
        );
        assert!(
            build_diary_cron_schedule_plan(
                [DiaryCronCandidate {
                    user_id: candidate.user_id,
                    character_id: candidate.character_id,
                    target_date: "2026-05-14".to_string(),
                }],
                "2026-05-14T12:30Z",
                "scheduler-a",
                1_000,
                0,
            )
            .is_err()
        );
    }

    #[test]
    fn moments_schedule_plan_materializes_candidate_publish_requests() {
        let user_id = uuid!("00000000-0000-0000-0000-00000000000a");
        let character_id = uuid!("00000000-0000-0000-0000-00000000000b");

        let plan = build_moments_cron_schedule_plan(
            [MomentsCronCandidate {
                user_id,
                character_id,
                local_minute: "2026-05-14T20:30+08:00".to_string(),
                trigger_kind: "random_window".to_string(),
            }],
            "2026-05-14T12:30Z",
            "scheduler-a",
            1_000,
            30_000,
        )
        .expect("moments cron plan should build");

        assert_eq!(plan.domain, MOMENTS_CRON_SCHEDULER_DOMAIN);
        assert_eq!(plan.lease_request.domain, MOMENTS_CRON_SCHEDULER_DOMAIN);
        assert_eq!(
            plan.lease_request.schedule_key,
            moments_cron_schedule_key("2026-05-14T12:30Z")
        );
        assert_eq!(plan.starts.len(), 1);
        assert_eq!(
            plan.starts[0].idempotency_key,
            format!("moments_cron:2026-05-14T12:30Z:{user_id}:{character_id}")
        );
        assert_eq!(
            plan.starts[0].request,
            MomentsDiaryCronStartRequest::MomentPublish {
                user_id,
                character_id,
                local_minute: "2026-05-14T20:30+08:00".to_string(),
                trigger_kind: "random_window".to_string(),
            }
        );
        assert_eq!(plan.stop_line, MOMENTS_DIARY_CRON_SCHEDULE_STOP_LINE);
    }

    #[test]
    fn diary_schedule_plan_materializes_candidate_generation_requests() {
        let user_id = uuid!("00000000-0000-0000-0000-00000000000c");
        let character_id = uuid!("00000000-0000-0000-0000-00000000000d");

        let plan = build_diary_cron_schedule_plan(
            [DiaryCronCandidate {
                user_id,
                character_id,
                target_date: "2026-05-14".to_string(),
            }],
            "2026-05-14T15:00Z",
            "scheduler-a",
            1_000,
            30_000,
        )
        .expect("diary cron plan should build");

        assert_eq!(plan.domain, DIARY_CRON_SCHEDULER_DOMAIN);
        assert_eq!(plan.lease_request.domain, DIARY_CRON_SCHEDULER_DOMAIN);
        assert_eq!(
            plan.lease_request.schedule_key,
            diary_cron_schedule_key("2026-05-14T15:00Z")
        );
        assert_eq!(plan.starts.len(), 1);
        assert_eq!(
            plan.starts[0].idempotency_key,
            format!("diary_cron:2026-05-14:{user_id}:{character_id}")
        );
        assert_eq!(
            plan.starts[0].request,
            MomentsDiaryCronStartRequest::DiaryGenerate {
                user_id,
                character_id,
                target_date: "2026-05-14".to_string(),
            }
        );
        assert_eq!(plan.stop_line, MOMENTS_DIARY_CRON_SCHEDULE_STOP_LINE);
    }

    #[test]
    fn schedule_plan_rejects_incomplete_candidate_inputs() {
        let user_id = uuid!("00000000-0000-0000-0000-00000000000e");
        let character_id = uuid!("00000000-0000-0000-0000-00000000000f");

        assert_eq!(
            build_moments_cron_schedule_plan(
                [MomentsCronCandidate {
                    user_id,
                    character_id,
                    local_minute: "".to_string(),
                    trigger_kind: "fixed_time".to_string(),
                }],
                "2026-05-14T15:00Z",
                "scheduler-a",
                1_000,
                30_000,
            )
            .unwrap_err(),
            MomentsDiaryCronSchedulePlanError::EmptyLocalMinute
        );
        assert_eq!(
            build_moments_cron_schedule_plan(
                [MomentsCronCandidate {
                    user_id,
                    character_id,
                    local_minute: "2026-05-14T23:00+08:00".to_string(),
                    trigger_kind: "".to_string(),
                }],
                "2026-05-14T15:00Z",
                "scheduler-a",
                1_000,
                30_000,
            )
            .unwrap_err(),
            MomentsDiaryCronSchedulePlanError::EmptyTriggerKind
        );
        assert_eq!(
            build_diary_cron_schedule_plan(
                [DiaryCronCandidate {
                    user_id,
                    character_id,
                    target_date: "".to_string(),
                }],
                "2026-05-14T15:00Z",
                "scheduler-a",
                1_000,
                30_000,
            )
            .unwrap_err(),
            MomentsDiaryCronSchedulePlanError::EmptyTargetDate
        );
    }

    #[test]
    fn schedule_plan_allows_empty_candidate_set_without_claiming_cron_handoff() {
        let plan =
            build_moments_cron_schedule_plan([], "2026-05-14T15:00Z", "scheduler-a", 1_000, 30_000)
                .expect("empty moments candidate set should still produce a lease-scoped plan");

        assert!(plan.starts.is_empty());
        assert!(
            plan.stop_line
                .contains("does not query active users or characters")
        );
        assert!(plan.stop_line.contains("replace Python TaskIQ scheduler"));
        assert!(
            plan.stop_line
                .contains("transfer auto-post or auto-generation ownership")
        );
    }
}
