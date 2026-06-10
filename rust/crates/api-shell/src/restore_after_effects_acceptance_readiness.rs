use serde::{Deserialize, Serialize};

pub const RESTORE_AFTER_EFFECTS_ACCEPTANCE_READINESS_STOP_LINE: &str = "Restore after-effects rollback acceptance readiness is Rust materialized proof-shape evidence only: it binds required proof rows for official restore-worker image proof, Rust restore execution effects, same-effects Python rollback visibility, no-dual closeout after rollback, external storage sign-off, and route-owner manifest storage flip, but it does not execute restore/import, accept rollback-after-effects, transfer uploads extraction ownership, transfer restore runtime ownership, transfer storage/artifact ownership, broaden /api, or retire Python.";

const REQUIRED_PROOF_ROWS: [&str; 6] = [
    "official_restore_worker_image_proof",
    "rust_restore_execution_effects_packet",
    "same_effects_python_rollback_visibility",
    "no_dual_consumer_or_duplicate_closeout_after_rollback",
    "external_storage_signoff_for_restore_transfer",
    "route_owner_manifest_restore_storage_flip",
];

const RESTORE_AFTER_EFFECTS_NON_CLAIMS: [&str; 7] = [
    "It does not prove rollback after Rust restore effects.",
    "It does not prove uploads extraction owner transfer.",
    "It does not prove restore runtime handoff.",
    "It does not prove storage/artifact ownership handoff.",
    "It does not prove broad public /api cutover.",
    "It does not prove Python retirement.",
    "Current ready rows are partial prerequisites only, not final restore after-effects acceptance.",
];

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreAfterEffectsAcceptanceProofRow {
    pub id: String,
    pub status: String,
    pub ready: bool,
    pub ready_key: String,
    pub evidence_ref: String,
    pub evidence_scope: String,
    pub status_reason: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreAfterEffectsAcceptanceReadinessMaterializeRequest {
    pub proof_rows: Vec<RestoreAfterEffectsAcceptanceProofRow>,
    #[serde(default)]
    pub proof_shape_audit_coverage_ready: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreAfterEffectsAcceptanceProofChecks {
    pub required_proof_rows_present: bool,
    pub proof_shape_audit_coverage_ready: bool,
    pub current_prerequisite_rows_ready: bool,
    pub external_storage_signoff_for_restore_transfer_ready: bool,
    pub route_owner_manifest_restore_storage_flip_ready: bool,
    pub required_acceptance_rows_ready: bool,
    pub nonclaims_preserved: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreAfterEffectsAcceptanceStopLine {
    pub restore_after_effects_acceptance_readiness_truth_ready: bool,
    pub restore_after_effects_rollback_acceptance_shape_ready: bool,
    pub proof_shape_audit_coverage_ready: bool,
    pub official_restore_worker_image_proof_ready: bool,
    pub rust_restore_execution_effects_packet_ready: bool,
    pub same_effects_python_rollback_visibility_ready: bool,
    pub no_dual_consumer_or_duplicate_closeout_after_rollback_ready: bool,
    pub external_storage_signoff_for_restore_transfer_ready: bool,
    pub route_owner_manifest_restore_storage_flip_ready: bool,
    pub rollback_after_rust_restore_effects_ready: bool,
    pub uploads_extraction_owner_transfer_ready: bool,
    pub restore_runtime_handoff_ready: bool,
    pub storage_artifact_handoff_ready: bool,
    pub broad_public_api_cutover_ready: bool,
    pub python_retirement_ready: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreAfterEffectsAcceptanceReadinessSummary {
    pub summary_kind: String,
    pub proof_rows: Vec<RestoreAfterEffectsAcceptanceProofRow>,
    pub required_proof_rows: Vec<String>,
    pub missing_proof_rows: Vec<String>,
    pub proof_checks: RestoreAfterEffectsAcceptanceProofChecks,
    pub non_claims: Vec<String>,
    pub stop_line: RestoreAfterEffectsAcceptanceStopLine,
    pub owner_boundary: String,
    pub materializer_stop_line: String,
    pub conclusion: String,
}

pub fn restore_after_effects_acceptance_required_proof_rows() -> Vec<String> {
    REQUIRED_PROOF_ROWS
        .iter()
        .map(|row| (*row).to_string())
        .collect()
}

pub fn restore_after_effects_acceptance_non_claims() -> Vec<String> {
    RESTORE_AFTER_EFFECTS_NON_CLAIMS
        .iter()
        .map(|non_claim| (*non_claim).to_string())
        .collect()
}

pub fn current_restore_after_effects_acceptance_proof_rows()
-> Vec<RestoreAfterEffectsAcceptanceProofRow> {
    vec![
        ready_row(
            "official_restore_worker_image_proof",
            "official_restore_worker_image_proof_ready",
            ".omx/artifacts/restore-execution-effects-live-packet-current/summary.json",
            "current live restore-worker image/process proof from execution packet",
            "ready only as a partial prerequisite row; not rollback-after-effects acceptance",
        ),
        ready_row(
            "rust_restore_execution_effects_packet",
            "rust_restore_execution_effects_packet_ready",
            ".omx/artifacts/restore-execution-effects-live-packet-current/summary.json",
            "current Rust restore execution-effects packet only",
            "ready only as a partial prerequisite row; not rollback-after-effects acceptance",
        ),
        ready_row(
            "same_effects_python_rollback_visibility",
            "same_effects_python_rollback_visibility_ready",
            ".omx/artifacts/restore-same-effects-python-rollback-visibility-current/summary.json",
            "current same-effects Python rollback visibility packet only",
            "ready only as a partial prerequisite row; not rollback-after-effects acceptance",
        ),
        ready_row(
            "no_dual_consumer_or_duplicate_closeout_after_rollback",
            "no_dual_consumer_or_duplicate_closeout_after_rollback_ready",
            ".omx/artifacts/restore-no-dual-closeout-after-rollback-current/summary.json",
            "current no-dual / duplicate-closeout observation only",
            "ready only as a partial prerequisite row; not rollback-after-effects acceptance",
        ),
        missing_row(
            "external_storage_signoff_for_restore_transfer",
            "external_storage_signoff_for_restore_transfer_ready",
            ".omx/artifacts/restore-external-storage-signoff-current/summary.json",
            "external storage approver sign-off verdict",
            "missing until an external sign-off verdict is accepted",
        ),
        missing_row(
            "route_owner_manifest_restore_storage_flip",
            "route_owner_manifest_restore_storage_flip_ready",
            ".omx/artifacts/restore-manifest-storage-flip-current/summary.json",
            "accepted route-owner manifest storage-owner flip",
            "missing until an accepted manifest flip is recorded",
        ),
    ]
}

fn ready_row(
    id: &str,
    ready_key: &str,
    evidence_ref: &str,
    evidence_scope: &str,
    status_reason: &str,
) -> RestoreAfterEffectsAcceptanceProofRow {
    RestoreAfterEffectsAcceptanceProofRow {
        id: id.to_string(),
        status: "ready".to_string(),
        ready: true,
        ready_key: ready_key.to_string(),
        evidence_ref: evidence_ref.to_string(),
        evidence_scope: evidence_scope.to_string(),
        status_reason: status_reason.to_string(),
    }
}

fn missing_row(
    id: &str,
    ready_key: &str,
    evidence_ref: &str,
    evidence_scope: &str,
    status_reason: &str,
) -> RestoreAfterEffectsAcceptanceProofRow {
    RestoreAfterEffectsAcceptanceProofRow {
        id: id.to_string(),
        status: "missing".to_string(),
        ready: false,
        ready_key: ready_key.to_string(),
        evidence_ref: evidence_ref.to_string(),
        evidence_scope: evidence_scope.to_string(),
        status_reason: status_reason.to_string(),
    }
}

fn expected_ready_key(row_id: &str) -> Option<&'static str> {
    match row_id {
        "official_restore_worker_image_proof" => Some("official_restore_worker_image_proof_ready"),
        "rust_restore_execution_effects_packet" => {
            Some("rust_restore_execution_effects_packet_ready")
        }
        "same_effects_python_rollback_visibility" => {
            Some("same_effects_python_rollback_visibility_ready")
        }
        "no_dual_consumer_or_duplicate_closeout_after_rollback" => {
            Some("no_dual_consumer_or_duplicate_closeout_after_rollback_ready")
        }
        "external_storage_signoff_for_restore_transfer" => {
            Some("external_storage_signoff_for_restore_transfer_ready")
        }
        "route_owner_manifest_restore_storage_flip" => {
            Some("route_owner_manifest_restore_storage_flip_ready")
        }
        _ => None,
    }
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

fn proof_row<'a>(
    rows: &'a [RestoreAfterEffectsAcceptanceProofRow],
    id: &str,
) -> Option<&'a RestoreAfterEffectsAcceptanceProofRow> {
    rows.iter().find(|row| row.id == id)
}

fn proof_row_ready(rows: &[RestoreAfterEffectsAcceptanceProofRow], id: &str) -> bool {
    proof_row(rows, id).is_some_and(|row| {
        row.ready
            && row.status == "ready"
            && expected_ready_key(id).is_some_and(|expected| row.ready_key == expected)
            && has_material_evidence(&row.evidence_ref)
            && has_material_evidence(&row.evidence_scope)
    })
}

fn missing_proof_rows(rows: &[RestoreAfterEffectsAcceptanceProofRow]) -> Vec<String> {
    REQUIRED_PROOF_ROWS
        .iter()
        .filter(|id| proof_row(rows, id).is_none())
        .map(|id| (*id).to_string())
        .collect()
}

fn nonclaims_preserved(non_claims: &[String]) -> bool {
    RESTORE_AFTER_EFFECTS_NON_CLAIMS
        .iter()
        .all(|required| non_claims.iter().any(|non_claim| non_claim == required))
}

pub fn materialize_restore_after_effects_acceptance_readiness_summary(
    request: RestoreAfterEffectsAcceptanceReadinessMaterializeRequest,
) -> RestoreAfterEffectsAcceptanceReadinessSummary {
    let non_claims = restore_after_effects_acceptance_non_claims();
    let missing_proof_rows = missing_proof_rows(&request.proof_rows);
    let required_proof_rows_present = missing_proof_rows.is_empty();
    let official_restore_worker_image_proof_ready =
        proof_row_ready(&request.proof_rows, "official_restore_worker_image_proof");
    let rust_restore_execution_effects_packet_ready =
        proof_row_ready(&request.proof_rows, "rust_restore_execution_effects_packet");
    let same_effects_python_rollback_visibility_ready = proof_row_ready(
        &request.proof_rows,
        "same_effects_python_rollback_visibility",
    );
    let no_dual_consumer_or_duplicate_closeout_after_rollback_ready = proof_row_ready(
        &request.proof_rows,
        "no_dual_consumer_or_duplicate_closeout_after_rollback",
    );
    let external_storage_signoff_for_restore_transfer_ready = proof_row_ready(
        &request.proof_rows,
        "external_storage_signoff_for_restore_transfer",
    );
    let route_owner_manifest_restore_storage_flip_ready = proof_row_ready(
        &request.proof_rows,
        "route_owner_manifest_restore_storage_flip",
    );
    let current_prerequisite_rows_ready = official_restore_worker_image_proof_ready
        && rust_restore_execution_effects_packet_ready
        && same_effects_python_rollback_visibility_ready
        && no_dual_consumer_or_duplicate_closeout_after_rollback_ready;
    let required_acceptance_rows_ready = current_prerequisite_rows_ready
        && external_storage_signoff_for_restore_transfer_ready
        && route_owner_manifest_restore_storage_flip_ready;
    let nonclaims_preserved = nonclaims_preserved(&non_claims);
    let restore_after_effects_rollback_acceptance_shape_ready = required_proof_rows_present
        && request.proof_shape_audit_coverage_ready
        && nonclaims_preserved;

    let conclusion = if required_acceptance_rows_ready {
        "Restore after-effects proof rows are all ready, but this remains proof-row readiness only: rollback-after-effects acceptance, upload extraction transfer, restore runtime handoff, storage/artifact handoff, broad /api cutover, and Python retirement are still false."
    } else if current_prerequisite_rows_ready {
        "Restore after-effects readiness has current narrow prerequisite rows, while external storage sign-off and route-owner manifest storage flip rows remain missing."
    } else {
        "Restore after-effects readiness is prerequisite-blocked; required current restore execution/visibility/no-dual rows are not all ready."
    };

    RestoreAfterEffectsAcceptanceReadinessSummary {
        summary_kind: "restore_after_effects_acceptance_readiness".to_string(),
        proof_rows: request.proof_rows,
        required_proof_rows: restore_after_effects_acceptance_required_proof_rows(),
        missing_proof_rows,
        proof_checks: RestoreAfterEffectsAcceptanceProofChecks {
            required_proof_rows_present,
            proof_shape_audit_coverage_ready: request.proof_shape_audit_coverage_ready,
            current_prerequisite_rows_ready,
            external_storage_signoff_for_restore_transfer_ready,
            route_owner_manifest_restore_storage_flip_ready,
            required_acceptance_rows_ready,
            nonclaims_preserved,
        },
        non_claims,
        stop_line: RestoreAfterEffectsAcceptanceStopLine {
            restore_after_effects_acceptance_readiness_truth_ready: true,
            restore_after_effects_rollback_acceptance_shape_ready,
            proof_shape_audit_coverage_ready: request.proof_shape_audit_coverage_ready,
            official_restore_worker_image_proof_ready,
            rust_restore_execution_effects_packet_ready,
            same_effects_python_rollback_visibility_ready,
            no_dual_consumer_or_duplicate_closeout_after_rollback_ready,
            external_storage_signoff_for_restore_transfer_ready,
            route_owner_manifest_restore_storage_flip_ready,
            rollback_after_rust_restore_effects_ready: false,
            uploads_extraction_owner_transfer_ready: false,
            restore_runtime_handoff_ready: false,
            storage_artifact_handoff_ready: false,
            broad_public_api_cutover_ready: false,
            python_retirement_ready: false,
        },
        owner_boundary: "Restore after-effects acceptance remains below rollback acceptance, uploads extraction owner transfer, restore runtime handoff, and storage/artifact handoff authority".to_string(),
        materializer_stop_line: RESTORE_AFTER_EFFECTS_ACCEPTANCE_READINESS_STOP_LINE.to_string(),
        conclusion: conclusion.to_string(),
    }
}

#[cfg(test)]
mod tests {
    use super::{
        RESTORE_AFTER_EFFECTS_ACCEPTANCE_READINESS_STOP_LINE,
        RestoreAfterEffectsAcceptanceReadinessMaterializeRequest,
        current_restore_after_effects_acceptance_proof_rows,
        materialize_restore_after_effects_acceptance_readiness_summary,
    };

    fn request_with_current_rows() -> RestoreAfterEffectsAcceptanceReadinessMaterializeRequest {
        RestoreAfterEffectsAcceptanceReadinessMaterializeRequest {
            proof_rows: current_restore_after_effects_acceptance_proof_rows(),
            proof_shape_audit_coverage_ready: true,
        }
    }

    #[test]
    fn materializes_current_prerequisite_rows_without_after_effects_acceptance_claims() {
        let summary = materialize_restore_after_effects_acceptance_readiness_summary(
            request_with_current_rows(),
        );

        assert_eq!(
            summary.summary_kind,
            "restore_after_effects_acceptance_readiness"
        );
        assert!(
            summary
                .stop_line
                .restore_after_effects_acceptance_readiness_truth_ready
        );
        assert!(
            summary
                .stop_line
                .restore_after_effects_rollback_acceptance_shape_ready
        );
        assert!(summary.proof_checks.current_prerequisite_rows_ready);
        assert!(
            !summary
                .stop_line
                .external_storage_signoff_for_restore_transfer_ready
        );
        assert!(
            !summary
                .stop_line
                .route_owner_manifest_restore_storage_flip_ready
        );
        assert!(!summary.stop_line.rollback_after_rust_restore_effects_ready);
        assert!(!summary.stop_line.uploads_extraction_owner_transfer_ready);
        assert!(!summary.stop_line.restore_runtime_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.broad_public_api_cutover_ready);
        assert!(!summary.stop_line.python_retirement_ready);
        assert!(
            summary
                .non_claims
                .contains(&"It does not prove rollback after Rust restore effects.".to_string())
        );
        assert!(
            summary
                .non_claims
                .contains(&"It does not prove Python retirement.".to_string())
        );
        assert_eq!(
            summary.materializer_stop_line,
            RESTORE_AFTER_EFFECTS_ACCEPTANCE_READINESS_STOP_LINE
        );
    }

    #[test]
    fn all_rows_ready_still_does_not_claim_live_handoff_or_retirement() {
        let mut request = request_with_current_rows();
        for row in &mut request.proof_rows {
            row.status = "ready".to_string();
            row.ready = true;
            if row.id == "external_storage_signoff_for_restore_transfer" {
                row.status_reason = "probe-only external storage signoff ready row".to_string();
            }
            if row.id == "route_owner_manifest_restore_storage_flip" {
                row.status_reason = "probe-only route-owner manifest flip ready row".to_string();
            }
        }
        let summary = materialize_restore_after_effects_acceptance_readiness_summary(request);

        assert!(summary.proof_checks.required_acceptance_rows_ready);
        assert!(
            summary
                .stop_line
                .external_storage_signoff_for_restore_transfer_ready
        );
        assert!(
            summary
                .stop_line
                .route_owner_manifest_restore_storage_flip_ready
        );
        assert!(!summary.stop_line.rollback_after_rust_restore_effects_ready);
        assert!(!summary.stop_line.uploads_extraction_owner_transfer_ready);
        assert!(!summary.stop_line.restore_runtime_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.broad_public_api_cutover_ready);
        assert!(!summary.stop_line.python_retirement_ready);
        assert!(summary.conclusion.contains("proof-row readiness only"));
    }

    #[test]
    fn ready_rows_reject_separator_only_refs_without_acceptance_or_handoff_claims() {
        let mut request = request_with_current_rows();
        for row in &mut request.proof_rows {
            row.status = "ready".to_string();
            row.ready = true;
            row.evidence_ref = " -- :: // __ ".to_string();
            row.evidence_scope = " -- :: // __ ".to_string();
        }

        let summary = materialize_restore_after_effects_acceptance_readiness_summary(request);

        assert!(summary.proof_checks.required_proof_rows_present);
        assert!(!summary.proof_checks.current_prerequisite_rows_ready);
        assert!(!summary.proof_checks.required_acceptance_rows_ready);
        assert!(!summary.stop_line.official_restore_worker_image_proof_ready);
        assert!(
            !summary
                .stop_line
                .rust_restore_execution_effects_packet_ready
        );
        assert!(
            !summary
                .stop_line
                .same_effects_python_rollback_visibility_ready
        );
        assert!(
            !summary
                .stop_line
                .no_dual_consumer_or_duplicate_closeout_after_rollback_ready
        );
        assert!(
            !summary
                .stop_line
                .external_storage_signoff_for_restore_transfer_ready
        );
        assert!(
            !summary
                .stop_line
                .route_owner_manifest_restore_storage_flip_ready
        );
        assert!(!summary.stop_line.rollback_after_rust_restore_effects_ready);
        assert!(!summary.stop_line.uploads_extraction_owner_transfer_ready);
        assert!(!summary.stop_line.restore_runtime_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.broad_public_api_cutover_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn missing_audit_coverage_blocks_shape_ready_but_not_truth_materialization() {
        let mut request = request_with_current_rows();
        request.proof_shape_audit_coverage_ready = false;
        let summary = materialize_restore_after_effects_acceptance_readiness_summary(request);

        assert!(
            summary
                .stop_line
                .restore_after_effects_acceptance_readiness_truth_ready
        );
        assert!(
            !summary
                .stop_line
                .restore_after_effects_rollback_acceptance_shape_ready
        );
        assert!(summary.proof_checks.current_prerequisite_rows_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
    }
}
