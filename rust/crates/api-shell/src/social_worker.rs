use async_trait::async_trait;
use blackbox_provider_gateway::SqlxTextRuntimeResolver;
use chrono::{Duration, Utc};
use redis::AsyncCommands;
use std::time::{Duration as StdDuration, Instant};
use uuid::Uuid;

use crate::{
    BackendRuntimeConfig,
    app::AppState,
    public_api::error::ApiError,
    social_generation::{GatewaySocialTextModel, execute_task},
    social_tasks::{
        self, QueuePublishError, SocialGenerationTask, SocialTaskKind, SocialTaskQueue,
        SocialTaskStatus,
    },
};

const MIN_BRPOP_TIMEOUT_SECS: f64 = 0.05;
const MAX_BRPOP_TIMEOUT_SECS: f64 = 30.0;
const BRPOP_CONNECTION_TIMEOUT: StdDuration = StdDuration::from_secs(5);
const BEST_EFFORT_NOTIFY_TIMEOUT: StdDuration = StdDuration::from_millis(500);

/// Publishes one id-only notification unless the same id is already waiting in
/// the list.
///
/// The durable outbox legitimately re-dispatches a notification for a task whose
/// earlier notification is still queued (the outbox row is only cleared after a
/// successful publish), and the worker recovers claims through the database, not
/// through the list. A bare `LPUSH` therefore grew one duplicate per retry, which
/// is how a list ends up holding millions of ids for a few thousand queued rows.
/// Checking and pushing inside one script keeps two publishers from both seeing
/// "absent", while `receive` keeps draining with `RPOP`, so a lost notification
/// is still restored by the next outbox dispatch.
const PUBLISH_UNIQUE_NOTIFICATION_SCRIPT: &str = r#"
if redis.call("LPOS", KEYS[1], ARGV[1]) then
    return 0
end
redis.call("LPUSH", KEYS[1], ARGV[1])
return 1
"#;

/// Versioned notifications contain only task ids. Database claims own recovery;
/// a lost Redis notification is re-published from the durable outbox.
pub struct RedisSocialTaskQueue {
    pub client: redis::Client,
    pub moments_queue: String,
    pub diary_queue: String,
}

impl RedisSocialTaskQueue {
    fn name(&self, kind: SocialTaskKind) -> &str {
        if kind == SocialTaskKind::Diary {
            &self.diary_queue
        } else {
            &self.moments_queue
        }
    }

    pub async fn receive(&self, kind: SocialTaskKind) -> Result<Option<Uuid>, ApiError> {
        let mut connection = self
            .client
            .get_multiplexed_async_connection()
            .await
            .map_err(|_| ApiError::unavailable("Task queue unavailable"))?;
        let raw: Option<String> = connection
            .rpop(self.name(kind), None)
            .await
            .map_err(|_| ApiError::unavailable("Failed to receive social task"))?;
        parse_task_notification(raw)
    }

    /// Blocks on Redis `BRPOP` up to `timeout` (bounded away from zero so Redis
    /// never interprets the timeout as infinite) to wake as soon as a publisher
    /// announces work.
    pub async fn receive_blocking(
        &self,
        kind: SocialTaskKind,
        timeout: StdDuration,
    ) -> Result<Option<Uuid>, ApiError> {
        if timeout.is_zero() {
            return self.receive(kind).await;
        }
        let timeout_secs = brpop_timeout_secs(timeout);
        let conn_config = redis::AsyncConnectionConfig::new()
            .set_connection_timeout(BRPOP_CONNECTION_TIMEOUT)
            .set_response_timeout(StdDuration::from_secs_f64(timeout_secs + 5.0));
        let mut connection = self
            .client
            .get_multiplexed_async_connection_with_config(&conn_config)
            .await
            .map_err(|err| {
                eprintln!("social task queue BRPOP connection failed: {err}");
                ApiError::unavailable("Task queue unavailable")
            })?;
        let raw: Option<(String, String)> = connection
            .brpop(self.name(kind), timeout_secs)
            .await
            .map_err(|err| {
            eprintln!("social task queue BRPOP read failed: {err}");
            ApiError::unavailable("Failed to receive social task")
        })?;
        parse_task_notification(raw.map(|(_, value)| value))
    }
}

fn parse_task_notification(raw: Option<String>) -> Result<Option<Uuid>, ApiError> {
    raw.map(|value| {
        Uuid::parse_str(&value).map_err(|_| ApiError::internal("Invalid social task notification"))
    })
    .transpose()
}

pub(crate) fn brpop_timeout_secs(timeout: StdDuration) -> f64 {
    timeout
        .as_secs_f64()
        .clamp(MIN_BRPOP_TIMEOUT_SECS, MAX_BRPOP_TIMEOUT_SECS)
}

pub(crate) fn queue_from_state(state: &AppState) -> Option<RedisSocialTaskQueue> {
    Some(RedisSocialTaskQueue {
        client: state.redis_client.clone()?,
        moments_queue: format!("{}:tasks-v1", state.moments_queue_name),
        diary_queue: format!("{}:tasks-v1", state.diary_queue_name),
    })
}

/// Best-effort notification to wake an idle worker without waiting for the next
/// periodic outbox sweep.
///
/// Failures and timeouts are intentionally ignored because callers invoke this
/// only after committing the durable `social_generation_outbox` row.
pub async fn notify_queue_best_effort(
    queue: &RedisSocialTaskQueue,
    id: Uuid,
    kind: SocialTaskKind,
) {
    let _ = tokio::time::timeout(BEST_EFFORT_NOTIFY_TIMEOUT, queue.publish(id, kind)).await;
}

/// Best-effort post-commit notification for a newly queued social task.
///
/// Skips Redis publication on idempotent replays of tasks that are already
/// running or terminal, and never blocks the HTTP response beyond a short
/// bounded timeout.
pub async fn notify_task_best_effort(state: &AppState, task: &SocialGenerationTask) {
    if task.status != SocialTaskStatus::Queued {
        return;
    }
    let Some(queue) = queue_from_state(state) else {
        return;
    };
    notify_queue_best_effort(&queue, task.id, task.kind).await;
}

#[async_trait]
impl SocialTaskQueue for RedisSocialTaskQueue {
    async fn publish(&self, id: Uuid, kind: SocialTaskKind) -> Result<(), QueuePublishError> {
        let mut connection = self
            .client
            .get_multiplexed_async_connection()
            .await
            .map_err(|_| QueuePublishError)?;
        // A duplicate publish is not an error: the id is already queued, which
        // is exactly the state the caller wanted to reach.
        let _: i64 = redis::Script::new(PUBLISH_UNIQUE_NOTIFICATION_SCRIPT)
            .key(self.name(kind))
            .arg(id.to_string())
            .invoke_async(&mut connection)
            .await
            .map_err(|_| QueuePublishError)?;
        Ok(())
    }
}

fn build_queue(
    config: &BackendRuntimeConfig,
    state: &AppState,
) -> Result<RedisSocialTaskQueue, ApiError> {
    Ok(RedisSocialTaskQueue {
        client: state
            .redis_client
            .clone()
            .ok_or_else(|| ApiError::internal("redis not configured"))?,
        moments_queue: format!("{}:tasks-v1", config.moments_queue_name),
        diary_queue: format!("{}:tasks-v1", config.diary_queue_name),
    })
}

/// Separates the two rates a social worker runs at.
///
/// The maintenance pass is what turns a queued task into a Redis notification,
/// so it stays on the configured interval and is shared by both kinds. Draining
/// a queue, however, must keep up with whatever the queue already holds: a
/// queue holding millions of notifications is consumed once per interval when
/// the loop sleeps unconditionally, which is slower than the rate at which a
/// backlog is announced. The rule is therefore one line long: run maintenance
/// only when it is due, keep consuming while work is found, and sleep only when
/// a consume came back empty.
pub struct WorkerCadence {
    interval: StdDuration,
    last_maintenance: Option<Instant>,
}

impl WorkerCadence {
    pub fn new(interval: StdDuration) -> Self {
        Self {
            interval,
            last_maintenance: None,
        }
    }

    /// Reports whether the periodic maintenance pass is due, recording this run
    /// so the next one is a full interval away.
    pub fn maintenance_due(&mut self, now: Instant) -> bool {
        if self
            .last_maintenance
            .is_none_or(|last| now.duration_since(last) >= self.interval)
        {
            self.last_maintenance = Some(now);
            true
        } else {
            false
        }
    }

    /// How long an idle worker sleeps before its next iteration. It never
    /// outlasts the next maintenance pass, so work announced by maintenance is
    /// picked up without an extra interval of latency.
    pub fn idle_wait(&self, now: Instant) -> StdDuration {
        self.last_maintenance
            .map(|last| self.interval.saturating_sub(now.duration_since(last)))
            .unwrap_or(self.interval)
    }
}

/// Global side work shared by both kinds; runs on the poll interval rather than
/// once per consumed task.
pub async fn run_maintenance(
    config: &BackendRuntimeConfig,
    state: &AppState,
) -> Result<(), ApiError> {
    let pool = state
        .db_pool
        .as_ref()
        .ok_or_else(|| ApiError::internal("database pool not configured"))?;
    let queue = build_queue(config, state)?;
    social_tasks::recover_expired_claims(pool, Utc::now()).await?;
    let notification_client = crate::notify::bark_http_client_builder()
        .timeout(StdDuration::from_secs(30))
        .build()
        .map_err(|_| ApiError::internal("Notification HTTP client unavailable"))?;
    crate::social_notifications::run_once(
        pool,
        &crate::social_notifications::HttpBarkDelivery {
            client: &notification_client,
        },
        Utc::now(),
    )
    .await?;
    crate::social_memory::run_once(pool, state.hindsight.as_ref(), Utc::now()).await?;
    let dispatch =
        social_tasks::dispatch_outbox(pool, &queue, Utc::now(), Duration::seconds(30)).await?;
    if dispatch.failed > 0 {
        eprintln!(
            "social task queue: {} publications failed; durable outbox retained",
            dispatch.failed
        );
    }
    Ok(())
}

async fn execute_received_task(state: &AppState, id: Uuid) -> Result<(), ApiError> {
    let pool = state
        .db_pool
        .as_ref()
        .ok_or_else(|| ApiError::internal("database pool not configured"))?;
    let resolver = SqlxTextRuntimeResolver::new(pool.clone());
    let client = reqwest::Client::new();
    let encryption_key = state
        .encryption_key_b64
        .as_deref()
        .ok_or_else(|| ApiError::internal("ENCRYPTION_KEY is not configured"))?;
    let model = GatewaySocialTextModel {
        pool,
        resolver: &resolver,
        client: &client,
        encryption_key,
        openai_compat_litellm_enabled: state.openai_compat_litellm_enabled,
    };
    execute_task(state, pool, &model, id, Duration::seconds(60)).await?;
    // Best-effort targeted post-task flush so the just-completed task's memory
    // retain and Bark notification do not wait for the next periodic sweep.
    if let Err(error) = crate::social_memory::reconcile_for_social_task(
        pool,
        state.hindsight.as_ref(),
        id,
        Utc::now(),
    )
    .await
    {
        eprintln!(
            "social worker post-task memory flush skipped for task {id}: {}",
            error.detail
        );
    }
    let has_pending_bark: bool = match sqlx::query_scalar(
        "SELECT EXISTS(SELECT 1 FROM bark_notification_deliveries \
         WHERE task_id = $1 AND status = 'pending')",
    )
    .bind(id)
    .fetch_one(pool)
    .await
    {
        Ok(exists) => exists,
        Err(error) => {
            eprintln!("social worker post-task Bark lookup failed for task {id}: {error}");
            false
        }
    };
    if has_pending_bark {
        match crate::notify::bark_http_client_builder()
            .timeout(StdDuration::from_secs(5))
            .build()
        {
            Ok(notification_client) => {
                if let Err(error) = crate::social_notifications::run_once(
                    pool,
                    &crate::social_notifications::HttpBarkDelivery {
                        client: &notification_client,
                    },
                    Utc::now(),
                )
                .await
                {
                    eprintln!(
                        "social worker post-task Bark flush skipped for task {id}: {}",
                        error.detail
                    );
                }
            }
            Err(error) => {
                eprintln!("social worker post-task Bark client unavailable for task {id}: {error}");
            }
        }
    }
    Ok(())
}

/// Receives and executes at most one notification. Returns whether one was
/// consumed, which is what lets the caller keep draining instead of parking on
/// a non-empty queue.
pub async fn consume_once(
    config: &BackendRuntimeConfig,
    state: &AppState,
    kind: SocialTaskKind,
) -> Result<bool, ApiError> {
    let _ = state
        .db_pool
        .as_ref()
        .ok_or_else(|| ApiError::internal("database pool not configured"))?;
    let queue = build_queue(config, state)?;
    let Some(id) = queue.receive(kind).await? else {
        return Ok(false);
    };
    execute_received_task(state, id).await?;
    Ok(true)
}

/// Waits on Redis `BRPOP` for up to `wait` and executes the received task
/// immediately if a notification arrives before the timeout expires.
pub async fn wait_and_consume_once(
    config: &BackendRuntimeConfig,
    state: &AppState,
    kind: SocialTaskKind,
    wait: StdDuration,
) -> Result<bool, ApiError> {
    let _ = state
        .db_pool
        .as_ref()
        .ok_or_else(|| ApiError::internal("database pool not configured"))?;
    let queue = build_queue(config, state)?;
    let Some(id) = queue.receive_blocking(kind, wait).await? else {
        return Ok(false);
    };
    execute_received_task(state, id).await?;
    Ok(true)
}

/// One worker iteration: the periodic maintenance pass when it is due, then at
/// most one consumed task. Returns whether a task was consumed, so the caller
/// keeps draining instead of parking on a non-empty queue.
///
/// Maintenance runs first, so the task it just announced is the one this
/// iteration can pick up; `Ok(false)` therefore means the queue was empty at
/// the moment it was polled.
pub async fn run_once(
    config: &BackendRuntimeConfig,
    state: &AppState,
    kind: SocialTaskKind,
    cadence: &mut WorkerCadence,
) -> Result<bool, ApiError> {
    if cadence.maintenance_due(Instant::now()) {
        run_maintenance(config, state).await?;
    }
    consume_once(config, state, kind).await
}

#[cfg(test)]
mod tests;
