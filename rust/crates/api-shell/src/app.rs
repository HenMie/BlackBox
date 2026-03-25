use axum::{Json, Router, routing::get};
use blackbox_runtime_kernel::{OwnershipGate, RuntimeMode};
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
}

pub fn health_payload() -> HealthPayload {
    HealthPayload { status: "ok" }
}

pub fn runtime_state_payload(mode: RuntimeMode) -> RuntimeStatePayload {
    RuntimeStatePayload {
        runtime_mode: match mode {
            RuntimeMode::Shadow => "shadow",
            RuntimeMode::ReadOnlyParity => "read_only_parity",
        },
        write_owner: "python",
    }
}

pub fn build_router(state: AppState) -> Router {
    let _gate = OwnershipGate::new(state.ownership_mode);
    Router::new()
        .route("/health", get(|| async move { Json(health_payload()) }))
        .route("/_internal/runtime-state", get(move || async move {
            Json(runtime_state_payload(state.ownership_mode))
        }))
}

#[cfg(test)]
mod tests {
    use axum::http::StatusCode;
    use tower::ServiceExt;

    use super::{AppState, build_router, health_payload, runtime_state_payload};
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
    }
}
