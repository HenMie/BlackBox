use serde::{Deserialize, Serialize};

use crate::{
    SchedulerOwnerFlipGuardDecision, SchedulerOwnerFlipGuardInput,
    evaluate_scheduler_owner_flip_guard,
};

pub const SCHEDULER_HANDOFF_EVIDENCE_STOP_LINE: &str = "Scheduler handoff evidence is Phase 2 decision evidence only: it records job-semantics approval evidence, Rust scheduler runtime evidence, live scheduler uniqueness observation with Redis SET PX NX acquisition plus duplicate-probe owner evidence, Python old-emitter shutdown evidence, no-dual-scheduler observation, rollback behavior, in-flight duplicate rollback policy, and rollback-target evidence before any backup/moments/diary Rust scheduler owner transfer; it does not acquire production cron locks, dispatch scheduled jobs, replace Python TaskIQ scheduler, prove live duplicate suppression, disable Python emitters, transfer scheduler ownership, transfer artifact or auto-generation ownership, or retire Python.";

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct SchedulerUniquenessObservation {
    pub lock_key: String,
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

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct SchedulerNoDualObservation {
    pub rust_scheduler_identity: String,
    pub python_scheduler_identity: String,
    pub python_emitter_stopped: bool,
    pub rust_scheduler_single_owner: bool,
    pub same_schedule_key_checked: bool,
    pub evidence_ref: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct SchedulerHandoffEvidenceInput {
    pub domain: String,
    pub job_semantics_approval_evidence: String,
    pub rust_scheduler_runtime_evidence: String,
    pub live_scheduler_uniqueness_observation: SchedulerUniquenessObservation,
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

pub fn evaluate_scheduler_handoff_evidence(
    input: SchedulerHandoffEvidenceInput,
) -> SchedulerHandoffEvidenceDecision {
    let guard_input = SchedulerOwnerFlipGuardInput {
        domain: input.domain.clone(),
        job_semantics_adr_approved: has_evidence(&input.job_semantics_approval_evidence),
        rust_scheduler_runtime_ready: has_evidence(&input.rust_scheduler_runtime_evidence),
        live_scheduler_uniqueness_proven: scheduler_uniqueness_observed(
            &input.live_scheduler_uniqueness_observation,
        ),
        python_old_emitter_shutdown_proven: has_evidence(
            &input.python_old_emitter_shutdown_evidence,
        ),
        no_dual_scheduler_observed: no_dual_scheduler_observed(
            &input.no_dual_scheduler_observation,
        ),
        rollback_behavior_recorded: has_evidence(&input.rollback_behavior_evidence),
        in_flight_duplicate_policy_recorded: has_evidence(
            &input.in_flight_duplicate_policy_evidence,
        ),
        rollback_target_verified: has_evidence(&input.rollback_target_evidence),
    };
    let owner_flip_decision = evaluate_scheduler_owner_flip_guard(guard_input);

    SchedulerHandoffEvidenceDecision {
        domain: input.domain,
        scheduler_handoff_evidence_ready: owner_flip_decision.rust_scheduler_owner_flip_allowed,
        owner_flip_decision,
        stop_line: SCHEDULER_HANDOFF_EVIDENCE_STOP_LINE,
    }
}

fn has_evidence(value: &str) -> bool {
    !value.trim().is_empty()
}

fn scheduler_uniqueness_observed(observation: &SchedulerUniquenessObservation) -> bool {
    has_evidence(&observation.lock_key)
        && has_evidence(&observation.schedule_key)
        && has_evidence(&observation.rust_scheduler_owner_id)
        && has_evidence(&observation.duplicate_probe_current_owner_id)
        && has_evidence(&observation.evidence_ref)
        && observation.run_at_epoch_ms >= 0
        && observation.redis_set_px_nx_acquired
        && observation.duplicate_suppressed
        && observation.duplicate_probe_current_owner_id == observation.rust_scheduler_owner_id
        && observation.duplicate_probe_remaining_ttl_ms > 0
        && observation.observed_single_owner
}

fn no_dual_scheduler_observed(observation: &SchedulerNoDualObservation) -> bool {
    has_evidence(&observation.rust_scheduler_identity)
        && has_evidence(&observation.python_scheduler_identity)
        && has_evidence(&observation.evidence_ref)
        && observation.python_emitter_stopped
        && observation.rust_scheduler_single_owner
        && observation.same_schedule_key_checked
}

#[cfg(test)]
mod tests {
    use super::{
        SCHEDULER_HANDOFF_EVIDENCE_STOP_LINE, SchedulerHandoffEvidenceInput,
        SchedulerNoDualObservation, SchedulerUniquenessObservation,
        evaluate_scheduler_handoff_evidence,
    };

    fn ready_input(domain: &str) -> SchedulerHandoffEvidenceInput {
        SchedulerHandoffEvidenceInput {
            domain: domain.to_string(),
            job_semantics_approval_evidence: "approved job semantics ADR packet".to_string(),
            rust_scheduler_runtime_evidence: "rust scheduler role started with cron domain enabled"
                .to_string(),
            live_scheduler_uniqueness_observation: SchedulerUniquenessObservation {
                lock_key: format!("rust:scheduler-lock:{domain}:daily-2026-05-22:1779382583"),
                schedule_key: "daily:2026-05-22".to_string(),
                run_at_epoch_ms: 1_779_382_583,
                rust_scheduler_owner_id: "blackbox-rust-scheduler-1".to_string(),
                redis_set_px_nx_acquired: true,
                duplicate_suppressed: true,
                duplicate_probe_current_owner_id: "blackbox-rust-scheduler-1".to_string(),
                duplicate_probe_remaining_ttl_ms: 30_000,
                observed_single_owner: true,
                evidence_ref: "Redis SET PX NX + duplicate probe artifact".to_string(),
            },
            python_old_emitter_shutdown_evidence:
                "Python cron emitter disabled and container restarted".to_string(),
            no_dual_scheduler_observation: SchedulerNoDualObservation {
                rust_scheduler_identity: "blackbox-rust-scheduler-1".to_string(),
                python_scheduler_identity: "blackbox-taskiq-scheduler".to_string(),
                python_emitter_stopped: true,
                rust_scheduler_single_owner: true,
                same_schedule_key_checked: true,
                evidence_ref: "compose/ps plus schedule_key emission log comparison".to_string(),
            },
            rollback_behavior_evidence:
                "rollback reenables Python scheduler and removes Rust cron lane".to_string(),
            in_flight_duplicate_policy_evidence:
                "suppress duplicate in-flight schedule_key before rollback".to_string(),
            rollback_target_evidence: "Python scheduler rollback target verified".to_string(),
        }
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
        let decision = evaluate_scheduler_handoff_evidence(ready_input("table_fill"));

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
        assert!(SCHEDULER_HANDOFF_EVIDENCE_STOP_LINE.contains("Python old-emitter shutdown"));
        assert!(SCHEDULER_HANDOFF_EVIDENCE_STOP_LINE.contains("no-dual-scheduler"));
        assert!(
            SCHEDULER_HANDOFF_EVIDENCE_STOP_LINE.contains("does not acquire production cron locks")
        );
        assert!(SCHEDULER_HANDOFF_EVIDENCE_STOP_LINE.contains("dispatch scheduled jobs"));
        assert!(SCHEDULER_HANDOFF_EVIDENCE_STOP_LINE.contains("replace Python TaskIQ scheduler"));
        assert!(SCHEDULER_HANDOFF_EVIDENCE_STOP_LINE.contains("disable Python emitters"));
        assert!(SCHEDULER_HANDOFF_EVIDENCE_STOP_LINE.contains("retire Python"));
    }
}
