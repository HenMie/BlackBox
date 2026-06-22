use std::collections::{BTreeMap, BTreeSet};

use serde::{Deserialize, Serialize};

use crate::restore_archive::restore_artifact_summary_ref_shape_ready;

pub const CLEANUP_HANDOFF_EVIDENCE_STOP_LINE: &str = "Cleanup handoff evidence is Phase 3 decision evidence only: it evaluates Rust write/discover proof for every storage artifact class, old Python owner stop-writing proof, old-cleaner disablement proof, rollback discoverability after a real handoff, and external storage sign-off before any cleanup authority transfer; it does not delete files, disable Python cleanup, flip route-owner manifest storage fields, complete storage/artifact handoff, broaden /api, or retire Python.";

pub const CLEANUP_PARTIAL_ARTIFACT_WRITE_OBSERVATION_STOP_LINE: &str = "Cleanup partial artifact write observation is Rust evidence-matrix prep only: it records one artifact class with Rust write and Rust discover/serve evidence refs while intentionally leaving old-owner stop-writing, old-cleaner disablement, rollback discoverability, external sign-off, cleanup handoff, storage/artifact handoff, broad /api cutover, and Python retirement unproven.";

pub const CLEANUP_ARTIFACT_WRITE_STOP_WRITING_OBSERVATION_STOP_LINE: &str = "Cleanup artifact write plus stop-writing observation is class-scoped evidence only: it records one required artifact class with Rust write/discover and old-owner stop-writing evidence refs while intentionally leaving all other artifact classes, old-cleaner disablement, rollback discoverability after a real handoff, external sign-off, cleanup handoff, storage/artifact handoff, broad /api cutover, and Python retirement unproven; it does not disable cleanup, delete files, or flip storage ownership.";

pub const CLEANUP_PARTIAL_ARTIFACT_WRITE_MATRIX_STOP_LINE: &str = "Cleanup partial artifact write matrix is Rust evidence-matrix prep only: it aggregates Rust write/discover evidence for every required storage artifact class while intentionally leaving old-owner stop-writing, old-cleaner disablement, rollback discoverability after a real handoff, external sign-off, cleanup handoff, storage/artifact handoff, broad /api cutover, and Python retirement unproven.";

pub const CLEANUP_ROLLBACK_ARTIFACT_DISCOVERABILITY_OBSERVATION_STOP_LINE: &str = "Cleanup rollback artifact discoverability observation is class-scoped rollback evidence only: it records one required artifact class with Python rollback list/read-or-serve, duplicate-deletion/orphan-safety, same-artifact, and post-handoff drill evidence refs while intentionally leaving cleanup handoff, storage/artifact handoff, broad /api cutover, and Python retirement unproven.";

pub const CLEANUP_OLD_CLEANUP_DISABLEMENT_OBSERVATION_STOP_LINE: &str = "Cleanup old-cleaner disablement observation is class-scoped evidence only: it records one required artifact class with old cleanup disablement and duplicate-deletion/orphan-safety evidence refs while intentionally leaving all other artifact classes, rollback discoverability after a real handoff, external sign-off, cleanup handoff, storage/artifact handoff, broad /api cutover, and Python retirement unproven; it does not disable cleanup or delete files.";

pub const CLEANUP_ARTIFACT_CLASS_PREREQUISITE_PACKET_STOP_LINE: &str = "Cleanup artifact-class prerequisite packet is same-class evidence only: it binds one required artifact class across Rust write/discover plus old-owner stop-writing, old-cleaner disablement, duplicate-deletion/orphan-safety, and rollback discoverability evidence while intentionally leaving all other artifact classes, external sign-off, global cleanup handoff, storage/artifact handoff, broad /api cutover, and Python retirement unproven; it does not disable cleanup, delete files, or flip storage ownership.";

pub const CLEANUP_ARTIFACT_CLASS_PREREQUISITE_MATRIX_STOP_LINE: &str = "Cleanup artifact-class prerequisite matrix is all-class prerequisite evidence only: it aggregates same-class prerequisite packets for every required cleanup artifact class while intentionally leaving external sign-off, route-owner manifest storage flip, storage migration ADR approval, global cleanup handoff, storage/artifact handoff, broad /api cutover, and Python retirement unproven; it does not disable cleanup, delete files, or flip storage ownership.";

pub const CLEANUP_HANDOFF_CURRENT_SUMMARY_STOP_LINE: &str = "Cleanup handoff current summary is Rust materialized blocker/evidence shape only: it can bind all-class cleanup prerequisite evidence to external sign-off, route-owner manifest storage flip, and storage migration ADR references, but it does not execute cleanup, disable Python cleanup, transfer live cleanup authority, complete storage/artifact handoff, broaden /api, or retire Python.";

const CLEANUP_PARTIAL_ARTIFACT_WRITE_OBSERVATION_OWNER_BOUNDARY: &str =
    "Rust artifact write/discover evidence below Python cleanup authority";
const CLEANUP_ARTIFACT_WRITE_STOP_WRITING_OBSERVATION_OWNER_BOUNDARY: &str = "Class-scoped Rust artifact write and old-owner stop-writing evidence below cleanup handoff authority";
const CLEANUP_ROLLBACK_ARTIFACT_DISCOVERABILITY_OBSERVATION_OWNER_BOUNDARY: &str =
    "Python rollback discoverability evidence below cleanup handoff authority";
const CLEANUP_OLD_CLEANUP_DISABLEMENT_OBSERVATION_OWNER_BOUNDARY: &str =
    "Class-scoped old-cleaner disablement evidence below cleanup handoff authority";
const CLEANUP_ARTIFACT_CLASS_PREREQUISITE_PACKET_OWNER_BOUNDARY: &str =
    "Same-class cleanup prerequisite evidence below global cleanup handoff authority";
const CLEANUP_ARTIFACT_CLASS_PREREQUISITE_MATRIX_OWNER_BOUNDARY: &str =
    "All-class cleanup prerequisites below external sign-off and storage owner transfer";
const CLEANUP_HANDOFF_CURRENT_SUMMARY_OWNER_BOUNDARY: &str =
    "Cleanup current summary evidence below live cleanup/storage handoff authority";

const REQUIRED_ARTIFACT_CLASSES: [&str; 4] = [
    "backup_artifact",
    "export_artifact",
    "restore_artifact",
    "upload_media_generated_image",
];

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupArtifactWriteObservation {
    pub artifact_class: String,
    pub rust_write_evidence_ref: String,
    pub rust_discover_or_serve_evidence_ref: String,
    pub old_owner_stop_writing_evidence_ref: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupPartialArtifactWriteObservationRequest {
    pub artifact_class: String,
    pub rust_write_evidence_ref: String,
    pub rust_discover_or_serve_evidence_ref: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupPartialArtifactWriteObservationContract {
    pub observation: CleanupArtifactWriteObservation,
    pub rust_write_ready: bool,
    pub rust_discover_or_serve_ready: bool,
    pub old_owner_stop_writing_ready: bool,
    pub cleanup_handoff_ready: bool,
    pub owner_boundary: String,
    pub stop_line: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupArtifactWriteStopWritingObservationRequest {
    pub artifact_class: String,
    pub rust_write_evidence_ref: String,
    pub rust_discover_or_serve_evidence_ref: String,
    pub old_owner_stop_writing_evidence_ref: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupArtifactWriteStopWritingObservationContract {
    pub observation: CleanupArtifactWriteObservation,
    pub rust_write_ready: bool,
    pub rust_discover_or_serve_ready: bool,
    pub old_owner_stop_writing_ready: bool,
    pub cleanup_handoff_ready: bool,
    pub storage_artifact_handoff_ready: bool,
    pub owner_boundary: String,
    pub stop_line: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupPartialArtifactWriteMatrixRequest {
    pub artifact_observations: Vec<CleanupPartialArtifactWriteObservationRequest>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupPartialArtifactWriteMatrixArtifactStatus {
    pub artifact_class: String,
    pub rust_write_ready: bool,
    pub rust_discover_or_serve_ready: bool,
    pub old_owner_stop_writing_ready: bool,
    pub old_cleanup_path_disabled_ready: bool,
    pub rollback_discoverability_after_real_handoff_ready: bool,
    pub external_storage_signoff_ready: bool,
    pub artifact_class_cleanup_handoff_ready: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupPartialArtifactWriteMatrixContract {
    pub partial_observations: Vec<CleanupPartialArtifactWriteObservationContract>,
    pub required_artifact_classes: Vec<String>,
    pub missing_artifact_classes: Vec<String>,
    pub artifact_class_evidence: Vec<CleanupPartialArtifactWriteMatrixArtifactStatus>,
    pub rust_write_matrix_ready: bool,
    pub old_owner_stop_writing_ready: bool,
    pub old_cleanup_path_disabled_ready: bool,
    pub rollback_discoverability_after_real_handoff_ready: bool,
    pub external_storage_signoff_ready: bool,
    pub cleanup_handoff_ready: bool,
    pub storage_artifact_handoff_ready: bool,
    pub missing_cleanup_primitives: Vec<String>,
    pub owner_boundary: String,
    pub stop_line: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupRollbackDiscoverabilityArtifactObservationRequest {
    pub artifact_class: String,
    pub python_rollback_list_evidence_ref: String,
    pub python_rollback_read_or_serve_evidence_ref: String,
    pub no_duplicate_deletion_or_orphan_evidence_ref: String,
    pub post_handoff_drill_evidence_ref: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupRollbackDiscoverabilityArtifactObservationContract {
    pub observation: CleanupRollbackDiscoverabilityArtifactObservation,
    pub rollback_discoverability_after_real_handoff_ready: bool,
    pub cleanup_handoff_ready: bool,
    pub storage_artifact_handoff_ready: bool,
    pub owner_boundary: String,
    pub stop_line: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupOldCleanupDisablementObservation {
    pub artifact_class: String,
    pub old_cleanup_disabled_evidence_ref: String,
    pub no_duplicate_deletion_or_orphan_evidence_ref: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupOldCleanupDisablementObservationRequest {
    pub artifact_class: String,
    pub old_cleanup_disabled_evidence_ref: String,
    pub no_duplicate_deletion_or_orphan_evidence_ref: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupOldCleanupDisablementObservationContract {
    pub observation: CleanupOldCleanupDisablementObservation,
    pub old_cleanup_path_disabled_ready: bool,
    pub no_duplicate_deletion_or_orphan_ready: bool,
    pub cleanup_handoff_ready: bool,
    pub storage_artifact_handoff_ready: bool,
    pub owner_boundary: String,
    pub stop_line: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupArtifactClassPrerequisitePacketRequest {
    pub artifact_write_stop_writing: CleanupArtifactWriteStopWritingObservationContract,
    pub old_cleanup_disablement: CleanupOldCleanupDisablementObservationContract,
    pub rollback_discoverability: CleanupRollbackDiscoverabilityArtifactObservationContract,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupArtifactClassPrerequisitePacketMaterializeRequest {
    pub artifact_write_stop_writing: CleanupArtifactWriteStopWritingObservationRequest,
    pub old_cleanup_disablement: CleanupOldCleanupDisablementObservationRequest,
    pub rollback_discoverability: CleanupRollbackDiscoverabilityArtifactObservationRequest,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupArtifactClassPrerequisitePacket {
    pub artifact_class: String,
    pub artifact_write_observation: CleanupArtifactWriteObservation,
    pub old_cleanup_disablement_observation: CleanupOldCleanupDisablementObservation,
    pub rollback_discoverability_observation: CleanupRollbackDiscoverabilityArtifactObservation,
    pub rust_write_ready: bool,
    pub rust_discover_or_serve_ready: bool,
    pub old_owner_stop_writing_ready: bool,
    pub old_cleanup_path_disabled_ready: bool,
    pub no_duplicate_deletion_or_orphan_ready: bool,
    pub rollback_discoverability_after_real_handoff_ready: bool,
    pub artifact_class_cleanup_prerequisites_ready: bool,
    pub cleanup_handoff_ready: bool,
    pub storage_artifact_handoff_ready: bool,
    pub owner_boundary: String,
    pub stop_line: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupArtifactClassPrerequisiteMatrixRequest {
    pub prerequisite_packets: Vec<CleanupArtifactClassPrerequisitePacket>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupArtifactClassPrerequisiteMatrixMaterializeRequest {
    pub prerequisite_packets: Vec<CleanupArtifactClassPrerequisitePacketMaterializeRequest>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupArtifactClassPrerequisiteMatrix {
    pub prerequisite_packets: Vec<CleanupArtifactClassPrerequisitePacket>,
    pub required_artifact_classes: Vec<String>,
    pub artifact_class_evidence: Vec<CleanupArtifactClassEvidenceStatus>,
    pub all_artifact_class_cleanup_prerequisites_ready: bool,
    pub external_storage_signoff_ready: bool,
    pub route_owner_manifest_storage_flip_ready: bool,
    pub storage_migration_adr_approval_ready: bool,
    pub cleanup_handoff_ready: bool,
    pub storage_artifact_handoff_ready: bool,
    pub missing_handoff_gates: Vec<String>,
    pub owner_boundary: String,
    pub stop_line: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupHandoffCurrentSummaryMaterializeRequest {
    pub prerequisite_matrix: CleanupArtifactClassPrerequisiteMatrix,
    #[serde(default)]
    pub rollback_discoverability_after_real_handoff_ref: String,
    #[serde(default)]
    pub external_storage_signoff_verdict_ref: String,
    #[serde(default)]
    pub route_owner_manifest_storage_flip_ref: String,
    #[serde(default)]
    pub storage_migration_adr_approval_ref: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupHandoffCurrentSummaryArtifactStatus {
    pub rust_write_ready: bool,
    pub rust_discover_or_serve_ready: bool,
    pub old_owner_stop_writing_ready: bool,
    pub old_cleanup_path_disabled_ready: bool,
    pub no_duplicate_deletion_or_orphan_ready: bool,
    pub rollback_discoverability_after_real_handoff_ready: bool,
    pub artifact_class_cleanup_handoff_ready: bool,
    pub evidence_ref: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupHandoffCurrentSummaryStopLine {
    pub all_artifact_classes_cleanup_handoff_ready: bool,
    pub old_cleanup_path_disabled_ready: bool,
    pub rollback_discoverability_after_real_handoff_ready: bool,
    pub external_storage_signoff_verdict_ready: bool,
    pub route_owner_manifest_storage_flip_ready: bool,
    pub storage_migration_adr_approval_ready: bool,
    pub cleanup_handoff_evidence_ready: bool,
    pub live_cleanup_handoff_ready: bool,
    pub storage_artifact_handoff_ready: bool,
    pub broad_api_cutover_ready: bool,
    pub python_retirement_ready: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupHandoffCurrentSummary {
    pub artifact_class_evidence: BTreeMap<String, CleanupHandoffCurrentSummaryArtifactStatus>,
    pub old_cleanup_path_disabled_observations: Vec<CleanupOldCleanupDisablementObservation>,
    pub rollback_discoverability_after_real_handoff_ref: String,
    pub external_storage_signoff_verdict_ref: String,
    pub route_owner_manifest_storage_flip_ref: String,
    pub storage_migration_adr_approval_ref: String,
    pub non_claims: Vec<String>,
    pub stop_line: CleanupHandoffCurrentSummaryStopLine,
    pub owner_boundary: String,
    pub materializer_stop_line: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupRollbackDiscoverabilityObservation {
    pub python_rollback_list_evidence_ref: String,
    pub python_rollback_read_or_serve_evidence_ref: String,
    pub no_duplicate_deletion_or_orphan_evidence_ref: String,
    pub same_artifacts_checked: bool,
    #[serde(default)]
    pub artifact_class_observations: Vec<CleanupRollbackDiscoverabilityArtifactObservation>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupRollbackDiscoverabilityArtifactObservation {
    pub artifact_class: String,
    pub python_rollback_list_evidence_ref: String,
    pub python_rollback_read_or_serve_evidence_ref: String,
    pub no_duplicate_deletion_or_orphan_evidence_ref: String,
    pub same_artifacts_checked: bool,
    #[serde(default)]
    pub post_handoff_drill_evidence_ref: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupExternalStorageSignoffVerdict {
    pub approved: bool,
    pub approver_ref: String,
    pub evidence_ref: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupArtifactClassEvidenceStatus {
    pub artifact_class: String,
    pub rust_write_ready: bool,
    pub rust_discover_or_serve_ready: bool,
    pub old_owner_stop_writing_ready: bool,
    pub old_cleanup_path_disabled_ready: bool,
    pub no_duplicate_deletion_or_orphan_ready: bool,
    pub rollback_discoverability_after_real_handoff_ready: bool,
    pub artifact_class_cleanup_handoff_ready: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupHandoffEvidenceInput {
    pub domain: String,
    pub artifact_write_observations: Vec<CleanupArtifactWriteObservation>,
    #[serde(default)]
    pub old_cleanup_path_disabled_observations: Vec<CleanupOldCleanupDisablementObservation>,
    #[serde(default)]
    pub old_cleanup_path_disabled_evidence_ref: String,
    pub rollback_discoverability_after_real_handoff: CleanupRollbackDiscoverabilityObservation,
    pub external_storage_signoff_verdict: CleanupExternalStorageSignoffVerdict,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CleanupHandoffEvidenceDecision {
    pub domain: String,
    pub cleanup_handoff_evidence_ready: bool,
    pub missing_evidence: Vec<&'static str>,
    pub required_artifact_classes: Vec<&'static str>,
    pub artifact_class_evidence: Vec<CleanupArtifactClassEvidenceStatus>,
    pub current_owner: &'static str,
    pub required_rollback_policy: &'static str,
    pub old_cleanup_path_disabled_evidence_ref: String,
    pub stop_line: &'static str,
}

pub fn evaluate_cleanup_handoff_evidence(
    input: CleanupHandoffEvidenceInput,
) -> CleanupHandoffEvidenceDecision {
    let mut missing_evidence = Vec::new();
    if input.domain != "cleanup_authority" {
        missing_evidence.push("domain must be cleanup_authority");
    }
    if !artifact_write_observation_classes_required(&input.artifact_write_observations) {
        missing_evidence
            .push("artifact write evidence artifact classes must be required cleanup classes");
    }
    if !artifact_write_observation_classes_unique(&input.artifact_write_observations) {
        missing_evidence.push("artifact write evidence artifact classes must be unique");
    }
    if !artifact_write_observations_complete(&input.artifact_write_observations) {
        missing_evidence.push("Rust write/discover proof for every artifact class is missing");
    }
    if !artifact_stop_writing_observations_complete(&input.artifact_write_observations) {
        missing_evidence.push("old owner stop-writing proof for every artifact class is missing");
    }
    if !old_cleanup_disablement_observation_classes_required(
        &input.old_cleanup_path_disabled_observations,
    ) {
        missing_evidence
            .push("old cleanup disablement artifact classes must be required cleanup classes");
    }
    if !old_cleanup_disablement_observation_classes_unique(
        &input.old_cleanup_path_disabled_observations,
    ) {
        missing_evidence.push("old cleanup disablement artifact classes must be unique");
    }
    if !old_cleanup_disablement_observations_complete(&input.old_cleanup_path_disabled_observations)
    {
        missing_evidence.push("old cleanup path disablement proof is missing");
    }
    if !rollback_discoverability_observation_classes_required(
        &input
            .rollback_discoverability_after_real_handoff
            .artifact_class_observations,
    ) {
        missing_evidence
            .push("rollback discoverability artifact classes must be required cleanup classes");
    }
    if !rollback_discoverability_observation_classes_unique(
        &input
            .rollback_discoverability_after_real_handoff
            .artifact_class_observations,
    ) {
        missing_evidence.push("rollback discoverability artifact classes must be unique");
    }
    if !rollback_discoverability_observed(&input.rollback_discoverability_after_real_handoff) {
        missing_evidence.push("rollback discoverability after real handoff proof is missing");
    }
    if !external_storage_signoff_approved(&input.external_storage_signoff_verdict) {
        missing_evidence.push("external storage sign-off verdict is missing");
    }

    CleanupHandoffEvidenceDecision {
        domain: input.domain,
        cleanup_handoff_evidence_ready: missing_evidence.is_empty(),
        missing_evidence,
        required_artifact_classes: REQUIRED_ARTIFACT_CLASSES.to_vec(),
        artifact_class_evidence: artifact_class_evidence_status(
            &input.artifact_write_observations,
            &input.old_cleanup_path_disabled_observations,
            &input
                .rollback_discoverability_after_real_handoff
                .artifact_class_observations,
        ),
        current_owner: "Python storage/artifact cleanup authority",
        required_rollback_policy: "prove Python rollback can list/read/serve the same Rust-produced artifacts for every required artifact class without duplicate deletion or orphaned metadata before cleanup authority is transferred",
        old_cleanup_path_disabled_evidence_ref: input.old_cleanup_path_disabled_evidence_ref,
        stop_line: CLEANUP_HANDOFF_EVIDENCE_STOP_LINE,
    }
}

pub fn materialize_cleanup_partial_artifact_write_observation(
    request: CleanupPartialArtifactWriteObservationRequest,
) -> Result<CleanupPartialArtifactWriteObservationContract, &'static str> {
    if !is_required_artifact_class(&request.artifact_class) {
        return Err("artifact_class must be a required cleanup artifact class");
    }
    if !has_evidence(&request.rust_write_evidence_ref) {
        return Err("rust_write_evidence_ref is required");
    }
    if !has_evidence(&request.rust_discover_or_serve_evidence_ref) {
        return Err("rust_discover_or_serve_evidence_ref is required");
    }

    Ok(CleanupPartialArtifactWriteObservationContract {
        observation: CleanupArtifactWriteObservation {
            artifact_class: request.artifact_class,
            rust_write_evidence_ref: request.rust_write_evidence_ref,
            rust_discover_or_serve_evidence_ref: request.rust_discover_or_serve_evidence_ref,
            old_owner_stop_writing_evidence_ref: String::new(),
        },
        rust_write_ready: true,
        rust_discover_or_serve_ready: true,
        old_owner_stop_writing_ready: false,
        cleanup_handoff_ready: false,
        owner_boundary: CLEANUP_PARTIAL_ARTIFACT_WRITE_OBSERVATION_OWNER_BOUNDARY.to_string(),
        stop_line: CLEANUP_PARTIAL_ARTIFACT_WRITE_OBSERVATION_STOP_LINE.to_string(),
    })
}

pub fn materialize_cleanup_artifact_write_stop_writing_observation(
    request: CleanupArtifactWriteStopWritingObservationRequest,
) -> Result<CleanupArtifactWriteStopWritingObservationContract, &'static str> {
    if !is_required_artifact_class(&request.artifact_class) {
        return Err("artifact_class must be a required cleanup artifact class");
    }
    if !has_evidence(&request.rust_write_evidence_ref) {
        return Err("rust_write_evidence_ref is required");
    }
    if !has_evidence(&request.rust_discover_or_serve_evidence_ref) {
        return Err("rust_discover_or_serve_evidence_ref is required");
    }
    if !has_evidence(&request.old_owner_stop_writing_evidence_ref) {
        return Err("old_owner_stop_writing_evidence_ref is required");
    }

    Ok(CleanupArtifactWriteStopWritingObservationContract {
        observation: CleanupArtifactWriteObservation {
            artifact_class: request.artifact_class,
            rust_write_evidence_ref: request.rust_write_evidence_ref,
            rust_discover_or_serve_evidence_ref: request.rust_discover_or_serve_evidence_ref,
            old_owner_stop_writing_evidence_ref: request.old_owner_stop_writing_evidence_ref,
        },
        rust_write_ready: true,
        rust_discover_or_serve_ready: true,
        old_owner_stop_writing_ready: true,
        cleanup_handoff_ready: false,
        storage_artifact_handoff_ready: false,
        owner_boundary: CLEANUP_ARTIFACT_WRITE_STOP_WRITING_OBSERVATION_OWNER_BOUNDARY.to_string(),
        stop_line: CLEANUP_ARTIFACT_WRITE_STOP_WRITING_OBSERVATION_STOP_LINE.to_string(),
    })
}

pub fn materialize_cleanup_rollback_artifact_discoverability_observation(
    request: CleanupRollbackDiscoverabilityArtifactObservationRequest,
) -> Result<CleanupRollbackDiscoverabilityArtifactObservationContract, &'static str> {
    if !is_required_artifact_class(&request.artifact_class) {
        return Err("artifact_class must be a required cleanup artifact class");
    }
    if !has_evidence(&request.python_rollback_list_evidence_ref) {
        return Err("python_rollback_list_evidence_ref is required");
    }
    if !has_evidence(&request.python_rollback_read_or_serve_evidence_ref) {
        return Err("python_rollback_read_or_serve_evidence_ref is required");
    }
    if !has_evidence(&request.no_duplicate_deletion_or_orphan_evidence_ref) {
        return Err("no_duplicate_deletion_or_orphan_evidence_ref is required");
    }
    if !has_evidence(&request.post_handoff_drill_evidence_ref) {
        return Err("post_handoff_drill_evidence_ref is required");
    }

    Ok(CleanupRollbackDiscoverabilityArtifactObservationContract {
        observation: CleanupRollbackDiscoverabilityArtifactObservation {
            artifact_class: request.artifact_class,
            python_rollback_list_evidence_ref: request.python_rollback_list_evidence_ref,
            python_rollback_read_or_serve_evidence_ref: request
                .python_rollback_read_or_serve_evidence_ref,
            no_duplicate_deletion_or_orphan_evidence_ref: request
                .no_duplicate_deletion_or_orphan_evidence_ref,
            same_artifacts_checked: true,
            post_handoff_drill_evidence_ref: request.post_handoff_drill_evidence_ref,
        },
        rollback_discoverability_after_real_handoff_ready: true,
        cleanup_handoff_ready: false,
        storage_artifact_handoff_ready: false,
        owner_boundary: CLEANUP_ROLLBACK_ARTIFACT_DISCOVERABILITY_OBSERVATION_OWNER_BOUNDARY
            .to_string(),
        stop_line: CLEANUP_ROLLBACK_ARTIFACT_DISCOVERABILITY_OBSERVATION_STOP_LINE.to_string(),
    })
}

pub fn materialize_cleanup_old_cleanup_disablement_observation(
    request: CleanupOldCleanupDisablementObservationRequest,
) -> Result<CleanupOldCleanupDisablementObservationContract, &'static str> {
    if !is_required_artifact_class(&request.artifact_class) {
        return Err("artifact_class must be a required cleanup artifact class");
    }
    if !has_evidence(&request.old_cleanup_disabled_evidence_ref) {
        return Err("old_cleanup_disabled_evidence_ref is required");
    }
    if !has_evidence(&request.no_duplicate_deletion_or_orphan_evidence_ref) {
        return Err("no_duplicate_deletion_or_orphan_evidence_ref is required");
    }

    Ok(CleanupOldCleanupDisablementObservationContract {
        observation: CleanupOldCleanupDisablementObservation {
            artifact_class: request.artifact_class,
            old_cleanup_disabled_evidence_ref: request.old_cleanup_disabled_evidence_ref,
            no_duplicate_deletion_or_orphan_evidence_ref: request
                .no_duplicate_deletion_or_orphan_evidence_ref,
        },
        old_cleanup_path_disabled_ready: true,
        no_duplicate_deletion_or_orphan_ready: true,
        cleanup_handoff_ready: false,
        storage_artifact_handoff_ready: false,
        owner_boundary: CLEANUP_OLD_CLEANUP_DISABLEMENT_OBSERVATION_OWNER_BOUNDARY.to_string(),
        stop_line: CLEANUP_OLD_CLEANUP_DISABLEMENT_OBSERVATION_STOP_LINE.to_string(),
    })
}

pub fn materialize_cleanup_artifact_class_prerequisite_packet(
    request: CleanupArtifactClassPrerequisitePacketRequest,
) -> Result<CleanupArtifactClassPrerequisitePacket, &'static str> {
    validate_cleanup_artifact_write_stop_writing_contract(&request.artifact_write_stop_writing)?;
    validate_cleanup_old_cleanup_disablement_contract(&request.old_cleanup_disablement)?;
    validate_cleanup_rollback_discoverability_contract(&request.rollback_discoverability)?;

    let artifact_class = request
        .artifact_write_stop_writing
        .observation
        .artifact_class
        .clone();
    if request.old_cleanup_disablement.observation.artifact_class != artifact_class
        || request.rollback_discoverability.observation.artifact_class != artifact_class
    {
        return Err("cleanup prerequisite packet observations must use the same artifact_class");
    }

    Ok(CleanupArtifactClassPrerequisitePacket {
        artifact_class,
        artifact_write_observation: request.artifact_write_stop_writing.observation,
        old_cleanup_disablement_observation: request.old_cleanup_disablement.observation,
        rollback_discoverability_observation: request.rollback_discoverability.observation,
        rust_write_ready: true,
        rust_discover_or_serve_ready: true,
        old_owner_stop_writing_ready: true,
        old_cleanup_path_disabled_ready: true,
        no_duplicate_deletion_or_orphan_ready: true,
        rollback_discoverability_after_real_handoff_ready: true,
        artifact_class_cleanup_prerequisites_ready: true,
        cleanup_handoff_ready: false,
        storage_artifact_handoff_ready: false,
        owner_boundary: CLEANUP_ARTIFACT_CLASS_PREREQUISITE_PACKET_OWNER_BOUNDARY.to_string(),
        stop_line: CLEANUP_ARTIFACT_CLASS_PREREQUISITE_PACKET_STOP_LINE.to_string(),
    })
}

pub fn materialize_cleanup_artifact_class_prerequisite_packet_from_requests(
    request: CleanupArtifactClassPrerequisitePacketMaterializeRequest,
) -> Result<CleanupArtifactClassPrerequisitePacket, &'static str> {
    let artifact_write_stop_writing = materialize_cleanup_artifact_write_stop_writing_observation(
        request.artifact_write_stop_writing,
    )?;
    let old_cleanup_disablement =
        materialize_cleanup_old_cleanup_disablement_observation(request.old_cleanup_disablement)?;
    let rollback_discoverability =
        materialize_cleanup_rollback_artifact_discoverability_observation(
            request.rollback_discoverability,
        )?;

    materialize_cleanup_artifact_class_prerequisite_packet(
        CleanupArtifactClassPrerequisitePacketRequest {
            artifact_write_stop_writing,
            old_cleanup_disablement,
            rollback_discoverability,
        },
    )
}

pub fn materialize_cleanup_artifact_class_prerequisite_matrix(
    request: CleanupArtifactClassPrerequisiteMatrixRequest,
) -> Result<CleanupArtifactClassPrerequisiteMatrix, &'static str> {
    let mut seen_classes = BTreeSet::new();
    for packet in &request.prerequisite_packets {
        validate_cleanup_artifact_class_prerequisite_packet(packet)?;
        if !seen_classes.insert(packet.artifact_class.as_str()) {
            return Err("artifact_class must be unique in cleanup prerequisite matrix");
        }
    }

    let missing_artifact_classes: Vec<&'static str> = REQUIRED_ARTIFACT_CLASSES
        .iter()
        .copied()
        .filter(|artifact_class| !seen_classes.contains(artifact_class))
        .collect();
    if !missing_artifact_classes.is_empty() {
        return Err("cleanup prerequisite matrix must include every required artifact_class");
    }

    let artifact_write_observations: Vec<CleanupArtifactWriteObservation> = request
        .prerequisite_packets
        .iter()
        .map(|packet| packet.artifact_write_observation.clone())
        .collect();
    let old_cleanup_observations: Vec<CleanupOldCleanupDisablementObservation> = request
        .prerequisite_packets
        .iter()
        .map(|packet| packet.old_cleanup_disablement_observation.clone())
        .collect();
    let rollback_observations: Vec<CleanupRollbackDiscoverabilityArtifactObservation> = request
        .prerequisite_packets
        .iter()
        .map(|packet| packet.rollback_discoverability_observation.clone())
        .collect();

    Ok(CleanupArtifactClassPrerequisiteMatrix {
        prerequisite_packets: request.prerequisite_packets,
        required_artifact_classes: REQUIRED_ARTIFACT_CLASSES
            .iter()
            .map(|artifact_class| (*artifact_class).to_string())
            .collect(),
        artifact_class_evidence: artifact_class_evidence_status(
            &artifact_write_observations,
            &old_cleanup_observations,
            &rollback_observations,
        ),
        all_artifact_class_cleanup_prerequisites_ready: true,
        external_storage_signoff_ready: false,
        route_owner_manifest_storage_flip_ready: false,
        storage_migration_adr_approval_ready: false,
        cleanup_handoff_ready: false,
        storage_artifact_handoff_ready: false,
        missing_handoff_gates: [
            "external_storage_signoff_verdict",
            "route_owner_manifest_storage_flip",
            "storage_migration_adr_approval",
        ]
        .into_iter()
        .map(str::to_string)
        .collect(),
        owner_boundary: CLEANUP_ARTIFACT_CLASS_PREREQUISITE_MATRIX_OWNER_BOUNDARY.to_string(),
        stop_line: CLEANUP_ARTIFACT_CLASS_PREREQUISITE_MATRIX_STOP_LINE.to_string(),
    })
}

pub fn materialize_cleanup_artifact_class_prerequisite_matrix_from_requests(
    request: CleanupArtifactClassPrerequisiteMatrixMaterializeRequest,
) -> Result<CleanupArtifactClassPrerequisiteMatrix, &'static str> {
    let prerequisite_packets = request
        .prerequisite_packets
        .into_iter()
        .map(materialize_cleanup_artifact_class_prerequisite_packet_from_requests)
        .collect::<Result<Vec<_>, _>>()?;

    materialize_cleanup_artifact_class_prerequisite_matrix(
        CleanupArtifactClassPrerequisiteMatrixRequest {
            prerequisite_packets,
        },
    )
}

pub fn materialize_cleanup_handoff_current_summary(
    request: CleanupHandoffCurrentSummaryMaterializeRequest,
) -> Result<CleanupHandoffCurrentSummary, &'static str> {
    validate_cleanup_artifact_class_prerequisite_matrix(&request.prerequisite_matrix)?;

    let rollback_discoverability_after_real_handoff_ready =
        cleanup_summary_ref_ready(&request.rollback_discoverability_after_real_handoff_ref);
    let external_storage_signoff_verdict_ready =
        cleanup_summary_ref_ready(&request.external_storage_signoff_verdict_ref);
    let route_owner_manifest_storage_flip_ready =
        cleanup_summary_ref_ready(&request.route_owner_manifest_storage_flip_ref);
    let storage_migration_adr_approval_ready =
        cleanup_summary_ref_ready(&request.storage_migration_adr_approval_ref);
    let all_artifact_classes_cleanup_handoff_ready = request
        .prerequisite_matrix
        .artifact_class_evidence
        .iter()
        .all(|status| status.artifact_class_cleanup_handoff_ready);
    let old_cleanup_path_disabled_ready = request
        .prerequisite_matrix
        .artifact_class_evidence
        .iter()
        .all(|status| {
            status.old_cleanup_path_disabled_ready && status.no_duplicate_deletion_or_orphan_ready
        });
    let cleanup_handoff_evidence_ready = all_artifact_classes_cleanup_handoff_ready
        && old_cleanup_path_disabled_ready
        && rollback_discoverability_after_real_handoff_ready
        && external_storage_signoff_verdict_ready
        && route_owner_manifest_storage_flip_ready
        && storage_migration_adr_approval_ready;

    let artifact_class_evidence = request
        .prerequisite_matrix
        .prerequisite_packets
        .iter()
        .map(|packet| {
            (
                packet.artifact_class.clone(),
                CleanupHandoffCurrentSummaryArtifactStatus {
                    rust_write_ready: packet.rust_write_ready,
                    rust_discover_or_serve_ready: packet.rust_discover_or_serve_ready,
                    old_owner_stop_writing_ready: packet.old_owner_stop_writing_ready,
                    old_cleanup_path_disabled_ready: packet.old_cleanup_path_disabled_ready,
                    no_duplicate_deletion_or_orphan_ready: packet
                        .no_duplicate_deletion_or_orphan_ready,
                    rollback_discoverability_after_real_handoff_ready: packet
                        .rollback_discoverability_after_real_handoff_ready,
                    artifact_class_cleanup_handoff_ready: packet
                        .artifact_class_cleanup_prerequisites_ready,
                    evidence_ref: cleanup_handoff_current_summary_artifact_evidence_ref(packet),
                },
            )
        })
        .collect();

    Ok(CleanupHandoffCurrentSummary {
        artifact_class_evidence,
        old_cleanup_path_disabled_observations: request
            .prerequisite_matrix
            .prerequisite_packets
            .iter()
            .map(|packet| packet.old_cleanup_disablement_observation.clone())
            .collect(),
        rollback_discoverability_after_real_handoff_ref: request
            .rollback_discoverability_after_real_handoff_ref,
        external_storage_signoff_verdict_ref: request.external_storage_signoff_verdict_ref,
        route_owner_manifest_storage_flip_ref: request.route_owner_manifest_storage_flip_ref,
        storage_migration_adr_approval_ref: request.storage_migration_adr_approval_ref,
        non_claims: cleanup_handoff_current_summary_non_claims(),
        stop_line: CleanupHandoffCurrentSummaryStopLine {
            all_artifact_classes_cleanup_handoff_ready,
            old_cleanup_path_disabled_ready,
            rollback_discoverability_after_real_handoff_ready,
            external_storage_signoff_verdict_ready,
            route_owner_manifest_storage_flip_ready,
            storage_migration_adr_approval_ready,
            cleanup_handoff_evidence_ready,
            live_cleanup_handoff_ready: false,
            storage_artifact_handoff_ready: false,
            broad_api_cutover_ready: false,
            python_retirement_ready: false,
        },
        owner_boundary: CLEANUP_HANDOFF_CURRENT_SUMMARY_OWNER_BOUNDARY.to_string(),
        materializer_stop_line: CLEANUP_HANDOFF_CURRENT_SUMMARY_STOP_LINE.to_string(),
    })
}

fn cleanup_summary_ref_ready(reference: &str) -> bool {
    has_evidence(reference) && restore_artifact_summary_ref_shape_ready(reference)
}

pub fn materialize_cleanup_partial_artifact_write_matrix(
    request: CleanupPartialArtifactWriteMatrixRequest,
) -> Result<CleanupPartialArtifactWriteMatrixContract, &'static str> {
    let mut partial_observations = Vec::new();

    for observation_request in request.artifact_observations {
        partial_observations.push(materialize_cleanup_partial_artifact_write_observation(
            observation_request,
        )?);
    }

    materialize_cleanup_partial_artifact_write_matrix_from_observations(partial_observations)
}

pub fn materialize_cleanup_partial_artifact_write_matrix_from_observations(
    partial_observations: Vec<CleanupPartialArtifactWriteObservationContract>,
) -> Result<CleanupPartialArtifactWriteMatrixContract, &'static str> {
    let mut seen_artifact_classes = BTreeSet::new();
    for partial_observation in &partial_observations {
        validate_cleanup_partial_artifact_write_contract(partial_observation)?;
        if !seen_artifact_classes.insert(partial_observation.observation.artifact_class.clone()) {
            return Err("artifact_class must be unique in cleanup partial artifact write matrix");
        }
    }

    let missing_artifact_classes = REQUIRED_ARTIFACT_CLASSES
        .iter()
        .filter(|artifact_class| {
            !partial_observations
                .iter()
                .any(|observation| observation.observation.artifact_class == **artifact_class)
        })
        .map(|artifact_class| (*artifact_class).to_string())
        .collect::<Vec<_>>();
    let artifact_class_evidence = REQUIRED_ARTIFACT_CLASSES
        .iter()
        .map(|artifact_class| {
            let partial_observation = partial_observations
                .iter()
                .find(|observation| observation.observation.artifact_class == *artifact_class);
            let rust_write_ready =
                partial_observation.is_some_and(|observation| observation.rust_write_ready);
            let rust_discover_or_serve_ready = partial_observation
                .is_some_and(|observation| observation.rust_discover_or_serve_ready);

            CleanupPartialArtifactWriteMatrixArtifactStatus {
                artifact_class: (*artifact_class).to_string(),
                rust_write_ready,
                rust_discover_or_serve_ready,
                old_owner_stop_writing_ready: false,
                old_cleanup_path_disabled_ready: false,
                rollback_discoverability_after_real_handoff_ready: false,
                external_storage_signoff_ready: false,
                artifact_class_cleanup_handoff_ready: false,
            }
        })
        .collect::<Vec<_>>();
    let rust_write_matrix_ready = missing_artifact_classes.is_empty()
        && artifact_class_evidence.iter().all(|artifact_class| {
            artifact_class.rust_write_ready && artifact_class.rust_discover_or_serve_ready
        });

    Ok(CleanupPartialArtifactWriteMatrixContract {
        partial_observations,
        required_artifact_classes: REQUIRED_ARTIFACT_CLASSES
            .iter()
            .map(|artifact_class| (*artifact_class).to_string())
            .collect(),
        missing_artifact_classes,
        artifact_class_evidence,
        rust_write_matrix_ready,
        old_owner_stop_writing_ready: false,
        old_cleanup_path_disabled_ready: false,
        rollback_discoverability_after_real_handoff_ready: false,
        external_storage_signoff_ready: false,
        cleanup_handoff_ready: false,
        storage_artifact_handoff_ready: false,
        missing_cleanup_primitives: [
            "new_owner_writes_every_artifact_class",
            "old_owner_stops_creating_new_artifacts",
            "old_cleanup_path_disabled",
            "rollback_discoverability_after_real_handoff",
            "external_storage_signoff_verdict",
        ]
        .into_iter()
        .map(String::from)
        .collect(),
        owner_boundary:
            "Rust partial artifact write/discover matrix below Python cleanup authority".to_string(),
        stop_line: CLEANUP_PARTIAL_ARTIFACT_WRITE_MATRIX_STOP_LINE.to_string(),
    })
}

fn validate_cleanup_partial_artifact_write_contract(
    partial_observation: &CleanupPartialArtifactWriteObservationContract,
) -> Result<(), &'static str> {
    let observation = &partial_observation.observation;
    if !is_required_artifact_class(&observation.artifact_class) {
        return Err("artifact_class must be a required cleanup artifact class");
    }
    if !has_evidence(&observation.rust_write_evidence_ref) || !partial_observation.rust_write_ready
    {
        return Err("partial observation rust write evidence must be ready");
    }
    if !has_evidence(&observation.rust_discover_or_serve_evidence_ref)
        || !partial_observation.rust_discover_or_serve_ready
    {
        return Err("partial observation rust discover/serve evidence must be ready");
    }
    if has_evidence(&observation.old_owner_stop_writing_evidence_ref)
        || partial_observation.old_owner_stop_writing_ready
    {
        return Err("partial observation must not include old-owner stop-writing proof");
    }
    if partial_observation.cleanup_handoff_ready {
        return Err("partial observation must not claim cleanup handoff readiness");
    }
    if partial_observation.owner_boundary
        != CLEANUP_PARTIAL_ARTIFACT_WRITE_OBSERVATION_OWNER_BOUNDARY
    {
        return Err(
            "partial observation owner_boundary must match cleanup partial observation boundary",
        );
    }
    if partial_observation.stop_line != CLEANUP_PARTIAL_ARTIFACT_WRITE_OBSERVATION_STOP_LINE {
        return Err(
            "partial observation stop_line must match cleanup partial observation stop line",
        );
    }

    Ok(())
}

fn validate_cleanup_artifact_write_stop_writing_contract(
    contract: &CleanupArtifactWriteStopWritingObservationContract,
) -> Result<(), &'static str> {
    let observation = &contract.observation;
    if !is_required_artifact_class(&observation.artifact_class) {
        return Err("artifact_class must be a required cleanup artifact class");
    }
    if !has_evidence(&observation.rust_write_evidence_ref) || !contract.rust_write_ready {
        return Err("write-stop observation rust write evidence must be ready");
    }
    if !has_evidence(&observation.rust_discover_or_serve_evidence_ref)
        || !contract.rust_discover_or_serve_ready
    {
        return Err("write-stop observation rust discover/serve evidence must be ready");
    }
    if !has_evidence(&observation.old_owner_stop_writing_evidence_ref)
        || !contract.old_owner_stop_writing_ready
    {
        return Err("write-stop observation old-owner stop-writing evidence must be ready");
    }
    if contract.cleanup_handoff_ready || contract.storage_artifact_handoff_ready {
        return Err("write-stop observation must not claim cleanup or storage handoff readiness");
    }
    if contract.owner_boundary != CLEANUP_ARTIFACT_WRITE_STOP_WRITING_OBSERVATION_OWNER_BOUNDARY {
        return Err("write-stop observation owner_boundary must match cleanup write-stop boundary");
    }
    if contract.stop_line != CLEANUP_ARTIFACT_WRITE_STOP_WRITING_OBSERVATION_STOP_LINE {
        return Err("write-stop observation stop_line must match cleanup write-stop stop line");
    }

    Ok(())
}

fn validate_cleanup_old_cleanup_disablement_contract(
    contract: &CleanupOldCleanupDisablementObservationContract,
) -> Result<(), &'static str> {
    let observation = &contract.observation;
    if !is_required_artifact_class(&observation.artifact_class) {
        return Err("artifact_class must be a required cleanup artifact class");
    }
    if !has_evidence(&observation.old_cleanup_disabled_evidence_ref)
        || !contract.old_cleanup_path_disabled_ready
    {
        return Err("old-cleaner disablement evidence must be ready");
    }
    if !has_evidence(&observation.no_duplicate_deletion_or_orphan_evidence_ref)
        || !contract.no_duplicate_deletion_or_orphan_ready
    {
        return Err("old-cleaner duplicate/orphan safety evidence must be ready");
    }
    if contract.cleanup_handoff_ready || contract.storage_artifact_handoff_ready {
        return Err(
            "old-cleaner disablement observation must not claim cleanup or storage handoff readiness",
        );
    }
    if contract.owner_boundary != CLEANUP_OLD_CLEANUP_DISABLEMENT_OBSERVATION_OWNER_BOUNDARY {
        return Err(
            "old-cleaner disablement observation owner_boundary must match cleanup disablement boundary",
        );
    }
    if contract.stop_line != CLEANUP_OLD_CLEANUP_DISABLEMENT_OBSERVATION_STOP_LINE {
        return Err(
            "old-cleaner disablement observation stop_line must match cleanup disablement stop line",
        );
    }

    Ok(())
}

fn validate_cleanup_rollback_discoverability_contract(
    contract: &CleanupRollbackDiscoverabilityArtifactObservationContract,
) -> Result<(), &'static str> {
    let observation = &contract.observation;
    if !is_required_artifact_class(&observation.artifact_class) {
        return Err("artifact_class must be a required cleanup artifact class");
    }
    if !contract.rollback_discoverability_after_real_handoff_ready
        || !rollback_artifact_discoverability_observed(observation)
    {
        return Err("rollback discoverability observation evidence must be ready");
    }
    if contract.cleanup_handoff_ready || contract.storage_artifact_handoff_ready {
        return Err(
            "rollback discoverability observation must not claim cleanup or storage handoff readiness",
        );
    }
    if contract.owner_boundary
        != CLEANUP_ROLLBACK_ARTIFACT_DISCOVERABILITY_OBSERVATION_OWNER_BOUNDARY
    {
        return Err(
            "rollback discoverability observation owner_boundary must match cleanup rollback boundary",
        );
    }
    if contract.stop_line != CLEANUP_ROLLBACK_ARTIFACT_DISCOVERABILITY_OBSERVATION_STOP_LINE {
        return Err(
            "rollback discoverability observation stop_line must match cleanup rollback stop line",
        );
    }

    Ok(())
}

fn validate_cleanup_artifact_class_prerequisite_packet(
    packet: &CleanupArtifactClassPrerequisitePacket,
) -> Result<(), &'static str> {
    if !is_required_artifact_class(&packet.artifact_class) {
        return Err("artifact_class must be a required cleanup artifact class");
    }
    if packet.artifact_write_observation.artifact_class != packet.artifact_class
        || packet.old_cleanup_disablement_observation.artifact_class != packet.artifact_class
        || packet.rollback_discoverability_observation.artifact_class != packet.artifact_class
    {
        return Err("cleanup prerequisite packet observations must use the packet artifact_class");
    }
    if !has_evidence(&packet.artifact_write_observation.rust_write_evidence_ref)
        || !packet.rust_write_ready
    {
        return Err("cleanup prerequisite packet Rust write evidence must be ready");
    }
    if !has_evidence(
        &packet
            .artifact_write_observation
            .rust_discover_or_serve_evidence_ref,
    ) || !packet.rust_discover_or_serve_ready
    {
        return Err("cleanup prerequisite packet Rust discover/serve evidence must be ready");
    }
    if !has_evidence(
        &packet
            .artifact_write_observation
            .old_owner_stop_writing_evidence_ref,
    ) || !packet.old_owner_stop_writing_ready
    {
        return Err("cleanup prerequisite packet old-owner stop-writing evidence must be ready");
    }
    if !has_evidence(
        &packet
            .old_cleanup_disablement_observation
            .old_cleanup_disabled_evidence_ref,
    ) || !packet.old_cleanup_path_disabled_ready
    {
        return Err("cleanup prerequisite packet old-cleaner disablement evidence must be ready");
    }
    if !has_evidence(
        &packet
            .old_cleanup_disablement_observation
            .no_duplicate_deletion_or_orphan_evidence_ref,
    ) || !packet.no_duplicate_deletion_or_orphan_ready
    {
        return Err("cleanup prerequisite packet duplicate/orphan safety evidence must be ready");
    }
    if !packet.rollback_discoverability_after_real_handoff_ready
        || !rollback_artifact_discoverability_observed(&packet.rollback_discoverability_observation)
    {
        return Err("cleanup prerequisite packet rollback discoverability evidence must be ready");
    }
    if !packet.artifact_class_cleanup_prerequisites_ready {
        return Err("cleanup prerequisite packet class prerequisites must be ready");
    }
    if packet.cleanup_handoff_ready || packet.storage_artifact_handoff_ready {
        return Err(
            "cleanup prerequisite packet must not claim cleanup or storage handoff readiness",
        );
    }
    if packet.owner_boundary != CLEANUP_ARTIFACT_CLASS_PREREQUISITE_PACKET_OWNER_BOUNDARY {
        return Err(
            "cleanup prerequisite packet owner_boundary must match prerequisite packet boundary",
        );
    }
    if packet.stop_line != CLEANUP_ARTIFACT_CLASS_PREREQUISITE_PACKET_STOP_LINE {
        return Err(
            "cleanup prerequisite packet stop_line must match prerequisite packet stop line",
        );
    }

    Ok(())
}

fn validate_cleanup_artifact_class_prerequisite_matrix(
    matrix: &CleanupArtifactClassPrerequisiteMatrix,
) -> Result<(), &'static str> {
    let rematerialized = materialize_cleanup_artifact_class_prerequisite_matrix(
        CleanupArtifactClassPrerequisiteMatrixRequest {
            prerequisite_packets: matrix.prerequisite_packets.clone(),
        },
    )?;

    if *matrix != rematerialized {
        return Err(
            "cleanup prerequisite matrix must match materialized all-class prerequisite evidence",
        );
    }

    Ok(())
}

fn cleanup_handoff_current_summary_artifact_evidence_ref(
    packet: &CleanupArtifactClassPrerequisitePacket,
) -> String {
    format!(
        "{} | {} | {} | {}",
        packet
            .artifact_write_observation
            .rust_write_evidence_ref
            .trim(),
        packet
            .artifact_write_observation
            .old_owner_stop_writing_evidence_ref
            .trim(),
        packet
            .old_cleanup_disablement_observation
            .old_cleanup_disabled_evidence_ref
            .trim(),
        packet
            .rollback_discoverability_observation
            .post_handoff_drill_evidence_ref
            .trim()
    )
}

fn cleanup_handoff_current_summary_non_claims() -> Vec<String> {
    [
        "It does not prove live cleanup handoff.",
        "It does not prove storage/artifact ownership handoff.",
        "It does not prove route-owner transfer.",
        "It does not prove broad public /api cutover.",
        "It does not prove media/generated-image owner transfer.",
        "It does not prove restore/import execution ownership.",
        "It does not prove Python retirement.",
    ]
    .into_iter()
    .map(str::to_string)
    .collect()
}

fn artifact_class_evidence_status(
    artifact_write_observations: &[CleanupArtifactWriteObservation],
    old_cleanup_observations: &[CleanupOldCleanupDisablementObservation],
    rollback_observations: &[CleanupRollbackDiscoverabilityArtifactObservation],
) -> Vec<CleanupArtifactClassEvidenceStatus> {
    REQUIRED_ARTIFACT_CLASSES
        .iter()
        .map(|artifact_class| {
            let rust_write_ready = artifact_write_observations.iter().any(|observation| {
                observation.artifact_class == *artifact_class
                    && has_evidence(&observation.rust_write_evidence_ref)
            });
            let rust_discover_or_serve_ready =
                artifact_write_observations.iter().any(|observation| {
                    observation.artifact_class == *artifact_class
                        && has_evidence(&observation.rust_discover_or_serve_evidence_ref)
                });
            let old_owner_stop_writing_ready =
                artifact_write_observations.iter().any(|observation| {
                    observation.artifact_class == *artifact_class
                        && has_evidence(&observation.old_owner_stop_writing_evidence_ref)
                });
            let old_cleanup_path_disabled_ready =
                old_cleanup_observations.iter().any(|observation| {
                    observation.artifact_class == *artifact_class
                        && has_evidence(&observation.old_cleanup_disabled_evidence_ref)
                });
            let no_duplicate_deletion_or_orphan_ready =
                old_cleanup_observations.iter().any(|observation| {
                    observation.artifact_class == *artifact_class
                        && has_evidence(&observation.no_duplicate_deletion_or_orphan_evidence_ref)
                });
            let rollback_discoverability_after_real_handoff_ready =
                rollback_observations.iter().any(|observation| {
                    observation.artifact_class == *artifact_class
                        && rollback_artifact_discoverability_observed(observation)
                });
            CleanupArtifactClassEvidenceStatus {
                artifact_class: (*artifact_class).to_string(),
                rust_write_ready,
                rust_discover_or_serve_ready,
                old_owner_stop_writing_ready,
                old_cleanup_path_disabled_ready,
                no_duplicate_deletion_or_orphan_ready,
                rollback_discoverability_after_real_handoff_ready,
                artifact_class_cleanup_handoff_ready: rust_write_ready
                    && rust_discover_or_serve_ready
                    && old_owner_stop_writing_ready
                    && old_cleanup_path_disabled_ready
                    && no_duplicate_deletion_or_orphan_ready
                    && rollback_discoverability_after_real_handoff_ready,
            }
        })
        .collect()
}

fn artifact_write_observation_classes_required(
    observations: &[CleanupArtifactWriteObservation],
) -> bool {
    observations
        .iter()
        .all(|observation| is_required_artifact_class(&observation.artifact_class))
}

fn artifact_write_observation_classes_unique(
    observations: &[CleanupArtifactWriteObservation],
) -> bool {
    let mut seen_classes = BTreeSet::new();
    for observation in observations {
        if is_required_artifact_class(&observation.artifact_class)
            && !seen_classes.insert(observation.artifact_class.as_str())
        {
            return false;
        }
    }
    true
}

fn artifact_write_observations_complete(observations: &[CleanupArtifactWriteObservation]) -> bool {
    let mut complete_classes = BTreeSet::new();
    for observation in observations {
        if is_required_artifact_class(&observation.artifact_class)
            && has_evidence(&observation.rust_write_evidence_ref)
            && has_evidence(&observation.rust_discover_or_serve_evidence_ref)
        {
            complete_classes.insert(observation.artifact_class.as_str());
        }
    }
    REQUIRED_ARTIFACT_CLASSES
        .iter()
        .all(|artifact_class| complete_classes.contains(artifact_class))
}

fn artifact_stop_writing_observations_complete(
    observations: &[CleanupArtifactWriteObservation],
) -> bool {
    let mut complete_classes = BTreeSet::new();
    for observation in observations {
        if is_required_artifact_class(&observation.artifact_class)
            && has_evidence(&observation.old_owner_stop_writing_evidence_ref)
        {
            complete_classes.insert(observation.artifact_class.as_str());
        }
    }
    REQUIRED_ARTIFACT_CLASSES
        .iter()
        .all(|artifact_class| complete_classes.contains(artifact_class))
}

fn old_cleanup_disablement_observation_classes_required(
    observations: &[CleanupOldCleanupDisablementObservation],
) -> bool {
    observations
        .iter()
        .all(|observation| is_required_artifact_class(&observation.artifact_class))
}

fn old_cleanup_disablement_observation_classes_unique(
    observations: &[CleanupOldCleanupDisablementObservation],
) -> bool {
    let mut seen_classes = BTreeSet::new();
    for observation in observations {
        if is_required_artifact_class(&observation.artifact_class)
            && !seen_classes.insert(observation.artifact_class.as_str())
        {
            return false;
        }
    }
    true
}

fn old_cleanup_disablement_observations_complete(
    observations: &[CleanupOldCleanupDisablementObservation],
) -> bool {
    let mut complete_classes = BTreeSet::new();
    for observation in observations {
        if is_required_artifact_class(&observation.artifact_class)
            && has_evidence(&observation.old_cleanup_disabled_evidence_ref)
            && has_evidence(&observation.no_duplicate_deletion_or_orphan_evidence_ref)
        {
            complete_classes.insert(observation.artifact_class.as_str());
        }
    }
    REQUIRED_ARTIFACT_CLASSES
        .iter()
        .all(|artifact_class| complete_classes.contains(artifact_class))
}

fn rollback_discoverability_observed(
    observation: &CleanupRollbackDiscoverabilityObservation,
) -> bool {
    has_evidence(&observation.python_rollback_list_evidence_ref)
        && has_evidence(&observation.python_rollback_read_or_serve_evidence_ref)
        && has_evidence(&observation.no_duplicate_deletion_or_orphan_evidence_ref)
        && observation.same_artifacts_checked
        && rollback_discoverability_observation_classes_required(
            &observation.artifact_class_observations,
        )
        && rollback_discoverability_observation_classes_unique(
            &observation.artifact_class_observations,
        )
        && rollback_discoverability_artifact_observations_complete(
            &observation.artifact_class_observations,
        )
}

fn rollback_discoverability_observation_classes_required(
    observations: &[CleanupRollbackDiscoverabilityArtifactObservation],
) -> bool {
    observations
        .iter()
        .all(|observation| is_required_artifact_class(&observation.artifact_class))
}

fn rollback_discoverability_observation_classes_unique(
    observations: &[CleanupRollbackDiscoverabilityArtifactObservation],
) -> bool {
    let mut seen_classes = BTreeSet::new();
    for observation in observations {
        if is_required_artifact_class(&observation.artifact_class)
            && !seen_classes.insert(observation.artifact_class.as_str())
        {
            return false;
        }
    }
    true
}

fn rollback_discoverability_artifact_observations_complete(
    observations: &[CleanupRollbackDiscoverabilityArtifactObservation],
) -> bool {
    let mut complete_classes = BTreeSet::new();
    for observation in observations {
        if is_required_artifact_class(&observation.artifact_class)
            && rollback_artifact_discoverability_observed(observation)
        {
            complete_classes.insert(observation.artifact_class.as_str());
        }
    }
    REQUIRED_ARTIFACT_CLASSES
        .iter()
        .all(|artifact_class| complete_classes.contains(artifact_class))
}

fn rollback_artifact_discoverability_observed(
    observation: &CleanupRollbackDiscoverabilityArtifactObservation,
) -> bool {
    has_evidence(&observation.python_rollback_list_evidence_ref)
        && has_evidence(&observation.python_rollback_read_or_serve_evidence_ref)
        && has_evidence(&observation.no_duplicate_deletion_or_orphan_evidence_ref)
        && observation.same_artifacts_checked
        && has_evidence(&observation.post_handoff_drill_evidence_ref)
}

fn external_storage_signoff_approved(verdict: &CleanupExternalStorageSignoffVerdict) -> bool {
    verdict.approved && has_evidence(&verdict.approver_ref) && has_evidence(&verdict.evidence_ref)
}

fn is_required_artifact_class(artifact_class: &str) -> bool {
    REQUIRED_ARTIFACT_CLASSES.contains(&artifact_class)
}

fn has_evidence(value: &str) -> bool {
    !value.trim().is_empty() && has_identity_material(value)
}

fn has_identity_material(value: &str) -> bool {
    value
        .chars()
        .any(|character| character.is_ascii_alphanumeric())
}

#[cfg(test)]
mod tests {
    use super::{
        CLEANUP_ARTIFACT_CLASS_PREREQUISITE_MATRIX_STOP_LINE,
        CLEANUP_ARTIFACT_CLASS_PREREQUISITE_PACKET_STOP_LINE,
        CLEANUP_ARTIFACT_WRITE_STOP_WRITING_OBSERVATION_STOP_LINE,
        CLEANUP_HANDOFF_CURRENT_SUMMARY_STOP_LINE, CLEANUP_HANDOFF_EVIDENCE_STOP_LINE,
        CLEANUP_OLD_CLEANUP_DISABLEMENT_OBSERVATION_STOP_LINE,
        CLEANUP_PARTIAL_ARTIFACT_WRITE_MATRIX_STOP_LINE,
        CLEANUP_PARTIAL_ARTIFACT_WRITE_OBSERVATION_STOP_LINE,
        CLEANUP_ROLLBACK_ARTIFACT_DISCOVERABILITY_OBSERVATION_STOP_LINE,
        CleanupArtifactClassPrerequisiteMatrixMaterializeRequest,
        CleanupArtifactClassPrerequisiteMatrixRequest,
        CleanupArtifactClassPrerequisitePacketMaterializeRequest,
        CleanupArtifactClassPrerequisitePacketRequest, CleanupArtifactWriteObservation,
        CleanupArtifactWriteStopWritingObservationContract,
        CleanupArtifactWriteStopWritingObservationRequest, CleanupExternalStorageSignoffVerdict,
        CleanupHandoffCurrentSummaryMaterializeRequest, CleanupHandoffEvidenceInput,
        CleanupOldCleanupDisablementObservation, CleanupOldCleanupDisablementObservationContract,
        CleanupOldCleanupDisablementObservationRequest, CleanupPartialArtifactWriteMatrixRequest,
        CleanupPartialArtifactWriteObservationRequest,
        CleanupRollbackDiscoverabilityArtifactObservation,
        CleanupRollbackDiscoverabilityArtifactObservationContract,
        CleanupRollbackDiscoverabilityArtifactObservationRequest,
        CleanupRollbackDiscoverabilityObservation, evaluate_cleanup_handoff_evidence,
        materialize_cleanup_artifact_class_prerequisite_matrix,
        materialize_cleanup_artifact_class_prerequisite_matrix_from_requests,
        materialize_cleanup_artifact_class_prerequisite_packet,
        materialize_cleanup_artifact_class_prerequisite_packet_from_requests,
        materialize_cleanup_artifact_write_stop_writing_observation,
        materialize_cleanup_handoff_current_summary,
        materialize_cleanup_old_cleanup_disablement_observation,
        materialize_cleanup_partial_artifact_write_matrix,
        materialize_cleanup_partial_artifact_write_matrix_from_observations,
        materialize_cleanup_partial_artifact_write_observation,
        materialize_cleanup_rollback_artifact_discoverability_observation,
    };

    fn artifact_observation(artifact_class: &str) -> CleanupArtifactWriteObservation {
        CleanupArtifactWriteObservation {
            artifact_class: artifact_class.to_string(),
            rust_write_evidence_ref: format!("{artifact_class} Rust write drill artifact"),
            rust_discover_or_serve_evidence_ref: format!(
                "{artifact_class} Rust discover/serve drill artifact"
            ),
            old_owner_stop_writing_evidence_ref: format!(
                "{artifact_class} Python stop-writing artifact"
            ),
        }
    }

    fn old_cleanup_disablement_observation(
        artifact_class: &str,
    ) -> CleanupOldCleanupDisablementObservation {
        CleanupOldCleanupDisablementObservation {
            artifact_class: artifact_class.to_string(),
            old_cleanup_disabled_evidence_ref: format!(
                "{artifact_class} old Python cleanup path disabled"
            ),
            no_duplicate_deletion_or_orphan_evidence_ref: format!(
                "{artifact_class} no duplicate deletion or orphaned metadata"
            ),
        }
    }

    fn required_artifact_classes() -> [&'static str; 4] {
        [
            "backup_artifact",
            "export_artifact",
            "restore_artifact",
            "upload_media_generated_image",
        ]
    }

    fn rollback_artifact_observation(
        artifact_class: &str,
    ) -> CleanupRollbackDiscoverabilityArtifactObservation {
        CleanupRollbackDiscoverabilityArtifactObservation {
            artifact_class: artifact_class.to_string(),
            python_rollback_list_evidence_ref: format!(
                "{artifact_class} Python rollback listed same Rust artifact"
            ),
            python_rollback_read_or_serve_evidence_ref: format!(
                "{artifact_class} Python rollback read/served same Rust artifact"
            ),
            no_duplicate_deletion_or_orphan_evidence_ref: format!(
                "{artifact_class} no duplicate deletion or orphaned metadata"
            ),
            same_artifacts_checked: true,
            post_handoff_drill_evidence_ref: format!(
                "{artifact_class} post-handoff cleanup rollback drill"
            ),
        }
    }

    fn rollback_observation() -> CleanupRollbackDiscoverabilityObservation {
        CleanupRollbackDiscoverabilityObservation {
            python_rollback_list_evidence_ref: "Python rollback listed same Rust artifacts"
                .to_string(),
            python_rollback_read_or_serve_evidence_ref:
                "Python rollback read and served same Rust artifacts".to_string(),
            no_duplicate_deletion_or_orphan_evidence_ref:
                "no duplicate deletion or orphaned metadata".to_string(),
            same_artifacts_checked: true,
            artifact_class_observations: required_artifact_classes()
                .into_iter()
                .map(rollback_artifact_observation)
                .collect(),
        }
    }

    fn partial_observation_request(
        artifact_class: &str,
    ) -> CleanupPartialArtifactWriteObservationRequest {
        CleanupPartialArtifactWriteObservationRequest {
            artifact_class: artifact_class.to_string(),
            rust_write_evidence_ref: format!("{artifact_class} Rust write evidence"),
            rust_discover_or_serve_evidence_ref: format!("{artifact_class} Rust discover evidence"),
        }
    }

    fn write_stop_contract(
        artifact_class: &str,
    ) -> CleanupArtifactWriteStopWritingObservationContract {
        materialize_cleanup_artifact_write_stop_writing_observation(
            CleanupArtifactWriteStopWritingObservationRequest {
                artifact_class: artifact_class.to_string(),
                rust_write_evidence_ref: format!("{artifact_class} Rust write evidence"),
                rust_discover_or_serve_evidence_ref: format!(
                    "{artifact_class} Rust discover/serve evidence"
                ),
                old_owner_stop_writing_evidence_ref: format!(
                    "{artifact_class} old owner stop-writing evidence"
                ),
            },
        )
        .expect("write plus stop-writing contract should materialize")
    }

    fn old_cleanup_disablement_contract(
        artifact_class: &str,
    ) -> CleanupOldCleanupDisablementObservationContract {
        materialize_cleanup_old_cleanup_disablement_observation(
            CleanupOldCleanupDisablementObservationRequest {
                artifact_class: artifact_class.to_string(),
                old_cleanup_disabled_evidence_ref: format!(
                    "{artifact_class} old-cleaner disablement evidence"
                ),
                no_duplicate_deletion_or_orphan_evidence_ref: format!(
                    "{artifact_class} duplicate/orphan safety evidence"
                ),
            },
        )
        .expect("old-cleaner disablement contract should materialize")
    }

    fn rollback_discoverability_contract(
        artifact_class: &str,
    ) -> CleanupRollbackDiscoverabilityArtifactObservationContract {
        materialize_cleanup_rollback_artifact_discoverability_observation(
            CleanupRollbackDiscoverabilityArtifactObservationRequest {
                artifact_class: artifact_class.to_string(),
                python_rollback_list_evidence_ref: format!(
                    "{artifact_class} Python rollback list evidence"
                ),
                python_rollback_read_or_serve_evidence_ref: format!(
                    "{artifact_class} Python rollback read/serve evidence"
                ),
                no_duplicate_deletion_or_orphan_evidence_ref: format!(
                    "{artifact_class} rollback duplicate/orphan safety evidence"
                ),
                post_handoff_drill_evidence_ref: format!(
                    "{artifact_class} post-handoff rollback drill evidence"
                ),
            },
        )
        .expect("rollback discoverability contract should materialize")
    }

    fn prerequisite_packet_materialize_request(
        artifact_class: &str,
    ) -> CleanupArtifactClassPrerequisitePacketMaterializeRequest {
        CleanupArtifactClassPrerequisitePacketMaterializeRequest {
            artifact_write_stop_writing: CleanupArtifactWriteStopWritingObservationRequest {
                artifact_class: artifact_class.to_string(),
                rust_write_evidence_ref: format!("{artifact_class} Rust write evidence"),
                rust_discover_or_serve_evidence_ref: format!(
                    "{artifact_class} Rust discover/serve evidence"
                ),
                old_owner_stop_writing_evidence_ref: format!(
                    "{artifact_class} old owner stop-writing evidence"
                ),
            },
            old_cleanup_disablement: CleanupOldCleanupDisablementObservationRequest {
                artifact_class: artifact_class.to_string(),
                old_cleanup_disabled_evidence_ref: format!(
                    "{artifact_class} old-cleaner disablement evidence"
                ),
                no_duplicate_deletion_or_orphan_evidence_ref: format!(
                    "{artifact_class} duplicate/orphan safety evidence"
                ),
            },
            rollback_discoverability: CleanupRollbackDiscoverabilityArtifactObservationRequest {
                artifact_class: artifact_class.to_string(),
                python_rollback_list_evidence_ref: format!(
                    "{artifact_class} Python rollback list evidence"
                ),
                python_rollback_read_or_serve_evidence_ref: format!(
                    "{artifact_class} Python rollback read/serve evidence"
                ),
                no_duplicate_deletion_or_orphan_evidence_ref: format!(
                    "{artifact_class} rollback duplicate/orphan safety evidence"
                ),
                post_handoff_drill_evidence_ref: format!(
                    "{artifact_class} post-handoff rollback drill evidence"
                ),
            },
        }
    }

    fn prerequisite_packet(artifact_class: &str) -> super::CleanupArtifactClassPrerequisitePacket {
        materialize_cleanup_artifact_class_prerequisite_packet(
            CleanupArtifactClassPrerequisitePacketRequest {
                artifact_write_stop_writing: write_stop_contract(artifact_class),
                old_cleanup_disablement: old_cleanup_disablement_contract(artifact_class),
                rollback_discoverability: rollback_discoverability_contract(artifact_class),
            },
        )
        .expect("same-class prerequisite packet should materialize")
    }

    fn prerequisite_matrix() -> super::CleanupArtifactClassPrerequisiteMatrix {
        materialize_cleanup_artifact_class_prerequisite_matrix(
            CleanupArtifactClassPrerequisiteMatrixRequest {
                prerequisite_packets: required_artifact_classes()
                    .into_iter()
                    .map(prerequisite_packet)
                    .collect(),
            },
        )
        .expect("all-class prerequisite matrix should materialize")
    }

    fn ready_input() -> CleanupHandoffEvidenceInput {
        CleanupHandoffEvidenceInput {
            domain: "cleanup_authority".to_string(),
            artifact_write_observations: required_artifact_classes()
                .into_iter()
                .map(artifact_observation)
                .collect(),
            old_cleanup_path_disabled_observations: required_artifact_classes()
                .into_iter()
                .map(old_cleanup_disablement_observation)
                .collect(),
            old_cleanup_path_disabled_evidence_ref: String::new(),
            rollback_discoverability_after_real_handoff: rollback_observation(),
            external_storage_signoff_verdict: CleanupExternalStorageSignoffVerdict {
                approved: true,
                approver_ref: "storage approver".to_string(),
                evidence_ref: "external storage sign-off packet".to_string(),
            },
        }
    }

    #[test]
    fn cleanup_handoff_evidence_blocks_missing_artifact_write_and_stop_writing() {
        let mut input = ready_input();
        input
            .artifact_write_observations
            .retain(|observation| observation.artifact_class != "upload_media_generated_image");
        input.artifact_write_observations[0]
            .old_owner_stop_writing_evidence_ref
            .clear();

        let decision = evaluate_cleanup_handoff_evidence(input);

        assert!(!decision.cleanup_handoff_evidence_ready);
        assert!(
            decision
                .missing_evidence
                .contains(&"Rust write/discover proof for every artifact class is missing")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"old owner stop-writing proof for every artifact class is missing")
        );
        assert!(decision.current_owner.contains("Python"));
        let upload_status = decision
            .artifact_class_evidence
            .iter()
            .find(|status| status.artifact_class == "upload_media_generated_image")
            .expect("upload/generated-image status should be present");
        assert!(!upload_status.rust_write_ready);
        assert!(!upload_status.rust_discover_or_serve_ready);
        assert!(!upload_status.old_owner_stop_writing_ready);
    }

    #[test]
    fn cleanup_handoff_evidence_blocks_missing_cleanup_rollback_and_signoff() {
        let mut input = ready_input();
        input.old_cleanup_path_disabled_observations[0]
            .old_cleanup_disabled_evidence_ref
            .clear();
        input
            .rollback_discoverability_after_real_handoff
            .same_artifacts_checked = false;
        input.external_storage_signoff_verdict.approved = false;

        let decision = evaluate_cleanup_handoff_evidence(input);

        assert!(!decision.cleanup_handoff_evidence_ready);
        assert!(
            decision
                .missing_evidence
                .contains(&"old cleanup path disablement proof is missing")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"rollback discoverability after real handoff proof is missing")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"external storage sign-off verdict is missing")
        );
        let backup_status = decision
            .artifact_class_evidence
            .iter()
            .find(|status| status.artifact_class == "backup_artifact")
            .expect("backup status should be present");
        assert!(!backup_status.old_cleanup_path_disabled_ready);
        assert!(backup_status.no_duplicate_deletion_or_orphan_ready);
        assert!(!backup_status.artifact_class_cleanup_handoff_ready);
    }

    #[test]
    fn cleanup_handoff_evidence_rejects_separator_only_refs_as_hollow_evidence() {
        let mut input = ready_input();
        input.artifact_write_observations[0].rust_write_evidence_ref = "///---".to_string();
        input.artifact_write_observations[1].old_owner_stop_writing_evidence_ref =
            ":::/---".to_string();
        input.old_cleanup_path_disabled_observations[0].old_cleanup_disabled_evidence_ref =
            "///".to_string();
        input
            .rollback_discoverability_after_real_handoff
            .artifact_class_observations[0]
            .post_handoff_drill_evidence_ref = "---".to_string();
        input.external_storage_signoff_verdict.approver_ref = "///".to_string();

        let decision = evaluate_cleanup_handoff_evidence(input);

        assert!(!decision.cleanup_handoff_evidence_ready);
        assert!(
            decision
                .missing_evidence
                .contains(&"Rust write/discover proof for every artifact class is missing")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"old owner stop-writing proof for every artifact class is missing")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"old cleanup path disablement proof is missing")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"rollback discoverability after real handoff proof is missing")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"external storage sign-off verdict is missing")
        );
    }

    #[test]
    fn class_scoped_cleanup_materializers_reject_separator_only_refs() {
        let partial = materialize_cleanup_partial_artifact_write_observation(
            CleanupPartialArtifactWriteObservationRequest {
                artifact_class: "backup_artifact".to_string(),
                rust_write_evidence_ref: "///---".to_string(),
                rust_discover_or_serve_evidence_ref: "discover".to_string(),
            },
        )
        .expect_err("separator-only partial write evidence should fail");
        assert_eq!(partial, "rust_write_evidence_ref is required");

        let write_stop = materialize_cleanup_artifact_write_stop_writing_observation(
            CleanupArtifactWriteStopWritingObservationRequest {
                artifact_class: "backup_artifact".to_string(),
                rust_write_evidence_ref: "write".to_string(),
                rust_discover_or_serve_evidence_ref: "///---".to_string(),
                old_owner_stop_writing_evidence_ref: "stop-writing".to_string(),
            },
        )
        .expect_err("separator-only discover evidence should fail");
        assert_eq!(
            write_stop,
            "rust_discover_or_serve_evidence_ref is required"
        );

        let old_cleanup = materialize_cleanup_old_cleanup_disablement_observation(
            CleanupOldCleanupDisablementObservationRequest {
                artifact_class: "export_artifact".to_string(),
                old_cleanup_disabled_evidence_ref: "---".to_string(),
                no_duplicate_deletion_or_orphan_evidence_ref: "duplicate/orphan evidence"
                    .to_string(),
            },
        )
        .expect_err("separator-only old cleanup evidence should fail");
        assert_eq!(old_cleanup, "old_cleanup_disabled_evidence_ref is required");

        let rollback = materialize_cleanup_rollback_artifact_discoverability_observation(
            CleanupRollbackDiscoverabilityArtifactObservationRequest {
                artifact_class: "restore_artifact".to_string(),
                python_rollback_list_evidence_ref: "list evidence".to_string(),
                python_rollback_read_or_serve_evidence_ref: "read evidence".to_string(),
                no_duplicate_deletion_or_orphan_evidence_ref: "///".to_string(),
                post_handoff_drill_evidence_ref: "post-handoff drill".to_string(),
            },
        )
        .expect_err("separator-only rollback safety evidence should fail");
        assert_eq!(
            rollback,
            "no_duplicate_deletion_or_orphan_evidence_ref is required"
        );
    }

    #[test]
    fn cleanup_handoff_evidence_rejects_blank_external_signoff_refs() {
        let mut input = ready_input();
        input.external_storage_signoff_verdict.approved = true;
        input.external_storage_signoff_verdict.approver_ref.clear();
        input.external_storage_signoff_verdict.evidence_ref.clear();

        let decision = evaluate_cleanup_handoff_evidence(input);

        assert!(!decision.cleanup_handoff_evidence_ready);
        assert!(
            decision
                .missing_evidence
                .contains(&"external storage sign-off verdict is missing")
        );
    }

    #[test]
    fn cleanup_handoff_evidence_tracks_partial_backup_class_readiness_without_global_claim() {
        let input = CleanupHandoffEvidenceInput {
            domain: "cleanup_authority".to_string(),
            artifact_write_observations: vec![artifact_observation("backup_artifact")],
            old_cleanup_path_disabled_observations: vec![old_cleanup_disablement_observation(
                "backup_artifact",
            )],
            old_cleanup_path_disabled_evidence_ref: String::new(),
            rollback_discoverability_after_real_handoff:
                CleanupRollbackDiscoverabilityObservation {
                    python_rollback_list_evidence_ref: String::new(),
                    python_rollback_read_or_serve_evidence_ref: String::new(),
                    no_duplicate_deletion_or_orphan_evidence_ref: String::new(),
                    same_artifacts_checked: false,
                    artifact_class_observations: vec![rollback_artifact_observation(
                        "backup_artifact",
                    )],
                },
            external_storage_signoff_verdict: CleanupExternalStorageSignoffVerdict {
                approved: false,
                approver_ref: String::new(),
                evidence_ref: String::new(),
            },
        };

        let decision = evaluate_cleanup_handoff_evidence(input);

        assert!(!decision.cleanup_handoff_evidence_ready);
        let backup_status = decision
            .artifact_class_evidence
            .iter()
            .find(|status| status.artifact_class == "backup_artifact")
            .expect("backup status should be present");
        assert!(backup_status.rust_write_ready);
        assert!(backup_status.rust_discover_or_serve_ready);
        assert!(backup_status.old_owner_stop_writing_ready);
        assert!(backup_status.old_cleanup_path_disabled_ready);
        assert!(backup_status.no_duplicate_deletion_or_orphan_ready);
        assert!(backup_status.rollback_discoverability_after_real_handoff_ready);
        assert!(backup_status.artifact_class_cleanup_handoff_ready);
        let upload_status = decision
            .artifact_class_evidence
            .iter()
            .find(|status| status.artifact_class == "upload_media_generated_image")
            .expect("upload/generated-image status should be present");
        assert!(!upload_status.artifact_class_cleanup_handoff_ready);
        assert!(
            decision
                .missing_evidence
                .contains(&"Rust write/discover proof for every artifact class is missing")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"rollback discoverability after real handoff proof is missing")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"external storage sign-off verdict is missing")
        );
    }

    #[test]
    fn materializes_partial_artifact_write_observation_without_stop_writing_claim() {
        let partial = materialize_cleanup_partial_artifact_write_observation(
            CleanupPartialArtifactWriteObservationRequest {
                artifact_class: "upload_media_generated_image".to_string(),
                rust_write_evidence_ref:
                    "generated-image Rust upload/link visibility evidence packet".to_string(),
                rust_discover_or_serve_evidence_ref:
                    "generated-image Rust same-file visibility probe".to_string(),
            },
        )
        .expect("partial generated-image evidence should materialize");

        assert_eq!(
            partial.observation.artifact_class,
            "upload_media_generated_image"
        );
        assert!(partial.rust_write_ready);
        assert!(partial.rust_discover_or_serve_ready);
        assert!(!partial.old_owner_stop_writing_ready);
        assert!(!partial.cleanup_handoff_ready);
        assert!(
            partial
                .observation
                .old_owner_stop_writing_evidence_ref
                .is_empty()
        );
        assert!(partial.owner_boundary.contains("Python cleanup authority"));
        assert_eq!(
            partial.stop_line,
            CLEANUP_PARTIAL_ARTIFACT_WRITE_OBSERVATION_STOP_LINE
        );
        assert!(partial.stop_line.contains("old-owner stop-writing"));
        assert!(partial.stop_line.contains("storage/artifact handoff"));
        assert!(partial.stop_line.contains("Python retirement"));

        let decision = evaluate_cleanup_handoff_evidence(CleanupHandoffEvidenceInput {
            domain: "cleanup_authority".to_string(),
            artifact_write_observations: vec![partial.observation],
            old_cleanup_path_disabled_observations: Vec::new(),
            old_cleanup_path_disabled_evidence_ref: String::new(),
            rollback_discoverability_after_real_handoff:
                CleanupRollbackDiscoverabilityObservation {
                    python_rollback_list_evidence_ref: String::new(),
                    python_rollback_read_or_serve_evidence_ref: String::new(),
                    no_duplicate_deletion_or_orphan_evidence_ref: String::new(),
                    same_artifacts_checked: false,
                    artifact_class_observations: Vec::new(),
                },
            external_storage_signoff_verdict: CleanupExternalStorageSignoffVerdict {
                approved: false,
                approver_ref: String::new(),
                evidence_ref: String::new(),
            },
        });

        assert!(!decision.cleanup_handoff_evidence_ready);
        assert!(
            decision
                .missing_evidence
                .contains(&"Rust write/discover proof for every artifact class is missing")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"old owner stop-writing proof for every artifact class is missing")
        );
        let upload_status = decision
            .artifact_class_evidence
            .iter()
            .find(|status| status.artifact_class == "upload_media_generated_image")
            .expect("upload/generated-image status should be present");
        assert!(upload_status.rust_write_ready);
        assert!(upload_status.rust_discover_or_serve_ready);
        assert!(!upload_status.old_owner_stop_writing_ready);
        assert!(!upload_status.artifact_class_cleanup_handoff_ready);
    }

    #[test]
    fn materializes_class_scoped_artifact_write_stop_writing_without_handoff_claims() {
        let write_stop_writing = materialize_cleanup_artifact_write_stop_writing_observation(
            CleanupArtifactWriteStopWritingObservationRequest {
                artifact_class: "restore_artifact".to_string(),
                rust_write_evidence_ref: "restore Rust archive execution artifact write"
                    .to_string(),
                rust_discover_or_serve_evidence_ref:
                    "restore Rust archive discoverability evidence".to_string(),
                old_owner_stop_writing_evidence_ref:
                    "restore Python owner stopped writing the target artifact class".to_string(),
            },
        )
        .expect("class-scoped write plus stop-writing evidence should materialize");

        assert_eq!(
            write_stop_writing.observation.artifact_class,
            "restore_artifact"
        );
        assert!(write_stop_writing.rust_write_ready);
        assert!(write_stop_writing.rust_discover_or_serve_ready);
        assert!(write_stop_writing.old_owner_stop_writing_ready);
        assert!(!write_stop_writing.cleanup_handoff_ready);
        assert!(!write_stop_writing.storage_artifact_handoff_ready);
        assert!(
            write_stop_writing
                .owner_boundary
                .contains("below cleanup handoff authority")
        );
        assert_eq!(
            write_stop_writing.stop_line,
            CLEANUP_ARTIFACT_WRITE_STOP_WRITING_OBSERVATION_STOP_LINE
        );
        assert!(
            write_stop_writing
                .stop_line
                .contains("all other artifact classes")
        );
        assert!(
            write_stop_writing
                .stop_line
                .contains("old-cleaner disablement")
        );
        assert!(
            write_stop_writing
                .stop_line
                .contains("rollback discoverability")
        );
        assert!(write_stop_writing.stop_line.contains("external sign-off"));
        assert!(
            write_stop_writing
                .stop_line
                .contains("storage/artifact handoff")
        );
        assert!(write_stop_writing.stop_line.contains("Python retirement"));
        assert!(
            write_stop_writing
                .stop_line
                .contains("does not disable cleanup")
        );
        assert!(write_stop_writing.stop_line.contains("delete files"));
        assert!(
            write_stop_writing
                .stop_line
                .contains("flip storage ownership")
        );

        let decision = evaluate_cleanup_handoff_evidence(CleanupHandoffEvidenceInput {
            domain: "cleanup_authority".to_string(),
            artifact_write_observations: vec![write_stop_writing.observation],
            old_cleanup_path_disabled_observations: Vec::new(),
            old_cleanup_path_disabled_evidence_ref: String::new(),
            rollback_discoverability_after_real_handoff:
                CleanupRollbackDiscoverabilityObservation {
                    python_rollback_list_evidence_ref: String::new(),
                    python_rollback_read_or_serve_evidence_ref: String::new(),
                    no_duplicate_deletion_or_orphan_evidence_ref: String::new(),
                    same_artifacts_checked: false,
                    artifact_class_observations: Vec::new(),
                },
            external_storage_signoff_verdict: CleanupExternalStorageSignoffVerdict {
                approved: false,
                approver_ref: String::new(),
                evidence_ref: String::new(),
            },
        });

        assert!(!decision.cleanup_handoff_evidence_ready);
        assert!(
            decision
                .missing_evidence
                .contains(&"Rust write/discover proof for every artifact class is missing")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"old owner stop-writing proof for every artifact class is missing")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"old cleanup path disablement proof is missing")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"rollback discoverability after real handoff proof is missing")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"external storage sign-off verdict is missing")
        );
        let restore_status = decision
            .artifact_class_evidence
            .iter()
            .find(|status| status.artifact_class == "restore_artifact")
            .expect("restore status should be present");
        assert!(restore_status.rust_write_ready);
        assert!(restore_status.rust_discover_or_serve_ready);
        assert!(restore_status.old_owner_stop_writing_ready);
        assert!(!restore_status.old_cleanup_path_disabled_ready);
        assert!(!restore_status.artifact_class_cleanup_handoff_ready);
        let backup_status = decision
            .artifact_class_evidence
            .iter()
            .find(|status| status.artifact_class == "backup_artifact")
            .expect("backup status should be present");
        assert!(!backup_status.rust_write_ready);
        assert!(!backup_status.old_owner_stop_writing_ready);
        assert!(!backup_status.artifact_class_cleanup_handoff_ready);
    }

    #[test]
    fn rejects_class_scoped_artifact_write_stop_writing_for_unknown_class_or_blank_refs() {
        let wrong_class = materialize_cleanup_artifact_write_stop_writing_observation(
            CleanupArtifactWriteStopWritingObservationRequest {
                artifact_class: "unknown".to_string(),
                rust_write_evidence_ref: "write".to_string(),
                rust_discover_or_serve_evidence_ref: "discover".to_string(),
                old_owner_stop_writing_evidence_ref: "stop-writing".to_string(),
            },
        )
        .expect_err("unknown artifact class should fail");
        assert_eq!(
            wrong_class,
            "artifact_class must be a required cleanup artifact class"
        );

        let blank_write = materialize_cleanup_artifact_write_stop_writing_observation(
            CleanupArtifactWriteStopWritingObservationRequest {
                artifact_class: "backup_artifact".to_string(),
                rust_write_evidence_ref: " ".to_string(),
                rust_discover_or_serve_evidence_ref: "discover".to_string(),
                old_owner_stop_writing_evidence_ref: "stop-writing".to_string(),
            },
        )
        .expect_err("blank write evidence should fail");
        assert_eq!(blank_write, "rust_write_evidence_ref is required");

        let blank_discover = materialize_cleanup_artifact_write_stop_writing_observation(
            CleanupArtifactWriteStopWritingObservationRequest {
                artifact_class: "backup_artifact".to_string(),
                rust_write_evidence_ref: "write".to_string(),
                rust_discover_or_serve_evidence_ref: String::new(),
                old_owner_stop_writing_evidence_ref: "stop-writing".to_string(),
            },
        )
        .expect_err("blank discover evidence should fail");
        assert_eq!(
            blank_discover,
            "rust_discover_or_serve_evidence_ref is required"
        );

        let blank_stop_writing = materialize_cleanup_artifact_write_stop_writing_observation(
            CleanupArtifactWriteStopWritingObservationRequest {
                artifact_class: "backup_artifact".to_string(),
                rust_write_evidence_ref: "write".to_string(),
                rust_discover_or_serve_evidence_ref: "discover".to_string(),
                old_owner_stop_writing_evidence_ref: " ".to_string(),
            },
        )
        .expect_err("blank stop-writing evidence should fail");
        assert_eq!(
            blank_stop_writing,
            "old_owner_stop_writing_evidence_ref is required"
        );
    }

    #[test]
    fn materializes_class_scoped_rollback_observation_without_handoff_claims() {
        let observation = materialize_cleanup_rollback_artifact_discoverability_observation(
            CleanupRollbackDiscoverabilityArtifactObservationRequest {
                artifact_class: "restore_artifact".to_string(),
                python_rollback_list_evidence_ref:
                    "restore Python rollback listed Rust-staged uploads".to_string(),
                python_rollback_read_or_serve_evidence_ref:
                    "restore Python rollback read same staged upload".to_string(),
                no_duplicate_deletion_or_orphan_evidence_ref:
                    "restore rollback produced no duplicate deletion or orphaned metadata"
                        .to_string(),
                post_handoff_drill_evidence_ref:
                    "restore post-handoff cleanup rollback drill artifact".to_string(),
            },
        )
        .expect("class-scoped rollback observation should materialize");

        assert_eq!(observation.observation.artifact_class, "restore_artifact");
        assert!(observation.rollback_discoverability_after_real_handoff_ready);
        assert!(observation.observation.same_artifacts_checked);
        assert!(!observation.cleanup_handoff_ready);
        assert!(!observation.storage_artifact_handoff_ready);
        assert!(observation.owner_boundary.contains("below cleanup handoff"));
        assert_eq!(
            observation.stop_line,
            CLEANUP_ROLLBACK_ARTIFACT_DISCOVERABILITY_OBSERVATION_STOP_LINE
        );
        assert!(observation.stop_line.contains("post-handoff drill"));
        assert!(observation.stop_line.contains("storage/artifact handoff"));
        assert!(observation.stop_line.contains("Python retirement"));
    }

    #[test]
    fn materializes_class_scoped_old_cleanup_disablement_without_handoff_claims() {
        let old_cleanup = materialize_cleanup_old_cleanup_disablement_observation(
            CleanupOldCleanupDisablementObservationRequest {
                artifact_class: "export_artifact".to_string(),
                old_cleanup_disabled_evidence_ref:
                    "export old Python cleanup path disabled in handoff window".to_string(),
                no_duplicate_deletion_or_orphan_evidence_ref:
                    "export disabled-cleaner window had no duplicate deletion or orphaned metadata"
                        .to_string(),
            },
        )
        .expect("class-scoped old-cleaner disablement should materialize");

        assert_eq!(old_cleanup.observation.artifact_class, "export_artifact");
        assert!(old_cleanup.old_cleanup_path_disabled_ready);
        assert!(old_cleanup.no_duplicate_deletion_or_orphan_ready);
        assert!(!old_cleanup.cleanup_handoff_ready);
        assert!(!old_cleanup.storage_artifact_handoff_ready);
        assert!(
            old_cleanup
                .owner_boundary
                .contains("below cleanup handoff authority")
        );
        assert_eq!(
            old_cleanup.stop_line,
            CLEANUP_OLD_CLEANUP_DISABLEMENT_OBSERVATION_STOP_LINE
        );
        assert!(old_cleanup.stop_line.contains("all other artifact classes"));
        assert!(old_cleanup.stop_line.contains("rollback discoverability"));
        assert!(old_cleanup.stop_line.contains("storage/artifact handoff"));
        assert!(old_cleanup.stop_line.contains("Python retirement"));
        assert!(old_cleanup.stop_line.contains("does not disable cleanup"));
        assert!(old_cleanup.stop_line.contains("delete files"));

        let decision = evaluate_cleanup_handoff_evidence(CleanupHandoffEvidenceInput {
            domain: "cleanup_authority".to_string(),
            artifact_write_observations: required_artifact_classes()
                .into_iter()
                .map(artifact_observation)
                .collect(),
            old_cleanup_path_disabled_observations: vec![old_cleanup.observation],
            old_cleanup_path_disabled_evidence_ref: String::new(),
            rollback_discoverability_after_real_handoff:
                CleanupRollbackDiscoverabilityObservation {
                    python_rollback_list_evidence_ref: String::new(),
                    python_rollback_read_or_serve_evidence_ref: String::new(),
                    no_duplicate_deletion_or_orphan_evidence_ref: String::new(),
                    same_artifacts_checked: false,
                    artifact_class_observations: Vec::new(),
                },
            external_storage_signoff_verdict: CleanupExternalStorageSignoffVerdict {
                approved: false,
                approver_ref: String::new(),
                evidence_ref: String::new(),
            },
        });

        assert!(!decision.cleanup_handoff_evidence_ready);
        assert!(
            decision
                .missing_evidence
                .contains(&"old cleanup path disablement proof is missing")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"rollback discoverability after real handoff proof is missing")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"external storage sign-off verdict is missing")
        );
        let export_status = decision
            .artifact_class_evidence
            .iter()
            .find(|status| status.artifact_class == "export_artifact")
            .expect("export status should be present");
        assert!(export_status.old_cleanup_path_disabled_ready);
        assert!(export_status.no_duplicate_deletion_or_orphan_ready);
        assert!(!export_status.rollback_discoverability_after_real_handoff_ready);
        assert!(!export_status.artifact_class_cleanup_handoff_ready);
        let backup_status = decision
            .artifact_class_evidence
            .iter()
            .find(|status| status.artifact_class == "backup_artifact")
            .expect("backup status should be present");
        assert!(!backup_status.old_cleanup_path_disabled_ready);
        assert!(!backup_status.no_duplicate_deletion_or_orphan_ready);
        assert!(!backup_status.artifact_class_cleanup_handoff_ready);
    }

    #[test]
    fn rejects_class_scoped_old_cleanup_disablement_for_unknown_class_or_blank_refs() {
        let wrong_class = materialize_cleanup_old_cleanup_disablement_observation(
            CleanupOldCleanupDisablementObservationRequest {
                artifact_class: "unknown".to_string(),
                old_cleanup_disabled_evidence_ref: "disabled".to_string(),
                no_duplicate_deletion_or_orphan_evidence_ref: "safe".to_string(),
            },
        )
        .expect_err("unknown artifact class should fail");
        assert_eq!(
            wrong_class,
            "artifact_class must be a required cleanup artifact class"
        );

        let blank_disabled = materialize_cleanup_old_cleanup_disablement_observation(
            CleanupOldCleanupDisablementObservationRequest {
                artifact_class: "backup_artifact".to_string(),
                old_cleanup_disabled_evidence_ref: " ".to_string(),
                no_duplicate_deletion_or_orphan_evidence_ref: "safe".to_string(),
            },
        )
        .expect_err("blank disablement evidence should fail");
        assert_eq!(
            blank_disabled,
            "old_cleanup_disabled_evidence_ref is required"
        );

        let blank_duplicate_safety = materialize_cleanup_old_cleanup_disablement_observation(
            CleanupOldCleanupDisablementObservationRequest {
                artifact_class: "backup_artifact".to_string(),
                old_cleanup_disabled_evidence_ref: "disabled".to_string(),
                no_duplicate_deletion_or_orphan_evidence_ref: String::new(),
            },
        )
        .expect_err("blank duplicate/orphan evidence should fail");
        assert_eq!(
            blank_duplicate_safety,
            "no_duplicate_deletion_or_orphan_evidence_ref is required"
        );
    }

    #[test]
    fn rejects_class_scoped_rollback_observation_without_post_handoff_drill_ref() {
        let error = materialize_cleanup_rollback_artifact_discoverability_observation(
            CleanupRollbackDiscoverabilityArtifactObservationRequest {
                artifact_class: "backup_artifact".to_string(),
                python_rollback_list_evidence_ref:
                    "backup Python rollback listed same Rust archive".to_string(),
                python_rollback_read_or_serve_evidence_ref:
                    "backup Python rollback read same Rust archive".to_string(),
                no_duplicate_deletion_or_orphan_evidence_ref:
                    "backup no duplicate deletion or orphaned metadata".to_string(),
                post_handoff_drill_evidence_ref: " ".to_string(),
            },
        )
        .expect_err("post-handoff drill evidence should be required");

        assert_eq!(error, "post_handoff_drill_evidence_ref is required");
    }

    #[test]
    fn materializes_class_scoped_prerequisite_packet_without_handoff_claims() {
        let packet = materialize_cleanup_artifact_class_prerequisite_packet(
            CleanupArtifactClassPrerequisitePacketRequest {
                artifact_write_stop_writing: write_stop_contract("export_artifact"),
                old_cleanup_disablement: old_cleanup_disablement_contract("export_artifact"),
                rollback_discoverability: rollback_discoverability_contract("export_artifact"),
            },
        )
        .expect("same-class prerequisite packet should materialize");

        assert_eq!(packet.artifact_class, "export_artifact");
        assert_eq!(
            packet.artifact_write_observation.artifact_class,
            "export_artifact"
        );
        assert_eq!(
            packet.old_cleanup_disablement_observation.artifact_class,
            "export_artifact"
        );
        assert_eq!(
            packet.rollback_discoverability_observation.artifact_class,
            "export_artifact"
        );
        assert!(packet.rust_write_ready);
        assert!(packet.rust_discover_or_serve_ready);
        assert!(packet.old_owner_stop_writing_ready);
        assert!(packet.old_cleanup_path_disabled_ready);
        assert!(packet.no_duplicate_deletion_or_orphan_ready);
        assert!(packet.rollback_discoverability_after_real_handoff_ready);
        assert!(packet.artifact_class_cleanup_prerequisites_ready);
        assert!(!packet.cleanup_handoff_ready);
        assert!(!packet.storage_artifact_handoff_ready);
        assert!(
            packet
                .owner_boundary
                .contains("below global cleanup handoff authority")
        );
        assert_eq!(
            packet.stop_line,
            CLEANUP_ARTIFACT_CLASS_PREREQUISITE_PACKET_STOP_LINE
        );
        assert!(packet.stop_line.contains("same-class evidence only"));
        assert!(packet.stop_line.contains("all other artifact classes"));
        assert!(packet.stop_line.contains("external sign-off"));
        assert!(packet.stop_line.contains("global cleanup handoff"));
        assert!(packet.stop_line.contains("storage/artifact handoff"));
        assert!(packet.stop_line.contains("broad /api cutover"));
        assert!(packet.stop_line.contains("Python retirement"));
        assert!(packet.stop_line.contains("does not disable cleanup"));
        assert!(packet.stop_line.contains("delete files"));
        assert!(packet.stop_line.contains("flip storage ownership"));

        let decision = evaluate_cleanup_handoff_evidence(CleanupHandoffEvidenceInput {
            domain: "cleanup_authority".to_string(),
            artifact_write_observations: vec![packet.artifact_write_observation],
            old_cleanup_path_disabled_observations: vec![
                packet.old_cleanup_disablement_observation,
            ],
            old_cleanup_path_disabled_evidence_ref: String::new(),
            rollback_discoverability_after_real_handoff:
                CleanupRollbackDiscoverabilityObservation {
                    python_rollback_list_evidence_ref: String::new(),
                    python_rollback_read_or_serve_evidence_ref: String::new(),
                    no_duplicate_deletion_or_orphan_evidence_ref: String::new(),
                    same_artifacts_checked: false,
                    artifact_class_observations: vec![packet.rollback_discoverability_observation],
                },
            external_storage_signoff_verdict: CleanupExternalStorageSignoffVerdict {
                approved: false,
                approver_ref: String::new(),
                evidence_ref: String::new(),
            },
        });

        assert!(!decision.cleanup_handoff_evidence_ready);
        assert!(
            decision
                .missing_evidence
                .contains(&"Rust write/discover proof for every artifact class is missing")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"old owner stop-writing proof for every artifact class is missing")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"old cleanup path disablement proof is missing")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"rollback discoverability after real handoff proof is missing")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"external storage sign-off verdict is missing")
        );
        let export_status = decision
            .artifact_class_evidence
            .iter()
            .find(|status| status.artifact_class == "export_artifact")
            .expect("export status should be present");
        assert!(export_status.rust_write_ready);
        assert!(export_status.rust_discover_or_serve_ready);
        assert!(export_status.old_owner_stop_writing_ready);
        assert!(export_status.old_cleanup_path_disabled_ready);
        assert!(export_status.no_duplicate_deletion_or_orphan_ready);
        assert!(export_status.rollback_discoverability_after_real_handoff_ready);
        assert!(export_status.artifact_class_cleanup_handoff_ready);
        let backup_status = decision
            .artifact_class_evidence
            .iter()
            .find(|status| status.artifact_class == "backup_artifact")
            .expect("backup status should be present");
        assert!(!backup_status.artifact_class_cleanup_handoff_ready);
    }

    #[test]
    fn materializes_class_scoped_prerequisite_packet_from_source_requests_without_handoff_claims() {
        let packet = materialize_cleanup_artifact_class_prerequisite_packet_from_requests(
            prerequisite_packet_materialize_request("restore_artifact"),
        )
        .expect("source request should materialize same-class prerequisite packet");
        let contract_packet = prerequisite_packet("restore_artifact");

        assert_eq!(packet, contract_packet);
        assert!(packet.artifact_class_cleanup_prerequisites_ready);
        assert!(!packet.cleanup_handoff_ready);
        assert!(!packet.storage_artifact_handoff_ready);
        assert_eq!(
            packet.stop_line,
            CLEANUP_ARTIFACT_CLASS_PREREQUISITE_PACKET_STOP_LINE
        );
        assert!(packet.stop_line.contains("same-class evidence only"));
        assert!(packet.stop_line.contains("global cleanup handoff"));
        assert!(packet.stop_line.contains("storage/artifact handoff"));
        assert!(packet.stop_line.contains("broad /api cutover"));
        assert!(packet.stop_line.contains("Python retirement"));
    }

    #[test]
    fn rejects_class_scoped_prerequisite_packet_source_request_with_blank_evidence() {
        let mut request = prerequisite_packet_materialize_request("backup_artifact");
        request
            .old_cleanup_disablement
            .old_cleanup_disabled_evidence_ref = " ".to_string();

        let error = materialize_cleanup_artifact_class_prerequisite_packet_from_requests(request)
            .expect_err("blank old-cleaner disablement source evidence should fail");

        assert_eq!(error, "old_cleanup_disabled_evidence_ref is required");
    }

    #[test]
    fn rejects_class_scoped_prerequisite_packet_with_mismatched_artifact_classes() {
        let error = materialize_cleanup_artifact_class_prerequisite_packet(
            CleanupArtifactClassPrerequisitePacketRequest {
                artifact_write_stop_writing: write_stop_contract("backup_artifact"),
                old_cleanup_disablement: old_cleanup_disablement_contract("export_artifact"),
                rollback_discoverability: rollback_discoverability_contract("backup_artifact"),
            },
        )
        .expect_err("mismatched old-cleaner class should fail");
        assert_eq!(
            error,
            "cleanup prerequisite packet observations must use the same artifact_class"
        );

        let error = materialize_cleanup_artifact_class_prerequisite_packet(
            CleanupArtifactClassPrerequisitePacketRequest {
                artifact_write_stop_writing: write_stop_contract("restore_artifact"),
                old_cleanup_disablement: old_cleanup_disablement_contract("restore_artifact"),
                rollback_discoverability: rollback_discoverability_contract(
                    "upload_media_generated_image",
                ),
            },
        )
        .expect_err("mismatched rollback class should fail");
        assert_eq!(
            error,
            "cleanup prerequisite packet observations must use the same artifact_class"
        );
    }

    #[test]
    fn rejects_class_scoped_prerequisite_packet_with_tampered_component_claims() {
        let mut handoff_claim = write_stop_contract("backup_artifact");
        handoff_claim.cleanup_handoff_ready = true;
        let error = materialize_cleanup_artifact_class_prerequisite_packet(
            CleanupArtifactClassPrerequisitePacketRequest {
                artifact_write_stop_writing: handoff_claim,
                old_cleanup_disablement: old_cleanup_disablement_contract("backup_artifact"),
                rollback_discoverability: rollback_discoverability_contract("backup_artifact"),
            },
        )
        .expect_err("write-stop handoff claim should fail");
        assert_eq!(
            error,
            "write-stop observation must not claim cleanup or storage handoff readiness"
        );

        let mut stale_write_stop_line = write_stop_contract("backup_artifact");
        stale_write_stop_line.stop_line = "stale write-stop stop line".to_string();
        let error = materialize_cleanup_artifact_class_prerequisite_packet(
            CleanupArtifactClassPrerequisitePacketRequest {
                artifact_write_stop_writing: stale_write_stop_line,
                old_cleanup_disablement: old_cleanup_disablement_contract("backup_artifact"),
                rollback_discoverability: rollback_discoverability_contract("backup_artifact"),
            },
        )
        .expect_err("write-stop stale stop line should fail");
        assert_eq!(
            error,
            "write-stop observation stop_line must match cleanup write-stop stop line"
        );

        let mut overclaiming_write_stop_boundary = write_stop_contract("backup_artifact");
        overclaiming_write_stop_boundary.owner_boundary =
            "Rust owns live cleanup authority for backup artifacts".to_string();
        let error = materialize_cleanup_artifact_class_prerequisite_packet(
            CleanupArtifactClassPrerequisitePacketRequest {
                artifact_write_stop_writing: overclaiming_write_stop_boundary,
                old_cleanup_disablement: old_cleanup_disablement_contract("backup_artifact"),
                rollback_discoverability: rollback_discoverability_contract("backup_artifact"),
            },
        )
        .expect_err("write-stop owner-boundary overclaim should fail");
        assert_eq!(
            error,
            "write-stop observation owner_boundary must match cleanup write-stop boundary"
        );

        let mut missing_disablement = old_cleanup_disablement_contract("backup_artifact");
        missing_disablement.old_cleanup_path_disabled_ready = false;
        let error = materialize_cleanup_artifact_class_prerequisite_packet(
            CleanupArtifactClassPrerequisitePacketRequest {
                artifact_write_stop_writing: write_stop_contract("backup_artifact"),
                old_cleanup_disablement: missing_disablement,
                rollback_discoverability: rollback_discoverability_contract("backup_artifact"),
            },
        )
        .expect_err("missing old-cleaner ready flag should fail");
        assert_eq!(error, "old-cleaner disablement evidence must be ready");

        let mut stale_old_cleanup_stop_line = old_cleanup_disablement_contract("backup_artifact");
        stale_old_cleanup_stop_line.stop_line = "stale old-cleaner stop line".to_string();
        let error = materialize_cleanup_artifact_class_prerequisite_packet(
            CleanupArtifactClassPrerequisitePacketRequest {
                artifact_write_stop_writing: write_stop_contract("backup_artifact"),
                old_cleanup_disablement: stale_old_cleanup_stop_line,
                rollback_discoverability: rollback_discoverability_contract("backup_artifact"),
            },
        )
        .expect_err("old-cleaner stale stop line should fail");
        assert_eq!(
            error,
            "old-cleaner disablement observation stop_line must match cleanup disablement stop line"
        );

        let mut overclaiming_old_cleanup_boundary =
            old_cleanup_disablement_contract("backup_artifact");
        overclaiming_old_cleanup_boundary.owner_boundary =
            "Rust cleanup authority disabled Python cleanup globally".to_string();
        let error = materialize_cleanup_artifact_class_prerequisite_packet(
            CleanupArtifactClassPrerequisitePacketRequest {
                artifact_write_stop_writing: write_stop_contract("backup_artifact"),
                old_cleanup_disablement: overclaiming_old_cleanup_boundary,
                rollback_discoverability: rollback_discoverability_contract("backup_artifact"),
            },
        )
        .expect_err("old-cleaner owner-boundary overclaim should fail");
        assert_eq!(
            error,
            "old-cleaner disablement observation owner_boundary must match cleanup disablement boundary"
        );

        let mut missing_rollback = rollback_discoverability_contract("backup_artifact");
        missing_rollback.rollback_discoverability_after_real_handoff_ready = false;
        let error = materialize_cleanup_artifact_class_prerequisite_packet(
            CleanupArtifactClassPrerequisitePacketRequest {
                artifact_write_stop_writing: write_stop_contract("backup_artifact"),
                old_cleanup_disablement: old_cleanup_disablement_contract("backup_artifact"),
                rollback_discoverability: missing_rollback,
            },
        )
        .expect_err("missing rollback ready flag should fail");
        assert_eq!(
            error,
            "rollback discoverability observation evidence must be ready"
        );

        let mut stale_rollback_stop_line = rollback_discoverability_contract("backup_artifact");
        stale_rollback_stop_line.stop_line = "stale rollback stop line".to_string();
        let error = materialize_cleanup_artifact_class_prerequisite_packet(
            CleanupArtifactClassPrerequisitePacketRequest {
                artifact_write_stop_writing: write_stop_contract("backup_artifact"),
                old_cleanup_disablement: old_cleanup_disablement_contract("backup_artifact"),
                rollback_discoverability: stale_rollback_stop_line,
            },
        )
        .expect_err("rollback stale stop line should fail");
        assert_eq!(
            error,
            "rollback discoverability observation stop_line must match cleanup rollback stop line"
        );

        let mut overclaiming_rollback_boundary =
            rollback_discoverability_contract("backup_artifact");
        overclaiming_rollback_boundary.owner_boundary =
            "Rollback proof transfers storage/artifact handoff".to_string();
        let error = materialize_cleanup_artifact_class_prerequisite_packet(
            CleanupArtifactClassPrerequisitePacketRequest {
                artifact_write_stop_writing: write_stop_contract("backup_artifact"),
                old_cleanup_disablement: old_cleanup_disablement_contract("backup_artifact"),
                rollback_discoverability: overclaiming_rollback_boundary,
            },
        )
        .expect_err("rollback owner-boundary overclaim should fail");
        assert_eq!(
            error,
            "rollback discoverability observation owner_boundary must match cleanup rollback boundary"
        );
    }

    #[test]
    fn materializes_all_class_prerequisite_matrix_without_handoff_claims() {
        let matrix = materialize_cleanup_artifact_class_prerequisite_matrix(
            CleanupArtifactClassPrerequisiteMatrixRequest {
                prerequisite_packets: required_artifact_classes()
                    .into_iter()
                    .map(prerequisite_packet)
                    .collect(),
            },
        )
        .expect("all-class prerequisite matrix should materialize");

        assert_eq!(matrix.prerequisite_packets.len(), 4);
        assert_eq!(
            matrix.required_artifact_classes,
            vec![
                "backup_artifact",
                "export_artifact",
                "restore_artifact",
                "upload_media_generated_image",
            ]
        );
        assert_eq!(matrix.artifact_class_evidence.len(), 4);
        assert!(
            matrix
                .artifact_class_evidence
                .iter()
                .all(|status| status.rust_write_ready
                    && status.rust_discover_or_serve_ready
                    && status.old_owner_stop_writing_ready
                    && status.old_cleanup_path_disabled_ready
                    && status.no_duplicate_deletion_or_orphan_ready
                    && status.rollback_discoverability_after_real_handoff_ready
                    && status.artifact_class_cleanup_handoff_ready)
        );
        assert!(matrix.all_artifact_class_cleanup_prerequisites_ready);
        assert!(!matrix.external_storage_signoff_ready);
        assert!(!matrix.route_owner_manifest_storage_flip_ready);
        assert!(!matrix.storage_migration_adr_approval_ready);
        assert!(!matrix.cleanup_handoff_ready);
        assert!(!matrix.storage_artifact_handoff_ready);
        assert_eq!(
            matrix.missing_handoff_gates,
            vec![
                "external_storage_signoff_verdict",
                "route_owner_manifest_storage_flip",
                "storage_migration_adr_approval",
            ]
        );
        assert!(
            matrix
                .owner_boundary
                .contains("below external sign-off and storage owner transfer")
        );
        assert_eq!(
            matrix.stop_line,
            CLEANUP_ARTIFACT_CLASS_PREREQUISITE_MATRIX_STOP_LINE
        );
        assert!(
            matrix
                .stop_line
                .contains("all-class prerequisite evidence only")
        );
        assert!(matrix.stop_line.contains("external sign-off"));
        assert!(
            matrix
                .stop_line
                .contains("route-owner manifest storage flip")
        );
        assert!(matrix.stop_line.contains("global cleanup handoff"));
        assert!(matrix.stop_line.contains("storage/artifact handoff"));
        assert!(matrix.stop_line.contains("broad /api cutover"));
        assert!(matrix.stop_line.contains("Python retirement"));
        assert!(matrix.stop_line.contains("does not disable cleanup"));
        assert!(matrix.stop_line.contains("delete files"));
        assert!(matrix.stop_line.contains("flip storage ownership"));

        let decision = evaluate_cleanup_handoff_evidence(CleanupHandoffEvidenceInput {
            domain: "cleanup_authority".to_string(),
            artifact_write_observations: matrix
                .prerequisite_packets
                .iter()
                .map(|packet| packet.artifact_write_observation.clone())
                .collect(),
            old_cleanup_path_disabled_observations: matrix
                .prerequisite_packets
                .iter()
                .map(|packet| packet.old_cleanup_disablement_observation.clone())
                .collect(),
            old_cleanup_path_disabled_evidence_ref: String::new(),
            rollback_discoverability_after_real_handoff:
                CleanupRollbackDiscoverabilityObservation {
                    python_rollback_list_evidence_ref: "all classes Python rollback list evidence"
                        .to_string(),
                    python_rollback_read_or_serve_evidence_ref:
                        "all classes Python rollback read/serve evidence".to_string(),
                    no_duplicate_deletion_or_orphan_evidence_ref:
                        "all classes duplicate/orphan safety evidence".to_string(),
                    same_artifacts_checked: true,
                    artifact_class_observations: matrix
                        .prerequisite_packets
                        .iter()
                        .map(|packet| packet.rollback_discoverability_observation.clone())
                        .collect(),
                },
            external_storage_signoff_verdict: CleanupExternalStorageSignoffVerdict {
                approved: false,
                approver_ref: String::new(),
                evidence_ref: String::new(),
            },
        });

        assert!(!decision.cleanup_handoff_evidence_ready);
        assert_eq!(
            decision.missing_evidence,
            vec!["external storage sign-off verdict is missing"]
        );
        assert!(
            decision
                .artifact_class_evidence
                .iter()
                .all(|status| status.artifact_class_cleanup_handoff_ready)
        );
    }

    #[test]
    fn materializes_all_class_prerequisite_matrix_from_source_requests_without_handoff_claims() {
        let matrix = materialize_cleanup_artifact_class_prerequisite_matrix_from_requests(
            CleanupArtifactClassPrerequisiteMatrixMaterializeRequest {
                prerequisite_packets: required_artifact_classes()
                    .into_iter()
                    .map(prerequisite_packet_materialize_request)
                    .collect(),
            },
        )
        .expect("source requests should materialize all-class prerequisite matrix");
        let contract_matrix = materialize_cleanup_artifact_class_prerequisite_matrix(
            CleanupArtifactClassPrerequisiteMatrixRequest {
                prerequisite_packets: required_artifact_classes()
                    .into_iter()
                    .map(prerequisite_packet)
                    .collect(),
            },
        )
        .expect("contract packets should materialize all-class prerequisite matrix");

        assert_eq!(matrix, contract_matrix);
        assert!(matrix.all_artifact_class_cleanup_prerequisites_ready);
        assert!(!matrix.external_storage_signoff_ready);
        assert!(!matrix.route_owner_manifest_storage_flip_ready);
        assert!(!matrix.storage_migration_adr_approval_ready);
        assert!(!matrix.cleanup_handoff_ready);
        assert!(!matrix.storage_artifact_handoff_ready);
        assert_eq!(
            matrix.missing_handoff_gates,
            vec![
                "external_storage_signoff_verdict",
                "route_owner_manifest_storage_flip",
                "storage_migration_adr_approval",
            ]
        );
        assert!(
            matrix
                .stop_line
                .contains("all-class prerequisite evidence only")
        );
        assert!(matrix.stop_line.contains("global cleanup handoff"));
        assert!(matrix.stop_line.contains("storage/artifact handoff"));
        assert!(matrix.stop_line.contains("broad /api cutover"));
        assert!(matrix.stop_line.contains("Python retirement"));
    }

    #[test]
    fn materializes_current_summary_blocked_when_external_refs_are_missing_without_handoff_claims()
    {
        let summary = materialize_cleanup_handoff_current_summary(
            CleanupHandoffCurrentSummaryMaterializeRequest {
                prerequisite_matrix: prerequisite_matrix(),
                rollback_discoverability_after_real_handoff_ref: String::new(),
                external_storage_signoff_verdict_ref: String::new(),
                route_owner_manifest_storage_flip_ref: String::new(),
                storage_migration_adr_approval_ref: String::new(),
            },
        )
        .expect("blocked current summary should materialize");

        assert_eq!(summary.artifact_class_evidence.len(), 4);
        assert!(
            required_artifact_classes()
                .into_iter()
                .all(
                    |artifact_class| summary.artifact_class_evidence[artifact_class]
                        .artifact_class_cleanup_handoff_ready
                )
        );
        assert_eq!(summary.old_cleanup_path_disabled_observations.len(), 4);
        assert!(summary.stop_line.all_artifact_classes_cleanup_handoff_ready);
        assert!(summary.stop_line.old_cleanup_path_disabled_ready);
        assert!(
            !summary
                .stop_line
                .rollback_discoverability_after_real_handoff_ready
        );
        assert!(!summary.stop_line.external_storage_signoff_verdict_ready);
        assert!(!summary.stop_line.route_owner_manifest_storage_flip_ready);
        assert!(!summary.stop_line.storage_migration_adr_approval_ready);
        assert!(!summary.stop_line.cleanup_handoff_evidence_ready);
        assert!(!summary.stop_line.live_cleanup_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.broad_api_cutover_ready);
        assert!(!summary.stop_line.python_retirement_ready);
        assert_eq!(
            summary.materializer_stop_line,
            CLEANUP_HANDOFF_CURRENT_SUMMARY_STOP_LINE
        );
        assert!(
            summary
                .materializer_stop_line
                .contains("does not execute cleanup")
        );
        assert!(
            summary
                .materializer_stop_line
                .contains("complete storage/artifact handoff")
        );
        assert!(
            summary
                .non_claims
                .contains(&"It does not prove broad public /api cutover.".to_string())
        );
        assert!(
            summary
                .non_claims
                .contains(&"It does not prove Python retirement.".to_string())
        );

        let json = serde_json::to_value(&summary).expect("summary should serialize");
        assert!(
            json["artifact_class_evidence"]["backup_artifact"]["evidence_ref"]
                .as_str()
                .expect("artifact evidence ref")
                .contains("backup_artifact Rust write evidence")
        );
        assert_eq!(json["stop_line"]["cleanup_handoff_evidence_ready"], false);
        assert_eq!(json["external_storage_signoff_verdict_ref"], "");
    }

    #[test]
    fn materializes_current_summary_evidence_ready_only_with_all_external_refs() {
        let summary =
            materialize_cleanup_handoff_current_summary(
                CleanupHandoffCurrentSummaryMaterializeRequest {
                    prerequisite_matrix: prerequisite_matrix(),
                    rollback_discoverability_after_real_handoff_ref:
                        ".omx/artifacts/cleanup-rollback-discoverability-current/summary.json"
                            .to_string(),
                    external_storage_signoff_verdict_ref:
                        ".omx/artifacts/external-storage-signoff-current/summary.json".to_string(),
                    route_owner_manifest_storage_flip_ref:
                        ".omx/artifacts/restore-manifest-storage-flip-current/summary.json"
                            .to_string(),
                    storage_migration_adr_approval_ref:
                        ".omx/artifacts/storage-migration-adr-approval-current/summary.json"
                            .to_string(),
                },
            )
            .expect("ready evidence summary should materialize");

        assert!(summary.stop_line.cleanup_handoff_evidence_ready);
        assert!(!summary.stop_line.live_cleanup_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.broad_api_cutover_ready);
        assert!(!summary.stop_line.python_retirement_ready);
        assert!(
            summary
                .non_claims
                .contains(&"It does not prove storage/artifact ownership handoff.".to_string())
        );
    }

    #[test]
    fn current_summary_rejects_docs_path_route_owner_manifest_ref() {
        let summary =
            materialize_cleanup_handoff_current_summary(
                CleanupHandoffCurrentSummaryMaterializeRequest {
                    prerequisite_matrix: prerequisite_matrix(),
                    rollback_discoverability_after_real_handoff_ref:
                        ".omx/artifacts/cleanup-rollback-discoverability-current/summary.json"
                            .to_string(),
                    external_storage_signoff_verdict_ref:
                        ".omx/artifacts/external-storage-signoff-current/summary.json".to_string(),
                    route_owner_manifest_storage_flip_ref:
                        "docs/backend-rust/route-owner-manifest-v0.md".to_string(),
                    storage_migration_adr_approval_ref:
                        ".omx/artifacts/storage-migration-adr-approval-current/summary.json"
                            .to_string(),
                },
            )
            .expect("blocked evidence summary should materialize");

        assert!(!summary.stop_line.route_owner_manifest_storage_flip_ready);
        assert!(!summary.stop_line.cleanup_handoff_evidence_ready);
        assert!(!summary.stop_line.live_cleanup_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.broad_api_cutover_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn current_summary_rejects_placeholder_dependency_refs() {
        let summary = materialize_cleanup_handoff_current_summary(
            CleanupHandoffCurrentSummaryMaterializeRequest {
                prerequisite_matrix: prerequisite_matrix(),
                rollback_discoverability_after_real_handoff_ref:
                    "post-handoff rollback discoverability packet".to_string(),
                external_storage_signoff_verdict_ref: "approved external storage signoff verdict"
                    .to_string(),
                route_owner_manifest_storage_flip_ref:
                    ".omx/artifacts/restore-manifest-storage-flip-current/summary.json".to_string(),
                storage_migration_adr_approval_ref: "storage migration ADR approval".to_string(),
            },
        )
        .expect("placeholder refs should materialize as blocked evidence");

        assert!(
            !summary
                .stop_line
                .rollback_discoverability_after_real_handoff_ready
        );
        assert!(!summary.stop_line.external_storage_signoff_verdict_ready);
        assert!(summary.stop_line.route_owner_manifest_storage_flip_ready);
        assert!(!summary.stop_line.storage_migration_adr_approval_ready);
        assert!(!summary.stop_line.cleanup_handoff_evidence_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn rejects_current_summary_with_tampered_prerequisite_matrix() {
        let mut matrix = prerequisite_matrix();
        matrix.external_storage_signoff_ready = true;

        let error =
            materialize_cleanup_handoff_current_summary(
                CleanupHandoffCurrentSummaryMaterializeRequest {
                    prerequisite_matrix: matrix,
                    rollback_discoverability_after_real_handoff_ref:
                        ".omx/artifacts/cleanup-rollback-discoverability-current/summary.json"
                            .to_string(),
                    external_storage_signoff_verdict_ref:
                        ".omx/artifacts/external-storage-signoff-current/summary.json".to_string(),
                    route_owner_manifest_storage_flip_ref:
                        ".omx/artifacts/restore-manifest-storage-flip-current/summary.json"
                            .to_string(),
                    storage_migration_adr_approval_ref:
                        ".omx/artifacts/storage-migration-adr-approval-current/summary.json"
                            .to_string(),
                },
            )
            .expect_err("tampered prerequisite matrix should fail");

        assert_eq!(
            error,
            "cleanup prerequisite matrix must match materialized all-class prerequisite evidence"
        );
    }

    #[test]
    fn rejects_all_class_prerequisite_matrix_source_request_with_blank_evidence_before_aggregation()
    {
        let mut request = CleanupArtifactClassPrerequisiteMatrixMaterializeRequest {
            prerequisite_packets: required_artifact_classes()
                .into_iter()
                .map(prerequisite_packet_materialize_request)
                .collect(),
        };
        request.prerequisite_packets[1]
            .old_cleanup_disablement
            .old_cleanup_disabled_evidence_ref = String::new();

        let error = materialize_cleanup_artifact_class_prerequisite_matrix_from_requests(request)
            .expect_err("blank source evidence should fail before matrix aggregation");

        assert_eq!(error, "old_cleanup_disabled_evidence_ref is required");
    }

    #[test]
    fn rejects_all_class_prerequisite_matrix_for_missing_or_duplicate_classes() {
        let missing_class = materialize_cleanup_artifact_class_prerequisite_matrix(
            CleanupArtifactClassPrerequisiteMatrixRequest {
                prerequisite_packets: vec![
                    prerequisite_packet("backup_artifact"),
                    prerequisite_packet("export_artifact"),
                    prerequisite_packet("restore_artifact"),
                ],
            },
        )
        .expect_err("missing upload/generated-image packet should fail");
        assert_eq!(
            missing_class,
            "cleanup prerequisite matrix must include every required artifact_class"
        );

        let duplicate_class = materialize_cleanup_artifact_class_prerequisite_matrix(
            CleanupArtifactClassPrerequisiteMatrixRequest {
                prerequisite_packets: vec![
                    prerequisite_packet("backup_artifact"),
                    prerequisite_packet("backup_artifact"),
                    prerequisite_packet("restore_artifact"),
                    prerequisite_packet("upload_media_generated_image"),
                ],
            },
        )
        .expect_err("duplicate backup packet should fail");
        assert_eq!(
            duplicate_class,
            "artifact_class must be unique in cleanup prerequisite matrix"
        );
    }

    #[test]
    fn rejects_all_class_prerequisite_matrix_with_tampered_packets() {
        let mut mismatched_packet = prerequisite_packet("backup_artifact");
        mismatched_packet
            .rollback_discoverability_observation
            .artifact_class = "export_artifact".to_string();
        let error = materialize_cleanup_artifact_class_prerequisite_matrix(
            CleanupArtifactClassPrerequisiteMatrixRequest {
                prerequisite_packets: vec![
                    mismatched_packet,
                    prerequisite_packet("export_artifact"),
                    prerequisite_packet("restore_artifact"),
                    prerequisite_packet("upload_media_generated_image"),
                ],
            },
        )
        .expect_err("mismatched packet internals should fail");
        assert_eq!(
            error,
            "cleanup prerequisite packet observations must use the packet artifact_class"
        );

        let mut handoff_claim = prerequisite_packet("backup_artifact");
        handoff_claim.storage_artifact_handoff_ready = true;
        let error = materialize_cleanup_artifact_class_prerequisite_matrix(
            CleanupArtifactClassPrerequisiteMatrixRequest {
                prerequisite_packets: vec![
                    handoff_claim,
                    prerequisite_packet("export_artifact"),
                    prerequisite_packet("restore_artifact"),
                    prerequisite_packet("upload_media_generated_image"),
                ],
            },
        )
        .expect_err("packet storage handoff claim should fail");
        assert_eq!(
            error,
            "cleanup prerequisite packet must not claim cleanup or storage handoff readiness"
        );

        let mut stale_stop_line = prerequisite_packet("backup_artifact");
        stale_stop_line.stop_line = "stale prerequisite packet stop line".to_string();
        let error = materialize_cleanup_artifact_class_prerequisite_matrix(
            CleanupArtifactClassPrerequisiteMatrixRequest {
                prerequisite_packets: vec![
                    stale_stop_line,
                    prerequisite_packet("export_artifact"),
                    prerequisite_packet("restore_artifact"),
                    prerequisite_packet("upload_media_generated_image"),
                ],
            },
        )
        .expect_err("packet stale stop line should fail");
        assert_eq!(
            error,
            "cleanup prerequisite packet stop_line must match prerequisite packet stop line"
        );

        let mut overclaiming_owner_boundary = prerequisite_packet("backup_artifact");
        overclaiming_owner_boundary.owner_boundary =
            "Prerequisites transfer global cleanup authority".to_string();
        let error = materialize_cleanup_artifact_class_prerequisite_matrix(
            CleanupArtifactClassPrerequisiteMatrixRequest {
                prerequisite_packets: vec![
                    overclaiming_owner_boundary,
                    prerequisite_packet("export_artifact"),
                    prerequisite_packet("restore_artifact"),
                    prerequisite_packet("upload_media_generated_image"),
                ],
            },
        )
        .expect_err("packet owner-boundary overclaim should fail");
        assert_eq!(
            error,
            "cleanup prerequisite packet owner_boundary must match prerequisite packet boundary"
        );
    }

    #[test]
    fn rejects_partial_artifact_write_observation_for_unknown_class_or_blank_refs() {
        let wrong_class = materialize_cleanup_partial_artifact_write_observation(
            CleanupPartialArtifactWriteObservationRequest {
                artifact_class: "unknown".to_string(),
                rust_write_evidence_ref: "write".to_string(),
                rust_discover_or_serve_evidence_ref: "discover".to_string(),
            },
        )
        .expect_err("unknown artifact class should fail");
        assert_eq!(
            wrong_class,
            "artifact_class must be a required cleanup artifact class"
        );

        let blank_write = materialize_cleanup_partial_artifact_write_observation(
            CleanupPartialArtifactWriteObservationRequest {
                artifact_class: "backup_artifact".to_string(),
                rust_write_evidence_ref: " ".to_string(),
                rust_discover_or_serve_evidence_ref: "discover".to_string(),
            },
        )
        .expect_err("blank write evidence should fail");
        assert_eq!(blank_write, "rust_write_evidence_ref is required");

        let blank_discover = materialize_cleanup_partial_artifact_write_observation(
            CleanupPartialArtifactWriteObservationRequest {
                artifact_class: "backup_artifact".to_string(),
                rust_write_evidence_ref: "write".to_string(),
                rust_discover_or_serve_evidence_ref: String::new(),
            },
        )
        .expect_err("blank discover evidence should fail");
        assert_eq!(
            blank_discover,
            "rust_discover_or_serve_evidence_ref is required"
        );
    }

    #[test]
    fn materializes_partial_artifact_write_matrix_without_cleanup_or_storage_handoff_claim() {
        let matrix = materialize_cleanup_partial_artifact_write_matrix(
            CleanupPartialArtifactWriteMatrixRequest {
                artifact_observations: required_artifact_classes()
                    .into_iter()
                    .map(partial_observation_request)
                    .collect(),
            },
        )
        .expect("complete partial artifact matrix should materialize");

        assert!(matrix.rust_write_matrix_ready);
        assert!(matrix.missing_artifact_classes.is_empty());
        assert_eq!(
            matrix.required_artifact_classes,
            vec![
                "backup_artifact",
                "export_artifact",
                "restore_artifact",
                "upload_media_generated_image"
            ]
        );
        assert_eq!(matrix.partial_observations.len(), 4);
        assert_eq!(matrix.artifact_class_evidence.len(), 4);
        assert!(
            matrix
                .artifact_class_evidence
                .iter()
                .all(|status| status.rust_write_ready
                    && status.rust_discover_or_serve_ready
                    && !status.old_owner_stop_writing_ready
                    && !status.old_cleanup_path_disabled_ready
                    && !status.rollback_discoverability_after_real_handoff_ready
                    && !status.external_storage_signoff_ready
                    && !status.artifact_class_cleanup_handoff_ready)
        );
        assert!(!matrix.old_owner_stop_writing_ready);
        assert!(!matrix.old_cleanup_path_disabled_ready);
        assert!(!matrix.rollback_discoverability_after_real_handoff_ready);
        assert!(!matrix.external_storage_signoff_ready);
        assert!(!matrix.cleanup_handoff_ready);
        assert!(!matrix.storage_artifact_handoff_ready);
        assert_eq!(
            matrix.missing_cleanup_primitives,
            vec![
                "new_owner_writes_every_artifact_class",
                "old_owner_stops_creating_new_artifacts",
                "old_cleanup_path_disabled",
                "rollback_discoverability_after_real_handoff",
                "external_storage_signoff_verdict",
            ]
        );
        assert!(matrix.owner_boundary.contains("Python cleanup authority"));
        assert_eq!(
            matrix.stop_line,
            CLEANUP_PARTIAL_ARTIFACT_WRITE_MATRIX_STOP_LINE
        );
        assert!(matrix.stop_line.contains("old-owner stop-writing"));
        assert!(matrix.stop_line.contains("old-cleaner disablement"));
        assert!(
            matrix
                .stop_line
                .contains("rollback discoverability after a real handoff")
        );
        assert!(matrix.stop_line.contains("external sign-off"));
        assert!(matrix.stop_line.contains("storage/artifact handoff"));
        assert!(matrix.stop_line.contains("Python retirement"));

        let decision = evaluate_cleanup_handoff_evidence(CleanupHandoffEvidenceInput {
            domain: "cleanup_authority".to_string(),
            artifact_write_observations: matrix
                .partial_observations
                .into_iter()
                .map(|partial| partial.observation)
                .collect(),
            old_cleanup_path_disabled_observations: Vec::new(),
            old_cleanup_path_disabled_evidence_ref: String::new(),
            rollback_discoverability_after_real_handoff:
                CleanupRollbackDiscoverabilityObservation {
                    python_rollback_list_evidence_ref: String::new(),
                    python_rollback_read_or_serve_evidence_ref: String::new(),
                    no_duplicate_deletion_or_orphan_evidence_ref: String::new(),
                    same_artifacts_checked: false,
                    artifact_class_observations: Vec::new(),
                },
            external_storage_signoff_verdict: CleanupExternalStorageSignoffVerdict {
                approved: false,
                approver_ref: String::new(),
                evidence_ref: String::new(),
            },
        });

        assert!(!decision.cleanup_handoff_evidence_ready);
        assert!(
            decision
                .missing_evidence
                .contains(&"old owner stop-writing proof for every artifact class is missing")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"old cleanup path disablement proof is missing")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"rollback discoverability after real handoff proof is missing")
        );
        assert!(
            decision
                .missing_evidence
                .contains(&"external storage sign-off verdict is missing")
        );
    }

    #[test]
    fn partial_artifact_write_matrix_reports_missing_required_classes_as_not_ready() {
        let matrix = materialize_cleanup_partial_artifact_write_matrix(
            CleanupPartialArtifactWriteMatrixRequest {
                artifact_observations: vec![
                    partial_observation_request("backup_artifact"),
                    partial_observation_request("export_artifact"),
                    partial_observation_request("restore_artifact"),
                ],
            },
        )
        .expect("incomplete matrix should materialize as not ready");

        assert!(!matrix.rust_write_matrix_ready);
        assert_eq!(
            matrix.missing_artifact_classes,
            vec!["upload_media_generated_image"]
        );
        let upload_status = matrix
            .artifact_class_evidence
            .iter()
            .find(|status| status.artifact_class == "upload_media_generated_image")
            .expect("upload/generated-image status should be present");
        assert!(!upload_status.rust_write_ready);
        assert!(!upload_status.rust_discover_or_serve_ready);
        assert!(!upload_status.artifact_class_cleanup_handoff_ready);
        assert!(!matrix.cleanup_handoff_ready);
        assert!(!matrix.storage_artifact_handoff_ready);
    }

    #[test]
    fn materializes_partial_artifact_write_matrix_from_existing_partial_observations() {
        let partial_observations = required_artifact_classes()
            .into_iter()
            .map(|artifact_class| {
                materialize_cleanup_partial_artifact_write_observation(partial_observation_request(
                    artifact_class,
                ))
                .expect("partial cleanup observation should materialize")
            })
            .collect();

        let matrix = materialize_cleanup_partial_artifact_write_matrix_from_observations(
            partial_observations,
        )
        .expect("complete existing partial observations should aggregate");

        assert!(matrix.rust_write_matrix_ready);
        assert!(matrix.missing_artifact_classes.is_empty());
        assert_eq!(matrix.partial_observations.len(), 4);
        assert!(!matrix.old_owner_stop_writing_ready);
        assert!(!matrix.old_cleanup_path_disabled_ready);
        assert!(!matrix.rollback_discoverability_after_real_handoff_ready);
        assert!(!matrix.external_storage_signoff_ready);
        assert!(!matrix.cleanup_handoff_ready);
        assert!(!matrix.storage_artifact_handoff_ready);
        assert!(
            matrix
                .artifact_class_evidence
                .iter()
                .all(|status| !status.artifact_class_cleanup_handoff_ready)
        );
        assert_eq!(
            matrix.stop_line,
            CLEANUP_PARTIAL_ARTIFACT_WRITE_MATRIX_STOP_LINE
        );
    }

    #[test]
    fn partial_artifact_write_matrix_from_existing_observations_rejects_handoff_smuggling() {
        let mut stop_writing_claim = materialize_cleanup_partial_artifact_write_observation(
            partial_observation_request("backup_artifact"),
        )
        .expect("partial cleanup observation should materialize");
        stop_writing_claim
            .observation
            .old_owner_stop_writing_evidence_ref =
            "Python owner stopped writing backup artifacts".to_string();
        let error = materialize_cleanup_partial_artifact_write_matrix_from_observations(vec![
            stop_writing_claim,
        ])
        .expect_err("old-owner stop-writing evidence should not enter the partial matrix");
        assert_eq!(
            error,
            "partial observation must not include old-owner stop-writing proof"
        );

        let mut cleanup_handoff_claim = materialize_cleanup_partial_artifact_write_observation(
            partial_observation_request("export_artifact"),
        )
        .expect("partial cleanup observation should materialize");
        cleanup_handoff_claim.cleanup_handoff_ready = true;
        let error = materialize_cleanup_partial_artifact_write_matrix_from_observations(vec![
            cleanup_handoff_claim,
        ])
        .expect_err("cleanup handoff readiness should not enter the partial matrix");
        assert_eq!(
            error,
            "partial observation must not claim cleanup handoff readiness"
        );

        let mut overclaiming_owner_boundary =
            materialize_cleanup_partial_artifact_write_observation(partial_observation_request(
                "backup_artifact",
            ))
            .expect("partial cleanup observation should materialize");
        overclaiming_owner_boundary.owner_boundary =
            "Rust owns cleanup handoff for backup artifacts".to_string();
        let error = materialize_cleanup_partial_artifact_write_matrix_from_observations(vec![
            overclaiming_owner_boundary,
        ])
        .expect_err("partial owner-boundary overclaim should not enter the matrix");
        assert_eq!(
            error,
            "partial observation owner_boundary must match cleanup partial observation boundary"
        );

        let mut stale_stop_line = materialize_cleanup_partial_artifact_write_observation(
            partial_observation_request("restore_artifact"),
        )
        .expect("partial cleanup observation should materialize");
        stale_stop_line.stop_line = "stale stop line".to_string();
        let error = materialize_cleanup_partial_artifact_write_matrix_from_observations(vec![
            stale_stop_line,
        ])
        .expect_err("stale partial stop line should not enter the matrix");
        assert_eq!(
            error,
            "partial observation stop_line must match cleanup partial observation stop line"
        );
    }

    #[test]
    fn partial_artifact_write_matrix_rejects_duplicate_or_unknown_classes() {
        let duplicate = materialize_cleanup_partial_artifact_write_matrix(
            CleanupPartialArtifactWriteMatrixRequest {
                artifact_observations: vec![
                    partial_observation_request("backup_artifact"),
                    partial_observation_request("backup_artifact"),
                ],
            },
        )
        .expect_err("duplicate artifact class should fail");
        assert_eq!(
            duplicate,
            "artifact_class must be unique in cleanup partial artifact write matrix"
        );

        let unknown = materialize_cleanup_partial_artifact_write_matrix(
            CleanupPartialArtifactWriteMatrixRequest {
                artifact_observations: vec![partial_observation_request("unknown")],
            },
        )
        .expect_err("unknown artifact class should fail");
        assert_eq!(
            unknown,
            "artifact_class must be a required cleanup artifact class"
        );
    }

    #[test]
    fn cleanup_handoff_evidence_tracks_export_write_and_rollback_without_cleanup_claim() {
        let input = CleanupHandoffEvidenceInput {
            domain: "cleanup_authority".to_string(),
            artifact_write_observations: vec![
                artifact_observation("backup_artifact"),
                artifact_observation("export_artifact"),
            ],
            old_cleanup_path_disabled_observations: vec![old_cleanup_disablement_observation(
                "backup_artifact",
            )],
            old_cleanup_path_disabled_evidence_ref: String::new(),
            rollback_discoverability_after_real_handoff:
                CleanupRollbackDiscoverabilityObservation {
                    python_rollback_list_evidence_ref: String::new(),
                    python_rollback_read_or_serve_evidence_ref: String::new(),
                    no_duplicate_deletion_or_orphan_evidence_ref: String::new(),
                    same_artifacts_checked: false,
                    artifact_class_observations: Vec::new(),
                },
            external_storage_signoff_verdict: CleanupExternalStorageSignoffVerdict {
                approved: false,
                approver_ref: String::new(),
                evidence_ref: String::new(),
            },
        };

        let decision = evaluate_cleanup_handoff_evidence(input);

        assert!(!decision.cleanup_handoff_evidence_ready);
        let export_status = decision
            .artifact_class_evidence
            .iter()
            .find(|status| status.artifact_class == "export_artifact")
            .expect("export status should be present");
        assert!(export_status.rust_write_ready);
        assert!(export_status.rust_discover_or_serve_ready);
        assert!(export_status.old_owner_stop_writing_ready);
        assert!(!export_status.old_cleanup_path_disabled_ready);
        assert!(!export_status.no_duplicate_deletion_or_orphan_ready);
        assert!(!export_status.artifact_class_cleanup_handoff_ready);
        assert!(
            decision
                .missing_evidence
                .contains(&"old cleanup path disablement proof is missing")
        );
    }

    #[test]
    fn cleanup_handoff_evidence_rejects_aggregate_cleanup_disablement_without_matrix() {
        let mut input = ready_input();
        input.old_cleanup_path_disabled_evidence_ref =
            "legacy aggregate old-cleaner disablement evidence".to_string();
        input.old_cleanup_path_disabled_observations.clear();

        let decision = evaluate_cleanup_handoff_evidence(input);

        assert!(!decision.cleanup_handoff_evidence_ready);
        assert!(
            decision
                .missing_evidence
                .contains(&"old cleanup path disablement proof is missing")
        );
    }

    #[test]
    fn cleanup_handoff_evidence_rejects_aggregate_rollback_without_class_matrix() {
        let mut input = ready_input();
        input
            .rollback_discoverability_after_real_handoff
            .artifact_class_observations
            .clear();

        let decision = evaluate_cleanup_handoff_evidence(input);

        assert!(!decision.cleanup_handoff_evidence_ready);
        assert!(
            decision
                .missing_evidence
                .contains(&"rollback discoverability after real handoff proof is missing")
        );
        assert!(decision.artifact_class_evidence.iter().all(|status| {
            !status.rollback_discoverability_after_real_handoff_ready
                && !status.artifact_class_cleanup_handoff_ready
        }));
    }

    #[test]
    fn cleanup_handoff_evidence_rejects_incomplete_rollback_class_matrix() {
        let mut input = ready_input();
        input
            .rollback_discoverability_after_real_handoff
            .artifact_class_observations
            .retain(|observation| observation.artifact_class != "upload_media_generated_image");

        let decision = evaluate_cleanup_handoff_evidence(input);

        assert!(!decision.cleanup_handoff_evidence_ready);
        assert!(
            decision
                .missing_evidence
                .contains(&"rollback discoverability after real handoff proof is missing")
        );
        let backup_status = decision
            .artifact_class_evidence
            .iter()
            .find(|status| status.artifact_class == "backup_artifact")
            .expect("backup status should be present");
        assert!(backup_status.rollback_discoverability_after_real_handoff_ready);
        let upload_status = decision
            .artifact_class_evidence
            .iter()
            .find(|status| status.artifact_class == "upload_media_generated_image")
            .expect("upload/generated-image status should be present");
        assert!(!upload_status.rollback_discoverability_after_real_handoff_ready);
        assert!(!upload_status.artifact_class_cleanup_handoff_ready);
    }

    #[test]
    fn cleanup_handoff_evidence_rejects_compatibility_only_rollback_class_observation() {
        let mut input = ready_input();
        input
            .rollback_discoverability_after_real_handoff
            .artifact_class_observations[0]
            .post_handoff_drill_evidence_ref
            .clear();

        let decision = evaluate_cleanup_handoff_evidence(input);

        assert!(!decision.cleanup_handoff_evidence_ready);
        assert!(
            decision
                .missing_evidence
                .contains(&"rollback discoverability after real handoff proof is missing")
        );
        let backup_status = decision
            .artifact_class_evidence
            .iter()
            .find(|status| status.artifact_class == "backup_artifact")
            .expect("backup status should be present");
        assert!(!backup_status.rollback_discoverability_after_real_handoff_ready);
        assert!(!backup_status.artifact_class_cleanup_handoff_ready);
    }

    #[test]
    fn cleanup_handoff_evidence_rejects_unknown_artifact_write_classes() {
        let mut input = ready_input();
        input
            .artifact_write_observations
            .push(artifact_observation("unexpected_artifact_class"));

        let decision = evaluate_cleanup_handoff_evidence(input);

        assert!(!decision.cleanup_handoff_evidence_ready);
        assert!(decision.missing_evidence.contains(
            &"artifact write evidence artifact classes must be required cleanup classes"
        ));
    }

    #[test]
    fn cleanup_handoff_evidence_rejects_duplicate_artifact_write_classes() {
        let mut input = ready_input();
        input
            .artifact_write_observations
            .push(artifact_observation("backup_artifact"));

        let decision = evaluate_cleanup_handoff_evidence(input);

        assert!(!decision.cleanup_handoff_evidence_ready);
        assert!(
            decision
                .missing_evidence
                .contains(&"artifact write evidence artifact classes must be unique")
        );
    }

    #[test]
    fn cleanup_handoff_evidence_rejects_unknown_old_cleanup_disablement_classes() {
        let mut input = ready_input();
        input
            .old_cleanup_path_disabled_observations
            .push(old_cleanup_disablement_observation(
                "unexpected_artifact_class",
            ));

        let decision = evaluate_cleanup_handoff_evidence(input);

        assert!(!decision.cleanup_handoff_evidence_ready);
        assert!(decision.missing_evidence.contains(
            &"old cleanup disablement artifact classes must be required cleanup classes"
        ));
    }

    #[test]
    fn cleanup_handoff_evidence_rejects_duplicate_old_cleanup_disablement_classes() {
        let mut input = ready_input();
        input
            .old_cleanup_path_disabled_observations
            .push(old_cleanup_disablement_observation("restore_artifact"));

        let decision = evaluate_cleanup_handoff_evidence(input);

        assert!(!decision.cleanup_handoff_evidence_ready);
        assert!(
            decision
                .missing_evidence
                .contains(&"old cleanup disablement artifact classes must be unique")
        );
    }

    #[test]
    fn cleanup_handoff_evidence_rejects_unknown_rollback_classes() {
        let mut input = ready_input();
        input
            .rollback_discoverability_after_real_handoff
            .artifact_class_observations
            .push(rollback_artifact_observation("unexpected_artifact_class"));

        let decision = evaluate_cleanup_handoff_evidence(input);

        assert!(!decision.cleanup_handoff_evidence_ready);
        assert!(decision.missing_evidence.contains(
            &"rollback discoverability artifact classes must be required cleanup classes"
        ));
    }

    #[test]
    fn cleanup_handoff_evidence_rejects_duplicate_rollback_classes() {
        let mut input = ready_input();
        input
            .rollback_discoverability_after_real_handoff
            .artifact_class_observations
            .push(rollback_artifact_observation("restore_artifact"));

        let decision = evaluate_cleanup_handoff_evidence(input);

        assert!(!decision.cleanup_handoff_evidence_ready);
        assert!(
            decision
                .missing_evidence
                .contains(&"rollback discoverability artifact classes must be unique")
        );
    }

    #[test]
    fn cleanup_handoff_evidence_allows_only_complete_cleanup_authority_packet() {
        let input = ready_input();
        let decision = evaluate_cleanup_handoff_evidence(input.clone());

        assert!(decision.cleanup_handoff_evidence_ready);
        assert!(decision.missing_evidence.is_empty());
        assert_eq!(
            decision.old_cleanup_path_disabled_evidence_ref,
            input.old_cleanup_path_disabled_evidence_ref
        );
        assert_eq!(
            decision.required_artifact_classes,
            vec![
                "backup_artifact",
                "export_artifact",
                "restore_artifact",
                "upload_media_generated_image"
            ]
        );
        assert_eq!(decision.artifact_class_evidence.len(), 4);
        assert!(
            decision
                .artifact_class_evidence
                .iter()
                .all(|status| status.artifact_class_cleanup_handoff_ready)
        );
        assert_eq!(decision.stop_line, CLEANUP_HANDOFF_EVIDENCE_STOP_LINE);
    }

    #[test]
    fn cleanup_handoff_evidence_rejects_wrong_domain() {
        let mut input = ready_input();
        input.domain = "backup_artifact".to_string();

        let decision = evaluate_cleanup_handoff_evidence(input);

        assert!(!decision.cleanup_handoff_evidence_ready);
        assert!(
            decision
                .missing_evidence
                .contains(&"domain must be cleanup_authority")
        );
    }

    #[test]
    fn stop_line_keeps_evidence_packet_non_handoff() {
        assert!(CLEANUP_HANDOFF_EVIDENCE_STOP_LINE.contains("Phase 3 decision evidence only"));
        assert!(CLEANUP_HANDOFF_EVIDENCE_STOP_LINE.contains("old-cleaner disablement"));
        assert!(
            CLEANUP_HANDOFF_EVIDENCE_STOP_LINE
                .contains("rollback discoverability after a real handoff")
        );
        assert!(CLEANUP_HANDOFF_EVIDENCE_STOP_LINE.contains("does not delete files"));
        assert!(CLEANUP_HANDOFF_EVIDENCE_STOP_LINE.contains("disable Python cleanup"));
        assert!(CLEANUP_HANDOFF_EVIDENCE_STOP_LINE.contains("complete storage/artifact handoff"));
        assert!(CLEANUP_HANDOFF_EVIDENCE_STOP_LINE.contains("retire Python"));
    }
}
