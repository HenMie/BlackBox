use axum::{Json, Router, routing::get};
use blackbox_auth::TokenKind;
use blackbox_provider_gateway::AdapterKind;
use blackbox_runtime_kernel::{
    AsyncJobStatus, CandidateWriteDomain, ChatSseEventName, MEMORY_RETRIEVE_CONTRACT,
    MemoryRecallStep, OwnershipGate, RuntimeMode,
};
use serde::Serialize;

#[derive(Debug, Clone, Copy)]
pub struct AppState {
    pub ownership_mode: RuntimeMode,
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
            "/_internal/parity-contracts",
            get(|| async move { Json(parity_contracts_payload()) }),
        )
        .route(
            "/_internal/runtime-state",
            get(move || async move { Json(runtime_state_payload(state.ownership_mode)) }),
        )
}

#[cfg(test)]
mod tests {
    use axum::body::{Body, to_bytes};
    use axum::http::{Method, StatusCode};
    use serde_json::Value;
    use tower::ServiceExt;

    use super::{
        AppState, build_router, health_payload, parity_contracts_payload, runtime_state_payload,
    };
    use blackbox_runtime_kernel::RuntimeMode;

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
}
