use std::env;

use blackbox_api_shell::{
    RestoreNoDualCloseoutObservation, RestoreNoDualCloseoutReadinessMaterializeRequest,
    RestoreNoDualCloseoutReadinessSummary, materialize_restore_no_dual_closeout_readiness_summary,
};

type DynError = Box<dyn std::error::Error + Send + Sync + 'static>;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
struct ProbeOptions {
    compact: bool,
    sample_observation: bool,
    queue_no_dual_proof: bool,
    executor_handoff_proof: bool,
    same_effects_visibility_proof: bool,
}

fn usage() -> &'static str {
    "usage:\n  restore_no_dual_closeout_readiness_probe [--compact] [--sample-observation] [--queue-no-dual-proof] [--executor-handoff-proof] [--same-effects-visibility-proof]"
}

fn parse_args(args: &[String]) -> Result<ProbeOptions, DynError> {
    let mut options = ProbeOptions {
        compact: false,
        sample_observation: false,
        queue_no_dual_proof: false,
        executor_handoff_proof: false,
        same_effects_visibility_proof: false,
    };
    for arg in args {
        match arg.as_str() {
            "--compact" => options.compact = true,
            "--sample-observation" => options.sample_observation = true,
            "--queue-no-dual-proof" => options.queue_no_dual_proof = true,
            "--executor-handoff-proof" => options.executor_handoff_proof = true,
            "--same-effects-visibility-proof" => options.same_effects_visibility_proof = true,
            "-h" | "--help" => {
                println!("{}", usage());
                std::process::exit(0);
            }
            _ => return Err(format!("unexpected argument: {arg}\n{}", usage()).into()),
        }
    }
    Ok(options)
}

fn sample_no_dual_closeout_observation() -> RestoreNoDualCloseoutObservation {
    RestoreNoDualCloseoutObservation {
        user_id: "c056cac0-74f1-43d2-b199-7725d062d9d2".to_string(),
        job_id: "f927c118-664c-4abc-9c68-66e05a0676ee".to_string(),
        rollback_event_id: "restore-exact-route-local-rollback-20260602T154523Z".to_string(),
        rust_consumer_identity: "blackbox-rust-drill-blackbox-rust-restore-worker-1".to_string(),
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

fn materialize_probe_summary(options: ProbeOptions) -> RestoreNoDualCloseoutReadinessSummary {
    materialize_restore_no_dual_closeout_readiness_summary(
        RestoreNoDualCloseoutReadinessMaterializeRequest {
            observation: options
                .sample_observation
                .then(sample_no_dual_closeout_observation),
            queue_drain_no_dual_consumer_observation_ref: options
                .queue_no_dual_proof
                .then_some(
                    ".omx/artifacts/restore-handoff-runtime-probe-for-no-dual-current-fixed/summary.json"
                        .to_string(),
                )
                .unwrap_or_default(),
            restore_executor_live_handoff_ref: options
                .executor_handoff_proof
                .then_some(
                    ".omx/artifacts/restore-handoff-runtime-probe-for-no-dual-current-fixed/summary.json"
                        .to_string(),
                )
                .unwrap_or_default(),
            same_effects_visibility_packet_ref: options
                .same_effects_visibility_proof
                .then_some(
                    ".omx/artifacts/restore-same-effects-python-rollback-visibility-current/summary.json"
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
    fn probe_materializes_observation_pending_without_handoff_claims() {
        let summary = materialize_probe_summary(ProbeOptions {
            compact: false,
            sample_observation: false,
            queue_no_dual_proof: false,
            executor_handoff_proof: false,
            same_effects_visibility_proof: false,
        });

        assert_eq!(summary.summary_kind, "restore_no_dual_closeout_readiness");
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
        assert!(!summary.stop_line.restore_runtime_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn sample_observation_requires_executor_handoff_proof() {
        let summary = materialize_probe_summary(ProbeOptions {
            compact: false,
            sample_observation: true,
            queue_no_dual_proof: true,
            executor_handoff_proof: false,
            same_effects_visibility_proof: true,
        });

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
    fn sample_observation_with_proofs_stays_below_handoff_and_retirement() {
        let summary = materialize_probe_summary(ProbeOptions {
            compact: false,
            sample_observation: true,
            queue_no_dual_proof: true,
            executor_handoff_proof: true,
            same_effects_visibility_proof: true,
        });

        assert!(
            summary
                .stop_line
                .no_dual_consumer_or_duplicate_closeout_after_rollback_ready
        );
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
        assert!(!summary.stop_line.rollback_after_rust_restore_effects_ready);
        assert!(!summary.stop_line.restore_runtime_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.broad_public_api_cutover_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn compact_probe_json_round_trips_and_preserves_false_handoff_gates() {
        let json = materialize_probe_summary_json(ProbeOptions {
            compact: true,
            sample_observation: false,
            queue_no_dual_proof: false,
            executor_handoff_proof: false,
            same_effects_visibility_proof: false,
        })
        .expect("json should serialize");
        let value: Value = serde_json::from_str(&json).expect("json should parse");

        assert_eq!(value["summary_kind"], "restore_no_dual_closeout_readiness");
        assert_eq!(
            value["stop_line"]["no_dual_consumer_or_duplicate_closeout_after_rollback_ready"],
            false
        );
        assert_eq!(value["stop_line"]["restore_runtime_handoff_ready"], false);
        assert_eq!(value["stop_line"]["storage_artifact_handoff_ready"], false);
        assert_eq!(value["stop_line"]["python_retirement_ready"], false);
    }
}
