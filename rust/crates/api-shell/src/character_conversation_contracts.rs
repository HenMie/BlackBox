use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CharacterConversationSurfaceContract {
    pub route_family: String,
    pub phase_f_batch: String,
    pub python_routers: Vec<String>,
    pub rust_internal_helpers: Vec<String>,
    pub rust_public_router: Option<String>,
    pub gateway_surface: String,
    pub traffic_owner: String,
    pub db_write_owner: String,
    pub job_emitter_owner: String,
    pub rollback_target: String,
    pub parity_status: String,
    pub cutover_ready: bool,
    pub stop_line: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CharacterConversationContracts {
    pub surfaces: Vec<CharacterConversationSurfaceContract>,
    pub non_claims: Vec<String>,
}

pub fn character_conversation_contracts() -> CharacterConversationContracts {
    CharacterConversationContracts {
        surfaces: vec![
            CharacterConversationSurfaceContract {
                route_family: "/api/v1/characters".to_string(),
                phase_f_batch: "F-C characters after contract parity and permission rollback proof"
                    .to_string(),
                python_routers: vec!["backend/app/routers/characters.py".to_string()],
                rust_internal_helpers: vec![
                    "/_internal/characters/read-contracts".to_string(),
                    "/_internal/characters/error/not-found/materialize".to_string(),
                    "/_internal/character-memory/recall/create-payload".to_string(),
                    "/_internal/character-memory/recall/update-payload".to_string(),
                    "/_internal/character-memory/recall/response-payload".to_string(),
                    "/_internal/character-memory/toggles/apply".to_string(),
                ],
                rust_public_router: Some(
                    "GET /api/v1/characters, GET /api/v1/characters/{character_id}, and PATCH /api/v1/characters/{character_id}/memory-toggles in rust/crates/api-shell/src/public_api/mod.rs".to_string(),
                ),
                gateway_surface: "broad location /api/ -> DEFAULT_API_UPSTREAM; direct Rust sidecar has no nginx exception".to_string(),
                traffic_owner: "Python".to_string(),
                db_write_owner: "Python".to_string(),
                job_emitter_owner: "Python where side effects exist".to_string(),
                rollback_target: "Python".to_string(),
                parity_status:
                    "read/error/memory-toggle/memory-recall helper contracts plus direct Rust sidecar GET list/detail plus memory-toggle PATCH route registration; production route-family owner remains Python"
                        .to_string(),
                cutover_ready: false,
                stop_line:
                    "Character direct Rust sidecar GET plus memory-toggle PATCH registration and helper contracts do not migrate production gateway traffic, character CRUD create/update/delete writes beyond memory toggles, permission-write behavior, memory write side effects, broad /api, or Python retirement."
                        .to_string(),
            },
            CharacterConversationSurfaceContract {
                route_family: "/api/v1/conversations + chat import".to_string(),
                phase_f_batch:
                    "F-C conversations/SSE after route-family parity and rollback proof"
                        .to_string(),
                python_routers: vec![
                    "backend/app/routers/conversations.py".to_string(),
                    "backend/app/routers/chat_import.py".to_string(),
                ],
                rust_internal_helpers: vec![
                    "/_internal/conversations/read-contracts".to_string(),
                    "/_internal/conversations/message-history/read-contracts".to_string(),
                    "/_internal/conversations/error/not-found/materialize".to_string(),
                    "/_internal/conversations/error/message-not-found/materialize".to_string(),
                    "/_internal/candidate-write/message-start".to_string(),
                    "/_internal/candidate-write/chat-finalize".to_string(),
                    "/_internal/candidate-write/message-content".to_string(),
                ],
                rust_public_router: Some(
                    "GET /api/v1/conversations, GET /api/v1/conversations/{conversation_id}, GET /api/v1/conversations/{conversation_id}/messages, and GET /api/v1/conversations/{conversation_id}/branches in rust/crates/api-shell/src/public_api/mod.rs".to_string(),
                ),
                gateway_surface: "broad location /api/ -> DEFAULT_API_UPSTREAM; direct Rust sidecar has no nginx exception".to_string(),
                traffic_owner: "Python".to_string(),
                db_write_owner:
                    "Python public route with narrow Rust candidate_write internals for approved chat write primitives"
                        .to_string(),
                job_emitter_owner: "Python public route".to_string(),
                rollback_target: "Python".to_string(),
                parity_status:
                    "fixture/parity prep plus direct Rust sidecar conversation list/detail/messages/branches GET route registration exists; public SSE/import/write route-family owner remains Python"
                        .to_string(),
                cutover_ready: false,
                stop_line:
                    "Conversation direct Rust read sidecar registration, Rust helpers, and chat candidate_write internals do not migrate production /api/v1/conversations traffic, chat import, SSE event ownership, message write/regeneration route ownership, broad /api, or Python retirement."
                        .to_string(),
            },
        ],
        non_claims: vec![
            "not public /api/v1/characters cutover".to_string(),
            "not character CRUD create/update/delete or memory-write ownership transfer".to_string(),
            "not public /api/v1/conversations or chat import cutover".to_string(),
            "not conversation/message write/regeneration or SSE ownership transfer".to_string(),
            "not broad public /api cutover".to_string(),
            "not storage/artifact ownership handoff".to_string(),
            "not Python retirement".to_string(),
        ],
    }
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::{CharacterConversationContracts, character_conversation_contracts};
    use crate::{
        character_read_contracts, conversation_read_contracts, message_history_read_contracts,
    };

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn character_conversation_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("character_conversation_contracts.json"))
            .expect("fixture should exist");
        let contracts: CharacterConversationContracts =
            serde_json::from_str(&raw).expect("fixture should be valid json");

        assert_eq!(character_conversation_contracts(), contracts);
    }

    #[test]
    fn character_conversation_contracts_keep_f_c_prep_below_public_cutover() {
        let contracts = character_conversation_contracts();

        assert_eq!(contracts.surfaces.len(), 2);
        assert!(contracts.surfaces.iter().all(|surface| {
            surface.phase_f_batch.starts_with("F-C ")
                && surface.traffic_owner == "Python"
                && surface.rollback_target == "Python"
                && !surface.cutover_ready
                && !surface.rust_internal_helpers.is_empty()
        }));
        let character = contracts
            .surfaces
            .iter()
            .find(|surface| surface.route_family == "/api/v1/characters")
            .expect("character surface");
        assert_eq!(
            character.rust_public_router.as_deref(),
            Some(
                "GET /api/v1/characters, GET /api/v1/characters/{character_id}, and PATCH /api/v1/characters/{character_id}/memory-toggles in rust/crates/api-shell/src/public_api/mod.rs"
            )
        );
        assert_eq!(
            character.gateway_surface,
            "broad location /api/ -> DEFAULT_API_UPSTREAM; direct Rust sidecar has no nginx exception"
        );
        let conversation = contracts
            .surfaces
            .iter()
            .find(|surface| surface.route_family == "/api/v1/conversations + chat import")
            .expect("conversation surface");
        assert_eq!(
            conversation.rust_public_router.as_deref(),
            Some(
                "GET /api/v1/conversations, GET /api/v1/conversations/{conversation_id}, GET /api/v1/conversations/{conversation_id}/messages, and GET /api/v1/conversations/{conversation_id}/branches in rust/crates/api-shell/src/public_api/mod.rs"
            )
        );
        assert_eq!(
            conversation.gateway_surface,
            "broad location /api/ -> DEFAULT_API_UPSTREAM; direct Rust sidecar has no nginx exception"
        );
        assert!(
            contracts
                .surfaces
                .iter()
                .find(|surface| surface.route_family == "/api/v1/conversations + chat import")
                .expect("conversation surface")
                .stop_line
                .contains("SSE event ownership")
        );
        assert!(
            contracts
                .non_claims
                .iter()
                .any(|claim| claim == "not broad public /api cutover")
        );
        assert!(
            contracts
                .non_claims
                .iter()
                .any(|claim| claim == "not Python retirement")
        );
    }

    #[test]
    fn character_conversation_contracts_anchor_existing_helper_truth() {
        assert_eq!(
            character_read_contracts().detail_response.name,
            "Test Character"
        );
        assert_eq!(
            conversation_read_contracts().list_response[0].message_count,
            3
        );
        assert_eq!(
            message_history_read_contracts().messages[0]
                .thinking
                .as_deref(),
            Some("internal chain")
        );
    }

    #[test]
    fn character_conversation_fixture_round_trips_as_json_object() {
        let raw = fs::read_to_string(fixture_path("character_conversation_contracts.json"))
            .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");
        assert!(
            json.is_object(),
            "character/conversation contracts should stay object-shaped"
        );
    }
}
