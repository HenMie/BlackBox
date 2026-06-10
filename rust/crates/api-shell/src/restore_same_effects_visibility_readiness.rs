use serde::{Deserialize, Serialize};

use crate::restore_archive::{
    restore_archive_filename_shape_ready, restore_artifact_summary_ref_shape_ready,
    restore_upload_effect_path_shape_ready,
};

pub const RESTORE_SAME_EFFECTS_VISIBILITY_READINESS_STOP_LINE: &str = "Restore same-effects Python rollback visibility readiness is Rust materialized proof-shape evidence only: it can bind a typed packet proving the same Rust restore user/job/archive identity and staged upload effects are visible to the Python rollback target without fallback re-extraction or orphan uploads, but it does not accept rollback-after-effects, transfer uploads extraction ownership, transfer restore runtime ownership, transfer storage/artifact ownership, broaden /api, or retire Python.";

const REQUIRED_VISIBILITY_PACKET_FIELDS: [&str; 10] = [
    "user_id",
    "job_id",
    "filename",
    "staged_upload_files",
    "replaced_existing_uploads",
    "queued_rebuild_jobs",
    "python_rollback_route_target",
    "python_visible_upload_paths",
    "fallback_reextraction_observed",
    "orphan_upload_paths_observed",
];

const RESTORE_SAME_EFFECTS_VISIBILITY_NON_CLAIMS: [&str; 7] = [
    "It does not prove rollback after Rust restore effects.",
    "It does not prove uploads extraction owner transfer.",
    "It does not prove restore runtime handoff.",
    "It does not prove storage/artifact ownership handoff.",
    "It does not prove broad public /api cutover.",
    "It does not prove Python retirement.",
    "Current same-effects visibility is a partial prerequisite only, not final restore after-effects acceptance.",
];

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreSameEffectsQueuedRebuildJob {
    pub character_id: String,
    pub job_id: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreSameEffectsVisibilityPacket {
    pub user_id: String,
    pub job_id: String,
    pub filename: String,
    pub staged_upload_files: Vec<String>,
    pub replaced_existing_uploads: bool,
    pub queued_rebuild_jobs: Vec<RestoreSameEffectsQueuedRebuildJob>,
    pub python_rollback_route_target: String,
    pub python_visible_upload_paths: Vec<String>,
    pub fallback_reextraction_observed: bool,
    pub orphan_upload_paths_observed: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreSameEffectsVisibilityReadinessMaterializeRequest {
    #[serde(default)]
    pub visibility_packet: Option<RestoreSameEffectsVisibilityPacket>,
    #[serde(default)]
    pub official_restore_worker_image_proof_ref: String,
    #[serde(default)]
    pub rust_restore_execution_effects_packet_ref: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreSameEffectsVisibilityPacketChecks {
    pub visibility_packet_present: bool,
    pub visibility_packet_field_shape_ready: bool,
    pub visibility_packet_nonclaims_preserved: bool,
    pub official_restore_worker_image_proof_ready: bool,
    pub rust_restore_execution_effects_packet_ready: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreSameEffectsVisibilityStopLine {
    pub restore_same_effects_visibility_readiness_truth_ready: bool,
    pub same_effects_python_rollback_visibility_shape_ready: bool,
    pub same_effects_python_rollback_visibility_ready: bool,
    pub official_restore_worker_image_proof_ready: bool,
    pub rust_restore_execution_effects_packet_ready: bool,
    pub rollback_after_rust_restore_effects_ready: bool,
    pub uploads_extraction_owner_transfer_ready: bool,
    pub restore_runtime_handoff_ready: bool,
    pub storage_artifact_handoff_ready: bool,
    pub broad_public_api_cutover_ready: bool,
    pub python_retirement_ready: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreSameEffectsVisibilityReadinessSummary {
    pub summary_kind: String,
    pub visibility_packet: Option<RestoreSameEffectsVisibilityPacket>,
    pub required_visibility_packet_fields: Vec<String>,
    pub packet_checks: RestoreSameEffectsVisibilityPacketChecks,
    pub non_claims: Vec<String>,
    pub stop_line: RestoreSameEffectsVisibilityStopLine,
    pub owner_boundary: String,
    pub materializer_stop_line: String,
    pub conclusion: String,
}

pub fn restore_same_effects_visibility_required_fields() -> Vec<String> {
    REQUIRED_VISIBILITY_PACKET_FIELDS
        .iter()
        .map(|field| (*field).to_string())
        .collect()
}

pub fn restore_same_effects_visibility_non_claims() -> Vec<String> {
    RESTORE_SAME_EFFECTS_VISIBILITY_NON_CLAIMS
        .iter()
        .map(|non_claim| (*non_claim).to_string())
        .collect()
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

fn all_restore_upload_effect_paths_ready(values: &[String]) -> bool {
    values
        .iter()
        .all(|value| has_material_evidence(value) && restore_upload_effect_path_shape_ready(value))
}

fn nonclaims_preserved(non_claims: &[String]) -> bool {
    RESTORE_SAME_EFFECTS_VISIBILITY_NON_CLAIMS
        .iter()
        .all(|required| non_claims.iter().any(|non_claim| non_claim == required))
}

fn visibility_packet_field_shape_ready(
    packet: Option<&RestoreSameEffectsVisibilityPacket>,
) -> bool {
    let Some(packet) = packet else {
        return false;
    };

    has_material_evidence(&packet.user_id)
        && has_material_evidence(&packet.job_id)
        && has_material_evidence(&packet.filename)
        && restore_archive_filename_shape_ready(&packet.filename)
        && !packet.staged_upload_files.is_empty()
        && all_restore_upload_effect_paths_ready(&packet.staged_upload_files)
        && packet.queued_rebuild_jobs.iter().all(|job| {
            has_material_evidence(&job.character_id) && has_material_evidence(&job.job_id)
        })
        && has_material_evidence(&packet.python_rollback_route_target)
        && packet
            .python_rollback_route_target
            .to_lowercase()
            .contains("python")
        && packet.python_visible_upload_paths == packet.staged_upload_files
        && all_restore_upload_effect_paths_ready(&packet.python_visible_upload_paths)
        && !packet.fallback_reextraction_observed
        && !packet.orphan_upload_paths_observed
}

pub fn materialize_restore_same_effects_visibility_readiness_summary(
    request: RestoreSameEffectsVisibilityReadinessMaterializeRequest,
) -> RestoreSameEffectsVisibilityReadinessSummary {
    let non_claims = restore_same_effects_visibility_non_claims();
    let visibility_packet_present = request.visibility_packet.is_some();
    let visibility_packet_field_shape_ready =
        visibility_packet_field_shape_ready(request.visibility_packet.as_ref());
    let visibility_packet_nonclaims_preserved = nonclaims_preserved(&non_claims);
    let official_restore_worker_image_proof_ready =
        has_material_evidence(&request.official_restore_worker_image_proof_ref)
            && restore_artifact_summary_ref_shape_ready(
                &request.official_restore_worker_image_proof_ref,
            )
            && visibility_packet_nonclaims_preserved;
    let rust_restore_execution_effects_packet_ready =
        has_material_evidence(&request.rust_restore_execution_effects_packet_ref)
            && restore_artifact_summary_ref_shape_ready(
                &request.rust_restore_execution_effects_packet_ref,
            )
            && official_restore_worker_image_proof_ready;
    let same_effects_python_rollback_visibility_ready = rust_restore_execution_effects_packet_ready
        && visibility_packet_field_shape_ready
        && visibility_packet_nonclaims_preserved;

    let conclusion = if same_effects_python_rollback_visibility_ready {
        "Same-effects Python rollback visibility packet is shape-valid and bound to restore worker / execution packet proof, but this remains rollback-visibility evidence only: rollback-after-effects acceptance, uploads extraction owner transfer, restore runtime handoff, storage/artifact handoff, broad /api cutover, and Python retirement are still false."
    } else if visibility_packet_present {
        "Same-effects Python rollback visibility packet evidence is present but blocked by field-shape, official restore-worker image proof, or Rust execution packet proof requirements."
    } else {
        "Same-effects Python rollback visibility readiness is packet-pending; current Rust proof shape is materialized without claiming rollback-after-effects acceptance."
    };

    RestoreSameEffectsVisibilityReadinessSummary {
        summary_kind: "restore_same_effects_visibility_readiness".to_string(),
        visibility_packet: request.visibility_packet,
        required_visibility_packet_fields: restore_same_effects_visibility_required_fields(),
        packet_checks: RestoreSameEffectsVisibilityPacketChecks {
            visibility_packet_present,
            visibility_packet_field_shape_ready,
            visibility_packet_nonclaims_preserved,
            official_restore_worker_image_proof_ready,
            rust_restore_execution_effects_packet_ready,
        },
        non_claims,
        stop_line: RestoreSameEffectsVisibilityStopLine {
            restore_same_effects_visibility_readiness_truth_ready: true,
            same_effects_python_rollback_visibility_shape_ready: true,
            same_effects_python_rollback_visibility_ready,
            official_restore_worker_image_proof_ready,
            rust_restore_execution_effects_packet_ready,
            rollback_after_rust_restore_effects_ready: false,
            uploads_extraction_owner_transfer_ready: false,
            restore_runtime_handoff_ready: false,
            storage_artifact_handoff_ready: false,
            broad_public_api_cutover_ready: false,
            python_retirement_ready: false,
        },
        owner_boundary: "Same-effects Python rollback visibility remains below rollback-after-effects acceptance, uploads extraction owner transfer, restore runtime handoff, and storage/artifact handoff authority".to_string(),
        materializer_stop_line: RESTORE_SAME_EFFECTS_VISIBILITY_READINESS_STOP_LINE.to_string(),
        conclusion: conclusion.to_string(),
    }
}

#[cfg(test)]
mod tests {
    use super::{
        RESTORE_SAME_EFFECTS_VISIBILITY_READINESS_STOP_LINE, RestoreSameEffectsQueuedRebuildJob,
        RestoreSameEffectsVisibilityPacket,
        RestoreSameEffectsVisibilityReadinessMaterializeRequest,
        materialize_restore_same_effects_visibility_readiness_summary,
    };

    fn sample_packet() -> RestoreSameEffectsVisibilityPacket {
        RestoreSameEffectsVisibilityPacket {
            user_id: "c056cac0-74f1-43d2-b199-7725d062d9d2".to_string(),
            job_id: "f927c118-664c-4abc-9c68-66e05a0676ee".to_string(),
            filename: "2026-06-01.tar.gz".to_string(),
            staged_upload_files: vec!["uploads/live-restore-upload.txt".to_string()],
            replaced_existing_uploads: true,
            queued_rebuild_jobs: vec![RestoreSameEffectsQueuedRebuildJob {
                character_id: "character-1".to_string(),
                job_id: "rebuild-1".to_string(),
            }],
            python_rollback_route_target:
                "python-api route-specific restore-trigger rollback target".to_string(),
            python_visible_upload_paths: vec!["uploads/live-restore-upload.txt".to_string()],
            fallback_reextraction_observed: false,
            orphan_upload_paths_observed: false,
        }
    }

    #[test]
    fn materializes_pending_visibility_shape_without_rollback_after_effects_claims() {
        let summary = materialize_restore_same_effects_visibility_readiness_summary(
            RestoreSameEffectsVisibilityReadinessMaterializeRequest {
                visibility_packet: None,
                official_restore_worker_image_proof_ref: String::new(),
                rust_restore_execution_effects_packet_ref: String::new(),
            },
        );

        assert_eq!(
            summary.summary_kind,
            "restore_same_effects_visibility_readiness"
        );
        assert!(
            summary
                .stop_line
                .restore_same_effects_visibility_readiness_truth_ready
        );
        assert!(
            summary
                .stop_line
                .same_effects_python_rollback_visibility_shape_ready
        );
        assert!(
            !summary
                .stop_line
                .same_effects_python_rollback_visibility_ready
        );
        assert!(!summary.stop_line.official_restore_worker_image_proof_ready);
        assert!(
            !summary
                .stop_line
                .rust_restore_execution_effects_packet_ready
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
        assert_eq!(
            summary.materializer_stop_line,
            RESTORE_SAME_EFFECTS_VISIBILITY_READINESS_STOP_LINE
        );
    }

    #[test]
    fn valid_visibility_packet_requires_execution_packet_proof() {
        let summary = materialize_restore_same_effects_visibility_readiness_summary(
            RestoreSameEffectsVisibilityReadinessMaterializeRequest {
                visibility_packet: Some(sample_packet()),
                official_restore_worker_image_proof_ref:
                    ".omx/artifacts/restore-execution-effects-live-packet-current/summary.json"
                        .to_string(),
                rust_restore_execution_effects_packet_ref: String::new(),
            },
        );

        assert!(summary.packet_checks.visibility_packet_field_shape_ready);
        assert!(summary.stop_line.official_restore_worker_image_proof_ready);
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
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
    }

    #[test]
    fn valid_visibility_readiness_stays_below_handoff_and_retirement() {
        let summary = materialize_restore_same_effects_visibility_readiness_summary(
            RestoreSameEffectsVisibilityReadinessMaterializeRequest {
                visibility_packet: Some(sample_packet()),
                official_restore_worker_image_proof_ref:
                    ".omx/artifacts/restore-execution-effects-live-packet-current/summary.json"
                        .to_string(),
                rust_restore_execution_effects_packet_ref:
                    ".omx/artifacts/restore-execution-effects-live-packet-current/summary.json"
                        .to_string(),
            },
        );

        assert!(summary.packet_checks.visibility_packet_field_shape_ready);
        assert!(summary.stop_line.official_restore_worker_image_proof_ready);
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
        assert!(!summary.stop_line.rollback_after_rust_restore_effects_ready);
        assert!(!summary.stop_line.uploads_extraction_owner_transfer_ready);
        assert!(!summary.stop_line.restore_runtime_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.broad_public_api_cutover_ready);
        assert!(!summary.stop_line.python_retirement_ready);
        assert!(
            summary
                .conclusion
                .contains("rollback-visibility evidence only")
        );
    }

    #[test]
    fn rejects_visibility_packet_with_invisible_upload_effects() {
        let mut packet = sample_packet();
        packet.python_visible_upload_paths.clear();
        let summary = materialize_restore_same_effects_visibility_readiness_summary(
            RestoreSameEffectsVisibilityReadinessMaterializeRequest {
                visibility_packet: Some(packet),
                official_restore_worker_image_proof_ref:
                    ".omx/artifacts/restore-execution-effects-live-packet-current/summary.json"
                        .to_string(),
                rust_restore_execution_effects_packet_ref:
                    ".omx/artifacts/restore-execution-effects-live-packet-current/summary.json"
                        .to_string(),
            },
        );

        assert!(!summary.packet_checks.visibility_packet_field_shape_ready);
        assert!(
            !summary
                .stop_line
                .same_effects_python_rollback_visibility_ready
        );
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
    }

    #[test]
    fn rejects_visibility_packet_with_separator_only_identity_paths_and_rebuild_jobs() {
        let mut packet = sample_packet();
        packet.user_id = ":::".to_string();
        packet.job_id = "---".to_string();
        packet.filename = "...".to_string();
        packet.staged_upload_files = vec!["///".to_string()];
        packet.python_visible_upload_paths = packet.staged_upload_files.clone();
        packet.queued_rebuild_jobs = vec![RestoreSameEffectsQueuedRebuildJob {
            character_id: ":::".to_string(),
            job_id: "---".to_string(),
        }];
        let summary = materialize_restore_same_effects_visibility_readiness_summary(
            RestoreSameEffectsVisibilityReadinessMaterializeRequest {
                visibility_packet: Some(packet),
                official_restore_worker_image_proof_ref:
                    ".omx/artifacts/restore-execution-effects-live-packet-current/summary.json"
                        .to_string(),
                rust_restore_execution_effects_packet_ref:
                    ".omx/artifacts/restore-execution-effects-live-packet-current/summary.json"
                        .to_string(),
            },
        );

        assert!(!summary.packet_checks.visibility_packet_field_shape_ready);
        assert!(
            !summary
                .stop_line
                .same_effects_python_rollback_visibility_ready
        );
        assert!(!summary.stop_line.rollback_after_rust_restore_effects_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn rejects_visibility_packet_with_traversing_upload_effect_path() {
        let mut packet = sample_packet();
        packet.staged_upload_files = vec!["uploads/../escape.txt".to_string()];
        packet.python_visible_upload_paths = packet.staged_upload_files.clone();
        let summary = materialize_restore_same_effects_visibility_readiness_summary(
            RestoreSameEffectsVisibilityReadinessMaterializeRequest {
                visibility_packet: Some(packet),
                official_restore_worker_image_proof_ref:
                    ".omx/artifacts/restore-execution-effects-live-packet-current/summary.json"
                        .to_string(),
                rust_restore_execution_effects_packet_ref:
                    ".omx/artifacts/restore-execution-effects-live-packet-current/summary.json"
                        .to_string(),
            },
        );

        assert!(!summary.packet_checks.visibility_packet_field_shape_ready);
        assert!(
            !summary
                .stop_line
                .same_effects_python_rollback_visibility_ready
        );
        assert!(!summary.stop_line.uploads_extraction_owner_transfer_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
    }

    #[test]
    fn rejects_visibility_packet_with_path_shaped_archive_filename() {
        let mut packet = sample_packet();
        packet.filename = "nested/2026-06-01.tar.gz".to_string();
        let summary = materialize_restore_same_effects_visibility_readiness_summary(
            RestoreSameEffectsVisibilityReadinessMaterializeRequest {
                visibility_packet: Some(packet),
                official_restore_worker_image_proof_ref:
                    ".omx/artifacts/restore-execution-effects-live-packet-current/summary.json"
                        .to_string(),
                rust_restore_execution_effects_packet_ref:
                    ".omx/artifacts/restore-execution-effects-live-packet-current/summary.json"
                        .to_string(),
            },
        );

        assert!(!summary.packet_checks.visibility_packet_field_shape_ready);
        assert!(
            !summary
                .stop_line
                .same_effects_python_rollback_visibility_ready
        );
        assert!(!summary.stop_line.restore_runtime_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
    }

    #[test]
    fn path_confused_proof_refs_do_not_ready_same_effects_visibility() {
        let summary = materialize_restore_same_effects_visibility_readiness_summary(
            RestoreSameEffectsVisibilityReadinessMaterializeRequest {
                visibility_packet: Some(sample_packet()),
                official_restore_worker_image_proof_ref:
                    ".omx/artifacts/restore-execution-effects-live-packet-current/../tampered/summary.json"
                        .to_string(),
                rust_restore_execution_effects_packet_ref:
                    ".omx/artifacts/restore-execution-effects-live-packet-current\\summary.json"
                        .to_string(),
            },
        );

        assert!(summary.packet_checks.visibility_packet_field_shape_ready);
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
        assert!(!summary.stop_line.restore_runtime_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn separator_only_proof_refs_do_not_ready_same_effects_visibility() {
        let summary = materialize_restore_same_effects_visibility_readiness_summary(
            RestoreSameEffectsVisibilityReadinessMaterializeRequest {
                visibility_packet: Some(sample_packet()),
                official_restore_worker_image_proof_ref: "::--//".to_string(),
                rust_restore_execution_effects_packet_ref: "---///".to_string(),
            },
        );

        assert!(summary.packet_checks.visibility_packet_field_shape_ready);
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
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }
}
