use serde::{Deserialize, Serialize};

use crate::restore_archive::{
    restore_artifact_summary_ref_shape_ready, restore_upload_effect_path_shape_ready,
};

pub const RESTORE_NO_DUAL_CLOSEOUT_READINESS_STOP_LINE: &str = "Restore no-dual / duplicate-closeout after rollback readiness is Rust materialized proof-shape evidence only: it can bind a typed observation showing queue drain/no-dual-consumer state, single Rust closeout writer, same-effects visibility reference, and exact rollback event identity, but it does not accept rollback-after-effects, transfer restore runtime ownership, transfer storage/artifact ownership, broaden /api, or retire Python.";

const REQUIRED_OBSERVATION_FIELDS: [&str; 17] = [
    "user_id",
    "job_id",
    "rollback_event_id",
    "rust_consumer_identity",
    "python_consumer_identity",
    "python_consumer_stopped",
    "rust_consumer_single_owner",
    "old_owner_queue_name",
    "old_owner_domain_depth",
    "rust_ready_queue_depth",
    "rust_processing_queue_depth",
    "same_effects_visibility_packet_ref",
    "python_visible_upload_paths",
    "async_job_closeout_writer",
    "async_job_closeout_count",
    "pre_rollback_async_job_status",
    "post_rollback_async_job_status",
];

const RESTORE_NO_DUAL_CLOSEOUT_NON_CLAIMS: [&str; 7] = [
    "It does not prove rollback after Rust restore effects.",
    "It does not prove restore executor live handoff.",
    "It does not prove restore runtime handoff.",
    "It does not prove storage/artifact ownership handoff.",
    "It does not prove broad public /api cutover.",
    "It does not prove Python retirement.",
    "Current no-dual / duplicate-closeout observation is a partial prerequisite only, not final restore after-effects acceptance.",
];

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreNoDualCloseoutObservation {
    pub user_id: String,
    pub job_id: String,
    pub rollback_event_id: String,
    pub rust_consumer_identity: String,
    pub python_consumer_identity: String,
    pub python_consumer_stopped: bool,
    pub rust_consumer_single_owner: bool,
    pub old_owner_queue_name: String,
    pub old_owner_domain_depth: u32,
    pub rust_ready_queue_depth: u32,
    pub rust_processing_queue_depth: u32,
    pub same_effects_visibility_packet_ref: String,
    pub python_visible_upload_paths: Vec<String>,
    pub async_job_closeout_writer: String,
    pub async_job_closeout_count: u32,
    pub pre_rollback_async_job_status: String,
    pub post_rollback_async_job_status: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreNoDualCloseoutReadinessMaterializeRequest {
    #[serde(default)]
    pub observation: Option<RestoreNoDualCloseoutObservation>,
    #[serde(default)]
    pub queue_drain_no_dual_consumer_observation_ref: String,
    #[serde(default)]
    pub restore_executor_live_handoff_ref: String,
    #[serde(default)]
    pub same_effects_visibility_packet_ref: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreNoDualCloseoutObservationChecks {
    pub observation_present: bool,
    pub observation_field_shape_ready: bool,
    pub observation_nonclaims_preserved: bool,
    pub queue_drain_no_dual_consumer_observation_ready: bool,
    pub restore_executor_live_handoff_ready: bool,
    pub same_effects_python_rollback_visibility_ready: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreNoDualCloseoutStopLine {
    pub restore_no_dual_closeout_readiness_truth_ready: bool,
    pub no_dual_consumer_or_duplicate_closeout_after_rollback_shape_ready: bool,
    pub no_dual_consumer_or_duplicate_closeout_after_rollback_ready: bool,
    pub queue_drain_no_dual_consumer_observation_ready: bool,
    pub restore_executor_live_handoff_ready: bool,
    pub same_effects_python_rollback_visibility_ready: bool,
    pub rollback_after_rust_restore_effects_ready: bool,
    pub restore_runtime_handoff_ready: bool,
    pub storage_artifact_handoff_ready: bool,
    pub broad_public_api_cutover_ready: bool,
    pub python_retirement_ready: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreNoDualCloseoutReadinessSummary {
    pub summary_kind: String,
    pub observation: Option<RestoreNoDualCloseoutObservation>,
    pub required_observation_fields: Vec<String>,
    pub observation_checks: RestoreNoDualCloseoutObservationChecks,
    pub non_claims: Vec<String>,
    pub stop_line: RestoreNoDualCloseoutStopLine,
    pub owner_boundary: String,
    pub materializer_stop_line: String,
    pub conclusion: String,
}

pub fn restore_no_dual_closeout_required_fields() -> Vec<String> {
    REQUIRED_OBSERVATION_FIELDS
        .iter()
        .map(|field| (*field).to_string())
        .collect()
}

pub fn restore_no_dual_closeout_non_claims() -> Vec<String> {
    RESTORE_NO_DUAL_CLOSEOUT_NON_CLAIMS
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

fn all_restore_upload_effect_paths_ready(values: &[String]) -> bool {
    values
        .iter()
        .all(|value| has_material_evidence(value) && restore_upload_effect_path_shape_ready(value))
}

fn all_material_evidence(values: &[String]) -> bool {
    values.iter().all(|value| has_material_evidence(value))
}

fn nonclaims_preserved(non_claims: &[String]) -> bool {
    RESTORE_NO_DUAL_CLOSEOUT_NON_CLAIMS
        .iter()
        .all(|required| non_claims.iter().any(|non_claim| non_claim == required))
}

fn status_before_rollback_ready(status: &str) -> bool {
    matches!(status, "running" | "completed")
}

fn status_after_rollback_ready(status: &str) -> bool {
    matches!(status, "completed" | "failed")
}

fn observation_field_shape_ready(observation: Option<&RestoreNoDualCloseoutObservation>) -> bool {
    let Some(observation) = observation else {
        return false;
    };

    has_material_evidence(&observation.user_id)
        && has_material_evidence(&observation.job_id)
        && has_material_evidence(&observation.rollback_event_id)
        && has_material_evidence(&observation.rust_consumer_identity)
        && has_material_evidence(&observation.python_consumer_identity)
        && observation.python_consumer_stopped
        && observation.rust_consumer_single_owner
        && has_material_evidence(&observation.old_owner_queue_name)
        && observation.old_owner_domain_depth == 0
        && observation.rust_ready_queue_depth == 0
        && observation.rust_processing_queue_depth == 0
        && has_material_evidence(&observation.same_effects_visibility_packet_ref)
        && restore_artifact_summary_ref_shape_ready(&observation.same_effects_visibility_packet_ref)
        && !observation.python_visible_upload_paths.is_empty()
        && all_material_evidence(&observation.python_visible_upload_paths)
        && all_restore_upload_effect_paths_ready(&observation.python_visible_upload_paths)
        && observation.async_job_closeout_writer == "rust"
        && observation.async_job_closeout_count == 1
        && status_before_rollback_ready(&observation.pre_rollback_async_job_status)
        && status_after_rollback_ready(&observation.post_rollback_async_job_status)
}

pub fn materialize_restore_no_dual_closeout_readiness_summary(
    request: RestoreNoDualCloseoutReadinessMaterializeRequest,
) -> RestoreNoDualCloseoutReadinessSummary {
    let non_claims = restore_no_dual_closeout_non_claims();
    let observation_present = request.observation.is_some();
    let observation_field_shape_ready = observation_field_shape_ready(request.observation.as_ref());
    let observation_nonclaims_preserved = nonclaims_preserved(&non_claims);
    let queue_ref_has_material_evidence =
        has_material_evidence(&request.queue_drain_no_dual_consumer_observation_ref);
    let queue_drain_no_dual_consumer_observation_ready = restore_artifact_summary_ref_shape_ready(
        &request.queue_drain_no_dual_consumer_observation_ref,
    ) && queue_ref_has_material_evidence
        && observation_nonclaims_preserved;
    let restore_executor_live_handoff_ready = queue_drain_no_dual_consumer_observation_ready
        && restore_artifact_summary_ref_shape_ready(&request.restore_executor_live_handoff_ref)
        && has_material_evidence(&request.restore_executor_live_handoff_ref);
    let same_effects_python_rollback_visibility_ready = restore_executor_live_handoff_ready
        && restore_artifact_summary_ref_shape_ready(&request.same_effects_visibility_packet_ref)
        && has_material_evidence(&request.same_effects_visibility_packet_ref);
    let no_dual_consumer_or_duplicate_closeout_after_rollback_ready =
        same_effects_python_rollback_visibility_ready
            && observation_field_shape_ready
            && observation_nonclaims_preserved;

    let conclusion = if no_dual_consumer_or_duplicate_closeout_after_rollback_ready {
        "No-dual / duplicate-closeout after rollback observation is shape-valid and bound to queue, executor, and same-effects visibility references, but this remains observation evidence only: rollback-after-effects acceptance, restore runtime handoff, storage/artifact handoff, broad /api cutover, and Python retirement are still false."
    } else if observation_present {
        "No-dual / duplicate-closeout after rollback observation is present but blocked by field-shape, queue, executor, or same-effects visibility proof requirements."
    } else {
        "No-dual / duplicate-closeout after rollback readiness is observation-pending; current Rust proof shape is materialized without claiming rollback-after-effects acceptance."
    };

    RestoreNoDualCloseoutReadinessSummary {
        summary_kind: "restore_no_dual_closeout_readiness".to_string(),
        observation: request.observation,
        required_observation_fields: restore_no_dual_closeout_required_fields(),
        observation_checks: RestoreNoDualCloseoutObservationChecks {
            observation_present,
            observation_field_shape_ready,
            observation_nonclaims_preserved,
            queue_drain_no_dual_consumer_observation_ready,
            restore_executor_live_handoff_ready,
            same_effects_python_rollback_visibility_ready,
        },
        non_claims,
        stop_line: RestoreNoDualCloseoutStopLine {
            restore_no_dual_closeout_readiness_truth_ready: true,
            no_dual_consumer_or_duplicate_closeout_after_rollback_shape_ready: true,
            no_dual_consumer_or_duplicate_closeout_after_rollback_ready,
            queue_drain_no_dual_consumer_observation_ready,
            restore_executor_live_handoff_ready,
            same_effects_python_rollback_visibility_ready,
            rollback_after_rust_restore_effects_ready: false,
            restore_runtime_handoff_ready: false,
            storage_artifact_handoff_ready: false,
            broad_public_api_cutover_ready: false,
            python_retirement_ready: false,
        },
        owner_boundary: "No-dual / duplicate-closeout after rollback remains below rollback-after-effects acceptance, restore runtime handoff, and storage/artifact handoff authority".to_string(),
        materializer_stop_line: RESTORE_NO_DUAL_CLOSEOUT_READINESS_STOP_LINE.to_string(),
        conclusion: conclusion.to_string(),
    }
}

#[cfg(test)]
mod tests {
    use super::{
        RESTORE_NO_DUAL_CLOSEOUT_READINESS_STOP_LINE, RestoreNoDualCloseoutObservation,
        RestoreNoDualCloseoutReadinessMaterializeRequest,
        materialize_restore_no_dual_closeout_readiness_summary,
    };

    fn sample_observation() -> RestoreNoDualCloseoutObservation {
        RestoreNoDualCloseoutObservation {
            user_id: "c056cac0-74f1-43d2-b199-7725d062d9d2".to_string(),
            job_id: "f927c118-664c-4abc-9c68-66e05a0676ee".to_string(),
            rollback_event_id: "restore-exact-route-local-rollback-20260602T154523Z".to_string(),
            rust_consumer_identity: "blackbox-rust-drill-blackbox-rust-restore-worker-1"
                .to_string(),
            python_consumer_identity: "blackbox-rust-drill-blackbox-worker-1".to_string(),
            python_consumer_stopped: true,
            rust_consumer_single_owner: true,
            old_owner_queue_name: "taskiq".to_string(),
            old_owner_domain_depth: 0,
            rust_ready_queue_depth: 0,
            rust_processing_queue_depth: 0,
            same_effects_visibility_packet_ref:
                ".omx/artifacts/restore-same-effects-python-rollback-visibility-current/summary.json"
                    .to_string(),
            python_visible_upload_paths: vec!["uploads/live-restore-upload.txt".to_string()],
            async_job_closeout_writer: "rust".to_string(),
            async_job_closeout_count: 1,
            pre_rollback_async_job_status: "completed".to_string(),
            post_rollback_async_job_status: "completed".to_string(),
        }
    }

    fn proof_request(
        observation: Option<RestoreNoDualCloseoutObservation>,
    ) -> RestoreNoDualCloseoutReadinessMaterializeRequest {
        RestoreNoDualCloseoutReadinessMaterializeRequest {
            observation,
            queue_drain_no_dual_consumer_observation_ref:
                ".omx/artifacts/restore-handoff-runtime-probe-for-no-dual-current-fixed/summary.json"
                    .to_string(),
            restore_executor_live_handoff_ref:
                ".omx/artifacts/restore-handoff-runtime-probe-for-no-dual-current-fixed/summary.json"
                    .to_string(),
            same_effects_visibility_packet_ref:
                ".omx/artifacts/restore-same-effects-python-rollback-visibility-current/summary.json"
                    .to_string(),
        }
    }

    #[test]
    fn materializes_pending_observation_without_rollback_after_effects_claims() {
        let summary = materialize_restore_no_dual_closeout_readiness_summary(
            RestoreNoDualCloseoutReadinessMaterializeRequest {
                observation: None,
                queue_drain_no_dual_consumer_observation_ref: String::new(),
                restore_executor_live_handoff_ref: String::new(),
                same_effects_visibility_packet_ref: String::new(),
            },
        );

        assert_eq!(summary.summary_kind, "restore_no_dual_closeout_readiness");
        assert!(
            summary
                .stop_line
                .restore_no_dual_closeout_readiness_truth_ready
        );
        assert!(
            summary
                .stop_line
                .no_dual_consumer_or_duplicate_closeout_after_rollback_shape_ready
        );
        assert!(
            !summary
                .stop_line
                .no_dual_consumer_or_duplicate_closeout_after_rollback_ready
        );
        assert!(
            !summary
                .stop_line
                .queue_drain_no_dual_consumer_observation_ready
        );
        assert!(!summary.stop_line.restore_executor_live_handoff_ready);
        assert!(
            !summary
                .stop_line
                .same_effects_python_rollback_visibility_ready
        );
        assert!(!summary.stop_line.rollback_after_rust_restore_effects_ready);
        assert!(!summary.stop_line.restore_runtime_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
        assert_eq!(
            summary.materializer_stop_line,
            RESTORE_NO_DUAL_CLOSEOUT_READINESS_STOP_LINE
        );
    }

    #[test]
    fn valid_observation_requires_executor_reference() {
        let summary = materialize_restore_no_dual_closeout_readiness_summary(
            RestoreNoDualCloseoutReadinessMaterializeRequest {
                observation: Some(sample_observation()),
                queue_drain_no_dual_consumer_observation_ref:
                    ".omx/artifacts/restore-handoff-runtime-probe-for-no-dual-current-fixed/summary.json"
                        .to_string(),
                restore_executor_live_handoff_ref: String::new(),
                same_effects_visibility_packet_ref:
                    ".omx/artifacts/restore-same-effects-python-rollback-visibility-current/summary.json"
                        .to_string(),
            },
        );

        assert!(summary.observation_checks.observation_field_shape_ready);
        assert!(
            summary
                .stop_line
                .queue_drain_no_dual_consumer_observation_ready
        );
        assert!(!summary.stop_line.restore_executor_live_handoff_ready);
        assert!(
            !summary
                .stop_line
                .no_dual_consumer_or_duplicate_closeout_after_rollback_ready
        );
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
    }

    #[test]
    fn valid_observation_stays_below_handoff_and_retirement() {
        let summary = materialize_restore_no_dual_closeout_readiness_summary(proof_request(Some(
            sample_observation(),
        )));

        assert!(summary.observation_checks.observation_field_shape_ready);
        assert!(
            summary
                .stop_line
                .queue_drain_no_dual_consumer_observation_ready
        );
        assert!(summary.stop_line.restore_executor_live_handoff_ready);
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
        assert!(!summary.stop_line.rollback_after_rust_restore_effects_ready);
        assert!(!summary.stop_line.restore_runtime_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.broad_public_api_cutover_ready);
        assert!(!summary.stop_line.python_retirement_ready);
        assert!(summary.conclusion.contains("observation evidence only"));
    }

    #[test]
    fn rejects_duplicate_closeout_writer_count() {
        let mut observation = sample_observation();
        observation.async_job_closeout_count = 2;
        let summary = materialize_restore_no_dual_closeout_readiness_summary(proof_request(Some(
            observation,
        )));

        assert!(!summary.observation_checks.observation_field_shape_ready);
        assert!(
            !summary
                .stop_line
                .no_dual_consumer_or_duplicate_closeout_after_rollback_ready
        );
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
    }
    #[test]
    fn rejects_separator_only_consumer_identity_and_old_owner_queue() {
        let mut observation = sample_observation();
        observation.rust_consumer_identity = ":::".to_string();
        observation.python_consumer_identity = "---".to_string();
        observation.old_owner_queue_name = "///".to_string();
        let summary = materialize_restore_no_dual_closeout_readiness_summary(proof_request(Some(
            observation,
        )));

        assert!(!summary.observation_checks.observation_field_shape_ready);
        assert!(
            !summary
                .stop_line
                .no_dual_consumer_or_duplicate_closeout_after_rollback_ready
        );
        assert!(!summary.stop_line.restore_runtime_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
    }

    #[test]
    fn rejects_separator_only_restore_event_identity() {
        let mut observation = sample_observation();
        observation.user_id = ":::".to_string();
        observation.job_id = "---".to_string();
        observation.rollback_event_id = "///".to_string();
        let summary = materialize_restore_no_dual_closeout_readiness_summary(proof_request(Some(
            observation,
        )));

        assert!(!summary.observation_checks.observation_field_shape_ready);
        assert!(
            !summary
                .stop_line
                .no_dual_consumer_or_duplicate_closeout_after_rollback_ready
        );
        assert!(!summary.stop_line.restore_runtime_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn rejects_separator_only_visibility_ref_and_upload_paths() {
        let mut observation = sample_observation();
        observation.same_effects_visibility_packet_ref = "::--//".to_string();
        observation.python_visible_upload_paths = vec!["///".to_string()];
        let summary = materialize_restore_no_dual_closeout_readiness_summary(proof_request(Some(
            observation,
        )));

        assert!(!summary.observation_checks.observation_field_shape_ready);
        assert!(
            !summary
                .stop_line
                .no_dual_consumer_or_duplicate_closeout_after_rollback_ready
        );
        assert!(!summary.stop_line.restore_runtime_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn rejects_path_confused_summary_refs_without_no_dual_or_handoff_claims() {
        let mut observation = sample_observation();
        observation.same_effects_visibility_packet_ref =
            ".omx/artifacts/restore-same-effects-python-rollback-visibility-current/../tampered/summary.json"
                .to_string();
        let summary = materialize_restore_no_dual_closeout_readiness_summary(
            RestoreNoDualCloseoutReadinessMaterializeRequest {
                observation: Some(observation),
                queue_drain_no_dual_consumer_observation_ref:
                    ".omx/artifacts/restore-handoff-runtime-probe-for-no-dual-current-fixed/../tampered/summary.json"
                        .to_string(),
                restore_executor_live_handoff_ref:
                    ".omx/artifacts/restore-handoff-runtime-probe-for-no-dual-current-fixed\\summary.json"
                        .to_string(),
                same_effects_visibility_packet_ref:
                    "restore-same-effects-python-rollback-visibility-current/summary.json"
                        .to_string(),
            },
        );

        assert!(!summary.observation_checks.observation_field_shape_ready);
        assert!(
            !summary
                .stop_line
                .queue_drain_no_dual_consumer_observation_ready
        );
        assert!(!summary.stop_line.restore_executor_live_handoff_ready);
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
        assert!(!summary.stop_line.restore_runtime_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn rejects_traversing_python_visible_upload_path() {
        let mut observation = sample_observation();
        observation.python_visible_upload_paths = vec!["uploads/../escape.txt".to_string()];
        let summary = materialize_restore_no_dual_closeout_readiness_summary(proof_request(Some(
            observation,
        )));

        assert!(!summary.observation_checks.observation_field_shape_ready);
        assert!(
            !summary
                .stop_line
                .no_dual_consumer_or_duplicate_closeout_after_rollback_ready
        );
        assert!(!summary.stop_line.restore_runtime_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
    }

    #[test]
    fn separator_only_dependency_refs_do_not_ready_no_dual_closeout() {
        let summary = materialize_restore_no_dual_closeout_readiness_summary(
            RestoreNoDualCloseoutReadinessMaterializeRequest {
                observation: Some(sample_observation()),
                queue_drain_no_dual_consumer_observation_ref: "::".to_string(),
                restore_executor_live_handoff_ref: "--".to_string(),
                same_effects_visibility_packet_ref: "///".to_string(),
            },
        );

        assert!(summary.observation_checks.observation_field_shape_ready);
        assert!(
            !summary
                .stop_line
                .queue_drain_no_dual_consumer_observation_ready
        );
        assert!(!summary.stop_line.restore_executor_live_handoff_ready);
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
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }
}
