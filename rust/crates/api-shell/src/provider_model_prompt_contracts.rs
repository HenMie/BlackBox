use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ProviderModelPromptSurfaceContract {
    pub route_family: String,
    pub phase_f_batch: String,
    pub python_routers: Vec<String>,
    pub rust_internal_helpers: Vec<String>,
    pub rust_public_router: Option<String>,
    pub gateway_surface: String,
    pub traffic_owner: String,
    pub db_write_owner: String,
    pub rollback_target: String,
    pub safety_guards: Vec<String>,
    pub cutover_ready: bool,
    pub stop_line: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ProviderModelPromptContracts {
    pub surfaces: Vec<ProviderModelPromptSurfaceContract>,
    pub non_claims: Vec<String>,
}

pub fn provider_model_prompt_contracts() -> ProviderModelPromptContracts {
    ProviderModelPromptContracts {
        surfaces: vec![
            ProviderModelPromptSurfaceContract {
                route_family: "/api/v1/providers/credentials".to_string(),
                phase_f_batch: "F-B provider credential route-family Rust-owned; Python rollback target retired".to_string(),
                python_routers: vec![
                    "backend/app/routers/providers.py (compatibility/reference only; not mounted)".to_string(),
                ],
                rust_internal_helpers: vec![
                    "/_internal/provider-validation/plan".to_string(),
                    "/_internal/provider-validation/result".to_string(),
                    "/_internal/provider-model-policy/lookup".to_string(),
                    "/_internal/providers/credentials/read-contracts".to_string(),
                    "/_internal/providers/credentials/error/not-found/materialize".to_string(),
                ],
                rust_public_router: Some("GET/POST/OPTIONS /api/v1/providers/credentials, GET/DELETE/OPTIONS /api/v1/providers/credentials/{credential_id}, and POST/OPTIONS /api/v1/providers/credentials/{credential_id}/validate are gateway-routed to Rust through rust/crates/api-shell/src/public_api/providers.rs and rust/crates/api-shell/src/public_api/mod.rs".to_string()),
                gateway_surface: "GET/POST/OPTIONS /api/v1/providers/credentials, GET/DELETE/OPTIONS /api/v1/providers/credentials/{credential_id}, and POST/OPTIONS /api/v1/providers/credentials/{credential_id}/validate -> RUST_API_UPSTREAM exact/regex exceptions; non-matching methods fall back to DEFAULT_API_UPSTREAM where Python app has no mounted provider/model/prompt/settings rollback target; provider credential validation uses stored credentials with base_url=None; public model-preset CRUD/validation has its own Rust gateway exception with public HTTPS-only custom base_url guards; broad location /api/ remains DEFAULT_API_UPSTREAM; admin model-preset CRUD/validate/decrypt is tracked on the admin surface".to_string(),
                traffic_owner: "Rust-owned route-family (RUST_API_UPSTREAM exact/regex exceptions; no mounted Python provider/model/prompt/settings rollback target)".to_string(),
                db_write_owner: "Rust public provider credential create/delete/is_valid status writes; Python providers router not mounted".to_string(),
                rollback_target: "No Python provider/model/prompt/settings rollback target; restore reviewed Python route targets or approved service before rollback".to_string(),
                safety_guards: vec![
                    "provider credential validation gateway exception uses stored credentials with base_url=None".to_string(),
                    "custom base_url validation is scoped to public model-preset validation and keeps HTTPS-only guards".to_string(),
                    "custom base_url validation blocks localhost/private-network targets".to_string(),
                    "custom base_url validation rejects embedded credentials".to_string(),
                    "validation success remains limited to explicit trusted HTTP success codes".to_string(),
                    "Python provider rollback target is not mounted; restore reviewed Python route target or approved service before rollback".to_string(),
                ],
                cutover_ready: false,
                stop_line: "Provider credential route-family Python rollback dependency is retired; not broad /api cutover, not admin model-preset/admin task-default widening, not conversations/chat ownership, not memory runtime ownership, not media/storage ownership, not scheduler/runtime handoff, not approval/review closure, not Phase 5 decommission, and not Python retirement.".to_string(),
            },
            ProviderModelPromptSurfaceContract {
                route_family: "/api/v1/prompts + /api/v1/prompt-schemes".to_string(),
                phase_f_batch: "F-B prompt and prompt-scheme route-family Rust-owned; Python rollback targets retired".to_string(),
                python_routers: vec![
                    "backend/app/routers/prompts.py (compatibility/reference only; not mounted)".to_string(),
                    "backend/app/routers/prompt_schemes.py (compatibility/reference only; not mounted)".to_string(),
                ],
                rust_internal_helpers: vec![
                    "/_internal/prompts/variable-catalog".to_string(),
                    "/_internal/prompts/read-contracts".to_string(),
                    "/_internal/prompts/template-blocks/read-prep".to_string(),
                    "/_internal/prompts/bound-characters/read-prep".to_string(),
                    "/_internal/prompts/default-scaffolding".to_string(),
                    "/_internal/prompts/error/block-not-found/materialize".to_string(),
                    "/_internal/prompts/error/template-not-found/materialize".to_string(),
                    "/_internal/prompts/error/scheme-not-found/materialize".to_string(),
                ],
                rust_public_router: Some("GET/OPTIONS /api/v1/prompts/variables; POST/OPTIONS /api/v1/prompts/render-preview; GET/POST/OPTIONS /api/v1/prompts/templates; GET/PATCH/DELETE/OPTIONS /api/v1/prompts/templates/{template_id}; POST/OPTIONS /api/v1/prompts/templates/{template_id}/duplicate; GET/POST/OPTIONS /api/v1/prompts/templates/{template_id}/blocks; PATCH/DELETE/OPTIONS /api/v1/prompts/blocks/{block_id}; POST/OPTIONS /api/v1/prompts/templates/{template_id}/blocks/reorder; GET/OPTIONS /api/v1/prompts/templates/{template_id}/bound-characters; GET/POST/OPTIONS /api/v1/prompt-schemes; GET/PATCH/DELETE/OPTIONS /api/v1/prompt-schemes/{scheme_id}; and GET/OPTIONS /api/v1/prompt-schemes/{scheme_id}/bound-characters are gateway-routed to Rust through rust/crates/api-shell/src/public_api/prompts.rs and rust/crates/api-shell/src/public_api/mod.rs".to_string()),
                gateway_surface: "GET/OPTIONS /api/v1/prompts/variables, POST/OPTIONS /api/v1/prompts/render-preview, GET/POST/OPTIONS /api/v1/prompts/templates, GET/PATCH/DELETE/OPTIONS /api/v1/prompts/templates/{template_id}, POST/OPTIONS /api/v1/prompts/templates/{template_id}/duplicate, GET/POST/OPTIONS /api/v1/prompts/templates/{template_id}/blocks, PATCH/DELETE/OPTIONS /api/v1/prompts/blocks/{block_id}, POST/OPTIONS /api/v1/prompts/templates/{template_id}/blocks/reorder, GET/OPTIONS /api/v1/prompts/templates/{template_id}/bound-characters, GET/POST/OPTIONS /api/v1/prompt-schemes, GET/PATCH/DELETE/OPTIONS /api/v1/prompt-schemes/{scheme_id}, and GET/OPTIONS /api/v1/prompt-schemes/{scheme_id}/bound-characters -> RUST_API_UPSTREAM exact/regex exceptions; non-matching methods fall back to DEFAULT_API_UPSTREAM where Python app has no mounted provider/model/prompt/settings rollback target; broad location /api/ remains DEFAULT_API_UPSTREAM; public model-preset CRUD/validation and settings assignment PATCH have their own Rust gateway exceptions".to_string(),
                traffic_owner: "Rust-owned route-family (RUST_API_UPSTREAM exact/regex exceptions; no mounted Python provider/model/prompt/settings rollback target)".to_string(),
                db_write_owner: "Rust public prompt template/block/scheme handlers plus default scaffolding and read-only render-preview/token-estimate responses; Python prompts and prompt_schemes routers not mounted".to_string(),
                rollback_target: "No Python provider/model/prompt/settings rollback target; restore reviewed Python route targets or approved service before rollback".to_string(),
                safety_guards: vec![
                    "prompt variables catalog and prompt template/scheme GET/OPTIONS reads are Rust gateway exceptions with default scaffolding auto-create/self-heal side effects".to_string(),
                    "prompt render-preview POST/OPTIONS token-estimate responses now land on Rust".to_string(),
                    "default prompt template/scheme scaffolding now auto-creates on Rust template/scheme list reads and self-heals default template blocks on Rust template detail reads".to_string(),
                    "prompt template/block CRUD/reorder, prompt-scheme CRUD, and prompt template/scheme bound-character route registration are gateway-routed to Rust; Python prompt rollback targets are not mounted".to_string(),
                ],
                cutover_ready: false,
                stop_line: "Prompt and prompt-scheme route-family Python rollback dependencies are retired; not broad /api cutover, not admin model-preset/admin task-default widening, not conversations/chat ownership, not memory runtime ownership, not media/storage ownership, not scheduler/runtime handoff, not approval/review closure, not Phase 5 decommission, and not Python retirement.".to_string(),
            },
            ProviderModelPromptSurfaceContract {
                route_family: "/api/v1/model-presets + /api/v1/settings/models".to_string(),
                phase_f_batch: "F-B model-preset/settings-model route-family Rust-owned; Python rollback targets retired".to_string(),
                python_routers: vec![
                    "backend/app/routers/model_presets.py (compatibility/reference only; not mounted)".to_string(),
                    "backend/app/routers/model_config.py (compatibility/reference only; not mounted)".to_string(),
                ],
                rust_internal_helpers: vec![
                    "/_internal/model-presets/request-filter".to_string(),
                    "/_internal/model-presets/read-contracts".to_string(),
                    "/_internal/model-presets/canonical-type".to_string(),
                    "/_internal/model-presets/error/not-found/materialize".to_string(),
                    "/_internal/settings-models/validate-preset".to_string(),
                ],
                rust_public_router: Some("GET/POST/OPTIONS /api/v1/model-presets, GET/PATCH/DELETE/OPTIONS /api/v1/model-presets/{preset_id}, POST/OPTIONS /api/v1/model-presets/{preset_id}/validate, GET/OPTIONS /api/v1/settings/models, and GET/PATCH/OPTIONS /api/v1/settings/models/{task_type} including PATCH /api/v1/settings/models/{task_type} are gateway-routed to Rust through rust/crates/api-shell/src/public_api/prompts.rs and rust/crates/api-shell/src/public_api/mod.rs".to_string()),
                gateway_surface: "GET/POST/OPTIONS /api/v1/model-presets, GET/PATCH/DELETE/OPTIONS /api/v1/model-presets/{preset_id}, POST/OPTIONS /api/v1/model-presets/{preset_id}/validate, GET/OPTIONS /api/v1/settings/models, and GET/PATCH/OPTIONS /api/v1/settings/models/{task_type} -> RUST_API_UPSTREAM exact/regex exceptions; non-matching methods fall back to DEFAULT_API_UPSTREAM where Python app has no mounted provider/model/prompt/settings rollback target; public model-preset CRUD writes now land on Rust; broad location /api/ remains DEFAULT_API_UPSTREAM; prompt template/block writes and prompt-scheme writes have their own Rust gateway exceptions; admin model-preset CRUD/validate/decrypt and admin task-default ownership are tracked on the admin surface".to_string(),
                traffic_owner: "Rust-owned route-family (RUST_API_UPSTREAM exact/regex exceptions; no mounted Python provider/model/prompt/settings rollback target)".to_string(),
                db_write_owner: "Rust public model-preset create/update/delete, model-preset validation, and settings assignment handlers; Python model_presets and model_config routers not mounted; admin model-preset/task-default ownership remains separate".to_string(),
                rollback_target: "No Python provider/model/prompt/settings rollback target; restore reviewed Python route targets or approved service before rollback".to_string(),
                safety_guards: vec![
                    "model preset type canonicalization stays fixture-backed".to_string(),
                    "model preset/settings model GET/POST/PATCH/DELETE/OPTIONS plus model-preset validation POST and settings assignment PATCH gateway exceptions are Rust-owned for the covered route family".to_string(),
                    "settings model task/preset compatibility and assignment validation are Rust gateway-owned for PATCH and fixture-backed".to_string(),
                    "model preset validation gateway exception enforces public HTTPS-only custom base_url guards without DB writeback".to_string(),
                    "admin model-preset/admin task-default widening is explicitly out of scope for this route-family retirement".to_string(),
                ],
                cutover_ready: false,
                stop_line: "Model-preset/settings-model route-family Python rollback dependencies are retired; not broad /api cutover, not admin model-preset/admin task-default widening, not conversations/chat ownership, not memory runtime ownership, not media/storage ownership, not scheduler/runtime handoff, not approval/review closure, not Phase 5 decommission, and not Python retirement.".to_string(),
            },
        ],
        non_claims: vec![
            "not broad public /api cutover".to_string(),
            "not full Python retirement".to_string(),
            "not Phase 5 decommission".to_string(),
            "not admin model-preset/admin task-default widening".to_string(),
            "not conversations/chat ownership".to_string(),
            "not memory runtime ownership".to_string(),
            "not media/storage ownership".to_string(),
            "not scheduler/runtime handoff".to_string(),
            "not approval/review closure".to_string(),
        ],
    }
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::{ProviderModelPromptContracts, provider_model_prompt_contracts};

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn provider_model_prompt_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("provider_model_prompt_contracts.json"))
            .expect("fixture should exist");
        let contracts: ProviderModelPromptContracts =
            serde_json::from_str(&raw).expect("fixture should be valid json");

        assert_eq!(provider_model_prompt_contracts(), contracts);
    }

    #[test]
    fn provider_model_prompt_contracts_record_retired_python_rollback_targets() {
        let contracts = provider_model_prompt_contracts();

        assert_eq!(contracts.surfaces.len(), 3);
        assert!(contracts.surfaces.iter().all(|surface| {
            surface.phase_f_batch.contains("Rust-owned")
                && surface.phase_f_batch.contains("Python rollback")
                && surface.rust_public_router.is_some()
                && surface.gateway_surface.contains("RUST_API_UPSTREAM")
                && surface.gateway_surface.contains("DEFAULT_API_UPSTREAM")
                && surface.gateway_surface.contains("no mounted provider/model/prompt/settings rollback target")
                && surface.traffic_owner
                    == "Rust-owned route-family (RUST_API_UPSTREAM exact/regex exceptions; no mounted Python provider/model/prompt/settings rollback target)"
                && surface.rollback_target
                    == "No Python provider/model/prompt/settings rollback target; restore reviewed Python route targets or approved service before rollback"
                && surface.python_routers.iter().all(|router| {
                    router.contains("compatibility/reference only; not mounted")
                })
                && !surface.cutover_ready
        }));
        let model_settings = contracts
            .surfaces
            .iter()
            .find(|surface| {
                surface.route_family == "/api/v1/model-presets + /api/v1/settings/models"
            })
            .expect("model/settings surface exists");
        assert!(
            model_settings
                .db_write_owner
                .contains("admin model-preset/task-default ownership remains separate")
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
                .any(|claim| claim == "not full Python retirement")
        );
    }

    #[test]
    fn provider_model_prompt_fixture_round_trips_as_json_object() {
        let raw = fs::read_to_string(fixture_path("provider_model_prompt_contracts.json"))
            .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");
        assert!(
            json.is_object(),
            "provider/model/prompt contracts should stay object-shaped"
        );
    }
}
