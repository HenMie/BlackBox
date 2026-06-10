use std::env;

use blackbox_api_shell::{
    RestoreSameEffectsQueuedRebuildJob, RestoreSameEffectsVisibilityPacket,
    RestoreSameEffectsVisibilityReadinessMaterializeRequest,
    RestoreSameEffectsVisibilityReadinessSummary,
    materialize_restore_same_effects_visibility_readiness_summary,
};

type DynError = Box<dyn std::error::Error + Send + Sync + 'static>;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
struct ProbeOptions {
    compact: bool,
    sample_visibility_packet: bool,
    official_image_proof: bool,
    execution_effects_packet_proof: bool,
}

fn usage() -> &'static str {
    "usage:\n  restore_same_effects_visibility_readiness_probe [--compact] [--sample-visibility-packet] [--official-image-proof] [--execution-effects-packet-proof]"
}

fn parse_args(args: &[String]) -> Result<ProbeOptions, DynError> {
    let mut options = ProbeOptions {
        compact: false,
        sample_visibility_packet: false,
        official_image_proof: false,
        execution_effects_packet_proof: false,
    };
    for arg in args {
        match arg.as_str() {
            "--compact" => options.compact = true,
            "--sample-visibility-packet" => options.sample_visibility_packet = true,
            "--official-image-proof" => options.official_image_proof = true,
            "--execution-effects-packet-proof" => options.execution_effects_packet_proof = true,
            "-h" | "--help" => {
                println!("{}", usage());
                std::process::exit(0);
            }
            _ => return Err(format!("unexpected argument: {arg}\n{}", usage()).into()),
        }
    }
    Ok(options)
}

fn sample_same_effects_visibility_packet() -> RestoreSameEffectsVisibilityPacket {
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
        python_rollback_route_target: "python-api route-specific restore-trigger rollback target"
            .to_string(),
        python_visible_upload_paths: vec!["uploads/live-restore-upload.txt".to_string()],
        fallback_reextraction_observed: false,
        orphan_upload_paths_observed: false,
    }
}

fn materialize_probe_summary(
    options: ProbeOptions,
) -> RestoreSameEffectsVisibilityReadinessSummary {
    materialize_restore_same_effects_visibility_readiness_summary(
        RestoreSameEffectsVisibilityReadinessMaterializeRequest {
            visibility_packet: options
                .sample_visibility_packet
                .then(sample_same_effects_visibility_packet),
            official_restore_worker_image_proof_ref: options
                .official_image_proof
                .then_some(
                    ".omx/artifacts/restore-execution-effects-live-packet-current/summary.json"
                        .to_string(),
                )
                .unwrap_or_default(),
            rust_restore_execution_effects_packet_ref: options
                .execution_effects_packet_proof
                .then_some(
                    ".omx/artifacts/restore-execution-effects-live-packet-current/summary.json"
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
    fn probe_materializes_visibility_pending_without_handoff_claims() {
        let summary = materialize_probe_summary(ProbeOptions {
            compact: false,
            sample_visibility_packet: false,
            official_image_proof: false,
            execution_effects_packet_proof: false,
        });

        assert_eq!(
            summary.summary_kind,
            "restore_same_effects_visibility_readiness"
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
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn sample_visibility_packet_requires_execution_effects_packet_proof() {
        let summary = materialize_probe_summary(ProbeOptions {
            compact: false,
            sample_visibility_packet: true,
            official_image_proof: true,
            execution_effects_packet_proof: false,
        });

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
    fn sample_visibility_packet_with_proofs_stays_below_handoff_and_retirement() {
        let summary = materialize_probe_summary(ProbeOptions {
            compact: false,
            sample_visibility_packet: true,
            official_image_proof: true,
            execution_effects_packet_proof: true,
        });

        assert!(
            summary
                .stop_line
                .same_effects_python_rollback_visibility_ready
        );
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
    }

    #[test]
    fn compact_probe_json_round_trips_and_preserves_false_handoff_gates() {
        let json = materialize_probe_summary_json(ProbeOptions {
            compact: true,
            sample_visibility_packet: false,
            official_image_proof: false,
            execution_effects_packet_proof: false,
        })
        .expect("json should serialize");
        let value: Value = serde_json::from_str(&json).expect("json should parse");

        assert_eq!(
            value["summary_kind"],
            "restore_same_effects_visibility_readiness"
        );
        assert_eq!(
            value["stop_line"]["same_effects_python_rollback_visibility_ready"],
            false
        );
        assert_eq!(value["stop_line"]["restore_runtime_handoff_ready"], false);
        assert_eq!(value["stop_line"]["storage_artifact_handoff_ready"], false);
        assert_eq!(value["stop_line"]["python_retirement_ready"], false);
    }
}
