use serde::{Deserialize, Serialize};

use crate::restore_archive::{
    restore_artifact_summary_ref_shape_ready, restore_upload_effect_path_shape_ready,
};

pub const RESTORE_MANIFEST_STORAGE_FLIP_READINESS_STOP_LINE: &str = "Restore route-owner manifest storage-flip readiness is Rust materialized proof-shape evidence only: it can bind current restore dependency rows, external sign-off references, rollback-after-effects references, and an optional accepted manifest flip packet, but it does not execute restore/import, transfer restore runtime ownership, transfer storage/artifact ownership, broaden /api, or retire Python.";

const REQUIRED_DEPENDENCY_ROWS: [&str; 4] = [
    "official_restore_worker_image_proof",
    "rust_restore_execution_effects_packet",
    "same_effects_python_rollback_visibility",
    "no_dual_consumer_or_duplicate_closeout_after_rollback",
];
pub const ROLLBACK_AFTER_RUST_RESTORE_EFFECTS_ROW_ID: &str = "rollback_after_rust_restore_effects";

const REQUIRED_ACCEPTED_EVIDENCE_TERMS: [&str; 4] = [
    "rust_restore_execution_effects_packet",
    "same_effects_python_rollback_visibility",
    "no_dual_consumer_or_duplicate_closeout_after_rollback",
    "external_storage_signoff_for_restore_transfer",
];

const REQUIRED_MANIFEST_FLIP_FIELDS: [&str; 16] = [
    "route_family",
    "traffic_owner",
    "db_write_owner",
    "job_emitter_owner",
    "scheduler_owner",
    "storage_artifact_owner",
    "rollback_target",
    "accepted_evidence_refs",
    "restore_execution_effects_packet_ref",
    "same_effects_visibility_packet_ref",
    "no_dual_closeout_observation_ref",
    "accepted_upload_effect_paths",
    "fallback_reextraction_observed",
    "orphan_upload_paths_observed",
    "approval_ref",
    "audit_command",
];

const RESTORE_MANIFEST_STORAGE_FLIP_NON_CLAIMS: [&str; 10] = [
    "It does not prove route-owner manifest storage flip.",
    "It does not prove external storage sign-off.",
    "It does not prove a live restore execution effects packet.",
    "It does not prove same-effects Python rollback visibility.",
    "It does not prove no-dual-consumer or duplicate-closeout observation after rollback.",
    "It does not prove rollback after Rust restore effects.",
    "It does not prove restore runtime handoff.",
    "It does not prove storage/artifact ownership handoff.",
    "It does not prove broad public /api cutover.",
    "It does not prove Python retirement.",
];

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreManifestStorageFlipDependencyRow {
    pub id: String,
    pub ready: bool,
    pub ready_key: String,
    pub evidence_ref: String,
    pub evidence_scope: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreManifestStorageFlipPacketStopLine {
    pub route_owner_manifest_restore_storage_flip_ready: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreManifestStorageFlipPacket {
    pub route_family: String,
    pub traffic_owner: String,
    pub db_write_owner: String,
    pub job_emitter_owner: String,
    pub scheduler_owner: String,
    pub storage_artifact_owner: String,
    pub rollback_target: String,
    pub accepted_evidence_refs: Vec<String>,
    pub restore_execution_effects_packet_ref: String,
    pub same_effects_visibility_packet_ref: String,
    pub no_dual_closeout_observation_ref: String,
    pub accepted_upload_effect_paths: Vec<String>,
    pub fallback_reextraction_observed: bool,
    pub orphan_upload_paths_observed: bool,
    pub approval_ref: String,
    pub audit_command: String,
    pub stop_line: RestoreManifestStorageFlipPacketStopLine,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreManifestStorageFlipReadinessMaterializeRequest {
    pub dependency_rows: Vec<RestoreManifestStorageFlipDependencyRow>,
    #[serde(default)]
    pub external_storage_signoff_for_restore_transfer_ref: String,
    #[serde(default)]
    pub rollback_after_rust_restore_effects_ref: String,
    #[serde(default)]
    pub manifest_flip_packet: Option<RestoreManifestStorageFlipPacket>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreManifestStorageFlipDependencyChecks {
    pub required_dependency_rows_present: bool,
    pub dependency_rows_ready: bool,
    pub external_storage_signoff_for_restore_transfer_ready: bool,
    pub rollback_after_rust_restore_effects_ready: bool,
    pub manifest_flip_dependency_acceptance_ready: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreManifestStorageFlipPacketChecks {
    pub manifest_flip_packet_present: bool,
    pub manifest_flip_field_shape_ready: bool,
    pub manifest_flip_nonclaims_preserved: bool,
    pub candidate_packet_accepted: bool,
    pub candidate_packet_not_accepted: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreManifestStorageFlipStopLine {
    pub restore_manifest_storage_flip_readiness_truth_ready: bool,
    pub route_owner_manifest_restore_storage_flip_shape_ready: bool,
    pub route_owner_manifest_restore_storage_flip_ready: bool,
    pub external_storage_signoff_for_restore_transfer_ready: bool,
    pub rollback_after_rust_restore_effects_ready: bool,
    pub official_restore_worker_image_proof_ready: bool,
    pub rust_restore_execution_effects_packet_ready: bool,
    pub same_effects_python_rollback_visibility_ready: bool,
    pub no_dual_consumer_or_duplicate_closeout_after_rollback_ready: bool,
    pub restore_runtime_handoff_ready: bool,
    pub storage_artifact_handoff_ready: bool,
    pub broad_public_api_cutover_ready: bool,
    pub python_retirement_ready: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreManifestStorageFlipReadinessSummary {
    pub summary_kind: String,
    pub dependency_rows: Vec<RestoreManifestStorageFlipDependencyRow>,
    pub required_dependency_rows: Vec<String>,
    pub missing_dependency_rows: Vec<String>,
    pub dependency_checks: RestoreManifestStorageFlipDependencyChecks,
    pub manifest_flip_packet: Option<RestoreManifestStorageFlipPacket>,
    pub manifest_flip_packet_checks: RestoreManifestStorageFlipPacketChecks,
    pub required_manifest_flip_fields: Vec<String>,
    pub non_claims: Vec<String>,
    pub stop_line: RestoreManifestStorageFlipStopLine,
    pub owner_boundary: String,
    pub materializer_stop_line: String,
    pub conclusion: String,
}

pub fn restore_manifest_storage_flip_required_dependency_rows() -> Vec<String> {
    REQUIRED_DEPENDENCY_ROWS
        .iter()
        .map(|row| (*row).to_string())
        .collect()
}

pub fn restore_manifest_storage_flip_required_fields() -> Vec<String> {
    REQUIRED_MANIFEST_FLIP_FIELDS
        .iter()
        .map(|field| (*field).to_string())
        .collect()
}

pub fn restore_manifest_storage_flip_non_claims() -> Vec<String> {
    RESTORE_MANIFEST_STORAGE_FLIP_NON_CLAIMS
        .iter()
        .map(|non_claim| (*non_claim).to_string())
        .collect()
}

pub fn current_restore_manifest_storage_flip_dependency_rows()
-> Vec<RestoreManifestStorageFlipDependencyRow> {
    vec![
        RestoreManifestStorageFlipDependencyRow {
            id: "official_restore_worker_image_proof".to_string(),
            ready: true,
            ready_key: "official_restore_worker_image_proof_ready".to_string(),
            evidence_ref: ".omx/artifacts/restore-execution-effects-live-packet-current/summary.json"
                .to_string(),
            evidence_scope:
                "current live restore-worker image/process proof from execution packet".to_string(),
        },
        RestoreManifestStorageFlipDependencyRow {
            id: "rust_restore_execution_effects_packet".to_string(),
            ready: true,
            ready_key: "rust_restore_execution_effects_packet_ready".to_string(),
            evidence_ref: ".omx/artifacts/restore-execution-effects-live-packet-current/summary.json"
                .to_string(),
            evidence_scope: "current Rust restore execution-effects packet only".to_string(),
        },
        RestoreManifestStorageFlipDependencyRow {
            id: "same_effects_python_rollback_visibility".to_string(),
            ready: true,
            ready_key: "same_effects_python_rollback_visibility_ready".to_string(),
            evidence_ref:
                ".omx/artifacts/restore-same-effects-python-rollback-visibility-current/summary.json"
                    .to_string(),
            evidence_scope: "current same-effects Python rollback visibility packet only".to_string(),
        },
        RestoreManifestStorageFlipDependencyRow {
            id: "no_dual_consumer_or_duplicate_closeout_after_rollback".to_string(),
            ready: true,
            ready_key: "no_dual_consumer_or_duplicate_closeout_after_rollback_ready".to_string(),
            evidence_ref:
                ".omx/artifacts/restore-no-dual-closeout-after-rollback-current/summary.json"
                    .to_string(),
            evidence_scope: "current no-dual / duplicate-closeout observation only".to_string(),
        },
    ]
}

pub fn restore_manifest_storage_flip_rollback_after_effects_dependency_row(
    rollback_after_rust_restore_effects_ref: &str,
) -> Option<RestoreManifestStorageFlipDependencyRow> {
    if !has_evidence(rollback_after_rust_restore_effects_ref) {
        return None;
    }

    let ready = has_material_evidence(rollback_after_rust_restore_effects_ref)
        && restore_artifact_summary_ref_shape_ready(rollback_after_rust_restore_effects_ref);
    Some(RestoreManifestStorageFlipDependencyRow {
        id: ROLLBACK_AFTER_RUST_RESTORE_EFFECTS_ROW_ID.to_string(),
        ready,
        ready_key: "rollback_after_rust_restore_effects_ready".to_string(),
        evidence_ref: rollback_after_rust_restore_effects_ref.to_string(),
        evidence_scope:
            "current restore-after-effects rollback packet only; not external sign-off, manifest flip, restore runtime handoff, storage/artifact handoff, or Python retirement"
                .to_string(),
    })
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

fn required_row_ready_key(row_id: &str) -> Option<&'static str> {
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

fn dependency_row_is_ready(rows: &[RestoreManifestStorageFlipDependencyRow], id: &str) -> bool {
    dependency_row(rows, id).is_some_and(|row| {
        row.ready
            && required_row_ready_key(id).is_some_and(|ready_key| row.ready_key == ready_key)
            && has_material_evidence(&row.evidence_ref)
            && has_material_evidence(&row.evidence_scope)
    })
}

fn missing_dependency_rows(rows: &[RestoreManifestStorageFlipDependencyRow]) -> Vec<String> {
    REQUIRED_DEPENDENCY_ROWS
        .iter()
        .filter(|id| dependency_row(rows, id).is_none())
        .map(|id| (*id).to_string())
        .collect()
}

fn dependency_rows_ready(rows: &[RestoreManifestStorageFlipDependencyRow]) -> bool {
    REQUIRED_DEPENDENCY_ROWS
        .iter()
        .all(|id| dependency_row_is_ready(rows, id))
}

fn row_ready(rows: &[RestoreManifestStorageFlipDependencyRow], id: &str) -> bool {
    dependency_row_is_ready(rows, id)
}

fn nonclaims_preserved(non_claims: &[String]) -> bool {
    RESTORE_MANIFEST_STORAGE_FLIP_NON_CLAIMS
        .iter()
        .all(|required| non_claims.iter().any(|non_claim| non_claim == required))
}

fn accepted_evidence_refs_contain_required_terms(refs: &[String]) -> bool {
    if refs.is_empty()
        || !refs.iter().all(|reference| {
            has_material_evidence(reference) && restore_artifact_summary_ref_shape_ready(reference)
        })
    {
        return false;
    }

    let haystack = refs.join(" ");
    REQUIRED_ACCEPTED_EVIDENCE_TERMS
        .iter()
        .all(|term| accepted_evidence_ref_term_or_alias_present(&haystack, term))
}

fn accepted_evidence_ref_term_or_alias_present(haystack: &str, term: &str) -> bool {
    haystack.contains(term)
        || match term {
            "rust_restore_execution_effects_packet" => {
                haystack.contains("restore-execution-effects-live-packet-current")
            }
            "same_effects_python_rollback_visibility" => {
                haystack.contains("restore-same-effects-python-rollback-visibility-current")
            }
            "no_dual_consumer_or_duplicate_closeout_after_rollback" => {
                haystack.contains("restore-no-dual-closeout-after-rollback-current")
            }
            "external_storage_signoff_for_restore_transfer" => {
                haystack.contains("restore-external-storage-signoff-current")
            }
            _ => false,
        }
}

fn manifest_flip_packet_field_shape_ready(
    packet: Option<&RestoreManifestStorageFlipPacket>,
) -> bool {
    let Some(packet) = packet else {
        return false;
    };

    packet.route_family.to_lowercase().contains("restore")
        && has_material_evidence(&packet.traffic_owner)
        && has_material_evidence(&packet.db_write_owner)
        && has_material_evidence(&packet.job_emitter_owner)
        && has_material_evidence(&packet.scheduler_owner)
        && packet.storage_artifact_owner == "Rust"
        && packet.rollback_target == "Python"
        && accepted_evidence_refs_contain_required_terms(&packet.accepted_evidence_refs)
        && has_material_evidence(&packet.restore_execution_effects_packet_ref)
        && restore_artifact_summary_ref_shape_ready(&packet.restore_execution_effects_packet_ref)
        && has_material_evidence(&packet.same_effects_visibility_packet_ref)
        && restore_artifact_summary_ref_shape_ready(&packet.same_effects_visibility_packet_ref)
        && has_material_evidence(&packet.no_dual_closeout_observation_ref)
        && restore_artifact_summary_ref_shape_ready(&packet.no_dual_closeout_observation_ref)
        && !packet.accepted_upload_effect_paths.is_empty()
        && packet
            .accepted_upload_effect_paths
            .iter()
            .all(|path| has_material_evidence(path) && restore_upload_effect_path_shape_ready(path))
        && !packet.fallback_reextraction_observed
        && !packet.orphan_upload_paths_observed
        && has_material_evidence(&packet.approval_ref)
        && restore_artifact_summary_ref_shape_ready(&packet.approval_ref)
        && packet
            .audit_command
            .contains("audit_backend_rust_restore_manifest_storage_flip_truth.py")
        && packet
            .stop_line
            .route_owner_manifest_restore_storage_flip_ready
}

pub fn materialize_restore_manifest_storage_flip_readiness_summary(
    request: RestoreManifestStorageFlipReadinessMaterializeRequest,
) -> RestoreManifestStorageFlipReadinessSummary {
    let non_claims = restore_manifest_storage_flip_non_claims();
    let dependency_rows = rows_with_rollback_after_effects_dependency(
        request.dependency_rows,
        &request.rollback_after_rust_restore_effects_ref,
    );
    let missing_dependency_rows = missing_dependency_rows(&dependency_rows);
    let required_dependency_rows_present = missing_dependency_rows.is_empty();
    let dependency_rows_ready = dependency_rows_ready(&dependency_rows);
    let external_storage_signoff_for_restore_transfer_ready =
        has_material_evidence(&request.external_storage_signoff_for_restore_transfer_ref)
            && restore_artifact_summary_ref_shape_ready(
                &request.external_storage_signoff_for_restore_transfer_ref,
            );
    let rollback_after_rust_restore_effects_ready =
        dependency_row_is_ready(&dependency_rows, ROLLBACK_AFTER_RUST_RESTORE_EFFECTS_ROW_ID);
    let manifest_flip_dependency_acceptance_ready = dependency_rows_ready
        && external_storage_signoff_for_restore_transfer_ready
        && rollback_after_rust_restore_effects_ready;
    let manifest_flip_packet_present = request.manifest_flip_packet.is_some();
    let manifest_flip_field_shape_ready =
        manifest_flip_packet_field_shape_ready(request.manifest_flip_packet.as_ref());
    let manifest_flip_nonclaims_preserved = nonclaims_preserved(&non_claims);
    let route_owner_manifest_restore_storage_flip_ready = manifest_flip_dependency_acceptance_ready
        && manifest_flip_field_shape_ready
        && manifest_flip_nonclaims_preserved;
    let official_restore_worker_image_proof_ready =
        row_ready(&dependency_rows, "official_restore_worker_image_proof");
    let rust_restore_execution_effects_packet_ready =
        row_ready(&dependency_rows, "rust_restore_execution_effects_packet");
    let same_effects_python_rollback_visibility_ready =
        row_ready(&dependency_rows, "same_effects_python_rollback_visibility");
    let no_dual_consumer_or_duplicate_closeout_after_rollback_ready = row_ready(
        &dependency_rows,
        "no_dual_consumer_or_duplicate_closeout_after_rollback",
    );

    let conclusion = if route_owner_manifest_restore_storage_flip_ready {
        "Restore manifest storage-flip packet is shape-valid and dependency-accepted, but this remains manifest proof only: restore runtime handoff, storage/artifact handoff, broad /api cutover, and Python retirement are still false."
    } else if dependency_rows_ready {
        "Restore manifest storage-flip readiness has current partial dependency rows, but external sign-off, rollback-after-effects acceptance, or an accepted manifest flip packet is still missing."
    } else {
        "Restore manifest storage-flip readiness is dependency-blocked; required restore execution, rollback visibility, and no-dual rows are not all bound."
    };

    RestoreManifestStorageFlipReadinessSummary {
        summary_kind: "restore_manifest_storage_flip_readiness".to_string(),
        dependency_rows,
        required_dependency_rows: restore_manifest_storage_flip_required_dependency_rows(),
        missing_dependency_rows,
        dependency_checks: RestoreManifestStorageFlipDependencyChecks {
            required_dependency_rows_present,
            dependency_rows_ready,
            external_storage_signoff_for_restore_transfer_ready,
            rollback_after_rust_restore_effects_ready,
            manifest_flip_dependency_acceptance_ready,
        },
        manifest_flip_packet: request.manifest_flip_packet,
        manifest_flip_packet_checks: RestoreManifestStorageFlipPacketChecks {
            manifest_flip_packet_present,
            manifest_flip_field_shape_ready,
            manifest_flip_nonclaims_preserved,
            candidate_packet_accepted: route_owner_manifest_restore_storage_flip_ready,
            candidate_packet_not_accepted: manifest_flip_packet_present
                && manifest_flip_field_shape_ready
                && !route_owner_manifest_restore_storage_flip_ready,
        },
        required_manifest_flip_fields: restore_manifest_storage_flip_required_fields(),
        non_claims,
        stop_line: RestoreManifestStorageFlipStopLine {
            restore_manifest_storage_flip_readiness_truth_ready: true,
            route_owner_manifest_restore_storage_flip_shape_ready: true,
            route_owner_manifest_restore_storage_flip_ready,
            external_storage_signoff_for_restore_transfer_ready,
            rollback_after_rust_restore_effects_ready,
            official_restore_worker_image_proof_ready,
            rust_restore_execution_effects_packet_ready,
            same_effects_python_rollback_visibility_ready,
            no_dual_consumer_or_duplicate_closeout_after_rollback_ready,
            restore_runtime_handoff_ready: false,
            storage_artifact_handoff_ready: false,
            broad_public_api_cutover_ready: false,
            python_retirement_ready: false,
        },
        owner_boundary: "Restore route-owner manifest storage flip remains below restore runtime handoff and storage/artifact handoff authority".to_string(),
        materializer_stop_line: RESTORE_MANIFEST_STORAGE_FLIP_READINESS_STOP_LINE.to_string(),
        conclusion: conclusion.to_string(),
    }
}

#[cfg(test)]
mod tests {
    use super::{
        RESTORE_MANIFEST_STORAGE_FLIP_READINESS_STOP_LINE, RestoreManifestStorageFlipPacket,
        RestoreManifestStorageFlipPacketStopLine,
        RestoreManifestStorageFlipReadinessMaterializeRequest,
        current_restore_manifest_storage_flip_dependency_rows,
        materialize_restore_manifest_storage_flip_readiness_summary,
    };

    fn sample_packet() -> RestoreManifestStorageFlipPacket {
        RestoreManifestStorageFlipPacket {
            route_family: "/api/v1/data restore/import".to_string(),
            traffic_owner: "Rust exact-match restore trigger; Python rollback target".to_string(),
            db_write_owner: "Rust after accepted restore/import closeout proof".to_string(),
            job_emitter_owner: "Rust restore-start AsyncJob emitter".to_string(),
            scheduler_owner: "not applicable".to_string(),
            storage_artifact_owner: "Rust".to_string(),
            rollback_target: "Python".to_string(),
            accepted_evidence_refs: vec![
                ".omx/artifacts/restore-execution-effects-live-packet-current/summary.json"
                    .to_string(),
                ".omx/artifacts/restore-same-effects-python-rollback-visibility-current/summary.json"
                    .to_string(),
                ".omx/artifacts/restore-no-dual-closeout-after-rollback-current/summary.json"
                    .to_string(),
                ".omx/artifacts/restore-external-storage-signoff-current/summary.json"
                    .to_string(),
                ".omx/artifacts/restore-after-effects-rollback-current/summary.json"
                    .to_string(),
            ],
            restore_execution_effects_packet_ref:
                ".omx/artifacts/restore-execution-effects-live-packet-current/summary.json"
                    .to_string(),
            same_effects_visibility_packet_ref:
                ".omx/artifacts/restore-same-effects-python-rollback-visibility-current/summary.json"
                    .to_string(),
            no_dual_closeout_observation_ref:
                ".omx/artifacts/restore-no-dual-closeout-after-rollback-current/summary.json"
                    .to_string(),
            accepted_upload_effect_paths: vec!["uploads/live-restore-upload.txt".to_string()],
            fallback_reextraction_observed: false,
            orphan_upload_paths_observed: false,
            approval_ref: ".omx/artifacts/restore-external-storage-signoff-current/summary.json"
                .to_string(),
            audit_command:
                "python3 scripts/audit_backend_rust_restore_manifest_storage_flip_truth.py"
                    .to_string(),
            stop_line: RestoreManifestStorageFlipPacketStopLine {
                route_owner_manifest_restore_storage_flip_ready: true,
            },
        }
    }

    fn request_with_current_rows() -> RestoreManifestStorageFlipReadinessMaterializeRequest {
        RestoreManifestStorageFlipReadinessMaterializeRequest {
            dependency_rows: current_restore_manifest_storage_flip_dependency_rows(),
            external_storage_signoff_for_restore_transfer_ref: String::new(),
            rollback_after_rust_restore_effects_ref: String::new(),
            manifest_flip_packet: None,
        }
    }

    #[test]
    fn materializes_current_partial_rows_without_manifest_flip_or_handoff_claims() {
        let summary = materialize_restore_manifest_storage_flip_readiness_summary(
            request_with_current_rows(),
        );

        assert_eq!(
            summary.summary_kind,
            "restore_manifest_storage_flip_readiness"
        );
        assert!(
            summary
                .stop_line
                .restore_manifest_storage_flip_readiness_truth_ready
        );
        assert!(
            summary
                .stop_line
                .route_owner_manifest_restore_storage_flip_shape_ready
        );
        assert!(summary.dependency_checks.required_dependency_rows_present);
        assert!(summary.dependency_checks.dependency_rows_ready);
        assert!(
            !summary
                .stop_line
                .route_owner_manifest_restore_storage_flip_ready
        );
        assert!(
            !summary
                .stop_line
                .external_storage_signoff_for_restore_transfer_ready
        );
        assert!(!summary.stop_line.rollback_after_rust_restore_effects_ready);
        assert!(!summary.stop_line.restore_runtime_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.broad_public_api_cutover_ready);
        assert!(!summary.stop_line.python_retirement_ready);
        assert!(
            summary
                .non_claims
                .contains(&"It does not prove route-owner manifest storage flip.".to_string())
        );
        assert!(
            summary
                .non_claims
                .contains(&"It does not prove Python retirement.".to_string())
        );
        assert_eq!(
            summary.materializer_stop_line,
            RESTORE_MANIFEST_STORAGE_FLIP_READINESS_STOP_LINE
        );
    }

    #[test]
    fn accepted_packet_shape_without_signoff_and_rollback_does_not_flip_manifest() {
        let mut request = request_with_current_rows();
        request.manifest_flip_packet = Some(sample_packet());
        let summary = materialize_restore_manifest_storage_flip_readiness_summary(request);

        assert!(
            summary
                .manifest_flip_packet_checks
                .manifest_flip_field_shape_ready
        );
        assert!(
            !summary
                .manifest_flip_packet_checks
                .candidate_packet_accepted
        );
        assert!(
            summary
                .manifest_flip_packet_checks
                .candidate_packet_not_accepted
        );
        assert!(
            !summary
                .dependency_checks
                .manifest_flip_dependency_acceptance_ready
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
    fn dependency_rows_reject_separator_only_refs_without_manifest_or_handoff_claims() {
        let mut request = request_with_current_rows();
        for row in &mut request.dependency_rows {
            row.ready = true;
            row.evidence_ref = " -- :: // __ ".to_string();
            row.evidence_scope = " -- :: // __ ".to_string();
        }
        request.external_storage_signoff_for_restore_transfer_ref =
            ".omx/artifacts/external_storage_signoff_for_restore_transfer-current/summary.json"
                .to_string();
        request.rollback_after_rust_restore_effects_ref =
            ".omx/artifacts/rollback_after_rust_restore_effects-current/summary.json".to_string();
        request.manifest_flip_packet = Some(sample_packet());

        let summary = materialize_restore_manifest_storage_flip_readiness_summary(request);

        assert!(summary.dependency_checks.required_dependency_rows_present);
        assert!(!summary.dependency_checks.dependency_rows_ready);
        assert!(
            !summary
                .dependency_checks
                .manifest_flip_dependency_acceptance_ready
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
        assert!(
            !summary
                .stop_line
                .route_owner_manifest_restore_storage_flip_ready
        );
        assert!(!summary.stop_line.restore_runtime_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.broad_public_api_cutover_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn accepted_manifest_flip_packet_stays_below_handoff_and_retirement() {
        let mut request = request_with_current_rows();
        request.external_storage_signoff_for_restore_transfer_ref =
            ".omx/artifacts/external_storage_signoff_for_restore_transfer-current/summary.json"
                .to_string();
        request.rollback_after_rust_restore_effects_ref =
            ".omx/artifacts/rollback_after_rust_restore_effects-current/summary.json".to_string();
        request.manifest_flip_packet = Some(sample_packet());
        let summary = materialize_restore_manifest_storage_flip_readiness_summary(request);

        assert!(
            summary
                .dependency_checks
                .manifest_flip_dependency_acceptance_ready
        );
        assert!(
            summary
                .manifest_flip_packet_checks
                .manifest_flip_field_shape_ready
        );
        assert!(
            summary
                .manifest_flip_packet_checks
                .candidate_packet_accepted
        );
        assert!(
            !summary
                .manifest_flip_packet_checks
                .candidate_packet_not_accepted
        );
        assert!(
            summary
                .stop_line
                .route_owner_manifest_restore_storage_flip_ready
        );
        assert!(!summary.stop_line.restore_runtime_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.broad_public_api_cutover_ready);
        assert!(!summary.stop_line.python_retirement_ready);
        assert!(summary.conclusion.contains("manifest proof only"));
    }

    #[test]
    fn manifest_flip_packet_rejects_fallback_or_orphan_observations() {
        let mut request = request_with_current_rows();
        let mut packet = sample_packet();
        packet.fallback_reextraction_observed = true;
        packet.orphan_upload_paths_observed = true;
        request.external_storage_signoff_for_restore_transfer_ref =
            ".omx/artifacts/external_storage_signoff_for_restore_transfer-current/summary.json"
                .to_string();
        request.rollback_after_rust_restore_effects_ref =
            ".omx/artifacts/rollback_after_rust_restore_effects-current/summary.json".to_string();
        request.manifest_flip_packet = Some(packet);
        let summary = materialize_restore_manifest_storage_flip_readiness_summary(request);

        assert!(
            !summary
                .manifest_flip_packet_checks
                .manifest_flip_field_shape_ready
        );
        assert!(
            !summary
                .stop_line
                .route_owner_manifest_restore_storage_flip_ready
        );
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
    }

    #[test]
    fn manifest_flip_packet_rejects_separator_only_owner_and_proof_refs() {
        let mut request = request_with_current_rows();
        request.external_storage_signoff_for_restore_transfer_ref =
            ".omx/artifacts/external_storage_signoff_for_restore_transfer-current/summary.json"
                .to_string();
        request.rollback_after_rust_restore_effects_ref =
            ".omx/artifacts/rollback_after_rust_restore_effects-current/summary.json".to_string();
        let mut packet = sample_packet();
        packet.traffic_owner = ":::".to_string();
        packet.db_write_owner = "---".to_string();
        packet.job_emitter_owner = "///".to_string();
        packet.scheduler_owner = "...".to_string();
        packet.restore_execution_effects_packet_ref = "::".to_string();
        packet.same_effects_visibility_packet_ref = "--".to_string();
        packet.no_dual_closeout_observation_ref = "//".to_string();
        packet.approval_ref = "...".to_string();
        request.manifest_flip_packet = Some(packet);
        let summary = materialize_restore_manifest_storage_flip_readiness_summary(request);

        assert!(
            !summary
                .manifest_flip_packet_checks
                .manifest_flip_field_shape_ready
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
    fn manifest_flip_packet_rejects_separator_only_upload_paths_and_evidence_refs() {
        let mut request = request_with_current_rows();
        request.external_storage_signoff_for_restore_transfer_ref =
            ".omx/artifacts/external_storage_signoff_for_restore_transfer-current/summary.json"
                .to_string();
        request.rollback_after_rust_restore_effects_ref =
            ".omx/artifacts/rollback_after_rust_restore_effects-current/summary.json".to_string();
        let mut packet = sample_packet();
        packet.accepted_upload_effect_paths = vec!["///".to_string()];
        packet.accepted_evidence_refs = vec![
            "rust_restore_execution_effects_packet".to_string(),
            "same_effects_python_rollback_visibility".to_string(),
            "no_dual_consumer_or_duplicate_closeout_after_rollback".to_string(),
            "external_storage_signoff_for_restore_transfer".to_string(),
            "---".to_string(),
        ];
        request.manifest_flip_packet = Some(packet);
        let summary = materialize_restore_manifest_storage_flip_readiness_summary(request);

        assert!(
            !summary
                .manifest_flip_packet_checks
                .manifest_flip_field_shape_ready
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
    fn separator_only_signoff_or_rollback_refs_do_not_accept_manifest_dependencies() {
        let mut request = request_with_current_rows();
        request.external_storage_signoff_for_restore_transfer_ref = "::".to_string();
        request.rollback_after_rust_restore_effects_ref = "--".to_string();
        request.manifest_flip_packet = Some(sample_packet());
        let summary = materialize_restore_manifest_storage_flip_readiness_summary(request);

        assert!(
            summary
                .manifest_flip_packet_checks
                .manifest_flip_field_shape_ready
        );
        assert!(
            !summary
                .dependency_checks
                .external_storage_signoff_for_restore_transfer_ready
        );
        assert!(
            !summary
                .dependency_checks
                .rollback_after_rust_restore_effects_ready
        );
        assert!(
            !summary
                .dependency_checks
                .manifest_flip_dependency_acceptance_ready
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
    fn explicit_rollback_after_effects_ref_emits_dependency_row_without_handoff_claims() {
        let mut request = request_with_current_rows();
        request.rollback_after_rust_restore_effects_ref =
            ".omx/artifacts/restore-after-effects-rollback-current/summary.json".to_string();

        let summary = materialize_restore_manifest_storage_flip_readiness_summary(request);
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
        assert!(
            summary
                .dependency_checks
                .rollback_after_rust_restore_effects_ready
        );
        assert!(summary.stop_line.rollback_after_rust_restore_effects_ready);
        assert!(
            !summary
                .dependency_checks
                .manifest_flip_dependency_acceptance_ready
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
    fn material_non_artifact_signoff_or_rollback_refs_do_not_accept_manifest_dependencies() {
        let mut request = request_with_current_rows();
        request.external_storage_signoff_for_restore_transfer_ref =
            "external storage signoff approval packet".to_string();
        request.rollback_after_rust_restore_effects_ref =
            "rollback after Rust restore effects acceptance".to_string();
        request.manifest_flip_packet = Some(sample_packet());
        let summary = materialize_restore_manifest_storage_flip_readiness_summary(request);

        assert!(
            summary
                .manifest_flip_packet_checks
                .manifest_flip_field_shape_ready
        );
        assert!(
            !summary
                .dependency_checks
                .external_storage_signoff_for_restore_transfer_ready
        );
        assert!(
            !summary
                .dependency_checks
                .rollback_after_rust_restore_effects_ready
        );
        assert!(
            !summary
                .dependency_checks
                .manifest_flip_dependency_acceptance_ready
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
    fn manifest_flip_packet_rejects_material_non_artifact_summary_refs() {
        let mut request = request_with_current_rows();
        request.external_storage_signoff_for_restore_transfer_ref =
            ".omx/artifacts/external_storage_signoff_for_restore_transfer-current/summary.json"
                .to_string();
        request.rollback_after_rust_restore_effects_ref =
            ".omx/artifacts/rollback_after_rust_restore_effects-current/summary.json".to_string();
        let mut packet = sample_packet();
        packet.accepted_evidence_refs = vec![
            "rust_restore_execution_effects_packet current packet".to_string(),
            "same_effects_python_rollback_visibility current packet".to_string(),
            "no_dual_consumer_or_duplicate_closeout_after_rollback current observation".to_string(),
            "external_storage_signoff_for_restore_transfer approval".to_string(),
        ];
        packet.restore_execution_effects_packet_ref = "restore-execution/summary.json".to_string();
        packet.same_effects_visibility_packet_ref = "restore-visibility/summary.json".to_string();
        packet.no_dual_closeout_observation_ref = "restore-no-dual/summary.json".to_string();
        packet.approval_ref = "restore-signoff/summary.json".to_string();
        request.manifest_flip_packet = Some(packet);
        let summary = materialize_restore_manifest_storage_flip_readiness_summary(request);

        assert!(
            !summary
                .manifest_flip_packet_checks
                .manifest_flip_field_shape_ready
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
    fn manifest_flip_packet_rejects_traversing_upload_effect_path() {
        let mut request = request_with_current_rows();
        request.external_storage_signoff_for_restore_transfer_ref =
            ".omx/artifacts/external_storage_signoff_for_restore_transfer-current/summary.json"
                .to_string();
        request.rollback_after_rust_restore_effects_ref =
            ".omx/artifacts/rollback_after_rust_restore_effects-current/summary.json".to_string();
        let mut packet = sample_packet();
        packet.accepted_upload_effect_paths = vec!["uploads/../escape.txt".to_string()];
        request.manifest_flip_packet = Some(packet);
        let summary = materialize_restore_manifest_storage_flip_readiness_summary(request);

        assert!(
            !summary
                .manifest_flip_packet_checks
                .manifest_flip_field_shape_ready
        );
        assert!(
            !summary
                .stop_line
                .route_owner_manifest_restore_storage_flip_ready
        );
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }
}
