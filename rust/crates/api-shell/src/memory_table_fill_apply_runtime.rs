use async_trait::async_trait;
use serde::{Deserialize, Serialize};
use serde_json::{Map, Value, json};
use thiserror::Error;
use uuid::Uuid;

use crate::memory_table_fill_apply_plan::{
    MemoryTableFillApplyStepPlan, MemoryTableFillInstructionPlan,
    build_memory_table_fill_apply_step_plan, merge_memory_table_fill_source_message_ids,
};

pub const MEMORY_TABLE_FILL_APPLY_RUNTIME_STOP_LINE: &str = "Memory table-fill apply runtime executes Rust-side per-instruction service semantics through a repository trait, including insert/update/delete result shaping, Python-compatible failure result shaping, source-message union, and mandatory atomic mutation-plus-audit repository commands, but it does not make embedding side effects part of the record-and-audit transaction, enqueue Redis/TaskIQ work, migrate table_fill/all memory rebuild runtime ownership, or retire Python.";

#[derive(Debug, Error, Clone, PartialEq, Eq)]
pub enum MemoryTableFillApplyRuntimeError {
    #[error("repository error: {0}")]
    Repository(String),
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MemoryTableFillApplyRuntimeRequest {
    pub user_id: Uuid,
    pub character_id: Uuid,
    pub instructions: Vec<MemoryTableFillInstructionPlan>,
    #[serde(default)]
    pub source_message_ids: Vec<Uuid>,
    #[serde(default)]
    pub chat_summary_metadata: Map<String, Value>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MemoryTableFillExistingRecord {
    pub id: Uuid,
    #[serde(default)]
    pub content: Map<String, Value>,
    #[serde(default)]
    pub typed_fields: Map<String, Value>,
    #[serde(default)]
    pub source_message_ids: Vec<Uuid>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MemoryTableFillCreateRecordCommand {
    pub user_id: Uuid,
    pub character_id: Uuid,
    pub table: String,
    pub content: Map<String, Value>,
    pub typed_fields: Map<String, Value>,
    pub source_message_ids: Vec<Uuid>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MemoryTableFillUpdateRecordCommand {
    pub user_id: Uuid,
    pub character_id: Uuid,
    pub table: String,
    pub record_id: Uuid,
    pub content: Map<String, Value>,
    pub typed_fields: Map<String, Value>,
    pub source_message_ids: Vec<Uuid>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryTableFillDeleteRecordCommand {
    pub user_id: Uuid,
    pub character_id: Uuid,
    pub table: String,
    pub record_id: Uuid,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MemoryTableFillAuditContext {
    pub source: String,
    pub change_patch: Value,
    pub source_message_ids: Vec<Uuid>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MemoryTableFillInstructionResult {
    pub index: usize,
    pub success: bool,
    pub record_id: Option<Uuid>,
    pub error: Option<String>,
    #[serde(default)]
    pub typed_fields: Map<String, Value>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MemoryTableFillApplyRuntimeResponse {
    pub results: Vec<MemoryTableFillInstructionResult>,
    pub runtime_owner: String,
    pub stop_line: String,
}

#[async_trait]
pub trait MemoryTableFillMutationRepository: Send + Sync {
    async fn create_record_and_audit(
        &self,
        command: MemoryTableFillCreateRecordCommand,
        audit: MemoryTableFillAuditContext,
    ) -> Result<Uuid, MemoryTableFillApplyRuntimeError>;

    async fn get_record(
        &self,
        user_id: Uuid,
        character_id: Uuid,
        table: &str,
        record_id: Uuid,
    ) -> Result<Option<MemoryTableFillExistingRecord>, MemoryTableFillApplyRuntimeError>;

    async fn update_record_and_audit(
        &self,
        command: MemoryTableFillUpdateRecordCommand,
        audit: MemoryTableFillAuditContext,
    ) -> Result<bool, MemoryTableFillApplyRuntimeError>;

    async fn delete_record_and_audit(
        &self,
        command: MemoryTableFillDeleteRecordCommand,
        audit: MemoryTableFillAuditContext,
    ) -> Result<bool, MemoryTableFillApplyRuntimeError>;
}

pub async fn apply_memory_table_fill_instructions<R>(
    repository: &R,
    request: &MemoryTableFillApplyRuntimeRequest,
) -> MemoryTableFillApplyRuntimeResponse
where
    R: MemoryTableFillMutationRepository,
{
    let mut results = Vec::with_capacity(request.instructions.len());

    for (index, instruction) in request.instructions.iter().enumerate() {
        let step = build_memory_table_fill_apply_step_plan(
            index,
            instruction,
            &request.source_message_ids,
            &request.chat_summary_metadata,
        );

        if let Some(error) = step.expected_error.clone() {
            results.push(MemoryTableFillInstructionResult {
                index,
                success: false,
                record_id: step.record_id,
                error: Some(error),
                typed_fields: Map::new(),
            });
            continue;
        }

        let result = match step.action.as_str() {
            "create_record" => apply_insert(repository, request, index, &step).await,
            "user_update_record" => apply_update(repository, request, index, &step).await,
            "delete_record" => apply_delete(repository, request, index, &step).await,
            _ => Ok(MemoryTableFillInstructionResult {
                index,
                success: false,
                record_id: step.record_id,
                error: Some(format!("Unknown action: {}", step.action)),
                typed_fields: Map::new(),
            }),
        };

        match result {
            Ok(instruction_result) => results.push(instruction_result),
            Err(error) => {
                results.push(MemoryTableFillInstructionResult {
                    index,
                    success: false,
                    record_id: None,
                    error: Some(error.to_string()),
                    typed_fields: Map::new(),
                });
            }
        }
    }

    MemoryTableFillApplyRuntimeResponse {
        results,
        runtime_owner: "rust repository-neutral apply service; Python production owner remains"
            .to_string(),
        stop_line: MEMORY_TABLE_FILL_APPLY_RUNTIME_STOP_LINE.to_string(),
    }
}

async fn apply_insert<R>(
    repository: &R,
    request: &MemoryTableFillApplyRuntimeRequest,
    index: usize,
    step: &MemoryTableFillApplyStepPlan,
) -> Result<MemoryTableFillInstructionResult, MemoryTableFillApplyRuntimeError>
where
    R: MemoryTableFillMutationRepository,
{
    let content = value_object_or_empty(&step.content);
    let typed_fields = materialize_insert_typed_fields(&step.table, &step.typed_fields);
    let record_id = repository
        .create_record_and_audit(
            MemoryTableFillCreateRecordCommand {
                user_id: request.user_id,
                character_id: request.character_id,
                table: step.table.clone(),
                content,
                typed_fields: typed_fields.clone(),
                source_message_ids: request.source_message_ids.clone(),
            },
            MemoryTableFillAuditContext {
                source: "ai_table_fill".to_string(),
                change_patch: step.audit_change_patch.clone(),
                source_message_ids: request.source_message_ids.clone(),
            },
        )
        .await?;

    Ok(MemoryTableFillInstructionResult {
        index,
        success: true,
        record_id: Some(record_id),
        error: None,
        typed_fields,
    })
}

async fn apply_update<R>(
    repository: &R,
    request: &MemoryTableFillApplyRuntimeRequest,
    index: usize,
    step: &MemoryTableFillApplyStepPlan,
) -> Result<MemoryTableFillInstructionResult, MemoryTableFillApplyRuntimeError>
where
    R: MemoryTableFillMutationRepository,
{
    let Some(record_id) = step.record_id else {
        return Ok(MemoryTableFillInstructionResult {
            index,
            success: false,
            record_id: None,
            error: Some("record_id required for update".to_string()),
            typed_fields: Map::new(),
        });
    };

    let Some(existing) = repository
        .get_record(
            request.user_id,
            request.character_id,
            &step.table,
            record_id,
        )
        .await?
    else {
        return Ok(MemoryTableFillInstructionResult {
            index,
            success: false,
            record_id: None,
            error: Some("Record not found".to_string()),
            typed_fields: Map::new(),
        });
    };

    let mut merged_content = existing.content.clone();
    for (key, value) in value_object_or_empty(&step.content) {
        merged_content.insert(key, value);
    }
    let merged_source_message_ids = merge_memory_table_fill_source_message_ids(
        &existing.source_message_ids,
        &request.source_message_ids,
    );
    let mut merged_typed_fields = existing.typed_fields.clone();
    for (key, value) in &step.typed_fields {
        merged_typed_fields.insert(key.clone(), value.clone());
    }

    let updated = repository
        .update_record_and_audit(
            MemoryTableFillUpdateRecordCommand {
                user_id: request.user_id,
                character_id: request.character_id,
                table: step.table.clone(),
                record_id,
                content: merged_content.clone(),
                typed_fields: step.typed_fields.clone(),
                source_message_ids: merged_source_message_ids,
            },
            MemoryTableFillAuditContext {
                source: "user_manual".to_string(),
                change_patch: json!({
                    "old": Value::Object(existing.content),
                    "new": Value::Object(merged_content),
                }),
                source_message_ids: Vec::new(),
            },
        )
        .await?;

    if !updated {
        return Ok(MemoryTableFillInstructionResult {
            index,
            success: false,
            record_id: None,
            error: Some("Record not found".to_string()),
            typed_fields: Map::new(),
        });
    }

    Ok(MemoryTableFillInstructionResult {
        index,
        success: true,
        record_id: Some(record_id),
        error: None,
        typed_fields: merged_typed_fields,
    })
}

async fn apply_delete<R>(
    repository: &R,
    request: &MemoryTableFillApplyRuntimeRequest,
    index: usize,
    step: &MemoryTableFillApplyStepPlan,
) -> Result<MemoryTableFillInstructionResult, MemoryTableFillApplyRuntimeError>
where
    R: MemoryTableFillMutationRepository,
{
    let Some(record_id) = step.record_id else {
        return Ok(MemoryTableFillInstructionResult {
            index,
            success: false,
            record_id: None,
            error: Some("record_id required for delete".to_string()),
            typed_fields: Map::new(),
        });
    };

    let deleted = repository
        .delete_record_and_audit(
            MemoryTableFillDeleteRecordCommand {
                user_id: request.user_id,
                character_id: request.character_id,
                table: step.table.clone(),
                record_id,
            },
            MemoryTableFillAuditContext {
                source: "ai_table_fill".to_string(),
                change_patch: step.audit_change_patch.clone(),
                source_message_ids: request.source_message_ids.clone(),
            },
        )
        .await?;

    if !deleted {
        return Ok(MemoryTableFillInstructionResult {
            index,
            success: false,
            record_id: None,
            error: Some("Record not found".to_string()),
            typed_fields: Map::new(),
        });
    }

    Ok(MemoryTableFillInstructionResult {
        index,
        success: true,
        record_id: Some(record_id),
        error: None,
        typed_fields: Map::new(),
    })
}

fn value_object_or_empty(value: &Value) -> Map<String, Value> {
    value.as_object().cloned().unwrap_or_default()
}

fn materialize_insert_typed_fields(table: &str, fields: &Map<String, Value>) -> Map<String, Value> {
    let mut typed_fields = fields.clone();
    if table == "tasks" && !typed_fields.contains_key("status") {
        typed_fields.insert("status".to_string(), Value::String("pending".to_string()));
    }
    typed_fields
}

#[cfg(test)]
mod tests {
    use super::{
        MEMORY_TABLE_FILL_APPLY_RUNTIME_STOP_LINE, MemoryTableFillApplyRuntimeError,
        MemoryTableFillApplyRuntimeRequest, MemoryTableFillAuditContext,
        MemoryTableFillCreateRecordCommand, MemoryTableFillDeleteRecordCommand,
        MemoryTableFillExistingRecord, MemoryTableFillMutationRepository,
        MemoryTableFillUpdateRecordCommand, apply_memory_table_fill_instructions,
    };
    use crate::memory_table_fill_apply_plan::MemoryTableFillInstructionPlan;
    use async_trait::async_trait;
    use serde_json::{Map, Value, json};
    use std::collections::HashMap;
    use std::sync::{Arc, Mutex};
    use uuid::Uuid;

    #[derive(Debug, Clone)]
    struct StoredRecord {
        user_id: Uuid,
        character_id: Uuid,
        content: Map<String, Value>,
        typed_fields: Map<String, Value>,
        source_message_ids: Vec<Uuid>,
    }

    #[derive(Clone, Default)]
    struct FakeMemoryTableFillRepository {
        records: Arc<Mutex<HashMap<(String, Uuid), StoredRecord>>>,
        audit_sources: Arc<Mutex<Vec<String>>>,
        fail_audit: Arc<Mutex<bool>>,
    }

    impl FakeMemoryTableFillRepository {
        fn insert_existing(
            &self,
            user_id: Uuid,
            character_id: Uuid,
            table: &str,
            id: Uuid,
            content: Map<String, Value>,
            typed_fields: Map<String, Value>,
            source_message_ids: Vec<Uuid>,
        ) {
            self.records.lock().unwrap().insert(
                (table.to_string(), id),
                StoredRecord {
                    user_id,
                    character_id,
                    content,
                    typed_fields,
                    source_message_ids,
                },
            );
        }

        fn stored(
            &self,
            user_id: Uuid,
            character_id: Uuid,
            table: &str,
            id: Uuid,
        ) -> Option<StoredRecord> {
            self.records
                .lock()
                .unwrap()
                .get(&(table.to_string(), id))
                .filter(|record| record.user_id == user_id && record.character_id == character_id)
                .cloned()
        }
    }

    #[async_trait]
    impl MemoryTableFillMutationRepository for FakeMemoryTableFillRepository {
        async fn create_record_and_audit(
            &self,
            command: MemoryTableFillCreateRecordCommand,
            audit: MemoryTableFillAuditContext,
        ) -> Result<Uuid, MemoryTableFillApplyRuntimeError> {
            if command.table == "fail_create" {
                return Err(MemoryTableFillApplyRuntimeError::Repository(
                    "create failed".to_string(),
                ));
            }
            let id = Uuid::new_v4();
            if *self.fail_audit.lock().unwrap() {
                return Err(MemoryTableFillApplyRuntimeError::Repository(
                    "audit failed".to_string(),
                ));
            }
            self.insert_existing(
                command.user_id,
                command.character_id,
                &command.table,
                id,
                command.content,
                command.typed_fields,
                command.source_message_ids,
            );
            self.audit_sources.lock().unwrap().push(audit.source);
            Ok(id)
        }

        async fn get_record(
            &self,
            user_id: Uuid,
            character_id: Uuid,
            table: &str,
            record_id: Uuid,
        ) -> Result<Option<MemoryTableFillExistingRecord>, MemoryTableFillApplyRuntimeError>
        {
            Ok(self
                .stored(user_id, character_id, table, record_id)
                .map(|record| MemoryTableFillExistingRecord {
                    id: record_id,
                    content: record.content,
                    typed_fields: record.typed_fields,
                    source_message_ids: record.source_message_ids,
                }))
        }

        async fn update_record_and_audit(
            &self,
            command: MemoryTableFillUpdateRecordCommand,
            audit: MemoryTableFillAuditContext,
        ) -> Result<bool, MemoryTableFillApplyRuntimeError> {
            let mut records = self.records.lock().unwrap();
            let Some(record) = records.get_mut(&(command.table, command.record_id)) else {
                return Ok(false);
            };
            if record.user_id != command.user_id || record.character_id != command.character_id {
                return Ok(false);
            }
            if *self.fail_audit.lock().unwrap() {
                return Err(MemoryTableFillApplyRuntimeError::Repository(
                    "audit failed".to_string(),
                ));
            }
            record.content = command.content;
            for (key, value) in command.typed_fields {
                record.typed_fields.insert(key, value);
            }
            record.source_message_ids = command.source_message_ids;
            self.audit_sources.lock().unwrap().push(audit.source);
            Ok(true)
        }

        async fn delete_record_and_audit(
            &self,
            command: MemoryTableFillDeleteRecordCommand,
            audit: MemoryTableFillAuditContext,
        ) -> Result<bool, MemoryTableFillApplyRuntimeError> {
            let mut records = self.records.lock().unwrap();
            let key = (command.table, command.record_id);
            let belongs_to_character = records.get(&key).is_some_and(|record| {
                record.user_id == command.user_id && record.character_id == command.character_id
            });
            if !belongs_to_character {
                return Ok(false);
            }
            if *self.fail_audit.lock().unwrap() {
                return Err(MemoryTableFillApplyRuntimeError::Repository(
                    "audit failed".to_string(),
                ));
            }
            let deleted = records.remove(&key).is_some();
            self.audit_sources.lock().unwrap().push(audit.source);
            Ok(deleted)
        }
    }

    fn object(value: Value) -> Map<String, Value> {
        value.as_object().expect("fixture should be object").clone()
    }

    fn uuid(n: u128) -> Uuid {
        Uuid::from_u128(n)
    }

    #[tokio::test]
    async fn apply_runtime_inserts_updates_deletes_and_writes_audits() {
        let repository = FakeMemoryTableFillRepository::default();
        let user_id = uuid(1);
        let character_id = uuid(2);
        let source_one = uuid(3);
        let source_two = uuid(4);
        let task_id = uuid(5);
        let event_id = uuid(6);
        repository.insert_existing(
            user_id,
            character_id,
            "tasks",
            task_id,
            object(json!({"keep": "old", "status": "pending"})),
            object(json!({"title": "Existing title", "status": "pending"})),
            vec![source_one],
        );
        repository.insert_existing(
            user_id,
            character_id,
            "events",
            event_id,
            object(json!({"title": "old"})),
            object(json!({"title": "old"})),
            vec![],
        );

        let response = apply_memory_table_fill_instructions(
            &repository,
            &MemoryTableFillApplyRuntimeRequest {
                user_id,
                character_id,
                instructions: vec![
                    MemoryTableFillInstructionPlan {
                        op: "insert".to_string(),
                        table: "chat_summaries".to_string(),
                        record_id: None,
                        data: object(json!({"content": {"deep_record": "brief summary"}})),
                    },
                    MemoryTableFillInstructionPlan {
                        op: "update".to_string(),
                        table: "tasks".to_string(),
                        record_id: Some(task_id),
                        data: object(json!({
                            "content": {"task_code": "Call Alice", "status": "done"}
                        })),
                    },
                    MemoryTableFillInstructionPlan {
                        op: "delete".to_string(),
                        table: "events".to_string(),
                        record_id: Some(event_id),
                        data: Map::new(),
                    },
                ],
                source_message_ids: vec![source_one, source_two],
                chat_summary_metadata: object(json!({
                    "conversation_id": "00000000-0000-0000-0000-000000000010",
                    "message_id_start": "00000000-0000-0000-0000-000000000011",
                    "message_id_end": "00000000-0000-0000-0000-000000000012",
                    "turn_start": 7,
                    "turn_end": 8
                })),
            },
        )
        .await;

        assert_eq!(
            response.runtime_owner,
            "rust repository-neutral apply service; Python production owner remains"
        );
        assert!(response.results.iter().all(|result| result.success));
        let updated_task = repository
            .stored(user_id, character_id, "tasks", task_id)
            .expect("task should be updated");
        assert_eq!(updated_task.content["keep"], json!("old"));
        assert_eq!(updated_task.content["task_code"], json!("Call Alice"));
        assert_eq!(updated_task.content["status"], json!("done"));
        assert_eq!(
            updated_task.source_message_ids,
            vec![source_one, source_two]
        );
        assert_eq!(
            response.results[1].typed_fields["title"],
            json!("Call Alice")
        );
        assert_eq!(response.results[1].typed_fields["status"], json!("done"));
        assert!(
            repository
                .stored(user_id, character_id, "events", event_id)
                .is_none()
        );
        assert_eq!(
            *repository.audit_sources.lock().unwrap(),
            vec![
                "ai_table_fill".to_string(),
                "user_manual".to_string(),
                "ai_table_fill".to_string()
            ]
        );
    }

    #[tokio::test]
    async fn cross_character_updates_and_deletes_are_not_found_without_audit() {
        let repository = FakeMemoryTableFillRepository::default();
        let user_id = uuid(20);
        let owner_character_id = uuid(21);
        let request_character_id = uuid(22);
        let task_id = uuid(23);
        let event_id = uuid(24);
        repository.insert_existing(
            user_id,
            owner_character_id,
            "tasks",
            task_id,
            object(json!({"title": "owner task"})),
            object(json!({"title": "owner task", "status": "pending"})),
            vec![],
        );
        repository.insert_existing(
            user_id,
            owner_character_id,
            "events",
            event_id,
            object(json!({"title": "owner event"})),
            object(json!({"title": "owner event"})),
            vec![],
        );

        let response = apply_memory_table_fill_instructions(
            &repository,
            &MemoryTableFillApplyRuntimeRequest {
                user_id,
                character_id: request_character_id,
                instructions: vec![
                    MemoryTableFillInstructionPlan {
                        op: "update".to_string(),
                        table: "tasks".to_string(),
                        record_id: Some(task_id),
                        data: object(json!({"content": {"title": "unauthorized update"}})),
                    },
                    MemoryTableFillInstructionPlan {
                        op: "delete".to_string(),
                        table: "events".to_string(),
                        record_id: Some(event_id),
                        data: Map::new(),
                    },
                ],
                source_message_ids: vec![],
                chat_summary_metadata: Map::new(),
            },
        )
        .await;

        assert_eq!(response.results.len(), 2);
        assert!(response.results.iter().all(|result| !result.success));
        assert!(
            response
                .results
                .iter()
                .all(|result| result.error.as_deref() == Some("Record not found"))
        );
        assert_eq!(
            repository
                .stored(user_id, owner_character_id, "tasks", task_id)
                .expect("owner task should remain unchanged")
                .content["title"],
            json!("owner task")
        );
        assert!(
            repository
                .stored(user_id, owner_character_id, "events", event_id)
                .is_some()
        );
        assert!(repository.audit_sources.lock().unwrap().is_empty());
    }

    #[tokio::test]
    async fn apply_runtime_skips_bad_instructions_and_continues_after_repo_error() {
        let repository = FakeMemoryTableFillRepository::default();
        let response = apply_memory_table_fill_instructions(
            &repository,
            &MemoryTableFillApplyRuntimeRequest {
                user_id: uuid(10),
                character_id: uuid(11),
                instructions: vec![
                    MemoryTableFillInstructionPlan {
                        op: "update".to_string(),
                        table: "tasks".to_string(),
                        record_id: None,
                        data: Map::new(),
                    },
                    MemoryTableFillInstructionPlan {
                        op: "insert".to_string(),
                        table: "fail_create".to_string(),
                        record_id: None,
                        data: object(json!({"content": {"value": "boom"}})),
                    },
                    MemoryTableFillInstructionPlan {
                        op: "insert".to_string(),
                        table: "tasks".to_string(),
                        record_id: None,
                        data: object(json!({"content": {"task_code": "Follow up"}})),
                    },
                ],
                source_message_ids: vec![],
                chat_summary_metadata: Map::new(),
            },
        )
        .await;

        assert_eq!(response.results.len(), 3);
        assert_eq!(
            response.results[0].error.as_deref(),
            Some("record_id required for update")
        );
        assert!(
            response.results[1]
                .error
                .as_deref()
                .is_some_and(|error| error.contains("create failed"))
        );
        assert!(response.results[2].success);
        assert_eq!(response.results[2].typed_fields["status"], json!("pending"));
        assert_eq!(repository.records.lock().unwrap().len(), 1);
        assert_eq!(
            *repository.audit_sources.lock().unwrap(),
            vec!["ai_table_fill".to_string()]
        );
    }

    #[tokio::test]
    async fn audit_failure_leaves_create_update_and_delete_mutations_uncommitted() {
        let repository = FakeMemoryTableFillRepository::default();
        let user_id = uuid(30);
        let character_id = uuid(31);
        let task_id = uuid(32);
        let event_id = uuid(33);
        repository.insert_existing(
            user_id,
            character_id,
            "tasks",
            task_id,
            object(json!({"title": "original task"})),
            object(json!({"title": "original task", "status": "pending"})),
            vec![],
        );
        repository.insert_existing(
            user_id,
            character_id,
            "events",
            event_id,
            object(json!({"title": "original event"})),
            object(json!({"title": "original event"})),
            vec![],
        );
        *repository.fail_audit.lock().unwrap() = true;

        let response = apply_memory_table_fill_instructions(
            &repository,
            &MemoryTableFillApplyRuntimeRequest {
                user_id,
                character_id,
                instructions: vec![
                    MemoryTableFillInstructionPlan {
                        op: "insert".to_string(),
                        table: "custom_notes".to_string(),
                        record_id: None,
                        data: object(json!({"content": {"note": "must roll back"}})),
                    },
                    MemoryTableFillInstructionPlan {
                        op: "update".to_string(),
                        table: "tasks".to_string(),
                        record_id: Some(task_id),
                        data: object(json!({"content": {"title": "must roll back"}})),
                    },
                    MemoryTableFillInstructionPlan {
                        op: "delete".to_string(),
                        table: "events".to_string(),
                        record_id: Some(event_id),
                        data: Map::new(),
                    },
                ],
                source_message_ids: vec![],
                chat_summary_metadata: Map::new(),
            },
        )
        .await;

        assert_eq!(response.results.len(), 3);
        assert!(response.results.iter().all(|result| !result.success));
        assert!(response.results.iter().all(|result| {
            result
                .error
                .as_deref()
                .is_some_and(|error| error.contains("audit failed"))
        }));
        assert_eq!(repository.records.lock().unwrap().len(), 2);
        assert_eq!(
            repository
                .stored(user_id, character_id, "tasks", task_id)
                .expect("task update should be uncommitted")
                .content["title"],
            json!("original task")
        );
        assert!(
            repository
                .stored(user_id, character_id, "events", event_id)
                .is_some()
        );
        assert!(repository.audit_sources.lock().unwrap().is_empty());
    }

    #[tokio::test]
    async fn apply_runtime_python_compatible_failures_do_not_surface_record_ids() {
        let repository = FakeMemoryTableFillRepository::default();
        let missing_record = uuid(999);
        let response = apply_memory_table_fill_instructions(
            &repository,
            &MemoryTableFillApplyRuntimeRequest {
                user_id: uuid(20),
                character_id: uuid(21),
                instructions: vec![
                    MemoryTableFillInstructionPlan {
                        op: "update".to_string(),
                        table: "tasks".to_string(),
                        record_id: Some(missing_record),
                        data: object(json!({"content": {"task_code": "Missing"}})),
                    },
                    MemoryTableFillInstructionPlan {
                        op: "delete".to_string(),
                        table: "events".to_string(),
                        record_id: Some(missing_record),
                        data: Map::new(),
                    },
                ],
                source_message_ids: vec![],
                chat_summary_metadata: Map::new(),
            },
        )
        .await;

        assert_eq!(response.results.len(), 2);
        assert_eq!(response.results[0].record_id, None);
        assert_eq!(response.results[1].record_id, None);
        assert_eq!(
            response.results[0].error.as_deref(),
            Some("Record not found")
        );
        assert_eq!(
            response.results[1].error.as_deref(),
            Some("Record not found")
        );
    }

    #[test]
    fn stop_line_keeps_apply_runtime_atomicity_and_non_claims_explicit() {
        assert!(
            MEMORY_TABLE_FILL_APPLY_RUNTIME_STOP_LINE
                .contains("mandatory atomic mutation-plus-audit repository commands")
        );
        assert!(MEMORY_TABLE_FILL_APPLY_RUNTIME_STOP_LINE.contains("repository trait"));
        assert!(MEMORY_TABLE_FILL_APPLY_RUNTIME_STOP_LINE.contains(
            "does not make embedding side effects part of the record-and-audit transaction"
        ));
        assert!(
            MEMORY_TABLE_FILL_APPLY_RUNTIME_STOP_LINE
                .contains("migrate table_fill/all memory rebuild runtime ownership")
        );
        assert!(MEMORY_TABLE_FILL_APPLY_RUNTIME_STOP_LINE.contains("retire Python"));
    }
}
