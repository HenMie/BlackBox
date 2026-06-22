use std::env;

use blackbox_api_shell::{
    CleanupArtifactClassPrerequisiteMatrixMaterializeRequest,
    CleanupArtifactClassPrerequisitePacketMaterializeRequest,
    CleanupArtifactWriteStopWritingObservationRequest, CleanupHandoffCurrentSummary,
    CleanupHandoffCurrentSummaryMaterializeRequest, CleanupOldCleanupDisablementObservationRequest,
    CleanupRollbackDiscoverabilityArtifactObservationRequest,
    materialize_cleanup_artifact_class_prerequisite_matrix_from_requests,
    materialize_cleanup_handoff_current_summary,
};

const REQUIRED_ARTIFACT_CLASSES: [&str; 4] = [
    "backup_artifact",
    "export_artifact",
    "restore_artifact",
    "upload_media_generated_image",
];

const DEFAULT_EVIDENCE_PREFIX: &str = "probe typed prerequisite evidence";

type DynError = Box<dyn std::error::Error + Send + Sync + 'static>;

#[derive(Debug, Clone, PartialEq, Eq)]
struct ProbeOptions {
    compact: bool,
    evidence_prefix: String,
    rollback_discoverability_after_real_handoff_ref: String,
    external_storage_signoff_verdict_ref: String,
    route_owner_manifest_storage_flip_ref: String,
    storage_migration_adr_approval_ref: String,
}

fn usage() -> &'static str {
    "usage:\n  cleanup_handoff_current_summary_probe [--compact] [--evidence-prefix <text>] [--rollback-discoverability-ref <ref>] [--external-storage-signoff-ref <ref>] [--route-owner-manifest-storage-flip-ref <ref>] [--storage-migration-adr-approval-ref <ref>]"
}

fn default_options() -> ProbeOptions {
    ProbeOptions {
        compact: false,
        evidence_prefix: DEFAULT_EVIDENCE_PREFIX.to_string(),
        rollback_discoverability_after_real_handoff_ref: String::new(),
        external_storage_signoff_verdict_ref: String::new(),
        route_owner_manifest_storage_flip_ref: String::new(),
        storage_migration_adr_approval_ref: String::new(),
    }
}

fn next_arg(args: &[String], idx: usize, flag: &str) -> Result<String, DynError> {
    args.get(idx + 1)
        .cloned()
        .ok_or_else(|| format!("missing value after {flag}\n{}", usage()).into())
}

fn parse_args(args: &[String]) -> Result<ProbeOptions, DynError> {
    let mut options = default_options();
    let mut idx = 0;
    while idx < args.len() {
        match args[idx].as_str() {
            "--compact" => {
                options.compact = true;
                idx += 1;
            }
            "--evidence-prefix" => {
                options.evidence_prefix = next_arg(args, idx, "--evidence-prefix")?;
                idx += 2;
            }
            "--rollback-discoverability-ref" => {
                options.rollback_discoverability_after_real_handoff_ref =
                    next_arg(args, idx, "--rollback-discoverability-ref")?;
                idx += 2;
            }
            "--external-storage-signoff-ref" => {
                options.external_storage_signoff_verdict_ref =
                    next_arg(args, idx, "--external-storage-signoff-ref")?;
                idx += 2;
            }
            "--route-owner-manifest-storage-flip-ref" => {
                options.route_owner_manifest_storage_flip_ref =
                    next_arg(args, idx, "--route-owner-manifest-storage-flip-ref")?;
                idx += 2;
            }
            "--storage-migration-adr-approval-ref" => {
                options.storage_migration_adr_approval_ref =
                    next_arg(args, idx, "--storage-migration-adr-approval-ref")?;
                idx += 2;
            }
            "-h" | "--help" => {
                println!("{}", usage());
                std::process::exit(0);
            }
            arg => return Err(format!("unexpected argument: {arg}\n{}", usage()).into()),
        }
    }

    if options.evidence_prefix.trim().is_empty() {
        return Err("--evidence-prefix must not be blank".into());
    }

    Ok(options)
}

fn prerequisite_packet_request(
    artifact_class: &str,
    evidence_prefix: &str,
) -> CleanupArtifactClassPrerequisitePacketMaterializeRequest {
    CleanupArtifactClassPrerequisitePacketMaterializeRequest {
        artifact_write_stop_writing: CleanupArtifactWriteStopWritingObservationRequest {
            artifact_class: artifact_class.to_string(),
            rust_write_evidence_ref: format!(
                "{evidence_prefix}: {artifact_class} Rust write evidence"
            ),
            rust_discover_or_serve_evidence_ref: format!(
                "{evidence_prefix}: {artifact_class} Rust discover/serve evidence"
            ),
            old_owner_stop_writing_evidence_ref: format!(
                "{evidence_prefix}: {artifact_class} old owner stop-writing evidence"
            ),
        },
        old_cleanup_disablement: CleanupOldCleanupDisablementObservationRequest {
            artifact_class: artifact_class.to_string(),
            old_cleanup_disabled_evidence_ref: format!(
                "{evidence_prefix}: {artifact_class} old-cleaner disablement evidence"
            ),
            no_duplicate_deletion_or_orphan_evidence_ref: format!(
                "{evidence_prefix}: {artifact_class} duplicate/orphan safety evidence"
            ),
        },
        rollback_discoverability: CleanupRollbackDiscoverabilityArtifactObservationRequest {
            artifact_class: artifact_class.to_string(),
            python_rollback_list_evidence_ref: format!(
                "{evidence_prefix}: {artifact_class} Python rollback list evidence"
            ),
            python_rollback_read_or_serve_evidence_ref: format!(
                "{evidence_prefix}: {artifact_class} Python rollback read/serve evidence"
            ),
            no_duplicate_deletion_or_orphan_evidence_ref: format!(
                "{evidence_prefix}: {artifact_class} rollback duplicate/orphan safety evidence"
            ),
            post_handoff_drill_evidence_ref: format!(
                "{evidence_prefix}: {artifact_class} post-handoff rollback drill evidence"
            ),
        },
    }
}

fn materialize_probe_summary(
    options: &ProbeOptions,
) -> Result<CleanupHandoffCurrentSummary, DynError> {
    let prerequisite_matrix = materialize_cleanup_artifact_class_prerequisite_matrix_from_requests(
        CleanupArtifactClassPrerequisiteMatrixMaterializeRequest {
            prerequisite_packets: REQUIRED_ARTIFACT_CLASSES
                .into_iter()
                .map(|artifact_class| {
                    prerequisite_packet_request(artifact_class, &options.evidence_prefix)
                })
                .collect(),
        },
    )?;

    Ok(materialize_cleanup_handoff_current_summary(
        CleanupHandoffCurrentSummaryMaterializeRequest {
            prerequisite_matrix,
            rollback_discoverability_after_real_handoff_ref: options
                .rollback_discoverability_after_real_handoff_ref
                .clone(),
            external_storage_signoff_verdict_ref: options
                .external_storage_signoff_verdict_ref
                .clone(),
            route_owner_manifest_storage_flip_ref: options
                .route_owner_manifest_storage_flip_ref
                .clone(),
            storage_migration_adr_approval_ref: options.storage_migration_adr_approval_ref.clone(),
        },
    )?)
}

fn materialize_probe_summary_json(options: &ProbeOptions) -> Result<String, DynError> {
    let summary = materialize_probe_summary(options)?;
    if options.compact {
        Ok(serde_json::to_string(&summary)?)
    } else {
        Ok(serde_json::to_string_pretty(&summary)?)
    }
}

fn main() -> Result<(), DynError> {
    let args: Vec<String> = env::args().skip(1).collect();
    let options = parse_args(&args)?;
    println!("{}", materialize_probe_summary_json(&options)?);
    Ok(())
}

#[cfg(test)]
mod tests {
    use serde_json::Value;

    use super::{default_options, materialize_probe_summary, materialize_probe_summary_json};

    #[test]
    fn probe_materializes_blocked_summary_without_live_handoff_claims() {
        let options = default_options();
        let summary = materialize_probe_summary(&options).expect("summary should materialize");

        assert_eq!(summary.artifact_class_evidence.len(), 4);
        assert!(summary.stop_line.all_artifact_classes_cleanup_handoff_ready);
        assert!(summary.stop_line.old_cleanup_path_disabled_ready);
        assert!(
            !summary
                .stop_line
                .rollback_discoverability_after_real_handoff_ready
        );
        assert!(!summary.stop_line.external_storage_signoff_verdict_ready);
        assert!(!summary.stop_line.cleanup_handoff_evidence_ready);
        assert!(!summary.stop_line.live_cleanup_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.broad_api_cutover_ready);
        assert!(!summary.stop_line.python_retirement_ready);
        assert!(
            summary
                .non_claims
                .contains(&"It does not prove live cleanup handoff.".to_string())
        );
        assert!(
            summary
                .non_claims
                .contains(&"It does not prove Python retirement.".to_string())
        );
        assert!(
            summary
                .materializer_stop_line
                .contains("does not execute cleanup")
        );
    }

    #[test]
    fn probe_marks_evidence_ready_only_when_all_refs_are_present() {
        let mut options = default_options();
        options.rollback_discoverability_after_real_handoff_ref =
            ".omx/artifacts/cleanup-rollback-discoverability-current/summary.json".to_string();
        options.external_storage_signoff_verdict_ref =
            ".omx/artifacts/external-storage-signoff-current/summary.json".to_string();
        options.route_owner_manifest_storage_flip_ref =
            ".omx/artifacts/restore-manifest-storage-flip-current/summary.json".to_string();
        options.storage_migration_adr_approval_ref =
            ".omx/artifacts/storage-migration-adr-approval-current/summary.json".to_string();

        let summary = materialize_probe_summary(&options).expect("summary should materialize");

        assert!(summary.stop_line.cleanup_handoff_evidence_ready);
        assert!(!summary.stop_line.live_cleanup_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.broad_api_cutover_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn probe_rejects_placeholder_dependency_refs() {
        let mut options = default_options();
        options.rollback_discoverability_after_real_handoff_ref =
            "post-handoff rollback discoverability packet".to_string();
        options.external_storage_signoff_verdict_ref =
            "approved external storage signoff verdict".to_string();
        options.route_owner_manifest_storage_flip_ref =
            ".omx/artifacts/restore-manifest-storage-flip-current/summary.json".to_string();
        options.storage_migration_adr_approval_ref = "storage migration ADR approval".to_string();

        let summary = materialize_probe_summary(&options).expect("summary should materialize");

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
    fn compact_probe_json_round_trips_to_current_summary() {
        let mut options = default_options();
        options.compact = true;

        let json = materialize_probe_summary_json(&options).expect("json should serialize");
        let summary: blackbox_api_shell::CleanupHandoffCurrentSummary =
            serde_json::from_str(&json).expect("summary json should parse");
        let value: Value = serde_json::from_str(&json).expect("json value should parse");

        assert_eq!(summary.artifact_class_evidence.len(), 4);
        assert_eq!(
            value["artifact_class_evidence"]["backup_artifact"]["rust_write_ready"],
            true
        );
        assert_eq!(value["stop_line"]["cleanup_handoff_evidence_ready"], false);
        assert_eq!(value["stop_line"]["live_cleanup_handoff_ready"], false);
        assert_eq!(value["stop_line"]["python_retirement_ready"], false);
    }
}
