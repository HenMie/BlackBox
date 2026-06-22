use std::env;

use blackbox_api_shell::{
    RestoreExternalStorageSignoffReadinessMaterializeRequest,
    RestoreExternalStorageSignoffReadinessSummary, RestoreExternalStorageSignoffVerdict,
    current_restore_external_storage_signoff_dependency_rows,
    materialize_restore_external_storage_signoff_readiness_summary,
};

type DynError = Box<dyn std::error::Error + Send + Sync + 'static>;

#[derive(Debug, Clone, PartialEq, Eq)]
struct ProbeOptions {
    compact: bool,
    sample_verdict: bool,
    rollback_after_rust_restore_effects_ref: String,
}

fn usage() -> &'static str {
    "usage:\n  restore_external_storage_signoff_readiness_probe [--compact] [--sample-verdict] [--rollback-after-rust-restore-effects-ref <ref>]"
}

fn next_arg(args: &[String], idx: usize, flag: &str) -> Result<String, DynError> {
    args.get(idx + 1)
        .cloned()
        .ok_or_else(|| format!("missing value after {flag}\n{}", usage()).into())
}

fn parse_args(args: &[String]) -> Result<ProbeOptions, DynError> {
    let mut options = ProbeOptions {
        compact: false,
        sample_verdict: false,
        rollback_after_rust_restore_effects_ref: String::new(),
    };
    let mut idx = 0;
    while idx < args.len() {
        match args[idx].as_str() {
            "--compact" => {
                options.compact = true;
                idx += 1;
            }
            "--sample-verdict" => {
                options.sample_verdict = true;
                idx += 1;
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

fn sample_restore_external_storage_signoff_verdict() -> RestoreExternalStorageSignoffVerdict {
    RestoreExternalStorageSignoffVerdict {
        external_storage_approver_identity: "storage-reviewer".to_string(),
        verdict: "approved".to_string(),
        verdict_date: "2026-06-02".to_string(),
        approved_restore_transfer_boundary: "restore/upload extraction transfer boundary"
            .to_string(),
        accepted_restore_artifact_classes: vec!["restore_artifact".to_string()],
        accepted_upload_effect_paths: vec!["uploads/restore/sample.png".to_string()],
        restore_execution_effects_packet_ref:
            ".omx/artifacts/restore-execution-effects-live-packet-current/summary.json".to_string(),
        same_effects_visibility_packet_ref:
            ".omx/artifacts/restore-same-effects-python-rollback-visibility-current/summary.json"
                .to_string(),
        no_dual_closeout_observation_ref:
            ".omx/artifacts/restore-no-dual-closeout-after-rollback-current/summary.json"
                .to_string(),
        fallback_reextraction_observed: false,
        orphan_upload_paths_observed: false,
        remaining_preconditions: vec![],
        route_owner_manifest_restore_storage_flip_ref:
            ".omx/artifacts/restore-manifest-storage-flip-current/summary.json".to_string(),
    }
}

fn materialize_probe_summary(
    options: &ProbeOptions,
) -> RestoreExternalStorageSignoffReadinessSummary {
    materialize_restore_external_storage_signoff_readiness_summary(
        RestoreExternalStorageSignoffReadinessMaterializeRequest {
            dependency_rows: current_restore_external_storage_signoff_dependency_rows(),
            rollback_after_rust_restore_effects_ref: options
                .rollback_after_rust_restore_effects_ref
                .clone(),
            signoff_verdict: options
                .sample_verdict
                .then(sample_restore_external_storage_signoff_verdict),
        },
    )
}

fn materialize_probe_summary_json(options: ProbeOptions) -> Result<String, DynError> {
    let summary = materialize_probe_summary(&options);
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
    fn probe_materializes_current_partial_dependency_rows_without_external_signoff() {
        let summary = materialize_probe_summary(&ProbeOptions {
            compact: false,
            sample_verdict: false,
            rollback_after_rust_restore_effects_ref: String::new(),
        });

        assert_eq!(
            summary.summary_kind,
            "restore_external_storage_signoff_readiness"
        );
        assert!(summary.dependency_checks.dependency_rows_ready);
        assert!(
            summary
                .stop_line
                .partial_restore_signoff_dependency_rows_ready
        );
        assert!(!summary.stop_line.external_storage_signoff_verdict_ready);
        assert!(
            !summary
                .stop_line
                .external_storage_signoff_for_restore_transfer_ready
        );
        assert!(
            !summary
                .stop_line
                .route_owner_manifest_restore_storage_flip_ready
        );
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn sample_verdict_probe_stays_below_manifest_and_handoff() {
        let summary = materialize_probe_summary(&ProbeOptions {
            compact: false,
            sample_verdict: true,
            rollback_after_rust_restore_effects_ref: String::new(),
        });

        assert!(
            summary
                .signoff_verdict_checks
                .signoff_verdict_field_shape_ready
        );
        assert!(summary.stop_line.external_storage_signoff_verdict_ready);
        assert!(
            summary
                .stop_line
                .external_storage_signoff_for_restore_transfer_ready
        );
        assert!(
            !summary
                .stop_line
                .route_owner_manifest_restore_storage_flip_ready
        );
        assert!(!summary.stop_line.rollback_after_rust_restore_effects_ready);
        assert!(!summary.stop_line.restore_runtime_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.broad_public_api_cutover_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn explicit_rollback_ref_probe_emits_dependency_row_without_signoff() {
        let summary = materialize_probe_summary(&ProbeOptions {
            compact: false,
            sample_verdict: false,
            rollback_after_rust_restore_effects_ref:
                ".omx/artifacts/restore-after-effects-rollback-current/summary.json".to_string(),
        });
        let rollback_row = summary
            .dependency_rows
            .iter()
            .find(|row| row.id == "rollback_after_rust_restore_effects")
            .expect("rollback-after-effects dependency row should be emitted");

        assert!(rollback_row.ready);
        assert!(summary.stop_line.rollback_after_rust_restore_effects_ready);
        assert!(!summary.stop_line.external_storage_signoff_verdict_ready);
        assert!(
            !summary
                .stop_line
                .external_storage_signoff_for_restore_transfer_ready
        );
        assert!(
            !summary
                .stop_line
                .route_owner_manifest_restore_storage_flip_ready
        );
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn compact_probe_json_round_trips_and_preserves_nonclaims() {
        let json = materialize_probe_summary_json(ProbeOptions {
            compact: true,
            sample_verdict: false,
            rollback_after_rust_restore_effects_ref: String::new(),
        })
        .expect("json should serialize");
        let value: Value = serde_json::from_str(&json).expect("json should parse");

        assert_eq!(
            value["summary_kind"],
            "restore_external_storage_signoff_readiness"
        );
        assert_eq!(
            value["stop_line"]["external_storage_signoff_verdict_ready"],
            false
        );
        assert_eq!(
            value["stop_line"]["route_owner_manifest_restore_storage_flip_ready"],
            false
        );
        assert_eq!(value["stop_line"]["storage_artifact_handoff_ready"], false);
        assert_eq!(value["stop_line"]["python_retirement_ready"], false);
    }
}
