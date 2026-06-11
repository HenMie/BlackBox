use serde::{Deserialize, Serialize};

use crate::{
    BACKUP_ARTIFACT_CLEANUP_EVIDENCE_STOP_LINE, BackupArtifactCleanupEvidenceContract,
    BackupArtifactCleanupEvidenceRequest, BackupListFileContract,
    EXPORT_ARTIFACT_CLEANUP_EVIDENCE_STOP_LINE, ExportArtifactCleanupEvidenceContract,
    ExportArtifactCleanupEvidenceRequest, ExportHistoryJobContract,
    materialize_backup_artifact_cleanup_evidence, materialize_export_artifact_cleanup_evidence,
    restore_archive::restore_artifact_summary_ref_shape_ready,
};

pub const BACKUP_EXPORT_ARCHIVE_STORAGE_READINESS_STOP_LINE: &str = "Backup/export archive storage readiness is Rust materialized archive evidence only: it binds current backup_artifact and export_artifact write/discover cleanup-evidence contracts plus route/catalog/download/cleanup refs, but it does not prove old Python stop-writing, old cleaner disablement, cleanup handoff, storage/artifact handoff, route-owner manifest storage flip, external storage sign-off, rollback discoverability after real handoff, broad /api cutover, Phase 5 decommission, or Python retirement.";

const REQUIRED_ARCHIVE_DOMAINS: [&str; 2] = ["backup_artifact", "export_artifact"];

const BACKUP_EXPORT_ARCHIVE_STORAGE_NON_CLAIMS: [&str; 10] = [
    "It does not prove backup/export storage-artifact ownership handoff.",
    "It does not prove old Python backup/export writer stop-writing.",
    "It does not prove old Python cleanup disablement.",
    "It does not prove cleanup handoff.",
    "It does not prove route-owner manifest storage flip.",
    "It does not prove external storage approval or sign-off.",
    "It does not prove rollback discoverability after real handoff.",
    "It does not prove broad public /api cutover.",
    "It does not prove Phase 5 decommission.",
    "It does not prove Python retirement.",
];

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct BackupExportArchiveStorageReadinessMaterializeRequest {
    #[serde(default)]
    pub backup_artifact_evidence: Option<BackupArtifactCleanupEvidenceContract>,
    #[serde(default)]
    pub export_artifact_evidence: Option<ExportArtifactCleanupEvidenceContract>,
    #[serde(default)]
    pub backup_list_lookup_ref: String,
    #[serde(default)]
    pub backup_start_ref: String,
    #[serde(default)]
    pub export_start_ref: String,
    #[serde(default)]
    pub export_history_ref: String,
    #[serde(default)]
    pub export_download_ref: String,
    #[serde(default)]
    pub cleanup_handoff_current_ref: String,
    #[serde(default)]
    pub storage_artifact_handoff_current_ref: String,
    #[serde(default)]
    pub storage_artifact_blocker_ref: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BackupExportArchiveStorageReadinessChecks {
    pub backup_artifact_evidence_ready: bool,
    pub export_artifact_evidence_ready: bool,
    pub archive_route_catalog_refs_bound: bool,
    pub cleanup_and_storage_blocker_refs_bound: bool,
    pub old_owner_stop_writing_still_open: bool,
    pub cleanup_handoff_still_blocked: bool,
    pub storage_artifact_handoff_still_blocked: bool,
    pub nonclaims_preserved: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BackupExportArchiveStorageReadinessStopLine {
    pub backup_export_archive_storage_readiness_truth_ready: bool,
    pub backup_export_archive_storage_packet_ready: bool,
    pub backup_artifact_write_discover_ready: bool,
    pub export_artifact_write_discover_ready: bool,
    pub old_python_backup_export_stop_writing_ready: bool,
    pub old_python_cleanup_disabled_ready: bool,
    pub cleanup_handoff_ready: bool,
    pub storage_artifact_handoff_ready: bool,
    pub route_owner_manifest_storage_flip_ready: bool,
    pub external_storage_signoff_verdict_ready: bool,
    pub rollback_discoverability_after_real_handoff_ready: bool,
    pub broad_public_api_cutover_ready: bool,
    pub phase5_decommission_ready: bool,
    pub python_retirement_ready: bool,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct BackupExportArchiveStorageReadinessSummary {
    pub summary_kind: String,
    pub backup_artifact_evidence: Option<BackupArtifactCleanupEvidenceContract>,
    pub export_artifact_evidence: Option<ExportArtifactCleanupEvidenceContract>,
    pub required_archive_domains: Vec<String>,
    pub checks: BackupExportArchiveStorageReadinessChecks,
    pub non_claims: Vec<String>,
    pub stop_line: BackupExportArchiveStorageReadinessStopLine,
    pub owner_boundary: String,
    pub materializer_stop_line: String,
    pub conclusion: String,
}

pub fn backup_export_archive_storage_required_domains() -> Vec<String> {
    REQUIRED_ARCHIVE_DOMAINS
        .iter()
        .map(|domain| (*domain).to_string())
        .collect()
}

pub fn backup_export_archive_storage_non_claims() -> Vec<String> {
    BACKUP_EXPORT_ARCHIVE_STORAGE_NON_CLAIMS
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
    BACKUP_EXPORT_ARCHIVE_STORAGE_NON_CLAIMS
        .iter()
        .all(|required| non_claims.iter().any(|non_claim| non_claim == required))
}

fn partial_artifact_evidence_is_readiness_only(
    partial: &crate::CleanupPartialArtifactWriteObservationContract,
    artifact_class: &str,
) -> bool {
    partial.observation.artifact_class == artifact_class
        && has_material_evidence(&partial.observation.rust_write_evidence_ref)
        && has_material_evidence(&partial.observation.rust_discover_or_serve_evidence_ref)
        && partial
            .observation
            .old_owner_stop_writing_evidence_ref
            .is_empty()
        && partial.rust_write_ready
        && partial.rust_discover_or_serve_ready
        && !partial.old_owner_stop_writing_ready
        && !partial.cleanup_handoff_ready
}

fn reference_contains_all(reference: &str, expected_values: &[&str]) -> bool {
    expected_values
        .iter()
        .all(|expected| has_material_evidence(expected) && reference.contains(expected))
}

fn backup_artifact_refs_bind_identity(evidence: &BackupArtifactCleanupEvidenceContract) -> bool {
    let size_bytes = evidence.size_bytes.to_string();
    let write_ref = &evidence
        .partial_observation
        .observation
        .rust_write_evidence_ref;
    let discover_ref = &evidence
        .partial_observation
        .observation
        .rust_discover_or_serve_evidence_ref;

    reference_contains_all(write_ref, &[&evidence.filename, &size_bytes])
        && reference_contains_all(discover_ref, &[&evidence.filename])
}

fn export_artifact_refs_bind_identity(evidence: &ExportArtifactCleanupEvidenceContract) -> bool {
    let size_bytes = evidence.size_bytes.to_string();
    let write_ref = &evidence
        .partial_observation
        .observation
        .rust_write_evidence_ref;
    let discover_ref = &evidence
        .partial_observation
        .observation
        .rust_discover_or_serve_evidence_ref;

    reference_contains_all(
        write_ref,
        &[&evidence.job_id, &evidence.filename, &size_bytes],
    ) && reference_contains_all(discover_ref, &[&evidence.job_id, &evidence.filename])
}

fn backup_artifact_evidence_ready(
    evidence: Option<&BackupArtifactCleanupEvidenceContract>,
) -> bool {
    let Some(evidence) = evidence else {
        return false;
    };

    evidence.filename.ends_with(".tar.gz")
        && evidence.size_bytes > 0
        && evidence.rust_write_ready
        && evidence.rust_discover_or_serve_ready
        && !evidence.cleanup_handoff_ready
        && evidence.stop_line == BACKUP_ARTIFACT_CLEANUP_EVIDENCE_STOP_LINE
        && partial_artifact_evidence_is_readiness_only(
            &evidence.partial_observation,
            "backup_artifact",
        )
        && backup_artifact_refs_bind_identity(evidence)
}

fn export_artifact_evidence_ready(
    evidence: Option<&ExportArtifactCleanupEvidenceContract>,
) -> bool {
    let Some(evidence) = evidence else {
        return false;
    };

    evidence.filename.ends_with(".tar.gz")
        && evidence.size_bytes > 0
        && evidence.rust_write_ready
        && evidence.rust_discover_or_serve_ready
        && !evidence.cleanup_handoff_ready
        && evidence.stop_line == EXPORT_ARTIFACT_CLEANUP_EVIDENCE_STOP_LINE
        && partial_artifact_evidence_is_readiness_only(
            &evidence.partial_observation,
            "export_artifact",
        )
        && export_artifact_refs_bind_identity(evidence)
}

fn old_owner_stop_writing_still_open(
    backup: Option<&BackupArtifactCleanupEvidenceContract>,
    export: Option<&ExportArtifactCleanupEvidenceContract>,
) -> bool {
    let Some(backup) = backup else {
        return true;
    };
    let Some(export) = export else {
        return true;
    };

    !backup.partial_observation.old_owner_stop_writing_ready
        && !export.partial_observation.old_owner_stop_writing_ready
}

fn cleanup_handoff_still_blocked(
    backup: Option<&BackupArtifactCleanupEvidenceContract>,
    export: Option<&ExportArtifactCleanupEvidenceContract>,
) -> bool {
    let Some(backup) = backup else {
        return true;
    };
    let Some(export) = export else {
        return true;
    };

    !backup.cleanup_handoff_ready
        && !export.cleanup_handoff_ready
        && !backup.partial_observation.cleanup_handoff_ready
        && !export.partial_observation.cleanup_handoff_ready
}

pub fn current_backup_artifact_archive_evidence()
-> Result<BackupArtifactCleanupEvidenceContract, &'static str> {
    materialize_backup_artifact_cleanup_evidence(&BackupArtifactCleanupEvidenceRequest {
        backup: BackupListFileContract {
            filename: "2026-02-09.tar.gz".to_string(),
            size_bytes: 2_097_152,
        },
    })
}

pub fn current_export_artifact_archive_evidence()
-> Result<ExportArtifactCleanupEvidenceContract, &'static str> {
    materialize_export_artifact_cleanup_evidence(&ExportArtifactCleanupEvidenceRequest {
        export: ExportHistoryJobContract {
            job_id: "00000000-0000-0000-0000-000000000101".to_string(),
            status: "completed".to_string(),
            filename: Some("00000000-0000-0000-0000-000000000101.tar.gz".to_string()),
            size_bytes: Some(4096),
            created_at: "2026-02-09T12:00:00Z".to_string(),
            updated_at: "2026-02-09T12:05:00Z".to_string(),
            error_message: None,
            export_file_exists: true,
        },
    })
}

pub fn materialize_backup_export_archive_storage_readiness_summary(
    request: BackupExportArchiveStorageReadinessMaterializeRequest,
) -> BackupExportArchiveStorageReadinessSummary {
    let non_claims = backup_export_archive_storage_non_claims();
    let nonclaims_preserved = nonclaims_preserved(&non_claims);
    let backup = request.backup_artifact_evidence.as_ref();
    let export = request.export_artifact_evidence.as_ref();

    let backup_artifact_evidence_ready =
        backup_artifact_evidence_ready(backup) && nonclaims_preserved;
    let export_artifact_evidence_ready =
        export_artifact_evidence_ready(export) && nonclaims_preserved;
    let archive_route_catalog_refs_bound = has_material_evidence(&request.backup_list_lookup_ref)
        && has_material_evidence(&request.backup_start_ref)
        && has_material_evidence(&request.export_start_ref)
        && has_material_evidence(&request.export_history_ref)
        && has_material_evidence(&request.export_download_ref)
        && nonclaims_preserved;
    let cleanup_and_storage_blocker_refs_bound =
        restore_artifact_summary_ref_shape_ready(&request.cleanup_handoff_current_ref)
            && restore_artifact_summary_ref_shape_ready(
                &request.storage_artifact_handoff_current_ref,
            )
            && restore_artifact_summary_ref_shape_ready(&request.storage_artifact_blocker_ref)
            && nonclaims_preserved;
    let old_owner_stop_writing_still_open =
        old_owner_stop_writing_still_open(backup, export) && nonclaims_preserved;
    let cleanup_handoff_still_blocked =
        cleanup_handoff_still_blocked(backup, export) && nonclaims_preserved;
    let storage_artifact_handoff_still_blocked = cleanup_handoff_still_blocked
        && cleanup_and_storage_blocker_refs_bound
        && nonclaims_preserved;
    let backup_export_archive_storage_packet_ready = backup_artifact_evidence_ready
        && export_artifact_evidence_ready
        && archive_route_catalog_refs_bound
        && cleanup_and_storage_blocker_refs_bound
        && old_owner_stop_writing_still_open
        && cleanup_handoff_still_blocked
        && storage_artifact_handoff_still_blocked
        && nonclaims_preserved;

    let conclusion = if backup_export_archive_storage_packet_ready {
        "Backup/export archive storage readiness is Rust-bound as archive evidence only: backup_artifact and export_artifact write/discover evidence plus route/catalog/download/cleanup refs are current, while old Python stop-writing, old cleaner disablement, cleanup handoff, storage/artifact handoff, route-owner manifest storage flip, external sign-off, rollback after real handoff, broad /api cutover, Phase 5 decommission, and Python retirement remain false."
    } else {
        "Backup/export archive storage readiness is pending current artifact evidence, route/catalog/download refs, cleanup/storage blocker refs, or non-claim preservation; no backup/export storage authority transfer is claimed."
    };

    BackupExportArchiveStorageReadinessSummary {
        summary_kind: "backup_export_archive_storage_readiness".to_string(),
        backup_artifact_evidence: request.backup_artifact_evidence,
        export_artifact_evidence: request.export_artifact_evidence,
        required_archive_domains: backup_export_archive_storage_required_domains(),
        checks: BackupExportArchiveStorageReadinessChecks {
            backup_artifact_evidence_ready,
            export_artifact_evidence_ready,
            archive_route_catalog_refs_bound,
            cleanup_and_storage_blocker_refs_bound,
            old_owner_stop_writing_still_open,
            cleanup_handoff_still_blocked,
            storage_artifact_handoff_still_blocked,
            nonclaims_preserved,
        },
        non_claims,
        stop_line: BackupExportArchiveStorageReadinessStopLine {
            backup_export_archive_storage_readiness_truth_ready: true,
            backup_export_archive_storage_packet_ready,
            backup_artifact_write_discover_ready: backup_artifact_evidence_ready,
            export_artifact_write_discover_ready: export_artifact_evidence_ready,
            old_python_backup_export_stop_writing_ready: false,
            old_python_cleanup_disabled_ready: false,
            cleanup_handoff_ready: false,
            storage_artifact_handoff_ready: false,
            route_owner_manifest_storage_flip_ready: false,
            external_storage_signoff_verdict_ready: false,
            rollback_discoverability_after_real_handoff_ready: false,
            broad_public_api_cutover_ready: false,
            phase5_decommission_ready: false,
            python_retirement_ready: false,
        },
        owner_boundary: "Backup/export archive storage readiness remains below old Python backup/export stop-writing, old cleanup disablement, cleanup handoff, storage/artifact handoff, route-owner manifest storage flip, external sign-off, broad /api, Phase 5 decommission, and Python retirement authority".to_string(),
        materializer_stop_line: BACKUP_EXPORT_ARCHIVE_STORAGE_READINESS_STOP_LINE.to_string(),
        conclusion: conclusion.to_string(),
    }
}

#[cfg(test)]
mod tests {
    use super::{
        BACKUP_EXPORT_ARCHIVE_STORAGE_READINESS_STOP_LINE,
        BackupExportArchiveStorageReadinessMaterializeRequest,
        current_backup_artifact_archive_evidence, current_export_artifact_archive_evidence,
        materialize_backup_export_archive_storage_readiness_summary,
    };

    fn current_request() -> BackupExportArchiveStorageReadinessMaterializeRequest {
        BackupExportArchiveStorageReadinessMaterializeRequest {
            backup_artifact_evidence: Some(
                current_backup_artifact_archive_evidence()
                    .expect("backup evidence should materialize"),
            ),
            export_artifact_evidence: Some(
                current_export_artifact_archive_evidence()
                    .expect("export evidence should materialize"),
            ),
            backup_list_lookup_ref: "rust/crates/api-shell/src/backup_list_lookup.rs".to_string(),
            backup_start_ref: "rust/crates/api-shell/src/async_job_backup_start.rs".to_string(),
            export_start_ref: "rust/crates/api-shell/src/async_job_export_start.rs".to_string(),
            export_history_ref: "rust/crates/api-shell/src/async_job_export_history.rs".to_string(),
            export_download_ref:
                "rust/crates/api-shell/src/async_job_export_download_missing_file.rs".to_string(),
            cleanup_handoff_current_ref: ".omx/artifacts/cleanup-handoff-current/summary.json"
                .to_string(),
            storage_artifact_handoff_current_ref:
                ".omx/artifacts/storage-artifact-handoff-current/summary.json".to_string(),
            storage_artifact_blocker_ref: ".omx/artifacts/storage-artifact-blocker/summary.json"
                .to_string(),
        }
    }

    #[test]
    fn materializes_current_archive_storage_readiness_without_handoff_claims() {
        let summary =
            materialize_backup_export_archive_storage_readiness_summary(current_request());

        assert_eq!(
            summary.summary_kind,
            "backup_export_archive_storage_readiness"
        );
        assert_eq!(summary.required_archive_domains.len(), 2);
        assert!(summary.checks.backup_artifact_evidence_ready);
        assert!(summary.checks.export_artifact_evidence_ready);
        assert!(summary.checks.archive_route_catalog_refs_bound);
        assert!(summary.checks.cleanup_and_storage_blocker_refs_bound);
        assert!(summary.checks.old_owner_stop_writing_still_open);
        assert!(summary.checks.cleanup_handoff_still_blocked);
        assert!(summary.checks.storage_artifact_handoff_still_blocked);
        assert!(summary.stop_line.backup_export_archive_storage_packet_ready);
        assert!(summary.stop_line.backup_artifact_write_discover_ready);
        assert!(summary.stop_line.export_artifact_write_discover_ready);
        assert!(
            !summary
                .stop_line
                .old_python_backup_export_stop_writing_ready
        );
        assert!(!summary.stop_line.old_python_cleanup_disabled_ready);
        assert!(!summary.stop_line.cleanup_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.route_owner_manifest_storage_flip_ready);
        assert!(!summary.stop_line.external_storage_signoff_verdict_ready);
        assert!(
            !summary
                .stop_line
                .rollback_discoverability_after_real_handoff_ready
        );
        assert!(!summary.stop_line.broad_public_api_cutover_ready);
        assert!(!summary.stop_line.phase5_decommission_ready);
        assert!(!summary.stop_line.python_retirement_ready);
        assert_eq!(
            summary.materializer_stop_line,
            BACKUP_EXPORT_ARCHIVE_STORAGE_READINESS_STOP_LINE
        );
        assert!(summary.conclusion.contains("archive evidence only"));
    }

    #[test]
    fn missing_refs_keep_packet_pending_without_handoff_claims() {
        let summary = materialize_backup_export_archive_storage_readiness_summary(
            BackupExportArchiveStorageReadinessMaterializeRequest {
                backup_artifact_evidence: Some(
                    current_backup_artifact_archive_evidence()
                        .expect("backup evidence should materialize"),
                ),
                export_artifact_evidence: Some(
                    current_export_artifact_archive_evidence()
                        .expect("export evidence should materialize"),
                ),
                backup_list_lookup_ref: String::new(),
                backup_start_ref: String::new(),
                export_start_ref: String::new(),
                export_history_ref: String::new(),
                export_download_ref: String::new(),
                cleanup_handoff_current_ref: String::new(),
                storage_artifact_handoff_current_ref: String::new(),
                storage_artifact_blocker_ref: String::new(),
            },
        );

        assert!(summary.checks.backup_artifact_evidence_ready);
        assert!(summary.checks.export_artifact_evidence_ready);
        assert!(!summary.checks.archive_route_catalog_refs_bound);
        assert!(!summary.checks.cleanup_and_storage_blocker_refs_bound);
        assert!(!summary.stop_line.backup_export_archive_storage_packet_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn rejects_drift_into_backup_export_handoff_claims() {
        let mut request = current_request();
        let backup = request
            .backup_artifact_evidence
            .as_mut()
            .expect("backup evidence should be present");
        backup.cleanup_handoff_ready = true;
        backup.partial_observation.cleanup_handoff_ready = true;
        backup.partial_observation.old_owner_stop_writing_ready = true;
        backup
            .partial_observation
            .observation
            .old_owner_stop_writing_evidence_ref = "python-stop-writing-proof".to_string();

        let summary = materialize_backup_export_archive_storage_readiness_summary(request);

        assert!(!summary.checks.backup_artifact_evidence_ready);
        assert!(!summary.checks.old_owner_stop_writing_still_open);
        assert!(!summary.checks.cleanup_handoff_still_blocked);
        assert!(!summary.stop_line.backup_export_archive_storage_packet_ready);
        assert!(!summary.stop_line.cleanup_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn rejects_export_archive_without_discoverability() {
        let mut request = current_request();
        let export = request
            .export_artifact_evidence
            .as_mut()
            .expect("export evidence should be present");
        export.rust_discover_or_serve_ready = false;
        export.partial_observation.rust_discover_or_serve_ready = false;

        let summary = materialize_backup_export_archive_storage_readiness_summary(request);

        assert!(summary.checks.backup_artifact_evidence_ready);
        assert!(!summary.checks.export_artifact_evidence_ready);
        assert!(!summary.stop_line.backup_export_archive_storage_packet_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn rejects_backup_archive_refs_without_matching_archive_identity() {
        let mut request = current_request();
        let backup = request
            .backup_artifact_evidence
            .as_mut()
            .expect("backup evidence should be present");
        backup
            .partial_observation
            .observation
            .rust_write_evidence_ref = "backup_archive:2026-02-08.tar.gz:2097152".to_string();
        backup
            .partial_observation
            .observation
            .rust_discover_or_serve_evidence_ref =
            "backup_list_visible:2026-02-08.tar.gz:2.0 MB".to_string();

        let summary = materialize_backup_export_archive_storage_readiness_summary(request);

        assert!(!summary.checks.backup_artifact_evidence_ready);
        assert!(summary.checks.export_artifact_evidence_ready);
        assert!(!summary.stop_line.backup_export_archive_storage_packet_ready);
        assert!(!summary.stop_line.backup_artifact_write_discover_ready);
        assert!(summary.stop_line.export_artifact_write_discover_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn rejects_export_archive_refs_without_matching_job_archive_identity() {
        let mut request = current_request();
        let export = request
            .export_artifact_evidence
            .as_mut()
            .expect("export evidence should be present");
        let other_archive = "other.tar.gz";
        export
            .partial_observation
            .observation
            .rust_write_evidence_ref = format!(
            "export_archive:{}:{}:{}",
            export.job_id, other_archive, export.size_bytes
        );
        export
            .partial_observation
            .observation
            .rust_discover_or_serve_evidence_ref =
            format!("export_download_ready:{}:{}", export.job_id, other_archive);

        let summary = materialize_backup_export_archive_storage_readiness_summary(request);

        assert!(summary.checks.backup_artifact_evidence_ready);
        assert!(!summary.checks.export_artifact_evidence_ready);
        assert!(!summary.stop_line.backup_export_archive_storage_packet_ready);
        assert!(summary.stop_line.backup_artifact_write_discover_ready);
        assert!(!summary.stop_line.export_artifact_write_discover_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn rejects_separator_only_archive_refs_as_hollow_evidence() {
        let mut request = current_request();
        let backup = request
            .backup_artifact_evidence
            .as_mut()
            .expect("backup evidence should be present");
        backup
            .partial_observation
            .observation
            .rust_write_evidence_ref = ":::/---".to_string();
        let export = request
            .export_artifact_evidence
            .as_mut()
            .expect("export evidence should be present");
        export
            .partial_observation
            .observation
            .rust_discover_or_serve_evidence_ref = "///---".to_string();
        request.backup_list_lookup_ref = "///".to_string();
        request.backup_start_ref = "::".to_string();
        request.export_start_ref = "---".to_string();
        request.export_history_ref = "   /  ".to_string();
        request.export_download_ref = "...".to_string();
        request.cleanup_handoff_current_ref = "---".to_string();
        request.storage_artifact_handoff_current_ref = "///".to_string();
        request.storage_artifact_blocker_ref = "   :   ".to_string();

        let summary = materialize_backup_export_archive_storage_readiness_summary(request);

        assert!(!summary.checks.backup_artifact_evidence_ready);
        assert!(!summary.checks.export_artifact_evidence_ready);
        assert!(!summary.checks.archive_route_catalog_refs_bound);
        assert!(!summary.checks.cleanup_and_storage_blocker_refs_bound);
        assert!(!summary.stop_line.backup_export_archive_storage_packet_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn rejects_docs_path_cleanup_storage_blocker_refs_as_archive_evidence() {
        let mut request = current_request();
        request.cleanup_handoff_current_ref =
            "docs/backend-rust/cleanup-handoff-current.md".to_string();
        request.storage_artifact_handoff_current_ref =
            "docs/backend-rust/storage-artifact-handoff-current.md".to_string();
        request.storage_artifact_blocker_ref =
            "docs/backend-rust/storage-artifact-blocker.md".to_string();

        let summary = materialize_backup_export_archive_storage_readiness_summary(request);

        assert!(summary.checks.backup_artifact_evidence_ready);
        assert!(summary.checks.export_artifact_evidence_ready);
        assert!(summary.checks.archive_route_catalog_refs_bound);
        assert!(!summary.checks.cleanup_and_storage_blocker_refs_bound);
        assert!(summary.checks.old_owner_stop_writing_still_open);
        assert!(summary.checks.cleanup_handoff_still_blocked);
        assert!(!summary.checks.storage_artifact_handoff_still_blocked);
        assert!(!summary.stop_line.backup_export_archive_storage_packet_ready);
        assert!(!summary.stop_line.cleanup_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }
}
