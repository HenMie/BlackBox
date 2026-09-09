//! Restore history and identities, but never resume side effects from a stale snapshot.
use super::{BackendRuntimeError, JsonMap, Uuid, Value, json};
use std::collections::{BTreeMap, BTreeSet};

const RESTORE_MESSAGE: &str = "Restored from backup; external outcome requires verification";
pub(super) const RESTORE_WARNING: &str = "Historical generation and notifications are not replayed. Unfinished outcomes require verification; memory synchronization requires an explicit retry.";

struct RestoreLookup<'a> {
    jobs: BTreeMap<&'a str, &'a Value>,
    memory_moments: BTreeSet<&'a str>,
    memory_diaries: BTreeSet<&'a str>,
}

impl<'a> RestoreLookup<'a> {
    fn new(archive: &'a JsonMap<String, Value>) -> Self {
        let rows = |table| {
            archive
                .get(table)
                .and_then(Value::as_array)
                .into_iter()
                .flatten()
        };
        Self {
            jobs: rows("async_jobs")
                .filter_map(|row| row.get("id").and_then(Value::as_str).map(|id| (id, row)))
                .collect(),
            memory_moments: rows("social_memory_jobs")
                .filter_map(|row| row.get("moment_id").and_then(Value::as_str))
                .collect(),
            memory_diaries: rows("social_memory_jobs")
                .filter_map(|row| row.get("diary_entry_id").and_then(Value::as_str))
                .collect(),
        }
    }
}

pub(super) fn restore_rows(
    table: &str,
    rows: Vec<Value>,
    archive: &JsonMap<String, Value>,
    user_id: Uuid,
) -> Result<Vec<Value>, BackendRuntimeError> {
    let lookup = RestoreLookup::new(archive);
    rows.into_iter()
        .map(|row| restore_row_with_lookup(table, row, &lookup, user_id))
        .collect()
}

#[cfg(test)]
fn restore_row(
    table: &str,
    value: Value,
    archive: &JsonMap<String, Value>,
    user_id: Uuid,
) -> Result<Value, BackendRuntimeError> {
    restore_row_with_lookup(table, value, &RestoreLookup::new(archive), user_id)
}

fn restore_row_with_lookup(
    table: &str,
    value: Value,
    lookup: &RestoreLookup<'_>,
    user_id: Uuid,
) -> Result<Value, BackendRuntimeError> {
    let mut row = value.as_object().cloned().ok_or_else(|| {
        BackendRuntimeError::InvalidInput(format!(
            "restore table {table} rows must be JSON objects"
        ))
    })?;
    match table {
        "async_jobs" => {
            if !matches!(
                row.get("job_type").and_then(Value::as_str),
                Some("social_diary" | "social_moment" | "social_moment_reply")
            ) {
                return Err(BackendRuntimeError::InvalidInput(
                    "Only social jobs may be restored".to_string(),
                ));
            }
            if !matches!(
                row.get("status").and_then(Value::as_str),
                Some("completed" | "skipped")
            ) {
                row.insert("status".into(), json!("uncertain"));
                row.insert("error_message".into(), json!(RESTORE_MESSAGE));
            }
        }
        "social_generation_tasks" => {
            row.insert("claim_token".into(), Value::Null);
            row.insert("lease_expires_at".into(), Value::Null);
            row.insert("retryable".into(), json!(false));
            let job = row
                .get("job_id")
                .and_then(Value::as_str)
                .and_then(|id| lookup.jobs.get(id))
                .ok_or_else(|| {
                    BackendRuntimeError::InvalidInput(
                        "Social task is missing its job in backup".to_string(),
                    )
                })?;
            if !matches!(
                job.get("status").and_then(Value::as_str),
                Some("completed" | "skipped")
            ) {
                row.insert("error_code".into(), json!("restored_outcome_unverified"));
            }
        }
        "social_memory_jobs" => {
            let character = row
                .get("character_id")
                .and_then(Value::as_str)
                .and_then(|id| Uuid::parse_str(id).ok())
                .ok_or_else(|| {
                    BackendRuntimeError::InvalidInput("Invalid memory job character".to_string())
                })?;
            row.insert(
                "bank_name".into(),
                json!(crate::hindsight::memory_bank_id(user_id, character)),
            );
            row.insert("claim_token".into(), Value::Null);
            row.insert("lease_expires_at".into(), Value::Null);
            if matches!(
                row.get("status").and_then(Value::as_str),
                Some("pending" | "processing")
            ) {
                row.insert("status".into(), json!("failed"));
                row.insert("error_message".into(), json!(RESTORE_MESSAGE));
            }
        }
        "bark_notification_deliveries" => {
            row.insert("lease_token".into(), Value::Null);
            row.insert("lease_until".into(), Value::Null);
            if !matches!(
                row.get("status").and_then(Value::as_str),
                Some("sent" | "disabled")
            ) {
                row.insert("status".into(), json!("uncertain"));
                row.insert("error_code".into(), json!("restored_outcome_unverified"));
                row.insert("error_message".into(), json!(RESTORE_MESSAGE));
            }
        }
        "ai_moments" | "ai_diary_entries" => {
            // jsonb_populate_recordset supplies NULL for absent columns, bypassing SQL defaults.
            if !row.contains_key("memory_sync_status") {
                row.insert("memory_sync_status".into(), json!("unconfirmed"));
            }
            if matches!(
                row.get("memory_sync_status").and_then(Value::as_str),
                Some("pending" | "processing")
            ) {
                let memory_contents = if table == "ai_moments" {
                    &lookup.memory_moments
                } else {
                    &lookup.memory_diaries
                };
                let has_job = row
                    .get("id")
                    .and_then(Value::as_str)
                    .is_some_and(|id| memory_contents.contains(id));
                row.insert(
                    "memory_sync_status".into(),
                    json!(if has_job { "failed" } else { "unconfirmed" }),
                );
                row.insert("memory_sync_error".into(), json!(RESTORE_MESSAGE));
            }
        }
        _ => {}
    }
    Ok(Value::Object(row))
}

#[cfg(test)]
mod tests {
    use super::*;
    use sqlx::Row;

    #[tokio::test]
    #[ignore = "requires isolated PostgreSQL; set BLACKBOX_SOCIAL_TEST_DATABASE_URL"]
    async fn social_backup_roundtrip_preserves_history_without_dispatch() {
        let pool = sqlx::postgres::PgPoolOptions::new()
            .max_connections(2)
            .connect(&std::env::var("BLACKBOX_SOCIAL_TEST_DATABASE_URL").unwrap())
            .await
            .unwrap();
        let mut tx = pool.begin().await.unwrap();
        let user = Uuid::new_v4();
        let character = Uuid::new_v4();
        let task = Uuid::new_v4();
        let content = Uuid::new_v4();
        let backup_job = Uuid::new_v4();
        sqlx::query("INSERT INTO users(id,email,password_hash,username,timezone,status) VALUES($1,$2,'test-only','backup-test','UTC','active')")
            .bind(user).bind(format!("{user}@example.invalid")).execute(tx.as_mut()).await.unwrap();
        sqlx::query("INSERT INTO ai_characters(id,user_id,name,is_default) VALUES($1,$2,'backup-test',true)")
            .bind(character).bind(user).execute(tx.as_mut()).await.unwrap();
        sqlx::query("INSERT INTO async_jobs(id,user_id,job_type,status,social_character_id,attempts,max_attempts) VALUES($1,$2,'social_moment','running',$3,1,0),($4,$2,'backup','completed',NULL,1,3)")
            .bind(task).bind(user).bind(character).bind(backup_job).execute(tx.as_mut()).await.unwrap();
        sqlx::query("INSERT INTO social_generation_tasks(job_id,user_id,character_id,kind,business_key,input_snapshot,phase,claim_token,lease_expires_at) VALUES($1,$2,$3,'moment','restore-test','{}','provider_started',$4,now()+interval '1 minute')")
            .bind(task).bind(user).bind(character).bind(Uuid::new_v4()).execute(tx.as_mut()).await.unwrap();
        sqlx::query("INSERT INTO social_generation_requests(user_id,kind,idempotency_key,request_hash,job_id) VALUES($1,'moment','original-key','original-hash',$2)")
            .bind(user).bind(task).execute(tx.as_mut()).await.unwrap();
        sqlx::query("INSERT INTO social_generation_outbox(job_id) VALUES($1)")
            .bind(task)
            .execute(tx.as_mut())
            .await
            .unwrap();
        sqlx::query("INSERT INTO social_generation_attempts(job_id,attempt,claim_token,started_at) VALUES($1,1,$2,now())")
            .bind(task).bind(Uuid::new_v4()).execute(tx.as_mut()).await.unwrap();
        sqlx::query("INSERT INTO ai_moments(id,user_id,character_id,content,memory_sync_status,trigger_type) VALUES($1,$2,$3,'preserved body','processing','scheduled')")
            .bind(content).bind(user).bind(character).execute(tx.as_mut()).await.unwrap();
        sqlx::query("INSERT INTO social_memory_jobs(id,user_id,character_id,moment_id,bank_name,request,operation_id,status,phase,available_at,updated_at) VALUES($1,$2,$3,$1,'bank','{}',$1,'processing','poll',now(),now())")
            .bind(content).bind(user).bind(character).execute(tx.as_mut()).await.unwrap();
        sqlx::query("INSERT INTO bark_notification_deliveries(id,user_id,character_id,task_id,result_id,kind,title,body,status) VALUES($1,$2,$3,$4,$5,'moment','title','body','pending')")
            .bind(Uuid::new_v4()).bind(user).bind(character).bind(task).bind(content).execute(tx.as_mut()).await.unwrap();
        sqlx::query("INSERT INTO social_schedule_occurrences(user_id,character_id,kind,occurrence_key,local_date,rule,decision,job_id,created_at) VALUES($1,$2,'moment','original-slot',CURRENT_DATE,'{}','created',$3,now())")
            .bind(user).bind(character).bind(task).execute(tx.as_mut()).await.unwrap();

        let mut archive = JsonMap::new();
        for table in super::super::export_table_names() {
            let rows = sqlx::query(&super::super::build_export_table_query(table))
                .bind(user)
                .fetch_all(tx.as_mut())
                .await
                .unwrap();
            archive.insert(
                (*table).to_string(),
                Value::Array(rows.iter().map(|row| row.get("payload")).collect()),
            );
        }
        assert_eq!(archive["async_jobs"].as_array().unwrap().len(), 1);
        assert_eq!(
            archive["social_generation_outbox"]
                .as_array()
                .unwrap()
                .len(),
            1
        );
        super::super::delete_restore_owned_rows(&mut tx, user, false)
            .await
            .unwrap();
        for table in super::super::restore_import_table_names() {
            let rows = super::super::restore_rows_for_table(&archive, table, None, user).unwrap();
            super::super::import_restore_table_rows(&mut tx, table, rows)
                .await
                .unwrap();
        }
        let restored = sqlx::query("SELECT j.status,t.claim_token,t.retryable,t.error_code FROM async_jobs j JOIN social_generation_tasks t ON t.job_id=j.id WHERE j.id=$1")
            .bind(task).fetch_one(tx.as_mut()).await.unwrap();
        assert_eq!(restored.get::<String, _>("status"), "uncertain");
        assert_eq!(
            restored.get::<String, _>("error_code"),
            "restored_outcome_unverified"
        );
        assert!(restored.get::<Option<Uuid>, _>("claim_token").is_none());
        assert!(!restored.get::<bool, _>("retryable"));
        for (query, expected) in [
            (
                "SELECT status FROM bark_notification_deliveries WHERE user_id=$1",
                "uncertain",
            ),
            (
                "SELECT status FROM social_memory_jobs WHERE user_id=$1",
                "failed",
            ),
            (
                "SELECT memory_sync_status FROM ai_moments WHERE user_id=$1",
                "failed",
            ),
            (
                "SELECT content FROM ai_moments WHERE user_id=$1",
                "preserved body",
            ),
            (
                "SELECT idempotency_key FROM social_generation_requests WHERE user_id=$1",
                "original-key",
            ),
            (
                "SELECT occurrence_key FROM social_schedule_occurrences WHERE user_id=$1",
                "original-slot",
            ),
        ] {
            assert_eq!(
                sqlx::query_scalar::<_, String>(query)
                    .bind(user)
                    .fetch_one(tx.as_mut())
                    .await
                    .unwrap(),
                expected
            );
        }
        assert_eq!(
            sqlx::query_scalar::<_, i64>(
                "SELECT count(*) FROM social_generation_outbox WHERE job_id=$1"
            )
            .bind(task)
            .fetch_one(tx.as_mut())
            .await
            .unwrap(),
            0
        );
        assert_eq!(
            sqlx::query_scalar::<_, i64>("SELECT count(*) FROM async_jobs WHERE id=$1")
                .bind(backup_job)
                .fetch_one(tx.as_mut())
                .await
                .unwrap(),
            1
        );
        tx.rollback().await.unwrap();
        pool.close().await;
    }

    #[test]
    fn restored_social_history_never_resumes_generation_or_notification() {
        for status in ["queued", "running", "failed", "uncertain"] {
            let row = restore_row(
                "async_jobs",
                json!({"job_type":"social_diary", "status":status}),
                &JsonMap::new(),
                Uuid::new_v4(),
            )
            .unwrap();
            assert_eq!(row["status"], "uncertain");
        }
        for status in ["pending", "processing", "failed", "uncertain"] {
            let row = restore_row(
                "bark_notification_deliveries",
                json!({"status":status,"lease_token":"old"}),
                &JsonMap::new(),
                Uuid::new_v4(),
            )
            .unwrap();
            assert_eq!(row["status"], "uncertain");
            assert!(row["lease_token"].is_null());
        }
        for status in ["completed", "skipped"] {
            assert_eq!(
                restore_row(
                    "async_jobs",
                    json!({"job_type":"social_moment", "status":status}),
                    &JsonMap::new(),
                    Uuid::new_v4()
                )
                .unwrap()["status"],
                status
            );
        }
        assert!(
            restore_row(
                "async_jobs",
                json!({"job_type":"restore"}),
                &JsonMap::new(),
                Uuid::new_v4()
            )
            .is_err()
        );
    }

    #[test]
    fn legacy_content_is_unconfirmed_and_memory_resume_is_explicit() {
        let user = Uuid::new_v4();
        let character = Uuid::new_v4();
        let content = Uuid::new_v4();
        assert_eq!(
            restore_row("ai_moments", json!({"id":content}), &JsonMap::new(), user).unwrap()["memory_sync_status"],
            "unconfirmed"
        );
        let job = json!({"character_id":character,"moment_id":content,"status":"processing","operation_id":content,"phase":"poll"});
        let archive = json!({"social_memory_jobs":[job]})
            .as_object()
            .unwrap()
            .clone();
        let restored = restore_row("social_memory_jobs", job, &archive, user).unwrap();
        assert_eq!(restored["status"], "failed");
        assert_eq!(restored["operation_id"], json!(content));
        assert_eq!(restored["phase"], "poll");
        assert_eq!(
            restore_row(
                "ai_moments",
                json!({"id":content,"memory_sync_status":"processing"}),
                &archive,
                user
            )
            .unwrap()["memory_sync_status"],
            "failed"
        );
        assert_eq!(
            restore_row(
                "ai_diary_entries",
                json!({"id":content,"memory_sync_status":"processing"}),
                &JsonMap::new(),
                user
            )
            .unwrap()["memory_sync_status"],
            "unconfirmed"
        );
    }
}
