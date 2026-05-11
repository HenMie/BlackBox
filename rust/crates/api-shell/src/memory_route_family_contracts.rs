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
            phase_f_batch: "F-D memory after Phase 2 table_fill/all and scheduler closure"
                .to_string(),
            python_routers: vec!["backend/app/routers/memory.py".to_string()],
            rust_contract_sources: vec![
                "backend/tests/fixtures/rust_parity/memory_retrieve_contracts.json".to_string(),
                "rust/crates/runtime-kernel/tests/memory_retrieve_contracts.rs".to_string(),
                "rust/crates/memory-rag/src/lib.rs".to_string(),
                "rust/crates/api-shell/src/async_job_memory_rebuild_contract_catalog.rs"
                    .to_string(),
                "rust/crates/api-shell/src/memory_table_fill_http_errors.rs".to_string(),
                "rust/crates/api-shell/src/runtime_domain_ownership.rs".to_string(),
                "rust/crates/api-shell/src/runtime_job_queue_contracts.rs".to_string(),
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
                "/_internal/candidate-write/memory-rebuild-runtime/start".to_string(),
                "/_internal/candidate-write/memory-rebuild-runtime/cancel".to_string(),
                "/_internal/candidate-write/memory-writeback".to_string(),
                "/_internal/candidate-write/memory-writeback-execute".to_string(),
            ],
            rust_public_router: Some("GET /api/v1/memory/vectors/{character_id}, GET /api/v1/memory/vectors/{character_id}/page, GET /api/v1/memory/vectors/{character_id}/{vector_id}, GET /api/v1/memory/table-schemes, and GET /api/v1/memory/table-fill/schemes in rust/crates/api-shell/src/public_api/mod.rs".to_string()),
            gateway_surface: "broad location /api/ -> DEFAULT_API_UPSTREAM; direct Rust sidecar has no nginx exception".to_string(),
            traffic_owner: "Python".to_string(),
            db_write_owner:
                "Python public route; Rust owns approved memory writeback and vectors-only rebuild internals only"
                    .to_string(),
            job_emitter_owner:
                "Python for public ingress and table_fill/all; Rust for approved vectors/writeback internals only"
                    .to_string(),
            scheduler_owner: "Python".to_string(),
            rollback_target: "Python".to_string(),
            parity_status:
                "memory retrieve contracts, table-fill error materializers, vectors-only runtime/internal control-plane helpers, and direct Rust sidecar vector list/page/detail, existing table-scheme list, and existing table-fill scheme list GET route registration exist; public route-family owner remains Python"
                    .to_string(),
            cutover_ready: false,
            stop_line:
                "Memory Rust helpers plus direct Rust sidecar vector list/page/detail, existing table-scheme list, and existing table-fill scheme list GET route registration are contract/control-plane/runtime/read-prep only with no nginx exception; they do not migrate public /api/v1/memory production traffic, memory CRUD/table-scheme/table-fill write route ownership, default table-scheme materialization/demotion, default table-fill scheme creation/legacy block patching, table_fill/all runtime, writeback status/SSE/result-shaping follow-up, scheduler ownership, broad /api, or Python retirement."
                    .to_string(),
        }],
        non_claims: vec![
            "not public /api/v1/memory cutover".to_string(),
            "not memory CRUD/table-scheme/table-fill public route ownership transfer".to_string(),
            "not table-scheme default materialization/demotion transfer".to_string(),
            "not table-fill default scheme creation/legacy block patch transfer".to_string(),
            "not table_fill/all memory rebuild runtime migration".to_string(),
            "not writeback status/SSE/result-shaping follow-up transfer".to_string(),
            "not scheduler ownership transfer".to_string(),
            "not broad public /api cutover".to_string(),
            "not storage/artifact ownership handoff".to_string(),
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
    fn memory_route_family_contracts_keep_f_d_sidecars_below_public_cutover() {
        let contracts = memory_route_family_contracts();

        assert_eq!(contracts.surfaces.len(), 1);
        let surface = &contracts.surfaces[0];
        assert_eq!(surface.route_family, "/api/v1/memory");
        assert!(surface.phase_f_batch.starts_with("F-D "));
        assert_eq!(
            surface.rust_public_router.as_deref(),
            Some(
                "GET /api/v1/memory/vectors/{character_id}, GET /api/v1/memory/vectors/{character_id}/page, GET /api/v1/memory/vectors/{character_id}/{vector_id}, GET /api/v1/memory/table-schemes, and GET /api/v1/memory/table-fill/schemes in rust/crates/api-shell/src/public_api/mod.rs"
            )
        );
        assert_eq!(
            surface.gateway_surface,
            "broad location /api/ -> DEFAULT_API_UPSTREAM; direct Rust sidecar has no nginx exception"
        );
        assert_eq!(surface.traffic_owner, "Python");
        assert_eq!(surface.rollback_target, "Python");
        assert!(!surface.cutover_ready);
        assert!(surface.stop_line.contains("table_fill/all runtime"));
        assert!(surface.stop_line.contains("writeback status/SSE"));
        assert!(surface.stop_line.contains("broad /api"));
        assert!(
            contracts
                .non_claims
                .iter()
                .any(|claim| claim == "not public /api/v1/memory cutover")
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
        assert!(surface.stop_line.contains(
            "direct Rust sidecar vector list/page/detail, existing table-scheme list, and existing table-fill scheme list GET route registration"
        ));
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
        assert!(
            rebuild_runtime
                .notes
                .contains("table_fill/all and public /api traffic remain Python-owned")
        );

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
