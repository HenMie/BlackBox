use std::env;

use blackbox_api_shell::{
    CleanupHandoffFeasibilityReadinessMaterializeRequest,
    CleanupHandoffFeasibilityReadinessSummary, current_cleanup_handoff_blocked_state,
    current_cleanup_handoff_feasibility_truth_packet,
    materialize_cleanup_handoff_feasibility_readiness_summary,
};

type DynError = Box<dyn std::error::Error + Send + Sync + 'static>;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
struct ProbeOptions {
    compact: bool,
    bind_refs: bool,
    bind_blocked_state: bool,
}

fn usage() -> &'static str {
    "usage:\n  cleanup_handoff_feasibility_readiness_probe [--compact] [--bind-refs] [--bind-blocked-state]"
}

fn parse_args(args: &[String]) -> Result<ProbeOptions, DynError> {
    let mut options = ProbeOptions {
        compact: false,
        bind_refs: false,
        bind_blocked_state: false,
    };
    for arg in args {
        match arg.as_str() {
            "--compact" => options.compact = true,
            "--bind-refs" => options.bind_refs = true,
            "--bind-blocked-state" => options.bind_blocked_state = true,
            "-h" | "--help" => {
                println!("{}", usage());
                std::process::exit(0);
            }
            _ => return Err(format!("unexpected argument: {arg}\n{}", usage()).into()),
        }
    }
    Ok(options)
}

fn materialize_probe_summary(options: ProbeOptions) -> CleanupHandoffFeasibilityReadinessSummary {
    materialize_cleanup_handoff_feasibility_readiness_summary(
        CleanupHandoffFeasibilityReadinessMaterializeRequest {
            feasibility_truth_packet: current_cleanup_handoff_feasibility_truth_packet(),
            cleanup_handoff_current_state: options
                .bind_blocked_state
                .then(current_cleanup_handoff_blocked_state),
            cleanup_handoff_feasibility_audit_ref: options
                .bind_refs
                .then_some(
                    ".omx/artifacts/cleanup-handoff-feasibility-truth-audit/summary.json"
                        .to_string(),
                )
                .unwrap_or_default(),
            rust_cleanup_planner_ref: options
                .bind_refs
                .then_some("rust/crates/api-shell/src/cleanup_plan.rs".to_string())
                .unwrap_or_default(),
            rust_candidate_writer_cleanup_ref: options
                .bind_refs
                .then_some("rust/crates/api-shell/src/candidate_write.rs".to_string())
                .unwrap_or_default(),
            python_cleanup_sources_ref: options
                .bind_refs
                .then_some("backend/app/services/backup.py".to_string())
                .unwrap_or_default(),
            storage_migration_adr_ref: options
                .bind_refs
                .then_some("docs/backend-rust/storage-migration-adr-template.md".to_string())
                .unwrap_or_default(),
            storage_mixed_drill_ref: options
                .bind_refs
                .then_some(
                    "docs/backend-rust/storage-mixed-old-new-artifact-drill-20260331.md"
                        .to_string(),
                )
                .unwrap_or_default(),
            route_owner_manifest_ref: options
                .bind_refs
                .then_some("docs/backend-rust/route-owner-manifest-v0.md".to_string())
                .unwrap_or_default(),
            phase5_blockers_ref: options
                .bind_refs
                .then_some("docs/backend-rust/phase5-decommission-blockers-20260329.md".to_string())
                .unwrap_or_default(),
            verification_evidence_ref: options
                .bind_refs
                .then_some("docs/backend-rust/verification-evidence.md".to_string())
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
    fn probe_materializes_unbound_feasibility_without_handoff_claims() {
        let summary = materialize_probe_summary(ProbeOptions {
            compact: false,
            bind_refs: false,
            bind_blocked_state: false,
        });

        assert_eq!(
            summary.summary_kind,
            "cleanup_handoff_feasibility_readiness"
        );
        assert!(summary.checks.feasibility_truth_packet_field_shape_ready);
        assert!(!summary.checks.feasibility_refs_bound);
        assert!(!summary.checks.cleanup_handoff_current_state_bound);
        assert!(summary.checks.cleanup_handoff_still_blocked);
        assert!(!summary.stop_line.cleanup_handoff_feasibility_packet_ready);
        assert!(!summary.stop_line.cleanup_authority_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn bound_refs_and_blocked_state_make_packet_ready_but_keep_handoff_false() {
        let summary = materialize_probe_summary(ProbeOptions {
            compact: false,
            bind_refs: true,
            bind_blocked_state: true,
        });

        assert!(summary.stop_line.cleanup_handoff_feasibility_packet_ready);
        assert!(
            summary
                .stop_line
                .cleanup_handoff_current_state_still_blocked
        );
        assert!(!summary.stop_line.cleanup_handoff_current_evidence_ready);
        assert!(!summary.stop_line.old_python_cleanup_disabled_ready);
        assert!(!summary.stop_line.cleanup_authority_handoff_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.route_owner_manifest_storage_flip_ready);
        assert!(!summary.stop_line.external_storage_signoff_verdict_ready);
        assert!(
            !summary
                .stop_line
                .rollback_discoverability_after_real_handoff_ready
        );
        assert!(!summary.stop_line.broad_public_api_cutover_ready);
        assert!(!summary.stop_line.phase5_decommission_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn compact_probe_json_round_trips_and_preserves_false_gates() {
        let json = materialize_probe_summary_json(ProbeOptions {
            compact: true,
            bind_refs: false,
            bind_blocked_state: false,
        })
        .expect("json should serialize");
        let value: Value = serde_json::from_str(&json).expect("value should parse");

        assert_eq!(
            value["summary_kind"],
            "cleanup_handoff_feasibility_readiness"
        );
        assert_eq!(
            value["stop_line"]["cleanup_handoff_feasibility_packet_ready"],
            false
        );
        assert_eq!(value["stop_line"]["cleanup_authority_handoff_ready"], false);
        assert_eq!(value["stop_line"]["storage_artifact_handoff_ready"], false);
        assert_eq!(value["stop_line"]["python_retirement_ready"], false);
    }
}
