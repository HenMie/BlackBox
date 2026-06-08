use std::env;

use blackbox_api_shell::{
    StorageCompatibilityReadinessMaterializeRequest, StorageCompatibilityReadinessSummary,
    current_storage_compatibility_truth_stop_line,
    materialize_storage_compatibility_readiness_summary,
};

type DynError = Box<dyn std::error::Error + Send + Sync + 'static>;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
struct ProbeOptions {
    compact: bool,
    bind_refs: bool,
}

fn usage() -> &'static str {
    "usage:\n  storage_compatibility_readiness_probe [--compact] [--bind-refs]"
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

fn materialize_probe_summary(options: ProbeOptions) -> StorageCompatibilityReadinessSummary {
    materialize_storage_compatibility_readiness_summary(
        StorageCompatibilityReadinessMaterializeRequest {
            truth_stop_line: current_storage_compatibility_truth_stop_line(),
            mixed_artifact_drill_ref: options
                .bind_refs
                .then_some(
                    "docs/backend-rust/storage-mixed-old-new-artifact-drill-20260331.md"
                        .to_string(),
                )
                .unwrap_or_default(),
            python_rollback_visibility_ref: options
                .bind_refs
                .then_some(
                    "docs/backend-rust/storage-mixed-old-new-artifact-drill-20260331.md"
                        .to_string(),
                )
                .unwrap_or_default(),
            python_cleanup_boundary_ref: options
                .bind_refs
                .then_some(
                    "docs/backend-rust/storage-mixed-old-new-artifact-drill-20260331.md"
                        .to_string(),
                )
                .unwrap_or_default(),
            storage_compatibility_audit_ref: options
                .bind_refs
                .then_some(
                    ".omx/artifacts/storage-compatibility-truth-audit/summary.json".to_string(),
                )
                .unwrap_or_default(),
            storage_migration_adr_ref: options
                .bind_refs
                .then_some("docs/backend-rust/storage-migration-adr-template.md".to_string())
                .unwrap_or_default(),
            route_owner_approval_packet_ref: options
                .bind_refs
                .then_some("docs/backend-rust/route-owner-approval-packet-20260328.md".to_string())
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
    fn probe_materializes_unbound_compatibility_without_handoff_claims() {
        let summary = materialize_probe_summary(ProbeOptions {
            compact: false,
            bind_refs: false,
        });

        assert_eq!(summary.summary_kind, "storage_compatibility_readiness");
        assert!(summary.checks.truth_stop_line_field_shape_ready);
        assert!(!summary.checks.mixed_artifact_drill_bound);
        assert!(!summary.checks.python_rollback_visibility_bound);
        assert!(!summary.checks.python_cleanup_boundary_bound);
        assert!(!summary.checks.storage_compatibility_dependency_chain_bound);
        assert!(!summary.stop_line.storage_compatibility_current_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.cleanup_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn bound_refs_make_current_ready_but_keep_handoff_false() {
        let summary = materialize_probe_summary(ProbeOptions {
            compact: false,
            bind_refs: true,
        });

        assert!(summary.stop_line.storage_compatibility_current_ready);
        assert!(summary.stop_line.python_rollback_visibility_current_ready);
        assert!(summary.stop_line.python_cleanup_boundary_current_ready);
        assert_eq!(summary.python_cleanup_boundary.cleanup_owner, "Python");
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.cleanup_handoff_ready);
        assert!(!summary.stop_line.external_storage_signoff_verdict_ready);
        assert!(!summary.stop_line.route_owner_manifest_storage_flip_ready);
        assert!(!summary.stop_line.broad_public_api_cutover_ready);
        assert!(!summary.stop_line.phase5_decommission_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn compact_probe_json_round_trips_and_preserves_false_gates() {
        let json = materialize_probe_summary_json(ProbeOptions {
            compact: true,
            bind_refs: false,
        })
        .expect("json should serialize");
        let value: Value = serde_json::from_str(&json).expect("value should parse");

        assert_eq!(value["summary_kind"], "storage_compatibility_readiness");
        assert_eq!(
            value["stop_line"]["storage_compatibility_current_ready"],
            false
        );
        assert_eq!(value["stop_line"]["storage_artifact_handoff_ready"], false);
        assert_eq!(value["stop_line"]["cleanup_handoff_ready"], false);
        assert_eq!(value["stop_line"]["python_retirement_ready"], false);
    }
}
