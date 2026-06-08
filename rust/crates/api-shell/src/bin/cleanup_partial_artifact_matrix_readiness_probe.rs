use std::env;

use blackbox_api_shell::{
    CleanupPartialArtifactMatrixReadinessMaterializeRequest,
    CleanupPartialArtifactMatrixReadinessSummary, current_cleanup_partial_artifact_evidence_matrix,
    materialize_cleanup_partial_artifact_matrix_readiness_summary,
};

type DynError = Box<dyn std::error::Error + Send + Sync + 'static>;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
struct ProbeOptions {
    compact: bool,
    bind_matrix: bool,
    bind_refs: bool,
}

fn usage() -> &'static str {
    "usage:\n  cleanup_partial_artifact_matrix_readiness_probe [--compact] [--bind-matrix] [--bind-refs]"
}

fn parse_args(args: &[String]) -> Result<ProbeOptions, DynError> {
    let mut options = ProbeOptions {
        compact: false,
        bind_matrix: false,
        bind_refs: false,
    };
    for arg in args {
        match arg.as_str() {
            "--compact" => options.compact = true,
            "--bind-matrix" => options.bind_matrix = true,
            "--bind-refs" => options.bind_refs = true,
            "-h" | "--help" => {
                println!("{}", usage());
                std::process::exit(0);
            }
            _ => return Err(format!("unexpected argument: {arg}\n{}", usage()).into()),
        }
    }
    Ok(options)
}

fn materialize_probe_summary(
    options: ProbeOptions,
) -> Result<CleanupPartialArtifactMatrixReadinessSummary, DynError> {
    Ok(
        materialize_cleanup_partial_artifact_matrix_readiness_summary(
            CleanupPartialArtifactMatrixReadinessMaterializeRequest {
                partial_matrix: if options.bind_matrix {
                    Some(current_cleanup_partial_artifact_evidence_matrix()?)
                } else {
                    None
                },
                backup_export_archive_readiness_ref: options
                    .bind_refs
                    .then_some(
                        ".omx/artifacts/backup-export-archive-storage-readiness/summary.json"
                            .to_string(),
                    )
                    .unwrap_or_default(),
                restore_artifact_readiness_ref: options
                    .bind_refs
                    .then_some(".omx/artifacts/restore-artifact-readiness/summary.json".to_string())
                    .unwrap_or_default(),
                media_generated_image_storage_readiness_ref: options
                    .bind_refs
                    .then_some(
                        ".omx/artifacts/media-generated-image-storage-readiness/summary.json"
                            .to_string(),
                    )
                    .unwrap_or_default(),
                cleanup_missing_primitives_ref: options
                    .bind_refs
                    .then_some(
                        ".omx/artifacts/cleanup-missing-primitives-readiness/summary.json"
                            .to_string(),
                    )
                    .unwrap_or_default(),
                cleanup_handoff_current_ref: options
                    .bind_refs
                    .then_some(".omx/artifacts/cleanup-handoff-current/summary.json".to_string())
                    .unwrap_or_default(),
                storage_artifact_blocker_ref: options
                    .bind_refs
                    .then_some(".omx/artifacts/storage-artifact-blocker/summary.json".to_string())
                    .unwrap_or_default(),
            },
        ),
    )
}

fn materialize_probe_summary_json(options: ProbeOptions) -> Result<String, DynError> {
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
    println!("{}", materialize_probe_summary_json(options)?);
    Ok(())
}

#[cfg(test)]
mod tests {
    use serde_json::Value;

    use super::{ProbeOptions, materialize_probe_summary, materialize_probe_summary_json};

    #[test]
    fn probe_materializes_unbound_matrix_without_handoff_claims() {
        let summary = materialize_probe_summary(ProbeOptions {
            compact: false,
            bind_matrix: false,
            bind_refs: false,
        })
        .expect("summary should materialize");

        assert_eq!(
            summary.summary_kind,
            "cleanup_partial_artifact_matrix_readiness"
        );
        assert!(!summary.checks.partial_matrix_present);
        assert!(!summary.checks.all_artifact_classes_write_discover_ready);
        assert!(summary.checks.old_owner_stop_writing_still_open);
        assert!(summary.checks.cleanup_handoff_still_blocked);
        assert!(summary.checks.storage_artifact_handoff_still_blocked);
        assert!(
            !summary
                .stop_line
                .cleanup_partial_artifact_matrix_packet_ready
        );
        assert!(!summary.stop_line.cleanup_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn bound_matrix_and_refs_make_packet_ready_but_keep_handoff_false() {
        let summary = materialize_probe_summary(ProbeOptions {
            compact: false,
            bind_matrix: true,
            bind_refs: true,
        })
        .expect("summary should materialize");

        assert!(summary.checks.partial_matrix_present);
        assert!(summary.checks.required_artifact_classes_complete);
        assert!(summary.checks.all_artifact_classes_write_discover_ready);
        assert!(summary.checks.required_missing_primitives_preserved);
        assert!(
            summary
                .stop_line
                .cleanup_partial_artifact_matrix_packet_ready
        );
        assert!(summary.stop_line.all_artifact_classes_write_discover_ready);
        assert!(!summary.stop_line.old_owner_stop_writing_ready);
        assert!(!summary.stop_line.old_python_cleanup_disabled_ready);
        assert!(
            !summary
                .stop_line
                .rollback_discoverability_after_real_handoff_ready
        );
        assert!(!summary.stop_line.external_storage_signoff_verdict_ready);
        assert!(!summary.stop_line.cleanup_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.route_owner_manifest_storage_flip_ready);
        assert!(!summary.stop_line.broad_public_api_cutover_ready);
        assert!(!summary.stop_line.phase5_decommission_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn compact_probe_json_round_trips_and_preserves_false_gates() {
        let json = materialize_probe_summary_json(ProbeOptions {
            compact: true,
            bind_matrix: true,
            bind_refs: true,
        })
        .expect("json should serialize");
        let value: Value = serde_json::from_str(&json).expect("json should parse");

        assert_eq!(
            value["summary_kind"],
            "cleanup_partial_artifact_matrix_readiness"
        );
        assert_eq!(
            value["stop_line"]["cleanup_partial_artifact_matrix_packet_ready"],
            true
        );
        assert_eq!(value["stop_line"]["cleanup_handoff_ready"], false);
        assert_eq!(value["stop_line"]["storage_artifact_handoff_ready"], false);
        assert_eq!(value["stop_line"]["python_retirement_ready"], false);
    }
}
