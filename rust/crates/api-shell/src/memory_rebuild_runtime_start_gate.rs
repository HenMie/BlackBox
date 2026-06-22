use serde::{Deserialize, Serialize};

pub const MEMORY_REBUILD_RUNTIME_START_GATE_STOP_LINE: &str = "Memory rebuild runtime start gate now allows Rust candidate_write runtime starts for vectors, table_fill, and all rebuild modes; Python memory_rebuild_task is default-disabled opt-in rollback compatibility only, while public /api broad cutover, scheduler/storage handoff, Phase 5 decommission, and full Python retirement remain nonclaims.";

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
        "vectors" | "table_fill" | "all" => MemoryRebuildRuntimeStartGateDecision {
            mode: mode.to_string(),
            rust_runtime_start_allowed: true,
            python_control_plane_required: false,
            reason: "Rust candidate_write memory-rebuild-worker owns this rebuild runtime mode; Python memory_rebuild_task is rollback-only when explicitly re-enabled",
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
    fn runtime_start_gate_allows_all_rebuild_modes() {
        for mode in ["vectors", "table_fill", "all"] {
            let decision = memory_rebuild_runtime_start_gate(mode);

            assert!(decision.rust_runtime_start_allowed);
            assert!(!decision.python_control_plane_required);
            assert!(decision.reason.contains("Rust candidate_write"));
            validate_candidate_memory_rebuild_runtime_start_mode(mode)
                .expect("all rebuild modes should start Rust runtime");
        }
    }

    #[test]
    fn runtime_start_gate_rejects_unknown_modes() {
        let decision = memory_rebuild_runtime_start_gate("invalid");

        assert!(!decision.rust_runtime_start_allowed);
        assert!(!decision.python_control_plane_required);
        let err = validate_candidate_memory_rebuild_runtime_start_mode("invalid")
            .expect_err("unknown mode should not start Rust runtime");
        assert!(err.contains("not migrated to Rust yet"));
    }

    #[test]
    fn runtime_start_gate_stop_line_preserves_nonclaims() {
        assert!(MEMORY_REBUILD_RUNTIME_START_GATE_STOP_LINE.contains("now allows"));
        assert!(MEMORY_REBUILD_RUNTIME_START_GATE_STOP_LINE.contains("table_fill"));
        assert!(MEMORY_REBUILD_RUNTIME_START_GATE_STOP_LINE.contains("rollback compatibility"));
        assert!(MEMORY_REBUILD_RUNTIME_START_GATE_STOP_LINE.contains("full Python retirement"));
    }
}
