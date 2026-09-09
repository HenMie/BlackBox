use chrono::{DateTime, Duration, Utc};
use reqwest::Method;
use serde_json::{Value, json};
use sqlx::{PgPool, Postgres, Row, Transaction};
use uuid::Uuid;

use crate::{
    hindsight::{HindsightError, HindsightPort, memory_bank_id},
    public_api::error::ApiError,
    social_tasks::SocialTaskKind,
};

/// The immutable retain request and the content are committed together.
pub async fn enqueue(
    tx: &mut Transaction<'_, Postgres>,
    user_id: Uuid,
    character_id: Uuid,
    kind: SocialTaskKind,
    id: Uuid,
    now: DateTime<Utc>,
) -> Result<(), ApiError> {
    if kind == SocialTaskKind::MomentReply {
        return Ok(());
    }
    sqlx::query("SELECT pg_advisory_xact_lock(hashtextextended($1,0))")
        .bind(format!("social-memory:{id}"))
        .execute(tx.as_mut())
        .await?;
    let exists: bool =
        sqlx::query_scalar("SELECT EXISTS(SELECT 1 FROM social_memory_jobs WHERE id=$1)")
            .bind(id)
            .fetch_one(tx.as_mut())
            .await?;
    if exists {
        return Ok(());
    }
    let character =
        sqlx::query("SELECT name,memory_enabled FROM ai_characters WHERE id=$1 AND user_id=$2")
            .bind(character_id)
            .bind(user_id)
            .fetch_one(tx.as_mut())
            .await?;
    let diary = kind == SocialTaskKind::Diary;
    let query = if diary {
        "SELECT content,created_at,entry_date::text AS document_date FROM ai_diary_entries WHERE id=$1 AND user_id=$2"
    } else {
        "SELECT content,created_at,NULL::text AS document_date FROM ai_moments WHERE id=$1 AND user_id=$2"
    };
    let content = sqlx::query(query)
        .bind(id)
        .bind(user_id)
        .fetch_one(tx.as_mut())
        .await?;
    let source = if diary { "diary" } else { "moment" };
    let date: Option<String> = content.get("document_date");
    let created_at: DateTime<Utc> = content.get("created_at");
    let request = json!({"async":true,"operation_id":id,"items":[{
        "content":content.get::<String,_>("content"),
        "context":if let Some(date)=&date {format!("AI diary for {date}")} else {"AI social post".into()},
        "timestamp":created_at.to_rfc3339(),"metadata":if diary {json!({"source":source,"entry_id":id})} else {json!({"source":source,"moment_id":id})},
        "document_id":if let Some(date)=&date {format!("diary:{date}")} else {format!("moment:{id}")},
        "tags":[format!("source:{source}")],"observation_scopes":"shared","update_mode":"replace"
    }]});
    let status = if character.get::<bool, _>("memory_enabled") {
        "pending"
    } else {
        "disabled"
    };
    sqlx::query("INSERT INTO social_memory_jobs(id,user_id,character_id,diary_entry_id,moment_id,bank_name,request,operation_id,status,available_at,updated_at) VALUES($1,$2,$3,$4,$5,$6,$7,$1,$8,$9,$9)")
        .bind(id).bind(user_id).bind(character_id).bind(diary.then_some(id)).bind((!diary).then_some(id))
        .bind(character.get::<String,_>("name")).bind(request).bind(status).bind(now).execute(tx.as_mut()).await?;
    update_content(tx, id, diary, status, None, None).await
}

async fn update_content(
    tx: &mut Transaction<'_, Postgres>,
    id: Uuid,
    diary: bool,
    status: &str,
    operation: Option<Uuid>,
    error: Option<&str>,
) -> Result<(), ApiError> {
    let query = if diary {
        "UPDATE ai_diary_entries SET memory_sync_status=$2,memory_operation_id=$3,memory_sync_error=$4 WHERE id=$1"
    } else {
        "UPDATE ai_moments SET memory_sync_status=$2,memory_operation_id=$3,memory_sync_error=$4 WHERE id=$1"
    };
    sqlx::query(query)
        .bind(id)
        .bind(status)
        .bind(operation)
        .bind(error)
        .execute(tx.as_mut())
        .await?;
    Ok(())
}

struct MemoryClaim {
    id: Uuid,
    user_id: Uuid,
    character_id: Uuid,
    diary: bool,
    token: Uuid,
    status: String,
    phase: String,
    operation_id: Uuid,
    bank_name: String,
    request: Value,
}

async fn claim(pool: &PgPool, now: DateTime<Utc>) -> Result<Option<MemoryClaim>, ApiError> {
    let token = Uuid::new_v4();
    let row=sqlx::query("UPDATE social_memory_jobs SET claim_token=$2,lease_expires_at=$3,updated_at=$1 WHERE id=(SELECT id FROM social_memory_jobs WHERE status IN ('pending','processing') AND available_at <= $1 AND (lease_expires_at IS NULL OR lease_expires_at <= $1) ORDER BY available_at,id FOR UPDATE SKIP LOCKED LIMIT 1) RETURNING *")
        .bind(now).bind(token).bind(now+Duration::seconds(60)).fetch_optional(pool).await?;
    Ok(row.map(|row| MemoryClaim {
        id: row.get("id"),
        user_id: row.get("user_id"),
        character_id: row.get("character_id"),
        diary: row.get::<Option<Uuid>, _>("diary_entry_id").is_some(),
        token,
        status: row.get("status"),
        phase: row.get("phase"),
        operation_id: row.get("operation_id"),
        bank_name: row.get("bank_name"),
        request: row.get("request"),
    }))
}

async fn execute(
    port: &dyn HindsightPort,
    claim: &MemoryClaim,
) -> Result<&'static str, HindsightError> {
    let bank = memory_bank_id(claim.user_id, claim.character_id);
    if claim.phase == "retain" {
        port.bank_request(
            Method::PUT,
            &bank,
            &[],
            &[],
            Some(json!({"name":claim.bank_name})),
        )
        .await?;
        let response = port
            .bank_request(
                Method::POST,
                &bank,
                &["memories"],
                &[],
                Some(claim.request.clone()),
            )
            .await?;
        let operation = response
            .get("operation_id")
            .and_then(Value::as_str)
            .and_then(|id| Uuid::parse_str(id).ok());
        if operation != Some(claim.operation_id)
            || response.get("success").and_then(Value::as_bool) != Some(true)
            || response.get("async").and_then(Value::as_bool) != Some(true)
        {
            return Err(HindsightError::InvalidResponse(
                "Retain acknowledgement does not match the requested operation".into(),
            ));
        }
        return Ok("processing");
    }
    let response = port
        .bank_request(
            Method::GET,
            &bank,
            &["operations", &claim.operation_id.to_string()],
            &[],
            None,
        )
        .await?;
    match response.get("status").and_then(Value::as_str) {
        Some("completed") => Ok("completed"),
        Some("pending" | "processing") => Ok("processing"),
        Some("failed" | "cancelled") if claim.phase == "retry" => {
            let response = port
                .bank_request(
                    Method::POST,
                    &bank,
                    &["operations", &claim.operation_id.to_string(), "retry"],
                    &[],
                    None,
                )
                .await?;
            if response.get("success").and_then(Value::as_bool) != Some(true)
                || response
                    .get("operation_id")
                    .and_then(Value::as_str)
                    .and_then(|id| Uuid::parse_str(id).ok())
                    != Some(claim.operation_id)
            {
                return Err(HindsightError::InvalidResponse(
                    "Memory retry acknowledgement is invalid".into(),
                ));
            }
            Ok("processing")
        }
        Some("failed" | "cancelled") => Ok("failed"),
        _ => Err(HindsightError::InvalidResponse(
            "Unrecognized memory operation status".into(),
        )),
    }
}

pub async fn run_once(
    pool: &PgPool,
    port: &dyn HindsightPort,
    now: DateTime<Utc>,
) -> Result<(), ApiError> {
    let Some(claim) = claim(pool, now).await? else {
        return Ok(());
    };
    let enabled: bool =
        sqlx::query_scalar("SELECT memory_enabled FROM ai_characters WHERE id=$1 AND user_id=$2")
            .bind(claim.character_id)
            .bind(claim.user_id)
            .fetch_one(pool)
            .await?;
    if claim.phase == "retry" {
        let started = sqlx::query(
            "UPDATE social_memory_jobs SET phase='retry_sent' WHERE id=$1 AND claim_token=$2",
        )
        .bind(claim.id)
        .bind(claim.token)
        .execute(pool)
        .await?;
        if started.rows_affected() != 1 {
            return Err(ApiError::conflict("Memory sync claim expired"));
        }
    }
    let outcome = async {
        if !enabled && claim.status == "pending" {
            Ok("disabled")
        } else {
            execute(port, &claim).await
        }
    };
    tokio::pin!(outcome);
    let mut renewal = tokio::time::interval(std::time::Duration::from_secs(20));
    let outcome = loop {
        tokio::select! {
            outcome=&mut outcome=>break outcome,
            _=renewal.tick()=>{
                let renewed=sqlx::query("UPDATE social_memory_jobs SET lease_expires_at=$3 WHERE id=$1 AND claim_token=$2")
                    .bind(claim.id).bind(claim.token).bind(Utc::now()+Duration::seconds(60)).execute(pool).await?;
                if renewed.rows_affected()!=1 {return Err(ApiError::conflict("Memory sync claim expired"))}
            }
        }
    };
    let next_phase = if outcome.is_ok() {
        "poll"
    } else if claim.phase == "retry" {
        "retry_sent"
    } else {
        claim.phase.as_str()
    };
    let (status, error) = match outcome {
        Ok("failed") => (
            "failed",
            Some("Hindsight memory operation failed".to_string()),
        ),
        Ok(status) => (status, None),
        Err(error) => {
            // Poll failures retain their operation so recovery never regenerates the content.
            let status = if claim.status == "processing" {
                "processing"
            } else {
                "failed"
            };
            (status, Some(error.public_detail()))
        }
    };
    let operation = (status != "disabled").then_some(claim.operation_id);
    let mut tx = pool.begin().await?;
    let saved=sqlx::query("UPDATE social_memory_jobs SET status=$3,error_message=$4,claim_token=NULL,lease_expires_at=NULL,available_at=$5,updated_at=$6,phase=$7 WHERE id=$1 AND claim_token=$2")
        .bind(claim.id).bind(claim.token).bind(status).bind(&error).bind(now+Duration::seconds(5)).bind(now).bind(next_phase).execute(tx.as_mut()).await?;
    if saved.rows_affected() != 1 {
        return Err(ApiError::conflict("Memory sync claim expired"));
    }
    update_content(
        &mut tx,
        claim.id,
        claim.diary,
        status,
        operation,
        error.as_deref(),
    )
    .await?;
    tx.commit().await?;
    Ok(())
}

/// Return false only for content created before durable memory jobs existed.
pub async fn retry(
    pool: &PgPool,
    user_id: Uuid,
    id: Uuid,
    now: DateTime<Utc>,
) -> Result<bool, ApiError> {
    let mut tx = pool.begin().await?;
    let row=sqlx::query("SELECT j.*,c.memory_enabled FROM social_memory_jobs j JOIN ai_characters c ON c.id=j.character_id AND c.user_id=j.user_id WHERE j.id=$1 AND j.user_id=$2 FOR UPDATE OF j")
        .bind(id).bind(user_id).fetch_optional(tx.as_mut()).await?;
    let Some(row) = row else { return Ok(false) };
    if !row.get::<bool, _>("memory_enabled") {
        return Err(ApiError::conflict("Memory is disabled for this character"));
    }
    let status: String = row.get("status");
    if status == "pending" || status == "processing" {
        return Ok(true);
    }
    if status == "completed" {
        return Err(ApiError::conflict("Memory is already synchronized"));
    }
    let phase: String = row.get("phase");
    let phase = if phase == "retain" || status == "disabled" {
        "retain"
    } else {
        "retry"
    };
    sqlx::query("UPDATE social_memory_jobs SET status='pending',phase=$2,error_message=NULL,available_at=$3,updated_at=$3,claim_token=NULL,lease_expires_at=NULL WHERE id=$1")
        .bind(id).bind(phase).bind(now).execute(tx.as_mut()).await?;
    update_content(
        &mut tx,
        id,
        row.get::<Option<Uuid>, _>("diary_entry_id").is_some(),
        "pending",
        Some(row.get("operation_id")),
        None,
    )
    .await?;
    tx.commit().await?;
    Ok(true)
}
