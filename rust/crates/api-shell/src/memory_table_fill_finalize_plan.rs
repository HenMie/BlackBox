use serde::{Deserialize, Serialize};
use uuid::Uuid;

use blackbox_runtime_kernel::TokenUsageLedgerWrite;

pub const MEMORY_TABLE_FILL_FINALIZE_PLAN_STOP_LINE: &str = "Memory table-fill finalize plan is Phase D parity prep only: it materializes Rust-side token-usage attribution and writeback-finalize/auto-fill progress result semantics for table_fill, but it does not call LLMs, write token_usage_ledger, run auto_fill_if_due, enqueue TaskIQ/Redis work, replace Python memory_writeback_finalize_task or apply_fill_instructions, migrate table_fill/all runtime ownership, or retire Python.";

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryTableFillUsageInput {
    pub user_id: Uuid,
    pub conversation_id: Option<Uuid>,
    pub model_preset_id: Option<Uuid>,
    pub provider: String,
    pub model: String,
    pub prompt_tokens: u32,
    pub cache_write_prompt_tokens: u32,
    pub cache_read_prompt_tokens: u32,
    pub completion_tokens: u32,
    pub total_tokens: u32,
    pub estimated_cost_micros: i64,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryTableFillFinalizeInput {
    pub execute_status: String,
    pub chunks_stored: u32,
    pub error: Option<String>,
    pub auto_fill_updated: bool,
    pub auto_fill_error: bool,
    pub progress_message_id: Option<Uuid>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryTableFillFinalizePlan {
    pub auto_fill_step_status: String,
    pub done_status: String,
    pub result_status: String,
    pub auto_fill_detail: serde_json::Value,
    pub done_detail: serde_json::Value,
    pub stop_line: String,
}

pub fn table_fill_token_usage_write(input: &MemoryTableFillUsageInput) -> TokenUsageLedgerWrite {
    TokenUsageLedgerWrite {
        user_id: input.user_id,
        conversation_id: input.conversation_id,
        model_preset_id: input.model_preset_id,
        provider: input.provider.clone(),
        model: input.model.clone(),
        task_type: "table_fill".to_string(),
        prompt_tokens: input.prompt_tokens,
        cache_write_prompt_tokens: input.cache_write_prompt_tokens,
        cache_read_prompt_tokens: input.cache_read_prompt_tokens,
        completion_tokens: input.completion_tokens,
        total_tokens: input.total_tokens,
        estimated_cost: input.estimated_cost_micros as f64 / 1_000_000.0,
    }
}

pub fn table_fill_finalize_plan(
    input: &MemoryTableFillFinalizeInput,
) -> MemoryTableFillFinalizePlan {
    let auto_fill_step_status = if input.auto_fill_error {
        "error"
    } else if input.auto_fill_updated {
        "completed"
    } else {
        "skipped"
    }
    .to_string();

    let mut has_error = input.auto_fill_error
        || matches!(
            input.execute_status.as_str(),
            "partial_error" | "embedding_error" | "error"
        );
    if input.error.is_some() {
        has_error = true;
    }
    let done_status = if has_error {
        "error"
    } else {
        map_execute_status_to_done_status(&input.execute_status)
    };

    let mut done_detail = serde_json::json!({"chunks_stored": input.chunks_stored});
    if let Some(error) = input.error.as_deref() {
        done_detail["error"] = serde_json::json!(error);
    }

    let mut auto_fill_detail = serde_json::json!({"updated": input.auto_fill_updated});
    if input.auto_fill_error {
        auto_fill_detail["error"] = serde_json::json!("auto_fill_failed");
    }

    MemoryTableFillFinalizePlan {
        auto_fill_step_status,
        done_status: done_status.to_string(),
        result_status: if has_error { "partial_error" } else { "ok" }.to_string(),
        auto_fill_detail,
        done_detail,
        stop_line: MEMORY_TABLE_FILL_FINALIZE_PLAN_STOP_LINE.to_string(),
    }
}

fn map_execute_status_to_done_status(status: &str) -> &'static str {
    match status {
        "skipped_rebuild_in_progress" | "no_messages" | "no_chunks" => "skipped",
        "embedding_error" | "error" => "error",
        _ => "completed",
    }
}

#[cfg(test)]
mod tests {
    use super::{
        MEMORY_TABLE_FILL_FINALIZE_PLAN_STOP_LINE, MemoryTableFillFinalizeInput,
        MemoryTableFillUsageInput, table_fill_finalize_plan, table_fill_token_usage_write,
    };
    use uuid::Uuid;

    fn uuid(n: u128) -> Uuid {
        Uuid::from_u128(n)
    }

    #[test]
    fn token_usage_write_preserves_table_fill_task_and_split_cache_tokens() {
        let usage = table_fill_token_usage_write(&MemoryTableFillUsageInput {
            user_id: uuid(1),
            conversation_id: Some(uuid(2)),
            model_preset_id: Some(uuid(3)),
            provider: "fake".to_string(),
            model: "fake-model".to_string(),
            prompt_tokens: 11,
            cache_write_prompt_tokens: 2,
            cache_read_prompt_tokens: 3,
            completion_tokens: 5,
            total_tokens: 21,
            estimated_cost_micros: 125_000,
        });

        assert_eq!(usage.user_id, uuid(1));
        assert_eq!(usage.conversation_id, Some(uuid(2)));
        assert_eq!(usage.model_preset_id, Some(uuid(3)));
        assert_eq!(usage.task_type, "table_fill");
        assert_eq!(usage.prompt_tokens, 11);
        assert_eq!(usage.cache_write_prompt_tokens, 2);
        assert_eq!(usage.cache_read_prompt_tokens, 3);
        assert_eq!(usage.completion_tokens, 5);
        assert_eq!(usage.total_tokens, 21);
        assert_eq!(usage.estimated_cost, 0.125);
    }

    #[test]
    fn finalize_plan_matches_python_auto_fill_completed_shape() {
        let plan = table_fill_finalize_plan(&MemoryTableFillFinalizeInput {
            execute_status: "ok".to_string(),
            chunks_stored: 4,
            error: None,
            auto_fill_updated: true,
            auto_fill_error: false,
            progress_message_id: Some(uuid(10)),
        });

        assert_eq!(plan.auto_fill_step_status, "completed");
        assert_eq!(plan.auto_fill_detail["updated"], true);
        assert_eq!(plan.done_status, "completed");
        assert_eq!(plan.done_detail["chunks_stored"], 4);
        assert_eq!(plan.result_status, "ok");
    }

    #[test]
    fn finalize_plan_matches_python_auto_fill_error_partial_shape() {
        let plan = table_fill_finalize_plan(&MemoryTableFillFinalizeInput {
            execute_status: "ok".to_string(),
            chunks_stored: 7,
            error: Some("late_warning".to_string()),
            auto_fill_updated: false,
            auto_fill_error: true,
            progress_message_id: None,
        });

        assert_eq!(plan.auto_fill_step_status, "error");
        assert_eq!(plan.auto_fill_detail["updated"], false);
        assert_eq!(plan.auto_fill_detail["error"], "auto_fill_failed");
        assert_eq!(plan.done_status, "error");
        assert_eq!(plan.done_detail["error"], "late_warning");
        assert_eq!(plan.result_status, "partial_error");
    }

    #[test]
    fn finalize_plan_maps_skip_and_error_execute_statuses() {
        let skipped = table_fill_finalize_plan(&MemoryTableFillFinalizeInput {
            execute_status: "no_chunks".to_string(),
            chunks_stored: 0,
            error: None,
            auto_fill_updated: false,
            auto_fill_error: false,
            progress_message_id: None,
        });
        assert_eq!(skipped.auto_fill_step_status, "skipped");
        assert_eq!(skipped.done_status, "skipped");
        assert_eq!(skipped.result_status, "ok");

        let failed = table_fill_finalize_plan(&MemoryTableFillFinalizeInput {
            execute_status: "embedding_error".to_string(),
            chunks_stored: 1,
            error: Some("embedding_error".to_string()),
            auto_fill_updated: false,
            auto_fill_error: false,
            progress_message_id: None,
        });
        assert_eq!(failed.done_status, "error");
        assert_eq!(failed.result_status, "partial_error");
    }

    #[test]
    fn stop_line_keeps_finalize_plan_non_claims_explicit() {
        assert!(MEMORY_TABLE_FILL_FINALIZE_PLAN_STOP_LINE.contains("Phase D parity prep only"));
        assert!(MEMORY_TABLE_FILL_FINALIZE_PLAN_STOP_LINE.contains("token-usage attribution"));
        assert!(
            MEMORY_TABLE_FILL_FINALIZE_PLAN_STOP_LINE
                .contains("writeback-finalize/auto-fill progress")
        );
        assert!(MEMORY_TABLE_FILL_FINALIZE_PLAN_STOP_LINE.contains("does not call LLMs"));
        assert!(MEMORY_TABLE_FILL_FINALIZE_PLAN_STOP_LINE.contains("write token_usage_ledger"));
        assert!(MEMORY_TABLE_FILL_FINALIZE_PLAN_STOP_LINE.contains("run auto_fill_if_due"));
        assert!(
            MEMORY_TABLE_FILL_FINALIZE_PLAN_STOP_LINE
                .contains("migrate table_fill/all runtime ownership")
        );
        assert!(MEMORY_TABLE_FILL_FINALIZE_PLAN_STOP_LINE.contains("retire Python"));
    }
}
