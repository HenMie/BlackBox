pub mod auth;
pub mod error;
pub mod middleware;

use axum::{
    Router,
    routing::{get, post},
};

use crate::app::AppState;

pub fn build_public_api_router() -> Router<AppState> {
    Router::new()
        .route("/api/v1/auth/register", post(auth::register))
        .route("/api/v1/auth/login", post(auth::login))
        .route("/api/v1/auth/refresh", post(auth::refresh))
        .route("/api/v1/auth/me", get(auth::get_me).patch(auth::update_me))
        .route("/api/v1/auth/register-status", get(auth::register_status))
}
