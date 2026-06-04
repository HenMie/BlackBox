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
    routing::{get, patch, post},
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
            get(characters::get_character).delete(characters::delete_character),
        )
        .route(
            "/api/v1/characters/{character_id}/memory-toggles",
            patch(characters::update_memory_toggles),
        )
        .route(
            "/api/v1/conversations",
            get(conversations::list_conversations),
        )
        .route(
            "/api/v1/conversations/{conversation_id}",
            get(conversations::get_conversation),
        )
        .route(
            "/api/v1/conversations/{conversation_id}/messages",
            get(conversations::list_messages),
        )
        .route(
            "/api/v1/conversations/{conversation_id}/branches",
            get(conversations::list_branches),
        )
        .route(
            "/api/v1/providers/credentials",
            get(providers::list_credentials).post(providers::create_credential),
        )
        .route(
            "/api/v1/providers/credentials/{credential_id}",
            get(providers::get_credential).delete(providers::delete_credential),
        )
        .route(
            "/api/v1/providers/credentials/{credential_id}/validate",
            post(providers::validate_credential),
        )
        .route("/api/v1/prompts/variables", get(prompts::list_variables))
        .route(
            "/api/v1/prompts/render-preview",
            post(prompts::render_preview),
        )
        .route(
            "/api/v1/prompts/templates",
            get(prompts::list_templates).post(prompts::create_template),
        )
        .route(
            "/api/v1/prompts/templates/{template_id}",
            get(prompts::get_template)
                .patch(prompts::update_template)
                .delete(prompts::delete_template),
        )
        .route(
            "/api/v1/prompts/templates/{template_id}/duplicate",
            post(prompts::duplicate_template),
        )
        .route(
            "/api/v1/prompts/templates/{template_id}/blocks",
            get(prompts::list_template_blocks).post(prompts::create_block),
        )
        .route(
            "/api/v1/prompts/blocks/{block_id}",
            patch(prompts::update_block).delete(prompts::delete_block),
        )
        .route(
            "/api/v1/prompts/templates/{template_id}/blocks/reorder",
            post(prompts::reorder_blocks),
        )
        .route(
            "/api/v1/prompts/templates/{template_id}/bound-characters",
            get(prompts::get_template_bound_characters),
        )
        .route(
            "/api/v1/prompt-schemes",
            get(prompts::list_schemes).post(prompts::create_scheme),
        )
        .route(
            "/api/v1/prompt-schemes/{scheme_id}",
            get(prompts::get_scheme)
                .patch(prompts::update_scheme)
                .delete(prompts::delete_scheme),
        )
        .route(
            "/api/v1/prompt-schemes/{scheme_id}/bound-characters",
            get(prompts::get_scheme_bound_characters),
        )
        .route("/api/v1/model-presets", get(prompts::list_model_presets))
        .route(
            "/api/v1/model-presets/{preset_id}",
            get(prompts::get_model_preset),
        )
        .route(
            "/api/v1/model-presets/{preset_id}/validate",
            post(prompts::validate_model_preset),
        )
        .route(
            "/api/v1/settings/models",
            get(prompts::list_settings_models),
        )
        .route(
            "/api/v1/settings/models/{task_type}",
            get(prompts::get_settings_model).patch(prompts::update_settings_model),
        )
        .route(
            "/api/v1/memory/vectors/{character_id}",
            get(memory::list_vectors).delete(memory::clear_vectors),
        )
        .route(
            "/api/v1/memory/vectors/{character_id}/page",
            get(memory::list_vectors_page),
        )
        .route(
            "/api/v1/memory/vectors/{character_id}/{vector_id}",
            get(memory::get_vector_detail),
        )
        .route(
            "/api/v1/memory/table-schemes",
            get(memory::list_table_schemes),
        )
        .route(
            "/api/v1/memory/table-fill/schemes",
            get(memory::list_table_fill_schemes),
        )
        .route("/api/v1/media", get(media::list_media_assets))
        .route("/api/v1/media/upload", post(media::upload_ownership_guard))
        .route(
            "/api/v1/media/{media_id}",
            get(media::serve_media_file).delete(media::delete_ownership_guard),
        )
        .route("/api/v1/diary", get(diary::get_diary_by_date))
        .route("/api/v1/diary/list", get(diary::list_diary_entries))
        .route("/api/v1/diary/dates", get(diary::list_diary_dates))
        .route("/api/v1/moments/feed", get(moments::get_moments_feed))
        .route(
            "/api/v1/moments/{moment_id}/interactions",
            get(moments::list_interactions),
        )
        .route(
            "/api/v1/admin/system-settings",
            get(admin::read_system_settings).patch(admin::update_system_settings),
        )
        .route("/api/v1/admin/stats", get(admin::read_admin_stats))
        .route("/api/v1/admin/users", get(admin::read_admin_users))
        .route("/api/v1/admin/users/{user_id}", get(admin::read_admin_user))
        .route(
            "/api/v1/admin/model-presets",
            get(admin::read_admin_model_presets),
        )
        .route(
            "/api/v1/admin/model-presets/{preset_id}",
            get(admin::read_admin_model_preset),
        )
        .route(
            "/api/v1/admin/model-task-defaults",
            get(admin::read_admin_model_task_defaults),
        )
        .route(
            "/api/v1/admin/model-task-defaults/{task_type}",
            get(admin::read_admin_model_task_default).patch(admin::update_admin_model_task_default),
        )
        .route(
            "/api/v1/admin/audit-logs",
            get(admin::read_admin_audit_logs),
        )
        .route(
            "/api/v1/admin/error-logs/stats",
            get(admin::read_error_log_stats),
        )
        .route(
            "/api/v1/admin/error-logs",
            get(admin::read_error_logs).delete(admin::delete_error_logs),
        )
        .route(
            "/api/v1/admin/error-logs/cleanup",
            post(admin::cleanup_error_logs),
        )
        .route(
            "/api/v1/admin/error-logs/{error_id}",
            get(admin::read_error_log),
        )
        .route(
            "/api/v1/calendar/{character_id}",
            get(calendar::get_calendar_month),
        )
        .route(
            "/api/v1/calendar/{character_id}/anniversaries",
            post(calendar::create_anniversary),
        )
        .route(
            "/api/v1/calendar/{character_id}/anniversaries/{event_id}",
            patch(calendar::update_anniversary).delete(calendar::delete_anniversary),
        )
        .route(
            "/api/v1/stickers/packs",
            get(stickers::list_packs).post(stickers::create_pack),
        )
        .route(
            "/api/v1/stickers/packs/{pack_id}",
            get(stickers::get_pack)
                .patch(stickers::update_pack)
                .delete(stickers::delete_pack),
        )
        .route(
            "/api/v1/stickers/packs/{pack_id}/stickers",
            post(stickers::add_sticker),
        )
        .route(
            "/api/v1/stickers/stickers/{sticker_id}",
            patch(stickers::update_sticker).delete(stickers::delete_sticker),
        )
        .route("/api/v1/stickers/auto-tag", post(stickers::auto_tag))
        .route("/api/v1/stickers/search", get(stickers::search_stickers))
        .route("/api/v1/stickers/match", get(stickers::match_sticker))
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
