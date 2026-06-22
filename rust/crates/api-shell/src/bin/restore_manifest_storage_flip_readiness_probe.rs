use std::env;

use blackbox_api_shell::{
    RestoreManifestStorageFlipPacket, RestoreManifestStorageFlipPacketStopLine,
    RestoreManifestStorageFlipReadinessMaterializeRequest,
    RestoreManifestStorageFlipReadinessSummary,
    current_restore_manifest_storage_flip_dependency_rows,
    materialize_restore_manifest_storage_flip_readiness_summary,
};

type DynError = Box<dyn std::error::Error + Send + Sync + 'static>;

#[derive(Debug, Clone, PartialEq, Eq)]
struct ProbeOptions {
    compact: bool,
    sample_accepted_packet: bool,
    external_storage_signoff_for_restore_transfer_ref: String,
    rollback_after_rust_restore_effects_ref: String,
}

fn usage() -> &'static str {
    "usage:\n  restore_manifest_storage_flip_readiness_probe [--compact] [--sample-accepted-packet] [--external-storage-signoff-ref <ref>] [--rollback-after-rust-restore-effects-ref <ref>]"
}

fn next_arg(args: &[String], idx: usize, flag: &str) -> Result<String, DynError> {
    args.get(idx + 1)
        .cloned()
        .ok_or_else(|| format!("missing value after {flag}\n{}", usage()).into())
}

fn parse_args(args: &[String]) -> Result<ProbeOptions, DynError> {
    let mut options = ProbeOptions {
        compact: false,
        sample_accepted_packet: false,
        external_storage_signoff_for_restore_transfer_ref: String::new(),
        rollback_after_rust_restore_effects_ref: String::new(),
    };
    let mut idx = 0;
    while idx < args.len() {
        match args[idx].as_str() {
            "--compact" => {
                options.compact = true;
                idx += 1;
            }
            "--sample-accepted-packet" => {
                options.sample_accepted_packet = true;
                idx += 1;
            }
            "--external-storage-signoff-ref" => {
                options.external_storage_signoff_for_restore_transfer_ref =
                    next_arg(args, idx, "--external-storage-signoff-ref")?;
                idx += 2;
            }
            "--rollback-after-rust-restore-effects-ref" => {
                options.rollback_after_rust_restore_effects_ref =
                    next_arg(args, idx, "--rollback-after-rust-restore-effects-ref")?;
                idx += 2;
            }
            "-h" | "--help" => {
                println!("{}", usage());
                std::process::exit(0);
            }
            arg => return Err(format!("unexpected argument: {arg}\n{}", usage()).into()),
        }
    }
    Ok(options)
}

fn sample_restore_manifest_storage_flip_packet() -> RestoreManifestStorageFlipPacket {
    RestoreManifestStorageFlipPacket {
        route_family: "/api/v1/data restore/import".to_string(),
        traffic_owner: "Rust exact-match restore trigger; Python rollback target".to_string(),
        db_write_owner: "Rust after accepted restore/import closeout proof".to_string(),
        job_emitter_owner: "Rust restore-start AsyncJob emitter".to_string(),
        scheduler_owner: "not applicable".to_string(),
        storage_artifact_owner: "Rust".to_string(),
        rollback_target: "Python".to_string(),
        accepted_evidence_refs: vec![
            ".omx/artifacts/restore-execution-effects-live-packet-current/summary.json".to_string(),
            ".omx/artifacts/restore-same-effects-python-rollback-visibility-current/summary.json"
                .to_string(),
            ".omx/artifacts/restore-no-dual-closeout-after-rollback-current/summary.json"
                .to_string(),
            ".omx/artifacts/restore-external-storage-signoff-current/summary.json".to_string(),
            ".omx/artifacts/restore-after-effects-rollback-current/summary.json".to_string(),
        ],
        restore_execution_effects_packet_ref:
            ".omx/artifacts/restore-execution-effects-live-packet-current/summary.json".to_string(),
        same_effects_visibility_packet_ref:
            ".omx/artifacts/restore-same-effects-python-rollback-visibility-current/summary.json"
                .to_string(),
        no_dual_closeout_observation_ref:
            ".omx/artifacts/restore-no-dual-closeout-after-rollback-current/summary.json"
                .to_string(),
        accepted_upload_effect_paths: vec!["uploads/live-restore-upload.txt".to_string()],
        fallback_reextraction_observed: false,
        orphan_upload_paths_observed: false,
        approval_ref: ".omx/artifacts/restore-external-storage-signoff-current/summary.json"
            .to_string(),
        audit_command: "python3 scripts/audit_backend_rust_restore_manifest_storage_flip_truth.py"
            .to_string(),
        stop_line: RestoreManifestStorageFlipPacketStopLine {
            route_owner_manifest_restore_storage_flip_ready: true,
        },
    }
}

fn materialize_probe_summary(options: &ProbeOptions) -> RestoreManifestStorageFlipReadinessSummary {
    materialize_restore_manifest_storage_flip_readiness_summary(
        RestoreManifestStorageFlipReadinessMaterializeRequest {
            dependency_rows: current_restore_manifest_storage_flip_dependency_rows(),
            external_storage_signoff_for_restore_transfer_ref: options
                .external_storage_signoff_for_restore_transfer_ref
                .clone(),
            rollback_after_rust_restore_effects_ref: options
                .rollback_after_rust_restore_effects_ref
                .clone(),
            manifest_flip_packet: options
                .sample_accepted_packet
                .then(sample_restore_manifest_storage_flip_packet),
        },
    )
}

fn materialize_probe_summary_json(options: &ProbeOptions) -> Result<String, DynError> {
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
    println!("{}", materialize_probe_summary_json(&options)?);
    Ok(())
}

#[cfg(test)]
mod tests {
    use serde_json::Value;

    use super::{ProbeOptions, materialize_probe_summary, materialize_probe_summary_json};

    fn default_options() -> ProbeOptions {
        ProbeOptions {
            compact: false,
            sample_accepted_packet: false,
            external_storage_signoff_for_restore_transfer_ref: String::new(),
            rollback_after_rust_restore_effects_ref: String::new(),
        }
    }

    #[test]
    fn probe_materializes_current_partial_dependency_rows_without_manifest_flip() {
        let summary = materialize_probe_summary(&default_options());

        assert_eq!(
            summary.summary_kind,
            "restore_manifest_storage_flip_readiness"
        );
        assert!(summary.dependency_checks.dependency_rows_ready);
        assert!(summary.stop_line.official_restore_worker_image_proof_ready);
        assert!(
            summary
                .stop_line
                .rust_restore_execution_effects_packet_ready
        );
        assert!(
            summary
                .stop_line
                .same_effects_python_rollback_visibility_ready
        );
        assert!(
            summary
                .stop_line
                .no_dual_consumer_or_duplicate_closeout_after_rollback_ready
        );
        assert!(
            !summary
                .stop_line
                .route_owner_manifest_restore_storage_flip_ready
        );
        assert!(
            !summary
                .stop_line
                .external_storage_signoff_for_restore_transfer_ready
        );
        assert!(!summary.stop_line.rollback_after_rust_restore_effects_ready);
        assert!(!summary.stop_line.restore_runtime_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn sample_packet_requires_explicit_signoff_and_rollback_refs() {
        let mut options = default_options();
        options.sample_accepted_packet = true;
        let summary = materialize_probe_summary(&options);

        assert!(
            summary
                .manifest_flip_packet_checks
                .manifest_flip_field_shape_ready
        );
        assert!(
            !summary
                .manifest_flip_packet_checks
                .candidate_packet_accepted
        );
        assert!(
            summary
                .manifest_flip_packet_checks
                .candidate_packet_not_accepted
        );
        assert!(
            !summary
                .dependency_checks
                .manifest_flip_dependency_acceptance_ready
        );
        assert!(
            !summary
                .stop_line
                .route_owner_manifest_restore_storage_flip_ready
        );
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
    }

    #[test]
    fn compact_probe_json_round_trips_and_preserves_false_handoff_gates() {
        let mut options = default_options();
        options.compact = true;
        let json = materialize_probe_summary_json(&options).expect("summary should serialize");
        let value: Value = serde_json::from_str(&json).expect("summary should parse");

        assert_eq!(
            value["summary_kind"],
            "restore_manifest_storage_flip_readiness"
        );
        assert_eq!(
            value["stop_line"]["route_owner_manifest_restore_storage_flip_ready"],
            false
        );
        assert_eq!(
            value["stop_line"]["external_storage_signoff_for_restore_transfer_ready"],
            false
        );
        assert_eq!(
            value["stop_line"]["rollback_after_rust_restore_effects_ready"],
            false
        );
        assert_eq!(value["stop_line"]["storage_artifact_handoff_ready"], false);
        assert_eq!(value["stop_line"]["broad_public_api_cutover_ready"], false);
        assert_eq!(value["stop_line"]["python_retirement_ready"], false);
    }

    #[test]
    fn explicit_sample_refs_can_ready_manifest_flip_but_not_handoff_or_retirement() {
        let mut options = default_options();
        options.sample_accepted_packet = true;
        options.external_storage_signoff_for_restore_transfer_ref =
            ".omx/artifacts/external_storage_signoff_for_restore_transfer-current/summary.json"
                .to_string();
        options.rollback_after_rust_restore_effects_ref =
            ".omx/artifacts/rollback_after_rust_restore_effects-current/summary.json".to_string();
        let summary = materialize_probe_summary(&options);
        let rollback_row = summary
            .dependency_rows
            .iter()
            .find(|row| row.id == "rollback_after_rust_restore_effects")
            .expect("rollback-after-effects dependency row should be emitted");

        assert!(rollback_row.ready);
        assert!(
            summary
                .stop_line
                .route_owner_manifest_restore_storage_flip_ready
        );
        assert!(!summary.stop_line.restore_runtime_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.broad_public_api_cutover_ready);
        assert!(!summary.stop_line.python_retirement_ready);
        assert!(summary.conclusion.contains("manifest proof only"));
    }
}
