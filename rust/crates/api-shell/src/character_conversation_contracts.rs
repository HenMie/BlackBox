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
                route_family: "/api/v1/characters memory-toggle writes".to_string(),
                phase_f_batch: "F-C character memory-toggle exact-path exception".to_string(),
                python_routers: vec!["backend/app/routers/characters.py".to_string()],
                rust_internal_helpers: vec!["/_internal/character-memory/toggles/apply".to_string()],
                rust_public_router: Some(
                    "PATCH /api/v1/characters/{character_id}/memory-toggles in rust/crates/api-shell/src/public_api/mod.rs".to_string(),
                ),
                gateway_surface: "PATCH path family /api/v1/characters/{character_id}/memory-toggles -> RUST_API_UPSTREAM; broad location /api/ remains DEFAULT_API_UPSTREAM".to_string(),
                traffic_owner: "hybrid (memory-toggle path regex exception -> Rust; Python router still mounted)".to_string(),
                db_write_owner: "hybrid (Rust public memory-toggle write handler; Python rollback router remains mounted)".to_string(),
                job_emitter_owner: "n/a".to_string(),
                rollback_target: "Python via removing the character memory-toggle regex exception".to_string(),
                parity_status:
                    "memory-toggle helper contract plus direct Rust public PATCH route registration and gateway regex exception; character list/detail reads are tracked as a separate GET/OPTIONS hybrid exception; character CRUD beyond memory toggles remains Python"
                        .to_string(),
                cutover_ready: false,
                stop_line:
                    "Character memory-toggle hybrid does not migrate character CRUD create/update/delete writes beyond memory toggles, permission-write behavior, memory write side effects, broad /api, or Python retirement; character list/detail reads are tracked as their own GET/OPTIONS hybrid exception."
                        .to_string(),
            },
            CharacterConversationSurfaceContract {
                route_family: "/api/v1/characters list/detail + CRUD except memory toggles".to_string(),
                phase_f_batch: "F-C characters after contract parity and permission rollback proof"
                    .to_string(),
                python_routers: vec!["backend/app/routers/characters.py".to_string()],
                rust_internal_helpers: vec![
                    "/_internal/characters/read-contracts".to_string(),
                    "/_internal/characters/error/not-found/materialize".to_string(),
                    "/_internal/character-memory/recall/create-payload".to_string(),
                    "/_internal/character-memory/recall/update-payload".to_string(),
                    "/_internal/character-memory/recall/response-payload".to_string(),
                ],
                rust_public_router: Some(
                    "GET /api/v1/characters plus GET and direct sidecar DELETE /api/v1/characters/{character_id} in rust/crates/api-shell/src/public_api/mod.rs; gateway still routes DELETE through DEFAULT_API_UPSTREAM".to_string(),
                ),
                gateway_surface: "GET/OPTIONS /api/v1/characters and GET/OPTIONS /api/v1/characters/{character_id} -> RUST_API_UPSTREAM exact/regex exceptions with non-GET/OPTIONS fallback to DEFAULT_API_UPSTREAM; direct Rust DELETE sidecar is not gateway-routed".to_string(),
                traffic_owner: "hybrid (character list/detail GET/OPTIONS -> Rust; Python router remains rollback/create-update-delete owner)".to_string(),
                db_write_owner: "Python except character read-only, memory-toggle hybrid exception, and direct Rust DELETE sidecar prep that is not gateway-routed".to_string(),
                job_emitter_owner: "Python where write side effects exist".to_string(),
                rollback_target: "Python via removing the character list/detail GET/OPTIONS exceptions; DELETE rollback remains Python because gateway DELETE already falls back".to_string(),
                parity_status:
                    "read/error/memory-recall helper contracts plus gateway-routed Rust GET/OPTIONS list/detail exceptions and a direct Rust DELETE sidecar prep; memory-toggle write is a separate hybrid exception; production create/update and gateway-routed delete beyond memory toggles remain Python"
                        .to_string(),
                cutover_ready: false,
                stop_line:
                    "Character GET/OPTIONS hybrid, direct DELETE sidecar prep, and helper contracts do not migrate character create/update writes, gateway-routed DELETE ownership, permission-write behavior, memory write side effects, broad /api, or Python retirement."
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
                    "GET/OPTIONS /api/v1/conversations, GET/OPTIONS /api/v1/conversations/{conversation_id}, GET/OPTIONS /api/v1/conversations/{conversation_id}/messages, and GET/OPTIONS /api/v1/conversations/{conversation_id}/branches in rust/crates/api-shell/src/public_api/mod.rs".to_string(),
                ),
                gateway_surface: "GET/OPTIONS /api/v1/conversations, GET/OPTIONS /api/v1/conversations/{conversation_id}, GET/OPTIONS /api/v1/conversations/{conversation_id}/messages, and GET/OPTIONS /api/v1/conversations/{conversation_id}/branches -> RUST_API_UPSTREAM exact/regex exceptions with non-GET/OPTIONS fallback to DEFAULT_API_UPSTREAM; POST/PATCH/DELETE conversation routes, chat import, SSE/message writes, regeneration, branch switching, and broad location /api/ remain DEFAULT_API_UPSTREAM".to_string(),
                traffic_owner: "hybrid (conversation read GET/OPTIONS exceptions -> Rust; Python router remains chat import/SSE/write/regeneration and rollback owner)".to_string(),
                db_write_owner:
                    "Python for conversation/message writes, chat import, branch switching, regeneration, and SSE; Rust read-only handlers"
                        .to_string(),
                job_emitter_owner: "Python public route for SSE/chat generation".to_string(),
                rollback_target: "Python via removing the conversation read nginx exceptions".to_string(),
                parity_status:
                    "gateway-routed Rust GET/OPTIONS conversation list/detail/messages/branches read exceptions exist; chat import, SSE, message write/regeneration, branch switching, and conversation writes remain Python"
                        .to_string(),
                cutover_ready: false,
                stop_line:
                    "Conversation read-only hybrid is not chat import ownership, not SSE event ownership, not message write/regeneration ownership, not branch-switch or conversation CRUD write transfer, not broad /api cutover, and not Python retirement."
                        .to_string(),
            },
        ],
        non_claims: vec![
            "not full public /api/v1/characters cutover".to_string(),
            "not character create/update or gateway-routed DELETE ownership transfer beyond memory toggles".to_string(),
            "not memory-write ownership transfer beyond memory toggles".to_string(),
            "not full public /api/v1/conversations or chat import cutover".to_string(),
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

        assert_eq!(contracts.surfaces.len(), 3);
        assert!(contracts.surfaces.iter().all(|surface| {
            surface.phase_f_batch.starts_with("F-C ")
                && !surface.cutover_ready
                && !surface.rust_internal_helpers.is_empty()
        }));
        let character_memory_toggle = contracts
            .surfaces
            .iter()
            .find(|surface| surface.route_family == "/api/v1/characters memory-toggle writes")
            .expect("character memory-toggle surface");
        assert_eq!(
            character_memory_toggle.rust_public_router.as_deref(),
            Some(
                "PATCH /api/v1/characters/{character_id}/memory-toggles in rust/crates/api-shell/src/public_api/mod.rs"
            )
        );
        assert_eq!(
            character_memory_toggle.gateway_surface,
            "PATCH path family /api/v1/characters/{character_id}/memory-toggles -> RUST_API_UPSTREAM; broad location /api/ remains DEFAULT_API_UPSTREAM"
        );
        assert!(character_memory_toggle.traffic_owner.starts_with("hybrid"));
        assert!(
            character_memory_toggle
                .stop_line
                .contains("character list/detail reads are tracked")
        );
        let character = contracts
            .surfaces
            .iter()
            .find(|surface| {
                surface.route_family
                    == "/api/v1/characters list/detail + CRUD except memory toggles"
            })
            .expect("character surface");
        assert_eq!(
            character.rust_public_router.as_deref(),
            Some(
                "GET /api/v1/characters plus GET and direct sidecar DELETE /api/v1/characters/{character_id} in rust/crates/api-shell/src/public_api/mod.rs; gateway still routes DELETE through DEFAULT_API_UPSTREAM"
            )
        );
        assert_eq!(
            character.gateway_surface,
            "GET/OPTIONS /api/v1/characters and GET/OPTIONS /api/v1/characters/{character_id} -> RUST_API_UPSTREAM exact/regex exceptions with non-GET/OPTIONS fallback to DEFAULT_API_UPSTREAM; direct Rust DELETE sidecar is not gateway-routed"
        );
        assert_eq!(
            character.traffic_owner,
            "hybrid (character list/detail GET/OPTIONS -> Rust; Python router remains rollback/create-update-delete owner)"
        );
        let conversation = contracts
            .surfaces
            .iter()
            .find(|surface| surface.route_family == "/api/v1/conversations + chat import")
            .expect("conversation surface");
        assert_eq!(
            conversation.rust_public_router.as_deref(),
            Some(
                "GET/OPTIONS /api/v1/conversations, GET/OPTIONS /api/v1/conversations/{conversation_id}, GET/OPTIONS /api/v1/conversations/{conversation_id}/messages, and GET/OPTIONS /api/v1/conversations/{conversation_id}/branches in rust/crates/api-shell/src/public_api/mod.rs"
            )
        );
        assert_eq!(
            conversation.gateway_surface,
            "GET/OPTIONS /api/v1/conversations, GET/OPTIONS /api/v1/conversations/{conversation_id}, GET/OPTIONS /api/v1/conversations/{conversation_id}/messages, and GET/OPTIONS /api/v1/conversations/{conversation_id}/branches -> RUST_API_UPSTREAM exact/regex exceptions with non-GET/OPTIONS fallback to DEFAULT_API_UPSTREAM; POST/PATCH/DELETE conversation routes, chat import, SSE/message writes, regeneration, branch switching, and broad location /api/ remain DEFAULT_API_UPSTREAM"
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
