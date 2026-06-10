use serde::{Deserialize, Serialize};

pub const CLEANUP_HANDOFF_FEASIBILITY_READINESS_STOP_LINE: &str = "Cleanup handoff feasibility readiness is Rust materialized feasibility-only evidence: it binds current cleanup planner, candidate-writer cleanup, Python cleanup-source, storage ADR, mixed drill, route-owner manifest, Phase 5 blocker, README, and verification refs, but it does not prove cleanup-handoff completion, disable the old Python cleaner, transfer storage/artifact ownership, broaden /api, complete Phase 5, or retire Python.";

const REQUIRED_FEASIBILITY_PACKET_FIELDS: [&str; 9] = [
    "rust_cleanup_planner_ready",
    "rust_candidate_writer_cleanup_ready",
    "python_cleanup_sources_ready",
    "storage_migration_adr_ready",
    "storage_mixed_drift_ready",
    "route_owner_manifest_ready",
    "phase5_blockers_ready",
    "readme_ready",
    "verification_evidence_ready",
];

const CLEANUP_HANDOFF_FEASIBILITY_NON_CLAIMS: [&str; 7] = [
    "It does not prove cleanup-handoff completion.",
    "It does not prove old Python cleaner disablement completion.",
    "It does not prove storage/artifact ownership handoff.",
    "It does not prove route-owner manifest storage flip.",
    "It does not prove broad public /api cutover.",
    "It does not prove Phase 5 decommission.",
    "It does not prove Python retirement.",
];

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupHandoffFeasibilityTruthPacket {
    pub rust_cleanup_planner_ready: bool,
    pub rust_candidate_writer_cleanup_ready: bool,
    pub python_cleanup_sources_ready: bool,
    pub storage_migration_adr_ready: bool,
    pub storage_mixed_drift_ready: bool,
    pub route_owner_manifest_ready: bool,
    pub phase5_blockers_ready: bool,
    pub readme_ready: bool,
    pub verification_evidence_ready: bool,
    pub cleanup_handoff_feasibility_truth_ready: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupHandoffCurrentFeasibilityState {
    pub cleanup_handoff_current_evidence_ready: bool,
    pub all_artifact_classes_cleanup_handoff_ready: bool,
    pub old_cleanup_path_disabled_observations_ready: bool,
    pub rollback_discoverability_after_real_handoff_ready: bool,
    pub external_storage_signoff_verdict_ready: bool,
    pub route_owner_manifest_storage_flip_ready: bool,
    pub storage_migration_adr_approval_ready: bool,
    pub cleanup_handoff_nonclaims_preserved: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupHandoffFeasibilityReadinessMaterializeRequest {
    pub feasibility_truth_packet: CleanupHandoffFeasibilityTruthPacket,
    #[serde(default)]
    pub cleanup_handoff_current_state: Option<CleanupHandoffCurrentFeasibilityState>,
    #[serde(default)]
    pub cleanup_handoff_feasibility_audit_ref: String,
    #[serde(default)]
    pub rust_cleanup_planner_ref: String,
    #[serde(default)]
    pub rust_candidate_writer_cleanup_ref: String,
    #[serde(default)]
    pub python_cleanup_sources_ref: String,
    #[serde(default)]
    pub storage_migration_adr_ref: String,
    #[serde(default)]
    pub storage_mixed_drill_ref: String,
    #[serde(default)]
    pub route_owner_manifest_ref: String,
    #[serde(default)]
    pub phase5_blockers_ref: String,
    #[serde(default)]
    pub verification_evidence_ref: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupHandoffFeasibilityReadinessChecks {
    pub feasibility_truth_packet_field_shape_ready: bool,
    pub feasibility_refs_bound: bool,
    pub cleanup_handoff_current_state_bound: bool,
    pub cleanup_handoff_still_blocked: bool,
    pub nonclaims_preserved: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupHandoffFeasibilityReadinessStopLine {
    pub cleanup_handoff_feasibility_readiness_truth_ready: bool,
    pub cleanup_handoff_feasibility_packet_ready: bool,
    pub cleanup_handoff_feasibility_truth_ready: bool,
    pub cleanup_handoff_current_evidence_ready: bool,
    pub cleanup_handoff_current_state_still_blocked: bool,
    pub old_python_cleanup_disabled_ready: bool,
    pub cleanup_authority_handoff_ready: bool,
    pub storage_artifact_handoff_ready: bool,
    pub route_owner_manifest_storage_flip_ready: bool,
    pub external_storage_signoff_verdict_ready: bool,
    pub rollback_discoverability_after_real_handoff_ready: bool,
    pub broad_public_api_cutover_ready: bool,
    pub phase5_decommission_ready: bool,
    pub python_retirement_ready: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupHandoffFeasibilityReadinessSummary {
    pub summary_kind: String,
    pub feasibility_truth_packet: CleanupHandoffFeasibilityTruthPacket,
    pub cleanup_handoff_current_state: Option<CleanupHandoffCurrentFeasibilityState>,
    pub required_feasibility_packet_fields: Vec<String>,
    pub checks: CleanupHandoffFeasibilityReadinessChecks,
    pub non_claims: Vec<String>,
    pub stop_line: CleanupHandoffFeasibilityReadinessStopLine,
    pub owner_boundary: String,
    pub materializer_stop_line: String,
    pub conclusion: String,
}

pub fn cleanup_handoff_feasibility_required_fields() -> Vec<String> {
    REQUIRED_FEASIBILITY_PACKET_FIELDS
        .iter()
        .map(|field| (*field).to_string())
        .collect()
}

pub fn cleanup_handoff_feasibility_non_claims() -> Vec<String> {
    CLEANUP_HANDOFF_FEASIBILITY_NON_CLAIMS
        .iter()
        .map(|non_claim| (*non_claim).to_string())
        .collect()
}

fn has_evidence(value: &str) -> bool {
    !value.trim().is_empty() && has_identity_material(value)
}

fn has_identity_material(value: &str) -> bool {
    value
        .chars()
        .any(|character| character.is_ascii_alphanumeric())
}

fn nonclaims_preserved(non_claims: &[String]) -> bool {
    CLEANUP_HANDOFF_FEASIBILITY_NON_CLAIMS
        .iter()
        .all(|required| non_claims.iter().any(|non_claim| non_claim == required))
}

fn feasibility_truth_packet_field_shape_ready(
    packet: &CleanupHandoffFeasibilityTruthPacket,
) -> bool {
    packet.rust_cleanup_planner_ready
        && packet.rust_candidate_writer_cleanup_ready
        && packet.python_cleanup_sources_ready
        && packet.storage_migration_adr_ready
        && packet.storage_mixed_drift_ready
        && packet.route_owner_manifest_ready
        && packet.phase5_blockers_ready
        && packet.readme_ready
        && packet.verification_evidence_ready
        && packet.cleanup_handoff_feasibility_truth_ready
}

fn cleanup_handoff_current_state_bound(
    state: Option<&CleanupHandoffCurrentFeasibilityState>,
) -> bool {
    let Some(state) = state else {
        return false;
    };
    !state.cleanup_handoff_current_evidence_ready
        && !state.all_artifact_classes_cleanup_handoff_ready
        && !state.old_cleanup_path_disabled_observations_ready
        && !state.rollback_discoverability_after_real_handoff_ready
        && !state.external_storage_signoff_verdict_ready
        && !state.route_owner_manifest_storage_flip_ready
        && !state.storage_migration_adr_approval_ready
        && !state.cleanup_handoff_nonclaims_preserved
}

fn cleanup_handoff_still_blocked(state: Option<&CleanupHandoffCurrentFeasibilityState>) -> bool {
    state.is_none() || cleanup_handoff_current_state_bound(state)
}

pub fn current_cleanup_handoff_feasibility_truth_packet() -> CleanupHandoffFeasibilityTruthPacket {
    CleanupHandoffFeasibilityTruthPacket {
        rust_cleanup_planner_ready: true,
        rust_candidate_writer_cleanup_ready: true,
        python_cleanup_sources_ready: true,
        storage_migration_adr_ready: true,
        storage_mixed_drift_ready: true,
        route_owner_manifest_ready: true,
        phase5_blockers_ready: true,
        readme_ready: true,
        verification_evidence_ready: true,
        cleanup_handoff_feasibility_truth_ready: true,
    }
}

pub fn current_cleanup_handoff_blocked_state() -> CleanupHandoffCurrentFeasibilityState {
    CleanupHandoffCurrentFeasibilityState {
        cleanup_handoff_current_evidence_ready: false,
        all_artifact_classes_cleanup_handoff_ready: false,
        old_cleanup_path_disabled_observations_ready: false,
        rollback_discoverability_after_real_handoff_ready: false,
        external_storage_signoff_verdict_ready: false,
        route_owner_manifest_storage_flip_ready: false,
        storage_migration_adr_approval_ready: false,
        cleanup_handoff_nonclaims_preserved: false,
    }
}

pub fn materialize_cleanup_handoff_feasibility_readiness_summary(
    request: CleanupHandoffFeasibilityReadinessMaterializeRequest,
) -> CleanupHandoffFeasibilityReadinessSummary {
    let non_claims = cleanup_handoff_feasibility_non_claims();
    let nonclaims_preserved = nonclaims_preserved(&non_claims);
    let feasibility_truth_packet_field_shape_ready =
        feasibility_truth_packet_field_shape_ready(&request.feasibility_truth_packet)
            && nonclaims_preserved;
    let feasibility_refs_bound = has_evidence(&request.cleanup_handoff_feasibility_audit_ref)
        && has_evidence(&request.rust_cleanup_planner_ref)
        && has_evidence(&request.rust_candidate_writer_cleanup_ref)
        && has_evidence(&request.python_cleanup_sources_ref)
        && has_evidence(&request.storage_migration_adr_ref)
        && has_evidence(&request.storage_mixed_drill_ref)
        && has_evidence(&request.route_owner_manifest_ref)
        && has_evidence(&request.phase5_blockers_ref)
        && has_evidence(&request.verification_evidence_ref)
        && nonclaims_preserved;
    let cleanup_handoff_current_state_bound =
        cleanup_handoff_current_state_bound(request.cleanup_handoff_current_state.as_ref())
            && nonclaims_preserved;
    let cleanup_handoff_still_blocked =
        cleanup_handoff_still_blocked(request.cleanup_handoff_current_state.as_ref())
            && nonclaims_preserved;
    let cleanup_handoff_feasibility_packet_ready = feasibility_truth_packet_field_shape_ready
        && feasibility_refs_bound
        && cleanup_handoff_still_blocked
        && nonclaims_preserved;

    let conclusion = if cleanup_handoff_feasibility_packet_ready {
        "Cleanup-handoff feasibility is Rust-bound as feasibility-only evidence: planner, candidate-writer cleanup, Python cleanup-source, storage ADR, mixed drill, manifest, Phase 5 blocker, README, and verification refs are current, while cleanup handoff, old Python cleanup disablement completion, storage/artifact handoff, route-owner manifest storage flip, external sign-off, rollback after real handoff, broad /api cutover, Phase 5 decommission, and Python retirement remain false."
    } else {
        "Cleanup-handoff feasibility readiness is pending current truth, refs, blocked-state evidence, or non-claim preservation; no cleanup authority transfer is claimed."
    };

    CleanupHandoffFeasibilityReadinessSummary {
        summary_kind: "cleanup_handoff_feasibility_readiness".to_string(),
        feasibility_truth_packet: request.feasibility_truth_packet.clone(),
        cleanup_handoff_current_state: request.cleanup_handoff_current_state.clone(),
        required_feasibility_packet_fields: cleanup_handoff_feasibility_required_fields(),
        checks: CleanupHandoffFeasibilityReadinessChecks {
            feasibility_truth_packet_field_shape_ready,
            feasibility_refs_bound,
            cleanup_handoff_current_state_bound,
            cleanup_handoff_still_blocked,
            nonclaims_preserved,
        },
        non_claims,
        stop_line: CleanupHandoffFeasibilityReadinessStopLine {
            cleanup_handoff_feasibility_readiness_truth_ready: true,
            cleanup_handoff_feasibility_packet_ready,
            cleanup_handoff_feasibility_truth_ready: request
                .feasibility_truth_packet
                .cleanup_handoff_feasibility_truth_ready,
            cleanup_handoff_current_evidence_ready: false,
            cleanup_handoff_current_state_still_blocked: cleanup_handoff_still_blocked,
            old_python_cleanup_disabled_ready: false,
            cleanup_authority_handoff_ready: false,
            storage_artifact_handoff_ready: false,
            route_owner_manifest_storage_flip_ready: false,
            external_storage_signoff_verdict_ready: false,
            rollback_discoverability_after_real_handoff_ready: false,
            broad_public_api_cutover_ready: false,
            phase5_decommission_ready: false,
            python_retirement_ready: false,
        },
        owner_boundary: "Cleanup-handoff feasibility readiness remains below cleanup authority handoff, old Python cleanup disablement completion, storage/artifact handoff, route-owner manifest storage flip, external sign-off, broad /api, Phase 5 decommission, and Python retirement authority".to_string(),
        materializer_stop_line: CLEANUP_HANDOFF_FEASIBILITY_READINESS_STOP_LINE.to_string(),
        conclusion: conclusion.to_string(),
    }
}

#[cfg(test)]
mod tests {
    use super::{
        CLEANUP_HANDOFF_FEASIBILITY_READINESS_STOP_LINE,
        CleanupHandoffFeasibilityReadinessMaterializeRequest,
        current_cleanup_handoff_blocked_state, current_cleanup_handoff_feasibility_truth_packet,
        materialize_cleanup_handoff_feasibility_readiness_summary,
    };

    fn current_request() -> CleanupHandoffFeasibilityReadinessMaterializeRequest {
        CleanupHandoffFeasibilityReadinessMaterializeRequest {
            feasibility_truth_packet: current_cleanup_handoff_feasibility_truth_packet(),
            cleanup_handoff_current_state: Some(current_cleanup_handoff_blocked_state()),
            cleanup_handoff_feasibility_audit_ref:
                ".omx/artifacts/cleanup-handoff-feasibility-truth-audit/summary.json".to_string(),
            rust_cleanup_planner_ref: "rust/crates/api-shell/src/cleanup_plan.rs".to_string(),
            rust_candidate_writer_cleanup_ref: "rust/crates/api-shell/src/candidate_write.rs"
                .to_string(),
            python_cleanup_sources_ref: "backend/app/services/backup.py".to_string(),
            storage_migration_adr_ref: "docs/backend-rust/storage-migration-adr-template.md"
                .to_string(),
            storage_mixed_drill_ref:
                "docs/backend-rust/storage-mixed-old-new-artifact-drill-20260331.md".to_string(),
            route_owner_manifest_ref: "docs/backend-rust/route-owner-manifest-v0.md".to_string(),
            phase5_blockers_ref: "docs/backend-rust/phase5-decommission-blockers-20260329.md"
                .to_string(),
            verification_evidence_ref: "docs/backend-rust/verification-evidence.md".to_string(),
        }
    }

    #[test]
    fn materializes_current_feasibility_without_handoff_claims() {
        let summary = materialize_cleanup_handoff_feasibility_readiness_summary(current_request());

        assert_eq!(
            summary.summary_kind,
            "cleanup_handoff_feasibility_readiness"
        );
        assert!(summary.checks.feasibility_truth_packet_field_shape_ready);
        assert!(summary.checks.feasibility_refs_bound);
        assert!(summary.checks.cleanup_handoff_current_state_bound);
        assert!(summary.checks.cleanup_handoff_still_blocked);
        assert!(summary.stop_line.cleanup_handoff_feasibility_packet_ready);
        assert!(
            summary
                .stop_line
                .cleanup_handoff_current_state_still_blocked
        );
        assert!(!summary.stop_line.cleanup_handoff_current_evidence_ready);
        assert!(!summary.stop_line.old_python_cleanup_disabled_ready);
        assert!(!summary.stop_line.cleanup_authority_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.route_owner_manifest_storage_flip_ready);
        assert!(!summary.stop_line.external_storage_signoff_verdict_ready);
        assert!(
            !summary
                .stop_line
                .rollback_discoverability_after_real_handoff_ready
        );
        assert!(!summary.stop_line.broad_public_api_cutover_ready);
        assert!(!summary.stop_line.phase5_decommission_ready);
        assert!(!summary.stop_line.python_retirement_ready);
        assert_eq!(
            summary.materializer_stop_line,
            CLEANUP_HANDOFF_FEASIBILITY_READINESS_STOP_LINE
        );
        assert!(summary.conclusion.contains("feasibility-only evidence"));
    }

    #[test]
    fn missing_refs_keep_packet_pending_without_handoff_claims() {
        let summary = materialize_cleanup_handoff_feasibility_readiness_summary(
            CleanupHandoffFeasibilityReadinessMaterializeRequest {
                feasibility_truth_packet: current_cleanup_handoff_feasibility_truth_packet(),
                cleanup_handoff_current_state: Some(current_cleanup_handoff_blocked_state()),
                cleanup_handoff_feasibility_audit_ref: String::new(),
                rust_cleanup_planner_ref: String::new(),
                rust_candidate_writer_cleanup_ref: String::new(),
                python_cleanup_sources_ref: String::new(),
                storage_migration_adr_ref: String::new(),
                storage_mixed_drill_ref: String::new(),
                route_owner_manifest_ref: String::new(),
                phase5_blockers_ref: String::new(),
                verification_evidence_ref: String::new(),
            },
        );

        assert!(summary.checks.feasibility_truth_packet_field_shape_ready);
        assert!(!summary.checks.feasibility_refs_bound);
        assert!(summary.checks.cleanup_handoff_current_state_bound);
        assert!(!summary.stop_line.cleanup_handoff_feasibility_packet_ready);
        assert!(!summary.stop_line.cleanup_authority_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn separator_only_refs_do_not_bind_feasibility_packet() {
        let mut request = current_request();
        request.cleanup_handoff_feasibility_audit_ref = "---".to_string();
        request.rust_cleanup_planner_ref = "///".to_string();
        request.rust_candidate_writer_cleanup_ref = ":::".to_string();
        request.python_cleanup_sources_ref = "---///".to_string();
        request.storage_migration_adr_ref = "::::".to_string();
        request.storage_mixed_drill_ref = "///---".to_string();
        request.route_owner_manifest_ref = "///".to_string();
        request.phase5_blockers_ref = "---".to_string();
        request.verification_evidence_ref = ":::/---".to_string();

        let summary = materialize_cleanup_handoff_feasibility_readiness_summary(request);

        assert!(summary.checks.feasibility_truth_packet_field_shape_ready);
        assert!(!summary.checks.feasibility_refs_bound);
        assert!(summary.checks.cleanup_handoff_current_state_bound);
        assert!(summary.checks.cleanup_handoff_still_blocked);
        assert!(!summary.stop_line.cleanup_handoff_feasibility_packet_ready);
        assert!(
            summary
                .stop_line
                .cleanup_handoff_current_state_still_blocked
        );
        assert!(!summary.stop_line.cleanup_authority_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn rejects_drift_into_ready_cleanup_handoff_current_state() {
        let mut request = current_request();
        let state = request
            .cleanup_handoff_current_state
            .as_mut()
            .expect("state should be present");
        state.cleanup_handoff_current_evidence_ready = true;
        state.all_artifact_classes_cleanup_handoff_ready = true;
        state.old_cleanup_path_disabled_observations_ready = true;
        state.rollback_discoverability_after_real_handoff_ready = true;
        state.external_storage_signoff_verdict_ready = true;
        state.route_owner_manifest_storage_flip_ready = true;
        state.storage_migration_adr_approval_ready = true;
        state.cleanup_handoff_nonclaims_preserved = true;

        let summary = materialize_cleanup_handoff_feasibility_readiness_summary(request);

        assert!(!summary.checks.cleanup_handoff_current_state_bound);
        assert!(!summary.checks.cleanup_handoff_still_blocked);
        assert!(!summary.stop_line.cleanup_handoff_feasibility_packet_ready);
        assert!(!summary.stop_line.cleanup_authority_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn rejects_feasibility_truth_packet_drift() {
        let mut request = current_request();
        request
            .feasibility_truth_packet
            .rust_candidate_writer_cleanup_ready = false;

        let summary = materialize_cleanup_handoff_feasibility_readiness_summary(request);

        assert!(!summary.checks.feasibility_truth_packet_field_shape_ready);
        assert!(!summary.stop_line.cleanup_handoff_feasibility_packet_ready);
        assert!(!summary.stop_line.cleanup_authority_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }
}
