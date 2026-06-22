use serde::{Deserialize, Serialize};
use serde_json::{Map, Value, json};

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct CharacterWriteFieldContract {
    pub field: String,
    pub create_request: String,
    pub update_request: String,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct CharacterWriteOperationContract {
    pub operation: String,
    pub python_route: String,
    pub request_model: String,
    pub rust_internal_helpers: Vec<String>,
    pub rust_public_router: Option<String>,
    pub gateway_surface: String,
    pub request_shape: Vec<String>,
    pub defaults_and_nulls: Vec<String>,
    pub python_side_effects: Vec<String>,
    pub candidate_helpers: Vec<String>,
    pub traffic_owner: String,
    pub db_write_owner: String,
    pub job_emitter_owner: String,
    pub rollback_target: String,
    pub cutover_ready: bool,
    pub stop_line: String,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct CharacterWriteContracts {
    pub schema_fields: Vec<CharacterWriteFieldContract>,
    pub operations: Vec<CharacterWriteOperationContract>,
    pub non_claims: Vec<String>,
}

pub fn character_write_contracts() -> CharacterWriteContracts {
    CharacterWriteContracts {
        schema_fields: vec![
            CharacterWriteFieldContract {
                field: "name".to_string(),
                create_request: "required string, min_length=1, max_length=100".to_string(),
                update_request: "optional sparse string, min_length=1, max_length=100".to_string(),
            },
            CharacterWriteFieldContract {
                field: "avatar_url".to_string(),
                create_request: "optional nullable string, default None".to_string(),
                update_request: "optional sparse nullable string".to_string(),
            },
            CharacterWriteFieldContract {
                field: "embedding_model".to_string(),
                create_request: "optional nullable string, default None".to_string(),
                update_request: "not accepted by CharacterUpdate".to_string(),
            },
            CharacterWriteFieldContract {
                field: "embedding_dim".to_string(),
                create_request: "integer default 4096".to_string(),
                update_request: "not accepted by CharacterUpdate".to_string(),
            },
            CharacterWriteFieldContract {
                field: "prompt_template_id/diary_template_id/moment_template_id".to_string(),
                create_request: "optional nullable UUIDs validated by validate_template_bindings".to_string(),
                update_request: "optional sparse nullable UUIDs validated by validate_template_bindings".to_string(),
            },
            CharacterWriteFieldContract {
                field: "chat_scheme_id/diary_scheme_id/moment_scheme_id".to_string(),
                create_request: "optional nullable UUIDs filled by fill_default_scheme_ids then validate_scheme_bindings".to_string(),
                update_request: "optional sparse nullable UUIDs validated by validate_scheme_bindings; no default fill on update".to_string(),
            },
            CharacterWriteFieldContract {
                field: "diary_enabled/moment_enabled/festivals_enabled".to_string(),
                create_request: "booleans default True".to_string(),
                update_request: "optional sparse booleans".to_string(),
            },
            CharacterWriteFieldContract {
                field: "diary_auto_rule".to_string(),
                create_request: "optional object; router replaces None with DEFAULT_DIARY_AUTO_RULE".to_string(),
                update_request: "optional sparse object; explicit null resets to DEFAULT_DIARY_AUTO_RULE".to_string(),
            },
            CharacterWriteFieldContract {
                field: "moment_auto_rule".to_string(),
                create_request: "optional object; router replaces None with DEFAULT_MOMENT_AUTO_RULE".to_string(),
                update_request: "optional sparse object; explicit null resets to DEFAULT_MOMENT_AUTO_RULE".to_string(),
            },
            CharacterWriteFieldContract {
                field: "memory_recall_config".to_string(),
                create_request: "optional object; missing/null expands to full MEMORY_RECALL_CONFIG_DEFAULTS or Rust create-payload helper output".to_string(),
                update_request: "optional sparse object; omitted leaves existing value, explicit null resets defaults, object writes sparse normalized patch".to_string(),
            },
        ],
        operations: vec![
            CharacterWriteOperationContract {
                operation: "POST /api/v1/characters create".to_string(),
                python_route: "backend/app/routers/characters.py:create_character".to_string(),
                request_model: "backend/app/schemas/character.py:CharacterCreate".to_string(),
                rust_internal_helpers: vec![
                    "/_internal/characters/write-contracts".to_string(),
                    "/_internal/characters/write-defaults/create-payload".to_string(),
                    "/_internal/character-memory/recall/create-payload".to_string(),
                    "/_internal/characters/create-boundary/preflight".to_string(),
                    "/_internal/character-memory/recall/response-payload".to_string(),
                ],
                rust_public_router: Some(
                    "POST /api/v1/characters in rust/crates/api-shell/src/public_api/mod.rs".to_string(),
                ),
                gateway_surface: "POST/OPTIONS /api/v1/characters -> RUST_API_UPSTREAM exact exception with non-matching methods falling back to DEFAULT_API_UPSTREAM".to_string(),
                request_shape: vec![
                    "CharacterCreate.model_dump() includes create defaults before router-side default repair".to_string(),
                    "name is required and bounded to 1..100 characters".to_string(),
                    "embedding_dim defaults to 4096 and is create-only".to_string(),
                    "template and scheme ids are nullable UUID bindings".to_string(),
                    "memory_recall_config accepts modern and legacy alias shape through MemoryRecallConfig normalization".to_string(),
                ],
                defaults_and_nulls: vec![
                    "diary_auto_rule None -> DEFAULT_DIARY_AUTO_RULE".to_string(),
                    "moment_auto_rule None -> DEFAULT_MOMENT_AUTO_RULE".to_string(),
                    "memory_recall_config missing/null -> full MEMORY_RECALL_CONFIG_DEFAULTS unless Rust candidate helper supplies equivalent payload".to_string(),
                    "diary_enabled, moment_enabled, festivals_enabled default true".to_string(),
                ],
                python_side_effects: vec![
                    "Python compatibility/reference route contains ensure_default_prompt_templates(db, user.id)".to_string(),
                    "Rust public create handler calls ensure_default_prompt_schemes(pool, user.id), which ensures default templates before schemes".to_string(),
                    "Rust public create handler runs preflight_character_create before fill_default_scheme_ids/validation/insert".to_string(),
                    "Rust public create handler fills default scheme ids, validates template bindings, validates scheme bindings, and inserts AICharacter".to_string(),
                    "Rust public create handler performs best-effort ensure_default_fill_scheme, ensure_default_table_scheme, and upsert_auto_fill_config after create".to_string(),
                ],
                candidate_helpers: vec![
                    "build_character_create_write_defaults_payload(...) patches diary_auto_rule and moment_auto_rule defaults for the Rust public create handler".to_string(),
                    "build_character_create_memory_recall_payload(...) normalizes memory_recall_config before insert".to_string(),
                    "preflight_character_create(user_id=..., create_fields=...) validates create-field allowlist and required name boundary before Rust insert".to_string(),
                    "build_character_response_memory_recall_payload(...) materializes AICharacter response shape".to_string(),
                ],
                traffic_owner: "Rust-owned route-family (POST/OPTIONS /api/v1/characters -> Rust; no mounted Python characters rollback target)".to_string(),
                db_write_owner: "Rust public create handler inserts AICharacter and best-effort auto-fill config defaults; Python characters router not mounted".to_string(),
                job_emitter_owner: "n/a".to_string(),
                rollback_target: "No Python characters rollback target; restore reviewed Python characters route target or approved service before rollback".to_string(),
                cutover_ready: false,
                stop_line: "Create now lands on Rust through a Rust-owned route-family with no mounted Python characters rollback target; Rust public handler owns defaults, binding validation, AICharacter insert, response materialization, and best-effort auto-fill config default setup. This is not memory-write side-effect ownership beyond character row/default auto-fill config setup, not conversations/chat/SSE, not model-preset CRUD, not generated-image/media Vision side effects, not runtime/scheduler handoff, not storage/artifact handoff, not broad /api cutover, and not Python retirement.".to_string(),
            },
            CharacterWriteOperationContract {
                operation: "PATCH /api/v1/characters/{character_id} update".to_string(),
                python_route: "backend/app/routers/characters.py:update_character".to_string(),
                request_model: "backend/app/schemas/character.py:CharacterUpdate".to_string(),
                rust_internal_helpers: vec![
                    "/_internal/characters/write-contracts".to_string(),
                    "/_internal/characters/write-defaults/update-payload".to_string(),
                    "/_internal/character-memory/recall/update-payload".to_string(),
                    "/_internal/characters/update-boundary/preflight".to_string(),
                    "/_internal/character-memory/recall/response-payload".to_string(),
                ],
                rust_public_router: Some(
                    "PATCH /api/v1/characters/{character_id} in rust/crates/api-shell/src/public_api/mod.rs".to_string(),
                ),
                gateway_surface: "PATCH/OPTIONS /api/v1/characters/{character_id} -> RUST_API_UPSTREAM UUID regex exception with non-matching methods falling back to DEFAULT_API_UPSTREAM".to_string(),
                request_shape: vec![
                    "CharacterUpdate.model_dump(exclude_unset=True) preserves sparse update semantics".to_string(),
                    "omitted fields leave existing character columns unchanged".to_string(),
                    "explicit null resets only diary_auto_rule, moment_auto_rule, and memory_recall_config defaults where router handles them".to_string(),
                    "template and scheme ids are nullable UUID bindings validated before setattr".to_string(),
                    "memory_recall_config object writes a sparse normalized patch, not a full create payload".to_string(),
                ],
                defaults_and_nulls: vec![
                    "diary_auto_rule explicit null -> DEFAULT_DIARY_AUTO_RULE".to_string(),
                    "moment_auto_rule explicit null -> DEFAULT_MOMENT_AUTO_RULE".to_string(),
                    "memory_recall_config omitted -> no update_data field".to_string(),
                    "memory_recall_config explicit null -> full MEMORY_RECALL_CONFIG_DEFAULTS or Rust update-payload helper equivalent".to_string(),
                ],
                python_side_effects: vec![
                    "Python compatibility/reference route contains _load_owned_character_or_404(db, character_id, user.id)".to_string(),
                    "Rust public update handler runs preflight_character_update before validation/update".to_string(),
                    "Rust public update handler validates template bindings and scheme bindings for supplied non-null UUIDs".to_string(),
                    "Rust public update handler preserves sparse semantics, explicit null resets for diary_auto_rule/moment_auto_rule/memory_recall_config, and RETURNING response materialization".to_string(),
                ],
                candidate_helpers: vec![
                    "Rust public update handler applies explicit diary_auto_rule and moment_auto_rule null defaults inline".to_string(),
                    "build_character_update_memory_recall_payload(...) normalizes sparse memory_recall_config update semantics".to_string(),
                    "preflight_character_update(user_id=..., character_id=..., update_fields=...) validates owned-character and sparse-field boundary before Rust update".to_string(),
                    "build_character_response_memory_recall_payload(...) materializes AICharacter response shape".to_string(),
                ],
                traffic_owner: "Rust-owned route-family (PATCH/OPTIONS /api/v1/characters/{character_id} -> Rust; no mounted Python characters rollback target)".to_string(),
                db_write_owner: "Rust public update handler updates AICharacter sparse row fields; Python characters router not mounted".to_string(),
                job_emitter_owner: "n/a".to_string(),
                rollback_target: "No Python characters rollback target; restore reviewed Python characters route target or approved service before rollback".to_string(),
                cutover_ready: false,
                stop_line: "Update now lands on Rust through a Rust-owned route-family with no mounted Python characters rollback target; Rust public handler owns owned-character preflight, template/scheme validation, sparse AICharacter row update, null/default normalization, and response materialization. This is not memory-write side-effect ownership beyond character row fields, not conversations/chat/SSE, not model-preset CRUD, not generated-image/media Vision side effects, not runtime/scheduler handoff, not storage/artifact handoff, not broad /api cutover, and not Python retirement.".to_string(),
            },
        ],
        non_claims: vec![
            "not Python characters rollback target remains; no mounted Python characters rollback target"
                .to_string(),
            "not memory-write side-effect ownership beyond character row/default auto-fill config setup".to_string(),
            "not conversations/chat/SSE ownership".to_string(),
            "not model-preset CRUD ownership".to_string(),
            "not generated-image/media Vision side-effect ownership".to_string(),
            "not schedulers/workers ownership".to_string(),
            "not storage/artifact handoff".to_string(),
            "not broad public /api cutover".to_string(),
            "not Python retirement".to_string(),
        ],
    }
}

pub fn build_character_create_write_defaults_payload(raw: &Map<String, Value>) -> Value {
    json!({
        "diary_auto_rule": defaulted_rule(raw, "diary_auto_rule", default_diary_auto_rule()),
        "moment_auto_rule": defaulted_rule(raw, "moment_auto_rule", default_moment_auto_rule()),
    })
}

pub fn build_character_update_write_defaults_payload(raw: &Map<String, Value>) -> Value {
    let mut payload = Map::new();
    patch_explicit_rule_default(
        raw,
        &mut payload,
        "diary_auto_rule",
        default_diary_auto_rule(),
    );
    patch_explicit_rule_default(
        raw,
        &mut payload,
        "moment_auto_rule",
        default_moment_auto_rule(),
    );
    Value::Object(payload)
}

fn patch_explicit_rule_default(
    raw: &Map<String, Value>,
    payload: &mut Map<String, Value>,
    key: &'static str,
    default: Value,
) {
    if let Some(value) = raw.get(key) {
        payload.insert(key.to_string(), defaulted_value(value, default));
    }
}

fn defaulted_rule(raw: &Map<String, Value>, key: &'static str, default: Value) -> Value {
    raw.get(key)
        .map(|value| defaulted_value(value, default.clone()))
        .unwrap_or(default)
}

fn defaulted_value(value: &Value, default: Value) -> Value {
    if value.is_null() {
        default
    } else {
        value.clone()
    }
}

fn default_diary_auto_rule() -> Value {
    json!({
        "time": "23:00"
    })
}

fn default_moment_auto_rule() -> Value {
    json!({
        "mode": "fixed_time",
        "daily_max_posts": 1,
        "fixed_time": {
            "time": "20:00"
        },
        "probability": {
            "interval_minutes": 60,
            "probability": 0.3
        },
        "random_window": {
            "start_time": "09:00",
            "end_time": "22:00",
            "posts_per_day": 1
        }
    })
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::{Map, Value};

    use super::{CharacterWriteContracts, character_write_contracts};
    use crate::{
        MemoryRecallFieldState, build_character_create_write_defaults_payload,
        build_character_update_memory_recall_payload,
        build_character_update_write_defaults_payload,
        default_character_memory_recall_config_payload,
    };

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn character_write_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("character_write_contracts.json"))
            .expect("fixture should exist");
        let contracts: CharacterWriteContracts =
            serde_json::from_str(&raw).expect("fixture should be valid json");

        assert_eq!(character_write_contracts(), contracts);
    }

    #[test]
    fn character_write_contracts_record_gateway_routed_rust_create_update() {
        let contracts = character_write_contracts();

        assert_eq!(contracts.operations.len(), 2);
        assert!(contracts.operations.iter().all(|operation| {
            operation.traffic_owner.contains("-> Rust")
                && operation
                    .traffic_owner
                    .contains("no mounted Python characters rollback target")
                && operation.db_write_owner.starts_with("Rust public")
                && operation
                    .db_write_owner
                    .contains("Python characters router not mounted")
                && operation.rust_public_router.is_some()
                && !operation.cutover_ready
                && operation.gateway_surface.contains("RUST_API_UPSTREAM")
                && operation
                    .rollback_target
                    .starts_with("No Python characters rollback target")
        }));
        assert!(contracts.operations.iter().any(|operation| {
            operation.operation == "POST /api/v1/characters create"
                && operation
                    .rust_public_router
                    .as_deref()
                    .is_some_and(|route| route.contains("POST /api/v1/characters"))
                && operation.python_side_effects.iter().any(|effect| {
                    effect
                        .contains("Rust public create handler calls ensure_default_prompt_schemes")
                })
                && operation
                    .candidate_helpers
                    .iter()
                    .any(|helper| helper.contains("build_character_create_write_defaults_payload"))
                && operation
                    .rust_internal_helpers
                    .iter()
                    .any(|helper| helper == "/_internal/characters/create-boundary/preflight")
                && operation
                    .candidate_helpers
                    .iter()
                    .any(|helper| helper.contains("preflight_character_create"))
                && operation.stop_line.contains("Create now lands on Rust")
                && operation
                    .stop_line
                    .contains("not memory-write side-effect ownership")
        }));
        assert!(contracts.operations.iter().any(|operation| {
            operation.operation == "PATCH /api/v1/characters/{character_id} update"
                && operation
                    .rust_public_router
                    .as_deref()
                    .is_some_and(|route| route.contains("PATCH /api/v1/characters/{character_id}"))
                && operation
                    .request_shape
                    .iter()
                    .any(|shape| shape.contains("exclude_unset=True"))
                && operation
                    .candidate_helpers
                    .iter()
                    .any(|helper| helper.contains("build_character_update_memory_recall_payload"))
                && operation
                    .rust_internal_helpers
                    .iter()
                    .any(|helper| helper == "/_internal/characters/update-boundary/preflight")
                && operation
                    .candidate_helpers
                    .iter()
                    .any(|helper| helper.contains("preflight_character_update"))
                && operation.stop_line.contains("Update now lands on Rust")
                && operation.stop_line.contains("not conversations/chat/SSE")
        }));
        assert!(
            contracts
                .non_claims
                .iter()
                .any(|claim| claim == "not conversations/chat/SSE ownership")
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
    fn character_write_contracts_anchor_memory_recall_helper_truth() {
        assert_eq!(
            default_character_memory_recall_config_payload().chat_recall_k,
            10
        );
        assert_eq!(
            build_character_update_memory_recall_payload(MemoryRecallFieldState::Omitted)
                .expect("omitted update should be valid"),
            None
        );
    }

    #[test]
    fn character_write_create_defaults_payload_patches_missing_and_null_rules() {
        let payload = build_character_create_write_defaults_payload(&Map::new());
        assert_eq!(
            payload["diary_auto_rule"],
            serde_json::json!({"time": "23:00"})
        );
        assert_eq!(payload["moment_auto_rule"]["fixed_time"]["time"], "20:00");

        let mut raw = Map::new();
        raw.insert("diary_auto_rule".to_string(), Value::Null);
        raw.insert(
            "moment_auto_rule".to_string(),
            serde_json::json!({
                "mode": "probability",
                "daily_max_posts": 2,
                "fixed_time": {"time": "20:00"},
                "probability": {"interval_minutes": 120, "probability": 0.5},
                "random_window": {
                    "start_time": "09:00",
                    "end_time": "22:00",
                    "posts_per_day": 1
                }
            }),
        );

        let payload = build_character_create_write_defaults_payload(&raw);
        assert_eq!(
            payload["diary_auto_rule"],
            serde_json::json!({"time": "23:00"})
        );
        assert_eq!(payload["moment_auto_rule"]["mode"], "probability");
        assert_eq!(
            payload["moment_auto_rule"]["probability"]["interval_minutes"],
            120
        );
    }

    #[test]
    fn character_write_update_defaults_payload_preserves_sparse_semantics() {
        assert_eq!(
            build_character_update_write_defaults_payload(&Map::new()),
            serde_json::json!({})
        );

        let mut raw = Map::new();
        raw.insert("diary_auto_rule".to_string(), Value::Null);
        raw.insert(
            "moment_auto_rule".to_string(),
            serde_json::json!({
                "mode": "fixed_time",
                "daily_max_posts": 1,
                "fixed_time": {"time": "21:00"},
                "probability": {"interval_minutes": 60, "probability": 0.3},
                "random_window": {
                    "start_time": "09:00",
                    "end_time": "22:00",
                    "posts_per_day": 1
                }
            }),
        );

        let payload = build_character_update_write_defaults_payload(&raw);
        assert_eq!(
            payload["diary_auto_rule"],
            serde_json::json!({"time": "23:00"})
        );
        assert_eq!(payload["moment_auto_rule"]["fixed_time"]["time"], "21:00");
    }

    #[test]
    fn character_write_fixture_round_trips_as_json_object() {
        let raw = fs::read_to_string(fixture_path("character_write_contracts.json"))
            .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");
        assert!(
            json.is_object(),
            "character write contracts should stay object-shaped"
        );
    }
}
