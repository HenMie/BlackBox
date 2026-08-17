use async_trait::async_trait;
use chrono::{DateTime, Utc};
use serde_json::{Map, Value, json};
use sqlx::{PgPool, Postgres, Row, Transaction};
use uuid::Uuid;

use crate::memory_table_fill_apply_runtime::{
    MemoryTableFillApplyRuntimeError, MemoryTableFillAuditContext,
    MemoryTableFillCreateRecordCommand, MemoryTableFillDeleteRecordCommand,
    MemoryTableFillExistingRecord, MemoryTableFillMutationRepository,
    MemoryTableFillUpdateRecordCommand,
};

pub const MEMORY_TABLE_FILL_SQL_REPOSITORY_STOP_LINE: &str = "Memory table-fill SQL repository is mounted by the Rust public and candidate-write paths and atomically commits each table-fill record mutation with its audit row across builtin and custom memory tables, but it does not include embedding side effects in that transaction, migrate table_fill/all memory rebuild runtime ownership, prove embedding parity, prove token/finalize parity, cut over queues, or retire Python.";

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
    async fn create_record_and_audit(
        &self,
        command: MemoryTableFillCreateRecordCommand,
        audit: MemoryTableFillAuditContext,
    ) -> Result<Uuid, MemoryTableFillApplyRuntimeError> {
        let mut transaction = self.pool.begin().await.map_err(sql_error)?;
        let id = Uuid::new_v4();
        let record_id = match table_kind(&command.table) {
            MemoryTableKind::WorldAnchor => {
                let row = sqlx::query(world_anchor_upsert_sql())
                    .bind(id)
                    .bind(command.user_id)
                    .bind(command.character_id)
                    .bind(Value::Object(command.content))
                    .bind(optional_string(&command.typed_fields, "recent_life_track"))
                    .fetch_one(&mut *transaction)
                    .await
                    .map_err(sql_error)?;
                row.get("id")
            }
            MemoryTableKind::MentalState => {
                let row = sqlx::query(mental_state_upsert_sql())
                    .bind(id)
                    .bind(command.user_id)
                    .bind(command.character_id)
                    .bind(Value::Object(command.content))
                    .fetch_one(&mut *transaction)
                    .await
                    .map_err(sql_error)?;
                row.get("id")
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
                    .execute(&mut *transaction)
                    .await
                    .map_err(sql_error)?;
                id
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
                    .execute(&mut *transaction)
                    .await
                    .map_err(sql_error)?;
                id
            }
            MemoryTableKind::ChatSummaries => {
                let conversation_id =
                    strict_optional_uuid_field(&command.typed_fields, "conversation_id")?;
                let message_id_start =
                    strict_optional_uuid_field(&command.typed_fields, "message_id_start")?;
                let message_id_end =
                    strict_optional_uuid_field(&command.typed_fields, "message_id_end")?;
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
                    .bind(message_id_start)
                    .bind(message_id_end)
                    .bind(optional_i32(&command.typed_fields, "turn_start"))
                    .bind(optional_i32(&command.typed_fields, "turn_end"))
                    .bind(source_message_ids_json(&command.source_message_ids))
                    .fetch_optional(&mut *transaction)
                    .await
                    .map_err(sql_error)?;
                row.map(|row| row.get("id")).ok_or_else(|| {
                    invalid_input(
                        "chat summary references must belong to owned, non-deleted conversation messages for this character",
                    )
                })?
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
                    .execute(&mut *transaction)
                    .await
                    .map_err(sql_error)?;
                id
            }
            MemoryTableKind::Generic => {
                sqlx::query(generic_insert_sql())
                    .bind(id)
                    .bind(command.user_id)
                    .bind(command.character_id)
                    .bind(&command.table)
                    .bind(Value::Object(command.content))
                    .bind(source_message_ids_json(&command.source_message_ids))
                    .execute(&mut *transaction)
                    .await
                    .map_err(sql_error)?;
                id
            }
        };

        insert_audit_log(
            &mut transaction,
            command.user_id,
            command.character_id,
            &command.table,
            record_id,
            audit,
        )
        .await?;
        transaction.commit().await.map_err(sql_error)?;
        Ok(record_id)
    }

    async fn get_record(
        &self,
        user_id: Uuid,
        character_id: Uuid,
        table: &str,
        record_id: Uuid,
    ) -> Result<Option<MemoryTableFillExistingRecord>, MemoryTableFillApplyRuntimeError> {
        let row = match table_kind(table) {
            MemoryTableKind::Generic => {
                sqlx::query(generic_get_sql())
                    .bind(record_id)
                    .bind(user_id)
                    .bind(table)
                    .bind(character_id)
                    .fetch_optional(&self.pool)
                    .await
            }
            kind => {
                sqlx::query(builtin_get_sql(kind))
                    .bind(record_id)
                    .bind(user_id)
                    .bind(character_id)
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

    async fn update_record_and_audit(
        &self,
        command: MemoryTableFillUpdateRecordCommand,
        audit: MemoryTableFillAuditContext,
    ) -> Result<bool, MemoryTableFillApplyRuntimeError> {
        let mut transaction = self.pool.begin().await.map_err(sql_error)?;
        let result = match table_kind(&command.table) {
            MemoryTableKind::WorldAnchor => {
                sqlx::query(world_anchor_update_sql())
                    .bind(command.record_id)
                    .bind(command.user_id)
                    .bind(Value::Object(command.content))
                    .bind(field_present(&command.typed_fields, "recent_life_track"))
                    .bind(optional_string(&command.typed_fields, "recent_life_track"))
                    .bind(command.character_id)
                    .execute(&mut *transaction)
                    .await
            }
            MemoryTableKind::MentalState => {
                sqlx::query(mental_state_update_sql())
                    .bind(command.record_id)
                    .bind(command.user_id)
                    .bind(Value::Object(command.content))
                    .bind(command.character_id)
                    .execute(&mut *transaction)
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
                    .bind(command.character_id)
                    .execute(&mut *transaction)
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
                    .bind(command.character_id)
                    .execute(&mut *transaction)
                    .await
            }
            MemoryTableKind::ChatSummaries => {
                let conversation_id =
                    strict_optional_uuid_field(&command.typed_fields, "conversation_id")?;
                let message_id_start =
                    strict_optional_uuid_field(&command.typed_fields, "message_id_start")?;
                let message_id_end =
                    strict_optional_uuid_field(&command.typed_fields, "message_id_end")?;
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
                    .bind(message_id_start)
                    .bind(field_present(&command.typed_fields, "message_id_end"))
                    .bind(message_id_end)
                    .bind(field_present(&command.typed_fields, "turn_start"))
                    .bind(optional_i32(&command.typed_fields, "turn_start"))
                    .bind(field_present(&command.typed_fields, "turn_end"))
                    .bind(optional_i32(&command.typed_fields, "turn_end"))
                    .bind(source_message_ids_json(&command.source_message_ids))
                    .bind(command.character_id)
                    .execute(&mut *transaction)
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
                    .bind(command.character_id)
                    .execute(&mut *transaction)
                    .await
            }
            MemoryTableKind::Generic => {
                sqlx::query(generic_update_sql())
                    .bind(command.record_id)
                    .bind(command.user_id)
                    .bind(&command.table)
                    .bind(Value::Object(command.content))
                    .bind(source_message_ids_json(&command.source_message_ids))
                    .bind(command.character_id)
                    .execute(&mut *transaction)
                    .await
            }
        }
        .map_err(sql_error)?;

        if result.rows_affected() == 0 {
            return Ok(false);
        }
        insert_audit_log(
            &mut transaction,
            command.user_id,
            command.character_id,
            &command.table,
            command.record_id,
            audit,
        )
        .await?;
        transaction.commit().await.map_err(sql_error)?;
        Ok(true)
    }

    async fn delete_record_and_audit(
        &self,
        command: MemoryTableFillDeleteRecordCommand,
        audit: MemoryTableFillAuditContext,
    ) -> Result<bool, MemoryTableFillApplyRuntimeError> {
        let mut transaction = self.pool.begin().await.map_err(sql_error)?;
        let result = match table_kind(&command.table) {
            MemoryTableKind::Generic => {
                sqlx::query(generic_delete_sql())
                    .bind(command.record_id)
                    .bind(command.user_id)
                    .bind(&command.table)
                    .bind(command.character_id)
                    .execute(&mut *transaction)
                    .await
            }
            kind => {
                sqlx::query(builtin_delete_sql(kind))
                    .bind(command.record_id)
                    .bind(command.user_id)
                    .bind(command.character_id)
                    .execute(&mut *transaction)
                    .await
            }
        }
        .map_err(sql_error)?;

        if result.rows_affected() == 0 {
            return Ok(false);
        }
        insert_audit_log(
            &mut transaction,
            command.user_id,
            command.character_id,
            &command.table,
            command.record_id,
            audit,
        )
        .await?;
        transaction.commit().await.map_err(sql_error)?;
        Ok(true)
    }
}

async fn insert_audit_log(
    transaction: &mut Transaction<'_, Postgres>,
    user_id: Uuid,
    character_id: Uuid,
    table: &str,
    record_id: Uuid,
    audit: MemoryTableFillAuditContext,
) -> Result<(), MemoryTableFillApplyRuntimeError> {
    sqlx::query(audit_insert_sql())
        .bind(Uuid::new_v4())
        .bind(user_id)
        .bind(character_id)
        .bind(table)
        .bind(record_id)
        .bind(audit.source)
        .bind(audit.change_patch)
        .bind(source_message_ids_json(&audit.source_message_ids))
        .execute(&mut **transaction)
        .await
        .map_err(sql_error)?;
    Ok(())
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

fn strict_optional_uuid_field(
    fields: &Map<String, Value>,
    key: &str,
) -> Result<Option<Uuid>, MemoryTableFillApplyRuntimeError> {
    match fields.get(key) {
        None | Some(Value::Null) => Ok(None),
        Some(Value::String(value)) => Uuid::parse_str(value).map(Some).map_err(|_| {
            invalid_input(format!("{key} must be a UUID string or null when provided"))
        }),
        Some(_) => Err(invalid_input(format!(
            "{key} must be a UUID string or null when provided"
        ))),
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
    "WITH conversation_scope AS MATERIALIZED ( \
       SELECT scoped_conversation.id \
       FROM conversations AS scoped_conversation \
       WHERE scoped_conversation.id = $7 \
         AND scoped_conversation.user_id = $2 \
         AND scoped_conversation.character_id = $3 \
       FOR UPDATE \
     ), message_scope AS MATERIALIZED ( \
       SELECT scoped_message.id \
       FROM chat_messages AS scoped_message \
       JOIN conversation_scope \
         ON conversation_scope.id = scoped_message.conversation_id \
       WHERE (scoped_message.id = $8 OR scoped_message.id = $9) \
         AND scoped_message.deleted_at IS NULL \
       ORDER BY scoped_message.id \
       FOR UPDATE OF scoped_message \
     ) \
     INSERT INTO memory_chat_summaries \
     (id, user_id, character_id, summary, source_date, content, conversation_id, message_id_start, message_id_end, turn_start, turn_end, version, source_message_ids) \
     SELECT $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, 1, $12 \
     WHERE ($7 IS NULL AND $8 IS NULL AND $9 IS NULL) \
        OR ( \
          EXISTS (SELECT 1 FROM conversation_scope) \
          AND ($8 IS NULL OR EXISTS (SELECT 1 FROM message_scope WHERE id = $8)) \
          AND ($9 IS NULL OR EXISTS (SELECT 1 FROM message_scope WHERE id = $9)) \
        ) \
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
            "SELECT content, recent_life_track, NULL::jsonb AS source_message_ids FROM memory_world_anchor WHERE id = $1 AND user_id = $2 AND character_id = $3 LIMIT 1"
        }
        MemoryTableKind::MentalState => {
            "SELECT content, NULL::jsonb AS source_message_ids FROM memory_mental_state WHERE id = $1 AND user_id = $2 AND character_id = $3 LIMIT 1"
        }
        MemoryTableKind::Characters => {
            "SELECT content, name, relationship, description, recent_dynamics, source_message_ids FROM memory_characters WHERE id = $1 AND user_id = $2 AND character_id = $3 LIMIT 1"
        }
        MemoryTableKind::Tasks => {
            "SELECT content, title, status, source_message_ids FROM memory_tasks WHERE id = $1 AND user_id = $2 AND character_id = $3 LIMIT 1"
        }
        MemoryTableKind::ChatSummaries => {
            "SELECT content, summary, source_date, conversation_id, message_id_start, message_id_end, turn_start, turn_end, source_message_ids FROM memory_chat_summaries WHERE id = $1 AND user_id = $2 AND character_id = $3 LIMIT 1"
        }
        MemoryTableKind::Events => {
            "SELECT content, title, event_date, description, source_message_ids FROM memory_events WHERE id = $1 AND user_id = $2 AND character_id = $3 LIMIT 1"
        }
        MemoryTableKind::Generic => generic_get_sql(),
    }
}

fn generic_get_sql() -> &'static str {
    "SELECT content, source_message_ids FROM memory_generic WHERE id = $1 AND user_id = $2 AND table_name = $3 AND character_id = $4 LIMIT 1"
}

fn world_anchor_update_sql() -> &'static str {
    "UPDATE memory_world_anchor SET \
       content = $3, \
       recent_life_track = CASE WHEN $4 THEN $5 ELSE recent_life_track END, \
       version = version + 1, updated_at = NOW() \
     WHERE id = $1 AND user_id = $2 AND character_id = $6"
}

fn mental_state_update_sql() -> &'static str {
    "UPDATE memory_mental_state SET content = $3, version = version + 1, updated_at = NOW() \
     WHERE id = $1 AND user_id = $2 AND character_id = $4"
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
     WHERE id = $1 AND user_id = $2 AND character_id = $13"
}

fn task_update_sql() -> &'static str {
    "UPDATE memory_tasks SET \
       content = $3, \
       title = CASE WHEN $4 THEN $5 ELSE title END, \
       status = CASE WHEN $6 THEN $7 ELSE status END, \
       source_message_ids = $8, \
       version = version + 1, updated_at = NOW() \
     WHERE id = $1 AND user_id = $2 AND character_id = $9"
}

fn chat_summary_update_sql() -> &'static str {
    "WITH candidate_scope AS MATERIALIZED ( \
       SELECT candidate_summary.id, \
         candidate_summary.conversation_id AS current_conversation_id, \
         candidate_summary.message_id_start AS current_message_id_start, \
         candidate_summary.message_id_end AS current_message_id_end, \
         CASE WHEN $8 THEN $9 ELSE candidate_summary.conversation_id END AS next_conversation_id, \
         CASE WHEN $10 THEN $11 ELSE candidate_summary.message_id_start END AS next_message_id_start, \
         CASE WHEN $12 THEN $13 ELSE candidate_summary.message_id_end END AS next_message_id_end \
       FROM memory_chat_summaries AS candidate_summary \
       WHERE candidate_summary.id = $1 \
         AND candidate_summary.user_id = $2 \
         AND candidate_summary.character_id = $19 \
     ), conversation_lock_scope AS MATERIALIZED ( \
       SELECT scoped_conversation.id, \
         scoped_conversation.user_id, \
         scoped_conversation.character_id \
       FROM conversations AS scoped_conversation \
       JOIN candidate_scope \
         ON scoped_conversation.id = candidate_scope.current_conversation_id \
         OR ( \
           scoped_conversation.id = candidate_scope.next_conversation_id \
           AND scoped_conversation.user_id = $2 \
           AND scoped_conversation.character_id = $19 \
         ) \
       ORDER BY scoped_conversation.id \
       FOR UPDATE OF scoped_conversation \
     ), next_conversation_scope AS MATERIALIZED ( \
       SELECT conversation_lock_scope.id \
       FROM conversation_lock_scope \
       JOIN candidate_scope \
         ON candidate_scope.next_conversation_id = conversation_lock_scope.id \
       WHERE conversation_lock_scope.user_id = $2 \
         AND conversation_lock_scope.character_id = $19 \
     ), target_scope AS MATERIALIZED ( \
       SELECT locked_summary.id, \
         candidate_scope.next_conversation_id, \
         candidate_scope.next_message_id_start, \
         candidate_scope.next_message_id_end \
       FROM memory_chat_summaries AS locked_summary \
       JOIN candidate_scope ON candidate_scope.id = locked_summary.id \
       WHERE locked_summary.conversation_id IS NOT DISTINCT FROM candidate_scope.current_conversation_id \
         AND locked_summary.message_id_start IS NOT DISTINCT FROM candidate_scope.current_message_id_start \
         AND locked_summary.message_id_end IS NOT DISTINCT FROM candidate_scope.current_message_id_end \
         AND ( \
           candidate_scope.current_conversation_id IS NULL \
           OR EXISTS ( \
             SELECT 1 FROM conversation_lock_scope \
             WHERE id = candidate_scope.current_conversation_id \
           ) \
         ) \
         AND ( \
           candidate_scope.next_conversation_id IS NULL \
           OR EXISTS ( \
             SELECT 1 FROM conversation_lock_scope \
             WHERE id = candidate_scope.next_conversation_id \
           ) \
         ) \
       FOR UPDATE OF locked_summary \
     ), message_scope AS MATERIALIZED ( \
       SELECT scoped_message.id \
       FROM chat_messages AS scoped_message \
       JOIN next_conversation_scope \
         ON next_conversation_scope.id = scoped_message.conversation_id \
       JOIN target_scope \
         ON scoped_message.id = target_scope.next_message_id_start \
         OR scoped_message.id = target_scope.next_message_id_end \
       WHERE scoped_message.deleted_at IS NULL \
       ORDER BY scoped_message.id \
       FOR UPDATE OF scoped_message \
     ) \
     UPDATE memory_chat_summaries AS target_summary SET \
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
     FROM target_scope \
     WHERE target_summary.id = target_scope.id \
       AND ( \
         NOT ($8 OR $10 OR $12) \
         OR ( \
           target_scope.next_conversation_id IS NULL \
           AND target_scope.next_message_id_start IS NULL \
           AND target_scope.next_message_id_end IS NULL \
         ) \
         OR ( \
           EXISTS (SELECT 1 FROM next_conversation_scope) \
           AND ( \
             target_scope.next_message_id_start IS NULL \
             OR EXISTS ( \
               SELECT 1 FROM message_scope \
               WHERE id = target_scope.next_message_id_start \
             ) \
           ) \
           AND ( \
             target_scope.next_message_id_end IS NULL \
             OR EXISTS ( \
               SELECT 1 FROM message_scope \
               WHERE id = target_scope.next_message_id_end \
             ) \
           ) \
         ) \
       )"
}

fn event_update_sql() -> &'static str {
    "UPDATE memory_events SET \
       content = $3, \
       title = CASE WHEN $4 THEN $5 ELSE title END, \
       event_date = CASE WHEN $6 THEN $7 ELSE event_date END, \
       description = CASE WHEN $8 THEN $9 ELSE description END, \
       source_message_ids = $10, \
       version = version + 1, updated_at = NOW() \
     WHERE id = $1 AND user_id = $2 AND character_id = $11"
}

fn generic_update_sql() -> &'static str {
    "UPDATE memory_generic SET \
       content = $4, source_message_ids = $5, version = version + 1, updated_at = NOW() \
     WHERE id = $1 AND user_id = $2 AND table_name = $3 AND character_id = $6"
}

fn builtin_delete_sql(kind: MemoryTableKind) -> &'static str {
    match kind {
        MemoryTableKind::WorldAnchor => {
            "DELETE FROM memory_world_anchor WHERE id = $1 AND user_id = $2 AND character_id = $3"
        }
        MemoryTableKind::MentalState => {
            "DELETE FROM memory_mental_state WHERE id = $1 AND user_id = $2 AND character_id = $3"
        }
        MemoryTableKind::Characters => {
            "DELETE FROM memory_characters WHERE id = $1 AND user_id = $2 AND character_id = $3"
        }
        MemoryTableKind::Tasks => {
            "DELETE FROM memory_tasks WHERE id = $1 AND user_id = $2 AND character_id = $3"
        }
        MemoryTableKind::ChatSummaries => {
            "DELETE FROM memory_chat_summaries WHERE id = $1 AND user_id = $2 AND character_id = $3"
        }
        MemoryTableKind::Events => {
            "DELETE FROM memory_events WHERE id = $1 AND user_id = $2 AND character_id = $3"
        }
        MemoryTableKind::Generic => generic_delete_sql(),
    }
}

fn generic_delete_sql() -> &'static str {
    "DELETE FROM memory_generic WHERE id = $1 AND user_id = $2 AND table_name = $3 AND character_id = $4"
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
        builtin_delete_sql, builtin_get_sql, character_update_sql, chat_summary_insert_sql,
        chat_summary_update_sql, event_insert_sql, event_update_sql, generic_delete_sql,
        generic_get_sql, generic_insert_sql, generic_update_sql, mental_state_update_sql,
        optional_datetime, optional_i32, required_string, source_message_ids_json,
        strict_optional_uuid_field, table_kind, task_insert_sql, task_update_sql,
        world_anchor_update_sql,
    };
    use crate::{
        MemoryTableFillAuditContext, MemoryTableFillCreateRecordCommand,
        MemoryTableFillDeleteRecordCommand, MemoryTableFillMutationRepository,
        MemoryTableFillUpdateRecordCommand, SqlxMemoryTableFillMutationRepository,
    };
    use serde_json::{Map, Value, json};
    use sqlx::postgres::PgPoolOptions;
    use uuid::Uuid;

    fn object(value: Value) -> Map<String, Value> {
        value.as_object().expect("fixture should be object").clone()
    }

    async fn test_pool() -> sqlx::PgPool {
        let database_url = std::env::var("BLACKBOX_TEST_DATABASE_URL")
            .expect("BLACKBOX_TEST_DATABASE_URL must be set for the postgres integration test");
        PgPoolOptions::new()
            .max_connections(1)
            .connect(&database_url)
            .await
            .expect("connect test postgres")
    }

    struct PostgresTestFixture {
        pool: sqlx::PgPool,
        user_id: Uuid,
        character_id: Uuid,
    }

    impl PostgresTestFixture {
        fn repository(&self) -> SqlxMemoryTableFillMutationRepository {
            SqlxMemoryTableFillMutationRepository::new(self.pool.clone())
        }

        async fn audit_count(&self) -> i64 {
            sqlx::query_scalar(
                "SELECT COUNT(*) FROM memory_audit_log \
                 WHERE user_id = $1 AND character_id = $2 AND table_name = 'tasks'",
            )
            .bind(self.user_id)
            .bind(self.character_id)
            .fetch_one(&self.pool)
            .await
            .expect("count audit rows")
        }

        async fn cleanup(self) {
            sqlx::query("DELETE FROM users WHERE id = $1")
                .bind(self.user_id)
                .execute(&self.pool)
                .await
                .expect("clean up postgres test user");
        }
    }

    async fn postgres_test_fixture() -> PostgresTestFixture {
        let pool = test_pool().await;
        let user_id = Uuid::new_v4();
        let character_id = Uuid::new_v4();

        sqlx::query(
            "INSERT INTO users \
             (id, email, password_hash, username, timezone, display_settings, status, role, last_online_at) \
             VALUES ($1, $2, $3, $4, $5, $6, 'active', 'user', NOW())",
        )
        .bind(user_id)
        .bind(format!("{user_id}@example.com"))
        .bind("hash")
        .bind("tester")
        .bind("UTC")
        .bind(json!({}))
        .execute(&pool)
        .await
        .expect("seed user");

        sqlx::query(
            "INSERT INTO ai_characters \
             (id, user_id, name, avatar_url, is_default, embedding_model, embedding_dim, \
              memory_recall_enabled, memory_write_enabled, memory_recall_visible_in_chat, \
              memory_write_visible_in_chat, prompt_template_id, diary_template_id, moment_template_id, \
              chat_scheme_id, diary_scheme_id, moment_scheme_id) \
             VALUES ($1, $2, $3, NULL, FALSE, NULL, 4096, TRUE, TRUE, TRUE, TRUE, NULL, NULL, NULL, NULL, NULL, NULL)",
        )
        .bind(character_id)
        .bind(user_id)
        .bind("tester")
        .execute(&pool)
        .await
        .expect("seed character");

        PostgresTestFixture {
            pool,
            user_id,
            character_id,
        }
    }

    fn failing_audit(operation: &str) -> MemoryTableFillAuditContext {
        MemoryTableFillAuditContext {
            source: "this_source_name_is_definitely_longer_than_thirty_chars".to_string(),
            change_patch: json!({"op": operation, "table": "tasks"}),
            source_message_ids: vec![],
        }
    }

    async fn seed_task(
        fixture: &PostgresTestFixture,
        record_id: Uuid,
        title: &str,
        content: Value,
    ) {
        sqlx::query(
            "INSERT INTO memory_tasks \
             (id, user_id, character_id, title, status, content, version, source_message_ids) \
             VALUES ($1, $2, $3, $4, 'pending', $5, 1, $6)",
        )
        .bind(record_id)
        .bind(fixture.user_id)
        .bind(fixture.character_id)
        .bind(title)
        .bind(content)
        .bind(json!([]))
        .execute(&fixture.pool)
        .await
        .expect("seed task");
    }

    fn assert_audit_overflow(error: crate::MemoryTableFillApplyRuntimeError) {
        assert!(
            format!("{error:?}").contains("value too long for type character varying(30)"),
            "unexpected error: {error:?}"
        );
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
    fn record_mutations_scope_every_table_to_character() {
        for kind in [
            MemoryTableKind::WorldAnchor,
            MemoryTableKind::MentalState,
            MemoryTableKind::Characters,
            MemoryTableKind::Tasks,
            MemoryTableKind::ChatSummaries,
            MemoryTableKind::Events,
        ] {
            assert!(builtin_get_sql(kind).contains("character_id = $3"));
            assert!(builtin_delete_sql(kind).contains("character_id = $3"));
        }

        for (sql, expected_scope) in [
            (world_anchor_update_sql(), "character_id = $6"),
            (mental_state_update_sql(), "character_id = $4"),
            (character_update_sql(), "character_id = $13"),
            (task_update_sql(), "character_id = $9"),
            (chat_summary_update_sql(), "character_id = $19"),
            (event_update_sql(), "character_id = $11"),
        ] {
            assert!(
                sql.contains(expected_scope),
                "missing {expected_scope}: {sql}"
            );
        }

        assert!(generic_get_sql().contains("table_name = $3 AND character_id = $4"));
        assert!(generic_update_sql().contains("table_name = $3 AND character_id = $6"));
        assert!(generic_delete_sql().contains("table_name = $3 AND character_id = $4"));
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
            assert!(sql.contains("FROM conversations AS scoped_conversation"));
            assert!(sql.contains("scoped_conversation.user_id = $2"));
            assert!(sql.contains("FROM chat_messages AS scoped_message"));
            assert!(sql.contains("scoped_message.deleted_at IS NULL"));
            assert!(sql.contains("ORDER BY scoped_message.id"));
            assert!(sql.contains("FOR UPDATE OF scoped_message"));
        }
        assert!(insert_sql.matches("AS MATERIALIZED").count() >= 2);
        assert!(update_sql.matches("AS MATERIALIZED").count() >= 3);
        let insert_conversation_lock = insert_sql
            .find("conversation_scope AS MATERIALIZED")
            .expect("insert conversation lock CTE");
        let insert_message_lock = insert_sql
            .find("message_scope AS MATERIALIZED")
            .expect("insert message lock CTE");
        let insert_mutation = insert_sql
            .find("INSERT INTO memory_chat_summaries")
            .expect("insert mutation");
        assert!(insert_conversation_lock < insert_message_lock);
        assert!(insert_message_lock < insert_mutation);
        let update_candidate = update_sql
            .find("candidate_scope AS MATERIALIZED")
            .expect("update candidate CTE");
        let update_conversation_lock = update_sql
            .find("conversation_lock_scope AS MATERIALIZED")
            .expect("update conversation lock CTE");
        let update_next_conversation = update_sql
            .find("next_conversation_scope AS MATERIALIZED")
            .expect("update next conversation CTE");
        let update_target_lock = update_sql
            .find("target_scope AS MATERIALIZED")
            .expect("update target lock CTE");
        let update_message_lock = update_sql
            .find("message_scope AS MATERIALIZED")
            .expect("update message lock CTE");
        let update_mutation = update_sql
            .find("UPDATE memory_chat_summaries AS target_summary")
            .expect("update mutation");
        assert!(update_candidate < update_conversation_lock);
        assert!(update_conversation_lock < update_next_conversation);
        assert!(update_next_conversation < update_target_lock);
        assert!(update_target_lock < update_message_lock);
        assert!(update_message_lock < update_mutation);
        assert!(insert_sql.contains("scoped_conversation.id = $7"));
        assert!(insert_sql.contains("scoped_conversation.character_id = $3"));
        assert!(insert_sql.contains("$7 IS NULL AND $8 IS NULL AND $9 IS NULL"));
        assert!(insert_sql.contains("scoped_message.id = $8 OR scoped_message.id = $9"));
        assert!(insert_sql.contains("RETURNING id"));
        assert!(update_sql.contains("NOT ($8 OR $10 OR $12)"));
        assert!(
            update_sql.contains("CASE WHEN $8 THEN $9 ELSE candidate_summary.conversation_id END")
        );
        assert!(
            update_sql
                .contains("CASE WHEN $10 THEN $11 ELSE candidate_summary.message_id_start END")
        );
        assert!(
            update_sql.contains("CASE WHEN $12 THEN $13 ELSE candidate_summary.message_id_end END")
        );
        assert!(update_sql.contains("scoped_conversation.character_id = $19"));
        assert!(
            update_sql.contains("scoped_conversation.id = candidate_scope.current_conversation_id")
        );
        assert!(
            update_sql.contains("scoped_conversation.id = candidate_scope.next_conversation_id")
        );
        assert!(update_sql.contains("ORDER BY scoped_conversation.id"));
        assert!(update_sql.contains("WHERE candidate_summary.id = $1"));
        assert!(update_sql.contains("candidate_summary.user_id = $2"));
        assert!(update_sql.contains("candidate_summary.character_id = $19"));
        assert!(update_sql.contains("IS NOT DISTINCT FROM"));
        assert!(update_sql.contains("FROM target_scope"));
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
            strict_optional_uuid_field(&fields, "conversation_id").unwrap(),
            Some(Uuid::from_u128(1))
        );
        assert!(optional_datetime(&fields, "source_date").is_some());
        assert!(required_string(&fields, "missing", "tasks").is_err());
    }

    #[test]
    fn chat_summary_uuid_parsers_preserve_absent_null_and_reject_invalid_non_null_values() {
        for field in ["conversation_id", "message_id_start", "message_id_end"] {
            let with_value = |value| Map::from_iter([(field.to_string(), value)]);
            assert_eq!(
                strict_optional_uuid_field(&Map::new(), field).unwrap(),
                None
            );
            assert_eq!(
                strict_optional_uuid_field(&with_value(Value::Null), field).unwrap(),
                None
            );
            assert_eq!(
                strict_optional_uuid_field(
                    &with_value(Value::String(
                        "00000000-0000-0000-0000-000000000001".to_string(),
                    )),
                    field,
                )
                .unwrap(),
                Some(Uuid::from_u128(1))
            );
            assert!(
                strict_optional_uuid_field(
                    &with_value(Value::String("not-a-uuid".to_string())),
                    field,
                )
                .is_err()
            );
            assert!(strict_optional_uuid_field(&with_value(json!(1)), field).is_err());
        }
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

    #[tokio::test]
    #[ignore = "requires BLACKBOX_TEST_DATABASE_URL and migrated PostgreSQL"]
    async fn create_record_rolls_back_when_audit_insert_overflows_source_length() {
        let fixture = postgres_test_fixture().await;
        let command = MemoryTableFillCreateRecordCommand {
            user_id: fixture.user_id,
            character_id: fixture.character_id,
            table: "tasks".to_string(),
            content: object(json!({"title": "Rollback proof"})),
            typed_fields: object(json!({"title": "Rollback proof"})),
            source_message_ids: vec![],
        };
        let error = fixture
            .repository()
            .create_record_and_audit(command, failing_audit("insert"))
            .await
            .expect_err("audit insert should overflow and fail the transaction");
        assert_audit_overflow(error);

        assert_eq!(fixture.audit_count().await, 0);

        let task_count: i64 = sqlx::query_scalar(
            "SELECT COUNT(*) FROM memory_tasks WHERE user_id = $1 AND character_id = $2",
        )
        .bind(fixture.user_id)
        .bind(fixture.character_id)
        .fetch_one(&fixture.pool)
        .await
        .expect("count task rows");
        assert_eq!(task_count, 0);
        fixture.cleanup().await;
    }

    #[tokio::test]
    #[ignore = "requires BLACKBOX_TEST_DATABASE_URL and migrated PostgreSQL"]
    async fn update_record_rolls_back_when_audit_insert_overflows_source_length() {
        let fixture = postgres_test_fixture().await;
        let record_id = Uuid::new_v4();
        let original_content = json!({"title": "Before update"});
        seed_task(
            &fixture,
            record_id,
            "Before update",
            original_content.clone(),
        )
        .await;

        let command = MemoryTableFillUpdateRecordCommand {
            user_id: fixture.user_id,
            character_id: fixture.character_id,
            table: "tasks".to_string(),
            record_id,
            content: object(json!({"title": "After update"})),
            typed_fields: object(json!({"title": "After update"})),
            source_message_ids: vec![],
        };
        let error = fixture
            .repository()
            .update_record_and_audit(command, failing_audit("update"))
            .await
            .expect_err("audit insert should overflow and roll back the update");
        assert_audit_overflow(error);

        let task: (String, Value, i32) = sqlx::query_as(
            "SELECT title, content, version FROM memory_tasks \
             WHERE id = $1 AND user_id = $2 AND character_id = $3",
        )
        .bind(record_id)
        .bind(fixture.user_id)
        .bind(fixture.character_id)
        .fetch_one(&fixture.pool)
        .await
        .expect("load original task after failed update");
        assert_eq!(task.0, "Before update");
        assert_eq!(task.1, original_content);
        assert_eq!(task.2, 1);
        assert_eq!(fixture.audit_count().await, 0);
        fixture.cleanup().await;
    }

    #[tokio::test]
    #[ignore = "requires BLACKBOX_TEST_DATABASE_URL and migrated PostgreSQL"]
    async fn delete_record_rolls_back_when_audit_insert_overflows_source_length() {
        let fixture = postgres_test_fixture().await;
        let record_id = Uuid::new_v4();
        seed_task(
            &fixture,
            record_id,
            "Before delete",
            json!({"title": "Before delete"}),
        )
        .await;

        let command = MemoryTableFillDeleteRecordCommand {
            user_id: fixture.user_id,
            character_id: fixture.character_id,
            table: "tasks".to_string(),
            record_id,
        };
        let error = fixture
            .repository()
            .delete_record_and_audit(command, failing_audit("delete"))
            .await
            .expect_err("audit insert should overflow and roll back the delete");
        assert_audit_overflow(error);

        let task_exists: bool = sqlx::query_scalar(
            "SELECT EXISTS(SELECT 1 FROM memory_tasks \
             WHERE id = $1 AND user_id = $2 AND character_id = $3)",
        )
        .bind(record_id)
        .bind(fixture.user_id)
        .bind(fixture.character_id)
        .fetch_one(&fixture.pool)
        .await
        .expect("check task after failed delete");
        assert!(task_exists);
        assert_eq!(fixture.audit_count().await, 0);
        fixture.cleanup().await;
    }

    #[test]
    fn stop_line_keeps_sql_repository_atomicity_and_non_claims_explicit() {
        assert!(
            MEMORY_TABLE_FILL_SQL_REPOSITORY_STOP_LINE
                .contains("mounted by the Rust public and candidate-write paths")
        );
        assert!(
            MEMORY_TABLE_FILL_SQL_REPOSITORY_STOP_LINE
                .contains("atomically commits each table-fill record mutation with its audit row")
        );
        assert!(
            MEMORY_TABLE_FILL_SQL_REPOSITORY_STOP_LINE
                .contains("does not include embedding side effects in that transaction")
        );
        assert!(
            MEMORY_TABLE_FILL_SQL_REPOSITORY_STOP_LINE
                .contains("migrate table_fill/all memory rebuild runtime ownership")
        );
        assert!(MEMORY_TABLE_FILL_SQL_REPOSITORY_STOP_LINE.contains("retire Python"));
    }
}
