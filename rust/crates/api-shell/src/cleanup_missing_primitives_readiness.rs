use serde::{Deserialize, Serialize};

use crate::restore_archive::restore_artifact_summary_ref_shape_ready;

pub const CLEANUP_MISSING_PRIMITIVES_READINESS_STOP_LINE: &str = "Cleanup missing-primitives readiness is Rust materialized blocker-shape evidence only: it binds the current cleanup-handoff audit packet, pre-handoff cleanup quarantine rollback-drill evidence, and five required missing cleanup primitives, but it does not execute cleanup, disable Python cleanup, does not prove rollback discoverability after real handoff, transfer cleanup authority, transfer storage/artifact ownership, flip route-owner manifest storage fields, approve external storage sign-off, broaden /api, or retire Python.";

const REQUIRED_MISSING_PRIMITIVE_IDS: [&str; 5] = [
    "new_owner_writes_every_artifact_class",
    "old_owner_stops_creating_new_artifacts",
    "old_cleanup_path_disabled",
    "rollback_discoverability_after_real_handoff",
    "external_storage_signoff_verdict",
];

const REQUIRED_AUDIT_PACKET_FIELDS: [&str; 10] = [
    "storage_migration_adr_ready",
    "storage_mixed_drill_ready",
    "live_field_evidence_ready",
    "route_owner_approval_packet_ready",
    "route_owner_manifest_ready",
    "phase5_blockers_ready",
    "backend_rust_readme_ready",
    "tmp_drill_helper_ready",
    "verification_evidence_ready",
    "cleanup_handoff_evidence_gate_ready",
];

const CLEANUP_MISSING_PRIMITIVES_NON_CLAIMS: [&str; 8] = [
    "It does not prove cleanup authority handoff.",
    "It does not prove Python cleanup disablement.",
    "It does not prove rollback discoverability after real cleanup handoff.",
    "It does not prove storage/artifact ownership handoff.",
    "It does not prove route-owner manifest storage flip.",
    "It does not prove external storage sign-off.",
    "It does not prove broad public /api cutover.",
    "It does not prove Python retirement.",
];

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupMissingPrimitiveRow {
    pub id: String,
    pub status: String,
    pub required_by: String,
    pub current_repo_truth: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupMissingPrimitivesAuditPacket {
    pub storage_migration_adr_ready: bool,
    pub storage_mixed_drill_ready: bool,
    pub live_field_evidence_ready: bool,
    pub route_owner_approval_packet_ready: bool,
    pub route_owner_manifest_ready: bool,
    pub phase5_blockers_ready: bool,
    pub backend_rust_readme_ready: bool,
    pub tmp_drill_helper_ready: bool,
    pub verification_evidence_ready: bool,
    pub cleanup_handoff_evidence_gate_ready: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupMissingPrimitivesReadinessMaterializeRequest {
    pub audit_packet: CleanupMissingPrimitivesAuditPacket,
    pub missing_primitives: Vec<CleanupMissingPrimitiveRow>,
    #[serde(default)]
    pub cleanup_handoff_missing_primitives_audit_ref: String,
    #[serde(default)]
    pub cleanup_handoff_current_summary_ref: String,
    #[serde(default)]
    pub storage_artifact_blocker_audit_ref: String,
    #[serde(default)]
    pub cleanup_quarantine_rollback_drill_evidence_ref: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupMissingPrimitivesChecks {
    pub audit_packet_field_shape_ready: bool,
    pub required_missing_primitives_present: bool,
    pub required_missing_primitives_marked_missing: bool,
    pub missing_primitives_truth_bound: bool,
    pub audit_refs_bound: bool,
    pub cleanup_quarantine_rollback_drill_evidence_bound: bool,
    pub nonclaims_preserved: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupMissingPrimitivesStopLine {
    pub cleanup_missing_primitives_readiness_truth_ready: bool,
    pub cleanup_handoff_missing_primitives_packet_ready: bool,
    pub missing_primitives_current_ready: bool,
    pub cleanup_quarantine_rollback_drill_evidence_ready: bool,
    pub cleanup_handoff_evidence_summary_ready: bool,
    pub cleanup_authority_handoff_ready: bool,
    pub old_python_cleanup_disabled_ready: bool,
    pub storage_artifact_handoff_ready: bool,
    pub route_owner_manifest_storage_flip_ready: bool,
    pub external_storage_signoff_verdict_ready: bool,
    pub rollback_discoverability_after_real_handoff_ready: bool,
    pub broad_public_api_cutover_ready: bool,
    pub python_retirement_ready: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupMissingPrimitivesReadinessSummary {
    pub summary_kind: String,
    pub audit_packet: CleanupMissingPrimitivesAuditPacket,
    pub required_audit_packet_fields: Vec<String>,
    pub required_missing_primitives: Vec<String>,
    pub missing_primitives: Vec<CleanupMissingPrimitiveRow>,
    pub cleanup_quarantine_rollback_drill_evidence_ref: String,
    pub checks: CleanupMissingPrimitivesChecks,
    pub non_claims: Vec<String>,
    pub stop_line: CleanupMissingPrimitivesStopLine,
    pub owner_boundary: String,
    pub materializer_stop_line: String,
    pub conclusion: String,
}

pub fn cleanup_missing_primitives_required_audit_fields() -> Vec<String> {
    REQUIRED_AUDIT_PACKET_FIELDS
        .iter()
        .map(|field| (*field).to_string())
        .collect()
}

pub fn cleanup_missing_primitives_required_ids() -> Vec<String> {
    REQUIRED_MISSING_PRIMITIVE_IDS
        .iter()
        .map(|id| (*id).to_string())
        .collect()
}

pub fn cleanup_missing_primitives_non_claims() -> Vec<String> {
    CLEANUP_MISSING_PRIMITIVES_NON_CLAIMS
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

fn audit_packet_field_shape_ready(packet: &CleanupMissingPrimitivesAuditPacket) -> bool {
    packet.storage_migration_adr_ready
        && packet.storage_mixed_drill_ready
        && packet.live_field_evidence_ready
        && packet.route_owner_approval_packet_ready
        && packet.route_owner_manifest_ready
        && packet.phase5_blockers_ready
        && packet.backend_rust_readme_ready
        && packet.tmp_drill_helper_ready
        && packet.verification_evidence_ready
        && packet.cleanup_handoff_evidence_gate_ready
}

fn primitive_row<'a>(
    rows: &'a [CleanupMissingPrimitiveRow],
    id: &str,
) -> Option<&'a CleanupMissingPrimitiveRow> {
    rows.iter().find(|row| row.id == id)
}

fn required_missing_primitives_present(rows: &[CleanupMissingPrimitiveRow]) -> bool {
    REQUIRED_MISSING_PRIMITIVE_IDS
        .iter()
        .all(|id| primitive_row(rows, id).is_some())
}

fn required_missing_primitives_marked_missing(rows: &[CleanupMissingPrimitiveRow]) -> bool {
    REQUIRED_MISSING_PRIMITIVE_IDS.iter().all(|id| {
        primitive_row(rows, id).is_some_and(|row| {
            row.status == "missing"
                && has_evidence(&row.required_by)
                && has_evidence(&row.current_repo_truth)
        })
    })
}

fn missing_primitives_truth_bound(rows: &[CleanupMissingPrimitiveRow]) -> bool {
    required_missing_primitives_present(rows)
        && required_missing_primitives_marked_missing(rows)
        && primitive_row(rows, "new_owner_writes_every_artifact_class").is_some_and(|row| {
            row.current_repo_truth
                .contains("ownership still remains Python")
                && row
                    .current_repo_truth
                    .contains("not published stop-writing acceptance")
        })
        && primitive_row(rows, "old_owner_stops_creating_new_artifacts")
            .is_some_and(|row| row.current_repo_truth.contains("still Python-owned"))
        && primitive_row(rows, "old_cleanup_path_disabled").is_some_and(|row| {
            row.current_repo_truth
                .contains("wider cleanup authority handoff still lacks")
        })
        && primitive_row(rows, "rollback_discoverability_after_real_handoff").is_some_and(|row| {
            row.current_repo_truth
                .contains("does not prove a real cleanup handoff rollback")
        })
        && primitive_row(rows, "external_storage_signoff_verdict").is_some_and(|row| {
            row.current_repo_truth
                .contains("final external verdict remain pending")
        })
}

fn nonclaims_preserved(non_claims: &[String]) -> bool {
    CLEANUP_MISSING_PRIMITIVES_NON_CLAIMS
        .iter()
        .all(|required| non_claims.iter().any(|non_claim| non_claim == required))
}

pub fn current_cleanup_missing_primitives_audit_packet() -> CleanupMissingPrimitivesAuditPacket {
    CleanupMissingPrimitivesAuditPacket {
        storage_migration_adr_ready: true,
        storage_mixed_drill_ready: true,
        live_field_evidence_ready: true,
        route_owner_approval_packet_ready: true,
        route_owner_manifest_ready: true,
        phase5_blockers_ready: true,
        backend_rust_readme_ready: true,
        tmp_drill_helper_ready: true,
        verification_evidence_ready: true,
        cleanup_handoff_evidence_gate_ready: true,
    }
}

pub fn current_cleanup_missing_primitive_rows() -> Vec<CleanupMissingPrimitiveRow> {
    vec![
        CleanupMissingPrimitiveRow {
            id: "new_owner_writes_every_artifact_class".to_string(),
            status: "missing".to_string(),
            required_by: "docs/backend-rust/storage-migration-adr-template.md#cleanup-handoff-rule"
                .to_string(),
            current_repo_truth: "Storage / artifact ownership still remains Python; current Rust cleanup-owner and artifact-worker storage-mount scaffolds are preparation only and are not published stop-writing acceptance, owner-write evidence, post-handoff rollback visibility proof, or storage/artifact owner-switch proof."
                .to_string(),
        },
        CleanupMissingPrimitiveRow {
            id: "old_owner_stops_creating_new_artifacts".to_string(),
            status: "missing".to_string(),
            required_by: "docs/backend-rust/storage-migration-adr-template.md#cleanup-handoff-rule"
                .to_string(),
            current_repo_truth: "Uploads and generated images, backups, exports, restore side effects, and cleanup authority are still Python-owned even though mixed old/new compatibility evidence exists."
                .to_string(),
        },
        CleanupMissingPrimitiveRow {
            id: "old_cleanup_path_disabled".to_string(),
            status: "missing".to_string(),
            required_by: "docs/backend-rust/storage-migration-adr-template.md#cleanup-handoff-rule"
                .to_string(),
            current_repo_truth: "Backup cleanup-disabled-window evidence exists as per-artifact evidence, but the wider cleanup authority handoff still lacks global restore/upload/media rollback discoverability and external sign-off."
                .to_string(),
        },
        CleanupMissingPrimitiveRow {
            id: "rollback_discoverability_after_real_handoff".to_string(),
            status: "missing".to_string(),
            required_by: "docs/backend-rust/storage-migration-adr-template.md#cleanup-handoff-rule"
                .to_string(),
            current_repo_truth: "All-class Rust cleanup quarantine rollback-drill evidence exists as pre-handoff filesystem safety evidence, and the mixed old/new artifact drill is compatibility-only support; it does not prove a real cleanup handoff rollback without duplicate deletion."
                .to_string(),
        },
        CleanupMissingPrimitiveRow {
            id: "external_storage_signoff_verdict".to_string(),
            status: "missing".to_string(),
            required_by: "docs/backend-rust/route-owner-approval-packet-20260328.md#sign-off-tracking-scaffold"
                .to_string(),
            current_repo_truth: "The storage migration ADR row still says cleaner-handoff proof and final external verdict remain pending."
                .to_string(),
        },
    ]
}

pub fn materialize_cleanup_missing_primitives_readiness_summary(
    request: CleanupMissingPrimitivesReadinessMaterializeRequest,
) -> CleanupMissingPrimitivesReadinessSummary {
    let non_claims = cleanup_missing_primitives_non_claims();
    let nonclaims_preserved = nonclaims_preserved(&non_claims);
    let audit_packet_field_shape_ready = audit_packet_field_shape_ready(&request.audit_packet);
    let required_missing_primitives_present =
        required_missing_primitives_present(&request.missing_primitives);
    let required_missing_primitives_marked_missing =
        required_missing_primitives_marked_missing(&request.missing_primitives);
    let missing_primitives_truth_bound =
        missing_primitives_truth_bound(&request.missing_primitives) && nonclaims_preserved;
    let audit_refs_bound = restore_artifact_summary_ref_shape_ready(
        &request.cleanup_handoff_missing_primitives_audit_ref,
    ) && restore_artifact_summary_ref_shape_ready(
        &request.cleanup_handoff_current_summary_ref,
    ) && restore_artifact_summary_ref_shape_ready(
        &request.storage_artifact_blocker_audit_ref,
    ) && nonclaims_preserved;
    let cleanup_quarantine_rollback_drill_evidence_bound =
        has_evidence(&request.cleanup_quarantine_rollback_drill_evidence_ref)
            && nonclaims_preserved;
    let cleanup_handoff_missing_primitives_packet_ready = audit_packet_field_shape_ready
        && required_missing_primitives_present
        && required_missing_primitives_marked_missing
        && missing_primitives_truth_bound
        && audit_refs_bound
        && cleanup_quarantine_rollback_drill_evidence_bound
        && nonclaims_preserved;

    let conclusion = if cleanup_handoff_missing_primitives_packet_ready {
        "Cleanup missing-primitives packet is shape-valid and bound to audit, cleanup-handoff-current, storage-artifact-blocker, and pre-handoff cleanup quarantine rollback-drill refs, but this remains blocker evidence only: rollback discoverability after a real cleanup handoff, cleanup authority handoff, Python cleanup disablement, storage/artifact handoff, route-owner manifest storage flip, external storage sign-off, broad /api cutover, and Python retirement are still false."
    } else {
        "Cleanup missing-primitives readiness is blocked by audit packet shape, required missing rows, blocker truth, refs, pre-handoff rollback-drill evidence binding, or non-claim preservation; no cleanup authority transfer is claimed."
    };

    CleanupMissingPrimitivesReadinessSummary {
        summary_kind: "cleanup_missing_primitives_readiness".to_string(),
        audit_packet: request.audit_packet,
        required_audit_packet_fields: cleanup_missing_primitives_required_audit_fields(),
        required_missing_primitives: cleanup_missing_primitives_required_ids(),
        missing_primitives: request.missing_primitives,
        cleanup_quarantine_rollback_drill_evidence_ref: request
            .cleanup_quarantine_rollback_drill_evidence_ref,
        checks: CleanupMissingPrimitivesChecks {
            audit_packet_field_shape_ready,
            required_missing_primitives_present,
            required_missing_primitives_marked_missing,
            missing_primitives_truth_bound,
            audit_refs_bound,
            cleanup_quarantine_rollback_drill_evidence_bound,
            nonclaims_preserved,
        },
        non_claims,
        stop_line: CleanupMissingPrimitivesStopLine {
            cleanup_missing_primitives_readiness_truth_ready: true,
            cleanup_handoff_missing_primitives_packet_ready,
            missing_primitives_current_ready: missing_primitives_truth_bound,
            cleanup_quarantine_rollback_drill_evidence_ready:
                cleanup_quarantine_rollback_drill_evidence_bound,
            cleanup_handoff_evidence_summary_ready: false,
            cleanup_authority_handoff_ready: false,
            old_python_cleanup_disabled_ready: false,
            storage_artifact_handoff_ready: false,
            route_owner_manifest_storage_flip_ready: false,
            external_storage_signoff_verdict_ready: false,
            rollback_discoverability_after_real_handoff_ready: false,
            broad_public_api_cutover_ready: false,
            python_retirement_ready: false,
        },
        owner_boundary: "Cleanup missing-primitives readiness remains below cleanup authority, storage/artifact handoff, route-owner manifest storage flip, external sign-off, broad /api, and Python retirement authority".to_string(),
        materializer_stop_line: CLEANUP_MISSING_PRIMITIVES_READINESS_STOP_LINE.to_string(),
        conclusion: conclusion.to_string(),
    }
}

#[cfg(test)]
mod tests {
    use super::{
        CLEANUP_MISSING_PRIMITIVES_READINESS_STOP_LINE,
        CleanupMissingPrimitivesReadinessMaterializeRequest,
        current_cleanup_missing_primitive_rows, current_cleanup_missing_primitives_audit_packet,
        materialize_cleanup_missing_primitives_readiness_summary,
    };

    fn current_request() -> CleanupMissingPrimitivesReadinessMaterializeRequest {
        CleanupMissingPrimitivesReadinessMaterializeRequest {
            audit_packet: current_cleanup_missing_primitives_audit_packet(),
            missing_primitives: current_cleanup_missing_primitive_rows(),
            cleanup_handoff_missing_primitives_audit_ref:
                ".omx/artifacts/cleanup-handoff-after-blocker-rust-readiness-audit-20260608/summary.json"
                    .to_string(),
            cleanup_handoff_current_summary_ref:
                ".omx/artifacts/cleanup-handoff-current/summary.json".to_string(),
            storage_artifact_blocker_audit_ref:
                ".omx/artifacts/storage-artifact-after-blocker-rust-readiness-audit-20260608/summary.json"
                    .to_string(),
            cleanup_quarantine_rollback_drill_evidence_ref:
                ".omx/artifacts/cleanup-quarantine-all-classes-20260608T182851Z/cleanup-quarantine-rollback-drill-summary.json"
                    .to_string(),
        }
    }

    #[test]
    fn materializes_current_missing_primitives_without_handoff_claims() {
        let summary = materialize_cleanup_missing_primitives_readiness_summary(current_request());

        assert_eq!(summary.summary_kind, "cleanup_missing_primitives_readiness");
        assert!(summary.checks.audit_packet_field_shape_ready);
        assert!(summary.checks.required_missing_primitives_present);
        assert!(summary.checks.required_missing_primitives_marked_missing);
        assert!(summary.checks.missing_primitives_truth_bound);
        assert!(summary.checks.audit_refs_bound);
        assert!(
            summary
                .checks
                .cleanup_quarantine_rollback_drill_evidence_bound
        );
        assert!(
            summary
                .stop_line
                .cleanup_missing_primitives_readiness_truth_ready
        );
        assert!(
            summary
                .stop_line
                .cleanup_handoff_missing_primitives_packet_ready
        );
        assert!(summary.stop_line.missing_primitives_current_ready);
        assert!(
            summary
                .stop_line
                .cleanup_quarantine_rollback_drill_evidence_ready
        );
        assert!(!summary.stop_line.cleanup_handoff_evidence_summary_ready);
        assert!(!summary.stop_line.cleanup_authority_handoff_ready);
        assert!(!summary.stop_line.old_python_cleanup_disabled_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.route_owner_manifest_storage_flip_ready);
        assert!(!summary.stop_line.external_storage_signoff_verdict_ready);
        assert!(
            !summary
                .stop_line
                .rollback_discoverability_after_real_handoff_ready
        );
        assert!(!summary.stop_line.broad_public_api_cutover_ready);
        assert!(!summary.stop_line.python_retirement_ready);
        assert_eq!(
            summary.materializer_stop_line,
            CLEANUP_MISSING_PRIMITIVES_READINESS_STOP_LINE
        );
        assert!(
            summary
                .materializer_stop_line
                .contains("does not prove rollback discoverability after real handoff")
        );
    }

    #[test]
    fn missing_primitive_status_must_stay_missing() {
        let mut request = current_request();
        request.missing_primitives[0].status = "ready".to_string();
        let summary = materialize_cleanup_missing_primitives_readiness_summary(request);

        assert!(!summary.checks.required_missing_primitives_marked_missing);
        assert!(!summary.checks.missing_primitives_truth_bound);
        assert!(
            !summary
                .stop_line
                .cleanup_handoff_missing_primitives_packet_ready
        );
        assert!(!summary.stop_line.cleanup_authority_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn audit_packet_shape_must_be_ready_but_not_owner_transfer() {
        let mut request = current_request();
        request.audit_packet.route_owner_manifest_ready = false;
        let summary = materialize_cleanup_missing_primitives_readiness_summary(request);

        assert!(!summary.checks.audit_packet_field_shape_ready);
        assert!(
            !summary
                .stop_line
                .cleanup_handoff_missing_primitives_packet_ready
        );
        assert!(!summary.stop_line.route_owner_manifest_storage_flip_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
    }

    #[test]
    fn missing_refs_block_packet_ready_without_changing_false_gates() {
        let mut request = current_request();
        request.storage_artifact_blocker_audit_ref.clear();
        let summary = materialize_cleanup_missing_primitives_readiness_summary(request);

        assert!(!summary.checks.audit_refs_bound);
        assert!(
            !summary
                .stop_line
                .cleanup_handoff_missing_primitives_packet_ready
        );
        assert!(!summary.stop_line.cleanup_authority_handoff_ready);
        assert!(!summary.stop_line.old_python_cleanup_disabled_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn docs_path_refs_do_not_bind_missing_primitives_packet() {
        let mut request = current_request();
        request.cleanup_handoff_current_summary_ref =
            "docs/backend-rust/cleanup-handoff-current-summary.md".to_string();
        let summary = materialize_cleanup_missing_primitives_readiness_summary(request);

        assert!(!summary.checks.audit_refs_bound);
        assert!(
            !summary
                .stop_line
                .cleanup_handoff_missing_primitives_packet_ready
        );
        assert!(!summary.stop_line.cleanup_authority_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn rollback_drill_ref_is_prefatory_and_does_not_flip_real_handoff_gate() {
        let mut request = current_request();
        request
            .cleanup_quarantine_rollback_drill_evidence_ref
            .clear();
        let summary = materialize_cleanup_missing_primitives_readiness_summary(request);

        assert!(
            !summary
                .checks
                .cleanup_quarantine_rollback_drill_evidence_bound
        );
        assert!(
            !summary
                .stop_line
                .cleanup_handoff_missing_primitives_packet_ready
        );
        assert!(
            !summary
                .stop_line
                .cleanup_quarantine_rollback_drill_evidence_ready
        );
        assert!(
            !summary
                .stop_line
                .rollback_discoverability_after_real_handoff_ready
        );
        assert!(!summary.stop_line.cleanup_authority_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn separator_only_refs_and_truth_rows_do_not_bind_missing_primitives_packet() {
        let mut request = current_request();
        request.cleanup_handoff_missing_primitives_audit_ref = "---///".to_string();
        request.cleanup_handoff_current_summary_ref = ":::".to_string();
        request.storage_artifact_blocker_audit_ref = "///".to_string();
        request.cleanup_quarantine_rollback_drill_evidence_ref = "---".to_string();
        request.missing_primitives[0].required_by = "///".to_string();
        request.missing_primitives[1].current_repo_truth = "---".to_string();

        let summary = materialize_cleanup_missing_primitives_readiness_summary(request);

        assert!(!summary.checks.required_missing_primitives_marked_missing);
        assert!(!summary.checks.missing_primitives_truth_bound);
        assert!(!summary.checks.audit_refs_bound);
        assert!(
            !summary
                .checks
                .cleanup_quarantine_rollback_drill_evidence_bound
        );
        assert!(
            !summary
                .stop_line
                .cleanup_handoff_missing_primitives_packet_ready
        );
        assert!(!summary.stop_line.missing_primitives_current_ready);
        assert!(
            !summary
                .stop_line
                .cleanup_quarantine_rollback_drill_evidence_ready
        );
        assert!(!summary.stop_line.cleanup_authority_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }
}
