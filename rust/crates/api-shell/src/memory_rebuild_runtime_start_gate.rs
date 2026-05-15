use serde::{Deserialize, Serialize};

pub const MEMORY_REBUILD_RUNTIME_START_GATE_STOP_LINE: &str = "Memory rebuild runtime start gate is Phase D prep only: candidate_write may start the Rust runtime for vectors mode only, while table_fill/all start requests must remain on the Python control-plane/TaskIQ lane until Rust table-fill runtime ownership, queue partition, old-emitter shutdown proof, no-dual-consumer evidence, and rollback handling are proven; it does not enqueue table_fill/all Rust jobs, change public /api/v1/memory routing, migrate table_fill/all runtime ownership, or retire Python.";

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryRebuildRuntimeStartGateRequest {
    pub mode: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryRebuildRuntimeStartGateDecision {
    pub mode: String,
    pub rust_runtime_start_allowed: bool,
    pub python_control_plane_required: bool,
    pub reason: &'static str,
    pub stop_line: &'static str,
}

pub fn memory_rebuild_runtime_start_gate(mode: &str) -> MemoryRebuildRuntimeStartGateDecision {
    match mode {
        "vectors" => MemoryRebuildRuntimeStartGateDecision {
            mode: mode.to_string(),
            rust_runtime_start_allowed: true,
            python_control_plane_required: false,
            reason: "vectors-only runtime owner transfer is the only Rust memory_rebuild runtime start lane currently allowed",
            stop_line: MEMORY_REBUILD_RUNTIME_START_GATE_STOP_LINE,
        },
        "table_fill" => MemoryRebuildRuntimeStartGateDecision {
            mode: mode.to_string(),
            rust_runtime_start_allowed: false,
            python_control_plane_required: true,
            reason: "table_fill runtime start remains Python-owned until table-fill apply/finalize parity, dedicated queue partition, old-emitter shutdown, no-dual-consumer proof, and rollback handling are proven",
            stop_line: MEMORY_REBUILD_RUNTIME_START_GATE_STOP_LINE,
        },
        "all" => MemoryRebuildRuntimeStartGateDecision {
            mode: mode.to_string(),
            rust_runtime_start_allowed: false,
            python_control_plane_required: true,
            reason: "all mode includes the still-Python-owned table_fill runtime lane and cannot start through the Rust runtime producer yet",
            stop_line: MEMORY_REBUILD_RUNTIME_START_GATE_STOP_LINE,
        },
        _ => MemoryRebuildRuntimeStartGateDecision {
            mode: mode.to_string(),
            rust_runtime_start_allowed: false,
            python_control_plane_required: false,
            reason: "memory rebuild runtime mode is not accepted by the Rust candidate runtime start gate",
            stop_line: MEMORY_REBUILD_RUNTIME_START_GATE_STOP_LINE,
        },
    }
}

pub fn validate_candidate_memory_rebuild_runtime_start_mode(mode: &str) -> Result<(), String> {
    let decision = memory_rebuild_runtime_start_gate(mode);
    if decision.rust_runtime_start_allowed {
        return Ok(());
    }
    Err(format!(
        "memory rebuild runtime mode {mode} is not migrated to Rust yet; {reason}; {stop_line}",
        mode = decision.mode,
        reason = decision.reason,
        stop_line = decision.stop_line,
    ))
}

#[cfg(test)]
mod tests {
    use super::{
        MEMORY_REBUILD_RUNTIME_START_GATE_STOP_LINE, memory_rebuild_runtime_start_gate,
        validate_candidate_memory_rebuild_runtime_start_mode,
    };

    #[test]
    fn runtime_start_gate_allows_vectors_only() {
        let decision = memory_rebuild_runtime_start_gate("vectors");

        assert!(decision.rust_runtime_start_allowed);
        assert!(!decision.python_control_plane_required);
        assert!(decision.reason.contains("vectors-only"));
        assert!(
            decision
                .stop_line
                .contains("candidate_write may start the Rust runtime for vectors mode only")
        );
    }

    #[test]
    fn runtime_start_gate_blocks_table_fill_and_all_with_python_lane() {
        for mode in ["table_fill", "all"] {
            let decision = memory_rebuild_runtime_start_gate(mode);

            assert!(!decision.rust_runtime_start_allowed);
            assert!(decision.python_control_plane_required);
            assert!(decision.reason.contains("Python-owned") || decision.reason.contains("Python"));
            let err = validate_candidate_memory_rebuild_runtime_start_mode(mode)
                .expect_err("remaining modes should not start Rust runtime");
            assert!(err.contains("not migrated to Rust yet"));
            assert!(err.contains("old-emitter shutdown"));
            assert!(err.contains("rollback handling"));
        }
    }

    #[test]
    fn runtime_start_gate_stop_line_is_non_owner_flip() {
        assert!(MEMORY_REBUILD_RUNTIME_START_GATE_STOP_LINE.contains("Phase D prep only"));
        assert!(
            MEMORY_REBUILD_RUNTIME_START_GATE_STOP_LINE
                .contains("does not enqueue table_fill/all Rust jobs")
        );
        assert!(
            MEMORY_REBUILD_RUNTIME_START_GATE_STOP_LINE
                .contains("migrate table_fill/all runtime ownership")
        );
        assert!(MEMORY_REBUILD_RUNTIME_START_GATE_STOP_LINE.contains("retire Python"));
    }
}
