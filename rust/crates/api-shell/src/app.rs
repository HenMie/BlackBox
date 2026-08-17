use std::path::{Path, PathBuf};
use std::sync::Arc;

use axum::{
    Json, Router,
    extract::{Request, State},
    http::StatusCode,
    middleware::{self, Next},
    response::{IntoResponse, Response},
    routing::{get, post},
};
use blackbox_auth::TokenKind;
use blackbox_provider_gateway::AdapterKind;
use blackbox_runtime_kernel::{
    AsyncJobStatus, CandidateWriteDomain, ChatSseEventName, MEMORY_RETRIEVE_CONTRACT,
    MemoryRecallStep, OwnershipGate, RuntimeMode,
};
use serde::{Deserialize, Serialize};
use serde_json::{Map, Value, json};
use sha2::{Digest, Sha256};
use subtle::ConstantTimeEq;

pub const BLACKBOX_INTERNAL_SERVICE_TOKEN_HEADER: &str = "x-blackbox-internal-token";
const CANDIDATE_WRITE_PATH: &str = "/_internal/candidate-write";
const CANDIDATE_WRITE_PATH_PREFIX: &str = "/_internal/candidate-write/";
#[cfg(test)]
const TEST_INTERNAL_SERVICE_TOKEN: &str = "test-only-internal-service-token-1234567890";

use crate::candidate_write::{
    CANDIDATE_CLEANUP_BACKUP_ARTIFACT_EVIDENCE_ROUTE,
    CANDIDATE_CLEANUP_EXPORT_ARTIFACT_EVIDENCE_ROUTE,
    CANDIDATE_CLEANUP_HANDOFF_CURRENT_SUMMARY_ROUTE, CANDIDATE_CLEANUP_HANDOFF_EVALUATE_ROUTE,
    CANDIDATE_CLEANUP_OLD_CLEANUP_DISABLEMENT_OBSERVATION_ROUTE,
    CANDIDATE_CLEANUP_PARTIAL_ARTIFACT_EVIDENCE_MATRIX_MATERIALIZE_ROUTE,
    CANDIDATE_CLEANUP_PARTIAL_ARTIFACT_EVIDENCE_MATRIX_ROUTE,
    CANDIDATE_CLEANUP_PARTIAL_ARTIFACT_WRITE_MATRIX_ROUTE,
    CANDIDATE_CLEANUP_PARTIAL_ARTIFACT_WRITE_OBSERVATION_ROUTE,
    CANDIDATE_CLEANUP_PREREQUISITE_MATRIX_MATERIALIZE_ROUTE,
    CANDIDATE_CLEANUP_PREREQUISITE_MATRIX_ROUTE,
    CANDIDATE_CLEANUP_PREREQUISITE_PACKET_MATERIALIZE_ROUTE,
    CANDIDATE_CLEANUP_PREREQUISITE_PACKET_ROUTE, CANDIDATE_CLEANUP_QUARANTINE_ROLLBACK_DRILL_ROUTE,
    CANDIDATE_CLEANUP_RESTORE_ARTIFACT_EVIDENCE_ROUTE, CANDIDATE_CLEANUP_RETENTION_EXECUTE_ROUTE,
    CANDIDATE_CLEANUP_RETENTION_PREVIEW_ROUTE,
    CANDIDATE_CLEANUP_ROLLBACK_DISCOVERABILITY_OBSERVATION_ROUTE,
    CANDIDATE_CLEANUP_UPLOAD_MEDIA_GENERATED_IMAGE_EVIDENCE_ROUTE,
    CANDIDATE_CLEANUP_WRITE_STOP_OBSERVATION_ROUTE,
    CANDIDATE_MEMORY_TABLE_FILL_BATCH_PLAN_STOP_LINE,
    CandidateBackupRestoreVectorRebuildEnqueueRequest,
    CandidateBackupRestoreVectorRebuildEnqueueResponse, CandidateBackupStartRequest,
    CandidateBackupStartResponse, CandidateChatFinalizeRequest, CandidateChatFinalizeResponse,
    CandidateCleanupQuarantineRollbackDrillRequest,
    CandidateCleanupQuarantineRollbackDrillResponse, CandidateCleanupRetentionExecuteRequest,
    CandidateCleanupRetentionExecuteResponse, CandidateCleanupRetentionPreviewRequest,
    CandidateCleanupRetentionPreviewResponse, CandidateExportStartRequest,
    CandidateExportStartResponse, CandidateMemoryCompressionRequest,
    CandidateMemoryCompressionResponse, CandidateMemoryRebuildRuntimeCancelRequest,
    CandidateMemoryRebuildRuntimeCancelResponse, CandidateMemoryRebuildRuntimeStartRequest,
    CandidateMemoryRebuildRuntimeStartResponse, CandidateMemoryVectorStoreRequest,
    CandidateMemoryVectorStoreResponse, CandidateMemoryWritebackDueAutoFillFoundationRequest,
    CandidateMemoryWritebackDueAutoFillFoundationResponse, CandidateMemoryWritebackEmbedRequest,
    CandidateMemoryWritebackEmbedResponse, CandidateMemoryWritebackEnqueueRequest,
    CandidateMemoryWritebackExecuteRequest, CandidateMemoryWritebackExecuteResponse,
    CandidateMemoryWritebackPrepareRequest, CandidateMemoryWritebackPrepareResponse,
    CandidateMemoryWritebackProgressRequest, CandidateMemoryWritebackProgressResponse,
    CandidateMemoryWritebackStatus, CandidateMessageCancelRequest, CandidateMessageCancelResponse,
    CandidateMessageContentRequest, CandidateMessageContentResponse, CandidateMessageStartRequest,
    CandidateMessageStartResponse, CandidateRestoreStartRequest, CandidateRestoreStartResponse,
    CandidateTextGenerateRequest, CandidateTextGenerateResponse, CandidateTokenLedgerEntry,
    CandidateWriteConfig, CandidateWriteError, CandidateWritePort,
    RESTORE_ARCHIVE_FILENAME_BASENAME_ERROR, build_live_candidate_write_service,
    is_restore_archive_filename, validate_backup_target_date,
};
use crate::{
    AsyncJobBackupStatusContracts, AsyncJobBackupStatusErrorContract,
    AsyncJobBackupStatusLookupError, AsyncJobBackupStatusLookupPort,
    AsyncJobBackupStatusLookupRequest, AsyncJobBackupStatusMaterializeRequest,
    AsyncJobBackupStatusResponseContract, AsyncJobExportHistoryLookupPort,
    BackupArtifactCleanupEvidenceContract, BackupArtifactCleanupEvidenceRequest,
    BackupListContracts, BackupListLookupError, BackupListLookupPort, BackupListLookupRequest,
    BackupListMaterializeRequest, BackupListResponseContract, BackupStartContracts,
    BackupStartMaterializeRequest, CHARACTER_CREATE_PREFLIGHT_ROUTE,
    CHARACTER_DELETE_PREFLIGHT_ROUTE, CHARACTER_UPDATE_PREFLIGHT_ROUTE,
    CONVERSATION_BRANCH_SWITCH_PREFLIGHT_ROUTE, CONVERSATION_CHAT_IMPORT_PREFLIGHT_ROUTE,
    CONVERSATION_CREATE_PREFLIGHT_ROUTE, CONVERSATION_DELETE_PREFLIGHT_ROUTE,
    CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_ROUTE, CONVERSATION_MESSAGE_DELETE_PREFLIGHT_ROUTE,
    CONVERSATION_MESSAGE_EDIT_PREFLIGHT_ROUTE, CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_ROUTE,
    CONVERSATION_MESSAGE_SEND_PREFLIGHT_ROUTE, CONVERSATION_UPDATE_PREFLIGHT_ROUTE,
    CalendarContracts, CharacterConversationContracts, CharacterCreatePreflightError,
    CharacterCreatePreflightRequest, CharacterDeletePreflightError,
    CharacterDeletePreflightRequest, CharacterHttpErrorCase, CharacterHttpErrorContracts,
    CharacterMemoryRecallConfigPayload, CharacterMemoryRecallContractError,
    CharacterMemoryToggleContractError, CharacterMemoryToggleState, CharacterReadContracts,
    CharacterUpdatePreflightError, CharacterUpdatePreflightRequest, CharacterWriteContracts,
    CleanupArtifactClassPrerequisiteMatrix,
    CleanupArtifactClassPrerequisiteMatrixMaterializeRequest,
    CleanupArtifactClassPrerequisiteMatrixRequest, CleanupArtifactClassPrerequisitePacket,
    CleanupArtifactClassPrerequisitePacketMaterializeRequest,
    CleanupArtifactClassPrerequisitePacketRequest,
    CleanupArtifactWriteStopWritingObservationContract,
    CleanupArtifactWriteStopWritingObservationRequest, CleanupHandoffCurrentSummary,
    CleanupHandoffCurrentSummaryMaterializeRequest, CleanupHandoffEvidenceDecision,
    CleanupHandoffEvidenceInput, CleanupOldCleanupDisablementObservationContract,
    CleanupOldCleanupDisablementObservationRequest,
    CleanupPartialArtifactEvidenceMatrixMaterializeRequest,
    CleanupPartialArtifactEvidenceMatrixRequest, CleanupPartialArtifactWriteMatrixContract,
    CleanupPartialArtifactWriteMatrixRequest, CleanupPartialArtifactWriteObservationContract,
    CleanupPartialArtifactWriteObservationRequest,
    CleanupRollbackDiscoverabilityArtifactObservationContract,
    CleanupRollbackDiscoverabilityArtifactObservationRequest,
    ConversationBranchSwitchPreflightError, ConversationBranchSwitchPreflightRequest,
    ConversationChatImportPreflightError, ConversationChatImportPreflightRequest,
    ConversationCreatePreflightError, ConversationCreatePreflightRequest,
    ConversationDeletePreflightError, ConversationDeletePreflightRequest,
    ConversationHttpErrorCase, ConversationHttpErrorContracts,
    ConversationMessageBatchDeletePreflightError, ConversationMessageBatchDeletePreflightRequest,
    ConversationMessageDeletePreflightError, ConversationMessageDeletePreflightRequest,
    ConversationMessageEditPreflightError, ConversationMessageEditPreflightRequest,
    ConversationMessageRegeneratePreflightError, ConversationMessageRegeneratePreflightRequest,
    ConversationMessageSendPreflightError, ConversationMessageSendPreflightRequest,
    ConversationReadContracts, ConversationUpdatePreflightError,
    ConversationUpdatePreflightRequest, ErrorLogCleanupHandoffEvidenceDecision,
    ErrorLogCleanupHandoffEvidenceInput, ErrorReportContracts,
    ExportArtifactCleanupEvidenceContract, ExportArtifactCleanupEvidenceRequest,
    ExportDownloadMissingFileContracts, ExportDownloadNotReadyContracts,
    ExportDownloadNotReadyMaterializeRequest, ExportHistoryContracts, ExportHistoryLookupError,
    ExportHistoryLookupRequest, ExportHistoryMaterializeRequest, ExportHistoryResponseContract,
    ExportStartContracts, ExportStartMaterializeRequest,
    GeneratedImageRollbackVisibilityPrepareRequest,
    GeneratedImageRollbackVisibilityPrepareResponseContract,
    GeneratedImageUploadMessageMediaLinkRequest,
    GeneratedImageUploadMessageMediaLinkResponseContract, HybridCandidateDomainOwnerChainContracts,
    ImportErrorContracts, ImportErrorMaterializedDetailContract, ImportSuccessContracts,
    ImportSuccessMaterializeRequest, MEMORY_TABLE_FILL_AUTO_CONFIG_UPSERT_PREFLIGHT_ROUTE,
    MEMORY_TABLE_FILL_SCHEME_BLOCK_CREATE_PREFLIGHT_ROUTE,
    MEMORY_TABLE_FILL_SCHEME_BLOCK_DELETE_PREFLIGHT_ROUTE,
    MEMORY_TABLE_FILL_SCHEME_BLOCK_REORDER_PREFLIGHT_ROUTE,
    MEMORY_TABLE_FILL_SCHEME_BLOCK_UPDATE_PREFLIGHT_ROUTE,
    MEMORY_TABLE_FILL_SCHEME_CREATE_PREFLIGHT_ROUTE,
    MEMORY_TABLE_FILL_SCHEME_UPDATE_PREFLIGHT_ROUTE, MEMORY_TABLE_SCHEME_CREATE_PREFLIGHT_ROUTE,
    MEMORY_TABLE_SCHEME_DELETE_PREFLIGHT_ROUTE, MEMORY_TABLE_SCHEME_DUPLICATE_PREFLIGHT_ROUTE,
    MEMORY_TABLE_SCHEME_UPDATE_PREFLIGHT_ROUTE, MEMORY_VECTOR_CLEAR_PREFLIGHT_ROUTE,
    MediaAssetCreateRequest, MediaAssetCreateResponseContract, MediaAssetDeleteRequest,
    MediaAssetDeleteResponseContract, MediaAssetListRequest, MediaAssetListResponseContract,
    MediaAssetLookupRequest, MediaFileDeleteRequest, MediaFileDeleteResponseContract,
    MediaFileVisibilityRequest, MediaFileVisibilityResponseContract, MediaFileWriteRequest,
    MediaFileWriteResponseContract, MediaStoragePathMaterializeRequest,
    MediaStoragePathResponseContract, MediaUploadCreateRequest, MediaUploadCreateResponseContract,
    MediaUploadDeleteRequest, MediaUploadDeleteResponseContract,
    MediaUploadPublicRouteCandidateValidationContract, MediaUploadPublicRoutePrepareRequest,
    MediaUploadPublicRoutePrepareResponseContract, MemoryRebuildActiveLookupRequest,
    MemoryRebuildCancelLookupRequest, MemoryRebuildCancelOrchestrationRequest,
    MemoryRebuildCancelPayloadRequest, MemoryRebuildContractCatalog,
    MemoryRebuildControlPlaneMaterializeRequest, MemoryRebuildControlPlaneResponseContract,
    MemoryRebuildEstimateContract, MemoryRebuildEstimateLookupRequest, MemoryRebuildHttpErrorCase,
    MemoryRebuildLookupError, MemoryRebuildLookupPort, MemoryRebuildRuntimeStartGateDecision,
    MemoryRebuildRuntimeStartGateRequest, MemoryRebuildStartOrchestrationRequest,
    MemoryRebuildStartPayloadRequest, MemoryRebuildStatusLookupRequest,
    MemoryRebuildTableFillHandoffEvidenceDecision, MemoryRebuildTableFillHandoffEvidenceInput,
    MemoryRecallFieldState, MemoryRouteFamilyContracts, MemoryTableFillApplyRuntimeRequest,
    MemoryTableFillApplyRuntimeResponse, MemoryTableFillAutoConfigPreflightError,
    MemoryTableFillAutoConfigUpsertPreflightRequest,
    MemoryTableFillAutoConfigUpsertPreflightResponse, MemoryTableFillBatchPlan,
    MemoryTableFillBatchPlanRequest, MemoryTableFillEmbeddingRuntimeRequest,
    MemoryTableFillEmbeddingRuntimeResponse, MemoryTableFillFinalizeInput,
    MemoryTableFillFinalizePlan, MemoryTableFillHttpErrorContracts, MemoryTableFillParseRequest,
    MemoryTableFillParseResponse, MemoryTableFillSchemeBlockCreatePreflightRequest,
    MemoryTableFillSchemeBlockCreatePreflightResponse,
    MemoryTableFillSchemeBlockDeletePreflightRequest,
    MemoryTableFillSchemeBlockDeletePreflightResponse,
    MemoryTableFillSchemeBlockReorderPreflightRequest,
    MemoryTableFillSchemeBlockReorderPreflightResponse,
    MemoryTableFillSchemeBlockUpdatePreflightRequest,
    MemoryTableFillSchemeBlockUpdatePreflightResponse, MemoryTableFillSchemeCreatePreflightRequest,
    MemoryTableFillSchemeCreatePreflightResponse, MemoryTableFillSchemePreflightError,
    MemoryTableFillSchemeUpdatePreflightRequest, MemoryTableFillSchemeUpdatePreflightResponse,
    MemoryTableSchemeCreatePreflightRequest, MemoryTableSchemeCreatePreflightResponse,
    MemoryTableSchemeDeletePreflightRequest, MemoryTableSchemeDeletePreflightResponse,
    MemoryTableSchemeDuplicatePreflightRequest, MemoryTableSchemeDuplicatePreflightResponse,
    MemoryTableSchemePreflightError, MemoryTableSchemeUpdatePreflightRequest,
    MemoryTableSchemeUpdatePreflightResponse, MemoryVectorClearPreflightError,
    MemoryVectorClearPreflightRequest, MemoryVectorClearPreflightResponse,
    MessageHistoryPageContract, MessageMediaLinkOwnerGateContract,
    MessageMediaLinkOwnerGateRequest, MessageMediaLinkRequest, MessageMediaLinkResponseContract,
    ModelPresetCanonicalizeRequest, ModelPresetContracts, ModelPresetHttpErrorCase,
    ModelPresetHttpErrorContracts, ModelPresetReadContracts, ModelPresetRequestFilterRequest,
    ModelPresetRequestFilterResponseContract, PromptDefaultScaffoldingContracts,
    PromptHttpErrorContracts, PromptReadContracts, PromptVariableCatalogContracts,
    ProviderCredentialHttpErrorCase, ProviderCredentialHttpErrorContracts,
    ProviderCredentialReadContracts, ProviderModelPolicyContracts,
    ProviderModelPolicyLookupRequest, ProviderModelPolicyLookupResponseContract,
    ProviderModelPromptContracts, ProviderValidationContracts, ProviderValidationPlanRequest,
    ProviderValidationPlanResponseContract, ProviderValidationResultContract,
    PublicRouteFamilyMigrationContracts, RestoreArchiveInspectionError, RestoreArchivePreflight,
    RestoreArtifactCleanupEvidenceContract, RestoreArtifactCleanupEvidenceRequest,
    RestoreErrorContracts, RestoreErrorDetailContract, RestoreHandoffEvidenceDecision,
    RestoreHandoffEvidenceInput, RestoreRuntimeCloseoutPlan, RestoreStartContracts,
    RestoreStartMaterializeRequest, RestoreUploadStageResult, RuntimeAuthConfigSummary,
    RuntimeDomainOwnershipContracts, RuntimeJobQueueContracts, RuntimeJobQueueMetric,
    RuntimeJobQueueMetricNames, RuntimeJobQueueMetricsPayload, RuntimeMetricsPayload,
    RuntimeProductionConfigSummary, RuntimeQueueConfigSummary, RuntimeSchedulerMetric,
    RuntimeSchedulerMetricsPayload, RuntimeStatePayload, SchedulerHandoffEvidenceDecision,
    SchedulerHandoffEvidenceInput, SettingsModelPresetValidationContracts,
    SettingsModelPresetValidationRequest, SettingsModelPresetValidationResponseContract,
    StickerContracts, StorageArtifactHandoffContracts,
    UploadMediaGeneratedImageCleanupEvidenceContract,
    UploadMediaGeneratedImageCleanupEvidenceRequest, UserProfileContracts,
    WorkerHandoffEvidenceDecision, WorkerHandoffEvidenceInput, apply_character_memory_toggle_patch,
    apply_memory_rebuild_cancel_payload, async_job_backup_job_status_contracts,
    backup_list_contracts, backup_start_contracts, build_async_job_backup_status_lookup_service,
    build_async_job_export_history_lookup_service, build_backup_list_lookup_service,
    build_character_create_memory_recall_payload, build_character_create_write_defaults_payload,
    build_character_memory_toggle_patch, build_character_response_memory_recall_payload,
    build_character_update_memory_recall_payload, build_character_update_write_defaults_payload,
    build_memory_rebuild_lookup_service, build_memory_rebuild_start_payload, calendar_contracts,
    character_conversation_contracts, character_http_error_contracts, character_read_contracts,
    character_write_contracts, conversation_http_error_contracts, conversation_read_contracts,
    create_generated_image_upload_and_link_message_media, create_media_asset, create_media_upload,
    delete_media_asset, delete_media_file, delete_media_upload, error_report_contracts,
    evaluate_cleanup_handoff_evidence, evaluate_error_log_cleanup_handoff_evidence,
    evaluate_memory_rebuild_table_fill_handoff_evidence, evaluate_restore_handoff_evidence,
    evaluate_scheduler_handoff_evidence, evaluate_worker_handoff_evidence,
    export_download_missing_file_contracts, export_download_not_ready_contracts,
    export_history_contracts, export_start_contracts,
    hybrid_candidate_domain_owner_chain_contracts, import_error_contracts,
    import_success_contracts, link_message_media, list_media_assets, lookup_media_asset,
    materialize_async_job_backup_status, materialize_async_job_backup_status_not_found_error,
    materialize_backup_artifact_cleanup_evidence, materialize_backup_start_response,
    materialize_character_not_found_error, materialize_cleanup_artifact_class_prerequisite_matrix,
    materialize_cleanup_artifact_class_prerequisite_matrix_from_requests,
    materialize_cleanup_artifact_class_prerequisite_packet,
    materialize_cleanup_artifact_class_prerequisite_packet_from_requests,
    materialize_cleanup_artifact_write_stop_writing_observation,
    materialize_cleanup_handoff_current_summary,
    materialize_cleanup_old_cleanup_disablement_observation,
    materialize_cleanup_partial_artifact_evidence_matrix,
    materialize_cleanup_partial_artifact_evidence_matrix_from_requests,
    materialize_cleanup_partial_artifact_write_matrix,
    materialize_cleanup_partial_artifact_write_observation,
    materialize_cleanup_rollback_artifact_discoverability_observation,
    materialize_conversation_message_not_found_error, materialize_conversation_not_found_error,
    materialize_export_artifact_cleanup_evidence, materialize_export_download_missing_file_detail,
    materialize_export_download_not_ready_detail, materialize_export_history_response,
    materialize_export_start_response, materialize_generated_image_rollback_visibility_prepare,
    materialize_import_archive_too_large_detail, materialize_import_invalid_archive_detail,
    materialize_import_success_response, materialize_media_storage_path,
    materialize_media_upload_public_route_candidate_validation,
    materialize_media_upload_public_route_prepare,
    materialize_memory_rebuild_cancel_not_found_error,
    materialize_memory_rebuild_control_plane_response,
    materialize_memory_rebuild_start_conflict_error,
    materialize_memory_rebuild_start_enqueue_failure_error,
    materialize_memory_rebuild_status_not_found_error,
    materialize_memory_table_fill_block_not_found_error,
    materialize_memory_table_fill_scheme_not_found_error, materialize_model_preset_canonical_type,
    materialize_model_preset_not_found_error, materialize_model_preset_request_filter,
    materialize_prompt_block_not_found_error, materialize_prompt_scheme_not_found_error,
    materialize_prompt_template_not_found_error, materialize_provider_credential_not_found_error,
    materialize_provider_model_policy_lookup, materialize_provider_validation_plan,
    materialize_provider_validation_result, materialize_restore_artifact_cleanup_evidence,
    materialize_restore_backup_not_found_detail, materialize_restore_start_response,
    materialize_settings_model_preset_validation,
    materialize_upload_media_generated_image_cleanup_evidence, memory_rebuild_contract_catalog,
    memory_rebuild_http_error_contracts, memory_rebuild_runtime_start_gate,
    memory_route_family_contracts, memory_table_fill_http_error_contracts,
    message_history_read_contracts, model_preset_contracts, model_preset_http_error_contracts,
    model_preset_read_contracts, plan_memory_table_fill_batches, plan_restore_archive_preflight,
    plan_restore_runtime_closeout_for_task, preflight_character_create, preflight_character_delete,
    preflight_character_update, preflight_conversation_branch_switch,
    preflight_conversation_chat_import, preflight_conversation_create,
    preflight_conversation_delete, preflight_conversation_message_batch_delete,
    preflight_conversation_message_delete, preflight_conversation_message_edit,
    preflight_conversation_message_regenerate, preflight_conversation_message_send,
    preflight_conversation_update, preflight_memory_table_fill_auto_config_upsert,
    preflight_memory_table_fill_scheme_block_create,
    preflight_memory_table_fill_scheme_block_delete,
    preflight_memory_table_fill_scheme_block_reorder,
    preflight_memory_table_fill_scheme_block_update, preflight_memory_table_fill_scheme_create,
    preflight_memory_table_fill_scheme_update, preflight_memory_table_scheme_create,
    preflight_memory_table_scheme_delete, preflight_memory_table_scheme_duplicate,
    preflight_memory_table_scheme_update, preflight_memory_vector_clear,
    probe_media_file_visibility, prompt_default_scaffolding_contracts, prompt_http_error_contracts,
    prompt_read_contracts, prompt_variable_catalog_contracts,
    provider_credential_http_error_contracts, provider_credential_read_contracts,
    provider_model_policy_contracts, provider_model_prompt_contracts,
    provider_validation_contracts, public_route_family_migration_contracts,
    python_runtime_gates_from_env, restore_error_contracts, restore_start_contracts,
    runtime_domain_ownership_contracts, runtime_job_queue_contracts,
    runtime_job_queue_metric_targets, runtime_job_queue_metrics_with_status,
    runtime_metrics_payload_with_runtime_gates, runtime_scheduler_metric_targets,
    runtime_scheduler_metrics_with_status, runtime_state_payload_with_config,
    settings_model_preset_validation_contracts, stage_restore_upload_files, sticker_contracts,
    storage_artifact_handoff_contracts, table_fill_finalize_plan, user_profile_contracts,
    validate_generated_image_upload_message_media_link_request,
    validate_media_asset_create_request, validate_media_asset_delete_request,
    validate_media_asset_list_request, validate_media_asset_lookup_request,
    validate_media_upload_create_request, validate_media_upload_delete_request,
    validate_memory_rebuild_start_mode, validate_message_media_link_owner_gate,
    validate_message_media_link_owner_gate_request, validate_message_media_link_request,
    write_media_file,
};

#[derive(Clone)]
pub struct AppState {
    pub ownership_mode: RuntimeMode,
    pub internal_service_token: String,
    pub candidate_write: Option<Arc<dyn CandidateWritePort>>,
    pub memory_rebuild_lookup: Option<Arc<dyn MemoryRebuildLookupPort>>,
    pub backup_job_status_lookup: Option<Arc<dyn AsyncJobBackupStatusLookupPort>>,
    pub export_history_lookup: Option<Arc<dyn AsyncJobExportHistoryLookupPort>>,
    pub backup_list_lookup: Option<Arc<dyn BackupListLookupPort>>,
    pub storage_path: String,
    pub cors_origins: Vec<String>,
    pub max_upload_size_mb: u32,
    pub provider_validation_public_https_only: bool,
    pub openai_compat_litellm_enabled: bool,
    pub storage_cleanup_owner_enabled: bool,
    pub rust_restore_executor_enabled: bool,
    pub task_queue_name: String,
    pub memory_writeback_queue_name: String,
    pub memory_rebuild_queue_name: String,
    pub export_queue_name: String,
    pub backup_queue_name: String,
    pub restore_queue_name: String,
    pub moments_queue_name: String,
    pub moments_dead_letter_queue_name: String,
    pub diary_queue_name: String,
    pub diary_dead_letter_queue_name: String,
    pub error_log_cleanup_queue_name: String,
    pub error_log_cleanup_dead_letter_queue_name: String,
    pub db_pool: Option<sqlx::PgPool>,
    pub redis_client: Option<redis::Client>,
    pub auth_settings: Option<blackbox_auth::AuthTokenSettings>,
    pub bcrypt_cost: u32,
    pub encryption_key_b64: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct HealthPayload {
    pub status: &'static str,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
struct CharacterMemoryRecallCreateRequest {
    #[serde(default)]
    memory_recall_config: Option<Value>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
struct CharacterMemoryRecallUpdateRequest {
    #[serde(default)]
    memory_recall_config: Option<Option<Value>>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
struct CharacterMemoryRecallResponseRequest {
    #[serde(default)]
    stored_memory_recall_config: Option<Value>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
struct CharacterWriteDefaultsRequest {
    #[serde(flatten)]
    payload: Map<String, Value>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
struct CharacterMemoryToggleApplyRequest {
    current_state: CharacterMemoryToggleState,
    patch: Value,
}

#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct ParityContractsPayload {
    pub runtime_modes: Vec<&'static str>,
    pub write_owner: &'static str,
    pub production_write_allowed: bool,
    pub async_job_statuses: Vec<&'static str>,
    pub chat_sse_events: Vec<&'static str>,
    pub memory_recall_steps: Vec<&'static str>,
    pub memory_retrieve_required_filters: Vec<&'static str>,
    pub memory_retrieve_format_prefix: &'static str,
    pub auth_token_kinds: Vec<&'static str>,
    pub provider_adapter_kinds: Vec<&'static str>,
    pub candidate_write_domains: Vec<&'static str>,
    pub hybrid_candidate_domain_owner_chain: HybridCandidateDomainOwnerChainContracts,
    pub runtime_domain_ownership: RuntimeDomainOwnershipContracts,
    pub runtime_job_queue_contracts: RuntimeJobQueueContracts,
    pub public_route_family_migration_contracts: PublicRouteFamilyMigrationContracts,
    pub storage_artifact_handoff_contracts: StorageArtifactHandoffContracts,
    pub backup_list_contracts: BackupListContracts,
    pub backup_job_status_contracts: AsyncJobBackupStatusContracts,
    pub backup_start_contracts: BackupStartContracts,
    pub export_download_missing_file_contracts: ExportDownloadMissingFileContracts,
    pub export_download_not_ready_contracts: ExportDownloadNotReadyContracts,
    pub export_history_contracts: ExportHistoryContracts,
    pub export_start_contracts: ExportStartContracts,
    pub import_error_contracts: ImportErrorContracts,
    pub import_success_contracts: ImportSuccessContracts,
    pub restore_error_contracts: RestoreErrorContracts,
    pub restore_start_contracts: RestoreStartContracts,
    pub memory_rebuild_contract_catalog: MemoryRebuildContractCatalog,
    pub memory_route_family_contracts: MemoryRouteFamilyContracts,
    pub provider_validation_contracts: ProviderValidationContracts,
    pub provider_model_policy_contracts: ProviderModelPolicyContracts,
    pub prompt_variable_catalog_contracts: PromptVariableCatalogContracts,
    pub prompt_default_scaffolding_contracts: PromptDefaultScaffoldingContracts,
    pub prompt_http_error_contracts: PromptHttpErrorContracts,
    pub model_preset_contracts: ModelPresetContracts,
    pub settings_model_preset_validation_contracts: SettingsModelPresetValidationContracts,
    pub model_preset_http_error_contracts: ModelPresetHttpErrorContracts,
    pub provider_credential_http_error_contracts: ProviderCredentialHttpErrorContracts,
    pub memory_table_fill_http_error_contracts: MemoryTableFillHttpErrorContracts,
    pub character_http_error_contracts: CharacterHttpErrorContracts,
    pub calendar_contracts: CalendarContracts,
    pub sticker_contracts: StickerContracts,
    pub error_report_contracts: ErrorReportContracts,
    pub user_profile_contracts: UserProfileContracts,
    pub character_read_contracts: CharacterReadContracts,
    pub character_write_contracts: CharacterWriteContracts,
    pub character_conversation_contracts: CharacterConversationContracts,
    pub provider_credential_read_contracts: ProviderCredentialReadContracts,
    pub model_preset_read_contracts: ModelPresetReadContracts,
    pub prompt_read_contracts: PromptReadContracts,
    pub provider_model_prompt_contracts: ProviderModelPromptContracts,
    pub conversation_read_contracts: ConversationReadContracts,
    pub conversation_http_error_contracts: ConversationHttpErrorContracts,
    pub message_history_read_contracts: MessageHistoryPageContract,
}

pub fn health_payload() -> HealthPayload {
    HealthPayload { status: "ok" }
}

pub fn parity_contracts_payload() -> ParityContractsPayload {
    ParityContractsPayload {
        runtime_modes: RuntimeMode::ALL.map(RuntimeMode::as_str).to_vec(),
        write_owner: "python",
        production_write_allowed: false,
        async_job_statuses: AsyncJobStatus::ALL.map(AsyncJobStatus::as_str).to_vec(),
        chat_sse_events: ChatSseEventName::ALL.map(ChatSseEventName::as_str).to_vec(),
        memory_recall_steps: MemoryRecallStep::ALL.map(MemoryRecallStep::as_str).to_vec(),
        memory_retrieve_required_filters: MEMORY_RETRIEVE_CONTRACT.required_filters.to_vec(),
        memory_retrieve_format_prefix: MEMORY_RETRIEVE_CONTRACT.format_prefix,
        auth_token_kinds: TokenKind::ALL.map(TokenKind::as_str).to_vec(),
        provider_adapter_kinds: AdapterKind::ALL.map(AdapterKind::as_str).to_vec(),
        candidate_write_domains: CandidateWriteDomain::ALL
            .map(CandidateWriteDomain::as_str)
            .to_vec(),
        hybrid_candidate_domain_owner_chain: hybrid_candidate_domain_owner_chain_contracts(),
        runtime_domain_ownership: runtime_domain_ownership_contracts(),
        runtime_job_queue_contracts: runtime_job_queue_contracts(),
        public_route_family_migration_contracts: public_route_family_migration_contracts(),
        storage_artifact_handoff_contracts: storage_artifact_handoff_contracts(),
        backup_list_contracts: backup_list_contracts(),
        backup_job_status_contracts: async_job_backup_job_status_contracts(),
        backup_start_contracts: backup_start_contracts(),
        export_download_missing_file_contracts: export_download_missing_file_contracts(),
        export_download_not_ready_contracts: export_download_not_ready_contracts(),
        export_history_contracts: export_history_contracts(),
        export_start_contracts: export_start_contracts(),
        import_error_contracts: import_error_contracts(),
        import_success_contracts: import_success_contracts(),
        restore_error_contracts: restore_error_contracts(),
        restore_start_contracts: restore_start_contracts(),
        memory_rebuild_contract_catalog: memory_rebuild_contract_catalog(),
        memory_route_family_contracts: memory_route_family_contracts(),
        provider_validation_contracts: provider_validation_contracts(),
        provider_model_policy_contracts: provider_model_policy_contracts(),
        prompt_variable_catalog_contracts: prompt_variable_catalog_contracts(),
        prompt_default_scaffolding_contracts: prompt_default_scaffolding_contracts(),
        prompt_http_error_contracts: prompt_http_error_contracts(),
        model_preset_contracts: model_preset_contracts(),
        settings_model_preset_validation_contracts: settings_model_preset_validation_contracts(),
        model_preset_http_error_contracts: model_preset_http_error_contracts(),
        provider_credential_http_error_contracts: provider_credential_http_error_contracts(),
        memory_table_fill_http_error_contracts: memory_table_fill_http_error_contracts(),
        character_http_error_contracts: character_http_error_contracts(),
        calendar_contracts: calendar_contracts(),
        sticker_contracts: sticker_contracts(),
        error_report_contracts: error_report_contracts(),
        user_profile_contracts: user_profile_contracts(),
        character_read_contracts: character_read_contracts(),
        character_write_contracts: character_write_contracts(),
        character_conversation_contracts: character_conversation_contracts(),
        provider_credential_read_contracts: provider_credential_read_contracts(),
        model_preset_read_contracts: model_preset_read_contracts(),
        prompt_read_contracts: prompt_read_contracts(),
        provider_model_prompt_contracts: provider_model_prompt_contracts(),
        conversation_read_contracts: conversation_read_contracts(),
        conversation_http_error_contracts: conversation_http_error_contracts(),
        message_history_read_contracts: message_history_read_contracts(),
    }
}

pub fn build_router(state: AppState) -> Router {
    let _gate = OwnershipGate::new(state.ownership_mode);
    let internal_auth_state = state.clone();

    let cors = {
        use axum::http::{HeaderValue, Method, header};
        use tower_http::cors::{AllowOrigin, CorsLayer};
        let origins: Vec<HeaderValue> = state
            .cors_origins
            .iter()
            .filter_map(|o| o.parse().ok())
            .collect();
        CorsLayer::new()
            .allow_origin(AllowOrigin::list(origins))
            .allow_methods([
                Method::GET,
                Method::POST,
                Method::PUT,
                Method::PATCH,
                Method::DELETE,
                Method::OPTIONS,
            ])
            .allow_headers([header::CONTENT_TYPE, header::AUTHORIZATION])
            .allow_credentials(true)
    };

    let public_api = crate::public_api::build_public_api_router();

    Router::new()
        .merge(public_api)
        .route("/health", get(|| async move { Json(health_payload()) }))
        .route("/healthz", get(|| async move { Json(health_payload()) }))
        .route(
            "/_internal/candidate-write/message-start",
            post(candidate_write_message_start),
        )
        .route(
            "/_internal/candidate-write/chat-finalize",
            post(candidate_write_chat_finalize),
        )
        .route(
            "/_internal/candidate-write/message-content",
            post(candidate_write_message_content),
        )
        .route(
            "/_internal/candidate-write/message-cancel",
            post(candidate_write_message_cancel),
        )
        .route(
            "/_internal/candidate-write/token-usage",
            post(candidate_write_token_usage),
        )
        .route(
            "/_internal/candidate-write/memory-writeback",
            post(candidate_write_memory_writeback),
        )
        .route(
            "/_internal/candidate-write/memory-rebuild-runtime/start",
            post(candidate_write_memory_rebuild_runtime_start),
        )
        .route(
            "/_internal/candidate-write/memory-rebuild-runtime/cancel",
            post(candidate_write_memory_rebuild_runtime_cancel),
        )
        .route(
            "/_internal/candidate-write/memory-rebuild-runtime/start-gate",
            post(candidate_write_memory_rebuild_runtime_start_gate),
        )
        .route(
            "/_internal/candidate-write/backup-restore/vector-rebuilds/enqueue",
            post(candidate_write_backup_restore_vector_rebuilds_enqueue),
        )
        .route(
            "/_internal/candidate-write/memory-writeback-prepare",
            post(candidate_write_memory_writeback_prepare),
        )
        .route(
            "/_internal/candidate-write/memory-writeback-embed",
            post(candidate_write_memory_writeback_embed),
        )
        .route(
            "/_internal/candidate-write/text-generate",
            post(candidate_write_text_generate),
        )
        .route(
            "/_internal/candidate-write/memory-writeback-store",
            post(candidate_write_memory_writeback_store),
        )
        .route(
            "/_internal/candidate-write/memory-writeback-progress",
            post(candidate_write_memory_writeback_progress),
        )
        .route(
            "/_internal/candidate-write/memory-writeback-compress",
            post(candidate_write_memory_writeback_compress),
        )
        .route(
            "/_internal/candidate-write/memory-writeback-execute",
            post(candidate_write_memory_writeback_execute),
        )
        .route(
            "/_internal/candidate-write/memory-writeback/due-auto-fill-foundation",
            post(candidate_write_memory_writeback_due_auto_fill_foundation),
        )
        .route(
            "/_internal/candidate-write/memory-table-fill-parse",
            post(candidate_write_memory_table_fill_parse),
        )
        .route(
            "/_internal/candidate-write/memory-table-fill-apply",
            post(candidate_write_memory_table_fill_apply),
        )
        .route(
            "/_internal/candidate-write/memory-table-fill-embedding",
            post(candidate_write_memory_table_fill_embedding),
        )
        .route(
            "/_internal/candidate-write/memory-table-fill-batch-plan",
            post(candidate_write_memory_table_fill_batch_plan),
        )
        .route(
            "/_internal/candidate-write/memory-table-fill-finalize-plan",
            post(candidate_write_memory_table_fill_finalize_plan),
        )
        .route(
            "/_internal/candidate-write/memory-rebuild/table-fill-handoff/evaluate",
            post(candidate_write_memory_rebuild_table_fill_handoff_evaluate),
        )
        .route(
            "/_internal/candidate-write/scheduler/handoff/evaluate",
            post(candidate_write_scheduler_handoff_evaluate),
        )
        .route(
            "/_internal/candidate-write/worker/handoff/evaluate",
            post(candidate_write_worker_handoff_evaluate),
        )
        .route(
            "/_internal/candidate-write/restore/handoff/evaluate",
            post(candidate_write_restore_handoff_evaluate),
        )
        .route(
            "/_internal/candidate-write/error-log-cleanup/handoff/evaluate",
            post(candidate_write_error_log_cleanup_handoff_evaluate),
        )
        .route(
            CANDIDATE_CLEANUP_BACKUP_ARTIFACT_EVIDENCE_ROUTE,
            post(candidate_write_cleanup_backup_artifact_evidence),
        )
        .route(
            CANDIDATE_CLEANUP_EXPORT_ARTIFACT_EVIDENCE_ROUTE,
            post(candidate_write_cleanup_export_artifact_evidence),
        )
        .route(
            CANDIDATE_CLEANUP_RESTORE_ARTIFACT_EVIDENCE_ROUTE,
            post(candidate_write_cleanup_restore_artifact_evidence),
        )
        .route(
            CANDIDATE_CLEANUP_UPLOAD_MEDIA_GENERATED_IMAGE_EVIDENCE_ROUTE,
            post(candidate_write_cleanup_upload_media_generated_image_evidence),
        )
        .route(
            CANDIDATE_CLEANUP_HANDOFF_EVALUATE_ROUTE,
            post(candidate_write_cleanup_handoff_evaluate),
        )
        .route(
            CANDIDATE_CLEANUP_PARTIAL_ARTIFACT_WRITE_OBSERVATION_ROUTE,
            post(candidate_write_cleanup_partial_artifact_write_observation),
        )
        .route(
            CANDIDATE_CLEANUP_PARTIAL_ARTIFACT_WRITE_MATRIX_ROUTE,
            post(candidate_write_cleanup_partial_artifact_write_matrix),
        )
        .route(
            CANDIDATE_CLEANUP_PARTIAL_ARTIFACT_EVIDENCE_MATRIX_ROUTE,
            post(candidate_write_cleanup_partial_artifact_evidence_matrix),
        )
        .route(
            CANDIDATE_CLEANUP_PARTIAL_ARTIFACT_EVIDENCE_MATRIX_MATERIALIZE_ROUTE,
            post(candidate_write_cleanup_partial_artifact_evidence_matrix_materialize),
        )
        .route(
            CANDIDATE_CLEANUP_WRITE_STOP_OBSERVATION_ROUTE,
            post(candidate_write_cleanup_write_stop_observation),
        )
        .route(
            CANDIDATE_CLEANUP_OLD_CLEANUP_DISABLEMENT_OBSERVATION_ROUTE,
            post(candidate_write_cleanup_old_cleanup_disablement_observation),
        )
        .route(
            CANDIDATE_CLEANUP_ROLLBACK_DISCOVERABILITY_OBSERVATION_ROUTE,
            post(candidate_write_cleanup_rollback_discoverability_observation),
        )
        .route(
            CANDIDATE_CLEANUP_PREREQUISITE_PACKET_ROUTE,
            post(candidate_write_cleanup_prerequisite_packet),
        )
        .route(
            CANDIDATE_CLEANUP_PREREQUISITE_PACKET_MATERIALIZE_ROUTE,
            post(candidate_write_cleanup_prerequisite_packet_materialize),
        )
        .route(
            CANDIDATE_CLEANUP_PREREQUISITE_MATRIX_ROUTE,
            post(candidate_write_cleanup_prerequisite_matrix),
        )
        .route(
            CANDIDATE_CLEANUP_PREREQUISITE_MATRIX_MATERIALIZE_ROUTE,
            post(candidate_write_cleanup_prerequisite_matrix_materialize),
        )
        .route(
            CANDIDATE_CLEANUP_HANDOFF_CURRENT_SUMMARY_ROUTE,
            post(candidate_write_cleanup_handoff_current_summary),
        )
        .route(
            MEMORY_VECTOR_CLEAR_PREFLIGHT_ROUTE,
            post(memory_vector_clear_boundary_preflight),
        )
        .route(
            MEMORY_TABLE_FILL_AUTO_CONFIG_UPSERT_PREFLIGHT_ROUTE,
            post(memory_table_fill_auto_config_upsert_boundary_preflight),
        )
        .route(
            MEMORY_TABLE_SCHEME_CREATE_PREFLIGHT_ROUTE,
            post(memory_table_scheme_create_boundary_preflight),
        )
        .route(
            MEMORY_TABLE_SCHEME_UPDATE_PREFLIGHT_ROUTE,
            post(memory_table_scheme_update_boundary_preflight),
        )
        .route(
            MEMORY_TABLE_SCHEME_DELETE_PREFLIGHT_ROUTE,
            post(memory_table_scheme_delete_boundary_preflight),
        )
        .route(
            MEMORY_TABLE_SCHEME_DUPLICATE_PREFLIGHT_ROUTE,
            post(memory_table_scheme_duplicate_boundary_preflight),
        )
        .route(
            MEMORY_TABLE_FILL_SCHEME_CREATE_PREFLIGHT_ROUTE,
            post(memory_table_fill_scheme_create_boundary_preflight),
        )
        .route(
            MEMORY_TABLE_FILL_SCHEME_UPDATE_PREFLIGHT_ROUTE,
            post(memory_table_fill_scheme_update_boundary_preflight),
        )
        .route(
            MEMORY_TABLE_FILL_SCHEME_BLOCK_CREATE_PREFLIGHT_ROUTE,
            post(memory_table_fill_scheme_block_create_boundary_preflight),
        )
        .route(
            MEMORY_TABLE_FILL_SCHEME_BLOCK_UPDATE_PREFLIGHT_ROUTE,
            post(memory_table_fill_scheme_block_update_boundary_preflight),
        )
        .route(
            MEMORY_TABLE_FILL_SCHEME_BLOCK_DELETE_PREFLIGHT_ROUTE,
            post(memory_table_fill_scheme_block_delete_boundary_preflight),
        )
        .route(
            MEMORY_TABLE_FILL_SCHEME_BLOCK_REORDER_PREFLIGHT_ROUTE,
            post(memory_table_fill_scheme_block_reorder_boundary_preflight),
        )
        .route(
            "/_internal/memory-rebuild/control-plane/materialize",
            post(memory_rebuild_control_plane_materialize),
        )
        .route(
            "/_internal/memory-rebuild/control-plane/active",
            post(memory_rebuild_control_plane_active_lookup),
        )
        .route(
            "/_internal/memory-rebuild/control-plane/status",
            post(memory_rebuild_control_plane_status_lookup),
        )
        .route(
            "/_internal/memory-rebuild/control-plane/estimate",
            post(memory_rebuild_control_plane_estimate_lookup),
        )
        .route(
            "/_internal/memory-rebuild/control-plane/start-payload",
            post(memory_rebuild_control_plane_start_payload),
        )
        .route(
            "/_internal/memory-rebuild/control-plane/start-orchestration",
            post(memory_rebuild_control_plane_start_orchestration),
        )
        .route(
            "/_internal/memory-rebuild/control-plane/cancel-payload",
            post(memory_rebuild_control_plane_cancel_payload),
        )
        .route(
            "/_internal/memory-rebuild/control-plane/cancel-lookup",
            post(memory_rebuild_control_plane_cancel_lookup),
        )
        .route(
            "/_internal/memory-rebuild/control-plane/cancel-orchestration",
            post(memory_rebuild_control_plane_cancel_orchestration),
        )
        .route(
            "/_internal/memory-rebuild/control-plane/error/start-conflict/materialize",
            post(memory_rebuild_http_start_conflict_materialize),
        )
        .route(
            "/_internal/memory-rebuild/control-plane/error/status-not-found/materialize",
            post(memory_rebuild_http_status_not_found_materialize),
        )
        .route(
            "/_internal/memory-rebuild/control-plane/error/cancel-not-found/materialize",
            post(memory_rebuild_http_cancel_not_found_materialize),
        )
        .route(
            "/_internal/memory-rebuild/control-plane/error/start-enqueue-failure/materialize",
            post(memory_rebuild_http_start_enqueue_failure_materialize),
        )
        .route(
            "/_internal/backup/job-status/materialize",
            post(backup_job_status_materialize),
        )
        .route(
            "/_internal/backup/job-status/error/not-found/materialize",
            post(backup_job_status_not_found_materialize),
        )
        .route(
            "/_internal/backup/job-status/lookup",
            post(backup_job_status_lookup),
        )
        .route(
            "/_internal/backup/export-history/materialize",
            post(export_history_materialize),
        )
        .route(
            "/_internal/backup/export-history/lookup",
            post(export_history_lookup),
        )
        .route(
            "/_internal/backup/list/materialize",
            post(backup_list_materialize),
        )
        .route("/_internal/backup/list/lookup", post(backup_list_lookup))
        .route(
            "/_internal/backup/backup-start/materialize",
            post(backup_start_materialize),
        )
        .route(
            "/_internal/backup/export-start/materialize",
            post(export_start_materialize),
        )
        .route(
            "/_internal/candidate-write/backup/start",
            post(candidate_write_backup_start),
        )
        .route(
            "/_internal/candidate-write/export/start",
            post(candidate_write_export_start),
        )
        .route(
            "/_internal/candidate-write/restore/start",
            post(candidate_write_restore_start),
        )
        .route(
            "/_internal/candidate-write/restore/archive-preflight",
            post(candidate_write_restore_archive_preflight),
        )
        .route(
            "/_internal/candidate-write/restore/import-archive-preflight",
            post(candidate_write_import_archive_preflight),
        )
        .route(
            "/_internal/candidate-write/restore/upload-stage",
            post(candidate_write_restore_upload_stage),
        )
        .route(
            "/_internal/candidate-write/restore/import-upload-stage",
            post(candidate_write_import_upload_stage),
        )
        .route(
            "/_internal/candidate-write/restore/closeout-plan",
            post(candidate_write_restore_closeout_plan),
        )
        .route(
            CANDIDATE_CLEANUP_RETENTION_PREVIEW_ROUTE,
            post(candidate_write_cleanup_retention_preview),
        )
        .route(
            CANDIDATE_CLEANUP_RETENTION_EXECUTE_ROUTE,
            post(candidate_write_cleanup_retention_execute),
        )
        .route(
            CANDIDATE_CLEANUP_QUARANTINE_ROLLBACK_DRILL_ROUTE,
            post(candidate_write_cleanup_quarantine_rollback_drill),
        )
        .route(
            "/_internal/backup/restore-start/materialize",
            post(restore_start_materialize),
        )
        .route(
            "/_internal/backup/restore-error/backup-not-found/materialize",
            post(restore_backup_not_found_materialize),
        )
        .route(
            "/_internal/backup/import-success/materialize",
            post(import_success_materialize),
        )
        .route(
            "/_internal/backup/import-error/invalid-archive/materialize",
            post(import_invalid_archive_materialize),
        )
        .route(
            "/_internal/backup/import-error/archive-too-large/materialize",
            post(import_archive_too_large_materialize),
        )
        .route(
            "/_internal/backup/export-download/not-ready/materialize",
            post(export_download_not_ready_materialize),
        )
        .route(
            "/_internal/backup/export-download/missing-file/materialize",
            post(export_download_missing_file_materialize),
        )
        .route(
            "/_internal/media/storage-path/materialize",
            post(media_storage_path_materialize),
        )
        .route("/_internal/media/file/write", post(media_file_write))
        .route("/_internal/media/file/delete", post(media_file_delete))
        .route(
            "/_internal/media/file/visibility",
            post(media_file_visibility),
        )
        .route("/_internal/media/asset/create", post(media_asset_create))
        .route("/_internal/media/asset/delete", post(media_asset_delete))
        .route("/_internal/media/asset/list", post(media_asset_list))
        .route("/_internal/media/asset/lookup", post(media_asset_lookup))
        .route(
            "/_internal/media/upload/public-route-candidate/validate",
            post(media_upload_public_route_candidate_validate),
        )
        .route(
            "/_internal/media/upload/public-route/prepare",
            post(media_upload_public_route_prepare),
        )
        .route("/_internal/media/upload/create", post(media_upload_create))
        .route("/_internal/media/upload/delete", post(media_upload_delete))
        .route(
            "/_internal/media/generated-image/upload-link",
            post(generated_image_upload_link),
        )
        .route(
            "/_internal/media/generated-image/rollback-visibility/prepare",
            post(generated_image_rollback_visibility_prepare),
        )
        .route(
            "/_internal/message-media/owner-gate",
            post(message_media_owner_gate),
        )
        .route("/_internal/message-media/link", post(message_media_link))
        .route(
            "/_internal/provider-validation/plan",
            post(provider_validation_plan),
        )
        .route(
            "/_internal/provider-validation/result",
            post(provider_validation_result),
        )
        .route(
            "/_internal/provider-model-policy/lookup",
            post(provider_model_policy_lookup),
        )
        .route(
            "/_internal/providers/credentials/read-contracts",
            get(|| async move { Json(provider_credential_read_contracts()) }),
        )
        .route(
            "/_internal/providers/credentials/error/not-found/materialize",
            post(provider_credential_not_found_materialize),
        )
        .route(
            "/_internal/memory/table-fill/error/scheme-not-found/materialize",
            post(memory_table_fill_scheme_not_found_materialize),
        )
        .route(
            "/_internal/memory/table-fill/error/block-not-found/materialize",
            post(memory_table_fill_block_not_found_materialize),
        )
        .route(
            "/_internal/memory/route-family/contracts",
            get(memory_route_family_contracts_materialize),
        )
        .route(
            "/_internal/prompts/variable-catalog",
            get(|| async move { Json(prompt_variable_catalog_contracts()) }),
        )
        .route(
            "/_internal/prompts/read-contracts",
            get(|| async move { Json(prompt_read_contracts()) }),
        )
        .route(
            "/_internal/prompts/default-scaffolding",
            get(|| async move { Json(prompt_default_scaffolding_contracts()) }),
        )
        .route(
            "/_internal/prompts/error/block-not-found/materialize",
            post(prompt_block_not_found_materialize),
        )
        .route(
            "/_internal/prompts/error/template-not-found/materialize",
            post(prompt_template_not_found_materialize),
        )
        .route(
            "/_internal/prompts/error/scheme-not-found/materialize",
            post(prompt_scheme_not_found_materialize),
        )
        .route(
            "/_internal/model-presets/request-filter",
            post(model_preset_request_filter),
        )
        .route(
            "/_internal/model-presets/read-contracts",
            get(|| async move { Json(model_preset_read_contracts()) }),
        )
        .route(
            "/_internal/model-presets/canonical-type",
            post(model_preset_canonical_type),
        )
        .route(
            "/_internal/model-presets/error/not-found/materialize",
            post(model_preset_not_found_materialize),
        )
        .route(
            "/_internal/settings-models/validate-preset",
            post(settings_model_preset_validation),
        )
        .route(
            "/_internal/provider-model-prompt/contracts",
            get(|| async move { Json(provider_model_prompt_contracts()) }),
        )
        .route(
            "/_internal/character-memory/recall/create-payload",
            post(character_memory_recall_create_payload),
        )
        .route(
            "/_internal/character-memory/recall/update-payload",
            post(character_memory_recall_update_payload),
        )
        .route(
            "/_internal/character-memory/recall/response-payload",
            post(character_memory_recall_response_payload),
        )
        .route(
            "/_internal/character-memory/toggles/apply",
            post(character_memory_toggle_apply),
        )
        .route(
            "/_internal/calendar/contracts",
            get(|| async move { Json(calendar_contracts()) }),
        )
        .route(
            "/_internal/stickers/contracts",
            get(|| async move { Json(sticker_contracts()) }),
        )
        .route(
            "/_internal/error-reports/contracts",
            get(|| async move { Json(error_report_contracts()) }),
        )
        .route(
            "/_internal/user-profiles/contracts",
            get(|| async move { Json(user_profile_contracts()) }),
        )
        .route(
            "/_internal/characters/read-contracts",
            get(|| async move { Json(character_read_contracts()) }),
        )
        .route(
            "/_internal/characters/write-contracts",
            get(|| async move { Json(character_write_contracts()) }),
        )
        .route(
            "/_internal/characters/write-defaults/create-payload",
            post(character_write_defaults_create_payload),
        )
        .route(
            CHARACTER_CREATE_PREFLIGHT_ROUTE,
            post(character_create_boundary_preflight),
        )
        .route(
            "/_internal/characters/write-defaults/update-payload",
            post(character_write_defaults_update_payload),
        )
        .route(
            CHARACTER_UPDATE_PREFLIGHT_ROUTE,
            post(character_update_boundary_preflight),
        )
        .route(
            CHARACTER_DELETE_PREFLIGHT_ROUTE,
            post(character_delete_boundary_preflight),
        )
        .route(
            "/_internal/character-conversations/contracts",
            get(|| async move { Json(character_conversation_contracts()) }),
        )
        .route(
            "/_internal/conversations/read-contracts",
            get(|| async move { Json(conversation_read_contracts()) }),
        )
        .route(
            CONVERSATION_CREATE_PREFLIGHT_ROUTE,
            post(conversation_create_boundary_preflight),
        )
        .route(
            CONVERSATION_UPDATE_PREFLIGHT_ROUTE,
            post(conversation_update_boundary_preflight),
        )
        .route(
            CONVERSATION_BRANCH_SWITCH_PREFLIGHT_ROUTE,
            post(conversation_branch_switch_boundary_preflight),
        )
        .route(
            CONVERSATION_MESSAGE_EDIT_PREFLIGHT_ROUTE,
            post(conversation_message_edit_boundary_preflight),
        )
        .route(
            CONVERSATION_MESSAGE_DELETE_PREFLIGHT_ROUTE,
            post(conversation_message_delete_boundary_preflight),
        )
        .route(
            CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_ROUTE,
            post(conversation_message_batch_delete_boundary_preflight),
        )
        .route(
            CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_ROUTE,
            post(conversation_message_regenerate_boundary_preflight),
        )
        .route(
            CONVERSATION_MESSAGE_SEND_PREFLIGHT_ROUTE,
            post(conversation_message_send_boundary_preflight),
        )
        .route(
            CONVERSATION_CHAT_IMPORT_PREFLIGHT_ROUTE,
            post(conversation_chat_import_boundary_preflight),
        )
        .route(
            CONVERSATION_DELETE_PREFLIGHT_ROUTE,
            post(conversation_delete_boundary_preflight),
        )
        .route(
            "/_internal/characters/error/not-found/materialize",
            post(character_not_found_materialize),
        )
        .route(
            "/_internal/conversations/message-history/read-contracts",
            get(|| async move { Json(message_history_read_contracts()) }),
        )
        .route(
            "/_internal/conversations/error/not-found/materialize",
            post(conversation_not_found_materialize),
        )
        .route(
            "/_internal/conversations/error/message-not-found/materialize",
            post(conversation_message_not_found_materialize),
        )
        .route(
            "/_internal/parity-contracts",
            get(|| async move { Json(parity_contracts_payload()) }),
        )
        .route("/runtime/state", get(runtime_state_endpoint))
        .route("/runtime/metrics", get(runtime_metrics_endpoint))
        .route("/_internal/runtime-state", get(runtime_state_endpoint))
        .with_state(state)
        .layer(cors)
        .layer(middleware::from_fn_with_state(
            internal_auth_state,
            require_candidate_write_service_auth,
        ))
}

async fn require_candidate_write_service_auth(
    State(state): State<AppState>,
    request: Request,
    next: Next,
) -> Response {
    let path = request.uri().path();
    if path != CANDIDATE_WRITE_PATH && !path.starts_with(CANDIDATE_WRITE_PATH_PREFIX) {
        return next.run(request).await;
    }

    if state.internal_service_token.is_empty() {
        return (
            StatusCode::INTERNAL_SERVER_ERROR,
            Json(ErrorPayload {
                error: "internal service authentication is not configured".to_string(),
            }),
        )
            .into_response();
    }

    let authorized = request
        .headers()
        .get(BLACKBOX_INTERNAL_SERVICE_TOKEN_HEADER)
        .and_then(|value| value.to_str().ok())
        .is_some_and(|provided| {
            internal_service_token_matches(provided, &state.internal_service_token)
        });
    if !authorized {
        return (
            StatusCode::UNAUTHORIZED,
            Json(ErrorPayload {
                error: "unauthorized internal service request".to_string(),
            }),
        )
            .into_response();
    }

    next.run(request).await
}

fn internal_service_token_matches(provided: &str, expected: &str) -> bool {
    let provided_digest = Sha256::digest(provided.as_bytes());
    let expected_digest = Sha256::digest(expected.as_bytes());
    provided_digest[..].ct_eq(&expected_digest[..]).into()
}

fn build_optional_redis_client(
    config_redis_url: &str,
    fallback_redis_url: Option<String>,
) -> Result<Option<redis::Client>, CandidateWriteError> {
    let redis_url = if !config_redis_url.trim().is_empty() {
        Some(config_redis_url.trim().to_owned())
    } else {
        fallback_redis_url.filter(|value| !value.trim().is_empty())
    };

    redis_url
        .map(|value| redis::Client::open(value.as_str()).map_err(CandidateWriteError::Redis))
        .transpose()
}

fn runtime_config_summary(state: &AppState) -> RuntimeProductionConfigSummary {
    RuntimeProductionConfigSummary {
        database_configured: state.db_pool.is_some(),
        redis_configured: state.redis_client.is_some(),
        storage_path: state.storage_path.clone(),
        cors_origins: state.cors_origins.clone(),
        max_upload_size_mb: state.max_upload_size_mb,
        storage_cleanup_owner_enabled: state.storage_cleanup_owner_enabled,
        rust_restore_executor_enabled: state.rust_restore_executor_enabled,
        auth_secret_configured: state.auth_settings.is_some(),
        encryption_key_configured: state.encryption_key_b64.is_some(),
        auth_config: state
            .auth_settings
            .as_ref()
            .map(|settings| RuntimeAuthConfigSummary {
                jwt_algorithm: format!("{:?}", settings.algorithm),
                access_ttl_minutes: settings.access_ttl_minutes,
                refresh_ttl_days: settings.refresh_ttl_days,
                bcrypt_cost: state.bcrypt_cost,
            })
            .unwrap_or_else(|| {
                let defaults = crate::observability::default_runtime_production_config_summary();
                RuntimeAuthConfigSummary {
                    bcrypt_cost: state.bcrypt_cost,
                    ..defaults.auth_config
                }
            }),
        provider_validation_public_https_only: state.provider_validation_public_https_only,
        openai_compat_litellm_enabled: state.openai_compat_litellm_enabled,
        runtime_queue_names: RuntimeQueueConfigSummary {
            task_queue_name: state.task_queue_name.clone(),
            memory_writeback_queue_name: state.memory_writeback_queue_name.clone(),
            memory_rebuild_queue_name: state.memory_rebuild_queue_name.clone(),
            export_queue_name: state.export_queue_name.clone(),
            backup_queue_name: state.backup_queue_name.clone(),
            restore_queue_name: state.restore_queue_name.clone(),
            moments_queue_name: state.moments_queue_name.clone(),
            moments_dead_letter_queue_name: state.moments_dead_letter_queue_name.clone(),
            diary_queue_name: state.diary_queue_name.clone(),
            diary_dead_letter_queue_name: state.diary_dead_letter_queue_name.clone(),
            error_log_cleanup_queue_name: state.error_log_cleanup_queue_name.clone(),
            error_log_cleanup_dead_letter_queue_name: state
                .error_log_cleanup_dead_letter_queue_name
                .clone(),
        },
    }
}

async fn runtime_state_endpoint(State(state): State<AppState>) -> Json<RuntimeStatePayload> {
    Json(runtime_state_payload_with_config(
        state.ownership_mode,
        runtime_config_summary(&state),
    ))
}

async fn runtime_metrics_endpoint(State(state): State<AppState>) -> Json<RuntimeMetricsPayload> {
    Json(runtime_metrics_payload_with_runtime_gates(
        state.ownership_mode,
        runtime_job_queue_metrics_for_state(&state).await,
        runtime_scheduler_metrics_for_state(&state).await,
        python_runtime_gates_from_env(),
    ))
}

async fn runtime_job_queue_metrics_for_state(state: &AppState) -> RuntimeJobQueueMetricsPayload {
    let names = RuntimeJobQueueMetricNames {
        task_queue_name: state.task_queue_name.clone(),
        memory_writeback_queue_name: state.memory_writeback_queue_name.clone(),
        memory_rebuild_queue_name: state.memory_rebuild_queue_name.clone(),
        export_queue_name: state.export_queue_name.clone(),
        backup_queue_name: state.backup_queue_name.clone(),
        restore_queue_name: state.restore_queue_name.clone(),
        moments_queue_name: state.moments_queue_name.clone(),
        moments_dead_letter_queue_name: state.moments_dead_letter_queue_name.clone(),
        diary_queue_name: state.diary_queue_name.clone(),
        diary_dead_letter_queue_name: state.diary_dead_letter_queue_name.clone(),
        error_log_cleanup_queue_name: state.error_log_cleanup_queue_name.clone(),
        error_log_cleanup_dead_letter_queue_name: state
            .error_log_cleanup_dead_letter_queue_name
            .clone(),
    };
    let Some(client) = &state.redis_client else {
        return runtime_job_queue_metrics_with_status(
            names,
            "redis_not_configured",
            Some("redis client is not configured for runtime metrics".to_string()),
        );
    };

    match observe_runtime_job_queue_metrics(client, &names).await {
        Ok(metrics) => metrics,
        Err(error) => {
            runtime_job_queue_metrics_with_status(names, "redis_error", Some(error.to_string()))
        }
    }
}

async fn observe_runtime_job_queue_metrics(
    client: &redis::Client,
    names: &RuntimeJobQueueMetricNames,
) -> redis::RedisResult<RuntimeJobQueueMetricsPayload> {
    let mut conn = client.get_multiplexed_async_connection().await?;
    let mut queues = Vec::new();
    for target in runtime_job_queue_metric_targets(names) {
        queues.push(observe_runtime_job_queue_metric(&mut conn, target).await?);
    }

    Ok(RuntimeJobQueueMetricsPayload {
        queues,
        stop_line: crate::RUNTIME_JOB_QUEUE_METRICS_STOP_LINE,
    })
}

async fn observe_runtime_job_queue_metric<C>(
    conn: &mut C,
    mut metric: RuntimeJobQueueMetric,
) -> redis::RedisResult<RuntimeJobQueueMetric>
where
    C: redis::aio::ConnectionLike + Send,
{
    let queue_depth: i64 = redis::cmd("LLEN")
        .arg(&metric.queue_name)
        .query_async(conn)
        .await?;
    metric.queue_depth = Some(queue_depth);
    if let Some(processing_queue_name) = &metric.processing_queue_name {
        let processing_queue_depth: i64 = redis::cmd("LLEN")
            .arg(processing_queue_name)
            .query_async(conn)
            .await?;
        metric.processing_queue_depth = Some(processing_queue_depth);
    }
    if let Some(processing_deadline_set_name) = &metric.processing_deadline_set_name {
        let processing_deadline_depth: i64 = redis::cmd("ZCARD")
            .arg(processing_deadline_set_name)
            .query_async(conn)
            .await?;
        metric.processing_deadline_depth = Some(processing_deadline_depth);
    }
    if let Some(dead_letter_queue_name) = &metric.dead_letter_queue_name {
        let dead_letter_depth: i64 = redis::cmd("LLEN")
            .arg(dead_letter_queue_name)
            .query_async(conn)
            .await?;
        metric.dead_letter_depth = Some(dead_letter_depth);
    }
    metric.observation_status = "ok".to_string();
    Ok(metric)
}

async fn runtime_scheduler_metrics_for_state(state: &AppState) -> RuntimeSchedulerMetricsPayload {
    let Some(client) = &state.redis_client else {
        return runtime_scheduler_metrics_with_status(
            "redis_not_configured",
            Some("redis client is not configured for scheduler metrics".to_string()),
        );
    };

    match observe_runtime_scheduler_metrics(client).await {
        Ok(metrics) => metrics,
        Err(error) => runtime_scheduler_metrics_with_status("redis_error", Some(error.to_string())),
    }
}

async fn observe_runtime_scheduler_metrics(
    client: &redis::Client,
) -> redis::RedisResult<RuntimeSchedulerMetricsPayload> {
    let mut conn = client.get_multiplexed_async_connection().await?;
    let mut scheduler_domains = Vec::new();
    for target in runtime_scheduler_metric_targets() {
        scheduler_domains.push(observe_runtime_scheduler_metric(&mut conn, target).await?);
    }

    Ok(RuntimeSchedulerMetricsPayload {
        scheduler_domains,
        stop_line: crate::RUNTIME_SCHEDULER_METRICS_STOP_LINE,
    })
}

async fn observe_runtime_scheduler_metric<C>(
    conn: &mut C,
    mut metric: RuntimeSchedulerMetric,
) -> redis::RedisResult<RuntimeSchedulerMetric>
where
    C: redis::aio::ConnectionLike + Send,
{
    let keys: Vec<String> = redis::cmd("KEYS")
        .arg(&metric.lock_key_pattern)
        .query_async(conn)
        .await?;
    metric.observed_active_locks = Some(keys.len());
    metric.sample_lock_keys = keys.into_iter().take(5).collect();
    metric.observation_status = "ok".to_string();
    Ok(metric)
}

pub fn build_app_state_from_config(
    config: &CandidateWriteConfig,
) -> Result<AppState, CandidateWriteError> {
    let candidate_write = if matches!(config.runtime_mode, RuntimeMode::CandidateWrite) {
        Some(Arc::new(build_live_candidate_write_service(config)?) as Arc<dyn CandidateWritePort>)
    } else {
        None
    };
    let backup_job_status_lookup =
        build_async_job_backup_status_lookup_service(&config.database_url, &config.storage_path)
            .map_err(|err| match err {
                AsyncJobBackupStatusLookupError::Database(source) => {
                    CandidateWriteError::Database(source)
                }
                AsyncJobBackupStatusLookupError::NotFound => CandidateWriteError::NotFound(
                    "backup job status lookup service missing".to_string(),
                ),
            })?;
    let export_history_lookup =
        build_async_job_export_history_lookup_service(&config.database_url, &config.storage_path)
            .map_err(|err| match err {
            ExportHistoryLookupError::Database(source) => CandidateWriteError::Database(source),
        })?;
    let backup_list_lookup = build_backup_list_lookup_service(&config.storage_path);
    let memory_rebuild_lookup =
        build_memory_rebuild_lookup_service(&config.database_url).map_err(|err| match err {
            MemoryRebuildLookupError::Database(source) => CandidateWriteError::Database(source),
            MemoryRebuildLookupError::CharacterNotFound => {
                CandidateWriteError::NotFound("Ai Character not found".to_string())
            }
            MemoryRebuildLookupError::CancelNotFound => CandidateWriteError::NotFound(
                "memory rebuild cancel lookup service missing".to_string(),
            ),
            MemoryRebuildLookupError::NotFound => {
                CandidateWriteError::NotFound("memory rebuild lookup service missing".to_string())
            }
        })?;
    let db_pool = sqlx::postgres::PgPoolOptions::new()
        .max_connections(10)
        .connect_lazy(&config.database_url)
        .map_err(CandidateWriteError::Database)?;

    let redis_client = build_optional_redis_client(&config.redis_url, None)?;

    let cors_origins = config.cors_origins.clone();

    let auth_settings = blackbox_auth::AuthTokenSettings::hs256(
        config.auth_secret_key.clone(),
        config.auth_access_ttl_minutes,
        config.auth_refresh_ttl_days,
    );
    let encryption_key_b64 = if config.encryption_key_b64.trim().is_empty() {
        None
    } else {
        Some(config.encryption_key_b64.clone())
    };

    Ok(AppState {
        ownership_mode: config.runtime_mode,
        internal_service_token: config.internal_service_token.clone(),
        candidate_write,
        memory_rebuild_lookup: Some(memory_rebuild_lookup),
        backup_job_status_lookup: Some(backup_job_status_lookup),
        export_history_lookup: Some(export_history_lookup),
        backup_list_lookup: Some(backup_list_lookup),
        storage_path: config.storage_path.clone(),
        cors_origins,
        max_upload_size_mb: config.max_upload_size_mb,
        provider_validation_public_https_only: config.provider_validation_public_https_only,
        openai_compat_litellm_enabled: config.openai_compat_litellm_enabled,
        storage_cleanup_owner_enabled: config.storage_cleanup_owner_enabled,
        rust_restore_executor_enabled: config.rust_restore_executor_enabled,
        task_queue_name: config.task_queue_name.clone(),
        memory_writeback_queue_name: config.memory_writeback_queue_name.clone(),
        memory_rebuild_queue_name: config.memory_rebuild_queue_name.clone(),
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
        db_pool: Some(db_pool),
        redis_client,
        auth_settings: Some(auth_settings),
        bcrypt_cost: config.bcrypt_cost,
        encryption_key_b64,
    })
}

async fn candidate_write_message_start(
    State(state): State<AppState>,
    Json(request): Json<CandidateMessageStartRequest>,
) -> Result<Json<CandidateMessageStartResponse>, (StatusCode, Json<ErrorPayload>)> {
    let service = state
        .candidate_write
        .clone()
        .ok_or_else(|| internal_error("candidate write service is not configured"))?;
    service
        .create_message_start(&request)
        .await
        .map(Json)
        .map_err(map_candidate_write_error)
}

async fn candidate_write_chat_finalize(
    State(state): State<AppState>,
    Json(request): Json<CandidateChatFinalizeRequest>,
) -> Result<Json<CandidateChatFinalizeResponse>, (StatusCode, Json<ErrorPayload>)> {
    let service = state
        .candidate_write
        .clone()
        .ok_or_else(|| internal_error("candidate write service is not configured"))?;
    service
        .finalize_chat_message(&request)
        .await
        .map(Json)
        .map_err(map_candidate_write_error)
}

async fn candidate_write_message_content(
    State(state): State<AppState>,
    Json(request): Json<CandidateMessageContentRequest>,
) -> Result<Json<CandidateMessageContentResponse>, (StatusCode, Json<ErrorPayload>)> {
    let service = state
        .candidate_write
        .clone()
        .ok_or_else(|| internal_error("candidate write service is not configured"))?;
    service
        .persist_chat_message_content(&request)
        .await
        .map(Json)
        .map_err(map_candidate_write_error)
}

async fn candidate_write_message_cancel(
    State(state): State<AppState>,
    Json(request): Json<CandidateMessageCancelRequest>,
) -> Result<Json<CandidateMessageCancelResponse>, (StatusCode, Json<ErrorPayload>)> {
    let service = state
        .candidate_write
        .clone()
        .ok_or_else(|| internal_error("candidate write service is not configured"))?;
    service
        .cancel_chat_message(&request)
        .await
        .map(Json)
        .map_err(map_candidate_write_error)
}

async fn candidate_write_token_usage(
    State(state): State<AppState>,
    Json(plan): Json<blackbox_runtime_kernel::ChatStreamWritePlan>,
) -> Result<Json<CandidateTokenLedgerEntry>, (StatusCode, Json<ErrorPayload>)> {
    let service = state
        .candidate_write
        .clone()
        .ok_or_else(|| internal_error("candidate write service is not configured"))?;
    service
        .record_token_usage(&plan)
        .await
        .map(Json)
        .map_err(map_candidate_write_error)
}

async fn candidate_write_memory_writeback(
    State(state): State<AppState>,
    Json(request): Json<CandidateMemoryWritebackEnqueueRequest>,
) -> Result<Json<CandidateMemoryWritebackStatus>, (StatusCode, Json<ErrorPayload>)> {
    let service = state
        .candidate_write
        .clone()
        .ok_or_else(|| internal_error("candidate write service is not configured"))?;
    service
        .enqueue_memory_writeback(&request.command, request.message_id)
        .await
        .map(Json)
        .map_err(map_candidate_write_error)
}

async fn candidate_write_memory_rebuild_runtime_start(
    State(state): State<AppState>,
    Json(request): Json<CandidateMemoryRebuildRuntimeStartRequest>,
) -> Result<Json<CandidateMemoryRebuildRuntimeStartResponse>, (StatusCode, Json<ErrorPayload>)> {
    let service = state
        .candidate_write
        .clone()
        .ok_or_else(|| internal_error("candidate write service is not configured"))?;
    service
        .start_memory_rebuild_runtime(&request)
        .await
        .map(Json)
        .map_err(map_candidate_write_error)
}

async fn candidate_write_memory_rebuild_runtime_cancel(
    State(state): State<AppState>,
    Json(request): Json<CandidateMemoryRebuildRuntimeCancelRequest>,
) -> Result<Json<CandidateMemoryRebuildRuntimeCancelResponse>, (StatusCode, Json<ErrorPayload>)> {
    let service = state
        .candidate_write
        .clone()
        .ok_or_else(|| internal_error("candidate write service is not configured"))?;
    service
        .cancel_memory_rebuild_runtime(&request)
        .await
        .map(Json)
        .map_err(map_candidate_write_error)
}

async fn candidate_write_memory_rebuild_runtime_start_gate(
    State(state): State<AppState>,
    Json(request): Json<MemoryRebuildRuntimeStartGateRequest>,
) -> Result<Json<MemoryRebuildRuntimeStartGateDecision>, (StatusCode, Json<ErrorPayload>)> {
    if state.ownership_mode != RuntimeMode::CandidateWrite {
        return Err(map_candidate_write_error(
            CandidateWriteError::OwnershipGate(
                "memory rebuild runtime start gate is only exposed in candidate_write mode"
                    .to_string(),
            ),
        ));
    }
    Ok(Json(memory_rebuild_runtime_start_gate(&request.mode)))
}

async fn candidate_write_backup_restore_vector_rebuilds_enqueue(
    State(state): State<AppState>,
    Json(request): Json<CandidateBackupRestoreVectorRebuildEnqueueRequest>,
) -> Result<
    Json<CandidateBackupRestoreVectorRebuildEnqueueResponse>,
    (StatusCode, Json<ErrorPayload>),
> {
    let service = state
        .candidate_write
        .clone()
        .ok_or_else(|| internal_error("candidate write service is not configured"))?;
    service
        .enqueue_backup_restore_vector_rebuilds(&request)
        .await
        .map(Json)
        .map_err(map_candidate_write_error)
}

async fn candidate_write_memory_writeback_prepare(
    State(state): State<AppState>,
    Json(request): Json<CandidateMemoryWritebackPrepareRequest>,
) -> Result<Json<CandidateMemoryWritebackPrepareResponse>, (StatusCode, Json<ErrorPayload>)> {
    let service = state
        .candidate_write
        .clone()
        .ok_or_else(|| internal_error("candidate write service is not configured"))?;
    service
        .prepare_memory_writeback(&request)
        .await
        .map(Json)
        .map_err(map_candidate_write_error)
}

async fn candidate_write_memory_writeback_embed(
    State(state): State<AppState>,
    Json(request): Json<CandidateMemoryWritebackEmbedRequest>,
) -> Result<Json<CandidateMemoryWritebackEmbedResponse>, (StatusCode, Json<ErrorPayload>)> {
    let service = state
        .candidate_write
        .clone()
        .ok_or_else(|| internal_error("candidate write service is not configured"))?;
    service
        .embed_memory_writeback_texts(&request)
        .await
        .map(Json)
        .map_err(map_candidate_write_error)
}

async fn candidate_write_text_generate(
    State(state): State<AppState>,
    Json(request): Json<CandidateTextGenerateRequest>,
) -> Result<Json<CandidateTextGenerateResponse>, (StatusCode, Json<ErrorPayload>)> {
    let service = state
        .candidate_write
        .clone()
        .ok_or_else(|| internal_error("candidate write service is not configured"))?;
    service
        .generate_text(&request)
        .await
        .map(Json)
        .map_err(map_candidate_write_error)
}

async fn candidate_write_memory_writeback_store(
    State(state): State<AppState>,
    Json(request): Json<CandidateMemoryVectorStoreRequest>,
) -> Result<Json<CandidateMemoryVectorStoreResponse>, (StatusCode, Json<ErrorPayload>)> {
    let service = state
        .candidate_write
        .clone()
        .ok_or_else(|| internal_error("candidate write service is not configured"))?;
    service
        .store_memory_vector_records(&request)
        .await
        .map(Json)
        .map_err(map_candidate_write_error)
}

async fn candidate_write_memory_writeback_progress(
    State(state): State<AppState>,
    Json(request): Json<CandidateMemoryWritebackProgressRequest>,
) -> Result<Json<CandidateMemoryWritebackProgressResponse>, (StatusCode, Json<ErrorPayload>)> {
    let service = state
        .candidate_write
        .clone()
        .ok_or_else(|| internal_error("candidate write service is not configured"))?;
    service
        .write_memory_writeback_progress(&request)
        .await
        .map(Json)
        .map_err(map_candidate_write_error)
}

async fn candidate_write_memory_writeback_compress(
    State(state): State<AppState>,
    Json(request): Json<CandidateMemoryCompressionRequest>,
) -> Result<Json<CandidateMemoryCompressionResponse>, (StatusCode, Json<ErrorPayload>)> {
    let service = state
        .candidate_write
        .clone()
        .ok_or_else(|| internal_error("candidate write service is not configured"))?;
    service
        .compress_memory_tables(&request)
        .await
        .map(Json)
        .map_err(map_candidate_write_error)
}

async fn candidate_write_memory_writeback_execute(
    State(state): State<AppState>,
    Json(request): Json<CandidateMemoryWritebackExecuteRequest>,
) -> Result<Json<CandidateMemoryWritebackExecuteResponse>, (StatusCode, Json<ErrorPayload>)> {
    let service = state
        .candidate_write
        .clone()
        .ok_or_else(|| internal_error("candidate write service is not configured"))?;
    service
        .execute_memory_writeback(&request)
        .await
        .map(Json)
        .map_err(map_candidate_write_error)
}

async fn candidate_write_memory_writeback_due_auto_fill_foundation(
    State(state): State<AppState>,
    Json(request): Json<CandidateMemoryWritebackDueAutoFillFoundationRequest>,
) -> Result<
    Json<CandidateMemoryWritebackDueAutoFillFoundationResponse>,
    (StatusCode, Json<ErrorPayload>),
> {
    let service = state
        .candidate_write
        .clone()
        .ok_or_else(|| internal_error("candidate write service is not configured"))?;
    service
        .execute_memory_writeback_due_auto_fill_foundation(&request)
        .await
        .map(Json)
        .map_err(map_candidate_write_error)
}

async fn candidate_write_memory_table_fill_parse(
    State(state): State<AppState>,
    Json(request): Json<MemoryTableFillParseRequest>,
) -> Result<Json<MemoryTableFillParseResponse>, (StatusCode, Json<ErrorPayload>)> {
    let service = state
        .candidate_write
        .clone()
        .ok_or_else(|| internal_error("candidate write service is not configured"))?;
    service
        .parse_memory_table_fill_response(&request)
        .await
        .map(Json)
        .map_err(map_candidate_write_error)
}

async fn candidate_write_memory_table_fill_apply(
    State(state): State<AppState>,
    Json(request): Json<MemoryTableFillApplyRuntimeRequest>,
) -> Result<Json<MemoryTableFillApplyRuntimeResponse>, (StatusCode, Json<ErrorPayload>)> {
    let service = state
        .candidate_write
        .clone()
        .ok_or_else(|| internal_error("candidate write service is not configured"))?;
    service
        .apply_memory_table_fill(&request)
        .await
        .map(Json)
        .map_err(map_candidate_write_error)
}

async fn candidate_write_memory_table_fill_embedding(
    State(state): State<AppState>,
    Json(request): Json<MemoryTableFillEmbeddingRuntimeRequest>,
) -> Result<Json<MemoryTableFillEmbeddingRuntimeResponse>, (StatusCode, Json<ErrorPayload>)> {
    let service = state
        .candidate_write
        .clone()
        .ok_or_else(|| internal_error("candidate write service is not configured"))?;
    service
        .apply_memory_table_fill_embedding(&request)
        .await
        .map(Json)
        .map_err(map_candidate_write_error)
}

async fn candidate_write_memory_table_fill_batch_plan(
    State(state): State<AppState>,
    Json(request): Json<MemoryTableFillBatchPlanRequest>,
) -> Result<Json<MemoryTableFillBatchPlan>, (StatusCode, Json<ErrorPayload>)> {
    if state.ownership_mode != RuntimeMode::CandidateWrite {
        return Err(map_candidate_write_error(
            CandidateWriteError::OwnershipGate(
                "memory table-fill batch plan is only exposed in candidate_write mode".to_string(),
            ),
        ));
    }
    let mut plan = plan_memory_table_fill_batches(&request);
    plan.stop_line = CANDIDATE_MEMORY_TABLE_FILL_BATCH_PLAN_STOP_LINE.to_string();
    Ok(Json(plan))
}

async fn candidate_write_memory_table_fill_finalize_plan(
    State(state): State<AppState>,
    Json(request): Json<MemoryTableFillFinalizeInput>,
) -> Result<Json<MemoryTableFillFinalizePlan>, (StatusCode, Json<ErrorPayload>)> {
    if state.ownership_mode != RuntimeMode::CandidateWrite {
        return Err(map_candidate_write_error(
            CandidateWriteError::OwnershipGate(
                "memory table-fill finalize plan is only exposed in candidate_write mode"
                    .to_string(),
            ),
        ));
    }
    let mut plan = table_fill_finalize_plan(&request);
    plan.stop_line = "Memory table-fill finalize plan through candidate_write is Phase D internal progress-shape primitive only: it materializes Rust-side done/auto-fill progress/result semantics used by the Rust memory-writeback due-case runtime and Python rollback compatibility path, but it does not enqueue table_fill/all rebuild jobs, migrate table_fill/all runtime ownership, or retire Python.".to_string();
    Ok(Json(plan))
}

async fn candidate_write_memory_rebuild_table_fill_handoff_evaluate(
    State(state): State<AppState>,
    Json(request): Json<MemoryRebuildTableFillHandoffEvidenceInput>,
) -> Result<Json<MemoryRebuildTableFillHandoffEvidenceDecision>, (StatusCode, Json<ErrorPayload>)> {
    if state.ownership_mode != RuntimeMode::CandidateWrite {
        return Err(map_candidate_write_error(
            CandidateWriteError::OwnershipGate(
                "memory rebuild table_fill/all handoff evaluation is only exposed in candidate_write mode"
                    .to_string(),
            ),
        ));
    }
    Ok(Json(evaluate_memory_rebuild_table_fill_handoff_evidence(
        request,
    )))
}

async fn candidate_write_scheduler_handoff_evaluate(
    State(state): State<AppState>,
    Json(request): Json<SchedulerHandoffEvidenceInput>,
) -> Result<Json<SchedulerHandoffEvidenceDecision>, (StatusCode, Json<ErrorPayload>)> {
    if state.ownership_mode != RuntimeMode::CandidateWrite {
        return Err(map_candidate_write_error(
            CandidateWriteError::OwnershipGate(
                "scheduler handoff evaluation is only exposed in candidate_write mode".to_string(),
            ),
        ));
    }
    Ok(Json(evaluate_scheduler_handoff_evidence(request)))
}

async fn candidate_write_worker_handoff_evaluate(
    State(state): State<AppState>,
    Json(request): Json<WorkerHandoffEvidenceInput>,
) -> Result<Json<WorkerHandoffEvidenceDecision>, (StatusCode, Json<ErrorPayload>)> {
    if state.ownership_mode != RuntimeMode::CandidateWrite {
        return Err(map_candidate_write_error(
            CandidateWriteError::OwnershipGate(
                "worker handoff evaluation is only exposed in candidate_write mode".to_string(),
            ),
        ));
    }
    Ok(Json(evaluate_worker_handoff_evidence(request)))
}

async fn candidate_write_restore_handoff_evaluate(
    State(state): State<AppState>,
    Json(request): Json<RestoreHandoffEvidenceInput>,
) -> Result<Json<RestoreHandoffEvidenceDecision>, (StatusCode, Json<ErrorPayload>)> {
    if state.ownership_mode != RuntimeMode::CandidateWrite {
        return Err(map_candidate_write_error(
            CandidateWriteError::OwnershipGate(
                "restore handoff evaluation is only exposed in candidate_write mode".to_string(),
            ),
        ));
    }
    Ok(Json(evaluate_restore_handoff_evidence(request)))
}

async fn candidate_write_error_log_cleanup_handoff_evaluate(
    State(state): State<AppState>,
    Json(request): Json<ErrorLogCleanupHandoffEvidenceInput>,
) -> Result<Json<ErrorLogCleanupHandoffEvidenceDecision>, (StatusCode, Json<ErrorPayload>)> {
    if state.ownership_mode != RuntimeMode::CandidateWrite {
        return Err(map_candidate_write_error(
            CandidateWriteError::OwnershipGate(
                "error-log cleanup handoff evaluation is only exposed in candidate_write mode"
                    .to_string(),
            ),
        ));
    }
    Ok(Json(evaluate_error_log_cleanup_handoff_evidence(request)))
}

async fn candidate_write_cleanup_backup_artifact_evidence(
    State(state): State<AppState>,
    Json(request): Json<BackupArtifactCleanupEvidenceRequest>,
) -> Result<Json<BackupArtifactCleanupEvidenceContract>, (StatusCode, Json<ErrorPayload>)> {
    if state.ownership_mode != RuntimeMode::CandidateWrite {
        return Err(map_candidate_write_error(
            CandidateWriteError::OwnershipGate(
                "cleanup backup artifact evidence is only exposed in candidate_write mode"
                    .to_string(),
            ),
        ));
    }
    materialize_backup_artifact_cleanup_evidence(&request)
        .map(Json)
        .map_err(|err| {
            map_candidate_write_error(CandidateWriteError::InvalidInput(err.to_string()))
        })
}

async fn candidate_write_cleanup_export_artifact_evidence(
    State(state): State<AppState>,
    Json(request): Json<ExportArtifactCleanupEvidenceRequest>,
) -> Result<Json<ExportArtifactCleanupEvidenceContract>, (StatusCode, Json<ErrorPayload>)> {
    if state.ownership_mode != RuntimeMode::CandidateWrite {
        return Err(map_candidate_write_error(
            CandidateWriteError::OwnershipGate(
                "cleanup export artifact evidence is only exposed in candidate_write mode"
                    .to_string(),
            ),
        ));
    }
    materialize_export_artifact_cleanup_evidence(&request)
        .map(Json)
        .map_err(|err| {
            map_candidate_write_error(CandidateWriteError::InvalidInput(err.to_string()))
        })
}

async fn candidate_write_cleanup_restore_artifact_evidence(
    State(state): State<AppState>,
    Json(request): Json<RestoreArtifactCleanupEvidenceRequest>,
) -> Result<Json<RestoreArtifactCleanupEvidenceContract>, (StatusCode, Json<ErrorPayload>)> {
    if state.ownership_mode != RuntimeMode::CandidateWrite {
        return Err(map_candidate_write_error(
            CandidateWriteError::OwnershipGate(
                "cleanup restore artifact evidence is only exposed in candidate_write mode"
                    .to_string(),
            ),
        ));
    }
    materialize_restore_artifact_cleanup_evidence(&request)
        .map(Json)
        .map_err(|err| {
            map_candidate_write_error(CandidateWriteError::InvalidInput(err.to_string()))
        })
}

async fn candidate_write_cleanup_upload_media_generated_image_evidence(
    State(state): State<AppState>,
    Json(request): Json<UploadMediaGeneratedImageCleanupEvidenceRequest>,
) -> Result<Json<UploadMediaGeneratedImageCleanupEvidenceContract>, (StatusCode, Json<ErrorPayload>)>
{
    if state.ownership_mode != RuntimeMode::CandidateWrite {
        return Err(map_candidate_write_error(
            CandidateWriteError::OwnershipGate(
                "cleanup upload/media/generated-image evidence is only exposed in candidate_write mode"
                    .to_string(),
            ),
        ));
    }
    materialize_upload_media_generated_image_cleanup_evidence(&request)
        .map(Json)
        .map_err(map_media_upload_error)
}

async fn candidate_write_cleanup_handoff_evaluate(
    State(state): State<AppState>,
    Json(request): Json<CleanupHandoffEvidenceInput>,
) -> Result<Json<CleanupHandoffEvidenceDecision>, (StatusCode, Json<ErrorPayload>)> {
    if state.ownership_mode != RuntimeMode::CandidateWrite {
        return Err(map_candidate_write_error(
            CandidateWriteError::OwnershipGate(
                "cleanup handoff evaluation is only exposed in candidate_write mode".to_string(),
            ),
        ));
    }
    Ok(Json(evaluate_cleanup_handoff_evidence(request)))
}

async fn candidate_write_cleanup_partial_artifact_write_observation(
    State(state): State<AppState>,
    Json(request): Json<CleanupPartialArtifactWriteObservationRequest>,
) -> Result<Json<CleanupPartialArtifactWriteObservationContract>, (StatusCode, Json<ErrorPayload>)>
{
    if state.ownership_mode != RuntimeMode::CandidateWrite {
        return Err(map_candidate_write_error(
            CandidateWriteError::OwnershipGate(
                "cleanup partial artifact write observation is only exposed in candidate_write mode"
                    .to_string(),
            ),
        ));
    }
    materialize_cleanup_partial_artifact_write_observation(request)
        .map(Json)
        .map_err(|err| {
            map_candidate_write_error(CandidateWriteError::InvalidInput(err.to_string()))
        })
}

async fn candidate_write_cleanup_partial_artifact_write_matrix(
    State(state): State<AppState>,
    Json(request): Json<CleanupPartialArtifactWriteMatrixRequest>,
) -> Result<Json<CleanupPartialArtifactWriteMatrixContract>, (StatusCode, Json<ErrorPayload>)> {
    if state.ownership_mode != RuntimeMode::CandidateWrite {
        return Err(map_candidate_write_error(
            CandidateWriteError::OwnershipGate(
                "cleanup partial artifact write matrix is only exposed in candidate_write mode"
                    .to_string(),
            ),
        ));
    }
    materialize_cleanup_partial_artifact_write_matrix(request)
        .map(Json)
        .map_err(|err| {
            map_candidate_write_error(CandidateWriteError::InvalidInput(err.to_string()))
        })
}

async fn candidate_write_cleanup_partial_artifact_evidence_matrix(
    State(state): State<AppState>,
    Json(request): Json<CleanupPartialArtifactEvidenceMatrixRequest>,
) -> Result<Json<CleanupPartialArtifactWriteMatrixContract>, (StatusCode, Json<ErrorPayload>)> {
    if state.ownership_mode != RuntimeMode::CandidateWrite {
        return Err(map_candidate_write_error(
            CandidateWriteError::OwnershipGate(
                "cleanup partial artifact evidence matrix is only exposed in candidate_write mode"
                    .to_string(),
            ),
        ));
    }
    materialize_cleanup_partial_artifact_evidence_matrix(request)
        .map(Json)
        .map_err(|err| {
            map_candidate_write_error(CandidateWriteError::InvalidInput(err.to_string()))
        })
}

async fn candidate_write_cleanup_partial_artifact_evidence_matrix_materialize(
    State(state): State<AppState>,
    Json(request): Json<CleanupPartialArtifactEvidenceMatrixMaterializeRequest>,
) -> Result<Json<CleanupPartialArtifactWriteMatrixContract>, (StatusCode, Json<ErrorPayload>)> {
    if state.ownership_mode != RuntimeMode::CandidateWrite {
        return Err(map_candidate_write_error(
            CandidateWriteError::OwnershipGate(
                "cleanup partial artifact evidence matrix materialization is only exposed in candidate_write mode"
                    .to_string(),
            ),
        ));
    }
    materialize_cleanup_partial_artifact_evidence_matrix_from_requests(&request)
        .map(Json)
        .map_err(|err| map_candidate_write_error(CandidateWriteError::InvalidInput(err)))
}

async fn candidate_write_cleanup_write_stop_observation(
    State(state): State<AppState>,
    Json(request): Json<CleanupArtifactWriteStopWritingObservationRequest>,
) -> Result<
    Json<CleanupArtifactWriteStopWritingObservationContract>,
    (StatusCode, Json<ErrorPayload>),
> {
    if state.ownership_mode != RuntimeMode::CandidateWrite {
        return Err(map_candidate_write_error(
            CandidateWriteError::OwnershipGate(
                "cleanup write-stop observation is only exposed in candidate_write mode"
                    .to_string(),
            ),
        ));
    }
    materialize_cleanup_artifact_write_stop_writing_observation(request)
        .map(Json)
        .map_err(|err| {
            map_candidate_write_error(CandidateWriteError::InvalidInput(err.to_string()))
        })
}

async fn candidate_write_cleanup_old_cleanup_disablement_observation(
    State(state): State<AppState>,
    Json(request): Json<CleanupOldCleanupDisablementObservationRequest>,
) -> Result<Json<CleanupOldCleanupDisablementObservationContract>, (StatusCode, Json<ErrorPayload>)>
{
    if state.ownership_mode != RuntimeMode::CandidateWrite {
        return Err(map_candidate_write_error(
            CandidateWriteError::OwnershipGate(
                "cleanup old-cleaner disablement observation is only exposed in candidate_write mode"
                    .to_string(),
            ),
        ));
    }
    materialize_cleanup_old_cleanup_disablement_observation(request)
        .map(Json)
        .map_err(|err| {
            map_candidate_write_error(CandidateWriteError::InvalidInput(err.to_string()))
        })
}

async fn candidate_write_cleanup_rollback_discoverability_observation(
    State(state): State<AppState>,
    Json(request): Json<CleanupRollbackDiscoverabilityArtifactObservationRequest>,
) -> Result<
    Json<CleanupRollbackDiscoverabilityArtifactObservationContract>,
    (StatusCode, Json<ErrorPayload>),
> {
    if state.ownership_mode != RuntimeMode::CandidateWrite {
        return Err(map_candidate_write_error(
            CandidateWriteError::OwnershipGate(
                "cleanup rollback discoverability observation is only exposed in candidate_write mode"
                    .to_string(),
            ),
        ));
    }
    materialize_cleanup_rollback_artifact_discoverability_observation(request)
        .map(Json)
        .map_err(|err| {
            map_candidate_write_error(CandidateWriteError::InvalidInput(err.to_string()))
        })
}

async fn candidate_write_cleanup_prerequisite_packet(
    State(state): State<AppState>,
    Json(request): Json<CleanupArtifactClassPrerequisitePacketRequest>,
) -> Result<Json<CleanupArtifactClassPrerequisitePacket>, (StatusCode, Json<ErrorPayload>)> {
    if state.ownership_mode != RuntimeMode::CandidateWrite {
        return Err(map_candidate_write_error(
            CandidateWriteError::OwnershipGate(
                "cleanup prerequisite packet is only exposed in candidate_write mode".to_string(),
            ),
        ));
    }
    materialize_cleanup_artifact_class_prerequisite_packet(request)
        .map(Json)
        .map_err(|err| {
            map_candidate_write_error(CandidateWriteError::InvalidInput(err.to_string()))
        })
}

async fn candidate_write_cleanup_prerequisite_packet_materialize(
    State(state): State<AppState>,
    Json(request): Json<CleanupArtifactClassPrerequisitePacketMaterializeRequest>,
) -> Result<Json<CleanupArtifactClassPrerequisitePacket>, (StatusCode, Json<ErrorPayload>)> {
    if state.ownership_mode != RuntimeMode::CandidateWrite {
        return Err(map_candidate_write_error(
            CandidateWriteError::OwnershipGate(
                "cleanup prerequisite packet materialization is only exposed in candidate_write mode"
                    .to_string(),
            ),
        ));
    }
    materialize_cleanup_artifact_class_prerequisite_packet_from_requests(request)
        .map(Json)
        .map_err(|err| {
            map_candidate_write_error(CandidateWriteError::InvalidInput(err.to_string()))
        })
}

async fn candidate_write_cleanup_prerequisite_matrix(
    State(state): State<AppState>,
    Json(request): Json<CleanupArtifactClassPrerequisiteMatrixRequest>,
) -> Result<Json<CleanupArtifactClassPrerequisiteMatrix>, (StatusCode, Json<ErrorPayload>)> {
    if state.ownership_mode != RuntimeMode::CandidateWrite {
        return Err(map_candidate_write_error(
            CandidateWriteError::OwnershipGate(
                "cleanup prerequisite matrix is only exposed in candidate_write mode".to_string(),
            ),
        ));
    }
    materialize_cleanup_artifact_class_prerequisite_matrix(request)
        .map(Json)
        .map_err(|err| {
            map_candidate_write_error(CandidateWriteError::InvalidInput(err.to_string()))
        })
}

async fn candidate_write_cleanup_prerequisite_matrix_materialize(
    State(state): State<AppState>,
    Json(request): Json<CleanupArtifactClassPrerequisiteMatrixMaterializeRequest>,
) -> Result<Json<CleanupArtifactClassPrerequisiteMatrix>, (StatusCode, Json<ErrorPayload>)> {
    if state.ownership_mode != RuntimeMode::CandidateWrite {
        return Err(map_candidate_write_error(
            CandidateWriteError::OwnershipGate(
                "cleanup prerequisite matrix materialization is only exposed in candidate_write mode"
                    .to_string(),
            ),
        ));
    }
    materialize_cleanup_artifact_class_prerequisite_matrix_from_requests(request)
        .map(Json)
        .map_err(|err| {
            map_candidate_write_error(CandidateWriteError::InvalidInput(err.to_string()))
        })
}

async fn candidate_write_cleanup_handoff_current_summary(
    State(state): State<AppState>,
    Json(request): Json<CleanupHandoffCurrentSummaryMaterializeRequest>,
) -> Result<Json<CleanupHandoffCurrentSummary>, (StatusCode, Json<ErrorPayload>)> {
    if state.ownership_mode != RuntimeMode::CandidateWrite {
        return Err(map_candidate_write_error(
            CandidateWriteError::OwnershipGate(
                "cleanup handoff current summary is only exposed in candidate_write mode"
                    .to_string(),
            ),
        ));
    }
    materialize_cleanup_handoff_current_summary(request)
        .map(Json)
        .map_err(|err| {
            map_candidate_write_error(CandidateWriteError::InvalidInput(err.to_string()))
        })
}

async fn memory_vector_clear_boundary_preflight(
    State(state): State<AppState>,
    Json(request): Json<MemoryVectorClearPreflightRequest>,
) -> Result<Json<MemoryVectorClearPreflightResponse>, (StatusCode, Json<ErrorPayload>)> {
    let pool = state
        .db_pool
        .as_ref()
        .ok_or_else(|| internal_error("database pool is not configured"))?;
    preflight_memory_vector_clear(pool, &request)
        .await
        .map(Json)
        .map_err(map_memory_vector_clear_preflight_error)
}

async fn memory_table_fill_auto_config_upsert_boundary_preflight(
    State(state): State<AppState>,
    Json(request): Json<MemoryTableFillAutoConfigUpsertPreflightRequest>,
) -> Result<Json<MemoryTableFillAutoConfigUpsertPreflightResponse>, (StatusCode, Json<ErrorPayload>)>
{
    let pool = state
        .db_pool
        .as_ref()
        .ok_or_else(|| internal_error("database pool is not configured"))?;
    preflight_memory_table_fill_auto_config_upsert(pool, &request)
        .await
        .map(Json)
        .map_err(map_memory_table_fill_auto_config_preflight_error)
}

async fn memory_table_scheme_create_boundary_preflight(
    Json(request): Json<MemoryTableSchemeCreatePreflightRequest>,
) -> Result<Json<MemoryTableSchemeCreatePreflightResponse>, (StatusCode, Json<ErrorPayload>)> {
    preflight_memory_table_scheme_create(&request)
        .map(Json)
        .map_err(map_memory_table_scheme_preflight_error)
}

async fn memory_table_scheme_update_boundary_preflight(
    State(state): State<AppState>,
    Json(request): Json<MemoryTableSchemeUpdatePreflightRequest>,
) -> Result<Json<MemoryTableSchemeUpdatePreflightResponse>, (StatusCode, Json<ErrorPayload>)> {
    let pool = state
        .db_pool
        .as_ref()
        .ok_or_else(|| internal_error("database pool is not configured"))?;
    preflight_memory_table_scheme_update(pool, &request)
        .await
        .map(Json)
        .map_err(map_memory_table_scheme_preflight_error)
}

async fn memory_table_scheme_delete_boundary_preflight(
    State(state): State<AppState>,
    Json(request): Json<MemoryTableSchemeDeletePreflightRequest>,
) -> Result<Json<MemoryTableSchemeDeletePreflightResponse>, (StatusCode, Json<ErrorPayload>)> {
    let pool = state
        .db_pool
        .as_ref()
        .ok_or_else(|| internal_error("database pool is not configured"))?;
    preflight_memory_table_scheme_delete(pool, &request)
        .await
        .map(Json)
        .map_err(map_memory_table_scheme_preflight_error)
}

async fn memory_table_scheme_duplicate_boundary_preflight(
    State(state): State<AppState>,
    Json(request): Json<MemoryTableSchemeDuplicatePreflightRequest>,
) -> Result<Json<MemoryTableSchemeDuplicatePreflightResponse>, (StatusCode, Json<ErrorPayload>)> {
    let pool = state
        .db_pool
        .as_ref()
        .ok_or_else(|| internal_error("database pool is not configured"))?;
    preflight_memory_table_scheme_duplicate(pool, &request)
        .await
        .map(Json)
        .map_err(map_memory_table_scheme_preflight_error)
}

async fn memory_table_fill_scheme_create_boundary_preflight(
    Json(request): Json<MemoryTableFillSchemeCreatePreflightRequest>,
) -> Result<Json<MemoryTableFillSchemeCreatePreflightResponse>, (StatusCode, Json<ErrorPayload>)> {
    preflight_memory_table_fill_scheme_create(&request)
        .map(Json)
        .map_err(map_memory_table_fill_scheme_preflight_error)
}

async fn memory_table_fill_scheme_update_boundary_preflight(
    State(state): State<AppState>,
    Json(request): Json<MemoryTableFillSchemeUpdatePreflightRequest>,
) -> Result<Json<MemoryTableFillSchemeUpdatePreflightResponse>, (StatusCode, Json<ErrorPayload>)> {
    let pool = state
        .db_pool
        .as_ref()
        .ok_or_else(|| internal_error("database pool is not configured"))?;
    preflight_memory_table_fill_scheme_update(pool, &request)
        .await
        .map(Json)
        .map_err(map_memory_table_fill_scheme_preflight_error)
}

async fn memory_table_fill_scheme_block_create_boundary_preflight(
    State(state): State<AppState>,
    Json(request): Json<MemoryTableFillSchemeBlockCreatePreflightRequest>,
) -> Result<Json<MemoryTableFillSchemeBlockCreatePreflightResponse>, (StatusCode, Json<ErrorPayload>)>
{
    let pool = state
        .db_pool
        .as_ref()
        .ok_or_else(|| internal_error("database pool is not configured"))?;
    preflight_memory_table_fill_scheme_block_create(pool, &request)
        .await
        .map(Json)
        .map_err(map_memory_table_fill_scheme_preflight_error)
}

async fn memory_table_fill_scheme_block_update_boundary_preflight(
    State(state): State<AppState>,
    Json(request): Json<MemoryTableFillSchemeBlockUpdatePreflightRequest>,
) -> Result<Json<MemoryTableFillSchemeBlockUpdatePreflightResponse>, (StatusCode, Json<ErrorPayload>)>
{
    let pool = state
        .db_pool
        .as_ref()
        .ok_or_else(|| internal_error("database pool is not configured"))?;
    preflight_memory_table_fill_scheme_block_update(pool, &request)
        .await
        .map(Json)
        .map_err(map_memory_table_fill_scheme_preflight_error)
}

async fn memory_table_fill_scheme_block_delete_boundary_preflight(
    State(state): State<AppState>,
    Json(request): Json<MemoryTableFillSchemeBlockDeletePreflightRequest>,
) -> Result<Json<MemoryTableFillSchemeBlockDeletePreflightResponse>, (StatusCode, Json<ErrorPayload>)>
{
    let pool = state
        .db_pool
        .as_ref()
        .ok_or_else(|| internal_error("database pool is not configured"))?;
    preflight_memory_table_fill_scheme_block_delete(pool, &request)
        .await
        .map(Json)
        .map_err(map_memory_table_fill_scheme_preflight_error)
}

async fn memory_table_fill_scheme_block_reorder_boundary_preflight(
    State(state): State<AppState>,
    Json(request): Json<MemoryTableFillSchemeBlockReorderPreflightRequest>,
) -> Result<
    Json<MemoryTableFillSchemeBlockReorderPreflightResponse>,
    (StatusCode, Json<ErrorPayload>),
> {
    let pool = state
        .db_pool
        .as_ref()
        .ok_or_else(|| internal_error("database pool is not configured"))?;
    preflight_memory_table_fill_scheme_block_reorder(pool, &request)
        .await
        .map(Json)
        .map_err(map_memory_table_fill_scheme_preflight_error)
}

async fn memory_rebuild_control_plane_materialize(
    Json(request): Json<MemoryRebuildControlPlaneMaterializeRequest>,
) -> Json<Option<MemoryRebuildControlPlaneResponseContract>> {
    Json(materialize_memory_rebuild_control_plane_response(
        request.job.as_ref(),
    ))
}

async fn memory_rebuild_control_plane_active_lookup(
    State(state): State<AppState>,
    Json(request): Json<MemoryRebuildActiveLookupRequest>,
) -> Result<Json<Option<MemoryRebuildControlPlaneResponseContract>>, (StatusCode, Json<ErrorPayload>)>
{
    let service = state
        .memory_rebuild_lookup
        .clone()
        .ok_or_else(|| internal_error("memory rebuild lookup service is not configured"))?;
    service
        .ensure_character_owned(request.user_id, request.character_id)
        .await
        .map_err(map_memory_rebuild_lookup_error)?;
    let job = service
        .load_active_memory_rebuild_job(&request)
        .await
        .map_err(map_memory_rebuild_lookup_error)?;
    Ok(Json(materialize_memory_rebuild_control_plane_response(
        job.as_ref(),
    )))
}

async fn memory_rebuild_control_plane_status_lookup(
    State(state): State<AppState>,
    Json(request): Json<MemoryRebuildStatusLookupRequest>,
) -> Result<Json<MemoryRebuildControlPlaneResponseContract>, (StatusCode, Json<ErrorPayload>)> {
    let service = state
        .memory_rebuild_lookup
        .clone()
        .ok_or_else(|| internal_error("memory rebuild lookup service is not configured"))?;
    service
        .ensure_character_owned(request.user_id, request.character_id)
        .await
        .map_err(map_memory_rebuild_lookup_error)?;
    let job = service
        .load_memory_rebuild_job_status(&request)
        .await
        .map_err(map_memory_rebuild_lookup_error)?;
    Ok(Json(
        materialize_memory_rebuild_control_plane_response(Some(&job))
            .expect("status lookup should always materialize a response"),
    ))
}

async fn memory_rebuild_control_plane_estimate_lookup(
    State(state): State<AppState>,
    Json(request): Json<MemoryRebuildEstimateLookupRequest>,
) -> Result<Json<MemoryRebuildEstimateContract>, (StatusCode, Json<ErrorPayload>)> {
    let service = state
        .memory_rebuild_lookup
        .clone()
        .ok_or_else(|| internal_error("memory rebuild lookup service is not configured"))?;
    service
        .ensure_character_owned(request.user_id, request.character_id)
        .await
        .map_err(map_memory_rebuild_lookup_error)?;
    let estimate = service
        .load_memory_rebuild_estimate(&request)
        .await
        .map_err(map_memory_rebuild_lookup_error)?;
    Ok(Json(estimate))
}

async fn memory_rebuild_control_plane_start_payload(
    Json(request): Json<MemoryRebuildStartPayloadRequest>,
) -> Result<Json<Map<String, Value>>, (StatusCode, Json<ErrorPayload>)> {
    validate_memory_rebuild_start_mode(&request.mode).map_err(validation_error)?;
    Ok(Json(build_memory_rebuild_start_payload(
        &request.character_id,
        &request.mode,
        request.start_from,
    )))
}

async fn memory_rebuild_control_plane_start_orchestration(
    State(state): State<AppState>,
    Json(request): Json<MemoryRebuildStartOrchestrationRequest>,
) -> Result<Json<Map<String, Value>>, (StatusCode, Json<ErrorPayload>)> {
    let service = state
        .memory_rebuild_lookup
        .clone()
        .ok_or_else(|| internal_error("memory rebuild lookup service is not configured"))?;
    service
        .ensure_character_owned(request.user_id, request.character_id)
        .await
        .map_err(map_memory_rebuild_lookup_error)?;
    validate_memory_rebuild_start_mode(&request.mode).map_err(validation_error)?;
    Ok(Json(build_memory_rebuild_start_payload(
        &request.character_id.to_string(),
        &request.mode,
        request.start_from,
    )))
}

async fn memory_rebuild_control_plane_cancel_payload(
    Json(request): Json<MemoryRebuildCancelPayloadRequest>,
) -> Json<Map<String, Value>> {
    Json(apply_memory_rebuild_cancel_payload(
        &request.payload,
        request.discard,
    ))
}

async fn memory_rebuild_control_plane_cancel_lookup(
    State(state): State<AppState>,
    Json(request): Json<MemoryRebuildCancelLookupRequest>,
) -> Result<Json<Map<String, Value>>, (StatusCode, Json<ErrorPayload>)> {
    let service = state
        .memory_rebuild_lookup
        .clone()
        .ok_or_else(|| internal_error("memory rebuild lookup service is not configured"))?;
    let payload = service
        .load_memory_rebuild_cancel_payload(&request)
        .await
        .map_err(map_memory_rebuild_lookup_error)?;
    Ok(Json(payload))
}

async fn memory_rebuild_control_plane_cancel_orchestration(
    State(state): State<AppState>,
    Json(request): Json<MemoryRebuildCancelOrchestrationRequest>,
) -> Result<Json<Map<String, Value>>, (StatusCode, Json<ErrorPayload>)> {
    let service = state
        .memory_rebuild_lookup
        .clone()
        .ok_or_else(|| internal_error("memory rebuild lookup service is not configured"))?;
    let payload = service
        .load_memory_rebuild_cancel_payload(&MemoryRebuildCancelLookupRequest {
            user_id: request.user_id,
            character_id: request.character_id,
            job_id: request.job_id,
        })
        .await
        .map_err(map_memory_rebuild_lookup_error)?;
    Ok(Json(apply_memory_rebuild_cancel_payload(
        &payload,
        request.discard,
    )))
}

async fn memory_rebuild_http_start_conflict_materialize() -> Json<MemoryRebuildHttpErrorCase> {
    Json(materialize_memory_rebuild_start_conflict_error())
}

async fn memory_rebuild_http_status_not_found_materialize() -> Json<MemoryRebuildHttpErrorCase> {
    Json(materialize_memory_rebuild_status_not_found_error())
}

async fn memory_rebuild_http_cancel_not_found_materialize() -> Json<MemoryRebuildHttpErrorCase> {
    Json(materialize_memory_rebuild_cancel_not_found_error())
}

async fn memory_rebuild_http_start_enqueue_failure_materialize() -> Json<MemoryRebuildHttpErrorCase>
{
    Json(materialize_memory_rebuild_start_enqueue_failure_error())
}

async fn backup_job_status_materialize(
    Json(request): Json<AsyncJobBackupStatusMaterializeRequest>,
) -> Json<AsyncJobBackupStatusResponseContract> {
    Json(materialize_async_job_backup_status(&request.job))
}

async fn backup_job_status_not_found_materialize() -> Json<AsyncJobBackupStatusErrorContract> {
    Json(materialize_async_job_backup_status_not_found_error())
}

async fn backup_job_status_lookup(
    State(state): State<AppState>,
    Json(request): Json<AsyncJobBackupStatusLookupRequest>,
) -> Result<Json<AsyncJobBackupStatusResponseContract>, (StatusCode, Json<ErrorPayload>)> {
    let service = state
        .backup_job_status_lookup
        .clone()
        .ok_or_else(|| internal_error("backup job status lookup service is not configured"))?;
    let job = service
        .load_backup_job_status(&request)
        .await
        .map_err(map_backup_job_status_lookup_error)?;
    Ok(Json(materialize_async_job_backup_status(&job)))
}

async fn export_history_materialize(
    Json(request): Json<ExportHistoryMaterializeRequest>,
) -> Json<ExportHistoryResponseContract> {
    Json(materialize_export_history_response(&request.exports))
}

async fn export_history_lookup(
    State(state): State<AppState>,
    Json(request): Json<ExportHistoryLookupRequest>,
) -> Result<Json<ExportHistoryResponseContract>, (StatusCode, Json<ErrorPayload>)> {
    let service = state
        .export_history_lookup
        .clone()
        .ok_or_else(|| internal_error("export history lookup service is not configured"))?;
    let exports = service
        .load_export_history(&request)
        .await
        .map_err(map_export_history_lookup_error)?;
    Ok(Json(materialize_export_history_response(&exports)))
}

async fn backup_list_materialize(
    Json(request): Json<BackupListMaterializeRequest>,
) -> Json<BackupListResponseContract> {
    Json(crate::materialize_backup_list_response(&request.backups))
}

async fn backup_list_lookup(
    State(state): State<AppState>,
    Json(request): Json<BackupListLookupRequest>,
) -> Result<Json<BackupListResponseContract>, (StatusCode, Json<ErrorPayload>)> {
    let service = state
        .backup_list_lookup
        .clone()
        .ok_or_else(|| internal_error("backup list lookup service is not configured"))?;
    let backups = service
        .load_backup_list(&request)
        .await
        .map_err(map_backup_list_lookup_error)?;
    Ok(Json(crate::materialize_backup_list_response(&backups)))
}

async fn backup_start_materialize(
    Json(request): Json<BackupStartMaterializeRequest>,
) -> Json<crate::BackupStartResponseContract> {
    Json(materialize_backup_start_response(
        &request.job_id,
        &request.target_date,
    ))
}

async fn export_start_materialize(
    Json(request): Json<ExportStartMaterializeRequest>,
) -> Json<crate::ExportStartResponseContract> {
    Json(materialize_export_start_response(&request.job_id))
}

async fn candidate_write_backup_start(
    State(state): State<AppState>,
    Json(request): Json<CandidateBackupStartRequest>,
) -> Result<Json<CandidateBackupStartResponse>, (StatusCode, Json<ErrorPayload>)> {
    validate_backup_target_date(&request.target_date).map_err(map_candidate_write_error)?;
    let service = state
        .candidate_write
        .clone()
        .ok_or_else(|| internal_error("candidate write service is not configured"))?;
    let response = service
        .start_backup_runtime(&request)
        .await
        .map_err(map_candidate_write_error)?;
    Ok(Json(response))
}

async fn candidate_write_export_start(
    State(state): State<AppState>,
    Json(request): Json<CandidateExportStartRequest>,
) -> Result<Json<CandidateExportStartResponse>, (StatusCode, Json<ErrorPayload>)> {
    let service = state
        .candidate_write
        .clone()
        .ok_or_else(|| internal_error("candidate write service is not configured"))?;
    let response = service
        .start_export_runtime(&request)
        .await
        .map_err(map_candidate_write_error)?;
    Ok(Json(response))
}

async fn candidate_write_restore_start(
    State(state): State<AppState>,
    Json(request): Json<CandidateRestoreStartRequest>,
) -> Result<Json<CandidateRestoreStartResponse>, (StatusCode, Json<ErrorPayload>)> {
    if !is_restore_archive_filename(&request.filename) {
        return Err(validation_error(RESTORE_ARCHIVE_FILENAME_BASENAME_ERROR));
    }
    let service = state
        .candidate_write
        .clone()
        .ok_or_else(|| internal_error("candidate write service is not configured"))?;
    let response = service
        .start_restore_runtime(&request)
        .await
        .map_err(map_candidate_write_error)?;
    Ok(Json(response))
}

#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
struct RestoreArchivePreflightRequest {
    user_id: uuid::Uuid,
    filename: String,
}

fn backup_archive_path(storage_path: &str, user_id: uuid::Uuid, filename: &str) -> PathBuf {
    PathBuf::from(storage_path)
        .join("backups")
        .join(user_id.to_string())
        .join(filename)
}

fn restore_uploads_dir(storage_path: &str, user_id: uuid::Uuid) -> PathBuf {
    PathBuf::from(storage_path)
        .join("uploads")
        .join(user_id.to_string())
}

fn restore_upload_stage_dir(storage_path: &str, user_id: uuid::Uuid, filename: &str) -> PathBuf {
    PathBuf::from(storage_path)
        .join("uploads")
        .join(format!(".restore-stage-{}-{}", user_id, filename))
}

fn restore_upload_backup_dir(storage_path: &str, user_id: uuid::Uuid, filename: &str) -> PathBuf {
    PathBuf::from(storage_path)
        .join("uploads")
        .join(format!(".restore-backup-{}-{}", user_id, filename))
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
struct RestoreArchivePreflightResponse {
    user_id: uuid::Uuid,
    filename: String,
    #[serde(flatten)]
    preflight: RestoreArchivePreflight,
}

fn restore_archive_preflight_response(
    request: &RestoreArchivePreflightRequest,
    preflight: RestoreArchivePreflight,
) -> RestoreArchivePreflightResponse {
    RestoreArchivePreflightResponse {
        user_id: request.user_id,
        filename: request.filename.clone(),
        preflight,
    }
}

async fn candidate_write_restore_archive_preflight(
    State(state): State<AppState>,
    Json(request): Json<RestoreArchivePreflightRequest>,
) -> Result<Json<RestoreArchivePreflightResponse>, (StatusCode, Json<ErrorPayload>)> {
    if !is_restore_archive_filename(&request.filename) {
        return Err(validation_error(RESTORE_ARCHIVE_FILENAME_BASENAME_ERROR));
    }
    let archive_path = backup_archive_path(&state.storage_path, request.user_id, &request.filename);
    let uploads_dir = restore_uploads_dir(&state.storage_path, request.user_id);
    plan_restore_archive_preflight(archive_path, uploads_dir)
        .map(|preflight| Json(restore_archive_preflight_response(&request, preflight)))
        .map_err(map_restore_archive_inspection_error)
}

const RESTORE_IMPORT_ARCHIVE_FILENAME_BASENAME_ERROR: &str =
    "restore import archive filename must be the user's scoped tmp .tar.gz basename";

fn is_import_archive_filename(user_id: uuid::Uuid, filename: &str) -> bool {
    is_restore_archive_filename(filename) && filename.starts_with(&format!("import-{user_id}-"))
}

fn import_archive_path(storage_path: &str, _user_id: uuid::Uuid, filename: &str) -> PathBuf {
    PathBuf::from(storage_path).join("tmp").join(filename)
}

async fn candidate_write_import_archive_preflight(
    State(state): State<AppState>,
    Json(request): Json<RestoreArchivePreflightRequest>,
) -> Result<Json<RestoreArchivePreflightResponse>, (StatusCode, Json<ErrorPayload>)> {
    if !is_import_archive_filename(request.user_id, &request.filename) {
        return Err(validation_error(
            RESTORE_IMPORT_ARCHIVE_FILENAME_BASENAME_ERROR,
        ));
    }
    let archive_path = import_archive_path(&state.storage_path, request.user_id, &request.filename);
    let uploads_dir = restore_uploads_dir(&state.storage_path, request.user_id);
    plan_restore_archive_preflight(archive_path, uploads_dir)
        .map(|preflight| Json(restore_archive_preflight_response(&request, preflight)))
        .map_err(map_restore_archive_inspection_error)
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
struct RestoreUploadStageResponse {
    user_id: uuid::Uuid,
    filename: String,
    staged_files: Vec<String>,
    replaced_existing_uploads: bool,
}

fn restore_upload_stage_response(
    request: &RestoreArchivePreflightRequest,
    result: RestoreUploadStageResult,
) -> RestoreUploadStageResponse {
    RestoreUploadStageResponse {
        user_id: request.user_id,
        filename: request.filename.clone(),
        staged_files: result.staged_files,
        replaced_existing_uploads: result.replaced_existing_uploads,
    }
}

async fn candidate_write_restore_upload_stage(
    State(state): State<AppState>,
    Json(request): Json<RestoreArchivePreflightRequest>,
) -> Result<Json<RestoreUploadStageResponse>, (StatusCode, Json<ErrorPayload>)> {
    if !is_restore_archive_filename(&request.filename) {
        return Err(validation_error(RESTORE_ARCHIVE_FILENAME_BASENAME_ERROR));
    }
    let archive_path = backup_archive_path(&state.storage_path, request.user_id, &request.filename);
    let uploads_dir = restore_uploads_dir(&state.storage_path, request.user_id);
    let stage_dir =
        restore_upload_stage_dir(&state.storage_path, request.user_id, &request.filename);
    let backup_dir =
        restore_upload_backup_dir(&state.storage_path, request.user_id, &request.filename);
    stage_restore_upload_files(archive_path, uploads_dir, stage_dir, backup_dir)
        .map(|result| Json(restore_upload_stage_response(&request, result)))
        .map_err(map_restore_archive_inspection_error)
}

async fn candidate_write_import_upload_stage(
    State(state): State<AppState>,
    Json(request): Json<RestoreArchivePreflightRequest>,
) -> Result<Json<RestoreUploadStageResponse>, (StatusCode, Json<ErrorPayload>)> {
    if !is_import_archive_filename(request.user_id, &request.filename) {
        return Err(validation_error(
            RESTORE_IMPORT_ARCHIVE_FILENAME_BASENAME_ERROR,
        ));
    }
    let archive_path = import_archive_path(&state.storage_path, request.user_id, &request.filename);
    let uploads_dir = restore_uploads_dir(&state.storage_path, request.user_id);
    let stage_dir =
        restore_upload_stage_dir(&state.storage_path, request.user_id, &request.filename);
    let backup_dir =
        restore_upload_backup_dir(&state.storage_path, request.user_id, &request.filename);
    stage_restore_upload_files(archive_path, uploads_dir, stage_dir, backup_dir)
        .map(|result| Json(restore_upload_stage_response(&request, result)))
        .map_err(map_restore_archive_inspection_error)
}

#[derive(Debug, Clone, PartialEq, Deserialize)]
struct RestoreCloseoutPlanRequest {
    user_id: uuid::Uuid,
    job_id: uuid::Uuid,
    result: Value,
}

async fn candidate_write_restore_closeout_plan(
    Json(request): Json<RestoreCloseoutPlanRequest>,
) -> Json<RestoreRuntimeCloseoutPlan> {
    Json(plan_restore_runtime_closeout_for_task(
        request.user_id.to_string(),
        request.job_id.to_string(),
        request.result,
    ))
}

async fn candidate_write_cleanup_retention_preview(
    State(state): State<AppState>,
    Json(request): Json<CandidateCleanupRetentionPreviewRequest>,
) -> Result<Json<CandidateCleanupRetentionPreviewResponse>, (StatusCode, Json<ErrorPayload>)> {
    let service = state
        .candidate_write
        .clone()
        .ok_or_else(|| internal_error("candidate write service is not configured"))?;
    let response = service
        .preview_cleanup_retention(&request, &state.storage_path)
        .await
        .map_err(map_candidate_write_error)?;
    Ok(Json(response))
}

async fn candidate_write_cleanup_retention_execute(
    State(state): State<AppState>,
    Json(request): Json<CandidateCleanupRetentionExecuteRequest>,
) -> Result<Json<CandidateCleanupRetentionExecuteResponse>, (StatusCode, Json<ErrorPayload>)> {
    let service = state
        .candidate_write
        .clone()
        .ok_or_else(|| internal_error("candidate write service is not configured"))?;
    let response = service
        .execute_cleanup_retention(&request, &state.storage_path)
        .await
        .map_err(map_candidate_write_error)?;
    Ok(Json(response))
}

async fn candidate_write_cleanup_quarantine_rollback_drill(
    State(state): State<AppState>,
    Json(request): Json<CandidateCleanupQuarantineRollbackDrillRequest>,
) -> Result<Json<CandidateCleanupQuarantineRollbackDrillResponse>, (StatusCode, Json<ErrorPayload>)>
{
    if state.ownership_mode != RuntimeMode::CandidateWrite {
        return Err(map_candidate_write_error(
            CandidateWriteError::OwnershipGate(
                "cleanup quarantine rollback drill is only exposed in candidate_write mode"
                    .to_string(),
            ),
        ));
    }
    let service = state
        .candidate_write
        .clone()
        .ok_or_else(|| internal_error("candidate write service is not configured"))?;
    let response = service
        .drill_cleanup_quarantine_rollback(&request, &state.storage_path)
        .await
        .map_err(map_candidate_write_error)?;
    Ok(Json(response))
}

async fn restore_start_materialize(
    Json(request): Json<RestoreStartMaterializeRequest>,
) -> Result<Json<crate::RestoreStartResponseContract>, (StatusCode, Json<ErrorPayload>)> {
    if request.job_id.is_nil() {
        return Err(validation_error_owned("job_id must be non-nil"));
    }
    Ok(Json(materialize_restore_start_response(
        &request.job_id.to_string(),
    )))
}

async fn restore_backup_not_found_materialize() -> Json<RestoreErrorDetailContract> {
    Json(materialize_restore_backup_not_found_detail())
}

async fn import_success_materialize(
    Json(request): Json<ImportSuccessMaterializeRequest>,
) -> Result<Json<crate::ImportSuccessResponseContract>, (StatusCode, Json<ErrorPayload>)> {
    if request.job_id.is_nil() {
        return Err(validation_error_owned("job_id must be non-nil"));
    }
    Ok(Json(materialize_import_success_response(
        &request.job_id.to_string(),
        &request.message,
        request.warnings,
    )))
}

async fn import_invalid_archive_materialize() -> Json<ImportErrorMaterializedDetailContract> {
    Json(materialize_import_invalid_archive_detail())
}

async fn import_archive_too_large_materialize() -> Json<ImportErrorMaterializedDetailContract> {
    Json(materialize_import_archive_too_large_detail())
}

async fn export_download_not_ready_materialize(
    Json(request): Json<ExportDownloadNotReadyMaterializeRequest>,
) -> Json<crate::ExportDownloadMaterializedDetailContract> {
    Json(materialize_export_download_not_ready_detail(
        &request.status,
    ))
}

async fn export_download_missing_file_materialize()
-> Json<crate::ExportDownloadMissingFileMaterializedDetailContract> {
    Json(materialize_export_download_missing_file_detail())
}

async fn media_storage_path_materialize(
    Json(request): Json<MediaStoragePathMaterializeRequest>,
) -> Result<Json<MediaStoragePathResponseContract>, (StatusCode, Json<ErrorPayload>)> {
    materialize_media_storage_path(&request)
        .map(Json)
        .map_err(|err| validation_error_owned(&err.message()))
}

async fn media_file_write(
    State(state): State<AppState>,
    Json(request): Json<MediaFileWriteRequest>,
) -> Result<Json<MediaFileWriteResponseContract>, (StatusCode, Json<ErrorPayload>)> {
    write_media_file(Path::new(&state.storage_path), &request)
        .map(Json)
        .map_err(map_media_file_error)
}

async fn media_file_delete(
    State(state): State<AppState>,
    Json(request): Json<MediaFileDeleteRequest>,
) -> Result<Json<MediaFileDeleteResponseContract>, (StatusCode, Json<ErrorPayload>)> {
    delete_media_file(Path::new(&state.storage_path), &request)
        .map(Json)
        .map_err(map_media_file_error)
}

async fn media_file_visibility(
    State(state): State<AppState>,
    Json(request): Json<MediaFileVisibilityRequest>,
) -> Result<Json<MediaFileVisibilityResponseContract>, (StatusCode, Json<ErrorPayload>)> {
    probe_media_file_visibility(Path::new(&state.storage_path), &request)
        .map(Json)
        .map_err(map_media_file_error)
}

async fn media_asset_create(
    State(state): State<AppState>,
    Json(request): Json<MediaAssetCreateRequest>,
) -> Result<Json<MediaAssetCreateResponseContract>, (StatusCode, Json<ErrorPayload>)> {
    validate_media_asset_create_request(&request).map_err(map_media_asset_error)?;
    let pool = state
        .db_pool
        .as_ref()
        .ok_or_else(|| internal_error("database pool is not configured"))?;
    create_media_asset(pool, &request)
        .await
        .map(Json)
        .map_err(map_media_asset_error)
}

async fn media_asset_delete(
    State(state): State<AppState>,
    Json(request): Json<MediaAssetDeleteRequest>,
) -> Result<Json<MediaAssetDeleteResponseContract>, (StatusCode, Json<ErrorPayload>)> {
    validate_media_asset_delete_request(&request).map_err(map_media_asset_error)?;
    let pool = state
        .db_pool
        .as_ref()
        .ok_or_else(|| internal_error("database pool is not configured"))?;
    delete_media_asset(pool, &request)
        .await
        .map(Json)
        .map_err(map_media_asset_error)
}

async fn media_asset_list(
    State(state): State<AppState>,
    Json(request): Json<MediaAssetListRequest>,
) -> Result<Json<MediaAssetListResponseContract>, (StatusCode, Json<ErrorPayload>)> {
    validate_media_asset_list_request(&request).map_err(map_media_asset_error)?;
    let pool = state
        .db_pool
        .as_ref()
        .ok_or_else(|| internal_error("database pool is not configured"))?;
    list_media_assets(pool, &request)
        .await
        .map(Json)
        .map_err(map_media_asset_error)
}

async fn media_asset_lookup(
    State(state): State<AppState>,
    Json(request): Json<MediaAssetLookupRequest>,
) -> Result<Json<Option<MediaAssetCreateResponseContract>>, (StatusCode, Json<ErrorPayload>)> {
    validate_media_asset_lookup_request(&request).map_err(map_media_asset_error)?;
    let pool = state
        .db_pool
        .as_ref()
        .ok_or_else(|| internal_error("database pool is not configured"))?;
    lookup_media_asset(pool, &request)
        .await
        .map(Json)
        .map_err(map_media_asset_error)
}

async fn media_upload_public_route_candidate_validate(
    Json(request): Json<MediaUploadCreateRequest>,
) -> Result<Json<MediaUploadPublicRouteCandidateValidationContract>, (StatusCode, Json<ErrorPayload>)>
{
    materialize_media_upload_public_route_candidate_validation(&request)
        .map(Json)
        .map_err(map_media_upload_error)
}

async fn media_upload_public_route_prepare(
    Json(request): Json<MediaUploadPublicRoutePrepareRequest>,
) -> Result<Json<MediaUploadPublicRoutePrepareResponseContract>, (StatusCode, Json<ErrorPayload>)> {
    materialize_media_upload_public_route_prepare(&request)
        .map(Json)
        .map_err(map_media_upload_error)
}

async fn media_upload_create(
    State(state): State<AppState>,
    Json(request): Json<MediaUploadCreateRequest>,
) -> Result<Json<MediaUploadCreateResponseContract>, (StatusCode, Json<ErrorPayload>)> {
    validate_media_upload_create_request(&request).map_err(map_media_upload_error)?;
    let pool = state
        .db_pool
        .as_ref()
        .ok_or_else(|| internal_error("database pool is not configured"))?;
    create_media_upload(pool, Path::new(&state.storage_path), &request)
        .await
        .map(Json)
        .map_err(map_media_upload_error)
}

async fn media_upload_delete(
    State(state): State<AppState>,
    Json(request): Json<MediaUploadDeleteRequest>,
) -> Result<Json<MediaUploadDeleteResponseContract>, (StatusCode, Json<ErrorPayload>)> {
    validate_media_upload_delete_request(&request).map_err(map_media_upload_error)?;
    let pool = state
        .db_pool
        .as_ref()
        .ok_or_else(|| internal_error("database pool is not configured"))?;
    delete_media_upload(pool, Path::new(&state.storage_path), &request)
        .await
        .map(Json)
        .map_err(map_media_upload_error)
}

async fn generated_image_upload_link(
    State(state): State<AppState>,
    Json(request): Json<GeneratedImageUploadMessageMediaLinkRequest>,
) -> Result<
    Json<GeneratedImageUploadMessageMediaLinkResponseContract>,
    (StatusCode, Json<ErrorPayload>),
> {
    validate_generated_image_upload_message_media_link_request(&request)
        .map_err(map_media_upload_error)?;
    let pool = state
        .db_pool
        .as_ref()
        .ok_or_else(|| internal_error("database pool is not configured"))?;
    create_generated_image_upload_and_link_message_media(
        pool,
        Path::new(&state.storage_path),
        &request,
    )
    .await
    .map(Json)
    .map_err(map_media_upload_error)
}

async fn generated_image_rollback_visibility_prepare(
    Json(request): Json<GeneratedImageRollbackVisibilityPrepareRequest>,
) -> Result<
    Json<GeneratedImageRollbackVisibilityPrepareResponseContract>,
    (StatusCode, Json<ErrorPayload>),
> {
    materialize_generated_image_rollback_visibility_prepare(&request)
        .map(Json)
        .map_err(map_media_upload_error)
}

async fn message_media_owner_gate(
    State(state): State<AppState>,
    Json(request): Json<MessageMediaLinkOwnerGateRequest>,
) -> Result<Json<MessageMediaLinkOwnerGateContract>, (StatusCode, Json<ErrorPayload>)> {
    validate_message_media_link_owner_gate_request(&request).map_err(map_message_media_error)?;
    let pool = state
        .db_pool
        .as_ref()
        .ok_or_else(|| internal_error("database pool is not configured"))?;
    validate_message_media_link_owner_gate(pool, &request)
        .await
        .map(Json)
        .map_err(map_message_media_error)
}

async fn message_media_link(
    State(state): State<AppState>,
    Json(request): Json<MessageMediaLinkRequest>,
) -> Result<Json<MessageMediaLinkResponseContract>, (StatusCode, Json<ErrorPayload>)> {
    validate_message_media_link_request(&request).map_err(map_message_media_error)?;
    let pool = state
        .db_pool
        .as_ref()
        .ok_or_else(|| internal_error("database pool is not configured"))?;
    link_message_media(pool, &request)
        .await
        .map(Json)
        .map_err(map_message_media_error)
}

async fn provider_validation_plan(
    Json(request): Json<ProviderValidationPlanRequest>,
) -> Json<ProviderValidationPlanResponseContract> {
    Json(materialize_provider_validation_plan(&request))
}

async fn provider_validation_result(
    Json(status_code): Json<u16>,
) -> Json<ProviderValidationResultContract> {
    Json(materialize_provider_validation_result(status_code))
}

async fn provider_model_policy_lookup(
    Json(request): Json<ProviderModelPolicyLookupRequest>,
) -> Json<ProviderModelPolicyLookupResponseContract> {
    Json(materialize_provider_model_policy_lookup(&request))
}

async fn provider_credential_not_found_materialize() -> Json<ProviderCredentialHttpErrorCase> {
    Json(materialize_provider_credential_not_found_error())
}

async fn memory_table_fill_scheme_not_found_materialize() -> Json<Value> {
    Json(json!(materialize_memory_table_fill_scheme_not_found_error()))
}

async fn memory_table_fill_block_not_found_materialize() -> Json<Value> {
    Json(json!(materialize_memory_table_fill_block_not_found_error()))
}

async fn memory_route_family_contracts_materialize() -> Json<MemoryRouteFamilyContracts> {
    Json(memory_route_family_contracts())
}

async fn prompt_block_not_found_materialize() -> Json<Value> {
    Json(json!(materialize_prompt_block_not_found_error()))
}

async fn prompt_template_not_found_materialize() -> Json<Value> {
    Json(json!(materialize_prompt_template_not_found_error()))
}

async fn prompt_scheme_not_found_materialize() -> Json<Value> {
    Json(json!(materialize_prompt_scheme_not_found_error()))
}

async fn model_preset_request_filter(
    Json(request): Json<ModelPresetRequestFilterRequest>,
) -> Result<Json<ModelPresetRequestFilterResponseContract>, (StatusCode, Json<ErrorPayload>)> {
    materialize_model_preset_request_filter(&request)
        .map(Json)
        .map_err(|message| validation_error_owned(&message))
}

async fn model_preset_canonical_type(
    Json(request): Json<ModelPresetCanonicalizeRequest>,
) -> Json<Value> {
    Json(json!(materialize_model_preset_canonical_type(&request)))
}

async fn model_preset_not_found_materialize() -> Json<ModelPresetHttpErrorCase> {
    Json(materialize_model_preset_not_found_error())
}

async fn settings_model_preset_validation(
    Json(request): Json<SettingsModelPresetValidationRequest>,
) -> Result<Json<SettingsModelPresetValidationResponseContract>, (StatusCode, Json<ErrorPayload>)> {
    materialize_settings_model_preset_validation(&request)
        .map(Json)
        .map_err(|message| validation_error_owned(&message))
}

async fn character_memory_recall_create_payload(
    Json(request): Json<CharacterMemoryRecallCreateRequest>,
) -> Result<Json<CharacterMemoryRecallConfigPayload>, (StatusCode, Json<ErrorPayload>)> {
    build_character_create_memory_recall_payload(request.memory_recall_config.as_ref())
        .map(Json)
        .map_err(map_character_memory_recall_contract_error)
}

async fn character_write_defaults_create_payload(
    Json(request): Json<CharacterWriteDefaultsRequest>,
) -> Json<Value> {
    Json(build_character_create_write_defaults_payload(
        &request.payload,
    ))
}

async fn character_create_boundary_preflight(
    Json(request): Json<CharacterCreatePreflightRequest>,
) -> Result<Json<crate::CharacterCreatePreflightResponse>, (StatusCode, Json<ErrorPayload>)> {
    preflight_character_create(&request)
        .map(Json)
        .map_err(map_character_create_preflight_error)
}

async fn character_write_defaults_update_payload(
    Json(request): Json<CharacterWriteDefaultsRequest>,
) -> Json<Value> {
    Json(build_character_update_write_defaults_payload(
        &request.payload,
    ))
}

async fn character_update_boundary_preflight(
    State(state): State<AppState>,
    Json(request): Json<CharacterUpdatePreflightRequest>,
) -> Result<Json<crate::CharacterUpdatePreflightResponse>, (StatusCode, Json<ErrorPayload>)> {
    let pool = state
        .db_pool
        .as_ref()
        .ok_or_else(|| internal_error("database pool is not configured"))?;
    preflight_character_update(pool, &request)
        .await
        .map(Json)
        .map_err(map_character_update_preflight_error)
}

async fn character_delete_boundary_preflight(
    State(state): State<AppState>,
    Json(request): Json<CharacterDeletePreflightRequest>,
) -> Result<Json<crate::CharacterDeletePreflightResponse>, (StatusCode, Json<ErrorPayload>)> {
    let pool = state
        .db_pool
        .as_ref()
        .ok_or_else(|| internal_error("database pool is not configured"))?;
    preflight_character_delete(pool, &request)
        .await
        .map(Json)
        .map_err(map_character_delete_preflight_error)
}

async fn conversation_create_boundary_preflight(
    Json(request): Json<ConversationCreatePreflightRequest>,
) -> Result<Json<crate::ConversationCreatePreflightResponse>, (StatusCode, Json<ErrorPayload>)> {
    preflight_conversation_create(&request)
        .map(Json)
        .map_err(map_conversation_create_preflight_error)
}

async fn conversation_update_boundary_preflight(
    State(state): State<AppState>,
    Json(request): Json<ConversationUpdatePreflightRequest>,
) -> Result<Json<crate::ConversationUpdatePreflightResponse>, (StatusCode, Json<ErrorPayload>)> {
    let pool = state
        .db_pool
        .as_ref()
        .ok_or_else(|| internal_error("database pool is not configured"))?;
    preflight_conversation_update(pool, &request)
        .await
        .map(Json)
        .map_err(map_conversation_update_preflight_error)
}

async fn conversation_delete_boundary_preflight(
    State(state): State<AppState>,
    Json(request): Json<ConversationDeletePreflightRequest>,
) -> Result<Json<crate::ConversationDeletePreflightResponse>, (StatusCode, Json<ErrorPayload>)> {
    let pool = state
        .db_pool
        .as_ref()
        .ok_or_else(|| internal_error("database pool is not configured"))?;
    preflight_conversation_delete(pool, &request)
        .await
        .map(Json)
        .map_err(map_conversation_delete_preflight_error)
}

async fn conversation_branch_switch_boundary_preflight(
    State(state): State<AppState>,
    Json(request): Json<ConversationBranchSwitchPreflightRequest>,
) -> Result<Json<crate::ConversationBranchSwitchPreflightResponse>, (StatusCode, Json<ErrorPayload>)>
{
    let pool = state
        .db_pool
        .as_ref()
        .ok_or_else(|| internal_error("database pool is not configured"))?;
    preflight_conversation_branch_switch(pool, &request)
        .await
        .map(Json)
        .map_err(map_conversation_branch_switch_preflight_error)
}

async fn conversation_message_edit_boundary_preflight(
    State(state): State<AppState>,
    Json(request): Json<ConversationMessageEditPreflightRequest>,
) -> Result<Json<crate::ConversationMessageEditPreflightResponse>, (StatusCode, Json<ErrorPayload>)>
{
    let pool = state
        .db_pool
        .as_ref()
        .ok_or_else(|| internal_error("database pool is not configured"))?;
    preflight_conversation_message_edit(pool, &request)
        .await
        .map(Json)
        .map_err(map_conversation_message_edit_preflight_error)
}

async fn conversation_message_delete_boundary_preflight(
    State(state): State<AppState>,
    Json(request): Json<ConversationMessageDeletePreflightRequest>,
) -> Result<Json<crate::ConversationMessageDeletePreflightResponse>, (StatusCode, Json<ErrorPayload>)>
{
    let pool = state
        .db_pool
        .as_ref()
        .ok_or_else(|| internal_error("database pool is not configured"))?;
    preflight_conversation_message_delete(pool, &request)
        .await
        .map(Json)
        .map_err(map_conversation_message_delete_preflight_error)
}

async fn conversation_message_batch_delete_boundary_preflight(
    State(state): State<AppState>,
    Json(request): Json<ConversationMessageBatchDeletePreflightRequest>,
) -> Result<
    Json<crate::ConversationMessageBatchDeletePreflightResponse>,
    (StatusCode, Json<ErrorPayload>),
> {
    let pool = state
        .db_pool
        .as_ref()
        .ok_or_else(|| internal_error("database pool is not configured"))?;
    preflight_conversation_message_batch_delete(pool, &request)
        .await
        .map(Json)
        .map_err(map_conversation_message_batch_delete_preflight_error)
}

async fn conversation_message_regenerate_boundary_preflight(
    State(state): State<AppState>,
    Json(request): Json<ConversationMessageRegeneratePreflightRequest>,
) -> Result<
    Json<crate::ConversationMessageRegeneratePreflightResponse>,
    (StatusCode, Json<ErrorPayload>),
> {
    let pool = state
        .db_pool
        .as_ref()
        .ok_or_else(|| internal_error("database pool is not configured"))?;
    preflight_conversation_message_regenerate(pool, &request)
        .await
        .map(Json)
        .map_err(map_conversation_message_regenerate_preflight_error)
}

async fn conversation_message_send_boundary_preflight(
    State(state): State<AppState>,
    Json(request): Json<ConversationMessageSendPreflightRequest>,
) -> Result<Json<crate::ConversationMessageSendPreflightResponse>, (StatusCode, Json<ErrorPayload>)>
{
    let pool = state
        .db_pool
        .as_ref()
        .ok_or_else(|| internal_error("database pool is not configured"))?;
    preflight_conversation_message_send(pool, &request)
        .await
        .map(Json)
        .map_err(map_conversation_message_send_preflight_error)
}

async fn conversation_chat_import_boundary_preflight(
    State(state): State<AppState>,
    Json(request): Json<ConversationChatImportPreflightRequest>,
) -> Result<Json<crate::ConversationChatImportPreflightResponse>, (StatusCode, Json<ErrorPayload>)>
{
    let pool = state
        .db_pool
        .as_ref()
        .ok_or_else(|| internal_error("database pool is not configured"))?;
    preflight_conversation_chat_import(pool, &request)
        .await
        .map(Json)
        .map_err(map_conversation_chat_import_preflight_error)
}

async fn character_memory_recall_update_payload(
    Json(request): Json<CharacterMemoryRecallUpdateRequest>,
) -> Result<Json<Option<Value>>, (StatusCode, Json<ErrorPayload>)> {
    let field_state = match request.memory_recall_config.as_ref() {
        None => MemoryRecallFieldState::Omitted,
        Some(None) => MemoryRecallFieldState::Null,
        Some(Some(value)) => MemoryRecallFieldState::Value(value),
    };

    build_character_update_memory_recall_payload(field_state)
        .map(Json)
        .map_err(map_character_memory_recall_contract_error)
}

async fn character_memory_recall_response_payload(
    Json(request): Json<CharacterMemoryRecallResponseRequest>,
) -> Result<Json<CharacterMemoryRecallConfigPayload>, (StatusCode, Json<ErrorPayload>)> {
    build_character_response_memory_recall_payload(request.stored_memory_recall_config.as_ref())
        .map(Json)
        .map_err(map_character_memory_recall_contract_error)
}

async fn character_memory_toggle_apply(
    Json(request): Json<CharacterMemoryToggleApplyRequest>,
) -> Result<Json<CharacterMemoryToggleState>, (StatusCode, Json<ErrorPayload>)> {
    let patch = build_character_memory_toggle_patch(&request.patch)
        .map_err(map_character_memory_toggle_contract_error)?;
    Ok(Json(apply_character_memory_toggle_patch(
        request.current_state,
        patch,
    )))
}

async fn character_not_found_materialize() -> Json<CharacterHttpErrorCase> {
    Json(materialize_character_not_found_error())
}

async fn conversation_not_found_materialize() -> Json<ConversationHttpErrorCase> {
    Json(materialize_conversation_not_found_error())
}

async fn conversation_message_not_found_materialize() -> Json<ConversationHttpErrorCase> {
    Json(materialize_conversation_message_not_found_error())
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
struct ErrorPayload {
    error: String,
}

fn internal_error(message: &str) -> (StatusCode, Json<ErrorPayload>) {
    (
        StatusCode::INTERNAL_SERVER_ERROR,
        Json(ErrorPayload {
            error: message.to_string(),
        }),
    )
}

fn validation_error(message: &'static str) -> (StatusCode, Json<ErrorPayload>) {
    validation_error_owned(message)
}

fn validation_error_owned(message: &str) -> (StatusCode, Json<ErrorPayload>) {
    (
        StatusCode::UNPROCESSABLE_ENTITY,
        Json(ErrorPayload {
            error: message.to_string(),
        }),
    )
}

fn map_media_file_error(err: crate::MediaFileError) -> (StatusCode, Json<ErrorPayload>) {
    match err {
        crate::MediaFileError::InvalidStoragePath => validation_error("Invalid storage path"),
        crate::MediaFileError::RefusingToOverwriteExistingFile => {
            validation_error("Refusing to overwrite existing media file")
        }
        crate::MediaFileError::Io(_) => internal_error(&err.message()),
    }
}

fn map_media_asset_error(err: crate::MediaAssetError) -> (StatusCode, Json<ErrorPayload>) {
    match err {
        crate::MediaAssetError::InvalidInput(message) => validation_error_owned(&message),
        crate::MediaAssetError::Database(_) => internal_error(&err.message()),
    }
}

fn map_media_upload_error(err: crate::MediaUploadError) -> (StatusCode, Json<ErrorPayload>) {
    match err {
        crate::MediaUploadError::InvalidInput(message) => validation_error_owned(&message),
        crate::MediaUploadError::File(crate::MediaFileError::InvalidStoragePath) => {
            validation_error("Invalid storage path")
        }
        crate::MediaUploadError::File(crate::MediaFileError::RefusingToOverwriteExistingFile) => {
            validation_error("Refusing to overwrite existing media file")
        }
        crate::MediaUploadError::Asset(crate::MediaAssetError::InvalidInput(message)) => {
            validation_error_owned(&message)
        }
        crate::MediaUploadError::MessageMedia(crate::MessageMediaError::InvalidInput(message)) => {
            validation_error_owned(&message)
        }
        crate::MediaUploadError::File(crate::MediaFileError::Io(_))
        | crate::MediaUploadError::Asset(crate::MediaAssetError::Database(_))
        | crate::MediaUploadError::MessageMedia(crate::MessageMediaError::Database(_))
        | crate::MediaUploadError::AssetWithRollbackFailure { .. }
        | crate::MediaUploadError::FileVisibilityWithRollbackFailure { .. }
        | crate::MediaUploadError::MessageMediaWithRollbackFailure { .. } => {
            internal_error(&err.message())
        }
    }
}

fn map_message_media_error(err: crate::MessageMediaError) -> (StatusCode, Json<ErrorPayload>) {
    match err {
        crate::MessageMediaError::InvalidInput(message) => validation_error_owned(&message),
        crate::MessageMediaError::Database(_) => internal_error(&err.message()),
    }
}

fn map_restore_archive_inspection_error(
    err: RestoreArchiveInspectionError,
) -> (StatusCode, Json<ErrorPayload>) {
    match err {
        RestoreArchiveInspectionError::MissingDataJson
        | RestoreArchiveInspectionError::DataJsonNotObject
        | RestoreArchiveInspectionError::StagePathAlias
        | RestoreArchiveInspectionError::UnsafeUploadPath(_)
        | RestoreArchiveInspectionError::DuplicateUploadPath(_)
        | RestoreArchiveInspectionError::InvalidDataTableRows(_)
        | RestoreArchiveInspectionError::InvalidMessageGraph(_)
        | RestoreArchiveInspectionError::InvalidImportGraph(_) => {
            validation_error_owned(&err.to_string())
        }
        RestoreArchiveInspectionError::Io(_) | RestoreArchiveInspectionError::Json(_) => {
            internal_error(&err.to_string())
        }
    }
}

fn map_memory_rebuild_lookup_error(
    err: MemoryRebuildLookupError,
) -> (StatusCode, Json<ErrorPayload>) {
    match err {
        MemoryRebuildLookupError::CharacterNotFound => (
            StatusCode::NOT_FOUND,
            Json(ErrorPayload {
                error: "Ai Character not found".to_string(),
            }),
        ),
        MemoryRebuildLookupError::NotFound => (
            StatusCode::NOT_FOUND,
            Json(ErrorPayload {
                error: memory_rebuild_http_error_contracts()
                    .status_not_found
                    .detail,
            }),
        ),
        MemoryRebuildLookupError::CancelNotFound => (
            StatusCode::NOT_FOUND,
            Json(ErrorPayload {
                error: memory_rebuild_http_error_contracts()
                    .cancel_not_found
                    .detail,
            }),
        ),
        MemoryRebuildLookupError::Database(source) => (
            StatusCode::INTERNAL_SERVER_ERROR,
            Json(ErrorPayload {
                error: source.to_string(),
            }),
        ),
    }
}

fn map_backup_job_status_lookup_error(
    err: AsyncJobBackupStatusLookupError,
) -> (StatusCode, Json<ErrorPayload>) {
    match err {
        AsyncJobBackupStatusLookupError::NotFound => (
            StatusCode::NOT_FOUND,
            Json(ErrorPayload {
                error: async_job_backup_job_status_contracts()
                    .not_found_error
                    .detail,
            }),
        ),
        AsyncJobBackupStatusLookupError::Database(source) => (
            StatusCode::INTERNAL_SERVER_ERROR,
            Json(ErrorPayload {
                error: source.to_string(),
            }),
        ),
    }
}

fn map_export_history_lookup_error(
    err: ExportHistoryLookupError,
) -> (StatusCode, Json<ErrorPayload>) {
    match err {
        ExportHistoryLookupError::Database(source) => (
            StatusCode::INTERNAL_SERVER_ERROR,
            Json(ErrorPayload {
                error: source.to_string(),
            }),
        ),
    }
}

fn map_backup_list_lookup_error(err: BackupListLookupError) -> (StatusCode, Json<ErrorPayload>) {
    match err {
        BackupListLookupError::Io(source) => (
            StatusCode::INTERNAL_SERVER_ERROR,
            Json(ErrorPayload {
                error: source.to_string(),
            }),
        ),
    }
}

fn map_character_memory_recall_contract_error(
    err: CharacterMemoryRecallContractError,
) -> (StatusCode, Json<ErrorPayload>) {
    (
        StatusCode::UNPROCESSABLE_ENTITY,
        Json(ErrorPayload {
            error: err.to_string(),
        }),
    )
}

fn map_character_memory_toggle_contract_error(
    err: CharacterMemoryToggleContractError,
) -> (StatusCode, Json<ErrorPayload>) {
    (
        StatusCode::UNPROCESSABLE_ENTITY,
        Json(ErrorPayload {
            error: err.to_string(),
        }),
    )
}

fn map_character_delete_preflight_error(
    err: CharacterDeletePreflightError,
) -> (StatusCode, Json<ErrorPayload>) {
    let status = match err {
        CharacterDeletePreflightError::NotFound => StatusCode::NOT_FOUND,
        CharacterDeletePreflightError::Database(_) => StatusCode::INTERNAL_SERVER_ERROR,
    };
    (
        status,
        Json(ErrorPayload {
            error: err.public_message().to_string(),
        }),
    )
}

fn map_conversation_delete_preflight_error(
    err: ConversationDeletePreflightError,
) -> (StatusCode, Json<ErrorPayload>) {
    let status = match err {
        ConversationDeletePreflightError::NotFound => StatusCode::NOT_FOUND,
        ConversationDeletePreflightError::Database(_) => StatusCode::INTERNAL_SERVER_ERROR,
    };
    (
        status,
        Json(ErrorPayload {
            error: err.public_message().to_string(),
        }),
    )
}

fn map_conversation_create_preflight_error(
    err: ConversationCreatePreflightError,
) -> (StatusCode, Json<ErrorPayload>) {
    (
        StatusCode::UNPROCESSABLE_ENTITY,
        Json(ErrorPayload {
            error: err.public_message().to_string(),
        }),
    )
}

fn map_conversation_update_preflight_error(
    err: ConversationUpdatePreflightError,
) -> (StatusCode, Json<ErrorPayload>) {
    let status = match err {
        ConversationUpdatePreflightError::NotFound => StatusCode::NOT_FOUND,
        ConversationUpdatePreflightError::InvalidField(_) => StatusCode::UNPROCESSABLE_ENTITY,
        ConversationUpdatePreflightError::Database(_) => StatusCode::INTERNAL_SERVER_ERROR,
    };
    (
        status,
        Json(ErrorPayload {
            error: err.public_message().to_string(),
        }),
    )
}

fn map_conversation_branch_switch_preflight_error(
    err: ConversationBranchSwitchPreflightError,
) -> (StatusCode, Json<ErrorPayload>) {
    let status = match err {
        ConversationBranchSwitchPreflightError::NotFound => StatusCode::NOT_FOUND,
        ConversationBranchSwitchPreflightError::Database(_) => StatusCode::INTERNAL_SERVER_ERROR,
    };
    (
        status,
        Json(ErrorPayload {
            error: err.public_message().to_string(),
        }),
    )
}

fn map_conversation_message_edit_preflight_error(
    err: ConversationMessageEditPreflightError,
) -> (StatusCode, Json<ErrorPayload>) {
    let status = match err {
        ConversationMessageEditPreflightError::NotFound => StatusCode::NOT_FOUND,
        ConversationMessageEditPreflightError::InvalidField(_) => StatusCode::UNPROCESSABLE_ENTITY,
        ConversationMessageEditPreflightError::Database(_) => StatusCode::INTERNAL_SERVER_ERROR,
    };
    (
        status,
        Json(ErrorPayload {
            error: err.public_message().to_string(),
        }),
    )
}

fn map_conversation_message_delete_preflight_error(
    err: ConversationMessageDeletePreflightError,
) -> (StatusCode, Json<ErrorPayload>) {
    let status = match err {
        ConversationMessageDeletePreflightError::NotFound => StatusCode::NOT_FOUND,
        ConversationMessageDeletePreflightError::Database(_) => StatusCode::INTERNAL_SERVER_ERROR,
    };
    (
        status,
        Json(ErrorPayload {
            error: err.public_message().to_string(),
        }),
    )
}

fn map_conversation_message_batch_delete_preflight_error(
    err: ConversationMessageBatchDeletePreflightError,
) -> (StatusCode, Json<ErrorPayload>) {
    let status = match err {
        ConversationMessageBatchDeletePreflightError::NotFound => StatusCode::NOT_FOUND,
        ConversationMessageBatchDeletePreflightError::Database(_) => {
            StatusCode::INTERNAL_SERVER_ERROR
        }
    };
    (
        status,
        Json(ErrorPayload {
            error: err.public_message().to_string(),
        }),
    )
}

fn map_conversation_message_regenerate_preflight_error(
    err: ConversationMessageRegeneratePreflightError,
) -> (StatusCode, Json<ErrorPayload>) {
    let status = match err {
        ConversationMessageRegeneratePreflightError::NotFound => StatusCode::NOT_FOUND,
        ConversationMessageRegeneratePreflightError::InvalidRole
        | ConversationMessageRegeneratePreflightError::MissingParentPointer
        | ConversationMessageRegeneratePreflightError::MissingParentMessage => {
            StatusCode::BAD_REQUEST
        }
        ConversationMessageRegeneratePreflightError::Database(_) => {
            StatusCode::INTERNAL_SERVER_ERROR
        }
    };
    (
        status,
        Json(ErrorPayload {
            error: err.public_message().to_string(),
        }),
    )
}

fn map_conversation_message_send_preflight_error(
    err: ConversationMessageSendPreflightError,
) -> (StatusCode, Json<ErrorPayload>) {
    let status = match err {
        ConversationMessageSendPreflightError::ConversationNotFound => StatusCode::NOT_FOUND,
        ConversationMessageSendPreflightError::MissingContentOrAttachment
        | ConversationMessageSendPreflightError::ParentNotFound
        | ConversationMessageSendPreflightError::MediaAssetsNotFound => StatusCode::BAD_REQUEST,
        ConversationMessageSendPreflightError::StickerNotFound => StatusCode::NOT_FOUND,
        ConversationMessageSendPreflightError::Database(_) => StatusCode::INTERNAL_SERVER_ERROR,
    };
    (
        status,
        Json(ErrorPayload {
            error: err.public_message().to_string(),
        }),
    )
}

fn map_conversation_chat_import_preflight_error(
    err: ConversationChatImportPreflightError,
) -> (StatusCode, Json<ErrorPayload>) {
    let status = match err {
        ConversationChatImportPreflightError::ConversationNotFound => StatusCode::NOT_FOUND,
        ConversationChatImportPreflightError::InvalidFormat(_)
        | ConversationChatImportPreflightError::InvalidFilename { .. }
        | ConversationChatImportPreflightError::FileTooLarge
        | ConversationChatImportPreflightError::InvalidFileSize => StatusCode::BAD_REQUEST,
        ConversationChatImportPreflightError::Database(_) => StatusCode::INTERNAL_SERVER_ERROR,
    };
    (
        status,
        Json(ErrorPayload {
            error: err.public_message().to_string(),
        }),
    )
}

fn map_character_create_preflight_error(
    err: CharacterCreatePreflightError,
) -> (StatusCode, Json<ErrorPayload>) {
    (
        StatusCode::UNPROCESSABLE_ENTITY,
        Json(ErrorPayload {
            error: err.public_message().to_string(),
        }),
    )
}

fn map_character_update_preflight_error(
    err: CharacterUpdatePreflightError,
) -> (StatusCode, Json<ErrorPayload>) {
    let status = match err {
        CharacterUpdatePreflightError::NotFound => StatusCode::NOT_FOUND,
        CharacterUpdatePreflightError::InvalidField(_) => StatusCode::UNPROCESSABLE_ENTITY,
        CharacterUpdatePreflightError::Database(_) => StatusCode::INTERNAL_SERVER_ERROR,
    };
    (
        status,
        Json(ErrorPayload {
            error: err.public_message().to_string(),
        }),
    )
}

fn map_memory_table_fill_auto_config_preflight_error(
    err: MemoryTableFillAutoConfigPreflightError,
) -> (StatusCode, Json<ErrorPayload>) {
    let status = match err {
        MemoryTableFillAutoConfigPreflightError::CharacterNotFound
        | MemoryTableFillAutoConfigPreflightError::SchemeNotFound
        | MemoryTableFillAutoConfigPreflightError::TableSchemeNotFound => StatusCode::NOT_FOUND,
        MemoryTableFillAutoConfigPreflightError::InvalidContextDepth
        | MemoryTableFillAutoConfigPreflightError::InvalidUpdateFrequency
        | MemoryTableFillAutoConfigPreflightError::InvalidTableConfigs
        | MemoryTableFillAutoConfigPreflightError::InvalidTableConfigValue(_) => {
            StatusCode::UNPROCESSABLE_ENTITY
        }
        MemoryTableFillAutoConfigPreflightError::Database(_) => StatusCode::INTERNAL_SERVER_ERROR,
    };
    (
        status,
        Json(ErrorPayload {
            error: err.public_message().to_string(),
        }),
    )
}

fn map_memory_vector_clear_preflight_error(
    err: MemoryVectorClearPreflightError,
) -> (StatusCode, Json<ErrorPayload>) {
    let status = match err {
        MemoryVectorClearPreflightError::NotFound => StatusCode::NOT_FOUND,
        MemoryVectorClearPreflightError::Database(_) => StatusCode::INTERNAL_SERVER_ERROR,
    };
    (
        status,
        Json(ErrorPayload {
            error: err.public_message().to_string(),
        }),
    )
}

fn map_memory_table_scheme_preflight_error(
    err: MemoryTableSchemePreflightError,
) -> (StatusCode, Json<ErrorPayload>) {
    let status = match err {
        MemoryTableSchemePreflightError::SchemeNotFound => StatusCode::NOT_FOUND,
        MemoryTableSchemePreflightError::SystemSchemeImmutable
        | MemoryTableSchemePreflightError::SystemSchemeDeleteImmutable => StatusCode::FORBIDDEN,
        MemoryTableSchemePreflightError::MissingName
        | MemoryTableSchemePreflightError::InvalidName
        | MemoryTableSchemePreflightError::InvalidField(_)
        | MemoryTableSchemePreflightError::InvalidTables
        | MemoryTableSchemePreflightError::InvalidTableDefinition(_)
        | MemoryTableSchemePreflightError::InvalidColumnDefinition(_)
        | MemoryTableSchemePreflightError::InvalidRules(_) => StatusCode::UNPROCESSABLE_ENTITY,
        MemoryTableSchemePreflightError::Database(_) => StatusCode::INTERNAL_SERVER_ERROR,
    };
    (
        status,
        Json(ErrorPayload {
            error: err.public_message().to_string(),
        }),
    )
}

fn map_memory_table_fill_scheme_preflight_error(
    err: MemoryTableFillSchemePreflightError,
) -> (StatusCode, Json<ErrorPayload>) {
    let status = match err {
        MemoryTableFillSchemePreflightError::SchemeNotFound
        | MemoryTableFillSchemePreflightError::BlockNotFound => StatusCode::NOT_FOUND,
        MemoryTableFillSchemePreflightError::DefaultSchemeImmutable => StatusCode::FORBIDDEN,
        MemoryTableFillSchemePreflightError::MissingName
        | MemoryTableFillSchemePreflightError::InvalidName
        | MemoryTableFillSchemePreflightError::InvalidTemperature
        | MemoryTableFillSchemePreflightError::InvalidField(_)
        | MemoryTableFillSchemePreflightError::InvalidBlockRole(_)
        | MemoryTableFillSchemePreflightError::InvalidBlockTitle => {
            StatusCode::UNPROCESSABLE_ENTITY
        }
        MemoryTableFillSchemePreflightError::Database(_) => StatusCode::INTERNAL_SERVER_ERROR,
    };
    (
        status,
        Json(ErrorPayload {
            error: err.public_message().to_string(),
        }),
    )
}

fn map_candidate_write_error(err: CandidateWriteError) -> (StatusCode, Json<ErrorPayload>) {
    let status = match err {
        CandidateWriteError::OwnershipGate(_) | CandidateWriteError::Conflict(_) => {
            StatusCode::CONFLICT
        }
        CandidateWriteError::NotFound(_) => StatusCode::NOT_FOUND,
        CandidateWriteError::InvalidInput(_) => StatusCode::UNPROCESSABLE_ENTITY,
        CandidateWriteError::MissingConfig(_) => StatusCode::INTERNAL_SERVER_ERROR,
        CandidateWriteError::Database(_)
        | CandidateWriteError::Redis(_)
        | CandidateWriteError::Serialization(_)
        | CandidateWriteError::EmbeddingRuntime(_)
        | CandidateWriteError::TextRuntime(_)
        | CandidateWriteError::TableFillApplyRuntime(_)
        | CandidateWriteError::TableFillEmbeddingRuntime(_)
        | CandidateWriteError::ArchiveIo(_)
        | CandidateWriteError::ArchivePath(_) => StatusCode::INTERNAL_SERVER_ERROR,
    };
    (
        status,
        Json(ErrorPayload {
            error: err.to_string(),
        }),
    )
}

impl AppState {
    #[cfg(test)]
    pub fn test_stub(ownership_mode: RuntimeMode) -> Self {
        let default_production_config =
            crate::observability::default_runtime_production_config_summary();
        let default_job_queue_names = crate::default_runtime_job_queue_metric_names();
        Self {
            ownership_mode,
            internal_service_token: TEST_INTERNAL_SERVICE_TOKEN.to_string(),
            candidate_write: None,
            memory_rebuild_lookup: None,
            backup_job_status_lookup: None,
            export_history_lookup: None,
            backup_list_lookup: None,
            storage_path: default_production_config.storage_path,
            cors_origins: default_production_config.cors_origins,
            max_upload_size_mb: default_production_config.max_upload_size_mb,
            provider_validation_public_https_only: default_production_config
                .provider_validation_public_https_only,
            openai_compat_litellm_enabled: default_production_config.openai_compat_litellm_enabled,
            storage_cleanup_owner_enabled: default_production_config.storage_cleanup_owner_enabled,
            rust_restore_executor_enabled: default_production_config.rust_restore_executor_enabled,
            task_queue_name: default_job_queue_names.task_queue_name,
            memory_writeback_queue_name: default_job_queue_names.memory_writeback_queue_name,
            memory_rebuild_queue_name: default_job_queue_names.memory_rebuild_queue_name,
            export_queue_name: default_job_queue_names.export_queue_name,
            backup_queue_name: default_job_queue_names.backup_queue_name,
            restore_queue_name: default_job_queue_names.restore_queue_name,
            moments_queue_name: default_job_queue_names.moments_queue_name,
            moments_dead_letter_queue_name: default_job_queue_names.moments_dead_letter_queue_name,
            diary_queue_name: default_job_queue_names.diary_queue_name,
            diary_dead_letter_queue_name: default_job_queue_names.diary_dead_letter_queue_name,
            error_log_cleanup_queue_name: default_job_queue_names.error_log_cleanup_queue_name,
            error_log_cleanup_dead_letter_queue_name: default_job_queue_names
                .error_log_cleanup_dead_letter_queue_name,
            db_pool: None,
            redis_client: None,
            auth_settings: None,
            bcrypt_cost: crate::config::DEFAULT_BCRYPT_COST,
            encryption_key_b64: None,
        }
    }
}

#[cfg(test)]
mod tests {
    use std::{fs, sync::Arc};

    use async_trait::async_trait;
    use axum::body::{Body, to_bytes};
    use axum::http::{Method, StatusCode};
    use flate2::{Compression, write::GzEncoder};
    use serde_json::{Map, Value, json};
    use tower::ServiceExt;
    use uuid::Uuid;

    #[test]
    fn candidate_write_conflict_maps_to_http_conflict() {
        let (status, payload) = super::map_candidate_write_error(
            crate::candidate_write::CandidateWriteError::Conflict(
                "Parent message is no longer active".to_string(),
            ),
        );

        assert_eq!(status, StatusCode::CONFLICT);
        assert!(
            payload
                .0
                .error
                .contains("Parent message is no longer active")
        );
    }

    #[test]
    fn invalid_restore_message_graph_maps_to_validation_error() {
        let (status, payload) = super::map_restore_archive_inspection_error(
            crate::restore_archive::RestoreArchiveInspectionError::InvalidMessageGraph(
                "message references a conversation outside the archive".to_string(),
            ),
        );

        assert_eq!(status, StatusCode::UNPROCESSABLE_ENTITY);
        assert!(payload.0.error.contains("conversation outside the archive"));
    }

    #[test]
    fn invalid_restore_import_graph_maps_to_validation_error() {
        let (status, payload) = super::map_restore_archive_inspection_error(
            crate::restore_archive::RestoreArchiveInspectionError::InvalidImportGraph(
                "sticker references media_assets outside the archive".to_string(),
            ),
        );

        assert_eq!(status, StatusCode::UNPROCESSABLE_ENTITY);
        assert!(payload.0.error.contains("media_assets outside the archive"));
    }

    use super::{
        AppState, build_app_state_from_config, build_router, health_payload,
        parity_contracts_payload,
    };
    use crate::candidate_write::CandidateWriteConfig;
    use crate::candidate_write::{
        CANDIDATE_CLEANUP_BACKUP_ARTIFACT_EVIDENCE_ROUTE,
        CANDIDATE_CLEANUP_EXPORT_ARTIFACT_EVIDENCE_ROUTE,
        CANDIDATE_CLEANUP_HANDOFF_CURRENT_SUMMARY_ROUTE, CANDIDATE_CLEANUP_HANDOFF_EVALUATE_ROUTE,
        CANDIDATE_CLEANUP_OLD_CLEANUP_DISABLEMENT_OBSERVATION_ROUTE,
        CANDIDATE_CLEANUP_PARTIAL_ARTIFACT_EVIDENCE_MATRIX_MATERIALIZE_ROUTE,
        CANDIDATE_CLEANUP_PARTIAL_ARTIFACT_EVIDENCE_MATRIX_ROUTE,
        CANDIDATE_CLEANUP_PARTIAL_ARTIFACT_WRITE_MATRIX_ROUTE,
        CANDIDATE_CLEANUP_PARTIAL_ARTIFACT_WRITE_OBSERVATION_ROUTE,
        CANDIDATE_CLEANUP_PREREQUISITE_MATRIX_MATERIALIZE_ROUTE,
        CANDIDATE_CLEANUP_PREREQUISITE_MATRIX_ROUTE,
        CANDIDATE_CLEANUP_PREREQUISITE_PACKET_MATERIALIZE_ROUTE,
        CANDIDATE_CLEANUP_PREREQUISITE_PACKET_ROUTE,
        CANDIDATE_CLEANUP_QUARANTINE_ROLLBACK_DRILL_ROUTE,
        CANDIDATE_CLEANUP_RESTORE_ARTIFACT_EVIDENCE_ROUTE,
        CANDIDATE_CLEANUP_RETENTION_EXECUTE_ROUTE, CANDIDATE_CLEANUP_RETENTION_PREVIEW_ROUTE,
        CANDIDATE_CLEANUP_ROLLBACK_DISCOVERABILITY_OBSERVATION_ROUTE,
        CANDIDATE_CLEANUP_UPLOAD_MEDIA_GENERATED_IMAGE_EVIDENCE_ROUTE,
        CANDIDATE_CLEANUP_WRITE_STOP_OBSERVATION_ROUTE,
        CANDIDATE_MEMORY_TABLE_FILL_PARSE_STOP_LINE,
        CandidateBackupRestoreVectorRebuildEnqueueRequest,
        CandidateBackupRestoreVectorRebuildEnqueueResponse,
        CandidateBackupRestoreVectorRebuildQueuedJob, CandidateBackupStartRequest,
        CandidateBackupStartResponse, CandidateChatFinalizeRequest, CandidateChatFinalizeResponse,
        CandidateCleanupQuarantineRollbackDrillRequest,
        CandidateCleanupQuarantineRollbackDrillResponse, CandidateCleanupRetentionExecuteRequest,
        CandidateCleanupRetentionExecuteResponse, CandidateCleanupRetentionPreviewRequest,
        CandidateCleanupRetentionPreviewResponse, CandidateExportStartRequest,
        CandidateExportStartResponse, CandidateImportExecuteRequest,
        CandidateImportExecuteResponse, CandidateMemoryCompressionRequest,
        CandidateMemoryCompressionResponse, CandidateMemoryRebuildRuntimeCancelRequest,
        CandidateMemoryRebuildRuntimeCancelResponse, CandidateMemoryRebuildRuntimeStartRequest,
        CandidateMemoryRebuildRuntimeStartResponse, CandidateMemoryUpdateEvent,
        CandidateMemoryVectorRecordRequest, CandidateMemoryVectorStoreRequest,
        CandidateMemoryVectorStoreResponse, CandidateMemoryWritebackDueAutoFillFoundationRequest,
        CandidateMemoryWritebackDueAutoFillFoundationResponse,
        CandidateMemoryWritebackEmbedRequest, CandidateMemoryWritebackEmbedResponse,
        CandidateMemoryWritebackExecuteRequest, CandidateMemoryWritebackExecuteResponse,
        CandidateMemoryWritebackPrepareRequest, CandidateMemoryWritebackPrepareResponse,
        CandidateMemoryWritebackProgressRequest, CandidateMemoryWritebackProgressResponse,
        CandidateMemoryWritebackStatus, CandidateMessageCancelRequest,
        CandidateMessageCancelResponse, CandidateMessageContentRequest,
        CandidateMessageContentResponse, CandidateMessageStartRequest,
        CandidateMessageStartResponse, CandidateRestoreStartRequest, CandidateRestoreStartResponse,
        CandidateTextGenerateRequest, CandidateTextGenerateResponse, CandidateTokenLedgerEntry,
        CandidateTokenUsageEvent, CandidateWriteError, CandidateWritePort,
        RESTORE_ARCHIVE_FILENAME_BASENAME_ERROR,
        cleanup_quarantine_rollback_drill_response_from_reports,
        cleanup_retention_execute_response_from_report,
    };
    use crate::config::{ApiShellConfig, ApiShellConfigParts};
    use crate::observability::{
        RUNTIME_JOB_OWNER_MODE, RUNTIME_JOB_QUEUE_METRICS_STOP_LINE, RUNTIME_PYTHON_FALLBACK_USAGE,
        RUNTIME_ROLLBACK_MODE, RUNTIME_ROUTE_OWNER_MODE, RUNTIME_SCHEDULER_METRICS_STOP_LINE,
        RUNTIME_SCHEDULER_OWNER_MODE, RUNTIME_STORAGE_OWNER_MODE,
        RUNTIME_UNEXPECTED_PYTHON_FALLBACK_USAGE_STOP_LINE,
        default_runtime_production_config_summary, runtime_observability_dimensions,
    };
    use crate::runtime_state_payload;
    use crate::{
        AsyncJobBackupStatusLookupError, AsyncJobBackupStatusLookupPort,
        AsyncJobBackupStatusLookupRequest, AsyncJobBackupStatusMaterializeRequest,
        AsyncJobExportHistoryLookupPort, BackupListLookupError, BackupListLookupPort,
        BackupListLookupRequest, BackupListMaterializeRequest, BackupStartMaterializeRequest,
        ExportDownloadNotReadyMaterializeRequest, ExportHistoryJobContract,
        ExportHistoryLookupError, ExportHistoryLookupRequest, ExportHistoryMaterializeRequest,
        ExportStartMaterializeRequest, ImportSuccessMaterializeRequest,
        MemoryRebuildActiveLookupRequest, MemoryRebuildCancelLookupRequest,
        MemoryRebuildControlPlaneJobContract, MemoryRebuildEstimateContract,
        MemoryRebuildEstimateLookupRequest, MemoryRebuildLookupError, MemoryRebuildLookupPort,
        MemoryRebuildStatusLookupRequest, MemoryTableFillApplyRuntimeRequest,
        MemoryTableFillApplyRuntimeResponse, MemoryTableFillColumnDescriptor,
        MemoryTableFillEmbeddingRuntimeRequest, MemoryTableFillEmbeddingRuntimeResponse,
        MemoryTableFillFinalizeInput, MemoryTableFillInstructionPlan,
        MemoryTableFillInstructionResult, MemoryTableFillParseRequest,
        MemoryTableFillParseResponse, MemoryTableFillResponseParserContext,
        ModelPresetCanonicalizeRequest, ModelPresetRequestFilterRequest,
        ProviderModelPolicyLookupRequest, ProviderValidationPlanRequest,
        RestoreStartMaterializeRequest, SettingsModelPresetValidationRequest,
        table_fill_finalize_plan,
    };
    use crate::{
        BACKUP_ARTIFACT_CLEANUP_EVIDENCE_STOP_LINE, BackupArtifactCleanupEvidenceContract,
        BackupArtifactCleanupEvidenceRequest, BackupListFileContract,
        CleanupArtifactClassPrerequisiteMatrixMaterializeRequest,
        CleanupArtifactClassPrerequisiteMatrixRequest, CleanupArtifactClassPrerequisitePacket,
        CleanupArtifactClassPrerequisitePacketMaterializeRequest,
        CleanupArtifactClassPrerequisitePacketRequest,
        CleanupArtifactWriteStopWritingObservationRequest,
        CleanupHandoffCurrentSummaryMaterializeRequest,
        CleanupOldCleanupDisablementObservationRequest,
        CleanupPartialArtifactEvidenceMatrixMaterializeRequest,
        CleanupPartialArtifactEvidenceMatrixRequest, CleanupPartialArtifactWriteMatrixRequest,
        CleanupPartialArtifactWriteObservationContract,
        CleanupPartialArtifactWriteObservationRequest,
        CleanupRollbackDiscoverabilityArtifactObservationRequest,
        EXPORT_ARTIFACT_CLEANUP_EVIDENCE_STOP_LINE, ExportArtifactCleanupEvidenceContract,
        ExportArtifactCleanupEvidenceRequest, GeneratedImageUploadLinkVisibilityEvidenceContract,
        MediaUploadWriteVisibilityEvidenceContract, RESTORE_ARTIFACT_CLEANUP_EVIDENCE_STOP_LINE,
        RESTORE_ROLLBACK_DISCOVERABILITY_STOP_LINE, RESTORE_UPLOAD_POST_STAGE_VISIBILITY_STOP_LINE,
        RestoreArchivePreflight, RestoreArtifactCleanupEvidenceContract,
        RestoreArtifactCleanupEvidenceRequest, RestoreImportNormalizationPlan,
        RestoreImportTableRows, RestoreUploadPostStageVisibilityPlan,
        RestoreUploadRollbackDiscoverabilityPlan,
        UPLOAD_MEDIA_GENERATED_IMAGE_CLEANUP_EVIDENCE_STOP_LINE,
        UploadMediaGeneratedImageCleanupEvidenceContract,
        UploadMediaGeneratedImageCleanupEvidenceRequest,
        materialize_cleanup_artifact_class_prerequisite_matrix,
        materialize_cleanup_artifact_class_prerequisite_packet,
        materialize_cleanup_artifact_write_stop_writing_observation,
        materialize_cleanup_old_cleanup_disablement_observation,
        materialize_cleanup_rollback_artifact_discoverability_observation,
    };
    use crate::{
        CHARACTER_CREATE_PREFLIGHT_ROUTE, CHARACTER_DELETE_PREFLIGHT_ROUTE,
        CHARACTER_UPDATE_PREFLIGHT_ROUTE, CONVERSATION_BRANCH_SWITCH_PREFLIGHT_ROUTE,
        CONVERSATION_CHAT_IMPORT_PREFLIGHT_ROUTE, CONVERSATION_CREATE_PREFLIGHT_ROUTE,
        CONVERSATION_DELETE_PREFLIGHT_ROUTE, CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_ROUTE,
        CONVERSATION_MESSAGE_DELETE_PREFLIGHT_ROUTE, CONVERSATION_MESSAGE_EDIT_PREFLIGHT_ROUTE,
        CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_ROUTE, CONVERSATION_MESSAGE_SEND_PREFLIGHT_ROUTE,
        CONVERSATION_UPDATE_PREFLIGHT_ROUTE, MEMORY_TABLE_FILL_AUTO_CONFIG_UPSERT_PREFLIGHT_ROUTE,
        MEMORY_TABLE_FILL_SCHEME_BLOCK_CREATE_PREFLIGHT_ROUTE,
        MEMORY_TABLE_FILL_SCHEME_BLOCK_DELETE_PREFLIGHT_ROUTE,
        MEMORY_TABLE_FILL_SCHEME_BLOCK_REORDER_PREFLIGHT_ROUTE,
        MEMORY_TABLE_FILL_SCHEME_BLOCK_UPDATE_PREFLIGHT_ROUTE,
        MEMORY_TABLE_FILL_SCHEME_CREATE_PREFLIGHT_ROUTE,
        MEMORY_TABLE_FILL_SCHEME_UPDATE_PREFLIGHT_ROUTE,
        MEMORY_TABLE_SCHEME_CREATE_PREFLIGHT_ROUTE, MEMORY_TABLE_SCHEME_DELETE_PREFLIGHT_ROUTE,
        MEMORY_TABLE_SCHEME_DUPLICATE_PREFLIGHT_ROUTE, MEMORY_TABLE_SCHEME_UPDATE_PREFLIGHT_ROUTE,
        MEMORY_VECTOR_CLEAR_PREFLIGHT_ROUTE,
    };
    use crate::{
        async_job_backup_job_status_contracts, backup_list_contracts, backup_start_contracts,
        calendar_contracts, character_conversation_contracts, character_http_error_contracts,
        character_read_contracts, character_write_contracts, conversation_http_error_contracts,
        conversation_read_contracts, error_report_contracts,
        export_download_missing_file_contracts, export_download_not_ready_contracts,
        export_history_contracts, export_start_contracts,
        hybrid_candidate_domain_owner_chain_contracts, import_error_contracts,
        import_success_contracts, memory_rebuild_contract_catalog, memory_route_family_contracts,
        memory_table_fill_http_error_contracts, message_history_read_contracts,
        model_preset_contracts, model_preset_http_error_contracts, model_preset_read_contracts,
        prompt_default_scaffolding_contracts, prompt_http_error_contracts, prompt_read_contracts,
        prompt_variable_catalog_contracts, provider_credential_http_error_contracts,
        provider_credential_read_contracts, provider_model_policy_contracts,
        provider_model_prompt_contracts, provider_validation_contracts,
        public_route_family_migration_contracts, restore_error_contracts, restore_start_contracts,
        runtime_domain_ownership_contracts, runtime_job_queue_contracts,
        settings_model_preset_validation_contracts, sticker_contracts,
        storage_artifact_handoff_contracts, user_profile_contracts,
    };
    use blackbox_auth::TokenKind;
    use blackbox_provider_gateway::AdapterKind;
    use blackbox_runtime_kernel::{
        AsyncJobStatus, ChatSseEventName, MEMORY_RETRIEVE_CONTRACT, MemoryRecallStep,
    };
    use blackbox_runtime_kernel::{
        CandidateWriteDomain, ChatStreamWritePlan, MemoryWritebackCommand, RuntimeMode,
        TokenUsageLedgerWrite,
    };

    #[derive(Default)]
    struct StubCandidateWritePort;

    #[derive(Default)]
    struct StubMemoryRebuildLookupPort;

    #[derive(Default)]
    struct StubBackupJobStatusLookupPort;

    #[derive(Default)]
    struct StubExportHistoryLookupPort;

    #[derive(Default)]
    struct StubBackupListLookupPort;

    fn authenticated_request_builder() -> axum::http::request::Builder {
        axum::http::Request::<()>::builder().header(
            super::BLACKBOX_INTERNAL_SERVICE_TOKEN_HEADER,
            super::TEST_INTERNAL_SERVICE_TOKEN,
        )
    }

    fn state_with_storage_path(storage_path: &str) -> AppState {
        let mut state = AppState::test_stub(RuntimeMode::ReadOnlyParity);
        state.storage_path = storage_path.to_string();
        state
    }

    fn candidate_write_domain_names() -> Vec<&'static str> {
        CandidateWriteDomain::ALL
            .map(CandidateWriteDomain::as_str)
            .to_vec()
    }

    fn cleanup_partial_artifact_write_observation_request(
        artifact_class: &str,
    ) -> CleanupPartialArtifactWriteObservationRequest {
        CleanupPartialArtifactWriteObservationRequest {
            artifact_class: artifact_class.to_string(),
            rust_write_evidence_ref: format!("{artifact_class} Rust write evidence"),
            rust_discover_or_serve_evidence_ref: format!(
                "{artifact_class} Rust discover/serve evidence"
            ),
        }
    }

    fn cleanup_partial_artifact_write_matrix_request() -> CleanupPartialArtifactWriteMatrixRequest {
        CleanupPartialArtifactWriteMatrixRequest {
            artifact_observations: vec![
                cleanup_partial_artifact_write_observation_request("backup_artifact"),
                cleanup_partial_artifact_write_observation_request("export_artifact"),
                cleanup_partial_artifact_write_observation_request("restore_artifact"),
                cleanup_partial_artifact_write_observation_request("upload_media_generated_image"),
            ],
        }
    }

    fn backup_artifact_cleanup_evidence_request() -> BackupArtifactCleanupEvidenceRequest {
        BackupArtifactCleanupEvidenceRequest {
            backup: BackupListFileContract {
                filename: "2026-06-08.tar.gz".to_string(),
                size_bytes: 2048,
            },
        }
    }

    fn export_artifact_cleanup_evidence_request() -> ExportArtifactCleanupEvidenceRequest {
        ExportArtifactCleanupEvidenceRequest {
            export: ExportHistoryJobContract {
                job_id: "00000000-0000-0000-0000-000000000101".to_string(),
                status: "completed".to_string(),
                filename: Some("00000000-0000-0000-0000-000000000101.tar.gz".to_string()),
                size_bytes: Some(4096),
                created_at: "2026-02-09T12:00:00Z".to_string(),
                updated_at: "2026-02-09T12:05:00Z".to_string(),
                error_message: None,
                export_file_exists: true,
            },
        }
    }

    fn restore_artifact_cleanup_evidence_request() -> RestoreArtifactCleanupEvidenceRequest {
        RestoreArtifactCleanupEvidenceRequest {
            archive_filename: "restore-2026-06-08.tar.gz".to_string(),
            archive_size_bytes: 8192,
            preflight: RestoreArchivePreflight {
                data_json_tables: vec!["ai_characters".to_string(), "messages".to_string()],
                upload_file_entries: vec!["uploads/user/new-image.png".to_string()],
                import_table_rows: vec![
                    RestoreImportTableRows {
                        table_name: "ai_characters".to_string(),
                        row_count: 1,
                    },
                    RestoreImportTableRows {
                        table_name: "messages".to_string(),
                        row_count: 2,
                    },
                ],
                rebuild_character_ids: vec![],
                has_user_metadata: false,
                has_user_profiles: false,
                keep_existing_user_profiles: true,
                normalization: RestoreImportNormalizationPlan {
                    restorable_user_metadata_fields: vec![],
                    sticker_legacy_field_cleanup_rows: 0,
                    sticker_tag_migrations: vec![],
                    ai_character_profile_fields_to_clear: 0,
                    conversation_rows_needing_default_profile: 0,
                },
                upload_stage_would_replace_existing: true,
            },
            rollback_discoverability: RestoreUploadRollbackDiscoverabilityPlan {
                archive_upload_file_entries: vec!["uploads/user/new-image.png".to_string()],
                existing_upload_file_entries: vec!["uploads/old.txt".to_string()],
                upload_stage_would_replace_existing: true,
                stop_line: RESTORE_ROLLBACK_DISCOVERABILITY_STOP_LINE.to_string(),
            },
            post_stage_visibility: Some(RestoreUploadPostStageVisibilityPlan {
                staged_upload_file_entries: vec!["uploads/user/new-image.png".to_string()],
                visible_upload_file_entries: vec!["uploads/user/new-image.png".to_string()],
                missing_visible_staged_upload_entries: vec![],
                unexpected_visible_upload_entries: vec![],
                stage_result_visibility_ready: true,
                replaced_existing_uploads: true,
                stop_line: RESTORE_UPLOAD_POST_STAGE_VISIBILITY_STOP_LINE.to_string(),
            }),
        }
    }

    fn upload_media_generated_image_cleanup_evidence_request()
    -> UploadMediaGeneratedImageCleanupEvidenceRequest {
        UploadMediaGeneratedImageCleanupEvidenceRequest {
            media_upload_evidence: MediaUploadWriteVisibilityEvidenceContract {
                storage_path:
                    "uploads/00000000-0000-0000-0000-000000000123/2026/04/1234abcd_photo.png"
                        .to_string(),
                content_checksum:
                    "1111111111111111111111111111111111111111111111111111111111111111"
                        .to_string(),
                bytes_written: 33,
                visible_byte_size: 33,
                write_response_matches_upload: true,
                visibility_matches_write: true,
                rust_write_evidence_ready: true,
                rust_discover_or_serve_evidence_ready: true,
                same_artifact_checked: true,
                owner_boundary:
                    "rust candidate-write media upload evidence below Python-owned public media route"
                        .to_string(),
                stop_line: crate::MEDIA_UPLOAD_WRITE_VISIBILITY_EVIDENCE_STOP_LINE.to_string(),
            },
            generated_image_evidence: GeneratedImageUploadLinkVisibilityEvidenceContract {
                storage_path:
                    "uploads/00000000-0000-0000-0000-000000000123/2026/04/1234abcd_generated_abcdef12.png"
                        .to_string(),
                content_checksum:
                    "2222222222222222222222222222222222222222222222222222222222222222"
                        .to_string(),
                media_asset_id: Uuid::parse_str("00000000-0000-0000-0000-000000000777")
                    .expect("valid media asset id"),
                message_media_id: Uuid::parse_str("00000000-0000-0000-0000-000000000888")
                    .expect("valid message media id"),
                message_id: Uuid::parse_str("00000000-0000-0000-0000-000000000789")
                    .expect("valid message id"),
                bytes_written: 33,
                visible_byte_size: 33,
                upload_response_matches_request: true,
                link_targets_created_asset: true,
                visibility_matches_write: true,
                rust_generated_image_write_evidence_ready: true,
                rust_message_media_link_evidence_ready: true,
                rust_discover_or_serve_evidence_ready: true,
                same_artifact_checked: true,
                owner_boundary:
                    "rust candidate-write generated-image upload/link evidence below Python-owned runtime"
                        .to_string(),
                stop_line: crate::GENERATED_IMAGE_UPLOAD_LINK_VISIBILITY_EVIDENCE_STOP_LINE
                    .to_string(),
            },
        }
    }

    fn cleanup_partial_artifact_observation(
        artifact_class: &str,
    ) -> CleanupPartialArtifactWriteObservationContract {
        crate::materialize_cleanup_partial_artifact_write_observation(
            cleanup_partial_artifact_write_observation_request(artifact_class),
        )
        .expect("partial artifact observation should materialize")
    }

    fn cleanup_partial_artifact_evidence_matrix_request()
    -> CleanupPartialArtifactEvidenceMatrixRequest {
        CleanupPartialArtifactEvidenceMatrixRequest {
            backup_artifact: BackupArtifactCleanupEvidenceContract {
                partial_observation: cleanup_partial_artifact_observation("backup_artifact"),
                filename: "2026-06-08.tar.gz".to_string(),
                size_bytes: 2048,
                rust_write_ready: true,
                rust_discover_or_serve_ready: true,
                cleanup_handoff_ready: false,
                owner_boundary:
                    "Rust backup artifact list evidence below Python storage cleanup authority"
                        .to_string(),
                stop_line: BACKUP_ARTIFACT_CLEANUP_EVIDENCE_STOP_LINE.to_string(),
            },
            export_artifact: ExportArtifactCleanupEvidenceContract {
                partial_observation: cleanup_partial_artifact_observation("export_artifact"),
                job_id: "00000000-0000-0000-0000-000000000099".to_string(),
                filename: "00000000-0000-0000-0000-000000000099.tar.gz".to_string(),
                size_bytes: 4096,
                rust_write_ready: true,
                rust_discover_or_serve_ready: true,
                cleanup_handoff_ready: false,
                owner_boundary:
                    "Rust export artifact history/download evidence below Python storage cleanup authority"
                        .to_string(),
                stop_line: EXPORT_ARTIFACT_CLEANUP_EVIDENCE_STOP_LINE.to_string(),
            },
            restore_artifact: RestoreArtifactCleanupEvidenceContract {
                partial_observation: cleanup_partial_artifact_observation("restore_artifact"),
                archive_filename: "restore-2026-06-08.tar.gz".to_string(),
                archive_size_bytes: 8192,
                import_table_count: 2,
                upload_file_count: 1,
                rollback_existing_upload_count: 1,
                staged_upload_file_count: 1,
                visible_upload_file_count: 1,
                post_stage_visibility_ready: true,
                rust_write_ready: true,
                rust_discover_or_serve_ready: true,
                cleanup_handoff_ready: false,
                rollback_discoverability_stop_line: "restore rollback discoverability prep"
                    .to_string(),
                post_stage_visibility_stop_line: Some(
                    RESTORE_UPLOAD_POST_STAGE_VISIBILITY_STOP_LINE.to_string(),
                ),
                owner_boundary:
                    "Rust restore archive preflight evidence below Python restore/storage cleanup authority"
                        .to_string(),
                stop_line: RESTORE_ARTIFACT_CLEANUP_EVIDENCE_STOP_LINE.to_string(),
            },
            upload_media_generated_image: UploadMediaGeneratedImageCleanupEvidenceContract {
                partial_observation: cleanup_partial_artifact_observation(
                    "upload_media_generated_image",
                ),
                media_upload_storage_path:
                    "uploads/00000000-0000-0000-0000-000000000123/2026/04/media.png"
                        .to_string(),
                media_upload_visible_byte_size: 33,
                generated_image_storage_path:
                    "uploads/00000000-0000-0000-0000-000000000123/2026/04/generated.png"
                        .to_string(),
                generated_image_media_asset_id: Uuid::parse_str(
                    "00000000-0000-0000-0000-000000000777",
                )
                .expect("uuid should parse"),
                generated_image_message_media_id: Uuid::parse_str(
                    "00000000-0000-0000-0000-000000000888",
                )
                .expect("uuid should parse"),
                generated_image_message_id: Uuid::parse_str(
                    "00000000-0000-0000-0000-000000000789",
                )
                .expect("uuid should parse"),
                generated_image_visible_byte_size: 33,
                media_upload_write_ready: true,
                media_upload_discover_or_serve_ready: true,
                generated_image_write_ready: true,
                generated_image_message_media_link_ready: true,
                generated_image_discover_or_serve_ready: true,
                cleanup_handoff_ready: false,
                owner_boundary:
                    "Rust upload/media/generated-image evidence below Python storage cleanup authority"
                        .to_string(),
                stop_line: UPLOAD_MEDIA_GENERATED_IMAGE_CLEANUP_EVIDENCE_STOP_LINE.to_string(),
            },
        }
    }

    fn cleanup_partial_artifact_evidence_matrix_materialize_request()
    -> CleanupPartialArtifactEvidenceMatrixMaterializeRequest {
        CleanupPartialArtifactEvidenceMatrixMaterializeRequest {
            backup_artifact: backup_artifact_cleanup_evidence_request(),
            export_artifact: export_artifact_cleanup_evidence_request(),
            restore_artifact: restore_artifact_cleanup_evidence_request(),
            upload_media_generated_image: upload_media_generated_image_cleanup_evidence_request(),
        }
    }

    fn cleanup_write_stop_observation_request(
        artifact_class: &str,
    ) -> CleanupArtifactWriteStopWritingObservationRequest {
        CleanupArtifactWriteStopWritingObservationRequest {
            artifact_class: artifact_class.to_string(),
            rust_write_evidence_ref: format!("{artifact_class} Rust write evidence"),
            rust_discover_or_serve_evidence_ref: format!(
                "{artifact_class} Rust discover/serve evidence"
            ),
            old_owner_stop_writing_evidence_ref: format!(
                "{artifact_class} old owner stop-writing evidence"
            ),
        }
    }

    fn cleanup_old_cleanup_disablement_observation_request(
        artifact_class: &str,
    ) -> CleanupOldCleanupDisablementObservationRequest {
        CleanupOldCleanupDisablementObservationRequest {
            artifact_class: artifact_class.to_string(),
            old_cleanup_disabled_evidence_ref: format!(
                "{artifact_class} old-cleaner disablement evidence"
            ),
            no_duplicate_deletion_or_orphan_evidence_ref: format!(
                "{artifact_class} duplicate/orphan safety evidence"
            ),
        }
    }

    fn cleanup_rollback_discoverability_observation_request(
        artifact_class: &str,
    ) -> CleanupRollbackDiscoverabilityArtifactObservationRequest {
        CleanupRollbackDiscoverabilityArtifactObservationRequest {
            artifact_class: artifact_class.to_string(),
            python_rollback_list_evidence_ref: format!(
                "{artifact_class} Python rollback list evidence"
            ),
            python_rollback_read_or_serve_evidence_ref: format!(
                "{artifact_class} Python rollback read/serve evidence"
            ),
            no_duplicate_deletion_or_orphan_evidence_ref: format!(
                "{artifact_class} rollback duplicate/orphan safety evidence"
            ),
            post_handoff_drill_evidence_ref: format!(
                "{artifact_class} post-handoff rollback drill evidence"
            ),
        }
    }

    fn cleanup_prerequisite_packet_request(
        artifact_class: &str,
    ) -> CleanupArtifactClassPrerequisitePacketRequest {
        CleanupArtifactClassPrerequisitePacketRequest {
            artifact_write_stop_writing:
                materialize_cleanup_artifact_write_stop_writing_observation(
                    cleanup_write_stop_observation_request(artifact_class),
                )
                .expect("write plus stop-writing contract should materialize"),
            old_cleanup_disablement: materialize_cleanup_old_cleanup_disablement_observation(
                cleanup_old_cleanup_disablement_observation_request(artifact_class),
            )
            .expect("old-cleaner disablement contract should materialize"),
            rollback_discoverability:
                materialize_cleanup_rollback_artifact_discoverability_observation(
                    cleanup_rollback_discoverability_observation_request(artifact_class),
                )
                .expect("rollback discoverability contract should materialize"),
        }
    }

    fn cleanup_prerequisite_packet_materialize_request(
        artifact_class: &str,
    ) -> CleanupArtifactClassPrerequisitePacketMaterializeRequest {
        CleanupArtifactClassPrerequisitePacketMaterializeRequest {
            artifact_write_stop_writing: cleanup_write_stop_observation_request(artifact_class),
            old_cleanup_disablement: cleanup_old_cleanup_disablement_observation_request(
                artifact_class,
            ),
            rollback_discoverability: cleanup_rollback_discoverability_observation_request(
                artifact_class,
            ),
        }
    }

    fn cleanup_prerequisite_packet(artifact_class: &str) -> CleanupArtifactClassPrerequisitePacket {
        materialize_cleanup_artifact_class_prerequisite_packet(cleanup_prerequisite_packet_request(
            artifact_class,
        ))
        .expect("same-class prerequisite packet should materialize")
    }

    fn cleanup_prerequisite_matrix_request() -> CleanupArtifactClassPrerequisiteMatrixRequest {
        CleanupArtifactClassPrerequisiteMatrixRequest {
            prerequisite_packets: [
                "backup_artifact",
                "export_artifact",
                "restore_artifact",
                "upload_media_generated_image",
            ]
            .into_iter()
            .map(cleanup_prerequisite_packet)
            .collect(),
        }
    }

    fn cleanup_prerequisite_matrix_materialize_request()
    -> CleanupArtifactClassPrerequisiteMatrixMaterializeRequest {
        CleanupArtifactClassPrerequisiteMatrixMaterializeRequest {
            prerequisite_packets: [
                "backup_artifact",
                "export_artifact",
                "restore_artifact",
                "upload_media_generated_image",
            ]
            .into_iter()
            .map(cleanup_prerequisite_packet_materialize_request)
            .collect(),
        }
    }

    fn cleanup_handoff_current_summary_request() -> CleanupHandoffCurrentSummaryMaterializeRequest {
        CleanupHandoffCurrentSummaryMaterializeRequest {
            prerequisite_matrix: materialize_cleanup_artifact_class_prerequisite_matrix(
                cleanup_prerequisite_matrix_request(),
            )
            .expect("all-class prerequisite matrix should materialize"),
            rollback_discoverability_after_real_handoff_ref: String::new(),
            external_storage_signoff_verdict_ref: String::new(),
            route_owner_manifest_storage_flip_ref: String::new(),
            storage_migration_adr_approval_ref: String::new(),
        }
    }

    #[async_trait]
    impl CandidateWritePort for StubCandidateWritePort {
        async fn create_message_start(
            &self,
            request: &CandidateMessageStartRequest,
        ) -> Result<CandidateMessageStartResponse, CandidateWriteError> {
            Ok(CandidateMessageStartResponse {
                message_id: Uuid::parse_str("00000000-0000-0000-0000-000000000123")
                    .expect("uuid should parse"),
                conversation_id: request.conversation_id,
                role: "assistant",
                regen_group_id: request.regen_group_id,
            })
        }

        async fn finalize_chat_message(
            &self,
            request: &CandidateChatFinalizeRequest,
        ) -> Result<CandidateChatFinalizeResponse, CandidateWriteError> {
            Ok(CandidateChatFinalizeResponse {
                assistant_message_id: request.assistant_message_id,
                token_usage_event: CandidateTokenUsageEvent {
                    provider: request.plan.token_usage.provider.clone(),
                    model: request.plan.token_usage.model.clone(),
                    prompt_tokens: request.plan.token_usage.prompt_tokens,
                    cache_write_prompt_tokens: request.plan.token_usage.cache_write_prompt_tokens,
                    cache_read_prompt_tokens: request.plan.token_usage.cache_read_prompt_tokens,
                    completion_tokens: request.plan.token_usage.completion_tokens,
                    total_tokens: request.plan.token_usage.total_tokens,
                    estimated_cost: request.plan.token_usage.estimated_cost,
                },
                memory_update_event: request.plan.memory_writeback.as_ref().map(|_| {
                    CandidateMemoryUpdateEvent {
                        message_id: request.assistant_message_id,
                        status: "enqueued",
                    }
                }),
            })
        }

        async fn persist_chat_message_content(
            &self,
            request: &CandidateMessageContentRequest,
        ) -> Result<CandidateMessageContentResponse, CandidateWriteError> {
            Ok(CandidateMessageContentResponse {
                assistant_message_id: request.assistant_message_id,
            })
        }

        async fn cancel_chat_message(
            &self,
            request: &CandidateMessageCancelRequest,
        ) -> Result<CandidateMessageCancelResponse, CandidateWriteError> {
            Ok(CandidateMessageCancelResponse {
                assistant_message_id: request.assistant_message_id,
                outcome: if request.partial_content.is_empty() {
                    crate::candidate_write::CandidateMessageCancelOutcome::SoftDeleted
                } else {
                    crate::candidate_write::CandidateMessageCancelOutcome::PartialPersisted
                },
                restored_message_id: request.restore_message_id,
            })
        }

        async fn record_token_usage(
            &self,
            plan: &ChatStreamWritePlan,
        ) -> Result<CandidateTokenLedgerEntry, CandidateWriteError> {
            Ok(CandidateTokenLedgerEntry {
                id: Uuid::parse_str("00000000-0000-0000-0000-000000000124")
                    .expect("uuid should parse"),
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

        async fn enqueue_memory_writeback(
            &self,
            _command: &MemoryWritebackCommand,
            message_id: Uuid,
        ) -> Result<CandidateMemoryWritebackStatus, CandidateWriteError> {
            Ok(CandidateMemoryWritebackStatus {
                message_id,
                status: "enqueued",
            })
        }

        async fn prepare_memory_writeback(
            &self,
            request: &CandidateMemoryWritebackPrepareRequest,
        ) -> Result<CandidateMemoryWritebackPrepareResponse, CandidateWriteError> {
            Ok(CandidateMemoryWritebackPrepareResponse {
                progress_message_id: request.message_ids.last().copied(),
                user_profile_id: request.user_profile_id,
                message_count: request.message_ids.len(),
                skip_reason: None,
                record_plans: vec![],
            })
        }

        async fn embed_memory_writeback_texts(
            &self,
            request: &CandidateMemoryWritebackEmbedRequest,
        ) -> Result<CandidateMemoryWritebackEmbedResponse, CandidateWriteError> {
            Ok(CandidateMemoryWritebackEmbedResponse {
                provider: "openai".to_string(),
                model: "text-embedding-3-small".to_string(),
                vectors: request.texts.iter().map(|_| vec![0.1, 0.2]).collect(),
                prompt_tokens: 8,
                cache_write_prompt_tokens: 0,
                cache_read_prompt_tokens: 2,
                completion_tokens: 0,
                total_tokens: 8,
                estimated_cost: 0.0,
            })
        }

        async fn generate_text(
            &self,
            request: &CandidateTextGenerateRequest,
        ) -> Result<CandidateTextGenerateResponse, CandidateWriteError> {
            Ok(CandidateTextGenerateResponse {
                provider: "openai".to_string(),
                model: "gpt-4o-mini".to_string(),
                content: format!("generated: {}", request.task_type),
                prompt_tokens: 12,
                cache_write_prompt_tokens: 0,
                cache_read_prompt_tokens: 0,
                completion_tokens: 6,
                total_tokens: 18,
                estimated_cost: 0.0,
            })
        }

        async fn store_memory_vector_records(
            &self,
            request: &CandidateMemoryVectorStoreRequest,
        ) -> Result<CandidateMemoryVectorStoreResponse, CandidateWriteError> {
            Ok(CandidateMemoryVectorStoreResponse {
                stored_count: request.records.len(),
            })
        }

        async fn write_memory_writeback_progress(
            &self,
            request: &CandidateMemoryWritebackProgressRequest,
        ) -> Result<CandidateMemoryWritebackProgressResponse, CandidateWriteError> {
            Ok(CandidateMemoryWritebackProgressResponse {
                message_id: request.message_id,
                step: request.step.clone(),
                status: request.status.clone(),
            })
        }

        async fn compress_memory_tables(
            &self,
            _request: &CandidateMemoryCompressionRequest,
        ) -> Result<CandidateMemoryCompressionResponse, CandidateWriteError> {
            Ok(CandidateMemoryCompressionResponse {
                world_anchor_compressed: true,
                character_dynamics_compressed: 1,
            })
        }

        async fn execute_memory_writeback(
            &self,
            request: &CandidateMemoryWritebackExecuteRequest,
        ) -> Result<CandidateMemoryWritebackExecuteResponse, CandidateWriteError> {
            Ok(CandidateMemoryWritebackExecuteResponse {
                progress_message_id: request.message_ids.last().copied(),
                user_profile_id: request.user_profile_id,
                status: "ok".to_string(),
                chunks_stored: request.message_ids.len().saturating_sub(1),
                compression: Some(CandidateMemoryCompressionResponse {
                    world_anchor_compressed: true,
                    character_dynamics_compressed: 1,
                }),
                error: None,
            })
        }

        async fn execute_memory_writeback_due_auto_fill_foundation(
            &self,
            request: &CandidateMemoryWritebackDueAutoFillFoundationRequest,
        ) -> Result<CandidateMemoryWritebackDueAutoFillFoundationResponse, CandidateWriteError>
        {
            let auto_fill_error = request.prompt.contains("apply-error");
            Ok(CandidateMemoryWritebackDueAutoFillFoundationResponse {
                thought: Some("stub due auto-fill foundation".to_string()),
                instruction_count: 1,
                applied_count: usize::from(!auto_fill_error),
                apply_error_count: usize::from(auto_fill_error),
                embedding_candidate_count: usize::from(!auto_fill_error),
                embedding_attempted: !auto_fill_error,
                embedding_error_count: 0,
                embedding_warning_count: 0,
                embedding_results: vec![],
                finalize_plan: table_fill_finalize_plan(&MemoryTableFillFinalizeInput {
                    execute_status: request.execute_status.clone(),
                    chunks_stored: request.chunks_stored.try_into().unwrap_or(u32::MAX),
                    error: request.error.clone(),
                    auto_fill_updated: !auto_fill_error,
                    auto_fill_error,
                    progress_message_id: request.progress_message_id,
                }),
                primitive_sequence: vec![
                    "candidate_text_generate:table_fill".to_string(),
                    "memory_table_fill_parse".to_string(),
                    "memory_table_fill_apply".to_string(),
                    "memory_table_fill_embedding_optional".to_string(),
                    "memory_table_fill_finalize_plan".to_string(),
                ],
                runtime_owner:
                    "rust memory-writeback-worker due auto-fill runtime; Python finalize is opt-in rollback only"
                        .to_string(),
                stop_line: crate::candidate_write::CANDIDATE_MEMORY_WRITEBACK_DUE_AUTO_FILL_FOUNDATION_STOP_LINE.to_string(),
            })
        }

        async fn parse_memory_table_fill_response(
            &self,
            request: &MemoryTableFillParseRequest,
        ) -> Result<MemoryTableFillParseResponse, CandidateWriteError> {
            let mut response = crate::parse_memory_table_fill_apply_request(request);
            response.stop_line = CANDIDATE_MEMORY_TABLE_FILL_PARSE_STOP_LINE.to_string();
            Ok(response)
        }

        async fn apply_memory_table_fill(
            &self,
            request: &MemoryTableFillApplyRuntimeRequest,
        ) -> Result<MemoryTableFillApplyRuntimeResponse, CandidateWriteError> {
            Ok(MemoryTableFillApplyRuntimeResponse {
                results: request
                    .instructions
                    .iter()
                    .enumerate()
                    .map(|(index, instruction)| MemoryTableFillInstructionResult {
                        index,
                        success: true,
                        record_id: instruction.record_id.or_else(|| {
                            Some(
                                Uuid::parse_str("00000000-0000-0000-0000-000000000999")
                                    .expect("uuid should parse"),
                            )
                        }),
                        error: None,
                        typed_fields: crate::memory_table_fill_apply_plan::extract_memory_table_fill_typed_fields(
                            &instruction.table,
                            &instruction.data,
                        ),
                    })
                    .collect(),
                runtime_owner:
                    "rust repository-neutral apply service; Python production owner remains"
                        .to_string(),
                stop_line: "stubbed table-fill apply; production owner remains Python".to_string(),
            })
        }

        async fn apply_memory_table_fill_embedding(
            &self,
            request: &MemoryTableFillEmbeddingRuntimeRequest,
        ) -> Result<MemoryTableFillEmbeddingRuntimeResponse, CandidateWriteError> {
            Ok(MemoryTableFillEmbeddingRuntimeResponse {
                results: request
                    .candidates
                    .iter()
                    .map(|candidate| crate::MemoryTableFillEmbeddingInstructionResult {
                        index: candidate.index,
                        table: candidate.table.clone(),
                        record_id: candidate.record_id,
                        status: "embedded".to_string(),
                        embedding_dim: Some(2),
                        token_usage_recorded: true,
                        embedding_written: true,
                        error: None,
                        warnings: vec![],
                    })
                    .collect(),
                runtime_owner:
                    "rust repository-neutral embedding side-effect service; Python production owner remains"
                        .to_string(),
                stop_line: "stubbed table-fill embedding; production owner remains Python"
                    .to_string(),
            })
        }

        async fn start_memory_rebuild_runtime(
            &self,
            request: &CandidateMemoryRebuildRuntimeStartRequest,
        ) -> Result<CandidateMemoryRebuildRuntimeStartResponse, CandidateWriteError> {
            Ok(CandidateMemoryRebuildRuntimeStartResponse {
                job_id: "00000000-0000-0000-0000-000000000010".to_string(),
                status: "pending".to_string(),
                mode: request.mode.clone(),
            })
        }

        async fn cancel_memory_rebuild_runtime(
            &self,
            request: &CandidateMemoryRebuildRuntimeCancelRequest,
        ) -> Result<CandidateMemoryRebuildRuntimeCancelResponse, CandidateWriteError> {
            Ok(CandidateMemoryRebuildRuntimeCancelResponse {
                ok: true,
                discard: request.discard,
            })
        }

        async fn enqueue_backup_restore_vector_rebuilds(
            &self,
            request: &CandidateBackupRestoreVectorRebuildEnqueueRequest,
        ) -> Result<CandidateBackupRestoreVectorRebuildEnqueueResponse, CandidateWriteError>
        {
            let mut seen = std::collections::HashSet::new();
            Ok(CandidateBackupRestoreVectorRebuildEnqueueResponse {
                queued_jobs: request
                    .character_ids
                    .iter()
                    .filter(|character_id| seen.insert(**character_id))
                    .map(
                        |character_id| CandidateBackupRestoreVectorRebuildQueuedJob {
                            character_id: character_id.to_string(),
                            job_id: "00000000-0000-0000-0000-000000000010".to_string(),
                        },
                    )
                    .collect(),
                warnings: vec![],
            })
        }

        async fn start_backup_runtime(
            &self,
            request: &CandidateBackupStartRequest,
        ) -> Result<CandidateBackupStartResponse, CandidateWriteError> {
            Ok(CandidateBackupStartResponse {
                job_id: "00000000-0000-0000-0000-000000000322".to_string(),
                status: "pending".to_string(),
                target_date: request.target_date.clone(),
            })
        }

        async fn start_export_runtime(
            &self,
            _request: &CandidateExportStartRequest,
        ) -> Result<CandidateExportStartResponse, CandidateWriteError> {
            Ok(CandidateExportStartResponse {
                job_id: "00000000-0000-0000-0000-000000000321".to_string(),
                status: "pending".to_string(),
                message: "Export job started. Check status with GET /api/v1/data/jobs/{job_id}."
                    .to_string(),
            })
        }

        async fn start_restore_runtime(
            &self,
            request: &CandidateRestoreStartRequest,
        ) -> Result<CandidateRestoreStartResponse, CandidateWriteError> {
            Ok(CandidateRestoreStartResponse {
                job_id: if request.filename == "missing.tar.gz" {
                    "00000000-0000-0000-0000-000000000000".to_string()
                } else {
                    "00000000-0000-0000-0000-000000000323".to_string()
                },
                status: "pending".to_string(),
                message: "Restore job started. Your data will be read-only during restore."
                    .to_string(),
            })
        }

        async fn execute_import_upload(
            &self,
            _request: &CandidateImportExecuteRequest,
            _storage_path: &str,
        ) -> Result<CandidateImportExecuteResponse, CandidateWriteError> {
            Ok(CandidateImportExecuteResponse {
                job_id: "00000000-0000-0000-0000-000000000324".to_string(),
                status: "ok".to_string(),
                message: Some("Import (replace) completed".to_string()),
                queued_rebuild_jobs: vec![],
                warnings: vec![],
                error: None,
            })
        }

        async fn preview_cleanup_retention(
            &self,
            request: &CandidateCleanupRetentionPreviewRequest,
            storage_path: &str,
        ) -> Result<CandidateCleanupRetentionPreviewResponse, CandidateWriteError> {
            let scope = crate::cleanup_plan::cleanup_artifact_scope(
                &std::path::PathBuf::from(storage_path),
                request.artifact_class,
                request.user_id,
            )
            .map_err(|err| CandidateWriteError::InvalidInput(err.to_string()))?;
            let keep = request.keep.unwrap_or(match request.artifact_class {
                crate::cleanup_plan::CleanupArtifactClass::Backup => 7,
                crate::cleanup_plan::CleanupArtifactClass::Export => 10,
                crate::cleanup_plan::CleanupArtifactClass::RestoreArtifact => 1,
                crate::cleanup_plan::CleanupArtifactClass::UploadMediaGeneratedImage => 100,
            });
            let plan = crate::cleanup_plan::plan_cleanup_candidates_for_scope(&scope, keep)?;
            Ok(crate::cleanup_plan::preview_cleanup_candidate_plan(plan))
        }

        async fn execute_cleanup_retention(
            &self,
            request: &CandidateCleanupRetentionExecuteRequest,
            storage_path: &str,
        ) -> Result<CandidateCleanupRetentionExecuteResponse, CandidateWriteError> {
            let scope = crate::cleanup_plan::cleanup_artifact_scope(
                &std::path::PathBuf::from(storage_path),
                request.artifact_class,
                request.user_id,
            )
            .map_err(|err| CandidateWriteError::InvalidInput(err.to_string()))?;
            let keep = request.keep.unwrap_or(match request.artifact_class {
                crate::cleanup_plan::CleanupArtifactClass::Backup => 7,
                crate::cleanup_plan::CleanupArtifactClass::Export => 10,
                crate::cleanup_plan::CleanupArtifactClass::RestoreArtifact => 1,
                crate::cleanup_plan::CleanupArtifactClass::UploadMediaGeneratedImage => 100,
            });
            let plan = crate::cleanup_plan::plan_cleanup_candidates_for_scope(&scope, keep)?;
            let report = crate::cleanup_plan::execute_cleanup_candidate_plan(plan)?;
            Ok(cleanup_retention_execute_response_from_report(report))
        }

        async fn drill_cleanup_quarantine_rollback(
            &self,
            request: &CandidateCleanupQuarantineRollbackDrillRequest,
            storage_path: &str,
        ) -> Result<CandidateCleanupQuarantineRollbackDrillResponse, CandidateWriteError> {
            let scope = crate::cleanup_plan::cleanup_artifact_scope(
                &std::path::PathBuf::from(storage_path),
                request.artifact_class,
                request.user_id,
            )
            .map_err(|err| CandidateWriteError::InvalidInput(err.to_string()))?;
            let keep = request.keep.unwrap_or(match request.artifact_class {
                crate::cleanup_plan::CleanupArtifactClass::Backup => 7,
                crate::cleanup_plan::CleanupArtifactClass::Export => 10,
                crate::cleanup_plan::CleanupArtifactClass::RestoreArtifact => 1,
                crate::cleanup_plan::CleanupArtifactClass::UploadMediaGeneratedImage => 100,
            });
            let plan = crate::cleanup_plan::plan_cleanup_candidates_for_scope(&scope, keep)?;
            let quarantine_report = crate::cleanup_plan::quarantine_cleanup_candidate_plan(plan)?;
            let restore_report =
                crate::cleanup_plan::restore_quarantined_cleanup_candidates(&quarantine_report)?;
            Ok(cleanup_quarantine_rollback_drill_response_from_reports(
                quarantine_report,
                restore_report,
            ))
        }
    }

    #[async_trait]
    impl MemoryRebuildLookupPort for StubMemoryRebuildLookupPort {
        async fn ensure_character_owned(
            &self,
            _user_id: Uuid,
            character_id: Uuid,
        ) -> Result<(), MemoryRebuildLookupError> {
            if character_id == Uuid::nil() {
                Err(MemoryRebuildLookupError::CharacterNotFound)
            } else {
                Ok(())
            }
        }

        async fn load_active_memory_rebuild_job(
            &self,
            request: &MemoryRebuildActiveLookupRequest,
        ) -> Result<Option<MemoryRebuildControlPlaneJobContract>, MemoryRebuildLookupError>
        {
            if request.character_id == Uuid::nil() {
                return Ok(None);
            }
            if request.character_id
                == Uuid::parse_str("00000000-0000-0000-0000-000000000444")
                    .expect("uuid should parse")
            {
                return Ok(None);
            }
            Ok(Some(MemoryRebuildControlPlaneJobContract {
                job_id: "00000000-0000-0000-0000-000000000099".to_string(),
                status: "running".to_string(),
                mode: "vectors".to_string(),
                result: serde_json::json!({
                    "stage": "vectorizing",
                    "processed": 3,
                    "total": 10
                }),
                error_message: None,
                created_at: "2026-01-01T00:00:00Z".to_string(),
                updated_at: "2026-01-01T00:00:00Z".to_string(),
            }))
        }

        async fn load_memory_rebuild_job_status(
            &self,
            request: &MemoryRebuildStatusLookupRequest,
        ) -> Result<MemoryRebuildControlPlaneJobContract, MemoryRebuildLookupError> {
            if request.job_id == Uuid::nil() {
                return Err(MemoryRebuildLookupError::NotFound);
            }
            Ok(MemoryRebuildControlPlaneJobContract {
                job_id: request.job_id.to_string(),
                status: "completed".to_string(),
                mode: "table_fill".to_string(),
                result: serde_json::json!({
                    "status": "completed",
                    "processed": 10,
                    "total": 10
                }),
                error_message: None,
                created_at: "2026-01-01T00:00:00Z".to_string(),
                updated_at: "2026-01-01T00:00:00Z".to_string(),
            })
        }

        async fn load_memory_rebuild_estimate(
            &self,
            request: &MemoryRebuildEstimateLookupRequest,
        ) -> Result<MemoryRebuildEstimateContract, MemoryRebuildLookupError> {
            Ok(MemoryRebuildEstimateContract {
                conversation_count: 10,
                message_count: if request.character_id
                    == Uuid::parse_str("00000000-0000-0000-0000-000000000555")
                        .expect("uuid should parse")
                {
                    0
                } else {
                    100
                },
                context_depth: 5,
                update_frequency: 2,
                table_fill_batches: if request.character_id
                    == Uuid::parse_str("00000000-0000-0000-0000-000000000555")
                        .expect("uuid should parse")
                {
                    0
                } else {
                    25
                },
            })
        }

        async fn load_memory_rebuild_cancel_payload(
            &self,
            request: &MemoryRebuildCancelLookupRequest,
        ) -> Result<Map<String, Value>, MemoryRebuildLookupError> {
            if request.job_id == Uuid::nil() {
                return Err(MemoryRebuildLookupError::CancelNotFound);
            }
            if request.character_id
                == Uuid::parse_str("00000000-0000-0000-0000-000000000999")
                    .expect("uuid should parse")
            {
                return Err(MemoryRebuildLookupError::CancelNotFound);
            }
            Ok(Map::from_iter([
                (
                    "character_id".to_string(),
                    Value::String(request.character_id.to_string()),
                ),
                ("mode".to_string(), Value::String("all".to_string())),
                ("start_from".to_string(), Value::from(0_u64)),
            ]))
        }
    }

    #[async_trait]
    impl AsyncJobBackupStatusLookupPort for StubBackupJobStatusLookupPort {
        async fn load_backup_job_status(
            &self,
            request: &AsyncJobBackupStatusLookupRequest,
        ) -> Result<crate::AsyncJobBackupStatusJobContract, AsyncJobBackupStatusLookupError>
        {
            let contracts = crate::async_job_backup_job_status_contracts();
            if request.job_id == Uuid::nil() {
                return Err(AsyncJobBackupStatusLookupError::NotFound);
            }

            let case_name = if request.job_id
                == Uuid::parse_str("00000000-0000-0000-0000-000000000444")
                    .expect("uuid should parse")
            {
                "completed_export_without_archive_marks_download_not_ready"
            } else {
                "failed_import_surfaces_public_error_without_result"
            };

            Ok(contracts
                .cases
                .iter()
                .find(|case| case.name == case_name)
                .expect("fixture case should exist")
                .job
                .clone())
        }
    }

    #[async_trait]
    impl AsyncJobExportHistoryLookupPort for StubExportHistoryLookupPort {
        async fn load_export_history(
            &self,
            request: &ExportHistoryLookupRequest,
        ) -> Result<Vec<ExportHistoryJobContract>, ExportHistoryLookupError> {
            if request.user_id == Uuid::nil() {
                return Ok(vec![]);
            }

            Ok(vec![
                ExportHistoryJobContract {
                    job_id: "00000000-0000-0000-0000-000000000099".to_string(),
                    status: "running".to_string(),
                    filename: Some("00000000-0000-0000-0000-000000000099.tar.gz".to_string()),
                    size_bytes: Some(2048),
                    created_at: "2026-02-09T00:00:00Z".to_string(),
                    updated_at: "2026-02-09T00:00:00Z".to_string(),
                    error_message: None,
                    export_file_exists: false,
                },
                ExportHistoryJobContract {
                    job_id: "00000000-0000-0000-0000-000000000100".to_string(),
                    status: "completed".to_string(),
                    filename: Some("00000000-0000-0000-0000-000000000100.tar.gz".to_string()),
                    size_bytes: Some(4096),
                    created_at: "2026-02-10T00:00:00Z".to_string(),
                    updated_at: "2026-02-10T00:00:00Z".to_string(),
                    error_message: None,
                    export_file_exists: true,
                },
                ExportHistoryJobContract {
                    job_id: "00000000-0000-0000-0000-000000000101".to_string(),
                    status: "failed".to_string(),
                    filename: None,
                    size_bytes: None,
                    created_at: "2026-02-11T00:00:00Z".to_string(),
                    updated_at: "2026-02-11T00:00:00Z".to_string(),
                    error_message: Some(
                        "type object 'Message' has no attribute 'user_id'".to_string(),
                    ),
                    export_file_exists: false,
                },
            ])
        }
    }

    #[async_trait]
    impl BackupListLookupPort for StubBackupListLookupPort {
        async fn load_backup_list(
            &self,
            request: &BackupListLookupRequest,
        ) -> Result<Vec<crate::BackupListFileContract>, BackupListLookupError> {
            if request.user_id == Uuid::nil() {
                return Ok(vec![]);
            }

            Ok(vec![
                crate::BackupListFileContract {
                    filename: "2026-02-08.tar.gz".to_string(),
                    size_bytes: 512,
                },
                crate::BackupListFileContract {
                    filename: "2026-02-09.tar.gz".to_string(),
                    size_bytes: 2_097_152,
                },
            ])
        }
    }

    fn sample_plan() -> ChatStreamWritePlan {
        ChatStreamWritePlan {
            assistant_message_id: Uuid::parse_str("00000000-0000-0000-0000-000000000222")
                .expect("uuid should parse"),
            token_usage: TokenUsageLedgerWrite {
                user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000333")
                    .expect("uuid should parse"),
                conversation_id: Some(
                    Uuid::parse_str("00000000-0000-0000-0000-000000000444")
                        .expect("uuid should parse"),
                ),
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
            memory_writeback: Some(MemoryWritebackCommand {
                user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000333")
                    .expect("uuid should parse"),
                character_id: Uuid::parse_str("00000000-0000-0000-0000-000000000555")
                    .expect("uuid should parse"),
                conversation_id: Uuid::parse_str("00000000-0000-0000-0000-000000000444")
                    .expect("uuid should parse"),
                user_profile_id: Some(
                    Uuid::parse_str("00000000-0000-0000-0000-000000000666")
                        .expect("uuid should parse"),
                ),
                message_ids: vec![
                    Uuid::parse_str("00000000-0000-0000-0000-000000000777")
                        .expect("uuid should parse"),
                    Uuid::parse_str("00000000-0000-0000-0000-000000000888")
                        .expect("uuid should parse"),
                ],
            }),
        }
    }

    #[tokio::test]
    async fn health_payload_matches_python_contract() {
        let payload = health_payload();
        assert_eq!(payload.status, "ok");
    }

    #[tokio::test]
    async fn runtime_state_payload_exposes_shadow_mode_and_python_owner() {
        let payload = runtime_state_payload(RuntimeMode::Shadow);
        assert_eq!(payload.runtime_mode, "shadow");
        assert_eq!(payload.write_owner, "python");
        assert!(!payload.production_write_allowed);
        assert_eq!(
            payload.production_config,
            default_runtime_production_config_summary()
        );
        assert_eq!(
            payload.observability_dimensions,
            runtime_observability_dimensions()
        );
        assert_eq!(
            payload.observability_dimensions.route_owner_mode,
            RUNTIME_ROUTE_OWNER_MODE
        );
        assert_eq!(
            payload.observability_dimensions.job_owner_mode,
            RUNTIME_JOB_OWNER_MODE
        );
        assert_eq!(
            payload.observability_dimensions.scheduler_owner_mode,
            RUNTIME_SCHEDULER_OWNER_MODE
        );
        assert_eq!(
            payload.observability_dimensions.storage_owner_mode,
            RUNTIME_STORAGE_OWNER_MODE
        );
        assert_eq!(
            payload.observability_dimensions.rollback_mode,
            RUNTIME_ROLLBACK_MODE
        );
        assert_eq!(
            payload.observability_dimensions.python_fallback_usage,
            RUNTIME_PYTHON_FALLBACK_USAGE
        );
        assert!(payload.python_fallback_usage_routes.is_empty());
        assert_eq!(payload.candidate_domains, candidate_write_domain_names());
        assert_eq!(payload.ownership_surfaces.len(), 9);
        let backup_shadow = payload
            .ownership_surfaces
            .iter()
            .find(|surface| surface.domain == "backup_public_read_shadow_control_plane")
            .expect("backup_public_read_shadow_control_plane ownership should exist");
        let backup_restore_followup = payload
            .ownership_surfaces
            .iter()
            .find(|surface| surface.domain == "backup_restore_vector_rebuild_followup")
            .expect("backup_restore_vector_rebuild_followup ownership should exist");
        let backup_trigger = payload
            .route_family_readiness
            .iter()
            .find(|route| route.route_family == "/api/v1/data backup trigger")
            .expect("backup trigger readiness should exist");
        let memory_rebuild_runtime = payload
            .ownership_surfaces
            .iter()
            .find(|surface| surface.domain == "memory_rebuild_runtime")
            .expect("memory_rebuild_runtime ownership should exist");
        assert_eq!(payload.ownership_surfaces[0].owner, "python");
        assert_eq!(backup_shadow.owner, "python");
        assert_eq!(backup_restore_followup.owner, "python");
        assert_eq!(backup_trigger.storage_owner, "Python");
        assert_eq!(memory_rebuild_runtime.owner, "python");
    }

    #[tokio::test]
    async fn runtime_state_payload_exposes_candidate_write_mode_and_hybrid_owner() {
        let payload = runtime_state_payload(RuntimeMode::CandidateWrite);
        assert_eq!(payload.runtime_mode, "candidate_write");
        assert_eq!(payload.write_owner, "hybrid");
        assert!(payload.production_write_allowed);
        assert_eq!(
            payload.production_config,
            default_runtime_production_config_summary()
        );
        assert_eq!(
            payload.observability_dimensions,
            runtime_observability_dimensions()
        );
        assert_eq!(
            payload.observability_dimensions.route_owner_mode,
            RUNTIME_ROUTE_OWNER_MODE
        );
        assert_eq!(
            payload.observability_dimensions.job_owner_mode,
            RUNTIME_JOB_OWNER_MODE
        );
        assert_eq!(
            payload.observability_dimensions.scheduler_owner_mode,
            RUNTIME_SCHEDULER_OWNER_MODE
        );
        assert_eq!(
            payload.observability_dimensions.storage_owner_mode,
            RUNTIME_STORAGE_OWNER_MODE
        );
        assert_eq!(
            payload.observability_dimensions.rollback_mode,
            RUNTIME_ROLLBACK_MODE
        );
        assert_eq!(
            payload.observability_dimensions.python_fallback_usage,
            RUNTIME_PYTHON_FALLBACK_USAGE
        );
        assert!(payload.python_fallback_usage_routes.is_empty());
        let backup_restore_followup = payload
            .ownership_surfaces
            .iter()
            .find(|surface| surface.domain == "backup_restore_vector_rebuild_followup")
            .expect("backup_restore_vector_rebuild_followup ownership should exist");
        let export_trigger = payload
            .route_family_readiness
            .iter()
            .find(|route| route.route_family == "/api/v1/data export trigger + download")
            .expect("export trigger/download readiness should exist");
        let memory_rebuild_runtime = payload
            .ownership_surfaces
            .iter()
            .find(|surface| surface.domain == "memory_rebuild_runtime")
            .expect("memory_rebuild_runtime ownership should exist");
        let chat_write = payload
            .ownership_surfaces
            .iter()
            .find(|surface| surface.domain == "chat_message_stream")
            .expect("chat_message_stream ownership should exist");
        assert_eq!(backup_restore_followup.owner, "rust");
        assert_eq!(export_trigger.storage_owner, "Python");
        assert_eq!(memory_rebuild_runtime.owner, "rust");
        assert_eq!(chat_write.owner, "rust");
    }

    #[test]
    fn parity_contracts_payload_reports_runtime_job_queue_boundaries() {
        let payload = parity_contracts_payload();
        let contracts = &payload.runtime_job_queue_contracts.contracts;
        let default_job_queue_names = crate::default_runtime_job_queue_metric_names();

        assert_eq!(
            contracts.len(),
            crate::runtime_job_queue_contracts::RUNTIME_JOB_QUEUE_CONTRACT_DOMAINS.len()
        );
        let restore_trigger = contracts
            .iter()
            .find(|contract| contract.domain == "restore_trigger_to_python_taskiq")
            .expect("restore_trigger_to_python_taskiq queue contract should exist");
        let restore_artifact = contracts
            .iter()
            .find(|contract| contract.domain == "restore_artifact_execute")
            .expect("restore_artifact_execute queue contract should exist");
        let scheduler = contracts
            .iter()
            .find(|contract| contract.domain == "python_scheduler_cron_domains")
            .expect("python_scheduler_cron_domains queue contract should exist");
        let scheduler_lock = contracts
            .iter()
            .find(|contract| contract.domain == "scheduler_lock_scaffold")
            .expect("scheduler_lock_scaffold queue contract should exist");
        let scheduler_handoff = contracts
            .iter()
            .find(|contract| contract.domain == "scheduler_handoff_evidence")
            .expect("scheduler_handoff_evidence queue contract should exist");
        let moments = contracts
            .iter()
            .find(|contract| contract.domain == "moments_publish_ai_reply")
            .expect("moments_publish_ai_reply queue contract should exist");
        let diary = contracts
            .iter()
            .find(|contract| contract.domain == "diary_generation")
            .expect("diary_generation queue contract should exist");
        let maintenance = contracts
            .iter()
            .find(|contract| contract.domain == "maintenance_error_log_cleanup")
            .expect("maintenance_error_log_cleanup queue contract should exist");
        let table_fill = contracts
            .iter()
            .find(|contract| contract.domain == "memory_rebuild_table_fill_all")
            .expect("memory_rebuild_table_fill_all queue contract should exist");
        let table_fill_handoff = contracts
            .iter()
            .find(|contract| contract.domain == "memory_rebuild_table_fill_handoff_evidence")
            .expect("memory_rebuild_table_fill_handoff_evidence queue contract should exist");

        assert_eq!(
            restore_trigger.queue,
            default_job_queue_names.task_queue_name
        );
        assert!(
            restore_trigger
                .consumer_owner
                .contains("PYTHON_RESTORE_WORKER_ENABLED=false")
        );
        assert_eq!(
            restore_trigger.idempotency_key,
            "TaskIQ task payload with user_id + filename for rollback; default Rust restore executor uses job_id + filename"
        );
        assert_eq!(
            restore_trigger.visibility_timeout,
            "TaskIQ/Redis rollback semantics"
        );
        assert_eq!(
            restore_trigger.dead_letter,
            "not proven in Rust runtime for Python rollback lane"
        );
        assert!(
            restore_trigger
                .rollback_target
                .contains("PYTHON_RESTORE_WORKER_ENABLED=true")
        );
        assert!(
            restore_trigger
                .stop_line
                .contains("default exact restore trigger emits rust.restore.execute")
        );
        assert_eq!(
            restore_artifact.queue,
            default_job_queue_names.restore_queue_name
        );
        assert_eq!(restore_artifact.task_name, "rust.restore.execute");
        assert_eq!(
            restore_artifact.producer_owner,
            "rust exact-match restore trigger default path through RUST_RESTORE_EXECUTOR_ENABLED=true"
        );
        assert!(
            restore_artifact
                .consumer_owner
                .contains("rust restore-worker default runtime")
        );
        assert!(
            restore_artifact
                .consumer_owner
                .contains("PYTHON_RESTORE_WORKER_ENABLED=false")
        );
        assert!(
            restore_artifact.status_owner.contains(
                "rust AsyncJob restore closeout plus Rust vector-rebuild follow-up enqueue"
            )
        );
        assert_eq!(restore_artifact.idempotency_key, "job_id + filename");
        assert_eq!(
            restore_artifact.visibility_timeout,
            "Redis BRPOPLPUSH claims into rust-restore-artifact-processing and writes a 300000 ms lease deadline into rust-restore-artifact-processing-deadline; successful execution removes the processing payload and clears the processing-deadline index; failed candidate envelopes are removed from processing, cleared from processing-deadline, and then retried/dead-lettered; malformed or wrong-task processing payloads are removed into rust-restore-artifact-dead-letter with diagnostic metadata and clear the processing-deadline index; expired processing-deadline entries move one processing payload back to rust-restore-artifact per worker-loop iteration before the next blocking claim"
        );
        assert_eq!(
            restore_artifact.dead_letter,
            "rust-restore-artifact-dead-letter receives failed envelopes after 3 attempts; restore storage/artifact handoff and live rollback are still not proven"
        );
        assert!(
            restore_artifact
                .rollback_target
                .contains("PYTHON_RESTORE_WORKER_ENABLED=true")
        );
        assert!(
            restore_artifact
                .stop_line
                .contains("Rust restore-worker owns the default restore artifact execute runtime")
        );
        assert_eq!(scheduler.producer_owner, "python TaskIQ scheduler");
        assert!(
            scheduler
                .idempotency_key
                .contains("no production leader-election key is wired yet")
        );
        assert_eq!(scheduler.visibility_timeout, "TaskIQ/Redis semantics");
        assert_eq!(scheduler.dead_letter, "not proven in Rust scheduler");
        assert_eq!(scheduler.rollback_target, "Python TaskIQ scheduler");
        assert_eq!(
            scheduler_lock.task_name,
            "rust.scheduler_lock.acquire_or_suppress_duplicate"
        );
        assert_eq!(
            scheduler_lock.producer_owner,
            "rust scaffold only; Python TaskIQ scheduler remains production producer"
        );
        assert_eq!(
            scheduler_lock.consumer_owner,
            "n/a scheduler lock scaffold; no cron domain consumes through Rust scheduler yet"
        );
        assert_eq!(
            scheduler_lock.status_owner,
            "n/a scaffold; no production AsyncJob or cron status mutation"
        );
        assert_eq!(
            scheduler_lock.idempotency_key,
            "domain + schedule_key + run_at_epoch_ms lock key validates duplicate-suppression shape"
        );
        assert_eq!(
            scheduler_lock.retry_policy,
            "expired lock reports retryable decision without claiming production scheduler ownership"
        );
        assert_eq!(
            scheduler_lock.visibility_timeout,
            "Rust Redis adapter can materialize SET PX NX lock writes; not wired to production cron"
        );
        assert_eq!(
            scheduler_lock.dead_letter,
            "n/a scaffold; no production scheduler dead-letter lane"
        );
        assert_eq!(
            scheduler_lock.rollback_target,
            "Python TaskIQ scheduler remains current production and rollback path"
        );
        assert_eq!(
            scheduler_lock.in_flight_rollback_policy,
            "fail: scaffold has no production in-flight work; any production adoption must define duplicate-suppression rollback before wiring cron"
        );
        assert_eq!(
            scheduler_lock.dual_completion_window,
            "forbidden by contract only: scaffold adoption must not run alongside Python TaskIQ scheduler for the same schedule_key without a live lease owner proof"
        );
        assert!(scheduler_lock.stop_line.contains("Phase 2 prep only"));
        assert_eq!(
            scheduler_handoff.task_name,
            "rust.scheduler_handoff.evaluate"
        );
        assert_eq!(
            scheduler_handoff.producer_owner,
            "operator/leader decision packet for backup_cron / moments_cron / diary_cron; not production-wired"
        );
        assert_eq!(
            scheduler_handoff.consumer_owner,
            "Rust scheduler owner-flip guard evaluator only; Python TaskIQ scheduler remains current production and rollback producer"
        );
        assert_eq!(
            scheduler_handoff.status_owner,
            "n/a decision evidence packet; no production AsyncJob or cron status mutation"
        );
        assert_eq!(
            scheduler_handoff.idempotency_key,
            "domain + schedule_key + run_at_epoch_ms + rust_scheduler_owner_id evidence tuple"
        );
        assert_eq!(
            scheduler_handoff.retry_policy,
            "n/a evidence packet; rollback policy must be recorded before any scheduler owner flip"
        );
        assert_eq!(
            scheduler_handoff.visibility_timeout,
            "n/a evidence packet; live scheduler uniqueness observation must include lock key, Redis SET PX NX acquisition evidence, duplicate probe current owner evidence, remaining TTL evidence, and owner-checked release evidence"
        );
        assert_eq!(
            scheduler_handoff.dead_letter,
            "n/a evidence packet; no production scheduler dead-letter lane"
        );
        assert_eq!(
            scheduler_handoff.rollback_target,
            "Python TaskIQ scheduler remains current production and rollback path"
        );
        assert_eq!(
            scheduler_handoff.in_flight_rollback_policy,
            "fail: evidence packet has no production in-flight work; any scheduler adoption must record suppress/drain behavior for duplicate schedule_key runs before wiring cron"
        );
        assert_eq!(
            scheduler_handoff.dual_completion_window,
            "forbidden by contract only: backup/moments/diary Rust scheduler adoption must prove no-dual-scheduler for the same schedule_key before owner flip"
        );
        assert!(
            scheduler_handoff
                .stop_line
                .contains("does not transfer scheduler ownership")
        );
        assert_eq!(moments.queue, default_job_queue_names.moments_queue_name);
        assert!(moments.producer_owner.contains("not production-wired"));
        assert!(
            moments
                .consumer_owner
                .contains("rust moments-diary-worker closeout runtime")
        );
        assert!(
            moments
                .consumer_owner
                .contains("Python moment_publish_task")
        );
        assert_eq!(
            moments.status_owner,
            "Rust closeout runtime writes AIMoment closeout through the source-bound moment_publish path and AIMomentInteraction actor_type='ai' closeout through the source-bound moment_ai_reply path; Python remains rollback/current until shutdown and no-dual proof"
        );
        assert_eq!(
            moments.idempotency_key,
            "moment_publish:{request_key}:{user_id}:{character_id}:{trigger_type} or moment_ai_reply:{interaction_id}"
        );
        assert_eq!(
            moments.visibility_timeout,
            "Rust moments-diary-worker closeout runtime claims with a 300000 ms processing lease, requeues expired processing payloads before each claim, clears processing-deadline state on success ack for source-bound closeouts, and clears processing-deadline state on retry/dead-letter disposition"
        );
        assert_eq!(
            moments.retry_policy,
            "gated Rust moments-diary-worker closeout runtime success-acks moment_publish only after Rust generation/write/vector closeout completes and success-acks moment_ai_reply only after Rust reply generation plus deterministic AIMomentInteraction actor_type='ai' insert/idempotency closeout completes; closeout failures still use 3-attempt retry/dead-letter disposition"
        );
        assert_eq!(
            moments.dead_letter,
            format!(
                "{} receives failed moment_publish or moment_ai_reply closeout envelopes after 3 attempts; live Python worker shutdown and production closeout handoff are not proven",
                default_job_queue_names.moments_dead_letter_queue_name
            )
        );
        assert_eq!(
            moments.in_flight_rollback_policy,
            "drain: active Rust moments closeout-runtime envelopes must finish success ack or retry/dead-letter disposition before Python moment_publish_task rollback/current path or moment_ai_reply_task current path handles new jobs"
        );
        assert_eq!(
            moments.dual_completion_window,
            "forbidden: Python moment_publish_task/moment_ai_reply_task and Rust moments-diary-worker closeout runtime must not both close out the same AIMoment/AIMomentInteraction identity; Rust success ack is allowed only after source-bound moment_publish or deterministic moment_ai_reply closeout"
        );
        assert_eq!(
            moments.rollback_target,
            "Python moment_publish_task / moment_ai_reply_task remain production rollback/current closeout path"
        );
        assert!(
            moments
                .stop_line
                .contains("success-ack only after Rust closeout completes")
        );
        assert!(moments.stop_line.contains("moment_ai_reply"));
        assert!(moments.stop_line.contains("not Python worker shutdown"));
        assert!(
            moments
                .stop_line
                .contains("not no-dual-consumer production proof")
        );
        assert_eq!(diary.queue, default_job_queue_names.diary_queue_name);
        assert!(diary.producer_owner.contains("not production-wired"));
        assert!(
            diary
                .consumer_owner
                .contains("rust moments-diary-worker closeout runtime")
        );
        assert!(
            diary
                .consumer_owner
                .contains("Python diary_generation_task")
        );
        assert_eq!(
            diary.status_owner,
            "Rust closeout runtime writes AIDiaryEntry/vector closeout through the source-bound diary_generation path; Python remains rollback/current until worker shutdown and no-dual proof are proven"
        );
        assert_eq!(
            diary.idempotency_key,
            "diary_generation:{target_date}:{user_id}:{character_id}"
        );
        assert_eq!(
            diary.visibility_timeout,
            "Rust moments-diary-worker closeout runtime claims with a 300000 ms processing lease, requeues expired processing payloads before each claim, clears processing-deadline state on success ack for source-bound closeouts, and clears processing-deadline state on retry/dead-letter disposition"
        );
        assert_eq!(
            diary.retry_policy,
            "gated Rust moments-diary-worker closeout runtime success-acks diary_generation only after Rust generation/write/vector closeout completes; failed closeout uses 3-attempt retry/dead-letter disposition and no success ack is allowed before closeout"
        );
        assert_eq!(
            diary.dead_letter,
            format!(
                "{} receives failed diary_generation closeout envelopes after 3 attempts; live Python worker shutdown and production closeout handoff are not proven",
                default_job_queue_names.diary_dead_letter_queue_name
            )
        );
        assert_eq!(
            diary.in_flight_rollback_policy,
            "drain: active Rust diary closeout-runtime envelopes must finish success ack or retry/dead-letter disposition before Python diary_generation_task rollback/current path handles new jobs"
        );
        assert_eq!(
            diary.dual_completion_window,
            "forbidden: Python diary_generation_task and Rust moments-diary-worker closeout runtime must not both close out the same user_id/character_id/target_date diary identity; Rust success ack is allowed only after source-bound diary_generation closeout"
        );
        assert_eq!(
            diary.rollback_target,
            "Python diary_generation_task remains production rollback/current closeout path"
        );
        assert!(
            diary
                .stop_line
                .contains("success-ack only after Rust closeout completes")
        );
        assert!(
            diary
                .stop_line
                .contains("not top-level worker/runtime handoff")
        );
        assert!(diary.stop_line.contains("not Python worker shutdown"));
        assert!(
            diary
                .stop_line
                .contains("not no-dual-consumer production proof")
        );
        assert_eq!(
            maintenance.queue,
            default_job_queue_names.error_log_cleanup_queue_name
        );
        assert_eq!(maintenance.producer_owner, "Rust admin cleanup trigger");
        assert!(
            maintenance
                .consumer_owner
                .contains("Rust maintenance-worker runtime")
        );
        assert_eq!(
            maintenance.idempotency_key,
            "maintenance_error_log_cleanup:{retention_days}:{requested_at_epoch_seconds}"
        );
        assert_eq!(
            maintenance.visibility_timeout,
            "Redis BRPOPLPUSH claims into rust-maintenance-error-log-cleanup-processing and writes a 300000 ms lease deadline into rust-maintenance-error-log-cleanup-processing-deadline; successful execution removes the processing payload and clears the processing-deadline index; failed candidate envelopes are removed from processing, cleared from processing-deadline, and then retried/dead-lettered; malformed or wrong-task processing payloads are removed into rust-maintenance-error-log-cleanup-dead-letter with diagnostic metadata and clear the processing-deadline index; expired processing-deadline entries move one processing payload back to rust-maintenance-error-log-cleanup per worker-loop iteration before the next blocking claim"
        );
        assert_eq!(
            maintenance.retry_policy,
            "Rust maintenance-worker runtime has processing-queue ack plus 3-attempt retry/dead-letter message contract; live old-consumer shutdown/no-dual-consumer production proof still not proven"
        );
        assert_eq!(
            maintenance.dead_letter,
            format!(
                "{} queue receives failed envelopes after 3 attempts; live old-consumer shutdown/no-dual-consumer production proof still not proven",
                default_job_queue_names.error_log_cleanup_dead_letter_queue_name
            )
        );
        assert_eq!(
            maintenance.in_flight_rollback_policy,
            "drain: active Rust cleanup envelopes finish/retry/dead-letter before Python cleanup rollback handles new retention cleanup requests"
        );
        assert_eq!(
            maintenance.dual_completion_window,
            "forbidden: Python cleanup_error_logs_task and Rust maintenance worker must not both delete for the same retention_days/requested_at cleanup envelope"
        );
        assert_eq!(
            maintenance.rollback_target,
            "Python admin cleanup route and Python cleanup_error_logs_task opt-in rollback fallback"
        );
        assert!(maintenance.stop_line.contains("broad admin ownership"));
        assert_eq!(
            restore_trigger.queue,
            default_job_queue_names.task_queue_name
        );
        assert_eq!(
            restore_artifact.queue,
            default_job_queue_names.restore_queue_name
        );
        assert!(
            table_fill
                .consumer_owner
                .contains("rust memory-rebuild-worker table_fill/all runtime")
        );
        assert!(
            table_fill
                .consumer_owner
                .contains("PYTHON_MEMORY_REBUILD_WORKER_ENABLED=false")
        );
        assert_eq!(
            table_fill.idempotency_key,
            "active-job/advisory-lock guard before enqueue; queue payload carries job_id"
        );
        assert_eq!(
            table_fill.visibility_timeout,
            "none; Redis BRPOP removes the item when consumed"
        );
        assert_eq!(
            table_fill.dead_letter,
            "none; AsyncJob failed status is the current failure surface"
        );
        assert!(
            table_fill
                .rollback_target
                .contains("PYTHON_MEMORY_REBUILD_WORKER_ENABLED=true")
        );
        assert!(
            table_fill
                .stop_line
                .contains("Rust memory-rebuild-worker owns table_fill/all default")
        );
        assert!(
            table_fill
                .stop_line
                .contains("not full scheduler/runtime handoff")
        );
        assert_eq!(
            table_fill_handoff.task_name,
            "rust.memory_rebuild.table_fill_handoff.evaluate"
        );
        assert!(
            table_fill_handoff
                .rollback_target
                .contains("PYTHON_MEMORY_REBUILD_WORKER_ENABLED=true")
        );
        assert!(table_fill_handoff.stop_line.contains(
            "source-bound owner-flip evidence for already Rust-owned table_fill/all runtime"
        ));
    }

    #[test]
    fn parity_contracts_payload_reports_public_route_family_boundaries() {
        let payload = parity_contracts_payload();
        let contracts = &payload.public_route_family_migration_contracts.contracts;

        assert_eq!(contracts.len(), 21);
        let auth = contracts
            .iter()
            .find(|contract| contract.route_family == "/api/v1/auth")
            .expect("auth route-family contract should exist");
        let error_reports = contracts
            .iter()
            .find(|contract| contract.route_family == "/api/v1/error-reports")
            .expect("error-reports route-family contract should exist");
        let user_profiles = contracts
            .iter()
            .find(|contract| contract.route_family == "/api/v1/user-profiles")
            .expect("user-profiles route-family contract should exist");
        let character_memory_toggle = contracts
            .iter()
            .find(|contract| contract.route_family == "/api/v1/characters memory-toggle writes")
            .expect("character memory-toggle route-family contract should exist");
        let character_crud = contracts
            .iter()
            .find(|contract| {
                contract.route_family
                    == "/api/v1/characters list/detail + exact DELETE + create/update writes except memory toggles"
            })
            .expect("character CRUD route-family contract should exist");
        let calendar_month_reads = contracts
            .iter()
            .find(|contract| contract.route_family == "/api/v1/calendar month/festival reads")
            .expect("calendar month/festival read route-family contract should exist");
        let stickers = contracts
            .iter()
            .find(|contract| contract.route_family == "/api/v1/stickers")
            .expect("stickers route-family contract should exist");
        let restore_trigger = contracts
            .iter()
            .find(|contract| contract.route_family == "/api/v1/data restore trigger")
            .expect("restore trigger route-family contract should exist");
        let memory = contracts
            .iter()
            .find(|contract| contract.route_family == "/api/v1/memory")
            .expect("memory route-family contract should exist");
        let media = contracts
            .iter()
            .find(|contract| contract.route_family == "/api/v1/media")
            .expect("media route-family contract should exist");

        assert_eq!(
            auth.traffic_owner,
            "Rust-owned route-family (AUTH_API_UPSTREAM defaults to Rust; no mounted Python auth rollback target)"
        );
        assert_eq!(
            auth.rollback_target,
            "No Python auth rollback target; restore reviewed Python auth route target or approved auth service before rollback"
        );
        assert!(!auth.cutover_ready);
        assert_eq!(
            error_reports.traffic_owner,
            "Rust-owned route-family (ERROR_REPORTS_API_UPSTREAM exact exception -> Rust; no mounted Python error-report rollback target)"
        );
        assert_eq!(
            error_reports.rollback_target,
            "No Python error-report rollback target; restore reviewed Python error-report route target or approved error-report service before rollback"
        );
        assert_eq!(error_reports.storage_artifact_owner, "n/a");
        assert!(
            error_reports
                .gateway_surface
                .contains("ERROR_REPORTS_API_UPSTREAM")
        );
        assert!(
            error_reports
                .stop_line
                .contains("not long-tail admin error-log CRUD cutover")
        );
        assert_eq!(
            user_profiles.traffic_owner,
            "Rust-owned route-family (RUST_API_UPSTREAM exact-prefix exception; no mounted Python user-profile rollback target)"
        );
        assert_eq!(
            user_profiles.rollback_target,
            "No Python user-profile rollback target; restore reviewed Python user-profile route target or approved user-profile service before rollback"
        );
        assert_eq!(user_profiles.storage_artifact_owner, "n/a");
        assert!(user_profiles.gateway_surface.contains("RUST_API_UPSTREAM"));
        assert!(user_profiles.stop_line.contains("not broad /api cutover"));
        assert!(
            user_profiles
                .stop_line
                .contains("not non-user-profile Python router retirement")
        );
        assert!(
            character_memory_toggle
                .traffic_owner
                .starts_with("Rust-owned route-family")
        );
        assert_eq!(character_memory_toggle.storage_artifact_owner, "n/a");
        assert!(
            character_memory_toggle
                .gateway_surface
                .contains("RUST_API_UPSTREAM")
        );
        assert!(character_memory_toggle.stop_line.contains(
            "character CRUD is Rust-owned in the paired row with no mounted Python rollback target"
        ));
        assert!(
            character_crud
                .traffic_owner
                .starts_with("Rust-owned route-family")
        );
        assert!(
            character_crud
                .traffic_owner
                .contains("no mounted Python characters rollback target")
        );
        assert!(
            character_crud
                .rollback_target
                .starts_with("No Python characters rollback target")
        );
        assert_eq!(character_crud.storage_artifact_owner, "n/a");
        assert!(character_crud.gateway_surface.contains("RUST_API_UPSTREAM"));
        assert!(character_crud.gateway_surface.contains(
            "character create/update/exact DELETE are Rust-owned among character writes"
        ));
        assert!(character_crud.stop_line.contains(
            "memory-write side-effect ownership beyond character row/default auto-fill config setup"
        ));
        assert!(
            calendar_month_reads
                .traffic_owner
                .starts_with("Rust-owned route-family")
        );
        assert!(calendar_month_reads.python_router.contains("not mounted"));
        assert!(
            calendar_month_reads
                .rollback_target
                .starts_with("No Python calendar rollback target")
        );
        assert_eq!(calendar_month_reads.storage_artifact_owner, "n/a");
        assert!(
            calendar_month_reads
                .gateway_surface
                .contains("RUST_API_UPSTREAM")
        );
        assert!(
            calendar_month_reads
                .gateway_surface
                .contains("no mounted calendar rollback target")
        );
        assert!(
            calendar_month_reads
                .stop_line
                .contains("Python rollback dependency is retired")
        );
        assert!(
            stickers
                .traffic_owner
                .starts_with("Rust-owned route-family")
        );
        assert!(stickers.gateway_surface.contains("RUST_API_UPSTREAM"));
        assert!(
            stickers
                .gateway_surface
                .contains("no mounted sticker rollback target")
        );
        assert!(
            stickers
                .stop_line
                .contains("Python rollback dependency is retired")
        );
        assert_eq!(restore_trigger.storage_artifact_owner, "Python");
        assert!(restore_trigger.stop_line.contains("not restore runtime"));
        assert_eq!(
            memory.traffic_owner,
            "Rust-owned route-family (RUST_API_UPSTREAM exact/regex memory exceptions; no mounted Python memory rollback target; auto_fill_if_due, table_fill/all worker runtime execution, writeback finalize/result shaping, scheduler/worker handoff, and broad /api stay Python-owned/nonclaims)"
        );
        assert!(memory.stop_line.contains("table_fill/all"));
        assert!(media.traffic_owner.starts_with("Rust-owned route-family"));
        assert!(
            media
                .traffic_owner
                .contains("no mounted Python media rollback target")
        );
        assert_eq!(
            media.phase_f_batch,
            "G038 media public upload/list/file-serving/delete route-family Rust-owned; generated-image runtime and broad storage/artifact handoff remain Python-owned"
        );
        assert!(
            media
                .phase_gate
                .contains("G038 media route-family rollback retirement gate")
        );
        assert_eq!(
            media.python_router,
            "backend/app/routers/media.py (compatibility/reference only; not mounted)"
        );
        assert!(
            media
                .rust_public_surface
                .contains("gateway-routed Rust GET/OPTIONS /api/v1/media metadata-list handler")
        );
        assert!(
            media
                .rust_public_surface
                .contains("POST/OPTIONS /api/v1/media/upload multipart upload handler")
        );
        assert!(
            media.rust_public_surface.contains(
                "GET/DELETE/OPTIONS /api/v1/media/{media_id} file-serving/delete handlers"
            )
        );
        assert!(
            media
                .rust_public_surface
                .contains("Python media router is compatibility/reference only and not mounted")
        );
        assert_eq!(media.readiness_mode, "route_family_retired_python_rollback");
        assert_eq!(
            media.route_owner_approval,
            "pending_external_approval_no_broad_owner_movement"
        );
        assert_eq!(
            media.job_semantics_approval,
            "pending_external_approval_no_owner_movement"
        );
        assert_eq!(
            media.storage_migration_approval,
            "pending_external_approval_no_owner_movement"
        );
        assert_eq!(
            media.shadow_review_approval,
            "pending_external_approval_no_owner_movement"
        );
        assert_eq!(
            media.nginx_env_knob,
            "RUST_API_UPSTREAM; DEFAULT_API_UPSTREAM fallback"
        );
        assert_eq!(
            media.gateway_surface,
            "GET/OPTIONS /api/v1/media, POST/OPTIONS /api/v1/media/upload, and GET/DELETE/OPTIONS /api/v1/media/{media_id} UUID routes -> RUST_API_UPSTREAM with non-allowed-method fallback to DEFAULT_API_UPSTREAM; generated-image runtime routes and broad location /api/ remain DEFAULT_API_UPSTREAM; Python app has no mounted media rollback target"
        );
        assert_eq!(
            media.db_owner,
            "Rust public media metadata-list/upload/file-serving/delete handlers own route-scoped user MediaAsset read/create/delete and file-serving lookup; Python generated-image runtime, media auto-tag/Vision side effects, and residual broad storage-backed flows remain outside this slice"
        );
        assert_eq!(
            media.db_write_owner,
            "Rust public upload MediaAsset create and public delete MediaAsset delete; Python generated-image runtime, media auto-tag/Vision side effects, and residual broad storage-backed flows remain outside this slice"
        );
        assert_eq!(
            media.job_owner,
            "Python/generated-image pipeline and media auto-tag/Vision side effects"
        );
        assert_eq!(
            media.job_emitter_owner,
            "Python/generated-image pipeline and media auto-tag/Vision side effects"
        );
        assert_eq!(
            media.storage_artifact_owner,
            "Rust route-scoped user media only; broad storage/artifact ownership handoff remains Python/pending"
        );
        assert_eq!(
            media.storage_owner,
            "Rust route-scoped user media upload/delete file effects; Python generated-image/runtime, backup/export/restore artifacts, cleanup authority, and broad storage handoff remain"
        );
        assert_eq!(
            media.rollback_target,
            "No Python media rollback target; restore reviewed Python media route target or approved media service before rollback"
        );
        assert!(
            media
                .parity_status
                .contains("Rust-owned with no mounted Python media rollback target")
        );
        assert!(!media.cutover_ready);
        assert!(media.stop_line.contains("storage/artifact handoff"));
        let provider = contracts
            .iter()
            .find(|contract| {
                contract.route_family
                    == "/api/v1/providers/credentials + /api/v1/prompts + /api/v1/prompt-schemes + /api/v1/model-presets + /api/v1/settings/models"
            })
            .expect("provider/model/prompt route-family contract should exist");
        assert_eq!(
            provider.traffic_owner,
            "Rust-owned route-family (RUST_API_UPSTREAM exact/regex exceptions; no mounted Python provider/model/prompt/settings rollback target)"
        );
        assert!(
            provider
                .gateway_surface
                .contains("/api/v1/prompts/variables")
        );
        assert!(provider.gateway_surface.contains("DEFAULT_API_UPSTREAM"));
        assert_eq!(
            provider.readiness_mode,
            "route_family_retired_python_rollback"
        );
        assert_eq!(
            provider.rollback_target,
            "No Python provider/model/prompt/settings rollback target; restore reviewed Python route targets or approved service before rollback"
        );
        assert!(
            provider
                .stop_line
                .contains("not admin model-preset/admin task-default widening")
        );
    }

    #[test]
    fn parity_contracts_payload_reports_memory_route_family_boundaries() {
        let payload = parity_contracts_payload();
        let contracts = &payload.memory_route_family_contracts.surfaces;

        assert_eq!(contracts.len(), 1);
        let memory = &contracts[0];
        assert_eq!(memory.route_family, "/api/v1/memory");
        assert!(
            memory
                .phase_f_batch
                .contains("Python memory FastAPI mount retired")
        );
        assert_eq!(
            memory.traffic_owner,
            "Rust-owned route-family (RUST_API_UPSTREAM exact/regex memory exceptions; no mounted Python memory rollback target; auto_fill_if_due, table_fill/all worker runtime execution, writeback finalize/result shaping, scheduler/worker handoff, and broad /api stay Python-owned/nonclaims)"
        );
        assert_eq!(
            memory.db_write_owner,
            "Rust public memory handlers own vector-clear DELETE, table-scheme create/update/delete/duplicate/default materialization, table-fill generate/apply prompt/context loading, parser/application response shaping, token ledger best effort, audit rows, best-effort structured-memory embedding side effects, table-fill scheme create/update/delete/duplicate plus block create/update/delete/reorder for custom schemes, auto-fill config GET/PUT row read/upsert, memory rebuild estimate/active/status lookup and vectors-mode AsyncJob enqueue/cancel through candidate write, health/audit/visibility support reads/upsert plus health rebuild_clear audit emission, memory record list/search/create/update/AI-update/delete with stale structured embeddings cleared to NULL and user/AI audit rows, writeback status polling Redis snapshot reads, and writeback-progress SSE Redis snapshot/PubSub streaming. Python memory code remains compatibility/service code for direct helpers such as clear_character_vectors, auto_fill_if_due orchestration, table_fill/all worker runtime execution/orchestration, and writeback finalize/result shaping; it is not a mounted public memory rollback target."
        );
        assert_eq!(memory.scheduler_owner, "Python");
        assert!(!memory.cutover_ready);
        assert!(
            memory
                .stop_line
                .contains("Memory public route-family Python rollback dependency is retired")
        );
        assert!(
            memory
                .stop_line
                .contains("table_fill/all worker runtime execution")
        );
        assert!(
            memory
                .stop_line
                .contains("writeback finalize/result shaping follow-up")
        );
        assert!(
            payload
                .memory_route_family_contracts
                .non_claims
                .iter()
                .any(|claim| claim == "not table_fill/all memory rebuild runtime migration")
        );
    }

    #[test]
    fn parity_contracts_payload_reports_storage_artifact_handoff_boundaries() {
        let payload = parity_contracts_payload();
        let contracts = &payload.storage_artifact_handoff_contracts.contracts;

        assert_eq!(contracts.len(), 5);
        assert!(contracts.iter().all(|contract| !contract.handoff_ready));
        let export = contracts
            .iter()
            .find(|contract| contract.domain == "export_artifact")
            .expect("export artifact handoff contract should exist");
        let restore = contracts
            .iter()
            .find(|contract| contract.domain == "restore_artifact")
            .expect("restore artifact handoff contract should exist");
        let cleanup = contracts
            .iter()
            .find(|contract| contract.domain == "cleanup_authority")
            .expect("cleanup authority handoff contract should exist");

        assert!(export.narrow_acceptance_closed);
        assert!(
            export
                .required_missing_gates
                .contains(&"external_storage_signoff_verdict".to_string())
        );
        assert!(
            restore
                .python_owned_stop_line
                .contains("uploads extraction")
        );
        assert!(
            cleanup
                .required_missing_gates
                .contains(&"old_cleanup_path_disabled".to_string())
        );
    }

    #[test]
    fn build_optional_redis_client_uses_fallback_when_config_is_empty() {
        let client =
            super::build_optional_redis_client("", Some("redis://redis:6379/0".to_string()))
                .expect("fallback redis url should parse");

        assert!(client.is_some());
    }

    #[test]
    fn build_optional_redis_client_skips_empty_values() {
        let client = super::build_optional_redis_client("", None)
            .expect("empty redis config should not fail");

        assert!(client.is_none());
    }

    async fn assert_health_endpoint(uri: &str) {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .uri(uri)
                    .body(axum::body::Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let bytes = to_bytes(response.into_body(), usize::MAX)
            .await
            .expect("body bytes");
        let json: Value = serde_json::from_slice(&bytes).expect("json body");
        assert_eq!(json, serde_json::json!({ "status": "ok" }));
    }

    #[tokio::test]
    async fn router_serves_health() {
        assert_health_endpoint("/health").await;
    }

    #[tokio::test]
    async fn router_serves_healthz_alias() {
        assert_health_endpoint("/healthz").await;
    }

    async fn assert_runtime_state_endpoint(uri: &str) {
        let state = AppState::test_stub(RuntimeMode::ReadOnlyParity);
        let expected = crate::runtime_state_payload_with_config(
            state.ownership_mode,
            super::runtime_config_summary(&state),
        );
        let app = build_router(state);
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .uri(uri)
                    .body(axum::body::Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let bytes = to_bytes(response.into_body(), usize::MAX)
            .await
            .expect("body bytes");
        let json: Value = serde_json::from_slice(&bytes).expect("json body");
        assert_eq!(
            json["production_config"],
            serde_json::to_value(&expected.production_config)
                .expect("expected production config should serialize")
        );
        assert_eq!(
            json["observability_dimensions"],
            serde_json::to_value(runtime_observability_dimensions())
                .expect("observability dimensions should serialize")
        );
        assert_eq!(
            json["observability_dimensions"]["route_owner_mode"],
            RUNTIME_ROUTE_OWNER_MODE
        );
        assert_eq!(
            json["observability_dimensions"]["job_owner_mode"],
            RUNTIME_JOB_OWNER_MODE
        );
        assert_eq!(
            json["observability_dimensions"]["scheduler_owner_mode"],
            RUNTIME_SCHEDULER_OWNER_MODE
        );
        assert_eq!(
            json["observability_dimensions"]["storage_owner_mode"],
            RUNTIME_STORAGE_OWNER_MODE
        );
        assert_eq!(
            json["observability_dimensions"]["rollback_mode"],
            RUNTIME_ROLLBACK_MODE
        );
        assert_eq!(
            json["observability_dimensions"]["python_fallback_usage"],
            RUNTIME_PYTHON_FALLBACK_USAGE
        );
        assert_eq!(
            json["python_fallback_usage_routes"]
                .as_array()
                .expect("python_fallback_usage_routes array")
                .len(),
            0
        );
        assert_eq!(json["python_fallback_usage_route_count"], 0);
        assert_eq!(json["expected_python_fallback_usage_route_count"], 0);
        assert_eq!(json["unexpected_python_fallback_usage_route_count"], 0);
        assert_eq!(
            json["unexpected_python_fallback_usage_status"],
            "none_declared_by_route_contracts"
        );
        assert_eq!(
            json["unexpected_python_fallback_usage_stop_line"],
            RUNTIME_UNEXPECTED_PYTHON_FALLBACK_USAGE_STOP_LINE
        );
        assert_eq!(
            json["expected_python_fallback_usage_routes"]
                .as_array()
                .expect("expected_python_fallback_usage_routes array")
                .len(),
            0
        );
        assert_eq!(
            json["unexpected_python_fallback_usage_routes"]
                .as_array()
                .expect("unexpected_python_fallback_usage_routes array")
                .len(),
            0
        );
        let route_family_readiness = json["route_family_readiness"]
            .as_array()
            .expect("route_family_readiness array");
        let backup_trigger = route_family_readiness
            .iter()
            .find(|item| item["route_family"] == "/api/v1/data backup trigger")
            .expect("backup trigger readiness should exist");
        let media = route_family_readiness
            .iter()
            .find(|item| item["route_family"] == "/api/v1/media")
            .expect("media readiness should exist");
        assert_eq!(
            backup_trigger["rollback_target"],
            "No mounted Python POST /api/v1/data/backup rollback target; restore reviewed Python route mount or approved backup ingress service before rollback; backup_user_task and backup_cron_task remain residual runtime services"
        );
        assert_eq!(media["readiness"], "candidate_write");
        assert!(
            media["storage_owner"]
                .as_str()
                .expect("media storage owner")
                .contains("Rust route-scoped user media upload/delete file effects")
        );
        assert_eq!(
            media["traffic_owner"],
            "Rust-owned route-family (gateway exact/UUID media list/upload/file-serving/delete exceptions -> Rust; no mounted Python media rollback target)"
        );
        assert_eq!(
            media["rollback_target"],
            "No Python media rollback target; restore reviewed Python media route target or approved media service before rollback"
        );
        assert_eq!(
            json,
            serde_json::to_value(expected).expect("expected state payload should serialize")
        );
        assert_eq!(backup_trigger["storage_owner"], "Python");
    }

    #[tokio::test]
    async fn runtime_state_endpoint_uses_live_app_state_config_summary() {
        let mut state = AppState::test_stub(RuntimeMode::CandidateWrite);
        state.storage_path = "/var/lib/blackbox/storage".to_string();
        state.cors_origins = vec![
            "https://app.example.test".to_string(),
            "https://admin.example.test".to_string(),
        ];
        state.max_upload_size_mb = 75;
        state.storage_cleanup_owner_enabled = true;
        state.rust_restore_executor_enabled = true;
        state.provider_validation_public_https_only = false;
        state.openai_compat_litellm_enabled = true;
        state.auth_settings = Some(blackbox_auth::AuthTokenSettings::hs256(
            "test-secret",
            15,
            7,
        ));
        state.encryption_key_b64 = Some("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=".to_string());
        state.db_pool = Some(
            sqlx::postgres::PgPoolOptions::new()
                .max_connections(1)
                .connect_lazy("postgres://blackbox:blackbox@localhost:5432/blackbox")
                .expect("db pool should build lazily"),
        );
        state.redis_client = Some(
            redis::Client::open("redis://localhost:6379/0").expect("redis client should build"),
        );
        let expected = crate::runtime_state_payload_with_config(
            state.ownership_mode,
            super::runtime_config_summary(&state),
        );

        let app = build_router(state);
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .uri("/runtime/state")
                    .body(axum::body::Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let bytes = to_bytes(response.into_body(), usize::MAX)
            .await
            .expect("body bytes");
        let json: Value = serde_json::from_slice(&bytes).expect("json body");
        assert_eq!(json["production_config"]["database_configured"], true);
        assert_eq!(json["production_config"]["redis_configured"], true);
        assert_eq!(json["production_config"]["auth_secret_configured"], true);
        assert_eq!(json["production_config"]["encryption_key_configured"], true);
        assert_eq!(
            json["production_config"]["auth_config"]["jwt_algorithm"],
            "HS256"
        );
        assert_eq!(
            json["production_config"]["auth_config"]["access_ttl_minutes"],
            15
        );
        assert_eq!(
            json["production_config"]["auth_config"]["refresh_ttl_days"],
            7
        );
        assert_eq!(
            json["production_config"]["auth_config"]["bcrypt_cost"],
            crate::config::DEFAULT_BCRYPT_COST
        );
        assert!(json["production_config"].get("auth_secret").is_none());
        assert!(json["production_config"].get("encryption_key").is_none());
        assert_eq!(json["runtime_mode"], "candidate_write");
        assert_eq!(json["write_owner"], "hybrid");
        assert_eq!(json["production_write_allowed"], true);
        assert_eq!(
            json["candidate_domains"],
            serde_json::json!(candidate_write_domain_names())
        );
        assert_eq!(
            json["ownership_surfaces"]
                .as_array()
                .expect("ownership_surfaces array")
                .len(),
            9
        );
        assert_eq!(
            json["route_family_readiness"]
                .as_array()
                .expect("route_family_readiness array")
                .len(),
            21
        );
        assert_eq!(json["python_fallback_usage_route_count"], 0);
        assert_eq!(
            json["observability_dimensions"],
            serde_json::to_value(runtime_observability_dimensions())
                .expect("observability dimensions should serialize")
        );
        assert_eq!(
            json,
            serde_json::to_value(expected).expect("expected state payload should serialize")
        );
    }

    #[tokio::test]
    async fn router_serves_internal_runtime_state() {
        assert_runtime_state_endpoint("/_internal/runtime-state").await;
    }

    #[tokio::test]
    async fn router_serves_public_runtime_state() {
        assert_runtime_state_endpoint("/runtime/state").await;
    }

    #[tokio::test]
    async fn router_serves_public_runtime_metrics() {
        let state = AppState::test_stub(RuntimeMode::ReadOnlyParity);
        let expected = crate::runtime_metrics_payload_with_runtime_gates(
            state.ownership_mode,
            super::runtime_job_queue_metrics_for_state(&state).await,
            super::runtime_scheduler_metrics_for_state(&state).await,
            crate::python_runtime_gates_from_env(),
        );
        let app = build_router(state);
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .uri("/runtime/metrics")
                    .body(axum::body::Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let bytes = to_bytes(response.into_body(), usize::MAX)
            .await
            .expect("body bytes");
        let json: Value = serde_json::from_slice(&bytes).expect("json body");
        assert_eq!(
            json["observability_dimensions"],
            serde_json::to_value(runtime_observability_dimensions())
                .expect("observability dimensions should serialize")
        );
        assert_eq!(
            json["job_queue_metrics"]["stop_line"],
            RUNTIME_JOB_QUEUE_METRICS_STOP_LINE
        );
        assert_eq!(
            json["scheduler_metrics"]["stop_line"],
            RUNTIME_SCHEDULER_METRICS_STOP_LINE
        );
        assert_eq!(
            json["observability_dimensions"]["route_owner_mode"],
            RUNTIME_ROUTE_OWNER_MODE
        );
        assert_eq!(
            json["observability_dimensions"]["job_owner_mode"],
            RUNTIME_JOB_OWNER_MODE
        );
        assert_eq!(
            json["observability_dimensions"]["scheduler_owner_mode"],
            RUNTIME_SCHEDULER_OWNER_MODE
        );
        assert_eq!(
            json["observability_dimensions"]["storage_owner_mode"],
            RUNTIME_STORAGE_OWNER_MODE
        );
        assert_eq!(
            json["observability_dimensions"]["rollback_mode"],
            RUNTIME_ROLLBACK_MODE
        );
        assert_eq!(
            json["observability_dimensions"]["python_fallback_usage"],
            RUNTIME_PYTHON_FALLBACK_USAGE
        );
        assert_eq!(json["expected_python_fallback_usage_route_count"], 0);
        assert_eq!(json["unexpected_python_fallback_usage_route_count"], 0);
        assert_eq!(
            json["unexpected_python_fallback_usage_status"],
            "none_declared_by_route_contracts"
        );
        assert_eq!(
            json["unexpected_python_fallback_usage_stop_line"],
            RUNTIME_UNEXPECTED_PYTHON_FALLBACK_USAGE_STOP_LINE
        );
        assert_eq!(
            json,
            serde_json::to_value(expected).expect("expected metrics payload should serialize")
        );
    }

    #[tokio::test]
    async fn runtime_metrics_endpoint_uses_api_shell_runtime_queue_config() {
        let api_config = ApiShellConfig::from_config_parts(ApiShellConfigParts {
            runtime_mode: Some("candidate_write"),
            internal_service_token: Some(super::TEST_INTERNAL_SERVICE_TOKEN),
            database_url: Some("postgresql+asyncpg://user:pass@postgres:5432/app"),
            redis_url: Some("redis://redis:6379/4"),
            storage_path: Some("/app/backend/storage"),
            secret_key: Some("secret"),
            encryption_key: Some("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="),
            task_queue_name: Some("taskiq-custom"),
            memory_writeback_queue_name: Some("writeback-custom"),
            memory_rebuild_queue_name: Some("rebuild-custom"),
            export_queue_name: Some("export-custom"),
            backup_queue_name: Some("backup-custom"),
            restore_queue_name: Some("restore-custom"),
            moments_queue_name: Some("moments-custom"),
            moments_dead_letter_queue_name: Some("moments-dl-custom"),
            diary_queue_name: Some("diary-custom"),
            diary_dead_letter_queue_name: Some("diary-dl-custom"),
            error_log_cleanup_queue_name: Some("cleanup-custom"),
            error_log_cleanup_dead_letter_queue_name: Some("cleanup-dl-custom"),
            ..ApiShellConfigParts::default()
        })
        .expect("api shell config should load");
        let candidate_config = CandidateWriteConfig::from_api_shell_config_with_role(
            &api_config,
            Some("maintenance-worker".to_string()),
        )
        .expect("candidate write config should load");
        let app_state = build_app_state_from_config(&candidate_config)
            .expect("app state should build from api shell config");
        assert_eq!(app_state.storage_path, "/app/backend/storage");
        assert_eq!(
            app_state.cors_origins,
            vec!["http://localhost:3000".to_string()]
        );
        assert_eq!(app_state.max_upload_size_mb, 50);
        assert!(!app_state.storage_cleanup_owner_enabled);
        assert!(app_state.rust_restore_executor_enabled);
        assert!(app_state.provider_validation_public_https_only);
        assert!(!app_state.openai_compat_litellm_enabled);
        assert_eq!(app_state.task_queue_name, "taskiq-custom");
        assert_eq!(app_state.memory_writeback_queue_name, "writeback-custom");
        assert_eq!(app_state.memory_rebuild_queue_name, "rebuild-custom");
        assert_eq!(app_state.export_queue_name, "export-custom");
        assert_eq!(app_state.backup_queue_name, "backup-custom");
        assert_eq!(app_state.restore_queue_name, "restore-custom");
        assert_eq!(app_state.moments_queue_name, "moments-custom");
        assert_eq!(
            app_state.moments_dead_letter_queue_name,
            "moments-dl-custom"
        );
        assert_eq!(app_state.diary_queue_name, "diary-custom");
        assert_eq!(app_state.diary_dead_letter_queue_name, "diary-dl-custom");
        assert_eq!(app_state.error_log_cleanup_queue_name, "cleanup-custom");
        assert_eq!(
            app_state.error_log_cleanup_dead_letter_queue_name,
            "cleanup-dl-custom"
        );
        assert_eq!(app_state.bcrypt_cost, crate::config::DEFAULT_BCRYPT_COST);
        assert!(app_state.db_pool.is_some());
        assert!(app_state.redis_client.is_some());
        assert!(app_state.auth_settings.is_some());
        assert_eq!(
            app_state.encryption_key_b64.as_deref(),
            Some("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=")
        );
        let expected = crate::runtime_metrics_payload_with_runtime_gates(
            app_state.ownership_mode,
            super::runtime_job_queue_metrics_for_state(&app_state).await,
            super::runtime_scheduler_metrics_for_state(&app_state).await,
            crate::python_runtime_gates_from_env(),
        );
        let app = build_router(app_state);
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .uri("/runtime/metrics")
                    .body(axum::body::Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let bytes = to_bytes(response.into_body(), usize::MAX)
            .await
            .expect("body bytes");
        let json: Value = serde_json::from_slice(&bytes).expect("json body");
        let queues = json["job_queue_metrics"]["queues"]
            .as_array()
            .expect("job queues array");
        let writeback_queue = queues
            .iter()
            .find(|queue| queue["domain"] == "memory_writeback_execute")
            .expect("memory_writeback_execute queue should exist");
        assert_eq!(writeback_queue["queue_name"], "writeback-custom");
        let restore_trigger_queue = queues
            .iter()
            .find(|queue| queue["domain"] == "restore_trigger_to_python_taskiq")
            .expect("restore_trigger_to_python_taskiq queue should exist");
        assert_eq!(restore_trigger_queue["queue_name"], "taskiq-custom");
        let cleanup_queue = queues
            .iter()
            .find(|queue| queue["domain"] == "maintenance_error_log_cleanup")
            .expect("maintenance_error_log_cleanup queue should exist");
        assert_eq!(cleanup_queue["queue_name"], "cleanup-custom");
        assert_eq!(
            cleanup_queue["processing_queue_name"],
            "cleanup-custom-processing"
        );
        assert_eq!(
            cleanup_queue["processing_deadline_set_name"],
            "cleanup-custom-processing-deadline"
        );
        assert_eq!(cleanup_queue["dead_letter_queue_name"], "cleanup-dl-custom");
        assert_eq!(
            cleanup_queue["retry_policy"],
            "processing queue ack plus 3-attempt retry then maintenance cleanup dead-letter queue"
        );
        let export_queue = queues
            .iter()
            .find(|queue| queue["domain"] == "export_artifact_execute")
            .expect("export_artifact_execute queue should exist");
        assert_eq!(export_queue["queue_name"], "export-custom");
        assert_eq!(
            export_queue["processing_queue_name"],
            "export-custom-processing"
        );
        assert_eq!(
            export_queue["processing_deadline_set_name"],
            "export-custom-processing-deadline"
        );
        assert_eq!(
            export_queue["dead_letter_queue_name"],
            "export-custom-dead-letter"
        );
        let backup_queue = queues
            .iter()
            .find(|queue| queue["domain"] == "backup_artifact_execute")
            .expect("backup_artifact_execute queue should exist");
        assert_eq!(
            backup_queue["processing_queue_name"],
            "backup-custom-processing"
        );
        assert_eq!(
            backup_queue["processing_deadline_set_name"],
            "backup-custom-processing-deadline"
        );
        let restore_queue = queues
            .iter()
            .find(|queue| queue["domain"] == "restore_artifact_execute")
            .expect("restore_artifact_execute queue should exist");
        assert_eq!(
            restore_queue["processing_queue_name"],
            "restore-custom-processing"
        );
        assert_eq!(
            restore_queue["processing_deadline_set_name"],
            "restore-custom-processing-deadline"
        );
        assert_eq!(
            restore_queue["retry_policy"],
            "processing queue ack plus 3-attempt retry then restore dead-letter queue; flag-gated candidate path"
        );
        let moments_queue = queues
            .iter()
            .find(|queue| queue["domain"] == "moments_publish_ai_reply")
            .expect("moments_publish_ai_reply queue should exist");
        assert_eq!(moments_queue["queue_name"], "moments-custom");
        assert_eq!(
            moments_queue["processing_queue_name"],
            "moments-custom-processing"
        );
        assert_eq!(
            moments_queue["processing_deadline_set_name"],
            "moments-custom-processing-deadline"
        );
        assert_eq!(moments_queue["dead_letter_queue_name"], "moments-dl-custom");
        assert_eq!(
            moments_queue["retry_policy"],
            "processing queue claim visibility plus 3-attempt retry then moments worker dead-letter queue; claim-cycle observation only"
        );
        let diary_queue = queues
            .iter()
            .find(|queue| queue["domain"] == "diary_generation")
            .expect("diary_generation queue should exist");
        assert_eq!(diary_queue["queue_name"], "diary-custom");
        assert_eq!(
            diary_queue["processing_queue_name"],
            "diary-custom-processing"
        );
        assert_eq!(
            diary_queue["processing_deadline_set_name"],
            "diary-custom-processing-deadline"
        );
        assert_eq!(diary_queue["dead_letter_queue_name"], "diary-dl-custom");
        assert_eq!(
            diary_queue["retry_policy"],
            "processing queue claim visibility plus 3-attempt retry then diary worker dead-letter queue; claim-cycle observation only"
        );
        assert_eq!(
            json["observability_dimensions"]["route_owner_mode"],
            RUNTIME_ROUTE_OWNER_MODE
        );
        assert_eq!(
            json["observability_dimensions"]["job_owner_mode"],
            RUNTIME_JOB_OWNER_MODE
        );
        assert_eq!(
            json["observability_dimensions"]["scheduler_owner_mode"],
            RUNTIME_SCHEDULER_OWNER_MODE
        );
        assert_eq!(
            json["observability_dimensions"]["storage_owner_mode"],
            RUNTIME_STORAGE_OWNER_MODE
        );
        assert_eq!(
            json["observability_dimensions"]["rollback_mode"],
            RUNTIME_ROLLBACK_MODE
        );
        assert_eq!(
            json["observability_dimensions"]["python_fallback_usage"],
            RUNTIME_PYTHON_FALLBACK_USAGE
        );
        assert_eq!(json["expected_python_fallback_usage_route_count"], 0);
        assert_eq!(json["unexpected_python_fallback_usage_route_count"], 0);
        assert_eq!(
            json["unexpected_python_fallback_usage_status"],
            "none_declared_by_route_contracts"
        );
        assert_eq!(
            json["unexpected_python_fallback_usage_stop_line"],
            RUNTIME_UNEXPECTED_PYTHON_FALLBACK_USAGE_STOP_LINE
        );
        assert_eq!(json["route_family_counts"]["disabled"], 1);
        assert_eq!(json["route_family_counts"]["shadow"], 1);
        assert_eq!(json["route_family_counts"]["candidate_write"], 19);
        assert_eq!(json["route_family_counts"]["rust_owner"], 0);
        assert_eq!(json["ownership_surface_counts"]["python"], 0);
        assert_eq!(json["ownership_surface_counts"]["rust"], 9);
        assert_eq!(json["ownership_surface_counts"]["hybrid"], 0);
        assert_eq!(
            json,
            serde_json::to_value(expected).expect("expected metrics payload should serialize")
        );
    }

    async fn assert_public_backup_read_route_is_registered(path: &str) {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .uri(path)
                    .body(axum::body::Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::INTERNAL_SERVER_ERROR);
        let bytes = to_bytes(response.into_body(), usize::MAX)
            .await
            .expect("body bytes");
        let json: Value = serde_json::from_slice(&bytes).expect("json body");
        assert_eq!(
            json,
            serde_json::json!({ "detail": "database pool not configured" })
        );
    }

    async fn assert_public_export_trigger_route_is_registered() {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/api/v1/data/export")
                    .header("authorization", "Bearer test-token")
                    .body(Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::INTERNAL_SERVER_ERROR);
        let bytes = to_bytes(response.into_body(), usize::MAX)
            .await
            .expect("body bytes");
        let json: Value = serde_json::from_slice(&bytes).expect("json body");
        assert_eq!(
            json,
            serde_json::json!({ "detail": "database pool not configured" })
        );
    }

    async fn assert_public_backup_trigger_route_is_registered() {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/api/v1/data/backup")
                    .header("authorization", "Bearer test-token")
                    .header("content-type", "application/json")
                    .body(Body::from(r#"{\"target_date\":\"2026-04-15\"}"#))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::INTERNAL_SERVER_ERROR);
        let bytes = to_bytes(response.into_body(), usize::MAX)
            .await
            .expect("body bytes");
        let json: Value = serde_json::from_slice(&bytes).expect("json body");
        assert_eq!(
            json,
            serde_json::json!({ "detail": "database pool not configured" })
        );
    }

    async fn assert_public_restore_trigger_route_is_registered() {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/api/v1/data/restore")
                    .header("authorization", "Bearer test-token")
                    .header("content-type", "application/json")
                    .body(Body::from(r#"{\"filename\":\"2026-02-09.tar.gz\"}"#))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::INTERNAL_SERVER_ERROR);
        let bytes = to_bytes(response.into_body(), usize::MAX)
            .await
            .expect("body bytes");
        let json: Value = serde_json::from_slice(&bytes).expect("json body");
        assert_eq!(
            json,
            serde_json::json!({ "detail": "database pool not configured" })
        );
    }

    async fn assert_public_import_trigger_route_is_registered() {
        let storage_root =
            std::env::temp_dir().join(format!("blackbox-router-import-{}", Uuid::new_v4()));
        let mut state = AppState::test_stub(RuntimeMode::CandidateWrite);
        state.storage_path = storage_root.to_str().expect("utf8 path").to_string();
        let app = build_router(state);
        let boundary = "blackbox-router-import-boundary";
        let body = format!(
            "--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"incoming.tar.gz\"\r\nContent-Type: application/gzip\r\n\r\narchive bytes\r\n--{boundary}--\r\n"
        );
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/api/v1/data/import")
                    .header("authorization", "Bearer test-token")
                    .header(
                        "content-type",
                        format!("multipart/form-data; boundary={boundary}"),
                    )
                    .body(Body::from(body))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::INTERNAL_SERVER_ERROR);
        let bytes = to_bytes(response.into_body(), usize::MAX)
            .await
            .expect("body bytes");
        let json: Value = serde_json::from_slice(&bytes).expect("json body");
        assert_eq!(
            json,
            serde_json::json!({ "detail": "database pool not configured" })
        );
        let _ = fs::remove_dir_all(storage_root);
    }

    async fn assert_public_export_download_route_is_registered() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .uri("/api/v1/data/export/00000000-0000-0000-0000-000000000099/download")
                    .header("authorization", "Bearer test-token")
                    .body(Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::INTERNAL_SERVER_ERROR);
        let bytes = to_bytes(response.into_body(), usize::MAX)
            .await
            .expect("body bytes");
        let json: Value = serde_json::from_slice(&bytes).expect("json body");
        assert_eq!(
            json,
            serde_json::json!({ "detail": "database pool not configured" })
        );
    }

    async fn assert_public_sidecar_route_requires_db(method: Method, path: &str, body: Body) {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(method)
                    .uri(path)
                    .header("content-type", "application/json")
                    .body(body)
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::INTERNAL_SERVER_ERROR);
        let bytes = to_bytes(response.into_body(), usize::MAX)
            .await
            .expect("body bytes");
        let json: Value = serde_json::from_slice(&bytes).expect("json body");
        assert_eq!(
            json,
            serde_json::json!({ "detail": "database pool not configured" })
        );
    }

    async fn assert_public_media_upload_route_reaches_db_after_rust_prepare() {
        let boundary = "media-boundary";
        let mut png_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR".to_vec();
        png_bytes.extend_from_slice(&1_u32.to_be_bytes());
        png_bytes.extend_from_slice(&2_u32.to_be_bytes());
        png_bytes.extend_from_slice(&[8, 2, 0, 0, 0, 0, 0, 0, 0]);
        let mut body = format!(
            "--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"photo.png\"\r\nContent-Type: image/png\r\n\r\n"
        )
        .into_bytes();
        body.extend_from_slice(&png_bytes);
        body.extend_from_slice(format!("\r\n--{boundary}--\r\n").as_bytes());

        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/api/v1/media/upload")
                    .header(
                        "content-type",
                        format!("multipart/form-data; boundary={boundary}"),
                    )
                    .body(Body::from(body))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::INTERNAL_SERVER_ERROR);
        let bytes = to_bytes(response.into_body(), usize::MAX)
            .await
            .expect("body bytes");
        let json: Value = serde_json::from_slice(&bytes).expect("json body");
        assert_eq!(
            json,
            serde_json::json!({ "detail": "database pool not configured" })
        );
    }

    #[tokio::test]
    async fn router_registers_public_export_trigger_route() {
        assert_public_export_trigger_route_is_registered().await;
    }

    #[tokio::test]
    async fn router_registers_public_backup_trigger_route() {
        assert_public_backup_trigger_route_is_registered().await;
    }

    #[tokio::test]
    async fn router_registers_public_restore_trigger_route() {
        assert_public_restore_trigger_route_is_registered().await;
    }

    #[tokio::test]
    async fn router_registers_public_import_trigger_route() {
        assert_public_import_trigger_route_is_registered().await;
    }

    #[tokio::test]
    async fn router_registers_public_export_download_route() {
        assert_public_export_download_route_is_registered().await;
    }

    #[tokio::test]
    async fn router_registers_public_backup_list_route() {
        assert_public_backup_read_route_is_registered("/api/v1/data/backups").await;
    }

    #[tokio::test]
    async fn router_registers_public_export_history_route() {
        assert_public_backup_read_route_is_registered("/api/v1/data/exports").await;
    }

    #[tokio::test]
    async fn router_registers_public_backup_job_status_route() {
        assert_public_backup_read_route_is_registered(
            "/api/v1/data/jobs/00000000-0000-0000-0000-000000000099",
        )
        .await;
    }

    #[tokio::test]
    async fn router_registers_public_provider_credential_sidecar_routes() {
        let credential_id = "00000000-0000-0000-0000-000000000501";
        assert_public_sidecar_route_requires_db(
            Method::GET,
            "/api/v1/providers/credentials",
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::POST,
            "/api/v1/providers/credentials",
            Body::from(r#"{"provider":"openai","api_key":"sk-test-123456"}"#),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::GET,
            &format!("/api/v1/providers/credentials/{credential_id}"),
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::DELETE,
            &format!("/api/v1/providers/credentials/{credential_id}"),
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::POST,
            &format!("/api/v1/providers/credentials/{credential_id}/validate"),
            Body::empty(),
        )
        .await;
    }

    #[tokio::test]
    async fn router_registers_public_prompt_sidecar_routes() {
        let template_id = "00000000-0000-0000-0000-000000000601";
        let block_id = "00000000-0000-0000-0000-000000000602";
        assert_public_sidecar_route_requires_db(
            Method::GET,
            "/api/v1/prompts/variables",
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::GET,
            "/api/v1/prompts/templates?scope=chat",
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::GET,
            &format!("/api/v1/prompts/templates/{template_id}"),
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::GET,
            &format!("/api/v1/prompts/templates/{template_id}/blocks"),
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::GET,
            &format!("/api/v1/prompts/templates/{template_id}/bound-characters"),
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::POST,
            "/api/v1/prompts/templates",
            Body::from(r#"{"name":"My Template","scope":"chat"}"#),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::PATCH,
            &format!("/api/v1/prompts/templates/{template_id}"),
            Body::from(r#"{"name":"Renamed"}"#),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::DELETE,
            &format!("/api/v1/prompts/templates/{template_id}"),
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::POST,
            &format!("/api/v1/prompts/templates/{template_id}/duplicate"),
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::POST,
            &format!("/api/v1/prompts/templates/{template_id}/blocks"),
            Body::from(r#"{"title":"Persona","content":"You are helpful.","role":"system"}"#),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::PATCH,
            &format!("/api/v1/prompts/blocks/{block_id}"),
            Body::from(r#"{"title":"Renamed"}"#),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::DELETE,
            &format!("/api/v1/prompts/blocks/{block_id}"),
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::POST,
            &format!("/api/v1/prompts/templates/{template_id}/blocks/reorder"),
            Body::from(format!(r#"{{"block_ids":["{block_id}"]}}"#)),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::POST,
            "/api/v1/prompts/render-preview",
            Body::from(
                r#"{"template_id":"00000000-0000-0000-0000-000000000601","variables":{"user.username":"alice"}}"#,
            ),
        )
        .await;
    }

    #[tokio::test]
    async fn router_registers_public_prompt_scheme_read_sidecar_routes() {
        let scheme_id = "00000000-0000-0000-0000-000000000701";
        assert_public_sidecar_route_requires_db(
            Method::GET,
            "/api/v1/prompt-schemes?scope=chat",
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::GET,
            &format!("/api/v1/prompt-schemes/{scheme_id}"),
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::GET,
            &format!("/api/v1/prompt-schemes/{scheme_id}/bound-characters"),
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::POST,
            "/api/v1/prompt-schemes",
            Body::from(r#"{"name":"Chat Scheme","scope":"chat"}"#),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::PATCH,
            &format!("/api/v1/prompt-schemes/{scheme_id}"),
            Body::from(r#"{"name":"Renamed Scheme"}"#),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::DELETE,
            &format!("/api/v1/prompt-schemes/{scheme_id}"),
            Body::empty(),
        )
        .await;
    }

    #[tokio::test]
    async fn router_registers_public_model_and_settings_sidecar_routes() {
        let preset_id = "00000000-0000-0000-0000-000000000801";
        assert_public_sidecar_route_requires_db(
            Method::GET,
            "/api/v1/model-presets?preset_type=image",
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::GET,
            &format!("/api/v1/model-presets/{preset_id}"),
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::POST,
            "/api/v1/model-presets",
            Body::from(
                r#"{"name":"User Chat","provider":"openai","api_key":"sk-test","model_name":"gpt-4o-mini","preset_type":"text"}"#,
            ),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::PATCH,
            &format!("/api/v1/model-presets/{preset_id}"),
            Body::from(r#"{"name":"Updated User Chat"}"#),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::DELETE,
            &format!("/api/v1/model-presets/{preset_id}"),
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::POST,
            &format!("/api/v1/model-presets/{preset_id}/validate"),
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::GET,
            "/api/v1/settings/models",
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::GET,
            "/api/v1/settings/models/embedding",
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::PATCH,
            "/api/v1/settings/models/embedding",
            Body::from(r#"{"assignment_mode":"follow_admin","model_preset_id":null}"#),
        )
        .await;
    }

    #[tokio::test]
    async fn router_registers_public_memory_sidecar_routes() {
        let character_id = "00000000-0000-0000-0000-000000000901";
        let vector_id = "00000000-0000-0000-0000-000000000902";
        let scheme_id = "00000000-0000-0000-0000-000000000903";
        assert_public_sidecar_route_requires_db(
            Method::GET,
            &format!("/api/v1/memory/vectors/{character_id}?limit=20&offset=0"),
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::GET,
            &format!(
                "/api/v1/memory/vectors/{character_id}/page?limit=20&offset=0&source_type=chat&q=hello&order=desc"
            ),
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::GET,
            &format!("/api/v1/memory/vectors/{character_id}/{vector_id}"),
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::GET,
            "/api/v1/memory/table-schemes",
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::POST,
            "/api/v1/memory/table-schemes",
            Body::from(r#"{"name":"Custom","tables":{}}"#),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::PATCH,
            &format!("/api/v1/memory/table-schemes/{scheme_id}"),
            Body::from(r#"{"name":"Updated"}"#),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::DELETE,
            &format!("/api/v1/memory/table-schemes/{scheme_id}"),
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::POST,
            &format!("/api/v1/memory/table-schemes/{scheme_id}/duplicate"),
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::GET,
            "/api/v1/memory/table-fill/schemes",
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::GET,
            &format!("/api/v1/memory/table-fill/auto-config/{character_id}"),
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::PUT,
            &format!("/api/v1/memory/table-fill/auto-config/{character_id}"),
            Body::from(r#"{"enabled":true,"context_depth":3,"update_frequency":1}"#),
        )
        .await;
    }

    #[tokio::test]
    async fn router_registers_public_media_read_sidecar_routes() {
        let media_id = "00000000-0000-0000-0000-000000000a01";
        assert_public_sidecar_route_requires_db(Method::GET, "/api/v1/media", Body::empty()).await;
        assert_public_sidecar_route_requires_db(
            Method::GET,
            &format!("/api/v1/media/{media_id}"),
            Body::empty(),
        )
        .await;
    }

    #[tokio::test]
    async fn router_registers_public_media_upload_sidecar_route() {
        assert_public_media_upload_route_reaches_db_after_rust_prepare().await;
    }

    #[tokio::test]
    async fn router_registers_public_media_delete_sidecar_route() {
        let media_id = "00000000-0000-0000-0000-000000000a01";
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::DELETE)
                    .uri(format!("/api/v1/media/{media_id}"))
                    .body(Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::INTERNAL_SERVER_ERROR);
        let bytes = to_bytes(response.into_body(), usize::MAX)
            .await
            .expect("body bytes");
        let json: Value = serde_json::from_slice(&bytes).expect("json body");
        assert_eq!(
            json,
            serde_json::json!({ "detail": "database pool not configured" })
        );
    }

    #[tokio::test]
    async fn router_registers_public_diary_and_moments_read_sidecar_routes() {
        let character_id = "00000000-0000-0000-0000-000000000b01";
        let moment_id = "00000000-0000-0000-0000-000000000b02";
        assert_public_sidecar_route_requires_db(
            Method::GET,
            &format!("/api/v1/diary?character_id={character_id}&date=2026-02-09"),
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::GET,
            &format!(
                "/api/v1/diary/list?character_id={character_id}&from=2026-02-01&to=2026-02-28"
            ),
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::GET,
            &format!("/api/v1/diary/dates?character_id={character_id}&year=2026&month=2"),
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::GET,
            "/api/v1/moments/feed?limit=20",
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::POST,
            &format!("/api/v1/moments/{moment_id}/like"),
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::POST,
            &format!("/api/v1/moments/{moment_id}/comment"),
            Body::from(r#"{"content":"Nice moment"}"#),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::GET,
            &format!("/api/v1/moments/{moment_id}/interactions"),
            Body::empty(),
        )
        .await;
    }

    #[tokio::test]
    async fn router_registers_public_admin_read_sidecar_routes() {
        let user_id = "00000000-0000-0000-0000-000000000c01";
        let preset_id = "00000000-0000-0000-0000-000000000c02";
        let error_id = "00000000-0000-0000-0000-000000000c03";
        for path in [
            "/api/v1/admin/system-settings",
            "/api/v1/admin/stats",
            "/api/v1/admin/users?page=1&per_page=20",
            &format!("/api/v1/admin/users/{user_id}"),
            "/api/v1/admin/model-presets?preset_type=chat",
            &format!("/api/v1/admin/model-presets/{preset_id}"),
            "/api/v1/admin/model-task-defaults",
            "/api/v1/admin/model-task-defaults/main_chat",
            "/api/v1/admin/audit-logs?page=1&per_page=20",
            "/api/v1/admin/error-logs/stats",
            "/api/v1/admin/error-logs?page=1&per_page=20",
            &format!("/api/v1/admin/error-logs/{error_id}"),
        ] {
            assert_public_sidecar_route_requires_db(Method::GET, path, Body::empty()).await;
        }

        assert_public_sidecar_route_requires_db(
            Method::PATCH,
            "/api/v1/admin/system-settings",
            Body::from(r#"{"allow_public_registration":false}"#),
        )
        .await;

        assert_public_sidecar_route_requires_db(
            Method::POST,
            "/api/v1/admin/model-presets",
            Body::from(
                r#"{"name":"Default Chat","provider":"openai","api_key":"sk-test","model_name":"gpt-4o-mini","preset_type":"text"}"#,
            ),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::PATCH,
            &format!("/api/v1/admin/model-presets/{preset_id}"),
            Body::from(r#"{"name":"Updated Chat"}"#),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::DELETE,
            &format!("/api/v1/admin/model-presets/{preset_id}"),
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::POST,
            &format!("/api/v1/admin/model-presets/{preset_id}/validate"),
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::POST,
            &format!("/api/v1/admin/model-presets/{preset_id}/decrypt"),
            Body::empty(),
        )
        .await;

        assert_public_sidecar_route_requires_db(
            Method::PATCH,
            "/api/v1/admin/model-task-defaults/main_chat",
            Body::from(format!(r#"{{"model_preset_id":"{preset_id}"}}"#)),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::DELETE,
            "/api/v1/admin/error-logs",
            Body::from(format!(r#"{{"ids":["{error_id}"]}}"#)),
        )
        .await;

        assert_public_sidecar_route_requires_db(
            Method::POST,
            "/api/v1/admin/error-logs/cleanup",
            Body::from(r#"{"retention_days":30}"#),
        )
        .await;
    }

    #[tokio::test]
    async fn router_registers_public_character_sidecar_routes() {
        let character_id = "00000000-0000-0000-0000-000000000c11";
        assert_public_sidecar_route_requires_db(Method::GET, "/api/v1/characters", Body::empty())
            .await;
        assert_public_sidecar_route_requires_db(
            Method::POST,
            "/api/v1/characters",
            Body::from(r#"{"name":"Rust Character"}"#),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::GET,
            &format!("/api/v1/characters/{character_id}"),
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::PATCH,
            &format!("/api/v1/characters/{character_id}"),
            Body::from(r#"{"name":"Rust Character v2"}"#),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::DELETE,
            &format!("/api/v1/characters/{character_id}"),
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::PATCH,
            &format!("/api/v1/characters/{character_id}/memory-toggles"),
            Body::from(r#"{"memory_recall_enabled":false}"#),
        )
        .await;
    }

    #[tokio::test]
    async fn router_registers_public_conversation_sidecar_routes() {
        let conversation_id = "00000000-0000-0000-0000-000000000d01";
        for path in [
            "/api/v1/conversations?status_filter=active",
            &format!("/api/v1/conversations/{conversation_id}"),
            &format!("/api/v1/conversations/{conversation_id}/messages?limit=20"),
        ] {
            assert_public_sidecar_route_requires_db(Method::GET, path, Body::empty()).await;
        }
        assert_public_sidecar_route_requires_db(
            Method::POST,
            "/api/v1/conversations",
            Body::from(
                r#"{"character_id":"00000000-0000-0000-0000-000000000c01","title":"New chat"}"#,
            ),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::PATCH,
            &format!("/api/v1/conversations/{conversation_id}"),
            Body::from(r#"{"title":"Updated chat"}"#),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::DELETE,
            &format!("/api/v1/conversations/{conversation_id}"),
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::PUT,
            &format!(
                "/api/v1/conversations/{conversation_id}/messages/00000000-0000-0000-0000-000000000d02"
            ),
            Body::from(
                r#"{"parent_id":null,"role":"user","parts":[{"type":"text","text":"hello"}],"metadata":{},"status":"complete","format_version":1}"#,
            ),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::POST,
            &format!("/api/v1/conversations/{conversation_id}/branches/head"),
            Body::from(r#"{"message_id":null}"#),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::POST,
            &format!("/api/v1/conversations/{conversation_id}/runs"),
            Body::from(
                r#"{"parent_id":null,"user_message_id":"00000000-0000-0000-0000-000000000d02","assistant_message_id":"00000000-0000-0000-0000-000000000d03","parts":[{"type":"text","text":"hello"}]}"#,
            ),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::POST,
            &format!("/api/v1/conversations/{conversation_id}/import?format=sillytavern"),
            Body::empty(),
        )
        .await;

        for (method, path) in [
            (
                Method::GET,
                format!("/api/v1/conversations/{conversation_id}/branches"),
            ),
            (
                Method::POST,
                format!("/api/v1/conversations/{conversation_id}/branches/switch"),
            ),
            (
                Method::POST,
                "/api/v1/conversations/messages/00000000-0000-0000-0000-000000000d03/regenerate"
                    .to_string(),
            ),
        ] {
            let response = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity))
                .oneshot(
                    axum::http::Request::builder()
                        .method(method)
                        .uri(path)
                        .body(Body::empty())
                        .expect("request"),
                )
                .await
                .expect("response");
            assert_eq!(response.status(), StatusCode::NOT_FOUND);
        }
    }

    #[tokio::test]
    async fn router_registers_public_calendar_sidecar_routes() {
        let character_id = "00000000-0000-0000-0000-000000000301";
        let event_id = "00000000-0000-0000-0000-000000000302";
        assert_public_sidecar_route_requires_db(
            Method::GET,
            &format!("/api/v1/calendar/{character_id}?year=2026&month=2"),
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::POST,
            &format!("/api/v1/calendar/{character_id}/anniversaries"),
            Body::from(r#"{"title":"相识纪念","date":"2026-02-14","note":"一起看电影"}"#),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::PATCH,
            &format!("/api/v1/calendar/{character_id}/anniversaries/{event_id}"),
            Body::from(r#"{"note":null}"#),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::DELETE,
            &format!("/api/v1/calendar/{character_id}/anniversaries/{event_id}"),
            Body::empty(),
        )
        .await;
    }

    #[tokio::test]
    async fn router_registers_public_sticker_sidecar_routes() {
        let pack_id = "00000000-0000-0000-0000-000000000401";
        let sticker_id = "00000000-0000-0000-0000-000000000403";
        assert_public_sidecar_route_requires_db(
            Method::GET,
            "/api/v1/stickers/packs",
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::POST,
            "/api/v1/stickers/packs",
            Body::from(r#"{"name":"猫猫表情","cover_url":"/uploads/stickers/cat-cover.png"}"#),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::GET,
            &format!("/api/v1/stickers/packs/{pack_id}"),
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::PATCH,
            &format!("/api/v1/stickers/packs/{pack_id}"),
            Body::from(r#"{"cover_url":null}"#),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::DELETE,
            &format!("/api/v1/stickers/packs/{pack_id}"),
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::POST,
            &format!("/api/v1/stickers/packs/{pack_id}/stickers"),
            Body::from(
                r#"{"media_asset_id":"00000000-0000-0000-0000-000000000402","tags":"开心,猫,挥手"}"#,
            ),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::PATCH,
            &format!("/api/v1/stickers/stickers/{sticker_id}"),
            Body::from(r#"{"tags":"开心,猫"}"#),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::DELETE,
            &format!("/api/v1/stickers/stickers/{sticker_id}"),
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::GET,
            "/api/v1/stickers/search?q=%E7%8C%AB",
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::GET,
            "/api/v1/stickers/match?keyword=%E7%8C%AB",
            Body::empty(),
        )
        .await;
        assert_public_sidecar_route_requires_db(
            Method::POST,
            "/api/v1/stickers/auto-tag",
            Body::from(
                r#"{"media_asset_id":"00000000-0000-0000-0000-000000000402","locale":"zh-CN"}"#,
            ),
        )
        .await;
    }

    #[tokio::test]
    async fn health_rejects_non_get_methods() {
        let app = build_router(AppState::test_stub(RuntimeMode::Shadow));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/health")
                    .body(Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::METHOD_NOT_ALLOWED);
    }

    #[tokio::test]
    async fn runtime_state_rejects_non_get_methods() {
        let app = build_router(AppState::test_stub(RuntimeMode::Shadow));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/runtime/state")
                    .body(Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::METHOD_NOT_ALLOWED);
    }

    #[tokio::test]
    async fn runtime_metrics_rejects_non_get_methods() {
        let app = build_router(AppState::test_stub(RuntimeMode::Shadow));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/runtime/metrics")
                    .body(Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::METHOD_NOT_ALLOWED);
    }

    #[test]
    fn parity_contracts_payload_reports_gate_safe_catalog() {
        let payload = parity_contracts_payload();
        assert_eq!(payload.write_owner, "python");
        assert!(!payload.production_write_allowed);
        assert_eq!(
            payload.runtime_modes,
            RuntimeMode::ALL.map(RuntimeMode::as_str).to_vec()
        );
        assert_eq!(
            payload.async_job_statuses,
            AsyncJobStatus::ALL.map(AsyncJobStatus::as_str).to_vec()
        );
        assert_eq!(
            payload.chat_sse_events,
            ChatSseEventName::ALL.map(ChatSseEventName::as_str).to_vec()
        );
        assert_eq!(
            payload.memory_recall_steps,
            MemoryRecallStep::ALL.map(MemoryRecallStep::as_str).to_vec()
        );
        assert_eq!(
            payload.memory_retrieve_required_filters,
            MEMORY_RETRIEVE_CONTRACT.required_filters.to_vec()
        );
        assert_eq!(
            payload.memory_retrieve_format_prefix,
            MEMORY_RETRIEVE_CONTRACT.format_prefix
        );
        assert_eq!(
            payload.auth_token_kinds,
            TokenKind::ALL.map(TokenKind::as_str).to_vec()
        );
        assert_eq!(
            payload.provider_adapter_kinds,
            AdapterKind::ALL.map(AdapterKind::as_str).to_vec()
        );
        assert_eq!(
            payload.candidate_write_domains,
            candidate_write_domain_names()
        );
        assert_eq!(
            payload.hybrid_candidate_domain_owner_chain,
            hybrid_candidate_domain_owner_chain_contracts()
        );
        assert_eq!(
            payload.runtime_domain_ownership,
            runtime_domain_ownership_contracts()
        );
        assert_eq!(
            payload.runtime_job_queue_contracts,
            runtime_job_queue_contracts()
        );
        assert_eq!(
            payload.public_route_family_migration_contracts,
            public_route_family_migration_contracts()
        );
        assert_eq!(
            payload.storage_artifact_handoff_contracts,
            storage_artifact_handoff_contracts()
        );
        assert_eq!(payload.backup_list_contracts, backup_list_contracts());
        assert_eq!(
            payload.backup_job_status_contracts,
            async_job_backup_job_status_contracts()
        );
        assert_eq!(payload.backup_start_contracts, backup_start_contracts());
        assert_eq!(
            payload.export_download_missing_file_contracts,
            export_download_missing_file_contracts()
        );
        assert_eq!(
            payload.export_download_not_ready_contracts,
            export_download_not_ready_contracts()
        );
        assert_eq!(payload.export_history_contracts, export_history_contracts());
        assert_eq!(payload.export_start_contracts, export_start_contracts());
        assert_eq!(payload.import_error_contracts, import_error_contracts());
        assert_eq!(payload.import_success_contracts, import_success_contracts());
        assert_eq!(payload.restore_error_contracts, restore_error_contracts());
        assert_eq!(payload.restore_start_contracts, restore_start_contracts());
        assert_eq!(
            payload.memory_rebuild_contract_catalog,
            memory_rebuild_contract_catalog()
        );
        assert_eq!(
            payload.memory_route_family_contracts,
            memory_route_family_contracts()
        );
        assert_eq!(
            payload.provider_validation_contracts,
            provider_validation_contracts()
        );
        assert_eq!(
            payload.provider_model_policy_contracts,
            provider_model_policy_contracts()
        );
        assert_eq!(
            payload.prompt_variable_catalog_contracts,
            prompt_variable_catalog_contracts()
        );
        assert_eq!(
            payload.prompt_default_scaffolding_contracts,
            prompt_default_scaffolding_contracts()
        );
        assert_eq!(
            payload.prompt_http_error_contracts,
            prompt_http_error_contracts()
        );
        assert_eq!(payload.model_preset_contracts, model_preset_contracts());
        assert_eq!(
            payload.settings_model_preset_validation_contracts,
            settings_model_preset_validation_contracts()
        );
        assert_eq!(
            payload.model_preset_http_error_contracts,
            model_preset_http_error_contracts()
        );
        assert_eq!(
            payload.provider_credential_http_error_contracts,
            provider_credential_http_error_contracts()
        );
        assert_eq!(
            payload.memory_table_fill_http_error_contracts,
            memory_table_fill_http_error_contracts()
        );
        assert_eq!(
            payload.character_http_error_contracts,
            character_http_error_contracts()
        );
        assert_eq!(payload.calendar_contracts, calendar_contracts());
        assert_eq!(payload.sticker_contracts, sticker_contracts());
        assert_eq!(payload.error_report_contracts, error_report_contracts());
        assert_eq!(payload.user_profile_contracts, user_profile_contracts());
        assert_eq!(payload.character_read_contracts, character_read_contracts());
        assert_eq!(
            payload.character_write_contracts,
            character_write_contracts()
        );
        assert_eq!(
            payload.character_conversation_contracts,
            character_conversation_contracts()
        );
        assert_eq!(
            payload.provider_credential_read_contracts,
            provider_credential_read_contracts()
        );
        assert_eq!(
            payload.model_preset_read_contracts,
            model_preset_read_contracts()
        );
        assert_eq!(payload.prompt_read_contracts, prompt_read_contracts());
        assert_eq!(
            payload.provider_model_prompt_contracts,
            provider_model_prompt_contracts()
        );
        assert_eq!(
            payload.conversation_read_contracts,
            conversation_read_contracts()
        );
        assert_eq!(
            payload.conversation_http_error_contracts,
            conversation_http_error_contracts()
        );
        assert_eq!(
            payload.message_history_read_contracts,
            message_history_read_contracts()
        );
    }

    #[tokio::test]
    async fn router_serves_internal_parity_contracts() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .uri("/_internal/parity-contracts")
                    .body(Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let bytes = to_bytes(response.into_body(), usize::MAX)
            .await
            .expect("body bytes");
        let json: Value = serde_json::from_slice(&bytes).expect("json body");
        let export_history_cases = json["export_history_contracts"]["cases"]
            .as_array()
            .expect("export history cases should be an array");
        let completed_ready_case = export_history_cases
            .iter()
            .find(|case| case["name"] == "completed_export_history_exposes_download_ready")
            .expect("completed export history case should exist");
        let failed_error_case = export_history_cases
            .iter()
            .find(|case| case["name"] == "failed_export_history_keeps_sanitized_error")
            .expect("failed export history case should exist");
        assert_eq!(json["write_owner"], "python");
        assert_eq!(json["production_write_allowed"], false);
        assert_eq!(json["runtime_modes"][0], "disabled");
        assert_eq!(json["auth_token_kinds"][1], "refresh");
        assert_eq!(
            json["memory_retrieve_required_filters"],
            serde_json::json!(["user_id", "character_id"])
        );
        assert_eq!(
            json["candidate_write_domains"],
            serde_json::json!(candidate_write_domain_names())
        );
        assert_eq!(
            json["hybrid_candidate_domain_owner_chain"]["candidate_domains"][0]["domain"],
            "chat_message_stream"
        );
        assert_eq!(
            json["hybrid_candidate_domain_owner_chain"]["candidate_domains"][0]["traffic_owner"],
            "rust public conversation/chat-import route-family"
        );
        assert_eq!(
            json["hybrid_candidate_domain_owner_chain"]["candidate_domains"][1]["domain"],
            "token_usage_ledger"
        );
        assert_eq!(
            json["hybrid_candidate_domain_owner_chain"]["candidate_domains"][1]["rollback_target"],
            "n/a"
        );
        assert_eq!(
            json["hybrid_candidate_domain_owner_chain"]["candidate_domains"][2]["domain"],
            "memory_writeback"
        );
        assert_eq!(
            json["hybrid_candidate_domain_owner_chain"]["candidate_domains"][2]["job_emitter_owner"],
            "rust"
        );
        let runtime_ownership = json["runtime_domain_ownership"]["ownership_surfaces"]
            .as_array()
            .expect("runtime ownership surfaces should be an array");
        let memory_rebuild_control_plane = runtime_ownership
            .iter()
            .find(|surface| surface["domain"] == "memory_rebuild_control_plane")
            .expect("memory_rebuild_control_plane ownership should exist");
        let backup_shadow = runtime_ownership
            .iter()
            .find(|surface| surface["domain"] == "backup_public_read_shadow_control_plane")
            .expect("backup_public_read_shadow_control_plane ownership should exist");
        let backup_restore_followup = runtime_ownership
            .iter()
            .find(|surface| surface["domain"] == "backup_restore_vector_rebuild_followup")
            .expect("backup_restore_vector_rebuild_followup ownership should exist");
        let memory_rebuild_runtime = runtime_ownership
            .iter()
            .find(|surface| surface["domain"] == "memory_rebuild_runtime")
            .expect("memory_rebuild_runtime ownership should exist");
        assert_eq!(memory_rebuild_control_plane["owner"], "rust");
        assert_eq!(backup_shadow["owner"], "rust");
        assert_eq!(backup_restore_followup["owner"], "rust");
        assert_eq!(memory_rebuild_runtime["owner"], "rust");
        let runtime_queue_contracts = json["runtime_job_queue_contracts"]["contracts"]
            .as_array()
            .expect("runtime queue contracts should be an array");
        let restore_trigger_queue = runtime_queue_contracts
            .iter()
            .find(|contract| contract["domain"] == "restore_trigger_to_python_taskiq")
            .expect("restore_trigger_to_python_taskiq queue contract should exist");
        let restore_artifact_queue = runtime_queue_contracts
            .iter()
            .find(|contract| contract["domain"] == "restore_artifact_execute")
            .expect("restore_artifact_execute queue contract should exist");
        let scheduler_queue = runtime_queue_contracts
            .iter()
            .find(|contract| contract["domain"] == "python_scheduler_cron_domains")
            .expect("python_scheduler_cron_domains queue contract should exist");
        let scheduler_lock_queue = runtime_queue_contracts
            .iter()
            .find(|contract| contract["domain"] == "scheduler_lock_scaffold")
            .expect("scheduler_lock_scaffold queue contract should exist");
        let scheduler_handoff_queue = runtime_queue_contracts
            .iter()
            .find(|contract| contract["domain"] == "scheduler_handoff_evidence")
            .expect("scheduler_handoff_evidence queue contract should exist");
        let table_fill_handoff_queue = runtime_queue_contracts
            .iter()
            .find(|contract| contract["domain"] == "memory_rebuild_table_fill_handoff_evidence")
            .expect("memory_rebuild_table_fill_handoff_evidence queue contract should exist");
        assert_eq!(
            restore_trigger_queue["task_name"],
            "app.services.backup:restore_user_task"
        );
        assert!(
            restore_trigger_queue["consumer_owner"]
                .as_str()
                .expect("consumer owner should be string")
                .contains("PYTHON_RESTORE_WORKER_ENABLED=false")
        );
        assert_eq!(restore_artifact_queue["queue"], "rust-restore-artifact");
        assert_eq!(restore_artifact_queue["task_name"], "rust.restore.execute");
        assert!(
            restore_artifact_queue["consumer_owner"]
                .as_str()
                .expect("consumer owner should be string")
                .contains("rust restore-worker default runtime")
        );
        assert_eq!(scheduler_queue["producer_owner"], "python TaskIQ scheduler");
        assert_eq!(
            scheduler_lock_queue["task_name"],
            "rust.scheduler_lock.acquire_or_suppress_duplicate"
        );
        assert_eq!(
            scheduler_handoff_queue["task_name"],
            "rust.scheduler_handoff.evaluate"
        );
        assert_eq!(
            table_fill_handoff_queue["task_name"],
            "rust.memory_rebuild.table_fill_handoff.evaluate"
        );
        let route_family_contracts = json["public_route_family_migration_contracts"]["contracts"]
            .as_array()
            .expect("public route-family contracts should be an array");
        let route_family_auth = route_family_contracts
            .iter()
            .find(|contract| contract["route_family"] == "/api/v1/auth")
            .expect("auth route-family contract should exist");
        let route_family_memory = route_family_contracts
            .iter()
            .find(|contract| contract["route_family"] == "/api/v1/memory")
            .expect("memory route-family contract should exist");
        assert_eq!(
            route_family_auth["traffic_owner"],
            "Rust-owned route-family (AUTH_API_UPSTREAM defaults to Rust; no mounted Python auth rollback target)"
        );
        assert_eq!(route_family_auth["cutover_ready"], false);
        assert_eq!(
            route_family_memory["traffic_owner"],
            "Rust-owned route-family (RUST_API_UPSTREAM exact/regex memory exceptions; no mounted Python memory rollback target; auto_fill_if_due, table_fill/all worker runtime execution, writeback finalize/result shaping, scheduler/worker handoff, and broad /api stay Python-owned/nonclaims)"
        );
        let storage_artifact_contracts = json["storage_artifact_handoff_contracts"]["contracts"]
            .as_array()
            .expect("storage/artifact handoff contracts should be an array");
        let storage_export = storage_artifact_contracts
            .iter()
            .find(|contract| contract["domain"] == "export_artifact")
            .expect("export storage/artifact contract should exist");
        let storage_cleanup = storage_artifact_contracts
            .iter()
            .find(|contract| contract["domain"] == "cleanup_authority")
            .expect("cleanup storage/artifact contract should exist");
        assert_eq!(storage_export["handoff_ready"], false);
        assert_eq!(
            storage_cleanup["required_missing_gates"]
                .as_array()
                .unwrap()[2],
            "old_cleanup_path_disabled"
        );
        assert_eq!(
            json["backup_list_contracts"]["response_contract"]["backups"][0]["filename"],
            "2026-02-09.tar.gz"
        );
        assert_eq!(
            json["backup_list_contracts"]["response_contract"]["backups"][1]["size_human"],
            "512 B"
        );
        assert_eq!(
            json["backup_job_status_contracts"]["not_found_error"]["detail"],
            "Async Job not found"
        );
        assert_eq!(
            json["backup_job_status_contracts"]["cases"][1]["expected_response"]["error_message"],
            "Export failed. Please try again. If the problem persists, contact support."
        );
        assert_eq!(
            json["backup_start_contracts"]["response_contract"]["status"],
            "pending"
        );
        assert_eq!(
            json["backup_start_contracts"]["response_contract"]["message"],
            "Backup job started. Check status with GET /api/v1/data/jobs/{job_id}."
        );
        assert_eq!(
            json["backup_start_contracts"]["response_contract"]["target_date"],
            "2026-04-15"
        );
        assert_eq!(
            json["export_download_missing_file_contracts"]["missing_file"]["detail"],
            "Export file not found on disk"
        );
        assert_eq!(
            json["export_download_not_ready_contracts"]["not_ready"]["status_code"],
            400
        );
        assert_eq!(
            json["export_download_not_ready_contracts"]["not_ready"]["detail_template"],
            "Export not ready, status: {status}"
        );
        assert_eq!(
            json["export_download_not_ready_contracts"]["not_ready"]["non_completed_statuses"],
            serde_json::json!(["pending", "running", "failed", "cancelled"])
        );
        assert_eq!(
            completed_ready_case["expected_response"]["exports"][0]["download_ready"],
            true
        );
        assert_eq!(
            failed_error_case["expected_response"]["exports"][0]["error_message"],
            "Export failed. Please try again. If the problem persists, contact support."
        );
        assert_eq!(
            json["export_start_contracts"]["response_contract"]["status"],
            "pending"
        );
        assert_eq!(
            json["export_start_contracts"]["response_contract"]["message"],
            "Export job started. Check status with GET /api/v1/data/jobs/{job_id}."
        );
        assert_eq!(
            json["import_error_contracts"]["invalid_archive"]["detail"],
            "File must be a .tar.gz archive"
        );
        assert_eq!(
            json["import_error_contracts"]["archive_too_large"]["detail"],
            "Archive too large (max 500MB)"
        );
        assert_eq!(
            json["import_success_contracts"]["response_contract"]["status"],
            "completed"
        );
        assert_eq!(
            json["import_success_contracts"]["response_contract"]["message"],
            "Import (replace) completed"
        );
        assert_eq!(
            json["import_success_contracts"]["response_contract"]["warnings"],
            serde_json::json!([
                "Failed to queue vector rebuild for character 00000000-0000-0000-0000-000000000012: timeout"
            ])
        );
        assert_eq!(
            json["restore_error_contracts"]["backup_not_found"]["detail"],
            "Backup not found"
        );
        assert_eq!(
            json["restore_start_contracts"]["response_contract"]["status"],
            "pending"
        );
        assert_eq!(
            json["restore_start_contracts"]["response_contract"]["message"],
            "Restore job started. Your data will be read-only during restore."
        );
        assert_eq!(
            json["restore_start_contracts"]["response_contract"]["warnings"],
            serde_json::Value::Null
        );
        assert_eq!(
            json["memory_rebuild_contract_catalog"]["http_errors"]["start_conflict"]["detail"],
            "A rebuild job is already active for this character"
        );
        assert_eq!(
            json["memory_rebuild_contract_catalog"]["estimate"]["table_fill_batches"],
            25
        );
        assert_eq!(
            json["provider_validation_contracts"]["cases"][0]["name"],
            "block_private_host"
        );
        assert_eq!(
            json["provider_validation_contracts"]["cases"][5]["message_equals"],
            "API key is valid"
        );
        assert_eq!(
            json["provider_model_policy_contracts"]["normalize_cases"][1]["expected"],
            "https://api.openai.com/v1"
        );
        assert_eq!(
            json["provider_model_policy_contracts"]["adapter_cases"][3]["expected"],
            "openai_compat_litellm"
        );
        assert_eq!(json["sticker_contracts"]["constraints"]["max_size_mb"], 5);
        assert_eq!(json["sticker_contracts"]["search_query"]["limit"], 50);
        assert_eq!(
            json["error_report_contracts"]["constraints"]["message_max_length"],
            2000
        );
        assert_eq!(
            json["user_profile_contracts"]["constraints"]["signature_max_length"],
            500
        );
        assert_eq!(
            json["prompt_variable_catalog_contracts"]["namespaces"][4]["variables"][0]["full_key"],
            "chat.recent_messages"
        );
        assert_eq!(
            json["prompt_default_scaffolding_contracts"]["templates"][0]["block_count"],
            5
        );
        assert_eq!(
            json["prompt_default_scaffolding_contracts"]["schemes"][1]["name"],
            "默认日记方案"
        );
        assert_eq!(
            json["prompt_http_error_contracts"]["template_not_found"]["detail"],
            "Prompt Template not found"
        );
        assert_eq!(
            json["prompt_http_error_contracts"]["block_not_found"]["detail"],
            "Block not found"
        );
        assert_eq!(
            json["model_preset_contracts"]["request_filter_cases"][0]["expected"],
            "image_generation"
        );
        assert_eq!(
            json["model_preset_contracts"]["stored_type_cases"][1]["expected"],
            "embedding"
        );
        assert_eq!(
            json["model_preset_http_error_contracts"]["not_found"]["detail"],
            "Model Preset not found"
        );
        assert_eq!(
            json["provider_credential_http_error_contracts"]["not_found"]["detail"],
            "User Provider Credential not found"
        );
        assert_eq!(
            json["prompt_http_error_contracts"]["scheme_not_found"]["detail"],
            "Prompt Scheme not found"
        );
        assert_eq!(
            json["character_read_contracts"]["detail_response"]["name"],
            "Test Character"
        );
        assert_eq!(
            json["character_read_contracts"]["legacy_detail_response"]["memory_recall_config"]["chat_recall_k"],
            6
        );
        assert_eq!(
            json["provider_credential_read_contracts"]["list_response"][0]["provider"],
            "openai"
        );
        assert_eq!(
            json["provider_credential_read_contracts"]["list_response"][0]["key_hint"],
            "sk-a...7890"
        );
        assert_eq!(
            json["provider_credential_read_contracts"]["detail_response"]["provider"],
            "openai"
        );
        assert_eq!(
            json["model_preset_read_contracts"]["detail_response"]["model_name"],
            "nai-diffusion-4-5-full"
        );
        assert_eq!(
            json["model_preset_read_contracts"]["detail_response"]["is_global"],
            false
        );
        assert_eq!(
            json["prompt_read_contracts"]["template_detail_response"]["blocks"][0]["title"],
            "Persona"
        );
        assert_eq!(
            json["prompt_read_contracts"]["scheme_detail_response"]["scope"],
            "chat"
        );
        assert_eq!(
            json["prompt_read_contracts"]["settings_models_list_response"][1]["task_type"],
            "table_fill"
        );
        assert_eq!(
            json["prompt_read_contracts"]["settings_model_detail_response"]["warning"],
            "1 character(s) have existing vectors with a locked embedding model. If the new model produces different dimensions, you may need to clear old vectors via DELETE /api/v1/memory/vectors/{character_id} before they can generate new embeddings."
        );
        assert_eq!(
            json["provider_model_prompt_contracts"]["surfaces"][0]["route_family"],
            "/api/v1/providers/credentials"
        );
        assert_eq!(
            json["provider_model_prompt_contracts"]["surfaces"][0]["traffic_owner"],
            "Rust-owned route-family (RUST_API_UPSTREAM exact/regex exceptions; no mounted Python provider/model/prompt/settings rollback target)"
        );
        assert_eq!(
            json["provider_model_prompt_contracts"]["surfaces"][0]["rust_public_router"],
            "GET/POST/OPTIONS /api/v1/providers/credentials, GET/DELETE/OPTIONS /api/v1/providers/credentials/{credential_id}, and POST/OPTIONS /api/v1/providers/credentials/{credential_id}/validate are gateway-routed to Rust through rust/crates/api-shell/src/public_api/providers.rs and rust/crates/api-shell/src/public_api/mod.rs"
        );
        assert_eq!(
            json["provider_model_prompt_contracts"]["surfaces"][1]["route_family"],
            "/api/v1/prompts + /api/v1/prompt-schemes"
        );
        assert!(
            json["provider_model_prompt_contracts"]["non_claims"]
                .as_array()
                .unwrap()
                .iter()
                .any(|claim| claim == "not broad public /api cutover")
        );
        assert_eq!(
            json["character_conversation_contracts"]["surfaces"][0]["route_family"],
            "/api/v1/characters memory-toggle writes"
        );
        assert_eq!(
            json["character_conversation_contracts"]["surfaces"][1]["route_family"],
            "/api/v1/characters list/detail + exact DELETE + create/update writes except memory toggles"
        );
        assert_eq!(
            json["character_conversation_contracts"]["surfaces"][2]["route_family"],
            "/api/v1/conversations + chat import"
        );
        assert_eq!(
            json["character_conversation_contracts"]["surfaces"][0]["rust_public_router"],
            "PATCH /api/v1/characters/{character_id}/memory-toggles in rust/crates/api-shell/src/public_api/mod.rs; Python characters router is not mounted"
        );
        assert_eq!(
            json["character_conversation_contracts"]["surfaces"][1]["rust_public_router"],
            "GET/POST /api/v1/characters plus GET/PATCH/DELETE /api/v1/characters/{character_id} in rust/crates/api-shell/src/public_api/mod.rs; create/update/exact DELETE are gateway-routed to Rust; Python characters router is not mounted"
        );
        assert_eq!(
            json["character_conversation_contracts"]["surfaces"][2]["rust_public_router"],
            "GET/POST/OPTIONS /api/v1/conversations, GET/PATCH/DELETE/OPTIONS /api/v1/conversations/{conversation_id}, GET/POST/OPTIONS /api/v1/conversations/{conversation_id}/messages, GET/OPTIONS /api/v1/conversations/{conversation_id}/branches, POST/OPTIONS /api/v1/conversations/{conversation_id}/branches/switch, PATCH/DELETE/OPTIONS /api/v1/conversations/messages/{message_id}, POST/OPTIONS /api/v1/conversations/messages/{message_id}/regenerate, POST/OPTIONS /api/v1/conversations/{conversation_id}/messages/delete-from, and POST/OPTIONS /api/v1/conversations/{conversation_id}/import in rust/crates/api-shell/src/public_api/mod.rs; Python conversations/chat_import routers are not mounted"
        );
        assert!(
            json["character_conversation_contracts"]["surfaces"][2]["rust_internal_helpers"]
                .as_array()
                .unwrap()
                .iter()
                .any(|helper| helper == "/_internal/conversations/delete-boundary/preflight")
        );
        assert!(
            json["character_conversation_contracts"]["surfaces"][2]["rust_internal_helpers"]
                .as_array()
                .unwrap()
                .iter()
                .any(|helper| helper == "/_internal/conversations/update-boundary/preflight")
        );
        assert_eq!(
            json["character_conversation_contracts"]["character_delete_boundary"]["route"],
            "DELETE /api/v1/characters/{character_id}"
        );
        assert_eq!(
            json["character_conversation_contracts"]["conversation_delete_boundary"]["route"],
            "DELETE /api/v1/conversations/{conversation_id}"
        );
        assert_eq!(
            json["character_conversation_contracts"]["conversation_update_boundary"]["route"],
            "PATCH /api/v1/conversations/{conversation_id}"
        );
        assert!(
            json["character_conversation_contracts"]["conversation_delete_boundary"]["stop_line"]
                .as_str()
                .unwrap()
                .contains("gateway-routed Rust DELETE ownership")
        );
        assert_eq!(
            json["character_conversation_contracts"]["character_delete_boundary"]["cascade_tables"]
                .as_array()
                .unwrap()
                .len(),
            16
        );
        assert!(
            json["character_conversation_contracts"]["non_claims"]
                .as_array()
                .unwrap()
                .iter()
                .any(|claim| claim == "not table_fill/all runtime ownership")
        );
        assert!(
            json["character_conversation_contracts"]["non_claims"]
                .as_array()
                .unwrap()
                .iter()
                .any(|claim| claim == "not broad public /api cutover")
        );
        assert!(
            json["character_conversation_contracts"]["non_claims"]
                .as_array()
                .unwrap()
                .iter()
                .any(|claim| claim == "not storage/artifact handoff")
        );
        assert!(
            json["character_conversation_contracts"]["non_claims"]
                .as_array()
                .unwrap()
                .iter()
                .any(|claim| claim == "not Python retirement")
        );
        assert_eq!(
            json["conversation_read_contracts"]["detail_response"]["title"],
            "Test Conversation"
        );
        assert_eq!(
            json["conversation_read_contracts"]["list_response"][0]["message_count"],
            3
        );
        assert_eq!(
            json["conversation_http_error_contracts"]["not_found"]["detail"],
            "Conversation not found"
        );
        assert_eq!(
            json["conversation_http_error_contracts"]["message_not_found"]["detail"],
            "Message not found"
        );
        assert_eq!(
            json["message_history_read_contracts"]["messages"][0]["thinking"],
            "internal chain"
        );
        assert_eq!(json["message_history_read_contracts"]["has_more"], false);
        assert_eq!(
            json["memory_table_fill_http_error_contracts"]["scheme_not_found"]["detail"],
            "Scheme not found"
        );
        assert_eq!(
            json["memory_table_fill_http_error_contracts"]["block_not_found"]["detail"],
            "Block not found"
        );
        assert_eq!(
            json["settings_model_preset_validation_contracts"]["cases"][2]["expected"]["error"],
            "Task image_generation requires a image_generation preset, got text"
        );
    }

    #[tokio::test]
    async fn router_builds_internal_provider_validation_plan() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::to_string(&ProviderValidationPlanRequest {
            provider: "claude".to_string(),
            base_url: Some("https://api.anthropic-proxy.example/v1".to_string()),
        })
        .expect("body should serialize");
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/provider-validation/plan")
                    .header("content-type", "application/json")
                    .body(Body::from(body))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["provider"], "claude");
        assert_eq!(json["custom_base_url_allowed"], true);
        assert_eq!(json["probe_candidates"][0]["header"], "x-api-key");
        assert_eq!(
            json["probe_candidates"][0]["extra_headers"][0]["name"],
            "anthropic-version"
        );
    }

    #[tokio::test]
    async fn router_materializes_internal_provider_validation_result() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/provider-validation/result")
                    .header("content-type", "application/json")
                    .body(Body::from("401"))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({
                "ok": false,
                "message": "API key is invalid: HTTP 401"
            })
        );
    }

    #[tokio::test]
    async fn router_serves_internal_prompt_variable_catalog() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .uri("/_internal/prompts/variable-catalog")
                    .body(Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["namespaces"][0]["namespace"], "system");
        assert_eq!(
            json["namespaces"][4]["variables"][0]["parameters"][0]["name"],
            "count"
        );
    }

    #[tokio::test]
    async fn router_serves_internal_prompt_default_scaffolding() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .uri("/_internal/prompts/default-scaffolding")
                    .body(Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["templates"][0]["scope"], "chat");
        assert_eq!(json["templates"][2]["block_count"], 4);
        assert_eq!(json["schemes"][2]["name"], "默认动态方案");
    }

    #[tokio::test]
    async fn router_materializes_internal_prompt_block_not_found_detail() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/prompts/error/block-not-found/materialize")
                    .body(Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({
                "status_code": 404,
                "detail": "Block not found"
            })
        );
    }

    #[tokio::test]
    async fn router_materializes_internal_prompt_template_not_found_detail() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/prompts/error/template-not-found/materialize")
                    .body(Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({
                "status_code": 404,
                "detail": "Prompt Template not found"
            })
        );
    }

    #[tokio::test]
    async fn router_materializes_internal_prompt_scheme_not_found_detail() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/prompts/error/scheme-not-found/materialize")
                    .body(Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({
                "status_code": 404,
                "detail": "Prompt Scheme not found"
            })
        );
    }

    #[tokio::test]
    async fn router_materializes_internal_model_preset_request_filter() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::to_string(&ModelPresetRequestFilterRequest {
            preset_type: "image".to_string(),
        })
        .expect("body should serialize");
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/model-presets/request-filter")
                    .header("content-type", "application/json")
                    .body(Body::from(body))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["preset_type"], "image_generation");
    }

    #[tokio::test]
    async fn router_rejects_invalid_internal_model_preset_request_filter() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::to_string(&ModelPresetRequestFilterRequest {
            preset_type: "bogus".to_string(),
        })
        .expect("body should serialize");
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/model-presets/request-filter")
                    .header("content-type", "application/json")
                    .body(Body::from(body))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json["error"],
            "Invalid preset_type. Must be one of: [\"embedding\", \"image_generation\", \"rerank\", \"text\"]"
        );
    }

    #[tokio::test]
    async fn router_materializes_internal_model_preset_canonical_type() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::to_string(&ModelPresetCanonicalizeRequest {
            preset_type: Some("text".to_string()),
            provider: "novelai".to_string(),
            model_name: "nai-diffusion-4-5-full".to_string(),
        })
        .expect("body should serialize");
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/model-presets/canonical-type")
                    .header("content-type", "application/json")
                    .body(Body::from(body))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["canonical_preset_type"], "image_generation");
    }

    #[tokio::test]
    async fn router_materializes_internal_model_preset_not_found_detail() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/model-presets/error/not-found/materialize")
                    .body(Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({
                "status_code": 404,
                "detail": "Model Preset not found"
            })
        );
    }

    #[tokio::test]
    async fn router_materializes_internal_provider_credential_not_found_detail() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/providers/credentials/error/not-found/materialize")
                    .body(Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({
                "status_code": 404,
                "detail": "User Provider Credential not found"
            })
        );
    }

    #[tokio::test]
    async fn router_materializes_internal_memory_table_fill_scheme_not_found_detail() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/memory/table-fill/error/scheme-not-found/materialize")
                    .body(Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({
                "status_code": 404,
                "detail": "Scheme not found"
            })
        );
    }

    #[tokio::test]
    async fn router_materializes_internal_memory_table_fill_block_not_found_detail() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/memory/table-fill/error/block-not-found/materialize")
                    .body(Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({
                "status_code": 404,
                "detail": "Block not found"
            })
        );
    }

    #[tokio::test]
    async fn router_serves_internal_memory_route_family_contracts() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .uri("/_internal/memory/route-family/contracts")
                    .body(Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["surfaces"][0]["route_family"], "/api/v1/memory");
        assert_eq!(
            json["surfaces"][0]["traffic_owner"],
            "Rust-owned route-family (RUST_API_UPSTREAM exact/regex memory exceptions; no mounted Python memory rollback target; auto_fill_if_due, table_fill/all worker runtime execution, writeback finalize/result shaping, scheduler/worker handoff, and broad /api stay Python-owned/nonclaims)"
        );
        assert_eq!(json["surfaces"][0]["scheduler_owner"], "Python");
        assert!(
            json["surfaces"][0]["stop_line"]
                .as_str()
                .unwrap()
                .contains("table_fill/all worker runtime execution")
        );
        assert!(
            json["non_claims"]
                .as_array()
                .unwrap()
                .iter()
                .any(|claim| claim == "not broad public /api cutover")
        );
    }

    #[tokio::test]
    async fn router_materializes_internal_settings_model_preset_validation() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::to_string(&SettingsModelPresetValidationRequest {
            task_type: "image_generation".to_string(),
            preset_type: Some("text".to_string()),
            provider: "openai".to_string(),
            model_name: "gpt-4o-mini".to_string(),
        })
        .expect("body should serialize");
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/settings-models/validate-preset")
                    .header("content-type", "application/json")
                    .body(Body::from(body))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["compatible"], false);
        assert_eq!(json["required_preset_type"], "image_generation");
        assert_eq!(json["actual_preset_type"], "text");
    }

    #[tokio::test]
    async fn router_rejects_invalid_internal_settings_model_task_type() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::to_string(&SettingsModelPresetValidationRequest {
            task_type: "bogus".to_string(),
            preset_type: Some("text".to_string()),
            provider: "openai".to_string(),
            model_name: "gpt-4o-mini".to_string(),
        })
        .expect("body should serialize");
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/settings-models/validate-preset")
                    .header("content-type", "application/json")
                    .body(Body::from(body))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["error"], "Unsupported task_type: bogus");
    }

    #[tokio::test]
    async fn router_materializes_internal_provider_model_policy_lookup() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::to_string(&ProviderModelPolicyLookupRequest {
            provider: "openai".to_string(),
            base_url: Some("https://api.deepseek.com".to_string()),
            openai_compat_litellm_enabled: true,
            task_type: Some("main_chat".to_string()),
        })
        .expect("body should serialize");
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/provider-model-policy/lookup")
                    .header("content-type", "application/json")
                    .body(Body::from(body))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["provider"], "openai");
        assert_eq!(json["normalized_base_url"], "https://api.deepseek.com/v1");
        assert_eq!(json["adapter_kind"], "openai_compat_litellm");
        assert_eq!(json["capability_allowed"], true);
        assert_eq!(json["capability_error"], Value::Null);
    }

    #[tokio::test]
    async fn router_serves_internal_provider_credential_read_contracts() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .uri("/_internal/providers/credentials/read-contracts")
                    .body(Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["list_response"][0]["provider"], "openai");
        assert_eq!(json["list_response"][0]["key_hint"], "sk-a...7890");
        assert_eq!(json["detail_response"]["provider"], "openai");
    }

    #[tokio::test]
    async fn router_serves_internal_model_preset_read_contracts() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .uri("/_internal/model-presets/read-contracts")
                    .body(Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json["detail_response"]["model_name"],
            "nai-diffusion-4-5-full"
        );
        assert_eq!(json["list_response"][0]["is_global"], true);
    }

    #[tokio::test]
    async fn router_serves_internal_prompt_read_contracts() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .uri("/_internal/prompts/read-contracts")
                    .body(Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json["template_detail_response"]["blocks"][0]["title"],
            "Persona"
        );
        assert_eq!(json["scheme_detail_response"]["scope"], "chat");
        assert_eq!(
            json["settings_model_detail_response"]["warning"],
            "1 character(s) have existing vectors with a locked embedding model. If the new model produces different dimensions, you may need to clear old vectors via DELETE /api/v1/memory/vectors/{character_id} before they can generate new embeddings."
        );
    }

    #[tokio::test]
    async fn router_serves_internal_provider_model_prompt_contracts() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .uri("/_internal/provider-model-prompt/contracts")
                    .body(Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json["surfaces"][0]["route_family"],
            "/api/v1/providers/credentials"
        );
        assert_eq!(
            json["surfaces"][0]["traffic_owner"],
            "Rust-owned route-family (RUST_API_UPSTREAM exact/regex exceptions; no mounted Python provider/model/prompt/settings rollback target)"
        );
        assert_eq!(json["surfaces"][0]["cutover_ready"], false);
        assert_eq!(
            json["surfaces"][0]["rust_public_router"],
            "GET/POST/OPTIONS /api/v1/providers/credentials, GET/DELETE/OPTIONS /api/v1/providers/credentials/{credential_id}, and POST/OPTIONS /api/v1/providers/credentials/{credential_id}/validate are gateway-routed to Rust through rust/crates/api-shell/src/public_api/providers.rs and rust/crates/api-shell/src/public_api/mod.rs"
        );
        assert!(
            json["surfaces"][0]["safety_guards"]
                .as_array()
                .unwrap()
                .iter()
                .any(|guard| guard == "custom base_url validation is scoped to public model-preset validation and keeps HTTPS-only guards")
        );
        assert!(
            json["non_claims"]
                .as_array()
                .unwrap()
                .iter()
                .any(|claim| claim == "not full Python retirement")
        );
    }

    #[tokio::test]
    async fn router_serves_internal_sticker_contracts() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .uri("/_internal/stickers/contracts")
                    .body(Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["constraints"]["max_size_bytes"], 5 * 1024 * 1024);
        assert_eq!(json["search_query"]["limit"], 50);
        assert!(
            json["stop_line"]
                .as_str()
                .unwrap()
                .contains("Rust-owned /api/v1/stickers route-family")
        );
    }

    #[tokio::test]
    async fn router_serves_internal_user_profile_contracts() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .uri("/_internal/user-profiles/contracts")
                    .body(Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["constraints"]["username_max_length"], 100);
        assert_eq!(
            json["delete_guards"]["last_profile"],
            "Cannot delete the last profile"
        );
        assert!(
            json["stop_line"]
                .as_str()
                .unwrap()
                .contains("no mounted Python user-profile rollback target")
        );
    }

    #[tokio::test]
    async fn router_serves_internal_error_report_contracts() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .uri("/_internal/error-reports/contracts")
                    .body(Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["success"]["status_code"], 201);
        assert_eq!(json["constraints"]["default_level"], "error");
        assert_eq!(
            json["persistence"]["cleanup_owner"],
            "Rust maintenance-worker cleanup runtime owns cleanup; Python cleanup_error_logs_task remains compatibility/reference only and is not a mounted public error-report rollback route target"
        );
        let stop_line = json["stop_line"].as_str().unwrap();
        assert!(stop_line.contains("Rust-owned exact frontend create route-family only"));
        assert!(stop_line.contains("not a mounted public error-report rollback route target"));
    }

    #[tokio::test]
    async fn router_serves_internal_character_write_contracts() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .uri("/_internal/characters/write-contracts")
                    .body(Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json["operations"][0]["operation"],
            "POST /api/v1/characters create"
        );
        assert_eq!(
            json["operations"][0]["traffic_owner"],
            "Rust-owned route-family (POST/OPTIONS /api/v1/characters -> Rust; no mounted Python characters rollback target)"
        );
        assert_eq!(
            json["operations"][1]["operation"],
            "PATCH /api/v1/characters/{character_id} update"
        );
        assert_eq!(
            json["operations"][1]["rust_public_router"],
            "PATCH /api/v1/characters/{character_id} in rust/crates/api-shell/src/public_api/mod.rs"
        );
        assert!(
            json["non_claims"]
                .as_array()
                .expect("nonclaims")
                .iter()
                .any(|claim| claim == "not Python retirement")
        );
    }

    #[tokio::test]
    async fn router_builds_internal_character_write_create_defaults_payload() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "name": "Alice",
            "diary_auto_rule": null,
            "moment_auto_rule": {
                "mode": "probability",
                "daily_max_posts": 2,
                "fixed_time": {"time": "20:00"},
                "probability": {"interval_minutes": 120, "probability": 0.5},
                "random_window": {
                    "start_time": "09:00",
                    "end_time": "22:00",
                    "posts_per_day": 1
                }
            }
        });
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/characters/write-defaults/create-payload")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json["diary_auto_rule"],
            serde_json::json!({"time": "23:00"})
        );
        assert_eq!(json["moment_auto_rule"]["mode"], "probability");
        assert_eq!(
            json["moment_auto_rule"]["probability"]["interval_minutes"],
            120
        );
    }

    #[tokio::test]
    async fn router_serves_internal_character_create_preflight_without_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "create_fields": ["name", "memory_recall_config"]
        });
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri(CHARACTER_CREATE_PREFLIGHT_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["create_allowed"], serde_json::json!(true));
        assert_eq!(json["non_mutating"], serde_json::json!(true));
        assert_eq!(json["required_fields"], serde_json::json!(["name"]));
        let stop_line = json["stop_line"].as_str().expect("stop_line string");
        assert!(stop_line.contains("before Rust public create"));
        assert!(stop_line.contains("does not cut over broad /api"));
        assert!(stop_line.contains("does not retire Python"));
    }

    #[tokio::test]
    async fn router_rejects_internal_memory_vector_clear_preflight_without_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "character_id": "00000000-0000-0000-0000-000000000222"
        });
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri(MEMORY_VECTOR_CLEAR_PREFLIGHT_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::INTERNAL_SERVER_ERROR);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({"error": "database pool is not configured"})
        );
    }

    #[tokio::test]
    async fn router_rejects_internal_memory_table_fill_auto_config_upsert_preflight_without_db_pool()
     {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "character_id": "00000000-0000-0000-0000-000000000222",
            "enabled": true,
            "scheme_id": "00000000-0000-0000-0000-000000000333",
            "table_scheme_id": null,
            "context_depth": 3,
            "update_frequency": 1,
            "table_configs": {"chat_summaries": {"enabled": true, "context_depth": 5}}
        });
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri(MEMORY_TABLE_FILL_AUTO_CONFIG_UPSERT_PREFLIGHT_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::INTERNAL_SERVER_ERROR);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({"error": "database pool is not configured"})
        );
    }

    #[test]
    fn auto_fill_config_preflight_not_found_errors_map_to_http_not_found() {
        for (error, expected_message) in [
            (
                crate::MemoryTableFillAutoConfigPreflightError::CharacterNotFound,
                "Ai Character not found",
            ),
            (
                crate::MemoryTableFillAutoConfigPreflightError::SchemeNotFound,
                "Scheme not found",
            ),
            (
                crate::MemoryTableFillAutoConfigPreflightError::TableSchemeNotFound,
                "Table scheme not found",
            ),
        ] {
            let (status, payload) = super::map_memory_table_fill_auto_config_preflight_error(error);
            assert_eq!(status, StatusCode::NOT_FOUND);
            assert_eq!(payload.0.error, expected_message);
        }
    }

    #[tokio::test]
    async fn router_serves_internal_memory_table_fill_scheme_create_preflight_without_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "name": "Daily memory",
            "prompt_text": "prompt",
            "temperature": 0.7,
            "block_count": 1,
            "blocks": [{
                "role": "system",
                "title": "Main Prompt",
                "content": "prompt",
                "enabled": true,
                "order_no": 0
            }]
        });
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri(MEMORY_TABLE_FILL_SCHEME_CREATE_PREFLIGHT_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["create_allowed"], serde_json::json!(true));
        assert_eq!(json["non_mutating"], serde_json::json!(true));
        assert_eq!(json["block_count"], serde_json::json!(1));
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop_line string")
                .contains("does not itself own gateway routing")
        );
    }

    #[tokio::test]
    async fn router_builds_internal_character_write_update_defaults_payload() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "name": "Alice",
            "diary_auto_rule": null
        });
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/characters/write-defaults/update-payload")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({"diary_auto_rule": {"time": "23:00"}})
        );
    }

    #[tokio::test]
    async fn router_rejects_internal_character_delete_preflight_without_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "character_id": "00000000-0000-0000-0000-000000000222"
        });
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri(CHARACTER_DELETE_PREFLIGHT_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::INTERNAL_SERVER_ERROR);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({"error": "database pool is not configured"})
        );
    }

    #[tokio::test]
    async fn router_serves_internal_conversation_create_preflight_without_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "create_fields": ["character_id", "title", "user_profile_id"]
        });
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri(CONVERSATION_CREATE_PREFLIGHT_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["create_allowed"], serde_json::json!(true));
        assert_eq!(json["non_mutating"], serde_json::json!(true));
        assert_eq!(json["required_fields"], serde_json::json!(["character_id"]));
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop_line string")
                .contains("does not route gateway traffic")
        );
    }

    #[tokio::test]
    async fn router_rejects_internal_conversation_update_preflight_without_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "conversation_id": "00000000-0000-0000-0000-000000000333",
            "update_fields": ["title", "user_profile_id"]
        });
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri(CONVERSATION_UPDATE_PREFLIGHT_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::INTERNAL_SERVER_ERROR);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({"error": "database pool is not configured"})
        );
    }

    #[tokio::test]
    async fn router_rejects_internal_conversation_delete_preflight_without_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "conversation_id": "00000000-0000-0000-0000-000000000333"
        });
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri(CONVERSATION_DELETE_PREFLIGHT_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::INTERNAL_SERVER_ERROR);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({"error": "database pool is not configured"})
        );
    }

    #[tokio::test]
    async fn router_rejects_internal_conversation_branch_switch_preflight_without_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "conversation_id": "00000000-0000-0000-0000-000000000333",
            "message_id": "00000000-0000-0000-0000-000000000444"
        });
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri(CONVERSATION_BRANCH_SWITCH_PREFLIGHT_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::INTERNAL_SERVER_ERROR);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({"error": "database pool is not configured"})
        );
    }

    #[tokio::test]
    async fn router_rejects_internal_conversation_message_edit_preflight_without_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "message_id": "00000000-0000-0000-0000-000000000444",
            "update_fields": ["content"]
        });
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri(CONVERSATION_MESSAGE_EDIT_PREFLIGHT_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::INTERNAL_SERVER_ERROR);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({"error": "database pool is not configured"})
        );
    }

    #[tokio::test]
    async fn router_rejects_internal_conversation_message_delete_preflight_without_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "conversation_id": "00000000-0000-0000-0000-000000000333",
            "message_id": "00000000-0000-0000-0000-000000000444"
        });
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri(CONVERSATION_MESSAGE_DELETE_PREFLIGHT_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::INTERNAL_SERVER_ERROR);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({"error": "database pool is not configured"})
        );
    }

    #[tokio::test]
    async fn router_rejects_internal_conversation_message_batch_delete_preflight_without_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "conversation_id": "00000000-0000-0000-0000-000000000333",
            "anchor_message_id": "00000000-0000-0000-0000-000000000444"
        });
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri(CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::INTERNAL_SERVER_ERROR);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({"error": "database pool is not configured"})
        );
    }

    #[tokio::test]
    async fn router_rejects_internal_conversation_message_regenerate_preflight_without_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "message_id": "00000000-0000-0000-0000-000000000444"
        });
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri(CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::INTERNAL_SERVER_ERROR);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({"error": "database pool is not configured"})
        );
    }

    #[tokio::test]
    async fn router_rejects_internal_conversation_message_send_preflight_without_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "conversation_id": "00000000-0000-0000-0000-000000000333",
            "parent_id": null,
            "has_content": true,
            "sticker_id": null,
            "media_asset_ids": ["00000000-0000-0000-0000-000000000555"]
        });
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri(CONVERSATION_MESSAGE_SEND_PREFLIGHT_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::INTERNAL_SERVER_ERROR);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({"error": "database pool is not configured"})
        );
    }

    #[tokio::test]
    async fn router_rejects_internal_conversation_chat_import_preflight_without_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "conversation_id": "00000000-0000-0000-0000-000000000333",
            "import_format": "sillytavern",
            "filename": "chat.jsonl",
            "file_size_bytes": 1024
        });
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri(CONVERSATION_CHAT_IMPORT_PREFLIGHT_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::INTERNAL_SERVER_ERROR);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({"error": "database pool is not configured"})
        );
    }

    #[tokio::test]
    async fn router_rejects_internal_character_update_preflight_without_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "character_id": "00000000-0000-0000-0000-000000000222",
            "update_fields": ["name", "memory_recall_config"]
        });
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri(CHARACTER_UPDATE_PREFLIGHT_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::INTERNAL_SERVER_ERROR);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({"error": "database pool is not configured"})
        );
    }

    #[tokio::test]
    async fn router_serves_internal_memory_table_scheme_create_preflight_without_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "name": "Custom scheme",
            "description": "description",
            "tables": {
                "tasks": {
                    "display_name": "Tasks",
                    "columns": [{"key": "title", "name": "Title", "ui_type": "text"}],
                    "rules": {"init": "", "insert": "", "update": "", "delete": ""}
                }
            }
        });
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri(MEMORY_TABLE_SCHEME_CREATE_PREFLIGHT_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["create_allowed"], serde_json::json!(true));
        assert_eq!(json["non_mutating"], serde_json::json!(true));
        assert_eq!(json["table_count"], serde_json::json!(1));
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop_line string")
                .contains("does not insert, update, or delete table_schemes")
        );
    }

    #[tokio::test]
    async fn router_rejects_internal_memory_table_scheme_update_preflight_without_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "scheme_id": "00000000-0000-0000-0000-000000000222",
            "update_fields": ["name", "tables"],
            "name": "Updated scheme",
            "tables": {
                "tasks": {"display_name": "Tasks", "columns": []}
            }
        });
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri(MEMORY_TABLE_SCHEME_UPDATE_PREFLIGHT_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::INTERNAL_SERVER_ERROR);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({"error": "database pool is not configured"})
        );
    }

    #[tokio::test]
    async fn router_rejects_internal_memory_table_scheme_delete_preflight_without_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "scheme_id": "00000000-0000-0000-0000-000000000222"
        });
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri(MEMORY_TABLE_SCHEME_DELETE_PREFLIGHT_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::INTERNAL_SERVER_ERROR);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({"error": "database pool is not configured"})
        );
    }

    #[tokio::test]
    async fn router_rejects_internal_memory_table_scheme_duplicate_preflight_without_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "scheme_id": "00000000-0000-0000-0000-000000000222"
        });
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri(MEMORY_TABLE_SCHEME_DUPLICATE_PREFLIGHT_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::INTERNAL_SERVER_ERROR);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({"error": "database pool is not configured"})
        );
    }

    #[tokio::test]
    async fn router_rejects_internal_memory_table_fill_scheme_update_preflight_without_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "scheme_id": "00000000-0000-0000-0000-000000000222",
            "update_fields": ["name", "temperature"]
        });
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri(MEMORY_TABLE_FILL_SCHEME_UPDATE_PREFLIGHT_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::INTERNAL_SERVER_ERROR);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({"error": "database pool is not configured"})
        );
    }

    #[tokio::test]
    async fn router_rejects_internal_memory_table_fill_scheme_block_create_preflight_without_db_pool()
     {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "scheme_id": "00000000-0000-0000-0000-000000000222",
            "role": "system",
            "title": "Main Prompt",
            "content": "prompt",
            "enabled": true,
            "order_no": 0
        });
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri(MEMORY_TABLE_FILL_SCHEME_BLOCK_CREATE_PREFLIGHT_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::INTERNAL_SERVER_ERROR);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({"error": "database pool is not configured"})
        );
    }

    #[tokio::test]
    async fn router_rejects_internal_memory_table_fill_scheme_block_update_preflight_without_db_pool()
     {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "block_id": "00000000-0000-0000-0000-000000000333",
            "update_fields": ["title"],
            "title": "Updated"
        });
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri(MEMORY_TABLE_FILL_SCHEME_BLOCK_UPDATE_PREFLIGHT_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::INTERNAL_SERVER_ERROR);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({"error": "database pool is not configured"})
        );
    }

    #[tokio::test]
    async fn router_rejects_internal_memory_table_fill_scheme_block_delete_preflight_without_db_pool()
     {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "block_id": "00000000-0000-0000-0000-000000000333"
        });
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri(MEMORY_TABLE_FILL_SCHEME_BLOCK_DELETE_PREFLIGHT_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::INTERNAL_SERVER_ERROR);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({"error": "database pool is not configured"})
        );
    }

    #[tokio::test]
    async fn router_rejects_internal_memory_table_fill_scheme_block_reorder_preflight_without_db_pool()
     {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "scheme_id": "00000000-0000-0000-0000-000000000222",
            "block_ids": ["00000000-0000-0000-0000-000000000333"]
        });
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri(MEMORY_TABLE_FILL_SCHEME_BLOCK_REORDER_PREFLIGHT_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::INTERNAL_SERVER_ERROR);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({"error": "database pool is not configured"})
        );
    }

    #[tokio::test]
    async fn router_serves_internal_character_read_contracts() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .uri("/_internal/characters/read-contracts")
                    .body(Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["detail_response"]["name"], "Test Character");
        assert_eq!(json["list_response"].as_array().expect("list").len(), 2);
        assert_eq!(
            json["legacy_detail_response"]["memory_recall_config"]["chat_recall_k"],
            6
        );
    }

    #[tokio::test]
    async fn router_serves_internal_character_conversation_contracts() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .uri("/_internal/character-conversations/contracts")
                    .body(Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json["surfaces"][0]["route_family"],
            "/api/v1/characters memory-toggle writes"
        );
        assert_eq!(
            json["surfaces"][1]["route_family"],
            "/api/v1/characters list/detail + exact DELETE + create/update writes except memory toggles"
        );
        assert_eq!(
            json["surfaces"][2]["route_family"],
            "/api/v1/conversations + chat import"
        );
        assert_eq!(
            json["surfaces"][0]["traffic_owner"],
            "Rust-owned route-family (memory-toggle path regex exception -> Rust; no mounted Python characters rollback target)"
        );
        assert_eq!(
            json["surfaces"][0]["rust_public_router"],
            "PATCH /api/v1/characters/{character_id}/memory-toggles in rust/crates/api-shell/src/public_api/mod.rs; Python characters router is not mounted"
        );
        assert_eq!(
            json["surfaces"][1]["rust_public_router"],
            "GET/POST /api/v1/characters plus GET/PATCH/DELETE /api/v1/characters/{character_id} in rust/crates/api-shell/src/public_api/mod.rs; create/update/exact DELETE are gateway-routed to Rust; Python characters router is not mounted"
        );
        assert_eq!(
            json["character_delete_boundary"]["rust_sidecar_query"],
            "DELETE FROM ai_characters WHERE id = $1 AND user_id = $2"
        );
        assert!(
            json["character_delete_boundary"]["stop_line"]
                .as_str()
                .unwrap()
                .contains("not create/update ownership")
        );
        assert_eq!(
            json["conversation_delete_boundary"]["route"],
            "DELETE /api/v1/conversations/{conversation_id}"
        );
        assert!(
            json["conversation_delete_boundary"]["rust_preflight_stop_line"]
                .as_str()
                .unwrap()
                .contains("non-mutating internal prep only")
        );
        assert!(
            json["conversation_delete_boundary"]["stop_line"]
                .as_str()
                .unwrap()
                .contains("gateway-routed Rust DELETE ownership")
        );
        assert_eq!(
            json["surfaces"][2]["rust_public_router"],
            "GET/POST/OPTIONS /api/v1/conversations, GET/PATCH/DELETE/OPTIONS /api/v1/conversations/{conversation_id}, GET/POST/OPTIONS /api/v1/conversations/{conversation_id}/messages, GET/OPTIONS /api/v1/conversations/{conversation_id}/branches, POST/OPTIONS /api/v1/conversations/{conversation_id}/branches/switch, PATCH/DELETE/OPTIONS /api/v1/conversations/messages/{message_id}, POST/OPTIONS /api/v1/conversations/messages/{message_id}/regenerate, POST/OPTIONS /api/v1/conversations/{conversation_id}/messages/delete-from, and POST/OPTIONS /api/v1/conversations/{conversation_id}/import in rust/crates/api-shell/src/public_api/mod.rs; Python conversations/chat_import routers are not mounted"
        );
        assert!(
            json["surfaces"][2]["rust_internal_helpers"]
                .as_array()
                .unwrap()
                .iter()
                .any(|helper| helper == "/_internal/conversations/delete-boundary/preflight")
        );
        assert_eq!(json["surfaces"][2]["cutover_ready"], false);
        assert!(
            json["non_claims"]
                .as_array()
                .unwrap()
                .iter()
                .any(|claim| claim == "not broad public /api cutover")
        );
    }

    #[tokio::test]
    async fn router_serves_internal_conversation_read_contracts() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .uri("/_internal/conversations/read-contracts")
                    .body(Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["detail_response"]["title"], "Test Conversation");
        assert_eq!(json["list_response"][0]["message_count"], 3);
        assert_eq!(
            json["list_response"][1]["last_message_content"],
            Value::Null
        );
    }

    #[tokio::test]
    async fn router_serves_internal_message_history_read_contracts() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .uri("/_internal/conversations/message-history/read-contracts")
                    .body(Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["messages"][0]["thinking"], "internal chain");
        assert_eq!(json["messages"][1]["role"], "user");
        assert_eq!(json["next_cursor"], Value::Null);
        assert_eq!(json["has_more"], false);
    }

    #[tokio::test]
    async fn router_builds_internal_character_memory_recall_create_payload() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "memory_recall_config": {
                "vector_top_k": 6,
                "structured_top_k": 11,
                "summary_skip_turns": 8,
                "summary_load_turns": 14
            }
        });
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/character-memory/recall/create-payload")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({
                "vector_max_distance": 0.85,
                "characters_recall_k": 11,
                "events_recall_k": 11,
                "tasks_recall_k": 11,
                "characters_keep_k": 4,
                "events_keep_k": 7,
                "tasks_keep_k": 4,
                "chat_recall_k": 6,
                "chat_keep_k": 5,
                "chunk_context_enabled": true,
                "chunk_context_keep_k": 4,
                "recent_summary_skip_turns": 8,
                "recent_summary_load_turns": 14,
                "recent_summary_keep_k": 6
            })
        );
    }

    #[tokio::test]
    async fn router_builds_internal_character_memory_recall_update_payload() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "memory_recall_config": {
                "chat_recall_k": 7,
                "recent_summary_load_turns": 14
            }
        });
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/character-memory/recall/update-payload")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({
                "chat_recall_k": 7,
                "recent_summary_load_turns": 14
            })
        );
    }

    #[tokio::test]
    async fn router_builds_internal_character_memory_recall_response_payload() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "stored_memory_recall_config": {
                "chat_recall_k": 7,
                "recent_summary_load_turns": 14
            }
        });
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/character-memory/recall/response-payload")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({
                "vector_max_distance": 0.85,
                "characters_recall_k": 8,
                "events_recall_k": 12,
                "tasks_recall_k": 8,
                "characters_keep_k": 4,
                "events_keep_k": 7,
                "tasks_keep_k": 4,
                "chat_recall_k": 7,
                "chat_keep_k": 5,
                "chunk_context_enabled": true,
                "chunk_context_keep_k": 4,
                "recent_summary_skip_turns": 10,
                "recent_summary_load_turns": 14,
                "recent_summary_keep_k": 6
            })
        );
    }

    #[tokio::test]
    async fn router_applies_internal_character_memory_toggle_patch() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "current_state": {
                "memory_recall_enabled": true,
                "memory_write_enabled": true,
                "memory_recall_visible_in_chat": true,
                "memory_write_visible_in_chat": true
            },
            "patch": {
                "memory_recall_visible_in_chat": false,
                "memory_write_visible_in_chat": false
            }
        });
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/character-memory/toggles/apply")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({
                "memory_recall_enabled": true,
                "memory_write_enabled": true,
                "memory_recall_visible_in_chat": false,
                "memory_write_visible_in_chat": false
            })
        );
    }

    #[tokio::test]
    async fn router_materializes_internal_character_not_found_detail() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/characters/error/not-found/materialize")
                    .body(Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({
                "status_code": 404,
                "detail": "Ai Character not found"
            })
        );
    }

    #[tokio::test]
    async fn router_materializes_internal_conversation_not_found_detail() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/conversations/error/not-found/materialize")
                    .body(Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({
                "status_code": 404,
                "detail": "Conversation not found"
            })
        );
    }

    #[tokio::test]
    async fn router_materializes_internal_conversation_message_not_found_detail() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/conversations/error/message-not-found/materialize")
                    .body(Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({
                "status_code": 404,
                "detail": "Message not found"
            })
        );
    }

    #[tokio::test]
    async fn router_materializes_internal_backup_job_status_response() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::to_string(&AsyncJobBackupStatusMaterializeRequest {
            job: crate::async_job_backup_job_status_contracts()
                .cases
                .iter()
                .find(|case| {
                    case.name == "completed_export_without_archive_marks_download_not_ready"
                })
                .expect("fixture case should exist")
                .job
                .clone(),
        })
        .expect("body should serialize");
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/backup/job-status/materialize")
                    .header("content-type", "application/json")
                    .body(Body::from(body))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({
                "id": "00000000-0000-0000-0000-000000000099",
                "job_type": "export",
                "status": "completed",
                "result": {
                    "download_ready": false,
                    "filename": "00000000-0000-0000-0000-000000000099.tar.gz",
                    "size_bytes": 2048
                },
                "error_message": null,
                "created_at": "2026-02-09T00:00:00Z",
                "updated_at": "2026-02-09T00:00:00Z"
            })
        );
    }

    #[tokio::test]
    async fn router_loads_internal_backup_job_status_or_404() {
        let app = build_router({
            let mut s = AppState::test_stub(RuntimeMode::ReadOnlyParity);
            s.backup_job_status_lookup = Some(Arc::new(StubBackupJobStatusLookupPort));
            s
        });
        let ok_body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "job_id": "00000000-0000-0000-0000-000000000444"
        });
        let ok_response = app
            .clone()
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/backup/job-status/lookup")
                    .header("content-type", "application/json")
                    .body(Body::from(ok_body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(ok_response.status(), StatusCode::OK);
        let ok_json: Value = serde_json::from_slice(
            &to_bytes(ok_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(ok_json["job_type"], "export");
        assert_eq!(ok_json["result"]["download_ready"], false);

        let missing_body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "job_id": "00000000-0000-0000-0000-000000000000"
        });
        let missing_response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/backup/job-status/lookup")
                    .header("content-type", "application/json")
                    .body(Body::from(missing_body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(missing_response.status(), StatusCode::NOT_FOUND);
        let missing_json: Value = serde_json::from_slice(
            &to_bytes(missing_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            missing_json,
            serde_json::json!({ "error": "Async Job not found" })
        );
    }

    #[tokio::test]
    async fn router_materializes_internal_export_history_response() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::to_string(&ExportHistoryMaterializeRequest {
            exports: vec![
                ExportHistoryJobContract {
                    job_id: "00000000-0000-0000-0000-000000000099".to_string(),
                    status: "running".to_string(),
                    filename: Some("00000000-0000-0000-0000-000000000099.tar.gz".to_string()),
                    size_bytes: Some(2048),
                    created_at: "2026-02-09T00:00:00Z".to_string(),
                    updated_at: "2026-02-09T00:00:00Z".to_string(),
                    error_message: None,
                    export_file_exists: false,
                },
                ExportHistoryJobContract {
                    job_id: "00000000-0000-0000-0000-000000000100".to_string(),
                    status: "completed".to_string(),
                    filename: Some("00000000-0000-0000-0000-000000000100.tar.gz".to_string()),
                    size_bytes: Some(4096),
                    created_at: "2026-02-10T00:00:00Z".to_string(),
                    updated_at: "2026-02-10T00:00:00Z".to_string(),
                    error_message: None,
                    export_file_exists: true,
                },
                ExportHistoryJobContract {
                    job_id: "00000000-0000-0000-0000-000000000101".to_string(),
                    status: "failed".to_string(),
                    filename: None,
                    size_bytes: None,
                    created_at: "2026-02-11T00:00:00Z".to_string(),
                    updated_at: "2026-02-11T00:00:00Z".to_string(),
                    error_message: Some(
                        "type object 'Message' has no attribute 'user_id'".to_string(),
                    ),
                    export_file_exists: false,
                },
            ],
        })
        .expect("body should serialize");
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/backup/export-history/materialize")
                    .header("content-type", "application/json")
                    .body(Body::from(body))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({
                "exports": [
                    {
                        "job_id": "00000000-0000-0000-0000-000000000099",
                        "status": "running",
                        "filename": "00000000-0000-0000-0000-000000000099.tar.gz",
                        "size_bytes": 2048,
                        "created_at": "2026-02-09T00:00:00Z",
                        "updated_at": "2026-02-09T00:00:00Z",
                        "error_message": null,
                        "download_ready": false
                    },
                    {
                        "job_id": "00000000-0000-0000-0000-000000000100",
                        "status": "completed",
                        "filename": "00000000-0000-0000-0000-000000000100.tar.gz",
                        "size_bytes": 4096,
                        "created_at": "2026-02-10T00:00:00Z",
                        "updated_at": "2026-02-10T00:00:00Z",
                        "error_message": null,
                        "download_ready": true
                    },
                    {
                        "job_id": "00000000-0000-0000-0000-000000000101",
                        "status": "failed",
                        "filename": null,
                        "size_bytes": null,
                        "created_at": "2026-02-11T00:00:00Z",
                        "updated_at": "2026-02-11T00:00:00Z",
                        "error_message": "Export failed. Please try again. If the problem persists, contact support.",
                        "download_ready": false
                    }
                ]
            })
        );
    }

    #[tokio::test]
    async fn router_loads_internal_export_history_or_empty_list() {
        let app = build_router({
            let mut s = AppState::test_stub(RuntimeMode::ReadOnlyParity);
            s.export_history_lookup = Some(Arc::new(StubExportHistoryLookupPort));
            s
        });
        let ok_body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111"
        });
        let ok_response = app
            .clone()
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/backup/export-history/lookup")
                    .header("content-type", "application/json")
                    .body(Body::from(ok_body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(ok_response.status(), StatusCode::OK);
        let ok_json: Value = serde_json::from_slice(
            &to_bytes(ok_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(ok_json["exports"][0]["status"], "running");
        assert_eq!(ok_json["exports"][0]["download_ready"], false);
        assert_eq!(ok_json["exports"][1]["status"], "completed");
        assert_eq!(ok_json["exports"][1]["download_ready"], true);
        assert_eq!(
            ok_json["exports"][2]["error_message"],
            "Export failed. Please try again. If the problem persists, contact support."
        );

        let empty_body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000000"
        });
        let empty_response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/backup/export-history/lookup")
                    .header("content-type", "application/json")
                    .body(Body::from(empty_body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(empty_response.status(), StatusCode::OK);
        let empty_json: Value = serde_json::from_slice(
            &to_bytes(empty_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(empty_json, serde_json::json!({ "exports": [] }));
    }

    #[tokio::test]
    async fn router_materializes_internal_backup_list_response() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::to_string(&BackupListMaterializeRequest {
            backups: vec![
                crate::BackupListFileContract {
                    filename: "2026-02-08.tar.gz".to_string(),
                    size_bytes: 512,
                },
                crate::BackupListFileContract {
                    filename: "2026-02-09.tar.gz".to_string(),
                    size_bytes: 2_097_152,
                },
            ],
        })
        .expect("body should serialize");
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/backup/list/materialize")
                    .header("content-type", "application/json")
                    .body(Body::from(body))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({
                "backups": [
                    {
                        "filename": "2026-02-09.tar.gz",
                        "date": "2026-02-09",
                        "size_bytes": 2097152,
                        "size_human": "2.0 MB"
                    },
                    {
                        "filename": "2026-02-08.tar.gz",
                        "date": "2026-02-08",
                        "size_bytes": 512,
                        "size_human": "512 B"
                    }
                ]
            })
        );
    }

    #[tokio::test]
    async fn router_loads_internal_backup_list_or_empty_list() {
        let app = build_router({
            let mut s = AppState::test_stub(RuntimeMode::ReadOnlyParity);
            s.backup_list_lookup = Some(Arc::new(StubBackupListLookupPort));
            s
        });
        let ok_body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111"
        });
        let ok_response = app
            .clone()
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/backup/list/lookup")
                    .header("content-type", "application/json")
                    .body(Body::from(ok_body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(ok_response.status(), StatusCode::OK);
        let ok_json: Value = serde_json::from_slice(
            &to_bytes(ok_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(ok_json["backups"][0]["filename"], "2026-02-09.tar.gz");
        assert_eq!(ok_json["backups"][0]["size_human"], "2.0 MB");
        assert_eq!(ok_json["backups"][1]["filename"], "2026-02-08.tar.gz");
        assert_eq!(ok_json["backups"][1]["size_human"], "512 B");

        let empty_body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000000"
        });
        let empty_response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/backup/list/lookup")
                    .header("content-type", "application/json")
                    .body(Body::from(empty_body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(empty_response.status(), StatusCode::OK);
        let empty_json: Value = serde_json::from_slice(
            &to_bytes(empty_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(empty_json, serde_json::json!({ "backups": [] }));
    }

    #[tokio::test]
    async fn router_materializes_internal_backup_start_response() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::to_string(&BackupStartMaterializeRequest {
            job_id: "00000000-0000-0000-0000-000000000070".to_string(),
            target_date: "2026-04-15".to_string(),
        })
        .expect("body should serialize");
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/backup/backup-start/materialize")
                    .header("content-type", "application/json")
                    .body(Body::from(body))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({
                "job_id": "00000000-0000-0000-0000-000000000070",
                "status": "pending",
                "message": "Backup job started. Check status with GET /api/v1/data/jobs/{job_id}.",
                "target_date": "2026-04-15",
            })
        );
    }

    #[tokio::test]
    async fn router_materializes_internal_export_start_response() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::to_string(&ExportStartMaterializeRequest {
            job_id: "00000000-0000-0000-0000-000000000070".to_string(),
        })
        .expect("body should serialize");
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/backup/export-start/materialize")
                    .header("content-type", "application/json")
                    .body(Body::from(body))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!(crate::export_start_contracts().response_contract)
        );
    }

    #[tokio::test]
    async fn router_starts_candidate_write_backup_runtime() {
        let app = build_router({
            let mut s = AppState::test_stub(RuntimeMode::CandidateWrite);
            s.candidate_write = Some(Arc::new(StubCandidateWritePort));
            s
        });
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "target_date": "2026-04-15"
        });
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri("/_internal/candidate-write/backup/start")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({
                "job_id": "00000000-0000-0000-0000-000000000322",
                "status": "pending",
                "target_date": "2026-04-15",
            })
        );
    }

    #[tokio::test]
    async fn router_rejects_candidate_write_backup_start_invalid_target_date_before_service_lookup()
    {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "target_date": "2026/04/15"
        });
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri("/_internal/candidate-write/backup/start")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json["error"],
            "invalid input: backup target_date must use YYYY-MM-DD"
        );
    }

    #[tokio::test]
    async fn router_starts_candidate_write_export_runtime() {
        let app = build_router({
            let mut s = AppState::test_stub(RuntimeMode::CandidateWrite);
            s.candidate_write = Some(Arc::new(StubCandidateWritePort));
            s
        });
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111"
        });
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri("/_internal/candidate-write/export/start")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({
                "job_id": "00000000-0000-0000-0000-000000000321",
                "status": "pending",
                "message": "Export job started. Check status with GET /api/v1/data/jobs/{job_id}.",
            })
        );
    }

    #[tokio::test]
    async fn router_starts_candidate_write_restore_runtime() {
        let app = build_router({
            let mut s = AppState::test_stub(RuntimeMode::CandidateWrite);
            s.candidate_write = Some(Arc::new(StubCandidateWritePort));
            s
        });
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "filename": "2026-04-15.tar.gz"
        });
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri("/_internal/candidate-write/restore/start")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({
                "job_id": "00000000-0000-0000-0000-000000000323",
                "status": "pending",
                "message": "Restore job started. Your data will be read-only during restore.",
            })
        );
    }

    #[tokio::test]
    async fn router_rejects_candidate_write_restore_start_invalid_filename_before_service_lookup() {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "filename": "../escape.tar.gz"
        });
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri("/_internal/candidate-write/restore/start")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["error"], RESTORE_ARCHIVE_FILENAME_BASENAME_ERROR);
    }

    #[tokio::test]
    async fn router_materializes_internal_restore_start_response() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::to_string(&RestoreStartMaterializeRequest {
            job_id: Uuid::parse_str("00000000-0000-0000-0000-000000000070")
                .expect("job id should parse"),
        })
        .expect("body should serialize");
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/backup/restore-start/materialize")
                    .header("content-type", "application/json")
                    .body(Body::from(body))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!(crate::restore_start_contracts().response_contract)
        );
    }

    #[tokio::test]
    async fn router_rejects_internal_restore_start_nil_job_id() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::to_string(&RestoreStartMaterializeRequest {
            job_id: Uuid::nil(),
        })
        .expect("body should serialize");
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/backup/restore-start/materialize")
                    .header("content-type", "application/json")
                    .body(Body::from(body))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["error"], "job_id must be non-nil");
    }

    fn write_restore_archive(path: &std::path::Path, include_unsafe_upload: bool) {
        let upload_path = if include_unsafe_upload {
            "uploads\\..\\escape.txt"
        } else {
            "uploads/images/hello.txt"
        };
        write_restore_archive_with_upload_paths(path, &[upload_path]);
    }

    fn write_restore_archive_with_upload_paths(path: &std::path::Path, upload_paths: &[&str]) {
        let file = fs::File::create(path).expect("archive file should be created");
        let encoder = GzEncoder::new(file, Compression::default());
        let mut tar = tar::Builder::new(encoder);
        let data = serde_json::json!({
            "chat_format_version": 1,
            "user": {"username": "restored", "timezone": "Asia/Shanghai"},
            "ai_characters": [
                {"id": "00000000-0000-0000-0000-000000000456", "user_profile_id": "stale"}
            ],
            "conversations": [{
                "id": "00000000-0000-0000-0000-000000000789",
                "character_id": "00000000-0000-0000-0000-000000000456"
            }],
            "media_assets": [{"id": "00000000-0000-0000-0000-000000000401"}],
            "sticker_packs": [{"id": "00000000-0000-0000-0000-000000000402"}],
            "stickers": [{
                "id": "00000000-0000-0000-0000-000000000999",
                "pack_id": "00000000-0000-0000-0000-000000000402",
                "media_asset_id": "00000000-0000-0000-0000-000000000401",
                "label": "wave"
            }]
        })
        .to_string();
        let mut data_header = tar::Header::new_gnu();
        data_header.set_size(data.len() as u64);
        data_header.set_cksum();
        tar.append_data(&mut data_header, "data.json", data.as_bytes())
            .expect("data.json should append");

        for upload_path in upload_paths {
            let upload_body = b"hello";
            let mut upload_header = tar::Header::new_gnu();
            upload_header.set_size(upload_body.len() as u64);
            upload_header.set_cksum();
            tar.append_data(&mut upload_header, *upload_path, &upload_body[..])
                .expect("upload entry should append");
        }
        tar.finish().expect("archive should finish");
        tar.into_inner()
            .expect("gzip encoder should flush tar archive")
            .finish()
            .expect("gzip archive should finish");
    }

    #[tokio::test]
    async fn router_preflights_restore_archive_without_running_restore() {
        let user_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000111").expect("uuid should parse");
        let storage_root =
            std::env::temp_dir().join(format!("blackbox-restore-preflight-{}", Uuid::new_v4()));
        let backup_dir = storage_root.join("backups").join(user_id.to_string());
        fs::create_dir_all(&backup_dir).expect("backup dir should exist");
        fs::create_dir_all(storage_root.join("uploads").join(user_id.to_string()))
            .expect("uploads dir should exist");
        let archive_path = backup_dir.join("2026-04-15.tar.gz");
        write_restore_archive(&archive_path, false);

        let app = build_router(state_with_storage_path(
            storage_root.to_str().expect("utf8 path"),
        ));
        let body = serde_json::json!({
            "user_id": user_id,
            "filename": "2026-04-15.tar.gz"
        });
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri("/_internal/candidate-write/restore/archive-preflight")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["user_id"], user_id.to_string());
        assert_eq!(json["filename"], "2026-04-15.tar.gz");
        assert_eq!(
            json["upload_file_entries"],
            json!(["uploads/images/hello.txt"])
        );
        assert_eq!(json["upload_stage_would_replace_existing"], true);
        assert_eq!(json["has_user_metadata"], true);
        assert_eq!(json["keep_existing_user_profiles"], true);
        assert_eq!(
            json["normalization"]["sticker_legacy_field_cleanup_rows"],
            1
        );
        assert_eq!(
            json["normalization"]["ai_character_profile_fields_to_clear"],
            1
        );
        assert_eq!(
            json["normalization"]["conversation_rows_needing_default_profile"],
            1
        );
        assert_eq!(
            json["rebuild_character_ids"],
            json!(["00000000-0000-0000-0000-000000000456"])
        );

        let _ = fs::remove_dir_all(storage_root);
    }

    #[tokio::test]
    async fn router_stages_restore_uploads_through_internal_candidate_endpoint() {
        let user_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000111").expect("uuid should parse");
        let storage_root =
            std::env::temp_dir().join(format!("blackbox-restore-upload-stage-{}", Uuid::new_v4()));
        let backup_dir = storage_root.join("backups").join(user_id.to_string());
        let uploads_dir = storage_root.join("uploads").join(user_id.to_string());
        fs::create_dir_all(&backup_dir).expect("backup dir should exist");
        fs::create_dir_all(&uploads_dir).expect("uploads dir should exist");
        fs::write(uploads_dir.join("old.txt"), b"old upload").expect("old upload should write");
        let archive_path = backup_dir.join("2026-04-15.tar.gz");
        write_restore_archive(&archive_path, false);

        let app = build_router(state_with_storage_path(
            storage_root.to_str().expect("utf8 path"),
        ));
        let body = serde_json::json!({
            "user_id": user_id,
            "filename": "2026-04-15.tar.gz"
        });
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri("/_internal/candidate-write/restore/upload-stage")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["user_id"], user_id.to_string());
        assert_eq!(json["filename"], "2026-04-15.tar.gz");
        assert_eq!(json["staged_files"], json!(["uploads/images/hello.txt"]));
        assert_eq!(json["replaced_existing_uploads"], true);
        assert_eq!(
            fs::read(uploads_dir.join("images/hello.txt")).expect("staged upload should exist"),
            b"hello"
        );
        assert!(!uploads_dir.join("old.txt").exists());

        let _ = fs::remove_dir_all(storage_root);
    }

    #[tokio::test]
    async fn router_preflights_import_archive_through_scoped_tmp_endpoint() {
        let user_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000111").expect("uuid should parse");
        let storage_root =
            std::env::temp_dir().join(format!("blackbox-import-preflight-{}", Uuid::new_v4()));
        let tmp_dir = storage_root.join("tmp");
        fs::create_dir_all(&tmp_dir).expect("tmp dir should exist");
        fs::create_dir_all(storage_root.join("uploads").join(user_id.to_string()))
            .expect("uploads dir should exist");
        let archive_path =
            tmp_dir.join("import-00000000-0000-0000-0000-000000000111-incoming.tar.gz");
        write_restore_archive(&archive_path, false);

        let app = build_router(state_with_storage_path(
            storage_root.to_str().expect("utf8 path"),
        ));
        let body = serde_json::json!({
            "user_id": user_id,
            "filename": "import-00000000-0000-0000-0000-000000000111-incoming.tar.gz"
        });
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri("/_internal/candidate-write/restore/import-archive-preflight")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["user_id"], user_id.to_string());
        assert_eq!(
            json["filename"],
            "import-00000000-0000-0000-0000-000000000111-incoming.tar.gz"
        );
        assert_eq!(
            json["upload_file_entries"],
            json!(["uploads/images/hello.txt"])
        );
        assert_eq!(json["upload_stage_would_replace_existing"], true);
        assert_eq!(
            json["rebuild_character_ids"],
            json!(["00000000-0000-0000-0000-000000000456"])
        );

        let _ = fs::remove_dir_all(storage_root);
    }

    #[tokio::test]
    async fn router_stages_import_uploads_through_scoped_tmp_endpoint() {
        let user_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000111").expect("uuid should parse");
        let storage_root =
            std::env::temp_dir().join(format!("blackbox-import-upload-stage-{}", Uuid::new_v4()));
        let tmp_dir = storage_root.join("tmp");
        let uploads_dir = storage_root.join("uploads").join(user_id.to_string());
        fs::create_dir_all(&tmp_dir).expect("tmp dir should exist");
        fs::create_dir_all(&uploads_dir).expect("uploads dir should exist");
        fs::write(uploads_dir.join("old.txt"), b"old upload").expect("old upload should write");
        let archive_path =
            tmp_dir.join("import-00000000-0000-0000-0000-000000000111-incoming.tar.gz");
        write_restore_archive(&archive_path, false);

        let app = build_router(state_with_storage_path(
            storage_root.to_str().expect("utf8 path"),
        ));
        let body = serde_json::json!({
            "user_id": user_id,
            "filename": "import-00000000-0000-0000-0000-000000000111-incoming.tar.gz"
        });
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri("/_internal/candidate-write/restore/import-upload-stage")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["user_id"], user_id.to_string());
        assert_eq!(
            json["filename"],
            "import-00000000-0000-0000-0000-000000000111-incoming.tar.gz"
        );
        assert_eq!(json["staged_files"], json!(["uploads/images/hello.txt"]));
        assert_eq!(json["replaced_existing_uploads"], true);
        assert_eq!(
            fs::read(uploads_dir.join("images/hello.txt")).expect("staged upload should exist"),
            b"hello"
        );
        assert!(!uploads_dir.join("old.txt").exists());

        let _ = fs::remove_dir_all(storage_root);
    }

    #[tokio::test]
    async fn router_scopes_restore_upload_stage_scratch_dirs_by_archive_filename() {
        let user_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000111").expect("uuid should parse");
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-restore-upload-stage-filename-scope-{}",
            Uuid::new_v4()
        ));
        let backup_dir = storage_root.join("backups").join(user_id.to_string());
        let uploads_dir = storage_root.join("uploads").join(user_id.to_string());
        fs::create_dir_all(&backup_dir).expect("backup dir should exist");
        fs::create_dir_all(&uploads_dir).expect("uploads dir should exist");
        fs::write(uploads_dir.join("old.txt"), b"old upload").expect("old upload should write");
        let filename = "2026-04-17.tar.gz";
        let archive_path = backup_dir.join(filename);
        write_restore_archive(&archive_path, true);

        let stale_other_stage = storage_root
            .join("uploads")
            .join(format!(".restore-stage-{user_id}-2026-04-16.tar.gz"));
        let stale_other_backup = storage_root
            .join("uploads")
            .join(format!(".restore-backup-{user_id}-2026-04-16.tar.gz"));
        fs::create_dir_all(&stale_other_stage).expect("stale stage dir should exist");
        fs::write(stale_other_stage.join("sentinel.txt"), b"other stage")
            .expect("stale stage sentinel should write");
        fs::create_dir_all(&stale_other_backup).expect("stale backup dir should exist");
        fs::write(stale_other_backup.join("sentinel.txt"), b"other backup")
            .expect("stale backup sentinel should write");

        let app = build_router(state_with_storage_path(
            storage_root.to_str().expect("utf8 path"),
        ));
        let body = serde_json::json!({
            "user_id": user_id,
            "filename": filename
        });
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri("/_internal/candidate-write/restore/upload-stage")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        assert!(
            stale_other_stage.join("sentinel.txt").exists(),
            "staging one archive must not clear another archive's scratch stage dir"
        );
        assert!(
            stale_other_backup.join("sentinel.txt").exists(),
            "staging one archive must not clear another archive's scratch backup dir"
        );

        let _ = fs::remove_dir_all(storage_root);
    }

    #[tokio::test]
    async fn router_rejects_restore_upload_stage_unsafe_upload_path_without_replacing_existing_uploads()
     {
        let user_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000111").expect("uuid should parse");
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-restore-upload-stage-unsafe-{}",
            Uuid::new_v4()
        ));
        let backup_dir = storage_root.join("backups").join(user_id.to_string());
        let uploads_dir = storage_root.join("uploads").join(user_id.to_string());
        let filename = "2026-04-16.tar.gz";
        let stage_dir = storage_root
            .join("uploads")
            .join(format!(".restore-stage-{user_id}-{filename}"));
        let backup_uploads_dir = storage_root
            .join("uploads")
            .join(format!(".restore-backup-{user_id}-{filename}"));
        fs::create_dir_all(&backup_dir).expect("backup dir should exist");
        fs::create_dir_all(&uploads_dir).expect("uploads dir should exist");
        fs::write(uploads_dir.join("old.txt"), b"old upload").expect("old upload should write");
        let archive_path = backup_dir.join(filename);
        write_restore_archive(&archive_path, true);

        let app = build_router(state_with_storage_path(
            storage_root.to_str().expect("utf8 path"),
        ));
        let body = serde_json::json!({
            "user_id": user_id,
            "filename": filename
        });
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri("/_internal/candidate-write/restore/upload-stage")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json["error"],
            "unsafe restore upload archive path: uploads\\..\\escape.txt"
        );
        assert_eq!(
            fs::read(uploads_dir.join("old.txt")).expect("old upload should survive"),
            b"old upload"
        );
        assert!(!stage_dir.exists());
        assert!(!backup_uploads_dir.exists());

        let _ = fs::remove_dir_all(storage_root);
    }

    #[tokio::test]
    async fn router_preflights_restore_closeout_plan_without_mutating_rows() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let user_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000111").expect("uuid should parse");
        let job_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000222").expect("uuid should parse");
        let body = serde_json::json!({
            "user_id": user_id,
            "job_id": job_id,
            "result": {
                "status": "ok",
                "message": "Restore completed successfully",
                "queued_rebuild_jobs": [{"character_id": "c", "job_id": "j"}]
            }
        });
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri("/_internal/candidate-write/restore/closeout-plan")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["user_id"], user_id.to_string());
        assert_eq!(json["job_id"], job_id.to_string());
        assert_eq!(json["user_status_during_execution"], "restoring");
        assert_eq!(json["user_status_after_closeout"], "active");
        assert_eq!(json["job_closeout"]["job_status"], "completed");
        assert_eq!(json["job_closeout"]["error_message"], Value::Null);
        assert_eq!(
            json["job_closeout"]["job_result"]["message"],
            "Restore completed successfully"
        );
    }

    #[tokio::test]
    async fn router_previews_cleanup_retention_candidates_without_deleting() {
        let user_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000111").expect("uuid should parse");
        let other_user_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000222").expect("uuid should parse");
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-cleanup-retention-preview-{}",
            Uuid::new_v4()
        ));
        let backups_dir = storage_root.join("backups").join(user_id.to_string());
        let other_backups_dir = storage_root.join("backups").join(other_user_id.to_string());
        fs::create_dir_all(&backups_dir).expect("backup dir should exist");
        fs::create_dir_all(&other_backups_dir).expect("other backup dir should exist");

        for day in 1..=4 {
            fs::write(
                backups_dir.join(format!("2026-04-{day:02}.tar.gz")),
                format!("backup-{day}"),
            )
            .expect("backup archive should write");
        }
        fs::write(backups_dir.join("ignore.txt"), b"ignore").expect("ignored file should write");
        fs::write(other_backups_dir.join("2026-04-01.tar.gz"), b"other")
            .expect("other backup should write");

        let app = build_router({
            let mut state = state_with_storage_path(storage_root.to_str().expect("utf8 path"));
            state.candidate_write = Some(Arc::new(StubCandidateWritePort));
            state
        });
        let body = serde_json::json!({
            "user_id": user_id,
            "artifact_class": "backup",
            "keep": 2,
        });
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_RETENTION_PREVIEW_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["artifact_class"], "backup");
        assert_eq!(json["owner_user_id"], user_id.to_string());
        assert_eq!(json["keep"], 2);
        assert_eq!(json["retained_count"], 2);
        assert_eq!(json["removal_count"], 2);
        assert_eq!(json["ignored_non_archive_count"], 1);
        assert_eq!(json["preview_only"], true);
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line should be string")
                .contains("does not delete files")
        );
        assert_eq!(
            json["removal_candidates"]
                .as_array()
                .expect("removals should be array")
                .iter()
                .map(|candidate| candidate["filename"]
                    .as_str()
                    .expect("filename should be string")
                    .to_string())
                .collect::<Vec<_>>(),
            vec!["2026-04-01.tar.gz", "2026-04-02.tar.gz"]
        );

        for day in 1..=4 {
            assert!(
                backups_dir
                    .join(format!("2026-04-{day:02}.tar.gz"))
                    .exists(),
                "preview must not delete backup day {day}"
            );
        }
        assert!(backups_dir.join("ignore.txt").exists());
        assert!(other_backups_dir.join("2026-04-01.tar.gz").exists());

        let _ = fs::remove_dir_all(storage_root);
    }

    #[tokio::test]
    async fn router_previews_restore_and_generated_image_cleanup_retention_candidates() {
        let user_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000111").expect("uuid should parse");
        let other_user_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000222").expect("uuid should parse");
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-cleanup-retention-new-classes-{}",
            Uuid::new_v4()
        ));
        let uploads_root = storage_root.join("uploads");
        fs::create_dir_all(&uploads_root).expect("uploads root should exist");
        let stale_stage = uploads_root.join(format!(".restore-stage-{user_id}-2026-04-01.tar.gz"));
        let fresh_backup =
            uploads_root.join(format!(".restore-backup-{user_id}-2026-04-02.tar.gz"));
        let other_stage =
            uploads_root.join(format!(".restore-stage-{other_user_id}-2026-04-01.tar.gz"));
        for dir in [&stale_stage, &fresh_backup, &other_stage] {
            fs::create_dir_all(dir).expect("restore scratch dir should exist");
            fs::write(dir.join("sentinel.txt"), b"sentinel").expect("sentinel should write");
            std::thread::sleep(std::time::Duration::from_millis(5));
        }
        let generated_dir = uploads_root
            .join(user_id.to_string())
            .join("2026")
            .join("05");
        let other_generated_dir = uploads_root
            .join(other_user_id.to_string())
            .join("2026")
            .join("05");
        fs::create_dir_all(&generated_dir).expect("generated dir should exist");
        fs::create_dir_all(&other_generated_dir).expect("other generated dir should exist");
        fs::write(generated_dir.join("11111111_generated_old.png"), b"old")
            .expect("old generated image should write");
        std::thread::sleep(std::time::Duration::from_millis(5));
        fs::write(generated_dir.join("22222222_generated_new.webp"), b"new")
            .expect("new generated image should write");
        fs::write(generated_dir.join("33333333_plain.png"), b"plain")
            .expect("plain image should write");
        fs::write(
            other_generated_dir.join("44444444_generated_other.png"),
            b"other",
        )
        .expect("other generated image should write");

        let app = build_router({
            let mut state = state_with_storage_path(storage_root.to_str().expect("utf8 path"));
            state.candidate_write = Some(Arc::new(StubCandidateWritePort));
            state
        });

        let restore_response = app
            .clone()
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_RETENTION_PREVIEW_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::json!({
                            "user_id": user_id,
                            "artifact_class": "restore_artifact",
                            "keep": 1,
                        })
                        .to_string(),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(restore_response.status(), StatusCode::OK);
        let restore_json: Value = serde_json::from_slice(
            &to_bytes(restore_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(restore_json["artifact_class"], "restore_artifact");
        assert_eq!(restore_json["owner_user_id"], user_id.to_string());
        assert_eq!(restore_json["removal_count"], 1);
        assert_eq!(
            restore_json["removal_candidates"][0]["filename"],
            stale_stage
                .file_name()
                .and_then(|name| name.to_str())
                .expect("filename")
        );
        assert!(
            restore_json["stop_line"]
                .as_str()
                .expect("stop line should be string")
                .contains("restore staging")
        );

        let generated_response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_RETENTION_PREVIEW_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::json!({
                            "user_id": user_id,
                            "artifact_class": "upload_media_generated_image",
                            "keep": 1,
                        })
                        .to_string(),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(generated_response.status(), StatusCode::OK);
        let generated_json: Value = serde_json::from_slice(
            &to_bytes(generated_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            generated_json["artifact_class"],
            "upload_media_generated_image"
        );
        assert_eq!(generated_json["owner_user_id"], user_id.to_string());
        assert_eq!(generated_json["removal_count"], 1);
        assert_eq!(
            generated_json["removal_candidates"][0]["filename"],
            "11111111_generated_old.png"
        );
        assert!(stale_stage.exists(), "preview must not delete restore dirs");
        assert!(
            generated_dir.join("11111111_generated_old.png").exists(),
            "preview must not delete generated images"
        );
        assert!(
            other_stage.exists()
                && other_generated_dir
                    .join("44444444_generated_other.png")
                    .exists(),
            "preview must not include or delete another user's candidates"
        );

        let _ = fs::remove_dir_all(storage_root);
    }

    #[tokio::test]
    async fn router_rejects_cleanup_retention_preview_nil_user() {
        let app = build_router({
            let mut state = AppState::test_stub(RuntimeMode::ReadOnlyParity);
            state.candidate_write = Some(Arc::new(StubCandidateWritePort));
            state
        });
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000000",
            "artifact_class": "export",
        });
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_RETENTION_PREVIEW_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json["error"],
            "invalid input: cleanup artifact user_id cannot be nil"
        );
    }

    #[tokio::test]
    async fn router_executes_cleanup_retention_candidates_with_candidate_write_gate() {
        let user_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000111").expect("uuid should parse");
        let other_user_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000222").expect("uuid should parse");
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-cleanup-retention-execute-{}",
            Uuid::new_v4()
        ));
        let backups_dir = storage_root.join("backups").join(user_id.to_string());
        let other_backups_dir = storage_root.join("backups").join(other_user_id.to_string());
        fs::create_dir_all(&backups_dir).expect("backup dir should exist");
        fs::create_dir_all(&other_backups_dir).expect("other backup dir should exist");

        for day in 1..=4 {
            fs::write(
                backups_dir.join(format!("2026-04-{day:02}.tar.gz")),
                format!("backup-{day}"),
            )
            .expect("backup archive should write");
        }
        fs::write(backups_dir.join("ignore.txt"), b"ignore").expect("ignored file should write");
        fs::write(other_backups_dir.join("2026-04-01.tar.gz"), b"other")
            .expect("other backup should write");

        let app = build_router({
            let mut state = state_with_storage_path(storage_root.to_str().expect("utf8 path"));
            state.ownership_mode = RuntimeMode::CandidateWrite;
            state.candidate_write = Some(Arc::new(StubCandidateWritePort));
            state
        });
        let body = serde_json::json!({
            "user_id": user_id,
            "artifact_class": "backup",
            "keep": 2,
        });
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_RETENTION_EXECUTE_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["artifact_class"], "backup");
        assert_eq!(json["owner_user_id"], user_id.to_string());
        assert_eq!(json["keep"], 2);
        assert_eq!(json["removed_count"], 2);
        assert_eq!(json["skipped_count"], 0);
        assert_eq!(json["ignored_non_archive_count"], 1);
        assert_eq!(json["retained_count"], 2);
        assert_eq!(json["cleanup"]["removed_count"], 2);
        assert_eq!(json["cleanup"]["skipped_count"], 0);
        assert_eq!(
            json["removed_candidates"]
                .as_array()
                .expect("removed candidates should be array")
                .iter()
                .map(|candidate| candidate["filename"]
                    .as_str()
                    .expect("filename should be string")
                    .to_string())
                .collect::<Vec<_>>(),
            vec!["2026-04-01.tar.gz", "2026-04-02.tar.gz"]
        );
        assert_eq!(
            json["retained_candidates"]
                .as_array()
                .expect("retained candidates should be array")
                .iter()
                .map(|candidate| candidate["filename"]
                    .as_str()
                    .expect("filename should be string")
                    .to_string())
                .collect::<Vec<_>>(),
            vec!["2026-04-03.tar.gz", "2026-04-04.tar.gz"]
        );
        assert_eq!(json["skipped_candidates"], serde_json::json!([]));
        assert_eq!(json["skipped_candidate_reasons"], serde_json::json!([]));
        assert_eq!(json["executed"], true);
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line should be string")
                .contains("does not disable Python cleanup")
        );

        assert!(!backups_dir.join("2026-04-01.tar.gz").exists());
        assert!(!backups_dir.join("2026-04-02.tar.gz").exists());
        assert!(backups_dir.join("2026-04-03.tar.gz").exists());
        assert!(backups_dir.join("2026-04-04.tar.gz").exists());
        assert!(backups_dir.join("ignore.txt").exists());
        assert!(other_backups_dir.join("2026-04-01.tar.gz").exists());

        let _ = fs::remove_dir_all(storage_root);
    }

    #[tokio::test]
    async fn router_executes_restore_and_generated_image_cleanup_retention_candidates_with_gate() {
        let user_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000111").expect("uuid should parse");
        let other_user_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000222").expect("uuid should parse");
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-cleanup-retention-new-classes-execute-{}",
            Uuid::new_v4()
        ));
        let uploads_root = storage_root.join("uploads");
        fs::create_dir_all(&uploads_root).expect("uploads root should exist");
        let stale_stage = uploads_root.join(format!(".restore-stage-{user_id}-2026-04-01.tar.gz"));
        let fresh_backup =
            uploads_root.join(format!(".restore-backup-{user_id}-2026-04-02.tar.gz"));
        let other_stage =
            uploads_root.join(format!(".restore-stage-{other_user_id}-2026-04-01.tar.gz"));
        for dir in [&stale_stage, &fresh_backup, &other_stage] {
            fs::create_dir_all(dir).expect("restore scratch dir should exist");
            fs::write(dir.join("sentinel.txt"), b"sentinel").expect("sentinel should write");
            std::thread::sleep(std::time::Duration::from_millis(5));
        }
        let generated_dir = uploads_root
            .join(user_id.to_string())
            .join("2026")
            .join("05");
        let other_generated_dir = uploads_root
            .join(other_user_id.to_string())
            .join("2026")
            .join("05");
        fs::create_dir_all(&generated_dir).expect("generated dir should exist");
        fs::create_dir_all(&other_generated_dir).expect("other generated dir should exist");
        fs::write(generated_dir.join("11111111_generated_old.png"), b"old")
            .expect("old generated image should write");
        std::thread::sleep(std::time::Duration::from_millis(5));
        fs::write(generated_dir.join("22222222_generated_new.webp"), b"new")
            .expect("new generated image should write");
        fs::write(generated_dir.join("33333333_plain.png"), b"plain")
            .expect("plain image should write");
        fs::write(
            other_generated_dir.join("44444444_generated_other.png"),
            b"other",
        )
        .expect("other generated image should write");

        let app = build_router({
            let mut state = state_with_storage_path(storage_root.to_str().expect("utf8 path"));
            state.ownership_mode = RuntimeMode::CandidateWrite;
            state.candidate_write = Some(Arc::new(StubCandidateWritePort));
            state
        });

        let restore_response = app
            .clone()
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_RETENTION_EXECUTE_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::json!({
                            "user_id": user_id,
                            "artifact_class": "restore_artifact",
                            "keep": 1,
                        })
                        .to_string(),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(restore_response.status(), StatusCode::OK);
        let restore_json: Value = serde_json::from_slice(
            &to_bytes(restore_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(restore_json["artifact_class"], "restore_artifact");
        assert_eq!(restore_json["removed_count"], 1);
        assert_eq!(restore_json["skipped_count"], 0);
        assert!(!stale_stage.exists());
        assert!(fresh_backup.exists());
        assert!(other_stage.exists());

        let generated_response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_RETENTION_EXECUTE_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::json!({
                            "user_id": user_id,
                            "artifact_class": "upload_media_generated_image",
                            "keep": 1,
                        })
                        .to_string(),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(generated_response.status(), StatusCode::OK);
        let generated_json: Value = serde_json::from_slice(
            &to_bytes(generated_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            generated_json["artifact_class"],
            "upload_media_generated_image"
        );
        assert_eq!(generated_json["removed_count"], 1);
        assert_eq!(generated_json["skipped_count"], 0);
        assert!(!generated_dir.join("11111111_generated_old.png").exists());
        assert!(generated_dir.join("22222222_generated_new.webp").exists());
        assert!(generated_dir.join("33333333_plain.png").exists());
        assert!(
            other_generated_dir
                .join("44444444_generated_other.png")
                .exists()
        );

        let _ = fs::remove_dir_all(storage_root);
    }

    #[tokio::test]
    async fn router_drills_cleanup_quarantine_rollback_with_candidate_write_gate() {
        let user_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000111").expect("uuid should parse");
        let other_user_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000222").expect("uuid should parse");
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-cleanup-quarantine-rollback-route-{}",
            Uuid::new_v4()
        ));
        let backups_dir = storage_root.join("backups").join(user_id.to_string());
        let other_backups_dir = storage_root.join("backups").join(other_user_id.to_string());
        fs::create_dir_all(&backups_dir).expect("backup dir should exist");
        fs::create_dir_all(&other_backups_dir).expect("other backup dir should exist");

        for day in 1..=3 {
            fs::write(
                backups_dir.join(format!("2026-04-{day:02}.tar.gz")),
                format!("backup-{day}"),
            )
            .expect("backup archive should write");
        }
        fs::write(backups_dir.join("ignore.txt"), b"ignore").expect("ignored file should write");
        fs::write(other_backups_dir.join("2026-04-01.tar.gz"), b"other")
            .expect("other backup should write");

        let quarantine_target = storage_root
            .join(".cleanup-quarantine")
            .join(user_id.to_string())
            .join("backup")
            .join("2026-04-01.tar.gz");
        let app = build_router({
            let mut state = state_with_storage_path(storage_root.to_str().expect("utf8 path"));
            state.ownership_mode = RuntimeMode::CandidateWrite;
            state.candidate_write = Some(Arc::new(StubCandidateWritePort));
            state
        });
        let body = serde_json::json!({
            "user_id": user_id,
            "artifact_class": "backup",
            "keep": 2,
        });
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_QUARANTINE_ROLLBACK_DRILL_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["artifact_class"], "backup");
        assert_eq!(json["owner_user_id"], user_id.to_string());
        assert_eq!(json["keep"], 2);
        assert_eq!(json["rollback_drill_ready"], true);
        assert_eq!(json["quarantined_count"], 1);
        assert_eq!(json["restored_count"], 1);
        assert_eq!(json["skipped_count"], 0);
        assert_eq!(json["retained_count"], 2);
        assert_eq!(json["ignored_non_archive_count"], 1);
        assert_eq!(json["executed"], true);
        assert_eq!(json["old_python_cleaner_disabled"], false);
        assert_eq!(json["cleanup_handoff"], false);
        assert_eq!(json["storage_artifact_handoff"], false);
        assert_eq!(json["broad_api_cutover"], false);
        assert_eq!(json["phase5_decommission"], false);
        assert_eq!(json["python_retirement"], false);
        let stop_line = json["stop_line"]
            .as_str()
            .expect("stop line should be string");
        for expected_non_claim in [
            "does not disable Python cleanup",
            "old-cleaner disablement",
            "cleanup handoff",
            "storage/artifact handoff",
            "broad /api cutover",
            "Phase 5 decommission",
            "Python retirement",
        ] {
            assert!(
                stop_line.contains(expected_non_claim),
                "stop line should preserve non-claim: {expected_non_claim}"
            );
        }
        assert_eq!(
            json["quarantined_candidates"][0]["original"]["filename"],
            "2026-04-01.tar.gz"
        );
        assert_eq!(
            json["restored_candidates"][0]["filename"],
            "2026-04-01.tar.gz"
        );

        assert!(
            backups_dir.join("2026-04-01.tar.gz").exists(),
            "rollback drill should restore the stale candidate"
        );
        assert!(backups_dir.join("2026-04-02.tar.gz").exists());
        assert!(backups_dir.join("2026-04-03.tar.gz").exists());
        assert!(backups_dir.join("ignore.txt").exists());
        assert!(
            !quarantine_target.exists(),
            "quarantine copy should be restored"
        );
        assert!(other_backups_dir.join("2026-04-01.tar.gz").exists());

        let _ = fs::remove_dir_all(storage_root);
    }

    #[tokio::test]
    async fn router_drills_cleanup_quarantine_rollback_for_exports() {
        let user_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000111").expect("uuid should parse");
        let other_user_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000222").expect("uuid should parse");
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-cleanup-quarantine-export-route-{}",
            Uuid::new_v4()
        ));
        let exports_dir = storage_root.join("exports").join(user_id.to_string());
        let other_exports_dir = storage_root.join("exports").join(other_user_id.to_string());
        fs::create_dir_all(&exports_dir).expect("export dir should exist");
        fs::create_dir_all(&other_exports_dir).expect("other export dir should exist");

        let export_job_ids = (1..=3)
            .map(|idx| format!("00000000-0000-0000-0000-{idx:012}"))
            .collect::<Vec<_>>();
        for job_id in &export_job_ids {
            fs::write(
                exports_dir.join(format!("{job_id}.tar.gz")),
                format!("export-{job_id}"),
            )
            .expect("export archive should write");
            std::thread::sleep(std::time::Duration::from_millis(5));
        }
        fs::write(exports_dir.join("ignore.txt"), b"ignore").expect("ignored file should write");
        fs::write(
            exports_dir.join("2026-04-01.tar.gz"),
            b"legacy dated export",
        )
        .expect("legacy dated export should write");
        fs::write(
            other_exports_dir.join("00000000-0000-0000-0000-000000000001.tar.gz"),
            b"other",
        )
        .expect("other export should write");

        let quarantined_filename = format!("{}.tar.gz", export_job_ids[0]);
        let quarantine_target = storage_root
            .join(".cleanup-quarantine")
            .join(user_id.to_string())
            .join("export")
            .join(&quarantined_filename);
        let app = build_router({
            let mut state = state_with_storage_path(storage_root.to_str().expect("utf8 path"));
            state.ownership_mode = RuntimeMode::CandidateWrite;
            state.candidate_write = Some(Arc::new(StubCandidateWritePort));
            state
        });
        let body = serde_json::json!({
            "user_id": user_id,
            "artifact_class": "export",
            "keep": 2,
        });
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_QUARANTINE_ROLLBACK_DRILL_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["artifact_class"], "export");
        assert_eq!(json["owner_user_id"], user_id.to_string());
        assert_eq!(json["keep"], 2);
        assert_eq!(json["rollback_drill_ready"], true);
        assert_eq!(json["quarantined_count"], 1);
        assert_eq!(json["restored_count"], 1);
        assert_eq!(json["skipped_count"], 0);
        assert_eq!(json["retained_count"], 2);
        assert_eq!(json["ignored_non_archive_count"], 2);
        assert_eq!(json["executed"], true);
        assert_eq!(json["old_python_cleaner_disabled"], false);
        assert_eq!(json["cleanup_handoff"], false);
        assert_eq!(json["storage_artifact_handoff"], false);
        assert_eq!(json["broad_api_cutover"], false);
        assert_eq!(json["phase5_decommission"], false);
        assert_eq!(json["python_retirement"], false);
        let stop_line = json["stop_line"]
            .as_str()
            .expect("stop line should be string");
        for expected_non_claim in [
            "does not disable Python cleanup",
            "old-cleaner disablement",
            "cleanup handoff",
            "storage/artifact handoff",
            "broad /api cutover",
            "Phase 5 decommission",
            "Python retirement",
        ] {
            assert!(
                stop_line.contains(expected_non_claim),
                "stop line should preserve non-claim: {expected_non_claim}"
            );
        }
        assert_eq!(
            json["quarantined_candidates"][0]["original"]["filename"],
            quarantined_filename
        );
        assert_eq!(
            json["restored_candidates"][0]["filename"],
            quarantined_filename
        );

        assert!(
            exports_dir.join(&quarantined_filename).exists(),
            "rollback drill should restore the stale export candidate"
        );
        assert!(
            exports_dir
                .join(format!("{}.tar.gz", export_job_ids[1]))
                .exists()
        );
        assert!(
            exports_dir
                .join(format!("{}.tar.gz", export_job_ids[2]))
                .exists()
        );
        assert!(exports_dir.join("ignore.txt").exists());
        assert!(exports_dir.join("2026-04-01.tar.gz").exists());
        assert!(
            !quarantine_target.exists(),
            "quarantine copy should be restored"
        );
        assert!(
            other_exports_dir
                .join("00000000-0000-0000-0000-000000000001.tar.gz")
                .exists()
        );

        let _ = fs::remove_dir_all(storage_root);
    }

    #[tokio::test]
    async fn router_drills_cleanup_quarantine_rollback_for_restore_artifacts() {
        let user_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000111").expect("uuid should parse");
        let other_user_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000222").expect("uuid should parse");
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-cleanup-quarantine-restore-route-{}",
            Uuid::new_v4()
        ));
        let uploads_dir = storage_root.join("uploads");
        fs::create_dir_all(&uploads_dir).expect("uploads dir should exist");
        let stale_stage = uploads_dir.join(format!(".restore-stage-{user_id}-2026-04-01.tar.gz"));
        let fresh_backup = uploads_dir.join(format!(".restore-backup-{user_id}-2026-04-02.tar.gz"));
        let other_stage =
            uploads_dir.join(format!(".restore-stage-{other_user_id}-2026-04-01.tar.gz"));
        for (dir, payload) in [
            (&stale_stage, b"stale" as &[u8]),
            (&fresh_backup, b"fresh" as &[u8]),
            (&other_stage, b"other" as &[u8]),
        ] {
            fs::create_dir_all(dir).expect("restore stage dir should exist");
            fs::write(dir.join("payload.txt"), payload).expect("restore payload should write");
            std::thread::sleep(std::time::Duration::from_millis(5));
        }
        fs::write(
            uploads_dir.join(format!(".restore-stage-{user_id}-not-a-dir.tar.gz")),
            b"not a directory",
        )
        .expect("ignored restore-like file should write");

        let quarantine_target = storage_root
            .join(".cleanup-quarantine")
            .join(user_id.to_string())
            .join("restore_artifact")
            .join(stale_stage.file_name().expect("filename"));
        let app = build_router({
            let mut state = state_with_storage_path(storage_root.to_str().expect("utf8 path"));
            state.ownership_mode = RuntimeMode::CandidateWrite;
            state.candidate_write = Some(Arc::new(StubCandidateWritePort));
            state
        });
        let body = serde_json::json!({
            "user_id": user_id,
            "artifact_class": "restore_artifact",
            "keep": 1,
        });
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_QUARANTINE_ROLLBACK_DRILL_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["artifact_class"], "restore_artifact");
        assert_eq!(json["owner_user_id"], user_id.to_string());
        assert_eq!(json["keep"], 1);
        assert_eq!(json["rollback_drill_ready"], true);
        assert_eq!(json["quarantined_count"], 1);
        assert_eq!(json["restored_count"], 1);
        assert_eq!(json["skipped_count"], 0);
        assert_eq!(json["retained_count"], 1);
        assert_eq!(json["ignored_non_archive_count"], 2);
        assert_eq!(json["old_python_cleaner_disabled"], false);
        assert_eq!(json["cleanup_handoff"], false);
        assert_eq!(json["storage_artifact_handoff"], false);
        assert_eq!(json["broad_api_cutover"], false);
        assert_eq!(json["phase5_decommission"], false);
        assert_eq!(json["python_retirement"], false);
        assert_eq!(
            json["quarantined_candidates"][0]["original"]["filename"],
            stale_stage
                .file_name()
                .expect("filename")
                .to_string_lossy()
                .to_string()
        );
        assert_eq!(
            json["restored_candidates"][0]["filename"],
            stale_stage
                .file_name()
                .expect("filename")
                .to_string_lossy()
                .to_string()
        );
        let stop_line = json["stop_line"]
            .as_str()
            .expect("stop line should be string");
        for expected_non_claim in [
            "does not disable Python cleanup",
            "old-cleaner disablement",
            "cleanup handoff",
            "storage/artifact handoff",
            "broad /api cutover",
            "Phase 5 decommission",
            "Python retirement",
        ] {
            assert!(
                stop_line.contains(expected_non_claim),
                "stop line should preserve non-claim: {expected_non_claim}"
            );
        }

        assert!(
            stale_stage.join("payload.txt").exists(),
            "rollback drill should restore the stale restore stage directory"
        );
        assert!(fresh_backup.join("payload.txt").exists());
        assert!(other_stage.join("payload.txt").exists());
        assert!(
            !quarantine_target.exists(),
            "quarantine copy should be restored"
        );

        let _ = fs::remove_dir_all(storage_root);
    }

    #[tokio::test]
    async fn router_drills_cleanup_quarantine_rollback_for_generated_images() {
        let user_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000111").expect("uuid should parse");
        let other_user_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000222").expect("uuid should parse");
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-cleanup-quarantine-generated-route-{}",
            Uuid::new_v4()
        ));
        let generated_dir = storage_root
            .join("uploads")
            .join(user_id.to_string())
            .join("2026")
            .join("04");
        let other_generated_dir = storage_root
            .join("uploads")
            .join(other_user_id.to_string())
            .join("2026")
            .join("04");
        fs::create_dir_all(&generated_dir).expect("generated dir should exist");
        fs::create_dir_all(&other_generated_dir).expect("other generated dir should exist");
        let stale_generated = generated_dir.join("11111111_generated_old.png");
        let fresh_generated = generated_dir.join("22222222_generated_new.webp");
        let plain_upload = generated_dir.join("33333333_plain.png");
        let other_generated = other_generated_dir.join("44444444_generated_other.png");
        fs::write(&stale_generated, b"stale").expect("stale generated image should write");
        std::thread::sleep(std::time::Duration::from_millis(5));
        fs::write(&fresh_generated, b"fresh").expect("fresh generated image should write");
        fs::write(&plain_upload, b"plain").expect("plain upload should write");
        fs::write(&other_generated, b"other").expect("other generated image should write");

        let quarantine_target = storage_root
            .join(".cleanup-quarantine")
            .join(user_id.to_string())
            .join("upload_media_generated_image")
            .join("2026")
            .join("04")
            .join("11111111_generated_old.png");
        let app = build_router({
            let mut state = state_with_storage_path(storage_root.to_str().expect("utf8 path"));
            state.ownership_mode = RuntimeMode::CandidateWrite;
            state.candidate_write = Some(Arc::new(StubCandidateWritePort));
            state
        });
        let body = serde_json::json!({
            "user_id": user_id,
            "artifact_class": "upload_media_generated_image",
            "keep": 1,
        });
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_QUARANTINE_ROLLBACK_DRILL_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["artifact_class"], "upload_media_generated_image");
        assert_eq!(json["owner_user_id"], user_id.to_string());
        assert_eq!(json["keep"], 1);
        assert_eq!(json["rollback_drill_ready"], true);
        assert_eq!(json["quarantined_count"], 1);
        assert_eq!(json["restored_count"], 1);
        assert_eq!(json["skipped_count"], 0);
        assert_eq!(json["retained_count"], 1);
        assert_eq!(json["ignored_non_archive_count"], 1);
        assert_eq!(json["old_python_cleaner_disabled"], false);
        assert_eq!(json["cleanup_handoff"], false);
        assert_eq!(json["storage_artifact_handoff"], false);
        assert_eq!(json["broad_api_cutover"], false);
        assert_eq!(json["phase5_decommission"], false);
        assert_eq!(json["python_retirement"], false);
        assert_eq!(
            json["quarantined_candidates"][0]["original"]["filename"],
            "11111111_generated_old.png"
        );
        assert_eq!(
            json["restored_candidates"][0]["filename"],
            "11111111_generated_old.png"
        );
        let stop_line = json["stop_line"]
            .as_str()
            .expect("stop line should be string");
        for expected_non_claim in [
            "does not disable Python cleanup",
            "old-cleaner disablement",
            "cleanup handoff",
            "storage/artifact handoff",
            "broad /api cutover",
            "Phase 5 decommission",
            "Python retirement",
        ] {
            assert!(
                stop_line.contains(expected_non_claim),
                "stop line should preserve non-claim: {expected_non_claim}"
            );
        }

        assert!(
            stale_generated.exists(),
            "rollback drill should restore the stale generated image"
        );
        assert!(fresh_generated.exists());
        assert!(plain_upload.exists());
        assert!(other_generated.exists());
        assert!(
            !quarantine_target.exists(),
            "quarantine copy should be restored"
        );

        let _ = fs::remove_dir_all(storage_root);
    }

    #[tokio::test]
    async fn router_rejects_cleanup_quarantine_rollback_drill_outside_candidate_write_mode() {
        let user_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000111").expect("uuid should parse");
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-cleanup-quarantine-rollback-gate-{}",
            Uuid::new_v4()
        ));
        let backups_dir = storage_root.join("backups").join(user_id.to_string());
        fs::create_dir_all(&backups_dir).expect("backup dir should exist");
        fs::write(backups_dir.join("2026-04-01.tar.gz"), b"stale")
            .expect("backup archive should write");

        let app = build_router({
            let mut state = state_with_storage_path(storage_root.to_str().expect("utf8 path"));
            state.candidate_write = Some(Arc::new(StubCandidateWritePort));
            state
        });
        let body = serde_json::json!({
            "user_id": user_id,
            "artifact_class": "backup",
            "keep": 0,
        });
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_QUARANTINE_ROLLBACK_DRILL_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::CONFLICT);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert!(
            json["error"]
                .as_str()
                .expect("error should be string")
                .contains(
                    "cleanup quarantine rollback drill is only exposed in candidate_write mode"
                )
        );
        assert!(
            backups_dir.join("2026-04-01.tar.gz").exists(),
            "ownership gate must not move files"
        );
        assert!(
            !storage_root.join(".cleanup-quarantine").exists(),
            "ownership gate must not create quarantine state"
        );

        let _ = fs::remove_dir_all(storage_root);
    }

    #[tokio::test]
    async fn router_rejects_restore_archive_preflight_unsafe_upload_path() {
        let user_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000111").expect("uuid should parse");
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-restore-preflight-unsafe-{}",
            Uuid::new_v4()
        ));
        let backup_dir = storage_root.join("backups").join(user_id.to_string());
        fs::create_dir_all(&backup_dir).expect("backup dir should exist");
        let archive_path = backup_dir.join("2026-04-16.tar.gz");
        write_restore_archive(&archive_path, true);

        let app = build_router(state_with_storage_path(
            storage_root.to_str().expect("utf8 path"),
        ));
        let body = serde_json::json!({
            "user_id": user_id,
            "filename": "2026-04-16.tar.gz"
        });
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri("/_internal/candidate-write/restore/archive-preflight")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json["error"],
            "unsafe restore upload archive path: uploads\\..\\escape.txt"
        );

        let _ = fs::remove_dir_all(storage_root);
    }

    #[tokio::test]
    async fn router_rejects_restore_archive_preflight_duplicate_upload_path() {
        let user_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000111").expect("uuid should parse");
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-restore-preflight-duplicate-{}",
            Uuid::new_v4()
        ));
        let backup_dir = storage_root.join("backups").join(user_id.to_string());
        fs::create_dir_all(&backup_dir).expect("backup dir should exist");
        let archive_path = backup_dir.join("2026-04-17.tar.gz");
        write_restore_archive_with_upload_paths(
            &archive_path,
            &["uploads/images/hello.txt", "uploads/images/hello.txt"],
        );

        let app = build_router(state_with_storage_path(
            storage_root.to_str().expect("utf8 path"),
        ));
        let body = serde_json::json!({
            "user_id": user_id,
            "filename": "2026-04-17.tar.gz"
        });
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri("/_internal/candidate-write/restore/archive-preflight")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json["error"],
            "duplicate restore upload archive path: uploads/images/hello.txt"
        );

        let _ = fs::remove_dir_all(storage_root);
    }

    #[tokio::test]
    async fn router_rejects_restore_archive_preflight_invalid_filenames() {
        let user_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000111").expect("uuid should parse");
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-restore-preflight-filename-{}",
            Uuid::new_v4()
        ));
        fs::create_dir_all(storage_root.join("backups").join(user_id.to_string()))
            .expect("backup dir should exist");

        for filename in [
            "",
            "2026-04-16.zip",
            "../escape.tar.gz",
            "nested/escape.tar.gz",
            "nested\\escape.tar.gz",
            " 2026-04-16.tar.gz",
            "2026-04-16.tar.gz ",
        ] {
            let app = build_router(state_with_storage_path(
                storage_root.to_str().expect("utf8 path"),
            ));
            let body = serde_json::json!({
                "user_id": user_id,
                "filename": filename
            });
            let response = app
                .oneshot(
                    authenticated_request_builder()
                        .method(Method::POST)
                        .uri("/_internal/candidate-write/restore/archive-preflight")
                        .header("content-type", "application/json")
                        .body(Body::from(body.to_string()))
                        .expect("request"),
                )
                .await
                .expect("response");
            assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
            let json: Value = serde_json::from_slice(
                &to_bytes(response.into_body(), usize::MAX)
                    .await
                    .expect("body bytes"),
            )
            .expect("json");
            assert_eq!(json["error"], RESTORE_ARCHIVE_FILENAME_BASENAME_ERROR);
        }

        let _ = fs::remove_dir_all(storage_root);
    }

    #[tokio::test]
    async fn router_materializes_internal_restore_backup_not_found_detail() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/backup/restore-error/backup-not-found/materialize")
                    .body(Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({
                "status_code": 404,
                "detail": "Backup not found",
            })
        );
    }

    #[tokio::test]
    async fn router_materializes_internal_backup_job_status_not_found_detail() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/backup/job-status/error/not-found/materialize")
                    .body(Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({
                "status_code": 404,
                "detail": "Async Job not found",
            })
        );
    }

    #[tokio::test]
    async fn router_materializes_internal_import_success_response() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let contract = crate::import_success_contracts().response_contract;
        let body = serde_json::to_string(&ImportSuccessMaterializeRequest {
            job_id: Uuid::parse_str(&contract.job_id).expect("job id should parse"),
            message: contract.message.clone(),
            warnings: contract.warnings.clone(),
        })
        .expect("body should serialize");
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/backup/import-success/materialize")
                    .header("content-type", "application/json")
                    .body(Body::from(body))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json, serde_json::json!(contract));
    }

    #[tokio::test]
    async fn router_rejects_internal_import_success_nil_job_id() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let contract = crate::import_success_contracts().response_contract;
        let body = serde_json::to_string(&ImportSuccessMaterializeRequest {
            job_id: Uuid::nil(),
            message: contract.message.clone(),
            warnings: contract.warnings.clone(),
        })
        .expect("body should serialize");
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/backup/import-success/materialize")
                    .header("content-type", "application/json")
                    .body(Body::from(body))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["error"], "job_id must be non-nil");
    }

    #[tokio::test]
    async fn router_materializes_internal_import_invalid_archive_detail() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/backup/import-error/invalid-archive/materialize")
                    .body(Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({
                "status_code": 400,
                "detail": "File must be a .tar.gz archive",
            })
        );
    }

    #[tokio::test]
    async fn router_materializes_internal_import_archive_too_large_detail() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/backup/import-error/archive-too-large/materialize")
                    .body(Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({
                "status_code": 400,
                "detail": "Archive too large (max 500MB)",
            })
        );
    }

    #[tokio::test]
    async fn router_materializes_internal_export_download_not_ready_detail() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::to_string(&ExportDownloadNotReadyMaterializeRequest {
            status: "pending".to_string(),
        })
        .expect("body should serialize");
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/backup/export-download/not-ready/materialize")
                    .header("content-type", "application/json")
                    .body(Body::from(body))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({
                "status_code": 400,
                "detail": "Export not ready, status: pending",
            })
        );
    }

    #[tokio::test]
    async fn router_materializes_internal_export_download_missing_file_detail() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/backup/export-download/missing-file/materialize")
                    .body(Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({
                "status_code": 404,
                "detail": "Export file not found on disk",
            })
        );
    }

    #[tokio::test]
    async fn router_materializes_internal_media_storage_path() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000123",
            "filename": "some/path/my file (1).jpg"
        });

        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/media/storage-path/materialize")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        let storage_path = json
            .get("storage_path")
            .and_then(Value::as_str)
            .expect("storage_path should be a string");
        assert!(storage_path.starts_with("uploads/00000000-0000-0000-0000-000000000123/"));
        assert!(storage_path.ends_with("_my_file__1_.jpg"));
        assert!(!storage_path.contains("some/path"));
    }

    #[tokio::test]
    async fn router_validates_internal_media_upload_public_route_candidate_without_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000123",
            "filename": "photo.png",
            "storage_path": "uploads/00000000-0000-0000-0000-000000000123/2026/04/1234abcd_photo.png",
            "mime_type": "image/png",
            "allowed_mime_prefixes": ["image/"],
            "file_size": 33,
            "checksum": "abc123",
            "width": 1,
            "height": 2,
            "content_bytes": [137, 80, 78, 71, 13, 10, 26, 10, 0, 0, 0, 13, 73, 72, 68, 82, 0, 0, 0, 1, 0, 0, 0, 2, 8, 2, 0, 0, 0, 0, 0, 0, 0]
        });

        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/media/upload/public-route-candidate/validate")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["public_route_candidate_valid"], true);
    }

    #[tokio::test]
    async fn router_prepares_internal_media_upload_public_route_without_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000123",
            "filename": "some/path/photo.png",
            "mime_type": "image/png",
            "allowed_mime_prefixes": ["image/"],
            "file_size": 33,
            "content_bytes": [137, 80, 78, 71, 13, 10, 26, 10, 0, 0, 0, 13, 73, 72, 68, 82, 0, 0, 0, 1, 0, 0, 0, 2, 8, 2, 0, 0, 0, 0, 0, 0, 0]
        });

        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/media/upload/public-route/prepare")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["public_route_candidate_valid"], true);
        assert_eq!(json["storage_path_materialized"], true);
        assert_eq!(
            json["owner_boundary"],
            "rust prep below Python-owned public upload route"
        );
        assert_eq!(
            json["upload_request"]["user_id"],
            "00000000-0000-0000-0000-000000000123"
        );
        assert_eq!(json["upload_request"]["filename"], "some/path/photo.png");
        assert_eq!(json["upload_request"]["mime_type"], "image/png");
        assert_eq!(
            json["upload_request"]["checksum"],
            "ac5b8090891e5a681e618a0c52fe66db81be8700e77a2cd18df18c3fc10d938b"
        );
        assert_eq!(json["upload_request"]["width"], 1);
        assert_eq!(json["upload_request"]["height"], 2);
        assert!(
            json["upload_request"]["storage_path"]
                .as_str()
                .expect("storage_path")
                .starts_with("uploads/00000000-0000-0000-0000-000000000123/")
        );
        assert!(
            json["upload_request"]["storage_path"]
                .as_str()
                .expect("storage_path")
                .ends_with("_photo.png")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop_line")
                .contains("does not parse multipart bodies")
        );
    }

    #[tokio::test]
    async fn router_rejects_internal_media_upload_public_route_prepare_checksum_drift_without_db_pool()
     {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000123",
            "filename": "photo.png",
            "mime_type": "image/png",
            "allowed_mime_prefixes": ["image/"],
            "file_size": 8,
            "checksum": "abc123",
            "width": 1,
            "height": 2,
            "content_bytes": [137, 80, 78, 71, 13, 10, 26, 10]
        });

        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/media/upload/public-route/prepare")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["error"], "checksum must match content_bytes sha256");
    }

    #[tokio::test]
    async fn router_rejects_internal_media_upload_public_route_candidate_invalid_path_without_db_pool()
     {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000123",
            "filename": "photo.png",
            "storage_path": "uploads/00000000-0000-0000-0000-000000000999/2026/04/photo.png",
            "mime_type": "image/png",
            "allowed_mime_prefixes": ["image/"],
            "file_size": 8,
            "checksum": "abc123",
            "width": 1,
            "height": 2,
            "content_bytes": [137, 80, 78, 71, 13, 10, 26, 10]
        });

        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/media/upload/public-route-candidate/validate")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["error"], "Invalid storage path");
    }

    #[tokio::test]
    async fn router_rejects_internal_media_upload_create_invalid_payload_before_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000123",
            "filename": "evil.EXE",
            "storage_path": "uploads/00000000-0000-0000-0000-000000000123/2026/04/evil.EXE",
            "mime_type": "image/png",
            "allowed_mime_prefixes": ["image/"],
            "file_size": 8,
            "checksum": "abc123",
            "width": 1,
            "height": 2,
            "content_bytes": [137, 80, 78, 71, 13, 10, 26, 10]
        });

        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/media/upload/create")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["error"], "File type not allowed: .exe");
    }

    #[tokio::test]
    async fn router_rejects_internal_media_asset_create_invalid_payload_before_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000123",
            "filename": "photo.png",
            "storage_path": "uploads/00000000-0000-0000-0000-000000000123/2026/04/photo.png",
            "mime_type": "image/png",
            "file_size": 3,
            "checksum": "abc123",
            "width": -1,
            "height": 2
        });

        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/media/asset/create")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["error"], "width must be non-negative");
    }

    #[tokio::test]
    async fn router_rejects_internal_media_asset_create_nil_user_before_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000000",
            "filename": "photo.png",
            "storage_path": "uploads/00000000-0000-0000-0000-000000000123/2026/04/photo.png",
            "mime_type": "image/png",
            "file_size": 3,
            "checksum": "abc123",
            "width": 1,
            "height": 2
        });

        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/media/asset/create")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["error"], "media asset user_id is required");
    }

    #[tokio::test]
    async fn router_rejects_internal_media_asset_delete_invalid_payload_before_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000123",
            "asset_id": "00000000-0000-0000-0000-000000000456",
            "storage_path": "../escape.png"
        });

        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/media/asset/delete")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["error"], "Invalid storage path");
    }

    #[tokio::test]
    async fn router_rejects_internal_media_asset_delete_nil_asset_before_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000123",
            "asset_id": "00000000-0000-0000-0000-000000000000",
            "storage_path": "uploads/00000000-0000-0000-0000-000000000123/2026/04/photo.png"
        });

        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/media/asset/delete")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["error"], "media asset asset_id is required");
    }

    #[tokio::test]
    async fn router_probes_internal_media_file_visibility_without_db_pool() {
        let storage_root =
            std::env::temp_dir().join(format!("blackbox-media-route-probe-{}", Uuid::new_v4()));
        let media_path = storage_root.join("uploads/user/photo.txt");
        fs::create_dir_all(media_path.parent().expect("parent")).expect("parent dirs");
        fs::write(&media_path, b"hello").expect("probe file");
        let app = build_router(state_with_storage_path(
            storage_root.to_str().expect("storage root"),
        ));
        let body = serde_json::json!({
            "storage_path": "uploads/user/photo.txt"
        });

        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/media/file/visibility")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["exists"], true);
        assert_eq!(json["is_file"], true);
        assert_eq!(json["byte_size"], 5);
        fs::remove_dir_all(&storage_root).expect("temp storage root should be removed");
    }

    #[tokio::test]
    async fn router_rejects_internal_media_file_visibility_path_escape() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "storage_path": "../escape.png"
        });

        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/media/file/visibility")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["error"], "Invalid storage path");
    }

    #[tokio::test]
    async fn router_rejects_internal_media_file_write_existing_file_without_overwrite() {
        let storage_root =
            std::env::temp_dir().join(format!("blackbox-media-route-write-{}", Uuid::new_v4()));
        let media_path = storage_root.join("uploads/user/photo.txt");
        fs::create_dir_all(media_path.parent().expect("parent")).expect("parent dirs");
        fs::write(&media_path, b"old").expect("existing file should be written");
        let app = build_router(state_with_storage_path(
            storage_root.to_str().expect("storage root"),
        ));
        let body = serde_json::json!({
            "storage_path": "uploads/user/photo.txt",
            "content_bytes": [110, 101, 119]
        });

        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/media/file/write")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["error"], "Refusing to overwrite existing media file");
        assert_eq!(
            fs::read(&media_path).expect("existing file should survive"),
            b"old"
        );
        fs::remove_dir_all(&storage_root).expect("temp storage root should be removed");
    }

    #[tokio::test]
    async fn router_rejects_internal_media_asset_create_without_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000123",
            "filename": "photo.png",
            "storage_path": "uploads/00000000-0000-0000-0000-000000000123/2026/04/photo.png",
            "mime_type": "image/png",
            "file_size": 3,
            "checksum": "abc123",
            "width": 1,
            "height": 2
        });

        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/media/asset/create")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::INTERNAL_SERVER_ERROR);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["error"], "database pool is not configured");
    }

    #[tokio::test]
    async fn router_rejects_internal_media_asset_delete_without_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000123",
            "asset_id": "00000000-0000-0000-0000-000000000456",
            "storage_path": "uploads/00000000-0000-0000-0000-000000000123/2026/04/photo.png"
        });

        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/media/asset/delete")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::INTERNAL_SERVER_ERROR);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["error"], "database pool is not configured");
    }

    #[tokio::test]
    async fn router_rejects_internal_media_asset_list_without_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000123"
        });

        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/media/asset/list")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::INTERNAL_SERVER_ERROR);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["error"], "database pool is not configured");
    }

    #[tokio::test]
    async fn router_rejects_internal_media_asset_list_nil_user_before_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000000"
        });

        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/media/asset/list")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["error"], "media asset user_id is required");
    }

    #[tokio::test]
    async fn router_rejects_internal_media_asset_lookup_without_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "asset_id": "00000000-0000-0000-0000-000000000456"
        });

        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/media/asset/lookup")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::INTERNAL_SERVER_ERROR);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["error"], "database pool is not configured");
    }

    #[tokio::test]
    async fn router_rejects_internal_media_asset_lookup_nil_asset_before_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "asset_id": "00000000-0000-0000-0000-000000000000"
        });

        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/media/asset/lookup")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["error"], "media asset asset_id is required");
    }

    #[tokio::test]
    async fn router_rejects_internal_media_upload_create_without_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000123",
            "filename": "photo.png",
            "storage_path": "uploads/00000000-0000-0000-0000-000000000123/2026/04/1234abcd_photo.png",
            "mime_type": "image/png",
            "allowed_mime_prefixes": ["image/"],
            "file_size": 33,
            "checksum": "bf67250ccb0e58da9c4210992447f988f9d8e6339a514afc6a46069e9395f834",
            "width": 3,
            "height": 4,
            "content_bytes": [137, 80, 78, 71, 13, 10, 26, 10, 0, 0, 0, 13, 73, 72, 68, 82, 0, 0, 0, 3, 0, 0, 0, 4, 8, 2, 0, 0, 0, 0, 0, 0, 0]
        });

        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/media/upload/create")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::INTERNAL_SERVER_ERROR);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["error"], "database pool is not configured");
    }

    #[tokio::test]
    async fn router_rejects_internal_media_upload_create_dimension_mismatch_before_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000123",
            "filename": "photo.png",
            "storage_path": "uploads/00000000-0000-0000-0000-000000000123/2026/04/1234abcd_photo.png",
            "mime_type": "image/png",
            "allowed_mime_prefixes": ["image/"],
            "file_size": 33,
            "checksum": "bf67250ccb0e58da9c4210992447f988f9d8e6339a514afc6a46069e9395f834",
            "width": 1,
            "height": 2,
            "content_bytes": [137, 80, 78, 71, 13, 10, 26, 10, 0, 0, 0, 13, 73, 72, 68, 82, 0, 0, 0, 3, 0, 0, 0, 4, 8, 2, 0, 0, 0, 0, 0, 0, 0]
        });

        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/media/upload/create")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["error"], "image dimensions must match content_bytes");
    }

    #[tokio::test]
    async fn router_rejects_internal_media_upload_create_unpaired_dimensions_before_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000123",
            "filename": "song.custom",
            "storage_path": "uploads/00000000-0000-0000-0000-000000000123/2026/04/1234abcd_song.custom",
            "mime_type": "audio/x-custom",
            "allowed_mime_prefixes": ["audio/"],
            "file_size": 20,
            "checksum": "8199fe59cc27e20f8d89a32c5ba745b4b995308eab5439a6074c979bf40d7442",
            "width": 1,
            "height": null,
            "content_bytes": [99, 117, 115, 116, 111, 109, 45, 97, 117, 100, 105, 111, 45, 112, 97, 121, 108, 111, 97, 100]
        });

        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/media/upload/create")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["error"], "width and height must be provided together");
    }

    #[tokio::test]
    async fn router_rejects_internal_media_upload_create_checksum_mismatch_before_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000123",
            "filename": "photo.png",
            "storage_path": "uploads/00000000-0000-0000-0000-000000000123/2026/04/1234abcd_photo.png",
            "mime_type": "image/png",
            "allowed_mime_prefixes": ["image/"],
            "file_size": 8,
            "checksum": "abc123",
            "width": 1,
            "height": 2,
            "content_bytes": [137, 80, 78, 71, 13, 10, 26, 10]
        });

        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/media/upload/create")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["error"], "checksum must match content_bytes sha256");
    }

    #[tokio::test]
    async fn router_rejects_internal_media_upload_delete_invalid_payload_before_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000123",
            "asset_id": "00000000-0000-0000-0000-000000000456",
            "storage_path": "uploads/00000000-0000-0000-0000-000000000999/2026/04/photo.png"
        });

        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/media/upload/delete")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["error"], "Invalid storage path");
    }

    #[tokio::test]
    async fn router_rejects_internal_media_upload_delete_without_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000123",
            "asset_id": "00000000-0000-0000-0000-000000000456",
            "storage_path": "uploads/00000000-0000-0000-0000-000000000123/2026/04/photo.png"
        });

        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/media/upload/delete")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::INTERNAL_SERVER_ERROR);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["error"], "database pool is not configured");
    }

    #[tokio::test]
    async fn router_rejects_internal_generated_image_upload_link_without_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "upload": {
                "user_id": "00000000-0000-0000-0000-000000000123",
                "filename": "generated_abcdef12.png",
                "storage_path": "uploads/00000000-0000-0000-0000-000000000123/2026/04/1234abcd_generated_abcdef12.png",
                "mime_type": "image/png",
                "allowed_mime_prefixes": ["image/"],
                "file_size": 33,
                "checksum": "bf67250ccb0e58da9c4210992447f988f9d8e6339a514afc6a46069e9395f834",
                "width": 3,
                "height": 4,
                "content_bytes": [137, 80, 78, 71, 13, 10, 26, 10, 0, 0, 0, 13, 73, 72, 68, 82, 0, 0, 0, 3, 0, 0, 0, 4, 8, 2, 0, 0, 0, 0, 0, 0, 0]
            },
            "message_id": "00000000-0000-0000-0000-000000000789",
            "display_order": 0
        });

        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/media/generated-image/upload-link")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::INTERNAL_SERVER_ERROR);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["error"], "database pool is not configured");
    }

    #[tokio::test]
    async fn router_rejects_internal_generated_image_upload_link_invalid_order_before_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "upload": {
                "user_id": "00000000-0000-0000-0000-000000000123",
                "filename": "generated_abcdef12.png",
                "storage_path": "uploads/00000000-0000-0000-0000-000000000123/2026/04/1234abcd_generated_abcdef12.png",
                "mime_type": "image/png",
                "allowed_mime_prefixes": ["image/"],
                "file_size": 33,
                "checksum": "bf67250ccb0e58da9c4210992447f988f9d8e6339a514afc6a46069e9395f834",
                "width": 3,
                "height": 4,
                "content_bytes": [137, 80, 78, 71, 13, 10, 26, 10, 0, 0, 0, 13, 73, 72, 68, 82, 0, 0, 0, 3, 0, 0, 0, 4, 8, 2, 0, 0, 0, 0, 0, 0, 0]
            },
            "message_id": "00000000-0000-0000-0000-000000000789",
            "display_order": -1
        });

        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/media/generated-image/upload-link")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["error"], "display_order must be non-negative");
    }

    #[tokio::test]
    async fn router_rejects_internal_generated_image_upload_link_nil_message_before_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "upload": {
                "user_id": "00000000-0000-0000-0000-000000000123",
                "filename": "generated_abcdef12.png",
                "storage_path": "uploads/00000000-0000-0000-0000-000000000123/2026/04/1234abcd_generated_abcdef12.png",
                "mime_type": "image/png",
                "allowed_mime_prefixes": ["image/"],
                "file_size": 33,
                "checksum": "bf67250ccb0e58da9c4210992447f988f9d8e6339a514afc6a46069e9395f834",
                "width": 3,
                "height": 4,
                "content_bytes": [137, 80, 78, 71, 13, 10, 26, 10, 0, 0, 0, 13, 73, 72, 68, 82, 0, 0, 0, 3, 0, 0, 0, 4, 8, 2, 0, 0, 0, 0, 0, 0, 0]
            },
            "message_id": "00000000-0000-0000-0000-000000000000",
            "display_order": 0
        });

        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/media/generated-image/upload-link")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["error"], "generated image message_id is required");
    }

    #[tokio::test]
    async fn router_prepares_internal_generated_image_rollback_visibility_without_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "upload": {
                "user_id": "00000000-0000-0000-0000-000000000123",
                "filename": "generated_abcdef12.png",
                "storage_path": "uploads/00000000-0000-0000-0000-000000000123/2026/04/1234abcd_generated_abcdef12.png",
                "mime_type": "image/png",
                "allowed_mime_prefixes": ["image/"],
                "file_size": 33,
                "checksum": "bf67250ccb0e58da9c4210992447f988f9d8e6339a514afc6a46069e9395f834",
                "width": 3,
                "height": 4,
                "content_bytes": [137, 80, 78, 71, 13, 10, 26, 10, 0, 0, 0, 13, 73, 72, 68, 82, 0, 0, 0, 3, 0, 0, 0, 4, 8, 2, 0, 0, 0, 0, 0, 0, 0]
            },
            "created_asset_id": "00000000-0000-0000-0000-000000000456",
            "message_id": "00000000-0000-0000-0000-000000000789",
            "display_order": 0
        });

        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/media/generated-image/rollback-visibility/prepare")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["generated_image_upload_valid"], true);
        assert_eq!(json["link_preflight_valid"], true);
        assert_eq!(json["rollback_targets_just_created_asset"], true);
        assert_eq!(json["rollback_visibility_candidate_ready"], true);
        assert_eq!(
            json["rollback_delete_request"]["asset_id"],
            "00000000-0000-0000-0000-000000000456"
        );
        assert_eq!(
            json["rollback_delete_request"]["storage_path"],
            "uploads/00000000-0000-0000-0000-000000000123/2026/04/1234abcd_generated_abcdef12.png"
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop_line")
                .contains("does not prove post-handoff rollback visibility")
        );
    }

    #[tokio::test]
    async fn router_rejects_internal_generated_image_rollback_visibility_nil_asset_id() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "upload": {
                "user_id": "00000000-0000-0000-0000-000000000123",
                "filename": "generated_abcdef12.png",
                "storage_path": "uploads/00000000-0000-0000-0000-000000000123/2026/04/1234abcd_generated_abcdef12.png",
                "mime_type": "image/png",
                "allowed_mime_prefixes": ["image/"],
                "file_size": 33,
                "checksum": "bf67250ccb0e58da9c4210992447f988f9d8e6339a514afc6a46069e9395f834",
                "width": 3,
                "height": 4,
                "content_bytes": [137, 80, 78, 71, 13, 10, 26, 10, 0, 0, 0, 13, 73, 72, 68, 82, 0, 0, 0, 3, 0, 0, 0, 4, 8, 2, 0, 0, 0, 0, 0, 0, 0]
            },
            "created_asset_id": "00000000-0000-0000-0000-000000000000",
            "message_id": "00000000-0000-0000-0000-000000000789",
            "display_order": 0
        });

        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/media/generated-image/rollback-visibility/prepare")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["error"], "created_asset_id is required");
    }

    #[tokio::test]
    async fn router_rejects_internal_message_media_owner_gate_without_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "message_id": "00000000-0000-0000-0000-000000000123",
            "media_asset_id": "00000000-0000-0000-0000-000000000456"
        });

        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/message-media/owner-gate")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::INTERNAL_SERVER_ERROR);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["error"], "database pool is not configured");
    }

    #[tokio::test]
    async fn router_rejects_internal_message_media_owner_gate_nil_media_before_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "message_id": "00000000-0000-0000-0000-000000000123",
            "media_asset_id": "00000000-0000-0000-0000-000000000000"
        });

        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/message-media/owner-gate")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["error"], "message media media_asset_id is required");
    }

    #[tokio::test]
    async fn router_rejects_internal_message_media_link_without_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "message_id": "00000000-0000-0000-0000-000000000123",
            "media_asset_id": "00000000-0000-0000-0000-000000000456",
            "display_order": 0
        });

        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/message-media/link")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::INTERNAL_SERVER_ERROR);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["error"], "database pool is not configured");
    }

    #[tokio::test]
    async fn router_rejects_internal_message_media_link_nil_message_before_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "message_id": "00000000-0000-0000-0000-000000000000",
            "media_asset_id": "00000000-0000-0000-0000-000000000456",
            "display_order": 0
        });

        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/message-media/link")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["error"], "message media message_id is required");
    }

    #[tokio::test]
    async fn router_rejects_internal_message_media_link_invalid_display_order_before_db_pool() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "message_id": "00000000-0000-0000-0000-000000000123",
            "media_asset_id": "00000000-0000-0000-0000-000000000456",
            "display_order": -1
        });

        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/message-media/link")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["error"], "display_order must be non-negative");
    }

    #[tokio::test]
    async fn router_materializes_internal_memory_rebuild_control_plane_response() {
        let app = build_router({
            let mut s = AppState::test_stub(RuntimeMode::ReadOnlyParity);
            s.memory_rebuild_lookup = Some(Arc::new(StubMemoryRebuildLookupPort));
            s
        });
        let body = serde_json::json!({
            "job": {
                "job_id": "00000000-0000-0000-0000-000000000099",
                "status": "running",
                "mode": "vectors",
                "result": {
                    "stage": "vectorizing",
                    "processed": 3,
                    "total": 10
                },
                "error_message": null,
                "created_at": "2026-01-01T00:00:00Z",
                "updated_at": "2026-01-01T00:00:00Z"
            }
        });
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/memory-rebuild/control-plane/materialize")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({
                "job_id": "00000000-0000-0000-0000-000000000099",
                "status": "running",
                "mode": "vectors",
                "progress": {
                    "stage": "vectorizing",
                    "processed": 3,
                    "total": 10
                },
                "result": null,
                "error": null,
                "created_at": "2026-01-01T00:00:00Z",
                "updated_at": "2026-01-01T00:00:00Z"
            })
        );
    }

    #[tokio::test]
    async fn router_loads_internal_memory_rebuild_active_status() {
        let app = build_router({
            let mut s = AppState::test_stub(RuntimeMode::ReadOnlyParity);
            s.memory_rebuild_lookup = Some(Arc::new(StubMemoryRebuildLookupPort));
            s
        });
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "character_id": "00000000-0000-0000-0000-000000000222"
        });
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/memory-rebuild/control-plane/active")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["status"], "running");
        assert_eq!(json["progress"]["stage"], "vectorizing");
    }

    #[tokio::test]
    async fn router_active_lookup_returns_null_when_character_has_no_job() {
        let app = build_router({
            let mut s = AppState::test_stub(RuntimeMode::ReadOnlyParity);
            s.memory_rebuild_lookup = Some(Arc::new(StubMemoryRebuildLookupPort));
            s
        });
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "character_id": "00000000-0000-0000-0000-000000000444"
        });
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/memory-rebuild/control-plane/active")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json, Value::Null);
    }

    #[tokio::test]
    async fn router_active_lookup_rejects_unknown_character() {
        let app = build_router({
            let mut s = AppState::test_stub(RuntimeMode::ReadOnlyParity);
            s.memory_rebuild_lookup = Some(Arc::new(StubMemoryRebuildLookupPort));
            s
        });
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "character_id": "00000000-0000-0000-0000-000000000000"
        });
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/memory-rebuild/control-plane/active")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::NOT_FOUND);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({ "error": "Ai Character not found" })
        );
    }

    #[tokio::test]
    async fn router_loads_internal_memory_rebuild_status_or_404() {
        let app = build_router({
            let mut s = AppState::test_stub(RuntimeMode::ReadOnlyParity);
            s.memory_rebuild_lookup = Some(Arc::new(StubMemoryRebuildLookupPort));
            s
        });
        let ok_body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "character_id": "00000000-0000-0000-0000-000000000222",
            "job_id": "00000000-0000-0000-0000-000000000333"
        });
        let ok_response = app
            .clone()
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/memory-rebuild/control-plane/status")
                    .header("content-type", "application/json")
                    .body(Body::from(ok_body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(ok_response.status(), StatusCode::OK);
        let ok_json: Value = serde_json::from_slice(
            &to_bytes(ok_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(ok_json["status"], "completed");
        assert_eq!(ok_json["result"]["processed"], 10);

        let missing_body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "character_id": "00000000-0000-0000-0000-000000000222",
            "job_id": "00000000-0000-0000-0000-000000000000"
        });
        let missing_response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/memory-rebuild/control-plane/status")
                    .header("content-type", "application/json")
                    .body(Body::from(missing_body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(missing_response.status(), StatusCode::NOT_FOUND);
        let missing_json: Value = serde_json::from_slice(
            &to_bytes(missing_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            missing_json,
            serde_json::json!({ "error": "Job not found" })
        );
    }

    #[tokio::test]
    async fn router_requires_character_scope_for_internal_memory_rebuild_status() {
        let app = build_router({
            let mut s = AppState::test_stub(RuntimeMode::ReadOnlyParity);
            s.memory_rebuild_lookup = Some(Arc::new(StubMemoryRebuildLookupPort));
            s
        });
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "job_id": "00000000-0000-0000-0000-000000000333"
        });

        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/memory-rebuild/control-plane/status")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
    }

    #[tokio::test]
    async fn router_loads_internal_memory_rebuild_estimate_or_character_404() {
        let app = build_router({
            let mut s = AppState::test_stub(RuntimeMode::ReadOnlyParity);
            s.memory_rebuild_lookup = Some(Arc::new(StubMemoryRebuildLookupPort));
            s
        });
        let ok_body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "character_id": "00000000-0000-0000-0000-000000000222"
        });
        let ok_response = app
            .clone()
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/memory-rebuild/control-plane/estimate")
                    .header("content-type", "application/json")
                    .body(Body::from(ok_body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(ok_response.status(), StatusCode::OK);
        let ok_json: Value = serde_json::from_slice(
            &to_bytes(ok_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            ok_json,
            serde_json::json!({
                "conversation_count": 10,
                "message_count": 100,
                "context_depth": 5,
                "update_frequency": 2,
                "table_fill_batches": 25
            })
        );

        let empty_body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "character_id": "00000000-0000-0000-0000-000000000555"
        });
        let empty_response = app
            .clone()
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/memory-rebuild/control-plane/estimate")
                    .header("content-type", "application/json")
                    .body(Body::from(empty_body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(empty_response.status(), StatusCode::OK);
        let empty_json: Value = serde_json::from_slice(
            &to_bytes(empty_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            empty_json,
            serde_json::json!({
                "conversation_count": 10,
                "message_count": 0,
                "context_depth": 5,
                "update_frequency": 2,
                "table_fill_batches": 0
            })
        );

        let missing_body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "character_id": "00000000-0000-0000-0000-000000000000"
        });
        let missing_response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/memory-rebuild/control-plane/estimate")
                    .header("content-type", "application/json")
                    .body(Body::from(missing_body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(missing_response.status(), StatusCode::NOT_FOUND);
        let missing_json: Value = serde_json::from_slice(
            &to_bytes(missing_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            missing_json,
            serde_json::json!({ "error": "Ai Character not found" })
        );
    }

    #[tokio::test]
    async fn router_builds_internal_memory_rebuild_start_payload() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "character_id": "00000000-0000-0000-0000-000000000002",
            "mode": "vectors",
            "start_from": null
        });
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/memory-rebuild/control-plane/start-payload")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({
                "character_id": "00000000-0000-0000-0000-000000000002",
                "mode": "vectors",
                "start_from": 0
            })
        );
    }

    #[tokio::test]
    async fn router_rejects_invalid_memory_rebuild_start_mode() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "character_id": "00000000-0000-0000-0000-000000000002",
            "mode": "archive",
            "start_from": 0
        });
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/memory-rebuild/control-plane/start-payload")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({
                "error": "String should match pattern"
            })
        );
    }

    #[tokio::test]
    async fn router_orchestrates_internal_memory_rebuild_start_payload_or_404() {
        let app = build_router({
            let mut s = AppState::test_stub(RuntimeMode::ReadOnlyParity);
            s.memory_rebuild_lookup = Some(Arc::new(StubMemoryRebuildLookupPort));
            s
        });
        let ok_body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "character_id": "00000000-0000-0000-0000-000000000222",
            "mode": "vectors",
            "start_from": null
        });
        let ok_response = app
            .clone()
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/memory-rebuild/control-plane/start-orchestration")
                    .header("content-type", "application/json")
                    .body(Body::from(ok_body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(ok_response.status(), StatusCode::OK);
        let ok_json: Value = serde_json::from_slice(
            &to_bytes(ok_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            ok_json,
            serde_json::json!({
                "character_id": "00000000-0000-0000-0000-000000000222",
                "mode": "vectors",
                "start_from": 0
            })
        );

        let missing_body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "character_id": "00000000-0000-0000-0000-000000000000",
            "mode": "vectors",
            "start_from": null
        });
        let missing_response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/memory-rebuild/control-plane/start-orchestration")
                    .header("content-type", "application/json")
                    .body(Body::from(missing_body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(missing_response.status(), StatusCode::NOT_FOUND);
        let missing_json: Value = serde_json::from_slice(
            &to_bytes(missing_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            missing_json,
            serde_json::json!({ "error": "Ai Character not found" })
        );
    }

    #[tokio::test]
    async fn router_applies_internal_memory_rebuild_cancel_payload() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let body = serde_json::json!({
            "payload": {
                "character_id": "00000000-0000-0000-0000-000000000002",
                "mode": "all",
                "start_from": 0
            },
            "discard": true
        });
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/memory-rebuild/control-plane/cancel-payload")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({
                "character_id": "00000000-0000-0000-0000-000000000002",
                "mode": "all",
                "start_from": 0,
                "cancel_discard": true
            })
        );
    }

    #[tokio::test]
    async fn router_loads_internal_memory_rebuild_cancel_payload_or_404() {
        let app = build_router({
            let mut s = AppState::test_stub(RuntimeMode::ReadOnlyParity);
            s.memory_rebuild_lookup = Some(Arc::new(StubMemoryRebuildLookupPort));
            s
        });
        let ok_body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "character_id": "00000000-0000-0000-0000-000000000222",
            "job_id": "00000000-0000-0000-0000-000000000333"
        });
        let ok_response = app
            .clone()
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/memory-rebuild/control-plane/cancel-lookup")
                    .header("content-type", "application/json")
                    .body(Body::from(ok_body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(ok_response.status(), StatusCode::OK);
        let ok_json: Value = serde_json::from_slice(
            &to_bytes(ok_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            ok_json,
            serde_json::json!({
                "character_id": "00000000-0000-0000-0000-000000000222",
                "mode": "all",
                "start_from": 0
            })
        );

        let missing_body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "character_id": "00000000-0000-0000-0000-000000000999",
            "job_id": "00000000-0000-0000-0000-000000000333"
        });
        let missing_response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/memory-rebuild/control-plane/cancel-lookup")
                    .header("content-type", "application/json")
                    .body(Body::from(missing_body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(missing_response.status(), StatusCode::NOT_FOUND);
        let missing_json: Value = serde_json::from_slice(
            &to_bytes(missing_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            missing_json,
            serde_json::json!({ "error": "Job not found or not cancellable" })
        );
    }

    #[tokio::test]
    async fn router_orchestrates_internal_memory_rebuild_cancel_payload_or_404() {
        let app = build_router({
            let mut s = AppState::test_stub(RuntimeMode::ReadOnlyParity);
            s.memory_rebuild_lookup = Some(Arc::new(StubMemoryRebuildLookupPort));
            s
        });
        let ok_body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "character_id": "00000000-0000-0000-0000-000000000222",
            "job_id": "00000000-0000-0000-0000-000000000333",
            "discard": true
        });
        let ok_response = app
            .clone()
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/memory-rebuild/control-plane/cancel-orchestration")
                    .header("content-type", "application/json")
                    .body(Body::from(ok_body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(ok_response.status(), StatusCode::OK);
        let ok_json: Value = serde_json::from_slice(
            &to_bytes(ok_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            ok_json,
            serde_json::json!({
                "character_id": "00000000-0000-0000-0000-000000000222",
                "mode": "all",
                "start_from": 0,
                "cancel_discard": true
            })
        );

        let missing_body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "character_id": "00000000-0000-0000-0000-000000000999",
            "job_id": "00000000-0000-0000-0000-000000000333",
            "discard": true
        });
        let missing_response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/memory-rebuild/control-plane/cancel-orchestration")
                    .header("content-type", "application/json")
                    .body(Body::from(missing_body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(missing_response.status(), StatusCode::NOT_FOUND);
        let missing_json: Value = serde_json::from_slice(
            &to_bytes(missing_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            missing_json,
            serde_json::json!({ "error": "Job not found or not cancellable" })
        );
    }

    #[tokio::test]
    async fn router_materializes_internal_memory_rebuild_http_start_conflict() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/memory-rebuild/control-plane/error/start-conflict/materialize")
                    .body(Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({
                "status_code": 409,
                "detail": "A rebuild job is already active for this character"
            })
        );
    }

    #[tokio::test]
    async fn router_materializes_internal_memory_rebuild_http_status_not_found() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/memory-rebuild/control-plane/error/status-not-found/materialize")
                    .body(Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({
                "status_code": 404,
                "detail": "Job not found"
            })
        );
    }

    #[tokio::test]
    async fn router_materializes_internal_memory_rebuild_http_cancel_not_found() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/memory-rebuild/control-plane/error/cancel-not-found/materialize")
                    .body(Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({
                "status_code": 404,
                "detail": "Job not found or not cancellable"
            })
        );
    }

    #[tokio::test]
    async fn router_materializes_internal_memory_rebuild_http_start_enqueue_failure() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .method(Method::POST)
                    .uri("/_internal/memory-rebuild/control-plane/error/start-enqueue-failure/materialize")
                    .body(Body::empty())
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({
                "status_code": 500,
                "detail": "Failed to start rebuild job"
            })
        );
    }

    #[tokio::test]
    async fn router_starts_candidate_memory_rebuild_runtime() {
        let app = build_router({
            let mut s = AppState::test_stub(RuntimeMode::CandidateWrite);
            s.candidate_write = Some(Arc::new(StubCandidateWritePort));
            s
        });
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "character_id": "00000000-0000-0000-0000-000000000222",
            "mode": "vectors",
            "start_from": null
        });
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri("/_internal/candidate-write/memory-rebuild-runtime/start")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({
                "job_id": "00000000-0000-0000-0000-000000000010",
                "status": "pending",
                "mode": "vectors"
            })
        );
    }

    #[tokio::test]
    async fn router_cancels_candidate_memory_rebuild_runtime() {
        let app = build_router({
            let mut s = AppState::test_stub(RuntimeMode::CandidateWrite);
            s.candidate_write = Some(Arc::new(StubCandidateWritePort));
            s
        });
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "character_id": "00000000-0000-0000-0000-000000000222",
            "job_id": "00000000-0000-0000-0000-000000000333",
            "discard": true
        });
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri("/_internal/candidate-write/memory-rebuild-runtime/cancel")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({
                "ok": true,
                "discard": true
            })
        );
    }

    #[tokio::test]
    async fn router_materializes_candidate_memory_rebuild_runtime_start_gate() {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));
        let body = serde_json::json!({
            "mode": "table_fill"
        });
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri("/_internal/candidate-write/memory-rebuild-runtime/start-gate")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["mode"], "table_fill");
        assert_eq!(json["rust_runtime_start_allowed"], true);
        assert_eq!(json["python_control_plane_required"], false);
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("now allows")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("table_fill")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("rollback compatibility")
        );
    }

    #[tokio::test]
    async fn router_enqueues_backup_restore_vector_rebuilds() {
        let app = build_router({
            let mut s = AppState::test_stub(RuntimeMode::CandidateWrite);
            s.candidate_write = Some(Arc::new(StubCandidateWritePort));
            s
        });
        let body = serde_json::json!({
            "user_id": "00000000-0000-0000-0000-000000000111",
            "character_ids": [
                "00000000-0000-0000-0000-000000000222",
                "00000000-0000-0000-0000-000000000222",
                "00000000-0000-0000-0000-000000000333"
            ]
        });
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri("/_internal/candidate-write/backup-restore/vector-rebuilds/enqueue")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json,
            serde_json::json!({
                "queued_jobs": [
                    {
                        "character_id": "00000000-0000-0000-0000-000000000222",
                        "job_id": "00000000-0000-0000-0000-000000000010"
                    },
                    {
                        "character_id": "00000000-0000-0000-0000-000000000333",
                        "job_id": "00000000-0000-0000-0000-000000000010"
                    }
                ],
                "warnings": []
            })
        );
    }

    #[tokio::test]
    async fn candidate_write_route_rejects_missing_internal_service_token() {
        let app = build_router({
            let mut state = AppState::test_stub(RuntimeMode::CandidateWrite);
            state.candidate_write = Some(Arc::new(StubCandidateWritePort));
            state
        });
        let response = app
            .oneshot(
                axum::http::Request::<()>::builder()
                    .method(Method::POST)
                    .uri("/_internal/candidate-write/message-start")
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::json!({
                            "conversation_id": "00000000-0000-0000-0000-000000000001",
                            "parent_id": null,
                            "regen_group_id": null
                        })
                        .to_string(),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::UNAUTHORIZED);
    }

    #[tokio::test]
    async fn candidate_write_route_rejects_wrong_internal_service_token() {
        let app = build_router({
            let mut state = AppState::test_stub(RuntimeMode::CandidateWrite);
            state.candidate_write = Some(Arc::new(StubCandidateWritePort));
            state
        });
        let response = app
            .oneshot(
                axum::http::Request::<()>::builder()
                    .method(Method::POST)
                    .uri("/_internal/candidate-write/message-start")
                    .header("content-type", "application/json")
                    .header("x-blackbox-internal-token", "wrong-token")
                    .body(Body::from(
                        serde_json::json!({
                            "conversation_id": "00000000-0000-0000-0000-000000000001",
                            "parent_id": null,
                            "regen_group_id": null
                        })
                        .to_string(),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");

        assert_eq!(response.status(), StatusCode::UNAUTHORIZED);
    }

    #[tokio::test]
    async fn candidate_write_message_start_requires_configured_service() {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));
        let body = serde_json::json!({
            "conversation_id": "00000000-0000-0000-0000-000000000001",
            "parent_id": "00000000-0000-0000-0000-000000000002",
            "regen_group_id": null
        });
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri("/_internal/candidate-write/message-start")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::INTERNAL_SERVER_ERROR);
    }

    #[tokio::test]
    async fn candidate_write_routes_serialize_stubbed_service_payloads() {
        let app = build_router({
            let mut s = AppState::test_stub(RuntimeMode::CandidateWrite);
            s.candidate_write = Some(Arc::new(StubCandidateWritePort));
            s
        });

        let start_body = serde_json::json!({
            "conversation_id": "00000000-0000-0000-0000-000000000010",
            "parent_id": "00000000-0000-0000-0000-000000000011",
            "regen_group_id": "00000000-0000-0000-0000-000000000012"
        });
        let start_response = app
            .clone()
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri("/_internal/candidate-write/message-start")
                    .header("content-type", "application/json")
                    .body(Body::from(start_body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(start_response.status(), StatusCode::OK);
        let start_json: Value = serde_json::from_slice(
            &to_bytes(start_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(start_json["role"], "assistant");

        let finalize_body = serde_json::to_string(&CandidateChatFinalizeRequest {
            assistant_message_id: Uuid::parse_str("00000000-0000-0000-0000-000000000222")
                .expect("uuid should parse"),
            final_content: "hello".to_string(),
            thinking: Some("step 1".to_string()),
            metadata: None,
            plan: sample_plan(),
        })
        .expect("finalize body should serialize");
        let finalize_response = app
            .clone()
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri("/_internal/candidate-write/chat-finalize")
                    .header("content-type", "application/json")
                    .body(Body::from(finalize_body))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(finalize_response.status(), StatusCode::OK);
        let finalize_json: Value = serde_json::from_slice(
            &to_bytes(finalize_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(finalize_json["token_usage_event"]["provider"], "fake");
        assert_eq!(finalize_json["memory_update_event"]["status"], "enqueued");

        let content_body = serde_json::to_string(&CandidateMessageContentRequest {
            assistant_message_id: Uuid::parse_str("00000000-0000-0000-0000-000000000222")
                .expect("uuid should parse"),
            final_content: "cleaned".to_string(),
            thinking: Some("step 1".to_string()),
            metadata: None,
            finalize: true,
        })
        .expect("content body should serialize");
        let content_response = app
            .clone()
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri("/_internal/candidate-write/message-content")
                    .header("content-type", "application/json")
                    .body(Body::from(content_body))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(content_response.status(), StatusCode::OK);
        let content_json: Value = serde_json::from_slice(
            &to_bytes(content_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            content_json["assistant_message_id"],
            "00000000-0000-0000-0000-000000000222"
        );

        let cancel_body = serde_json::to_string(&CandidateMessageCancelRequest {
            assistant_message_id: Uuid::parse_str("00000000-0000-0000-0000-000000000222")
                .expect("uuid should parse"),
            conversation_id: Uuid::parse_str("00000000-0000-0000-0000-000000000010")
                .expect("uuid should parse"),
            parent_message_id: Uuid::parse_str("00000000-0000-0000-0000-000000000011")
                .expect("uuid should parse"),
            partial_content: String::new(),
            thinking: None,
            restore_message_id: Some(
                Uuid::parse_str("00000000-0000-0000-0000-000000000333").expect("uuid should parse"),
            ),
        })
        .expect("cancel body should serialize");
        let cancel_response = app
            .clone()
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri("/_internal/candidate-write/message-cancel")
                    .header("content-type", "application/json")
                    .body(Body::from(cancel_body))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(cancel_response.status(), StatusCode::OK);
        let cancel_json: Value = serde_json::from_slice(
            &to_bytes(cancel_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(cancel_json["outcome"], "soft_deleted");
        assert_eq!(
            cancel_json["restored_message_id"],
            "00000000-0000-0000-0000-000000000333"
        );

        let prepare_body = serde_json::to_string(&CandidateMemoryWritebackPrepareRequest {
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000333")
                .expect("uuid should parse"),
            character_id: Uuid::parse_str("00000000-0000-0000-0000-000000000555")
                .expect("uuid should parse"),
            conversation_id: Uuid::parse_str("00000000-0000-0000-0000-000000000444")
                .expect("uuid should parse"),
            message_ids: vec![
                Uuid::parse_str("00000000-0000-0000-0000-000000000777").expect("uuid should parse"),
                Uuid::parse_str("00000000-0000-0000-0000-000000000888").expect("uuid should parse"),
            ],
            user_profile_id: Some(
                Uuid::parse_str("00000000-0000-0000-0000-000000000666").expect("uuid should parse"),
            ),
            max_chunk_chars: 2000,
        })
        .expect("prepare body should serialize");
        let prepare_response = app
            .clone()
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri("/_internal/candidate-write/memory-writeback-prepare")
                    .header("content-type", "application/json")
                    .body(Body::from(prepare_body))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(prepare_response.status(), StatusCode::OK);
        let prepare_json: Value = serde_json::from_slice(
            &to_bytes(prepare_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(prepare_json["message_count"], 2);

        let embed_body = serde_json::to_string(&CandidateMemoryWritebackEmbedRequest {
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000333")
                .expect("uuid should parse"),
            character_id: Uuid::parse_str("00000000-0000-0000-0000-000000000555")
                .expect("uuid should parse"),
            conversation_id: Uuid::parse_str("00000000-0000-0000-0000-000000000444")
                .expect("uuid should parse"),
            texts: vec!["hello".to_string(), "world".to_string()],
        })
        .expect("embed body should serialize");
        let embed_response = app
            .clone()
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri("/_internal/candidate-write/memory-writeback-embed")
                    .header("content-type", "application/json")
                    .body(Body::from(embed_body))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(embed_response.status(), StatusCode::OK);
        let embed_json: Value = serde_json::from_slice(
            &to_bytes(embed_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(embed_json["provider"], "openai");
        assert_eq!(embed_json["vectors"][0], serde_json::json!([0.1, 0.2]));

        let text_body = serde_json::to_string(&CandidateTextGenerateRequest {
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000333")
                .expect("uuid should parse"),
            conversation_id: Some(
                Uuid::parse_str("00000000-0000-0000-0000-000000000444").expect("uuid should parse"),
            ),
            task_type: "main_chat".to_string(),
            prompt: "compress me".to_string(),
            max_tokens: 120,
            temperature: 0.3,
            reasoning_effort: None,
            enable_thinking: false,
        })
        .expect("text body should serialize");
        let text_response = app
            .clone()
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri("/_internal/candidate-write/text-generate")
                    .header("content-type", "application/json")
                    .body(Body::from(text_body))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(text_response.status(), StatusCode::OK);
        let text_json: Value = serde_json::from_slice(
            &to_bytes(text_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(text_json["provider"], "openai");
        assert_eq!(text_json["content"], "generated: main_chat");

        let store_body = serde_json::to_string(&CandidateMemoryVectorStoreRequest {
            records: vec![CandidateMemoryVectorRecordRequest {
                user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000333")
                    .expect("uuid should parse"),
                character_id: Uuid::parse_str("00000000-0000-0000-0000-000000000555")
                    .expect("uuid should parse"),
                user_profile_id: Some(
                    Uuid::parse_str("00000000-0000-0000-0000-000000000666")
                        .expect("uuid should parse"),
                ),
                content: "小林: hello".to_string(),
                embedding: vec![0.1, 0.2, 0.3],
                source_type: "chat".to_string(),
                chunk_metadata_json: Some("{\"turn_count\":1}".to_string()),
                source_message_ids: Some(vec!["00000000-0000-0000-0000-000000000777".to_string()]),
            }],
        })
        .expect("store body should serialize");
        let store_response = app
            .clone()
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri("/_internal/candidate-write/memory-writeback-store")
                    .header("content-type", "application/json")
                    .body(Body::from(store_body))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(store_response.status(), StatusCode::OK);
        let store_json: Value = serde_json::from_slice(
            &to_bytes(store_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(store_json["stored_count"], 1);

        let progress_body = serde_json::to_string(&CandidateMemoryWritebackProgressRequest {
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000333")
                .expect("uuid should parse"),
            message_id: Uuid::parse_str("00000000-0000-0000-0000-000000000888")
                .expect("uuid should parse"),
            step: "embedding".to_string(),
            status: "running".to_string(),
            detail: Some(serde_json::json!({"vector_count": 1})),
        })
        .expect("progress body should serialize");
        let progress_response = app
            .clone()
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri("/_internal/candidate-write/memory-writeback-progress")
                    .header("content-type", "application/json")
                    .body(Body::from(progress_body))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(progress_response.status(), StatusCode::OK);
        let progress_json: Value = serde_json::from_slice(
            &to_bytes(progress_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(progress_json["step"], "embedding");
        assert_eq!(progress_json["status"], "running");

        let compression_body = serde_json::to_string(&CandidateMemoryCompressionRequest {
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000333")
                .expect("uuid should parse"),
            character_id: Uuid::parse_str("00000000-0000-0000-0000-000000000555")
                .expect("uuid should parse"),
        })
        .expect("compression body should serialize");
        let compression_response = app
            .clone()
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri("/_internal/candidate-write/memory-writeback-compress")
                    .header("content-type", "application/json")
                    .body(Body::from(compression_body))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(compression_response.status(), StatusCode::OK);
        let compression_json: Value = serde_json::from_slice(
            &to_bytes(compression_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(compression_json["world_anchor_compressed"], true);
        assert_eq!(compression_json["character_dynamics_compressed"], 1);

        let execute_body = serde_json::to_string(&CandidateMemoryWritebackExecuteRequest {
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000333")
                .expect("uuid should parse"),
            character_id: Uuid::parse_str("00000000-0000-0000-0000-000000000555")
                .expect("uuid should parse"),
            conversation_id: Uuid::parse_str("00000000-0000-0000-0000-000000000444")
                .expect("uuid should parse"),
            message_ids: vec![
                Uuid::parse_str("00000000-0000-0000-0000-000000000777").expect("uuid should parse"),
                Uuid::parse_str("00000000-0000-0000-0000-000000000888").expect("uuid should parse"),
            ],
            user_profile_id: Some(
                Uuid::parse_str("00000000-0000-0000-0000-000000000666").expect("uuid should parse"),
            ),
            max_chunk_chars: 2000,
        })
        .expect("execute body should serialize");
        let execute_response = app
            .clone()
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri("/_internal/candidate-write/memory-writeback-execute")
                    .header("content-type", "application/json")
                    .body(Body::from(execute_body))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(execute_response.status(), StatusCode::OK);
        let execute_json: Value = serde_json::from_slice(
            &to_bytes(execute_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(execute_json["status"], "ok");
        assert_eq!(execute_json["chunks_stored"], 1);

        let due_auto_fill_body =
            serde_json::to_string(&CandidateMemoryWritebackDueAutoFillFoundationRequest {
                user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000333")
                    .expect("uuid should parse"),
                character_id: Uuid::parse_str("00000000-0000-0000-0000-000000000555")
                    .expect("uuid should parse"),
                conversation_id: Uuid::parse_str("00000000-0000-0000-0000-000000000444")
                    .expect("uuid should parse"),
                message_ids: vec![
                    Uuid::parse_str("00000000-0000-0000-0000-000000000777")
                        .expect("uuid should parse"),
                    Uuid::parse_str("00000000-0000-0000-0000-000000000888")
                        .expect("uuid should parse"),
                ],
                progress_message_id: Some(
                    Uuid::parse_str("00000000-0000-0000-0000-000000000888")
                        .expect("uuid should parse"),
                ),
                execute_status: "ok".to_string(),
                chunks_stored: 1,
                error: None,
                prompt: "fill table from due writeback".to_string(),
                max_tokens: 1024,
                temperature: 0.4,
                parser_context: MemoryTableFillResponseParserContext::default(),
                chat_summary_metadata: Map::new(),
            })
            .expect("due auto-fill foundation body should serialize");
        let due_auto_fill_response = app
            .clone()
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri("/_internal/candidate-write/memory-writeback/due-auto-fill-foundation")
                    .header("content-type", "application/json")
                    .body(Body::from(due_auto_fill_body))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(due_auto_fill_response.status(), StatusCode::OK);
        let due_auto_fill_json: Value = serde_json::from_slice(
            &to_bytes(due_auto_fill_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(due_auto_fill_json["finalize_plan"]["result_status"], "ok");
        assert_eq!(due_auto_fill_json["embedding_error_count"], 0);
        assert_eq!(due_auto_fill_json["embedding_warning_count"], 0);
        assert_eq!(due_auto_fill_json["embedding_results"], json!([]));
        assert!(
            due_auto_fill_json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains(
                    "Python memory_writeback_finalize_task is opt-in rollback compatibility only"
                )
        );

        let mut table_index_map = std::collections::BTreeMap::new();
        table_index_map.insert(0, "tasks".to_string());
        let mut row_id_map = std::collections::BTreeMap::new();
        row_id_map.insert(
            "tasks".to_string(),
            vec![
                Uuid::parse_str("00000000-0000-0000-0000-000000000999").expect("uuid should parse"),
            ],
        );
        let mut column_maps = std::collections::BTreeMap::new();
        column_maps.insert(
            "tasks".to_string(),
            vec![
                MemoryTableFillColumnDescriptor {
                    key: "task_code".to_string(),
                    typed_field: Some("title".to_string()),
                },
                MemoryTableFillColumnDescriptor {
                    key: "status".to_string(),
                    typed_field: Some("status".to_string()),
                },
            ],
        );
        let table_fill_parse_body = serde_json::to_string(&MemoryTableFillParseRequest {
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000333")
                .expect("uuid should parse"),
            character_id: Uuid::parse_str("00000000-0000-0000-0000-000000000555")
                .expect("uuid should parse"),
            content:
                "<tableEdit>insertRow(0, {\"0\":\"Call Alice\",\"1\":\"pending\"})</tableEdit>"
                    .to_string(),
            context: MemoryTableFillResponseParserContext {
                valid_tables: vec!["tasks".to_string()],
                builtin_tables: vec!["tasks".to_string()],
                table_index_map,
                row_id_map,
                column_maps,
            },
            source_message_ids: vec![
                Uuid::parse_str("00000000-0000-0000-0000-000000000777").expect("uuid should parse"),
            ],
            chat_summary_metadata: Map::new(),
        })
        .expect("table-fill parse body should serialize");
        let table_fill_parse_response = app
            .clone()
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri("/_internal/candidate-write/memory-table-fill-parse")
                    .header("content-type", "application/json")
                    .body(Body::from(table_fill_parse_body))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(table_fill_parse_response.status(), StatusCode::OK);
        let table_fill_parse_json: Value = serde_json::from_slice(
            &to_bytes(table_fill_parse_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(table_fill_parse_json["parsed"]["response_format"], "coat");
        assert_eq!(
            table_fill_parse_json["apply_request"]["instructions"][0]["data"]["title"],
            "Call Alice"
        );
        assert!(
            table_fill_parse_json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("Rust-owned internal parser/assembler primitive")
        );

        let table_fill_body = serde_json::to_string(&MemoryTableFillApplyRuntimeRequest {
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000333")
                .expect("uuid should parse"),
            character_id: Uuid::parse_str("00000000-0000-0000-0000-000000000555")
                .expect("uuid should parse"),
            instructions: vec![MemoryTableFillInstructionPlan {
                op: "insert".to_string(),
                table: "tasks".to_string(),
                record_id: None,
                data: json!({"content": {"task_code": "Call Alice"}})
                    .as_object()
                    .expect("object")
                    .clone(),
            }],
            source_message_ids: vec![
                Uuid::parse_str("00000000-0000-0000-0000-000000000777").expect("uuid should parse"),
            ],
            chat_summary_metadata: Map::new(),
        })
        .expect("table-fill apply body should serialize");
        let table_fill_response = app
            .clone()
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri("/_internal/candidate-write/memory-table-fill-apply")
                    .header("content-type", "application/json")
                    .body(Body::from(table_fill_body))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(table_fill_response.status(), StatusCode::OK);
        let table_fill_json: Value = serde_json::from_slice(
            &to_bytes(table_fill_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(table_fill_json["results"][0]["success"], true);
        assert!(
            table_fill_json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("production owner remains Python")
        );

        let table_fill_embedding_body =
            serde_json::to_string(&MemoryTableFillEmbeddingRuntimeRequest {
                user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000333")
                    .expect("uuid should parse"),
                character_id: Uuid::parse_str("00000000-0000-0000-0000-000000000555")
                    .expect("uuid should parse"),
                conversation_id: Some(
                    Uuid::parse_str("00000000-0000-0000-0000-000000000444")
                        .expect("uuid should parse"),
                ),
                candidates: vec![crate::MemoryTableFillEmbeddingCandidate {
                    index: 0,
                    op: "insert".to_string(),
                    table: "tasks".to_string(),
                    record_id: Some(
                        Uuid::parse_str("00000000-0000-0000-0000-000000000999")
                            .expect("uuid should parse"),
                    ),
                    typed_fields: json!({"title": "Call Alice", "status": "pending"})
                        .as_object()
                        .expect("object")
                        .clone(),
                }],
            })
            .expect("table-fill embedding body should serialize");
        let table_fill_embedding_response = app
            .clone()
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri("/_internal/candidate-write/memory-table-fill-embedding")
                    .header("content-type", "application/json")
                    .body(Body::from(table_fill_embedding_body))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(table_fill_embedding_response.status(), StatusCode::OK);
        let table_fill_embedding_json: Value = serde_json::from_slice(
            &to_bytes(table_fill_embedding_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            table_fill_embedding_json["results"][0]["status"],
            "embedded"
        );
        assert!(
            table_fill_embedding_json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("production owner remains Python")
        );

        let table_fill_batch_plan_body = serde_json::json!({
            "total_messages": 16,
            "window": 6,
            "step": 2
        });
        let table_fill_batch_plan_response = app
            .clone()
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri("/_internal/candidate-write/memory-table-fill-batch-plan")
                    .header("content-type", "application/json")
                    .body(Body::from(table_fill_batch_plan_body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(table_fill_batch_plan_response.status(), StatusCode::OK);
        let table_fill_batch_plan_json: Value = serde_json::from_slice(
            &to_bytes(table_fill_batch_plan_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(table_fill_batch_plan_json["total_batches"], 8);
        assert_eq!(table_fill_batch_plan_json["batches"][0]["start"], 0);
        assert_eq!(table_fill_batch_plan_json["batches"][0]["end"], 2);
        assert_eq!(table_fill_batch_plan_json["batches"][7]["start"], 10);
        assert_eq!(table_fill_batch_plan_json["batches"][7]["end"], 16);
        assert!(
            table_fill_batch_plan_json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("does not change public /api/v1/memory routing")
        );

        let table_fill_finalize_plan_body = serde_json::to_string(&MemoryTableFillFinalizeInput {
            execute_status: "partial_error".to_string(),
            chunks_stored: 2,
            error: None,
            auto_fill_updated: true,
            auto_fill_error: false,
            progress_message_id: Some(
                Uuid::parse_str("00000000-0000-0000-0000-000000000998").expect("uuid should parse"),
            ),
        })
        .expect("table-fill finalize plan body should serialize");
        let table_fill_finalize_plan_response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri("/_internal/candidate-write/memory-table-fill-finalize-plan")
                    .header("content-type", "application/json")
                    .body(Body::from(table_fill_finalize_plan_body))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(table_fill_finalize_plan_response.status(), StatusCode::OK);
        let table_fill_finalize_plan_json: Value = serde_json::from_slice(
            &to_bytes(table_fill_finalize_plan_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            table_fill_finalize_plan_json["auto_fill_step_status"],
            "completed"
        );
        assert_eq!(table_fill_finalize_plan_json["done_status"], "error");
        assert!(
            table_fill_finalize_plan_json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("does not enqueue table_fill/all rebuild jobs")
        );
    }

    #[tokio::test]
    async fn router_evaluates_candidate_write_handoff_evidence_packets_with_stop_lines() {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));

        let memory_table_fill_body = serde_json::json!({
            "mode": "table_fill",
            "rust_table_fill_runtime_evidence": "",
            "rust_finalize_followup_evidence": "",
            "python_old_emitter_shutdown_evidence": "",
            "queue_partition_observation": {
                "mode": "table_fill",
                "rust_queue_name": "",
                "rust_ready_queue_depth": 1,
                "rust_processing_queue_name": "",
                "rust_processing_queue_depth": 1,
                "old_owner_queue_name": "",
                "old_owner_domain_depth": 1,
                "same_async_job_checked": false,
                "evidence_ref": ""
            },
            "no_dual_consumer_observation": {
                "rust_consumer_identity": "",
                "python_consumer_identity": "",
                "python_consumer_stopped": false,
                "rust_consumer_single_owner": false,
                "same_async_job_checked": false,
                "evidence_ref": ""
            },
            "in_flight_rollback_policy_evidence": "",
            "rollback_target_evidence": ""
        });
        let memory_table_fill_response = app
            .clone()
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri("/_internal/candidate-write/memory-rebuild/table-fill-handoff/evaluate")
                    .header("content-type", "application/json")
                    .body(Body::from(memory_table_fill_body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(memory_table_fill_response.status(), StatusCode::OK);
        let memory_table_fill_json: Value = serde_json::from_slice(
            &to_bytes(memory_table_fill_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            memory_table_fill_json["table_fill_handoff_evidence_ready"],
            false
        );
        assert!(
            memory_table_fill_json["owner_flip_decision"]["missing_evidence"]
                .as_array()
                .expect("missing evidence array")
                .iter()
                .any(|value| value.as_str() == Some("Rust table-fill runtime parity is not proven"))
        );
        assert!(
            memory_table_fill_json["owner_flip_decision"]["missing_evidence"]
                .as_array()
                .expect("missing evidence array")
                .iter()
                .any(|value| {
                    value.as_str() == Some("Python old-emitter shutdown proof is missing")
                })
        );
        assert!(
            memory_table_fill_json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("already Rust-owned table_fill/all runtime")
        );
        assert!(
            memory_table_fill_json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("does not enqueue table_fill/all Rust jobs")
        );

        let scheduler_body = serde_json::json!({
            "domain": "backup_cron",
            "job_semantics_approval_evidence": "",
            "rust_scheduler_runtime_evidence": "",
            "live_scheduler_uniqueness_observation": {
                "lock_key": "",
                "domain": "",
                "schedule_key": "",
                "run_at_epoch_ms": -1,
                "rust_scheduler_owner_id": "",
                "redis_set_px_nx_acquired": false,
                "duplicate_suppressed": false,
                "duplicate_probe_current_owner_id": "",
                "duplicate_probe_remaining_ttl_ms": 0,
                "observed_single_owner": false,
                "evidence_ref": ""
            },
            "owner_checked_release_evidence": "",
            "python_old_emitter_shutdown_evidence": "",
            "no_dual_scheduler_observation": {
                "lock_key": "",
                "schedule_key": "",
                "rust_scheduler_identity": "",
                "python_scheduler_identity": "",
                "python_emitter_stopped": false,
                "rust_scheduler_single_owner": false,
                "same_schedule_key_checked": false,
                "evidence_ref": ""
            },
            "rollback_behavior_evidence": "",
            "in_flight_duplicate_policy_evidence": "",
            "rollback_target_evidence": ""
        });
        let scheduler_response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri("/_internal/candidate-write/scheduler/handoff/evaluate")
                    .header("content-type", "application/json")
                    .body(Body::from(scheduler_body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(scheduler_response.status(), StatusCode::OK);
        let scheduler_json: Value = serde_json::from_slice(
            &to_bytes(scheduler_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(scheduler_json["scheduler_handoff_evidence_ready"], false);
        assert!(
            scheduler_json["owner_flip_decision"]["missing_evidence"]
                .as_array()
                .expect("missing evidence array")
                .iter()
                .any(|value| value.as_str() == Some("job semantics ADR approval is missing"))
        );
        assert!(
            scheduler_json["owner_flip_decision"]["missing_evidence"]
                .as_array()
                .expect("missing evidence array")
                .iter()
                .any(|value| value.as_str() == Some("Python old-emitter shutdown proof is missing"))
        );
        assert!(
            scheduler_json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("Phase 2 decision evidence only")
        );
        assert!(
            scheduler_json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("does not acquire production cron locks")
        );
    }

    #[tokio::test]
    async fn router_evaluates_candidate_write_worker_handoff_evidence_with_stop_line() {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));
        let body = serde_json::json!({
            "domain": "backup_artifact_execute",
            "rust_worker_runtime_evidence": "",
            "reliable_queue_or_visibility_timeout_evidence": "",
            "retry_dead_letter_policy_evidence": "",
            "python_old_consumer_shutdown_evidence": "",
            "queue_drain_observation": {
                "rust_ready_queue_name": "",
                "rust_ready_queue_depth": 1,
                "rust_processing_queue_name": "",
                "rust_processing_queue_depth": 1,
                "rust_processing_deadline_set_name": "",
                "rust_processing_deadline_depth": 1,
                "rust_dead_letter_queue_name": "",
                "rust_dead_letter_queue_depth_observed": false,
                "expired_processing_requeue_evidence": "",
                "old_owner_queue_name": "",
                "old_owner_domain_depth": 1,
                "old_owner_domain_filter_evidence": ""
            },
            "no_dual_consumer_observation": {
                "rust_consumer_identity": "",
                "python_consumer_identity": "",
                "python_consumer_stopped": false,
                "rust_consumer_single_owner": false,
                "evidence_ref": ""
            },
            "status_closeout_parity_evidence": "",
            "in_flight_rollback_policy_evidence": "",
            "rollback_target_evidence": ""
        });
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri("/_internal/candidate-write/worker/handoff/evaluate")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["worker_handoff_evidence_ready"], false);
        assert!(
            json["owner_flip_decision"]["missing_evidence"]
                .as_array()
                .expect("missing evidence array")
                .iter()
                .any(|value| value.as_str() == Some("Rust worker runtime readiness is not proven"))
        );
        assert!(
            json["owner_flip_decision"]["missing_evidence"]
                .as_array()
                .expect("missing evidence array")
                .iter()
                .any(|value| {
                    value.as_str() == Some("Python old-consumer shutdown proof is missing")
                })
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("Phase 2 decision evidence only")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("does not stop Python workers")
        );
    }

    #[tokio::test]
    async fn router_evaluates_candidate_write_restore_handoff_evidence_with_stop_line() {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));
        let body = serde_json::json!({
            "domain": "restore_artifact",
            "worker_handoff_evidence": {
                "domain": "restore_executor",
                "rust_worker_runtime_evidence": "",
                "reliable_queue_or_visibility_timeout_evidence": "",
                "retry_dead_letter_policy_evidence": "",
                "python_old_consumer_shutdown_evidence": "",
                "queue_drain_observation": {
                    "rust_ready_queue_name": "",
                    "rust_ready_queue_depth": 1,
                    "rust_processing_queue_name": "",
                    "rust_processing_queue_depth": 1,
                    "rust_processing_deadline_set_name": "",
                    "rust_processing_deadline_depth": 1,
                    "rust_dead_letter_queue_name": "",
                    "rust_dead_letter_queue_depth_observed": false,
                    "expired_processing_requeue_evidence": "",
                    "old_owner_queue_name": "",
                    "old_owner_domain_depth": 1,
                    "old_owner_domain_filter_evidence": ""
                },
                "no_dual_consumer_observation": {
                    "rust_consumer_identity": "",
                    "python_consumer_identity": "",
                    "python_consumer_stopped": false,
                    "rust_consumer_single_owner": false,
                    "evidence_ref": ""
                },
                "status_closeout_parity_evidence": "",
                "in_flight_rollback_policy_evidence": "",
                "rollback_target_evidence": ""
            },
            "restore_specific_evidence": {
                "stage_and_swap_parity_evidence": "",
                "import_restore_closeout_handoff_evidence": "",
                "uploads_extraction_owner_transfer_evidence": "",
                "rollback_after_rust_restore_effects_evidence": "",
                "external_storage_signoff_evidence": "",
                "route_owner_manifest_storage_flip_evidence": ""
            }
        });
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri("/_internal/candidate-write/restore/handoff/evaluate")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["restore_handoff_evidence_ready"], false);
        assert_eq!(json["worker_handoff_evidence_ready"], false);
        assert!(
            json["missing_evidence"]
                .as_array()
                .expect("missing evidence array")
                .iter()
                .any(|value| {
                    value.as_str() == Some("restore_executor worker handoff evidence is missing")
                })
        );
        assert!(
            json["missing_evidence"]
                .as_array()
                .expect("missing evidence array")
                .iter()
                .any(|value| value.as_str() == Some("stage-and-swap parity evidence is missing"))
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("Phase 3 decision evidence only")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("does not stop Python workers")
        );
    }

    #[tokio::test]
    async fn router_evaluates_candidate_write_error_log_cleanup_handoff_evidence_with_stop_line() {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));
        let body = serde_json::json!({
            "domain": "maintenance_error_log_cleanup",
            "rust_admin_trigger_evidence": "",
            "rust_worker_runtime_evidence": "",
            "visibility_timeout_or_queue_lease_evidence": "",
            "retry_dead_letter_policy_evidence": "",
            "python_old_emitter_shutdown_evidence": "",
            "python_old_consumer_shutdown_evidence": "",
            "queue_drain_observation": {
                "rust_ready_queue_name": "",
                "rust_ready_queue_depth": 1,
                "rust_processing_queue_name": "",
                "rust_processing_queue_depth": 1,
                "rust_processing_deadline_set_name": "",
                "rust_processing_deadline_depth": 1,
                "rust_dead_letter_queue_name": "",
                "rust_dead_letter_queue_depth_observed": false,
                "expired_processing_requeue_evidence": "",
                "python_taskiq_queue_name": "",
                "python_cleanup_task_depth": 1,
                "python_cleanup_task_filter_evidence": ""
            },
            "no_dual_consumer_observation": {
                "rust_maintenance_worker_identity": "",
                "python_taskiq_worker_identity": "",
                "python_worker_stopped": false,
                "rust_worker_single_owner": false,
                "same_retention_envelope_checked": false,
                "evidence_ref": ""
            },
            "status_closeout_parity_evidence": "",
            "in_flight_rollback_policy_evidence": "",
            "rollback_target_evidence": ""
        });
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri("/_internal/candidate-write/error-log-cleanup/handoff/evaluate")
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["error_log_cleanup_handoff_evidence_ready"], false);
        assert!(
            json["missing_evidence"]
                .as_array()
                .expect("missing evidence array")
                .iter()
                .any(|value| {
                    value.as_str() == Some("Rust admin cleanup trigger evidence is missing")
                })
        );
        assert!(
            json["missing_evidence"]
                .as_array()
                .expect("missing evidence array")
                .iter()
                .any(|value| {
                    value.as_str() == Some("Python old-emitter shutdown proof is missing")
                })
        );
        assert!(
            json["owner_flip_decision"]["missing_evidence"]
                .as_array()
                .expect("missing evidence array")
                .iter()
                .any(|value| {
                    value.as_str() == Some("Python old-consumer shutdown proof is missing")
                })
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("Phase 2 decision evidence only")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("does not disable Python gates")
        );
    }

    #[tokio::test]
    async fn router_evaluates_candidate_write_cleanup_handoff_evidence_with_stop_line() {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));
        let body = serde_json::json!({
            "domain": "cleanup_authority",
            "artifact_write_observations": [
                {
                    "artifact_class": "backup_artifact",
                    "rust_write_evidence_ref": "backup Rust write evidence",
                    "rust_discover_or_serve_evidence_ref": "backup Rust list evidence",
                    "old_owner_stop_writing_evidence_ref": ""
                }
            ],
            "old_cleanup_path_disabled_evidence_ref": "",
            "rollback_discoverability_after_real_handoff": {
                "python_rollback_list_evidence_ref": "",
                "python_rollback_read_or_serve_evidence_ref": "",
                "no_duplicate_deletion_or_orphan_evidence_ref": "",
                "same_artifacts_checked": false
            },
            "external_storage_signoff_verdict": {
                "approved": false,
                "approver_ref": "",
                "evidence_ref": ""
            }
        });
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_HANDOFF_EVALUATE_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["cleanup_handoff_evidence_ready"], false);
        assert_eq!(json["old_cleanup_path_disabled_evidence_ref"], "");
        assert_eq!(
            json["artifact_class_evidence"][0]["artifact_class"],
            "backup_artifact"
        );
        assert_eq!(json["artifact_class_evidence"][0]["rust_write_ready"], true);
        assert_eq!(
            json["artifact_class_evidence"][0]["rust_discover_or_serve_ready"],
            true
        );
        assert_eq!(
            json["artifact_class_evidence"][0]["old_owner_stop_writing_ready"],
            false
        );
        assert_eq!(
            json["artifact_class_evidence"][0]["artifact_class_cleanup_handoff_ready"],
            false
        );
        assert!(
            json["missing_evidence"]
                .as_array()
                .expect("missing evidence array")
                .iter()
                .any(|value| {
                    value.as_str()
                        == Some("Rust write/discover proof for every artifact class is missing")
                })
        );
        assert!(
            json["missing_evidence"]
                .as_array()
                .expect("missing evidence array")
                .iter()
                .any(|value| {
                    value.as_str()
                        == Some("old owner stop-writing proof for every artifact class is missing")
                })
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("Phase 3 decision evidence only")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("does not delete files")
        );
    }

    #[tokio::test]
    async fn router_rejects_blank_cleanup_signoff_refs_in_candidate_write_mode() {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));
        let body = serde_json::json!({
            "domain": "cleanup_authority",
            "artifact_write_observations": [
                {
                    "artifact_class": "backup_artifact",
                    "rust_write_evidence_ref": "backup Rust write evidence",
                    "rust_discover_or_serve_evidence_ref": "backup Rust list evidence",
                    "old_owner_stop_writing_evidence_ref": "backup Python stop-writing evidence"
                },
                {
                    "artifact_class": "export_artifact",
                    "rust_write_evidence_ref": "export Rust write evidence",
                    "rust_discover_or_serve_evidence_ref": "export Rust list evidence",
                    "old_owner_stop_writing_evidence_ref": "export Python stop-writing evidence"
                },
                {
                    "artifact_class": "restore_artifact",
                    "rust_write_evidence_ref": "restore Rust write evidence",
                    "rust_discover_or_serve_evidence_ref": "restore Rust stage-and-swap evidence",
                    "old_owner_stop_writing_evidence_ref": "restore Python stop-writing evidence"
                },
                {
                    "artifact_class": "upload_media_generated_image",
                    "rust_write_evidence_ref": "media Rust write evidence",
                    "rust_discover_or_serve_evidence_ref": "media Rust serve evidence",
                    "old_owner_stop_writing_evidence_ref": "media Python stop-writing evidence"
                }
            ],
            "old_cleanup_path_disabled_observations": [
                {
                    "artifact_class": "backup_artifact",
                    "old_cleanup_disabled_evidence_ref": "backup Python cleanup disabled evidence",
                    "no_duplicate_deletion_or_orphan_evidence_ref": "backup no duplicate deletion evidence"
                },
                {
                    "artifact_class": "export_artifact",
                    "old_cleanup_disabled_evidence_ref": "export Python cleanup disabled evidence",
                    "no_duplicate_deletion_or_orphan_evidence_ref": "export no duplicate deletion evidence"
                },
                {
                    "artifact_class": "restore_artifact",
                    "old_cleanup_disabled_evidence_ref": "restore Python cleanup disabled evidence",
                    "no_duplicate_deletion_or_orphan_evidence_ref": "restore no duplicate deletion evidence"
                },
                {
                    "artifact_class": "upload_media_generated_image",
                    "old_cleanup_disabled_evidence_ref": "media Python cleanup disabled evidence",
                    "no_duplicate_deletion_or_orphan_evidence_ref": "media no duplicate deletion evidence"
                }
            ],
            "old_cleanup_path_disabled_evidence_ref": "Python cleanup disabled evidence",
            "rollback_discoverability_after_real_handoff": {
                "python_rollback_list_evidence_ref": "Python rollback list evidence",
                "python_rollback_read_or_serve_evidence_ref": "Python rollback read/serve evidence",
                "no_duplicate_deletion_or_orphan_evidence_ref": "no duplicate deletion evidence",
                "same_artifacts_checked": true
            },
            "external_storage_signoff_verdict": {
                "approved": true,
                "approver_ref": "",
                "evidence_ref": ""
            }
        });
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_HANDOFF_EVALUATE_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["cleanup_handoff_evidence_ready"], false);
        assert!(
            json["missing_evidence"]
                .as_array()
                .expect("missing evidence array")
                .iter()
                .any(|value| {
                    value.as_str() == Some("external storage sign-off verdict is missing")
                })
        );
    }

    #[tokio::test]
    async fn router_materializes_candidate_write_cleanup_partial_artifact_write_without_handoff_claims()
     {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));
        let body = cleanup_partial_artifact_write_observation_request("backup_artifact");
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_PARTIAL_ARTIFACT_WRITE_OBSERVATION_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(&body).expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["observation"]["artifact_class"], "backup_artifact");
        assert_eq!(json["rust_write_ready"], true);
        assert_eq!(json["rust_discover_or_serve_ready"], true);
        assert_eq!(json["old_owner_stop_writing_ready"], false);
        assert_eq!(json["cleanup_handoff_ready"], false);
        assert_eq!(
            json["observation"]["old_owner_stop_writing_evidence_ref"],
            ""
        );
        assert!(
            json["owner_boundary"]
                .as_str()
                .expect("owner boundary")
                .contains("Python cleanup authority")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("old-owner stop-writing")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("storage/artifact handoff")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("Python retirement")
        );
    }

    #[tokio::test]
    async fn router_rejects_candidate_write_cleanup_partial_artifact_write_blank_evidence() {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));
        let mut body = cleanup_partial_artifact_write_observation_request("export_artifact");
        body.rust_discover_or_serve_evidence_ref = " ".to_string();
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_PARTIAL_ARTIFACT_WRITE_OBSERVATION_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(&body).expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert!(
            json["error"]
                .as_str()
                .expect("error string")
                .contains("rust_discover_or_serve_evidence_ref is required")
        );
    }

    #[tokio::test]
    async fn router_materializes_candidate_write_cleanup_partial_artifact_write_matrix_without_handoff_claims()
     {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));
        let body = cleanup_partial_artifact_write_matrix_request();
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_PARTIAL_ARTIFACT_WRITE_MATRIX_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(&body).expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["rust_write_matrix_ready"], true);
        assert_eq!(json["old_owner_stop_writing_ready"], false);
        assert_eq!(json["old_cleanup_path_disabled_ready"], false);
        assert_eq!(
            json["rollback_discoverability_after_real_handoff_ready"],
            false
        );
        assert_eq!(json["external_storage_signoff_ready"], false);
        assert_eq!(json["cleanup_handoff_ready"], false);
        assert_eq!(json["storage_artifact_handoff_ready"], false);
        assert_eq!(json["missing_artifact_classes"], serde_json::json!([]));
        assert_eq!(
            json["missing_cleanup_primitives"],
            serde_json::json!([
                "new_owner_writes_every_artifact_class",
                "old_owner_stops_creating_new_artifacts",
                "old_cleanup_path_disabled",
                "rollback_discoverability_after_real_handoff",
                "external_storage_signoff_verdict"
            ])
        );
        assert!(
            json["artifact_class_evidence"]
                .as_array()
                .expect("artifact evidence array")
                .iter()
                .all(|status| status["rust_write_ready"] == true
                    && status["rust_discover_or_serve_ready"] == true
                    && status["old_owner_stop_writing_ready"] == false
                    && status["old_cleanup_path_disabled_ready"] == false
                    && status["rollback_discoverability_after_real_handoff_ready"] == false
                    && status["artifact_class_cleanup_handoff_ready"] == false)
        );
        assert!(
            json["owner_boundary"]
                .as_str()
                .expect("owner boundary")
                .contains("Python cleanup authority")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("old-owner stop-writing")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("storage/artifact handoff")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("Python retirement")
        );
    }

    #[tokio::test]
    async fn router_reports_candidate_write_cleanup_partial_artifact_write_matrix_missing_class_without_handoff_claims()
     {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));
        let body = CleanupPartialArtifactWriteMatrixRequest {
            artifact_observations: vec![
                cleanup_partial_artifact_write_observation_request("backup_artifact"),
                cleanup_partial_artifact_write_observation_request("export_artifact"),
                cleanup_partial_artifact_write_observation_request("restore_artifact"),
            ],
        };
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_PARTIAL_ARTIFACT_WRITE_MATRIX_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(&body).expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["rust_write_matrix_ready"], false);
        assert_eq!(
            json["missing_artifact_classes"],
            serde_json::json!(["upload_media_generated_image"])
        );
        assert_eq!(json["cleanup_handoff_ready"], false);
        assert_eq!(json["storage_artifact_handoff_ready"], false);
    }

    #[tokio::test]
    async fn router_rejects_candidate_write_cleanup_partial_artifact_write_matrix_duplicate_class()
    {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));
        let body = CleanupPartialArtifactWriteMatrixRequest {
            artifact_observations: vec![
                cleanup_partial_artifact_write_observation_request("backup_artifact"),
                cleanup_partial_artifact_write_observation_request("backup_artifact"),
            ],
        };
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_PARTIAL_ARTIFACT_WRITE_MATRIX_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(&body).expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert!(
            json["error"]
                .as_str()
                .expect("error string")
                .contains("artifact_class must be unique in cleanup partial artifact write matrix")
        );
    }

    #[tokio::test]
    async fn router_materializes_candidate_write_cleanup_backup_artifact_evidence_without_handoff_claims()
     {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));
        let body = backup_artifact_cleanup_evidence_request();
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_BACKUP_ARTIFACT_EVIDENCE_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(&body).expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["filename"], "2026-06-08.tar.gz");
        assert_eq!(json["size_bytes"], 2048);
        assert_eq!(json["rust_write_ready"], true);
        assert_eq!(json["rust_discover_or_serve_ready"], true);
        assert_eq!(json["cleanup_handoff_ready"], false);
        assert_eq!(
            json["partial_observation"]["observation"]["artifact_class"],
            "backup_artifact"
        );
        assert_eq!(
            json["partial_observation"]["observation"]["old_owner_stop_writing_evidence_ref"],
            ""
        );
        assert_eq!(
            json["partial_observation"]["old_owner_stop_writing_ready"],
            false
        );
        assert_eq!(json["partial_observation"]["cleanup_handoff_ready"], false);
        assert!(
            json["owner_boundary"]
                .as_str()
                .expect("owner boundary")
                .contains("Python storage cleanup authority")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("storage/artifact handoff")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("Python retirement")
        );
    }

    #[tokio::test]
    async fn router_rejects_candidate_write_cleanup_backup_artifact_evidence_invalid_archive() {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));
        let mut body = backup_artifact_cleanup_evidence_request();
        body.backup.filename = "2026-06-08.zip".to_string();
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_BACKUP_ARTIFACT_EVIDENCE_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(&body).expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert!(
            json["error"]
                .as_str()
                .expect("error string")
                .contains("backup artifact filename must end with .tar.gz")
        );
    }

    #[tokio::test]
    async fn router_materializes_candidate_write_cleanup_export_artifact_evidence_without_handoff_claims()
     {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));
        let body = export_artifact_cleanup_evidence_request();
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_EXPORT_ARTIFACT_EVIDENCE_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(&body).expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["job_id"], "00000000-0000-0000-0000-000000000101");
        assert_eq!(
            json["filename"],
            "00000000-0000-0000-0000-000000000101.tar.gz"
        );
        assert_eq!(json["size_bytes"], 4096);
        assert_eq!(json["rust_write_ready"], true);
        assert_eq!(json["rust_discover_or_serve_ready"], true);
        assert_eq!(json["cleanup_handoff_ready"], false);
        assert_eq!(
            json["partial_observation"]["observation"]["artifact_class"],
            "export_artifact"
        );
        assert_eq!(
            json["partial_observation"]["observation"]["old_owner_stop_writing_evidence_ref"],
            ""
        );
        assert_eq!(
            json["partial_observation"]["old_owner_stop_writing_ready"],
            false
        );
        assert_eq!(json["partial_observation"]["cleanup_handoff_ready"], false);
        assert!(
            json["owner_boundary"]
                .as_str()
                .expect("owner boundary")
                .contains("Python storage cleanup authority")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("storage/artifact handoff")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("Python retirement")
        );
    }

    #[tokio::test]
    async fn router_rejects_candidate_write_cleanup_export_artifact_evidence_not_ready() {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));
        let mut body = export_artifact_cleanup_evidence_request();
        body.export.export_file_exists = false;
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_EXPORT_ARTIFACT_EVIDENCE_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(&body).expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert!(
            json["error"]
                .as_str()
                .expect("error string")
                .contains("export artifact must be download ready")
        );
    }

    #[tokio::test]
    async fn router_materializes_candidate_write_cleanup_restore_artifact_evidence_without_handoff_claims()
     {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));
        let body = restore_artifact_cleanup_evidence_request();
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_RESTORE_ARTIFACT_EVIDENCE_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(&body).expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["archive_filename"], "restore-2026-06-08.tar.gz");
        assert_eq!(json["archive_size_bytes"], 8192);
        assert_eq!(json["import_table_count"], 2);
        assert_eq!(json["upload_file_count"], 1);
        assert_eq!(json["rollback_existing_upload_count"], 1);
        assert_eq!(json["staged_upload_file_count"], 1);
        assert_eq!(json["visible_upload_file_count"], 1);
        assert_eq!(json["post_stage_visibility_ready"], true);
        assert_eq!(
            json["post_stage_visibility_stop_line"],
            RESTORE_UPLOAD_POST_STAGE_VISIBILITY_STOP_LINE
        );
        assert_eq!(json["rust_write_ready"], true);
        assert_eq!(json["rust_discover_or_serve_ready"], true);
        assert_eq!(json["cleanup_handoff_ready"], false);
        assert_eq!(
            json["partial_observation"]["observation"]["artifact_class"],
            "restore_artifact"
        );
        assert_eq!(
            json["partial_observation"]["observation"]["old_owner_stop_writing_evidence_ref"],
            ""
        );
        assert_eq!(
            json["partial_observation"]["old_owner_stop_writing_ready"],
            false
        );
        assert_eq!(json["partial_observation"]["cleanup_handoff_ready"], false);
        assert!(
            json["rollback_discoverability_stop_line"]
                .as_str()
                .expect("rollback stop line")
                .contains("does not execute restore/import")
        );
        assert!(
            json["owner_boundary"]
                .as_str()
                .expect("owner boundary")
                .contains("Python restore/storage cleanup authority")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("storage/artifact handoff")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("Python retirement")
        );
    }

    #[tokio::test]
    async fn router_rejects_candidate_write_cleanup_restore_artifact_evidence_invalid_archive() {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));
        let mut body = restore_artifact_cleanup_evidence_request();
        body.archive_filename = "restore-2026-06-08.zip".to_string();
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_RESTORE_ARTIFACT_EVIDENCE_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(&body).expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert!(
            json["error"]
                .as_str()
                .expect("error string")
                .contains("restore artifact archive_filename must end with .tar.gz")
        );
    }

    #[tokio::test]
    async fn router_materializes_candidate_write_cleanup_upload_media_generated_image_evidence_without_handoff_claims()
     {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));
        let body = upload_media_generated_image_cleanup_evidence_request();
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_UPLOAD_MEDIA_GENERATED_IMAGE_EVIDENCE_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(&body).expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["media_upload_write_ready"], true);
        assert_eq!(json["media_upload_discover_or_serve_ready"], true);
        assert_eq!(json["generated_image_write_ready"], true);
        assert_eq!(json["generated_image_message_media_link_ready"], true);
        assert_eq!(json["generated_image_discover_or_serve_ready"], true);
        assert_eq!(json["cleanup_handoff_ready"], false);
        assert_eq!(
            json["partial_observation"]["observation"]["artifact_class"],
            "upload_media_generated_image"
        );
        assert!(
            json["partial_observation"]["observation"]["rust_write_evidence_ref"]
                .as_str()
                .expect("write evidence ref")
                .contains("generated_image")
        );
        assert_eq!(
            json["partial_observation"]["observation"]["old_owner_stop_writing_evidence_ref"],
            ""
        );
        assert_eq!(
            json["partial_observation"]["old_owner_stop_writing_ready"],
            false
        );
        assert_eq!(json["partial_observation"]["cleanup_handoff_ready"], false);
        assert!(
            json["owner_boundary"]
                .as_str()
                .expect("owner boundary")
                .contains("Python storage cleanup authority")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("storage/artifact handoff")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("Python retirement")
        );
    }

    #[tokio::test]
    async fn router_rejects_candidate_write_cleanup_upload_media_generated_image_evidence_missing_generated_discoverability()
     {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));
        let mut body = upload_media_generated_image_cleanup_evidence_request();
        body.generated_image_evidence
            .rust_discover_or_serve_evidence_ready = false;
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_UPLOAD_MEDIA_GENERATED_IMAGE_EVIDENCE_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(&body).expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert!(json["error"].as_str().expect("error string").contains(
            "generated-image cleanup evidence requires Rust write, link, and discover evidence"
        ));
    }

    #[tokio::test]
    async fn router_materializes_candidate_write_cleanup_partial_artifact_evidence_matrix_without_handoff_claims()
     {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));
        let body = cleanup_partial_artifact_evidence_matrix_request();
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_PARTIAL_ARTIFACT_EVIDENCE_MATRIX_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(&body).expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["rust_write_matrix_ready"], true);
        assert_eq!(json["missing_artifact_classes"], serde_json::json!([]));
        assert_eq!(json["old_owner_stop_writing_ready"], false);
        assert_eq!(json["old_cleanup_path_disabled_ready"], false);
        assert_eq!(
            json["rollback_discoverability_after_real_handoff_ready"],
            false
        );
        assert_eq!(json["external_storage_signoff_ready"], false);
        assert_eq!(json["cleanup_handoff_ready"], false);
        assert_eq!(json["storage_artifact_handoff_ready"], false);
        assert_eq!(
            json["missing_cleanup_primitives"],
            serde_json::json!([
                "new_owner_writes_every_artifact_class",
                "old_owner_stops_creating_new_artifacts",
                "old_cleanup_path_disabled",
                "rollback_discoverability_after_real_handoff",
                "external_storage_signoff_verdict"
            ])
        );
        assert!(
            json["artifact_class_evidence"]
                .as_array()
                .expect("artifact evidence array")
                .iter()
                .all(|status| status["rust_write_ready"] == true
                    && status["rust_discover_or_serve_ready"] == true
                    && status["old_owner_stop_writing_ready"] == false
                    && status["old_cleanup_path_disabled_ready"] == false
                    && status["rollback_discoverability_after_real_handoff_ready"] == false
                    && status["artifact_class_cleanup_handoff_ready"] == false)
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("Rust evidence-matrix prep only")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("Python retirement")
        );
    }

    #[tokio::test]
    async fn router_materializes_candidate_write_cleanup_partial_artifact_evidence_matrix_from_source_requests_without_handoff_claims()
     {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));
        let body = cleanup_partial_artifact_evidence_matrix_materialize_request();
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_PARTIAL_ARTIFACT_EVIDENCE_MATRIX_MATERIALIZE_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(&body).expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["rust_write_matrix_ready"], true);
        assert_eq!(json["missing_artifact_classes"], serde_json::json!([]));
        assert_eq!(json["old_owner_stop_writing_ready"], false);
        assert_eq!(json["old_cleanup_path_disabled_ready"], false);
        assert_eq!(
            json["rollback_discoverability_after_real_handoff_ready"],
            false
        );
        assert_eq!(json["external_storage_signoff_ready"], false);
        assert_eq!(json["cleanup_handoff_ready"], false);
        assert_eq!(json["storage_artifact_handoff_ready"], false);
        assert_eq!(
            json["missing_cleanup_primitives"],
            serde_json::json!([
                "new_owner_writes_every_artifact_class",
                "old_owner_stops_creating_new_artifacts",
                "old_cleanup_path_disabled",
                "rollback_discoverability_after_real_handoff",
                "external_storage_signoff_verdict"
            ])
        );
        assert!(
            json["artifact_class_evidence"]
                .as_array()
                .expect("artifact evidence array")
                .iter()
                .all(|status| status["rust_write_ready"] == true
                    && status["rust_discover_or_serve_ready"] == true
                    && status["old_owner_stop_writing_ready"] == false
                    && status["old_cleanup_path_disabled_ready"] == false
                    && status["rollback_discoverability_after_real_handoff_ready"] == false
                    && status["artifact_class_cleanup_handoff_ready"] == false)
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("Rust evidence-matrix prep only")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("Python retirement")
        );
    }

    #[tokio::test]
    async fn router_rejects_candidate_write_cleanup_partial_artifact_evidence_matrix_materialize_bad_domain_evidence()
     {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));
        let mut body = cleanup_partial_artifact_evidence_matrix_materialize_request();
        body.upload_media_generated_image
            .generated_image_evidence
            .rust_discover_or_serve_evidence_ready = false;
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_PARTIAL_ARTIFACT_EVIDENCE_MATRIX_MATERIALIZE_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(&body).expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert!(json["error"].as_str().expect("error string").contains(
            "generated-image cleanup evidence requires Rust write, link, and discover evidence"
        ));
    }

    #[tokio::test]
    async fn router_rejects_candidate_write_cleanup_partial_artifact_evidence_matrix_handoff_claim()
    {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));
        let mut body = cleanup_partial_artifact_evidence_matrix_request();
        body.backup_artifact.cleanup_handoff_ready = true;
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_PARTIAL_ARTIFACT_EVIDENCE_MATRIX_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(&body).expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert!(
            json["error"].as_str().expect("error string").contains(
                "backup artifact cleanup evidence must not claim cleanup handoff readiness"
            )
        );
    }

    #[tokio::test]
    async fn router_rejects_candidate_write_cleanup_partial_artifact_evidence_matrix_stop_writing_smuggling()
     {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));
        let mut body = cleanup_partial_artifact_evidence_matrix_request();
        body.upload_media_generated_image
            .partial_observation
            .observation
            .old_owner_stop_writing_evidence_ref = "Python media owner stopped writing".to_string();
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_PARTIAL_ARTIFACT_EVIDENCE_MATRIX_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(&body).expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert!(
            json["error"]
                .as_str()
                .expect("error string")
                .contains("partial observation must not include old-owner stop-writing proof")
        );
    }

    #[tokio::test]
    async fn router_materializes_candidate_write_cleanup_write_stop_observation_without_handoff_claims()
     {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));
        let body = cleanup_write_stop_observation_request("restore_artifact");
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_WRITE_STOP_OBSERVATION_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(&body).expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["observation"]["artifact_class"], "restore_artifact");
        assert_eq!(json["rust_write_ready"], true);
        assert_eq!(json["rust_discover_or_serve_ready"], true);
        assert_eq!(json["old_owner_stop_writing_ready"], true);
        assert_eq!(json["cleanup_handoff_ready"], false);
        assert_eq!(json["storage_artifact_handoff_ready"], false);
        assert!(
            json["owner_boundary"]
                .as_str()
                .expect("owner boundary")
                .contains("below cleanup handoff authority")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("all other artifact classes")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("old-cleaner disablement")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("storage/artifact handoff")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("Python retirement")
        );
    }

    #[tokio::test]
    async fn router_rejects_candidate_write_cleanup_write_stop_observation_blank_evidence() {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));
        let mut body = cleanup_write_stop_observation_request("backup_artifact");
        body.rust_write_evidence_ref = " ".to_string();
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_WRITE_STOP_OBSERVATION_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(&body).expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert!(
            json["error"]
                .as_str()
                .expect("error string")
                .contains("rust_write_evidence_ref is required")
        );
    }

    #[tokio::test]
    async fn router_materializes_candidate_write_cleanup_old_cleanup_disablement_without_handoff_claims()
     {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));
        let body = cleanup_old_cleanup_disablement_observation_request("export_artifact");
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_OLD_CLEANUP_DISABLEMENT_OBSERVATION_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(&body).expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["observation"]["artifact_class"], "export_artifact");
        assert_eq!(json["old_cleanup_path_disabled_ready"], true);
        assert_eq!(json["no_duplicate_deletion_or_orphan_ready"], true);
        assert_eq!(json["cleanup_handoff_ready"], false);
        assert_eq!(json["storage_artifact_handoff_ready"], false);
        assert!(
            json["owner_boundary"]
                .as_str()
                .expect("owner boundary")
                .contains("below cleanup handoff authority")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("all other artifact classes")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("rollback discoverability")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("storage/artifact handoff")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("Python retirement")
        );
    }

    #[tokio::test]
    async fn router_rejects_candidate_write_cleanup_old_cleanup_disablement_blank_evidence() {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));
        let mut body = cleanup_old_cleanup_disablement_observation_request("restore_artifact");
        body.old_cleanup_disabled_evidence_ref = " ".to_string();
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_OLD_CLEANUP_DISABLEMENT_OBSERVATION_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(&body).expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert!(
            json["error"]
                .as_str()
                .expect("error string")
                .contains("old_cleanup_disabled_evidence_ref is required")
        );
    }

    #[tokio::test]
    async fn router_materializes_candidate_write_cleanup_rollback_discoverability_without_handoff_claims()
     {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));
        let body =
            cleanup_rollback_discoverability_observation_request("upload_media_generated_image");
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_ROLLBACK_DISCOVERABILITY_OBSERVATION_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(&body).expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json["observation"]["artifact_class"],
            "upload_media_generated_image"
        );
        assert_eq!(json["observation"]["same_artifacts_checked"], true);
        assert_eq!(
            json["rollback_discoverability_after_real_handoff_ready"],
            true
        );
        assert_eq!(json["cleanup_handoff_ready"], false);
        assert_eq!(json["storage_artifact_handoff_ready"], false);
        assert!(
            json["owner_boundary"]
                .as_str()
                .expect("owner boundary")
                .contains("below cleanup handoff authority")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("class-scoped rollback evidence only")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("cleanup handoff")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("storage/artifact handoff")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("Python retirement")
        );
    }

    #[tokio::test]
    async fn router_rejects_candidate_write_cleanup_rollback_discoverability_blank_evidence() {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));
        let mut body = cleanup_rollback_discoverability_observation_request("backup_artifact");
        body.python_rollback_list_evidence_ref = " ".to_string();
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_ROLLBACK_DISCOVERABILITY_OBSERVATION_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(&body).expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert!(
            json["error"]
                .as_str()
                .expect("error string")
                .contains("python_rollback_list_evidence_ref is required")
        );
    }

    #[tokio::test]
    async fn router_materializes_candidate_write_cleanup_prerequisite_packet_without_handoff_claims()
     {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));
        let body = cleanup_prerequisite_packet_request("backup_artifact");
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_PREREQUISITE_PACKET_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(&body).expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["artifact_class"], "backup_artifact");
        assert_eq!(json["rust_write_ready"], true);
        assert_eq!(json["rust_discover_or_serve_ready"], true);
        assert_eq!(json["old_owner_stop_writing_ready"], true);
        assert_eq!(json["old_cleanup_path_disabled_ready"], true);
        assert_eq!(json["no_duplicate_deletion_or_orphan_ready"], true);
        assert_eq!(
            json["rollback_discoverability_after_real_handoff_ready"],
            true
        );
        assert_eq!(json["artifact_class_cleanup_prerequisites_ready"], true);
        assert_eq!(json["cleanup_handoff_ready"], false);
        assert_eq!(json["storage_artifact_handoff_ready"], false);
        assert!(
            json["owner_boundary"]
                .as_str()
                .expect("owner boundary")
                .contains("below global cleanup handoff authority")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("same-class evidence only")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("global cleanup handoff")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("storage/artifact handoff")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("broad /api cutover")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("Python retirement")
        );
    }

    #[tokio::test]
    async fn router_materializes_candidate_write_cleanup_prerequisite_packet_from_source_requests_without_handoff_claims()
     {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));
        let body = cleanup_prerequisite_packet_materialize_request("backup_artifact");
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_PREREQUISITE_PACKET_MATERIALIZE_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(&body).expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(json["artifact_class"], "backup_artifact");
        assert_eq!(json["rust_write_ready"], true);
        assert_eq!(json["rust_discover_or_serve_ready"], true);
        assert_eq!(json["old_owner_stop_writing_ready"], true);
        assert_eq!(json["old_cleanup_path_disabled_ready"], true);
        assert_eq!(json["no_duplicate_deletion_or_orphan_ready"], true);
        assert_eq!(
            json["rollback_discoverability_after_real_handoff_ready"],
            true
        );
        assert_eq!(json["artifact_class_cleanup_prerequisites_ready"], true);
        assert_eq!(json["cleanup_handoff_ready"], false);
        assert_eq!(json["storage_artifact_handoff_ready"], false);
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("same-class evidence only")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("global cleanup handoff")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("storage/artifact handoff")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("broad /api cutover")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("Python retirement")
        );
    }

    #[tokio::test]
    async fn router_rejects_candidate_write_cleanup_prerequisite_packet_materialize_bad_source_evidence()
     {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));
        let mut body = cleanup_prerequisite_packet_materialize_request("backup_artifact");
        body.old_cleanup_disablement
            .old_cleanup_disabled_evidence_ref = " ".to_string();
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_PREREQUISITE_PACKET_MATERIALIZE_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(&body).expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert!(
            json["error"]
                .as_str()
                .expect("error string")
                .contains("old_cleanup_disabled_evidence_ref is required")
        );
    }

    #[tokio::test]
    async fn router_rejects_candidate_write_cleanup_prerequisite_packet_mismatched_class() {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));
        let mut body = cleanup_prerequisite_packet_request("backup_artifact");
        body.old_cleanup_disablement.observation.artifact_class = "export_artifact".to_string();
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_PREREQUISITE_PACKET_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(&body).expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert!(
            json["error"].as_str().expect("error string").contains(
                "cleanup prerequisite packet observations must use the same artifact_class"
            )
        );
    }

    #[tokio::test]
    async fn router_materializes_candidate_write_cleanup_prerequisite_matrix_without_handoff_claims()
     {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));
        let body = cleanup_prerequisite_matrix_request();
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_PREREQUISITE_MATRIX_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(&body).expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json["required_artifact_classes"],
            serde_json::json!([
                "backup_artifact",
                "export_artifact",
                "restore_artifact",
                "upload_media_generated_image"
            ])
        );
        assert_eq!(json["all_artifact_class_cleanup_prerequisites_ready"], true);
        assert_eq!(json["external_storage_signoff_ready"], false);
        assert_eq!(json["route_owner_manifest_storage_flip_ready"], false);
        assert_eq!(json["storage_migration_adr_approval_ready"], false);
        assert_eq!(json["cleanup_handoff_ready"], false);
        assert_eq!(json["storage_artifact_handoff_ready"], false);
        assert_eq!(
            json["missing_handoff_gates"],
            serde_json::json!([
                "external_storage_signoff_verdict",
                "route_owner_manifest_storage_flip",
                "storage_migration_adr_approval"
            ])
        );
        assert!(
            json["artifact_class_evidence"]
                .as_array()
                .expect("artifact evidence array")
                .iter()
                .all(|status| status["rust_write_ready"] == true
                    && status["rust_discover_or_serve_ready"] == true
                    && status["old_owner_stop_writing_ready"] == true
                    && status["old_cleanup_path_disabled_ready"] == true
                    && status["no_duplicate_deletion_or_orphan_ready"] == true
                    && status["rollback_discoverability_after_real_handoff_ready"] == true
                    && status["artifact_class_cleanup_handoff_ready"] == true)
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("all-class prerequisite evidence only")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("global cleanup handoff")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("storage/artifact handoff")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("broad /api cutover")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("Python retirement")
        );
    }

    #[tokio::test]
    async fn router_materializes_candidate_write_cleanup_prerequisite_matrix_from_source_requests_without_handoff_claims()
     {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));
        let body = cleanup_prerequisite_matrix_materialize_request();
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_PREREQUISITE_MATRIX_MATERIALIZE_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(&body).expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json["required_artifact_classes"],
            serde_json::json!([
                "backup_artifact",
                "export_artifact",
                "restore_artifact",
                "upload_media_generated_image"
            ])
        );
        assert_eq!(json["all_artifact_class_cleanup_prerequisites_ready"], true);
        assert_eq!(json["external_storage_signoff_ready"], false);
        assert_eq!(json["route_owner_manifest_storage_flip_ready"], false);
        assert_eq!(json["storage_migration_adr_approval_ready"], false);
        assert_eq!(json["cleanup_handoff_ready"], false);
        assert_eq!(json["storage_artifact_handoff_ready"], false);
        assert_eq!(
            json["missing_handoff_gates"],
            serde_json::json!([
                "external_storage_signoff_verdict",
                "route_owner_manifest_storage_flip",
                "storage_migration_adr_approval"
            ])
        );
        assert!(
            json["artifact_class_evidence"]
                .as_array()
                .expect("artifact evidence array")
                .iter()
                .all(|status| status["rust_write_ready"] == true
                    && status["rust_discover_or_serve_ready"] == true
                    && status["old_owner_stop_writing_ready"] == true
                    && status["old_cleanup_path_disabled_ready"] == true
                    && status["no_duplicate_deletion_or_orphan_ready"] == true
                    && status["rollback_discoverability_after_real_handoff_ready"] == true
                    && status["artifact_class_cleanup_handoff_ready"] == true)
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("all-class prerequisite evidence only")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("global cleanup handoff")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("storage/artifact handoff")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("broad /api cutover")
        );
        assert!(
            json["stop_line"]
                .as_str()
                .expect("stop line")
                .contains("Python retirement")
        );
    }

    #[tokio::test]
    async fn router_materializes_candidate_write_cleanup_handoff_current_summary_blocked_without_external_refs()
     {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));
        let body = cleanup_handoff_current_summary_request();
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_HANDOFF_CURRENT_SUMMARY_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(&body).expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::OK);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert_eq!(
            json["artifact_class_evidence"]["backup_artifact"]["rust_write_ready"],
            true
        );
        assert_eq!(
            json["artifact_class_evidence"]["backup_artifact"]["artifact_class_cleanup_handoff_ready"],
            true
        );
        assert_eq!(
            json["old_cleanup_path_disabled_observations"]
                .as_array()
                .expect("old cleanup observations")
                .len(),
            4
        );
        assert_eq!(
            json["stop_line"]["all_artifact_classes_cleanup_handoff_ready"],
            true
        );
        assert_eq!(json["stop_line"]["old_cleanup_path_disabled_ready"], true);
        assert_eq!(
            json["stop_line"]["rollback_discoverability_after_real_handoff_ready"],
            false
        );
        assert_eq!(
            json["stop_line"]["external_storage_signoff_verdict_ready"],
            false
        );
        assert_eq!(
            json["stop_line"]["route_owner_manifest_storage_flip_ready"],
            false
        );
        assert_eq!(
            json["stop_line"]["storage_migration_adr_approval_ready"],
            false
        );
        assert_eq!(json["stop_line"]["cleanup_handoff_evidence_ready"], false);
        assert_eq!(json["stop_line"]["live_cleanup_handoff_ready"], false);
        assert_eq!(json["stop_line"]["storage_artifact_handoff_ready"], false);
        assert_eq!(json["stop_line"]["broad_api_cutover_ready"], false);
        assert_eq!(json["stop_line"]["python_retirement_ready"], false);
        assert!(
            json["materializer_stop_line"]
                .as_str()
                .expect("stop line")
                .contains("does not execute cleanup")
        );
        assert!(
            json["non_claims"]
                .as_array()
                .expect("non claims")
                .iter()
                .any(|value| value.as_str()
                    == Some("It does not prove broad public /api cutover."))
        );
        assert!(
            json["non_claims"]
                .as_array()
                .expect("non claims")
                .iter()
                .any(|value| value.as_str() == Some("It does not prove Python retirement."))
        );
    }

    #[tokio::test]
    async fn router_rejects_candidate_write_cleanup_handoff_current_summary_tampered_matrix() {
        let app = build_router(AppState::test_stub(RuntimeMode::CandidateWrite));
        let mut body = cleanup_handoff_current_summary_request();
        body.prerequisite_matrix.external_storage_signoff_ready = true;
        let response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_HANDOFF_CURRENT_SUMMARY_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(&body).expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::UNPROCESSABLE_ENTITY);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert!(json["error"].as_str().expect("error string").contains(
            "cleanup prerequisite matrix must match materialized all-class prerequisite evidence"
        ));
    }

    #[tokio::test]
    async fn router_rejects_handoff_evaluator_routes_outside_candidate_write_mode() {
        let app = build_router(AppState::test_stub(RuntimeMode::ReadOnlyParity));
        let scheduler_body = serde_json::json!({
            "domain": "backup_cron",
            "job_semantics_approval_evidence": "approved job semantics ADR packet",
            "rust_scheduler_runtime_evidence": "rust scheduler role started with cron domain enabled",
            "live_scheduler_uniqueness_observation": {
                "lock_key": "rust:scheduler-lock:backup_cron:daily-2026-05-22:1779382583",
                "domain": "backup_cron",
                "schedule_key": "daily:2026-05-22",
                "run_at_epoch_ms": 1779382583,
                "rust_scheduler_owner_id": "blackbox-rust-scheduler-1",
                "redis_set_px_nx_acquired": true,
                "duplicate_suppressed": true,
                "duplicate_probe_current_owner_id": "blackbox-rust-scheduler-1",
                "duplicate_probe_remaining_ttl_ms": 30000,
                "observed_single_owner": true,
                "evidence_ref": "Redis SET PX NX + duplicate probe artifact"
            },
            "owner_checked_release_evidence": "Redis release script GET owner matches before DEL artifact",
            "python_old_emitter_shutdown_evidence": "Python cron emitter disabled and container restarted",
            "no_dual_scheduler_observation": {
                "lock_key": "rust:scheduler-lock:backup_cron:daily-2026-05-22:1779382583",
                "schedule_key": "daily:2026-05-22",
                "rust_scheduler_identity": "blackbox-rust-scheduler-1",
                "python_scheduler_identity": "blackbox-taskiq-scheduler",
                "python_emitter_stopped": true,
                "rust_scheduler_single_owner": true,
                "same_schedule_key_checked": true,
                "evidence_ref": "compose/ps plus schedule_key emission log comparison"
            },
            "rollback_behavior_evidence": "rollback_to_python: reenable Python scheduler and remove Rust cron lane",
            "in_flight_duplicate_policy_evidence": "suppress duplicate in-flight schedule_key before rollback",
            "rollback_target_evidence": "python_taskiq_scheduler: Python scheduler rollback target verified"
        });
        let response = app
            .clone()
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri("/_internal/candidate-write/scheduler/handoff/evaluate")
                    .header("content-type", "application/json")
                    .body(Body::from(scheduler_body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(response.status(), StatusCode::CONFLICT);
        let json: Value = serde_json::from_slice(
            &to_bytes(response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert!(
            json["error"]
                .as_str()
                .expect("error string")
                .contains("scheduler handoff evaluation is only exposed in candidate_write mode")
        );

        let cleanup_body = serde_json::json!({
            "domain": "cleanup_authority",
            "artifact_write_observations": [
                {
                    "artifact_class": "backup_artifact",
                    "rust_write_evidence_ref": "backup Rust write evidence",
                    "rust_discover_or_serve_evidence_ref": "backup Rust list evidence",
                    "old_owner_stop_writing_evidence_ref": "backup Python stop-writing evidence"
                },
                {
                    "artifact_class": "export_artifact",
                    "rust_write_evidence_ref": "export Rust write evidence",
                    "rust_discover_or_serve_evidence_ref": "export Rust list evidence",
                    "old_owner_stop_writing_evidence_ref": "export Python stop-writing evidence"
                },
                {
                    "artifact_class": "restore_artifact",
                    "rust_write_evidence_ref": "restore Rust write evidence",
                    "rust_discover_or_serve_evidence_ref": "restore Rust stage-and-swap evidence",
                    "old_owner_stop_writing_evidence_ref": "restore Python stop-writing evidence"
                },
                {
                    "artifact_class": "upload_media_generated_image",
                    "rust_write_evidence_ref": "media Rust write evidence",
                    "rust_discover_or_serve_evidence_ref": "media Rust serve evidence",
                    "old_owner_stop_writing_evidence_ref": "media Python stop-writing evidence"
                }
            ],
            "old_cleanup_path_disabled_evidence_ref": "Python cleanup disabled evidence",
            "rollback_discoverability_after_real_handoff": {
                "python_rollback_list_evidence_ref": "Python rollback list evidence",
                "python_rollback_read_or_serve_evidence_ref": "Python rollback read/serve evidence",
                "no_duplicate_deletion_or_orphan_evidence_ref": "no duplicate deletion evidence",
                "same_artifacts_checked": true
            },
            "external_storage_signoff_verdict": {
                "approved": true,
                "approver_ref": "storage approver",
                "evidence_ref": "external sign-off packet"
            }
        });
        let cleanup_response = app
            .clone()
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_HANDOFF_EVALUATE_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(cleanup_body.to_string()))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(cleanup_response.status(), StatusCode::CONFLICT);
        let cleanup_json: Value = serde_json::from_slice(
            &to_bytes(cleanup_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert!(
            cleanup_json["error"]
                .as_str()
                .expect("error string")
                .contains("cleanup handoff evaluation is only exposed in candidate_write mode")
        );

        let backup_artifact_evidence_response = app
            .clone()
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_BACKUP_ARTIFACT_EVIDENCE_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(&backup_artifact_cleanup_evidence_request())
                            .expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(
            backup_artifact_evidence_response.status(),
            StatusCode::CONFLICT
        );
        let backup_artifact_evidence_json: Value = serde_json::from_slice(
            &to_bytes(backup_artifact_evidence_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert!(
            backup_artifact_evidence_json["error"]
                .as_str()
                .expect("error string")
                .contains(
                    "cleanup backup artifact evidence is only exposed in candidate_write mode"
                )
        );

        let export_artifact_evidence_response = app
            .clone()
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_EXPORT_ARTIFACT_EVIDENCE_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(&export_artifact_cleanup_evidence_request())
                            .expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(
            export_artifact_evidence_response.status(),
            StatusCode::CONFLICT
        );
        let export_artifact_evidence_json: Value = serde_json::from_slice(
            &to_bytes(export_artifact_evidence_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert!(
            export_artifact_evidence_json["error"]
                .as_str()
                .expect("error string")
                .contains(
                    "cleanup export artifact evidence is only exposed in candidate_write mode"
                )
        );

        let restore_artifact_evidence_response = app
            .clone()
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_RESTORE_ARTIFACT_EVIDENCE_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(&restore_artifact_cleanup_evidence_request())
                            .expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(
            restore_artifact_evidence_response.status(),
            StatusCode::CONFLICT
        );
        let restore_artifact_evidence_json: Value = serde_json::from_slice(
            &to_bytes(restore_artifact_evidence_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert!(
            restore_artifact_evidence_json["error"]
                .as_str()
                .expect("error string")
                .contains(
                    "cleanup restore artifact evidence is only exposed in candidate_write mode"
                )
        );

        let upload_media_generated_image_evidence_response = app
            .clone()
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_UPLOAD_MEDIA_GENERATED_IMAGE_EVIDENCE_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(
                            &upload_media_generated_image_cleanup_evidence_request(),
                        )
                        .expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(
            upload_media_generated_image_evidence_response.status(),
            StatusCode::CONFLICT
        );
        let upload_media_generated_image_evidence_json: Value = serde_json::from_slice(
            &to_bytes(
                upload_media_generated_image_evidence_response.into_body(),
                usize::MAX,
            )
            .await
            .expect("body bytes"),
        )
        .expect("json");
        assert!(
            upload_media_generated_image_evidence_json["error"]
                .as_str()
                .expect("error string")
                .contains(
                    "cleanup upload/media/generated-image evidence is only exposed in candidate_write mode"
                )
        );

        let partial_artifact_evidence_matrix_response = app
            .clone()
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_PARTIAL_ARTIFACT_EVIDENCE_MATRIX_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(&cleanup_partial_artifact_evidence_matrix_request())
                            .expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(
            partial_artifact_evidence_matrix_response.status(),
            StatusCode::CONFLICT
        );
        let partial_artifact_evidence_matrix_json: Value = serde_json::from_slice(
            &to_bytes(
                partial_artifact_evidence_matrix_response.into_body(),
                usize::MAX,
            )
            .await
            .expect("body bytes"),
        )
        .expect("json");
        assert!(
            partial_artifact_evidence_matrix_json["error"]
                .as_str()
                .expect("error string")
                .contains(
                    "cleanup partial artifact evidence matrix is only exposed in candidate_write mode"
                )
        );

        let partial_artifact_evidence_matrix_materialize_response = app
            .clone()
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_PARTIAL_ARTIFACT_EVIDENCE_MATRIX_MATERIALIZE_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(
                            &cleanup_partial_artifact_evidence_matrix_materialize_request(),
                        )
                        .expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(
            partial_artifact_evidence_matrix_materialize_response.status(),
            StatusCode::CONFLICT
        );
        let partial_artifact_evidence_matrix_materialize_json: Value = serde_json::from_slice(
            &to_bytes(
                partial_artifact_evidence_matrix_materialize_response.into_body(),
                usize::MAX,
            )
            .await
            .expect("body bytes"),
        )
        .expect("json");
        assert!(
            partial_artifact_evidence_matrix_materialize_json["error"]
                .as_str()
                .expect("error string")
                .contains(
                    "cleanup partial artifact evidence matrix materialization is only exposed in candidate_write mode"
                )
        );

        let partial_write_matrix_response = app
            .clone()
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_PARTIAL_ARTIFACT_WRITE_MATRIX_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(&cleanup_partial_artifact_write_matrix_request())
                            .expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(partial_write_matrix_response.status(), StatusCode::CONFLICT);
        let partial_write_matrix_json: Value = serde_json::from_slice(
            &to_bytes(partial_write_matrix_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert!(
            partial_write_matrix_json["error"]
                .as_str()
                .expect("error string")
                .contains(
                    "cleanup partial artifact write matrix is only exposed in candidate_write mode"
                )
        );

        let partial_write_response = app
            .clone()
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_PARTIAL_ARTIFACT_WRITE_OBSERVATION_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(&cleanup_partial_artifact_write_observation_request(
                            "backup_artifact",
                        ))
                        .expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(partial_write_response.status(), StatusCode::CONFLICT);
        let partial_write_json: Value = serde_json::from_slice(
            &to_bytes(partial_write_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert!(
            partial_write_json["error"]
                .as_str()
                .expect("error string")
                .contains(
                    "cleanup partial artifact write observation is only exposed in candidate_write mode"
                )
        );

        let write_stop_response = app
            .clone()
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_WRITE_STOP_OBSERVATION_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(&cleanup_write_stop_observation_request(
                            "backup_artifact",
                        ))
                        .expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(write_stop_response.status(), StatusCode::CONFLICT);
        let write_stop_json: Value = serde_json::from_slice(
            &to_bytes(write_stop_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert!(
            write_stop_json["error"]
                .as_str()
                .expect("error string")
                .contains("cleanup write-stop observation is only exposed in candidate_write mode")
        );

        let old_cleanup_response = app
            .clone()
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_OLD_CLEANUP_DISABLEMENT_OBSERVATION_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(
                            &cleanup_old_cleanup_disablement_observation_request("backup_artifact"),
                        )
                        .expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(old_cleanup_response.status(), StatusCode::CONFLICT);
        let old_cleanup_json: Value = serde_json::from_slice(
            &to_bytes(old_cleanup_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert!(
            old_cleanup_json["error"]
                .as_str()
                .expect("error string")
                .contains(
                    "cleanup old-cleaner disablement observation is only exposed in candidate_write mode"
                )
        );

        let rollback_response = app
            .clone()
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_ROLLBACK_DISCOVERABILITY_OBSERVATION_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(
                            &cleanup_rollback_discoverability_observation_request(
                                "backup_artifact",
                            ),
                        )
                        .expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(rollback_response.status(), StatusCode::CONFLICT);
        let rollback_json: Value = serde_json::from_slice(
            &to_bytes(rollback_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert!(
            rollback_json["error"]
                .as_str()
                .expect("error string")
                .contains(
                    "cleanup rollback discoverability observation is only exposed in candidate_write mode"
                )
        );

        let packet_response = app
            .clone()
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_PREREQUISITE_PACKET_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(&cleanup_prerequisite_packet_request(
                            "backup_artifact",
                        ))
                        .expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(packet_response.status(), StatusCode::CONFLICT);
        let packet_json: Value = serde_json::from_slice(
            &to_bytes(packet_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert!(
            packet_json["error"]
                .as_str()
                .expect("error string")
                .contains("cleanup prerequisite packet is only exposed in candidate_write mode")
        );

        let packet_materialize_response = app
            .clone()
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_PREREQUISITE_PACKET_MATERIALIZE_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(&cleanup_prerequisite_packet_materialize_request(
                            "backup_artifact",
                        ))
                        .expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(packet_materialize_response.status(), StatusCode::CONFLICT);
        let packet_materialize_json: Value = serde_json::from_slice(
            &to_bytes(packet_materialize_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert!(
            packet_materialize_json["error"]
                .as_str()
                .expect("error string")
                .contains(
                    "cleanup prerequisite packet materialization is only exposed in candidate_write mode"
                )
        );

        let matrix_materialize_response = app
            .clone()
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_PREREQUISITE_MATRIX_MATERIALIZE_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(&cleanup_prerequisite_matrix_materialize_request())
                            .expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(matrix_materialize_response.status(), StatusCode::CONFLICT);
        let matrix_materialize_json: Value = serde_json::from_slice(
            &to_bytes(matrix_materialize_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert!(
            matrix_materialize_json["error"]
                .as_str()
                .expect("error string")
                .contains(
                    "cleanup prerequisite matrix materialization is only exposed in candidate_write mode"
                )
        );

        let matrix_response = app
            .clone()
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_PREREQUISITE_MATRIX_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(&cleanup_prerequisite_matrix_request())
                            .expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(matrix_response.status(), StatusCode::CONFLICT);
        let matrix_json: Value = serde_json::from_slice(
            &to_bytes(matrix_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert!(
            matrix_json["error"]
                .as_str()
                .expect("error string")
                .contains("cleanup prerequisite matrix is only exposed in candidate_write mode")
        );
        let current_summary_response = app
            .oneshot(
                authenticated_request_builder()
                    .method(Method::POST)
                    .uri(CANDIDATE_CLEANUP_HANDOFF_CURRENT_SUMMARY_ROUTE)
                    .header("content-type", "application/json")
                    .body(Body::from(
                        serde_json::to_string(&cleanup_handoff_current_summary_request())
                            .expect("request should serialize"),
                    ))
                    .expect("request"),
            )
            .await
            .expect("response");
        assert_eq!(current_summary_response.status(), StatusCode::CONFLICT);
        let current_summary_json: Value = serde_json::from_slice(
            &to_bytes(current_summary_response.into_body(), usize::MAX)
                .await
                .expect("body bytes"),
        )
        .expect("json");
        assert!(
            current_summary_json["error"]
                .as_str()
                .expect("error string")
                .contains(
                    "cleanup handoff current summary is only exposed in candidate_write mode"
                )
        );
    }
}
