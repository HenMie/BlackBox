use async_trait::async_trait;
use chrono::{DateTime, NaiveDate, Utc};
use flate2::Compression;
use flate2::write::GzEncoder;
use std::collections::BTreeSet;
use std::fs;
use std::io::{Cursor, Read};
use std::path::{Path, PathBuf};
use std::sync::Arc;
use std::time::Duration;

use blackbox_provider_gateway::{
    ExecutedTextRuntime, Pricing, SqlxTextRuntimeResolver, TextRuntimeGenerationOptions,
    TextRuntimeResolver, TextRuntimeServiceError, execute_text_runtime_with_thinking_mode,
    resolve_text_runtime_request,
};
mod text_streaming;
use blackbox_runtime_kernel::{ChatStreamWritePlan, TokenUsageLedgerWrite};
use redis::AsyncCommands;
use reqwest::Client;
use serde::{Deserialize, Serialize};
use serde_json::{Map as JsonMap, Value, json};
use sha2::Digest;
use sqlx::postgres::PgPoolOptions;
use sqlx::{PgPool, Postgres, Row, Transaction};
use tar::{Builder as TarBuilder, Header as TarHeader};
pub use text_streaming::{BackendTextStream, BackendTextStreamEvent, BackendTextStreamModel};
use thiserror::Error;
use uuid::Uuid;
use walkdir::WalkDir;

use crate::artifact_store::{RegisterArtifact, register_artifact};
use crate::backup_cron_schedule::{
    BackupCronLeaseGatedDispatchPlan, build_backup_cron_lease_gated_dispatch_plan,
    build_backup_cron_schedule_plan,
};
use crate::cleanup_plan::{
    CLEANUP_QUARANTINE_ROLLBACK_DRILL_STOP_LINE, CleanupArtifactClass, CleanupCandidateFile,
    CleanupCandidatePlan, CleanupCandidatePlanPreview, CleanupExecutionReport,
    CleanupExecutionSafetyObservation, CleanupQuarantineReport, CleanupQuarantineRestoreReport,
    CleanupSkipReason, CleanupSkippedCandidate, cleanup_artifact_scope,
    cleanup_execution_safety_observation, execute_cleanup_candidate_plan,
    plan_cleanup_candidates_for_scope, preview_cleanup_candidate_plan,
    quarantine_cleanup_candidate_plan, restore_quarantined_cleanup_candidates,
};
use crate::config::ApiShellConfig;
use crate::error_log_cleanup_plan::{
    ERROR_LOG_CLEANUP_VISIBILITY_TIMEOUT_MS, ErrorLogCleanupExecuteTask,
    ErrorLogCleanupFailureDisposition, ErrorLogCleanupPlanError, ErrorLogCleanupResultPlan,
    ErrorLogCleanupTaskEnvelope, build_error_log_cleanup_plan,
    build_error_log_cleanup_task_envelope, error_log_cleanup_delete_sql,
    materialize_error_log_cleanup_failure_disposition, materialize_error_log_cleanup_result,
    parse_error_log_cleanup_task_envelope_full,
};
use crate::hindsight::{
    HindsightError, HindsightPort, build_hindsight_client_from_env, memory_bank_id,
};
use crate::moments_diary_cron_schedule::{
    DiaryCronCandidate, MomentsCronCandidate, MomentsDiaryCronLeaseGatedDispatchPlan,
    MomentsDiaryCronStartPlan, MomentsDiaryCronStartRequest, build_diary_cron_schedule_plan,
    build_moments_cron_schedule_plan, build_moments_diary_cron_lease_gated_dispatch_plan,
};
use crate::moments_diary_worker_contracts::{
    MOMENTS_DIARY_WORKER_RETRY_DELAY_MS, MOMENTS_DIARY_WORKER_VISIBILITY_TIMEOUT_MS,
    MomentsDiaryWorkerClaimCycleInspection, MomentsDiaryWorkerExecuteTask,
    MomentsDiaryWorkerRuntimeMessagePlan, MomentsDiaryWorkerTaskEnvelope,
    build_diary_generation_worker_message_plan, build_moment_publish_worker_message_plan,
    build_moments_diary_reliable_queue_enqueue_plan, build_moments_diary_reliable_queue_message,
    build_moments_diary_reliable_queue_names, build_moments_diary_worker_task_envelope,
    inspect_moments_diary_reliable_queue_claim_cycle_for_domain,
};
use crate::public_api::diary::{DiaryGenerateRequest, generate_diary_closeout};
use crate::public_api::error::ApiError;
use crate::public_api::middleware::load_user_by_id;
use crate::public_api::moments::{
    MomentAiReplyCloseoutRequest, MomentGenerateRequest, generate_moment_ai_reply_closeout,
    generate_moment_closeout, moment_should_publish_now, parse_moment_auto_rule,
};
use crate::reliable_queue::{ReliableQueueAck, ReliableQueueMessage};
use crate::reliable_queue_redis::{
    RedisReliableQueueEnqueuePlan, RedisReliableQueueFailurePlan, RedisReliableQueueNames,
    RedisReliableQueueStore, build_redis_reliable_queue_ack_at,
    build_redis_reliable_queue_enqueue_plan, validate_redis_reliable_queue_names,
    validate_redis_reliable_queue_processing_key,
};
use crate::restore_archive::{
    CHAT_BACKUP_FORMAT_VERSION, plan_restore_import_from_data_json, read_restore_archive_payload,
    stage_restore_upload_files,
};
use crate::restore_closeout_plan::plan_restore_job_closeout;
use crate::restore_closeout_plan::{RestoreExecutionCloseoutResult, RestoreExecutionEffectsPacket};
use crate::scheduler_lock_redis::RedisSchedulerLeaseStore;
use crate::{backup_cron_schedule_key, diary_cron_schedule_key, moments_cron_schedule_key};

pub(crate) const RESTORE_ARCHIVE_FILENAME_BASENAME_ERROR: &str =
    "restore archive filename must be a .tar.gz basename";
const DEFAULT_BACKUP_CLEANUP_KEEP: usize = 7;
const DEFAULT_EXPORT_CLEANUP_KEEP: usize = 10;
const MAX_CLEANUP_RETENTION_KEEP: usize = 10_000;
pub const BACKEND_CLEANUP_RETENTION_EXECUTE_STOP_LINE: &str =
    "Cleanup executed after path, owner, and artifact-class revalidation.";
pub const BACKEND_CLEANUP_QUARANTINE_ROLLBACK_DRILL_STOP_LINE: &str =
    "Quarantine restore completed after source and target revalidation.";

pub(crate) fn is_restore_archive_filename(filename: &str) -> bool {
    filename.trim() == filename
        && !filename.is_empty()
        && filename.ends_with(".tar.gz")
        && !filename.contains('/')
        && !filename.contains('\\')
        && Path::new(filename)
            .file_name()
            .and_then(|name| name.to_str())
            .is_some_and(|name| name == filename)
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BackendMessageStartRequest {
    pub conversation_id: Uuid,
    pub parent_id: Uuid,
    pub message_id: Option<Uuid>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct BackendMessageStartResponse {
    pub message_id: Uuid,
    pub conversation_id: Uuid,
    pub role: &'static str,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct BackendChatFinalizeRequest {
    pub assistant_message_id: Uuid,
    pub final_content: String,
    pub thinking: Option<String>,
    pub metadata: Option<serde_json::Value>,
    pub plan: ChatStreamWritePlan,
}

#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct BackendChatFinalizeResponse {
    pub assistant_message_id: Uuid,
    pub token_usage_event: BackendTokenUsageEvent,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct BackendMessageContentRequest {
    pub assistant_message_id: Uuid,
    pub final_content: String,
    pub thinking: Option<String>,
    pub metadata: Option<serde_json::Value>,
    pub finalize: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct BackendMessageContentResponse {
    pub assistant_message_id: Uuid,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BackendMessageCancelRequest {
    pub assistant_message_id: Uuid,
    pub conversation_id: Uuid,
    pub parent_message_id: Uuid,
    pub partial_content: String,
    pub thinking: Option<String>,
    pub restore_message_id: Option<Uuid>,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum BackendMessageCancelOutcome {
    PartialPersisted,
    SoftDeleted,
    AlreadyAbsent,
    AlreadyFinalized,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct BackendMessageCancelResponse {
    pub assistant_message_id: Uuid,
    pub outcome: BackendMessageCancelOutcome,
    pub restored_message_id: Option<Uuid>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BackendExportStartRequest {
    pub user_id: Uuid,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BackendExportStartResponse {
    pub job_id: String,
    pub status: String,
    pub message: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BackendRestoreStartRequest {
    pub user_id: Uuid,
    pub filename: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BackendRestoreStartResponse {
    pub job_id: String,
    pub status: String,
    pub message: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BackendImportExecuteRequest {
    pub user_id: Uuid,
    pub tmp_filename: String,
    pub original_filename: String,
    pub mode: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BackendImportExecuteResponse {
    pub job_id: String,
    pub status: String,
    pub message: Option<String>,
    pub warnings: Vec<String>,
    pub error: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BackendRestoreExecuteRequest {
    pub user_id: Uuid,
    pub job_id: Uuid,
    pub filename: String,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct BackendRestoreExecuteResponse {
    pub user_id: String,
    pub job_id: String,
    pub filename: String,
    pub status: String,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub message: Option<String>,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub staged_upload_files: Vec<String>,
    pub replaced_existing_uploads: bool,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub warnings: Vec<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub error: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub execution_effects_packet: Option<RestoreExecutionEffectsPacket>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct BackendRestoreRuntimeImportOutcome {
    pub job_id: Uuid,
    pub status: String,
    pub message: Option<String>,
    pub staged_upload_files: Vec<String>,
    pub replaced_existing_uploads: bool,
    pub rebuild_character_ids: Vec<Uuid>,
    pub warnings: Vec<String>,
    pub error: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BackendExportExecuteRequest {
    pub user_id: Uuid,
    pub job_id: Uuid,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BackendCleanupSkippedArtifact {
    pub filename: String,
    pub reason: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BackendCleanupSafetyObservation {
    pub duplicate_deletion_observed: bool,
    pub visibility_orphan_observed: bool,
    pub removed_candidate_paths_unique: bool,
    pub removed_candidates_confined_to_scope: bool,
    pub owner_scope_enforced: bool,
    pub outside_scope_skip_count: u64,
    pub orphan_metadata_check_status: String,
    pub observation: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BackendCleanupExecutionSummary {
    pub removed_count: u64,
    pub skipped_count: u64,
    pub skipped: Vec<BackendCleanupSkippedArtifact>,
    pub safety: BackendCleanupSafetyObservation,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct BackendExportExecuteResponse {
    pub job_id: String,
    pub status: String,
    pub filename: Option<String>,
    pub size_bytes: Option<u64>,
    pub cleaned_exports: Option<u64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub cleanup: Option<BackendCleanupExecutionSummary>,
    pub error: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BackendBackupStartRequest {
    pub user_id: Uuid,
    pub target_date: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BackendBackupStartResponse {
    pub job_id: String,
    pub status: String,
    pub target_date: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BackendBackupExecuteRequest {
    pub user_id: Uuid,
    pub job_id: Uuid,
    pub target_date: String,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct BackendBackupExecuteResponse {
    pub job_id: String,
    pub status: String,
    pub filename: Option<String>,
    pub size_bytes: Option<u64>,
    pub cleaned_backups: Option<u64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub cleanup: Option<BackendCleanupExecutionSummary>,
    pub error: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BackendCleanupRetentionPreviewRequest {
    pub user_id: Uuid,
    pub artifact_class: CleanupArtifactClass,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub keep: Option<usize>,
}

pub type BackendCleanupRetentionPreviewResponse = CleanupCandidatePlanPreview;

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BackendCleanupRetentionExecuteRequest {
    pub user_id: Uuid,
    pub artifact_class: CleanupArtifactClass,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub keep: Option<usize>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BackendCleanupRetentionExecuteResponse {
    pub artifact_class: CleanupArtifactClass,
    pub owner_user_id: Option<Uuid>,
    pub directory: PathBuf,
    pub keep: usize,
    pub removed_count: u64,
    pub skipped_count: u64,
    pub ignored_non_archive_count: usize,
    pub retained_count: usize,
    pub retained_candidates: Vec<CleanupCandidateFile>,
    pub removed_candidates: Vec<CleanupCandidateFile>,
    pub skipped_candidates: Vec<CleanupCandidateFile>,
    pub skipped_candidate_reasons: Vec<CleanupSkippedCandidate>,
    pub cleanup: BackendCleanupExecutionSummary,
    pub executed: bool,
    pub stop_line: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BackendCleanupQuarantineRollbackDrillRequest {
    pub user_id: Uuid,
    pub artifact_class: CleanupArtifactClass,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub keep: Option<usize>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BackendCleanupQuarantineRollbackDrillResponse {
    pub artifact_class: CleanupArtifactClass,
    pub owner_user_id: Option<Uuid>,
    pub directory: PathBuf,
    pub keep: usize,
    pub quarantine_directory: PathBuf,
    pub retained_count: usize,
    pub quarantined_count: u64,
    pub restored_count: u64,
    pub skipped_count: u64,
    pub ignored_non_archive_count: usize,
    pub retained_candidates: Vec<CleanupCandidateFile>,
    pub quarantined_candidates: Vec<crate::CleanupQuarantinedCandidate>,
    pub restored_candidates: Vec<CleanupCandidateFile>,
    pub skipped_candidates: Vec<CleanupCandidateFile>,
    pub skipped_candidate_reasons: Vec<CleanupSkippedCandidate>,
    pub quarantine_report: CleanupQuarantineReport,
    pub restore_report: CleanupQuarantineRestoreReport,
    pub rollback_drill_ready: bool,
    pub executed: bool,
    pub stop_line: String,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct BackendTextGenerateRequest {
    pub user_id: Uuid,
    pub conversation_id: Option<Uuid>,
    #[serde(default)]
    pub model_preset_id: Option<Uuid>,
    pub task_type: String,
    pub prompt: String,
    pub max_tokens: u32,
    #[serde(default)]
    pub temperature: Option<f64>,
    #[serde(default)]
    pub top_p: Option<f64>,
    #[serde(default)]
    pub reasoning_effort: Option<String>,
    #[serde(default)]
    pub thinking_mode: String,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct BackendTextGenerateResponse {
    pub model_preset_id: Uuid,
    pub provider: String,
    pub model: String,
    pub base_url: Option<String>,
    pub content: String,
    pub prompt_tokens: u32,
    pub cache_write_prompt_tokens: u32,
    pub cache_read_prompt_tokens: u32,
    pub completion_tokens: u32,
    pub total_tokens: u32,
    pub estimated_cost: f64,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct BackendTokenUsageEvent {
    pub provider: String,
    pub model: String,
    pub prompt_tokens: u32,
    pub cache_write_prompt_tokens: u32,
    pub cache_read_prompt_tokens: u32,
    pub completion_tokens: u32,
    pub total_tokens: u32,
    pub estimated_cost: f64,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BackendTokenLedgerEntry {
    pub id: Uuid,
    pub conversation_id: Option<Uuid>,
    pub provider: String,
    pub model: String,
    pub task_type: String,
    pub prompt_tokens: u32,
    pub cache_write_prompt_tokens: u32,
    pub cache_read_prompt_tokens: u32,
    pub completion_tokens: u32,
    pub total_tokens: u32,
    pub has_split_cache_tokens: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BackendMessageRecord {
    pub id: Uuid,
    pub conversation_id: Uuid,
    pub role: String,
}

#[derive(Debug, Error)]
pub enum BackendRuntimeError {
    #[error("backend runtime configuration missing: {0}")]
    MissingConfig(&'static str),
    #[error("state conflict: {0}")]
    Conflict(String),
    #[error("resource not found: {0}")]
    NotFound(String),
    #[error("invalid input: {0}")]
    InvalidInput(String),
    #[error("database error: {0}")]
    Database(#[from] sqlx::Error),
    #[error("redis error: {0}")]
    Redis(#[from] redis::RedisError),
    #[error("serialization error: {0}")]
    Serialization(#[from] serde_json::Error),
    #[error("text runtime error: {0}")]
    TextRuntime(#[from] TextRuntimeServiceError),
    #[error("archive io error: {0}")]
    ArchiveIo(#[from] std::io::Error),
    #[error("archive path error: {0}")]
    ArchivePath(String),
    #[error("Hindsight error: {0}")]
    Hindsight(#[from] HindsightError),
    #[error("worker error: {0}")]
    Worker(String),
}

const BACKEND_PARENT_LOCK_QUERY: &str = "WITH RECURSIVE active_path(id, parent_id) AS (
         SELECT message.id, message.parent_id
         FROM chat_messages AS message
         JOIN conversations AS conversation
           ON conversation.active_message_id = message.id
         WHERE conversation.id = $2
           AND message.deleted_at IS NULL
         UNION ALL
         SELECT parent.id, parent.parent_id
         FROM chat_messages AS parent
         JOIN active_path ON active_path.parent_id = parent.id
         WHERE parent.conversation_id = $2
           AND parent.deleted_at IS NULL
     )
     SELECT message.role,
            message.deleted_at IS NOT NULL AS is_deleted,
            EXISTS(SELECT 1 FROM active_path WHERE active_path.id = message.id) AS is_active
     FROM chat_messages AS message
     WHERE message.id = $1
       AND message.conversation_id = $2
     FOR UPDATE";

fn validate_candidate_parent_state(
    parent: Option<(String, bool, bool)>,
) -> Result<(), BackendRuntimeError> {
    let Some((role, is_deleted, is_active)) = parent else {
        return Err(BackendRuntimeError::NotFound(
            "Parent message not found".to_string(),
        ));
    };
    if role != "user" || is_deleted {
        return Err(BackendRuntimeError::NotFound(
            "Parent message not found".to_string(),
        ));
    }
    if !is_active {
        return Err(BackendRuntimeError::Conflict(
            "Parent message is no longer active".to_string(),
        ));
    }
    Ok(())
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct BackendRuntimeConfig {
    pub database_url: String,
    pub storage_path: String,
    pub cors_origins: Vec<String>,
    pub max_upload_size_mb: u32,
    pub export_queue_name: String,
    pub backup_queue_name: String,
    pub restore_queue_name: String,
    pub moments_queue_name: String,
    pub moments_dead_letter_queue_name: String,
    pub diary_queue_name: String,
    pub diary_dead_letter_queue_name: String,
    pub error_log_cleanup_queue_name: String,
    pub error_log_cleanup_dead_letter_queue_name: String,
    pub redis_url: String,
    pub encryption_key_b64: String,
    pub openai_compat_litellm_enabled: bool,
    pub provider_validation_public_https_only: bool,
    pub auth_secret_key: String,
    pub auth_access_ttl_minutes: i64,
    pub auth_refresh_ttl_days: i64,
    pub bcrypt_cost: u32,
}

pub const BACKUP_CRON_SCHEDULER_ONCE_STOP_LINE: &str =
    "Backup scheduler dispatch completed under a Redis lease.";
pub const BACKUP_CRON_SCHEDULER_RUNTIME_STOP_LINE: &str =
    "Backup scheduler runs continuously with Redis duplicate suppression.";

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct BackupCronSchedulerDispatchResult {
    pub user_id: Uuid,
    pub status: String,
    pub job_id: Option<String>,
    pub error: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct BackupCronSchedulerOnceSummary {
    pub status: String,
    pub reason: Option<String>,
    pub target_date: String,
    pub schedule_key: String,
    pub scheduler_owner_id: String,
    pub active_user_count: usize,
    pub dispatch_allowed: bool,
    pub dispatched: usize,
    pub failed: usize,
    pub lease_decision: Option<crate::scheduler_lock::SchedulerLeaseDecision>,
    pub dispatch_results: Vec<BackupCronSchedulerDispatchResult>,
    pub stop_line: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct BackupCronSchedulerRuntimePlan {
    pub enabled: bool,
    pub interval_ms: u64,
    pub max_iterations: Option<usize>,
    pub stop_line: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct BackupCronSchedulerRuntimeSummary {
    pub status: String,
    pub reason: Option<String>,
    pub scheduler_enabled: bool,
    pub interval_ms: u64,
    pub max_iterations: Option<usize>,
    pub iterations_completed: usize,
    pub dispatched: usize,
    pub failed: usize,
    pub iteration_summaries: Vec<BackupCronSchedulerOnceSummary>,
    pub stop_line: &'static str,
}

pub const MOMENTS_DIARY_CRON_SCHEDULER_PREVIEW_STOP_LINE: &str =
    "Moments and diary scheduling preview is non-mutating.";
pub const MOMENTS_DIARY_CRON_SCHEDULER_ENQUEUE_ONCE_STOP_LINE: &str =
    "Moments and diary jobs are enqueued only while the scheduler lease is held.";
pub const MOMENTS_DIARY_CRON_SCHEDULER_RUNTIME_STOP_LINE: &str =
    "Moments and diary scheduling runs continuously with Redis duplicate suppression.";
pub const MOMENTS_DIARY_WORKER_RUNTIME_STOP_LINE: &str =
    "Moments and diary workers acknowledge jobs only after the Rust closeout succeeds.";
pub const MOMENTS_DIARY_WORKER_RUNTIME_FAILURE: &str =
    "rust moments/diary worker runtime closeout failed";
pub const MOMENTS_DIARY_WORKER_CLOSEOUT_FAILURE: &str =
    "rust moments/diary worker closeout execution failed";

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct MomentsDiaryCronSchedulerPreviewDomainSummary {
    pub domain: &'static str,
    pub status: String,
    pub reason: Option<String>,
    pub backend_count: usize,
    pub dispatch_allowed: bool,
    pub lease_decision: Option<crate::scheduler_lock::SchedulerLeaseDecision>,
    pub preview_starts: Vec<MomentsDiaryCronStartPlan>,
    pub preview_worker_messages: Vec<MomentsDiaryWorkerRuntimeMessagePlan>,
    pub preview_worker_envelopes: Vec<MomentsDiaryWorkerTaskEnvelope>,
    pub preview_reliable_queue_messages: Vec<ReliableQueueMessage>,
    pub preview_reliable_queue_enqueue_plans: Vec<RedisReliableQueueEnqueuePlan>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct MomentsDiaryCronSchedulerEnqueueResult {
    pub idempotency_key: String,
    pub task_name: String,
    pub queue_name: String,
    pub message_id: Uuid,
    pub ready_depth_after_enqueue: Option<i64>,
    pub status: String,
    pub error: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct MomentsDiaryCronSchedulerEnqueueDomainSummary {
    pub domain: &'static str,
    pub status: String,
    pub reason: Option<String>,
    pub backend_count: usize,
    pub dispatch_allowed: bool,
    pub lease_decision: Option<crate::scheduler_lock::SchedulerLeaseDecision>,
    pub scheduled_starts: Vec<MomentsDiaryCronStartPlan>,
    pub worker_messages: Vec<MomentsDiaryWorkerRuntimeMessagePlan>,
    pub reliable_queue_messages: Vec<ReliableQueueMessage>,
    pub reliable_queue_enqueue_plans: Vec<RedisReliableQueueEnqueuePlan>,
    pub enqueue_results: Vec<MomentsDiaryCronSchedulerEnqueueResult>,
    pub enqueued: usize,
    pub failed: usize,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct MomentsDiaryCronSchedulerPreviewSummary {
    pub status: String,
    pub reason: Option<String>,
    pub target_minute: String,
    pub target_date: String,
    pub moments_schedule_key: String,
    pub diary_schedule_key: String,
    pub scheduler_owner_id: String,
    pub moments: MomentsDiaryCronSchedulerPreviewDomainSummary,
    pub diary: MomentsDiaryCronSchedulerPreviewDomainSummary,
    pub stop_line: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct MomentsDiaryCronSchedulerEnqueueOnceSummary {
    pub status: String,
    pub reason: Option<String>,
    pub target_minute: String,
    pub target_date: String,
    pub moments_schedule_key: String,
    pub diary_schedule_key: String,
    pub scheduler_owner_id: String,
    pub enqueue_enabled: bool,
    pub moments: MomentsDiaryCronSchedulerEnqueueDomainSummary,
    pub diary: MomentsDiaryCronSchedulerEnqueueDomainSummary,
    pub enqueued: usize,
    pub failed: usize,
    pub stop_line: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct MomentsDiaryCronSchedulerRuntimePlan {
    pub enabled: bool,
    pub interval_ms: u64,
    pub max_iterations: Option<usize>,
    pub stop_line: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct MomentsDiaryCronSchedulerRuntimeSummary {
    pub status: String,
    pub reason: Option<String>,
    pub scheduler_enabled: bool,
    pub enqueue_enabled: bool,
    pub interval_ms: u64,
    pub max_iterations: Option<usize>,
    pub iterations_completed: usize,
    pub enqueued: usize,
    pub failed: usize,
    pub iteration_summaries: Vec<MomentsDiaryCronSchedulerEnqueueOnceSummary>,
    pub stop_line: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct MomentsDiaryWorkerRuntimePlan {
    pub enabled: bool,
    pub interval_ms: u64,
    pub max_iterations: Option<usize>,
    pub max_expired_requeues: usize,
    pub stop_line: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct MomentsDiaryWorkerExecutionFoundationDisposition {
    pub domain: &'static str,
    pub task_name: String,
    pub execution_kind: String,
    pub idempotency_key: String,
    pub message_id: Uuid,
    pub attempts: u32,
    pub max_attempts: u32,
    pub status_closeout_owner: &'static str,
    pub processing_key: String,
    pub processing_queue_name: String,
    pub processing_deadline_set_name: String,
    pub ready_queue_name: String,
    pub dead_letter_queue_name: String,
    pub failure_error: &'static str,
    pub disposition: &'static str,
    pub failure: RedisReliableQueueFailurePlan,
    pub prerequisite_summary: &'static str,
    pub stop_line: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
#[serde(tag = "kind", rename_all = "snake_case")]
pub enum MomentsDiaryWorkerCloseoutExecutionResult {
    MomentPublish {
        moment_id: Uuid,
        user_id: Uuid,
        character_id: Uuid,
        trigger_type: String,
    },
    MomentAiReply {
        reply_id: Uuid,
        user_id: Uuid,
        character_id: Uuid,
        moment_id: Uuid,
        source_interaction_id: Uuid,
    },
    DiaryGenerate {
        diary_entry_id: Uuid,
        user_id: Uuid,
        character_id: Uuid,
        target_date: String,
    },
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct MomentsDiaryWorkerSuccessAckDisposition {
    pub domain: &'static str,
    pub task_name: String,
    pub execution_kind: String,
    pub idempotency_key: String,
    pub message_id: Uuid,
    pub attempts: u32,
    pub max_attempts: u32,
    pub status_closeout_owner: &'static str,
    pub processing_key: String,
    pub processing_queue_name: String,
    pub processing_deadline_set_name: String,
    pub ready_queue_name: String,
    pub dead_letter_queue_name: String,
    pub ack: ReliableQueueAck,
    pub acked_processing_entries: i64,
    pub closeout: MomentsDiaryWorkerCloseoutExecutionResult,
    pub stop_line: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct MomentsDiaryWorkerRuntimeDomainSummary {
    pub domain: &'static str,
    pub status: String,
    pub reason: Option<String>,
    pub queue_names: RedisReliableQueueNames,
    pub worker_owner_id: String,
    pub max_expired_requeues: usize,
    pub expired_requeued: usize,
    pub claimed: bool,
    pub classified: bool,
    pub disposed: bool,
    pub acked: bool,
    pub retried: bool,
    pub dead_lettered: bool,
    pub execution_kind: Option<String>,
    pub success: Option<MomentsDiaryWorkerSuccessAckDisposition>,
    pub disposition: Option<MomentsDiaryWorkerExecutionFoundationDisposition>,
    pub inspection: Option<MomentsDiaryWorkerClaimCycleInspection>,
    pub error: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct MomentsDiaryWorkerRuntimeIterationSummary {
    pub iteration: usize,
    pub moments: MomentsDiaryWorkerRuntimeDomainSummary,
    pub diary: MomentsDiaryWorkerRuntimeDomainSummary,
    pub expired_requeued: usize,
    pub claimed: usize,
    pub classified: usize,
    pub disposed: usize,
    pub acked: usize,
    pub retried: usize,
    pub dead_lettered: usize,
    pub failed: usize,
    pub stop_line: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct MomentsDiaryWorkerRuntimeSummary {
    pub status: String,
    pub reason: Option<String>,
    pub worker_owner_id: String,
    pub worker_enabled: bool,
    pub interval_ms: u64,
    pub max_iterations: Option<usize>,
    pub max_expired_requeues: usize,
    pub iterations_completed: usize,
    pub expired_requeued: usize,
    pub claimed: usize,
    pub classified: usize,
    pub disposed: usize,
    pub acked: usize,
    pub retried: usize,
    pub dead_lettered: usize,
    pub failed: usize,
    pub iteration_summaries: Vec<MomentsDiaryWorkerRuntimeIterationSummary>,
    pub stop_line: &'static str,
}

const EXPORT_EXECUTE_TASK_NAME: &str = "rust.export.execute";
const BACKUP_EXECUTE_TASK_NAME: &str = "rust.backup.execute";
const RESTORE_EXECUTE_TASK_NAME: &str = "rust.restore.execute";
const ARTIFACT_WORKER_MAX_ATTEMPTS: u32 = 3;
const ARTIFACT_WORKER_VISIBILITY_TIMEOUT_MS: i64 = 300_000;
const ARTIFACT_WORKER_DEAD_LETTER_SUFFIX: &str = "-dead-letter";
const ARTIFACT_WORKER_PROCESSING_SUFFIX: &str = "-processing";
const ARTIFACT_WORKER_PROCESSING_DEADLINE_SUFFIX: &str = "-processing-deadline";
const REMOVE_AND_PUSH_PROCESSING_ARTIFACT_SCRIPT: &str = r#"
local removed = redis.call("LREM", KEYS[1], 1, ARGV[1])
if removed == 0 then
    return 0
end
redis.call("ZREM", KEYS[3], ARGV[1])
redis.call("LPUSH", KEYS[2], ARGV[2])
return removed
"#;
const REMOVE_PROCESSING_ARTIFACT_SCRIPT: &str = r#"
local removed = redis.call("LREM", KEYS[1], 1, ARGV[1])
if removed == 0 then
    return 0
end
redis.call("ZREM", KEYS[2], ARGV[1])
return removed
"#;
const REQUEUE_EXPIRED_PROCESSING_ARTIFACT_SCRIPT: &str = r#"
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
const EXPORT_START_MESSAGE: &str =
    "Export job started. Check status with GET /api/v1/data/jobs/{job_id}.";
const RESTORE_START_MESSAGE: &str =
    "Restore job started. Your data will be read-only during restore.";
impl BackendRuntimeConfig {
    pub fn from_api_shell_config(config: &ApiShellConfig) -> Result<Self, BackendRuntimeError> {
        let redis_url = required_config_value("REDIS_URL", &config.redis_url)?;
        let encryption_key_b64 = config
            .auth
            .encryption_key_b64
            .clone()
            .ok_or(BackendRuntimeError::MissingConfig("ENCRYPTION_KEY"))?;

        Ok(Self {
            database_url: config.database_url.clone(),
            storage_path: config.storage_path.clone(),
            cors_origins: config.cors_origins.clone(),
            max_upload_size_mb: config.max_upload_size_mb,
            export_queue_name: config.export_queue_name.clone(),
            backup_queue_name: config.backup_queue_name.clone(),
            restore_queue_name: config.restore_queue_name.clone(),
            moments_queue_name: config.moments_queue_name.clone(),
            moments_dead_letter_queue_name: config.moments_dead_letter_queue_name.clone(),
            diary_queue_name: config.diary_queue_name.clone(),
            diary_dead_letter_queue_name: config.diary_dead_letter_queue_name.clone(),
            error_log_cleanup_queue_name: config.error_log_cleanup_queue_name.clone(),
            error_log_cleanup_dead_letter_queue_name: config
                .error_log_cleanup_dead_letter_queue_name
                .clone(),
            redis_url,
            encryption_key_b64,
            openai_compat_litellm_enabled: config.provider.openai_compat_litellm_enabled,
            provider_validation_public_https_only: config.provider_validation_public_https_only,
            auth_secret_key: config.auth.secret_key.clone(),
            auth_access_ttl_minutes: config.auth.access_ttl_minutes,
            auth_refresh_ttl_days: config.auth.refresh_ttl_days,
            bcrypt_cost: config.auth.bcrypt_cost,
        })
    }
}

fn required_config_value(name: &'static str, value: &str) -> Result<String, BackendRuntimeError> {
    let trimmed = value.trim();
    if trimmed.is_empty() {
        return Err(BackendRuntimeError::MissingConfig(name));
    }
    Ok(trimmed.to_string())
}

fn build_queue_payload(task_name: &str, kwargs: serde_json::Value) -> serde_json::Value {
    json!({
        "task_id": Uuid::new_v4().to_string(),
        "task_name": task_name,
        "labels": {},
        "labels_types": serde_json::Value::Null,
        "args": [],
        "kwargs": kwargs,
    })
}

fn build_artifact_worker_queue_payload(
    task_name: &str,
    kwargs: serde_json::Value,
) -> serde_json::Value {
    let mut payload = build_queue_payload(task_name, kwargs);
    payload["attempts"] = json!(0);
    payload["max_attempts"] = json!(ARTIFACT_WORKER_MAX_ATTEMPTS);
    payload["last_error"] = serde_json::Value::Null;
    payload
}

fn build_export_execute_payload(request: &BackendExportExecuteRequest) -> serde_json::Value {
    build_artifact_worker_queue_payload(
        EXPORT_EXECUTE_TASK_NAME,
        json!({
            "user_id": request.user_id.to_string(),
            "job_id": request.job_id.to_string(),
        }),
    )
}

fn build_backup_execute_payload(request: &BackendBackupExecuteRequest) -> serde_json::Value {
    build_artifact_worker_queue_payload(
        BACKUP_EXECUTE_TASK_NAME,
        json!({
            "user_id": request.user_id.to_string(),
            "job_id": request.job_id.to_string(),
            "target_date": request.target_date,
        }),
    )
}

fn build_restore_execute_payload(request: &BackendRestoreExecuteRequest) -> serde_json::Value {
    build_artifact_worker_queue_payload(
        RESTORE_EXECUTE_TASK_NAME,
        json!({
            "user_id": request.user_id.to_string(),
            "job_id": request.job_id.to_string(),
            "filename": request.filename,
        }),
    )
}

pub(crate) fn validate_backup_target_date(
    target_date: &str,
) -> Result<String, BackendRuntimeError> {
    Ok(NaiveDate::parse_from_str(target_date, "%Y-%m-%d")
        .map_err(|_| {
            BackendRuntimeError::InvalidInput("backup target_date must use YYYY-MM-DD".to_string())
        })?
        .format("%Y-%m-%d")
        .to_string())
}

fn validate_restore_archive_filename(filename: &str) -> Result<(), BackendRuntimeError> {
    if !is_restore_archive_filename(filename) {
        return Err(BackendRuntimeError::InvalidInput(
            RESTORE_ARCHIVE_FILENAME_BASENAME_ERROR.to_string(),
        ));
    }
    Ok(())
}

const IMPORT_ARCHIVE_FILENAME_BASENAME_ERROR: &str =
    "import archive filename must be the authenticated user's scoped tmp .tar.gz basename";

fn validate_import_archive_filename(
    user_id: Uuid,
    filename: &str,
) -> Result<(), BackendRuntimeError> {
    if !is_restore_archive_filename(filename)
        || !filename.starts_with(&format!("import-{user_id}-"))
    {
        return Err(BackendRuntimeError::InvalidInput(
            IMPORT_ARCHIVE_FILENAME_BASENAME_ERROR.to_string(),
        ));
    }
    Ok(())
}

fn validate_import_mode(mode: &str) -> Result<(), BackendRuntimeError> {
    if mode != "replace" {
        return Err(BackendRuntimeError::InvalidInput(
            "import mode must be replace".to_string(),
        ));
    }
    Ok(())
}

pub type LiveBackendRuntimeService =
    BackendRuntimeService<SqlxBackendRuntimeRepository, RedisBackendRuntimeQueue>;

#[derive(Debug, Clone, PartialEq)]
struct BackendTextGenerateExecution {
    response: BackendTextGenerateResponse,
    token_usage: TokenUsageLedgerWrite,
}

#[async_trait]
trait BackendTextGateway: Send + Sync {
    async fn generate_text(
        &self,
        request: &BackendTextGenerateRequest,
    ) -> Result<BackendTextGenerateExecution, BackendRuntimeError>;

    async fn stream_text(
        &self,
        request: &BackendTextGenerateRequest,
    ) -> Result<BackendTextStream, BackendRuntimeError>;
}
struct LiveRuntimeTextGateway {
    resolver: Arc<dyn TextRuntimeResolver>,
    client: Client,
    encryption_key_b64: String,
    openai_compat_litellm_enabled: bool,
}

impl LiveRuntimeTextGateway {
    fn new(
        resolver: Arc<dyn TextRuntimeResolver>,
        client: Client,
        encryption_key_b64: String,
        openai_compat_litellm_enabled: bool,
    ) -> Self {
        Self {
            resolver,
            client,
            encryption_key_b64,
            openai_compat_litellm_enabled,
        }
    }
}
struct DisabledRuntimeTextGateway;

#[async_trait]
impl BackendTextGateway for DisabledRuntimeTextGateway {
    async fn stream_text(
        &self,
        _request: &BackendTextGenerateRequest,
    ) -> Result<BackendTextStream, BackendRuntimeError> {
        Err(BackendRuntimeError::InvalidInput(
            "text generation gateway is not configured".to_string(),
        ))
    }

    async fn generate_text(
        &self,
        _request: &BackendTextGenerateRequest,
    ) -> Result<BackendTextGenerateExecution, BackendRuntimeError> {
        Err(BackendRuntimeError::InvalidInput(
            "text generation gateway is not configured".to_string(),
        ))
    }
}

fn normalize_cache_prompt_tokens(
    prompt_tokens: u32,
    cache_write_prompt_tokens: u32,
    cache_read_prompt_tokens: u32,
) -> (u32, u32) {
    if prompt_tokens == 0 {
        return (0, 0);
    }
    let normalized_write = cache_write_prompt_tokens.min(prompt_tokens);
    let remaining_prompt = prompt_tokens.saturating_sub(normalized_write);
    let normalized_read = cache_read_prompt_tokens.min(remaining_prompt);
    (normalized_write, normalized_read)
}

fn calculate_estimated_cost(
    prompt_tokens: u32,
    cache_write_prompt_tokens: u32,
    cache_read_prompt_tokens: u32,
    completion_tokens: u32,
    pricing: &Pricing,
) -> f64 {
    let (normalized_write, normalized_read) = normalize_cache_prompt_tokens(
        prompt_tokens,
        cache_write_prompt_tokens,
        cache_read_prompt_tokens,
    );
    let regular_prompt_tokens = prompt_tokens
        .saturating_sub(normalized_write)
        .saturating_sub(normalized_read);
    let prompt_cost = (f64::from(regular_prompt_tokens) * pricing.input_price_per_million
        + f64::from(normalized_write) * pricing.cache_write_input_price_per_million
        + f64::from(normalized_read) * pricing.cache_read_input_price_per_million)
        / 1_000_000.0;
    let completion_cost =
        (f64::from(completion_tokens) * pricing.output_price_per_million) / 1_000_000.0;
    prompt_cost + completion_cost
}

#[async_trait]
impl BackendTextGateway for LiveRuntimeTextGateway {
    async fn stream_text(
        &self,
        request: &BackendTextGenerateRequest,
    ) -> Result<BackendTextStream, BackendRuntimeError> {
        self.open_text_stream(request).await
    }

    async fn generate_text(
        &self,
        request: &BackendTextGenerateRequest,
    ) -> Result<BackendTextGenerateExecution, BackendRuntimeError> {
        let resolved = self.resolve_text_request(request).await?;

        let provider = resolved.provider.clone();
        let model = resolved.model.clone();
        let base_url = resolved.base_url.clone();
        let pricing = resolved.pricing.clone();
        let ExecutedTextRuntime { response, .. } = execute_text_runtime_with_thinking_mode(
            &self.client,
            resolved,
            &request.prompt,
            TextRuntimeGenerationOptions {
                max_tokens: request.max_tokens,
                temperature: request.temperature,
                top_p: request.top_p,
                reasoning_effort: request.reasoning_effort.as_deref(),
                thinking_mode: &request.thinking_mode,
            },
        )
        .await
        .map_err(BackendRuntimeError::TextRuntime)?;

        let token_usage = text_streaming::usage_write(
            request,
            &BackendTextStreamModel {
                model_preset_id: pricing.model_preset_id,
                provider: provider.clone(),
                model: model.clone(),
                base_url: base_url.clone(),
            },
            &pricing.pricing,
            blackbox_provider_gateway::TextRuntimeUsage {
                prompt_tokens: response.prompt_tokens,
                cache_write_prompt_tokens: response.cache_write_prompt_tokens,
                cache_read_prompt_tokens: response.cache_read_prompt_tokens,
                completion_tokens: response.completion_tokens,
                total_tokens: response.total_tokens,
            },
        );

        Ok(BackendTextGenerateExecution {
            response: BackendTextGenerateResponse {
                model_preset_id: pricing.model_preset_id,
                provider,
                model,
                base_url,
                content: response.content,
                prompt_tokens: token_usage.prompt_tokens,
                cache_write_prompt_tokens: token_usage.cache_write_prompt_tokens,
                cache_read_prompt_tokens: token_usage.cache_read_prompt_tokens,
                completion_tokens: token_usage.completion_tokens,
                total_tokens: token_usage.total_tokens,
                estimated_cost: token_usage.estimated_cost,
            },
            token_usage,
        })
    }
}

#[async_trait]
pub trait BackendRuntimeRepository: Send + Sync {
    async fn insert_assistant_message(
        &self,
        request: &BackendMessageStartRequest,
    ) -> Result<BackendMessageRecord, BackendRuntimeError>;

    async fn update_chat_message_content(
        &self,
        request: &BackendMessageContentRequest,
    ) -> Result<(), BackendRuntimeError>;

    async fn cancel_chat_message(
        &self,
        request: &BackendMessageCancelRequest,
    ) -> Result<BackendMessageCancelResponse, BackendRuntimeError>;

    async fn finalize_chat_message(
        &self,
        request: &BackendChatFinalizeRequest,
    ) -> Result<(), BackendRuntimeError>;

    async fn insert_token_usage_entry(
        &self,
        plan: &ChatStreamWritePlan,
    ) -> Result<BackendTokenLedgerEntry, BackendRuntimeError>;

    async fn insert_token_usage_write(
        &self,
        usage: &TokenUsageLedgerWrite,
    ) -> Result<BackendTokenLedgerEntry, BackendRuntimeError>;

    async fn begin_backup_runtime(
        &self,
        _request: &BackendBackupStartRequest,
    ) -> Result<BackendBackupStartResponse, BackendRuntimeError> {
        Err(BackendRuntimeError::InvalidInput(
            "backup runtime start is not configured".to_string(),
        ))
    }

    async fn execute_backup_runtime(
        &self,
        _request: &BackendBackupExecuteRequest,
        _storage_path: &str,
    ) -> Result<BackendBackupExecuteResponse, BackendRuntimeError> {
        Err(BackendRuntimeError::InvalidInput(
            "backup runtime execution is not configured".to_string(),
        ))
    }

    async fn mark_backup_runtime_failed(
        &self,
        _job_id: Uuid,
        _error_message: &str,
    ) -> Result<(), BackendRuntimeError> {
        Ok(())
    }

    async fn begin_restore_runtime(
        &self,
        _request: &BackendRestoreStartRequest,
    ) -> Result<BackendRestoreStartResponse, BackendRuntimeError> {
        Err(BackendRuntimeError::InvalidInput(
            "restore runtime start is not configured".to_string(),
        ))
    }

    async fn execute_restore_runtime_import(
        &self,
        _request: &BackendRestoreExecuteRequest,
        _storage_path: &str,
    ) -> Result<BackendRestoreRuntimeImportOutcome, BackendRuntimeError> {
        Err(BackendRuntimeError::InvalidInput(
            "restore runtime execution is not configured".to_string(),
        ))
    }

    async fn mark_restore_runtime_completed(
        &self,
        _job_id: Uuid,
        _result: &BackendRestoreExecuteResponse,
    ) -> Result<(), BackendRuntimeError> {
        Ok(())
    }

    async fn mark_restore_runtime_failed(
        &self,
        _job_id: Uuid,
        _error_message: &str,
    ) -> Result<(), BackendRuntimeError> {
        Ok(())
    }

    async fn execute_import_upload_archive(
        &self,
        _request: &BackendImportExecuteRequest,
        _storage_path: &str,
    ) -> Result<BackendRestoreRuntimeImportOutcome, BackendRuntimeError> {
        Err(BackendRuntimeError::InvalidInput(
            "import upload execution is not configured".to_string(),
        ))
    }

    async fn mark_import_upload_completed(
        &self,
        _job_id: Uuid,
        _result: &BackendImportExecuteResponse,
    ) -> Result<(), BackendRuntimeError> {
        Ok(())
    }

    async fn begin_export_runtime(
        &self,
        _request: &BackendExportStartRequest,
    ) -> Result<BackendExportStartResponse, BackendRuntimeError> {
        Err(BackendRuntimeError::InvalidInput(
            "export runtime start is not configured".to_string(),
        ))
    }

    async fn execute_export_runtime(
        &self,
        _request: &BackendExportExecuteRequest,
        _storage_path: &str,
    ) -> Result<BackendExportExecuteResponse, BackendRuntimeError> {
        Err(BackendRuntimeError::InvalidInput(
            "export runtime execution is not configured".to_string(),
        ))
    }

    async fn mark_export_runtime_failed(
        &self,
        _job_id: Uuid,
        _error_message: &str,
    ) -> Result<(), BackendRuntimeError> {
        Ok(())
    }
}

pub struct SqlxBackendRuntimeRepository {
    pool: PgPool,
    hindsight: Arc<dyn HindsightPort>,
}

#[derive(Debug, Clone)]
struct ExportArchiveData {
    payload: Value,
    uploads_root: PathBuf,
    hindsight_banks: Vec<HindsightBankArchive>,
}

#[derive(Debug, Clone)]
struct HindsightBankArchive {
    character_id: Uuid,
    archive_path: String,
    archive: Vec<u8>,
}

fn cleanup_skip_reason_label(reason: CleanupSkipReason) -> &'static str {
    match reason {
        CleanupSkipReason::CandidatePathMismatch => "backend_path_mismatch",
        CleanupSkipReason::DirectoryUnavailable => "directory_unavailable",
        CleanupSkipReason::InvalidArchiveName => "invalid_archive_name",
        CleanupSkipReason::Missing => "missing",
        CleanupSkipReason::MissingOwnerScope => "missing_owner_scope",
        CleanupSkipReason::MissingParent => "missing_parent",
        CleanupSkipReason::NonRegularFile => "non_regular_file",
        CleanupSkipReason::OutsideDirectory => "outside_directory",
        CleanupSkipReason::QuarantineTargetExists => "quarantine_target_exists",
        CleanupSkipReason::RestoreTargetExists => "restore_target_exists",
    }
}

fn cleanup_skipped_artifact(skipped: &CleanupSkippedCandidate) -> BackendCleanupSkippedArtifact {
    BackendCleanupSkippedArtifact {
        filename: skipped.candidate.filename.clone(),
        reason: cleanup_skip_reason_label(skipped.reason).to_string(),
    }
}

fn backend_cleanup_safety_observation_from_contract(
    observation: CleanupExecutionSafetyObservation,
) -> BackendCleanupSafetyObservation {
    BackendCleanupSafetyObservation {
        duplicate_deletion_observed: observation.duplicate_deletion_observed,
        visibility_orphan_observed: observation.visibility_orphan_observed,
        removed_candidate_paths_unique: observation.removed_candidate_paths_unique,
        removed_candidates_confined_to_scope: observation.removed_candidates_confined_to_scope,
        owner_scope_enforced: observation.owner_scope_enforced,
        outside_scope_skip_count: observation.outside_scope_skip_count,
        orphan_metadata_check_status: observation.orphan_metadata_check_status,
        observation: "Cleanup summary records path confinement, same-user scope, duplicate deletion, and skipped-file observations.".to_string(),
    }
}

fn cleanup_safety_observation(report: &CleanupExecutionReport) -> BackendCleanupSafetyObservation {
    backend_cleanup_safety_observation_from_contract(cleanup_execution_safety_observation(report))
}

fn cleanup_execution_summary(report: &CleanupExecutionReport) -> BackendCleanupExecutionSummary {
    BackendCleanupExecutionSummary {
        removed_count: report.removed_candidates.len() as u64,
        skipped_count: report.skipped_candidate_reasons.len() as u64,
        skipped: report
            .skipped_candidate_reasons
            .iter()
            .map(cleanup_skipped_artifact)
            .collect(),
        safety: cleanup_safety_observation(report),
    }
}

pub fn cleanup_retention_execute_response_from_report(
    report: CleanupExecutionReport,
) -> BackendCleanupRetentionExecuteResponse {
    let cleanup = cleanup_execution_summary(&report);
    BackendCleanupRetentionExecuteResponse {
        artifact_class: report.artifact_class,
        owner_user_id: report.owner_user_id,
        directory: report.directory,
        keep: report.keep,
        removed_count: cleanup.removed_count,
        skipped_count: cleanup.skipped_count,
        ignored_non_archive_count: report.ignored_non_archive_count,
        retained_count: report.retained_candidates.len(),
        retained_candidates: report.retained_candidates,
        removed_candidates: report.removed_candidates,
        skipped_candidates: report.skipped_candidates,
        skipped_candidate_reasons: report.skipped_candidate_reasons,
        cleanup,
        executed: true,
        stop_line: BACKEND_CLEANUP_RETENTION_EXECUTE_STOP_LINE.to_string(),
    }
}

pub fn cleanup_quarantine_rollback_drill_response_from_reports(
    quarantine_report: CleanupQuarantineReport,
    restore_report: CleanupQuarantineRestoreReport,
) -> BackendCleanupQuarantineRollbackDrillResponse {
    let mut skipped_candidates = quarantine_report.skipped_candidates.clone();
    skipped_candidates.extend(restore_report.skipped_candidates.iter().cloned());
    let mut skipped_candidate_reasons = quarantine_report.skipped_candidate_reasons.clone();
    skipped_candidate_reasons.extend(restore_report.skipped_candidate_reasons.iter().cloned());
    let rollback_drill_ready = restore_report.rollback_drill_ready
        && !quarantine_report.quarantined_candidates.is_empty()
        && cleanup_quarantine_restore_report_matches_quarantine_report(
            &quarantine_report,
            &restore_report,
        )
        && skipped_candidates.is_empty()
        && skipped_candidate_reasons.is_empty();

    BackendCleanupQuarantineRollbackDrillResponse {
        artifact_class: quarantine_report.artifact_class,
        owner_user_id: quarantine_report.owner_user_id,
        directory: quarantine_report.directory.clone(),
        keep: quarantine_report.keep,
        quarantine_directory: quarantine_report.quarantine_directory.clone(),
        retained_count: quarantine_report.retained_candidates.len(),
        quarantined_count: quarantine_report.quarantined_candidates.len() as u64,
        restored_count: restore_report.restored_candidates.len() as u64,
        skipped_count: skipped_candidate_reasons.len() as u64,
        ignored_non_archive_count: quarantine_report.ignored_non_archive_count,
        retained_candidates: quarantine_report.retained_candidates.clone(),
        quarantined_candidates: quarantine_report.quarantined_candidates.clone(),
        restored_candidates: restore_report.restored_candidates.clone(),
        skipped_candidates,
        skipped_candidate_reasons,
        quarantine_report,
        restore_report,
        rollback_drill_ready,
        executed: true,
        stop_line: format!(
            "{} {}",
            BACKEND_CLEANUP_QUARANTINE_ROLLBACK_DRILL_STOP_LINE,
            CLEANUP_QUARANTINE_ROLLBACK_DRILL_STOP_LINE
        ),
    }
}

fn cleanup_quarantine_restore_report_matches_quarantine_report(
    quarantine_report: &CleanupQuarantineReport,
    restore_report: &CleanupQuarantineRestoreReport,
) -> bool {
    let restored_originals = quarantine_report
        .quarantined_candidates
        .iter()
        .map(|quarantined| quarantined.original.clone())
        .collect::<Vec<_>>();
    restore_report.artifact_class == quarantine_report.artifact_class
        && restore_report.directory == quarantine_report.directory
        && restore_report.owner_user_id == quarantine_report.owner_user_id
        && restore_report.quarantine_directory == quarantine_report.quarantine_directory
        && restore_report.restored_candidates == restored_originals
}

fn cleanup_summary_json(
    summary: &BackendCleanupExecutionSummary,
) -> Result<Value, BackendRuntimeError> {
    serde_json::to_value(summary).map_err(BackendRuntimeError::Serialization)
}

pub fn write_storage_archive(
    archive_path: &Path,
    payload: &Value,
    uploads_root: &Path,
) -> Result<u64, BackendRuntimeError> {
    write_storage_archive_with_hindsight(archive_path, payload, uploads_root, &[])
}

fn write_storage_archive_with_hindsight(
    archive_path: &Path,
    payload: &Value,
    uploads_root: &Path,
    hindsight_banks: &[HindsightBankArchive],
) -> Result<u64, BackendRuntimeError> {
    if let Some(parent) = archive_path.parent() {
        ensure_storage_archive_output_parent_no_follow(parent)?;
    }
    if let Some(parent) = uploads_root.parent()
        && fs::symlink_metadata(parent).is_ok_and(|metadata| metadata.file_type().is_symlink())
    {
        return Err(BackendRuntimeError::ArchivePath(
            "archive uploads root parent must not be a symlink".to_string(),
        ));
    }

    let file = create_storage_archive_output_file(archive_path)?;
    let encoder = GzEncoder::new(file, Compression::default());
    let mut tar = TarBuilder::new(encoder);

    let json_bytes = serde_json::to_vec_pretty(payload)?;
    let mut header = TarHeader::new_gnu();
    header.set_size(json_bytes.len() as u64);
    header.set_mode(0o644);
    header.set_cksum();
    tar.append_data(&mut header, "data.json", Cursor::new(json_bytes))?;

    let manifest = json!({
        "format_version": 1,
        "banks": hindsight_banks
            .iter()
            .map(|bank| json!({
                "character_id": bank.character_id,
                "archive": bank.archive_path,
            }))
            .collect::<Vec<_>>(),
    });
    let manifest_bytes = serde_json::to_vec_pretty(&manifest)?;
    let mut manifest_header = TarHeader::new_gnu();
    manifest_header.set_size(manifest_bytes.len() as u64);
    manifest_header.set_mode(0o600);
    manifest_header.set_cksum();
    tar.append_data(
        &mut manifest_header,
        "hindsight/manifest.json",
        Cursor::new(manifest_bytes),
    )?;
    for bank in hindsight_banks {
        if bank.archive.is_empty()
            || bank.archive_path != format!("hindsight/banks/{}.zip", bank.character_id)
        {
            return Err(BackendRuntimeError::ArchivePath(format!(
                "invalid Hindsight archive for character {}",
                bank.character_id
            )));
        }
        let mut bank_header = TarHeader::new_gnu();
        bank_header.set_size(bank.archive.len() as u64);
        bank_header.set_mode(0o600);
        bank_header.set_cksum();
        tar.append_data(
            &mut bank_header,
            &bank.archive_path,
            Cursor::new(&bank.archive),
        )?;
    }

    if storage_archive_uploads_root_is_directory_no_follow(uploads_root) {
        for entry in WalkDir::new(uploads_root) {
            let entry = entry.map_err(|err| BackendRuntimeError::ArchivePath(err.to_string()))?;
            let path = entry.path();
            if !storage_archive_upload_entry_is_regular_file_no_follow(path) {
                continue;
            }
            let relative = path
                .strip_prefix(uploads_root)
                .map_err(|err| BackendRuntimeError::ArchivePath(err.to_string()))?;
            let arcname = Path::new("uploads").join(relative);
            tar.append_path_with_name(path, &arcname)?;
        }
    }

    tar.finish()?;
    let encoder = tar.into_inner()?;
    let _ = encoder.finish()?;
    Ok(fs::metadata(archive_path)?.len())
}

fn storage_archive_uploads_root_is_directory_no_follow(path: &Path) -> bool {
    fs::symlink_metadata(path).is_ok_and(|metadata| metadata.file_type().is_dir())
}

fn storage_archive_upload_entry_is_regular_file_no_follow(path: &Path) -> bool {
    fs::symlink_metadata(path).is_ok_and(|metadata| metadata.file_type().is_file())
}

fn restore_backup_archive_is_regular_file_no_follow(path: &Path) -> bool {
    fs::symlink_metadata(path).is_ok_and(|metadata| metadata.file_type().is_file())
}

fn restore_backup_archive_in_scope_is_regular_file_no_follow(
    storage_root: &Path,
    user_id: Uuid,
    path: &Path,
) -> bool {
    if !storage_archive_uploads_root_is_directory_no_follow(storage_root) {
        return false;
    }
    let backup_parent = storage_root.join("backups");
    if !storage_archive_uploads_root_is_directory_no_follow(&backup_parent) {
        return false;
    }
    let user_backup_dir = backup_parent.join(user_id.to_string());
    if !storage_archive_uploads_root_is_directory_no_follow(&user_backup_dir) {
        return false;
    }
    restore_backup_archive_is_regular_file_no_follow(path)
}

fn import_upload_archive_in_scope_is_regular_file_no_follow(
    storage_root: &Path,
    path: &Path,
) -> bool {
    if !storage_archive_uploads_root_is_directory_no_follow(storage_root) {
        return false;
    }
    let tmp_dir = storage_root.join("tmp");
    if !storage_archive_uploads_root_is_directory_no_follow(&tmp_dir) {
        return false;
    }
    restore_backup_archive_is_regular_file_no_follow(path)
}

fn ensure_storage_archive_output_parent_no_follow(path: &Path) -> Result<(), BackendRuntimeError> {
    if path.as_os_str().is_empty() {
        return Ok(());
    }
    if path
        .components()
        .any(|component| matches!(component, std::path::Component::ParentDir))
    {
        return Err(BackendRuntimeError::ArchivePath(
            "archive output parent must not contain traversal".to_string(),
        ));
    }

    let mut current = path.to_path_buf();
    let mut missing_descendants = Vec::new();
    loop {
        match fs::symlink_metadata(&current) {
            Ok(metadata) => {
                ensure_storage_archive_output_parent_metadata_no_follow(metadata.file_type())?;
                break;
            }
            Err(err) if err.kind() == std::io::ErrorKind::NotFound => {
                let Some(name) = current.file_name() else {
                    current.push(".");
                    let metadata =
                        fs::symlink_metadata(&current).map_err(BackendRuntimeError::ArchiveIo)?;
                    ensure_storage_archive_output_parent_metadata_no_follow(metadata.file_type())?;
                    break;
                };
                missing_descendants.push(name.to_os_string());
                if !current.pop() {
                    return Err(BackendRuntimeError::ArchiveIo(err));
                }
            }
            Err(err) => return Err(BackendRuntimeError::ArchiveIo(err)),
        }
    }

    while let Some(descendant) = missing_descendants.pop() {
        current.push(descendant);
        match fs::create_dir(&current) {
            Ok(()) => {}
            Err(err) if err.kind() == std::io::ErrorKind::AlreadyExists => {}
            Err(err) => return Err(BackendRuntimeError::ArchiveIo(err)),
        }
        let metadata = fs::symlink_metadata(&current).map_err(BackendRuntimeError::ArchiveIo)?;
        ensure_storage_archive_output_parent_metadata_no_follow(metadata.file_type())?;
    }

    Ok(())
}

fn ensure_storage_archive_output_parent_metadata_no_follow(
    file_type: fs::FileType,
) -> Result<(), BackendRuntimeError> {
    if file_type.is_symlink() {
        return Err(BackendRuntimeError::ArchivePath(
            "archive output parent must not be a symlink".to_string(),
        ));
    }
    if !file_type.is_dir() {
        return Err(BackendRuntimeError::ArchivePath(
            "archive output parent must be a directory".to_string(),
        ));
    }
    Ok(())
}

fn create_storage_archive_output_file(path: &Path) -> Result<fs::File, BackendRuntimeError> {
    if fs::symlink_metadata(path).is_ok_and(|metadata| metadata.file_type().is_symlink()) {
        return Err(BackendRuntimeError::ArchivePath(
            "archive output path must not be a symlink".to_string(),
        ));
    }
    fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(path)
        .map_err(BackendRuntimeError::ArchiveIo)
}

fn storage_archive_sha256(path: &Path) -> Result<String, BackendRuntimeError> {
    let mut file = fs::File::open(path).map_err(BackendRuntimeError::ArchiveIo)?;
    let mut hasher = sha2::Sha256::new();
    let mut buffer = [0_u8; 1024 * 1024];
    loop {
        let read = file
            .read(&mut buffer)
            .map_err(BackendRuntimeError::ArchiveIo)?;
        if read == 0 {
            break;
        }
        hasher.update(&buffer[..read]);
    }
    Ok(format!("{:x}", hasher.finalize()))
}

impl SqlxBackendRuntimeRepository {
    pub fn new(pool: PgPool) -> Result<Self, HindsightError> {
        Ok(Self {
            pool,
            hindsight: build_hindsight_client_from_env()?,
        })
    }

    async fn load_export_archive_data(
        &self,
        user_id: Uuid,
        uploads_root: PathBuf,
    ) -> Result<ExportArchiveData, BackendRuntimeError> {
        let user_row = sqlx::query(
            "SELECT row_to_json(user_row) AS payload
             FROM (
               SELECT id,
                      email,
                      username,
                      timezone,
                      status,
                      role,
                      last_online_at,
                      created_at,
                      updated_at,
                      display_settings
               FROM users
               WHERE id = $1
             ) AS user_row",
        )
        .bind(user_id)
        .fetch_optional(&self.pool)
        .await?;

        let mut root = serde_json::Map::new();
        root.insert(
            "chat_format_version".to_string(),
            json!(CHAT_BACKUP_FORMAT_VERSION),
        );
        if let Some(row) = user_row {
            let value: Option<Value> = row.get("payload");
            if let Some(Value::Object(mut obj)) = value {
                obj.remove("password_hash");
                root.insert("user".to_string(), Value::Object(obj));
            }
        }

        for table_name in export_table_names() {
            let query = build_export_table_query(table_name);
            let rows = sqlx::query(&query)
                .bind(user_id)
                .fetch_all(&self.pool)
                .await?;
            let values = rows
                .into_iter()
                .map(|row| row.get::<Value, _>("payload"))
                .collect::<Vec<_>>();
            root.insert(table_name.to_string(), Value::Array(values));
        }

        let character_rows =
            sqlx::query("SELECT id FROM ai_characters WHERE user_id = $1 ORDER BY created_at, id")
                .bind(user_id)
                .fetch_all(&self.pool)
                .await?;
        let mut hindsight_banks = Vec::new();
        for row in character_rows {
            let character_id: Uuid = row.get("id");
            let bank_id = memory_bank_id(user_id, character_id);
            let Some(archive) = self.hindsight.export_bank_archive(&bank_id).await? else {
                continue;
            };
            hindsight_banks.push(HindsightBankArchive {
                character_id,
                archive_path: format!("hindsight/banks/{character_id}.zip"),
                archive,
            });
        }

        Ok(ExportArchiveData {
            payload: Value::Object(root),
            uploads_root,
            hindsight_banks,
        })
    }

    async fn cleanup_old_exports_for_user(
        &self,
        storage_root: &Path,
        user_id: Uuid,
    ) -> Result<BackendCleanupExecutionSummary, BackendRuntimeError> {
        const KEEP: usize = 10;
        let scope = cleanup_artifact_scope(storage_root, CleanupArtifactClass::Export, user_id)
            .map_err(|err| BackendRuntimeError::InvalidInput(err.to_string()))?;
        let plan = plan_cleanup_candidates_for_scope(&scope, KEEP)?;
        self.remove_planned_cleanup_candidates(plan).await
    }

    async fn remove_planned_cleanup_candidates(
        &self,
        plan: CleanupCandidatePlan,
    ) -> Result<BackendCleanupExecutionSummary, BackendRuntimeError> {
        let report = execute_cleanup_candidate_plan(plan)?;
        Ok(cleanup_execution_summary(&report))
    }

    async fn cleanup_old_backups_for_user(
        &self,
        storage_root: &Path,
        user_id: Uuid,
    ) -> Result<BackendCleanupExecutionSummary, BackendRuntimeError> {
        const KEEP: usize = 7;
        let scope = cleanup_artifact_scope(storage_root, CleanupArtifactClass::Backup, user_id)
            .map_err(|err| BackendRuntimeError::InvalidInput(err.to_string()))?;
        let plan = plan_cleanup_candidates_for_scope(&scope, KEEP)?;
        self.remove_planned_cleanup_candidates(plan).await
    }

    async fn execute_restore_import_archive_path(
        &self,
        user_id: Uuid,
        job_id: Uuid,
        archive_path: &Path,
        storage_root: &Path,
    ) -> Result<BackendRestoreRuntimeImportOutcome, BackendRuntimeError> {
        let result = async {
            let payload = read_restore_archive_payload(archive_path)
                .map_err(restore_archive_inspection_error)?;
            let data_json = payload.data_json.as_object().ok_or_else(|| {
                BackendRuntimeError::InvalidInput(
                    "restore archive data.json must be a JSON object".to_string(),
                )
            })?;
            let import_plan = plan_restore_import_from_data_json(data_json)
                .map_err(restore_archive_inspection_error)?;

            ensure_restore_model_preset_references_accessible(
                &self.pool,
                user_id,
                &import_plan.model_preset_ids,
            )
            .await?;
            ensure_restore_user_profile_references_accessible(
                &self.pool,
                user_id,
                &import_plan.retained_user_profile_ids,
            )
            .await?;

            let mut tx = self.pool.begin().await?;
            ensure_restore_user_profile_references_locked(
                &mut tx,
                user_id,
                &import_plan.retained_user_profile_ids,
            )
            .await?;
            let user_row = sqlx::query(
                "UPDATE users
                 SET status = 'restoring',
                     updated_at = NOW()
                 WHERE id = $1
                 RETURNING id",
            )
            .bind(user_id)
            .fetch_optional(tx.as_mut())
            .await?;
            if user_row.is_none() {
                return Err(BackendRuntimeError::NotFound("User not found".to_string()));
            }

            delete_restore_owned_rows(&mut tx, user_id, import_plan.keep_existing_user_profiles)
                .await?;

            let mut default_profile_id = load_restore_default_profile_id(&mut tx, user_id).await?;
            for table_name in restore_import_table_names() {
                let rows =
                    restore_rows_for_table(data_json, table_name, default_profile_id, user_id)?;
                import_restore_table_rows(&mut tx, table_name, rows).await?;
                if *table_name == "user_profiles" {
                    default_profile_id = load_restore_default_profile_id(&mut tx, user_id).await?;
                }
            }
            apply_restore_conversation_heads(&mut tx, restore_conversation_heads(data_json)?)
                .await?;

            apply_restore_user_metadata(&mut tx, user_id, data_json).await?;

            let uploads_root = storage_root.join("uploads");
            let uploads_dir = uploads_root.join(user_id.to_string());
            let archive_filename = archive_path
                .file_name()
                .and_then(|value| value.to_str())
                .ok_or_else(|| {
                    BackendRuntimeError::ArchivePath(
                        "restore import archive filename is invalid".to_string(),
                    )
                })?;
            let stage_dir =
                uploads_root.join(format!(".restore-stage-{user_id}-{archive_filename}"));
            let backup_dir =
                uploads_root.join(format!(".restore-backup-{user_id}-{archive_filename}"));
            let upload_stage =
                stage_restore_upload_files(archive_path, uploads_dir, stage_dir, backup_dir)
                    .map_err(restore_archive_inspection_error)?;

            sqlx::query(
                "UPDATE users
                 SET status = 'active',
                     updated_at = NOW()
                 WHERE id = $1",
            )
            .bind(user_id)
            .execute(tx.as_mut())
            .await?;
            tx.commit().await?;

            for bank_archive in payload.hindsight_bank_archives {
                let character_name = sqlx::query_scalar::<_, String>(
                    "SELECT name FROM ai_characters WHERE id = $1 AND user_id = $2 LIMIT 1",
                )
                .bind(bank_archive.character_id)
                .bind(user_id)
                .fetch_optional(&self.pool)
                .await?
                .ok_or_else(|| {
                    BackendRuntimeError::InvalidInput(format!(
                        "Hindsight backup references missing character {}",
                        bank_archive.character_id
                    ))
                })?;
                let bank_id = memory_bank_id(user_id, bank_archive.character_id);
                self.hindsight
                    .bank_request(
                        reqwest::Method::PUT,
                        &bank_id,
                        &[],
                        &[],
                        Some(json!({ "name": character_name })),
                    )
                    .await?;
                self.hindsight
                    .import_bank_archive(&bank_id, bank_archive.archive)
                    .await?;
            }

            Ok::<_, BackendRuntimeError>((Vec::new(), upload_stage))
        }
        .await;

        match result {
            Ok((rebuild_character_ids, upload_stage)) => Ok(BackendRestoreRuntimeImportOutcome {
                job_id,
                status: "ok".to_string(),
                message: Some("Import (replace) completed".to_string()),
                staged_upload_files: upload_stage.staged_files,
                replaced_existing_uploads: upload_stage.replaced_existing_uploads,
                rebuild_character_ids,
                warnings: vec![],
                error: None,
            }),
            Err(err) => {
                let message = restore_runtime_error_text(&err);
                Ok(BackendRestoreRuntimeImportOutcome {
                    job_id,
                    status: "error".to_string(),
                    message: None,
                    staged_upload_files: vec![],
                    replaced_existing_uploads: false,
                    rebuild_character_ids: vec![],
                    warnings: vec![],
                    error: Some(message),
                })
            }
        }
    }

    async fn write_export_archive(
        &self,
        archive_path: &Path,
        archive_data: &ExportArchiveData,
    ) -> Result<u64, BackendRuntimeError> {
        write_storage_archive_with_hindsight(
            archive_path,
            &archive_data.payload,
            &archive_data.uploads_root,
            &archive_data.hindsight_banks,
        )
    }

    async fn insert_token_usage_row(
        &self,
        usage: &TokenUsageLedgerWrite,
    ) -> Result<BackendTokenLedgerEntry, BackendRuntimeError> {
        insert_token_usage_on(&self.pool, usage).await
    }
}

pub(crate) async fn insert_token_usage_on<'e, E>(
    executor: E,
    usage: &TokenUsageLedgerWrite,
) -> Result<BackendTokenLedgerEntry, BackendRuntimeError>
where
    E: sqlx::Executor<'e, Database = Postgres>,
{
    let row = sqlx::query(
        "INSERT INTO token_usage_ledger
             (id, user_id, conversation_id, model_preset_id, provider, model, task_type,
              prompt_tokens, cache_write_prompt_tokens, cache_read_prompt_tokens,
              completion_tokens, total_tokens, estimated_cost, has_split_cache_tokens)
             VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, TRUE)
             RETURNING id, conversation_id, provider, model, task_type,
                       prompt_tokens, cache_write_prompt_tokens, cache_read_prompt_tokens,
                       completion_tokens, total_tokens, has_split_cache_tokens",
    )
    .bind(Uuid::new_v4())
    .bind(usage.user_id)
    .bind(usage.conversation_id)
    .bind(usage.model_preset_id)
    .bind(&usage.provider)
    .bind(&usage.model)
    .bind(&usage.task_type)
    .bind(token_count_i32(usage.prompt_tokens)?)
    .bind(token_count_i32(usage.cache_write_prompt_tokens)?)
    .bind(token_count_i32(usage.cache_read_prompt_tokens)?)
    .bind(token_count_i32(usage.completion_tokens)?)
    .bind(token_count_i32(usage.total_tokens)?)
    .bind(usage.estimated_cost)
    .fetch_one(executor)
    .await?;

    Ok(BackendTokenLedgerEntry {
        id: row.get("id"),
        conversation_id: row.get("conversation_id"),
        provider: row.get("provider"),
        model: row.get("model"),
        task_type: row.get("task_type"),
        prompt_tokens: row
            .get::<i32, _>("prompt_tokens")
            .try_into()
            .expect("prompt_tokens should be non-negative"),
        cache_write_prompt_tokens: row
            .get::<i32, _>("cache_write_prompt_tokens")
            .try_into()
            .expect("cache_write_prompt_tokens should be non-negative"),
        cache_read_prompt_tokens: row
            .get::<i32, _>("cache_read_prompt_tokens")
            .try_into()
            .expect("cache_read_prompt_tokens should be non-negative"),
        completion_tokens: row
            .get::<i32, _>("completion_tokens")
            .try_into()
            .expect("completion_tokens should be non-negative"),
        total_tokens: row
            .get::<i32, _>("total_tokens")
            .try_into()
            .expect("total_tokens should be non-negative"),
        has_split_cache_tokens: row.get("has_split_cache_tokens"),
    })
}

fn token_count_i32(value: u32) -> Result<i32, BackendRuntimeError> {
    i32::try_from(value).map_err(|_| {
        BackendRuntimeError::InvalidInput(
            "provider token count exceeds the ledger column range".to_string(),
        )
    })
}

fn export_table_names() -> &'static [&'static str] {
    &[
        "user_profiles",
        "prompt_templates",
        "prompt_blocks",
        "prompt_schemes",
        "ai_characters",
        "conversations",
        "chat_messages",
        "chat_message_assets",
        "media_assets",
        "sticker_packs",
        "stickers",
        "ai_diary_entries",
        "ai_moments",
        "ai_moment_media",
        "ai_moment_interactions",
        "calendar_festival_preferences",
        "calendar_anniversaries",
        "token_usage_ledger",
        "token_usage_daily",
        "user_provider_credentials",
        "user_model_profiles",
        "external_data_sources",
    ]
}

fn build_export_table_query(table_name: &str) -> String {
    match table_name {
        "prompt_blocks" => "SELECT row_to_json(row_payload) AS payload FROM (SELECT pb.* FROM prompt_blocks pb JOIN prompt_templates pt ON pt.id = pb.template_id WHERE pt.user_id = $1) AS row_payload".to_string(),
        "chat_messages" => "SELECT row_to_json(row_payload) AS payload FROM (SELECT m.* FROM chat_messages m JOIN conversations c ON c.id = m.conversation_id WHERE c.user_id = $1) AS row_payload".to_string(),
        "chat_message_assets" => "SELECT row_to_json(row_payload) AS payload FROM (SELECT mm.* FROM chat_message_assets mm JOIN chat_messages m ON m.id = mm.message_id JOIN conversations c ON c.id = m.conversation_id WHERE c.user_id = $1) AS row_payload".to_string(),
        "stickers" => "SELECT row_to_json(row_payload) AS payload FROM (SELECT s.* FROM stickers s JOIN sticker_packs sp ON sp.id = s.pack_id WHERE sp.user_id = $1) AS row_payload".to_string(),
        "ai_moment_media" => "SELECT row_to_json(row_payload) AS payload FROM (SELECT amm.* FROM ai_moment_media amm JOIN ai_moments am ON am.id = amm.moment_id WHERE am.user_id = $1) AS row_payload".to_string(),
        direct => format!(
            "SELECT row_to_json(row_payload) AS payload FROM (SELECT * FROM {direct} WHERE user_id = $1) AS row_payload"
        ),
    }
}

fn restore_import_table_names() -> &'static [&'static str] {
    &[
        "user_profiles",
        "prompt_templates",
        "prompt_schemes",
        "ai_characters",
        "conversations",
        "media_assets",
        "sticker_packs",
        "ai_moments",
        "calendar_festival_preferences",
        "calendar_anniversaries",
        "chat_messages",
        "chat_message_assets",
        "stickers",
        "prompt_blocks",
        "ai_moment_media",
        "ai_moment_interactions",
        "ai_diary_entries",
        "token_usage_ledger",
        "token_usage_daily",
        "user_provider_credentials",
        "user_model_profiles",
        "external_data_sources",
    ]
}

fn restore_delete_user_id_table_names(keep_user_profiles: bool) -> Vec<&'static str> {
    let mut tables = vec![
        "calendar_festival_preferences",
        "calendar_anniversaries",
        "ai_moments",
        "ai_diary_entries",
        "token_usage_ledger",
        "token_usage_daily",
        "sticker_packs",
        "media_assets",
        "conversations",
        "prompt_schemes",
        "prompt_templates",
        "user_provider_credentials",
        "user_model_profiles",
        "external_data_sources",
        "ai_characters",
    ];
    if !keep_user_profiles {
        tables.push("user_profiles");
    }
    tables
}

fn quote_sql_identifier(identifier: &str) -> Result<String, BackendRuntimeError> {
    if identifier.is_empty()
        || !identifier
            .bytes()
            .all(|byte| byte == b'_' || byte.is_ascii_alphanumeric())
    {
        return Err(BackendRuntimeError::InvalidInput(format!(
            "unsafe SQL identifier: {identifier}"
        )));
    }
    Ok(format!("\"{identifier}\""))
}

fn json_value_is_restore_truthy(value: &Value) -> bool {
    match value {
        Value::Null => false,
        Value::Bool(value) => *value,
        Value::Number(value) => {
            value.as_i64().is_some_and(|number| number != 0)
                || value.as_u64().is_some_and(|number| number != 0)
                || value.as_f64().is_some_and(|number| number != 0.0)
        }
        Value::String(value) => !value.is_empty(),
        Value::Array(value) => !value.is_empty(),
        Value::Object(value) => !value.is_empty(),
    }
}

fn normalize_restore_sticker_row(row: &mut JsonMap<String, Value>) {
    if row.contains_key("label") && !row.contains_key("tags") {
        let parts = ["label", "trigger_keywords", "emotion_tags"]
            .iter()
            .filter_map(|field| row.get(*field).and_then(Value::as_str))
            .filter(|value| !value.is_empty())
            .collect::<Vec<_>>();
        row.insert("tags".to_string(), Value::String(parts.join(", ")));
    }
    for field in ["label", "trigger_keywords", "emotion_tags"] {
        row.remove(field);
    }
}

fn normalize_restore_import_rows(
    table_name: &str,
    rows: &mut [Value],
    default_profile_id: Option<Uuid>,
    user_id: Uuid,
) -> Result<(), BackendRuntimeError> {
    for row in rows {
        let row = row.as_object_mut().ok_or_else(|| {
            BackendRuntimeError::InvalidInput(format!(
                "restore table {table_name} rows must be JSON objects"
            ))
        })?;
        if !matches!(
            table_name,
            "chat_messages"
                | "chat_message_assets"
                | "stickers"
                | "prompt_blocks"
                | "ai_moment_media"
        ) {
            row.insert("user_id".to_string(), Value::String(user_id.to_string()));
        }
        match table_name {
            "stickers" => normalize_restore_sticker_row(row),
            "ai_characters" => {
                row.remove("user_profile_id");
                row.remove("diary_profile_id");
            }
            "conversations" => {
                // chat_messages are imported after conversations. Restore the head only after
                // both tables exist so the immediate FK never observes a missing message.
                row.remove("active_message_id");
                if let Some(default_profile_id) = default_profile_id {
                    let needs_default = row
                        .get("user_profile_id")
                        .map(|value| !json_value_is_restore_truthy(value))
                        .unwrap_or(true);
                    if needs_default {
                        row.insert(
                            "user_profile_id".to_string(),
                            Value::String(default_profile_id.to_string()),
                        );
                    }
                }
            }
            _ => {}
        }
    }
    Ok(())
}

fn restore_rows_for_table(
    data_json: &JsonMap<String, Value>,
    table_name: &str,
    default_profile_id: Option<Uuid>,
    user_id: Uuid,
) -> Result<Vec<Value>, BackendRuntimeError> {
    let Some(value) = data_json.get(table_name) else {
        return Ok(vec![]);
    };
    let Some(rows) = value.as_array() else {
        return Err(BackendRuntimeError::InvalidInput(format!(
            "restore table {table_name} must be a JSON array"
        )));
    };
    if rows.is_empty() {
        return Ok(vec![]);
    }
    let mut rows = rows.clone();
    normalize_restore_import_rows(table_name, &mut rows, default_profile_id, user_id)?;
    Ok(rows)
}

fn restore_conversation_heads(
    data_json: &JsonMap<String, Value>,
) -> Result<Vec<(Uuid, Uuid)>, BackendRuntimeError> {
    let Some(rows) = data_json.get("conversations") else {
        return Ok(Vec::new());
    };
    let rows = rows.as_array().ok_or_else(|| {
        BackendRuntimeError::InvalidInput(
            "restore table conversations must be a JSON array".to_string(),
        )
    })?;
    rows.iter()
        .filter_map(|row| {
            let row = match row.as_object() {
                Some(row) => row,
                None => {
                    return Some(Err(BackendRuntimeError::InvalidInput(
                        "restore table conversations rows must be JSON objects".to_string(),
                    )));
                }
            };
            let head_value = row.get("active_message_id")?;
            if head_value.is_null() {
                return None;
            }
            let parse_uuid = |field_name: &str, value: Option<&Value>| {
                value
                    .and_then(Value::as_str)
                    .and_then(|value| Uuid::parse_str(value).ok())
                    .filter(|value| !value.is_nil())
                    .ok_or_else(|| {
                        BackendRuntimeError::InvalidInput(format!(
                            "conversations.{field_name} must be a UUID"
                        ))
                    })
            };
            Some(parse_uuid("id", row.get("id")).and_then(|conversation_id| {
                parse_uuid("active_message_id", Some(head_value))
                    .map(|head_id| (conversation_id, head_id))
            }))
        })
        .collect()
}

fn build_restore_delete_user_id_table_query(
    table_name: &str,
) -> Result<String, BackendRuntimeError> {
    Ok(format!(
        "DELETE FROM {} WHERE user_id = $1",
        quote_sql_identifier(table_name)?
    ))
}

fn build_restore_insert_table_query(table_name: &str) -> Result<String, BackendRuntimeError> {
    let quoted_table = quote_sql_identifier(table_name)?;
    Ok(format!(
        "INSERT INTO {quoted_table} SELECT * FROM jsonb_populate_recordset(NULL::{quoted_table}, $1::jsonb)"
    ))
}

fn restore_archive_inspection_error(
    err: crate::restore_archive::RestoreArchiveInspectionError,
) -> BackendRuntimeError {
    BackendRuntimeError::InvalidInput(err.to_string())
}

fn restore_user_metadata_field(data_json: &JsonMap<String, Value>, field: &str) -> Option<String> {
    data_json
        .get("user")
        .and_then(Value::as_object)
        .and_then(|user| user.get(field))
        .and_then(Value::as_str)
        .map(str::trim)
        .filter(|value| !value.is_empty())
        .map(str::to_string)
}

const RESTORE_ACCESSIBLE_MODEL_PRESETS_SQL: &str = "SELECT id FROM model_presets \
     WHERE id = ANY($1::uuid[]) AND (user_id IS NULL OR user_id = $2)";

async fn ensure_restore_model_preset_references_accessible(
    pool: &PgPool,
    user_id: Uuid,
    preset_ids: &BTreeSet<Uuid>,
) -> Result<(), BackendRuntimeError> {
    if preset_ids.is_empty() {
        return Ok(());
    }
    let expected_ids = preset_ids.iter().copied().collect::<Vec<_>>();
    let accessible_ids = sqlx::query_scalar::<_, Uuid>(RESTORE_ACCESSIBLE_MODEL_PRESETS_SQL)
        .bind(&expected_ids)
        .bind(user_id)
        .fetch_all(pool)
        .await?;
    if accessible_ids.len() != expected_ids.len() {
        return Err(BackendRuntimeError::InvalidInput(
            "Restore archive references unavailable model presets".to_string(),
        ));
    }
    Ok(())
}

const RESTORE_ACCESSIBLE_USER_PROFILES_SQL: &str = "SELECT id FROM user_profiles \
     WHERE id = ANY($1::uuid[]) AND user_id = $2";

async fn ensure_restore_user_profile_references_accessible(
    pool: &PgPool,
    user_id: Uuid,
    profile_ids: &BTreeSet<Uuid>,
) -> Result<(), BackendRuntimeError> {
    if profile_ids.is_empty() {
        return Ok(());
    }
    let expected_ids = profile_ids.iter().copied().collect::<Vec<_>>();
    let accessible_ids = sqlx::query_scalar::<_, Uuid>(RESTORE_ACCESSIBLE_USER_PROFILES_SQL)
        .bind(&expected_ids)
        .bind(user_id)
        .fetch_all(pool)
        .await?;
    if accessible_ids.len() != expected_ids.len() {
        return Err(BackendRuntimeError::InvalidInput(
            "Restore archive references unavailable user profiles".to_string(),
        ));
    }
    Ok(())
}

const RESTORE_LOCKED_USER_PROFILES_SQL: &str = "SELECT id FROM user_profiles \
     WHERE id = ANY($1::uuid[]) AND user_id = $2 FOR UPDATE";

async fn ensure_restore_user_profile_references_locked(
    tx: &mut Transaction<'_, Postgres>,
    user_id: Uuid,
    profile_ids: &BTreeSet<Uuid>,
) -> Result<(), BackendRuntimeError> {
    if profile_ids.is_empty() {
        return Ok(());
    }
    let expected_ids = profile_ids.iter().copied().collect::<Vec<_>>();
    let accessible_ids = sqlx::query_scalar::<_, Uuid>(RESTORE_LOCKED_USER_PROFILES_SQL)
        .bind(&expected_ids)
        .bind(user_id)
        .fetch_all(tx.as_mut())
        .await?;
    if accessible_ids.len() != expected_ids.len() {
        return Err(BackendRuntimeError::InvalidInput(
            "Restore archive references unavailable user profiles".to_string(),
        ));
    }
    Ok(())
}

const RESTORE_DEFAULT_PROFILE_SQL: &str = "SELECT id
         FROM user_profiles
         WHERE user_id = $1
           AND is_default = TRUE
         ORDER BY created_at
         LIMIT 1
         FOR UPDATE";

const RESTORE_FALLBACK_PROFILE_SQL: &str = "SELECT id
         FROM user_profiles
         WHERE user_id = $1
         ORDER BY created_at
         LIMIT 1
         FOR UPDATE";

async fn load_restore_default_profile_id(
    tx: &mut Transaction<'_, Postgres>,
    user_id: Uuid,
) -> Result<Option<Uuid>, BackendRuntimeError> {
    let row = sqlx::query(RESTORE_DEFAULT_PROFILE_SQL)
        .bind(user_id)
        .fetch_optional(tx.as_mut())
        .await?;
    if let Some(row) = row {
        return Ok(Some(row.get("id")));
    }

    let row = sqlx::query(RESTORE_FALLBACK_PROFILE_SQL)
        .bind(user_id)
        .fetch_optional(tx.as_mut())
        .await?;
    Ok(row.map(|row| row.get("id")))
}

async fn delete_restore_owned_rows(
    tx: &mut Transaction<'_, Postgres>,
    user_id: Uuid,
    keep_user_profiles: bool,
) -> Result<(), BackendRuntimeError> {
    for query in [
        "DELETE FROM ai_moment_media WHERE moment_id IN (SELECT id FROM ai_moments WHERE user_id = $1)",
        "DELETE FROM ai_moment_interactions WHERE moment_id IN (SELECT id FROM ai_moments WHERE user_id = $1)",
        "DELETE FROM chat_message_assets WHERE message_id IN (SELECT m.id FROM chat_messages m JOIN conversations c ON c.id = m.conversation_id WHERE c.user_id = $1)",
        "DELETE FROM chat_messages WHERE conversation_id IN (SELECT id FROM conversations WHERE user_id = $1)",
        "DELETE FROM prompt_blocks WHERE template_id IN (SELECT id FROM prompt_templates WHERE user_id = $1)",
        "DELETE FROM stickers WHERE pack_id IN (SELECT id FROM sticker_packs WHERE user_id = $1)",
    ] {
        sqlx::query(query)
            .bind(user_id)
            .execute(tx.as_mut())
            .await?;
    }

    for table_name in restore_delete_user_id_table_names(keep_user_profiles) {
        let query = build_restore_delete_user_id_table_query(table_name)?;
        sqlx::query(&query)
            .bind(user_id)
            .execute(tx.as_mut())
            .await?;
    }
    Ok(())
}

async fn import_restore_table_rows(
    tx: &mut Transaction<'_, Postgres>,
    table_name: &str,
    rows: Vec<Value>,
) -> Result<(), BackendRuntimeError> {
    if rows.is_empty() {
        return Ok(());
    }
    let query = build_restore_insert_table_query(table_name)?;
    sqlx::query(&query)
        .bind(Value::Array(rows))
        .execute(tx.as_mut())
        .await?;
    Ok(())
}

async fn apply_restore_conversation_heads(
    tx: &mut Transaction<'_, Postgres>,
    conversation_heads: Vec<(Uuid, Uuid)>,
) -> Result<(), BackendRuntimeError> {
    for (conversation_id, head_id) in conversation_heads {
        let result = sqlx::query(
            "UPDATE conversations
             SET active_message_id = $2
             WHERE id = $1",
        )
        .bind(conversation_id)
        .bind(head_id)
        .execute(tx.as_mut())
        .await?;
        if result.rows_affected() != 1 {
            return Err(BackendRuntimeError::InvalidInput(format!(
                "restore conversation {conversation_id} is missing while applying its active head"
            )));
        }
    }
    Ok(())
}

async fn apply_restore_user_metadata(
    tx: &mut Transaction<'_, Postgres>,
    user_id: Uuid,
    data_json: &JsonMap<String, Value>,
) -> Result<(), BackendRuntimeError> {
    let username = restore_user_metadata_field(data_json, "username");
    let timezone = restore_user_metadata_field(data_json, "timezone");
    if username.is_none() && timezone.is_none() {
        return Ok(());
    }

    sqlx::query(
        "UPDATE users
         SET username = COALESCE($2, username),
             timezone = COALESCE($3, timezone),
             updated_at = NOW()
         WHERE id = $1",
    )
    .bind(user_id)
    .bind(username)
    .bind(timezone)
    .execute(tx.as_mut())
    .await?;
    Ok(())
}

fn restore_runtime_error_text(err: &BackendRuntimeError) -> String {
    let raw = match err {
        BackendRuntimeError::NotFound(detail) | BackendRuntimeError::InvalidInput(detail) => {
            detail.clone()
        }
        _ => err.to_string(),
    };
    raw.chars().take(500).collect()
}

const STREAM_LIFECYCLE_KEY: &str = "_stream_lifecycle";
const STREAM_FINALIZED: &str = "finalized";

fn update_chat_message_content_query() -> &'static str {
    "UPDATE chat_messages
     SET parts =
             CASE WHEN COALESCE($3, '') = '' THEN '[]'::jsonb
                  ELSE jsonb_build_array(jsonb_build_object('type', 'reasoning', 'text', $3))
             END
             ||
             CASE WHEN $2 = '' THEN '[]'::jsonb
                  ELSE jsonb_build_array(jsonb_build_object('type', 'text', 'text', $2))
             END,
         metadata = CASE
             WHEN $5 THEN jsonb_set(
                 COALESCE($4::jsonb, metadata, '{}'::jsonb),
                 '{_stream_lifecycle}',
                 to_jsonb('finalized'::text),
                 TRUE
             )
             ELSE COALESCE($4::jsonb, metadata)
         END,
         status = CASE WHEN $5 THEN 'complete' ELSE 'running' END,
         updated_at = NOW()
     WHERE id = $1
       AND role = 'assistant'
       AND deleted_at IS NULL
       AND COALESCE(metadata->>'_stream_lifecycle', '')
           NOT IN ('cancelled_partial', 'cancelled_empty')
       AND ($5 OR COALESCE(metadata->>'_stream_lifecycle', '') <> 'finalized')"
}

async fn lock_writable_assistant_branch(
    tx: &mut Transaction<'_, Postgres>,
    assistant_message_id: Uuid,
) -> Result<bool, BackendRuntimeError> {
    let coordinates = sqlx::query(
        "SELECT conversation_id, parent_id
         FROM chat_messages
         WHERE id = $1
           AND role = 'assistant'
           AND deleted_at IS NULL",
    )
    .bind(assistant_message_id)
    .fetch_optional(tx.as_mut())
    .await?;
    let Some(coordinates) = coordinates else {
        return Ok(false);
    };
    let conversation_id: Uuid = coordinates.get("conversation_id");
    let Some(parent_id) = coordinates.get::<Option<Uuid>, _>("parent_id") else {
        return Ok(false);
    };

    let conversation_head = sqlx::query_scalar::<_, Option<Uuid>>(
        "SELECT active_message_id FROM conversations WHERE id = $1 FOR UPDATE",
    )
    .bind(conversation_id)
    .fetch_optional(tx.as_mut())
    .await?;
    if conversation_head.flatten() != Some(assistant_message_id) {
        return Ok(false);
    }

    let parent_deleted = sqlx::query_scalar::<_, bool>(
        "SELECT deleted_at IS NOT NULL
         FROM chat_messages
         WHERE id = $1
           AND conversation_id = $2
           AND role = 'user'
         FOR UPDATE",
    )
    .bind(parent_id)
    .bind(conversation_id)
    .fetch_optional(tx.as_mut())
    .await?;
    if parent_deleted != Some(false) {
        return Ok(false);
    }

    sqlx::query(
        "SELECT id
         FROM chat_messages
         WHERE conversation_id = $1
           AND parent_id = $2
         ORDER BY id
         FOR UPDATE",
    )
    .bind(conversation_id)
    .bind(parent_id)
    .fetch_all(tx.as_mut())
    .await?;
    Ok(true)
}

#[async_trait]
impl BackendRuntimeRepository for SqlxBackendRuntimeRepository {
    async fn insert_assistant_message(
        &self,
        request: &BackendMessageStartRequest,
    ) -> Result<BackendMessageRecord, BackendRuntimeError> {
        let mut tx = self.pool.begin().await?;
        let conversation_exists =
            sqlx::query_scalar::<_, Uuid>("SELECT id FROM conversations WHERE id = $1 FOR UPDATE")
                .bind(request.conversation_id)
                .fetch_optional(tx.as_mut())
                .await?
                .is_some();
        if !conversation_exists {
            return Err(BackendRuntimeError::NotFound(
                "Conversation not found".to_string(),
            ));
        }

        let parent = sqlx::query_as::<_, (String, bool, bool)>(BACKEND_PARENT_LOCK_QUERY)
            .bind(request.parent_id)
            .bind(request.conversation_id)
            .fetch_optional(tx.as_mut())
            .await?;
        validate_candidate_parent_state(parent)?;

        sqlx::query(
            "SELECT id
             FROM chat_messages
             WHERE conversation_id = $1
               AND parent_id = $2
             ORDER BY id
             FOR UPDATE",
        )
        .bind(request.conversation_id)
        .bind(request.parent_id)
        .fetch_all(tx.as_mut())
        .await?;

        let message_id = request.message_id.unwrap_or_else(Uuid::new_v4);
        let row = sqlx::query(
            "INSERT INTO chat_messages
             (id, conversation_id, parent_id, role, parts, metadata, status, format_version,
              created_at, updated_at)
             VALUES ($1, $2, $3, 'assistant', '[]'::jsonb, '{}'::jsonb,
                     'running', 1, NOW(), NOW())
             RETURNING id, conversation_id, parent_id, role",
        )
        .bind(message_id)
        .bind(request.conversation_id)
        .bind(request.parent_id)
        .fetch_one(tx.as_mut())
        .await?;

        sqlx::query(
            "UPDATE conversations SET active_message_id = $2, updated_at = NOW() WHERE id = $1",
        )
        .bind(request.conversation_id)
        .bind(message_id)
        .execute(tx.as_mut())
        .await?;
        tx.commit().await?;

        Ok(BackendMessageRecord {
            id: row.get("id"),
            conversation_id: row.get("conversation_id"),
            role: row.get("role"),
        })
    }

    async fn finalize_chat_message(
        &self,
        request: &BackendChatFinalizeRequest,
    ) -> Result<(), BackendRuntimeError> {
        let mut tx = self.pool.begin().await?;
        if !lock_writable_assistant_branch(&mut tx, request.assistant_message_id).await? {
            return Err(BackendRuntimeError::NotFound(
                "Assistant message is no longer writable".to_string(),
            ));
        }
        let updated = sqlx::query(
            "UPDATE chat_messages
             SET parts =
                     CASE WHEN COALESCE($3, '') = '' THEN '[]'::jsonb
                          ELSE jsonb_build_array(jsonb_build_object('type', 'reasoning', 'text', $3))
                     END
                     ||
                     CASE WHEN $2 = '' THEN '[]'::jsonb
                          ELSE jsonb_build_array(jsonb_build_object('type', 'text', 'text', $2))
                     END,
                 metadata = jsonb_set(
                     COALESCE($4::jsonb, metadata, '{}'::jsonb),
                     '{_stream_lifecycle}',
                     to_jsonb('finalized'::text),
                     TRUE
                 ),
                 status = 'complete',
                 updated_at = NOW()
             WHERE id = $1
               AND role = 'assistant'
               AND deleted_at IS NULL
               AND COALESCE(metadata->>'_stream_lifecycle', '')
                   NOT IN ('cancelled_partial', 'cancelled_empty')",
        )
        .bind(request.assistant_message_id)
        .bind(&request.final_content)
        .bind(&request.thinking)
        .bind(&request.metadata)
        .execute(tx.as_mut())
        .await?
        .rows_affected();
        if updated != 1 {
            return Err(BackendRuntimeError::NotFound(
                "Assistant message is no longer writable".to_string(),
            ));
        }
        tx.commit().await?;
        Ok(())
    }

    async fn update_chat_message_content(
        &self,
        request: &BackendMessageContentRequest,
    ) -> Result<(), BackendRuntimeError> {
        let mut tx = self.pool.begin().await?;
        if !lock_writable_assistant_branch(&mut tx, request.assistant_message_id).await? {
            return Err(BackendRuntimeError::NotFound(
                "Assistant message is no longer writable".to_string(),
            ));
        }
        let updated = sqlx::query(update_chat_message_content_query())
            .bind(request.assistant_message_id)
            .bind(&request.final_content)
            .bind(&request.thinking)
            .bind(&request.metadata)
            .bind(request.finalize)
            .execute(tx.as_mut())
            .await?
            .rows_affected();
        if updated != 1 {
            return Err(BackendRuntimeError::NotFound(
                "Assistant message is no longer writable".to_string(),
            ));
        }
        tx.commit().await?;
        Ok(())
    }

    async fn cancel_chat_message(
        &self,
        request: &BackendMessageCancelRequest,
    ) -> Result<BackendMessageCancelResponse, BackendRuntimeError> {
        let mut tx = self.pool.begin().await?;

        let conversation =
            sqlx::query("SELECT active_message_id FROM conversations WHERE id = $1 FOR UPDATE")
                .bind(request.conversation_id)
                .fetch_optional(tx.as_mut())
                .await?;
        let Some(conversation) = conversation else {
            tx.commit().await?;
            return Ok(BackendMessageCancelResponse {
                assistant_message_id: request.assistant_message_id,
                outcome: BackendMessageCancelOutcome::AlreadyAbsent,
                restored_message_id: None,
            });
        };
        let active_message_id: Option<Uuid> = conversation.get("active_message_id");

        let parent_deleted = sqlx::query_scalar::<_, bool>(
            "SELECT deleted_at IS NOT NULL
             FROM chat_messages
             WHERE id = $1
               AND conversation_id = $2
               AND role = 'user'
             FOR UPDATE",
        )
        .bind(request.parent_message_id)
        .bind(request.conversation_id)
        .fetch_optional(tx.as_mut())
        .await?;
        let Some(parent_deleted) = parent_deleted else {
            tx.commit().await?;
            return Ok(BackendMessageCancelResponse {
                assistant_message_id: request.assistant_message_id,
                outcome: BackendMessageCancelOutcome::AlreadyAbsent,
                restored_message_id: None,
            });
        };

        sqlx::query(
            "SELECT id
             FROM chat_messages
             WHERE conversation_id = $1
               AND parent_id = $2
             ORDER BY id
             FOR UPDATE",
        )
        .bind(request.conversation_id)
        .bind(request.parent_message_id)
        .fetch_all(tx.as_mut())
        .await?;

        let placeholder = sqlx::query(
            "SELECT parts, metadata, status
             FROM chat_messages
             WHERE id = $1
               AND conversation_id = $2
               AND parent_id = $3
               AND role = 'assistant'
               AND deleted_at IS NULL",
        )
        .bind(request.assistant_message_id)
        .bind(request.conversation_id)
        .bind(request.parent_message_id)
        .fetch_optional(tx.as_mut())
        .await?;

        let Some(placeholder) = placeholder else {
            tx.commit().await?;
            return Ok(BackendMessageCancelResponse {
                assistant_message_id: request.assistant_message_id,
                outcome: BackendMessageCancelOutcome::AlreadyAbsent,
                restored_message_id: None,
            });
        };

        let stored_parts: Value = placeholder.get("parts");
        let metadata: Option<Value> = placeholder.get("metadata");
        let stored_status: String = placeholder.get("status");
        let lifecycle = metadata
            .as_ref()
            .and_then(Value::as_object)
            .and_then(|value| value.get(STREAM_LIFECYCLE_KEY))
            .and_then(Value::as_str);
        if stored_parts
            .as_array()
            .is_some_and(|parts| !parts.is_empty())
            || lifecycle == Some(STREAM_FINALIZED)
            || stored_status == "complete"
        {
            tx.commit().await?;
            return Ok(BackendMessageCancelResponse {
                assistant_message_id: request.assistant_message_id,
                outcome: BackendMessageCancelOutcome::AlreadyFinalized,
                restored_message_id: None,
            });
        }

        if !request.partial_content.is_empty()
            || request.thinking.as_deref().is_some_and(|v| !v.is_empty())
        {
            let updated = sqlx::query(
                "UPDATE chat_messages
                 SET parts =
                         CASE WHEN COALESCE($3, '') = '' THEN '[]'::jsonb
                              ELSE jsonb_build_array(jsonb_build_object('type', 'reasoning', 'text', $3))
                         END
                         ||
                         CASE WHEN $2 = '' THEN '[]'::jsonb
                              ELSE jsonb_build_array(jsonb_build_object('type', 'text', 'text', $2))
                         END,
                     metadata = jsonb_set(
                         COALESCE(metadata, '{}'::jsonb),
                         '{_stream_lifecycle}',
                         to_jsonb('cancelled_partial'::text),
                         TRUE
                     ),
                     status = 'cancelled',
                     updated_at = NOW()
                 WHERE id = $1
                   AND conversation_id = $4
                   AND parent_id = $5
                   AND role = 'assistant'
                   AND deleted_at IS NULL
                   AND parts = '[]'::jsonb
                   AND COALESCE(metadata->>'_stream_lifecycle', '') = ''",
            )
            .bind(request.assistant_message_id)
            .bind(&request.partial_content)
            .bind(&request.thinking)
            .bind(request.conversation_id)
            .bind(request.parent_message_id)
            .execute(tx.as_mut())
            .await?
            .rows_affected();
            if updated != 1 {
                return Err(BackendRuntimeError::Database(sqlx::Error::Protocol(
                    "cancelled message partial-content compare-and-set failed".to_string(),
                )));
            }
            tx.commit().await?;
            return Ok(BackendMessageCancelResponse {
                assistant_message_id: request.assistant_message_id,
                outcome: BackendMessageCancelOutcome::PartialPersisted,
                restored_message_id: None,
            });
        }

        let deleted = sqlx::query(
            "UPDATE chat_messages
             SET deleted_at = NOW(),
                 status = 'cancelled',
                 metadata = jsonb_set(
                     COALESCE(metadata, '{}'::jsonb),
                     '{_stream_lifecycle}',
                     to_jsonb('cancelled_empty'::text),
                     TRUE
                 ),
                 updated_at = NOW()
             WHERE id = $1
               AND conversation_id = $2
               AND parent_id = $3
               AND role = 'assistant'
               AND deleted_at IS NULL
               AND parts = '[]'::jsonb
               AND COALESCE(metadata->>'_stream_lifecycle', '') = ''",
        )
        .bind(request.assistant_message_id)
        .bind(request.conversation_id)
        .bind(request.parent_message_id)
        .execute(tx.as_mut())
        .await?
        .rows_affected();
        if deleted != 1 {
            return Err(BackendRuntimeError::Database(sqlx::Error::Protocol(
                "cancelled empty message compare-and-set failed".to_string(),
            )));
        }

        let restored_message_id =
            if active_message_id == Some(request.assistant_message_id) && !parent_deleted {
                if let Some(restore_message_id) = request.restore_message_id {
                    sqlx::query_scalar::<_, Uuid>(
                        "SELECT id
                     FROM chat_messages
                     WHERE id = $1
                       AND conversation_id = $2
                       AND parent_id = $3
                       AND role = 'assistant'
                       AND deleted_at IS NULL
                     FOR UPDATE",
                    )
                    .bind(restore_message_id)
                    .bind(request.conversation_id)
                    .bind(request.parent_message_id)
                    .fetch_optional(tx.as_mut())
                    .await?
                } else {
                    None
                }
            } else {
                None
            };

        if active_message_id == Some(request.assistant_message_id) {
            let next_head =
                restored_message_id.or((!parent_deleted).then_some(request.parent_message_id));
            sqlx::query(
                "UPDATE conversations SET active_message_id = $2, updated_at = NOW() WHERE id = $1",
            )
            .bind(request.conversation_id)
            .bind(next_head)
            .execute(tx.as_mut())
            .await?;
        }

        tx.commit().await?;
        Ok(BackendMessageCancelResponse {
            assistant_message_id: request.assistant_message_id,
            outcome: BackendMessageCancelOutcome::SoftDeleted,
            restored_message_id,
        })
    }

    async fn insert_token_usage_entry(
        &self,
        plan: &ChatStreamWritePlan,
    ) -> Result<BackendTokenLedgerEntry, BackendRuntimeError> {
        self.insert_token_usage_row(&plan.token_usage).await
    }

    async fn insert_token_usage_write(
        &self,
        usage: &TokenUsageLedgerWrite,
    ) -> Result<BackendTokenLedgerEntry, BackendRuntimeError> {
        self.insert_token_usage_row(usage).await
    }

    async fn begin_backup_runtime(
        &self,
        request: &BackendBackupStartRequest,
    ) -> Result<BackendBackupStartResponse, BackendRuntimeError> {
        let target_date = validate_backup_target_date(&request.target_date)?;
        let job_id = Uuid::new_v4();
        sqlx::query(
            "INSERT INTO async_jobs
             (id, user_id, job_type, status, payload, result, attempts, max_attempts, error_message)
             VALUES ($1, $2, 'backup', 'pending', $3::jsonb, NULL, 0, 3, NULL)",
        )
        .bind(job_id)
        .bind(request.user_id)
        .bind(json!({ "target_date": target_date }))
        .execute(&self.pool)
        .await?;

        Ok(BackendBackupStartResponse {
            job_id: job_id.to_string(),
            status: "pending".to_string(),
            target_date,
        })
    }

    async fn execute_backup_runtime(
        &self,
        request: &BackendBackupExecuteRequest,
        storage_path: &str,
    ) -> Result<BackendBackupExecuteResponse, BackendRuntimeError> {
        let target_date = validate_backup_target_date(&request.target_date)?;
        let updated = sqlx::query(
            "UPDATE async_jobs
             SET status = 'running',
                 attempts = attempts + 1,
                 updated_at = NOW()
             WHERE id = $1
               AND user_id = $2
               AND job_type = 'backup'",
        )
        .bind(request.job_id)
        .bind(request.user_id)
        .execute(&self.pool)
        .await?;
        if updated.rows_affected() != 1 {
            return Err(BackendRuntimeError::NotFound(
                "Backup job not found".to_string(),
            ));
        }

        let storage_root = PathBuf::from(storage_path);
        let backups_scope =
            cleanup_artifact_scope(&storage_root, CleanupArtifactClass::Backup, request.user_id)
                .map_err(|err| BackendRuntimeError::InvalidInput(err.to_string()))?;
        let backups_dir = backups_scope.directory.clone();
        let archive_path = backups_dir.join(format!("{target_date}.tar.gz"));
        let uploads_root = storage_root
            .join("uploads")
            .join(request.user_id.to_string());

        let result = async {
            let archive_data = self
                .load_export_archive_data(request.user_id, uploads_root)
                .await?;
            let size = self
                .write_export_archive(&archive_path, &archive_data)
                .await?;
            let storage_key = format!("backups/{}/{}.tar.gz", request.user_id, target_date);
            let filename = archive_path
                .file_name()
                .and_then(|value| value.to_str())
                .ok_or_else(|| {
                    BackendRuntimeError::ArchivePath("invalid backup filename".to_string())
                })?;
            let checksum = storage_archive_sha256(&archive_path)?;
            let metadata = json!({"job_id": request.job_id});
            register_artifact(
                &self.pool,
                RegisterArtifact {
                    user_id: request.user_id,
                    kind: "backup",
                    storage_key: &storage_key,
                    filename,
                    mime_type: "application/gzip",
                    byte_size: i64::try_from(size).map_err(|_| {
                        BackendRuntimeError::ArchivePath(
                            "backup archive size is invalid".to_string(),
                        )
                    })?,
                    checksum: &checksum,
                    metadata: &metadata,
                },
            )
            .await
            .map_err(BackendRuntimeError::Database)?;
            let cleaned = self
                .cleanup_old_backups_for_user(&storage_root, backups_scope.owner_user_id)
                .await?;
            Ok::<(u64, BackendCleanupExecutionSummary), BackendRuntimeError>((size, cleaned))
        }
        .await;

        match result {
            Ok((size, cleanup)) => {
                let filename = archive_path
                    .file_name()
                    .and_then(|v| v.to_str())
                    .ok_or_else(|| {
                        BackendRuntimeError::ArchivePath("invalid backup filename".to_string())
                    })?
                    .to_string();
                let result_json = json!({
                    "filename": filename,
                    "size_bytes": size,
                    "cleaned_backups": cleanup.removed_count,
                    "cleanup": cleanup_summary_json(&cleanup)?,
                    "target_date": target_date,
                });
                sqlx::query(
                    "UPDATE async_jobs
                     SET status = 'completed',
                         result = $3::jsonb,
                         error_message = NULL,
                         updated_at = NOW()
                     WHERE id = $1
                       AND user_id = $2",
                )
                .bind(request.job_id)
                .bind(request.user_id)
                .bind(&result_json)
                .execute(&self.pool)
                .await?;
                Ok(BackendBackupExecuteResponse {
                    job_id: request.job_id.to_string(),
                    status: "completed".to_string(),
                    filename: result_json["filename"].as_str().map(str::to_string),
                    size_bytes: result_json["size_bytes"].as_u64(),
                    cleaned_backups: result_json["cleaned_backups"].as_u64(),
                    cleanup: Some(cleanup),
                    error: None,
                })
            }
            Err(err) => {
                let message = err.to_string().chars().take(500).collect::<String>();
                self.mark_backup_runtime_failed(request.job_id, &message)
                    .await?;
                Ok(BackendBackupExecuteResponse {
                    job_id: request.job_id.to_string(),
                    status: "failed".to_string(),
                    filename: None,
                    size_bytes: None,
                    cleaned_backups: None,
                    cleanup: None,
                    error: Some(message),
                })
            }
        }
    }

    async fn mark_backup_runtime_failed(
        &self,
        job_id: Uuid,
        error_message: &str,
    ) -> Result<(), BackendRuntimeError> {
        sqlx::query(
            "UPDATE async_jobs
             SET status = 'failed',
                 error_message = $2,
                 updated_at = NOW()
             WHERE id = $1",
        )
        .bind(job_id)
        .bind(error_message.chars().take(500).collect::<String>())
        .execute(&self.pool)
        .await?;
        Ok(())
    }

    async fn begin_restore_runtime(
        &self,
        request: &BackendRestoreStartRequest,
    ) -> Result<BackendRestoreStartResponse, BackendRuntimeError> {
        let filename = request.filename.trim();
        if filename.is_empty() {
            return Err(BackendRuntimeError::InvalidInput(
                "restore filename is required".to_string(),
            ));
        }

        let job_id = Uuid::new_v4();
        sqlx::query(
            "INSERT INTO async_jobs
             (id, user_id, job_type, status, payload, result, attempts, max_attempts, error_message)
             VALUES ($1, $2, 'restore', 'pending', $3::jsonb, NULL, 0, 3, NULL)",
        )
        .bind(job_id)
        .bind(request.user_id)
        .bind(json!({ "filename": filename }))
        .execute(&self.pool)
        .await?;

        Ok(BackendRestoreStartResponse {
            job_id: job_id.to_string(),
            status: "pending".to_string(),
            message: RESTORE_START_MESSAGE.to_string(),
        })
    }

    async fn execute_restore_runtime_import(
        &self,
        request: &BackendRestoreExecuteRequest,
        storage_path: &str,
    ) -> Result<BackendRestoreRuntimeImportOutcome, BackendRuntimeError> {
        validate_restore_archive_filename(&request.filename)?;
        let updated = sqlx::query(
            "UPDATE async_jobs
             SET status = 'running',
                 attempts = attempts + 1,
                 updated_at = NOW()
             WHERE id = $1
               AND user_id = $2
               AND job_type = 'restore'",
        )
        .bind(request.job_id)
        .bind(request.user_id)
        .execute(&self.pool)
        .await?;
        if updated.rows_affected() != 1 {
            return Err(BackendRuntimeError::NotFound(
                "Restore job not found".to_string(),
            ));
        }

        let storage_root = PathBuf::from(storage_path);
        let backups_scope =
            cleanup_artifact_scope(&storage_root, CleanupArtifactClass::Backup, request.user_id)
                .map_err(|err| BackendRuntimeError::InvalidInput(err.to_string()))?;
        let archive_path = backups_scope.directory.join(&request.filename);

        let result = async {
            if !restore_backup_archive_in_scope_is_regular_file_no_follow(
                &storage_root,
                request.user_id,
                &archive_path,
            ) {
                return Err(BackendRuntimeError::NotFound(
                    "Backup not found".to_string(),
                ));
            }

            let payload = read_restore_archive_payload(&archive_path)
                .map_err(restore_archive_inspection_error)?;
            let data_json = payload.data_json.as_object().ok_or_else(|| {
                BackendRuntimeError::InvalidInput(
                    "restore archive data.json must be a JSON object".to_string(),
                )
            })?;
            let import_plan = plan_restore_import_from_data_json(data_json)
                .map_err(restore_archive_inspection_error)?;

            ensure_restore_model_preset_references_accessible(
                &self.pool,
                request.user_id,
                &import_plan.model_preset_ids,
            )
            .await?;
            ensure_restore_user_profile_references_accessible(
                &self.pool,
                request.user_id,
                &import_plan.retained_user_profile_ids,
            )
            .await?;

            let mut tx = self.pool.begin().await?;
            ensure_restore_user_profile_references_locked(
                &mut tx,
                request.user_id,
                &import_plan.retained_user_profile_ids,
            )
            .await?;
            let user_row = sqlx::query(
                "UPDATE users
                 SET status = 'restoring',
                     updated_at = NOW()
                 WHERE id = $1
                 RETURNING id",
            )
            .bind(request.user_id)
            .fetch_optional(tx.as_mut())
            .await?;
            if user_row.is_none() {
                return Err(BackendRuntimeError::NotFound("User not found".to_string()));
            }

            delete_restore_owned_rows(
                &mut tx,
                request.user_id,
                import_plan.keep_existing_user_profiles,
            )
            .await?;

            let mut default_profile_id =
                load_restore_default_profile_id(&mut tx, request.user_id).await?;
            for table_name in restore_import_table_names() {
                let rows = restore_rows_for_table(
                    data_json,
                    table_name,
                    default_profile_id,
                    request.user_id,
                )?;
                import_restore_table_rows(&mut tx, table_name, rows).await?;
                if *table_name == "user_profiles" {
                    default_profile_id =
                        load_restore_default_profile_id(&mut tx, request.user_id).await?;
                }
            }
            apply_restore_conversation_heads(&mut tx, restore_conversation_heads(data_json)?)
                .await?;

            apply_restore_user_metadata(&mut tx, request.user_id, data_json).await?;

            let uploads_root = storage_root.join("uploads");
            let uploads_dir = uploads_root.join(request.user_id.to_string());
            let stage_dir = uploads_root.join(format!(
                ".restore-stage-{}-{}",
                request.user_id, request.filename
            ));
            let backup_dir = uploads_root.join(format!(
                ".restore-backup-{}-{}",
                request.user_id, request.filename
            ));
            let upload_stage =
                stage_restore_upload_files(&archive_path, uploads_dir, stage_dir, backup_dir)
                    .map_err(restore_archive_inspection_error)?;

            sqlx::query(
                "UPDATE users
                 SET status = 'active',
                     updated_at = NOW()
                 WHERE id = $1",
            )
            .bind(request.user_id)
            .execute(tx.as_mut())
            .await?;
            tx.commit().await?;

            Ok::<_, BackendRuntimeError>((import_plan.rebuild_character_ids, upload_stage))
        }
        .await;

        match result {
            Ok((rebuild_character_ids, upload_stage)) => Ok(BackendRestoreRuntimeImportOutcome {
                job_id: request.job_id,
                status: "ok".to_string(),
                message: Some("Restore completed successfully".to_string()),
                staged_upload_files: upload_stage.staged_files,
                replaced_existing_uploads: upload_stage.replaced_existing_uploads,
                rebuild_character_ids,
                warnings: vec![],
                error: None,
            }),
            Err(err) => {
                let message = restore_runtime_error_text(&err);
                Ok(BackendRestoreRuntimeImportOutcome {
                    job_id: request.job_id,
                    status: "error".to_string(),
                    message: None,
                    staged_upload_files: vec![],
                    replaced_existing_uploads: false,
                    rebuild_character_ids: vec![],
                    warnings: vec![],
                    error: Some(message),
                })
            }
        }
    }

    async fn mark_restore_runtime_completed(
        &self,
        job_id: Uuid,
        result: &BackendRestoreExecuteResponse,
    ) -> Result<(), BackendRuntimeError> {
        let result_json = serde_json::to_value(result)?;
        let job_row = sqlx::query(
            "SELECT 1
             FROM async_jobs
             WHERE id = $1
               AND job_type = 'restore'",
        )
        .bind(job_id)
        .fetch_optional(&self.pool)
        .await?;
        if job_row.is_none() {
            return Err(BackendRuntimeError::NotFound(
                "Restore job not found".to_string(),
            ));
        }
        let job_closeout = plan_restore_job_closeout(result_json);

        if job_closeout.job_status == "completed" {
            sqlx::query(
                "UPDATE async_jobs
                 SET status = 'completed',
                     result = $2::jsonb,
                     error_message = NULL,
                     updated_at = NOW()
                 WHERE id = $1",
            )
            .bind(job_id)
            .bind(job_closeout.job_result.unwrap_or(Value::Null))
            .execute(&self.pool)
            .await?;
            return Ok(());
        }

        sqlx::query(
            "UPDATE async_jobs
             SET status = 'failed',
                 result = NULL,
                 error_message = $2,
                 updated_at = NOW()
             WHERE id = $1",
        )
        .bind(job_id)
        .bind(job_closeout.error_message.unwrap_or_default())
        .execute(&self.pool)
        .await?;
        Ok(())
    }

    async fn mark_restore_runtime_failed(
        &self,
        job_id: Uuid,
        error_message: &str,
    ) -> Result<(), BackendRuntimeError> {
        sqlx::query(
            "UPDATE async_jobs
             SET status = 'failed',
                 error_message = $2,
                 updated_at = NOW()
             WHERE id = $1",
        )
        .bind(job_id)
        .bind(error_message.chars().take(500).collect::<String>())
        .execute(&self.pool)
        .await?;
        Ok(())
    }

    async fn execute_import_upload_archive(
        &self,
        request: &BackendImportExecuteRequest,
        storage_path: &str,
    ) -> Result<BackendRestoreRuntimeImportOutcome, BackendRuntimeError> {
        validate_import_mode(&request.mode)?;
        validate_import_archive_filename(request.user_id, &request.tmp_filename)?;
        let job_id = Uuid::new_v4();
        sqlx::query(
            "INSERT INTO async_jobs
             (id, user_id, job_type, status, payload, result, attempts, max_attempts, error_message)
             VALUES ($1, $2, 'import', 'running', $3::jsonb, NULL, 1, 3, NULL)",
        )
        .bind(job_id)
        .bind(request.user_id)
        .bind(json!({
            "mode": request.mode,
            "filename": request.original_filename,
        }))
        .execute(&self.pool)
        .await?;

        let storage_root = PathBuf::from(storage_path);
        let archive_path = storage_root.join("tmp").join(&request.tmp_filename);
        if !import_upload_archive_in_scope_is_regular_file_no_follow(&storage_root, &archive_path) {
            return Ok(BackendRestoreRuntimeImportOutcome {
                job_id,
                status: "error".to_string(),
                message: None,
                staged_upload_files: vec![],
                replaced_existing_uploads: false,
                rebuild_character_ids: vec![],
                warnings: vec![],
                error: Some("Import archive not found".to_string()),
            });
        }

        self.execute_restore_import_archive_path(
            request.user_id,
            job_id,
            &archive_path,
            &storage_root,
        )
        .await
    }

    async fn mark_import_upload_completed(
        &self,
        job_id: Uuid,
        result: &BackendImportExecuteResponse,
    ) -> Result<(), BackendRuntimeError> {
        let job_row = sqlx::query(
            "SELECT user_id
             FROM async_jobs
             WHERE id = $1
               AND job_type = 'import'",
        )
        .bind(job_id)
        .fetch_optional(&self.pool)
        .await?;
        if job_row.is_none() {
            return Err(BackendRuntimeError::NotFound(
                "Import job not found".to_string(),
            ));
        }

        if result.status == "ok" && result.error.is_none() {
            let mut result_json = json!({
                "status": "ok",
                "message": result.message.clone().unwrap_or_else(|| "Import completed".to_string()),
            });
            if !result.warnings.is_empty() {
                result_json["warnings"] = json!(result.warnings);
            }
            sqlx::query(
                "UPDATE async_jobs
                 SET status = 'completed',
                     result = $2::jsonb,
                     error_message = NULL,
                     updated_at = NOW()
                 WHERE id = $1
                   AND job_type = 'import'",
            )
            .bind(job_id)
            .bind(result_json)
            .execute(&self.pool)
            .await?;
            return Ok(());
        }

        sqlx::query(
            "UPDATE async_jobs
             SET status = 'failed',
                 result = NULL,
                 error_message = $2,
                 updated_at = NOW()
             WHERE id = $1
               AND job_type = 'import'",
        )
        .bind(job_id)
        .bind(
            result
                .error
                .clone()
                .unwrap_or_else(|| "Import failed".to_string())
                .chars()
                .take(500)
                .collect::<String>(),
        )
        .execute(&self.pool)
        .await?;
        Ok(())
    }

    async fn begin_export_runtime(
        &self,
        request: &BackendExportStartRequest,
    ) -> Result<BackendExportStartResponse, BackendRuntimeError> {
        let job_id = Uuid::new_v4();
        sqlx::query(
            "INSERT INTO async_jobs
             (id, user_id, job_type, status, payload, result, attempts, max_attempts, error_message)
             VALUES ($1, $2, 'export', 'pending', NULL, NULL, 0, 3, NULL)",
        )
        .bind(job_id)
        .bind(request.user_id)
        .execute(&self.pool)
        .await?;

        Ok(BackendExportStartResponse {
            job_id: job_id.to_string(),
            status: "pending".to_string(),
            message: EXPORT_START_MESSAGE.to_string(),
        })
    }

    async fn execute_export_runtime(
        &self,
        request: &BackendExportExecuteRequest,
        storage_path: &str,
    ) -> Result<BackendExportExecuteResponse, BackendRuntimeError> {
        let updated = sqlx::query(
            "UPDATE async_jobs
             SET status = 'running',
                 attempts = attempts + 1,
                 updated_at = NOW()
             WHERE id = $1
               AND user_id = $2
               AND job_type = 'export'",
        )
        .bind(request.job_id)
        .bind(request.user_id)
        .execute(&self.pool)
        .await?;
        if updated.rows_affected() != 1 {
            return Err(BackendRuntimeError::NotFound(
                "Export job not found".to_string(),
            ));
        }

        let storage_root = PathBuf::from(storage_path);
        let exports_scope =
            cleanup_artifact_scope(&storage_root, CleanupArtifactClass::Export, request.user_id)
                .map_err(|err| BackendRuntimeError::InvalidInput(err.to_string()))?;
        let exports_dir = exports_scope.directory.clone();
        let archive_path = exports_dir.join(format!("{}.tar.gz", request.job_id));
        let uploads_root = storage_root
            .join("uploads")
            .join(request.user_id.to_string());

        let result = async {
            let archive_data = self
                .load_export_archive_data(request.user_id, uploads_root)
                .await?;
            let size = self
                .write_export_archive(&archive_path, &archive_data)
                .await?;
            let storage_key = format!("exports/{}/{}.tar.gz", request.user_id, request.job_id);
            let filename = archive_path
                .file_name()
                .and_then(|value| value.to_str())
                .ok_or_else(|| {
                    BackendRuntimeError::ArchivePath("invalid export filename".to_string())
                })?;
            let checksum = storage_archive_sha256(&archive_path)?;
            let metadata = json!({"job_id": request.job_id});
            register_artifact(
                &self.pool,
                RegisterArtifact {
                    user_id: request.user_id,
                    kind: "export",
                    storage_key: &storage_key,
                    filename,
                    mime_type: "application/gzip",
                    byte_size: i64::try_from(size).map_err(|_| {
                        BackendRuntimeError::ArchivePath(
                            "export archive size is invalid".to_string(),
                        )
                    })?,
                    checksum: &checksum,
                    metadata: &metadata,
                },
            )
            .await
            .map_err(BackendRuntimeError::Database)?;
            let cleaned = self
                .cleanup_old_exports_for_user(&storage_root, exports_scope.owner_user_id)
                .await?;
            Ok::<(u64, BackendCleanupExecutionSummary), BackendRuntimeError>((size, cleaned))
        }
        .await;

        match result {
            Ok((size, cleanup)) => {
                let filename = archive_path
                    .file_name()
                    .and_then(|v| v.to_str())
                    .ok_or_else(|| {
                        BackendRuntimeError::ArchivePath("invalid export filename".to_string())
                    })?
                    .to_string();
                let result_json = json!({
                    "filename": filename,
                    "size_bytes": size,
                    "cleaned_exports": cleanup.removed_count,
                    "cleanup": cleanup_summary_json(&cleanup)?,
                });
                sqlx::query(
                    "UPDATE async_jobs
                     SET status = 'completed',
                         result = $3::jsonb,
                         error_message = NULL,
                         updated_at = NOW()
                     WHERE id = $1
                       AND user_id = $2",
                )
                .bind(request.job_id)
                .bind(request.user_id)
                .bind(&result_json)
                .execute(&self.pool)
                .await?;
                Ok(BackendExportExecuteResponse {
                    job_id: request.job_id.to_string(),
                    status: "completed".to_string(),
                    filename: result_json["filename"].as_str().map(str::to_string),
                    size_bytes: result_json["size_bytes"].as_u64(),
                    cleaned_exports: result_json["cleaned_exports"].as_u64(),
                    cleanup: Some(cleanup),
                    error: None,
                })
            }
            Err(err) => {
                let message = err.to_string().chars().take(500).collect::<String>();
                self.mark_export_runtime_failed(request.job_id, &message)
                    .await?;
                Ok(BackendExportExecuteResponse {
                    job_id: request.job_id.to_string(),
                    status: "failed".to_string(),
                    filename: None,
                    size_bytes: None,
                    cleaned_exports: None,
                    cleanup: None,
                    error: Some(message),
                })
            }
        }
    }

    async fn mark_export_runtime_failed(
        &self,
        job_id: Uuid,
        error_message: &str,
    ) -> Result<(), BackendRuntimeError> {
        sqlx::query(
            "UPDATE async_jobs
             SET status = 'failed',
                 error_message = $2,
                 updated_at = NOW()
             WHERE id = $1",
        )
        .bind(job_id)
        .bind(error_message.chars().take(500).collect::<String>())
        .execute(&self.pool)
        .await?;
        Ok(())
    }
}

#[async_trait]
pub trait BackendRuntimeQueue: Send + Sync {
    async fn enqueue_export_runtime(
        &self,
        request: &BackendExportExecuteRequest,
    ) -> Result<(), BackendRuntimeError>;

    async fn enqueue_backup_runtime(
        &self,
        request: &BackendBackupExecuteRequest,
    ) -> Result<(), BackendRuntimeError>;

    async fn enqueue_restore_runtime(
        &self,
        request: &BackendRestoreStartRequest,
        job_id: Uuid,
    ) -> Result<(), BackendRuntimeError>;
}

pub struct RedisBackendRuntimeQueue {
    client: redis::Client,
    export_queue_name: String,
    backup_queue_name: String,
    restore_queue_name: String,
}

pub struct RedisBackendRuntimeQueueNames {
    pub export_queue_name: String,
    pub backup_queue_name: String,
    pub restore_queue_name: String,
}

fn validate_redis_list_queue_name(
    queue_name: &str,
    queue_label: &'static str,
) -> Result<(), BackendRuntimeError> {
    if queue_name.trim().is_empty() {
        return Err(BackendRuntimeError::InvalidInput(format!(
            "{queue_label} Redis queue name must not be empty"
        )));
    }
    if queue_name != queue_name.trim() {
        return Err(BackendRuntimeError::InvalidInput(format!(
            "{queue_label} Redis queue name must not include surrounding whitespace"
        )));
    }
    Ok(())
}

impl RedisBackendRuntimeQueue {
    pub fn new(
        redis_url: &str,
        queue_names: RedisBackendRuntimeQueueNames,
    ) -> Result<Self, BackendRuntimeError> {
        let client = redis::Client::open(redis_url)?;
        validate_redis_list_queue_name(&queue_names.export_queue_name, "export")?;
        validate_redis_list_queue_name(&queue_names.backup_queue_name, "backup")?;
        validate_redis_list_queue_name(&queue_names.restore_queue_name, "restore")?;
        Ok(Self {
            client,
            export_queue_name: queue_names.export_queue_name,
            backup_queue_name: queue_names.backup_queue_name,
            restore_queue_name: queue_names.restore_queue_name,
        })
    }
}

#[async_trait]
impl BackendRuntimeQueue for RedisBackendRuntimeQueue {
    async fn enqueue_export_runtime(
        &self,
        request: &BackendExportExecuteRequest,
    ) -> Result<(), BackendRuntimeError> {
        let payload = build_export_execute_payload(request);
        let encoded = serde_json::to_string(&payload)?;
        let mut conn = self.client.get_multiplexed_async_connection().await?;
        let _: i64 = conn.lpush(&self.export_queue_name, encoded).await?;
        Ok(())
    }

    async fn enqueue_backup_runtime(
        &self,
        request: &BackendBackupExecuteRequest,
    ) -> Result<(), BackendRuntimeError> {
        let payload = build_backup_execute_payload(request);
        let encoded = serde_json::to_string(&payload)?;
        let mut conn = self.client.get_multiplexed_async_connection().await?;
        let _: i64 = conn.lpush(&self.backup_queue_name, encoded).await?;
        Ok(())
    }

    async fn enqueue_restore_runtime(
        &self,
        request: &BackendRestoreStartRequest,
        job_id: Uuid,
    ) -> Result<(), BackendRuntimeError> {
        let payload = build_restore_execute_payload(&BackendRestoreExecuteRequest {
            user_id: request.user_id,
            job_id,
            filename: request.filename.clone(),
        });
        let encoded = serde_json::to_string(&payload)?;
        let mut conn = self.client.get_multiplexed_async_connection().await?;
        let _: i64 = conn.lpush(&self.restore_queue_name, encoded).await?;
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
struct QueuedTaskEnvelope<T> {
    task_id: String,
    task_name: String,
    kwargs: T,
    #[serde(default)]
    attempts: u32,
    #[serde(default = "default_artifact_worker_max_attempts")]
    max_attempts: u32,
    #[serde(default)]
    last_error: Option<String>,
}

fn default_artifact_worker_max_attempts() -> u32 {
    ARTIFACT_WORKER_MAX_ATTEMPTS
}

fn artifact_worker_processing_deadline_epoch_ms(now_epoch_ms: i64) -> i64 {
    now_epoch_ms.saturating_add(ARTIFACT_WORKER_VISIBILITY_TIMEOUT_MS)
}

fn error_log_cleanup_processing_deadline_epoch_ms(now_epoch_ms: i64) -> i64 {
    now_epoch_ms.saturating_add(ERROR_LOG_CLEANUP_VISIBILITY_TIMEOUT_MS)
}

#[derive(Debug, Clone, PartialEq)]
enum ArtifactWorkerFailureDisposition<T> {
    Retry(QueuedTaskEnvelope<T>),
    DeadLetter(QueuedTaskEnvelope<T>),
}

#[derive(Debug, Clone, PartialEq)]
struct ArtifactWorkerLease<T> {
    envelope: QueuedTaskEnvelope<T>,
    serialized_processing_payload: String,
}

#[derive(Debug, Clone, PartialEq)]
struct InvalidArtifactWorkerLease {
    serialized_processing_payload: String,
    error: String,
}

#[derive(Debug, Clone, PartialEq)]
enum ArtifactWorkerDequeue<T> {
    Lease(ArtifactWorkerLease<T>),
    Invalid(InvalidArtifactWorkerLease),
}

#[derive(Debug, Clone, PartialEq)]
struct ErrorLogCleanupWorkerLease {
    envelope: ErrorLogCleanupTaskEnvelope,
    serialized_processing_payload: String,
}

#[derive(Debug, Clone, PartialEq)]
struct InvalidErrorLogCleanupWorkerLease {
    serialized_processing_payload: String,
    error: String,
}

#[derive(Debug, Clone, PartialEq)]
enum ErrorLogCleanupWorkerDequeue {
    Lease(ErrorLogCleanupWorkerLease),
    Invalid(InvalidErrorLogCleanupWorkerLease),
}

#[derive(Debug, Clone, PartialEq, Eq)]
struct ErrorLogCleanupWorkerFailureRecord {
    disposition: &'static str,
    failure: ErrorLogCleanupFailureDisposition,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
struct InvalidArtifactWorkerDeadLetter {
    task_name: Option<String>,
    raw_payload: String,
    error: String,
    failed_at: DateTime<Utc>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
struct InvalidErrorLogCleanupWorkerDeadLetter {
    task_name: Option<String>,
    raw_payload: String,
    error: String,
    failed_at: DateTime<Utc>,
}

fn materialize_artifact_worker_failure_disposition<T>(
    mut envelope: QueuedTaskEnvelope<T>,
    error: impl Into<String>,
) -> Result<ArtifactWorkerFailureDisposition<T>, BackendRuntimeError> {
    if envelope.max_attempts == 0 || envelope.attempts > envelope.max_attempts {
        return Err(BackendRuntimeError::InvalidInput(
            "artifact worker attempt budget is invalid".to_string(),
        ));
    }
    envelope.attempts = envelope.attempts.saturating_add(1);
    if envelope.attempts > envelope.max_attempts {
        return Err(BackendRuntimeError::InvalidInput(
            "artifact worker attempts exceed max attempts".to_string(),
        ));
    }
    envelope.last_error = Some(error.into().chars().take(500).collect());

    if envelope.attempts >= envelope.max_attempts {
        Ok(ArtifactWorkerFailureDisposition::DeadLetter(envelope))
    } else {
        Ok(ArtifactWorkerFailureDisposition::Retry(envelope))
    }
}

struct RedisExportWorkerQueue {
    client: redis::Client,
    queue_name: String,
    processing_queue_name: String,
    processing_deadline_set_name: String,
    dead_letter_queue_name: String,
}

struct RedisBackupWorkerQueue {
    client: redis::Client,
    queue_name: String,
    processing_queue_name: String,
    processing_deadline_set_name: String,
    dead_letter_queue_name: String,
}

struct RedisRestoreWorkerQueue {
    client: redis::Client,
    queue_name: String,
    processing_queue_name: String,
    processing_deadline_set_name: String,
    dead_letter_queue_name: String,
}

struct RedisErrorLogCleanupWorkerQueue {
    client: redis::Client,
    queue_name: String,
    processing_queue_name: String,
    processing_deadline_set_name: String,
    dead_letter_queue_name: String,
}

async fn dequeue_artifact_worker_lease<T>(
    client: &redis::Client,
    queue_name: &str,
    processing_queue_name: &str,
    processing_deadline_set_name: &str,
    expected_task_name: &str,
    label: &str,
) -> Result<ArtifactWorkerDequeue<T>, BackendRuntimeError>
where
    T: for<'de> Deserialize<'de>,
{
    let mut conn = client.get_multiplexed_async_connection().await?;
    let payload: String = redis::cmd("BRPOPLPUSH")
        .arg(queue_name)
        .arg(processing_queue_name)
        .arg(0)
        .query_async(&mut conn)
        .await?;
    let deadline_epoch_ms =
        artifact_worker_processing_deadline_epoch_ms(Utc::now().timestamp_millis());
    let _: i64 = conn
        .zadd(processing_deadline_set_name, &payload, deadline_epoch_ms)
        .await?;
    let envelope: QueuedTaskEnvelope<T> = match serde_json::from_str(&payload) {
        Ok(envelope) => envelope,
        Err(error) => {
            return Ok(ArtifactWorkerDequeue::Invalid(InvalidArtifactWorkerLease {
                serialized_processing_payload: payload,
                error: format!("{label} payload failed to parse after processing claim: {error}"),
            }));
        }
    };
    if envelope.task_name != expected_task_name {
        return Ok(ArtifactWorkerDequeue::Invalid(InvalidArtifactWorkerLease {
            serialized_processing_payload: payload,
            error: format!("unexpected {label} task name: {}", envelope.task_name),
        }));
    }
    Ok(ArtifactWorkerDequeue::Lease(ArtifactWorkerLease {
        envelope,
        serialized_processing_payload: payload,
    }))
}

async fn ack_artifact_worker_lease<T>(
    client: &redis::Client,
    processing_queue_name: &str,
    processing_deadline_set_name: &str,
    lease: ArtifactWorkerLease<T>,
) -> Result<(), BackendRuntimeError> {
    let mut conn = client.get_multiplexed_async_connection().await?;
    let removed: i64 = redis::Script::new(REMOVE_PROCESSING_ARTIFACT_SCRIPT)
        .key(processing_queue_name)
        .key(processing_deadline_set_name)
        .arg(lease.serialized_processing_payload)
        .invoke_async(&mut conn)
        .await?;
    if removed == 0 {
        return Err(BackendRuntimeError::InvalidInput(
            "artifact worker processing payload was not found for ack".to_string(),
        ));
    }
    Ok(())
}

async fn requeue_one_expired_artifact_worker_processing_payload(
    client: &redis::Client,
    queue_name: &str,
    processing_queue_name: &str,
    processing_deadline_set_name: &str,
) -> Result<Option<String>, BackendRuntimeError> {
    let now_epoch_ms = Utc::now().timestamp_millis();
    let mut conn = client.get_multiplexed_async_connection().await?;
    let requeued: Option<String> = redis::Script::new(REQUEUE_EXPIRED_PROCESSING_ARTIFACT_SCRIPT)
        .key(processing_queue_name)
        .key(queue_name)
        .key(processing_deadline_set_name)
        .arg(now_epoch_ms)
        .invoke_async(&mut conn)
        .await?;
    Ok(requeued)
}

async fn handle_artifact_worker_failure<T>(
    client: &redis::Client,
    queue_name: &str,
    processing_queue_name: &str,
    processing_deadline_set_name: &str,
    dead_letter_queue_name: &str,
    lease: ArtifactWorkerLease<T>,
    error: &BackendRuntimeError,
) -> Result<(), BackendRuntimeError>
where
    T: Serialize,
{
    let disposition =
        materialize_artifact_worker_failure_disposition(lease.envelope, error.to_string())?;
    let (target_queue_name, target_payload) = match disposition {
        ArtifactWorkerFailureDisposition::Retry(envelope) => {
            (queue_name, serde_json::to_string(&envelope)?)
        }
        ArtifactWorkerFailureDisposition::DeadLetter(envelope) => {
            (dead_letter_queue_name, serde_json::to_string(&envelope)?)
        }
    };
    let mut conn = client.get_multiplexed_async_connection().await?;
    let removed: i64 = redis::Script::new(REMOVE_AND_PUSH_PROCESSING_ARTIFACT_SCRIPT)
        .key(processing_queue_name)
        .key(target_queue_name)
        .key(processing_deadline_set_name)
        .arg(lease.serialized_processing_payload)
        .arg(target_payload)
        .invoke_async(&mut conn)
        .await?;
    if removed == 0 {
        return Err(BackendRuntimeError::InvalidInput(
            "artifact worker processing payload was not found for retry/dead-letter".to_string(),
        ));
    }
    Ok(())
}

fn artifact_worker_queue_names(queue_name: impl Into<String>) -> RedisReliableQueueNames {
    let ready_queue_name = queue_name.into();
    RedisReliableQueueNames {
        processing_queue_name: format!("{ready_queue_name}{ARTIFACT_WORKER_PROCESSING_SUFFIX}"),
        processing_deadline_set_name: format!(
            "{ready_queue_name}{ARTIFACT_WORKER_PROCESSING_DEADLINE_SUFFIX}"
        ),
        dead_letter_queue_name: format!("{ready_queue_name}{ARTIFACT_WORKER_DEAD_LETTER_SUFFIX}"),
        ready_queue_name,
    }
}

fn validate_artifact_worker_queue_names(
    queue_names: &RedisReliableQueueNames,
    worker_lane: &'static str,
) -> Result<(), BackendRuntimeError> {
    validate_redis_reliable_queue_names(queue_names).map_err(|error| {
        BackendRuntimeError::InvalidInput(format!(
            "{worker_lane} artifact worker queue names invalid: {error}"
        ))
    })
}

fn invalid_artifact_worker_dead_letter_payload(
    lease: &InvalidArtifactWorkerLease,
) -> Result<String, BackendRuntimeError> {
    let task_name = serde_json::from_str::<Value>(&lease.serialized_processing_payload)
        .ok()
        .and_then(|payload| {
            payload
                .get("task_name")
                .and_then(Value::as_str)
                .map(str::to_string)
        });
    serde_json::to_string(&InvalidArtifactWorkerDeadLetter {
        task_name,
        raw_payload: lease.serialized_processing_payload.clone(),
        error: lease.error.chars().take(500).collect(),
        failed_at: Utc::now(),
    })
    .map_err(BackendRuntimeError::Serialization)
}

fn invalid_error_log_cleanup_worker_dead_letter_payload(
    lease: &InvalidErrorLogCleanupWorkerLease,
) -> Result<String, BackendRuntimeError> {
    let task_name = serde_json::from_str::<Value>(&lease.serialized_processing_payload)
        .ok()
        .and_then(|payload| {
            payload
                .get("task_name")
                .and_then(Value::as_str)
                .map(str::to_string)
        });
    serde_json::to_string(&InvalidErrorLogCleanupWorkerDeadLetter {
        task_name,
        raw_payload: lease.serialized_processing_payload.clone(),
        error: lease.error.chars().take(500).collect(),
        failed_at: Utc::now(),
    })
    .map_err(BackendRuntimeError::Serialization)
}

async fn dead_letter_invalid_artifact_worker_payload(
    client: &redis::Client,
    processing_queue_name: &str,
    processing_deadline_set_name: &str,
    dead_letter_queue_name: &str,
    lease: InvalidArtifactWorkerLease,
) -> Result<(), BackendRuntimeError> {
    let target_payload = invalid_artifact_worker_dead_letter_payload(&lease)?;
    let mut conn = client.get_multiplexed_async_connection().await?;
    let removed: i64 = redis::Script::new(REMOVE_AND_PUSH_PROCESSING_ARTIFACT_SCRIPT)
        .key(processing_queue_name)
        .key(dead_letter_queue_name)
        .key(processing_deadline_set_name)
        .arg(lease.serialized_processing_payload)
        .arg(target_payload)
        .invoke_async(&mut conn)
        .await?;
    if removed == 0 {
        return Err(BackendRuntimeError::InvalidInput(
            "artifact worker invalid processing payload was not found for dead-letter".to_string(),
        ));
    }
    Ok(())
}

impl RedisErrorLogCleanupWorkerQueue {
    fn new(
        redis_url: &str,
        queue_name: impl Into<String>,
        dead_letter_queue_name: impl Into<String>,
    ) -> Result<Self, BackendRuntimeError> {
        let client = redis::Client::open(redis_url)?;
        let queue_name = queue_name.into();
        let dead_letter_queue_name = dead_letter_queue_name.into();
        let queue_names =
            error_log_cleanup_worker_queue_names(&queue_name, &dead_letter_queue_name);
        validate_redis_reliable_queue_names(&queue_names).map_err(|error| {
            BackendRuntimeError::InvalidInput(format!(
                "maintenance error-log cleanup worker queue names invalid: {error}"
            ))
        })?;
        Ok(Self {
            client,
            queue_name: queue_names.ready_queue_name,
            processing_queue_name: queue_names.processing_queue_name,
            processing_deadline_set_name: queue_names.processing_deadline_set_name,
            dead_letter_queue_name: queue_names.dead_letter_queue_name,
        })
    }

    async fn dequeue_error_log_cleanup(
        &self,
    ) -> Result<ErrorLogCleanupWorkerDequeue, BackendRuntimeError> {
        let mut conn = self.client.get_multiplexed_async_connection().await?;
        let payload: String = redis::cmd("BRPOPLPUSH")
            .arg(&self.queue_name)
            .arg(&self.processing_queue_name)
            .arg(0)
            .query_async(&mut conn)
            .await?;
        let deadline_epoch_ms =
            error_log_cleanup_processing_deadline_epoch_ms(Utc::now().timestamp_millis());
        let _: i64 = conn
            .zadd(
                &self.processing_deadline_set_name,
                &payload,
                deadline_epoch_ms,
            )
            .await?;
        let envelope = match parse_error_log_cleanup_task_envelope_full(&payload) {
            Ok(envelope) => envelope,
            Err(error) => {
                return Ok(ErrorLogCleanupWorkerDequeue::Invalid(
                    InvalidErrorLogCleanupWorkerLease {
                        serialized_processing_payload: payload,
                        error: format!(
                            "error-log cleanup payload failed validation after processing claim: {error:?}"
                        ),
                    },
                ));
            }
        };
        Ok(ErrorLogCleanupWorkerDequeue::Lease(
            ErrorLogCleanupWorkerLease {
                envelope,
                serialized_processing_payload: payload,
            },
        ))
    }

    async fn requeue_one_expired_error_log_cleanup_processing_payload(
        &self,
    ) -> Result<Option<String>, BackendRuntimeError> {
        requeue_one_expired_artifact_worker_processing_payload(
            &self.client,
            &self.queue_name,
            &self.processing_queue_name,
            &self.processing_deadline_set_name,
        )
        .await
    }

    async fn dead_letter_invalid_error_log_cleanup(
        &self,
        lease: InvalidErrorLogCleanupWorkerLease,
    ) -> Result<(), BackendRuntimeError> {
        let target_payload = invalid_error_log_cleanup_worker_dead_letter_payload(&lease)?;
        let mut conn = self.client.get_multiplexed_async_connection().await?;
        let removed: i64 = redis::Script::new(REMOVE_AND_PUSH_PROCESSING_ARTIFACT_SCRIPT)
            .key(&self.processing_queue_name)
            .key(&self.dead_letter_queue_name)
            .key(&self.processing_deadline_set_name)
            .arg(lease.serialized_processing_payload)
            .arg(target_payload)
            .invoke_async(&mut conn)
            .await?;
        if removed == 0 {
            return Err(BackendRuntimeError::InvalidInput(
                "error-log cleanup invalid processing payload was not found for dead-letter"
                    .to_string(),
            ));
        }
        Ok(())
    }

    async fn ack_error_log_cleanup(
        &self,
        lease: ErrorLogCleanupWorkerLease,
    ) -> Result<(), BackendRuntimeError> {
        let mut conn = self.client.get_multiplexed_async_connection().await?;
        let removed: i64 = redis::Script::new(REMOVE_PROCESSING_ARTIFACT_SCRIPT)
            .key(&self.processing_queue_name)
            .key(&self.processing_deadline_set_name)
            .arg(lease.serialized_processing_payload)
            .invoke_async(&mut conn)
            .await?;
        if removed == 0 {
            return Err(BackendRuntimeError::InvalidInput(
                "error-log cleanup processing payload was not found for ack".to_string(),
            ));
        }
        Ok(())
    }

    async fn record_error_log_cleanup_failure(
        &self,
        lease: ErrorLogCleanupWorkerLease,
        error: &BackendRuntimeError,
    ) -> Result<ErrorLogCleanupWorkerFailureRecord, BackendRuntimeError> {
        let failure =
            materialize_error_log_cleanup_failure_disposition(lease.envelope, error.to_string())
                .map_err(map_error_log_cleanup_plan_error)?;
        let (disposition, target_queue_name, target_payload) = match &failure {
            ErrorLogCleanupFailureDisposition::Retry(envelope) => {
                ("retry", &self.queue_name, serde_json::to_string(envelope)?)
            }
            ErrorLogCleanupFailureDisposition::DeadLetter(envelope) => (
                "dead_letter",
                &self.dead_letter_queue_name,
                serde_json::to_string(envelope)?,
            ),
        };
        let mut conn = self.client.get_multiplexed_async_connection().await?;
        let removed: i64 = redis::Script::new(REMOVE_AND_PUSH_PROCESSING_ARTIFACT_SCRIPT)
            .key(&self.processing_queue_name)
            .key(target_queue_name)
            .key(&self.processing_deadline_set_name)
            .arg(lease.serialized_processing_payload)
            .arg(target_payload)
            .invoke_async(&mut conn)
            .await?;
        if removed == 0 {
            return Err(BackendRuntimeError::InvalidInput(
                "error-log cleanup processing payload was not found for retry/dead-letter"
                    .to_string(),
            ));
        }
        Ok(ErrorLogCleanupWorkerFailureRecord {
            disposition,
            failure,
        })
    }

    async fn handle_error_log_cleanup_failure(
        &self,
        lease: ErrorLogCleanupWorkerLease,
        error: &BackendRuntimeError,
    ) -> Result<(), BackendRuntimeError> {
        self.record_error_log_cleanup_failure(lease, error)
            .await
            .map(|_| ())
    }
}

impl RedisExportWorkerQueue {
    fn new(redis_url: &str, queue_name: impl Into<String>) -> Result<Self, BackendRuntimeError> {
        let client = redis::Client::open(redis_url)?;
        let queue_names = artifact_worker_queue_names(queue_name);
        validate_artifact_worker_queue_names(&queue_names, "export")?;
        Ok(Self {
            client,
            queue_name: queue_names.ready_queue_name,
            processing_queue_name: queue_names.processing_queue_name,
            processing_deadline_set_name: queue_names.processing_deadline_set_name,
            dead_letter_queue_name: queue_names.dead_letter_queue_name,
        })
    }

    async fn dequeue_export(
        &self,
    ) -> Result<ArtifactWorkerDequeue<BackendExportExecuteRequest>, BackendRuntimeError> {
        dequeue_artifact_worker_lease(
            &self.client,
            &self.queue_name,
            &self.processing_queue_name,
            &self.processing_deadline_set_name,
            EXPORT_EXECUTE_TASK_NAME,
            "export",
        )
        .await
    }

    async fn requeue_one_expired_export_processing_payload(
        &self,
    ) -> Result<Option<String>, BackendRuntimeError> {
        requeue_one_expired_artifact_worker_processing_payload(
            &self.client,
            &self.queue_name,
            &self.processing_queue_name,
            &self.processing_deadline_set_name,
        )
        .await
    }

    async fn dead_letter_invalid_export(
        &self,
        lease: InvalidArtifactWorkerLease,
    ) -> Result<(), BackendRuntimeError> {
        dead_letter_invalid_artifact_worker_payload(
            &self.client,
            &self.processing_queue_name,
            &self.processing_deadline_set_name,
            &self.dead_letter_queue_name,
            lease,
        )
        .await
    }

    async fn ack_export(
        &self,
        lease: ArtifactWorkerLease<BackendExportExecuteRequest>,
    ) -> Result<(), BackendRuntimeError> {
        ack_artifact_worker_lease(
            &self.client,
            &self.processing_queue_name,
            &self.processing_deadline_set_name,
            lease,
        )
        .await
    }

    async fn handle_export_failure(
        &self,
        lease: ArtifactWorkerLease<BackendExportExecuteRequest>,
        error: &BackendRuntimeError,
    ) -> Result<(), BackendRuntimeError> {
        handle_artifact_worker_failure(
            &self.client,
            &self.queue_name,
            &self.processing_queue_name,
            &self.processing_deadline_set_name,
            &self.dead_letter_queue_name,
            lease,
            error,
        )
        .await
    }
}

impl RedisBackupWorkerQueue {
    fn new(redis_url: &str, queue_name: impl Into<String>) -> Result<Self, BackendRuntimeError> {
        let client = redis::Client::open(redis_url)?;
        let queue_names = artifact_worker_queue_names(queue_name);
        validate_artifact_worker_queue_names(&queue_names, "backup")?;
        Ok(Self {
            client,
            queue_name: queue_names.ready_queue_name,
            processing_queue_name: queue_names.processing_queue_name,
            processing_deadline_set_name: queue_names.processing_deadline_set_name,
            dead_letter_queue_name: queue_names.dead_letter_queue_name,
        })
    }

    async fn dequeue_backup(
        &self,
    ) -> Result<ArtifactWorkerDequeue<BackendBackupExecuteRequest>, BackendRuntimeError> {
        dequeue_artifact_worker_lease(
            &self.client,
            &self.queue_name,
            &self.processing_queue_name,
            &self.processing_deadline_set_name,
            BACKUP_EXECUTE_TASK_NAME,
            "backup",
        )
        .await
    }

    async fn requeue_one_expired_backup_processing_payload(
        &self,
    ) -> Result<Option<String>, BackendRuntimeError> {
        requeue_one_expired_artifact_worker_processing_payload(
            &self.client,
            &self.queue_name,
            &self.processing_queue_name,
            &self.processing_deadline_set_name,
        )
        .await
    }

    async fn dead_letter_invalid_backup(
        &self,
        lease: InvalidArtifactWorkerLease,
    ) -> Result<(), BackendRuntimeError> {
        dead_letter_invalid_artifact_worker_payload(
            &self.client,
            &self.processing_queue_name,
            &self.processing_deadline_set_name,
            &self.dead_letter_queue_name,
            lease,
        )
        .await
    }

    async fn ack_backup(
        &self,
        lease: ArtifactWorkerLease<BackendBackupExecuteRequest>,
    ) -> Result<(), BackendRuntimeError> {
        ack_artifact_worker_lease(
            &self.client,
            &self.processing_queue_name,
            &self.processing_deadline_set_name,
            lease,
        )
        .await
    }

    async fn handle_backup_failure(
        &self,
        lease: ArtifactWorkerLease<BackendBackupExecuteRequest>,
        error: &BackendRuntimeError,
    ) -> Result<(), BackendRuntimeError> {
        handle_artifact_worker_failure(
            &self.client,
            &self.queue_name,
            &self.processing_queue_name,
            &self.processing_deadline_set_name,
            &self.dead_letter_queue_name,
            lease,
            error,
        )
        .await
    }
}

impl RedisRestoreWorkerQueue {
    fn new(redis_url: &str, queue_name: impl Into<String>) -> Result<Self, BackendRuntimeError> {
        let client = redis::Client::open(redis_url)?;
        let queue_names = artifact_worker_queue_names(queue_name);
        validate_artifact_worker_queue_names(&queue_names, "restore")?;
        Ok(Self {
            client,
            queue_name: queue_names.ready_queue_name,
            processing_queue_name: queue_names.processing_queue_name,
            processing_deadline_set_name: queue_names.processing_deadline_set_name,
            dead_letter_queue_name: queue_names.dead_letter_queue_name,
        })
    }

    async fn dequeue_restore(
        &self,
    ) -> Result<ArtifactWorkerDequeue<BackendRestoreExecuteRequest>, BackendRuntimeError> {
        dequeue_artifact_worker_lease(
            &self.client,
            &self.queue_name,
            &self.processing_queue_name,
            &self.processing_deadline_set_name,
            RESTORE_EXECUTE_TASK_NAME,
            "restore",
        )
        .await
    }

    async fn requeue_one_expired_restore_processing_payload(
        &self,
    ) -> Result<Option<String>, BackendRuntimeError> {
        requeue_one_expired_artifact_worker_processing_payload(
            &self.client,
            &self.queue_name,
            &self.processing_queue_name,
            &self.processing_deadline_set_name,
        )
        .await
    }

    async fn dead_letter_invalid_restore(
        &self,
        lease: InvalidArtifactWorkerLease,
    ) -> Result<(), BackendRuntimeError> {
        dead_letter_invalid_artifact_worker_payload(
            &self.client,
            &self.processing_queue_name,
            &self.processing_deadline_set_name,
            &self.dead_letter_queue_name,
            lease,
        )
        .await
    }

    async fn ack_restore(
        &self,
        lease: ArtifactWorkerLease<BackendRestoreExecuteRequest>,
    ) -> Result<(), BackendRuntimeError> {
        ack_artifact_worker_lease(
            &self.client,
            &self.processing_queue_name,
            &self.processing_deadline_set_name,
            lease,
        )
        .await
    }

    async fn handle_restore_failure(
        &self,
        lease: ArtifactWorkerLease<BackendRestoreExecuteRequest>,
        error: &BackendRuntimeError,
    ) -> Result<(), BackendRuntimeError> {
        handle_artifact_worker_failure(
            &self.client,
            &self.queue_name,
            &self.processing_queue_name,
            &self.processing_deadline_set_name,
            &self.dead_letter_queue_name,
            lease,
            error,
        )
        .await
    }
}

pub struct BackendRuntimeService<R, Q> {
    repo: R,
    queue: Q,
    text_gateway: Arc<dyn BackendTextGateway>,
}

#[async_trait]
pub trait BackendRuntimePort: Send + Sync {
    async fn stream_text(
        &self,
        request: &BackendTextGenerateRequest,
    ) -> Result<BackendTextStream, BackendRuntimeError>;

    async fn create_message_start(
        &self,
        request: &BackendMessageStartRequest,
    ) -> Result<BackendMessageStartResponse, BackendRuntimeError>;

    async fn persist_chat_message_content(
        &self,
        request: &BackendMessageContentRequest,
    ) -> Result<BackendMessageContentResponse, BackendRuntimeError>;

    async fn cancel_chat_message(
        &self,
        request: &BackendMessageCancelRequest,
    ) -> Result<BackendMessageCancelResponse, BackendRuntimeError>;

    async fn finalize_chat_message(
        &self,
        request: &BackendChatFinalizeRequest,
    ) -> Result<BackendChatFinalizeResponse, BackendRuntimeError>;

    async fn record_token_usage(
        &self,
        plan: &ChatStreamWritePlan,
    ) -> Result<BackendTokenLedgerEntry, BackendRuntimeError>;

    async fn generate_text(
        &self,
        request: &BackendTextGenerateRequest,
    ) -> Result<BackendTextGenerateResponse, BackendRuntimeError>;

    async fn start_backup_runtime(
        &self,
        request: &BackendBackupStartRequest,
    ) -> Result<BackendBackupStartResponse, BackendRuntimeError>;

    async fn start_export_runtime(
        &self,
        request: &BackendExportStartRequest,
    ) -> Result<BackendExportStartResponse, BackendRuntimeError>;

    async fn start_restore_runtime(
        &self,
        request: &BackendRestoreStartRequest,
    ) -> Result<BackendRestoreStartResponse, BackendRuntimeError>;

    async fn execute_import_upload(
        &self,
        request: &BackendImportExecuteRequest,
        storage_path: &str,
    ) -> Result<BackendImportExecuteResponse, BackendRuntimeError>;

    async fn preview_cleanup_retention(
        &self,
        request: &BackendCleanupRetentionPreviewRequest,
        storage_path: &str,
    ) -> Result<BackendCleanupRetentionPreviewResponse, BackendRuntimeError>;

    async fn execute_cleanup_retention(
        &self,
        request: &BackendCleanupRetentionExecuteRequest,
        storage_path: &str,
    ) -> Result<BackendCleanupRetentionExecuteResponse, BackendRuntimeError>;

    async fn drill_cleanup_quarantine_rollback(
        &self,
        request: &BackendCleanupQuarantineRollbackDrillRequest,
        storage_path: &str,
    ) -> Result<BackendCleanupQuarantineRollbackDrillResponse, BackendRuntimeError>;
}

impl<R, Q> BackendRuntimeService<R, Q>
where
    R: BackendRuntimeRepository,
    Q: BackendRuntimeQueue,
{
    pub fn new(repo: R, queue: Q) -> Self {
        Self::new_with_text_gateway(repo, queue, Arc::new(DisabledRuntimeTextGateway))
    }

    fn new_with_text_gateway(repo: R, queue: Q, text_gateway: Arc<dyn BackendTextGateway>) -> Self {
        Self {
            repo,
            queue,
            text_gateway,
        }
    }

    pub async fn create_message_start(
        &self,
        request: &BackendMessageStartRequest,
    ) -> Result<BackendMessageStartResponse, BackendRuntimeError> {
        let record = self.repo.insert_assistant_message(request).await?;
        Ok(BackendMessageStartResponse {
            message_id: record.id,
            conversation_id: record.conversation_id,
            role: "assistant",
        })
    }

    pub async fn finalize_chat_message(
        &self,
        request: &BackendChatFinalizeRequest,
    ) -> Result<BackendChatFinalizeResponse, BackendRuntimeError> {
        self.repo.finalize_chat_message(request).await?;
        let ledger = self.repo.insert_token_usage_entry(&request.plan).await?;

        Ok(BackendChatFinalizeResponse {
            assistant_message_id: request.assistant_message_id,
            token_usage_event: BackendTokenUsageEvent {
                provider: ledger.provider,
                model: ledger.model,
                prompt_tokens: ledger.prompt_tokens,
                cache_write_prompt_tokens: ledger.cache_write_prompt_tokens,
                cache_read_prompt_tokens: ledger.cache_read_prompt_tokens,
                completion_tokens: ledger.completion_tokens,
                total_tokens: ledger.total_tokens,
                estimated_cost: request.plan.token_usage.estimated_cost,
            },
        })
    }

    pub async fn persist_chat_message_content(
        &self,
        request: &BackendMessageContentRequest,
    ) -> Result<BackendMessageContentResponse, BackendRuntimeError> {
        self.repo.update_chat_message_content(request).await?;
        Ok(BackendMessageContentResponse {
            assistant_message_id: request.assistant_message_id,
        })
    }

    pub async fn cancel_chat_message(
        &self,
        request: &BackendMessageCancelRequest,
    ) -> Result<BackendMessageCancelResponse, BackendRuntimeError> {
        self.repo.cancel_chat_message(request).await
    }

    pub async fn record_token_usage(
        &self,
        plan: &ChatStreamWritePlan,
    ) -> Result<BackendTokenLedgerEntry, BackendRuntimeError> {
        self.repo.insert_token_usage_entry(plan).await
    }

    pub async fn generate_text(
        &self,
        request: &BackendTextGenerateRequest,
    ) -> Result<BackendTextGenerateResponse, BackendRuntimeError> {
        if request.prompt.trim().is_empty() {
            return Err(BackendRuntimeError::InvalidInput(
                "text generation prompt cannot be empty".to_string(),
            ));
        }
        let execution = self.text_gateway.generate_text(request).await?;
        self.repo
            .insert_token_usage_write(&execution.token_usage)
            .await?;
        Ok(execution.response)
    }

    pub async fn start_backup_runtime(
        &self,
        request: &BackendBackupStartRequest,
    ) -> Result<BackendBackupStartResponse, BackendRuntimeError> {
        let response = self.repo.begin_backup_runtime(request).await?;
        let job_id = Uuid::parse_str(&response.job_id).map_err(|_| {
            BackendRuntimeError::InvalidInput("backup runtime returned invalid job id".to_string())
        })?;
        if let Err(err) = self
            .queue
            .enqueue_backup_runtime(&BackendBackupExecuteRequest {
                user_id: request.user_id,
                job_id,
                target_date: response.target_date.clone(),
            })
            .await
        {
            let message = format!("Failed to enqueue: {err}");
            let _ = self.repo.mark_backup_runtime_failed(job_id, &message).await;
            return Err(err);
        }
        Ok(response)
    }

    pub async fn start_export_runtime(
        &self,
        request: &BackendExportStartRequest,
    ) -> Result<BackendExportStartResponse, BackendRuntimeError> {
        let response = self.repo.begin_export_runtime(request).await?;
        let job_id = Uuid::parse_str(&response.job_id).map_err(|_| {
            BackendRuntimeError::InvalidInput("export runtime returned invalid job id".to_string())
        })?;
        if let Err(err) = self
            .queue
            .enqueue_export_runtime(&BackendExportExecuteRequest {
                user_id: request.user_id,
                job_id,
            })
            .await
        {
            let message = format!("Failed to enqueue: {err}");
            let _ = self.repo.mark_export_runtime_failed(job_id, &message).await;
            return Err(err);
        }
        Ok(response)
    }

    pub async fn start_restore_runtime(
        &self,
        request: &BackendRestoreStartRequest,
    ) -> Result<BackendRestoreStartResponse, BackendRuntimeError> {
        validate_restore_archive_filename(&request.filename)?;
        let response = self.repo.begin_restore_runtime(request).await?;
        let job_id = Uuid::parse_str(&response.job_id).map_err(|_| {
            BackendRuntimeError::InvalidInput("restore runtime returned invalid job id".to_string())
        })?;
        if let Err(err) = self.queue.enqueue_restore_runtime(request, job_id).await {
            let message = format!("Failed to enqueue: {err}");
            let _ = self
                .repo
                .mark_restore_runtime_failed(job_id, &message)
                .await;
            return Err(err);
        }
        Ok(response)
    }

    pub async fn execute_import_upload(
        &self,
        request: &BackendImportExecuteRequest,
        storage_path: &str,
    ) -> Result<BackendImportExecuteResponse, BackendRuntimeError> {
        validate_import_mode(&request.mode)?;
        validate_import_archive_filename(request.user_id, &request.tmp_filename)?;

        let outcome = self
            .repo
            .execute_import_upload_archive(request, storage_path)
            .await?;
        let warnings = outcome.warnings;

        let response = BackendImportExecuteResponse {
            job_id: outcome.job_id.to_string(),
            status: outcome.status,
            message: outcome.message,
            warnings,
            error: outcome.error,
        };
        self.repo
            .mark_import_upload_completed(outcome.job_id, &response)
            .await?;
        Ok(response)
    }

    pub async fn execute_restore_runtime(
        &self,
        request: &BackendRestoreExecuteRequest,
        storage_path: &str,
    ) -> Result<BackendRestoreExecuteResponse, BackendRuntimeError> {
        validate_restore_archive_filename(&request.filename)?;

        let outcome = self
            .repo
            .execute_restore_runtime_import(request, storage_path)
            .await?;
        let warnings = outcome.warnings;

        let response = BackendRestoreExecuteResponse {
            user_id: request.user_id.to_string(),
            job_id: outcome.job_id.to_string(),
            filename: request.filename.clone(),
            status: outcome.status,
            message: outcome.message,
            staged_upload_files: outcome.staged_upload_files,
            replaced_existing_uploads: outcome.replaced_existing_uploads,
            warnings,
            error: outcome.error,
            execution_effects_packet: None,
        };
        let execution_effects_packet =
            if response.status == "ok" && !response.staged_upload_files.is_empty() {
                Some(RestoreExecutionEffectsPacket {
                    user_id: response.user_id.clone(),
                    job_id: response.job_id.clone(),
                    filename: response.filename.clone(),
                    status: response.status.clone(),
                    staged_upload_files: response.staged_upload_files.clone(),
                    replaced_existing_uploads: response.replaced_existing_uploads,
                    queued_rebuild_jobs: vec![],
                    warnings: response.warnings.clone(),
                    error: response.error.clone(),
                    closeout_result: RestoreExecutionCloseoutResult {
                        user_id: response.user_id.clone(),
                        job_id: response.job_id.clone(),
                        filename: response.filename.clone(),
                        status: response.status.clone(),
                        staged_upload_files: response.staged_upload_files.clone(),
                        queued_rebuild_jobs: vec![],
                    },
                    closeout_error_message: response.error.clone(),
                })
            } else {
                None
            };
        let mut response = response;
        response.execution_effects_packet = execution_effects_packet;
        self.repo
            .mark_restore_runtime_completed(request.job_id, &response)
            .await?;
        Ok(response)
    }

    pub async fn execute_backup_runtime(
        &self,
        request: &BackendBackupExecuteRequest,
        storage_path: &str,
    ) -> Result<BackendBackupExecuteResponse, BackendRuntimeError> {
        self.repo
            .execute_backup_runtime(request, storage_path)
            .await
    }

    pub async fn execute_export_runtime(
        &self,
        request: &BackendExportExecuteRequest,
        storage_path: &str,
    ) -> Result<BackendExportExecuteResponse, BackendRuntimeError> {
        self.repo
            .execute_export_runtime(request, storage_path)
            .await
    }

    pub fn preview_cleanup_retention(
        &self,
        request: &BackendCleanupRetentionPreviewRequest,
        storage_path: &str,
    ) -> Result<BackendCleanupRetentionPreviewResponse, BackendRuntimeError> {
        let keep = cleanup_retention_keep(request.artifact_class, request.keep)?;
        let scope = cleanup_artifact_scope(
            &PathBuf::from(storage_path),
            request.artifact_class,
            request.user_id,
        )
        .map_err(|err| BackendRuntimeError::InvalidInput(err.to_string()))?;
        let plan = plan_cleanup_candidates_for_scope(&scope, keep)?;
        Ok(preview_cleanup_candidate_plan(plan))
    }

    pub fn execute_cleanup_retention(
        &self,
        request: &BackendCleanupRetentionExecuteRequest,
        storage_path: &str,
    ) -> Result<BackendCleanupRetentionExecuteResponse, BackendRuntimeError> {
        let keep = cleanup_retention_keep(request.artifact_class, request.keep)?;
        let scope = cleanup_artifact_scope(
            &PathBuf::from(storage_path),
            request.artifact_class,
            request.user_id,
        )
        .map_err(|err| BackendRuntimeError::InvalidInput(err.to_string()))?;
        let plan = plan_cleanup_candidates_for_scope(&scope, keep)?;
        let report = execute_cleanup_candidate_plan(plan)?;
        Ok(cleanup_retention_execute_response_from_report(report))
    }

    pub fn drill_cleanup_quarantine_rollback(
        &self,
        request: &BackendCleanupQuarantineRollbackDrillRequest,
        storage_path: &str,
    ) -> Result<BackendCleanupQuarantineRollbackDrillResponse, BackendRuntimeError> {
        let keep = cleanup_retention_keep(request.artifact_class, request.keep)?;
        let scope = cleanup_artifact_scope(
            &PathBuf::from(storage_path),
            request.artifact_class,
            request.user_id,
        )
        .map_err(|err| BackendRuntimeError::InvalidInput(err.to_string()))?;
        let plan = plan_cleanup_candidates_for_scope(&scope, keep)?;
        let quarantine_report = quarantine_cleanup_candidate_plan(plan)?;
        let restore_report = restore_quarantined_cleanup_candidates(&quarantine_report)?;
        Ok(cleanup_quarantine_rollback_drill_response_from_reports(
            quarantine_report,
            restore_report,
        ))
    }
}

fn cleanup_retention_keep(
    artifact_class: CleanupArtifactClass,
    requested_keep: Option<usize>,
) -> Result<usize, BackendRuntimeError> {
    let keep = requested_keep.unwrap_or(match artifact_class {
        CleanupArtifactClass::Backup => DEFAULT_BACKUP_CLEANUP_KEEP,
        CleanupArtifactClass::Export => DEFAULT_EXPORT_CLEANUP_KEEP,
        CleanupArtifactClass::RestoreArtifact => 1,
        CleanupArtifactClass::UploadMediaGeneratedImage => 100,
    });
    if keep > MAX_CLEANUP_RETENTION_KEEP {
        return Err(BackendRuntimeError::InvalidInput(format!(
            "cleanup retention keep must be <= {MAX_CLEANUP_RETENTION_KEEP}"
        )));
    }
    Ok(keep)
}

#[async_trait]
impl<R, Q> BackendRuntimePort for BackendRuntimeService<R, Q>
where
    R: BackendRuntimeRepository,
    Q: BackendRuntimeQueue,
{
    async fn stream_text(
        &self,
        request: &BackendTextGenerateRequest,
    ) -> Result<BackendTextStream, BackendRuntimeError> {
        if request.prompt.trim().is_empty() {
            return Err(BackendRuntimeError::InvalidInput(
                "text generation prompt cannot be empty".to_string(),
            ));
        }
        self.text_gateway.stream_text(request).await
    }

    async fn create_message_start(
        &self,
        request: &BackendMessageStartRequest,
    ) -> Result<BackendMessageStartResponse, BackendRuntimeError> {
        BackendRuntimeService::create_message_start(self, request).await
    }

    async fn finalize_chat_message(
        &self,
        request: &BackendChatFinalizeRequest,
    ) -> Result<BackendChatFinalizeResponse, BackendRuntimeError> {
        BackendRuntimeService::finalize_chat_message(self, request).await
    }

    async fn persist_chat_message_content(
        &self,
        request: &BackendMessageContentRequest,
    ) -> Result<BackendMessageContentResponse, BackendRuntimeError> {
        BackendRuntimeService::persist_chat_message_content(self, request).await
    }

    async fn cancel_chat_message(
        &self,
        request: &BackendMessageCancelRequest,
    ) -> Result<BackendMessageCancelResponse, BackendRuntimeError> {
        BackendRuntimeService::cancel_chat_message(self, request).await
    }

    async fn record_token_usage(
        &self,
        plan: &ChatStreamWritePlan,
    ) -> Result<BackendTokenLedgerEntry, BackendRuntimeError> {
        BackendRuntimeService::record_token_usage(self, plan).await
    }

    async fn generate_text(
        &self,
        request: &BackendTextGenerateRequest,
    ) -> Result<BackendTextGenerateResponse, BackendRuntimeError> {
        BackendRuntimeService::generate_text(self, request).await
    }

    async fn start_backup_runtime(
        &self,
        request: &BackendBackupStartRequest,
    ) -> Result<BackendBackupStartResponse, BackendRuntimeError> {
        BackendRuntimeService::start_backup_runtime(self, request).await
    }

    async fn start_export_runtime(
        &self,
        request: &BackendExportStartRequest,
    ) -> Result<BackendExportStartResponse, BackendRuntimeError> {
        BackendRuntimeService::start_export_runtime(self, request).await
    }

    async fn start_restore_runtime(
        &self,
        request: &BackendRestoreStartRequest,
    ) -> Result<BackendRestoreStartResponse, BackendRuntimeError> {
        BackendRuntimeService::start_restore_runtime(self, request).await
    }

    async fn execute_import_upload(
        &self,
        request: &BackendImportExecuteRequest,
        storage_path: &str,
    ) -> Result<BackendImportExecuteResponse, BackendRuntimeError> {
        BackendRuntimeService::execute_import_upload(self, request, storage_path).await
    }

    async fn preview_cleanup_retention(
        &self,
        request: &BackendCleanupRetentionPreviewRequest,
        storage_path: &str,
    ) -> Result<BackendCleanupRetentionPreviewResponse, BackendRuntimeError> {
        BackendRuntimeService::preview_cleanup_retention(self, request, storage_path)
    }

    async fn execute_cleanup_retention(
        &self,
        request: &BackendCleanupRetentionExecuteRequest,
        storage_path: &str,
    ) -> Result<BackendCleanupRetentionExecuteResponse, BackendRuntimeError> {
        BackendRuntimeService::execute_cleanup_retention(self, request, storage_path)
    }

    async fn drill_cleanup_quarantine_rollback(
        &self,
        request: &BackendCleanupQuarantineRollbackDrillRequest,
        storage_path: &str,
    ) -> Result<BackendCleanupQuarantineRollbackDrillResponse, BackendRuntimeError> {
        BackendRuntimeService::drill_cleanup_quarantine_rollback(self, request, storage_path)
    }
}

impl BackendRuntimeService<SqlxBackendRuntimeRepository, RedisBackendRuntimeQueue> {
    pub async fn execute_backup_runtime_live(
        &self,
        request: &BackendBackupExecuteRequest,
        storage_path: &str,
    ) -> Result<BackendBackupExecuteResponse, BackendRuntimeError> {
        self.execute_backup_runtime(request, storage_path).await
    }

    pub async fn execute_export_runtime_live(
        &self,
        request: &BackendExportExecuteRequest,
        storage_path: &str,
    ) -> Result<BackendExportExecuteResponse, BackendRuntimeError> {
        self.execute_export_runtime(request, storage_path).await
    }

    pub async fn execute_restore_runtime_live(
        &self,
        request: &BackendRestoreExecuteRequest,
        storage_path: &str,
    ) -> Result<BackendRestoreExecuteResponse, BackendRuntimeError> {
        self.execute_restore_runtime(request, storage_path).await
    }
}

fn map_error_log_cleanup_plan_error(err: ErrorLogCleanupPlanError) -> BackendRuntimeError {
    match err {
        ErrorLogCleanupPlanError::RetentionDaysOutOfRange => BackendRuntimeError::InvalidInput(
            "retention_days must be between 1 and 365".to_string(),
        ),
        ErrorLogCleanupPlanError::InvalidRequestedAt => BackendRuntimeError::InvalidInput(
            "requested_at_epoch_seconds must be non-negative".to_string(),
        ),
        ErrorLogCleanupPlanError::UnexpectedTaskName => {
            BackendRuntimeError::InvalidInput("unexpected error-log cleanup task name".to_string())
        }
        ErrorLogCleanupPlanError::InvalidAttemptBudget => BackendRuntimeError::InvalidInput(
            "invalid error-log cleanup attempt budget".to_string(),
        ),
    }
}

pub fn build_error_log_cleanup_execute_payload(
    retention_days: i32,
    requested_at_epoch_seconds: i64,
) -> Result<serde_json::Value, BackendRuntimeError> {
    let envelope =
        build_error_log_cleanup_task_envelope(retention_days, requested_at_epoch_seconds)
            .map_err(map_error_log_cleanup_plan_error)?;
    serde_json::to_value(envelope).map_err(BackendRuntimeError::Serialization)
}

pub async fn execute_error_log_cleanup_runtime(
    pool: &PgPool,
    task: &ErrorLogCleanupExecuteTask,
) -> Result<ErrorLogCleanupResultPlan, BackendRuntimeError> {
    let plan = build_error_log_cleanup_plan(task.retention_days, task.requested_at_epoch_seconds)
        .map_err(map_error_log_cleanup_plan_error)?;
    let cutoff =
        DateTime::<Utc>::from_timestamp(plan.cutoff_epoch_seconds, 0).ok_or_else(|| {
            BackendRuntimeError::InvalidInput(
                "error-log cleanup cutoff is out of range".to_string(),
            )
        })?;
    let deleted = sqlx::query(error_log_cleanup_delete_sql())
        .bind(cutoff)
        .execute(pool)
        .await?
        .rows_affected();
    Ok(materialize_error_log_cleanup_result(deleted))
}

fn worker_max_expired_requeues_from_env_value(
    raw_max_expired_requeues: Option<String>,
    default_max_expired_requeues: usize,
    env_name: &'static str,
    worker_lane: &'static str,
) -> Result<usize, BackendRuntimeError> {
    let Some(raw_max_expired_requeues) = raw_max_expired_requeues else {
        return Ok(default_max_expired_requeues);
    };
    if raw_max_expired_requeues.trim().is_empty() {
        return Ok(default_max_expired_requeues);
    }
    if raw_max_expired_requeues != raw_max_expired_requeues.trim() {
        return Err(BackendRuntimeError::InvalidInput(format!(
            "{env_name} invalid for {worker_lane} max expired requeues: surrounding whitespace is not allowed"
        )));
    }
    raw_max_expired_requeues.parse::<usize>().map_err(|_error| {
        BackendRuntimeError::InvalidInput(format!(
            "{env_name} invalid for {worker_lane} max expired requeues: expected non-negative integer"
        ))
    })
}

fn error_log_cleanup_worker_queue_names(
    queue_name: impl Into<String>,
    dead_letter_queue_name: impl Into<String>,
) -> RedisReliableQueueNames {
    let ready_queue_name = queue_name.into();
    RedisReliableQueueNames {
        processing_queue_name: format!("{ready_queue_name}{ARTIFACT_WORKER_PROCESSING_SUFFIX}"),
        processing_deadline_set_name: format!(
            "{ready_queue_name}{ARTIFACT_WORKER_PROCESSING_DEADLINE_SUFFIX}"
        ),
        ready_queue_name,
        dead_letter_queue_name: dead_letter_queue_name.into(),
    }
}

pub fn build_live_backend_runtime_service(
    config: &BackendRuntimeConfig,
) -> Result<LiveBackendRuntimeService, BackendRuntimeError> {
    let pool = PgPoolOptions::new()
        .max_connections(5)
        .connect_lazy(&config.database_url)?;
    let repo = SqlxBackendRuntimeRepository::new(pool.clone())?;
    let queue = RedisBackendRuntimeQueue::new(
        &config.redis_url,
        RedisBackendRuntimeQueueNames {
            export_queue_name: config.export_queue_name.clone(),
            backup_queue_name: config.backup_queue_name.clone(),
            restore_queue_name: config.restore_queue_name.clone(),
        },
    )?;
    let text_gateway = Arc::new(LiveRuntimeTextGateway::new(
        Arc::new(SqlxTextRuntimeResolver::new(pool)),
        Client::new(),
        config.encryption_key_b64.clone(),
        config.openai_compat_litellm_enabled,
    ));
    Ok(BackendRuntimeService::new_with_text_gateway(
        repo,
        queue,
        text_gateway,
    ))
}

fn env_flag_explicitly_enabled(raw: Option<&str>) -> bool {
    matches!(
        raw.map(str::trim).map(str::to_ascii_lowercase).as_deref(),
        Some("1" | "true" | "yes" | "on")
    )
}

fn backup_cron_scheduler_target_date() -> String {
    std::env::var("RUST_BACKUP_CRON_TARGET_DATE")
        .ok()
        .filter(|value| !value.trim().is_empty())
        .unwrap_or_else(|| Utc::now().date_naive().to_string())
}

fn cron_scheduler_owner_id_from_env_value(
    raw_owner_id: Option<String>,
    default_owner_id: &'static str,
    scheduler_lane: &'static str,
) -> Result<String, BackendRuntimeError> {
    let Some(owner_id) = raw_owner_id else {
        return Ok(default_owner_id.to_string());
    };
    if owner_id.trim().is_empty() {
        return Ok(default_owner_id.to_string());
    }
    if owner_id != owner_id.trim() {
        return Err(BackendRuntimeError::InvalidInput(format!(
            "BLACKBOX_RUST_SCHEDULER_OWNER_ID invalid for {scheduler_lane} scheduler owner id: surrounding whitespace is not allowed"
        )));
    }
    Ok(owner_id)
}

fn backup_cron_scheduler_owner_id() -> Result<String, BackendRuntimeError> {
    cron_scheduler_owner_id_from_env_value(
        std::env::var("BLACKBOX_RUST_SCHEDULER_OWNER_ID").ok(),
        "blackbox-rust-backup-cron-scheduler-once",
        "backup cron",
    )
}

fn cron_scheduler_lease_ttl_ms_from_env_value(
    raw_ttl_ms: Option<String>,
    default_ttl_ms: i64,
    env_name: &'static str,
    scheduler_lane: &'static str,
) -> Result<i64, BackendRuntimeError> {
    let Some(raw_ttl_ms) = raw_ttl_ms else {
        return Ok(default_ttl_ms);
    };
    if raw_ttl_ms.trim().is_empty() {
        return Ok(default_ttl_ms);
    }
    if raw_ttl_ms != raw_ttl_ms.trim() {
        return Err(BackendRuntimeError::InvalidInput(format!(
            "{env_name} invalid for {scheduler_lane} scheduler lease ttl: surrounding whitespace is not allowed"
        )));
    }
    let ttl_ms = raw_ttl_ms.parse::<i64>().map_err(|_error| {
        BackendRuntimeError::InvalidInput(format!(
            "{env_name} invalid for {scheduler_lane} scheduler lease ttl: expected positive integer milliseconds"
        ))
    })?;
    if ttl_ms <= 0 {
        return Err(BackendRuntimeError::InvalidInput(format!(
            "{env_name} invalid for {scheduler_lane} scheduler lease ttl: expected positive integer milliseconds"
        )));
    }
    Ok(ttl_ms)
}

fn backup_cron_scheduler_lease_ttl_ms() -> Result<i64, BackendRuntimeError> {
    cron_scheduler_lease_ttl_ms_from_env_value(
        std::env::var("RUST_BACKUP_CRON_LEASE_TTL_MS").ok(),
        15 * 60 * 1000,
        "RUST_BACKUP_CRON_LEASE_TTL_MS",
        "backup cron",
    )
}

fn cron_scheduler_positive_u64_from_env_value(
    raw_value: Option<String>,
    default_value: u64,
    env_name: &'static str,
    scheduler_lane: &'static str,
    field_name: &'static str,
) -> Result<u64, BackendRuntimeError> {
    let Some(raw_value) = raw_value else {
        return Ok(default_value);
    };
    if raw_value.trim().is_empty() {
        return Ok(default_value);
    }
    if raw_value != raw_value.trim() {
        return Err(BackendRuntimeError::InvalidInput(format!(
            "{env_name} invalid for {scheduler_lane} scheduler {field_name}: surrounding whitespace is not allowed"
        )));
    }
    let parsed = raw_value.parse::<u64>().map_err(|_error| {
        BackendRuntimeError::InvalidInput(format!(
            "{env_name} invalid for {scheduler_lane} scheduler {field_name}: expected positive integer milliseconds"
        ))
    })?;
    if parsed == 0 {
        return Err(BackendRuntimeError::InvalidInput(format!(
            "{env_name} invalid for {scheduler_lane} scheduler {field_name}: expected positive integer milliseconds"
        )));
    }
    Ok(parsed)
}

fn cron_scheduler_optional_usize_from_env_value(
    raw_value: Option<String>,
    env_name: &'static str,
    scheduler_lane: &'static str,
    field_name: &'static str,
) -> Result<Option<usize>, BackendRuntimeError> {
    let Some(raw_value) = raw_value else {
        return Ok(None);
    };
    if raw_value.trim().is_empty() {
        return Ok(None);
    }
    if raw_value != raw_value.trim() {
        return Err(BackendRuntimeError::InvalidInput(format!(
            "{env_name} invalid for {scheduler_lane} scheduler {field_name}: surrounding whitespace is not allowed"
        )));
    }
    let parsed = raw_value.parse::<usize>().map_err(|_error| {
        BackendRuntimeError::InvalidInput(format!(
            "{env_name} invalid for {scheduler_lane} scheduler {field_name}: expected positive integer"
        ))
    })?;
    if parsed == 0 {
        return Err(BackendRuntimeError::InvalidInput(format!(
            "{env_name} invalid for {scheduler_lane} scheduler {field_name}: expected positive integer"
        )));
    }
    Ok(Some(parsed))
}

pub fn build_backup_cron_scheduler_runtime_plan_from_env()
-> Result<BackupCronSchedulerRuntimePlan, BackendRuntimeError> {
    Ok(BackupCronSchedulerRuntimePlan {
        enabled: true,
        interval_ms: cron_scheduler_positive_u64_from_env_value(
            std::env::var("RUST_BACKUP_CRON_SCHEDULER_INTERVAL_MS").ok(),
            60_000,
            "RUST_BACKUP_CRON_SCHEDULER_INTERVAL_MS",
            "backup cron",
            "interval",
        )?,
        max_iterations: cron_scheduler_optional_usize_from_env_value(
            std::env::var("RUST_BACKUP_CRON_SCHEDULER_MAX_ITERATIONS").ok(),
            "RUST_BACKUP_CRON_SCHEDULER_MAX_ITERATIONS",
            "backup cron",
            "max iterations",
        )?,
        stop_line: BACKUP_CRON_SCHEDULER_RUNTIME_STOP_LINE,
    })
}

async fn load_active_backup_cron_user_ids(pool: &PgPool) -> Result<Vec<Uuid>, BackendRuntimeError> {
    let rows = sqlx::query("SELECT id FROM users WHERE status = 'active' ORDER BY id")
        .fetch_all(pool)
        .await?;
    rows.into_iter()
        .map(|row| {
            row.try_get::<Uuid, _>("id")
                .map_err(BackendRuntimeError::Database)
        })
        .collect()
}

async fn dispatch_backup_cron_candidate_starts(
    service: &LiveBackendRuntimeService,
    dispatch_plan: &BackupCronLeaseGatedDispatchPlan,
) -> Vec<BackupCronSchedulerDispatchResult> {
    let mut results = Vec::with_capacity(dispatch_plan.starts.len());
    for start in &dispatch_plan.starts {
        match service.start_backup_runtime(&start.request).await {
            Ok(response) => results.push(BackupCronSchedulerDispatchResult {
                user_id: start.user_id,
                status: response.status,
                job_id: Some(response.job_id),
                error: None,
            }),
            Err(error) => results.push(BackupCronSchedulerDispatchResult {
                user_id: start.user_id,
                status: "error".to_string(),
                job_id: None,
                error: Some(error.to_string()),
            }),
        }
    }
    results
}

pub async fn run_backup_cron_scheduler_once(
    config: &BackendRuntimeConfig,
) -> Result<BackupCronSchedulerOnceSummary, BackendRuntimeError> {
    let target_date = backup_cron_scheduler_target_date();
    let schedule_key = backup_cron_schedule_key(&target_date);
    let scheduler_owner_id = backup_cron_scheduler_owner_id()?;
    let pool = PgPoolOptions::new()
        .max_connections(2)
        .connect_lazy(&config.database_url)?;
    let active_user_ids = load_active_backup_cron_user_ids(&pool).await?;
    let run_at_epoch_ms = Utc::now().timestamp_millis();
    let schedule_plan = build_backup_cron_schedule_plan(
        active_user_ids,
        target_date.clone(),
        scheduler_owner_id.clone(),
        run_at_epoch_ms,
        backup_cron_scheduler_lease_ttl_ms()?,
    )
    .map_err(|error| {
        BackendRuntimeError::InvalidInput(format!("backup cron schedule plan failed: {error:?}"))
    })?;

    let lease_store = RedisSchedulerLeaseStore::new(&config.redis_url).map_err(|error| {
        BackendRuntimeError::InvalidInput(format!(
            "backup cron scheduler lock store failed: {error}"
        ))
    })?;
    let lease_decision = lease_store
        .acquire_or_suppress_duplicate(schedule_plan.lease_request.clone(), run_at_epoch_ms)
        .await
        .map_err(|error| {
            BackendRuntimeError::InvalidInput(format!(
                "backup cron scheduler lock acquire failed: {error}"
            ))
        })?;
    let dispatch_plan = build_backup_cron_lease_gated_dispatch_plan(&schedule_plan, lease_decision)
        .map_err(|error| {
            BackendRuntimeError::InvalidInput(format!(
                "backup cron lease-gated dispatch plan failed: {error:?}"
            ))
        })?;
    if !dispatch_plan.dispatch_allowed {
        return Ok(BackupCronSchedulerOnceSummary {
            status: "duplicate_suppressed".to_string(),
            reason: Some("scheduler_lease_not_acquired".to_string()),
            target_date,
            schedule_key,
            scheduler_owner_id,
            active_user_count: schedule_plan.starts.len(),
            dispatch_allowed: false,
            dispatched: 0,
            failed: 0,
            lease_decision: Some(dispatch_plan.lease_decision),
            dispatch_results: vec![],
            stop_line: BACKUP_CRON_SCHEDULER_ONCE_STOP_LINE,
        });
    }

    let service = build_live_backend_runtime_service(config)?;
    let dispatch_results = dispatch_backup_cron_candidate_starts(&service, &dispatch_plan).await;
    let failed = dispatch_results
        .iter()
        .filter(|result| result.status == "error")
        .count();
    Ok(BackupCronSchedulerOnceSummary {
        status: if failed == 0 { "ok" } else { "partial_error" }.to_string(),
        reason: None,
        target_date,
        schedule_key,
        scheduler_owner_id,
        active_user_count: schedule_plan.starts.len(),
        dispatch_allowed: true,
        dispatched: dispatch_results.len().saturating_sub(failed),
        failed,
        lease_decision: Some(dispatch_plan.lease_decision),
        dispatch_results,
        stop_line: BACKUP_CRON_SCHEDULER_ONCE_STOP_LINE,
    })
}

fn build_backup_cron_scheduler_runtime_summary(
    plan: BackupCronSchedulerRuntimePlan,
    iteration_summaries: Vec<BackupCronSchedulerOnceSummary>,
) -> BackupCronSchedulerRuntimeSummary {
    let dispatched: usize = iteration_summaries
        .iter()
        .map(|summary| summary.dispatched)
        .sum();
    let failed: usize = iteration_summaries
        .iter()
        .map(|summary| summary.failed)
        .sum();
    let iterations_completed = iteration_summaries.len();
    let saw_partial_error = iteration_summaries
        .iter()
        .any(|summary| summary.status == "partial_error");
    let saw_skipped = iteration_summaries
        .iter()
        .any(|summary| summary.status == "skipped");
    let saw_duplicate_suppressed = iteration_summaries
        .iter()
        .all(|summary| summary.status == "duplicate_suppressed");
    let status = if saw_partial_error || failed > 0 {
        "partial_error"
    } else if dispatched > 0 {
        "ran"
    } else if saw_skipped {
        "partial_skipped"
    } else if iterations_completed > 0 && saw_duplicate_suppressed {
        "duplicate_suppressed"
    } else if iterations_completed > 0 {
        "idle"
    } else {
        "skipped"
    };
    let reason = match status {
        "partial_error" => Some("one_or_more_backup_cron_iterations_failed".to_string()),
        "partial_skipped" => Some("one_or_more_backup_cron_iterations_skipped".to_string()),
        "duplicate_suppressed" => Some("scheduler_lease_not_acquired".to_string()),
        "skipped" => Some("no_iterations_executed".to_string()),
        _ => None,
    };

    BackupCronSchedulerRuntimeSummary {
        status: status.to_string(),
        reason,
        scheduler_enabled: plan.enabled,
        interval_ms: plan.interval_ms,
        max_iterations: plan.max_iterations,
        iterations_completed,
        dispatched,
        failed,
        iteration_summaries,
        stop_line: BACKUP_CRON_SCHEDULER_RUNTIME_STOP_LINE,
    }
}

pub async fn run_backup_cron_scheduler(
    config: &BackendRuntimeConfig,
) -> Result<BackupCronSchedulerRuntimeSummary, BackendRuntimeError> {
    let plan = build_backup_cron_scheduler_runtime_plan_from_env()?;
    let mut iteration_summaries = Vec::new();
    loop {
        let iteration = run_backup_cron_scheduler_once(config).await?;
        iteration_summaries.push(iteration);
        if plan
            .max_iterations
            .is_some_and(|max_iterations| iteration_summaries.len() >= max_iterations)
        {
            break;
        }
        tokio::time::sleep(Duration::from_millis(plan.interval_ms)).await;
    }

    Ok(build_backup_cron_scheduler_runtime_summary(
        plan,
        iteration_summaries,
    ))
}

fn moments_diary_cron_scheduler_target_minute() -> String {
    std::env::var("RUST_MOMENTS_DIARY_CRON_TARGET_MINUTE")
        .ok()
        .filter(|value| !value.trim().is_empty())
        .unwrap_or_else(|| Utc::now().format("%Y-%m-%dT%H:%MZ").to_string())
}

fn moments_diary_cron_scheduler_target_date() -> String {
    std::env::var("RUST_DIARY_CRON_TARGET_DATE")
        .ok()
        .filter(|value| !value.trim().is_empty())
        .unwrap_or_else(|| Utc::now().date_naive().to_string())
}

fn moments_diary_cron_scheduler_owner_id() -> Result<String, BackendRuntimeError> {
    cron_scheduler_owner_id_from_env_value(
        std::env::var("BLACKBOX_RUST_SCHEDULER_OWNER_ID").ok(),
        "blackbox-rust-moments-diary-cron-scheduler-preview",
        "moments/diary cron",
    )
}

fn moments_diary_cron_scheduler_lease_ttl_ms() -> Result<i64, BackendRuntimeError> {
    cron_scheduler_lease_ttl_ms_from_env_value(
        std::env::var("RUST_MOMENTS_DIARY_CRON_LEASE_TTL_MS").ok(),
        60 * 1000,
        "RUST_MOMENTS_DIARY_CRON_LEASE_TTL_MS",
        "moments/diary cron",
    )
}

async fn load_moments_cron_candidates(
    pool: &PgPool,
    target_minute: &str,
) -> Result<Vec<MomentsCronCandidate>, BackendRuntimeError> {
    // local_minute / published_today 都按 users.timezone 对齐(空值回退
    // UTC,与 diary_interactions_query 同款):fixed_time 等规则的 HH:MM
    // 语义是用户本地时间,daily_max_posts 的"当日"也是用户时区日界。
    // 时刻统一取 tick 的 $1(RUST_MOMENTS_DIARY_CRON_TARGET_MINUTE 可覆盖,
    // preview / 回放语义不变),不用 now()。scheduler 的 lease /
    // idempotency key 仍用全局 UTC tick,不受影响。
    let rows = sqlx::query(
        "SELECT users.id AS user_id, ai_characters.id AS character_id, \
         ai_characters.moment_auto_rule, \
         to_char($1::timestamptz AT TIME ZONE COALESCE(NULLIF(users.timezone, ''), 'UTC'), \
                 'YYYY-MM-DD\"T\"HH24:MI\"Z\"') AS local_minute, \
         (SELECT COUNT(*) FROM ai_moments m \
          WHERE m.user_id = users.id AND m.character_id = ai_characters.id \
            AND m.created_at >= date_trunc('day', $1::timestamptz AT TIME ZONE COALESCE(NULLIF(users.timezone, ''), 'UTC')) \
                     AT TIME ZONE COALESCE(NULLIF(users.timezone, ''), 'UTC')) AS published_today \
         FROM users \
         JOIN ai_characters ON ai_characters.user_id = users.id \
         WHERE users.status = 'active' AND ai_characters.moment_enabled = TRUE \
         ORDER BY users.id, ai_characters.id",
    )
    .bind(target_minute)
    .fetch_all(pool)
    .await?;

    // moment_auto_rule 三种 mode(fixed_time / probability / random_window)在
    // 这里裁决是否本 tick 发布;判定用每用户的 local_minute。rule 解析失败的
    // 角色跳过(不 crash 整个 tick)。掷骰用全局 rand,每个候选独立一次;
    // trigger_kind 走 closeout 合法枚举 "scheduled"。
    let mut candidates = Vec::new();
    for row in rows {
        let user_id: Uuid = row
            .try_get("user_id")
            .map_err(BackendRuntimeError::Database)?;
        let character_id: Uuid = row
            .try_get("character_id")
            .map_err(BackendRuntimeError::Database)?;
        let rule_raw: serde_json::Value = row
            .try_get("moment_auto_rule")
            .map_err(BackendRuntimeError::Database)?;
        let local_minute: String = row
            .try_get("local_minute")
            .map_err(BackendRuntimeError::Database)?;
        let published_today: i64 = row
            .try_get("published_today")
            .map_err(BackendRuntimeError::Database)?;
        let Some(rule) = parse_moment_auto_rule(&rule_raw) else {
            continue;
        };
        if !moment_should_publish_now(&rule, &local_minute, published_today, rand::random::<f64>())
        {
            continue;
        }
        candidates.push(MomentsCronCandidate {
            user_id,
            character_id,
            local_minute,
            trigger_kind: "scheduled".to_string(),
        });
    }
    Ok(candidates)
}

async fn load_diary_cron_candidates(
    pool: &PgPool,
    target_date: &str,
) -> Result<Vec<DiaryCronCandidate>, BackendRuntimeError> {
    let rows = sqlx::query(
        "SELECT users.id AS user_id, ai_characters.id AS character_id \
         FROM users \
         JOIN ai_characters ON ai_characters.user_id = users.id \
         WHERE users.status = 'active' AND ai_characters.diary_enabled = TRUE \
         ORDER BY users.id, ai_characters.id",
    )
    .fetch_all(pool)
    .await?;

    rows.into_iter()
        .map(|row| {
            Ok(DiaryCronCandidate {
                user_id: row.try_get::<Uuid, _>("user_id")?,
                character_id: row.try_get::<Uuid, _>("character_id")?,
                target_date: target_date.to_string(),
            })
        })
        .collect::<Result<Vec<_>, sqlx::Error>>()
        .map_err(BackendRuntimeError::Database)
}

fn build_moments_diary_preview_domain_summary(
    dispatch_plan: MomentsDiaryCronLeaseGatedDispatchPlan,
    backend_count: usize,
    now_epoch_ms: i64,
) -> Result<MomentsDiaryCronSchedulerPreviewDomainSummary, BackendRuntimeError> {
    let preview_worker_messages =
        build_moments_diary_preview_worker_messages(&dispatch_plan.starts)?;
    let preview_worker_envelopes =
        build_moments_diary_preview_worker_envelopes(&preview_worker_messages)?;
    let preview_reliable_queue_messages = build_moments_diary_preview_reliable_queue_messages(
        &preview_worker_messages,
        now_epoch_ms,
    )?;
    let preview_reliable_queue_enqueue_plans =
        build_moments_diary_preview_reliable_queue_enqueue_plans(
            &preview_worker_messages,
            &preview_reliable_queue_messages,
        )?;
    Ok(MomentsDiaryCronSchedulerPreviewDomainSummary {
        domain: dispatch_plan.domain,
        status: if dispatch_plan.dispatch_allowed {
            "preview_ready".to_string()
        } else {
            "duplicate_suppressed".to_string()
        },
        reason: if dispatch_plan.dispatch_allowed {
            None
        } else {
            Some("scheduler_lease_not_acquired".to_string())
        },
        backend_count,
        dispatch_allowed: dispatch_plan.dispatch_allowed,
        lease_decision: Some(dispatch_plan.lease_decision),
        preview_starts: dispatch_plan.starts,
        preview_worker_messages,
        preview_worker_envelopes,
        preview_reliable_queue_messages,
        preview_reliable_queue_enqueue_plans,
    })
}

fn build_moments_diary_preview_worker_messages(
    starts: &[MomentsDiaryCronStartPlan],
) -> Result<Vec<MomentsDiaryWorkerRuntimeMessagePlan>, BackendRuntimeError> {
    starts
        .iter()
        .map(|start| match &start.request {
            MomentsDiaryCronStartRequest::MomentPublish {
                user_id,
                character_id,
                trigger_kind,
                ..
            } => build_moment_publish_worker_message_plan(
                *user_id,
                *character_id,
                trigger_kind.clone(),
                start.idempotency_key.clone(),
            )
            .map_err(|error| {
                BackendRuntimeError::InvalidInput(format!(
                    "moments cron worker message preview failed: {error:?}"
                ))
            }),
            MomentsDiaryCronStartRequest::DiaryGenerate {
                user_id,
                character_id,
                target_date,
            } => build_diary_generation_worker_message_plan(
                *user_id,
                *character_id,
                target_date.clone(),
            )
            .map_err(|error| {
                BackendRuntimeError::InvalidInput(format!(
                    "diary cron worker message preview failed: {error:?}"
                ))
            }),
        })
        .collect()
}

fn build_moments_diary_preview_worker_envelopes(
    messages: &[MomentsDiaryWorkerRuntimeMessagePlan],
) -> Result<Vec<MomentsDiaryWorkerTaskEnvelope>, BackendRuntimeError> {
    messages
        .iter()
        .map(|message| {
            build_moments_diary_worker_task_envelope(message).map_err(|error| {
                BackendRuntimeError::InvalidInput(format!(
                    "moments/diary worker envelope preview failed: {error:?}"
                ))
            })
        })
        .collect()
}

fn build_moments_diary_preview_reliable_queue_messages(
    messages: &[MomentsDiaryWorkerRuntimeMessagePlan],
    now_epoch_ms: i64,
) -> Result<Vec<ReliableQueueMessage>, BackendRuntimeError> {
    messages
        .iter()
        .map(|message| {
            build_moments_diary_reliable_queue_message(message, now_epoch_ms).map_err(|error| {
                BackendRuntimeError::InvalidInput(format!(
                    "moments/diary reliable queue message preview failed: {error:?}"
                ))
            })
        })
        .collect()
}

fn build_moments_diary_preview_reliable_queue_enqueue_plans(
    messages: &[MomentsDiaryWorkerRuntimeMessagePlan],
    queue_messages: &[ReliableQueueMessage],
) -> Result<Vec<RedisReliableQueueEnqueuePlan>, BackendRuntimeError> {
    if messages.len() != queue_messages.len() {
        return Err(BackendRuntimeError::InvalidInput(
            "moments/diary reliable queue enqueue plan preview mismatch".to_string(),
        ));
    }
    messages
        .iter()
        .zip(queue_messages)
        .map(|(message, queue_message)| {
            build_moments_diary_reliable_queue_enqueue_plan(message, queue_message).map_err(
                |error| {
                    BackendRuntimeError::InvalidInput(format!(
                        "moments/diary reliable queue enqueue plan preview failed: {error:?}"
                    ))
                },
            )
        })
        .collect()
}

fn moments_diary_cron_scheduler_positive_u64_from_env_value(
    raw_value: Option<String>,
    default_value: u64,
    env_name: &'static str,
    field_name: &'static str,
) -> Result<u64, BackendRuntimeError> {
    let Some(raw_value) = raw_value else {
        return Ok(default_value);
    };
    if raw_value.trim().is_empty() {
        return Ok(default_value);
    }
    if raw_value != raw_value.trim() {
        return Err(BackendRuntimeError::InvalidInput(format!(
            "{env_name} invalid for moments/diary cron scheduler {field_name}: surrounding whitespace is not allowed"
        )));
    }
    let parsed = raw_value.parse::<u64>().map_err(|_error| {
        BackendRuntimeError::InvalidInput(format!(
            "{env_name} invalid for moments/diary cron scheduler {field_name}: expected positive integer milliseconds"
        ))
    })?;
    if parsed == 0 {
        return Err(BackendRuntimeError::InvalidInput(format!(
            "{env_name} invalid for moments/diary cron scheduler {field_name}: expected positive integer milliseconds"
        )));
    }
    Ok(parsed)
}

fn moments_diary_cron_scheduler_optional_usize_from_env_value(
    raw_value: Option<String>,
    env_name: &'static str,
    field_name: &'static str,
) -> Result<Option<usize>, BackendRuntimeError> {
    let Some(raw_value) = raw_value else {
        return Ok(None);
    };
    if raw_value.trim().is_empty() {
        return Ok(None);
    }
    if raw_value != raw_value.trim() {
        return Err(BackendRuntimeError::InvalidInput(format!(
            "{env_name} invalid for moments/diary cron scheduler {field_name}: surrounding whitespace is not allowed"
        )));
    }
    let parsed = raw_value.parse::<usize>().map_err(|_error| {
        BackendRuntimeError::InvalidInput(format!(
            "{env_name} invalid for moments/diary cron scheduler {field_name}: expected positive integer"
        ))
    })?;
    if parsed == 0 {
        return Err(BackendRuntimeError::InvalidInput(format!(
            "{env_name} invalid for moments/diary cron scheduler {field_name}: expected positive integer"
        )));
    }
    Ok(Some(parsed))
}

pub fn build_moments_diary_cron_scheduler_runtime_plan_from_env()
-> Result<MomentsDiaryCronSchedulerRuntimePlan, BackendRuntimeError> {
    Ok(MomentsDiaryCronSchedulerRuntimePlan {
        enabled: env_flag_explicitly_enabled(
            std::env::var("RUST_MOMENTS_DIARY_CRON_SCHEDULER_ENABLED")
                .ok()
                .as_deref(),
        ),
        interval_ms: moments_diary_cron_scheduler_positive_u64_from_env_value(
            std::env::var("RUST_MOMENTS_DIARY_CRON_SCHEDULER_INTERVAL_MS").ok(),
            60_000,
            "RUST_MOMENTS_DIARY_CRON_SCHEDULER_INTERVAL_MS",
            "interval",
        )?,
        max_iterations: moments_diary_cron_scheduler_optional_usize_from_env_value(
            std::env::var("RUST_MOMENTS_DIARY_CRON_SCHEDULER_MAX_ITERATIONS").ok(),
            "RUST_MOMENTS_DIARY_CRON_SCHEDULER_MAX_ITERATIONS",
            "max iterations",
        )?,
        stop_line: MOMENTS_DIARY_CRON_SCHEDULER_RUNTIME_STOP_LINE,
    })
}

fn build_moments_diary_configured_reliable_queue_names(
    config: &BackendRuntimeConfig,
    message: &MomentsDiaryWorkerRuntimeMessagePlan,
) -> Result<RedisReliableQueueNames, BackendRuntimeError> {
    let default_names = build_moments_diary_reliable_queue_names(message).map_err(|error| {
        BackendRuntimeError::InvalidInput(format!(
            "moments/diary reliable queue names failed: {error:?}"
        ))
    })?;
    let (ready_queue_name, dead_letter_queue_name) = match message.domain {
        crate::MOMENTS_WORKER_DOMAIN => (
            config.moments_queue_name.clone(),
            config.moments_dead_letter_queue_name.clone(),
        ),
        crate::DIARY_GENERATION_WORKER_DOMAIN => (
            config.diary_queue_name.clone(),
            config.diary_dead_letter_queue_name.clone(),
        ),
        domain => {
            return Err(BackendRuntimeError::InvalidInput(format!(
                "unexpected moments/diary worker domain for enqueue: {domain}"
            )));
        }
    };
    Ok(RedisReliableQueueNames {
        processing_queue_name: if ready_queue_name == default_names.ready_queue_name {
            default_names.processing_queue_name
        } else {
            format!("{ready_queue_name}-processing")
        },
        processing_deadline_set_name: if ready_queue_name == default_names.ready_queue_name {
            default_names.processing_deadline_set_name
        } else {
            format!("{ready_queue_name}-processing-deadline")
        },
        ready_queue_name,
        dead_letter_queue_name,
    })
}

fn build_moments_diary_configured_reliable_queue_enqueue_plans(
    config: &BackendRuntimeConfig,
    messages: &[MomentsDiaryWorkerRuntimeMessagePlan],
    queue_messages: &[ReliableQueueMessage],
) -> Result<Vec<RedisReliableQueueEnqueuePlan>, BackendRuntimeError> {
    if messages.len() != queue_messages.len() {
        return Err(BackendRuntimeError::InvalidInput(
            "moments/diary reliable queue enqueue plan mismatch".to_string(),
        ));
    }
    messages
        .iter()
        .zip(queue_messages)
        .map(|(message, queue_message)| {
            build_moments_diary_reliable_queue_enqueue_plan(message, queue_message).map_err(
                |error| {
                    BackendRuntimeError::InvalidInput(format!(
                        "moments/diary reliable queue enqueue plan validation failed: {error:?}"
                    ))
                },
            )?;
            let names = build_moments_diary_configured_reliable_queue_names(config, message)?;
            build_redis_reliable_queue_enqueue_plan(&names, queue_message).map_err(|error| {
                BackendRuntimeError::InvalidInput(format!(
                    "moments/diary reliable queue configured enqueue plan failed: {error}"
                ))
            })
        })
        .collect()
}

fn build_moments_diary_enqueue_domain_summary_without_io(
    config: &BackendRuntimeConfig,
    dispatch_plan: MomentsDiaryCronLeaseGatedDispatchPlan,
    backend_count: usize,
    now_epoch_ms: i64,
) -> Result<MomentsDiaryCronSchedulerEnqueueDomainSummary, BackendRuntimeError> {
    let worker_messages = build_moments_diary_preview_worker_messages(&dispatch_plan.starts)?;
    let reliable_queue_messages =
        build_moments_diary_preview_reliable_queue_messages(&worker_messages, now_epoch_ms)?;
    let reliable_queue_enqueue_plans = build_moments_diary_configured_reliable_queue_enqueue_plans(
        config,
        &worker_messages,
        &reliable_queue_messages,
    )?;
    Ok(MomentsDiaryCronSchedulerEnqueueDomainSummary {
        domain: dispatch_plan.domain,
        status: if dispatch_plan.dispatch_allowed {
            "enqueue_ready".to_string()
        } else {
            "duplicate_suppressed".to_string()
        },
        reason: if dispatch_plan.dispatch_allowed {
            None
        } else {
            Some("scheduler_lease_not_acquired".to_string())
        },
        backend_count,
        dispatch_allowed: dispatch_plan.dispatch_allowed,
        lease_decision: Some(dispatch_plan.lease_decision),
        scheduled_starts: dispatch_plan.starts,
        worker_messages,
        reliable_queue_messages,
        reliable_queue_enqueue_plans,
        enqueue_results: vec![],
        enqueued: 0,
        failed: 0,
    })
}

async fn enqueue_moments_diary_domain_reliable_queue_messages(
    config: &BackendRuntimeConfig,
    summary: &mut MomentsDiaryCronSchedulerEnqueueDomainSummary,
) -> Result<(), BackendRuntimeError> {
    if !summary.dispatch_allowed {
        return Ok(());
    }
    if summary.worker_messages.len() != summary.reliable_queue_messages.len()
        || summary.worker_messages.len() != summary.reliable_queue_enqueue_plans.len()
    {
        return Err(BackendRuntimeError::InvalidInput(
            "moments/diary reliable queue enqueue input mismatch".to_string(),
        ));
    }

    for ((worker_message, queue_message), enqueue_plan) in summary
        .worker_messages
        .iter()
        .zip(&summary.reliable_queue_messages)
        .zip(&summary.reliable_queue_enqueue_plans)
    {
        let queue_names =
            build_moments_diary_configured_reliable_queue_names(config, worker_message)?;
        if queue_names.ready_queue_name != enqueue_plan.queue_name {
            return Err(BackendRuntimeError::InvalidInput(
                "moments/diary reliable queue enqueue plan queue mismatch".to_string(),
            ));
        }
        let store =
            RedisReliableQueueStore::new(&config.redis_url, queue_names).map_err(|error| {
                BackendRuntimeError::InvalidInput(format!(
                    "moments/diary reliable queue store failed: {error}"
                ))
            })?;
        let result = match store.enqueue_ready(queue_message).await {
            Ok(depth) => {
                summary.enqueued += 1;
                MomentsDiaryCronSchedulerEnqueueResult {
                    idempotency_key: worker_message.idempotency_key.clone(),
                    task_name: worker_message.task_name.to_string(),
                    queue_name: enqueue_plan.queue_name.clone(),
                    message_id: queue_message.id,
                    ready_depth_after_enqueue: Some(depth),
                    status: "enqueued".to_string(),
                    error: None,
                }
            }
            Err(error) => {
                summary.failed += 1;
                MomentsDiaryCronSchedulerEnqueueResult {
                    idempotency_key: worker_message.idempotency_key.clone(),
                    task_name: worker_message.task_name.to_string(),
                    queue_name: enqueue_plan.queue_name.clone(),
                    message_id: queue_message.id,
                    ready_depth_after_enqueue: None,
                    status: "error".to_string(),
                    error: Some(error.to_string()),
                }
            }
        };
        summary.enqueue_results.push(result);
    }
    if summary.failed > 0 {
        summary.status = "partial_error".to_string();
        summary.reason = Some("reliable_queue_enqueue_error".to_string());
    } else if summary.enqueued > 0 {
        summary.status = "enqueued".to_string();
    }
    Ok(())
}

async fn build_moments_diary_cron_dispatch_plans(
    config: &BackendRuntimeConfig,
    target_minute: &str,
    target_date: &str,
    scheduler_owner_id: &str,
    run_at_epoch_ms: i64,
) -> Result<
    (
        MomentsDiaryCronLeaseGatedDispatchPlan,
        MomentsDiaryCronLeaseGatedDispatchPlan,
        usize,
        usize,
    ),
    BackendRuntimeError,
> {
    let pool = PgPoolOptions::new()
        .max_connections(2)
        .connect_lazy(&config.database_url)?;
    let moments_candidates = load_moments_cron_candidates(&pool, target_minute).await?;
    let diary_candidates = load_diary_cron_candidates(&pool, target_date).await?;
    let lease_ttl_ms = moments_diary_cron_scheduler_lease_ttl_ms()?;

    let moments_plan = build_moments_cron_schedule_plan(
        moments_candidates,
        target_minute.to_string(),
        scheduler_owner_id.to_string(),
        run_at_epoch_ms,
        lease_ttl_ms,
    )
    .map_err(|error| {
        BackendRuntimeError::InvalidInput(format!("moments cron schedule plan failed: {error:?}"))
    })?;
    let diary_plan = build_diary_cron_schedule_plan(
        diary_candidates,
        target_minute.to_string(),
        scheduler_owner_id.to_string(),
        run_at_epoch_ms,
        lease_ttl_ms,
    )
    .map_err(|error| {
        BackendRuntimeError::InvalidInput(format!("diary cron schedule plan failed: {error:?}"))
    })?;

    let lease_store = RedisSchedulerLeaseStore::new(&config.redis_url).map_err(|error| {
        BackendRuntimeError::InvalidInput(format!(
            "moments/diary cron scheduler lock store failed: {error}"
        ))
    })?;
    let moments_lease_decision = lease_store
        .acquire_or_suppress_duplicate(moments_plan.lease_request.clone(), run_at_epoch_ms)
        .await
        .map_err(|error| {
            BackendRuntimeError::InvalidInput(format!(
                "moments cron scheduler lock acquire failed: {error}"
            ))
        })?;
    let diary_lease_decision = lease_store
        .acquire_or_suppress_duplicate(diary_plan.lease_request.clone(), run_at_epoch_ms)
        .await
        .map_err(|error| {
            BackendRuntimeError::InvalidInput(format!(
                "diary cron scheduler lock acquire failed: {error}"
            ))
        })?;

    let moments_candidate_count = moments_plan.starts.len();
    let diary_candidate_count = diary_plan.starts.len();
    let moments_dispatch_plan =
        build_moments_diary_cron_lease_gated_dispatch_plan(&moments_plan, moments_lease_decision)
            .map_err(|error| {
            BackendRuntimeError::InvalidInput(format!(
                "moments cron lease-gated dispatch plan failed: {error:?}"
            ))
        })?;
    let diary_dispatch_plan =
        build_moments_diary_cron_lease_gated_dispatch_plan(&diary_plan, diary_lease_decision)
            .map_err(|error| {
                BackendRuntimeError::InvalidInput(format!(
                    "diary cron lease-gated dispatch plan failed: {error:?}"
                ))
            })?;

    Ok((
        moments_dispatch_plan,
        diary_dispatch_plan,
        moments_candidate_count,
        diary_candidate_count,
    ))
}

pub async fn run_moments_diary_cron_scheduler_preview(
    config: &BackendRuntimeConfig,
) -> Result<MomentsDiaryCronSchedulerPreviewSummary, BackendRuntimeError> {
    let target_minute = moments_diary_cron_scheduler_target_minute();
    let target_date = moments_diary_cron_scheduler_target_date();
    let moments_schedule_key = moments_cron_schedule_key(&target_minute);
    let diary_schedule_key = diary_cron_schedule_key(&target_minute);
    let scheduler_owner_id = moments_diary_cron_scheduler_owner_id()?;
    let run_at_epoch_ms = Utc::now().timestamp_millis();
    let (moments_dispatch_plan, diary_dispatch_plan, moments_count, diary_count) =
        build_moments_diary_cron_dispatch_plans(
            config,
            &target_minute,
            &target_date,
            &scheduler_owner_id,
            run_at_epoch_ms,
        )
        .await?;

    let moments = build_moments_diary_preview_domain_summary(
        moments_dispatch_plan,
        moments_count,
        run_at_epoch_ms,
    )?;
    let diary = build_moments_diary_preview_domain_summary(
        diary_dispatch_plan,
        diary_count,
        run_at_epoch_ms,
    )?;
    let status = if moments.dispatch_allowed || diary.dispatch_allowed {
        "preview_ready"
    } else {
        "duplicate_suppressed"
    };

    Ok(MomentsDiaryCronSchedulerPreviewSummary {
        status: status.to_string(),
        reason: if status == "preview_ready" {
            None
        } else {
            Some("scheduler_lease_not_acquired".to_string())
        },
        target_minute,
        target_date,
        moments_schedule_key,
        diary_schedule_key,
        scheduler_owner_id,
        moments,
        diary,
        stop_line: MOMENTS_DIARY_CRON_SCHEDULER_PREVIEW_STOP_LINE,
    })
}

pub async fn run_moments_diary_cron_scheduler_enqueue_once(
    config: &BackendRuntimeConfig,
) -> Result<MomentsDiaryCronSchedulerEnqueueOnceSummary, BackendRuntimeError> {
    let target_minute = moments_diary_cron_scheduler_target_minute();
    let target_date = moments_diary_cron_scheduler_target_date();
    let moments_schedule_key = moments_cron_schedule_key(&target_minute);
    let diary_schedule_key = diary_cron_schedule_key(&target_minute);
    let scheduler_owner_id = moments_diary_cron_scheduler_owner_id()?;
    let enqueue_enabled = true;

    let run_at_epoch_ms = Utc::now().timestamp_millis();
    let (moments_dispatch_plan, diary_dispatch_plan, moments_count, diary_count) =
        build_moments_diary_cron_dispatch_plans(
            config,
            &target_minute,
            &target_date,
            &scheduler_owner_id,
            run_at_epoch_ms,
        )
        .await?;

    let mut moments = build_moments_diary_enqueue_domain_summary_without_io(
        config,
        moments_dispatch_plan,
        moments_count,
        run_at_epoch_ms,
    )?;
    let mut diary = build_moments_diary_enqueue_domain_summary_without_io(
        config,
        diary_dispatch_plan,
        diary_count,
        run_at_epoch_ms,
    )?;
    enqueue_moments_diary_domain_reliable_queue_messages(config, &mut moments).await?;
    enqueue_moments_diary_domain_reliable_queue_messages(config, &mut diary).await?;

    let enqueued = moments.enqueued + diary.enqueued;
    let failed = moments.failed + diary.failed;
    let any_dispatch = moments.dispatch_allowed || diary.dispatch_allowed;
    let status = if failed > 0 {
        "partial_error"
    } else if enqueued > 0 {
        "enqueued"
    } else if any_dispatch {
        "enqueue_ready"
    } else {
        "duplicate_suppressed"
    };

    Ok(MomentsDiaryCronSchedulerEnqueueOnceSummary {
        status: status.to_string(),
        reason: if status == "duplicate_suppressed" {
            Some("scheduler_lease_not_acquired".to_string())
        } else if status == "partial_error" {
            Some("reliable_queue_enqueue_error".to_string())
        } else {
            None
        },
        target_minute,
        target_date,
        moments_schedule_key,
        diary_schedule_key,
        scheduler_owner_id,
        enqueue_enabled,
        moments,
        diary,
        enqueued,
        failed,
        stop_line: MOMENTS_DIARY_CRON_SCHEDULER_ENQUEUE_ONCE_STOP_LINE,
    })
}

fn build_moments_diary_cron_scheduler_runtime_summary(
    plan: MomentsDiaryCronSchedulerRuntimePlan,
    enqueue_enabled: bool,
    iteration_summaries: Vec<MomentsDiaryCronSchedulerEnqueueOnceSummary>,
) -> MomentsDiaryCronSchedulerRuntimeSummary {
    let enqueued: usize = iteration_summaries
        .iter()
        .map(|summary| summary.enqueued)
        .sum();
    let failed: usize = iteration_summaries
        .iter()
        .map(|summary| summary.failed)
        .sum();
    let iterations_completed = iteration_summaries.len();
    let saw_partial_error = iteration_summaries
        .iter()
        .any(|summary| summary.status == "partial_error");
    let saw_skipped = iteration_summaries
        .iter()
        .any(|summary| summary.status == "skipped");
    let saw_duplicate_suppressed = iteration_summaries
        .iter()
        .all(|summary| summary.status == "duplicate_suppressed");
    let status = if saw_partial_error || failed > 0 {
        "partial_error"
    } else if enqueued > 0 {
        "ran"
    } else if saw_skipped {
        "partial_skipped"
    } else if iterations_completed > 0 && saw_duplicate_suppressed {
        "duplicate_suppressed"
    } else if iterations_completed > 0 {
        "idle"
    } else {
        "skipped"
    };
    let reason = match status {
        "partial_error" => Some("one_or_more_enqueue_iterations_failed".to_string()),
        "partial_skipped" => Some("one_or_more_enqueue_iterations_skipped".to_string()),
        "duplicate_suppressed" => Some("scheduler_lease_not_acquired".to_string()),
        "skipped" => Some("no_iterations_executed".to_string()),
        _ => None,
    };

    MomentsDiaryCronSchedulerRuntimeSummary {
        status: status.to_string(),
        reason,
        scheduler_enabled: plan.enabled,
        enqueue_enabled,
        interval_ms: plan.interval_ms,
        max_iterations: plan.max_iterations,
        iterations_completed,
        enqueued,
        failed,
        iteration_summaries,
        stop_line: MOMENTS_DIARY_CRON_SCHEDULER_RUNTIME_STOP_LINE,
    }
}

pub async fn run_moments_diary_cron_scheduler(
    config: &BackendRuntimeConfig,
) -> Result<MomentsDiaryCronSchedulerRuntimeSummary, BackendRuntimeError> {
    let plan = build_moments_diary_cron_scheduler_runtime_plan_from_env()?;
    let enqueue_enabled = true;

    let mut iteration_summaries = Vec::new();
    loop {
        let iteration = run_moments_diary_cron_scheduler_enqueue_once(config).await?;
        iteration_summaries.push(iteration);
        if plan
            .max_iterations
            .is_some_and(|max_iterations| iteration_summaries.len() >= max_iterations)
        {
            break;
        }
        tokio::time::sleep(Duration::from_millis(plan.interval_ms)).await;
    }

    Ok(build_moments_diary_cron_scheduler_runtime_summary(
        plan,
        enqueue_enabled,
        iteration_summaries,
    ))
}

fn moments_diary_worker_owner_id_from_env_value(
    raw_owner_id: Option<String>,
    default_owner_id: &'static str,
) -> Result<String, BackendRuntimeError> {
    let Some(owner_id) = raw_owner_id else {
        return Ok(default_owner_id.to_string());
    };
    if owner_id.trim().is_empty() {
        return Ok(default_owner_id.to_string());
    }
    validate_redis_reliable_queue_processing_key(&owner_id).map_err(|error| {
        BackendRuntimeError::InvalidInput(format!(
            "BLACKBOX_RUST_WORKER_OWNER_ID invalid for moments/diary worker processing key: {error}"
        ))
    })?;
    Ok(owner_id)
}

fn moments_diary_worker_max_expired_requeues() -> Result<usize, BackendRuntimeError> {
    worker_max_expired_requeues_from_env_value(
        std::env::var("RUST_MOMENTS_DIARY_WORKER_MAX_EXPIRED_REQUEUES").ok(),
        1,
        "RUST_MOMENTS_DIARY_WORKER_MAX_EXPIRED_REQUEUES",
        "moments/diary worker",
    )
}

fn build_moments_diary_configured_reliable_queue_names_for_domain(
    config: &BackendRuntimeConfig,
    domain: &str,
) -> Result<RedisReliableQueueNames, BackendRuntimeError> {
    let (ready_queue_name, dead_letter_queue_name) = match domain {
        crate::MOMENTS_WORKER_DOMAIN => (
            config.moments_queue_name.clone(),
            config.moments_dead_letter_queue_name.clone(),
        ),
        crate::DIARY_GENERATION_WORKER_DOMAIN => (
            config.diary_queue_name.clone(),
            config.diary_dead_letter_queue_name.clone(),
        ),
        domain => {
            return Err(BackendRuntimeError::InvalidInput(format!(
                "unexpected moments/diary worker claim domain: {domain}"
            )));
        }
    };
    let queue_names = RedisReliableQueueNames {
        processing_queue_name: format!("{ready_queue_name}-processing"),
        processing_deadline_set_name: format!("{ready_queue_name}-processing-deadline"),
        ready_queue_name,
        dead_letter_queue_name,
    };
    validate_redis_reliable_queue_names(&queue_names).map_err(|error| {
        BackendRuntimeError::InvalidInput(format!(
            "moments/diary worker configured queue names invalid for {domain}: {error}"
        ))
    })?;
    Ok(queue_names)
}

fn moments_diary_worker_runtime_owner_id() -> Result<String, BackendRuntimeError> {
    moments_diary_worker_owner_id_from_env_value(
        std::env::var("BLACKBOX_RUST_WORKER_OWNER_ID").ok(),
        "blackbox-rust-moments-diary-worker",
    )
}

pub fn build_moments_diary_worker_runtime_plan_from_env()
-> Result<MomentsDiaryWorkerRuntimePlan, BackendRuntimeError> {
    Ok(MomentsDiaryWorkerRuntimePlan {
        enabled: true,
        interval_ms: moments_diary_cron_scheduler_positive_u64_from_env_value(
            std::env::var("RUST_MOMENTS_DIARY_WORKER_INTERVAL_MS").ok(),
            60_000,
            "RUST_MOMENTS_DIARY_WORKER_INTERVAL_MS",
            "interval",
        )?,
        max_iterations: moments_diary_cron_scheduler_optional_usize_from_env_value(
            std::env::var("RUST_MOMENTS_DIARY_WORKER_MAX_ITERATIONS").ok(),
            "RUST_MOMENTS_DIARY_WORKER_MAX_ITERATIONS",
            "max iterations",
        )?,
        max_expired_requeues: moments_diary_worker_max_expired_requeues()?,
        stop_line: MOMENTS_DIARY_WORKER_RUNTIME_STOP_LINE,
    })
}

fn moments_diary_worker_failure_disposition_label(
    failure: &RedisReliableQueueFailurePlan,
) -> &'static str {
    match failure {
        RedisReliableQueueFailurePlan::Retry(_) => "retry",
        RedisReliableQueueFailurePlan::DeadLetter(_) => "dead_letter",
    }
}

fn moments_diary_worker_execution_kind(envelope: &MomentsDiaryWorkerTaskEnvelope) -> &'static str {
    match &envelope.kwargs {
        MomentsDiaryWorkerExecuteTask::MomentPublish { .. } => "moment_publish",
        MomentsDiaryWorkerExecuteTask::MomentAiReply { .. } => "moment_ai_reply",
        MomentsDiaryWorkerExecuteTask::DiaryGenerate { .. } => "diary_generation",
    }
}

fn moments_diary_worker_prerequisite_summary(
    envelope: &MomentsDiaryWorkerTaskEnvelope,
) -> &'static str {
    match &envelope.kwargs {
        MomentsDiaryWorkerExecuteTask::MomentPublish { .. } => {
            "requires Rust LLM generation plus AIMoment publish closeout parity before success ack"
        }
        MomentsDiaryWorkerExecuteTask::MomentAiReply { .. } => {
            "requires Rust LLM generation plus AIMomentInteraction reply closeout parity before success ack"
        }
        MomentsDiaryWorkerExecuteTask::DiaryGenerate { .. } => {
            "requires Rust LLM generation plus AIDiaryEntry closeout/vector parity before success ack"
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
enum MomentsDiaryWorkerCloseoutExecutionRequest {
    MomentPublish {
        user_id: Uuid,
        character_id: Uuid,
        trigger_type: String,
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
        target_date: NaiveDate,
    },
}

fn backend_runtime_error_from_api_error(
    context: &'static str,
    error: ApiError,
) -> BackendRuntimeError {
    let detail = format!(
        "{context}: http_status={} detail={}",
        error.status, error.detail
    );
    match error.status.as_u16() {
        404 => BackendRuntimeError::NotFound(detail),
        409 => BackendRuntimeError::Conflict(detail),
        _ => BackendRuntimeError::InvalidInput(detail),
    }
}

fn moments_diary_worker_closeout_execution_request(
    envelope: &MomentsDiaryWorkerTaskEnvelope,
) -> Result<MomentsDiaryWorkerCloseoutExecutionRequest, BackendRuntimeError> {
    match &envelope.kwargs {
        MomentsDiaryWorkerExecuteTask::MomentPublish {
            user_id,
            character_id,
            trigger_type,
            ..
        } => Ok(MomentsDiaryWorkerCloseoutExecutionRequest::MomentPublish {
            user_id: *user_id,
            character_id: *character_id,
            trigger_type: trigger_type.clone(),
        }),
        MomentsDiaryWorkerExecuteTask::DiaryGenerate {
            user_id,
            character_id,
            target_date,
        } => {
            let target_date = NaiveDate::parse_from_str(target_date, "%Y-%m-%d").map_err(|_| {
                BackendRuntimeError::InvalidInput(
                    "diary worker target_date must use YYYY-MM-DD".to_string(),
                )
            })?;
            Ok(MomentsDiaryWorkerCloseoutExecutionRequest::DiaryGenerate {
                user_id: *user_id,
                character_id: *character_id,
                target_date,
            })
        }
        MomentsDiaryWorkerExecuteTask::MomentAiReply {
            user_id,
            character_id,
            moment_id,
            interaction_id,
            moment_content,
            user_comment,
        } => Ok(MomentsDiaryWorkerCloseoutExecutionRequest::MomentAiReply {
            user_id: *user_id,
            character_id: *character_id,
            moment_id: *moment_id,
            interaction_id: *interaction_id,
            moment_content: moment_content.clone(),
            user_comment: user_comment.clone(),
        }),
    }
}

async fn execute_moments_diary_worker_closeout(
    config: &BackendRuntimeConfig,
    envelope: &MomentsDiaryWorkerTaskEnvelope,
) -> Result<MomentsDiaryWorkerCloseoutExecutionResult, BackendRuntimeError> {
    let request = moments_diary_worker_closeout_execution_request(envelope)?;
    let state = crate::app::build_app_state_from_config(config)?;
    let pool = state
        .db_pool
        .as_ref()
        .ok_or(BackendRuntimeError::MissingConfig("DATABASE_URL"))?;
    match request {
        MomentsDiaryWorkerCloseoutExecutionRequest::MomentPublish {
            user_id,
            character_id,
            trigger_type,
        } => {
            let user = load_user_by_id(pool, user_id)
                .await
                .map_err(BackendRuntimeError::Database)?
                .ok_or_else(|| BackendRuntimeError::NotFound("User not found".to_string()))?;
            let response = generate_moment_closeout(
                &state,
                &user,
                MomentGenerateRequest {
                    character_id,
                    trigger_type,
                },
            )
            .await
            .map_err(|error| {
                backend_runtime_error_from_api_error("moment publish closeout", error)
            })?;
            // Bark 推送(fire-and-forget):仅调度器自动发布推,手动催更不推。
            if response.trigger_type == "scheduled" {
                crate::notify::spawn_notify_moment_published(
                    pool,
                    response.user_id,
                    response.character_id,
                    &response.content,
                );
            }
            Ok(MomentsDiaryWorkerCloseoutExecutionResult::MomentPublish {
                moment_id: response.id,
                user_id: response.user_id,
                character_id: response.character_id,
                trigger_type: response.trigger_type,
            })
        }
        MomentsDiaryWorkerCloseoutExecutionRequest::MomentAiReply {
            user_id,
            character_id,
            moment_id,
            interaction_id,
            moment_content,
            user_comment,
        } => {
            let user = load_user_by_id(pool, user_id)
                .await
                .map_err(BackendRuntimeError::Database)?
                .ok_or_else(|| BackendRuntimeError::NotFound("User not found".to_string()))?;
            let response = generate_moment_ai_reply_closeout(
                &state,
                &user,
                MomentAiReplyCloseoutRequest {
                    character_id,
                    moment_id,
                    interaction_id,
                    moment_content,
                    user_comment,
                },
            )
            .await
            .map_err(|error| {
                backend_runtime_error_from_api_error("moment AI reply closeout", error)
            })?;
            // Bark 推送(fire-and-forget):TA 回复了用户的动态评论。
            if let Some(content) = response.content.as_deref() {
                crate::notify::spawn_notify_moment_reply(pool, user_id, character_id, content);
            }
            Ok(MomentsDiaryWorkerCloseoutExecutionResult::MomentAiReply {
                reply_id: response.id,
                user_id: response.user_id,
                character_id,
                moment_id: response.moment_id,
                source_interaction_id: interaction_id,
            })
        }
        MomentsDiaryWorkerCloseoutExecutionRequest::DiaryGenerate {
            user_id,
            character_id,
            target_date,
        } => {
            let user = load_user_by_id(pool, user_id)
                .await
                .map_err(BackendRuntimeError::Database)?
                .ok_or_else(|| BackendRuntimeError::NotFound("User not found".to_string()))?;
            let response = generate_diary_closeout(
                &state,
                &user,
                DiaryGenerateRequest {
                    character_id,
                    target_date,
                },
            )
            .await
            .map_err(|error| {
                backend_runtime_error_from_api_error("diary generation closeout", error)
            })?;
            // Bark 推送(fire-and-forget):日记写好了。
            crate::notify::spawn_notify_diary_written(
                pool,
                response.user_id,
                response.character_id,
                &response.content,
            );
            Ok(MomentsDiaryWorkerCloseoutExecutionResult::DiaryGenerate {
                diary_entry_id: response.id,
                user_id: response.user_id,
                character_id: response.character_id,
                target_date: response.entry_date.to_string(),
            })
        }
    }
}

async fn run_moments_diary_worker_runtime_domain_once(
    config: &BackendRuntimeConfig,
    domain: &'static str,
    queue_names: RedisReliableQueueNames,
    worker_owner_id: &str,
    max_expired_requeues: usize,
) -> MomentsDiaryWorkerRuntimeDomainSummary {
    let store = match RedisReliableQueueStore::new(&config.redis_url, queue_names.clone()) {
        Ok(store) => store,
        Err(error) => {
            return MomentsDiaryWorkerRuntimeDomainSummary {
                domain,
                status: "error".to_string(),
                reason: Some("reliable_queue_store_error".to_string()),
                queue_names,
                worker_owner_id: worker_owner_id.to_string(),
                max_expired_requeues,
                expired_requeued: 0,
                claimed: false,
                classified: false,
                disposed: false,
                acked: false,
                retried: false,
                dead_lettered: false,
                execution_kind: None,
                success: None,
                disposition: None,
                inspection: None,
                error: Some(error.to_string()),
            };
        }
    };
    let now_epoch_ms = Utc::now().timestamp_millis();
    let cycle = match store
        .claim_next_after_requeueing_expired_without_invalid_dead_letter(
            worker_owner_id,
            now_epoch_ms,
            MOMENTS_DIARY_WORKER_VISIBILITY_TIMEOUT_MS,
            max_expired_requeues,
        )
        .await
    {
        Ok(cycle) => cycle,
        Err(error) => {
            return MomentsDiaryWorkerRuntimeDomainSummary {
                domain,
                status: "error".to_string(),
                reason: Some("reliable_queue_claim_cycle_error".to_string()),
                queue_names,
                worker_owner_id: worker_owner_id.to_string(),
                max_expired_requeues,
                expired_requeued: 0,
                claimed: false,
                classified: false,
                disposed: false,
                acked: false,
                retried: false,
                dead_lettered: false,
                execution_kind: None,
                success: None,
                disposition: None,
                inspection: None,
                error: Some(error.to_string()),
            };
        }
    };
    let inspection =
        match inspect_moments_diary_reliable_queue_claim_cycle_for_domain(domain, &cycle) {
            Ok(inspection) => inspection,
            Err(error) => {
                return MomentsDiaryWorkerRuntimeDomainSummary {
                    domain,
                    status: "error".to_string(),
                    reason: Some("claim_cycle_inspection_error".to_string()),
                    queue_names,
                    worker_owner_id: worker_owner_id.to_string(),
                    max_expired_requeues,
                    expired_requeued: 0,
                    claimed: false,
                    classified: false,
                    disposed: false,
                    acked: false,
                    retried: false,
                    dead_lettered: false,
                    execution_kind: None,
                    success: None,
                    disposition: None,
                    inspection: None,
                    error: Some(format!("{error:?}")),
                };
            }
        };
    let expired_requeued = inspection.expired_requeues.len();
    let claim_inspection = inspection.claim.clone();
    let Some(claim) = cycle.claim else {
        let status = if expired_requeued > 0 {
            "requeued_expired"
        } else {
            "idle"
        };
        return MomentsDiaryWorkerRuntimeDomainSummary {
            domain,
            status: status.to_string(),
            reason: None,
            queue_names,
            worker_owner_id: worker_owner_id.to_string(),
            max_expired_requeues,
            expired_requeued,
            claimed: false,
            classified: false,
            disposed: false,
            acked: false,
            retried: false,
            dead_lettered: false,
            execution_kind: None,
            success: None,
            disposition: None,
            inspection: Some(inspection),
            error: None,
        };
    };
    let Some(claim_inspection) = claim_inspection else {
        return MomentsDiaryWorkerRuntimeDomainSummary {
            domain,
            status: "error".to_string(),
            reason: Some("claim_cycle_inspection_missing_claim".to_string()),
            queue_names,
            worker_owner_id: worker_owner_id.to_string(),
            max_expired_requeues,
            expired_requeued,
            claimed: true,
            classified: false,
            disposed: false,
            acked: false,
            retried: false,
            dead_lettered: false,
            execution_kind: None,
            success: None,
            disposition: None,
            inspection: Some(inspection),
            error: Some("claim inspection missing for claimed lease".to_string()),
        };
    };

    let execution_kind = moments_diary_worker_execution_kind(&claim_inspection.envelope);
    let prerequisite_summary =
        moments_diary_worker_prerequisite_summary(&claim_inspection.envelope);
    let message_id = claim.lease.message.id;
    let task_name = claim.lease.message.task_name.clone();
    let idempotency_key = claim.lease.message.idempotency_key.clone();
    let attempts = claim.lease.message.attempts;
    let max_attempts = claim.lease.message.max_attempts;
    let processing_key = claim.lease.processing_key.clone();
    match execute_moments_diary_worker_closeout(config, &claim_inspection.envelope).await {
        Ok(closeout) => {
            let acked_at_epoch_ms = Utc::now().timestamp_millis();
            let ack = match build_redis_reliable_queue_ack_at(&claim.lease, acked_at_epoch_ms) {
                Ok(ack) => ack,
                Err(error) => {
                    return MomentsDiaryWorkerRuntimeDomainSummary {
                        domain,
                        status: "error".to_string(),
                        reason: Some("reliable_queue_ack_build_error".to_string()),
                        queue_names,
                        worker_owner_id: worker_owner_id.to_string(),
                        max_expired_requeues,
                        expired_requeued,
                        claimed: true,
                        classified: true,
                        disposed: false,
                        acked: false,
                        retried: false,
                        dead_lettered: false,
                        execution_kind: Some(execution_kind.to_string()),
                        success: None,
                        disposition: None,
                        inspection: Some(inspection),
                        error: Some(format!("{error:?}")),
                    };
                }
            };
            let acked_processing_entries =
                match store.ack_at(&claim.lease, &ack, acked_at_epoch_ms).await {
                    Ok(removed) => removed,
                    Err(error) => {
                        return MomentsDiaryWorkerRuntimeDomainSummary {
                            domain,
                            status: "error".to_string(),
                            reason: Some("reliable_queue_success_ack_error".to_string()),
                            queue_names,
                            worker_owner_id: worker_owner_id.to_string(),
                            max_expired_requeues,
                            expired_requeued,
                            claimed: true,
                            classified: true,
                            disposed: false,
                            acked: false,
                            retried: false,
                            dead_lettered: false,
                            execution_kind: Some(execution_kind.to_string()),
                            success: None,
                            disposition: None,
                            inspection: Some(inspection),
                            error: Some(error.to_string()),
                        };
                    }
                };
            let success = MomentsDiaryWorkerSuccessAckDisposition {
                domain,
                task_name,
                execution_kind: execution_kind.to_string(),
                idempotency_key,
                message_id,
                attempts,
                max_attempts,
                status_closeout_owner: claim_inspection.status_closeout_owner,
                processing_key,
                processing_queue_name: queue_names.processing_queue_name.clone(),
                processing_deadline_set_name: queue_names.processing_deadline_set_name.clone(),
                ready_queue_name: queue_names.ready_queue_name.clone(),
                dead_letter_queue_name: queue_names.dead_letter_queue_name.clone(),
                ack,
                acked_processing_entries,
                closeout,
                stop_line: MOMENTS_DIARY_WORKER_RUNTIME_STOP_LINE,
            };
            MomentsDiaryWorkerRuntimeDomainSummary {
                domain,
                status: "success_acked".to_string(),
                reason: Some("closeout_executed_and_worker_lease_acked".to_string()),
                queue_names,
                worker_owner_id: worker_owner_id.to_string(),
                max_expired_requeues,
                expired_requeued,
                claimed: true,
                classified: true,
                disposed: true,
                acked: true,
                retried: false,
                dead_lettered: false,
                execution_kind: Some(execution_kind.to_string()),
                success: Some(success),
                disposition: None,
                inspection: Some(inspection),
                error: None,
            }
        }
        Err(closeout_error) => {
            let failure_error = MOMENTS_DIARY_WORKER_CLOSEOUT_FAILURE;
            let failure = match store
                .record_failure(
                    claim.lease,
                    failure_error,
                    Utc::now().timestamp_millis(),
                    MOMENTS_DIARY_WORKER_RETRY_DELAY_MS,
                )
                .await
            {
                Ok(failure) => failure,
                Err(error) => {
                    return MomentsDiaryWorkerRuntimeDomainSummary {
                        domain,
                        status: "error".to_string(),
                        reason: Some("reliable_queue_failure_record_error".to_string()),
                        queue_names,
                        worker_owner_id: worker_owner_id.to_string(),
                        max_expired_requeues,
                        expired_requeued,
                        claimed: true,
                        classified: true,
                        disposed: false,
                        acked: false,
                        retried: false,
                        dead_lettered: false,
                        execution_kind: Some(execution_kind.to_string()),
                        success: None,
                        disposition: None,
                        inspection: Some(inspection),
                        error: Some(error.to_string()),
                    };
                }
            };
            let disposition_label = moments_diary_worker_failure_disposition_label(&failure);
            let disposition = MomentsDiaryWorkerExecutionFoundationDisposition {
                domain,
                task_name,
                execution_kind: execution_kind.to_string(),
                idempotency_key,
                message_id,
                attempts,
                max_attempts,
                status_closeout_owner: claim_inspection.status_closeout_owner,
                processing_key,
                processing_queue_name: queue_names.processing_queue_name.clone(),
                processing_deadline_set_name: queue_names.processing_deadline_set_name.clone(),
                ready_queue_name: queue_names.ready_queue_name.clone(),
                dead_letter_queue_name: queue_names.dead_letter_queue_name.clone(),
                failure_error,
                disposition: disposition_label,
                failure,
                prerequisite_summary,
                stop_line: MOMENTS_DIARY_WORKER_RUNTIME_STOP_LINE,
            };
            MomentsDiaryWorkerRuntimeDomainSummary {
                domain,
                status: disposition_label.to_string(),
                reason: Some(format!(
                    "worker_closeout_failure_recorded: {closeout_error}"
                )),
                queue_names,
                worker_owner_id: worker_owner_id.to_string(),
                max_expired_requeues,
                expired_requeued,
                claimed: true,
                classified: true,
                disposed: true,
                acked: false,
                retried: disposition_label == "retry",
                dead_lettered: disposition_label == "dead_letter",
                execution_kind: Some(execution_kind.to_string()),
                success: None,
                disposition: Some(disposition),
                inspection: Some(inspection),
                error: None,
            }
        }
    }
}

fn build_moments_diary_worker_runtime_iteration_summary(
    iteration: usize,
    moments: MomentsDiaryWorkerRuntimeDomainSummary,
    diary: MomentsDiaryWorkerRuntimeDomainSummary,
) -> MomentsDiaryWorkerRuntimeIterationSummary {
    let expired_requeued = moments.expired_requeued + diary.expired_requeued;
    let claimed = usize::from(moments.claimed) + usize::from(diary.claimed);
    let classified = usize::from(moments.classified) + usize::from(diary.classified);
    let disposed = usize::from(moments.disposed) + usize::from(diary.disposed);
    let acked = usize::from(moments.acked) + usize::from(diary.acked);
    let retried = usize::from(moments.retried) + usize::from(diary.retried);
    let dead_lettered = usize::from(moments.dead_lettered) + usize::from(diary.dead_lettered);
    let failed = usize::from(moments.status == "error") + usize::from(diary.status == "error");
    MomentsDiaryWorkerRuntimeIterationSummary {
        iteration,
        moments,
        diary,
        expired_requeued,
        claimed,
        classified,
        disposed,
        acked,
        retried,
        dead_lettered,
        failed,
        stop_line: MOMENTS_DIARY_WORKER_RUNTIME_STOP_LINE,
    }
}

async fn run_moments_diary_worker_runtime_iteration(
    config: &BackendRuntimeConfig,
    iteration: usize,
    worker_owner_id: &str,
    max_expired_requeues: usize,
) -> Result<MomentsDiaryWorkerRuntimeIterationSummary, BackendRuntimeError> {
    let moments_queue_names = build_moments_diary_configured_reliable_queue_names_for_domain(
        config,
        crate::MOMENTS_WORKER_DOMAIN,
    )?;
    let diary_queue_names = build_moments_diary_configured_reliable_queue_names_for_domain(
        config,
        crate::DIARY_GENERATION_WORKER_DOMAIN,
    )?;
    let moments = run_moments_diary_worker_runtime_domain_once(
        config,
        crate::MOMENTS_WORKER_DOMAIN,
        moments_queue_names,
        worker_owner_id,
        max_expired_requeues,
    )
    .await;
    let diary = run_moments_diary_worker_runtime_domain_once(
        config,
        crate::DIARY_GENERATION_WORKER_DOMAIN,
        diary_queue_names,
        worker_owner_id,
        max_expired_requeues,
    )
    .await;
    Ok(build_moments_diary_worker_runtime_iteration_summary(
        iteration, moments, diary,
    ))
}

fn build_moments_diary_worker_runtime_summary(
    worker_owner_id: String,
    plan: MomentsDiaryWorkerRuntimePlan,
    iteration_summaries: Vec<MomentsDiaryWorkerRuntimeIterationSummary>,
) -> MomentsDiaryWorkerRuntimeSummary {
    let expired_requeued: usize = iteration_summaries
        .iter()
        .map(|summary| summary.expired_requeued)
        .sum();
    let claimed: usize = iteration_summaries
        .iter()
        .map(|summary| summary.claimed)
        .sum();
    let classified: usize = iteration_summaries
        .iter()
        .map(|summary| summary.classified)
        .sum();
    let disposed: usize = iteration_summaries
        .iter()
        .map(|summary| summary.disposed)
        .sum();
    let acked: usize = iteration_summaries
        .iter()
        .map(|summary| summary.acked)
        .sum();
    let retried: usize = iteration_summaries
        .iter()
        .map(|summary| summary.retried)
        .sum();
    let dead_lettered: usize = iteration_summaries
        .iter()
        .map(|summary| summary.dead_lettered)
        .sum();
    let failed: usize = iteration_summaries
        .iter()
        .map(|summary| summary.failed)
        .sum();
    let iterations_completed = iteration_summaries.len();
    let saw_claim = claimed > 0;
    let saw_requeue = expired_requeued > 0;
    let status = if failed > 0 {
        "partial_error"
    } else if dead_lettered > 0 {
        "dead_lettered"
    } else if retried > 0 {
        "retried"
    } else if acked > 0 {
        "success_acked"
    } else if saw_requeue {
        "requeued_expired"
    } else if iterations_completed > 0 {
        "idle"
    } else {
        "skipped"
    };
    let reason = match status {
        "partial_error" => Some("one_or_more_worker_iterations_failed".to_string()),
        "dead_lettered" | "retried" if saw_claim => {
            Some("worker_closeout_failure_recorded".to_string())
        }
        "success_acked" if acked > 0 => {
            Some("closeout_executed_and_worker_lease_acked".to_string())
        }
        "skipped" => Some("no_iterations_executed".to_string()),
        _ => None,
    };
    MomentsDiaryWorkerRuntimeSummary {
        status: status.to_string(),
        reason,
        worker_owner_id,
        worker_enabled: plan.enabled,
        interval_ms: plan.interval_ms,
        max_iterations: plan.max_iterations,
        max_expired_requeues: plan.max_expired_requeues,
        iterations_completed,
        expired_requeued,
        claimed,
        classified,
        disposed,
        acked,
        retried,
        dead_lettered,
        failed,
        iteration_summaries,
        stop_line: MOMENTS_DIARY_WORKER_RUNTIME_STOP_LINE,
    }
}

pub async fn run_moments_diary_worker(
    config: &BackendRuntimeConfig,
) -> Result<MomentsDiaryWorkerRuntimeSummary, BackendRuntimeError> {
    let worker_owner_id = moments_diary_worker_runtime_owner_id()?;
    let plan = build_moments_diary_worker_runtime_plan_from_env()?;
    let mut iteration_summaries = Vec::new();
    loop {
        let iteration = iteration_summaries.len() + 1;
        let summary = run_moments_diary_worker_runtime_iteration(
            config,
            iteration,
            &worker_owner_id,
            plan.max_expired_requeues,
        )
        .await?;
        if summary.failed > 0 {
            return Err(BackendRuntimeError::Worker(format!(
                "moments/diary worker iteration {iteration} failed"
            )));
        }
        iteration_summaries.push(summary);
        if plan
            .max_iterations
            .is_some_and(|max_iterations| iteration_summaries.len() >= max_iterations)
        {
            break;
        }
        tokio::time::sleep(Duration::from_millis(plan.interval_ms)).await;
    }

    Ok(build_moments_diary_worker_runtime_summary(
        worker_owner_id,
        plan,
        iteration_summaries,
    ))
}

async fn run_moments_diary_domain_worker(
    config: &BackendRuntimeConfig,
    domain: &'static str,
    default_owner_id: &'static str,
) -> Result<(), BackendRuntimeError> {
    let worker_owner_id = moments_diary_worker_owner_id_from_env_value(
        std::env::var("BLACKBOX_RUST_WORKER_OWNER_ID").ok(),
        default_owner_id,
    )?;
    let plan = build_moments_diary_worker_runtime_plan_from_env()?;
    let queue_names =
        build_moments_diary_configured_reliable_queue_names_for_domain(config, domain)?;
    let mut iteration = 0usize;
    loop {
        iteration += 1;
        let summary = run_moments_diary_worker_runtime_domain_once(
            config,
            domain,
            queue_names.clone(),
            &worker_owner_id,
            plan.max_expired_requeues,
        )
        .await;
        if summary.status == "error" {
            let reason = summary
                .error
                .or(summary.reason)
                .unwrap_or_else(|| "unknown worker failure".to_string());
            return Err(BackendRuntimeError::Worker(format!(
                "{domain} iteration {iteration} failed: {reason}"
            )));
        }
        if plan
            .max_iterations
            .is_some_and(|max_iterations| iteration >= max_iterations)
        {
            return Ok(());
        }
        tokio::time::sleep(Duration::from_millis(plan.interval_ms)).await;
    }
}

pub async fn run_moments_worker(config: &BackendRuntimeConfig) -> Result<(), BackendRuntimeError> {
    run_moments_diary_domain_worker(
        config,
        crate::MOMENTS_WORKER_DOMAIN,
        "blackbox-rust-moments-worker",
    )
    .await
}

pub async fn run_diary_worker(config: &BackendRuntimeConfig) -> Result<(), BackendRuntimeError> {
    run_moments_diary_domain_worker(
        config,
        crate::DIARY_GENERATION_WORKER_DOMAIN,
        "blackbox-rust-diary-worker",
    )
    .await
}

pub async fn run_backup_worker(config: &BackendRuntimeConfig) -> Result<(), BackendRuntimeError> {
    let service = build_live_backend_runtime_service(config)?;
    let queue = RedisBackupWorkerQueue::new(&config.redis_url, config.backup_queue_name.clone())?;

    loop {
        let _ = queue
            .requeue_one_expired_backup_processing_payload()
            .await?;
        let lease = match queue.dequeue_backup().await? {
            ArtifactWorkerDequeue::Lease(lease) => lease,
            ArtifactWorkerDequeue::Invalid(lease) => {
                queue.dead_letter_invalid_backup(lease).await?;
                continue;
            }
        };
        if let Err(err) = service
            .execute_backup_runtime_live(&lease.envelope.kwargs, &config.storage_path)
            .await
        {
            queue.handle_backup_failure(lease, &err).await?;
        } else {
            queue.ack_backup(lease).await?;
        }
    }
}

pub async fn run_restore_worker(config: &BackendRuntimeConfig) -> Result<(), BackendRuntimeError> {
    let service = build_live_backend_runtime_service(config)?;
    let queue = RedisRestoreWorkerQueue::new(&config.redis_url, config.restore_queue_name.clone())?;

    loop {
        let _ = queue
            .requeue_one_expired_restore_processing_payload()
            .await?;
        let lease = match queue.dequeue_restore().await? {
            ArtifactWorkerDequeue::Lease(lease) => lease,
            ArtifactWorkerDequeue::Invalid(lease) => {
                queue.dead_letter_invalid_restore(lease).await?;
                continue;
            }
        };
        if let Err(err) = service
            .execute_restore_runtime_live(&lease.envelope.kwargs, &config.storage_path)
            .await
        {
            queue.handle_restore_failure(lease, &err).await?;
        } else {
            queue.ack_restore(lease).await?;
        }
    }
}

pub async fn run_maintenance_worker(
    config: &BackendRuntimeConfig,
) -> Result<(), BackendRuntimeError> {
    let pool = PgPoolOptions::new()
        .max_connections(2)
        .connect_lazy(&config.database_url)?;
    let queue = RedisErrorLogCleanupWorkerQueue::new(
        &config.redis_url,
        config.error_log_cleanup_queue_name.clone(),
        config.error_log_cleanup_dead_letter_queue_name.clone(),
    )?;

    loop {
        let _ = queue
            .requeue_one_expired_error_log_cleanup_processing_payload()
            .await?;
        let lease = match queue.dequeue_error_log_cleanup().await? {
            ErrorLogCleanupWorkerDequeue::Lease(lease) => lease,
            ErrorLogCleanupWorkerDequeue::Invalid(lease) => {
                queue.dead_letter_invalid_error_log_cleanup(lease).await?;
                continue;
            }
        };
        if let Err(err) = execute_error_log_cleanup_runtime(&pool, &lease.envelope.kwargs).await {
            queue.handle_error_log_cleanup_failure(lease, &err).await?;
        } else {
            queue.ack_error_log_cleanup(lease).await?;
        }
    }
}

pub async fn run_export_worker(config: &BackendRuntimeConfig) -> Result<(), BackendRuntimeError> {
    let service = build_live_backend_runtime_service(config)?;
    let queue = RedisExportWorkerQueue::new(&config.redis_url, config.export_queue_name.clone())?;

    loop {
        let _ = queue
            .requeue_one_expired_export_processing_payload()
            .await?;
        let lease = match queue.dequeue_export().await? {
            ArtifactWorkerDequeue::Lease(lease) => lease,
            ArtifactWorkerDequeue::Invalid(lease) => {
                queue.dead_letter_invalid_export(lease).await?;
                continue;
            }
        };
        if let Err(err) = service
            .execute_export_runtime_live(&lease.envelope.kwargs, &config.storage_path)
            .await
        {
            queue.handle_export_failure(lease, &err).await?;
        } else {
            queue.ack_export(lease).await?;
        }
    }
}
