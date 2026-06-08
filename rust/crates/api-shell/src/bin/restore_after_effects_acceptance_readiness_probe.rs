use std::env;

use blackbox_api_shell::{
    RestoreAfterEffectsAcceptanceReadinessMaterializeRequest,
    RestoreAfterEffectsAcceptanceReadinessSummary,
    current_restore_after_effects_acceptance_proof_rows,
    materialize_restore_after_effects_acceptance_readiness_summary,
};

type DynError = Box<dyn std::error::Error + Send + Sync + 'static>;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
struct ProbeOptions {
    compact: bool,
    sample_all_rows_ready: bool,
    proof_shape_audit_coverage_ready: bool,
}

fn usage() -> &'static str {
    "usage:\n  restore_after_effects_acceptance_readiness_probe [--compact] [--sample-all-rows-ready] [--no-proof-shape-audit-coverage]"
}

fn parse_args(args: &[String]) -> Result<ProbeOptions, DynError> {
    let mut options = ProbeOptions {
        compact: false,
        sample_all_rows_ready: false,
        proof_shape_audit_coverage_ready: true,
    };
    for arg in args {
        match arg.as_str() {
            "--compact" => options.compact = true,
            "--sample-all-rows-ready" => options.sample_all_rows_ready = true,
            "--no-proof-shape-audit-coverage" => options.proof_shape_audit_coverage_ready = false,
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
) -> RestoreAfterEffectsAcceptanceReadinessSummary {
    let mut proof_rows = current_restore_after_effects_acceptance_proof_rows();
    if options.sample_all_rows_ready {
        for row in &mut proof_rows {
            row.status = "ready".to_string();
            row.ready = true;
        }
    }
    materialize_restore_after_effects_acceptance_readiness_summary(
        RestoreAfterEffectsAcceptanceReadinessMaterializeRequest {
            proof_rows,
            proof_shape_audit_coverage_ready: options.proof_shape_audit_coverage_ready,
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
    fn probe_materializes_current_prerequisite_rows_without_after_effects_acceptance() {
        let summary = materialize_probe_summary(ProbeOptions {
            compact: false,
            sample_all_rows_ready: false,
            proof_shape_audit_coverage_ready: true,
        });

        assert_eq!(
            summary.summary_kind,
            "restore_after_effects_acceptance_readiness"
        );
        assert!(summary.proof_checks.current_prerequisite_rows_ready);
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
        assert!(!summary.stop_line.rollback_after_rust_restore_effects_ready);
        assert!(!summary.stop_line.uploads_extraction_owner_transfer_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn sample_all_rows_ready_stays_below_live_handoff_and_retirement() {
        let summary = materialize_probe_summary(ProbeOptions {
            compact: false,
            sample_all_rows_ready: true,
            proof_shape_audit_coverage_ready: true,
        });

        assert!(summary.proof_checks.required_acceptance_rows_ready);
        assert!(
            summary
                .stop_line
                .external_storage_signoff_for_restore_transfer_ready
        );
        assert!(
            summary
                .stop_line
                .route_owner_manifest_restore_storage_flip_ready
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
            sample_all_rows_ready: false,
            proof_shape_audit_coverage_ready: true,
        })
        .expect("json should serialize");
        let value: Value = serde_json::from_str(&json).expect("json should parse");

        assert_eq!(
            value["summary_kind"],
            "restore_after_effects_acceptance_readiness"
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
        assert_eq!(value["stop_line"]["python_retirement_ready"], false);
    }
}
