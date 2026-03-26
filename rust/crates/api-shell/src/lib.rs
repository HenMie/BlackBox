pub mod app;
pub mod async_job_backup_job_public_fields;
pub mod async_job_memory_rebuild_cancelled;
pub mod async_job_memory_rebuild_status;
pub mod async_job_required_model_fields;
pub mod candidate_write;
pub mod character_memory_recall;
pub mod character_memory_toggles;
pub mod config;

pub use app::{
    AppState, ParityContractsPayload, build_app_state_from_config, build_router, health_payload,
    parity_contracts_payload,
};
pub use async_job_backup_job_public_fields::{
    AsyncJobPublicFieldsContract, async_job_backup_job_public_fields_contract,
};
pub use async_job_memory_rebuild_cancelled::{
    MemoryRebuildCancelResponseContract, MemoryRebuildCancelledContracts,
    MemoryRebuildCancelledStatusContract,
};
pub use async_job_memory_rebuild_status::{MemoryRebuildStatusShape, memory_rebuild_status_shapes};
pub use async_job_required_model_fields::{
    AsyncJobRequiredModelFieldsContract, async_job_required_model_fields_contract,
};
pub use candidate_write::{
    CandidateChatFinalizeRequest, CandidateChatFinalizeResponse,
    CandidateMemoryCompressionRequest, CandidateMemoryCompressionResponse,
    CandidateMemoryWritebackExecuteRequest, CandidateMemoryWritebackExecuteResponse,
    CandidateMemoryUpdateEvent, CandidateMemoryVectorRecordRequest,
    CandidateMemoryVectorStoreRequest, CandidateMemoryVectorStoreResponse,
    CandidateMemoryWritebackEmbedRequest, CandidateMemoryWritebackEmbedResponse,
    CandidateMemoryWritebackEnqueueRequest, CandidateMemoryWritebackPrepareRequest,
    CandidateMemoryWritebackPrepareResponse, CandidateMemoryWritebackProgressRequest,
    CandidateMemoryWritebackProgressResponse, CandidateMemoryWritebackStatus,
    CandidateMessageContentRequest, CandidateMessageContentResponse, CandidateMessageRecord,
    CandidateMessageStartRequest, CandidateMessageStartResponse, CandidateTextGenerateRequest,
    CandidateTextGenerateResponse, CandidateTokenLedgerEntry, CandidateTokenUsageEvent,
    CandidateWriteConfig, CandidateWriteError, CandidateWritePort, CandidateWriteQueue,
    CandidateWriteRepository, CandidateWriteService, LiveCandidateWriteService,
    RedisCandidateWriteQueue, SqlxCandidateWriteRepository, build_live_candidate_write_service,
    run_memory_writeback_worker,
};
pub use config::{ApiShellConfig, RuntimeOwnershipMode};

pub use character_memory_recall::{
    CharacterMemoryRecallConfigPayload, CharacterMemoryRecallContractError, MemoryRecallFieldState,
    build_character_create_memory_recall_payload, build_character_response_memory_recall_payload,
    build_character_update_memory_recall_payload, default_character_memory_recall_config_payload,
};
pub use character_memory_toggles::{
    CharacterMemoryToggleContractError, CharacterMemoryTogglePatch, CharacterMemoryToggleState,
    apply_character_memory_toggle_patch, build_character_memory_toggle_patch,
};
