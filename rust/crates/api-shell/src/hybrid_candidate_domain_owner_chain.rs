use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct HybridCandidateDomainOwnerChainRow {
    pub domain: String,
    pub traffic_owner: String,
    pub db_write_owner: String,
    pub job_emitter_owner: String,
    pub scheduler_owner: String,
    pub rollback_target: String,
    pub notes: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct HybridCandidateDomainOwnerChainContracts {
    pub candidate_domains: Vec<HybridCandidateDomainOwnerChainRow>,
}

pub fn hybrid_candidate_domain_owner_chain_contracts() -> HybridCandidateDomainOwnerChainContracts {
    HybridCandidateDomainOwnerChainContracts {
        candidate_domains: vec![
            HybridCandidateDomainOwnerChainRow {
                domain: "chat_message_stream".to_string(),
                traffic_owner: "rust public conversation/chat-import route-family".to_string(),
                db_write_owner: "rust".to_string(),
                job_emitter_owner: "rust route emits".to_string(),
                scheduler_owner: "n/a".to_string(),
                rollback_target: "n/a".to_string(),
                notes: "user-facing /api/v1/conversations plus chat-import traffic now lands on Rust with no mounted Python conversation/chat-import rollback target; table_fill/all, writeback finalize/result shaping, broad /api, storage/artifact, scheduler/runtime handoff, and Python retirement remain nonclaims".to_string(),
            },
            HybridCandidateDomainOwnerChainRow {
                domain: "token_usage_ledger".to_string(),
                traffic_owner: "rust public conversation/chat-import route-family".to_string(),
                db_write_owner: "rust".to_string(),
                job_emitter_owner: "n/a".to_string(),
                scheduler_owner: "n/a".to_string(),
                rollback_target: "n/a".to_string(),
                notes: "gateway-routed Rust conversation/message chat generation now writes token_usage_ledger directly through candidate_write.generate_text; public /api/v1/usage/tokens read/manual aggregate routes are a separate Rust-owned route-family, and rollback for chat-linked ledger writes requires restoring a reviewed Python conversation/chat-import route target rather than relying on a mounted Python token-usage rollback lane".to_string(),
            },
            HybridCandidateDomainOwnerChainRow {
                domain: "memory_writeback".to_string(),
                traffic_owner: "python".to_string(),
                db_write_owner: "rust".to_string(),
                job_emitter_owner: "rust".to_string(),
                scheduler_owner: "n/a".to_string(),
                rollback_target: "rust".to_string(),
                notes: "Rust owns enqueue plus dedicated dequeue/execute core and now closes terminal skipped/error statuses directly; Python retains only the out-of-scope auto-fill/result-shaping follow-up for statuses that still need table-fill semantics, and broader table-fill/auto-fill orchestration stays outside current approved Phase 3 scope".to_string(),
            },
            HybridCandidateDomainOwnerChainRow {
                domain: "export_artifact".to_string(),
                traffic_owner: "hybrid_exact_export_trigger".to_string(),
                db_write_owner: "rust".to_string(),
                job_emitter_owner: "rust".to_string(),
                scheduler_owner: "rust".to_string(),
                rollback_target: "python".to_string(),
                notes: "gateway exact-match public POST /api/v1/data/export plus GET /api/v1/data/export/{job_id}/download can land on Rust, and Rust now owns export start + worker execution primitives that create compatible export archives and close async_jobs; broad storage/artifact owner flip remains Python-owned until a later handoff.".to_string(),
            },
            HybridCandidateDomainOwnerChainRow {
                domain: "backup_artifact".to_string(),
                traffic_owner: "hybrid_exact_backup_trigger".to_string(),
                db_write_owner: "rust".to_string(),
                job_emitter_owner: "rust".to_string(),
                scheduler_owner: "rust".to_string(),
                rollback_target: "python".to_string(),
                notes: "gateway exact-match public POST /api/v1/data/backup can land on Rust, and Rust now owns backup start + worker execution primitives that create compatible backup archives and close async_jobs; Rust now owns both manual and cron backup producer entrypoints, while broad storage/artifact owner flip remains Python-owned until a later handoff.".to_string(),
            },
            HybridCandidateDomainOwnerChainRow {
                domain: "restore_trigger".to_string(),
                traffic_owner: "hybrid_exact_restore_trigger".to_string(),
                db_write_owner: "rust".to_string(),
                job_emitter_owner: "rust".to_string(),
                scheduler_owner: "python".to_string(),
                rollback_target: "python".to_string(),
                notes: "gateway exact-match public POST /api/v1/data/restore can land on Rust for restore-start AsyncJob creation and Python restore_user_task enqueue only; restore worker/runtime, import/status closeout, archive/import execution, uploads extraction, and storage/artifact owner flip remain Python-owned until a later handoff.".to_string(),
            },
        ],
    }
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use super::{
        HybridCandidateDomainOwnerChainContracts, hybrid_candidate_domain_owner_chain_contracts,
    };

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn hybrid_candidate_domain_owner_chain_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path(
            "hybrid_candidate_domain_owner_chain_contracts.json",
        ))
        .expect("fixture should exist");
        let contracts: HybridCandidateDomainOwnerChainContracts =
            serde_json::from_str(&raw).expect("fixture should be valid json");

        assert_eq!(hybrid_candidate_domain_owner_chain_contracts(), contracts);
    }
}
