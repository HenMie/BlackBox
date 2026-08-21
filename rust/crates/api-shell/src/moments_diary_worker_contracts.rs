use chrono::NaiveDate;
use serde::{Deserialize, Serialize};
use uuid::Uuid;

use crate::reliable_queue::{
    ReliableQueueAck, ReliableQueueBuildError, ReliableQueueLease, ReliableQueueMessage,
    build_reliable_queue_message,
};
use crate::reliable_queue_redis::{
    RedisReliableQueueClaimCyclePlan, RedisReliableQueueEnqueuePlan,
    RedisReliableQueueExpiredRequeuePlan, RedisReliableQueueFailurePlan, RedisReliableQueueNames,
    build_redis_reliable_queue_ack, build_redis_reliable_queue_enqueue_plan,
    build_redis_reliable_queue_failure_plan, validate_redis_reliable_queue_processing_key,
};

pub const MOMENTS_WORKER_DOMAIN: &str = "moments_publish_ai_reply";
pub const DIARY_GENERATION_WORKER_DOMAIN: &str = "diary_generation";
pub const MOMENT_PUBLISH_EXECUTE_TASK_NAME: &str = "rust.moments.publish.execute";
pub const MOMENT_AI_REPLY_EXECUTE_TASK_NAME: &str = "rust.moments.ai_reply.execute";
pub const DIARY_GENERATION_EXECUTE_TASK_NAME: &str = "rust.diary.generate.execute";
pub const MOMENT_PUBLISH_STATUS_CLOSEOUT_OWNER: &str = "blackbox-worker";
pub const MOMENT_AI_REPLY_STATUS_CLOSEOUT_OWNER: &str = "blackbox-worker";
pub const DIARY_GENERATION_STATUS_CLOSEOUT_OWNER: &str = "blackbox-worker";
pub const MOMENTS_WORKER_QUEUE_NAME: &str = "rust-moments-worker";
pub const MOMENTS_WORKER_DEAD_LETTER_QUEUE_NAME: &str = "rust-moments-worker-dead-letter";
pub const DIARY_WORKER_QUEUE_NAME: &str = "rust-diary-worker";
pub const DIARY_WORKER_DEAD_LETTER_QUEUE_NAME: &str = "rust-diary-worker-dead-letter";
pub const MOMENTS_DIARY_WORKER_MAX_ATTEMPTS: u32 = 3;
pub const MOMENTS_DIARY_WORKER_VISIBILITY_TIMEOUT_MS: i64 = 300_000;
pub const MOMENTS_DIARY_WORKER_RETRY_DELAY_MS: i64 = 60_000;
pub const MOMENTS_DIARY_WORKER_LAST_ERROR_MAX_CHARS: usize = 500;
pub const MOMENTS_DIARY_WORKER_CONTRACT_STOP_LINE: &str = "Moments and diary jobs use the Rust reliable queue with lease, retry, and dead-letter semantics.";

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case")]
pub enum MomentsDiaryWorkerExecuteTask {
    MomentPublish {
        user_id: Uuid,
        character_id: Uuid,
        trigger_type: String,
        request_key: String,
    },
    MomentAiReply {
        user_id: Uuid,
        character_id: Uuid,
        moment_id: Uuid,
        interaction_id: Uuid,
        moment_content: String,
        user_comment: String,
    },
    DiaryGenerate {
        user_id: Uuid,
        character_id: Uuid,
        target_date: String,
    },
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MomentsDiaryWorkerRuntimeMessagePlan {
    pub domain: &'static str,
    pub queue_name: &'static str,
    pub dead_letter_queue_name: &'static str,
    pub task_name: &'static str,
    pub idempotency_key: String,
    pub max_attempts: u32,
    pub visibility_timeout_ms: i64,
    pub retry_delay_ms: i64,
    pub status_closeout_owner: &'static str,
    pub payload: MomentsDiaryWorkerExecuteTask,
    pub stop_line: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MomentsDiaryWorkerTaskEnvelope {
    pub task_id: Uuid,
    pub task_name: String,
    pub kwargs: MomentsDiaryWorkerExecuteTask,
    #[serde(default)]
    pub attempts: u32,
    #[serde(default = "default_moments_diary_worker_max_attempts")]
    pub max_attempts: u32,
    #[serde(default)]
    pub last_error: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MomentsDiaryWorkerClaimInspection {
    pub domain: String,
    pub task_name: String,
    pub idempotency_key: String,
    pub attempts: u32,
    pub max_attempts: u32,
    pub status_closeout_owner: &'static str,
    pub envelope: MomentsDiaryWorkerTaskEnvelope,
    pub stop_line: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MomentsDiaryWorkerClaimAckPlan {
    pub domain: String,
    pub task_name: String,
    pub idempotency_key: String,
    pub attempts: u32,
    pub max_attempts: u32,
    pub processing_key: String,
    pub processing_queue_name: String,
    pub processing_deadline_set_name: String,
    pub serialized_processing_message: String,
    pub ack: ReliableQueueAck,
    pub stop_line: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MomentsDiaryWorkerClaimFailurePlan {
    pub domain: String,
    pub task_name: String,
    pub idempotency_key: String,
    pub attempts: u32,
    pub max_attempts: u32,
    pub processing_key: String,
    pub processing_queue_name: String,
    pub processing_deadline_set_name: String,
    pub serialized_processing_message: String,
    pub failure: RedisReliableQueueFailurePlan,
    pub stop_line: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MomentsDiaryWorkerExpiredRequeueInspection {
    pub domain: String,
    pub task_name: String,
    pub idempotency_key: String,
    pub processing_queue_name: String,
    pub ready_queue_name: String,
    pub processing_deadline_set_name: String,
    pub requeued_at_epoch_ms: i64,
    pub serialized_message: String,
    pub inspection: MomentsDiaryWorkerClaimInspection,
    pub stop_line: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MomentsDiaryWorkerClaimCycleInspection {
    pub domain: String,
    pub processing_key: String,
    pub claimed_at_epoch_ms: i64,
    pub visibility_timeout_ms: i64,
    pub max_expired_requeues: usize,
    pub processing_queue_name: String,
    pub ready_queue_name: String,
    pub processing_deadline_set_name: String,
    pub expired_requeues: Vec<MomentsDiaryWorkerExpiredRequeueInspection>,
    pub claim: Option<MomentsDiaryWorkerClaimInspection>,
    pub stop_line: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case")]
pub enum MomentsDiaryWorkerFailureDisposition {
    Retry(MomentsDiaryWorkerTaskEnvelope),
    DeadLetter(MomentsDiaryWorkerTaskEnvelope),
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum MomentsDiaryWorkerContractError {
    EmptyTriggerType,
    NonCanonicalTriggerType,
    EmptyRequestKey,
    NonCanonicalRequestKey,
    EmptyMomentContent,
    EmptyUserComment,
    EmptyTargetDate,
    NonCanonicalTargetDate,
    UnexpectedTaskName,
    TaskNamePayloadMismatch,
    StatusCloseoutOwnerMismatch,
    WorkerPolicyMismatch,
    WorkerQueueLaneMismatch,
    InvalidAttemptBudget,
    PayloadSerialization,
    ReliableQueueBuild(ReliableQueueBuildError),
    ReliableQueueMessageMismatch,
    ReliableQueueEnqueuePlan,
    ReliableQueueLeaseState,
    ReliableQueueFailurePlan,
    ReliableQueueClaimCyclePlan,
}

fn default_moments_diary_worker_max_attempts() -> u32 {
    MOMENTS_DIARY_WORKER_MAX_ATTEMPTS
}

pub fn build_moment_publish_worker_message_plan(
    user_id: Uuid,
    character_id: Uuid,
    trigger_type: impl Into<String>,
    request_key: impl Into<String>,
) -> Result<MomentsDiaryWorkerRuntimeMessagePlan, MomentsDiaryWorkerContractError> {
    let trigger_type = trigger_type.into();
    if trigger_type.trim().is_empty() {
        return Err(MomentsDiaryWorkerContractError::EmptyTriggerType);
    }
    if trigger_type != trigger_type.trim() {
        return Err(MomentsDiaryWorkerContractError::NonCanonicalTriggerType);
    }
    let request_key = request_key.into();
    if request_key.trim().is_empty() {
        return Err(MomentsDiaryWorkerContractError::EmptyRequestKey);
    }
    if request_key != request_key.trim() {
        return Err(MomentsDiaryWorkerContractError::NonCanonicalRequestKey);
    }

    Ok(MomentsDiaryWorkerRuntimeMessagePlan {
        domain: MOMENTS_WORKER_DOMAIN,
        queue_name: MOMENTS_WORKER_QUEUE_NAME,
        dead_letter_queue_name: MOMENTS_WORKER_DEAD_LETTER_QUEUE_NAME,
        task_name: MOMENT_PUBLISH_EXECUTE_TASK_NAME,
        idempotency_key: format!(
            "moment_publish:{request_key}:{user_id}:{character_id}:{trigger_type}"
        ),
        max_attempts: MOMENTS_DIARY_WORKER_MAX_ATTEMPTS,
        visibility_timeout_ms: MOMENTS_DIARY_WORKER_VISIBILITY_TIMEOUT_MS,
        retry_delay_ms: MOMENTS_DIARY_WORKER_RETRY_DELAY_MS,
        status_closeout_owner: MOMENT_PUBLISH_STATUS_CLOSEOUT_OWNER,
        payload: MomentsDiaryWorkerExecuteTask::MomentPublish {
            user_id,
            character_id,
            trigger_type,
            request_key,
        },
        stop_line: MOMENTS_DIARY_WORKER_CONTRACT_STOP_LINE,
    })
}

pub fn build_moment_ai_reply_worker_message_plan(
    user_id: Uuid,
    character_id: Uuid,
    moment_id: Uuid,
    interaction_id: Uuid,
    moment_content: impl Into<String>,
    user_comment: impl Into<String>,
) -> Result<MomentsDiaryWorkerRuntimeMessagePlan, MomentsDiaryWorkerContractError> {
    let moment_content = moment_content.into();
    if moment_content.trim().is_empty() {
        return Err(MomentsDiaryWorkerContractError::EmptyMomentContent);
    }
    let user_comment = user_comment.into();
    if user_comment.trim().is_empty() {
        return Err(MomentsDiaryWorkerContractError::EmptyUserComment);
    }

    Ok(MomentsDiaryWorkerRuntimeMessagePlan {
        domain: MOMENTS_WORKER_DOMAIN,
        queue_name: MOMENTS_WORKER_QUEUE_NAME,
        dead_letter_queue_name: MOMENTS_WORKER_DEAD_LETTER_QUEUE_NAME,
        task_name: MOMENT_AI_REPLY_EXECUTE_TASK_NAME,
        idempotency_key: format!("moment_ai_reply:{interaction_id}"),
        max_attempts: MOMENTS_DIARY_WORKER_MAX_ATTEMPTS,
        visibility_timeout_ms: MOMENTS_DIARY_WORKER_VISIBILITY_TIMEOUT_MS,
        retry_delay_ms: MOMENTS_DIARY_WORKER_RETRY_DELAY_MS,
        status_closeout_owner: MOMENT_AI_REPLY_STATUS_CLOSEOUT_OWNER,
        payload: MomentsDiaryWorkerExecuteTask::MomentAiReply {
            user_id,
            character_id,
            moment_id,
            interaction_id,
            moment_content,
            user_comment,
        },
        stop_line: MOMENTS_DIARY_WORKER_CONTRACT_STOP_LINE,
    })
}

pub fn build_diary_generation_worker_message_plan(
    user_id: Uuid,
    character_id: Uuid,
    target_date: impl Into<String>,
) -> Result<MomentsDiaryWorkerRuntimeMessagePlan, MomentsDiaryWorkerContractError> {
    let target_date = target_date.into();
    if target_date.trim().is_empty() {
        return Err(MomentsDiaryWorkerContractError::EmptyTargetDate);
    }
    if !is_canonical_diary_target_date(&target_date) {
        return Err(MomentsDiaryWorkerContractError::NonCanonicalTargetDate);
    }

    Ok(MomentsDiaryWorkerRuntimeMessagePlan {
        domain: DIARY_GENERATION_WORKER_DOMAIN,
        queue_name: DIARY_WORKER_QUEUE_NAME,
        dead_letter_queue_name: DIARY_WORKER_DEAD_LETTER_QUEUE_NAME,
        task_name: DIARY_GENERATION_EXECUTE_TASK_NAME,
        idempotency_key: format!("diary_generation:{target_date}:{user_id}:{character_id}"),
        max_attempts: MOMENTS_DIARY_WORKER_MAX_ATTEMPTS,
        visibility_timeout_ms: MOMENTS_DIARY_WORKER_VISIBILITY_TIMEOUT_MS,
        retry_delay_ms: MOMENTS_DIARY_WORKER_RETRY_DELAY_MS,
        status_closeout_owner: DIARY_GENERATION_STATUS_CLOSEOUT_OWNER,
        payload: MomentsDiaryWorkerExecuteTask::DiaryGenerate {
            user_id,
            character_id,
            target_date,
        },
        stop_line: MOMENTS_DIARY_WORKER_CONTRACT_STOP_LINE,
    })
}

pub fn build_moments_diary_worker_task_envelope(
    plan: &MomentsDiaryWorkerRuntimeMessagePlan,
) -> Result<MomentsDiaryWorkerTaskEnvelope, MomentsDiaryWorkerContractError> {
    validate_plan_payload_matches_task_name(plan)?;
    Ok(MomentsDiaryWorkerTaskEnvelope {
        task_id: Uuid::new_v4(),
        task_name: plan.task_name.to_string(),
        kwargs: plan.payload.clone(),
        attempts: 0,
        max_attempts: MOMENTS_DIARY_WORKER_MAX_ATTEMPTS,
        last_error: None,
    })
}

pub fn build_moments_diary_reliable_queue_names(
    plan: &MomentsDiaryWorkerRuntimeMessagePlan,
) -> Result<RedisReliableQueueNames, MomentsDiaryWorkerContractError> {
    validate_plan_payload_matches_task_name(plan)?;
    Ok(RedisReliableQueueNames {
        ready_queue_name: plan.queue_name.to_string(),
        processing_queue_name: format!("{}-processing", plan.queue_name),
        processing_deadline_set_name: format!("{}-processing-deadline", plan.queue_name),
        dead_letter_queue_name: plan.dead_letter_queue_name.to_string(),
    })
}

pub fn build_moments_diary_reliable_queue_message(
    plan: &MomentsDiaryWorkerRuntimeMessagePlan,
    now_epoch_ms: i64,
) -> Result<ReliableQueueMessage, MomentsDiaryWorkerContractError> {
    validate_plan_payload_matches_task_name(plan)?;
    let payload = serde_json::to_value(&plan.payload)
        .map_err(|_| MomentsDiaryWorkerContractError::PayloadSerialization)?;
    build_reliable_queue_message(
        plan.domain,
        plan.task_name,
        plan.idempotency_key.clone(),
        payload,
        plan.max_attempts,
        now_epoch_ms,
    )
    .map_err(MomentsDiaryWorkerContractError::ReliableQueueBuild)
}

pub fn build_moments_diary_reliable_queue_enqueue_plan(
    plan: &MomentsDiaryWorkerRuntimeMessagePlan,
    message: &ReliableQueueMessage,
) -> Result<RedisReliableQueueEnqueuePlan, MomentsDiaryWorkerContractError> {
    validate_plan_payload_matches_task_name(plan)?;
    let expected_payload = serde_json::to_value(&plan.payload)
        .map_err(|_| MomentsDiaryWorkerContractError::PayloadSerialization)?;
    if message.domain != plan.domain
        || message.task_name != plan.task_name
        || message.idempotency_key != plan.idempotency_key
        || message.payload != expected_payload
        || message.max_attempts != plan.max_attempts
    {
        return Err(MomentsDiaryWorkerContractError::ReliableQueueMessageMismatch);
    }
    let names = build_moments_diary_reliable_queue_names(plan)?;
    build_redis_reliable_queue_enqueue_plan(&names, message)
        .map_err(|_| MomentsDiaryWorkerContractError::ReliableQueueEnqueuePlan)
}

pub fn inspect_moments_diary_reliable_queue_claim(
    message: &ReliableQueueMessage,
) -> Result<MomentsDiaryWorkerClaimInspection, MomentsDiaryWorkerContractError> {
    validate_reliable_queue_message_identity(message)?;
    validate_moments_diary_message_domain_task(&message.domain, &message.task_name)?;
    let kwargs: MomentsDiaryWorkerExecuteTask = serde_json::from_value(message.payload.clone())
        .map_err(|_| MomentsDiaryWorkerContractError::PayloadSerialization)?;
    let envelope = MomentsDiaryWorkerTaskEnvelope {
        task_id: message.id,
        task_name: message.task_name.clone(),
        kwargs,
        attempts: message.attempts,
        max_attempts: message.max_attempts,
        last_error: None,
    };
    validate_moments_diary_worker_task_envelope(&envelope)?;
    if message.idempotency_key != expected_moments_diary_worker_idempotency_key(&envelope)? {
        return Err(MomentsDiaryWorkerContractError::ReliableQueueMessageMismatch);
    }
    let status_closeout_owner = expected_moments_diary_worker_status_closeout_owner(&envelope)?;

    Ok(MomentsDiaryWorkerClaimInspection {
        domain: message.domain.clone(),
        task_name: message.task_name.clone(),
        idempotency_key: message.idempotency_key.clone(),
        attempts: message.attempts,
        max_attempts: message.max_attempts,
        status_closeout_owner,
        envelope,
        stop_line: MOMENTS_DIARY_WORKER_CONTRACT_STOP_LINE,
    })
}

pub fn build_moments_diary_reliable_queue_ack_plan(
    lease: &ReliableQueueLease,
) -> Result<MomentsDiaryWorkerClaimAckPlan, MomentsDiaryWorkerContractError> {
    validate_moments_diary_reliable_queue_lease(lease)?;
    let names = build_moments_diary_reliable_queue_names_for_domain_task(
        &lease.message.domain,
        &lease.message.task_name,
    )?;
    let serialized_processing_message =
        serialized_moments_diary_processing_message_for_lease(lease)?;
    let ack = build_redis_reliable_queue_ack(lease)
        .map_err(|_| MomentsDiaryWorkerContractError::ReliableQueueLeaseState)?;

    Ok(MomentsDiaryWorkerClaimAckPlan {
        domain: lease.message.domain.clone(),
        task_name: lease.message.task_name.clone(),
        idempotency_key: lease.message.idempotency_key.clone(),
        attempts: lease.message.attempts,
        max_attempts: lease.message.max_attempts,
        processing_key: lease.processing_key.clone(),
        processing_queue_name: names.processing_queue_name,
        processing_deadline_set_name: names.processing_deadline_set_name,
        serialized_processing_message,
        ack,
        stop_line: MOMENTS_DIARY_WORKER_CONTRACT_STOP_LINE,
    })
}

pub fn build_moments_diary_reliable_queue_failure_plan(
    lease: &ReliableQueueLease,
    error: &str,
    now_epoch_ms: i64,
) -> Result<MomentsDiaryWorkerClaimFailurePlan, MomentsDiaryWorkerContractError> {
    validate_moments_diary_reliable_queue_lease(lease)?;
    let names = build_moments_diary_reliable_queue_names_for_domain_task(
        &lease.message.domain,
        &lease.message.task_name,
    )?;
    let serialized_processing_message =
        serialized_moments_diary_processing_message_for_lease(lease)?;
    let bounded_error = truncate_moments_diary_worker_error(error);
    let failure = build_redis_reliable_queue_failure_plan(
        &names,
        lease.clone(),
        &bounded_error,
        now_epoch_ms,
        MOMENTS_DIARY_WORKER_RETRY_DELAY_MS,
    )
    .map_err(|_| MomentsDiaryWorkerContractError::ReliableQueueFailurePlan)?;

    Ok(MomentsDiaryWorkerClaimFailurePlan {
        domain: lease.message.domain.clone(),
        task_name: lease.message.task_name.clone(),
        idempotency_key: lease.message.idempotency_key.clone(),
        attempts: lease.message.attempts,
        max_attempts: lease.message.max_attempts,
        processing_key: lease.processing_key.clone(),
        processing_queue_name: names.processing_queue_name,
        processing_deadline_set_name: names.processing_deadline_set_name,
        serialized_processing_message,
        failure,
        stop_line: MOMENTS_DIARY_WORKER_CONTRACT_STOP_LINE,
    })
}

pub fn inspect_moments_diary_reliable_queue_claim_cycle(
    cycle: &RedisReliableQueueClaimCyclePlan,
) -> Result<MomentsDiaryWorkerClaimCycleInspection, MomentsDiaryWorkerContractError> {
    let domain = moments_diary_domain_for_queue_lanes(
        &cycle.expired_requeue_batch.ready_queue_name,
        &cycle.expired_requeue_batch.processing_queue_name,
        &cycle.expired_requeue_batch.processing_deadline_set_name,
    )?;
    inspect_moments_diary_reliable_queue_claim_cycle_for_domain(domain, cycle)
}

pub fn inspect_moments_diary_reliable_queue_claim_cycle_for_domain(
    domain: &str,
    cycle: &RedisReliableQueueClaimCyclePlan,
) -> Result<MomentsDiaryWorkerClaimCycleInspection, MomentsDiaryWorkerContractError> {
    validate_moments_diary_domain(domain)?;
    if validate_redis_reliable_queue_processing_key(&cycle.processing_key).is_err() {
        return Err(MomentsDiaryWorkerContractError::ReliableQueueClaimCyclePlan);
    }
    if cycle.visibility_timeout_ms != MOMENTS_DIARY_WORKER_VISIBILITY_TIMEOUT_MS {
        return Err(MomentsDiaryWorkerContractError::ReliableQueueClaimCyclePlan);
    }
    validate_moments_diary_queue_lanes(
        &cycle.expired_requeue_batch.ready_queue_name,
        &cycle.expired_requeue_batch.processing_queue_name,
        &cycle.expired_requeue_batch.processing_deadline_set_name,
    )?;
    if cycle.expired_requeue_batch.max_messages != cycle.max_expired_requeues
        || cycle.expired_requeue_batch.requeued_at_epoch_ms != cycle.claimed_at_epoch_ms
    {
        return Err(MomentsDiaryWorkerContractError::ReliableQueueClaimCyclePlan);
    }
    if cycle.expired_requeue_batch.requeued_messages.len() > cycle.max_expired_requeues {
        return Err(MomentsDiaryWorkerContractError::ReliableQueueClaimCyclePlan);
    }

    let expired_requeues = cycle
        .expired_requeue_batch
        .requeued_messages
        .iter()
        .map(|requeued| {
            inspect_moments_diary_expired_requeue(
                domain,
                &cycle.expired_requeue_batch.ready_queue_name,
                &cycle.expired_requeue_batch.processing_queue_name,
                &cycle.expired_requeue_batch.processing_deadline_set_name,
                cycle.expired_requeue_batch.requeued_at_epoch_ms,
                requeued,
            )
        })
        .collect::<Result<Vec<_>, _>>()?;

    let claim = cycle
        .claim
        .as_ref()
        .map(|claim| {
            if claim.source_queue_name != cycle.expired_requeue_batch.ready_queue_name
                || claim.processing_queue_name != cycle.expired_requeue_batch.processing_queue_name
                || claim.processing_key != cycle.processing_key
            {
                return Err(MomentsDiaryWorkerContractError::ReliableQueueClaimCyclePlan);
            }
            if claim.lease.message.domain != domain {
                return Err(MomentsDiaryWorkerContractError::ReliableQueueClaimCyclePlan);
            }
            let expected_lease_deadline = cycle
                .claimed_at_epoch_ms
                .saturating_add(cycle.visibility_timeout_ms);
            if claim.lease.leased_until_epoch_ms != expected_lease_deadline {
                return Err(MomentsDiaryWorkerContractError::ReliableQueueClaimCyclePlan);
            }
            let processing_message =
                serialized_moments_diary_processing_message_for_lease(&claim.lease)?;
            if processing_message != claim.serialized_message {
                return Err(MomentsDiaryWorkerContractError::ReliableQueueClaimCyclePlan);
            }
            validate_moments_diary_reliable_queue_lease(&claim.lease)?;
            inspect_moments_diary_reliable_queue_claim(&claim.lease.message)
        })
        .transpose()?;

    Ok(MomentsDiaryWorkerClaimCycleInspection {
        domain: domain.to_string(),
        processing_key: cycle.processing_key.clone(),
        claimed_at_epoch_ms: cycle.claimed_at_epoch_ms,
        visibility_timeout_ms: cycle.visibility_timeout_ms,
        max_expired_requeues: cycle.max_expired_requeues,
        processing_queue_name: cycle.expired_requeue_batch.processing_queue_name.clone(),
        ready_queue_name: cycle.expired_requeue_batch.ready_queue_name.clone(),
        processing_deadline_set_name: cycle
            .expired_requeue_batch
            .processing_deadline_set_name
            .clone(),
        expired_requeues,
        claim,
        stop_line: MOMENTS_DIARY_WORKER_CONTRACT_STOP_LINE,
    })
}

pub fn parse_moments_diary_worker_task_envelope(
    raw_payload: &str,
) -> Result<MomentsDiaryWorkerTaskEnvelope, MomentsDiaryWorkerContractError> {
    let envelope: MomentsDiaryWorkerTaskEnvelope = serde_json::from_str(raw_payload)
        .map_err(|_| MomentsDiaryWorkerContractError::UnexpectedTaskName)?;
    validate_moments_diary_worker_task_envelope(&envelope)?;
    Ok(envelope)
}

pub fn materialize_moments_diary_worker_failure_disposition(
    mut envelope: MomentsDiaryWorkerTaskEnvelope,
    error: impl Into<String>,
) -> Result<MomentsDiaryWorkerFailureDisposition, MomentsDiaryWorkerContractError> {
    validate_moments_diary_worker_task_envelope(&envelope)?;
    envelope.attempts = envelope.attempts.saturating_add(1);
    validate_moments_diary_worker_attempt_budget(envelope.attempts, envelope.max_attempts)?;
    envelope.last_error = Some(truncate_moments_diary_worker_error(error));

    if envelope.attempts >= envelope.max_attempts {
        Ok(MomentsDiaryWorkerFailureDisposition::DeadLetter(envelope))
    } else {
        Ok(MomentsDiaryWorkerFailureDisposition::Retry(envelope))
    }
}

pub fn validate_moments_diary_worker_task_envelope(
    envelope: &MomentsDiaryWorkerTaskEnvelope,
) -> Result<(), MomentsDiaryWorkerContractError> {
    validate_moments_diary_worker_attempt_budget(envelope.attempts, envelope.max_attempts)?;
    match (&*envelope.task_name, &envelope.kwargs) {
        (
            MOMENT_PUBLISH_EXECUTE_TASK_NAME,
            MomentsDiaryWorkerExecuteTask::MomentPublish {
                trigger_type,
                request_key,
                ..
            },
        ) => {
            if trigger_type.trim().is_empty() {
                Err(MomentsDiaryWorkerContractError::EmptyTriggerType)
            } else if trigger_type != trigger_type.trim() {
                Err(MomentsDiaryWorkerContractError::NonCanonicalTriggerType)
            } else if request_key.trim().is_empty() {
                Err(MomentsDiaryWorkerContractError::EmptyRequestKey)
            } else if request_key != request_key.trim() {
                Err(MomentsDiaryWorkerContractError::NonCanonicalRequestKey)
            } else {
                Ok(())
            }
        }
        (
            MOMENT_AI_REPLY_EXECUTE_TASK_NAME,
            MomentsDiaryWorkerExecuteTask::MomentAiReply {
                moment_content,
                user_comment,
                ..
            },
        ) => {
            if moment_content.trim().is_empty() {
                Err(MomentsDiaryWorkerContractError::EmptyMomentContent)
            } else if user_comment.trim().is_empty() {
                Err(MomentsDiaryWorkerContractError::EmptyUserComment)
            } else {
                Ok(())
            }
        }
        (
            DIARY_GENERATION_EXECUTE_TASK_NAME,
            MomentsDiaryWorkerExecuteTask::DiaryGenerate { target_date, .. },
        ) => {
            if target_date.trim().is_empty() {
                Err(MomentsDiaryWorkerContractError::EmptyTargetDate)
            } else if !is_canonical_diary_target_date(target_date) {
                Err(MomentsDiaryWorkerContractError::NonCanonicalTargetDate)
            } else {
                Ok(())
            }
        }
        (
            MOMENT_PUBLISH_EXECUTE_TASK_NAME
            | MOMENT_AI_REPLY_EXECUTE_TASK_NAME
            | DIARY_GENERATION_EXECUTE_TASK_NAME,
            _,
        ) => Err(MomentsDiaryWorkerContractError::TaskNamePayloadMismatch),
        _ => Err(MomentsDiaryWorkerContractError::UnexpectedTaskName),
    }
}

pub fn validate_moments_diary_worker_attempt_budget(
    attempts: u32,
    max_attempts: u32,
) -> Result<(), MomentsDiaryWorkerContractError> {
    if max_attempts == 0 || attempts > max_attempts {
        return Err(MomentsDiaryWorkerContractError::InvalidAttemptBudget);
    }
    Ok(())
}

fn truncate_moments_diary_worker_error(error: impl Into<String>) -> String {
    error
        .into()
        .chars()
        .take(MOMENTS_DIARY_WORKER_LAST_ERROR_MAX_CHARS)
        .collect()
}

fn is_canonical_diary_target_date(target_date: &str) -> bool {
    if target_date.len() != 10 {
        return false;
    }
    let bytes = target_date.as_bytes();
    if bytes[4] != b'-' || bytes[7] != b'-' {
        return false;
    }
    if !bytes
        .iter()
        .enumerate()
        .filter(|(index, _)| *index != 4 && *index != 7)
        .all(|(_, byte)| byte.is_ascii_digit())
    {
        return false;
    }
    NaiveDate::parse_from_str(target_date, "%Y-%m-%d").is_ok()
}

fn validate_plan_payload_matches_task_name(
    plan: &MomentsDiaryWorkerRuntimeMessagePlan,
) -> Result<(), MomentsDiaryWorkerContractError> {
    if plan.max_attempts != MOMENTS_DIARY_WORKER_MAX_ATTEMPTS
        || plan.visibility_timeout_ms != MOMENTS_DIARY_WORKER_VISIBILITY_TIMEOUT_MS
        || plan.retry_delay_ms != MOMENTS_DIARY_WORKER_RETRY_DELAY_MS
    {
        return Err(MomentsDiaryWorkerContractError::WorkerPolicyMismatch);
    }
    let envelope = MomentsDiaryWorkerTaskEnvelope {
        task_id: Uuid::nil(),
        task_name: plan.task_name.to_string(),
        kwargs: plan.payload.clone(),
        attempts: 0,
        max_attempts: plan.max_attempts,
        last_error: None,
    };
    validate_moments_diary_worker_task_envelope(&envelope)?;
    if plan.status_closeout_owner != expected_moments_diary_worker_status_closeout_owner(&envelope)?
    {
        return Err(MomentsDiaryWorkerContractError::StatusCloseoutOwnerMismatch);
    }
    let (expected_domain, expected_queue_name, expected_dead_letter_queue_name) =
        expected_moments_diary_worker_queue_lanes(&envelope)?;
    if plan.domain != expected_domain
        || plan.queue_name != expected_queue_name
        || plan.dead_letter_queue_name != expected_dead_letter_queue_name
    {
        return Err(MomentsDiaryWorkerContractError::WorkerQueueLaneMismatch);
    }
    Ok(())
}

fn expected_moments_diary_worker_idempotency_key(
    envelope: &MomentsDiaryWorkerTaskEnvelope,
) -> Result<String, MomentsDiaryWorkerContractError> {
    match (&*envelope.task_name, &envelope.kwargs) {
        (
            MOMENT_PUBLISH_EXECUTE_TASK_NAME,
            MomentsDiaryWorkerExecuteTask::MomentPublish {
                user_id,
                character_id,
                trigger_type,
                request_key,
            },
        ) => Ok(format!(
            "moment_publish:{request_key}:{user_id}:{character_id}:{trigger_type}"
        )),
        (
            MOMENT_AI_REPLY_EXECUTE_TASK_NAME,
            MomentsDiaryWorkerExecuteTask::MomentAiReply { interaction_id, .. },
        ) => Ok(format!("moment_ai_reply:{interaction_id}")),
        (
            DIARY_GENERATION_EXECUTE_TASK_NAME,
            MomentsDiaryWorkerExecuteTask::DiaryGenerate {
                user_id,
                character_id,
                target_date,
            },
        ) => Ok(format!(
            "diary_generation:{target_date}:{user_id}:{character_id}"
        )),
        _ => Err(MomentsDiaryWorkerContractError::TaskNamePayloadMismatch),
    }
}

fn expected_moments_diary_worker_status_closeout_owner(
    envelope: &MomentsDiaryWorkerTaskEnvelope,
) -> Result<&'static str, MomentsDiaryWorkerContractError> {
    match (&*envelope.task_name, &envelope.kwargs) {
        (MOMENT_PUBLISH_EXECUTE_TASK_NAME, MomentsDiaryWorkerExecuteTask::MomentPublish { .. }) => {
            Ok(MOMENT_PUBLISH_STATUS_CLOSEOUT_OWNER)
        }
        (
            MOMENT_AI_REPLY_EXECUTE_TASK_NAME,
            MomentsDiaryWorkerExecuteTask::MomentAiReply { .. },
        ) => Ok(MOMENT_AI_REPLY_STATUS_CLOSEOUT_OWNER),
        (
            DIARY_GENERATION_EXECUTE_TASK_NAME,
            MomentsDiaryWorkerExecuteTask::DiaryGenerate { .. },
        ) => Ok(DIARY_GENERATION_STATUS_CLOSEOUT_OWNER),
        (
            MOMENT_PUBLISH_EXECUTE_TASK_NAME
            | MOMENT_AI_REPLY_EXECUTE_TASK_NAME
            | DIARY_GENERATION_EXECUTE_TASK_NAME,
            _,
        ) => Err(MomentsDiaryWorkerContractError::TaskNamePayloadMismatch),
        _ => Err(MomentsDiaryWorkerContractError::UnexpectedTaskName),
    }
}

fn expected_moments_diary_worker_queue_lanes(
    envelope: &MomentsDiaryWorkerTaskEnvelope,
) -> Result<(&'static str, &'static str, &'static str), MomentsDiaryWorkerContractError> {
    match (&*envelope.task_name, &envelope.kwargs) {
        (MOMENT_PUBLISH_EXECUTE_TASK_NAME, MomentsDiaryWorkerExecuteTask::MomentPublish { .. })
        | (
            MOMENT_AI_REPLY_EXECUTE_TASK_NAME,
            MomentsDiaryWorkerExecuteTask::MomentAiReply { .. },
        ) => Ok((
            MOMENTS_WORKER_DOMAIN,
            MOMENTS_WORKER_QUEUE_NAME,
            MOMENTS_WORKER_DEAD_LETTER_QUEUE_NAME,
        )),
        (MOMENT_PUBLISH_EXECUTE_TASK_NAME | MOMENT_AI_REPLY_EXECUTE_TASK_NAME, _) => {
            Err(MomentsDiaryWorkerContractError::TaskNamePayloadMismatch)
        }
        (
            DIARY_GENERATION_EXECUTE_TASK_NAME,
            MomentsDiaryWorkerExecuteTask::DiaryGenerate { .. },
        ) => Ok((
            DIARY_GENERATION_WORKER_DOMAIN,
            DIARY_WORKER_QUEUE_NAME,
            DIARY_WORKER_DEAD_LETTER_QUEUE_NAME,
        )),
        (DIARY_GENERATION_EXECUTE_TASK_NAME, _) => {
            Err(MomentsDiaryWorkerContractError::TaskNamePayloadMismatch)
        }
        _ => Err(MomentsDiaryWorkerContractError::UnexpectedTaskName),
    }
}

fn validate_reliable_queue_message_identity(
    message: &ReliableQueueMessage,
) -> Result<(), MomentsDiaryWorkerContractError> {
    if message.domain.trim().is_empty() {
        return Err(MomentsDiaryWorkerContractError::ReliableQueueBuild(
            ReliableQueueBuildError::EmptyDomain,
        ));
    }
    if message.domain != message.domain.trim() {
        return Err(MomentsDiaryWorkerContractError::ReliableQueueBuild(
            ReliableQueueBuildError::NonCanonicalDomain,
        ));
    }
    if message.task_name.trim().is_empty() {
        return Err(MomentsDiaryWorkerContractError::ReliableQueueBuild(
            ReliableQueueBuildError::EmptyTaskName,
        ));
    }
    if message.task_name != message.task_name.trim() {
        return Err(MomentsDiaryWorkerContractError::ReliableQueueBuild(
            ReliableQueueBuildError::NonCanonicalTaskName,
        ));
    }
    if message.idempotency_key.trim().is_empty() {
        return Err(MomentsDiaryWorkerContractError::ReliableQueueBuild(
            ReliableQueueBuildError::EmptyIdempotencyKey,
        ));
    }
    if message.idempotency_key != message.idempotency_key.trim() {
        return Err(MomentsDiaryWorkerContractError::ReliableQueueBuild(
            ReliableQueueBuildError::NonCanonicalIdempotencyKey,
        ));
    }
    validate_moments_diary_worker_attempt_budget(message.attempts, message.max_attempts)
}

fn validate_moments_diary_message_domain_task(
    domain: &str,
    task_name: &str,
) -> Result<(), MomentsDiaryWorkerContractError> {
    match (domain, task_name) {
        (
            MOMENTS_WORKER_DOMAIN,
            MOMENT_PUBLISH_EXECUTE_TASK_NAME | MOMENT_AI_REPLY_EXECUTE_TASK_NAME,
        )
        | (DIARY_GENERATION_WORKER_DOMAIN, DIARY_GENERATION_EXECUTE_TASK_NAME) => Ok(()),
        (
            MOMENTS_WORKER_DOMAIN | DIARY_GENERATION_WORKER_DOMAIN,
            MOMENT_PUBLISH_EXECUTE_TASK_NAME
            | MOMENT_AI_REPLY_EXECUTE_TASK_NAME
            | DIARY_GENERATION_EXECUTE_TASK_NAME,
        ) => Err(MomentsDiaryWorkerContractError::TaskNamePayloadMismatch),
        _ => Err(MomentsDiaryWorkerContractError::UnexpectedTaskName),
    }
}

fn build_moments_diary_reliable_queue_names_for_domain_task(
    domain: &str,
    task_name: &str,
) -> Result<RedisReliableQueueNames, MomentsDiaryWorkerContractError> {
    validate_moments_diary_message_domain_task(domain, task_name)?;
    match domain {
        MOMENTS_WORKER_DOMAIN => Ok(RedisReliableQueueNames {
            ready_queue_name: MOMENTS_WORKER_QUEUE_NAME.to_string(),
            processing_queue_name: format!("{MOMENTS_WORKER_QUEUE_NAME}-processing"),
            processing_deadline_set_name: format!(
                "{MOMENTS_WORKER_QUEUE_NAME}-processing-deadline"
            ),
            dead_letter_queue_name: MOMENTS_WORKER_DEAD_LETTER_QUEUE_NAME.to_string(),
        }),
        DIARY_GENERATION_WORKER_DOMAIN => Ok(RedisReliableQueueNames {
            ready_queue_name: DIARY_WORKER_QUEUE_NAME.to_string(),
            processing_queue_name: format!("{DIARY_WORKER_QUEUE_NAME}-processing"),
            processing_deadline_set_name: format!("{DIARY_WORKER_QUEUE_NAME}-processing-deadline"),
            dead_letter_queue_name: DIARY_WORKER_DEAD_LETTER_QUEUE_NAME.to_string(),
        }),
        _ => Err(MomentsDiaryWorkerContractError::UnexpectedTaskName),
    }
}

fn validate_moments_diary_reliable_queue_lease(
    lease: &ReliableQueueLease,
) -> Result<(), MomentsDiaryWorkerContractError> {
    if lease.processing_key.trim().is_empty()
        || lease.processing_key != lease.processing_key.trim()
        || lease.message.attempts == 0
    {
        return Err(MomentsDiaryWorkerContractError::ReliableQueueLeaseState);
    }
    inspect_moments_diary_reliable_queue_claim(&lease.message)?;
    Ok(())
}

fn serialized_moments_diary_processing_message_for_lease(
    lease: &ReliableQueueLease,
) -> Result<String, MomentsDiaryWorkerContractError> {
    let mut message = lease.message.clone();
    message.attempts = message
        .attempts
        .checked_sub(1)
        .ok_or(MomentsDiaryWorkerContractError::ReliableQueueLeaseState)?;
    serde_json::to_string(&message)
        .map_err(|_| MomentsDiaryWorkerContractError::PayloadSerialization)
}

fn validate_moments_diary_domain(domain: &str) -> Result<(), MomentsDiaryWorkerContractError> {
    match domain {
        MOMENTS_WORKER_DOMAIN | DIARY_GENERATION_WORKER_DOMAIN => Ok(()),
        _ => Err(MomentsDiaryWorkerContractError::ReliableQueueClaimCyclePlan),
    }
}

fn validate_moments_diary_queue_lanes(
    ready_queue_name: &str,
    processing_queue_name: &str,
    processing_deadline_set_name: &str,
) -> Result<(), MomentsDiaryWorkerContractError> {
    if ready_queue_name.trim().is_empty()
        || processing_queue_name.trim().is_empty()
        || processing_deadline_set_name.trim().is_empty()
    {
        return Err(MomentsDiaryWorkerContractError::ReliableQueueClaimCyclePlan);
    }
    if processing_queue_name != format!("{ready_queue_name}-processing")
        || processing_deadline_set_name != format!("{ready_queue_name}-processing-deadline")
    {
        return Err(MomentsDiaryWorkerContractError::ReliableQueueClaimCyclePlan);
    }
    Ok(())
}

fn moments_diary_domain_for_queue_lanes(
    ready_queue_name: &str,
    processing_queue_name: &str,
    processing_deadline_set_name: &str,
) -> Result<&'static str, MomentsDiaryWorkerContractError> {
    validate_moments_diary_queue_lanes(
        ready_queue_name,
        processing_queue_name,
        processing_deadline_set_name,
    )?;
    match ready_queue_name {
        MOMENTS_WORKER_QUEUE_NAME => Ok(MOMENTS_WORKER_DOMAIN),
        DIARY_WORKER_QUEUE_NAME => Ok(DIARY_GENERATION_WORKER_DOMAIN),
        _ => Err(MomentsDiaryWorkerContractError::ReliableQueueClaimCyclePlan),
    }
}

fn inspect_moments_diary_expired_requeue(
    expected_domain: &str,
    expected_ready_queue_name: &str,
    expected_processing_queue_name: &str,
    expected_processing_deadline_set_name: &str,
    expected_requeued_at_epoch_ms: i64,
    requeued: &RedisReliableQueueExpiredRequeuePlan,
) -> Result<MomentsDiaryWorkerExpiredRequeueInspection, MomentsDiaryWorkerContractError> {
    validate_moments_diary_domain(expected_domain)?;
    validate_moments_diary_queue_lanes(
        expected_ready_queue_name,
        expected_processing_queue_name,
        expected_processing_deadline_set_name,
    )?;
    if requeued.ready_queue_name != expected_ready_queue_name
        || requeued.processing_queue_name != expected_processing_queue_name
        || requeued.processing_deadline_set_name != expected_processing_deadline_set_name
        || requeued.requeued_at_epoch_ms != expected_requeued_at_epoch_ms
    {
        return Err(MomentsDiaryWorkerContractError::ReliableQueueClaimCyclePlan);
    }
    let message: ReliableQueueMessage = serde_json::from_str(&requeued.serialized_message)
        .map_err(|_| MomentsDiaryWorkerContractError::PayloadSerialization)?;
    if message.domain != expected_domain {
        return Err(MomentsDiaryWorkerContractError::ReliableQueueClaimCyclePlan);
    }
    let inspection = inspect_moments_diary_reliable_queue_claim(&message)?;
    Ok(MomentsDiaryWorkerExpiredRequeueInspection {
        domain: message.domain.clone(),
        task_name: message.task_name.clone(),
        idempotency_key: message.idempotency_key.clone(),
        processing_queue_name: requeued.processing_queue_name.clone(),
        ready_queue_name: requeued.ready_queue_name.clone(),
        processing_deadline_set_name: requeued.processing_deadline_set_name.clone(),
        requeued_at_epoch_ms: requeued.requeued_at_epoch_ms,
        serialized_message: requeued.serialized_message.clone(),
        inspection,
        stop_line: MOMENTS_DIARY_WORKER_CONTRACT_STOP_LINE,
    })
}
