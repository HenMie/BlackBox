use serde::{Deserialize, Serialize};

pub const MEMORY_REBUILD_OWNER_FLIP_GUARD_STOP_LINE: &str = "Memory rebuild table_fill/all owner-flip guard is G067 source-bound decision evidence for the already Rust-owned table_fill/all default lane: it turns old-emitter shutdown, no-dual-consumer, in-flight rollback, and rollback-target evidence into an explicit rollback/nonclaim guard; the guard itself does not enqueue table_fill/all Rust jobs, does not disable Python rollback producers, does not change TaskIQ discovery, does not broaden scheduler/runtime handoff, and does not retire Python.";

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryRebuildOwnerFlipGuardInput {
    pub mode: String,
    pub rust_table_fill_runtime_ready: bool,
    pub rust_finalize_followup_ready: bool,
    pub python_old_emitter_shutdown_proven: bool,
    pub queue_partition_observed: bool,
    pub no_dual_consumer_observed: bool,
    pub in_flight_rollback_policy_recorded: bool,
    pub rollback_target_verified: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryRebuildOwnerFlipGuardDecision {
    pub mode: String,
    pub rust_owner_flip_allowed: bool,
    pub missing_evidence: Vec<&'static str>,
    pub current_owner: &'static str,
    pub required_rollback_policy: &'static str,
    pub stop_line: &'static str,
}

pub fn evaluate_memory_rebuild_owner_flip_guard(
    input: MemoryRebuildOwnerFlipGuardInput,
) -> MemoryRebuildOwnerFlipGuardDecision {
    let mut missing_evidence = Vec::new();
    if input.mode != "table_fill" && input.mode != "all" {
        missing_evidence.push("mode must be table_fill or all before this guard is relevant");
    }
    if !input.rust_table_fill_runtime_ready {
        missing_evidence.push("Rust table-fill runtime parity is not proven");
    }
    if !input.rust_finalize_followup_ready {
        missing_evidence.push("Rust finalize-followup/token parity is not proven");
    }
    if !input.python_old_emitter_shutdown_proven {
        missing_evidence.push("Python old-emitter shutdown proof is missing");
    }
    if !input.queue_partition_observed {
        missing_evidence.push("queue partition observation is missing");
    }
    if !input.no_dual_consumer_observed {
        missing_evidence.push("no-dual-consumer evidence is missing");
    }
    if !input.in_flight_rollback_policy_recorded {
        missing_evidence.push("in-flight rollback policy is not recorded");
    }
    if !input.rollback_target_verified {
        missing_evidence.push("Python rollback target verification is missing");
    }

    MemoryRebuildOwnerFlipGuardDecision {
        mode: input.mode,
        rust_owner_flip_allowed: missing_evidence.is_empty(),
        missing_evidence,
        current_owner: "rust memory-rebuild-worker table_fill/all lane",
        required_rollback_policy: "drain active Rust table_fill/all queue, forbid dual consumers, and verify Python rollback target before rollback or broader memory_rebuild_runtime claims",
        stop_line: MEMORY_REBUILD_OWNER_FLIP_GUARD_STOP_LINE,
    }
}

#[cfg(test)]
mod tests {
    use super::{
        MEMORY_REBUILD_OWNER_FLIP_GUARD_STOP_LINE, MemoryRebuildOwnerFlipGuardInput,
        evaluate_memory_rebuild_owner_flip_guard,
    };

    fn ready_input(mode: &str) -> MemoryRebuildOwnerFlipGuardInput {
        MemoryRebuildOwnerFlipGuardInput {
            mode: mode.to_string(),
            rust_table_fill_runtime_ready: true,
            rust_finalize_followup_ready: true,
            python_old_emitter_shutdown_proven: true,
            queue_partition_observed: true,
            no_dual_consumer_observed: true,
            in_flight_rollback_policy_recorded: true,
            rollback_target_verified: true,
        }
    }

    #[test]
    fn owner_flip_guard_blocks_current_missing_evidence() {
        let decision = evaluate_memory_rebuild_owner_flip_guard(MemoryRebuildOwnerFlipGuardInput {
            mode: "table_fill".to_string(),
            rust_table_fill_runtime_ready: false,
            rust_finalize_followup_ready: false,
            python_old_emitter_shutdown_proven: false,
            queue_partition_observed: false,
            no_dual_consumer_observed: false,
            in_flight_rollback_policy_recorded: false,
            rollback_target_verified: false,
        });

        assert!(!decision.rust_owner_flip_allowed);
        assert!(
            decision
                .missing_evidence
                .contains(&"Rust table-fill runtime parity is not proven")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"Python old-emitter shutdown proof is missing")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"no-dual-consumer evidence is missing")
        );
        assert!(
            decision
                .current_owner
                .contains("rust memory-rebuild-worker table_fill/all lane")
        );
    }

    #[test]
    fn owner_flip_guard_allows_only_when_every_gate_is_present() {
        for mode in ["table_fill", "all"] {
            let decision = evaluate_memory_rebuild_owner_flip_guard(ready_input(mode));

            assert!(decision.rust_owner_flip_allowed);
            assert!(decision.missing_evidence.is_empty());
            assert!(
                decision
                    .required_rollback_policy
                    .contains("drain active Rust table_fill/all queue")
            );
            assert!(
                decision
                    .required_rollback_policy
                    .contains("forbid dual consumers")
            );
        }
    }

    #[test]
    fn owner_flip_guard_rejects_irrelevant_modes() {
        let decision = evaluate_memory_rebuild_owner_flip_guard(ready_input("vectors"));

        assert!(!decision.rust_owner_flip_allowed);
        assert!(
            decision
                .missing_evidence
                .iter()
                .any(|item| item.contains("mode must be table_fill or all"))
        );
    }

    #[test]
    fn owner_flip_guard_stop_line_is_non_runtime_cutover() {
        assert!(
            MEMORY_REBUILD_OWNER_FLIP_GUARD_STOP_LINE
                .contains("G067 source-bound decision evidence")
        );
        assert!(MEMORY_REBUILD_OWNER_FLIP_GUARD_STOP_LINE.contains("old-emitter shutdown"));
        assert!(MEMORY_REBUILD_OWNER_FLIP_GUARD_STOP_LINE.contains("no-dual-consumer"));
        assert!(
            MEMORY_REBUILD_OWNER_FLIP_GUARD_STOP_LINE
                .contains("does not enqueue table_fill/all Rust jobs")
        );
        assert!(MEMORY_REBUILD_OWNER_FLIP_GUARD_STOP_LINE.contains("retire Python"));
    }
}
