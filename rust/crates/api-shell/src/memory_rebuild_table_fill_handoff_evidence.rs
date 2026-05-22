use serde::{Deserialize, Serialize};

use crate::{
    MemoryRebuildOwnerFlipGuardDecision, MemoryRebuildOwnerFlipGuardInput,
    evaluate_memory_rebuild_owner_flip_guard,
};

pub const MEMORY_REBUILD_TABLE_FILL_HANDOFF_EVIDENCE_STOP_LINE: &str = "Memory rebuild table_fill/all handoff evidence is Phase 2 decision evidence only: it records Rust table-fill runtime parity evidence, finalize/token follow-up evidence, Python old-emitter shutdown evidence, queue partition observation, no-dual-consumer observation, in-flight rollback policy, and rollback-target evidence before any table_fill/all Rust queue adoption; it does not enqueue table_fill/all Rust jobs, disable Python producers, change TaskIQ discovery, wire Rust queues to production, migrate table-fill runtime ownership, transfer public memory route ownership, or retire Python.";

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryRebuildTableFillQueuePartitionObservation {
    pub mode: String,
    pub rust_queue_name: String,
    pub rust_ready_queue_depth: u64,
    pub rust_processing_queue_name: String,
    pub rust_processing_queue_depth: u64,
    pub old_owner_queue_name: String,
    pub old_owner_domain_depth: u64,
    pub same_async_job_checked: bool,
    pub evidence_ref: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryRebuildTableFillNoDualConsumerObservation {
    pub rust_consumer_identity: String,
    pub python_consumer_identity: String,
    pub python_consumer_stopped: bool,
    pub rust_consumer_single_owner: bool,
    pub same_async_job_checked: bool,
    pub evidence_ref: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryRebuildTableFillHandoffEvidenceInput {
    pub mode: String,
    pub rust_table_fill_runtime_evidence: String,
    pub rust_finalize_followup_evidence: String,
    pub python_old_emitter_shutdown_evidence: String,
    pub queue_partition_observation: MemoryRebuildTableFillQueuePartitionObservation,
    pub no_dual_consumer_observation: MemoryRebuildTableFillNoDualConsumerObservation,
    pub in_flight_rollback_policy_evidence: String,
    pub rollback_target_evidence: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryRebuildTableFillHandoffEvidenceDecision {
    pub mode: String,
    pub table_fill_handoff_evidence_ready: bool,
    pub owner_flip_decision: MemoryRebuildOwnerFlipGuardDecision,
    pub stop_line: &'static str,
}

pub fn evaluate_memory_rebuild_table_fill_handoff_evidence(
    input: MemoryRebuildTableFillHandoffEvidenceInput,
) -> MemoryRebuildTableFillHandoffEvidenceDecision {
    let guard_input = MemoryRebuildOwnerFlipGuardInput {
        mode: input.mode.clone(),
        rust_table_fill_runtime_ready: has_evidence(&input.rust_table_fill_runtime_evidence),
        rust_finalize_followup_ready: has_evidence(&input.rust_finalize_followup_evidence),
        python_old_emitter_shutdown_proven: has_evidence(
            &input.python_old_emitter_shutdown_evidence,
        ),
        queue_partition_observed: queue_partition_observed(&input.queue_partition_observation),
        no_dual_consumer_observed: no_dual_consumer_observed(&input.no_dual_consumer_observation),
        in_flight_rollback_policy_recorded: has_evidence(&input.in_flight_rollback_policy_evidence),
        rollback_target_verified: has_evidence(&input.rollback_target_evidence),
    };
    let owner_flip_decision = evaluate_memory_rebuild_owner_flip_guard(guard_input);

    MemoryRebuildTableFillHandoffEvidenceDecision {
        mode: input.mode,
        table_fill_handoff_evidence_ready: owner_flip_decision.rust_owner_flip_allowed,
        owner_flip_decision,
        stop_line: MEMORY_REBUILD_TABLE_FILL_HANDOFF_EVIDENCE_STOP_LINE,
    }
}

fn has_evidence(value: &str) -> bool {
    !value.trim().is_empty()
}

fn table_fill_or_all(mode: &str) -> bool {
    mode == "table_fill" || mode == "all"
}

fn queue_partition_observed(observation: &MemoryRebuildTableFillQueuePartitionObservation) -> bool {
    table_fill_or_all(&observation.mode)
        && has_evidence(&observation.rust_queue_name)
        && has_evidence(&observation.rust_processing_queue_name)
        && has_evidence(&observation.old_owner_queue_name)
        && has_evidence(&observation.evidence_ref)
        && observation.rust_ready_queue_depth == 0
        && observation.rust_processing_queue_depth == 0
        && observation.old_owner_domain_depth == 0
        && observation.same_async_job_checked
}

fn no_dual_consumer_observed(
    observation: &MemoryRebuildTableFillNoDualConsumerObservation,
) -> bool {
    has_evidence(&observation.rust_consumer_identity)
        && has_evidence(&observation.python_consumer_identity)
        && has_evidence(&observation.evidence_ref)
        && observation.python_consumer_stopped
        && observation.rust_consumer_single_owner
        && observation.same_async_job_checked
}

#[cfg(test)]
mod tests {
    use super::{
        MEMORY_REBUILD_TABLE_FILL_HANDOFF_EVIDENCE_STOP_LINE,
        MemoryRebuildTableFillHandoffEvidenceInput,
        MemoryRebuildTableFillNoDualConsumerObservation,
        MemoryRebuildTableFillQueuePartitionObservation,
        evaluate_memory_rebuild_table_fill_handoff_evidence,
    };

    fn ready_input(mode: &str) -> MemoryRebuildTableFillHandoffEvidenceInput {
        MemoryRebuildTableFillHandoffEvidenceInput {
            mode: mode.to_string(),
            rust_table_fill_runtime_evidence:
                "Rust table-fill apply/runtime parity and SQL repository proof packet".to_string(),
            rust_finalize_followup_evidence:
                "Rust token usage and finalize-follow-up parity proof packet".to_string(),
            python_old_emitter_shutdown_evidence:
                "Python table_fill/all start/enqueue path disabled for the cutover window"
                    .to_string(),
            queue_partition_observation: MemoryRebuildTableFillQueuePartitionObservation {
                mode: mode.to_string(),
                rust_queue_name: format!("rust-memory-rebuild-{mode}"),
                rust_ready_queue_depth: 0,
                rust_processing_queue_name: format!("rust-memory-rebuild-{mode}:processing"),
                rust_processing_queue_depth: 0,
                old_owner_queue_name: "taskiq".to_string(),
                old_owner_domain_depth: 0,
                same_async_job_checked: true,
                evidence_ref: "Redis queue inspection for same memory rebuild AsyncJob job_id"
                    .to_string(),
            },
            no_dual_consumer_observation: MemoryRebuildTableFillNoDualConsumerObservation {
                rust_consumer_identity: format!("blackbox-rust-memory-rebuild-{mode}-worker"),
                python_consumer_identity: "blackbox-taskiq-worker".to_string(),
                python_consumer_stopped: true,
                rust_consumer_single_owner: true,
                same_async_job_checked: true,
                evidence_ref: "compose/ps plus filtered TaskIQ queue inspection".to_string(),
            },
            in_flight_rollback_policy_evidence:
                "drain active table_fill/all owner queue before rollback".to_string(),
            rollback_target_evidence:
                "Python memory_rebuild_task table_fill/all rollback target verified".to_string(),
        }
    }

    #[test]
    fn table_fill_handoff_evidence_blocks_missing_runtime_and_shutdown() {
        let mut input = ready_input("table_fill");
        input.rust_table_fill_runtime_evidence.clear();
        input.python_old_emitter_shutdown_evidence.clear();

        let decision = evaluate_memory_rebuild_table_fill_handoff_evidence(input);

        assert!(!decision.table_fill_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"Rust table-fill runtime parity is not proven")
        );
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"Python old-emitter shutdown proof is missing")
        );
    }

    #[test]
    fn table_fill_handoff_evidence_blocks_missing_queue_partition() {
        let mut input = ready_input("all");
        input.queue_partition_observation.rust_ready_queue_depth = 1;

        let decision = evaluate_memory_rebuild_table_fill_handoff_evidence(input);

        assert!(!decision.table_fill_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"queue partition observation is missing")
        );
    }

    #[test]
    fn table_fill_handoff_evidence_blocks_dual_consumer_windows() {
        let mut input = ready_input("table_fill");
        input.no_dual_consumer_observation.python_consumer_stopped = false;

        let decision = evaluate_memory_rebuild_table_fill_handoff_evidence(input);

        assert!(!decision.table_fill_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .contains(&"no-dual-consumer evidence is missing")
        );
    }

    #[test]
    fn table_fill_handoff_evidence_allows_only_complete_supported_modes() {
        for mode in ["table_fill", "all"] {
            let decision = evaluate_memory_rebuild_table_fill_handoff_evidence(ready_input(mode));

            assert!(decision.table_fill_handoff_evidence_ready);
            assert!(decision.owner_flip_decision.missing_evidence.is_empty());
            assert_eq!(
                decision.stop_line,
                MEMORY_REBUILD_TABLE_FILL_HANDOFF_EVIDENCE_STOP_LINE
            );
        }
    }

    #[test]
    fn table_fill_handoff_evidence_rejects_vectors_mode() {
        let decision = evaluate_memory_rebuild_table_fill_handoff_evidence(ready_input("vectors"));

        assert!(!decision.table_fill_handoff_evidence_ready);
        assert!(
            decision
                .owner_flip_decision
                .missing_evidence
                .iter()
                .any(|item| item.contains("mode must be table_fill or all"))
        );
    }

    #[test]
    fn stop_line_keeps_table_fill_handoff_non_runtime_cutover() {
        assert!(
            MEMORY_REBUILD_TABLE_FILL_HANDOFF_EVIDENCE_STOP_LINE
                .contains("Phase 2 decision evidence only")
        );
        assert!(
            MEMORY_REBUILD_TABLE_FILL_HANDOFF_EVIDENCE_STOP_LINE
                .contains("queue partition observation")
        );
        assert!(
            MEMORY_REBUILD_TABLE_FILL_HANDOFF_EVIDENCE_STOP_LINE
                .contains("no-dual-consumer observation")
        );
        assert!(
            MEMORY_REBUILD_TABLE_FILL_HANDOFF_EVIDENCE_STOP_LINE
                .contains("does not enqueue table_fill/all Rust jobs")
        );
        assert!(
            MEMORY_REBUILD_TABLE_FILL_HANDOFF_EVIDENCE_STOP_LINE
                .contains("disable Python producers")
        );
        assert!(
            MEMORY_REBUILD_TABLE_FILL_HANDOFF_EVIDENCE_STOP_LINE
                .contains("wire Rust queues to production")
        );
        assert!(
            MEMORY_REBUILD_TABLE_FILL_HANDOFF_EVIDENCE_STOP_LINE
                .contains("migrate table-fill runtime ownership")
        );
        assert!(MEMORY_REBUILD_TABLE_FILL_HANDOFF_EVIDENCE_STOP_LINE.contains("retire Python"));
    }
}
