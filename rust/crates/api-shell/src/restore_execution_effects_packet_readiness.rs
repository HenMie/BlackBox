use serde::{Deserialize, Serialize};

use crate::restore_archive::{
    restore_archive_filename_shape_ready, restore_artifact_summary_ref_shape_ready,
    restore_upload_effect_path_shape_ready,
};

pub const RESTORE_EXECUTION_EFFECTS_PACKET_READINESS_STOP_LINE: &str = "Restore execution-effects packet readiness is Rust materialized proof-shape evidence only: it can bind a typed live packet containing user/job/archive identity, staged upload effects, rebuild queue effects, warnings/error, and AsyncJob closeout echo data, but it does not execute restore/import, accept rollback-after-effects, transfer uploads extraction ownership, transfer restore runtime ownership, transfer storage/artifact ownership, broaden /api, or retire Python.";

const REQUIRED_PACKET_FIELDS: [&str; 11] = [
    "user_id",
    "job_id",
    "filename",
    "status",
    "staged_upload_files",
    "replaced_existing_uploads",
    "queued_rebuild_jobs",
    "warnings",
    "error",
    "closeout_result",
    "closeout_error_message",
];

const RESTORE_EXECUTION_EFFECTS_NON_CLAIMS: [&str; 7] = [
    "It does not prove live Rust restore execution.",
    "It does not prove rollback after Rust restore effects.",
    "It does not prove uploads extraction owner transfer.",
    "It does not prove restore runtime handoff.",
    "It does not prove storage/artifact ownership handoff.",
    "It does not prove broad public /api cutover.",
    "It does not prove Python retirement.",
];

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreExecutionQueuedRebuildJob {
    pub character_id: String,
    pub job_id: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreExecutionCloseoutResult {
    pub user_id: String,
    pub job_id: String,
    pub filename: String,
    pub status: String,
    pub staged_upload_files: Vec<String>,
    pub queued_rebuild_jobs: Vec<RestoreExecutionQueuedRebuildJob>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreExecutionEffectsPacket {
    pub user_id: String,
    pub job_id: String,
    pub filename: String,
    pub status: String,
    pub staged_upload_files: Vec<String>,
    pub replaced_existing_uploads: bool,
    pub queued_rebuild_jobs: Vec<RestoreExecutionQueuedRebuildJob>,
    pub warnings: Vec<String>,
    pub error: Option<String>,
    pub closeout_result: RestoreExecutionCloseoutResult,
    pub closeout_error_message: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreExecutionEffectsPacketReadinessMaterializeRequest {
    #[serde(default)]
    pub execution_effects_packet: Option<RestoreExecutionEffectsPacket>,
    #[serde(default)]
    pub official_restore_worker_image_proof_ref: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreExecutionEffectsPacketChecks {
    pub live_packet_present: bool,
    pub live_packet_field_shape_ready: bool,
    pub live_packet_nonclaims_preserved: bool,
    pub official_restore_worker_image_proof_ready: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreExecutionEffectsPacketStopLine {
    pub restore_execution_effects_packet_readiness_truth_ready: bool,
    pub rust_restore_execution_effects_packet_shape_ready: bool,
    pub rust_restore_execution_effects_packet_ready: bool,
    pub official_restore_worker_image_proof_ready: bool,
    pub rollback_after_rust_restore_effects_ready: bool,
    pub uploads_extraction_owner_transfer_ready: bool,
    pub restore_runtime_handoff_ready: bool,
    pub storage_artifact_handoff_ready: bool,
    pub broad_public_api_cutover_ready: bool,
    pub python_retirement_ready: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreExecutionEffectsPacketReadinessSummary {
    pub summary_kind: String,
    pub execution_effects_packet: Option<RestoreExecutionEffectsPacket>,
    pub required_live_packet_fields: Vec<String>,
    pub packet_checks: RestoreExecutionEffectsPacketChecks,
    pub non_claims: Vec<String>,
    pub stop_line: RestoreExecutionEffectsPacketStopLine,
    pub owner_boundary: String,
    pub materializer_stop_line: String,
    pub conclusion: String,
}

pub fn restore_execution_effects_packet_required_fields() -> Vec<String> {
    REQUIRED_PACKET_FIELDS
        .iter()
        .map(|field| (*field).to_string())
        .collect()
}

pub fn restore_execution_effects_packet_non_claims() -> Vec<String> {
    RESTORE_EXECUTION_EFFECTS_NON_CLAIMS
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

fn nonclaims_preserved(non_claims: &[String]) -> bool {
    RESTORE_EXECUTION_EFFECTS_NON_CLAIMS
        .iter()
        .all(|required| non_claims.iter().any(|non_claim| non_claim == required))
}

fn all_restore_upload_effect_paths_ready(values: &[String]) -> bool {
    values
        .iter()
        .all(|value| has_material_evidence(value) && restore_upload_effect_path_shape_ready(value))
}

fn packet_field_shape_ready(packet: Option<&RestoreExecutionEffectsPacket>) -> bool {
    let Some(packet) = packet else {
        return false;
    };

    has_material_evidence(&packet.user_id)
        && has_material_evidence(&packet.job_id)
        && has_material_evidence(&packet.filename)
        && restore_archive_filename_shape_ready(&packet.filename)
        && packet.closeout_result.user_id == packet.user_id
        && packet.closeout_result.job_id == packet.job_id
        && packet.closeout_result.filename == packet.filename
        && packet.status == "ok"
        && !packet.staged_upload_files.is_empty()
        && all_restore_upload_effect_paths_ready(&packet.staged_upload_files)
        && packet.queued_rebuild_jobs.iter().all(|job| {
            has_material_evidence(&job.character_id) && has_material_evidence(&job.job_id)
        })
        && packet
            .warnings
            .iter()
            .all(|value| has_material_evidence(value))
        && packet
            .error
            .as_ref()
            .is_none_or(|error| has_material_evidence(error))
        && packet.closeout_result.status == packet.status
        && packet.closeout_result.staged_upload_files == packet.staged_upload_files
        && packet.closeout_result.queued_rebuild_jobs == packet.queued_rebuild_jobs
        && packet
            .closeout_error_message
            .as_ref()
            .is_none_or(|message| has_material_evidence(message))
}

pub fn materialize_restore_execution_effects_packet_readiness_summary(
    request: RestoreExecutionEffectsPacketReadinessMaterializeRequest,
) -> RestoreExecutionEffectsPacketReadinessSummary {
    let non_claims = restore_execution_effects_packet_non_claims();
    let live_packet_present = request.execution_effects_packet.is_some();
    let live_packet_field_shape_ready =
        packet_field_shape_ready(request.execution_effects_packet.as_ref());
    let live_packet_nonclaims_preserved = nonclaims_preserved(&non_claims);
    let official_restore_worker_image_proof_ready =
        has_material_evidence(&request.official_restore_worker_image_proof_ref)
            && restore_artifact_summary_ref_shape_ready(
                &request.official_restore_worker_image_proof_ref,
            )
            && live_packet_nonclaims_preserved;
    let rust_restore_execution_effects_packet_ready = official_restore_worker_image_proof_ready
        && live_packet_field_shape_ready
        && live_packet_nonclaims_preserved;

    let conclusion = if rust_restore_execution_effects_packet_ready {
        "Restore execution-effects packet is shape-valid and bound to official restore-worker image proof, but this remains packet evidence only: rollback-after-effects acceptance, uploads extraction owner transfer, restore runtime handoff, storage/artifact handoff, broad /api cutover, and Python retirement are still false."
    } else if live_packet_present {
        "Restore execution-effects packet evidence is present but blocked by field-shape or official restore-worker image proof requirements."
    } else {
        "Restore execution-effects packet readiness is live-packet pending; current Rust proof shape is materialized without claiming live restore execution."
    };

    RestoreExecutionEffectsPacketReadinessSummary {
        summary_kind: "restore_execution_effects_packet_readiness".to_string(),
        execution_effects_packet: request.execution_effects_packet,
        required_live_packet_fields: restore_execution_effects_packet_required_fields(),
        packet_checks: RestoreExecutionEffectsPacketChecks {
            live_packet_present,
            live_packet_field_shape_ready,
            live_packet_nonclaims_preserved,
            official_restore_worker_image_proof_ready,
        },
        non_claims,
        stop_line: RestoreExecutionEffectsPacketStopLine {
            restore_execution_effects_packet_readiness_truth_ready: true,
            rust_restore_execution_effects_packet_shape_ready: true,
            rust_restore_execution_effects_packet_ready,
            official_restore_worker_image_proof_ready,
            rollback_after_rust_restore_effects_ready: false,
            uploads_extraction_owner_transfer_ready: false,
            restore_runtime_handoff_ready: false,
            storage_artifact_handoff_ready: false,
            broad_public_api_cutover_ready: false,
            python_retirement_ready: false,
        },
        owner_boundary: "Restore execution-effects packet evidence remains below rollback-after-effects acceptance, uploads extraction owner transfer, restore runtime handoff, and storage/artifact handoff authority".to_string(),
        materializer_stop_line: RESTORE_EXECUTION_EFFECTS_PACKET_READINESS_STOP_LINE.to_string(),
        conclusion: conclusion.to_string(),
    }
}

#[cfg(test)]
mod tests {
    use super::{
        RESTORE_EXECUTION_EFFECTS_PACKET_READINESS_STOP_LINE, RestoreExecutionCloseoutResult,
        RestoreExecutionEffectsPacket, RestoreExecutionEffectsPacketReadinessMaterializeRequest,
        RestoreExecutionQueuedRebuildJob,
        materialize_restore_execution_effects_packet_readiness_summary,
    };

    fn sample_packet() -> RestoreExecutionEffectsPacket {
        RestoreExecutionEffectsPacket {
            user_id: "c056cac0-74f1-43d2-b199-7725d062d9d2".to_string(),
            job_id: "f927c118-664c-4abc-9c68-66e05a0676ee".to_string(),
            filename: "2026-06-01.tar.gz".to_string(),
            status: "ok".to_string(),
            staged_upload_files: vec!["uploads/live-restore-upload.txt".to_string()],
            replaced_existing_uploads: true,
            queued_rebuild_jobs: vec![RestoreExecutionQueuedRebuildJob {
                character_id: "character-1".to_string(),
                job_id: "rebuild-1".to_string(),
            }],
            warnings: vec![],
            error: None,
            closeout_result: RestoreExecutionCloseoutResult {
                user_id: "c056cac0-74f1-43d2-b199-7725d062d9d2".to_string(),
                job_id: "f927c118-664c-4abc-9c68-66e05a0676ee".to_string(),
                filename: "2026-06-01.tar.gz".to_string(),
                status: "ok".to_string(),
                staged_upload_files: vec!["uploads/live-restore-upload.txt".to_string()],
                queued_rebuild_jobs: vec![RestoreExecutionQueuedRebuildJob {
                    character_id: "character-1".to_string(),
                    job_id: "rebuild-1".to_string(),
                }],
            },
            closeout_error_message: None,
        }
    }

    #[test]
    fn materializes_pending_packet_shape_without_live_restore_claims() {
        let summary = materialize_restore_execution_effects_packet_readiness_summary(
            RestoreExecutionEffectsPacketReadinessMaterializeRequest {
                execution_effects_packet: None,
                official_restore_worker_image_proof_ref: String::new(),
            },
        );

        assert_eq!(
            summary.summary_kind,
            "restore_execution_effects_packet_readiness"
        );
        assert!(
            summary
                .stop_line
                .restore_execution_effects_packet_readiness_truth_ready
        );
        assert!(
            summary
                .stop_line
                .rust_restore_execution_effects_packet_shape_ready
        );
        assert!(
            !summary
                .stop_line
                .rust_restore_execution_effects_packet_ready
        );
        assert!(!summary.stop_line.official_restore_worker_image_proof_ready);
        assert!(!summary.stop_line.rollback_after_rust_restore_effects_ready);
        assert!(!summary.stop_line.uploads_extraction_owner_transfer_ready);
        assert!(!summary.stop_line.restore_runtime_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.broad_public_api_cutover_ready);
        assert!(!summary.stop_line.python_retirement_ready);
        assert!(
            summary
                .non_claims
                .contains(&"It does not prove live Rust restore execution.".to_string())
        );
        assert!(
            summary
                .non_claims
                .contains(&"It does not prove Python retirement.".to_string())
        );
        assert_eq!(
            summary.materializer_stop_line,
            RESTORE_EXECUTION_EFFECTS_PACKET_READINESS_STOP_LINE
        );
    }

    #[test]
    fn valid_packet_readiness_stays_below_handoff_and_retirement() {
        let summary = materialize_restore_execution_effects_packet_readiness_summary(
            RestoreExecutionEffectsPacketReadinessMaterializeRequest {
                execution_effects_packet: Some(sample_packet()),
                official_restore_worker_image_proof_ref:
                    ".omx/artifacts/restore-execution-effects-live-packet-current/summary.json"
                        .to_string(),
            },
        );

        assert!(summary.packet_checks.live_packet_field_shape_ready);
        assert!(summary.stop_line.official_restore_worker_image_proof_ready);
        assert!(
            summary
                .stop_line
                .rust_restore_execution_effects_packet_ready
        );
        assert!(!summary.stop_line.rollback_after_rust_restore_effects_ready);
        assert!(!summary.stop_line.uploads_extraction_owner_transfer_ready);
        assert!(!summary.stop_line.restore_runtime_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.broad_public_api_cutover_ready);
        assert!(!summary.stop_line.python_retirement_ready);
        assert!(summary.conclusion.contains("packet evidence only"));
    }

    #[test]
    fn rejects_packet_with_mismatched_closeout_echo() {
        let mut packet = sample_packet();
        packet
            .closeout_result
            .staged_upload_files
            .push("uploads/orphan.txt".to_string());
        let summary = materialize_restore_execution_effects_packet_readiness_summary(
            RestoreExecutionEffectsPacketReadinessMaterializeRequest {
                execution_effects_packet: Some(packet),
                official_restore_worker_image_proof_ref:
                    ".omx/artifacts/restore-execution-effects-live-packet-current/summary.json"
                        .to_string(),
            },
        );

        assert!(!summary.packet_checks.live_packet_field_shape_ready);
        assert!(
            !summary
                .stop_line
                .rust_restore_execution_effects_packet_ready
        );
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
    }

    #[test]
    fn rejects_packet_with_mismatched_closeout_identity() {
        let mut packet = sample_packet();
        packet.closeout_result.user_id = "00000000-0000-0000-0000-000000000999".to_string();
        let summary = materialize_restore_execution_effects_packet_readiness_summary(
            RestoreExecutionEffectsPacketReadinessMaterializeRequest {
                execution_effects_packet: Some(packet),
                official_restore_worker_image_proof_ref:
                    ".omx/artifacts/restore-execution-effects-live-packet-current/summary.json"
                        .to_string(),
            },
        );

        assert!(!summary.packet_checks.live_packet_field_shape_ready);
        assert!(
            !summary
                .stop_line
                .rust_restore_execution_effects_packet_ready
        );
        assert!(!summary.stop_line.restore_runtime_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
    }

    #[test]
    fn rejects_packet_with_separator_only_identity_paths_and_rebuild_jobs() {
        let mut packet = sample_packet();
        packet.user_id = ":::".to_string();
        packet.job_id = "---".to_string();
        packet.filename = "...".to_string();
        packet.staged_upload_files = vec!["///".to_string()];
        packet.queued_rebuild_jobs = vec![RestoreExecutionQueuedRebuildJob {
            character_id: ":::".to_string(),
            job_id: "---".to_string(),
        }];
        packet.closeout_result.staged_upload_files = packet.staged_upload_files.clone();
        packet.closeout_result.queued_rebuild_jobs = packet.queued_rebuild_jobs.clone();
        let summary = materialize_restore_execution_effects_packet_readiness_summary(
            RestoreExecutionEffectsPacketReadinessMaterializeRequest {
                execution_effects_packet: Some(packet),
                official_restore_worker_image_proof_ref:
                    ".omx/artifacts/restore-execution-effects-live-packet-current/summary.json"
                        .to_string(),
            },
        );

        assert!(!summary.packet_checks.live_packet_field_shape_ready);
        assert!(
            !summary
                .stop_line
                .rust_restore_execution_effects_packet_ready
        );
        assert!(!summary.stop_line.restore_runtime_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn rejects_packet_with_traversing_upload_effect_path() {
        let mut packet = sample_packet();
        packet.staged_upload_files = vec!["uploads/../escape.txt".to_string()];
        packet.closeout_result.staged_upload_files = packet.staged_upload_files.clone();
        let summary = materialize_restore_execution_effects_packet_readiness_summary(
            RestoreExecutionEffectsPacketReadinessMaterializeRequest {
                execution_effects_packet: Some(packet),
                official_restore_worker_image_proof_ref:
                    ".omx/artifacts/restore-execution-effects-live-packet-current/summary.json"
                        .to_string(),
            },
        );

        assert!(!summary.packet_checks.live_packet_field_shape_ready);
        assert!(
            !summary
                .stop_line
                .rust_restore_execution_effects_packet_ready
        );
        assert!(!summary.stop_line.uploads_extraction_owner_transfer_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
    }

    #[test]
    fn rejects_packet_with_path_shaped_archive_filename() {
        let mut packet = sample_packet();
        packet.filename = "../2026-06-01.tar.gz".to_string();
        let summary = materialize_restore_execution_effects_packet_readiness_summary(
            RestoreExecutionEffectsPacketReadinessMaterializeRequest {
                execution_effects_packet: Some(packet),
                official_restore_worker_image_proof_ref:
                    ".omx/artifacts/restore-execution-effects-live-packet-current/summary.json"
                        .to_string(),
            },
        );

        assert!(!summary.packet_checks.live_packet_field_shape_ready);
        assert!(
            !summary
                .stop_line
                .rust_restore_execution_effects_packet_ready
        );
        assert!(!summary.stop_line.restore_runtime_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
    }

    #[test]
    fn official_image_proof_is_required_for_packet_ready() {
        let summary = materialize_restore_execution_effects_packet_readiness_summary(
            RestoreExecutionEffectsPacketReadinessMaterializeRequest {
                execution_effects_packet: Some(sample_packet()),
                official_restore_worker_image_proof_ref: String::new(),
            },
        );

        assert!(summary.packet_checks.live_packet_field_shape_ready);
        assert!(!summary.stop_line.official_restore_worker_image_proof_ready);
        assert!(
            !summary
                .stop_line
                .rust_restore_execution_effects_packet_ready
        );
    }

    #[test]
    fn path_confused_official_image_proof_ref_does_not_ready_packet() {
        let summary = materialize_restore_execution_effects_packet_readiness_summary(
            RestoreExecutionEffectsPacketReadinessMaterializeRequest {
                execution_effects_packet: Some(sample_packet()),
                official_restore_worker_image_proof_ref:
                    ".omx/artifacts/restore-execution-effects-live-packet-current/../tampered/summary.json"
                        .to_string(),
            },
        );

        assert!(summary.packet_checks.live_packet_field_shape_ready);
        assert!(!summary.stop_line.official_restore_worker_image_proof_ready);
        assert!(
            !summary
                .stop_line
                .rust_restore_execution_effects_packet_ready
        );
        assert!(!summary.stop_line.restore_runtime_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn separator_only_official_image_proof_is_not_material_evidence() {
        let summary = materialize_restore_execution_effects_packet_readiness_summary(
            RestoreExecutionEffectsPacketReadinessMaterializeRequest {
                execution_effects_packet: Some(sample_packet()),
                official_restore_worker_image_proof_ref: "::--//".to_string(),
            },
        );

        assert!(summary.packet_checks.live_packet_field_shape_ready);
        assert!(!summary.stop_line.official_restore_worker_image_proof_ready);
        assert!(
            !summary
                .stop_line
                .rust_restore_execution_effects_packet_ready
        );
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }
}
