use async_trait::async_trait;
use axum::http::StatusCode;
use blackbox_runtime_kernel::TokenUsageLedgerWrite;
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};
use sqlx::{Connection, PgConnection, PgPool, Postgres, Row, Transaction};
use uuid::Uuid;

use super::error::ApiError;

#[derive(Debug, Clone)]
pub(super) struct RunIdentity {
    pub user_id: Uuid,
    pub conversation_id: Uuid,
    pub user_message_id: Uuid,
    pub assistant_message_id: Uuid,
    pub operation: String,
    pub key: String,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub(super) enum RunOutcome {
    Completed,
    Error,
    Interrupted,
    Cancelled,
}

impl RunOutcome {
    fn status(self) -> &'static str {
        match self {
            Self::Completed => "completed",
            Self::Error => "error",
            Self::Interrupted => "interrupted",
            Self::Cancelled => "cancelled",
        }
    }

    pub fn message_status(self) -> &'static str {
        match self {
            Self::Completed => "complete",
            Self::Error => "error",
            Self::Interrupted => "incomplete",
            Self::Cancelled => "cancelled",
        }
    }
}

#[derive(Debug, Clone)]
pub(super) struct RunCompletion {
    pub outcome: RunOutcome,
    pub content: String,
    pub metadata: Value,
    pub usage: Option<TokenUsageLedgerWrite>,
}

pub(super) struct CommittedRun {
    pub frame: String,
    pub outcome: RunOutcome,
}

#[async_trait]
pub(super) trait RunJournalPort: Send {
    async fn append(&mut self, event_id: u64, frame: &str) -> Result<(), ApiError>;
    async fn save_usage(&mut self, usage: &TokenUsageLedgerWrite) -> Result<(), ApiError>;
    async fn save_generated(&mut self, content: &str, metadata: &Value) -> Result<(), ApiError>;
    async fn cancel_requested(&mut self) -> Result<bool, ApiError>;
    /// Appends the terminal frame and commits the message, usage and replay atomically.
    async fn finish(
        &mut self,
        event_id: u64,
        frame: &str,
        completion: &RunCompletion,
    ) -> Result<CommittedRun, ApiError>;
}

pub(super) struct PgRunJournal {
    identity: RunIdentity,
    // Dedicated connection: a session advisory lock must never return to the
    // normal query pool. Dropping this connection releases execution ownership.
    connection: PgConnection,
}

impl PgRunJournal {
    pub async fn acquire(pool: &PgPool, identity: RunIdentity) -> Result<Self, ApiError> {
        let mut connection = PgConnection::connect_with(&pool.connect_options()).await?;
        let lock_name = format!(
            "blackbox:chat-run:{}:{}:{}",
            identity.user_id, identity.operation, identity.key
        );
        let acquired: bool =
            sqlx::query_scalar("SELECT pg_try_advisory_lock(hashtextextended($1, 0))")
                .bind(lock_name)
                .fetch_one(&mut connection)
                .await?;
        if !acquired {
            return Err(ApiError::with_code(
                StatusCode::CONFLICT,
                "run_in_progress",
                "The idempotent request is still in progress",
            ));
        }
        Ok(Self {
            identity,
            connection,
        })
    }

    pub async fn initialize(&mut self, tx: &mut Transaction<'_, Postgres>) -> Result<(), ApiError> {
        let id = &self.identity;
        sqlx::query(
            "INSERT INTO chat_run_records
             (user_id, operation, idempotency_key, conversation_id, user_message_id, assistant_message_id)
             VALUES ($1, $2, $3, $4, $5, $6)",
        )
        .bind(id.user_id).bind(&id.operation).bind(&id.key)
        .bind(id.conversation_id).bind(id.user_message_id).bind(id.assistant_message_id)
        .execute(tx.as_mut()).await?;
        Ok(())
    }

    /// The advisory lock was acquired, so a prior in-progress request has no
    /// live producer. Reconstruct its acknowledged text without invoking a model.
    pub async fn recover_interrupted(&mut self) -> Result<String, ApiError> {
        let id = &self.identity;
        let row = sqlx::query(
            "SELECT metadata, usage, cancel_requested FROM chat_run_records
             WHERE user_id = $1 AND operation = $2 AND idempotency_key = $3",
        )
        .bind(id.user_id)
        .bind(&id.operation)
        .bind(&id.key)
        .fetch_optional(&mut self.connection)
        .await?;
        let Some(row) = row else {
            return Err(ApiError::with_code(
                StatusCode::CONFLICT,
                "run_recovery_unavailable",
                "This run predates durable recovery; inspect its message history before retrying",
            ));
        };
        let frames: Vec<(i64, String)> = sqlx::query_as(
            "SELECT event_id, frame FROM chat_run_events
             WHERE user_id = $1 AND operation = $2 AND idempotency_key = $3 ORDER BY event_id",
        )
        .bind(id.user_id)
        .bind(&id.operation)
        .bind(&id.key)
        .fetch_all(&mut self.connection)
        .await?;
        let mut sequence = frames.last().map_or(0, |row| row.0 as u64);
        let mut content = String::new();
        let mut metadata: Value = row.get("metadata");
        for (_, frame) in &frames {
            let envelope = frame_envelope(frame)?;
            if envelope["type"] == "content_chunk" {
                let delta = envelope
                    .pointer("/data/content")
                    .and_then(Value::as_str)
                    .ok_or_else(|| ApiError::internal("Stored content event is invalid"))?;
                content.push_str(delta);
            }
            if envelope["type"] == "prompt_inspect" {
                metadata["prompt_inspect"] = prompt_inspect_metadata(&envelope["data"]);
            }
            if let Some(kind @ ("memory_recall" | "memory_retain")) = envelope["type"].as_str() {
                metadata[kind] = envelope["data"].clone();
            }
        }
        let usage: Option<Value> = row.get("usage");
        let usage = usage
            .map(serde_json::from_value)
            .transpose()
            .map_err(|_| ApiError::internal("Stored run usage is invalid"))?;
        let cancelled: bool = row.get("cancel_requested");
        let outcome = if cancelled {
            RunOutcome::Cancelled
        } else {
            RunOutcome::Interrupted
        };
        let reason = if cancelled {
            "cancelled"
        } else {
            "interrupted"
        };
        metadata["finish_reason"] = json!(reason);
        if !cancelled {
            metadata["stream_error"] =
                json!({ "code": "run_interrupted", "message": "生成已中断，已保留收到的内容" });
            let error = super::conversations::assistant_stream_frame(
                &mut sequence,
                "error",
                json!({
                    "message_id": self.identity.assistant_message_id,
                    "code": "run_interrupted", "error": "生成已中断，已保留收到的内容",
                }),
            );
            self.append(sequence, &error).await?;
        }
        let done = super::conversations::assistant_stream_frame(
            &mut sequence,
            "done",
            json!({
                "message_id": self.identity.assistant_message_id,
                "finishReason": reason, "status": outcome.message_status(), "usage": done_usage(usage.as_ref()),
            }),
        );
        self.finish(
            sequence,
            &done,
            &RunCompletion {
                outcome,
                content,
                metadata,
                usage,
            },
        )
        .await?;
        self.replay().await
    }

    async fn replay(&mut self) -> Result<String, ApiError> {
        let id = &self.identity;
        let body: Value = sqlx::query_scalar(
            "SELECT response_body FROM idempotency_records
             WHERE user_id = $1 AND operation = $2 AND idempotency_key = $3 AND status = 'completed'",
        ).bind(id.user_id).bind(&id.operation).bind(&id.key)
            .fetch_one(&mut self.connection).await?;
        body["frames"]
            .as_str()
            .map(str::to_owned)
            .ok_or_else(|| ApiError::internal("Stored run transcript is invalid"))
    }
}

#[async_trait]
impl RunJournalPort for PgRunJournal {
    async fn append(&mut self, event_id: u64, frame: &str) -> Result<(), ApiError> {
        insert_frame(&mut self.connection, &self.identity, event_id, frame).await
    }

    async fn save_usage(&mut self, usage: &TokenUsageLedgerWrite) -> Result<(), ApiError> {
        let id = &self.identity;
        if usage.user_id != id.user_id || usage.conversation_id != Some(id.conversation_id) {
            return Err(ApiError::internal("Run usage ownership mismatch"));
        }
        sqlx::query(
            "UPDATE chat_run_records SET usage = $4, updated_at = NOW()
             WHERE user_id = $1 AND operation = $2 AND idempotency_key = $3 AND status = 'running'",
        )
        .bind(id.user_id)
        .bind(&id.operation)
        .bind(&id.key)
        .bind(serde_json::to_value(usage).map_err(|_| ApiError::internal("Invalid run usage"))?)
        .execute(&mut self.connection)
        .await?;
        Ok(())
    }

    async fn save_generated(&mut self, content: &str, metadata: &Value) -> Result<(), ApiError> {
        let id = &self.identity;
        let mut tx = self.connection.begin().await?;
        sqlx::query(
            "UPDATE chat_run_records SET metadata = $4, updated_at = NOW()
             WHERE user_id = $1 AND operation = $2 AND idempotency_key = $3 AND status = 'running'",
        )
        .bind(id.user_id)
        .bind(&id.operation)
        .bind(&id.key)
        .bind(metadata)
        .execute(tx.as_mut())
        .await?;
        let updated = sqlx::query(
            "UPDATE chat_messages SET parts = jsonb_build_array(jsonb_build_object('type', 'text', 'text', $3::text)),
                 metadata = $4, status = 'running', updated_at = NOW()
             WHERE id = $1 AND conversation_id = $2 AND role = 'assistant' AND deleted_at IS NULL AND status = 'running'",
        ).bind(id.assistant_message_id).bind(id.conversation_id).bind(content).bind(metadata)
            .execute(tx.as_mut()).await?;
        if updated.rows_affected() != 1 {
            return Err(ApiError::conflict(
                "Assistant message is no longer writable",
            ));
        }
        tx.commit().await?;
        Ok(())
    }

    async fn cancel_requested(&mut self) -> Result<bool, ApiError> {
        let id = &self.identity;
        sqlx::query_scalar(
            "SELECT cancel_requested FROM chat_run_records
             WHERE user_id = $1 AND operation = $2 AND idempotency_key = $3",
        )
        .bind(id.user_id)
        .bind(&id.operation)
        .bind(&id.key)
        .fetch_one(&mut self.connection)
        .await
        .map_err(ApiError::from)
    }

    async fn finish(
        &mut self,
        event_id: u64,
        frame: &str,
        completion: &RunCompletion,
    ) -> Result<CommittedRun, ApiError> {
        let id = &self.identity;
        let mut tx = self.connection.begin().await?;
        let (status, cancelled): (String, bool) = sqlx::query_as(
            "SELECT status, cancel_requested FROM chat_run_records
             WHERE user_id = $1 AND operation = $2 AND idempotency_key = $3 FOR UPDATE",
        )
        .bind(id.user_id)
        .bind(&id.operation)
        .bind(&id.key)
        .fetch_one(tx.as_mut())
        .await?;
        if status != "running" {
            return Err(ApiError::conflict("Run is already finalized"));
        }
        let outcome = if cancelled
            && matches!(
                completion.outcome,
                RunOutcome::Completed | RunOutcome::Interrupted
            ) {
            RunOutcome::Cancelled
        } else {
            completion.outcome
        };
        let frame = if outcome != completion.outcome {
            let mut envelope = frame_envelope(frame)?;
            envelope["data"]["finishReason"] = json!("cancelled");
            envelope["data"]["status"] = json!("cancelled");
            let mut sequence = event_id - 1;
            super::conversations::assistant_stream_frame(
                &mut sequence,
                "done",
                envelope["data"].take(),
            )
        } else {
            frame.to_owned()
        };
        insert_frame(tx.as_mut(), id, event_id, &frame).await?;
        let mut metadata = completion.metadata.clone();
        metadata["_stream_lifecycle"] = json!(if outcome == RunOutcome::Completed {
            "finalized"
        } else {
            "stream_failed"
        });
        if outcome == RunOutcome::Cancelled {
            metadata["finish_reason"] = json!("cancelled");
        }
        metadata["usage_status"] = json!(if completion.usage.is_some() {
            "reported"
        } else {
            "unknown"
        });
        metadata["token_usage"] = completion
            .usage
            .as_ref()
            .map(usage_event)
            .unwrap_or(Value::Null);
        let updated = sqlx::query(
            "UPDATE chat_messages SET parts = jsonb_build_array(jsonb_build_object('type', 'text', 'text', $3::text)),
                 metadata = $4, status = $5, updated_at = NOW()
             WHERE id = $1 AND conversation_id = $2 AND role = 'assistant' AND deleted_at IS NULL AND status = 'running'",
        ).bind(id.assistant_message_id).bind(id.conversation_id).bind(&completion.content)
            .bind(metadata).bind(outcome.message_status()).execute(tx.as_mut()).await?;
        if updated.rows_affected() != 1 && outcome == RunOutcome::Completed {
            return Err(ApiError::conflict(
                "Assistant message is no longer writable",
            ));
        }
        if let Some(usage) = &completion.usage {
            crate::backend_runtime::insert_token_usage_on(tx.as_mut(), usage)
                .await
                .map_err(|error| {
                    ApiError::internal(format!("Failed to persist run usage: {error}"))
                })?;
        }
        let frames: String = sqlx::query_scalar(
            "SELECT COALESCE(string_agg(frame, '' ORDER BY event_id), '') FROM chat_run_events
             WHERE user_id = $1 AND operation = $2 AND idempotency_key = $3",
        )
        .bind(id.user_id)
        .bind(&id.operation)
        .bind(&id.key)
        .fetch_one(tx.as_mut())
        .await?;
        super::idempotency::complete(
            &mut tx,
            id.user_id,
            &id.operation,
            &id.key,
            StatusCode::OK,
            &json!({"frames": frames}),
        )
        .await?;
        sqlx::query(
            "UPDATE idempotency_records SET expires_at = NOW() + INTERVAL '24 hours'
             WHERE user_id = $1 AND operation = $2 AND idempotency_key = $3",
        )
        .bind(id.user_id)
        .bind(&id.operation)
        .bind(&id.key)
        .execute(tx.as_mut())
        .await?;
        sqlx::query(
            "UPDATE chat_run_records SET status = $4, updated_at = NOW()
             WHERE user_id = $1 AND operation = $2 AND idempotency_key = $3",
        )
        .bind(id.user_id)
        .bind(&id.operation)
        .bind(&id.key)
        .bind(outcome.status())
        .execute(tx.as_mut())
        .await?;
        sqlx::query(
            "DELETE FROM chat_run_events WHERE user_id = $1 AND operation = $2 AND idempotency_key = $3",
        ).bind(id.user_id).bind(&id.operation).bind(&id.key).execute(tx.as_mut()).await?;
        tx.commit().await?;
        // Completion is authoritative before HTTP delivery. A client that stops
        // reading must not hold execution ownership or prevent same-key replay.
        sqlx::query("SELECT pg_advisory_unlock_all()")
            .execute(&mut self.connection)
            .await?;
        Ok(CommittedRun { frame, outcome })
    }
}

async fn insert_frame(
    connection: &mut PgConnection,
    identity: &RunIdentity,
    event_id: u64,
    frame: &str,
) -> Result<(), ApiError> {
    let event_id =
        i64::try_from(event_id).map_err(|_| ApiError::internal("Run event ID overflow"))?;
    sqlx::query(
        "INSERT INTO chat_run_events (user_id, operation, idempotency_key, event_id, frame) VALUES ($1, $2, $3, $4, $5)",
    ).bind(identity.user_id).bind(&identity.operation).bind(&identity.key).bind(event_id).bind(frame)
        .execute(connection).await?;
    Ok(())
}

fn frame_envelope(frame: &str) -> Result<Value, ApiError> {
    let data = frame
        .lines()
        .find_map(|line| line.strip_prefix("data: "))
        .ok_or_else(|| ApiError::internal("Stored SSE frame has no data"))?;
    serde_json::from_str(data).map_err(|_| ApiError::internal("Stored SSE frame is invalid"))
}

pub(super) fn usage_event(usage: &TokenUsageLedgerWrite) -> Value {
    json!({
        "provider": usage.provider, "model": usage.model,
        "prompt_tokens": usage.prompt_tokens,
        "cache_write_prompt_tokens": usage.cache_write_prompt_tokens,
        "cache_read_prompt_tokens": usage.cache_read_prompt_tokens,
        "completion_tokens": usage.completion_tokens,
        "total_tokens": usage.total_tokens, "estimated_cost": usage.estimated_cost,
        "status": "reported",
    })
}

pub(super) fn done_usage(usage: Option<&TokenUsageLedgerWrite>) -> Value {
    json!({
        "inputTokens": usage.map(|usage| usage.prompt_tokens),
        "outputTokens": usage.map(|usage| usage.completion_tokens),
        "status": if usage.is_some() { "reported" } else { "unknown" },
    })
}

pub(super) fn prompt_inspect_metadata(event: &Value) -> Value {
    json!({
        "total_token_estimate":event["total_token_estimate"],
        "context_usage":event["context_usage"],
        "model_info":event["model_info"],
    })
}

/// Reconcile abandoned producers at startup, also covering clients which only
/// reopen history and do not immediately POST the pending request again.
pub async fn recover_abandoned_runs(pool: &PgPool) -> Result<usize, ApiError> {
    let rows = sqlx::query(
        "SELECT user_id, operation, idempotency_key, conversation_id, user_message_id, assistant_message_id
         FROM chat_run_records WHERE status = 'running'",
    ).fetch_all(pool).await?;
    let mut recovered = 0;
    for row in rows {
        let identity = RunIdentity {
            user_id: row.get("user_id"),
            operation: row.get("operation"),
            key: row.get("idempotency_key"),
            conversation_id: row.get("conversation_id"),
            user_message_id: row.get("user_message_id"),
            assistant_message_id: row.get("assistant_message_id"),
        };
        let mut journal = match PgRunJournal::acquire(pool, identity).await {
            Ok(journal) => journal,
            Err(error) if error.code == Some("run_in_progress") => continue,
            Err(error) => return Err(error),
        };
        // Another instance may have completed this row after the initial scan.
        let status: Option<String> = sqlx::query_scalar(
            "SELECT status FROM chat_run_records WHERE user_id = $1 AND operation = $2 AND idempotency_key = $3",
        ).bind(journal.identity.user_id).bind(&journal.identity.operation).bind(&journal.identity.key)
            .fetch_optional(&mut journal.connection).await?;
        if status.as_deref() == Some("running") {
            journal.recover_interrupted().await?;
            recovered += 1;
        }
    }
    Ok(recovered)
}

#[derive(Debug, Serialize, Deserialize, utoipa::ToSchema)]
pub struct RunCancelResponse {
    pub status: String,
}

#[utoipa::path(
    post, path = "/api/v1/conversations/{conversation_id}/runs/{assistant_message_id}/cancel", tag = "chat",
    params(("conversation_id" = Uuid, Path), ("assistant_message_id" = Uuid, Path)),
    responses((status = 202, description = "Cancellation requested or run already finalized", body = RunCancelResponse),
        (status = 401, description = "Unauthorized", body = super::error::ErrorBody),
        (status = 404, description = "Run not found", body = super::error::ErrorBody)),
    security(("bearer_auth" = []))
)]
pub async fn cancel_run(
    axum::extract::Path((conversation_id, assistant_message_id)): axum::extract::Path<(Uuid, Uuid)>,
    axum::extract::State(state): axum::extract::State<crate::app::AppState>,
    user: super::middleware::AuthUser,
) -> Result<(StatusCode, axum::Json<RunCancelResponse>), ApiError> {
    let pool = state
        .db_pool
        .as_ref()
        .ok_or_else(|| ApiError::unavailable("database is not configured"))?;
    let row = sqlx::query(
        "UPDATE chat_run_records SET cancel_requested = CASE WHEN status = 'running' THEN TRUE ELSE cancel_requested END,
             updated_at = NOW()
         WHERE user_id = $1 AND conversation_id = $2 AND assistant_message_id = $3
         RETURNING status, operation, idempotency_key, user_message_id",
    ).bind(user.id).bind(conversation_id).bind(assistant_message_id).fetch_optional(pool).await?
        .ok_or_else(|| ApiError::not_found("Run not found"))?;
    let mut status: String = row.get("status");
    if status == "running" {
        let identity = RunIdentity {
            user_id: user.id,
            conversation_id,
            assistant_message_id,
            operation: row.get("operation"),
            key: row.get("idempotency_key"),
            user_message_id: row.get("user_message_id"),
        };
        match PgRunJournal::acquire(pool, identity).await {
            Ok(mut journal) => {
                // Acquiring ownership proves there is no producer left to
                // observe cancellation. Reconcile now, including its text.
                status = sqlx::query_scalar(
                    "SELECT status FROM chat_run_records WHERE assistant_message_id = $1",
                )
                .bind(assistant_message_id)
                .fetch_one(&mut journal.connection)
                .await?;
                if status == "running" {
                    journal.recover_interrupted().await?;
                    status = "cancelled".to_owned();
                }
            }
            Err(error) if error.code == Some("run_in_progress") => {
                status = "cancel_requested".to_owned();
            }
            Err(error) => return Err(error),
        }
    }
    Ok((
        StatusCode::ACCEPTED,
        axum::Json(RunCancelResponse { status }),
    ))
}

#[cfg(test)]
mod tests;
