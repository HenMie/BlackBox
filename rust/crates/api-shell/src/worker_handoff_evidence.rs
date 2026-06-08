use serde::{Deserialize, Serialize};

use crate::{
    WorkerOwnerFlipGuardDecision, WorkerOwnerFlipGuardInput, evaluate_worker_owner_flip_guard,
};

pub const WORKER_HANDOFF_EVIDENCE_STOP_LINE: &str = "Worker handoff evidence is Phase 2 decision evidence only: it records Rust worker runtime evidence, reliable-queue or visibility-timeout evidence, retry/dead-letter evidence, Python old-consumer shutdown evidence, queue-drain observation with processing-deadline depth plus expired-processing requeue / claim-cycle evidence, no-dual-consumer observation, status closeout parity, in-flight rollback policy, and rollback-target evidence before any worker owner transfer; it does not stop Python workers, drain queues by itself, switch dequeue roles, wire reliable queues to production workers, execute jobs, transfer storage/artifact ownership, or retire Python.";

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct WorkerQueueDrainObservation {
    pub rust_ready_queue_name: String,
    pub rust_ready_queue_depth: u64,
    pub rust_processing_queue_name: String,
    pub rust_processing_queue_depth: u64,
    pub rust_processing_deadline_set_name: String,
    pub rust_processing_deadline_depth: u64,
    pub rust_dead_letter_queue_name: String,
    pub rust_dead_letter_queue_depth_observed: bool,
    pub expired_processing_requeue_evidence: String,
    pub old_owner_queue_name: String,
    pub old_owner_domain_depth: u64,
    pub old_owner_domain_filter_evidence: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct WorkerNoDualConsumerObservation {
    pub rust_consumer_identity: String,
    pub python_consumer_identity: String,
    pub python_consumer_stopped: bool,
    pub rust_consumer_single_owner: bool,
    pub evidence_ref: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum WorkerRollbackPolicyStrategy {
    Drain,
    Fail,
    Requeue,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct WorkerHandoffEvidenceInput {
    pub domain: String,
    pub rust_worker_runtime_evidence: String,
    pub reliable_queue_or_visibility_timeout_evidence: String,
    pub retry_dead_letter_policy_evidence: String,
    pub python_old_consumer_shutdown_evidence: String,
    pub queue_drain_observation: WorkerQueueDrainObservation,
    pub no_dual_consumer_observation: WorkerNoDualConsumerObservation,
    pub status_closeout_parity_evidence: String,
    pub in_flight_rollback_policy_evidence: String,
    pub rollback_target_evidence: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct WorkerHandoffEvidenceDecision {
    pub domain: String,
    pub worker_handoff_evidence_ready: bool,
    pub owner_flip_decision: WorkerOwnerFlipGuardDecision,
    pub stop_line: &'static str,
}

pub fn evaluate_worker_handoff_evidence(
    input: WorkerHandoffEvidenceInput,
) -> WorkerHandoffEvidenceDecision {
    let guard_input = WorkerOwnerFlipGuardInput {
        domain: input.domain.clone(),
        rust_worker_runtime_ready: has_evidence(&input.rust_worker_runtime_evidence),
        reliable_queue_or_visibility_timeout_ready: has_evidence(
            &input.reliable_queue_or_visibility_timeout_evidence,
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
    WorkerHandoffEvidenceDecision {
        domain: input.domain,
        worker_handoff_evidence_ready: owner_flip_decision.rust_worker_owner_flip_allowed,
        owner_flip_decision,
        stop_line: WORKER_HANDOFF_EVIDENCE_STOP_LINE,
    }
}

fn has_evidence(value: &str) -> bool {
    !value.trim().is_empty()
}

pub fn worker_rollback_policy_strategy(value: &str) -> Option<WorkerRollbackPolicyStrategy> {
    let policy = value
        .trim()
        .split(|character: char| character == ':' || character.is_whitespace())
        .next()
        .unwrap_or_default()
        .to_ascii_lowercase();

    match policy.as_str() {
        "drain" => Some(WorkerRollbackPolicyStrategy::Drain),
        "fail" => Some(WorkerRollbackPolicyStrategy::Fail),
        "requeue" => Some(WorkerRollbackPolicyStrategy::Requeue),
        _ => None,
    }
}

fn queue_drain_observed(observation: &WorkerQueueDrainObservation) -> bool {
    has_evidence(&observation.rust_ready_queue_name)
        && has_evidence(&observation.rust_processing_queue_name)
        && has_evidence(&observation.rust_processing_deadline_set_name)
        && has_evidence(&observation.rust_dead_letter_queue_name)
        && has_evidence(&observation.expired_processing_requeue_evidence)
        && has_evidence(&observation.old_owner_queue_name)
        && has_evidence(&observation.old_owner_domain_filter_evidence)
        && observation.rust_ready_queue_depth == 0
        && observation.rust_processing_queue_depth == 0
        && observation.rust_processing_deadline_depth == 0
        && observation.rust_dead_letter_queue_depth_observed
        && observation.old_owner_domain_depth == 0
        && queue_lanes_are_partitioned(observation)
}

fn no_dual_consumer_observed(observation: &WorkerNoDualConsumerObservation) -> bool {
    has_evidence(&observation.rust_consumer_identity)
        && has_evidence(&observation.python_consumer_identity)
        && has_evidence(&observation.evidence_ref)
        && observation.python_consumer_stopped
        && observation.rust_consumer_single_owner
        && observation.rust_consumer_identity.trim() != observation.python_consumer_identity.trim()
}

fn queue_lanes_are_partitioned(observation: &WorkerQueueDrainObservation) -> bool {
    let queue_names = [
        observation.rust_ready_queue_name.trim(),
        observation.rust_processing_queue_name.trim(),
        observation.rust_processing_deadline_set_name.trim(),
        observation.rust_dead_letter_queue_name.trim(),
        observation.old_owner_queue_name.trim(),
    ];

    queue_names.iter().enumerate().all(|(index, name)| {
        !name.is_empty() && !queue_names[index + 1..].iter().any(|other| other == name)
    })
}

#[cfg(test)]
mod tests {
    use super::{
        WORKER_HANDOFF_EVIDENCE_STOP_LINE, WorkerHandoffEvidenceInput,
        WorkerNoDualConsumerObservation, WorkerQueueDrainObservation, WorkerRollbackPolicyStrategy,
        evaluate_worker_handoff_evidence, worker_rollback_policy_strategy,
    };

    fn ready_input(domain: &str) -> WorkerHandoffEvidenceInput {
        WorkerHandoffEvidenceInput {
            domain: domain.to_string(),
            rust_worker_runtime_evidence: "rust worker image and role started".to_string(),
            reliable_queue_or_visibility_timeout_evidence: "processing queue lease observed"
                .to_string(),
            retry_dead_letter_policy_evidence: "retry/dead-letter drill artifact".to_string(),
            python_old_consumer_shutdown_evidence: "python worker container stopped".to_string(),
            queue_drain_observation: WorkerQueueDrainObservation {
                rust_ready_queue_name: "rust-reliable:backup-artifact-execute:ready".to_string(),
                rust_ready_queue_depth: 0,
                rust_processing_queue_name: "rust-reliable:backup-artifact-execute:processing"
                    .to_string(),
                rust_processing_queue_depth: 0,
                rust_processing_deadline_set_name:
                    "rust-reliable:backup-artifact-execute:processing-deadline".to_string(),
                rust_processing_deadline_depth: 0,
                rust_dead_letter_queue_name: "rust-reliable:backup-artifact-execute:dead-letter"
                    .to_string(),
                rust_dead_letter_queue_depth_observed: true,
                expired_processing_requeue_evidence:
                    "claim-cycle summary recorded expired processing requeue check before drain"
                        .to_string(),
                old_owner_queue_name: "taskiq".to_string(),
                old_owner_domain_depth: 0,
                old_owner_domain_filter_evidence:
                    "filtered taskiq payloads for app.services.backup:backup_user_task".to_string(),
            },
            no_dual_consumer_observation: WorkerNoDualConsumerObservation {
                rust_consumer_identity: "blackbox-rust-backup-worker".to_string(),
                python_consumer_identity: "blackbox-taskiq-worker".to_string(),
                python_consumer_stopped: true,
                rust_consumer_single_owner: true,
                evidence_ref: "ps/compose and queue inspection artifact".to_string(),
            },
            status_closeout_parity_evidence: "AsyncJob completed/failed closeout parity"
                .to_string(),
            in_flight_rollback_policy_evidence: "drain: active Rust queue then rollback"
                .to_string(),
            rollback_target_evidence: "Python rollback target verified".to_string(),
        }
    }

    #[test]
    fn worker_handoff_evidence_blocks_missing_shutdown_and_drain() {
        let mut input = ready_input("backup_artifact_execute");
        input.python_old_consumer_shutdown_evidence.clear();
        input.queue_drain_observation.rust_ready_queue_depth = 1;

        let decision = evaluate_worker_handoff_evidence(input);

        assert!(!decision.worker_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"Python old-consumer shutdown proof is missing")
        );
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"queue drain observation is missing")
        );
    }

    #[test]
    fn worker_handoff_evidence_blocks_missing_expired_processing_requeue_evidence() {
        let mut input = ready_input("backup_artifact_execute");
        input
            .queue_drain_observation
            .expired_processing_requeue_evidence
            .clear();

        let decision = evaluate_worker_handoff_evidence(input);

        assert!(!decision.worker_handoff_evidence_ready);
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
    fn worker_handoff_evidence_blocks_outstanding_processing_deadline_leases() {
        let mut input = ready_input("backup_artifact_execute");
        input.queue_drain_observation.rust_processing_deadline_depth = 1;

        let decision = evaluate_worker_handoff_evidence(input);

        assert!(!decision.worker_handoff_evidence_ready);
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
    fn worker_handoff_evidence_blocks_old_owner_queue_aliasing_rust_lanes() {
        let mut input = ready_input("backup_artifact_execute");
        input.queue_drain_observation.old_owner_queue_name =
            input.queue_drain_observation.rust_ready_queue_name.clone();

        let decision = evaluate_worker_handoff_evidence(input);

        assert!(!decision.worker_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"queue drain observation is missing")
        );
    }

    #[test]
    fn worker_handoff_evidence_blocks_overlapping_rust_queue_lanes() {
        let mut input = ready_input("restore_executor");
        input.queue_drain_observation.rust_processing_queue_name =
            input.queue_drain_observation.rust_ready_queue_name.clone();

        let decision = evaluate_worker_handoff_evidence(input);

        assert!(!decision.worker_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"queue drain observation is missing")
        );
    }

    #[test]
    fn worker_handoff_evidence_blocks_dual_consumer_windows() {
        let mut input = ready_input("export_artifact_execute");
        input.no_dual_consumer_observation.python_consumer_stopped = false;

        let decision = evaluate_worker_handoff_evidence(input);

        assert!(!decision.worker_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"no-dual-consumer evidence is missing")
        );
    }

    #[test]
    fn worker_handoff_evidence_blocks_shared_consumer_identity() {
        let mut input = ready_input("diary_generation");
        input.no_dual_consumer_observation.python_consumer_identity = input
            .no_dual_consumer_observation
            .rust_consumer_identity
            .clone();

        let decision = evaluate_worker_handoff_evidence(input);

        assert!(!decision.worker_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"no-dual-consumer evidence is missing")
        );
    }

    #[test]
    fn worker_handoff_evidence_blocks_vague_rollback_policy_text() {
        let mut input = ready_input("backup_artifact_execute");
        input.in_flight_rollback_policy_evidence =
            "operator recorded rollback notes for active work".to_string();

        let decision = evaluate_worker_handoff_evidence(input);

        assert!(!decision.worker_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"in-flight rollback policy is not recorded")
        );
    }

    #[test]
    fn worker_handoff_evidence_accepts_only_explicit_rollback_policy_strategies() {
        assert_eq!(
            worker_rollback_policy_strategy("drain: active Rust queue then rollback"),
            Some(WorkerRollbackPolicyStrategy::Drain)
        );
        assert_eq!(
            worker_rollback_policy_strategy("fail active candidate envelope on rollback"),
            Some(WorkerRollbackPolicyStrategy::Fail)
        );
        assert_eq!(
            worker_rollback_policy_strategy("requeue: active processing payloads to Python owner"),
            Some(WorkerRollbackPolicyStrategy::Requeue)
        );
        assert_eq!(
            worker_rollback_policy_strategy("suppress duplicate active work"),
            None
        );
        assert_eq!(worker_rollback_policy_strategy(""), None);
    }

    #[test]
    fn worker_handoff_evidence_allows_only_complete_supported_domains() {
        for domain in [
            "memory_writeback_finalize",
            "memory_rebuild_table_fill_all",
            "export_artifact_execute",
            "backup_artifact_execute",
            "restore_executor",
            "maintenance_error_log_cleanup",
            "moments_publish_ai_reply",
            "diary_generation",
        ] {
            let decision = evaluate_worker_handoff_evidence(ready_input(domain));

            assert!(decision.worker_handoff_evidence_ready);
            assert!(decision.owner_flip_decision.missing_evidence.is_empty());
            assert_eq!(decision.stop_line, WORKER_HANDOFF_EVIDENCE_STOP_LINE);
        }
    }

    #[test]
    fn worker_handoff_evidence_rejects_unsupported_domain() {
        let decision = evaluate_worker_handoff_evidence(ready_input("scheduler_lock_scaffold"));

        assert!(!decision.worker_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"domain must be a supported worker owner-flip domain")
        );
    }

    #[test]
    fn stop_line_keeps_evidence_packet_non_runtime_handoff() {
        assert!(WORKER_HANDOFF_EVIDENCE_STOP_LINE.contains("Phase 2 decision evidence only"));
        assert!(WORKER_HANDOFF_EVIDENCE_STOP_LINE.contains("queue-drain observation"));
        assert!(WORKER_HANDOFF_EVIDENCE_STOP_LINE.contains("processing-deadline depth"));
        assert!(WORKER_HANDOFF_EVIDENCE_STOP_LINE.contains("expired-processing requeue"));
        assert!(WORKER_HANDOFF_EVIDENCE_STOP_LINE.contains("claim-cycle evidence"));
        assert!(WORKER_HANDOFF_EVIDENCE_STOP_LINE.contains("no-dual-consumer observation"));
        assert!(WORKER_HANDOFF_EVIDENCE_STOP_LINE.contains("does not stop Python workers"));
        assert!(WORKER_HANDOFF_EVIDENCE_STOP_LINE.contains("drain queues by itself"));
        assert!(
            WORKER_HANDOFF_EVIDENCE_STOP_LINE
                .contains("wire reliable queues to production workers")
        );
        assert!(WORKER_HANDOFF_EVIDENCE_STOP_LINE.contains("retire Python"));
    }
}
