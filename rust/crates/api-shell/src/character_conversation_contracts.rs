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
                    "memory-toggle helper contract plus direct Rust public PATCH route registration and gateway regex exception; character list/detail reads are tracked as a separate GET/OPTIONS hybrid exception; character create/update beyond memory toggles remains Python"
                        .to_string(),
                cutover_ready: false,
                stop_line:
                    "Character memory-toggle hybrid does not migrate character CRUD create/update writes beyond memory toggles, permission-write behavior, memory write side effects, broad /api, or Python retirement; character list/detail reads are tracked as their own GET/OPTIONS hybrid exception."
                        .to_string(),
            },
            CharacterConversationSurfaceContract {
                route_family: "/api/v1/characters list/detail + exact DELETE + create/update residual except memory toggles".to_string(),
                phase_f_batch: "F-C characters after contract parity and permission rollback proof"
                    .to_string(),
                python_routers: vec!["backend/app/routers/characters.py".to_string()],
                rust_internal_helpers: vec![
                    "/_internal/characters/read-contracts".to_string(),
                    "/_internal/characters/error/not-found/materialize".to_string(),
                    "/_internal/characters/delete-boundary/preflight".to_string(),
                    "/_internal/character-memory/recall/create-payload".to_string(),
                    "/_internal/character-memory/recall/update-payload".to_string(),
                    "/_internal/character-memory/recall/response-payload".to_string(),
                ],
                rust_public_router: Some(
                    "GET /api/v1/characters plus GET/DELETE /api/v1/characters/{character_id} in rust/crates/api-shell/src/public_api/mod.rs; exact DELETE is gateway-routed to Rust".to_string(),
                ),
                gateway_surface: "GET/OPTIONS /api/v1/characters and GET/DELETE/OPTIONS /api/v1/characters/{character_id} -> RUST_API_UPSTREAM exact/regex exceptions with non-allowed-method fallback to DEFAULT_API_UPSTREAM; only exact character DELETE is Rust-owned among character writes".to_string(),
                traffic_owner: "hybrid (character list/detail GET/OPTIONS plus exact DELETE -> Rust; Python router remains rollback/create-update owner)".to_string(),
                db_write_owner: "hybrid (Rust owns exact DELETE /api/v1/characters/{character_id}; Python remains create/update and rollback owner)".to_string(),
                job_emitter_owner: "Python where write side effects exist".to_string(),
                rollback_target: "Python via removing the character list/detail GET/OPTIONS plus exact DELETE nginx exceptions or routing them to DEFAULT_API_UPSTREAM".to_string(),
                parity_status:
                    "read/error/memory-recall helper contracts plus gateway-routed Rust GET/OPTIONS list/detail exceptions and exact Rust DELETE; memory-toggle write is a separate hybrid exception; production create/update remains Python"
                        .to_string(),
                cutover_ready: false,
                stop_line:
                    "Character GET/OPTIONS plus exact DELETE hybrid and helper contracts do not migrate character create/update writes, permission-write behavior beyond the owned delete, memory write side effects beyond DB cascade, broad /api, or Python retirement."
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
                    "GET/OPTIONS /api/v1/conversations, GET/OPTIONS /api/v1/conversations/{conversation_id}, GET/OPTIONS /api/v1/conversations/{conversation_id}/messages, and GET/OPTIONS /api/v1/conversations/{conversation_id}/branches in rust/crates/api-shell/src/public_api/mod.rs".to_string(),
                ),
                gateway_surface: "GET/OPTIONS /api/v1/conversations, GET/OPTIONS /api/v1/conversations/{conversation_id}, GET/OPTIONS /api/v1/conversations/{conversation_id}/messages, and GET/OPTIONS /api/v1/conversations/{conversation_id}/branches -> RUST_API_UPSTREAM exact/regex exceptions with non-GET/OPTIONS fallback to DEFAULT_API_UPSTREAM; POST/PATCH/DELETE conversation routes, chat import, SSE/message writes, regeneration, branch switching, and broad location /api/ remain DEFAULT_API_UPSTREAM".to_string(),
                traffic_owner: "hybrid (conversation read GET/OPTIONS exceptions -> Rust; Python router remains chat import/SSE/write/regeneration and rollback owner)".to_string(),
                db_write_owner:
                    "Python for conversation/message writes, chat import, branch-switch mutations, regeneration, and SSE; Rust read-only handlers plus internal non-mutating conversation CREATE/DELETE/UPDATE/BRANCH-SWITCH/MESSAGE-DELETE/MESSAGE-BATCH-DELETE/MESSAGE-EDIT/MESSAGE-SEND/CHAT-IMPORT-PREFLIGHT/MESSAGE-REGENERATE preflights only"
                        .to_string(),
                job_emitter_owner: "Python public route for SSE/chat generation".to_string(),
                rollback_target: "Python via removing the conversation read nginx exceptions".to_string(),
                parity_status:
                    "gateway-routed Rust GET/OPTIONS conversation list/detail/messages/branches read exceptions and internal non-mutating conversation CREATE/DELETE/UPDATE/BRANCH-SWITCH/MESSAGE-DELETE/MESSAGE-BATCH-DELETE/MESSAGE-EDIT/MESSAGE-SEND/CHAT-IMPORT-PREFLIGHT/MESSAGE-REGENERATE preflights exist; chat import, SSE, message send/write/regeneration, branch-switch mutation, cleanup, and conversation writes remain Python"
                        .to_string(),
                cutover_ready: false,
                stop_line:
                    "Conversation read-only hybrid plus internal CREATE/DELETE/UPDATE/BRANCH-SWITCH/MESSAGE-DELETE/MESSAGE-BATCH-DELETE/MESSAGE-EDIT/MESSAGE-SEND/CHAT-IMPORT-PREFLIGHT/MESSAGE-REGENERATE preflights is not chat import ownership, not SSE event ownership, not message send/write/regeneration ownership, not branch-switch mutation, not gateway-routed message PATCH ownership, not gateway-routed message DELETE ownership, not gateway-routed message delete-from ownership, not gateway-routed conversation CRUD write transfer, not cleanup ownership transfer, not broad /api cutover, and not Python retirement."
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
            stop_line: "Character DELETE boundary proves owned delete preflight shape, bounded Rust public DELETE execution, and cascade inventory; Python remains rollback/direct-route owner, and this is not create/update ownership, not manual downstream cleanup ownership beyond DB cascade, not memory-write side-effect ownership, not broad /api cutover, and not Python retirement.".to_string(),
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
                "Rust preflight is non-mutating internal prep only: it validates create-field allowlist and required character_id boundary; it must not validate character ownership, resolve user_profile_id, insert Conversation rows, commit or refresh, materialize ConversationResponse, or add a gateway POST exception."
                    .to_string(),
            gateway_surface: "POST /api/v1/conversations is not gateway-routed to Rust; nginx conversation list location accepts only GET/OPTIONS and non-GET/OPTIONS falls back to DEFAULT_API_UPSTREAM".to_string(),
            create_contract: "Python remains owner of user-profile resolution and ownership validation, Conversation construction, db.add/commit/refresh, default status/database defaults, and ConversationResponse materialization after successful commit".to_string(),
            stop_line: "Conversation CREATE boundary prep proves create-field preflight shape and Python candidate_write preflight invocation only; Python still resolves user_profile_id ownership, constructs and inserts Conversation, executes db.commit/db.refresh, and materializes ConversationResponse, and this is not gateway-routed POST ownership, not chat import/SSE/message send/write/regeneration ownership, not broad /api cutover, and not Python retirement.".to_string(),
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
                "Rust preflight is non-mutating internal prep only: it validates owned-conversation existence only and returns delete/cleanup metadata; it must not execute DELETE, collect message IDs, mark memory health stale, delete vectors, or clean table memory."
                    .to_string(),
            gateway_surface: "DELETE /api/v1/conversations/{conversation_id} is not gateway-routed to Rust; nginx conversation detail location accepts only GET/OPTIONS and non-GET/OPTIONS falls back to DEFAULT_API_UPSTREAM".to_string(),
            cleanup_contract: "Python remains owner of message-id inventory, db.delete/commit, best-effort mark_memory_health_stale, delete_vectors_by_message_ids, and cleanup_table_memory_by_message_ids after successful commit".to_string(),
            stop_line: "Conversation DELETE boundary prep proves owned delete preflight shape and Python candidate_write preflight invocation only; Python still collects message IDs, executes db.delete/commit, and runs best-effort memory/vector cleanup, and this is not gateway-routed DELETE ownership, not message send/write/regeneration or SSE ownership, not broad /api cutover, and not Python retirement.".to_string(),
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
                "Rust preflight is non-mutating internal prep only: it validates owned-conversation existence only and returns sparse update metadata; it must not execute UPDATE, validate user_profile_id ownership, set title/status/profile bindings, commit or refresh, or add a gateway PATCH exception."
                    .to_string(),
            gateway_surface: "PATCH /api/v1/conversations/{conversation_id} is not gateway-routed to Rust; nginx conversation detail location accepts only GET/OPTIONS and non-GET/OPTIONS falls back to DEFAULT_API_UPSTREAM".to_string(),
            update_contract: "Python remains owner of user_profile_id null rejection and validation, title/status/profile mutation, db.commit/db.refresh, message count lookup, profile-name lookup, and ConversationResponse materialization after successful commit".to_string(),
            stop_line: "Conversation UPDATE boundary prep proves owned update preflight shape and Python candidate_write preflight invocation only; Python still validates user_profile_id null/ownership, applies title/status/profile mutation, executes db.commit/db.refresh, message count/profile lookup, and response materialization, and this is not gateway-routed PATCH ownership, not chat import/SSE/message send/write/regeneration ownership, not broad /api cutover, and not Python retirement.".to_string(),
        },
        conversation_branch_switch_boundary: ConversationBranchSwitchBoundaryContract {
            route: "POST /api/v1/conversations/{conversation_id}/branches/switch".to_string(),
            python_route: "backend/app/routers/conversations.py:switch_branch".to_string(),
            python_permission_gate: "_get_owned_conversation_or_404(db, conversation_id=conversation_id, user_id=user.id) plus _get_user_message(db, user.id, body.message_id) and msg.conversation_id == conversation_id before branch-switch mutation".to_string(),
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
            gateway_surface: "POST /api/v1/conversations/{conversation_id}/branches/switch is not gateway-routed to Rust; nginx conversation branches location accepts only GET/OPTIONS and non-GET/OPTIONS falls back to DEFAULT_API_UPSTREAM".to_string(),
            switch_contract: "Python remains owner of _get_owned_conversation_or_404, _get_user_message, message-in-conversation validation, deactivate_siblings, msg.is_active mutation, db.commit/db.refresh, _enrich_messages, and MessageResponse materialization after successful preflight".to_string(),
            stop_line: "Conversation branch-switch boundary prep proves owned message-in-conversation preflight shape and Python candidate_write preflight invocation only; Python still validates message/conversation ownership, deactivates siblings, marks the selected message active, executes db.commit/db.refresh, enriches media, and materializes MessageResponse, and this is not gateway-routed branch-switch POST ownership, not chat import/SSE/message send/write/regeneration ownership, not broad /api cutover, and not Python retirement.".to_string(),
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
            gateway_surface: "DELETE /api/v1/conversations/messages/{message_id} is not gateway-routed to Rust; it falls through broad location /api/ to DEFAULT_API_UPSTREAM".to_string(),
            delete_contract: "Python remains owner of _get_user_message, _get_owned_conversation_or_404, msg.is_deleted mutation, db.commit, mark_memory_health_stale, delete_vectors_by_message_ids, and cleanup_table_memory_by_message_ids after successful preflight".to_string(),
            stop_line: "Conversation message-delete boundary prep proves owned message-in-conversation preflight shape and Python candidate_write preflight invocation only; Python still soft-deletes the message, executes db.commit, and runs best-effort memory/vector cleanup, and this is not gateway-routed message DELETE ownership, not chat import/SSE/message send/write/regeneration ownership, not broad /api cutover, and not Python retirement.".to_string(),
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
            gateway_surface: "POST /api/v1/conversations/{conversation_id}/messages/delete-from is not gateway-routed to Rust; it falls through broad location /api/ to DEFAULT_API_UPSTREAM".to_string(),
            delete_from_contract: "Python remains owner of _get_owned_conversation_or_404, _get_user_message, anchor conversation validation, message-id inventory, UPDATE messages SET is_deleted, db.commit, mark_memory_health_stale, delete_vectors_by_message_ids, cleanup_table_memory_by_message_ids, and BatchDeleteResult materialization after successful preflight".to_string(),
            stop_line: "Conversation message batch-delete boundary prep proves owned anchor message-in-conversation preflight shape and Python candidate_write preflight invocation only; Python still collects message ids, executes UPDATE messages SET is_deleted, commits, runs best-effort memory/vector cleanup, and materializes BatchDeleteResult, and this is not gateway-routed delete-from ownership, not chat import/SSE/message send/write/regeneration ownership, not broad /api cutover, and not Python retirement.".to_string(),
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
            gateway_surface: "PATCH /api/v1/conversations/messages/{message_id} is not gateway-routed to Rust; it falls through broad location /api/ to DEFAULT_API_UPSTREAM".to_string(),
            edit_contract: "Python remains owner of _get_user_message, content mutation, db.commit/db.refresh, _enrich_messages, and MessageResponse materialization after successful preflight".to_string(),
            stop_line: "Conversation message-edit boundary prep proves owned message preflight shape and Python candidate_write preflight invocation only; Python still mutates content, executes db.commit/db.refresh, enriches media, and materializes MessageResponse, and this is not gateway-routed message PATCH ownership, not chat import/SSE/message send/write/regeneration ownership, not broad /api cutover, and not Python retirement.".to_string(),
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
                "Rust preflight is non-mutating internal prep only: it validates owned conversation, non-empty content/sticker/media boundary, optional parent message, user-owned media assets, and user-owned sticker gate before Python message creation; it must not insert Message rows, attach MessageMedia rows, commit or refresh, deactivate siblings, call stream_chat_response, emit SSE, or add a gateway message-send POST exception."
                    .to_string(),
            gateway_surface: "POST /api/v1/conversations/{conversation_id}/messages is not gateway-routed to Rust; nginx conversation messages location accepts only GET/OPTIONS and non-GET/OPTIONS falls back to DEFAULT_API_UPSTREAM".to_string(),
            send_contract: "Python remains owner of _get_owned_conversation_or_404, empty-send rejection, _validate_parent, media/sticker lookup, Message construction, db.add/commit/refresh, MessageMedia attachment, deactivate_siblings, stream_chat_response, SSE emission, and _streaming_response after successful preflight".to_string(),
            stop_line: "Conversation message-send boundary prep proves owned conversation, non-empty content/sticker/media, parent, media, and sticker preflight shape and Python candidate_write preflight invocation only; Python still inserts Message rows, attaches MessageMedia rows, commits/refreshes, deactivates siblings, calls stream_chat_response, emits SSE, and streams the response, and this is not gateway-routed message send ownership, not chat import/SSE/message send/write ownership, not broad /api cutover, and not Python retirement.".to_string(),
        },
        conversation_chat_import_boundary: ConversationChatImportBoundaryContract {
            route: "POST /api/v1/conversations/{conversation_id}/import".to_string(),
            python_route: "backend/app/routers/chat_import.py:import_chat_history".to_string(),
            python_permission_gate: "get_or_404(db, Conversation, id=conversation_id, user_id=user.id) plus ImportFormat query validation, filename extension validation, and streaming MAX_IMPORT_SIZE enforcement before parser/merge".to_string(),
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
                "Rust preflight is non-mutating internal prep only: it validates owned conversation, allowed import format, filename extension, and file size boundary before Python import parsing/merge; it must not parse uploaded content, call parse_sillytavern or parse_lobehub, call merge_into_conversation, insert or update Message rows, rebuild parent chains or regen sibling parents, commit or refresh, or add a gateway chat-import POST exception."
                    .to_string(),
            gateway_surface: "POST /api/v1/conversations/{conversation_id}/import is not gateway-routed to Rust; nginx conversation UUID location accepts only GET/OPTIONS and non-GET/OPTIONS falls back to DEFAULT_API_UPSTREAM".to_string(),
            import_contract: "Python remains owner of UploadFile streaming, parse_sillytavern/parse_lobehub, merge_into_conversation, Message construction/update, parent-chain and regen-sibling parent repair, db.add/commit/refresh, and ChatImportResponse materialization after successful preflight".to_string(),
            stop_line: "Conversation chat-import boundary prep proves owned conversation, import format, filename extension, and file size preflight shape plus Python candidate_write preflight invocation only; Python still parses uploads, calls merge_into_conversation, inserts/updates Message rows, rebuilds parent chains and regen sibling parents, commits/refreshes, and materializes ChatImportResponse, and this is not gateway-routed chat import ownership, not chat import runtime ownership, not message write ownership, not broad /api cutover, and not Python retirement.".to_string(),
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
                "Rust preflight is non-mutating internal prep only: it validates the owned assistant message and parent-message gate before Python mutation; it must not assign regen_group_id, mark the original inactive, commit or refresh, load the parent message for streaming, call stream_chat_response, emit SSE, or add a gateway regenerate exception."
                    .to_string(),
            gateway_surface: "POST /api/v1/conversations/messages/{message_id}/regenerate is not gateway-routed to Rust; it falls through broad location /api/ to DEFAULT_API_UPSTREAM".to_string(),
            regenerate_contract: "Python remains owner of _get_user_message, assistant-role rejection, _get_owned_conversation_or_404, regen_group_id assignment, original.is_active mutation, db.commit, parent message loading, stream_chat_response, SSE emission, and _streaming_response after successful preflight".to_string(),
            stop_line: "Conversation message-regenerate boundary prep proves owned assistant message plus parent-message preflight shape and Python candidate_write preflight invocation only; Python still assigns regen_group_id, marks the original inactive, commits, loads the parent message, calls stream_chat_response, emits SSE, and streams the response, and this is not gateway-routed message regenerate ownership, not chat import/SSE/message send/write ownership, not broad /api cutover, and not Python retirement.".to_string(),
        },
        non_claims: vec![
            "not full public /api/v1/characters cutover".to_string(),
            "not character create/update ownership transfer beyond memory toggles and exact DELETE".to_string(),
            "not memory-write ownership transfer beyond memory toggles".to_string(),
            "not full public /api/v1/conversations cutover".to_string(),
            "not gateway-routed chat import ownership transfer".to_string(),
            "not chat import parser/merge runtime ownership transfer".to_string(),
            "not gateway-routed conversation PATCH ownership transfer".to_string(),
            "not gateway-routed conversation DELETE ownership transfer".to_string(),
            "not gateway-routed message send ownership transfer".to_string(),
            "not gateway-routed message PATCH ownership transfer".to_string(),
            "not gateway-routed message DELETE ownership transfer".to_string(),
            "not gateway-routed message delete-from ownership transfer".to_string(),
            "not gateway-routed message regenerate ownership transfer".to_string(),
            "not conversation/message send/write/regeneration or SSE ownership transfer".to_string(),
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
                    == "/api/v1/characters list/detail + exact DELETE + create/update residual except memory toggles"
            })
            .expect("character surface");
        assert_eq!(
            character.rust_public_router.as_deref(),
            Some(
                "GET /api/v1/characters plus GET/DELETE /api/v1/characters/{character_id} in rust/crates/api-shell/src/public_api/mod.rs; exact DELETE is gateway-routed to Rust"
            )
        );
        assert_eq!(
            character.gateway_surface,
            "GET/OPTIONS /api/v1/characters and GET/DELETE/OPTIONS /api/v1/characters/{character_id} -> RUST_API_UPSTREAM exact/regex exceptions with non-allowed-method fallback to DEFAULT_API_UPSTREAM; only exact character DELETE is Rust-owned among character writes"
        );
        assert_eq!(
            character.traffic_owner,
            "hybrid (character list/detail GET/OPTIONS plus exact DELETE -> Rust; Python router remains rollback/create-update owner)"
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
        assert!(conversation.parity_status.contains(
            "internal non-mutating conversation CREATE/DELETE/UPDATE/BRANCH-SWITCH/MESSAGE-DELETE/MESSAGE-BATCH-DELETE/MESSAGE-EDIT/MESSAGE-SEND/CHAT-IMPORT-PREFLIGHT/MESSAGE-REGENERATE preflights"
        ));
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
        assert!(boundary.stop_line.contains("not create/update ownership"));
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
                .contains("Python remains owner of user-profile resolution")
        );
        assert!(
            boundary
                .gateway_surface
                .contains("falls back to DEFAULT_API_UPSTREAM")
        );
        assert!(
            boundary
                .stop_line
                .contains("not gateway-routed POST ownership")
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
                .contains("Python remains owner of message-id inventory")
        );
        assert!(
            boundary
                .gateway_surface
                .contains("falls back to DEFAULT_API_UPSTREAM")
        );
        assert!(
            boundary
                .stop_line
                .contains("not gateway-routed DELETE ownership")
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
                .contains("must not execute UPDATE")
        );
        assert!(
            boundary
                .rust_preflight_stop_line
                .contains("validate user_profile_id ownership")
        );
        assert!(
            boundary
                .update_contract
                .contains("Python remains owner of user_profile_id null rejection")
        );
        assert!(
            boundary
                .gateway_surface
                .contains("falls back to DEFAULT_API_UPSTREAM")
        );
        assert!(
            boundary
                .stop_line
                .contains("not gateway-routed PATCH ownership")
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
                .contains("Python remains owner of _get_owned_conversation_or_404")
        );
        assert!(
            boundary
                .gateway_surface
                .contains("falls back to DEFAULT_API_UPSTREAM")
        );
        assert!(
            boundary
                .stop_line
                .contains("not gateway-routed branch-switch POST ownership")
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
                .contains("Python remains owner of _get_user_message")
        );
        assert!(boundary.gateway_surface.contains("DEFAULT_API_UPSTREAM"));
        assert!(
            boundary
                .stop_line
                .contains("not gateway-routed message DELETE ownership")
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
        assert!(
            boundary
                .delete_from_contract
                .contains("Python remains owner of _get_owned_conversation_or_404")
        );
        assert!(boundary.gateway_surface.contains("DEFAULT_API_UPSTREAM"));
        assert!(
            boundary
                .stop_line
                .contains("not gateway-routed delete-from ownership")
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
                .contains("Python remains owner of _get_user_message")
        );
        assert!(boundary.gateway_surface.contains("DEFAULT_API_UPSTREAM"));
        assert!(
            boundary
                .stop_line
                .contains("not gateway-routed message PATCH ownership")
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
        assert!(
            boundary
                .rust_preflight_stop_line
                .contains("non-mutating internal prep only")
        );
        assert!(
            boundary
                .rust_preflight_stop_line
                .contains("must not insert Message rows")
        );
        assert!(boundary.gateway_surface.contains("DEFAULT_API_UPSTREAM"));
        assert!(
            boundary
                .send_contract
                .contains("Python remains owner of _get_owned_conversation_or_404")
        );
        assert!(boundary.send_contract.contains("MessageMedia attachment"));
        assert!(boundary.send_contract.contains("stream_chat_response"));
        assert!(boundary.send_contract.contains("SSE emission"));
        assert!(
            boundary
                .stop_line
                .contains("not gateway-routed message send ownership")
        );
        assert!(
            boundary
                .stop_line
                .contains("not chat import/SSE/message send/write ownership")
        );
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
                .contains("non-mutating internal prep only")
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
        assert!(boundary.gateway_surface.contains("DEFAULT_API_UPSTREAM"));
        assert!(
            boundary
                .import_contract
                .contains("Python remains owner of UploadFile streaming")
        );
        assert!(
            boundary
                .import_contract
                .contains("parse_sillytavern/parse_lobehub")
        );
        assert!(boundary.import_contract.contains("merge_into_conversation"));
        assert!(
            boundary
                .stop_line
                .contains("not gateway-routed chat import ownership")
        );
        assert!(
            boundary
                .stop_line
                .contains("not chat import runtime ownership")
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
                .contains("non-mutating internal prep only")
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
                .contains("Python remains owner of _get_user_message")
        );
        assert!(
            boundary
                .regenerate_contract
                .contains("stream_chat_response")
        );
        assert!(boundary.regenerate_contract.contains("SSE emission"));
        assert!(
            boundary
                .stop_line
                .contains("not gateway-routed message regenerate ownership")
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
