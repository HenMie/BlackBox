pub mod admin;
pub mod auth;
pub mod backup;
pub mod calendar;
pub mod characters;
pub mod conversations;
pub mod diary;
pub mod error;
pub mod error_reports;
pub mod media;
pub mod memory;
pub mod middleware;
pub mod moments;
pub mod prompts;
pub mod providers;
pub mod stickers;
pub mod token_usage;
pub mod user_profiles;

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
        .route(
            "/api/v1/error-reports",
            post(error_reports::create_error_report),
        )
        .route(
            "/api/v1/usage/tokens/history",
            get(token_usage::token_history),
        )
        .route(
            "/api/v1/usage/tokens/summary",
            get(token_usage::token_summary),
        )
        .route(
            "/api/v1/usage/tokens/aggregate",
            post(token_usage::trigger_aggregate),
        )
        .route(
            "/api/v1/user-profiles",
            get(user_profiles::list_profiles).post(user_profiles::create_profile),
        )
        .route(
            "/api/v1/user-profiles/{profile_id}",
            get(user_profiles::get_profile)
                .patch(user_profiles::update_profile)
                .delete(user_profiles::delete_profile),
        )
        .route(
            "/api/v1/user-profiles/{profile_id}/set-default",
            post(user_profiles::set_default),
        )
        .route("/api/v1/characters", get(characters::list_characters))
        .route(
            "/api/v1/characters/{character_id}",
            get(characters::get_character),
        )
        .route("/api/v1/data/backup", post(backup::trigger_backup))
        .route("/api/v1/data/export", post(backup::trigger_export))
        .route("/api/v1/data/restore", post(backup::trigger_restore))
        .route(
            "/api/v1/data/export/{job_id}/download",
            get(backup::download_export),
        )
        .route("/api/v1/data/backups", get(backup::get_backup_list))
        .route("/api/v1/data/exports", get(backup::get_export_history))
        .route("/api/v1/data/jobs/{job_id}", get(backup::get_job_status))
}
