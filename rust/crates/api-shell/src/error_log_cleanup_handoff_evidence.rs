use serde::{Deserialize, Serialize};

use crate::{
    ERROR_LOG_CLEANUP_RUNTIME_DOMAIN, WorkerOwnerFlipGuardDecision, WorkerOwnerFlipGuardInput,
    evaluate_worker_owner_flip_guard, worker_rollback_policy_strategy,
};

pub const ERROR_LOG_CLEANUP_HANDOFF_EVIDENCE_STOP_LINE: &str = "Error-log cleanup handoff evidence is Phase 2 decision evidence only: it records Rust admin trigger evidence, Rust maintenance worker runtime evidence, visibility-timeout or queue-lease evidence, retry/dead-letter evidence, Python admin old-emitter shutdown evidence, Python TaskIQ old-consumer shutdown evidence, queue-drain observation with processing-deadline depth plus expired-processing requeue / claim-cycle evidence, no-dual-consumer observation, deleted-count/status closeout parity, in-flight rollback policy, and Python rollback-target evidence before any maintenance_error_log_cleanup owner transfer; it does not disable Python gates, stop Python workers, drain queues by itself, switch broad admin ownership, wire reliable queues to production workers, execute cleanup, transfer scheduler ownership, broaden /api, or retire Python.";

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ErrorLogCleanupQueueDrainObservation {
    pub rust_ready_queue_name: String,
    pub rust_ready_queue_depth: u64,
    pub rust_processing_queue_name: String,
    pub rust_processing_queue_depth: u64,
    pub rust_processing_deadline_set_name: String,
    pub rust_processing_deadline_depth: u64,
    pub rust_dead_letter_queue_name: String,
    pub rust_dead_letter_queue_depth_observed: bool,
    pub expired_processing_requeue_evidence: String,
    pub python_taskiq_queue_name: String,
    pub python_cleanup_task_depth: u64,
    pub python_cleanup_task_filter_evidence: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ErrorLogCleanupNoDualConsumerObservation {
    pub rust_maintenance_worker_identity: String,
    pub python_taskiq_worker_identity: String,
    pub python_worker_stopped: bool,
    pub rust_worker_single_owner: bool,
    pub same_retention_envelope_checked: bool,
    pub evidence_ref: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ErrorLogCleanupHandoffEvidenceInput {
    pub domain: String,
    pub rust_admin_trigger_evidence: String,
    pub rust_worker_runtime_evidence: String,
    pub visibility_timeout_or_queue_lease_evidence: String,
    pub retry_dead_letter_policy_evidence: String,
    pub python_old_emitter_shutdown_evidence: String,
    pub python_old_consumer_shutdown_evidence: String,
    pub queue_drain_observation: ErrorLogCleanupQueueDrainObservation,
    pub no_dual_consumer_observation: ErrorLogCleanupNoDualConsumerObservation,
    pub status_closeout_parity_evidence: String,
    pub in_flight_rollback_policy_evidence: String,
    pub rollback_target_evidence: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ErrorLogCleanupHandoffEvidenceDecision {
    pub domain: String,
    pub error_log_cleanup_handoff_evidence_ready: bool,
    pub missing_evidence: Vec<&'static str>,
    pub owner_flip_decision: WorkerOwnerFlipGuardDecision,
    pub stop_line: &'static str,
}

pub fn evaluate_error_log_cleanup_handoff_evidence(
    input: ErrorLogCleanupHandoffEvidenceInput,
) -> ErrorLogCleanupHandoffEvidenceDecision {
    let mut missing_evidence = Vec::new();

    if input.domain != ERROR_LOG_CLEANUP_RUNTIME_DOMAIN {
        missing_evidence.push("domain must be maintenance_error_log_cleanup");
    }
    if !has_evidence(&input.rust_admin_trigger_evidence) {
        missing_evidence.push("Rust admin cleanup trigger evidence is missing");
    }
    if !has_evidence(&input.python_old_emitter_shutdown_evidence) {
        missing_evidence.push("Python old-emitter shutdown proof is missing");
    }

    let guard_input = WorkerOwnerFlipGuardInput {
        domain: input.domain.clone(),
        rust_worker_runtime_ready: has_evidence(&input.rust_worker_runtime_evidence),
        reliable_queue_or_visibility_timeout_ready: has_evidence(
            &input.visibility_timeout_or_queue_lease_evidence,
        ),
        retry_dead_letter_policy_ready: has_evidence(&input.retry_dead_letter_policy_evidence),
        python_old_consumer_shutdown_proven: has_evidence(
            &input.python_old_consumer_shutdown_evidence,
        ),
        queue_drain_observed: queue_drain_observed(&input.queue_drain_observation),
        no_dual_consumer_observed: no_dual_consumer_observed(&input.no_dual_consumer_observation),
        status_closeout_parity_proven: has_evidence(&input.status_closeout_parity_evidence),
        in_flight_rollback_policy_recorded: has_evidence(&input.in_flight_rollback_policy_evidence)
            && worker_rollback_policy_strategy(&input.in_flight_rollback_policy_evidence).is_some(),
        rollback_target_verified: has_evidence(&input.rollback_target_evidence),
    };
    let owner_flip_decision = evaluate_worker_owner_flip_guard(guard_input);
    let error_log_cleanup_handoff_evidence_ready =
        missing_evidence.is_empty() && owner_flip_decision.rust_worker_owner_flip_allowed;

    ErrorLogCleanupHandoffEvidenceDecision {
        domain: input.domain,
        error_log_cleanup_handoff_evidence_ready,
        missing_evidence,
        owner_flip_decision,
        stop_line: ERROR_LOG_CLEANUP_HANDOFF_EVIDENCE_STOP_LINE,
    }
}

fn has_evidence(value: &str) -> bool {
    !value.trim().is_empty()
}

fn queue_drain_observed(observation: &ErrorLogCleanupQueueDrainObservation) -> bool {
    has_evidence(&observation.rust_ready_queue_name)
        && has_evidence(&observation.rust_processing_queue_name)
        && has_evidence(&observation.rust_processing_deadline_set_name)
        && has_evidence(&observation.rust_dead_letter_queue_name)
        && has_evidence(&observation.expired_processing_requeue_evidence)
        && has_evidence(&observation.python_taskiq_queue_name)
        && has_evidence(&observation.python_cleanup_task_filter_evidence)
        && observation.rust_ready_queue_depth == 0
        && observation.rust_processing_queue_depth == 0
        && observation.rust_processing_deadline_depth == 0
        && observation.rust_dead_letter_queue_depth_observed
        && observation.python_cleanup_task_depth == 0
        && queue_lanes_are_partitioned(observation)
}

fn no_dual_consumer_observed(observation: &ErrorLogCleanupNoDualConsumerObservation) -> bool {
    has_evidence(&observation.rust_maintenance_worker_identity)
        && has_evidence(&observation.python_taskiq_worker_identity)
        && has_evidence(&observation.evidence_ref)
        && observation.python_worker_stopped
        && observation.rust_worker_single_owner
        && observation.same_retention_envelope_checked
        && observation.rust_maintenance_worker_identity.trim()
            != observation.python_taskiq_worker_identity.trim()
}

fn queue_lanes_are_partitioned(observation: &ErrorLogCleanupQueueDrainObservation) -> bool {
    let queue_names = [
        observation.rust_ready_queue_name.trim(),
        observation.rust_processing_queue_name.trim(),
        observation.rust_processing_deadline_set_name.trim(),
        observation.rust_dead_letter_queue_name.trim(),
        observation.python_taskiq_queue_name.trim(),
    ];

    queue_names.iter().enumerate().all(|(index, name)| {
        !name.is_empty() && !queue_names[index + 1..].iter().any(|other| other == name)
    })
}

#[cfg(test)]
mod tests {
    use super::{
        ERROR_LOG_CLEANUP_HANDOFF_EVIDENCE_STOP_LINE, ErrorLogCleanupHandoffEvidenceInput,
        ErrorLogCleanupNoDualConsumerObservation, ErrorLogCleanupQueueDrainObservation,
        evaluate_error_log_cleanup_handoff_evidence,
    };

    fn ready_input() -> ErrorLogCleanupHandoffEvidenceInput {
        ErrorLogCleanupHandoffEvidenceInput {
            domain: "maintenance_error_log_cleanup".to_string(),
            rust_admin_trigger_evidence:
                "POST /api/admin/error-logs/cleanup enqueued rust maintenance envelope".to_string(),
            rust_worker_runtime_evidence: "blackbox-rust-maintenance-worker consumed envelope"
                .to_string(),
            visibility_timeout_or_queue_lease_evidence: "300000ms lease observed".to_string(),
            retry_dead_letter_policy_evidence: "3-attempt retry/dead-letter drill artifact"
                .to_string(),
            python_old_emitter_shutdown_evidence:
                "PYTHON_ERROR_LOG_CLEANUP_EMITTER_ENABLED=false in production runtime".to_string(),
            python_old_consumer_shutdown_evidence:
                "PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED=false and TaskIQ worker drained"
                    .to_string(),
            queue_drain_observation: ErrorLogCleanupQueueDrainObservation {
                rust_ready_queue_name: "rust-maintenance-error-log-cleanup".to_string(),
                rust_ready_queue_depth: 0,
                rust_processing_queue_name: "rust-maintenance-error-log-cleanup:processing"
                    .to_string(),
                rust_processing_queue_depth: 0,
                rust_processing_deadline_set_name:
                    "rust-maintenance-error-log-cleanup:processing-deadline".to_string(),
                rust_processing_deadline_depth: 0,
                rust_dead_letter_queue_name: "rust-maintenance-error-log-cleanup-dead-letter"
                    .to_string(),
                rust_dead_letter_queue_depth_observed: true,
                expired_processing_requeue_evidence:
                    "claim-cycle summary recorded cleanup expired processing requeue before drain"
                        .to_string(),
                python_taskiq_queue_name: "taskiq".to_string(),
                python_cleanup_task_depth: 0,
                python_cleanup_task_filter_evidence:
                    "filtered TaskIQ payloads for app.services.error_log:cleanup_error_logs_task"
                        .to_string(),
            },
            no_dual_consumer_observation: ErrorLogCleanupNoDualConsumerObservation {
                rust_maintenance_worker_identity: "blackbox-rust-maintenance-worker".to_string(),
                python_taskiq_worker_identity: "blackbox-taskiq-worker".to_string(),
                python_worker_stopped: true,
                rust_worker_single_owner: true,
                same_retention_envelope_checked: true,
                evidence_ref: "same retention_days/requested_at envelope inspected".to_string(),
            },
            status_closeout_parity_evidence: "deleted-count cleanup_completed response parity"
                .to_string(),
            in_flight_rollback_policy_evidence:
                "drain active Rust cleanup envelopes before Python rollback handles new requests"
                    .to_string(),
            rollback_target_evidence: "Python admin cleanup route and TaskIQ worker verified"
                .to_string(),
        }
    }

    #[test]
    fn error_log_cleanup_handoff_requires_both_python_emitter_and_consumer_shutdown() {
        let mut input = ready_input();
        input.python_old_emitter_shutdown_evidence.clear();
        input.python_old_consumer_shutdown_evidence.clear();

        let decision = evaluate_error_log_cleanup_handoff_evidence(input);

        assert!(!decision.error_log_cleanup_handoff_evidence_ready);
        assert!(
            decision
                .missing_evidence
                .contains(&"Python old-emitter shutdown proof is missing")
        );
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"Python old-consumer shutdown proof is missing")
        );
    }

    #[test]
    fn error_log_cleanup_handoff_requires_queue_drain_and_no_dual_consumer() {
        let mut input = ready_input();
        input.queue_drain_observation.rust_ready_queue_depth = 1;
        input
            .no_dual_consumer_observation
            .same_retention_envelope_checked = false;

        let decision = evaluate_error_log_cleanup_handoff_evidence(input);

        assert!(!decision.error_log_cleanup_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"queue drain observation is missing")
        );
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"no-dual-consumer evidence is missing")
        );
    }

    #[test]
    fn error_log_cleanup_handoff_blocks_outstanding_processing_deadline_leases() {
        let mut input = ready_input();
        input.queue_drain_observation.rust_processing_deadline_depth = 1;

        let decision = evaluate_error_log_cleanup_handoff_evidence(input);

        assert!(!decision.error_log_cleanup_handoff_evidence_ready);
        assert!(decision.missing_evidence.is_empty());
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"queue drain observation is missing")
        );
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .iter()
                .all(|evidence| *evidence != "Python old-consumer shutdown proof is missing")
        );
    }

    #[test]
    fn error_log_cleanup_handoff_blocks_missing_expired_processing_requeue_evidence() {
        let mut input = ready_input();
        input
            .queue_drain_observation
            .expired_processing_requeue_evidence
            .clear();

        let decision = evaluate_error_log_cleanup_handoff_evidence(input);

        assert!(!decision.error_log_cleanup_handoff_evidence_ready);
        assert!(decision.missing_evidence.is_empty());
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"queue drain observation is missing")
        );
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .iter()
                .all(|evidence| *evidence != "Python old-consumer shutdown proof is missing")
        );
    }

    #[test]
    fn error_log_cleanup_handoff_blocks_old_owner_queue_aliasing_rust_lanes() {
        let mut input = ready_input();
        input.queue_drain_observation.python_taskiq_queue_name =
            input.queue_drain_observation.rust_ready_queue_name.clone();

        let decision = evaluate_error_log_cleanup_handoff_evidence(input);

        assert!(!decision.error_log_cleanup_handoff_evidence_ready);
        assert!(decision.missing_evidence.is_empty());
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"queue drain observation is missing")
        );
    }

    #[test]
    fn error_log_cleanup_handoff_blocks_overlapping_rust_queue_lanes() {
        let mut input = ready_input();
        input.queue_drain_observation.rust_processing_queue_name =
            input.queue_drain_observation.rust_ready_queue_name.clone();

        let decision = evaluate_error_log_cleanup_handoff_evidence(input);

        assert!(!decision.error_log_cleanup_handoff_evidence_ready);
        assert!(decision.missing_evidence.is_empty());
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"queue drain observation is missing")
        );
    }

    #[test]
    fn error_log_cleanup_handoff_blocks_shared_consumer_identity() {
        let mut input = ready_input();
        input
            .no_dual_consumer_observation
            .python_taskiq_worker_identity = input
            .no_dual_consumer_observation
            .rust_maintenance_worker_identity
            .clone();

        let decision = evaluate_error_log_cleanup_handoff_evidence(input);

        assert!(!decision.error_log_cleanup_handoff_evidence_ready);
        assert!(decision.missing_evidence.is_empty());
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"no-dual-consumer evidence is missing")
        );
    }

    #[test]
    fn error_log_cleanup_handoff_blocks_vague_rollback_policy_text() {
        let mut input = ready_input();
        input.in_flight_rollback_policy_evidence =
            "operator recorded rollback notes for active cleanup work".to_string();

        let decision = evaluate_error_log_cleanup_handoff_evidence(input);

        assert!(!decision.error_log_cleanup_handoff_evidence_ready);
        assert!(decision.missing_evidence.is_empty());
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"in-flight rollback policy is not recorded")
        );
    }

    #[test]
    fn error_log_cleanup_handoff_allows_only_complete_domain_evidence() {
        let decision = evaluate_error_log_cleanup_handoff_evidence(ready_input());

        assert!(decision.error_log_cleanup_handoff_evidence_ready);
        assert!(decision.missing_evidence.is_empty());
        assert!(decision.owner_flip_decision.missing_evidence.is_empty());
        assert_eq!(
            decision.stop_line,
            ERROR_LOG_CLEANUP_HANDOFF_EVIDENCE_STOP_LINE
        );
    }

    #[test]
    fn error_log_cleanup_handoff_rejects_wrong_domain() {
        let mut input = ready_input();
        input.domain = "backup_artifact_execute".to_string();

        let decision = evaluate_error_log_cleanup_handoff_evidence(input);

        assert!(!decision.error_log_cleanup_handoff_evidence_ready);
        assert!(
            decision
                .missing_evidence
                .contains(&"domain must be maintenance_error_log_cleanup")
        );
    }

    #[test]
    fn error_log_cleanup_handoff_stop_line_keeps_nonclaims_explicit() {
        assert!(
            ERROR_LOG_CLEANUP_HANDOFF_EVIDENCE_STOP_LINE.contains("Phase 2 decision evidence only")
        );
        assert!(
            ERROR_LOG_CLEANUP_HANDOFF_EVIDENCE_STOP_LINE.contains("Rust admin trigger evidence")
        );
        assert!(
            ERROR_LOG_CLEANUP_HANDOFF_EVIDENCE_STOP_LINE
                .contains("Python admin old-emitter shutdown evidence")
        );
        assert!(
            ERROR_LOG_CLEANUP_HANDOFF_EVIDENCE_STOP_LINE
                .contains("Python TaskIQ old-consumer shutdown evidence")
        );
        assert!(ERROR_LOG_CLEANUP_HANDOFF_EVIDENCE_STOP_LINE.contains("queue-drain observation"));
        assert!(ERROR_LOG_CLEANUP_HANDOFF_EVIDENCE_STOP_LINE.contains("processing-deadline depth"));
        assert!(
            ERROR_LOG_CLEANUP_HANDOFF_EVIDENCE_STOP_LINE.contains("expired-processing requeue")
        );
        assert!(ERROR_LOG_CLEANUP_HANDOFF_EVIDENCE_STOP_LINE.contains("claim-cycle evidence"));
        assert!(
            ERROR_LOG_CLEANUP_HANDOFF_EVIDENCE_STOP_LINE.contains("no-dual-consumer observation")
        );
        assert!(
            ERROR_LOG_CLEANUP_HANDOFF_EVIDENCE_STOP_LINE.contains("does not disable Python gates")
        );
        assert!(ERROR_LOG_CLEANUP_HANDOFF_EVIDENCE_STOP_LINE.contains("execute cleanup"));
        assert!(ERROR_LOG_CLEANUP_HANDOFF_EVIDENCE_STOP_LINE.contains("broaden /api"));
        assert!(ERROR_LOG_CLEANUP_HANDOFF_EVIDENCE_STOP_LINE.contains("retire Python"));
    }
}
