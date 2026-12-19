//! OpenAPI contract for the public HTTP API.
//!
//! Scope covers the phase-1 MVP surface plus the phase-2 feature domains
//! (diary, moments, token usage, data backup/export, prompt templates/blocks/schemes,
//! model presets) consumed by the iOS client. SSE streaming semantics and the
//! event catalog for `POST /api/v1/conversations/{id}/runs` are documented in
//! `docs/backend-rust/openapi-mvp.md` because OpenAPI cannot type per-event
//! SSE frames.

use utoipa::openapi::security::{HttpAuthScheme, HttpBuilder, SecurityScheme};
use utoipa::{Modify, OpenApi};

use super::{
    auth, backup, calendar, characters, conversations, diary, error_reports, media, memory,
    moments, prompts, run_journal, social, stickers, structured_messages, token_usage,
    user_profiles,
};

#[derive(OpenApi)]
#[openapi(
    info(
        title = "BlackBox Public API",
        version = "0.1.0",
        description = "Contract for the iOS client (phase 1 MVP + phase 2 domains: diary, moments, usage, data backup/export, prompts, model presets). Authenticated endpoints expect `Authorization: Bearer <access_token>`. Cursor pagination uses `?cursor=&limit=` and returns `next_cursor`/`has_more`; the usage history endpoint uses `?offset=&limit=` instead. Export/backup/restore run as async jobs: start via POST, poll `GET /api/v1/data/jobs/{job_id}`. Mutating endpoints listed in docs/backend-rust/openapi-mvp.md require an `Idempotency-Key` header. Moment comments require `user_profile_id` (identity attribution); each user comment enqueues an AI reply delivered via the feed/interactions endpoints."
    ),
    paths(
        social::list_social_tasks,
        social::get_notification,
        social::retry_notification,
        social::get_schedule_state,
        social::get_social_task,
        social::retry_social_task,
        auth::register,
        auth::login,
        auth::refresh,
        auth::logout,
        auth::logout_all,
        auth::change_password,
        auth::get_me,
        auth::update_me,
        auth::test_bark,
        stickers::create_pack,
        stickers::list_packs,
        stickers::get_pack,
        stickers::update_pack,
        stickers::delete_pack,
        stickers::add_sticker,
        stickers::update_sticker,
        stickers::delete_sticker,
        stickers::auto_tag,
        stickers::search_stickers,
        stickers::match_sticker,
        calendar::get_calendar_month,
        calendar::create_anniversary,
        calendar::update_anniversary,
        calendar::delete_anniversary,
        calendar::retry_anniversary_memory_sync,
        auth::register_status,
        characters::list_characters,
        characters::create_character,
        characters::get_character,
        characters::update_character,
        characters::replace_character_automation,
        characters::delete_character,
        conversations::list_conversations,
        conversations::create_conversation,
        conversations::get_conversation,
        conversations::update_conversation,
        conversations::delete_conversation,
        conversations::import_chat_history,
        conversations::search_conversation_messages,
        conversations::set_message_bookmark,
        conversations::list_bookmarked_messages,
        conversations::export_conversation,
        structured_messages::list_messages,
        structured_messages::upsert_message,
        structured_messages::edit_message,
        structured_messages::delete_message,
        structured_messages::delete_messages_from,
        structured_messages::update_branch_head,
        structured_messages::create_run,
        run_journal::cancel_run,
        media::list_media_assets,
        media::upload_file,
        media::serve_media_file,
        media::delete_media,
        memory::overview,
        memory::query_memory,
        memory::list_memories,
        memory::create_manual_memory,
        memory::update_memory,
        memory::list_mental_models,
        memory::create_mental_model,
        memory::update_mental_model,
        memory::delete_mental_model,
        memory::refresh_mental_model,
        memory::list_operations,
        memory::get_operation,
        memory::retry_operation,
        error_reports::create_error_report,
        prompts::list_settings_models,
        prompts::get_settings_model,
        prompts::update_settings_model,
        user_profiles::list_profiles,
        user_profiles::create_profile,
        user_profiles::update_profile,
        user_profiles::delete_profile,
        user_profiles::set_default,
        diary::get_diary_by_date,
        diary::list_diary_entries,
        diary::list_recent_diary_entries,
        diary::list_diary_dates,
        diary::generate_diary,
        diary::delete_diary_entry,
        diary::retry_diary_memory_sync,
        moments::create_user_moment,
        moments::generate_moment,
        moments::get_moment,
        moments::delete_moment,
        moments::retry_moment_memory_sync,
        moments::get_moments_feed,
        moments::set_moment_like,
        moments::comment_on_moment,
        moments::list_interactions,
        moments::delete_moment_interaction,
        token_usage::token_history,
        token_usage::token_summary,
        token_usage::trigger_aggregate,
        backup::trigger_backup,
        backup::trigger_export,
        backup::trigger_restore,
        backup::trigger_import,
        backup::download_export,
        backup::get_backup_list,
        backup::get_export_history,
        backup::get_job_status,
        prompts::list_variables,
        prompts::render_preview,
        prompts::list_templates,
        prompts::create_template,
        prompts::get_template,
        prompts::update_template,
        prompts::delete_template,
        prompts::duplicate_template,
        prompts::list_template_blocks,
        prompts::create_block,
        prompts::update_block,
        prompts::delete_block,
        prompts::reorder_blocks,
        prompts::get_template_bound_characters,
        prompts::list_schemes,
        prompts::create_scheme,
        prompts::get_scheme,
        prompts::update_scheme,
        prompts::delete_scheme,
        prompts::get_scheme_bound_characters,
        prompts::list_model_presets,
        prompts::get_model_preset,
    ),
    components(
        schemas(structured_messages::MessageHistoryOrder)
    ),
    modifiers(&SecurityAddon)
)]
pub struct ApiDoc;

struct SecurityAddon;

impl Modify for SecurityAddon {
    fn modify(&self, openapi: &mut utoipa::openapi::OpenApi) {
        let Some(components) = openapi.components.as_mut() else {
            return;
        };
        components.add_security_scheme(
            "bearer_auth",
            SecurityScheme::Http(
                HttpBuilder::new()
                    .scheme(HttpAuthScheme::Bearer)
                    .bearer_format("JWT")
                    .build(),
            ),
        );
    }
}

#[cfg(test)]
mod tests {
    use serde_json::Value;
    use utoipa::OpenApi;

    use super::ApiDoc;

    #[test]
    fn ios_contract_uses_non_nullable_optional_display_settings() {
        let document = serde_json::to_value(ApiDoc::openapi()).expect("OpenAPI should serialize");
        let schema = document
            .pointer("/components/schemas/UserUpdate/properties/display_settings")
            .expect("display_settings schema should exist");

        assert_eq!(
            schema.get("$ref").and_then(Value::as_str),
            Some("#/components/schemas/DisplaySettings")
        );
        assert!(schema.get("oneOf").is_none());
        let required = document
            .pointer("/components/schemas/UserUpdate/required")
            .and_then(Value::as_array);
        assert!(
            !required.is_some_and(|fields| fields.iter().any(|field| field == "display_settings"))
        );
    }

    #[test]
    fn sticker_match_contract_separates_match_and_no_match_responses() {
        let document = serde_json::to_value(ApiDoc::openapi()).expect("OpenAPI should serialize");
        let responses = document
            .pointer("/paths/~1api~1v1~1stickers~1match/get/responses")
            .expect("sticker match responses should exist");
        let ok_schema = responses
            .pointer("/200/content/application~1json/schema")
            .expect("200 response schema should exist");

        assert_eq!(
            ok_schema.get("$ref").and_then(Value::as_str),
            Some("#/components/schemas/StickerMatchResult")
        );
        assert!(ok_schema.get("oneOf").is_none());
        assert!(responses.get("204").is_some());
    }

    #[test]
    fn memory_2_0_openapi_contract_exposes_paths_filters_and_schemas() {
        let document = serde_json::to_value(ApiDoc::openapi()).expect("OpenAPI should serialize");
        let paths = document
            .get("paths")
            .and_then(Value::as_object)
            .expect("paths object");
        for path in [
            "/api/v1/memory/{character_id}/query",
            "/api/v1/memory/{character_id}/mental-models",
            "/api/v1/memory/{character_id}/mental-models/{resource_id}",
            "/api/v1/memory/{character_id}/mental-models/{resource_id}/refresh",
            "/api/v1/memory/{character_id}/operations",
            "/api/v1/memory/{character_id}/operations/{resource_id}",
            "/api/v1/memory/{character_id}/operations/{resource_id}/retry",
        ] {
            assert!(paths.contains_key(path), "missing OpenAPI path {path}");
        }

        let list_params = document
            .pointer("/paths/~1api~1v1~1memory~1{character_id}~1memories/get/parameters")
            .and_then(Value::as_array)
            .expect("list_memories parameters");
        for param_name in [
            "q",
            "types",
            "tags",
            "tags_match",
            "status",
            "limit",
            "offset",
        ] {
            assert!(
                list_params
                    .iter()
                    .any(|p| p.get("name").and_then(Value::as_str) == Some(param_name)),
                "missing list_memories query param {param_name}"
            );
        }

        let schemas = document
            .pointer("/components/schemas")
            .and_then(Value::as_object)
            .expect("schemas object");
        for schema_name in [
            "QueryMemoryRequest",
            "MemoryQueryResponse",
            "MemoryQueryResultItem",
            "MentalModelItem",
            "MentalModelListResponse",
            "MentalModelCreateRequest",
            "MentalModelUpdateRequest",
            "MentalModelRefreshResponse",
            "MemoryOperationItem",
            "MemoryOperationListResponse",
        ] {
            assert!(
                schemas.contains_key(schema_name),
                "missing OpenAPI schema {schema_name}"
            );
        }
    }

    #[test]
    fn media_list_delete_and_settings_models_batch_are_exposed() {
        let document = serde_json::to_value(ApiDoc::openapi()).expect("OpenAPI should serialize");

        let media_list_schema = document
            .pointer("/paths/~1api~1v1~1media/get/responses/200/content/application~1json/schema")
            .expect("GET /api/v1/media 200 schema should exist");
        assert_eq!(
            media_list_schema.get("$ref").and_then(Value::as_str),
            Some("#/components/schemas/MediaPageResponse")
        );
        assert!(
            document
                .pointer("/paths/~1api~1v1~1media~1{media_id}/delete/responses/204")
                .is_some()
        );
        assert!(
            document
                .pointer(
                    "/paths/~1api~1v1~1settings~1models/get/responses/200/content/application~1json/schema"
                )
                .is_some()
        );
        let task_desc = document
            .pointer("/paths/~1api~1v1~1settings~1models~1{task_type}/get/parameters/0/description")
            .and_then(Value::as_str)
            .expect("task_type parameter description should exist");
        assert!(task_desc.contains("vision"));
    }
}
