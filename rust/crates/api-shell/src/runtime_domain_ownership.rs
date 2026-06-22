use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RuntimeDomainOwnershipSurface {
    pub domain: String,
    pub surface: String,
    pub owner: String,
    pub notes: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RuntimeDomainOwnershipContracts {
    pub ownership_surfaces: Vec<RuntimeDomainOwnershipSurface>,
}

pub fn runtime_domain_ownership_contracts() -> RuntimeDomainOwnershipContracts {
    RuntimeDomainOwnershipContracts {
        ownership_surfaces: vec![
            RuntimeDomainOwnershipSurface {
                domain: "chat_message_stream".to_string(),
                surface: "production_write".to_string(),
                owner: "rust".to_string(),
                notes: "user-facing conversations traffic still lands on Python; Rust owns the write-producing internal path only".to_string(),
            },
            RuntimeDomainOwnershipSurface {
                domain: "token_usage_ledger".to_string(),
                surface: "production_write".to_string(),
                owner: "rust".to_string(),
                notes: "token usage write path is delegated to Rust; public read/manual aggregate prefix is now a rollback-scoped Rust hybrid exception".to_string(),
            },
            RuntimeDomainOwnershipSurface {
                domain: "memory_writeback".to_string(),
                surface: "production_write".to_string(),
                owner: "rust".to_string(),
                notes: "Rust owns enqueue plus dedicated dequeue/execute core and now closes terminal skipped/error statuses directly; Python retains only the out-of-scope auto-fill/result-shaping follow-up for statuses that still need table-fill semantics".to_string(),
            },
            RuntimeDomainOwnershipSurface {
                domain: "export_artifact".to_string(),
                surface: "split_public_trigger_plus_internal_runtime".to_string(),
                owner: "rust".to_string(),
                notes: "Rust now owns a split public POST /api/v1/data/export trigger + GET /api/v1/data/export/{job_id}/download file-serving surface plus internal export start + worker execution primitives that create compatible export archives and async_jobs closeout; broad storage/artifact owner flip remains Python-owned until a later handoff.".to_string(),
            },
            RuntimeDomainOwnershipSurface {
                domain: "backup_artifact".to_string(),
                surface: "split_public_trigger_plus_internal_runtime".to_string(),
                owner: "rust".to_string(),
                notes: "Rust now owns a split public POST /api/v1/data/backup trigger plus internal backup start + worker execution primitives that can create compatible backup archives and async_jobs closeout; Rust now owns both manual and cron backup producer entrypoints, while broad storage/artifact owner flip remains Python-owned until a later handoff.".to_string(),
            },
            RuntimeDomainOwnershipSurface {
                domain: "memory_rebuild_control_plane".to_string(),
                surface: "internal_control_plane".to_string(),
                owner: "rust".to_string(),
                notes: "estimate/active/status plus start/cancel orchestration helpers run through Rust internal endpoints in candidate_write mode".to_string(),
            },
            RuntimeDomainOwnershipSurface {
                domain: "backup_public_read_shadow_control_plane".to_string(),
                surface: "internal_control_plane".to_string(),
                owner: "rust".to_string(),
                notes: "backup job-status, export-history, and backup-list shadow lookup helpers run through Rust internal endpoints while Python keeps public /api/v1/data traffic, storage ownership, and rollback target".to_string(),
            },
            RuntimeDomainOwnershipSurface {
                domain: "backup_restore_vector_rebuild_followup".to_string(),
                surface: "internal_control_plane".to_string(),
                owner: "rust".to_string(),
                notes: "Rust batches vectors-mode memory rebuild enqueue plus warning aggregation after Python-owned restore/import execution completes; Python still owns restore/import worker closeout, import traffic, archive read/write, uploads extraction, import/restore status closeout, and storage/artifact rollback; exact POST /api/v1/data/restore trigger ingress can land on Rust only for restore-start job emission".to_string(),
            },
            RuntimeDomainOwnershipSurface {
                domain: "memory_rebuild_runtime".to_string(),
                surface: "job_runtime".to_string(),
                owner: "rust".to_string(),
                notes: "public memory rebuild estimate/start/active/status/cancel control-plane routes and vectors-mode rebuild enqueue/cancel run through Rust; explicit table_fill/all worker runtime/orchestration runs through the Rust-owned default memory_rebuild runtime lane; Python memory_rebuild_task table_fill/all remains default-disabled opt-in rollback compatibility. auto_fill_if_due broad orchestration, writeback finalize/result shaping outside the explicit Rust due-case path, scheduler/worker handoff beyond the scoped memory_rebuild runtime lane, storage/artifact handoff, broad public /api cutover, and residual public memory writes outside exact vector-clear DELETE, table-scheme CRUD, table-fill generate/apply, table-fill scheme/block writes, auto-fill config GET/PUT row read/upsert, memory rebuild control-plane, writeback status polling and writeback-progress SSE routes, health/audit/visibility support routes, and memory record CRUD/search/AI-update remain Python-owned/nonclaims; memory GET/OPTIONS plus the exact gateway exceptions do not prove full Python retirement".to_string(),
            },
        ],
    }
}

pub fn runtime_state_write_owner(candidate_write_enabled: bool) -> &'static str {
    if candidate_write_enabled {
        "hybrid"
    } else {
        "python"
    }
}

pub fn runtime_state_ownership_surfaces(
    candidate_write_enabled: bool,
) -> Vec<RuntimeDomainOwnershipSurface> {
    if candidate_write_enabled {
        return runtime_domain_ownership_contracts().ownership_surfaces;
    }

    vec![
        RuntimeDomainOwnershipSurface {
            domain: "chat_message_stream".to_string(),
            surface: "production_write".to_string(),
            owner: "python".to_string(),
            notes: "candidate_write disabled; Python remains the active owner for the write-producing chat path".to_string(),
        },
        RuntimeDomainOwnershipSurface {
            domain: "token_usage_ledger".to_string(),
            surface: "production_write".to_string(),
            owner: "python".to_string(),
            notes: "candidate_write disabled; Python remains the active owner for token usage writes".to_string(),
        },
        RuntimeDomainOwnershipSurface {
            domain: "memory_writeback".to_string(),
            surface: "production_write".to_string(),
            owner: "python".to_string(),
            notes: "candidate_write disabled; Python remains the active owner for enqueue plus consumer follow-up".to_string(),
        },
        RuntimeDomainOwnershipSurface {
            domain: "export_artifact".to_string(),
            surface: "internal_control_plane".to_string(),
            owner: "python".to_string(),
            notes: "candidate_write disabled; Python remains the active owner because the Rust split public export trigger/download and internal export runtime primitives are not active.".to_string(),
        },
        RuntimeDomainOwnershipSurface {
            domain: "backup_artifact".to_string(),
            surface: "job_runtime".to_string(),
            owner: "python".to_string(),
            notes: "candidate_write disabled; Python keeps manual + cron backup archive creation local because the Rust internal backup runtime primitive is not active.".to_string(),
        },
        RuntimeDomainOwnershipSurface {
            domain: "memory_rebuild_control_plane".to_string(),
            surface: "internal_control_plane".to_string(),
            owner: "python".to_string(),
            notes: "candidate_write disabled; Python serves estimate, active, status, and start/cancel orchestration locally".to_string(),
        },
        RuntimeDomainOwnershipSurface {
            domain: "backup_public_read_shadow_control_plane".to_string(),
            surface: "internal_control_plane".to_string(),
            owner: "python".to_string(),
            notes: "candidate_write disabled; Python keeps backup shadow-read lookup orchestration local because the Rust internal control-plane is not active".to_string(),
        },
        RuntimeDomainOwnershipSurface {
            domain: "backup_restore_vector_rebuild_followup".to_string(),
            surface: "internal_control_plane".to_string(),
            owner: "python".to_string(),
            notes: "candidate_write disabled; Python keeps restore/import post-processing and vectors-mode rebuild follow-up local after archive/import execution".to_string(),
        },
        RuntimeDomainOwnershipSurface {
            domain: "memory_rebuild_runtime".to_string(),
            surface: "job_runtime".to_string(),
            owner: "python".to_string(),
            notes: "advisory lock, active-conflict check, AsyncJob create, TaskIQ enqueue, final status write, and worker execution remain Python-owned".to_string(),
        },
    ]
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use super::{RuntimeDomainOwnershipContracts, runtime_domain_ownership_contracts};

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn runtime_domain_ownership_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("runtime_domain_ownership_contracts.json"))
            .expect("fixture should exist");
        let contracts: RuntimeDomainOwnershipContracts =
            serde_json::from_str(&raw).expect("fixture should be valid json");

        assert_eq!(runtime_domain_ownership_contracts(), contracts);
    }
}
