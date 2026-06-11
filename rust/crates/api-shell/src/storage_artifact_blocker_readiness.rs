use serde::{Deserialize, Serialize};

use crate::restore_archive::restore_artifact_summary_ref_shape_ready;

pub const STORAGE_ARTIFACT_BLOCKER_READINESS_STOP_LINE: &str = "Storage/artifact blocker readiness is Rust materialized proof-shape evidence only: it can bind the current repo-facing blocker truth packet, current handoff-blocked context, and partial restore prerequisites, but it does not transfer storage/artifact ownership, prove cleanup handoff, flip the route-owner manifest storage owner, approve external storage sign-off, prove rollback discoverability after real handoff, broaden /api, or retire Python.";

const REQUIRED_BLOCKER_PACKET_FIELDS: [&str; 16] = [
    "phase5_blockers_ready",
    "route_owner_manifest_ready",
    "readme_ready",
    "verification_evidence_ready",
    "media_upload_delete_absence_ready",
    "storage_artifact_handoff_current_ready",
    "all_storage_domains_handoff_ready",
    "handoff_dependency_chain_ready",
    "rollback_discoverability_ready",
    "storage_artifact_nonclaims_preserved",
    "restore_artifact_partial_prerequisites_ready",
    "rust_restore_execution_effects_packet_ready",
    "same_effects_python_rollback_visibility_ready",
    "no_dual_consumer_or_duplicate_closeout_after_rollback_ready",
    "storage_artifact_handoff_still_blocked",
    "restore_partial_prereq_nonclaims_preserved",
];

const STORAGE_ARTIFACT_BLOCKER_NON_CLAIMS: [&str; 7] = [
    "It does not prove storage/artifact ownership handoff.",
    "It does not prove cleanup handoff.",
    "It does not prove route-owner manifest storage flip.",
    "It does not prove external storage approval or sign-off.",
    "It does not prove rollback discoverability after real handoff.",
    "It does not prove broad public /api cutover.",
    "It does not prove Python retirement.",
];

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct StorageArtifactBlockerTruthPacket {
    pub phase5_blockers_ready: bool,
    pub route_owner_manifest_ready: bool,
    pub readme_ready: bool,
    pub verification_evidence_ready: bool,
    pub media_upload_delete_absence_ready: bool,
    pub storage_artifact_handoff_current_ready: bool,
    pub all_storage_domains_handoff_ready: bool,
    pub handoff_dependency_chain_ready: bool,
    pub rollback_discoverability_ready: bool,
    pub storage_artifact_nonclaims_preserved: bool,
    pub restore_artifact_partial_prerequisites_ready: bool,
    pub rust_restore_execution_effects_packet_ready: bool,
    pub same_effects_python_rollback_visibility_ready: bool,
    pub no_dual_consumer_or_duplicate_closeout_after_rollback_ready: bool,
    pub storage_artifact_handoff_still_blocked: bool,
    pub restore_partial_prereq_nonclaims_preserved: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct StorageArtifactBlockerReadinessMaterializeRequest {
    #[serde(default)]
    pub blocker_truth_packet: Option<StorageArtifactBlockerTruthPacket>,
    #[serde(default)]
    pub storage_artifact_blocker_audit_ref: String,
    #[serde(default)]
    pub storage_artifact_handoff_current_summary_ref: String,
    #[serde(default)]
    pub restore_artifact_partial_prerequisites_ref: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct StorageArtifactBlockerPacketChecks {
    pub blocker_truth_packet_present: bool,
    pub blocker_truth_packet_field_shape_ready: bool,
    pub repo_facing_blocker_truth_ready: bool,
    pub media_upload_delete_absence_context_ready: bool,
    pub handoff_blocked_context_ready: bool,
    pub restore_partial_prerequisites_context_ready: bool,
    pub audit_refs_bound: bool,
    pub nonclaims_preserved: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct StorageArtifactBlockerStopLine {
    pub storage_artifact_blocker_readiness_truth_ready: bool,
    pub storage_artifact_blocker_packet_ready: bool,
    pub repo_facing_blocker_truth_ready: bool,
    pub media_upload_delete_absence_ready: bool,
    pub storage_artifact_handoff_still_blocked: bool,
    pub restore_artifact_partial_prerequisites_ready: bool,
    pub rust_restore_execution_effects_packet_ready: bool,
    pub same_effects_python_rollback_visibility_ready: bool,
    pub no_dual_consumer_or_duplicate_closeout_after_rollback_ready: bool,
    pub storage_artifact_handoff_ready: bool,
    pub cleanup_handoff_ready: bool,
    pub route_owner_manifest_storage_flip_ready: bool,
    pub storage_approval_verdict_ready: bool,
    pub rollback_discoverability_after_real_handoff_ready: bool,
    pub broad_public_api_cutover_ready: bool,
    pub python_retirement_ready: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct StorageArtifactBlockerReadinessSummary {
    pub summary_kind: String,
    pub blocker_truth_packet: Option<StorageArtifactBlockerTruthPacket>,
    pub required_blocker_packet_fields: Vec<String>,
    pub packet_checks: StorageArtifactBlockerPacketChecks,
    pub non_claims: Vec<String>,
    pub stop_line: StorageArtifactBlockerStopLine,
    pub owner_boundary: String,
    pub materializer_stop_line: String,
    pub conclusion: String,
}

pub fn storage_artifact_blocker_required_fields() -> Vec<String> {
    REQUIRED_BLOCKER_PACKET_FIELDS
        .iter()
        .map(|field| (*field).to_string())
        .collect()
}

pub fn storage_artifact_blocker_non_claims() -> Vec<String> {
    STORAGE_ARTIFACT_BLOCKER_NON_CLAIMS
        .iter()
        .map(|non_claim| (*non_claim).to_string())
        .collect()
}

fn has_evidence(value: &str) -> bool {
    !value.trim().is_empty()
}

fn has_identity_material(value: &str) -> bool {
    value
        .chars()
        .any(|character| character.is_ascii_alphanumeric())
}

fn has_material_evidence(value: &str) -> bool {
    has_evidence(value) && has_identity_material(value)
}

fn nonclaims_preserved(non_claims: &[String]) -> bool {
    STORAGE_ARTIFACT_BLOCKER_NON_CLAIMS
        .iter()
        .all(|required| non_claims.iter().any(|non_claim| non_claim == required))
}

fn repo_facing_blocker_truth_ready(packet: &StorageArtifactBlockerTruthPacket) -> bool {
    packet.phase5_blockers_ready
        && packet.route_owner_manifest_ready
        && packet.readme_ready
        && packet.verification_evidence_ready
}

fn media_upload_delete_absence_context_ready(packet: &StorageArtifactBlockerTruthPacket) -> bool {
    packet.media_upload_delete_absence_ready
}

fn handoff_blocked_context_ready(packet: &StorageArtifactBlockerTruthPacket) -> bool {
    !packet.storage_artifact_handoff_current_ready
        && !packet.all_storage_domains_handoff_ready
        && !packet.handoff_dependency_chain_ready
        && !packet.rollback_discoverability_ready
        && packet.storage_artifact_nonclaims_preserved
        && packet.storage_artifact_handoff_still_blocked
}

fn restore_partial_prerequisites_context_ready(packet: &StorageArtifactBlockerTruthPacket) -> bool {
    packet.restore_artifact_partial_prerequisites_ready
        && packet.rust_restore_execution_effects_packet_ready
        && packet.same_effects_python_rollback_visibility_ready
        && packet.no_dual_consumer_or_duplicate_closeout_after_rollback_ready
        && packet.storage_artifact_handoff_still_blocked
        && packet.restore_partial_prereq_nonclaims_preserved
}

fn blocker_truth_packet_field_shape_ready(
    packet: Option<&StorageArtifactBlockerTruthPacket>,
) -> bool {
    let Some(packet) = packet else {
        return false;
    };

    repo_facing_blocker_truth_ready(packet)
        && media_upload_delete_absence_context_ready(packet)
        && handoff_blocked_context_ready(packet)
        && restore_partial_prerequisites_context_ready(packet)
}

pub fn materialize_storage_artifact_blocker_readiness_summary(
    request: StorageArtifactBlockerReadinessMaterializeRequest,
) -> StorageArtifactBlockerReadinessSummary {
    let non_claims = storage_artifact_blocker_non_claims();
    let blocker_truth_packet_present = request.blocker_truth_packet.is_some();
    let packet = request.blocker_truth_packet.as_ref();
    let nonclaims_preserved = nonclaims_preserved(&non_claims);
    let repo_facing_blocker_truth_ready =
        packet.is_some_and(repo_facing_blocker_truth_ready) && nonclaims_preserved;
    let media_upload_delete_absence_context_ready =
        packet.is_some_and(media_upload_delete_absence_context_ready) && nonclaims_preserved;
    let handoff_blocked_context_ready =
        packet.is_some_and(handoff_blocked_context_ready) && nonclaims_preserved;
    let restore_partial_prerequisites_context_ready =
        packet.is_some_and(restore_partial_prerequisites_context_ready) && nonclaims_preserved;
    let audit_refs_bound =
        restore_artifact_summary_ref_shape_ready(&request.storage_artifact_blocker_audit_ref)
            && restore_artifact_summary_ref_shape_ready(
                &request.storage_artifact_handoff_current_summary_ref,
            )
            && has_material_evidence(&request.restore_artifact_partial_prerequisites_ref)
            && nonclaims_preserved;
    let blocker_truth_packet_field_shape_ready =
        blocker_truth_packet_field_shape_ready(packet) && audit_refs_bound && nonclaims_preserved;
    let storage_artifact_blocker_packet_ready = blocker_truth_packet_field_shape_ready;

    let conclusion = if storage_artifact_blocker_packet_ready {
        "Storage/artifact blocker truth packet is shape-valid and bound to current audit, handoff-current, and restore partial-prerequisite refs, but it is blocker evidence only: storage/artifact handoff, cleanup handoff, manifest flip, external approval, rollback discoverability after real handoff, broad /api cutover, and Python retirement remain false."
    } else if blocker_truth_packet_present {
        "Storage/artifact blocker truth packet is present but blocked by repo-facing truth, media delete-absence readiness, handoff-blocked context, restore partial-prerequisite context, audit refs, or non-claim preservation."
    } else {
        "Storage/artifact blocker readiness is packet-pending; current Rust proof shape is materialized without claiming storage/artifact handoff."
    };

    let packet_for_stop_line = request.blocker_truth_packet.as_ref();
    let media_upload_delete_absence_ready = packet_for_stop_line
        .is_some_and(|packet| packet.media_upload_delete_absence_ready && nonclaims_preserved);
    let restore_artifact_partial_prerequisites_ready = packet_for_stop_line.is_some_and(|packet| {
        packet.restore_artifact_partial_prerequisites_ready && nonclaims_preserved
    });
    let rust_restore_execution_effects_packet_ready = packet_for_stop_line.is_some_and(|packet| {
        packet.rust_restore_execution_effects_packet_ready && nonclaims_preserved
    });
    let same_effects_python_rollback_visibility_ready =
        packet_for_stop_line.is_some_and(|packet| {
            packet.same_effects_python_rollback_visibility_ready && nonclaims_preserved
        });
    let no_dual_consumer_or_duplicate_closeout_after_rollback_ready = packet_for_stop_line
        .is_some_and(|packet| {
            packet.no_dual_consumer_or_duplicate_closeout_after_rollback_ready
                && nonclaims_preserved
        });

    StorageArtifactBlockerReadinessSummary {
        summary_kind: "storage_artifact_blocker_readiness".to_string(),
        blocker_truth_packet: request.blocker_truth_packet,
        required_blocker_packet_fields: storage_artifact_blocker_required_fields(),
        packet_checks: StorageArtifactBlockerPacketChecks {
            blocker_truth_packet_present,
            blocker_truth_packet_field_shape_ready,
            repo_facing_blocker_truth_ready,
            media_upload_delete_absence_context_ready,
            handoff_blocked_context_ready,
            restore_partial_prerequisites_context_ready,
            audit_refs_bound,
            nonclaims_preserved,
        },
        non_claims,
        stop_line: StorageArtifactBlockerStopLine {
            storage_artifact_blocker_readiness_truth_ready: true,
            storage_artifact_blocker_packet_ready,
            repo_facing_blocker_truth_ready,
            media_upload_delete_absence_ready,
            storage_artifact_handoff_still_blocked: handoff_blocked_context_ready,
            restore_artifact_partial_prerequisites_ready,
            rust_restore_execution_effects_packet_ready,
            same_effects_python_rollback_visibility_ready,
            no_dual_consumer_or_duplicate_closeout_after_rollback_ready,
            storage_artifact_handoff_ready: false,
            cleanup_handoff_ready: false,
            route_owner_manifest_storage_flip_ready: false,
            storage_approval_verdict_ready: false,
            rollback_discoverability_after_real_handoff_ready: false,
            broad_public_api_cutover_ready: false,
            python_retirement_ready: false,
        },
        owner_boundary: "Storage/artifact blocker readiness remains below storage/artifact handoff, cleanup handoff, route-owner manifest storage flip, external approval, and Python retirement authority".to_string(),
        materializer_stop_line: STORAGE_ARTIFACT_BLOCKER_READINESS_STOP_LINE.to_string(),
        conclusion: conclusion.to_string(),
    }
}

#[cfg(test)]
mod tests {
    use super::{
        STORAGE_ARTIFACT_BLOCKER_READINESS_STOP_LINE,
        StorageArtifactBlockerReadinessMaterializeRequest, StorageArtifactBlockerTruthPacket,
        materialize_storage_artifact_blocker_readiness_summary,
    };

    fn current_blocker_packet() -> StorageArtifactBlockerTruthPacket {
        StorageArtifactBlockerTruthPacket {
            phase5_blockers_ready: true,
            route_owner_manifest_ready: true,
            readme_ready: true,
            verification_evidence_ready: true,
            media_upload_delete_absence_ready: true,
            storage_artifact_handoff_current_ready: false,
            all_storage_domains_handoff_ready: false,
            handoff_dependency_chain_ready: false,
            rollback_discoverability_ready: false,
            storage_artifact_nonclaims_preserved: true,
            restore_artifact_partial_prerequisites_ready: true,
            rust_restore_execution_effects_packet_ready: true,
            same_effects_python_rollback_visibility_ready: true,
            no_dual_consumer_or_duplicate_closeout_after_rollback_ready: true,
            storage_artifact_handoff_still_blocked: true,
            restore_partial_prereq_nonclaims_preserved: true,
        }
    }

    fn blocker_request(
        packet: Option<StorageArtifactBlockerTruthPacket>,
    ) -> StorageArtifactBlockerReadinessMaterializeRequest {
        StorageArtifactBlockerReadinessMaterializeRequest {
            blocker_truth_packet: packet,
            storage_artifact_blocker_audit_ref:
                ".omx/artifacts/storage-artifact-after-repo-target-rust-probe-audit-20260608/summary.json"
                    .to_string(),
            storage_artifact_handoff_current_summary_ref:
                ".omx/artifacts/storage-artifact-handoff-current/summary.json".to_string(),
            restore_artifact_partial_prerequisites_ref:
                ".omx/artifacts/storage-artifact-handoff-matrix-current-restore-prereqs/storage-artifact-handoff-matrix-truth-summary.json"
                    .to_string(),
        }
    }

    #[test]
    fn materializes_pending_storage_artifact_blocker_shape_without_handoff_claims() {
        let summary = materialize_storage_artifact_blocker_readiness_summary(
            StorageArtifactBlockerReadinessMaterializeRequest {
                blocker_truth_packet: None,
                storage_artifact_blocker_audit_ref: String::new(),
                storage_artifact_handoff_current_summary_ref: String::new(),
                restore_artifact_partial_prerequisites_ref: String::new(),
            },
        );

        assert_eq!(summary.summary_kind, "storage_artifact_blocker_readiness");
        assert!(
            summary
                .stop_line
                .storage_artifact_blocker_readiness_truth_ready
        );
        assert!(!summary.stop_line.storage_artifact_blocker_packet_ready);
        assert!(!summary.stop_line.repo_facing_blocker_truth_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.cleanup_handoff_ready);
        assert!(!summary.stop_line.route_owner_manifest_storage_flip_ready);
        assert!(!summary.stop_line.storage_approval_verdict_ready);
        assert!(
            !summary
                .stop_line
                .rollback_discoverability_after_real_handoff_ready
        );
        assert!(!summary.stop_line.broad_public_api_cutover_ready);
        assert!(!summary.stop_line.python_retirement_ready);
        assert_eq!(
            summary.materializer_stop_line,
            STORAGE_ARTIFACT_BLOCKER_READINESS_STOP_LINE
        );
    }

    #[test]
    fn current_blocker_packet_ready_stays_below_owner_transfer_gates() {
        let summary = materialize_storage_artifact_blocker_readiness_summary(blocker_request(
            Some(current_blocker_packet()),
        ));

        assert!(summary.packet_checks.blocker_truth_packet_field_shape_ready);
        assert!(summary.packet_checks.repo_facing_blocker_truth_ready);
        assert!(
            summary
                .packet_checks
                .media_upload_delete_absence_context_ready
        );
        assert!(summary.packet_checks.handoff_blocked_context_ready);
        assert!(
            summary
                .packet_checks
                .restore_partial_prerequisites_context_ready
        );
        assert!(summary.packet_checks.audit_refs_bound);
        assert!(summary.stop_line.storage_artifact_blocker_packet_ready);
        assert!(summary.stop_line.media_upload_delete_absence_ready);
        assert!(summary.stop_line.storage_artifact_handoff_still_blocked);
        assert!(
            summary
                .stop_line
                .restore_artifact_partial_prerequisites_ready
        );
        assert!(
            summary
                .stop_line
                .rust_restore_execution_effects_packet_ready
        );
        assert!(
            summary
                .stop_line
                .same_effects_python_rollback_visibility_ready
        );
        assert!(
            summary
                .stop_line
                .no_dual_consumer_or_duplicate_closeout_after_rollback_ready
        );
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.cleanup_handoff_ready);
        assert!(!summary.stop_line.route_owner_manifest_storage_flip_ready);
        assert!(!summary.stop_line.storage_approval_verdict_ready);
        assert!(
            !summary
                .stop_line
                .rollback_discoverability_after_real_handoff_ready
        );
        assert!(!summary.stop_line.broad_public_api_cutover_ready);
        assert!(!summary.stop_line.python_retirement_ready);
        assert!(summary.conclusion.contains("blocker evidence only"));
    }

    #[test]
    fn rejects_separator_only_audit_refs_as_hollow_evidence() {
        let mut request = blocker_request(Some(current_blocker_packet()));
        request.storage_artifact_blocker_audit_ref = "///".to_string();
        request.storage_artifact_handoff_current_summary_ref = "---".to_string();
        request.restore_artifact_partial_prerequisites_ref = " :: ".to_string();

        let summary = materialize_storage_artifact_blocker_readiness_summary(request);

        assert!(!summary.packet_checks.audit_refs_bound);
        assert!(summary.packet_checks.repo_facing_blocker_truth_ready);
        assert!(summary.packet_checks.handoff_blocked_context_ready);
        assert!(
            summary
                .packet_checks
                .restore_partial_prerequisites_context_ready
        );
        assert!(!summary.packet_checks.blocker_truth_packet_field_shape_ready);
        assert!(!summary.stop_line.storage_artifact_blocker_packet_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.cleanup_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn rejects_docs_path_current_summary_refs_as_blocker_evidence() {
        let mut request = blocker_request(Some(current_blocker_packet()));
        request.storage_artifact_blocker_audit_ref =
            "docs/backend-rust/storage-artifact-blocker-summary.md".to_string();
        request.storage_artifact_handoff_current_summary_ref =
            "docs/backend-rust/storage-artifact-handoff-current.md".to_string();

        let summary = materialize_storage_artifact_blocker_readiness_summary(request);

        assert!(!summary.packet_checks.audit_refs_bound);
        assert!(summary.packet_checks.repo_facing_blocker_truth_ready);
        assert!(summary.packet_checks.handoff_blocked_context_ready);
        assert!(
            summary
                .packet_checks
                .restore_partial_prerequisites_context_ready
        );
        assert!(!summary.packet_checks.blocker_truth_packet_field_shape_ready);
        assert!(!summary.stop_line.storage_artifact_blocker_packet_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.cleanup_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn packet_rejects_drift_into_storage_handoff_ready() {
        let mut packet = current_blocker_packet();
        packet.storage_artifact_handoff_current_ready = true;
        packet.all_storage_domains_handoff_ready = true;
        packet.handoff_dependency_chain_ready = true;
        packet.rollback_discoverability_ready = true;

        let summary =
            materialize_storage_artifact_blocker_readiness_summary(blocker_request(Some(packet)));

        assert!(!summary.packet_checks.handoff_blocked_context_ready);
        assert!(!summary.packet_checks.blocker_truth_packet_field_shape_ready);
        assert!(!summary.stop_line.storage_artifact_blocker_packet_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn packet_requires_media_upload_delete_absence_context() {
        let mut packet = current_blocker_packet();
        packet.media_upload_delete_absence_ready = false;

        let summary =
            materialize_storage_artifact_blocker_readiness_summary(blocker_request(Some(packet)));

        assert!(
            !summary
                .packet_checks
                .media_upload_delete_absence_context_ready
        );
        assert!(summary.packet_checks.repo_facing_blocker_truth_ready);
        assert!(summary.packet_checks.handoff_blocked_context_ready);
        assert!(
            summary
                .packet_checks
                .restore_partial_prerequisites_context_ready
        );
        assert!(!summary.packet_checks.blocker_truth_packet_field_shape_ready);
        assert!(!summary.stop_line.storage_artifact_blocker_packet_ready);
        assert!(!summary.stop_line.media_upload_delete_absence_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn packet_requires_partial_restore_nonclaims() {
        let mut packet = current_blocker_packet();
        packet.restore_partial_prereq_nonclaims_preserved = false;

        let summary =
            materialize_storage_artifact_blocker_readiness_summary(blocker_request(Some(packet)));

        assert!(
            !summary
                .packet_checks
                .restore_partial_prerequisites_context_ready
        );
        assert!(!summary.packet_checks.blocker_truth_packet_field_shape_ready);
        assert!(!summary.stop_line.storage_artifact_blocker_packet_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
    }
}
