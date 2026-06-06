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
                current_owner: "Rust exact-match restore trigger plus flag-gated Rust restore-worker candidate; Python remains default restore runtime until live handoff proof".to_string(),
                rust_landed_scope: "restore-start job-emitter, archive preflight, closeout-plan, readability/import/profile/normalization/preflight/stage prep, flag-gated Rust restore-worker candidate, Python no-dual-consumer skip guard, Python old-consumer shutdown guard, and restore handoff evidence proof-gate".to_string(),
                python_owned_stop_line: "default restore_user_task, restore_from_backup, import_user_data, archive/import closeout, uploads extraction, and storage/artifact rollback remain Python-owned until RUST_RESTORE_EXECUTOR_ENABLED plus live drain/no-dual-consumer/rollback evidence closes the handoff gate".to_string(),
                required_missing_gates: vec!["restore_executor_live_handoff_evidence".to_string(), "python_old_restore_consumer_shutdown_proof".to_string(), "queue_drain_no_dual_consumer_observation".to_string(), "stage_and_swap_parity".to_string(), "import_restore_closeout_handoff".to_string(), "uploads_extraction_owner_transfer".to_string(), "rollback_after_rust_restore_effects".to_string(), "external_storage_signoff_verdict".to_string(), "route_owner_manifest_storage_flip".to_string()],
                narrow_acceptance_closed: false,
                handoff_ready: false,
            },
            StorageArtifactHandoffContract {
                domain: "upload_media_generated_image".to_string(),
                artifact_class: "uploads/media/generated images".to_string(),
                current_owner: "Python-mounted /api/v1/media route and generated-image runtime; Rust candidate_write helpers remain below route-family ownership".to_string(),
                rust_landed_scope: "storage-path materializer, file write/delete/visibility, MediaAsset create/delete/list/lookup, MessageMedia link, upload create/delete composite, lookup-gated serve/delete, generated-image link-failure rollback prep, and generated-image rollback visibility prepare evidence".to_string(),
                python_owned_stop_line: "Python still owns public upload/list/serve/delete fallback, MIME/dangerous-extension gate, generated-image storage, MediaAsset/MessageMedia route-family ownership, and rollback target".to_string(),
                required_missing_gates: vec!["public_media_route_owner_flip".to_string(), "byte_level_mime_detection_handoff".to_string(), "media_asset_message_media_owner_transfer".to_string(), "generated_image_storage_handoff".to_string(), "rollback_visibility_after_media_handoff".to_string(), "external_storage_signoff_verdict".to_string(), "route_owner_manifest_storage_flip".to_string()],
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

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use super::{StorageArtifactHandoffContracts, storage_artifact_handoff_contracts};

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
                .contains("Python-mounted /api/v1/media route")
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
                .contains("MediaAsset/MessageMedia route-family ownership")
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
}
