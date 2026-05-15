use serde::{Deserialize, Serialize};

pub const MEMORY_TABLE_FILL_BATCH_PLAN_STOP_LINE: &str = "Memory table-fill batch plan is Phase D candidate planning only: it mirrors Python _build_table_fill_batches cadence for table_fill/all prep, but it does not load messages, call LLMs, apply instructions, enqueue TaskIQ/Redis work, change public /api/v1/memory routing, migrate table_fill/all runtime ownership, or retire Python.";

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryTableFillBatchPlanRequest {
    pub total_messages: u64,
    pub window: u64,
    pub step: u64,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryTableFillBatchRange {
    pub start: u64,
    pub end: u64,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryTableFillBatchPlan {
    pub batches: Vec<MemoryTableFillBatchRange>,
    pub total_batches: usize,
    pub stop_line: String,
}

pub fn build_memory_table_fill_batch_ranges(
    total_messages: u64,
    window: u64,
    step: u64,
) -> Vec<(u64, u64)> {
    if total_messages == 0 || step == 0 {
        return vec![];
    }

    let trigger_count = total_messages / step;
    if trigger_count == 0 {
        return vec![];
    }

    let mut batches = Vec::with_capacity(trigger_count as usize);
    for trigger_idx in 1..=trigger_count {
        let end = trigger_idx * step;
        let start = end.saturating_sub(window);
        batches.push((start, end));
    }
    batches
}

pub fn plan_memory_table_fill_batches(
    request: &MemoryTableFillBatchPlanRequest,
) -> MemoryTableFillBatchPlan {
    let batches =
        build_memory_table_fill_batch_ranges(request.total_messages, request.window, request.step)
            .into_iter()
            .map(|(start, end)| MemoryTableFillBatchRange { start, end })
            .collect::<Vec<_>>();

    MemoryTableFillBatchPlan {
        total_batches: batches.len(),
        batches,
        stop_line: MEMORY_TABLE_FILL_BATCH_PLAN_STOP_LINE.to_string(),
    }
}

#[cfg(test)]
mod tests {
    use super::{
        MEMORY_TABLE_FILL_BATCH_PLAN_STOP_LINE, MemoryTableFillBatchPlanRequest,
        build_memory_table_fill_batch_ranges, plan_memory_table_fill_batches,
    };

    #[test]
    fn batch_ranges_match_python_warmup_cadence() {
        assert_eq!(
            build_memory_table_fill_batch_ranges(16, 6, 2),
            vec![
                (0, 2),
                (0, 4),
                (0, 6),
                (2, 8),
                (4, 10),
                (6, 12),
                (8, 14),
                (10, 16),
            ],
        );
    }

    #[test]
    fn batch_ranges_ignore_tail_below_trigger_threshold() {
        let batches = build_memory_table_fill_batch_ranges(15, 6, 2);

        assert_eq!(batches.last(), Some(&(8, 14)));
        assert_eq!(batches.len(), 7);
    }

    #[test]
    fn batch_plan_serializes_total_and_stop_line_without_runtime_claim() {
        let plan = plan_memory_table_fill_batches(&MemoryTableFillBatchPlanRequest {
            total_messages: 4,
            window: 6,
            step: 2,
        });

        assert_eq!(plan.total_batches, 2);
        assert_eq!(plan.batches[0].start, 0);
        assert_eq!(plan.batches[0].end, 2);
        assert_eq!(plan.batches[1].start, 0);
        assert_eq!(plan.batches[1].end, 4);
        assert!(plan.stop_line.contains("Phase D candidate planning only"));
        assert!(plan.stop_line.contains("does not load messages"));
        assert!(plan.stop_line.contains("enqueue TaskIQ/Redis work"));
        assert!(
            MEMORY_TABLE_FILL_BATCH_PLAN_STOP_LINE
                .contains("migrate table_fill/all runtime ownership")
        );
    }

    #[test]
    fn batch_ranges_guard_zero_messages_or_step() {
        assert!(build_memory_table_fill_batch_ranges(0, 6, 2).is_empty());
        assert!(build_memory_table_fill_batch_ranges(4, 6, 0).is_empty());
    }
}
