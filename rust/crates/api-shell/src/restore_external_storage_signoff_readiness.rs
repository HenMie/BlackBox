use serde::{Deserialize, Serialize};

use crate::restore_archive::{
    restore_artifact_summary_ref_shape_ready, restore_upload_effect_path_shape_ready,
};
use crate::restore_manifest_storage_flip_readiness::{
    ROLLBACK_AFTER_RUST_RESTORE_EFFECTS_ROW_ID, RestoreManifestStorageFlipDependencyRow,
    current_restore_manifest_storage_flip_dependency_rows,
    restore_manifest_storage_flip_required_dependency_rows,
    restore_manifest_storage_flip_rollback_after_effects_dependency_row,
};

pub const RESTORE_EXTERNAL_STORAGE_SIGNOFF_READINESS_STOP_LINE: &str = "Restore external storage sign-off readiness is Rust materialized proof-shape evidence only: it can bind current restore dependency rows and an optional external approver verdict for restore transfer scope, but it does not execute restore/import, flip route-owner manifest storage fields, transfer restore runtime ownership, transfer storage/artifact ownership, broaden /api, or retire Python.";

const REQUIRED_SIGNOFF_FIELDS: [&str; 13] = [
    "external_storage_approver_identity",
    "verdict",
    "verdict_date",
    "approved_restore_transfer_boundary",
    "accepted_restore_artifact_classes",
    "accepted_upload_effect_paths",
    "restore_execution_effects_packet_ref",
    "same_effects_visibility_packet_ref",
    "no_dual_closeout_observation_ref",
    "fallback_reextraction_observed",
    "orphan_upload_paths_observed",
    "remaining_preconditions",
    "route_owner_manifest_restore_storage_flip_ref",
];

const RESTORE_EXTERNAL_STORAGE_SIGNOFF_NON_CLAIMS: [&str; 10] = [
    "It does not prove external approver sign-off.",
    "It does not prove a live restore execution effects packet.",
    "It does not prove same-effects Python rollback visibility.",
    "It does not prove no-dual-consumer or duplicate-closeout observation after rollback.",
    "It does not prove restore storage/artifact owner transfer.",
    "It does not prove rollback after Rust restore effects.",
    "It does not prove restore runtime handoff.",
    "It does not prove route-owner manifest storage flip.",
    "It does not prove broad public /api cutover.",
    "It does not prove Python retirement.",
];

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreExternalStorageSignoffVerdict {
    pub external_storage_approver_identity: String,
    pub verdict: String,
    pub verdict_date: String,
    pub approved_restore_transfer_boundary: String,
    pub accepted_restore_artifact_classes: Vec<String>,
    pub accepted_upload_effect_paths: Vec<String>,
    pub restore_execution_effects_packet_ref: String,
    pub same_effects_visibility_packet_ref: String,
    pub no_dual_closeout_observation_ref: String,
    pub fallback_reextraction_observed: bool,
    pub orphan_upload_paths_observed: bool,
    pub remaining_preconditions: Vec<String>,
    pub route_owner_manifest_restore_storage_flip_ref: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreExternalStorageSignoffReadinessMaterializeRequest {
    pub dependency_rows: Vec<RestoreManifestStorageFlipDependencyRow>,
    #[serde(default)]
    pub rollback_after_rust_restore_effects_ref: String,
    #[serde(default)]
    pub signoff_verdict: Option<RestoreExternalStorageSignoffVerdict>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreExternalStorageSignoffDependencyChecks {
    pub required_dependency_rows_present: bool,
    pub dependency_rows_ready: bool,
    pub partial_restore_signoff_dependency_rows_ready: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreExternalStorageSignoffVerdictChecks {
    pub signoff_verdict_present: bool,
    pub signoff_verdict_field_shape_ready: bool,
    pub signoff_verdict_nonclaims_preserved: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreExternalStorageSignoffStopLine {
    pub restore_external_storage_signoff_readiness_truth_ready: bool,
    pub external_storage_signoff_for_restore_transfer_shape_ready: bool,
    pub external_storage_signoff_for_restore_transfer_ready: bool,
    pub external_storage_signoff_verdict_ready: bool,
    pub partial_restore_signoff_dependency_rows_ready: bool,
    pub official_restore_worker_image_proof_ready: bool,
    pub rust_restore_execution_effects_packet_ready: bool,
    pub same_effects_python_rollback_visibility_ready: bool,
    pub no_dual_consumer_or_duplicate_closeout_after_rollback_ready: bool,
    pub route_owner_manifest_restore_storage_flip_ready: bool,
    pub rollback_after_rust_restore_effects_ready: bool,
    pub restore_runtime_handoff_ready: bool,
    pub storage_artifact_handoff_ready: bool,
    pub broad_public_api_cutover_ready: bool,
    pub python_retirement_ready: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreExternalStorageSignoffReadinessSummary {
    pub summary_kind: String,
    pub dependency_rows: Vec<RestoreManifestStorageFlipDependencyRow>,
    pub required_dependency_rows: Vec<String>,
    pub missing_dependency_rows: Vec<String>,
    pub dependency_checks: RestoreExternalStorageSignoffDependencyChecks,
    pub signoff_verdict: Option<RestoreExternalStorageSignoffVerdict>,
    pub signoff_verdict_checks: RestoreExternalStorageSignoffVerdictChecks,
    pub required_signoff_fields: Vec<String>,
    pub non_claims: Vec<String>,
    pub stop_line: RestoreExternalStorageSignoffStopLine,
    pub owner_boundary: String,
    pub materializer_stop_line: String,
    pub conclusion: String,
}

pub fn restore_external_storage_signoff_required_fields() -> Vec<String> {
    REQUIRED_SIGNOFF_FIELDS
        .iter()
        .map(|field| (*field).to_string())
        .collect()
}

pub fn restore_external_storage_signoff_non_claims() -> Vec<String> {
    RESTORE_EXTERNAL_STORAGE_SIGNOFF_NON_CLAIMS
        .iter()
        .map(|non_claim| (*non_claim).to_string())
        .collect()
}

pub fn current_restore_external_storage_signoff_dependency_rows()
-> Vec<RestoreManifestStorageFlipDependencyRow> {
    current_restore_manifest_storage_flip_dependency_rows()
}

fn has_evidence(value: &str) -> bool {
    !value.trim().is_empty()
}

fn has_material(value: &str) -> bool {
    value
        .chars()
        .any(|character| character.is_ascii_alphanumeric())
}

fn has_material_evidence(value: &str) -> bool {
    has_evidence(value) && has_material(value)
}

fn date_shape_ready(value: &str) -> bool {
    let mut parts = value.split('-');
    let Some(year) = parts.next() else {
        return false;
    };
    let Some(month) = parts.next() else {
        return false;
    };
    let Some(day) = parts.next() else {
        return false;
    };

    parts.next().is_none()
        && year.len() == 4
        && month.len() == 2
        && day.len() == 2
        && year.chars().all(|character| character.is_ascii_digit())
        && month.chars().all(|character| character.is_ascii_digit())
        && day.chars().all(|character| character.is_ascii_digit())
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
        ROLLBACK_AFTER_RUST_RESTORE_EFFECTS_ROW_ID => {
            Some("rollback_after_rust_restore_effects_ready")
        }
        _ => None,
    }
}

fn dependency_row<'a>(
    rows: &'a [RestoreManifestStorageFlipDependencyRow],
    id: &str,
) -> Option<&'a RestoreManifestStorageFlipDependencyRow> {
    rows.iter().find(|row| row.id == id)
}

fn dependency_row_ready(rows: &[RestoreManifestStorageFlipDependencyRow], id: &str) -> bool {
    dependency_row(rows, id).is_some_and(|row| {
        row.ready
            && expected_ready_key(id).is_some_and(|expected| row.ready_key == expected)
            && has_material_evidence(&row.evidence_ref)
            && has_material_evidence(&row.evidence_scope)
    })
}

fn missing_dependency_rows(rows: &[RestoreManifestStorageFlipDependencyRow]) -> Vec<String> {
    restore_manifest_storage_flip_required_dependency_rows()
        .into_iter()
        .filter(|id| dependency_row(rows, id).is_none())
        .collect()
}

fn dependency_rows_ready(rows: &[RestoreManifestStorageFlipDependencyRow]) -> bool {
    restore_manifest_storage_flip_required_dependency_rows()
        .iter()
        .all(|id| dependency_row_ready(rows, id))
}

fn rows_with_rollback_after_effects_dependency(
    mut rows: Vec<RestoreManifestStorageFlipDependencyRow>,
    rollback_after_rust_restore_effects_ref: &str,
) -> Vec<RestoreManifestStorageFlipDependencyRow> {
    let Some(row) = restore_manifest_storage_flip_rollback_after_effects_dependency_row(
        rollback_after_rust_restore_effects_ref,
    ) else {
        return rows;
    };

    rows.retain(|existing| existing.id != ROLLBACK_AFTER_RUST_RESTORE_EFFECTS_ROW_ID);
    rows.push(row);
    rows
}

fn nonclaims_preserved(non_claims: &[String]) -> bool {
    RESTORE_EXTERNAL_STORAGE_SIGNOFF_NON_CLAIMS
        .iter()
        .all(|required| non_claims.iter().any(|non_claim| non_claim == required))
}

fn signoff_verdict_field_shape_ready(
    verdict: Option<&RestoreExternalStorageSignoffVerdict>,
) -> bool {
    let Some(verdict) = verdict else {
        return false;
    };

    has_evidence(&verdict.external_storage_approver_identity)
        && has_material(&verdict.external_storage_approver_identity)
        && verdict.verdict == "approved"
        && has_evidence(&verdict.verdict_date)
        && has_material(&verdict.verdict_date)
        && date_shape_ready(&verdict.verdict_date)
        && verdict
            .approved_restore_transfer_boundary
            .to_lowercase()
            .contains("restore")
        && verdict
            .accepted_restore_artifact_classes
            .iter()
            .any(|artifact_class| artifact_class == "restore_artifact")
        && !verdict.accepted_upload_effect_paths.is_empty()
        && verdict
            .accepted_upload_effect_paths
            .iter()
            .all(|path| has_material_evidence(path) && restore_upload_effect_path_shape_ready(path))
        && has_evidence(&verdict.restore_execution_effects_packet_ref)
        && has_material_evidence(&verdict.restore_execution_effects_packet_ref)
        && restore_artifact_summary_ref_shape_ready(&verdict.restore_execution_effects_packet_ref)
        && has_evidence(&verdict.same_effects_visibility_packet_ref)
        && has_material_evidence(&verdict.same_effects_visibility_packet_ref)
        && restore_artifact_summary_ref_shape_ready(&verdict.same_effects_visibility_packet_ref)
        && has_evidence(&verdict.no_dual_closeout_observation_ref)
        && has_material_evidence(&verdict.no_dual_closeout_observation_ref)
        && restore_artifact_summary_ref_shape_ready(&verdict.no_dual_closeout_observation_ref)
        && !verdict.fallback_reextraction_observed
        && !verdict.orphan_upload_paths_observed
        && verdict.remaining_preconditions.is_empty()
        && has_evidence(&verdict.route_owner_manifest_restore_storage_flip_ref)
        && has_material_evidence(&verdict.route_owner_manifest_restore_storage_flip_ref)
        && restore_artifact_summary_ref_shape_ready(
            &verdict.route_owner_manifest_restore_storage_flip_ref,
        )
}

pub fn materialize_restore_external_storage_signoff_readiness_summary(
    request: RestoreExternalStorageSignoffReadinessMaterializeRequest,
) -> RestoreExternalStorageSignoffReadinessSummary {
    let non_claims = restore_external_storage_signoff_non_claims();
    let dependency_rows = rows_with_rollback_after_effects_dependency(
        request.dependency_rows,
        &request.rollback_after_rust_restore_effects_ref,
    );
    let missing_dependency_rows = missing_dependency_rows(&dependency_rows);
    let required_dependency_rows_present = missing_dependency_rows.is_empty();
    let dependency_rows_ready = dependency_rows_ready(&dependency_rows);
    let signoff_verdict_present = request.signoff_verdict.is_some();
    let signoff_verdict_field_shape_ready =
        signoff_verdict_field_shape_ready(request.signoff_verdict.as_ref());
    let signoff_verdict_nonclaims_preserved = nonclaims_preserved(&non_claims);
    let external_storage_signoff_verdict_ready =
        signoff_verdict_field_shape_ready && signoff_verdict_nonclaims_preserved;
    let external_storage_signoff_for_restore_transfer_ready =
        dependency_rows_ready && external_storage_signoff_verdict_ready;
    let official_restore_worker_image_proof_ready =
        dependency_row_ready(&dependency_rows, "official_restore_worker_image_proof");
    let rust_restore_execution_effects_packet_ready =
        dependency_row_ready(&dependency_rows, "rust_restore_execution_effects_packet");
    let same_effects_python_rollback_visibility_ready =
        dependency_row_ready(&dependency_rows, "same_effects_python_rollback_visibility");
    let no_dual_consumer_or_duplicate_closeout_after_rollback_ready = dependency_row_ready(
        &dependency_rows,
        "no_dual_consumer_or_duplicate_closeout_after_rollback",
    );
    let rollback_after_rust_restore_effects_ready =
        dependency_row_ready(&dependency_rows, ROLLBACK_AFTER_RUST_RESTORE_EFFECTS_ROW_ID);

    let conclusion = if external_storage_signoff_for_restore_transfer_ready {
        "Restore external storage sign-off verdict is shape-valid and dependency-bound, but this remains sign-off proof only: route-owner manifest flip, rollback-after-effects acceptance, restore runtime handoff, storage/artifact handoff, broad /api cutover, and Python retirement are still false."
    } else if dependency_rows_ready {
        "Restore external storage sign-off readiness has current partial dependency rows, but a valid external approver verdict is still missing."
    } else {
        "Restore external storage sign-off readiness is dependency-blocked; required restore execution, rollback visibility, and no-dual rows are not all bound."
    };

    RestoreExternalStorageSignoffReadinessSummary {
        summary_kind: "restore_external_storage_signoff_readiness".to_string(),
        dependency_rows,
        required_dependency_rows: restore_manifest_storage_flip_required_dependency_rows(),
        missing_dependency_rows,
        dependency_checks: RestoreExternalStorageSignoffDependencyChecks {
            required_dependency_rows_present,
            dependency_rows_ready,
            partial_restore_signoff_dependency_rows_ready: dependency_rows_ready,
        },
        signoff_verdict: request.signoff_verdict,
        signoff_verdict_checks: RestoreExternalStorageSignoffVerdictChecks {
            signoff_verdict_present,
            signoff_verdict_field_shape_ready,
            signoff_verdict_nonclaims_preserved,
        },
        required_signoff_fields: restore_external_storage_signoff_required_fields(),
        non_claims,
        stop_line: RestoreExternalStorageSignoffStopLine {
            restore_external_storage_signoff_readiness_truth_ready: true,
            external_storage_signoff_for_restore_transfer_shape_ready: true,
            external_storage_signoff_for_restore_transfer_ready,
            external_storage_signoff_verdict_ready,
            partial_restore_signoff_dependency_rows_ready: dependency_rows_ready,
            official_restore_worker_image_proof_ready,
            rust_restore_execution_effects_packet_ready,
            same_effects_python_rollback_visibility_ready,
            no_dual_consumer_or_duplicate_closeout_after_rollback_ready,
            route_owner_manifest_restore_storage_flip_ready: false,
            rollback_after_rust_restore_effects_ready,
            restore_runtime_handoff_ready: false,
            storage_artifact_handoff_ready: false,
            broad_public_api_cutover_ready: false,
            python_retirement_ready: false,
        },
        owner_boundary: "Restore external storage sign-off remains below route-owner manifest storage flip, restore runtime handoff, and storage/artifact handoff authority".to_string(),
        materializer_stop_line: RESTORE_EXTERNAL_STORAGE_SIGNOFF_READINESS_STOP_LINE.to_string(),
        conclusion: conclusion.to_string(),
    }
}

#[cfg(test)]
mod tests {
    use super::{
        RESTORE_EXTERNAL_STORAGE_SIGNOFF_READINESS_STOP_LINE,
        RestoreExternalStorageSignoffReadinessMaterializeRequest,
        RestoreExternalStorageSignoffVerdict,
        current_restore_external_storage_signoff_dependency_rows,
        materialize_restore_external_storage_signoff_readiness_summary,
    };

    fn sample_verdict() -> RestoreExternalStorageSignoffVerdict {
        RestoreExternalStorageSignoffVerdict {
            external_storage_approver_identity: "storage-reviewer".to_string(),
            verdict: "approved".to_string(),
            verdict_date: "2026-06-02".to_string(),
            approved_restore_transfer_boundary: "restore/upload extraction transfer boundary"
                .to_string(),
            accepted_restore_artifact_classes: vec!["restore_artifact".to_string()],
            accepted_upload_effect_paths: vec!["uploads/restore/sample.png".to_string()],
            restore_execution_effects_packet_ref:
                ".omx/artifacts/restore-execution-effects-live-packet-current/summary.json"
                    .to_string(),
            same_effects_visibility_packet_ref:
                ".omx/artifacts/restore-same-effects-python-rollback-visibility-current/summary.json"
                    .to_string(),
            no_dual_closeout_observation_ref:
                ".omx/artifacts/restore-no-dual-closeout-after-rollback-current/summary.json"
                    .to_string(),
            fallback_reextraction_observed: false,
            orphan_upload_paths_observed: false,
            remaining_preconditions: vec![],
            route_owner_manifest_restore_storage_flip_ref:
                ".omx/artifacts/restore-manifest-storage-flip-current/summary.json".to_string(),
        }
    }

    fn request_with_current_rows() -> RestoreExternalStorageSignoffReadinessMaterializeRequest {
        RestoreExternalStorageSignoffReadinessMaterializeRequest {
            dependency_rows: current_restore_external_storage_signoff_dependency_rows(),
            rollback_after_rust_restore_effects_ref: String::new(),
            signoff_verdict: None,
        }
    }

    #[test]
    fn materializes_current_dependency_rows_without_external_signoff_claims() {
        let summary = materialize_restore_external_storage_signoff_readiness_summary(
            request_with_current_rows(),
        );

        assert_eq!(
            summary.summary_kind,
            "restore_external_storage_signoff_readiness"
        );
        assert!(
            summary
                .stop_line
                .restore_external_storage_signoff_readiness_truth_ready
        );
        assert!(
            summary
                .stop_line
                .external_storage_signoff_for_restore_transfer_shape_ready
        );
        assert!(summary.dependency_checks.dependency_rows_ready);
        assert!(!summary.stop_line.external_storage_signoff_verdict_ready);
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
        assert!(!summary.stop_line.restore_runtime_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.broad_public_api_cutover_ready);
        assert!(!summary.stop_line.python_retirement_ready);
        assert!(
            summary
                .non_claims
                .contains(&"It does not prove external approver sign-off.".to_string())
        );
        assert!(
            summary
                .non_claims
                .contains(&"It does not prove Python retirement.".to_string())
        );
        assert_eq!(
            summary.materializer_stop_line,
            RESTORE_EXTERNAL_STORAGE_SIGNOFF_READINESS_STOP_LINE
        );
    }

    #[test]
    fn valid_verdict_can_ready_signoff_but_not_manifest_or_handoff() {
        let mut request = request_with_current_rows();
        request.signoff_verdict = Some(sample_verdict());
        let summary = materialize_restore_external_storage_signoff_readiness_summary(request);

        assert!(
            summary
                .signoff_verdict_checks
                .signoff_verdict_field_shape_ready
        );
        assert!(summary.stop_line.external_storage_signoff_verdict_ready);
        assert!(
            summary
                .stop_line
                .external_storage_signoff_for_restore_transfer_ready
        );
        assert!(
            !summary
                .stop_line
                .route_owner_manifest_restore_storage_flip_ready
        );
        assert!(!summary.stop_line.rollback_after_rust_restore_effects_ready);
        assert!(!summary.stop_line.restore_runtime_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.broad_public_api_cutover_ready);
        assert!(!summary.stop_line.python_retirement_ready);
        assert!(summary.conclusion.contains("sign-off proof only"));
    }

    #[test]
    fn explicit_rollback_after_effects_ref_emits_dependency_row_without_signoff_claims() {
        let mut request = request_with_current_rows();
        request.rollback_after_rust_restore_effects_ref =
            ".omx/artifacts/restore-after-effects-rollback-current/summary.json".to_string();

        let summary = materialize_restore_external_storage_signoff_readiness_summary(request);
        let rollback_row = summary
            .dependency_rows
            .iter()
            .find(|row| row.id == "rollback_after_rust_restore_effects")
            .expect("rollback-after-effects row should be emitted");

        assert!(rollback_row.ready);
        assert_eq!(
            rollback_row.ready_key,
            "rollback_after_rust_restore_effects_ready"
        );
        assert_eq!(
            rollback_row.evidence_ref,
            ".omx/artifacts/restore-after-effects-rollback-current/summary.json"
        );
        assert!(summary.stop_line.rollback_after_rust_restore_effects_ready);
        assert!(!summary.stop_line.external_storage_signoff_verdict_ready);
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
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn signoff_verdict_rejects_remaining_preconditions_or_orphans() {
        let mut verdict = sample_verdict();
        verdict.remaining_preconditions = vec!["rollback drill still pending".to_string()];
        verdict.orphan_upload_paths_observed = true;
        let mut request = request_with_current_rows();
        request.signoff_verdict = Some(verdict);
        let summary = materialize_restore_external_storage_signoff_readiness_summary(request);

        assert!(
            !summary
                .signoff_verdict_checks
                .signoff_verdict_field_shape_ready
        );
        assert!(!summary.stop_line.external_storage_signoff_verdict_ready);
        assert!(
            !summary
                .stop_line
                .external_storage_signoff_for_restore_transfer_ready
        );
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
    }

    #[test]
    fn signoff_verdict_requires_restore_artifact_class() {
        let mut verdict = sample_verdict();
        verdict.accepted_restore_artifact_classes = vec!["backup_artifact".to_string()];
        let mut request = request_with_current_rows();
        request.signoff_verdict = Some(verdict);
        let summary = materialize_restore_external_storage_signoff_readiness_summary(request);

        assert!(
            !summary
                .signoff_verdict_checks
                .signoff_verdict_field_shape_ready
        );
        assert!(!summary.stop_line.external_storage_signoff_verdict_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
    }

    #[test]
    fn signoff_verdict_rejects_separator_only_approver_identity_or_date() {
        let mut verdict = sample_verdict();
        verdict.external_storage_approver_identity = ":::".to_string();
        verdict.verdict_date = "---".to_string();
        let mut request = request_with_current_rows();
        request.signoff_verdict = Some(verdict);
        let summary = materialize_restore_external_storage_signoff_readiness_summary(request);

        assert!(
            !summary
                .signoff_verdict_checks
                .signoff_verdict_field_shape_ready
        );
        assert!(!summary.stop_line.external_storage_signoff_verdict_ready);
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
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
    }

    #[test]
    fn dependency_rows_reject_separator_only_refs_without_signoff_or_handoff_claims() {
        let mut rows = current_restore_external_storage_signoff_dependency_rows();
        for row in &mut rows {
            row.evidence_ref = " -- :: // __ ".to_string();
            row.evidence_scope = " -- :: // __ ".to_string();
        }
        let summary = materialize_restore_external_storage_signoff_readiness_summary(
            RestoreExternalStorageSignoffReadinessMaterializeRequest {
                dependency_rows: rows,
                rollback_after_rust_restore_effects_ref: String::new(),
                signoff_verdict: None,
            },
        );

        assert!(summary.dependency_checks.required_dependency_rows_present);
        assert!(!summary.dependency_checks.dependency_rows_ready);
        assert!(
            !summary
                .dependency_checks
                .partial_restore_signoff_dependency_rows_ready
        );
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
        assert!(!summary.stop_line.external_storage_signoff_verdict_ready);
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
        assert!(!summary.stop_line.restore_runtime_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.broad_public_api_cutover_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn signoff_verdict_rejects_separator_only_upload_paths_and_refs() {
        let mut verdict = sample_verdict();
        verdict.accepted_upload_effect_paths = vec!["///".to_string()];
        verdict.restore_execution_effects_packet_ref = "::".to_string();
        verdict.same_effects_visibility_packet_ref = "--".to_string();
        verdict.no_dual_closeout_observation_ref = "//".to_string();
        verdict.route_owner_manifest_restore_storage_flip_ref = "...".to_string();
        let mut request = request_with_current_rows();
        request.signoff_verdict = Some(verdict);
        let summary = materialize_restore_external_storage_signoff_readiness_summary(request);

        assert!(
            !summary
                .signoff_verdict_checks
                .signoff_verdict_field_shape_ready
        );
        assert!(!summary.stop_line.external_storage_signoff_verdict_ready);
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
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
    }

    #[test]
    fn signoff_verdict_rejects_material_non_artifact_summary_refs() {
        let mut verdict = sample_verdict();
        verdict.restore_execution_effects_packet_ref = "restore-execution/summary.json".to_string();
        verdict.same_effects_visibility_packet_ref = "restore-visibility/summary.json".to_string();
        verdict.no_dual_closeout_observation_ref = "restore-no-dual/summary.json".to_string();
        let mut request = request_with_current_rows();
        request.signoff_verdict = Some(verdict);
        let summary = materialize_restore_external_storage_signoff_readiness_summary(request);

        assert!(
            !summary
                .signoff_verdict_checks
                .signoff_verdict_field_shape_ready
        );
        assert!(!summary.stop_line.external_storage_signoff_verdict_ready);
        assert!(
            !summary
                .stop_line
                .external_storage_signoff_for_restore_transfer_ready
        );
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn signoff_verdict_rejects_traversing_upload_effect_path() {
        let mut verdict = sample_verdict();
        verdict.accepted_upload_effect_paths = vec!["uploads/../escape.txt".to_string()];
        let mut request = request_with_current_rows();
        request.signoff_verdict = Some(verdict);
        let summary = materialize_restore_external_storage_signoff_readiness_summary(request);

        assert!(
            !summary
                .signoff_verdict_checks
                .signoff_verdict_field_shape_ready
        );
        assert!(!summary.stop_line.external_storage_signoff_verdict_ready);
        assert!(
            !summary
                .stop_line
                .external_storage_signoff_for_restore_transfer_ready
        );
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
    }

    #[test]
    fn signoff_verdict_rejects_docs_path_or_non_artifact_summary_refs() {
        let mut verdict = sample_verdict();
        verdict.restore_execution_effects_packet_ref = "restore-execution/summary.json".to_string();
        verdict.same_effects_visibility_packet_ref = "restore-visibility/summary.json".to_string();
        verdict.no_dual_closeout_observation_ref = "restore-no-dual/summary.json".to_string();
        verdict.route_owner_manifest_restore_storage_flip_ref =
            "docs/backend-rust/route-owner-manifest-v0.md".to_string();
        let mut request = request_with_current_rows();
        request.signoff_verdict = Some(verdict);
        let summary = materialize_restore_external_storage_signoff_readiness_summary(request);

        assert!(
            !summary
                .signoff_verdict_checks
                .signoff_verdict_field_shape_ready
        );
        assert!(!summary.stop_line.external_storage_signoff_verdict_ready);
        assert!(
            !summary
                .stop_line
                .external_storage_signoff_for_restore_transfer_ready
        );
    }
}
