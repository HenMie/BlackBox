use async_trait::async_trait;
use chrono::{DateTime, NaiveDate, Utc};
use flate2::Compression;
use flate2::write::GzEncoder;
use std::collections::BTreeSet;
use std::fs;
use std::io::{Cursor, Read};
use std::path::{Path, PathBuf};
use std::sync::Arc;
use std::time::{Duration, Instant};

use blackbox_provider_gateway::{
    ExecutedTextRuntime, Pricing, SqlxTextRuntimeResolver, TextRuntimeGenerationOptions,
    TextRuntimeResolver, TextRuntimeServiceError, execute_text_runtime_with_thinking_mode,
    resolve_text_runtime_request,
};
mod social_backup;
pub(crate) mod text_streaming;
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
    BackupCronLeaseGatedDispatchPlan, BackupCronSchedulePlan,
    build_backup_cron_lease_gated_dispatch_plan, build_backup_cron_schedule_plan,
};
use crate::backup_cron_schedule_key;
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
use crate::reliable_queue_redis::{RedisReliableQueueNames, validate_redis_reliable_queue_names};
use crate::restore_archive::{
    CHAT_BACKUP_FORMAT_VERSION, RestoreHindsightBankArchive, plan_restore_import_from_data_json,
    read_restore_archive_payload, stage_restore_upload_files,
    validate_restore_media_assets_for_user, validate_restore_media_storage_key,
};
use crate::restore_closeout_plan::plan_restore_job_closeout;
use crate::restore_closeout_plan::{RestoreExecutionCloseoutResult, RestoreExecutionEffectsPacket};
use crate::scheduler_lock::{DEFAULT_BACKUP_CRON_LEASE_TTL_MS, target_date_midnight_utc_ms};
use crate::scheduler_lock_redis::RedisSchedulerLeaseStore;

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
    pub presence_penalty: Option<f64>,
    #[serde(default)]
    pub frequency_penalty: Option<f64>,
    #[serde(default)]
    pub seed: Option<u64>,
    #[serde(default)]
    pub top_k: Option<u32>,
    #[serde(default)]
    pub reasoning_effort: Option<String>,
    #[serde(default)]
    pub reasoning_budget: Option<u32>,
    #[serde(default)]
    pub reasoning_enabled: Option<bool>,
    #[serde(default)]
    pub response_format: Option<serde_json::Value>,
    #[serde(default)]
    pub parallel_tool_calls: Option<bool>,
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

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct MomentsDiaryCronSchedulerRuntimePlan {
    pub interval_ms: u64,
    pub max_iterations: Option<usize>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct MomentsDiaryWorkerRuntimePlan {
    pub interval_ms: u64,
    pub max_iterations: Option<usize>,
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
                presence_penalty: request.presence_penalty,
                frequency_penalty: request.frequency_penalty,
                seed: request.seed,
                top_k: request.top_k,
                reasoning_budget: request.reasoning_budget,
                reasoning_enabled: request.reasoning_enabled,
                response_format: request.response_format.as_ref(),
                parallel_tool_calls: request.parallel_tool_calls,
                interleaved_field: None,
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
        let mut snapshot = self.pool.begin().await?;
        sqlx::query("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            .execute(snapshot.as_mut())
            .await?;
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
        .fetch_optional(snapshot.as_mut())
        .await?;

        let mut root = serde_json::Map::new();
        root.insert(
            "chat_format_version".to_string(),
            json!(CHAT_BACKUP_FORMAT_VERSION),
        );
        root.insert("social_format_version".to_string(), json!(1));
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
                .fetch_all(snapshot.as_mut())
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
                .fetch_all(snapshot.as_mut())
                .await?;
        snapshot.commit().await?;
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

    async fn restore_hindsight_bank_archives(
        &self,
        user_id: Uuid,
        bank_archives: Vec<RestoreHindsightBankArchive>,
    ) -> Result<usize, BackendRuntimeError> {
        let pool = &self.pool;
        restore_hindsight_bank_archives_with_lookup(
            self.hindsight.as_ref(),
            user_id,
            bank_archives,
            |character_id| async move {
                sqlx::query_scalar::<_, String>(
                    "SELECT name FROM ai_characters WHERE id = $1 AND user_id = $2 LIMIT 1",
                )
                .bind(character_id)
                .bind(user_id)
                .fetch_optional(pool)
                .await
                .map_err(BackendRuntimeError::from)
            },
        )
        .await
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
            validate_restore_media_assets_for_user(data_json, user_id)
                .map_err(restore_archive_inspection_error)?;
            validate_restore_hindsight_character_references(
                data_json,
                &payload.hindsight_bank_archives,
            )?;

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

            self.restore_hindsight_bank_archives(user_id, payload.hindsight_bank_archives)
                .await?;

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
                warnings: vec![social_backup::RESTORE_WARNING.to_string()],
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
              completion_tokens, total_tokens, estimated_cost, effective_config, has_split_cache_tokens)
             VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13,
                     $14, TRUE)
             RETURNING id, conversation_id, provider, model, task_type,
                       prompt_tokens, cache_write_prompt_tokens, cache_read_prompt_tokens,
                       completion_tokens, total_tokens, effective_config, has_split_cache_tokens",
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
    .bind(&usage.effective_config)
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
        "async_jobs",
        "social_generation_tasks",
        "social_generation_requests",
        "social_generation_attempts",
        "social_generation_outbox",
        "social_schedule_occurrences",
        "social_schedule_state",
        "social_memory_jobs",
        "bark_notification_deliveries",
    ]
}

fn build_export_table_query(table_name: &str) -> String {
    match table_name {
        "async_jobs" => "SELECT row_to_json(j) AS payload FROM async_jobs j JOIN social_generation_tasks t ON t.job_id=j.id AND t.user_id=j.user_id WHERE j.user_id=$1".to_string(),
        "social_generation_attempts" | "social_generation_outbox" => format!("SELECT row_to_json(r) AS payload FROM {table_name} r JOIN social_generation_tasks t ON t.job_id=r.job_id WHERE t.user_id=$1"),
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
        "async_jobs",
        "social_generation_tasks",
        "social_generation_requests",
        "social_generation_attempts",
        "social_schedule_occurrences",
        "social_schedule_state",
        "social_memory_jobs",
        "bark_notification_deliveries",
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
                | "social_generation_attempts"
        ) {
            row.insert("user_id".to_string(), Value::String(user_id.to_string()));
        }
        match table_name {
            "media_assets" => {
                let storage_key =
                    row.get("storage_key")
                        .and_then(Value::as_str)
                        .ok_or_else(|| {
                            BackendRuntimeError::InvalidInput(
                                "media_assets.storage_key must be a string".to_string(),
                            )
                        })?;
                validate_restore_media_storage_key(user_id, storage_key)
                    .map_err(restore_archive_inspection_error)?;
            }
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
    social_backup::restore_rows(table_name, rows, data_json, user_id)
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

fn validate_restore_hindsight_character_references(
    data_json: &JsonMap<String, Value>,
    bank_archives: &[RestoreHindsightBankArchive],
) -> Result<(), BackendRuntimeError> {
    if bank_archives.is_empty() {
        return Ok(());
    }
    let character_ids: BTreeSet<Uuid> = data_json
        .get("ai_characters")
        .and_then(Value::as_array)
        .into_iter()
        .flatten()
        .filter_map(Value::as_object)
        .filter_map(|row| row.get("id").and_then(Value::as_str))
        .filter_map(|raw| Uuid::parse_str(raw).ok())
        .collect();
    for bank_archive in bank_archives {
        if !character_ids.contains(&bank_archive.character_id) {
            return Err(BackendRuntimeError::InvalidInput(format!(
                "Hindsight backup references missing character {}",
                bank_archive.character_id
            )));
        }
    }
    Ok(())
}

async fn restore_hindsight_bank_archives_with_lookup<F, Fut>(
    hindsight: &dyn HindsightPort,
    user_id: Uuid,
    bank_archives: Vec<RestoreHindsightBankArchive>,
    mut resolve_character_name: F,
) -> Result<usize, BackendRuntimeError>
where
    F: FnMut(Uuid) -> Fut,
    Fut: std::future::Future<Output = Result<Option<String>, BackendRuntimeError>>,
{
    let mut restored_count = 0usize;
    for bank_archive in bank_archives {
        let character_id = bank_archive.character_id;
        let character_name = resolve_character_name(character_id).await?.ok_or_else(|| {
            BackendRuntimeError::InvalidInput(format!(
                "Hindsight backup references missing character {character_id}"
            ))
        })?;
        let bank_id = memory_bank_id(user_id, character_id);
        hindsight
            .bank_request(
                reqwest::Method::PUT,
                &bank_id,
                &[],
                &[],
                Some(json!({ "name": character_name })),
            )
            .await
            .inspect_err(|err| {
                eprintln!(
                    "Hindsight bank upsert failed during restore for user {user_id} character {character_id} (bank {bank_id}): {err}"
                );
            })?;
        hindsight
            .import_bank_archive(&bank_id, bank_archive.archive)
            .await
            .inspect_err(|err| {
                eprintln!(
                    "Hindsight bank archive import failed during restore for user {user_id} character {character_id} (bank {bank_id}): {err}"
                );
            })?;
        restored_count += 1;
    }
    Ok(restored_count)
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
    // Delete side-effect metadata before parent jobs/content; restore imports a clean,
    // account-scoped history and never carries active leases across the boundary.
    for query in [
        "DELETE FROM bark_notification_deliveries WHERE user_id = $1",
        "DELETE FROM social_memory_jobs WHERE user_id = $1",
        "DELETE FROM social_schedule_state WHERE user_id = $1",
        "DELETE FROM social_schedule_occurrences WHERE user_id = $1",
        "DELETE FROM social_generation_attempts WHERE job_id IN (SELECT id FROM async_jobs WHERE user_id = $1)",
        "DELETE FROM social_generation_outbox WHERE job_id IN (SELECT id FROM async_jobs WHERE user_id = $1)",
        "DELETE FROM social_generation_requests WHERE user_id = $1",
        "DELETE FROM social_generation_tasks WHERE user_id = $1",
        "DELETE FROM async_jobs WHERE user_id = $1 AND job_type LIKE 'social_%'",
    ] {
        sqlx::query(query)
            .bind(user_id)
            .execute(tx.as_mut())
            .await?;
    }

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
            validate_restore_media_assets_for_user(data_json, request.user_id)
                .map_err(restore_archive_inspection_error)?;
            validate_restore_hindsight_character_references(
                data_json,
                &payload.hindsight_bank_archives,
            )?;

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

            self.restore_hindsight_bank_archives(request.user_id, payload.hindsight_bank_archives)
                .await?;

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
                warnings: vec![social_backup::RESTORE_WARNING.to_string()],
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

fn build_live_backend_runtime_service_with_pool(
    config: &BackendRuntimeConfig,
    pool: PgPool,
) -> Result<LiveBackendRuntimeService, BackendRuntimeError> {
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

pub fn build_live_backend_runtime_service(
    config: &BackendRuntimeConfig,
) -> Result<LiveBackendRuntimeService, BackendRuntimeError> {
    let pool = PgPoolOptions::new()
        .max_connections(5)
        .connect_lazy(&config.database_url)?;
    build_live_backend_runtime_service_with_pool(config, pool)
}

fn backup_cron_scheduler_target_date_from_env_value(
    raw_target_date: Option<String>,
    now: DateTime<Utc>,
) -> Result<String, BackendRuntimeError> {
    match raw_target_date {
        Some(value) if !value.trim().is_empty() => validate_backup_target_date(&value),
        _ => Ok(now.date_naive().format("%Y-%m-%d").to_string()),
    }
}

fn backup_cron_scheduler_target_date(now: DateTime<Utc>) -> Result<String, BackendRuntimeError> {
    backup_cron_scheduler_target_date_from_env_value(
        std::env::var("RUST_BACKUP_CRON_TARGET_DATE").ok(),
        now,
    )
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

fn backup_cron_scheduler_lease_ttl_ms_from_env_value(
    raw_ttl_ms: Option<String>,
) -> Result<i64, BackendRuntimeError> {
    cron_scheduler_lease_ttl_ms_from_env_value(
        raw_ttl_ms,
        DEFAULT_BACKUP_CRON_LEASE_TTL_MS,
        "RUST_BACKUP_CRON_LEASE_TTL_MS",
        "backup cron",
    )
}

fn backup_cron_scheduler_lease_ttl_ms() -> Result<i64, BackendRuntimeError> {
    backup_cron_scheduler_lease_ttl_ms_from_env_value(
        std::env::var("RUST_BACKUP_CRON_LEASE_TTL_MS").ok(),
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

struct BackupCronSchedulerResources {
    pool: PgPool,
    lease_store: RedisSchedulerLeaseStore,
    service: tokio::sync::OnceCell<LiveBackendRuntimeService>,
}

impl BackupCronSchedulerResources {
    fn new(config: &BackendRuntimeConfig) -> Result<Self, BackendRuntimeError> {
        let pool = PgPoolOptions::new()
            .max_connections(5)
            .connect_lazy(&config.database_url)?;
        let lease_store = RedisSchedulerLeaseStore::new(&config.redis_url).map_err(|error| {
            BackendRuntimeError::InvalidInput(format!(
                "backup cron scheduler lock store failed: {error}"
            ))
        })?;
        Ok(Self {
            pool,
            lease_store,
            service: tokio::sync::OnceCell::new(),
        })
    }

    async fn service(
        &self,
        config: &BackendRuntimeConfig,
    ) -> Result<&LiveBackendRuntimeService, BackendRuntimeError> {
        self.service
            .get_or_try_init(|| async {
                build_live_backend_runtime_service_with_pool(config, self.pool.clone())
            })
            .await
    }

    async fn close(self) {
        drop(self.service);
        self.pool.close().await;
    }
}

fn build_backup_cron_daily_schedule_plan(
    active_user_ids: impl IntoIterator<Item = Uuid>,
    raw_target_date: &str,
    scheduler_owner_id: impl Into<String>,
    lease_ttl_ms: i64,
) -> Result<BackupCronSchedulePlan, BackendRuntimeError> {
    let target_date = validate_backup_target_date(raw_target_date)?;
    let run_at_epoch_ms = target_date_midnight_utc_ms(&target_date).ok_or_else(|| {
        BackendRuntimeError::InvalidInput(format!(
            "backup cron target_date out of supported range: {target_date}"
        ))
    })?;
    build_backup_cron_schedule_plan(
        active_user_ids,
        target_date,
        scheduler_owner_id,
        run_at_epoch_ms,
        lease_ttl_ms,
    )
    .map_err(|error| {
        BackendRuntimeError::InvalidInput(format!("backup cron schedule plan failed: {error:?}"))
    })
}

#[derive(Debug)]
struct BackupCronSchedulerRuntimeAccumulator {
    retain_summaries: bool,
    iterations_completed: usize,
    dispatched: usize,
    failed: usize,
    saw_partial_error: bool,
    saw_skipped: bool,
    all_duplicate_suppressed: bool,
    iteration_summaries: Vec<BackupCronSchedulerOnceSummary>,
}

impl BackupCronSchedulerRuntimeAccumulator {
    fn for_plan(plan: &BackupCronSchedulerRuntimePlan) -> Self {
        Self {
            retain_summaries: plan.max_iterations.is_some(),
            iterations_completed: 0,
            dispatched: 0,
            failed: 0,
            saw_partial_error: false,
            saw_skipped: false,
            all_duplicate_suppressed: true,
            iteration_summaries: Vec::new(),
        }
    }

    fn record(&mut self, summary: BackupCronSchedulerOnceSummary) {
        self.iterations_completed = self.iterations_completed.saturating_add(1);
        self.dispatched = self.dispatched.saturating_add(summary.dispatched);
        self.failed = self.failed.saturating_add(summary.failed);
        if summary.status == "partial_error" {
            self.saw_partial_error = true;
        }
        if summary.status == "skipped" {
            self.saw_skipped = true;
        }
        if summary.status != "duplicate_suppressed" {
            self.all_duplicate_suppressed = false;
        }
        if self.retain_summaries {
            self.iteration_summaries.push(summary);
        }
    }

    fn iterations_completed(&self) -> usize {
        self.iterations_completed
    }

    #[cfg(test)]
    fn retained_summary_count(&self) -> usize {
        self.iteration_summaries.len()
    }

    #[cfg(test)]
    fn retained_summary_capacity(&self) -> usize {
        self.iteration_summaries.capacity()
    }

    fn into_summary(
        self,
        plan: BackupCronSchedulerRuntimePlan,
    ) -> BackupCronSchedulerRuntimeSummary {
        let status = if self.saw_partial_error || self.failed > 0 {
            "partial_error"
        } else if self.dispatched > 0 {
            "ran"
        } else if self.saw_skipped {
            "partial_skipped"
        } else if self.iterations_completed > 0 && self.all_duplicate_suppressed {
            "duplicate_suppressed"
        } else if self.iterations_completed > 0 {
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
            iterations_completed: self.iterations_completed,
            dispatched: self.dispatched,
            failed: self.failed,
            iteration_summaries: self.iteration_summaries,
            stop_line: BACKUP_CRON_SCHEDULER_RUNTIME_STOP_LINE,
        }
    }
}

async fn drive_backup_cron_scheduler_loop_with_accumulator<RunOnce, RunOnceFut, Sleep, SleepFut>(
    plan: &BackupCronSchedulerRuntimePlan,
    accumulator: &mut BackupCronSchedulerRuntimeAccumulator,
    mut run_once: RunOnce,
    mut sleep: Sleep,
) -> Result<(), BackendRuntimeError>
where
    RunOnce: FnMut() -> RunOnceFut,
    RunOnceFut:
        std::future::Future<Output = Result<BackupCronSchedulerOnceSummary, BackendRuntimeError>>,
    Sleep: FnMut(Duration) -> SleepFut,
    SleepFut: std::future::Future<Output = ()>,
{
    loop {
        let iteration = run_once().await?;
        accumulator.record(iteration);
        if plan
            .max_iterations
            .is_some_and(|max_iterations| accumulator.iterations_completed() >= max_iterations)
        {
            return Ok(());
        }
        sleep(Duration::from_millis(plan.interval_ms)).await;
    }
}

async fn drive_backup_cron_scheduler_loop<RunOnce, RunOnceFut, Sleep, SleepFut>(
    plan: BackupCronSchedulerRuntimePlan,
    run_once: RunOnce,
    sleep: Sleep,
) -> Result<BackupCronSchedulerRuntimeSummary, BackendRuntimeError>
where
    RunOnce: FnMut() -> RunOnceFut,
    RunOnceFut:
        std::future::Future<Output = Result<BackupCronSchedulerOnceSummary, BackendRuntimeError>>,
    Sleep: FnMut(Duration) -> SleepFut,
    SleepFut: std::future::Future<Output = ()>,
{
    let mut accumulator = BackupCronSchedulerRuntimeAccumulator::for_plan(&plan);
    drive_backup_cron_scheduler_loop_with_accumulator(&plan, &mut accumulator, run_once, sleep)
        .await?;
    Ok(accumulator.into_summary(plan))
}

async fn run_backup_cron_scheduler_once_with_resources(
    config: &BackendRuntimeConfig,
    resources: &BackupCronSchedulerResources,
    now: DateTime<Utc>,
) -> Result<BackupCronSchedulerOnceSummary, BackendRuntimeError> {
    let target_date = backup_cron_scheduler_target_date(now)?;
    let schedule_key = backup_cron_schedule_key(&target_date);
    let scheduler_owner_id = backup_cron_scheduler_owner_id()?;
    let lease_ttl_ms = backup_cron_scheduler_lease_ttl_ms()?;
    let active_user_ids = load_active_backup_cron_user_ids(&resources.pool).await?;
    let schedule_plan = build_backup_cron_daily_schedule_plan(
        active_user_ids,
        &target_date,
        scheduler_owner_id.clone(),
        lease_ttl_ms,
    )?;

    let now_epoch_ms = now.timestamp_millis();
    let lease_decision = resources
        .lease_store
        .acquire_or_suppress_duplicate(schedule_plan.lease_request.clone(), now_epoch_ms)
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

    let service = resources.service(config).await?;
    let dispatch_results = dispatch_backup_cron_candidate_starts(service, &dispatch_plan).await;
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

pub async fn run_backup_cron_scheduler_once(
    config: &BackendRuntimeConfig,
) -> Result<BackupCronSchedulerOnceSummary, BackendRuntimeError> {
    let resources = BackupCronSchedulerResources::new(config)?;
    let result =
        run_backup_cron_scheduler_once_with_resources(config, &resources, Utc::now()).await;
    resources.close().await;
    result
}

pub async fn run_backup_cron_scheduler(
    config: &BackendRuntimeConfig,
) -> Result<BackupCronSchedulerRuntimeSummary, BackendRuntimeError> {
    let plan = build_backup_cron_scheduler_runtime_plan_from_env()?;
    let resources = BackupCronSchedulerResources::new(config)?;
    let loop_result = drive_backup_cron_scheduler_loop(
        plan,
        || run_backup_cron_scheduler_once_with_resources(config, &resources, Utc::now()),
        tokio::time::sleep,
    )
    .await;
    resources.close().await;
    loop_result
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
    })
}

pub fn build_moments_diary_worker_runtime_plan_from_env()
-> Result<MomentsDiaryWorkerRuntimePlan, BackendRuntimeError> {
    Ok(MomentsDiaryWorkerRuntimePlan {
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
    })
}

async fn run_moments_diary_domain_worker(
    config: &BackendRuntimeConfig,
    social_kind: crate::social_tasks::SocialTaskKind,
) -> Result<(), BackendRuntimeError> {
    let plan = build_moments_diary_worker_runtime_plan_from_env()?;
    let state = crate::app::build_app_state_from_config(config)?;
    let mut cadence =
        crate::social_worker::WorkerCadence::new(Duration::from_millis(plan.interval_ms));
    let mut iteration = 0usize;
    loop {
        iteration += 1;
        let consumed = crate::social_worker::run_once(config, &state, social_kind, &mut cadence)
            .await
            .map_err(|error| {
                BackendRuntimeError::Worker(format!(
                    "Social task execution failed: {}",
                    error.detail
                ))
            })?;
        if plan
            .max_iterations
            .is_some_and(|max_iterations| iteration >= max_iterations)
        {
            return Ok(());
        }
        if !consumed {
            let wait = cadence.idle_wait(Instant::now());
            if !wait.is_zero()
                && let Err(error) =
                    crate::social_worker::wait_and_consume_once(config, &state, social_kind, wait)
                        .await
            {
                if error.status == axum::http::StatusCode::SERVICE_UNAVAILABLE {
                    eprintln!(
                        "social worker ({}) idle BRPOP unavailable, falling back to brief sleep: {}",
                        social_kind.as_str(),
                        error.detail
                    );
                    tokio::time::sleep(wait.min(Duration::from_secs(1))).await;
                } else {
                    return Err(BackendRuntimeError::Worker(format!(
                        "Social task execution failed: {}",
                        error.detail
                    )));
                }
            }
        }
    }
}

pub async fn run_moments_worker(config: &BackendRuntimeConfig) -> Result<(), BackendRuntimeError> {
    run_moments_diary_domain_worker(config, crate::social_tasks::SocialTaskKind::Moment).await
}

pub async fn run_diary_worker(config: &BackendRuntimeConfig) -> Result<(), BackendRuntimeError> {
    run_moments_diary_domain_worker(config, crate::social_tasks::SocialTaskKind::Diary).await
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

#[cfg(test)]
mod tests {
    use std::collections::HashMap;
    use std::fs;
    use std::path::{Path, PathBuf};
    use std::sync::{Arc, Mutex};
    use std::time::Duration;

    use async_trait::async_trait;
    use axum::{
        Json, Router,
        body::to_bytes,
        extract::{Path as AxumPath, Query, State},
        http::StatusCode,
        routing::{get, post, put},
    };
    use chrono::{DateTime, Utc};
    use reqwest::Method;
    use serde_json::{Map as JsonMap, Value, json};
    use tokio::net::TcpListener;
    use uuid::Uuid;

    use super::{
        BACKUP_CRON_SCHEDULER_ONCE_STOP_LINE, BACKUP_CRON_SCHEDULER_RUNTIME_STOP_LINE,
        BackendRuntimeError, BackupCronSchedulerOnceSummary, BackupCronSchedulerRuntimeAccumulator,
        BackupCronSchedulerRuntimePlan, HindsightBankArchive,
        backup_cron_scheduler_lease_ttl_ms_from_env_value,
        backup_cron_scheduler_target_date_from_env_value, build_backup_cron_daily_schedule_plan,
        drive_backup_cron_scheduler_loop, drive_backup_cron_scheduler_loop_with_accumulator,
        normalize_restore_import_rows, restore_hindsight_bank_archives_with_lookup,
        restore_rows_for_table, validate_restore_hindsight_character_references,
        write_storage_archive_with_hindsight,
    };
    use crate::backup_cron_schedule::build_backup_cron_lease_gated_dispatch_plan;
    use crate::hindsight::{HindsightError, HindsightPort, HttpHindsightClient, memory_bank_id};
    use crate::restore_archive::{
        CHAT_BACKUP_FORMAT_VERSION, RestoreHindsightBankArchive, read_restore_archive_payload,
    };
    use crate::scheduler_lock::{
        DAILY_SCHEDULER_LEASE_MIN_TTL_MS, DEFAULT_BACKUP_CRON_LEASE_TTL_MS, SchedulerLeaseDecision,
        SchedulerLeaseObservation, SchedulerLeaseRequest, decide_scheduler_lease,
        scheduler_lock_key, target_date_midnight_utc_ms,
    };

    #[derive(Default)]
    struct InMemoryLeaseStore {
        entries: HashMap<String, SchedulerLeaseObservation>,
    }

    impl InMemoryLeaseStore {
        fn acquire_or_suppress(
            &mut self,
            request: SchedulerLeaseRequest,
            now_epoch_ms: i64,
        ) -> SchedulerLeaseDecision {
            let lock_key = scheduler_lock_key(
                &request.domain,
                &request.schedule_key,
                request.run_at_epoch_ms,
            );
            let existing = self
                .entries
                .get(&lock_key)
                .filter(|observation| observation.expires_at_epoch_ms > now_epoch_ms)
                .cloned();
            let decision = decide_scheduler_lease(request, existing, now_epoch_ms);
            if let SchedulerLeaseDecision::Acquired { lease } = &decision {
                self.entries.insert(
                    lease.lock_key.clone(),
                    SchedulerLeaseObservation {
                        lock_key: lease.lock_key.clone(),
                        owner_id: lease.owner_id.clone(),
                        expires_at_epoch_ms: lease.expires_at_epoch_ms,
                    },
                );
            }
            decision
        }
    }

    fn utc_ts(rfc3339: &str) -> DateTime<Utc> {
        DateTime::parse_from_rfc3339(rfc3339)
            .expect("valid rfc3339 timestamp")
            .with_timezone(&Utc)
    }

    fn sample_backup_once_summary(
        status: &str,
        dispatched: usize,
        failed: usize,
    ) -> BackupCronSchedulerOnceSummary {
        BackupCronSchedulerOnceSummary {
            status: status.to_string(),
            reason: (status == "duplicate_suppressed")
                .then(|| "scheduler_lease_not_acquired".to_string()),
            target_date: "2026-05-14".to_string(),
            schedule_key: "backup:2026-05-14".to_string(),
            scheduler_owner_id: "scheduler-test".to_string(),
            active_user_count: 2,
            dispatch_allowed: status != "duplicate_suppressed",
            dispatched,
            failed,
            lease_decision: None,
            dispatch_results: vec![],
            stop_line: BACKUP_CRON_SCHEDULER_ONCE_STOP_LINE,
        }
    }

    fn media_asset_row(storage_key: Value) -> Value {
        json!({
            "id": "00000000-0000-0000-0000-000000000951",
            "user_id": "00000000-0000-0000-0000-000000000999",
            "filename": "photo.png",
            "storage_key": storage_key,
            "mime_type": "image/png",
            "file_size": 128,
            "checksum": "deadbeef"
        })
    }

    #[test]
    fn normalize_restore_import_storage_key_allows_owned_upload_path() {
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000921").expect("uuid");
        let valid_key = format!("uploads/{user_id}/2026/04/abcd1234_photo.png");
        let mut rows = vec![media_asset_row(json!(valid_key))];

        normalize_restore_import_rows("media_assets", &mut rows, None, user_id)
            .expect("valid same-user storage_key should normalize cleanly");

        assert_eq!(rows[0]["user_id"], json!(user_id.to_string()));
        assert_eq!(rows[0]["storage_key"], json!(valid_key));
    }

    #[test]
    fn normalize_restore_import_storage_key_rejects_crafted_paths() {
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000921").expect("uuid");
        let other_user = Uuid::parse_str("00000000-0000-0000-0000-000000000922").expect("uuid");

        let crafted_keys = [
            json!(format!("uploads/{other_user}/secret.png")),
            json!(format!("uploads/{other_user}/2026/04/abcd1234_secret.png")),
            json!("backups/1/dump.tar.gz"),
            json!(format!("backups/{user_id}/2026-04-01.tar.gz")),
            json!(format!("exports/{user_id}/export.tar.gz")),
            json!("../etc/passwd"),
            json!("/etc/passwd"),
            json!(format!("uploads/{user_id}/2026/04/..\\evil.png")),
            json!(format!("uploads/{user_id}/2026/04/bad\0name.png")),
            json!(format!("uploads/{user_id}/2026/04/.")),
            Value::Null,
        ];

        for crafted in crafted_keys {
            let mut rows = vec![media_asset_row(crafted.clone())];
            let err = normalize_restore_import_rows("media_assets", &mut rows, None, user_id)
                .expect_err(&format!(
                    "normalization must reject crafted storage_key: {crafted}"
                ));
            assert!(matches!(err, BackendRuntimeError::InvalidInput(_)));

            let mut archive = JsonMap::new();
            archive.insert(
                "media_assets".to_string(),
                Value::Array(vec![media_asset_row(crafted.clone())]),
            );
            let err = restore_rows_for_table(&archive, "media_assets", None, user_id).expect_err(
                &format!("restore_rows_for_table must reject crafted storage_key: {crafted}"),
            );
            assert!(matches!(err, BackendRuntimeError::InvalidInput(_)));
        }
    }

    #[test]
    fn backup_cron_daily_schedule_lock_is_deterministic_across_same_utc_day_and_suppresses_duplicates()
     {
        let users = vec![
            Uuid::parse_str("00000000-0000-0000-0000-000000000101").expect("uuid"),
            Uuid::parse_str("00000000-0000-0000-0000-000000000102").expect("uuid"),
        ];
        let ttl_ms = backup_cron_scheduler_lease_ttl_ms_from_env_value(None)
            .expect("default backup cron lease ttl should resolve");
        let expected_midnight =
            target_date_midnight_utc_ms("2026-05-14").expect("valid target date");
        let expected_lock_key =
            format!("rust:scheduler-lock:backup_cron:backup-2026-05-14:{expected_midnight}");

        let mut lease_store = InMemoryLeaseStore::default();

        // First tick right after midnight UTC acquires the daily lock and allows dispatch.
        let tick1_now = utc_ts("2026-05-14T00:00:01.123Z");
        let tick1_date = backup_cron_scheduler_target_date_from_env_value(None, tick1_now)
            .expect("target date should resolve");
        let tick1_plan = build_backup_cron_daily_schedule_plan(
            users.clone(),
            &tick1_date,
            "scheduler-replica-a",
            ttl_ms,
        )
        .expect("tick 1 schedule plan should build");
        assert_eq!(tick1_plan.lease_request.run_at_epoch_ms, expected_midnight);
        assert_eq!(
            scheduler_lock_key(
                &tick1_plan.lease_request.domain,
                &tick1_plan.lease_request.schedule_key,
                tick1_plan.lease_request.run_at_epoch_ms,
            ),
            expected_lock_key
        );

        let tick1_decision = lease_store.acquire_or_suppress(
            tick1_plan.lease_request.clone(),
            tick1_now.timestamp_millis(),
        );
        let tick1_dispatch =
            build_backup_cron_lease_gated_dispatch_plan(&tick1_plan, tick1_decision)
                .expect("tick 1 dispatch plan");
        assert!(tick1_dispatch.dispatch_allowed);
        assert_eq!(tick1_dispatch.starts.len(), 2);

        // Subsequent ticks at different millisecond timestamps on the same UTC date —
        // including 60s later, 20m later (beyond old 15m TTL), and 23:59:59.999Z —
        // must map to the EXACT same lock key and be duplicate_suppressed.
        for (timestamp, owner) in [
            ("2026-05-14T00:01:01.456Z", "scheduler-replica-a"),
            ("2026-05-14T00:01:01.457Z", "scheduler-replica-b"),
            ("2026-05-14T00:20:00.000Z", "scheduler-replica-a"),
            ("2026-05-14T23:59:59.999Z", "scheduler-replica-b"),
        ] {
            let now = utc_ts(timestamp);
            let target_date = backup_cron_scheduler_target_date_from_env_value(None, now)
                .expect("target date should resolve");
            let plan =
                build_backup_cron_daily_schedule_plan(users.clone(), &target_date, owner, ttl_ms)
                    .expect("subsequent schedule plan should build");
            let lock_key = scheduler_lock_key(
                &plan.lease_request.domain,
                &plan.lease_request.schedule_key,
                plan.lease_request.run_at_epoch_ms,
            );
            assert_eq!(
                lock_key, expected_lock_key,
                "tick at {timestamp} must map to the exact same daily lock key"
            );

            let decision =
                lease_store.acquire_or_suppress(plan.lease_request.clone(), now.timestamp_millis());
            assert!(
                matches!(
                    decision,
                    SchedulerLeaseDecision::DuplicateSuppressed {
                        ref lock_key,
                        ref current_owner_id,
                        ..
                    } if lock_key == &expected_lock_key && current_owner_id == "scheduler-replica-a"
                ),
                "tick at {timestamp} must be duplicate_suppressed, got {decision:?}"
            );
            let dispatch = build_backup_cron_lease_gated_dispatch_plan(&plan, decision)
                .expect("duplicate dispatch plan");
            assert!(!dispatch.dispatch_allowed);
            assert!(dispatch.starts.is_empty());
        }
    }

    #[test]
    fn backup_cron_daily_schedule_lock_uses_distinct_key_on_next_utc_date() {
        let users = vec![Uuid::parse_str("00000000-0000-0000-0000-000000000201").expect("uuid")];
        let ttl_ms = backup_cron_scheduler_lease_ttl_ms_from_env_value(None)
            .expect("default backup cron lease ttl should resolve");
        let mut lease_store = InMemoryLeaseStore::default();

        let day1_now = utc_ts("2026-05-14T23:55:00.000Z");
        let day1_date = backup_cron_scheduler_target_date_from_env_value(None, day1_now)
            .expect("day 1 target date");
        let day1_plan =
            build_backup_cron_daily_schedule_plan(users.clone(), &day1_date, "scheduler-a", ttl_ms)
                .expect("day 1 plan");
        let day1_lock_key = scheduler_lock_key(
            &day1_plan.lease_request.domain,
            &day1_plan.lease_request.schedule_key,
            day1_plan.lease_request.run_at_epoch_ms,
        );
        let day1_decision = lease_store
            .acquire_or_suppress(day1_plan.lease_request.clone(), day1_now.timestamp_millis());
        assert!(matches!(
            day1_decision,
            SchedulerLeaseDecision::Acquired { .. }
        ));

        // 6 minutes later, UTC date rolls over to 2026-05-15 while day 1's 25h lease is still active.
        let day2_now = utc_ts("2026-05-15T00:01:00.000Z");
        let day2_date = backup_cron_scheduler_target_date_from_env_value(None, day2_now)
            .expect("day 2 target date");
        let day2_plan =
            build_backup_cron_daily_schedule_plan(users, &day2_date, "scheduler-a", ttl_ms)
                .expect("day 2 plan");
        let day2_lock_key = scheduler_lock_key(
            &day2_plan.lease_request.domain,
            &day2_plan.lease_request.schedule_key,
            day2_plan.lease_request.run_at_epoch_ms,
        );
        assert_ne!(day1_lock_key, day2_lock_key);

        let day2_decision = lease_store
            .acquire_or_suppress(day2_plan.lease_request.clone(), day2_now.timestamp_millis());
        let day2_dispatch = build_backup_cron_lease_gated_dispatch_plan(&day2_plan, day2_decision)
            .expect("day 2 dispatch plan");
        assert!(day2_dispatch.dispatch_allowed);
        assert_eq!(day2_dispatch.starts.len(), 1);
    }

    #[test]
    fn backup_cron_default_lease_ttl_is_at_least_24_hours_and_validates_overrides() {
        let default_ttl = backup_cron_scheduler_lease_ttl_ms_from_env_value(None)
            .expect("unset env should use default ttl");
        let blank_ttl = backup_cron_scheduler_lease_ttl_ms_from_env_value(Some("   ".to_string()))
            .expect("blank env should use default ttl");
        assert_eq!(default_ttl, DEFAULT_BACKUP_CRON_LEASE_TTL_MS);
        assert_eq!(blank_ttl, DEFAULT_BACKUP_CRON_LEASE_TTL_MS);
        assert!(default_ttl >= DAILY_SCHEDULER_LEASE_MIN_TTL_MS);
        assert!(default_ttl >= 86_400_000);

        assert_eq!(
            backup_cron_scheduler_lease_ttl_ms_from_env_value(Some("120000".to_string()))
                .expect("valid override should parse"),
            120_000
        );
        for invalid in ["0", "-100", " 1000 ", "not-a-number"] {
            let err = backup_cron_scheduler_lease_ttl_ms_from_env_value(Some(invalid.to_string()))
                .expect_err(&format!("invalid ttl should fail: {invalid:?}"));
            assert!(matches!(err, BackendRuntimeError::InvalidInput(_)));
        }

        // Invalid explicit target date override is rejected before acquiring any lock.
        let now = utc_ts("2026-05-14T12:00:00Z");
        for invalid_date in ["2026-02-30", " 2026-05-14 ", "not-a-date"] {
            let err = backup_cron_scheduler_target_date_from_env_value(
                Some(invalid_date.to_string()),
                now,
            )
            .expect_err(&format!(
                "invalid target_date should fail: {invalid_date:?}"
            ));
            assert!(matches!(err, BackendRuntimeError::InvalidInput(_)));
        }
    }

    #[tokio::test]
    async fn backup_cron_scheduler_daemon_mode_does_not_retain_unbounded_iteration_summaries() {
        let plan = BackupCronSchedulerRuntimePlan {
            enabled: true,
            interval_ms: 60_000,
            max_iterations: None,
            stop_line: BACKUP_CRON_SCHEDULER_RUNTIME_STOP_LINE,
        };
        let mut accumulator = BackupCronSchedulerRuntimeAccumulator::for_plan(&plan);
        let mut ticks_seen = 0usize;
        let mut sleep_calls = 0usize;

        let err = drive_backup_cron_scheduler_loop_with_accumulator(
            &plan,
            &mut accumulator,
            || {
                ticks_seen += 1;
                async move {
                    if ticks_seen > 1_500 {
                        return Err(BackendRuntimeError::Worker(
                            "stop_daemon_test_sentinel".to_string(),
                        ));
                    }
                    if ticks_seen == 1 {
                        Ok(sample_backup_once_summary("ok", 3, 0))
                    } else {
                        Ok(sample_backup_once_summary("duplicate_suppressed", 0, 0))
                    }
                }
            },
            |_duration: Duration| {
                sleep_calls += 1;
                async {}
            },
        )
        .await
        .expect_err("sentinel error should stop unbounded daemon loop test");

        assert!(matches!(err, BackendRuntimeError::Worker(_)));
        assert_eq!(accumulator.iterations_completed(), 1_500);
        assert_eq!(sleep_calls, 1_500);
        assert_eq!(accumulator.retained_summary_count(), 0);
        assert_eq!(accumulator.retained_summary_capacity(), 0);

        let summary = accumulator.into_summary(plan);
        assert_eq!(summary.status, "ran");
        assert_eq!(summary.iterations_completed, 1_500);
        assert_eq!(summary.dispatched, 3);
        assert_eq!(summary.failed, 0);
        assert!(summary.iteration_summaries.is_empty());
    }

    #[tokio::test]
    async fn backup_cron_scheduler_bounded_mode_retains_iteration_summaries_and_stops_at_limit() {
        let plan = BackupCronSchedulerRuntimePlan {
            enabled: true,
            interval_ms: 60_000,
            max_iterations: Some(3),
            stop_line: BACKUP_CRON_SCHEDULER_RUNTIME_STOP_LINE,
        };
        let mut tick = 0usize;
        let mut sleep_calls = 0usize;

        let summary = drive_backup_cron_scheduler_loop(
            plan,
            || {
                tick += 1;
                async move {
                    if tick == 1 {
                        Ok(sample_backup_once_summary("ok", 2, 0))
                    } else {
                        Ok(sample_backup_once_summary("duplicate_suppressed", 0, 0))
                    }
                }
            },
            |_duration: Duration| {
                sleep_calls += 1;
                async {}
            },
        )
        .await
        .expect("bounded backup cron loop should succeed");

        assert_eq!(summary.status, "ran");
        assert_eq!(summary.reason, None);
        assert_eq!(summary.iterations_completed, 3);
        assert_eq!(summary.dispatched, 2);
        assert_eq!(summary.failed, 0);
        assert_eq!(summary.iteration_summaries.len(), 3);
        assert_eq!(summary.iteration_summaries[0].status, "ok");
        assert_eq!(
            summary.iteration_summaries[1].status,
            "duplicate_suppressed"
        );
        assert_eq!(
            summary.iteration_summaries[2].status,
            "duplicate_suppressed"
        );
        assert_eq!(sleep_calls, 2);

        // Also verify all-duplicate-suppressed bounded run preserves status & reason.
        let suppressed_plan = BackupCronSchedulerRuntimePlan {
            enabled: true,
            interval_ms: 60_000,
            max_iterations: Some(2),
            stop_line: BACKUP_CRON_SCHEDULER_RUNTIME_STOP_LINE,
        };
        let suppressed_summary = drive_backup_cron_scheduler_loop(
            suppressed_plan,
            || async { Ok(sample_backup_once_summary("duplicate_suppressed", 0, 0)) },
            |_duration: Duration| async {},
        )
        .await
        .expect("bounded duplicate-suppressed loop should succeed");
        assert_eq!(suppressed_summary.status, "duplicate_suppressed");
        assert_eq!(
            suppressed_summary.reason.as_deref(),
            Some("scheduler_lease_not_acquired")
        );
        assert_eq!(suppressed_summary.iterations_completed, 2);
        assert_eq!(suppressed_summary.iteration_summaries.len(), 2);
    }

    struct TempRestoreTestDir(PathBuf);

    impl TempRestoreTestDir {
        fn new(prefix: &str) -> Self {
            let dir = std::env::temp_dir().join(format!("blackbox-{prefix}-{}", Uuid::new_v4()));
            fs::create_dir_all(&dir).expect("create temp restore test dir");
            Self(dir)
        }

        fn path(&self) -> &Path {
            &self.0
        }
    }

    impl Drop for TempRestoreTestDir {
        fn drop(&mut self) {
            let _ = fs::remove_dir_all(&self.0);
        }
    }

    #[derive(Debug, Clone, PartialEq)]
    enum RecordedHindsightCall {
        PutBank {
            bank_id: String,
            body: Option<Value>,
        },
        ImportArchive {
            bank_id: String,
            archive: Vec<u8>,
        },
    }

    #[derive(Default)]
    struct RecordingHindsightPort {
        calls: Mutex<Vec<RecordedHindsightCall>>,
        fail_put_for_bank: Option<String>,
        fail_import_for_bank: Option<String>,
    }

    #[async_trait]
    impl HindsightPort for RecordingHindsightPort {
        async fn health_ready(&self) -> Result<Value, HindsightError> {
            Ok(json!({ "status": "ok" }))
        }

        async fn bank_request(
            &self,
            method: Method,
            bank_id: &str,
            path: &[&str],
            query: &[(String, String)],
            body: Option<Value>,
        ) -> Result<Value, HindsightError> {
            assert_eq!(method, Method::PUT);
            assert!(path.is_empty());
            assert!(query.is_empty());
            if self.fail_put_for_bank.as_deref() == Some(bank_id) {
                return Err(HindsightError::Http {
                    status: StatusCode::BAD_GATEWAY,
                    detail: "put bank failed".to_string(),
                });
            }
            self.calls
                .lock()
                .expect("calls lock")
                .push(RecordedHindsightCall::PutBank {
                    bank_id: bank_id.to_string(),
                    body,
                });
            Ok(json!({ "bank_id": bank_id }))
        }

        async fn import_bank_archive(
            &self,
            bank_id: &str,
            archive: Vec<u8>,
        ) -> Result<Value, HindsightError> {
            if self.fail_import_for_bank.as_deref() == Some(bank_id) {
                return Err(HindsightError::Http {
                    status: StatusCode::INTERNAL_SERVER_ERROR,
                    detail: "import archive failed".to_string(),
                });
            }
            self.calls
                .lock()
                .expect("calls lock")
                .push(RecordedHindsightCall::ImportArchive {
                    bank_id: bank_id.to_string(),
                    archive,
                });
            Ok(json!({ "status": "completed" }))
        }
    }

    #[tokio::test]
    async fn restore_hindsight_bank_archives_imports_all_banks_with_target_user_bank_ids() {
        let temp = TempRestoreTestDir::new("restore-hindsight-banks");
        let archive_path = temp.path().join("backup.tar.gz");
        let uploads_root = temp.path().join("uploads");
        fs::create_dir_all(&uploads_root).expect("create uploads dir");

        let source_user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000801").expect("uuid");
        let target_user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000802").expect("uuid");
        let char_a = Uuid::parse_str("00000000-0000-0000-0000-000000000811").expect("uuid");
        let char_b = Uuid::parse_str("00000000-0000-0000-0000-000000000812").expect("uuid");

        let payload_json = json!({
            "chat_format_version": CHAT_BACKUP_FORMAT_VERSION,
            "user": { "id": source_user_id.to_string() },
            "ai_characters": [
                { "id": char_a.to_string(), "name": "Hana" },
                { "id": char_b.to_string(), "name": "Sora" }
            ]
        });
        let archive_a = b"PK\x03\x04hana-memory-archive".to_vec();
        let archive_b = b"PK\x03\x04sora-memory-archive".to_vec();
        write_storage_archive_with_hindsight(
            &archive_path,
            &payload_json,
            &uploads_root,
            &[
                HindsightBankArchive {
                    character_id: char_a,
                    archive_path: format!("hindsight/banks/{char_a}.zip"),
                    archive: archive_a.clone(),
                },
                HindsightBankArchive {
                    character_id: char_b,
                    archive_path: format!("hindsight/banks/{char_b}.zip"),
                    archive: archive_b.clone(),
                },
            ],
        )
        .expect("write backup archive with hindsight banks");

        let restored_payload =
            read_restore_archive_payload(&archive_path).expect("read backup archive payload");
        let data_json = restored_payload
            .data_json
            .as_object()
            .expect("data_json object");
        validate_restore_hindsight_character_references(
            data_json,
            &restored_payload.hindsight_bank_archives,
        )
        .expect("hindsight character references must validate");

        let character_names =
            HashMap::from([(char_a, "Hana".to_string()), (char_b, "Sora".to_string())]);
        let hindsight = RecordingHindsightPort::default();
        let restored_count = restore_hindsight_bank_archives_with_lookup(
            &hindsight,
            target_user_id,
            restored_payload.hindsight_bank_archives,
            |character_id| {
                let name = character_names.get(&character_id).cloned();
                async move { Ok(name) }
            },
        )
        .await
        .expect("restore hindsight bank archives should succeed");

        assert_eq!(restored_count, 2);
        let bank_a = memory_bank_id(target_user_id, char_a);
        let bank_b = memory_bank_id(target_user_id, char_b);
        assert_ne!(bank_a, memory_bank_id(source_user_id, char_a));
        assert_ne!(bank_b, memory_bank_id(source_user_id, char_b));

        let calls = hindsight.calls.lock().expect("calls lock").clone();
        assert_eq!(
            calls,
            vec![
                RecordedHindsightCall::PutBank {
                    bank_id: bank_a.clone(),
                    body: Some(json!({ "name": "Hana" })),
                },
                RecordedHindsightCall::ImportArchive {
                    bank_id: bank_a,
                    archive: archive_a,
                },
                RecordedHindsightCall::PutBank {
                    bank_id: bank_b.clone(),
                    body: Some(json!({ "name": "Sora" })),
                },
                RecordedHindsightCall::ImportArchive {
                    bank_id: bank_b,
                    archive: archive_b,
                },
            ]
        );

        // Empty bank archive list is a clean no-op.
        let empty_port = RecordingHindsightPort::default();
        let empty_count = restore_hindsight_bank_archives_with_lookup(
            &empty_port,
            target_user_id,
            vec![],
            |_| async { Ok(None) },
        )
        .await
        .expect("empty bank archive list should succeed");
        assert_eq!(empty_count, 0);
        assert!(empty_port.calls.lock().expect("calls lock").is_empty());
    }

    #[tokio::test]
    async fn restore_hindsight_bank_archives_rejects_missing_character_and_propagates_errors() {
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000821").expect("uuid");
        let existing_char = Uuid::parse_str("00000000-0000-0000-0000-000000000822").expect("uuid");
        let missing_char = Uuid::parse_str("00000000-0000-0000-0000-000000000823").expect("uuid");

        let data_json = json!({
            "chat_format_version": CHAT_BACKUP_FORMAT_VERSION,
            "ai_characters": [{ "id": existing_char.to_string(), "name": "Yuki" }]
        })
        .as_object()
        .expect("data_json object")
        .clone();
        let missing_archive = RestoreHindsightBankArchive {
            character_id: missing_char,
            archive: b"PK\x03\x04orphan".to_vec(),
        };

        let preflight_err = validate_restore_hindsight_character_references(
            &data_json,
            std::slice::from_ref(&missing_archive),
        )
        .expect_err("preflight must reject bank archive for missing character");
        assert!(matches!(
            preflight_err,
            BackendRuntimeError::InvalidInput(ref msg) if msg.contains(&missing_char.to_string())
        ));

        let port = RecordingHindsightPort::default();
        let lookup_err = restore_hindsight_bank_archives_with_lookup(
            &port,
            user_id,
            vec![missing_archive],
            |_| async { Ok(None) },
        )
        .await
        .expect_err("lookup miss must fail restore");
        assert!(matches!(
            lookup_err,
            BackendRuntimeError::InvalidInput(ref msg) if msg.contains(&missing_char.to_string())
        ));
        assert!(port.calls.lock().expect("calls lock").is_empty());

        let expected_bank = memory_bank_id(user_id, existing_char);
        let put_fail_port = RecordingHindsightPort {
            fail_put_for_bank: Some(expected_bank.clone()),
            ..Default::default()
        };
        let put_err = restore_hindsight_bank_archives_with_lookup(
            &put_fail_port,
            user_id,
            vec![RestoreHindsightBankArchive {
                character_id: existing_char,
                archive: b"PK\x03\x04bank".to_vec(),
            }],
            |_| async { Ok(Some("Yuki".to_string())) },
        )
        .await
        .expect_err("PUT bank error must propagate");
        assert!(matches!(put_err, BackendRuntimeError::Hindsight(_)));
        assert!(put_fail_port.calls.lock().expect("calls lock").is_empty());

        let import_fail_port = RecordingHindsightPort {
            fail_import_for_bank: Some(expected_bank),
            ..Default::default()
        };
        let import_err = restore_hindsight_bank_archives_with_lookup(
            &import_fail_port,
            user_id,
            vec![RestoreHindsightBankArchive {
                character_id: existing_char,
                archive: b"PK\x03\x04bank".to_vec(),
            }],
            |_| async { Ok(Some("Yuki".to_string())) },
        )
        .await
        .expect_err("import_bank_archive error must propagate");
        assert!(matches!(import_err, BackendRuntimeError::Hindsight(_)));
        assert_eq!(import_fail_port.calls.lock().expect("calls lock").len(), 1);
    }

    #[tokio::test]
    async fn restore_hindsight_bank_archives_imports_over_loopback_http_client() {
        #[derive(Clone)]
        struct CapturedBankImport {
            bank_id: String,
            on_conflict: Option<String>,
            body: Vec<u8>,
        }

        #[derive(Clone, Default)]
        struct CaptureHttpState {
            puts: Arc<Mutex<Vec<(String, Value)>>>,
            imports: Arc<Mutex<Vec<CapturedBankImport>>>,
        }

        async fn handle_put_bank(
            State(state): State<CaptureHttpState>,
            AxumPath(bank_id): AxumPath<String>,
            Json(body): Json<Value>,
        ) -> (StatusCode, Json<Value>) {
            state.puts.lock().expect("puts lock").push((bank_id, body));
            (StatusCode::OK, Json(json!({ "ok": true })))
        }

        async fn handle_import_bank(
            State(state): State<CaptureHttpState>,
            AxumPath(bank_id): AxumPath<String>,
            Query(query): Query<HashMap<String, String>>,
            request: axum::extract::Request,
        ) -> (StatusCode, Json<Value>) {
            let bytes = to_bytes(request.into_body(), 1024 * 1024)
                .await
                .expect("multipart body")
                .to_vec();
            state
                .imports
                .lock()
                .expect("imports lock")
                .push(CapturedBankImport {
                    bank_id,
                    on_conflict: query.get("on_conflict").cloned(),
                    body: bytes,
                });
            (
                StatusCode::OK,
                Json(json!({ "operation_id": "op-restore-1" })),
            )
        }

        async fn handle_operation_status(
            AxumPath((_bank_id, op_id)): AxumPath<(String, String)>,
        ) -> (StatusCode, Json<Value>) {
            (
                StatusCode::OK,
                Json(json!({ "operation_id": op_id, "status": "completed" })),
            )
        }

        let state = CaptureHttpState::default();
        let router = Router::new()
            .route("/v1/default/banks/{bank_id}", put(handle_put_bank))
            .route(
                "/v1/default/banks/{bank_id}/document-transfer",
                post(handle_import_bank),
            )
            .route(
                "/v1/default/banks/{bank_id}/operations/{operation_id}",
                get(handle_operation_status),
            )
            .with_state(state.clone());

        let listener = TcpListener::bind("127.0.0.1:0")
            .await
            .expect("bind loopback hindsight test server");
        let addr = listener.local_addr().expect("local addr");
        tokio::spawn(async move {
            axum::serve(listener, router)
                .await
                .expect("serve loopback hindsight test server");
        });

        let client =
            HttpHindsightClient::new(&format!("http://{addr}")).expect("build loopback client");
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000831").expect("uuid");
        let char_id = Uuid::parse_str("00000000-0000-0000-0000-000000000832").expect("uuid");
        let zip_marker = b"PK\x03\x04loopback-hindsight-zip-payload".to_vec();

        let restored = restore_hindsight_bank_archives_with_lookup(
            &client,
            user_id,
            vec![RestoreHindsightBankArchive {
                character_id: char_id,
                archive: zip_marker.clone(),
            }],
            |_| async { Ok(Some("Aoi".to_string())) },
        )
        .await
        .expect("loopback HTTP hindsight restore should succeed");
        assert_eq!(restored, 1);

        let expected_bank = memory_bank_id(user_id, char_id);
        let puts = state.puts.lock().expect("puts lock").clone();
        assert_eq!(
            puts,
            vec![(expected_bank.clone(), json!({ "name": "Aoi" }))]
        );

        let imports = state.imports.lock().expect("imports lock").clone();
        assert_eq!(imports.len(), 1);
        assert_eq!(imports[0].bank_id, expected_bank);
        assert_eq!(imports[0].on_conflict.as_deref(), Some("replace"));
        assert!(
            imports[0]
                .body
                .windows(zip_marker.len())
                .any(|window| window == zip_marker.as_slice()),
            "multipart import payload must include raw bank zip bytes"
        );
    }
}
