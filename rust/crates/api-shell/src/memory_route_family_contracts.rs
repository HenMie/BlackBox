use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryRouteFamilySurfaceContract {
    pub route_family: String,
    pub phase_f_batch: String,
    pub python_routers: Vec<String>,
    pub rust_contract_sources: Vec<String>,
    pub rust_internal_helpers: Vec<String>,
    pub rust_public_router: Option<String>,
    pub gateway_surface: String,
    pub traffic_owner: String,
    pub db_write_owner: String,
    pub job_emitter_owner: String,
    pub scheduler_owner: String,
    pub rollback_target: String,
    pub parity_status: String,
    pub cutover_ready: bool,
    pub stop_line: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryRouteFamilyContracts {
    pub surfaces: Vec<MemoryRouteFamilySurfaceContract>,
    pub non_claims: Vec<String>,
}

pub fn memory_route_family_contracts() -> MemoryRouteFamilyContracts {
    MemoryRouteFamilyContracts {
        surfaces: vec![MemoryRouteFamilySurfaceContract {
            route_family: "/api/v1/memory".to_string(),
            phase_f_batch: "memory public route-family Rust-owned; Python memory FastAPI mount retired".to_string(),
            python_routers: vec!["backend/app/routers/memory.py (compatibility/service code only; not mounted)".to_string()],
            rust_contract_sources: vec![
                "backend/tests/fixtures/rust_parity/memory_retrieve_contracts.json".to_string(),
                "rust/crates/runtime-kernel/tests/memory_retrieve_contracts.rs".to_string(),
                "rust/crates/memory-rag/src/lib.rs".to_string(),
                "rust/crates/api-shell/src/async_job_memory_rebuild_contract_catalog.rs"
                    .to_string(),
                "rust/crates/api-shell/src/memory_table_fill_http_errors.rs".to_string(),
                "rust/crates/api-shell/src/memory_table_fill_scheme_preflight.rs".to_string(),
                "rust/crates/api-shell/src/memory_table_fill_auto_config_preflight.rs"
                    .to_string(),
                "rust/crates/api-shell/src/memory_table_scheme_preflight.rs".to_string(),
                "rust/crates/api-shell/src/memory_vector_clear_preflight.rs".to_string(),
                "rust/crates/api-shell/src/runtime_domain_ownership.rs".to_string(),
                "rust/crates/api-shell/src/runtime_job_queue_contracts.rs".to_string(),
                "rust/crates/api-shell/src/memory_rebuild_runtime_start_gate.rs".to_string(),
                "rust/crates/api-shell/src/public_api/memory.rs".to_string(),
                "rust/crates/api-shell/src/public_api/mod.rs".to_string(),
            ],
            rust_internal_helpers: vec![
                "/_internal/memory/route-family/contracts".to_string(),
                "/_internal/memory-rebuild/control-plane/materialize".to_string(),
                "/_internal/memory-rebuild/control-plane/active".to_string(),
                "/_internal/memory-rebuild/control-plane/status".to_string(),
                "/_internal/memory-rebuild/control-plane/estimate".to_string(),
                "/_internal/memory-rebuild/control-plane/start-payload".to_string(),
                "/_internal/memory-rebuild/control-plane/start-orchestration".to_string(),
                "/_internal/memory-rebuild/control-plane/cancel-payload".to_string(),
                "/_internal/memory-rebuild/control-plane/cancel-lookup".to_string(),
                "/_internal/memory-rebuild/control-plane/cancel-orchestration".to_string(),
                "/_internal/memory/table-fill/error/scheme-not-found/materialize".to_string(),
                "/_internal/memory/table-fill/error/block-not-found/materialize".to_string(),
                "/_internal/memory/table-fill/schemes/create-boundary/preflight".to_string(),
                "/_internal/memory/table-fill/schemes/update-boundary/preflight".to_string(),
                "/_internal/memory/table-fill/schemes/blocks/create-boundary/preflight"
                    .to_string(),
                "/_internal/memory/table-fill/schemes/blocks/update-boundary/preflight"
                    .to_string(),
                "/_internal/memory/table-fill/schemes/blocks/delete-boundary/preflight"
                    .to_string(),
                "/_internal/memory/table-fill/schemes/blocks/reorder-boundary/preflight"
                    .to_string(),
                "/_internal/memory/table-fill/auto-config/upsert-boundary/preflight"
                    .to_string(),
                "/_internal/memory/vectors/clear-boundary/preflight".to_string(),
                "/_internal/memory/table-schemes/create-boundary/preflight".to_string(),
                "/_internal/memory/table-schemes/update-boundary/preflight".to_string(),
                "/_internal/memory/table-schemes/delete-boundary/preflight".to_string(),
                "/_internal/memory/table-schemes/duplicate-boundary/preflight".to_string(),
                "/_internal/candidate-write/memory-rebuild-runtime/start".to_string(),
                "/_internal/candidate-write/memory-rebuild-runtime/cancel".to_string(),
                "/_internal/candidate-write/memory-rebuild-runtime/start-gate".to_string(),
                "/_internal/candidate-write/memory-writeback".to_string(),
                "/_internal/candidate-write/memory-writeback-execute".to_string(),
            ],
            rust_public_router: Some("GET/DELETE /api/v1/memory/vectors/{character_id}, GET /api/v1/memory/vectors/{character_id}/page, GET /api/v1/memory/vectors/{character_id}/{vector_id}, GET/POST /api/v1/memory/table-schemes, PATCH/DELETE /api/v1/memory/table-schemes/{scheme_id}, POST /api/v1/memory/table-schemes/{scheme_id}/duplicate, POST /api/v1/memory/table-fill/generate, POST /api/v1/memory/table-fill/apply, GET/POST /api/v1/memory/table-fill/schemes, PATCH/DELETE /api/v1/memory/table-fill/schemes/{scheme_id}, POST /api/v1/memory/table-fill/schemes/{scheme_id}/duplicate, POST /api/v1/memory/table-fill/schemes/{scheme_id}/blocks, PATCH/DELETE /api/v1/memory/table-fill/schemes/blocks/{block_id}, POST /api/v1/memory/table-fill/schemes/{scheme_id}/blocks/reorder, GET/PUT /api/v1/memory/table-fill/auto-config/{character_id}, GET /api/v1/memory/rebuild/{character_id}/estimate, POST /api/v1/memory/rebuild/{character_id}, GET /api/v1/memory/rebuild/{character_id}/active, GET /api/v1/memory/rebuild/{character_id}/status/{job_id}, POST /api/v1/memory/rebuild/{character_id}/cancel/{job_id}, GET /api/v1/memory/writeback-status/{message_id}, GET /api/v1/memory/writeback-progress/{message_id}, GET /api/v1/memory/{character_id}/writeback-status/{message_id}, GET /api/v1/memory/health/{character_id}, GET /api/v1/memory/audit-log/{character_id}, GET /api/v1/memory/visibility/{character_id}, PATCH /api/v1/memory/visibility/{character_id}/{table_name}, GET /api/v1/memory/{table_name}/{character_id}/search, GET/POST/PATCH/DELETE /api/v1/memory/{table_name}/{id}, and POST /api/v1/memory/{table_name}/{id}/ai-update in rust/crates/api-shell/src/public_api/mod.rs".to_string()),
            gateway_surface: "GET/DELETE/OPTIONS /api/v1/memory/vectors/{character_id}, GET/OPTIONS /api/v1/memory/vectors/{character_id}/page, GET/OPTIONS /api/v1/memory/vectors/{character_id}/{vector_id}, GET/POST/OPTIONS /api/v1/memory/table-schemes, PATCH/DELETE/OPTIONS /api/v1/memory/table-schemes/{scheme_id}, POST/OPTIONS /api/v1/memory/table-schemes/{scheme_id}/duplicate, POST/OPTIONS /api/v1/memory/table-fill/generate, POST/OPTIONS /api/v1/memory/table-fill/apply, GET/POST/OPTIONS /api/v1/memory/table-fill/schemes, PATCH/DELETE/OPTIONS /api/v1/memory/table-fill/schemes/{scheme_id}, POST/OPTIONS /api/v1/memory/table-fill/schemes/{scheme_id}/duplicate, POST/OPTIONS /api/v1/memory/table-fill/schemes/{scheme_id}/blocks, PATCH/DELETE/OPTIONS /api/v1/memory/table-fill/schemes/blocks/{block_id}, POST/OPTIONS /api/v1/memory/table-fill/schemes/{scheme_id}/blocks/reorder, GET/PUT/OPTIONS /api/v1/memory/table-fill/auto-config/{character_id}, GET/OPTIONS /api/v1/memory/rebuild/{character_id}/estimate, POST/OPTIONS /api/v1/memory/rebuild/{character_id}, GET/OPTIONS /api/v1/memory/rebuild/{character_id}/active, GET/OPTIONS /api/v1/memory/rebuild/{character_id}/status/{job_id}, POST/OPTIONS /api/v1/memory/rebuild/{character_id}/cancel/{job_id}, GET/OPTIONS /api/v1/memory/writeback-status/{message_id}, GET/OPTIONS /api/v1/memory/writeback-progress/{message_id}, GET/OPTIONS /api/v1/memory/{character_id}/writeback-status/{message_id}, GET/OPTIONS /api/v1/memory/health/{character_id}, GET/OPTIONS /api/v1/memory/audit-log/{character_id}, GET/OPTIONS /api/v1/memory/visibility/{character_id}, PATCH/OPTIONS /api/v1/memory/visibility/{character_id}/{table_name}, GET/OPTIONS /api/v1/memory/{table_name}/{character_id}/search, GET/POST/PATCH/DELETE/OPTIONS /api/v1/memory/{table_name}/{id}, and POST/OPTIONS /api/v1/memory/{table_name}/{id}/ai-update -> RUST_API_UPSTREAM exact/regex exceptions; no mounted Python memory rollback target remains. Non-allowed-method fallback stays DEFAULT_API_UPSTREAM only for broad /api safety, not as memory rollback. vector-clear DELETE, table-scheme CRUD, table-fill generate/apply, table-fill scheme/block writes, auto-fill config GET/PUT, memory rebuild estimate/start/active/status/cancel control-plane routes, writeback status polling and writeback-progress SSE routes, health/audit/visibility support routes, and memory record CRUD/search/AI-update are Rust-owned among memory public routes; auto_fill_if_due, table_fill/all worker runtime execution, writeback finalize/result shaping, scheduler/worker handoff, and broad location /api/ remain Python-owned/nonclaims".to_string(),
            traffic_owner: "Rust-owned route-family (RUST_API_UPSTREAM exact/regex memory exceptions; no mounted Python memory rollback target; auto_fill_if_due, table_fill/all worker runtime execution, writeback finalize/result shaping, scheduler/worker handoff, and broad /api stay Python-owned/nonclaims)".to_string(),
            db_write_owner: "Rust public memory handlers own vector-clear DELETE, table-scheme create/update/delete/duplicate/default materialization, table-fill generate/apply prompt/context loading, parser/application response shaping, token ledger best effort, audit rows, best-effort structured-memory embedding side effects, table-fill scheme create/update/delete/duplicate plus block create/update/delete/reorder for custom schemes, auto-fill config GET/PUT row read/upsert, memory rebuild estimate/active/status lookup and vectors-mode AsyncJob enqueue/cancel through candidate write, health/audit/visibility support reads/upsert plus health rebuild_clear audit emission, memory record list/search/create/update/AI-update/delete with stale structured embeddings cleared to NULL and user/AI audit rows, writeback status polling Redis snapshot reads, and writeback-progress SSE Redis snapshot/PubSub streaming. Python memory code remains compatibility/service code for direct helpers such as clear_character_vectors, auto_fill_if_due orchestration, table_fill/all worker runtime execution/orchestration, and writeback finalize/result shaping; it is not a mounted public memory rollback target.".to_string(),
            job_emitter_owner: "hybrid runtime residual (Rust for public memory rebuild estimate/active/status/cancel control-plane and vectors-mode rebuild enqueue/cancel through candidate write; Python remains table_fill/all worker runtime/orchestration and auto_fill_if_due; public table-fill generate/apply is synchronous Rust route work, not table_fill/all job ownership)".to_string(),
            scheduler_owner: "Python".to_string(),
            rollback_target: "No mounted Python memory rollback target; rollback requires a reviewed Python memory route remount or approved memory service plus route target restoration, not broad /api fallback".to_string(),
            parity_status: "memory retrieve contracts, table-fill error materializers and compatibility preflights, vector-clear preflight plus Rust public vector-clear DELETE handler, vectors-only runtime/internal control-plane helpers, memory GET/OPTIONS gateway exceptions, Rust vector list/page/detail, table-scheme list/create/update/delete/duplicate/default materialization, public table-fill scheme list/create/update/delete/duplicate plus block create/update/delete/reorder handlers, auto-fill config GET/PUT handlers, public memory rebuild estimate/start/active/status/cancel control-plane handlers, health/audit/visibility support handlers, memory record CRUD/search/AI-update handlers, writeback status polling and writeback-progress SSE handlers, and table-fill generate/apply public handlers exist; Python memory.py is compatibility/service code only and is not mounted; auto_fill_if_due orchestration, table_fill/all worker runtime execution, writeback finalize/result shaping, scheduler/worker handoff, and Python retirement remain nonclaims".to_string(),
            cutover_ready: false,
            stop_line: "Memory public route-family Python rollback dependency is retired: gateway exact/regex memory routes are Rust-owned with no mounted Python memory rollback target. Rust-owned public memory routes remain limited to vector list/page/detail, table-scheme list/create/update/delete/duplicate/default materialization, table-fill generate/apply prompt/context loading, parser/application response shaping, token ledger best effort, audit rows, best-effort structured-memory embedding side effects, table-fill scheme list/create/update/delete/duplicate plus block create/update/delete/reorder for custom schemes, auto-fill config GET/PUT row read/upsert, memory rebuild estimate/start/active/status/cancel control-plane routes with vectors-only Rust runtime start gate, writeback status polling Redis snapshot reads and writeback-progress SSE Redis snapshot/PubSub streaming, health/audit/visibility support reads/upsert plus health rebuild_clear audit emission, memory record CRUD/search/AI-update with Rust-side stale embedding NULL clearing for vectorized table mutations, and exact vector-clear DELETE; vector-clear ownership covers chat_memory_vectors delete, structured memory embedding clears, embedding lock reset ownership, and memory audit log write only for DELETE /api/v1/memory/vectors/{character_id}. This does not migrate auto_fill_if_due orchestration, default table-fill scheme creation/legacy block patching, table_fill/all worker runtime execution, writeback finalize/result shaping follow-up, scheduler/worker ownership, broad /api, storage/artifact ownership handoff, approval/review closure, or Python retirement. Rollback requires a reviewed memory route remount or approved memory service plus route target restoration; broad /api fallback is not rollback evidence.".to_string(),
        }],
        non_claims: vec![
            "not auto_fill_if_due orchestration transfer".to_string(),
            "not table_fill/all memory rebuild worker/start compatibility migration".to_string(),
            "not table-fill default scheme creation/legacy block patch transfer".to_string(),
            "not table_fill/all memory rebuild runtime migration".to_string(),
            "not writeback finalize/result shaping transfer".to_string(),
            "not scheduler/worker ownership transfer".to_string(),
            "not broad public /api cutover".to_string(),
            "not storage/artifact ownership handoff".to_string(),
            "not approval/review closure".to_string(),
            "not Python retirement".to_string(),
        ],
    }
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use blackbox_runtime_kernel::MEMORY_RETRIEVE_CONTRACT;
    use serde_json::Value;

    use super::{MemoryRouteFamilyContracts, memory_route_family_contracts};
    use crate::{
        memory_rebuild_contract_catalog, memory_table_fill_http_error_contracts,
        runtime_domain_ownership_contracts, runtime_job_queue_contracts,
    };

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn memory_route_family_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("memory_route_family_contracts.json"))
            .expect("fixture should exist");
        let contracts: MemoryRouteFamilyContracts =
            serde_json::from_str(&raw).expect("fixture should be valid json");

        assert_eq!(memory_route_family_contracts(), contracts);
    }

    #[test]
    fn memory_route_family_contracts_record_rust_owned_public_memory_without_python_mount() {
        let contracts = memory_route_family_contracts();

        assert_eq!(contracts.surfaces.len(), 1);
        let surface = &contracts.surfaces[0];
        assert_eq!(surface.route_family, "/api/v1/memory");
        assert!(
            surface
                .phase_f_batch
                .contains("Python memory FastAPI mount retired")
        );
        assert_eq!(
            surface.rust_public_router.as_deref(),
            Some(
                "GET/DELETE /api/v1/memory/vectors/{character_id}, GET /api/v1/memory/vectors/{character_id}/page, GET /api/v1/memory/vectors/{character_id}/{vector_id}, GET/POST /api/v1/memory/table-schemes, PATCH/DELETE /api/v1/memory/table-schemes/{scheme_id}, POST /api/v1/memory/table-schemes/{scheme_id}/duplicate, POST /api/v1/memory/table-fill/generate, POST /api/v1/memory/table-fill/apply, GET/POST /api/v1/memory/table-fill/schemes, PATCH/DELETE /api/v1/memory/table-fill/schemes/{scheme_id}, POST /api/v1/memory/table-fill/schemes/{scheme_id}/duplicate, POST /api/v1/memory/table-fill/schemes/{scheme_id}/blocks, PATCH/DELETE /api/v1/memory/table-fill/schemes/blocks/{block_id}, POST /api/v1/memory/table-fill/schemes/{scheme_id}/blocks/reorder, GET/PUT /api/v1/memory/table-fill/auto-config/{character_id}, GET /api/v1/memory/rebuild/{character_id}/estimate, POST /api/v1/memory/rebuild/{character_id}, GET /api/v1/memory/rebuild/{character_id}/active, GET /api/v1/memory/rebuild/{character_id}/status/{job_id}, POST /api/v1/memory/rebuild/{character_id}/cancel/{job_id}, GET /api/v1/memory/writeback-status/{message_id}, GET /api/v1/memory/writeback-progress/{message_id}, GET /api/v1/memory/{character_id}/writeback-status/{message_id}, GET /api/v1/memory/health/{character_id}, GET /api/v1/memory/audit-log/{character_id}, GET /api/v1/memory/visibility/{character_id}, PATCH /api/v1/memory/visibility/{character_id}/{table_name}, GET /api/v1/memory/{table_name}/{character_id}/search, GET/POST/PATCH/DELETE /api/v1/memory/{table_name}/{id}, and POST /api/v1/memory/{table_name}/{id}/ai-update in rust/crates/api-shell/src/public_api/mod.rs"
            )
        );
        assert_eq!(
            surface.gateway_surface,
            "GET/DELETE/OPTIONS /api/v1/memory/vectors/{character_id}, GET/OPTIONS /api/v1/memory/vectors/{character_id}/page, GET/OPTIONS /api/v1/memory/vectors/{character_id}/{vector_id}, GET/POST/OPTIONS /api/v1/memory/table-schemes, PATCH/DELETE/OPTIONS /api/v1/memory/table-schemes/{scheme_id}, POST/OPTIONS /api/v1/memory/table-schemes/{scheme_id}/duplicate, POST/OPTIONS /api/v1/memory/table-fill/generate, POST/OPTIONS /api/v1/memory/table-fill/apply, GET/POST/OPTIONS /api/v1/memory/table-fill/schemes, PATCH/DELETE/OPTIONS /api/v1/memory/table-fill/schemes/{scheme_id}, POST/OPTIONS /api/v1/memory/table-fill/schemes/{scheme_id}/duplicate, POST/OPTIONS /api/v1/memory/table-fill/schemes/{scheme_id}/blocks, PATCH/DELETE/OPTIONS /api/v1/memory/table-fill/schemes/blocks/{block_id}, POST/OPTIONS /api/v1/memory/table-fill/schemes/{scheme_id}/blocks/reorder, GET/PUT/OPTIONS /api/v1/memory/table-fill/auto-config/{character_id}, GET/OPTIONS /api/v1/memory/rebuild/{character_id}/estimate, POST/OPTIONS /api/v1/memory/rebuild/{character_id}, GET/OPTIONS /api/v1/memory/rebuild/{character_id}/active, GET/OPTIONS /api/v1/memory/rebuild/{character_id}/status/{job_id}, POST/OPTIONS /api/v1/memory/rebuild/{character_id}/cancel/{job_id}, GET/OPTIONS /api/v1/memory/writeback-status/{message_id}, GET/OPTIONS /api/v1/memory/writeback-progress/{message_id}, GET/OPTIONS /api/v1/memory/{character_id}/writeback-status/{message_id}, GET/OPTIONS /api/v1/memory/health/{character_id}, GET/OPTIONS /api/v1/memory/audit-log/{character_id}, GET/OPTIONS /api/v1/memory/visibility/{character_id}, PATCH/OPTIONS /api/v1/memory/visibility/{character_id}/{table_name}, GET/OPTIONS /api/v1/memory/{table_name}/{character_id}/search, GET/POST/PATCH/DELETE/OPTIONS /api/v1/memory/{table_name}/{id}, and POST/OPTIONS /api/v1/memory/{table_name}/{id}/ai-update -> RUST_API_UPSTREAM exact/regex exceptions; no mounted Python memory rollback target remains. Non-allowed-method fallback stays DEFAULT_API_UPSTREAM only for broad /api safety, not as memory rollback. vector-clear DELETE, table-scheme CRUD, table-fill generate/apply, table-fill scheme/block writes, auto-fill config GET/PUT, memory rebuild estimate/start/active/status/cancel control-plane routes, writeback status polling and writeback-progress SSE routes, health/audit/visibility support routes, and memory record CRUD/search/AI-update are Rust-owned among memory public routes; auto_fill_if_due, table_fill/all worker runtime execution, writeback finalize/result shaping, scheduler/worker handoff, and broad location /api/ remain Python-owned/nonclaims"
        );
        assert_eq!(
            surface.traffic_owner,
            "Rust-owned route-family (RUST_API_UPSTREAM exact/regex memory exceptions; no mounted Python memory rollback target; auto_fill_if_due, table_fill/all worker runtime execution, writeback finalize/result shaping, scheduler/worker handoff, and broad /api stay Python-owned/nonclaims)"
        );
        assert_eq!(
            surface.rollback_target,
            "No mounted Python memory rollback target; rollback requires a reviewed Python memory route remount or approved memory service plus route target restoration, not broad /api fallback"
        );
        assert!(!surface.cutover_ready);
        assert!(
            surface.stop_line.contains(
                "table-scheme list/create/update/delete/duplicate/default materialization"
            )
        );
        assert!(
            surface.parity_status.contains(
                "table-scheme list/create/update/delete/duplicate/default materialization"
            )
        );
        assert!(
            !surface
                .stop_line
                .contains("table-scheme create/update/delete/duplicate ownership")
        );
        assert!(surface.stop_line.contains("auto_fill_if_due orchestration"));
        assert!(
            surface
                .stop_line
                .contains("table_fill/all worker runtime execution")
        );
        assert!(
            surface
                .stop_line
                .contains("writeback finalize/result shaping")
        );
        assert!(surface.stop_line.contains("broad /api"));
        assert!(
            contracts
                .non_claims
                .iter()
                .any(|claim| claim == "not auto_fill_if_due orchestration transfer")
        );
        assert!(surface.rust_contract_sources.iter().any(
            |source| source == "rust/crates/api-shell/src/memory_rebuild_runtime_start_gate.rs"
        ));
        assert!(
            surface
                .rust_internal_helpers
                .iter()
                .any(|helper| helper
                    == "/_internal/candidate-write/memory-rebuild-runtime/start-gate")
        );
        assert!(
            surface
                .rust_contract_sources
                .iter()
                .any(|source| source == "rust/crates/api-shell/src/public_api/memory.rs")
        );
        assert!(
            surface
                .rust_contract_sources
                .iter()
                .any(|source| source == "rust/crates/api-shell/src/public_api/mod.rs")
        );
        assert!(
            surface.rust_contract_sources.iter().any(|source| source
                == "rust/crates/api-shell/src/memory_table_fill_scheme_preflight.rs")
        );
        assert!(surface.rust_contract_sources.iter().any(|source| source
            == "rust/crates/api-shell/src/memory_table_fill_auto_config_preflight.rs"));
        assert!(
            surface.rust_contract_sources.iter().any(
                |source| source == "rust/crates/api-shell/src/memory_table_scheme_preflight.rs"
            )
        );
        assert!(surface.rust_internal_helpers.iter().any(
            |helper| helper == "/_internal/memory/table-fill/schemes/create-boundary/preflight"
        ));
        assert!(surface.rust_internal_helpers.iter().any(
            |helper| helper == "/_internal/memory/table-fill/schemes/update-boundary/preflight"
        ));
        assert!(surface.rust_internal_helpers.iter().any(|helper| helper
            == "/_internal/memory/table-fill/schemes/blocks/create-boundary/preflight"));
        assert!(surface.rust_internal_helpers.iter().any(|helper| helper
            == "/_internal/memory/table-fill/schemes/blocks/update-boundary/preflight"));
        assert!(surface.rust_internal_helpers.iter().any(|helper| helper
            == "/_internal/memory/table-fill/schemes/blocks/delete-boundary/preflight"));
        assert!(surface.rust_internal_helpers.iter().any(|helper| helper
            == "/_internal/memory/table-fill/schemes/blocks/reorder-boundary/preflight"));
        assert!(
            surface.rust_internal_helpers.iter().any(|helper| helper
                == "/_internal/memory/table-fill/auto-config/upsert-boundary/preflight")
        );
        assert!(
            surface
                .rust_internal_helpers
                .iter()
                .any(|helper| helper == "/_internal/memory/vectors/clear-boundary/preflight")
        );
        assert!(surface.rust_internal_helpers.iter().any(
            |helper| helper == "/_internal/memory/table-schemes/create-boundary/preflight"
        ));
        assert!(surface.rust_internal_helpers.iter().any(
            |helper| helper == "/_internal/memory/table-schemes/update-boundary/preflight"
        ));
        assert!(surface.rust_internal_helpers.iter().any(
            |helper| helper == "/_internal/memory/table-schemes/delete-boundary/preflight"
        ));
        assert!(
            surface
                .rust_internal_helpers
                .iter()
                .any(|helper| helper
                    == "/_internal/memory/table-schemes/duplicate-boundary/preflight")
        );
        assert!(
            surface
                .stop_line
                .contains("Memory public route-family Python rollback dependency is retired")
        );
        assert!(
            surface
                .stop_line
                .contains("vector-clear ownership covers chat_memory_vectors delete")
        );
        assert!(
            surface
                .stop_line
                .contains("memory audit log write only for DELETE")
        );
        assert!(
            contracts
                .non_claims
                .iter()
                .any(|claim| claim == "not Python retirement")
        );
    }

    #[test]
    fn memory_route_family_contracts_anchor_existing_memory_helper_truth() {
        assert_eq!(
            MEMORY_RETRIEVE_CONTRACT.required_filters,
            ["user_id", "character_id"]
        );
        assert_eq!(MEMORY_RETRIEVE_CONTRACT.format_prefix, "- ");
        assert_eq!(
            memory_table_fill_http_error_contracts()
                .scheme_not_found
                .detail,
            "Scheme not found"
        );
        assert_eq!(
            memory_rebuild_contract_catalog().start.accepted_modes,
            vec!["vectors", "table_fill", "all"]
        );

        let runtime = runtime_domain_ownership_contracts();
        let rebuild_runtime = runtime
            .ownership_surfaces
            .iter()
            .find(|surface| surface.domain == "memory_rebuild_runtime")
            .expect("memory_rebuild_runtime ownership should exist");
        assert_eq!(rebuild_runtime.owner, "rust");
        assert!(rebuild_runtime.notes.contains(
            "table_fill/all worker runtime/orchestration, auto_fill_if_due, writeback finalize/result shaping, scheduler/worker handoff, and residual public memory writes outside exact vector-clear DELETE, table-scheme CRUD, table-fill generate/apply, table-fill scheme/block writes, auto-fill config GET/PUT row read/upsert, memory rebuild control-plane, writeback status polling and writeback-progress SSE routes, health/audit/visibility support routes, and memory record CRUD/search/AI-update remain Python-owned/nonclaims"
        ));

        let queues = runtime_job_queue_contracts();
        let table_fill_all = queues
            .contracts
            .iter()
            .find(|contract| contract.domain == "memory_rebuild_table_fill_all")
            .expect("table_fill/all queue contract should exist");
        assert_eq!(table_fill_all.consumer_owner, "python TaskIQ worker");
        assert!(table_fill_all.stop_line.contains("table_fill/all"));
    }

    #[test]
    fn memory_route_family_fixture_round_trips_as_json_object() {
        let raw = fs::read_to_string(fixture_path("memory_route_family_contracts.json"))
            .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");
        assert!(
            json.is_object(),
            "memory route-family contracts should stay object-shaped"
        );
    }
}
