use serde::{Deserialize, Serialize};

pub const MEMORY_REBUILD_QUEUE_PARTITION_PLAN_STOP_LINE: &str = "Memory rebuild queue partition plan records the G067 Rust-default vectors/table_fill/all shared rust-memory-rebuild lane, the default-off Python table_fill/all rollback target, queue partition observation, old-emitter shutdown evidence, rollback target, and no-dual-consumer checks; it does not transfer scheduler ownership, storage/artifact ownership, broad public memory route ownership, auto_fill_if_due broad orchestration, or Python retirement.";

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryRebuildQueueLanePlan {
    pub mode: &'static str,
    pub current_queue: &'static str,
    pub current_producer_owner: &'static str,
    pub current_consumer_owner: &'static str,
    pub future_rust_queue: Option<&'static str>,
    pub old_emitter_shutdown_proof: &'static str,
    pub rollback_target: &'static str,
    pub no_dual_consumer_check: &'static str,
    pub stop_line: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryRebuildQueuePartitionPlan {
    pub lanes: Vec<MemoryRebuildQueueLanePlan>,
    pub required_before_owner_flip: Vec<&'static str>,
    pub stop_line: &'static str,
}

pub fn memory_rebuild_queue_partition_plan() -> MemoryRebuildQueuePartitionPlan {
    MemoryRebuildQueuePartitionPlan {
        lanes: vec![
            MemoryRebuildQueueLanePlan {
                mode: "vectors",
                current_queue: "rust-memory-rebuild",
                current_producer_owner: "rust candidate_write memory_rebuild_runtime start",
                current_consumer_owner: "rust memory-rebuild worker",
                future_rust_queue: Some("rust-memory-rebuild"),
                old_emitter_shutdown_proof: "Python router bypasses AsyncJob create + memory_rebuild_task.kiq for vectors when candidate_write is enabled",
                rollback_target: "route vectors start back to Python memory_rebuild_task with duplicate-prevention guard",
                no_dual_consumer_check: "fresh vectors jobs must show one Rust queue push and no Python TaskIQ enqueue for the same job",
                stop_line: "vectors lane shares the Rust-owned memory_rebuild default queue with table_fill/all",
            },
            MemoryRebuildQueueLanePlan {
                mode: "table_fill",
                current_queue: "rust-memory-rebuild",
                current_producer_owner: "rust candidate_write memory_rebuild_runtime start",
                current_consumer_owner: "rust memory-rebuild worker",
                future_rust_queue: Some("rust-memory-rebuild"),
                old_emitter_shutdown_proof: "Python table_fill start/enqueue path is default-off through PYTHON_MEMORY_REBUILD_WORKER_ENABLED=false",
                rollback_target: "Python memory_rebuild_task table_fill branch only after explicit PYTHON_MEMORY_REBUILD_WORKER_ENABLED=true rollback",
                no_dual_consumer_check: "required: queue inspection must prove no simultaneous Python taskiq and Rust table_fill consumers for fresh table_fill jobs",
                stop_line: "table_fill uses the Rust-owned default memory_rebuild queue; Python is rollback compatibility only",
            },
            MemoryRebuildQueueLanePlan {
                mode: "all",
                current_queue: "rust-memory-rebuild",
                current_producer_owner: "rust candidate_write memory_rebuild_runtime start",
                current_consumer_owner: "rust memory-rebuild worker",
                future_rust_queue: Some("rust-memory-rebuild"),
                old_emitter_shutdown_proof: "Python all start/enqueue path is default-off through PYTHON_MEMORY_REBUILD_WORKER_ENABLED=false",
                rollback_target: "Python memory_rebuild_task all branch only after explicit PYTHON_MEMORY_REBUILD_WORKER_ENABLED=true rollback",
                no_dual_consumer_check: "required: queue inspection must prove no simultaneous Python taskiq and Rust all consumers for fresh all jobs",
                stop_line: "all mode uses the Rust-owned default memory_rebuild queue and includes the Rust table_fill runtime lane",
            },
        ],
        required_before_owner_flip: vec![
            "Rust DB-backed table-fill apply runtime exists and is covered by source-local per-instruction commit/rollback proof",
            "Rust token-usage attribution and finalize-follow-up parity are source-bound for the G067 runtime lane",
            "Python table_fill/all producer path is default-off and only re-enabled for explicit rollback",
            "queue inspection proves no dual producer or dual consumer for fresh table_fill/all jobs",
            "rollback target and in-flight job handling are recorded before widening memory_rebuild_runtime ownership",
        ],
        stop_line: MEMORY_REBUILD_QUEUE_PARTITION_PLAN_STOP_LINE,
    }
}

#[cfg(test)]
mod tests {
    use super::{
        MEMORY_REBUILD_QUEUE_PARTITION_PLAN_STOP_LINE, memory_rebuild_queue_partition_plan,
    };

    #[test]
    fn queue_partition_plan_keeps_vectors_only_and_remaining_modes_separate() {
        let plan = memory_rebuild_queue_partition_plan();

        assert_eq!(plan.lanes.len(), 3);
        let vectors = plan
            .lanes
            .iter()
            .find(|lane| lane.mode == "vectors")
            .expect("vectors lane should exist");
        assert_eq!(vectors.current_queue, "rust-memory-rebuild");
        assert_eq!(vectors.current_consumer_owner, "rust memory-rebuild worker");
        assert!(vectors.stop_line.contains("shares the Rust-owned"));

        let table_fill = plan
            .lanes
            .iter()
            .find(|lane| lane.mode == "table_fill")
            .expect("table_fill lane should exist");
        assert_eq!(table_fill.current_queue, "rust-memory-rebuild");
        assert_eq!(
            table_fill.current_consumer_owner,
            "rust memory-rebuild worker"
        );
        assert_eq!(table_fill.future_rust_queue, Some("rust-memory-rebuild"));
        assert!(
            table_fill
                .old_emitter_shutdown_proof
                .contains("PYTHON_MEMORY_REBUILD_WORKER_ENABLED=false")
        );
        assert!(table_fill.no_dual_consumer_check.contains("required"));

        let all = plan
            .lanes
            .iter()
            .find(|lane| lane.mode == "all")
            .expect("all lane should exist");
        assert_eq!(
            all.rollback_target,
            "Python memory_rebuild_task all branch only after explicit PYTHON_MEMORY_REBUILD_WORKER_ENABLED=true rollback"
        );
        assert!(all.stop_line.contains("Rust-owned default"));
    }

    #[test]
    fn owner_flip_requirements_keep_shutdown_rollback_and_no_dual_consumer_explicit() {
        let plan = memory_rebuild_queue_partition_plan();

        assert!(
            plan.required_before_owner_flip
                .iter()
                .any(|item| item.contains("per-instruction commit/rollback"))
        );
        assert!(
            plan.required_before_owner_flip
                .iter()
                .any(|item| item.contains("Python table_fill/all producer path is default-off"))
        );
        assert!(
            plan.required_before_owner_flip
                .iter()
                .any(|item| item.contains("no dual producer or dual consumer"))
        );
        assert!(
            plan.required_before_owner_flip
                .iter()
                .any(|item| item.contains("rollback target and in-flight job handling"))
        );
    }

    #[test]
    fn stop_line_keeps_partition_plan_prep_only() {
        assert!(MEMORY_REBUILD_QUEUE_PARTITION_PLAN_STOP_LINE.contains("G067 Rust-default"));
        assert!(
            MEMORY_REBUILD_QUEUE_PARTITION_PLAN_STOP_LINE
                .contains("does not transfer scheduler ownership")
        );
        assert!(
            MEMORY_REBUILD_QUEUE_PARTITION_PLAN_STOP_LINE
                .contains("broad public memory route ownership")
        );
        assert!(MEMORY_REBUILD_QUEUE_PARTITION_PLAN_STOP_LINE.contains("Python retirement"));
    }
}
