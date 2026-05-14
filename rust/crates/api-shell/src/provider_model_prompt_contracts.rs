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
                phase_f_batch: "F-B provider credential CRUD/official-validation exception with provider/model/prompt/settings residual prep".to_string(),
                python_routers: vec!["backend/app/routers/providers.py".to_string()],
                rust_internal_helpers: vec![
                    "/_internal/provider-validation/plan".to_string(),
                    "/_internal/provider-validation/result".to_string(),
                    "/_internal/provider-model-policy/lookup".to_string(),
                    "/_internal/providers/credentials/read-contracts".to_string(),
                    "/_internal/providers/credentials/error/not-found/materialize".to_string(),
                ],
                rust_public_router: Some("GET/POST/OPTIONS /api/v1/providers/credentials, GET/DELETE/OPTIONS /api/v1/providers/credentials/{credential_id}, and POST/OPTIONS /api/v1/providers/credentials/{credential_id}/validate are gateway-routed to Rust through rust/crates/api-shell/src/public_api/providers.rs and rust/crates/api-shell/src/public_api/mod.rs".to_string()),
                gateway_surface: "GET/POST/OPTIONS /api/v1/providers/credentials, GET/DELETE/OPTIONS /api/v1/providers/credentials/{credential_id}, and POST/OPTIONS /api/v1/providers/credentials/{credential_id}/validate -> RUST_API_UPSTREAM exact/regex exceptions with non-matching methods falling back to DEFAULT_API_UPSTREAM; provider credential validation uses stored credentials with base_url=None; public model-preset validation has its own Rust gateway exception with public HTTPS-only custom base_url guards, while prompt templates/render-preview, prompt-schemes, model-preset CRUD writes, and broad location /api/ remain DEFAULT_API_UPSTREAM; settings assignment PATCH has its own Rust gateway exception".to_string(),
                traffic_owner: "hybrid (provider credential list/detail/create/delete/official-validation -> Rust; public model-preset validation and settings assignment PATCH are tracked on the model/settings surface; prompt/model residual writes stay Python)".to_string(),
                db_write_owner: "hybrid (Rust public provider credential create/delete/is_valid status writes; Python rollback router remains mounted)".to_string(),
                rollback_target: "Python via removing the provider credential exact/regex nginx exceptions or routing them to DEFAULT_API_UPSTREAM".to_string(),
                safety_guards: vec![
                    "provider credential validation gateway exception uses stored credentials with base_url=None".to_string(),
                    "custom base_url validation is scoped to public model-preset validation and keeps HTTPS-only guards".to_string(),
                    "custom base_url validation blocks localhost/private-network targets"
                        .to_string(),
                    "custom base_url validation rejects embedded credentials".to_string(),
                    "validation success remains limited to explicit trusted HTTP success codes"
                        .to_string(),
                    "provider credential non-matching methods fall back to Python through DEFAULT_API_UPSTREAM".to_string(),
                ],
                cutover_ready: false,
                stop_line: "Provider credential list/detail/create/delete/official-validation now lands on Rust as a rollback-scoped gateway exception; this does not migrate model-preset CRUD writes, prompt/model residual writes and settings writes outside the model-preset validation and PATCH exceptions, prompt template CRUD ownership, prompt-scheme write ownership, production preview/token truth, broad /api cutover, storage/artifact ownership, or Python retirement.".to_string(),
            },
            ProviderModelPromptSurfaceContract {
                route_family: "/api/v1/prompts + /api/v1/prompt-schemes".to_string(),
                phase_f_batch: "F-B provider/model/prompt/settings prep".to_string(),
                python_routers: vec![
                    "backend/app/routers/prompts.py".to_string(),
                    "backend/app/routers/prompt_schemes.py".to_string(),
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
                rust_public_router: Some("GET/OPTIONS /api/v1/prompts/variables is gateway-routed to Rust; GET/OPTIONS /api/v1/prompts/templates, /api/v1/prompts/templates/{template_id}, /api/v1/prompts/templates/{template_id}/blocks, /api/v1/prompts/templates/{template_id}/bound-characters, /api/v1/prompt-schemes, /api/v1/prompt-schemes/{scheme_id}, and /api/v1/prompt-schemes/{scheme_id}/bound-characters are gateway-routed to Rust; POST /api/v1/prompts/render-preview plus prompt template/block/scheme write routes remain direct Rust sidecars in rust/crates/api-shell/src/public_api/mod.rs without nginx exceptions".to_string()),
                gateway_surface: "GET/OPTIONS /api/v1/prompts/variables plus GET/OPTIONS /api/v1/prompts/templates, /api/v1/prompts/templates/{template_id}, /api/v1/prompts/templates/{template_id}/blocks, /api/v1/prompts/templates/{template_id}/bound-characters, /api/v1/prompt-schemes, /api/v1/prompt-schemes/{scheme_id}, and /api/v1/prompt-schemes/{scheme_id}/bound-characters -> RUST_API_UPSTREAM exact/regex exceptions with non-GET/OPTIONS fallback to DEFAULT_API_UPSTREAM; render-preview, prompt template/block/scheme writes, model-preset CRUD writes, and broad location /api/ remain DEFAULT_API_UPSTREAM; public model-preset validation and settings assignment PATCH have their own Rust gateway exceptions".to_string(),
                traffic_owner: "hybrid (prompt variable/template/scheme GET/OPTIONS reads -> Rust with default scaffolding auto-create/self-heal side effects; render-preview and prompt template/block/scheme writes stay Python)".to_string(),
                db_write_owner: "hybrid (Rust for default prompt template/scheme scaffolding auto-create/self-heal on GET read paths; Python for residual prompt writes/preview)".to_string(),
                rollback_target: "Python via removing the prompt variables/templates/schemes GET/OPTIONS nginx exceptions or routing them to DEFAULT_API_UPSTREAM".to_string(),
                safety_guards: vec![
                    "prompt variables catalog and prompt template/scheme GET/OPTIONS reads are Rust gateway exceptions with default scaffolding auto-create/self-heal side effects".to_string(),
                    "prompt render/preview token metrics remain Python service truth".to_string(),
                    "default prompt template/scheme scaffolding now auto-creates on Rust template/scheme list reads and self-heals default template blocks on Rust template detail reads".to_string(),
                    "prompt template/block/scheme/bound-character GET/OPTIONS route registration is gateway-routed to Rust, including default scaffolding auto-create/self-heal on the Rust read path; render-preview POST sidecar and prompt template/block/scheme write sidecar registration exist but token metrics and residual writes remain Python production truth".to_string(),
                ],
                cutover_ready: false,
                stop_line: "Prompt variables, prompt template list/detail/blocks/bound-characters, and prompt-scheme list/detail/bound-characters GET/OPTIONS are each a narrow gateway-routed Rust exception for reads; Rust list reads now auto-create missing default templates/schemes and Rust template detail reads self-heal default template blocks; render-preview POST and prompt template/block/scheme write sidecars remain preview/write-parity prep only for the residual prompt/prompt-scheme family; this does not migrate prompt template CRUD write ownership, prompt-scheme write ownership, production preview ownership, production token-estimate truth, model/provider/settings public writes, broad /api cutover, or Python retirement.".to_string(),
            },
            ProviderModelPromptSurfaceContract {
                route_family: "/api/v1/model-presets + /api/v1/settings/models".to_string(),
                phase_f_batch: "F-B provider/model/prompt/settings prep".to_string(),
                python_routers: vec![
                    "backend/app/routers/model_presets.py".to_string(),
                    "backend/app/routers/model_config.py".to_string(),
                ],
                rust_internal_helpers: vec![
                    "/_internal/model-presets/request-filter".to_string(),
                    "/_internal/model-presets/read-contracts".to_string(),
                    "/_internal/model-presets/canonical-type".to_string(),
                    "/_internal/model-presets/error/not-found/materialize".to_string(),
                    "/_internal/settings-models/validate-preset".to_string(),
                ],
                rust_public_router: Some("GET/OPTIONS /api/v1/model-presets, GET/OPTIONS /api/v1/model-presets/{preset_id}, POST/OPTIONS /api/v1/model-presets/{preset_id}/validate, GET/OPTIONS /api/v1/settings/models, and GET/PATCH/OPTIONS /api/v1/settings/models/{task_type} including PATCH /api/v1/settings/models/{task_type} are gateway-routed to Rust through rust/crates/api-shell/src/public_api/prompts.rs and rust/crates/api-shell/src/public_api/mod.rs".to_string()),
                gateway_surface: "GET/OPTIONS /api/v1/model-presets, GET/OPTIONS /api/v1/model-presets/{preset_id}, POST/OPTIONS /api/v1/model-presets/{preset_id}/validate, GET/OPTIONS /api/v1/settings/models, and GET/PATCH/OPTIONS /api/v1/settings/models/{task_type} -> RUST_API_UPSTREAM exact/regex exceptions with non-matching methods falling back to DEFAULT_API_UPSTREAM; model-preset CRUD writes, prompt templates/render-preview, prompt-schemes, and broad location /api/ remain DEFAULT_API_UPSTREAM".to_string(),
                traffic_owner: "hybrid (model-preset/settings-model GET/OPTIONS reads, model-preset validation POST, and settings assignment PATCH -> Rust; model-preset CRUD writes and prompt residual traffic stay Python)".to_string(),
                db_write_owner: "hybrid (Rust public model-preset validation without DB writeback plus settings assignment PATCH profile writes; Python for model-preset CRUD writes and rollback router remains mounted)".to_string(),
                rollback_target: "Python via removing the exact/regex /api/v1/model-presets and /api/v1/settings/models nginx exceptions or routing them to DEFAULT_API_UPSTREAM".to_string(),
                safety_guards: vec![
                    "model preset type canonicalization stays fixture-backed".to_string(),
                    "model preset/settings model GET/OPTIONS plus model-preset validation POST and settings assignment PATCH gateway exceptions use non-matching-method fallback to Python".to_string(),
                    "settings model task/preset compatibility and assignment validation are Rust gateway-owned for PATCH and fixture-backed".to_string(),
                    "model preset validation gateway exception enforces public HTTPS-only custom base_url guards without DB writeback".to_string(),
                ],
                cutover_ready: false,
                stop_line: "Model preset/settings Rust helpers plus gateway-routed model preset/settings-model GET/OPTIONS reads, model-preset validation POST, and settings assignment PATCH now land on Rust; this does not migrate public preset CRUD writes, settings assignment full settings ownership, prompt template CRUD, prompt-scheme production ownership, broad /api cutover, or Python retirement.".to_string(),
            },
        ],
        non_claims: vec![
            "not provider/model/prompt/settings full cutover beyond provider credential CRUD/official-validation, public model-preset validation POST, settings assignment PATCH, and GET/OPTIONS read exceptions".to_string(),
            "not public /api/v1/prompts route-family cutover beyond variables/template GET/OPTIONS reads plus default scaffolding side effects".to_string(),
            "not public /api/v1/prompt-schemes write cutover beyond GET/OPTIONS reads plus default scheme scaffolding side effects".to_string(),
            "not public /api/v1/model-presets or /api/v1/settings/models full cutover beyond model/settings GET/OPTIONS reads, model-preset validation POST, and settings assignment PATCH exception".to_string(),
            "not admin/settings route ownership transfer".to_string(),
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
    fn provider_model_prompt_contracts_keep_f_b_sidecars_below_public_cutover() {
        let contracts = provider_model_prompt_contracts();

        assert_eq!(contracts.surfaces.len(), 3);
        assert!(contracts.surfaces.iter().all(|surface| {
            (surface.phase_f_batch == "F-B provider credential CRUD/official-validation exception with provider/model/prompt/settings residual prep"
                || surface.phase_f_batch == "F-B provider/model/prompt/settings prep")
                && surface
                    .rust_public_router
                    .as_deref()
                    .is_some_and(|route| {
                        route.contains("GET /api/v1")
                            || route.contains("GET/OPTIONS /api/v1")
                            || route.contains("GET/POST/OPTIONS /api/v1/providers/credentials")
                    })
                && (surface.gateway_surface
                    == "GET/POST/OPTIONS /api/v1/providers/credentials, GET/DELETE/OPTIONS /api/v1/providers/credentials/{credential_id}, and POST/OPTIONS /api/v1/providers/credentials/{credential_id}/validate -> RUST_API_UPSTREAM exact/regex exceptions with non-matching methods falling back to DEFAULT_API_UPSTREAM; provider credential validation uses stored credentials with base_url=None; public model-preset validation has its own Rust gateway exception with public HTTPS-only custom base_url guards, while prompt templates/render-preview, prompt-schemes, model-preset CRUD writes, and broad location /api/ remain DEFAULT_API_UPSTREAM; settings assignment PATCH has its own Rust gateway exception"
                    || surface.gateway_surface
                        == "GET/OPTIONS /api/v1/prompts/variables plus GET/OPTIONS /api/v1/prompts/templates, /api/v1/prompts/templates/{template_id}, /api/v1/prompts/templates/{template_id}/blocks, /api/v1/prompts/templates/{template_id}/bound-characters, /api/v1/prompt-schemes, /api/v1/prompt-schemes/{scheme_id}, and /api/v1/prompt-schemes/{scheme_id}/bound-characters -> RUST_API_UPSTREAM exact/regex exceptions with non-GET/OPTIONS fallback to DEFAULT_API_UPSTREAM; render-preview, prompt template/block/scheme writes, model-preset CRUD writes, and broad location /api/ remain DEFAULT_API_UPSTREAM; public model-preset validation and settings assignment PATCH have their own Rust gateway exceptions"
                    || surface.gateway_surface.starts_with("GET/OPTIONS /api/v1/model-presets"))
                && (surface.traffic_owner
                    == "hybrid (provider credential list/detail/create/delete/official-validation -> Rust; public model-preset validation and settings assignment PATCH are tracked on the model/settings surface; prompt/model residual writes stay Python)"
                    || surface.traffic_owner
                        == "hybrid (prompt variable/template/scheme GET/OPTIONS reads -> Rust with default scaffolding auto-create/self-heal side effects; render-preview and prompt template/block/scheme writes stay Python)"
                    || surface.traffic_owner
                        == "hybrid (model-preset/settings-model GET/OPTIONS reads, model-preset validation POST, and settings assignment PATCH -> Rust; model-preset CRUD writes and prompt residual traffic stay Python)")
                && (surface.db_write_owner == "Python" || surface.db_write_owner.starts_with("hybrid (Rust public provider credential") || surface.db_write_owner.starts_with("hybrid (Rust for default prompt template/scheme scaffolding") || surface.db_write_owner.starts_with("hybrid (Rust public model-preset validation"))
                && (surface.rollback_target.starts_with("Python via removing the provider credential exact/regex")
                    || surface.rollback_target.starts_with("Python via removing the exact/regex /api/v1/model-presets")
                    || surface.rollback_target == "Python via removing the prompt variables/templates/schemes GET/OPTIONS nginx exceptions or routing them to DEFAULT_API_UPSTREAM")
                && !surface.cutover_ready
        }));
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
