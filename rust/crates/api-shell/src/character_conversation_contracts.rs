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
pub struct CharacterDeleteBoundaryContract {
    pub route: String,
    pub python_route: String,
    pub python_permission_gate: String,
    pub python_delete_shape: Vec<String>,
    pub rust_internal_preflight_helper: String,
    pub rust_preflight_query: String,
    pub rust_preflight_stop_line: String,
    pub rust_public_sidecar: String,
    pub rust_sidecar_query: String,
    pub gateway_surface: String,
    pub cascade_tables: Vec<String>,
    pub cascade_contract: String,
    pub stop_line: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ConversationCreateBoundaryContract {
    pub route: String,
    pub python_route: String,
    pub python_create_shape: Vec<String>,
    pub rust_internal_preflight_helper: String,
    pub rust_preflight_stop_line: String,
    pub gateway_surface: String,
    pub create_contract: String,
    pub stop_line: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ConversationDeleteBoundaryContract {
    pub route: String,
    pub python_route: String,
    pub python_permission_gate: String,
    pub python_delete_shape: Vec<String>,
    pub rust_internal_preflight_helper: String,
    pub rust_preflight_query: String,
    pub rust_preflight_stop_line: String,
    pub gateway_surface: String,
    pub cleanup_contract: String,
    pub stop_line: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ConversationUpdateBoundaryContract {
    pub route: String,
    pub python_route: String,
    pub python_permission_gate: String,
    pub python_update_shape: Vec<String>,
    pub rust_internal_preflight_helper: String,
    pub rust_preflight_query: String,
    pub rust_preflight_stop_line: String,
    pub gateway_surface: String,
    pub update_contract: String,
    pub stop_line: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ConversationBranchSwitchBoundaryContract {
    pub route: String,
    pub python_route: String,
    pub python_permission_gate: String,
    pub python_switch_shape: Vec<String>,
    pub rust_internal_preflight_helper: String,
    pub rust_preflight_query: String,
    pub rust_preflight_stop_line: String,
    pub gateway_surface: String,
    pub switch_contract: String,
    pub stop_line: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ConversationMessageDeleteBoundaryContract {
    pub route: String,
    pub python_route: String,
    pub python_permission_gate: String,
    pub python_delete_shape: Vec<String>,
    pub rust_internal_preflight_helper: String,
    pub rust_preflight_query: String,
    pub rust_preflight_stop_line: String,
    pub gateway_surface: String,
    pub delete_contract: String,
    pub stop_line: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ConversationMessageBatchDeleteBoundaryContract {
    pub route: String,
    pub python_route: String,
    pub python_permission_gate: String,
    pub python_delete_from_shape: Vec<String>,
    pub rust_internal_preflight_helper: String,
    pub rust_preflight_query: String,
    pub rust_preflight_stop_line: String,
    pub gateway_surface: String,
    pub delete_from_contract: String,
    pub stop_line: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ConversationMessageEditBoundaryContract {
    pub route: String,
    pub python_route: String,
    pub python_permission_gate: String,
    pub python_edit_shape: Vec<String>,
    pub rust_internal_preflight_helper: String,
    pub rust_preflight_query: String,
    pub rust_preflight_stop_line: String,
    pub gateway_surface: String,
    pub edit_contract: String,
    pub stop_line: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ConversationMessageSendBoundaryContract {
    pub route: String,
    pub python_route: String,
    pub python_permission_gate: String,
    pub python_send_shape: Vec<String>,
    pub rust_internal_preflight_helper: String,
    pub rust_preflight_query: String,
    pub rust_preflight_stop_line: String,
    pub gateway_surface: String,
    pub send_contract: String,
    pub stop_line: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ConversationChatImportBoundaryContract {
    pub route: String,
    pub python_route: String,
    pub python_permission_gate: String,
    pub python_import_shape: Vec<String>,
    pub rust_internal_preflight_helper: String,
    pub rust_preflight_query: String,
    pub rust_preflight_stop_line: String,
    pub gateway_surface: String,
    pub import_contract: String,
    pub stop_line: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ConversationMessageRegenerateBoundaryContract {
    pub route: String,
    pub python_route: String,
    pub python_permission_gate: String,
    pub python_regenerate_shape: Vec<String>,
    pub rust_internal_preflight_helper: String,
    pub rust_preflight_query: String,
    pub rust_preflight_stop_line: String,
    pub gateway_surface: String,
    pub regenerate_contract: String,
    pub stop_line: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CharacterConversationContracts {
    pub surfaces: Vec<CharacterConversationSurfaceContract>,
    pub character_delete_boundary: CharacterDeleteBoundaryContract,
    pub conversation_create_boundary: ConversationCreateBoundaryContract,
    pub conversation_delete_boundary: ConversationDeleteBoundaryContract,
    pub conversation_update_boundary: ConversationUpdateBoundaryContract,
    pub conversation_branch_switch_boundary: ConversationBranchSwitchBoundaryContract,
    pub conversation_message_delete_boundary: ConversationMessageDeleteBoundaryContract,
    pub conversation_message_batch_delete_boundary: ConversationMessageBatchDeleteBoundaryContract,
    pub conversation_message_edit_boundary: ConversationMessageEditBoundaryContract,
    pub conversation_message_send_boundary: ConversationMessageSendBoundaryContract,
    pub conversation_chat_import_boundary: ConversationChatImportBoundaryContract,
    pub conversation_message_regenerate_boundary: ConversationMessageRegenerateBoundaryContract,
    pub non_claims: Vec<String>,
}

pub fn character_conversation_contracts() -> CharacterConversationContracts {
    CharacterConversationContracts {
        surfaces: vec![
            CharacterConversationSurfaceContract {
                route_family: "/api/v1/characters memory-toggle writes".to_string(),
                phase_f_batch: "G031 characters route-family rollback retirement: memory-toggle write row".to_string(),
                python_routers: vec!["backend/app/routers/characters.py (compatibility/reference only; not mounted)".to_string()],
                rust_internal_helpers: vec!["/_internal/character-memory/toggles/apply".to_string()],
                rust_public_router: Some(
                    "PATCH /api/v1/characters/{character_id}/memory-toggles in rust/crates/api-shell/src/public_api/mod.rs; Python characters router is not mounted".to_string(),
                ),
                gateway_surface: "PATCH path family /api/v1/characters/{character_id}/memory-toggles -> RUST_API_UPSTREAM; GET/POST/OPTIONS /api/v1/characters and GET/PATCH/DELETE/OPTIONS /api/v1/characters/{character_id} use their own RUST_API_UPSTREAM CRUD exceptions; broad location /api/ remains DEFAULT_API_UPSTREAM; Python app has no mounted characters rollback target".to_string(),
                traffic_owner: "Rust-owned route-family (memory-toggle path regex exception -> Rust; no mounted Python characters rollback target)".to_string(),
                db_write_owner: "Rust public memory-toggle write handler; Python characters router not mounted".to_string(),
                job_emitter_owner: "n/a".to_string(),
                rollback_target: "No Python characters rollback target; restore reviewed Python characters route target or approved service before rollback".to_string(),
                parity_status:
                    "memory-toggle write exception is Rust-owned and Python characters router is compatibility/reference only; character list/detail/create/update/exact DELETE is Rust-owned in the paired CRUD row"
                        .to_string(),
                cutover_ready: false,
                stop_line:
                    "Characters route-family Python rollback dependency is retired for memory-toggle writes; this is not broader memory-write side-effect ownership, not conversations/chat/SSE ownership, not broad /api cutover, and not Python retirement; character CRUD is Rust-owned in the paired row with no mounted Python rollback target."
                        .to_string(),
            },
            CharacterConversationSurfaceContract {
                route_family: "/api/v1/characters list/detail + exact DELETE + create/update writes except memory toggles".to_string(),
                phase_f_batch: "G031 characters route-family rollback retirement: CRUD/delete row"
                    .to_string(),
                python_routers: vec!["backend/app/routers/characters.py (compatibility/reference only; not mounted)".to_string()],
                rust_internal_helpers: vec![
                    "/_internal/characters/read-contracts".to_string(),
                    "/_internal/characters/error/not-found/materialize".to_string(),
                    "/_internal/characters/delete-boundary/preflight".to_string(),
                    "/_internal/character-memory/recall/create-payload".to_string(),
                    "/_internal/character-memory/recall/update-payload".to_string(),
                    "/_internal/character-memory/recall/response-payload".to_string(),
                    "/_internal/characters/write-contracts".to_string(),
                    "/_internal/characters/create-boundary/preflight".to_string(),
                    "/_internal/characters/update-boundary/preflight".to_string(),
                ],
                rust_public_router: Some(
                    "GET/POST /api/v1/characters plus GET/PATCH/DELETE /api/v1/characters/{character_id} in rust/crates/api-shell/src/public_api/mod.rs; create/update/exact DELETE are gateway-routed to Rust; Python characters router is not mounted".to_string(),
                ),
                gateway_surface: "GET/POST/OPTIONS /api/v1/characters and GET/PATCH/DELETE/OPTIONS /api/v1/characters/{character_id} -> RUST_API_UPSTREAM exact/regex exceptions with non-allowed-method fallback to DEFAULT_API_UPSTREAM; character create/update/exact DELETE are Rust-owned among character writes; Python app has no mounted characters rollback target".to_string(),
                traffic_owner: "Rust-owned route-family (character list/detail GET/OPTIONS plus POST create, PATCH update, and exact DELETE -> Rust; no mounted Python characters rollback target)".to_string(),
                db_write_owner: "Rust public character CRUD/delete handlers own character row writes and best-effort default auto-fill config setup; Python characters router not mounted; memory-write side effects beyond character row/default auto-fill config setup remain outside this slice".to_string(),
                job_emitter_owner: "n/a".to_string(),
                rollback_target: "No Python characters rollback target; restore reviewed Python characters route target or approved service before rollback".to_string(),
                parity_status:
                    "read/error/memory-recall/write helper contracts plus gateway-routed Rust GET/POST list/create, GET/PATCH/DELETE detail/update/delete exceptions; memory-toggle write is Rust-owned in the paired row; Python characters router is compatibility/reference only"
                        .to_string(),
                cutover_ready: false,
                stop_line:
                    "Characters route-family Python rollback dependency is retired for list/detail/create/update/delete; it does not migrate memory-write side effects or memory-write side-effect ownership beyond character row/default auto-fill config setup, conversations/chat/SSE, broad /api, or Python retirement."
                        .to_string(),
            },
            CharacterConversationSurfaceContract {
                route_family: "/api/v1/conversations + chat import".to_string(),
                phase_f_batch:
                    "G033 conversation/chat-import route-family Rust-owned with no mounted Python rollback target"
                        .to_string(),
                python_routers: vec![
                    "backend/app/routers/conversations.py (compatibility/reference only; not mounted)".to_string(),
                    "backend/app/routers/chat_import.py (compatibility/reference only; not mounted)".to_string(),
                ],
                rust_internal_helpers: vec![
                    "/_internal/conversations/read-contracts".to_string(),
                    "/_internal/conversations/message-history/read-contracts".to_string(),
                    "/_internal/conversations/create-boundary/preflight".to_string(),
                    "/_internal/conversations/delete-boundary/preflight".to_string(),
                    "/_internal/conversations/update-boundary/preflight".to_string(),
                    "/_internal/conversations/branch-switch-boundary/preflight".to_string(),
                    "/_internal/conversations/message-delete-boundary/preflight".to_string(),
                    "/_internal/conversations/message-batch-delete-boundary/preflight".to_string(),
                    "/_internal/conversations/message-edit-boundary/preflight".to_string(),
                    "/_internal/conversations/message-send-boundary/preflight".to_string(),
                    "/_internal/conversations/chat-import-boundary/preflight".to_string(),
                    "/_internal/conversations/message-regenerate-boundary/preflight".to_string(),
                    "/_internal/conversations/error/not-found/materialize".to_string(),
                    "/_internal/conversations/error/message-not-found/materialize".to_string(),
                    "/_internal/candidate-write/message-start".to_string(),
                    "/_internal/candidate-write/chat-finalize".to_string(),
                    "/_internal/candidate-write/message-content".to_string(),
                ],
                rust_public_router: Some(
                    "GET/POST/OPTIONS /api/v1/conversations, GET/PATCH/DELETE/OPTIONS /api/v1/conversations/{conversation_id}, GET/POST/OPTIONS /api/v1/conversations/{conversation_id}/messages, GET/OPTIONS /api/v1/conversations/{conversation_id}/branches, POST/OPTIONS /api/v1/conversations/{conversation_id}/branches/switch, PATCH/DELETE/OPTIONS /api/v1/conversations/messages/{message_id}, POST/OPTIONS /api/v1/conversations/messages/{message_id}/regenerate, POST/OPTIONS /api/v1/conversations/{conversation_id}/messages/delete-from, and POST/OPTIONS /api/v1/conversations/{conversation_id}/import in rust/crates/api-shell/src/public_api/mod.rs; Python conversations/chat_import routers are not mounted".to_string(),
                ),
                gateway_surface: "GET/POST/OPTIONS /api/v1/conversations, GET/PATCH/DELETE/OPTIONS /api/v1/conversations/{conversation_id}, GET/POST/OPTIONS /api/v1/conversations/{conversation_id}/messages, GET/OPTIONS /api/v1/conversations/{conversation_id}/branches, POST/OPTIONS /api/v1/conversations/{conversation_id}/branches/switch, PATCH/DELETE/OPTIONS /api/v1/conversations/messages/{message_id}, POST/OPTIONS /api/v1/conversations/messages/{message_id}/regenerate, POST/OPTIONS /api/v1/conversations/{conversation_id}/messages/delete-from, and POST/OPTIONS /api/v1/conversations/{conversation_id}/import -> RUST_API_UPSTREAM exact/regex exceptions with non-allowed-method fallback to DEFAULT_API_UPSTREAM; broad location /api/ remains DEFAULT_API_UPSTREAM; Python app has no mounted conversation/chat-import rollback target".to_string(),
                traffic_owner: "Rust-owned route-family (conversation list/create/detail/update/delete, message read/send, branch read/switch, message edit/delete/delete-from, message-regenerate, and chat-import routes -> Rust; no mounted Python conversation/chat-import rollback target)".to_string(),
                db_write_owner:
                    "Rust public conversation/chat-import handlers own conversation create/update/delete row writes, conversation-delete cleanup parity, branch-switch, message edit/delete/delete-from cleanup parity, chat import parser/merge writes, streaming message send/regeneration SSE, token usage events, and writeback enqueue where applicable; Python conversations/chat_import routers not mounted; memory table_fill/all and writeback finalize/result shaping remain outside this route-family retirement slice"
                        .to_string(),
                job_emitter_owner: "Rust public route for SSE/chat generation; scheduler/worker ownership outside current Rust lanes remains out of scope".to_string(),
                rollback_target: "No Python conversation/chat-import rollback target; restore reviewed Python conversation/chat-import route target or approved service before rollback".to_string(),
                parity_status:
                    "Rust-owned conversation/chat-import route-family with gateway-routed Rust GET/POST/OPTIONS conversation list/create, GET/PATCH/DELETE/OPTIONS detail/update/delete, GET/POST/OPTIONS messages, GET/OPTIONS branches, POST/OPTIONS branch-switch, PATCH/DELETE/OPTIONS message edit/delete, POST/OPTIONS message send/regenerate, POST/OPTIONS delete-from, and POST/OPTIONS chat-import handlers; internal non-mutating MESSAGE-SEND/CHAT-IMPORT/MESSAGE-REGENERATE preflights remain prep helpers; Python conversations/chat_import routers are compatibility/reference only"
                        .to_string(),
                cutover_ready: false,
                stop_line:
                    "Conversation/chat-import route-family Python rollback dependency is retired; this is not broad /api cutover, not storage/artifact handoff, not schedulers/workers ownership outside current Rust lanes, not table_fill/all or writeback runtime ownership, not approval/review closure, and not Python retirement."
                        .to_string(),
            },
        ],
        character_delete_boundary: CharacterDeleteBoundaryContract {
            route: "DELETE /api/v1/characters/{character_id}".to_string(),
            python_route: "backend/app/routers/characters.py:delete_character".to_string(),
            python_permission_gate: "_load_owned_character_or_404(db, character_id, user.id) selects AICharacter where id == character_id and user_id == user_id before delete".to_string(),
            python_delete_shape: vec![
                "_load_owned_character_or_404(...) before delete".to_string(),
                "if candidate_write: await preflight_candidate_character_delete(user.id, character_id)".to_string(),
                "await db.delete(character)".to_string(),
                "await db.commit()".to_string(),
            ],
            rust_internal_preflight_helper:
                "POST /_internal/characters/delete-boundary/preflight in rust/crates/api-shell/src/app.rs".to_string(),
            rust_preflight_query: "SELECT EXISTS(SELECT 1 FROM ai_characters WHERE id = $1 AND user_id = $2) AS owned_character_exists".to_string(),
            rust_preflight_stop_line:
                "Rust preflight is non-mutating internal prep only: it validates owned-character existence only and returns delete/cascade metadata; it must not execute DELETE or issue downstream cleanup deletes."
                    .to_string(),
            rust_public_sidecar: "rust/crates/api-shell/src/public_api/characters.rs::delete_character".to_string(),
            rust_sidecar_query: "DELETE FROM ai_characters WHERE id = $1 AND user_id = $2".to_string(),
            gateway_surface: "DELETE /api/v1/characters/{character_id} is gateway-routed to Rust through the character detail regex; nginx accepts GET/DELETE/OPTIONS and non-allowed methods fall back to DEFAULT_API_UPSTREAM; exact DELETE fallback also falls back to DEFAULT_API_UPSTREAM for non-allowed traffic".to_string(),
            cascade_tables: vec![
                "prompt_templates".to_string(),
                "memory_world_anchor".to_string(),
                "memory_mental_state".to_string(),
                "memory_characters".to_string(),
                "memory_tasks".to_string(),
                "memory_chat_summaries".to_string(),
                "memory_events".to_string(),
                "memory_visibility_config".to_string(),
                "memory_audit_log".to_string(),
                "conversations".to_string(),
                "ai_diary_entries".to_string(),
                "ai_moments".to_string(),
                "chat_memory_vectors".to_string(),
                "calendar_festival_preferences".to_string(),
                "auto_fill_configs".to_string(),
                "memory_generic".to_string(),
            ],
            cascade_contract: "DB-level ondelete=CASCADE is the downstream cleanup contract for character_id dependents; Rust sidecar must not issue prompt/conversation/memory/social/calendar/vector/autofill deletes itself".to_string(),
            stop_line: "Character DELETE boundary proves owned delete preflight shape, bounded Rust public DELETE execution, and cascade inventory; Python route code is compatibility/reference only; no mounted rollback target remains, and this is not create/update ownership, not manual downstream cleanup ownership beyond DB cascade, not memory-write side-effect ownership, not broad /api cutover, and not Python retirement.".to_string(),
        },
        conversation_create_boundary: ConversationCreateBoundaryContract {
            route: "POST /api/v1/conversations".to_string(),
            python_route: "backend/app/routers/conversations.py:create_conversation".to_string(),
            python_create_shape: vec![
                "request_payload = body.model_dump(exclude_unset=True)".to_string(),
                "await _resolve_user_profile_for_conversation(db, user, body.user_profile_id)".to_string(),
                "if candidate_write: await preflight_candidate_conversation_create(user.id, create_fields=list(request_payload.keys()))".to_string(),
                "conv = Conversation(user_id=user.id, character_id=body.character_id, title=body.title, user_profile_id=profile.id)".to_string(),
                "db.add(conv)".to_string(),
                "await db.commit()".to_string(),
                "await db.refresh(conv)".to_string(),
                "ConversationResponse".to_string(),
            ],
            rust_internal_preflight_helper:
                "POST /_internal/conversations/create-boundary/preflight in rust/crates/api-shell/src/app.rs".to_string(),
            rust_preflight_stop_line:
                "Rust preflight is non-mutating internal prep only: it validates create-field allowlist and required character_id boundary; the preflight itself must not validate character ownership, resolve user_profile_id, insert Conversation rows, commit or refresh, materialize ConversationResponse, or route gateway traffic; public Rust POST ownership lives in public_api::conversations::create_conversation."
                    .to_string(),
            gateway_surface: "POST /api/v1/conversations is gateway-routed to Rust; nginx conversation list location accepts GET/POST/OPTIONS and non-allowed methods fall back to DEFAULT_API_UPSTREAM".to_string(),
            create_contract: "Rust public create_conversation owns user-profile resolution and ownership validation, Conversation insertion, default active status, and ConversationResponse materialization for the gateway-routed POST path; Python route code is compatibility/reference only; rollback requires restoring a reviewed Python route target".to_string(),
            stop_line: "Conversation CREATE boundary now proves gateway-routed Rust POST ownership for user_profile resolution, Conversation insert/default active status, and ConversationResponse materialization; it is not table_fill/all runtime ownership, not conversation DELETE ownership, not broad /api cutover, and not Python retirement.".to_string(),
        },
        conversation_delete_boundary: ConversationDeleteBoundaryContract {
            route: "DELETE /api/v1/conversations/{conversation_id}".to_string(),
            python_route: "backend/app/routers/conversations.py:delete_conversation".to_string(),
            python_permission_gate: "_get_owned_conversation_or_404(db, conversation_id=conversation_id, user_id=user.id) selects Conversation where id == conversation_id and user_id == user_id before delete".to_string(),
            python_delete_shape: vec![
                "_get_owned_conversation_or_404(...) before delete".to_string(),
                "if candidate_write: await preflight_candidate_conversation_delete(user.id, conversation_id)".to_string(),
                "collect non-deleted Message.id values before delete".to_string(),
                "await db.delete(conv)".to_string(),
                "await db.commit()".to_string(),
                "best-effort mark_memory_health_stale/delete_vectors_by_message_ids/cleanup_table_memory_by_message_ids after commit".to_string(),
            ],
            rust_internal_preflight_helper:
                "POST /_internal/conversations/delete-boundary/preflight in rust/crates/api-shell/src/app.rs".to_string(),
            rust_preflight_query: "SELECT EXISTS(SELECT 1 FROM conversations WHERE id = $1 AND user_id = $2) AS owned_conversation_exists".to_string(),
            rust_preflight_stop_line:
                "Rust preflight is non-mutating internal prep only: it validates owned-conversation existence only and returns delete/cleanup metadata; the preflight itself must not execute DELETE, collect message IDs, mark memory health stale, delete vectors, or clean table memory; public Rust DELETE ownership lives in public_api::conversations::delete_conversation."
                    .to_string(),
            gateway_surface: "DELETE /api/v1/conversations/{conversation_id} is gateway-routed to Rust; nginx conversation detail location accepts GET/PATCH/DELETE/OPTIONS and non-allowed methods fall back to DEFAULT_API_UPSTREAM".to_string(),
            cleanup_contract: "Rust public delete_conversation owns message-id inventory, scoped conversation DELETE, DB cascade reliance, and best-effort mark_memory_health_stale/delete_vectors_by_message_ids/cleanup_table_memory_by_message_ids parity after successful delete; Python route code is compatibility/reference only; rollback requires restoring a reviewed Python route target".to_string(),
            stop_line: "Conversation DELETE boundary now proves gateway-routed Rust DELETE ownership for owned-conversation gating, non-deleted message inventory, scoped conversation delete, DB cascade reliance, and best-effort memory/vector/table cleanup parity; it is not table_fill/all runtime ownership, not broad /api cutover, and not Python retirement.".to_string(),
        },
        conversation_update_boundary: ConversationUpdateBoundaryContract {
            route: "PATCH /api/v1/conversations/{conversation_id}".to_string(),
            python_route: "backend/app/routers/conversations.py:update_conversation".to_string(),
            python_permission_gate: "_get_owned_conversation_or_404(db, conversation_id=conversation_id, user_id=user.id) selects Conversation where id == conversation_id and user_id == user_id before update".to_string(),
            python_update_shape: vec![
                "_get_owned_conversation_or_404(...) before update".to_string(),
                "if user_profile_id in body.model_fields_set and body.user_profile_id is None: raise HTTPException".to_string(),
                "if candidate_write: await preflight_candidate_conversation_update(user.id, conversation_id, update_fields=list(request_payload.keys()))".to_string(),
                "for key, value in update_data.items(): setattr(conv, key, value)".to_string(),
                "await _resolve_user_profile_for_conversation(db, user, body.user_profile_id)".to_string(),
                "conv.user_profile_id = profile.id".to_string(),
                "await db.commit()".to_string(),
                "await db.refresh(conv)".to_string(),
                "await _get_message_count(db, conv.id)".to_string(),
                "await db.execute(select(UserProfile.username).where(UserProfile.id == conv.user_profile_id, UserProfile.user_id == user.id))".to_string(),
                "ConversationResponse".to_string(),
            ],
            rust_internal_preflight_helper:
                "POST /_internal/conversations/update-boundary/preflight in rust/crates/api-shell/src/app.rs".to_string(),
            rust_preflight_query: "SELECT EXISTS(SELECT 1 FROM conversations WHERE id = $1 AND user_id = $2) AS owned_conversation_exists".to_string(),
            rust_preflight_stop_line:
                "Rust preflight is non-mutating internal prep only: it validates owned-conversation existence only and returns sparse update metadata; the preflight itself must not execute UPDATE, validate user_profile_id ownership, set title/status/profile bindings, commit or refresh, or route gateway traffic; public Rust PATCH ownership lives in public_api::conversations::update_conversation."
                    .to_string(),
            gateway_surface: "PATCH /api/v1/conversations/{conversation_id} is gateway-routed to Rust; nginx conversation detail location accepts GET/PATCH/OPTIONS and non-allowed methods fall back to DEFAULT_API_UPSTREAM".to_string(),
            update_contract: "Rust public update_conversation owns user_profile_id null rejection and validation, sparse title/status/profile mutation, message count lookup, profile-name lookup, and ConversationResponse materialization for the gateway-routed PATCH path; Python route code is compatibility/reference only; rollback requires restoring a reviewed Python route target".to_string(),
            stop_line: "Conversation UPDATE boundary now proves gateway-routed Rust PATCH ownership for owned-conversation gating, user_profile_id null/ownership validation, sparse title/status/profile mutation, message count/profile lookup, and response materialization; it is not table_fill/all runtime ownership, not conversation DELETE ownership, not broad /api cutover, and not Python retirement.".to_string(),
        },
        conversation_branch_switch_boundary: ConversationBranchSwitchBoundaryContract {
            route: "POST /api/v1/conversations/{conversation_id}/branches/switch".to_string(),
            python_route: "backend/app/routers/conversations.py:switch_branch".to_string(),
            python_permission_gate: "_get_owned_conversation_or_404(db, conversation_id=conversation_id, user_id=user.id) plus _get_user_message(db, user.id, body.message_id) and msg.conversation_id == conversation_id before branch-switch".to_string(),
            python_switch_shape: vec![
                "_get_owned_conversation_or_404(...) before branch switch".to_string(),
                "msg = await _get_user_message(db, user.id, body.message_id)".to_string(),
                "if msg.conversation_id != conversation_id: raise HTTPException".to_string(),
                "if candidate_write: await preflight_candidate_conversation_branch_switch(user.id, conversation_id, body.message_id)".to_string(),
                "await deactivate_siblings(db, msg.parent_id, conversation_id, msg.id)".to_string(),
                "msg.is_active = True".to_string(),
                "await db.commit()".to_string(),
                "await db.refresh(msg)".to_string(),
                "enriched = await _enrich_messages(db, [msg])".to_string(),
                "return enriched[0]".to_string(),
            ],
            rust_internal_preflight_helper:
                "POST /_internal/conversations/branch-switch-boundary/preflight in rust/crates/api-shell/src/app.rs".to_string(),
            rust_preflight_query: "SELECT EXISTS(SELECT 1 FROM messages m JOIN conversations c ON c.id = m.conversation_id WHERE m.id = $1 AND m.conversation_id = $2 AND c.user_id = $3 AND m.is_deleted = FALSE) AS owned_message_exists".to_string(),
            rust_preflight_stop_line:
                "Rust preflight is non-mutating internal prep only: it validates owned message-in-conversation existence only; it must not deactivate siblings, mark messages active, commit or refresh, enrich media, or add a gateway branch-switch POST exception."
                    .to_string(),
            gateway_surface: "POST /api/v1/conversations/{conversation_id}/branches/switch is gateway-routed to Rust; nginx branch-switch location accepts POST/OPTIONS and non-allowed methods fall back to DEFAULT_API_UPSTREAM".to_string(),
            switch_contract: "Rust public switch_branch owns _get_owned_conversation_or_404 parity, _get_user_message parity, message-in-conversation validation, deactivate_siblings parity, msg.is_active mutation, media enrichment, and MessageResponse materialization for the gateway-routed POST path; Python route code is compatibility/reference only; rollback requires restoring a reviewed Python route target".to_string(),
            stop_line: "Conversation branch-switch boundary now proves gateway-routed Rust POST ownership for owned conversation/message validation, sibling deactivation, active-message mutation, media enrichment, and MessageResponse materialization; it is not table_fill/all runtime ownership, not broad /api cutover, and not Python retirement.".to_string(),
        },
        conversation_message_delete_boundary: ConversationMessageDeleteBoundaryContract {
            route: "DELETE /api/v1/conversations/messages/{message_id}".to_string(),
            python_route: "backend/app/routers/conversations.py:delete_message".to_string(),
            python_permission_gate: "_get_user_message(db, user.id, message_id) plus _get_owned_conversation_or_404(db, conversation_id=msg.conversation_id, user_id=user.id) before soft-delete mutation".to_string(),
            python_delete_shape: vec![
                "msg = await _get_user_message(db, user.id, message_id)".to_string(),
                "conv = await _get_owned_conversation_or_404(db, conversation_id=msg.conversation_id, user_id=user.id)".to_string(),
                "if candidate_write: await preflight_candidate_conversation_message_delete(user.id, msg.conversation_id, message_id)".to_string(),
                "msg.is_deleted = True".to_string(),
                "await db.commit()".to_string(),
                "best-effort mark_memory_health_stale/delete_vectors_by_message_ids/cleanup_table_memory_by_message_ids after commit".to_string(),
            ],
            rust_internal_preflight_helper:
                "POST /_internal/conversations/message-delete-boundary/preflight in rust/crates/api-shell/src/app.rs".to_string(),
            rust_preflight_query: "SELECT EXISTS(SELECT 1 FROM messages m JOIN conversations c ON c.id = m.conversation_id WHERE m.id = $1 AND m.conversation_id = $2 AND c.user_id = $3 AND m.is_deleted = FALSE) AS owned_message_exists".to_string(),
            rust_preflight_stop_line:
                "Rust preflight is non-mutating internal prep only: it validates owned message-in-conversation existence only; it must not set is_deleted, commit or refresh, mark memory health stale, delete vectors, clean table memory, or add a gateway message DELETE exception."
                    .to_string(),
            gateway_surface: "DELETE /api/v1/conversations/messages/{message_id} is gateway-routed to Rust; nginx message mutation location accepts PATCH/DELETE/OPTIONS and non-allowed methods fall back to DEFAULT_API_UPSTREAM".to_string(),
            delete_contract: "Rust public delete_message owns _get_user_message parity, msg.is_deleted mutation, and best-effort mark_memory_health_stale/delete_vectors_by_message_ids/cleanup_table_memory_by_message_ids parity for the gateway-routed DELETE path; Python route code is compatibility/reference only; rollback requires restoring a reviewed Python route target".to_string(),
            stop_line: "Conversation message-delete boundary now proves gateway-routed Rust DELETE ownership for owned-message lookup, soft delete, and best-effort memory/vector/table cleanup parity; it is not table_fill/all runtime ownership, not broad /api cutover, and not Python retirement.".to_string(),
        },
        conversation_message_batch_delete_boundary: ConversationMessageBatchDeleteBoundaryContract {
            route: "POST /api/v1/conversations/{conversation_id}/messages/delete-from".to_string(),
            python_route: "backend/app/routers/conversations.py:delete_messages_from".to_string(),
            python_permission_gate: "_get_owned_conversation_or_404(db, conversation_id=conversation_id, user_id=user.id) plus _get_user_message(db, user.id, body.message_id) and anchor.conversation_id == conversation_id before batch soft-delete mutation".to_string(),
            python_delete_from_shape: vec![
                "conv = await _get_owned_conversation_or_404(db, conversation_id=conversation_id, user_id=user.id)".to_string(),
                "anchor = await _get_user_message(db, user.id, body.message_id)".to_string(),
                "if anchor.conversation_id != conversation_id: raise HTTPException".to_string(),
                "if candidate_write: await preflight_candidate_conversation_message_batch_delete(user.id, conversation_id, body.message_id)".to_string(),
                "collect non-deleted Message.id values before update".to_string(),
                "update(Message).where(Message.conversation_id == conversation_id, Message.is_deleted == False, Message.created_at >= anchor.created_at).values(is_deleted=True)".to_string(),
                "await db.commit()".to_string(),
                "best-effort mark_memory_health_stale/delete_vectors_by_message_ids/cleanup_table_memory_by_message_ids after commit".to_string(),
                "return BatchDeleteResult(deleted_count=result.rowcount)".to_string(),
            ],
            rust_internal_preflight_helper:
                "POST /_internal/conversations/message-batch-delete-boundary/preflight in rust/crates/api-shell/src/app.rs".to_string(),
            rust_preflight_query: "SELECT EXISTS(SELECT 1 FROM messages m JOIN conversations c ON c.id = m.conversation_id WHERE m.id = $1 AND m.conversation_id = $2 AND c.user_id = $3 AND m.is_deleted = FALSE) AS owned_anchor_exists".to_string(),
            rust_preflight_stop_line:
                "Rust preflight is non-mutating internal prep only: it validates owned anchor message-in-conversation existence only; it must not collect message ids, update is_deleted, commit or refresh, mark memory health stale, delete vectors, clean table memory, or add a gateway delete-from exception."
                    .to_string(),
            gateway_surface: "POST /api/v1/conversations/{conversation_id}/messages/delete-from is gateway-routed to Rust; nginx delete-from location accepts POST/OPTIONS and non-allowed methods fall back to DEFAULT_API_UPSTREAM".to_string(),
            delete_from_contract: "Rust public delete_messages_from owns _get_owned_conversation_or_404 parity, _get_user_message parity, anchor conversation validation, message-id inventory, UPDATE messages SET is_deleted, best-effort mark_memory_health_stale/delete_vectors_by_message_ids/cleanup_table_memory_by_message_ids parity, and BatchDeleteResult materialization for the gateway-routed POST path; Python route code is compatibility/reference only; rollback requires restoring a reviewed Python route target".to_string(),
            stop_line: "Conversation message batch-delete boundary now proves gateway-routed Rust delete-from ownership for owned conversation/anchor validation, message-id inventory, UPDATE messages SET is_deleted, best-effort memory/vector/table cleanup parity, and BatchDeleteResult materialization; it is not table_fill/all runtime ownership, not broad /api cutover, and not Python retirement.".to_string(),
        },
        conversation_message_edit_boundary: ConversationMessageEditBoundaryContract {
            route: "PATCH /api/v1/conversations/messages/{message_id}".to_string(),
            python_route: "backend/app/routers/conversations.py:edit_message".to_string(),
            python_permission_gate: "_get_user_message(db, user.id, message_id) selects Message joined through Conversation where message id == message_id, Conversation.user_id == user_id, and Message.is_deleted == False before content mutation".to_string(),
            python_edit_shape: vec![
                "original = await _get_user_message(db, user.id, message_id)".to_string(),
                "if candidate_write: await preflight_candidate_conversation_message_edit(user.id, message_id, update_fields=['content'])".to_string(),
                "original.content = body.content".to_string(),
                "await db.commit()".to_string(),
                "await db.refresh(original)".to_string(),
                "enriched = await _enrich_messages(db, [original])".to_string(),
                "return enriched[0]".to_string(),
            ],
            rust_internal_preflight_helper:
                "POST /_internal/conversations/message-edit-boundary/preflight in rust/crates/api-shell/src/app.rs".to_string(),
            rust_preflight_query: "SELECT EXISTS(SELECT 1 FROM messages m JOIN conversations c ON c.id = m.conversation_id WHERE m.id = $1 AND c.user_id = $2 AND m.is_deleted = FALSE) AS owned_message_exists".to_string(),
            rust_preflight_stop_line:
                "Rust preflight is non-mutating internal prep only: it validates owned message existence and content edit field allowlist only; it must not update message content, commit or refresh, enrich media, or add a gateway message PATCH exception."
                    .to_string(),
            gateway_surface: "PATCH /api/v1/conversations/messages/{message_id} is gateway-routed to Rust; nginx message mutation location accepts PATCH/DELETE/OPTIONS and non-allowed methods fall back to DEFAULT_API_UPSTREAM".to_string(),
            edit_contract: "Rust public edit_message owns _get_user_message parity, content validation/mutation, media enrichment, and MessageResponse materialization for the gateway-routed PATCH path; Python route code is compatibility/reference only; rollback requires restoring a reviewed Python route target".to_string(),
            stop_line: "Conversation message-edit boundary now proves gateway-routed Rust PATCH ownership for owned-message lookup, content validation/mutation, media enrichment, and MessageResponse materialization; it is not table_fill/all runtime ownership, not broad /api cutover, and not Python retirement.".to_string(),
        },


        conversation_message_send_boundary: ConversationMessageSendBoundaryContract {
            route: "POST /api/v1/conversations/{conversation_id}/messages".to_string(),
            python_route: "backend/app/routers/conversations.py:send_message".to_string(),
            python_permission_gate: "_get_owned_conversation_or_404(db, conversation_id=conversation_id, user_id=user.id) plus non-empty content/sticker/media check, optional _validate_parent, user-owned MediaAsset lookup, and user-owned Sticker/StickerPack lookup before message insert".to_string(),
            python_send_shape: vec![
                "conv = await _get_owned_conversation_or_404(db, conversation_id=conversation_id, user_id=user.id)".to_string(),
                "if not body.content and not body.sticker_id and not body.media_asset_ids: raise HTTPException".to_string(),
                "if body.parent_id is not None: await _validate_parent(db, conv.id, body.parent_id)".to_string(),
                "if body.media_asset_ids: validate MediaAsset.user_id == user.id".to_string(),
                "if body.sticker_id: validate Sticker joined through StickerPack.user_id == user.id".to_string(),
                "if candidate_write: await preflight_candidate_conversation_message_send(user.id, conversation_id, body.parent_id, body.content is not None, body.sticker_id, body.media_asset_ids or [])".to_string(),
                "user_msg = Message(...)".to_string(),
                "db.add(user_msg)".to_string(),
                "await db.commit()".to_string(),
                "await db.refresh(user_msg)".to_string(),
                "if sticker_media_asset_id or body.media_asset_ids: db.add(MessageMedia(...)); await db.commit()".to_string(),
                "if body.parent_id is not None: await deactivate_siblings(...); await db.commit()".to_string(),
                "return _streaming_response(stream_chat_response(...))".to_string(),
            ],
            rust_internal_preflight_helper:
                "POST /_internal/conversations/message-send-boundary/preflight in rust/crates/api-shell/src/app.rs".to_string(),
            rust_preflight_query: "SELECT EXISTS(SELECT 1 FROM conversations WHERE id = $1 AND user_id = $2) AS owned_conversation_exists, ($3::uuid IS NULL OR EXISTS(SELECT 1 FROM messages m WHERE m.id = $3 AND m.conversation_id = $1 AND m.is_deleted = FALSE)) AS parent_exists, ($4::uuid IS NULL OR EXISTS(SELECT 1 FROM stickers s JOIN sticker_packs sp ON sp.id = s.pack_id WHERE s.id = $4 AND sp.user_id = $2)) AS sticker_exists, NOT EXISTS(SELECT 1 FROM unnest($5::uuid[]) AS requested(asset_id) LEFT JOIN media_assets ma ON ma.id = requested.asset_id AND ma.user_id = $2 WHERE ma.id IS NULL) AS media_assets_owned".to_string(),
            rust_preflight_stop_line:
                "Rust preflight is non-mutating validation shared by the Rust public send handler and Python compatibility/reference path: it validates owned conversation, non-empty content/sticker/media boundary, optional parent message, user-owned media assets, and user-owned sticker gate; the preflight itself must not insert Message rows, attach MessageMedia rows, commit or refresh, deactivate siblings, call materialize_chat_sse_response, emit SSE, or widen broad /api; it does not retire Python."
                    .to_string(),
            gateway_surface: "POST/OPTIONS /api/v1/conversations/{conversation_id}/messages is gateway-routed to Rust through the conversation messages regex; GET/OPTIONS on the same path remains the Rust message-history read handler; non-GET/POST/OPTIONS falls back to DEFAULT_API_UPSTREAM; Python send_message is compatibility/reference only; no mounted rollback target remains.".to_string(),
            send_contract: "Rust public send_message owns owned-conversation gating via preflight, empty-send rejection, _validate_parent-compatible parent validation, media/sticker lookup, transaction-time ownership and parent revalidation, conversation-to-parent-to-ordered-siblings row locking, single-transaction Message construction, MessageMedia attachment, and sibling deactivation, materialize_chat_sse_response SSE emission, token_usage event emission, and memory writeback enqueue where applicable; Python route code is compatibility/reference only; no mounted rollback target remains; this describes the implementation boundary and does not claim live PostgreSQL concurrency or failure-injection evidence.".to_string(),
            stop_line: "Conversation message-send boundary records gateway-routed Rust POST implementation ownership for owned conversation, non-empty content/sticker/media validation, parent/media/sticker validation, transaction-time ownership and parent revalidation, ordered branch locking, single-transaction Message row persistence, MessageMedia attachment, and sibling deactivation, SSE response materialization, token usage event emission, and writeback enqueue where applicable; static query checks do not constitute live PostgreSQL concurrency or failure-injection evidence; this is not table_fill/all runtime ownership, not storage/artifact handoff, not schedulers/workers ownership, not broad /api cutover, and not Python retirement.".to_string(),
        },
        conversation_chat_import_boundary: ConversationChatImportBoundaryContract {
            route: "POST /api/v1/conversations/{conversation_id}/import".to_string(),
            python_route: "backend/app/routers/chat_import.py:import_chat_history".to_string(),
            python_permission_gate: "Python compatibility/reference route documents get_or_404(db, Conversation, id=conversation_id, user_id=user.id) plus ImportFormat query validation, filename extension validation, and streaming MAX_IMPORT_SIZE enforcement before parser/merge".to_string(),
            python_import_shape: vec![
                "await get_or_404(db, Conversation, id=conversation_id, user_id=user.id)".to_string(),
                "validate filename extension for ImportFormat.SILLYTAVERN or ImportFormat.LOBEHUB".to_string(),
                "stream UploadFile chunks and enforce MAX_IMPORT_SIZE".to_string(),
                "if candidate_write: await preflight_candidate_conversation_chat_import(user.id, conversation_id, format.value, filename, total_size)".to_string(),
                "if format == ImportFormat.SILLYTAVERN: parse_sillytavern(raw) else parse_lobehub(raw)".to_string(),
                "stats = await merge_into_conversation(db, conversation_id, user.id, imported)".to_string(),
                "return ChatImportResponse".to_string(),
            ],
            rust_internal_preflight_helper:
                "POST /_internal/conversations/chat-import-boundary/preflight in rust/crates/api-shell/src/app.rs".to_string(),
            rust_preflight_query: "SELECT EXISTS(SELECT 1 FROM conversations WHERE id = $1 AND user_id = $2) AS owned_conversation_exists".to_string(),
            rust_preflight_stop_line:
                "Rust preflight is non-mutating validation shared by the Rust public import handler and Python compatibility/reference path: it validates owned conversation, allowed import format, filename extension, and file size boundary; it must not parse uploaded content, call parse_sillytavern or parse_lobehub, call merge_into_conversation, insert or update Message rows, rebuild parent chains or regen sibling parents, commit or refresh, transfer SSE/message send/regeneration ownership, cut over broad /api, or retire Python."
                    .to_string(),
            gateway_surface: "POST/OPTIONS /api/v1/conversations/{conversation_id}/import is gateway-routed to Rust through nginx method-gated regex; non-POST/OPTIONS falls back to DEFAULT_API_UPSTREAM; Python chat_import router is compatibility/reference only; no mounted rollback target remains.".to_string(),
            import_contract: "Rust public import handler owns multipart streaming, filename/size validation, parse_sillytavern/parse_lobehub SillyTavern JSONL and LobeHub JSON parsing, merge_into_conversation-compatible message insert/update, timestamp collision offsets, parent-chain and regen-sibling parent repair, transaction commit, and ChatImportResponse materialization; Python chat_import router is compatibility/reference only; no mounted rollback target remains.".to_string(),
            stop_line: "Conversation chat-import Rust route proves owned conversation, import format, filename extension, 50MB size enforcement, parser parity, merge_into_conversation message insert/update and parent/regen repair, and ChatImportResponse shape; this is not table_fill/all runtime ownership, not broad /api cutover, and not Python retirement.".to_string(),
        },
        conversation_message_regenerate_boundary: ConversationMessageRegenerateBoundaryContract {
            route: "POST /api/v1/conversations/messages/{message_id}/regenerate".to_string(),
            python_route: "backend/app/routers/conversations.py:regenerate_message".to_string(),
            python_permission_gate: "_get_user_message(db, user.id, message_id) plus assistant-role check and _get_owned_conversation_or_404(db, conversation_id=original.conversation_id, user_id=user.id) before regenerate mutation".to_string(),
            python_regenerate_shape: vec![
                "original = await _get_user_message(db, user.id, message_id)".to_string(),
                "if original.role != MessageRole.ASSISTANT: raise HTTPException".to_string(),
                "conv = await _get_owned_conversation_or_404(db, conversation_id=original.conversation_id, user_id=user.id)".to_string(),
                "if candidate_write: await preflight_candidate_conversation_message_regenerate(user.id, message_id)".to_string(),
                "regen_group = original.regen_group_id or uuid.uuid4()".to_string(),
                "original.regen_group_id = regen_group when missing".to_string(),
                "original.is_active = False".to_string(),
                "await db.commit()".to_string(),
                "if not original.parent_id: raise HTTPException".to_string(),
                "parent_msg = await db.execute(select(Message).where(Message.id == original.parent_id))".to_string(),
                "return _streaming_response(stream_chat_response(...))".to_string(),
            ],
            rust_internal_preflight_helper:
                "POST /_internal/conversations/message-regenerate-boundary/preflight in rust/crates/api-shell/src/app.rs".to_string(),
            rust_preflight_query: "SELECT EXISTS(SELECT 1 FROM messages m JOIN conversations c ON c.id = m.conversation_id WHERE m.id = $1 AND c.user_id = $2 AND m.is_deleted = FALSE) AS owned_message_exists, EXISTS(SELECT 1 FROM messages m JOIN conversations c ON c.id = m.conversation_id WHERE m.id = $1 AND c.user_id = $2 AND m.is_deleted = FALSE AND m.role = 'assistant') AS assistant_message_exists, EXISTS(SELECT 1 FROM messages m JOIN conversations c ON c.id = m.conversation_id WHERE m.id = $1 AND c.user_id = $2 AND m.is_deleted = FALSE AND m.role = 'assistant' AND m.parent_id IS NOT NULL) AS parent_pointer_exists, EXISTS(SELECT 1 FROM messages m JOIN conversations c ON c.id = m.conversation_id JOIN messages parent ON parent.id = m.parent_id AND parent.conversation_id = m.conversation_id WHERE m.id = $1 AND c.user_id = $2 AND m.is_deleted = FALSE AND m.role = 'assistant' AND parent.is_deleted = FALSE) AS parent_message_exists".to_string(),
            rust_preflight_stop_line:
                "Rust preflight is non-mutating validation shared by the Rust public regenerate handler and Python compatibility/reference path: it validates the owned assistant message and parent-message gate; the preflight itself must not assign regen_group_id, mark the original inactive, commit or refresh, load the parent message for streaming, call materialize_chat_sse_response, emit SSE, or widen broad /api; it does not retire Python."
                    .to_string(),
            gateway_surface: "POST/OPTIONS /api/v1/conversations/messages/{message_id}/regenerate is gateway-routed to Rust through the message-regenerate regex; non-POST/OPTIONS falls back to DEFAULT_API_UPSTREAM; Python regenerate_message is compatibility/reference only; no mounted rollback target remains.".to_string(),
            regenerate_contract: "Rust public regenerate_message owns owned assistant lookup via preflight, assistant-role rejection, owned conversation/parent loading, atomic regen_group_id assignment, materialize_chat_sse_response SSE emission, atomic candidate insertion and sibling activation, token_usage event emission, and memory writeback enqueue where applicable; concurrent regenerations share the authoritative group and the original stays active when candidate creation fails; Python route code is compatibility/reference only; no mounted rollback target remains.".to_string(),
            stop_line: "Conversation message-regenerate boundary now proves gateway-routed Rust POST ownership for owned assistant message and parent-message validation, atomic regen_group_id assignment, parent loading, atomic candidate insertion and sibling activation, SSE response materialization, token usage event emission, and writeback enqueue where applicable; this is not table_fill/all runtime ownership, not storage/artifact handoff, not schedulers/workers ownership, not broad /api cutover, and not Python retirement.".to_string(),
        },
        non_claims: vec![
            "not memory-write side-effect ownership beyond character row/default auto-fill config setup"
                .to_string(),
            "not table_fill/all runtime ownership".to_string(),
            "not model-preset CRUD ownership".to_string(),
            "not generated-image/media Vision side-effect ownership".to_string(),
            "not schedulers/workers ownership".to_string(),
            "not storage/artifact handoff".to_string(),
            "not broad public /api cutover".to_string(),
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
            (if surface.route_family.starts_with("/api/v1/characters") {
                surface.phase_f_batch.starts_with("G031 ")
            } else {
                surface.phase_f_batch.starts_with("F-C ")
                    || surface.phase_f_batch.starts_with("G033 ")
            }) && !surface.cutover_ready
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
                "PATCH /api/v1/characters/{character_id}/memory-toggles in rust/crates/api-shell/src/public_api/mod.rs; Python characters router is not mounted"
            )
        );
        assert_eq!(
            character_memory_toggle.gateway_surface,
            "PATCH path family /api/v1/characters/{character_id}/memory-toggles -> RUST_API_UPSTREAM; GET/POST/OPTIONS /api/v1/characters and GET/PATCH/DELETE/OPTIONS /api/v1/characters/{character_id} use their own RUST_API_UPSTREAM CRUD exceptions; broad location /api/ remains DEFAULT_API_UPSTREAM; Python app has no mounted characters rollback target"
        );
        assert!(
            character_memory_toggle
                .traffic_owner
                .starts_with("Rust-owned route-family")
        );
        assert!(character_memory_toggle.stop_line.contains(
            "character CRUD is Rust-owned in the paired row with no mounted Python rollback target"
        ));
        let character = contracts
            .surfaces
            .iter()
            .find(|surface| {
                surface.route_family
                    == "/api/v1/characters list/detail + exact DELETE + create/update writes except memory toggles"
            })
            .expect("character surface");
        assert_eq!(
            character.rust_public_router.as_deref(),
            Some(
                "GET/POST /api/v1/characters plus GET/PATCH/DELETE /api/v1/characters/{character_id} in rust/crates/api-shell/src/public_api/mod.rs; create/update/exact DELETE are gateway-routed to Rust; Python characters router is not mounted"
            )
        );
        assert_eq!(
            character.gateway_surface,
            "GET/POST/OPTIONS /api/v1/characters and GET/PATCH/DELETE/OPTIONS /api/v1/characters/{character_id} -> RUST_API_UPSTREAM exact/regex exceptions with non-allowed-method fallback to DEFAULT_API_UPSTREAM; character create/update/exact DELETE are Rust-owned among character writes; Python app has no mounted characters rollback target"
        );
        assert_eq!(
            character.traffic_owner,
            "Rust-owned route-family (character list/detail GET/OPTIONS plus POST create, PATCH update, and exact DELETE -> Rust; no mounted Python characters rollback target)"
        );
        let conversation = contracts
            .surfaces
            .iter()
            .find(|surface| surface.route_family == "/api/v1/conversations + chat import")
            .expect("conversation surface");
        assert_eq!(
            conversation.rust_public_router.as_deref(),
            Some(
                "GET/POST/OPTIONS /api/v1/conversations, GET/PATCH/DELETE/OPTIONS /api/v1/conversations/{conversation_id}, GET/POST/OPTIONS /api/v1/conversations/{conversation_id}/messages, GET/OPTIONS /api/v1/conversations/{conversation_id}/branches, POST/OPTIONS /api/v1/conversations/{conversation_id}/branches/switch, PATCH/DELETE/OPTIONS /api/v1/conversations/messages/{message_id}, POST/OPTIONS /api/v1/conversations/messages/{message_id}/regenerate, POST/OPTIONS /api/v1/conversations/{conversation_id}/messages/delete-from, and POST/OPTIONS /api/v1/conversations/{conversation_id}/import in rust/crates/api-shell/src/public_api/mod.rs; Python conversations/chat_import routers are not mounted"
            )
        );
        assert_eq!(
            conversation.gateway_surface,
            "GET/POST/OPTIONS /api/v1/conversations, GET/PATCH/DELETE/OPTIONS /api/v1/conversations/{conversation_id}, GET/POST/OPTIONS /api/v1/conversations/{conversation_id}/messages, GET/OPTIONS /api/v1/conversations/{conversation_id}/branches, POST/OPTIONS /api/v1/conversations/{conversation_id}/branches/switch, PATCH/DELETE/OPTIONS /api/v1/conversations/messages/{message_id}, POST/OPTIONS /api/v1/conversations/messages/{message_id}/regenerate, POST/OPTIONS /api/v1/conversations/{conversation_id}/messages/delete-from, and POST/OPTIONS /api/v1/conversations/{conversation_id}/import -> RUST_API_UPSTREAM exact/regex exceptions with non-allowed-method fallback to DEFAULT_API_UPSTREAM; broad location /api/ remains DEFAULT_API_UPSTREAM; Python app has no mounted conversation/chat-import rollback target"
        );
        assert!(
            conversation
                .rust_internal_helpers
                .contains(&"/_internal/conversations/create-boundary/preflight".to_string())
        );
        assert!(
            conversation
                .rust_internal_helpers
                .contains(&"/_internal/conversations/delete-boundary/preflight".to_string())
        );
        assert!(
            conversation
                .rust_internal_helpers
                .contains(&"/_internal/conversations/update-boundary/preflight".to_string())
        );
        assert!(
            conversation
                .rust_internal_helpers
                .contains(&"/_internal/conversations/branch-switch-boundary/preflight".to_string())
        );
        assert!(
            conversation.rust_internal_helpers.contains(
                &"/_internal/conversations/message-delete-boundary/preflight".to_string()
            )
        );
        assert!(conversation.rust_internal_helpers.contains(
            &"/_internal/conversations/message-batch-delete-boundary/preflight".to_string()
        ));
        assert!(
            conversation
                .rust_internal_helpers
                .contains(&"/_internal/conversations/message-edit-boundary/preflight".to_string())
        );
        assert!(
            conversation
                .rust_internal_helpers
                .contains(&"/_internal/conversations/message-send-boundary/preflight".to_string())
        );
        assert!(
            conversation
                .rust_internal_helpers
                .contains(&"/_internal/conversations/chat-import-boundary/preflight".to_string())
        );
        assert!(conversation.rust_internal_helpers.contains(
            &"/_internal/conversations/message-regenerate-boundary/preflight".to_string()
        ));
        assert!(
            conversation
                .parity_status
                .contains("Rust-owned conversation/chat-import route-family")
        );
        assert!(
            contracts
                .surfaces
                .iter()
                .find(|surface| surface.route_family == "/api/v1/conversations + chat import")
                .expect("conversation surface")
                .stop_line
                .contains(
                    "Conversation/chat-import route-family Python rollback dependency is retired"
                )
        );
        assert!(
            contracts
                .non_claims
                .iter()
                .any(|claim| claim == "not broad public /api cutover")
        );
        assert_eq!(
            contracts.character_delete_boundary.rust_sidecar_query,
            "DELETE FROM ai_characters WHERE id = $1 AND user_id = $2"
        );
        assert_eq!(
            contracts
                .character_delete_boundary
                .rust_internal_preflight_helper,
            "POST /_internal/characters/delete-boundary/preflight in rust/crates/api-shell/src/app.rs"
        );
        assert!(
            contracts
                .character_delete_boundary
                .rust_preflight_stop_line
                .contains("non-mutating")
        );
        assert!(
            contracts
                .character_delete_boundary
                .gateway_surface
                .contains("gateway-routed to Rust")
        );
        assert!(
            contracts
                .character_delete_boundary
                .gateway_surface
                .contains("non-allowed methods fall back to DEFAULT_API_UPSTREAM")
        );
        assert!(
            contracts
                .character_delete_boundary
                .cascade_tables
                .iter()
                .any(|table| table == "memory_generic")
        );
    }

    #[test]
    fn character_conversation_contracts_lock_character_delete_boundary() {
        let contracts = character_conversation_contracts();
        let boundary = &contracts.character_delete_boundary;

        assert_eq!(boundary.route, "DELETE /api/v1/characters/{character_id}");
        assert_eq!(
            boundary.python_permission_gate,
            "_load_owned_character_or_404(db, character_id, user.id) selects AICharacter where id == character_id and user_id == user_id before delete"
        );
        assert_eq!(boundary.python_delete_shape.len(), 4);
        assert_eq!(
            boundary.rust_preflight_query,
            "SELECT EXISTS(SELECT 1 FROM ai_characters WHERE id = $1 AND user_id = $2) AS owned_character_exists"
        );
        assert!(boundary.rust_preflight_query.starts_with("SELECT EXISTS"));
        assert!(
            boundary
                .rust_preflight_stop_line
                .contains("must not execute DELETE")
        );
        assert_eq!(boundary.cascade_tables.len(), 16);
        assert!(
            boundary
                .cascade_tables
                .contains(&"prompt_templates".to_string())
        );
        assert!(
            boundary
                .cascade_tables
                .contains(&"auto_fill_configs".to_string())
        );
        assert!(
            boundary
                .cascade_tables
                .contains(&"memory_generic".to_string())
        );
        assert!(
            boundary
                .cascade_contract
                .contains("DB-level ondelete=CASCADE")
        );
        assert!(
            boundary
                .stop_line
                .contains("bounded Rust public DELETE execution")
        );
        assert!(boundary.stop_line.contains("not broad /api cutover"));
    }

    #[test]
    fn character_conversation_contracts_lock_conversation_create_boundary() {
        let contracts = character_conversation_contracts();
        let boundary = &contracts.conversation_create_boundary;

        assert_eq!(boundary.route, "POST /api/v1/conversations");
        assert_eq!(
            boundary.python_route,
            "backend/app/routers/conversations.py:create_conversation"
        );
        assert_eq!(boundary.python_create_shape.len(), 8);
        assert!(
            boundary
                .python_create_shape
                .iter()
                .any(|shape| shape.contains("preflight_candidate_conversation_create"))
        );
        assert_eq!(
            boundary.rust_internal_preflight_helper,
            "POST /_internal/conversations/create-boundary/preflight in rust/crates/api-shell/src/app.rs"
        );
        assert!(
            boundary
                .rust_preflight_stop_line
                .contains("non-mutating internal prep only")
        );
        assert!(
            boundary
                .rust_preflight_stop_line
                .contains("required character_id boundary")
        );
        assert!(
            boundary
                .rust_preflight_stop_line
                .contains("must not validate character ownership")
        );
        assert!(
            boundary
                .create_contract
                .contains("Rust public create_conversation owns user-profile resolution")
        );
        assert!(
            boundary
                .gateway_surface
                .contains("accepts GET/POST/OPTIONS")
        );
        assert!(
            boundary
                .stop_line
                .contains("gateway-routed Rust POST ownership")
        );
        assert!(boundary.stop_line.contains("not broad /api cutover"));
    }

    #[test]
    fn character_conversation_contracts_lock_conversation_delete_boundary() {
        let contracts = character_conversation_contracts();
        let boundary = &contracts.conversation_delete_boundary;

        assert_eq!(
            boundary.route,
            "DELETE /api/v1/conversations/{conversation_id}"
        );
        assert_eq!(
            boundary.python_route,
            "backend/app/routers/conversations.py:delete_conversation"
        );
        assert!(
            boundary
                .python_permission_gate
                .contains("Conversation where id == conversation_id and user_id == user_id")
        );
        assert_eq!(boundary.python_delete_shape.len(), 6);
        assert!(
            boundary
                .python_delete_shape
                .iter()
                .any(|shape| shape.contains("preflight_candidate_conversation_delete"))
        );
        assert_eq!(
            boundary.rust_preflight_query,
            "SELECT EXISTS(SELECT 1 FROM conversations WHERE id = $1 AND user_id = $2) AS owned_conversation_exists"
        );
        assert!(boundary.rust_preflight_query.starts_with("SELECT EXISTS"));
        assert!(
            boundary
                .rust_preflight_stop_line
                .contains("must not execute DELETE")
        );
        assert!(
            boundary
                .rust_preflight_stop_line
                .contains("collect message IDs")
        );
        assert!(
            boundary
                .cleanup_contract
                .contains("Rust public delete_conversation owns message-id inventory")
        );
        assert!(boundary.gateway_surface.contains("gateway-routed to Rust"));
        assert!(
            boundary
                .stop_line
                .contains("gateway-routed Rust DELETE ownership")
        );
        assert!(boundary.stop_line.contains("not broad /api cutover"));
    }

    #[test]
    fn character_conversation_contracts_lock_conversation_update_boundary() {
        let contracts = character_conversation_contracts();
        let boundary = &contracts.conversation_update_boundary;

        assert_eq!(
            boundary.route,
            "PATCH /api/v1/conversations/{conversation_id}"
        );
        assert_eq!(
            boundary.python_route,
            "backend/app/routers/conversations.py:update_conversation"
        );
        assert!(
            boundary
                .python_permission_gate
                .contains("Conversation where id == conversation_id and user_id == user_id")
        );
        assert_eq!(boundary.python_update_shape.len(), 11);
        assert!(
            boundary
                .python_update_shape
                .iter()
                .any(|shape| shape.contains("preflight_candidate_conversation_update"))
        );
        assert_eq!(
            boundary.rust_preflight_query,
            "SELECT EXISTS(SELECT 1 FROM conversations WHERE id = $1 AND user_id = $2) AS owned_conversation_exists"
        );
        assert!(boundary.rust_preflight_query.starts_with("SELECT EXISTS"));
        assert!(
            boundary
                .rust_preflight_stop_line
                .contains("preflight itself must not execute UPDATE")
        );
        assert!(
            boundary
                .rust_preflight_stop_line
                .contains("validate user_profile_id ownership")
        );
        assert!(
            boundary
                .update_contract
                .contains("Rust public update_conversation owns user_profile_id null rejection")
        );
        assert!(
            boundary
                .gateway_surface
                .contains("accepts GET/PATCH/OPTIONS")
        );
        assert!(
            boundary
                .stop_line
                .contains("gateway-routed Rust PATCH ownership")
        );
        assert!(boundary.stop_line.contains("not broad /api cutover"));
    }

    #[test]
    fn character_conversation_contracts_lock_conversation_branch_switch_boundary() {
        let contracts = character_conversation_contracts();
        let boundary = &contracts.conversation_branch_switch_boundary;

        assert_eq!(
            boundary.route,
            "POST /api/v1/conversations/{conversation_id}/branches/switch"
        );
        assert_eq!(
            boundary.python_route,
            "backend/app/routers/conversations.py:switch_branch"
        );
        assert!(
            boundary
                .python_permission_gate
                .contains("msg.conversation_id == conversation_id")
        );
        assert_eq!(boundary.python_switch_shape.len(), 10);
        assert!(
            boundary
                .python_switch_shape
                .iter()
                .any(|shape| shape.contains("preflight_candidate_conversation_branch_switch"))
        );
        assert_eq!(
            boundary.rust_internal_preflight_helper,
            "POST /_internal/conversations/branch-switch-boundary/preflight in rust/crates/api-shell/src/app.rs"
        );
        assert_eq!(
            boundary.rust_preflight_query,
            "SELECT EXISTS(SELECT 1 FROM messages m JOIN conversations c ON c.id = m.conversation_id WHERE m.id = $1 AND m.conversation_id = $2 AND c.user_id = $3 AND m.is_deleted = FALSE) AS owned_message_exists"
        );
        assert!(boundary.rust_preflight_query.starts_with("SELECT EXISTS"));
        assert!(
            boundary
                .rust_preflight_stop_line
                .contains("non-mutating internal prep only")
        );
        assert!(
            boundary
                .rust_preflight_stop_line
                .contains("must not deactivate siblings")
        );
        assert!(
            boundary
                .switch_contract
                .contains("Rust public switch_branch owns _get_owned_conversation_or_404 parity")
        );
        assert!(
            boundary
                .switch_contract
                .contains("Python route code is compatibility/reference only; rollback requires restoring a reviewed Python route target")
        );
        assert!(
            boundary
                .gateway_surface
                .contains("non-allowed methods fall back to DEFAULT_API_UPSTREAM")
        );
        assert!(
            boundary
                .stop_line
                .contains("gateway-routed Rust POST ownership")
        );
        assert!(boundary.stop_line.contains("not broad /api cutover"));
    }

    #[test]
    fn character_conversation_contracts_lock_conversation_message_delete_boundary() {
        let contracts = character_conversation_contracts();
        let boundary = &contracts.conversation_message_delete_boundary;

        assert_eq!(
            boundary.route,
            "DELETE /api/v1/conversations/messages/{message_id}"
        );
        assert_eq!(
            boundary.python_route,
            "backend/app/routers/conversations.py:delete_message"
        );
        assert!(
            boundary
                .python_permission_gate
                .contains("_get_owned_conversation_or_404")
        );
        assert_eq!(boundary.python_delete_shape.len(), 6);
        assert!(
            boundary
                .python_delete_shape
                .iter()
                .any(|shape| shape.contains("preflight_candidate_conversation_message_delete"))
        );
        assert_eq!(
            boundary.rust_internal_preflight_helper,
            "POST /_internal/conversations/message-delete-boundary/preflight in rust/crates/api-shell/src/app.rs"
        );
        assert_eq!(
            boundary.rust_preflight_query,
            "SELECT EXISTS(SELECT 1 FROM messages m JOIN conversations c ON c.id = m.conversation_id WHERE m.id = $1 AND m.conversation_id = $2 AND c.user_id = $3 AND m.is_deleted = FALSE) AS owned_message_exists"
        );
        assert!(boundary.rust_preflight_query.starts_with("SELECT EXISTS"));
        assert!(
            boundary
                .rust_preflight_stop_line
                .contains("non-mutating internal prep only")
        );
        assert!(
            boundary
                .rust_preflight_stop_line
                .contains("must not set is_deleted")
        );
        assert!(
            boundary
                .delete_contract
                .contains("Rust public delete_message owns _get_user_message parity")
        );
        assert!(
            boundary
                .delete_contract
                .contains("Python route code is compatibility/reference only; rollback requires restoring a reviewed Python route target")
        );
        assert!(boundary.gateway_surface.contains("DEFAULT_API_UPSTREAM"));
        assert!(
            boundary
                .stop_line
                .contains("gateway-routed Rust DELETE ownership")
        );
        assert!(boundary.stop_line.contains("not broad /api cutover"));
    }

    #[test]
    fn character_conversation_contracts_lock_conversation_message_batch_delete_boundary() {
        let contracts = character_conversation_contracts();
        let boundary = &contracts.conversation_message_batch_delete_boundary;

        assert_eq!(
            boundary.route,
            "POST /api/v1/conversations/{conversation_id}/messages/delete-from"
        );
        assert_eq!(
            boundary.python_route,
            "backend/app/routers/conversations.py:delete_messages_from"
        );
        assert!(
            boundary
                .python_permission_gate
                .contains("anchor.conversation_id == conversation_id")
        );
        assert_eq!(boundary.python_delete_from_shape.len(), 9);
        assert!(
            boundary.python_delete_from_shape.iter().any(
                |shape| shape.contains("preflight_candidate_conversation_message_batch_delete")
            )
        );
        assert_eq!(
            boundary.rust_internal_preflight_helper,
            "POST /_internal/conversations/message-batch-delete-boundary/preflight in rust/crates/api-shell/src/app.rs"
        );
        assert_eq!(
            boundary.rust_preflight_query,
            "SELECT EXISTS(SELECT 1 FROM messages m JOIN conversations c ON c.id = m.conversation_id WHERE m.id = $1 AND m.conversation_id = $2 AND c.user_id = $3 AND m.is_deleted = FALSE) AS owned_anchor_exists"
        );
        assert!(boundary.rust_preflight_query.starts_with("SELECT EXISTS"));
        assert!(
            boundary
                .rust_preflight_stop_line
                .contains("non-mutating internal prep only")
        );
        assert!(
            boundary
                .rust_preflight_stop_line
                .contains("must not collect message ids")
        );
        assert!(boundary.delete_from_contract.contains(
            "Rust public delete_messages_from owns _get_owned_conversation_or_404 parity"
        ));
        assert!(
            boundary
                .delete_from_contract
                .contains("Python route code is compatibility/reference only; rollback requires restoring a reviewed Python route target")
        );
        assert!(boundary.gateway_surface.contains("DEFAULT_API_UPSTREAM"));
        assert!(
            boundary
                .stop_line
                .contains("gateway-routed Rust delete-from ownership")
        );
        assert!(boundary.stop_line.contains("not broad /api cutover"));
    }

    #[test]
    fn character_conversation_contracts_lock_conversation_message_edit_boundary() {
        let contracts = character_conversation_contracts();
        let boundary = &contracts.conversation_message_edit_boundary;

        assert_eq!(
            boundary.route,
            "PATCH /api/v1/conversations/messages/{message_id}"
        );
        assert_eq!(
            boundary.python_route,
            "backend/app/routers/conversations.py:edit_message"
        );
        assert!(
            boundary
                .python_permission_gate
                .contains("Conversation.user_id == user_id")
        );
        assert_eq!(boundary.python_edit_shape.len(), 7);
        assert!(
            boundary
                .python_edit_shape
                .iter()
                .any(|shape| shape.contains("preflight_candidate_conversation_message_edit"))
        );
        assert_eq!(
            boundary.rust_internal_preflight_helper,
            "POST /_internal/conversations/message-edit-boundary/preflight in rust/crates/api-shell/src/app.rs"
        );
        assert_eq!(
            boundary.rust_preflight_query,
            "SELECT EXISTS(SELECT 1 FROM messages m JOIN conversations c ON c.id = m.conversation_id WHERE m.id = $1 AND c.user_id = $2 AND m.is_deleted = FALSE) AS owned_message_exists"
        );
        assert!(boundary.rust_preflight_query.starts_with("SELECT EXISTS"));
        assert!(
            boundary
                .rust_preflight_stop_line
                .contains("non-mutating internal prep only")
        );
        assert!(
            boundary
                .rust_preflight_stop_line
                .contains("must not update message content")
        );
        assert!(
            boundary
                .edit_contract
                .contains("Rust public edit_message owns _get_user_message parity")
        );
        assert!(
            boundary
                .edit_contract
                .contains("Python route code is compatibility/reference only; rollback requires restoring a reviewed Python route target")
        );
        assert!(boundary.gateway_surface.contains("DEFAULT_API_UPSTREAM"));
        assert!(
            boundary
                .stop_line
                .contains("gateway-routed Rust PATCH ownership")
        );
        assert!(boundary.stop_line.contains("not broad /api cutover"));
    }

    #[test]
    fn character_conversation_contracts_lock_conversation_message_send_boundary() {
        let contracts = character_conversation_contracts();
        let boundary = &contracts.conversation_message_send_boundary;

        assert_eq!(
            boundary.route,
            "POST /api/v1/conversations/{conversation_id}/messages"
        );
        assert_eq!(
            boundary.python_route,
            "backend/app/routers/conversations.py:send_message"
        );
        assert!(
            boundary
                .python_permission_gate
                .contains("non-empty content/sticker/media check")
        );
        assert!(
            boundary
                .python_permission_gate
                .contains("user-owned MediaAsset lookup")
        );
        assert_eq!(boundary.python_send_shape.len(), 13);
        assert!(
            boundary
                .python_send_shape
                .iter()
                .any(|shape| { shape.contains("preflight_candidate_conversation_message_send") })
        );
        assert_eq!(
            boundary.rust_internal_preflight_helper,
            "POST /_internal/conversations/message-send-boundary/preflight in rust/crates/api-shell/src/app.rs"
        );
        assert!(boundary.rust_preflight_query.starts_with("SELECT EXISTS"));
        assert!(
            boundary
                .rust_preflight_query
                .contains("AS owned_conversation_exists")
        );
        assert!(boundary.rust_preflight_query.contains("AS parent_exists"));
        assert!(boundary.rust_preflight_query.contains("AS sticker_exists"));
        assert!(
            boundary
                .rust_preflight_query
                .contains("AS media_assets_owned")
        );
        assert!(boundary.rust_preflight_stop_line.contains(
            "non-mutating validation shared by the Rust public send handler and Python compatibility/reference path"
        ));
        assert!(
            boundary
                .rust_preflight_stop_line
                .contains("must not insert Message rows")
        );
        assert!(boundary.gateway_surface.contains("DEFAULT_API_UPSTREAM"));
        assert!(
            boundary
                .send_contract
                .contains("materialize_chat_sse_response")
        );
        assert!(boundary.send_contract.contains("MessageMedia attachment"));
        assert!(
            boundary
                .send_contract
                .contains("conversation-to-parent-to-ordered-siblings row locking")
        );
        assert!(boundary.send_contract.contains("single-transaction"));
        assert!(
            boundary.send_contract.contains(
                "does not claim live PostgreSQL concurrency or failure-injection evidence"
            )
        );
        assert!(boundary.send_contract.contains("SSE emission"));
        assert!(boundary.send_contract.contains("SSE emission"));
        assert!(
            boundary
                .stop_line
                .contains("not table_fill/all runtime ownership")
        );
        assert!(boundary.stop_line.contains("not broad /api cutover"));
        assert!(boundary.stop_line.contains("not broad /api cutover"));
    }

    #[test]
    fn character_conversation_contracts_lock_conversation_chat_import_boundary() {
        let contracts = character_conversation_contracts();
        let boundary = &contracts.conversation_chat_import_boundary;

        assert_eq!(
            boundary.route,
            "POST /api/v1/conversations/{conversation_id}/import"
        );
        assert_eq!(
            boundary.python_route,
            "backend/app/routers/chat_import.py:import_chat_history"
        );
        assert!(boundary.python_permission_gate.contains("get_or_404"));
        assert!(boundary.python_permission_gate.contains("MAX_IMPORT_SIZE"));
        assert!(
            boundary
                .python_import_shape
                .iter()
                .any(|shape| { shape.contains("preflight_candidate_conversation_chat_import") })
        );
        assert_eq!(
            boundary.rust_internal_preflight_helper,
            "POST /_internal/conversations/chat-import-boundary/preflight in rust/crates/api-shell/src/app.rs"
        );
        assert_eq!(
            boundary.rust_preflight_query,
            "SELECT EXISTS(SELECT 1 FROM conversations WHERE id = $1 AND user_id = $2) AS owned_conversation_exists"
        );
        assert!(
            boundary
                .rust_preflight_stop_line
                .contains("non-mutating validation shared")
        );
        assert!(
            boundary
                .rust_preflight_stop_line
                .contains("file size boundary")
        );
        assert!(
            boundary
                .rust_preflight_stop_line
                .contains("must not parse uploaded content")
        );
        assert!(boundary.gateway_surface.contains("gateway-routed to Rust"));
        assert!(boundary.gateway_surface.contains("DEFAULT_API_UPSTREAM"));
        assert!(
            boundary
                .import_contract
                .contains("Rust public import handler owns multipart streaming")
        );
        assert!(
            boundary
                .import_contract
                .contains("parse_sillytavern/parse_lobehub")
        );
        assert!(boundary.import_contract.contains("merge_into_conversation"));
        assert!(boundary.stop_line.contains("parser parity"));
        assert!(
            boundary
                .stop_line
                .contains("merge_into_conversation message insert/update")
        );
        assert!(
            boundary
                .stop_line
                .contains("not table_fill/all runtime ownership")
        );
        assert!(boundary.stop_line.contains("not broad /api cutover"));
    }

    #[test]
    fn character_conversation_contracts_lock_conversation_message_regenerate_boundary() {
        let contracts = character_conversation_contracts();
        let boundary = &contracts.conversation_message_regenerate_boundary;

        assert_eq!(
            boundary.route,
            "POST /api/v1/conversations/messages/{message_id}/regenerate"
        );
        assert_eq!(
            boundary.python_route,
            "backend/app/routers/conversations.py:regenerate_message"
        );
        assert!(
            boundary
                .python_permission_gate
                .contains("assistant-role check")
        );
        assert!(
            boundary
                .python_permission_gate
                .contains("_get_owned_conversation_or_404")
        );
        assert_eq!(boundary.python_regenerate_shape.len(), 11);
        assert!(boundary.python_regenerate_shape.iter().any(|shape| {
            shape.contains("preflight_candidate_conversation_message_regenerate")
        }));
        assert_eq!(
            boundary.rust_internal_preflight_helper,
            "POST /_internal/conversations/message-regenerate-boundary/preflight in rust/crates/api-shell/src/app.rs"
        );
        assert!(boundary.rust_preflight_query.starts_with("SELECT EXISTS"));
        assert!(
            boundary
                .rust_preflight_query
                .contains("AS assistant_message_exists")
        );
        assert!(
            boundary
                .rust_preflight_query
                .contains("AS parent_pointer_exists")
        );
        assert!(
            boundary
                .rust_preflight_query
                .contains("AS parent_message_exists")
        );
        assert!(
            boundary
                .rust_preflight_stop_line
                .contains("non-mutating validation shared by the Rust public regenerate handler and Python compatibility/reference path")
        );
        assert!(
            boundary
                .rust_preflight_stop_line
                .contains("owned assistant message")
        );
        assert!(
            boundary
                .rust_preflight_stop_line
                .contains("must not assign regen_group_id")
        );
        assert!(boundary.gateway_surface.contains("DEFAULT_API_UPSTREAM"));
        assert!(
            boundary
                .regenerate_contract
                .contains("materialize_chat_sse_response")
        );
        assert!(
            boundary
                .regenerate_contract
                .contains("materialize_chat_sse_response")
        );
        assert!(boundary.regenerate_contract.contains("SSE emission"));
        assert!(
            boundary
                .regenerate_contract
                .contains("atomic regen_group_id assignment")
        );
        assert!(
            boundary
                .regenerate_contract
                .contains("concurrent regenerations share the authoritative group")
        );
        assert!(
            boundary
                .regenerate_contract
                .contains("atomic candidate insertion and sibling activation")
        );
        assert!(
            boundary
                .regenerate_contract
                .contains("original stays active when candidate creation fails")
        );
        assert!(
            boundary
                .stop_line
                .contains("not table_fill/all runtime ownership")
        );
        assert!(boundary.stop_line.contains("not broad /api cutover"));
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
