use serde::{Deserialize, Serialize};

use crate::{
    SchedulerOwnerFlipGuardDecision, SchedulerOwnerFlipGuardInput,
    evaluate_scheduler_owner_flip_guard, scheduler_lock::SchedulerLeaseDecision,
};

pub const SCHEDULER_HANDOFF_EVIDENCE_STOP_LINE: &str = "Scheduler handoff evidence is Phase 2 decision evidence only: it records job-semantics approval evidence, Rust scheduler runtime evidence, live scheduler uniqueness observation with Redis SET PX NX acquisition plus duplicate-probe owner evidence and owner-checked release evidence, Python old-emitter shutdown evidence, no-dual-scheduler observation bound to the same schedule key and lock key plus the proven Rust scheduler owner, rollback behavior, in-flight duplicate rollback policy, and rollback-target evidence before any backup/moments/diary Rust scheduler owner transfer; it does not acquire production cron locks, dispatch scheduled jobs, replace Python TaskIQ scheduler, prove live duplicate suppression, disable Python emitters, transfer scheduler ownership, transfer artifact or auto-generation ownership, or retire Python.";

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct SchedulerUniquenessObservation {
    pub lock_key: String,
    pub domain: String,
    pub schedule_key: String,
    pub run_at_epoch_ms: i64,
    pub rust_scheduler_owner_id: String,
    pub redis_set_px_nx_acquired: bool,
    pub duplicate_suppressed: bool,
    pub duplicate_probe_current_owner_id: String,
    pub duplicate_probe_remaining_ttl_ms: i64,
    pub observed_single_owner: bool,
    pub evidence_ref: String,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum SchedulerUniquenessObservationBuildError {
    MissingEvidenceRef,
    InvalidObservedAt,
    AcquisitionNotProven,
    DuplicateProbeMissing,
    LockKeyMismatch,
    OwnerMismatch,
    NonPositiveRemainingTtl,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum SchedulerNoDualObservationBuildError {
    UniquenessObservationMissing,
    MissingRustSchedulerIdentity,
    MissingPythonSchedulerIdentity,
    SharedSchedulerIdentity,
    RustSchedulerIdentityMismatch,
    MissingEvidenceRef,
    PythonEmitterStillRunning,
    RustSchedulerNotSingleOwner,
    ScheduleKeyNotChecked,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum SchedulerHandoffEvidenceBuildError {
    Uniqueness(SchedulerUniquenessObservationBuildError),
    NoDual(SchedulerNoDualObservationBuildError),
    DomainMismatch,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct SchedulerNoDualObservation {
    pub lock_key: String,
    pub schedule_key: String,
    pub rust_scheduler_identity: String,
    pub python_scheduler_identity: String,
    pub python_emitter_stopped: bool,
    pub rust_scheduler_single_owner: bool,
    pub same_schedule_key_checked: bool,
    pub evidence_ref: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum SchedulerDuplicatePolicyStrategy {
    Suppress,
    Drain,
    Fail,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum SchedulerRollbackBehaviorStrategy {
    RollbackToPython,
    DisableRust,
    SuppressDuplicate,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum SchedulerRollbackTargetStrategy {
    PythonTaskiqScheduler,
    PythonCronEmitter,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct SchedulerHandoffEvidenceInput {
    pub domain: String,
    pub job_semantics_approval_evidence: String,
    pub rust_scheduler_runtime_evidence: String,
    pub live_scheduler_uniqueness_observation: SchedulerUniquenessObservation,
    pub owner_checked_release_evidence: String,
    pub python_old_emitter_shutdown_evidence: String,
    pub no_dual_scheduler_observation: SchedulerNoDualObservation,
    pub rollback_behavior_evidence: String,
    pub in_flight_duplicate_policy_evidence: String,
    pub rollback_target_evidence: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct SchedulerHandoffEvidenceDecision {
    pub domain: String,
    pub scheduler_handoff_evidence_ready: bool,
    pub owner_flip_decision: SchedulerOwnerFlipGuardDecision,
    pub stop_line: &'static str,
}

pub fn build_scheduler_handoff_evidence_from_lease_observations(
    domain: impl Into<String>,
    acquisition_decision: &SchedulerLeaseDecision,
    duplicate_probe_decision: &SchedulerLeaseDecision,
    observed_at_epoch_ms: i64,
    uniqueness_evidence_ref: impl Into<String>,
    rust_scheduler_identity: impl Into<String>,
    python_scheduler_identity: impl Into<String>,
    python_emitter_stopped: bool,
    rust_scheduler_single_owner: bool,
    same_schedule_key_checked: bool,
    no_dual_evidence_ref: impl Into<String>,
    job_semantics_approval_evidence: impl Into<String>,
    rust_scheduler_runtime_evidence: impl Into<String>,
    owner_checked_release_evidence: impl Into<String>,
    python_old_emitter_shutdown_evidence: impl Into<String>,
    rollback_behavior_evidence: impl Into<String>,
    in_flight_duplicate_policy_evidence: impl Into<String>,
    rollback_target_evidence: impl Into<String>,
) -> Result<SchedulerHandoffEvidenceInput, SchedulerHandoffEvidenceBuildError> {
    let domain = domain.into();
    let live_scheduler_uniqueness_observation = build_scheduler_uniqueness_observation(
        acquisition_decision,
        duplicate_probe_decision,
        observed_at_epoch_ms,
        uniqueness_evidence_ref,
    )
    .map_err(SchedulerHandoffEvidenceBuildError::Uniqueness)?;

    if live_scheduler_uniqueness_observation.domain != domain {
        return Err(SchedulerHandoffEvidenceBuildError::DomainMismatch);
    }

    let no_dual_scheduler_observation = build_scheduler_no_dual_observation(
        &live_scheduler_uniqueness_observation,
        rust_scheduler_identity,
        python_scheduler_identity,
        python_emitter_stopped,
        rust_scheduler_single_owner,
        same_schedule_key_checked,
        no_dual_evidence_ref,
    )
    .map_err(SchedulerHandoffEvidenceBuildError::NoDual)?;

    Ok(SchedulerHandoffEvidenceInput {
        domain,
        job_semantics_approval_evidence: job_semantics_approval_evidence.into(),
        rust_scheduler_runtime_evidence: rust_scheduler_runtime_evidence.into(),
        live_scheduler_uniqueness_observation,
        owner_checked_release_evidence: owner_checked_release_evidence.into(),
        python_old_emitter_shutdown_evidence: python_old_emitter_shutdown_evidence.into(),
        no_dual_scheduler_observation,
        rollback_behavior_evidence: rollback_behavior_evidence.into(),
        in_flight_duplicate_policy_evidence: in_flight_duplicate_policy_evidence.into(),
        rollback_target_evidence: rollback_target_evidence.into(),
    })
}

pub fn evaluate_scheduler_handoff_evidence(
    input: SchedulerHandoffEvidenceInput,
) -> SchedulerHandoffEvidenceDecision {
    let guard_input = SchedulerOwnerFlipGuardInput {
        domain: input.domain.clone(),
        job_semantics_adr_approved: has_evidence(&input.job_semantics_approval_evidence),
        rust_scheduler_runtime_ready: has_evidence(&input.rust_scheduler_runtime_evidence),
        live_scheduler_uniqueness_proven: scheduler_uniqueness_observed_for_domain(
            &input.domain,
            &input.live_scheduler_uniqueness_observation,
        ) && has_evidence(&input.owner_checked_release_evidence),
        python_old_emitter_shutdown_proven: has_evidence(
            &input.python_old_emitter_shutdown_evidence,
        ),
        no_dual_scheduler_observed: no_dual_scheduler_observed(
            &input.live_scheduler_uniqueness_observation,
            &input.no_dual_scheduler_observation,
        ),
        rollback_behavior_recorded: has_evidence(&input.rollback_behavior_evidence)
            && scheduler_rollback_behavior_strategy(&input.rollback_behavior_evidence).is_some(),
        in_flight_duplicate_policy_recorded: has_evidence(
            &input.in_flight_duplicate_policy_evidence,
        ) && scheduler_duplicate_policy_strategy(
            &input.in_flight_duplicate_policy_evidence,
        )
        .is_some(),
        rollback_target_verified: has_evidence(&input.rollback_target_evidence)
            && scheduler_rollback_target_strategy(&input.rollback_target_evidence).is_some(),
    };
    let owner_flip_decision = evaluate_scheduler_owner_flip_guard(guard_input);

    SchedulerHandoffEvidenceDecision {
        domain: input.domain,
        scheduler_handoff_evidence_ready: owner_flip_decision.rust_scheduler_owner_flip_allowed,
        owner_flip_decision,
        stop_line: SCHEDULER_HANDOFF_EVIDENCE_STOP_LINE,
    }
}

pub fn build_scheduler_uniqueness_observation(
    acquisition_decision: &SchedulerLeaseDecision,
    duplicate_probe_decision: &SchedulerLeaseDecision,
    observed_at_epoch_ms: i64,
    evidence_ref: impl Into<String>,
) -> Result<SchedulerUniquenessObservation, SchedulerUniquenessObservationBuildError> {
    let evidence_ref = evidence_ref.into();
    if evidence_ref.trim().is_empty() || !has_identity_material(&evidence_ref) {
        return Err(SchedulerUniquenessObservationBuildError::MissingEvidenceRef);
    }
    if observed_at_epoch_ms < 0 {
        return Err(SchedulerUniquenessObservationBuildError::InvalidObservedAt);
    }

    let SchedulerLeaseDecision::Acquired { lease } = acquisition_decision else {
        return Err(SchedulerUniquenessObservationBuildError::AcquisitionNotProven);
    };
    let SchedulerLeaseDecision::DuplicateSuppressed {
        lock_key,
        current_owner_id,
        expires_at_epoch_ms,
    } = duplicate_probe_decision
    else {
        return Err(SchedulerUniquenessObservationBuildError::DuplicateProbeMissing);
    };

    if lease.lock_key != *lock_key {
        return Err(SchedulerUniquenessObservationBuildError::LockKeyMismatch);
    }
    if lease.owner_id != *current_owner_id {
        return Err(SchedulerUniquenessObservationBuildError::OwnerMismatch);
    }

    let remaining_ttl_ms = expires_at_epoch_ms.saturating_sub(observed_at_epoch_ms);
    if remaining_ttl_ms <= 0 {
        return Err(SchedulerUniquenessObservationBuildError::NonPositiveRemainingTtl);
    }

    Ok(SchedulerUniquenessObservation {
        lock_key: lease.lock_key.clone(),
        domain: lease.domain.clone(),
        schedule_key: lease.schedule_key.clone(),
        run_at_epoch_ms: lease.run_at_epoch_ms,
        rust_scheduler_owner_id: lease.owner_id.clone(),
        redis_set_px_nx_acquired: true,
        duplicate_suppressed: true,
        duplicate_probe_current_owner_id: current_owner_id.clone(),
        duplicate_probe_remaining_ttl_ms: remaining_ttl_ms,
        observed_single_owner: true,
        evidence_ref,
    })
}

pub fn build_scheduler_no_dual_observation(
    uniqueness: &SchedulerUniquenessObservation,
    rust_scheduler_identity: impl Into<String>,
    python_scheduler_identity: impl Into<String>,
    python_emitter_stopped: bool,
    rust_scheduler_single_owner: bool,
    same_schedule_key_checked: bool,
    evidence_ref: impl Into<String>,
) -> Result<SchedulerNoDualObservation, SchedulerNoDualObservationBuildError> {
    if !scheduler_uniqueness_observed(uniqueness) {
        return Err(SchedulerNoDualObservationBuildError::UniquenessObservationMissing);
    }

    let rust_scheduler_identity = rust_scheduler_identity.into();
    if rust_scheduler_identity.trim().is_empty() || !has_identity_material(&rust_scheduler_identity)
    {
        return Err(SchedulerNoDualObservationBuildError::MissingRustSchedulerIdentity);
    }
    let python_scheduler_identity = python_scheduler_identity.into();
    if python_scheduler_identity.trim().is_empty()
        || !has_identity_material(&python_scheduler_identity)
    {
        return Err(SchedulerNoDualObservationBuildError::MissingPythonSchedulerIdentity);
    }
    if rust_scheduler_identity.trim() == python_scheduler_identity.trim() {
        return Err(SchedulerNoDualObservationBuildError::SharedSchedulerIdentity);
    }
    if rust_scheduler_identity.trim() != uniqueness.rust_scheduler_owner_id.trim() {
        return Err(SchedulerNoDualObservationBuildError::RustSchedulerIdentityMismatch);
    }
    let evidence_ref = evidence_ref.into();
    if evidence_ref.trim().is_empty() || !has_identity_material(&evidence_ref) {
        return Err(SchedulerNoDualObservationBuildError::MissingEvidenceRef);
    }
    if !python_emitter_stopped {
        return Err(SchedulerNoDualObservationBuildError::PythonEmitterStillRunning);
    }
    if !rust_scheduler_single_owner {
        return Err(SchedulerNoDualObservationBuildError::RustSchedulerNotSingleOwner);
    }
    if !same_schedule_key_checked {
        return Err(SchedulerNoDualObservationBuildError::ScheduleKeyNotChecked);
    }

    Ok(SchedulerNoDualObservation {
        lock_key: uniqueness.lock_key.clone(),
        schedule_key: uniqueness.schedule_key.clone(),
        rust_scheduler_identity,
        python_scheduler_identity,
        python_emitter_stopped,
        rust_scheduler_single_owner,
        same_schedule_key_checked,
        evidence_ref,
    })
}

fn has_evidence(value: &str) -> bool {
    !value.trim().is_empty() && has_identity_material(value)
}

fn has_identity_material(value: &str) -> bool {
    value
        .chars()
        .any(|character| character.is_ascii_alphanumeric())
}

fn leading_policy_token(value: &str) -> String {
    value
        .trim()
        .split(|character: char| character == ':' || character.is_whitespace())
        .next()
        .unwrap_or_default()
        .to_ascii_lowercase()
}

pub fn scheduler_duplicate_policy_strategy(
    value: &str,
) -> Option<SchedulerDuplicatePolicyStrategy> {
    match leading_policy_token(value).as_str() {
        "suppress" => Some(SchedulerDuplicatePolicyStrategy::Suppress),
        "drain" => Some(SchedulerDuplicatePolicyStrategy::Drain),
        "fail" => Some(SchedulerDuplicatePolicyStrategy::Fail),
        _ => None,
    }
}

pub fn scheduler_rollback_behavior_strategy(
    value: &str,
) -> Option<SchedulerRollbackBehaviorStrategy> {
    match leading_policy_token(value).as_str() {
        "rollback_to_python" => Some(SchedulerRollbackBehaviorStrategy::RollbackToPython),
        "disable_rust" => Some(SchedulerRollbackBehaviorStrategy::DisableRust),
        "suppress_duplicate" => Some(SchedulerRollbackBehaviorStrategy::SuppressDuplicate),
        _ => None,
    }
}

pub fn scheduler_rollback_target_strategy(value: &str) -> Option<SchedulerRollbackTargetStrategy> {
    match leading_policy_token(value).as_str() {
        "python_taskiq_scheduler" => Some(SchedulerRollbackTargetStrategy::PythonTaskiqScheduler),
        "python_cron_emitter" => Some(SchedulerRollbackTargetStrategy::PythonCronEmitter),
        _ => None,
    }
}

fn scheduler_uniqueness_observed(observation: &SchedulerUniquenessObservation) -> bool {
    has_evidence(&observation.lock_key)
        && has_evidence(&observation.domain)
        && has_evidence(&observation.schedule_key)
        && has_evidence(&observation.rust_scheduler_owner_id)
        && has_identity_material(&observation.rust_scheduler_owner_id)
        && has_evidence(&observation.duplicate_probe_current_owner_id)
        && has_identity_material(&observation.duplicate_probe_current_owner_id)
        && has_evidence(&observation.evidence_ref)
        && observation.run_at_epoch_ms >= 0
        && observation.redis_set_px_nx_acquired
        && observation.duplicate_suppressed
        && observation.duplicate_probe_current_owner_id == observation.rust_scheduler_owner_id
        && observation.duplicate_probe_remaining_ttl_ms > 0
        && observation.observed_single_owner
}

fn scheduler_uniqueness_observed_for_domain(
    domain: &str,
    observation: &SchedulerUniquenessObservation,
) -> bool {
    has_evidence(domain)
        && scheduler_uniqueness_observed(observation)
        && observation.domain == domain
}

fn no_dual_scheduler_observed(
    uniqueness: &SchedulerUniquenessObservation,
    observation: &SchedulerNoDualObservation,
) -> bool {
    has_evidence(&observation.rust_scheduler_identity)
        && has_identity_material(&observation.rust_scheduler_identity)
        && has_evidence(&observation.python_scheduler_identity)
        && has_identity_material(&observation.python_scheduler_identity)
        && has_evidence(&observation.lock_key)
        && has_evidence(&observation.schedule_key)
        && has_evidence(&observation.evidence_ref)
        && observation.lock_key == uniqueness.lock_key
        && observation.schedule_key == uniqueness.schedule_key
        && observation.rust_scheduler_identity.trim() == uniqueness.rust_scheduler_owner_id.trim()
        && observation.rust_scheduler_identity.trim()
            != observation.python_scheduler_identity.trim()
        && observation.python_emitter_stopped
        && observation.rust_scheduler_single_owner
        && observation.same_schedule_key_checked
}

#[cfg(test)]
mod tests {
    use super::{
        SCHEDULER_HANDOFF_EVIDENCE_STOP_LINE, SchedulerDuplicatePolicyStrategy,
        SchedulerHandoffEvidenceBuildError, SchedulerHandoffEvidenceInput,
        SchedulerNoDualObservationBuildError, SchedulerRollbackBehaviorStrategy,
        SchedulerRollbackTargetStrategy, SchedulerUniquenessObservation,
        SchedulerUniquenessObservationBuildError,
        build_scheduler_handoff_evidence_from_lease_observations,
        build_scheduler_no_dual_observation, build_scheduler_uniqueness_observation,
        evaluate_scheduler_handoff_evidence, scheduler_duplicate_policy_strategy,
        scheduler_rollback_behavior_strategy, scheduler_rollback_target_strategy,
    };
    use crate::{
        BACKUP_CRON_SCHEDULER_DOMAIN, DIARY_CRON_SCHEDULER_DOMAIN,
        scheduler_lock::{
            SchedulerLeaseDecision, SchedulerLeaseObservation, build_scheduler_lease_request,
            decide_scheduler_lease,
        },
    };

    fn ready_input(domain: &str) -> SchedulerHandoffEvidenceInput {
        let live_scheduler_uniqueness_observation = SchedulerUniquenessObservation {
            lock_key: format!("rust:scheduler-lock:{domain}:daily-2026-05-22:1779382583"),
            domain: domain.to_string(),
            schedule_key: "daily:2026-05-22".to_string(),
            run_at_epoch_ms: 1_779_382_583,
            rust_scheduler_owner_id: "blackbox-rust-scheduler-1".to_string(),
            redis_set_px_nx_acquired: true,
            duplicate_suppressed: true,
            duplicate_probe_current_owner_id: "blackbox-rust-scheduler-1".to_string(),
            duplicate_probe_remaining_ttl_ms: 30_000,
            observed_single_owner: true,
            evidence_ref: "Redis SET PX NX + duplicate probe artifact".to_string(),
        };
        let no_dual_scheduler_observation = build_scheduler_no_dual_observation(
            &live_scheduler_uniqueness_observation,
            "blackbox-rust-scheduler-1",
            "blackbox-taskiq-scheduler",
            true,
            true,
            true,
            "compose/ps plus schedule_key emission log comparison",
        )
        .expect("ready no-dual observation should build");

        SchedulerHandoffEvidenceInput {
            domain: domain.to_string(),
            job_semantics_approval_evidence: "approved job semantics ADR packet".to_string(),
            rust_scheduler_runtime_evidence: "rust scheduler role started with cron domain enabled"
                .to_string(),
            live_scheduler_uniqueness_observation,
            owner_checked_release_evidence:
                "Redis release script GET owner matches before DEL artifact".to_string(),
            python_old_emitter_shutdown_evidence:
                "Python cron emitter disabled and container restarted".to_string(),
            no_dual_scheduler_observation,
            rollback_behavior_evidence:
                "rollback_to_python: reenable Python scheduler and remove Rust cron lane"
                    .to_string(),
            in_flight_duplicate_policy_evidence:
                "suppress duplicate in-flight schedule_key before rollback".to_string(),
            rollback_target_evidence:
                "python_taskiq_scheduler: Python scheduler rollback target verified".to_string(),
        }
    }

    fn acquired_and_duplicate_probe(
        domain: &str,
    ) -> (SchedulerLeaseDecision, SchedulerLeaseDecision) {
        let request = build_scheduler_lease_request(
            domain,
            "daily:2026-05-22",
            "blackbox-rust-scheduler-1",
            1_779_382_583,
            30_000,
        )
        .expect("scheduler lease request should build");
        let acquired = decide_scheduler_lease(request.clone(), None, 1_779_382_600);
        let duplicate_probe = decide_scheduler_lease(
            request,
            match &acquired {
                SchedulerLeaseDecision::Acquired { lease } => Some(SchedulerLeaseObservation {
                    lock_key: lease.lock_key.clone(),
                    owner_id: lease.owner_id.clone(),
                    expires_at_epoch_ms: lease.expires_at_epoch_ms,
                }),
                _ => panic!("first lease should acquire"),
            },
            1_779_382_601,
        );

        (acquired, duplicate_probe)
    }

    fn build_handoff_from_lease_observations(
        domain: &str,
        acquired: &SchedulerLeaseDecision,
        duplicate_probe: &SchedulerLeaseDecision,
    ) -> Result<SchedulerHandoffEvidenceInput, SchedulerHandoffEvidenceBuildError> {
        build_scheduler_handoff_evidence_from_lease_observations(
            domain,
            acquired,
            duplicate_probe,
            1_779_382_601,
            "Redis SET PX NX + duplicate probe artifact",
            "blackbox-rust-scheduler-1",
            "blackbox-taskiq-scheduler",
            true,
            true,
            true,
            "compose/ps plus schedule_key emission log comparison",
            "approved job semantics ADR packet",
            "rust scheduler role started with cron domain enabled",
            "Redis release script GET owner matches before DEL artifact",
            "Python cron emitter disabled and container restarted",
            "rollback_to_python: reenable Python scheduler and remove Rust cron lane",
            "suppress duplicate in-flight schedule_key before rollback",
            "python_taskiq_scheduler: Python scheduler rollback target verified",
        )
    }

    #[test]
    fn scheduler_handoff_builder_materializes_input_from_typed_lease_and_no_dual_observations() {
        let (acquired, duplicate_probe) =
            acquired_and_duplicate_probe(BACKUP_CRON_SCHEDULER_DOMAIN);

        let input = build_handoff_from_lease_observations(
            BACKUP_CRON_SCHEDULER_DOMAIN,
            &acquired,
            &duplicate_probe,
        )
        .expect("typed scheduler handoff evidence should build");

        assert_eq!(input.domain, BACKUP_CRON_SCHEDULER_DOMAIN);
        assert_eq!(
            input.live_scheduler_uniqueness_observation.domain,
            BACKUP_CRON_SCHEDULER_DOMAIN
        );
        assert_eq!(
            input.no_dual_scheduler_observation.lock_key,
            input.live_scheduler_uniqueness_observation.lock_key
        );
        assert_eq!(
            input.no_dual_scheduler_observation.schedule_key,
            input.live_scheduler_uniqueness_observation.schedule_key
        );

        let decision = evaluate_scheduler_handoff_evidence(input);

        assert!(decision.scheduler_handoff_evidence_ready);
        assert!(decision.owner_flip_decision.missing_evidence.is_empty());
    }

    #[test]
    fn scheduler_handoff_builder_rejects_handoff_domain_drift_from_typed_lease() {
        let (acquired, duplicate_probe) =
            acquired_and_duplicate_probe(BACKUP_CRON_SCHEDULER_DOMAIN);

        let error = build_handoff_from_lease_observations(
            DIARY_CRON_SCHEDULER_DOMAIN,
            &acquired,
            &duplicate_probe,
        )
        .expect_err("handoff domain must match the proven scheduler lease domain");

        assert_eq!(error, SchedulerHandoffEvidenceBuildError::DomainMismatch);
    }

    #[test]
    fn scheduler_handoff_builder_rejects_mismatched_duplicate_probe_owner() {
        let (acquired, _) = acquired_and_duplicate_probe(BACKUP_CRON_SCHEDULER_DOMAIN);
        let duplicate_probe = SchedulerLeaseDecision::DuplicateSuppressed {
            lock_key: "rust:scheduler-lock:backup_cron:daily-2026-05-22:1779382583".to_string(),
            current_owner_id: "blackbox-rust-scheduler-2".to_string(),
            expires_at_epoch_ms: 1_779_412_600,
        };

        let error = build_handoff_from_lease_observations(
            BACKUP_CRON_SCHEDULER_DOMAIN,
            &acquired,
            &duplicate_probe,
        )
        .expect_err("duplicate probe owner must match the acquired owner");

        assert_eq!(
            error,
            SchedulerHandoffEvidenceBuildError::Uniqueness(
                SchedulerUniquenessObservationBuildError::OwnerMismatch
            )
        );
    }

    #[test]
    fn scheduler_handoff_builder_rejects_no_dual_without_python_emitter_shutdown() {
        let (acquired, duplicate_probe) =
            acquired_and_duplicate_probe(BACKUP_CRON_SCHEDULER_DOMAIN);

        let error = build_scheduler_handoff_evidence_from_lease_observations(
            BACKUP_CRON_SCHEDULER_DOMAIN,
            &acquired,
            &duplicate_probe,
            1_779_382_601,
            "Redis SET PX NX + duplicate probe artifact",
            "blackbox-rust-scheduler-1",
            "blackbox-taskiq-scheduler",
            false,
            true,
            true,
            "compose/ps plus schedule_key emission log comparison",
            "approved job semantics ADR packet",
            "rust scheduler role started with cron domain enabled",
            "Redis release script GET owner matches before DEL artifact",
            "Python cron emitter disabled and container restarted",
            "rollback_to_python: reenable Python scheduler and remove Rust cron lane",
            "suppress duplicate in-flight schedule_key before rollback",
            "python_taskiq_scheduler: Python scheduler rollback target verified",
        )
        .expect_err("no-dual builder must require Python emitter shutdown");

        assert_eq!(
            error,
            SchedulerHandoffEvidenceBuildError::NoDual(
                SchedulerNoDualObservationBuildError::PythonEmitterStillRunning
            )
        );
    }

    #[test]
    fn scheduler_handoff_evidence_blocks_missing_uniqueness_and_shutdown() {
        let mut input = ready_input("backup_cron");
        input
            .live_scheduler_uniqueness_observation
            .duplicate_suppressed = false;
        input.python_old_emitter_shutdown_evidence.clear();

        let decision = evaluate_scheduler_handoff_evidence(input);

        assert!(!decision.scheduler_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"live scheduler uniqueness proof is missing")
        );
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"Python old-emitter shutdown proof is missing")
        );
    }

    #[test]
    fn scheduler_handoff_evidence_requires_explicit_redis_acquisition_and_owner_probe() {
        let mut input = ready_input("diary_cron");
        input
            .live_scheduler_uniqueness_observation
            .redis_set_px_nx_acquired = false;
        input
            .live_scheduler_uniqueness_observation
            .duplicate_probe_current_owner_id = "blackbox-rust-scheduler-2".to_string();

        let decision = evaluate_scheduler_handoff_evidence(input);

        assert!(!decision.scheduler_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"live scheduler uniqueness proof is missing")
        );
    }

    #[test]
    fn scheduler_handoff_evidence_requires_positive_duplicate_probe_ttl() {
        let mut input = ready_input("backup_cron");
        input
            .live_scheduler_uniqueness_observation
            .duplicate_probe_remaining_ttl_ms = 0;

        let decision = evaluate_scheduler_handoff_evidence(input);

        assert!(!decision.scheduler_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"live scheduler uniqueness proof is missing")
        );
    }

    #[test]
    fn scheduler_handoff_evidence_requires_owner_checked_release_evidence() {
        let mut input = ready_input("backup_cron");
        input.owner_checked_release_evidence.clear();

        let decision = evaluate_scheduler_handoff_evidence(input);

        assert!(!decision.scheduler_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"live scheduler uniqueness proof is missing")
        );
    }

    #[test]
    fn scheduler_uniqueness_observation_builder_binds_acquisition_to_owner_probe() {
        let request = build_scheduler_lease_request(
            BACKUP_CRON_SCHEDULER_DOMAIN,
            "daily:2026-05-22",
            "blackbox-rust-scheduler-1",
            1_779_382_583,
            30_000,
        )
        .expect("scheduler lease request should build");
        let acquired = decide_scheduler_lease(request.clone(), None, 1_779_382_600);
        let duplicate_probe = decide_scheduler_lease(
            request,
            match &acquired {
                SchedulerLeaseDecision::Acquired { lease } => {
                    Some(crate::SchedulerLeaseObservation {
                        lock_key: lease.lock_key.clone(),
                        owner_id: lease.owner_id.clone(),
                        expires_at_epoch_ms: lease.expires_at_epoch_ms,
                    })
                }
                _ => panic!("first lease should acquire"),
            },
            1_779_382_601,
        );

        let observation = build_scheduler_uniqueness_observation(
            &acquired,
            &duplicate_probe,
            1_779_382_601,
            "Redis SET PX NX + duplicate probe artifact",
        )
        .expect("matching acquisition and duplicate probe should build observation");

        assert_eq!(
            observation.lock_key,
            "rust:scheduler-lock:backup_cron:daily-2026-05-22:1779382583"
        );
        assert_eq!(observation.domain, BACKUP_CRON_SCHEDULER_DOMAIN);
        assert_eq!(observation.schedule_key, "daily:2026-05-22");
        assert_eq!(
            observation.rust_scheduler_owner_id,
            "blackbox-rust-scheduler-1"
        );
        assert!(observation.redis_set_px_nx_acquired);
        assert!(observation.duplicate_suppressed);
        assert_eq!(
            observation.duplicate_probe_current_owner_id,
            "blackbox-rust-scheduler-1"
        );
        assert_eq!(observation.duplicate_probe_remaining_ttl_ms, 29_999);
        assert!(observation.observed_single_owner);
    }

    #[test]
    fn scheduler_uniqueness_observation_builder_rejects_mismatched_probe_owner() {
        let request = build_scheduler_lease_request(
            BACKUP_CRON_SCHEDULER_DOMAIN,
            "daily:2026-05-22",
            "blackbox-rust-scheduler-1",
            1_779_382_583,
            30_000,
        )
        .expect("scheduler lease request should build");
        let acquired = decide_scheduler_lease(request, None, 1_779_382_600);
        let duplicate_probe = SchedulerLeaseDecision::DuplicateSuppressed {
            lock_key: "rust:scheduler-lock:backup_cron:daily-2026-05-22:1779382583".to_string(),
            current_owner_id: "blackbox-rust-scheduler-2".to_string(),
            expires_at_epoch_ms: 1_779_412_600,
        };

        let error = build_scheduler_uniqueness_observation(
            &acquired,
            &duplicate_probe,
            1_779_382_601,
            "Redis SET PX NX + duplicate probe artifact",
        )
        .expect_err("mismatched duplicate owner must not build observation");

        assert_eq!(
            error,
            SchedulerUniquenessObservationBuildError::OwnerMismatch
        );
    }

    #[test]
    fn scheduler_uniqueness_observation_builder_rejects_expired_probe_ttl() {
        let request = build_scheduler_lease_request(
            BACKUP_CRON_SCHEDULER_DOMAIN,
            "daily:2026-05-22",
            "blackbox-rust-scheduler-1",
            1_779_382_583,
            30_000,
        )
        .expect("scheduler lease request should build");
        let acquired = decide_scheduler_lease(request, None, 1_779_382_600);
        let duplicate_probe = SchedulerLeaseDecision::DuplicateSuppressed {
            lock_key: "rust:scheduler-lock:backup_cron:daily-2026-05-22:1779382583".to_string(),
            current_owner_id: "blackbox-rust-scheduler-1".to_string(),
            expires_at_epoch_ms: 1_779_382_601,
        };

        let error = build_scheduler_uniqueness_observation(
            &acquired,
            &duplicate_probe,
            1_779_382_601,
            "Redis SET PX NX + duplicate probe artifact",
        )
        .expect_err("non-positive duplicate probe TTL must not build observation");

        assert_eq!(
            error,
            SchedulerUniquenessObservationBuildError::NonPositiveRemainingTtl
        );
    }

    #[test]
    fn scheduler_uniqueness_observation_builder_rejects_separator_only_evidence_ref() {
        let request = build_scheduler_lease_request(
            BACKUP_CRON_SCHEDULER_DOMAIN,
            "daily:2026-05-22",
            "blackbox-rust-scheduler-1",
            1_779_382_583,
            30_000,
        )
        .expect("scheduler lease request should build");
        let acquired = decide_scheduler_lease(request, None, 1_779_382_600);
        let duplicate_probe = SchedulerLeaseDecision::DuplicateSuppressed {
            lock_key: "rust:scheduler-lock:backup_cron:daily-2026-05-22:1779382583".to_string(),
            current_owner_id: "blackbox-rust-scheduler-1".to_string(),
            expires_at_epoch_ms: 1_779_412_600,
        };

        let error = build_scheduler_uniqueness_observation(
            &acquired,
            &duplicate_probe,
            1_779_382_601,
            " -- :: // __ ",
        )
        .expect_err("scheduler uniqueness evidence ref must contain material proof text");

        assert_eq!(
            error,
            SchedulerUniquenessObservationBuildError::MissingEvidenceRef
        );
    }

    #[test]
    fn scheduler_no_dual_observation_builder_derives_schedule_and_lock_from_uniqueness() {
        let uniqueness = ready_input("backup_cron").live_scheduler_uniqueness_observation;

        let observation = build_scheduler_no_dual_observation(
            &uniqueness,
            "blackbox-rust-scheduler-1",
            "blackbox-taskiq-scheduler",
            true,
            true,
            true,
            "compose/ps plus schedule_key emission log comparison",
        )
        .expect("complete no-dual inputs should build observation");

        assert_eq!(observation.lock_key, uniqueness.lock_key);
        assert_eq!(observation.schedule_key, uniqueness.schedule_key);
        assert_eq!(
            observation.rust_scheduler_identity,
            "blackbox-rust-scheduler-1"
        );
        assert_eq!(
            observation.python_scheduler_identity,
            "blackbox-taskiq-scheduler"
        );
        assert!(observation.python_emitter_stopped);
        assert!(observation.rust_scheduler_single_owner);
        assert!(observation.same_schedule_key_checked);
    }

    #[test]
    fn scheduler_no_dual_observation_builder_rejects_unproven_uniqueness() {
        let mut uniqueness = ready_input("moments_cron").live_scheduler_uniqueness_observation;
        uniqueness.duplicate_probe_remaining_ttl_ms = 0;

        let error = build_scheduler_no_dual_observation(
            &uniqueness,
            "blackbox-rust-scheduler-1",
            "blackbox-taskiq-scheduler",
            true,
            true,
            true,
            "compose/ps plus schedule_key emission log comparison",
        )
        .expect_err("no-dual observation must not build from unproven uniqueness");

        assert_eq!(
            error,
            SchedulerNoDualObservationBuildError::UniquenessObservationMissing
        );
    }

    #[test]
    fn scheduler_no_dual_observation_builder_requires_shutdown_and_same_schedule_check() {
        let uniqueness = ready_input("diary_cron").live_scheduler_uniqueness_observation;

        let still_running = build_scheduler_no_dual_observation(
            &uniqueness,
            "blackbox-rust-scheduler-1",
            "blackbox-taskiq-scheduler",
            false,
            true,
            true,
            "compose/ps plus schedule_key emission log comparison",
        )
        .expect_err("Python emitter shutdown must be proven");
        assert_eq!(
            still_running,
            SchedulerNoDualObservationBuildError::PythonEmitterStillRunning
        );

        let unchecked_schedule = build_scheduler_no_dual_observation(
            &uniqueness,
            "blackbox-rust-scheduler-1",
            "blackbox-taskiq-scheduler",
            true,
            true,
            false,
            "compose/ps plus schedule_key emission log comparison",
        )
        .expect_err("same schedule key comparison must be proven");
        assert_eq!(
            unchecked_schedule,
            SchedulerNoDualObservationBuildError::ScheduleKeyNotChecked
        );
    }

    #[test]
    fn scheduler_no_dual_observation_builder_rejects_shared_scheduler_identity() {
        let uniqueness = ready_input("moments_cron").live_scheduler_uniqueness_observation;

        let error = build_scheduler_no_dual_observation(
            &uniqueness,
            "blackbox-rust-scheduler-1",
            "blackbox-rust-scheduler-1",
            true,
            true,
            true,
            "compose/ps plus schedule_key emission log comparison",
        )
        .expect_err("Rust and Python scheduler identities must be distinct");

        assert_eq!(
            error,
            SchedulerNoDualObservationBuildError::SharedSchedulerIdentity
        );
    }

    #[test]
    fn scheduler_no_dual_observation_builder_rejects_separator_only_rust_identity() {
        let uniqueness = ready_input("backup_cron").live_scheduler_uniqueness_observation;

        let error = build_scheduler_no_dual_observation(
            &uniqueness,
            ":::",
            "blackbox-taskiq-scheduler",
            true,
            true,
            true,
            "compose/ps plus schedule_key emission log comparison",
        )
        .expect_err("Rust scheduler identity must contain material owner text");

        assert_eq!(
            error,
            SchedulerNoDualObservationBuildError::MissingRustSchedulerIdentity
        );
    }

    #[test]
    fn scheduler_no_dual_observation_builder_rejects_separator_only_python_identity() {
        let uniqueness = ready_input("diary_cron").live_scheduler_uniqueness_observation;

        let error = build_scheduler_no_dual_observation(
            &uniqueness,
            "blackbox-rust-scheduler-1",
            ":::",
            true,
            true,
            true,
            "compose/ps plus schedule_key emission log comparison",
        )
        .expect_err("Python scheduler identity must contain material owner text");

        assert_eq!(
            error,
            SchedulerNoDualObservationBuildError::MissingPythonSchedulerIdentity
        );
    }

    #[test]
    fn scheduler_no_dual_observation_builder_rejects_separator_only_evidence_ref() {
        let uniqueness = ready_input("backup_cron").live_scheduler_uniqueness_observation;

        let error = build_scheduler_no_dual_observation(
            &uniqueness,
            "blackbox-rust-scheduler-1",
            "blackbox-taskiq-scheduler",
            true,
            true,
            true,
            " -- :: // __ ",
        )
        .expect_err("no-dual scheduler evidence ref must contain material proof text");

        assert_eq!(
            error,
            SchedulerNoDualObservationBuildError::MissingEvidenceRef
        );
    }

    #[test]
    fn scheduler_no_dual_observation_builder_rejects_rust_owner_mismatch() {
        let uniqueness = ready_input("backup_cron").live_scheduler_uniqueness_observation;

        let error = build_scheduler_no_dual_observation(
            &uniqueness,
            "blackbox-rust-scheduler-2",
            "blackbox-taskiq-scheduler",
            true,
            true,
            true,
            "compose/ps plus schedule_key emission log comparison",
        )
        .expect_err("no-dual evidence must use the proven Rust scheduler owner");

        assert_eq!(
            error,
            SchedulerNoDualObservationBuildError::RustSchedulerIdentityMismatch
        );
    }

    #[test]
    fn scheduler_handoff_evidence_blocks_dual_scheduler_windows() {
        let mut input = ready_input("moments_cron");
        input.no_dual_scheduler_observation.python_emitter_stopped = false;

        let decision = evaluate_scheduler_handoff_evidence(input);

        assert!(!decision.scheduler_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"no-dual-scheduler evidence is missing")
        );
    }

    #[test]
    fn scheduler_handoff_evidence_blocks_shared_scheduler_identity() {
        let mut input = ready_input("backup_cron");
        input
            .no_dual_scheduler_observation
            .python_scheduler_identity = input
            .no_dual_scheduler_observation
            .rust_scheduler_identity
            .clone();

        let decision = evaluate_scheduler_handoff_evidence(input);

        assert!(!decision.scheduler_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"no-dual-scheduler evidence is missing")
        );
    }

    #[test]
    fn scheduler_handoff_evidence_blocks_separator_only_scheduler_identity() {
        let mut input = ready_input("backup_cron");
        input.no_dual_scheduler_observation.rust_scheduler_identity = ":::".to_string();

        let decision = evaluate_scheduler_handoff_evidence(input);

        assert!(!decision.scheduler_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"no-dual-scheduler evidence is missing")
        );
    }

    #[test]
    fn scheduler_handoff_evidence_blocks_separator_only_uniqueness_owner() {
        let mut input = ready_input("diary_cron");
        input
            .live_scheduler_uniqueness_observation
            .rust_scheduler_owner_id = ":::".to_string();
        input
            .live_scheduler_uniqueness_observation
            .duplicate_probe_current_owner_id = ":::".to_string();
        input.no_dual_scheduler_observation.rust_scheduler_identity = ":::".to_string();

        let decision = evaluate_scheduler_handoff_evidence(input);

        assert!(!decision.scheduler_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"live scheduler uniqueness proof is missing")
        );
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"no-dual-scheduler evidence is missing")
        );
    }

    #[test]
    fn scheduler_handoff_evidence_requires_explicit_rollback_behavior_strategy() {
        assert_eq!(
            scheduler_rollback_behavior_strategy(
                "rollback_to_python: reenable Python scheduler before rollback"
            ),
            Some(SchedulerRollbackBehaviorStrategy::RollbackToPython)
        );
        assert_eq!(
            scheduler_rollback_behavior_strategy("disable_rust: stop Rust cron lane on rollback"),
            Some(SchedulerRollbackBehaviorStrategy::DisableRust)
        );
        assert_eq!(
            scheduler_rollback_behavior_strategy(
                "suppress_duplicate: suppress duplicate schedule key during rollback"
            ),
            Some(SchedulerRollbackBehaviorStrategy::SuppressDuplicate)
        );
        assert_eq!(
            scheduler_rollback_behavior_strategy("operator recorded rollback notes"),
            None
        );
        assert_eq!(scheduler_rollback_behavior_strategy(""), None);
    }

    #[test]
    fn scheduler_handoff_evidence_blocks_vague_rollback_behavior_text() {
        let mut input = ready_input("backup_cron");
        input.rollback_behavior_evidence =
            "operator recorded rollback notes for active scheduler work".to_string();

        let decision = evaluate_scheduler_handoff_evidence(input);

        assert!(!decision.scheduler_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"scheduler rollback behavior is not recorded")
        );
    }

    #[test]
    fn scheduler_handoff_evidence_requires_explicit_duplicate_policy_strategy() {
        assert_eq!(
            scheduler_duplicate_policy_strategy(
                "suppress duplicate in-flight schedule_key before rollback"
            ),
            Some(SchedulerDuplicatePolicyStrategy::Suppress)
        );
        assert_eq!(
            scheduler_duplicate_policy_strategy("drain: active schedule key before rollback"),
            Some(SchedulerDuplicatePolicyStrategy::Drain)
        );
        assert_eq!(
            scheduler_duplicate_policy_strategy("fail duplicate schedule key during rollback"),
            Some(SchedulerDuplicatePolicyStrategy::Fail)
        );
        assert_eq!(
            scheduler_duplicate_policy_strategy("operator recorded duplicate rollback notes"),
            None
        );
        assert_eq!(scheduler_duplicate_policy_strategy(""), None);
    }

    #[test]
    fn scheduler_handoff_evidence_blocks_vague_duplicate_policy_text() {
        let mut input = ready_input("backup_cron");
        input.in_flight_duplicate_policy_evidence =
            "operator recorded duplicate rollback notes for active scheduler work".to_string();

        let decision = evaluate_scheduler_handoff_evidence(input);

        assert!(!decision.scheduler_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"in-flight duplicate rollback policy is not recorded")
        );
    }

    #[test]
    fn scheduler_handoff_evidence_requires_explicit_rollback_target_strategy() {
        assert_eq!(
            scheduler_rollback_target_strategy(
                "python_taskiq_scheduler: Python TaskIQ scheduler remains rollback target"
            ),
            Some(SchedulerRollbackTargetStrategy::PythonTaskiqScheduler)
        );
        assert_eq!(
            scheduler_rollback_target_strategy(
                "python_cron_emitter: Python cron emitter remains rollback target"
            ),
            Some(SchedulerRollbackTargetStrategy::PythonCronEmitter)
        );
        assert_eq!(
            scheduler_rollback_target_strategy("operator recorded rollback target notes"),
            None
        );
        assert_eq!(scheduler_rollback_target_strategy(""), None);
    }

    #[test]
    fn scheduler_handoff_evidence_blocks_vague_rollback_target_text() {
        let mut input = ready_input("backup_cron");
        input.rollback_target_evidence =
            "operator recorded rollback target notes for active scheduler work".to_string();

        let decision = evaluate_scheduler_handoff_evidence(input);

        assert!(!decision.scheduler_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"Python rollback target verification is missing")
        );
    }

    #[test]
    fn scheduler_handoff_evidence_blocks_separator_only_proof_refs() {
        let mut input = ready_input("backup_cron");
        let separator_only_ref = " -- :: // __ ";
        input.job_semantics_approval_evidence = separator_only_ref.to_string();
        input.rust_scheduler_runtime_evidence = separator_only_ref.to_string();
        input.owner_checked_release_evidence = separator_only_ref.to_string();
        input.python_old_emitter_shutdown_evidence = separator_only_ref.to_string();
        input.rollback_behavior_evidence = separator_only_ref.to_string();
        input.in_flight_duplicate_policy_evidence = separator_only_ref.to_string();
        input.rollback_target_evidence = separator_only_ref.to_string();

        let decision = evaluate_scheduler_handoff_evidence(input);

        assert!(!decision.scheduler_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"job semantics ADR approval is missing")
        );
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"Rust scheduler runtime readiness is not proven")
        );
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"live scheduler uniqueness proof is missing")
        );
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"Python old-emitter shutdown proof is missing")
        );
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"scheduler rollback behavior is not recorded")
        );
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"in-flight duplicate rollback policy is not recorded")
        );
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"Python rollback target verification is missing")
        );
    }

    #[test]
    fn scheduler_handoff_evidence_blocks_no_dual_rust_owner_mismatch() {
        let mut input = ready_input("diary_cron");
        input.no_dual_scheduler_observation.rust_scheduler_identity =
            "blackbox-rust-scheduler-2".to_string();

        let decision = evaluate_scheduler_handoff_evidence(input);

        assert!(!decision.scheduler_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"no-dual-scheduler evidence is missing")
        );
    }

    #[test]
    fn scheduler_handoff_evidence_requires_no_dual_to_match_uniqueness_schedule() {
        let mut input = ready_input("backup_cron");
        input.no_dual_scheduler_observation.schedule_key = "daily:2026-05-23".to_string();

        let decision = evaluate_scheduler_handoff_evidence(input);

        assert!(!decision.scheduler_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"no-dual-scheduler evidence is missing")
        );
    }

    #[test]
    fn scheduler_handoff_evidence_requires_no_dual_to_match_uniqueness_lock_key() {
        let mut input = ready_input("diary_cron");
        input.no_dual_scheduler_observation.lock_key =
            "rust:scheduler-lock:diary_cron:other:1779382583".to_string();

        let decision = evaluate_scheduler_handoff_evidence(input);

        assert!(!decision.scheduler_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"no-dual-scheduler evidence is missing")
        );
    }

    #[test]
    fn scheduler_handoff_evidence_requires_uniqueness_to_match_handoff_domain() {
        let mut input = ready_input("backup_cron");
        input.live_scheduler_uniqueness_observation.domain = "diary_cron".to_string();

        let decision = evaluate_scheduler_handoff_evidence(input);

        assert!(!decision.scheduler_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"live scheduler uniqueness proof is missing")
        );
    }

    #[test]
    fn scheduler_handoff_evidence_allows_only_complete_supported_domains() {
        for domain in ["backup_cron", "moments_cron", "diary_cron"] {
            let decision = evaluate_scheduler_handoff_evidence(ready_input(domain));

            assert!(decision.scheduler_handoff_evidence_ready);
            assert!(decision.owner_flip_decision.missing_evidence.is_empty());
            assert_eq!(decision.stop_line, SCHEDULER_HANDOFF_EVIDENCE_STOP_LINE);
        }
    }

    #[test]
    fn scheduler_handoff_evidence_rejects_unsupported_domain() {
        let decision = evaluate_scheduler_handoff_evidence(ready_input("unsupported_domain"));

        assert!(!decision.scheduler_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"domain must be backup_cron, moments_cron, or diary_cron")
        );
    }

    #[test]
    fn stop_line_keeps_evidence_packet_non_runtime_handoff() {
        assert!(SCHEDULER_HANDOFF_EVIDENCE_STOP_LINE.contains("Phase 2 decision evidence only"));
        assert!(SCHEDULER_HANDOFF_EVIDENCE_STOP_LINE.contains("live scheduler uniqueness"));
        assert!(SCHEDULER_HANDOFF_EVIDENCE_STOP_LINE.contains("Redis SET PX NX acquisition"));
        assert!(SCHEDULER_HANDOFF_EVIDENCE_STOP_LINE.contains("duplicate-probe owner evidence"));
        assert!(SCHEDULER_HANDOFF_EVIDENCE_STOP_LINE.contains("owner-checked release evidence"));
        assert!(SCHEDULER_HANDOFF_EVIDENCE_STOP_LINE.contains("Python old-emitter shutdown"));
        assert!(SCHEDULER_HANDOFF_EVIDENCE_STOP_LINE.contains("no-dual-scheduler"));
        assert!(SCHEDULER_HANDOFF_EVIDENCE_STOP_LINE.contains("same schedule key and lock key"));
        assert!(SCHEDULER_HANDOFF_EVIDENCE_STOP_LINE.contains("proven Rust scheduler owner"));
        assert!(
            SCHEDULER_HANDOFF_EVIDENCE_STOP_LINE.contains("does not acquire production cron locks")
        );
        assert!(SCHEDULER_HANDOFF_EVIDENCE_STOP_LINE.contains("dispatch scheduled jobs"));
        assert!(SCHEDULER_HANDOFF_EVIDENCE_STOP_LINE.contains("replace Python TaskIQ scheduler"));
        assert!(SCHEDULER_HANDOFF_EVIDENCE_STOP_LINE.contains("disable Python emitters"));
        assert!(SCHEDULER_HANDOFF_EVIDENCE_STOP_LINE.contains("retire Python"));
    }
}
