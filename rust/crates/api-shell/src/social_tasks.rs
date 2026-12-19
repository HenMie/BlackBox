//! Durable social task submission and execution ownership. Model/queue adapters
//! are injected by the caller; no remote work runs inside these transactions.
use async_trait::async_trait;
use axum::http::StatusCode;
use chrono::{DateTime, Duration, NaiveDate, Utc};
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};
use sqlx::{PgPool, Postgres, Row, Transaction};
use uuid::Uuid;

use crate::public_api::cursor::{self, TimestampCursor};
use crate::public_api::{error::ApiError, idempotency::request_hash};

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize, utoipa::ToSchema)]
#[serde(rename_all = "snake_case")]
pub enum SocialTaskKind {
    Diary,
    Moment,
    MomentReply,
}

impl SocialTaskKind {
    pub fn as_str(self) -> &'static str {
        match self {
            Self::Diary => "diary",
            Self::Moment => "moment",
            Self::MomentReply => "moment_reply",
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize, utoipa::ToSchema)]
#[serde(rename_all = "snake_case")]
pub enum SocialTaskStatus {
    Queued,
    Running,
    Completed,
    Failed,
    Skipped,
    Uncertain,
}

#[derive(Debug, Clone, Serialize, Deserialize, utoipa::ToSchema)]
pub struct SocialGenerationTask {
    pub id: Uuid,
    pub kind: SocialTaskKind,
    pub character_id: Uuid,
    pub status: SocialTaskStatus,
    pub target_date: Option<NaiveDate>,
    pub source_interaction_id: Option<Uuid>,
    pub result_id: Option<Uuid>,
    pub attempt: i32,
    pub error_code: Option<String>,
    pub error_message: Option<String>,
    pub retryable: bool,
    pub created_at: DateTime<Utc>,
    pub updated_at: DateTime<Utc>,
}

#[derive(Debug, Clone, Serialize)]
pub struct SubmitSocialTask {
    pub user_id: Uuid,
    pub character_id: Uuid,
    pub kind: SocialTaskKind,
    pub business_key: String,
    pub target_date: Option<NaiveDate>,
    pub source_interaction_id: Option<Uuid>,
    pub input: Value,
}

#[derive(Debug, Clone, Serialize, Deserialize, utoipa::ToSchema)]
pub struct SocialTaskPage {
    pub items: Vec<SocialGenerationTask>,
    pub next_cursor: Option<String>,
    pub has_more: bool,
}

pub async fn list_tasks(
    pool: &PgPool,
    user_id: Uuid,
    character_id: Option<Uuid>,
    kind: Option<SocialTaskKind>,
    after: Option<TimestampCursor>,
    limit: u32,
) -> Result<SocialTaskPage, ApiError> {
    if let Some(character_id) = character_id {
        let owned: bool = sqlx::query_scalar(
            "SELECT EXISTS(SELECT 1 FROM ai_characters WHERE id = $1 AND user_id = $2)",
        )
        .bind(character_id)
        .bind(user_id)
        .fetch_one(pool)
        .await?;
        if !owned {
            return Err(ApiError::not_found("Character not found"));
        }
    }
    let mut rows = sqlx::query(&format!(
        "{SELECT_TASK} WHERE j.user_id = $1
        AND ($2::uuid IS NULL OR t.character_id = $2)
        AND ($3::text IS NULL OR t.kind = $3)
        AND ($4::timestamptz IS NULL OR (j.created_at,j.id) < ($4,$5))
        ORDER BY j.created_at DESC, j.id DESC LIMIT $6"
    ))
    .bind(user_id)
    .bind(character_id)
    .bind(kind.map(SocialTaskKind::as_str))
    .bind(after.as_ref().map(|cursor| cursor.timestamp))
    .bind(after.map(|cursor| cursor.id))
    .bind(i64::from(limit) + 1)
    .fetch_all(pool)
    .await?;
    let has_more = rows.len() > limit as usize;
    if has_more {
        rows.pop();
    }
    let items = rows
        .into_iter()
        .map(task_from_row)
        .collect::<Result<Vec<_>, _>>()?;
    let next_cursor = if has_more {
        items
            .last()
            .map(|task| {
                cursor::encode(&TimestampCursor {
                    timestamp: task.created_at,
                    id: task.id,
                })
            })
            .transpose()?
    } else {
        None
    };
    Ok(SocialTaskPage {
        items,
        next_cursor,
        has_more,
    })
}

impl SubmitSocialTask {
    fn validate(&self) -> Result<(), ApiError> {
        if self.business_key.is_empty()
            || (self.kind == SocialTaskKind::Diary) != self.target_date.is_some()
            || (self.kind == SocialTaskKind::MomentReply) != self.source_interaction_id.is_some()
        {
            return Err(ApiError::unprocessable("Invalid social task identity"));
        }
        Ok(())
    }
}

const SELECT_TASK: &str = "SELECT j.id, t.kind, t.character_id, j.status, t.target_date,
    t.source_interaction_id, t.result_id, j.attempts, t.error_code, j.error_message,
    t.retryable, j.created_at, j.updated_at
    FROM async_jobs j JOIN social_generation_tasks t ON t.job_id = j.id AND t.user_id = j.user_id";

fn task_from_row(row: sqlx::postgres::PgRow) -> Result<SocialGenerationTask, ApiError> {
    let kind: String = row.try_get("kind")?;
    let status: String = row.try_get("status")?;
    Ok(SocialGenerationTask {
        id: row.try_get("id")?,
        kind: serde_json::from_value(json!(kind))
            .map_err(|_| ApiError::internal("Invalid stored social task kind"))?,
        character_id: row.try_get("character_id")?,
        status: serde_json::from_value(json!(status))
            .map_err(|_| ApiError::internal("Invalid stored social task status"))?,
        target_date: row.try_get("target_date")?,
        source_interaction_id: row.try_get("source_interaction_id")?,
        result_id: row.try_get("result_id")?,
        attempt: row.try_get("attempts")?,
        error_code: row.try_get("error_code")?,
        error_message: row.try_get("error_message")?,
        retryable: row.try_get("retryable")?,
        created_at: row.try_get("created_at")?,
        updated_at: row.try_get("updated_at")?,
    })
}

pub async fn get_task(
    pool: &PgPool,
    user_id: Uuid,
    id: Uuid,
) -> Result<SocialGenerationTask, ApiError> {
    let row = sqlx::query(&format!("{SELECT_TASK} WHERE j.id = $1 AND j.user_id = $2"))
        .bind(id)
        .bind(user_id)
        .fetch_optional(pool)
        .await?
        .ok_or_else(|| ApiError::not_found("Task not found"))?;
    task_from_row(row)
}

async fn get_task_in_transaction(
    tx: &mut Transaction<'_, Postgres>,
    user_id: Uuid,
    id: Uuid,
) -> Result<SocialGenerationTask, ApiError> {
    let row = sqlx::query(&format!("{SELECT_TASK} WHERE j.id = $1 AND j.user_id = $2"))
        .bind(id)
        .bind(user_id)
        .fetch_optional(tx.as_mut())
        .await?
        .ok_or_else(|| ApiError::not_found("Task not found"))?;
    task_from_row(row)
}

pub async fn lock_social_submit(
    tx: &mut Transaction<'_, Postgres>,
    user_id: Uuid,
    kind: SocialTaskKind,
) -> Result<(), ApiError> {
    sqlx::query("SELECT pg_advisory_xact_lock(hashtextextended($1, 0))")
        .bind(format!("social-submit:{user_id}:{}", kind.as_str()))
        .execute(tx.as_mut())
        .await?;
    Ok(())
}

/// Accepts an existing transaction so a comment and its reply task can commit
/// together. The request map never expires while its task still exists.
pub async fn submit_task(
    tx: &mut Transaction<'_, Postgres>,
    request: &SubmitSocialTask,
    key: &str,
    now: DateTime<Utc>,
) -> Result<SocialGenerationTask, ApiError> {
    request.validate()?;
    if key.is_empty() || key.len() > 255 || key != key.trim() {
        return Err(ApiError::bad_request("Invalid Idempotency-Key"));
    }
    let hash = request_hash(request)?;
    // Serialize requests for this account and kind before resolving two unique
    // identities (request key and business key), avoiding cross-key deadlocks.
    lock_social_submit(tx, request.user_id, request.kind).await?;
    let previous = sqlx::query("SELECT request_hash, job_id FROM social_generation_requests WHERE user_id = $1 AND kind = $2 AND idempotency_key = $3")
        .bind(request.user_id).bind(request.kind.as_str()).bind(key)
        .fetch_optional(tx.as_mut()).await?;
    if let Some(previous) = previous {
        if previous.get::<String, _>("request_hash") != hash {
            return Err(ApiError::with_code(
                StatusCode::CONFLICT,
                "idempotency_conflict",
                "The request key was already used with different parameters",
            ));
        }
        return get_task_in_transaction(tx, request.user_id, previous.get("job_id")).await;
    }
    let owned: bool = sqlx::query_scalar(
        "SELECT EXISTS(SELECT 1 FROM ai_characters WHERE id = $1 AND user_id = $2)",
    )
    .bind(request.character_id)
    .bind(request.user_id)
    .fetch_one(tx.as_mut())
    .await?;
    if !owned {
        return Err(ApiError::not_found("Character not found"));
    }
    if let Some(comment_id) = request.source_interaction_id {
        let owned_comment: bool = sqlx::query_scalar("SELECT EXISTS(SELECT 1 FROM ai_moment_interactions i JOIN ai_moments m ON m.id = i.moment_id WHERE i.id = $1 AND i.user_id = $2 AND m.user_id = $2 AND m.character_id = $3 AND i.actor_type = 'user' AND i.interaction_type = 'comment')")
            .bind(comment_id).bind(request.user_id).bind(request.character_id).fetch_one(tx.as_mut()).await?;
        if !owned_comment {
            return Err(ApiError::not_found("Source comment not found"));
        }
    }
    let existing: Option<Uuid> = sqlx::query_scalar("SELECT job_id FROM social_generation_tasks WHERE user_id = $1 AND kind = $2 AND business_key = $3")
        .bind(request.user_id).bind(request.kind.as_str()).bind(&request.business_key)
        .fetch_optional(tx.as_mut()).await?;
    let id = if let Some(id) = existing {
        let same_owner: bool = sqlx::query_scalar("SELECT character_id = $2 AND target_date IS NOT DISTINCT FROM $3 AND source_interaction_id IS NOT DISTINCT FROM $4 FROM social_generation_tasks WHERE job_id = $1")
            .bind(id).bind(request.character_id).bind(request.target_date).bind(request.source_interaction_id).fetch_one(tx.as_mut()).await?;
        if !same_owner {
            return Err(ApiError::conflict(
                "Task business key belongs to a different resource",
            ));
        }
        id
    } else {
        let id = Uuid::new_v4();
        // max_attempts belongs to legacy backup workers; social retry policy is
        // explicit and state-based, never driven by this unused column.
        sqlx::query("INSERT INTO async_jobs(id,user_id,job_type,status,payload,attempts,max_attempts,created_at,updated_at,social_character_id) VALUES($1,$2,$3,'queued',$4,0,0,$5,$5,$6)")
            .bind(id).bind(request.user_id).bind(format!("social_{}", request.kind.as_str()))
            .bind(&request.input).bind(now).bind(request.character_id).execute(tx.as_mut()).await?;
        sqlx::query("INSERT INTO social_generation_tasks(job_id,user_id,character_id,kind,business_key,target_date,source_interaction_id,input_snapshot)
            VALUES($1,$2,$3,$4,$5,$6,$7,jsonb_build_object('request',$8::jsonb,'captured_at',$9::timestamptz,'timezone',(SELECT timezone FROM users WHERE id=$2)))")
            .bind(id).bind(request.user_id).bind(request.character_id).bind(request.kind.as_str())
            .bind(&request.business_key).bind(request.target_date).bind(request.source_interaction_id)
            .bind(&request.input).bind(now).execute(tx.as_mut()).await?;
        sqlx::query("INSERT INTO social_generation_outbox(job_id,available_at) VALUES($1,$2)")
            .bind(id)
            .bind(now)
            .execute(tx.as_mut())
            .await?;
        id
    };
    sqlx::query("INSERT INTO social_generation_requests(user_id,kind,idempotency_key,request_hash,job_id) VALUES($1,$2,$3,$4,$5)")
        .bind(request.user_id).bind(request.kind.as_str()).bind(key).bind(hash).bind(id)
        .execute(tx.as_mut()).await?;
    get_task_in_transaction(tx, request.user_id, id).await
}

#[derive(Debug, Clone)]
pub struct TaskClaim {
    pub task: SocialGenerationTask,
    pub user_id: Uuid,
    pub token: Uuid,
    pub input: Value,
}

pub async fn claim_task(
    pool: &PgPool,
    id: Uuid,
    now: DateTime<Utc>,
    lease: Duration,
) -> Result<Option<TaskClaim>, ApiError> {
    if lease <= Duration::zero() {
        return Err(ApiError::internal("Task lease must be positive"));
    }
    let mut tx = pool.begin().await?;
    let row = sqlx::query("SELECT j.user_id, j.status, t.input_snapshot FROM async_jobs j JOIN social_generation_tasks t ON t.job_id = j.id AND t.user_id = j.user_id WHERE j.id = $1 FOR UPDATE OF j, t")
        .bind(id).fetch_optional(tx.as_mut()).await?;
    let Some(row) = row else {
        return Ok(None);
    };
    if row.get::<String, _>("status") != "queued" {
        return Ok(None);
    }
    let token = Uuid::new_v4();
    let user_id = row.get("user_id");
    sqlx::query("UPDATE async_jobs SET status = 'running', attempts = attempts + 1, updated_at = $2, error_message = NULL WHERE id = $1")
        .bind(id).bind(now).execute(tx.as_mut()).await?;
    sqlx::query("UPDATE social_generation_tasks SET claim_token = $2, lease_expires_at = $3, phase = 'preparing', error_code = NULL, retryable = FALSE WHERE job_id = $1")
        .bind(id).bind(token).bind(now + lease).execute(tx.as_mut()).await?;
    sqlx::query("DELETE FROM social_generation_outbox WHERE job_id = $1")
        .bind(id)
        .execute(tx.as_mut())
        .await?;
    let task = get_task_in_transaction(&mut tx, user_id, id).await?;
    sqlx::query("INSERT INTO social_generation_attempts(job_id,attempt,claim_token,started_at) VALUES($1,$2,$3,$4)")
        .bind(id).bind(task.attempt).bind(token).bind(now).execute(tx.as_mut()).await?;
    tx.commit().await?;
    Ok(Some(TaskClaim {
        task,
        user_id,
        token,
        input: row.get("input_snapshot"),
    }))
}

pub async fn mark_provider_started(
    pool: &PgPool,
    claim: &TaskClaim,
    now: DateTime<Utc>,
) -> Result<(), ApiError> {
    let changed = sqlx::query("UPDATE social_generation_tasks SET phase = 'provider_started' WHERE job_id = $1 AND claim_token = $2 AND lease_expires_at > $3 AND phase = 'preparing'")
        .bind(claim.task.id).bind(claim.token).bind(now).execute(pool).await?.rows_affected();
    if changed != 1 {
        return Err(claim_lost());
    }
    Ok(())
}

fn claim_lost() -> ApiError {
    ApiError::with_code(
        StatusCode::CONFLICT,
        "task_claim_lost",
        "Task execution ownership changed",
    )
}

pub async fn renew_claim(
    pool: &PgPool,
    claim: &TaskClaim,
    now: DateTime<Utc>,
    lease: Duration,
) -> Result<(), ApiError> {
    if lease <= Duration::zero() {
        return Err(ApiError::internal("Task lease must be positive"));
    }
    let changed = sqlx::query("UPDATE social_generation_tasks SET lease_expires_at = $4 WHERE job_id = $1 AND claim_token = $2 AND lease_expires_at > $3")
        .bind(claim.task.id).bind(claim.token).bind(now).bind(now + lease).execute(pool).await?.rows_affected();
    if changed != 1 {
        return Err(claim_lost());
    }
    Ok(())
}

pub async fn retry_task(
    pool: &PgPool,
    user_id: Uuid,
    id: Uuid,
    now: DateTime<Utc>,
) -> Result<SocialGenerationTask, ApiError> {
    let mut tx = pool.begin().await?;
    let row = sqlx::query("SELECT j.status, t.retryable FROM async_jobs j JOIN social_generation_tasks t ON t.job_id = j.id AND t.user_id = j.user_id WHERE j.id = $1 AND j.user_id = $2 FOR UPDATE OF j, t")
        .bind(id).bind(user_id).fetch_optional(tx.as_mut()).await?
        .ok_or_else(|| ApiError::not_found("Task not found"))?;
    let status: String = row.get("status");
    if status == "queued" || status == "running" {
        return get_task_in_transaction(&mut tx, user_id, id).await;
    }
    if status != "failed" || !row.get::<bool, _>("retryable") {
        return Err(ApiError::with_code(
            StatusCode::CONFLICT,
            "task_not_retryable",
            "This task cannot be retried automatically",
        ));
    }
    sqlx::query("UPDATE async_jobs SET status = 'queued', updated_at = $2, error_message = NULL WHERE id = $1")
        .bind(id).bind(now).execute(tx.as_mut()).await?;
    sqlx::query("UPDATE social_generation_tasks SET phase = 'preparing', error_code = NULL, retryable = FALSE WHERE job_id = $1")
        .bind(id).execute(tx.as_mut()).await?;
    sqlx::query("INSERT INTO social_generation_outbox(job_id,available_at) VALUES($1,$2) ON CONFLICT(job_id) DO UPDATE SET available_at = EXCLUDED.available_at")
        .bind(id).bind(now).execute(tx.as_mut()).await?;
    let task = get_task_in_transaction(&mut tx, user_id, id).await?;
    tx.commit().await?;
    Ok(task)
}

#[derive(Debug, Clone)]
pub enum TaskCompletion {
    Completed {
        result_id: Uuid,
    },
    Failed {
        code: &'static str,
        message: String,
        retryable: bool,
    },
    Skipped {
        code: &'static str,
        message: String,
    },
    Uncertain {
        code: &'static str,
        message: String,
    },
}

/// Call inside the same transaction that persists the content and token usage.
/// A stale worker cannot commit after recovery has fenced its claim token.
pub async fn finish_task(
    tx: &mut Transaction<'_, Postgres>,
    claim: &TaskClaim,
    outcome: &TaskCompletion,
    now: DateTime<Utc>,
) -> Result<(), ApiError> {
    let (status, result_id, code, message, retryable) = match outcome {
        TaskCompletion::Completed { result_id } => {
            ("completed", Some(*result_id), None, None, false)
        }
        TaskCompletion::Failed {
            code,
            message,
            retryable,
        } => (
            "failed",
            None,
            Some(*code),
            Some(message.as_str()),
            *retryable,
        ),
        TaskCompletion::Skipped { code, message } => {
            ("skipped", None, Some(*code), Some(message.as_str()), false)
        }
        TaskCompletion::Uncertain { code, message } => (
            "uncertain",
            None,
            Some(*code),
            Some(message.as_str()),
            false,
        ),
    };
    // Always lock the task index before its sidecar, matching claim/recovery.
    let running: Option<String> =
        sqlx::query_scalar("SELECT status FROM async_jobs WHERE id = $1 FOR UPDATE")
            .bind(claim.task.id)
            .fetch_optional(tx.as_mut())
            .await?;
    if running.as_deref() != Some("running") {
        return Err(claim_lost());
    }
    let changed = sqlx::query("UPDATE social_generation_tasks SET result_id = $3, error_code = $4, retryable = $5, phase = CASE WHEN $3::uuid IS NOT NULL THEN 'result_saved' ELSE phase END, claim_token = NULL, lease_expires_at = NULL WHERE job_id = $1 AND claim_token = $2 AND lease_expires_at > $6")
        .bind(claim.task.id).bind(claim.token).bind(result_id).bind(code).bind(retryable).bind(now)
        .execute(tx.as_mut()).await?.rows_affected();
    if changed != 1 {
        return Err(claim_lost());
    }
    sqlx::query("UPDATE async_jobs SET status = $2, result = $3, error_message = $4, updated_at = $5 WHERE id = $1")
        .bind(claim.task.id).bind(status).bind(result_id.map(|id| json!({"result_id":id}))).bind(message).bind(now)
        .execute(tx.as_mut()).await?;
    sqlx::query("UPDATE social_generation_attempts SET outcome = $3, error_code = $4, finished_at = $5 WHERE job_id = $1 AND claim_token = $2")
        .bind(claim.task.id).bind(claim.token).bind(status).bind(code).bind(now).execute(tx.as_mut()).await?;
    Ok(())
}

pub async fn recover_expired_claims(pool: &PgPool, now: DateTime<Utc>) -> Result<usize, ApiError> {
    let mut tx = pool.begin().await?;
    let rows = sqlx::query("SELECT j.id, t.phase, t.claim_token FROM async_jobs j JOIN social_generation_tasks t ON t.job_id = j.id WHERE j.status = 'running' AND t.lease_expires_at <= $1 ORDER BY j.id FOR UPDATE OF j, t SKIP LOCKED")
        .bind(now).fetch_all(tx.as_mut()).await?;
    for row in &rows {
        let id: Uuid = row.get("id");
        let token: Uuid = row.get("claim_token");
        let phase: String = row.get("phase");
        let (status, code, message, attempt_outcome) = match phase.as_str() {
            "preparing" => (
                "queued",
                "worker_interrupted",
                "Worker stopped before the provider request",
                "interrupted",
            ),
            "provider_started" => (
                "uncertain",
                "provider_result_unknown",
                "The provider request may have completed; its result needs reconciliation",
                "uncertain",
            ),
            _ => {
                return Err(ApiError::internal(
                    "Invalid phase on an unfinished social task",
                ));
            }
        };
        sqlx::query(
            "UPDATE async_jobs SET status = $2, error_message = $3, updated_at = $4 WHERE id = $1",
        )
        .bind(id)
        .bind(status)
        .bind(message)
        .bind(now)
        .execute(tx.as_mut())
        .await?;
        sqlx::query("UPDATE social_generation_tasks SET claim_token = NULL, lease_expires_at = NULL, error_code = $2, retryable = FALSE WHERE job_id = $1")
            .bind(id).bind(code).execute(tx.as_mut()).await?;
        sqlx::query("UPDATE social_generation_attempts SET outcome = $3, error_code = $4, finished_at = $5 WHERE job_id = $1 AND claim_token = $2")
            .bind(id).bind(token).bind(attempt_outcome).bind(code).bind(now).execute(tx.as_mut()).await?;
        if status == "queued" {
            sqlx::query("INSERT INTO social_generation_outbox(job_id,available_at) VALUES($1,$2) ON CONFLICT(job_id) DO UPDATE SET available_at = EXCLUDED.available_at")
                .bind(id).bind(now).execute(tx.as_mut()).await?;
        }
    }
    tx.commit().await?;
    Ok(rows.len())
}

#[derive(Debug, thiserror::Error)]
#[error("Queue publication failed")]
pub struct QueuePublishError;

#[async_trait]
pub trait SocialTaskQueue: Send + Sync {
    async fn publish(&self, task_id: Uuid, kind: SocialTaskKind) -> Result<(), QueuePublishError>;
}

#[derive(Debug, Default, PartialEq, Eq)]
pub struct DispatchReport {
    pub published: usize,
    pub failed: usize,
}

/// A short database reservation precedes network I/O. Failure or interruption
/// leaves the record due for re-dispatch; only a worker claim removes it.
pub async fn dispatch_outbox(
    pool: &PgPool,
    queue: &dyn SocialTaskQueue,
    now: DateTime<Utc>,
    redispatch_after: Duration,
) -> Result<DispatchReport, ApiError> {
    if redispatch_after <= Duration::zero() {
        return Err(ApiError::internal(
            "Outbox dispatch interval must be positive",
        ));
    }
    let due = sqlx::query(
        "WITH due AS (
        SELECT o.job_id FROM social_generation_outbox o
        JOIN async_jobs j ON j.id = o.job_id
        WHERE o.available_at <= $1 AND j.status = 'queued'
        ORDER BY o.available_at, o.job_id FOR UPDATE OF o SKIP LOCKED
    ) UPDATE social_generation_outbox o SET available_at = $2,
        delivery_attempts = o.delivery_attempts + 1
        FROM due, social_generation_tasks t
        WHERE o.job_id = due.job_id AND t.job_id = o.job_id
        RETURNING o.job_id, o.delivery_attempts, t.kind",
    )
    .bind(now)
    .bind(now + redispatch_after)
    .fetch_all(pool)
    .await?;
    let mut report = DispatchReport::default();
    for row in due {
        let id: Uuid = row.try_get("job_id")?;
        let version: i32 = row.try_get("delivery_attempts")?;
        let raw_kind: String = row.try_get("kind")?;
        let kind = serde_json::from_value(json!(raw_kind))
            .map_err(|_| ApiError::internal("Invalid stored social task kind"))?;
        let error = match queue.publish(id, kind).await {
            Ok(()) => {
                report.published += 1;
                None
            }
            Err(_) => {
                report.failed += 1;
                Some("queue_unavailable")
            }
        };
        sqlx::query(
            "UPDATE social_generation_outbox SET last_error = $3,
            last_published_at = CASE WHEN $3::text IS NULL THEN $4 ELSE last_published_at END
            WHERE job_id = $1 AND delivery_attempts = $2",
        )
        .bind(id)
        .bind(version)
        .bind(error)
        .bind(now)
        .execute(pool)
        .await?;
    }
    Ok(report)
}

#[cfg(test)]
mod tests;
