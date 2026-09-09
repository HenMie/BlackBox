use async_trait::async_trait;
use blackbox_provider_gateway::SqlxTextRuntimeResolver;
use chrono::{Duration, Utc};
use redis::AsyncCommands;
use uuid::Uuid;

use crate::{
    BackendRuntimeConfig,
    app::AppState,
    public_api::error::ApiError,
    social_generation::{GatewaySocialTextModel, execute_task},
    social_tasks::{self, QueuePublishError, SocialTaskKind, SocialTaskQueue},
};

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
        raw.map(|value| {
            Uuid::parse_str(&value)
                .map_err(|_| ApiError::internal("Invalid social task notification"))
        })
        .transpose()
    }
}

#[async_trait]
impl SocialTaskQueue for RedisSocialTaskQueue {
    async fn publish(&self, id: Uuid, kind: SocialTaskKind) -> Result<(), QueuePublishError> {
        let mut connection = self
            .client
            .get_multiplexed_async_connection()
            .await
            .map_err(|_| QueuePublishError)?;
        let _: i64 = connection
            .lpush(self.name(kind), id.to_string())
            .await
            .map_err(|_| QueuePublishError)?;
        Ok(())
    }
}

pub async fn run_once(
    config: &BackendRuntimeConfig,
    state: &AppState,
    kind: SocialTaskKind,
) -> Result<(), ApiError> {
    let pool = state
        .db_pool
        .as_ref()
        .ok_or_else(|| ApiError::internal("database pool not configured"))?;
    let queue = RedisSocialTaskQueue {
        client: state
            .redis_client
            .clone()
            .ok_or_else(|| ApiError::internal("redis not configured"))?,
        moments_queue: format!("{}:tasks-v1", config.moments_queue_name),
        diary_queue: format!("{}:tasks-v1", config.diary_queue_name),
    };
    social_tasks::recover_expired_claims(pool, Utc::now()).await?;
    let notification_client = reqwest::Client::builder()
        .redirect(reqwest::redirect::Policy::none())
        .timeout(std::time::Duration::from_secs(30))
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
    let Some(id) = queue.receive(kind).await? else {
        return Ok(());
    };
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
    execute_task(state, pool, &model, id, Duration::seconds(60)).await
}
