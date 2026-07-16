use serde::{Deserialize, Serialize};
use serde_json::{Map, Value, json};
use uuid::Uuid;

pub const MEMORY_TABLE_FILL_APPLY_PLAN_STOP_LINE: &str = "Memory table-fill apply plan is Phase D prep only: it materializes Rust-side typed-field extraction, chat-summary metadata merge, source-message union, per-instruction mutation/audit action planning, and failure result semantics, but it does not execute SQL, call LLMs, generate embeddings, commit transactions, enqueue work, replace Python apply_fill_instructions/auto_fill_if_due, migrate table_fill/all memory rebuild runtime ownership, or retire Python.";
pub const MEMORY_TABLE_FILL_EMBEDDING_TEXT_STOP_LINE: &str = "Memory table-fill embedding text plan is Phase D parity prep only: it mirrors Python _EMBED_TEXT_BUILDERS for characters/tasks/events from Rust typed fields, but it does not call an embedding provider, write embedding columns, validate embedding dimensions, write token usage, replace Python create_record/user_update_record embedding hooks, migrate table_fill/all runtime ownership, or retire Python.";

const CHAT_SUMMARY_REQUIRED_FIELDS: [&str; 5] = [
    "conversation_id",
    "message_id_start",
    "message_id_end",
    "turn_start",
    "turn_end",
];

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MemoryTableFillInstructionPlan {
    pub op: String,
    pub table: String,
    pub record_id: Option<Uuid>,
    #[serde(default)]
    pub data: Map<String, Value>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MemoryTableFillApplyStepPlan {
    pub index: usize,
    pub op: String,
    pub table: String,
    pub action: String,
    pub record_id: Option<Uuid>,
    pub content: Value,
    pub typed_fields: Map<String, Value>,
    pub audit_source: Option<String>,
    pub audit_change_patch: Value,
    pub source_message_ids: Vec<Uuid>,
    pub source_message_merge_strategy: String,
    pub commit_boundary: String,
    pub rollback_on_error: bool,
    pub expected_error: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MemoryTableFillApplyPlan {
    pub runtime_domain: String,
    pub runtime_owner: String,
    pub steps: Vec<MemoryTableFillApplyStepPlan>,
    pub stop_line: String,
}

pub fn build_memory_table_fill_apply_plan(
    instructions: &[MemoryTableFillInstructionPlan],
    source_message_ids: &[Uuid],
    chat_summary_metadata: &Map<String, Value>,
) -> MemoryTableFillApplyPlan {
    MemoryTableFillApplyPlan {
        runtime_domain: "memory_rebuild_table_fill_all".to_string(),
        runtime_owner: "python TaskIQ worker remains production owner".to_string(),
        steps: instructions
            .iter()
            .enumerate()
            .map(|(index, instruction)| {
                build_memory_table_fill_apply_step_plan(
                    index,
                    instruction,
                    source_message_ids,
                    chat_summary_metadata,
                )
            })
            .collect(),
        stop_line: MEMORY_TABLE_FILL_APPLY_PLAN_STOP_LINE.to_string(),
    }
}

pub fn build_memory_table_fill_apply_step_plan(
    index: usize,
    instruction: &MemoryTableFillInstructionPlan,
    source_message_ids: &[Uuid],
    chat_summary_metadata: &Map<String, Value>,
) -> MemoryTableFillApplyStepPlan {
    match instruction.op.as_str() {
        "insert" => {
            let mut typed_fields =
                extract_memory_table_fill_typed_fields(&instruction.table, &instruction.data);
            if instruction.table == "chat_summaries" {
                typed_fields = merge_memory_table_fill_chat_summary_metadata(
                    &typed_fields,
                    chat_summary_metadata,
                );
            }
            MemoryTableFillApplyStepPlan {
                index,
                op: instruction.op.clone(),
                table: instruction.table.clone(),
                action: "create_record".to_string(),
                record_id: None,
                content: instruction
                    .data
                    .get("content")
                    .cloned()
                    .unwrap_or_else(|| json!({})),
                typed_fields,
                audit_source: Some("ai_table_fill".to_string()),
                audit_change_patch: json!({
                    "op": "insert",
                    "data": Value::Object(instruction.data.clone()),
                }),
                source_message_ids: source_message_ids.to_vec(),
                source_message_merge_strategy: "write incoming source_message_ids".to_string(),
                commit_boundary:
                    "one transaction per instruction for create_record plus audit insert"
                        .to_string(),
                rollback_on_error: true,
                expected_error: None,
            }
        }
        "update" => {
            if instruction.record_id.is_none() {
                return skipped_step(
                    index,
                    instruction,
                    "record_id required for update",
                    source_message_ids,
                );
            }
            let mut typed_fields =
                extract_memory_table_fill_typed_fields(&instruction.table, &instruction.data);
            if instruction.table == "chat_summaries" {
                typed_fields = merge_memory_table_fill_chat_summary_metadata(
                    &typed_fields,
                    chat_summary_metadata,
                );
            }
            MemoryTableFillApplyStepPlan {
                index,
                op: instruction.op.clone(),
                table: instruction.table.clone(),
                action: "user_update_record".to_string(),
                record_id: instruction.record_id,
                content: instruction
                    .data
                    .get("content")
                    .cloned()
                    .unwrap_or_else(|| json!({})),
                typed_fields,
                audit_source: Some(
                    "user_manual via current Python user_update_record delegate".to_string(),
                ),
                audit_change_patch: json!({
                    "old": "<loaded existing.content>",
                    "new": instruction.data.get("content").cloned().unwrap_or_else(|| json!({})),
                }),
                source_message_ids: source_message_ids.to_vec(),
                source_message_merge_strategy:
                    "ordered unique existing.source_message_ids then incoming source_message_ids"
                        .to_string(),
                commit_boundary:
                    "one transaction per instruction for user_update_record plus audit insert"
                        .to_string(),
                rollback_on_error: true,
                expected_error: None,
            }
        }
        "delete" => {
            if instruction.record_id.is_none() {
                return skipped_step(
                    index,
                    instruction,
                    "record_id required for delete",
                    source_message_ids,
                );
            }
            MemoryTableFillApplyStepPlan {
                index,
                op: instruction.op.clone(),
                table: instruction.table.clone(),
                action: "delete_record".to_string(),
                record_id: instruction.record_id,
                content: Value::Null,
                typed_fields: Map::new(),
                audit_source: Some("ai_table_fill".to_string()),
                audit_change_patch: json!({"op": "delete"}),
                source_message_ids: source_message_ids.to_vec(),
                source_message_merge_strategy: "n/a for delete".to_string(),
                commit_boundary:
                    "one transaction per instruction for delete_record plus audit insert"
                        .to_string(),
                rollback_on_error: true,
                expected_error: None,
            }
        }
        _ => skipped_step(
            index,
            instruction,
            &format!("Unknown op: {}", instruction.op),
            source_message_ids,
        ),
    }
}

pub fn extract_memory_table_fill_typed_fields(
    table_name: &str,
    data: &Map<String, Value>,
) -> Map<String, Value> {
    let allowed = memory_table_fill_typed_fields(table_name);
    if allowed.is_empty() {
        return Map::new();
    }

    let mut typed_fields = Map::new();
    for (key, value) in data {
        if key != "content" && allowed.contains(&key.as_str()) {
            typed_fields.insert(key.clone(), value.clone());
        }
    }

    if let Some(content) = data.get("content").and_then(Value::as_object) {
        for (content_key, content_value) in content {
            if let Some(db_field) = memory_table_fill_content_alias(table_name, content_key)
                && allowed.contains(&db_field)
                && !typed_fields.contains_key(db_field)
            {
                typed_fields.insert(db_field.to_string(), content_value.clone());
            }
        }
    }

    typed_fields
}

pub fn merge_memory_table_fill_chat_summary_metadata(
    typed_fields: &Map<String, Value>,
    metadata: &Map<String, Value>,
) -> Map<String, Value> {
    if metadata.is_empty() {
        return typed_fields.clone();
    }

    let mut merged = typed_fields.clone();
    for field in CHAT_SUMMARY_REQUIRED_FIELDS {
        if let Some(value) = metadata.get(field)
            && !value.is_null()
        {
            merged.insert(field.to_string(), value.clone());
        }
    }

    if !merged.contains_key("source_date")
        && let Some(value) = metadata.get("source_date")
        && !value.is_null()
    {
        merged.insert("source_date".to_string(), value.clone());
    }

    merged
}

pub fn merge_memory_table_fill_source_message_ids(
    existing: &[Uuid],
    incoming: &[Uuid],
) -> Vec<Uuid> {
    let mut merged = Vec::with_capacity(existing.len() + incoming.len());
    for id in existing.iter().chain(incoming.iter()) {
        if !merged.contains(id) {
            merged.push(*id);
        }
    }
    merged
}

pub fn memory_table_fill_embedding_text(
    table_name: &str,
    typed_fields: &Map<String, Value>,
) -> Option<String> {
    let field_order: &[&str] = match table_name {
        "characters" => &["name", "relationship", "description", "recent_dynamics"],
        "tasks" => &["title", "status"],
        "events" => &["title", "description", "event_date"],
        _ => return None,
    };

    let text = field_order
        .iter()
        .filter_map(|field| embedding_text_part(typed_fields.get(*field)))
        .collect::<Vec<_>>()
        .join(" ")
        .trim()
        .to_string();

    if text.is_empty() { None } else { Some(text) }
}

fn embedding_text_part(value: Option<&Value>) -> Option<String> {
    match value? {
        Value::String(text) => {
            let trimmed = text.trim();
            if trimmed.is_empty() {
                None
            } else {
                Some(trimmed.to_string())
            }
        }
        Value::Number(number) => Some(number.to_string()),
        Value::Bool(flag) => Some(flag.to_string()),
        _ => None,
    }
}

fn skipped_step(
    index: usize,
    instruction: &MemoryTableFillInstructionPlan,
    error: &str,
    source_message_ids: &[Uuid],
) -> MemoryTableFillApplyStepPlan {
    MemoryTableFillApplyStepPlan {
        index,
        op: instruction.op.clone(),
        table: instruction.table.clone(),
        action: "skip".to_string(),
        record_id: instruction.record_id,
        content: Value::Null,
        typed_fields: Map::new(),
        audit_source: None,
        audit_change_patch: Value::Null,
        source_message_ids: source_message_ids.to_vec(),
        source_message_merge_strategy: "n/a for skipped instruction".to_string(),
        commit_boundary: "no mutation commit".to_string(),
        rollback_on_error: false,
        expected_error: Some(error.to_string()),
    }
}

fn memory_table_fill_typed_fields(table_name: &str) -> &'static [&'static str] {
    match table_name {
        "world_anchor" => &["recent_life_track"],
        "mental_state" => &[],
        "characters" => &["name", "relationship", "description", "recent_dynamics"],
        "tasks" => &["title", "status"],
        "chat_summaries" => &[
            "summary",
            "source_date",
            "conversation_id",
            "message_id_start",
            "message_id_end",
            "turn_start",
            "turn_end",
        ],
        "events" => &["title", "event_date", "description"],
        _ => &[],
    }
}

fn memory_table_fill_content_alias(table_name: &str, content_key: &str) -> Option<&'static str> {
    match (table_name, content_key) {
        ("tasks", "task_code" | "title") => Some("title"),
        ("tasks", "status") => Some("status"),
        ("events", "event_name" | "title") => Some("title"),
        ("events", "event_time" | "event_date") => Some("event_date"),
        ("events", "event_details" | "description") => Some("description"),
        ("characters", "name") => Some("name"),
        ("characters", "relationship" | "user_relationship" | "character_relationship") => {
            Some("relationship")
        }
        ("characters", "description") => Some("description"),
        ("characters", "recent_dynamics") => Some("recent_dynamics"),
        ("chat_summaries", "summary" | "deep_record") => Some("summary"),
        ("chat_summaries", "source_date") => Some("source_date"),
        ("world_anchor", "recent_life_track") => Some("recent_life_track"),
        _ => None,
    }
}

#[cfg(test)]
mod tests {
    use super::{
        MEMORY_TABLE_FILL_APPLY_PLAN_STOP_LINE, MEMORY_TABLE_FILL_EMBEDDING_TEXT_STOP_LINE,
        MemoryTableFillInstructionPlan, build_memory_table_fill_apply_plan,
        extract_memory_table_fill_typed_fields, memory_table_fill_embedding_text,
        merge_memory_table_fill_chat_summary_metadata, merge_memory_table_fill_source_message_ids,
    };
    use serde_json::{Map, Value, json};
    use uuid::Uuid;

    fn object(value: Value) -> Map<String, Value> {
        value.as_object().expect("fixture should be object").clone()
    }

    fn uuid(n: u128) -> Uuid {
        Uuid::from_u128(n)
    }

    #[test]
    fn typed_field_extraction_matches_python_top_level_then_content_aliases() {
        let data = object(json!({
            "title": "top level wins",
            "content": {
                "task_code": "content title",
                "status": "done",
                "ignored": "value"
            }
        }));

        let typed = extract_memory_table_fill_typed_fields("tasks", &data);

        assert_eq!(typed["title"], json!("top level wins"));
        assert_eq!(typed["status"], json!("done"));
        assert!(!typed.contains_key("ignored"));
    }

    #[test]
    fn chat_summary_metadata_overrides_required_fields_and_fills_source_date() {
        let typed = object(json!({
            "summary": "existing summary"
        }));
        let metadata = object(json!({
            "conversation_id": "00000000-0000-0000-0000-000000000001",
            "message_id_start": "00000000-0000-0000-0000-000000000002",
            "message_id_end": "00000000-0000-0000-0000-000000000003",
            "turn_start": 1,
            "turn_end": 2,
            "source_date": "2026-05-15T00:00:00Z"
        }));

        let merged = merge_memory_table_fill_chat_summary_metadata(&typed, &metadata);

        assert_eq!(merged["summary"], json!("existing summary"));
        assert_eq!(merged["conversation_id"], metadata["conversation_id"]);
        assert_eq!(merged["turn_end"], json!(2));
        assert_eq!(merged["source_date"], metadata["source_date"]);
    }

    #[test]
    fn source_message_merge_preserves_order_and_deduplicates() {
        let first = uuid(1);
        let second = uuid(2);
        let third = uuid(3);

        assert_eq!(
            merge_memory_table_fill_source_message_ids(&[first, second], &[second, third]),
            vec![first, second, third]
        );
    }

    #[test]
    fn embedding_text_matches_python_vectorized_table_builders() {
        assert_eq!(
            memory_table_fill_embedding_text(
                "characters",
                &object(json!({
                    "name": "Ava",
                    "relationship": "friend",
                    "description": "warm",
                    "recent_dynamics": "called yesterday"
                })),
            ),
            Some("Ava friend warm called yesterday".to_string())
        );
        assert_eq!(
            memory_table_fill_embedding_text(
                "tasks",
                &object(json!({
                    "title": "Call Alice",
                    "status": "done"
                })),
            ),
            Some("Call Alice done".to_string())
        );
        assert_eq!(
            memory_table_fill_embedding_text(
                "events",
                &object(json!({
                    "title": "Dinner",
                    "description": "with Alice",
                    "event_date": "2026-05-15T00:00:00Z"
                })),
            ),
            Some("Dinner with Alice 2026-05-15T00:00:00Z".to_string())
        );
        assert_eq!(
            memory_table_fill_embedding_text("chat_summaries", &object(json!({"summary": "skip"}))),
            None
        );
    }

    #[test]
    fn apply_plan_materializes_insert_update_delete_and_skip_semantics() {
        let record_id = uuid(42);
        let source_id = uuid(7);
        let instructions = vec![
            MemoryTableFillInstructionPlan {
                op: "insert".to_string(),
                table: "chat_summaries".to_string(),
                record_id: None,
                data: object(json!({
                    "content": {"deep_record": "brief summary"}
                })),
            },
            MemoryTableFillInstructionPlan {
                op: "update".to_string(),
                table: "tasks".to_string(),
                record_id: Some(record_id),
                data: object(json!({
                    "content": {"task_code": "Call Alice", "status": "done"}
                })),
            },
            MemoryTableFillInstructionPlan {
                op: "delete".to_string(),
                table: "events".to_string(),
                record_id: Some(record_id),
                data: Map::new(),
            },
            MemoryTableFillInstructionPlan {
                op: "delete".to_string(),
                table: "events".to_string(),
                record_id: None,
                data: Map::new(),
            },
        ];
        let metadata = object(json!({
            "conversation_id": "00000000-0000-0000-0000-000000000010",
            "message_id_start": "00000000-0000-0000-0000-000000000011",
            "message_id_end": "00000000-0000-0000-0000-000000000012",
            "turn_start": 5,
            "turn_end": 6,
            "source_date": "2026-05-15T00:00:00Z"
        }));

        let plan = build_memory_table_fill_apply_plan(&instructions, &[source_id], &metadata);

        assert_eq!(
            plan.runtime_owner,
            "python TaskIQ worker remains production owner"
        );
        assert_eq!(plan.steps[0].action, "create_record");
        assert_eq!(
            plan.steps[0].typed_fields["summary"],
            json!("brief summary")
        );
        assert_eq!(plan.steps[0].typed_fields["turn_end"], json!(6));
        assert_eq!(plan.steps[0].audit_source.as_deref(), Some("ai_table_fill"));
        assert_eq!(plan.steps[1].action, "user_update_record");
        assert_eq!(plan.steps[1].typed_fields["title"], json!("Call Alice"));
        assert_eq!(plan.steps[1].typed_fields["status"], json!("done"));
        assert_eq!(
            plan.steps[1].audit_source.as_deref(),
            Some("user_manual via current Python user_update_record delegate")
        );
        assert_eq!(plan.steps[2].action, "delete_record");
        assert_eq!(plan.steps[3].action, "skip");
        assert_eq!(
            plan.steps[3].expected_error.as_deref(),
            Some("record_id required for delete")
        );
        assert!(plan.stop_line.contains("Phase D prep only"));
        assert!(plan.stop_line.contains("does not execute SQL"));
    }

    #[test]
    fn stop_line_keeps_runtime_nonclaims_explicit() {
        assert!(MEMORY_TABLE_FILL_APPLY_PLAN_STOP_LINE.contains("Phase D prep only"));
        assert!(MEMORY_TABLE_FILL_APPLY_PLAN_STOP_LINE.contains("does not execute SQL"));
        assert!(
            MEMORY_TABLE_FILL_APPLY_PLAN_STOP_LINE
                .contains("replace Python apply_fill_instructions/auto_fill_if_due")
        );
        assert!(
            MEMORY_TABLE_FILL_APPLY_PLAN_STOP_LINE
                .contains("migrate table_fill/all memory rebuild runtime ownership")
        );
        assert!(MEMORY_TABLE_FILL_APPLY_PLAN_STOP_LINE.contains("retire Python"));
        assert!(MEMORY_TABLE_FILL_EMBEDDING_TEXT_STOP_LINE.contains("Phase D parity prep only"));
        assert!(MEMORY_TABLE_FILL_EMBEDDING_TEXT_STOP_LINE.contains("characters/tasks/events"));
        assert!(
            MEMORY_TABLE_FILL_EMBEDDING_TEXT_STOP_LINE
                .contains("does not call an embedding provider")
        );
    }
}
