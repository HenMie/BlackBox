use std::env;

use blackbox_api_shell::{
    CleanupMissingPrimitivesReadinessMaterializeRequest, CleanupMissingPrimitivesReadinessSummary,
    current_cleanup_missing_primitive_rows, current_cleanup_missing_primitives_audit_packet,
    materialize_cleanup_missing_primitives_readiness_summary,
};

type DynError = Box<dyn std::error::Error + Send + Sync + 'static>;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
struct ProbeOptions {
    compact: bool,
    bind_refs: bool,
}

fn usage() -> &'static str {
    "usage:\n  cleanup_missing_primitives_readiness_probe [--compact] [--bind-refs]"
}

fn parse_args(args: &[String]) -> Result<ProbeOptions, DynError> {
    let mut options = ProbeOptions {
        compact: false,
        bind_refs: false,
    };
    for arg in args {
        match arg.as_str() {
            "--compact" => options.compact = true,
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

fn materialize_probe_summary(options: ProbeOptions) -> CleanupMissingPrimitivesReadinessSummary {
    materialize_cleanup_missing_primitives_readiness_summary(
        CleanupMissingPrimitivesReadinessMaterializeRequest {
            audit_packet: current_cleanup_missing_primitives_audit_packet(),
            missing_primitives: current_cleanup_missing_primitive_rows(),
            cleanup_handoff_missing_primitives_audit_ref: options
                .bind_refs
                .then_some(
                    ".omx/artifacts/cleanup-handoff-after-blocker-rust-readiness-audit-20260608/summary.json"
                        .to_string(),
                )
                .unwrap_or_default(),
            cleanup_handoff_current_summary_ref: options
                .bind_refs
                .then_some(".omx/artifacts/cleanup-handoff-current/summary.json".to_string())
                .unwrap_or_default(),
            storage_artifact_blocker_audit_ref: options
                .bind_refs
                .then_some(
                    ".omx/artifacts/storage-artifact-after-blocker-rust-readiness-audit-20260608/summary.json"
                        .to_string(),
                )
                .unwrap_or_default(),
            cleanup_quarantine_rollback_drill_evidence_ref: options
                .bind_refs
                .then_some(
                    ".omx/artifacts/cleanup-quarantine-all-classes-20260608T182851Z/cleanup-quarantine-rollback-drill-summary.json"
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
    fn probe_materializes_unbound_missing_primitives_without_handoff_claims() {
        let summary = materialize_probe_summary(ProbeOptions {
            compact: false,
            bind_refs: false,
        });

        assert_eq!(summary.summary_kind, "cleanup_missing_primitives_readiness");
        assert!(summary.checks.missing_primitives_truth_bound);
        assert!(!summary.checks.audit_refs_bound);
        assert!(
            !summary
                .checks
                .cleanup_quarantine_rollback_drill_evidence_bound
        );
        assert!(
            !summary
                .stop_line
                .cleanup_handoff_missing_primitives_packet_ready
        );
        assert!(summary.stop_line.missing_primitives_current_ready);
        assert!(
            !summary
                .stop_line
                .cleanup_quarantine_rollback_drill_evidence_ready
        );
        assert!(!summary.stop_line.cleanup_authority_handoff_ready);
        assert!(!summary.stop_line.old_python_cleanup_disabled_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(
            !summary
                .stop_line
                .rollback_discoverability_after_real_handoff_ready
        );
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn bound_refs_make_packet_ready_but_keep_handoff_false() {
        let summary = materialize_probe_summary(ProbeOptions {
            compact: false,
            bind_refs: true,
        });

        assert!(
            summary
                .stop_line
                .cleanup_handoff_missing_primitives_packet_ready
        );
        assert!(summary.stop_line.missing_primitives_current_ready);
        assert!(
            summary
                .stop_line
                .cleanup_quarantine_rollback_drill_evidence_ready
        );
        assert!(!summary.stop_line.cleanup_handoff_evidence_summary_ready);
        assert!(!summary.stop_line.cleanup_authority_handoff_ready);
        assert!(!summary.stop_line.old_python_cleanup_disabled_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.route_owner_manifest_storage_flip_ready);
        assert!(!summary.stop_line.external_storage_signoff_verdict_ready);
        assert!(
            !summary
                .stop_line
                .rollback_discoverability_after_real_handoff_ready
        );
        assert!(!summary.stop_line.broad_public_api_cutover_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn compact_probe_json_round_trips_and_preserves_false_gates() {
        let json = materialize_probe_summary_json(ProbeOptions {
            compact: true,
            bind_refs: false,
        })
        .expect("json should serialize");
        let value: Value = serde_json::from_str(&json).expect("json should parse");

        assert_eq!(
            value["summary_kind"],
            "cleanup_missing_primitives_readiness"
        );
        assert_eq!(value["missing_primitives"].as_array().unwrap().len(), 5);
        assert_eq!(
            value["stop_line"]["cleanup_quarantine_rollback_drill_evidence_ready"],
            false
        );
        assert_eq!(value["stop_line"]["cleanup_authority_handoff_ready"], false);
        assert_eq!(value["stop_line"]["storage_artifact_handoff_ready"], false);
        assert_eq!(
            value["stop_line"]["rollback_discoverability_after_real_handoff_ready"],
            false
        );
        assert_eq!(value["stop_line"]["python_retirement_ready"], false);
    }
}
