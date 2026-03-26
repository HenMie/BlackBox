use std::sync::Arc;

use axum::{
    Json, Router,
    extract::State,
    http::StatusCode,
    routing::{get, post},
};
use blackbox_auth::TokenKind;
use blackbox_provider_gateway::AdapterKind;
use blackbox_runtime_kernel::{
    AsyncJobStatus, CandidateWriteDomain, ChatSseEventName, MEMORY_RETRIEVE_CONTRACT,
    MemoryRecallStep, OwnershipGate, RuntimeMode,
};
use serde::Serialize;

use crate::candidate_write::{
    CandidateChatFinalizeRequest, CandidateChatFinalizeResponse,
    CandidateMemoryCompressionRequest, CandidateMemoryCompressionResponse,
    CandidateMemoryWritebackExecuteRequest, CandidateMemoryWritebackExecuteResponse,
    CandidateMemoryVectorStoreRequest, CandidateMemoryVectorStoreResponse,
    CandidateMemoryWritebackEmbedRequest, CandidateMemoryWritebackEmbedResponse,
    CandidateMemoryWritebackEnqueueRequest, CandidateMemoryWritebackPrepareRequest,
    CandidateMemoryWritebackPrepareResponse, CandidateMemoryWritebackProgressRequest,
    CandidateMemoryWritebackProgressResponse, CandidateMemoryWritebackStatus,
    CandidateMessageContentRequest, CandidateMessageContentResponse,
    CandidateMessageStartRequest, CandidateMessageStartResponse, CandidateTextGenerateRequest,
    CandidateTextGenerateResponse, CandidateTokenLedgerEntry, CandidateWriteConfig,
    CandidateWriteError, CandidateWritePort, build_live_candidate_write_service,
};

#[derive(Clone)]
pub struct AppState {
    pub ownership_mode: RuntimeMode,
    pub candidate_write: Option<Arc<dyn CandidateWritePort>>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct HealthPayload {
    pub status: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct RuntimeStatePayload {
    pub runtime_mode: &'static str,
    pub write_owner: &'static str,
    pub production_write_allowed: bool,
    pub candidate_domains: Vec<&'static str>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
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
}

pub fn health_payload() -> HealthPayload {
    HealthPayload { status: "ok" }
}

pub fn runtime_state_payload(mode: RuntimeMode) -> RuntimeStatePayload {
    let production_write_allowed = matches!(mode, RuntimeMode::CandidateWrite);
    RuntimeStatePayload {
        runtime_mode: mode.as_str(),
        write_owner: if production_write_allowed {
            "rust"
        } else {
            "python"
        },
        production_write_allowed,
        candidate_domains: CandidateWriteDomain::ALL
            .map(CandidateWriteDomain::as_str)
            .to_vec(),
    }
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
    }
}

pub fn build_router(state: AppState) -> Router {
    let _gate = OwnershipGate::new(state.ownership_mode);
    Router::new()
        .route("/health", get(|| async move { Json(health_payload()) }))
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
            "/_internal/candidate-write/token-usage",
            post(candidate_write_token_usage),
        )
        .route(
            "/_internal/candidate-write/memory-writeback",
            post(candidate_write_memory_writeback),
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
            "/_internal/parity-contracts",
            get(|| async move { Json(parity_contracts_payload()) }),
        )
        .route(
            "/_internal/runtime-state",
            get(move || async move { Json(runtime_state_payload(state.ownership_mode)) }),
        )
        .with_state(state)
}

pub fn build_app_state_from_config(
    config: &CandidateWriteConfig,
) -> Result<AppState, CandidateWriteError> {
    let candidate_write = build_live_candidate_write_service(config)?;
    Ok(AppState {
        ownership_mode: config.runtime_mode,
        candidate_write: Some(Arc::new(candidate_write)),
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

fn map_candidate_write_error(err: CandidateWriteError) -> (StatusCode, Json<ErrorPayload>) {
    let status = match err {
        CandidateWriteError::OwnershipGate(_) => StatusCode::CONFLICT,
        CandidateWriteError::NotFound(_) => StatusCode::NOT_FOUND,
        CandidateWriteError::InvalidInput(_) => StatusCode::UNPROCESSABLE_ENTITY,
        CandidateWriteError::MissingConfig(_) => StatusCode::INTERNAL_SERVER_ERROR,
        CandidateWriteError::Database(_)
        | CandidateWriteError::Redis(_)
        | CandidateWriteError::Serialization(_)
        | CandidateWriteError::EmbeddingRuntime(_)
        | CandidateWriteError::TextRuntime(_) => StatusCode::INTERNAL_SERVER_ERROR,
    };
    (
        status,
        Json(ErrorPayload {
            error: err.to_string(),
        }),
    )
}

#[cfg(test)]
mod tests {
    use std::sync::Arc;

    use async_trait::async_trait;
    use axum::body::{Body, to_bytes};
    use axum::http::{Method, StatusCode};
    use serde_json::Value;
    use tower::ServiceExt;
    use uuid::Uuid;

    use super::{
        AppState, build_router, health_payload, parity_contracts_payload, runtime_state_payload,
    };
    use crate::candidate_write::{
        CandidateChatFinalizeRequest, CandidateChatFinalizeResponse,
        CandidateMemoryCompressionRequest, CandidateMemoryCompressionResponse,
        CandidateMemoryWritebackExecuteRequest, CandidateMemoryWritebackExecuteResponse,
        CandidateMemoryUpdateEvent, CandidateMemoryVectorRecordRequest,
        CandidateMemoryVectorStoreRequest, CandidateMemoryVectorStoreResponse,
        CandidateMemoryWritebackEmbedRequest, CandidateMemoryWritebackEmbedResponse,
        CandidateMemoryWritebackPrepareRequest, CandidateMemoryWritebackPrepareResponse,
        CandidateMemoryWritebackProgressRequest, CandidateMemoryWritebackProgressResponse,
        CandidateMemoryWritebackStatus, CandidateMessageContentRequest,
        CandidateMessageContentResponse, CandidateMessageStartRequest,
        CandidateMessageStartResponse, CandidateTextGenerateRequest,
        CandidateTextGenerateResponse, CandidateTokenLedgerEntry, CandidateTokenUsageEvent,
        CandidateWriteError, CandidateWritePort,
    };
    use blackbox_runtime_kernel::{
        ChatStreamWritePlan, MemoryWritebackCommand, RuntimeMode, TokenUsageLedgerWrite,
    };

    #[derive(Default)]
    struct StubCandidateWritePort;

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
            payload.candidate_domains,
            vec![
                "chat_message_stream",
                "token_usage_ledger",
                "memory_writeback",
            ]
        );
    }

    #[tokio::test]
    async fn runtime_state_payload_exposes_candidate_write_mode_and_rust_owner() {
        let payload = runtime_state_payload(RuntimeMode::CandidateWrite);
        assert_eq!(payload.runtime_mode, "candidate_write");
        assert_eq!(payload.write_owner, "rust");
        assert!(payload.production_write_allowed);
    }

    #[tokio::test]
    async fn router_serves_health() {
        let app = build_router(AppState {
            ownership_mode: RuntimeMode::ReadOnlyParity,
            candidate_write: None,
        });
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .uri("/health")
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
    async fn router_serves_internal_runtime_state() {
        let app = build_router(AppState {
            ownership_mode: RuntimeMode::ReadOnlyParity,
            candidate_write: None,
        });
        let response = app
            .oneshot(
                axum::http::Request::builder()
                    .uri("/_internal/runtime-state")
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
            json,
            serde_json::json!({
                "runtime_mode": "read_only_parity",
                "write_owner": "python",
                "production_write_allowed": false,
                "candidate_domains": [
                    "chat_message_stream",
                    "token_usage_ledger",
                    "memory_writeback"
                ]
            })
        );
    }

    #[tokio::test]
    async fn health_rejects_non_get_methods() {
        let app = build_router(AppState {
            ownership_mode: RuntimeMode::Shadow,
            candidate_write: None,
        });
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

    #[test]
    fn parity_contracts_payload_reports_gate_safe_catalog() {
        let payload = parity_contracts_payload();
        assert_eq!(payload.write_owner, "python");
        assert!(!payload.production_write_allowed);
        assert_eq!(
            payload.runtime_modes,
            vec!["disabled", "shadow", "read_only_parity", "candidate_write"]
        );
        assert!(payload.async_job_statuses.contains(&"pending"));
        assert!(payload.chat_sse_events.contains(&"message_start"));
        assert!(payload.memory_recall_steps.contains(&"vector_retrieval"));
        assert_eq!(
            payload.memory_retrieve_required_filters,
            vec!["user_id", "character_id"]
        );
        assert_eq!(payload.memory_retrieve_format_prefix, "- ");
        assert_eq!(payload.auth_token_kinds, vec!["access", "refresh"]);
        assert!(
            payload
                .provider_adapter_kinds
                .contains(&"openai_compat_litellm")
        );
        assert_eq!(
            payload.candidate_write_domains,
            vec![
                "chat_message_stream",
                "token_usage_ledger",
                "memory_writeback",
            ]
        );
    }

    #[tokio::test]
    async fn router_serves_internal_parity_contracts() {
        let app = build_router(AppState {
            ownership_mode: RuntimeMode::ReadOnlyParity,
            candidate_write: None,
        });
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
            serde_json::json!([
                "chat_message_stream",
                "token_usage_ledger",
                "memory_writeback"
            ])
        );
    }

    #[tokio::test]
    async fn candidate_write_message_start_requires_configured_service() {
        let app = build_router(AppState {
            ownership_mode: RuntimeMode::CandidateWrite,
            candidate_write: None,
        });
        let body = serde_json::json!({
            "conversation_id": "00000000-0000-0000-0000-000000000001",
            "parent_id": "00000000-0000-0000-0000-000000000002",
            "regen_group_id": null
        });
        let response = app
            .oneshot(
                axum::http::Request::builder()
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
        let app = build_router(AppState {
            ownership_mode: RuntimeMode::CandidateWrite,
            candidate_write: Some(Arc::new(StubCandidateWritePort)),
        });

        let start_body = serde_json::json!({
            "conversation_id": "00000000-0000-0000-0000-000000000010",
            "parent_id": "00000000-0000-0000-0000-000000000011",
            "regen_group_id": "00000000-0000-0000-0000-000000000012"
        });
        let start_response = app
            .clone()
            .oneshot(
                axum::http::Request::builder()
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
                axum::http::Request::builder()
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
        })
        .expect("content body should serialize");
        let content_response = app
            .clone()
            .oneshot(
                axum::http::Request::builder()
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
                axum::http::Request::builder()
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
                axum::http::Request::builder()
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
        })
        .expect("text body should serialize");
        let text_response = app
            .clone()
            .oneshot(
                axum::http::Request::builder()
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
                axum::http::Request::builder()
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
                axum::http::Request::builder()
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
                axum::http::Request::builder()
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
                Uuid::parse_str("00000000-0000-0000-0000-000000000666")
                    .expect("uuid should parse"),
            ),
            max_chunk_chars: 2000,
        })
        .expect("execute body should serialize");
        let execute_response = app
            .oneshot(
                axum::http::Request::builder()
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
    }
}
