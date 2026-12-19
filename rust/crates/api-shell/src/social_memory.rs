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

const MAX_RECONCILE_PER_READ: usize = 4;
const READ_RECONCILE_BUDGET: std::time::Duration = std::time::Duration::from_secs(3);
const WORKER_POST_TASK_FLUSH_BUDGET: std::time::Duration = std::time::Duration::from_secs(5);
const ACTIVE_RETAIN_WAIT_STEP: std::time::Duration = std::time::Duration::from_millis(50);
const ACTIVE_RETAIN_MAX_WAIT_STEPS: usize = 10;

fn memory_claim_from_row(row: sqlx::postgres::PgRow, token: Uuid) -> MemoryClaim {
    MemoryClaim {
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
    }
}

async fn claim(pool: &PgPool, now: DateTime<Utc>) -> Result<Option<MemoryClaim>, ApiError> {
    let token = Uuid::new_v4();
    let row=sqlx::query("UPDATE social_memory_jobs SET claim_token=$2,lease_expires_at=$3,updated_at=$1 WHERE id=(SELECT id FROM social_memory_jobs WHERE status IN ('pending','processing') AND available_at <= $1 AND (lease_expires_at IS NULL OR lease_expires_at <= $1) ORDER BY available_at,id FOR UPDATE SKIP LOCKED LIMIT 1) RETURNING *")
        .bind(now).bind(token).bind(now+Duration::seconds(60)).fetch_optional(pool).await?;
    Ok(row.map(|row| memory_claim_from_row(row, token)))
}

async fn claim_diary_for_character(
    pool: &PgPool,
    user_id: Uuid,
    character_id: Uuid,
    seen: &[Uuid],
    now: DateTime<Utc>,
) -> Result<Option<MemoryClaim>, ApiError> {
    let token = Uuid::new_v4();
    let row = sqlx::query(
        "UPDATE social_memory_jobs SET claim_token=$2,lease_expires_at=$3,updated_at=$1 \
         WHERE id=(SELECT id FROM social_memory_jobs \
         WHERE user_id=$4 AND character_id=$5 AND diary_entry_id IS NOT NULL \
           AND ((status = 'pending' AND available_at <= $1) \
                OR (status = 'processing' AND (error_message IS NULL OR available_at <= $1))) \
           AND (lease_expires_at IS NULL OR lease_expires_at <= $1) \
           AND NOT (id = ANY($6)) \
         ORDER BY available_at,id FOR UPDATE SKIP LOCKED LIMIT 1) RETURNING *",
    )
    .bind(now)
    .bind(token)
    .bind(now + Duration::seconds(60))
    .bind(user_id)
    .bind(character_id)
    .bind(seen)
    .fetch_optional(pool)
    .await?;
    Ok(row.map(|row| memory_claim_from_row(row, token)))
}

async fn claim_by_id(
    pool: &PgPool,
    user_id: Uuid,
    id: Uuid,
    now: DateTime<Utc>,
) -> Result<Option<MemoryClaim>, ApiError> {
    let token = Uuid::new_v4();
    let row = sqlx::query(
        "UPDATE social_memory_jobs SET claim_token=$2,lease_expires_at=$3,updated_at=$1 \
         WHERE id=$4 AND user_id=$5 \
           AND status IN ('pending','processing') \
           AND available_at <= $1 \
           AND (lease_expires_at IS NULL OR lease_expires_at <= $1) \
         RETURNING *",
    )
    .bind(now)
    .bind(token)
    .bind(now + Duration::seconds(60))
    .bind(id)
    .bind(user_id)
    .fetch_optional(pool)
    .await?;
    Ok(row.map(|row| memory_claim_from_row(row, token)))
}

async fn has_active_pending_diary_retain(
    pool: &PgPool,
    user_id: Uuid,
    character_id: Uuid,
    now: DateTime<Utc>,
) -> Result<bool, ApiError> {
    let active: bool = sqlx::query_scalar(
        "SELECT EXISTS(SELECT 1 FROM social_memory_jobs \
         WHERE user_id=$1 AND character_id=$2 AND diary_entry_id IS NOT NULL \
           AND status='pending' AND lease_expires_at > $3)",
    )
    .bind(user_id)
    .bind(character_id)
    .bind(now)
    .fetch_one(pool)
    .await?;
    Ok(active)
}

async fn release_claim_for_retry(
    pool: &PgPool,
    claim: &MemoryClaim,
    now: DateTime<Utc>,
    processing_error: Option<&str>,
) -> Result<(), ApiError> {
    let error = (claim.status == "processing")
        .then_some(processing_error)
        .flatten();
    sqlx::query(
        "UPDATE social_memory_jobs SET claim_token=NULL,lease_expires_at=NULL,\
         available_at=$3,updated_at=$4,error_message=COALESCE($5,error_message) \
         WHERE id=$1 AND claim_token=$2",
    )
    .bind(claim.id)
    .bind(claim.token)
    .bind(now + Duration::seconds(5))
    .bind(now)
    .bind(error)
    .execute(pool)
    .await?;
    Ok(())
}

enum ExecuteOutcome {
    Status(&'static str),
    HindsightError(HindsightError),
    ClaimExpired,
    DatabaseError(ApiError),
}

async fn execute(pool: &PgPool, port: &dyn HindsightPort, claim: &MemoryClaim) -> ExecuteOutcome {
    let bank = memory_bank_id(claim.user_id, claim.character_id);
    if claim.phase == "retain" {
        if let Err(error) = port
            .bank_request(
                Method::PUT,
                &bank,
                &[],
                &[],
                Some(json!({"name":claim.bank_name})),
            )
            .await
        {
            return ExecuteOutcome::HindsightError(error);
        }
        let response = match port
            .bank_request(
                Method::POST,
                &bank,
                &["memories"],
                &[],
                Some(claim.request.clone()),
            )
            .await
        {
            Ok(response) => response,
            Err(error) => return ExecuteOutcome::HindsightError(error),
        };
        let operation = response
            .get("operation_id")
            .and_then(Value::as_str)
            .and_then(|id| Uuid::parse_str(id).ok());
        if operation != Some(claim.operation_id)
            || response.get("success").and_then(Value::as_bool) != Some(true)
            || response.get("async").and_then(Value::as_bool) != Some(true)
        {
            return ExecuteOutcome::HindsightError(HindsightError::InvalidResponse(
                "Retain acknowledgement does not match the requested operation".into(),
            ));
        }
        return ExecuteOutcome::Status("processing");
    }
    let response = match port
        .bank_request(
            Method::GET,
            &bank,
            &["operations", &claim.operation_id.to_string()],
            &[],
            None,
        )
        .await
    {
        Ok(response) => response,
        Err(error) => return ExecuteOutcome::HindsightError(error),
    };
    match response.get("status").and_then(Value::as_str) {
        Some("completed") => ExecuteOutcome::Status("completed"),
        Some("pending" | "processing" | "running") => ExecuteOutcome::Status("processing"),
        Some("failed" | "cancelled") if claim.phase == "retry" => {
            // Only mark `retry_sent` right before issuing the non-idempotent
            // POST retry, never before the read-only status GET above.
            let started = match sqlx::query(
                "UPDATE social_memory_jobs SET phase='retry_sent' WHERE id=$1 AND claim_token=$2",
            )
            .bind(claim.id)
            .bind(claim.token)
            .execute(pool)
            .await
            {
                Ok(result) => result,
                Err(error) => return ExecuteOutcome::DatabaseError(error.into()),
            };
            if started.rows_affected() != 1 {
                return ExecuteOutcome::ClaimExpired;
            }
            let response = match port
                .bank_request(
                    Method::POST,
                    &bank,
                    &["operations", &claim.operation_id.to_string(), "retry"],
                    &[],
                    None,
                )
                .await
            {
                Ok(response) => response,
                Err(error) => return ExecuteOutcome::HindsightError(error),
            };
            if response.get("success").and_then(Value::as_bool) != Some(true)
                || response
                    .get("operation_id")
                    .and_then(Value::as_str)
                    .and_then(|id| Uuid::parse_str(id).ok())
                    != Some(claim.operation_id)
            {
                return ExecuteOutcome::HindsightError(HindsightError::InvalidResponse(
                    "Memory retry acknowledgement is invalid".into(),
                ));
            }
            ExecuteOutcome::Status("processing")
        }
        Some("failed" | "cancelled") => ExecuteOutcome::Status("failed"),
        _ => ExecuteOutcome::HindsightError(HindsightError::InvalidResponse(
            "Unrecognized memory operation status".into(),
        )),
    }
}

struct RunClaimOptions {
    fail_pending_on_error: bool,
    timeout: Option<std::time::Duration>,
}

async fn run_claim(
    pool: &PgPool,
    port: &dyn HindsightPort,
    claim: MemoryClaim,
    now: DateTime<Utc>,
    options: RunClaimOptions,
) -> Result<bool, ApiError> {
    let enabled: bool =
        sqlx::query_scalar("SELECT memory_enabled FROM ai_characters WHERE id=$1 AND user_id=$2")
            .bind(claim.character_id)
            .bind(claim.user_id)
            .fetch_one(pool)
            .await?;
    let outcome = async {
        if !enabled && claim.status == "pending" {
            ExecuteOutcome::Status("disabled")
        } else {
            execute(pool, port, &claim).await
        }
    };
    tokio::pin!(outcome);
    let renew_interval = std::time::Duration::from_secs(20);
    let mut renewal =
        tokio::time::interval_at(tokio::time::Instant::now() + renew_interval, renew_interval);
    let deadline_sleep = options.timeout.map(tokio::time::sleep);
    tokio::pin!(deadline_sleep);
    let outcome = loop {
        tokio::select! {
            outcome = &mut outcome => break Some(outcome),
            _ = async {
                if let Some(sleep) = deadline_sleep.as_mut().as_pin_mut() {
                    sleep.await;
                } else {
                    std::future::pending::<()>().await;
                }
            } => break None,
            _ = renewal.tick() => {
                let renewed = sqlx::query(
                    "UPDATE social_memory_jobs SET lease_expires_at=$3 WHERE id=$1 AND claim_token=$2",
                )
                .bind(claim.id)
                .bind(claim.token)
                .bind(Utc::now() + Duration::seconds(60))
                .execute(pool)
                .await?;
                if renewed.rows_affected() != 1 {
                    return Err(ApiError::conflict("Memory sync claim expired"));
                }
            }
        }
    };
    let Some(outcome) = outcome else {
        release_claim_for_retry(
            pool,
            &claim,
            now,
            Some("Timed out checking Hindsight memory operation"),
        )
        .await?;
        return Ok(false);
    };
    let outcome = match outcome {
        ExecuteOutcome::Status(status) => Ok(status),
        ExecuteOutcome::HindsightError(error) => Err(error),
        ExecuteOutcome::ClaimExpired => {
            return Err(ApiError::conflict("Memory sync claim expired"));
        }
        ExecuteOutcome::DatabaseError(error) => return Err(error),
    };
    if outcome.is_err() && !options.fail_pending_on_error && claim.status == "pending" {
        // Keep read-path GET / opportunistic post-task flushes from permanently
        // marking a durable pending job failed on a transient Hindsight outage.
        release_claim_for_retry(pool, &claim, now, None).await?;
        return Ok(false);
    }
    let hindsight_succeeded = outcome.is_ok();
    let next_phase = if hindsight_succeeded {
        "poll"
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
    Ok(hindsight_succeeded)
}

pub async fn run_once(
    pool: &PgPool,
    port: &dyn HindsightPort,
    now: DateTime<Utc>,
) -> Result<(), ApiError> {
    let Some(claim) = claim(pool, now).await? else {
        return Ok(());
    };
    let _ = run_claim(
        pool,
        port,
        claim,
        now,
        RunClaimOptions {
            fail_pending_on_error: true,
            timeout: None,
        },
    )
    .await?;
    Ok(())
}

/// Targeted read-path reconciliation for durable diary `social_memory_jobs`
/// owned by a single character. Bounded by a tight overall deadline so a slow
/// or unavailable Hindsight never stalls `GET /diary`, and never flips pending
/// jobs to `failed` on transient GET errors.
pub async fn reconcile_diary_for_character(
    pool: &PgPool,
    port: &dyn HindsightPort,
    user_id: Uuid,
    character_id: Uuid,
    now: DateTime<Utc>,
) -> Result<(), ApiError> {
    let deadline = tokio::time::Instant::now() + READ_RECONCILE_BUDGET;
    let mut seen = Vec::new();
    for _ in 0..MAX_RECONCILE_PER_READ {
        let remaining = deadline.saturating_duration_since(tokio::time::Instant::now());
        if remaining.is_zero() {
            break;
        }
        let Some(claim) =
            claim_diary_for_character(pool, user_id, character_id, &seen, now).await?
        else {
            break;
        };
        seen.push(claim.id);
        match run_claim(
            pool,
            port,
            claim,
            now,
            RunClaimOptions {
                fail_pending_on_error: false,
                timeout: Some(remaining),
            },
        )
        .await
        {
            Ok(true) => {}
            Ok(false) => break,
            Err(error) if error.status == axum::http::StatusCode::CONFLICT => continue,
            Err(error) => return Err(error),
        }
    }
    // If the background worker just claimed a pending retain and is mid-HTTP
    // call to Hindsight (~tens of ms), wait briefly within the same budget so
    // read-after-write sees the persisted `memory_operation_id` cleanly.
    for _ in 0..ACTIVE_RETAIN_MAX_WAIT_STEPS {
        if tokio::time::Instant::now() >= deadline {
            break;
        }
        if !has_active_pending_diary_retain(pool, user_id, character_id, now).await? {
            break;
        }
        tokio::time::sleep(ACTIVE_RETAIN_WAIT_STEP).await;
    }
    Ok(())
}

/// Targeted bounded reconciliation for a single diary or moment memory job
/// (used by explicit memory-sync retries).
pub async fn reconcile_entry(
    pool: &PgPool,
    port: &dyn HindsightPort,
    user_id: Uuid,
    entry_id: Uuid,
    now: DateTime<Utc>,
) -> Result<(), ApiError> {
    let Some(claim) = claim_by_id(pool, user_id, entry_id, now).await? else {
        return Ok(());
    };
    match run_claim(
        pool,
        port,
        claim,
        now,
        RunClaimOptions {
            fail_pending_on_error: false,
            timeout: Some(READ_RECONCILE_BUDGET),
        },
    )
    .await
    {
        Ok(_) => Ok(()),
        Err(error) if error.status == axum::http::StatusCode::CONFLICT => Ok(()),
        Err(error) => Err(error),
    }
}

/// Targeted post-task flush called by the social worker right after completing
/// a generation task so that task's own memory job submits immediately without
/// blocking behind unrelated backlog or stalling the worker indefinitely.
pub async fn reconcile_for_social_task(
    pool: &PgPool,
    port: &dyn HindsightPort,
    task_id: Uuid,
    now: DateTime<Utc>,
) -> Result<(), ApiError> {
    let target: Option<(Uuid, Uuid)> = sqlx::query_as(
        "SELECT j.id, j.user_id FROM social_memory_jobs j \
         JOIN social_generation_tasks t ON t.result_id = j.id AND t.user_id = j.user_id \
         WHERE t.job_id = $1 LIMIT 1",
    )
    .bind(task_id)
    .fetch_optional(pool)
    .await?;
    let Some((entry_id, user_id)) = target else {
        return Ok(());
    };
    let Some(claim) = claim_by_id(pool, user_id, entry_id, now).await? else {
        return Ok(());
    };
    match run_claim(
        pool,
        port,
        claim,
        now,
        RunClaimOptions {
            fail_pending_on_error: false,
            timeout: Some(WORKER_POST_TASK_FLUSH_BUDGET),
        },
    )
    .await
    {
        Ok(_) => Ok(()),
        Err(error) if error.status == axum::http::StatusCode::CONFLICT => Ok(()),
        Err(error) => Err(error),
    }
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
