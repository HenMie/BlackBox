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
pub const MOMENT_PUBLISH_STATUS_CLOSEOUT_OWNER: &str = "Rust source-bound AIMoment publish closeout; Python moment_publish_task remains rollback/current until old-consumer shutdown and no-dual proof";
pub const MOMENT_AI_REPLY_STATUS_CLOSEOUT_OWNER: &str = "Rust source-bound AIMomentInteraction reply closeout; Python moment_ai_reply_task remains rollback/current until old-consumer shutdown and no-dual proof";
pub const DIARY_GENERATION_STATUS_CLOSEOUT_OWNER: &str = "Rust source-bound AIDiaryEntry closeout; Python diary_generation_task remains rollback/current until old-consumer shutdown and no-dual proof";
pub const MOMENTS_WORKER_QUEUE_NAME: &str = "rust-moments-worker";
pub const MOMENTS_WORKER_DEAD_LETTER_QUEUE_NAME: &str = "rust-moments-worker-dead-letter";
pub const DIARY_WORKER_QUEUE_NAME: &str = "rust-diary-worker";
pub const DIARY_WORKER_DEAD_LETTER_QUEUE_NAME: &str = "rust-diary-worker-dead-letter";
pub const MOMENTS_DIARY_WORKER_MAX_ATTEMPTS: u32 = 3;
pub const MOMENTS_DIARY_WORKER_VISIBILITY_TIMEOUT_MS: i64 = 300_000;
pub const MOMENTS_DIARY_WORKER_RETRY_DELAY_MS: i64 = 60_000;
pub const MOMENTS_DIARY_WORKER_LAST_ERROR_MAX_CHARS: usize = 500;
pub const MOMENTS_DIARY_WORKER_CONTRACT_STOP_LINE: &str = "Moments/diary worker contracts are Phase 2 prep only: they materialize Rust-side task names, queue/dead-letter names, idempotency keys, retry/visibility-timeout policy, status closeout requirements, and failure disposition shape for future moments publish/AI-reply and diary generation workers, but they do not call LLMs, write AIMoment/AIMomentInteraction/AIDiaryEntry rows, vectorize content, stop Python workers, drain TaskIQ, prove no-dual-consumer production observation, transfer scheduler/runtime ownership, or retire Python.";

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

pub const MOMENTS_DIARY_WORKER_CLOSEOUT_READINESS_STOP_LINE: &str = "Moments/diary worker closeout readiness is source-bound closeout evidence only: it binds executable Rust moments, AI-reply, and diary LLM generation, DB write, token usage, vector/idempotency primitives, and success-ack boundaries, but it does not stop Python workers, prove no-dual-consumer production observation, transfer scheduler/runtime ownership, or retire Python.";

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MomentsDiaryWorkerCloseoutPrimitiveBinding {
    pub primitive: &'static str,
    pub rust_source_ref: &'static str,
    pub bound_effect: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MomentsDiaryWorkerCloseoutGap {
    pub gap: &'static str,
    pub blocker_ref: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MomentsDiaryWorkerCloseoutReadiness {
    pub domain: &'static str,
    pub task_name: &'static str,
    pub status_closeout_owner: &'static str,
    pub existing_rust_primitives: Vec<MomentsDiaryWorkerCloseoutPrimitiveBinding>,
    pub missing_worker_closeout_primitives: Vec<MomentsDiaryWorkerCloseoutGap>,
    pub source_binding_ready: bool,
    pub production_closeout_ready: bool,
    pub success_ack_allowed: bool,
    pub stop_line: &'static str,
}

pub fn materialize_moment_publish_worker_closeout_readiness() -> MomentsDiaryWorkerCloseoutReadiness
{
    MomentsDiaryWorkerCloseoutReadiness {
        domain: MOMENTS_WORKER_DOMAIN,
        task_name: MOMENT_PUBLISH_EXECUTE_TASK_NAME,
        status_closeout_owner: MOMENT_PUBLISH_STATUS_CLOSEOUT_OWNER,
        existing_rust_primitives: vec![
            MomentsDiaryWorkerCloseoutPrimitiveBinding {
                primitive: "manual_moment_llm_generation",
                rust_source_ref: "rust/crates/api-shell/src/public_api/moments.rs::generate_moment",
                bound_effect: "resolves main_chat text runtime, builds the moment prompt, records token usage, and returns MomentResponse",
            },
            MomentsDiaryWorkerCloseoutPrimitiveBinding {
                primitive: "aimoment_insert",
                rust_source_ref: "rust/crates/api-shell/src/public_api/moments.rs::insert_moment_query",
                bound_effect: "writes ai_moments(id,user_id,character_id,content,trigger_type) and returns published_at/created_at",
            },
            MomentsDiaryWorkerCloseoutPrimitiveBinding {
                primitive: "moment_vector_best_effort",
                rust_source_ref: "rust/crates/api-shell/src/public_api/moments.rs::best_effort_vectorize_moment",
                bound_effect: "splits generated moment content, executes embedding runtime, stores chat_memory_vectors source_type='moment', and records embedding token usage best-effort",
            },
            MomentsDiaryWorkerCloseoutPrimitiveBinding {
                primitive: "worker_moment_publish_closeout_execution",
                rust_source_ref: "rust/crates/api-shell/src/candidate_write.rs::execute_moments_diary_worker_closeout",
                bound_effect: "maps a claimed MomentPublish envelope into generate_moment_closeout and allows worker success ack only after the Rust closeout result is returned",
            },
        ],
        missing_worker_closeout_primitives: vec![MomentsDiaryWorkerCloseoutGap {
            gap: "python_moment_publish_old_consumer_shutdown_and_no_dual_proof",
            blocker_ref: "Python moment_publish_task remains current production closeout owner until shutdown and no-dual-consumer production observation are proven",
        }],
        source_binding_ready: true,
        production_closeout_ready: false,
        success_ack_allowed: true,
        stop_line: MOMENTS_DIARY_WORKER_CLOSEOUT_READINESS_STOP_LINE,
    }
}

pub fn materialize_moment_ai_reply_worker_closeout_readiness() -> MomentsDiaryWorkerCloseoutReadiness
{
    MomentsDiaryWorkerCloseoutReadiness {
        domain: MOMENTS_WORKER_DOMAIN,
        task_name: MOMENT_AI_REPLY_EXECUTE_TASK_NAME,
        status_closeout_owner: MOMENT_AI_REPLY_STATUS_CLOSEOUT_OWNER,
        existing_rust_primitives: vec![
            MomentsDiaryWorkerCloseoutPrimitiveBinding {
                primitive: "user_comment_interaction_write",
                rust_source_ref: "rust/crates/api-shell/src/public_api/moments.rs::comment_on_moment",
                bound_effect: "writes user AIMomentInteraction comments through insert_comment_query; this is source evidence for interaction shape only, not AI reply closeout",
            },
            MomentsDiaryWorkerCloseoutPrimitiveBinding {
                primitive: "moment_interaction_response_shape",
                rust_source_ref: "rust/crates/api-shell/src/public_api/moments.rs::MomentInteractionResponse",
                bound_effect: "binds interaction response fields id/moment_id/user_id/interaction_type/content/actor_type/created_at used by current public interactions",
            },
            MomentsDiaryWorkerCloseoutPrimitiveBinding {
                primitive: "moment_ai_reply_llm_closeout",
                rust_source_ref: "rust/crates/api-shell/src/public_api/moments.rs::generate_moment_ai_reply_closeout",
                bound_effect: "validates owned character/moment/source user comment, builds the AI reply prompt, resolves the main_chat text runtime, records token usage best-effort, and returns the AI interaction response",
            },
            MomentsDiaryWorkerCloseoutPrimitiveBinding {
                primitive: "ai_actor_aimomentinteraction_insert",
                rust_source_ref: "rust/crates/api-shell/src/public_api/moments.rs::insert_ai_reply_query",
                bound_effect: "writes ai_moment_interactions with interaction_type='comment', actor_type='ai', deterministic reply id, and source-bound moment/comment identity",
            },
            MomentsDiaryWorkerCloseoutPrimitiveBinding {
                primitive: "deterministic_ai_reply_idempotency",
                rust_source_ref: "rust/crates/api-shell/src/public_api/moments.rs::deterministic_ai_reply_id",
                bound_effect: "derives a stable reply id from the source interaction_id so repeated closeout attempts converge on the same AIMomentInteraction identity",
            },
            MomentsDiaryWorkerCloseoutPrimitiveBinding {
                primitive: "worker_moment_ai_reply_closeout_execution",
                rust_source_ref: "rust/crates/api-shell/src/candidate_write.rs::execute_moments_diary_worker_closeout",
                bound_effect: "maps a claimed MomentAiReply envelope into generate_moment_ai_reply_closeout and allows worker success ack only after the deterministic AI reply insert returns",
            },
        ],
        missing_worker_closeout_primitives: vec![MomentsDiaryWorkerCloseoutGap {
            gap: "python_moment_ai_reply_old_consumer_shutdown_and_no_dual_proof",
            blocker_ref: "Python moment_ai_reply_task remains current production closeout owner until shutdown and no-dual-consumer production observation are proven",
        }],
        source_binding_ready: true,
        production_closeout_ready: false,
        success_ack_allowed: true,
        stop_line: MOMENTS_DIARY_WORKER_CLOSEOUT_READINESS_STOP_LINE,
    }
}

pub fn materialize_diary_generation_worker_closeout_readiness()
-> MomentsDiaryWorkerCloseoutReadiness {
    MomentsDiaryWorkerCloseoutReadiness {
        domain: DIARY_GENERATION_WORKER_DOMAIN,
        task_name: DIARY_GENERATION_EXECUTE_TASK_NAME,
        status_closeout_owner: DIARY_GENERATION_STATUS_CLOSEOUT_OWNER,
        existing_rust_primitives: vec![
            MomentsDiaryWorkerCloseoutPrimitiveBinding {
                primitive: "manual_diary_llm_generation",
                rust_source_ref: "rust/crates/api-shell/src/public_api/diary.rs::generate_diary",
                bound_effect: "checks owned character/date/interactions, resolves main_chat text runtime, records token usage, and returns DiaryEntryResponse",
            },
            MomentsDiaryWorkerCloseoutPrimitiveBinding {
                primitive: "aidiaryentry_insert",
                rust_source_ref: "rust/crates/api-shell/src/public_api/diary.rs::insert_diary_entry_query",
                bound_effect: "writes ai_diary_entries(id,user_id,character_id,entry_date,content,scope='diary') with unique-date conflict semantics",
            },
            MomentsDiaryWorkerCloseoutPrimitiveBinding {
                primitive: "diary_vector_best_effort",
                rust_source_ref: "rust/crates/api-shell/src/public_api/diary.rs::best_effort_vectorize_diary",
                bound_effect: "splits generated diary content, executes embedding runtime, stores chat_memory_vectors source_type='diary', and records embedding token usage best-effort",
            },
            MomentsDiaryWorkerCloseoutPrimitiveBinding {
                primitive: "worker_diary_generation_closeout_execution",
                rust_source_ref: "rust/crates/api-shell/src/candidate_write.rs::execute_moments_diary_worker_closeout",
                bound_effect: "maps a claimed DiaryGenerate envelope into generate_diary_closeout and allows worker success ack only after Rust diary/vector closeout returns",
            },
        ],
        missing_worker_closeout_primitives: vec![MomentsDiaryWorkerCloseoutGap {
            gap: "python_diary_old_consumer_shutdown_and_no_dual_proof",
            blocker_ref: "Python diary_generation_task remains current production closeout owner until shutdown and no-dual-consumer production observation are proven",
        }],
        source_binding_ready: true,
        production_closeout_ready: false,
        success_ack_allowed: true,
        stop_line: MOMENTS_DIARY_WORKER_CLOSEOUT_READINESS_STOP_LINE,
    }
}

pub fn materialize_moments_diary_worker_closeout_readiness()
-> Vec<MomentsDiaryWorkerCloseoutReadiness> {
    vec![
        materialize_moment_publish_worker_closeout_readiness(),
        materialize_moment_ai_reply_worker_closeout_readiness(),
        materialize_diary_generation_worker_closeout_readiness(),
    ]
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

#[cfg(test)]
mod tests {
    use uuid::uuid;

    use super::{
        DIARY_GENERATION_EXECUTE_TASK_NAME, DIARY_GENERATION_WORKER_DOMAIN,
        DIARY_WORKER_DEAD_LETTER_QUEUE_NAME, DIARY_WORKER_QUEUE_NAME,
        MOMENT_AI_REPLY_EXECUTE_TASK_NAME, MOMENT_PUBLISH_EXECUTE_TASK_NAME,
        MOMENTS_DIARY_WORKER_CONTRACT_STOP_LINE, MOMENTS_DIARY_WORKER_LAST_ERROR_MAX_CHARS,
        MOMENTS_DIARY_WORKER_MAX_ATTEMPTS, MOMENTS_DIARY_WORKER_VISIBILITY_TIMEOUT_MS,
        MOMENTS_WORKER_DEAD_LETTER_QUEUE_NAME, MOMENTS_WORKER_DOMAIN, MOMENTS_WORKER_QUEUE_NAME,
        MomentsDiaryWorkerContractError, MomentsDiaryWorkerExecuteTask,
        MomentsDiaryWorkerFailureDisposition, ReliableQueueBuildError,
        build_diary_generation_worker_message_plan, build_moment_ai_reply_worker_message_plan,
        build_moment_publish_worker_message_plan, build_moments_diary_reliable_queue_ack_plan,
        build_moments_diary_reliable_queue_enqueue_plan,
        build_moments_diary_reliable_queue_failure_plan,
        build_moments_diary_reliable_queue_message, build_moments_diary_reliable_queue_names,
        build_moments_diary_worker_task_envelope, inspect_moments_diary_reliable_queue_claim,
        inspect_moments_diary_reliable_queue_claim_cycle,
        inspect_moments_diary_reliable_queue_claim_cycle_for_domain,
        materialize_moment_ai_reply_worker_closeout_readiness,
        materialize_moments_diary_worker_closeout_readiness,
        materialize_moments_diary_worker_failure_disposition,
        parse_moments_diary_worker_task_envelope,
    };
    use crate::reliable_queue::ReliableQueueMessage;
    use crate::reliable_queue_redis::{
        RedisReliableQueueClaimCyclePlan, RedisReliableQueueExpiredRequeueBatch,
        RedisReliableQueueExpiredRequeuePlan, RedisReliableQueueFailurePlan,
        RedisReliableQueueNames, build_redis_reliable_queue_claim_cycle_plan,
        build_redis_reliable_queue_claim_plan, build_redis_reliable_queue_expired_requeue_plan,
    };

    const USER_ID: uuid::Uuid = uuid!("00000000-0000-0000-0000-000000000001");
    const CHARACTER_ID: uuid::Uuid = uuid!("00000000-0000-0000-0000-000000000002");
    const MOMENT_ID: uuid::Uuid = uuid!("00000000-0000-0000-0000-000000000003");
    const INTERACTION_ID: uuid::Uuid = uuid!("00000000-0000-0000-0000-000000000004");

    #[test]
    fn closeout_readiness_binds_worker_closeout_primitives_with_source_bound_success_ack() {
        let readiness = materialize_moments_diary_worker_closeout_readiness();
        assert_eq!(readiness.len(), 3);

        let moment_publish = readiness
            .iter()
            .find(|row| row.task_name == MOMENT_PUBLISH_EXECUTE_TASK_NAME)
            .expect("moment publish readiness should be present");
        assert_eq!(moment_publish.domain, MOMENTS_WORKER_DOMAIN);
        assert!(moment_publish.source_binding_ready);
        assert!(!moment_publish.production_closeout_ready);
        assert!(moment_publish.success_ack_allowed);
        assert!(
            moment_publish
                .existing_rust_primitives
                .iter()
                .any(|primitive| primitive.rust_source_ref
                    == "rust/crates/api-shell/src/public_api/moments.rs::generate_moment")
        );
        assert!(
            moment_publish
                .existing_rust_primitives
                .iter()
                .any(|primitive| primitive.rust_source_ref
                    == "rust/crates/api-shell/src/public_api/moments.rs::insert_moment_query")
        );
        assert!(
            moment_publish
                .existing_rust_primitives
                .iter()
                .any(|primitive| primitive.rust_source_ref
                    == "rust/crates/api-shell/src/public_api/moments.rs::best_effort_vectorize_moment")
        );
        assert!(
            moment_publish
                .missing_worker_closeout_primitives
                .iter()
                .any(|gap| gap.gap
                    == "python_moment_publish_old_consumer_shutdown_and_no_dual_proof")
        );
        assert!(
            moment_publish
                .existing_rust_primitives
                .iter()
                .any(|primitive| primitive.primitive == "worker_moment_publish_closeout_execution")
        );

        let diary = readiness
            .iter()
            .find(|row| row.task_name == DIARY_GENERATION_EXECUTE_TASK_NAME)
            .expect("diary generation readiness should be present");
        assert_eq!(diary.domain, DIARY_GENERATION_WORKER_DOMAIN);
        assert!(diary.source_binding_ready);
        assert!(!diary.production_closeout_ready);
        assert!(diary.success_ack_allowed);
        assert!(
            diary
                .existing_rust_primitives
                .iter()
                .any(|primitive| primitive.rust_source_ref
                    == "rust/crates/api-shell/src/public_api/diary.rs::generate_diary")
        );
        assert!(
            diary
                .existing_rust_primitives
                .iter()
                .any(|primitive| primitive.rust_source_ref
                    == "rust/crates/api-shell/src/public_api/diary.rs::insert_diary_entry_query")
        );
        assert!(
            diary
                .existing_rust_primitives
                .iter()
                .any(|primitive| primitive.rust_source_ref
                    == "rust/crates/api-shell/src/public_api/diary.rs::best_effort_vectorize_diary")
        );
        assert!(
            diary
                .missing_worker_closeout_primitives
                .iter()
                .any(|gap| gap.gap == "python_diary_old_consumer_shutdown_and_no_dual_proof")
        );
        assert!(
            diary.existing_rust_primitives.iter().any(
                |primitive| primitive.primitive == "worker_diary_generation_closeout_execution"
            )
        );
    }

    #[test]
    fn closeout_readiness_binds_ai_reply_closeout_and_keeps_nonclaims_explicit() {
        let readiness = materialize_moment_ai_reply_worker_closeout_readiness();

        assert_eq!(readiness.domain, MOMENTS_WORKER_DOMAIN);
        assert_eq!(readiness.task_name, MOMENT_AI_REPLY_EXECUTE_TASK_NAME);
        assert!(readiness.source_binding_ready);
        assert!(!readiness.production_closeout_ready);
        assert!(readiness.success_ack_allowed);
        assert!(
            readiness
                .existing_rust_primitives
                .iter()
                .any(|primitive| primitive.rust_source_ref
                    == "rust/crates/api-shell/src/public_api/moments.rs::comment_on_moment")
        );
        assert!(
            readiness
                .existing_rust_primitives
                .iter()
                .any(|primitive| primitive.rust_source_ref
                    == "rust/crates/api-shell/src/public_api/moments.rs::generate_moment_ai_reply_closeout")
        );
        assert!(
            readiness
                .existing_rust_primitives
                .iter()
                .any(|primitive| primitive.rust_source_ref
                    == "rust/crates/api-shell/src/public_api/moments.rs::insert_ai_reply_query")
        );
        assert!(
            readiness
                .missing_worker_closeout_primitives
                .iter()
                .any(|gap| gap.gap
                    == "python_moment_ai_reply_old_consumer_shutdown_and_no_dual_proof")
        );
        assert!(
            readiness
                .stop_line
                .contains("source-bound closeout evidence only")
        );
        assert!(readiness.stop_line.contains("success-ack boundaries"));
        assert!(readiness.stop_line.contains("stop Python workers"));
        assert!(readiness.stop_line.contains("retire Python"));
    }

    #[test]
    fn moment_publish_contract_materializes_queue_policy_and_idempotency() {
        let plan = build_moment_publish_worker_message_plan(
            USER_ID,
            CHARACTER_ID,
            "fixed_time",
            "2026-05-22T10:30Z",
        )
        .expect("moment publish plan");

        assert_eq!(plan.domain, MOMENTS_WORKER_DOMAIN);
        assert_eq!(plan.queue_name, MOMENTS_WORKER_QUEUE_NAME);
        assert_eq!(
            plan.dead_letter_queue_name,
            MOMENTS_WORKER_DEAD_LETTER_QUEUE_NAME
        );
        assert_eq!(plan.task_name, MOMENT_PUBLISH_EXECUTE_TASK_NAME);
        assert!(
            plan.idempotency_key
                .contains("moment_publish:2026-05-22T10:30Z")
        );
        assert_eq!(plan.max_attempts, MOMENTS_DIARY_WORKER_MAX_ATTEMPTS);
        assert!(
            plan.status_closeout_owner
                .contains("Python moment_publish_task remains rollback/current")
        );
        assert_eq!(plan.stop_line, MOMENTS_DIARY_WORKER_CONTRACT_STOP_LINE);
    }

    #[test]
    fn moment_publish_contract_rejects_noncanonical_idempotency_inputs() {
        assert_eq!(
            build_moment_publish_worker_message_plan(
                USER_ID,
                CHARACTER_ID,
                " fixed_time ",
                "2026-05-22T10:30Z",
            )
            .unwrap_err(),
            MomentsDiaryWorkerContractError::NonCanonicalTriggerType
        );
        assert_eq!(
            build_moment_publish_worker_message_plan(
                USER_ID,
                CHARACTER_ID,
                "fixed_time",
                " 2026-05-22T10:30Z ",
            )
            .unwrap_err(),
            MomentsDiaryWorkerContractError::NonCanonicalRequestKey
        );
    }

    #[test]
    fn ai_reply_contract_uses_comment_interaction_as_idempotency_key() {
        let plan = build_moment_ai_reply_worker_message_plan(
            USER_ID,
            CHARACTER_ID,
            MOMENT_ID,
            INTERACTION_ID,
            "moment content",
            "user comment",
        )
        .expect("ai reply plan");

        assert_eq!(plan.task_name, MOMENT_AI_REPLY_EXECUTE_TASK_NAME);
        assert_eq!(
            plan.idempotency_key,
            format!("moment_ai_reply:{INTERACTION_ID}")
        );
        assert!(
            plan.status_closeout_owner
                .contains("Python moment_ai_reply_task remains rollback/current")
        );
        assert!(matches!(
            plan.payload,
            MomentsDiaryWorkerExecuteTask::MomentAiReply { .. }
        ));
    }

    #[test]
    fn diary_generation_contract_keeps_python_owner_boundary_explicit() {
        let plan = build_diary_generation_worker_message_plan(USER_ID, CHARACTER_ID, "2026-05-22")
            .expect("diary plan");

        assert_eq!(plan.domain, DIARY_GENERATION_WORKER_DOMAIN);
        assert_eq!(plan.queue_name, DIARY_WORKER_QUEUE_NAME);
        assert_eq!(plan.task_name, DIARY_GENERATION_EXECUTE_TASK_NAME);
        assert!(plan.idempotency_key.contains("diary_generation:2026-05-22"));
        assert!(
            plan.status_closeout_owner
                .contains("Python diary_generation_task remains rollback/current")
        );
        assert!(plan.stop_line.contains("do not call LLMs"));
        assert!(plan.stop_line.contains("do not"));
        assert!(plan.stop_line.contains("stop Python workers"));
    }

    #[test]
    fn worker_message_plan_rejects_status_closeout_owner_mismatch() {
        let mut plan = build_moment_ai_reply_worker_message_plan(
            USER_ID,
            CHARACTER_ID,
            MOMENT_ID,
            INTERACTION_ID,
            "moment content",
            "user comment",
        )
        .expect("ai reply plan");
        plan.status_closeout_owner = "Rust source-bound AIDiaryEntry closeout; Python diary_generation_task remains rollback/current until old-consumer shutdown and no-dual proof";

        assert_eq!(
            build_moments_diary_worker_task_envelope(&plan).unwrap_err(),
            MomentsDiaryWorkerContractError::StatusCloseoutOwnerMismatch
        );
        assert_eq!(
            build_moments_diary_reliable_queue_message(&plan, 1_700_000_000_000).unwrap_err(),
            MomentsDiaryWorkerContractError::StatusCloseoutOwnerMismatch
        );
    }

    #[test]
    fn worker_message_plan_rejects_queue_policy_drift() {
        let plan = build_moment_publish_worker_message_plan(
            USER_ID,
            CHARACTER_ID,
            "fixed_time",
            "2026-05-22T10:30Z",
        )
        .expect("moment publish plan");

        let mut wrong_attempt_budget = plan.clone();
        wrong_attempt_budget.max_attempts += 1;
        assert_eq!(
            build_moments_diary_worker_task_envelope(&wrong_attempt_budget).unwrap_err(),
            MomentsDiaryWorkerContractError::WorkerPolicyMismatch
        );

        let mut wrong_visibility = plan.clone();
        wrong_visibility.visibility_timeout_ms += 1;
        assert_eq!(
            build_moments_diary_reliable_queue_message(&wrong_visibility, 1_700_000_000_000)
                .unwrap_err(),
            MomentsDiaryWorkerContractError::WorkerPolicyMismatch
        );

        let mut wrong_retry = plan;
        wrong_retry.retry_delay_ms += 1;
        assert_eq!(
            build_moments_diary_reliable_queue_names(&wrong_retry).unwrap_err(),
            MomentsDiaryWorkerContractError::WorkerPolicyMismatch
        );
    }

    #[test]
    fn worker_message_plan_rejects_domain_or_queue_lane_drift() {
        let plan = build_moment_publish_worker_message_plan(
            USER_ID,
            CHARACTER_ID,
            "fixed_time",
            "2026-05-22T10:30Z",
        )
        .expect("moment publish plan");

        let mut wrong_domain = plan.clone();
        wrong_domain.domain = DIARY_GENERATION_WORKER_DOMAIN;
        assert_eq!(
            build_moments_diary_reliable_queue_message(&wrong_domain, 1_700_000_000_000)
                .unwrap_err(),
            MomentsDiaryWorkerContractError::WorkerQueueLaneMismatch
        );

        let mut wrong_ready_queue = plan.clone();
        wrong_ready_queue.queue_name = DIARY_WORKER_QUEUE_NAME;
        assert_eq!(
            build_moments_diary_reliable_queue_names(&wrong_ready_queue).unwrap_err(),
            MomentsDiaryWorkerContractError::WorkerQueueLaneMismatch
        );

        let mut wrong_dead_letter_queue = plan;
        wrong_dead_letter_queue.dead_letter_queue_name = DIARY_WORKER_DEAD_LETTER_QUEUE_NAME;
        assert_eq!(
            build_moments_diary_worker_task_envelope(&wrong_dead_letter_queue).unwrap_err(),
            MomentsDiaryWorkerContractError::WorkerQueueLaneMismatch
        );
    }

    #[test]
    fn diary_generation_contract_rejects_noncanonical_target_date() {
        assert_eq!(
            build_diary_generation_worker_message_plan(USER_ID, CHARACTER_ID, " 2026-05-22 ")
                .unwrap_err(),
            MomentsDiaryWorkerContractError::NonCanonicalTargetDate
        );
        assert_eq!(
            build_diary_generation_worker_message_plan(USER_ID, CHARACTER_ID, "2026/05/22")
                .unwrap_err(),
            MomentsDiaryWorkerContractError::NonCanonicalTargetDate
        );
        assert_eq!(
            build_diary_generation_worker_message_plan(USER_ID, CHARACTER_ID, "2026-5-22")
                .unwrap_err(),
            MomentsDiaryWorkerContractError::NonCanonicalTargetDate
        );
        assert_eq!(
            build_diary_generation_worker_message_plan(USER_ID, CHARACTER_ID, "2026-02-30")
                .unwrap_err(),
            MomentsDiaryWorkerContractError::NonCanonicalTargetDate
        );
    }

    #[test]
    fn envelopes_round_trip_and_reject_task_payload_mismatch() {
        let plan = build_diary_generation_worker_message_plan(USER_ID, CHARACTER_ID, "2026-05-22")
            .expect("diary plan");
        let envelope =
            build_moments_diary_worker_task_envelope(&plan).expect("valid envelope plan");
        let raw = serde_json::to_string(&envelope).expect("serialize envelope");
        let parsed = parse_moments_diary_worker_task_envelope(&raw).expect("parse valid envelope");
        assert_eq!(parsed.task_name, DIARY_GENERATION_EXECUTE_TASK_NAME);
        assert_eq!(parsed.kwargs, envelope.kwargs);

        let wrong_task = raw.replace(
            DIARY_GENERATION_EXECUTE_TASK_NAME,
            MOMENT_PUBLISH_EXECUTE_TASK_NAME,
        );
        assert_eq!(
            parse_moments_diary_worker_task_envelope(&wrong_task).unwrap_err(),
            MomentsDiaryWorkerContractError::TaskNamePayloadMismatch
        );
    }

    #[test]
    fn reliable_queue_message_preserves_worker_contract_identity_without_enqueueing() {
        let plan = build_moment_publish_worker_message_plan(
            USER_ID,
            CHARACTER_ID,
            "fixed_time",
            "2026-05-22T10:30Z",
        )
        .expect("moment publish plan");

        let message = build_moments_diary_reliable_queue_message(&plan, 1_700_000_000_000)
            .expect("reliable queue message should build");

        assert_eq!(message.domain, MOMENTS_WORKER_DOMAIN);
        assert_eq!(message.task_name, MOMENT_PUBLISH_EXECUTE_TASK_NAME);
        assert_eq!(message.idempotency_key, plan.idempotency_key);
        assert_eq!(message.max_attempts, MOMENTS_DIARY_WORKER_MAX_ATTEMPTS);
        assert_eq!(message.attempts, 0);
        assert_eq!(message.created_at_epoch_ms, 1_700_000_000_000);
        assert_eq!(message.available_at_epoch_ms, 1_700_000_000_000);
        assert_eq!(
            message.payload,
            serde_json::to_value(&plan.payload).expect("payload should serialize")
        );
    }

    #[test]
    fn reliable_queue_enqueue_plan_preserves_ready_lane_without_enqueueing() {
        let plan = build_moment_publish_worker_message_plan(
            USER_ID,
            CHARACTER_ID,
            "fixed_time",
            "2026-05-22T10:30Z",
        )
        .expect("moment publish plan");
        let message = build_moments_diary_reliable_queue_message(&plan, 1_700_000_000_000)
            .expect("reliable queue message should build");

        let enqueue_plan = build_moments_diary_reliable_queue_enqueue_plan(&plan, &message)
            .expect("enqueue plan should build");

        assert_eq!(enqueue_plan.queue_name, MOMENTS_WORKER_QUEUE_NAME);
        assert_eq!(enqueue_plan.message, message);
        assert_eq!(
            serde_json::from_str::<crate::reliable_queue::ReliableQueueMessage>(
                &enqueue_plan.serialized_message
            )
            .expect("serialized enqueue message should parse"),
            enqueue_plan.message
        );

        let diary_plan =
            build_diary_generation_worker_message_plan(USER_ID, CHARACTER_ID, "2026-05-22")
                .expect("diary plan");
        assert_eq!(
            build_moments_diary_reliable_queue_enqueue_plan(&diary_plan, &enqueue_plan.message)
                .unwrap_err(),
            MomentsDiaryWorkerContractError::ReliableQueueMessageMismatch
        );
    }

    #[test]
    fn reliable_queue_claim_inspection_materializes_validated_worker_envelope_without_execution() {
        let plan = build_moment_publish_worker_message_plan(
            USER_ID,
            CHARACTER_ID,
            "fixed_time",
            "2026-05-22T10:30Z",
        )
        .expect("moment publish plan");
        let message = build_moments_diary_reliable_queue_message(&plan, 1_700_000_000_000)
            .expect("reliable queue message should build");
        let lease = crate::reliable_queue::claim_reliable_queue_message(
            message,
            "moments-worker-1",
            1_700_000_000_100,
            30_000,
        )
        .expect("canonical processing key should claim");

        let inspection = inspect_moments_diary_reliable_queue_claim(&lease.message)
            .expect("claim inspection should materialize envelope");

        assert_eq!(inspection.domain, MOMENTS_WORKER_DOMAIN);
        assert_eq!(inspection.task_name, MOMENT_PUBLISH_EXECUTE_TASK_NAME);
        assert_eq!(inspection.idempotency_key, plan.idempotency_key);
        assert_eq!(inspection.attempts, 1);
        assert_eq!(inspection.max_attempts, MOMENTS_DIARY_WORKER_MAX_ATTEMPTS);
        assert_eq!(
            inspection.status_closeout_owner,
            "Rust source-bound AIMoment publish closeout; Python moment_publish_task remains rollback/current until old-consumer shutdown and no-dual proof"
        );
        assert_eq!(inspection.envelope.task_id, lease.message.id);
        assert_eq!(
            inspection.envelope.task_name,
            MOMENT_PUBLISH_EXECUTE_TASK_NAME
        );
        assert_eq!(inspection.envelope.kwargs, plan.payload);
        assert_eq!(inspection.envelope.attempts, 1);
        assert_eq!(
            inspection.envelope.max_attempts,
            MOMENTS_DIARY_WORKER_MAX_ATTEMPTS
        );
        assert_eq!(inspection.envelope.last_error, None);
        assert_eq!(
            inspection.stop_line,
            MOMENTS_DIARY_WORKER_CONTRACT_STOP_LINE
        );
    }

    #[test]
    fn reliable_queue_claim_inspection_rejects_noncanonical_worker_payload_identity() {
        let plan = build_moment_publish_worker_message_plan(
            USER_ID,
            CHARACTER_ID,
            "fixed_time",
            "2026-05-22T10:30Z",
        )
        .expect("moment publish plan");
        let mut message = build_moments_diary_reliable_queue_message(&plan, 1_700_000_000_000)
            .expect("reliable queue message should build");
        message.payload = serde_json::to_value(MomentsDiaryWorkerExecuteTask::MomentPublish {
            user_id: USER_ID,
            character_id: CHARACTER_ID,
            trigger_type: " fixed_time ".to_string(),
            request_key: "2026-05-22T10:30Z".to_string(),
        })
        .expect("payload should serialize");

        assert_eq!(
            inspect_moments_diary_reliable_queue_claim(&message).unwrap_err(),
            MomentsDiaryWorkerContractError::NonCanonicalTriggerType
        );

        let mut noncanonical_identity =
            build_moments_diary_reliable_queue_message(&plan, 1_700_000_000_000)
                .expect("reliable queue message should build");
        noncanonical_identity.idempotency_key = format!(" {} ", plan.idempotency_key);
        assert_eq!(
            inspect_moments_diary_reliable_queue_claim(&noncanonical_identity).unwrap_err(),
            MomentsDiaryWorkerContractError::ReliableQueueBuild(
                ReliableQueueBuildError::NonCanonicalIdempotencyKey,
            )
        );

        message.payload = serde_json::to_value(MomentsDiaryWorkerExecuteTask::DiaryGenerate {
            user_id: USER_ID,
            character_id: CHARACTER_ID,
            target_date: " 2026-05-22 ".to_string(),
        })
        .expect("payload should serialize");
        message.domain = DIARY_GENERATION_WORKER_DOMAIN.to_string();
        message.task_name = DIARY_GENERATION_EXECUTE_TASK_NAME.to_string();
        message.idempotency_key = format!("diary_generation:2026-05-22:{USER_ID}:{CHARACTER_ID}");

        assert_eq!(
            inspect_moments_diary_reliable_queue_claim(&message).unwrap_err(),
            MomentsDiaryWorkerContractError::NonCanonicalTargetDate
        );
    }

    #[test]
    fn reliable_queue_claim_inspection_accepts_diary_generation_claim_without_execution() {
        let plan = build_diary_generation_worker_message_plan(USER_ID, CHARACTER_ID, "2026-05-22")
            .expect("diary plan");
        let mut message = build_moments_diary_reliable_queue_message(&plan, 1_700_000_000_000)
            .expect("reliable queue message should build");
        message.attempts = 2;

        let inspection = inspect_moments_diary_reliable_queue_claim(&message)
            .expect("diary claim inspection should materialize envelope");

        assert_eq!(inspection.domain, DIARY_GENERATION_WORKER_DOMAIN);
        assert_eq!(inspection.task_name, DIARY_GENERATION_EXECUTE_TASK_NAME);
        assert_eq!(inspection.envelope.kwargs, plan.payload);
        assert_eq!(inspection.envelope.attempts, 2);
    }

    #[test]
    fn reliable_queue_claim_inspection_rejects_cross_domain_or_payload_mismatch() {
        let plan = build_moment_publish_worker_message_plan(
            USER_ID,
            CHARACTER_ID,
            "fixed_time",
            "2026-05-22T10:30Z",
        )
        .expect("moment publish plan");
        let mut message = build_moments_diary_reliable_queue_message(&plan, 1_700_000_000_000)
            .expect("reliable queue message should build");
        message.domain = DIARY_GENERATION_WORKER_DOMAIN.to_string();
        assert_eq!(
            inspect_moments_diary_reliable_queue_claim(&message).unwrap_err(),
            MomentsDiaryWorkerContractError::TaskNamePayloadMismatch
        );

        let mut message = build_moments_diary_reliable_queue_message(&plan, 1_700_000_000_000)
            .expect("reliable queue message should build");
        message.idempotency_key = "moment_publish:wrong-idempotency-key".to_string();
        assert_eq!(
            inspect_moments_diary_reliable_queue_claim(&message).unwrap_err(),
            MomentsDiaryWorkerContractError::ReliableQueueMessageMismatch
        );

        let mut message = build_moments_diary_reliable_queue_message(&plan, 1_700_000_000_000)
            .expect("reliable queue message should build");
        message.payload = serde_json::to_value(MomentsDiaryWorkerExecuteTask::DiaryGenerate {
            user_id: USER_ID,
            character_id: CHARACTER_ID,
            target_date: "2026-05-22".to_string(),
        })
        .expect("payload should serialize");
        assert_eq!(
            inspect_moments_diary_reliable_queue_claim(&message).unwrap_err(),
            MomentsDiaryWorkerContractError::TaskNamePayloadMismatch
        );

        let mut message = build_moments_diary_reliable_queue_message(&plan, 1_700_000_000_000)
            .expect("reliable queue message should build");
        message.attempts = message.max_attempts + 1;
        assert_eq!(
            inspect_moments_diary_reliable_queue_claim(&message).unwrap_err(),
            MomentsDiaryWorkerContractError::InvalidAttemptBudget
        );
    }

    #[test]
    fn reliable_queue_claim_ack_plan_targets_processing_payload_without_ack_mutation() {
        let plan = build_moment_publish_worker_message_plan(
            USER_ID,
            CHARACTER_ID,
            "fixed_time",
            "2026-05-22T10:30Z",
        )
        .expect("moment publish plan");
        let message = build_moments_diary_reliable_queue_message(&plan, 1_700_000_000_000)
            .expect("reliable queue message should build");
        let original_message_id = message.id;
        let lease = crate::reliable_queue::claim_reliable_queue_message(
            message,
            "moments-worker-ack",
            1_700_000_000_100,
            MOMENTS_DIARY_WORKER_VISIBILITY_TIMEOUT_MS,
        )
        .expect("canonical processing key should claim");

        let ack_plan =
            build_moments_diary_reliable_queue_ack_plan(&lease).expect("ack plan should build");
        let processing_message: ReliableQueueMessage =
            serde_json::from_str(&ack_plan.serialized_processing_message)
                .expect("processing message should parse");

        assert_eq!(ack_plan.domain, MOMENTS_WORKER_DOMAIN);
        assert_eq!(ack_plan.task_name, MOMENT_PUBLISH_EXECUTE_TASK_NAME);
        assert_eq!(ack_plan.processing_key, "moments-worker-ack");
        assert_eq!(
            ack_plan.processing_queue_name,
            "rust-moments-worker-processing"
        );
        assert_eq!(
            ack_plan.processing_deadline_set_name,
            "rust-moments-worker-processing-deadline"
        );
        assert_eq!(ack_plan.ack.message_id, original_message_id);
        assert_eq!(ack_plan.ack.processing_key, "moments-worker-ack");
        assert_eq!(processing_message.id, original_message_id);
        assert_eq!(processing_message.attempts, 0);
        assert_eq!(
            processing_message.task_name,
            MOMENT_PUBLISH_EXECUTE_TASK_NAME
        );
        assert_eq!(ack_plan.stop_line, MOMENTS_DIARY_WORKER_CONTRACT_STOP_LINE);
    }

    #[test]
    fn reliable_queue_claim_failure_plan_materializes_retry_without_retry_mutation() {
        let plan = build_diary_generation_worker_message_plan(USER_ID, CHARACTER_ID, "2026-05-22")
            .expect("diary plan");
        let message = build_moments_diary_reliable_queue_message(&plan, 1_700_000_000_000)
            .expect("reliable queue message should build");
        let lease = crate::reliable_queue::claim_reliable_queue_message(
            message,
            "diary-worker-retry",
            1_700_000_001_000,
            MOMENTS_DIARY_WORKER_VISIBILITY_TIMEOUT_MS,
        )
        .expect("canonical processing key should claim");

        let failure_plan = build_moments_diary_reliable_queue_failure_plan(
            &lease,
            "temporary diary provider failure",
            1_700_000_002_000,
        )
        .expect("failure plan should build");
        let processing_message: ReliableQueueMessage =
            serde_json::from_str(&failure_plan.serialized_processing_message)
                .expect("processing message should parse");

        assert_eq!(failure_plan.domain, DIARY_GENERATION_WORKER_DOMAIN);
        assert_eq!(failure_plan.processing_key, "diary-worker-retry");
        assert_eq!(
            failure_plan.processing_queue_name,
            "rust-diary-worker-processing"
        );
        assert_eq!(
            failure_plan.processing_deadline_set_name,
            "rust-diary-worker-processing-deadline"
        );
        assert_eq!(processing_message.attempts, 0);
        match failure_plan.failure {
            RedisReliableQueueFailurePlan::Retry(retry) => {
                assert_eq!(retry.queue_name, DIARY_WORKER_QUEUE_NAME);
                assert_eq!(retry.retry_at_epoch_ms, 1_700_000_062_000);
                let retry_message: ReliableQueueMessage =
                    serde_json::from_str(&retry.serialized_message)
                        .expect("retry message should parse");
                assert_eq!(retry_message.attempts, 1);
                assert_eq!(retry_message.available_at_epoch_ms, 1_700_000_062_000);
            }
            RedisReliableQueueFailurePlan::DeadLetter(_) => {
                panic!("first claimed diary failure should retry")
            }
        }
    }

    #[test]
    fn reliable_queue_claim_failure_plan_materializes_dead_letter_without_dead_letter_mutation() {
        let plan = build_moment_ai_reply_worker_message_plan(
            USER_ID,
            CHARACTER_ID,
            MOMENT_ID,
            INTERACTION_ID,
            "moment content",
            "user comment",
        )
        .expect("ai reply plan");
        let mut message = build_moments_diary_reliable_queue_message(&plan, 1_700_000_000_000)
            .expect("reliable queue message should build");
        message.attempts = MOMENTS_DIARY_WORKER_MAX_ATTEMPTS - 1;
        let lease = crate::reliable_queue::claim_reliable_queue_message(
            message,
            "moments-worker-dead-letter",
            1_700_000_001_000,
            MOMENTS_DIARY_WORKER_VISIBILITY_TIMEOUT_MS,
        )
        .expect("canonical processing key should claim");

        let failure_plan = build_moments_diary_reliable_queue_failure_plan(
            &lease,
            "permanent moments provider failure",
            1_700_000_002_000,
        )
        .expect("failure plan should build");

        match failure_plan.failure {
            RedisReliableQueueFailurePlan::DeadLetter(dead_letter) => {
                assert_eq!(
                    dead_letter.queue_name,
                    MOMENTS_WORKER_DEAD_LETTER_QUEUE_NAME
                );
                assert_eq!(
                    dead_letter.dead_letter.error,
                    "permanent moments provider failure"
                );
                assert_eq!(
                    dead_letter.dead_letter.failed_at_epoch_ms,
                    1_700_000_002_000
                );
                assert_eq!(
                    dead_letter.dead_letter.message.attempts,
                    MOMENTS_DIARY_WORKER_MAX_ATTEMPTS
                );
                assert!(
                    dead_letter
                        .serialized_dead_letter
                        .contains("permanent moments")
                );
            }
            RedisReliableQueueFailurePlan::Retry(_) => {
                panic!("max-attempt moments failure should dead-letter")
            }
        }
    }

    #[test]
    fn reliable_queue_claim_failure_plan_bounds_dead_letter_error_text() {
        let plan = build_moment_ai_reply_worker_message_plan(
            USER_ID,
            CHARACTER_ID,
            MOMENT_ID,
            INTERACTION_ID,
            "moment content",
            "user comment",
        )
        .expect("ai reply plan");
        let mut message = build_moments_diary_reliable_queue_message(&plan, 1_700_000_000_000)
            .expect("reliable queue message should build");
        message.attempts = MOMENTS_DIARY_WORKER_MAX_ATTEMPTS - 1;
        let lease = crate::reliable_queue::claim_reliable_queue_message(
            message,
            "moments-worker-bounded-dead-letter",
            1_700_000_001_000,
            MOMENTS_DIARY_WORKER_VISIBILITY_TIMEOUT_MS,
        )
        .expect("canonical processing key should claim");
        let long_error = "provider timeout ".repeat(MOMENTS_DIARY_WORKER_LAST_ERROR_MAX_CHARS);

        let failure_plan =
            build_moments_diary_reliable_queue_failure_plan(&lease, &long_error, 1_700_000_002_000)
                .expect("failure plan should build");

        match failure_plan.failure {
            RedisReliableQueueFailurePlan::DeadLetter(dead_letter) => {
                let expected_error: String = long_error
                    .chars()
                    .take(MOMENTS_DIARY_WORKER_LAST_ERROR_MAX_CHARS)
                    .collect();
                assert_eq!(dead_letter.dead_letter.error, expected_error);
                assert_eq!(
                    dead_letter.dead_letter.error.chars().count(),
                    MOMENTS_DIARY_WORKER_LAST_ERROR_MAX_CHARS
                );
                assert!(
                    dead_letter
                        .serialized_dead_letter
                        .contains("provider timeout")
                );
                assert!(long_error.chars().count() > dead_letter.dead_letter.error.chars().count());
            }
            RedisReliableQueueFailurePlan::Retry(_) => {
                panic!("max-attempt moments failure should dead-letter")
            }
        }
    }

    #[test]
    fn reliable_queue_claim_result_plans_reject_unclaimed_or_wrong_domain_leases() {
        let plan = build_moment_publish_worker_message_plan(
            USER_ID,
            CHARACTER_ID,
            "fixed_time",
            "2026-05-22T10:30Z",
        )
        .expect("moment publish plan");
        let message = build_moments_diary_reliable_queue_message(&plan, 1_700_000_000_000)
            .expect("reliable queue message should build");
        let unclaimed_lease = crate::reliable_queue::ReliableQueueLease {
            message: message.clone(),
            processing_key: "moments-worker-invalid".to_string(),
            leased_until_epoch_ms: 1_700_000_300_000,
        };
        assert_eq!(
            build_moments_diary_reliable_queue_ack_plan(&unclaimed_lease).unwrap_err(),
            MomentsDiaryWorkerContractError::ReliableQueueLeaseState
        );

        let noncanonical_processing_key = crate::reliable_queue::ReliableQueueLease {
            message: {
                let mut claimed_message = message.clone();
                claimed_message.attempts = claimed_message.attempts.saturating_add(1);
                claimed_message
            },
            processing_key: " moments-worker-invalid ".to_string(),
            leased_until_epoch_ms: 1_700_000_001_000 + MOMENTS_DIARY_WORKER_VISIBILITY_TIMEOUT_MS,
        };
        assert_eq!(
            build_moments_diary_reliable_queue_ack_plan(&noncanonical_processing_key).unwrap_err(),
            MomentsDiaryWorkerContractError::ReliableQueueLeaseState
        );

        let mut wrong_domain = crate::reliable_queue::claim_reliable_queue_message(
            message,
            "moments-worker-invalid",
            1_700_000_001_000,
            MOMENTS_DIARY_WORKER_VISIBILITY_TIMEOUT_MS,
        )
        .expect("canonical processing key should claim");
        wrong_domain.message.domain = "memory_writeback_execute".to_string();
        assert_eq!(
            build_moments_diary_reliable_queue_failure_plan(
                &wrong_domain,
                "wrong domain",
                1_700_000_002_000,
            )
            .unwrap_err(),
            MomentsDiaryWorkerContractError::UnexpectedTaskName
        );
    }

    #[test]
    fn reliable_queue_claim_cycle_inspection_materializes_expired_requeue_and_claim_without_io() {
        let plan = build_moment_publish_worker_message_plan(
            USER_ID,
            CHARACTER_ID,
            "fixed_time",
            "2026-05-22T10:30Z",
        )
        .expect("moment publish plan");
        let names = build_moments_diary_reliable_queue_names(&plan).expect("moments names");
        let expired_message = build_moments_diary_reliable_queue_message(&plan, 1_700_000_000_000)
            .expect("expired message should build");
        let expired_serialized =
            serde_json::to_string(&expired_message).expect("message should serialize");
        let expired = build_redis_reliable_queue_expired_requeue_plan(
            &names,
            expired_serialized.clone(),
            1_700_000_010_000,
        )
        .expect("expired requeue plan should build");
        let claim_message = build_moments_diary_reliable_queue_message(&plan, 1_700_000_009_000)
            .expect("claim message should build");
        let claim_serialized =
            serde_json::to_string(&claim_message).expect("claim message should serialize");
        let claim = build_redis_reliable_queue_claim_plan(
            &names,
            claim_serialized,
            "moments-worker-cycle",
            1_700_000_010_000,
            MOMENTS_DIARY_WORKER_VISIBILITY_TIMEOUT_MS,
        )
        .expect("claim plan should build");
        let cycle = build_redis_reliable_queue_claim_cycle_plan(
            &names,
            "moments-worker-cycle",
            1_700_000_010_000,
            MOMENTS_DIARY_WORKER_VISIBILITY_TIMEOUT_MS,
            4,
            vec![expired.clone()],
            Some(claim.clone()),
        )
        .expect("claim cycle should build");

        let inspection = inspect_moments_diary_reliable_queue_claim_cycle(&cycle)
            .expect("claim cycle inspection should build");

        assert_eq!(inspection.domain, MOMENTS_WORKER_DOMAIN);
        assert_eq!(inspection.processing_key, "moments-worker-cycle");
        assert_eq!(inspection.max_expired_requeues, 4);
        assert_eq!(inspection.ready_queue_name, MOMENTS_WORKER_QUEUE_NAME);
        assert_eq!(
            inspection.processing_queue_name,
            "rust-moments-worker-processing"
        );
        assert_eq!(
            inspection.processing_deadline_set_name,
            "rust-moments-worker-processing-deadline"
        );
        assert_eq!(inspection.expired_requeues.len(), 1);
        assert_eq!(
            inspection.expired_requeues[0].serialized_message,
            expired_serialized
        );
        assert_eq!(
            inspection.expired_requeues[0].inspection.envelope.task_name,
            MOMENT_PUBLISH_EXECUTE_TASK_NAME
        );
        assert_eq!(
            inspection.claim.expect("claim should be present").attempts,
            claim.lease.message.attempts
        );
        assert_eq!(
            inspection.stop_line,
            MOMENTS_DIARY_WORKER_CONTRACT_STOP_LINE
        );
    }

    #[test]
    fn reliable_queue_claim_cycle_inspection_accepts_empty_diary_cycle_without_claim() {
        let plan = build_diary_generation_worker_message_plan(USER_ID, CHARACTER_ID, "2026-05-22")
            .expect("diary plan");
        let names = build_moments_diary_reliable_queue_names(&plan).expect("diary names");
        let cycle = build_redis_reliable_queue_claim_cycle_plan(
            &names,
            "diary-worker-cycle",
            1_700_000_010_000,
            MOMENTS_DIARY_WORKER_VISIBILITY_TIMEOUT_MS,
            0,
            Vec::new(),
            None,
        )
        .expect("empty diary cycle should build");

        let inspection = inspect_moments_diary_reliable_queue_claim_cycle(&cycle)
            .expect("empty diary cycle inspection should build");

        assert_eq!(inspection.domain, DIARY_GENERATION_WORKER_DOMAIN);
        assert_eq!(inspection.processing_key, "diary-worker-cycle");
        assert!(inspection.expired_requeues.is_empty());
        assert!(inspection.claim.is_none());
        assert_eq!(inspection.ready_queue_name, DIARY_WORKER_QUEUE_NAME);
    }

    #[test]
    fn reliable_queue_claim_cycle_inspection_accepts_configured_moments_and_diary_lanes() {
        let moments_plan = build_moment_publish_worker_message_plan(
            USER_ID,
            CHARACTER_ID,
            "fixed_time",
            "2026-05-22T10:30Z",
        )
        .expect("moment publish plan");
        let moments_names = RedisReliableQueueNames {
            ready_queue_name: "moments-custom".to_string(),
            processing_queue_name: "moments-custom-processing".to_string(),
            processing_deadline_set_name: "moments-custom-processing-deadline".to_string(),
            dead_letter_queue_name: "moments-custom-dead-letter".to_string(),
        };
        let moments_message =
            build_moments_diary_reliable_queue_message(&moments_plan, 1_700_000_000_000)
                .expect("moments message should build");
        let moments_claim = build_redis_reliable_queue_claim_plan(
            &moments_names,
            serde_json::to_string(&moments_message).expect("moments message should serialize"),
            "moments-diary-worker-claim-once",
            1_700_000_010_000,
            MOMENTS_DIARY_WORKER_VISIBILITY_TIMEOUT_MS,
        )
        .expect("custom moments claim should build");
        let moments_cycle = build_redis_reliable_queue_claim_cycle_plan(
            &moments_names,
            "moments-diary-worker-claim-once",
            1_700_000_010_000,
            MOMENTS_DIARY_WORKER_VISIBILITY_TIMEOUT_MS,
            1,
            Vec::new(),
            Some(moments_claim),
        )
        .expect("custom moments claim cycle should build");

        let moments_inspection = inspect_moments_diary_reliable_queue_claim_cycle_for_domain(
            MOMENTS_WORKER_DOMAIN,
            &moments_cycle,
        )
        .expect("custom moments lane should inspect with explicit domain");

        assert_eq!(moments_inspection.domain, MOMENTS_WORKER_DOMAIN);
        assert_eq!(moments_inspection.ready_queue_name, "moments-custom");
        assert_eq!(
            moments_inspection.processing_queue_name,
            "moments-custom-processing"
        );
        assert_eq!(
            inspect_moments_diary_reliable_queue_claim_cycle(&moments_cycle).unwrap_err(),
            MomentsDiaryWorkerContractError::ReliableQueueClaimCyclePlan
        );

        let diary_plan =
            build_diary_generation_worker_message_plan(USER_ID, CHARACTER_ID, "2026-05-22")
                .expect("diary plan");
        let diary_names = RedisReliableQueueNames {
            ready_queue_name: "diary-custom".to_string(),
            processing_queue_name: "diary-custom-processing".to_string(),
            processing_deadline_set_name: "diary-custom-processing-deadline".to_string(),
            dead_letter_queue_name: "diary-custom-dead-letter".to_string(),
        };
        let diary_message =
            build_moments_diary_reliable_queue_message(&diary_plan, 1_700_000_000_000)
                .expect("diary message should build");
        let diary_expired = build_redis_reliable_queue_expired_requeue_plan(
            &diary_names,
            serde_json::to_string(&diary_message).expect("diary message should serialize"),
            1_700_000_010_000,
        )
        .expect("custom diary expired requeue should build");
        let diary_cycle = build_redis_reliable_queue_claim_cycle_plan(
            &diary_names,
            "moments-diary-worker-claim-once",
            1_700_000_010_000,
            MOMENTS_DIARY_WORKER_VISIBILITY_TIMEOUT_MS,
            1,
            vec![diary_expired],
            None,
        )
        .expect("custom diary claim cycle should build");

        let diary_inspection = inspect_moments_diary_reliable_queue_claim_cycle_for_domain(
            DIARY_GENERATION_WORKER_DOMAIN,
            &diary_cycle,
        )
        .expect("custom diary lane should inspect with explicit domain");

        assert_eq!(diary_inspection.domain, DIARY_GENERATION_WORKER_DOMAIN);
        assert_eq!(diary_inspection.ready_queue_name, "diary-custom");
        assert_eq!(diary_inspection.expired_requeues.len(), 1);
        assert!(diary_inspection.claim.is_none());
    }

    #[test]
    fn reliable_queue_claim_cycle_inspection_for_domain_rejects_invalid_domain() {
        let plan = build_moment_publish_worker_message_plan(
            USER_ID,
            CHARACTER_ID,
            "fixed_time",
            "2026-05-22T10:30Z",
        )
        .expect("moment publish plan");
        let names = build_moments_diary_reliable_queue_names(&plan).expect("moments names");
        let cycle = build_redis_reliable_queue_claim_cycle_plan(
            &names,
            "moments-worker-cycle",
            1_700_000_010_000,
            MOMENTS_DIARY_WORKER_VISIBILITY_TIMEOUT_MS,
            0,
            Vec::new(),
            None,
        )
        .expect("claim cycle should build");

        assert_eq!(
            inspect_moments_diary_reliable_queue_claim_cycle_for_domain(
                "unknown_moments_diary_domain",
                &cycle,
            )
            .unwrap_err(),
            MomentsDiaryWorkerContractError::ReliableQueueClaimCyclePlan
        );
    }

    #[test]
    fn reliable_queue_claim_cycle_inspection_rejects_noncanonical_processing_key_without_claim() {
        let plan = build_diary_generation_worker_message_plan(USER_ID, CHARACTER_ID, "2026-05-22")
            .expect("diary plan");
        let names = build_moments_diary_reliable_queue_names(&plan).expect("diary names");
        let mut cycle = build_redis_reliable_queue_claim_cycle_plan(
            &names,
            "diary-worker-cycle",
            1_700_000_010_000,
            MOMENTS_DIARY_WORKER_VISIBILITY_TIMEOUT_MS,
            0,
            Vec::new(),
            None,
        )
        .expect("empty diary cycle should build");

        cycle.processing_key = " diary-worker-cycle ".to_string();

        assert_eq!(
            inspect_moments_diary_reliable_queue_claim_cycle(&cycle).unwrap_err(),
            MomentsDiaryWorkerContractError::ReliableQueueClaimCyclePlan
        );
        assert_eq!(
            inspect_moments_diary_reliable_queue_claim_cycle_for_domain(
                DIARY_GENERATION_WORKER_DOMAIN,
                &cycle,
            )
            .unwrap_err(),
            MomentsDiaryWorkerContractError::ReliableQueueClaimCyclePlan
        );
    }

    #[test]
    fn reliable_queue_claim_cycle_inspection_rejects_visibility_timeout_drift() {
        let plan = build_diary_generation_worker_message_plan(USER_ID, CHARACTER_ID, "2026-05-22")
            .expect("diary plan");
        let names = build_moments_diary_reliable_queue_names(&plan).expect("diary names");
        let cycle = build_redis_reliable_queue_claim_cycle_plan(
            &names,
            "diary-worker-cycle",
            1_700_000_010_000,
            MOMENTS_DIARY_WORKER_VISIBILITY_TIMEOUT_MS + 1,
            0,
            Vec::new(),
            None,
        )
        .expect("empty diary cycle should build");

        assert_eq!(
            inspect_moments_diary_reliable_queue_claim_cycle(&cycle).unwrap_err(),
            MomentsDiaryWorkerContractError::ReliableQueueClaimCyclePlan
        );
        assert_eq!(
            inspect_moments_diary_reliable_queue_claim_cycle_for_domain(
                DIARY_GENERATION_WORKER_DOMAIN,
                &cycle,
            )
            .unwrap_err(),
            MomentsDiaryWorkerContractError::ReliableQueueClaimCyclePlan
        );
    }

    #[test]
    fn reliable_queue_claim_cycle_inspection_for_domain_rejects_mismatched_configured_requeue_lane()
    {
        let plan = build_moment_publish_worker_message_plan(
            USER_ID,
            CHARACTER_ID,
            "fixed_time",
            "2026-05-22T10:30Z",
        )
        .expect("moment publish plan");
        let names = RedisReliableQueueNames {
            ready_queue_name: "moments-custom".to_string(),
            processing_queue_name: "moments-custom-processing".to_string(),
            processing_deadline_set_name: "moments-custom-processing-deadline".to_string(),
            dead_letter_queue_name: "moments-custom-dead-letter".to_string(),
        };
        let message = build_moments_diary_reliable_queue_message(&plan, 1_700_000_000_000)
            .expect("message should build");
        let mut expired = build_redis_reliable_queue_expired_requeue_plan(
            &names,
            serde_json::to_string(&message).expect("message should serialize"),
            1_700_000_010_000,
        )
        .expect("expired requeue should build");
        expired.ready_queue_name = "moments-other".to_string();
        expired.processing_queue_name = "moments-other-processing".to_string();
        expired.processing_deadline_set_name = "moments-other-processing-deadline".to_string();
        let cycle = RedisReliableQueueClaimCyclePlan {
            processing_key: "moments-diary-worker-claim-once".to_string(),
            claimed_at_epoch_ms: 1_700_000_010_000,
            visibility_timeout_ms: MOMENTS_DIARY_WORKER_VISIBILITY_TIMEOUT_MS,
            max_expired_requeues: 1,
            expired_requeue_batch: RedisReliableQueueExpiredRequeueBatch {
                processing_queue_name: names.processing_queue_name,
                ready_queue_name: names.ready_queue_name,
                processing_deadline_set_name: names.processing_deadline_set_name,
                max_messages: 1,
                requeued_at_epoch_ms: 1_700_000_010_000,
                requeued_messages: vec![expired],
            },
            claim: None,
        };

        assert_eq!(
            inspect_moments_diary_reliable_queue_claim_cycle_for_domain(
                MOMENTS_WORKER_DOMAIN,
                &cycle,
            )
            .unwrap_err(),
            MomentsDiaryWorkerContractError::ReliableQueueClaimCyclePlan
        );
    }

    #[test]
    fn reliable_queue_claim_cycle_inspection_rejects_mismatched_requeue_or_claim_lane() {
        let moments_plan = build_moment_publish_worker_message_plan(
            USER_ID,
            CHARACTER_ID,
            "fixed_time",
            "2026-05-22T10:30Z",
        )
        .expect("moment publish plan");
        let diary_plan =
            build_diary_generation_worker_message_plan(USER_ID, CHARACTER_ID, "2026-05-22")
                .expect("diary plan");
        let moments_names =
            build_moments_diary_reliable_queue_names(&moments_plan).expect("moments names");
        let diary_names =
            build_moments_diary_reliable_queue_names(&diary_plan).expect("diary names");
        let moments_message =
            build_moments_diary_reliable_queue_message(&moments_plan, 1_700_000_000_000)
                .expect("moments message should build");
        let stale_timestamp_expired = build_redis_reliable_queue_expired_requeue_plan(
            &moments_names,
            serde_json::to_string(&moments_message).expect("moments message should serialize"),
            1_700_000_009_000,
        )
        .expect("moments expired requeue plan should build");
        let stale_timestamp_cycle = RedisReliableQueueClaimCyclePlan {
            processing_key: "moments-worker-cycle".to_string(),
            claimed_at_epoch_ms: 1_700_000_010_000,
            visibility_timeout_ms: MOMENTS_DIARY_WORKER_VISIBILITY_TIMEOUT_MS,
            max_expired_requeues: 1,
            expired_requeue_batch: RedisReliableQueueExpiredRequeueBatch {
                processing_queue_name: moments_names.processing_queue_name.clone(),
                ready_queue_name: moments_names.ready_queue_name.clone(),
                processing_deadline_set_name: moments_names.processing_deadline_set_name.clone(),
                max_messages: 1,
                requeued_at_epoch_ms: 1_700_000_010_000,
                requeued_messages: vec![stale_timestamp_expired],
            },
            claim: None,
        };
        assert_eq!(
            inspect_moments_diary_reliable_queue_claim_cycle(&stale_timestamp_cycle).unwrap_err(),
            MomentsDiaryWorkerContractError::ReliableQueueClaimCyclePlan
        );

        let diary_message =
            build_moments_diary_reliable_queue_message(&diary_plan, 1_700_000_000_000)
                .expect("diary message should build");
        let diary_expired = build_redis_reliable_queue_expired_requeue_plan(
            &diary_names,
            serde_json::to_string(&diary_message).expect("diary message should serialize"),
            1_700_000_010_000,
        )
        .expect("diary expired requeue plan should build");
        let mismatched_requeue_cycle = RedisReliableQueueClaimCyclePlan {
            processing_key: "moments-worker-cycle".to_string(),
            claimed_at_epoch_ms: 1_700_000_010_000,
            visibility_timeout_ms: MOMENTS_DIARY_WORKER_VISIBILITY_TIMEOUT_MS,
            max_expired_requeues: 1,
            expired_requeue_batch: RedisReliableQueueExpiredRequeueBatch {
                processing_queue_name: moments_names.processing_queue_name.clone(),
                ready_queue_name: moments_names.ready_queue_name.clone(),
                processing_deadline_set_name: moments_names.processing_deadline_set_name.clone(),
                max_messages: 1,
                requeued_at_epoch_ms: 1_700_000_010_000,
                requeued_messages: vec![diary_expired],
            },
            claim: None,
        };
        assert_eq!(
            inspect_moments_diary_reliable_queue_claim_cycle(&mismatched_requeue_cycle)
                .unwrap_err(),
            MomentsDiaryWorkerContractError::ReliableQueueClaimCyclePlan
        );

        let diary_claim = build_redis_reliable_queue_claim_plan(
            &diary_names,
            serde_json::to_string(&diary_message).expect("diary message should serialize"),
            "moments-worker-cycle",
            1_700_000_010_000,
            MOMENTS_DIARY_WORKER_VISIBILITY_TIMEOUT_MS,
        )
        .expect("diary claim should build");
        let mismatched_claim_cycle = RedisReliableQueueClaimCyclePlan {
            processing_key: "moments-worker-cycle".to_string(),
            claimed_at_epoch_ms: 1_700_000_010_000,
            visibility_timeout_ms: MOMENTS_DIARY_WORKER_VISIBILITY_TIMEOUT_MS,
            max_expired_requeues: 0,
            expired_requeue_batch: RedisReliableQueueExpiredRequeueBatch {
                processing_queue_name: moments_names.processing_queue_name,
                ready_queue_name: moments_names.ready_queue_name,
                processing_deadline_set_name: moments_names.processing_deadline_set_name,
                max_messages: 0,
                requeued_at_epoch_ms: 1_700_000_010_000,
                requeued_messages: Vec::new(),
            },
            claim: Some(diary_claim),
        };
        assert_eq!(
            inspect_moments_diary_reliable_queue_claim_cycle(&mismatched_claim_cycle).unwrap_err(),
            MomentsDiaryWorkerContractError::ReliableQueueClaimCyclePlan
        );
    }

    #[test]
    fn reliable_queue_claim_cycle_inspection_rejects_claim_lease_deadline_drift() {
        let plan = build_moment_publish_worker_message_plan(
            USER_ID,
            CHARACTER_ID,
            "fixed_time",
            "2026-05-22T10:30Z",
        )
        .expect("moment publish plan");
        let names = build_moments_diary_reliable_queue_names(&plan).expect("moments names");
        let message = build_moments_diary_reliable_queue_message(&plan, 1_700_000_000_000)
            .expect("moments message should build");
        let mut claim = build_redis_reliable_queue_claim_plan(
            &names,
            serde_json::to_string(&message).expect("moments message should serialize"),
            "moments-worker-cycle",
            1_700_000_010_000,
            MOMENTS_DIARY_WORKER_VISIBILITY_TIMEOUT_MS,
        )
        .expect("moments claim should build");
        claim.lease.leased_until_epoch_ms += 1;
        let cycle = build_redis_reliable_queue_claim_cycle_plan(
            &names,
            "moments-worker-cycle",
            1_700_000_010_000,
            MOMENTS_DIARY_WORKER_VISIBILITY_TIMEOUT_MS,
            0,
            Vec::new(),
            Some(claim),
        )
        .expect("claim cycle should build");

        assert_eq!(
            inspect_moments_diary_reliable_queue_claim_cycle(&cycle).unwrap_err(),
            MomentsDiaryWorkerContractError::ReliableQueueClaimCyclePlan
        );
    }

    #[test]
    fn reliable_queue_claim_cycle_inspection_rejects_expired_requeue_count_drift() {
        let plan = build_moment_publish_worker_message_plan(
            USER_ID,
            CHARACTER_ID,
            "fixed_time",
            "2026-05-22T10:30Z",
        )
        .expect("moment publish plan");
        let names = build_moments_diary_reliable_queue_names(&plan).expect("moments names");
        let first_message = build_moments_diary_reliable_queue_message(&plan, 1_700_000_000_000)
            .expect("first expired message should build");
        let second_message = build_moments_diary_reliable_queue_message(&plan, 1_700_000_000_001)
            .expect("second expired message should build");
        let first_expired = build_redis_reliable_queue_expired_requeue_plan(
            &names,
            serde_json::to_string(&first_message).expect("first message should serialize"),
            1_700_000_010_000,
        )
        .expect("first expired requeue should build");
        let second_expired = build_redis_reliable_queue_expired_requeue_plan(
            &names,
            serde_json::to_string(&second_message).expect("second message should serialize"),
            1_700_000_010_000,
        )
        .expect("second expired requeue should build");
        let cycle = build_redis_reliable_queue_claim_cycle_plan(
            &names,
            "moments-worker-cycle",
            1_700_000_010_000,
            MOMENTS_DIARY_WORKER_VISIBILITY_TIMEOUT_MS,
            1,
            vec![first_expired, second_expired],
            None,
        )
        .expect("claim cycle with too many expired requeues should build");

        assert_eq!(
            inspect_moments_diary_reliable_queue_claim_cycle(&cycle).unwrap_err(),
            MomentsDiaryWorkerContractError::ReliableQueueClaimCyclePlan
        );
    }

    #[test]
    fn reliable_queue_claim_cycle_inspection_rejects_malformed_requeue_payload() {
        let plan = build_moment_publish_worker_message_plan(
            USER_ID,
            CHARACTER_ID,
            "fixed_time",
            "2026-05-22T10:30Z",
        )
        .expect("moment publish plan");
        let names = build_moments_diary_reliable_queue_names(&plan).expect("moments names");
        let cycle = RedisReliableQueueClaimCyclePlan {
            processing_key: "moments-worker-cycle".to_string(),
            claimed_at_epoch_ms: 1_700_000_010_000,
            visibility_timeout_ms: MOMENTS_DIARY_WORKER_VISIBILITY_TIMEOUT_MS,
            max_expired_requeues: 1,
            expired_requeue_batch: RedisReliableQueueExpiredRequeueBatch {
                processing_queue_name: names.processing_queue_name,
                ready_queue_name: names.ready_queue_name,
                processing_deadline_set_name: names.processing_deadline_set_name,
                max_messages: 1,
                requeued_at_epoch_ms: 1_700_000_010_000,
                requeued_messages: vec![RedisReliableQueueExpiredRequeuePlan {
                    processing_queue_name: "rust-moments-worker-processing".to_string(),
                    ready_queue_name: MOMENTS_WORKER_QUEUE_NAME.to_string(),
                    processing_deadline_set_name: "rust-moments-worker-processing-deadline"
                        .to_string(),
                    serialized_message: "{not-json".to_string(),
                    requeued_at_epoch_ms: 1_700_000_010_000,
                }],
            },
            claim: None,
        };

        assert_eq!(
            inspect_moments_diary_reliable_queue_claim_cycle(&cycle).unwrap_err(),
            MomentsDiaryWorkerContractError::PayloadSerialization
        );
    }

    #[test]
    fn reliable_queue_names_preserve_worker_ready_processing_deadline_and_dead_letter_lanes() {
        let moments_plan = build_moment_publish_worker_message_plan(
            USER_ID,
            CHARACTER_ID,
            "fixed_time",
            "2026-05-22T10:30Z",
        )
        .expect("moment publish plan");
        let moments_names =
            build_moments_diary_reliable_queue_names(&moments_plan).expect("moments names");

        assert_eq!(moments_names.ready_queue_name, MOMENTS_WORKER_QUEUE_NAME);
        assert_eq!(
            moments_names.processing_queue_name,
            "rust-moments-worker-processing"
        );
        assert_eq!(
            moments_names.processing_deadline_set_name,
            "rust-moments-worker-processing-deadline"
        );
        assert_eq!(
            moments_names.dead_letter_queue_name,
            MOMENTS_WORKER_DEAD_LETTER_QUEUE_NAME
        );

        let diary_plan =
            build_diary_generation_worker_message_plan(USER_ID, CHARACTER_ID, "2026-05-22")
                .expect("diary plan");
        let diary_names =
            build_moments_diary_reliable_queue_names(&diary_plan).expect("diary names");

        assert_eq!(diary_names.ready_queue_name, DIARY_WORKER_QUEUE_NAME);
        assert_eq!(
            diary_names.processing_queue_name,
            "rust-diary-worker-processing"
        );
        assert_eq!(
            diary_names.processing_deadline_set_name,
            "rust-diary-worker-processing-deadline"
        );
        assert_eq!(
            diary_names.dead_letter_queue_name,
            "rust-diary-worker-dead-letter"
        );
    }

    #[test]
    fn failure_disposition_retries_then_dead_letters() {
        let plan = build_moment_publish_worker_message_plan(
            USER_ID,
            CHARACTER_ID,
            "random",
            "manual-request-1",
        )
        .expect("moment publish plan");
        let mut envelope =
            build_moments_diary_worker_task_envelope(&plan).expect("valid envelope plan");

        let retry = materialize_moments_diary_worker_failure_disposition(
            envelope.clone(),
            "temporary provider failure",
        )
        .expect("retry disposition");
        let MomentsDiaryWorkerFailureDisposition::Retry(retry_envelope) = retry else {
            panic!("first failure should retry");
        };
        assert_eq!(retry_envelope.attempts, 1);
        assert_eq!(
            retry_envelope.last_error.as_deref(),
            Some("temporary provider failure")
        );

        envelope.attempts = envelope.max_attempts - 1;
        let long_error = "provider exhausted ".repeat(MOMENTS_DIARY_WORKER_LAST_ERROR_MAX_CHARS);
        let dead_letter =
            materialize_moments_diary_worker_failure_disposition(envelope, long_error.clone())
                .expect("dead letter disposition");
        let MomentsDiaryWorkerFailureDisposition::DeadLetter(dead_letter_envelope) = dead_letter
        else {
            panic!("max-attempt failure should dead-letter");
        };
        assert_eq!(
            dead_letter_envelope.attempts,
            dead_letter_envelope.max_attempts
        );
        assert_eq!(
            dead_letter_envelope
                .last_error
                .as_ref()
                .expect("dead-letter should retain bounded last_error")
                .chars()
                .count(),
            MOMENTS_DIARY_WORKER_LAST_ERROR_MAX_CHARS
        );
        assert!(
            long_error.chars().count()
                > dead_letter_envelope
                    .last_error
                    .as_ref()
                    .expect("dead-letter should retain bounded last_error")
                    .chars()
                    .count()
        );
    }
}
