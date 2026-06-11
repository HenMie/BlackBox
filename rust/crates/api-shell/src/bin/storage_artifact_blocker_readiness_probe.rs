use std::env;

use blackbox_api_shell::{
    StorageArtifactBlockerReadinessMaterializeRequest, StorageArtifactBlockerReadinessSummary,
    StorageArtifactBlockerTruthPacket, materialize_storage_artifact_blocker_readiness_summary,
};

type DynError = Box<dyn std::error::Error + Send + Sync + 'static>;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
struct ProbeOptions {
    compact: bool,
    sample_blocker_packet: bool,
}

fn usage() -> &'static str {
    "usage:\n  storage_artifact_blocker_readiness_probe [--compact] [--sample-blocker-packet]"
}

fn parse_args(args: &[String]) -> Result<ProbeOptions, DynError> {
    let mut options = ProbeOptions {
        compact: false,
        sample_blocker_packet: false,
    };
    for arg in args {
        match arg.as_str() {
            "--compact" => options.compact = true,
            "--sample-blocker-packet" => options.sample_blocker_packet = true,
            "-h" | "--help" => {
                println!("{}", usage());
                std::process::exit(0);
            }
            _ => return Err(format!("unexpected argument: {arg}\n{}", usage()).into()),
        }
    }
    Ok(options)
}

fn sample_storage_artifact_blocker_truth_packet() -> StorageArtifactBlockerTruthPacket {
    StorageArtifactBlockerTruthPacket {
        phase5_blockers_ready: true,
        route_owner_manifest_ready: true,
        readme_ready: true,
        verification_evidence_ready: true,
        media_upload_delete_absence_ready: true,
        storage_artifact_handoff_current_ready: false,
        all_storage_domains_handoff_ready: false,
        handoff_dependency_chain_ready: false,
        rollback_discoverability_ready: false,
        storage_artifact_nonclaims_preserved: true,
        restore_artifact_partial_prerequisites_ready: true,
        rust_restore_execution_effects_packet_ready: true,
        same_effects_python_rollback_visibility_ready: true,
        no_dual_consumer_or_duplicate_closeout_after_rollback_ready: true,
        storage_artifact_handoff_still_blocked: true,
        restore_partial_prereq_nonclaims_preserved: true,
    }
}

fn materialize_probe_summary(options: ProbeOptions) -> StorageArtifactBlockerReadinessSummary {
    materialize_storage_artifact_blocker_readiness_summary(
        StorageArtifactBlockerReadinessMaterializeRequest {
            blocker_truth_packet: options
                .sample_blocker_packet
                .then(sample_storage_artifact_blocker_truth_packet),
            storage_artifact_blocker_audit_ref: options
                .sample_blocker_packet
                .then_some(
                    ".omx/artifacts/storage-artifact-after-repo-target-rust-probe-audit-20260608/summary.json"
                        .to_string(),
                )
                .unwrap_or_default(),
            storage_artifact_handoff_current_summary_ref: options
                .sample_blocker_packet
                .then_some(".omx/artifacts/storage-artifact-handoff-current/summary.json".to_string())
                .unwrap_or_default(),
            restore_artifact_partial_prerequisites_ref: options
                .sample_blocker_packet
                .then_some(
                    ".omx/artifacts/storage-artifact-handoff-matrix-current-restore-prereqs/storage-artifact-handoff-matrix-truth-summary.json"
                        .to_string(),
                )
                .unwrap_or_default(),
        },
    )
}

fn materialize_probe_summary_json(options: ProbeOptions) -> Result<String, DynError> {
    let summary = materialize_probe_summary(options);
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
    fn probe_materializes_pending_blocker_shape_without_handoff_claims() {
        let summary = materialize_probe_summary(ProbeOptions {
            compact: false,
            sample_blocker_packet: false,
        });

        assert_eq!(summary.summary_kind, "storage_artifact_blocker_readiness");
        assert!(
            summary
                .stop_line
                .storage_artifact_blocker_readiness_truth_ready
        );
        assert!(!summary.stop_line.storage_artifact_blocker_packet_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.cleanup_handoff_ready);
        assert!(!summary.stop_line.route_owner_manifest_storage_flip_ready);
        assert!(!summary.stop_line.storage_approval_verdict_ready);
        assert!(
            !summary
                .stop_line
                .rollback_discoverability_after_real_handoff_ready
        );
        assert!(!summary.stop_line.broad_public_api_cutover_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn sample_blocker_packet_stays_below_handoff_and_retirement() {
        let summary = materialize_probe_summary(ProbeOptions {
            compact: false,
            sample_blocker_packet: true,
        });

        assert!(summary.stop_line.storage_artifact_blocker_packet_ready);
        assert!(summary.stop_line.repo_facing_blocker_truth_ready);
        assert!(summary.stop_line.media_upload_delete_absence_ready);
        assert!(summary.stop_line.storage_artifact_handoff_still_blocked);
        assert!(
            summary
                .stop_line
                .restore_artifact_partial_prerequisites_ready
        );
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.cleanup_handoff_ready);
        assert!(!summary.stop_line.route_owner_manifest_storage_flip_ready);
        assert!(!summary.stop_line.storage_approval_verdict_ready);
        assert!(
            !summary
                .stop_line
                .rollback_discoverability_after_real_handoff_ready
        );
        assert!(!summary.stop_line.broad_public_api_cutover_ready);
        assert!(!summary.stop_line.python_retirement_ready);
        assert!(summary.conclusion.contains("blocker evidence only"));
    }

    #[test]
    fn compact_probe_json_round_trips_and_preserves_false_gates() {
        let json = materialize_probe_summary_json(ProbeOptions {
            compact: true,
            sample_blocker_packet: false,
        })
        .expect("json should serialize");
        let value: Value = serde_json::from_str(&json).expect("json should parse");

        assert_eq!(value["summary_kind"], "storage_artifact_blocker_readiness");
        assert_eq!(
            value["stop_line"]["storage_artifact_blocker_packet_ready"],
            false
        );
        assert_eq!(
            value["stop_line"]["media_upload_delete_absence_ready"],
            false
        );
        assert_eq!(value["stop_line"]["storage_artifact_handoff_ready"], false);
        assert_eq!(value["stop_line"]["cleanup_handoff_ready"], false);
        assert_eq!(
            value["stop_line"]["route_owner_manifest_storage_flip_ready"],
            false
        );
        assert_eq!(value["stop_line"]["python_retirement_ready"], false);
    }
}
