use std::env;

use blackbox_api_shell::{
    RestoreWorkerRepoTargetProbePacket, RestoreWorkerRepoTargetReadinessMaterializeRequest,
    RestoreWorkerRepoTargetReadinessSummary,
    materialize_restore_worker_repo_target_readiness_summary,
};

type DynError = Box<dyn std::error::Error + Send + Sync + 'static>;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
struct ProbeOptions {
    compact: bool,
    sample_probe_packet: bool,
    runtime_shape_ref: bool,
    build_probe_record_ref: bool,
}

fn usage() -> &'static str {
    "usage:\n  restore_worker_repo_target_readiness_probe [--compact] [--sample-probe-packet] [--runtime-shape-ref] [--build-probe-record-ref]"
}

fn parse_args(args: &[String]) -> Result<ProbeOptions, DynError> {
    let mut options = ProbeOptions {
        compact: false,
        sample_probe_packet: false,
        runtime_shape_ref: false,
        build_probe_record_ref: false,
    };
    for arg in args {
        match arg.as_str() {
            "--compact" => options.compact = true,
            "--sample-probe-packet" => options.sample_probe_packet = true,
            "--runtime-shape-ref" => options.runtime_shape_ref = true,
            "--build-probe-record-ref" => options.build_probe_record_ref = true,
            "-h" | "--help" => {
                println!("{}", usage());
                std::process::exit(0);
            }
            _ => return Err(format!("unexpected argument: {arg}\n{}", usage()).into()),
        }
    }
    Ok(options)
}

fn sample_repo_target_probe_packet() -> RestoreWorkerRepoTargetProbePacket {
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

fn materialize_probe_summary(options: ProbeOptions) -> RestoreWorkerRepoTargetReadinessSummary {
    materialize_restore_worker_repo_target_readiness_summary(
        RestoreWorkerRepoTargetReadinessMaterializeRequest {
            repo_target_probe_packet: options
                .sample_probe_packet
                .then(sample_repo_target_probe_packet),
            repo_target_runtime_shape_ref: options
                .runtime_shape_ref
                .then_some(
                    "Dockerfile/docker-compose/docker-entrypoint restore-worker target shape"
                        .to_string(),
                )
                .unwrap_or_default(),
            repo_target_build_probe_record_ref: options
                .build_probe_record_ref
                .then_some(
                    ".omx/artifacts/restore-worker-repo-target-live-probe/summary.json".to_string(),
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
    fn probe_materializes_repo_target_pending_without_handoff_claims() {
        let summary = materialize_probe_summary(ProbeOptions {
            compact: false,
            sample_probe_packet: false,
            runtime_shape_ref: false,
            build_probe_record_ref: false,
        });

        assert_eq!(summary.summary_kind, "restore_worker_repo_target_readiness");
        assert!(
            summary
                .stop_line
                .restore_worker_repo_target_probe_shape_ready
        );
        assert!(!summary.stop_line.official_restore_worker_image_proof_ready);
        assert!(!summary.stop_line.restore_runtime_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn sample_packet_requires_runtime_shape_and_build_probe_refs() {
        let summary = materialize_probe_summary(ProbeOptions {
            compact: false,
            sample_probe_packet: true,
            runtime_shape_ref: false,
            build_probe_record_ref: false,
        });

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
    fn sample_packet_with_refs_stays_below_handoff_and_retirement() {
        let summary = materialize_probe_summary(ProbeOptions {
            compact: false,
            sample_probe_packet: true,
            runtime_shape_ref: true,
            build_probe_record_ref: true,
        });

        assert!(summary.stop_line.official_restore_worker_image_proof_ready);
        assert!(summary.stop_line.repo_target_build_ready);
        assert!(summary.stop_line.repo_target_live_probe_ready);
        assert!(!summary.stop_line.restore_runtime_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.broad_public_api_cutover_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn compact_probe_json_round_trips_and_preserves_false_handoff_gates() {
        let json = materialize_probe_summary_json(ProbeOptions {
            compact: true,
            sample_probe_packet: false,
            runtime_shape_ref: false,
            build_probe_record_ref: false,
        })
        .expect("json should serialize");
        let value: Value = serde_json::from_str(&json).expect("json should parse");

        assert_eq!(
            value["summary_kind"],
            "restore_worker_repo_target_readiness"
        );
        assert_eq!(
            value["stop_line"]["official_restore_worker_image_proof_ready"],
            false
        );
        assert_eq!(value["stop_line"]["restore_runtime_handoff_ready"], false);
        assert_eq!(value["stop_line"]["storage_artifact_handoff_ready"], false);
        assert_eq!(value["stop_line"]["python_retirement_ready"], false);
    }
}
