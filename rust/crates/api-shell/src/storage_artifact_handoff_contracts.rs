use std::collections::{BTreeMap, BTreeSet};

use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct StorageArtifactHandoffContract {
    pub domain: String,
    pub artifact_class: String,
    pub current_owner: String,
    pub rust_landed_scope: String,
    pub python_owned_stop_line: String,
    pub required_missing_gates: Vec<String>,
    pub narrow_acceptance_closed: bool,
    pub handoff_ready: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct StorageArtifactHandoffContracts {
    pub contracts: Vec<StorageArtifactHandoffContract>,
}

pub const STORAGE_ARTIFACT_HANDOFF_CURRENT_SUMMARY_STOP_LINE: &str = "Storage/artifact handoff current summary is Rust materialized blocker evidence only: it binds the current storage/artifact handoff contracts into a reproducible blocked summary, but it does not transfer storage/artifact ownership, flip route-owner manifest storage fields, approve external storage sign-off, prove rollback discoverability after real handoff, broaden /api, or retire Python.";

const EXPECTED_STORAGE_ARTIFACT_DOMAINS: [&str; 5] = [
    "export_artifact",
    "backup_artifact",
    "restore_artifact",
    "upload_media_generated_image",
    "cleanup_authority",
];

const CLEANUP_AUTHORITY_MISSING_PRIMITIVES: [&str; 5] = [
    "new_owner_writes_every_artifact_class",
    "old_owner_stops_creating_new_artifacts",
    "old_cleanup_path_disabled",
    "rollback_discoverability_after_real_handoff",
    "external_storage_signoff_verdict",
];

const REQUIRED_STORAGE_ARTIFACT_HANDOFF_NON_CLAIMS: [&str; 6] = [
    "It does not prove storage/artifact ownership handoff.",
    "It does not prove external storage sign-off.",
    "It does not prove route-owner manifest storage flip.",
    "It does not prove Phase E completion.",
    "It does not prove broad public /api cutover.",
    "It does not prove Python retirement.",
];

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct StorageArtifactHandoffCurrentSummaryRequest {
    pub contracts: StorageArtifactHandoffContracts,
    #[serde(default)]
    pub source_refs: BTreeMap<String, String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct StorageArtifactHandoffCurrentDomainStatus {
    pub handoff_ready: bool,
    pub evidence_ref: String,
    pub blocker_ref: String,
    pub source_handoff_ready: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct StorageArtifactHandoffCurrentChecks {
    pub contracts_match_current_truth: bool,
    pub contracts_cover_expected_domains: bool,
    pub all_storage_domains_still_below_handoff: bool,
    pub cleanup_authority_missing_primitives_preserved: bool,
    pub restore_handoff_still_blocked: bool,
    pub media_generated_image_handoff_still_blocked: bool,
    pub non_claims_preserved: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct StorageArtifactHandoffCurrentStopLine {
    pub storage_artifact_handoff_ready: bool,
    pub cleanup_handoff_evidence_summary_ready: bool,
    pub external_storage_signoff_verdict_ready: bool,
    pub route_owner_manifest_storage_flip_ready: bool,
    pub storage_approval_verdict_ready: bool,
    pub rollback_discoverability_ready: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct StorageArtifactHandoffCurrentSummary {
    pub summary_kind: String,
    pub source_refs: BTreeMap<String, String>,
    pub checks: StorageArtifactHandoffCurrentChecks,
    pub domains: BTreeMap<String, StorageArtifactHandoffCurrentDomainStatus>,
    pub artifact_domains: BTreeMap<String, StorageArtifactHandoffCurrentDomainStatus>,
    pub approval_ref: String,
    pub manifest_ref: String,
    pub stop_line: StorageArtifactHandoffCurrentStopLine,
    pub non_claims: Vec<String>,
    pub current_binding_ready: bool,
    pub conclusion: String,
    pub materializer_stop_line: String,
}

pub fn storage_artifact_handoff_contracts() -> StorageArtifactHandoffContracts {
    StorageArtifactHandoffContracts {
        contracts: vec![
            StorageArtifactHandoffContract {
                domain: "export_artifact".to_string(),
                artifact_class: "exports".to_string(),
                current_owner: "hybrid exact-match Rust trigger/download and Rust export worker lane; storage/artifact owner remains Python".to_string(),
                rust_landed_scope: "published rust-only exact-match export artifact stop-writing acceptance plus same-artifact Python rollback probe are recorded".to_string(),
                python_owned_stop_line: "archive/discoverability/storage/cleanup owner chain and route-owner manifest storage/artifact owner remain Python until handoff acceptance, external sign-off, and manifest flip".to_string(),
                required_missing_gates: vec!["completion_grade_handoff_acceptance".to_string(), "external_storage_signoff_verdict".to_string(), "route_owner_manifest_storage_flip".to_string()],
                narrow_acceptance_closed: true,
                handoff_ready: false,
            },
            StorageArtifactHandoffContract {
                domain: "backup_artifact".to_string(),
                artifact_class: "backups".to_string(),
                current_owner: "hybrid exact-match Rust trigger plus manual/cron Rust producer transfer; storage/artifact owner remains Python".to_string(),
                rust_landed_scope: "published rust-only exact-match backup stop-writing acceptance, same-artifact Python rollback probe, cleanup-disabled window, and no-duplicate-deletion probe are recorded".to_string(),
                python_owned_stop_line: "backup cleanup-coupled handoff acceptance remains blocked by external sign-off; route-owner manifest storage/artifact owner remains Python".to_string(),
                required_missing_gates: vec!["external_storage_signoff_verdict".to_string(), "route_owner_manifest_storage_flip".to_string()],
                narrow_acceptance_closed: true,
                handoff_ready: false,
            },
            StorageArtifactHandoffContract {
                domain: "restore_artifact".to_string(),
                artifact_class: "restore/import/uploads extraction".to_string(),
                current_owner: "Rust exact-match restore trigger plus Rust restore-worker default runtime; Python restore_user_task is opt-in rollback compatibility and storage/artifact owner transfer remains below handoff".to_string(),
                rust_landed_scope: "restore-start job-emitter, Rust restore-worker default runtime, archive preflight, closeout-plan, readability/import/profile/normalization/preflight/stage prep, Python restore_user_task default-disabled no-dual/old-consumer shutdown guard, and restore handoff evidence proof-gate".to_string(),
                python_owned_stop_line: "Python restore_user_task, restore_from_backup, and import_user_data remain rollback/reference paths only; uploads extraction and storage/artifact rollback remain below storage handoff until live drain/no-dual-consumer/rollback evidence, external sign-off, and manifest flip close the handoff gate".to_string(),
                required_missing_gates: vec!["restore_executor_live_handoff_evidence".to_string(), "python_old_restore_consumer_shutdown_proof".to_string(), "queue_drain_no_dual_consumer_observation".to_string(), "stage_and_swap_parity".to_string(), "import_restore_closeout_handoff".to_string(), "uploads_extraction_owner_transfer".to_string(), "rollback_after_rust_restore_effects".to_string(), "external_storage_signoff_verdict".to_string(), "route_owner_manifest_storage_flip".to_string()],
                narrow_acceptance_closed: false,
                handoff_ready: false,
            },
            StorageArtifactHandoffContract {
                domain: "upload_media_generated_image".to_string(),
                artifact_class: "uploads/media/generated images".to_string(),
                current_owner: "Rust-owned /api/v1/media list/upload/file-serving/delete route family plus generated-image write/link prep; generated-image runtime and broad storage/artifact owner transfer remain below handoff".to_string(),
                rust_landed_scope: "Rust public media route ownership for list/upload/file-serving/delete, storage-path materializer, file write/delete/visibility, MediaAsset create/delete/list/lookup, MessageMedia link, upload create/delete composite, lookup-gated serve/delete, generated-image link-failure rollback prep, and generated-image rollback visibility prepare evidence".to_string(),
                python_owned_stop_line: "Python generated-image runtime/storage side effects remain rollback/reference paths only; generated-image storage handoff, cleanup handoff, external sign-off, and route-owner manifest storage flip remain below storage/artifact handoff".to_string(),
                required_missing_gates: vec!["generated_image_runtime_owner_transfer".to_string(), "generated_image_storage_handoff".to_string(), "rollback_visibility_after_media_handoff".to_string(), "external_storage_signoff_verdict".to_string(), "route_owner_manifest_storage_flip".to_string()],
                narrow_acceptance_closed: false,
                handoff_ready: false,
            },
            StorageArtifactHandoffContract {
                domain: "cleanup_authority".to_string(),
                artifact_class: "backup/export retention cleanup".to_string(),
                current_owner: "Python cleanup authority; Rust cleanup/retention primitives and mount scaffolds are preparation context only".to_string(),
                rust_landed_scope: "cleanup_plan candidate selection, retention preview route, candidate-write-gated retention-execute route for scoped backup/export deletion plus restore staging and generated-image retention candidates, optional Rust cleanup-owner/artifact-worker storage scaffolds, and compose storage visibility plumbing".to_string(),
                python_owned_stop_line: "cleanup-handoff proof runner is unsupported; Python cleaner remains current authority until all missing primitives and external sign-off are recorded".to_string(),
                required_missing_gates: vec!["new_owner_writes_every_artifact_class".to_string(), "old_owner_stops_creating_new_artifacts".to_string(), "old_cleanup_path_disabled".to_string(), "rollback_discoverability_after_real_handoff".to_string(), "external_storage_signoff_verdict".to_string()],
                narrow_acceptance_closed: false,
                handoff_ready: false,
            },
        ],
    }
}

fn default_storage_artifact_handoff_current_source_refs() -> BTreeMap<String, String> {
    [
        (
            "rust_contracts".to_string(),
            "rust/crates/api-shell/src/storage_artifact_handoff_contracts.rs".to_string(),
        ),
        (
            "shared_fixture".to_string(),
            "backend/tests/fixtures/rust_parity/storage_artifact_handoff_contracts.json"
                .to_string(),
        ),
    ]
    .into_iter()
    .collect()
}

fn storage_artifact_contract_domains_cover_expected(
    contracts: &StorageArtifactHandoffContracts,
) -> bool {
    let domains = contracts
        .contracts
        .iter()
        .map(|contract| contract.domain.as_str())
        .collect::<BTreeSet<_>>();

    domains.len() == EXPECTED_STORAGE_ARTIFACT_DOMAINS.len()
        && EXPECTED_STORAGE_ARTIFACT_DOMAINS
            .iter()
            .all(|domain| domains.contains(domain))
}

fn storage_artifact_contract_for_domain<'a>(
    contracts: &'a StorageArtifactHandoffContracts,
    domain: &str,
) -> Option<&'a StorageArtifactHandoffContract> {
    contracts
        .contracts
        .iter()
        .find(|contract| contract.domain == domain)
}

fn cleanup_authority_missing_primitives_preserved(
    contracts: &StorageArtifactHandoffContracts,
) -> bool {
    let Some(cleanup) = storage_artifact_contract_for_domain(contracts, "cleanup_authority") else {
        return false;
    };

    cleanup.required_missing_gates
        == CLEANUP_AUTHORITY_MISSING_PRIMITIVES
            .iter()
            .map(|gate| (*gate).to_string())
            .collect::<Vec<_>>()
}

fn storage_artifact_current_non_claims() -> Vec<String> {
    REQUIRED_STORAGE_ARTIFACT_HANDOFF_NON_CLAIMS
        .iter()
        .map(|non_claim| (*non_claim).to_string())
        .collect()
}

fn storage_artifact_current_non_claims_preserved(non_claims: &[String]) -> bool {
    REQUIRED_STORAGE_ARTIFACT_HANDOFF_NON_CLAIMS
        .iter()
        .all(|non_claim| non_claims.iter().any(|value| value == non_claim))
}

fn storage_artifact_current_domain_status(
    contract: &StorageArtifactHandoffContract,
) -> StorageArtifactHandoffCurrentDomainStatus {
    StorageArtifactHandoffCurrentDomainStatus {
        handoff_ready: false,
        evidence_ref: String::new(),
        blocker_ref: format!(
            "Rust storage/artifact handoff contract keeps this domain below handoff: {}",
            contract.python_owned_stop_line
        ),
        source_handoff_ready: contract.handoff_ready,
    }
}

pub fn materialize_storage_artifact_handoff_current_summary(
    request: StorageArtifactHandoffCurrentSummaryRequest,
) -> Result<StorageArtifactHandoffCurrentSummary, &'static str> {
    let current_contracts = storage_artifact_handoff_contracts();
    if request.contracts != current_contracts {
        return Err("storage artifact handoff contracts must match current Rust truth source");
    }

    let contracts_match_current_truth = true;
    let contracts_cover_expected_domains =
        storage_artifact_contract_domains_cover_expected(&request.contracts);
    let all_storage_domains_still_below_handoff = request
        .contracts
        .contracts
        .iter()
        .all(|contract| !contract.handoff_ready);
    let cleanup_authority_missing_primitives_preserved =
        cleanup_authority_missing_primitives_preserved(&request.contracts);
    let restore_handoff_still_blocked =
        storage_artifact_contract_for_domain(&request.contracts, "restore_artifact").is_some_and(
            |contract| {
                !contract.handoff_ready
                    && !contract.narrow_acceptance_closed
                    && contract
                        .required_missing_gates
                        .contains(&"restore_executor_live_handoff_evidence".to_string())
                    && contract
                        .required_missing_gates
                        .contains(&"rollback_after_rust_restore_effects".to_string())
            },
        );
    let media_generated_image_handoff_still_blocked =
        storage_artifact_contract_for_domain(&request.contracts, "upload_media_generated_image")
            .is_some_and(|contract| {
                !contract.handoff_ready
                    && !contract.narrow_acceptance_closed
                    && contract
                        .required_missing_gates
                        .contains(&"generated_image_runtime_owner_transfer".to_string())
                    && contract
                        .required_missing_gates
                        .contains(&"generated_image_storage_handoff".to_string())
                    && contract
                        .required_missing_gates
                        .contains(&"rollback_visibility_after_media_handoff".to_string())
            });
    let non_claims = storage_artifact_current_non_claims();
    let non_claims_preserved = storage_artifact_current_non_claims_preserved(&non_claims);
    let checks = StorageArtifactHandoffCurrentChecks {
        contracts_match_current_truth,
        contracts_cover_expected_domains,
        all_storage_domains_still_below_handoff,
        cleanup_authority_missing_primitives_preserved,
        restore_handoff_still_blocked,
        media_generated_image_handoff_still_blocked,
        non_claims_preserved,
    };
    let current_binding_ready = checks.contracts_match_current_truth
        && checks.contracts_cover_expected_domains
        && checks.all_storage_domains_still_below_handoff
        && checks.cleanup_authority_missing_primitives_preserved
        && checks.restore_handoff_still_blocked
        && checks.media_generated_image_handoff_still_blocked
        && checks.non_claims_preserved;

    let domains = request
        .contracts
        .contracts
        .iter()
        .map(|contract| {
            (
                contract.domain.clone(),
                storage_artifact_current_domain_status(contract),
            )
        })
        .collect::<BTreeMap<_, _>>();

    let source_refs = if request.source_refs.is_empty() {
        default_storage_artifact_handoff_current_source_refs()
    } else {
        request.source_refs
    };

    Ok(StorageArtifactHandoffCurrentSummary {
        summary_kind: "storage_artifact_handoff_current".to_string(),
        source_refs,
        checks,
        domains: domains.clone(),
        artifact_domains: domains,
        approval_ref: String::new(),
        manifest_ref: String::new(),
        stop_line: StorageArtifactHandoffCurrentStopLine {
            storage_artifact_handoff_ready: false,
            cleanup_handoff_evidence_summary_ready: false,
            external_storage_signoff_verdict_ready: false,
            route_owner_manifest_storage_flip_ready: false,
            storage_approval_verdict_ready: false,
            rollback_discoverability_ready: false,
        },
        non_claims,
        current_binding_ready,
        conclusion: "Storage/artifact handoff current evidence is contract-bound as a blocked current state: every tracked storage/artifact domain remains below handoff, cleanup authority missing primitives stay explicit, restore/media rollback evidence remains incomplete, route-owner manifest storage flip remains unaccepted even when candidate packet shape evidence is bound, and external storage sign-off is not recorded. This artifact is a blocker binding, not a handoff authorization.".to_string(),
        materializer_stop_line: STORAGE_ARTIFACT_HANDOFF_CURRENT_SUMMARY_STOP_LINE.to_string(),
    })
}

pub fn materialize_storage_artifact_handoff_current_summary_from_current_contracts()
-> StorageArtifactHandoffCurrentSummary {
    materialize_storage_artifact_handoff_current_summary(
        StorageArtifactHandoffCurrentSummaryRequest {
            contracts: storage_artifact_handoff_contracts(),
            source_refs: BTreeMap::new(),
        },
    )
    .expect("current storage/artifact handoff contracts should materialize")
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use super::{
        STORAGE_ARTIFACT_HANDOFF_CURRENT_SUMMARY_STOP_LINE, StorageArtifactHandoffContracts,
        StorageArtifactHandoffCurrentSummaryRequest,
        materialize_storage_artifact_handoff_current_summary,
        materialize_storage_artifact_handoff_current_summary_from_current_contracts,
        storage_artifact_handoff_contracts,
    };

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn storage_artifact_handoff_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("storage_artifact_handoff_contracts.json"))
            .expect("fixture should exist");
        let contracts: StorageArtifactHandoffContracts =
            serde_json::from_str(&raw).expect("fixture should be valid json");

        assert_eq!(storage_artifact_handoff_contracts(), contracts);
    }

    #[test]
    fn storage_artifact_handoff_contracts_keep_media_and_cleanup_python_owned() {
        let contracts = storage_artifact_handoff_contracts();
        let lookup = |domain: &str| {
            contracts
                .contracts
                .iter()
                .find(|contract| contract.domain == domain)
                .expect("storage artifact contract should exist")
        };

        let media = lookup("upload_media_generated_image");
        assert_eq!(media.artifact_class, "uploads/media/generated images");
        assert!(
            media
                .current_owner
                .contains("Rust-owned /api/v1/media list/upload/file-serving/delete")
        );
        assert!(
            media
                .rust_landed_scope
                .contains("MediaAsset create/delete/list/lookup")
        );
        assert!(
            media
                .rust_landed_scope
                .contains("generated-image rollback visibility prepare evidence")
        );
        assert!(
            media
                .python_owned_stop_line
                .contains("generated-image storage")
        );
        assert!(
            media
                .python_owned_stop_line
                .contains("generated-image runtime/storage side effects")
        );
        assert!(!media.handoff_ready);

        let cleanup = lookup("cleanup_authority");
        assert_eq!(
            cleanup.current_owner,
            "Python cleanup authority; Rust cleanup/retention primitives and mount scaffolds are preparation context only"
        );
        assert!(
            cleanup
                .rust_landed_scope
                .contains("candidate-write-gated retention-execute route")
        );
        assert!(cleanup.python_owned_stop_line.contains("current authority"));
        assert!(
            cleanup
                .required_missing_gates
                .contains(&"external_storage_signoff_verdict".to_string())
        );
        assert!(!cleanup.handoff_ready);
    }

    #[test]
    fn storage_artifact_handoff_current_summary_materializes_blocked_binding_without_handoff_claims()
     {
        let summary = materialize_storage_artifact_handoff_current_summary_from_current_contracts();

        assert_eq!(summary.summary_kind, "storage_artifact_handoff_current");
        assert!(summary.current_binding_ready);
        assert!(summary.checks.contracts_match_current_truth);
        assert!(summary.checks.contracts_cover_expected_domains);
        assert!(summary.checks.all_storage_domains_still_below_handoff);
        assert!(
            summary
                .checks
                .cleanup_authority_missing_primitives_preserved
        );
        assert!(summary.checks.restore_handoff_still_blocked);
        assert!(summary.checks.media_generated_image_handoff_still_blocked);
        assert!(summary.checks.non_claims_preserved);
        assert_eq!(summary.domains.len(), 5);
        assert_eq!(summary.artifact_domains, summary.domains);
        assert!(summary.domains.values().all(|domain| !domain.handoff_ready));
        assert!(
            summary
                .domains
                .values()
                .all(|domain| domain.evidence_ref.is_empty())
        );
        assert!(
            summary
                .domains
                .values()
                .all(|domain| !domain.source_handoff_ready)
        );
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.cleanup_handoff_evidence_summary_ready);
        assert!(!summary.stop_line.external_storage_signoff_verdict_ready);
        assert!(!summary.stop_line.route_owner_manifest_storage_flip_ready);
        assert!(!summary.stop_line.storage_approval_verdict_ready);
        assert!(!summary.stop_line.rollback_discoverability_ready);
        assert_eq!(summary.approval_ref, "");
        assert_eq!(summary.manifest_ref, "");
        assert!(
            summary
                .non_claims
                .contains(&"It does not prove storage/artifact ownership handoff.".to_string())
        );
        assert!(
            summary
                .non_claims
                .contains(&"It does not prove external storage sign-off.".to_string())
        );
        assert!(
            summary
                .non_claims
                .contains(&"It does not prove broad public /api cutover.".to_string())
        );
        assert!(
            summary
                .non_claims
                .contains(&"It does not prove Python retirement.".to_string())
        );
        assert_eq!(
            summary.materializer_stop_line,
            STORAGE_ARTIFACT_HANDOFF_CURRENT_SUMMARY_STOP_LINE
        );
        assert!(
            summary
                .materializer_stop_line
                .contains("does not transfer storage/artifact ownership")
        );
        assert!(summary.conclusion.contains("not a handoff authorization"));
    }

    #[test]
    fn storage_artifact_handoff_current_summary_rejects_tampered_contracts() {
        let mut contracts = storage_artifact_handoff_contracts();
        contracts.contracts[0].handoff_ready = true;

        let error = materialize_storage_artifact_handoff_current_summary(
            StorageArtifactHandoffCurrentSummaryRequest {
                contracts,
                source_refs: Default::default(),
            },
        )
        .expect_err("tampered contracts should fail");

        assert_eq!(
            error,
            "storage artifact handoff contracts must match current Rust truth source"
        );
    }
}
