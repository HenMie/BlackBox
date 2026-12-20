pub mod admin;
pub mod admin_model_providers;
pub mod auth;
pub mod backup;
pub mod calendar;
pub mod characters;
pub mod conversations;
pub(crate) mod cursor;
pub mod diary;
pub mod error;
pub mod error_reports;
pub(crate) mod idempotency;
pub mod media;
pub mod memory;
pub mod middleware;
pub mod model_catalog;
pub mod model_config;
pub mod moments;
pub mod openapi;
pub mod prompts;
pub mod providers;
pub mod run_journal;
pub mod social;
pub mod stickers;
pub mod structured_messages;
pub mod token_usage;
pub mod user_profiles;

use axum::{
    Router,
    routing::{delete, get, patch, post, put},
};

use crate::app::AppState;

pub fn build_public_api_router() -> Router<AppState> {
    Router::new()
        .route("/api/v1/social/tasks", get(social::list_social_tasks))
        .route(
            "/api/v1/social/tasks/{task_id}/notification",
            get(social::get_notification),
        )
        .route(
            "/api/v1/social/tasks/{task_id}/notification/retry",
            post(social::retry_notification),
        )
        .route("/api/v1/social/schedules", get(social::get_schedule_state))
        .route(
            "/api/v1/moments/{moment_id}",
            get(moments::get_moment).delete(moments::delete_moment),
        )
        .route(
            "/api/v1/social/tasks/{task_id}",
            get(social::get_social_task),
        )
        .route(
            "/api/v1/social/tasks/{task_id}/retry",
            post(social::retry_social_task),
        )
        .route("/api/v1/auth/register", post(auth::register))
        .route("/api/v1/auth/login", post(auth::login))
        .route("/api/v1/auth/refresh", post(auth::refresh))
        .route("/api/v1/auth/logout", post(auth::logout))
        .route("/api/v1/auth/logout-all", post(auth::logout_all))
        .route("/api/v1/auth/change-password", post(auth::change_password))
        .route("/api/v1/auth/me", get(auth::get_me).patch(auth::update_me))
        .route("/api/v1/auth/me/bark-test", post(auth::test_bark))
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
        .route(
            "/api/v1/characters",
            get(characters::list_characters).post(characters::create_character),
        )
        .route(
            "/api/v1/characters/{character_id}",
            get(characters::get_character)
                .patch(characters::update_character)
                .delete(characters::delete_character),
        )
        .route(
            "/api/v1/characters/{character_id}/automation",
            put(characters::replace_character_automation),
        )
        .route(
            "/api/v1/conversations",
            get(conversations::list_conversations).post(conversations::create_conversation),
        )
        .route(
            "/api/v1/conversations/{conversation_id}",
            get(conversations::get_conversation)
                .patch(conversations::update_conversation)
                .delete(conversations::delete_conversation),
        )
        .route(
            "/api/v1/conversations/{conversation_id}/messages",
            get(structured_messages::list_messages),
        )
        .route(
            "/api/v1/conversations/{conversation_id}/messages/search",
            get(conversations::search_conversation_messages),
        )
        .route(
            "/api/v1/conversations/{conversation_id}/bookmarks",
            get(conversations::list_bookmarked_messages),
        )
        .route(
            "/api/v1/conversations/{conversation_id}/export",
            get(conversations::export_conversation),
        )
        .route(
            "/api/v1/conversations/{conversation_id}/messages/{message_id}",
            put(structured_messages::upsert_message)
                .patch(structured_messages::edit_message)
                .delete(structured_messages::delete_message),
        )
        .route(
            "/api/v1/conversations/{conversation_id}/messages/{message_id}/bookmark",
            patch(conversations::set_message_bookmark),
        )
        .route(
            "/api/v1/conversations/{conversation_id}/branches/head",
            post(structured_messages::update_branch_head),
        )
        .route(
            "/api/v1/conversations/{conversation_id}/runs",
            post(structured_messages::create_run),
        )
        .route(
            "/api/v1/conversations/{conversation_id}/runs/{assistant_message_id}/cancel",
            post(run_journal::cancel_run),
        )
        .route(
            "/api/v1/conversations/{conversation_id}/messages/delete-from",
            post(structured_messages::delete_messages_from),
        )
        .route(
            "/api/v1/conversations/{conversation_id}/import",
            post(conversations::import_chat_history),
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
            "/api/v1/settings/models",
            get(prompts::list_settings_models),
        )
        .route(
            "/api/v1/settings/models/{task_type}",
            get(prompts::get_settings_model).patch(prompts::update_settings_model),
        )
        .route(
            "/api/v1/memory/{character_id}/overview",
            get(memory::overview),
        )
        .route(
            "/api/v1/memory/{character_id}/query",
            post(memory::query_memory),
        )
        .route(
            "/api/v1/memory/{character_id}/memories",
            get(memory::list_memories).post(memory::create_manual_memory),
        )
        .route(
            "/api/v1/memory/{character_id}/memories/{resource_id}",
            get(memory::get_memory).patch(memory::update_memory),
        )
        .route(
            "/api/v1/memory/{character_id}/memories/{resource_id}/history",
            get(memory::memory_history),
        )
        .route(
            "/api/v1/memory/{character_id}/memories/{resource_id}/observations",
            delete(memory::clear_memory_observations),
        )
        .route(
            "/api/v1/memory/{character_id}/documents",
            get(memory::list_documents),
        )
        .route(
            "/api/v1/memory/{character_id}/documents/{resource_id}",
            get(memory::get_document)
                .patch(memory::update_document)
                .delete(memory::delete_document),
        )
        .route(
            "/api/v1/memory/{character_id}/documents/{resource_id}/chunks",
            get(memory::document_chunks),
        )
        .route(
            "/api/v1/memory/{character_id}/documents/{resource_id}/reprocess",
            post(memory::reprocess_document),
        )
        .route(
            "/api/v1/memory/{character_id}/mental-models",
            get(memory::list_mental_models).post(memory::create_mental_model),
        )
        .route(
            "/api/v1/memory/{character_id}/mental-models/{resource_id}",
            get(memory::get_mental_model)
                .patch(memory::update_mental_model)
                .delete(memory::delete_mental_model),
        )
        .route(
            "/api/v1/memory/{character_id}/mental-models/{resource_id}/refresh",
            post(memory::refresh_mental_model),
        )
        .route(
            "/api/v1/memory/{character_id}/mental-models/{resource_id}/clear",
            post(memory::clear_mental_model),
        )
        .route(
            "/api/v1/memory/{character_id}/mental-models/{resource_id}/history",
            get(memory::mental_model_history),
        )
        .route(
            "/api/v1/memory/{character_id}/operations",
            get(memory::list_operations),
        )
        .route(
            "/api/v1/memory/{character_id}/operations/{resource_id}",
            get(memory::get_operation).delete(memory::cancel_operation),
        )
        .route(
            "/api/v1/memory/{character_id}/operations/{resource_id}/retry",
            post(memory::retry_operation),
        )
        .route("/api/v1/media", get(media::list_media_assets))
        .route("/api/v1/media/upload", post(media::upload_file))
        .route(
            "/api/v1/media/{media_id}",
            get(media::serve_media_file).delete(media::delete_media),
        )
        .route("/api/v1/diary", get(diary::get_diary_by_date))
        .route("/api/v1/diary/generate", post(diary::generate_diary))
        .route(
            "/api/v1/diary/{entry_id}",
            delete(diary::delete_diary_entry),
        )
        .route(
            "/api/v1/diary/{entry_id}/memory-sync",
            post(diary::retry_diary_memory_sync),
        )
        .route("/api/v1/diary/list", get(diary::list_diary_entries))
        .route(
            "/api/v1/diary/recent",
            get(diary::list_recent_diary_entries),
        )
        .route("/api/v1/diary/dates", get(diary::list_diary_dates))
        .route("/api/v1/moments", post(moments::create_user_moment))
        .route("/api/v1/moments/generate", post(moments::generate_moment))
        .route(
            "/api/v1/moments/{moment_id}/memory-sync",
            post(moments::retry_moment_memory_sync),
        )
        .route("/api/v1/moments/feed", get(moments::get_moments_feed))
        .route(
            "/api/v1/moments/{moment_id}/like",
            put(moments::set_moment_like),
        )
        .route(
            "/api/v1/moments/{moment_id}/comment",
            post(moments::comment_on_moment),
        )
        .route(
            "/api/v1/moments/{moment_id}/interactions",
            get(moments::list_interactions),
        )
        .route(
            "/api/v1/moments/{moment_id}/interactions/{interaction_id}",
            delete(moments::delete_moment_interaction),
        )
        .route(
            "/api/v1/admin/system-settings",
            get(admin::read_system_settings).patch(admin::update_system_settings),
        )
        .route(
            "/api/v1/admin/hindsight-config",
            get(admin::read_hindsight_config),
        )
        .route("/api/v1/admin/stats", get(admin::read_admin_stats))
        .route(
            "/api/v1/admin/usage/summary",
            get(admin::read_admin_usage_summary),
        )
        .route(
            "/api/v1/admin/users",
            get(admin::read_admin_users).post(admin::create_admin_user),
        )
        .route(
            "/api/v1/admin/users/{user_id}",
            get(admin::read_admin_user)
                .patch(admin::update_admin_user)
                .delete(admin::delete_admin_user),
        )
        .route(
            "/api/v1/admin/users/{user_id}/reset-password",
            post(admin::reset_admin_user_password),
        )
        .route(
            "/api/v1/admin/users/{user_id}/revoke-sessions",
            post(admin::revoke_admin_user_sessions),
        )
        .route(
            "/api/v1/admin/model-presets",
            get(admin::read_admin_model_presets).post(admin::create_admin_model_preset),
        )
        .route(
            "/api/v1/admin/model-providers",
            get(admin_model_providers::list_provider_configs)
                .post(admin_model_providers::create_provider_config),
        )
        .route(
            "/api/v1/admin/model-providers/{config_id}",
            patch(admin_model_providers::update_provider_config)
                .delete(admin_model_providers::delete_provider_config),
        )
        .route(
            "/api/v1/admin/model-providers/{config_id}/impact",
            get(admin_model_providers::get_provider_config_impact),
        )
        .route(
            "/api/v1/admin/model-providers/{config_id}/validate",
            post(admin_model_providers::validate_provider_config),
        )
        .route(
            "/api/v1/admin/model-providers/{config_id}/decrypt",
            post(admin_model_providers::decrypt_provider_config),
        )
        .route(
            "/api/v1/admin/model-providers/{config_id}/discover-models",
            post(admin_model_providers::discover_provider_models_handler),
        )
        .route(
            "/api/v1/admin/model-providers/{config_id}/models",
            get(admin_model_providers::list_model_entries)
                .post(admin_model_providers::create_model_entry),
        )
        .route(
            "/api/v1/admin/model-providers/{config_id}/models/{model_id}",
            patch(admin_model_providers::update_model_entry)
                .delete(admin_model_providers::delete_model_entry),
        )
        .route(
            "/api/v1/admin/model-presets/{preset_id}",
            get(admin::read_admin_model_preset)
                .patch(admin::update_admin_model_preset)
                .delete(admin::delete_admin_model_preset),
        )
        .route(
            "/api/v1/admin/model-presets/{preset_id}/impact",
            get(admin::read_admin_model_preset_impact),
        )
        .route(
            "/api/v1/admin/model-presets/{preset_id}/validate",
            post(admin::validate_admin_model_preset),
        )
        .route(
            "/api/v1/admin/model-presets/{preset_id}/decrypt",
            post(admin::decrypt_admin_model_preset_key),
        )
        .route(
            "/api/v1/admin/model-task-defaults",
            get(admin::read_admin_model_task_defaults),
        )
        .route(
            "/api/v1/admin/model-task-defaults/{task_type}",
            get(admin::read_admin_model_task_default)
                .patch(admin::update_admin_model_task_default)
                .delete(admin::clear_admin_model_task_default),
        )
        .route(
            "/api/v1/admin/model-catalog/status",
            get(model_catalog::read_status),
        )
        .route(
            "/api/v1/admin/model-catalog/sync",
            post(model_catalog::sync_now),
        )
        .route(
            "/api/v1/admin/model-catalog/providers",
            get(model_catalog::list_providers),
        )
        .route(
            "/api/v1/admin/model-catalog/models",
            get(model_catalog::list_models),
        )
        .route(
            "/api/v1/admin/model-catalog/match",
            get(model_catalog::match_models),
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
            get(admin::read_error_log).delete(admin::delete_error_log),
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
            "/api/v1/calendar/{character_id}/anniversaries/{event_id}/memory-sync",
            post(calendar::retry_anniversary_memory_sync),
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
        .route("/api/v1/data/import", post(backup::trigger_import))
        .route(
            "/api/v1/data/export/{job_id}/download",
            get(backup::download_export),
        )
        .route("/api/v1/data/backups", get(backup::get_backup_list))
        .route("/api/v1/data/exports", get(backup::get_export_history))
        .route("/api/v1/data/jobs/{job_id}", get(backup::get_job_status))
}
