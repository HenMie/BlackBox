use std::collections::BTreeSet;

use serde::{Deserialize, Serialize};

pub const CLEANUP_HANDOFF_EVIDENCE_STOP_LINE: &str = "Cleanup handoff evidence is Phase 3 decision evidence only: it evaluates Rust write/discover proof for every storage artifact class, old Python owner stop-writing proof, old-cleaner disablement proof, rollback discoverability after a real handoff, and external storage sign-off before any cleanup authority transfer; it does not delete files, disable Python cleanup, flip route-owner manifest storage fields, complete storage/artifact handoff, broaden /api, or retire Python.";

const REQUIRED_ARTIFACT_CLASSES: [&str; 4] = [
    "backup_artifact",
    "export_artifact",
    "restore_artifact",
    "upload_media_generated_image",
];

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupArtifactWriteObservation {
    pub artifact_class: String,
    pub rust_write_evidence_ref: String,
    pub rust_discover_or_serve_evidence_ref: String,
    pub old_owner_stop_writing_evidence_ref: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupOldCleanupDisablementObservation {
    pub artifact_class: String,
    pub old_cleanup_disabled_evidence_ref: String,
    pub no_duplicate_deletion_or_orphan_evidence_ref: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupRollbackDiscoverabilityObservation {
    pub python_rollback_list_evidence_ref: String,
    pub python_rollback_read_or_serve_evidence_ref: String,
    pub no_duplicate_deletion_or_orphan_evidence_ref: String,
    pub same_artifacts_checked: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupExternalStorageSignoffVerdict {
    pub approved: bool,
    pub approver_ref: String,
    pub evidence_ref: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupArtifactClassEvidenceStatus {
    pub artifact_class: String,
    pub rust_write_ready: bool,
    pub rust_discover_or_serve_ready: bool,
    pub old_owner_stop_writing_ready: bool,
    pub old_cleanup_path_disabled_ready: bool,
    pub no_duplicate_deletion_or_orphan_ready: bool,
    pub artifact_class_cleanup_handoff_ready: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupHandoffEvidenceInput {
    pub domain: String,
    pub artifact_write_observations: Vec<CleanupArtifactWriteObservation>,
    #[serde(default)]
    pub old_cleanup_path_disabled_observations: Vec<CleanupOldCleanupDisablementObservation>,
    #[serde(default)]
    pub old_cleanup_path_disabled_evidence_ref: String,
    pub rollback_discoverability_after_real_handoff: CleanupRollbackDiscoverabilityObservation,
    pub external_storage_signoff_verdict: CleanupExternalStorageSignoffVerdict,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupHandoffEvidenceDecision {
    pub domain: String,
    pub cleanup_handoff_evidence_ready: bool,
    pub missing_evidence: Vec<&'static str>,
    pub required_artifact_classes: Vec<&'static str>,
    pub artifact_class_evidence: Vec<CleanupArtifactClassEvidenceStatus>,
    pub current_owner: &'static str,
    pub required_rollback_policy: &'static str,
    pub old_cleanup_path_disabled_evidence_ref: String,
    pub stop_line: &'static str,
}

pub fn evaluate_cleanup_handoff_evidence(
    input: CleanupHandoffEvidenceInput,
) -> CleanupHandoffEvidenceDecision {
    let mut missing_evidence = Vec::new();
    if input.domain != "cleanup_authority" {
        missing_evidence.push("domain must be cleanup_authority");
    }
    if !artifact_write_observations_complete(&input.artifact_write_observations) {
        missing_evidence.push("Rust write/discover proof for every artifact class is missing");
    }
    if !artifact_stop_writing_observations_complete(&input.artifact_write_observations) {
        missing_evidence.push("old owner stop-writing proof for every artifact class is missing");
    }
    if !old_cleanup_disablement_observations_complete(&input.old_cleanup_path_disabled_observations)
    {
        missing_evidence.push("old cleanup path disablement proof is missing");
    }
    if !rollback_discoverability_observed(&input.rollback_discoverability_after_real_handoff) {
        missing_evidence.push("rollback discoverability after real handoff proof is missing");
    }
    if !external_storage_signoff_approved(&input.external_storage_signoff_verdict) {
        missing_evidence.push("external storage sign-off verdict is missing");
    }

    CleanupHandoffEvidenceDecision {
        domain: input.domain,
        cleanup_handoff_evidence_ready: missing_evidence.is_empty(),
        missing_evidence,
        required_artifact_classes: REQUIRED_ARTIFACT_CLASSES.to_vec(),
        artifact_class_evidence: artifact_class_evidence_status(
            &input.artifact_write_observations,
            &input.old_cleanup_path_disabled_observations,
        ),
        current_owner: "Python storage/artifact cleanup authority",
        required_rollback_policy: "prove Python rollback can list/read/serve the same Rust-produced artifacts without duplicate deletion or orphaned metadata before cleanup authority is transferred",
        old_cleanup_path_disabled_evidence_ref: input.old_cleanup_path_disabled_evidence_ref,
        stop_line: CLEANUP_HANDOFF_EVIDENCE_STOP_LINE,
    }
}

fn artifact_class_evidence_status(
    artifact_write_observations: &[CleanupArtifactWriteObservation],
    old_cleanup_observations: &[CleanupOldCleanupDisablementObservation],
) -> Vec<CleanupArtifactClassEvidenceStatus> {
    REQUIRED_ARTIFACT_CLASSES
        .iter()
        .map(|artifact_class| {
            let rust_write_ready = artifact_write_observations.iter().any(|observation| {
                observation.artifact_class == *artifact_class
                    && has_evidence(&observation.rust_write_evidence_ref)
            });
            let rust_discover_or_serve_ready =
                artifact_write_observations.iter().any(|observation| {
                    observation.artifact_class == *artifact_class
                        && has_evidence(&observation.rust_discover_or_serve_evidence_ref)
                });
            let old_owner_stop_writing_ready =
                artifact_write_observations.iter().any(|observation| {
                    observation.artifact_class == *artifact_class
                        && has_evidence(&observation.old_owner_stop_writing_evidence_ref)
                });
            let old_cleanup_path_disabled_ready =
                old_cleanup_observations.iter().any(|observation| {
                    observation.artifact_class == *artifact_class
                        && has_evidence(&observation.old_cleanup_disabled_evidence_ref)
                });
            let no_duplicate_deletion_or_orphan_ready =
                old_cleanup_observations.iter().any(|observation| {
                    observation.artifact_class == *artifact_class
                        && has_evidence(&observation.no_duplicate_deletion_or_orphan_evidence_ref)
                });
            CleanupArtifactClassEvidenceStatus {
                artifact_class: (*artifact_class).to_string(),
                rust_write_ready,
                rust_discover_or_serve_ready,
                old_owner_stop_writing_ready,
                old_cleanup_path_disabled_ready,
                no_duplicate_deletion_or_orphan_ready,
                artifact_class_cleanup_handoff_ready: rust_write_ready
                    && rust_discover_or_serve_ready
                    && old_owner_stop_writing_ready
                    && old_cleanup_path_disabled_ready
                    && no_duplicate_deletion_or_orphan_ready,
            }
        })
        .collect()
}

fn artifact_write_observations_complete(observations: &[CleanupArtifactWriteObservation]) -> bool {
    let mut complete_classes = BTreeSet::new();
    for observation in observations {
        if is_required_artifact_class(&observation.artifact_class)
            && has_evidence(&observation.rust_write_evidence_ref)
            && has_evidence(&observation.rust_discover_or_serve_evidence_ref)
        {
            complete_classes.insert(observation.artifact_class.as_str());
        }
    }
    REQUIRED_ARTIFACT_CLASSES
        .iter()
        .all(|artifact_class| complete_classes.contains(artifact_class))
}

fn artifact_stop_writing_observations_complete(
    observations: &[CleanupArtifactWriteObservation],
) -> bool {
    let mut complete_classes = BTreeSet::new();
    for observation in observations {
        if is_required_artifact_class(&observation.artifact_class)
            && has_evidence(&observation.old_owner_stop_writing_evidence_ref)
        {
            complete_classes.insert(observation.artifact_class.as_str());
        }
    }
    REQUIRED_ARTIFACT_CLASSES
        .iter()
        .all(|artifact_class| complete_classes.contains(artifact_class))
}

fn old_cleanup_disablement_observations_complete(
    observations: &[CleanupOldCleanupDisablementObservation],
) -> bool {
    let mut complete_classes = BTreeSet::new();
    for observation in observations {
        if is_required_artifact_class(&observation.artifact_class)
            && has_evidence(&observation.old_cleanup_disabled_evidence_ref)
            && has_evidence(&observation.no_duplicate_deletion_or_orphan_evidence_ref)
        {
            complete_classes.insert(observation.artifact_class.as_str());
        }
    }
    REQUIRED_ARTIFACT_CLASSES
        .iter()
        .all(|artifact_class| complete_classes.contains(artifact_class))
}

fn rollback_discoverability_observed(
    observation: &CleanupRollbackDiscoverabilityObservation,
) -> bool {
    has_evidence(&observation.python_rollback_list_evidence_ref)
        && has_evidence(&observation.python_rollback_read_or_serve_evidence_ref)
        && has_evidence(&observation.no_duplicate_deletion_or_orphan_evidence_ref)
        && observation.same_artifacts_checked
}

fn external_storage_signoff_approved(verdict: &CleanupExternalStorageSignoffVerdict) -> bool {
    verdict.approved && has_evidence(&verdict.approver_ref) && has_evidence(&verdict.evidence_ref)
}

fn is_required_artifact_class(artifact_class: &str) -> bool {
    REQUIRED_ARTIFACT_CLASSES.contains(&artifact_class)
}

fn has_evidence(value: &str) -> bool {
    !value.trim().is_empty()
}

#[cfg(test)]
mod tests {
    use super::{
        CLEANUP_HANDOFF_EVIDENCE_STOP_LINE, CleanupArtifactWriteObservation,
        CleanupExternalStorageSignoffVerdict, CleanupHandoffEvidenceInput,
        CleanupOldCleanupDisablementObservation, CleanupRollbackDiscoverabilityObservation,
        evaluate_cleanup_handoff_evidence,
    };

    fn artifact_observation(artifact_class: &str) -> CleanupArtifactWriteObservation {
        CleanupArtifactWriteObservation {
            artifact_class: artifact_class.to_string(),
            rust_write_evidence_ref: format!("{artifact_class} Rust write drill artifact"),
            rust_discover_or_serve_evidence_ref: format!(
                "{artifact_class} Rust discover/serve drill artifact"
            ),
            old_owner_stop_writing_evidence_ref: format!(
                "{artifact_class} Python stop-writing artifact"
            ),
        }
    }

    fn old_cleanup_disablement_observation(
        artifact_class: &str,
    ) -> CleanupOldCleanupDisablementObservation {
        CleanupOldCleanupDisablementObservation {
            artifact_class: artifact_class.to_string(),
            old_cleanup_disabled_evidence_ref: format!(
                "{artifact_class} old Python cleanup path disabled"
            ),
            no_duplicate_deletion_or_orphan_evidence_ref: format!(
                "{artifact_class} no duplicate deletion or orphaned metadata"
            ),
        }
    }

    fn required_artifact_classes() -> [&'static str; 4] {
        [
            "backup_artifact",
            "export_artifact",
            "restore_artifact",
            "upload_media_generated_image",
        ]
    }

    fn ready_input() -> CleanupHandoffEvidenceInput {
        CleanupHandoffEvidenceInput {
            domain: "cleanup_authority".to_string(),
            artifact_write_observations: required_artifact_classes()
                .into_iter()
                .map(artifact_observation)
                .collect(),
            old_cleanup_path_disabled_observations: required_artifact_classes()
                .into_iter()
                .map(old_cleanup_disablement_observation)
                .collect(),
            old_cleanup_path_disabled_evidence_ref: String::new(),
            rollback_discoverability_after_real_handoff:
                CleanupRollbackDiscoverabilityObservation {
                    python_rollback_list_evidence_ref: "Python rollback listed same Rust artifacts"
                        .to_string(),
                    python_rollback_read_or_serve_evidence_ref:
                        "Python rollback read and served same Rust artifacts".to_string(),
                    no_duplicate_deletion_or_orphan_evidence_ref:
                        "no duplicate deletion or orphaned metadata".to_string(),
                    same_artifacts_checked: true,
                },
            external_storage_signoff_verdict: CleanupExternalStorageSignoffVerdict {
                approved: true,
                approver_ref: "storage approver".to_string(),
                evidence_ref: "external storage sign-off packet".to_string(),
            },
        }
    }

    #[test]
    fn cleanup_handoff_evidence_blocks_missing_artifact_write_and_stop_writing() {
        let mut input = ready_input();
        input
            .artifact_write_observations
            .retain(|observation| observation.artifact_class != "upload_media_generated_image");
        input.artifact_write_observations[0]
            .old_owner_stop_writing_evidence_ref
            .clear();

        let decision = evaluate_cleanup_handoff_evidence(input);

        assert!(!decision.cleanup_handoff_evidence_ready);
        assert!(
            decision
                .missing_evidence
                .contains(&"Rust write/discover proof for every artifact class is missing")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"old owner stop-writing proof for every artifact class is missing")
        );
        assert!(decision.current_owner.contains("Python"));
        let upload_status = decision
            .artifact_class_evidence
            .iter()
            .find(|status| status.artifact_class == "upload_media_generated_image")
            .expect("upload/generated-image status should be present");
        assert!(!upload_status.rust_write_ready);
        assert!(!upload_status.rust_discover_or_serve_ready);
        assert!(!upload_status.old_owner_stop_writing_ready);
    }

    #[test]
    fn cleanup_handoff_evidence_blocks_missing_cleanup_rollback_and_signoff() {
        let mut input = ready_input();
        input.old_cleanup_path_disabled_observations[0]
            .old_cleanup_disabled_evidence_ref
            .clear();
        input
            .rollback_discoverability_after_real_handoff
            .same_artifacts_checked = false;
        input.external_storage_signoff_verdict.approved = false;

        let decision = evaluate_cleanup_handoff_evidence(input);

        assert!(!decision.cleanup_handoff_evidence_ready);
        assert!(
            decision
                .missing_evidence
                .contains(&"old cleanup path disablement proof is missing")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"rollback discoverability after real handoff proof is missing")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"external storage sign-off verdict is missing")
        );
        let backup_status = decision
            .artifact_class_evidence
            .iter()
            .find(|status| status.artifact_class == "backup_artifact")
            .expect("backup status should be present");
        assert!(!backup_status.old_cleanup_path_disabled_ready);
        assert!(backup_status.no_duplicate_deletion_or_orphan_ready);
        assert!(!backup_status.artifact_class_cleanup_handoff_ready);
    }

    #[test]
    fn cleanup_handoff_evidence_rejects_blank_external_signoff_refs() {
        let mut input = ready_input();
        input.external_storage_signoff_verdict.approved = true;
        input.external_storage_signoff_verdict.approver_ref.clear();
        input.external_storage_signoff_verdict.evidence_ref.clear();

        let decision = evaluate_cleanup_handoff_evidence(input);

        assert!(!decision.cleanup_handoff_evidence_ready);
        assert!(
            decision
                .missing_evidence
                .contains(&"external storage sign-off verdict is missing")
        );
    }

    #[test]
    fn cleanup_handoff_evidence_tracks_partial_backup_class_readiness_without_global_claim() {
        let input = CleanupHandoffEvidenceInput {
            domain: "cleanup_authority".to_string(),
            artifact_write_observations: vec![artifact_observation("backup_artifact")],
            old_cleanup_path_disabled_observations: vec![old_cleanup_disablement_observation(
                "backup_artifact",
            )],
            old_cleanup_path_disabled_evidence_ref: String::new(),
            rollback_discoverability_after_real_handoff:
                CleanupRollbackDiscoverabilityObservation {
                    python_rollback_list_evidence_ref: String::new(),
                    python_rollback_read_or_serve_evidence_ref: String::new(),
                    no_duplicate_deletion_or_orphan_evidence_ref: String::new(),
                    same_artifacts_checked: false,
                },
            external_storage_signoff_verdict: CleanupExternalStorageSignoffVerdict {
                approved: false,
                approver_ref: String::new(),
                evidence_ref: String::new(),
            },
        };

        let decision = evaluate_cleanup_handoff_evidence(input);

        assert!(!decision.cleanup_handoff_evidence_ready);
        let backup_status = decision
            .artifact_class_evidence
            .iter()
            .find(|status| status.artifact_class == "backup_artifact")
            .expect("backup status should be present");
        assert!(backup_status.rust_write_ready);
        assert!(backup_status.rust_discover_or_serve_ready);
        assert!(backup_status.old_owner_stop_writing_ready);
        assert!(backup_status.old_cleanup_path_disabled_ready);
        assert!(backup_status.no_duplicate_deletion_or_orphan_ready);
        assert!(backup_status.artifact_class_cleanup_handoff_ready);
        let upload_status = decision
            .artifact_class_evidence
            .iter()
            .find(|status| status.artifact_class == "upload_media_generated_image")
            .expect("upload/generated-image status should be present");
        assert!(!upload_status.artifact_class_cleanup_handoff_ready);
        assert!(
            decision
                .missing_evidence
                .contains(&"Rust write/discover proof for every artifact class is missing")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"rollback discoverability after real handoff proof is missing")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"external storage sign-off verdict is missing")
        );
    }

    #[test]
    fn cleanup_handoff_evidence_tracks_export_write_and_rollback_without_cleanup_claim() {
        let input = CleanupHandoffEvidenceInput {
            domain: "cleanup_authority".to_string(),
            artifact_write_observations: vec![
                artifact_observation("backup_artifact"),
                artifact_observation("export_artifact"),
            ],
            old_cleanup_path_disabled_observations: vec![old_cleanup_disablement_observation(
                "backup_artifact",
            )],
            old_cleanup_path_disabled_evidence_ref: String::new(),
            rollback_discoverability_after_real_handoff:
                CleanupRollbackDiscoverabilityObservation {
                    python_rollback_list_evidence_ref: String::new(),
                    python_rollback_read_or_serve_evidence_ref: String::new(),
                    no_duplicate_deletion_or_orphan_evidence_ref: String::new(),
                    same_artifacts_checked: false,
                },
            external_storage_signoff_verdict: CleanupExternalStorageSignoffVerdict {
                approved: false,
                approver_ref: String::new(),
                evidence_ref: String::new(),
            },
        };

        let decision = evaluate_cleanup_handoff_evidence(input);

        assert!(!decision.cleanup_handoff_evidence_ready);
        let export_status = decision
            .artifact_class_evidence
            .iter()
            .find(|status| status.artifact_class == "export_artifact")
            .expect("export status should be present");
        assert!(export_status.rust_write_ready);
        assert!(export_status.rust_discover_or_serve_ready);
        assert!(export_status.old_owner_stop_writing_ready);
        assert!(!export_status.old_cleanup_path_disabled_ready);
        assert!(!export_status.no_duplicate_deletion_or_orphan_ready);
        assert!(!export_status.artifact_class_cleanup_handoff_ready);
        assert!(
            decision
                .missing_evidence
                .contains(&"old cleanup path disablement proof is missing")
        );
    }

    #[test]
    fn cleanup_handoff_evidence_rejects_aggregate_cleanup_disablement_without_matrix() {
        let mut input = ready_input();
        input.old_cleanup_path_disabled_evidence_ref =
            "legacy aggregate old-cleaner disablement evidence".to_string();
        input.old_cleanup_path_disabled_observations.clear();

        let decision = evaluate_cleanup_handoff_evidence(input);

        assert!(!decision.cleanup_handoff_evidence_ready);
        assert!(
            decision
                .missing_evidence
                .contains(&"old cleanup path disablement proof is missing")
        );
    }

    #[test]
    fn cleanup_handoff_evidence_allows_only_complete_cleanup_authority_packet() {
        let input = ready_input();
        let decision = evaluate_cleanup_handoff_evidence(input.clone());

        assert!(decision.cleanup_handoff_evidence_ready);
        assert!(decision.missing_evidence.is_empty());
        assert_eq!(
            decision.old_cleanup_path_disabled_evidence_ref,
            input.old_cleanup_path_disabled_evidence_ref
        );
        assert_eq!(
            decision.required_artifact_classes,
            vec![
                "backup_artifact",
                "export_artifact",
                "restore_artifact",
                "upload_media_generated_image"
            ]
        );
        assert_eq!(decision.artifact_class_evidence.len(), 4);
        assert!(
            decision
                .artifact_class_evidence
                .iter()
                .all(|status| status.artifact_class_cleanup_handoff_ready)
        );
        assert_eq!(decision.stop_line, CLEANUP_HANDOFF_EVIDENCE_STOP_LINE);
    }

    #[test]
    fn cleanup_handoff_evidence_rejects_wrong_domain() {
        let mut input = ready_input();
        input.domain = "backup_artifact".to_string();

        let decision = evaluate_cleanup_handoff_evidence(input);

        assert!(!decision.cleanup_handoff_evidence_ready);
        assert!(
            decision
                .missing_evidence
                .contains(&"domain must be cleanup_authority")
        );
    }

    #[test]
    fn stop_line_keeps_evidence_packet_non_handoff() {
        assert!(CLEANUP_HANDOFF_EVIDENCE_STOP_LINE.contains("Phase 3 decision evidence only"));
        assert!(CLEANUP_HANDOFF_EVIDENCE_STOP_LINE.contains("old-cleaner disablement"));
        assert!(
            CLEANUP_HANDOFF_EVIDENCE_STOP_LINE
                .contains("rollback discoverability after a real handoff")
        );
        assert!(CLEANUP_HANDOFF_EVIDENCE_STOP_LINE.contains("does not delete files"));
        assert!(CLEANUP_HANDOFF_EVIDENCE_STOP_LINE.contains("disable Python cleanup"));
        assert!(CLEANUP_HANDOFF_EVIDENCE_STOP_LINE.contains("complete storage/artifact handoff"));
        assert!(CLEANUP_HANDOFF_EVIDENCE_STOP_LINE.contains("retire Python"));
    }
}
