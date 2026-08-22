//! OpenAPI contract for the public HTTP API.
//!
//! Scope is the MVP surface consumed by the iOS client. SSE streaming
//! semantics and the event catalog for `POST /api/v1/conversations/{id}/runs`
//! are documented in `docs/backend-rust/openapi-mvp.md` because OpenAPI cannot
//! type per-event SSE frames.

use utoipa::openapi::security::{HttpAuthScheme, HttpBuilder, SecurityScheme};
use utoipa::{Modify, OpenApi};

use super::{
    auth, characters, conversations, error_reports, media, memory, prompts, structured_messages,
    user_profiles,
};

#[derive(OpenApi)]
#[openapi(
    info(
        title = "BlackBox Public API",
        version = "0.1.0",
        description = "MVP contract for the iOS client. Authenticated endpoints expect `Authorization: Bearer <access_token>`. Cursor pagination uses `?cursor=&limit=` and returns `next_cursor`/`has_more`. Mutating endpoints listed in docs/backend-rust/openapi-mvp.md require an `Idempotency-Key` header."
    ),
    paths(
        auth::register,
        auth::login,
        auth::refresh,
        auth::logout,
        auth::get_me,
        auth::update_me,
        auth::register_status,
        characters::list_characters,
        characters::create_character,
        characters::get_character,
        characters::update_character,
        characters::delete_character,
        conversations::list_conversations,
        conversations::create_conversation,
        conversations::get_conversation,
        conversations::update_conversation,
        conversations::delete_conversation,
        structured_messages::list_messages,
        structured_messages::upsert_message,
        structured_messages::edit_message,
        structured_messages::delete_message,
        structured_messages::delete_messages_from,
        structured_messages::update_branch_head,
        structured_messages::create_run,
        media::upload_file,
        media::serve_media_file,
        memory::overview,
        memory::list_memories,
        memory::update_memory,
        error_reports::create_error_report,
        prompts::get_settings_model,
        user_profiles::list_profiles,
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
