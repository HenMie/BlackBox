use serde::{Deserialize, Serialize};

pub const WORKER_OWNER_FLIP_GUARD_STOP_LINE: &str = "Worker owner-flip guard is Phase 2 prep only: it turns Rust worker readiness, reliable queue or visibility-timeout readiness, retry/dead-letter policy, Python old-consumer shutdown, queue drain observation, no-dual-consumer evidence, status closeout parity, in-flight rollback policy, and rollback-target verification into an explicit decision gate before any Rust worker owner adoption; it does not stop Python workers, drain queues, switch dequeue roles, wire the reliable-queue adapter to production, execute jobs, transfer storage/artifact or auto-generation ownership, or retire Python.";
pub const SUPPORTED_WORKER_OWNER_FLIP_DOMAINS: [&str; 8] = [
    "memory_writeback_finalize",
    "memory_rebuild_table_fill_all",
    "export_artifact_execute",
    "backup_artifact_execute",
    "restore_executor",
    "maintenance_error_log_cleanup",
    "moments_publish_ai_reply",
    "diary_generation",
];

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct WorkerOwnerFlipGuardInput {
    pub domain: String,
    pub rust_worker_runtime_ready: bool,
    pub reliable_queue_or_visibility_timeout_ready: bool,
    pub retry_dead_letter_policy_ready: bool,
    pub python_old_consumer_shutdown_proven: bool,
    pub queue_drain_observed: bool,
    pub no_dual_consumer_observed: bool,
    pub status_closeout_parity_proven: bool,
    pub in_flight_rollback_policy_recorded: bool,
    pub rollback_target_verified: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct WorkerOwnerFlipGuardDecision {
    pub domain: String,
    pub rust_worker_owner_flip_allowed: bool,
    pub missing_evidence: Vec<&'static str>,
    pub current_owner: &'static str,
    pub required_rollback_policy: &'static str,
    pub stop_line: &'static str,
}

pub fn evaluate_worker_owner_flip_guard(
    input: WorkerOwnerFlipGuardInput,
) -> WorkerOwnerFlipGuardDecision {
    let mut missing_evidence = Vec::new();
    if !is_supported_worker_domain(&input.domain) {
        missing_evidence.push("domain must be a supported worker owner-flip domain");
    }
    if !input.rust_worker_runtime_ready {
        missing_evidence.push("Rust worker runtime readiness is not proven");
    }
    if !input.reliable_queue_or_visibility_timeout_ready {
        missing_evidence.push("reliable queue or visibility-timeout readiness is not proven");
    }
    if !input.retry_dead_letter_policy_ready {
        missing_evidence.push("retry/dead-letter policy is not proven");
    }
    if !input.python_old_consumer_shutdown_proven {
        missing_evidence.push("Python old-consumer shutdown proof is missing");
    }
    if !input.queue_drain_observed {
        missing_evidence.push("queue drain observation is missing");
    }
    if !input.no_dual_consumer_observed {
        missing_evidence.push("no-dual-consumer evidence is missing");
    }
    if !input.status_closeout_parity_proven {
        missing_evidence.push("status closeout parity is not proven");
    }
    if !input.in_flight_rollback_policy_recorded {
        missing_evidence.push("in-flight rollback policy is not recorded");
    }
    if !input.rollback_target_verified {
        missing_evidence.push("Python rollback target verification is missing");
    }

    WorkerOwnerFlipGuardDecision {
        domain: input.domain,
        rust_worker_owner_flip_allowed: missing_evidence.is_empty(),
        missing_evidence,
        current_owner: "python TaskIQ worker or current production worker lane",
        required_rollback_policy: "drain or requeue active owner queue, forbid dual consumers for the same job identity, preserve status closeout ownership, and verify Python rollback target before widening worker ownership",
        stop_line: WORKER_OWNER_FLIP_GUARD_STOP_LINE,
    }
}

fn is_supported_worker_domain(domain: &str) -> bool {
    SUPPORTED_WORKER_OWNER_FLIP_DOMAINS.contains(&domain)
}

#[cfg(test)]
mod tests {
    use super::{
        SUPPORTED_WORKER_OWNER_FLIP_DOMAINS, WORKER_OWNER_FLIP_GUARD_STOP_LINE,
        WorkerOwnerFlipGuardInput, evaluate_worker_owner_flip_guard,
    };

    fn ready_input(domain: &str) -> WorkerOwnerFlipGuardInput {
        WorkerOwnerFlipGuardInput {
            domain: domain.to_string(),
            rust_worker_runtime_ready: true,
            reliable_queue_or_visibility_timeout_ready: true,
            retry_dead_letter_policy_ready: true,
            python_old_consumer_shutdown_proven: true,
            queue_drain_observed: true,
            no_dual_consumer_observed: true,
            status_closeout_parity_proven: true,
            in_flight_rollback_policy_recorded: true,
            rollback_target_verified: true,
        }
    }

    #[test]
    fn worker_owner_flip_guard_blocks_current_missing_evidence() {
        let decision = evaluate_worker_owner_flip_guard(WorkerOwnerFlipGuardInput {
            domain: "backup_artifact_execute".to_string(),
            rust_worker_runtime_ready: false,
            reliable_queue_or_visibility_timeout_ready: false,
            retry_dead_letter_policy_ready: false,
            python_old_consumer_shutdown_proven: false,
            queue_drain_observed: false,
            no_dual_consumer_observed: false,
            status_closeout_parity_proven: false,
            in_flight_rollback_policy_recorded: false,
            rollback_target_verified: false,
        });

        assert!(!decision.rust_worker_owner_flip_allowed);
        assert!(
            decision
                .missing_evidence
                .contains(&"Rust worker runtime readiness is not proven")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"Python old-consumer shutdown proof is missing")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"queue drain observation is missing")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"no-dual-consumer evidence is missing")
        );
        assert!(decision.current_owner.contains("python TaskIQ worker"));
    }

    #[test]
    fn worker_owner_flip_guard_allows_only_when_every_domain_gate_is_present() {
        assert_eq!(
            SUPPORTED_WORKER_OWNER_FLIP_DOMAINS,
            [
                "memory_writeback_finalize",
                "memory_rebuild_table_fill_all",
                "export_artifact_execute",
                "backup_artifact_execute",
                "restore_executor",
                "maintenance_error_log_cleanup",
                "moments_publish_ai_reply",
                "diary_generation",
            ]
        );
        for domain in SUPPORTED_WORKER_OWNER_FLIP_DOMAINS {
            let decision = evaluate_worker_owner_flip_guard(ready_input(domain));

            assert!(decision.rust_worker_owner_flip_allowed);
            assert!(decision.missing_evidence.is_empty());
            assert!(
                decision
                    .required_rollback_policy
                    .contains("forbid dual consumers")
            );
            assert!(
                decision
                    .required_rollback_policy
                    .contains("verify Python rollback target")
            );
        }
    }

    #[test]
    fn worker_owner_flip_guard_rejects_unsupported_domains() {
        let decision = evaluate_worker_owner_flip_guard(ready_input("scheduler_lock_scaffold"));

        assert!(!decision.rust_worker_owner_flip_allowed);
        assert!(
            decision
                .missing_evidence
                .contains(&"domain must be a supported worker owner-flip domain")
        );
    }

    #[test]
    fn worker_owner_flip_guard_stop_line_is_non_runtime_handoff() {
        assert!(WORKER_OWNER_FLIP_GUARD_STOP_LINE.contains("Phase 2 prep only"));
        assert!(WORKER_OWNER_FLIP_GUARD_STOP_LINE.contains("old-consumer shutdown"));
        assert!(WORKER_OWNER_FLIP_GUARD_STOP_LINE.contains("queue drain observation"));
        assert!(WORKER_OWNER_FLIP_GUARD_STOP_LINE.contains("no-dual-consumer"));
        assert!(WORKER_OWNER_FLIP_GUARD_STOP_LINE.contains("does not stop Python workers"));
        assert!(WORKER_OWNER_FLIP_GUARD_STOP_LINE.contains("drain queues"));
        assert!(
            WORKER_OWNER_FLIP_GUARD_STOP_LINE
                .contains("wire the reliable-queue adapter to production")
        );
        assert!(WORKER_OWNER_FLIP_GUARD_STOP_LINE.contains("retire Python"));
    }
}
