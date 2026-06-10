use serde::{Deserialize, Serialize};

pub const RESTORE_WORKER_REPO_TARGET_READINESS_STOP_LINE: &str = "Restore worker repo-target image proof readiness is Rust materialized proof-shape evidence only: it can bind a typed repo-target build/probe packet showing registry metadata, Docker build, selected compose stack, and live restore-worker probe readiness, but it does not execute restore/import, transfer restore runtime ownership, transfer storage/artifact ownership, broaden /api, or retire Python.";

const REQUIRED_REPO_TARGET_PACKET_FIELDS: [&str; 10] = [
    "image_tag",
    "compose_project",
    "rust_builder_image",
    "restore_worker_repo_target_runner_ready",
    "rust_builder_registry_metadata_ready",
    "repo_target_build_ready",
    "repo_target_stack_prepared",
    "repo_target_compose_started",
    "repo_target_live_probe_ready",
    "official_restore_worker_image_proof_ready",
];

const RESTORE_WORKER_REPO_TARGET_NON_CLAIMS: [&str; 6] = [
    "It does not execute restore/import work.",
    "It does not prove restore/import status closeout handoff.",
    "It does not prove rollback after Rust restore effects.",
    "It does not prove storage/artifact ownership handoff.",
    "It does not prove broad public /api cutover.",
    "It does not prove Python retirement.",
];

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreWorkerRepoTargetProbePacket {
    pub image_tag: String,
    pub compose_project: String,
    pub rust_builder_image: String,
    pub restore_worker_repo_target_runner_ready: bool,
    pub rust_builder_registry_metadata_ready: bool,
    pub repo_target_build_ready: bool,
    pub repo_target_stack_prepared: bool,
    pub repo_target_compose_started: bool,
    pub repo_target_live_probe_ready: bool,
    pub official_restore_worker_image_proof_ready: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreWorkerRepoTargetReadinessMaterializeRequest {
    #[serde(default)]
    pub repo_target_probe_packet: Option<RestoreWorkerRepoTargetProbePacket>,
    #[serde(default)]
    pub repo_target_runtime_shape_ref: String,
    #[serde(default)]
    pub repo_target_build_probe_record_ref: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreWorkerRepoTargetPacketChecks {
    pub repo_target_probe_packet_present: bool,
    pub repo_target_probe_packet_field_shape_ready: bool,
    pub repo_target_probe_packet_nonclaims_preserved: bool,
    pub repo_target_runtime_shape_ready: bool,
    pub repo_target_build_probe_recorded: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreWorkerRepoTargetStopLine {
    pub restore_worker_repo_target_readiness_truth_ready: bool,
    pub repo_target_runtime_shape_ready: bool,
    pub repo_target_build_probe_recorded: bool,
    pub restore_worker_repo_target_probe_shape_ready: bool,
    pub rust_builder_registry_metadata_ready: bool,
    pub repo_target_build_ready: bool,
    pub repo_target_stack_prepared: bool,
    pub repo_target_compose_started: bool,
    pub repo_target_live_probe_ready: bool,
    pub official_restore_worker_image_proof_ready: bool,
    pub restore_runtime_handoff_ready: bool,
    pub storage_artifact_handoff_ready: bool,
    pub broad_public_api_cutover_ready: bool,
    pub python_retirement_ready: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreWorkerRepoTargetReadinessSummary {
    pub summary_kind: String,
    pub repo_target_probe_packet: Option<RestoreWorkerRepoTargetProbePacket>,
    pub required_repo_target_packet_fields: Vec<String>,
    pub packet_checks: RestoreWorkerRepoTargetPacketChecks,
    pub non_claims: Vec<String>,
    pub stop_line: RestoreWorkerRepoTargetStopLine,
    pub owner_boundary: String,
    pub materializer_stop_line: String,
    pub conclusion: String,
}

pub fn restore_worker_repo_target_required_fields() -> Vec<String> {
    REQUIRED_REPO_TARGET_PACKET_FIELDS
        .iter()
        .map(|field| (*field).to_string())
        .collect()
}

pub fn restore_worker_repo_target_non_claims() -> Vec<String> {
    RESTORE_WORKER_REPO_TARGET_NON_CLAIMS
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
    RESTORE_WORKER_REPO_TARGET_NON_CLAIMS
        .iter()
        .all(|required| non_claims.iter().any(|non_claim| non_claim == required))
}

fn repo_target_probe_packet_field_shape_ready(
    packet: Option<&RestoreWorkerRepoTargetProbePacket>,
) -> bool {
    let Some(packet) = packet else {
        return false;
    };

    has_material_evidence(&packet.image_tag)
        && packet.image_tag.contains("blackbox-rust-restore-worker")
        && has_material_evidence(&packet.compose_project)
        && has_material_evidence(&packet.rust_builder_image)
        && packet.restore_worker_repo_target_runner_ready
        && packet.rust_builder_registry_metadata_ready
        && packet.repo_target_build_ready
        && packet.repo_target_stack_prepared
        && packet.repo_target_compose_started
        && packet.repo_target_live_probe_ready
        && packet.official_restore_worker_image_proof_ready
}

pub fn materialize_restore_worker_repo_target_readiness_summary(
    request: RestoreWorkerRepoTargetReadinessMaterializeRequest,
) -> RestoreWorkerRepoTargetReadinessSummary {
    let non_claims = restore_worker_repo_target_non_claims();
    let repo_target_probe_packet_present = request.repo_target_probe_packet.is_some();
    let repo_target_probe_packet_field_shape_ready =
        repo_target_probe_packet_field_shape_ready(request.repo_target_probe_packet.as_ref());
    let repo_target_probe_packet_nonclaims_preserved = nonclaims_preserved(&non_claims);
    let repo_target_runtime_shape_ready =
        has_material_evidence(&request.repo_target_runtime_shape_ref)
            && repo_target_probe_packet_nonclaims_preserved;
    let repo_target_build_probe_recorded =
        has_material_evidence(&request.repo_target_build_probe_record_ref)
            && repo_target_probe_packet_nonclaims_preserved;
    let packet = request.repo_target_probe_packet.as_ref();
    let rust_builder_registry_metadata_ready = packet.is_some_and(|packet| {
        packet.rust_builder_registry_metadata_ready && repo_target_probe_packet_nonclaims_preserved
    });
    let repo_target_build_ready = packet.is_some_and(|packet| {
        packet.repo_target_build_ready && repo_target_probe_packet_nonclaims_preserved
    });
    let repo_target_stack_prepared = packet.is_some_and(|packet| {
        packet.repo_target_stack_prepared && repo_target_probe_packet_nonclaims_preserved
    });
    let repo_target_compose_started = packet.is_some_and(|packet| {
        packet.repo_target_compose_started && repo_target_probe_packet_nonclaims_preserved
    });
    let repo_target_live_probe_ready = packet.is_some_and(|packet| {
        packet.repo_target_live_probe_ready && repo_target_probe_packet_nonclaims_preserved
    });
    let official_restore_worker_image_proof_ready = repo_target_runtime_shape_ready
        && repo_target_build_probe_recorded
        && repo_target_probe_packet_field_shape_ready
        && repo_target_probe_packet_nonclaims_preserved;

    let conclusion = if official_restore_worker_image_proof_ready {
        "Restore worker repo-target image proof packet is shape-valid and bound to runtime-shape plus build-probe records, but this closes only official restore-worker image proof: restore runtime handoff, storage/artifact handoff, broad /api cutover, and Python retirement are still false."
    } else if repo_target_probe_packet_present {
        "Restore worker repo-target image proof packet is present but blocked by field-shape, runtime-shape, build-probe, or non-claim preservation requirements."
    } else {
        "Restore worker repo-target image proof readiness is packet-pending; current Rust proof shape is materialized without claiming official image proof or restore runtime handoff."
    };

    RestoreWorkerRepoTargetReadinessSummary {
        summary_kind: "restore_worker_repo_target_readiness".to_string(),
        repo_target_probe_packet: request.repo_target_probe_packet,
        required_repo_target_packet_fields: restore_worker_repo_target_required_fields(),
        packet_checks: RestoreWorkerRepoTargetPacketChecks {
            repo_target_probe_packet_present,
            repo_target_probe_packet_field_shape_ready,
            repo_target_probe_packet_nonclaims_preserved,
            repo_target_runtime_shape_ready,
            repo_target_build_probe_recorded,
        },
        non_claims,
        stop_line: RestoreWorkerRepoTargetStopLine {
            restore_worker_repo_target_readiness_truth_ready: true,
            repo_target_runtime_shape_ready,
            repo_target_build_probe_recorded,
            restore_worker_repo_target_probe_shape_ready: true,
            rust_builder_registry_metadata_ready,
            repo_target_build_ready,
            repo_target_stack_prepared,
            repo_target_compose_started,
            repo_target_live_probe_ready,
            official_restore_worker_image_proof_ready,
            restore_runtime_handoff_ready: false,
            storage_artifact_handoff_ready: false,
            broad_public_api_cutover_ready: false,
            python_retirement_ready: false,
        },
        owner_boundary: "Restore worker repo-target image proof remains below restore runtime handoff and storage/artifact handoff authority".to_string(),
        materializer_stop_line: RESTORE_WORKER_REPO_TARGET_READINESS_STOP_LINE.to_string(),
        conclusion: conclusion.to_string(),
    }
}

#[cfg(test)]
mod tests {
    use super::{
        RESTORE_WORKER_REPO_TARGET_READINESS_STOP_LINE, RestoreWorkerRepoTargetProbePacket,
        RestoreWorkerRepoTargetReadinessMaterializeRequest,
        materialize_restore_worker_repo_target_readiness_summary,
    };

    fn sample_packet() -> RestoreWorkerRepoTargetProbePacket {
        RestoreWorkerRepoTargetProbePacket {
            image_tag: "local/blackbox-rust-restore-worker:repo-target-probe".to_string(),
            compose_project: "blackbox-rust-drill".to_string(),
            rust_builder_image: "rust:1.90-slim".to_string(),
            restore_worker_repo_target_runner_ready: true,
            rust_builder_registry_metadata_ready: true,
            repo_target_build_ready: true,
            repo_target_stack_prepared: true,
            repo_target_compose_started: true,
            repo_target_live_probe_ready: true,
            official_restore_worker_image_proof_ready: true,
        }
    }

    fn proof_request(
        packet: Option<RestoreWorkerRepoTargetProbePacket>,
    ) -> RestoreWorkerRepoTargetReadinessMaterializeRequest {
        RestoreWorkerRepoTargetReadinessMaterializeRequest {
            repo_target_probe_packet: packet,
            repo_target_runtime_shape_ref:
                "Dockerfile/docker-compose/docker-entrypoint restore-worker target shape"
                    .to_string(),
            repo_target_build_probe_record_ref:
                ".omx/artifacts/restore-worker-repo-target-live-probe/summary.json".to_string(),
        }
    }

    #[test]
    fn materializes_pending_repo_target_shape_without_runtime_handoff_claims() {
        let summary = materialize_restore_worker_repo_target_readiness_summary(
            RestoreWorkerRepoTargetReadinessMaterializeRequest {
                repo_target_probe_packet: None,
                repo_target_runtime_shape_ref: String::new(),
                repo_target_build_probe_record_ref: String::new(),
            },
        );

        assert_eq!(summary.summary_kind, "restore_worker_repo_target_readiness");
        assert!(
            summary
                .stop_line
                .restore_worker_repo_target_readiness_truth_ready
        );
        assert!(
            summary
                .stop_line
                .restore_worker_repo_target_probe_shape_ready
        );
        assert!(!summary.stop_line.official_restore_worker_image_proof_ready);
        assert!(!summary.stop_line.repo_target_build_ready);
        assert!(!summary.stop_line.repo_target_live_probe_ready);
        assert!(!summary.stop_line.restore_runtime_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.broad_public_api_cutover_ready);
        assert!(!summary.stop_line.python_retirement_ready);
        assert_eq!(
            summary.materializer_stop_line,
            RESTORE_WORKER_REPO_TARGET_READINESS_STOP_LINE
        );
    }

    #[test]
    fn valid_packet_requires_runtime_shape_and_build_probe_refs() {
        let summary = materialize_restore_worker_repo_target_readiness_summary(
            RestoreWorkerRepoTargetReadinessMaterializeRequest {
                repo_target_probe_packet: Some(sample_packet()),
                repo_target_runtime_shape_ref: String::new(),
                repo_target_build_probe_record_ref: String::new(),
            },
        );

        assert!(
            summary
                .packet_checks
                .repo_target_probe_packet_field_shape_ready
        );
        assert!(!summary.packet_checks.repo_target_runtime_shape_ready);
        assert!(!summary.packet_checks.repo_target_build_probe_recorded);
        assert!(!summary.stop_line.official_restore_worker_image_proof_ready);
        assert!(!summary.stop_line.restore_runtime_handoff_ready);
    }

    #[test]
    fn separator_only_runtime_and_build_refs_do_not_ready_image_proof() {
        let summary = materialize_restore_worker_repo_target_readiness_summary(
            RestoreWorkerRepoTargetReadinessMaterializeRequest {
                repo_target_probe_packet: Some(sample_packet()),
                repo_target_runtime_shape_ref: " -- :: // __ ".to_string(),
                repo_target_build_probe_record_ref: " -- :: // __ ".to_string(),
            },
        );

        assert!(
            summary
                .packet_checks
                .repo_target_probe_packet_field_shape_ready
        );
        assert!(!summary.packet_checks.repo_target_runtime_shape_ready);
        assert!(!summary.packet_checks.repo_target_build_probe_recorded);
        assert!(!summary.stop_line.official_restore_worker_image_proof_ready);
        assert!(!summary.stop_line.restore_runtime_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.broad_public_api_cutover_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn separator_only_packet_identity_does_not_ready_image_proof() {
        let mut packet = sample_packet();
        packet.compose_project = "::".to_string();
        packet.rust_builder_image = "--".to_string();
        let summary =
            materialize_restore_worker_repo_target_readiness_summary(proof_request(Some(packet)));

        assert!(
            !summary
                .packet_checks
                .repo_target_probe_packet_field_shape_ready
        );
        assert!(summary.packet_checks.repo_target_runtime_shape_ready);
        assert!(summary.packet_checks.repo_target_build_probe_recorded);
        assert!(!summary.stop_line.official_restore_worker_image_proof_ready);
        assert!(!summary.stop_line.restore_runtime_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn valid_repo_target_image_proof_stays_below_handoff_and_retirement() {
        let summary = materialize_restore_worker_repo_target_readiness_summary(proof_request(
            Some(sample_packet()),
        ));

        assert!(summary.stop_line.repo_target_runtime_shape_ready);
        assert!(summary.stop_line.repo_target_build_probe_recorded);
        assert!(summary.stop_line.rust_builder_registry_metadata_ready);
        assert!(summary.stop_line.repo_target_build_ready);
        assert!(summary.stop_line.repo_target_stack_prepared);
        assert!(summary.stop_line.repo_target_compose_started);
        assert!(summary.stop_line.repo_target_live_probe_ready);
        assert!(summary.stop_line.official_restore_worker_image_proof_ready);
        assert!(!summary.stop_line.restore_runtime_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.broad_public_api_cutover_ready);
        assert!(!summary.stop_line.python_retirement_ready);
        assert!(
            summary
                .conclusion
                .contains("official restore-worker image proof")
        );
    }

    #[test]
    fn rejects_packet_with_registry_metadata_blocker() {
        let mut packet = sample_packet();
        packet.rust_builder_registry_metadata_ready = false;
        packet.official_restore_worker_image_proof_ready = false;
        let summary =
            materialize_restore_worker_repo_target_readiness_summary(proof_request(Some(packet)));

        assert!(summary.stop_line.repo_target_runtime_shape_ready);
        assert!(
            !summary
                .packet_checks
                .repo_target_probe_packet_field_shape_ready
        );
        assert!(!summary.stop_line.rust_builder_registry_metadata_ready);
        assert!(!summary.stop_line.official_restore_worker_image_proof_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
    }
}
