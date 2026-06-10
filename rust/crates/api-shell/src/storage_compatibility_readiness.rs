use serde::{Deserialize, Serialize};

pub const STORAGE_COMPATIBILITY_READINESS_STOP_LINE: &str = "Storage compatibility readiness is Rust materialized compatibility-only evidence: it binds mixed old/new artifact drill, Python rollback visibility, Python cleanup boundary, and current storage compatibility dependency refs, but it does not transfer storage/artifact ownership, prove cleanup handoff, approve external storage sign-off, flip route-owner manifest storage owner, broaden /api, complete Phase 5, or retire Python.";

const REQUIRED_STOP_LINE_FIELDS: [&str; 4] = [
    "storage_mixed_drill_ready",
    "storage_migration_adr_ready",
    "route_owner_approval_packet_ready",
    "storage_compatibility_truth_ready",
];

const STORAGE_COMPATIBILITY_NON_CLAIMS: [&str; 7] = [
    "It does not prove storage/artifact ownership handoff.",
    "It does not prove cleanup-handoff proof.",
    "It does not prove external storage sign-off.",
    "It does not prove route-owner manifest storage flip.",
    "It does not prove broad public /api cutover.",
    "It does not prove Phase 5 decommission.",
    "It does not prove Python retirement.",
];

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct StorageCompatibilityTruthStopLine {
    pub storage_mixed_drill_ready: bool,
    pub storage_migration_adr_ready: bool,
    pub route_owner_approval_packet_ready: bool,
    pub storage_compatibility_truth_ready: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct StorageCompatibilityReadinessMaterializeRequest {
    pub truth_stop_line: StorageCompatibilityTruthStopLine,
    #[serde(default)]
    pub mixed_artifact_drill_ref: String,
    #[serde(default)]
    pub python_rollback_visibility_ref: String,
    #[serde(default)]
    pub python_cleanup_boundary_ref: String,
    #[serde(default)]
    pub storage_compatibility_audit_ref: String,
    #[serde(default)]
    pub storage_migration_adr_ref: String,
    #[serde(default)]
    pub route_owner_approval_packet_ref: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct StorageCompatibilityReadinessChecks {
    pub truth_stop_line_field_shape_ready: bool,
    pub mixed_artifact_drill_bound: bool,
    pub python_rollback_visibility_bound: bool,
    pub python_cleanup_boundary_bound: bool,
    pub storage_compatibility_dependency_chain_bound: bool,
    pub nonclaims_preserved: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct StorageCompatibilityReadyRef {
    pub ready: bool,
    pub evidence_ref: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct StorageCompatibilityCleanupBoundaryRef {
    pub ready: bool,
    pub evidence_ref: String,
    pub cleanup_owner: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct StorageCompatibilityReadinessStopLine {
    pub storage_compatibility_readiness_truth_ready: bool,
    pub storage_compatibility_current_ready: bool,
    pub storage_mixed_drill_ready: bool,
    pub storage_migration_adr_ready: bool,
    pub route_owner_approval_packet_ready: bool,
    pub storage_compatibility_truth_ready: bool,
    pub python_rollback_visibility_current_ready: bool,
    pub python_cleanup_boundary_current_ready: bool,
    pub storage_artifact_handoff_ready: bool,
    pub cleanup_handoff_ready: bool,
    pub external_storage_signoff_verdict_ready: bool,
    pub route_owner_manifest_storage_flip_ready: bool,
    pub broad_public_api_cutover_ready: bool,
    pub phase5_decommission_ready: bool,
    pub python_retirement_ready: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct StorageCompatibilityReadinessSummary {
    pub summary_kind: String,
    pub truth_stop_line: StorageCompatibilityTruthStopLine,
    pub required_stop_line_fields: Vec<String>,
    pub checks: StorageCompatibilityReadinessChecks,
    pub mixed_artifact_drill: StorageCompatibilityReadyRef,
    pub python_rollback_visibility: StorageCompatibilityReadyRef,
    pub python_cleanup_boundary: StorageCompatibilityCleanupBoundaryRef,
    pub non_claims: Vec<String>,
    pub stop_line: StorageCompatibilityReadinessStopLine,
    pub owner_boundary: String,
    pub materializer_stop_line: String,
    pub conclusion: String,
}

pub fn storage_compatibility_required_stop_line_fields() -> Vec<String> {
    REQUIRED_STOP_LINE_FIELDS
        .iter()
        .map(|field| (*field).to_string())
        .collect()
}

pub fn storage_compatibility_non_claims() -> Vec<String> {
    STORAGE_COMPATIBILITY_NON_CLAIMS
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

fn ready_ref(ready: bool, evidence_ref: String) -> StorageCompatibilityReadyRef {
    StorageCompatibilityReadyRef {
        ready,
        evidence_ref: if ready { evidence_ref } else { String::new() },
    }
}

fn cleanup_boundary_ref(
    ready: bool,
    evidence_ref: String,
) -> StorageCompatibilityCleanupBoundaryRef {
    StorageCompatibilityCleanupBoundaryRef {
        ready,
        evidence_ref: if ready { evidence_ref } else { String::new() },
        cleanup_owner: if ready {
            "Python".to_string()
        } else {
            String::new()
        },
    }
}

fn truth_stop_line_field_shape_ready(stop_line: &StorageCompatibilityTruthStopLine) -> bool {
    stop_line.storage_mixed_drill_ready
        && stop_line.storage_migration_adr_ready
        && stop_line.route_owner_approval_packet_ready
        && stop_line.storage_compatibility_truth_ready
}

fn nonclaims_preserved(non_claims: &[String]) -> bool {
    STORAGE_COMPATIBILITY_NON_CLAIMS
        .iter()
        .all(|required| non_claims.iter().any(|non_claim| non_claim == required))
}

pub fn current_storage_compatibility_truth_stop_line() -> StorageCompatibilityTruthStopLine {
    StorageCompatibilityTruthStopLine {
        storage_mixed_drill_ready: true,
        storage_migration_adr_ready: true,
        route_owner_approval_packet_ready: true,
        storage_compatibility_truth_ready: true,
    }
}

pub fn materialize_storage_compatibility_readiness_summary(
    request: StorageCompatibilityReadinessMaterializeRequest,
) -> StorageCompatibilityReadinessSummary {
    let non_claims = storage_compatibility_non_claims();
    let nonclaims_preserved = nonclaims_preserved(&non_claims);
    let truth_stop_line_field_shape_ready =
        truth_stop_line_field_shape_ready(&request.truth_stop_line) && nonclaims_preserved;
    let mixed_artifact_drill_bound = request.truth_stop_line.storage_mixed_drill_ready
        && has_evidence(&request.mixed_artifact_drill_ref)
        && nonclaims_preserved;
    let python_rollback_visibility_bound = request.truth_stop_line.storage_mixed_drill_ready
        && has_evidence(&request.python_rollback_visibility_ref)
        && nonclaims_preserved;
    let python_cleanup_boundary_bound = request.truth_stop_line.storage_mixed_drill_ready
        && request.truth_stop_line.storage_migration_adr_ready
        && request.truth_stop_line.route_owner_approval_packet_ready
        && has_evidence(&request.python_cleanup_boundary_ref)
        && nonclaims_preserved;
    let storage_compatibility_dependency_chain_bound = truth_stop_line_field_shape_ready
        && has_evidence(&request.storage_compatibility_audit_ref)
        && has_evidence(&request.storage_migration_adr_ref)
        && has_evidence(&request.route_owner_approval_packet_ref)
        && nonclaims_preserved;
    let storage_compatibility_current_ready = truth_stop_line_field_shape_ready
        && mixed_artifact_drill_bound
        && python_rollback_visibility_bound
        && python_cleanup_boundary_bound
        && storage_compatibility_dependency_chain_bound
        && nonclaims_preserved;

    let conclusion = if storage_compatibility_current_ready {
        "Storage compatibility current evidence is Rust-bound as compatibility-only support: mixed old/new artifact drill, Python rollback visibility, and Python cleanup boundary are current, but storage/artifact handoff, cleanup handoff, external sign-off, route-owner manifest storage flip, broad /api cutover, Phase 5 decommission, and Python retirement remain false."
    } else {
        "Storage compatibility readiness is pending source refs, current truth stop-line fields, or non-claim preservation; no storage/artifact owner transfer is claimed."
    };

    StorageCompatibilityReadinessSummary {
        summary_kind: "storage_compatibility_readiness".to_string(),
        truth_stop_line: request.truth_stop_line.clone(),
        required_stop_line_fields: storage_compatibility_required_stop_line_fields(),
        checks: StorageCompatibilityReadinessChecks {
            truth_stop_line_field_shape_ready,
            mixed_artifact_drill_bound,
            python_rollback_visibility_bound,
            python_cleanup_boundary_bound,
            storage_compatibility_dependency_chain_bound,
            nonclaims_preserved,
        },
        mixed_artifact_drill: ready_ref(
            mixed_artifact_drill_bound,
            request.mixed_artifact_drill_ref,
        ),
        python_rollback_visibility: ready_ref(
            python_rollback_visibility_bound,
            request.python_rollback_visibility_ref,
        ),
        python_cleanup_boundary: cleanup_boundary_ref(
            python_cleanup_boundary_bound,
            request.python_cleanup_boundary_ref,
        ),
        non_claims,
        stop_line: StorageCompatibilityReadinessStopLine {
            storage_compatibility_readiness_truth_ready: true,
            storage_compatibility_current_ready,
            storage_mixed_drill_ready: request.truth_stop_line.storage_mixed_drill_ready,
            storage_migration_adr_ready: request.truth_stop_line.storage_migration_adr_ready,
            route_owner_approval_packet_ready: request
                .truth_stop_line
                .route_owner_approval_packet_ready,
            storage_compatibility_truth_ready: request
                .truth_stop_line
                .storage_compatibility_truth_ready,
            python_rollback_visibility_current_ready: python_rollback_visibility_bound,
            python_cleanup_boundary_current_ready: python_cleanup_boundary_bound,
            storage_artifact_handoff_ready: false,
            cleanup_handoff_ready: false,
            external_storage_signoff_verdict_ready: false,
            route_owner_manifest_storage_flip_ready: false,
            broad_public_api_cutover_ready: false,
            phase5_decommission_ready: false,
            python_retirement_ready: false,
        },
        owner_boundary: "Storage compatibility readiness remains below storage/artifact handoff, cleanup handoff, external storage sign-off, route-owner manifest storage flip, broad /api, Phase 5 decommission, and Python retirement authority".to_string(),
        materializer_stop_line: STORAGE_COMPATIBILITY_READINESS_STOP_LINE.to_string(),
        conclusion: conclusion.to_string(),
    }
}

#[cfg(test)]
mod tests {
    use super::{
        STORAGE_COMPATIBILITY_READINESS_STOP_LINE, StorageCompatibilityReadinessMaterializeRequest,
        current_storage_compatibility_truth_stop_line,
        materialize_storage_compatibility_readiness_summary,
    };

    fn current_request() -> StorageCompatibilityReadinessMaterializeRequest {
        StorageCompatibilityReadinessMaterializeRequest {
            truth_stop_line: current_storage_compatibility_truth_stop_line(),
            mixed_artifact_drill_ref:
                "docs/backend-rust/storage-mixed-old-new-artifact-drill-20260331.md".to_string(),
            python_rollback_visibility_ref:
                "docs/backend-rust/storage-mixed-old-new-artifact-drill-20260331.md".to_string(),
            python_cleanup_boundary_ref:
                "docs/backend-rust/storage-mixed-old-new-artifact-drill-20260331.md".to_string(),
            storage_compatibility_audit_ref:
                ".omx/artifacts/storage-compatibility-truth-audit/summary.json".to_string(),
            storage_migration_adr_ref: "docs/backend-rust/storage-migration-adr-template.md"
                .to_string(),
            route_owner_approval_packet_ref:
                "docs/backend-rust/route-owner-approval-packet-20260328.md".to_string(),
        }
    }

    #[test]
    fn materializes_current_storage_compatibility_without_handoff_claims() {
        let summary = materialize_storage_compatibility_readiness_summary(current_request());

        assert_eq!(summary.summary_kind, "storage_compatibility_readiness");
        assert!(summary.checks.truth_stop_line_field_shape_ready);
        assert!(summary.checks.mixed_artifact_drill_bound);
        assert!(summary.checks.python_rollback_visibility_bound);
        assert!(summary.checks.python_cleanup_boundary_bound);
        assert!(summary.checks.storage_compatibility_dependency_chain_bound);
        assert!(summary.stop_line.storage_compatibility_current_ready);
        assert_eq!(summary.python_cleanup_boundary.cleanup_owner, "Python");
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.cleanup_handoff_ready);
        assert!(!summary.stop_line.external_storage_signoff_verdict_ready);
        assert!(!summary.stop_line.route_owner_manifest_storage_flip_ready);
        assert!(!summary.stop_line.broad_public_api_cutover_ready);
        assert!(!summary.stop_line.phase5_decommission_ready);
        assert!(!summary.stop_line.python_retirement_ready);
        assert_eq!(
            summary.materializer_stop_line,
            STORAGE_COMPATIBILITY_READINESS_STOP_LINE
        );
        assert!(summary.conclusion.contains("compatibility-only support"));
    }

    #[test]
    fn rejects_unbound_refs_without_owner_transfer_claims() {
        let summary = materialize_storage_compatibility_readiness_summary(
            StorageCompatibilityReadinessMaterializeRequest {
                truth_stop_line: current_storage_compatibility_truth_stop_line(),
                mixed_artifact_drill_ref: String::new(),
                python_rollback_visibility_ref: String::new(),
                python_cleanup_boundary_ref: String::new(),
                storage_compatibility_audit_ref: String::new(),
                storage_migration_adr_ref: String::new(),
                route_owner_approval_packet_ref: String::new(),
            },
        );

        assert!(summary.checks.truth_stop_line_field_shape_ready);
        assert!(!summary.checks.mixed_artifact_drill_bound);
        assert!(!summary.checks.python_rollback_visibility_bound);
        assert!(!summary.checks.python_cleanup_boundary_bound);
        assert!(!summary.checks.storage_compatibility_dependency_chain_bound);
        assert!(!summary.stop_line.storage_compatibility_current_ready);
        assert_eq!(summary.mixed_artifact_drill.evidence_ref, "");
        assert_eq!(summary.python_cleanup_boundary.cleanup_owner, "");
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn rejects_separator_only_refs_without_owner_transfer_claims() {
        let separator_only_ref = " -- :: // __ ";
        let summary = materialize_storage_compatibility_readiness_summary(
            StorageCompatibilityReadinessMaterializeRequest {
                truth_stop_line: current_storage_compatibility_truth_stop_line(),
                mixed_artifact_drill_ref: separator_only_ref.to_string(),
                python_rollback_visibility_ref: separator_only_ref.to_string(),
                python_cleanup_boundary_ref: separator_only_ref.to_string(),
                storage_compatibility_audit_ref: separator_only_ref.to_string(),
                storage_migration_adr_ref: separator_only_ref.to_string(),
                route_owner_approval_packet_ref: separator_only_ref.to_string(),
            },
        );

        assert!(summary.checks.truth_stop_line_field_shape_ready);
        assert!(!summary.checks.mixed_artifact_drill_bound);
        assert!(!summary.checks.python_rollback_visibility_bound);
        assert!(!summary.checks.python_cleanup_boundary_bound);
        assert!(!summary.checks.storage_compatibility_dependency_chain_bound);
        assert!(!summary.stop_line.storage_compatibility_current_ready);
        assert_eq!(summary.mixed_artifact_drill.evidence_ref, "");
        assert_eq!(summary.python_rollback_visibility.evidence_ref, "");
        assert_eq!(summary.python_cleanup_boundary.evidence_ref, "");
        assert_eq!(summary.python_cleanup_boundary.cleanup_owner, "");
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.cleanup_handoff_ready);
        assert!(!summary.stop_line.external_storage_signoff_verdict_ready);
        assert!(!summary.stop_line.route_owner_manifest_storage_flip_ready);
        assert!(!summary.stop_line.broad_public_api_cutover_ready);
        assert!(!summary.stop_line.phase5_decommission_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn rejects_truth_drift_but_preserves_false_handoff_gates() {
        let mut request = current_request();
        request.truth_stop_line.storage_mixed_drill_ready = false;

        let summary = materialize_storage_compatibility_readiness_summary(request);

        assert!(!summary.checks.truth_stop_line_field_shape_ready);
        assert!(!summary.stop_line.storage_compatibility_current_ready);
        assert!(!summary.stop_line.storage_mixed_drill_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.cleanup_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }
}
