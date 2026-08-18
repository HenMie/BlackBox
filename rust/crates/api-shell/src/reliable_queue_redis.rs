use crate::reliable_queue::{
    ReliableQueueAck, ReliableQueueDeadLetter, ReliableQueueFailureDisposition, ReliableQueueLease,
    ReliableQueueMessage, acknowledge_reliable_queue_message,
    acknowledge_reliable_queue_message_at, claim_reliable_queue_message,
    handle_reliable_queue_failure,
};
use redis::AsyncCommands;
use serde::{Deserialize, Serialize};
use thiserror::Error;

const REMOVE_AND_PUSH_PROCESSING_MESSAGE_SCRIPT: &str = r#"
local removed = redis.call("LREM", KEYS[1], 1, ARGV[1])
if removed == 0 then
    return 0
end
redis.call("ZREM", KEYS[3], ARGV[1])
redis.call("LPUSH", KEYS[2], ARGV[2])
return removed
"#;

const REMOVE_PROCESSING_MESSAGE_SCRIPT: &str = r#"
local removed = redis.call("LREM", KEYS[1], 1, ARGV[1])
if removed == 0 then
    return 0
end
redis.call("ZREM", KEYS[2], ARGV[1])
return removed
"#;

const CLAIM_AVAILABLE_MESSAGE_SCRIPT: &str = r#"
local payload = redis.call("LINDEX", KEYS[1], -1)
if not payload then
    return nil
end
local ok, decoded = pcall(cjson.decode, payload)
if not ok then
    local claimed = redis.call("RPOPLPUSH", KEYS[1], KEYS[2])
    if claimed then
        redis.call("ZADD", KEYS[3], ARGV[2], claimed)
    end
    return claimed
end
local available_at = tonumber(decoded["available_at_epoch_ms"] or 0) or 0
local now = tonumber(ARGV[1])
if available_at > now then
    return nil
end
local claimed = redis.call("RPOPLPUSH", KEYS[1], KEYS[2])
if claimed then
    redis.call("ZADD", KEYS[3], ARGV[2], claimed)
end
return claimed
"#;

const REQUEUE_EXPIRED_PROCESSING_MESSAGE_SCRIPT: &str = r#"
local expired = redis.call("ZRANGEBYSCORE", KEYS[3], "-inf", ARGV[1], "LIMIT", 0, 1)[1]
if not expired then
    return nil
end
local removed = redis.call("LREM", KEYS[1], 1, expired)
redis.call("ZREM", KEYS[3], expired)
if removed == 0 then
    return nil
end
redis.call("LPUSH", KEYS[2], expired)
return expired
"#;

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RedisReliableQueueNames {
    pub ready_queue_name: String,
    pub processing_queue_name: String,
    pub processing_deadline_set_name: String,
    pub dead_letter_queue_name: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RedisReliableQueueEnqueuePlan {
    pub queue_name: String,
    pub serialized_message: String,
    pub message: ReliableQueueMessage,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RedisReliableQueueClaimPlan {
    pub source_queue_name: String,
    pub processing_queue_name: String,
    pub serialized_message: String,
    pub processing_key: String,
    pub lease: ReliableQueueLease,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RedisReliableQueueInvalidProcessingLease {
    pub serialized_processing_payload: String,
    pub error: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RedisReliableQueueExpiredRequeuePlan {
    pub processing_queue_name: String,
    pub ready_queue_name: String,
    pub processing_deadline_set_name: String,
    pub serialized_message: String,
    pub requeued_at_epoch_ms: i64,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RedisReliableQueueExpiredRequeueBatch {
    pub processing_queue_name: String,
    pub ready_queue_name: String,
    pub processing_deadline_set_name: String,
    pub max_messages: usize,
    pub requeued_at_epoch_ms: i64,
    pub requeued_messages: Vec<RedisReliableQueueExpiredRequeuePlan>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RedisReliableQueueClaimCyclePlan {
    pub processing_key: String,
    pub claimed_at_epoch_ms: i64,
    pub visibility_timeout_ms: i64,
    pub max_expired_requeues: usize,
    pub expired_requeue_batch: RedisReliableQueueExpiredRequeueBatch,
    pub claim: Option<RedisReliableQueueClaimPlan>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RedisReliableQueueDepths {
    pub ready_queue_name: String,
    pub processing_queue_name: String,
    pub processing_deadline_set_name: String,
    pub dead_letter_queue_name: String,
    pub ready_depth: i64,
    pub processing_depth: i64,
    pub processing_deadline_depth: i64,
    pub dead_letter_depth: i64,
    pub observed_at_epoch_ms: i64,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RedisReliableQueueRetryPlan {
    pub queue_name: String,
    pub serialized_message: String,
    pub retry_at_epoch_ms: i64,
    pub failure_reason: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RedisReliableQueueDeadLetterPlan {
    pub queue_name: String,
    pub serialized_dead_letter: String,
    pub dead_letter: ReliableQueueDeadLetter,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RedisReliableQueueInvalidDeadLetter {
    pub task_name: Option<String>,
    pub raw_payload: String,
    pub error: String,
    pub failed_at_epoch_ms: i64,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RedisReliableQueueInvalidDeadLetterPlan {
    pub queue_name: String,
    pub serialized_dead_letter: String,
    pub dead_letter: RedisReliableQueueInvalidDeadLetter,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case")]
pub enum RedisReliableQueueFailurePlan {
    Retry(RedisReliableQueueRetryPlan),
    DeadLetter(RedisReliableQueueDeadLetterPlan),
}

#[derive(Debug, Error)]
pub enum RedisReliableQueueError {
    #[error("reliable queue name must not be empty")]
    EmptyQueueName,
    #[error("reliable queue name must not include surrounding whitespace")]
    NonCanonicalQueueName,
    #[error("reliable queue names must be distinct")]
    DuplicateQueueName,
    #[error("reliable queue processing key must not be empty")]
    EmptyProcessingKey,
    #[error("reliable queue lease state does not match a claim payload")]
    InvalidLeaseState,
    #[error("reliable queue lease already expired")]
    ExpiredLease,
    #[error("reliable queue failure reason must not be empty")]
    EmptyFailureReason,
    #[error("reliable queue failure reason must not include surrounding whitespace")]
    NonCanonicalFailureReason,
    #[error("reliable queue expired requeue plan does not match queue names")]
    ExpiredRequeueQueueMismatch,
    #[error("reliable queue claim plan does not match queue names")]
    ClaimQueueMismatch,
    #[error("reliable queue claim processing key does not match cycle key")]
    ClaimProcessingKeyMismatch,
    #[error("reliable queue processing key must not include surrounding whitespace")]
    NonCanonicalProcessingKey,
    #[error("reliable queue message id does not match ack id")]
    AckMessageMismatch,
    #[error("reliable queue processing key does not match ack key")]
    AckProcessingKeyMismatch,
    #[error("reliable queue processing entry was not found")]
    ProcessingEntryNotFound,
    #[error("reliable queue depth observations must not be negative")]
    NegativeQueueDepth,
    #[error(transparent)]
    Redis(#[from] redis::RedisError),
    #[error(transparent)]
    Serde(#[from] serde_json::Error),
}

pub struct RedisReliableQueueStore {
    client: redis::Client,
    names: RedisReliableQueueNames,
}

impl RedisReliableQueueStore {
    pub fn new(
        redis_url: &str,
        names: RedisReliableQueueNames,
    ) -> Result<Self, RedisReliableQueueError> {
        validate_queue_names(&names)?;
        let client = redis::Client::open(redis_url)?;
        Ok(Self { client, names })
    }

    pub async fn enqueue_ready(
        &self,
        message: &ReliableQueueMessage,
    ) -> Result<i64, RedisReliableQueueError> {
        let plan = build_redis_reliable_queue_enqueue_plan(&self.names, message)?;
        let mut conn = self.client.get_multiplexed_async_connection().await?;
        Ok(conn
            .lpush(&plan.queue_name, plan.serialized_message)
            .await?)
    }

    pub async fn claim_next(
        &self,
        processing_key: &str,
        now_epoch_ms: i64,
        visibility_timeout_ms: i64,
    ) -> Result<Option<RedisReliableQueueClaimPlan>, RedisReliableQueueError> {
        self.claim_next_with_invalid_dead_letter_policy(
            processing_key,
            now_epoch_ms,
            visibility_timeout_ms,
            true,
        )
        .await
    }

    pub async fn claim_next_without_invalid_dead_letter(
        &self,
        processing_key: &str,
        now_epoch_ms: i64,
        visibility_timeout_ms: i64,
    ) -> Result<Option<RedisReliableQueueClaimPlan>, RedisReliableQueueError> {
        self.claim_next_with_invalid_dead_letter_policy(
            processing_key,
            now_epoch_ms,
            visibility_timeout_ms,
            false,
        )
        .await
    }

    async fn claim_next_with_invalid_dead_letter_policy(
        &self,
        processing_key: &str,
        now_epoch_ms: i64,
        visibility_timeout_ms: i64,
        dead_letter_invalid_processing_payload: bool,
    ) -> Result<Option<RedisReliableQueueClaimPlan>, RedisReliableQueueError> {
        validate_processing_key(processing_key)?;
        let mut conn = self.client.get_multiplexed_async_connection().await?;
        let payload: Option<String> = redis::Script::new(CLAIM_AVAILABLE_MESSAGE_SCRIPT)
            .key(&self.names.ready_queue_name)
            .key(&self.names.processing_queue_name)
            .key(&self.names.processing_deadline_set_name)
            .arg(now_epoch_ms)
            .arg(now_epoch_ms.saturating_add(visibility_timeout_ms.max(0)))
            .invoke_async(&mut conn)
            .await?;
        let Some(serialized_message) = payload else {
            return Ok(None);
        };
        let plan = match build_redis_reliable_queue_claim_plan(
            &self.names,
            serialized_message.clone(),
            processing_key,
            now_epoch_ms,
            visibility_timeout_ms,
        ) {
            Ok(plan) => plan,
            Err(RedisReliableQueueError::Serde(error)) => {
                if !dead_letter_invalid_processing_payload {
                    return Err(RedisReliableQueueError::Serde(error));
                }
                let invalid_lease = RedisReliableQueueInvalidProcessingLease {
                    serialized_processing_payload: serialized_message,
                    error: format!(
                        "reliable queue payload failed to parse after processing claim: {error}"
                    ),
                };
                self.dead_letter_invalid_processing_payload(invalid_lease, now_epoch_ms)
                    .await?;
                return Ok(None);
            }
            Err(error) => return Err(error),
        };
        Ok(Some(plan))
    }

    pub async fn claim_next_after_requeueing_expired(
        &self,
        processing_key: &str,
        now_epoch_ms: i64,
        visibility_timeout_ms: i64,
        max_expired_requeues: usize,
    ) -> Result<RedisReliableQueueClaimCyclePlan, RedisReliableQueueError> {
        self.claim_next_after_requeueing_expired_with_invalid_dead_letter_policy(
            processing_key,
            now_epoch_ms,
            visibility_timeout_ms,
            max_expired_requeues,
            true,
        )
        .await
    }

    pub async fn claim_next_after_requeueing_expired_without_invalid_dead_letter(
        &self,
        processing_key: &str,
        now_epoch_ms: i64,
        visibility_timeout_ms: i64,
        max_expired_requeues: usize,
    ) -> Result<RedisReliableQueueClaimCyclePlan, RedisReliableQueueError> {
        self.claim_next_after_requeueing_expired_with_invalid_dead_letter_policy(
            processing_key,
            now_epoch_ms,
            visibility_timeout_ms,
            max_expired_requeues,
            false,
        )
        .await
    }

    async fn claim_next_after_requeueing_expired_with_invalid_dead_letter_policy(
        &self,
        processing_key: &str,
        now_epoch_ms: i64,
        visibility_timeout_ms: i64,
        max_expired_requeues: usize,
        dead_letter_invalid_processing_payload: bool,
    ) -> Result<RedisReliableQueueClaimCyclePlan, RedisReliableQueueError> {
        validate_processing_key(processing_key)?;
        let expired_requeue_batch = self
            .requeue_expired_processing_payloads(now_epoch_ms, max_expired_requeues)
            .await?;
        let claim = self
            .claim_next_with_invalid_dead_letter_policy(
                processing_key,
                now_epoch_ms,
                visibility_timeout_ms,
                dead_letter_invalid_processing_payload,
            )
            .await?;
        build_redis_reliable_queue_claim_cycle_plan(
            &self.names,
            processing_key,
            now_epoch_ms,
            visibility_timeout_ms,
            max_expired_requeues,
            expired_requeue_batch.requeued_messages,
            claim,
        )
    }

    pub async fn ack(
        &self,
        lease: &ReliableQueueLease,
        ack: &ReliableQueueAck,
    ) -> Result<i64, RedisReliableQueueError> {
        validate_ack_matches_lease(lease, ack)?;
        self.remove_processing_message(lease).await
    }

    pub async fn ack_at(
        &self,
        lease: &ReliableQueueLease,
        ack: &ReliableQueueAck,
        now_epoch_ms: i64,
    ) -> Result<i64, RedisReliableQueueError> {
        let live_ack = build_redis_reliable_queue_ack_at(lease, now_epoch_ms)?;
        validate_ack_matches_lease(lease, ack)?;
        validate_ack_matches_lease(lease, &live_ack)?;
        self.remove_processing_message(lease).await
    }

    pub async fn record_failure(
        &self,
        lease: ReliableQueueLease,
        error: &str,
        now_epoch_ms: i64,
        retry_delay_ms: i64,
    ) -> Result<RedisReliableQueueFailurePlan, RedisReliableQueueError> {
        let processing_payload = serialized_processing_message_for_lease(&lease)?;
        let plan = build_redis_reliable_queue_failure_plan(
            &self.names,
            lease,
            error,
            now_epoch_ms,
            retry_delay_ms,
        )?;
        match &plan {
            RedisReliableQueueFailurePlan::Retry(retry) => {
                self.remove_processing_message_and_enqueue(
                    &processing_payload,
                    &retry.queue_name,
                    &retry.serialized_message,
                )
                .await?;
            }
            RedisReliableQueueFailurePlan::DeadLetter(dead) => {
                self.remove_processing_message_and_enqueue(
                    &processing_payload,
                    &dead.queue_name,
                    &dead.serialized_dead_letter,
                )
                .await?;
            }
        }
        Ok(plan)
    }

    pub async fn dead_letter_invalid_processing_payload(
        &self,
        lease: RedisReliableQueueInvalidProcessingLease,
        now_epoch_ms: i64,
    ) -> Result<RedisReliableQueueInvalidDeadLetterPlan, RedisReliableQueueError> {
        let plan =
            build_redis_reliable_queue_invalid_dead_letter_plan(&self.names, &lease, now_epoch_ms)?;
        self.remove_processing_message_and_enqueue(
            &lease.serialized_processing_payload,
            &plan.queue_name,
            &plan.serialized_dead_letter,
        )
        .await?;
        Ok(plan)
    }

    pub async fn requeue_one_expired_processing_payload(
        &self,
        now_epoch_ms: i64,
    ) -> Result<Option<RedisReliableQueueExpiredRequeuePlan>, RedisReliableQueueError> {
        let mut conn = self.client.get_multiplexed_async_connection().await?;
        let payload: Option<String> = redis::Script::new(REQUEUE_EXPIRED_PROCESSING_MESSAGE_SCRIPT)
            .key(&self.names.processing_queue_name)
            .key(&self.names.ready_queue_name)
            .key(&self.names.processing_deadline_set_name)
            .arg(now_epoch_ms)
            .invoke_async(&mut conn)
            .await?;
        payload
            .map(|serialized_message| {
                build_redis_reliable_queue_expired_requeue_plan(
                    &self.names,
                    serialized_message,
                    now_epoch_ms,
                )
            })
            .transpose()
    }

    pub async fn requeue_expired_processing_payloads(
        &self,
        now_epoch_ms: i64,
        max_messages: usize,
    ) -> Result<RedisReliableQueueExpiredRequeueBatch, RedisReliableQueueError> {
        let mut requeued_messages = Vec::new();
        if max_messages > 0 {
            let mut conn = self.client.get_multiplexed_async_connection().await?;
            for _ in 0..max_messages {
                let payload: Option<String> =
                    redis::Script::new(REQUEUE_EXPIRED_PROCESSING_MESSAGE_SCRIPT)
                        .key(&self.names.processing_queue_name)
                        .key(&self.names.ready_queue_name)
                        .key(&self.names.processing_deadline_set_name)
                        .arg(now_epoch_ms)
                        .invoke_async(&mut conn)
                        .await?;
                let Some(serialized_message) = payload else {
                    break;
                };
                requeued_messages.push(build_redis_reliable_queue_expired_requeue_plan(
                    &self.names,
                    serialized_message,
                    now_epoch_ms,
                )?);
            }
        }
        Ok(RedisReliableQueueExpiredRequeueBatch {
            processing_queue_name: self.names.processing_queue_name.clone(),
            ready_queue_name: self.names.ready_queue_name.clone(),
            processing_deadline_set_name: self.names.processing_deadline_set_name.clone(),
            max_messages,
            requeued_at_epoch_ms: now_epoch_ms,
            requeued_messages,
        })
    }

    pub async fn observe_depths(
        &self,
        observed_at_epoch_ms: i64,
    ) -> Result<RedisReliableQueueDepths, RedisReliableQueueError> {
        let mut conn = self.client.get_multiplexed_async_connection().await?;
        let ready_depth: i64 = conn.llen(&self.names.ready_queue_name).await?;
        let processing_depth: i64 = conn.llen(&self.names.processing_queue_name).await?;
        let processing_deadline_depth: i64 =
            conn.zcard(&self.names.processing_deadline_set_name).await?;
        let dead_letter_depth: i64 = conn.llen(&self.names.dead_letter_queue_name).await?;
        build_redis_reliable_queue_depths(
            &self.names,
            ready_depth,
            processing_depth,
            processing_deadline_depth,
            dead_letter_depth,
            observed_at_epoch_ms,
        )
    }

    async fn remove_processing_message(
        &self,
        lease: &ReliableQueueLease,
    ) -> Result<i64, RedisReliableQueueError> {
        let payload = serialized_processing_message_for_lease(lease)?;
        let mut conn = self.client.get_multiplexed_async_connection().await?;
        let removed: i64 = redis::Script::new(REMOVE_PROCESSING_MESSAGE_SCRIPT)
            .key(&self.names.processing_queue_name)
            .key(&self.names.processing_deadline_set_name)
            .arg(payload)
            .invoke_async(&mut conn)
            .await?;
        if removed == 0 {
            return Err(RedisReliableQueueError::ProcessingEntryNotFound);
        }
        Ok(removed)
    }

    async fn remove_processing_message_and_enqueue(
        &self,
        processing_payload: &str,
        target_queue_name: &str,
        target_payload: &str,
    ) -> Result<i64, RedisReliableQueueError> {
        let mut conn = self.client.get_multiplexed_async_connection().await?;
        let removed: i64 = redis::Script::new(REMOVE_AND_PUSH_PROCESSING_MESSAGE_SCRIPT)
            .key(&self.names.processing_queue_name)
            .key(target_queue_name)
            .key(&self.names.processing_deadline_set_name)
            .arg(processing_payload)
            .arg(target_payload)
            .invoke_async(&mut conn)
            .await?;
        if removed == 0 {
            return Err(RedisReliableQueueError::ProcessingEntryNotFound);
        }
        Ok(removed)
    }
}

pub fn default_redis_reliable_queue_names(domain: &str) -> RedisReliableQueueNames {
    let domain = normalize_reliable_queue_domain(domain);
    RedisReliableQueueNames {
        ready_queue_name: format!("rust-reliable:{domain}:ready"),
        processing_queue_name: format!("rust-reliable:{domain}:processing"),
        processing_deadline_set_name: format!("rust-reliable:{domain}:processing-deadline"),
        dead_letter_queue_name: format!("rust-reliable:{domain}:dead-letter"),
    }
}

pub fn build_redis_reliable_queue_enqueue_plan(
    names: &RedisReliableQueueNames,
    message: &ReliableQueueMessage,
) -> Result<RedisReliableQueueEnqueuePlan, RedisReliableQueueError> {
    validate_queue_names(names)?;
    Ok(RedisReliableQueueEnqueuePlan {
        queue_name: names.ready_queue_name.clone(),
        serialized_message: serde_json::to_string(message)?,
        message: message.clone(),
    })
}

pub fn build_redis_reliable_queue_claim_plan(
    names: &RedisReliableQueueNames,
    serialized_message: String,
    processing_key: &str,
    now_epoch_ms: i64,
    visibility_timeout_ms: i64,
) -> Result<RedisReliableQueueClaimPlan, RedisReliableQueueError> {
    validate_queue_names(names)?;
    validate_processing_key(processing_key)?;
    let message: ReliableQueueMessage = serde_json::from_str(&serialized_message)?;
    let lease = claim_reliable_queue_message(
        message,
        processing_key.to_string(),
        now_epoch_ms,
        visibility_timeout_ms,
    )
    .map_err(redis_error_for_reliable_queue_claim_error)?;
    Ok(RedisReliableQueueClaimPlan {
        source_queue_name: names.ready_queue_name.clone(),
        processing_queue_name: names.processing_queue_name.clone(),
        serialized_message,
        processing_key: processing_key.to_string(),
        lease,
    })
}

pub fn build_redis_reliable_queue_claim_cycle_plan(
    names: &RedisReliableQueueNames,
    processing_key: &str,
    now_epoch_ms: i64,
    visibility_timeout_ms: i64,
    max_expired_requeues: usize,
    requeued_messages: Vec<RedisReliableQueueExpiredRequeuePlan>,
    claim: Option<RedisReliableQueueClaimPlan>,
) -> Result<RedisReliableQueueClaimCyclePlan, RedisReliableQueueError> {
    validate_queue_names(names)?;
    validate_processing_key(processing_key)?;
    for requeued in &requeued_messages {
        validate_expired_requeue_plan_matches_names(names, requeued)?;
    }
    if let Some(claim) = &claim {
        validate_claim_plan_matches_names(names, claim)?;
        if claim.processing_key != processing_key {
            return Err(RedisReliableQueueError::ClaimProcessingKeyMismatch);
        }
    }
    Ok(RedisReliableQueueClaimCyclePlan {
        processing_key: processing_key.to_string(),
        claimed_at_epoch_ms: now_epoch_ms,
        visibility_timeout_ms,
        max_expired_requeues,
        expired_requeue_batch: RedisReliableQueueExpiredRequeueBatch {
            processing_queue_name: names.processing_queue_name.clone(),
            ready_queue_name: names.ready_queue_name.clone(),
            processing_deadline_set_name: names.processing_deadline_set_name.clone(),
            max_messages: max_expired_requeues,
            requeued_at_epoch_ms: now_epoch_ms,
            requeued_messages,
        },
        claim,
    })
}

pub fn build_redis_reliable_queue_failure_plan(
    names: &RedisReliableQueueNames,
    lease: ReliableQueueLease,
    error: &str,
    now_epoch_ms: i64,
    retry_delay_ms: i64,
) -> Result<RedisReliableQueueFailurePlan, RedisReliableQueueError> {
    validate_queue_names(names)?;
    let disposition = handle_reliable_queue_failure(lease, error, now_epoch_ms, retry_delay_ms)
        .map_err(redis_error_for_reliable_queue_lease_error)?;
    match disposition {
        ReliableQueueFailureDisposition::Retry {
            message,
            retry_at_epoch_ms,
            failure_reason,
        } => Ok(RedisReliableQueueFailurePlan::Retry(
            RedisReliableQueueRetryPlan {
                queue_name: names.ready_queue_name.clone(),
                serialized_message: serde_json::to_string(&message)?,
                retry_at_epoch_ms,
                failure_reason,
            },
        )),
        ReliableQueueFailureDisposition::DeadLetter(dead_letter) => Ok(
            RedisReliableQueueFailurePlan::DeadLetter(RedisReliableQueueDeadLetterPlan {
                queue_name: names.dead_letter_queue_name.clone(),
                serialized_dead_letter: serde_json::to_string(&dead_letter)?,
                dead_letter,
            }),
        ),
    }
}

pub fn build_redis_reliable_queue_expired_requeue_plan(
    names: &RedisReliableQueueNames,
    serialized_message: String,
    now_epoch_ms: i64,
) -> Result<RedisReliableQueueExpiredRequeuePlan, RedisReliableQueueError> {
    validate_queue_names(names)?;
    Ok(RedisReliableQueueExpiredRequeuePlan {
        processing_queue_name: names.processing_queue_name.clone(),
        ready_queue_name: names.ready_queue_name.clone(),
        processing_deadline_set_name: names.processing_deadline_set_name.clone(),
        serialized_message,
        requeued_at_epoch_ms: now_epoch_ms,
    })
}

pub fn build_redis_reliable_queue_depths(
    names: &RedisReliableQueueNames,
    ready_depth: i64,
    processing_depth: i64,
    processing_deadline_depth: i64,
    dead_letter_depth: i64,
    observed_at_epoch_ms: i64,
) -> Result<RedisReliableQueueDepths, RedisReliableQueueError> {
    validate_queue_names(names)?;
    validate_queue_depth(ready_depth)?;
    validate_queue_depth(processing_depth)?;
    validate_queue_depth(processing_deadline_depth)?;
    validate_queue_depth(dead_letter_depth)?;
    Ok(RedisReliableQueueDepths {
        ready_queue_name: names.ready_queue_name.clone(),
        processing_queue_name: names.processing_queue_name.clone(),
        processing_deadline_set_name: names.processing_deadline_set_name.clone(),
        dead_letter_queue_name: names.dead_letter_queue_name.clone(),
        ready_depth,
        processing_depth,
        processing_deadline_depth,
        dead_letter_depth,
        observed_at_epoch_ms,
    })
}

pub fn build_redis_reliable_queue_invalid_dead_letter_plan(
    names: &RedisReliableQueueNames,
    lease: &RedisReliableQueueInvalidProcessingLease,
    now_epoch_ms: i64,
) -> Result<RedisReliableQueueInvalidDeadLetterPlan, RedisReliableQueueError> {
    validate_queue_names(names)?;
    let task_name = serde_json::from_str::<serde_json::Value>(&lease.serialized_processing_payload)
        .ok()
        .and_then(|payload| {
            payload
                .get("task_name")
                .and_then(serde_json::Value::as_str)
                .map(str::to_string)
        });
    let dead_letter = RedisReliableQueueInvalidDeadLetter {
        task_name,
        raw_payload: lease.serialized_processing_payload.clone(),
        error: lease.error.chars().take(500).collect(),
        failed_at_epoch_ms: now_epoch_ms,
    };
    Ok(RedisReliableQueueInvalidDeadLetterPlan {
        queue_name: names.dead_letter_queue_name.clone(),
        serialized_dead_letter: serde_json::to_string(&dead_letter)?,
        dead_letter,
    })
}

pub fn build_redis_reliable_queue_ack(
    lease: &ReliableQueueLease,
) -> Result<ReliableQueueAck, RedisReliableQueueError> {
    acknowledge_reliable_queue_message(lease).map_err(redis_error_for_reliable_queue_lease_error)
}

pub fn build_redis_reliable_queue_ack_at(
    lease: &ReliableQueueLease,
    now_epoch_ms: i64,
) -> Result<ReliableQueueAck, RedisReliableQueueError> {
    acknowledge_reliable_queue_message_at(lease, now_epoch_ms)
        .map_err(redis_error_for_reliable_queue_lease_error)
}

pub fn validate_ack_matches_lease(
    lease: &ReliableQueueLease,
    ack: &ReliableQueueAck,
) -> Result<(), RedisReliableQueueError> {
    if ack.message_id != lease.message.id {
        return Err(RedisReliableQueueError::AckMessageMismatch);
    }
    if ack.processing_key != lease.processing_key {
        return Err(RedisReliableQueueError::AckProcessingKeyMismatch);
    }
    Ok(())
}

fn normalize_reliable_queue_domain(domain: &str) -> String {
    let mut normalized = String::new();
    let mut last_was_separator = false;

    for character in domain.trim().chars() {
        if character.is_ascii_alphanumeric() {
            normalized.push(character.to_ascii_lowercase());
            last_was_separator = false;
        } else if !last_was_separator && !normalized.is_empty() {
            normalized.push('-');
            last_was_separator = true;
        }
    }

    let normalized = normalized.trim_end_matches('-').to_string();
    if normalized.is_empty() {
        "unknown".to_string()
    } else {
        normalized
    }
}

pub fn validate_redis_reliable_queue_names(
    names: &RedisReliableQueueNames,
) -> Result<(), RedisReliableQueueError> {
    validate_queue_names(names)
}

pub fn validate_redis_reliable_queue_processing_key(
    processing_key: &str,
) -> Result<(), RedisReliableQueueError> {
    validate_processing_key(processing_key)
}

fn validate_queue_names(names: &RedisReliableQueueNames) -> Result<(), RedisReliableQueueError> {
    let raw_queue_names = [
        names.ready_queue_name.as_str(),
        names.processing_queue_name.as_str(),
        names.processing_deadline_set_name.as_str(),
        names.dead_letter_queue_name.as_str(),
    ];
    let queue_names = raw_queue_names.map(str::trim);
    if queue_names.iter().any(|name| name.is_empty()) {
        return Err(RedisReliableQueueError::EmptyQueueName);
    }
    if raw_queue_names
        .iter()
        .zip(queue_names.iter())
        .any(|(raw, trimmed)| raw != trimmed)
    {
        return Err(RedisReliableQueueError::NonCanonicalQueueName);
    }
    if queue_names
        .iter()
        .any(|queue_name| !has_queue_identity_material(queue_name))
    {
        return Err(RedisReliableQueueError::NonCanonicalQueueName);
    }
    for (index, queue_name) in queue_names.iter().enumerate() {
        if queue_names[index + 1..].contains(queue_name) {
            return Err(RedisReliableQueueError::DuplicateQueueName);
        }
    }
    Ok(())
}

fn validate_processing_key(processing_key: &str) -> Result<(), RedisReliableQueueError> {
    if processing_key.trim().is_empty() {
        return Err(RedisReliableQueueError::EmptyProcessingKey);
    }
    if processing_key != processing_key.trim() {
        return Err(RedisReliableQueueError::NonCanonicalProcessingKey);
    }
    if !has_queue_identity_material(processing_key) {
        return Err(RedisReliableQueueError::NonCanonicalProcessingKey);
    }
    Ok(())
}

fn has_queue_identity_material(value: &str) -> bool {
    value
        .chars()
        .any(|character| character.is_ascii_alphanumeric())
}

fn validate_queue_depth(depth: i64) -> Result<(), RedisReliableQueueError> {
    if depth < 0 {
        return Err(RedisReliableQueueError::NegativeQueueDepth);
    }
    Ok(())
}

fn redis_error_for_reliable_queue_claim_error(
    error: crate::reliable_queue::ReliableQueueClaimError,
) -> RedisReliableQueueError {
    match error {
        crate::reliable_queue::ReliableQueueClaimError::EmptyProcessingKey => {
            RedisReliableQueueError::EmptyProcessingKey
        }
        crate::reliable_queue::ReliableQueueClaimError::NonCanonicalProcessingKey => {
            RedisReliableQueueError::NonCanonicalProcessingKey
        }
    }
}

fn redis_error_for_reliable_queue_lease_error(
    error: crate::reliable_queue::ReliableQueueLeaseError,
) -> RedisReliableQueueError {
    match error {
        crate::reliable_queue::ReliableQueueLeaseError::EmptyProcessingKey => {
            RedisReliableQueueError::EmptyProcessingKey
        }
        crate::reliable_queue::ReliableQueueLeaseError::NonCanonicalProcessingKey => {
            RedisReliableQueueError::NonCanonicalProcessingKey
        }
        crate::reliable_queue::ReliableQueueLeaseError::UnclaimedMessage => {
            RedisReliableQueueError::InvalidLeaseState
        }
        crate::reliable_queue::ReliableQueueLeaseError::ExpiredLease => {
            RedisReliableQueueError::ExpiredLease
        }
        crate::reliable_queue::ReliableQueueLeaseError::EmptyFailureReason => {
            RedisReliableQueueError::EmptyFailureReason
        }
        crate::reliable_queue::ReliableQueueLeaseError::NonCanonicalFailureReason => {
            RedisReliableQueueError::NonCanonicalFailureReason
        }
    }
}

fn validate_expired_requeue_plan_matches_names(
    names: &RedisReliableQueueNames,
    plan: &RedisReliableQueueExpiredRequeuePlan,
) -> Result<(), RedisReliableQueueError> {
    if plan.processing_queue_name != names.processing_queue_name
        || plan.ready_queue_name != names.ready_queue_name
        || plan.processing_deadline_set_name != names.processing_deadline_set_name
    {
        return Err(RedisReliableQueueError::ExpiredRequeueQueueMismatch);
    }
    Ok(())
}

fn validate_claim_plan_matches_names(
    names: &RedisReliableQueueNames,
    plan: &RedisReliableQueueClaimPlan,
) -> Result<(), RedisReliableQueueError> {
    if plan.source_queue_name != names.ready_queue_name
        || plan.processing_queue_name != names.processing_queue_name
    {
        return Err(RedisReliableQueueError::ClaimQueueMismatch);
    }
    Ok(())
}

fn serialized_processing_message_for_lease(
    lease: &ReliableQueueLease,
) -> Result<String, RedisReliableQueueError> {
    let mut message = lease.message.clone();
    message.attempts = message
        .attempts
        .checked_sub(1)
        .ok_or(RedisReliableQueueError::InvalidLeaseState)?;
    Ok(serde_json::to_string(&message)?)
}

#[cfg(test)]
mod tests {
    use serde_json::json;

    use super::{
        CLAIM_AVAILABLE_MESSAGE_SCRIPT, REMOVE_AND_PUSH_PROCESSING_MESSAGE_SCRIPT,
        REMOVE_PROCESSING_MESSAGE_SCRIPT, REQUEUE_EXPIRED_PROCESSING_MESSAGE_SCRIPT,
        RedisReliableQueueDepths, RedisReliableQueueError, RedisReliableQueueExpiredRequeueBatch,
        RedisReliableQueueFailurePlan, RedisReliableQueueInvalidDeadLetter,
        RedisReliableQueueInvalidProcessingLease, RedisReliableQueueNames,
        build_redis_reliable_queue_ack, build_redis_reliable_queue_ack_at,
        build_redis_reliable_queue_claim_cycle_plan, build_redis_reliable_queue_claim_plan,
        build_redis_reliable_queue_depths, build_redis_reliable_queue_enqueue_plan,
        build_redis_reliable_queue_expired_requeue_plan, build_redis_reliable_queue_failure_plan,
        build_redis_reliable_queue_invalid_dead_letter_plan, default_redis_reliable_queue_names,
        normalize_reliable_queue_domain, serialized_processing_message_for_lease,
        validate_ack_matches_lease,
    };
    use crate::reliable_queue::{build_reliable_queue_message, claim_reliable_queue_message};

    #[test]
    fn reliable_queue_redis_domain_normalization_collapses_separator_runs() {
        assert_eq!(
            normalize_reliable_queue_domain("  Export / Artifact :: Execute  "),
            "export-artifact-execute"
        );
        assert_eq!(normalize_reliable_queue_domain("***"), "unknown");
    }

    #[test]
    fn reliable_queue_redis_names_are_domain_scoped() {
        let names = default_redis_reliable_queue_names("Export Artifact Execute");

        assert_eq!(
            names.ready_queue_name,
            "rust-reliable:export-artifact-execute:ready"
        );
        assert_eq!(
            names.processing_queue_name,
            "rust-reliable:export-artifact-execute:processing"
        );
        assert_eq!(
            names.processing_deadline_set_name,
            "rust-reliable:export-artifact-execute:processing-deadline"
        );
        assert_eq!(
            names.dead_letter_queue_name,
            "rust-reliable:export-artifact-execute:dead-letter"
        );
    }

    #[test]
    fn reliable_queue_redis_rejects_overlapping_runtime_lanes() {
        let duplicate_ready_processing = RedisReliableQueueNames {
            ready_queue_name: "rust-backup-artifact".to_string(),
            processing_queue_name: "rust-backup-artifact".to_string(),
            processing_deadline_set_name: "rust-backup-artifact-processing-deadline".to_string(),
            dead_letter_queue_name: "rust-backup-artifact-dead-letter".to_string(),
        };
        let message = build_reliable_queue_message(
            "backup_artifact_execute",
            "rust.backup.execute",
            "job:789:2026-06-07",
            json!({"job_id":"789"}),
            3,
            1000,
        )
        .expect("message should build");

        assert!(matches!(
            build_redis_reliable_queue_enqueue_plan(&duplicate_ready_processing, &message),
            Err(RedisReliableQueueError::DuplicateQueueName)
        ));

        let duplicate_deadline_dead_letter = RedisReliableQueueNames {
            ready_queue_name: "rust-restore-artifact".to_string(),
            processing_queue_name: "rust-restore-artifact-processing".to_string(),
            processing_deadline_set_name: "rust-restore-artifact-dead-letter".to_string(),
            dead_letter_queue_name: "rust-restore-artifact-dead-letter".to_string(),
        };

        assert!(matches!(
            build_redis_reliable_queue_depths(&duplicate_deadline_dead_letter, 0, 0, 0, 0, 1000),
            Err(RedisReliableQueueError::DuplicateQueueName)
        ));
    }

    #[test]
    fn reliable_queue_redis_rejects_noncanonical_queue_names() {
        let names = RedisReliableQueueNames {
            ready_queue_name: " rust-backup-artifact ".to_string(),
            processing_queue_name: "rust-backup-artifact-processing".to_string(),
            processing_deadline_set_name: "rust-backup-artifact-processing-deadline".to_string(),
            dead_letter_queue_name: "rust-backup-artifact-dead-letter".to_string(),
        };
        let message = build_reliable_queue_message(
            "backup_artifact_execute",
            "rust.backup.execute",
            "job:noncanonical",
            json!({"job_id":"noncanonical"}),
            3,
            1000,
        )
        .expect("message should build");

        assert!(matches!(
            build_redis_reliable_queue_enqueue_plan(&names, &message),
            Err(RedisReliableQueueError::NonCanonicalQueueName)
        ));

        let separator_only_names = RedisReliableQueueNames {
            ready_queue_name: ":::".to_string(),
            processing_queue_name: "rust-backup-artifact-processing".to_string(),
            processing_deadline_set_name: "rust-backup-artifact-processing-deadline".to_string(),
            dead_letter_queue_name: "rust-backup-artifact-dead-letter".to_string(),
        };
        assert!(matches!(
            build_redis_reliable_queue_enqueue_plan(&separator_only_names, &message),
            Err(RedisReliableQueueError::NonCanonicalQueueName)
        ));
    }

    #[test]
    fn reliable_queue_redis_enqueue_plan_targets_ready_queue_without_claiming() {
        let names = default_redis_reliable_queue_names("backup_artifact_execute");
        let message = build_reliable_queue_message(
            "backup_artifact_execute",
            "rust.backup.execute",
            "job:789:2026-05-22",
            json!({"job_id":"789"}),
            3,
            1000,
        )
        .expect("message should build");

        let plan = build_redis_reliable_queue_enqueue_plan(&names, &message).expect("enqueue plan");

        assert_eq!(plan.queue_name, names.ready_queue_name);
        assert_eq!(plan.message, message);
        assert_eq!(
            serde_json::from_str::<crate::reliable_queue::ReliableQueueMessage>(
                &plan.serialized_message
            )
            .expect("serialized enqueue payload should parse"),
            plan.message
        );
        assert_eq!(plan.message.attempts, 0);
    }

    #[test]
    fn reliable_queue_redis_claim_plan_increments_attempts_and_keeps_processing_payload() {
        let names = default_redis_reliable_queue_names("backup_artifact_execute");
        let message = build_reliable_queue_message(
            "backup_artifact_execute",
            "rust.backup.execute",
            "job:789:2026-05-22",
            json!({"job_id":"789"}),
            3,
            1000,
        )
        .expect("message should build");
        let serialized = serde_json::to_string(&message).expect("message should serialize");

        let plan = build_redis_reliable_queue_claim_plan(
            &names,
            serialized.clone(),
            "backup-worker-1",
            2000,
            30_000,
        )
        .expect("claim plan should build");

        assert_eq!(plan.source_queue_name, names.ready_queue_name);
        assert_eq!(plan.processing_queue_name, names.processing_queue_name);
        assert_eq!(plan.serialized_message, serialized);
        assert_eq!(plan.processing_key, "backup-worker-1");
        assert_eq!(plan.lease.message.attempts, 1);
        assert_eq!(plan.lease.leased_until_epoch_ms, 32_000);
    }

    #[test]
    fn reliable_queue_redis_rejects_noncanonical_processing_keys() {
        let names = default_redis_reliable_queue_names("backup_artifact_execute");
        let message = build_reliable_queue_message(
            "backup_artifact_execute",
            "rust.backup.execute",
            "job:noncanonical-processing-key",
            json!({"job_id":"noncanonical-processing-key"}),
            3,
            1000,
        )
        .expect("message should build");
        let serialized = serde_json::to_string(&message).expect("message should serialize");

        assert!(matches!(
            build_redis_reliable_queue_claim_plan(&names, serialized.clone(), ":::", 2000, 30_000,),
            Err(RedisReliableQueueError::NonCanonicalProcessingKey)
        ));
        assert!(matches!(
            build_redis_reliable_queue_claim_plan(
                &names,
                serialized,
                " backup-worker-1 ",
                2000,
                30_000,
            ),
            Err(RedisReliableQueueError::NonCanonicalProcessingKey)
        ));
        assert!(matches!(
            build_redis_reliable_queue_claim_cycle_plan(
                &names,
                ":::",
                2000,
                30_000,
                1,
                vec![],
                None
            ),
            Err(RedisReliableQueueError::NonCanonicalProcessingKey)
        ));
    }

    #[test]
    fn reliable_queue_redis_claim_script_respects_message_availability() {
        assert!(CLAIM_AVAILABLE_MESSAGE_SCRIPT.contains("LINDEX"));
        assert!(CLAIM_AVAILABLE_MESSAGE_SCRIPT.contains("pcall(cjson.decode"));
        assert!(CLAIM_AVAILABLE_MESSAGE_SCRIPT.contains("available_at_epoch_ms"));
        assert!(CLAIM_AVAILABLE_MESSAGE_SCRIPT.contains("or 0"));
        assert!(CLAIM_AVAILABLE_MESSAGE_SCRIPT.contains("return nil"));
        assert!(CLAIM_AVAILABLE_MESSAGE_SCRIPT.contains("RPOPLPUSH"));
        assert!(CLAIM_AVAILABLE_MESSAGE_SCRIPT.contains("ZADD"));
        assert!(CLAIM_AVAILABLE_MESSAGE_SCRIPT.contains("ARGV[2]"));
    }

    #[test]
    fn reliable_queue_redis_removal_scripts_clear_processing_deadline_index() {
        assert!(REMOVE_PROCESSING_MESSAGE_SCRIPT.contains("LREM"));
        assert!(REMOVE_PROCESSING_MESSAGE_SCRIPT.contains("ZREM"));
        assert!(REMOVE_AND_PUSH_PROCESSING_MESSAGE_SCRIPT.contains("LREM"));
        assert!(REMOVE_AND_PUSH_PROCESSING_MESSAGE_SCRIPT.contains("ZREM"));
        assert!(REMOVE_AND_PUSH_PROCESSING_MESSAGE_SCRIPT.contains("LPUSH"));
    }

    #[test]
    fn reliable_queue_redis_expired_requeue_script_uses_deadline_index() {
        assert!(REQUEUE_EXPIRED_PROCESSING_MESSAGE_SCRIPT.contains("ZRANGEBYSCORE"));
        assert!(REQUEUE_EXPIRED_PROCESSING_MESSAGE_SCRIPT.contains("LREM"));
        assert!(REQUEUE_EXPIRED_PROCESSING_MESSAGE_SCRIPT.contains("ZREM"));
        assert!(REQUEUE_EXPIRED_PROCESSING_MESSAGE_SCRIPT.contains("LPUSH"));
        assert!(REQUEUE_EXPIRED_PROCESSING_MESSAGE_SCRIPT.contains("ARGV[1]"));
    }

    #[test]
    fn reliable_queue_redis_expired_requeue_plan_names_ready_and_processing_lanes() {
        let names = default_redis_reliable_queue_names("restore_artifact_execute");
        let plan = build_redis_reliable_queue_expired_requeue_plan(
            &names,
            r#"{"task_name":"rust.restore.execute"}"#.to_string(),
            44_000,
        )
        .expect("expired requeue plan should build");

        assert_eq!(plan.processing_queue_name, names.processing_queue_name);
        assert_eq!(plan.ready_queue_name, names.ready_queue_name);
        assert_eq!(
            plan.processing_deadline_set_name,
            names.processing_deadline_set_name
        );
        assert_eq!(plan.requeued_at_epoch_ms, 44_000);
    }

    #[test]
    fn reliable_queue_redis_expired_requeue_batch_keeps_limit_and_messages() {
        let names = default_redis_reliable_queue_names("backup_artifact_execute");
        let plan = build_redis_reliable_queue_expired_requeue_plan(
            &names,
            r#"{"task_name":"rust.backup.execute"}"#.to_string(),
            45_000,
        )
        .expect("expired requeue plan should build");
        let batch = RedisReliableQueueExpiredRequeueBatch {
            processing_queue_name: names.processing_queue_name.clone(),
            ready_queue_name: names.ready_queue_name.clone(),
            processing_deadline_set_name: names.processing_deadline_set_name.clone(),
            max_messages: 25,
            requeued_at_epoch_ms: 45_000,
            requeued_messages: vec![plan.clone()],
        };

        assert_eq!(batch.processing_queue_name, names.processing_queue_name);
        assert_eq!(batch.ready_queue_name, names.ready_queue_name);
        assert_eq!(batch.max_messages, 25);
        assert_eq!(batch.requeued_at_epoch_ms, 45_000);
        assert_eq!(batch.requeued_messages, vec![plan]);
    }

    #[test]
    fn reliable_queue_redis_claim_cycle_records_expired_requeue_before_claim() {
        let names = default_redis_reliable_queue_names("export_artifact_execute");
        let expired = build_redis_reliable_queue_expired_requeue_plan(
            &names,
            r#"{"task_name":"rust.export.execute","idempotency_key":"expired"}"#.to_string(),
            50_000,
        )
        .expect("expired requeue plan should build");
        let message = build_reliable_queue_message(
            "export_artifact_execute",
            "rust.export.execute",
            "job:claim-cycle",
            json!({"job_id":"claim-cycle"}),
            3,
            49_000,
        )
        .expect("message should build");
        let serialized = serde_json::to_string(&message).expect("message should serialize");
        let claim = build_redis_reliable_queue_claim_plan(
            &names,
            serialized,
            "export-worker-claim-cycle",
            50_000,
            30_000,
        )
        .expect("claim plan should build");

        let cycle = build_redis_reliable_queue_claim_cycle_plan(
            &names,
            "export-worker-claim-cycle",
            50_000,
            30_000,
            16,
            vec![expired.clone()],
            Some(claim.clone()),
        )
        .expect("claim cycle should build");

        assert_eq!(cycle.processing_key, "export-worker-claim-cycle");
        assert_eq!(cycle.claimed_at_epoch_ms, 50_000);
        assert_eq!(cycle.visibility_timeout_ms, 30_000);
        assert_eq!(cycle.max_expired_requeues, 16);
        assert_eq!(cycle.expired_requeue_batch.max_messages, 16);
        assert_eq!(cycle.expired_requeue_batch.requeued_at_epoch_ms, 50_000);
        assert_eq!(cycle.expired_requeue_batch.requeued_messages, vec![expired]);
        assert_eq!(cycle.claim, Some(claim));
    }

    #[test]
    fn reliable_queue_redis_claim_cycle_rejects_mismatched_requeue_or_claim_lanes() {
        let names = default_redis_reliable_queue_names("backup_artifact_execute");
        let other_names = default_redis_reliable_queue_names("restore_artifact_execute");
        let other_expired = build_redis_reliable_queue_expired_requeue_plan(
            &other_names,
            r#"{"task_name":"rust.restore.execute"}"#.to_string(),
            51_000,
        )
        .expect("expired requeue plan should build");

        assert!(matches!(
            build_redis_reliable_queue_claim_cycle_plan(
                &names,
                "backup-worker-claim-cycle",
                51_000,
                30_000,
                1,
                vec![other_expired],
                None,
            ),
            Err(RedisReliableQueueError::ExpiredRequeueQueueMismatch)
        ));

        let message = build_reliable_queue_message(
            "restore_artifact_execute",
            "rust.restore.execute",
            "job:mismatched-claim",
            json!({"job_id":"mismatched-claim"}),
            3,
            50_000,
        )
        .expect("message should build");
        let claim = build_redis_reliable_queue_claim_plan(
            &other_names,
            serde_json::to_string(&message).expect("message should serialize"),
            "backup-worker-claim-cycle",
            51_000,
            30_000,
        )
        .expect("claim plan should build");

        assert!(matches!(
            build_redis_reliable_queue_claim_cycle_plan(
                &names,
                "backup-worker-claim-cycle",
                51_000,
                30_000,
                1,
                Vec::new(),
                Some(claim),
            ),
            Err(RedisReliableQueueError::ClaimQueueMismatch)
        ));
    }

    #[test]
    fn reliable_queue_redis_depths_name_every_runtime_lane() {
        let names = default_redis_reliable_queue_names("backup_artifact_execute");
        let depths = build_redis_reliable_queue_depths(&names, 7, 3, 2, 1, 46_000)
            .expect("depth snapshot should build");

        assert_eq!(
            depths,
            RedisReliableQueueDepths {
                ready_queue_name: names.ready_queue_name,
                processing_queue_name: names.processing_queue_name,
                processing_deadline_set_name: names.processing_deadline_set_name,
                dead_letter_queue_name: names.dead_letter_queue_name,
                ready_depth: 7,
                processing_depth: 3,
                processing_deadline_depth: 2,
                dead_letter_depth: 1,
                observed_at_epoch_ms: 46_000,
            }
        );
    }

    #[test]
    fn reliable_queue_redis_rejects_negative_depth_observations() {
        let names = default_redis_reliable_queue_names("backup_artifact_execute");

        for depths in [(-1, 0, 0, 0), (0, -1, 0, 0), (0, 0, -1, 0), (0, 0, 0, -1)] {
            assert!(matches!(
                build_redis_reliable_queue_depths(
                    &names, depths.0, depths.1, depths.2, depths.3, 46_000
                ),
                Err(RedisReliableQueueError::NegativeQueueDepth)
            ));
        }
    }

    #[test]
    fn reliable_queue_redis_invalid_dead_letter_keeps_raw_payload_and_task_name() {
        let names = default_redis_reliable_queue_names("export_artifact_execute");
        let lease = RedisReliableQueueInvalidProcessingLease {
            serialized_processing_payload: r#"{"task_name":"rust.export.execute","broken":true}"#
                .to_string(),
            error: "unexpected export payload shape".to_string(),
        };

        let plan = build_redis_reliable_queue_invalid_dead_letter_plan(&names, &lease, 42_000)
            .expect("invalid dead-letter plan should build");
        let dead_letter: RedisReliableQueueInvalidDeadLetter =
            serde_json::from_str(&plan.serialized_dead_letter).expect("dead-letter should parse");

        assert_eq!(plan.queue_name, names.dead_letter_queue_name);
        assert_eq!(
            dead_letter.task_name.as_deref(),
            Some("rust.export.execute")
        );
        assert_eq!(dead_letter.raw_payload, lease.serialized_processing_payload);
        assert_eq!(dead_letter.error, "unexpected export payload shape");
        assert_eq!(dead_letter.failed_at_epoch_ms, 42_000);
    }

    #[test]
    fn reliable_queue_redis_invalid_dead_letter_handles_malformed_json() {
        let names = default_redis_reliable_queue_names("backup_artifact_execute");
        let lease = RedisReliableQueueInvalidProcessingLease {
            serialized_processing_payload: "{not-json".to_string(),
            error: "backup payload failed to parse".to_string(),
        };

        let plan = build_redis_reliable_queue_invalid_dead_letter_plan(&names, &lease, 43_000)
            .expect("invalid dead-letter plan should build");
        let dead_letter: RedisReliableQueueInvalidDeadLetter =
            serde_json::from_str(&plan.serialized_dead_letter).expect("dead-letter should parse");

        assert_eq!(dead_letter.task_name, None);
        assert_eq!(dead_letter.raw_payload, "{not-json");
        assert_eq!(dead_letter.error, "backup payload failed to parse");
        assert_eq!(dead_letter.failed_at_epoch_ms, 43_000);
    }

    #[test]
    fn reliable_queue_redis_ack_requires_matching_message_and_worker() {
        let message = build_reliable_queue_message(
            "export_artifact_execute",
            "rust.export.execute",
            "job:456",
            json!({"job_id":"456"}),
            2,
            1000,
        )
        .expect("message should build");
        let lease = claim_reliable_queue_message(message.clone(), "export-worker-1", 1000, 10_000)
            .expect("canonical processing key should claim");
        let ack = build_redis_reliable_queue_ack(&lease).expect("claimed lease should ack");

        validate_ack_matches_lease(&lease, &ack).expect("ack should match");

        let other = claim_reliable_queue_message(message, "export-worker-2", 1000, 10_000)
            .expect("canonical processing key should claim");
        assert!(matches!(
            validate_ack_matches_lease(&other, &ack),
            Err(RedisReliableQueueError::AckProcessingKeyMismatch)
        ));
    }

    #[test]
    fn reliable_queue_redis_timed_ack_and_failure_reject_expired_lease() {
        let names = default_redis_reliable_queue_names("backup_artifact_execute");
        let message = build_reliable_queue_message(
            "backup_artifact_execute",
            "rust.backup.execute",
            "job:expired-redis-lease",
            json!({"job_id":"expired-redis-lease"}),
            3,
            1000,
        )
        .expect("message should build");
        let lease = claim_reliable_queue_message(message, "backup-worker-1", 2000, 10_000)
            .expect("canonical processing key should claim");

        build_redis_reliable_queue_ack_at(&lease, 11_999).expect("lease should still ack");
        assert!(matches!(
            build_redis_reliable_queue_ack_at(&lease, 12_000),
            Err(RedisReliableQueueError::ExpiredLease)
        ));
        assert!(matches!(
            build_redis_reliable_queue_failure_plan(&names, lease, "stale-worker", 12_000, 5_000),
            Err(RedisReliableQueueError::ExpiredLease)
        ));
    }

    #[test]
    fn reliable_queue_redis_reconstructs_processing_payload_from_lease() {
        let message = build_reliable_queue_message(
            "export_artifact_execute",
            "rust.export.execute",
            "job:456",
            json!({"job_id":"456"}),
            2,
            1000,
        )
        .expect("message should build");
        let serialized = serde_json::to_string(&message).expect("message should serialize");
        let lease = claim_reliable_queue_message(message, "export-worker-1", 1000, 10_000)
            .expect("canonical processing key should claim");

        let reconstructed =
            serialized_processing_message_for_lease(&lease).expect("lease should reconstruct");

        assert_eq!(reconstructed, serialized);
    }

    #[test]
    fn reliable_queue_redis_failure_plan_rejects_blank_or_noncanonical_reason() {
        let names = default_redis_reliable_queue_names("export_artifact_execute");
        let message = build_reliable_queue_message(
            "export_artifact_execute",
            "rust.export.execute",
            "job:failure-plan-reason",
            json!({"job_id":"failure-plan-reason"}),
            2,
            1000,
        )
        .expect("message should build");
        let blank_reason_lease =
            claim_reliable_queue_message(message.clone(), "export-worker-1", 1000, 10_000)
                .expect("canonical processing key should claim");
        let spaced_reason_lease =
            claim_reliable_queue_message(message, "export-worker-1", 1000, 10_000)
                .expect("canonical processing key should claim");

        assert!(matches!(
            build_redis_reliable_queue_failure_plan(&names, blank_reason_lease, "", 2000, 5_000),
            Err(RedisReliableQueueError::EmptyFailureReason)
        ));
        assert!(matches!(
            build_redis_reliable_queue_failure_plan(
                &names,
                spaced_reason_lease,
                " transient ",
                2000,
                5_000,
            ),
            Err(RedisReliableQueueError::NonCanonicalFailureReason)
        ));
    }

    #[test]
    fn reliable_queue_redis_failure_plan_requeues_then_dead_letters() {
        let names = default_redis_reliable_queue_names("maintenance_error_log_cleanup");
        let message = build_reliable_queue_message(
            "maintenance_error_log_cleanup",
            "rust.maintenance.error_log_cleanup.execute",
            "maintenance_error_log_cleanup:30:1779380000",
            json!({"retention_days":30}),
            2,
            1000,
        )
        .expect("message should build");
        let lease = claim_reliable_queue_message(message, "maintenance-worker-1", 1000, 10_000)
            .expect("canonical processing key should claim");

        let retry =
            build_redis_reliable_queue_failure_plan(&names, lease, "transient", 2000, 5_000)
                .expect("failure plan should build");
        let retry_message = match retry {
            RedisReliableQueueFailurePlan::Retry(retry) => {
                assert_eq!(retry.queue_name, names.ready_queue_name);
                assert_eq!(retry.retry_at_epoch_ms, 7000);
                assert_eq!(retry.failure_reason, "transient");
                serde_json::from_str(&retry.serialized_message).expect("retry message should parse")
            }
            RedisReliableQueueFailurePlan::DeadLetter(_) => panic!("first failure should retry"),
        };

        let second_lease =
            claim_reliable_queue_message(retry_message, "maintenance-worker-1", 7000, 10_000);
        let second_lease = second_lease.expect("canonical processing key should claim");
        let dead =
            build_redis_reliable_queue_failure_plan(&names, second_lease, "permanent", 8000, 5_000)
                .expect("dead-letter plan should build");

        match dead {
            RedisReliableQueueFailurePlan::DeadLetter(dead) => {
                assert_eq!(dead.queue_name, names.dead_letter_queue_name);
                assert_eq!(dead.dead_letter.error, "permanent");
                assert_eq!(dead.dead_letter.failed_at_epoch_ms, 8000);
                assert_eq!(dead.dead_letter.message.attempts, 2);
                assert!(dead.serialized_dead_letter.contains("permanent"));
            }
            RedisReliableQueueFailurePlan::Retry(_) => panic!("second failure should dead-letter"),
        }
    }
}
