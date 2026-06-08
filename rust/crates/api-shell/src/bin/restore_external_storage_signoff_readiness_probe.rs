use std::env;

use blackbox_api_shell::{
    RestoreExternalStorageSignoffReadinessMaterializeRequest,
    RestoreExternalStorageSignoffReadinessSummary, RestoreExternalStorageSignoffVerdict,
    current_restore_external_storage_signoff_dependency_rows,
    materialize_restore_external_storage_signoff_readiness_summary,
};

type DynError = Box<dyn std::error::Error + Send + Sync + 'static>;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
struct ProbeOptions {
    compact: bool,
    sample_verdict: bool,
}

fn usage() -> &'static str {
    "usage:\n  restore_external_storage_signoff_readiness_probe [--compact] [--sample-verdict]"
}

fn parse_args(args: &[String]) -> Result<ProbeOptions, DynError> {
    let mut options = ProbeOptions {
        compact: false,
        sample_verdict: false,
    };
    for arg in args {
        match arg.as_str() {
            "--compact" => options.compact = true,
            "--sample-verdict" => options.sample_verdict = true,
            "-h" | "--help" => {
                println!("{}", usage());
                std::process::exit(0);
            }
            _ => return Err(format!("unexpected argument: {arg}\n{}", usage()).into()),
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
            "docs/backend-rust/route-owner-manifest-v0.md restore storage flip packet".to_string(),
    }
}

fn materialize_probe_summary(
    options: ProbeOptions,
) -> RestoreExternalStorageSignoffReadinessSummary {
    materialize_restore_external_storage_signoff_readiness_summary(
        RestoreExternalStorageSignoffReadinessMaterializeRequest {
            dependency_rows: current_restore_external_storage_signoff_dependency_rows(),
            signoff_verdict: options
                .sample_verdict
                .then(sample_restore_external_storage_signoff_verdict),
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
    fn probe_materializes_current_partial_dependency_rows_without_external_signoff() {
        let summary = materialize_probe_summary(ProbeOptions {
            compact: false,
            sample_verdict: false,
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
        let summary = materialize_probe_summary(ProbeOptions {
            compact: false,
            sample_verdict: true,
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
    fn compact_probe_json_round_trips_and_preserves_nonclaims() {
        let json = materialize_probe_summary_json(ProbeOptions {
            compact: true,
            sample_verdict: false,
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
