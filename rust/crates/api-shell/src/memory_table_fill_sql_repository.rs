use async_trait::async_trait;
use chrono::{DateTime, Utc};
use serde_json::{Map, Value, json};
use sqlx::{PgPool, Row};
use uuid::Uuid;

use crate::memory_table_fill_apply_runtime::{
    MemoryTableFillApplyRuntimeError, MemoryTableFillAuditCommand,
    MemoryTableFillCreateRecordCommand, MemoryTableFillDeleteRecordCommand,
    MemoryTableFillExistingRecord, MemoryTableFillMutationRepository,
    MemoryTableFillUpdateRecordCommand,
};

pub const MEMORY_TABLE_FILL_SQL_REPOSITORY_STOP_LINE: &str = "Memory table-fill SQL repository is Phase D DB-backed foundation only: it implements an unmounted SQLx repository for table-fill insert/update/delete/audit commands across builtin and custom memory tables, but it does not register an Axum route, enqueue work, disable Python apply_fill_instructions/auto_fill_if_due, migrate table_fill/all runtime ownership, prove embedding parity, prove token/finalize parity, cut over queues, or retire Python.";

#[derive(Debug, Clone)]
pub struct SqlxMemoryTableFillMutationRepository {
    pool: PgPool,
}

impl SqlxMemoryTableFillMutationRepository {
    pub fn new(pool: PgPool) -> Self {
        Self { pool }
    }
}

#[async_trait]
impl MemoryTableFillMutationRepository for SqlxMemoryTableFillMutationRepository {
    async fn create_record(
        &self,
        command: MemoryTableFillCreateRecordCommand,
    ) -> Result<Uuid, MemoryTableFillApplyRuntimeError> {
        let id = Uuid::new_v4();
        match table_kind(&command.table) {
            MemoryTableKind::WorldAnchor => {
                let row = sqlx::query(world_anchor_upsert_sql())
                    .bind(id)
                    .bind(command.user_id)
                    .bind(command.character_id)
                    .bind(Value::Object(command.content))
                    .bind(optional_string(&command.typed_fields, "recent_life_track"))
                    .fetch_one(&self.pool)
                    .await
                    .map_err(sql_error)?;
                Ok(row.get("id"))
            }
            MemoryTableKind::MentalState => {
                let row = sqlx::query(mental_state_upsert_sql())
                    .bind(id)
                    .bind(command.user_id)
                    .bind(command.character_id)
                    .bind(Value::Object(command.content))
                    .fetch_one(&self.pool)
                    .await
                    .map_err(sql_error)?;
                Ok(row.get("id"))
            }
            MemoryTableKind::Characters => {
                sqlx::query(character_insert_sql())
                    .bind(id)
                    .bind(command.user_id)
                    .bind(command.character_id)
                    .bind(required_string(
                        &command.typed_fields,
                        "name",
                        &command.table,
                    )?)
                    .bind(optional_string(&command.typed_fields, "relationship"))
                    .bind(optional_string(&command.typed_fields, "description"))
                    .bind(optional_string(&command.typed_fields, "recent_dynamics"))
                    .bind(Value::Object(command.content))
                    .bind(source_message_ids_json(&command.source_message_ids))
                    .execute(&self.pool)
                    .await
                    .map_err(sql_error)?;
                Ok(id)
            }
            MemoryTableKind::Tasks => {
                sqlx::query(task_insert_sql())
                    .bind(id)
                    .bind(command.user_id)
                    .bind(command.character_id)
                    .bind(required_string(
                        &command.typed_fields,
                        "title",
                        &command.table,
                    )?)
                    .bind(
                        optional_string(&command.typed_fields, "status")
                            .unwrap_or_else(|| "pending".to_string()),
                    )
                    .bind(Value::Object(command.content))
                    .bind(source_message_ids_json(&command.source_message_ids))
                    .execute(&self.pool)
                    .await
                    .map_err(sql_error)?;
                Ok(id)
            }
            MemoryTableKind::ChatSummaries => {
                let conversation_id = strict_optional_conversation_id(&command.typed_fields)?;
                let row = sqlx::query(chat_summary_insert_sql())
                    .bind(id)
                    .bind(command.user_id)
                    .bind(command.character_id)
                    .bind(required_string(
                        &command.typed_fields,
                        "summary",
                        &command.table,
                    )?)
                    .bind(optional_datetime(&command.typed_fields, "source_date"))
                    .bind(Value::Object(command.content))
                    .bind(conversation_id)
                    .bind(optional_uuid(&command.typed_fields, "message_id_start"))
                    .bind(optional_uuid(&command.typed_fields, "message_id_end"))
                    .bind(optional_i32(&command.typed_fields, "turn_start"))
                    .bind(optional_i32(&command.typed_fields, "turn_end"))
                    .bind(source_message_ids_json(&command.source_message_ids))
                    .fetch_optional(&self.pool)
                    .await
                    .map_err(sql_error)?;
                row.map(|row| row.get("id")).ok_or_else(|| {
                    invalid_input(
                        "conversation_id must reference an owned conversation for this character",
                    )
                })
            }
            MemoryTableKind::Events => {
                sqlx::query(event_insert_sql())
                    .bind(id)
                    .bind(command.user_id)
                    .bind(command.character_id)
                    .bind(required_string(
                        &command.typed_fields,
                        "title",
                        &command.table,
                    )?)
                    .bind(optional_datetime(&command.typed_fields, "event_date"))
                    .bind(optional_string(&command.typed_fields, "description"))
                    .bind(Value::Object(command.content))
                    .bind(source_message_ids_json(&command.source_message_ids))
                    .execute(&self.pool)
                    .await
                    .map_err(sql_error)?;
                Ok(id)
            }
            MemoryTableKind::Generic => {
                sqlx::query(generic_insert_sql())
                    .bind(id)
                    .bind(command.user_id)
                    .bind(command.character_id)
                    .bind(&command.table)
                    .bind(Value::Object(command.content))
                    .bind(source_message_ids_json(&command.source_message_ids))
                    .execute(&self.pool)
                    .await
                    .map_err(sql_error)?;
                Ok(id)
            }
        }
    }

    async fn get_record(
        &self,
        user_id: Uuid,
        table: &str,
        record_id: Uuid,
    ) -> Result<Option<MemoryTableFillExistingRecord>, MemoryTableFillApplyRuntimeError> {
        let row = match table_kind(table) {
            MemoryTableKind::Generic => {
                sqlx::query(generic_get_sql())
                    .bind(record_id)
                    .bind(user_id)
                    .bind(table)
                    .fetch_optional(&self.pool)
                    .await
            }
            kind => {
                sqlx::query(builtin_get_sql(kind))
                    .bind(record_id)
                    .bind(user_id)
                    .fetch_optional(&self.pool)
                    .await
            }
        }
        .map_err(sql_error)?;

        Ok(row.map(|row| MemoryTableFillExistingRecord {
            id: record_id,
            content: row_content_map(&row),
            typed_fields: row_typed_fields(table, &row),
            source_message_ids: row_source_message_ids(&row),
        }))
    }

    async fn update_record(
        &self,
        command: MemoryTableFillUpdateRecordCommand,
    ) -> Result<bool, MemoryTableFillApplyRuntimeError> {
        let result = match table_kind(&command.table) {
            MemoryTableKind::WorldAnchor => {
                sqlx::query(world_anchor_update_sql())
                    .bind(command.record_id)
                    .bind(command.user_id)
                    .bind(Value::Object(command.content))
                    .bind(field_present(&command.typed_fields, "recent_life_track"))
                    .bind(optional_string(&command.typed_fields, "recent_life_track"))
                    .execute(&self.pool)
                    .await
            }
            MemoryTableKind::MentalState => {
                sqlx::query(mental_state_update_sql())
                    .bind(command.record_id)
                    .bind(command.user_id)
                    .bind(Value::Object(command.content))
                    .execute(&self.pool)
                    .await
            }
            MemoryTableKind::Characters => {
                sqlx::query(character_update_sql())
                    .bind(command.record_id)
                    .bind(command.user_id)
                    .bind(Value::Object(command.content))
                    .bind(field_present(&command.typed_fields, "name"))
                    .bind(optional_string(&command.typed_fields, "name"))
                    .bind(field_present(&command.typed_fields, "relationship"))
                    .bind(optional_string(&command.typed_fields, "relationship"))
                    .bind(field_present(&command.typed_fields, "description"))
                    .bind(optional_string(&command.typed_fields, "description"))
                    .bind(field_present(&command.typed_fields, "recent_dynamics"))
                    .bind(optional_string(&command.typed_fields, "recent_dynamics"))
                    .bind(source_message_ids_json(&command.source_message_ids))
                    .execute(&self.pool)
                    .await
            }
            MemoryTableKind::Tasks => {
                sqlx::query(task_update_sql())
                    .bind(command.record_id)
                    .bind(command.user_id)
                    .bind(Value::Object(command.content))
                    .bind(field_present(&command.typed_fields, "title"))
                    .bind(optional_string(&command.typed_fields, "title"))
                    .bind(field_present(&command.typed_fields, "status"))
                    .bind(optional_string(&command.typed_fields, "status"))
                    .bind(source_message_ids_json(&command.source_message_ids))
                    .execute(&self.pool)
                    .await
            }
            MemoryTableKind::ChatSummaries => {
                let conversation_id = strict_optional_conversation_id(&command.typed_fields)?;
                sqlx::query(chat_summary_update_sql())
                    .bind(command.record_id)
                    .bind(command.user_id)
                    .bind(Value::Object(command.content))
                    .bind(field_present(&command.typed_fields, "summary"))
                    .bind(optional_string(&command.typed_fields, "summary"))
                    .bind(field_present(&command.typed_fields, "source_date"))
                    .bind(optional_datetime(&command.typed_fields, "source_date"))
                    .bind(field_present(&command.typed_fields, "conversation_id"))
                    .bind(conversation_id)
                    .bind(field_present(&command.typed_fields, "message_id_start"))
                    .bind(optional_uuid(&command.typed_fields, "message_id_start"))
                    .bind(field_present(&command.typed_fields, "message_id_end"))
                    .bind(optional_uuid(&command.typed_fields, "message_id_end"))
                    .bind(field_present(&command.typed_fields, "turn_start"))
                    .bind(optional_i32(&command.typed_fields, "turn_start"))
                    .bind(field_present(&command.typed_fields, "turn_end"))
                    .bind(optional_i32(&command.typed_fields, "turn_end"))
                    .bind(source_message_ids_json(&command.source_message_ids))
                    .bind(command.character_id)
                    .execute(&self.pool)
                    .await
            }
            MemoryTableKind::Events => {
                sqlx::query(event_update_sql())
                    .bind(command.record_id)
                    .bind(command.user_id)
                    .bind(Value::Object(command.content))
                    .bind(field_present(&command.typed_fields, "title"))
                    .bind(optional_string(&command.typed_fields, "title"))
                    .bind(field_present(&command.typed_fields, "event_date"))
                    .bind(optional_datetime(&command.typed_fields, "event_date"))
                    .bind(field_present(&command.typed_fields, "description"))
                    .bind(optional_string(&command.typed_fields, "description"))
                    .bind(source_message_ids_json(&command.source_message_ids))
                    .execute(&self.pool)
                    .await
            }
            MemoryTableKind::Generic => {
                sqlx::query(generic_update_sql())
                    .bind(command.record_id)
                    .bind(command.user_id)
                    .bind(&command.table)
                    .bind(Value::Object(command.content))
                    .bind(source_message_ids_json(&command.source_message_ids))
                    .execute(&self.pool)
                    .await
            }
        }
        .map_err(sql_error)?;

        Ok(result.rows_affected() > 0)
    }

    async fn delete_record(
        &self,
        command: MemoryTableFillDeleteRecordCommand,
    ) -> Result<bool, MemoryTableFillApplyRuntimeError> {
        let result = match table_kind(&command.table) {
            MemoryTableKind::Generic => {
                sqlx::query(generic_delete_sql())
                    .bind(command.record_id)
                    .bind(command.user_id)
                    .bind(&command.table)
                    .execute(&self.pool)
                    .await
            }
            kind => {
                sqlx::query(builtin_delete_sql(kind))
                    .bind(command.record_id)
                    .bind(command.user_id)
                    .execute(&self.pool)
                    .await
            }
        }
        .map_err(sql_error)?;

        Ok(result.rows_affected() > 0)
    }

    async fn write_audit_log(
        &self,
        command: MemoryTableFillAuditCommand,
    ) -> Result<(), MemoryTableFillApplyRuntimeError> {
        sqlx::query(audit_insert_sql())
            .bind(Uuid::new_v4())
            .bind(command.user_id)
            .bind(command.character_id)
            .bind(command.table)
            .bind(command.record_id)
            .bind(command.source)
            .bind(command.change_patch)
            .bind(source_message_ids_json(&command.source_message_ids))
            .execute(&self.pool)
            .await
            .map_err(sql_error)?;
        Ok(())
    }

    async fn rollback_instruction(
        &self,
        _index: usize,
        _error: &MemoryTableFillApplyRuntimeError,
    ) -> Result<(), MemoryTableFillApplyRuntimeError> {
        Ok(())
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum MemoryTableKind {
    WorldAnchor,
    MentalState,
    Characters,
    Tasks,
    ChatSummaries,
    Events,
    Generic,
}

fn table_kind(table: &str) -> MemoryTableKind {
    match table {
        "world_anchor" => MemoryTableKind::WorldAnchor,
        "mental_state" => MemoryTableKind::MentalState,
        "characters" => MemoryTableKind::Characters,
        "tasks" => MemoryTableKind::Tasks,
        "chat_summaries" => MemoryTableKind::ChatSummaries,
        "events" => MemoryTableKind::Events,
        _ => MemoryTableKind::Generic,
    }
}

fn sql_error(error: sqlx::Error) -> MemoryTableFillApplyRuntimeError {
    MemoryTableFillApplyRuntimeError::Repository(error.to_string())
}

fn invalid_input(message: impl Into<String>) -> MemoryTableFillApplyRuntimeError {
    MemoryTableFillApplyRuntimeError::Repository(message.into())
}

fn field_present(fields: &Map<String, Value>, key: &str) -> bool {
    fields.contains_key(key)
}

fn optional_string(fields: &Map<String, Value>, key: &str) -> Option<String> {
    fields
        .get(key)
        .and_then(Value::as_str)
        .map(ToString::to_string)
}

fn required_string(
    fields: &Map<String, Value>,
    key: &str,
    table: &str,
) -> Result<String, MemoryTableFillApplyRuntimeError> {
    optional_string(fields, key).ok_or_else(|| {
        invalid_input(format!(
            "table_fill SQL repository requires typed field {key} for {table}"
        ))
    })
}

fn optional_i32(fields: &Map<String, Value>, key: &str) -> Option<i32> {
    fields
        .get(key)
        .and_then(Value::as_i64)
        .and_then(|value| i32::try_from(value).ok())
}

fn optional_uuid(fields: &Map<String, Value>, key: &str) -> Option<Uuid> {
    fields
        .get(key)
        .and_then(Value::as_str)
        .and_then(|value| Uuid::parse_str(value).ok())
}

fn strict_optional_conversation_id(
    fields: &Map<String, Value>,
) -> Result<Option<Uuid>, MemoryTableFillApplyRuntimeError> {
    match fields.get("conversation_id") {
        None | Some(Value::Null) => Ok(None),
        Some(Value::String(value)) => Uuid::parse_str(value).map(Some).map_err(|_| {
            invalid_input("conversation_id must be a UUID string or null when provided")
        }),
        Some(_) => Err(invalid_input(
            "conversation_id must be a UUID string or null when provided",
        )),
    }
}

fn optional_datetime(fields: &Map<String, Value>, key: &str) -> Option<DateTime<Utc>> {
    fields
        .get(key)
        .and_then(Value::as_str)
        .and_then(|value| DateTime::parse_from_rfc3339(value).ok())
        .map(|value| value.with_timezone(&Utc))
}

fn source_message_ids_json(ids: &[Uuid]) -> Value {
    json!(ids.iter().map(Uuid::to_string).collect::<Vec<_>>())
}

fn row_content_map(row: &sqlx::postgres::PgRow) -> Map<String, Value> {
    row.try_get::<Option<Value>, _>("content")
        .ok()
        .flatten()
        .and_then(|value| value.as_object().cloned())
        .unwrap_or_default()
}

fn row_typed_fields(table: &str, row: &sqlx::postgres::PgRow) -> Map<String, Value> {
    let mut typed_fields = Map::new();
    match table_kind(table) {
        MemoryTableKind::WorldAnchor => {
            insert_optional_string(&mut typed_fields, "recent_life_track", row);
        }
        MemoryTableKind::MentalState | MemoryTableKind::Generic => {}
        MemoryTableKind::Characters => {
            insert_optional_string(&mut typed_fields, "name", row);
            insert_optional_string(&mut typed_fields, "relationship", row);
            insert_optional_string(&mut typed_fields, "description", row);
            insert_optional_string(&mut typed_fields, "recent_dynamics", row);
        }
        MemoryTableKind::Tasks => {
            insert_optional_string(&mut typed_fields, "title", row);
            insert_optional_string(&mut typed_fields, "status", row);
        }
        MemoryTableKind::ChatSummaries => {
            insert_optional_string(&mut typed_fields, "summary", row);
            insert_optional_datetime(&mut typed_fields, "source_date", row);
            insert_optional_uuid(&mut typed_fields, "conversation_id", row);
            insert_optional_uuid(&mut typed_fields, "message_id_start", row);
            insert_optional_uuid(&mut typed_fields, "message_id_end", row);
            insert_optional_i32(&mut typed_fields, "turn_start", row);
            insert_optional_i32(&mut typed_fields, "turn_end", row);
        }
        MemoryTableKind::Events => {
            insert_optional_string(&mut typed_fields, "title", row);
            insert_optional_datetime(&mut typed_fields, "event_date", row);
            insert_optional_string(&mut typed_fields, "description", row);
        }
    }
    typed_fields
}

fn insert_optional_string(fields: &mut Map<String, Value>, key: &str, row: &sqlx::postgres::PgRow) {
    if let Ok(Some(value)) = row.try_get::<Option<String>, _>(key) {
        fields.insert(key.to_string(), Value::String(value));
    }
}

fn insert_optional_datetime(
    fields: &mut Map<String, Value>,
    key: &str,
    row: &sqlx::postgres::PgRow,
) {
    if let Ok(Some(value)) = row.try_get::<Option<DateTime<Utc>>, _>(key) {
        fields.insert(key.to_string(), Value::String(value.to_rfc3339()));
    }
}

fn insert_optional_uuid(fields: &mut Map<String, Value>, key: &str, row: &sqlx::postgres::PgRow) {
    if let Ok(Some(value)) = row.try_get::<Option<Uuid>, _>(key) {
        fields.insert(key.to_string(), Value::String(value.to_string()));
    }
}

fn insert_optional_i32(fields: &mut Map<String, Value>, key: &str, row: &sqlx::postgres::PgRow) {
    if let Ok(Some(value)) = row.try_get::<Option<i32>, _>(key) {
        fields.insert(key.to_string(), json!(value));
    }
}

fn row_source_message_ids(row: &sqlx::postgres::PgRow) -> Vec<Uuid> {
    row.try_get::<Option<Value>, _>("source_message_ids")
        .ok()
        .flatten()
        .and_then(|value| value.as_array().cloned())
        .unwrap_or_default()
        .into_iter()
        .filter_map(|value| value.as_str().and_then(|id| Uuid::parse_str(id).ok()))
        .collect()
}

fn world_anchor_upsert_sql() -> &'static str {
    "INSERT INTO memory_world_anchor \
     (id, user_id, character_id, content, recent_life_track, version) \
     VALUES ($1, $2, $3, $4, $5, 1) \
     ON CONFLICT ON CONSTRAINT uq_world_anchor_user_char DO UPDATE SET \
       content = EXCLUDED.content, \
       recent_life_track = COALESCE(EXCLUDED.recent_life_track, memory_world_anchor.recent_life_track), \
       version = memory_world_anchor.version + 1, \
       updated_at = NOW() \
     RETURNING id"
}

fn mental_state_upsert_sql() -> &'static str {
    "INSERT INTO memory_mental_state \
     (id, user_id, character_id, content, version) \
     VALUES ($1, $2, $3, $4, 1) \
     ON CONFLICT ON CONSTRAINT uq_mental_state_user_char DO UPDATE SET \
       content = EXCLUDED.content, \
       version = memory_mental_state.version + 1, \
       updated_at = NOW() \
     RETURNING id"
}

fn character_insert_sql() -> &'static str {
    "INSERT INTO memory_characters \
     (id, user_id, character_id, name, relationship, description, recent_dynamics, content, version, source_message_ids) \
     VALUES ($1, $2, $3, $4, $5, $6, $7, $8, 1, $9)"
}

fn task_insert_sql() -> &'static str {
    "INSERT INTO memory_tasks \
     (id, user_id, character_id, title, status, content, version, source_message_ids) \
     VALUES ($1, $2, $3, $4, $5, $6, 1, $7)"
}

fn chat_summary_insert_sql() -> &'static str {
    "WITH conversation_scope AS ( \
       SELECT id FROM conversations \
       WHERE id = $7 AND user_id = $2 AND character_id = $3 \
       FOR UPDATE \
     ) \
     INSERT INTO memory_chat_summaries \
     (id, user_id, character_id, summary, source_date, content, conversation_id, message_id_start, message_id_end, turn_start, turn_end, version, source_message_ids) \
     SELECT $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, 1, $12 \
     WHERE $7 IS NULL OR EXISTS (SELECT 1 FROM conversation_scope) \
     RETURNING id"
}

fn event_insert_sql() -> &'static str {
    "INSERT INTO memory_events \
     (id, user_id, character_id, title, event_date, description, content, version, source_message_ids) \
     VALUES ($1, $2, $3, $4, $5, $6, $7, 1, $8)"
}

fn generic_insert_sql() -> &'static str {
    "INSERT INTO memory_generic \
     (id, user_id, character_id, table_name, content, version, source_message_ids) \
     VALUES ($1, $2, $3, $4, $5, 1, $6)"
}

fn builtin_get_sql(kind: MemoryTableKind) -> &'static str {
    match kind {
        MemoryTableKind::WorldAnchor => {
            "SELECT content, recent_life_track, NULL::jsonb AS source_message_ids FROM memory_world_anchor WHERE id = $1 AND user_id = $2 LIMIT 1"
        }
        MemoryTableKind::MentalState => {
            "SELECT content, NULL::jsonb AS source_message_ids FROM memory_mental_state WHERE id = $1 AND user_id = $2 LIMIT 1"
        }
        MemoryTableKind::Characters => {
            "SELECT content, name, relationship, description, recent_dynamics, source_message_ids FROM memory_characters WHERE id = $1 AND user_id = $2 LIMIT 1"
        }
        MemoryTableKind::Tasks => {
            "SELECT content, title, status, source_message_ids FROM memory_tasks WHERE id = $1 AND user_id = $2 LIMIT 1"
        }
        MemoryTableKind::ChatSummaries => {
            "SELECT content, summary, source_date, conversation_id, message_id_start, message_id_end, turn_start, turn_end, source_message_ids FROM memory_chat_summaries WHERE id = $1 AND user_id = $2 LIMIT 1"
        }
        MemoryTableKind::Events => {
            "SELECT content, title, event_date, description, source_message_ids FROM memory_events WHERE id = $1 AND user_id = $2 LIMIT 1"
        }
        MemoryTableKind::Generic => generic_get_sql(),
    }
}

fn generic_get_sql() -> &'static str {
    "SELECT content, source_message_ids FROM memory_generic WHERE id = $1 AND user_id = $2 AND table_name = $3 LIMIT 1"
}

fn world_anchor_update_sql() -> &'static str {
    "UPDATE memory_world_anchor SET \
       content = $3, \
       recent_life_track = CASE WHEN $4 THEN $5 ELSE recent_life_track END, \
       version = version + 1, updated_at = NOW() \
     WHERE id = $1 AND user_id = $2"
}

fn mental_state_update_sql() -> &'static str {
    "UPDATE memory_mental_state SET content = $3, version = version + 1, updated_at = NOW() \
     WHERE id = $1 AND user_id = $2"
}

fn character_update_sql() -> &'static str {
    "UPDATE memory_characters SET \
       content = $3, \
       name = CASE WHEN $4 THEN $5 ELSE name END, \
       relationship = CASE WHEN $6 THEN $7 ELSE relationship END, \
       description = CASE WHEN $8 THEN $9 ELSE description END, \
       recent_dynamics = CASE WHEN $10 THEN $11 ELSE recent_dynamics END, \
       source_message_ids = $12, \
       version = version + 1, updated_at = NOW() \
     WHERE id = $1 AND user_id = $2"
}

fn task_update_sql() -> &'static str {
    "UPDATE memory_tasks SET \
       content = $3, \
       title = CASE WHEN $4 THEN $5 ELSE title END, \
       status = CASE WHEN $6 THEN $7 ELSE status END, \
       source_message_ids = $8, \
       version = version + 1, updated_at = NOW() \
     WHERE id = $1 AND user_id = $2"
}

fn chat_summary_update_sql() -> &'static str {
    "WITH conversation_scope AS ( \
       SELECT id FROM conversations \
       WHERE id = $9 AND user_id = $2 AND character_id = $19 \
       FOR UPDATE \
     ) \
     UPDATE memory_chat_summaries SET \
       content = $3, \
       summary = CASE WHEN $4 THEN $5 ELSE summary END, \
       source_date = CASE WHEN $6 THEN $7 ELSE source_date END, \
       conversation_id = CASE WHEN $8 THEN $9 ELSE conversation_id END, \
       message_id_start = CASE WHEN $10 THEN $11 ELSE message_id_start END, \
       message_id_end = CASE WHEN $12 THEN $13 ELSE message_id_end END, \
       turn_start = CASE WHEN $14 THEN $15 ELSE turn_start END, \
       turn_end = CASE WHEN $16 THEN $17 ELSE turn_end END, \
       source_message_ids = $18, \
       version = version + 1 \
     WHERE id = $1 AND user_id = $2 AND character_id = $19 \
       AND (NOT $8 OR $9 IS NULL OR EXISTS (SELECT 1 FROM conversation_scope))"
}

fn event_update_sql() -> &'static str {
    "UPDATE memory_events SET \
       content = $3, \
       title = CASE WHEN $4 THEN $5 ELSE title END, \
       event_date = CASE WHEN $6 THEN $7 ELSE event_date END, \
       description = CASE WHEN $8 THEN $9 ELSE description END, \
       source_message_ids = $10, \
       version = version + 1, updated_at = NOW() \
     WHERE id = $1 AND user_id = $2"
}

fn generic_update_sql() -> &'static str {
    "UPDATE memory_generic SET \
       content = $4, source_message_ids = $5, version = version + 1, updated_at = NOW() \
     WHERE id = $1 AND user_id = $2 AND table_name = $3"
}

fn builtin_delete_sql(kind: MemoryTableKind) -> &'static str {
    match kind {
        MemoryTableKind::WorldAnchor => {
            "DELETE FROM memory_world_anchor WHERE id = $1 AND user_id = $2"
        }
        MemoryTableKind::MentalState => {
            "DELETE FROM memory_mental_state WHERE id = $1 AND user_id = $2"
        }
        MemoryTableKind::Characters => {
            "DELETE FROM memory_characters WHERE id = $1 AND user_id = $2"
        }
        MemoryTableKind::Tasks => "DELETE FROM memory_tasks WHERE id = $1 AND user_id = $2",
        MemoryTableKind::ChatSummaries => {
            "DELETE FROM memory_chat_summaries WHERE id = $1 AND user_id = $2"
        }
        MemoryTableKind::Events => "DELETE FROM memory_events WHERE id = $1 AND user_id = $2",
        MemoryTableKind::Generic => generic_delete_sql(),
    }
}

fn generic_delete_sql() -> &'static str {
    "DELETE FROM memory_generic WHERE id = $1 AND user_id = $2 AND table_name = $3"
}

fn audit_insert_sql() -> &'static str {
    "INSERT INTO memory_audit_log \
     (id, user_id, character_id, table_name, record_id, source, change_patch, source_message_ids) \
     VALUES ($1, $2, $3, $4, $5, $6, $7, $8)"
}

#[cfg(test)]
mod tests {
    use super::{
        MEMORY_TABLE_FILL_SQL_REPOSITORY_STOP_LINE, MemoryTableKind, audit_insert_sql,
        builtin_delete_sql, character_update_sql, chat_summary_insert_sql, chat_summary_update_sql,
        event_insert_sql, generic_delete_sql, generic_insert_sql, optional_datetime, optional_i32,
        optional_uuid, required_string, source_message_ids_json, strict_optional_conversation_id,
        table_kind, task_insert_sql, task_update_sql,
    };
    use serde_json::{Map, Value, json};
    use uuid::Uuid;

    fn object(value: Value) -> Map<String, Value> {
        value.as_object().expect("fixture should be object").clone()
    }

    #[test]
    fn sql_repository_maps_builtin_and_custom_tables_without_dynamic_table_names() {
        assert_eq!(table_kind("tasks"), MemoryTableKind::Tasks);
        assert_eq!(table_kind("events"), MemoryTableKind::Events);
        assert_eq!(table_kind("custom_notes"), MemoryTableKind::Generic);
        assert!(generic_insert_sql().contains("INSERT INTO memory_generic"));
        assert!(generic_delete_sql().contains("AND table_name = $3"));
        assert!(!generic_insert_sql().contains("custom_notes"));
    }

    #[test]
    fn sql_repository_covers_builtin_insert_update_delete_and_audit_shapes() {
        assert!(task_insert_sql().contains("INSERT INTO memory_tasks"));
        assert!(task_insert_sql().contains("source_message_ids"));
        assert!(task_update_sql().contains("title = CASE WHEN $4 THEN $5 ELSE title END"));
        assert!(character_update_sql().contains("recent_dynamics = CASE WHEN $10 THEN $11"));
        assert!(chat_summary_insert_sql().contains("conversation_id"));
        assert!(chat_summary_update_sql().contains("version = version + 1"));
        assert!(event_insert_sql().contains("event_date"));
        assert!(builtin_delete_sql(MemoryTableKind::Tasks).contains("DELETE FROM memory_tasks"));
        assert!(audit_insert_sql().contains("INSERT INTO memory_audit_log"));
        assert!(audit_insert_sql().contains("change_patch"));
        assert!(audit_insert_sql().contains("source_message_ids"));
    }

    #[test]
    fn chat_summary_mutations_scope_conversation_to_owner_and_character() {
        let insert_sql = chat_summary_insert_sql()
            .split_whitespace()
            .collect::<Vec<_>>()
            .join(" ");
        let update_sql = chat_summary_update_sql()
            .split_whitespace()
            .collect::<Vec<_>>()
            .join(" ");

        for sql in [&insert_sql, &update_sql] {
            assert!(sql.contains("FROM conversations"));
            assert!(sql.contains("user_id = $2"));
            assert!(sql.contains("FOR UPDATE"));
            assert!(sql.contains("IS NULL OR EXISTS"));
        }
        assert!(insert_sql.contains("id = $7 AND user_id = $2 AND character_id = $3"));
        assert!(insert_sql.contains("RETURNING id"));
        assert!(update_sql.contains("id = $9 AND user_id = $2 AND character_id = $19"));
        assert!(update_sql.contains("WHERE id = $1 AND user_id = $2 AND character_id = $19"));
        assert!(update_sql.contains("NOT $8 OR $9 IS NULL OR EXISTS"));
    }

    #[test]
    fn typed_value_parsers_match_table_fill_contract_inputs() {
        let fields = object(json!({
            "title": "Call Alice",
            "conversation_id": "00000000-0000-0000-0000-000000000001",
            "turn_start": 2,
            "source_date": "2026-05-15T00:00:00Z"
        }));

        assert_eq!(
            required_string(&fields, "title", "tasks").unwrap(),
            "Call Alice"
        );
        assert_eq!(optional_i32(&fields, "turn_start"), Some(2));
        assert_eq!(
            optional_uuid(&fields, "conversation_id"),
            Some(Uuid::from_u128(1))
        );
        assert!(optional_datetime(&fields, "source_date").is_some());
        assert!(required_string(&fields, "missing", "tasks").is_err());
    }

    #[test]
    fn conversation_id_parser_preserves_absent_null_and_rejects_invalid_non_null_values() {
        assert_eq!(strict_optional_conversation_id(&Map::new()).unwrap(), None);
        assert_eq!(
            strict_optional_conversation_id(&object(json!({ "conversation_id": null }))).unwrap(),
            None
        );
        assert_eq!(
            strict_optional_conversation_id(&object(json!({
                "conversation_id": "00000000-0000-0000-0000-000000000001"
            })))
            .unwrap(),
            Some(Uuid::from_u128(1))
        );
        assert!(
            strict_optional_conversation_id(&object(json!({ "conversation_id": "not-a-uuid" })))
                .is_err()
        );
        assert!(strict_optional_conversation_id(&object(json!({ "conversation_id": 1 }))).is_err());
    }

    #[test]
    fn source_message_ids_are_bound_as_json_string_array() {
        let first = Uuid::from_u128(1);
        let second = Uuid::from_u128(2);

        assert_eq!(
            source_message_ids_json(&[first, second]),
            json!([first.to_string(), second.to_string()])
        );
    }

    #[test]
    fn stop_line_keeps_sql_repository_unmounted_non_claims_explicit() {
        assert!(
            MEMORY_TABLE_FILL_SQL_REPOSITORY_STOP_LINE
                .contains("Phase D DB-backed foundation only")
        );
        assert!(MEMORY_TABLE_FILL_SQL_REPOSITORY_STOP_LINE.contains("unmounted SQLx repository"));
        assert!(
            MEMORY_TABLE_FILL_SQL_REPOSITORY_STOP_LINE.contains("does not register an Axum route")
        );
        assert!(
            MEMORY_TABLE_FILL_SQL_REPOSITORY_STOP_LINE
                .contains("disable Python apply_fill_instructions/auto_fill_if_due")
        );
        assert!(
            MEMORY_TABLE_FILL_SQL_REPOSITORY_STOP_LINE
                .contains("migrate table_fill/all runtime ownership")
        );
        assert!(MEMORY_TABLE_FILL_SQL_REPOSITORY_STOP_LINE.contains("retire Python"));
    }
}
