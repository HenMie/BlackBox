use async_trait::async_trait;
use chrono::{DateTime, NaiveDate, Utc};
use flate2::Compression;
use flate2::write::GzEncoder;
use std::collections::BTreeSet;
use std::fs;
use std::io::Cursor;
use std::path::{Path, PathBuf};
use std::sync::Arc;
use std::time::Duration;

use blackbox_provider_gateway::{
    ExecutedTextRuntime, Pricing, SqlxTextRuntimeResolver, TextRuntimeResolver,
    TextRuntimeServiceError, execute_text_runtime_with_thinking_mode, resolve_text_runtime_request,
};
use blackbox_runtime_kernel::{
    ChatStreamWritePlan, ConfigError, OwnershipGate, RuntimeMode, TokenUsageLedgerWrite,
};
use redis::AsyncCommands;
use reqwest::Client;
use serde::{Deserialize, Serialize};
use serde_json::{Map as JsonMap, Value, json};
use sqlx::postgres::PgPoolOptions;
use sqlx::{PgPool, Postgres, Row, Transaction};
use tar::{Builder as TarBuilder, Header as TarHeader};
use thiserror::Error;
use uuid::Uuid;
use walkdir::WalkDir;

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
use crate::config::{ApiShellConfig, RuntimeOwnershipMode};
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
    generate_moment_closeout,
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
use crate::restore_execution_effects_packet_readiness::{
    RestoreExecutionCloseoutResult, RestoreExecutionEffectsPacket,
};
use crate::scheduler_lock_redis::RedisSchedulerLeaseStore;
use crate::{backup_cron_schedule_key, diary_cron_schedule_key, moments_cron_schedule_key};

pub(crate) const RESTORE_ARCHIVE_FILENAME_BASENAME_ERROR: &str =
    "restore archive filename must be a .tar.gz basename";
pub const CANDIDATE_CLEANUP_RETENTION_PREVIEW_ROUTE: &str =
    "/_internal/candidate-write/cleanup/retention-preview";
pub const CANDIDATE_CLEANUP_RETENTION_EXECUTE_ROUTE: &str =
    "/_internal/candidate-write/cleanup/retention-execute";
pub const CANDIDATE_CLEANUP_QUARANTINE_ROLLBACK_DRILL_ROUTE: &str =
    "/_internal/candidate-write/cleanup/quarantine-rollback-drill";
pub const CANDIDATE_CLEANUP_BACKUP_ARTIFACT_EVIDENCE_ROUTE: &str =
    "/_internal/candidate-write/cleanup/backup-artifact-evidence";
pub const CANDIDATE_CLEANUP_EXPORT_ARTIFACT_EVIDENCE_ROUTE: &str =
    "/_internal/candidate-write/cleanup/export-artifact-evidence";
pub const CANDIDATE_CLEANUP_RESTORE_ARTIFACT_EVIDENCE_ROUTE: &str =
    "/_internal/candidate-write/cleanup/restore-artifact-evidence";
pub const CANDIDATE_CLEANUP_UPLOAD_MEDIA_GENERATED_IMAGE_EVIDENCE_ROUTE: &str =
    "/_internal/candidate-write/cleanup/upload-media-generated-image-evidence";
pub const CANDIDATE_CLEANUP_PARTIAL_ARTIFACT_WRITE_OBSERVATION_ROUTE: &str =
    "/_internal/candidate-write/cleanup/partial-artifact-write-observation";
pub const CANDIDATE_CLEANUP_PARTIAL_ARTIFACT_WRITE_MATRIX_ROUTE: &str =
    "/_internal/candidate-write/cleanup/partial-artifact-write-matrix";
pub const CANDIDATE_CLEANUP_PARTIAL_ARTIFACT_EVIDENCE_MATRIX_ROUTE: &str =
    "/_internal/candidate-write/cleanup/partial-artifact-evidence-matrix";
pub const CANDIDATE_CLEANUP_PARTIAL_ARTIFACT_EVIDENCE_MATRIX_MATERIALIZE_ROUTE: &str =
    "/_internal/candidate-write/cleanup/partial-artifact-evidence-matrix/materialize";
pub const CANDIDATE_CLEANUP_WRITE_STOP_OBSERVATION_ROUTE: &str =
    "/_internal/candidate-write/cleanup/write-stop-observation";
pub const CANDIDATE_CLEANUP_OLD_CLEANUP_DISABLEMENT_OBSERVATION_ROUTE: &str =
    "/_internal/candidate-write/cleanup/old-cleanup-disablement-observation";
pub const CANDIDATE_CLEANUP_ROLLBACK_DISCOVERABILITY_OBSERVATION_ROUTE: &str =
    "/_internal/candidate-write/cleanup/rollback-discoverability-observation";
pub const CANDIDATE_CLEANUP_PREREQUISITE_PACKET_ROUTE: &str =
    "/_internal/candidate-write/cleanup/prerequisite-packet";
pub const CANDIDATE_CLEANUP_PREREQUISITE_PACKET_MATERIALIZE_ROUTE: &str =
    "/_internal/candidate-write/cleanup/prerequisite-packet/materialize";
pub const CANDIDATE_CLEANUP_PREREQUISITE_MATRIX_ROUTE: &str =
    "/_internal/candidate-write/cleanup/prerequisite-matrix";
pub const CANDIDATE_CLEANUP_PREREQUISITE_MATRIX_MATERIALIZE_ROUTE: &str =
    "/_internal/candidate-write/cleanup/prerequisite-matrix/materialize";
pub const CANDIDATE_CLEANUP_HANDOFF_EVALUATE_ROUTE: &str =
    "/_internal/candidate-write/cleanup/handoff/evaluate";
pub const CANDIDATE_CLEANUP_HANDOFF_CURRENT_SUMMARY_ROUTE: &str =
    "/_internal/candidate-write/cleanup/handoff/current-summary";
const DEFAULT_BACKUP_CLEANUP_KEEP: usize = 7;
const DEFAULT_EXPORT_CLEANUP_KEEP: usize = 10;
const MAX_CLEANUP_RETENTION_KEEP: usize = 10_000;
pub const CANDIDATE_CLEANUP_RETENTION_EXECUTE_STOP_LINE: &str = "Rust cleanup retention execute is candidate_write-gated Phase 3 prep only: it deletes only scoped backup/export/restore-stage/generated-image retention candidates after cleanup_plan path revalidation, and does not disable Python cleanup, prove old-cleaner disablement, complete cleanup handoff, transfer storage/artifact ownership, broaden /api, or retire Python.";
pub const CANDIDATE_CLEANUP_QUARANTINE_ROLLBACK_DRILL_STOP_LINE: &str = "Rust cleanup quarantine rollback drill is candidate_write-gated rollback-safety prep only: it moves scoped cleanup candidates into quarantine, restores them in the same request, and records skipped candidates, but it does not disable Python cleanup, prove old-cleaner disablement, complete cleanup handoff, transfer storage/artifact ownership, broaden /api, Phase 5 decommission, or retire Python.";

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
pub struct CandidateMessageStartRequest {
    pub conversation_id: Uuid,
    pub parent_id: Uuid,
    pub message_id: Option<Uuid>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct CandidateMessageStartResponse {
    pub message_id: Uuid,
    pub conversation_id: Uuid,
    pub role: &'static str,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct CandidateChatFinalizeRequest {
    pub assistant_message_id: Uuid,
    pub final_content: String,
    pub thinking: Option<String>,
    pub metadata: Option<serde_json::Value>,
    pub plan: ChatStreamWritePlan,
}

#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct CandidateChatFinalizeResponse {
    pub assistant_message_id: Uuid,
    pub token_usage_event: CandidateTokenUsageEvent,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct CandidateMessageContentRequest {
    pub assistant_message_id: Uuid,
    pub final_content: String,
    pub thinking: Option<String>,
    pub metadata: Option<serde_json::Value>,
    pub finalize: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct CandidateMessageContentResponse {
    pub assistant_message_id: Uuid,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CandidateMessageCancelRequest {
    pub assistant_message_id: Uuid,
    pub conversation_id: Uuid,
    pub parent_message_id: Uuid,
    pub partial_content: String,
    pub thinking: Option<String>,
    pub restore_message_id: Option<Uuid>,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum CandidateMessageCancelOutcome {
    PartialPersisted,
    SoftDeleted,
    AlreadyAbsent,
    AlreadyFinalized,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct CandidateMessageCancelResponse {
    pub assistant_message_id: Uuid,
    pub outcome: CandidateMessageCancelOutcome,
    pub restored_message_id: Option<Uuid>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CandidateExportStartRequest {
    pub user_id: Uuid,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CandidateExportStartResponse {
    pub job_id: String,
    pub status: String,
    pub message: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CandidateRestoreStartRequest {
    pub user_id: Uuid,
    pub filename: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CandidateRestoreStartResponse {
    pub job_id: String,
    pub status: String,
    pub message: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CandidateImportExecuteRequest {
    pub user_id: Uuid,
    pub tmp_filename: String,
    pub original_filename: String,
    pub mode: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CandidateImportExecuteResponse {
    pub job_id: String,
    pub status: String,
    pub message: Option<String>,
    pub warnings: Vec<String>,
    pub error: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CandidateRestoreExecuteRequest {
    pub user_id: Uuid,
    pub job_id: Uuid,
    pub filename: String,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct CandidateRestoreExecuteResponse {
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
pub struct CandidateRestoreRuntimeImportOutcome {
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
pub struct CandidateExportExecuteRequest {
    pub user_id: Uuid,
    pub job_id: Uuid,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CandidateCleanupSkippedArtifact {
    pub filename: String,
    pub reason: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CandidateCleanupSafetyObservation {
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
pub struct CandidateCleanupExecutionSummary {
    pub removed_count: u64,
    pub skipped_count: u64,
    pub skipped: Vec<CandidateCleanupSkippedArtifact>,
    pub safety: CandidateCleanupSafetyObservation,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct CandidateExportExecuteResponse {
    pub job_id: String,
    pub status: String,
    pub filename: Option<String>,
    pub size_bytes: Option<u64>,
    pub cleaned_exports: Option<u64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub cleanup: Option<CandidateCleanupExecutionSummary>,
    pub error: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CandidateBackupStartRequest {
    pub user_id: Uuid,
    pub target_date: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CandidateBackupStartResponse {
    pub job_id: String,
    pub status: String,
    pub target_date: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CandidateBackupExecuteRequest {
    pub user_id: Uuid,
    pub job_id: Uuid,
    pub target_date: String,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct CandidateBackupExecuteResponse {
    pub job_id: String,
    pub status: String,
    pub filename: Option<String>,
    pub size_bytes: Option<u64>,
    pub cleaned_backups: Option<u64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub cleanup: Option<CandidateCleanupExecutionSummary>,
    pub error: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CandidateCleanupRetentionPreviewRequest {
    pub user_id: Uuid,
    pub artifact_class: CleanupArtifactClass,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub keep: Option<usize>,
}

pub type CandidateCleanupRetentionPreviewResponse = CleanupCandidatePlanPreview;

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CandidateCleanupRetentionExecuteRequest {
    pub user_id: Uuid,
    pub artifact_class: CleanupArtifactClass,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub keep: Option<usize>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CandidateCleanupRetentionExecuteResponse {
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
    pub cleanup: CandidateCleanupExecutionSummary,
    pub executed: bool,
    pub stop_line: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CandidateCleanupQuarantineRollbackDrillRequest {
    pub user_id: Uuid,
    pub artifact_class: CleanupArtifactClass,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub keep: Option<usize>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CandidateCleanupQuarantineRollbackDrillResponse {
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
    pub old_python_cleaner_disabled: bool,
    pub cleanup_handoff: bool,
    pub storage_artifact_handoff: bool,
    pub broad_api_cutover: bool,
    pub phase5_decommission: bool,
    pub python_retirement: bool,
    pub stop_line: String,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct CandidateTextGenerateRequest {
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
pub struct CandidateTextGenerateResponse {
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
pub struct CandidateTokenUsageEvent {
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
pub struct CandidateTokenLedgerEntry {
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
pub struct CandidateMessageRecord {
    pub id: Uuid,
    pub conversation_id: Uuid,
    pub role: String,
}

#[derive(Debug, Error)]
pub enum CandidateWriteError {
    #[error("candidate write configuration missing: {0}")]
    MissingConfig(&'static str),
    #[error("ownership gate violation: {0}")]
    OwnershipGate(String),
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
}

const CANDIDATE_PARENT_LOCK_QUERY: &str = "WITH RECURSIVE active_path(id, parent_id) AS (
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
) -> Result<(), CandidateWriteError> {
    let Some((role, is_deleted, is_active)) = parent else {
        return Err(CandidateWriteError::NotFound(
            "Parent message not found".to_string(),
        ));
    };
    if role != "user" || is_deleted {
        return Err(CandidateWriteError::NotFound(
            "Parent message not found".to_string(),
        ));
    }
    if !is_active {
        return Err(CandidateWriteError::Conflict(
            "Parent message is no longer active".to_string(),
        ));
    }
    Ok(())
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct CandidateWriteConfig {
    pub database_url: String,
    pub storage_path: String,
    pub cors_origins: Vec<String>,
    pub max_upload_size_mb: u32,
    pub runtime_mode: RuntimeMode,
    pub internal_service_token: String,
    pub task_queue_name: String,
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
    pub storage_cleanup_owner_enabled: bool,
    pub rust_restore_executor_enabled: bool,
    pub provider_validation_public_https_only: bool,
    pub auth_secret_key: String,
    pub auth_access_ttl_minutes: i64,
    pub auth_refresh_ttl_days: i64,
    pub bcrypt_cost: u32,
}

pub const BACKUP_CRON_SCHEDULER_ONCE_STOP_LINE: &str = "Backup cron scheduler once is a Phase 2 candidate scheduler lane only: it runs only in candidate_write mode when PYTHON_BACKUP_CRON_ENABLED is explicitly disabled, acquires a Rust scheduler lease before dispatching candidate backup starts, and does not prove Python TaskIQ scheduler shutdown, global scheduler ownership transfer, backup storage/artifact ownership handoff, broad /api cutover, or Python retirement.";
pub const BACKUP_CRON_SCHEDULER_RUNTIME_STOP_LINE: &str = "Backup cron scheduler runtime is a Phase 2 candidate scheduler runtime unit only: it runs only in candidate_write mode when PYTHON_BACKUP_CRON_ENABLED=false and RUST_BACKUP_CRON_SCHEDULER_ENABLED=true, repeatedly invokes the existing lease-gated backup-cron scheduler-once Rust path with explicit interval and max-iteration controls, and does not prove Python TaskIQ scheduler shutdown, global scheduler ownership transfer, no-dual-scheduler production state, backup storage/artifact ownership handoff, old-emitter shutdown beyond the scoped Python backup cron gate, broad /api cutover, Phase 5 decommission, or Python retirement.";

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

pub const MOMENTS_DIARY_CRON_SCHEDULER_PREVIEW_STOP_LINE: &str = "Moments/diary cron scheduler preview is a Phase 2 candidate scheduler lane only: it runs only in candidate_write mode when PYTHON_MOMENTS_CRON_ENABLED and PYTHON_DIARY_CRON_ENABLED are explicitly disabled, reads candidate user/character pairs, acquires Rust scheduler leases, and returns lease-gated dispatch previews without enqueueing workers, calling LLMs, writing AIMoment/AIDiaryEntry rows, proving Python TaskIQ scheduler shutdown, transferring scheduler/runtime ownership, broadening /api, or retiring Python.";
pub const MOMENTS_DIARY_CRON_SCHEDULER_ENQUEUE_ONCE_STOP_LINE: &str = "Moments/diary cron scheduler enqueue-once is a Phase 2 candidate scheduler lane only: it runs only in candidate_write mode when PYTHON_MOMENTS_CRON_ENABLED and PYTHON_DIARY_CRON_ENABLED are explicitly disabled and RUST_MOMENTS_DIARY_CRON_ENQUEUE_ENABLED is explicitly enabled, acquires Rust scheduler leases, and enqueues lease-gated reliable-queue messages to the Rust moments/diary worker queues without executing workers, calling LLMs, writing AIMoment/AIDiaryEntry rows, proving Python worker or scheduler shutdown, proving no-dual-consumer/no-dual-scheduler production state, transferring scheduler/runtime ownership, broadening /api, or retiring Python.";
pub const MOMENTS_DIARY_CRON_SCHEDULER_DUPLICATE_PROBE_STOP_LINE: &str = "Moments/diary cron scheduler duplicate-probe is a Phase 2 candidate scheduler lock drill only: it runs only in candidate_write mode when PYTHON_MOMENTS_CRON_ENABLED and PYTHON_DIARY_CRON_ENABLED are explicitly disabled and RUST_MOMENTS_DIARY_CRON_DUPLICATE_PROBE_ENABLED is explicitly enabled, acquires each Rust moments/diary scheduler lock once and immediately probes the same lock for Redis duplicate suppression without reading candidates, enqueueing workers, calling LLMs, writing AIMoment/AIDiaryEntry rows, proving Python TaskIQ scheduler shutdown, proving no-dual-scheduler production state, transferring scheduler/runtime ownership, broadening /api, or retiring Python.";
pub const MOMENTS_DIARY_CRON_SCHEDULER_RUNTIME_STOP_LINE: &str = "Moments/diary cron scheduler runtime is a Phase 2 candidate scheduler runtime unit only: it runs only in candidate_write mode when PYTHON_MOMENTS_CRON_ENABLED=false, PYTHON_DIARY_CRON_ENABLED=false, RUST_MOMENTS_DIARY_CRON_SCHEDULER_ENABLED=true, and the enqueue-once gate is enabled, repeatedly invokes the existing lease-gated enqueue-once Rust scheduler path with explicit interval and max-iteration controls, and does not prove production scheduler owner flip, old-emitter shutdown, no-dual-scheduler production state, worker execution handoff, storage/artifact handoff, Phase 5 decommission, broad /api cutover, or Python retirement.";
pub const MOMENTS_DIARY_WORKER_CLAIM_ONCE_STOP_LINE: &str = "Moments/diary worker claim-once is a Phase 2 candidate worker drill only: it runs only in candidate_write mode when PYTHON_MOMENTS_WORKER_ENABLED and PYTHON_DIARY_WORKER_ENABLED are explicitly disabled and RUST_MOMENTS_DIARY_WORKER_CLAIM_ONCE_ENABLED is explicitly enabled, requeues expired processing payloads and claims at most one ready payload per configured Rust moments/diary reliable queue, then returns claim-cycle inspection summaries without ack/retry/dead-letter, LLM calls, AIMoment/AIMomentInteraction/AIDiaryEntry writes, Python worker shutdown proof, no-dual-consumer production proof, scheduler/runtime ownership transfer, broadening /api, or retiring Python.";
pub const MOMENTS_DIARY_WORKER_DISPOSE_ONCE_STOP_LINE: &str = "Moments/diary worker dispose-once is a Phase 2 candidate worker disposition drill only: it runs only in candidate_write mode when PYTHON_MOMENTS_WORKER_ENABLED and PYTHON_DIARY_WORKER_ENABLED are explicitly disabled and RUST_MOMENTS_DIARY_WORKER_DISPOSE_ONCE_ENABLED is explicitly enabled, requeues expired processing payloads, claims at most one ready payload per configured Rust moments/diary reliable queue, then records a deterministic execution-unavailable failure to exercise retry/dead-letter mutation without success ack, LLM calls, AIMoment/AIMomentInteraction/AIDiaryEntry writes, vectorization, Python worker shutdown proof, no-dual-consumer production proof, scheduler/runtime ownership transfer, broadening /api, or retiring Python.";
pub const MOMENTS_DIARY_WORKER_DISPOSE_ONCE_FAILURE: &str =
    "rust moments/diary worker execution unavailable in dispose-once drill";
pub const MOMENTS_DIARY_WORKER_RUNTIME_STOP_LINE: &str = "Moments/diary worker runtime is a Phase 2 candidate closeout runtime only: it runs only in candidate_write mode when PYTHON_MOMENTS_WORKER_ENABLED=false, PYTHON_DIARY_WORKER_ENABLED=false, and RUST_MOMENTS_DIARY_WORKER_ENABLED=true, repeatedly requeues expired processing payloads, claims at most one ready payload per configured Rust moments/diary reliable queue per iteration, classifies moment_publish / moment_ai_reply / diary_generation envelopes, executes Rust closeout, and success-acks only after source-bound moment_publish, moment_ai_reply, or diary_generation closeout completes through existing Rust generation/write/vector or AI-reply write primitives; it does not prove Python worker shutdown, prove no-dual-consumer production state, transfer top-level worker/runtime ownership, transfer scheduler ownership, broaden /api, transfer storage/artifact ownership, complete Phase 5, or retire Python.";
pub const MOMENTS_DIARY_WORKER_RUNTIME_FAILURE: &str =
    "rust moments/diary worker runtime closeout failed";
pub const MOMENTS_DIARY_WORKER_CLOSEOUT_FAILURE: &str =
    "rust moments/diary worker closeout execution failed";
pub const MAINTENANCE_ERROR_LOG_CLEANUP_WORKER_CLAIM_ONCE_STOP_LINE: &str = "Maintenance error-log cleanup worker claim-once is a Phase 2 candidate worker drill only: it runs only in candidate_write mode when PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED is explicitly disabled and RUST_ERROR_LOG_CLEANUP_WORKER_CLAIM_ONCE_ENABLED is explicitly enabled, requeues expired processing payloads and claims at most one ready Rust maintenance error-log cleanup envelope for inspection without executing SQL deletes, ack/retry/dead-letter mutation, Python worker shutdown proof, no-dual-consumer production proof, broad admin ownership, scheduler ownership transfer, broad /api cutover, or Python retirement.";
pub const MAINTENANCE_ERROR_LOG_CLEANUP_WORKER_DISPOSE_ONCE_STOP_LINE: &str = "Maintenance error-log cleanup worker dispose-once is a Phase 2 candidate worker disposition drill only: it runs only in candidate_write mode when PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED is explicitly disabled and RUST_ERROR_LOG_CLEANUP_WORKER_DISPOSE_ONCE_ENABLED is explicitly enabled, requeues expired processing payloads, claims at most one ready Rust maintenance error-log cleanup envelope, then records a deterministic execution-unavailable failure through retry/dead-letter mutation without executing SQL deletes, success ack, Python worker shutdown proof, no-dual-consumer production proof, broad admin ownership, scheduler ownership transfer, broad /api cutover, or Python retirement.";
pub const MAINTENANCE_ERROR_LOG_CLEANUP_WORKER_DISPOSE_ONCE_FAILURE: &str =
    "rust maintenance error-log cleanup execution unavailable in dispose-once drill";

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct MomentsDiaryCronSchedulerPreviewDomainSummary {
    pub domain: &'static str,
    pub status: String,
    pub reason: Option<String>,
    pub candidate_count: usize,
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
    pub candidate_count: usize,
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
pub struct MomentsDiaryCronSchedulerDuplicateProbeDomainSummary {
    pub domain: &'static str,
    pub status: String,
    pub reason: Option<String>,
    pub schedule_key: String,
    pub scheduler_owner_id: String,
    pub run_at_epoch_ms: i64,
    pub first_lease_decision: Option<crate::scheduler_lock::SchedulerLeaseDecision>,
    pub duplicate_probe_decision: Option<crate::scheduler_lock::SchedulerLeaseDecision>,
    pub duplicate_suppressed: bool,
    pub failed: bool,
    pub stop_line: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct MomentsDiaryCronSchedulerDuplicateProbeSummary {
    pub status: String,
    pub reason: Option<String>,
    pub target_minute: String,
    pub target_date: String,
    pub moments_schedule_key: String,
    pub diary_schedule_key: String,
    pub scheduler_owner_id: String,
    pub duplicate_probe_enabled: bool,
    pub moments: MomentsDiaryCronSchedulerDuplicateProbeDomainSummary,
    pub diary: MomentsDiaryCronSchedulerDuplicateProbeDomainSummary,
    pub duplicate_suppressed: usize,
    pub failed: usize,
    pub stop_line: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct MomentsDiaryWorkerClaimOnceDomainSummary {
    pub domain: &'static str,
    pub status: String,
    pub reason: Option<String>,
    pub queue_names: RedisReliableQueueNames,
    pub worker_owner_id: String,
    pub max_expired_requeues: usize,
    pub expired_requeued: usize,
    pub claimed: bool,
    pub inspection: Option<MomentsDiaryWorkerClaimCycleInspection>,
    pub error: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct MomentsDiaryWorkerClaimOnceSummary {
    pub status: String,
    pub reason: Option<String>,
    pub worker_owner_id: String,
    pub claim_enabled: bool,
    pub max_expired_requeues: usize,
    pub moments: MomentsDiaryWorkerClaimOnceDomainSummary,
    pub diary: MomentsDiaryWorkerClaimOnceDomainSummary,
    pub expired_requeued: usize,
    pub claimed: usize,
    pub failed: usize,
    pub stop_line: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct MaintenanceErrorLogCleanupWorkerClaimedTask {
    pub task_id: Uuid,
    pub task_name: String,
    pub idempotency_key: String,
    pub retention_days: i32,
    pub requested_at_epoch_seconds: i64,
    pub attempts: u32,
    pub max_attempts: u32,
    pub ready_queue_name: String,
    pub processing_queue_name: String,
    pub processing_deadline_set_name: String,
    pub dead_letter_queue_name: String,
    pub stop_line: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct MaintenanceErrorLogCleanupWorkerInvalidClaim {
    pub error: String,
    pub task_name: Option<String>,
    pub ready_queue_name: String,
    pub processing_queue_name: String,
    pub processing_deadline_set_name: String,
    pub dead_letter_queue_name: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct MaintenanceErrorLogCleanupWorkerClaimOnceSummary {
    pub status: String,
    pub reason: Option<String>,
    pub queue_names: RedisReliableQueueNames,
    pub worker_owner_id: String,
    pub claim_enabled: bool,
    pub max_expired_requeues: usize,
    pub expired_requeued: usize,
    pub claimed: bool,
    pub invalid_claimed: bool,
    pub task: Option<MaintenanceErrorLogCleanupWorkerClaimedTask>,
    pub invalid: Option<MaintenanceErrorLogCleanupWorkerInvalidClaim>,
    pub error: Option<String>,
    pub stop_line: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct MaintenanceErrorLogCleanupWorkerDisposeOnceDisposition {
    pub task_id: Uuid,
    pub task_name: String,
    pub idempotency_key: String,
    pub retention_days: i32,
    pub requested_at_epoch_seconds: i64,
    pub attempts: u32,
    pub max_attempts: u32,
    pub processing_queue_name: String,
    pub processing_deadline_set_name: String,
    pub ready_queue_name: String,
    pub dead_letter_queue_name: String,
    pub failure_error: &'static str,
    pub disposition: &'static str,
    pub failure: ErrorLogCleanupFailureDisposition,
    pub stop_line: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct MaintenanceErrorLogCleanupWorkerDisposeOnceSummary {
    pub status: String,
    pub reason: Option<String>,
    pub queue_names: RedisReliableQueueNames,
    pub worker_owner_id: String,
    pub dispose_enabled: bool,
    pub max_expired_requeues: usize,
    pub expired_requeued: usize,
    pub claimed: bool,
    pub invalid_claimed: bool,
    pub disposed: bool,
    pub retried: bool,
    pub dead_lettered: bool,
    pub invalid_dead_lettered: bool,
    pub task: Option<MaintenanceErrorLogCleanupWorkerClaimedTask>,
    pub disposition: Option<MaintenanceErrorLogCleanupWorkerDisposeOnceDisposition>,
    pub invalid: Option<MaintenanceErrorLogCleanupWorkerInvalidClaim>,
    pub error: Option<String>,
    pub stop_line: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct MomentsDiaryWorkerDisposeOnceDisposition {
    pub domain: &'static str,
    pub task_name: String,
    pub idempotency_key: String,
    pub message_id: Uuid,
    pub attempts: u32,
    pub max_attempts: u32,
    pub processing_key: String,
    pub processing_queue_name: String,
    pub processing_deadline_set_name: String,
    pub ready_queue_name: String,
    pub dead_letter_queue_name: String,
    pub failure_error: &'static str,
    pub disposition: &'static str,
    pub failure: RedisReliableQueueFailurePlan,
    pub stop_line: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct MomentsDiaryWorkerDisposeOnceDomainSummary {
    pub domain: &'static str,
    pub status: String,
    pub reason: Option<String>,
    pub queue_names: RedisReliableQueueNames,
    pub worker_owner_id: String,
    pub max_expired_requeues: usize,
    pub expired_requeued: usize,
    pub claimed: bool,
    pub disposed: bool,
    pub disposition: Option<MomentsDiaryWorkerDisposeOnceDisposition>,
    pub inspection: Option<MomentsDiaryWorkerClaimCycleInspection>,
    pub error: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct MomentsDiaryWorkerDisposeOnceSummary {
    pub status: String,
    pub reason: Option<String>,
    pub worker_owner_id: String,
    pub dispose_enabled: bool,
    pub max_expired_requeues: usize,
    pub moments: MomentsDiaryWorkerDisposeOnceDomainSummary,
    pub diary: MomentsDiaryWorkerDisposeOnceDomainSummary,
    pub expired_requeued: usize,
    pub claimed: usize,
    pub disposed: usize,
    pub retried: usize,
    pub dead_lettered: usize,
    pub failed: usize,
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
const PYTHON_RESTORE_EXECUTE_TASK_NAME: &str = "app.services.backup:restore_user_task";
const EXPORT_START_MESSAGE: &str =
    "Export job started. Check status with GET /api/v1/data/jobs/{job_id}.";
const RESTORE_START_MESSAGE: &str =
    "Restore job started. Your data will be read-only during restore.";
impl CandidateWriteConfig {
    pub fn from_api_shell_config(config: &ApiShellConfig) -> Result<Self, CandidateWriteError> {
        Self::from_api_shell_config_with_role(config, std::env::var("BLACKBOX_RUST_ROLE").ok())
    }

    pub fn from_api_shell_config_with_role(
        config: &ApiShellConfig,
        rust_role: Option<String>,
    ) -> Result<Self, CandidateWriteError> {
        let runtime_mode = config.ownership_mode.into_runtime_mode();
        let runtime_assets_required =
            candidate_runtime_assets_required(runtime_mode, rust_role.as_deref());
        let redis_url = if runtime_assets_required {
            required_config_value("REDIS_URL", &config.redis_url)?
        } else {
            String::new()
        };
        let encryption_key_b64 = match config.auth.encryption_key_b64.clone() {
            Some(key) => key,
            None if runtime_assets_required => {
                return Err(CandidateWriteError::MissingConfig("ENCRYPTION_KEY"));
            }
            None => String::new(),
        };

        Ok(Self {
            database_url: config.database_url.clone(),
            storage_path: config.storage_path.clone(),
            cors_origins: config.cors_origins.clone(),
            max_upload_size_mb: config.max_upload_size_mb,
            runtime_mode,
            internal_service_token: config.internal_service_token.clone(),
            task_queue_name: config.task_queue_name.clone(),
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
            storage_cleanup_owner_enabled: config.storage_cleanup_owner_enabled,
            rust_restore_executor_enabled: config.rust_restore_executor_enabled,
            provider_validation_public_https_only: config.provider_validation_public_https_only,
            auth_secret_key: config.auth.secret_key.clone(),
            auth_access_ttl_minutes: config.auth.access_ttl_minutes,
            auth_refresh_ttl_days: config.auth.refresh_ttl_days,
            bcrypt_cost: config.auth.bcrypt_cost,
        })
    }

    pub fn from_env(runtime_mode: RuntimeMode) -> Result<Self, CandidateWriteError> {
        let config = ApiShellConfig::from_env_with_runtime_mode_override(Some(
            RuntimeOwnershipMode::from_runtime_mode(runtime_mode),
        ))
        .map_err(map_api_shell_config_error)?;
        Self::from_api_shell_config(&config)
    }
}

fn map_api_shell_config_error(error: ConfigError) -> CandidateWriteError {
    match error {
        ConfigError::MissingSetting(name) => CandidateWriteError::MissingConfig(name),
        ConfigError::Invalid(message) => CandidateWriteError::InvalidInput(message.to_string()),
    }
}

fn candidate_runtime_assets_required(runtime_mode: RuntimeMode, rust_role: Option<&str>) -> bool {
    matches!(runtime_mode, RuntimeMode::CandidateWrite)
        || matches!(
            rust_role,
            Some(
                "export-worker"
                    | "backup-worker"
                    | "backup-cron-scheduler"
                    | "backup-cron-scheduler-once"
                    | "moments-diary-cron-scheduler-preview"
                    | "moments-diary-cron-scheduler-enqueue-once"
                    | "moments-diary-cron-scheduler-duplicate-probe"
                    | "moments-diary-cron-scheduler"
                    | "moments-diary-worker-claim-once"
                    | "moments-diary-worker-dispose-once"
                    | "moments-diary-worker"
                    | "restore-worker"
                    | "maintenance-worker"
                    | "maintenance-error-log-cleanup-worker-claim-once"
                    | "maintenance-error-log-cleanup-worker-dispose-once"
            )
        )
}

fn required_config_value(name: &'static str, value: &str) -> Result<String, CandidateWriteError> {
    let trimmed = value.trim();
    if trimmed.is_empty() {
        return Err(CandidateWriteError::MissingConfig(name));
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

fn build_export_execute_payload(request: &CandidateExportExecuteRequest) -> serde_json::Value {
    build_artifact_worker_queue_payload(
        EXPORT_EXECUTE_TASK_NAME,
        json!({
            "user_id": request.user_id.to_string(),
            "job_id": request.job_id.to_string(),
        }),
    )
}

fn build_backup_execute_payload(request: &CandidateBackupExecuteRequest) -> serde_json::Value {
    build_artifact_worker_queue_payload(
        BACKUP_EXECUTE_TASK_NAME,
        json!({
            "user_id": request.user_id.to_string(),
            "job_id": request.job_id.to_string(),
            "target_date": request.target_date,
        }),
    )
}

fn build_python_restore_execute_payload(
    request: &CandidateRestoreStartRequest,
) -> serde_json::Value {
    build_queue_payload(
        PYTHON_RESTORE_EXECUTE_TASK_NAME,
        json!({
            "user_id": request.user_id.to_string(),
            "filename": request.filename,
        }),
    )
}

fn build_restore_execute_payload(request: &CandidateRestoreExecuteRequest) -> serde_json::Value {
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
) -> Result<String, CandidateWriteError> {
    Ok(NaiveDate::parse_from_str(target_date, "%Y-%m-%d")
        .map_err(|_| {
            CandidateWriteError::InvalidInput("backup target_date must use YYYY-MM-DD".to_string())
        })?
        .format("%Y-%m-%d")
        .to_string())
}

fn validate_restore_archive_filename(filename: &str) -> Result<(), CandidateWriteError> {
    if !is_restore_archive_filename(filename) {
        return Err(CandidateWriteError::InvalidInput(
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
) -> Result<(), CandidateWriteError> {
    if !is_restore_archive_filename(filename)
        || !filename.starts_with(&format!("import-{user_id}-"))
    {
        return Err(CandidateWriteError::InvalidInput(
            IMPORT_ARCHIVE_FILENAME_BASENAME_ERROR.to_string(),
        ));
    }
    Ok(())
}

fn validate_import_mode(mode: &str) -> Result<(), CandidateWriteError> {
    if mode != "replace" {
        return Err(CandidateWriteError::InvalidInput(
            "import mode must be replace".to_string(),
        ));
    }
    Ok(())
}

pub type LiveCandidateWriteService =
    CandidateWriteService<SqlxCandidateWriteRepository, RedisCandidateWriteQueue>;

#[derive(Debug, Clone, PartialEq)]
struct CandidateTextGenerateExecution {
    response: CandidateTextGenerateResponse,
    token_usage: TokenUsageLedgerWrite,
}

#[async_trait]
trait CandidateTextGateway: Send + Sync {
    async fn generate_text(
        &self,
        request: &CandidateTextGenerateRequest,
    ) -> Result<CandidateTextGenerateExecution, CandidateWriteError>;
}
struct LiveCandidateTextGateway {
    resolver: Arc<dyn TextRuntimeResolver>,
    client: Client,
    encryption_key_b64: String,
    openai_compat_litellm_enabled: bool,
}

impl LiveCandidateTextGateway {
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
struct DisabledCandidateTextGateway;

#[async_trait]
impl CandidateTextGateway for DisabledCandidateTextGateway {
    async fn generate_text(
        &self,
        _request: &CandidateTextGenerateRequest,
    ) -> Result<CandidateTextGenerateExecution, CandidateWriteError> {
        Err(CandidateWriteError::InvalidInput(
            "candidate text gateway is not configured".to_string(),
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
impl CandidateTextGateway for LiveCandidateTextGateway {
    async fn generate_text(
        &self,
        request: &CandidateTextGenerateRequest,
    ) -> Result<CandidateTextGenerateExecution, CandidateWriteError> {
        let runtime_request = match request.model_preset_id {
            Some(preset_id) => {
                self.resolver
                    .resolve_for_preset(request.user_id, &request.task_type, preset_id)
                    .await
            }
            None => {
                self.resolver
                    .resolve_for_user_task(request.user_id, &request.task_type)
                    .await
            }
        }
        .map_err(CandidateWriteError::TextRuntime)?;

        let resolved = resolve_text_runtime_request(
            runtime_request,
            &self.encryption_key_b64,
            self.openai_compat_litellm_enabled,
        )
        .map_err(CandidateWriteError::TextRuntime)?;

        let provider = resolved.provider.clone();
        let model = resolved.model.clone();
        let base_url = resolved.base_url.clone();
        let pricing = resolved.pricing.clone();
        let ExecutedTextRuntime { response, .. } = execute_text_runtime_with_thinking_mode(
            &self.client,
            resolved,
            &request.prompt,
            request.max_tokens,
            request.temperature,
            request.top_p,
            request.reasoning_effort.as_deref(),
            &request.thinking_mode,
        )
        .await
        .map_err(CandidateWriteError::TextRuntime)?;

        let estimated_cost = calculate_estimated_cost(
            response.prompt_tokens,
            response.cache_write_prompt_tokens,
            response.cache_read_prompt_tokens,
            response.completion_tokens,
            &pricing.pricing,
        );

        let token_usage = TokenUsageLedgerWrite {
            user_id: request.user_id,
            conversation_id: request.conversation_id,
            model_preset_id: Some(pricing.model_preset_id),
            provider: provider.clone(),
            model: model.clone(),
            task_type: request.task_type.clone(),
            prompt_tokens: response.prompt_tokens,
            cache_write_prompt_tokens: response.cache_write_prompt_tokens,
            cache_read_prompt_tokens: response.cache_read_prompt_tokens,
            completion_tokens: response.completion_tokens,
            total_tokens: response.total_tokens,
            estimated_cost,
        };

        Ok(CandidateTextGenerateExecution {
            response: CandidateTextGenerateResponse {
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
pub trait CandidateWriteRepository: Send + Sync {
    async fn insert_assistant_message(
        &self,
        request: &CandidateMessageStartRequest,
    ) -> Result<CandidateMessageRecord, CandidateWriteError>;

    async fn update_chat_message_content(
        &self,
        request: &CandidateMessageContentRequest,
    ) -> Result<(), CandidateWriteError>;

    async fn cancel_chat_message(
        &self,
        request: &CandidateMessageCancelRequest,
    ) -> Result<CandidateMessageCancelResponse, CandidateWriteError>;

    async fn finalize_chat_message(
        &self,
        request: &CandidateChatFinalizeRequest,
    ) -> Result<(), CandidateWriteError>;

    async fn insert_token_usage_entry(
        &self,
        plan: &ChatStreamWritePlan,
    ) -> Result<CandidateTokenLedgerEntry, CandidateWriteError>;

    async fn insert_token_usage_write(
        &self,
        usage: &TokenUsageLedgerWrite,
    ) -> Result<CandidateTokenLedgerEntry, CandidateWriteError>;

    async fn begin_backup_runtime(
        &self,
        _request: &CandidateBackupStartRequest,
    ) -> Result<CandidateBackupStartResponse, CandidateWriteError> {
        Err(CandidateWriteError::InvalidInput(
            "backup runtime start is not configured".to_string(),
        ))
    }

    async fn execute_backup_runtime(
        &self,
        _request: &CandidateBackupExecuteRequest,
        _storage_path: &str,
    ) -> Result<CandidateBackupExecuteResponse, CandidateWriteError> {
        Err(CandidateWriteError::InvalidInput(
            "backup runtime execution is not configured".to_string(),
        ))
    }

    async fn mark_backup_runtime_failed(
        &self,
        _job_id: Uuid,
        _error_message: &str,
    ) -> Result<(), CandidateWriteError> {
        Ok(())
    }

    async fn begin_restore_runtime(
        &self,
        _request: &CandidateRestoreStartRequest,
    ) -> Result<CandidateRestoreStartResponse, CandidateWriteError> {
        Err(CandidateWriteError::InvalidInput(
            "restore runtime start is not configured".to_string(),
        ))
    }

    async fn execute_restore_runtime_import(
        &self,
        _request: &CandidateRestoreExecuteRequest,
        _storage_path: &str,
    ) -> Result<CandidateRestoreRuntimeImportOutcome, CandidateWriteError> {
        Err(CandidateWriteError::InvalidInput(
            "restore runtime execution is not configured".to_string(),
        ))
    }

    async fn mark_restore_runtime_completed(
        &self,
        _job_id: Uuid,
        _result: &CandidateRestoreExecuteResponse,
    ) -> Result<(), CandidateWriteError> {
        Ok(())
    }

    async fn mark_restore_runtime_failed(
        &self,
        _job_id: Uuid,
        _error_message: &str,
    ) -> Result<(), CandidateWriteError> {
        Ok(())
    }

    async fn execute_import_upload_archive(
        &self,
        _request: &CandidateImportExecuteRequest,
        _storage_path: &str,
    ) -> Result<CandidateRestoreRuntimeImportOutcome, CandidateWriteError> {
        Err(CandidateWriteError::InvalidInput(
            "import upload execution is not configured".to_string(),
        ))
    }

    async fn mark_import_upload_completed(
        &self,
        _job_id: Uuid,
        _result: &CandidateImportExecuteResponse,
    ) -> Result<(), CandidateWriteError> {
        Ok(())
    }

    async fn begin_export_runtime(
        &self,
        _request: &CandidateExportStartRequest,
    ) -> Result<CandidateExportStartResponse, CandidateWriteError> {
        Err(CandidateWriteError::InvalidInput(
            "export runtime start is not configured".to_string(),
        ))
    }

    async fn execute_export_runtime(
        &self,
        _request: &CandidateExportExecuteRequest,
        _storage_path: &str,
    ) -> Result<CandidateExportExecuteResponse, CandidateWriteError> {
        Err(CandidateWriteError::InvalidInput(
            "export runtime execution is not configured".to_string(),
        ))
    }

    async fn mark_export_runtime_failed(
        &self,
        _job_id: Uuid,
        _error_message: &str,
    ) -> Result<(), CandidateWriteError> {
        Ok(())
    }
}

pub struct SqlxCandidateWriteRepository {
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
        CleanupSkipReason::CandidatePathMismatch => "candidate_path_mismatch",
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

fn cleanup_skipped_artifact(skipped: &CleanupSkippedCandidate) -> CandidateCleanupSkippedArtifact {
    CandidateCleanupSkippedArtifact {
        filename: skipped.candidate.filename.clone(),
        reason: cleanup_skip_reason_label(skipped.reason).to_string(),
    }
}

fn candidate_cleanup_safety_observation_from_contract(
    observation: CleanupExecutionSafetyObservation,
) -> CandidateCleanupSafetyObservation {
    CandidateCleanupSafetyObservation {
        duplicate_deletion_observed: observation.duplicate_deletion_observed,
        visibility_orphan_observed: observation.visibility_orphan_observed,
        removed_candidate_paths_unique: observation.removed_candidate_paths_unique,
        removed_candidates_confined_to_scope: observation.removed_candidates_confined_to_scope,
        owner_scope_enforced: observation.owner_scope_enforced,
        outside_scope_skip_count: observation.outside_scope_skip_count,
        orphan_metadata_check_status: observation.orphan_metadata_check_status,
        observation: "candidate_write cleanup summary only records executable filesystem-side safety observations, removed-path confinement, and same-user scope evidence; it does not prove DB metadata orphan absence, old-cleaner disablement, cleanup handoff, storage ownership transfer, broad /api cutover, or Python retirement".to_string(),
    }
}

fn cleanup_safety_observation(
    report: &CleanupExecutionReport,
) -> CandidateCleanupSafetyObservation {
    candidate_cleanup_safety_observation_from_contract(cleanup_execution_safety_observation(report))
}

fn cleanup_execution_summary(report: &CleanupExecutionReport) -> CandidateCleanupExecutionSummary {
    CandidateCleanupExecutionSummary {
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
) -> CandidateCleanupRetentionExecuteResponse {
    let cleanup = cleanup_execution_summary(&report);
    CandidateCleanupRetentionExecuteResponse {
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
        stop_line: CANDIDATE_CLEANUP_RETENTION_EXECUTE_STOP_LINE.to_string(),
    }
}

pub fn cleanup_quarantine_rollback_drill_response_from_reports(
    quarantine_report: CleanupQuarantineReport,
    restore_report: CleanupQuarantineRestoreReport,
) -> CandidateCleanupQuarantineRollbackDrillResponse {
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

    CandidateCleanupQuarantineRollbackDrillResponse {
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
        old_python_cleaner_disabled: false,
        cleanup_handoff: false,
        storage_artifact_handoff: false,
        broad_api_cutover: false,
        phase5_decommission: false,
        python_retirement: false,
        stop_line: format!(
            "{} {}",
            CANDIDATE_CLEANUP_QUARANTINE_ROLLBACK_DRILL_STOP_LINE,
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
    summary: &CandidateCleanupExecutionSummary,
) -> Result<Value, CandidateWriteError> {
    serde_json::to_value(summary).map_err(CandidateWriteError::Serialization)
}

pub fn write_storage_archive(
    archive_path: &Path,
    payload: &Value,
    uploads_root: &Path,
) -> Result<u64, CandidateWriteError> {
    write_storage_archive_with_hindsight(archive_path, payload, uploads_root, &[])
}

fn write_storage_archive_with_hindsight(
    archive_path: &Path,
    payload: &Value,
    uploads_root: &Path,
    hindsight_banks: &[HindsightBankArchive],
) -> Result<u64, CandidateWriteError> {
    if let Some(parent) = archive_path.parent() {
        ensure_storage_archive_output_parent_no_follow(parent)?;
    }
    if let Some(parent) = uploads_root.parent()
        && fs::symlink_metadata(parent).is_ok_and(|metadata| metadata.file_type().is_symlink())
    {
        return Err(CandidateWriteError::ArchivePath(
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
            return Err(CandidateWriteError::ArchivePath(format!(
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
            let entry = entry.map_err(|err| CandidateWriteError::ArchivePath(err.to_string()))?;
            let path = entry.path();
            if !storage_archive_upload_entry_is_regular_file_no_follow(path) {
                continue;
            }
            let relative = path
                .strip_prefix(uploads_root)
                .map_err(|err| CandidateWriteError::ArchivePath(err.to_string()))?;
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

fn ensure_storage_archive_output_parent_no_follow(path: &Path) -> Result<(), CandidateWriteError> {
    if path.as_os_str().is_empty() {
        return Ok(());
    }
    if path
        .components()
        .any(|component| matches!(component, std::path::Component::ParentDir))
    {
        return Err(CandidateWriteError::ArchivePath(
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
                        fs::symlink_metadata(&current).map_err(CandidateWriteError::ArchiveIo)?;
                    ensure_storage_archive_output_parent_metadata_no_follow(metadata.file_type())?;
                    break;
                };
                missing_descendants.push(name.to_os_string());
                if !current.pop() {
                    return Err(CandidateWriteError::ArchiveIo(err));
                }
            }
            Err(err) => return Err(CandidateWriteError::ArchiveIo(err)),
        }
    }

    while let Some(descendant) = missing_descendants.pop() {
        current.push(descendant);
        match fs::create_dir(&current) {
            Ok(()) => {}
            Err(err) if err.kind() == std::io::ErrorKind::AlreadyExists => {}
            Err(err) => return Err(CandidateWriteError::ArchiveIo(err)),
        }
        let metadata = fs::symlink_metadata(&current).map_err(CandidateWriteError::ArchiveIo)?;
        ensure_storage_archive_output_parent_metadata_no_follow(metadata.file_type())?;
    }

    Ok(())
}

fn ensure_storage_archive_output_parent_metadata_no_follow(
    file_type: fs::FileType,
) -> Result<(), CandidateWriteError> {
    if file_type.is_symlink() {
        return Err(CandidateWriteError::ArchivePath(
            "archive output parent must not be a symlink".to_string(),
        ));
    }
    if !file_type.is_dir() {
        return Err(CandidateWriteError::ArchivePath(
            "archive output parent must be a directory".to_string(),
        ));
    }
    Ok(())
}

fn create_storage_archive_output_file(path: &Path) -> Result<fs::File, CandidateWriteError> {
    if fs::symlink_metadata(path).is_ok_and(|metadata| metadata.file_type().is_symlink()) {
        return Err(CandidateWriteError::ArchivePath(
            "archive output path must not be a symlink".to_string(),
        ));
    }
    fs::File::create(path).map_err(CandidateWriteError::ArchiveIo)
}

impl SqlxCandidateWriteRepository {
    pub fn new(pool: PgPool) -> Result<Self, HindsightError> {
        Ok(Self {
            pool,
            hindsight: build_hindsight_client_from_env()?,
        })
    }

    #[cfg(test)]
    fn new_with_hindsight(pool: PgPool, hindsight: Arc<dyn HindsightPort>) -> Self {
        Self { pool, hindsight }
    }

    async fn load_export_archive_data(
        &self,
        user_id: Uuid,
        uploads_root: PathBuf,
    ) -> Result<ExportArchiveData, CandidateWriteError> {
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
    ) -> Result<CandidateCleanupExecutionSummary, CandidateWriteError> {
        const KEEP: usize = 10;
        let scope = cleanup_artifact_scope(storage_root, CleanupArtifactClass::Export, user_id)
            .map_err(|err| CandidateWriteError::InvalidInput(err.to_string()))?;
        let plan = plan_cleanup_candidates_for_scope(&scope, KEEP)?;
        self.remove_planned_cleanup_candidates(plan).await
    }

    async fn remove_planned_cleanup_candidates(
        &self,
        plan: CleanupCandidatePlan,
    ) -> Result<CandidateCleanupExecutionSummary, CandidateWriteError> {
        let report = execute_cleanup_candidate_plan(plan)?;
        Ok(cleanup_execution_summary(&report))
    }

    async fn cleanup_old_backups_for_user(
        &self,
        storage_root: &Path,
        user_id: Uuid,
    ) -> Result<CandidateCleanupExecutionSummary, CandidateWriteError> {
        const KEEP: usize = 7;
        let scope = cleanup_artifact_scope(storage_root, CleanupArtifactClass::Backup, user_id)
            .map_err(|err| CandidateWriteError::InvalidInput(err.to_string()))?;
        let plan = plan_cleanup_candidates_for_scope(&scope, KEEP)?;
        self.remove_planned_cleanup_candidates(plan).await
    }

    async fn execute_restore_import_archive_path(
        &self,
        user_id: Uuid,
        job_id: Uuid,
        archive_path: &Path,
        storage_root: &Path,
    ) -> Result<CandidateRestoreRuntimeImportOutcome, CandidateWriteError> {
        let result = async {
            let payload = read_restore_archive_payload(archive_path)
                .map_err(restore_archive_inspection_error)?;
            let data_json = payload.data_json.as_object().ok_or_else(|| {
                CandidateWriteError::InvalidInput(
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
                return Err(CandidateWriteError::NotFound("User not found".to_string()));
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
                    CandidateWriteError::ArchivePath(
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
                    CandidateWriteError::InvalidInput(format!(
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

            Ok::<_, CandidateWriteError>((Vec::new(), upload_stage))
        }
        .await;

        match result {
            Ok((rebuild_character_ids, upload_stage)) => Ok(CandidateRestoreRuntimeImportOutcome {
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
                Ok(CandidateRestoreRuntimeImportOutcome {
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
    ) -> Result<u64, CandidateWriteError> {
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
    ) -> Result<CandidateTokenLedgerEntry, CandidateWriteError> {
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
        .bind(i32::try_from(usage.prompt_tokens).expect("prompt_tokens should fit i32"))
        .bind(
            i32::try_from(usage.cache_write_prompt_tokens)
                .expect("cache_write_prompt_tokens should fit i32"),
        )
        .bind(
            i32::try_from(usage.cache_read_prompt_tokens)
                .expect("cache_read_prompt_tokens should fit i32"),
        )
        .bind(i32::try_from(usage.completion_tokens).expect("completion_tokens should fit i32"))
        .bind(i32::try_from(usage.total_tokens).expect("total_tokens should fit i32"))
        .bind(usage.estimated_cost)
        .fetch_one(&self.pool)
        .await?;

        Ok(CandidateTokenLedgerEntry {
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

fn quote_sql_identifier(identifier: &str) -> Result<String, CandidateWriteError> {
    if identifier.is_empty()
        || !identifier
            .bytes()
            .all(|byte| byte == b'_' || byte.is_ascii_alphanumeric())
    {
        return Err(CandidateWriteError::InvalidInput(format!(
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
) -> Result<(), CandidateWriteError> {
    for row in rows {
        let row = row.as_object_mut().ok_or_else(|| {
            CandidateWriteError::InvalidInput(format!(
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
) -> Result<Vec<Value>, CandidateWriteError> {
    let Some(value) = data_json.get(table_name) else {
        return Ok(vec![]);
    };
    let Some(rows) = value.as_array() else {
        return Err(CandidateWriteError::InvalidInput(format!(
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
) -> Result<Vec<(Uuid, Uuid)>, CandidateWriteError> {
    let Some(rows) = data_json.get("conversations") else {
        return Ok(Vec::new());
    };
    let rows = rows.as_array().ok_or_else(|| {
        CandidateWriteError::InvalidInput(
            "restore table conversations must be a JSON array".to_string(),
        )
    })?;
    rows.iter()
        .filter_map(|row| {
            let row = match row.as_object() {
                Some(row) => row,
                None => {
                    return Some(Err(CandidateWriteError::InvalidInput(
                        "restore table conversations rows must be JSON objects".to_string(),
                    )));
                }
            };
            let Some(head_value) = row.get("active_message_id") else {
                return None;
            };
            if head_value.is_null() {
                return None;
            }
            let parse_uuid = |field_name: &str, value: Option<&Value>| {
                value
                    .and_then(Value::as_str)
                    .and_then(|value| Uuid::parse_str(value).ok())
                    .filter(|value| !value.is_nil())
                    .ok_or_else(|| {
                        CandidateWriteError::InvalidInput(format!(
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
) -> Result<String, CandidateWriteError> {
    Ok(format!(
        "DELETE FROM {} WHERE user_id = $1",
        quote_sql_identifier(table_name)?
    ))
}

fn build_restore_insert_table_query(table_name: &str) -> Result<String, CandidateWriteError> {
    let quoted_table = quote_sql_identifier(table_name)?;
    Ok(format!(
        "INSERT INTO {quoted_table} SELECT * FROM jsonb_populate_recordset(NULL::{quoted_table}, $1::jsonb)"
    ))
}

fn restore_archive_inspection_error(
    err: crate::restore_archive::RestoreArchiveInspectionError,
) -> CandidateWriteError {
    CandidateWriteError::InvalidInput(err.to_string())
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
) -> Result<(), CandidateWriteError> {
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
        return Err(CandidateWriteError::InvalidInput(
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
) -> Result<(), CandidateWriteError> {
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
        return Err(CandidateWriteError::InvalidInput(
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
) -> Result<(), CandidateWriteError> {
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
        return Err(CandidateWriteError::InvalidInput(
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
) -> Result<Option<Uuid>, CandidateWriteError> {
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
) -> Result<(), CandidateWriteError> {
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
) -> Result<(), CandidateWriteError> {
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
) -> Result<(), CandidateWriteError> {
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
            return Err(CandidateWriteError::InvalidInput(format!(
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
) -> Result<(), CandidateWriteError> {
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

fn restore_runtime_error_text(err: &CandidateWriteError) -> String {
    let raw = match err {
        CandidateWriteError::NotFound(detail) | CandidateWriteError::InvalidInput(detail) => {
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
) -> Result<bool, CandidateWriteError> {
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
impl CandidateWriteRepository for SqlxCandidateWriteRepository {
    async fn insert_assistant_message(
        &self,
        request: &CandidateMessageStartRequest,
    ) -> Result<CandidateMessageRecord, CandidateWriteError> {
        let mut tx = self.pool.begin().await?;
        let conversation_exists =
            sqlx::query_scalar::<_, Uuid>("SELECT id FROM conversations WHERE id = $1 FOR UPDATE")
                .bind(request.conversation_id)
                .fetch_optional(tx.as_mut())
                .await?
                .is_some();
        if !conversation_exists {
            return Err(CandidateWriteError::NotFound(
                "Conversation not found".to_string(),
            ));
        }

        let parent = sqlx::query_as::<_, (String, bool, bool)>(CANDIDATE_PARENT_LOCK_QUERY)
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

        Ok(CandidateMessageRecord {
            id: row.get("id"),
            conversation_id: row.get("conversation_id"),
            role: row.get("role"),
        })
    }

    async fn finalize_chat_message(
        &self,
        request: &CandidateChatFinalizeRequest,
    ) -> Result<(), CandidateWriteError> {
        let mut tx = self.pool.begin().await?;
        if !lock_writable_assistant_branch(&mut tx, request.assistant_message_id).await? {
            return Err(CandidateWriteError::NotFound(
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
            return Err(CandidateWriteError::NotFound(
                "Assistant message is no longer writable".to_string(),
            ));
        }
        tx.commit().await?;
        Ok(())
    }

    async fn update_chat_message_content(
        &self,
        request: &CandidateMessageContentRequest,
    ) -> Result<(), CandidateWriteError> {
        let mut tx = self.pool.begin().await?;
        if !lock_writable_assistant_branch(&mut tx, request.assistant_message_id).await? {
            return Err(CandidateWriteError::NotFound(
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
            return Err(CandidateWriteError::NotFound(
                "Assistant message is no longer writable".to_string(),
            ));
        }
        tx.commit().await?;
        Ok(())
    }

    async fn cancel_chat_message(
        &self,
        request: &CandidateMessageCancelRequest,
    ) -> Result<CandidateMessageCancelResponse, CandidateWriteError> {
        let mut tx = self.pool.begin().await?;

        let conversation =
            sqlx::query("SELECT active_message_id FROM conversations WHERE id = $1 FOR UPDATE")
                .bind(request.conversation_id)
                .fetch_optional(tx.as_mut())
                .await?;
        let Some(conversation) = conversation else {
            tx.commit().await?;
            return Ok(CandidateMessageCancelResponse {
                assistant_message_id: request.assistant_message_id,
                outcome: CandidateMessageCancelOutcome::AlreadyAbsent,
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
            return Ok(CandidateMessageCancelResponse {
                assistant_message_id: request.assistant_message_id,
                outcome: CandidateMessageCancelOutcome::AlreadyAbsent,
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
            return Ok(CandidateMessageCancelResponse {
                assistant_message_id: request.assistant_message_id,
                outcome: CandidateMessageCancelOutcome::AlreadyAbsent,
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
            return Ok(CandidateMessageCancelResponse {
                assistant_message_id: request.assistant_message_id,
                outcome: CandidateMessageCancelOutcome::AlreadyFinalized,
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
                return Err(CandidateWriteError::Database(sqlx::Error::Protocol(
                    "cancelled message partial-content compare-and-set failed".to_string(),
                )));
            }
            tx.commit().await?;
            return Ok(CandidateMessageCancelResponse {
                assistant_message_id: request.assistant_message_id,
                outcome: CandidateMessageCancelOutcome::PartialPersisted,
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
            return Err(CandidateWriteError::Database(sqlx::Error::Protocol(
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
        Ok(CandidateMessageCancelResponse {
            assistant_message_id: request.assistant_message_id,
            outcome: CandidateMessageCancelOutcome::SoftDeleted,
            restored_message_id,
        })
    }

    async fn insert_token_usage_entry(
        &self,
        plan: &ChatStreamWritePlan,
    ) -> Result<CandidateTokenLedgerEntry, CandidateWriteError> {
        self.insert_token_usage_row(&plan.token_usage).await
    }

    async fn insert_token_usage_write(
        &self,
        usage: &TokenUsageLedgerWrite,
    ) -> Result<CandidateTokenLedgerEntry, CandidateWriteError> {
        self.insert_token_usage_row(usage).await
    }

    async fn begin_backup_runtime(
        &self,
        request: &CandidateBackupStartRequest,
    ) -> Result<CandidateBackupStartResponse, CandidateWriteError> {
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

        Ok(CandidateBackupStartResponse {
            job_id: job_id.to_string(),
            status: "pending".to_string(),
            target_date,
        })
    }

    async fn execute_backup_runtime(
        &self,
        request: &CandidateBackupExecuteRequest,
        storage_path: &str,
    ) -> Result<CandidateBackupExecuteResponse, CandidateWriteError> {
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
            return Err(CandidateWriteError::NotFound(
                "Backup job not found".to_string(),
            ));
        }

        let storage_root = PathBuf::from(storage_path);
        let backups_scope =
            cleanup_artifact_scope(&storage_root, CleanupArtifactClass::Backup, request.user_id)
                .map_err(|err| CandidateWriteError::InvalidInput(err.to_string()))?;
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
            let cleaned = self
                .cleanup_old_backups_for_user(&storage_root, backups_scope.owner_user_id)
                .await?;
            Ok::<(u64, CandidateCleanupExecutionSummary), CandidateWriteError>((size, cleaned))
        }
        .await;

        match result {
            Ok((size, cleanup)) => {
                let filename = archive_path
                    .file_name()
                    .and_then(|v| v.to_str())
                    .ok_or_else(|| {
                        CandidateWriteError::ArchivePath("invalid backup filename".to_string())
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
                Ok(CandidateBackupExecuteResponse {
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
                Ok(CandidateBackupExecuteResponse {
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
    ) -> Result<(), CandidateWriteError> {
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
        request: &CandidateRestoreStartRequest,
    ) -> Result<CandidateRestoreStartResponse, CandidateWriteError> {
        let filename = request.filename.trim();
        if filename.is_empty() {
            return Err(CandidateWriteError::InvalidInput(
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

        Ok(CandidateRestoreStartResponse {
            job_id: job_id.to_string(),
            status: "pending".to_string(),
            message: RESTORE_START_MESSAGE.to_string(),
        })
    }

    async fn execute_restore_runtime_import(
        &self,
        request: &CandidateRestoreExecuteRequest,
        storage_path: &str,
    ) -> Result<CandidateRestoreRuntimeImportOutcome, CandidateWriteError> {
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
            return Err(CandidateWriteError::NotFound(
                "Restore job not found".to_string(),
            ));
        }

        let storage_root = PathBuf::from(storage_path);
        let backups_scope =
            cleanup_artifact_scope(&storage_root, CleanupArtifactClass::Backup, request.user_id)
                .map_err(|err| CandidateWriteError::InvalidInput(err.to_string()))?;
        let archive_path = backups_scope.directory.join(&request.filename);

        let result = async {
            if !restore_backup_archive_in_scope_is_regular_file_no_follow(
                &storage_root,
                request.user_id,
                &archive_path,
            ) {
                return Err(CandidateWriteError::NotFound(
                    "Backup not found".to_string(),
                ));
            }

            let payload = read_restore_archive_payload(&archive_path)
                .map_err(restore_archive_inspection_error)?;
            let data_json = payload.data_json.as_object().ok_or_else(|| {
                CandidateWriteError::InvalidInput(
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
                return Err(CandidateWriteError::NotFound("User not found".to_string()));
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

            Ok::<_, CandidateWriteError>((import_plan.rebuild_character_ids, upload_stage))
        }
        .await;

        match result {
            Ok((rebuild_character_ids, upload_stage)) => Ok(CandidateRestoreRuntimeImportOutcome {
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
                Ok(CandidateRestoreRuntimeImportOutcome {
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
        result: &CandidateRestoreExecuteResponse,
    ) -> Result<(), CandidateWriteError> {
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
            return Err(CandidateWriteError::NotFound(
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
    ) -> Result<(), CandidateWriteError> {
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
        request: &CandidateImportExecuteRequest,
        storage_path: &str,
    ) -> Result<CandidateRestoreRuntimeImportOutcome, CandidateWriteError> {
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
            return Ok(CandidateRestoreRuntimeImportOutcome {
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
        result: &CandidateImportExecuteResponse,
    ) -> Result<(), CandidateWriteError> {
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
            return Err(CandidateWriteError::NotFound(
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
        request: &CandidateExportStartRequest,
    ) -> Result<CandidateExportStartResponse, CandidateWriteError> {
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

        Ok(CandidateExportStartResponse {
            job_id: job_id.to_string(),
            status: "pending".to_string(),
            message: EXPORT_START_MESSAGE.to_string(),
        })
    }

    async fn execute_export_runtime(
        &self,
        request: &CandidateExportExecuteRequest,
        storage_path: &str,
    ) -> Result<CandidateExportExecuteResponse, CandidateWriteError> {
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
            return Err(CandidateWriteError::NotFound(
                "Export job not found".to_string(),
            ));
        }

        let storage_root = PathBuf::from(storage_path);
        let exports_scope =
            cleanup_artifact_scope(&storage_root, CleanupArtifactClass::Export, request.user_id)
                .map_err(|err| CandidateWriteError::InvalidInput(err.to_string()))?;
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
            let cleaned = self
                .cleanup_old_exports_for_user(&storage_root, exports_scope.owner_user_id)
                .await?;
            Ok::<(u64, CandidateCleanupExecutionSummary), CandidateWriteError>((size, cleaned))
        }
        .await;

        match result {
            Ok((size, cleanup)) => {
                let filename = archive_path
                    .file_name()
                    .and_then(|v| v.to_str())
                    .ok_or_else(|| {
                        CandidateWriteError::ArchivePath("invalid export filename".to_string())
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
                Ok(CandidateExportExecuteResponse {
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
                Ok(CandidateExportExecuteResponse {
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
    ) -> Result<(), CandidateWriteError> {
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
pub trait CandidateWriteQueue: Send + Sync {
    async fn enqueue_export_runtime(
        &self,
        request: &CandidateExportExecuteRequest,
    ) -> Result<(), CandidateWriteError>;

    async fn enqueue_backup_runtime(
        &self,
        request: &CandidateBackupExecuteRequest,
    ) -> Result<(), CandidateWriteError>;

    async fn enqueue_restore_runtime(
        &self,
        request: &CandidateRestoreStartRequest,
        job_id: Uuid,
    ) -> Result<(), CandidateWriteError>;
}

pub struct RedisCandidateWriteQueue {
    client: redis::Client,
    task_queue_name: String,
    export_queue_name: String,
    backup_queue_name: String,
    restore_queue_name: String,
    rust_restore_executor_enabled: bool,
}

pub struct RedisCandidateWriteQueueNames {
    pub task_queue_name: String,
    pub export_queue_name: String,
    pub backup_queue_name: String,
    pub restore_queue_name: String,
}

fn validate_redis_list_queue_name(
    queue_name: &str,
    queue_label: &'static str,
) -> Result<(), CandidateWriteError> {
    if queue_name.trim().is_empty() {
        return Err(CandidateWriteError::InvalidInput(format!(
            "{queue_label} Redis queue name must not be empty"
        )));
    }
    if queue_name != queue_name.trim() {
        return Err(CandidateWriteError::InvalidInput(format!(
            "{queue_label} Redis queue name must not include surrounding whitespace"
        )));
    }
    Ok(())
}

impl RedisCandidateWriteQueue {
    pub fn new(
        redis_url: &str,
        queue_names: RedisCandidateWriteQueueNames,
        rust_restore_executor_enabled: bool,
    ) -> Result<Self, CandidateWriteError> {
        let client = redis::Client::open(redis_url)?;
        validate_redis_list_queue_name(&queue_names.task_queue_name, "taskiq")?;
        validate_redis_list_queue_name(&queue_names.export_queue_name, "export")?;
        validate_redis_list_queue_name(&queue_names.backup_queue_name, "backup")?;
        validate_redis_list_queue_name(&queue_names.restore_queue_name, "restore")?;
        Ok(Self {
            client,
            task_queue_name: queue_names.task_queue_name,
            export_queue_name: queue_names.export_queue_name,
            backup_queue_name: queue_names.backup_queue_name,
            restore_queue_name: queue_names.restore_queue_name,
            rust_restore_executor_enabled,
        })
    }
}

#[async_trait]
impl CandidateWriteQueue for RedisCandidateWriteQueue {
    async fn enqueue_export_runtime(
        &self,
        request: &CandidateExportExecuteRequest,
    ) -> Result<(), CandidateWriteError> {
        let payload = build_export_execute_payload(request);
        let encoded = serde_json::to_string(&payload)?;
        let mut conn = self.client.get_multiplexed_async_connection().await?;
        let _: i64 = conn.lpush(&self.export_queue_name, encoded).await?;
        Ok(())
    }

    async fn enqueue_backup_runtime(
        &self,
        request: &CandidateBackupExecuteRequest,
    ) -> Result<(), CandidateWriteError> {
        let payload = build_backup_execute_payload(request);
        let encoded = serde_json::to_string(&payload)?;
        let mut conn = self.client.get_multiplexed_async_connection().await?;
        let _: i64 = conn.lpush(&self.backup_queue_name, encoded).await?;
        Ok(())
    }

    async fn enqueue_restore_runtime(
        &self,
        request: &CandidateRestoreStartRequest,
        job_id: Uuid,
    ) -> Result<(), CandidateWriteError> {
        let payload = if self.rust_restore_executor_enabled {
            build_restore_execute_payload(&CandidateRestoreExecuteRequest {
                user_id: request.user_id,
                job_id,
                filename: request.filename.clone(),
            })
        } else {
            build_python_restore_execute_payload(request)
        };
        let encoded = serde_json::to_string(&payload)?;
        let mut conn = self.client.get_multiplexed_async_connection().await?;
        let queue_name = if self.rust_restore_executor_enabled {
            &self.restore_queue_name
        } else {
            &self.task_queue_name
        };
        let _: i64 = conn.lpush(queue_name, encoded).await?;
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
) -> Result<ArtifactWorkerFailureDisposition<T>, CandidateWriteError> {
    if envelope.max_attempts == 0 || envelope.attempts > envelope.max_attempts {
        return Err(CandidateWriteError::InvalidInput(
            "artifact worker attempt budget is invalid".to_string(),
        ));
    }
    envelope.attempts = envelope.attempts.saturating_add(1);
    if envelope.attempts > envelope.max_attempts {
        return Err(CandidateWriteError::InvalidInput(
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
) -> Result<ArtifactWorkerDequeue<T>, CandidateWriteError>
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
) -> Result<(), CandidateWriteError> {
    let mut conn = client.get_multiplexed_async_connection().await?;
    let removed: i64 = redis::Script::new(REMOVE_PROCESSING_ARTIFACT_SCRIPT)
        .key(processing_queue_name)
        .key(processing_deadline_set_name)
        .arg(lease.serialized_processing_payload)
        .invoke_async(&mut conn)
        .await?;
    if removed == 0 {
        return Err(CandidateWriteError::InvalidInput(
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
) -> Result<Option<String>, CandidateWriteError> {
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
    error: &CandidateWriteError,
) -> Result<(), CandidateWriteError>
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
        return Err(CandidateWriteError::InvalidInput(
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
) -> Result<(), CandidateWriteError> {
    validate_redis_reliable_queue_names(queue_names).map_err(|error| {
        CandidateWriteError::InvalidInput(format!(
            "{worker_lane} artifact worker queue names invalid: {error}"
        ))
    })
}

fn invalid_artifact_worker_dead_letter_payload(
    lease: &InvalidArtifactWorkerLease,
) -> Result<String, CandidateWriteError> {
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
    .map_err(CandidateWriteError::Serialization)
}

fn invalid_error_log_cleanup_worker_dead_letter_payload(
    lease: &InvalidErrorLogCleanupWorkerLease,
) -> Result<String, CandidateWriteError> {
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
    .map_err(CandidateWriteError::Serialization)
}

async fn dead_letter_invalid_artifact_worker_payload(
    client: &redis::Client,
    processing_queue_name: &str,
    processing_deadline_set_name: &str,
    dead_letter_queue_name: &str,
    lease: InvalidArtifactWorkerLease,
) -> Result<(), CandidateWriteError> {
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
        return Err(CandidateWriteError::InvalidInput(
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
    ) -> Result<Self, CandidateWriteError> {
        let client = redis::Client::open(redis_url)?;
        let queue_name = queue_name.into();
        let dead_letter_queue_name = dead_letter_queue_name.into();
        let queue_names =
            error_log_cleanup_worker_queue_names(&queue_name, &dead_letter_queue_name);
        validate_redis_reliable_queue_names(&queue_names).map_err(|error| {
            CandidateWriteError::InvalidInput(format!(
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
    ) -> Result<ErrorLogCleanupWorkerDequeue, CandidateWriteError> {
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

    async fn try_dequeue_error_log_cleanup(
        &self,
    ) -> Result<Option<ErrorLogCleanupWorkerDequeue>, CandidateWriteError> {
        let mut conn = self.client.get_multiplexed_async_connection().await?;
        let payload: Option<String> = redis::cmd("RPOPLPUSH")
            .arg(&self.queue_name)
            .arg(&self.processing_queue_name)
            .query_async(&mut conn)
            .await?;
        let Some(payload) = payload else {
            return Ok(None);
        };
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
                return Ok(Some(ErrorLogCleanupWorkerDequeue::Invalid(
                    InvalidErrorLogCleanupWorkerLease {
                        serialized_processing_payload: payload,
                        error: format!(
                            "error-log cleanup payload failed validation after processing claim: {error:?}"
                        ),
                    },
                )));
            }
        };
        Ok(Some(ErrorLogCleanupWorkerDequeue::Lease(
            ErrorLogCleanupWorkerLease {
                envelope,
                serialized_processing_payload: payload,
            },
        )))
    }

    async fn requeue_one_expired_error_log_cleanup_processing_payload(
        &self,
    ) -> Result<Option<String>, CandidateWriteError> {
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
    ) -> Result<(), CandidateWriteError> {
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
            return Err(CandidateWriteError::InvalidInput(
                "error-log cleanup invalid processing payload was not found for dead-letter"
                    .to_string(),
            ));
        }
        Ok(())
    }

    async fn ack_error_log_cleanup(
        &self,
        lease: ErrorLogCleanupWorkerLease,
    ) -> Result<(), CandidateWriteError> {
        let mut conn = self.client.get_multiplexed_async_connection().await?;
        let removed: i64 = redis::Script::new(REMOVE_PROCESSING_ARTIFACT_SCRIPT)
            .key(&self.processing_queue_name)
            .key(&self.processing_deadline_set_name)
            .arg(lease.serialized_processing_payload)
            .invoke_async(&mut conn)
            .await?;
        if removed == 0 {
            return Err(CandidateWriteError::InvalidInput(
                "error-log cleanup processing payload was not found for ack".to_string(),
            ));
        }
        Ok(())
    }

    async fn record_error_log_cleanup_failure(
        &self,
        lease: ErrorLogCleanupWorkerLease,
        error: &CandidateWriteError,
    ) -> Result<ErrorLogCleanupWorkerFailureRecord, CandidateWriteError> {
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
            return Err(CandidateWriteError::InvalidInput(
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
        error: &CandidateWriteError,
    ) -> Result<(), CandidateWriteError> {
        self.record_error_log_cleanup_failure(lease, error)
            .await
            .map(|_| ())
    }
}

impl RedisExportWorkerQueue {
    fn new(redis_url: &str, queue_name: impl Into<String>) -> Result<Self, CandidateWriteError> {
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
    ) -> Result<ArtifactWorkerDequeue<CandidateExportExecuteRequest>, CandidateWriteError> {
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
    ) -> Result<Option<String>, CandidateWriteError> {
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
    ) -> Result<(), CandidateWriteError> {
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
        lease: ArtifactWorkerLease<CandidateExportExecuteRequest>,
    ) -> Result<(), CandidateWriteError> {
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
        lease: ArtifactWorkerLease<CandidateExportExecuteRequest>,
        error: &CandidateWriteError,
    ) -> Result<(), CandidateWriteError> {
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
    fn new(redis_url: &str, queue_name: impl Into<String>) -> Result<Self, CandidateWriteError> {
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
    ) -> Result<ArtifactWorkerDequeue<CandidateBackupExecuteRequest>, CandidateWriteError> {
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
    ) -> Result<Option<String>, CandidateWriteError> {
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
    ) -> Result<(), CandidateWriteError> {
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
        lease: ArtifactWorkerLease<CandidateBackupExecuteRequest>,
    ) -> Result<(), CandidateWriteError> {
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
        lease: ArtifactWorkerLease<CandidateBackupExecuteRequest>,
        error: &CandidateWriteError,
    ) -> Result<(), CandidateWriteError> {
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
    fn new(redis_url: &str, queue_name: impl Into<String>) -> Result<Self, CandidateWriteError> {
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
    ) -> Result<ArtifactWorkerDequeue<CandidateRestoreExecuteRequest>, CandidateWriteError> {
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
    ) -> Result<Option<String>, CandidateWriteError> {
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
    ) -> Result<(), CandidateWriteError> {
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
        lease: ArtifactWorkerLease<CandidateRestoreExecuteRequest>,
    ) -> Result<(), CandidateWriteError> {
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
        lease: ArtifactWorkerLease<CandidateRestoreExecuteRequest>,
        error: &CandidateWriteError,
    ) -> Result<(), CandidateWriteError> {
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

pub struct CandidateWriteService<R, Q> {
    gate: OwnershipGate,
    repo: R,
    queue: Q,
    text_gateway: Arc<dyn CandidateTextGateway>,
}

#[async_trait]
pub trait CandidateWritePort: Send + Sync {
    async fn create_message_start(
        &self,
        request: &CandidateMessageStartRequest,
    ) -> Result<CandidateMessageStartResponse, CandidateWriteError>;

    async fn persist_chat_message_content(
        &self,
        request: &CandidateMessageContentRequest,
    ) -> Result<CandidateMessageContentResponse, CandidateWriteError>;

    async fn cancel_chat_message(
        &self,
        request: &CandidateMessageCancelRequest,
    ) -> Result<CandidateMessageCancelResponse, CandidateWriteError>;

    async fn finalize_chat_message(
        &self,
        request: &CandidateChatFinalizeRequest,
    ) -> Result<CandidateChatFinalizeResponse, CandidateWriteError>;

    async fn record_token_usage(
        &self,
        plan: &ChatStreamWritePlan,
    ) -> Result<CandidateTokenLedgerEntry, CandidateWriteError>;

    async fn generate_text(
        &self,
        request: &CandidateTextGenerateRequest,
    ) -> Result<CandidateTextGenerateResponse, CandidateWriteError>;

    async fn start_backup_runtime(
        &self,
        request: &CandidateBackupStartRequest,
    ) -> Result<CandidateBackupStartResponse, CandidateWriteError>;

    async fn start_export_runtime(
        &self,
        request: &CandidateExportStartRequest,
    ) -> Result<CandidateExportStartResponse, CandidateWriteError>;

    async fn start_restore_runtime(
        &self,
        request: &CandidateRestoreStartRequest,
    ) -> Result<CandidateRestoreStartResponse, CandidateWriteError>;

    async fn execute_import_upload(
        &self,
        request: &CandidateImportExecuteRequest,
        storage_path: &str,
    ) -> Result<CandidateImportExecuteResponse, CandidateWriteError>;

    async fn preview_cleanup_retention(
        &self,
        request: &CandidateCleanupRetentionPreviewRequest,
        storage_path: &str,
    ) -> Result<CandidateCleanupRetentionPreviewResponse, CandidateWriteError>;

    async fn execute_cleanup_retention(
        &self,
        request: &CandidateCleanupRetentionExecuteRequest,
        storage_path: &str,
    ) -> Result<CandidateCleanupRetentionExecuteResponse, CandidateWriteError>;

    async fn drill_cleanup_quarantine_rollback(
        &self,
        request: &CandidateCleanupQuarantineRollbackDrillRequest,
        storage_path: &str,
    ) -> Result<CandidateCleanupQuarantineRollbackDrillResponse, CandidateWriteError>;
}

impl<R, Q> CandidateWriteService<R, Q>
where
    R: CandidateWriteRepository,
    Q: CandidateWriteQueue,
{
    pub fn new(runtime_mode: RuntimeMode, repo: R, queue: Q) -> Self {
        Self::new_with_text_gateway(
            runtime_mode,
            repo,
            queue,
            Arc::new(DisabledCandidateTextGateway),
        )
    }

    fn new_with_text_gateway(
        runtime_mode: RuntimeMode,
        repo: R,
        queue: Q,
        text_gateway: Arc<dyn CandidateTextGateway>,
    ) -> Self {
        Self {
            gate: OwnershipGate::new(runtime_mode),
            repo,
            queue,
            text_gateway,
        }
    }

    pub async fn create_message_start(
        &self,
        request: &CandidateMessageStartRequest,
    ) -> Result<CandidateMessageStartResponse, CandidateWriteError> {
        self.gate
            .forbid_production_write("chat message stream write path")
            .map_err(|err| CandidateWriteError::OwnershipGate(err.to_string()))?;

        let record = self.repo.insert_assistant_message(request).await?;
        Ok(CandidateMessageStartResponse {
            message_id: record.id,
            conversation_id: record.conversation_id,
            role: "assistant",
        })
    }

    pub async fn finalize_chat_message(
        &self,
        request: &CandidateChatFinalizeRequest,
    ) -> Result<CandidateChatFinalizeResponse, CandidateWriteError> {
        self.gate
            .forbid_production_write("chat finalize write path")
            .map_err(|err| CandidateWriteError::OwnershipGate(err.to_string()))?;

        self.repo.finalize_chat_message(request).await?;
        let ledger = self.repo.insert_token_usage_entry(&request.plan).await?;

        Ok(CandidateChatFinalizeResponse {
            assistant_message_id: request.assistant_message_id,
            token_usage_event: CandidateTokenUsageEvent {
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
        request: &CandidateMessageContentRequest,
    ) -> Result<CandidateMessageContentResponse, CandidateWriteError> {
        self.gate
            .forbid_production_write("chat message content write path")
            .map_err(|err| CandidateWriteError::OwnershipGate(err.to_string()))?;
        self.repo.update_chat_message_content(request).await?;
        Ok(CandidateMessageContentResponse {
            assistant_message_id: request.assistant_message_id,
        })
    }

    pub async fn cancel_chat_message(
        &self,
        request: &CandidateMessageCancelRequest,
    ) -> Result<CandidateMessageCancelResponse, CandidateWriteError> {
        self.gate
            .forbid_production_write("chat message cancellation write path")
            .map_err(|err| CandidateWriteError::OwnershipGate(err.to_string()))?;
        self.repo.cancel_chat_message(request).await
    }

    pub async fn record_token_usage(
        &self,
        plan: &ChatStreamWritePlan,
    ) -> Result<CandidateTokenLedgerEntry, CandidateWriteError> {
        self.gate
            .forbid_production_write("token usage ledger write path")
            .map_err(|err| CandidateWriteError::OwnershipGate(err.to_string()))?;
        self.repo.insert_token_usage_entry(plan).await
    }

    pub async fn generate_text(
        &self,
        request: &CandidateTextGenerateRequest,
    ) -> Result<CandidateTextGenerateResponse, CandidateWriteError> {
        self.gate
            .forbid_production_write("candidate text generation execution")
            .map_err(|err| CandidateWriteError::OwnershipGate(err.to_string()))?;
        if request.prompt.trim().is_empty() {
            return Err(CandidateWriteError::InvalidInput(
                "candidate text generation prompt cannot be empty".to_string(),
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
        request: &CandidateBackupStartRequest,
    ) -> Result<CandidateBackupStartResponse, CandidateWriteError> {
        self.gate
            .forbid_production_write("backup artifact producer")
            .map_err(|err| CandidateWriteError::OwnershipGate(err.to_string()))?;
        let response = self.repo.begin_backup_runtime(request).await?;
        let job_id = Uuid::parse_str(&response.job_id).map_err(|_| {
            CandidateWriteError::InvalidInput("backup runtime returned invalid job id".to_string())
        })?;
        if let Err(err) = self
            .queue
            .enqueue_backup_runtime(&CandidateBackupExecuteRequest {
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
        request: &CandidateExportStartRequest,
    ) -> Result<CandidateExportStartResponse, CandidateWriteError> {
        self.gate
            .forbid_production_write("export artifact producer")
            .map_err(|err| CandidateWriteError::OwnershipGate(err.to_string()))?;
        let response = self.repo.begin_export_runtime(request).await?;
        let job_id = Uuid::parse_str(&response.job_id).map_err(|_| {
            CandidateWriteError::InvalidInput("export runtime returned invalid job id".to_string())
        })?;
        if let Err(err) = self
            .queue
            .enqueue_export_runtime(&CandidateExportExecuteRequest {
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
        request: &CandidateRestoreStartRequest,
    ) -> Result<CandidateRestoreStartResponse, CandidateWriteError> {
        validate_restore_archive_filename(&request.filename)?;
        self.gate
            .forbid_production_write("restore trigger job emitter")
            .map_err(|err| CandidateWriteError::OwnershipGate(err.to_string()))?;
        let response = self.repo.begin_restore_runtime(request).await?;
        let job_id = Uuid::parse_str(&response.job_id).map_err(|_| {
            CandidateWriteError::InvalidInput("restore runtime returned invalid job id".to_string())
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
        request: &CandidateImportExecuteRequest,
        storage_path: &str,
    ) -> Result<CandidateImportExecuteResponse, CandidateWriteError> {
        validate_import_mode(&request.mode)?;
        validate_import_archive_filename(request.user_id, &request.tmp_filename)?;
        self.gate
            .forbid_production_write("import upload synchronous execution")
            .map_err(|err| CandidateWriteError::OwnershipGate(err.to_string()))?;

        let outcome = self
            .repo
            .execute_import_upload_archive(request, storage_path)
            .await?;
        let warnings = outcome.warnings;

        let response = CandidateImportExecuteResponse {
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
        request: &CandidateRestoreExecuteRequest,
        storage_path: &str,
    ) -> Result<CandidateRestoreExecuteResponse, CandidateWriteError> {
        validate_restore_archive_filename(&request.filename)?;
        self.gate
            .forbid_production_write("restore artifact worker")
            .map_err(|err| CandidateWriteError::OwnershipGate(err.to_string()))?;

        let outcome = self
            .repo
            .execute_restore_runtime_import(request, storage_path)
            .await?;
        let warnings = outcome.warnings;

        let response = CandidateRestoreExecuteResponse {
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
        request: &CandidateBackupExecuteRequest,
        storage_path: &str,
    ) -> Result<CandidateBackupExecuteResponse, CandidateWriteError> {
        self.gate
            .forbid_production_write("backup artifact worker")
            .map_err(|err| CandidateWriteError::OwnershipGate(err.to_string()))?;
        self.repo
            .execute_backup_runtime(request, storage_path)
            .await
    }

    pub async fn execute_export_runtime(
        &self,
        request: &CandidateExportExecuteRequest,
        storage_path: &str,
    ) -> Result<CandidateExportExecuteResponse, CandidateWriteError> {
        self.gate
            .forbid_production_write("export artifact worker")
            .map_err(|err| CandidateWriteError::OwnershipGate(err.to_string()))?;
        self.repo
            .execute_export_runtime(request, storage_path)
            .await
    }

    pub fn preview_cleanup_retention(
        &self,
        request: &CandidateCleanupRetentionPreviewRequest,
        storage_path: &str,
    ) -> Result<CandidateCleanupRetentionPreviewResponse, CandidateWriteError> {
        let keep = cleanup_retention_keep(request.artifact_class, request.keep)?;
        let scope = cleanup_artifact_scope(
            &PathBuf::from(storage_path),
            request.artifact_class,
            request.user_id,
        )
        .map_err(|err| CandidateWriteError::InvalidInput(err.to_string()))?;
        let plan = plan_cleanup_candidates_for_scope(&scope, keep)?;
        Ok(preview_cleanup_candidate_plan(plan))
    }

    pub fn execute_cleanup_retention(
        &self,
        request: &CandidateCleanupRetentionExecuteRequest,
        storage_path: &str,
    ) -> Result<CandidateCleanupRetentionExecuteResponse, CandidateWriteError> {
        self.gate
            .forbid_production_write("cleanup retention execute primitive")
            .map_err(|err| CandidateWriteError::OwnershipGate(err.to_string()))?;
        let keep = cleanup_retention_keep(request.artifact_class, request.keep)?;
        let scope = cleanup_artifact_scope(
            &PathBuf::from(storage_path),
            request.artifact_class,
            request.user_id,
        )
        .map_err(|err| CandidateWriteError::InvalidInput(err.to_string()))?;
        let plan = plan_cleanup_candidates_for_scope(&scope, keep)?;
        let report = execute_cleanup_candidate_plan(plan)?;
        Ok(cleanup_retention_execute_response_from_report(report))
    }

    pub fn drill_cleanup_quarantine_rollback(
        &self,
        request: &CandidateCleanupQuarantineRollbackDrillRequest,
        storage_path: &str,
    ) -> Result<CandidateCleanupQuarantineRollbackDrillResponse, CandidateWriteError> {
        self.gate
            .forbid_production_write("cleanup quarantine rollback drill primitive")
            .map_err(|err| CandidateWriteError::OwnershipGate(err.to_string()))?;
        let keep = cleanup_retention_keep(request.artifact_class, request.keep)?;
        let scope = cleanup_artifact_scope(
            &PathBuf::from(storage_path),
            request.artifact_class,
            request.user_id,
        )
        .map_err(|err| CandidateWriteError::InvalidInput(err.to_string()))?;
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
) -> Result<usize, CandidateWriteError> {
    let keep = requested_keep.unwrap_or(match artifact_class {
        CleanupArtifactClass::Backup => DEFAULT_BACKUP_CLEANUP_KEEP,
        CleanupArtifactClass::Export => DEFAULT_EXPORT_CLEANUP_KEEP,
        CleanupArtifactClass::RestoreArtifact => 1,
        CleanupArtifactClass::UploadMediaGeneratedImage => 100,
    });
    if keep > MAX_CLEANUP_RETENTION_KEEP {
        return Err(CandidateWriteError::InvalidInput(format!(
            "cleanup retention keep must be <= {MAX_CLEANUP_RETENTION_KEEP}"
        )));
    }
    Ok(keep)
}

#[async_trait]
impl<R, Q> CandidateWritePort for CandidateWriteService<R, Q>
where
    R: CandidateWriteRepository,
    Q: CandidateWriteQueue,
{
    async fn create_message_start(
        &self,
        request: &CandidateMessageStartRequest,
    ) -> Result<CandidateMessageStartResponse, CandidateWriteError> {
        CandidateWriteService::create_message_start(self, request).await
    }

    async fn finalize_chat_message(
        &self,
        request: &CandidateChatFinalizeRequest,
    ) -> Result<CandidateChatFinalizeResponse, CandidateWriteError> {
        CandidateWriteService::finalize_chat_message(self, request).await
    }

    async fn persist_chat_message_content(
        &self,
        request: &CandidateMessageContentRequest,
    ) -> Result<CandidateMessageContentResponse, CandidateWriteError> {
        CandidateWriteService::persist_chat_message_content(self, request).await
    }

    async fn cancel_chat_message(
        &self,
        request: &CandidateMessageCancelRequest,
    ) -> Result<CandidateMessageCancelResponse, CandidateWriteError> {
        CandidateWriteService::cancel_chat_message(self, request).await
    }

    async fn record_token_usage(
        &self,
        plan: &ChatStreamWritePlan,
    ) -> Result<CandidateTokenLedgerEntry, CandidateWriteError> {
        CandidateWriteService::record_token_usage(self, plan).await
    }

    async fn generate_text(
        &self,
        request: &CandidateTextGenerateRequest,
    ) -> Result<CandidateTextGenerateResponse, CandidateWriteError> {
        CandidateWriteService::generate_text(self, request).await
    }

    async fn start_backup_runtime(
        &self,
        request: &CandidateBackupStartRequest,
    ) -> Result<CandidateBackupStartResponse, CandidateWriteError> {
        CandidateWriteService::start_backup_runtime(self, request).await
    }

    async fn start_export_runtime(
        &self,
        request: &CandidateExportStartRequest,
    ) -> Result<CandidateExportStartResponse, CandidateWriteError> {
        CandidateWriteService::start_export_runtime(self, request).await
    }

    async fn start_restore_runtime(
        &self,
        request: &CandidateRestoreStartRequest,
    ) -> Result<CandidateRestoreStartResponse, CandidateWriteError> {
        CandidateWriteService::start_restore_runtime(self, request).await
    }

    async fn execute_import_upload(
        &self,
        request: &CandidateImportExecuteRequest,
        storage_path: &str,
    ) -> Result<CandidateImportExecuteResponse, CandidateWriteError> {
        CandidateWriteService::execute_import_upload(self, request, storage_path).await
    }

    async fn preview_cleanup_retention(
        &self,
        request: &CandidateCleanupRetentionPreviewRequest,
        storage_path: &str,
    ) -> Result<CandidateCleanupRetentionPreviewResponse, CandidateWriteError> {
        CandidateWriteService::preview_cleanup_retention(self, request, storage_path)
    }

    async fn execute_cleanup_retention(
        &self,
        request: &CandidateCleanupRetentionExecuteRequest,
        storage_path: &str,
    ) -> Result<CandidateCleanupRetentionExecuteResponse, CandidateWriteError> {
        CandidateWriteService::execute_cleanup_retention(self, request, storage_path)
    }

    async fn drill_cleanup_quarantine_rollback(
        &self,
        request: &CandidateCleanupQuarantineRollbackDrillRequest,
        storage_path: &str,
    ) -> Result<CandidateCleanupQuarantineRollbackDrillResponse, CandidateWriteError> {
        CandidateWriteService::drill_cleanup_quarantine_rollback(self, request, storage_path)
    }
}

impl CandidateWriteService<SqlxCandidateWriteRepository, RedisCandidateWriteQueue> {
    pub async fn execute_backup_runtime_live(
        &self,
        request: &CandidateBackupExecuteRequest,
        storage_path: &str,
    ) -> Result<CandidateBackupExecuteResponse, CandidateWriteError> {
        self.execute_backup_runtime(request, storage_path).await
    }

    pub async fn execute_export_runtime_live(
        &self,
        request: &CandidateExportExecuteRequest,
        storage_path: &str,
    ) -> Result<CandidateExportExecuteResponse, CandidateWriteError> {
        self.execute_export_runtime(request, storage_path).await
    }

    pub async fn execute_restore_runtime_live(
        &self,
        request: &CandidateRestoreExecuteRequest,
        storage_path: &str,
    ) -> Result<CandidateRestoreExecuteResponse, CandidateWriteError> {
        self.execute_restore_runtime(request, storage_path).await
    }
}

fn map_error_log_cleanup_plan_error(err: ErrorLogCleanupPlanError) -> CandidateWriteError {
    match err {
        ErrorLogCleanupPlanError::RetentionDaysOutOfRange => CandidateWriteError::InvalidInput(
            "retention_days must be between 1 and 365".to_string(),
        ),
        ErrorLogCleanupPlanError::InvalidRequestedAt => CandidateWriteError::InvalidInput(
            "requested_at_epoch_seconds must be non-negative".to_string(),
        ),
        ErrorLogCleanupPlanError::UnexpectedTaskName => {
            CandidateWriteError::InvalidInput("unexpected error-log cleanup task name".to_string())
        }
        ErrorLogCleanupPlanError::InvalidAttemptBudget => CandidateWriteError::InvalidInput(
            "invalid error-log cleanup attempt budget".to_string(),
        ),
    }
}

pub fn build_error_log_cleanup_execute_payload(
    retention_days: i32,
    requested_at_epoch_seconds: i64,
) -> Result<serde_json::Value, CandidateWriteError> {
    let envelope =
        build_error_log_cleanup_task_envelope(retention_days, requested_at_epoch_seconds)
            .map_err(map_error_log_cleanup_plan_error)?;
    serde_json::to_value(envelope).map_err(CandidateWriteError::Serialization)
}

pub async fn execute_error_log_cleanup_runtime(
    pool: &PgPool,
    task: &ErrorLogCleanupExecuteTask,
) -> Result<ErrorLogCleanupResultPlan, CandidateWriteError> {
    let plan = build_error_log_cleanup_plan(task.retention_days, task.requested_at_epoch_seconds)
        .map_err(map_error_log_cleanup_plan_error)?;
    let cutoff =
        DateTime::<Utc>::from_timestamp(plan.cutoff_epoch_seconds, 0).ok_or_else(|| {
            CandidateWriteError::InvalidInput(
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

fn maintenance_error_log_cleanup_worker_claim_once_skip_reason(
    runtime_mode: RuntimeMode,
    python_error_log_cleanup_worker_enabled: Option<&str>,
    rust_claim_once_enabled: Option<&str>,
) -> Option<&'static str> {
    if !matches!(runtime_mode, RuntimeMode::CandidateWrite) {
        return Some("runtime_mode_not_candidate_write");
    }
    if !env_flag_explicitly_disabled(python_error_log_cleanup_worker_enabled) {
        return Some("python_error_log_cleanup_worker_not_disabled");
    }
    if !env_flag_explicitly_enabled(rust_claim_once_enabled) {
        return Some("rust_error_log_cleanup_worker_claim_once_not_enabled");
    }
    None
}

fn maintenance_error_log_cleanup_owner_id_from_env_value(
    raw_owner_id: Option<String>,
    default_owner_id: &'static str,
) -> Result<String, CandidateWriteError> {
    let Some(owner_id) = raw_owner_id else {
        return Ok(default_owner_id.to_string());
    };
    if owner_id.trim().is_empty() {
        return Ok(default_owner_id.to_string());
    }
    validate_redis_reliable_queue_processing_key(&owner_id).map_err(|error| {
        CandidateWriteError::InvalidInput(format!(
            "BLACKBOX_RUST_WORKER_OWNER_ID invalid for maintenance error-log cleanup worker processing key: {error}"
        ))
    })?;
    Ok(owner_id)
}

fn maintenance_error_log_cleanup_claim_once_owner_id() -> Result<String, CandidateWriteError> {
    maintenance_error_log_cleanup_owner_id_from_env_value(
        std::env::var("BLACKBOX_RUST_WORKER_OWNER_ID").ok(),
        "blackbox-rust-maintenance-error-log-cleanup-worker-claim-once",
    )
}

fn worker_max_expired_requeues_from_env_value(
    raw_max_expired_requeues: Option<String>,
    default_max_expired_requeues: usize,
    env_name: &'static str,
    worker_lane: &'static str,
) -> Result<usize, CandidateWriteError> {
    let Some(raw_max_expired_requeues) = raw_max_expired_requeues else {
        return Ok(default_max_expired_requeues);
    };
    if raw_max_expired_requeues.trim().is_empty() {
        return Ok(default_max_expired_requeues);
    }
    if raw_max_expired_requeues != raw_max_expired_requeues.trim() {
        return Err(CandidateWriteError::InvalidInput(format!(
            "{env_name} invalid for {worker_lane} max expired requeues: surrounding whitespace is not allowed"
        )));
    }
    raw_max_expired_requeues.parse::<usize>().map_err(|_error| {
        CandidateWriteError::InvalidInput(format!(
            "{env_name} invalid for {worker_lane} max expired requeues: expected non-negative integer"
        ))
    })
}

fn maintenance_error_log_cleanup_worker_max_expired_requeues() -> Result<usize, CandidateWriteError>
{
    worker_max_expired_requeues_from_env_value(
        std::env::var("RUST_ERROR_LOG_CLEANUP_WORKER_MAX_EXPIRED_REQUEUES").ok(),
        1,
        "RUST_ERROR_LOG_CLEANUP_WORKER_MAX_EXPIRED_REQUEUES",
        "maintenance error-log cleanup worker",
    )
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

fn error_log_cleanup_worker_queue_names_from_queue(
    queue: &RedisErrorLogCleanupWorkerQueue,
) -> RedisReliableQueueNames {
    RedisReliableQueueNames {
        ready_queue_name: queue.queue_name.clone(),
        processing_queue_name: queue.processing_queue_name.clone(),
        processing_deadline_set_name: queue.processing_deadline_set_name.clone(),
        dead_letter_queue_name: queue.dead_letter_queue_name.clone(),
    }
}

fn maintenance_error_log_cleanup_worker_claimed_task(
    lease: &ErrorLogCleanupWorkerLease,
    queue_names: &RedisReliableQueueNames,
) -> MaintenanceErrorLogCleanupWorkerClaimedTask {
    MaintenanceErrorLogCleanupWorkerClaimedTask {
        task_id: lease.envelope.task_id,
        task_name: lease.envelope.task_name.clone(),
        idempotency_key: format!(
            "maintenance_error_log_cleanup:{}:{}",
            lease.envelope.kwargs.retention_days, lease.envelope.kwargs.requested_at_epoch_seconds
        ),
        retention_days: lease.envelope.kwargs.retention_days,
        requested_at_epoch_seconds: lease.envelope.kwargs.requested_at_epoch_seconds,
        attempts: lease.envelope.attempts,
        max_attempts: lease.envelope.max_attempts,
        ready_queue_name: queue_names.ready_queue_name.clone(),
        processing_queue_name: queue_names.processing_queue_name.clone(),
        processing_deadline_set_name: queue_names.processing_deadline_set_name.clone(),
        dead_letter_queue_name: queue_names.dead_letter_queue_name.clone(),
        stop_line: MAINTENANCE_ERROR_LOG_CLEANUP_WORKER_CLAIM_ONCE_STOP_LINE,
    }
}

fn maintenance_error_log_cleanup_worker_invalid_claim(
    lease: &InvalidErrorLogCleanupWorkerLease,
    queue_names: &RedisReliableQueueNames,
) -> MaintenanceErrorLogCleanupWorkerInvalidClaim {
    let task_name = serde_json::from_str::<Value>(&lease.serialized_processing_payload)
        .ok()
        .and_then(|payload| {
            payload
                .get("task_name")
                .and_then(Value::as_str)
                .map(str::to_string)
        });
    MaintenanceErrorLogCleanupWorkerInvalidClaim {
        error: lease.error.clone(),
        task_name,
        ready_queue_name: queue_names.ready_queue_name.clone(),
        processing_queue_name: queue_names.processing_queue_name.clone(),
        processing_deadline_set_name: queue_names.processing_deadline_set_name.clone(),
        dead_letter_queue_name: queue_names.dead_letter_queue_name.clone(),
    }
}

fn skipped_maintenance_error_log_cleanup_worker_claim_once_summary(
    reason: &'static str,
    queue_names: RedisReliableQueueNames,
    worker_owner_id: String,
    claim_enabled: bool,
    max_expired_requeues: usize,
) -> MaintenanceErrorLogCleanupWorkerClaimOnceSummary {
    MaintenanceErrorLogCleanupWorkerClaimOnceSummary {
        status: "skipped".to_string(),
        reason: Some(reason.to_string()),
        queue_names,
        worker_owner_id,
        claim_enabled,
        max_expired_requeues,
        expired_requeued: 0,
        claimed: false,
        invalid_claimed: false,
        task: None,
        invalid: None,
        error: None,
        stop_line: MAINTENANCE_ERROR_LOG_CLEANUP_WORKER_CLAIM_ONCE_STOP_LINE,
    }
}

fn error_maintenance_error_log_cleanup_worker_claim_once_summary(
    reason: &'static str,
    error: CandidateWriteError,
    queue_names: RedisReliableQueueNames,
    worker_owner_id: String,
    claim_enabled: bool,
    max_expired_requeues: usize,
    expired_requeued: usize,
) -> MaintenanceErrorLogCleanupWorkerClaimOnceSummary {
    MaintenanceErrorLogCleanupWorkerClaimOnceSummary {
        status: "error".to_string(),
        reason: Some(reason.to_string()),
        queue_names,
        worker_owner_id,
        claim_enabled,
        max_expired_requeues,
        expired_requeued,
        claimed: false,
        invalid_claimed: false,
        task: None,
        invalid: None,
        error: Some(error.to_string()),
        stop_line: MAINTENANCE_ERROR_LOG_CLEANUP_WORKER_CLAIM_ONCE_STOP_LINE,
    }
}

pub async fn run_maintenance_error_log_cleanup_worker_claim_once(
    config: &CandidateWriteConfig,
) -> Result<MaintenanceErrorLogCleanupWorkerClaimOnceSummary, CandidateWriteError> {
    let worker_owner_id = maintenance_error_log_cleanup_claim_once_owner_id()?;
    let max_expired_requeues = maintenance_error_log_cleanup_worker_max_expired_requeues()?;
    let queue = RedisErrorLogCleanupWorkerQueue::new(
        &config.redis_url,
        config.error_log_cleanup_queue_name.clone(),
        config.error_log_cleanup_dead_letter_queue_name.clone(),
    )?;
    let queue_names = error_log_cleanup_worker_queue_names_from_queue(&queue);
    let claim_enabled = env_flag_explicitly_enabled(
        std::env::var("RUST_ERROR_LOG_CLEANUP_WORKER_CLAIM_ONCE_ENABLED")
            .ok()
            .as_deref(),
    );
    if let Some(reason) = maintenance_error_log_cleanup_worker_claim_once_skip_reason(
        config.runtime_mode,
        std::env::var("PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED")
            .ok()
            .as_deref(),
        std::env::var("RUST_ERROR_LOG_CLEANUP_WORKER_CLAIM_ONCE_ENABLED")
            .ok()
            .as_deref(),
    ) {
        return Ok(
            skipped_maintenance_error_log_cleanup_worker_claim_once_summary(
                reason,
                queue_names,
                worker_owner_id,
                claim_enabled,
                max_expired_requeues,
            ),
        );
    }

    let mut expired_requeued = 0;
    for _ in 0..max_expired_requeues {
        match queue
            .requeue_one_expired_error_log_cleanup_processing_payload()
            .await
        {
            Ok(Some(_)) => expired_requeued += 1,
            Ok(None) => break,
            Err(error) => {
                return Ok(
                    error_maintenance_error_log_cleanup_worker_claim_once_summary(
                        "expired_processing_requeue_error",
                        error,
                        queue_names,
                        worker_owner_id,
                        claim_enabled,
                        max_expired_requeues,
                        expired_requeued,
                    ),
                );
            }
        }
    }

    let claim = match queue.try_dequeue_error_log_cleanup().await {
        Ok(claim) => claim,
        Err(error) => {
            return Ok(
                error_maintenance_error_log_cleanup_worker_claim_once_summary(
                    "claim_cycle_error",
                    error,
                    queue_names,
                    worker_owner_id,
                    claim_enabled,
                    max_expired_requeues,
                    expired_requeued,
                ),
            );
        }
    };
    let (status, reason, claimed, invalid_claimed, task, invalid) = match claim {
        Some(ErrorLogCleanupWorkerDequeue::Lease(lease)) => (
            "claimed",
            None,
            true,
            false,
            Some(maintenance_error_log_cleanup_worker_claimed_task(
                &lease,
                &queue_names,
            )),
            None,
        ),
        Some(ErrorLogCleanupWorkerDequeue::Invalid(lease)) => (
            "invalid_claimed",
            Some("invalid_processing_payload_claimed".to_string()),
            false,
            true,
            None,
            Some(maintenance_error_log_cleanup_worker_invalid_claim(
                &lease,
                &queue_names,
            )),
        ),
        None => {
            if expired_requeued > 0 {
                ("requeued_expired", None, false, false, None, None)
            } else {
                ("idle", None, false, false, None, None)
            }
        }
    };
    Ok(MaintenanceErrorLogCleanupWorkerClaimOnceSummary {
        status: status.to_string(),
        reason,
        queue_names,
        worker_owner_id,
        claim_enabled,
        max_expired_requeues,
        expired_requeued,
        claimed,
        invalid_claimed,
        task,
        invalid,
        error: None,
        stop_line: MAINTENANCE_ERROR_LOG_CLEANUP_WORKER_CLAIM_ONCE_STOP_LINE,
    })
}

fn maintenance_error_log_cleanup_worker_dispose_once_skip_reason(
    runtime_mode: RuntimeMode,
    python_error_log_cleanup_worker_enabled: Option<&str>,
    rust_dispose_once_enabled: Option<&str>,
) -> Option<&'static str> {
    if !matches!(runtime_mode, RuntimeMode::CandidateWrite) {
        return Some("runtime_mode_not_candidate_write");
    }
    if !env_flag_explicitly_disabled(python_error_log_cleanup_worker_enabled) {
        return Some("python_error_log_cleanup_worker_not_disabled");
    }
    if !env_flag_explicitly_enabled(rust_dispose_once_enabled) {
        return Some("rust_error_log_cleanup_worker_dispose_once_not_enabled");
    }
    None
}

fn maintenance_error_log_cleanup_dispose_once_owner_id() -> Result<String, CandidateWriteError> {
    maintenance_error_log_cleanup_owner_id_from_env_value(
        std::env::var("BLACKBOX_RUST_WORKER_OWNER_ID").ok(),
        "blackbox-rust-maintenance-error-log-cleanup-worker-dispose-once",
    )
}

fn maintenance_error_log_cleanup_worker_dispose_once_disposition(
    lease: &ErrorLogCleanupWorkerLease,
    queue_names: &RedisReliableQueueNames,
    record: ErrorLogCleanupWorkerFailureRecord,
) -> MaintenanceErrorLogCleanupWorkerDisposeOnceDisposition {
    MaintenanceErrorLogCleanupWorkerDisposeOnceDisposition {
        task_id: lease.envelope.task_id,
        task_name: lease.envelope.task_name.clone(),
        idempotency_key: format!(
            "maintenance_error_log_cleanup:{}:{}",
            lease.envelope.kwargs.retention_days, lease.envelope.kwargs.requested_at_epoch_seconds
        ),
        retention_days: lease.envelope.kwargs.retention_days,
        requested_at_epoch_seconds: lease.envelope.kwargs.requested_at_epoch_seconds,
        attempts: lease.envelope.attempts,
        max_attempts: lease.envelope.max_attempts,
        processing_queue_name: queue_names.processing_queue_name.clone(),
        processing_deadline_set_name: queue_names.processing_deadline_set_name.clone(),
        ready_queue_name: queue_names.ready_queue_name.clone(),
        dead_letter_queue_name: queue_names.dead_letter_queue_name.clone(),
        failure_error: MAINTENANCE_ERROR_LOG_CLEANUP_WORKER_DISPOSE_ONCE_FAILURE,
        disposition: record.disposition,
        failure: record.failure,
        stop_line: MAINTENANCE_ERROR_LOG_CLEANUP_WORKER_DISPOSE_ONCE_STOP_LINE,
    }
}

fn skipped_maintenance_error_log_cleanup_worker_dispose_once_summary(
    reason: &'static str,
    queue_names: RedisReliableQueueNames,
    worker_owner_id: String,
    dispose_enabled: bool,
    max_expired_requeues: usize,
) -> MaintenanceErrorLogCleanupWorkerDisposeOnceSummary {
    MaintenanceErrorLogCleanupWorkerDisposeOnceSummary {
        status: "skipped".to_string(),
        reason: Some(reason.to_string()),
        queue_names,
        worker_owner_id,
        dispose_enabled,
        max_expired_requeues,
        expired_requeued: 0,
        claimed: false,
        invalid_claimed: false,
        disposed: false,
        retried: false,
        dead_lettered: false,
        invalid_dead_lettered: false,
        task: None,
        disposition: None,
        invalid: None,
        error: None,
        stop_line: MAINTENANCE_ERROR_LOG_CLEANUP_WORKER_DISPOSE_ONCE_STOP_LINE,
    }
}

fn error_maintenance_error_log_cleanup_worker_dispose_once_summary(
    reason: &'static str,
    error: CandidateWriteError,
    queue_names: RedisReliableQueueNames,
    worker_owner_id: String,
    dispose_enabled: bool,
    max_expired_requeues: usize,
    expired_requeued: usize,
    claimed: bool,
    invalid_claimed: bool,
    task: Option<MaintenanceErrorLogCleanupWorkerClaimedTask>,
    invalid: Option<MaintenanceErrorLogCleanupWorkerInvalidClaim>,
) -> MaintenanceErrorLogCleanupWorkerDisposeOnceSummary {
    MaintenanceErrorLogCleanupWorkerDisposeOnceSummary {
        status: "error".to_string(),
        reason: Some(reason.to_string()),
        queue_names,
        worker_owner_id,
        dispose_enabled,
        max_expired_requeues,
        expired_requeued,
        claimed,
        invalid_claimed,
        disposed: false,
        retried: false,
        dead_lettered: false,
        invalid_dead_lettered: false,
        task,
        disposition: None,
        invalid,
        error: Some(error.to_string()),
        stop_line: MAINTENANCE_ERROR_LOG_CLEANUP_WORKER_DISPOSE_ONCE_STOP_LINE,
    }
}

pub async fn run_maintenance_error_log_cleanup_worker_dispose_once(
    config: &CandidateWriteConfig,
) -> Result<MaintenanceErrorLogCleanupWorkerDisposeOnceSummary, CandidateWriteError> {
    let worker_owner_id = maintenance_error_log_cleanup_dispose_once_owner_id()?;
    let max_expired_requeues = maintenance_error_log_cleanup_worker_max_expired_requeues()?;
    let queue = RedisErrorLogCleanupWorkerQueue::new(
        &config.redis_url,
        config.error_log_cleanup_queue_name.clone(),
        config.error_log_cleanup_dead_letter_queue_name.clone(),
    )?;
    let queue_names = error_log_cleanup_worker_queue_names_from_queue(&queue);
    let dispose_enabled = env_flag_explicitly_enabled(
        std::env::var("RUST_ERROR_LOG_CLEANUP_WORKER_DISPOSE_ONCE_ENABLED")
            .ok()
            .as_deref(),
    );
    if let Some(reason) = maintenance_error_log_cleanup_worker_dispose_once_skip_reason(
        config.runtime_mode,
        std::env::var("PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED")
            .ok()
            .as_deref(),
        std::env::var("RUST_ERROR_LOG_CLEANUP_WORKER_DISPOSE_ONCE_ENABLED")
            .ok()
            .as_deref(),
    ) {
        return Ok(
            skipped_maintenance_error_log_cleanup_worker_dispose_once_summary(
                reason,
                queue_names,
                worker_owner_id,
                dispose_enabled,
                max_expired_requeues,
            ),
        );
    }

    let mut expired_requeued = 0;
    for _ in 0..max_expired_requeues {
        match queue
            .requeue_one_expired_error_log_cleanup_processing_payload()
            .await
        {
            Ok(Some(_)) => expired_requeued += 1,
            Ok(None) => break,
            Err(error) => {
                return Ok(
                    error_maintenance_error_log_cleanup_worker_dispose_once_summary(
                        "expired_processing_requeue_error",
                        error,
                        queue_names,
                        worker_owner_id,
                        dispose_enabled,
                        max_expired_requeues,
                        expired_requeued,
                        false,
                        false,
                        None,
                        None,
                    ),
                );
            }
        }
    }

    let claim = match queue.try_dequeue_error_log_cleanup().await {
        Ok(claim) => claim,
        Err(error) => {
            return Ok(
                error_maintenance_error_log_cleanup_worker_dispose_once_summary(
                    "claim_cycle_error",
                    error,
                    queue_names,
                    worker_owner_id,
                    dispose_enabled,
                    max_expired_requeues,
                    expired_requeued,
                    false,
                    false,
                    None,
                    None,
                ),
            );
        }
    };

    let Some(claim) = claim else {
        let status = if expired_requeued > 0 {
            "requeued_expired"
        } else {
            "idle"
        };
        return Ok(MaintenanceErrorLogCleanupWorkerDisposeOnceSummary {
            status: status.to_string(),
            reason: None,
            queue_names,
            worker_owner_id,
            dispose_enabled,
            max_expired_requeues,
            expired_requeued,
            claimed: false,
            invalid_claimed: false,
            disposed: false,
            retried: false,
            dead_lettered: false,
            invalid_dead_lettered: false,
            task: None,
            disposition: None,
            invalid: None,
            error: None,
            stop_line: MAINTENANCE_ERROR_LOG_CLEANUP_WORKER_DISPOSE_ONCE_STOP_LINE,
        });
    };

    match claim {
        ErrorLogCleanupWorkerDequeue::Lease(lease) => {
            let task = maintenance_error_log_cleanup_worker_claimed_task(&lease, &queue_names);
            let failure = CandidateWriteError::InvalidInput(
                MAINTENANCE_ERROR_LOG_CLEANUP_WORKER_DISPOSE_ONCE_FAILURE.to_string(),
            );
            let record = match queue
                .record_error_log_cleanup_failure(lease.clone(), &failure)
                .await
            {
                Ok(record) => record,
                Err(error) => {
                    return Ok(
                        error_maintenance_error_log_cleanup_worker_dispose_once_summary(
                            "failure_disposition_record_error",
                            error,
                            queue_names,
                            worker_owner_id,
                            dispose_enabled,
                            max_expired_requeues,
                            expired_requeued,
                            true,
                            false,
                            Some(task),
                            None,
                        ),
                    );
                }
            };
            let disposition_label = record.disposition;
            let disposition = maintenance_error_log_cleanup_worker_dispose_once_disposition(
                &lease,
                &queue_names,
                record,
            );
            Ok(MaintenanceErrorLogCleanupWorkerDisposeOnceSummary {
                status: disposition_label.to_string(),
                reason: Some("execution_unavailable_failure_recorded".to_string()),
                queue_names,
                worker_owner_id,
                dispose_enabled,
                max_expired_requeues,
                expired_requeued,
                claimed: true,
                invalid_claimed: false,
                disposed: true,
                retried: disposition_label == "retry",
                dead_lettered: disposition_label == "dead_letter",
                invalid_dead_lettered: false,
                task: Some(task),
                disposition: Some(disposition),
                invalid: None,
                error: None,
                stop_line: MAINTENANCE_ERROR_LOG_CLEANUP_WORKER_DISPOSE_ONCE_STOP_LINE,
            })
        }
        ErrorLogCleanupWorkerDequeue::Invalid(lease) => {
            let invalid = maintenance_error_log_cleanup_worker_invalid_claim(&lease, &queue_names);
            if let Err(error) = queue.dead_letter_invalid_error_log_cleanup(lease).await {
                return Ok(
                    error_maintenance_error_log_cleanup_worker_dispose_once_summary(
                        "invalid_payload_dead_letter_error",
                        error,
                        queue_names,
                        worker_owner_id,
                        dispose_enabled,
                        max_expired_requeues,
                        expired_requeued,
                        false,
                        true,
                        None,
                        Some(invalid),
                    ),
                );
            }
            Ok(MaintenanceErrorLogCleanupWorkerDisposeOnceSummary {
                status: "invalid_dead_lettered".to_string(),
                reason: Some("invalid_processing_payload_dead_lettered".to_string()),
                queue_names,
                worker_owner_id,
                dispose_enabled,
                max_expired_requeues,
                expired_requeued,
                claimed: false,
                invalid_claimed: true,
                disposed: true,
                retried: false,
                dead_lettered: true,
                invalid_dead_lettered: true,
                task: None,
                disposition: None,
                invalid: Some(invalid),
                error: None,
                stop_line: MAINTENANCE_ERROR_LOG_CLEANUP_WORKER_DISPOSE_ONCE_STOP_LINE,
            })
        }
    }
}

pub fn build_live_candidate_write_service(
    config: &CandidateWriteConfig,
) -> Result<LiveCandidateWriteService, CandidateWriteError> {
    let pool = PgPoolOptions::new()
        .max_connections(5)
        .connect_lazy(&config.database_url)?;
    let repo = SqlxCandidateWriteRepository::new(pool.clone())?;
    let queue = RedisCandidateWriteQueue::new(
        &config.redis_url,
        RedisCandidateWriteQueueNames {
            task_queue_name: config.task_queue_name.clone(),
            export_queue_name: config.export_queue_name.clone(),
            backup_queue_name: config.backup_queue_name.clone(),
            restore_queue_name: config.restore_queue_name.clone(),
        },
        config.rust_restore_executor_enabled,
    )?;
    let text_gateway = Arc::new(LiveCandidateTextGateway::new(
        Arc::new(SqlxTextRuntimeResolver::new(pool)),
        Client::new(),
        config.encryption_key_b64.clone(),
        config.openai_compat_litellm_enabled,
    ));
    Ok(CandidateWriteService::new_with_text_gateway(
        config.runtime_mode,
        repo,
        queue,
        text_gateway,
    ))
}

fn env_flag_explicitly_disabled(raw: Option<&str>) -> bool {
    matches!(
        raw.map(str::trim).map(str::to_ascii_lowercase).as_deref(),
        Some("0" | "false" | "no" | "off")
    )
}

fn env_flag_explicitly_enabled(raw: Option<&str>) -> bool {
    matches!(
        raw.map(str::trim).map(str::to_ascii_lowercase).as_deref(),
        Some("1" | "true" | "yes" | "on")
    )
}

fn backup_cron_scheduler_skip_reason(
    runtime_mode: RuntimeMode,
    python_backup_cron_enabled: Option<&str>,
) -> Option<&'static str> {
    if !matches!(runtime_mode, RuntimeMode::CandidateWrite) {
        return Some("runtime_mode_not_candidate_write");
    }
    if !env_flag_explicitly_disabled(python_backup_cron_enabled) {
        return Some("python_backup_cron_not_disabled");
    }
    None
}

fn backup_cron_scheduler_runtime_skip_reason(
    runtime_mode: RuntimeMode,
    python_backup_cron_enabled: Option<&str>,
    rust_scheduler_enabled: Option<&str>,
) -> Option<&'static str> {
    backup_cron_scheduler_skip_reason(runtime_mode, python_backup_cron_enabled).or_else(|| {
        if env_flag_explicitly_enabled(rust_scheduler_enabled) {
            None
        } else {
            Some("rust_backup_cron_scheduler_not_enabled")
        }
    })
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
) -> Result<String, CandidateWriteError> {
    let Some(owner_id) = raw_owner_id else {
        return Ok(default_owner_id.to_string());
    };
    if owner_id.trim().is_empty() {
        return Ok(default_owner_id.to_string());
    }
    if owner_id != owner_id.trim() {
        return Err(CandidateWriteError::InvalidInput(format!(
            "BLACKBOX_RUST_SCHEDULER_OWNER_ID invalid for {scheduler_lane} scheduler owner id: surrounding whitespace is not allowed"
        )));
    }
    Ok(owner_id)
}

fn backup_cron_scheduler_owner_id() -> Result<String, CandidateWriteError> {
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
) -> Result<i64, CandidateWriteError> {
    let Some(raw_ttl_ms) = raw_ttl_ms else {
        return Ok(default_ttl_ms);
    };
    if raw_ttl_ms.trim().is_empty() {
        return Ok(default_ttl_ms);
    }
    if raw_ttl_ms != raw_ttl_ms.trim() {
        return Err(CandidateWriteError::InvalidInput(format!(
            "{env_name} invalid for {scheduler_lane} scheduler lease ttl: surrounding whitespace is not allowed"
        )));
    }
    let ttl_ms = raw_ttl_ms.parse::<i64>().map_err(|_error| {
        CandidateWriteError::InvalidInput(format!(
            "{env_name} invalid for {scheduler_lane} scheduler lease ttl: expected positive integer milliseconds"
        ))
    })?;
    if ttl_ms <= 0 {
        return Err(CandidateWriteError::InvalidInput(format!(
            "{env_name} invalid for {scheduler_lane} scheduler lease ttl: expected positive integer milliseconds"
        )));
    }
    Ok(ttl_ms)
}

fn backup_cron_scheduler_lease_ttl_ms() -> Result<i64, CandidateWriteError> {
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
) -> Result<u64, CandidateWriteError> {
    let Some(raw_value) = raw_value else {
        return Ok(default_value);
    };
    if raw_value.trim().is_empty() {
        return Ok(default_value);
    }
    if raw_value != raw_value.trim() {
        return Err(CandidateWriteError::InvalidInput(format!(
            "{env_name} invalid for {scheduler_lane} scheduler {field_name}: surrounding whitespace is not allowed"
        )));
    }
    let parsed = raw_value.parse::<u64>().map_err(|_error| {
        CandidateWriteError::InvalidInput(format!(
            "{env_name} invalid for {scheduler_lane} scheduler {field_name}: expected positive integer milliseconds"
        ))
    })?;
    if parsed == 0 {
        return Err(CandidateWriteError::InvalidInput(format!(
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
) -> Result<Option<usize>, CandidateWriteError> {
    let Some(raw_value) = raw_value else {
        return Ok(None);
    };
    if raw_value.trim().is_empty() {
        return Ok(None);
    }
    if raw_value != raw_value.trim() {
        return Err(CandidateWriteError::InvalidInput(format!(
            "{env_name} invalid for {scheduler_lane} scheduler {field_name}: surrounding whitespace is not allowed"
        )));
    }
    let parsed = raw_value.parse::<usize>().map_err(|_error| {
        CandidateWriteError::InvalidInput(format!(
            "{env_name} invalid for {scheduler_lane} scheduler {field_name}: expected positive integer"
        ))
    })?;
    if parsed == 0 {
        return Err(CandidateWriteError::InvalidInput(format!(
            "{env_name} invalid for {scheduler_lane} scheduler {field_name}: expected positive integer"
        )));
    }
    Ok(Some(parsed))
}

pub fn build_backup_cron_scheduler_runtime_plan_from_env()
-> Result<BackupCronSchedulerRuntimePlan, CandidateWriteError> {
    Ok(BackupCronSchedulerRuntimePlan {
        enabled: env_flag_explicitly_enabled(
            std::env::var("RUST_BACKUP_CRON_SCHEDULER_ENABLED")
                .ok()
                .as_deref(),
        ),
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

fn skipped_backup_cron_scheduler_summary(
    reason: &'static str,
    target_date: String,
    schedule_key: String,
    scheduler_owner_id: String,
) -> BackupCronSchedulerOnceSummary {
    BackupCronSchedulerOnceSummary {
        status: "skipped".to_string(),
        reason: Some(reason.to_string()),
        target_date,
        schedule_key,
        scheduler_owner_id,
        active_user_count: 0,
        dispatch_allowed: false,
        dispatched: 0,
        failed: 0,
        lease_decision: None,
        dispatch_results: vec![],
        stop_line: BACKUP_CRON_SCHEDULER_ONCE_STOP_LINE,
    }
}

async fn load_active_backup_cron_user_ids(pool: &PgPool) -> Result<Vec<Uuid>, CandidateWriteError> {
    let rows = sqlx::query("SELECT id FROM users WHERE status = 'active' ORDER BY id")
        .fetch_all(pool)
        .await?;
    rows.into_iter()
        .map(|row| {
            row.try_get::<Uuid, _>("id")
                .map_err(CandidateWriteError::Database)
        })
        .collect()
}

async fn dispatch_backup_cron_candidate_starts(
    service: &LiveCandidateWriteService,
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
    config: &CandidateWriteConfig,
) -> Result<BackupCronSchedulerOnceSummary, CandidateWriteError> {
    let target_date = backup_cron_scheduler_target_date();
    let schedule_key = backup_cron_schedule_key(&target_date);
    let scheduler_owner_id = backup_cron_scheduler_owner_id()?;
    if let Some(reason) = backup_cron_scheduler_skip_reason(
        config.runtime_mode,
        std::env::var("PYTHON_BACKUP_CRON_ENABLED").ok().as_deref(),
    ) {
        return Ok(skipped_backup_cron_scheduler_summary(
            reason,
            target_date,
            schedule_key,
            scheduler_owner_id,
        ));
    }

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
        CandidateWriteError::InvalidInput(format!("backup cron schedule plan failed: {error:?}"))
    })?;

    let lease_store = RedisSchedulerLeaseStore::new(&config.redis_url).map_err(|error| {
        CandidateWriteError::InvalidInput(format!(
            "backup cron scheduler lock store failed: {error}"
        ))
    })?;
    let lease_decision = lease_store
        .acquire_or_suppress_duplicate(schedule_plan.lease_request.clone(), run_at_epoch_ms)
        .await
        .map_err(|error| {
            CandidateWriteError::InvalidInput(format!(
                "backup cron scheduler lock acquire failed: {error}"
            ))
        })?;
    let dispatch_plan = build_backup_cron_lease_gated_dispatch_plan(&schedule_plan, lease_decision)
        .map_err(|error| {
            CandidateWriteError::InvalidInput(format!(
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

    let service = build_live_candidate_write_service(config)?;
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

fn skipped_backup_cron_scheduler_runtime_summary(
    reason: &'static str,
    plan: BackupCronSchedulerRuntimePlan,
) -> BackupCronSchedulerRuntimeSummary {
    BackupCronSchedulerRuntimeSummary {
        status: "skipped".to_string(),
        reason: Some(reason.to_string()),
        scheduler_enabled: plan.enabled,
        interval_ms: plan.interval_ms,
        max_iterations: plan.max_iterations,
        iterations_completed: 0,
        dispatched: 0,
        failed: 0,
        iteration_summaries: vec![],
        stop_line: BACKUP_CRON_SCHEDULER_RUNTIME_STOP_LINE,
    }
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
    config: &CandidateWriteConfig,
) -> Result<BackupCronSchedulerRuntimeSummary, CandidateWriteError> {
    let plan = build_backup_cron_scheduler_runtime_plan_from_env()?;
    if let Some(reason) = backup_cron_scheduler_runtime_skip_reason(
        config.runtime_mode,
        std::env::var("PYTHON_BACKUP_CRON_ENABLED").ok().as_deref(),
        std::env::var("RUST_BACKUP_CRON_SCHEDULER_ENABLED")
            .ok()
            .as_deref(),
    ) {
        return Ok(skipped_backup_cron_scheduler_runtime_summary(reason, plan));
    }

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

fn moments_diary_cron_scheduler_skip_reason(
    runtime_mode: RuntimeMode,
    python_moments_cron_enabled: Option<&str>,
    python_diary_cron_enabled: Option<&str>,
) -> Option<&'static str> {
    if !matches!(runtime_mode, RuntimeMode::CandidateWrite) {
        return Some("runtime_mode_not_candidate_write");
    }
    if !env_flag_explicitly_disabled(python_moments_cron_enabled) {
        return Some("python_moments_cron_not_disabled");
    }
    if !env_flag_explicitly_disabled(python_diary_cron_enabled) {
        return Some("python_diary_cron_not_disabled");
    }
    None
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

fn moments_diary_cron_scheduler_owner_id() -> Result<String, CandidateWriteError> {
    cron_scheduler_owner_id_from_env_value(
        std::env::var("BLACKBOX_RUST_SCHEDULER_OWNER_ID").ok(),
        "blackbox-rust-moments-diary-cron-scheduler-preview",
        "moments/diary cron",
    )
}

fn moments_diary_cron_scheduler_lease_ttl_ms() -> Result<i64, CandidateWriteError> {
    cron_scheduler_lease_ttl_ms_from_env_value(
        std::env::var("RUST_MOMENTS_DIARY_CRON_LEASE_TTL_MS").ok(),
        60 * 1000,
        "RUST_MOMENTS_DIARY_CRON_LEASE_TTL_MS",
        "moments/diary cron",
    )
}

fn skipped_moments_diary_cron_domain_summary(
    domain: &'static str,
    reason: &'static str,
) -> MomentsDiaryCronSchedulerPreviewDomainSummary {
    MomentsDiaryCronSchedulerPreviewDomainSummary {
        domain,
        status: "skipped".to_string(),
        reason: Some(reason.to_string()),
        candidate_count: 0,
        dispatch_allowed: false,
        lease_decision: None,
        preview_starts: vec![],
        preview_worker_messages: vec![],
        preview_worker_envelopes: vec![],
        preview_reliable_queue_messages: vec![],
        preview_reliable_queue_enqueue_plans: vec![],
    }
}

fn skipped_moments_diary_cron_scheduler_summary(
    reason: &'static str,
    target_minute: String,
    target_date: String,
    moments_schedule_key: String,
    diary_schedule_key: String,
    scheduler_owner_id: String,
) -> MomentsDiaryCronSchedulerPreviewSummary {
    MomentsDiaryCronSchedulerPreviewSummary {
        status: "skipped".to_string(),
        reason: Some(reason.to_string()),
        target_minute,
        target_date,
        moments_schedule_key,
        diary_schedule_key,
        scheduler_owner_id,
        moments: skipped_moments_diary_cron_domain_summary(
            crate::MOMENTS_CRON_SCHEDULER_DOMAIN,
            reason,
        ),
        diary: skipped_moments_diary_cron_domain_summary(
            crate::DIARY_CRON_SCHEDULER_DOMAIN,
            reason,
        ),
        stop_line: MOMENTS_DIARY_CRON_SCHEDULER_PREVIEW_STOP_LINE,
    }
}

async fn load_moments_cron_candidates(
    pool: &PgPool,
    target_minute: &str,
) -> Result<Vec<MomentsCronCandidate>, CandidateWriteError> {
    let rows = sqlx::query(
        "SELECT users.id AS user_id, ai_characters.id AS character_id \
         FROM users \
         JOIN ai_characters ON ai_characters.user_id = users.id \
         WHERE users.status = 'active' AND ai_characters.moment_enabled = TRUE \
         ORDER BY users.id, ai_characters.id",
    )
    .fetch_all(pool)
    .await?;

    rows.into_iter()
        .map(|row| {
            Ok(MomentsCronCandidate {
                user_id: row.try_get::<Uuid, _>("user_id")?,
                character_id: row.try_get::<Uuid, _>("character_id")?,
                local_minute: target_minute.to_string(),
                trigger_kind: "scheduler_preview".to_string(),
            })
        })
        .collect::<Result<Vec<_>, sqlx::Error>>()
        .map_err(CandidateWriteError::Database)
}

async fn load_diary_cron_candidates(
    pool: &PgPool,
    target_date: &str,
) -> Result<Vec<DiaryCronCandidate>, CandidateWriteError> {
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
        .map_err(CandidateWriteError::Database)
}

fn build_moments_diary_preview_domain_summary(
    dispatch_plan: MomentsDiaryCronLeaseGatedDispatchPlan,
    candidate_count: usize,
    now_epoch_ms: i64,
) -> Result<MomentsDiaryCronSchedulerPreviewDomainSummary, CandidateWriteError> {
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
        candidate_count,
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
) -> Result<Vec<MomentsDiaryWorkerRuntimeMessagePlan>, CandidateWriteError> {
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
                CandidateWriteError::InvalidInput(format!(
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
                CandidateWriteError::InvalidInput(format!(
                    "diary cron worker message preview failed: {error:?}"
                ))
            }),
        })
        .collect()
}

fn build_moments_diary_preview_worker_envelopes(
    messages: &[MomentsDiaryWorkerRuntimeMessagePlan],
) -> Result<Vec<MomentsDiaryWorkerTaskEnvelope>, CandidateWriteError> {
    messages
        .iter()
        .map(|message| {
            build_moments_diary_worker_task_envelope(message).map_err(|error| {
                CandidateWriteError::InvalidInput(format!(
                    "moments/diary worker envelope preview failed: {error:?}"
                ))
            })
        })
        .collect()
}

fn build_moments_diary_preview_reliable_queue_messages(
    messages: &[MomentsDiaryWorkerRuntimeMessagePlan],
    now_epoch_ms: i64,
) -> Result<Vec<ReliableQueueMessage>, CandidateWriteError> {
    messages
        .iter()
        .map(|message| {
            build_moments_diary_reliable_queue_message(message, now_epoch_ms).map_err(|error| {
                CandidateWriteError::InvalidInput(format!(
                    "moments/diary reliable queue message preview failed: {error:?}"
                ))
            })
        })
        .collect()
}

fn build_moments_diary_preview_reliable_queue_enqueue_plans(
    messages: &[MomentsDiaryWorkerRuntimeMessagePlan],
    queue_messages: &[ReliableQueueMessage],
) -> Result<Vec<RedisReliableQueueEnqueuePlan>, CandidateWriteError> {
    if messages.len() != queue_messages.len() {
        return Err(CandidateWriteError::InvalidInput(
            "moments/diary reliable queue enqueue plan preview mismatch".to_string(),
        ));
    }
    messages
        .iter()
        .zip(queue_messages)
        .map(|(message, queue_message)| {
            build_moments_diary_reliable_queue_enqueue_plan(message, queue_message).map_err(
                |error| {
                    CandidateWriteError::InvalidInput(format!(
                        "moments/diary reliable queue enqueue plan preview failed: {error:?}"
                    ))
                },
            )
        })
        .collect()
}

fn moments_diary_cron_scheduler_enqueue_once_skip_reason(
    runtime_mode: RuntimeMode,
    python_moments_cron_enabled: Option<&str>,
    python_diary_cron_enabled: Option<&str>,
    rust_enqueue_enabled: Option<&str>,
) -> Option<&'static str> {
    moments_diary_cron_scheduler_skip_reason(
        runtime_mode,
        python_moments_cron_enabled,
        python_diary_cron_enabled,
    )
    .or_else(|| {
        if env_flag_explicitly_enabled(rust_enqueue_enabled) {
            None
        } else {
            Some("rust_moments_diary_cron_enqueue_not_enabled")
        }
    })
}

fn moments_diary_cron_scheduler_duplicate_probe_skip_reason(
    runtime_mode: RuntimeMode,
    python_moments_cron_enabled: Option<&str>,
    python_diary_cron_enabled: Option<&str>,
    rust_duplicate_probe_enabled: Option<&str>,
) -> Option<&'static str> {
    moments_diary_cron_scheduler_skip_reason(
        runtime_mode,
        python_moments_cron_enabled,
        python_diary_cron_enabled,
    )
    .or_else(|| {
        if env_flag_explicitly_enabled(rust_duplicate_probe_enabled) {
            None
        } else {
            Some("rust_moments_diary_cron_duplicate_probe_not_enabled")
        }
    })
}

fn moments_diary_cron_scheduler_runtime_skip_reason(
    runtime_mode: RuntimeMode,
    python_moments_cron_enabled: Option<&str>,
    python_diary_cron_enabled: Option<&str>,
    rust_scheduler_enabled: Option<&str>,
    rust_enqueue_enabled: Option<&str>,
) -> Option<&'static str> {
    moments_diary_cron_scheduler_skip_reason(
        runtime_mode,
        python_moments_cron_enabled,
        python_diary_cron_enabled,
    )
    .or_else(|| {
        if env_flag_explicitly_enabled(rust_scheduler_enabled) {
            None
        } else {
            Some("rust_moments_diary_cron_scheduler_not_enabled")
        }
    })
    .or_else(|| {
        if env_flag_explicitly_enabled(rust_enqueue_enabled) {
            None
        } else {
            Some("rust_moments_diary_cron_enqueue_not_enabled")
        }
    })
}

fn moments_diary_cron_scheduler_positive_u64_from_env_value(
    raw_value: Option<String>,
    default_value: u64,
    env_name: &'static str,
    field_name: &'static str,
) -> Result<u64, CandidateWriteError> {
    let Some(raw_value) = raw_value else {
        return Ok(default_value);
    };
    if raw_value.trim().is_empty() {
        return Ok(default_value);
    }
    if raw_value != raw_value.trim() {
        return Err(CandidateWriteError::InvalidInput(format!(
            "{env_name} invalid for moments/diary cron scheduler {field_name}: surrounding whitespace is not allowed"
        )));
    }
    let parsed = raw_value.parse::<u64>().map_err(|_error| {
        CandidateWriteError::InvalidInput(format!(
            "{env_name} invalid for moments/diary cron scheduler {field_name}: expected positive integer milliseconds"
        ))
    })?;
    if parsed == 0 {
        return Err(CandidateWriteError::InvalidInput(format!(
            "{env_name} invalid for moments/diary cron scheduler {field_name}: expected positive integer milliseconds"
        )));
    }
    Ok(parsed)
}

fn moments_diary_cron_scheduler_optional_usize_from_env_value(
    raw_value: Option<String>,
    env_name: &'static str,
    field_name: &'static str,
) -> Result<Option<usize>, CandidateWriteError> {
    let Some(raw_value) = raw_value else {
        return Ok(None);
    };
    if raw_value.trim().is_empty() {
        return Ok(None);
    }
    if raw_value != raw_value.trim() {
        return Err(CandidateWriteError::InvalidInput(format!(
            "{env_name} invalid for moments/diary cron scheduler {field_name}: surrounding whitespace is not allowed"
        )));
    }
    let parsed = raw_value.parse::<usize>().map_err(|_error| {
        CandidateWriteError::InvalidInput(format!(
            "{env_name} invalid for moments/diary cron scheduler {field_name}: expected positive integer"
        ))
    })?;
    if parsed == 0 {
        return Err(CandidateWriteError::InvalidInput(format!(
            "{env_name} invalid for moments/diary cron scheduler {field_name}: expected positive integer"
        )));
    }
    Ok(Some(parsed))
}

pub fn build_moments_diary_cron_scheduler_runtime_plan_from_env()
-> Result<MomentsDiaryCronSchedulerRuntimePlan, CandidateWriteError> {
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

fn skipped_moments_diary_cron_duplicate_probe_domain_summary(
    domain: &'static str,
    reason: &'static str,
    schedule_key: String,
    scheduler_owner_id: &str,
    run_at_epoch_ms: i64,
) -> MomentsDiaryCronSchedulerDuplicateProbeDomainSummary {
    MomentsDiaryCronSchedulerDuplicateProbeDomainSummary {
        domain,
        status: "skipped".to_string(),
        reason: Some(reason.to_string()),
        schedule_key,
        scheduler_owner_id: scheduler_owner_id.to_string(),
        run_at_epoch_ms,
        first_lease_decision: None,
        duplicate_probe_decision: None,
        duplicate_suppressed: false,
        failed: false,
        stop_line: MOMENTS_DIARY_CRON_SCHEDULER_DUPLICATE_PROBE_STOP_LINE,
    }
}

fn skipped_moments_diary_cron_duplicate_probe_summary(
    reason: &'static str,
    target_minute: String,
    target_date: String,
    moments_schedule_key: String,
    diary_schedule_key: String,
    scheduler_owner_id: String,
    duplicate_probe_enabled: bool,
    run_at_epoch_ms: i64,
) -> MomentsDiaryCronSchedulerDuplicateProbeSummary {
    MomentsDiaryCronSchedulerDuplicateProbeSummary {
        status: "skipped".to_string(),
        reason: Some(reason.to_string()),
        target_minute,
        target_date,
        moments: skipped_moments_diary_cron_duplicate_probe_domain_summary(
            crate::MOMENTS_CRON_SCHEDULER_DOMAIN,
            reason,
            moments_schedule_key.clone(),
            &scheduler_owner_id,
            run_at_epoch_ms,
        ),
        diary: skipped_moments_diary_cron_duplicate_probe_domain_summary(
            crate::DIARY_CRON_SCHEDULER_DOMAIN,
            reason,
            diary_schedule_key.clone(),
            &scheduler_owner_id,
            run_at_epoch_ms,
        ),
        moments_schedule_key,
        diary_schedule_key,
        scheduler_owner_id,
        duplicate_probe_enabled,
        duplicate_suppressed: 0,
        failed: 0,
        stop_line: MOMENTS_DIARY_CRON_SCHEDULER_DUPLICATE_PROBE_STOP_LINE,
    }
}

async fn run_moments_diary_cron_duplicate_probe_domain(
    lease_store: &RedisSchedulerLeaseStore,
    domain: &'static str,
    schedule_key: String,
    scheduler_owner_id: &str,
    run_at_epoch_ms: i64,
    lease_ttl_ms: i64,
) -> MomentsDiaryCronSchedulerDuplicateProbeDomainSummary {
    let request = match crate::scheduler_lock::build_scheduler_lease_request(
        domain,
        schedule_key.clone(),
        scheduler_owner_id.to_string(),
        run_at_epoch_ms,
        lease_ttl_ms,
    ) {
        Ok(request) => request,
        Err(_error) => {
            return MomentsDiaryCronSchedulerDuplicateProbeDomainSummary {
                domain,
                status: "error".to_string(),
                reason: Some("scheduler_lease_request_error".to_string()),
                schedule_key,
                scheduler_owner_id: scheduler_owner_id.to_string(),
                run_at_epoch_ms,
                first_lease_decision: None,
                duplicate_probe_decision: None,
                duplicate_suppressed: false,
                failed: true,
                stop_line: MOMENTS_DIARY_CRON_SCHEDULER_DUPLICATE_PROBE_STOP_LINE,
            };
        }
    };
    let first_lease_decision = match lease_store
        .acquire_or_suppress_duplicate(request.clone(), run_at_epoch_ms)
        .await
    {
        Ok(decision) => decision,
        Err(error) => {
            return MomentsDiaryCronSchedulerDuplicateProbeDomainSummary {
                domain,
                status: "error".to_string(),
                reason: Some(format!("scheduler_first_lock_error:{error}")),
                schedule_key,
                scheduler_owner_id: scheduler_owner_id.to_string(),
                run_at_epoch_ms,
                first_lease_decision: None,
                duplicate_probe_decision: None,
                duplicate_suppressed: false,
                failed: true,
                stop_line: MOMENTS_DIARY_CRON_SCHEDULER_DUPLICATE_PROBE_STOP_LINE,
            };
        }
    };
    let duplicate_probe_decision = match lease_store
        .acquire_or_suppress_duplicate(request, run_at_epoch_ms)
        .await
    {
        Ok(decision) => decision,
        Err(error) => {
            return MomentsDiaryCronSchedulerDuplicateProbeDomainSummary {
                domain,
                status: "error".to_string(),
                reason: Some(format!("scheduler_duplicate_probe_error:{error}")),
                schedule_key,
                scheduler_owner_id: scheduler_owner_id.to_string(),
                run_at_epoch_ms,
                first_lease_decision: Some(first_lease_decision),
                duplicate_probe_decision: None,
                duplicate_suppressed: false,
                failed: true,
                stop_line: MOMENTS_DIARY_CRON_SCHEDULER_DUPLICATE_PROBE_STOP_LINE,
            };
        }
    };
    let duplicate_suppressed = matches!(
        duplicate_probe_decision,
        crate::scheduler_lock::SchedulerLeaseDecision::DuplicateSuppressed { .. }
    );
    MomentsDiaryCronSchedulerDuplicateProbeDomainSummary {
        domain,
        status: if duplicate_suppressed {
            "duplicate_suppressed".to_string()
        } else {
            "probe_failed".to_string()
        },
        reason: if duplicate_suppressed {
            Some("second_probe_suppressed_by_redis_lock".to_string())
        } else {
            Some("second_probe_was_not_duplicate_suppressed".to_string())
        },
        schedule_key,
        scheduler_owner_id: scheduler_owner_id.to_string(),
        run_at_epoch_ms,
        first_lease_decision: Some(first_lease_decision),
        duplicate_probe_decision: Some(duplicate_probe_decision),
        duplicate_suppressed,
        failed: !duplicate_suppressed,
        stop_line: MOMENTS_DIARY_CRON_SCHEDULER_DUPLICATE_PROBE_STOP_LINE,
    }
}

fn build_moments_diary_cron_duplicate_probe_summary(
    target_minute: String,
    target_date: String,
    moments_schedule_key: String,
    diary_schedule_key: String,
    scheduler_owner_id: String,
    duplicate_probe_enabled: bool,
    moments: MomentsDiaryCronSchedulerDuplicateProbeDomainSummary,
    diary: MomentsDiaryCronSchedulerDuplicateProbeDomainSummary,
) -> MomentsDiaryCronSchedulerDuplicateProbeSummary {
    let duplicate_suppressed =
        usize::from(moments.duplicate_suppressed) + usize::from(diary.duplicate_suppressed);
    let failed = usize::from(moments.failed) + usize::from(diary.failed);
    MomentsDiaryCronSchedulerDuplicateProbeSummary {
        status: if failed > 0 {
            "partial_error".to_string()
        } else if duplicate_suppressed > 0 {
            "duplicate_suppressed".to_string()
        } else {
            "idle".to_string()
        },
        reason: if failed > 0 {
            Some("scheduler_duplicate_probe_error".to_string())
        } else if duplicate_suppressed > 0 {
            Some("second_probe_suppressed_by_redis_lock".to_string())
        } else {
            None
        },
        target_minute,
        target_date,
        moments_schedule_key,
        diary_schedule_key,
        scheduler_owner_id,
        duplicate_probe_enabled,
        moments,
        diary,
        duplicate_suppressed,
        failed,
        stop_line: MOMENTS_DIARY_CRON_SCHEDULER_DUPLICATE_PROBE_STOP_LINE,
    }
}

pub async fn run_moments_diary_cron_scheduler_duplicate_probe(
    config: &CandidateWriteConfig,
) -> Result<MomentsDiaryCronSchedulerDuplicateProbeSummary, CandidateWriteError> {
    let target_minute = moments_diary_cron_scheduler_target_minute();
    let target_date = moments_diary_cron_scheduler_target_date();
    let duplicate_probe_moments_schedule_key = moments_cron_schedule_key(&target_minute);
    let duplicate_probe_diary_schedule_key = diary_cron_schedule_key(&target_minute);
    let scheduler_owner_id = moments_diary_cron_scheduler_owner_id()?;
    let duplicate_probe_enabled = env_flag_explicitly_enabled(
        std::env::var("RUST_MOMENTS_DIARY_CRON_DUPLICATE_PROBE_ENABLED")
            .ok()
            .as_deref(),
    );
    let run_at_epoch_ms = Utc::now().timestamp_millis();
    if let Some(reason) = moments_diary_cron_scheduler_duplicate_probe_skip_reason(
        config.runtime_mode,
        std::env::var("PYTHON_MOMENTS_CRON_ENABLED").ok().as_deref(),
        std::env::var("PYTHON_DIARY_CRON_ENABLED").ok().as_deref(),
        std::env::var("RUST_MOMENTS_DIARY_CRON_DUPLICATE_PROBE_ENABLED")
            .ok()
            .as_deref(),
    ) {
        return Ok(skipped_moments_diary_cron_duplicate_probe_summary(
            reason,
            target_minute,
            target_date,
            duplicate_probe_moments_schedule_key,
            duplicate_probe_diary_schedule_key,
            scheduler_owner_id,
            duplicate_probe_enabled,
            run_at_epoch_ms,
        ));
    }

    let lease_store = RedisSchedulerLeaseStore::new(&config.redis_url).map_err(|error| {
        CandidateWriteError::InvalidInput(format!(
            "moments/diary cron duplicate-probe lock store failed: {error}"
        ))
    })?;
    let lease_ttl_ms = moments_diary_cron_scheduler_lease_ttl_ms()?;
    let moments = run_moments_diary_cron_duplicate_probe_domain(
        &lease_store,
        crate::MOMENTS_CRON_SCHEDULER_DOMAIN,
        duplicate_probe_moments_schedule_key.clone(),
        &scheduler_owner_id,
        run_at_epoch_ms,
        lease_ttl_ms,
    )
    .await;
    let diary = run_moments_diary_cron_duplicate_probe_domain(
        &lease_store,
        crate::DIARY_CRON_SCHEDULER_DOMAIN,
        duplicate_probe_diary_schedule_key.clone(),
        &scheduler_owner_id,
        run_at_epoch_ms,
        lease_ttl_ms,
    )
    .await;

    Ok(build_moments_diary_cron_duplicate_probe_summary(
        target_minute,
        target_date,
        duplicate_probe_moments_schedule_key,
        duplicate_probe_diary_schedule_key,
        scheduler_owner_id,
        duplicate_probe_enabled,
        moments,
        diary,
    ))
}

fn skipped_moments_diary_cron_enqueue_domain_summary(
    domain: &'static str,
    reason: &'static str,
) -> MomentsDiaryCronSchedulerEnqueueDomainSummary {
    MomentsDiaryCronSchedulerEnqueueDomainSummary {
        domain,
        status: "skipped".to_string(),
        reason: Some(reason.to_string()),
        candidate_count: 0,
        dispatch_allowed: false,
        lease_decision: None,
        scheduled_starts: vec![],
        worker_messages: vec![],
        reliable_queue_messages: vec![],
        reliable_queue_enqueue_plans: vec![],
        enqueue_results: vec![],
        enqueued: 0,
        failed: 0,
    }
}

fn skipped_moments_diary_cron_enqueue_summary(
    reason: &'static str,
    target_minute: String,
    target_date: String,
    moments_schedule_key: String,
    diary_schedule_key: String,
    scheduler_owner_id: String,
    enqueue_enabled: bool,
) -> MomentsDiaryCronSchedulerEnqueueOnceSummary {
    MomentsDiaryCronSchedulerEnqueueOnceSummary {
        status: "skipped".to_string(),
        reason: Some(reason.to_string()),
        target_minute,
        target_date,
        moments_schedule_key,
        diary_schedule_key,
        scheduler_owner_id,
        enqueue_enabled,
        moments: skipped_moments_diary_cron_enqueue_domain_summary(
            crate::MOMENTS_CRON_SCHEDULER_DOMAIN,
            reason,
        ),
        diary: skipped_moments_diary_cron_enqueue_domain_summary(
            crate::DIARY_CRON_SCHEDULER_DOMAIN,
            reason,
        ),
        enqueued: 0,
        failed: 0,
        stop_line: MOMENTS_DIARY_CRON_SCHEDULER_ENQUEUE_ONCE_STOP_LINE,
    }
}

fn build_moments_diary_configured_reliable_queue_names(
    config: &CandidateWriteConfig,
    message: &MomentsDiaryWorkerRuntimeMessagePlan,
) -> Result<RedisReliableQueueNames, CandidateWriteError> {
    let default_names = build_moments_diary_reliable_queue_names(message).map_err(|error| {
        CandidateWriteError::InvalidInput(format!(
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
            return Err(CandidateWriteError::InvalidInput(format!(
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
    config: &CandidateWriteConfig,
    messages: &[MomentsDiaryWorkerRuntimeMessagePlan],
    queue_messages: &[ReliableQueueMessage],
) -> Result<Vec<RedisReliableQueueEnqueuePlan>, CandidateWriteError> {
    if messages.len() != queue_messages.len() {
        return Err(CandidateWriteError::InvalidInput(
            "moments/diary reliable queue enqueue plan mismatch".to_string(),
        ));
    }
    messages
        .iter()
        .zip(queue_messages)
        .map(|(message, queue_message)| {
            build_moments_diary_reliable_queue_enqueue_plan(message, queue_message).map_err(
                |error| {
                    CandidateWriteError::InvalidInput(format!(
                        "moments/diary reliable queue enqueue plan validation failed: {error:?}"
                    ))
                },
            )?;
            let names = build_moments_diary_configured_reliable_queue_names(config, message)?;
            build_redis_reliable_queue_enqueue_plan(&names, queue_message).map_err(|error| {
                CandidateWriteError::InvalidInput(format!(
                    "moments/diary reliable queue configured enqueue plan failed: {error}"
                ))
            })
        })
        .collect()
}

fn build_moments_diary_enqueue_domain_summary_without_io(
    config: &CandidateWriteConfig,
    dispatch_plan: MomentsDiaryCronLeaseGatedDispatchPlan,
    candidate_count: usize,
    now_epoch_ms: i64,
) -> Result<MomentsDiaryCronSchedulerEnqueueDomainSummary, CandidateWriteError> {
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
        candidate_count,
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
    config: &CandidateWriteConfig,
    summary: &mut MomentsDiaryCronSchedulerEnqueueDomainSummary,
) -> Result<(), CandidateWriteError> {
    if !summary.dispatch_allowed {
        return Ok(());
    }
    if summary.worker_messages.len() != summary.reliable_queue_messages.len()
        || summary.worker_messages.len() != summary.reliable_queue_enqueue_plans.len()
    {
        return Err(CandidateWriteError::InvalidInput(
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
            return Err(CandidateWriteError::InvalidInput(
                "moments/diary reliable queue enqueue plan queue mismatch".to_string(),
            ));
        }
        let store =
            RedisReliableQueueStore::new(&config.redis_url, queue_names).map_err(|error| {
                CandidateWriteError::InvalidInput(format!(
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
    config: &CandidateWriteConfig,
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
    CandidateWriteError,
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
        CandidateWriteError::InvalidInput(format!("moments cron schedule plan failed: {error:?}"))
    })?;
    let diary_plan = build_diary_cron_schedule_plan(
        diary_candidates,
        target_minute.to_string(),
        scheduler_owner_id.to_string(),
        run_at_epoch_ms,
        lease_ttl_ms,
    )
    .map_err(|error| {
        CandidateWriteError::InvalidInput(format!("diary cron schedule plan failed: {error:?}"))
    })?;

    let lease_store = RedisSchedulerLeaseStore::new(&config.redis_url).map_err(|error| {
        CandidateWriteError::InvalidInput(format!(
            "moments/diary cron scheduler lock store failed: {error}"
        ))
    })?;
    let moments_lease_decision = lease_store
        .acquire_or_suppress_duplicate(moments_plan.lease_request.clone(), run_at_epoch_ms)
        .await
        .map_err(|error| {
            CandidateWriteError::InvalidInput(format!(
                "moments cron scheduler lock acquire failed: {error}"
            ))
        })?;
    let diary_lease_decision = lease_store
        .acquire_or_suppress_duplicate(diary_plan.lease_request.clone(), run_at_epoch_ms)
        .await
        .map_err(|error| {
            CandidateWriteError::InvalidInput(format!(
                "diary cron scheduler lock acquire failed: {error}"
            ))
        })?;

    let moments_candidate_count = moments_plan.starts.len();
    let diary_candidate_count = diary_plan.starts.len();
    let moments_dispatch_plan =
        build_moments_diary_cron_lease_gated_dispatch_plan(&moments_plan, moments_lease_decision)
            .map_err(|error| {
            CandidateWriteError::InvalidInput(format!(
                "moments cron lease-gated dispatch plan failed: {error:?}"
            ))
        })?;
    let diary_dispatch_plan =
        build_moments_diary_cron_lease_gated_dispatch_plan(&diary_plan, diary_lease_decision)
            .map_err(|error| {
                CandidateWriteError::InvalidInput(format!(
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
    config: &CandidateWriteConfig,
) -> Result<MomentsDiaryCronSchedulerPreviewSummary, CandidateWriteError> {
    let target_minute = moments_diary_cron_scheduler_target_minute();
    let target_date = moments_diary_cron_scheduler_target_date();
    let moments_schedule_key = moments_cron_schedule_key(&target_minute);
    let diary_schedule_key = diary_cron_schedule_key(&target_minute);
    let scheduler_owner_id = moments_diary_cron_scheduler_owner_id()?;
    if let Some(reason) = moments_diary_cron_scheduler_skip_reason(
        config.runtime_mode,
        std::env::var("PYTHON_MOMENTS_CRON_ENABLED").ok().as_deref(),
        std::env::var("PYTHON_DIARY_CRON_ENABLED").ok().as_deref(),
    ) {
        return Ok(skipped_moments_diary_cron_scheduler_summary(
            reason,
            target_minute,
            target_date,
            moments_schedule_key,
            diary_schedule_key,
            scheduler_owner_id,
        ));
    }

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
    config: &CandidateWriteConfig,
) -> Result<MomentsDiaryCronSchedulerEnqueueOnceSummary, CandidateWriteError> {
    let target_minute = moments_diary_cron_scheduler_target_minute();
    let target_date = moments_diary_cron_scheduler_target_date();
    let moments_schedule_key = moments_cron_schedule_key(&target_minute);
    let diary_schedule_key = diary_cron_schedule_key(&target_minute);
    let scheduler_owner_id = moments_diary_cron_scheduler_owner_id()?;
    let enqueue_enabled = env_flag_explicitly_enabled(
        std::env::var("RUST_MOMENTS_DIARY_CRON_ENQUEUE_ENABLED")
            .ok()
            .as_deref(),
    );
    if let Some(reason) = moments_diary_cron_scheduler_enqueue_once_skip_reason(
        config.runtime_mode,
        std::env::var("PYTHON_MOMENTS_CRON_ENABLED").ok().as_deref(),
        std::env::var("PYTHON_DIARY_CRON_ENABLED").ok().as_deref(),
        std::env::var("RUST_MOMENTS_DIARY_CRON_ENQUEUE_ENABLED")
            .ok()
            .as_deref(),
    ) {
        return Ok(skipped_moments_diary_cron_enqueue_summary(
            reason,
            target_minute,
            target_date,
            moments_schedule_key,
            diary_schedule_key,
            scheduler_owner_id,
            enqueue_enabled,
        ));
    }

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

fn skipped_moments_diary_cron_scheduler_runtime_summary(
    reason: &'static str,
    plan: MomentsDiaryCronSchedulerRuntimePlan,
    enqueue_enabled: bool,
) -> MomentsDiaryCronSchedulerRuntimeSummary {
    MomentsDiaryCronSchedulerRuntimeSummary {
        status: "skipped".to_string(),
        reason: Some(reason.to_string()),
        scheduler_enabled: plan.enabled,
        enqueue_enabled,
        interval_ms: plan.interval_ms,
        max_iterations: plan.max_iterations,
        iterations_completed: 0,
        enqueued: 0,
        failed: 0,
        iteration_summaries: vec![],
        stop_line: MOMENTS_DIARY_CRON_SCHEDULER_RUNTIME_STOP_LINE,
    }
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
    config: &CandidateWriteConfig,
) -> Result<MomentsDiaryCronSchedulerRuntimeSummary, CandidateWriteError> {
    let plan = build_moments_diary_cron_scheduler_runtime_plan_from_env()?;
    let enqueue_enabled = env_flag_explicitly_enabled(
        std::env::var("RUST_MOMENTS_DIARY_CRON_ENQUEUE_ENABLED")
            .ok()
            .as_deref(),
    );
    if let Some(reason) = moments_diary_cron_scheduler_runtime_skip_reason(
        config.runtime_mode,
        std::env::var("PYTHON_MOMENTS_CRON_ENABLED").ok().as_deref(),
        std::env::var("PYTHON_DIARY_CRON_ENABLED").ok().as_deref(),
        std::env::var("RUST_MOMENTS_DIARY_CRON_SCHEDULER_ENABLED")
            .ok()
            .as_deref(),
        std::env::var("RUST_MOMENTS_DIARY_CRON_ENQUEUE_ENABLED")
            .ok()
            .as_deref(),
    ) {
        return Ok(skipped_moments_diary_cron_scheduler_runtime_summary(
            reason,
            plan,
            enqueue_enabled,
        ));
    }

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

fn moments_diary_worker_claim_once_skip_reason(
    runtime_mode: RuntimeMode,
    python_moments_worker_enabled: Option<&str>,
    python_diary_worker_enabled: Option<&str>,
    rust_claim_once_enabled: Option<&str>,
) -> Option<&'static str> {
    if !matches!(runtime_mode, RuntimeMode::CandidateWrite) {
        return Some("runtime_mode_not_candidate_write");
    }
    if !env_flag_explicitly_disabled(python_moments_worker_enabled) {
        return Some("python_moments_worker_not_disabled");
    }
    if !env_flag_explicitly_disabled(python_diary_worker_enabled) {
        return Some("python_diary_worker_not_disabled");
    }
    if !env_flag_explicitly_enabled(rust_claim_once_enabled) {
        return Some("rust_moments_diary_worker_claim_once_not_enabled");
    }
    None
}

fn moments_diary_worker_owner_id_from_env_value(
    raw_owner_id: Option<String>,
    default_owner_id: &'static str,
) -> Result<String, CandidateWriteError> {
    let Some(owner_id) = raw_owner_id else {
        return Ok(default_owner_id.to_string());
    };
    if owner_id.trim().is_empty() {
        return Ok(default_owner_id.to_string());
    }
    validate_redis_reliable_queue_processing_key(&owner_id).map_err(|error| {
        CandidateWriteError::InvalidInput(format!(
            "BLACKBOX_RUST_WORKER_OWNER_ID invalid for moments/diary worker processing key: {error}"
        ))
    })?;
    Ok(owner_id)
}

fn moments_diary_worker_claim_once_owner_id() -> Result<String, CandidateWriteError> {
    moments_diary_worker_owner_id_from_env_value(
        std::env::var("BLACKBOX_RUST_WORKER_OWNER_ID").ok(),
        "blackbox-rust-moments-diary-worker-claim-once",
    )
}

fn moments_diary_worker_max_expired_requeues() -> Result<usize, CandidateWriteError> {
    worker_max_expired_requeues_from_env_value(
        std::env::var("RUST_MOMENTS_DIARY_WORKER_MAX_EXPIRED_REQUEUES").ok(),
        1,
        "RUST_MOMENTS_DIARY_WORKER_MAX_EXPIRED_REQUEUES",
        "moments/diary worker",
    )
}

fn build_moments_diary_configured_reliable_queue_names_for_domain(
    config: &CandidateWriteConfig,
    domain: &str,
) -> Result<RedisReliableQueueNames, CandidateWriteError> {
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
            return Err(CandidateWriteError::InvalidInput(format!(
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
        CandidateWriteError::InvalidInput(format!(
            "moments/diary worker configured queue names invalid for {domain}: {error}"
        ))
    })?;
    Ok(queue_names)
}

fn skipped_moments_diary_worker_claim_once_domain_summary(
    domain: &'static str,
    reason: &'static str,
    queue_names: RedisReliableQueueNames,
    worker_owner_id: &str,
    max_expired_requeues: usize,
) -> MomentsDiaryWorkerClaimOnceDomainSummary {
    MomentsDiaryWorkerClaimOnceDomainSummary {
        domain,
        status: "skipped".to_string(),
        reason: Some(reason.to_string()),
        queue_names,
        worker_owner_id: worker_owner_id.to_string(),
        max_expired_requeues,
        expired_requeued: 0,
        claimed: false,
        inspection: None,
        error: None,
    }
}

fn skipped_moments_diary_worker_claim_once_summary(
    reason: &'static str,
    worker_owner_id: String,
    claim_enabled: bool,
    max_expired_requeues: usize,
    moments_queue_names: RedisReliableQueueNames,
    diary_queue_names: RedisReliableQueueNames,
) -> MomentsDiaryWorkerClaimOnceSummary {
    MomentsDiaryWorkerClaimOnceSummary {
        status: "skipped".to_string(),
        reason: Some(reason.to_string()),
        worker_owner_id: worker_owner_id.clone(),
        claim_enabled,
        max_expired_requeues,
        moments: skipped_moments_diary_worker_claim_once_domain_summary(
            crate::MOMENTS_WORKER_DOMAIN,
            reason,
            moments_queue_names,
            &worker_owner_id,
            max_expired_requeues,
        ),
        diary: skipped_moments_diary_worker_claim_once_domain_summary(
            crate::DIARY_GENERATION_WORKER_DOMAIN,
            reason,
            diary_queue_names,
            &worker_owner_id,
            max_expired_requeues,
        ),
        expired_requeued: 0,
        claimed: 0,
        failed: 0,
        stop_line: MOMENTS_DIARY_WORKER_CLAIM_ONCE_STOP_LINE,
    }
}

async fn claim_moments_diary_worker_domain_once(
    config: &CandidateWriteConfig,
    domain: &'static str,
    queue_names: RedisReliableQueueNames,
    worker_owner_id: &str,
    max_expired_requeues: usize,
) -> MomentsDiaryWorkerClaimOnceDomainSummary {
    let store = match RedisReliableQueueStore::new(&config.redis_url, queue_names.clone()) {
        Ok(store) => store,
        Err(error) => {
            return MomentsDiaryWorkerClaimOnceDomainSummary {
                domain,
                status: "error".to_string(),
                reason: Some("reliable_queue_store_error".to_string()),
                queue_names,
                worker_owner_id: worker_owner_id.to_string(),
                max_expired_requeues,
                expired_requeued: 0,
                claimed: false,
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
            return MomentsDiaryWorkerClaimOnceDomainSummary {
                domain,
                status: "error".to_string(),
                reason: Some("reliable_queue_claim_cycle_error".to_string()),
                queue_names,
                worker_owner_id: worker_owner_id.to_string(),
                max_expired_requeues,
                expired_requeued: 0,
                claimed: false,
                inspection: None,
                error: Some(error.to_string()),
            };
        }
    };
    let inspection =
        match inspect_moments_diary_reliable_queue_claim_cycle_for_domain(domain, &cycle) {
            Ok(inspection) => inspection,
            Err(error) => {
                return MomentsDiaryWorkerClaimOnceDomainSummary {
                    domain,
                    status: "error".to_string(),
                    reason: Some("claim_cycle_inspection_error".to_string()),
                    queue_names,
                    worker_owner_id: worker_owner_id.to_string(),
                    max_expired_requeues,
                    expired_requeued: 0,
                    claimed: false,
                    inspection: None,
                    error: Some(format!("{error:?}")),
                };
            }
        };
    let expired_requeued = inspection.expired_requeues.len();
    let claimed = inspection.claim.is_some();
    let status = if claimed {
        "claimed"
    } else if expired_requeued > 0 {
        "requeued_expired"
    } else {
        "idle"
    };
    MomentsDiaryWorkerClaimOnceDomainSummary {
        domain,
        status: status.to_string(),
        reason: None,
        queue_names,
        worker_owner_id: worker_owner_id.to_string(),
        max_expired_requeues,
        expired_requeued,
        claimed,
        inspection: Some(inspection),
        error: None,
    }
}

fn build_moments_diary_worker_claim_once_summary(
    worker_owner_id: String,
    claim_enabled: bool,
    max_expired_requeues: usize,
    moments: MomentsDiaryWorkerClaimOnceDomainSummary,
    diary: MomentsDiaryWorkerClaimOnceDomainSummary,
) -> MomentsDiaryWorkerClaimOnceSummary {
    let expired_requeued = moments.expired_requeued + diary.expired_requeued;
    let claimed = usize::from(moments.claimed) + usize::from(diary.claimed);
    let failed = usize::from(moments.status == "error") + usize::from(diary.status == "error");
    let status = if failed > 0 {
        "partial_error"
    } else if claimed > 0 {
        "claimed"
    } else if expired_requeued > 0 {
        "requeued_expired"
    } else {
        "idle"
    };
    MomentsDiaryWorkerClaimOnceSummary {
        status: status.to_string(),
        reason: if failed > 0 {
            Some("claim_cycle_error".to_string())
        } else {
            None
        },
        worker_owner_id,
        claim_enabled,
        max_expired_requeues,
        moments,
        diary,
        expired_requeued,
        claimed,
        failed,
        stop_line: MOMENTS_DIARY_WORKER_CLAIM_ONCE_STOP_LINE,
    }
}

pub async fn run_moments_diary_worker_claim_once(
    config: &CandidateWriteConfig,
) -> Result<MomentsDiaryWorkerClaimOnceSummary, CandidateWriteError> {
    let worker_owner_id = moments_diary_worker_claim_once_owner_id()?;
    let max_expired_requeues = moments_diary_worker_max_expired_requeues()?;
    let moments_queue_names = build_moments_diary_configured_reliable_queue_names_for_domain(
        config,
        crate::MOMENTS_WORKER_DOMAIN,
    )?;
    let diary_queue_names = build_moments_diary_configured_reliable_queue_names_for_domain(
        config,
        crate::DIARY_GENERATION_WORKER_DOMAIN,
    )?;
    let claim_enabled = env_flag_explicitly_enabled(
        std::env::var("RUST_MOMENTS_DIARY_WORKER_CLAIM_ONCE_ENABLED")
            .ok()
            .as_deref(),
    );
    if let Some(reason) = moments_diary_worker_claim_once_skip_reason(
        config.runtime_mode,
        std::env::var("PYTHON_MOMENTS_WORKER_ENABLED")
            .ok()
            .as_deref(),
        std::env::var("PYTHON_DIARY_WORKER_ENABLED").ok().as_deref(),
        std::env::var("RUST_MOMENTS_DIARY_WORKER_CLAIM_ONCE_ENABLED")
            .ok()
            .as_deref(),
    ) {
        return Ok(skipped_moments_diary_worker_claim_once_summary(
            reason,
            worker_owner_id,
            claim_enabled,
            max_expired_requeues,
            moments_queue_names,
            diary_queue_names,
        ));
    }

    let moments = claim_moments_diary_worker_domain_once(
        config,
        crate::MOMENTS_WORKER_DOMAIN,
        moments_queue_names,
        &worker_owner_id,
        max_expired_requeues,
    )
    .await;
    let diary = claim_moments_diary_worker_domain_once(
        config,
        crate::DIARY_GENERATION_WORKER_DOMAIN,
        diary_queue_names,
        &worker_owner_id,
        max_expired_requeues,
    )
    .await;
    Ok(build_moments_diary_worker_claim_once_summary(
        worker_owner_id,
        claim_enabled,
        max_expired_requeues,
        moments,
        diary,
    ))
}

fn moments_diary_worker_dispose_once_skip_reason(
    runtime_mode: RuntimeMode,
    python_moments_worker_enabled: Option<&str>,
    python_diary_worker_enabled: Option<&str>,
    rust_dispose_once_enabled: Option<&str>,
) -> Option<&'static str> {
    if !matches!(runtime_mode, RuntimeMode::CandidateWrite) {
        return Some("runtime_mode_not_candidate_write");
    }
    if !env_flag_explicitly_disabled(python_moments_worker_enabled) {
        return Some("python_moments_worker_not_disabled");
    }
    if !env_flag_explicitly_disabled(python_diary_worker_enabled) {
        return Some("python_diary_worker_not_disabled");
    }
    if !env_flag_explicitly_enabled(rust_dispose_once_enabled) {
        return Some("rust_moments_diary_worker_dispose_once_not_enabled");
    }
    None
}

fn moments_diary_worker_runtime_skip_reason(
    runtime_mode: RuntimeMode,
    python_moments_worker_enabled: Option<&str>,
    python_diary_worker_enabled: Option<&str>,
    rust_worker_enabled: Option<&str>,
) -> Option<&'static str> {
    if !matches!(runtime_mode, RuntimeMode::CandidateWrite) {
        return Some("runtime_mode_not_candidate_write");
    }
    if !env_flag_explicitly_disabled(python_moments_worker_enabled) {
        return Some("python_moments_worker_not_disabled");
    }
    if !env_flag_explicitly_disabled(python_diary_worker_enabled) {
        return Some("python_diary_worker_not_disabled");
    }
    if !env_flag_explicitly_enabled(rust_worker_enabled) {
        return Some("rust_moments_diary_worker_not_enabled");
    }
    None
}

fn moments_diary_worker_dispose_once_owner_id() -> Result<String, CandidateWriteError> {
    moments_diary_worker_owner_id_from_env_value(
        std::env::var("BLACKBOX_RUST_WORKER_OWNER_ID").ok(),
        "blackbox-rust-moments-diary-worker-dispose-once",
    )
}

fn moments_diary_worker_runtime_owner_id() -> Result<String, CandidateWriteError> {
    moments_diary_worker_owner_id_from_env_value(
        std::env::var("BLACKBOX_RUST_WORKER_OWNER_ID").ok(),
        "blackbox-rust-moments-diary-worker",
    )
}

pub fn build_moments_diary_worker_runtime_plan_from_env()
-> Result<MomentsDiaryWorkerRuntimePlan, CandidateWriteError> {
    Ok(MomentsDiaryWorkerRuntimePlan {
        enabled: env_flag_explicitly_enabled(
            std::env::var("RUST_MOMENTS_DIARY_WORKER_ENABLED")
                .ok()
                .as_deref(),
        ),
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

fn skipped_moments_diary_worker_dispose_once_domain_summary(
    domain: &'static str,
    reason: &'static str,
    queue_names: RedisReliableQueueNames,
    worker_owner_id: &str,
    max_expired_requeues: usize,
) -> MomentsDiaryWorkerDisposeOnceDomainSummary {
    MomentsDiaryWorkerDisposeOnceDomainSummary {
        domain,
        status: "skipped".to_string(),
        reason: Some(reason.to_string()),
        queue_names,
        worker_owner_id: worker_owner_id.to_string(),
        max_expired_requeues,
        expired_requeued: 0,
        claimed: false,
        disposed: false,
        disposition: None,
        inspection: None,
        error: None,
    }
}

fn skipped_moments_diary_worker_dispose_once_summary(
    reason: &'static str,
    worker_owner_id: String,
    dispose_enabled: bool,
    max_expired_requeues: usize,
    moments_queue_names: RedisReliableQueueNames,
    diary_queue_names: RedisReliableQueueNames,
) -> MomentsDiaryWorkerDisposeOnceSummary {
    MomentsDiaryWorkerDisposeOnceSummary {
        status: "skipped".to_string(),
        reason: Some(reason.to_string()),
        worker_owner_id: worker_owner_id.clone(),
        dispose_enabled,
        max_expired_requeues,
        moments: skipped_moments_diary_worker_dispose_once_domain_summary(
            crate::MOMENTS_WORKER_DOMAIN,
            reason,
            moments_queue_names,
            &worker_owner_id,
            max_expired_requeues,
        ),
        diary: skipped_moments_diary_worker_dispose_once_domain_summary(
            crate::DIARY_GENERATION_WORKER_DOMAIN,
            reason,
            diary_queue_names,
            &worker_owner_id,
            max_expired_requeues,
        ),
        expired_requeued: 0,
        claimed: 0,
        disposed: 0,
        retried: 0,
        dead_lettered: 0,
        failed: 0,
        stop_line: MOMENTS_DIARY_WORKER_DISPOSE_ONCE_STOP_LINE,
    }
}

fn moments_diary_worker_failure_disposition_label(
    failure: &RedisReliableQueueFailurePlan,
) -> &'static str {
    match failure {
        RedisReliableQueueFailurePlan::Retry(_) => "retry",
        RedisReliableQueueFailurePlan::DeadLetter(_) => "dead_letter",
    }
}

async fn dispose_moments_diary_worker_domain_once(
    config: &CandidateWriteConfig,
    domain: &'static str,
    queue_names: RedisReliableQueueNames,
    worker_owner_id: &str,
    max_expired_requeues: usize,
) -> MomentsDiaryWorkerDisposeOnceDomainSummary {
    let store = match RedisReliableQueueStore::new(&config.redis_url, queue_names.clone()) {
        Ok(store) => store,
        Err(error) => {
            return MomentsDiaryWorkerDisposeOnceDomainSummary {
                domain,
                status: "error".to_string(),
                reason: Some("reliable_queue_store_error".to_string()),
                queue_names,
                worker_owner_id: worker_owner_id.to_string(),
                max_expired_requeues,
                expired_requeued: 0,
                claimed: false,
                disposed: false,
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
            return MomentsDiaryWorkerDisposeOnceDomainSummary {
                domain,
                status: "error".to_string(),
                reason: Some("reliable_queue_claim_cycle_error".to_string()),
                queue_names,
                worker_owner_id: worker_owner_id.to_string(),
                max_expired_requeues,
                expired_requeued: 0,
                claimed: false,
                disposed: false,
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
                return MomentsDiaryWorkerDisposeOnceDomainSummary {
                    domain,
                    status: "error".to_string(),
                    reason: Some("claim_cycle_inspection_error".to_string()),
                    queue_names,
                    worker_owner_id: worker_owner_id.to_string(),
                    max_expired_requeues,
                    expired_requeued: 0,
                    claimed: false,
                    disposed: false,
                    disposition: None,
                    inspection: None,
                    error: Some(format!("{error:?}")),
                };
            }
        };
    let expired_requeued = inspection.expired_requeues.len();
    let Some(claim) = cycle.claim else {
        let status = if expired_requeued > 0 {
            "requeued_expired"
        } else {
            "idle"
        };
        return MomentsDiaryWorkerDisposeOnceDomainSummary {
            domain,
            status: status.to_string(),
            reason: None,
            queue_names,
            worker_owner_id: worker_owner_id.to_string(),
            max_expired_requeues,
            expired_requeued,
            claimed: false,
            disposed: false,
            disposition: None,
            inspection: Some(inspection),
            error: None,
        };
    };
    let message_id = claim.lease.message.id;
    let task_name = claim.lease.message.task_name.clone();
    let idempotency_key = claim.lease.message.idempotency_key.clone();
    let attempts = claim.lease.message.attempts;
    let max_attempts = claim.lease.message.max_attempts;
    let processing_key = claim.lease.processing_key.clone();
    let failure = match store
        .record_failure(
            claim.lease,
            MOMENTS_DIARY_WORKER_DISPOSE_ONCE_FAILURE,
            Utc::now().timestamp_millis(),
            MOMENTS_DIARY_WORKER_RETRY_DELAY_MS,
        )
        .await
    {
        Ok(failure) => failure,
        Err(error) => {
            return MomentsDiaryWorkerDisposeOnceDomainSummary {
                domain,
                status: "error".to_string(),
                reason: Some("reliable_queue_failure_record_error".to_string()),
                queue_names,
                worker_owner_id: worker_owner_id.to_string(),
                max_expired_requeues,
                expired_requeued,
                claimed: true,
                disposed: false,
                disposition: None,
                inspection: Some(inspection),
                error: Some(error.to_string()),
            };
        }
    };
    let disposition_label = moments_diary_worker_failure_disposition_label(&failure);
    let disposition = MomentsDiaryWorkerDisposeOnceDisposition {
        domain,
        task_name,
        idempotency_key,
        message_id,
        attempts,
        max_attempts,
        processing_key,
        processing_queue_name: queue_names.processing_queue_name.clone(),
        processing_deadline_set_name: queue_names.processing_deadline_set_name.clone(),
        ready_queue_name: queue_names.ready_queue_name.clone(),
        dead_letter_queue_name: queue_names.dead_letter_queue_name.clone(),
        failure_error: MOMENTS_DIARY_WORKER_DISPOSE_ONCE_FAILURE,
        disposition: disposition_label,
        failure,
        stop_line: MOMENTS_DIARY_WORKER_DISPOSE_ONCE_STOP_LINE,
    };
    MomentsDiaryWorkerDisposeOnceDomainSummary {
        domain,
        status: disposition_label.to_string(),
        reason: Some("execution_unavailable_failure_recorded".to_string()),
        queue_names,
        worker_owner_id: worker_owner_id.to_string(),
        max_expired_requeues,
        expired_requeued,
        claimed: true,
        disposed: true,
        disposition: Some(disposition),
        inspection: Some(inspection),
        error: None,
    }
}

fn build_moments_diary_worker_dispose_once_summary(
    worker_owner_id: String,
    dispose_enabled: bool,
    max_expired_requeues: usize,
    moments: MomentsDiaryWorkerDisposeOnceDomainSummary,
    diary: MomentsDiaryWorkerDisposeOnceDomainSummary,
) -> MomentsDiaryWorkerDisposeOnceSummary {
    let expired_requeued = moments.expired_requeued + diary.expired_requeued;
    let claimed = usize::from(moments.claimed) + usize::from(diary.claimed);
    let disposed = usize::from(moments.disposed) + usize::from(diary.disposed);
    let retried = usize::from(
        moments
            .disposition
            .as_ref()
            .is_some_and(|disposition| disposition.disposition == "retry"),
    ) + usize::from(
        diary
            .disposition
            .as_ref()
            .is_some_and(|disposition| disposition.disposition == "retry"),
    );
    let dead_lettered = usize::from(
        moments
            .disposition
            .as_ref()
            .is_some_and(|disposition| disposition.disposition == "dead_letter"),
    ) + usize::from(
        diary
            .disposition
            .as_ref()
            .is_some_and(|disposition| disposition.disposition == "dead_letter"),
    );
    let failed = usize::from(moments.status == "error") + usize::from(diary.status == "error");
    let status = if failed > 0 {
        "partial_error"
    } else if dead_lettered > 0 {
        "dead_lettered"
    } else if retried > 0 {
        "retried"
    } else if expired_requeued > 0 {
        "requeued_expired"
    } else {
        "idle"
    };
    MomentsDiaryWorkerDisposeOnceSummary {
        status: status.to_string(),
        reason: if failed > 0 {
            Some("dispose_cycle_error".to_string())
        } else if disposed > 0 {
            Some("execution_unavailable_failure_recorded".to_string())
        } else {
            None
        },
        worker_owner_id,
        dispose_enabled,
        max_expired_requeues,
        moments,
        diary,
        expired_requeued,
        claimed,
        disposed,
        retried,
        dead_lettered,
        failed,
        stop_line: MOMENTS_DIARY_WORKER_DISPOSE_ONCE_STOP_LINE,
    }
}

pub async fn run_moments_diary_worker_dispose_once(
    config: &CandidateWriteConfig,
) -> Result<MomentsDiaryWorkerDisposeOnceSummary, CandidateWriteError> {
    let worker_owner_id = moments_diary_worker_dispose_once_owner_id()?;
    let max_expired_requeues = moments_diary_worker_max_expired_requeues()?;
    let moments_queue_names = build_moments_diary_configured_reliable_queue_names_for_domain(
        config,
        crate::MOMENTS_WORKER_DOMAIN,
    )?;
    let diary_queue_names = build_moments_diary_configured_reliable_queue_names_for_domain(
        config,
        crate::DIARY_GENERATION_WORKER_DOMAIN,
    )?;
    let dispose_enabled = env_flag_explicitly_enabled(
        std::env::var("RUST_MOMENTS_DIARY_WORKER_DISPOSE_ONCE_ENABLED")
            .ok()
            .as_deref(),
    );
    if let Some(reason) = moments_diary_worker_dispose_once_skip_reason(
        config.runtime_mode,
        std::env::var("PYTHON_MOMENTS_WORKER_ENABLED")
            .ok()
            .as_deref(),
        std::env::var("PYTHON_DIARY_WORKER_ENABLED").ok().as_deref(),
        std::env::var("RUST_MOMENTS_DIARY_WORKER_DISPOSE_ONCE_ENABLED")
            .ok()
            .as_deref(),
    ) {
        return Ok(skipped_moments_diary_worker_dispose_once_summary(
            reason,
            worker_owner_id,
            dispose_enabled,
            max_expired_requeues,
            moments_queue_names,
            diary_queue_names,
        ));
    }

    let moments = dispose_moments_diary_worker_domain_once(
        config,
        crate::MOMENTS_WORKER_DOMAIN,
        moments_queue_names,
        &worker_owner_id,
        max_expired_requeues,
    )
    .await;
    let diary = dispose_moments_diary_worker_domain_once(
        config,
        crate::DIARY_GENERATION_WORKER_DOMAIN,
        diary_queue_names,
        &worker_owner_id,
        max_expired_requeues,
    )
    .await;
    Ok(build_moments_diary_worker_dispose_once_summary(
        worker_owner_id,
        dispose_enabled,
        max_expired_requeues,
        moments,
        diary,
    ))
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

fn candidate_write_error_from_api_error(
    context: &'static str,
    error: ApiError,
) -> CandidateWriteError {
    let detail = format!(
        "{context}: http_status={} detail={}",
        error.status, error.detail
    );
    match error.status.as_u16() {
        404 => CandidateWriteError::NotFound(detail),
        409 => CandidateWriteError::Conflict(detail),
        _ => CandidateWriteError::InvalidInput(detail),
    }
}

fn moments_diary_worker_closeout_execution_request(
    envelope: &MomentsDiaryWorkerTaskEnvelope,
) -> Result<MomentsDiaryWorkerCloseoutExecutionRequest, CandidateWriteError> {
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
                CandidateWriteError::InvalidInput(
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
    config: &CandidateWriteConfig,
    envelope: &MomentsDiaryWorkerTaskEnvelope,
) -> Result<MomentsDiaryWorkerCloseoutExecutionResult, CandidateWriteError> {
    let request = moments_diary_worker_closeout_execution_request(envelope)?;
    let state = crate::app::build_app_state_from_config(config)?;
    let pool = state
        .db_pool
        .as_ref()
        .ok_or(CandidateWriteError::MissingConfig("DATABASE_URL"))?;
    match request {
        MomentsDiaryWorkerCloseoutExecutionRequest::MomentPublish {
            user_id,
            character_id,
            trigger_type,
        } => {
            let user = load_user_by_id(pool, user_id)
                .await
                .map_err(CandidateWriteError::Database)?
                .ok_or_else(|| CandidateWriteError::NotFound("User not found".to_string()))?;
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
                candidate_write_error_from_api_error("moment publish closeout", error)
            })?;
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
                .map_err(CandidateWriteError::Database)?
                .ok_or_else(|| CandidateWriteError::NotFound("User not found".to_string()))?;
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
                candidate_write_error_from_api_error("moment AI reply closeout", error)
            })?;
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
                .map_err(CandidateWriteError::Database)?
                .ok_or_else(|| CandidateWriteError::NotFound("User not found".to_string()))?;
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
                candidate_write_error_from_api_error("diary generation closeout", error)
            })?;
            Ok(MomentsDiaryWorkerCloseoutExecutionResult::DiaryGenerate {
                diary_entry_id: response.id,
                user_id: response.user_id,
                character_id: response.character_id,
                target_date: response.entry_date.to_string(),
            })
        }
    }
}

fn skipped_moments_diary_worker_runtime_summary(
    reason: &'static str,
    worker_owner_id: String,
    plan: MomentsDiaryWorkerRuntimePlan,
    _moments_queue_names: RedisReliableQueueNames,
    _diary_queue_names: RedisReliableQueueNames,
) -> MomentsDiaryWorkerRuntimeSummary {
    MomentsDiaryWorkerRuntimeSummary {
        status: "skipped".to_string(),
        reason: Some(reason.to_string()),
        worker_owner_id: worker_owner_id.clone(),
        worker_enabled: plan.enabled,
        interval_ms: plan.interval_ms,
        max_iterations: plan.max_iterations,
        max_expired_requeues: plan.max_expired_requeues,
        iterations_completed: 0,
        expired_requeued: 0,
        claimed: 0,
        classified: 0,
        disposed: 0,
        acked: 0,
        retried: 0,
        dead_lettered: 0,
        failed: 0,
        iteration_summaries: vec![],
        stop_line: MOMENTS_DIARY_WORKER_RUNTIME_STOP_LINE,
    }
}

async fn run_moments_diary_worker_runtime_domain_once(
    config: &CandidateWriteConfig,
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
    config: &CandidateWriteConfig,
    iteration: usize,
    worker_owner_id: &str,
    max_expired_requeues: usize,
) -> Result<MomentsDiaryWorkerRuntimeIterationSummary, CandidateWriteError> {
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
    config: &CandidateWriteConfig,
) -> Result<MomentsDiaryWorkerRuntimeSummary, CandidateWriteError> {
    let worker_owner_id = moments_diary_worker_runtime_owner_id()?;
    let plan = build_moments_diary_worker_runtime_plan_from_env()?;
    let moments_queue_names = build_moments_diary_configured_reliable_queue_names_for_domain(
        config,
        crate::MOMENTS_WORKER_DOMAIN,
    )?;
    let diary_queue_names = build_moments_diary_configured_reliable_queue_names_for_domain(
        config,
        crate::DIARY_GENERATION_WORKER_DOMAIN,
    )?;
    if let Some(reason) = moments_diary_worker_runtime_skip_reason(
        config.runtime_mode,
        std::env::var("PYTHON_MOMENTS_WORKER_ENABLED")
            .ok()
            .as_deref(),
        std::env::var("PYTHON_DIARY_WORKER_ENABLED").ok().as_deref(),
        std::env::var("RUST_MOMENTS_DIARY_WORKER_ENABLED")
            .ok()
            .as_deref(),
    ) {
        return Ok(skipped_moments_diary_worker_runtime_summary(
            reason,
            worker_owner_id,
            plan,
            moments_queue_names,
            diary_queue_names,
        ));
    }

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

pub async fn run_backup_worker(config: &CandidateWriteConfig) -> Result<(), CandidateWriteError> {
    let service = build_live_candidate_write_service(config)?;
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

pub async fn run_restore_worker(config: &CandidateWriteConfig) -> Result<(), CandidateWriteError> {
    let service = build_live_candidate_write_service(config)?;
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
    config: &CandidateWriteConfig,
) -> Result<(), CandidateWriteError> {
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

pub async fn run_export_worker(config: &CandidateWriteConfig) -> Result<(), CandidateWriteError> {
    let service = build_live_candidate_write_service(config)?;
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
    use super::*;
    use crate::cleanup_plan::CleanupCandidateFile;
    use crate::config::DEFAULT_BACKUP_QUEUE_NAME;
    use crate::error_log_cleanup_plan::{
        ERROR_LOG_CLEANUP_DEAD_LETTER_QUEUE_NAME, ERROR_LOG_CLEANUP_QUEUE_NAME,
    };
    use blackbox_runtime_kernel::TokenUsageLedgerWrite;
    use std::sync::{Arc, LazyLock, Mutex};

    static ENV_LOCK: LazyLock<Mutex<()>> = LazyLock::new(|| Mutex::new(()));

    struct EnvGuard {
        saved: Vec<(&'static str, Option<String>)>,
    }

    impl Drop for EnvGuard {
        fn drop(&mut self) {
            for (key, value) in self.saved.iter().rev() {
                if let Some(value) = value {
                    // Test-only process env restore, serialized by ENV_LOCK.
                    unsafe { std::env::set_var(key, value) };
                } else {
                    // Test-only process env restore, serialized by ENV_LOCK.
                    unsafe { std::env::remove_var(key) };
                }
            }
        }
    }

    #[test]
    fn candidate_parent_state_requires_active_user_message() {
        assert!(validate_candidate_parent_state(Some(("user".to_string(), false, true))).is_ok());

        for parent in [
            None,
            Some(("assistant".to_string(), false, true)),
            Some(("user".to_string(), true, true)),
        ] {
            assert!(matches!(
                validate_candidate_parent_state(parent),
                Err(CandidateWriteError::NotFound(_))
            ));
        }

        assert!(matches!(
            validate_candidate_parent_state(Some(("user".to_string(), false, false))),
            Err(CandidateWriteError::Conflict(detail))
                if detail == "Parent message is no longer active"
        ));
    }

    #[test]
    fn candidate_parent_lock_reads_state_without_hiding_conflicts() {
        assert!(CANDIDATE_PARENT_LOCK_QUERY.contains("WITH RECURSIVE active_path"));
        assert!(CANDIDATE_PARENT_LOCK_QUERY.contains("FROM chat_messages AS message"));
        assert!(CANDIDATE_PARENT_LOCK_QUERY.contains("EXISTS(SELECT 1 FROM active_path"));
        assert!(CANDIDATE_PARENT_LOCK_QUERY.contains("FOR UPDATE"));
        assert!(!CANDIDATE_PARENT_LOCK_QUERY.contains("is_active = TRUE"));
    }

    fn with_test_env(vars: &[(&'static str, &'static str)]) -> EnvGuard {
        let saved = vars
            .iter()
            .map(|(key, _)| (*key, std::env::var(key).ok()))
            .collect::<Vec<_>>();
        for (key, value) in vars {
            // Test-only process env mutation, serialized by ENV_LOCK.
            unsafe { std::env::set_var(key, value) };
        }
        EnvGuard { saved }
    }

    #[test]
    fn candidate_write_config_reuses_api_shell_config_parity() {
        let api_config =
            crate::config::ApiShellConfig::from_config_parts(crate::config::ApiShellConfigParts {
                runtime_mode: Some("candidate_write"),
                internal_service_token: Some("test-only-internal-service-token-1234567890"),
                database_url: Some("postgresql+asyncpg://user:pass@postgres:5432/app"),
                redis_url: Some("redis://redis:6379/4"),
                storage_path: Some("/app/backend/storage"),
                secret_key: Some("secret"),
                jwt_access_ttl_minutes: Some("45"),
                jwt_refresh_ttl_days: Some("10"),
                bcrypt_cost: Some("14"),
                encryption_key: Some("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="),
                storage_cleanup_owner_enabled: Some("true"),
                openai_compat_litellm_enabled: Some("true"),
                ..crate::config::ApiShellConfigParts::default()
            })
            .expect("api shell config should load");

        let config = CandidateWriteConfig::from_api_shell_config_with_role(&api_config, None)
            .expect("candidate write config should bridge api shell config");

        assert_eq!(
            config.database_url,
            "postgres://user:pass@postgres:5432/app"
        );
        assert_eq!(config.redis_url, "redis://redis:6379/4");
        assert_eq!(config.storage_path, "/app/backend/storage");
        assert_eq!(
            config.encryption_key_b64,
            "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
        );
        assert_eq!(config.auth_secret_key, "secret");
        assert_eq!(config.auth_access_ttl_minutes, 45);
        assert_eq!(config.auth_refresh_ttl_days, 10);
        assert_eq!(config.bcrypt_cost, 14);
        assert!(config.openai_compat_litellm_enabled);
        assert!(config.storage_cleanup_owner_enabled);
        assert!(config.provider_validation_public_https_only);
        assert_eq!(config.moments_queue_name, crate::MOMENTS_WORKER_QUEUE_NAME);
        assert_eq!(
            config.moments_dead_letter_queue_name,
            crate::MOMENTS_WORKER_DEAD_LETTER_QUEUE_NAME
        );
        assert_eq!(config.diary_queue_name, crate::DIARY_WORKER_QUEUE_NAME);
        assert_eq!(
            config.diary_dead_letter_queue_name,
            crate::DIARY_WORKER_DEAD_LETTER_QUEUE_NAME
        );
        assert_eq!(
            config.error_log_cleanup_queue_name,
            ERROR_LOG_CLEANUP_QUEUE_NAME
        );
        assert_eq!(
            config.error_log_cleanup_dead_letter_queue_name,
            ERROR_LOG_CLEANUP_DEAD_LETTER_QUEUE_NAME
        );
    }

    #[test]
    fn candidate_write_config_uses_api_shell_runtime_queue_names() {
        let api_config =
            crate::config::ApiShellConfig::from_config_parts(crate::config::ApiShellConfigParts {
                runtime_mode: Some("candidate_write"),
                internal_service_token: Some("test-only-internal-service-token-1234567890"),
                database_url: Some("postgresql+asyncpg://user:pass@postgres:5432/app"),
                redis_url: Some("redis://redis:6379/4"),
                storage_path: Some("/app/backend/storage"),
                secret_key: Some("secret"),
                encryption_key: Some("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="),
                task_queue_name: Some("taskiq-custom"),
                export_queue_name: Some("export-custom"),
                backup_queue_name: Some("backup-custom"),
                restore_queue_name: Some("restore-custom"),
                moments_queue_name: Some("moments-custom"),
                moments_dead_letter_queue_name: Some("moments-dl-custom"),
                diary_queue_name: Some("diary-custom"),
                diary_dead_letter_queue_name: Some("diary-dl-custom"),
                error_log_cleanup_queue_name: Some("cleanup-custom"),
                error_log_cleanup_dead_letter_queue_name: Some("cleanup-dl-custom"),
                ..crate::config::ApiShellConfigParts::default()
            })
            .expect("api shell config should load");

        let config = CandidateWriteConfig::from_api_shell_config_with_role(&api_config, None)
            .expect("candidate write config should bridge api shell config");

        assert_eq!(config.task_queue_name, "taskiq-custom");
        assert_eq!(config.export_queue_name, "export-custom");
        assert_eq!(config.backup_queue_name, "backup-custom");
        assert_eq!(config.restore_queue_name, "restore-custom");
        assert_eq!(config.moments_queue_name, "moments-custom");
        assert_eq!(config.moments_dead_letter_queue_name, "moments-dl-custom");
        assert_eq!(config.diary_queue_name, "diary-custom");
        assert_eq!(config.diary_dead_letter_queue_name, "diary-dl-custom");
        assert_eq!(config.error_log_cleanup_queue_name, "cleanup-custom");
        assert_eq!(
            config.error_log_cleanup_dead_letter_queue_name,
            "cleanup-dl-custom"
        );
    }

    #[test]
    fn candidate_write_config_includes_error_log_cleanup_queue_for_maintenance_worker_role() {
        let api_config =
            crate::config::ApiShellConfig::from_config_parts(crate::config::ApiShellConfigParts {
                runtime_mode: Some("shadow"),
                database_url: Some("postgres://user:pass@postgres:5432/app"),
                redis_url: Some("redis://redis:6379/4"),
                storage_path: Some("/app/backend/storage"),
                secret_key: Some("secret"),
                encryption_key: Some("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="),
                ..crate::config::ApiShellConfigParts::default()
            })
            .expect("api shell config should load");

        let config = CandidateWriteConfig::from_api_shell_config_with_role(
            &api_config,
            Some("maintenance-worker".to_string()),
        )
        .expect("maintenance worker should require runtime assets");

        assert_eq!(config.redis_url, "redis://redis:6379/4");
        assert_eq!(
            config.error_log_cleanup_queue_name,
            ERROR_LOG_CLEANUP_QUEUE_NAME
        );
    }

    #[test]
    fn candidate_write_config_includes_error_log_cleanup_queue_for_claim_once_role() {
        let api_config =
            crate::config::ApiShellConfig::from_config_parts(crate::config::ApiShellConfigParts {
                runtime_mode: Some("shadow"),
                database_url: Some("postgres://user:pass@postgres:5432/app"),
                redis_url: Some("redis://redis:6379/4"),
                storage_path: Some("/app/backend/storage"),
                secret_key: Some("secret"),
                encryption_key: Some("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="),
                ..crate::config::ApiShellConfigParts::default()
            })
            .expect("api shell config should load");

        let config = CandidateWriteConfig::from_api_shell_config_with_role(
            &api_config,
            Some("maintenance-error-log-cleanup-worker-claim-once".to_string()),
        )
        .expect("maintenance worker claim-once should require runtime assets");

        assert_eq!(config.redis_url, "redis://redis:6379/4");
        assert_eq!(
            config.error_log_cleanup_queue_name,
            ERROR_LOG_CLEANUP_QUEUE_NAME
        );
        assert_eq!(
            config.error_log_cleanup_dead_letter_queue_name,
            ERROR_LOG_CLEANUP_DEAD_LETTER_QUEUE_NAME
        );
    }

    #[test]
    fn maintenance_error_log_cleanup_worker_claim_once_gate_requires_explicit_handoff_inputs() {
        assert_eq!(
            maintenance_error_log_cleanup_worker_claim_once_skip_reason(
                RuntimeMode::Shadow,
                Some("false"),
                Some("true"),
            ),
            Some("runtime_mode_not_candidate_write")
        );
        assert_eq!(
            maintenance_error_log_cleanup_worker_claim_once_skip_reason(
                RuntimeMode::CandidateWrite,
                Some("true"),
                Some("true"),
            ),
            Some("python_error_log_cleanup_worker_not_disabled")
        );
        assert_eq!(
            maintenance_error_log_cleanup_worker_claim_once_skip_reason(
                RuntimeMode::CandidateWrite,
                Some("false"),
                Some("false"),
            ),
            Some("rust_error_log_cleanup_worker_claim_once_not_enabled")
        );
        assert_eq!(
            maintenance_error_log_cleanup_worker_claim_once_skip_reason(
                RuntimeMode::CandidateWrite,
                Some("false"),
                Some("true"),
            ),
            None
        );
    }

    #[test]
    fn maintenance_error_log_cleanup_worker_owner_id_falls_back_for_missing_or_blank_values() {
        assert_eq!(
            maintenance_error_log_cleanup_owner_id_from_env_value(
                None,
                "blackbox-rust-maintenance-error-log-cleanup-worker-claim-once",
            )
            .expect("missing owner id should fall back"),
            "blackbox-rust-maintenance-error-log-cleanup-worker-claim-once"
        );
        assert_eq!(
            maintenance_error_log_cleanup_owner_id_from_env_value(
                Some("   ".to_string()),
                "blackbox-rust-maintenance-error-log-cleanup-worker-dispose-once",
            )
            .expect("blank owner id should fall back"),
            "blackbox-rust-maintenance-error-log-cleanup-worker-dispose-once"
        );
    }

    #[test]
    fn maintenance_error_log_cleanup_worker_owner_id_rejects_noncanonical_processing_keys() {
        assert_eq!(
            maintenance_error_log_cleanup_owner_id_from_env_value(
                Some("worker-a".to_string()),
                "blackbox-rust-maintenance-error-log-cleanup-worker-claim-once",
            )
            .expect("canonical owner id should pass"),
            "worker-a"
        );

        let error = maintenance_error_log_cleanup_owner_id_from_env_value(
            Some(" worker-a ".to_string()),
            "blackbox-rust-maintenance-error-log-cleanup-worker-claim-once",
        )
        .expect_err("owner id with surrounding whitespace should be rejected");
        match error {
            CandidateWriteError::InvalidInput(message) => {
                assert!(message.contains("BLACKBOX_RUST_WORKER_OWNER_ID"));
                assert!(message.contains("maintenance error-log cleanup"));
                assert!(message.contains("processing key"));
                assert!(message.contains("surrounding whitespace"));
            }
            other => panic!("unexpected error: {other:?}"),
        }
    }

    #[test]
    fn worker_max_expired_requeues_falls_back_for_missing_or_blank_values() {
        assert_eq!(
            worker_max_expired_requeues_from_env_value(
                None,
                1,
                "RUST_ERROR_LOG_CLEANUP_WORKER_MAX_EXPIRED_REQUEUES",
                "maintenance error-log cleanup worker",
            )
            .expect("missing max expired requeues should fall back"),
            1
        );
        assert_eq!(
            worker_max_expired_requeues_from_env_value(
                Some("   ".to_string()),
                2,
                "RUST_MOMENTS_DIARY_WORKER_MAX_EXPIRED_REQUEUES",
                "moments/diary worker",
            )
            .expect("blank max expired requeues should fall back"),
            2
        );
    }

    #[test]
    fn worker_max_expired_requeues_rejects_noncanonical_or_nonnumeric_values() {
        assert_eq!(
            worker_max_expired_requeues_from_env_value(
                Some("0".to_string()),
                1,
                "RUST_ERROR_LOG_CLEANUP_WORKER_MAX_EXPIRED_REQUEUES",
                "maintenance error-log cleanup worker",
            )
            .expect("zero max expired requeues should pass"),
            0
        );
        assert_eq!(
            worker_max_expired_requeues_from_env_value(
                Some("3".to_string()),
                1,
                "RUST_MOMENTS_DIARY_WORKER_MAX_EXPIRED_REQUEUES",
                "moments/diary worker",
            )
            .expect("canonical max expired requeues should pass"),
            3
        );

        for raw in [" 3 ", "-1", "not-a-number"] {
            let error = worker_max_expired_requeues_from_env_value(
                Some(raw.to_string()),
                1,
                "RUST_MOMENTS_DIARY_WORKER_MAX_EXPIRED_REQUEUES",
                "moments/diary worker",
            )
            .expect_err("invalid max expired requeues should be rejected");
            match error {
                CandidateWriteError::InvalidInput(message) => {
                    assert!(message.contains("RUST_MOMENTS_DIARY_WORKER_MAX_EXPIRED_REQUEUES"));
                    assert!(message.contains("moments/diary worker"));
                    assert!(message.contains("max expired requeues"));
                }
                other => panic!("unexpected error: {other:?}"),
            }
        }
    }

    #[test]
    fn maintenance_error_log_cleanup_worker_claim_once_skipped_summary_keeps_nonclaims() {
        let queue_names = error_log_cleanup_worker_queue_names(
            ERROR_LOG_CLEANUP_QUEUE_NAME,
            ERROR_LOG_CLEANUP_DEAD_LETTER_QUEUE_NAME,
        );

        let summary = skipped_maintenance_error_log_cleanup_worker_claim_once_summary(
            "python_error_log_cleanup_worker_not_disabled",
            queue_names,
            "test-maintenance-worker".to_string(),
            true,
            2,
        );

        assert_eq!(summary.status, "skipped");
        assert_eq!(
            summary.reason.as_deref(),
            Some("python_error_log_cleanup_worker_not_disabled")
        );
        assert_eq!(
            summary.queue_names.ready_queue_name,
            ERROR_LOG_CLEANUP_QUEUE_NAME
        );
        assert_eq!(
            summary.queue_names.processing_queue_name,
            "rust-maintenance-error-log-cleanup-processing"
        );
        assert_eq!(
            summary.queue_names.processing_deadline_set_name,
            "rust-maintenance-error-log-cleanup-processing-deadline"
        );
        assert_eq!(
            summary.queue_names.dead_letter_queue_name,
            ERROR_LOG_CLEANUP_DEAD_LETTER_QUEUE_NAME
        );
        assert_eq!(summary.worker_owner_id, "test-maintenance-worker");
        assert!(summary.claim_enabled);
        assert_eq!(summary.max_expired_requeues, 2);
        assert!(!summary.claimed);
        assert!(!summary.invalid_claimed);
        assert!(summary.task.is_none());
        assert!(summary.invalid.is_none());
        assert!(summary.error.is_none());
        assert!(summary.stop_line.contains("without executing SQL deletes"));
        assert!(summary.stop_line.contains("Python worker shutdown proof"));
        assert!(summary.stop_line.contains("Python retirement"));
    }

    #[test]
    fn maintenance_error_log_cleanup_worker_claim_once_claimed_task_is_inspection_only() {
        let queue_names = error_log_cleanup_worker_queue_names(
            ERROR_LOG_CLEANUP_QUEUE_NAME,
            ERROR_LOG_CLEANUP_DEAD_LETTER_QUEUE_NAME,
        );
        let envelope = build_error_log_cleanup_task_envelope(45, 1_700_000_000)
            .expect("error-log cleanup envelope should build");
        let serialized_processing_payload =
            serde_json::to_string(&envelope).expect("envelope should serialize");
        let lease = ErrorLogCleanupWorkerLease {
            envelope: envelope.clone(),
            serialized_processing_payload,
        };

        let task = maintenance_error_log_cleanup_worker_claimed_task(&lease, &queue_names);

        assert_eq!(task.task_id, envelope.task_id);
        assert_eq!(task.task_name, crate::ERROR_LOG_CLEANUP_EXECUTE_TASK_NAME);
        assert_eq!(
            task.idempotency_key,
            "maintenance_error_log_cleanup:45:1700000000"
        );
        assert_eq!(task.retention_days, 45);
        assert_eq!(task.requested_at_epoch_seconds, 1_700_000_000);
        assert_eq!(task.attempts, 0);
        assert_eq!(task.max_attempts, crate::ERROR_LOG_CLEANUP_MAX_ATTEMPTS);
        assert_eq!(task.ready_queue_name, ERROR_LOG_CLEANUP_QUEUE_NAME);
        assert_eq!(
            task.processing_queue_name,
            "rust-maintenance-error-log-cleanup-processing"
        );
        assert_eq!(
            task.processing_deadline_set_name,
            "rust-maintenance-error-log-cleanup-processing-deadline"
        );
        assert_eq!(
            task.dead_letter_queue_name,
            ERROR_LOG_CLEANUP_DEAD_LETTER_QUEUE_NAME
        );
        assert!(task.stop_line.contains("ack/retry/dead-letter mutation"));
        assert!(task.stop_line.contains("broad /api cutover"));
    }

    #[test]
    fn maintenance_error_log_cleanup_worker_claim_once_invalid_claim_reports_task_name() {
        let queue_names = error_log_cleanup_worker_queue_names(
            ERROR_LOG_CLEANUP_QUEUE_NAME,
            ERROR_LOG_CLEANUP_DEAD_LETTER_QUEUE_NAME,
        );
        let lease = InvalidErrorLogCleanupWorkerLease {
            serialized_processing_payload: json!({
                "task_name": "rust.maintenance.cleanup.unexpected",
            })
            .to_string(),
            error: "unexpected task name".to_string(),
        };

        let invalid = maintenance_error_log_cleanup_worker_invalid_claim(&lease, &queue_names);

        assert_eq!(invalid.error, "unexpected task name");
        assert_eq!(
            invalid.task_name.as_deref(),
            Some("rust.maintenance.cleanup.unexpected")
        );
        assert_eq!(invalid.ready_queue_name, ERROR_LOG_CLEANUP_QUEUE_NAME);
        assert_eq!(
            invalid.dead_letter_queue_name,
            ERROR_LOG_CLEANUP_DEAD_LETTER_QUEUE_NAME
        );
    }

    #[test]
    fn candidate_write_config_includes_error_log_cleanup_queue_for_dispose_once_role() {
        let api_config =
            crate::config::ApiShellConfig::from_config_parts(crate::config::ApiShellConfigParts {
                runtime_mode: Some("shadow"),
                database_url: Some("postgres://user:pass@postgres:5432/app"),
                redis_url: Some("redis://redis:6379/4"),
                storage_path: Some("/app/backend/storage"),
                secret_key: Some("secret"),
                encryption_key: Some("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="),
                ..crate::config::ApiShellConfigParts::default()
            })
            .expect("api shell config should load");

        let config = CandidateWriteConfig::from_api_shell_config_with_role(
            &api_config,
            Some("maintenance-error-log-cleanup-worker-dispose-once".to_string()),
        )
        .expect("maintenance worker dispose-once should require runtime assets");

        assert_eq!(config.redis_url, "redis://redis:6379/4");
        assert_eq!(
            config.error_log_cleanup_queue_name,
            ERROR_LOG_CLEANUP_QUEUE_NAME
        );
        assert_eq!(
            config.error_log_cleanup_dead_letter_queue_name,
            ERROR_LOG_CLEANUP_DEAD_LETTER_QUEUE_NAME
        );
    }

    #[test]
    fn maintenance_error_log_cleanup_worker_dispose_once_gate_requires_explicit_handoff_inputs() {
        assert_eq!(
            maintenance_error_log_cleanup_worker_dispose_once_skip_reason(
                RuntimeMode::Shadow,
                Some("false"),
                Some("true"),
            ),
            Some("runtime_mode_not_candidate_write")
        );
        assert_eq!(
            maintenance_error_log_cleanup_worker_dispose_once_skip_reason(
                RuntimeMode::CandidateWrite,
                Some("true"),
                Some("true"),
            ),
            Some("python_error_log_cleanup_worker_not_disabled")
        );
        assert_eq!(
            maintenance_error_log_cleanup_worker_dispose_once_skip_reason(
                RuntimeMode::CandidateWrite,
                Some("false"),
                Some("false"),
            ),
            Some("rust_error_log_cleanup_worker_dispose_once_not_enabled")
        );
        assert_eq!(
            maintenance_error_log_cleanup_worker_dispose_once_skip_reason(
                RuntimeMode::CandidateWrite,
                Some("false"),
                Some("true"),
            ),
            None
        );
    }

    #[test]
    fn maintenance_error_log_cleanup_worker_dispose_once_skipped_summary_keeps_nonclaims() {
        let queue_names = error_log_cleanup_worker_queue_names(
            ERROR_LOG_CLEANUP_QUEUE_NAME,
            ERROR_LOG_CLEANUP_DEAD_LETTER_QUEUE_NAME,
        );

        let summary = skipped_maintenance_error_log_cleanup_worker_dispose_once_summary(
            "python_error_log_cleanup_worker_not_disabled",
            queue_names,
            "test-maintenance-dispose-worker".to_string(),
            true,
            2,
        );

        assert_eq!(summary.status, "skipped");
        assert_eq!(
            summary.reason.as_deref(),
            Some("python_error_log_cleanup_worker_not_disabled")
        );
        assert_eq!(
            summary.queue_names.ready_queue_name,
            ERROR_LOG_CLEANUP_QUEUE_NAME
        );
        assert_eq!(summary.worker_owner_id, "test-maintenance-dispose-worker");
        assert!(summary.dispose_enabled);
        assert_eq!(summary.max_expired_requeues, 2);
        assert!(!summary.claimed);
        assert!(!summary.disposed);
        assert!(!summary.retried);
        assert!(!summary.dead_lettered);
        assert!(summary.task.is_none());
        assert!(summary.disposition.is_none());
        assert!(summary.error.is_none());
        assert!(summary.stop_line.contains("without executing SQL deletes"));
        assert!(summary.stop_line.contains("success ack"));
        assert!(summary.stop_line.contains("Python worker shutdown proof"));
        assert!(summary.stop_line.contains("Python retirement"));
    }

    #[test]
    fn maintenance_error_log_cleanup_worker_dispose_once_retry_disposition_is_nonowning() {
        let queue_names = error_log_cleanup_worker_queue_names(
            ERROR_LOG_CLEANUP_QUEUE_NAME,
            ERROR_LOG_CLEANUP_DEAD_LETTER_QUEUE_NAME,
        );
        let envelope = build_error_log_cleanup_task_envelope(45, 1_700_000_000)
            .expect("error-log cleanup envelope should build");
        let serialized_processing_payload =
            serde_json::to_string(&envelope).expect("envelope should serialize");
        let lease = ErrorLogCleanupWorkerLease {
            envelope: envelope.clone(),
            serialized_processing_payload,
        };
        let failure = materialize_error_log_cleanup_failure_disposition(
            envelope,
            MAINTENANCE_ERROR_LOG_CLEANUP_WORKER_DISPOSE_ONCE_FAILURE,
        )
        .expect("first failure should produce retry");
        let record = ErrorLogCleanupWorkerFailureRecord {
            disposition: "retry",
            failure,
        };

        let disposition = maintenance_error_log_cleanup_worker_dispose_once_disposition(
            &lease,
            &queue_names,
            record,
        );

        assert_eq!(disposition.task_id, lease.envelope.task_id);
        assert_eq!(
            disposition.failure_error,
            MAINTENANCE_ERROR_LOG_CLEANUP_WORKER_DISPOSE_ONCE_FAILURE
        );
        assert_eq!(disposition.disposition, "retry");
        match &disposition.failure {
            ErrorLogCleanupFailureDisposition::Retry(envelope) => {
                assert_eq!(envelope.attempts, 1);
                assert_eq!(
                    envelope.last_error.as_deref(),
                    Some(MAINTENANCE_ERROR_LOG_CLEANUP_WORKER_DISPOSE_ONCE_FAILURE)
                );
            }
            ErrorLogCleanupFailureDisposition::DeadLetter(_) => {
                panic!("first dispose-once failure should retry")
            }
        }
        assert!(
            disposition
                .stop_line
                .contains("without executing SQL deletes")
        );
        assert!(disposition.stop_line.contains("success ack"));
        assert!(disposition.stop_line.contains("broad /api cutover"));
    }

    #[test]
    fn maintenance_error_log_cleanup_worker_dispose_once_dead_letter_disposition_is_bounded() {
        let queue_names = error_log_cleanup_worker_queue_names(
            ERROR_LOG_CLEANUP_QUEUE_NAME,
            ERROR_LOG_CLEANUP_DEAD_LETTER_QUEUE_NAME,
        );
        let mut envelope = build_error_log_cleanup_task_envelope(45, 1_700_000_000)
            .expect("error-log cleanup envelope should build");
        envelope.attempts = crate::ERROR_LOG_CLEANUP_MAX_ATTEMPTS - 1;
        let serialized_processing_payload =
            serde_json::to_string(&envelope).expect("envelope should serialize");
        let lease = ErrorLogCleanupWorkerLease {
            envelope: envelope.clone(),
            serialized_processing_payload,
        };
        let failure = materialize_error_log_cleanup_failure_disposition(
            envelope,
            MAINTENANCE_ERROR_LOG_CLEANUP_WORKER_DISPOSE_ONCE_FAILURE,
        )
        .expect("final failure should produce dead-letter");
        let record = ErrorLogCleanupWorkerFailureRecord {
            disposition: "dead_letter",
            failure,
        };

        let disposition = maintenance_error_log_cleanup_worker_dispose_once_disposition(
            &lease,
            &queue_names,
            record,
        );

        assert_eq!(disposition.disposition, "dead_letter");
        match &disposition.failure {
            ErrorLogCleanupFailureDisposition::DeadLetter(envelope) => {
                assert_eq!(envelope.attempts, crate::ERROR_LOG_CLEANUP_MAX_ATTEMPTS);
                assert_eq!(
                    envelope.last_error.as_deref(),
                    Some(MAINTENANCE_ERROR_LOG_CLEANUP_WORKER_DISPOSE_ONCE_FAILURE)
                );
            }
            ErrorLogCleanupFailureDisposition::Retry(_) => {
                panic!("final dispose-once failure should dead-letter")
            }
        }
        assert_eq!(disposition.ready_queue_name, ERROR_LOG_CLEANUP_QUEUE_NAME);
        assert_eq!(
            disposition.dead_letter_queue_name,
            ERROR_LOG_CLEANUP_DEAD_LETTER_QUEUE_NAME
        );
    }

    #[test]
    fn candidate_write_config_uses_provider_validation_public_https_only_flag() {
        let api_config =
            crate::config::ApiShellConfig::from_config_parts(crate::config::ApiShellConfigParts {
                runtime_mode: Some("candidate_write"),
                internal_service_token: Some("test-only-internal-service-token-1234567890"),
                database_url: Some("postgresql+asyncpg://user:pass@postgres:5432/app"),
                redis_url: Some("redis://redis:6379/4"),
                storage_path: Some("/app/backend/storage"),
                secret_key: Some("secret"),
                encryption_key: Some("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="),
                provider_validation_public_https_only: Some("false"),
                ..crate::config::ApiShellConfigParts::default()
            })
            .expect("api shell config should load");

        let config = CandidateWriteConfig::from_api_shell_config_with_role(&api_config, None)
            .expect("candidate write config should bridge api shell config");

        assert!(!config.provider_validation_public_https_only);
    }

    #[test]
    fn candidate_write_config_from_env_reuses_api_shell_config_with_runtime_override() {
        let _env_lock = ENV_LOCK.lock().expect("env lock should not be poisoned");
        let _guard = with_test_env(&[
            ("RUST_RUNTIME_MODE", "shadow"),
            (
                "BLACKBOX_INTERNAL_SERVICE_TOKEN",
                "test-only-internal-service-token-1234567890",
            ),
            (
                "DATABASE_URL",
                "postgresql+asyncpg://user:pass@postgres:5432/app",
            ),
            ("REDIS_URL", "redis://redis:6379/4"),
            ("STORAGE_PATH", "/app/backend/storage"),
            ("CORS_ORIGINS", r#"["https://app.example.test"]"#),
            ("MAX_UPLOAD_SIZE_MB", "75"),
            ("RUST_STORAGE_CLEANUP_OWNER_ENABLED", "true"),
            ("RUST_RESTORE_EXECUTOR_ENABLED", "true"),
            ("PROVIDER_VALIDATION_PUBLIC_HTTPS_ONLY", "false"),
            ("TASKIQ_QUEUE_NAME", "taskiq-custom"),
            ("RUST_BACKUP_QUEUE_NAME", "backup-custom"),
            ("RUST_ERROR_LOG_CLEANUP_QUEUE_NAME", "cleanup-custom"),
            (
                "RUST_ERROR_LOG_CLEANUP_DEAD_LETTER_QUEUE_NAME",
                "cleanup-dl-custom",
            ),
            ("SECRET_KEY", "secret"),
            ("JWT_ACCESS_TTL_MINUTES", "45"),
            ("JWT_REFRESH_TTL_DAYS", "10"),
            ("BCRYPT_COST", "14"),
            (
                "ENCRYPTION_KEY",
                "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
            ),
            ("OPENAI_COMPAT_LITELLM_ENABLED", "true"),
        ]);

        let config = CandidateWriteConfig::from_env(RuntimeMode::CandidateWrite)
            .expect("candidate write config should load through api shell config");

        assert_eq!(config.runtime_mode, RuntimeMode::CandidateWrite);
        assert_eq!(
            config.database_url,
            "postgres://user:pass@postgres:5432/app"
        );
        assert_eq!(config.redis_url, "redis://redis:6379/4");
        assert_eq!(config.storage_path, "/app/backend/storage");
        assert_eq!(
            config.cors_origins,
            vec!["https://app.example.test".to_string()]
        );
        assert_eq!(config.max_upload_size_mb, 75);
        assert_eq!(config.backup_queue_name, "backup-custom");
        assert_eq!(config.error_log_cleanup_queue_name, "cleanup-custom");
        assert_eq!(
            config.error_log_cleanup_dead_letter_queue_name,
            "cleanup-dl-custom"
        );
        assert_eq!(
            config.encryption_key_b64,
            "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
        );
        assert_eq!(config.auth_secret_key, "secret");
        assert_eq!(config.auth_access_ttl_minutes, 45);
        assert_eq!(config.auth_refresh_ttl_days, 10);
        assert_eq!(config.bcrypt_cost, 14);
        assert!(config.storage_cleanup_owner_enabled);
        assert!(config.rust_restore_executor_enabled);
        assert!(config.openai_compat_litellm_enabled);
        assert!(!config.provider_validation_public_https_only);
    }

    #[test]
    fn candidate_write_config_requires_assets_for_backup_cron_scheduler_once_role() {
        let api_config =
            crate::config::ApiShellConfig::from_config_parts(crate::config::ApiShellConfigParts {
                runtime_mode: Some("shadow"),
                database_url: Some("postgres://user:pass@postgres:5432/app"),
                redis_url: Some("redis://redis:6379/4"),
                storage_path: Some("/app/backend/storage"),
                secret_key: Some("secret"),
                encryption_key: Some("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="),
                ..crate::config::ApiShellConfigParts::default()
            })
            .expect("api shell config should load");

        let config = CandidateWriteConfig::from_api_shell_config_with_role(
            &api_config,
            Some("backup-cron-scheduler-once".to_string()),
        )
        .expect("backup cron scheduler should require runtime assets");

        assert_eq!(config.redis_url, "redis://redis:6379/4");
        assert_eq!(config.backup_queue_name, DEFAULT_BACKUP_QUEUE_NAME);
    }

    #[test]
    fn candidate_write_config_requires_assets_for_persistent_backup_cron_scheduler_role() {
        let api_config =
            crate::config::ApiShellConfig::from_config_parts(crate::config::ApiShellConfigParts {
                runtime_mode: Some("shadow"),
                database_url: Some("postgres://user:pass@postgres:5432/app"),
                redis_url: Some("redis://redis:6379/4"),
                storage_path: Some("/app/backend/storage"),
                secret_key: Some("secret"),
                encryption_key: Some("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="),
                backup_queue_name: Some("backup-persistent"),
                ..crate::config::ApiShellConfigParts::default()
            })
            .expect("api shell config should load");

        let config = CandidateWriteConfig::from_api_shell_config_with_role(
            &api_config,
            Some("backup-cron-scheduler".to_string()),
        )
        .expect("persistent backup cron scheduler should require runtime assets");

        assert_eq!(config.redis_url, "redis://redis:6379/4");
        assert_eq!(config.backup_queue_name, "backup-persistent");
    }

    #[test]
    fn backup_cron_scheduler_lane_requires_candidate_write_and_python_cron_disablement() {
        assert_eq!(
            backup_cron_scheduler_skip_reason(RuntimeMode::Shadow, Some("false")),
            Some("runtime_mode_not_candidate_write")
        );
        assert_eq!(
            backup_cron_scheduler_skip_reason(RuntimeMode::CandidateWrite, None),
            Some("python_backup_cron_not_disabled")
        );
        assert_eq!(
            backup_cron_scheduler_skip_reason(RuntimeMode::CandidateWrite, Some("true")),
            Some("python_backup_cron_not_disabled")
        );
        assert_eq!(
            backup_cron_scheduler_skip_reason(RuntimeMode::CandidateWrite, Some("false")),
            None
        );
        assert_eq!(
            backup_cron_scheduler_skip_reason(RuntimeMode::CandidateWrite, Some("0")),
            None
        );
    }

    #[test]
    fn backup_cron_scheduler_runtime_requires_candidate_write_python_cron_disablement_and_rust_gate()
     {
        assert_eq!(
            backup_cron_scheduler_runtime_skip_reason(
                RuntimeMode::Shadow,
                Some("false"),
                Some("true")
            ),
            Some("runtime_mode_not_candidate_write")
        );
        assert_eq!(
            backup_cron_scheduler_runtime_skip_reason(
                RuntimeMode::CandidateWrite,
                Some("true"),
                Some("true")
            ),
            Some("python_backup_cron_not_disabled")
        );
        assert_eq!(
            backup_cron_scheduler_runtime_skip_reason(
                RuntimeMode::CandidateWrite,
                Some("false"),
                Some("false")
            ),
            Some("rust_backup_cron_scheduler_not_enabled")
        );
        assert_eq!(
            backup_cron_scheduler_runtime_skip_reason(
                RuntimeMode::CandidateWrite,
                Some("0"),
                Some("yes")
            ),
            None
        );
    }

    #[test]
    fn backup_cron_scheduler_runtime_plan_reads_safe_interval_and_iteration_controls() {
        let _env_lock = ENV_LOCK.lock().expect("env lock should not be poisoned");
        let _guard = with_test_env(&[
            ("RUST_BACKUP_CRON_SCHEDULER_ENABLED", "true"),
            ("RUST_BACKUP_CRON_SCHEDULER_INTERVAL_MS", "25"),
            ("RUST_BACKUP_CRON_SCHEDULER_MAX_ITERATIONS", "2"),
        ]);

        let plan =
            build_backup_cron_scheduler_runtime_plan_from_env().expect("runtime plan should parse");

        assert!(plan.enabled);
        assert_eq!(plan.interval_ms, 25);
        assert_eq!(plan.max_iterations, Some(2));
        assert_eq!(plan.stop_line, BACKUP_CRON_SCHEDULER_RUNTIME_STOP_LINE);
    }

    #[test]
    fn backup_cron_scheduler_runtime_plan_rejects_invalid_controls() {
        assert_eq!(
            cron_scheduler_positive_u64_from_env_value(
                None,
                60_000,
                "RUST_BACKUP_CRON_SCHEDULER_INTERVAL_MS",
                "backup cron",
                "interval",
            )
            .expect("missing interval should fall back"),
            60_000
        );
        assert_eq!(
            cron_scheduler_optional_usize_from_env_value(
                None,
                "RUST_BACKUP_CRON_SCHEDULER_MAX_ITERATIONS",
                "backup cron",
                "max iterations",
            )
            .expect("missing max iterations should be persistent"),
            None
        );
        for raw in [" 25 ", "0", "not-a-number"] {
            let error = cron_scheduler_positive_u64_from_env_value(
                Some(raw.to_string()),
                60_000,
                "RUST_BACKUP_CRON_SCHEDULER_INTERVAL_MS",
                "backup cron",
                "interval",
            )
            .expect_err("invalid interval should be rejected");
            match error {
                CandidateWriteError::InvalidInput(message) => {
                    assert!(message.contains("RUST_BACKUP_CRON_SCHEDULER_INTERVAL_MS"));
                    assert!(message.contains("backup cron"));
                    assert!(message.contains("interval"));
                }
                other => panic!("unexpected error: {other:?}"),
            }
        }
        for raw in [" 2 ", "0", "not-a-number"] {
            let error = cron_scheduler_optional_usize_from_env_value(
                Some(raw.to_string()),
                "RUST_BACKUP_CRON_SCHEDULER_MAX_ITERATIONS",
                "backup cron",
                "max iterations",
            )
            .expect_err("invalid max iterations should be rejected");
            match error {
                CandidateWriteError::InvalidInput(message) => {
                    assert!(message.contains("RUST_BACKUP_CRON_SCHEDULER_MAX_ITERATIONS"));
                    assert!(message.contains("backup cron"));
                    assert!(message.contains("max iterations"));
                }
                other => panic!("unexpected error: {other:?}"),
            }
        }
    }

    #[test]
    fn cron_scheduler_owner_id_falls_back_for_missing_or_blank_values() {
        assert_eq!(
            cron_scheduler_owner_id_from_env_value(
                None,
                "blackbox-rust-backup-cron-scheduler-once",
                "backup cron",
            )
            .expect("missing scheduler owner id should fall back"),
            "blackbox-rust-backup-cron-scheduler-once"
        );
        assert_eq!(
            cron_scheduler_owner_id_from_env_value(
                Some("   ".to_string()),
                "blackbox-rust-moments-diary-cron-scheduler-preview",
                "moments/diary cron",
            )
            .expect("blank scheduler owner id should fall back"),
            "blackbox-rust-moments-diary-cron-scheduler-preview"
        );
    }

    #[test]
    fn cron_scheduler_owner_id_rejects_surrounding_whitespace() {
        assert_eq!(
            cron_scheduler_owner_id_from_env_value(
                Some("scheduler-a".to_string()),
                "blackbox-rust-backup-cron-scheduler-once",
                "backup cron",
            )
            .expect("canonical scheduler owner id should pass"),
            "scheduler-a"
        );

        let error = cron_scheduler_owner_id_from_env_value(
            Some(" scheduler-a ".to_string()),
            "blackbox-rust-moments-diary-cron-scheduler-preview",
            "moments/diary cron",
        )
        .expect_err("scheduler owner id with surrounding whitespace should be rejected");
        match error {
            CandidateWriteError::InvalidInput(message) => {
                assert!(message.contains("BLACKBOX_RUST_SCHEDULER_OWNER_ID"));
                assert!(message.contains("moments/diary cron"));
                assert!(message.contains("scheduler owner id"));
                assert!(message.contains("surrounding whitespace"));
            }
            other => panic!("unexpected error: {other:?}"),
        }
    }

    #[test]
    fn cron_scheduler_lease_ttl_falls_back_for_missing_or_blank_values() {
        assert_eq!(
            cron_scheduler_lease_ttl_ms_from_env_value(
                None,
                900_000,
                "RUST_BACKUP_CRON_LEASE_TTL_MS",
                "backup cron",
            )
            .expect("missing ttl should fall back"),
            900_000
        );
        assert_eq!(
            cron_scheduler_lease_ttl_ms_from_env_value(
                Some("   ".to_string()),
                60_000,
                "RUST_MOMENTS_DIARY_CRON_LEASE_TTL_MS",
                "moments/diary cron",
            )
            .expect("blank ttl should fall back"),
            60_000
        );
    }

    #[test]
    fn cron_scheduler_lease_ttl_rejects_noncanonical_or_nonpositive_values() {
        assert_eq!(
            cron_scheduler_lease_ttl_ms_from_env_value(
                Some("12345".to_string()),
                900_000,
                "RUST_BACKUP_CRON_LEASE_TTL_MS",
                "backup cron",
            )
            .expect("canonical ttl should pass"),
            12_345
        );

        for raw in [" 12345 ", "0", "-1", "not-a-number"] {
            let error = cron_scheduler_lease_ttl_ms_from_env_value(
                Some(raw.to_string()),
                60_000,
                "RUST_MOMENTS_DIARY_CRON_LEASE_TTL_MS",
                "moments/diary cron",
            )
            .expect_err("invalid ttl should be rejected");
            match error {
                CandidateWriteError::InvalidInput(message) => {
                    assert!(message.contains("RUST_MOMENTS_DIARY_CRON_LEASE_TTL_MS"));
                    assert!(message.contains("moments/diary cron"));
                    assert!(message.contains("scheduler lease ttl"));
                }
                other => panic!("unexpected error: {other:?}"),
            }
        }
    }

    #[test]
    fn backup_cron_scheduler_summary_keeps_schedule_key_traceability() {
        let summary = skipped_backup_cron_scheduler_summary(
            "python_backup_cron_not_disabled",
            "2026-05-14".to_string(),
            backup_cron_schedule_key("2026-05-14"),
            "scheduler-a".to_string(),
        );

        assert_eq!(summary.schedule_key, "backup:2026-05-14");
        assert_eq!(summary.target_date, "2026-05-14");
        assert_eq!(summary.scheduler_owner_id, "scheduler-a");
        assert!(
            summary
                .stop_line
                .contains("Phase 2 candidate scheduler lane only")
        );
    }

    #[test]
    fn backup_cron_scheduler_runtime_summary_aggregates_iterations_without_handoff_claims() {
        let plan = BackupCronSchedulerRuntimePlan {
            enabled: true,
            interval_ms: 25,
            max_iterations: Some(2),
            stop_line: BACKUP_CRON_SCHEDULER_RUNTIME_STOP_LINE,
        };
        let first = skipped_backup_cron_scheduler_summary(
            "scheduler_lease_not_acquired",
            "2026-05-14".to_string(),
            backup_cron_schedule_key("2026-05-14"),
            "scheduler-test".to_string(),
        );
        let mut second = first.clone();
        second.status = "ok".to_string();
        second.reason = None;
        second.dispatch_allowed = true;
        second.dispatched = 3;

        let summary = build_backup_cron_scheduler_runtime_summary(plan, vec![first, second]);

        assert_eq!(summary.status, "ran");
        assert_eq!(summary.iterations_completed, 2);
        assert_eq!(summary.dispatched, 3);
        assert_eq!(summary.failed, 0);
        assert_eq!(summary.interval_ms, 25);
        assert_eq!(summary.max_iterations, Some(2));
        assert!(summary.scheduler_enabled);
        assert!(
            summary
                .stop_line
                .contains("candidate scheduler runtime unit only")
        );
        assert!(
            summary
                .stop_line
                .contains("Python TaskIQ scheduler shutdown")
        );
        assert!(
            summary
                .stop_line
                .contains("global scheduler ownership transfer")
        );
        assert!(
            summary
                .stop_line
                .contains("no-dual-scheduler production state")
        );
        assert!(
            summary
                .stop_line
                .contains("backup storage/artifact ownership handoff")
        );
        assert!(summary.stop_line.contains("old-emitter shutdown"));
        assert!(summary.stop_line.contains("Phase 5 decommission"));
        assert!(summary.stop_line.contains("Python retirement"));
    }

    #[test]
    fn candidate_write_config_requires_assets_for_moments_diary_cron_scheduler_preview_role() {
        let api_config =
            crate::config::ApiShellConfig::from_config_parts(crate::config::ApiShellConfigParts {
                runtime_mode: Some("shadow"),
                database_url: Some("postgres://user:pass@postgres:5432/app"),
                redis_url: Some("redis://redis:6379/4"),
                storage_path: Some("/app/backend/storage"),
                secret_key: Some("secret"),
                encryption_key: Some("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="),
                ..crate::config::ApiShellConfigParts::default()
            })
            .expect("api shell config should load");

        let config = CandidateWriteConfig::from_api_shell_config_with_role(
            &api_config,
            Some("moments-diary-cron-scheduler-preview".to_string()),
        )
        .expect("moments/diary cron scheduler preview should require runtime assets");

        assert_eq!(config.redis_url, "redis://redis:6379/4");
        assert_eq!(config.moments_queue_name, crate::MOMENTS_WORKER_QUEUE_NAME);
        assert_eq!(config.diary_queue_name, crate::DIARY_WORKER_QUEUE_NAME);
    }

    #[test]
    fn candidate_write_config_requires_assets_for_moments_diary_cron_scheduler_enqueue_once_role() {
        let api_config =
            crate::config::ApiShellConfig::from_config_parts(crate::config::ApiShellConfigParts {
                runtime_mode: Some("shadow"),
                database_url: Some("postgres://user:pass@postgres:5432/app"),
                redis_url: Some("redis://redis:6379/4"),
                storage_path: Some("/app/backend/storage"),
                secret_key: Some("secret"),
                encryption_key: Some("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="),
                moments_queue_name: Some("moments-custom"),
                diary_queue_name: Some("diary-custom"),
                ..crate::config::ApiShellConfigParts::default()
            })
            .expect("api shell config should load");

        let config = CandidateWriteConfig::from_api_shell_config_with_role(
            &api_config,
            Some("moments-diary-cron-scheduler-enqueue-once".to_string()),
        )
        .expect("moments/diary cron scheduler enqueue-once should require runtime assets");

        assert_eq!(config.redis_url, "redis://redis:6379/4");
        assert_eq!(config.moments_queue_name, "moments-custom");
        assert_eq!(config.diary_queue_name, "diary-custom");
    }

    #[test]
    fn candidate_write_config_requires_assets_for_moments_diary_cron_scheduler_duplicate_probe_role()
     {
        let api_config =
            crate::config::ApiShellConfig::from_config_parts(crate::config::ApiShellConfigParts {
                runtime_mode: Some("shadow"),
                database_url: Some("postgres://user:pass@postgres:5432/app"),
                redis_url: Some("redis://redis:6379/4"),
                storage_path: Some("/app/backend/storage"),
                secret_key: Some("secret"),
                encryption_key: Some("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="),
                ..crate::config::ApiShellConfigParts::default()
            })
            .expect("api shell config should load");

        let config = CandidateWriteConfig::from_api_shell_config_with_role(
            &api_config,
            Some("moments-diary-cron-scheduler-duplicate-probe".to_string()),
        )
        .expect("moments/diary cron duplicate-probe should require runtime assets");

        assert_eq!(config.redis_url, "redis://redis:6379/4");
        assert_eq!(config.storage_path, "/app/backend/storage");
    }

    #[test]
    fn candidate_write_config_requires_assets_for_persistent_moments_diary_cron_scheduler_role() {
        let api_config =
            crate::config::ApiShellConfig::from_config_parts(crate::config::ApiShellConfigParts {
                runtime_mode: Some("shadow"),
                database_url: Some("postgres://user:pass@postgres:5432/app"),
                redis_url: Some("redis://redis:6379/4"),
                storage_path: Some("/app/backend/storage"),
                secret_key: Some("secret"),
                encryption_key: Some("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="),
                moments_queue_name: Some("moments-persistent"),
                diary_queue_name: Some("diary-persistent"),
                ..crate::config::ApiShellConfigParts::default()
            })
            .expect("api shell config should load");

        let config = CandidateWriteConfig::from_api_shell_config_with_role(
            &api_config,
            Some("moments-diary-cron-scheduler".to_string()),
        )
        .expect("persistent moments/diary cron scheduler should require runtime assets");

        assert_eq!(config.redis_url, "redis://redis:6379/4");
        assert_eq!(config.moments_queue_name, "moments-persistent");
        assert_eq!(config.diary_queue_name, "diary-persistent");
    }

    #[test]
    fn candidate_write_config_requires_assets_for_moments_diary_worker_claim_once_role() {
        let api_config =
            crate::config::ApiShellConfig::from_config_parts(crate::config::ApiShellConfigParts {
                runtime_mode: Some("shadow"),
                database_url: Some("postgres://user:pass@postgres:5432/app"),
                redis_url: Some("redis://redis:6379/4"),
                storage_path: Some("/app/backend/storage"),
                secret_key: Some("secret"),
                encryption_key: Some("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="),
                moments_queue_name: Some("moments-custom"),
                moments_dead_letter_queue_name: Some("moments-dl-custom"),
                diary_queue_name: Some("diary-custom"),
                diary_dead_letter_queue_name: Some("diary-dl-custom"),
                ..crate::config::ApiShellConfigParts::default()
            })
            .expect("api shell config should load");

        let config = CandidateWriteConfig::from_api_shell_config_with_role(
            &api_config,
            Some("moments-diary-worker-claim-once".to_string()),
        )
        .expect("moments/diary worker claim-once should require runtime assets");

        assert_eq!(config.redis_url, "redis://redis:6379/4");
        assert_eq!(config.moments_queue_name, "moments-custom");
        assert_eq!(config.moments_dead_letter_queue_name, "moments-dl-custom");
        assert_eq!(config.diary_queue_name, "diary-custom");
        assert_eq!(config.diary_dead_letter_queue_name, "diary-dl-custom");
    }

    #[test]
    fn candidate_write_config_requires_assets_for_moments_diary_worker_dispose_once_role() {
        let api_config =
            crate::config::ApiShellConfig::from_config_parts(crate::config::ApiShellConfigParts {
                runtime_mode: Some("shadow"),
                database_url: Some("postgres://user:pass@postgres:5432/app"),
                redis_url: Some("redis://redis:6379/4"),
                storage_path: Some("/app/backend/storage"),
                secret_key: Some("secret"),
                encryption_key: Some("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="),
                moments_queue_name: Some("moments-custom"),
                moments_dead_letter_queue_name: Some("moments-dl-custom"),
                diary_queue_name: Some("diary-custom"),
                diary_dead_letter_queue_name: Some("diary-dl-custom"),
                ..crate::config::ApiShellConfigParts::default()
            })
            .expect("api shell config should load");

        let config = CandidateWriteConfig::from_api_shell_config_with_role(
            &api_config,
            Some("moments-diary-worker-dispose-once".to_string()),
        )
        .expect("moments/diary worker dispose-once should require runtime assets");

        assert_eq!(config.redis_url, "redis://redis:6379/4");
        assert_eq!(config.moments_queue_name, "moments-custom");
        assert_eq!(config.moments_dead_letter_queue_name, "moments-dl-custom");
        assert_eq!(config.diary_queue_name, "diary-custom");
        assert_eq!(config.diary_dead_letter_queue_name, "diary-dl-custom");
    }

    #[test]
    fn candidate_write_config_requires_assets_for_persistent_moments_diary_worker_role() {
        let api_config =
            crate::config::ApiShellConfig::from_config_parts(crate::config::ApiShellConfigParts {
                runtime_mode: Some("shadow"),
                database_url: Some("postgres://user:pass@postgres:5432/app"),
                redis_url: Some("redis://redis:6379/4"),
                storage_path: Some("/app/backend/storage"),
                secret_key: Some("secret"),
                encryption_key: Some("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="),
                moments_queue_name: Some("moments-persistent"),
                moments_dead_letter_queue_name: Some("moments-dl-persistent"),
                diary_queue_name: Some("diary-persistent"),
                diary_dead_letter_queue_name: Some("diary-dl-persistent"),
                ..crate::config::ApiShellConfigParts::default()
            })
            .expect("api shell config should load");

        let config = CandidateWriteConfig::from_api_shell_config_with_role(
            &api_config,
            Some("moments-diary-worker".to_string()),
        )
        .expect("persistent moments/diary worker should require runtime assets");

        assert_eq!(config.redis_url, "redis://redis:6379/4");
        assert_eq!(config.moments_queue_name, "moments-persistent");
        assert_eq!(
            config.moments_dead_letter_queue_name,
            "moments-dl-persistent"
        );
        assert_eq!(config.diary_queue_name, "diary-persistent");
        assert_eq!(config.diary_dead_letter_queue_name, "diary-dl-persistent");
    }

    #[test]
    fn moments_diary_cron_scheduler_preview_requires_candidate_write_and_python_cron_disablement() {
        assert_eq!(
            moments_diary_cron_scheduler_skip_reason(
                RuntimeMode::Shadow,
                Some("false"),
                Some("false")
            ),
            Some("runtime_mode_not_candidate_write")
        );
        assert_eq!(
            moments_diary_cron_scheduler_skip_reason(
                RuntimeMode::CandidateWrite,
                Some("true"),
                Some("false")
            ),
            Some("python_moments_cron_not_disabled")
        );
        assert_eq!(
            moments_diary_cron_scheduler_skip_reason(
                RuntimeMode::CandidateWrite,
                Some("false"),
                None
            ),
            Some("python_diary_cron_not_disabled")
        );
        assert_eq!(
            moments_diary_cron_scheduler_skip_reason(
                RuntimeMode::CandidateWrite,
                Some("false"),
                Some("0")
            ),
            None
        );
    }

    #[test]
    fn moments_diary_cron_scheduler_enqueue_once_requires_candidate_write_python_cron_disablement_and_rust_gate()
     {
        assert_eq!(
            moments_diary_cron_scheduler_enqueue_once_skip_reason(
                RuntimeMode::Shadow,
                Some("false"),
                Some("false"),
                Some("true")
            ),
            Some("runtime_mode_not_candidate_write")
        );
        assert_eq!(
            moments_diary_cron_scheduler_enqueue_once_skip_reason(
                RuntimeMode::CandidateWrite,
                Some("true"),
                Some("false"),
                Some("true")
            ),
            Some("python_moments_cron_not_disabled")
        );
        assert_eq!(
            moments_diary_cron_scheduler_enqueue_once_skip_reason(
                RuntimeMode::CandidateWrite,
                Some("false"),
                None,
                Some("true")
            ),
            Some("python_diary_cron_not_disabled")
        );
        assert_eq!(
            moments_diary_cron_scheduler_enqueue_once_skip_reason(
                RuntimeMode::CandidateWrite,
                Some("false"),
                Some("false"),
                None,
            ),
            Some("rust_moments_diary_cron_enqueue_not_enabled")
        );
        assert_eq!(
            moments_diary_cron_scheduler_enqueue_once_skip_reason(
                RuntimeMode::CandidateWrite,
                Some("0"),
                Some("off"),
                Some("yes"),
            ),
            None
        );
    }

    #[test]
    fn moments_diary_cron_scheduler_duplicate_probe_requires_candidate_write_python_cron_disablement_and_rust_gate()
     {
        assert_eq!(
            moments_diary_cron_scheduler_duplicate_probe_skip_reason(
                RuntimeMode::Shadow,
                Some("false"),
                Some("false"),
                Some("true")
            ),
            Some("runtime_mode_not_candidate_write")
        );
        assert_eq!(
            moments_diary_cron_scheduler_duplicate_probe_skip_reason(
                RuntimeMode::CandidateWrite,
                Some("true"),
                Some("false"),
                Some("true")
            ),
            Some("python_moments_cron_not_disabled")
        );
        assert_eq!(
            moments_diary_cron_scheduler_duplicate_probe_skip_reason(
                RuntimeMode::CandidateWrite,
                Some("false"),
                None,
                Some("true")
            ),
            Some("python_diary_cron_not_disabled")
        );
        assert_eq!(
            moments_diary_cron_scheduler_duplicate_probe_skip_reason(
                RuntimeMode::CandidateWrite,
                Some("false"),
                Some("false"),
                None,
            ),
            Some("rust_moments_diary_cron_duplicate_probe_not_enabled")
        );
        assert_eq!(
            moments_diary_cron_scheduler_duplicate_probe_skip_reason(
                RuntimeMode::CandidateWrite,
                Some("0"),
                Some("off"),
                Some("yes"),
            ),
            None
        );
    }

    #[test]
    fn moments_diary_worker_owner_id_falls_back_for_missing_or_blank_values() {
        assert_eq!(
            moments_diary_worker_owner_id_from_env_value(
                None,
                "blackbox-rust-moments-diary-worker-claim-once",
            )
            .expect("missing owner id should fall back"),
            "blackbox-rust-moments-diary-worker-claim-once"
        );
        assert_eq!(
            moments_diary_worker_owner_id_from_env_value(
                Some("   ".to_string()),
                "blackbox-rust-moments-diary-worker-dispose-once",
            )
            .expect("blank owner id should fall back"),
            "blackbox-rust-moments-diary-worker-dispose-once"
        );
    }

    #[test]
    fn moments_diary_worker_owner_id_rejects_noncanonical_processing_keys() {
        assert_eq!(
            moments_diary_worker_owner_id_from_env_value(
                Some("worker-a".to_string()),
                "blackbox-rust-moments-diary-worker-claim-once",
            )
            .expect("canonical owner id should pass"),
            "worker-a"
        );

        let error = moments_diary_worker_owner_id_from_env_value(
            Some(" worker-a ".to_string()),
            "blackbox-rust-moments-diary-worker-claim-once",
        )
        .expect_err("owner id with surrounding whitespace should be rejected");
        match error {
            CandidateWriteError::InvalidInput(message) => {
                assert!(message.contains("BLACKBOX_RUST_WORKER_OWNER_ID"));
                assert!(message.contains("processing key"));
                assert!(message.contains("surrounding whitespace"));
            }
            other => panic!("unexpected error: {other:?}"),
        }
    }

    #[test]
    fn moments_diary_worker_claim_once_requires_candidate_write_python_workers_disabled_and_rust_gate()
     {
        assert_eq!(
            moments_diary_worker_claim_once_skip_reason(
                RuntimeMode::Shadow,
                Some("false"),
                Some("false"),
                Some("true")
            ),
            Some("runtime_mode_not_candidate_write")
        );
        assert_eq!(
            moments_diary_worker_claim_once_skip_reason(
                RuntimeMode::CandidateWrite,
                Some("true"),
                Some("false"),
                Some("true")
            ),
            Some("python_moments_worker_not_disabled")
        );
        assert_eq!(
            moments_diary_worker_claim_once_skip_reason(
                RuntimeMode::CandidateWrite,
                Some("false"),
                None,
                Some("true")
            ),
            Some("python_diary_worker_not_disabled")
        );
        assert_eq!(
            moments_diary_worker_claim_once_skip_reason(
                RuntimeMode::CandidateWrite,
                Some("false"),
                Some("false"),
                None,
            ),
            Some("rust_moments_diary_worker_claim_once_not_enabled")
        );
        assert_eq!(
            moments_diary_worker_claim_once_skip_reason(
                RuntimeMode::CandidateWrite,
                Some("0"),
                Some("off"),
                Some("yes"),
            ),
            None
        );
    }

    #[test]
    fn moments_diary_worker_dispose_once_requires_candidate_write_python_workers_disabled_and_rust_gate()
     {
        assert_eq!(
            moments_diary_worker_dispose_once_skip_reason(
                RuntimeMode::Shadow,
                Some("false"),
                Some("false"),
                Some("true")
            ),
            Some("runtime_mode_not_candidate_write")
        );
        assert_eq!(
            moments_diary_worker_dispose_once_skip_reason(
                RuntimeMode::CandidateWrite,
                Some("true"),
                Some("false"),
                Some("true")
            ),
            Some("python_moments_worker_not_disabled")
        );
        assert_eq!(
            moments_diary_worker_dispose_once_skip_reason(
                RuntimeMode::CandidateWrite,
                Some("false"),
                None,
                Some("true")
            ),
            Some("python_diary_worker_not_disabled")
        );
        assert_eq!(
            moments_diary_worker_dispose_once_skip_reason(
                RuntimeMode::CandidateWrite,
                Some("false"),
                Some("false"),
                None,
            ),
            Some("rust_moments_diary_worker_dispose_once_not_enabled")
        );
        assert_eq!(
            moments_diary_worker_dispose_once_skip_reason(
                RuntimeMode::CandidateWrite,
                Some("0"),
                Some("off"),
                Some("yes"),
            ),
            None
        );
    }

    #[test]
    fn moments_diary_worker_runtime_requires_candidate_write_python_workers_disabled_and_rust_gate()
    {
        assert_eq!(
            moments_diary_worker_runtime_skip_reason(
                RuntimeMode::Shadow,
                Some("false"),
                Some("false"),
                Some("true")
            ),
            Some("runtime_mode_not_candidate_write")
        );
        assert_eq!(
            moments_diary_worker_runtime_skip_reason(
                RuntimeMode::CandidateWrite,
                Some("true"),
                Some("false"),
                Some("true")
            ),
            Some("python_moments_worker_not_disabled")
        );
        assert_eq!(
            moments_diary_worker_runtime_skip_reason(
                RuntimeMode::CandidateWrite,
                Some("false"),
                None,
                Some("true")
            ),
            Some("python_diary_worker_not_disabled")
        );
        assert_eq!(
            moments_diary_worker_runtime_skip_reason(
                RuntimeMode::CandidateWrite,
                Some("false"),
                Some("false"),
                None,
            ),
            Some("rust_moments_diary_worker_not_enabled")
        );
        assert_eq!(
            moments_diary_worker_runtime_skip_reason(
                RuntimeMode::CandidateWrite,
                Some("0"),
                Some("off"),
                Some("yes"),
            ),
            None
        );
    }

    #[test]
    fn moments_diary_worker_runtime_plan_parses_interval_and_max_iterations() {
        let _env_lock = ENV_LOCK.lock().expect("env lock should not be poisoned");
        let _guard = with_test_env(&[
            ("RUST_MOMENTS_DIARY_WORKER_ENABLED", "true"),
            ("RUST_MOMENTS_DIARY_WORKER_INTERVAL_MS", "25"),
            ("RUST_MOMENTS_DIARY_WORKER_MAX_ITERATIONS", "2"),
            ("RUST_MOMENTS_DIARY_WORKER_MAX_EXPIRED_REQUEUES", "3"),
        ]);

        let plan = build_moments_diary_worker_runtime_plan_from_env()
            .expect("runtime worker plan should parse env");

        assert!(plan.enabled);
        assert_eq!(plan.interval_ms, 25);
        assert_eq!(plan.max_iterations, Some(2));
        assert_eq!(plan.max_expired_requeues, 3);
        assert_eq!(plan.stop_line, MOMENTS_DIARY_WORKER_RUNTIME_STOP_LINE);
    }

    #[test]
    fn moments_diary_worker_claim_once_uses_configured_queue_names_without_worker_execution() {
        let api_config =
            crate::config::ApiShellConfig::from_config_parts(crate::config::ApiShellConfigParts {
                runtime_mode: Some("candidate_write"),
                internal_service_token: Some("test-only-internal-service-token-1234567890"),
                database_url: Some("postgres://user:pass@postgres:5432/app"),
                redis_url: Some("redis://redis:6379/4"),
                storage_path: Some("/app/backend/storage"),
                secret_key: Some("secret"),
                encryption_key: Some("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="),
                moments_queue_name: Some("moments-custom"),
                moments_dead_letter_queue_name: Some("moments-dl-custom"),
                diary_queue_name: Some("diary-custom"),
                diary_dead_letter_queue_name: Some("diary-dl-custom"),
                ..crate::config::ApiShellConfigParts::default()
            })
            .expect("api shell config should load");
        let config = CandidateWriteConfig::from_api_shell_config_with_role(&api_config, None)
            .expect("candidate write config should bridge api shell config");

        let moments_names = build_moments_diary_configured_reliable_queue_names_for_domain(
            &config,
            crate::MOMENTS_WORKER_DOMAIN,
        )
        .expect("configured moments queue names should build");
        let diary_names = build_moments_diary_configured_reliable_queue_names_for_domain(
            &config,
            crate::DIARY_GENERATION_WORKER_DOMAIN,
        )
        .expect("configured diary queue names should build");

        assert_eq!(moments_names.ready_queue_name, "moments-custom");
        assert_eq!(
            moments_names.processing_queue_name,
            "moments-custom-processing"
        );
        assert_eq!(
            moments_names.processing_deadline_set_name,
            "moments-custom-processing-deadline"
        );
        assert_eq!(moments_names.dead_letter_queue_name, "moments-dl-custom");
        assert_eq!(diary_names.ready_queue_name, "diary-custom");
        assert_eq!(diary_names.processing_queue_name, "diary-custom-processing");
        assert_eq!(
            diary_names.processing_deadline_set_name,
            "diary-custom-processing-deadline"
        );
        assert_eq!(diary_names.dead_letter_queue_name, "diary-dl-custom");

        let summary = skipped_moments_diary_worker_claim_once_summary(
            "rust_moments_diary_worker_claim_once_not_enabled",
            "worker-a".to_string(),
            false,
            1,
            moments_names,
            diary_names,
        );
        assert_eq!(summary.status, "skipped");
        assert_eq!(summary.worker_owner_id, "worker-a");
        assert_eq!(summary.max_expired_requeues, 1);
        assert!(!summary.claim_enabled);
        assert_eq!(summary.moments.status, "skipped");
        assert_eq!(summary.diary.status, "skipped");
        assert!(summary.stop_line.contains("without ack/retry/dead-letter"));
        assert!(summary.stop_line.contains("LLM calls"));
        assert!(summary.stop_line.contains("Python worker shutdown proof"));
    }

    #[test]
    fn moments_diary_worker_claim_once_rejects_noncanonical_configured_queue_names_at_config_load()
    {
        let api_config =
            crate::config::ApiShellConfig::from_config_parts(crate::config::ApiShellConfigParts {
                runtime_mode: Some("candidate_write"),
                internal_service_token: Some("test-only-internal-service-token-1234567890"),
                database_url: Some("postgres://user:pass@postgres:5432/app"),
                redis_url: Some("redis://redis:6379/4"),
                storage_path: Some("/app/backend/storage"),
                secret_key: Some("secret"),
                encryption_key: Some("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="),
                moments_queue_name: Some(" moments-custom "),
                moments_dead_letter_queue_name: Some("moments-dl-custom"),
                diary_queue_name: Some("diary-custom"),
                diary_dead_letter_queue_name: Some("diary-dl-custom"),
                ..crate::config::ApiShellConfigParts::default()
            })
            .expect_err("noncanonical moments queue name should be rejected at config load");

        assert_eq!(
            api_config.to_string(),
            "invalid configuration: runtime queue name must not include surrounding whitespace"
        );
    }

    #[test]
    fn moments_diary_worker_dispose_once_uses_configured_queue_names_and_nonclaiming_stop_line() {
        let api_config =
            crate::config::ApiShellConfig::from_config_parts(crate::config::ApiShellConfigParts {
                runtime_mode: Some("candidate_write"),
                internal_service_token: Some("test-only-internal-service-token-1234567890"),
                database_url: Some("postgres://user:pass@postgres:5432/app"),
                redis_url: Some("redis://redis:6379/4"),
                storage_path: Some("/app/backend/storage"),
                secret_key: Some("secret"),
                encryption_key: Some("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="),
                moments_queue_name: Some("moments-custom"),
                moments_dead_letter_queue_name: Some("moments-dl-custom"),
                diary_queue_name: Some("diary-custom"),
                diary_dead_letter_queue_name: Some("diary-dl-custom"),
                ..crate::config::ApiShellConfigParts::default()
            })
            .expect("api shell config should load");
        let config = CandidateWriteConfig::from_api_shell_config_with_role(&api_config, None)
            .expect("candidate write config should bridge api shell config");

        let moments_names = build_moments_diary_configured_reliable_queue_names_for_domain(
            &config,
            crate::MOMENTS_WORKER_DOMAIN,
        )
        .expect("configured moments queue names should build");
        let diary_names = build_moments_diary_configured_reliable_queue_names_for_domain(
            &config,
            crate::DIARY_GENERATION_WORKER_DOMAIN,
        )
        .expect("configured diary queue names should build");

        let summary = skipped_moments_diary_worker_dispose_once_summary(
            "rust_moments_diary_worker_dispose_once_not_enabled",
            "worker-a".to_string(),
            false,
            2,
            moments_names,
            diary_names,
        );
        assert_eq!(summary.status, "skipped");
        assert_eq!(summary.worker_owner_id, "worker-a");
        assert_eq!(summary.max_expired_requeues, 2);
        assert!(!summary.dispose_enabled);
        assert_eq!(
            summary.moments.queue_names.ready_queue_name,
            "moments-custom"
        );
        assert_eq!(
            summary.moments.queue_names.processing_queue_name,
            "moments-custom-processing"
        );
        assert_eq!(
            summary.moments.queue_names.dead_letter_queue_name,
            "moments-dl-custom"
        );
        assert_eq!(summary.diary.queue_names.ready_queue_name, "diary-custom");
        assert_eq!(
            summary.diary.queue_names.dead_letter_queue_name,
            "diary-dl-custom"
        );
        assert!(summary.stop_line.contains("execution-unavailable failure"));
        assert!(summary.stop_line.contains("retry/dead-letter mutation"));
        assert!(summary.stop_line.contains("without success ack"));
        assert!(summary.stop_line.contains("LLM calls"));
        assert!(
            summary
                .stop_line
                .contains("AIMoment/AIMomentInteraction/AIDiaryEntry writes")
        );
        assert!(summary.stop_line.contains("Python worker shutdown proof"));
        assert!(summary.stop_line.contains("retiring Python"));
    }

    #[test]
    fn moments_diary_worker_dispose_once_rejects_empty_configured_dead_letter_at_config_load() {
        let api_config =
            crate::config::ApiShellConfig::from_config_parts(crate::config::ApiShellConfigParts {
                runtime_mode: Some("candidate_write"),
                internal_service_token: Some("test-only-internal-service-token-1234567890"),
                database_url: Some("postgres://user:pass@postgres:5432/app"),
                redis_url: Some("redis://redis:6379/4"),
                storage_path: Some("/app/backend/storage"),
                secret_key: Some("secret"),
                encryption_key: Some("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="),
                moments_queue_name: Some("moments-custom"),
                moments_dead_letter_queue_name: Some("moments-dl-custom"),
                diary_queue_name: Some("diary-custom"),
                diary_dead_letter_queue_name: Some("   "),
                ..crate::config::ApiShellConfigParts::default()
            })
            .expect_err("empty diary dead-letter queue name should be rejected at config load");

        assert_eq!(
            api_config.to_string(),
            "invalid configuration: runtime queue name must not be empty"
        );
    }

    #[test]
    fn moments_diary_worker_dispose_once_counts_retry_and_dead_letter_dispositions() {
        let retry = RedisReliableQueueFailurePlan::Retry(crate::RedisReliableQueueRetryPlan {
            queue_name: "moments-custom".to_string(),
            serialized_message: "{}".to_string(),
            retry_at_epoch_ms: 1_000,
            failure_reason: "test retry".to_string(),
        });
        assert_eq!(
            moments_diary_worker_failure_disposition_label(&retry),
            "retry"
        );

        let message = crate::reliable_queue::build_reliable_queue_message(
            crate::MOMENTS_WORKER_DOMAIN,
            crate::MOMENT_PUBLISH_EXECUTE_TASK_NAME,
            "moment:test",
            json!({
                "kind": "moment_publish",
                "user_id": "00000000-0000-0000-0000-0000000000a1",
                "character_id": "00000000-0000-0000-0000-0000000000b1",
                "trigger_type": "test",
                "request_key": "req-1",
            }),
            3,
            1_000,
        )
        .expect("message should build");
        let dead_letter =
            RedisReliableQueueFailurePlan::DeadLetter(crate::RedisReliableQueueDeadLetterPlan {
                queue_name: "moments-dl-custom".to_string(),
                serialized_dead_letter: "{}".to_string(),
                dead_letter: crate::reliable_queue::ReliableQueueDeadLetter {
                    message,
                    error: MOMENTS_DIARY_WORKER_DISPOSE_ONCE_FAILURE.to_string(),
                    failed_at_epoch_ms: 2_000,
                },
            });
        assert_eq!(
            moments_diary_worker_failure_disposition_label(&dead_letter),
            "dead_letter"
        );
    }

    fn claim_once_test_domain_summary(
        domain: &'static str,
        status: &str,
        expired_requeued: usize,
        claimed: bool,
    ) -> MomentsDiaryWorkerClaimOnceDomainSummary {
        MomentsDiaryWorkerClaimOnceDomainSummary {
            domain,
            status: status.to_string(),
            reason: if status == "error" {
                Some("claim_cycle_inspection_error".to_string())
            } else {
                None
            },
            queue_names: crate::reliable_queue_redis::default_redis_reliable_queue_names(domain),
            worker_owner_id: "worker-test".to_string(),
            max_expired_requeues: 3,
            expired_requeued,
            claimed,
            inspection: None,
            error: if status == "error" {
                Some("claim failed".to_string())
            } else {
                None
            },
        }
    }

    #[test]
    fn moments_diary_worker_claim_once_summary_counts_domain_claims() {
        let summary = build_moments_diary_worker_claim_once_summary(
            "worker-test".to_string(),
            true,
            3,
            claim_once_test_domain_summary(crate::MOMENTS_WORKER_DOMAIN, "claimed", 2, true),
            claim_once_test_domain_summary(crate::DIARY_GENERATION_WORKER_DOMAIN, "idle", 0, false),
        );

        assert_eq!(summary.status, "claimed");
        assert_eq!(summary.reason, None);
        assert!(summary.claim_enabled);
        assert_eq!(summary.worker_owner_id, "worker-test");
        assert_eq!(summary.max_expired_requeues, 3);
        assert_eq!(summary.expired_requeued, 2);
        assert_eq!(summary.claimed, 1);
        assert_eq!(summary.failed, 0);
        assert_eq!(summary.stop_line, MOMENTS_DIARY_WORKER_CLAIM_ONCE_STOP_LINE);
    }

    #[test]
    fn moments_diary_worker_claim_once_summary_prefers_error_over_claimed_status() {
        let summary = build_moments_diary_worker_claim_once_summary(
            "worker-test".to_string(),
            true,
            3,
            claim_once_test_domain_summary(crate::MOMENTS_WORKER_DOMAIN, "error", 0, false),
            claim_once_test_domain_summary(
                crate::DIARY_GENERATION_WORKER_DOMAIN,
                "claimed",
                0,
                true,
            ),
        );

        assert_eq!(summary.status, "partial_error");
        assert_eq!(summary.reason, Some("claim_cycle_error".to_string()));
        assert_eq!(summary.claimed, 1);
        assert_eq!(summary.failed, 1);
        assert_eq!(summary.expired_requeued, 0);
    }

    #[test]
    fn moments_diary_worker_claim_once_summary_reports_requeue_only_without_claim() {
        let summary = build_moments_diary_worker_claim_once_summary(
            "worker-test".to_string(),
            true,
            3,
            claim_once_test_domain_summary(
                crate::MOMENTS_WORKER_DOMAIN,
                "requeued_expired",
                2,
                false,
            ),
            claim_once_test_domain_summary(crate::DIARY_GENERATION_WORKER_DOMAIN, "idle", 0, false),
        );

        assert_eq!(summary.status, "requeued_expired");
        assert_eq!(summary.reason, None);
        assert_eq!(summary.expired_requeued, 2);
        assert_eq!(summary.claimed, 0);
        assert_eq!(summary.failed, 0);
    }

    fn dispose_once_test_failure_plan(
        domain: &'static str,
        disposition: &'static str,
    ) -> RedisReliableQueueFailurePlan {
        let names = crate::reliable_queue_redis::default_redis_reliable_queue_names(domain);
        if disposition == "retry" {
            return RedisReliableQueueFailurePlan::Retry(crate::RedisReliableQueueRetryPlan {
                queue_name: names.ready_queue_name,
                serialized_message: "{}".to_string(),
                retry_at_epoch_ms: 1_000,
                failure_reason: "test retry".to_string(),
            });
        }

        let message = crate::reliable_queue::build_reliable_queue_message(
            domain,
            if domain == crate::DIARY_GENERATION_WORKER_DOMAIN {
                crate::DIARY_GENERATION_EXECUTE_TASK_NAME
            } else {
                crate::MOMENT_PUBLISH_EXECUTE_TASK_NAME
            },
            format!("{domain}:test"),
            json!({"kind": "dispose_once_test"}),
            1,
            1_000,
        )
        .expect("test message should build");
        RedisReliableQueueFailurePlan::DeadLetter(crate::RedisReliableQueueDeadLetterPlan {
            queue_name: names.dead_letter_queue_name,
            serialized_dead_letter: "{}".to_string(),
            dead_letter: crate::reliable_queue::ReliableQueueDeadLetter {
                message,
                error: MOMENTS_DIARY_WORKER_DISPOSE_ONCE_FAILURE.to_string(),
                failed_at_epoch_ms: 2_000,
            },
        })
    }

    fn dispose_once_test_domain_summary(
        domain: &'static str,
        status: &str,
        expired_requeued: usize,
        claimed: bool,
        disposed: bool,
        disposition: Option<&'static str>,
    ) -> MomentsDiaryWorkerDisposeOnceDomainSummary {
        let queue_names = crate::reliable_queue_redis::default_redis_reliable_queue_names(domain);
        let disposition = disposition.map(|disposition| {
            let failure = dispose_once_test_failure_plan(domain, disposition);
            MomentsDiaryWorkerDisposeOnceDisposition {
                domain,
                task_name: if domain == crate::DIARY_GENERATION_WORKER_DOMAIN {
                    crate::DIARY_GENERATION_EXECUTE_TASK_NAME.to_string()
                } else {
                    crate::MOMENT_PUBLISH_EXECUTE_TASK_NAME.to_string()
                },
                idempotency_key: format!("{domain}:test"),
                message_id: Uuid::nil(),
                attempts: 1,
                max_attempts: 2,
                processing_key: format!("{domain}:processing:test"),
                processing_queue_name: queue_names.processing_queue_name.clone(),
                processing_deadline_set_name: queue_names.processing_deadline_set_name.clone(),
                ready_queue_name: queue_names.ready_queue_name.clone(),
                dead_letter_queue_name: queue_names.dead_letter_queue_name.clone(),
                failure_error: MOMENTS_DIARY_WORKER_DISPOSE_ONCE_FAILURE,
                disposition,
                failure,
                stop_line: MOMENTS_DIARY_WORKER_DISPOSE_ONCE_STOP_LINE,
            }
        });
        MomentsDiaryWorkerDisposeOnceDomainSummary {
            domain,
            status: status.to_string(),
            reason: None,
            queue_names,
            worker_owner_id: "worker-test".to_string(),
            max_expired_requeues: 3,
            expired_requeued,
            claimed,
            disposed,
            disposition,
            inspection: None,
            error: None,
        }
    }

    #[test]
    fn moments_diary_worker_dispose_once_summary_counts_domain_dispositions() {
        let summary = build_moments_diary_worker_dispose_once_summary(
            "worker-test".to_string(),
            true,
            3,
            dispose_once_test_domain_summary(
                crate::MOMENTS_WORKER_DOMAIN,
                "retry",
                2,
                true,
                true,
                Some("retry"),
            ),
            dispose_once_test_domain_summary(
                crate::DIARY_GENERATION_WORKER_DOMAIN,
                "dead_letter",
                1,
                true,
                true,
                Some("dead_letter"),
            ),
        );

        assert_eq!(summary.status, "dead_lettered");
        assert_eq!(
            summary.reason,
            Some("execution_unavailable_failure_recorded".to_string())
        );
        assert!(summary.dispose_enabled);
        assert_eq!(summary.worker_owner_id, "worker-test");
        assert_eq!(summary.max_expired_requeues, 3);
        assert_eq!(summary.expired_requeued, 3);
        assert_eq!(summary.claimed, 2);
        assert_eq!(summary.disposed, 2);
        assert_eq!(summary.retried, 1);
        assert_eq!(summary.dead_lettered, 1);
        assert_eq!(summary.failed, 0);
        assert_eq!(
            summary.stop_line,
            MOMENTS_DIARY_WORKER_DISPOSE_ONCE_STOP_LINE
        );
    }

    #[test]
    fn moments_diary_worker_dispose_once_summary_prefers_error_over_disposition_status() {
        let summary = build_moments_diary_worker_dispose_once_summary(
            "worker-test".to_string(),
            true,
            3,
            dispose_once_test_domain_summary(
                crate::MOMENTS_WORKER_DOMAIN,
                "error",
                0,
                true,
                false,
                None,
            ),
            dispose_once_test_domain_summary(
                crate::DIARY_GENERATION_WORKER_DOMAIN,
                "retry",
                0,
                true,
                true,
                Some("retry"),
            ),
        );

        assert_eq!(summary.status, "partial_error");
        assert_eq!(summary.reason, Some("dispose_cycle_error".to_string()));
        assert_eq!(summary.claimed, 2);
        assert_eq!(summary.disposed, 1);
        assert_eq!(summary.retried, 1);
        assert_eq!(summary.dead_lettered, 0);
        assert_eq!(summary.failed, 1);
    }

    #[test]
    fn moments_diary_worker_dispose_once_summary_reports_requeue_only_without_disposition_claim() {
        let summary = build_moments_diary_worker_dispose_once_summary(
            "worker-test".to_string(),
            true,
            3,
            dispose_once_test_domain_summary(
                crate::MOMENTS_WORKER_DOMAIN,
                "requeued_expired",
                2,
                false,
                false,
                None,
            ),
            dispose_once_test_domain_summary(
                crate::DIARY_GENERATION_WORKER_DOMAIN,
                "idle",
                0,
                false,
                false,
                None,
            ),
        );

        assert_eq!(summary.status, "requeued_expired");
        assert_eq!(summary.reason, None);
        assert_eq!(summary.expired_requeued, 2);
        assert_eq!(summary.claimed, 0);
        assert_eq!(summary.disposed, 0);
        assert_eq!(summary.retried, 0);
        assert_eq!(summary.dead_lettered, 0);
        assert_eq!(summary.failed, 0);
    }

    #[test]
    fn moments_diary_worker_runtime_classifies_all_execution_envelope_kinds() {
        let user_id = Uuid::new_v4();
        let character_id = Uuid::new_v4();
        let moment_id = Uuid::new_v4();
        let interaction_id = Uuid::new_v4();

        let publish =
            build_moment_publish_worker_message_plan(user_id, character_id, "manual", "request-1")
                .and_then(|plan| build_moments_diary_worker_task_envelope(&plan))
                .expect("moment publish envelope should build");
        let reply =
            crate::moments_diary_worker_contracts::build_moment_ai_reply_worker_message_plan(
                user_id,
                character_id,
                moment_id,
                interaction_id,
                "moment content",
                "user comment",
            )
            .and_then(|plan| build_moments_diary_worker_task_envelope(&plan))
            .expect("moment AI reply envelope should build");
        let diary = build_diary_generation_worker_message_plan(user_id, character_id, "2026-06-17")
            .and_then(|plan| build_moments_diary_worker_task_envelope(&plan))
            .expect("diary generation envelope should build");

        assert_eq!(
            moments_diary_worker_execution_kind(&publish),
            "moment_publish"
        );
        assert_eq!(
            moments_diary_worker_execution_kind(&reply),
            "moment_ai_reply"
        );
        assert_eq!(
            moments_diary_worker_execution_kind(&diary),
            "diary_generation"
        );
        assert!(moments_diary_worker_prerequisite_summary(&publish).contains("AIMoment publish"));
        assert!(
            moments_diary_worker_prerequisite_summary(&reply).contains("AIMomentInteraction reply")
        );
        assert!(
            moments_diary_worker_prerequisite_summary(&diary).contains("AIDiaryEntry closeout")
        );
    }

    fn runtime_test_domain_summary(
        domain: &'static str,
        status: &str,
        expired_requeued: usize,
        claimed: bool,
        classified: bool,
        disposed: bool,
        acked: bool,
        retried: bool,
        dead_lettered: bool,
        execution_kind: Option<&str>,
    ) -> MomentsDiaryWorkerRuntimeDomainSummary {
        MomentsDiaryWorkerRuntimeDomainSummary {
            domain,
            status: status.to_string(),
            reason: None,
            queue_names: crate::reliable_queue_redis::default_redis_reliable_queue_names(domain),
            worker_owner_id: "worker-runtime-test".to_string(),
            max_expired_requeues: 2,
            expired_requeued,
            claimed,
            classified,
            disposed,
            acked,
            retried,
            dead_lettered,
            execution_kind: execution_kind.map(str::to_string),
            success: None,
            disposition: None,
            inspection: None,
            error: if status == "error" {
                Some("worker failed".to_string())
            } else {
                None
            },
        }
    }

    #[test]
    fn moments_diary_worker_runtime_iteration_and_summary_count_foundation_dispositions() {
        let iteration = build_moments_diary_worker_runtime_iteration_summary(
            1,
            runtime_test_domain_summary(
                crate::MOMENTS_WORKER_DOMAIN,
                "retry",
                1,
                true,
                true,
                true,
                false,
                true,
                false,
                Some("moment_ai_reply"),
            ),
            runtime_test_domain_summary(
                crate::DIARY_GENERATION_WORKER_DOMAIN,
                "dead_letter",
                0,
                true,
                true,
                true,
                false,
                false,
                true,
                Some("diary_generation"),
            ),
        );

        assert_eq!(iteration.iteration, 1);
        assert_eq!(iteration.expired_requeued, 1);
        assert_eq!(iteration.claimed, 2);
        assert_eq!(iteration.classified, 2);
        assert_eq!(iteration.disposed, 2);
        assert_eq!(iteration.retried, 1);
        assert_eq!(iteration.dead_lettered, 1);
        assert_eq!(iteration.failed, 0);
        assert_eq!(iteration.stop_line, MOMENTS_DIARY_WORKER_RUNTIME_STOP_LINE);

        let plan = MomentsDiaryWorkerRuntimePlan {
            enabled: true,
            interval_ms: 25,
            max_iterations: Some(1),
            max_expired_requeues: 2,
            stop_line: MOMENTS_DIARY_WORKER_RUNTIME_STOP_LINE,
        };
        let summary = build_moments_diary_worker_runtime_summary(
            "worker-runtime-test".to_string(),
            plan,
            vec![iteration],
        );

        assert_eq!(summary.status, "dead_lettered");
        assert_eq!(
            summary.reason,
            Some("worker_closeout_failure_recorded".to_string())
        );
        assert!(summary.worker_enabled);
        assert_eq!(summary.iterations_completed, 1);
        assert_eq!(summary.claimed, 2);
        assert_eq!(summary.classified, 2);
        assert_eq!(summary.disposed, 2);
        assert_eq!(summary.retried, 1);
        assert_eq!(summary.dead_lettered, 1);
        assert_eq!(summary.failed, 0);
        assert!(summary.stop_line.contains("candidate closeout runtime"));
        assert!(summary.stop_line.contains(
            "success-acks only after source-bound moment_publish, moment_ai_reply, or diary_generation closeout completes"
        ));
        assert!(summary.stop_line.contains("Python worker shutdown"));
        assert!(
            summary
                .stop_line
                .contains("no-dual-consumer production state")
        );
        assert!(summary.stop_line.contains("retire Python"));
    }

    #[test]
    fn moments_diary_worker_runtime_summary_counts_success_ack_boundaries() {
        let iteration = build_moments_diary_worker_runtime_iteration_summary(
            1,
            runtime_test_domain_summary(
                crate::MOMENTS_WORKER_DOMAIN,
                "success_acked",
                0,
                true,
                true,
                true,
                true,
                false,
                false,
                Some("moment_publish"),
            ),
            runtime_test_domain_summary(
                crate::DIARY_GENERATION_WORKER_DOMAIN,
                "idle",
                0,
                false,
                false,
                false,
                false,
                false,
                false,
                None,
            ),
        );

        assert_eq!(iteration.claimed, 1);
        assert_eq!(iteration.classified, 1);
        assert_eq!(iteration.disposed, 1);
        assert_eq!(iteration.acked, 1);
        assert_eq!(iteration.retried, 0);
        assert_eq!(iteration.dead_lettered, 0);

        let plan = MomentsDiaryWorkerRuntimePlan {
            enabled: true,
            interval_ms: 25,
            max_iterations: Some(1),
            max_expired_requeues: 2,
            stop_line: MOMENTS_DIARY_WORKER_RUNTIME_STOP_LINE,
        };
        let summary = build_moments_diary_worker_runtime_summary(
            "worker-runtime-test".to_string(),
            plan,
            vec![iteration],
        );

        assert_eq!(summary.status, "success_acked");
        assert_eq!(
            summary.reason,
            Some("closeout_executed_and_worker_lease_acked".to_string())
        );
        assert_eq!(summary.acked, 1);
        assert_eq!(summary.retried, 0);
        assert_eq!(summary.dead_lettered, 0);
        assert!(summary.stop_line.contains(
            "success-acks only after source-bound moment_publish, moment_ai_reply, or diary_generation closeout completes"
        ));
        assert!(summary.stop_line.contains("moment_ai_reply"));
        assert!(summary.stop_line.contains("retire Python"));
    }

    fn duplicate_probe_test_domain_summary(
        domain: &'static str,
        schedule_key: String,
        duplicate_suppressed: bool,
        failed: bool,
    ) -> MomentsDiaryCronSchedulerDuplicateProbeDomainSummary {
        let first_lease_decision = Some(crate::scheduler_lock::SchedulerLeaseDecision::Acquired {
            lease: crate::scheduler_lock::SchedulerLease {
                lock_key: crate::scheduler_lock::scheduler_lock_key(domain, &schedule_key, 1_000),
                domain: domain.to_string(),
                schedule_key: schedule_key.clone(),
                owner_id: "scheduler-test".to_string(),
                run_at_epoch_ms: 1_000,
                expires_at_epoch_ms: 61_000,
            },
        });
        let duplicate_probe_decision = if duplicate_suppressed {
            Some(
                crate::scheduler_lock::SchedulerLeaseDecision::DuplicateSuppressed {
                    lock_key: crate::scheduler_lock::scheduler_lock_key(
                        domain,
                        &schedule_key,
                        1_000,
                    ),
                    current_owner_id: "scheduler-test".to_string(),
                    expires_at_epoch_ms: 61_000,
                },
            )
        } else {
            None
        };
        MomentsDiaryCronSchedulerDuplicateProbeDomainSummary {
            domain,
            status: if failed {
                "error".to_string()
            } else if duplicate_suppressed {
                "duplicate_suppressed".to_string()
            } else {
                "idle".to_string()
            },
            reason: None,
            schedule_key,
            scheduler_owner_id: "scheduler-test".to_string(),
            run_at_epoch_ms: 1_000,
            first_lease_decision,
            duplicate_probe_decision,
            duplicate_suppressed,
            failed,
            stop_line: MOMENTS_DIARY_CRON_SCHEDULER_DUPLICATE_PROBE_STOP_LINE,
        }
    }

    #[test]
    fn moments_diary_cron_scheduler_duplicate_probe_summary_counts_duplicate_suppression() {
        let summary = build_moments_diary_cron_duplicate_probe_summary(
            "2026-05-14T12:30Z".to_string(),
            "2026-05-14".to_string(),
            moments_cron_schedule_key("2026-05-14T12:30Z"),
            diary_cron_schedule_key("2026-05-14T12:30Z"),
            "scheduler-test".to_string(),
            true,
            duplicate_probe_test_domain_summary(
                crate::MOMENTS_CRON_SCHEDULER_DOMAIN,
                moments_cron_schedule_key("2026-05-14T12:30Z"),
                true,
                false,
            ),
            duplicate_probe_test_domain_summary(
                crate::DIARY_CRON_SCHEDULER_DOMAIN,
                diary_cron_schedule_key("2026-05-14T12:30Z"),
                true,
                false,
            ),
        );

        assert_eq!(summary.status, "duplicate_suppressed");
        assert_eq!(
            summary.reason,
            Some("second_probe_suppressed_by_redis_lock".to_string())
        );
        assert!(summary.duplicate_probe_enabled);
        assert_eq!(summary.duplicate_suppressed, 2);
        assert_eq!(summary.failed, 0);
        assert_eq!(summary.moments_schedule_key, "moments:2026-05-14T12:30Z");
        assert_eq!(summary.diary_schedule_key, "diary:2026-05-14T12:30Z");
        assert!(summary.moments.duplicate_probe_decision.is_some());
        assert_eq!(
            summary.stop_line,
            MOMENTS_DIARY_CRON_SCHEDULER_DUPLICATE_PROBE_STOP_LINE
        );
    }

    #[test]
    fn moments_diary_cron_scheduler_duplicate_probe_summary_preserves_partial_errors() {
        let summary = build_moments_diary_cron_duplicate_probe_summary(
            "2026-05-14T12:30Z".to_string(),
            "2026-05-14".to_string(),
            moments_cron_schedule_key("2026-05-14T12:30Z"),
            diary_cron_schedule_key("2026-05-14T12:30Z"),
            "scheduler-test".to_string(),
            true,
            duplicate_probe_test_domain_summary(
                crate::MOMENTS_CRON_SCHEDULER_DOMAIN,
                moments_cron_schedule_key("2026-05-14T12:30Z"),
                true,
                false,
            ),
            duplicate_probe_test_domain_summary(
                crate::DIARY_CRON_SCHEDULER_DOMAIN,
                diary_cron_schedule_key("2026-05-14T12:30Z"),
                false,
                true,
            ),
        );

        assert_eq!(summary.status, "partial_error");
        assert_eq!(
            summary.reason,
            Some("scheduler_duplicate_probe_error".to_string())
        );
        assert_eq!(summary.duplicate_suppressed, 1);
        assert_eq!(summary.failed, 1);
    }

    #[test]
    fn moments_diary_cron_scheduler_duplicate_probe_stop_line_keeps_nonclaims() {
        let summary = skipped_moments_diary_cron_duplicate_probe_summary(
            "rust_moments_diary_cron_duplicate_probe_not_enabled",
            "2026-05-14T12:30Z".to_string(),
            "2026-05-14".to_string(),
            moments_cron_schedule_key("2026-05-14T12:30Z"),
            diary_cron_schedule_key("2026-05-14T12:30Z"),
            "scheduler-test".to_string(),
            false,
            1_000,
        );

        assert_eq!(summary.status, "skipped");
        assert!(!summary.duplicate_probe_enabled);
        assert_eq!(summary.duplicate_suppressed, 0);
        assert_eq!(summary.failed, 0);
        assert!(summary.stop_line.contains("without reading candidates"));
        assert!(summary.stop_line.contains("enqueueing workers"));
        assert!(summary.stop_line.contains("calling LLMs"));
        assert!(
            summary
                .stop_line
                .contains("writing AIMoment/AIDiaryEntry rows")
        );
        assert!(
            summary
                .stop_line
                .contains("proving Python TaskIQ scheduler shutdown")
        );
        assert!(
            summary
                .stop_line
                .contains("transferring scheduler/runtime ownership")
        );
        assert!(summary.stop_line.contains("retiring Python"));
    }

    #[test]
    fn moments_diary_cron_scheduler_runtime_requires_candidate_write_python_cron_disablement_and_rust_gates()
     {
        assert_eq!(
            moments_diary_cron_scheduler_runtime_skip_reason(
                RuntimeMode::Shadow,
                Some("false"),
                Some("false"),
                Some("true"),
                Some("true"),
            ),
            Some("runtime_mode_not_candidate_write")
        );
        assert_eq!(
            moments_diary_cron_scheduler_runtime_skip_reason(
                RuntimeMode::CandidateWrite,
                Some("true"),
                Some("false"),
                Some("true"),
                Some("true"),
            ),
            Some("python_moments_cron_not_disabled")
        );
        assert_eq!(
            moments_diary_cron_scheduler_runtime_skip_reason(
                RuntimeMode::CandidateWrite,
                Some("false"),
                Some("false"),
                Some("false"),
                Some("true"),
            ),
            Some("rust_moments_diary_cron_scheduler_not_enabled")
        );
        assert_eq!(
            moments_diary_cron_scheduler_runtime_skip_reason(
                RuntimeMode::CandidateWrite,
                Some("false"),
                Some("false"),
                Some("true"),
                Some("false"),
            ),
            Some("rust_moments_diary_cron_enqueue_not_enabled")
        );
        assert_eq!(
            moments_diary_cron_scheduler_runtime_skip_reason(
                RuntimeMode::CandidateWrite,
                Some("false"),
                Some("0"),
                Some("yes"),
                Some("on"),
            ),
            None
        );
    }

    #[test]
    fn moments_diary_cron_scheduler_runtime_plan_reads_safe_interval_and_iteration_controls() {
        let _env_lock = ENV_LOCK.lock().expect("env lock should not be poisoned");
        let _guard = with_test_env(&[
            ("RUST_MOMENTS_DIARY_CRON_SCHEDULER_ENABLED", "true"),
            ("RUST_MOMENTS_DIARY_CRON_SCHEDULER_INTERVAL_MS", "25"),
            ("RUST_MOMENTS_DIARY_CRON_SCHEDULER_MAX_ITERATIONS", "2"),
        ]);

        let plan = build_moments_diary_cron_scheduler_runtime_plan_from_env()
            .expect("runtime plan should parse");

        assert!(plan.enabled);
        assert_eq!(plan.interval_ms, 25);
        assert_eq!(plan.max_iterations, Some(2));
        assert_eq!(
            plan.stop_line,
            MOMENTS_DIARY_CRON_SCHEDULER_RUNTIME_STOP_LINE
        );
    }

    #[test]
    fn moments_diary_cron_scheduler_runtime_plan_rejects_invalid_controls() {
        assert_eq!(
            moments_diary_cron_scheduler_positive_u64_from_env_value(
                None,
                60_000,
                "RUST_MOMENTS_DIARY_CRON_SCHEDULER_INTERVAL_MS",
                "interval",
            )
            .expect("missing interval should fall back"),
            60_000
        );
        assert_eq!(
            moments_diary_cron_scheduler_optional_usize_from_env_value(
                None,
                "RUST_MOMENTS_DIARY_CRON_SCHEDULER_MAX_ITERATIONS",
                "max iterations",
            )
            .expect("missing max iterations should be persistent"),
            None
        );
        for raw in [" 25 ", "0", "not-a-number"] {
            let error = moments_diary_cron_scheduler_positive_u64_from_env_value(
                Some(raw.to_string()),
                60_000,
                "RUST_MOMENTS_DIARY_CRON_SCHEDULER_INTERVAL_MS",
                "interval",
            )
            .expect_err("invalid interval should be rejected");
            match error {
                CandidateWriteError::InvalidInput(message) => {
                    assert!(message.contains("RUST_MOMENTS_DIARY_CRON_SCHEDULER_INTERVAL_MS"));
                    assert!(message.contains("interval"));
                }
                other => panic!("unexpected error: {other:?}"),
            }
        }
        for raw in [" 2 ", "0", "not-a-number"] {
            let error = moments_diary_cron_scheduler_optional_usize_from_env_value(
                Some(raw.to_string()),
                "RUST_MOMENTS_DIARY_CRON_SCHEDULER_MAX_ITERATIONS",
                "max iterations",
            )
            .expect_err("invalid max iterations should be rejected");
            match error {
                CandidateWriteError::InvalidInput(message) => {
                    assert!(message.contains("RUST_MOMENTS_DIARY_CRON_SCHEDULER_MAX_ITERATIONS"));
                    assert!(message.contains("max iterations"));
                }
                other => panic!("unexpected error: {other:?}"),
            }
        }
    }

    #[test]
    fn moments_diary_cron_scheduler_runtime_summary_aggregates_iterations_without_handoff_claims() {
        let plan = MomentsDiaryCronSchedulerRuntimePlan {
            enabled: true,
            interval_ms: 25,
            max_iterations: Some(2),
            stop_line: MOMENTS_DIARY_CRON_SCHEDULER_RUNTIME_STOP_LINE,
        };
        let first = skipped_moments_diary_cron_enqueue_summary(
            "scheduler_lease_not_acquired",
            "2026-05-14T12:30Z".to_string(),
            "2026-05-14".to_string(),
            moments_cron_schedule_key("2026-05-14T12:30Z"),
            diary_cron_schedule_key("2026-05-14T12:30Z"),
            "scheduler-test".to_string(),
            true,
        );
        let mut second = first.clone();
        second.status = "enqueued".to_string();
        second.reason = None;
        second.enqueued = 3;

        let summary =
            build_moments_diary_cron_scheduler_runtime_summary(plan, true, vec![first, second]);

        assert_eq!(summary.status, "ran");
        assert_eq!(summary.iterations_completed, 2);
        assert_eq!(summary.enqueued, 3);
        assert_eq!(summary.failed, 0);
        assert_eq!(summary.interval_ms, 25);
        assert_eq!(summary.max_iterations, Some(2));
        assert!(summary.scheduler_enabled);
        assert!(summary.enqueue_enabled);
        assert!(
            summary
                .stop_line
                .contains("candidate scheduler runtime unit only")
        );
        assert!(summary.stop_line.contains("old-emitter shutdown"));
        assert!(
            summary
                .stop_line
                .contains("no-dual-scheduler production state")
        );
        assert!(summary.stop_line.contains("worker execution handoff"));
        assert!(summary.stop_line.contains("storage/artifact handoff"));
        assert!(summary.stop_line.contains("Phase 5 decommission"));
        assert!(summary.stop_line.contains("Python retirement"));
    }

    #[test]
    fn moments_diary_cron_scheduler_summary_keeps_schedule_key_traceability() {
        let summary = skipped_moments_diary_cron_scheduler_summary(
            "python_moments_cron_not_disabled",
            "2026-05-14T12:30Z".to_string(),
            "2026-05-14".to_string(),
            moments_cron_schedule_key("2026-05-14T12:30Z"),
            diary_cron_schedule_key("2026-05-14T12:30Z"),
            "scheduler-a".to_string(),
        );

        assert_eq!(summary.moments_schedule_key, "moments:2026-05-14T12:30Z");
        assert_eq!(summary.diary_schedule_key, "diary:2026-05-14T12:30Z");
        assert_eq!(summary.target_minute, "2026-05-14T12:30Z");
        assert_eq!(summary.target_date, "2026-05-14");
        assert_eq!(summary.scheduler_owner_id, "scheduler-a");
        assert!(
            summary
                .stop_line
                .contains("returns lease-gated dispatch previews without enqueueing workers")
        );
        assert!(summary.moments.preview_worker_messages.is_empty());
        assert!(summary.diary.preview_worker_messages.is_empty());
        assert!(summary.moments.preview_worker_envelopes.is_empty());
        assert!(summary.diary.preview_worker_envelopes.is_empty());
        assert!(summary.moments.preview_reliable_queue_messages.is_empty());
        assert!(summary.diary.preview_reliable_queue_messages.is_empty());
        assert!(
            summary
                .moments
                .preview_reliable_queue_enqueue_plans
                .is_empty()
        );
        assert!(
            summary
                .diary
                .preview_reliable_queue_enqueue_plans
                .is_empty()
        );
    }

    #[test]
    fn moments_diary_cron_scheduler_enqueue_once_uses_configured_queue_names_without_io() {
        let api_config =
            crate::config::ApiShellConfig::from_config_parts(crate::config::ApiShellConfigParts {
                runtime_mode: Some("candidate_write"),
                internal_service_token: Some("test-only-internal-service-token-1234567890"),
                database_url: Some("postgres://user:pass@postgres:5432/app"),
                redis_url: Some("redis://redis:6379/4"),
                storage_path: Some("/app/backend/storage"),
                secret_key: Some("secret"),
                encryption_key: Some("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="),
                moments_queue_name: Some("moments-custom"),
                moments_dead_letter_queue_name: Some("moments-dl-custom"),
                diary_queue_name: Some("diary-custom"),
                diary_dead_letter_queue_name: Some("diary-dl-custom"),
                ..crate::config::ApiShellConfigParts::default()
            })
            .expect("api shell config should load");
        let config = CandidateWriteConfig::from_api_shell_config_with_role(&api_config, None)
            .expect("candidate write config should bridge api shell config");
        let user_id =
            Uuid::parse_str("00000000-0000-0000-0000-0000000000a1").expect("valid user id");
        let character_id =
            Uuid::parse_str("00000000-0000-0000-0000-0000000000b1").expect("valid character id");

        let moments_plan = build_moments_cron_schedule_plan(
            [MomentsCronCandidate {
                user_id,
                character_id,
                local_minute: "2026-05-14T20:30+08:00".to_string(),
                trigger_kind: "scheduler_enqueue_once".to_string(),
            }],
            "2026-05-14T12:30Z",
            "scheduler-a",
            1_000,
            30_000,
        )
        .expect("moments cron schedule plan should build");
        let moments_dispatch = build_moments_diary_cron_lease_gated_dispatch_plan(
            &moments_plan,
            crate::scheduler_lock::decide_scheduler_lease(
                moments_plan.lease_request.clone(),
                None,
                1_500,
            ),
        )
        .expect("acquired lease should build moments dispatch");
        let moments_summary = build_moments_diary_enqueue_domain_summary_without_io(
            &config,
            moments_dispatch,
            moments_plan.starts.len(),
            1_500,
        )
        .expect("moments enqueue summary should build");

        assert_eq!(moments_summary.worker_messages.len(), 1);
        assert_eq!(moments_summary.reliable_queue_enqueue_plans.len(), 1);
        assert_eq!(
            moments_summary.worker_messages[0].queue_name,
            crate::MOMENTS_WORKER_QUEUE_NAME
        );
        assert_eq!(
            moments_summary.reliable_queue_enqueue_plans[0].queue_name,
            "moments-custom"
        );
        let moments_names = build_moments_diary_configured_reliable_queue_names(
            &config,
            &moments_summary.worker_messages[0],
        )
        .expect("configured moments queue names should build");
        assert_eq!(moments_names.ready_queue_name, "moments-custom");
        assert_eq!(
            moments_names.processing_queue_name,
            "moments-custom-processing"
        );
        assert_eq!(
            moments_names.processing_deadline_set_name,
            "moments-custom-processing-deadline"
        );
        assert_eq!(moments_names.dead_letter_queue_name, "moments-dl-custom");

        let diary_plan = build_diary_cron_schedule_plan(
            [DiaryCronCandidate {
                user_id,
                character_id,
                target_date: "2026-05-14".to_string(),
            }],
            "2026-05-14T12:30Z",
            "scheduler-a",
            1_000,
            30_000,
        )
        .expect("diary cron schedule plan should build");
        let diary_dispatch = build_moments_diary_cron_lease_gated_dispatch_plan(
            &diary_plan,
            crate::scheduler_lock::decide_scheduler_lease(
                diary_plan.lease_request.clone(),
                None,
                1_500,
            ),
        )
        .expect("acquired lease should build diary dispatch");
        let diary_summary = build_moments_diary_enqueue_domain_summary_without_io(
            &config,
            diary_dispatch,
            diary_plan.starts.len(),
            1_500,
        )
        .expect("diary enqueue summary should build");

        assert_eq!(
            diary_summary.worker_messages[0].queue_name,
            crate::DIARY_WORKER_QUEUE_NAME
        );
        assert_eq!(
            diary_summary.reliable_queue_enqueue_plans[0].queue_name,
            "diary-custom"
        );
        let diary_names = build_moments_diary_configured_reliable_queue_names(
            &config,
            &diary_summary.worker_messages[0],
        )
        .expect("configured diary queue names should build");
        assert_eq!(diary_names.ready_queue_name, "diary-custom");
        assert_eq!(diary_names.processing_queue_name, "diary-custom-processing");
        assert_eq!(
            diary_names.processing_deadline_set_name,
            "diary-custom-processing-deadline"
        );
        assert_eq!(diary_names.dead_letter_queue_name, "diary-dl-custom");
    }

    #[test]
    fn moments_diary_cron_scheduler_preview_materializes_worker_envelope_and_queue_previews_only() {
        let user_id =
            Uuid::parse_str("00000000-0000-0000-0000-0000000000a1").expect("valid user id");
        let character_id =
            Uuid::parse_str("00000000-0000-0000-0000-0000000000b1").expect("valid character id");
        let moments_plan = build_moments_cron_schedule_plan(
            [MomentsCronCandidate {
                user_id,
                character_id,
                local_minute: "2026-05-14T20:30+08:00".to_string(),
                trigger_kind: "scheduler_preview".to_string(),
            }],
            "2026-05-14T12:30Z",
            "scheduler-a",
            1_000,
            30_000,
        )
        .expect("moments cron schedule plan should build");
        let moments_dispatch = build_moments_diary_cron_lease_gated_dispatch_plan(
            &moments_plan,
            crate::scheduler_lock::decide_scheduler_lease(
                moments_plan.lease_request.clone(),
                None,
                1_500,
            ),
        )
        .expect("acquired lease should build moments dispatch");
        let moments_summary = build_moments_diary_preview_domain_summary(
            moments_dispatch,
            moments_plan.starts.len(),
            1_500,
        )
        .expect("moments worker message preview should build");

        assert_eq!(moments_summary.preview_starts.len(), 1);
        assert_eq!(moments_summary.preview_worker_messages.len(), 1);
        assert_eq!(moments_summary.preview_worker_envelopes.len(), 1);
        assert_eq!(moments_summary.preview_reliable_queue_messages.len(), 1);
        assert_eq!(
            moments_summary.preview_reliable_queue_enqueue_plans.len(),
            1
        );
        let moments_message = &moments_summary.preview_worker_messages[0];
        let moments_envelope = &moments_summary.preview_worker_envelopes[0];
        let moments_queue_message = &moments_summary.preview_reliable_queue_messages[0];
        let moments_enqueue_plan = &moments_summary.preview_reliable_queue_enqueue_plans[0];
        assert_eq!(moments_message.queue_name, crate::MOMENTS_WORKER_QUEUE_NAME);
        assert_eq!(
            moments_message.task_name,
            crate::MOMENT_PUBLISH_EXECUTE_TASK_NAME
        );
        assert_eq!(
            moments_message.idempotency_key,
            format!(
                "moment_publish:{}:{user_id}:{character_id}:scheduler_preview",
                moments_summary.preview_starts[0].idempotency_key
            )
        );
        assert_eq!(
            moments_message.payload,
            crate::MomentsDiaryWorkerExecuteTask::MomentPublish {
                user_id,
                character_id,
                trigger_type: "scheduler_preview".to_string(),
                request_key: moments_summary.preview_starts[0].idempotency_key.clone(),
            }
        );
        assert!(
            moments_message
                .status_closeout_owner
                .contains("Python moment_publish_task remains rollback/current")
        );
        assert_eq!(moments_envelope.task_name, moments_message.task_name);
        assert_eq!(moments_envelope.kwargs, moments_message.payload);
        assert_eq!(moments_envelope.attempts, 0);
        assert_eq!(
            moments_envelope.max_attempts,
            crate::MOMENTS_DIARY_WORKER_MAX_ATTEMPTS
        );
        assert!(moments_envelope.last_error.is_none());
        assert_eq!(moments_queue_message.domain, moments_message.domain);
        assert_eq!(moments_queue_message.task_name, moments_message.task_name);
        assert_eq!(
            moments_queue_message.idempotency_key,
            moments_message.idempotency_key
        );
        assert_eq!(moments_queue_message.attempts, 0);
        assert_eq!(moments_queue_message.created_at_epoch_ms, 1_500);
        assert_eq!(moments_queue_message.available_at_epoch_ms, 1_500);
        assert_eq!(
            moments_queue_message.payload,
            serde_json::to_value(&moments_message.payload).expect("payload should serialize")
        );
        assert_eq!(
            moments_enqueue_plan.queue_name,
            crate::MOMENTS_WORKER_QUEUE_NAME
        );
        assert_eq!(moments_enqueue_plan.message, *moments_queue_message);
        assert_eq!(
            serde_json::from_str::<ReliableQueueMessage>(&moments_enqueue_plan.serialized_message)
                .expect("enqueue plan should carry serialized queue message"),
            *moments_queue_message
        );

        let diary_plan = build_diary_cron_schedule_plan(
            [DiaryCronCandidate {
                user_id,
                character_id,
                target_date: "2026-05-14".to_string(),
            }],
            "2026-05-14T12:30Z",
            "scheduler-a",
            1_000,
            30_000,
        )
        .expect("diary cron schedule plan should build");
        let diary_dispatch = build_moments_diary_cron_lease_gated_dispatch_plan(
            &diary_plan,
            crate::scheduler_lock::decide_scheduler_lease(
                diary_plan.lease_request.clone(),
                None,
                1_500,
            ),
        )
        .expect("acquired lease should build diary dispatch");
        let diary_summary = build_moments_diary_preview_domain_summary(
            diary_dispatch,
            diary_plan.starts.len(),
            1_500,
        )
        .expect("diary worker message preview should build");

        assert_eq!(diary_summary.preview_starts.len(), 1);
        assert_eq!(diary_summary.preview_worker_messages.len(), 1);
        assert_eq!(diary_summary.preview_worker_envelopes.len(), 1);
        assert_eq!(diary_summary.preview_reliable_queue_messages.len(), 1);
        assert_eq!(diary_summary.preview_reliable_queue_enqueue_plans.len(), 1);
        let diary_message = &diary_summary.preview_worker_messages[0];
        let diary_envelope = &diary_summary.preview_worker_envelopes[0];
        let diary_queue_message = &diary_summary.preview_reliable_queue_messages[0];
        let diary_enqueue_plan = &diary_summary.preview_reliable_queue_enqueue_plans[0];
        assert_eq!(diary_message.queue_name, crate::DIARY_WORKER_QUEUE_NAME);
        assert_eq!(
            diary_message.task_name,
            crate::DIARY_GENERATION_EXECUTE_TASK_NAME
        );
        assert_eq!(
            diary_message.idempotency_key,
            format!("diary_generation:2026-05-14:{user_id}:{character_id}")
        );
        assert_eq!(
            diary_message.payload,
            crate::MomentsDiaryWorkerExecuteTask::DiaryGenerate {
                user_id,
                character_id,
                target_date: "2026-05-14".to_string(),
            }
        );
        assert!(
            diary_message
                .status_closeout_owner
                .contains("Python diary_generation_task remains rollback/current")
        );
        assert!(diary_message.stop_line.contains("do not call LLMs"));
        assert_eq!(diary_envelope.task_name, diary_message.task_name);
        assert_eq!(diary_envelope.kwargs, diary_message.payload);
        assert_eq!(diary_envelope.attempts, 0);
        assert_eq!(
            diary_envelope.max_attempts,
            crate::MOMENTS_DIARY_WORKER_MAX_ATTEMPTS
        );
        assert!(diary_envelope.last_error.is_none());
        assert_eq!(diary_queue_message.domain, diary_message.domain);
        assert_eq!(diary_queue_message.task_name, diary_message.task_name);
        assert_eq!(
            diary_queue_message.idempotency_key,
            diary_message.idempotency_key
        );
        assert_eq!(diary_queue_message.attempts, 0);
        assert_eq!(
            diary_queue_message.payload,
            serde_json::to_value(&diary_message.payload).expect("payload should serialize")
        );
        assert_eq!(
            diary_enqueue_plan.queue_name,
            crate::DIARY_WORKER_QUEUE_NAME
        );
        assert_eq!(diary_enqueue_plan.message, *diary_queue_message);
        assert_eq!(
            serde_json::from_str::<ReliableQueueMessage>(&diary_enqueue_plan.serialized_message)
                .expect("enqueue plan should carry serialized queue message"),
            *diary_queue_message
        );
    }

    #[test]
    fn error_log_cleanup_execute_payload_matches_worker_envelope_contract() {
        let payload = build_error_log_cleanup_execute_payload(30, 1_700_000_000)
            .expect("payload should build");

        assert_eq!(
            payload["task_name"],
            crate::ERROR_LOG_CLEANUP_EXECUTE_TASK_NAME
        );
        assert_eq!(payload["kwargs"]["retention_days"], 30);
        assert_eq!(
            payload["kwargs"]["requested_at_epoch_seconds"],
            1_700_000_000
        );
        Uuid::parse_str(
            payload["task_id"]
                .as_str()
                .expect("task_id should be a uuid string"),
        )
        .expect("task_id should be uuid-shaped");
    }

    #[test]
    fn cleanup_execution_summary_preserves_skip_reason_labels_for_worker_results() {
        let user_id = Uuid::new_v4();
        let cleanup_dir = PathBuf::from(format!("/storage/backups/{user_id}"));
        let retained = CleanupCandidateFile {
            filename: "2026-04-03.tar.gz".to_string(),
            path: cleanup_dir.join("2026-04-03.tar.gz"),
        };
        let removed = CleanupCandidateFile {
            filename: "2026-04-01.tar.gz".to_string(),
            path: cleanup_dir.join("2026-04-01.tar.gz"),
        };
        let skipped = CleanupCandidateFile {
            filename: "2026-04-02.tar.gz".to_string(),
            path: cleanup_dir.join("nested/2026-04-02.tar.gz"),
        };
        let report = CleanupExecutionReport {
            artifact_class: CleanupArtifactClass::Backup,
            directory: cleanup_dir,
            owner_user_id: Some(user_id),
            keep: 7,
            retained_candidates: vec![retained.clone()],
            removed_candidates: vec![removed.clone()],
            skipped_candidates: vec![skipped.clone()],
            skipped_candidate_reasons: vec![CleanupSkippedCandidate {
                candidate: skipped.clone(),
                reason: CleanupSkipReason::OutsideDirectory,
            }],
            ignored_non_archive_count: 0,
        };

        let summary = cleanup_execution_summary(&report);

        assert_eq!(summary.removed_count, 1);
        assert_eq!(summary.skipped_count, 1);
        assert_eq!(
            summary.skipped,
            vec![CandidateCleanupSkippedArtifact {
                filename: "2026-04-02.tar.gz".to_string(),
                reason: "outside_directory".to_string(),
            }]
        );
        assert!(summary.safety.removed_candidate_paths_unique);
        assert!(summary.safety.removed_candidates_confined_to_scope);
        assert!(summary.safety.owner_scope_enforced);
        assert_eq!(summary.safety.outside_scope_skip_count, 1);
        assert!(!summary.safety.duplicate_deletion_observed);
        assert!(!summary.safety.visibility_orphan_observed);
        assert_eq!(
            summary.safety.orphan_metadata_check_status,
            "not_applicable_filesystem_archive_retention"
        );
        assert!(
            summary
                .safety
                .observation
                .contains("does not prove DB metadata orphan absence")
        );
        assert_eq!(
            cleanup_summary_json(&summary).expect("summary json"),
            json!({
                "removed_count": 1,
                "skipped_count": 1,
                "skipped": [
                    {
                        "filename": "2026-04-02.tar.gz",
                        "reason": "outside_directory",
                    }
                ],
                "safety": {
                    "duplicate_deletion_observed": false,
                    "visibility_orphan_observed": false,
                    "removed_candidate_paths_unique": true,
                    "removed_candidates_confined_to_scope": true,
                    "owner_scope_enforced": true,
                    "outside_scope_skip_count": 1,
                    "orphan_metadata_check_status": "not_applicable_filesystem_archive_retention",
                    "observation": "candidate_write cleanup summary only records executable filesystem-side safety observations, removed-path confinement, and same-user scope evidence; it does not prove DB metadata orphan absence, old-cleaner disablement, cleanup handoff, storage ownership transfer, broad /api cutover, or Python retirement",
                }
            })
        );
        let response = cleanup_retention_execute_response_from_report(report);
        assert_eq!(response.removed_count, 1);
        assert_eq!(response.skipped_count, 1);
        assert_eq!(response.retained_count, 1);
        assert_eq!(response.retained_candidates, vec![retained]);
        assert_eq!(response.removed_candidates, vec![removed]);
        assert_eq!(response.skipped_candidates, vec![skipped.clone()]);
        assert_eq!(response.skipped_candidate_reasons[0].candidate, skipped);
        assert_eq!(response.cleanup.safety, summary.safety);
    }

    #[test]
    fn cleanup_execution_summary_flags_duplicate_removed_paths_without_orphan_overclaim() {
        let user_id = Uuid::new_v4();
        let cleanup_dir = PathBuf::from(format!("/storage/uploads/{user_id}"));
        let removed = CleanupCandidateFile {
            filename: "00000001_generated_duplicate.png".to_string(),
            path: cleanup_dir.join("nested/00000001_generated_duplicate.png"),
        };
        let report = CleanupExecutionReport {
            artifact_class: CleanupArtifactClass::UploadMediaGeneratedImage,
            directory: cleanup_dir,
            owner_user_id: Some(user_id),
            keep: 100,
            retained_candidates: vec![],
            removed_candidates: vec![removed.clone(), removed],
            skipped_candidates: vec![],
            skipped_candidate_reasons: vec![],
            ignored_non_archive_count: 0,
        };

        let summary = cleanup_execution_summary(&report);

        assert_eq!(summary.removed_count, 2);
        assert!(!summary.safety.removed_candidate_paths_unique);
        assert!(summary.safety.removed_candidates_confined_to_scope);
        assert!(summary.safety.owner_scope_enforced);
        assert_eq!(summary.safety.outside_scope_skip_count, 0);
        assert!(summary.safety.duplicate_deletion_observed);
        assert!(!summary.safety.visibility_orphan_observed);
        assert_eq!(
            summary.safety.orphan_metadata_check_status,
            "not_checked_metadata_visibility_not_proven"
        );
        assert!(
            cleanup_summary_json(&summary)
                .expect("summary json")
                .get("safety")
                .is_some(),
            "worker result cleanup JSON must carry safety observations"
        );
    }

    #[test]
    fn cleanup_quarantine_rollback_response_rejects_mismatched_restore_report_identity() {
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        let other_user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000456").unwrap();
        let cleanup_dir = PathBuf::from(format!("/storage/backups/{user_id}"));
        let quarantine_dir =
            PathBuf::from(format!("/storage/.cleanup-quarantine/{user_id}/backup"));
        let original = CleanupCandidateFile {
            filename: "2026-04-01.tar.gz".to_string(),
            path: cleanup_dir.join("2026-04-01.tar.gz"),
        };
        let quarantine_report = CleanupQuarantineReport {
            artifact_class: CleanupArtifactClass::Backup,
            directory: cleanup_dir.clone(),
            owner_user_id: Some(user_id),
            keep: 0,
            quarantine_directory: quarantine_dir.clone(),
            retained_candidates: vec![],
            quarantined_candidates: vec![crate::cleanup_plan::CleanupQuarantinedCandidate {
                original: original.clone(),
                quarantined: CleanupCandidateFile {
                    filename: original.filename.clone(),
                    path: quarantine_dir.join(&original.filename),
                },
            }],
            skipped_candidates: vec![],
            skipped_candidate_reasons: vec![],
            ignored_non_archive_count: 0,
            stop_line: CLEANUP_QUARANTINE_ROLLBACK_DRILL_STOP_LINE.to_string(),
        };
        let other_cleanup_dir = PathBuf::from(format!("/storage/backups/{other_user_id}"));
        let other_quarantine_dir = PathBuf::from(format!(
            "/storage/.cleanup-quarantine/{other_user_id}/backup"
        ));
        let restore_report = CleanupQuarantineRestoreReport {
            artifact_class: CleanupArtifactClass::Backup,
            directory: other_cleanup_dir.clone(),
            owner_user_id: Some(other_user_id),
            quarantine_directory: other_quarantine_dir,
            restored_candidates: vec![CleanupCandidateFile {
                filename: "2026-04-01.tar.gz".to_string(),
                path: other_cleanup_dir.join("2026-04-01.tar.gz"),
            }],
            skipped_candidates: vec![],
            skipped_candidate_reasons: vec![],
            rollback_drill_ready: true,
            stop_line: CLEANUP_QUARANTINE_ROLLBACK_DRILL_STOP_LINE.to_string(),
        };

        let response = cleanup_quarantine_rollback_drill_response_from_reports(
            quarantine_report,
            restore_report,
        );

        assert!(
            !response.rollback_drill_ready,
            "candidate-write response must not mark rollback ready when restore evidence belongs to another report"
        );
        assert!(!response.cleanup_handoff);
        assert!(!response.storage_artifact_handoff);
        assert!(!response.broad_api_cutover);
        assert!(!response.phase5_decommission);
        assert!(!response.python_retirement);
        assert!(response.stop_line.contains("cleanup handoff"));
        assert!(response.stop_line.contains("Python retirement"));
    }
    #[derive(Clone, Default)]
    struct StubRepository {
        records: Arc<Mutex<Vec<String>>>,
    }

    #[async_trait]
    impl CandidateWriteRepository for StubRepository {
        async fn insert_assistant_message(
            &self,
            request: &CandidateMessageStartRequest,
        ) -> Result<CandidateMessageRecord, CandidateWriteError> {
            self.records
                .lock()
                .unwrap()
                .push("message_start".to_string());
            Ok(CandidateMessageRecord {
                id: Uuid::new_v4(),
                conversation_id: request.conversation_id,
                role: "assistant".to_string(),
            })
        }

        async fn finalize_chat_message(
            &self,
            _request: &CandidateChatFinalizeRequest,
        ) -> Result<(), CandidateWriteError> {
            self.records.lock().unwrap().push("finalize".to_string());
            Ok(())
        }

        async fn update_chat_message_content(
            &self,
            _request: &CandidateMessageContentRequest,
        ) -> Result<(), CandidateWriteError> {
            self.records.lock().unwrap().push("content".to_string());
            Ok(())
        }

        async fn cancel_chat_message(
            &self,
            request: &CandidateMessageCancelRequest,
        ) -> Result<CandidateMessageCancelResponse, CandidateWriteError> {
            self.records.lock().unwrap().push("cancel".to_string());
            Ok(CandidateMessageCancelResponse {
                assistant_message_id: request.assistant_message_id,
                outcome: if request.partial_content.is_empty() {
                    CandidateMessageCancelOutcome::SoftDeleted
                } else {
                    CandidateMessageCancelOutcome::PartialPersisted
                },
                restored_message_id: request
                    .partial_content
                    .is_empty()
                    .then_some(request.restore_message_id)
                    .flatten(),
            })
        }

        async fn insert_token_usage_entry(
            &self,
            plan: &ChatStreamWritePlan,
        ) -> Result<CandidateTokenLedgerEntry, CandidateWriteError> {
            self.records.lock().unwrap().push("token".to_string());
            Ok(CandidateTokenLedgerEntry {
                id: Uuid::new_v4(),
                conversation_id: plan.token_usage.conversation_id,
                provider: plan.token_usage.provider.clone(),
                model: plan.token_usage.model.clone(),
                task_type: plan.token_usage.task_type.clone(),
                prompt_tokens: plan.token_usage.prompt_tokens,
                cache_write_prompt_tokens: plan.token_usage.cache_write_prompt_tokens,
                cache_read_prompt_tokens: plan.token_usage.cache_read_prompt_tokens,
                completion_tokens: plan.token_usage.completion_tokens,
                total_tokens: plan.token_usage.total_tokens,
                has_split_cache_tokens: true,
            })
        }

        async fn insert_token_usage_write(
            &self,
            usage: &TokenUsageLedgerWrite,
        ) -> Result<CandidateTokenLedgerEntry, CandidateWriteError> {
            self.records
                .lock()
                .unwrap()
                .push(format!("token_write:{}", usage.task_type));
            Ok(CandidateTokenLedgerEntry {
                id: Uuid::new_v4(),
                conversation_id: usage.conversation_id,
                provider: usage.provider.clone(),
                model: usage.model.clone(),
                task_type: usage.task_type.clone(),
                prompt_tokens: usage.prompt_tokens,
                cache_write_prompt_tokens: usage.cache_write_prompt_tokens,
                cache_read_prompt_tokens: usage.cache_read_prompt_tokens,
                completion_tokens: usage.completion_tokens,
                total_tokens: usage.total_tokens,
                has_split_cache_tokens: true,
            })
        }

        async fn begin_backup_runtime(
            &self,
            request: &CandidateBackupStartRequest,
        ) -> Result<CandidateBackupStartResponse, CandidateWriteError> {
            self.records.lock().unwrap().push(format!(
                "backup_start:{}:{}",
                request.user_id, request.target_date
            ));
            Ok(CandidateBackupStartResponse {
                job_id: "00000000-0000-0000-0000-000000000322".to_string(),
                status: "pending".to_string(),
                target_date: request.target_date.clone(),
            })
        }

        async fn execute_backup_runtime(
            &self,
            request: &CandidateBackupExecuteRequest,
            storage_path: &str,
        ) -> Result<CandidateBackupExecuteResponse, CandidateWriteError> {
            self.records.lock().unwrap().push(format!(
                "backup_execute:{}:{}:{}",
                request.job_id, request.target_date, storage_path
            ));
            Ok(CandidateBackupExecuteResponse {
                job_id: request.job_id.to_string(),
                status: "completed".to_string(),
                filename: Some(format!("{}.tar.gz", request.target_date)),
                size_bytes: Some(256),
                cleaned_backups: Some(1),
                cleanup: None,
                error: None,
            })
        }

        async fn mark_backup_runtime_failed(
            &self,
            job_id: Uuid,
            error_message: &str,
        ) -> Result<(), CandidateWriteError> {
            self.records
                .lock()
                .unwrap()
                .push(format!("backup_failed:{}:{}", job_id, error_message));
            Ok(())
        }

        async fn begin_restore_runtime(
            &self,
            request: &CandidateRestoreStartRequest,
        ) -> Result<CandidateRestoreStartResponse, CandidateWriteError> {
            self.records.lock().unwrap().push(format!(
                "restore_start:{}:{}",
                request.user_id, request.filename
            ));
            Ok(CandidateRestoreStartResponse {
                job_id: "00000000-0000-0000-0000-000000000323".to_string(),
                status: "pending".to_string(),
                message: RESTORE_START_MESSAGE.to_string(),
            })
        }

        async fn execute_restore_runtime_import(
            &self,
            request: &CandidateRestoreExecuteRequest,
            storage_path: &str,
        ) -> Result<CandidateRestoreRuntimeImportOutcome, CandidateWriteError> {
            self.records.lock().unwrap().push(format!(
                "restore_execute:{}:{}:{}",
                request.job_id, request.filename, storage_path
            ));
            Ok(CandidateRestoreRuntimeImportOutcome {
                job_id: request.job_id,
                status: "ok".to_string(),
                message: Some("Restore completed successfully".to_string()),
                staged_upload_files: vec!["uploads/images/photo.png".to_string()],
                replaced_existing_uploads: true,
                rebuild_character_ids: vec![
                    Uuid::parse_str("00000000-0000-0000-0000-000000000501").unwrap(),
                    Uuid::parse_str("00000000-0000-0000-0000-000000000502").unwrap(),
                ],
                warnings: vec![],
                error: None,
            })
        }

        async fn mark_restore_runtime_completed(
            &self,
            job_id: Uuid,
            result: &CandidateRestoreExecuteResponse,
        ) -> Result<(), CandidateWriteError> {
            self.records
                .lock()
                .unwrap()
                .push(format!("restore_completed:{}:{}", job_id, result.status));
            Ok(())
        }

        async fn mark_restore_runtime_failed(
            &self,
            job_id: Uuid,
            error_message: &str,
        ) -> Result<(), CandidateWriteError> {
            self.records
                .lock()
                .unwrap()
                .push(format!("restore_failed:{}:{}", job_id, error_message));
            Ok(())
        }

        async fn begin_export_runtime(
            &self,
            request: &CandidateExportStartRequest,
        ) -> Result<CandidateExportStartResponse, CandidateWriteError> {
            self.records
                .lock()
                .unwrap()
                .push(format!("export_start:{}", request.user_id));
            Ok(CandidateExportStartResponse {
                job_id: "00000000-0000-0000-0000-000000000222".to_string(),
                status: "pending".to_string(),
                message: EXPORT_START_MESSAGE.to_string(),
            })
        }

        async fn execute_export_runtime(
            &self,
            request: &CandidateExportExecuteRequest,
            storage_path: &str,
        ) -> Result<CandidateExportExecuteResponse, CandidateWriteError> {
            self.records.lock().unwrap().push(format!(
                "export_execute:{}:{}:{}",
                request.user_id, request.job_id, storage_path
            ));
            Ok(CandidateExportExecuteResponse {
                job_id: request.job_id.to_string(),
                status: "completed".to_string(),
                filename: Some(format!("{}.tar.gz", request.job_id)),
                size_bytes: Some(128),
                cleaned_exports: Some(0),
                cleanup: None,
                error: None,
            })
        }

        async fn mark_export_runtime_failed(
            &self,
            job_id: Uuid,
            error_message: &str,
        ) -> Result<(), CandidateWriteError> {
            self.records
                .lock()
                .unwrap()
                .push(format!("export_failed:{}:{}", job_id, error_message));
            Ok(())
        }
    }

    #[derive(Clone, Default)]
    struct StubQueue {
        export_entries: Arc<Mutex<Vec<CandidateExportExecuteRequest>>>,
        backup_entries: Arc<Mutex<Vec<(Uuid, String)>>>,
        restore_entries: Arc<Mutex<Vec<(Uuid, Uuid, String)>>>,
    }

    #[async_trait]
    impl CandidateWriteQueue for StubQueue {
        async fn enqueue_export_runtime(
            &self,
            request: &CandidateExportExecuteRequest,
        ) -> Result<(), CandidateWriteError> {
            self.export_entries.lock().unwrap().push(request.clone());
            Ok(())
        }

        async fn enqueue_backup_runtime(
            &self,
            request: &CandidateBackupExecuteRequest,
        ) -> Result<(), CandidateWriteError> {
            self.backup_entries
                .lock()
                .unwrap()
                .push((request.job_id, request.target_date.clone()));
            Ok(())
        }

        async fn enqueue_restore_runtime(
            &self,
            request: &CandidateRestoreStartRequest,
            job_id: Uuid,
        ) -> Result<(), CandidateWriteError> {
            self.restore_entries.lock().unwrap().push((
                request.user_id,
                job_id,
                request.filename.clone(),
            ));
            Ok(())
        }
    }

    fn sample_plan(_with_writeback: bool) -> ChatStreamWritePlan {
        ChatStreamWritePlan {
            assistant_message_id: Uuid::new_v4(),
            token_usage: TokenUsageLedgerWrite {
                user_id: Uuid::new_v4(),
                conversation_id: Some(Uuid::new_v4()),
                model_preset_id: None,
                provider: "fake".to_string(),
                model: "fake-model".to_string(),
                task_type: "main_chat".to_string(),
                prompt_tokens: 12,
                cache_write_prompt_tokens: 0,
                cache_read_prompt_tokens: 0,
                completion_tokens: 6,
                total_tokens: 18,
                estimated_cost: 0.0,
            },
        }
    }

    #[tokio::test]
    async fn candidate_write_mode_allows_message_start_and_finalize() {
        let repo = StubRepository::default();
        let queue = StubQueue::default();
        let service = CandidateWriteService::new(RuntimeMode::CandidateWrite, repo.clone(), queue);

        let start = service
            .create_message_start(&CandidateMessageStartRequest {
                conversation_id: Uuid::new_v4(),
                parent_id: Uuid::new_v4(),
                message_id: None,
            })
            .await
            .expect("message start should succeed");
        assert_eq!(start.role, "assistant");

        let response = service
            .finalize_chat_message(&CandidateChatFinalizeRequest {
                assistant_message_id: start.message_id,
                final_content: "hello".to_string(),
                thinking: Some("step 1".to_string()),
                metadata: None,
                plan: sample_plan(true),
            })
            .await
            .expect("finalize should succeed");
        assert_eq!(response.token_usage_event.total_tokens, 18);
    }

    #[tokio::test]
    async fn candidate_write_mode_allows_message_cancel() {
        let repo = StubRepository::default();
        let service = CandidateWriteService::new(
            RuntimeMode::CandidateWrite,
            repo.clone(),
            StubQueue::default(),
        );
        let assistant_message_id = Uuid::new_v4();
        let parent_message_id = Uuid::new_v4();
        let restore_message_id = Uuid::new_v4();

        let response = service
            .cancel_chat_message(&CandidateMessageCancelRequest {
                assistant_message_id,
                conversation_id: Uuid::new_v4(),
                parent_message_id,
                partial_content: String::new(),
                thinking: None,
                restore_message_id: Some(restore_message_id),
            })
            .await
            .expect("message cancel should succeed");

        assert_eq!(response.assistant_message_id, assistant_message_id);
        assert_eq!(response.outcome, CandidateMessageCancelOutcome::SoftDeleted);
        assert_eq!(response.restored_message_id, Some(restore_message_id));
        assert!(
            repo.records
                .lock()
                .unwrap()
                .iter()
                .any(|entry| entry == "cancel")
        );
    }

    #[tokio::test]
    async fn shadow_mode_rejects_candidate_writes() {
        let service = CandidateWriteService::new(
            RuntimeMode::Shadow,
            StubRepository::default(),
            StubQueue::default(),
        );
        let err = service
            .record_token_usage(&sample_plan(false))
            .await
            .expect_err("shadow mode should reject writes");
        assert!(err.to_string().contains("ownership gate violation"));
    }

    #[tokio::test]
    async fn start_backup_runtime_enqueues_backup_job() {
        let queue = StubQueue::default();
        let service = CandidateWriteService::new(
            RuntimeMode::CandidateWrite,
            StubRepository::default(),
            queue.clone(),
        );
        let user_id = Uuid::new_v4();
        let target_date = "2026-04-15".to_string();

        let response = service
            .start_backup_runtime(&CandidateBackupStartRequest {
                user_id,
                target_date: target_date.clone(),
            })
            .await
            .expect("backup start should succeed");

        assert_eq!(response.status, "pending");
        assert_eq!(response.target_date, target_date);
        let queued = queue.backup_entries.lock().unwrap();
        assert_eq!(queued.len(), 1);
        assert_eq!(queued[0].0.to_string(), response.job_id);
        assert_eq!(queued[0].1, response.target_date);
    }

    #[tokio::test]
    async fn candidate_write_mode_executes_backup_runtime_via_repo() {
        let repo = StubRepository::default();
        let service = CandidateWriteService::new(
            RuntimeMode::CandidateWrite,
            repo.clone(),
            StubQueue::default(),
        );
        let request = CandidateBackupExecuteRequest {
            user_id: Uuid::new_v4(),
            job_id: Uuid::new_v4(),
            target_date: "2026-04-15".to_string(),
        };

        let response = service
            .execute_backup_runtime(&request, "/tmp/blackbox-backup-storage")
            .await
            .expect("backup execute should succeed");

        assert_eq!(response.job_id, request.job_id.to_string());
        assert_eq!(response.status, "completed");
        assert_eq!(response.filename, Some("2026-04-15.tar.gz".to_string()));
        assert_eq!(response.size_bytes, Some(256));
        assert_eq!(response.cleaned_backups, Some(1));
        assert!(repo.records.lock().unwrap().iter().any(|entry| {
            entry
                == &format!(
                    "backup_execute:{}:{}:/tmp/blackbox-backup-storage",
                    request.job_id, request.target_date
                )
        }));
    }

    #[tokio::test]
    async fn read_only_parity_blocks_backup_runtime_execution() {
        let service = CandidateWriteService::new(
            RuntimeMode::ReadOnlyParity,
            StubRepository::default(),
            StubQueue::default(),
        );
        let err = service
            .execute_backup_runtime(
                &CandidateBackupExecuteRequest {
                    user_id: Uuid::new_v4(),
                    job_id: Uuid::new_v4(),
                    target_date: "2026-04-15".to_string(),
                },
                "/tmp/blackbox-backup-storage",
            )
            .await
            .expect_err("read-only parity should reject backup execution");

        match err {
            CandidateWriteError::OwnershipGate(detail) => {
                assert!(detail.contains("backup artifact worker"));
            }
            other => panic!("unexpected error: {other}"),
        }
    }

    #[tokio::test]
    async fn start_export_runtime_enqueues_export_job() {
        let queue = StubQueue::default();
        let service = CandidateWriteService::new(
            RuntimeMode::CandidateWrite,
            StubRepository::default(),
            queue.clone(),
        );
        let user_id = Uuid::new_v4();

        let response = service
            .start_export_runtime(&CandidateExportStartRequest { user_id })
            .await
            .expect("export start should succeed");

        assert_eq!(response.status, "pending");
        assert_eq!(response.message, EXPORT_START_MESSAGE);
        let queued = queue.export_entries.lock().unwrap();
        assert_eq!(queued.len(), 1);
        assert_eq!(queued[0].user_id, user_id);
        assert_eq!(queued[0].job_id.to_string(), response.job_id);
    }

    #[tokio::test]
    async fn export_runtime_traces_start_queue_and_execute_for_same_artifact() {
        let repo = StubRepository::default();
        let queue = StubQueue::default();
        let service =
            CandidateWriteService::new(RuntimeMode::CandidateWrite, repo.clone(), queue.clone());
        let user_id = Uuid::new_v4();

        let start_response = service
            .start_export_runtime(&CandidateExportStartRequest { user_id })
            .await
            .expect("export start should succeed");
        let queued_request = {
            let queued = queue.export_entries.lock().unwrap();
            assert_eq!(queued.len(), 1);
            queued[0].clone()
        };

        assert_eq!(queued_request.user_id, user_id);
        assert_eq!(queued_request.job_id.to_string(), start_response.job_id);

        let execute_response = service
            .execute_export_runtime(&queued_request, "/tmp/blackbox-export-storage")
            .await
            .expect("export execute should succeed");

        assert_eq!(execute_response.job_id, start_response.job_id);
        assert_eq!(
            execute_response.filename,
            Some(format!("{}.tar.gz", start_response.job_id))
        );
        let records = repo.records.lock().unwrap().clone();
        assert!(
            records
                .iter()
                .any(|entry| entry == &format!("export_start:{user_id}"))
        );
        assert!(records.iter().any(|entry| {
            entry
                == &format!(
                    "export_execute:{}:{}:/tmp/blackbox-export-storage",
                    queued_request.user_id, queued_request.job_id
                )
        }));
    }

    #[tokio::test]
    async fn start_restore_runtime_enqueues_python_restore_job() {
        let queue = StubQueue::default();
        let service = CandidateWriteService::new(
            RuntimeMode::CandidateWrite,
            StubRepository::default(),
            queue.clone(),
        );
        let user_id = Uuid::new_v4();
        let filename = "2026-04-15.tar.gz".to_string();

        let response = service
            .start_restore_runtime(&CandidateRestoreStartRequest {
                user_id,
                filename: filename.clone(),
            })
            .await
            .expect("restore start should succeed");

        assert_eq!(response.status, "pending");
        assert_eq!(response.message, RESTORE_START_MESSAGE);
        let queued = queue.restore_entries.lock().unwrap();
        let job_id = Uuid::parse_str(&response.job_id).expect("response job id should be uuid");
        assert_eq!(queued.as_slice(), &[(user_id, job_id, filename)]);
    }

    #[tokio::test]
    async fn start_restore_runtime_rejects_invalid_archive_filenames_before_job_or_enqueue() {
        let repo = StubRepository::default();
        let queue = StubQueue::default();
        let service =
            CandidateWriteService::new(RuntimeMode::CandidateWrite, repo.clone(), queue.clone());
        let user_id = Uuid::new_v4();

        for filename in [
            "",
            "2026-04-15.zip",
            "../2026-04-15.tar.gz",
            "nested/2026-04-15.tar.gz",
            "nested\\2026-04-15.tar.gz",
            " 2026-04-15.tar.gz",
            "2026-04-15.tar.gz ",
        ] {
            let err = service
                .start_restore_runtime(&CandidateRestoreStartRequest {
                    user_id,
                    filename: filename.to_string(),
                })
                .await
                .expect_err("restore start should reject unsafe filenames");

            match err {
                CandidateWriteError::InvalidInput(detail) => {
                    assert_eq!(detail, RESTORE_ARCHIVE_FILENAME_BASENAME_ERROR);
                }
                other => panic!("unexpected error for {filename:?}: {other}"),
            }
            assert!(repo.records.lock().unwrap().is_empty());
            assert!(queue.restore_entries.lock().unwrap().is_empty());
        }
    }

    #[tokio::test]
    async fn candidate_write_mode_executes_export_runtime_via_repo() {
        let repo = StubRepository::default();
        let service = CandidateWriteService::new(
            RuntimeMode::CandidateWrite,
            repo.clone(),
            StubQueue::default(),
        );
        let request = CandidateExportExecuteRequest {
            user_id: Uuid::new_v4(),
            job_id: Uuid::new_v4(),
        };

        let response = service
            .execute_export_runtime(&request, "/tmp/blackbox-export-storage")
            .await
            .expect("export execute should succeed");

        assert_eq!(response.job_id, request.job_id.to_string());
        assert_eq!(response.status, "completed");
        assert_eq!(
            response.filename,
            Some(format!("{}.tar.gz", request.job_id))
        );
        assert_eq!(response.size_bytes, Some(128));
        assert_eq!(response.cleaned_exports, Some(0));
        assert!(repo.records.lock().unwrap().iter().any(|entry| {
            entry
                == &format!(
                    "export_execute:{}:{}:/tmp/blackbox-export-storage",
                    request.user_id, request.job_id
                )
        }));
    }

    #[tokio::test]
    async fn read_only_parity_blocks_export_runtime_execution() {
        let service = CandidateWriteService::new(
            RuntimeMode::ReadOnlyParity,
            StubRepository::default(),
            StubQueue::default(),
        );
        let err = service
            .execute_export_runtime(
                &CandidateExportExecuteRequest {
                    user_id: Uuid::new_v4(),
                    job_id: Uuid::new_v4(),
                },
                "/tmp/blackbox-export-storage",
            )
            .await
            .expect_err("read-only parity should reject export execution");

        match err {
            CandidateWriteError::OwnershipGate(detail) => {
                assert!(detail.contains("export artifact worker"));
            }
            other => panic!("unexpected error: {other}"),
        }
    }

    fn sqlx_repo_without_live_connection() -> SqlxCandidateWriteRepository {
        SqlxCandidateWriteRepository::new_with_hindsight(
            sqlx::postgres::PgPoolOptions::new()
                .connect_lazy("postgresql://blackbox:blackbox@localhost:5432/blackbox")
                .expect("lazy pool"),
            Arc::new(
                crate::hindsight::HttpHindsightClient::new(
                    crate::hindsight::DEFAULT_HINDSIGHT_API_URL,
                )
                .expect("test Hindsight URL"),
            ),
        )
    }

    #[tokio::test]
    async fn write_export_archive_packs_data_json_and_upload_files() {
        use std::io::Read as _;

        let repo = sqlx_repo_without_live_connection();
        let character_id = Uuid::new_v4();
        let temp_dir =
            std::env::temp_dir().join(format!("blackbox-export-archive-{}", Uuid::new_v4()));
        let uploads_root = temp_dir.join("uploads-root");
        let nested_upload = uploads_root.join("nested").join("image.txt");
        std::fs::create_dir_all(nested_upload.parent().expect("parent"))
            .expect("upload dir should exist");
        std::fs::write(&nested_upload, b"upload-bytes").expect("upload should be written");

        let archive_path = temp_dir.join("exports").join("sample.tar.gz");
        let archive_data = ExportArchiveData {
            payload: json!({
                "user": {"id": "user-1"},
                "conversations": [{"id": "conversation-1"}],
            }),
            uploads_root: uploads_root.clone(),
            hindsight_banks: vec![HindsightBankArchive {
                character_id,
                archive_path: format!("hindsight/banks/{character_id}.zip"),
                archive: b"hindsight-bank-archive".to_vec(),
            }],
        };

        let size = repo
            .write_export_archive(&archive_path, &archive_data)
            .await
            .expect("archive write should succeed");

        assert_eq!(
            size,
            std::fs::metadata(&archive_path).expect("metadata").len()
        );

        let file = std::fs::File::open(&archive_path).expect("archive file should exist");
        let decoder = flate2::read::GzDecoder::new(file);
        let mut archive = tar::Archive::new(decoder);
        let mut entry_names = Vec::new();
        let mut data_json = None;
        let mut upload_bytes = None;
        let mut hindsight_archive = None;

        for entry in archive.entries().expect("entries") {
            let mut entry = entry.expect("entry");
            let path = entry.path().expect("path").to_string_lossy().to_string();
            if path == "data.json" {
                let mut body = String::new();
                entry
                    .read_to_string(&mut body)
                    .expect("data json should read");
                data_json = Some(body);
            }
            if path == "uploads/nested/image.txt" {
                let mut body = Vec::new();
                entry
                    .read_to_end(&mut body)
                    .expect("upload bytes should read");
                upload_bytes = Some(body);
            }
            if path == format!("hindsight/banks/{character_id}.zip") {
                let mut body = Vec::new();
                entry
                    .read_to_end(&mut body)
                    .expect("Hindsight archive bytes should read");
                hindsight_archive = Some(body);
            }
            entry_names.push(path);
        }

        assert!(entry_names.iter().any(|name| name == "data.json"));
        assert!(
            entry_names
                .iter()
                .any(|name| name == "uploads/nested/image.txt")
        );
        assert!(
            entry_names
                .iter()
                .any(|name| name == "hindsight/manifest.json")
        );
        assert!(
            entry_names
                .iter()
                .any(|name| { name == &format!("hindsight/banks/{character_id}.zip") })
        );
        assert_eq!(
            serde_json::from_str::<Value>(&data_json.expect("data.json payload")).expect("json"),
            archive_data.payload,
        );
        assert_eq!(upload_bytes.expect("upload body"), b"upload-bytes");
        assert_eq!(
            hindsight_archive.expect("Hindsight archive"),
            b"hindsight-bank-archive"
        );

        let restored = read_restore_archive_payload(&archive_path)
            .expect("archive should round-trip through restore reader");
        assert_eq!(restored.hindsight_bank_archives.len(), 1);
        assert_eq!(
            restored.hindsight_bank_archives[0].character_id,
            character_id
        );
        assert_eq!(
            restored.hindsight_bank_archives[0].archive,
            b"hindsight-bank-archive"
        );

        let _ = std::fs::remove_dir_all(&temp_dir);
    }

    #[tokio::test]
    #[cfg(unix)]
    async fn write_export_archive_rejects_symlinked_output_leaf() {
        let repo = sqlx_repo_without_live_connection();
        let temp_dir = std::env::temp_dir().join(format!(
            "blackbox-export-archive-output-symlink-{}",
            Uuid::new_v4()
        ));
        let outside_dir = std::env::temp_dir().join(format!(
            "blackbox-export-archive-output-symlink-target-{}",
            Uuid::new_v4()
        ));
        let export_dir = temp_dir.join("exports");
        std::fs::create_dir_all(&export_dir).expect("export dir should exist");
        std::fs::create_dir_all(&outside_dir).expect("outside dir should exist");
        let outside_archive = outside_dir.join("outside.tar.gz");
        std::fs::write(&outside_archive, b"do-not-truncate")
            .expect("outside archive should be written");
        let archive_path = export_dir.join("sample.tar.gz");
        std::os::unix::fs::symlink(&outside_archive, &archive_path)
            .expect("archive output symlink should be creatable");
        let archive_data = ExportArchiveData {
            payload: json!({"user": {"id": "user-1"}}),
            uploads_root: temp_dir.join("missing-uploads-root"),
            hindsight_banks: vec![],
        };

        let err = repo
            .write_export_archive(&archive_path, &archive_data)
            .await
            .expect_err("symlinked archive output leaf should be rejected");

        match err {
            CandidateWriteError::ArchivePath(message) => {
                assert_eq!(message, "archive output path must not be a symlink");
            }
            other => panic!("unexpected error: {other}"),
        }
        assert_eq!(
            std::fs::read(&outside_archive).expect("outside archive should remain readable"),
            b"do-not-truncate",
            "archive writer must not truncate symlink targets"
        );
        assert!(
            std::fs::symlink_metadata(&archive_path)
                .expect("symlink metadata should remain")
                .file_type()
                .is_symlink(),
            "archive writer must not replace symlinked output leaves"
        );

        let _ = std::fs::remove_dir_all(&temp_dir);
        let _ = std::fs::remove_dir_all(&outside_dir);
    }

    #[tokio::test]
    #[cfg(unix)]
    async fn write_export_archive_rejects_symlinked_output_parent() {
        let repo = sqlx_repo_without_live_connection();
        let temp_dir = std::env::temp_dir().join(format!(
            "blackbox-export-archive-output-parent-symlink-{}",
            Uuid::new_v4()
        ));
        let outside_dir = std::env::temp_dir().join(format!(
            "blackbox-export-archive-output-parent-symlink-target-{}",
            Uuid::new_v4()
        ));
        std::fs::create_dir_all(&temp_dir).expect("temp dir should exist");
        std::fs::create_dir_all(&outside_dir).expect("outside dir should exist");
        let export_parent = temp_dir.join("exports");
        std::os::unix::fs::symlink(&outside_dir, &export_parent)
            .expect("archive output parent symlink should be creatable");
        let archive_path = export_parent.join("sample.tar.gz");
        let archive_data = ExportArchiveData {
            payload: json!({"user": {"id": "user-1"}}),
            uploads_root: temp_dir.join("missing-uploads-root"),
            hindsight_banks: vec![],
        };

        let err = repo
            .write_export_archive(&archive_path, &archive_data)
            .await
            .expect_err("symlinked archive output parent should be rejected");

        match err {
            CandidateWriteError::ArchivePath(message) => {
                assert_eq!(message, "archive output parent must not be a symlink");
            }
            other => panic!("unexpected error: {other}"),
        }
        assert!(
            std::fs::symlink_metadata(&export_parent)
                .expect("symlink metadata should remain")
                .file_type()
                .is_symlink(),
            "archive writer must not replace symlinked output parents"
        );
        assert!(
            !outside_dir.join("sample.tar.gz").exists(),
            "archive writer must not create files behind symlinked output parents"
        );

        let _ = std::fs::remove_dir_all(&temp_dir);
        let _ = std::fs::remove_dir_all(&outside_dir);
    }

    #[tokio::test]
    #[cfg(unix)]
    async fn write_export_archive_skips_symlinked_upload_leaf() {
        use std::io::Read as _;

        let repo = sqlx_repo_without_live_connection();
        let temp_dir = std::env::temp_dir().join(format!(
            "blackbox-export-archive-symlink-leaf-{}",
            Uuid::new_v4()
        ));
        let outside_dir = std::env::temp_dir().join(format!(
            "blackbox-export-archive-symlink-leaf-target-{}",
            Uuid::new_v4()
        ));
        let uploads_root = temp_dir.join("uploads-root");
        std::fs::create_dir_all(&uploads_root).expect("uploads root should exist");
        std::fs::create_dir_all(&outside_dir).expect("outside dir should exist");
        let outside_upload = outside_dir.join("outside.txt");
        std::fs::write(&outside_upload, b"outside-upload")
            .expect("outside upload should be written");
        let symlink_upload = uploads_root.join("linked.txt");
        std::os::unix::fs::symlink(&outside_upload, &symlink_upload)
            .expect("upload symlink should be creatable");
        let regular_upload = uploads_root.join("regular.txt");
        std::fs::write(&regular_upload, b"regular-upload")
            .expect("regular upload should be written");

        let archive_path = temp_dir.join("exports").join("sample.tar.gz");
        let archive_data = ExportArchiveData {
            payload: json!({"user": {"id": "user-1"}}),
            uploads_root: uploads_root.clone(),
            hindsight_banks: vec![],
        };

        repo.write_export_archive(&archive_path, &archive_data)
            .await
            .expect("archive write should succeed");

        let file = std::fs::File::open(&archive_path).expect("archive file should exist");
        let decoder = flate2::read::GzDecoder::new(file);
        let mut archive = tar::Archive::new(decoder);
        let mut entry_names = Vec::new();
        let mut regular_bytes = None;

        for entry in archive.entries().expect("entries") {
            let mut entry = entry.expect("entry");
            let path = entry.path().expect("path").to_string_lossy().to_string();
            if path == "uploads/regular.txt" {
                let mut body = Vec::new();
                entry
                    .read_to_end(&mut body)
                    .expect("regular upload bytes should read");
                regular_bytes = Some(body);
            }
            entry_names.push(path);
        }

        assert!(entry_names.iter().any(|name| name == "data.json"));
        assert!(entry_names.iter().any(|name| name == "uploads/regular.txt"));
        assert!(!entry_names.iter().any(|name| name == "uploads/linked.txt"));
        assert_eq!(
            regular_bytes.expect("regular upload body"),
            b"regular-upload"
        );
        assert!(outside_upload.exists());
        assert!(
            std::fs::symlink_metadata(&symlink_upload)
                .expect("symlink metadata should remain")
                .file_type()
                .is_symlink(),
            "archive writer must not replace or follow symlinked upload leaves"
        );

        let _ = std::fs::remove_dir_all(&temp_dir);
        let _ = std::fs::remove_dir_all(&outside_dir);
    }

    #[tokio::test]
    #[cfg(unix)]
    async fn write_export_archive_skips_symlinked_uploads_root() {
        let repo = sqlx_repo_without_live_connection();
        let temp_dir = std::env::temp_dir().join(format!(
            "blackbox-export-archive-symlink-root-{}",
            Uuid::new_v4()
        ));
        let outside_dir = std::env::temp_dir().join(format!(
            "blackbox-export-archive-symlink-root-target-{}",
            Uuid::new_v4()
        ));
        std::fs::create_dir_all(&temp_dir).expect("temp dir should exist");
        std::fs::create_dir_all(&outside_dir).expect("outside dir should exist");
        let outside_upload = outside_dir.join("outside.txt");
        std::fs::write(&outside_upload, b"outside-upload")
            .expect("outside upload should be written");
        let uploads_root = temp_dir.join("uploads-root");
        std::os::unix::fs::symlink(&outside_dir, &uploads_root)
            .expect("uploads root symlink should be creatable");

        let archive_path = temp_dir.join("exports").join("sample.tar.gz");
        let archive_data = ExportArchiveData {
            payload: json!({"user": {"id": "user-1"}}),
            uploads_root: uploads_root.clone(),
            hindsight_banks: vec![],
        };

        repo.write_export_archive(&archive_path, &archive_data)
            .await
            .expect("archive write should succeed");

        let file = std::fs::File::open(&archive_path).expect("archive file should exist");
        let decoder = flate2::read::GzDecoder::new(file);
        let mut archive = tar::Archive::new(decoder);
        let entry_names = archive
            .entries()
            .expect("entries")
            .map(|entry| {
                entry
                    .expect("entry")
                    .path()
                    .expect("path")
                    .to_string_lossy()
                    .to_string()
            })
            .collect::<Vec<_>>();

        assert_eq!(
            entry_names,
            vec![
                "data.json".to_string(),
                "hindsight/manifest.json".to_string()
            ]
        );
        assert!(outside_upload.exists());
        assert!(
            std::fs::symlink_metadata(&uploads_root)
                .expect("symlink metadata should remain")
                .file_type()
                .is_symlink(),
            "archive writer must not replace or follow symlinked upload roots"
        );

        let _ = std::fs::remove_dir_all(&temp_dir);
        let _ = std::fs::remove_dir_all(&outside_dir);
    }

    #[tokio::test]
    #[cfg(unix)]
    async fn write_export_archive_rejects_symlinked_uploads_root_parent() {
        let repo = sqlx_repo_without_live_connection();
        let temp_dir = std::env::temp_dir().join(format!(
            "blackbox-export-archive-uploads-parent-symlink-{}",
            Uuid::new_v4()
        ));
        let outside_dir = std::env::temp_dir().join(format!(
            "blackbox-export-archive-uploads-parent-symlink-target-{}",
            Uuid::new_v4()
        ));
        std::fs::create_dir_all(&temp_dir).expect("temp dir should exist");
        std::fs::create_dir_all(&outside_dir).expect("outside dir should exist");
        let uploads_parent = temp_dir.join("uploads-parent");
        std::os::unix::fs::symlink(&outside_dir, &uploads_parent)
            .expect("uploads parent symlink should be creatable");
        let uploads_root = uploads_parent.join("uploads-root");
        let outside_upload = outside_dir.join("outside.txt");
        std::fs::write(&outside_upload, b"outside-upload")
            .expect("outside upload should be writable");

        let archive_path = temp_dir.join("exports").join("sample.tar.gz");
        let archive_data = ExportArchiveData {
            payload: json!({"user": {"id": "user-1"}}),
            uploads_root: uploads_root.clone(),
            hindsight_banks: vec![],
        };

        let err = repo
            .write_export_archive(&archive_path, &archive_data)
            .await
            .expect_err("symlinked uploads root parent should be rejected");

        match err {
            CandidateWriteError::ArchivePath(message) => {
                assert_eq!(message, "archive uploads root parent must not be a symlink");
            }
            other => panic!("unexpected error: {other}"),
        }
        assert!(
            std::fs::symlink_metadata(&uploads_parent)
                .expect("symlink metadata should remain")
                .file_type()
                .is_symlink(),
            "archive writer must not replace a symlinked uploads parent"
        );
        assert!(outside_upload.exists());
        assert!(!archive_path.exists());

        let _ = std::fs::remove_dir_all(&temp_dir);
        let _ = std::fs::remove_dir_all(&outside_dir);
    }

    #[test]
    fn restore_backup_archive_is_regular_file_no_follow_reports_regular_file_only() {
        let root = std::env::temp_dir().join(format!(
            "blackbox-restore-backup-archive-exists-{}",
            Uuid::new_v4()
        ));
        std::fs::create_dir_all(&root).expect("temp root should exist");
        let regular = root.join("2026-04-15.tar.gz");
        std::fs::write(&regular, b"backup-archive").expect("archive should be written");
        let directory = root.join("directory.tar.gz");
        std::fs::create_dir_all(&directory).expect("directory-shaped archive should exist");

        assert!(restore_backup_archive_is_regular_file_no_follow(&regular));
        assert!(!restore_backup_archive_is_regular_file_no_follow(
            &directory
        ));
        assert!(!restore_backup_archive_is_regular_file_no_follow(
            &root.join("missing.tar.gz")
        ));

        let _ = std::fs::remove_dir_all(&root);
    }

    #[test]
    #[cfg(unix)]
    fn restore_backup_archive_is_regular_file_no_follow_rejects_symlinked_leaf() {
        let root = std::env::temp_dir().join(format!(
            "blackbox-restore-backup-archive-symlink-{}",
            Uuid::new_v4()
        ));
        let outside_dir = std::env::temp_dir().join(format!(
            "blackbox-restore-backup-archive-symlink-target-{}",
            Uuid::new_v4()
        ));
        std::fs::create_dir_all(&root).expect("temp root should exist");
        std::fs::create_dir_all(&outside_dir).expect("outside dir should exist");
        let outside_archive = outside_dir.join("outside.tar.gz");
        std::fs::write(&outside_archive, b"outside-archive")
            .expect("outside archive should be written");
        let symlink_archive = root.join("2026-04-15.tar.gz");
        std::os::unix::fs::symlink(&outside_archive, &symlink_archive)
            .expect("archive symlink should be creatable");

        assert!(!restore_backup_archive_is_regular_file_no_follow(
            &symlink_archive
        ));
        assert!(outside_archive.exists());
        assert!(
            std::fs::symlink_metadata(&symlink_archive)
                .expect("symlink metadata should remain")
                .file_type()
                .is_symlink(),
            "restore archive guard must not replace or follow symlinked backup leaves"
        );

        let _ = std::fs::remove_dir_all(&root);
        let _ = std::fs::remove_dir_all(&outside_dir);
    }

    #[test]
    #[cfg(unix)]
    fn restore_backup_archive_in_scope_rejects_symlinked_backup_parent() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-restore-backup-parent-symlink-{}",
            Uuid::new_v4()
        ));
        let outside_dir = std::env::temp_dir().join(format!(
            "blackbox-restore-backup-parent-symlink-target-{}",
            Uuid::new_v4()
        ));
        let user_id = Uuid::new_v4();
        let filename = "2026-04-15.tar.gz";
        let outside_backup_dir = outside_dir.join(user_id.to_string());
        std::fs::create_dir_all(&storage_root).expect("storage root should exist");
        std::fs::create_dir_all(&outside_backup_dir).expect("outside backup dir should exist");
        let outside_archive = outside_backup_dir.join(filename);
        std::fs::write(&outside_archive, b"outside-archive")
            .expect("outside archive should be written");
        let backup_parent = storage_root.join("backups");
        std::os::unix::fs::symlink(&outside_dir, &backup_parent)
            .expect("backup parent symlink should be creatable");
        let archive_path = backup_parent.join(user_id.to_string()).join(filename);

        assert!(
            restore_backup_archive_is_regular_file_no_follow(&archive_path),
            "old leaf-only guard demonstrates the parent traversal gap"
        );
        assert!(
            !restore_backup_archive_in_scope_is_regular_file_no_follow(
                &storage_root,
                user_id,
                &archive_path,
            ),
            "restore archive guard must reject symlinked backup parents"
        );
        assert!(
            std::fs::symlink_metadata(&backup_parent)
                .expect("backup parent symlink should remain")
                .file_type()
                .is_symlink(),
            "restore archive guard must not replace or follow symlinked backup parents"
        );
        assert!(outside_archive.exists());

        let _ = std::fs::remove_dir_all(&storage_root);
        let _ = std::fs::remove_dir_all(&outside_dir);
    }

    #[test]
    #[cfg(unix)]
    fn restore_backup_archive_in_scope_rejects_symlinked_user_backup_dir() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-restore-backup-user-symlink-{}",
            Uuid::new_v4()
        ));
        let outside_dir = std::env::temp_dir().join(format!(
            "blackbox-restore-backup-user-symlink-target-{}",
            Uuid::new_v4()
        ));
        let user_id = Uuid::new_v4();
        let filename = "2026-04-15.tar.gz";
        let backup_parent = storage_root.join("backups");
        let user_backup_dir = backup_parent.join(user_id.to_string());
        std::fs::create_dir_all(&backup_parent).expect("backup parent should exist");
        std::fs::create_dir_all(&outside_dir).expect("outside backup dir should exist");
        let outside_archive = outside_dir.join(filename);
        std::fs::write(&outside_archive, b"outside-archive")
            .expect("outside archive should be written");
        std::os::unix::fs::symlink(&outside_dir, &user_backup_dir)
            .expect("user backup dir symlink should be creatable");
        let archive_path = user_backup_dir.join(filename);

        assert!(
            restore_backup_archive_is_regular_file_no_follow(&archive_path),
            "old leaf-only guard demonstrates the user-dir traversal gap"
        );
        assert!(
            !restore_backup_archive_in_scope_is_regular_file_no_follow(
                &storage_root,
                user_id,
                &archive_path,
            ),
            "restore archive guard must reject symlinked user backup dirs"
        );
        assert!(
            std::fs::symlink_metadata(&user_backup_dir)
                .expect("user backup dir symlink should remain")
                .file_type()
                .is_symlink(),
            "restore archive guard must not replace or follow symlinked user backup dirs"
        );
        assert!(outside_archive.exists());

        let _ = std::fs::remove_dir_all(&storage_root);
        let _ = std::fs::remove_dir_all(&outside_dir);
    }

    #[test]
    fn backup_execute_payload_uses_rust_worker_task_name() {
        let request = CandidateBackupExecuteRequest {
            user_id: Uuid::new_v4(),
            job_id: Uuid::new_v4(),
            target_date: "2026-04-15".to_string(),
        };

        let payload = build_backup_execute_payload(&request);

        assert_eq!(payload["task_name"], BACKUP_EXECUTE_TASK_NAME);
        assert_eq!(payload["kwargs"]["user_id"], request.user_id.to_string());
        assert_eq!(payload["kwargs"]["job_id"], request.job_id.to_string());
        assert_eq!(payload["kwargs"]["target_date"], request.target_date);
        assert_eq!(payload["attempts"], 0);
        assert_eq!(payload["max_attempts"], ARTIFACT_WORKER_MAX_ATTEMPTS);
        assert!(payload["last_error"].is_null());
    }

    #[test]
    fn redis_list_queue_names_reject_empty_or_noncanonical_values() {
        let empty_error = validate_redis_list_queue_name("   ", "backup artifact")
            .expect_err("blank list queue name should be rejected");
        match empty_error {
            CandidateWriteError::InvalidInput(message) => {
                assert!(message.contains("backup artifact Redis queue name"));
                assert!(message.contains("must not be empty"));
            }
            other => panic!("unexpected error: {other:?}"),
        }

        let whitespace_error =
            validate_redis_list_queue_name(" backup-artifact ", "backup artifact")
                .expect_err("list queue name with surrounding whitespace should be rejected");
        match whitespace_error {
            CandidateWriteError::InvalidInput(message) => {
                assert!(message.contains("backup artifact Redis queue name"));
                assert!(message.contains("surrounding whitespace"));
            }
            other => panic!("unexpected error: {other:?}"),
        }

        validate_redis_list_queue_name("backup-artifact", "backup artifact")
            .expect("canonical list queue name should pass");
    }

    #[test]
    fn candidate_write_queue_validates_configured_list_names_before_redis_io() {
        let error = match RedisCandidateWriteQueue::new(
            "redis://127.0.0.1/",
            RedisCandidateWriteQueueNames {
                task_queue_name: "taskiq".to_string(),
                export_queue_name: "export".to_string(),
                backup_queue_name: "backup".to_string(),
                restore_queue_name: " restore ".to_string(),
            },
            false,
        ) {
            Ok(_) => panic!("candidate queue name with whitespace should be rejected"),
            Err(error) => error,
        };
        match error {
            CandidateWriteError::InvalidInput(message) => {
                assert!(message.contains("restore Redis queue name"));
                assert!(message.contains("surrounding whitespace"));
            }
            other => panic!("unexpected error: {other:?}"),
        }
    }

    #[test]
    fn artifact_worker_queue_names_include_processing_deadline_and_dead_letter_lanes() {
        assert_eq!(ARTIFACT_WORKER_PROCESSING_SUFFIX, "-processing");
        assert_eq!(
            ARTIFACT_WORKER_PROCESSING_DEADLINE_SUFFIX,
            "-processing-deadline"
        );
        assert_eq!(ARTIFACT_WORKER_DEAD_LETTER_SUFFIX, "-dead-letter");
        assert_eq!(ARTIFACT_WORKER_VISIBILITY_TIMEOUT_MS, 300_000);
        assert_eq!(
            artifact_worker_processing_deadline_epoch_ms(1_700_000_000_000),
            1_700_000_300_000
        );
        assert_eq!(
            format!(
                "{}{}",
                DEFAULT_BACKUP_QUEUE_NAME, ARTIFACT_WORKER_PROCESSING_SUFFIX
            ),
            "rust-backup-artifact-processing"
        );
        assert_eq!(
            format!(
                "{}{}",
                DEFAULT_BACKUP_QUEUE_NAME, ARTIFACT_WORKER_PROCESSING_DEADLINE_SUFFIX
            ),
            "rust-backup-artifact-processing-deadline"
        );
        assert_eq!(
            format!(
                "{}{}",
                DEFAULT_BACKUP_QUEUE_NAME, ARTIFACT_WORKER_DEAD_LETTER_SUFFIX
            ),
            "rust-backup-artifact-dead-letter"
        );

        let queue = RedisBackupWorkerQueue::new(
            "redis://127.0.0.1/",
            DEFAULT_BACKUP_QUEUE_NAME.to_string(),
        )
        .expect("queue names should build without connecting");
        assert_eq!(queue.queue_name, "rust-backup-artifact");
        assert_eq!(
            queue.processing_queue_name,
            "rust-backup-artifact-processing"
        );
        assert_eq!(
            queue.processing_deadline_set_name,
            "rust-backup-artifact-processing-deadline"
        );
        assert_eq!(
            queue.dead_letter_queue_name,
            "rust-backup-artifact-dead-letter"
        );
    }

    #[test]
    fn artifact_worker_queues_reject_noncanonical_or_duplicate_names() {
        let whitespace_error = match RedisBackupWorkerQueue::new(
            "redis://127.0.0.1/",
            " rust-backup-artifact ".to_string(),
        ) {
            Ok(_) => panic!("backup queue name with surrounding whitespace should be rejected"),
            Err(error) => error,
        };
        match whitespace_error {
            CandidateWriteError::InvalidInput(message) => {
                assert!(message.contains("backup artifact worker queue names"));
                assert!(message.contains("surrounding whitespace"));
            }
            other => panic!("unexpected error: {other:?}"),
        }

        let duplicate_names = RedisReliableQueueNames {
            ready_queue_name: "rust-export-artifact".to_string(),
            processing_queue_name: "rust-export-artifact-processing".to_string(),
            processing_deadline_set_name: "rust-export-artifact-processing-deadline".to_string(),
            dead_letter_queue_name: "rust-export-artifact".to_string(),
        };
        let duplicate_error = validate_artifact_worker_queue_names(&duplicate_names, "export")
            .expect_err("duplicate ready/dead-letter names should be rejected");
        match duplicate_error {
            CandidateWriteError::InvalidInput(message) => {
                assert!(message.contains("export artifact worker queue names"));
                assert!(message.contains("distinct"));
            }
            other => panic!("unexpected error: {other:?}"),
        }
    }

    #[test]
    fn error_log_cleanup_worker_queue_names_include_processing_deadline_and_dead_letter_lanes() {
        assert_eq!(ERROR_LOG_CLEANUP_VISIBILITY_TIMEOUT_MS, 300_000);
        assert_eq!(
            error_log_cleanup_processing_deadline_epoch_ms(1_700_000_000_000),
            1_700_000_300_000
        );
        assert_eq!(
            format!(
                "{}{}",
                ERROR_LOG_CLEANUP_QUEUE_NAME, ARTIFACT_WORKER_PROCESSING_SUFFIX
            ),
            "rust-maintenance-error-log-cleanup-processing"
        );
        assert_eq!(
            format!(
                "{}{}",
                ERROR_LOG_CLEANUP_QUEUE_NAME, ARTIFACT_WORKER_PROCESSING_DEADLINE_SUFFIX
            ),
            "rust-maintenance-error-log-cleanup-processing-deadline"
        );
        assert_eq!(
            format!(
                "{}{}",
                ERROR_LOG_CLEANUP_QUEUE_NAME, ARTIFACT_WORKER_DEAD_LETTER_SUFFIX
            ),
            ERROR_LOG_CLEANUP_DEAD_LETTER_QUEUE_NAME
        );

        let queue = RedisErrorLogCleanupWorkerQueue::new(
            "redis://127.0.0.1/",
            ERROR_LOG_CLEANUP_QUEUE_NAME.to_string(),
            ERROR_LOG_CLEANUP_DEAD_LETTER_QUEUE_NAME.to_string(),
        )
        .expect("queue names should build without connecting");
        assert_eq!(queue.queue_name, "rust-maintenance-error-log-cleanup");
        assert_eq!(
            queue.processing_queue_name,
            "rust-maintenance-error-log-cleanup-processing"
        );
        assert_eq!(
            queue.processing_deadline_set_name,
            "rust-maintenance-error-log-cleanup-processing-deadline"
        );
        assert_eq!(
            queue.dead_letter_queue_name,
            "rust-maintenance-error-log-cleanup-dead-letter"
        );
    }

    #[test]
    fn error_log_cleanup_worker_queue_rejects_noncanonical_or_duplicate_names() {
        let whitespace_error = match RedisErrorLogCleanupWorkerQueue::new(
            "redis://127.0.0.1/",
            " rust-maintenance-error-log-cleanup ".to_string(),
            ERROR_LOG_CLEANUP_DEAD_LETTER_QUEUE_NAME.to_string(),
        ) {
            Ok(_) => panic!("queue name with surrounding whitespace should be rejected"),
            Err(error) => error,
        };
        match whitespace_error {
            CandidateWriteError::InvalidInput(message) => {
                assert!(message.contains("maintenance error-log cleanup worker queue names"));
                assert!(message.contains("surrounding whitespace"));
            }
            other => panic!("unexpected error: {other:?}"),
        }

        let duplicate_error = match RedisErrorLogCleanupWorkerQueue::new(
            "redis://127.0.0.1/",
            ERROR_LOG_CLEANUP_QUEUE_NAME.to_string(),
            ERROR_LOG_CLEANUP_QUEUE_NAME.to_string(),
        ) {
            Ok(_) => panic!("duplicate ready/dead-letter names should be rejected"),
            Err(error) => error,
        };
        match duplicate_error {
            CandidateWriteError::InvalidInput(message) => {
                assert!(message.contains("maintenance error-log cleanup worker queue names"));
                assert!(message.contains("distinct"));
            }
            other => panic!("unexpected error: {other:?}"),
        }
    }

    #[test]
    fn artifact_worker_processing_removal_scripts_clear_deadline_index() {
        assert!(REMOVE_PROCESSING_ARTIFACT_SCRIPT.contains("LREM"));
        assert!(REMOVE_PROCESSING_ARTIFACT_SCRIPT.contains("ZREM"));
        assert!(REMOVE_PROCESSING_ARTIFACT_SCRIPT.contains("KEYS[2]"));
        assert!(REMOVE_AND_PUSH_PROCESSING_ARTIFACT_SCRIPT.contains("LREM"));
        assert!(REMOVE_AND_PUSH_PROCESSING_ARTIFACT_SCRIPT.contains("ZREM"));
        assert!(REMOVE_AND_PUSH_PROCESSING_ARTIFACT_SCRIPT.contains("KEYS[3]"));
        assert!(REMOVE_AND_PUSH_PROCESSING_ARTIFACT_SCRIPT.contains("LPUSH"));
    }

    #[test]
    fn artifact_worker_expired_requeue_script_uses_deadline_index() {
        assert!(REQUEUE_EXPIRED_PROCESSING_ARTIFACT_SCRIPT.contains("ZRANGEBYSCORE"));
        assert!(REQUEUE_EXPIRED_PROCESSING_ARTIFACT_SCRIPT.contains("LREM"));
        assert!(REQUEUE_EXPIRED_PROCESSING_ARTIFACT_SCRIPT.contains("ZREM"));
        assert!(REQUEUE_EXPIRED_PROCESSING_ARTIFACT_SCRIPT.contains("LPUSH"));
        assert!(REQUEUE_EXPIRED_PROCESSING_ARTIFACT_SCRIPT.contains("ARGV[1]"));
    }

    #[test]
    fn export_execute_payload_uses_rust_worker_task_name() {
        let request = CandidateExportExecuteRequest {
            user_id: Uuid::new_v4(),
            job_id: Uuid::new_v4(),
        };

        let payload = build_export_execute_payload(&request);

        assert_eq!(payload["task_name"], EXPORT_EXECUTE_TASK_NAME);
        assert_eq!(payload["kwargs"]["user_id"], request.user_id.to_string());
        assert_eq!(payload["kwargs"]["job_id"], request.job_id.to_string());
        assert_eq!(payload["attempts"], 0);
        assert_eq!(payload["max_attempts"], ARTIFACT_WORKER_MAX_ATTEMPTS);
        assert!(payload["last_error"].is_null());
    }

    #[test]
    fn restore_execute_payload_targets_rust_restore_task() {
        let request = CandidateRestoreExecuteRequest {
            user_id: Uuid::new_v4(),
            job_id: Uuid::new_v4(),
            filename: "2026-04-15.tar.gz".to_string(),
        };

        let payload = build_restore_execute_payload(&request);

        assert_eq!(payload["task_name"], RESTORE_EXECUTE_TASK_NAME);
        assert_eq!(payload["kwargs"]["user_id"], request.user_id.to_string());
        assert_eq!(payload["kwargs"]["job_id"], request.job_id.to_string());
        assert_eq!(payload["kwargs"]["filename"], request.filename);
        assert_eq!(payload["attempts"], 0);
        assert_eq!(payload["max_attempts"], ARTIFACT_WORKER_MAX_ATTEMPTS);
    }

    #[test]
    fn artifact_worker_envelope_remains_backward_compatible_with_old_payloads() {
        let request = CandidateBackupExecuteRequest {
            user_id: Uuid::new_v4(),
            job_id: Uuid::new_v4(),
            target_date: "2026-04-15".to_string(),
        };
        let legacy_payload = build_queue_payload(
            BACKUP_EXECUTE_TASK_NAME,
            serde_json::to_value(&request).expect("request should serialize"),
        );

        let envelope: QueuedTaskEnvelope<CandidateBackupExecuteRequest> =
            serde_json::from_value(legacy_payload).expect("legacy payload should parse");

        assert_eq!(envelope.kwargs, request);
        assert_eq!(envelope.attempts, 0);
        assert_eq!(envelope.max_attempts, ARTIFACT_WORKER_MAX_ATTEMPTS);
        assert_eq!(envelope.last_error, None);
    }

    #[test]
    fn artifact_worker_lease_preserves_original_processing_payload_for_ack() {
        let request = CandidateExportExecuteRequest {
            user_id: Uuid::new_v4(),
            job_id: Uuid::new_v4(),
        };
        let serialized_processing_payload =
            serde_json::to_string(&build_export_execute_payload(&request))
                .expect("payload should serialize");
        let envelope: QueuedTaskEnvelope<CandidateExportExecuteRequest> =
            serde_json::from_str(&serialized_processing_payload).expect("payload should parse");

        let lease = ArtifactWorkerLease {
            envelope,
            serialized_processing_payload: serialized_processing_payload.clone(),
        };

        assert_eq!(lease.envelope.kwargs, request);
        assert_eq!(
            lease.serialized_processing_payload,
            serialized_processing_payload
        );
        assert!(
            lease
                .serialized_processing_payload
                .contains(EXPORT_EXECUTE_TASK_NAME)
        );
    }

    #[test]
    fn artifact_worker_dequeue_result_preserves_valid_leases() {
        let request = CandidateExportExecuteRequest {
            user_id: Uuid::new_v4(),
            job_id: Uuid::new_v4(),
        };
        let serialized_processing_payload =
            serde_json::to_string(&build_export_execute_payload(&request))
                .expect("payload should serialize");
        let envelope: QueuedTaskEnvelope<CandidateExportExecuteRequest> =
            serde_json::from_str(&serialized_processing_payload).expect("payload should parse");

        let result = ArtifactWorkerDequeue::Lease(ArtifactWorkerLease {
            envelope,
            serialized_processing_payload: serialized_processing_payload.clone(),
        });

        match result {
            ArtifactWorkerDequeue::Lease(lease) => {
                assert_eq!(lease.envelope.kwargs, request);
                assert_eq!(
                    lease.serialized_processing_payload,
                    serialized_processing_payload
                );
            }
            ArtifactWorkerDequeue::Invalid(_) => panic!("valid envelope should be leased"),
        }
    }

    #[test]
    fn invalid_artifact_worker_dead_letter_payload_keeps_raw_payload_and_task_name() {
        let request = CandidateBackupExecuteRequest {
            user_id: Uuid::new_v4(),
            job_id: Uuid::new_v4(),
            target_date: "2026-04-15".to_string(),
        };
        let mut payload = build_backup_execute_payload(&request);
        payload["task_name"] = json!("rust.backup.unexpected");
        let raw_payload = serde_json::to_string(&payload).expect("payload should serialize");
        let invalid = InvalidArtifactWorkerLease {
            serialized_processing_payload: raw_payload.clone(),
            error: "unexpected backup task name: rust.backup.unexpected".to_string(),
        };

        let dead_letter_payload =
            invalid_artifact_worker_dead_letter_payload(&invalid).expect("dead letter payload");
        let dead_letter: InvalidArtifactWorkerDeadLetter =
            serde_json::from_str(&dead_letter_payload).expect("dead letter should parse");

        assert_eq!(
            dead_letter.task_name.as_deref(),
            Some("rust.backup.unexpected")
        );
        assert_eq!(dead_letter.raw_payload, raw_payload);
        assert!(
            dead_letter
                .error
                .contains("unexpected backup task name: rust.backup.unexpected")
        );
    }

    #[test]
    fn invalid_artifact_worker_dead_letter_payload_handles_malformed_json() {
        let invalid = InvalidArtifactWorkerLease {
            serialized_processing_payload: "{not-json".to_string(),
            error: "export payload failed to parse after processing claim: eof".to_string(),
        };

        let dead_letter_payload =
            invalid_artifact_worker_dead_letter_payload(&invalid).expect("dead letter payload");
        let dead_letter: InvalidArtifactWorkerDeadLetter =
            serde_json::from_str(&dead_letter_payload).expect("dead letter should parse");

        assert_eq!(dead_letter.task_name, None);
        assert_eq!(dead_letter.raw_payload, "{not-json");
        assert!(
            dead_letter
                .error
                .contains("export payload failed to parse after processing claim")
        );
    }

    #[test]
    fn invalid_error_log_cleanup_dead_letter_payload_keeps_raw_payload_and_task_name() {
        let mut payload = serde_json::to_value(
            crate::error_log_cleanup_plan::build_error_log_cleanup_task_envelope(30, 1_700_000_000)
                .expect("cleanup envelope should build"),
        )
        .expect("payload should serialize");
        payload["task_name"] = json!("rust.maintenance.cleanup.unexpected");
        let raw_payload = serde_json::to_string(&payload).expect("payload should serialize");
        let invalid = InvalidErrorLogCleanupWorkerLease {
            serialized_processing_payload: raw_payload.clone(),
            error: "error-log cleanup payload failed validation after processing claim: UnexpectedTaskName"
                .to_string(),
        };

        let dead_letter_payload = invalid_error_log_cleanup_worker_dead_letter_payload(&invalid)
            .expect("dead letter payload");
        let dead_letter: InvalidErrorLogCleanupWorkerDeadLetter =
            serde_json::from_str(&dead_letter_payload).expect("dead letter should parse");

        assert_eq!(
            dead_letter.task_name.as_deref(),
            Some("rust.maintenance.cleanup.unexpected")
        );
        assert_eq!(dead_letter.raw_payload, raw_payload);
        assert!(dead_letter.error.contains("UnexpectedTaskName"));
    }

    #[test]
    fn invalid_error_log_cleanup_dead_letter_payload_handles_malformed_json() {
        let invalid = InvalidErrorLogCleanupWorkerLease {
            serialized_processing_payload: "{not-json".to_string(),
            error: "error-log cleanup payload failed validation after processing claim: eof"
                .to_string(),
        };

        let dead_letter_payload = invalid_error_log_cleanup_worker_dead_letter_payload(&invalid)
            .expect("dead letter payload");
        let dead_letter: InvalidErrorLogCleanupWorkerDeadLetter =
            serde_json::from_str(&dead_letter_payload).expect("dead letter should parse");

        assert_eq!(dead_letter.task_name, None);
        assert_eq!(dead_letter.raw_payload, "{not-json");
        assert!(
            dead_letter
                .error
                .contains("error-log cleanup payload failed validation after processing claim")
        );
    }

    #[test]
    fn artifact_worker_failure_retries_then_dead_letters_with_last_error() {
        let request = CandidateExportExecuteRequest {
            user_id: Uuid::new_v4(),
            job_id: Uuid::new_v4(),
        };
        let envelope: QueuedTaskEnvelope<CandidateExportExecuteRequest> =
            serde_json::from_value(build_export_execute_payload(&request))
                .expect("payload should parse");

        let first = materialize_artifact_worker_failure_disposition(
            envelope,
            "temporary archive write failure",
        )
        .expect("first failure should produce disposition");
        let retried = match first {
            ArtifactWorkerFailureDisposition::Retry(envelope) => envelope,
            ArtifactWorkerFailureDisposition::DeadLetter(_) => {
                panic!("first failure should retry")
            }
        };
        assert_eq!(retried.attempts, 1);
        assert_eq!(
            retried.last_error.as_deref(),
            Some("temporary archive write failure")
        );

        let second = materialize_artifact_worker_failure_disposition(retried, "still failing")
            .expect("second failure should produce disposition");
        let retried = match second {
            ArtifactWorkerFailureDisposition::Retry(envelope) => envelope,
            ArtifactWorkerFailureDisposition::DeadLetter(_) => {
                panic!("second failure should still retry")
            }
        };
        assert_eq!(retried.attempts, 2);

        let third =
            materialize_artifact_worker_failure_disposition(retried, "permanent artifact failure")
                .expect("third failure should produce disposition");
        match third {
            ArtifactWorkerFailureDisposition::DeadLetter(envelope) => {
                assert_eq!(envelope.attempts, ARTIFACT_WORKER_MAX_ATTEMPTS);
                assert_eq!(
                    envelope.last_error.as_deref(),
                    Some("permanent artifact failure")
                );
                assert_eq!(envelope.kwargs, request);
            }
            ArtifactWorkerFailureDisposition::Retry(_) => {
                panic!("third failure should dead-letter")
            }
        }
    }

    #[test]
    fn export_table_names_use_hindsight_cutover_schema() {
        let table_names = export_table_names();

        for expected in ["calendar_festival_preferences", "calendar_anniversaries"] {
            assert!(
                table_names.contains(&expected),
                "export table list should include current schema table {expected}"
            );
        }
        for stale in [
            "memory_world_anchor",
            "memory_mental_state",
            "memory_visibility_config",
            "memory_audit_log",
            "memory_generic",
            "auto_fill_configs",
            "table_fill_schemes",
        ] {
            assert!(
                !table_names.contains(&stale),
                "export table list should not include stale table {stale}"
            );
        }
    }

    #[test]
    fn restore_table_names_use_hindsight_cutover_schema() {
        let table_names = restore_import_table_names();

        for expected in [
            "user_profiles",
            "token_usage_daily",
            "calendar_anniversaries",
        ] {
            assert!(
                table_names.contains(&expected),
                "restore import table list should include current schema table {expected}"
            );
        }
        for stale in [
            "memory_audit_log",
            "memory_visibility_config",
            "memory_generic",
            "auto_fill_configs",
            "table_schemes",
        ] {
            assert!(
                !table_names.contains(&stale),
                "restore import table list should not include stale table {stale}"
            );
        }
    }

    #[test]
    fn restore_model_preset_access_query_enforces_global_or_owner_scope() {
        let normalized = RESTORE_ACCESSIBLE_MODEL_PRESETS_SQL
            .split_whitespace()
            .collect::<Vec<_>>()
            .join(" ");

        assert_eq!(
            normalized,
            "SELECT id FROM model_presets WHERE id = ANY($1::uuid[]) AND (user_id IS NULL OR user_id = $2)"
        );
    }

    #[tokio::test]
    async fn restore_model_preset_access_skips_empty_and_queries_non_empty_sets() {
        let pool = PgPoolOptions::new()
            .acquire_timeout(Duration::from_millis(50))
            .connect_lazy("postgresql://blackbox:blackbox@127.0.0.1:1/blackbox")
            .expect("lazy postgres pool should be constructible");
        let user_id = Uuid::new_v4();

        ensure_restore_model_preset_references_accessible(&pool, user_id, &BTreeSet::new())
            .await
            .expect("an empty reference set must not query the database");

        let err = ensure_restore_model_preset_references_accessible(
            &pool,
            user_id,
            &BTreeSet::from([Uuid::new_v4()]),
        )
        .await
        .expect_err("a non-empty reference set must execute the access-scoped query");
        assert!(matches!(err, CandidateWriteError::Database(_)));
    }

    #[test]
    fn restore_user_profile_access_query_enforces_owner_scope() {
        let normalized = RESTORE_ACCESSIBLE_USER_PROFILES_SQL
            .split_whitespace()
            .collect::<Vec<_>>()
            .join(" ");

        assert_eq!(
            normalized,
            "SELECT id FROM user_profiles WHERE id = ANY($1::uuid[]) AND user_id = $2"
        );
    }

    #[test]
    fn restore_user_profile_lock_query_enforces_owner_scope_and_update_lock() {
        let normalized = RESTORE_LOCKED_USER_PROFILES_SQL
            .split_whitespace()
            .collect::<Vec<_>>()
            .join(" ");

        assert_eq!(
            normalized,
            "SELECT id FROM user_profiles WHERE id = ANY($1::uuid[]) AND user_id = $2 FOR UPDATE"
        );
    }

    #[test]
    fn restore_default_profile_queries_lock_selected_rows() {
        let default_query = RESTORE_DEFAULT_PROFILE_SQL
            .split_whitespace()
            .collect::<Vec<_>>()
            .join(" ");
        let fallback_query = RESTORE_FALLBACK_PROFILE_SQL
            .split_whitespace()
            .collect::<Vec<_>>()
            .join(" ");

        assert_eq!(
            default_query,
            "SELECT id FROM user_profiles WHERE user_id = $1 AND is_default = TRUE ORDER BY created_at LIMIT 1 FOR UPDATE"
        );
        assert_eq!(
            fallback_query,
            "SELECT id FROM user_profiles WHERE user_id = $1 ORDER BY created_at LIMIT 1 FOR UPDATE"
        );
    }

    #[tokio::test]
    async fn restore_user_profile_access_skips_empty_and_queries_non_empty_sets() {
        let pool = PgPoolOptions::new()
            .acquire_timeout(Duration::from_millis(50))
            .connect_lazy("postgresql://blackbox:blackbox@127.0.0.1:1/blackbox")
            .expect("lazy postgres pool should be constructible");
        let user_id = Uuid::new_v4();

        ensure_restore_user_profile_references_accessible(&pool, user_id, &BTreeSet::new())
            .await
            .expect("an empty reference set must not query the database");

        let err = ensure_restore_user_profile_references_accessible(
            &pool,
            user_id,
            &BTreeSet::from([Uuid::new_v4()]),
        )
        .await
        .expect_err("a non-empty reference set must execute the access-scoped query");
        assert!(matches!(err, CandidateWriteError::Database(_)));
    }

    #[test]
    fn restore_delete_user_id_table_names_respect_profile_retention_flag() {
        let with_profiles = restore_delete_user_id_table_names(true);
        assert!(with_profiles.contains(&"ai_characters"));
        assert!(with_profiles.contains(&"calendar_anniversaries"));
        assert!(!with_profiles.contains(&"memory_generic"));
        assert!(!with_profiles.contains(&"user_profiles"));

        let without_profiles = restore_delete_user_id_table_names(false);
        assert!(without_profiles.contains(&"user_profiles"));
    }

    #[test]
    fn restore_insert_query_uses_safe_quoted_identifier() {
        let query = build_restore_insert_table_query("calendar_anniversaries")
            .expect("query should be built");
        assert_eq!(
            query,
            "INSERT INTO \"calendar_anniversaries\" SELECT * FROM jsonb_populate_recordset(NULL::\"calendar_anniversaries\", $1::jsonb)"
        );
        assert!(build_restore_insert_table_query("memory_audit_logs; DROP TABLE users").is_err());
    }

    #[test]
    fn restore_row_normalization_rebinds_direct_tenant_rows_only() {
        let user_id = Uuid::new_v4();
        let foreign_user_id = Uuid::new_v4();
        let conversation_id = Uuid::new_v4();
        let mut profiles = vec![json!({
            "id": Uuid::new_v4(),
            "user_id": foreign_user_id,
            "username": "imported"
        })];
        let mut messages = vec![json!({
            "id": Uuid::new_v4(),
            "conversation_id": conversation_id,
            "role": "user"
        })];
        let mut anniversaries = vec![json!({
            "id": Uuid::new_v4(),
            "user_id": foreign_user_id,
            "character_id": Uuid::new_v4(),
            "title": "First meeting",
            "date": "2026-04-15"
        })];
        let active_message_id = Uuid::new_v4();
        let mut conversations = vec![json!({
            "id": conversation_id,
            "user_id": foreign_user_id,
            "active_message_id": active_message_id
        })];

        normalize_restore_import_rows("user_profiles", &mut profiles, None, user_id)
            .expect("direct rows should normalize");
        normalize_restore_import_rows("conversations", &mut conversations, None, user_id)
            .expect("conversation rows should normalize before message import");
        normalize_restore_import_rows("chat_messages", &mut messages, None, user_id)
            .expect("indirect rows should normalize without owner injection");
        normalize_restore_import_rows("calendar_anniversaries", &mut anniversaries, None, user_id)
            .expect("anniversary rows should normalize tenant ownership");

        assert_eq!(profiles[0]["user_id"], user_id.to_string());
        assert_eq!(conversations[0]["user_id"], user_id.to_string());
        assert!(conversations[0].get("active_message_id").is_none());
        assert_eq!(anniversaries[0]["user_id"], user_id.to_string());
        assert!(messages[0].get("user_id").is_none());
        assert_eq!(messages[0]["conversation_id"], conversation_id.to_string());
        assert!(messages[0].get("is_active").is_none());
        assert!(messages[0].get("is_deleted").is_none());
    }

    #[test]
    fn restore_conversation_heads_are_deferred_until_messages_exist() {
        let conversation_id = Uuid::new_v4();
        let head_id = Uuid::new_v4();
        let empty_conversation_id = Uuid::new_v4();
        let data = json!({
            "conversations": [
                {
                    "id": conversation_id,
                    "active_message_id": head_id
                },
                {
                    "id": empty_conversation_id,
                    "active_message_id": null
                }
            ]
        });

        assert_eq!(
            restore_conversation_heads(data.as_object().expect("backup data should be an object"))
                .expect("valid heads should be extracted"),
            vec![(conversation_id, head_id)]
        );
    }

    #[test]
    fn backup_target_date_must_use_yyyy_mm_dd() {
        assert_eq!(
            validate_backup_target_date("2026-04-15").expect("date should normalize"),
            "2026-04-15"
        );
        let err =
            validate_backup_target_date("2026/04/15").expect_err("invalid backup date should fail");
        assert!(
            err.to_string()
                .contains("backup target_date must use YYYY-MM-DD")
        );
    }

    #[tokio::test]
    async fn cleanup_old_backups_removes_oldest_archives_beyond_keep_limit() {
        let repo = sqlx_repo_without_live_connection();
        let storage_root =
            std::env::temp_dir().join(format!("blackbox-backup-retention-{}", Uuid::new_v4()));
        let user_id = Uuid::new_v4();
        let other_user_id = Uuid::new_v4();
        let backups_dir = storage_root.join("backups").join(user_id.to_string());
        let other_backups_dir = storage_root.join("backups").join(other_user_id.to_string());
        std::fs::create_dir_all(&backups_dir).expect("backups dir should exist");
        std::fs::create_dir_all(&other_backups_dir).expect("other backups dir should exist");

        for day in 1..=10 {
            let file = backups_dir.join(format!("2026-04-{day:02}.tar.gz"));
            std::fs::write(&file, format!("backup-{day}")).expect("backup file should be written");
        }
        std::fs::write(other_backups_dir.join("2026-04-01.tar.gz"), b"other backup")
            .expect("other user's backup file should be written");
        std::fs::write(backups_dir.join("ignore.txt"), b"ignore").expect("ignored file");
        std::fs::write(backups_dir.join("partial-backup.gz"), b"ignore").expect("non tar.gz file");

        let cleanup = repo
            .cleanup_old_backups_for_user(&storage_root, user_id)
            .await
            .expect("cleanup should succeed");

        assert_eq!(cleanup.removed_count, 3);
        assert_eq!(cleanup.skipped_count, 0);
        assert!(cleanup.skipped.is_empty());
        let mut remaining = std::fs::read_dir(&backups_dir)
            .expect("dir entries")
            .map(|entry| {
                entry
                    .expect("entry")
                    .file_name()
                    .to_string_lossy()
                    .to_string()
            })
            .collect::<Vec<_>>();
        remaining.sort();

        for day in 1..=3 {
            assert!(
                !remaining
                    .iter()
                    .any(|name| name == &format!("2026-04-{day:02}.tar.gz"))
            );
        }
        for day in 4..=10 {
            assert!(
                remaining
                    .iter()
                    .any(|name| name == &format!("2026-04-{day:02}.tar.gz"))
            );
        }
        assert!(remaining.iter().any(|name| name == "ignore.txt"));
        assert!(remaining.iter().any(|name| name == "partial-backup.gz"));
        assert!(
            other_backups_dir.join("2026-04-01.tar.gz").exists(),
            "same-root cleanup must not delete another user's backups"
        );

        let _ = std::fs::remove_dir_all(&storage_root);
    }

    #[tokio::test]
    async fn cleanup_old_exports_removes_oldest_archives_beyond_keep_limit() {
        let repo = sqlx_repo_without_live_connection();
        let storage_root =
            std::env::temp_dir().join(format!("blackbox-export-retention-{}", Uuid::new_v4()));
        let user_id = Uuid::new_v4();
        let other_user_id = Uuid::new_v4();
        let exports_dir = storage_root.join("exports").join(user_id.to_string());
        let other_exports_dir = storage_root.join("exports").join(other_user_id.to_string());
        std::fs::create_dir_all(&exports_dir).expect("exports dir should exist");
        std::fs::create_dir_all(&other_exports_dir).expect("other exports dir should exist");

        let export_job_ids = (1..=12)
            .map(|idx| format!("00000000-0000-0000-0000-{idx:012}"))
            .collect::<Vec<_>>();
        for job_id in &export_job_ids {
            let file = exports_dir.join(format!("{job_id}.tar.gz"));
            std::fs::write(&file, format!("archive-{job_id}"))
                .expect("archive file should be written");
            std::thread::sleep(std::time::Duration::from_millis(5));
        }
        std::fs::write(
            other_exports_dir.join("00000000-0000-0000-0000-000000000001.tar.gz"),
            b"other export",
        )
        .expect("other user's export file should be written");
        std::fs::write(exports_dir.join("ignore.txt"), b"ignore").expect("ignored file");
        std::fs::write(exports_dir.join("partial-export.gz"), b"ignore").expect("non tar.gz file");
        std::fs::write(exports_dir.join("00.tar.gz"), b"legacy numeric export")
            .expect("legacy numeric export should write");
        std::fs::write(
            exports_dir.join("2026-04-01.tar.gz"),
            b"legacy dated export",
        )
        .expect("legacy dated export should write");

        let cleanup = repo
            .cleanup_old_exports_for_user(&storage_root, user_id)
            .await
            .expect("cleanup should succeed");

        assert_eq!(cleanup.removed_count, 2);
        assert_eq!(cleanup.skipped_count, 0);
        assert!(cleanup.skipped.is_empty());
        let mut remaining = std::fs::read_dir(&exports_dir)
            .expect("dir entries")
            .map(|entry| {
                entry
                    .expect("entry")
                    .file_name()
                    .to_string_lossy()
                    .to_string()
            })
            .collect::<Vec<_>>();
        remaining.sort();

        for job_id in export_job_ids.iter().take(2) {
            assert!(
                !remaining
                    .iter()
                    .any(|name| name == &format!("{job_id}.tar.gz"))
            );
        }
        for job_id in export_job_ids.iter().skip(2) {
            assert!(
                remaining
                    .iter()
                    .any(|name| name == &format!("{job_id}.tar.gz"))
            );
        }
        assert!(remaining.iter().any(|name| name == "ignore.txt"));
        assert!(remaining.iter().any(|name| name == "partial-export.gz"));
        assert!(remaining.iter().any(|name| name == "00.tar.gz"));
        assert!(remaining.iter().any(|name| name == "2026-04-01.tar.gz"));
        assert!(
            other_exports_dir
                .join("00000000-0000-0000-0000-000000000001.tar.gz")
                .exists(),
            "same-root cleanup must not delete another user's exports"
        );

        let _ = std::fs::remove_dir_all(&storage_root);
    }

    #[tokio::test]
    async fn persist_chat_message_content_updates_message_without_token_or_queue_side_effects() {
        let repo = StubRepository::default();
        let queue = StubQueue::default();
        let service = CandidateWriteService::new(RuntimeMode::CandidateWrite, repo.clone(), queue);
        let request = CandidateMessageContentRequest {
            assistant_message_id: Uuid::new_v4(),
            final_content: "cleaned".to_string(),
            thinking: Some("step 1".to_string()),
            metadata: Some(json!({"prompt_inspect": {"total_token_estimate": 3}})),
            finalize: true,
        };
        let response = service
            .persist_chat_message_content(&request)
            .await
            .expect("content update should succeed");
        assert_eq!(
            response,
            CandidateMessageContentResponse {
                assistant_message_id: request.assistant_message_id,
            }
        );
        assert!(
            repo.records
                .lock()
                .unwrap()
                .contains(&"content".to_string())
        );
    }

    #[test]
    fn message_content_draft_query_preserves_finalized_lifecycle() {
        let query = update_chat_message_content_query();

        assert!(query.contains("NOT IN ('cancelled_partial', 'cancelled_empty')"));
        assert!(
            query.contains("($5 OR COALESCE(metadata->>'_stream_lifecycle', '') <> 'finalized')")
        );
    }
}
