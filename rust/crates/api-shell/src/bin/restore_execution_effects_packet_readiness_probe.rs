use std::env;

use blackbox_api_shell::{
    RestoreExecutionCloseoutResult, RestoreExecutionEffectsPacket,
    RestoreExecutionEffectsPacketReadinessMaterializeRequest,
    RestoreExecutionEffectsPacketReadinessSummary, RestoreExecutionQueuedRebuildJob,
    materialize_restore_execution_effects_packet_readiness_summary,
};

type DynError = Box<dyn std::error::Error + Send + Sync + 'static>;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
struct ProbeOptions {
    compact: bool,
    sample_packet: bool,
    official_image_proof: bool,
}

fn usage() -> &'static str {
    "usage:\n  restore_execution_effects_packet_readiness_probe [--compact] [--sample-packet] [--official-image-proof]"
}

fn parse_args(args: &[String]) -> Result<ProbeOptions, DynError> {
    let mut options = ProbeOptions {
        compact: false,
        sample_packet: false,
        official_image_proof: false,
    };
    for arg in args {
        match arg.as_str() {
            "--compact" => options.compact = true,
            "--sample-packet" => options.sample_packet = true,
            "--official-image-proof" => options.official_image_proof = true,
            "-h" | "--help" => {
                println!("{}", usage());
                std::process::exit(0);
            }
            _ => return Err(format!("unexpected argument: {arg}\n{}", usage()).into()),
        }
    }
    Ok(options)
}

fn sample_restore_execution_effects_packet() -> RestoreExecutionEffectsPacket {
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

fn materialize_probe_summary(
    options: ProbeOptions,
) -> RestoreExecutionEffectsPacketReadinessSummary {
    materialize_restore_execution_effects_packet_readiness_summary(
        RestoreExecutionEffectsPacketReadinessMaterializeRequest {
            execution_effects_packet: options
                .sample_packet
                .then(sample_restore_execution_effects_packet),
            official_restore_worker_image_proof_ref: options
                .official_image_proof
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
    fn probe_materializes_packet_pending_without_live_claims() {
        let summary = materialize_probe_summary(ProbeOptions {
            compact: false,
            sample_packet: false,
            official_image_proof: false,
        });

        assert_eq!(
            summary.summary_kind,
            "restore_execution_effects_packet_readiness"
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
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn sample_packet_requires_official_image_proof() {
        let summary = materialize_probe_summary(ProbeOptions {
            compact: false,
            sample_packet: true,
            official_image_proof: false,
        });

        assert!(summary.packet_checks.live_packet_field_shape_ready);
        assert!(!summary.stop_line.official_restore_worker_image_proof_ready);
        assert!(
            !summary
                .stop_line
                .rust_restore_execution_effects_packet_ready
        );
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
    }

    #[test]
    fn sample_packet_with_image_proof_stays_below_handoff_and_retirement() {
        let summary = materialize_probe_summary(ProbeOptions {
            compact: false,
            sample_packet: true,
            official_image_proof: true,
        });

        assert!(
            summary
                .stop_line
                .rust_restore_execution_effects_packet_ready
        );
        assert!(summary.stop_line.official_restore_worker_image_proof_ready);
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
            sample_packet: false,
            official_image_proof: false,
        })
        .expect("json should serialize");
        let value: Value = serde_json::from_str(&json).expect("json should parse");

        assert_eq!(
            value["summary_kind"],
            "restore_execution_effects_packet_readiness"
        );
        assert_eq!(
            value["stop_line"]["rust_restore_execution_effects_packet_ready"],
            false
        );
        assert_eq!(value["stop_line"]["restore_runtime_handoff_ready"], false);
        assert_eq!(value["stop_line"]["storage_artifact_handoff_ready"], false);
        assert_eq!(value["stop_line"]["python_retirement_ready"], false);
    }
}
